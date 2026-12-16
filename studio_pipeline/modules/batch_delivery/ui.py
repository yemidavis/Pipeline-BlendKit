"""UI panel and UILists for Batch Delivery & SKU Variant Matrix."""

from __future__ import annotations

import bpy

from ...core.ui_helpers import StudioPanelMixin


class SP_UL_sku_variants(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        row = layout.row(align=True)
        row.prop(item, "enabled", text="")
        row.prop(item, "sku_code", text="", emboss=False)
        row.prop(item, "label", text="", emboss=False)


class SP_UL_output_specs(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        row = layout.row(align=True)
        row.prop(item, "enabled", text="")
        row.prop(item, "spec_name", text="", emboss=False)
        row.label(text=f"{item.file_format} {item.width}×{item.height}")


class SP_PT_batch_delivery(StudioPanelMixin, bpy.types.Panel):
    bl_idname = "SP_PT_batch_delivery"
    bl_label = "3. Batch Delivery"
    pref_toggle_attr = "show_batch_delivery"

    def draw(self, context: bpy.types.Context) -> None:
        layout = self.layout
        props = context.scene.sp_delivery

        # --- SKU Variants ---
        box = layout.box()
        box.label(text="SKU / Colorway Variants (Optional)", icon="MATERIAL")
        row = box.row()
        row.template_list(
            "SP_UL_sku_variants",
            "",
            props,
            "sku_variants",
            props,
            "active_sku_index",
            rows=3,
        )
        col = row.column(align=True)
        col.operator("sp_delivery.add_sku", icon="ADD", text="")
        col.operator("sp_delivery.remove_sku", icon="REMOVE", text="")

        if props.sku_variants and 0 <= props.active_sku_index < len(props.sku_variants):
            sku = props.sku_variants[props.active_sku_index]
            sub = box.column(align=True)
            sub.prop(sku, "target_object")
            sub.prop(sku, "material_override")
            sub.prop(sku, "collection_toggle")
            sub.prop(sku, "lighting_preset")

        # --- Output Specifications ---
        box = layout.box()
        row = box.row(align=True)
        row.label(text="Output Formats & Aspect Ratios", icon="IMAGE_DATA")
        row.operator("sp_delivery.load_default_pack", text="Standard Pack", icon="PRESET")

        row = box.row()
        row.template_list(
            "SP_UL_output_specs",
            "",
            props,
            "output_specs",
            props,
            "active_spec_index",
            rows=3,
        )
        col = row.column(align=True)
        col.operator("sp_delivery.add_spec", icon="ADD", text="")
        col.operator("sp_delivery.remove_spec", icon="REMOVE", text="")

        if props.output_specs and 0 <= props.active_spec_index < len(props.output_specs):
            spec = props.output_specs[props.active_spec_index]
            sub = box.column(align=True)
            sub.prop(spec, "file_format")
            sub.prop(spec, "aspect_ratio")
            row = sub.row(align=True)
            row.prop(spec, "width")
            row.prop(spec, "height")
            if spec.file_format == "JPEG":
                sub.prop(spec, "quality", slider=True)
            sub.prop(spec, "transparent_bg")
            sub.prop(spec, "reframe_mode")

        # --- Client Delivery Profiles ---
        box = layout.box()
        box.label(text="Client Delivery Profiles", icon="FILE_FOLDER")
        row = box.row(align=True)
        row.prop(props, "profile_name", text="")
        row.operator("sp_delivery.save_profile", text="Save", icon="FILE_TICK")
        row = box.row(align=True)
        row.prop(props, "saved_profiles", text="")
        row.operator("sp_delivery.load_profile", text="Load", icon="IMPORT")

        # --- Delivery Settings & Execution ---
        box = layout.box()
        box.label(text="Delivery Settings", icon="OUTPUT")
        box.prop(props, "output_dir")
        box.prop(props, "naming_template")
        col = box.column(align=True)
        col.prop(props, "use_exr_master_cache")
        col.prop(props, "organize_by_format")
        col.prop(props, "allow_overwrite")
        col.prop(props, "generate_contact_sheet")
        if props.generate_contact_sheet:
            col.prop(props, "contact_sheet_columns")
        col.prop(props, "generate_delivery_report")

        layout.operator("sp_delivery.run_batch", icon="RENDER_STILL")

        if props.last_report:
            status = layout.box()
            status.label(text=props.last_report, icon="INFO")


_CLASSES = (
    SP_UL_sku_variants,
    SP_UL_output_specs,
    SP_PT_batch_delivery,
)


def register() -> None:
    for cls in _CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
