"""End-to-end @bru3D engine verification.

Run inside Ubuntu Blender 4.0.2::

    proot-distro login ubuntu -- blender -b --factory-startup \
        --python tests/verify_engine.py

Builds a mini multi-beat scene touching every core module, renders ONE
360x640 frame at 2 samples on CPU to /tmp/verify_engine.png, then asserts the
PNG is valid and larger than 10 KB.  Exit code 0 means the engine is healthy.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import bpy

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from engine.camera_rig import CameraRig  # noqa: E402
from engine.characters import StylizedCharacter, spawn_glb  # noqa: E402
from engine.materials import (  # noqa: E402
    PALETTE,
    flash_highlight,
    make_toon_mat,
)
from engine.overlays_3d import make_callout  # noqa: E402
from engine.render_runner import render_still  # noqa: E402
from engine.scene_core import clear_scene, set_mood, setup_scene  # noqa: E402
from engine.world_builders import (  # noqa: E402
    animate_curve_reveal,
    build_cutaway_room,
    build_pipe_or_cable,
    make_box,
)

OUTPUT = Path("/tmp/verify_engine.png")
FRAME = 30


def main() -> int:
    print("[verify] clearing factory scene")
    clear_scene(remove_worlds=True)

    print("[verify] scene_core.setup_scene (CPU, 2 samples, 360x640)")
    scene = setup_scene(aspect="9:16", fps=24, samples=2, gpu="CPU",
                        resolution=(360, 640), frame_end=48)
    set_mood(1, "day")
    set_mood(24, "warm")
    print(f"[verify] device={scene.get('bru3d_device')} "
          f"engine={scene.render.engine} samples={scene.cycles.samples}")

    print("[verify] world_builders.build_cutaway_room (tiles + trim)")
    room = build_cutaway_room(width=4.4, depth=3.6, height=2.7,
                              floor_pattern="tiles")
    assert room["floor"] is not None

    print("[verify] materials procedural pattern + keyframeable highlight")
    alert_mat = make_toon_mat("Verify_AlertPanel", PALETTE["terracotta"],
                              ambient=0.35, highlight=True, pattern="brick")
    panel = make_box("Verify_Panel", (0.55, 0.10, 0.75),
                     (1.35, 1.72, 1.3), mat=alert_mat, bevel=0.025,
                     outline=0.016)
    flash_highlight(alert_mat, 8, 40, color=PALETTE["lime_green"], strength=5.0)

    print("[verify] world_builders growing cable (bevel_factor_end)")
    cable = build_pipe_or_cable(
        "Verify_Cable",
        [(-1.6, 1.55, 0.12), (-1.6, 1.55, 2.05), (-0.1, 1.55, 2.2),
         (1.2, 1.55, 1.55)],
        radius=0.03, outline=0.009,
    )
    animate_curve_reveal(cable, 4, 40)

    print("[verify] characters.StylizedCharacter armature + walk + wave")
    hero = StylizedCharacter("VerifyHero", loc=(-1.1, 0.25, 0.0), height=1.72)
    hero.walk_to((-1.5, 0.25), (-0.35, 0.25), 1, 36)
    hero.react("wave", 36, 46)

    print("[verify] characters.spawn_glb (verified asset from assets/)")
    glb_root = spawn_glb("fox", loc=(0.75, 0.95, 0.0), scale=0.9,
                         rotation=(0.0, 0.0, 2.5), outline=0.012)
    print(f"[verify] imported GLB root={glb_root.name} "
          f"height={glb_root.get('bru3d_height_m')}")

    print("[verify] camera_rig WHIP_SWOOP + DOLLY_REVEAL (continuous)")
    rig = CameraRig(scene=scene, aspect="9:16")
    callout = make_callout("Verify_Callout", "SAFE ZONE", (-0.1, 0.0, 2.0),
                           rig.cam, 1, 44, color=PALETTE["warm_cream"],
                           text_size=0.2, max_width=2.6)
    assert callout["pill"] is not None

    samples = rig.evaluate_waypoints([
        {"t": 0.0, "pos": (5.4, -7.6, 4.3), "target": (0.0, 0.0, 1.0),
         "mode": "WHIP_SWOOP", "lift": 1.1, "lens": 30},
        {"t": 1.25, "pos": (3.2, -5.0, 3.1), "target": (0.0, 0.0, 0.95),
         "mode": "DOLLY_REVEAL", "lens": 34},
        {"t": 2.0, "pos": (2.2, -3.9, 2.75), "target": (-0.1, 0.0, 0.9),
         "lens": 38},
    ], fps=24)
    modes = {sample["mode"] for sample in samples}
    print(f"[verify] baked {len(samples)} camera frames; modes={sorted(modes)}")
    assert "WHIP_SWOOP" in modes and "DOLLY_REVEAL" in modes

    print(f"[verify] rendering frame {FRAME} -> {OUTPUT}")
    if OUTPUT.exists():
        OUTPUT.unlink()
    render_still(OUTPUT, frame=FRAME)

    if not OUTPUT.exists():
        print("[verify] FAIL: output PNG was not created")
        return 1
    size = OUTPUT.stat().st_size
    with OUTPUT.open("rb") as handle:
        signature = handle.read(8)
    valid_png = signature == b"\x89PNG\r\n\x1a\n"
    print(f"[verify] output size={size} bytes valid_png={valid_png}")
    if not valid_png or size <= 10 * 1024:
        print("[verify] FAIL: PNG invalid or smaller than 10 KB")
        return 1

    meshes = [obj for obj in bpy.data.objects if obj.type == "MESH"]
    curves = [obj for obj in bpy.data.objects if obj.type == "CURVE"]
    armatures = [obj for obj in bpy.data.objects if obj.type == "ARMATURE"]
    print(f"[verify] objects={len(bpy.data.objects)} meshes={len(meshes)} "
          f"curves={len(curves)} armatures={len(armatures)} "
          f"materials={len(bpy.data.materials)} actions={len(bpy.data.actions)}")
    print("[verify] PASS: all core modules executed and one frame rendered")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
