"""JSON preset persistence with mtime-cached directory listing."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import bpy

from .paths import extension_root_package, sanitize_filename

# Cache: category -> (dir_mtime_ns, sorted_preset_names)
_LIST_CACHE: dict[str, tuple[int, list[str]]] = {}


def get_preset_dir(category: str) -> Path:
    """Return (and create) the user-persistent preset directory for a module."""
    base: Path | None = None
    if hasattr(bpy.utils, "extension_path_user"):
        ext_pkg = extension_root_package(__package__)
        try:
            base = Path(bpy.utils.extension_path_user(ext_pkg, create=True))
        except ValueError:
            base = None

    if base is None:
        base = Path(bpy.utils.user_resource("CONFIG")) / "pipeline_blendkit"

    preset_dir = base / "presets" / category
    preset_dir.mkdir(parents=True, exist_ok=True)
    return preset_dir


def list_presets(category: str) -> list[str]:
    """Return sorted preset names (without .json suffix), cached by directory mtime."""
    preset_dir = get_preset_dir(category)
    try:
        mtime_ns = preset_dir.stat().st_mtime_ns
    except OSError:
        mtime_ns = -1

    cached = _LIST_CACHE.get(category)
    if cached is not None and cached[0] == mtime_ns and mtime_ns != -1:
        return list(cached[1])

    names = sorted(p.stem for p in preset_dir.glob("*.json"))
    _LIST_CACHE[category] = (mtime_ns, names)
    return list(names)


def save_preset(category: str, name: str, data: dict[str, Any]) -> Path:
    """Save a dictionary as a formatted JSON preset and invalidate listing cache."""
    safe_name = sanitize_filename(name, fallback="")
    if not safe_name:
        raise ValueError("Preset name cannot be empty.")

    path = get_preset_dir(category) / f"{safe_name}.json"
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    _LIST_CACHE.pop(category, None)
    return path


def load_preset(category: str, name: str) -> dict[str, Any]:
    """Load a JSON preset dictionary by name."""
    path = get_preset_dir(category) / f"{name}.json"
    if not path.exists():
        raise FileNotFoundError(f"Preset not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))
