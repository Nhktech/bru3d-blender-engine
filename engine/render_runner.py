"""@bru3D render runner — contact sheets and full H.264 animation export.

Designed for headless Blender on Kaggle Dual-T4 and for CPU smoke tests:

    blender -b --factory-startup --python engine/render_runner.py -- \
        --mode contact_sheet --output /tmp/sheet.png

    blender -b --factory-startup --python engine/render_runner.py -- \
        --mode render --output /tmp/bru3d.mp4 --start 1 --end 96
"""

from __future__ import annotations

import argparse
import math
import sys
import tempfile
from pathlib import Path

import bpy

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from engine.camera_rig import CameraRig
    from engine.characters import StylizedCharacter, spawn_glb
    from engine.materials import PALETTE, flash_highlight, make_toon_mat
    from engine.overlays_3d import make_callout, make_pulse_ring
    from engine.scene_core import clear_scene, set_mood, setup_scene
    from engine.world_builders import (
        animate_curve_reveal,
        build_cutaway_room,
        build_pipe_or_cable,
    )
else:
    from .camera_rig import CameraRig
    from .characters import StylizedCharacter, spawn_glb
    from .materials import PALETTE, flash_highlight, make_toon_mat
    from .overlays_3d import make_callout, make_pulse_ring
    from .scene_core import clear_scene, set_mood, setup_scene
    from .world_builders import (
        animate_curve_reveal,
        build_cutaway_room,
        build_pipe_or_cable,
    )


# ---------------------------------------------------------------------------
# Still / animation rendering
# ---------------------------------------------------------------------------

def render_still(path, frame: int | None = None):
    """Render one PNG frame to ``path``."""
    scene = bpy.context.scene
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = str(path)
    if frame is not None:
        scene.frame_set(int(frame))
    bpy.ops.render.render(write_still=True)
    return Path(path)


def render_animation(path, frame_start: int | None = None,
                     frame_end: int | None = None):
    """Render an H.264 MP4 with the scene's active camera."""
    scene = bpy.context.scene
    if frame_start is not None:
        scene.frame_start = int(frame_start)
    if frame_end is not None:
        scene.frame_end = int(frame_end)

    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    scene.render.ffmpeg.audio_codec = "NONE"
    scene.render.filepath = str(path)
    bpy.ops.render.render(animation=True)
    return Path(path)


# ---------------------------------------------------------------------------
# Contact sheet
# ---------------------------------------------------------------------------

def _load_rgba(path):
    import numpy as np
    image = bpy.data.images.load(str(path), check_existing=False)
    width, height = image.size
    pixels = np.array(image.pixels[:], dtype=np.float32).reshape(height, width, 4)
    bpy.data.images.remove(image)
    return pixels


def render_contact_sheet(frames, out_path, cols: int = 4,
                         cell_resolution=(360, 640), samples: int = 2,
                         gap: int = 8):
    """Render ``frames`` and compose a clean preview grid PNG."""
    import numpy as np

    scene = bpy.context.scene
    original_resolution = (scene.render.resolution_x, scene.render.resolution_y)
    original_samples = scene.cycles.samples
    scene.cycles.samples = int(samples)
    scene.render.resolution_x = int(cell_resolution[0])
    scene.render.resolution_y = int(cell_resolution[1])
    scene.render.resolution_percentage = 100

    temp_dir = Path(tempfile.mkdtemp(prefix="bru3d_sheet_"))
    cells = []
    for index, frame in enumerate(frames):
        frame_path = temp_dir / f"frame_{index:03d}.png"
        render_still(frame_path, frame=frame)
        cells.append(_load_rgba(frame_path))

    if not cells:
        raise ValueError("render_contact_sheet needs at least one frame")

    cell_h, cell_w = cells[0].shape[0], cells[0].shape[1]
    rows = int(math.ceil(len(cells) / float(cols)))
    sheet_w = cols * cell_w + (cols + 1) * gap
    sheet_h = rows * cell_h + (rows + 1) * gap
    sheet = np.zeros((sheet_h, sheet_w, 4), dtype=np.float32)
    sheet[..., :3] = 0.035
    sheet[..., 3] = 1.0

    for index, cell in enumerate(cells):
        row = index // cols
        col = index % cols
        # Image rows are bottom-up; place the first row at the top visually.
        y0 = sheet_h - (row + 1) * (cell_h + gap)
        x0 = gap + col * (cell_w + gap)
        sheet[y0:y0 + cell_h, x0:x0 + cell_w, :] = cell

    output = bpy.data.images.new("BRU3D_ContactSheet", width=sheet_w,
                                 height=sheet_h, alpha=True)
    output.pixels = sheet.ravel().tolist()
    output.filepath_raw = str(out_path)
    output.file_format = "PNG"
    output.save()

    scene.render.resolution_x, scene.render.resolution_y = original_resolution
    scene.cycles.samples = original_samples
    return Path(out_path)


# ---------------------------------------------------------------------------
# Demo scene
# ---------------------------------------------------------------------------

