"""Lighting preset definitions, JSON persistence, managed rig builder, and clay override."""

from __future__ import annotations

import math
from typing import Any

import bpy
from mathutils import Euler, Vector

from ...core import preset_io

PRESET_CATEGORY = "lighting"
CLAY_MATERIAL_NAME = "_SP_Clay_Override"

BUILTIN_PRESETS: dict[str, dict[str, Any]] = {
    "HIGH_KEY": {
        "label": "High-Key Studio",
        "description": "Bright, soft product photography setup with clean overhead softbox",
        "clay_override": False,
        "world": {
            "color": [0.85, 0.87, 0.90],
            "strength": 0.65,
            "hdri_path": "",
            "hdri_rotation": 0.0,
        },
        "color_management": {
            "view_transform": "AgX",
            "look": "AgX - Medium Contrast",
            "exposure": 0.15,
            "gamma": 1.0,
        },
        "lights": [
            {
                "name": "SP_Key_Softbox",
                "type": "AREA",
                "energy": 180.0,
                "color": [1.0, 0.98, 0.95],
                "shape": "RECTANGLE",
                "size": 2.2,
                "size_y": 1.6,
                "spread": math.radians(110.0),
                "offset": [2.2, -2.0, 2.0],
            },
            {
                "name": "SP_Fill_Softbox",
                "type": "AREA",
                "energy": 110.0,
                "color": [0.92, 0.96, 1.0],
                "shape": "RECTANGLE",
                "size": 2.5,
                "size_y": 2.0,
                "spread": math.radians(130.0),
                "offset": [-2.4, -1.6, 1.5],
            },
            {
                "name": "SP_Top_Diffuser",
                "type": "AREA",
                "energy": 90.0,
                "color": [1.0, 1.0, 1.0],
                "shape": "RECTANGLE",
                "size": 3.0,
                "size_y": 3.0,
                "spread": math.radians(140.0),
                "offset": [0.0, 0.0, 3.0],
            },
        ],
    },
    "DARK_MOODY": {
        "label": "Dark Moody",
        "description": "Low-key rim lighting for dramatic hardware and industrial design renders",
        "clay_override": False,
        "world": {
            "color": [0.015, 0.018, 0.024],
            "strength": 0.25,
            "hdri_path": "",
            "hdri_rotation": 0.0,
        },
        "color_management": {
            "view_transform": "AgX",
            "look": "AgX - Medium High Contrast",
            "exposure": 0.0,
            "gamma": 1.0,
        },
        "lights": [
            {
                "name": "SP_Moody_Key",
                "type": "AREA",
                "energy": 140.0,
                "color": [1.0, 0.94, 0.86],
                "shape": "RECTANGLE",
                "size": 1.2,
                "size_y": 2.2,
                "spread": math.radians(60.0),
                "offset": [2.0, -1.8, 1.6],
            },
            {
                "name": "SP_Moody_Rim_Cool",
                "type": "AREA",
                "energy": 220.0,
                "color": [0.72, 0.86, 1.0],
                "shape": "RECTANGLE",
                "size": 0.6,
                "size_y": 2.4,
                "spread": math.radians(45.0),
                "offset": [-1.8, 2.2, 1.4],
            },
            {
                "name": "SP_Moody_Edge",
                "type": "AREA",
                "energy": 65.0,
                "color": [0.95, 0.97, 1.0],
                "shape": "DISK",
                "size": 1.0,
                "size_y": 1.0,
                "spread": math.radians(75.0),
                "offset": [1.4, 2.0, 2.2],
            },
        ],
    },
    "CLAY_WIRE": {
        "label": "Clay / Wireframe",
        "description": "Neutral presentation lighting with clay/wireframe material override",
        "clay_override": True,
        "world": {
            "color": [0.45, 0.46, 0.48],
            "strength": 0.5,
            "hdri_path": "",
            "hdri_rotation": 0.0,
        },
        "color_management": {
            "view_transform": "AgX",
            "look": "None",
            "exposure": 0.0,
            "gamma": 1.0,
        },
        "lights": [
            {
                "name": "SP_Clay_Key",
                "type": "AREA",
                "energy": 150.0,
                "color": [1.0, 1.0, 1.0],
                "shape": "SQUARE",
                "size": 2.5,
                "size_y": 2.5,
                "spread": math.radians(120.0),
                "offset": [2.2, -2.2, 2.4],
            },
            {
                "name": "SP_Clay_Fill",
                "type": "AREA",
                "energy": 75.0,
                "color": [0.92, 0.95, 1.0],
                "shape": "SQUARE",
                "size": 2.5,
                "size_y": 2.5,
                "spread": math.radians(130.0),
                "offset": [-2.2, -1.2, 1.4],
            },
        ],
    },
}


