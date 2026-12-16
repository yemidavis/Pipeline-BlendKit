"""Pipeline BlendKit — Modular Blender 4.2+ Extension.

Modules:
    1. cad_prep        — CAD & Mesh Import Cleanup
    2. studio_staging  — Studio Lighting Switcher & Auto-Framed Turntable
    3. batch_delivery  — SKU Variant Matrix, Multi-Format Delivery & Contact Sheets
    4. print_exporter  — Batch STL / 3MF Exporter
"""

from __future__ import annotations

import bpy
from bpy.props import BoolProperty

from . import modules


class PipelineBlendKitPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    show_cad_prep: BoolProperty(
        name="CAD Prep",
        description="Show the CAD & Mesh Cleanup panel",
        default=True,
    )
    show_studio_staging: BoolProperty(
        name="Studio Staging",
        description="Show the Studio Lighting & Turntable panel",
        default=True,
    )
    show_batch_delivery: BoolProperty(
        name="Batch Delivery",
        description="Show the SKU Matrix & Multi-Format Delivery panel",
        default=True,
    )
    show_print_exporter: BoolProperty(
        name="Print Exporter",
        description="Show the Batch STL / 3MF Exporter panel",
        default=True,
    )

    def draw(self, context: bpy.types.Context) -> None:
        layout = self.layout
        box = layout.box()
        box.label(text="Enabled Panels", icon="PREFERENCES")
        col = box.column(align=True)
        col.prop(self, "show_cad_prep")
        col.prop(self, "show_studio_staging")
        col.prop(self, "show_batch_delivery")
        col.prop(self, "show_print_exporter")


def register() -> None:
    bpy.utils.register_class(PipelineBlendKitPreferences)
    modules.register()


def unregister() -> None:
    modules.unregister()
    bpy.utils.unregister_class(PipelineBlendKitPreferences)
