"""Universal Pro v2 verification — four niche renders in a 2x2 contact sheet.

Run inside Ubuntu Blender 4.0.2::

    proot-distro login ubuntu -- blender -b --factory-startup \
        --python tests/verify_universal_pro.py

Renders four independent 9:16 scenes at 360x640 and 2 samples:

1. Architecture / home
2. Tech / mechanics
3. Health / psychology
4. Outdoor / transport

The final sheet is written to ``/tmp/pro_universal_sheet.png``.  Exit code 0
means every cell rendered, the sheet dimensions are correct, and the output is
not blank.  This is a visual-integration test, not a beauty render.
"""

from __future__ import annotations

import math
import os
import sys
import tempfile
from pathlib import Path

import bpy
from mathutils import Vector

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from engine.bio_builders import (  # noqa: E402
    animate_heartbeat,
    build_brain,
    build_cell_cutaway,
    build_gauge_meter,
    build_heart_cutaway,
    pulse_neural_path,
    set_gauge_value,
)
from engine.camera_rig import CameraRig  # noqa: E402
from engine.characters import StylizedCharacter, spawn_glb  # noqa: E402
from engine.materials import PALETTE, make_toon_mat  # noqa: E402
from engine.overlays_3d import (  # noqa: E402
    make_arrow,
    make_checkmark,
    make_red_x,
    make_rewind_badge,
)
from engine.render_runner import render_still  # noqa: E402
from engine.scene_core import clear_scene, set_mood, setup_scene  # noqa: E402
from engine.tech_builders import (  # noqa: E402
    build_cctv_camera,
    build_device_chassis,
    build_gear,
    build_pcb_board,
    build_screen_display,
    set_led_state,
    spin_gear,
)
from engine.world_builders import (  # noqa: E402
    build_cloud,
    build_cutaway_room,
    build_door,
    build_fence_wall,
    build_pipe_or_cable,
    build_road_segment,
    build_stairs,
    build_window,
    make_box,
    make_cyl,
    make_sphere,
    open_door,
)

CELL = (360, 640)
SAMPLES = 2
SHEET_PATH = Path(os.environ.get("BRU3D_PRO_SHEET",
                                 "/tmp/pro_universal_sheet.png"))
CELL_DIR = Path(os.environ.get(
    "BRU3D_PRO_CELLS", tempfile.mkdtemp(prefix="bru3d_pro_cells_")))
CELL_DIR.mkdir(parents=True, exist_ok=True)


def _ground_asset(root):
    """Drop an imported GLB so its lowest world-space vertex sits on z=0."""
    bpy.context.view_layer.update()
    meshes = []
    if getattr(root, "type", None) == "MESH":
        meshes.append(root)
    meshes.extend(obj for obj in root.children_recursive if obj.type == "MESH")
    if not meshes:
        return root
    min_z = min((obj.matrix_world @ Vector(corner)).z
                for obj in meshes for corner in obj.bound_box)
    root.location.z -= min_z
    bpy.context.view_layer.update()
    return root


def _asset(key, loc, scale=1.0, rot_z=0.0, outline=0.012, ground=True):
    root = spawn_glb(key, loc=loc, scale=scale, toon=True, outline=outline)
    root.rotation_mode = "XYZ"
    root.rotation_euler.z += math.radians(rot_z)
    return _ground_asset(root) if ground else root


def _room(width=5.2, depth=4.4, height=2.8, wall_color=PALETTE["warm_cream"]):
    return build_cutaway_room(
        width=width, depth=depth, height=height,
        floor_pattern=None, wall_color=wall_color)


def _open_room(room):
    """Drop the front/right half-walls for a clean three-quarter interior."""
    for obj in room["cutaway_walls"]:
        obj.hide_render = True
    for obj in room["baseboards"][2:]:
        obj.hide_render = True


