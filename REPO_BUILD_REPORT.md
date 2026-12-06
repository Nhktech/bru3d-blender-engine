# REPO_BUILD_REPORT — @bru3D Toon Animation Engine

**Generated:** 2026-12-06  
**Repository URL:** https://github.com/Nhktech/bru3d-blender-engine  
**GitHub owner:** `Nhktech`  
**Engine commit:** `af02861a65ced7d280ca10d178cf8e43976c01dd`  
**Latest report commit:** see `git log -1 --format=%H`  
**Publish status:** PUBLISHED — PUBLIC REPOSITORY LIVE

---

## 1. Executive summary

A complete, modular Blender 4.0–4.2+ / Cycles toon animation engine was built at
`~/what-if/bru3d-blender-engine` without modifying the three protected projects
(`blender-animation-engine`, `what-if-studio`, `video-sound-designer`).

The engine is packaged as a reusable Python package under `engine/`, ships with
**12 real, binary, CC0 `.glb` assets** across five categories, and is verified by
two headless Blender test suites on this machine:

| Check | Command | Result |
| --- | --- | --- |
| Core end-to-end render | `tests/verify_engine.py` | **PASS** — 360×640 PNG, 252,485 bytes |
| Every API surface | `tests/smoke_api.py` | **PASS** — 9 camera modes, all overlays, GLB actions |
| Contact-sheet CLI | `render_runner.py --mode contact_sheet` | **PASS** — 541,364-byte PNG |
| MP4 CLI | `render_runner.py --mode render` | **PASS** — 226,220-byte H.264/ISO MP4 |
| Fresh public clone | `git clone` + `tests/verify_engine.py` | **PASS** — same 252,485-byte PNG |

The repository is published publicly at
**https://github.com/Nhktech/bru3d-blender-engine**. GitHub CLI is
authenticated as `Nhktech`; the engine commit and this report are pushed to
`master`.

---

## 2. Build environment

| Item | Value |
| --- | --- |
| Host | Android / Termux (aarch64), proot Ubuntu |
| Blender | **4.0.2** (`blender -b --factory-startup`) |
| Renderer | Cycles, CPU fallback (`device=CPU engine=CYCLES`) |
| Python inside Ubuntu | 3.12 (system Python for apt Blender) |
| glTF dependency | `python3-numpy` installed in Ubuntu |
| Verification samples | 2 samples, 360×640, 1 frame |
| Output PNG | `/tmp/verify_engine.png` |
| Output contact sheet | `/tmp/smoke_sheet.png`, `/tmp/final_cli_sheet.png` |
| Output MP4 | `/tmp/final_cli_render.mp4` |

---

## 3. Repository tree

```text
.gitignore
LICENSE
README.md
REPO_BUILD_REPORT.md
assets/ATTRIBUTION.md
assets/MANIFEST.json
assets/animals/cat.glb
assets/animals/fox.glb
assets/characters/kaykit_knight.glb
assets/characters/quaternius_male_casual.glb
assets/furniture/bed_single.glb
assets/furniture/chair.glb
assets/furniture/sink.glb
assets/nature/bush_common.glb
assets/nature/rock_medium.glb
assets/nature/tree_common.glb
assets/vehicles/Textures/colormap.png
assets/vehicles/motorcycle.glb
assets/vehicles/truck_red.glb
engine/__init__.py
engine/camera_rig.py
engine/characters.py
engine/materials.py
engine/overlays_3d.py
engine/render_runner.py
engine/scene_core.py
engine/world_builders.py
kaggle_runner.ipynb
tests/smoke_api.py
tests/verify_engine.py
tools/inspect_assets.py
```

---

## 4. Engine API surface

All public signatures below are extracted directly from the committed source.

### `engine.scene_core`

```python
srgb_to_linear(value: float) -> float
hex_to_rgb(hex_color: str, linear: bool = True)
rgba(hex_color: str, alpha: float = 1.0, linear: bool = True)
clear_scene(remove_worlds: bool = False) -> None
configure_gpu(prefer: str = "AUTO") -> str
configure_cycles(samples: int = 8, denoise: bool = False, device: str = "AUTO") -> str
setup_world(scene=None, sky_color: str = "#bcd9f2") -> bpy.types.World
setup_sun(scene=None, energy: float = 4.0, color: str = "#fff3dd",
          rotation=(52.0, 0.0, 35.0)) -> bpy.types.Object
set_mood(frame: int, mood: str = "day", keyframe: bool = True) -> dict
set_world_strength(strength: float, frame: int | None = None) -> None
setup_scene(aspect: str = "9:16", fps: int = 24, samples: int = 8,
            gpu: str = "AUTO", resolution=None, transparent: bool = False,
            frame_start: int = 1, frame_end: int = 240, denoise: bool = False,
            sun_energy: float = 4.0, sky_color: str = "#bcd9f2") -> bpy.types.Scene
apply_mood_timeline(timeline, fps: int = 24) -> list
```

