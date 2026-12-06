"""@bru3D technology & mechanics builders (v2).

Human-scale, beveled, ink-outlined props for the technology / engineering
niche.  Everything is procedural Blender geometry (no external textures) and
uses the same pastel toon palette as the rest of the engine.

Highlights
----------
* :func:`build_device_chassis` / :func:`set_led_state`
* :func:`build_screen_display` with procedural ``graph``, ``ecg``, ``alert``,
  ``video_grid`` and ``loading`` screen shaders
* :func:`build_gear` / :func:`spin_gear`
* :func:`build_cctv_camera`
* :func:`build_pcb_board`
"""

from __future__ import annotations

import math

import bpy
from mathutils import Vector

from .materials import PALETTE, make_toon_mat
from .scene_core import hex_to_rgb
from .world_builders import (
    _parent_keep,
    _parent_local,
    _root,
    make_box,
    make_cone,
    make_cyl,
    make_sphere,
)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _toon(value, name: str, fallback: str, ambient: float = 0.40):
    if isinstance(value, bpy.types.Material):
        return value
    color = value if isinstance(value, str) else fallback
    return make_toon_mat(name, color, ambient=ambient, pattern=None)


def _glow_mat(name: str, color: str, strength: float = 3.0,
              alpha: float = 1.0) -> bpy.types.Material:
    mat = make_toon_mat(name, color, ambient=1.0, alpha=alpha, pattern=None)
    emission = mat.node_tree.nodes.get("AMBIENT_EM")
    if emission is not None:
        emission.inputs["Color"].default_value = (*hex_to_rgb(color), 1.0)
        emission.inputs["Strength"].default_value = float(strength)
    mat["bru3d_glow"] = True
    return mat


def _ramp(nodes, location=(-420, 0)):
    node = nodes.new("ShaderNodeValToRGB")
    node.location = location
    ramp = node.color_ramp
    ramp.interpolation = "EASE"
    return node


def _set_ramp(node, stops):
    elements = node.color_ramp.elements
    while len(elements) > 1:
        elements.remove(elements[-1])
    first_pos, first_color = stops[0]
    elements[0].position = first_pos
    elements[0].color = (*hex_to_rgb(first_color), 1.0)
    for position, color in stops[1:]:
        element = elements.new(position)
        element.color = (*hex_to_rgb(color), 1.0)


