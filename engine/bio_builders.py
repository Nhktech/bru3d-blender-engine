"""@bru3D health & psychology builders (v2).

Procedural, human-scale biology / medical props with toon shading, ink
outlines and readable internal structure:

* :func:`build_brain` + :func:`pulse_neural_path`
* :func:`build_heart_cutaway` + :func:`animate_heartbeat`, flowing blood cells
* :func:`build_cell_cutaway`
* :func:`build_gauge_meter` + :func:`set_gauge_value`

No external medical scans or textures are required.  Membranes and cutaway
shells use the engine's shadowless-alpha path so they never produce noisy
shadow speckles.
"""

from __future__ import annotations

import math

import bpy
from mathutils import Vector

from .materials import (
    PALETTE,
    make_toon_mat,
)
from .scene_core import hex_to_rgb
from .world_builders import (
    _parent_local,
    _root,
    build_pipe_or_cable,
    make_box,
    make_cone,
    make_cyl,
    make_sphere,
)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _toon(value, name: str, fallback: str, ambient: float = 0.40,
          alpha: float = 1.0):
    if isinstance(value, bpy.types.Material):
        return value
    color = value if isinstance(value, str) else fallback
    return make_toon_mat(name, color, ambient=ambient, alpha=alpha,
                         pattern=None)


def _glow_mat(name: str, color: str, strength: float = 3.0,
              alpha: float = 1.0) -> bpy.types.Material:
    mat = make_toon_mat(name, color, ambient=1.0, alpha=alpha, pattern=None)
    emission = mat.node_tree.nodes.get("AMBIENT_EM")
    if emission is not None:
        emission.inputs["Color"].default_value = (*hex_to_rgb(color), 1.0)
        emission.inputs["Strength"].default_value = float(strength)
    mat["bru3d_glow"] = True
    return mat


def _sample_polyline(points, t: float) -> Vector:
    if not points:
        return Vector((0.0, 0.0, 0.0))
    if t <= 0.0:
        return Vector(points[0])
    if t >= 1.0:
        return Vector(points[-1])
    segments = len(points) - 1
    scaled = t * segments
    index = min(int(scaled), segments - 1)
    local = scaled - index
    return Vector(points[index]).lerp(Vector(points[index + 1]), local)


def _animate_cell(cell, points, f0: int, f1: int, phase: float,
                  steps: int = 14, loop: bool = True):
    """Keyframe a blood-cell sphere along a local Bézier/polyline path."""
    frames = max(1, int(f1 - f0))
    for index in range(steps + 1):
        t = phase + (1.0 - phase) * index / steps
        cell.location = _sample_polyline(points, t)
        frame = int(round(f0 + frames * index / steps))
        cell.keyframe_insert("location", frame=frame)
    if cell.animation_data and cell.animation_data.action:
        for fcurve in cell.animation_data.action.fcurves:
            for keyframe in fcurve.keyframe_points:
                keyframe.interpolation = "LINEAR"
            if loop:
                modifier = fcurve.modifiers.new("CYCLES")
                modifier.mode_before = "REPEAT"
                modifier.mode_after = "REPEAT"
    cell["bru3d_blood_cell"] = True
    return cell


def _add_blood_cells(root, name: str, points, count: int, radius: float,
                     material, f0: int, f1: int):
    cells = []
    for index in range(max(1, int(count))):
        phase = index / max(1, int(count))
        cell = make_sphere(f"{name}_Cell_{index}", radius=radius,
                           loc=(0.0, 0.0, 0.0), segments=14, rings=8,
                           mat=material, outline=None, smooth=True)
        _parent_local(cell, root)
        _animate_cell(cell, points, f0, f1, phase)
        cells.append(cell)
    return cells


def _arc_sector(name: str, r_in: float, r_out: float, a0_deg: float,
                a1_deg: float, y: float, segments: int, material):
    """Flat annular sector in the X-Z plane, facing ``-Y``."""
    segments = max(2, int(segments))
    vertices = []
    for index in range(segments + 1):
        angle = math.radians(a0_deg + (a1_deg - a0_deg) * index / segments)
        vertices.append((r_out * math.cos(angle), y, r_out * math.sin(angle)))
    for index in range(segments, -1, -1):
        angle = math.radians(a0_deg + (a1_deg - a0_deg) * index / segments)
        vertices.append((r_in * math.cos(angle), y, r_in * math.sin(angle)))
    faces = []
    ring = segments + 1
    for index in range(segments):
        faces.append((index, index + 1, ring + index + 1, ring + index))
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(material)
    return obj


# ---------------------------------------------------------------------------
# Brain
# ---------------------------------------------------------------------------