### `engine.materials`

```python
make_toon_mat(name: str, color: str, ambient: float = 0.40,
              highlight: bool = False, alpha: float = 1.0,
              pattern: str | None = None) -> bpy.types.Material
flash_highlight(mat: bpy.types.Material, f0: int = 1, f1: int = 10,
                color: str = LIME, strength: float = 6.0,
                peak: float = 1.0) -> dict
set_alpha(mat: bpy.types.Material, alpha: float, frame: int | None = None)
make_outline_mat() -> bpy.types.Material
make_rim_outline_mat(threshold: float = 0.12, color: str = INK) -> bpy.types.Material
add_outline(obj: bpy.types.Object, thickness: float = 0.022, bevel: bool = False)
apply_outline_to_meshes(objects, thickness: float = 0.018, bevel: bool = False)
```

### `engine.camera_rig`

```python
ease(u: float, kind: str = "smoothstep") -> float
class CameraRig:
    def look_at(self, position, target, frame: int | None = None)
    def set_lens(self, lens: float, frame: int | None = None)
    def evaluate_waypoints(self, waypoints, fps: int = 24)
build_camera(scene=None, aspect: str = "9:16") -> CameraRig
apply_cam_waypoints(scene=None, waypoints=None, fps: int = 24,
                    aspect: str = "9:16") -> CameraRig
```

Nine camera modes: `LOCKED_HOLD`, `FOLLOW_PATH`, `WHIP_SWOOP`,
`ORBIT_INSPECT`, `DOLLY_REVEAL`, `PLAN_TOP_DOWN`, `VERT_TILT_PAN`,
`SIDE_PROFILE_COMPARE`, `MACRO_TO_MICRO_DIVE`.

### `engine.world_builders`

```python
make_box(name: str, size=(1.0, 1.0, 1.0), loc=(0.0, 0.0, 0.0),
         rot=(0.0, 0.0, 0.0), mat=None, bevel: float = 0.0,
         outline: float | None = 0.02)
make_cyl(name: str, radius: float = 0.1, depth: float = 1.0,
         loc=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0), vertices: int = 24,
         mat=None, outline: float | None = 0.015, smooth: bool = False)
make_sphere(name: str, radius: float = 0.5, loc=(0.0, 0.0, 0.0),
            scale=(1.0, 1.0, 1.0), segments: int = 24, rings: int = 12,
            mat=None, outline: float | None = 0.015, smooth: bool = True)
make_cone(name: str, radius1: float = 0.3, radius2: float = 0.0,
          depth: float = 1.0, loc=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0),
          vertices: int = 24, mat=None, outline: float | None = 0.015,
          smooth: bool = False)
build_cutaway_room(width: float = 4.0, depth: float = 3.5,
                   height: float = 2.6, wall_thickness: float = 0.16,
                   floor_pattern: str = "tiles",
                   wall_color: str = PALETTE["warm_cream"])
build_pipe_or_cable(name: str, points, radius: float = 0.025,
                    mat=None, outline: float = 0.008)
animate_curve_reveal(curve_obj, f_start: int, f_end: int)
build_environment_ground(size: float = 40.0, road: bool = True,
                         grass_tufts: bool = True)
build_stylized_tree(loc=(0.0, 0.0, 0.0), scale: float = 1.0)
build_rain_system(bounds, count: int = 40, f_start: int = 1,
                  f_end: int = 120, speed: float = 7.0)
pop_in(obj, f0: int, duration: int = 8, from_scale: float = 0.001)
pop_out(obj, f0: int, duration: int = 8, to_scale: float = 0.001)
set_visible(obj, visible: bool, frame: int | None = None)
explode_part(obj, f0: int, parts: int = 8, distance: float = 1.2,
             duration: int = 18)
```

### `engine.characters`

