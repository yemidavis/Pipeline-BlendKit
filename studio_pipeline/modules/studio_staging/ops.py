"""Operators for Studio Lighting Switcher, Auto-Framed Camera & 360° Turntable."""

from __future__ import annotations

import math

import bpy
from mathutils import Euler, Vector

from ...core.depsgraph_utils import world_bounding_sphere
from . import presets

TURNTABLE_PIVOT_NAME = "_SP_Turntable_Pivot"


def _collect_subject_meshes(context: bpy.types.Context) -> list[bpy.types.Object]:
    props = context.scene.sp_staging
    if props.subject_collection is not None:
        return [o for o in props.subject_collection.all_objects if o.type == "MESH"]
    selected = [o for o in context.selected_objects if o.type == "MESH"]
    if selected:
        return selected
    return [o for o in context.scene.objects if o.type == "MESH" and not o.hide_viewport]


def _ensure_active_camera(context: bpy.types.Context) -> bpy.types.Object:
    cam = context.scene.camera
    if cam is not None and cam.type == "CAMERA":
        return cam
    cam_data = bpy.data.cameras.new(name="SP_Studio_Camera")
    cam_data.lens = 50.0
    cam_obj = bpy.data.objects.new(name="SP_Studio_Camera", object_data=cam_data)
    context.scene.collection.objects.link(cam_obj)
    context.scene.camera = cam_obj
    return cam_obj


def _set_action_linear(obj: bpy.types.Object) -> None:
    """Set all keyframe points on obj's action to LINEAR (supports Blender 4.2–4.5+ Slotted Actions)."""
    ad = obj.animation_data
    if ad is None or ad.action is None:
        return
    action = ad.action

    fcurves = []
    # Blender 4.4 / 4.5 Slotted Actions API
    if hasattr(action, "layers") and ad.action_slot is not None:
        try:
            from bpy_extras import anim_utils
            cbag = anim_utils.action_get_channelbag_for_slot(action, ad.action_slot)
            if cbag is not None:
                fcurves = list(cbag.fcurves)
        except Exception:
            fcurves = []
    # Fallback for Blender 4.2 / 4.3 legacy F-Curves
    if not fcurves and hasattr(action, "fcurves"):
        fcurves = list(action.fcurves)

    for fc in fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


class SP_OT_apply_lighting_preset(bpy.types.Operator):
    bl_idname = "sp_staging.apply_lighting_preset"
    bl_label = "Apply Lighting Preset"
    bl_description = "Swap the managed lighting rig, world HDRI, and color management settings"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        props = context.scene.sp_staging
        subjects = _collect_subject_meshes(context)
        if subjects:
            center, radius = world_bounding_sphere(subjects, context.evaluated_depsgraph_get())
            rig_scale = max(radius, 0.25)
        else:
            center, rig_scale = Vector((0.0, 0.0, 0.0)), 1.0

        data = presets.apply_lighting_preset_by_id(
            context,
            preset_id=props.active_preset,
            rig_center=center,
            rig_scale=rig_scale,
        )
        self.report({"INFO"}, f"Applied lighting preset: {data.get('label', props.active_preset)}")
        return {"FINISHED"}


