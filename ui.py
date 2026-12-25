"""Shared UI panels (3D Viewport N-panel & Scene Properties) and context menu."""

from __future__ import annotations

import bpy

from . import driver_ns, math_engine

SHAPE_ICONS = {
    "SINE": "FORCE_HARMONIC",
    "TRIANGLE": "LINCURVE",
    "SAWTOOTH": "IPO_LINEAR",
    "SQUARE": "IPO_CONSTANT",
}


class LFO_UL_items(bpy.types.UIList):
    def draw_item(
        self,
        context,
        layout,
        data,
        item,
        icon,
        active_data,
        active_propname,
        index,
    ):
        if self.layout_type in {"DEFAULT", "COMPACT"}:
            row = layout.row(align=True)
            row.prop(
                item,
                "name",
                text="",
                emboss=False,
                icon=SHAPE_ICONS.get(item.shape, "DRIVER"),
            )
            value = driver_ns.evaluate_scene_lfo(context.scene, item)
            val_row = row.row(align=True)
            val_row.alignment = "RIGHT"
            val_row.label(text=f"{value:.3f}")
        elif self.layout_type == "GRID":
            layout.alignment = "CENTER"
            layout.label(text=item.name, icon=SHAPE_ICONS.get(item.shape, "DRIVER"))


def draw_lfo_panel(layout: bpy.types.UILayout, context: bpy.types.Context) -> None:
    """Shared panel layout for both the 3D Viewport N-panel and Scene Properties."""
    scene = context.scene
    settings = scene.lfo_settings

    # Warn if Blender's Auto Run Python Scripts is disabled (required for lfo()).
    prefs = getattr(context, "preferences", None)
    if prefs is not None and not prefs.filepaths.use_scripts_auto_execute:
        warn = layout.box()
        warn.alert = True
        warn.label(text="Enable 'Auto Run Python Scripts' in", icon="ERROR")
        warn.label(text="Preferences > Save & Load for lfo() drivers.")

    # Global BPM section.
    bpm_box = layout.box()
    bpm_row = bpm_box.row(align=True)
    bpm_row.prop(settings, "bpm", text="BPM")
    bpm_row.operator("lfo.analyze_mp3", text="Analyze MP3", icon="FILE_SOUND")

    if settings.last_bpm_source and settings.last_bpm_source != "Manual":
        info = f"Source: {settings.last_bpm_source}"
        if settings.last_bpm_confidence > 0.0:
            info += f" ({settings.last_bpm_confidence:.0%})"
        bpm_box.label(text=info, icon="INFO")

    # LFO list + controls.
    list_row = layout.row()
    list_row.template_list(
        "LFO_UL_items",
        "",
        settings,
        "items",
        settings,
        "active_index",
        rows=4,
    )

    col = list_row.column(align=True)
    col.operator("lfo.add_item", icon="ADD", text="")
    col.operator("lfo.remove_item", icon="REMOVE", text="")
    col.separator()
    col.operator("lfo.duplicate_item", icon="DUPLICATE", text="")

    # Active LFO editor.
    if 0 <= settings.active_index < len(settings.items):
        item = settings.items[settings.active_index]
        box = layout.box()
        box.prop(item, "name", text="Name")

        shape_row = box.row(align=True)
        shape_row.prop(item, "shape", expand=True)

        range_row = box.row(align=True)
        range_row.prop(item, "min_value", text="Min")
        range_row.prop(item, "max_value", text="Max")

        timing_col = box.column(align=True)
        timing_col.prop(item, "beat_division", text="Rate")
        timing_col.prop(item, "phase", text="Phase", slider=True)

        # Driver expression readout + copy button.
        expr = math_engine.format_driver_expression(item.name)
        current_val = driver_ns.evaluate_scene_lfo(scene, item)
        footer = box.row(align=True)
        footer.label(text=f"{expr}  =  {current_val:.3f}", icon="DRIVER")
        op = footer.operator("lfo.copy_expression", text="Copy", icon="COPYDOWN")
        op.lfo_name = item.name
    else:
        layout.label(text="Click + to add an LFO.", icon="INFO")


class LFO_PT_viewport_panel(bpy.types.Panel):
    bl_label = "LFO Drivers"
    bl_idname = "LFO_PT_viewport_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "LFO"

    def draw(self, context):
        draw_lfo_panel(self.layout, context)


class LFO_PT_scene_panel(bpy.types.Panel):
    bl_label = "LFO Drivers"
    bl_idname = "LFO_PT_scene_panel"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "scene"

    def draw(self, context):
        draw_lfo_panel(self.layout, context)


class LFO_MT_apply_driver_menu(bpy.types.Menu):
    bl_idname = "LFO_MT_apply_driver_menu"
    bl_label = "Apply LFO Driver"

    def draw(self, context):
        layout = self.layout
        scene = getattr(context, "scene", None)
        if scene is None or not scene.lfo_settings.items:
            layout.label(text="No LFOs defined", icon="INFO")
            return
        for item in scene.lfo_settings.items:
            op = layout.operator(
                "lfo.apply_driver",
                text=item.name,
                icon=SHAPE_ICONS.get(item.shape, "DRIVER"),
            )
            op.lfo_name = item.name


def _draw_context_menu(self, context):
    pointer = getattr(context, "button_pointer", None)
    prop = getattr(context, "button_prop", None)
    if pointer is None or prop is None:
        return
    if prop.type not in {"FLOAT", "INT", "BOOLEAN"}:
        return
    layout = self.layout
    layout.separator()
    layout.menu("LFO_MT_apply_driver_menu", icon="DRIVER")


CLASSES = (
    LFO_UL_items,
    LFO_PT_viewport_panel,
    LFO_PT_scene_panel,
    LFO_MT_apply_driver_menu,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.UI_MT_button_context_menu.append(_draw_context_menu)


def unregister():
    bpy.types.UI_MT_button_context_menu.remove(_draw_context_menu)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