def _screen_material(name: str, style: str) -> bpy.types.Material:
    """Procedural screen shader that is crisp but never aliases into moire."""
    style = style.lower()
    if style not in {"graph", "ecg", "alert", "video_grid", "loading"}:
        raise ValueError(
            "screen_style must be graph, ecg, alert, video_grid or loading"
        )
    mat = bpy.data.materials.new(f"{name}_Screen_{style}")
    mat.use_nodes = True
    mat.diffuse_color = (*hex_to_rgb("#0b1220"), 1.0)
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (520, 0)
    emission = nodes.new("ShaderNodeEmission")
    emission.name = "SCREEN_EM"
    emission.label = f"{style.title()} Display"
    emission.location = (300, 0)
    emission.inputs["Strength"].default_value = 2.0

    coord = nodes.new("ShaderNodeTexCoord")
    coord.location = (-900, 120)

    if style in {"graph", "ecg"}:
        noise = nodes.new("ShaderNodeTexNoise")
        noise.location = (-680, 100)
        noise.inputs["Scale"].default_value = 2.8 if style == "graph" else 7.0
        noise.inputs["Detail"].default_value = 2.0 if style == "graph" else 1.0
        noise.inputs["Roughness"].default_value = 0.55
        try:
            noise.inputs["Distortion"].default_value = 0.15
        except Exception:
            pass
        links.new(coord.outputs["Generated"], noise.inputs["Vector"])

        ramp = _ramp(nodes, (-420, 100))
        if style == "graph":
            _set_ramp(ramp, [
                (0.00, "#07131c"), (0.44, "#0b2330"),
                (0.485, "#5ce1a4"), (0.515, "#d8fff0"),
                (0.55, "#0b2330"), (1.00, "#07131c"),
            ])
        else:
            _set_ramp(ramp, [
                (0.00, "#07131c"), (0.455, "#0a1d2a"),
                (0.482, "#7ef0b0"), (0.505, "#e8fff5"),
                (0.528, "#0a1d2a"), (1.00, "#07131c"),
            ])
        links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], emission.inputs["Color"])
        emission.inputs["Strength"].default_value = 2.4

    elif style == "alert":
        wave = nodes.new("ShaderNodeTexWave")
        wave.location = (-680, 100)
        wave.wave_type = "BANDS"
        wave.bands_direction = "DIAGONAL"
        wave.wave_profile = "SIN"
        wave.inputs["Scale"].default_value = 4.0
        wave.inputs["Distortion"].default_value = 0.0
        links.new(coord.outputs["Generated"], wave.inputs["Vector"])
        ramp = _ramp(nodes, (-420, 100))
        _set_ramp(ramp, [
            (0.00, "#2a0d10"), (0.30, "#ff6a4d"),
            (0.52, "#2a0d10"), (0.78, "#ffb05c"), (1.00, "#2a0d10"),
        ])
        ramp.color_ramp.interpolation = "CONSTANT"
        links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], emission.inputs["Color"])
        emission.inputs["Strength"].default_value = 2.6

    elif style == "video_grid":
        brick = nodes.new("ShaderNodeTexBrick")
        brick.location = (-680, 100)
        brick.offset = 0.0
        brick.offset_frequency = 1
        brick.squash = 1.0
        brick.squash_frequency = 1
        for socket_name, value in (
            ("Scale", 5.0), ("Mortar Size", 0.045),
            ("Brick Width", 0.5), ("Row Height", 0.5), ("Bias", 0.0),
        ):
            try:
                brick.inputs[socket_name].default_value = value
            except Exception:
                pass
        brick.inputs["Color1"].default_value = (*hex_to_rgb("#0b1b2b"), 1.0)
        brick.inputs["Color2"].default_value = (*hex_to_rgb("#173c55"), 1.0)
        brick.inputs["Mortar"].default_value = (*hex_to_rgb("#7ef0d4"), 1.0)
        links.new(coord.outputs["Generated"], brick.inputs["Vector"])
        links.new(brick.outputs["Color"], emission.inputs["Color"])
        emission.inputs["Strength"].default_value = 1.5

    else:  # loading
        separate = nodes.new("ShaderNodeSeparateXYZ")
        separate.location = (-680, 100)
        links.new(coord.outputs["Generated"], separate.inputs["Vector"])
        ramp = _ramp(nodes, (-420, 100))
        _set_ramp(ramp, [
            (0.00, "#07131c"), (0.52, "#0b2330"),
            (0.555, "#7ef0e8"), (0.64, "#0b2330"),
            (0.72, "#123a4a"), (0.80, "#0b2330"), (1.00, "#07131c"),
        ])
        links.new(separate.outputs["X"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], emission.inputs["Color"])
        emission.inputs["Strength"].default_value = 1.9

    links.new(emission.outputs["Emission"], output.inputs["Surface"])
    mat["bru3d_screen_style"] = style
    return mat


# ---------------------------------------------------------------------------
# Device chassis / LEDs
# ---------------------------------------------------------------------------