def build_brain(name: str = "Brain", loc=(0.0, 0.0, 0.0),
                scale: float = 1.0):
    """Sculpted dual-hemisphere toon brain with glowing neural pathways."""
    scale = max(0.08, float(scale))
    root = _root(f"{name}_Root", loc)
    pink = _toon("#e8a7b7", f"{name}_Cortex_Mat", "#e8a7b7", 0.44)
    pink_light = _toon("#f6c7d2", f"{name}_Cortex_Light_Mat", "#f6c7d2",
                       0.46)
    pink_dark = _toon("#c97f94", f"{name}_Cortex_Dark_Mat", "#c97f94", 0.40)
    stem_mat = _toon("#e6c9b8", f"{name}_Stem_Mat", "#e6c9b8", 0.42)
    fissure_mat = _toon("#8d4f63", f"{name}_Fissure_Mat", "#8d4f63", 0.34)

    hemispheres = []
    lobes = []
    for side in (-1.0, 1.0):
        hemi = make_sphere(
            f"{name}_Hemi_{'L' if side < 0 else 'R'}",
            radius=0.50 * scale,
            loc=(side * 0.245 * scale, 0.0, 0.12 * scale),
            scale=(0.82, 1.00, 0.94), segments=28, rings=16,
            mat=pink, outline=0.012 * scale, smooth=True)
        _parent_local(hemi, root)
        hemispheres.append(hemi)

    # Surface gyri: slightly embedded ellipsoids create a sculpted silhouette.
    lobes_spec = [
        (-0.34, -0.15, 0.34, 0.17, pink_light),
        (-0.48, 0.04, 0.24, 0.15, pink_light),
        (-0.36, 0.20, 0.30, 0.16, pink),
        (-0.20, -0.22, 0.46, 0.15, pink_light),
        (-0.10, 0.10, 0.52, 0.16, pink),
        (0.34, -0.16, 0.35, 0.17, pink_light),
        (0.48, 0.04, 0.24, 0.15, pink_light),
        (0.36, 0.20, 0.30, 0.16, pink),
        (0.20, -0.22, 0.46, 0.15, pink_light),
        (0.10, 0.10, 0.52, 0.16, pink),
        (-0.20, 0.12, 0.12, 0.13, pink_dark),
        (0.20, 0.12, 0.12, 0.13, pink_dark),
    ]
    for index, (x, y, z, radius, material) in enumerate(lobes_spec):
        lobe = make_sphere(
            f"{name}_Gyrus_{index:02d}", radius=radius * scale,
            loc=(x * scale, y * scale, z * scale),
            scale=(1.0, 1.15, 0.82), segments=18, rings=10,
            mat=material, outline=0.009 * scale, smooth=True)
        _parent_local(lobe, root)
        lobes.append(lobe)

    # Longitudinal fissure.
    fissure = make_box(f"{name}_Fissure", (0.035 * scale, 0.64 * scale,
                                          0.055 * scale),
                       (0.0, 0.02 * scale, 0.54 * scale),
                       mat=fissure_mat, outline=None, bevel=0.012 * scale)
    _parent_local(fissure, root)

    # Cerebellum at the rear / base, with three visible folds.
    cerebellum = make_sphere(
        f"{name}_Cerebellum", radius=0.30 * scale,
        loc=(0.0, 0.31 * scale, -0.20 * scale),
        scale=(1.05, 0.78, 0.58), segments=24, rings=14,
        mat=pink_dark, outline=0.011 * scale, smooth=True)
    _parent_local(cerebellum, root)
    cerebellar_folds = []
    for index in range(3):
        fold = make_sphere(
            f"{name}_Cerebellum_Fold_{index}", radius=0.27 * scale,
            loc=(0.0, 0.34 * scale, (-0.30 + index * 0.08) * scale),
            scale=(1.02, 0.72, 0.10), segments=20, rings=10,
            mat=pink_light, outline=0.006 * scale, smooth=True)
        _parent_local(fold, root)
        cerebellar_folds.append(fold)

    # Tapered brainstem and a small medulla bulb.
    brainstem = make_cone(
        f"{name}_Brainstem", radius1=0.075 * scale, radius2=0.115 * scale,
        depth=0.42 * scale, loc=(0.0, 0.05 * scale, -0.50 * scale),
        vertices=20, mat=stem_mat, outline=0.010 * scale, smooth=True)
    _parent_local(brainstem, root)
    medulla = make_sphere(
        f"{name}_Medulla", radius=0.10 * scale,
        loc=(0.0, 0.035 * scale, -0.73 * scale),
        scale=(1.0, 1.25, 0.88), segments=18, rings=10,
        mat=stem_mat, outline=0.008 * scale, smooth=True)
    _parent_local(medulla, root)

    # Glowing neural pathways: surface / just-below-surface Bezier tubes.
    pathway_points = [
        [(-0.52, -0.20, 0.28), (-0.60, 0.00, 0.48), (-0.38, 0.24, 0.56),
         (-0.16, 0.05, 0.70), (-0.30, -0.26, 0.55)],
        [(0.52, -0.20, 0.28), (0.60, 0.00, 0.48), (0.38, 0.24, 0.56),
         (0.16, 0.05, 0.70), (0.30, -0.26, 0.55)],
        [(0.00, 0.04, -0.68), (0.05, 0.00, -0.22), (0.14, 0.12, 0.18),
         (0.00, 0.28, 0.48), (-0.18, 0.14, 0.62)],
        [(-0.42, 0.00, 0.48), (-0.16, 0.10, 0.68), (0.10, 0.00, 0.72),
         (0.42, 0.06, 0.48)],
        [(-0.25, 0.36, -0.15), (0.00, 0.45, -0.05),
         (0.25, 0.36, -0.15)],
    ]
    pathway_colors = [
        PALETTE["cyan"], PALETTE["lime_green"], PALETTE["amber_gold"],
        PALETTE["cyan"], PALETTE["coral_red"],
    ]
    pathways = []
    pathway_materials = []
    for index, (points, color) in enumerate(zip(pathway_points, pathway_colors)):
        mat = _glow_mat(f"{name}_Neural_{index}_Mat", color, 2.4)
        local_points = [(p[0] * scale, p[1] * scale, p[2] * scale)
                        for p in points]
        path = build_pipe_or_cable(
            f"{name}_Neural_Path_{index}", local_points,
            radius=0.012 * scale, mat=mat, outline=0.0)
        _parent_local(path, root)
        path["bru3d_neural_path"] = True
        pathways.append(path)
        pathway_materials.append(mat)

    # A few bright synaptic nodes.
    nodes = []
    node_specs = [(-0.52, -0.20, 0.28), (0.52, -0.20, 0.28),
                  (0.0, 0.04, -0.68), (0.0, 0.28, 0.48)]
    for index, (x, y, z) in enumerate(node_specs):
        node = make_sphere(
            f"{name}_Synapse_{index}", radius=0.024 * scale,
            loc=(x * scale, y * scale, z * scale), segments=12, rings=8,
            mat=_glow_mat(f"{name}_Synapse_{index}_Mat",
                          pathway_colors[index % len(pathway_colors)], 3.0),
            outline=None, smooth=True)
        _parent_local(node, root)
        nodes.append(node)

    return {
        "root": root, "hemispheres": hemispheres, "lobes": lobes,
        "cerebellum": cerebellum, "cerebellar_folds": cerebellar_folds,
        "brainstem": brainstem, "medulla": medulla,
        "pathways": pathways, "pathway_materials": pathway_materials,
        "synapses": nodes, "fissure": fissure, "scale": scale,
        "loc": Vector(loc),
    }


