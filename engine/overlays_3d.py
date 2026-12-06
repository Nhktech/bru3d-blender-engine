"""@bru3D 3D overlays — crisp, camera-facing labels and diagram glyphs.

Everything is real geometry (no external font/image dependencies).  Callouts
are mounted on a dark ink pill and use a ``COPY_ROTATION`` constraint toward
the camera, so text stays readable against any sky or background.
"""

from __future__ import annotations

import math

import bpy
from mathutils import Matrix, Vector

from .materials import PALETTE, make_toon_mat
from .scene_core import hex_to_rgb


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _emission_mat(name: str, color: str, strength: float = 1.2,
                  alpha: float = 1.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*hex_to_rgb(color), alpha)
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (320, 0)
    emission = nodes.new("ShaderNodeEmission")
    emission.location = (60, 0)
    emission.inputs["Color"].default_value = (*hex_to_rgb(color), 1.0)
    emission.inputs["Strength"].default_value = strength
    if alpha < 0.99:
        transparent = nodes.new("ShaderNodeBsdfTransparent")
        transparent.location = (60, -260)
        mix = nodes.new("ShaderNodeMixShader")
        mix.location = (200, 0)
        mix.inputs["Fac"].default_value = float(alpha)
        links.new(transparent.outputs["BSDF"], mix.inputs[1])
        links.new(emission.outputs["Emission"], mix.inputs[2])

        # Shadow rays see only the transparent BSDF: translucent overlays
        # (sensor cones, callout pills, UI cards) never leave shadow speckles.
        light_path = nodes.new("ShaderNodeLightPath")
        light_path.location = (200, -300)
        shadow_mix = nodes.new("ShaderNodeMixShader")
        shadow_mix.name = "SHADOW_ALPHA_MIX"
        shadow_mix.location = (360, 0)
        links.new(light_path.outputs["Is Shadow Ray"], shadow_mix.inputs["Fac"])
        links.new(mix.outputs["Shader"], shadow_mix.inputs[1])
        links.new(transparent.outputs["BSDF"], shadow_mix.inputs[2])
        links.new(shadow_mix.outputs["Shader"], output.inputs["Surface"])
        for attr, value in (("blend_method", "BLEND"),
                            ("surface_render_method", "DITHERED")):
            if hasattr(mat, attr):
                try:
                    setattr(mat, attr, value)
                except Exception:
                    pass
        mat["bru3d_shadowless_alpha"] = True
    else:
        links.new(emission.outputs["Emission"], output.inputs["Surface"])
    return mat


def _activate(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    return obj


def _apply_scale(obj):
    _activate(obj)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return obj


def _parent(child, parent):
    child.parent = parent
    child.matrix_parent_inverse = Matrix.Identity(4)
    return child


def _key_hide(obj, frame, hidden):
    obj.hide_render = hidden
    obj.keyframe_insert("hide_render", frame=frame)
    if obj.animation_data and obj.animation_data.action:
        for fcurve in obj.animation_data.action.fcurves:
            if "hide_render" in fcurve.data_path:
                for keyframe in fcurve.keyframe_points:
                    keyframe.interpolation = "CONSTANT"


def _rounded_card(name: str, width: float, height: float, depth: float,
                  material) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0))
    card = bpy.context.object
    card.name = name
    card.scale = (width, height, depth)
    _apply_scale(card)
    bevel = card.modifiers.new("BRU3D_PillBevel", "BEVEL")
    bevel.width = min(height * 0.48, 0.08)
    bevel.segments = 6
    bevel.limit_method = "NONE"
    card.data.materials.append(material)
    return card


def billboard(obj, camera, name: str = "BRU3D_Billboard"):
    """Constrain ``obj`` to copy the camera rotation (always readable)."""
    constraint = obj.constraints.new("COPY_ROTATION")
    constraint.name = name
    constraint.target = camera
    constraint.owner_space = "WORLD"
    constraint.target_space = "WORLD"
    return constraint


