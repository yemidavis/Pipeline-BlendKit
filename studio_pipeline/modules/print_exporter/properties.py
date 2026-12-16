"""Scene properties for Batch STL / 3MF Exporter."""

from __future__ import annotations

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, PointerProperty, StringProperty


class PrintExportSettings(bpy.types.PropertyGroup):
    source_collection: PointerProperty(
        name="Source Collection",
        description="Collection containing individual printable parts to export (leave empty to export selected meshes)",
        type=bpy.types.Collection,
    )
    include_subcollections: BoolProperty(
        name="Include Sub-Collections",
        description="Recursively export mesh objects inside child collections",
        default=True,
    )
    skip_hidden: BoolProperty(
        name="Skip Hidden Objects",
        description="Ignore objects hidden in viewport or disabled for render",
        default=True,
    )
    export_format: EnumProperty(
        name="Format",
        items=[
            ("STL", "STL (Binary)", "Fast binary STL export in millimetres"),
            ("3MF", "3MF", "Spec-compliant 3MF archive with millimetre units and metadata"),
            ("BOTH", "Both STL & 3MF", "Export both formats into separate subfolders"),
        ],
        default="3MF",
    )
    output_dir: StringProperty(
        name="Export Folder",
        subtype="DIR_PATH",
        default="//exports/print/",
        options={"PATH_SUPPORTS_BLEND_RELATIVE"},
    )
    apply_modifiers: BoolProperty(
        name="Apply Modifiers (Non-Destructive)",
        description="Evaluate modifiers via dependency graph without altering scene objects",
        default=True,
    )
    center_on_z0: BoolProperty(
        name="Center Parts on Z=0 Build Plane",
        description="Place each exported part centered in XY and resting flat at Z=0",
        default=True,
    )
    auto_mm_from_scene_units: BoolProperty(
        name="Auto-Convert Scene Units to mm",
        description="Automatically convert Blender units to millimetres using Scene Unit Scale",
        default=True,
    )
    unit_scale_mm: FloatProperty(
        name="Manual Scale Multiplier",
        description="Custom scale multiplier applied when Auto-Convert is disabled (1000.0 = metres to mm)",
        default=1000.0,
        min=0.001,
        max=100000.0,
    )
    organize_subfolders: BoolProperty(
        name="Organise by Format Subfolder",
        description="Write STL files into stl/ and 3MF files into 3mf/ subfolders",
        default=True,
    )


def register() -> None:
    bpy.utils.register_class(PrintExportSettings)
    bpy.types.Scene.sp_print_export = PointerProperty(type=PrintExportSettings)


def unregister() -> None:
    del bpy.types.Scene.sp_print_export
    bpy.utils.unregister_class(PrintExportSettings)