def build_demo_scene(aspect: str = "9:16", fps: int = 24, samples: int = 8,
                     gpu: str = "AUTO", frame_end: int = 96):
    """Assemble a compact multi-beat @bru3D demo for notebooks."""
    clear_scene(remove_worlds=True)
    scene = setup_scene(aspect=aspect, fps=fps, samples=samples, gpu=gpu,
                        frame_end=frame_end)
    set_mood(1, "day")

    room = build_cutaway_room(width=5.0, depth=4.0, height=2.8,
                              floor_pattern="tiles")
    highlight_mat = make_toon_mat("Demo_AlertPanel", PALETTE["terracotta"],
                                  ambient=0.35, highlight=True, pattern="brick")
    from engine.world_builders import make_box
    panel = make_box("Demo_Panel", (0.7, 0.12, 0.9),
                     (1.55, 1.85, 1.35), mat=highlight_mat,
                     bevel=0.03, outline=0.018)
    flash_highlight(highlight_mat, 12, 44, color=PALETTE["lime_green"],
                    strength=5.0)

    cable = build_pipe_or_cable(
        "Demo_Cable",
        [(-1.8, 1.7, 0.15), (-1.8, 1.7, 2.15), (0.2, 1.7, 2.35), (1.5, 1.7, 1.6)],
        radius=0.035, outline=0.01,
    )
    animate_curve_reveal(cable, 4, 64)

    hero = StylizedCharacter("DemoHero", loc=(-1.3, 0.3, 0.0), height=1.72)
    hero.walk_to((-1.9, 0.3), (-0.5, 0.3), 1, 52)
    hero.react("wave", 56, 74)

    try:
        spawn_glb("chair", loc=(1.35, -0.7, 0.0), scale=0.95,
                  rotation=(0.0, 0.0, math.radians(-25)), outline=0.012)
    except Exception as exc:
        print(f"[bru3D] demo chair skipped: {exc}")

    try:
        spawn_glb("fox", loc=(0.55, 1.0, 0.0), scale=0.9,
                  rotation=(0.0, 0.0, math.radians(150)), outline=0.012)
    except Exception as exc:
        print(f"[bru3D] demo fox skipped: {exc}")

    rig = CameraRig(scene=scene, aspect=aspect)
    make_callout("Demo_Callout", "SAFE ZONE", (-0.2, 0.0, 2.0),
                 rig.cam, 10, 84, color=PALETTE["warm_cream"],
                 text_size=0.2, max_width=2.6)
    make_pulse_ring("Demo_Pulse", radius=0.45, loc=(-0.5, 0.3, 0.06),
                    f0=8, f1=72)

    rig.evaluate_waypoints([
        {"t": 0.0, "pos": (5.2, -7.2, 4.2), "target": (0.0, 0.0, 1.0),
         "mode": "WHIP_SWOOP", "lift": 1.0, "lens": 30},
        {"t": 2.2, "pos": (3.2, -5.0, 3.1), "target": (0.0, 0.0, 0.95),
         "mode": "DOLLY_REVEAL", "lens": 34},
        {"t": 4.0, "pos": (2.2, -3.9, 2.75), "target": (-0.1, 0.0, 0.9),
         "lens": 38},
    ], fps=fps)
    scene.frame_end = frame_end

    return {"scene": scene, "room": room, "hero": hero, "rig": rig,
            "cable": cable, "panel": panel}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse_frames(value: str):
    if not value:
        return None
    if "," in value:
        return [int(part.strip()) for part in value.split(",") if part.strip()]
    return [int(value)]


def main(argv=None):
    if argv is None:
        argv = sys.argv
        if "--" in argv:
            argv = argv[argv.index("--") + 1:]
        else:
            argv = argv[1:]
    parser = argparse.ArgumentParser(description="@bru3D render runner")
    parser.add_argument("--mode", choices=("contact_sheet", "render"),
                        default="contact_sheet")
    parser.add_argument("--aspect", choices=("9:16", "16:9"), default="9:16")
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--samples", type=int, default=8)
    parser.add_argument("--gpu", default="AUTO")
    parser.add_argument("--output", default=None)
    parser.add_argument("--frames", default="")
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=96)
    args = parser.parse_args(argv)

    build_demo_scene(aspect=args.aspect, fps=args.fps, samples=args.samples,
                     gpu=args.gpu, frame_end=args.end)

    if args.mode == "contact_sheet":
        frames = _parse_frames(args.frames)
        if not frames:
            count = 8
            span = max(1, args.end - args.start)
            frames = [args.start + int(round(span * i / max(1, count - 1)))
                      for i in range(count)]
        output = args.output or "bru3d_contact_sheet.png"
        result = render_contact_sheet(frames, output, cols=4,
                                      cell_resolution=(360, 640),
                                      samples=max(1, int(args.samples)))
        print(f"[bru3D] contact sheet written: {result}")
    else:
        output = args.output or "bru3d_render.mp4"
        result = render_animation(output, frame_start=args.start,
                                  frame_end=args.end)
        print(f"[bru3D] animation written: {result}")
    return 0


if __name__ == "__main__":
    main()
