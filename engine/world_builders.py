"""@bru3D world builders — human-anchored (1 unit = 1 metre) set pieces.

Every primitive applies its scale *before* outlines are attached, so the
Solidify thickness stays physically correct.  Builders return plain Blender
objects / dicts that can be animated with the helpers at the bottom of the
module.
"""

from __future__ import annotations

import math
import random

import bpy
from mathutils import Vector

from .materials import (
    PALETTE,
    add_outline,
    make_rim_outline_mat,
    make_toon_mat,
)
from .scene_core import hex_to_rgb


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------

def _activate(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    return obj


def _apply_scale(obj):
    _activate(obj)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return obj


def _assign(obj, mat):
    if mat is None:
        return obj
    if isinstance(mat, str):
        mat = make_toon_mat(f"{obj.name}_Mat", mat)
    if len(obj.data.materials) == 0:
        obj.data.materials.append(mat)
    else:
        obj.data.materials[0] = mat
    return obj


def _finish(obj, mat, outline, bevel=0.0, smooth=False):
    _assign(obj, mat)
    if smooth and obj.type == "MESH":
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
    if bevel and bevel > 0.0:
        modifier = obj.modifiers.new("BRU3D_Bevel", "BEVEL")
        modifier.width = float(bevel)
        modifier.segments = 1
        modifier.limit_method = "ANGLE"
        modifier.angle_limit = math.radians(40.0)
    if outline:
        add_outline(obj, thickness=outline, bevel=False)
    return obj


def _key_scale(obj, frame, scale, interpolation="BEZIER"):
    obj.scale = scale
    obj.keyframe_insert("scale", frame=frame)
    _set_key_interpolation(obj, "scale", interpolation)


def _set_key_interpolation(obj, data_path, interpolation):
    data = obj.animation_data
    if data is None or data.action is None:
        return
    for fcurve in data.action.fcurves:
        if data_path in fcurve.data_path:
            for keyframe in fcurve.keyframe_points:
                keyframe.interpolation = interpolation


def _collection(name: str):
    collection = bpy.data.collections.get(name)
    if collection is None:
        collection = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(collection)
    return collection


# ---------------------------------------------------------------------------
# Primitives
# ---------------------------------------------------------------------------

def make_box(name: str, size=(1.0, 1.0, 1.0), loc=(0.0, 0.0, 0.0),
             rot=(0.0, 0.0, 0.0), mat=None, bevel: float = 0.0,
             outline: float | None = 0.02):
    """Axis-aligned box; scale is applied before the outline stack."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    obj.scale = size
    _apply_scale(obj)
    return _finish(obj, mat, outline, bevel=bevel)


def make_cyl(name: str, radius: float = 0.1, depth: float = 1.0,
             loc=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0), vertices: int = 24,
             mat=None, outline: float | None = 0.015, smooth: bool = False):
    """Cylinder with applied scale and optional ink outline."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius,
                                        depth=depth, end_fill_type="NGON",
                                        location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    obj.scale = (1.0, 1.0, 1.0)
    _apply_scale(obj)
    return _finish(obj, mat, outline, smooth=smooth)


def make_sphere(name: str, radius: float = 0.5, loc=(0.0, 0.0, 0.0),
                scale=(1.0, 1.0, 1.0), segments: int = 24, rings: int = 12,
                mat=None, outline: float | None = 0.015, smooth: bool = True):
    """UV sphere with applied scale, ready for toon shading."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings,
                                         radius=radius, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    _apply_scale(obj)
    return _finish(obj, mat, outline, smooth=smooth)


def make_cone(name: str, radius1: float = 0.3, radius2: float = 0.0,
              depth: float = 1.0, loc=(0.0, 0.0, 0.0),
              rot=(0.0, 0.0, 0.0), vertices: int = 24, mat=None,
              outline: float | None = 0.015, smooth: bool = False):
    """Cone / tapered cylinder with applied scale and outline."""
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius1,
                                    radius2=radius2, depth=depth,
                                    end_fill_type="NGON",
                                    location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    _apply_scale(obj)
    return _finish(obj, mat, outline, smooth=smooth)


# ---------------------------------------------------------------------------
# Cutaway room
# ---------------------------------------------------------------------------

def build_cutaway_room(width: float = 4.0, depth: float = 3.5,
                       height: float = 2.6, wall_thickness: float = 0.16,
                       floor_pattern: str = "tiles",
                       wall_color: str = PALETTE["warm_cream"]):
    """Two full walls + two cutaway half-walls, trim and patterned floor.

    The camera can swoop cleanly over the front/right half walls while the
    back and left walls still block the world background.
    """
    collection = _collection("BRU3D_CutawayRoom")
    wall_mat = make_toon_mat("Room_Wall", wall_color, ambient=0.42, pattern="tiles")
    floor_mat = make_toon_mat("Room_Floor", PALETTE["light_slate"],
                              ambient=0.45, pattern=floor_pattern)
    trim_mat = make_toon_mat("Room_Trim", PALETTE["honey_oak"], ambient=0.35,
                             pattern="wood")

    floor = make_box("Room_Floor", (width, depth, 0.14),
                     (0.0, 0.0, -0.07), mat=floor_mat, outline=0.018)

    back_wall = make_box("Room_Wall_Back", (width, wall_thickness, height),
                         (0.0, depth / 2.0, height / 2.0),
                         mat=wall_mat, outline=0.02)
    left_wall = make_box("Room_Wall_Left", (wall_thickness, depth, height),
                         (-width / 2.0, 0.0, height / 2.0),
                         mat=wall_mat, outline=0.02)

    half_height = height * 0.42
    front_half = make_box("Room_Wall_Front_Half",
                          (width, wall_thickness, half_height),
                          (0.0, -depth / 2.0, half_height / 2.0),
                          mat=wall_mat, outline=0.02)
    right_half = make_box("Room_Wall_Right_Half",
                          (wall_thickness, depth, half_height),
                          (width / 2.0, 0.0, half_height / 2.0),
                          mat=wall_mat, outline=0.02)

    baseboards = []
    trim_depth = wall_thickness + 0.035
    trim_height = 0.14
    baseboards.append(make_box(
        "Room_Baseboard_Back", (width, trim_depth, trim_height),
        (0.0, depth / 2.0 - wall_thickness / 2.0, trim_height / 2.0),
        mat=trim_mat, outline=0.01))
    baseboards.append(make_box(
        "Room_Baseboard_Left", (trim_depth, depth, trim_height),
        (-width / 2.0 + wall_thickness / 2.0, 0.0, trim_height / 2.0),
        mat=trim_mat, outline=0.01))

    walls = [back_wall, left_wall, front_half, right_half]
    for obj in [floor, *walls, *baseboards]:
        for coll in list(obj.users_collection):
            coll.objects.unlink(obj)
        collection.objects.link(obj)

    return {
        "floor": floor,
        "walls": walls,
        "full_walls": [back_wall, left_wall],
        "cutaway_walls": [front_half, right_half],
        "baseboards": baseboards,
        "width": width,
        "depth": depth,
        "height": height,
        "wall_thickness": wall_thickness,
        "collection": collection,
    }


# ---------------------------------------------------------------------------
# Pipes and cables
# ---------------------------------------------------------------------------

def _curve_from_points(name: str, points, radius: float, mat):
    curve = bpy.data.curves.new(f"{name}_Curve", type="CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 12
    curve.bevel_depth = float(radius)
    curve.bevel_resolution = 4
    curve.fill_mode = "FULL"
    curve.use_fill_caps = True
    try:
        curve.bevel_factor_mapping_start = "RESOLUTION"
        curve.bevel_factor_mapping_end = "RESOLUTION"
    except Exception:
        pass

    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for bezier_point, co in zip(spline.bezier_points, points):
        bezier_point.co = tuple(co)
        bezier_point.handle_left_type = "AUTO"
        bezier_point.handle_right_type = "AUTO"

    obj = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(obj)
    if mat is not None:
        if isinstance(mat, str):
            mat = make_toon_mat(f"{name}_Mat", mat)
        curve.materials.append(mat)
    return obj


def build_pipe_or_cable(name: str, points, radius: float = 0.025,
                        mat=None, outline: float = 0.008):
    """Bezier tube whose ``bevel_factor_end`` can grow live.

    Returns the main curve object.  When ``outline`` > 0 a slightly larger
    rim-ink tube is created as ``<name>_Outline`` and animated in lockstep.
    """
    if len(points) < 2:
        raise ValueError("build_pipe_or_cable needs at least two points")
    if mat is None:
        mat = make_toon_mat(f"{name}_Mat", PALETTE["terracotta"], ambient=0.4)

    cable = _curve_from_points(name, points, radius, mat)
    cable["bru3d_cable"] = True
    cable["bru3d_radius"] = float(radius)

    if outline and outline > 0.0:
        rim = make_rim_outline_mat()
        shell = _curve_from_points(f"{name}_Outline", points,
                                   radius + float(outline), rim)
        shell["bru3d_cable_outline"] = name
        cable["bru3d_outline_name"] = shell.name
    return cable


def animate_curve_reveal(curve_obj, f_start: int, f_end: int):
    """Animate ``bevel_factor_end`` 0.0 -> 1.0 for live cable growth."""
    targets = [curve_obj]
    outline_name = curve_obj.get("bru3d_outline_name")
    if outline_name:
        outline = bpy.data.objects.get(outline_name)
        if outline is not None:
            targets.append(outline)

    for obj in targets:
        curve = obj.data
        curve.bevel_factor_end = 0.0
        curve.keyframe_insert("bevel_factor_end", frame=f_start)
        curve.bevel_factor_end = 1.0
        curve.keyframe_insert("bevel_factor_end", frame=f_end)
        if obj.animation_data and obj.animation_data.action:
            for fcurve in obj.animation_data.action.fcurves:
                for keyframe in fcurve.keyframe_points:
                    keyframe.interpolation = "BEZIER"
    return curve_obj


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------

def build_environment_ground(size: float = 40.0, road: bool = True,
                             grass_tufts: bool = True):
    """Outdoor ground plane, optional asphalt road and scattered grass."""
    collection = _collection("BRU3D_Environment")
    ground_mat = make_toon_mat("Env_Ground", PALETTE["sage_green"],
                               ambient=0.42, pattern="soil_grass")
    ground = make_box("Env_Ground", (size, size, 0.2), (0.0, 0.0, -0.1),
                      mat=ground_mat, outline=0.02)

    objects = {"ground": ground, "road": None, "tufts": []}

    if road:
        asphalt = make_toon_mat("Env_Asphalt", "#4a4f55", ambient=0.48,
                                pattern="tiles")
        road_obj = make_box("Env_Road", (size * 0.22, size, 0.05),
                            (0.0, 0.0, 0.015), mat=asphalt, outline=0.012)
        objects["road"] = road_obj

        dash_mat = make_toon_mat("Env_RoadDash", PALETTE["warm_cream"],
                                 ambient=0.35)
        dashes = []
        y = -size / 2.0 + 2.0
        while y < size / 2.0 - 1.0:
            dash = make_box(f"Env_Dash_{len(dashes):02d}", (0.09, 1.4, 0.02),
                            (0.0, y, 0.05), mat=dash_mat, outline=None)
            dashes.append(dash)
            y += 4.0
        objects["dashes"] = dashes

        sidewalk_mat = make_toon_mat("Env_Sidewalk", PALETTE["light_slate"],
                                     ambient=0.44, pattern="tiles")
        objects["sidewalks"] = [
            make_box("Env_Sidewalk_L", (size * 0.05, size, 0.09),
                     (-size * 0.135, 0.0, 0.045), mat=sidewalk_mat, outline=0.012),
            make_box("Env_Sidewalk_R", (size * 0.05, size, 0.09),
                     (size * 0.135, 0.0, 0.045), mat=sidewalk_mat, outline=0.012),
        ]

    if grass_tufts:
        rng = random.Random(7)
        tuft_mat = make_toon_mat("Env_Tuft", PALETTE["foliage"], ambient=0.35)
        half = size * 0.46
        for index in range(48):
            x = rng.uniform(-half, half)
            y = rng.uniform(-half, half)
            if road and abs(x) < size * 0.16:
                continue
            height = rng.uniform(0.08, 0.22)
            tuft = make_cone(f"Env_Tuft_{index:02d}", radius1=0.055,
                             radius2=0.0, depth=height,
                             loc=(x, y, height / 2.0), vertices=6,
                             mat=tuft_mat, outline=None)
            objects["tufts"].append(tuft)

    for obj in [value for value in objects.values() if isinstance(value, bpy.types.Object)]:
        for coll in list(obj.users_collection):
            coll.objects.unlink(obj)
        collection.objects.link(obj)
    for key in ("tufts", "dashes", "sidewalks"):
        for obj in objects.get(key, []):
            for coll in list(obj.users_collection):
                coll.objects.unlink(obj)
            collection.objects.link(obj)
    return objects


def build_stylized_tree(loc=(0.0, 0.0, 0.0), scale: float = 1.0):
    """Low-poly toon tree with a honey-oak trunk and layered foliage."""
    base = Vector(loc)
    collection = _collection("BRU3D_Environment")
    trunk_mat = make_toon_mat("Tree_Trunk", PALETTE["honey_oak"],
                              ambient=0.35, pattern="wood")
    leaf_mat = make_toon_mat("Tree_Leaves", PALETTE["foliage"], ambient=0.40)
    leaf_light = make_toon_mat("Tree_Leaves_Light", PALETTE["sage_green"],
                               ambient=0.42)

    trunk = make_cyl("Tree_Trunk", radius=0.14 * scale, depth=1.25 * scale,
                     loc=(base.x, base.y, base.z + 0.625 * scale),
                     vertices=12, mat=trunk_mat, outline=0.02 * scale,
                     smooth=True)
    blobs = []
    offsets = [
        ((0.0, 0.0, 1.55), 0.62, leaf_mat),
        ((0.34, 0.08, 1.34), 0.42, leaf_light),
        ((-0.30, -0.06, 1.42), 0.40, leaf_light),
        ((0.02, 0.30, 1.38), 0.36, leaf_mat),
    ]
    for index, (offset, radius, material) in enumerate(offsets):
        blob = make_sphere(
            f"Tree_Foliage_{index}", radius=radius * scale,
            loc=(base.x + offset[0] * scale, base.y + offset[1] * scale,
                 base.z + offset[2] * scale),
            scale=(1.0, 1.0, 0.9), segments=16, rings=10,
            mat=material, outline=0.018 * scale,
        )
        blobs.append(blob)

    parts = [trunk, *blobs]
    for obj in parts:
        for coll in list(obj.users_collection):
            coll.objects.unlink(obj)
        collection.objects.link(obj)
    return {"trunk": trunk, "foliage": blobs, "parts": parts}


# ---------------------------------------------------------------------------
# Rain
# ---------------------------------------------------------------------------

def _normalise_bounds(bounds):
    if isinstance(bounds, dict):
        return (bounds.get("min_x", -8.0), bounds.get("max_x", 8.0),
                bounds.get("min_y", -8.0), bounds.get("max_y", 8.0),
                bounds.get("min_z", 0.0), bounds.get("max_z", 8.0))
    values = tuple(bounds)
    if len(values) != 6:
        raise ValueError("bounds must be (min_x, max_x, min_y, max_y, min_z, max_z)")
    return values


def build_rain_system(bounds, count: int = 40, f_start: int = 1,
                      f_end: int = 120, speed: float = 7.0):
    """One joined rain mesh, hidden at 0.001 scale outside active frames."""
    min_x, max_x, min_y, max_y, min_z, max_z = _normalise_bounds(bounds)
    count = max(1, int(count))
    rng = random.Random(21)
    rain_mat = make_toon_mat("Rain_Drop", PALETTE["cyan"], ambient=0.55,
                             alpha=0.62)
    drops = []
    for index in range(count):
        x = rng.uniform(min_x, max_x)
        y = rng.uniform(min_y, max_y)
        z = rng.uniform(min_z, max_z)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, y, z))
        drop = bpy.context.object
        drop.name = f"RainDrop_{index:03d}"
        drop.scale = (0.008, 0.008, rng.uniform(0.12, 0.26))
        _apply_scale(drop)
        drops.append(drop)

    _activate(drops[0])
    for drop in drops:
        drop.select_set(True)
    bpy.context.view_layer.objects.active = drops[0]
    bpy.ops.object.join()
    rain = bpy.context.object
    rain.name = "BRU3D_Rain"
    rain.data.materials.clear()
    rain.data.materials.append(rain_mat)

    span = max(0.1, max_z - min_z)
    fall_time = max(1, int(f_end - f_start))
    rain.location = (0.0, 0.0, 0.0)
    rain.keyframe_insert("location", frame=f_start)
    rain.location = (0.0, 0.0, -span)
    rain.keyframe_insert("location", frame=f_start + fall_time)

    # Visibility: tiny scale + hidden render outside the active window.
    _key_scale(rain, max(0, f_start - 1), (0.001, 0.001, 0.001), "CONSTANT")
    _key_scale(rain, f_start, (1.0, 1.0, 1.0), "CONSTANT")
    _key_scale(rain, f_end, (1.0, 1.0, 1.0), "CONSTANT")
    _key_scale(rain, f_end + 1, (0.001, 0.001, 0.001), "CONSTANT")

    rain.hide_render = True
    rain.keyframe_insert("hide_render", frame=max(0, f_start - 1))
    rain.hide_render = False
    rain.keyframe_insert("hide_render", frame=f_start)
    rain.hide_render = True
    rain.keyframe_insert("hide_render", frame=f_end + 1)
    for fcurve in rain.animation_data.action.fcurves:
        if "hide_render" in fcurve.data_path:
            for keyframe in fcurve.keyframe_points:
                keyframe.interpolation = "CONSTANT"

    rain["bru3d_rain"] = True
    rain["bru3d_active"] = (f_start, f_end)
    return rain


# ---------------------------------------------------------------------------
# Animation helpers
# ---------------------------------------------------------------------------

def pop_in(obj, f0: int, duration: int = 8, from_scale: float = 0.001):
    """Elastic scale-in pop at ``f0``."""
    base = Vector(obj.scale)
    _key_scale(obj, f0, base * from_scale, "BEZIER")
    _key_scale(obj, f0 + max(1, duration), base, "BEZIER")
    obj.hide_render = True
    obj.keyframe_insert("hide_render", frame=max(0, f0 - 1))
    obj.hide_render = False
    obj.keyframe_insert("hide_render", frame=f0)
    return obj


def pop_out(obj, f0: int, duration: int = 8, to_scale: float = 0.001):
    """Scale-out pop starting at ``f0``."""
    base = Vector(obj.scale)
    _key_scale(obj, f0, base, "BEZIER")
    _key_scale(obj, f0 + max(1, duration), base * to_scale, "BEZIER")
    obj.hide_render = False
    obj.keyframe_insert("hide_render", frame=f0 + max(1, duration))
    obj.hide_render = True
    obj.keyframe_insert("hide_render", frame=f0 + max(1, duration) + 1)
    return obj


def set_visible(obj, visible: bool, frame: int | None = None):
    """Toggle render/viewport visibility, optionally keyframed."""
    obj.hide_render = not visible
    obj.hide_viewport = not visible
    if frame is not None:
        obj.keyframe_insert("hide_render", frame=frame)
        obj.keyframe_insert("hide_viewport", frame=frame)
        if obj.animation_data and obj.animation_data.action:
            for fcurve in obj.animation_data.action.fcurves:
                if "hide_" in fcurve.data_path:
                    for keyframe in fcurve.keyframe_points:
                        keyframe.interpolation = "CONSTANT"
    return obj


def explode_part(obj, f0: int, parts: int = 8, distance: float = 1.2,
                 duration: int = 18):
    """Duplicate ``obj`` into flying chunks that scatter and shrink away."""
    collection = obj.users_collection[0] if obj.users_collection else bpy.context.scene.collection
    origin = obj.matrix_world.translation.copy()
    rng = random.Random(hash(obj.name) & 0xFFFF)
    chunks = []

    set_visible(obj, False, f0)

    for index in range(max(1, parts)):
        chunk = obj.copy()
        chunk.data = obj.data
        chunk.name = f"{obj.name}_Chunk_{index:02d}"
        chunk.animation_data_clear()
        collection.objects.link(chunk)
        chunk.hide_render = False
        chunk.hide_viewport = False
        direction = Vector((rng.uniform(-1.0, 1.0), rng.uniform(-1.0, 1.0),
                            rng.uniform(0.2, 1.0))).normalized()
        start = origin + direction * 0.05
        end = origin + direction * distance + Vector((0.0, 0.0, -0.6))
        chunk.location = start
        chunk.rotation_euler = (0.0, 0.0, 0.0)
        chunk.scale = obj.scale
        chunk.keyframe_insert("location", frame=f0)
        chunk.keyframe_insert("rotation_euler", frame=f0)
        chunk.keyframe_insert("scale", frame=f0)

        chunk.location = end
        chunk.rotation_euler = (rng.uniform(-3.0, 3.0),
                                rng.uniform(-3.0, 3.0),
                                rng.uniform(-3.0, 3.0))
        chunk.scale = Vector(obj.scale) * 0.001
        chunk.keyframe_insert("location", frame=f0 + duration)
        chunk.keyframe_insert("rotation_euler", frame=f0 + duration)
        chunk.keyframe_insert("scale", frame=f0 + duration)
        chunks.append(chunk)

    return chunks