def pulse_neural_path(path_obj, f0: int = 1, f1: int = 48,
                      strength: float = 6.0):
    """Pulse a neural-pathway material's glow between ``f0`` and ``f1``."""
    if isinstance(path_obj, dict):
        path_obj = path_obj.get("path") or path_obj.get("root")
    if path_obj is None:
        raise ValueError("pulse_neural_path needs a curve object")
    material = None
    if hasattr(path_obj, "data") and getattr(path_obj.data, "materials", None):
        material = path_obj.data.materials[0]
    elif isinstance(path_obj, bpy.types.Material):
        material = path_obj
    if material is None or not material.use_nodes:
        return path_obj
    emission = material.node_tree.nodes.get("NEURAL_EM")
    if emission is None:
        emission = material.node_tree.nodes.get("AMBIENT_EM")
    if emission is None:
        return path_obj

    mid = int(round((f0 + f1) / 2.0))
    for frame, value in ((f0, 0.6), (mid, float(strength)), (f1, 0.6)):
        emission.inputs["Strength"].default_value = value
        emission.inputs["Strength"].keyframe_insert("default_value", frame=frame)
    if material.node_tree.animation_data and material.node_tree.animation_data.action:
        for fcurve in material.node_tree.animation_data.action.fcurves:
            for keyframe in fcurve.keyframe_points:
                keyframe.interpolation = "BEZIER"
            modifier = fcurve.modifiers.new("CYCLES")
            modifier.mode_before = "REPEAT"
            modifier.mode_after = "REPEAT"
    path_obj["bru3d_neural_pulse"] = (f0, f1, strength)
    return path_obj


# ---------------------------------------------------------------------------
# Heart
# ---------------------------------------------------------------------------

