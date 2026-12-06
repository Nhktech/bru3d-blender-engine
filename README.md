# @bru3D Toon Animation Engine

A clean, modular, production-ready **Blender 4.0 – 4.2+ / Cycles** toon
animation engine built for vertical `9:16` explainers and horizontal `16:9`
films. It ships with a real armature character rig, a continuous camera
choreography system with nine adaptive modes, procedural pastel materials, a
human-anchored world builder, crisp 3D callouts, a verified CC0 `.glb` starter
library, and a Kaggle-ready render runner.

```
engine/
├── scene_core.py      # render profile, GPU/CPU, camera-only sky, cool fill, moods
├── materials.py       # @bru3D palette, toon shader, patterns, safe outlines
├── camera_rig.py      # one unbroken camera + 9 adaptive modes
├── world_builders.py  # boxes, cutaway rooms, doors, windows, stairs, roads, cables
├── characters.py      # StylizedCharacter armature + GLB import / actions
├── overlays_3d.py     # pill callouts, arrows, checks, X, rewind, cones, rings
├── tech_builders.py   # device chassis, screens, LEDs, gears, CCTV, PCB
├── bio_builders.py    # brain, heart, blood flow, cell, gauge meter
└── render_runner.py   # contact sheets + H.264 MP4 export
assets/                # 32 verified CC0 .glb models + MANIFEST.json
tests/
├── verify_engine.py   # one-frame end-to-end verification render
├── smoke_api.py       # every camera mode, overlay, rain, GLB action
└── verify_universal_pro.py  # 4-niche 2x2 universal contact sheet
```

## v2 Pro Universal additions

* **Architecture:** `build_door`, `open_door`, `build_window`, `build_stairs`,
  `build_fence_wall`, `build_cloud`, `build_road_segment`.
* **Tech / mechanics:** `build_device_chassis`, `set_led_state`,
  `build_screen_display` (monitor/phone; graph/ecg/alert/video_grid/loading),
  `build_gear`, `spin_gear`, `build_cctv_camera`, `build_pcb_board`.
* **Health / psychology:** `build_brain` + `pulse_neural_path`,
  `build_heart_cutaway` + `animate_heartbeat`, blood-cell flow,
  `build_cell_cutaway`, `build_gauge_meter`, `set_gauge_value`.
* **Cleaner presentation:** cutaway walls are matte and pattern-free; floors,
  table tops and brick exteriors keep subtle low-contrast detail. A soft,
  shadowless cool fill sun lifts the shadow side. Transparent surfaces route
  shadow rays to `Transparent BSDF`, so windows, glass and cell membranes never
  leave noisy black speckles.
* **Upright glyphs:** `make_checkmark`, `make_red_x`, `make_arrow` and
  `make_rewind_badge` accept `cam=` and are rebuilt in the X-Z plane, facing
  `-Y`, then billboarded to the active camera.
* **Character shoes:** shoes are bone-parented to `leg_L` / `leg_R` at the
  ankle and stay attached through `walk_to`, `climb`, `sit_on` and `react`.

## Requirements

* Blender **4.0 – 4.2+** (tested on 4.0.2 inside Ubuntu proot on Android)
* Cycles renderer (bundled)
* `numpy` for the glTF importer / contact-sheet compositor
  (`apt-get install python3-numpy` on Ubuntu builds)

## Quick start

```python
import sys
sys.path.insert(0, "/path/to/bru3d-blender-engine")

from engine.scene_core import clear_scene, setup_scene, set_mood
from engine.materials import make_toon_mat, flash_highlight, PALETTE
from engine.world_builders import build_cutaway_room, build_pipe_or_cable, animate_curve_reveal
from engine.characters import StylizedCharacter, spawn_glb, play_glb_action
from engine.camera_rig import CameraRig
from engine.overlays_3d import make_callout
from engine.render_runner import render_still

clear_scene(remove_worlds=True)  # drop Blender's factory cube/camera/light
scene = setup_scene(aspect="9:16", fps=24, samples=8, gpu="AUTO")
set_mood(1, "day")

room = build_cutaway_room(width=4.4, depth=3.6, height=2.7)
cable = build_pipe_or_cable(
    "Cable", [(-1.6, 1.5, 0.1), (-1.6, 1.5, 2.0), (1.0, 1.5, 1.6)],
    radius=0.03, outline=0.009,
)
animate_curve_reveal(cable, 4, 40)

hero = StylizedCharacter("Hero", loc=(-1.0, 0.2, 0.0))
hero.walk_to((-1.4, 0.2), (-0.2, 0.2), 1, 36)
hero.react("wave", 36, 46)

rig = CameraRig(scene=scene, aspect="9:16")
make_callout("Note", "SAFE ZONE", (-0.1, 0.0, 2.0), rig.cam, 1, 44)
rig.evaluate_waypoints([
    {"t": 0.0,  "pos": (5.4, -7.6, 4.3), "target": (0, 0, 1.0),
     "mode": "WHIP_SWOOP", "lift": 1.1, "lens": 30},
    {"t": 1.25, "pos": (3.2, -5.0, 3.1), "target": (0, 0, 0.95),
     "mode": "DOLLY_REVEAL", "lens": 34},
    {"t": 2.0,  "pos": (2.2, -3.9, 2.75), "target": (-0.1, 0, 0.9)}, 
], fps=24)

render_still("/tmp/still.png", frame=30)
```

