"""Driver namespace registration and frame-change refresh handlers."""

from __future__ import annotations

import bpy
from bpy.app.handlers import persistent

from . import math_engine

NAMESPACE_KEY = "lfo"
_is_refreshing = False

# Datablock collections commonly driven by LFO expressions.
_ANIMATED_COLLECTIONS = (
    "objects",
    "scenes",
    "materials",
    "node_groups",
    "meshes",
    "curves",
    "cameras",
    "lights",
    "worlds",
    "armatures",
    "shape_keys",
)


def get_scene_time_seconds(scene, frame: float | None = None) -> float:
    """Compute elapsed time in seconds relative to scene.frame_start."""
    if scene is None:
        return 0.0
    fps_base = float(scene.render.fps_base) or 1.0
    effective_fps = float(scene.render.fps) / fps_base
    if effective_fps <= 0.0:
        return 0.0
    current_frame = float(frame) if frame is not None else float(scene.frame_current_final)
    return (current_frame - float(scene.frame_start)) / effective_fps


def evaluate_scene_lfo(scene, item, frame: float | None = None) -> float:
    """Evaluate a single LFOItem for the given scene and optional frame."""
    if scene is None or item is None:
        return 0.0
    settings = getattr(scene, "lfo_settings", None)
    if settings is None:
        return 0.0
    time_seconds = get_scene_time_seconds(scene, frame=frame)
    rate_unit = getattr(item, "rate_unit", "BEATS")
    rate_value = float(getattr(item, "rate_value", 1.0))
    beats_per_cycle = rate_value * (4.0 if rate_unit == "BARS" else 1.0)
    return math_engine.evaluate_lfo(
        time_seconds=time_seconds,
        bpm=float(settings.bpm),
        beat_division=beats_per_cycle,
        phase=float(item.phase),
        shape=str(item.shape),
        min_value=float(item.min_value),
        max_value=float(item.max_value),
    )


def lfo(name: str, frame: float | None = None) -> float:
    """Driver-namespace function: ``lfo("name")`` or ``lfo("name", frame)``."""
    scene = getattr(bpy.context, "scene", None)
    if scene is None:
        return 0.0
    settings = getattr(scene, "lfo_settings", None)
    if settings is None:
        return 0.0
    item = settings.items.get(name)
    if item is None:
        return 0.0
    return evaluate_scene_lfo(scene, item, frame=frame)


def refresh_lfo_drivers(scene=None) -> None:
    """Force drivers containing ``lfo(`` to re-evaluate on frame/property changes."""
    global _is_refreshing
    if _is_refreshing:
        return
    _is_refreshing = True
    try:
        needle = f"{NAMESPACE_KEY}("
        for collection_name in _ANIMATED_COLLECTIONS:
            collection = getattr(bpy.data, collection_name, None)
            if collection is None:
                continue
            for datablock in collection:
                anim_data = getattr(datablock, "animation_data", None)
                if anim_data is None:
                    continue
                drivers = getattr(anim_data, "drivers", None)
                if not drivers:
                    continue
                touched = False
                for fcurve in drivers:
                    driver = getattr(fcurve, "driver", None)
                    if driver is None or driver.type != "SCRIPTED":
                        continue
                    expr = driver.expression or ""
                    if needle in expr:
                        # Re-assigning expression marks the scripted driver dirty
                        # even when it doesn't explicitly reference `frame`.
                        driver.expression = expr
                        touched = True
                if touched and hasattr(datablock, "update_tag"):
                    datablock.update_tag()
    finally:
        _is_refreshing = False


def install_namespace() -> None:
    """Ensure ``lfo`` is present in ``bpy.app.driver_namespace``."""
    bpy.app.driver_namespace[NAMESPACE_KEY] = lfo


@persistent
def _on_load_post(_dummy):
    install_namespace()
    refresh_lfo_drivers()


@persistent
def _on_frame_change_pre(scene):
    install_namespace()


@persistent
def _on_render_pre(scene):
    install_namespace()


def register():
    install_namespace()
    if _on_load_post not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load_post)
    if _on_frame_change_pre not in bpy.app.handlers.frame_change_pre:
        bpy.app.handlers.frame_change_pre.append(_on_frame_change_pre)
    if _on_render_pre not in bpy.app.handlers.render_pre:
        bpy.app.handlers.render_pre.append(_on_render_pre)


def unregister():
    if _on_load_post in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load_post)
    if _on_frame_change_pre in bpy.app.handlers.frame_change_pre:
        bpy.app.handlers.frame_change_pre.remove(_on_frame_change_pre)
    if _on_render_pre in bpy.app.handlers.render_pre:
        bpy.app.handlers.render_pre.remove(_on_render_pre)
    if bpy.app.driver_namespace.get(NAMESPACE_KEY) is lfo:
        del bpy.app.driver_namespace[NAMESPACE_KEY]
