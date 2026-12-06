# REPO_BUILD_REPORT — @bru3D Toon Animation Engine v2.0 Pro Universal

**Generated:** 2026-12-06  
**Repository:** https://github.com/Nhktech/bru3d-blender-engine  
**Owner:** `Nhktech`  
**Engine commit:** `b078b05b1a8823c247b7780007a3d4c72c347cd9`  
**Report commit:** see `git log -1 --format=%H`  
**Baseline tag:** `v1.0` (annotated, preserved)  
**Publish status:** PUBLISHED — v2.0 Pro Universal live on `origin master`

---

## 1. Executive summary

The engine at `~/what-if/bru3d-blender-engine` was upgraded from v1 to **v2.0
Pro Universal Edition** and verified locally in **Blender 4.0.2**.  The existing
public API remains backward compatible; v2 adds architecture, tech/mechanics and
health/psychology builders, upright camera-facing glyphs, a soft shadowless fill
light, an alpha-shadow bypass, a 32-file verified CC0 GLB library, a four-niche
universal verification test, and a Blender 4.2.23 LTS Kaggle runner.

The three protected projects (`blender-animation-engine`, `what-if-studio`,
`video-sound-designer`) were not modified.  v1 is preserved as annotated tag
`v1.0`.

### Verification at a glance

| Check | Result |
| --- | --- |
| `tests/verify_engine.py` | **PASS** — 360×640 PNG, 220,362 bytes |
| `tests/smoke_api.py` | **PASS** — 1×1 smoke sheet, 287,651 bytes |
| `tests/verify_universal_pro.py` | **PASS** — 2×2 sheet, 744×1304, 1,253,460 bytes |
| Contact-sheet CLI | **PASS** — 459,592-byte PNG, `--samples 2` |
| MP4 CLI | **PASS** — 139,750-byte H.264 MP4, `--samples 1` |
| `tools/inspect_assets.py` | **PASS** — 32/32 assets imported, 0 failed, 0 removed |
| `python3 -m py_compile` | **PASS** — all engine, test and tool modules |

---

## 2. Environment and baseline

* **Local verification:** Ubuntu proot on Android, Blender **4.0.2**, Cycles,
  CPU fallback (`--gpu CPU`).
* **Production target:** Blender **4.0 – 4.2+**, Kaggle Dual T4 with CUDA/OptiX;
  the runner reports the selected device and falls back to CPU automatically.
* **Baseline preserved:** dual `9:16` 1080×1920 / `16:9` 1920×1080, 24 fps,
  Standard view transform, Look None, Cycles GPU with CPU fallback, 8 samples,
  max bounces 1, diffuse/glossy 0, transparent 8, no denoise, persistent data,
  camera-only sky, five moods, the exact pastel palette, and toon outlines.

---

## 3. Repository tree

```text
engine/
├── scene_core.py        # render profile, GPU/CPU, camera-only sky, cool fill, moods
├── materials.py         # @bru3D palette, toon shader, patterns, safe outlines
├── camera_rig.py        # one unbroken camera + 9 adaptive modes
├── world_builders.py    # boxes, cutaway rooms, doors, windows, stairs, roads, cables
├── characters.py        # StylizedCharacter armature + GLB import / actions
├── overlays_3d.py       # callouts, arrows, checks, X, rewind, cones, rings
├── tech_builders.py     # device chassis, screens, LEDs, gears, CCTV, PCB
├── bio_builders.py      # brain, heart, blood flow, cell, gauge meter
└── render_runner.py     # contact sheets + H.264 MP4 export
assets/                  # 32 verified CC0 .glb models + MANIFEST.json + ATTRIBUTION.md
tests/
├── verify_engine.py     # one-frame end-to-end verification render
├── smoke_api.py         # every camera mode, overlay, rain, GLB action
└── verify_universal_pro.py  # 4-niche 2x2 universal contact sheet
tools/
├── inspect_assets.py    # Blender import / measurement / manifest generation
└── make_aircraft_assets.py  # reproducible original CC0 airplane + helicopter
```

---

## 4. v2 API surface

### `engine.scene_core`

```python
setup_scene(...,
            sun_energy=4.0,
            sky_color="#bcd9f2",
            fill_energy=0.55,
            fill_color="#bcd9f2")
setup_fill_light(scene=None, energy=0.55, color="#bcd9f2")
set_mood(frame, mood="day", keyframe=True)
```

