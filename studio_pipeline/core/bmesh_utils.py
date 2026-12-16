"""BMesh context managers and CAD-safe geometry inspection helpers."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import bmesh
import bpy


@contextmanager
def open_bmesh(
    mesh: bpy.types.Mesh,
    write_back: bool = False,
) -> Iterator[bmesh.types.BMesh]:
    """Open a Mesh in BMesh without switching Blender modes; always frees memory."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    try:
        yield bm
        if write_back:
            bm.to_mesh(mesh)
            mesh.update()
    finally:
        bm.free()


def has_custom_split_normals(mesh: bpy.types.Mesh) -> bool:
    """Return True if the mesh carries CAD-baked custom split normals."""
    return bool(getattr(mesh, "has_custom_normals", False))
