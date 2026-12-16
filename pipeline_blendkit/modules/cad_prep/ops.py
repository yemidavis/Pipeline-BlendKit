"""Operators for CAD & Mesh Import Cleanup.

Includes:
    - SP_OT_cad_auto_cleanup: CAD-safe BMesh cleanup, rotation/scale baking (Euler/Quat/Axis-Angle),
      weighted normals & shading audit.
    - SP_OT_cad_flatten_hierarchy: O(N) Empty hierarchy flattener, collection consolidator & renamer.
    - SP_OT_cad_deduplicate_materials: Shader-fingerprint-verified material consolidator & orphan purge.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict, deque
from typing import Any

import bmesh
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

from ...core.bmesh_utils import has_custom_split_normals, open_bmesh

_NUMERIC_SUFFIX_RE = re.compile(r"\.\d{3,}$")
_CLEAN_NAME_RE = re.compile(r"[^A-Za-z0-9_.-]+")
_KNOWN_PREFIXES = ("GEO_", "PCB_", "CTRL_")


# ---------------------------------------------------------------------------
# Helpers: Auto-Cleanup Pipeline
# ---------------------------------------------------------------------------

def _has_non_identity_rot_scale(obj: bpy.types.Object) -> bool:
    _, rot_q, scale = obj.matrix_basis.decompose()
    if (scale - Vector((1.0, 1.0, 1.0))).length > 1e-6:
        return True
    return abs(rot_q.angle) > 1e-6


def _apply_object_rotation_scale(context: bpy.types.Context, obj: bpy.types.Object) -> bool:
    """Bake rotation & scale directly into a single-user mesh without bpy.ops.

    Supports EULER, QUATERNION, and AXIS_ANGLE rotation modes, preserves child
    world transforms, and flips normals on negative-scale mirrors.
    """
    mesh = obj.data
    if not isinstance(mesh, bpy.types.Mesh) or mesh.users > 1:
        return False
    if not _has_non_identity_rot_scale(obj):
        return False

    _, rot_q, scale = obj.matrix_basis.decompose()
    bake_mat = rot_q.to_matrix().to_4x4() @ Matrix.Diagonal((scale.x, scale.y, scale.z, 1.0))

    child_matrices = [(child, child.matrix_world.copy()) for child in obj.children]

    mesh.transform(bake_mat)
    if bake_mat.determinant() < 0.0:
        mesh.flip_normals()
    mesh.update()

    if obj.rotation_mode == "QUATERNION":
        obj.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
    elif obj.rotation_mode == "AXIS_ANGLE":
        obj.rotation_axis_angle = (0.0, 0.0, 1.0, 0.0)
    else:
        obj.rotation_euler = Euler((0.0, 0.0, 0.0), obj.rotation_euler.order)
    obj.scale = Vector((1.0, 1.0, 1.0))

    if child_matrices:
        context.view_layer.update()
        for child, mw in child_matrices:
            child.matrix_world = mw

    return True


def _ensure_weighted_normals(obj: bpy.types.Object) -> bool:
    """Enable smooth shading and attach a Weighted Normal modifier if missing."""
    mesh = obj.data
    if isinstance(mesh, bpy.types.Mesh) and len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        mesh.update()

    if any(mod.type == "WEIGHTED_NORMAL" for mod in obj.modifiers):
        return False

    mod = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
    mod.keep_sharp = True
    return True


def _clean_single_mesh(
    mesh: bpy.types.Mesh,
    merge_distance: float,
    remove_loose: bool,
) -> tuple[int, int, int]:
    """Run BMesh cleanup on a mesh -> (verts_removed, loose_removed, non_manifold_edges)."""
    verts_removed = 0
    loose_removed = 0

    with open_bmesh(mesh, write_back=True) as bm:
        before_verts = len(bm.verts)
        if merge_distance > 0.0 and before_verts > 0:
            bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=merge_distance)
            verts_removed = max(0, before_verts - len(bm.verts))

        if remove_loose:
            bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=list(bm.edges))
            loose_edges = [e for e in bm.edges if not e.link_faces]
            if loose_edges:
                bmesh.ops.delete(bm, geom=loose_edges, context="EDGES")
                loose_removed += len(loose_edges)
            loose_verts = [v for v in bm.verts if not v.link_edges]
            if loose_verts:
                bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")
                loose_removed += len(loose_verts)

        if bm.faces:
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

        non_manifold = sum(1 for e in bm.edges if not e.is_manifold)

    return verts_removed, loose_removed, non_manifold


class SP_OT_cad_auto_cleanup(bpy.types.Operator):
    bl_idname = "sp_cad.auto_cleanup"
    bl_label = "Run Auto-Cleanup Pipeline"
    bl_description = "Clean geometry, normals, and transforms on selected CAD/imported meshes"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        props = context.scene.sp_cad_prep
        selected_meshes = [o for o in context.selected_objects if o.type == "MESH"]
        if not selected_meshes:
            self.report({"WARNING"}, "Select at least one MESH object to clean.")
            return {"CANCELLED"}

        # Cache per-mesh custom normal preservation status so shared instances still get modifiers
        mesh_preserved: dict[int, bool] = {}
        preserved_custom_normals = 0
        cleaned_meshes = 0
        total_verts_merged = 0
        total_loose_removed = 0
        total_non_manifold = 0
        transforms_applied = 0
        skipped_shared_transforms = 0
        weighted_normals_added = 0

        for obj in selected_meshes:
            mesh = obj.data
            if mesh is None:
                continue

            if props.apply_scale_rotation:
                if mesh.users > 1:
                    if _has_non_identity_rot_scale(obj):
                        skipped_shared_transforms += 1
                elif _apply_object_rotation_scale(context, obj):
                    transforms_applied += 1

            mesh_ptr = mesh.as_pointer()
            if mesh_ptr not in mesh_preserved:
                is_preserved = has_custom_split_normals(mesh) and props.preserve_custom_normals
                mesh_preserved[mesh_ptr] = is_preserved
                if is_preserved:
                    preserved_custom_normals += 1
                    with open_bmesh(mesh, write_back=False) as bm:
                        total_non_manifold += sum(1 for e in bm.edges if not e.is_manifold)
                else:
                    v_rem, l_rem, nm = _clean_single_mesh(
                        mesh,
                        merge_distance=props.merge_distance,
                        remove_loose=props.remove_loose_geometry,
                    )
                    cleaned_meshes += 1
                    total_verts_merged += v_rem
                    total_loose_removed += l_rem
                    total_non_manifold += nm

            if not mesh_preserved[mesh_ptr] and props.add_weighted_normals:
                if _ensure_weighted_normals(obj):
                    weighted_normals_added += 1

        parts = [f"Cleaned {cleaned_meshes} mesh(es)"]
        if preserved_custom_normals:
            parts.append(f"preserved {preserved_custom_normals} w/ custom normals")
        if total_verts_merged:
            parts.append(f"merged {total_verts_merged} verts")
        if total_loose_removed:
            parts.append(f"removed {total_loose_removed} loose")
        if transforms_applied:
            parts.append(f"applied {transforms_applied} transforms")
        if skipped_shared_transforms:
            parts.append(f"skipped {skipped_shared_transforms} instanced transforms")
        if weighted_normals_added:
            parts.append(f"added {weighted_normals_added} Weighted Normal(s)")
        if total_non_manifold:
            parts.append(f"WARNING: {total_non_manifold} non-manifold edge(s)")

        summary = " | ".join(parts)
        props.last_report = summary
        self.report({"INFO"}, summary)
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# Helpers: Hierarchy Flattener & Renamer
# ---------------------------------------------------------------------------

def _collect_hierarchy_objects(roots: list[bpy.types.Object]) -> list[bpy.types.Object]:
    """Collect roots and all descendants in O(N) breadth-first order without duplicates."""
    seen: set[int] = set()
    queue = deque(roots)
    result: list[bpy.types.Object] = []
    while queue:
        obj = queue.popleft()
        ptr = obj.as_pointer()
        if ptr in seen:
            continue
        seen.add(ptr)
        result.append(obj)
        queue.extend(obj.children)
    return result


def _nearest_non_empty_ancestor(obj: bpy.types.Object) -> bpy.types.Object | None:
    parent = obj.parent
    while parent is not None:
        if parent.type != "EMPTY":
            return parent
        parent = parent.parent
    return None


def _format_standard_name(name: str, prefix: str) -> str:
    cleaned = _CLEAN_NAME_RE.sub("_", name).strip("_") or "Object"
    for known in (*_KNOWN_PREFIXES, prefix):
        if known and cleaned.startswith(known):
            return cleaned
    return f"{prefix}{cleaned}"


class SP_OT_cad_flatten_hierarchy(bpy.types.Operator):
    bl_idname = "sp_cad.flatten_hierarchy"
    bl_label = "Flatten Hierarchy & Rename"
    bl_description = "Remove redundant Empty parents while preserving world transforms and standardise names"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        props = context.scene.sp_cad_prep
        if not context.selected_objects:
            self.report({"WARNING"}, "Select one or more root/child objects to flatten.")
            return {"CANCELLED"}

        all_objs = _collect_hierarchy_objects(list(context.selected_objects))
        empties = [o for o in all_objs if o.type == "EMPTY"]
        non_empties = [o for o in all_objs if o.type != "EMPTY"]

        reparented = 0
        for obj in non_empties:
            if obj.parent is None:
                continue
            if props.preserve_non_empty_parents:
                if obj.parent.type != "EMPTY":
                    continue
                new_parent = _nearest_non_empty_ancestor(obj)
            else:
                new_parent = None

            mw = obj.matrix_world.copy()
            obj.parent = new_parent
            if new_parent is not None:
                obj.matrix_parent_inverse = new_parent.matrix_world.inverted()
            obj.matrix_world = mw
            reparented += 1

        removed_empties = 0
        for empty in reversed(empties):
            if len(empty.children) == 0:
                bpy.data.objects.remove(empty, do_unlink=True)
                removed_empties += 1

        moved_to_col = 0
        target_col = props.target_collection
        if target_col is not None:
            for obj in non_empties:
                if obj.type != "MESH":
                    continue
                if target_col.objects.get(obj.name) is None:
                    target_col.objects.link(obj)
                for col in list(obj.users_collection):
                    if col != target_col:
                        col.objects.unlink(obj)
                moved_to_col += 1

        renamed = 0
        if props.standardize_names:
            prefix = props.custom_prefix if props.name_prefix == "CUSTOM" else props.name_prefix
            for obj in non_empties:
                if obj.type != "MESH":
                    continue
                new_name = _format_standard_name(obj.name, prefix)
                if new_name != obj.name:
                    obj.name = new_name
                    renamed += 1

        summary = (
            f"Flattened {reparented} object(s), removed {removed_empties} empty(ies), "
            f"renamed {renamed}"
        )
        if target_col is not None:
            summary += f", moved {moved_to_col} to '{target_col.name}'"
        props.last_report = summary
        self.report({"INFO"}, summary)
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# Helpers: Shader-Hash Material Deduplicator
# ---------------------------------------------------------------------------

def _round_val(val: Any) -> Any:
    if isinstance(val, float):
        return round(val, 4)
    if hasattr(val, "__iter__") and not isinstance(val, (str, bytes)):
        return [round(float(x), 4) for x in val]
    return val


def _material_shader_fingerprint(mat: bpy.types.Material) -> str:
    """Compute a deterministic hash of a material's key visual properties."""
    payload: dict[str, Any] = {
        "use_nodes": bool(mat.use_nodes),
        "diffuse_color": _round_val(mat.diffuse_color),
        "metallic": _round_val(mat.metallic),
        "roughness": _round_val(mat.roughness),
    }

    if mat.use_nodes and mat.node_tree is not None:
        nodes_sig: list[dict[str, Any]] = []
        for node in sorted(mat.node_tree.nodes, key=lambda n: (n.type, n.name)):
            entry: dict[str, Any] = {"type": node.type}
            if node.type == "BSDF_PRINCIPLED":
                inputs: dict[str, Any] = {}
                for inp_name in (
                    "Base Color",
                    "Metallic",
                    "Roughness",
                    "IOR",
                    "Alpha",
                    "Coat Weight",
                    "Emission Color",
                    "Emission Strength",
                ):
                    sock = node.inputs.get(inp_name)
                    if sock is not None:
                        inputs[inp_name] = (
                            "LINKED" if sock.is_linked else _round_val(sock.default_value)
                        )
                entry["inputs"] = inputs
            elif node.type == "TEX_IMAGE":
                img = getattr(node, "image", None)
                entry["image"] = (img.filepath or img.name) if img else None
            nodes_sig.append(entry)
        payload["nodes"] = nodes_sig
        payload["link_count"] = len(mat.node_tree.links)

    raw = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