`setup_fill_light()` adds a secondary soft `SUN` named `BRU3D_Fill` with
shadows disabled.  Moods update and keyframe the fill colour/energy.

### `engine.world_builders`

```python
build_door(name, loc, width=0.95, height=2.10, angle_deg=0.0, mat=None)
open_door(door_pivot, angle_deg, f0, f1)
build_window(name, loc, width=1.4, height=1.1)
build_stairs(name, loc, steps=8, width=1.0,
             total_height=2.6, total_depth=2.8)
build_fence_wall(name, length=6.0, height=1.8,
                 loc=(0, 0, 0), rot_z=0.0)
build_cloud(name, loc, scale=1.0)
build_road_segment(name, length=20.0, width=4.0,
                   loc=(0, 0, 0.01), dashed_lines=True)
```

`build_cutaway_room()` keeps two full walls and two cutaway half-walls.  Walls,
trim and baseboards are matte and `pattern=None`; subtle patterns remain only on
floors and low, horizontal surfaces.

### `engine.tech_builders`

```python
build_device_chassis(name="Device", size=(0.45, 0.30, 0.14),
                     loc=(0, 0, 0), body_color=PALETTE["light_slate"],
                     port_count=4, led_color=PALETTE["lime_green"])
set_led_state(led, on=True, color=None, frame=None)
build_screen_display(name="Display", width=0.8, height=0.5,
                     loc=(0, 0, 0), mode="monitor",
                     screen_style="graph")
build_gear(name="Gear", teeth=12, radius=0.4, thickness=0.12,
           loc=(0, 0, 0), upright=True, color=...)
spin_gear(gear, rpm=30.0, f0=1, f1=120, reverse=False)
build_cctv_camera(name="CCTV", loc=(0, 0, 0), aim_at=(0, 0, 0), ...)
build_pcb_board(name="PCB", size=(1.2, 0.9, 0.04), loc=(0, 0, 0), ...)
```

Screen modes: `monitor`, `tv`, `phone`.  Screen styles: `graph`, `ecg`, `alert`,
`video_grid`, `loading`.

### `engine.bio_builders`

```python
build_brain(name="Brain", loc=(0, 0, 0), scale=1.0)
pulse_neural_path(path_obj, f0=1, f1=48, speed=5.0)
build_heart_cutaway(name="Heart", loc=(0, 0, 0), scale=1.0)
animate_heartbeat(heart_root, bpm=72.0, f0=1, f1=48)
build_cell_cutaway(name="Cell", loc=(0, 0, 0), radius=1.0)
build_gauge_meter(name="Gauge", loc=(0, 0, 0), radius=0.35, ...)
set_gauge_value(needle, ratio_0_to_1, frame=1)
```

The cell membrane is a translucent cutaway with no full-sphere rim shell, so it
reads as a cell rather than a black disk.  Blood-cell particles and emissive
neural paths are included.

### `engine.overlays_3d`

```python
make_arrow(..., cam=None)
make_checkmark(..., cam=None)
make_red_x(..., cam=None)
make_rewind_badge(..., cam=None)
```

The glyphs are rebuilt upright in the X–Z plane, facing `-Y`, then billboarded
to the active camera when `cam=` is supplied.  Existing call signatures still
work with `cam=None`.

### `engine.materials`

* `alpha < 0.99` routes `Light Path -> Is Shadow Ray` to `Transparent BSDF`, so
  transparent windows, glass and membranes never cast noisy shadow speckles.
* `set_alpha()` retrofits the same bypass on existing materials.
* Pattern contrast was reduced; wall materials use `pattern=None`.

### `engine.characters`

Shoes are bone-parented to `leg_L` / `leg_R` at the ankle.  Blender anchors
`BONE` children at the bone **tail**, so the parent inverse now includes the
tail offset.  Feet remain attached and grounded through `walk_to()`, `climb()`,
`sit_on()` and `react()`.

---

## 5. Verified CC0 asset library

**32 binary glTF files**, all with `glTF` magic and successful Blender imports:

| Category | Count | Assets |
| --- | ---: | --- |
| animals | 4 | cat, fox, quaternius_shiba, vuena_owl |
| architecture | 2 | quaternius_building_medium, quaternius_building_small |
| characters | 4 | kaykit_knight, kenney_worker, quaternius_female_casual, quaternius_male_casual |
| furniture | 11 | bed_single, chair, kenney_desk, kenney_fridge, kenney_lamp, kenney_laptop, kenney_sofa, kenney_table, kenney_toilet, kenney_tv, sink |
| nature | 5 | bush_common, quaternius_grass, quaternius_pine, rock_medium, tree_common |
| vehicles | 6 | airplane, helicopter, cone, sedan, motorcycle, truck_red |