```python
load_manifest() -> dict
resolve_asset(asset_key_or_path) -> pathlib.Path
class StylizedCharacter:
    def walk_to(self, p0, p1, f0: int, f1: int)
    def climb(self, x: float, y: float, z0: float, z1: float,
              f0: int, f1: int)
    def sit_on(self, pos, f0: int)
    def point_at(self, target, f0: int, f1: int)
    def react(self, kind: str, f0: int, f1: int)
spawn_glb(asset_key_or_path, loc=(0.0, 0.0, 0.0), scale: float = 1.0,
          rotation=(0.0, 0.0, 0.0), toon: bool = True,
          outline: float = 0.015)
play_glb_action(obj, action_name: str, f0: int, f1: int, loop: bool = True)
list_glb_actions(path_or_key) -> list
```

### `engine.overlays_3d`

```python
billboard(obj, camera, name: str = "BRU3D_Billboard")
make_callout(name: str, text: str, loc, cam, f0: int, f1: int,
             color: str = PALETTE["warm_cream"], bg_pill: bool = True,
             text_size: float = 0.14, max_width: float = 2.2,
             padding=(0.10, 0.06), float_amount: float = 0.025)
make_arrow(name: str = "Arrow", length: float = 0.5,
           radius: float = 0.035, color: str = PALETTE["amber_gold"],
           direction=(0.0, 0.0, -1.0), loc=(0.0, 0.0, 0.0))
make_checkmark(name: str = "Checkmark", size: float = 0.4,
               thickness: float = 0.06, color: str = PALETTE["lime_green"],
               loc=(0.0, 0.0, 0.0))
make_red_x(name: str = "RedX", size: float = 0.4, thickness: float = 0.07,
           color: str = PALETTE["coral_red"], loc=(0.0, 0.0, 0.0))
make_rewind_badge(name: str = "Rewind", size: float = 0.3,
                  color: str = PALETTE["warm_cream"], loc=(0.0, 0.0, 0.0),
                  bg_pill: bool = True)
make_sensor_cone(name: str = "SensorCone", length: float = 2.0,
                 radius: float = 0.6, color: str = PALETTE["cyan"],
                 alpha: float = 0.18, loc=(0.0, 0.0, 0.0),
                 direction=(0.0, 1.0, 0.0))
make_pulse_ring(name: str = "PulseRing", radius: float = 0.3,
                color: str = PALETTE["cyan"], f0: int = 1, f1: int = 30,
                loc=(0.0, 0.0, 0.0))
```

### `engine.render_runner`

```python
render_still(path, frame: int | None = None)
render_animation(path, frame_start: int | None = None,
                 frame_end: int | None = None)
render_contact_sheet(frames, out_path, cols: int = 4,
                     cell_resolution=(360, 640), samples: int = 2,
                     gap: int = 8)
build_demo_scene(aspect: str = "9:16", fps: int = 24, samples: int = 8,
                 gpu: str = "AUTO", frame_end: int = 96)
main(argv=None)
```

---

## 5. Verified CC0 asset library

Every file is a real binary glTF (magic `glTF`), was imported in Blender 4.0.2,
measured with `tools/inspect_assets.py`, and recorded in
`assets/MANIFEST.json`.

| Key | Category | File | Height (m) | Triangles | Actions | Licence |
| --- | --- | --- | ---: | ---: | ---: | --- |
| `cat` | animals | `animals/cat.glb` | 0.5618 | 9640 | 12 | CC0-1.0 |
| `fox` | animals | `animals/fox.glb` | 0.6405 | 9800 | 12 | CC0-1.0 |
| `kaykit_knight` | characters | `characters/kaykit_knight.glb` | 2.4614 | 6952 | 76 | CC0-1.0 |
| `quaternius_male_casual` | characters | `characters/quaternius_male_casual.glb` | 1.8000 | 1854 | 11 | CC0-1.0 |
| `bed_single` | furniture | `furniture/bed_single.glb` | 0.6773 | 536 | 0 | CC0-1.0 |
| `chair` | furniture | `furniture/chair.glb` | 0.8839 | 216 | 0 | CC0-1.0 |
| `sink` | furniture | `furniture/sink.glb` | 0.7234 | 350 | 0 | CC0-1.0 |
| `bush_common` | nature | `nature/bush_common.glb` | 1.5818 | 900 | 0 | CC0-1.0 |
| `rock_medium` | nature | `nature/rock_medium.glb` | 2.2598 | 342 | 0 | CC0-1.0 |
| `tree_common` | nature | `nature/tree_common.glb` | 7.2648 | 6265 | 0 | CC0-1.0 |
| `motorcycle` | vehicles | `vehicles/motorcycle.glb` | 1.2660 | 960 | 0 | CC0-1.0 |
| `truck_red` | vehicles | `vehicles/truck_red.glb` | 1.3000 | 946 | 0 | CC0-1.0 |

