"""@bru3D scene core — Blender 4.0 – 4.2+ production setup.

One call to :func:`setup_scene` gives you a deterministic, low-noise Cycles
scene tuned for flat toon rendering:

* dual aspect ratios (9:16 / 16:9) at a configurable frame rate
* Standard view transform, Look = None
* Cycles GPU (CUDA / OptiX / HIP / Metal / oneAPI) with automatic CPU fallback
* 1 max bounce, 0 diffuse / glossy bounces, 8 transparent bounces
* a camera-only World Sky (Light Path -> Is Camera Ray) so the environment
  contributes *zero* diffuse noise
* a razor-sharp SUN light (``angle = 0.0``) for crisp cel shadows
* five keyframeable moods: day, storm, night, alert, warm

The module is import-safe on any Blender build; GPU selection degrades to CPU
on Termux / CI machines that have no render device.
"""

from __future__ import annotations

import math

import bpy

# ---------------------------------------------------------------------------
# Public constants
# ---------------------------------------------------------------------------

ASPECTS = {
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
}

# Moods are authored in sRGB hex and converted to linear at use time.
MOODS = {
    "day": {
        "sky": "#bcd9f2",
        "sun_color": "#fff3dd",
        "sun_energy": 4.0,
        "sun_rotation": (52.0, 0.0, 35.0),
        "world_strength": 1.0,
        "fill_color": "#bcd9f2",
        "fill_energy": 0.55,
    },
    "storm": {
        "sky": "#5b6673",
        "sun_color": "#cfd8df",
        "sun_energy": 1.2,
        "sun_rotation": (64.0, 0.0, 12.0),
        "world_strength": 1.0,
        "fill_color": "#8fa8c8",
        "fill_energy": 0.28,
    },
    "night": {
        "sky": "#0b1220",
        "sun_color": "#8fa8ff",
        "sun_energy": 0.65,
        "sun_rotation": (70.0, 0.0, -25.0),
        "world_strength": 1.0,
        "fill_color": "#8fa8ff",
        "fill_energy": 0.18,
    },
    "alert": {
        "sky": "#3a1414",
        "sun_color": "#ff6a4d",
        "sun_energy": 2.6,
        "sun_rotation": (48.0, 0.0, 80.0),
        "world_strength": 1.0,
        "fill_color": "#bcd9f2",
        "fill_energy": 0.30,
    },
    "warm": {
        "sky": "#f2c9a0",
        "sun_color": "#ffd9a0",
        "sun_energy": 3.6,
        "sun_rotation": (38.0, 0.0, 55.0),
        "world_strength": 1.0,
        "fill_color": "#bcd9f2",
        "fill_energy": 0.45,
    },
}

WORLD_NAME = "BRU3D_World"
SUN_NAME = "BRU3D_Sun"
FILL_NAME = "BRU3D_Fill"


# ---------------------------------------------------------------------------
# Colour helpers
# ---------------------------------------------------------------------------

def srgb_to_linear(value: float) -> float:
    """Convert one sRGB channel (0..1) to Blender's linear space."""
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def hex_to_rgb(hex_color: str, linear: bool = True):
    """``"#e8dfc8"`` -> ``(r, g, b)`` floats.

    Blender node sockets expect linear values, so ``linear=True`` (default)
    performs the sRGB -> linear conversion.  Pass ``linear=False`` when you
    need the raw display-referred values.
    """
    value = hex_color.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    if len(value) != 6:
        raise ValueError(f"Invalid hex colour: {hex_color!r}")
    rgb = tuple(int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    if not linear:
        return rgb
    return tuple(srgb_to_linear(c) for c in rgb)


def rgba(hex_color: str, alpha: float = 1.0, linear: bool = True):
    """Return a 4-tuple colour usable by Blender node sockets."""
    return (*hex_to_rgb(hex_color, linear=linear), alpha)


# ---------------------------------------------------------------------------
# Scene cleanup
# ---------------------------------------------------------------------------

def clear_scene(remove_worlds: bool = False) -> None:
    """Delete every object (and optionally orphan worlds/materials)."""
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.armatures,
                       bpy.data.lights, bpy.data.cameras):
        for block in list(datablocks):
            if block.users == 0:
                datablocks.remove(block)
    if remove_worlds:
        for world in list(bpy.data.worlds):
            if world.users == 0:
                bpy.data.worlds.remove(world)