Manifest totals: **108,286 triangles**, **178 animation actions**, **229 bones**.
`assets/MANIFEST.json` reports `count=32`, `removed=[]`, `failed=[]`.

### New in v2

`quaternius_shiba`, `vuena_owl`, `kenney_worker`, `quaternius_female_casual`,
`quaternius_male_casual`, `kenney_desk`, `kenney_fridge`, `kenney_lamp`,
`kenney_laptop`, `kenney_sofa`, `kenney_table`, `kenney_toilet`, `kenney_tv`,
`quaternius_grass`, `quaternius_pine`, `airplane`, `helicopter`, `cone`,
`sedan`, `motorcycle`.

### Provenance

* Quaternius, Vuena, KayKit, Kenney and verified CC0 mirrors (`shorepine/kenney`,
  `bstrauss23/quaternius-models`, `Dustyluc123/goblo`).
* External Kenney textures are present at `assets/vehicles/Textures/`,
  `assets/vehicles/kenney_car/Textures/` and `assets/characters/Textures/`.
* No verified CC0 airplane or helicopter GLB was available, so both aircraft
  were authored from Blender primitives and dedicated to **CC0-1.0**.  They are
  reproducible with `tools/make_aircraft_assets.py`.
* Non-glTF, corrupt and non-CC0 candidates were rejected.  `inspect_assets.py`
  imported every remaining file and regenerated the manifest.

See `assets/ATTRIBUTION.md` for source links and credits.

---

## 6. Verification results

### 6.1 Core end-to-end render

```bash
blender -b --factory-startup --python tests/verify_engine.py
```

```text
[verify] objects=39 meshes=30 curves=2 armatures=2 materials=32 actions=26
[verify] output size=220362 bytes valid_png=True
[verify] PASS
```

The render confirms the bone-parented shoes, matte cutaway walls, baseboards,
floor-only pattern and the cool fill light.

### 6.2 API / camera / overlay smoke test

```bash
blender -b --factory-startup --python tests/smoke_api.py
```

```text
[smoke] objects=115 actions=35 materials=71
[smoke] output size=287651 bytes valid_png=True
[smoke] PASS
```

All nine camera modes, every overlay glyph (upright check/X/arrow/rewind), rain,
GLB actions, patterns and the contact-sheet renderer were exercised.

### 6.3 Universal Pro four-niche sheet

```bash
blender -b --factory-startup --python tests/verify_universal_pro.py
```

```text
[pro] shoes: both bone-parented and grounded at frame 24
[pro] home:    /tmp/bru3d_pro_cells_*/0_home.png    (222,894 bytes)
[pro] tech:    /tmp/bru3d_pro_cells_*/1_tech.png    (309,435 bytes)
[pro] health:  /tmp/bru3d_pro_cells_*/2_health.png  (232,429 bytes)
[pro] outdoor: /tmp/bru3d_pro_cells_*/3_outdoor.png (289,917 bytes)
[pro] sheet:   /tmp/pro_universal_sheet.png         (1,253,460 bytes)
[pro] OK cells=4 sheet=744x1304 variance=0.07161
```

The test writes `/tmp/pro_universal_sheet.png` with four **360×640** cells at
**2 samples**:

1. architecture / home
2. tech / mechanics
3. health / psychology
4. outdoor / transport

Each niche is an isolated scene.  The test asserts PNG validity, cell count,
sheet dimensions, non-zero variance and bone-parented grounded shoes.

### 6.4 CLI render paths

```bash
blender -b --factory-startup --python engine/render_runner.py -- \
  --mode contact_sheet --frames 1,30 --samples 2 --gpu CPU \
  --output /tmp/v2_cli_sheet.png
# PASS: 459,592-byte valid PNG

blender -b --factory-startup --python engine/render_runner.py -- \
  --mode render --start 1 --end 4 --samples 1 --gpu CPU \
  --output /tmp/v2_cli_render.mp4
# PASS: 139,750-byte H.264 MP4
```

The contact-sheet CLI now honours `--samples` (`max(1, int(args.samples))`).

### 6.5 Asset verification

