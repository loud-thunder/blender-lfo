"""Blender LFO extension: BPM-synced LFOs accessible in drivers via lfo("name")."""

from __future__ import annotations

from . import driver_ns, operators, properties, ui


def register():
    properties.register()
    operators.register()
    ui.register()
    driver_ns.register()


def unregister():
    driver_ns.unregister()
    ui.unregister()
    operators.unregister()
    properties.unregister()