class SP_OT_cad_deduplicate_materials(bpy.types.Operator):
    bl_idname = "sp_cad.deduplicate_materials"
    bl_label = "Deduplicate Materials"
    bl_description = "Consolidate equivalent duplicate materials (.001, .002) and purge unused blocks"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context) -> set[str]:
        props = context.scene.sp_cad_prep

        if props.material_scope == "SELECTED":
            target_objs = list(context.selected_objects)
            candidate_mats = []
            seen_ptrs: set[int] = set()
            for obj in target_objs:
                for slot in obj.material_slots:
                    if slot.material and slot.material.as_pointer() not in seen_ptrs:
                        seen_ptrs.add(slot.material.as_pointer())
                        candidate_mats.append(slot.material)
        else:
            target_objs = list(bpy.data.objects)
            candidate_mats = list(bpy.data.materials)

        groups: dict[tuple[str, str], list[bpy.types.Material]] = defaultdict(list)
        for mat in candidate_mats:
            base = _NUMERIC_SUFFIX_RE.sub("", mat.name)
            sig = _material_shader_fingerprint(mat) if props.deduplicate_by_shader_hash else ""
            groups[(base, sig)].append(mat)

        remap: dict[bpy.types.Material, bpy.types.Material] = {}
        for mats in groups.values():
            if len(mats) < 2:
                continue
            mats_sorted = sorted(mats, key=lambda m: (len(m.name), m.name))
            canonical = mats_sorted[0]
            for dup in mats_sorted[1:]:
                remap[dup] = canonical

        reassigned_slots = 0
        if remap:
            for obj in target_objs:
                for slot in obj.material_slots:
                    if slot.material in remap:
                        slot.material = remap[slot.material]
                        reassigned_slots += 1
            if props.material_scope == "SCENE":
                for mesh in bpy.data.meshes:
                    for i, mat in enumerate(mesh.materials):
                        if mat in remap:
                            mesh.materials[i] = remap[mat]

        purged = 0
        if props.purge_unused_materials:
            for mat in list(bpy.data.materials):
                if mat.users == 0 and not mat.use_fake_user:
                    bpy.data.materials.remove(mat)
                    purged += 1

        summary = (
            f"Merged {len(remap)} duplicate material(s) ({reassigned_slots} slot(s)), "
            f"purged {purged} unused"
        )
        props.last_report = summary
        self.report({"INFO"}, summary)
        return {"FINISHED"}


_CLASSES = (
    SP_OT_cad_auto_cleanup,
    SP_OT_cad_flatten_hierarchy,
    SP_OT_cad_deduplicate_materials,
)


def register() -> None:
    for cls in _CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
