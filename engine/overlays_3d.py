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
    if alpha < 1.0:
        transparent = nodes.new("ShaderNodeBsdfTransparent")
        transparent.location = (60, -160)
        mix = nodes.new("ShaderNodeMixShader")
        mix.location = (200, 0)
        mix.inputs["Fac"].default_value = float(alpha)
        links.new(transparent.outputs["BSDF"], mix.inputs[1])
        links.new(emission.outputs["Emission"], mix.inputs[2])
        links.new(mix.outputs["Shader"], output.inputs["Surface"])
        for attr, value in (("blend_method", "BLEND"),
                            ("surface_render_method", "DITHERED")):
            if hasattr(mat, attr):
                try:
                    setattr(mat, attr, value)
                except Exception:
                    pass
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
               direction=(0.0, 0.0, -1.0), loc=(0.0, 0.0, 0.0)):
    """A 3D arrow pointing along ``direction`` (default: down)."""
    root = bpy.data.objects.new(f"{name}_Root", None)
    root.location = loc
    bpy.context.scene.collection.objects.link(root)

    direction = Vector(direction)
    if direction.length < 1e-6:
        direction = Vector((0.0, 0.0, -1.0))
    direction.normalize()
    root.rotation_mode = "QUATERNION"
    root.rotation_quaternion = Vector((0.0, 0.0, -1.0)).rotation_difference(direction)

    mat = _emission_mat(f"{name}_Mat", color, strength=1.1)
    shaft_depth = length * 0.68
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=radius,
                                        depth=shaft_depth,
                                        location=(0.0, 0.0, -shaft_depth / 2.0))
    shaft = bpy.context.object
    shaft.name = f"{name}_Shaft"
    shaft.data.materials.append(mat)
    _parent(shaft, root)

    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=radius * 2.4,
                                    radius2=0.0, depth=length * 0.32,
                                    location=(0.0, 0.0, -shaft_depth - length * 0.16))
    tip = bpy.context.object
    tip.name = f"{name}_Tip"
    tip.data.materials.append(mat)
    _parent(tip, root)
    return root


def make_checkmark(name: str = "Checkmark", size: float = 0.4,
                   thickness: float = 0.06,
                   color: str = PALETTE["lime_green"],
                   loc=(0.0, 0.0, 0.0)):
    """A bold 3D check mark in the XY plane."""
    root = bpy.data.objects.new(f"{name}_Root", None)
    root.location = loc
    bpy.context.scene.collection.objects.link(root)
    mat = _emission_mat(f"{name}_Mat", color, strength=1.2)

    strokes = [
        ("Short", (size * 0.42, thickness, thickness * 0.6),
         (-size * 0.22, -size * 0.04, 0.0), math.radians(-48)),
        ("Long", (size * 0.78, thickness, thickness * 0.6),
         (size * 0.10, size * 0.06, 0.0), math.radians(42)),
    ]
    for label, dims, position, angle in strokes:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=position,
                                        rotation=(0.0, 0.0, angle))
        stroke = bpy.context.object
        stroke.name = f"{name}_{label}"
        stroke.scale = dims
        _apply_scale(stroke)
        bevel = stroke.modifiers.new("Bevel", "BEVEL")
        bevel.width = thickness * 0.35
        bevel.segments = 2
        stroke.data.materials.append(mat)
        _parent(stroke, root)
    return root


def make_red_x(name: str = "RedX", size: float = 0.4,
               thickness: float = 0.07, color: str = PALETTE["coral_red"],
               loc=(0.0, 0.0, 0.0)):
    """A bold 3D red X in the XY plane."""
    root = bpy.data.objects.new(f"{name}_Root", None)
    root.location = loc
    bpy.context.scene.collection.objects.link(root)
    mat = _emission_mat(f"{name}_Mat", color, strength=1.2)

    for index, angle in enumerate((math.radians(45), math.radians(-45))):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0),
                                        rotation=(0.0, 0.0, angle))
        stroke = bpy.context.object
        stroke.name = f"{name}_Stroke_{index}"
        stroke.scale = (size, thickness, thickness * 0.6)
        _apply_scale(stroke)
        bevel = stroke.modifiers.new("Bevel", "BEVEL")
        bevel.width = thickness * 0.35
        bevel.segments = 2
        stroke.data.materials.append(mat)
        _parent(stroke, root)
    return root


def make_rewind_badge(name: str = "Rewind", size: float = 0.3,
                      color: str = PALETTE["warm_cream"],
                      loc=(0.0, 0.0, 0.0), bg_pill: bool = True):
    """A ``<<`` rewind glyph, optionally on a dark ink pill."""
    root = bpy.data.objects.new(f"{name}_Root", None)
    root.location = loc
    bpy.context.scene.collection.objects.link(root)
    mat = _emission_mat(f"{name}_Mat", color, strength=1.2)

    if bg_pill:
        pill_mat = _emission_mat(f"{name}_PillMat", PALETTE["ink"],
                                 strength=0.18, alpha=0.96)
        pill = _rounded_card(f"{name}_Pill", size * 1.5, size * 1.05,
                             size * 0.10, pill_mat)
        _parent(pill, root)
        pill.location = (0.0, 0.0, 0.0)

    half = size * 0.34
    for index, offset in enumerate((size * 0.18, -size * 0.18)):
        vertices = [
            (offset, half, 0.0),
            (offset, -half, 0.0),
            (offset - size * 0.42, 0.0, 0.0),
        ]
        mesh = bpy.data.meshes.new(f"{name}_Tri_{index}")
        mesh.from_pydata(vertices, [], [(0, 1, 2)])
        mesh.update()
        tri = bpy.data.objects.new(f"{name}_Tri_{index}", mesh)
        bpy.context.scene.collection.objects.link(tri)
        tri.data.materials.append(mat)
        solidify = tri.modifiers.new("Thickness", "SOLIDIFY")
        solidify.thickness = size * 0.10
        _parent(tri, root)
        tri.location = (0.0, 0.0, size * 0.10)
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