def build_heart_cutaway(name: str = "Heart", loc=(0.0, 0.0, 0.0),
                        scale: float = 1.0, cutaway: bool = True,
                        cutaway_alpha: float = 0.44):
    """Stylized anatomical heart with semi-transparent cutaway and flow cells."""
    scale = max(0.08, float(scale))
    root = _root(f"{name}_Root", loc)
    body_alpha = max(0.12, min(1.0, float(cutaway_alpha))) if cutaway else 1.0
    body_mat = make_toon_mat(f"{name}_Body_Mat", "#d94f63", ambient=0.42,
                             alpha=body_alpha, pattern=None)
    body_light = make_toon_mat(f"{name}_Body_Light_Mat", "#ef7f8f",
                               ambient=0.44, alpha=body_alpha, pattern=None)
    chamber_mat = _toon("#9e2d45", f"{name}_Chamber_Mat", "#9e2d45", 0.38)
    chamber_light = _toon("#c55465", f"{name}_Chamber_Light_Mat", "#c55465",
                          0.40)
    valve_mat = _toon("#f0c9cf", f"{name}_Valve_Mat", "#f0c9cf", 0.44)
    artery_mat = make_toon_mat(f"{name}_Artery_Mat", "#cf4a5c",
                               ambient=0.42, alpha=0.62, pattern=None)
    vein_mat = make_toon_mat(f"{name}_Vein_Mat", "#4a7fb5",
                             ambient=0.42, alpha=0.62, pattern=None)
    blood_red = _glow_mat(f"{name}_Blood_Red_Mat", "#ff6a6a", 3.2)
    blood_blue = _glow_mat(f"{name}_Blood_Blue_Mat", "#6aa8ff", 3.0)

    body_parts = []
    # Two ventricles + a broad upper base + pointed apex.
    left = make_sphere(
        f"{name}_Ventricle_L", radius=0.42 * scale,
        loc=(-0.16 * scale, 0.04 * scale, -0.02 * scale),
        scale=(0.78, 0.88, 1.08), segments=28, rings=16,
        mat=body_mat, outline=0.010 * scale, smooth=True)
    right = make_sphere(
        f"{name}_Ventricle_R", radius=0.36 * scale,
        loc=(0.16 * scale, 0.04 * scale, 0.02 * scale),
        scale=(0.74, 0.84, 0.98), segments=26, rings=14,
        mat=body_light, outline=0.010 * scale, smooth=True)
    base = make_sphere(
        f"{name}_Atrial_Base", radius=0.33 * scale,
        loc=(0.0, 0.03 * scale, 0.22 * scale),
        scale=(1.00, 0.78, 0.62), segments=24, rings=14,
        mat=body_mat, outline=0.009 * scale, smooth=True)
    apex = make_cone(
        f"{name}_Apex", radius1=0.035 * scale, radius2=0.22 * scale,
        depth=0.34 * scale, loc=(0.0, 0.03 * scale, -0.35 * scale),
        vertices=24, mat=body_mat, outline=0.009 * scale, smooth=True)
    for obj in (left, right, base, apex):
        _parent_local(obj, root)
        body_parts.append(obj)

    # Opaque inner chambers visible through the cutaway shell.
    chambers = []
    chamber_l = make_sphere(
        f"{name}_Chamber_L", radius=0.25 * scale,
        loc=(-0.14 * scale, 0.02 * scale, -0.02 * scale),
        scale=(0.78, 0.84, 1.08), segments=22, rings=12,
        mat=chamber_mat, outline=0.007 * scale, smooth=True)
    chamber_r = make_sphere(
        f"{name}_Chamber_R", radius=0.20 * scale,
        loc=(0.15 * scale, 0.02 * scale, 0.05 * scale),
        scale=(0.74, 0.80, 0.94), segments=20, rings=12,
        mat=chamber_light, outline=0.007 * scale, smooth=True)
    septum = make_box(f"{name}_Septum", (0.045 * scale, 0.38 * scale,
                                        0.54 * scale),
                      (0.0, 0.02 * scale, 0.03 * scale),
                      mat=chamber_mat, outline=0.005 * scale,
                      bevel=0.012 * scale)
    for obj in (chamber_l, chamber_r, septum):
        _parent_local(obj, root)
        chambers.append(obj)

    # Valve rings at the vessel roots.
    valves = []
    for index, (x, y, z) in enumerate((
            (-0.03, 0.02, 0.33), (0.18, 0.02, 0.28),
            (-0.24, 0.05, 0.24))):
        ring = make_cyl(
            f"{name}_Valve_{index}", radius=0.075 * scale,
            depth=0.022 * scale, loc=(x * scale, y * scale, z * scale),
            rot=(math.pi / 2.0, 0.0, 0.0), vertices=24,
            mat=valve_mat, outline=0.005 * scale, smooth=True)
        _parent_local(ring, root)
        valves.append(ring)

    # Bézier vessels.  The same control points drive the blood-cell flow.
    aorta_points = [
        (-0.02, 0.02, 0.34), (-0.06, 0.00, 0.56), (0.06, 0.00, 0.68),
        (0.25, 0.02, 0.60), (0.30, 0.04, 0.38),
    ]
    pulmonary_points = [
        (0.18, 0.02, 0.28), (0.30, 0.02, 0.45), (0.38, 0.06, 0.56),
        (0.46, 0.08, 0.40), (0.44, 0.08, 0.20),
    ]
    vena_points = [
        (-0.22, 0.06, 0.28), (-0.35, 0.08, 0.38), (-0.43, 0.10, 0.24),
        (-0.46, 0.12, 0.02), (-0.40, 0.10, -0.12),
    ]
    vessel_specs = [
        ("Aorta", aorta_points, artery_mat, blood_red, 0.072),
        ("Pulmonary", pulmonary_points, vein_mat, blood_blue, 0.058),
        ("VenaCava", vena_points, vein_mat, blood_blue, 0.060),
    ]
    vessels = {}
    blood_cells = []
    for label, points, material, cell_material, radius in vessel_specs:
        local_points = [(p[0] * scale, p[1] * scale, p[2] * scale)
                        for p in points]
        vessel = build_pipe_or_cable(
            f"{name}_{label}", local_points, radius=radius * scale,
            mat=material, outline=0.004 * scale)
        _parent_local(vessel, root)
        vessel["bru3d_vessel"] = label
        vessel["bru3d_path_points"] = local_points
        vessels[label] = vessel
        cells = _add_blood_cells(
            root, f"{name}_{label}", local_points, 4, 0.017 * scale,
            cell_material, 1, 48)
        blood_cells.extend(cells)

    # A soft outer capsule highlights the cutaway silhouette.
    cutaway_shell = None
    if cutaway:
        shell_mat = make_toon_mat(f"{name}_Cutaway_Shell", "#f6c7d2",
                                  ambient=0.40, alpha=0.12, pattern=None)
        cutaway_shell = make_sphere(
            f"{name}_Cutaway_Shell", radius=0.52 * scale,
            loc=(0.0, 0.02 * scale, 0.02 * scale),
            scale=(1.10, 0.95, 1.12), segments=28, rings=16,
            mat=shell_mat, outline=None, smooth=True)
        _parent_local(cutaway_shell, root)

    return {
        "root": root, "body": body_parts, "chambers": chambers,
        "valves": valves, "vessels": vessels, "blood_cells": blood_cells,
        "cutaway_shell": cutaway_shell, "scale": scale,
        "cutaway": bool(cutaway), "cutaway_alpha": body_alpha,
        "loc": Vector(loc),
    }


