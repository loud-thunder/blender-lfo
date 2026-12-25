"""Operators for managing LFOs, analyzing MP3 BPM, and applying drivers."""

from __future__ import annotations

import os

import bpy
from bpy.props import FloatProperty, IntProperty, StringProperty
from bpy_extras.io_utils import ImportHelper

from . import bpm, driver_ns, math_engine
from .properties import make_unique_lfo_name, set_bpm_preserving_source


class LFO_OT_add(bpy.types.Operator):
    bl_idname = "lfo.add_item"
    bl_label = "Add LFO"
    bl_description = "Add a new BPM-synced LFO"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        settings = context.scene.lfo_settings
        item = settings.items.add()
        item.name = make_unique_lfo_name(settings, "LFO", exclude_item=item)
        settings.active_index = len(settings.items) - 1
        driver_ns.refresh_lfo_drivers(context.scene)
        return {"FINISHED"}


class LFO_OT_remove(bpy.types.Operator):
    bl_idname = "lfo.remove_item"
    bl_label = "Remove LFO"
    bl_description = "Remove the selected LFO"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        scene = getattr(context, "scene", None)
        return scene is not None and len(scene.lfo_settings.items) > 0

    def execute(self, context):
        settings = context.scene.lfo_settings
        idx = settings.active_index
        if 0 <= idx < len(settings.items):
            settings.items.remove(idx)
            settings.active_index = max(0, min(idx, len(settings.items) - 1))
            driver_ns.refresh_lfo_drivers(context.scene)
        return {"FINISHED"}


class LFO_OT_duplicate(bpy.types.Operator):
    bl_idname = "lfo.duplicate_item"
    bl_label = "Duplicate LFO"
    bl_description = "Duplicate the selected LFO"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        scene = getattr(context, "scene", None)
        if scene is None:
            return False
        settings = scene.lfo_settings
        return 0 <= settings.active_index < len(settings.items)

    def execute(self, context):
        settings = context.scene.lfo_settings
        src = settings.items[settings.active_index]
        dst = settings.items.add()
        dst.name = make_unique_lfo_name(settings, src.name, exclude_item=dst)
        dst.shape = src.shape
        dst.min_value = src.min_value
        dst.max_value = src.max_value
        dst.rate_value = src.rate_value
        dst.rate_unit = src.rate_unit
        dst.phase = src.phase
        settings.active_index = len(settings.items) - 1
        driver_ns.refresh_lfo_drivers(context.scene)
        return {"FINISHED"}


class LFO_OT_copy_expression(bpy.types.Operator):
    bl_idname = "lfo.copy_expression"
    bl_label = "Copy Driver Expression"
    bl_description = "Copy the lfo(\"name\") driver expression to the clipboard"

    lfo_name: StringProperty(name="LFO Name", default="")

    def execute(self, context):
        name = self.lfo_name
        if not name:
            settings = context.scene.lfo_settings
            if 0 <= settings.active_index < len(settings.items):
                name = settings.items[settings.active_index].name
        if not name:
            self.report({"WARNING"}, "No active LFO selected.")
            return {"CANCELLED"}
        expr = math_engine.format_driver_expression(name)
        context.window_manager.clipboard = expr
        self.report({"INFO"}, f"Copied {expr}")
        return {"FINISHED"}


class LFO_OT_analyze_mp3(bpy.types.Operator, ImportHelper):
    bl_idname = "lfo.analyze_mp3"
    bl_label = "Analyze MP3 for BPM"
    bl_description = "Load an MP3 audio file and automatically detect its BPM"
    bl_options = {"REGISTER", "UNDO"}

    filter_glob: StringProperty(
        default="*.mp3;*.wav;*.flac;*.ogg",
        options={"HIDDEN"},
    )

    def execute(self, context):
        filepath = bpy.path.abspath(self.filepath)
        if not filepath or not os.path.isfile(filepath):
            self.report({"ERROR"}, f"Audio file not found: {self.filepath}")
            return {"CANCELLED"}

        try:
            detected_bpm, confidence = bpm.detect_bpm_file(filepath)
        except Exception as exc:
            self.report({"ERROR"}, f"Failed to analyze audio: {exc}")
            return {"CANCELLED"}

        settings = context.scene.lfo_settings
        settings.last_bpm_source = os.path.basename(filepath)
        settings.last_bpm_confidence = confidence
        set_bpm_preserving_source(settings, detected_bpm)
        driver_ns.refresh_lfo_drivers(context.scene)

        self.report(
            {"INFO"},
            f"Detected {detected_bpm:.2f} BPM from {settings.last_bpm_source} "
            f"({confidence:.0%} confidence)",
        )
        return {"FINISHED"}


