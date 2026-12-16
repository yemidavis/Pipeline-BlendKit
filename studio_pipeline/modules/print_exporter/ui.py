"""UI panel for Batch STL / 3MF Print Exporter."""

from __future__ import annotations

import bpy

from ...core.ui_helpers import StudioPanelMixin


class SP_PT_print_exporter(StudioPanelMixin, bpy.types.Panel):
    bl_idname = "SP_PT_print_exporter"
    bl_label = "4. Print Exporter"
    pref_toggle_attr = "show_print_exporter"

    def draw(self, context: bpy.types.Context) -> None:
        layout = self.layout
        props = context.scene.sp_print_export

        box = layout.box()
        box.label(text="Source & Format", icon="EXPORT")
        box.prop(props, "source_collection")
        if props.source_collection is None:
            box.label(text="Fallback: Exports selected MESH objects", icon="INFO")
        else:
            box.prop(props, "include_subcollections")
        box.prop(props, "skip_hidden")
        box.prop(props, "export_format")
        box.prop(props, "output_dir")

        box = layout.box()
        box.label(text="Geometry & Units", icon="MOD_SOLIDIFY")
        col = box.column(align=True)
        col.prop(props, "apply_modifiers")
        col.prop(props, "center_on_z0")
        col.prop(props, "auto_mm_from_scene_units")
        if not props.auto_mm_from_scene_units:
            col.prop(props, "unit_scale_mm")
        col.prop(props, "organize_subfolders")

        layout.operator("sp_print.batch_export", icon="EXPORT")


def register() -> None:
    bpy.utils.register_class(SP_PT_print_exporter)


def unregister() -> None:
    bpy.utils.unregister_class(SP_PT_print_exporter)