# ---------------------------------------------------------------------------
# GPU / render configuration
# ---------------------------------------------------------------------------

def configure_gpu(prefer: str = "AUTO") -> str:
    """Select the fastest available Cycles device.

    Returns the selected device type string (``"CUDA"``, ``"CPU"``, ...).
    On Kaggle the Dual-T4 machines report ``CUDA``; Termux / proot reports no
    devices and silently falls back to ``CPU``.
    """
    prefer = (prefer or "AUTO").upper()
    scene = bpy.context.scene
    try:
        cycles_addon = bpy.context.preferences.addons.get("cycles")
        if cycles_addon is None:
            scene.cycles.device = "CPU"
            return "CPU"
        prefs = cycles_addon.preferences
        prefs.get_devices()
        available = {device.type for device in prefs.devices}
    except Exception:
        scene.cycles.device = "CPU"
        return "CPU"

    if prefer == "CPU":
        scene.cycles.device = "CPU"
        return "CPU"

    candidates = ["CUDA", "OPTIX", "HIP", "METAL", "ONEAPI"]
    if prefer not in ("AUTO", "GPU") and prefer in candidates:
        candidates = [prefer] + [c for c in candidates if c != prefer]

    for device_type in candidates:
        if device_type not in available:
            continue
        try:
            prefs.compute_device_type = device_type
            prefs.get_devices()
            enabled = False
            for device in prefs.devices:
                device.use = device.type == device_type
                enabled = enabled or device.use
            if not enabled:
                continue
            scene.cycles.device = "GPU"
            return device_type
        except Exception:
            continue

    scene.cycles.device = "CPU"
    return "CPU"


