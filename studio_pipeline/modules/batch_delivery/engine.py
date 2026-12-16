"""Core Batch Delivery engine: lossless state snapshot, single-load EXR master cache,
SKU/lighting switching, alpha-composited Contact Sheet stitcher, and delivery reports.
"""

from __future__ import annotations

import json
import math
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import bpy
import numpy as np

from ...core.paths import sanitize_filename
from ..studio_staging import presets as lighting_presets

_FORMAT_EXT: dict[str, str] = {
    "PNG": "png",
    "JPEG": "jpg",
    "TIFF": "tif",
    "OPEN_EXR": "exr",
}

_FORMAT_FOLDER: dict[str, str] = {
    "PNG": "png",
    "JPEG": "jpeg",
    "TIFF": "tiff",
    "OPEN_EXR": "exr",
}


@dataclass
class DeliveryRecord:
    sku_code: str
    variant: str
    spec_name: str
    file_format: str
    width: int
    height: int
    filepath: str
    status: str  # OK | SKIPPED_EXISTS | FAILED
    derived_from_exr: bool = False
    error: str = ""


@dataclass
class BatchSummary:
    renders_executed: int = 0
    outputs_written: int = 0
    outputs_skipped: int = 0
    outputs_failed: int = 0
    contact_sheet_path: str = ""
    elapsed_seconds: float = 0.0
    records: list[DeliveryRecord] = field(default_factory=list)

    def add_record(
        self,
        sku_code: str,
        variant: str,
        spec: Any,
        filepath: Path,
        status: str,
        derived_from_exr: bool,
        error: str = "",
    ) -> None:
        if status == "OK":
            self.outputs_written += 1
        elif status == "SKIPPED_EXISTS":
            self.outputs_skipped += 1
        elif status == "FAILED":
            self.outputs_failed += 1
        self.records.append(DeliveryRecord(
            sku_code=sku_code,
            variant=variant,
            spec_name=spec.spec_name,
            file_format=spec.file_format,
            width=int(spec.width),
            height=int(spec.height),
            filepath=str(filepath),
            status=status,
            derived_from_exr=derived_from_exr,
            error=error,
        ))


class SceneStateSnapshot:
    """Captures and restores render, camera, material, collection, and lighting state."""

    def __init__(self, context: bpy.types.Context, sku_items: list[Any]) -> None:
        self.context = context
        self.scene = context.scene
        r = self.scene.render
        img = r.image_settings

        self._render = {
            "resolution_x": r.resolution_x,
            "resolution_y": r.resolution_y,
            "resolution_percentage": r.resolution_percentage,
            "filepath": r.filepath,
            "film_transparent": r.film_transparent,
            "file_format": img.file_format,
            "color_mode": img.color_mode,
            "color_depth": img.color_depth,
            "quality": img.quality,
            "exr_codec": img.exr_codec,
        }

        self._cam = self.scene.camera
        self._cam_sensor_fit = self._cam.data.sensor_fit if self._cam else None

        # Snapshot target object materials (including 0-slot state) & SKU collection visibility
        self._obj_materials: list[tuple[bpy.types.Object, list[bpy.types.Material | None]]] = []
        seen_objs: set[int] = set()
        self._col_hide_render: list[tuple[bpy.types.Collection, bool]] = []
        seen_cols: set[int] = set()
        self._has_lighting_overrides = False

        for sku in sku_items:
            obj = getattr(sku, "target_object", None)
            if obj is not None and obj.as_pointer() not in seen_objs:
                seen_objs.add(obj.as_pointer())
                self._obj_materials.append((obj, [slot.material for slot in obj.material_slots]))

            col = getattr(sku, "collection_toggle", None)
            if col is not None and col.as_pointer() not in seen_cols:
                seen_cols.add(col.as_pointer())
                self._col_hide_render.append((col, col.hide_render))

            if (getattr(sku, "lighting_preset", "") or "").strip():
                self._has_lighting_overrides = True

        # Snapshot baseline lighting/world/color-management if any SKU overrides lighting
        self.baseline_lighting: dict[str, Any] | None = (
            lighting_presets.capture_preset_dict(context, "_SP_Baseline")
            if self._has_lighting_overrides
            else None
        )

    def restore(self) -> None:
        r = self.scene.render
        img = r.image_settings
        r.resolution_x = self._render["resolution_x"]
        r.resolution_y = self._render["resolution_y"]
        r.resolution_percentage = self._render["resolution_percentage"]
        r.filepath = self._render["filepath"]
        r.film_transparent = self._render["film_transparent"]
        img.file_format = self._render["file_format"]
        img.color_mode = self._render["color_mode"]
        img.color_depth = self._render["color_depth"]
        img.quality = self._render["quality"]
        img.exr_codec = self._render["exr_codec"]

        if self._cam is not None and self._cam_sensor_fit is not None:
            self._cam.data.sensor_fit = self._cam_sensor_fit

        for obj, mats in self._obj_materials:
            if not mats and hasattr(obj.data, "materials"):
                obj.data.materials.clear()
            else:
                for idx, mat in enumerate(mats):
                    if idx < len(obj.material_slots):
                        obj.material_slots[idx].material = mat

        for col, hide_render in self._col_hide_render:
            col.hide_render = hide_render

        if self.baseline_lighting is not None:
            lighting_presets.apply_preset_dict(self.context, self.baseline_lighting)


