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

RATE_UNIT_ITEMS = [
    ("BEATS", "Beats", "Measure rate in beats per cycle", 0),
    ("BARS", "Bars", "Measure rate in 4/4 bars per cycle (1 bar = 4 beats)", 1),
]

_is_setting_bpm_programmatically = False


def get_beats_per_cycle(item) -> float:
    """Return effective beats per cycle for an LFOItem."""
    multiplier = 4.0 if item.rate_unit == "BARS" else 1.0
    return float(item.rate_value) * multiplier


def set_bpm_preserving_source(settings: LFOSceneSettings, new_bpm: float) -> None:
    """Update scene BPM without resetting last_bpm_source / last_bpm_confidence."""
    global _is_setting_bpm_programmatically
    _is_setting_bpm_programmatically = True
    try:
        settings.bpm = max(1.0, min(400.0, float(new_bpm)))
    finally:
        _is_setting_bpm_programmatically = False


def _on_bpm_manual_update(self, context):
    """Reset BPM source to Manual on direct user edits and refresh drivers."""
    if not _is_setting_bpm_programmatically:
        self.last_bpm_source = "Manual"
        self.last_bpm_confidence = 0.0
    _on_lfo_update(self, context)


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
    rate_value: FloatProperty(
        name="Rate",
        description="Number of beats or bars per single LFO cycle",
        default=1.0,
        min=0.0625,
        max=256.0,
        soft_min=0.125,
        soft_max=16.0,
        precision=3,
        update=_on_lfo_update,
    )
    rate_unit: EnumProperty(
        name="Unit",
        description="Unit for the LFO rate (1 Bar = 4 Beats)",
        items=RATE_UNIT_ITEMS,
        default="BEATS",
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
        update=_on_bpm_manual_update,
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
