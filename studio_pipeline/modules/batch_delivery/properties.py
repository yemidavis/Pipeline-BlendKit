"""Scene properties for SKU Variant Matrix, Multi-Format Delivery & Contact Sheets."""

from __future__ import annotations

import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)

from ...core import preset_io

DELIVERY_PRESET_CATEGORY = "delivery"

ASPECT_RATIOS: dict[str, tuple[int, int]] = {
    "16_9": (16, 9),
    "1_1": (1, 1),
    "4_5": (4, 5),
    "3_2": (3, 2),
    "9_16": (9, 16),
}

_PROFILE_ENUM_CACHE: list[tuple[str, str, str]] = []


def _profile_enum_items(self, context):
    global _PROFILE_ENUM_CACHE
    names = preset_io.list_presets(DELIVERY_PRESET_CATEGORY)
    if not names:
        _PROFILE_ENUM_CACHE = [("NONE", "(No Saved Profiles)", "Save a profile first")]
    else:
        _PROFILE_ENUM_CACHE = [(n, n, f"Load client delivery profile '{n}'") for n in names]
    return _PROFILE_ENUM_CACHE


def _on_aspect_or_width_change(self, context) -> None:
    ratio = ASPECT_RATIOS.get(self.aspect_ratio)
    if ratio is None:
        return
    rw, rh = ratio
    computed_h = max(32, int(round(self.width * (rh / rw))))
    if self.height != computed_h:
        self.height = computed_h


class SKUVariantItem(bpy.types.PropertyGroup):
    enabled: BoolProperty(name="Enabled", default=True)
    sku_code: StringProperty(name="SKU Code", default="SKU-001")
    label: StringProperty(name="Variant Name", default="Default")
    target_object: PointerProperty(
        name="Target Object",
        description="Optional object whose first material slot is swapped for this SKU",
        type=bpy.types.Object,
    )
    material_override: PointerProperty(
        name="Material",
        description="Material applied to Target Object for this SKU",
        type=bpy.types.Material,
    )
    collection_toggle: PointerProperty(
        name="Collection",
        description="Optional collection made visible exclusively for this SKU",
        type=bpy.types.Collection,
    )
    lighting_preset: StringProperty(
        name="Lighting Preset ID",
        description="Optional Studio Staging preset ID (e.g. HIGH_KEY, DARK_MOODY) applied for this SKU",
        default="",
    )


class DeliveryOutputSpec(bpy.types.PropertyGroup):
    enabled: BoolProperty(name="Enabled", default=True)
    spec_name: StringProperty(name="Spec Name", default="Web_16x9_JPG")
    file_format: EnumProperty(
        name="Format",
        items=[
            ("PNG", "PNG", "Lossless PNG with optional alpha"),
            ("JPEG", "JPEG", "Compressed JPEG for web/social"),
            ("TIFF", "TIFF", "16-bit TIFF for print"),
            ("OPEN_EXR", "OpenEXR", "32-bit float linear OpenEXR"),
        ],
        default="JPEG",
    )
    aspect_ratio: EnumProperty(
        name="Aspect Ratio",
        items=[
            ("16_9", "16:9", "Widescreen landscape"),
            ("1_1", "1:1", "Square social"),
            ("4_5", "4:5", "Portrait social"),
            ("3_2", "3:2", "Print / photo landscape"),
            ("9_16", "9:16", "Vertical / Reels / Stories"),
            ("CUSTOM", "Custom", "Custom pixel dimensions"),
        ],
        default="16_9",
        update=_on_aspect_or_width_change,
    )
    width: IntProperty(
        name="Width",
        default=1920,
        min=32,
        max=16384,
        update=_on_aspect_or_width_change,
    )
    height: IntProperty(name="Height", default=1080, min=32, max=16384)
    quality: IntProperty(
        name="Quality",
        description="JPEG compression quality (0–100)",
        default=92,
        min=10,
        max=100,
        subtype="PERCENTAGE",
    )
    transparent_bg: BoolProperty(name="Transparent Background", default=False)
    reframe_mode: EnumProperty(
        name="Reframe Mode",
        items=[
            ("SMART_CROP", "Smart Crop (Fast)", "Derive from EXR master render without re-rendering"),
            ("RERENDER", "True Reframe", "Adjust camera sensor fit and render dedicated frame"),
        ],
        default="SMART_CROP",
    )


class BatchDeliverySettings(bpy.types.PropertyGroup):
    output_dir: StringProperty(
        name="Output Directory",
        subtype="DIR_PATH",
        default="//renders/delivery/",
        options={"PATH_SUPPORTS_BLEND_RELATIVE"},
    )
    naming_template: StringProperty(
        name="Naming Template",
        description="Tokens: {sku}, {variant}, {spec}, {aspect}, {res}, {format}",
        default="{sku}_{variant}_{spec}",
    )
    use_exr_master_cache: BoolProperty(
        name="Render Once to EXR Master",
        description="Render once to 32-bit linear EXR per SKU/bg group and derive PNG/JPEG/TIFF outputs",
        default=True,
    )
    organize_by_format: BoolProperty(
        name="Organise by Format Folder",
        description="Group outputs into format subfolders (png/, jpeg/, tiff/, exr/)",
        default=True,
    )
    allow_overwrite: BoolProperty(
        name="Allow Overwrite",
        description="Overwrite existing files in the output directory",
        default=False,
    )
    generate_contact_sheet: BoolProperty(
        name="Generate Client Contact Sheet",
        description="Stitch rendered outputs into a grid proof sheet (contact_sheet.png)",
        default=True,
    )
    contact_sheet_columns: IntProperty(
        name="Contact Sheet Columns",
        default=3,
        min=1,
        max=8,
    )
    generate_delivery_report: BoolProperty(
        name="Write Delivery Report (.md / .json)",
        default=True,
    )

    # --- Client Delivery Profiles ---
    profile_name: StringProperty(
        name="Profile Name",
        default="Client_Standard",
    )
    saved_profiles: EnumProperty(
        name="Saved Profiles",
        items=_profile_enum_items,
    )

    # --- Collections ---
    sku_variants: CollectionProperty(type=SKUVariantItem)
    active_sku_index: IntProperty(default=0)

    output_specs: CollectionProperty(type=DeliveryOutputSpec)
    active_spec_index: IntProperty(default=0)

    last_report: StringProperty(name="Last Report", default="")


_CLASSES = (
    SKUVariantItem,
    DeliveryOutputSpec,
    BatchDeliverySettings,
)


def register() -> None:
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.sp_delivery = PointerProperty(type=BatchDeliverySettings)


def unregister() -> None:
    del bpy.types.Scene.sp_delivery
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