**Total:** 12 verified assets, 38,761 triangles, 111 embedded actions.

### Full `assets/MANIFEST.json`

```json
{
  "schema": "bru3d-asset-manifest/1",
  "generated_utc": "2026-12-06T08:28:24+00:00",
  "blender_version": "4.0.2",
  "unit": "metre",
  "note": "Every entry was imported in Blender 4.0.2 and measured; corrupt/non-glTF files are removed automatically.",
  "count": 12,
  "removed": [],
  "failed": [],
  "assets": [
    {
      "key": "cat",
      "category": "animals",
      "file": "animals/cat.glb",
      "source": "https://github.com/Vuena/free-low-poly-animals-cc0",
      "license": "CC0-1.0",
      "credit": "Vuena free low-poly animals",
      "bytes": 942024,
      "height_m": 0.5618,
      "width_m": 0.3992,
      "depth_m": 0.564,
      "bbox_min": [
        -0.1987,
        -0.2392,
        -0.004
      ],
      "bbox_max": [
        0.2004,
        0.3248,
        0.5578
      ],
      "triangles": 9640,
      "meshes": 2,
      "materials": 1,
      "textures": [
        "animal_cat_albedo",
        "animal_cat_orm"
      ],
      "bone_shapes": 1,
      "armatures": 1,
      "bones": 19,
      "actions": [
        "attack_cat",
        "call_cat",
        "death_cat",
        "eat_cat",
        "hit_cat",
        "idle_alt_cat",
        "idle_cat",
        "jump_cat",
        "run_cat",
        "sit_cat",
        "sleep_cat",
        "walk_cat"
      ]
    },
    {
      "key": "fox",
      "category": "animals",
      "file": "animals/fox.glb",
      "source": "https://github.com/Vuena/free-low-poly-animals-cc0",
      "license": "CC0-1.0",
      "credit": "Vuena free low-poly animals",
      "bytes": 922552,
      "height_m": 0.6405,
      "width_m": 0.4328,
      "depth_m": 0.9287,
      "bbox_min": [
        -0.2155,
        -0.3846,
        -0.004
      ],
      "bbox_max": [
        0.2173,
        0.5441,
        0.6365
      ],
      "triangles": 9800,
      "meshes": 2,
      "materials": 1,
      "textures": [
        "animal_fox_albedo",
        "animal_fox_orm"
      ],
      "bone_shapes": 1,
      "armatures": 1,
      "bones": 19,
      "actions": [
        "attack_fox",
        "call_fox",
        "death_fox",
        "eat_fox",
        "hit_fox",
        "idle_alt_fox",
        "idle_fox",
        "jump_fox",
        "run_fox",
        "sit_fox",
        "sleep_fox",
        "walk_fox"
      ]
    },
    {
      "key": "kaykit_knight",
      "category": "characters",
      "file": "characters/kaykit_knight.glb",
      "source": "https://github.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0",
      "license": "CC0-1.0",
      "credit": "KayKit Character Pack Adventures",
      "bytes": 3659532,
      "height_m": 2.4614,
      "width_m": 2.0024,
      "depth_m": 2.7979,
      "bbox_min": [
        -0.9127,
        -2.1401,
        -0.0006
      ],
      "bbox_max": [
        1.0897,
        0.6578,
        2.4608
      ],
      "triangles": 6952,
      "meshes": 15,
      "materials": 1,
      "textures": [
        "knight_texture"
      ],
      "bone_shapes": 1,
      "armatures": 1,
      "bones": 41,
      "actions": [
        "1H_Melee_Attack_Chop_Rig",
        "1H_Melee_Attack_Slice_Diagonal_Rig",
        "1H_Melee_Attack_Slice_Horizontal_Rig",
        "1H_Melee_Attack_Stab_Rig",
        "1H_Ranged_Aiming_Rig",
        "1H_Ranged_Reload_Rig",
        "1H_Ranged_Shoot_Rig",
        "1H_Ranged_Shooting_Rig",
        "2H_Melee_Attack_Chop_Rig",
        "2H_Melee_Attack_Slice_Rig",
        "2H_Melee_Attack_Spin_Rig",
        "2H_Melee_Attack_Spinning_Rig",
        "2H_Melee_Attack_Stab_Rig",
        "2H_Melee_Idle_Rig",
        "2H_Ranged_Aiming_Rig",
        "2H_Ranged_Reload_Rig",
        "2H_Ranged_Shoot_Rig",
        "2H_Ranged_Shooting_Rig",
        "Block_Attack_Rig",
        "Block_Hit_Rig",
        "Block_Rig",
        "Blocking_Rig",
        "Cheer_Rig",
        "Death_A_Pose_Rig",
        "Death_A_Rig",
        "Death_B_Pose_Rig",
        "Death_B_Rig",
        "Dodge_Backward_Rig",
        "Dodge_Forward_Rig",
        "Dodge_Left_Rig",
        "Dodge_Right_Rig",
        "Dualwield_Melee_Attack_Chop_Rig",
        "Dualwield_Melee_Attack_Slice_Rig",
        "Dualwield_Melee_Attack_Stab_Rig",
        "Hit_A_Rig",
        "Hit_B_Rig",
        "Idle_Rig",
        "Interact_Rig",
        "Jump_Full_Long_Rig",
        "Jump_Full_Short_Rig",
        "Jump_Idle_Rig",
        "Jump_Land_Rig",
        "Jump_Start_Rig",
        "Lie_Down_Rig",
        "Lie_Idle_Rig",
        "Lie_Pose_Rig",
        "Lie_StandUp_Rig",
        "PickUp_Rig",
        "Running_A_Rig",
        "Running_B_Rig",
        "Running_Strafe_Left_Rig",
        "Running_Strafe_Right_Rig",
        "Sit_Chair_Down_Rig",
        "Sit_Chair_Idle_Rig",
        "Sit_Chair_Pose_Rig",
        "Sit_Chair_StandUp_Rig",
        "Sit_Floor_Down_Rig",
        "Sit_Floor_Idle_Rig",
        "Sit_Floor_Pose_Rig",
        "Sit_Floor_StandUp_Rig",
        "Spellcast_Long_Rig",
        "Spellcast_Raise_Rig",
        "Spellcast_Shoot_Rig",
        "Spellcasting_Rig",
        "T-Pose_Rig",
        "Throw_Rig",
        "Unarmed_Idle_Rig",
        "Unarmed_Melee_Attack_Kick_Rig",
        "Unarmed_Melee_Attack_Punch_A_Rig",
        "Unarmed_Melee_Attack_Punch_B_Rig",
        "Unarmed_Pose_Rig",
        "Use_Item_Rig",
        "Walking_A_Rig",
        "Walking_B_Rig",
        "Walking_Backwards_Rig",
        "Walking_C_Rig"
      ]
    },
    {
      "key": "quaternius_male_casual",
      "category": "characters",
      "file": "characters/quaternius_male_casual.glb",
      "source": "https://github.com/bstrauss23/quaternius-models",
      "license": "CC0-1.0",
      "credit": "Quaternius (animated men pack)",
      "bytes": 1472524,
      "height_m": 1.8,
      "width_m": 0.6012,
      "depth_m": 0.3096,
      "bbox_min": [
        -0.3175,
        -0.1848,
        -0.0015
      ],
      "bbox_max": [
        0.2837,
        0.1249,
        1.7985
      ],
      "triangles": 1854,
      "meshes": 1,
      "materials": 6,
      "textures": [],
      "bone_shapes": 1,
      "armatures": 1,
      "bones": 42,
      "actions": [
        "Man_Clapping_HumanArmature",
        "Man_Death_HumanArmature",
        "Man_Idle_HumanArmature",
        "Man_Jump_HumanArmature",
        "Man_Punch_HumanArmature",
        "Man_Run_HumanArmature",
        "Man_RunningJump_HumanArmature",
        "Man_Sitting_HumanArmature",
        "Man_Standing_HumanArmature",
        "Man_SwordSlash_HumanArmature",
        "Man_Walk_HumanArmature"
      ]
    },
    {
      "key": "bed_single",
      "category": "furniture",
      "file": "furniture/bed_single.glb",
      "source": "https://github.com/bstrauss23/quaternius-models",
      "license": "CC0-1.0",
      "credit": "Quaternius home interior",
      "bytes": 20600,
      "height_m": 0.6773,
      "width_m": 0.9896,
      "depth_m": 1.97,
      "bbox_min": [
        -0.4833,
        -0.985,
        0.0
      ],
      "bbox_max": [
        0.5063,
        0.985,
        0.6773
      ],
      "triangles": 536,
      "meshes": 1,
      "materials": 5,
      "textures": [],
      "bone_shapes": 0,
      "armatures": 0,
      "bones": 0,
      "actions": []
    },
    {
      "key": "chair",
      "category": "furniture",
      "file": "furniture/chair.glb",
      "source": "https://github.com/bstrauss23/quaternius-models",
      "license": "CC0-1.0",
      "credit": "Quaternius home interior",
      "bytes": 12160,
      "height_m": 0.8839,
      "width_m": 0.3809,
      "depth_m": 0.4127,
      "bbox_min": [
        -0.1904,
        -0.1904,
        -0.0017
      ],
      "bbox_max": [
        0.1904,
        0.2223,
        0.8822
      ],
      "triangles": 216,
      "meshes": 1,
      "materials": 1,
      "textures": [],
      "bone_shapes": 0,
      "armatures": 0,
      "bones": 0,
      "actions": []
    },
    {
      "key": "sink",
      "category": "furniture",
      "file": "furniture/sink.glb",
      "source": "https://github.com/bstrauss23/quaternius-models",
      "license": "CC0-1.0",
      "credit": "Quaternius home interior",
      "bytes": 11912,
      "height_m": 0.7234,
      "width_m": 0.6947,
      "depth_m": 0.4076,
      "bbox_min": [
        -0.3474,
        -0.2558,
        0.0753
      ],
      "bbox_max": [
        0.3474,
        0.1518,
        0.7987
      ],
      "triangles": 350,
      "meshes": 1,
      "materials": 2,
      "textures": [],
      "bone_shapes": 0,
      "armatures": 0,
      "bones": 0,
      "actions": []
    },
    {
      "key": "bush_common",
      "category": "nature",
      "file": "nature/bush_common.glb",
      "source": "https://github.com/bstrauss23/quaternius-models",
      "license": "CC0-1.0",
      "credit": "Quaternius stylized nature",
      "bytes": 113692,
      "height_m": 1.5818,
      "width_m": 1.9148,
      "depth_m": 1.9651,
      "bbox_min": [
        -0.9235,
        -0.9908,
        -0.2347
      ],
      "bbox_max": [
        0.9914,
        0.9744,
        1.3471
      ],
      "triangles": 900,
      "meshes": 1,
      "materials": 1,
      "textures": [
        "Leaves_TwistedTree_C"
      ],
      "bone_shapes": 0,
      "armatures": 0,
      "bones": 0,
      "actions": []
    },
    {
      "key": "rock_medium",
      "category": "nature",
      "file": "nature/rock_medium.glb",
      "source": "https://github.com/bstrauss23/quaternius-models",
      "license": "CC0-1.0",
      "credit": "Quaternius stylized nature",
      "bytes": 159252,
      "height_m": 2.2598,
      "width_m": 3.2251,
      "depth_m": 2.9891,
      "bbox_min": [
        -1.7273,
        -1.8393,
        -0.2711
      ],
      "bbox_max": [
        1.4979,
        1.1499,
        1.9887
      ],
      "triangles": 342,
      "meshes": 1,
      "materials": 1,
      "textures": [
        "Rocks_Diffuse"
      ],
      "bone_shapes": 0,
      "armatures": 0,
      "bones": 0,
      "actions": []
    },
    {
      "key": "tree_common",
      "category": "nature",
      "file": "nature/tree_common.glb",
      "source": "https://github.com/bstrauss23/quaternius-models",
      "license": "CC0-1.0",
      "credit": "Quaternius stylized nature",
      "bytes": 719176,
      "height_m": 7.2648,
      "width_m": 4.3114,
      "depth_m": 4.5777,
      "bbox_min": [
        -2.1945,
        -2.3532,
        -0.2428
      ],
      "bbox_max": [
        2.117,
        2.2245,
        7.022
      ],
      "triangles": 6265,
      "meshes": 1,
      "materials": 2,
      "textures": [
        "Bark_NormalTree",
        "Bark_NormalTree_Normal",
        "Leaves_NormalTree_C"
      ],
      "bone_shapes": 0,
      "armatures": 0,
      "bones": 0,
      "actions": []
    },
    {
      "key": "motorcycle",
      "category": "vehicles",
      "file": "vehicles/motorcycle.glb",
      "source": "https://github.com/KenneyNL/Starter-Kit-Racing",
      "license": "CC0-1.0",
      "credit": "Kenney Starter Kit Racing (3D models CC0)",
      "bytes": 97172,
      "height_m": 1.266,
      "width_m": 1.09,
      "depth_m": 2.4351,
      "bbox_min": [
        -0.545,
        -1.3175,
        0.0
      ],
      "bbox_max": [
        0.545,
        1.1175,
        1.266
      ],
      "triangles": 960,
      "meshes": 4,
      "materials": 1,
      "textures": [
        "/data/data/com.termux/files/home/what-if/bru3d-blender-engine/assets/vehicles/Textures/colormap.png"
      ],
      "bone_shapes": 0,
      "armatures": 0,
      "bones": 0,
      "actions": []
    },
    {
      "key": "truck_red",
      "category": "vehicles",
      "file": "vehicles/truck_red.glb",
      "source": "https://github.com/KenneyNL/Starter-Kit-Racing",
      "license": "CC0-1.0",
      "credit": "Kenney Starter Kit Racing (3D models CC0)",
      "bytes": 92436,
      "height_m": 1.3,
      "width_m": 1.5,
      "depth_m": 2.8,
      "bbox_min": [
        -0.75,
        -1.4,
        0.0
      ],
      "bbox_max": [
        0.75,
        1.4,
        1.3
      ],
      "triangles": 946,
      "meshes": 6,
      "materials": 1,
      "textures": [
        "/data/data/com.termux/files/home/what-if/bru3d-blender-engine/assets/vehicles/Textures/colormap.png"
      ],
      "bone_shapes": 0,
      "armatures": 0,
      "bones": 0,
      "actions": []
    }
  ]
}
```