def _configure_image_settings(
    scene: bpy.types.Scene,
    file_format: str,
    transparent_bg: bool,
    quality: int = 92,
) -> None:
    img = scene.render.image_settings
    img.file_format = file_format
    if file_format == "JPEG":
        img.color_mode = "RGB"
        img.quality = int(quality)
    elif file_format == "PNG":
        img.color_mode = "RGBA" if transparent_bg else "RGB"
        img.color_depth = "8"
    elif file_format == "TIFF":
        img.color_mode = "RGBA" if transparent_bg else "RGB"
        img.color_depth = "16"
    elif file_format == "OPEN_EXR":
        img.color_mode = "RGBA" if transparent_bg else "RGB"
        img.color_depth = "32"
        img.exr_codec = "ZIP"


def _apply_sku_state(
    context: bpy.types.Context,
    sku: Any | None,
    all_sku_collections: list[bpy.types.Collection],
    baseline_lighting: dict[str, Any] | None,
) -> None:
    if sku is None:
        return
    active_col = sku.collection_toggle
    if all_sku_collections:
        for col in all_sku_collections:
            col.hide_render = (active_col is not None and col != active_col)

    if sku.target_object is not None and sku.material_override is not None:
        obj = sku.target_object
        if len(obj.material_slots) == 0:
            obj.data.materials.append(sku.material_override)
        else:
            obj.material_slots[0].material = sku.material_override

    preset_id = (sku.lighting_preset or "").strip()
    if preset_id:
        lighting_presets.apply_lighting_preset_by_id(context, preset_id)
    elif baseline_lighting is not None:
        lighting_presets.apply_preset_dict(context, baseline_lighting)


def _format_output_path(
    base_dir: Path,
    naming_template: str,
    organize_by_format: bool,
    sku_code: str,
    variant: str,
    spec: Any,
) -> Path:
    ext = _FORMAT_EXT[spec.file_format]
    tokens = {
        "sku": sanitize_filename(sku_code),
        "variant": sanitize_filename(variant),
        "spec": sanitize_filename(spec.spec_name),
        "aspect": spec.aspect_ratio.replace("_", "x"),
        "res": f"{spec.width}x{spec.height}",
        "format": ext,
    }
    try:
        stem = naming_template.format(**tokens)
    except (KeyError, ValueError):
        stem = f"{tokens['sku']}_{tokens['variant']}_{tokens['spec']}"
    stem = sanitize_filename(stem)

    folder = base_dir / _FORMAT_FOLDER[spec.file_format] if organize_by_format else base_dir
    return folder / f"{stem}.{ext}"