def build_device_chassis(name: str = "Device", size=(0.45, 0.30, 0.14),
                         loc=(0.0, 0.0, 0.0),
                         body_color=PALETTE["light_slate"], port_count: int = 4,
                         led_color: str = PALETTE["lime_green"]):
    """Beveled device box with front ports and a row of status LEDs."""
    width, depth, height = (max(0.04, float(v)) for v in size)
    root = _root(f"{name}_Root", loc)
    body_mat = _toon(body_color, f"{name}_Body_Mat", PALETTE["light_slate"],
                     0.38)
    panel_mat = _toon(PALETTE["ink"], f"{name}_Panel_Mat", PALETTE["ink"],
                      0.30)
    metal_mat = _toon(PALETTE["warm_cream"], f"{name}_Metal_Mat",
                      PALETTE["warm_cream"], 0.34)

    chassis = make_box(f"{name}_Chassis", (width, depth, height),
                       (0.0, 0.0, 0.0), mat=body_mat, outline=0.012,
                       bevel=0.018)
    _parent_local(chassis, root)

    top = make_box(f"{name}_Top", (width * 0.90, depth * 0.80, height * 0.08),
                   (0.0, 0.0, height * 0.52), mat=metal_mat,
                   outline=0.006, bevel=0.010)
    _parent_local(top, root)

    front = make_box(f"{name}_Front_Panel",
                     (width * 0.82, 0.012, height * 0.62),
                     (0.0, -depth * 0.5 - 0.004, -height * 0.05),
                     mat=panel_mat, outline=0.005, bevel=0.006)
    _parent_local(front, root)

    # Four little feet so the chassis sits convincingly on a desk.
    for index, (x, y) in enumerate((
            (-width * 0.36, -depth * 0.34), (width * 0.36, -depth * 0.34),
            (-width * 0.36, depth * 0.34), (width * 0.36, depth * 0.34))):
        foot = make_cyl(f"{name}_Foot_{index}", radius=0.022, depth=0.018,
                        loc=(x, y, -height * 0.5 - 0.009), vertices=16,
                        mat=panel_mat, outline=None)
        _parent_local(foot, root)

    ports = []
    count = max(1, int(port_count))
    span = width * 0.52
    for index in range(count):
        x = -span / 2.0 + (span * index / max(1, count - 1))
        rim = make_box(f"{name}_Port_Rim_{index}",
                       (width * 0.085, 0.014, height * 0.19),
                       (x, -depth * 0.5 - 0.011, -height * 0.08),
                       mat=metal_mat, outline=0.004, bevel=0.004)
        port = make_box(f"{name}_Port_{index}",
                        (width * 0.060, 0.010, height * 0.12),
                        (x, -depth * 0.5 - 0.019, -height * 0.08),
                        mat=panel_mat, outline=None, bevel=0.003)
        _parent_local(rim, root)
        _parent_local(port, root)
        port["bru3d_port_index"] = index
        ports.append(port)

    leds = []
    led_colors = [led_color, led_color, PALETTE["amber_gold"],
                  PALETTE["cyan"]]
    for index in range(4):
        x = -width * 0.28 + width * 0.19 * index
        led_mat = _glow_mat(f"{name}_LED_{index}_Mat",
                            led_colors[index % len(led_colors)], 3.4)
        led = make_sphere(f"{name}_LED_{index}", radius=0.011,
                          loc=(x, -depth * 0.5 - 0.024, height * 0.28),
                          segments=16, rings=8, mat=led_mat, outline=None,
                          smooth=True)
        _parent_local(led, root)
        led["bru3d_led"] = True
        led["bru3d_led_color"] = led_colors[index % len(led_colors)]
        leds.append(led)

    # Vent slots across the right half of the front panel.
    for index in range(4):
        vent = make_box(f"{name}_Vent_{index}",
                        (width * 0.05, 0.006, height * 0.018),
                        (width * 0.27, -depth * 0.5 - 0.018,
                         -height * 0.23 + index * height * 0.045),
                        mat=panel_mat, outline=None)
        _parent_local(vent, root)

    return {"root": root, "chassis": chassis, "top": top, "front": front,
            "ports": ports, "leds": leds, "width": width, "depth": depth,
            "height": height, "loc": Vector(loc)}


