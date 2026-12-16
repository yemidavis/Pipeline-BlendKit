"""Fast numpy-backed binary STL writer (zero bpy.ops / zero scene mutation)."""

from __future__ import annotations

import struct
from pathlib import Path

import bpy
import numpy as np

_STL_RECORD_DTYPE = np.dtype([
    ("normal", "<f4", (3,)),
    ("v0", "<f4", (3,)),
    ("v1", "<f4", (3,)),
    ("v2", "<f4", (3,)),
    ("attr", "<u2"),
])


def write_mesh_to_stl(
    mesh: bpy.types.Mesh,
    filepath: Path,
    header_text: str = "Studio Pipeline Toolkit - Binary STL (mm)",
) -> tuple[Path, int]:
    """Write a Blender Mesh to a standard binary STL file.

    Returns:
        (written_path, triangle_count)
    """
    mesh.calc_loop_triangles()
    tri_count = len(mesh.loop_triangles)
    if tri_count == 0:
        raise ValueError("Mesh contains no triangles to export.")

    vert_count = len(mesh.vertices)
    coords = np.empty(vert_count * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", coords)
    coords = coords.reshape((vert_count, 3))

    tri_indices = np.empty(tri_count * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", tri_indices)
    tri_indices = tri_indices.reshape((tri_count, 3))

    v0 = coords[tri_indices[:, 0]]
    v1 = coords[tri_indices[:, 1]]
    v2 = coords[tri_indices[:, 2]]

    # Compute unit facet normals from triangle winding
    normals = np.cross(v1 - v0, v2 - v0)
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    np.divide(normals, lengths, out=normals, where=lengths > 1e-12)

    records = np.empty(tri_count, dtype=_STL_RECORD_DTYPE)
    records["normal"] = normals
    records["v0"] = v0
    records["v1"] = v1
    records["v2"] = v2
    records["attr"] = 0

    header_bytes = header_text.encode("ascii", errors="replace")[:80].ljust(80, b"\x00")

    filepath.parent.mkdir(parents=True, exist_ok=True)
    with filepath.open("wb") as f:
        f.write(header_bytes)
        f.write(struct.pack("<I", tri_count))
        f.write(records.tobytes())

    return filepath, tri_count