def _center_crop_and_resize_rgba(
    pixels: np.ndarray,
    target_w: int,
    target_h: int,
) -> np.ndarray:
    """Center-crop (H, W, 4) float32 RGBA image to target aspect ratio and bilinearly resize."""
    src_h, src_w, _ = pixels.shape
    target_aspect = target_w / max(target_h, 1)
    src_aspect = src_w / max(src_h, 1)

    if src_aspect > target_aspect:
        new_w = max(1, int(round(src_h * target_aspect)))
        x0 = (src_w - new_w) // 2
        cropped = pixels[:, x0:x0 + new_w, :]
    elif src_aspect < target_aspect:
        new_h = max(1, int(round(src_w / target_aspect)))
        y0 = (src_h - new_h) // 2
        cropped = pixels[y0:y0 + new_h, :, :]
    else:
        cropped = pixels

    ch, cw, _ = cropped.shape
    if ch == target_h and cw == target_w:
        return np.ascontiguousarray(cropped, dtype=np.float32)

    y_coords = np.linspace(0.0, max(ch - 1, 0), target_h, dtype=np.float32)
    x_coords = np.linspace(0.0, max(cw - 1, 0), target_w, dtype=np.float32)
    y0 = np.floor(y_coords).astype(np.int32)
    x0 = np.floor(x_coords).astype(np.int32)
    y1 = np.minimum(y0 + 1, ch - 1)
    x1 = np.minimum(x0 + 1, cw - 1)

    wy = (y_coords - y0)[:, None, None]
    wx = (x_coords - x0)[None, :, None]

    top = cropped[y0][:, x0] * (1.0 - wx) + cropped[y0][:, x1] * wx
    bot = cropped[y1][:, x0] * (1.0 - wx) + cropped[y1][:, x1] * wx
    return np.ascontiguousarray(top * (1.0 - wy) + bot * wy, dtype=np.float32)


def _load_rgba_array(filepath: Path) -> tuple[np.ndarray, str]:
    """Load an image into an (H, W, 4) float32 NumPy array and return (rgba, colorspace_name)."""
    img = bpy.data.images.load(str(filepath), check_existing=False)
    try:
        w, h = img.size[0], img.size[1]
        cs_name = img.colorspace_settings.name
        buf = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(buf)
        return buf.reshape((h, w, 4)), cs_name
    finally:
        bpy.data.images.remove(img)


def _save_derived_output(
    scene: bpy.types.Scene,
    master_rgba: np.ndarray,
    master_colorspace: str,
    out_path: Path,
    spec: Any,
) -> None:
    """Crop/resize from the in-memory linear EXR array and write with Blender color management."""
    resized = _center_crop_and_resize_rgba(master_rgba, int(spec.width), int(spec.height))
    dst_img = bpy.data.images.new(
        name="_SP_Derived_Temp",
        width=int(spec.width),
        height=int(spec.height),
        alpha=True,
        float_buffer=True,
    )
    try:
        try:
            dst_img.colorspace_settings.name = master_colorspace
        except TypeError:
            pass
        dst_img.pixels.foreach_set(resized.ravel())
        _configure_image_settings(scene, spec.file_format, spec.transparent_bg, spec.quality)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        dst_img.save_render(filepath=str(out_path), scene=scene)
    finally:
        bpy.data.images.remove(dst_img)