def set_led_state(led, on: bool = True, color: str | None = None,
                  frame: int | None = 1):
    """Turn an LED on/off and optionally keyframe its material glow."""
    material = led
    if isinstance(led, bpy.types.Object):
        if not led.data.materials:
            return led
        material = led.data.materials[0]
        led["bru3d_led_on"] = bool(on)
        if color is None:
            color = led.get("bru3d_led_color", PALETTE["lime_green"])
    if not isinstance(material, bpy.types.Material) or not material.use_nodes:
        return led
    color = color or PALETTE["lime_green"]
    emission = material.node_tree.nodes.get("AMBIENT_EM")
    if emission is None:
        emission = material.node_tree.nodes.get("EMISSION")
    if emission is None:
        return led
    emission.inputs["Color"].default_value = (*hex_to_rgb(color), 1.0)
    emission.inputs["Strength"].default_value = 4.2 if on else 0.04
    if frame is not None:
        emission.inputs["Color"].keyframe_insert("default_value", frame=frame)
        emission.inputs["Strength"].keyframe_insert("default_value", frame=frame)
    material["bru3d_led_on"] = bool(on)
    material["bru3d_led_color"] = color
    return led


# ---------------------------------------------------------------------------
# Screen display
# ---------------------------------------------------------------------------

def build_screen_display(name: str = "Display", width: float = 0.8,
                         height: float = 0.5, loc=(0.0, 0.0, 0.0),
                         mode: str = "monitor", screen_style: str = "graph"):
    """Beveled monitor / TV / smartphone display with a glowing screen.

    ``mode`` is ``"monitor"``, ``"tv"`` or ``"phone"``.  ``screen_style`` is
    one of ``"graph"``, ``"ecg"``, ``"alert"``, ``"video_grid"`` or
    ``"loading"``.
    """
    mode = (mode or "monitor").lower()
    if mode not in {"monitor", "tv", "phone"}:
        raise ValueError("mode must be monitor, tv or phone")
    style = (screen_style or "graph").lower()
    root = _root(f"{name}_Root", loc)
    bezel_mat = _toon(PALETTE["ink"], f"{name}_Bezel_Mat", PALETTE["ink"],
                      0.30)
    stand_mat = _toon(PALETTE["light_slate"], f"{name}_Stand_Mat",
                      PALETTE["light_slate"], 0.36)
    screen_mat = _screen_material(name, style)

    width = max(0.08, float(width))
    height = max(0.08, float(height))
    parts = []
    stand_parts = []
    power_led = None

    if mode in {"monitor", "tv"}:
        depth = 0.075 if mode == "monitor" else 0.095
        bezel = make_box(f"{name}_Bezel", (width + 0.075, depth, height + 0.075),
                         (0.0, 0.0, 0.0), mat=bezel_mat, outline=0.012,
                         bevel=0.022)
        screen = make_box(f"{name}_Screen",
                          (width * 0.92, 0.008, height * 0.88),
                          (0.0, -depth * 0.5 - 0.006, 0.0),
                          mat=screen_mat, outline=None, bevel=0.007)
        parts.extend([bezel, screen])

        neck_h = height * 0.30
        neck = make_box(f"{name}_Stand_Neck", (width * 0.10, 0.07, neck_h),
                        (0.0, 0.012, -height * 0.5 - neck_h * 0.5 - 0.012),
                        mat=stand_mat, outline=0.008, bevel=0.008)
        base_w = width * (0.46 if mode == "monitor" else 0.58)
        base = make_box(f"{name}_Stand_Base", (base_w, 0.22, 0.028),
                        (0.0, 0.012, -height * 0.5 - neck_h - 0.026),
                        mat=stand_mat, outline=0.008, bevel=0.012)
        stand_parts.extend([neck, base])
        if mode == "tv":
            soundbar = make_box(f"{name}_Soundbar", (width * 0.82, 0.06, 0.045),
                                (0.0, -0.03, -height * 0.5 - 0.055),
                                mat=bezel_mat, outline=0.006, bevel=0.008)
            stand_parts.append(soundbar)

        power_led = make_sphere(
            f"{name}_Power_LED", radius=0.009,
            loc=(width * 0.39, -depth * 0.5 - 0.010, -height * 0.42),
            segments=12, rings=6,
            mat=_glow_mat(f"{name}_Power_Mat", PALETTE["lime_green"], 3.0),
            outline=None, smooth=True)
        parts.append(power_led)
    else:  # phone
        depth = 0.035
        bezel = make_box(f"{name}_Bezel", (width, depth, height),
                         (0.0, 0.0, 0.0), mat=bezel_mat, outline=0.009,
                         bevel=0.030)
        screen = make_box(f"{name}_Screen",
                          (width * 0.88, 0.006, height * 0.84),
                          (0.0, -depth * 0.5 - 0.004, 0.0),
                          mat=screen_mat, outline=None, bevel=0.014)
        camera = make_sphere(f"{name}_Camera", radius=0.008,
                             loc=(0.0, -depth * 0.5 - 0.006,
                                  height * 0.44),
                             segments=12, rings=6,
                             mat=bezel_mat, outline=None, smooth=True)
        home_bar = make_box(f"{name}_Home_Bar", (width * 0.26, 0.004, 0.007),
                            (0.0, -depth * 0.5 - 0.004, -height * 0.46),
                            mat=_toon(PALETTE["warm_cream"],
                                      f"{name}_Home_Mat",
                                      PALETTE["warm_cream"], 0.5),
                            outline=None, bevel=0.004)
        parts.extend([bezel, screen, camera, home_bar])

    for obj in parts:
        _parent_local(obj, root)
    for obj in stand_parts:
        _parent_local(obj, root)
    return {"root": root, "screen": screen, "bezel": bezel,
            "stand": stand_parts, "power_led": power_led,
            "mode": mode, "style": style, "width": width, "height": height,
            "loc": Vector(loc)}


