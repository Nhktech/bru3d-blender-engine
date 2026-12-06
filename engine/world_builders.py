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
from mathutils import Matrix, Vector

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


def _root(name: str, loc=(0.0, 0.0, 0.0), rot_z: float = 0.0):
    """Create a plain-axis empty used to group a builder's parts."""
    root = bpy.data.objects.new(name, None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.15
    root.location = Vector(loc)
    root.rotation_mode = "XYZ"
    root.rotation_euler = (0.0, 0.0, math.radians(float(rot_z)))
    bpy.context.scene.collection.objects.link(root)
    return root


def _parent_local(child, parent):
    """Parent using the child's current coordinates as parent-local space."""
    child.parent = parent
    child.matrix_parent_inverse = Matrix.Identity(4)
    return child


def _parent_keep(child, parent):
    """Parent while preserving the child's current world transform."""
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    return child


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
    # Walls and baseboards are deliberately *pattern-free* matte pastels.
    # A procedural tile/wood pattern on large wall planes aliases into
    # vertical moire at 360x640 (and even at 1080x1920 with 2 samples).
    wall_mat = make_toon_mat("Room_Wall", wall_color, ambient=0.42,
                             pattern=None)
    floor_mat = make_toon_mat("Room_Floor", PALETTE["light_slate"],
                              ambient=0.45, pattern=floor_pattern)
    trim_mat = make_toon_mat("Room_Trim", PALETTE["honey_oak"], ambient=0.35,
                             pattern=None)

    floor = make_box("Room_Floor", (width, depth, 0.14),
                     (0.0, 0.0, -0.07), mat=floor_mat, outline=0.018,
                     bevel=0.012)

    back_wall = make_box("Room_Wall_Back", (width, wall_thickness, height),
                         (0.0, depth / 2.0, height / 2.0),
                         mat=wall_mat, outline=0.02, bevel=0.01)
    left_wall = make_box("Room_Wall_Left", (wall_thickness, depth, height),
                         (-width / 2.0, 0.0, height / 2.0),
                         mat=wall_mat, outline=0.02, bevel=0.01)

    half_height = height * 0.42
    front_half = make_box("Room_Wall_Front_Half",
                          (width, wall_thickness, half_height),
                          (0.0, -depth / 2.0, half_height / 2.0),
                          mat=wall_mat, outline=0.02, bevel=0.01)
    right_half = make_box("Room_Wall_Right_Half",
                          (wall_thickness, depth, half_height),
                          (width / 2.0, 0.0, half_height / 2.0),
                          mat=wall_mat, outline=0.02, bevel=0.01)

    baseboards = []
    trim_depth = wall_thickness + 0.035
    trim_height = 0.14
    trim_outline = 0.009
    # Crisp baseboard trim on all four walls, including the cutaway halves.
    baseboards.append(make_box(
        "Room_Baseboard_Back", (width, trim_depth, trim_height),
        (0.0, depth / 2.0 - wall_thickness / 2.0, trim_height / 2.0),
        mat=trim_mat, outline=trim_outline, bevel=0.008))
    baseboards.append(make_box(
        "Room_Baseboard_Left", (trim_depth, depth, trim_height),
        (-width / 2.0 + wall_thickness / 2.0, 0.0, trim_height / 2.0),
        mat=trim_mat, outline=trim_outline, bevel=0.008))
    baseboards.append(make_box(
        "Room_Baseboard_Front", (width, trim_depth, trim_height),
        (0.0, -depth / 2.0 + wall_thickness / 2.0, trim_height / 2.0),
        mat=trim_mat, outline=trim_outline, bevel=0.008))
    baseboards.append(make_box(
        "Room_Baseboard_Right", (trim_depth, depth, trim_height),
        (width / 2.0 - wall_thickness / 2.0, 0.0, trim_height / 2.0),
        mat=trim_mat, outline=trim_outline, bevel=0.008))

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
# Architectural props (v2)
# ---------------------------------------------------------------------------

def _material(value, fallback_name: str, fallback_color: str,
              ambient: float = 0.38, pattern: str | None = None):
    if isinstance(value, bpy.types.Material):
        return value
    color = value if isinstance(value, str) else fallback_color
    return make_toon_mat(fallback_name, color, ambient=ambient, pattern=pattern)


def build_door(name: str, loc, width: float = 0.95, height: float = 2.10,
               angle_deg: float = 0.0, mat=None):
    """Human-scale hinged door with a real frame, panels and handle."""
    base = Vector(loc)
    root = _root(f"{name}_Root", base)
    frame_mat = make_toon_mat(f"{name}_Frame", PALETTE["warm_cream"],
                              ambient=0.38, pattern=None)
    door_mat = _material(mat, f"{name}_Door_Mat", PALETTE["honey_oak"],
                         ambient=0.36)
    panel_mat = make_toon_mat(f"{name}_Panel_Mat", "#c9945e",
                              ambient=0.34, pattern=None)
    metal_mat = make_toon_mat(f"{name}_Handle_Mat", PALETTE["ink"],
                              ambient=0.30)

    wall_depth = 0.14
    jamb_w = 0.075
    header_h = 0.10
    frame_parts = []
    frame_parts.append(make_box(
        f"{name}_Jamb_L", (jamb_w, wall_depth, height + header_h),
        (-width / 2.0 - jamb_w / 2.0, 0.0, (height + header_h) / 2.0),
        mat=frame_mat, outline=0.012, bevel=0.012))
    frame_parts.append(make_box(
        f"{name}_Jamb_R", (jamb_w, wall_depth, height + header_h),
        (width / 2.0 + jamb_w / 2.0, 0.0, (height + header_h) / 2.0),
        mat=frame_mat, outline=0.012, bevel=0.012))
    frame_parts.append(make_box(
        f"{name}_Header", (width + 2.0 * jamb_w, wall_depth, header_h),
        (0.0, 0.0, height + header_h / 2.0),
        mat=frame_mat, outline=0.012, bevel=0.012))
    frame_parts.append(make_box(
        f"{name}_Sill", (width + 2.0 * jamb_w, wall_depth + 0.06, 0.035),
        (0.0, 0.0, 0.0175), mat=frame_mat, outline=0.010, bevel=0.010))

    pivot = bpy.data.objects.new(f"{name}_Pivot", None)
    pivot.empty_display_type = "PLAIN_AXES"
    pivot.empty_display_size = 0.12
    pivot.location = (-width / 2.0, 0.0, 0.0)
    pivot.rotation_mode = "XYZ"
    bpy.context.scene.collection.objects.link(pivot)
    _parent_local(pivot, root)

    slab = make_box(f"{name}_Slab", (width, 0.055, height),
                    (base.x, base.y, base.z + height / 2.0), mat=door_mat,
                    outline=0.014, bevel=0.012)
    _parent_keep(slab, pivot)

    panel_objs = []
    for index, (z_frac, panel_h) in enumerate(((0.31, 0.28), (0.70, 0.34))):
        panel = make_box(
            f"{name}_Panel_{index}", (width * 0.64, 0.014, height * panel_h),
            (base.x, base.y - 0.034, base.z + height * z_frac),
            mat=panel_mat, outline=0.008, bevel=0.010)
        _parent_keep(panel, pivot)
        panel_objs.append(panel)

    handle_x = width * 0.37
    handle_y = -0.062
    handle_z = height * 0.47
    rosette = make_cyl(
        f"{name}_Handle_Rosette", radius=0.026, depth=0.016,
        loc=(base.x + handle_x, base.y + handle_y, base.z + handle_z),
        rot=(math.pi / 2.0, 0.0, 0.0), vertices=20,
        mat=metal_mat, outline=0.004)
    _parent_keep(rosette, pivot)
    lever = make_box(
        f"{name}_Handle_Lever", (0.145, 0.020, 0.022),
        (base.x + handle_x + 0.055, base.y + handle_y - 0.012,
         base.z + handle_z),
        mat=metal_mat, outline=0.004, bevel=0.008)
    _parent_keep(lever, pivot)

    for obj in frame_parts:
        _parent_local(obj, root)

    if abs(angle_deg) > 1e-6:
        pivot.rotation_euler.z = math.radians(float(angle_deg))

    return {
        "root": root, "pivot": pivot, "door": slab, "frame": frame_parts,
        "panels": panel_objs, "handle": lever, "loc": base,
        "width": float(width), "height": float(height),
    }


def open_door(door_pivot, angle_deg: float, f0: int, f1: int):
    """Keyframe a hinged door from closed (0 deg) to ``angle_deg``."""
    if isinstance(door_pivot, dict):
        door_pivot = door_pivot.get("pivot") or door_pivot.get("root")
    if door_pivot is None:
        raise ValueError("open_door needs a door pivot or a build_door dict")
    door_pivot.rotation_mode = "XYZ"
    door_pivot.rotation_euler.z = 0.0
    door_pivot.keyframe_insert("rotation_euler", index=2, frame=f0)
    door_pivot.rotation_euler.z = math.radians(float(angle_deg))
    door_pivot.keyframe_insert("rotation_euler", index=2, frame=f1)
    for fcurve in door_pivot.animation_data.action.fcurves:
        for keyframe in fcurve.keyframe_points:
            keyframe.interpolation = "BEZIER"
    return door_pivot


def build_window(name: str, loc, width: float = 1.4, height: float = 1.1,
                 rot_z: float = 0.0):
    """Clean framed window with shadowless glass and crisp mullions."""
    base = Vector(loc)
    root = _root(f"{name}_Root", base, rot_z=rot_z)
    frame_mat = make_toon_mat(f"{name}_Frame", PALETTE["warm_cream"],
                              ambient=0.40, pattern=None)
    glass_mat = make_toon_mat(f"{name}_Glass", "#bcd9f2", ambient=0.34,
                              alpha=0.22, pattern=None)
    frame_depth = 0.14
    frame_w = 0.07
    sill_h = 0.075

    frame_parts = [
        make_box(f"{name}_Jamb_L", (frame_w, frame_depth, height),
                 (-width / 2.0 - frame_w / 2.0, 0.0, height / 2.0),
                 mat=frame_mat, outline=0.010, bevel=0.010),
        make_box(f"{name}_Jamb_R", (frame_w, frame_depth, height),
                 (width / 2.0 + frame_w / 2.0, 0.0, height / 2.0),
                 mat=frame_mat, outline=0.010, bevel=0.010),
        make_box(f"{name}_Head", (width + 2.0 * frame_w, frame_depth, frame_w),
                 (0.0, 0.0, height + frame_w / 2.0),
                 mat=frame_mat, outline=0.010, bevel=0.010),
        make_box(f"{name}_Sill", (width + 2.0 * frame_w, frame_depth + 0.08,
                                  sill_h),
                 (0.0, -0.02, sill_h / 2.0),
                 mat=frame_mat, outline=0.010, bevel=0.012),
    ]
    # A cross mullion in front of the glass reads clearly at 360 px.
    mullion_v = make_box(f"{name}_Mullion_V", (0.032, 0.030, height),
                         (0.0, -0.026, height / 2.0),
                         mat=frame_mat, outline=0.006, bevel=0.008)
    mullion_h = make_box(f"{name}_Mullion_H", (width, 0.030, 0.032),
                         (0.0, -0.026, height * 0.56),
                         mat=frame_mat, outline=0.006, bevel=0.008)
    frame_parts.extend([mullion_v, mullion_h])

    glass = make_box(f"{name}_Glass", (width - 0.02, 0.018, height - 0.02),
                     (0.0, 0.0, height / 2.0), mat=glass_mat,
                     outline=None, bevel=0.006)
    glass["bru3d_glass"] = True

    for obj in [*frame_parts, glass]:
        _parent_local(obj, root)
    return {
        "root": root, "frame": frame_parts, "glass": glass,
        "width": float(width), "height": float(height), "loc": base,
        "rot_z": float(rot_z),
    }


def build_stairs(name: str, loc, steps: int = 8, width: float = 1.0,
                 total_height: float = 2.6, total_depth: float = 2.8):
    """Solid toon staircase with crisp treads and a sloped handrail."""
    steps = max(1, int(steps))
    base = Vector(loc)
    root = _root(f"{name}_Root", base)
    step_mat = make_toon_mat(f"{name}_Step_Mat", PALETTE["light_slate"],
                             ambient=0.43, pattern=None)
    tread_mat = make_toon_mat(f"{name}_Tread_Mat", PALETTE["warm_cream"],
                              ambient=0.40, pattern=None)
    rail_mat = make_toon_mat(f"{name}_Rail_Mat", PALETTE["honey_oak"],
                             ambient=0.36, pattern=None)

    rise = float(total_height) / steps
    run = float(total_depth) / steps
    step_objs = []
    for index in range(steps):
        height = rise * (index + 1)
        y = index * run + run / 2.0
        step = make_box(f"{name}_Step_{index:02d}", (width, run, height),
                        (0.0, y, height / 2.0), mat=step_mat,
                        outline=0.010, bevel=0.008)
        _parent_local(step, root)
        step_objs.append(step)
        tread = make_box(f"{name}_Tread_{index:02d}",
                         (width + 0.035, run + 0.015, 0.022),
                         (0.0, y + 0.006, height + 0.011),
                         mat=tread_mat, outline=0.006, bevel=0.008)
        _parent_local(tread, root)
        step_objs.append(tread)

    # One side handrail: vertical posts plus a sloped rail cylinder.
    rail_x = width / 2.0 + 0.075
    bottom_z = 0.92
    top_z = float(total_height) + 0.92
    post_bottom = make_cyl(f"{name}_Post_Bottom", radius=0.025, depth=0.92,
                           loc=(rail_x, 0.08, 0.46), vertices=16,
                           mat=rail_mat, outline=0.007)
    post_top = make_cyl(f"{name}_Post_Top", radius=0.025, depth=0.92,
                        loc=(rail_x, total_depth - 0.08,
                             float(total_height) + 0.46),
                        vertices=16, mat=rail_mat, outline=0.007)
    start = Vector((rail_x, 0.0, bottom_z))
    end = Vector((rail_x, float(total_depth), top_z))
    direction = end - start
    rail = make_cyl(f"{name}_Handrail", radius=0.030,
                    depth=direction.length, loc=(start + end) / 2.0,
                    rot=direction.to_track_quat("Z", "Y").to_euler(),
                    vertices=16, mat=rail_mat, outline=0.007, smooth=True)
    rail_parts = [post_bottom, post_top, rail]
    for obj in rail_parts:
        _parent_local(obj, root)

    return {
        "root": root, "steps": step_objs, "rail": rail_parts,
        "steps_count": steps, "width": float(width),
        "total_height": float(total_height), "total_depth": float(total_depth),
        "loc": base,
    }


def build_fence_wall(name: str, length: float = 6.0, height: float = 1.8,
                     loc=(0.0, 0.0, 0.0), rot_z: float = 0.0):
    """Perimeter brick wall with a concrete plinth and crisp top coping."""
    base = Vector(loc)
    root = _root(f"{name}_Root", base, rot_z=rot_z)
    thickness = 0.22
    brick_mat = make_toon_mat(f"{name}_Brick_Mat", "#b56a55", ambient=0.40,
                              pattern="brick")
    concrete_mat = make_toon_mat(f"{name}_Concrete_Mat",
                                 PALETTE["light_slate"], ambient=0.42,
                                 pattern=None)
    coping_mat = make_toon_mat(f"{name}_Coping_Mat", PALETTE["warm_cream"],
                               ambient=0.42, pattern=None)

    wall = make_box(f"{name}_Wall", (length, thickness, height),
                    (0.0, 0.0, height / 2.0), mat=brick_mat,
                    outline=0.014, bevel=0.008)
    plinth = make_box(f"{name}_Plinth", (length + 0.05, thickness + 0.05, 0.18),
                      (0.0, 0.0, 0.09), mat=concrete_mat,
                      outline=0.010, bevel=0.008)
    coping = make_box(f"{name}_Coping",
                      (length + 0.12, thickness + 0.10, 0.10),
                      (0.0, 0.0, height + 0.05), mat=coping_mat,
                      outline=0.010, bevel=0.018)
    parts = [wall, plinth, coping]
    for obj in parts:
        _parent_local(obj, root)
    return {"root": root, "wall": wall, "plinth": plinth, "coping": coping,
            "parts": parts, "length": float(length), "height": float(height),
            "loc": base, "rot_z": float(rot_z)}


def build_cloud(name: str, loc, scale: float = 1.0):
    """Puffy toon cloud made from flattened spheres and ink outlines."""
    base = Vector(loc)
    root = _root(f"{name}_Root", base)
    cloud_mat = make_toon_mat(f"{name}_Cloud_Mat", "#f4f7fb", ambient=0.58,
                              pattern=None)
    shade_mat = make_toon_mat(f"{name}_Cloud_Shade", "#dfe9f5", ambient=0.52,
                              pattern=None)
    blobs = [
        ((0.0, 0.0, 0.00), 0.56, cloud_mat),
        ((-0.56, 0.05, -0.08), 0.38, shade_mat),
        ((0.56, 0.05, -0.08), 0.38, shade_mat),
        ((-0.27, 0.0, 0.27), 0.33, cloud_mat),
        ((0.29, 0.02, 0.30), 0.31, cloud_mat),
        ((0.0, 0.08, 0.43), 0.28, cloud_mat),
    ]
    parts = []
    for index, (offset, radius, material) in enumerate(blobs):
        blob = make_sphere(
            f"{name}_Blob_{index}", radius=radius * scale,
            loc=(base.x + offset[0] * scale, base.y + offset[1] * scale,
                 base.z + offset[2] * scale),
            scale=(1.18, 1.0, 0.76), segments=20, rings=12,
            mat=material, outline=0.018 * scale, smooth=True)
        parts.append(blob)
    for obj in parts:
        _parent_keep(obj, root)
    return {"root": root, "parts": parts, "scale": float(scale), "loc": base}


def build_road_segment(name: str, length: float = 20.0, width: float = 4.0,
                       loc=(0.0, 0.0, 0.01), dashed_lines: bool = True):
    """Matte asphalt road with painted centre/edge markings and raised curbs."""
    base = Vector(loc)
    root = _root(f"{name}_Root", base)
    asphalt_mat = make_toon_mat(f"{name}_Asphalt_Mat", "#4a4f55",
                                ambient=0.48, pattern=None)
    paint_mat = make_toon_mat(f"{name}_Paint_Mat", PALETTE["warm_cream"],
                              ambient=0.38, pattern=None)
    curb_mat = make_toon_mat(f"{name}_Curb_Mat", PALETTE["light_slate"],
                             ambient=0.42, pattern=None)

    road = make_box(f"{name}_Asphalt", (width, length, 0.08),
                    (0.0, 0.0, -0.04), mat=asphalt_mat,
                    outline=0.007, bevel=0.010)
    curbs = [
        make_box(f"{name}_Curb_L", (0.14, length, 0.14),
                 (-width / 2.0 - 0.07, 0.0, 0.06), mat=curb_mat,
                 outline=0.008, bevel=0.014),
        make_box(f"{name}_Curb_R", (0.14, length, 0.14),
                 (width / 2.0 + 0.07, 0.0, 0.06), mat=curb_mat,
                 outline=0.008, bevel=0.014),
    ]

    markings = []
    if dashed_lines:
        dash_len = 1.6
        gap = 2.0
        y = -length / 2.0 + dash_len / 2.0 + 0.4
        index = 0
        while y < length / 2.0 - dash_len / 2.0:
            dash = make_box(f"{name}_Dash_{index:02d}",
                            (0.10, dash_len, 0.012), (0.0, y, 0.006),
                            mat=paint_mat, outline=None)
            markings.append(dash)
            y += dash_len + gap
            index += 1
    else:
        markings.append(make_box(
            f"{name}_Centre_Line", (0.10, length - 0.6, 0.012),
            (0.0, 0.0, 0.006), mat=paint_mat, outline=None))

    for side in (-1.0, 1.0):
        markings.append(make_box(
            f"{name}_Edge_{'L' if side < 0 else 'R'}",
            (0.07, length - 0.4, 0.012),
            (side * (width / 2.0 - 0.18), 0.0, 0.006),
            mat=paint_mat, outline=None))

    parts = [road, *curbs, *markings]
    for obj in parts:
        _parent_local(obj, root)
    return {"root": root, "road": road, "curbs": curbs,
            "markings": markings, "parts": parts,
            "length": float(length), "width": float(width), "loc": base}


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
                                pattern=None)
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
                                     ambient=0.44, pattern=None)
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
                              ambient=0.35, pattern=None)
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
