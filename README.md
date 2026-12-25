<div align="center">

# 〰️ Blender LFO

**BPM-synced LFOs accessible directly in Blender drivers via `lfo("name")`.**

[![Version](https://img.shields.io/badge/version-1.0.0-emerald.svg?style=flat-square)](https://github.com/loud-thunder/blender-lfo/releases/tag/v1.0.0)
[![Blender](https://img.shields.io/badge/Blender-4.2%2B-orange.svg?style=flat-square)](https://www.blender.org/)
[![Python](https://img.shields.io/badge/Python-Zero%20Deps-blue.svg?style=flat-square)](https://github.com/loud-thunder/blender-lfo)
[![License: GPL-3.0-or-later](https://img.shields.io/badge/License-GPL--3.0--or--later-blue.svg?style=flat-square)](blender_manifest.toml)

</div>

---

## Why Blender LFO?

Animating rhythmic motion in Blender usually means hand-keyframing curves or pasting fragile `sin(frame * ...)` math into every driver expression — and recalculating everything whenever the tempo changes. **Blender LFO** gives you named, BPM-synced oscillators in one panel so you can drive any property with `lfo("kick")`, analyze an MP3 to grab its tempo automatically, and tweak shapes, ranges, or rates live.

## At a Glance

| Capability | Details |
| --- | --- |
| **Driver Function** | `lfo("name")` (and optional `lfo("name", frame)`) registered in `bpy.app.driver_namespace` |
| **Waveforms** | `Sine`, `Triangle`, `Sawtooth`, `Square` |
| **Tempo / BPM** | Manual BPM input, **÷2** / **×2** octave buttons, and automatic MP3/audio BPM detection |
| **Rate & Timing** | Numeric **Rate** input in **Beats** or **Bars** (`1 Bar = 4 Beats`), presets (`1/4`, `1/2`, `1`, `2`, `4`), and **Phase** (`0.0–1.0`) |
| **UI Locations** | 3D Viewport N-panel (`LFO` tab), **Properties > Scene > LFO Drivers**, and right-click **Apply LFO Driver** menu |
| **Dependencies** | None — uses Blender's built-in `aud` and `numpy` |

## Key Features

- **Direct Driver Integration:** Reference any LFO in scripted driver expressions with `lfo("name")`, or click **Copy** to grab the expression for the clipboard. Optional `frame` argument lets you offset or remap time (e.g. `lfo("kick", frame - 4)`).
- **Single-Axis Right-Click Apply:** Right-click any drivable float, int, or boolean property (including a single axis like **Rotation X**) and choose **Apply LFO Driver** to attach `lfo("name")` to just that component.
- **Zero-Dependency MP3 BPM Analysis:** Click **Analyze MP3** to detect tempo from `.mp3`, `.wav`, `.flac`, or `.ogg` files using a log-energy onset envelope and autocorrelation via Blender's `aud` and `numpy` — without touching the Video Sequencer. Shows the detected source filename and confidence score, with **÷2** and **×2** buttons to fix half-time/double-time detections.
- **Flexible Rate Controls:** Enter custom decimal rates in **Beats** or **Bars** (`1 Bar = 4 Beats`), click quick presets (`1/4`, `1/2`, `1`, `2`, `4`), and adjust **Min**, **Max** (supports inverted ranges), and **Phase**.
- **Live Readout & Refresh:** View the current evaluated value right next to each LFO in the list; edits to BPM or LFO parameters immediately refresh all dependent drivers.

## Installation

### Download from GitHub Releases (Recommended)

1. Download [`blender_lfo-1.0.0.zip`](https://github.com/loud-thunder/blender-lfo/releases/download/v1.0.0/blender_lfo-1.0.0.zip) from the [v1.0.0 release](https://github.com/loud-thunder/blender-lfo/releases/tag/v1.0.0).
2. In Blender, open **Edit > Preferences > Get Extensions > Install from Disk**.
3. Select `blender_lfo-1.0.0.zip` and enable **Blender LFO**.
4. Enable **Auto Run Python Scripts** in **Edit > Preferences > Save & Load** so `lfo("name")` evaluates automatically in drivers.

### Build from Source

```bash
git clone https://github.com/loud-thunder/blender-lfo.git
cd blender-lfo
blender --command extension validate .
blender --command extension build
```

Then install the generated `blender_lfo-1.0.0.zip` via **Edit > Preferences > Get Extensions > Install from Disk**.

## Quick Start

1. Open the **LFO** tab in the 3D Viewport sidebar (`N`) or **Properties > Scene > LFO Drivers**.
2. Set the scene **BPM** manually, or click **Analyze MP3** to detect it from an audio file.
3. Click **+** to add an LFO, name it `kick`, pick a **Shape** (`Sine`, `Triangle`, `Sawtooth`, or `Square`), and set **Min** / **Max**, **Rate**, and **Phase**.
4. Right-click any drivable property (e.g. **Location Z** or **Rotation X**) and select **Apply LFO Driver > kick** — or paste `lfo("kick")` directly into a driver expression.

## Development & Tests

Run the unit tests and headless Blender integration suite:

```bash
blender --background --python-exit-code 1 --python-expr "import unittest, sys; sys.path.insert(0, '.'); unittest.main(module=None, argv=['unittest', 'discover', '-s', 'tests', '-p', 'test_core.py', '-v'])"
blender --background --python-exit-code 1 --python tests/test_blender_integration.py
blender --command extension validate .
```

## License

GPL-3.0-or-later — declared in [blender_manifest.toml](blender_manifest.toml).