# ---------------------------------------------------------------------------
# Gears
# ---------------------------------------------------------------------------

def build_gear(name: str = "Gear", teeth: int = 12, radius: float = 0.4,
               thickness: float = 0.12, loc=(0.0, 0.0, 0.0),
               color=PALETTE["honey_oak"], upright: bool = True):
    """An interlockable toon gear; spins around its local Z axis."""
    teeth = max(6, int(teeth))
    radius = max(0.08, float(radius))
    thickness = max(0.03, float(thickness))
    root = _root(f"{name}_Root", loc)
    if upright:
        root.rotation_mode = "XYZ"
        root.rotation_euler = (math.pi / 2.0, 0.0, 0.0)

    spin = bpy.data.objects.new(f"{name}_Spin", None)
    spin.empty_display_type = "PLAIN_AXES"
    spin.empty_display_size = 0.10
    spin.rotation_mode = "XYZ"
    bpy.context.scene.collection.objects.link(spin)
    _parent_local(spin, root)

    gear_mat = _toon(color, f"{name}_Gear_Mat", PALETTE["honey_oak"], 0.40)
    hub_mat = _toon(PALETTE["ink"], f"{name}_Hub_Mat", PALETTE["ink"], 0.30)
    rim_mat = _toon(PALETTE["warm_cream"], f"{name}_Rim_Mat",
                    PALETTE["warm_cream"], 0.36)

    body = make_cyl(f"{name}_Body", radius=radius * 0.74, depth=thickness,
                    loc=(0.0, 0.0, 0.0), vertices=48, mat=gear_mat,
                    outline=0.008, smooth=True)
    _parent_local(body, spin)

    tooth_len = radius * 0.26
    tooth_width = max(radius * 0.11,
                      2.0 * math.pi * radius / teeth * 0.56)
    tooth_objs = []
    for index in range(teeth):
        angle = 2.0 * math.pi * index / teeth
        x = math.cos(angle) * radius
        y = math.sin(angle) * radius
        tooth = make_box(f"{name}_Tooth_{index:02d}",
                         (tooth_len, tooth_width, thickness * 0.94),
                         (x, y, 0.0), rot=(0.0, 0.0, angle),
                         mat=gear_mat, outline=0.006, bevel=0.006)
        _parent_local(tooth, spin)
        tooth_objs.append(tooth)

    hub = make_cyl(f"{name}_Hub", radius=radius * 0.23,
                   depth=thickness * 1.18, loc=(0.0, 0.0, 0.0),
                   vertices=32, mat=hub_mat, outline=0.006, smooth=True)
    _parent_local(hub, spin)
    ring = make_cyl(f"{name}_Rim", radius=radius * 0.62,
                    depth=thickness * 0.10,
                    loc=(0.0, 0.0, thickness * 0.56), vertices=48,
                    mat=rim_mat, outline=None, smooth=True)
    _parent_local(ring, spin)
    axle = make_cyl(f"{name}_Axle", radius=radius * 0.10,
                    depth=thickness * 1.55, loc=(0.0, 0.0, 0.0),
                    vertices=20, mat=hub_mat, outline=None, smooth=True)
    _parent_local(axle, spin)

    return {"root": root, "spin": spin, "body": body, "teeth": tooth_objs,
            "hub": hub, "rim": ring, "axle": axle, "radius": radius,
            "teeth_count": teeth, "loc": Vector(loc), "upright": upright}


