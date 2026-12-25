"""Blender PropertyGroup definitions for scene BPM and LFO items."""

from __future__ import annotations

import bpy
from bpy.props import (
    CollectionProperty,
    EnumProperty,
    FloatProperty,
    IntProperty,
    StringProperty,
)

from . import driver_ns

SHAPE_ITEMS = [
    ("SINE", "Sine", "Smooth sinusoidal oscillation", "FORCE_HARMONIC", 0),
    ("TRIANGLE", "Triangle", "Linear up-and-down ramp oscillation", "LINCURVE", 1),
    ("SAWTOOTH", "Sawtooth", "Linear rising ramp resetting each cycle", "IPO_LINEAR", 2),
    ("SQUARE", "Square", "Alternating step between min and max", "IPO_CONSTANT", 3),
]

BEAT_DIVISION_ITEMS = [
    ("0.25", "1/4 Beat", "Four cycles per beat", 0),
    ("0.5", "1/2 Beat", "Two cycles per beat", 1),
    ("1.0", "1 Beat", "One cycle per beat", 2),
    ("2.0", "2 Beats", "One cycle every two beats", 3),
    ("4.0", "4 Beats (1 Bar)", "One cycle per 4/4 bar", 4),
    ("8.0", "8 Beats (2 Bars)", "One cycle every two 4/4 bars", 5),
]


def _on_lfo_update(self, context):
    """Refresh all drivers referencing lfo() when LFO settings change."""
    scene = getattr(context, "scene", None) if context else None
    driver_ns.refresh_lfo_drivers(scene)


_is_updating_name = False


def make_unique_lfo_name(settings: LFOSceneSettings, base_name: str, exclude_item=None) -> str:
    """Return a unique LFO name within settings.items."""
    exclude_ptr = exclude_item.as_pointer() if exclude_item is not None else None
    existing = {
        item.name
        for item in settings.items
        if exclude_ptr is None or item.as_pointer() != exclude_ptr
    }
    if base_name not in existing:
        return base_name
    index = 2
    while f"{base_name}_{index}" in existing:
        index += 1
    return f"{base_name}_{index}"


def _on_lfo_name_update(self, context):
    """Keep LFO names non-empty and unique within the scene."""
    global _is_updating_name
    if _is_updating_name:
        return
    scene = getattr(context, "scene", None) if context else None
    if scene is not None and hasattr(scene, "lfo_settings"):
        settings = scene.lfo_settings
        cleaned = self.name.strip() or "LFO"
        unique = make_unique_lfo_name(settings, cleaned, exclude_item=self)
        if self.name != unique:
            _is_updating_name = True
            try:
                self.name = unique
            finally:
                _is_updating_name = False
    _on_lfo_update(self, context)


class LFOItem(bpy.types.PropertyGroup):
    name: StringProperty(
        name="Name",
        description="Identifier used in driver expressions: lfo(\"name\")",
        default="LFO",
        update=_on_lfo_name_update,
    )
    shape: EnumProperty(
        name="Shape",
        description="Waveform shape of the LFO",
        items=SHAPE_ITEMS,
        default="SINE",
        update=_on_lfo_update,
    )
    min_value: FloatProperty(
        name="Min",
        description="Minimum oscillation value (output when waveform is 0)",
        default=0.0,
        soft_min=-100.0,
        soft_max=100.0,
        update=_on_lfo_update,
    )
    max_value: FloatProperty(
        name="Max",
        description="Maximum oscillation value (output when waveform is 1)",
        default=1.0,
        soft_min=-100.0,
        soft_max=100.0,
        update=_on_lfo_update,
    )
    beat_division: EnumProperty(
        name="Rate",
        description="Number of beats per single LFO cycle",
        items=BEAT_DIVISION_ITEMS,
        default="1.0",
        update=_on_lfo_update,
    )
    phase: FloatProperty(
        name="Phase",
        description="Normalized cycle offset (0.0 to 1.0)",
        default=0.0,
        min=0.0,
        max=1.0,
        subtype="FACTOR",
        update=_on_lfo_update,
    )


class LFOSceneSettings(bpy.types.PropertyGroup):
    bpm: FloatProperty(
        name="BPM",
        description="Global scene tempo in beats per minute",
        default=120.0,
        min=1.0,
        max=400.0,
        soft_min=60.0,
        soft_max=200.0,
        precision=2,
        update=_on_lfo_update,
    )
    last_bpm_source: StringProperty(
        name="BPM Source",
        description="Source of the current BPM value",
        default="Manual",
    )
    last_bpm_confidence: FloatProperty(
        name="Confidence",
        description="Relative confidence score of the last MP3 BPM analysis",
        default=0.0,
        min=0.0,
        max=1.0,
    )
    items: CollectionProperty(
        type=LFOItem,
        name="LFOs",
        description="Collection of scene LFO oscillators",
    )
    active_index: IntProperty(
        name="Active LFO Index",
        default=0,
        min=0,
    )


CLASSES = (
    LFOItem,
    LFOSceneSettings,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.lfo_settings = bpy.props.PointerProperty(type=LFOSceneSettings)


def unregister():
    if hasattr(bpy.types.Scene, "lfo_settings"):
        del bpy.types.Scene.lfo_settings
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
