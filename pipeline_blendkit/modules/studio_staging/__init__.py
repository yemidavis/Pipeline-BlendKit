"""Module 2: Studio Staging & Lookdev (Lighting Presets + Auto-Framed Turntable)."""

from __future__ import annotations

from . import ops, properties, ui


def register() -> None:
    properties.register()
    ops.register()
    ui.register()


def unregister() -> None:
    ui.unregister()
    ops.unregister()
    properties.unregister()