class LFO_OT_scale_bpm(bpy.types.Operator):
    bl_idname = "lfo.scale_bpm"
    bl_label = "Scale BPM"
    bl_description = "Halve or double the scene BPM (useful for octave-shifted detection)"
    bl_options = {"REGISTER", "UNDO"}

    factor: FloatProperty(name="Factor", default=1.0, min=0.1, max=10.0)

    def execute(self, context):
        settings = context.scene.lfo_settings
        new_bpm = max(1.0, min(400.0, settings.bpm * self.factor))
        set_bpm_preserving_source(settings, new_bpm)
        driver_ns.refresh_lfo_drivers(context.scene)
        return {"FINISHED"}


class LFO_OT_set_rate_preset(bpy.types.Operator):
    bl_idname = "lfo.set_rate_preset"
    bl_label = "Set LFO Rate Preset"
    bl_description = "Set the active LFO rate in the currently selected unit (Beats or Bars)"
    bl_options = {"REGISTER", "UNDO"}

    value: FloatProperty(name="Rate Value", default=1.0, min=0.0625, max=256.0)

    @classmethod
    def poll(cls, context):
        scene = getattr(context, "scene", None)
        if scene is None:
            return False
        settings = scene.lfo_settings
        return 0 <= settings.active_index < len(settings.items)

    def execute(self, context):
        settings = context.scene.lfo_settings
        item = settings.items[settings.active_index]
        item.rate_value = self.value
        return {"FINISHED"}


class LFO_OT_apply_driver(bpy.types.Operator):
    bl_idname = "lfo.apply_driver"
    bl_label = "Apply LFO Driver"
    bl_description = "Add a scripted driver referencing the selected LFO"
    bl_options = {"REGISTER", "UNDO"}

    lfo_name: StringProperty(name="LFO Name", default="")
    target_index: IntProperty(name="Array Index", default=-1, options={"HIDDEN"})

    def execute(self, context):
        if not self.lfo_name:
            self.report({"WARNING"}, "No LFO specified.")
            return {"CANCELLED"}

        pointer = getattr(context, "button_pointer", None)
        prop = getattr(context, "button_prop", None)
        if pointer is None or prop is None:
            self.report({"WARNING"}, "Right-click a drivable property to apply an LFO.")
            return {"CANCELLED"}

        # Prefer the index captured when drawing the context submenu, since
        # Blender may not preserve context.button_index inside execute().
        index = self.target_index
        if index < 0:
            prop_tuple = getattr(context, "property", None)
            if prop_tuple is not None and len(prop_tuple) >= 3:
                index = int(prop_tuple[2])
        if index < 0:
            index = int(getattr(context, "button_index", -1))

        expr = math_engine.format_driver_expression(self.lfo_name)
        is_array = getattr(prop, "is_array", False)

        try:
            if is_array and index >= 0:
                fcurve = pointer.driver_add(prop.identifier, index)
            else:
                fcurve = pointer.driver_add(prop.identifier)
        except Exception as exc:
            self.report({"ERROR"}, f"Cannot add driver to '{prop.identifier}': {exc}")
            return {"CANCELLED"}

        if isinstance(fcurve, list):
            for fc in fcurve:
                fc.driver.type = "SCRIPTED"
                fc.driver.expression = expr
        else:
            fcurve.driver.type = "SCRIPTED"
            fcurve.driver.expression = expr

        driver_ns.install_namespace()
        driver_ns.refresh_lfo_drivers(context.scene)
        self.report({"INFO"}, f"Applied {expr} to {prop.name}")
        return {"FINISHED"}


CLASSES = (
    LFO_OT_add,
    LFO_OT_remove,
    LFO_OT_duplicate,
    LFO_OT_copy_expression,
    LFO_OT_analyze_mp3,
    LFO_OT_scale_bpm,
    LFO_OT_set_rate_preset,
    LFO_OT_apply_driver,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