---

## 6. Verification evidence

### 6.1 Required end-to-end test

Command:

```bash
proot-distro login ubuntu -- bash -lc \
  'cd /data/data/com.termux/files/home/what-if/bru3d-blender-engine && \
   blender -b --factory-startup --python tests/verify_engine.py'
```

Result: **exit 0**

```text
Saved: '/tmp/verify_engine.png'
[verify] clearing factory scene
[verify] scene_core.setup_scene (CPU, 2 samples, 360x640)
[verify] device=CPU engine=CYCLES samples=2
[verify] world_builders.build_cutaway_room (tiles + trim)
[verify] materials procedural pattern + keyframeable highlight
[verify] world_builders growing cable (bevel_factor_end)
[verify] characters.StylizedCharacter armature + walk + wave
[verify] characters.spawn_glb (verified asset from assets/)
[verify] imported GLB root=fox height=0.5765
[verify] camera_rig WHIP_SWOOP + DOLLY_REVEAL (continuous)
[verify] baked 49 camera frames; modes=['DOLLY_REVEAL', 'WHIP_SWOOP']
[verify] rendering frame 30 -> /tmp/verify_engine.png
[verify] output size=252485 bytes valid_png=True
[verify] objects=36 meshes=28 curves=2 armatures=2 materials=32 actions=25
[verify] PASS: all core modules executed and one frame rendered
```