def animate_heartbeat(heart_root, bpm: float = 72.0, f0: int = 1,
                      f1: int = 120):
    """Double-beat scale pulse for a heart root (lub-dub)."""
    if isinstance(heart_root, dict):
        heart_root = heart_root.get("root")
    if heart_root is None:
        raise ValueError("animate_heartbeat needs a heart root or dict")
    fps = max(1, int(bpy.context.scene.render.fps))
    period = max(4.0, 60.0 / max(1.0, float(bpm)) * fps)
    base = Vector(heart_root.scale)

    frame = float(f0)
    while frame <= f1:
        for offset, factor in ((0.00, 1.00), (0.10, 1.065),
                               (0.25, 1.00), (0.40, 1.030), (0.55, 1.00)):
            key_frame = int(round(frame + period * offset))
            if key_frame > f1 + 1:
                break
            heart_root.scale = base * factor
            heart_root.keyframe_insert("scale", frame=key_frame)
        frame += period

    if heart_root.animation_data and heart_root.animation_data.action:
        for fcurve in heart_root.animation_data.action.fcurves:
            for keyframe in fcurve.keyframe_points:
                keyframe.interpolation = "BEZIER"
            modifier = fcurve.modifiers.new("CYCLES")
            modifier.mode_before = "REPEAT"
            modifier.mode_after = "REPEAT"
    heart_root["bru3d_heartbeat"] = (float(bpm), f0, f1)
    return heart_root


# ---------------------------------------------------------------------------
# Cell cutaway
# ---------------------------------------------------------------------------

