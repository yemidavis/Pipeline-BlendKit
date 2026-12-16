"""Ordered registration of all Pipeline BlendKit feature modules."""

from __future__ import annotations

from . import batch_delivery, cad_prep, print_exporter, studio_staging

_MODULES = (
    cad_prep,
    studio_staging,
    batch_delivery,
    print_exporter,
)


def register() -> None:
    for mod in _MODULES:
        mod.register()


def unregister() -> None:
    for mod in reversed(_MODULES):
        mod.unregister()
