"""UI panel for Studio Staging (Lighting Presets & Auto-Framed Turntable)."""

from __future__ import annotations

import bpy

from ...core.ui_helpers import StudioPanelMixin


class SP_PT_studio_staging(StudioPanelMixin, bpy.types.Panel):
    bl_idname = "SP_PT_studio_staging"
    bl_label = "2. Studio Staging"
    pref_toggle_attr = "show_studio_staging"

    def draw(self, context: bpy.types.Context) -> None:
        layout = self.layout
        props = context.scene.sp_staging

        # --- Lighting Preset Switcher ---
        box = layout.box()
        box.label(text="Lighting Preset Switcher", icon="LIGHT_AREA")
        box.prop(props, "active_preset", text="Preset")
        box.operator("sp_staging.apply_lighting_preset", icon="SHADING_RENDERED")

        col = box.column(align=True)
        col.prop(props, "clay_override_enabled")
        if props.clay_override_enabled:
            col.prop(props, "clay_wireframe_mix", slider=True)

        box.separator()
        col = box.column(align=True)
        col.label(text="Optional HDRI Environment", icon="WORLD")
        col.prop(props, "hdri_path", text="")
        if props.hdri_path:
            row = col.row(align=True)
            row.prop(props, "hdri_rotation")
            row.prop(props, "hdri_strength")

        row = box.row(align=True)
        row.prop(props, "new_preset_name", text="")
        row.operator("sp_staging.save_lighting_preset", text="Save", icon="FILE_TICK")

        # --- Auto-Framing & Turntable ---
        box = layout.box()
        box.label(text="Framing & Turntable", icon="CAMERA_DATA")
        box.prop(props, "subject_collection")
        box.prop(props, "frame_fill_percent", slider=True)
        box.operator("sp_staging.auto_frame_camera", icon="VIEW_CAMERA")

        box.separator()
        col = box.column(align=True)
        col.prop(props, "turntable_mode")
        col.prop(props, "turntable_frames")
        col.operator("sp_staging.create_turntable", icon="FILE_REFRESH")


def register() -> None:
    bpy.utils.register_class(SP_PT_studio_staging)


def unregister() -> None:
    bpy.utils.unregister_class(SP_PT_studio_staging)