class SP_OT_save_lighting_preset(bpy.types.Operator):
    bl_idname = "sp_staging.save_lighting_preset"
    bl_label = "Save Current as Preset"
    bl_description = "Save active lighting rig, world, exposure, and color management as a reusable JSON preset"
    bl_options = {"REGISTER"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        props = context.scene.sp_staging
        name = props.new_preset_name.strip()
        if not name:
            self.report({"ERROR"}, "Preset name cannot be empty.")
            return {"CANCELLED"}
        presets.capture_current_preset(context, name)
        self.report({"INFO"}, f"Saved custom lighting preset: {name}")
        return {"FINISHED"}


class SP_OT_auto_frame_camera(bpy.types.Operator):
    bl_idname = "sp_staging.auto_frame_camera"
    bl_label = "Auto-Frame Active Camera"
    bl_description = "Position the active camera to frame the subject collection's bounding sphere"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        props = context.scene.sp_staging
        subjects = _collect_subject_meshes(context)
        if not subjects:
            self.report({"WARNING"}, "No visible MESH objects found to frame.")
            return {"CANCELLED"}

        center, radius = world_bounding_sphere(subjects, context.evaluated_depsgraph_get())
        cam = _ensure_active_camera(context)
        cam_data = cam.data

        # Compute exact horizontal & vertical FOV from camera sensor + render aspect ratio
        render = context.scene.render
        aspect = (render.resolution_x * render.pixel_aspect_x) / max(
            render.resolution_y * render.pixel_aspect_y, 1.0
        )
        sensor_fit = cam_data.sensor_fit
        if sensor_fit == "AUTO":
            sensor_fit = "HORIZONTAL" if aspect >= 1.0 else "VERTICAL"

        if sensor_fit == "HORIZONTAL":
            fov_x = 2.0 * math.atan(cam_data.sensor_width / (2.0 * cam_data.lens))
            fov_y = 2.0 * math.atan(math.tan(fov_x * 0.5) / aspect)
        else:
            fov_y = 2.0 * math.atan(cam_data.sensor_height / (2.0 * cam_data.lens))
            fov_x = 2.0 * math.atan(math.tan(fov_y * 0.5) * aspect)

        half_min_fov = max(0.5 * min(fov_x, fov_y), 1e-3)
        fill_ratio = max(props.frame_fill_percent / 100.0, 0.1)
        distance = radius / (math.sin(half_min_fov) * fill_ratio)

        # Keep existing camera direction if valid, otherwise use a clean 3/4 hero angle
        view_vec = cam.matrix_world.translation - center
        if view_vec.length < 1e-4:
            az = math.radians(35.0)
            el = math.radians(props.hero_elevation_deg)
            view_vec = Vector((
                math.sin(az) * math.cos(el),
                -math.cos(az) * math.cos(el),
                math.sin(el),
            ))
        view_dir = view_vec.normalized()

        new_pos = center + view_dir * distance
        cam.location = new_pos
        cam.rotation_euler = (center - new_pos).normalized().to_track_quat("-Z", "Y").to_euler()

        # Adjust clip planes so tiny PCBs or giant assemblies never clip
        cam_data.clip_start = min(cam_data.clip_start, max(distance * 0.01, 0.001))
        cam_data.clip_end = max(cam_data.clip_end, distance * 10.0)

        self.report(
            {"INFO"},
            f"Framed {len(subjects)} mesh(es) at {distance:.2f} m ({props.frame_fill_percent:.0f}% fill).",
        )
        return {"FINISHED"}


class SP_OT_create_turntable(bpy.types.Operator):
    bl_idname = "sp_staging.create_turntable"
    bl_label = "Build 360° Turntable Rig"
    bl_description = "Create a seamless linear 360-degree turntable rig centered on the subject"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        scene = context.scene
        props = scene.sp_staging
        subjects = _collect_subject_meshes(context)
        if not subjects:
            self.report({"WARNING"}, "No visible MESH objects found for turntable.")
            return {"CANCELLED"}

        center, _radius = world_bounding_sphere(subjects, context.evaluated_depsgraph_get())

        # Create or reset turntable pivot Empty
        pivot = bpy.data.objects.get(TURNTABLE_PIVOT_NAME)
        if pivot is None:
            pivot = bpy.data.objects.new(TURNTABLE_PIVOT_NAME, None)
            pivot.empty_display_type = "CIRCLE"
            scene.collection.objects.link(pivot)
        pivot.location = center
        pivot.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        if pivot.animation_data is not None:
            pivot.animation_data_clear()

        context.view_layer.update()

        if props.turntable_mode == "CAMERA":
            cam = _ensure_active_camera(context)
            mw = cam.matrix_world.copy()
            cam.parent = pivot
            cam.matrix_parent_inverse = pivot.matrix_world.inverted()
            cam.matrix_world = mw
        else:
            subject_set = {o.as_pointer() for o in subjects}
            roots = [o for o in subjects if o.parent is None or o.parent.as_pointer() not in subject_set]
            for obj in roots:
                mw = obj.matrix_world.copy()
                obj.parent = pivot
                obj.matrix_parent_inverse = pivot.matrix_world.inverted()
                obj.matrix_world = mw

        # Keyframe seamless 360° rotation: frame 1 -> 0°, frame (N+1) -> 360°
        frames = int(props.turntable_frames)
        scene.frame_start = 1
        scene.frame_end = frames

        pivot.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        pivot.keyframe_insert(data_path="rotation_euler", index=2, frame=1)
        pivot.rotation_euler = Euler((0.0, 0.0, math.tau), "XYZ")
        pivot.keyframe_insert(data_path="rotation_euler", index=2, frame=frames + 1)

        _set_action_linear(pivot)
        scene.frame_set(1)

        self.report(
            {"INFO"},
            f"Built {frames}-frame linear 360° turntable ({props.turntable_mode.title()} mode).",
        )
        return {"FINISHED"}


_CLASSES = (
    SP_OT_apply_lighting_preset,
    SP_OT_save_lighting_preset,
    SP_OT_auto_frame_camera,
    SP_OT_create_turntable,
)


def register() -> None:
    for cls in _CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