def spin_gear(gear, rpm: float = 30.0, f0: int = 1, f1: int = 120,
              reverse: bool = False):
    """Keyframe smooth, loopable gear rotation (local Z axis)."""
    if isinstance(gear, dict):
        spin = gear.get("spin") or gear.get("root")
    else:
        spin = gear
    if spin is None:
        raise ValueError("spin_gear needs a build_gear dict or spin object")
    if spin.type == "EMPTY" and spin.name.endswith("_Root"):
        child = bpy.data.objects.get(f"{spin.name[:-5]}_Spin")
        if child is not None:
            spin = child
    fps = max(1, int(bpy.context.scene.render.fps))
    duration_s = max(0.0, float(f1 - f0)) / fps
    revolutions = abs(float(rpm)) / 60.0 * duration_s
    angle = 2.0 * math.pi * revolutions * (-1.0 if reverse else 1.0)
    spin.rotation_mode = "XYZ"
    spin.rotation_euler.z = 0.0
    spin.keyframe_insert("rotation_euler", index=2, frame=f0)
    spin.rotation_euler.z = angle
    spin.keyframe_insert("rotation_euler", index=2, frame=f1)
    action = spin.animation_data.action if spin.animation_data else None
    if action is not None:
        for fcurve in action.fcurves:
            if fcurve.data_path.endswith("rotation_euler") and fcurve.array_index == 2:
                for keyframe in fcurve.keyframe_points:
                    keyframe.interpolation = "LINEAR"
                modifier = fcurve.modifiers.new("CYCLES")
                modifier.mode_before = "REPEAT"
                modifier.mode_after = "REPEAT"
    return spin


# ---------------------------------------------------------------------------
# CCTV camera
# ---------------------------------------------------------------------------

