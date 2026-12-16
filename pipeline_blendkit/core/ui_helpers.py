"""Shared UI mixins and helpers for consistent N-panel presentation."""

from __future__ import annotations

import bpy

from .paths import extension_root_package

PANEL_CATEGORY = "Pipeline BlendKit"


def get_preferences(context: bpy.types.Context):
    """Return the PipelineBlendKitPreferences instance if registered."""
    root_pkg = extension_root_package(__package__)
    addon = context.preferences.addons.get(root_pkg)
    return addon.preferences if addon else None


class StudioPanelMixin:
    """Base mixin shared by all Pipeline BlendKit 3D Viewport N-panels."""

    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = PANEL_CATEGORY
    bl_options = {"DEFAULT_CLOSED"}

    pref_toggle_attr: str = ""

    @classmethod
    def poll(cls, context: bpy.types.Context) -> bool:
        if not cls.pref_toggle_attr:
            return True
        prefs = get_preferences(context)
        if prefs is None:
            return True
        return bool(getattr(prefs, cls.pref_toggle_attr, True))