def configure_cycles(samples: int = 8, denoise: bool = False,
                     device: str = "AUTO") -> str:
    """Apply the @bru3D low-noise Cycles profile. Returns the device used."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    cycles = scene.cycles
    cycles.samples = int(samples)
    cycles.preview_samples = min(2, int(samples))
    cycles.max_bounces = 1
    cycles.diffuse_bounces = 0
    cycles.glossy_bounces = 0
    cycles.transmission_bounces = 0
    cycles.volume_bounces = 0
    cycles.transparent_max_bounces = 8
    cycles.use_denoising = bool(denoise)
    cycles.use_persistent_data = True
    cycles.use_adaptive_sampling = False
    cycles.use_fast_gi = False
    try:
        cycles.caustics_reflective = False
        cycles.caustics_refractive = False
        cycles.blur_glossy = 0.0
    except Exception:
        pass
    return configure_gpu(device)


# ---------------------------------------------------------------------------
# World sky (camera-only) and sun
# ---------------------------------------------------------------------------

def _node(nodes, node_type: str, name: str, location=(0, 0)):
    node = nodes.new(node_type)
    node.name = name
    node.label = name
    node.location = location
    return node


def setup_world(scene=None, sky_color: str = "#bcd9f2") -> bpy.types.World:
    """Build the camera-only World Sky.

    ``Light Path -> Is Camera Ray`` mixes pure black (non-camera rays) with the
    sky colour (camera rays).  Cycles therefore never samples a bright
    environment for diffuse/glossy bounces: zero environment noise.
    """
    scene = scene or bpy.context.scene
    world = bpy.data.worlds.get(WORLD_NAME)
    if world is None:
        world = bpy.data.worlds.new(WORLD_NAME)
    world.use_nodes = True
    scene.world = world

    tree = world.node_tree
    tree.nodes.clear()

    output = _node(tree.nodes, "ShaderNodeOutputWorld", "BRU3D_World_Output", (420, 0))
    background = _node(tree.nodes, "ShaderNodeBackground", "BRU3D_Background", (180, 0))
    light_path = _node(tree.nodes, "ShaderNodeLightPath", "BRU3D_LightPath", (-420, 160))
    sky_mix = _node(tree.nodes, "ShaderNodeMixRGB", "BRU3D_Sky", (-60, 0))

    sky_mix.blend_type = "MIX"
    sky_mix.inputs["Fac"].default_value = 0.0
    sky_mix.inputs[1].default_value = (0.0, 0.0, 0.0, 1.0)  # non-camera = black
    sky_mix.inputs[2].default_value = rgba(sky_color)       # camera = sky
    background.inputs["Strength"].default_value = 1.0

    tree.links.new(light_path.outputs["Is Camera Ray"], sky_mix.inputs["Fac"])
    tree.links.new(sky_mix.outputs["Color"], background.inputs["Color"])
    tree.links.new(background.outputs["Background"], output.inputs["Surface"])

    world["bru3d_sky_color"] = sky_color
    return world


def setup_sun(scene=None, energy: float = 4.0, color: str = "#fff3dd",
              rotation=(52.0, 0.0, 35.0)) -> bpy.types.Object:
    """Create (or replace) the razor-sharp SUN light.

    ``angle = 0.0`` produces a hard, crisp cel shadow edge.
    """
    scene = scene or bpy.context.scene
    old = bpy.data.objects.get(SUN_NAME)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)

    light_data = bpy.data.lights.new(SUN_NAME, type="SUN")
    light_data.energy = float(energy)
    light_data.color = hex_to_rgb(color)
    light_data.angle = 0.0  # razor-sharp cel shadows
    sun = bpy.data.objects.new(SUN_NAME, light_data)
    sun.rotation_euler = tuple(math.radians(v) for v in rotation)
    scene.collection.objects.link(sun)
    return sun


def setup_fill_light(scene=None, energy: float = 0.55,
                     color: str = "#bcd9f2",
                     rotation=(64.0, 0.0, -145.0)) -> bpy.types.Object:
    """Create (or replace) a soft, cool, shadowless fill SUN.

    The fill is intentionally a *secondary* SUN at low energy with shadows
    disabled.  It lifts the shaded side of toon characters and cutaway walls
    without adding a second hard shadow or changing the crisp key-light look.
    """
    scene = scene or bpy.context.scene
    old = bpy.data.objects.get(FILL_NAME)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)

    light_data = bpy.data.lights.new(FILL_NAME, type="SUN")
    light_data.energy = float(energy)
    light_data.color = hex_to_rgb(color)
    light_data.angle = math.radians(38.0)  # soft, but shadowless
    light_data.use_shadow = False
    fill = bpy.data.objects.new(FILL_NAME, light_data)
    fill.rotation_euler = tuple(math.radians(v) for v in rotation)
    scene.collection.objects.link(fill)
    fill["bru3d_fill_light"] = True
    return fill


# ---------------------------------------------------------------------------
# Mood system
# ---------------------------------------------------------------------------

def set_mood(frame: int, mood: str = "day", keyframe: bool = True) -> dict:
    """Set (and optionally keyframe) the world sky + sun for ``mood``.

    Supported moods: ``day``, ``storm``, ``night``, ``alert``, ``warm``.
    Call once per beat: ``set_mood(1, "day"); set_mood(48, "storm")``.
    """
    if mood not in MOODS:
        raise ValueError(f"Unknown mood {mood!r}; choose from {sorted(MOODS)}")
    preset = MOODS[mood]
    scene = bpy.context.scene
    world = scene.world or setup_world(scene)
    sun = bpy.data.objects.get(SUN_NAME) or setup_sun(scene)
    fill = bpy.data.objects.get(FILL_NAME) or setup_fill_light(scene)

    tree = world.node_tree
    sky_mix = tree.nodes.get("BRU3D_Sky")
    background = tree.nodes.get("BRU3D_Background")
    if sky_mix is not None:
        socket = sky_mix.inputs[2]
        socket.default_value = rgba(preset["sky"])
        if keyframe:
            socket.keyframe_insert("default_value", frame=frame)
    if background is not None:
        socket = background.inputs["Strength"]
        socket.default_value = preset.get("world_strength", 1.0)
        if keyframe:
            socket.keyframe_insert("default_value", frame=frame)

    light = sun.data
    light.color = hex_to_rgb(preset["sun_color"])
    light.energy = preset["sun_energy"]
    sun.rotation_euler = tuple(math.radians(v) for v in preset["sun_rotation"])
    if keyframe:
        light.keyframe_insert("color", frame=frame)
        light.keyframe_insert("energy", frame=frame)
        sun.keyframe_insert("rotation_euler", frame=frame)

    fill_light = fill.data
    fill_light.color = hex_to_rgb(preset.get("fill_color", "#bcd9f2"))
    fill_light.energy = float(preset.get("fill_energy", 0.55))
    if keyframe:
        fill_light.keyframe_insert("color", frame=frame)
        fill_light.keyframe_insert("energy", frame=frame)

    world["bru3d_mood"] = mood
    return {"mood": mood, "frame": frame, "sun": sun, "fill": fill,
            "world": world}


def set_world_strength(strength: float, frame: int | None = None) -> None:
    """Adjust the camera-sky emission strength (useful for fade to black)."""
    world = bpy.context.scene.world
    node = world.node_tree.nodes.get("BRU3D_Background")
    if node is None:
        return
    node.inputs["Strength"].default_value = float(strength)
    if frame is not None:
        node.inputs["Strength"].keyframe_insert("default_value", frame=frame)


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def setup_scene(aspect: str = "9:16", fps: int = 24, samples: int = 8,
                gpu: str = "AUTO", resolution=None, transparent: bool = False,
                frame_start: int = 1, frame_end: int = 240,
                denoise: bool = False, sun_energy: float = 4.0,
                sky_color: str = "#bcd9f2",
                fill_energy: float = 0.55,
                fill_color: str = "#bcd9f2") -> bpy.types.Scene:
    """Configure a complete @bru3D toon render scene and return it."""
    if aspect not in ASPECTS:
        raise ValueError(f"aspect must be one of {sorted(ASPECTS)}, got {aspect!r}")

    scene = bpy.context.scene
    res_x, res_y = resolution or ASPECTS[aspect]

    scene.render.resolution_x = int(res_x)
    scene.render.resolution_y = int(res_y)
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = 1.0
    scene.render.pixel_aspect_y = 1.0
    scene.render.fps = int(fps)
    scene.render.fps_base = 1.0
    scene.frame_start = int(frame_start)
    scene.frame_end = int(frame_end)
    scene.render.film_transparent = bool(transparent)

    # Colour management: flat, predictable toon colours.
    scene.display_settings.display_device = "sRGB"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.sequencer_colorspace_settings.name = "sRGB"

    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.image_settings.color_depth = "8"

    device = configure_cycles(samples=samples, denoise=denoise, device=gpu)

    setup_world(scene, sky_color=sky_color)
    setup_sun(scene, energy=sun_energy)
    if fill_energy > 0.0:
        setup_fill_light(scene, energy=fill_energy, color=fill_color)
    else:
        old_fill = bpy.data.objects.get(FILL_NAME)
        if old_fill is not None:
            bpy.data.objects.remove(old_fill, do_unlink=True)

    scene["bru3d_aspect"] = aspect
    scene["bru3d_device"] = device
    scene["bru3d_fps"] = int(fps)
    scene["bru3d_samples"] = int(samples)
    scene["bru3d_fill_energy"] = float(fill_energy)
    return scene


def apply_mood_timeline(timeline, fps: int = 24) -> list:
    """Convenience: ``timeline = [("day", 0.0), ("storm", 2.0)]`` seconds."""
    results = []
    for mood, seconds in timeline:
        frame = int(round(seconds * fps)) + 1
        results.append(set_mood(frame, mood))
    return results