def _soft_fill(name, loc, energy=160.0, size=2.6,
               color=(0.55, 0.70, 1.0), rotation=(math.radians(38), 0, 0)):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = float(energy)
    data.shape = "DISK"
    data.size = float(size)
    data.color = color
    data.use_shadow = False
    obj = bpy.data.objects.new(name, data)
    obj.location = loc
    obj.rotation_euler = rotation
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _assert_shoes(hero):
    """Frame 24 must keep both shoes bone-parented and on the ground."""
    bpy.context.scene.frame_set(24)
    bpy.context.view_layer.update()
    for side in ("leg_L", "leg_R"):
        shoe = bpy.data.objects.get(f"{hero.name}_Foot_{side}")
        if shoe is None:
            raise RuntimeError(f"missing shoe {hero.name}_Foot_{side}")
        if shoe.parent_bone != side:
            raise RuntimeError(
                f"shoe {shoe.name} is parented to {shoe.parent_bone!r}, "
                f"expected {side!r}")
        min_z = min((shoe.matrix_world @ Vector(corner)).z
                    for corner in shoe.bound_box)
        if not (-0.02 <= min_z <= 0.02):
            raise RuntimeError(
                f"shoe {shoe.name} bottom is at z={min_z:.4f}, expected 0")
    print("[pro] shoes: both bone-parented and grounded at frame 24")


def _frame(scene, position, target=(0.0, 0.0, 1.05), lens=34.0):
    rig = CameraRig(scene=scene, aspect="9:16", lens=lens)
    rig.look_at(position, target)
    return rig


def _prepare():
    clear_scene(remove_worlds=True)
    scene = setup_scene(
        aspect="9:16", fps=24, samples=SAMPLES, gpu="CPU",
        resolution=CELL, frame_start=1, frame_end=48,
        denoise=False, fill_energy=0.55)
    return scene


# ---------------------------------------------------------------------------
# 1. Architecture / home
# ---------------------------------------------------------------------------

def render_home(index: int):
    scene = _prepare()
    set_mood(1, "day")
    room = _room(width=5.4, depth=4.4, height=2.8,
                 wall_color="#f0e4d3")
    _open_room(room)
    wall_y = room["depth"] / 2.0 - room["wall_thickness"] / 2.0

    door = build_door("HomeDoor", (-1.55, wall_y, 0.0),
                      width=0.88, height=2.02, angle_deg=0.0)
    open_door(door, 48.0, 1, 48)
    build_window("HomeWindow", (1.15, wall_y, 0.92),
                 width=1.45, height=1.15)
    # Simple wall art above the sofa.
    art = make_box("HomeArt", (0.62, 0.045, 0.46),
                   (-2.0, wall_y - 0.09, 1.85),
                   mat=make_toon_mat("HomeArt_Mat", "#8fc7c4",
                                     ambient=0.45, pattern=None),
                   outline=0.012, bevel=0.012)
    art.rotation_euler.y = math.radians(4)
    make_box("HomeRug", (2.55, 1.65, 0.022),
             (-0.10, -0.55, 0.015),
             mat=make_toon_mat("HomeRug_Mat", "#d9c6ae",
                               ambient=0.48, pattern=None),
             outline=0.0, bevel=0.015)

    _asset("kenney_sofa", (-1.65, 0.65, 0.0), scale=1.2, rot_z=-8.0)
    _asset("kenney_table", (-0.25, -0.55, 0.0), scale=1.15, rot_z=0.0)
    _asset("kenney_desk", (1.55, 1.25, 0.0), scale=1.25, rot_z=0.0)
    _asset("kenney_lamp", (0.45, 0.55, 0.0), scale=1.05, rot_z=0.0)
    _asset("kenney_tv", (1.55, 1.25, 0.4805), scale=1.0, rot_z=0.0,
           ground=False)
    _asset("kenney_laptop", (-0.25, -0.55, 0.38), scale=1.0, rot_z=18.0,
           ground=False)

    hero = StylizedCharacter(
        name="HomeHost", loc=(0.35, -1.25, 0.0), height=1.68,
        hard_hat=False, visor=False,
        colors={"shirt": PALETTE["pastel_blue"],
                "pants": PALETTE["light_slate"]})
    hero.react("wave", 1, 48)
    hero._pose("head", 24, rotation=(0.0, 0.0, -0.06))
    _assert_shoes(hero)

    _frame(scene, (2.25, -4.05, 2.15), (0.05, 0.25, 1.18), lens=34)
    make_checkmark("HomeCheck", 0.17, 0.026,
                   loc=(1.15, -0.70, 1.98), cam=scene.camera)
    return _render_cell(scene, index, "home")