def build_contact_sheet(
    image_paths: list[Path],
    output_path: Path,
    columns: int = 3,
    tile_w: int = 480,
    tile_h: int = 360,
    padding: int = 16,
) -> Path | None:
    """Stitch display-referred outputs into an alpha-composited grid PNG using pure NumPy."""
    valid_paths = [
        p for p in image_paths
        if p.exists() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".tif", ".tiff"}
    ]
    if not valid_paths:
        return None

    cols = max(1, min(int(columns), len(valid_paths)))
    rows = math.ceil(len(valid_paths) / cols)

    sheet_w = padding + cols * (tile_w + padding)
    sheet_h = padding + rows * (tile_h + padding)

    bg_level = 0.08
    canvas = np.zeros((sheet_h, sheet_w, 4), dtype=np.float32)
    canvas[:, :, 0:3] = bg_level
    canvas[:, :, 3] = 1.0

    for idx, img_path in enumerate(valid_paths):
        r = idx // cols
        c = idx % cols
        inv_r = (rows - 1) - r
        x0 = padding + c * (tile_w + padding)
        y0 = padding + inv_r * (tile_h + padding)

        rgba, _ = _load_rgba_array(img_path)
        h, w, _ = rgba.shape
        if w <= 0 or h <= 0:
            continue

        scale = min(tile_w / w, tile_h / h)
        fit_w = max(1, int(round(w * scale)))
        fit_h = max(1, int(round(h * scale)))
        thumb = _center_crop_and_resize_rgba(rgba, fit_w, fit_h)

        # Alpha-composite transparent PNGs cleanly over the dark studio slate backdrop
        alpha = np.clip(thumb[:, :, 3:4], 0.0, 1.0)
        comp_rgb = thumb[:, :, 0:3] * alpha + bg_level * (1.0 - alpha)

        ox = x0 + (tile_w - fit_w) // 2
        oy = y0 + (tile_h - fit_h) // 2
        canvas[oy:oy + fit_h, ox:ox + fit_w, 0:3] = comp_rgb
        canvas[oy:oy + fit_h, ox:ox + fit_w, 3] = 1.0

    sheet_img = bpy.data.images.new(
        name="_SP_ContactSheet_Temp",
        width=sheet_w,
        height=sheet_h,
        alpha=False,
        float_buffer=False,
    )
    try:
        sheet_img.pixels.foreach_set(np.clip(canvas, 0.0, 1.0).ravel())
        output_path.parent.mkdir(parents=True, exist_ok=True)
        sheet_img.filepath_raw = str(output_path)
        sheet_img.file_format = "PNG"
        sheet_img.save()
    finally:
        bpy.data.images.remove(sheet_img)

    return output_path


