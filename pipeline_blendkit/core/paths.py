"""Shared extension package resolution, filename sanitization, and Blender path helpers."""

from __future__ import annotations

import re
from pathlib import Path

import bpy

_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


def extension_root_package(package_name: str | None = None) -> str:
    """Return the Blender extension/add-on root package name.

    Handles both installed Blender 4.2+ extensions (`bl_ext.<repo>.<id>`)
    and direct local imports (`pipeline_blendkit`).
    """
    pkg = package_name or __package__ or "pipeline_blendkit"
    parts = pkg.split(".")
    if parts[0] == "bl_ext" and len(parts) >= 3:
        return ".".join(parts[:3])
    return parts[0]


def sanitize_filename(name: str, fallback: str = "output") -> str:
    """Replace filesystem-unsafe characters and strip leading/trailing dots/whitespace."""
    cleaned = _INVALID_FILENAME_CHARS.sub("_", name).strip().strip(".")
    return cleaned or fallback


def resolve_output_dir(raw_dir: str) -> Path:
    """Resolve a Blender directory property into an absolute Path.

    Raises:
        ValueError: If empty, or if a blend-relative '//' path is used on an unsaved .blend.
    """
    cleaned = raw_dir.strip()
    if not cleaned:
        raise ValueError("Please specify an output folder.")
    if cleaned.startswith("//") and not bpy.data.filepath:
        raise ValueError(
            "Relative path ('//') requires saving the .blend file first, or use an absolute folder path."
        )
    return Path(bpy.path.abspath(cleaned)).resolve()