> `render_runner.build_demo_scene()` clears the factory scene automatically.
> In your own scripts, call `clear_scene(remove_worlds=True)` when starting
> from Blender's default cube/camera/light.

Run any scene inside Blender headless:

```bash
blender -b --factory-startup --python my_scene.py
```

## Module API

### `engine.scene_core`

| Signature | Purpose |
| --- | --- |
| `hex_to_rgb(hex_color, linear=True)` | sRGB hex → Blender linear RGB |
| `setup_scene(aspect="9:16", fps=24, samples=8, gpu="AUTO", resolution=None, transparent=False, frame_start=1, frame_end=240, denoise=False, sun_energy=4.0, sky_color="#bcd9f2", fill_energy=0.55, fill_color="#bcd9f2")` | Configure the full Cycles toon scene and shadowless cool fill |
| `configure_gpu(prefer="AUTO") -> str` | CUDA/OptiX/HIP/Metal/oneAPI with CPU fallback |
| `configure_cycles(samples=8, denoise=False, device="AUTO") -> str` | 1 bounce, 0 diffuse/glossy, 8 transparent |
| `setup_world(scene=None, sky_color="#bcd9f2")` | Camera-only sky (Light Path) |
| `setup_sun(scene=None, energy=4.0, color="#fff3dd", rotation=(52,0,35))` | Hard `angle=0.0` sun |
| `setup_fill_light(scene=None, energy=0.55, color="#bcd9f2")` | Soft shadowless fill sun |
| `set_mood(frame, mood="day", keyframe=True)` | `day`, `storm`, `night`, `alert`, `warm` |
| `set_world_strength(strength, frame=None)` | Fade the sky |
| `clear_scene(remove_worlds=False)` | Clean factory scene |
| `apply_mood_timeline(timeline, fps=24)` | `[("day",0.0),("storm",2.0)]` |

### `engine.materials`

| Signature | Purpose |
| --- | --- |
| `PALETTE` | Exact 14-colour @bru3D identity |
| `make_toon_mat(name, color, ambient=0.40, highlight=False, alpha=1.0, pattern=None)` | Toon BSDF + Emission, patterns, alpha, HL nodes |
| `flash_highlight(mat, f0=1, f1=10, color="#4ade80", strength=6.0, peak=1.0)` | Keyframed Lime/Coral glow |
| `set_alpha(mat, alpha, frame=None)` | Cutaway / X-Ray keyframes |
| `make_outline_mat()` | Cycles-safe inverted-hull ink |
| `make_rim_outline_mat(threshold=0.12, color="#181818")` | Rim ink for curves |
| `add_outline(obj, thickness=0.022, bevel=False)` | Bevel → Solidify (flip normals, rim off) |
| `apply_outline_to_meshes(objects, thickness=0.018, bevel=False)` | Batch helper |

Patterns: `"tiles"`, `"brick"`, `"wood"`, `"soil_grass"` — all procedural
(`ShaderNodeTexBrick`, `ShaderNodeTexWave`, `ShaderNodeTexNoise`).

### `engine.camera_rig`

```python
CameraRig(scene=None, aspect="9:16", lens=None, name="BRU3D")
rig.look_at(position, target, frame=None)
rig.set_lens(lens, frame=None)
rig.evaluate_waypoints(waypoints, fps=24)  # bakes one continuous move
build_camera(scene=None, aspect="9:16")
apply_cam_waypoints(scene=None, waypoints=None, fps=24, aspect="9:16")
```

Nine modes: `LOCKED_HOLD`, `FOLLOW_PATH`, `WHIP_SWOOP`, `ORBIT_INSPECT`,
`DOLLY_REVEAL`, `PLAN_TOP_DOWN`, `VERT_TILT_PAN`, `SIDE_PROFILE_COMPARE`,
`MACRO_TO_MICRO_DIVE`. Waypoints accept `pos`, `target`, `mode`, `t`/`frame`,
`lens`, `ease`, `lift`, `follow`, `height`, `orbits`, `compare_shift`.