```bash
blender -b --factory-startup --python tools/inspect_assets.py
```

```text
[inspect] 32 assets imported
[inspect] 0 failed, 0 removed
assets/MANIFEST.json updated
```

No missing-texture warnings remained after adding
`assets/characters/Textures/colormap.png`.  All 32 `.glb` files start with the
`glTF` magic bytes.

---

## 7. Production fixes in v2

* **Shoes no longer detach.**  Bone parenting uses the bone-tail parent matrix;
  the old head-based inverse caused shoes to sit at `z ≈ -0.76`.  Both shoes
  now stay attached and grounded at frame 24.
* **Cutaway walls are clean.**  Wall and trim materials use `pattern=None`;
  walls are matte pastel with crisp baseboards.  Subtle patterns remain only on
  floors, table tops and brick exteriors, avoiding vertical moire.
* **Transparent objects no longer cast speckled shadows.**  In `make_toon_mat`,
  `alpha < 0.99` mixes `Light Path -> Is Shadow Ray` into `Transparent BSDF`.
  The bypass is added after alpha/highlight and is retrofitted by `set_alpha()`.
* **Cool fill lighting.**  `scene_core.py` adds a soft secondary `SUN` with
  shadows off, lifting shadow sides without changing the hard key light.
* **Upright glyphs.**  Check, X, arrow and rewind are built in X–Z facing `-Y`
  and optionally camera-billboarded; they no longer render sideways or mirrored.
* **Screen styles are legible at low samples.**  Tech screens use procedural,
  non-noisy styles; the verification uses `video_grid` on the monitor and
  `alert` on the phone.
* **Cell membrane.**  The full-sphere rim shell was removed because it rendered
  as a black disk.  Membrane alpha is `0.28` with opaque receptor bumps and
  organelles for legibility.
* **Contact-sheet samples.**  `render_runner.py` passes the requested sample
  count into `render_contact_sheet()`.

---

## 8. Kaggle runner

`kaggle_runner.ipynb` was updated to:

* download **Blender 4.2.23 LTS**, with automatic fallback to the newest
  available official `4.2.x` Linux build;
* clone the repository, or `git pull --ff-only` when it already exists;
* support `MODE = "contact_sheet"` and `MODE = "render"`;
* use `--gpu AUTO --samples 10` for both modes;
* preview the contact sheet or embedded MP4 in the final cell.

The local verification still uses Blender 4.0.2 CPU and 2 samples for speed.

---

## 9. Git and publish state

```text
v1 baseline tag:  v1.0  (annotated, preserved)
v2 engine commit: b078b05b1a8823c247b7780007a3d4c72c347cd9
branch:           master
remote:           origin  https://github.com/Nhktech/bru3d-blender-engine.git
```

The v2 commit contains 39 changed files: engine modules, two new builder
modules, the universal test, 20 new GLB assets plus external textures, updated
manifest/attribution, README, notebook, `.gitignore`, and the reproducible
aircraft generator.  The report commit is the final `master` commit and is
pushed with the engine commit.

---

## 10. Output artifacts

| Artifact | Path | Size |
| --- | --- | ---: |
| Universal 2×2 sheet | `/tmp/pro_universal_sheet.png` | 1,253,460 bytes |
| Home cell | `/tmp/bru3d_pro_cells_*/0_home.png` | 222,894 bytes |
| Tech cell | `/tmp/bru3d_pro_cells_*/1_tech.png` | 309,435 bytes |
| Health cell | `/tmp/bru3d_pro_cells_*/2_health.png` | 232,429 bytes |
| Outdoor cell | `/tmp/bru3d_pro_cells_*/3_outdoor.png` | 289,917 bytes |
| Core verification | `/tmp/verify_engine.png` | 220,362 bytes |
| Smoke sheet | `/tmp/smoke_sheet.png` | 287,651 bytes |
| CLI contact sheet | `/tmp/v2_cli_sheet.png` | 459,592 bytes |
| CLI MP4 | `/tmp/v2_cli_render.mp4` | 139,750 bytes |

All PNGs were opened and checked for valid dimensions and non-zero variance;
the MP4 starts with a valid `ftyp` box.

---

## 11. Licence

Engine code: **MIT** (see `LICENSE`).  
Starter assets: **CC0-1.0** (see `assets/ATTRIBUTION.md` and `assets/MANIFEST.json`).  
The original procedural airplane and helicopter are dedicated **CC0-1.0**.