def build_cctv_camera(name: str = "CCTV", loc=(0.0, 0.0, 0.0),
                      aim_at=None):
    """Wall-mounted CCTV camera with bracket, housing and red status LED."""
    root = _root(f"{name}_Root", loc)
    mount_mat = _toon(PALETTE["light_slate"], f"{name}_Mount_Mat",
                      PALETTE["light_slate"], 0.36)
    housing_mat = _toon(PALETTE["ink"], f"{name}_Housing_Mat", PALETTE["ink"],
                        0.30)
    lens_mat = _toon("#17324a", f"{name}_Lens_Mat", "#17324a", 0.24)
    glass_mat = _toon("#8fd8e8", f"{name}_Glass_Mat", "#8fd8e8", 0.36,
                      )
    lens_mat["bru3d_lens"] = True

    plate = make_box(f"{name}_Plate", (0.12, 0.035, 0.22),
                     (0.0, -0.12, 0.11), mat=mount_mat,
                     outline=0.008, bevel=0.010)
    arm = make_box(f"{name}_Arm", (0.055, 0.17, 0.055),
                   (0.0, -0.035, 0.19), mat=mount_mat,
                   outline=0.008, bevel=0.010)
    joint = make_sphere(f"{name}_Joint", radius=0.045,
                        loc=(0.0, 0.045, 0.19), segments=20, rings=10,
                        mat=mount_mat, outline=0.007, smooth=True)
    for obj in (plate, arm, joint):
        _parent_local(obj, root)

    head = bpy.data.objects.new(f"{name}_Head", None)
    head.empty_display_type = "PLAIN_AXES"
    head.empty_display_size = 0.08
    head.location = (0.0, 0.045, 0.20)
    head.rotation_mode = "QUATERNION"
    bpy.context.scene.collection.objects.link(head)
    _parent_local(head, root)

    housing = make_box(f"{name}_Housing", (0.20, 0.30, 0.15),
                       (0.0, 0.12, 0.0), mat=housing_mat,
                       outline=0.010, bevel=0.022)
    hood = make_box(f"{name}_Hood", (0.25, 0.36, 0.025),
                    (0.0, 0.12, 0.09), rot=(math.radians(-8.0), 0.0, 0.0),
                    mat=housing_mat, outline=0.008, bevel=0.010)
    rim = make_cyl(f"{name}_Lens_Rim", radius=0.075, depth=0.025,
                   loc=(0.0, 0.285, 0.0),
                   rot=(math.pi / 2.0, 0.0, 0.0), vertices=32,
                   mat=mount_mat, outline=0.005, smooth=True)
    lens = make_cyl(f"{name}_Lens", radius=0.055, depth=0.018,
                    loc=(0.0, 0.303, 0.0),
                    rot=(math.pi / 2.0, 0.0, 0.0), vertices=32,
                    mat=lens_mat, outline=None, smooth=True)
    highlight = make_sphere(f"{name}_Lens_Highlight", radius=0.012,
                            loc=(0.022, 0.313, 0.018),
                            segments=12, rings=6,
                            mat=_glow_mat(f"{name}_Highlight_Mat",
                                          "#e8fbff", 2.0),
                            outline=None, smooth=True)
    status = make_sphere(f"{name}_Status_LED", radius=0.013,
                         loc=(0.085, 0.28, 0.055), segments=14, rings=7,
                         mat=_glow_mat(f"{name}_Status_Mat",
                                       PALETTE["coral_red"], 4.0),
                         outline=None, smooth=True)
    for obj in (housing, hood, rim, lens, highlight, status):
        _parent_local(obj, head)

    if aim_at is not None:
        target = Vector(aim_at)
        origin = Vector(loc) + Vector((0.0, 0.045, 0.20))
        direction = target - origin
        if direction.length > 1e-6:
            head.rotation_quaternion = Vector((0.0, 1.0, 0.0)).rotation_difference(
                direction.normalized())

    return {"root": root, "head": head, "housing": housing, "hood": hood,
            "lens": lens, "rim": rim, "status_led": status, "plate": plate,
            "arm": arm, "joint": joint, "loc": Vector(loc)}


# ---------------------------------------------------------------------------
# PCB board
# ---------------------------------------------------------------------------