def _upright_billboard(root, camera):
    """Billboard a glyph built in the X-Z plane so it faces ``camera``.

    A glyph in the X-Z plane has a ``-Y`` front normal and a ``+Z`` up axis.
    A raw ``COPY_ROTATION`` on the glyph would map ``-Y`` to camera-down, so
    we first put the glyph under a camera-facing empty and apply a local
    ``-90 deg X`` correction *after* the camera rotation.  That maps the
    glyph normal to camera-forward (toward the viewer) and its up axis to
    camera-up, so the badge stays upright at any camera azimuth.
    """
    if camera is None:
        return None
    facing = bpy.data.objects.new(f"{root.name}_Facing", None)
    facing.empty_display_type = "PLAIN_AXES"
    facing.empty_display_size = 0.10
    facing.location = root.location.copy()
    facing.rotation_mode = "XYZ"
    bpy.context.scene.collection.objects.link(facing)
    billboard(facing, camera)

    _parent(root, facing)
    root.location = (0.0, 0.0, 0.0)
    root.rotation_mode = "XYZ"
    root.rotation_euler = (-math.pi / 2.0, 0.0, 0.0)
    root["bru3d_upright_billboard"] = facing.name
    return facing


def _rounded_card_xz(name: str, width: float, height: float, depth: float,
                     material) -> bpy.types.Object:
    """True capsule / pill shape in the X-Z plane, facing ``-Y``."""
    radius = min(width * 0.5, height * 0.5)
    centre_dx = max(0.0, width * 0.5 - radius)
    steps = 14
    points = []
    # Right cap, bottom to top.
    for index in range(steps + 1):
        angle = math.radians(-90.0 + 180.0 * index / steps)
        points.append((centre_dx + math.cos(angle) * radius,
                       math.sin(angle) * radius))
    # Left cap, top to bottom.
    for index in range(steps + 1):
        angle = math.radians(90.0 + 180.0 * index / steps)
        points.append((-centre_dx + math.cos(angle) * radius,
                       math.sin(angle) * radius))

    vertices = [(x, 0.0, z) for x, z in points]
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(vertices, [], [tuple(range(len(vertices)))])
    mesh.update()
    card = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(card)
    card.data.materials.append(material)
    solidify = card.modifiers.new("BRU3D_PillDepth", "SOLIDIFY")
    solidify.thickness = float(depth)
    solidify.offset = 0.0
    bevel = card.modifiers.new("BRU3D_PillBevel", "BEVEL")
    bevel.width = min(depth * 0.22, radius * 0.12)
    bevel.segments = 3
    bevel.limit_method = "ANGLE"
    return card


def _bar_xz(name: str, length: float, thickness: float, y: float,
            centre, angle_y: float, material) -> bpy.types.Object:
    """A beveled bar lying in the X-Z plane (long axis local X)."""
    bpy.ops.mesh.primitive_cube_add(
        size=1.0, location=(centre[0], y, centre[1]),
        rotation=(0.0, float(angle_y), 0.0))
    bar = bpy.context.object
    bar.name = name
    bar.scale = (length, thickness, thickness)
    _apply_scale(bar)
    bevel = bar.modifiers.new("BRU3D_BarBevel", "BEVEL")
    bevel.width = thickness * 0.32
    bevel.segments = 2
    bar.data.materials.append(material)
    return bar


def _triangle_xz(name: str, points, y: float, depth: float,
                 material) -> bpy.types.Object:
    """A thin triangular glyph in the X-Z plane with a ``-Y`` front face."""
    vertices = [(x, y, z) for x, z in points]
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(vertices, [], [(0, 1, 2)])
    mesh.update()
    tri = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(tri)
    tri.data.materials.append(material)
    solidify = tri.modifiers.new("BRU3D_TriDepth", "SOLIDIFY")
    solidify.thickness = float(depth)
    solidify.offset = 0.0
    return tri


# ---------------------------------------------------------------------------
# Callout pill
# ---------------------------------------------------------------------------