def get_available_preset_items() -> list[tuple[str, str, str]]:
    """Return EnumProperty items combining built-in and user-saved JSON presets."""
    items = [(key, data["label"], data["description"]) for key, data in BUILTIN_PRESETS.items()]
    for name in preset_io.list_presets(PRESET_CATEGORY):
        items.append((f"USER::{name}", f"[Custom] {name}", f"Saved custom lighting preset '{name}'"))
    return items


def load_preset_data(preset_id: str) -> dict[str, Any]:
    if preset_id in BUILTIN_PRESETS:
        return BUILTIN_PRESETS[preset_id]
    if preset_id.startswith("USER::"):
        return preset_io.load_preset(PRESET_CATEGORY, preset_id[len("USER::"):])
    return preset_io.load_preset(PRESET_CATEGORY, preset_id)


def _get_or_create_managed_collection(scene: bpy.types.Scene, col_name: str) -> bpy.types.Collection:
    col = bpy.data.collections.get(col_name)
    if col is None:
        col = bpy.data.collections.new(col_name)
    if scene.collection.children.get(col.name) is None:
        scene.collection.children.link(col)
    return col


def _clear_collection_objects(col: bpy.types.Collection) -> None:
    for obj in list(col.objects):
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if data is not None and data.users == 0 and isinstance(data, bpy.types.Light):
            bpy.data.lights.remove(data)


def _apply_world_settings(scene: bpy.types.Scene, world_cfg: dict[str, Any]) -> None:
    world = scene.world
    if world is None:
        world = bpy.data.worlds.new("SP_Studio_World")
        scene.world = world

    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out_node = nt.nodes.new("ShaderNodeOutputWorld")
    out_node.location = (300, 0)

    bg_node = nt.nodes.new("ShaderNodeBackground")
    bg_node.location = (50, 0)
    bg_node.inputs["Strength"].default_value = float(world_cfg.get("strength", 0.5))

    color = world_cfg.get("color", [0.05, 0.05, 0.05])
    bg_node.inputs["Color"].default_value = (color[0], color[1], color[2], 1.0)
    nt.links.new(bg_node.outputs["Background"], out_node.inputs["Surface"])

    hdri_path = str(world_cfg.get("hdri_path", "")).strip()
    if hdri_path:
        try:
            img = bpy.data.images.load(bpy.path.abspath(hdri_path), check_existing=True)
        except RuntimeError:
            img = None
        if img is not None:
            tex_coord = nt.nodes.new("ShaderNodeTexCoord")
            tex_coord.location = (-700, 0)
            mapping = nt.nodes.new("ShaderNodeMapping")
            mapping.location = (-500, 0)
            mapping.inputs["Rotation"].default_value = (
                0.0,
                0.0,
                float(world_cfg.get("hdri_rotation", 0.0)),
            )
            env_tex = nt.nodes.new("ShaderNodeTexEnvironment")
            env_tex.location = (-250, 0)
            env_tex.image = img

            nt.links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])
            nt.links.new(mapping.outputs["Vector"], env_tex.inputs["Vector"])
            nt.links.new(env_tex.outputs["Color"], bg_node.inputs["Color"])


def _apply_color_management(scene: bpy.types.Scene, cm_cfg: dict[str, Any]) -> None:
    vs = scene.view_settings
    for attr in ("view_transform", "look"):
        val = cm_cfg.get(attr)
        if val:
            try:
                setattr(vs, attr, val)
            except TypeError:
                pass
    if "exposure" in cm_cfg:
        vs.exposure = float(cm_cfg["exposure"])
    if "gamma" in cm_cfg:
        vs.gamma = float(cm_cfg["gamma"])


