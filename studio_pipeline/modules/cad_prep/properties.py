"""Scene properties for CAD & Mesh Import Cleanup."""

from __future__ import annotations

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, PointerProperty, StringProperty


class CADPrepSettings(bpy.types.PropertyGroup):
    # --- Auto-Cleanup Pipeline ---
    preserve_custom_normals: BoolProperty(
        name="Preserve Custom Split Normals",
        description="Skip vertex merge and normal recalc on CAD meshes with baked custom split normals",
        default=True,
    )
    merge_distance: FloatProperty(
        name="Merge Distance",
        description="Threshold for merging overlapping/duplicate vertices when safe",
        default=0.0001,
        min=0.0,
        max=0.1,
        precision=5,
        subtype="DISTANCE",
    )
    remove_loose_geometry: BoolProperty(
        name="Remove Loose & Degenerate Geo",
        description="Delete loose vertices/edges and dissolve zero-area degenerate faces",
        default=True,
    )
    apply_scale_rotation: BoolProperty(
        name="Apply Scale & Rotation",
        description="Bake scale and rotation on single-user meshes (skips shared instances safely)",
        default=True,
    )
    add_weighted_normals: BoolProperty(
        name="Setup Weighted Normals",
        description="Enable smooth shading and add Weighted Normal modifier where custom normals are absent",
        default=False,
    )

    # --- Hierarchy Flattener & Renamer ---
    target_collection: PointerProperty(
        name="Target Collection",
        description="Optional collection to consolidate flattened meshes into",
        type=bpy.types.Collection,
    )
    preserve_non_empty_parents: BoolProperty(
        name="Preserve Non-Empty Parents",
        description="Only strip Empty/null hierarchy nodes while keeping meaningful mesh/rig parents",
        default=True,
    )
    standardize_names: BoolProperty(
        name="Standardise Object Names",
        description="Apply consistent prefix and clean illegal/messy CAD characters",
        default=True,
    )
    name_prefix: EnumProperty(
        name="Prefix",
        items=[
            ("GEO_", "GEO_", "General geometry prefix"),
            ("PCB_", "PCB_", "Printed circuit board / electronics prefix"),
            ("CTRL_", "CTRL_", "Control / rig empty prefix"),
            ("CUSTOM", "Custom", "Use custom prefix string"),
        ],
        default="GEO_",
    )
    custom_prefix: StringProperty(
        name="Custom Prefix",
        default="PART_",
    )

    # --- Material Deduplicator ---
    material_scope: EnumProperty(
        name="Scope",
        items=[
            ("SCENE", "All Materials", "Deduplicate across all materials in the .blend file"),
            ("SELECTED", "Selected Objects", "Only deduplicate materials used by selected objects"),
        ],
        default="SCENE",
    )
    deduplicate_by_shader_hash: BoolProperty(
        name="Verify Material Equivalence",
        description="Hash Principled BSDF properties and image textures before merging .001 duplicates",
        default=True,
    )
    purge_unused_materials: BoolProperty(
        name="Purge Unused Materials",
        description="Remove zero-user material data blocks after consolidation",
        default=True,
    )

    # --- Status ---
    last_report: StringProperty(
        name="Last Report",
        default="",
    )


def register() -> None:
    bpy.utils.register_class(CADPrepSettings)
    bpy.types.Scene.sp_cad_prep = PointerProperty(type=CADPrepSettings)


def unregister() -> None:
    del bpy.types.Scene.sp_cad_prep
    bpy.utils.unregister_class(CADPrepSettings)
