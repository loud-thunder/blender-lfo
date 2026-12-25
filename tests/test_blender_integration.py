"""Headless Blender integration test for the blender-lfo extension.

Run with:
    /Applications/Blender.app/Contents/MacOS/Blender --background --python tests/test_blender_integration.py
"""

from __future__ import annotations

import importlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave

import bpy
import numpy as np

# Add repo parent so we can import the package cleanly by folder name.
REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARENT_DIR = os.path.dirname(REPO_DIR)
PACKAGE_NAME = os.path.basename(REPO_DIR)
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)
if REPO_DIR not in sys.path:
    sys.path.insert(0, REPO_DIR)
if os.path.join(REPO_DIR, "tests") not in sys.path:
    sys.path.insert(0, os.path.join(REPO_DIR, "tests"))

addon = importlib.import_module(PACKAGE_NAME)
math_engine = importlib.import_module(f"{PACKAGE_NAME}.math_engine")
bpm_mod = importlib.import_module(f"{PACKAGE_NAME}.bpm")
import test_core


class TestBlenderIntegration(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=False)
        bpy.context.preferences.filepaths.use_scripts_auto_execute = True
        addon.register()

    def tearDown(self):
        addon.unregister()

    def test_namespace_registered_and_unregistered(self):
        self.assertIn("lfo", bpy.app.driver_namespace)
        addon.unregister()
        self.assertNotIn("lfo", bpy.app.driver_namespace)
        # Re-register so tearDown unregisters cleanly.
        addon.register()

    def test_driver_evaluates_across_frames(self):
        scene = bpy.context.scene
        scene.frame_start = 1
        scene.render.fps = 24
        scene.render.fps_base = 1.0
        settings = scene.lfo_settings
        settings.bpm = 120.0

        # Add an LFO via operator.
        bpy.ops.lfo.add_item()
        self.assertEqual(len(settings.items), 1)
        item = settings.items[0]
        item.name = "kick"
        item.shape = "SINE"
        item.min_value = 0.0
        item.max_value = 4.0
        item.rate_value = 1.0
        item.rate_unit = "BEATS"
        item.phase = 0.0

        cube = bpy.data.objects["Cube"]
        fcurve = cube.driver_add("location", 2)
        fcurve.driver.type = "SCRIPTED"
        fcurve.driver.expression = 'lfo("kick")'

        # Verify evaluated cube.location.z matches math_engine across frames.
        for frame in (1, 4, 7, 10, 13, 19, 25):
            scene.frame_set(frame)
            depsgraph = bpy.context.evaluated_depsgraph_get()
            eval_cube = cube.evaluated_get(depsgraph)
            time_sec = (frame - scene.frame_start) / 24.0
            expected = math_engine.evaluate_lfo(
                time_seconds=time_sec,
                bpm=120.0,
                beat_division=1.0,
                phase=0.0,
                shape="SINE",
                min_value=0.0,
                max_value=4.0,
            )
            self.assertAlmostEqual(
                eval_cube.location.z,
                expected,
                places=4,
                msg=f"Frame {frame}: expected {expected}, got {eval_cube.location.z}",
            )

    def test_unique_names_and_duplicate(self):
        settings = bpy.context.scene.lfo_settings
        bpy.ops.lfo.add_item()
        bpy.ops.lfo.add_item()
        self.assertEqual(settings.items[0].name, "LFO")
        self.assertEqual(settings.items[1].name, "LFO_2")

        settings.active_index = 0
        settings.items[0].shape = "SQUARE"
        settings.items[0].max_value = 5.0
        bpy.ops.lfo.duplicate_item()
        self.assertEqual(len(settings.items), 3)
        dup = settings.items[2]
        self.assertEqual(dup.name, "LFO_3")
        self.assertEqual(dup.shape, "SQUARE")
        self.assertAlmostEqual(dup.max_value, 5.0, places=5)

    def test_bars_unit_and_rate_preset(self):
        scene = bpy.context.scene
        scene.frame_start = 1
        scene.render.fps = 24
        scene.render.fps_base = 1.0
        settings = scene.lfo_settings
        settings.bpm = 120.0

        bpy.ops.lfo.add_item()
        item = settings.items[0]
        item.name = "pad"
        item.shape = "TRIANGLE"
        item.min_value = 0.0
        item.max_value = 10.0
        item.rate_unit = "BARS"

        bpy.ops.lfo.set_rate_preset(value=0.5)
        self.assertAlmostEqual(item.rate_value, 0.5, places=5)
        # 0.5 bars = 2 beats. At 120 BPM, 2 beats = 1.0s. At 0.25s (frame 7), phase = 0.25 => value = 5.0.
        scene.frame_set(7)
        val = bpy.app.driver_namespace["lfo"]("pad")
        self.assertAlmostEqual(val, 5.0, places=4)

    def test_scale_bpm_and_manual_reset(self):
        settings = bpy.context.scene.lfo_settings
        settings.last_bpm_source = "track.mp3"
        settings.last_bpm_confidence = 0.46
        bpy.ops.lfo.scale_bpm(factor=0.5)
        self.assertAlmostEqual(settings.bpm, 60.0, places=3)
        self.assertEqual(settings.last_bpm_source, "track.mp3")
        self.assertAlmostEqual(settings.last_bpm_confidence, 0.46, places=3)

        bpy.ops.lfo.scale_bpm(factor=2.0)
        self.assertAlmostEqual(settings.bpm, 120.0, places=3)
        self.assertEqual(settings.last_bpm_source, "track.mp3")

        # Direct user edit resets source back to Manual.
        settings.bpm = 128.0
        self.assertEqual(settings.last_bpm_source, "Manual")
        self.assertAlmostEqual(settings.last_bpm_confidence, 0.0, places=5)

    def test_apply_driver_single_axis_only(self):
        settings = bpy.context.scene.lfo_settings
        bpy.ops.lfo.add_item()
        settings.items[0].name = "spin"

        cube = bpy.data.objects["Cube"]
        rot_prop = cube.bl_rna.properties["rotation_euler"]

        with bpy.context.temp_override(
            button_pointer=cube,
            button_prop=rot_prop,
            button_index=-1,  # Simulate Blender dropping button_index in execute()
        ):
            res = bpy.ops.lfo.apply_driver(lfo_name="spin", target_index=0)
        self.assertEqual(res, {"FINISHED"})

        drivers = list(cube.animation_data.drivers)
        self.assertEqual(len(drivers), 1)
        self.assertEqual(drivers[0].data_path, "rotation_euler")
        self.assertEqual(drivers[0].array_index, 0)
        self.assertEqual(drivers[0].driver.expression, 'lfo("spin")')

    def test_mp3_bpm_detection_end_to_end(self):
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            self.skipTest("ffmpeg not installed; skipping synthetic MP3 test")

        target_bpm = 128.0
        sr = 22050
        samples = test_core.make_click_track(target_bpm, duration_seconds=12.0, sample_rate=sr)
        pcm16 = np.clip(samples * 32767.0, -32768, 32767).astype(np.int16)

        with tempfile.TemporaryDirectory() as tmpdir:
            wav_path = os.path.join(tmpdir, "click.wav")
            mp3_path = os.path.join(tmpdir, "click_128.mp3")
            with wave.open(wav_path, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sr)
                wf.writeframes(pcm16.tobytes())

            subprocess.run(
                [ffmpeg, "-y", "-loglevel", "error", "-i", wav_path, "-b:a", "128k", mp3_path],
                check=True,
            )

            detected, confidence = bpm_mod.detect_bpm_file(mp3_path)
            self.assertAlmostEqual(
                detected,
                target_bpm,
                delta=1.5,
                msg=f"MP3 BPM detection expected ~{target_bpm}, got {detected} (conf={confidence})",
            )
            self.assertGreater(confidence, 0.1)


def main():
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestBlenderIntegration)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        sys.exit(1)


if __name__ == "__main__":
    main()