def get_or_create_clay_material(wireframe_mix: float = 0.25) -> bpy.types.Material:
    """Create or update the reusable Clay / Wireframe override material."""
    mat = bpy.data.materials.get(CLAY_MATERIAL_NAME)
    if mat is None:
        mat = bpy.data.materials.new(name=CLAY_MATERIAL_NAME)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (100, 0)
    bsdf.inputs["Roughness"].default_value = 0.65

    clay_color = (0.55, 0.55, 0.56, 1.0)
    if wireframe_mix > 0.001:
        wire = nt.nodes.new("ShaderNodeWireframe")
        wire.location = (-350, 120)
        wire.use_pixel_size = True
        wire.inputs["Size"].default_value = 1.25

        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.location = (-120, 80)
        mix.inputs["A"].default_value = clay_color
        mix.inputs["B"].default_value = (0.08, 0.08, 0.09, 1.0)

        math_mul = nt.nodes.new("ShaderNodeMath")
        math_mul.operation = "MULTIPLY"
        math_mul.location = (-200, -80)
        math_mul.inputs[1].default_value = float(wireframe_mix)

        nt.links.new(wire.outputs["Fac"], math_mul.inputs[0])
        nt.links.new(math_mul.outputs["Value"], mix.inputs["Factor"])
        nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = clay_color

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def set_clay_override(context: bpy.types.Context, enabled: bool, wireframe_mix: float = 0.25) -> None:
    """Toggle view-layer clay/wireframe material override while preserving any prior override."""
    vl = context.view_layer
    props = context.scene.sp_staging

    if enabled:
        current = vl.material_override
        if current is not None and current.name != CLAY_MATERIAL_NAME:
            props.previous_override_material = current.name
        vl.material_override = get_or_create_clay_material(wireframe_mix=wireframe_mix)
    else:
        if vl.material_override and vl.material_override.name == CLAY_MATERIAL_NAME:
            prev_name = props.previous_override_material
            vl.material_override = bpy.data.materials.get(prev_name) if prev_name else None
            props.previous_override_material = ""


def apply_preset_dict(
    context: bpy.types.Context,
    data: dict[str, Any],
    rig_center: Vector | None = None,
    rig_scale: float = 1.0,
) -> dict[str, Any]:
    """Apply an in-memory lighting preset dict into the managed rig collection."""
    scene = context.scene
    props = scene.sp_staging

    col = _get_or_create_managed_collection(scene, props.managed_rig_collection or "_STUDIO_RIG")
    _clear_collection_objects(col)

    center = rig_center if rig_center is not None else Vector((0.0, 0.0, 0.0))
    rel_scale = max(float(rig_scale), 0.05)

    for l_cfg in data.get("lights", []):
        l_type = l_cfg.get("type", "AREA")
        is_absolute = "location" in l_cfg and "rotation" in l_cfg
        # Only scale relative-offset presets; absolute saved presets preserve exact energy & size
        eff_scale = 1.0 if is_absolute else rel_scale

        light_data = bpy.data.lights.new(name=l_cfg.get("name", "SP_Light"), type=l_type)
        light_data.energy = float(l_cfg.get("energy", 100.0)) * (eff_scale ** 2)
        c = l_cfg.get("color", [1.0, 1.0, 1.0])
        light_data.color = (c[0], c[1], c[2])

        if l_type == "AREA":
            light_data.shape = l_cfg.get("shape", "RECTANGLE")
            light_data.size = float(l_cfg.get("size", 2.0)) * eff_scale
            if light_data.shape in {"RECTANGLE", "ELLIPSE"}:
                light_data.size_y = float(l_cfg.get("size_y", 2.0)) * eff_scale
            if hasattr(light_data, "spread") and "spread" in l_cfg:
                light_data.spread = float(l_cfg["spread"])

        light_obj = bpy.data.objects.new(name=l_cfg.get("name", "SP_Light"), object_data=light_data)
        col.objects.link(light_obj)

        if is_absolute:
            light_obj.location = Vector(l_cfg["location"])
            light_obj.rotation_euler = Euler(l_cfg["rotation"], "XYZ")
        else:
            offset = Vector(l_cfg.get("offset", [2.0, -2.0, 2.0])) * eff_scale
            light_obj.location = center + offset
            direction = (center - light_obj.location).normalized()
            light_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    world_cfg = dict(data.get("world", {}))
    if props.hdri_path.strip() and not world_cfg.get("hdri_path"):
        world_cfg["hdri_path"] = props.hdri_path
        world_cfg["hdri_rotation"] = props.hdri_rotation
        world_cfg["strength"] = props.hdri_strength
    _apply_world_settings(scene, world_cfg)

    _apply_color_management(scene, data.get("color_management", {}))

    want_clay = bool(data.get("clay_override", False))
    if props.clay_override_enabled != want_clay:
        # Triggers _on_clay_toggle update callback once
        props.clay_override_enabled = want_clay
    else:
        set_clay_override(context, want_clay, wireframe_mix=props.clay_wireframe_mix)

    return data