### `engine.world_builders`

```python
make_box(name, size=(1,1,1), loc=(0,0,0), rot=(0,0,0), mat=None, bevel=0.0, outline=0.02)
make_cyl(name, radius=0.1, depth=1.0, loc=(0,0,0), rot=(0,0,0), vertices=24, mat=None, outline=0.015, smooth=False)
make_sphere(name, radius=0.5, loc=(0,0,0), scale=(1,1,1), segments=24, rings=12, mat=None, outline=0.015, smooth=True)
make_cone(name, radius1=0.3, radius2=0.0, depth=1.0, loc=(0,0,0), rot=(0,0,0), vertices=24, mat=None, outline=0.015, smooth=False)

build_cutaway_room(width=4.0, depth=3.5, height=2.6, wall_thickness=0.16,
                   floor_pattern="tiles", wall_color="#e8dfc8")
build_door(name, loc, width=0.95, height=2.10, angle_deg=0.0, mat=None)
open_door(door_pivot, angle_deg, f0, f1)
build_window(name, loc, width=1.4, height=1.1)
build_stairs(name, loc, steps=8, width=1.0, total_height=2.6, total_depth=2.8)
build_fence_wall(name, length=6.0, height=1.8, loc=(0,0,0), rot_z=0.0)
build_cloud(name, loc, scale=1.0)
build_road_segment(name, length=20.0, width=4.0, loc=(0,0,0.01), dashed_lines=True)
build_pipe_or_cable(name, points, radius=0.025, mat=None, outline=0.008)
animate_curve_reveal(curve_obj, f_start, f_end)
build_environment_ground(size=40, road=True, grass_tufts=True)
build_stylized_tree(loc=(0,0,0), scale=1.0)
build_rain_system(bounds, count=40, f_start=1, f_end=120, speed=7.0)
pop_in(obj, f0, duration=8, from_scale=0.001)
pop_out(obj, f0, duration=8, to_scale=0.001)
set_visible(obj, visible, frame=None)
explode_part(obj, f0, parts=8, distance=1.2, duration=18)
```

All primitives apply scale **before** outlines so Solidify thickness stays
physically correct (1 unit = 1 metre).

### `engine.characters`

```python
StylizedCharacter(name="Hero", loc=(0,0,0), height=1.75,
                  hard_hat=True, visor=True, colors=None)
  .walk_to(p0, p1, f0, f1)
  .climb(x, y, z0, z1, f0, f1)
  .sit_on(pos, f0)
  .point_at(target, f0, f1)
  .react(kind, f0, f1)   # surprise | nod | wave | shake | shrug | jump

spawn_glb(asset_key_or_path, loc=(0,0,0), scale=1.0, rotation=(0,0,0),
          toon=True, outline=0.015)
play_glb_action(obj, action_name, f0, f1, loop=True)
list_glb_actions(path_or_key) -> list[str]
resolve_asset(asset_key_or_path) -> pathlib.Path
load_manifest() -> dict
```

`spawn_glb` preserves the asset's native root transform, converts imported
materials to Toon BSDF (reusing image textures through `ImageTexture → Toon`),
adds `#181818` outlines, and removes the importer's hidden bone-shape meshes.
`play_glb_action` retimes embedded actions with an NLA strip.

### `engine.overlays_3d`

```python
make_callout(name, text, loc, cam, f0, f1, color="#e8dfc8", bg_pill=True,
             text_size=0.14, max_width=2.2, padding=(0.10,0.06),
             float_amount=0.025)
make_arrow(name="Arrow", length=0.5, radius=0.035, color="#f2b632",
           direction=(0,0,-1), loc=(0,0,0), cam=None)
make_checkmark(name="Checkmark", size=0.4, thickness=0.06,
               color="#4ade80", loc=(0,0,0), cam=None)
make_red_x(name="RedX", size=0.4, thickness=0.07,
           color="#e64833", loc=(0,0,0), cam=None)
make_rewind_badge(name="Rewind", size=0.3, color="#e8dfc8",
                  loc=(0,0,0), bg_pill=True, cam=None)
make_sensor_cone(name="SensorCone", length=2.0, radius=0.6,
                 color="#38bdf8", alpha=0.18, loc=(0,0,0),
                 direction=(0,1,0))
make_pulse_ring(name="PulseRing", radius=0.3, color="#38bdf8",
                f0=1, f1=30, loc=(0,0,0))
billboard(obj, camera, name="BRU3D_Billboard")
```