def build_cell_cutaway(name: str = "Cell", loc=(0.0, 0.0, 0.0),
                       radius: float = 1.0):
    """Translucent cell membrane with visible nucleus and organelles."""
    radius = max(0.08, float(radius))
    root = _root(f"{name}_Root", loc)
    # A soft translucent membrane reads better than a dark rim shell on a
    # full sphere.  The old full-sphere rim looked like a black hole at small
    # contact-sheet sizes; the opaque receptor bumps now provide the edge.
    membrane_mat = make_toon_mat(f"{name}_Membrane_Mat", "#9ed8d2",
                                 ambient=0.40, alpha=0.28, pattern=None)
    nucleus_mat = _toon("#b58ad4", f"{name}_Nucleus_Mat", "#b58ad4", 0.42)
    nucleolus_mat = _toon("#7e58a8", f"{name}_Nucleolus_Mat", "#7e58a8",
                          0.38)
    mito_mat = _toon("#e78a62", f"{name}_Mito_Mat", "#e78a62", 0.42)
    er_mat = _toon("#8db7d9", f"{name}_ER_Mat", "#8db7d9", 0.40)
    golgi_mat = _toon("#e6b95c", f"{name}_Golgi_Mat", "#e6b95c", 0.42)
    ribo_mat = _toon("#5a4768", f"{name}_Ribosome_Mat", "#5a4768", 0.34)
    lyso_mat = _toon("#d46a9e", f"{name}_Lyso_Mat", "#d46a9e", 0.40)

    membrane = make_sphere(
        f"{name}_Membrane", radius=radius, loc=(0.0, 0.0, 0.0),
        segments=36, rings=20, mat=membrane_mat, outline=None, smooth=True)
    _parent_local(membrane, root)
    membrane["bru3d_cell_membrane"] = True

    receptors = []
    # Opaque receptor bumps make the translucent membrane legible.
    for index in range(10):
        angle = 2.0 * math.pi * index / 10.0
        elevation = math.radians(-18.0 + (index % 3) * 18.0)
        x = math.cos(angle) * math.cos(elevation) * radius * 0.995
        y = math.sin(angle) * math.cos(elevation) * radius * 0.995
        z = math.sin(elevation) * radius * 0.995
        receptor = make_sphere(
            f"{name}_Receptor_{index}", radius=0.042 * radius,
            loc=(x, y, z), segments=12, rings=8,
            mat=membrane_mat, outline=0.005 * radius, smooth=True)
        _parent_local(receptor, root)
        receptors.append(receptor)

    nucleus = make_sphere(
        f"{name}_Nucleus", radius=0.32 * radius,
        loc=(0.12 * radius, 0.10 * radius, 0.04 * radius),
        scale=(1.0, 0.94, 1.06), segments=24, rings=14,
        mat=nucleus_mat, outline=0.010 * radius, smooth=True)
    _parent_local(nucleus, root)
    nucleolus = make_sphere(
        f"{name}_Nucleolus", radius=0.12 * radius,
        loc=(0.18 * radius, 0.13 * radius, 0.08 * radius),
        segments=18, rings=10, mat=nucleolus_mat,
        outline=0.006 * radius, smooth=True)
    _parent_local(nucleolus, root)

    mitochondria = []
    for index, (x, y, z) in enumerate((
            (-0.44, 0.30, 0.10), (-0.30, -0.40, -0.18),
            (0.48, -0.20, 0.22))):
        mito = make_sphere(
            f"{name}_Mito_{index}", radius=0.10 * radius,
            loc=(x * radius, y * radius, z * radius),
            scale=(0.72, 1.55, 0.62), segments=18, rings=10,
            mat=mito_mat, outline=0.007 * radius, smooth=True)
        _parent_local(mito, root)
        mitochondria.append(mito)

    er_paths = []
    er_sets = [
        [(-0.40, 0.30, 0.20), (-0.16, 0.36, 0.32), (0.10, 0.32, 0.30),
         (0.32, 0.38, 0.16)],
        [(-0.34, -0.18, -0.28), (-0.08, -0.26, -0.36),
         (0.18, -0.22, -0.30), (0.36, -0.12, -0.18)],
    ]
    for index, points in enumerate(er_sets):
        local_points = [(p[0] * radius, p[1] * radius, p[2] * radius)
                        for p in points]
        er = build_pipe_or_cable(
            f"{name}_ER_{index}", local_points, radius=0.018 * radius,
            mat=er_mat, outline=0.003 * radius)
        _parent_local(er, root)
        er_paths.append(er)

    golgi = []
    for index in range(4):
        disc = make_cyl(
            f"{name}_Golgi_{index}", radius=(0.15 - index * 0.018) * radius,
            depth=0.014 * radius,
            loc=(-0.30 * radius, 0.16 * radius,
                 (-0.16 + index * 0.038) * radius),
            vertices=24, mat=golgi_mat, outline=0.004 * radius,
            smooth=True)
        _parent_local(disc, root)
        golgi.append(disc)

    ribosomes = []
    ribo_positions = [
        (-0.10, -0.52, 0.10), (0.42, 0.18, -0.24), (-0.54, -0.06, 0.16),
        (0.20, 0.46, -0.12), (-0.20, 0.50, -0.06), (0.52, 0.34, 0.16),
        (0.06, -0.16, 0.48), (-0.46, 0.20, -0.30), (0.34, -0.46, 0.02),
        (-0.02, 0.12, -0.52),
    ]
    for index, (x, y, z) in enumerate(ribo_positions):
        ribo = make_sphere(
            f"{name}_Ribosome_{index}", radius=0.014 * radius,
            loc=(x * radius, y * radius, z * radius),
            segments=10, rings=6, mat=ribo_mat, outline=None, smooth=True)
        _parent_local(ribo, root)
        ribosomes.append(ribo)

    lysosomes = []
    for index, (x, y, z) in enumerate(((0.46, 0.30, -0.22),
                                      (-0.36, -0.34, 0.30))):
        lyso = make_sphere(
            f"{name}_Lyso_{index}", radius=0.065 * radius,
            loc=(x * radius, y * radius, z * radius),
            segments=14, rings=8, mat=lyso_mat,
            outline=0.005 * radius, smooth=True)
        _parent_local(lyso, root)
        lysosomes.append(lyso)

    return {
        "root": root, "membrane": membrane, "rim": None,
        "receptors": receptors, "nucleus": nucleus,
        "nucleolus": nucleolus, "mitochondria": mitochondria,
        "er": er_paths, "golgi": golgi, "ribosomes": ribosomes,
        "lysosomes": lysosomes, "radius": radius, "loc": Vector(loc),
    }