def apply_lighting_preset_by_id(
    context: bpy.types.Context,
    preset_id: str,
    rig_center: Vector | None = None,
    rig_scale: float = 1.0,
) -> dict[str, Any]:
    """Load and apply a built-in or user-saved lighting preset by ID."""
    return apply_preset_dict(
        context,
        load_preset_data(preset_id),
        rig_center=rig_center,
        rig_scale=rig_scale,
    )


def _serialize_light(obj: bpy.types.Object) -> dict[str, Any]:
    ld = obj.data
    entry: dict[str, Any] = {
        "name": obj.name,
        "type": ld.type,
        "energy": float(ld.energy),
        "color": [float(ld.color.r), float(ld.color.g), float(ld.color.b)],
        "location": [float(v) for v in obj.location],
        "rotation": [float(v) for v in obj.rotation_euler],
    }
    if ld.type == "AREA":
        entry["shape"] = ld.shape
        entry["size"] = float(ld.size)
        if ld.shape in {"RECTANGLE", "ELLIPSE"}:
            entry["size_y"] = float(ld.size_y)
        if hasattr(ld, "spread"):
            entry["spread"] = float(ld.spread)
    return entry


def capture_preset_dict(
    context: bpy.types.Context,
    preset_name: str = "Snapshot",
    fallback_to_scene_lights: bool = False,
) -> dict[str, Any]:
    """Serialize active managed rig lights, world, and color management to a dict."""
    scene = context.scene
    props = scene.sp_staging
    col = bpy.data.collections.get(props.managed_rig_collection or "_STUDIO_RIG")

    source_lights = [o for o in col.objects if o.type == "LIGHT"] if col is not None else []
    if not source_lights and fallback_to_scene_lights:
        source_lights = [o for o in scene.objects if o.type == "LIGHT"]

    world_color = [0.05, 0.05, 0.05]
    world_strength = 1.0
    if scene.world and scene.world.use_nodes and scene.world.node_tree:
        for node in scene.world.node_tree.nodes:
            if node.type == "BACKGROUND":
                c = node.inputs["Color"].default_value
                world_color = [float(c[0]), float(c[1]), float(c[2])]
                world_strength = float(node.inputs["Strength"].default_value)
                break

    vs = scene.view_settings
    return {
        "label": preset_name,
        "description": f"Custom studio lighting preset '{preset_name}'",
        "clay_override": bool(props.clay_override_enabled),
        "world": {
            "color": world_color,
            "strength": world_strength,
            "hdri_path": props.hdri_path,
            "hdri_rotation": float(props.hdri_rotation),
        },
        "color_management": {
            "view_transform": vs.view_transform,
            "look": vs.look,
            "exposure": float(vs.exposure),
            "gamma": float(vs.gamma),
        },
        "lights": [_serialize_light(obj) for obj in source_lights],
    }


def capture_current_preset(context: bpy.types.Context, preset_name: str) -> dict[str, Any]:
    """Capture active lighting state and persist it as a JSON preset."""
    data = capture_preset_dict(context, preset_name, fallback_to_scene_lights=True)
    preset_io.save_preset(PRESET_CATEGORY, preset_name, data)
    return data