Callouts use real text converted to mesh on a bevelled ink pill, with a
`COPY_ROTATION` constraint toward the camera.  The check/X/arrow/rewind
helpers are upright X-Z glyphs facing `-Y`; passing `cam=` adds camera
billboarding without changing the original public signatures.

### `engine.tech_builders`

```python
build_device_chassis(name="Device", size=(0.45,0.30,0.14), loc=(0,0,0),
                     body_color=PALETTE["light_slate"], port_count=4,
                     led_color=PALETTE["lime_green"])
set_led_state(led, on=True, color=None, frame=None)
build_screen_display(name="Display", width=0.8, height=0.5, loc=(0,0,0),
                     mode="monitor", screen_style="graph")
build_gear(name="Gear", teeth=12, radius=0.4, thickness=0.12,
           loc=(0,0,0), upright=True, color=...)
spin_gear(gear, rpm=30.0, f0=1, f1=120, reverse=False)
build_cctv_camera(name="CCTV", loc=(0,0,0), aim_at=(0,0,0), ...)
build_pcb_board(name="PCB", size=(1.2,0.9,0.04), loc=(0,0,0), ...)
```

Screen modes are `"monitor"`, `"tv"` and `"phone"`; styles are `"graph"`,
`"ecg"`, `"alert"`, `"video_grid"` and `"loading"`.

### `engine.bio_builders`

```python
build_brain(name="Brain", loc=(0,0,0), scale=1.0)
pulse_neural_path(path_obj, f0=1, f1=48, speed=5.0)
build_heart_cutaway(name="Heart", loc=(0,0,0), scale=1.0)
animate_heartbeat(heart_root, bpm=72.0, f0=1, f1=48)
build_cell_cutaway(name="Cell", loc=(0,0,0), radius=1.0)
build_gauge_meter(name="Gauge", loc=(0,0,0), radius=0.35, ...)
set_gauge_value(needle, ratio_0_to_1, frame=1)
```

Blood-cell particles, translucent membranes and emissive neural paths are
included.  Transparent membranes use the same shadow-ray bypass as windows,
so they do not speckle at low sample counts.

### `engine.render_runner`

```python
render_still(path, frame=None)
render_animation(path, frame_start=None, frame_end=None)
render_contact_sheet(frames, out_path, cols=4, cell_resolution=(360,640), samples=2, gap=8)
build_demo_scene(aspect="9:16", fps=24, samples=8, gpu="AUTO", frame_end=96)
```

CLI:

```bash
# 8-frame preview grid
blender -b --factory-startup --python engine/render_runner.py -- \
    --mode contact_sheet --output /tmp/sheet.png

# full H.264 MP4 (Dual-T4 CUDA on Kaggle)
blender -b --factory-startup --python engine/render_runner.py -- \
    --mode render --output /tmp/bru3d.mp4 --start 1 --end 96 --samples 8
```

## Verified CC0 asset library

`assets/MANIFEST.json` is generated by `tools/inspect_assets.py`; every file
was imported in Blender 4.0.2 and measured. Thirty-two models across six
categories (characters, animals, nature, furniture, architecture, vehicles)
are included, plus self-contained original CC0 airplane and helicopter GLBs.
See `assets/ATTRIBUTION.md` for source links and CC0 credits. The original
airplane and helicopter can be regenerated with
`tools/make_aircraft_assets.py`.

```bash
blender -b --factory-startup --python tools/inspect_assets.py
```

## Local verification

```bash
# one 360x640 frame @ 2 samples on CPU -> /tmp/verify_engine.png
blender -b --factory-startup --python tests/verify_engine.py

# every camera mode, overlay glyph, rain, GLB action, contact sheet
blender -b --factory-startup --python tests/smoke_api.py

# v2 four-niche 2x2 contact sheet @ 2 samples -> /tmp/pro_universal_sheet.png
blender -b --factory-startup --python tests/verify_universal_pro.py
```

## Kaggle

Open `kaggle_runner.ipynb`, enable a GPU accelerator (Dual T4), and run the
cells. The notebook installs **Blender 4.2.23 LTS** (falling back to the latest
4.2.x Linux build), clones or pulls this repository, then switches between:

```python
MODE = "contact_sheet"   # key frames -> clean preview grid
MODE = "render"          # full H.264 MP4 on CUDA
```

Both modes use `--gpu AUTO --samples 10`.

## Licence

Engine code: MIT (see `LICENSE`). Starter assets: CC0-1.0 (see
`assets/ATTRIBUTION.md`).