def build_pcb_board(name: str = "PCB", size=(1.2, 0.9, 0.04),
                    loc=(0.0, 0.0, 0.0)):
    """Green PCB with copper traces, a microchip, pins and capacitors."""
    width, depth, thickness = (max(0.05, float(v)) for v in size)
    root = _root(f"{name}_Root", loc)
    board_mat = _toon("#2f6b4f", f"{name}_Board_Mat", "#2f6b4f", 0.38)
    copper_mat = _toon("#d9a441", f"{name}_Copper_Mat", "#d9a441", 0.46)
    chip_mat = _toon(PALETTE["ink"], f"{name}_Chip_Mat", PALETTE["ink"], 0.28)
    pin_mat = _toon("#d7dde4", f"{name}_Pin_Mat", "#d7dde4", 0.38)
    cap_mat = _toon("#2d5d8a", f"{name}_Cap_Mat", "#2d5d8a", 0.38)

    board = make_box(f"{name}_Board", (width, depth, thickness),
                     (0.0, 0.0, 0.0), mat=board_mat,
                     outline=0.010, bevel=0.012)
    _parent_local(board, root)

    top_z = thickness * 0.5
    traces = []
    for index in range(10):
        y = -depth * 0.38 + depth * 0.075 * index
        length = width * (0.30 if index % 2 == 0 else 0.52)
        x = -width * 0.26 if index % 2 == 0 else width * 0.04
        trace = make_box(f"{name}_Trace_{index:02d}",
                         (length, 0.016, 0.004),
                         (x, y, top_z + 0.003), mat=copper_mat,
                         outline=None)
        _parent_local(trace, root)
        traces.append(trace)
    for index in range(4):
        x = -width * 0.38 + width * 0.15 * index
        trace = make_box(f"{name}_Trace_V_{index:02d}",
                         (0.014, depth * 0.55, 0.004),
                         (x, depth * 0.02, top_z + 0.004), mat=copper_mat,
                         outline=None)
        _parent_local(trace, root)
        traces.append(trace)

    chip_w = width * 0.18
    chip_d = depth * 0.17
    chip_z = top_z + 0.014
    chip = make_box(f"{name}_Chip", (chip_w, chip_d, 0.026),
                    (0.0, 0.0, chip_z), mat=chip_mat,
                    outline=0.005, bevel=0.006)
    _parent_local(chip, root)

    pins = []
    pin_count = 6
    for side in (-1.0, 1.0):
        for index in range(pin_count):
            offset = -chip_d * 0.38 + chip_d * 0.76 * index / (pin_count - 1)
            pin = make_box(f"{name}_Pin_{'L' if side < 0 else 'R'}_{index}",
                           (0.018, 0.010, 0.008),
                           (side * (chip_w * 0.5 + 0.012), offset,
                            chip_z - 0.006), mat=pin_mat,
                           outline=None, bevel=0.002)
            _parent_local(pin, root)
            pins.append(pin)
    for side in (-1.0, 1.0):
        for index in range(4):
            offset = -chip_w * 0.36 + chip_w * 0.72 * index / 3
            pin = make_box(f"{name}_Pin_{'B' if side < 0 else 'T'}_{index}",
                           (0.010, 0.018, 0.008),
                           (offset, side * (chip_d * 0.5 + 0.012),
                            chip_z - 0.006), mat=pin_mat,
                           outline=None, bevel=0.002)
            _parent_local(pin, root)
            pins.append(pin)

    capacitors = []
    for index, (x, y) in enumerate((
            (-width * 0.31, depth * 0.24), (width * 0.31, depth * 0.24),
            (-width * 0.31, -depth * 0.28), (width * 0.31, -depth * 0.28))):
        cap = make_cyl(f"{name}_Cap_{index}", radius=0.028, depth=0.07,
                       loc=(x, y, top_z + 0.035), vertices=20,
                       mat=cap_mat, outline=0.004, smooth=True)
        _parent_local(cap, root)
        top = make_cyl(f"{name}_Cap_Top_{index}", radius=0.018, depth=0.006,
                       loc=(x, y, top_z + 0.073), vertices=20,
                       mat=pin_mat, outline=None, smooth=True)
        _parent_local(top, root)
        capacitors.append(cap)

    holes = []
    for index, (x, y) in enumerate((
            (-width * 0.44, -depth * 0.42), (width * 0.44, -depth * 0.42),
            (-width * 0.44, depth * 0.42), (width * 0.44, depth * 0.42))):
        hole = make_cyl(f"{name}_Hole_{index}", radius=0.022, depth=0.006,
                        loc=(x, y, top_z + 0.003), vertices=20,
                        mat=chip_mat, outline=None)
        _parent_local(hole, root)
        holes.append(hole)

    return {"root": root, "board": board, "chip": chip, "pins": pins,
            "capacitors": capacitors, "traces": traces, "holes": holes,
            "width": width, "depth": depth, "thickness": thickness,
            "loc": Vector(loc)}