def make_callout(name: str, text: str, loc, cam, f0: int, f1: int,
                 color: str = PALETTE["warm_cream"], bg_pill: bool = True,
                 text_size: float = 0.14, max_width: float = 2.2,
                 padding=(0.10, 0.06), float_amount: float = 0.025):
    """A crisp 3D floating label that always faces the camera.

    ``loc`` is the world-space centre of the callout.  The label pops in at
    ``f0`` and out at ``f1``.  Returns a dict with ``root``, ``text`` and
    ``pill``.
    """
    root = bpy.data.objects.new(f"{name}_Root", None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.12
    root.location = loc
    bpy.context.scene.collection.objects.link(root)
    billboard(root, cam)

    curve = bpy.data.curves.new(f"{name}_TextCurve", type="FONT")
    curve.body = text
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = float(text_size)
    curve.extrude = 0.003
    curve.resolution_u = 6
    text_obj = bpy.data.objects.new(f"{name}_Text", curve)
    bpy.context.scene.collection.objects.link(text_obj)

    _activate(text_obj)
    bpy.ops.object.convert(target="MESH")
    text_obj = bpy.context.object
    text_obj.name = f"{name}_Text"

    if text_obj.dimensions.x > max_width and text_obj.dimensions.x > 1e-6:
        factor = max_width / text_obj.dimensions.x
        text_obj.scale = (factor, factor, factor)
        _apply_scale(text_obj)

    text_mat = _emission_mat(f"{name}_TextMat", color, strength=1.35)
    text_obj.data.materials.clear()
    text_obj.data.materials.append(text_mat)

    width = text_obj.dimensions.x + padding[0] * 2.0
    height = text_obj.dimensions.y + padding[1] * 2.0
    depth = 0.025

    pill = None
    if bg_pill:
        pill_mat = _emission_mat(f"{name}_PillMat", PALETTE["ink"],
                                 strength=0.18, alpha=0.96)
        pill = _rounded_card(f"{name}_Pill", width, height, depth, pill_mat)
        _parent(pill, root)
        pill.location = (0.0, 0.0, 0.0)
        _key_hide(pill, max(0, f0 - 1), True)
        _key_hide(pill, f0, False)
        _key_hide(pill, f1, False)
        _key_hide(pill, f1 + 1, True)

    _parent(text_obj, root)
    text_obj.location = (0.0, 0.0, depth * 0.5 + 0.004)
    _key_hide(text_obj, max(0, f0 - 1), True)
    _key_hide(text_obj, f0, False)
    _key_hide(text_obj, f1, False)
    _key_hide(text_obj, f1 + 1, True)

    # Pop in / out and a gentle float.
    base = Vector(loc)
    duration = max(1, f1 - f0)
    root.scale = (0.001, 0.001, 0.001)
    root.keyframe_insert("scale", frame=f0)
    root.scale = (1.0, 1.0, 1.0)
    root.keyframe_insert("scale", frame=f0 + min(7, duration))
    root.location = base
    root.keyframe_insert("location", frame=f0)
    root.location = base + Vector((0.0, 0.0, float_amount))
    root.keyframe_insert("location", frame=f0 + duration // 2)
    root.location = base
    root.keyframe_insert("location", frame=f1)
    root.scale = (0.001, 0.001, 0.001)
    root.keyframe_insert("scale", frame=f1)

    if root.animation_data and root.animation_data.action:
        for fcurve in root.animation_data.action.fcurves:
            for keyframe in fcurve.keyframe_points:
                keyframe.interpolation = "BEZIER"

    return {"root": root, "text": text_obj, "pill": pill,
            "width": width, "height": height}


# ---------------------------------------------------------------------------
# Glyphs
# ---------------------------------------------------------------------------

def make_arrow(name: str = "Arrow", length: float = 0.5,
               radius: float = 0.035, color: str = PALETTE["amber_gold"],
               direction=(0.0, 0.0, -1.0), loc=(0.0, 0.0, 0.0),
               cam=None):
    """A 3D arrow pointing along ``direction`` (default: down).

    With ``cam`` the arrow is rebuilt as an upright glyph in the X-Z plane
    and billboarded so its direction remains readable from any camera.
    """
    root = bpy.data.objects.new(f"{name}_Root", None)
    root.location = loc
    bpy.context.scene.collection.objects.link(root)
    mat = _emission_mat(f"{name}_Mat", color, strength=1.1)

    if cam is None:
        direction = Vector(direction)
        if direction.length < 1e-6:
            direction = Vector((0.0, 0.0, -1.0))
        direction.normalize()
        root.rotation_mode = "QUATERNION"
        root.rotation_quaternion = Vector((0.0, 0.0, -1.0)).rotation_difference(direction)

        shaft_depth = length * 0.68
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=12, radius=radius, depth=shaft_depth,
            location=(0.0, 0.0, -shaft_depth / 2.0))
        shaft = bpy.context.object
        shaft.name = f"{name}_Shaft"
        shaft.data.materials.append(mat)
        _parent(shaft, root)

        bpy.ops.mesh.primitive_cone_add(
            vertices=16, radius1=radius * 2.4, radius2=0.0,
            depth=length * 0.32,
            location=(0.0, 0.0, -shaft_depth - length * 0.16))
        tip = bpy.context.object
        tip.name = f"{name}_Tip"
        tip.data.materials.append(mat)
        _parent(tip, root)
    else:
        # Project onto the glyph plane (X-Z) and keep the arrow upright.
        d = Vector(direction)
        d = Vector((d.x, 0.0, d.z))
        if d.length < 1e-6:
            d = Vector((0.0, 0.0, -1.0))
        d.normalize()
        angle_y = math.atan2(-d.z, d.x)
        shaft_len = length * 0.68
        shaft_centre = d * (shaft_len * 0.5)
        shaft = _bar_xz(f"{name}_Shaft", shaft_len, radius * 2.0, 0.0,
                        (shaft_centre.x, shaft_centre.z), angle_y, mat)
        _parent(shaft, root)

        perp = Vector((-d.z, 0.0, d.x)).normalized()
        base_centre = d * shaft_len
        tip_length = length * 0.32
        half_width = radius * 2.4
        base_right = base_centre + perp * half_width
        base_left = base_centre - perp * half_width
        tip = d * (shaft_len + tip_length)
        tri = _triangle_xz(
            f"{name}_Tip",
            [(base_right.x, base_right.z),
             (base_left.x, base_left.z),
             (tip.x, tip.z)],
            0.0, radius * 0.75, mat)
        _parent(tri, root)
        _upright_billboard(root, cam)
    return root


def make_checkmark(name: str = "Checkmark", size: float = 0.4,
                   thickness: float = 0.06,
                   color: str = PALETTE["lime_green"],
                   loc=(0.0, 0.0, 0.0), cam=None):
    """A bold check mark built upright in the X-Z plane, facing ``-Y``."""
    root = bpy.data.objects.new(f"{name}_Root", None)
    root.location = loc
    bpy.context.scene.collection.objects.link(root)
    mat = _emission_mat(f"{name}_Mat", color, strength=1.2)

    # Short descending stroke and long ascending stroke meet at the vertex.
    strokes = (
        ("Short", size * 0.44, (-size * 0.31, -size * 0.12),
         math.radians(52.0)),
        ("Long", size * 0.80, (size * 0.12, -size * 0.05),
         math.radians(-38.0)),
    )
    for label, length, centre, angle_y in strokes:
        stroke = _bar_xz(f"{name}_{label}", length, thickness, 0.0,
                         centre, angle_y, mat)
        _parent(stroke, root)

    _upright_billboard(root, cam)
    return root


def make_red_x(name: str = "RedX", size: float = 0.4,
               thickness: float = 0.07, color: str = PALETTE["coral_red"],
               loc=(0.0, 0.0, 0.0), cam=None):
    """A bold red X built upright in the X-Z plane, facing ``-Y``."""
    root = bpy.data.objects.new(f"{name}_Root", None)
    root.location = loc
    bpy.context.scene.collection.objects.link(root)
    mat = _emission_mat(f"{name}_Mat", color, strength=1.2)

    for index, angle in enumerate((45.0, -45.0)):
        stroke = _bar_xz(f"{name}_Stroke_{index}", size, thickness, 0.0,
                         (0.0, 0.0), math.radians(angle), mat)
        _parent(stroke, root)

    _upright_billboard(root, cam)
    return root


def make_rewind_badge(name: str = "Rewind", size: float = 0.3,
                      color: str = PALETTE["warm_cream"],
                      loc=(0.0, 0.0, 0.0), bg_pill: bool = True,
                      cam=None):
    """A ``<<`` rewind glyph, upright in X-Z and optionally on a dark pill."""
    root = bpy.data.objects.new(f"{name}_Root", None)
    root.location = loc
    bpy.context.scene.collection.objects.link(root)
    mat = _emission_mat(f"{name}_Mat", color, strength=1.2)

    if bg_pill:
        pill_mat = _emission_mat(f"{name}_PillMat", PALETTE["ink"],
                                 strength=0.18, alpha=0.96)
        pill = _rounded_card_xz(f"{name}_Pill", size * 1.5, size * 1.05,
                                size * 0.10, pill_mat)
        _parent(pill, root)
        pill.location = (0.0, 0.0, 0.0)

    half = size * 0.34
    front_y = -size * 0.062
    for index, offset in enumerate((size * 0.18, -size * 0.18)):
        tri = _triangle_xz(
            f"{name}_Tri_{index}",
            [(offset, half),
             (offset - size * 0.42, 0.0),
             (offset, -half)],
            front_y, size * 0.02, mat)
        _parent(tri, root)

    _upright_billboard(root, cam)
    return root


def make_sensor_cone(name: str = "SensorCone", length: float = 2.0,
                     radius: float = 0.6, color: str = PALETTE["cyan"],
                     alpha: float = 0.18, loc=(0.0, 0.0, 0.0),
                     direction=(0.0, 1.0, 0.0)):
    """A translucent sensor / field-of-view cone."""
    root = bpy.data.objects.new(f"{name}_Root", None)
    root.location = loc
    bpy.context.scene.collection.objects.link(root)

    direction = Vector(direction)
    if direction.length < 1e-6:
        direction = Vector((0.0, 1.0, 0.0))
    direction.normalize()
    root.rotation_mode = "QUATERNION"
    root.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(direction)

    mat = _emission_mat(f"{name}_Mat", color, strength=0.6, alpha=alpha)
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=radius, radius2=0.0,
                                    depth=length,
                                    location=(0.0, 0.0, length / 2.0))
    cone = bpy.context.object
    cone.name = name
    cone.data.materials.append(mat)
    _parent(cone, root)
    return root


def make_pulse_ring(name: str = "PulseRing", radius: float = 0.3,
                    color: str = PALETTE["cyan"], f0: int = 1, f1: int = 30,
                    loc=(0.0, 0.0, 0.0)):
    """A torus that pulses outward on a loop."""
    bpy.ops.mesh.primitive_torus_add(major_radius=radius,
                                     minor_radius=radius * 0.07,
                                     major_segments=40, minor_segments=10,
                                     location=loc)
    ring = bpy.context.object
    ring.name = name
    mat = _emission_mat(f"{name}_Mat", color, strength=1.0)
    ring.data.materials.append(mat)

    mid = int(round((f0 + f1) / 2))
    for frame, factor in ((f0, 0.6), (mid, 1.5), (f1, 0.6)):
        ring.scale = (factor, factor, factor)
        ring.keyframe_insert("scale", frame=frame)
    if ring.animation_data and ring.animation_data.action:
        for fcurve in ring.animation_data.action.fcurves:
            modifier = fcurve.modifiers.new("CYCLES")
            modifier.mode_before = "REPEAT"
            modifier.mode_after = "REPEAT"
    return ring
