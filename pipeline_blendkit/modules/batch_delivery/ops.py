"""Operators for SKU Variant Matrix, Multi-Format Delivery, Profiles & Contact Sheets."""

from __future__ import annotations

import bpy

from ...core import preset_io
from ...core.paths import resolve_output_dir
from . import engine
from .properties import DELIVERY_PRESET_CATEGORY

_STANDARD_CLIENT_PACK = (
    {
        "spec_name": "Print_3x2_TIFF",
        "file_format": "TIFF",
        "aspect_ratio": "3_2",
        "width": 3600,
        "height": 2400,
        "quality": 100,
        "transparent_bg": False,
        "reframe_mode": "SMART_CROP",
    },
    {
        "spec_name": "Web_16x9_JPG",
        "file_format": "JPEG",
        "aspect_ratio": "16_9",
        "width": 1920,
        "height": 1080,
        "quality": 92,
        "transparent_bg": False,
        "reframe_mode": "SMART_CROP",
    },
    {
        "spec_name": "Deck_1x1_PNG_Alpha",
        "file_format": "PNG",
        "aspect_ratio": "1_1",
        "width": 2000,
        "height": 2000,
        "quality": 100,
        "transparent_bg": True,
        "reframe_mode": "SMART_CROP",
    },
    {
        "spec_name": "Social_4x5_JPG",
        "file_format": "JPEG",
        "aspect_ratio": "4_5",
        "width": 1080,
        "height": 1350,
        "quality": 90,
        "transparent_bg": False,
        "reframe_mode": "SMART_CROP",
    },
)


class SP_OT_delivery_add_sku(bpy.types.Operator):
    bl_idname = "sp_delivery.add_sku"
    bl_label = "Add SKU Variant"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        props = context.scene.sp_delivery
        item = props.sku_variants.add()
        idx = len(props.sku_variants)
        item.sku_code = f"SKU-{idx:03d}"
        item.label = f"Variant_{idx:02d}"
        props.active_sku_index = idx - 1
        return {"FINISHED"}


class SP_OT_delivery_remove_sku(bpy.types.Operator):
    bl_idname = "sp_delivery.remove_sku"
    bl_label = "Remove SKU Variant"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        props = context.scene.sp_delivery
        if props.sku_variants and 0 <= props.active_sku_index < len(props.sku_variants):
            props.sku_variants.remove(props.active_sku_index)
            props.active_sku_index = max(0, props.active_sku_index - 1)
        return {"FINISHED"}


class SP_OT_delivery_add_spec(bpy.types.Operator):
    bl_idname = "sp_delivery.add_spec"
    bl_label = "Add Output Spec"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        props = context.scene.sp_delivery
        item = props.output_specs.add()
        idx = len(props.output_specs)
        item.spec_name = f"Output_{idx:02d}"
        props.active_spec_index = idx - 1
        return {"FINISHED"}


class SP_OT_delivery_remove_spec(bpy.types.Operator):
    bl_idname = "sp_delivery.remove_spec"
    bl_label = "Remove Output Spec"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        props = context.scene.sp_delivery
        if props.output_specs and 0 <= props.active_spec_index < len(props.output_specs):
            props.output_specs.remove(props.active_spec_index)
            props.active_spec_index = max(0, props.active_spec_index - 1)
        return {"FINISHED"}


class SP_OT_delivery_load_default_pack(bpy.types.Operator):
    bl_idname = "sp_delivery.load_default_pack"
    bl_label = "Load Standard Client Pack"
    bl_description = "Populate Print TIFF, Web 16:9 JPEG, Transparent Deck PNG, and Social 4:5 JPEG specs"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        props = context.scene.sp_delivery
        props.output_specs.clear()
        for cfg in _STANDARD_CLIENT_PACK:
            spec = props.output_specs.add()
            spec.spec_name = cfg["spec_name"]
            spec.file_format = cfg["file_format"]
            spec.aspect_ratio = cfg["aspect_ratio"]
            spec.width = cfg["width"]
            spec.height = cfg["height"]
            spec.quality = cfg["quality"]
            spec.transparent_bg = cfg["transparent_bg"]
            spec.reframe_mode = cfg["reframe_mode"]
        props.active_spec_index = 0
        self.report({"INFO"}, f"Loaded {len(_STANDARD_CLIENT_PACK)} standard client output specs.")
        return {"FINISHED"}


