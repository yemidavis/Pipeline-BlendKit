"""Module 1: CAD & Mesh Import Cleanup."""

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