The output is a **252,485-byte valid PNG**, far above the required
10 KB threshold.

### 6.2 Full API smoke test

Command:

```bash
proot-distro login ubuntu -- bash -lc \
  'cd /data/data/com.termux/files/home/what-if/bru3d-blender-engine && \
   blender -b --factory-startup --python tests/smoke_api.py'
```

Result: **exit 0**

```text
[smoke] GLB actions discovered: 11
[smoke] GLB height=1.8 idle=Man_Idle_HumanArmature
[smoke] textured truck height=1.3
[smoke] camera modes baked: ['DOLLY_REVEAL', 'FOLLOW_PATH', 'LOCKED_HOLD',
  'MACRO_TO_MICRO_DIVE', 'ORBIT_INSPECT', 'PLAN_TOP_DOWN',
  'SIDE_PROFILE_COMPARE', 'VERT_TILT_PAN', 'WHIP_SWOOP']
[smoke] contact sheet /tmp/smoke_sheet.png (306734 bytes)
[smoke] objects=112 actions=34 materials=71
[smoke] PASS: every API surface executed
```

### 6.3 Render runner CLI

Contact sheet:

```bash
blender -b --factory-startup --python engine/render_runner.py -- \
  --mode contact_sheet --frames 1,30 --samples 1 --gpu CPU \
  --output /tmp/final_cli_sheet.png
```