# ---------------------------------------------------------------------------
# 2. Tech / mechanics
# ---------------------------------------------------------------------------

def render_tech(index: int):
    scene = _prepare()
    set_mood(1, "night")
    room = _room(width=4.8, depth=4.0, height=2.8,
                 wall_color="#3a4352")
    _open_room(room)
    _soft_fill("TechFill", (0.0, -1.25, 2.65), energy=210.0, size=2.8,
               color=(0.55, 0.70, 1.0))
    # Dark studio floor.
    room["floor"].data.materials[0] = make_toon_mat(
        "Tech_Floor_Mat", "#2b3039", ambient=0.95, pattern=None)

    _asset("kenney_table", (-1.0, 0.55, 0.0), scale=1.10, rot_z=0.0)
    _asset("kenney_desk", (0.25, 0.62, 0.0), scale=1.45, rot_z=0.0)
    desk_top = 0.384 * 1.45
    table_top = 0.3267 * 1.10

    device = build_device_chassis(
        "TechDevice", size=(0.46, 0.28, 0.14),
        loc=(-1.0, 0.55, table_top + 0.19))
    set_led_state(device["leds"][0], True, frame=1)
    set_led_state(device["leds"][1], True, frame=8)
    set_led_state(device["leds"][2], False, frame=16)
    set_led_state(device["leds"][3], True, frame=24)

    build_screen_display("TechMonitor", 0.74, 0.45,
                         loc=(0.10, 0.74, desk_top + 0.30),
                         mode="monitor", screen_style="video_grid")
    build_screen_display("TechPhone", 0.19, 0.36,
                         loc=(0.62, 0.42, desk_top + 0.18),
                         mode="phone", screen_style="alert")
    build_pcb_board("TechPCB", size=(0.58, 0.40, 0.035),
                    loc=(-1.0, 0.30, table_top + 0.035))
    build_gear("TechGearA", teeth=16, radius=0.30, thickness=0.09,
               loc=(1.15, 0.95, 1.78), upright=True,
               color=PALETTE["amber_gold"])
    gear_b = build_gear("TechGearB", teeth=12, radius=0.20, thickness=0.08,
                        loc=(1.55, 0.93, 1.54), upright=True,
                        color="#d9a24a")
    spin_gear(gear_b, rpm=22, f0=1, f1=48)
    build_cctv_camera("TechCCTV", loc=(-1.80, 1.50, 2.05),
                      aim_at=(0.0, 0.4, 0.9))
    build_pipe_or_cable(
        "TechCable",
        [(-1.25, 1.10, 0.14), (-0.8, 1.25, 0.10),
         (-0.1, 1.25, 0.08), (0.4, 1.10, 0.16)],
        radius=0.018,
        mat=make_toon_mat("TechCable_Mat", PALETTE["coral_red"],
                          ambient=0.35, pattern=None))

    _frame(scene, (2.10, -4.20, 2.20), (0.0, 0.50, 1.20), lens=34)
    make_rewind_badge("TechRewind", 0.13,
                      loc=(-1.35, -0.35, 1.95), cam=scene.camera)
    make_red_x("TechAlert", 0.13, 0.024,
               loc=(0.95, -0.35, 2.15), cam=scene.camera)
    return _render_cell(scene, index, "tech")


# ---------------------------------------------------------------------------
# 3. Health / psychology
# ---------------------------------------------------------------------------

