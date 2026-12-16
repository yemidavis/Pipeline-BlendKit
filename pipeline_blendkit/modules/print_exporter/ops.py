"""Operators for Batch STL / 3MF Print Exporter."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import bpy
from mathutils import Matrix, Vector

from ...core.depsgraph_utils import evaluated_mesh, mesh_bounds
from ...core.paths import resolve_output_dir, sanitize_filename
from .stl_writer import write_mesh_to_stl
from .threemf_writer import write_mesh_to_3mf


def _unique_stem(base_stem: str, used: set[str]) -> str:
    candidate = base_stem
    counter = 1
    while candidate.lower() in used:
        candidate = f"{base_stem}_{counter:02d}"
        counter += 1
    used.add(candidate.lower())
    return candidate


def _collect_export_objects(
    context: bpy.types.Context,
    props,
) -> list[bpy.types.Object]:
    if props.source_collection is not None:
        raw_objs = (
            props.source_collection.all_objects
            if props.include_subcollections
            else props.source_collection.objects
        )
    else:
        raw_objs = context.selected_objects

    seen: set[int] = set()
    result: list[bpy.types.Object] = []
    for obj in raw_objs:
        ptr = obj.as_pointer()
        if ptr in seen or obj.type != "MESH":
            continue
        seen.add(ptr)
        if props.skip_hidden and (obj.hide_viewport or obj.hide_render or obj.hide_get()):
            continue
        result.append(obj)
    return result


@contextmanager
def _prepare_export_mesh(
    obj: bpy.types.Object,
    depsgraph: bpy.types.Depsgraph,
    apply_modifiers: bool,
    scale_mm: float,
    center_on_z0: bool,
) -> Iterator[bpy.types.Mesh]:
    """Yield a temporary mm-scaled, optionally Z=0-centered mesh without mutating the scene."""
    if apply_modifiers:
        cm = evaluated_mesh(obj, depsgraph=depsgraph, preserve_all_data_layers=False)
    else:
        @contextmanager
        def _raw_copy() -> Iterator[bpy.types.Mesh]:
            temp = obj.data.copy()
            try:
                yield temp
            finally:
                bpy.data.meshes.remove(temp)

        cm = _raw_copy()

    with cm as temp_mesh:
        if temp_mesh.vertices:
            bake_matrix = Matrix.Scale(scale_mm, 4) @ obj.matrix_world
            temp_mesh.transform(bake_matrix)

            if bake_matrix.determinant() < 0.0:
                temp_mesh.flip_normals()

            if center_on_z0:
                min_v, max_v = mesh_bounds(temp_mesh)
                offset = Vector((
                    -(min_v.x + max_v.x) * 0.5,
                    -(min_v.y + max_v.y) * 0.5,
                    -min_v.z,
                ))
                temp_mesh.transform(Matrix.Translation(offset))

        yield temp_mesh


class SP_OT_print_batch_export(bpy.types.Operator):
    bl_idname = "sp_print.batch_export"
    bl_label = "Batch Export Printable Parts"
    bl_description = "Export each mesh in the source collection (or selection) as STL and/or 3MF centered on Z=0"
    bl_options = {"REGISTER"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        props = context.scene.sp_print_export

        try:
            base_dir = resolve_output_dir(props.output_dir)
        except ValueError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}

        objects = _collect_export_objects(context, props)
        if not objects:
            source_desc = (
                f"collection '{props.source_collection.name}'"
                if props.source_collection
                else "current selection"
            )
            self.report({"WARNING"}, f"No exportable mesh objects found in {source_desc}.")
            return {"CANCELLED"}

        scale_mm = (
            1000.0 * context.scene.unit_settings.scale_length
            if props.auto_mm_from_scene_units
            else props.unit_scale_mm
        )
        export_stl = props.export_format in {"STL", "BOTH"}
        export_3mf = props.export_format in {"3MF", "BOTH"}

        stl_dir = base_dir / "stl" if props.organize_subfolders else base_dir
        threemf_dir = base_dir / "3mf" if props.organize_subfolders else base_dir

        depsgraph = context.evaluated_depsgraph_get()
        used_stems: set[str] = set()
        exported_parts = 0
        skipped_empty = 0
        total_tris = 0

        for obj in objects:
            stem = _unique_stem(sanitize_filename(obj.name, fallback="part"), used_stems)
            with _prepare_export_mesh(
                obj=obj,
                depsgraph=depsgraph,
                apply_modifiers=props.apply_modifiers,
                scale_mm=scale_mm,
                center_on_z0=props.center_on_z0,
            ) as export_mesh:
                if not export_mesh.polygons:
                    skipped_empty += 1
                    continue

                part_tris = 0
                if export_stl:
                    _, part_tris = write_mesh_to_stl(
                        export_mesh,
                        stl_dir / f"{stem}.stl",
                        header_text=f"Pipeline BlendKit - {obj.name} (mm)",
                    )
                if export_3mf:
                    _, part_tris = write_mesh_to_3mf(
                        export_mesh,
                        threemf_dir / f"{stem}.3mf",
                        object_name=obj.name,
                        unit="millimeter",
                    )

                exported_parts += 1
                total_tris += part_tris

        if exported_parts == 0:
            self.report({"WARNING"}, "No non-empty meshes were exported.")
            return {"CANCELLED"}

        msg = f"Exported {exported_parts} part(s) ({total_tris:,} tris) to {base_dir}"
        if skipped_empty:
            msg += f" — skipped {skipped_empty} empty mesh(es)"
        self.report({"INFO"}, msg)
        return {"FINISHED"}


def register() -> None:
    bpy.utils.register_class(SP_OT_print_batch_export)


def unregister() -> None:
    bpy.utils.unregister_class(SP_OT_print_batch_export)
