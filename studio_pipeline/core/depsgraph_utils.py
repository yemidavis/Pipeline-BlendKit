"""Dependency graph helpers with NumPy-vectorized mesh bounds and bounding spheres."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import bpy
import numpy as np
from mathutils import Matrix, Vector


@contextmanager
def evaluated_mesh(
    obj: bpy.types.Object,
    depsgraph: bpy.types.Depsgraph | None = None,
    preserve_all_data_layers: bool = False,
) -> Iterator[bpy.types.Mesh]:
    """Yield a temporary evaluated Mesh (modifiers applied) and clean it up safely.

    Never leaks orphaned mesh data blocks even if an exception occurs.
    """
    if depsgraph is None:
        depsgraph = bpy.context.evaluated_depsgraph_get()

    eval_obj = obj.evaluated_get(depsgraph)
    temp_mesh = bpy.data.meshes.new_from_object(
        eval_obj,
        preserve_all_data_layers=preserve_all_data_layers,
        depsgraph=depsgraph,
    )
    try:
        yield temp_mesh
    finally:
        bpy.data.meshes.remove(temp_mesh)


def _mesh_coords_world(
    mesh: bpy.types.Mesh,
    matrix_world: Matrix | None = None,
) -> np.ndarray:
    """Extract vertex coordinates as an (N, 3) float64 NumPy array, optionally transformed."""
    vert_count = len(mesh.vertices)
    if vert_count == 0:
        return np.empty((0, 3), dtype=np.float64)

    coords = np.empty(vert_count * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", coords)
    coords = coords.reshape((vert_count, 3))

    if matrix_world is not None:
        mat = np.asarray(matrix_world, dtype=np.float64)
        coords = coords @ mat[:3, :3].T + mat[:3, 3]
    return coords


def mesh_bounds(
    mesh: bpy.types.Mesh,
    matrix_world: Matrix | None = None,
) -> tuple[Vector, Vector]:
    """Compute exact (min_corner, max_corner) from mesh vertices using NumPy."""
    coords = _mesh_coords_world(mesh, matrix_world)
    if coords.shape[0] == 0:
        zero = Vector((0.0, 0.0, 0.0))
        return zero, zero

    mn = coords.min(axis=0)
    mx = coords.max(axis=0)
    return Vector(mn.tolist()), Vector(mx.tolist())


def world_bounding_sphere(
    objects: list[bpy.types.Object],
    depsgraph: bpy.types.Depsgraph | None = None,
) -> tuple[Vector, float]:
    """Return a tight world-space (center, radius) enclosing all mesh objects."""
    if depsgraph is None:
        depsgraph = bpy.context.evaluated_depsgraph_get()

    coord_chunks: list[np.ndarray] = []
    for obj in objects:
        if obj.type != "MESH":
            continue
        with evaluated_mesh(obj, depsgraph=depsgraph) as mesh:
            coords = _mesh_coords_world(mesh, obj.matrix_world)
            if coords.shape[0] > 0:
                coord_chunks.append(coords)

    if not coord_chunks:
        return Vector((0.0, 0.0, 0.0)), 1.0

    all_coords = np.vstack(coord_chunks) if len(coord_chunks) > 1 else coord_chunks[0]
    mn = all_coords.min(axis=0)
    mx = all_coords.max(axis=0)
    center_np = (mn + mx) * 0.5
    radius = float(np.linalg.norm(all_coords - center_np, axis=1).max())
    return Vector(center_np.tolist()), max(radius, 1e-4)
