"""Scene properties for Studio Staging (Lighting Switcher & Auto-Framed Turntable)."""

from __future__ import annotations

import math

import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)

from . import presets

# Module-level cache prevents Blender EnumProperty dynamic string garbage collection bugs
_PRESET_ENUM_CACHE: list[tuple[str, str, str]] = []


def _preset_enum_items(self, context):
    global _PRESET_ENUM_CACHE
    _PRESET_ENUM_CACHE = presets.get_available_preset_items()
    return _PRESET_ENUM_CACHE


def _on_clay_toggle(self, context: bpy.types.Context) -> None:
    if context is not None and context.view_layer is not None:
        presets.set_clay_override(
            context,
            enabled=self.clay_override_enabled,
            wireframe_mix=self.clay_wireframe_mix,
        )


class StudioStagingSettings(bpy.types.PropertyGroup):
    # --- Lighting Presets ---
    active_preset: EnumProperty(
        name="Lighting Preset",
        items=_preset_enum_items,
    )
    new_preset_name: StringProperty(
        name="Preset Name",
        default="Custom_Studio",
    )
    clay_override_enabled: BoolProperty(
        name="Clay / Wireframe Override",
        description="Toggle view layer material override without altering object materials",
        default=False,
        update=_on_clay_toggle,
    )
    clay_wireframe_mix: FloatProperty(
        name="Wireframe Mix",
        description="Blend amount of wireframe lines over the clay material (0 = pure clay)",
        default=0.25,
        min=0.0,
        max=1.0,
        update=_on_clay_toggle,
    )
    previous_override_material: StringProperty(
        name="Previous Override Material",
        default="",
        options={"HIDDEN"},
    )
    managed_rig_collection: StringProperty(
        name="Rig Collection",
        description="Dedicated collection swapped when switching lighting presets",
        default="_STUDIO_RIG",
    )

    # --- Optional HDRI Environment ---
    hdri_path: StringProperty(
        name="HDRI File",
        description="Optional .exr / .hdr environment texture applied to World shader",
        subtype="FILE_PATH",
        default="",
        options={"PATH_SUPPORTS_BLEND_RELATIVE"},
    )
    hdri_rotation: FloatProperty(
        name="HDRI Z-Rotation",
        subtype="ANGLE",
        default=0.0,
        min=-math.tau,
        max=math.tau,
    )
    hdri_strength: FloatProperty(
        name="HDRI Strength",
        default=1.0,
        min=0.0,
        max=20.0,
    )

    # --- Auto-Framing & Turntable ---
    subject_collection: PointerProperty(
        name="Subject Collection",
        description="Product mesh collection used for bounding-sphere framing and turntable (leave empty for selection)",
        type=bpy.types.Collection,
    )
    frame_fill_percent: FloatProperty(
        name="Frame Fill %",
        description="Percentage of the camera frame filled by the subject's bounding sphere",
        default=75.0,
        min=20.0,
        max=95.0,
        subtype="PERCENTAGE",
    )
    hero_elevation_deg: FloatProperty(
        name="Default Elevation",
        description="Default vertical angle used when creating or resetting camera direction",
        default=20.0,
        min=-80.0,
        max=85.0,
    )
    turntable_frames: IntProperty(
        name="Turntable Frames",
        description="Number of frames for a seamless 360-degree linear loop",
        default=120,
        min=12,
        max=1200,
    )
    turntable_mode: EnumProperty(
        name="Rotation Mode",
        items=[
            ("CAMERA", "Orbit Camera", "Orbit the camera around the product (lighting stays fixed)"),
            ("OBJECT", "Rotate Product", "Rotate the product rig in place (lighting stays fixed)"),
        ],
        default="CAMERA",
    )


def register() -> None:
    bpy.utils.register_class(StudioStagingSettings)
    bpy.types.Scene.sp_staging = PointerProperty(type=StudioStagingSettings)


def unregister() -> None:
    del bpy.types.Scene.sp_staging
    bpy.utils.unregister_class(StudioStagingSettings)