def render_health(index: int):
    scene = _prepare()
    set_mood(1, "day")
    room = _room(width=5.0, depth=4.0, height=2.8,
                 wall_color="#e7dff2")
    _open_room(room)
    wall_y = room["depth"] / 2.0 - room["wall_thickness"] / 2.0

    shelf = make_box("HealthShelf", (3.25, 0.62, 0.14),
                     (0.0, 0.92, 1.02),
                     mat=make_toon_mat("HealthShelf_Mat",
                                       PALETTE["warm_cream"],
                                       ambient=0.44, pattern=None),
                     outline=0.014, bevel=0.014)
    shelf_legs = []
    for x in (-1.42, 1.42):
        shelf_legs.append(make_cyl(
            f"HealthShelfLeg_{x}", radius=0.035, depth=1.02,
            loc=(x, 0.92, 0.51), vertices=16,
            mat=make_toon_mat("HealthShelfLeg_Mat", PALETTE["honey_oak"],
                              ambient=0.35, pattern=None),
            outline=0.006))

    brain = build_brain("HealthBrain", loc=(-1.10, 0.82, 1.48),
                        scale=0.50)
    for path in brain["pathways"][:2]:
        pulse_neural_path(path, 1, 48, 5.5)

    heart = build_heart_cutaway("HealthHeart", loc=(0.02, 0.82, 1.44),
                                scale=0.44)
    animate_heartbeat(heart, bpm=78, f0=1, f1=48)

    build_cell_cutaway("HealthCell", loc=(1.08, 0.82, 1.48),
                       radius=0.31)

    gauge = build_gauge_meter("HealthGauge", loc=(0.60, 0.58, 1.27),
                              radius=0.17)
    set_gauge_value(gauge, 0.24, frame=1)
    set_gauge_value(gauge, 0.78, frame=24)
    set_gauge_value(gauge, 0.42, frame=48)

    _frame(scene, (2.10, -3.70, 2.02), (0.02, 0.55, 1.42), lens=36)
    make_checkmark("HealthCheck", 0.14, 0.023,
                   loc=(-0.75, -0.35, 2.15), cam=scene.camera)
    make_arrow("HealthArrow", 0.20, 0.035,
               loc=(0.60, -0.30, 1.95), cam=scene.camera)
    return _render_cell(scene, index, "health")


# ---------------------------------------------------------------------------
# 4. Outdoor / transport
# ---------------------------------------------------------------------------

def render_outdoor(index: int):
    scene = _prepare()
    set_mood(1, "day")
    # Ground plane and road.
    ground = make_box("OutdoorGround", (34.0, 34.0, 0.16),
                      (0.0, 0.0, -0.10),
                      mat=make_toon_mat("OutdoorGrass_Mat", "#9fcf8e",
                                        ambient=0.46, pattern=None),
                      outline=0.0, bevel=0.0)
    build_road_segment("OutdoorRoad", length=22.0, width=4.2,
                       loc=(0.0, 0.0, 0.012), dashed_lines=True)
    build_fence_wall("OutdoorFence", length=9.0, height=1.55,
                     loc=(-4.9, 0.0, 0.0), rot_z=90.0)
    build_stairs("OutdoorSteps", loc=(4.25, -2.4, 0.0), steps=5,
                 width=1.4, total_height=1.0, total_depth=1.7)

    _asset("quaternius_building_small", (4.7, 4.6, 0.0),
           scale=0.18, rot_z=-18.0)
    _asset("quaternius_building_medium", (-5.3, 5.3, 0.0),
           scale=0.13, rot_z=12.0)
    _asset("quaternius_pine", (-6.1, 2.4, 0.0), scale=0.52, rot_z=8.0)
    _asset("quaternius_pine", (5.8, 1.4, 0.0), scale=0.40, rot_z=-14.0)
    _asset("quaternius_grass", (-3.2, -1.7, 0.0), scale=0.65, rot_z=0.0)
    _asset("quaternius_grass", (3.5, 0.5, 0.0), scale=0.55, rot_z=25.0)
    _asset("sedan", (1.15, -1.4, 0.0), scale=0.90, rot_z=90.0)
    _asset("cone", (-0.55, 1.15, 0.0), scale=1.0, rot_z=0.0)
    _asset("cone", (-0.20, 3.15, 0.0), scale=0.9, rot_z=20.0)
    _asset("airplane", (-1.8, 2.8, 5.4), scale=0.60, rot_z=10.0,
           ground=False)
    _asset("helicopter", (1.6, 0.6, 4.2), scale=0.55, rot_z=-15.0,
           ground=False)
    build_cloud("OutdoorCloudA", (-2.0, 5.0, 7.0), scale=1.3)
    build_cloud("OutdoorCloudB", (3.0, 5.5, 8.2), scale=1.0)
    build_cloud("OutdoorCloudC", (-6.0, 7.5, 6.2), scale=0.8)

    _asset("kenney_worker", (2.35, -3.55, 0.0), scale=1.25,
           rot_z=25.0)

    _frame(scene, (5.8, -9.2, 5.1), (0.0, 0.2, 1.15), lens=38)
    make_checkmark("OutdoorCheck", 0.16, 0.025,
                   loc=(2.0, -0.8, 2.40), cam=scene.camera)
    return _render_cell(scene, index, "outdoor")