* Exit **0**
* Output: `/tmp/final_cli_sheet.png`, **541,364 bytes**

MP4:

```bash
blender -b --factory-startup --python engine/render_runner.py -- \
  --mode render --start 1 --end 4 --samples 1 --gpu CPU \
  --output /tmp/final_cli_render.mp4
```

* Exit **0**
* Output: `/tmp/final_cli_render.mp4`, **226,220 bytes**
* Container magic: `00 00 00 20 66 74 79 70 69 73 6f 6d`
  (`ftypisom`, valid ISO Base Media / MP4)

### 6.4 Fresh public clone verification

The published repository was cloned into a clean directory and the required
test was rerun from that clone, proving that the pushed tree is self-contained
and includes every asset:

```bash
git clone --depth 1 https://github.com/Nhktech/bru3d-blender-engine.git \
  /data/data/com.termux/files/usr/tmp/opencode/bru3d_clone_test
cd /data/data/com.termux/files/usr/tmp/opencode/bru3d_clone_test
blender -b --factory-startup --python tests/verify_engine.py
```

Result: **exit 0**, `Saved: '/tmp/verify_engine.png'`,
`[verify] output size=252485 bytes valid_png=True`,
`[verify] PASS: all core modules executed and one frame rendered`.

---

## 7. Kaggle runner