def write_delivery_report(base_dir: Path, summary: BatchSummary) -> tuple[Path, Path]:
    """Write machine-readable JSON and human-readable Markdown delivery reports."""
    base_dir.mkdir(parents=True, exist_ok=True)
    json_path = base_dir / "delivery_report.json"
    md_path = base_dir / "delivery_report.md"

    json_path.write_text(json.dumps(asdict(summary), indent=2), encoding="utf-8")

    lines = [
        "# Batch Delivery Report",
        "",
        f"- **Renders Executed:** {summary.renders_executed}",
        f"- **Outputs Written:** {summary.outputs_written}",
        f"- **Skipped (Exists):** {summary.outputs_skipped}",
        f"- **Failed:** {summary.outputs_failed}",
        f"- **Elapsed:** {summary.elapsed_seconds:.2f} s",
    ]
    if summary.contact_sheet_path:
        lines.append(f"- **Contact Sheet:** `{summary.contact_sheet_path}`")
    lines.extend([
        "",
        "| SKU | Variant | Spec | Format | Resolution | Status | Source | File |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for rec in summary.records:
        src = "EXR Cache" if rec.derived_from_exr else "Direct Render"
        lines.append(
            f"| {rec.sku_code} | {rec.variant} | {rec.spec_name} | {rec.file_format} "
            f"| {rec.width}×{rec.height} | {rec.status} | {src} | `{rec.filepath}` |"
        )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, md_path


def execute_batch_delivery(context: bpy.types.Context, base_dir: Path) -> BatchSummary:
    """Execute the full SKU × Multi-Format delivery batch with full state restoration."""
    start_time = time.perf_counter()
    scene = context.scene
    props = scene.sp_delivery

    enabled_skus = [s for s in props.sku_variants if s.enabled]
    sku_entries: list[tuple[str, str, Any | None]] = (
        [(s.sku_code, s.label, s) for s in enabled_skus]
        if enabled_skus
        else [("DEFAULT", "Scene", None)]
    )
    enabled_specs = [sp for sp in props.output_specs if sp.enabled]
    all_sku_cols = [s.collection_toggle for s in props.sku_variants if s.collection_toggle is not None]

    summary = BatchSummary()
    contact_sheet_inputs: list[Path] = []
    snapshot = SceneStateSnapshot(context, enabled_skus)

    try:
        scene.render.resolution_percentage = 100

        with tempfile.TemporaryDirectory(prefix="sp_exr_cache_") as tmp_cache:
            cache_dir = Path(tmp_cache)

            for sku_idx, (sku_code, variant_label, sku_item) in enumerate(sku_entries):
                _apply_sku_state(context, sku_item, all_sku_cols, snapshot.baseline_lighting)

                cache_groups: dict[bool, list[Any]] = {False: [], True: []}
                direct_specs: list[Any] = []
                for spec in enabled_specs:
                    if props.use_exr_master_cache and spec.reframe_mode == "SMART_CROP":
                        cache_groups[bool(spec.transparent_bg)].append(spec)
                    else:
                        direct_specs.append(spec)

                # 1. Process EXR-cached groups: render ONCE and load EXR ONCE into memory
                for transparent_bg, group_specs in cache_groups.items():
                    if not group_specs:
                        continue

                    pending: list[tuple[Any, Path]] = []
                    for spec in group_specs:
                        out_p = _format_output_path(
                            base_dir, props.naming_template, props.organize_by_format,
                            sku_code, variant_label, spec,
                        )
                        if out_p.exists() and not props.allow_overwrite:
                            summary.add_record(sku_code, variant_label, spec, out_p, "SKIPPED_EXISTS", True)
                        else:
                            pending.append((spec, out_p))

                    if not pending:
                        continue

                    master_w = max(sp.width for sp, _ in pending)
                    master_h = max(sp.height for sp, _ in pending)
                    master_exr = cache_dir / f"master_{sku_idx}_{int(transparent_bg)}.exr"

                    scene.render.resolution_x = master_w
                    scene.render.resolution_y = master_h
                    scene.render.film_transparent = transparent_bg
                    _configure_image_settings(scene, "OPEN_EXR", transparent_bg)
                    scene.render.filepath = str(master_exr)
                    bpy.ops.render.render(write_still=True)
                    summary.renders_executed += 1

                    # Load linear EXR once for all derived specs in this group
                    master_rgba, master_cs = _load_rgba_array(master_exr)
                    for spec, out_p in pending:
                        try:
                            _save_derived_output(scene, master_rgba, master_cs, out_p, spec)
                            summary.add_record(sku_code, variant_label, spec, out_p, "OK", True)
                            if spec.file_format != "OPEN_EXR":
                                contact_sheet_inputs.append(out_p)
                        except Exception as exc:
                            summary.add_record(sku_code, variant_label, spec, out_p, "FAILED", True, str(exc))

                # 2. Process direct / true-reframe specs
                for spec in direct_specs:
                    out_p = _format_output_path(
                        base_dir, props.naming_template, props.organize_by_format,
                        sku_code, variant_label, spec,
                    )
                    if out_p.exists() and not props.allow_overwrite:
                        summary.add_record(sku_code, variant_label, spec, out_p, "SKIPPED_EXISTS", False)
                        continue

                    try:
                        scene.render.resolution_x = int(spec.width)
                        scene.render.resolution_y = int(spec.height)
                        scene.render.film_transparent = bool(spec.transparent_bg)
                        if scene.camera is not None:
                            scene.camera.data.sensor_fit = (
                                "HORIZONTAL" if spec.width >= spec.height else "VERTICAL"
                            )
                        _configure_image_settings(scene, spec.file_format, spec.transparent_bg, spec.quality)
                        out_p.parent.mkdir(parents=True, exist_ok=True)
                        scene.render.filepath = str(out_p)
                        bpy.ops.render.render(write_still=True)
                        summary.renders_executed += 1
                        summary.add_record(sku_code, variant_label, spec, out_p, "OK", False)
                        if spec.file_format != "OPEN_EXR":
                            contact_sheet_inputs.append(out_p)
                    except Exception as exc:
                        summary.add_record(sku_code, variant_label, spec, out_p, "FAILED", False, str(exc))

        if props.generate_contact_sheet and contact_sheet_inputs:
            sheet_path = build_contact_sheet(
                image_paths=contact_sheet_inputs,
                output_path=base_dir / "contact_sheet.png",
                columns=props.contact_sheet_columns,
            )
            if sheet_path is not None:
                summary.contact_sheet_path = str(sheet_path)

    finally:
        snapshot.restore()

    summary.elapsed_seconds = time.perf_counter() - start_time
    if props.generate_delivery_report:
        write_delivery_report(base_dir, summary)

    return summary
