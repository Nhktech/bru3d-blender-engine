"""Extended API smoke test (not part of the minimal verification render).

Exercises every camera mode, every overlay glyph, procedural patterns, rain,
environment builders, character actions, GLB toon conversion + NLA playback,
and the contact-sheet compositor.  Run with:

    blender -b --factory-startup --python tests/smoke_api.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from engine.camera_rig import CAMERA_MODES, CameraRig  # noqa: E402
from engine.characters import (  # noqa: E402
    StylizedCharacter,
    list_glb_actions,
    play_glb_action,
    spawn_glb,
)
from engine.materials import (  # noqa: E402
    PALETTE,
    flash_highlight,
    make_toon_mat,
)
from engine.overlays_3d import (  # noqa: E402
    make_arrow,
    make_callout,
    make_checkmark,
    make_pulse_ring,
    make_red_x,
    make_rewind_badge,
    make_sensor_cone,
)
from engine.render_runner import render_contact_sheet  # noqa: E402
from engine.scene_core import clear_scene, set_mood, setup_scene  # noqa: E402
from engine.world_builders import (  # noqa: E402
    animate_curve_reveal,
    build_cutaway_room,
    build_environment_ground,
    build_pipe_or_cable,
    build_rain_system,
    build_stylized_tree,
    explode_part,
    make_box,
    pop_in,
    pop_out,
    set_visible,
)


def main() -> int:
    clear_scene(remove_worlds=True)
    scene = setup_scene(aspect="9:16", fps=24, samples=1, gpu="CPU",
                        resolution=(240, 426), frame_end=180)
    set_mood(1, "day")
    set_mood(60, "storm")
    set_mood(120, "night")

    # Materials: every procedural pattern + highlight.
    for pattern in ("tiles", "brick", "wood", "soil_grass"):
        mat = make_toon_mat(f"Smoke_{pattern}", PALETTE["honey_oak"],
                            ambient=0.4, highlight=True, pattern=pattern,
                            alpha=0.85)
        flash_highlight(mat, 1, 20)
    make_box("Smoke_AlphaBox", (0.3, 0.3, 0.3), (2.0, 0.0, 0.2),
             mat=make_toon_mat("Smoke_XRay", PALETTE["cyan"], alpha=0.35))

    room = build_cutaway_room(4.0, 3.4, 2.6)
    env = build_environment_ground(size=24.0, road=True, grass_tufts=True)
    tree = build_stylized_tree(loc=(-4.0, 4.0, 0.0), scale=0.8)
    rain = build_rain_system((-3.0, 3.0, -3.0, 3.0, 0.0, 4.0), count=12,
                             f_start=20, f_end=60)

    cable = build_pipe_or_cable("Smoke_Cable",
                                [(-1.0, 1.4, 0.1), (-1.0, 1.4, 1.9),
                                 (0.8, 1.4, 2.1)],
                                radius=0.03, outline=0.008)
    animate_curve_reveal(cable, 2, 40)

    prop = make_box("Smoke_Prop", (0.2, 0.2, 0.2), (0.9, 1.2, 0.1),
                    mat=make_toon_mat("Smoke_PropMat", PALETTE["amber_gold"]))
    pop_in(prop, 1, 6)
    pop_out(prop, 70, 6)
    set_visible(prop, True, 1)
    explode_part(prop, 80, parts=4, distance=0.8, duration=12)

    hero = StylizedCharacter("SmokeHero", loc=(-1.0, 0.2, 0.0))
    hero.walk_to((-1.4, 0.2), (-0.4, 0.2), 1, 30)
    hero.climb(0.2, 0.4, 0.0, 0.8, 31, 45)
    hero.sit_on((-0.2, 0.4, 0.45), 46)
    hero.point_at((0.8, 0.2, 1.2), 50, 58)
    for index, kind in enumerate(("surprise", "nod", "wave", "shake",
                                  "shrug", "jump")):
        hero.react(kind, 60 + index * 8, 66 + index * 8)

    actions = list_glb_actions("quaternius_male_casual")
    print(f"[smoke] GLB actions discovered: {len(actions)}")
    glb = spawn_glb("quaternius_male_casual", loc=(1.4, 0.6, 0.0), scale=1.0,
                    rotation=(0.0, 0.0, math.radians(180)), outline=0.012)
    idle = next(name for name in (action.name for action in bpy.data.actions)
                if "Man_Idle" in name)
    play_glb_action(glb, idle, 90, 150)
    print(f"[smoke] GLB height={glb.get('bru3d_height_m')} idle={idle}")

    truck = spawn_glb("truck_red", loc=(2.6, -2.4, 0.0), scale=1.0,
                      outline=0.012)
    print(f"[smoke] textured truck height={truck.get('bru3d_height_m')}")

    rig = CameraRig(scene=scene, aspect="9:16")
    make_callout("Smoke_Callout", "ALL SYSTEMS GO", (0.0, 0.0, 2.2),
                 rig.cam, 1, 80, text_size=0.18)
    make_arrow("Smoke_Arrow", loc=(0.8, 0.0, 1.6), direction=(0.0, 0.0, -1.0))
    make_checkmark("Smoke_Check", loc=(-0.8, 0.0, 1.8))
    make_red_x("Smoke_X", loc=(0.2, 0.0, 1.8))
    make_rewind_badge("Smoke_Rewind", loc=(0.6, 0.0, 1.4))
    make_sensor_cone("Smoke_Cone", length=1.6, loc=(-0.4, 0.4, 0.2),
                     direction=(0.0, 1.0, 0.0))
    make_pulse_ring("Smoke_Pulse", loc=(0.0, 0.4, 0.05), f0=1, f1=40)

    waypoints = []
    positions = [
        (4.2, -6.0, 2.8), (3.8, -5.4, 2.7), (3.0, -4.6, 2.5),
        (2.2, -4.0, 2.4), (1.8, -3.4, 2.2), (0.2, -0.2, 6.0),
        (2.4, -3.2, 2.0), (3.2, -1.0, 1.4), (1.6, -1.6, 1.2),
    ]
    for index, mode in enumerate(CAMERA_MODES):
        waypoints.append({
            "t": index * 0.35,
            "pos": positions[index],
            "target": (0.0, 0.0, 1.0),
            "mode": mode,
            "lift": 0.8,
            "follow": hero.armature if mode == "FOLLOW_PATH" else None,
        })
    waypoints.append({"t": len(CAMERA_MODES) * 0.35, "pos": (1.4, -1.4, 1.3),
                      "target": (0.0, 0.0, 1.0), "mode": "LOCKED_HOLD"})
    samples = rig.evaluate_waypoints(waypoints, fps=24)
    used = {sample["mode"] for sample in samples}
    print(f"[smoke] camera modes baked: {sorted(used)}")
    missing = set(CAMERA_MODES) - used
    if missing:
        raise AssertionError(f"camera modes missing: {missing}")

    sheet = render_contact_sheet([1, 30, 60, 120], "/tmp/smoke_sheet.png",
                                 cols=2, cell_resolution=(180, 320),
                                 samples=1)
    size = Path(sheet).stat().st_size
    print(f"[smoke] contact sheet {sheet} ({size} bytes)")
    if size <= 10 * 1024:
        raise AssertionError("contact sheet too small")

    print(f"[smoke] objects={len(bpy.data.objects)} "
          f"actions={len(bpy.data.actions)} materials={len(bpy.data.materials)}")
    print("[smoke] PASS: every API surface executed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
