"""Pure-Python 3MF archive writer (3MF Core Specification 1.2.3, zero external deps).

Produces a valid 3MF ZIP archive containing:
    - [Content_Types].xml
    - _rels/.rels
    - 3D/3dmodel.model (with unit="millimeter", metadata, and triangle mesh)
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import bpy
import numpy as np

_XML_ATTR_ENTITIES = {'"': "&quot;", "'": "&apos;"}

_CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml" />
</Types>
"""

_RELS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" />
</Relationships>
"""


def write_mesh_to_3mf(
    mesh: bpy.types.Mesh,
    filepath: Path,
    object_name: str = "Part",
    unit: str = "millimeter",
) -> tuple[Path, int]:
    """Serialize a Blender Mesh into a valid .3mf archive.

    Returns:
        (written_path, triangle_count)
    """
    mesh.calc_loop_triangles()
    tri_count = len(mesh.loop_triangles)
    if tri_count == 0:
        raise ValueError("Mesh contains no triangles to export.")

    vert_count = len(mesh.vertices)
    coords = np.empty(vert_count * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", coords)
    coords = coords.reshape((vert_count, 3))

    tri_indices = np.empty(tri_count * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", tri_indices)
    tri_indices = tri_indices.reshape((tri_count, 3))

    safe_attr_name = escape(object_name, _XML_ATTR_ENTITIES)
    safe_text_name = escape(object_name)
    safe_unit = escape(unit, _XML_ATTR_ENTITIES)

    # Converting to native Python lists avoids NumPy scalar boxing overhead in formatting loops
    vertex_lines = [
        f'          <vertex x="{x:.6f}" y="{y:.6f}" z="{z:.6f}" />'
        for x, y, z in coords.tolist()
    ]
    triangle_lines = [
        f'          <triangle v1="{v1}" v2="{v2}" v3="{v3}" />'
        for v1, v2, v3 in tri_indices.tolist()
    ]

    model_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<model unit="{safe_unit}" xml:lang="en-US" '
        'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
        '  <metadata name="Application">Studio Pipeline Toolkit (Blender)</metadata>\n'
        f'  <metadata name="Title">{safe_text_name}</metadata>\n'
        '  <resources>\n'
        f'    <object id="1" type="model" name="{safe_attr_name}">\n'
        '      <mesh>\n'
        '        <vertices>\n'
        + "\n".join(vertex_lines)
        + "\n        </vertices>\n"
        '        <triangles>\n'
        + "\n".join(triangle_lines)
        + "\n        </triangles>\n"
        '      </mesh>\n'
        '    </object>\n'
        '  </resources>\n'
        '  <build>\n'
        '    <item objectid="1" />\n'
        '  </build>\n'
        '</model>\n'
    )

    filepath.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(filepath, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", _CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", _RELS_XML)
        zf.writestr("3D/3dmodel.model", model_xml.encode("utf-8"))

    return filepath, tri_count