class SP_OT_delivery_save_profile(bpy.types.Operator):
    bl_idname = "sp_delivery.save_profile"
    bl_label = "Save Client Delivery Profile"
    bl_description = "Save current output specs and delivery settings as a reusable JSON profile"
    bl_options = {"REGISTER"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        props = context.scene.sp_delivery
        name = props.profile_name.strip()
        if not name:
            self.report({"ERROR"}, "Profile name cannot be empty.")
            return {"CANCELLED"}

        data = {
            "naming_template": props.naming_template,
            "use_exr_master_cache": bool(props.use_exr_master_cache),
            "organize_by_format": bool(props.organize_by_format),
            "generate_contact_sheet": bool(props.generate_contact_sheet),
            "contact_sheet_columns": int(props.contact_sheet_columns),
            "generate_delivery_report": bool(props.generate_delivery_report),
            "output_specs": [
                {
                    "enabled": bool(sp.enabled),
                    "spec_name": sp.spec_name,
                    "file_format": sp.file_format,
                    "aspect_ratio": sp.aspect_ratio,
                    "width": int(sp.width),
                    "height": int(sp.height),
                    "quality": int(sp.quality),
                    "transparent_bg": bool(sp.transparent_bg),
                    "reframe_mode": sp.reframe_mode,
                }
                for sp in props.output_specs
            ],
        }
        preset_io.save_preset(DELIVERY_PRESET_CATEGORY, name, data)
        self.report({"INFO"}, f"Saved delivery profile: {name}")
        return {"FINISHED"}


class SP_OT_delivery_load_profile(bpy.types.Operator):
    bl_idname = "sp_delivery.load_profile"
    bl_label = "Load Client Delivery Profile"
    bl_description = "Restore output specs and delivery settings from a saved JSON profile"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        props = context.scene.sp_delivery
        name = props.saved_profiles
        if not name or name == "NONE":
            self.report({"WARNING"}, "No saved delivery profile selected.")
            return {"CANCELLED"}

        data = preset_io.load_preset(DELIVERY_PRESET_CATEGORY, name)
        props.naming_template = data.get("naming_template", props.naming_template)
        props.use_exr_master_cache = bool(data.get("use_exr_master_cache", True))
        props.organize_by_format = bool(data.get("organize_by_format", True))
        props.generate_contact_sheet = bool(data.get("generate_contact_sheet", True))
        props.contact_sheet_columns = int(data.get("contact_sheet_columns", 3))
        props.generate_delivery_report = bool(data.get("generate_delivery_report", True))

        props.output_specs.clear()
        for cfg in data.get("output_specs", []):
            spec = props.output_specs.add()
            spec.enabled = bool(cfg.get("enabled", True))
            spec.spec_name = cfg.get("spec_name", "Output")
            spec.file_format = cfg.get("file_format", "JPEG")
            spec.aspect_ratio = cfg.get("aspect_ratio", "CUSTOM")
            spec.width = int(cfg.get("width", 1920))
            spec.height = int(cfg.get("height", 1080))
            spec.quality = int(cfg.get("quality", 92))
            spec.transparent_bg = bool(cfg.get("transparent_bg", False))
            spec.reframe_mode = cfg.get("reframe_mode", "SMART_CROP")

        props.active_spec_index = 0
        self.report({"INFO"}, f"Loaded delivery profile '{name}' ({len(props.output_specs)} specs).")
        return {"FINISHED"}


class SP_OT_delivery_run_batch(bpy.types.Operator):
    bl_idname = "sp_delivery.run_batch"
    bl_label = "Run Batch Delivery"
    bl_description = "Render all enabled SKU variants across configured formats/aspect ratios"
    bl_options = {"REGISTER"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        scene = context.scene
        props = scene.sp_delivery

        if scene.camera is None:
            self.report({"ERROR"}, "Scene has no active camera. Add or auto-frame a camera first.")
            return {"CANCELLED"}

        enabled_specs = [sp for sp in props.output_specs if sp.enabled]
        if not enabled_specs:
            self.report({"ERROR"}, "Add and enable at least one Output Spec (or click 'Standard Pack').")
            return {"CANCELLED"}

        try:
            base_dir = resolve_output_dir(props.output_dir)
        except ValueError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}

        summary = engine.execute_batch_delivery(context, base_dir)

        msg = (
            f"Done in {summary.elapsed_seconds:.1f}s: "
            f"{summary.outputs_written} written ({summary.renders_executed} render(s))"
        )
        if summary.outputs_skipped:
            msg += f", {summary.outputs_skipped} skipped"
        if summary.outputs_failed:
            msg += f", {summary.outputs_failed} FAILED"
        if summary.contact_sheet_path:
            msg += " + contact sheet"

        props.last_report = msg
        self.report({"INFO" if summary.outputs_failed == 0 else "WARNING"}, msg)
        return {"FINISHED"}


_CLASSES = (
    SP_OT_delivery_add_sku,
    SP_OT_delivery_remove_sku,
    SP_OT_delivery_add_spec,
    SP_OT_delivery_remove_spec,
    SP_OT_delivery_load_default_pack,
    SP_OT_delivery_save_profile,
    SP_OT_delivery_load_profile,
    SP_OT_delivery_run_batch,
)


def register() -> None:
    for cls in _CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