# ---------------------------------------------------------------------------
# Gauge meter
# ---------------------------------------------------------------------------

def build_gauge_meter(name: str = "Gauge", loc=(0.0, 0.0, 0.0),
                      radius: float = 0.35):
    """Upright dial gauge with green/yellow/red zones and a keyframed needle."""
    radius = max(0.08, float(radius))
    root = _root(f"{name}_Root", loc)
    body_mat = _toon(PALETTE["light_slate"], f"{name}_Body_Mat",
                     PALETTE["light_slate"], 0.38)
    face_mat = _toon(PALETTE["warm_cream"], f"{name}_Face_Mat",
                     PALETTE["warm_cream"], 0.50)
    rim_mat = _toon(PALETTE["ink"], f"{name}_Rim_Mat", PALETTE["ink"], 0.30)
    green_mat = _toon("#5fbf7a", f"{name}_Green_Mat", "#5fbf7a", 0.55)
    amber_mat = _toon(PALETTE["amber_gold"], f"{name}_Amber_Mat",
                      PALETTE["amber_gold"], 0.55)
    red_mat = _toon(PALETTE["coral_red"], f"{name}_Red_Mat",
                    PALETTE["coral_red"], 0.55)
    needle_mat = _toon(PALETTE["coral_red"], f"{name}_Needle_Mat",
                       PALETTE["coral_red"], 0.42)
    glass_mat = make_toon_mat(f"{name}_Glass_Mat", "#bcd9f2", ambient=0.30,
                              alpha=0.10, pattern=None)

    depth = radius * 0.20
    body = make_cyl(f"{name}_Body", radius=radius * 1.06, depth=depth,
                    loc=(0.0, 0.0, 0.0),
                    rot=(math.pi / 2.0, 0.0, 0.0), vertices=48,
                    mat=body_mat, outline=0.010, smooth=True)
    _parent_local(body, root)
    face_y = -depth * 0.5 - 0.006
    face = make_cyl(f"{name}_Face", radius=radius * 0.96, depth=0.012,
                    loc=(0.0, face_y, 0.0),
                    rot=(math.pi / 2.0, 0.0, 0.0), vertices=48,
                    mat=face_mat, outline=None, smooth=True)
    _parent_local(face, root)

    rim = make_cyl(f"{name}_Bezel", radius=radius * 1.02, depth=0.035,
                   loc=(0.0, face_y + 0.010, 0.0),
                   rot=(math.pi / 2.0, 0.0, 0.0), vertices=48,
                   mat=rim_mat, outline=None, smooth=True)
    _parent_local(rim, root)
    # Open the bezel visually with a smaller face disk in front.
    face_front = make_cyl(f"{name}_Face_Front", radius=radius * 0.94,
                          depth=0.010, loc=(0.0, face_y - 0.014, 0.0),
                          rot=(math.pi / 2.0, 0.0, 0.0), vertices=48,
                          mat=face_mat, outline=None, smooth=True)
    _parent_local(face_front, root)

    zone_y = face_y - 0.022
    zones = []
    zone_specs = (
        ("Green", 130.0, 210.0, green_mat),
        ("Amber", 50.0, 130.0, amber_mat),
        ("Red", -30.0, 50.0, red_mat),
    )
    for label, a0, a1, material in zone_specs:
        zone = _arc_sector(f"{name}_Zone_{label}", radius * 0.62,
                           radius * 0.90, a0, a1, zone_y, 18, material)
        _parent_local(zone, root)
        zones.append(zone)

    ticks = []
    for index in range(17):
        angle_deg = 210.0 - 240.0 * index / 16.0
        angle = math.radians(angle_deg)
        x = math.cos(angle) * radius * 0.79
        z = math.sin(angle) * radius * 0.79
        tick = make_box(
            f"{name}_Tick_{index:02d}",
            (radius * 0.105, 0.008, radius * 0.018),
            (x, zone_y - 0.003, z),
            rot=(0.0, -angle, 0.0), mat=rim_mat, outline=None,
            bevel=0.002)
        _parent_local(tick, root)
        ticks.append(tick)

    needle_root = bpy.data.objects.new(f"{name}_Needle_Root", None)
    needle_root.empty_display_type = "PLAIN_AXES"
    needle_root.empty_display_size = 0.08
    needle_root.location = (0.0, 0.0, 0.0)
    needle_root.rotation_mode = "XYZ"
    bpy.context.scene.collection.objects.link(needle_root)
    _parent_local(needle_root, root)

    needle_y = face_y - 0.035
    needle = make_box(f"{name}_Needle", (radius * 0.035, 0.010,
                                         radius * 0.72),
                      (0.0, needle_y, radius * 0.34),
                      mat=needle_mat, outline=0.004, bevel=0.006)
    _parent_local(needle, needle_root)
    counterweight = make_box(f"{name}_Needle_Counter", (radius * 0.045,
                                                        0.010,
                                                        radius * 0.16),
                             (0.0, needle_y, -radius * 0.10),
                             mat=rim_mat, outline=0.004, bevel=0.006)
    _parent_local(counterweight, needle_root)
    hub = make_cyl(f"{name}_Needle_Hub", radius=radius * 0.062,
                   depth=0.028, loc=(0.0, needle_y - 0.010, 0.0),
                   rot=(math.pi / 2.0, 0.0, 0.0), vertices=24,
                   mat=rim_mat, outline=0.004, smooth=True)
    _parent_local(hub, root)

    glass = make_cyl(f"{name}_Glass", radius=radius * 0.945, depth=0.008,
                     loc=(0.0, needle_y - 0.028, 0.0),
                     rot=(math.pi / 2.0, 0.0, 0.0), vertices=48,
                     mat=glass_mat, outline=None, smooth=True)
    _parent_local(glass, root)
    glass["bru3d_glass"] = True

    stand = make_box(f"{name}_Stand", (radius * 0.40, radius * 0.28,
                                       radius * 0.06),
                     (0.0, 0.0, -radius * 1.15), mat=rim_mat,
                     outline=0.006, bevel=0.010)
    _parent_local(stand, root)
    stem = make_cyl(f"{name}_Stand_Stem", radius=radius * 0.06,
                    depth=radius * 0.26, loc=(0.0, 0.0, -radius * 1.02),
                    vertices=16, mat=rim_mat, outline=0.004, smooth=True)
    _parent_local(stem, root)

    return {
        "root": root, "body": body, "face": face, "face_front": face_front,
        "bezel": rim, "zones": zones, "ticks": ticks,
        "needle": needle, "needle_root": needle_root,
        "counterweight": counterweight, "hub": hub, "glass": glass,
        "stand": stand, "stem": stem, "radius": radius, "loc": Vector(loc),
    }


def set_gauge_value(needle, ratio_0_to_1: float, frame: int = 1):
    """Point a gauge needle at ``ratio_0_to_1`` (0 = left, 1 = right)."""
    if isinstance(needle, dict):
        needle = needle.get("needle_root") or needle.get("needle")
    if needle is None:
        raise ValueError("set_gauge_value needs a needle root or gauge dict")
    ratio = max(0.0, min(1.0, float(ratio_0_to_1)))
    needle.rotation_mode = "XYZ"
    needle.rotation_euler.y = math.radians(-120.0 + ratio * 240.0)
    needle.keyframe_insert("rotation_euler", index=1, frame=frame)
    if needle.animation_data and needle.animation_data.action:
        for fcurve in needle.animation_data.action.fcurves:
            for keyframe in fcurve.keyframe_points:
                keyframe.interpolation = "BEZIER"
    needle["bru3d_gauge_value"] = ratio
    return needle