# ---------------------------------------------------------------------------
# Rendering and contact-sheet composition
# ---------------------------------------------------------------------------

def _render_cell(scene, index: int, label: str):
    path = CELL_DIR / f"{index}_{label}.png"
    bpy.context.scene.frame_set(24)
    bpy.context.view_layer.update()
    render_still(path, frame=24)
    size = path.stat().st_size if path.exists() else 0
    print(f"[pro] {label}: {path} ({size} bytes)")
    if size < 4000:
        raise RuntimeError(f"{label} render is suspiciously small: {size} bytes")
    return path


def compose_sheet(paths, out_path: Path, cols: int = 2,
                  cell=(360, 640), gap: int = 8) -> Path:
    import numpy as np

    cell_w, cell_h = cell
    rows = (len(paths) + cols - 1) // cols
    width = cols * cell_w + (cols + 1) * gap
    height = rows * cell_h + (rows + 1) * gap
    sheet = np.ones((height, width, 4), dtype=np.float32)
    sheet[..., :3] = 0.055

    for index, path in enumerate(paths):
        image = bpy.data.images.load(str(path), check_existing=False)
        pixels = np.array(image.pixels[:], dtype=np.float32).reshape(
            cell_h, cell_w, 4)
        bpy.data.images.remove(image)
        row = index // cols
        col = index % cols
        # Image rows are bottom-up; place the first row at the top visually.
        y0 = height - (row + 1) * (cell_h + gap)
        x0 = gap + col * (cell_w + gap)
        sheet[y0:y0 + cell_h, x0:x0 + cell_w, :] = pixels

    out_image = bpy.data.images.new("bru3d_pro_sheet", width=width,
                                    height=height, alpha=True)
    out_image.pixels = sheet.ravel().tolist()
    out_image.file_format = "PNG"
    out_image.filepath_raw = str(out_path)
    out_image.save()
    bpy.data.images.remove(out_image)
    return out_path


def main():
    if not bpy.app.background:
        print("[pro] warning: this test is intended for --background")
    paths = [
        render_home(0),
        render_tech(1),
        render_health(2),
        render_outdoor(3),
    ]
    out = compose_sheet(paths, SHEET_PATH, cols=2, cell=CELL, gap=8)
    size = out.stat().st_size
    print(f"[pro] sheet: {out} ({size} bytes)")

    image = bpy.data.images.load(str(out), check_existing=False)
    width, height = image.size
    pixels = list(image.pixels[:])
    bpy.data.images.remove(image)
    if (width, height) != (2 * CELL[0] + 24, 2 * CELL[1] + 24):
        raise RuntimeError(f"unexpected sheet size: {width}x{height}")
    if size < 50000:
        raise RuntimeError(f"sheet is too small: {size} bytes")
    # Reject an all-flat sheet (e.g. every render failed to a solid colour).
    rgb = pixels[0::4] + pixels[1::4] + pixels[2::4]
    mean = sum(rgb) / len(rgb)
    variance = sum((v - mean) ** 2 for v in rgb) / len(rgb)
    if variance < 1e-4:
        raise RuntimeError(f"sheet appears blank: variance={variance:.6f}")
    print(f"[pro] OK cells=4 sheet={width}x{height} variance={variance:.5f}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"[pro] FAILED: {exc}")
        raise