`kaggle_runner.ipynb` is a valid nbformat-4 notebook. It:

1. Installs Blender 4.2.1 and the required X/GL runtime libraries.
2. Clones the public repository.
3. Exposes a single `MODE` switch:

```python
MODE = "contact_sheet"   # preview grid
MODE = "render"          # full H.264 MP4
```

4. Calls `engine/render_runner.py` with `--gpu AUTO`, so Kaggle Dual-T4 uses
   CUDA and any CPU-only environment falls back safely.
5. Displays the resulting PNG or MP4 inline.

The clone URL in the notebook is kept in `REPO_URL` and is set to the public
repository URL in the published revision.

---

## 8. Production fixes and design notes

* **Multi-material GLB outlines.** The first implementation duplicated a
  multi-material mesh into a separate ink shell. On clothing meshes this
  produced black interior patches. The final implementation keeps one mesh and
  appends one ink material per original slot, then uses
  `Solidify.material_offset = N`. Every shell face maps to an ink slot, so
  outlines are clean on single-material primitives and multi-material GLB
  imports alike.
* **glTF bone-shape icospheres.** The Blender glTF importer creates hidden
  `Icosphere` custom bone shapes. They were excluded from manifest measurements
  and from `spawn_glb` rendering; otherwise they produced fake 2 m bounding
  boxes and visible spheres.
* **Native asset scale.** `spawn_glb` preserves the imported root scale and
  multiplies it by the requested scale. Verified heights after spawn:
  Quaternius 1.8 m, KayKit 2.4614 m, fox 0.6405 m, truck 1.3 m.
* **Camera-only sky.** `setup_world` switches between a sky colour and black
  using `Light Path → Is Camera Ray`; the sun uses `angle=0.0` for crisp toon
  terminators and zero environment noise.
* **Applied scale before outlines.** All primitive builders call
  `transform_apply(scale=True)` before adding Solidify outlines, so outline
  thickness is physically correct in metres.
* **Clean demo scene.** `render_runner.build_demo_scene` now calls
  `clear_scene()` before building, removing Blender’s default cube/camera/light.
* **CLI argument parsing.** `render_runner.main` slices `sys.argv` after `--`,
  so Blender’s own `-b --factory-startup --python` flags are not passed to
  `argparse`.

---

## 9. Git and GitHub publish

Local repository:

```bash
cd ~/what-if/bru3d-blender-engine
git init
git add .
git commit -m "Build @bru3D toon animation engine with verified CC0 assets"
```

* Engine commit: `af02861a65ced7d280ca10d178cf8e43976c01dd`
* Latest report commit: see `git log -1 --format=%H`
* Remote: https://github.com/Nhktech/bru3d-blender-engine
* Public visibility: **yes**, created with `gh repo create ... --public`
* `gh auth status`: **logged in as Nhktech**; repository created public and pushed.

Executed publish command:

```bash
gh repo create bru3d-blender-engine --public --source=. --remote=origin --push
```

Remote: `origin` → `https://github.com/Nhktech/bru3d-blender-engine.git`.

---

## 10. Licence and attribution

* Engine source: **MIT** (`LICENSE`).
* Starter assets: **CC0-1.0** (`assets/ATTRIBUTION.md`), including Quaternius,
  KayKit, Vuena, and Kenney packs.
* The Kenney vehicles reference the CC0 palette texture
  `assets/vehicles/Textures/colormap.png`.

---

*Report generated from the committed tree and the exact headless Blender logs
on 2026-12-06.*
