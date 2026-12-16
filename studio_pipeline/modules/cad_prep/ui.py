"""UI panel for CAD & Mesh Import Cleanup."""

from __future__ import annotations

import bpy

from ...core.ui_helpers import StudioPanelMixin


class SP_PT_cad_prep(StudioPanelMixin, bpy.types.Panel):
    bl_idname = "SP_PT_cad_prep"
    bl_label = "1. CAD Prep"
    pref_toggle_attr = "show_cad_prep"

    def draw(self, context: bpy.types.Context) -> None:
        layout = self.layout
        props = context.scene.sp_cad_prep

        # --- Auto-Cleanup Pipeline ---
        box = layout.box()
        box.label(text="Auto-Cleanup Pipeline", icon="MESH_DATA")
        col = box.column(align=True)
        col.prop(props, "preserve_custom_normals")
        col.prop(props, "merge_distance")
        col.prop(props, "remove_loose_geometry")
        col.prop(props, "apply_scale_rotation")
        col.prop(props, "add_weighted_normals")
        box.operator("sp_cad.auto_cleanup", icon="BRUSH_DATA")

        # --- Hierarchy Flattener & Renamer ---
        box = layout.box()
        box.label(text="Hierarchy & Naming", icon="OUTLINER")
        col = box.column(align=True)
        col.prop(props, "target_collection")
        col.prop(props, "preserve_non_empty_parents")
        col.prop(props, "standardize_names")
        if props.standardize_names:
            col.prop(props, "name_prefix")
            if props.name_prefix == "CUSTOM":
                col.prop(props, "custom_prefix")
        box.operator("sp_cad.flatten_hierarchy", icon="OUTLINER_OB_EMPTY")

        # --- Material Deduplicator ---
        box = layout.box()
        box.label(text="Material Deduplicator", icon="MATERIAL")
        col = box.column(align=True)
        col.prop(props, "material_scope")
        col.prop(props, "deduplicate_by_shader_hash")
        col.prop(props, "purge_unused_materials")
        box.operator("sp_cad.deduplicate_materials", icon="NODETREE")

        if props.last_report:
            status = layout.box()
            status.label(text=props.last_report, icon="INFO")


def register() -> None:
    bpy.utils.register_class(SP_PT_cad_prep)


def unregister() -> None:
    bpy.utils.unregister_class(SP_PT_cad_prep)
