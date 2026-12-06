"""Generate the original CC0 airplane and helicopter GLB assets.

Run inside Blender 4.0+::

    blender -b --factory-startup --python tools/make_aircraft_assets.py

The two models are authored from Blender primitives, exported as binary glTF,
and dedicated to the public domain under CC0-1.0.  They are the only aircraft
in the library and are intentionally kept reproducible from this script.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


ROOT = Path('/data/data/com.termux/files/home/what-if/bru3d-blender-engine')
OUT = ROOT / 'assets' / 'vehicles'


def reset():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.curves):
        for item in list(block):
            if item.users == 0:
                block.remove(item)


def mat(name, color, metallic=0.0, roughness=0.65):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*color, 1.0)
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    return m


def add(obj, material):
    obj.data.materials.append(material)
    for poly in obj.data.polygons:
        poly.use_smooth = False
    return obj


def cube(name, location, scale, material, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return add(obj, material)


def cyl(name, location, radius, depth, material, rotation=(0, 0, 0), vertices=16):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth,
                                        location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    return add(obj, material)


def sphere(name, location, scale, material, segments=16, rings=8):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings,
                                         radius=1.0, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return add(obj, material)


def cone(name, location, radius1, radius2, depth, material, rotation=(0, 0, 0), vertices=16):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius1, radius2=radius2,
                                    depth=depth, location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    return add(obj, material)


def apply_modifier(obj, modifier):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=modifier.name)


def make_airplane():
    reset()
    white = mat('Airplane_White', (0.93, 0.94, 0.92))
    red = mat('Airplane_Red', (0.82, 0.18, 0.16))
    blue = mat('Airplane_Blue', (0.10, 0.25, 0.48))
    dark = mat('Airplane_Dark', (0.055, 0.07, 0.08))
    glass = mat('Airplane_Glass', (0.10, 0.35, 0.52), metallic=0.0, roughness=0.2)
    metal = mat('Airplane_Metal', (0.55, 0.58, 0.60), metallic=0.5, roughness=0.35)

    parts = []
    # fuselage and nose/tail cones (axis along +Y)
    parts.append(cyl('Airplane_Fuselage', (0, 0, 1.0), 0.52, 4.6, white,
                     rotation=(math.radians(90), 0, 0), vertices=24))
    parts.append(cone('Airplane_Nose', (0, -2.72, 1.0), 0.52, 0.08, 0.86, white,
                      rotation=(math.radians(-90), 0, 0), vertices=24))
    parts.append(cone('Airplane_TailCone', (0, 2.55, 1.0), 0.52, 0.16, 0.72, white,
                      rotation=(math.radians(90), 0, 0), vertices=24))
    # wing box with a gentle sweep
    parts.append(cube('Airplane_Wing', (0, -0.05, 0.93), (7.2, 1.20, 0.14), white,
                      rotation=(0, 0, math.radians(-3))))
    parts.append(cube('Airplane_WingStripe', (0, -0.05, 0.86), (7.15, 0.20, 0.06), red,
                      rotation=(0, 0, math.radians(-3))))
    parts.append(cube('Airplane_Tailplane', (0, 2.10, 1.05), (2.55, 0.58, 0.12), white,
                      rotation=(0, 0, math.radians(-4))))
    parts.append(cube('Airplane_Fin', (0, 2.37, 1.48), (0.13, 0.82, 1.05), red,
                      rotation=(math.radians(-8), 0, 0)))
    # engines under the wings
    for side in (-1, 1):
        parts.append(cyl(f'Airplane_Engine_{side}', (side * 1.75, -0.55, 0.82), 0.24, 1.05,
                         metal, rotation=(math.radians(90), 0, 0), vertices=16))
        parts.append(cyl(f'Airplane_Intake_{side}', (side * 1.75, -1.10, 0.82), 0.26, 0.08,
                         dark, rotation=(math.radians(90), 0, 0), vertices=16))
        parts.append(cyl(f'Airplane_Prop_{side}', (side * 1.75, -1.15, 0.82), 0.06, 1.10,
                         dark, rotation=(0, 0, 0), vertices=8))
    # cockpit window band and livery
    parts.append(cube('Airplane_Cockpit', (0, -1.98, 1.28), (0.72, 0.48, 0.28), glass,
                      rotation=(math.radians(8), 0, 0)))
    parts.append(cube('Airplane_BellyStripe', (0, 0.15, 0.53), (2.2, 4.5, 0.06), blue))
    parts.append(cube('Airplane_WindowBand', (0, 0.05, 1.31), (0.95, 1.55, 0.16), dark))
    # tail fin accent
    parts.append(cube('Airplane_FinAccent', (0, 2.30, 1.92), (0.16, 0.32, 0.22), white))
    # landing gear
    for x, y in ((-0.85, -0.35), (0.85, -0.35), (0, 1.85)):
        parts.append(cyl(f'Airplane_Gear_{x}_{y}', (x, y, 0.36), 0.07, 0.45, metal,
                         rotation=(0, math.radians(90), 0), vertices=12))
        parts.append(cyl(f'Airplane_Wheel_{x}_{y}', (x, y, 0.18), 0.18, 0.10, dark,
                         rotation=(math.radians(90), 0, 0), vertices=16))

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.gltf(filepath=str(OUT / 'airplane.glb'),
                               export_format='GLB', use_selection=True,
                               export_apply=True, export_yup=True)


def make_helicopter():
    reset()
    white = mat('Heli_White', (0.93, 0.94, 0.92))
    red = mat('Heli_Red', (0.82, 0.18, 0.16))
    dark = mat('Heli_Dark', (0.055, 0.07, 0.08))
    glass = mat('Heli_Glass', (0.10, 0.35, 0.52), metallic=0.0, roughness=0.18)
    metal = mat('Heli_Metal', (0.55, 0.58, 0.60), metallic=0.5, roughness=0.35)

    parts = []
    # cabin and tail boom
    parts.append(sphere('Heli_Cabin', (0, -0.25, 1.5), (0.82, 1.35, 0.78), white,
                        segments=20, rings=10))
    parts.append(cyl('Heli_Boom', (0, 2.15, 1.48), 0.16, 3.0, white,
                     rotation=(math.radians(90), 0, 0), vertices=12))
    parts.append(cone('Heli_BoomEnd', (0, 3.75, 1.48), 0.16, 0.03, 0.30, red,
                      rotation=(math.radians(90), 0, 0), vertices=12))
    # nose and cockpit glass
    parts.append(sphere('Heli_Nose', (0, -1.38, 1.45), (0.70, 0.52, 0.62), glass,
                        segments=16, rings=8))
    parts.append(cube('Heli_GlassStripe', (0, -0.90, 1.76), (1.04, 0.90, 0.30), glass,
                      rotation=(math.radians(-12), 0, 0)))
    # engine housing and exhaust
    parts.append(cube('Heli_Engine', (0, 0.52, 2.02), (0.62, 1.05, 0.32), red))
    parts.append(cyl('Heli_Exhaust', (0.42, 0.98, 1.95), 0.10, 0.48, dark,
                     rotation=(math.radians(90), 0, 0), vertices=10))
    # main rotor
    parts.append(cyl('Heli_Mast', (0, 0.10, 2.38), 0.09, 0.48, metal,
                     rotation=(0, 0, 0), vertices=12))
    for i in range(4):
        angle = math.radians(90 * i)
        parts.append(cube(f'Heli_Blade_{i}', (0, 0.10, 2.62),
                          (5.8, 0.16, 0.045), dark, rotation=(0, 0, angle)))
    parts.append(cyl('Heli_Hub', (0, 0.10, 2.62), 0.18, 0.16, red,
                     rotation=(0, 0, 0), vertices=12))
    # tail rotor
    parts.append(cyl('Heli_TailHub', (0.20, 3.55, 1.48), 0.08, 0.16, metal,
                     rotation=(0, math.radians(90), 0), vertices=10))
    for i, angle in enumerate((0, math.pi / 2)):
        parts.append(cube(f'Heli_TailBlade_{i}', (0.28, 3.55, 1.48),
                          (0.03, 0.09, 1.30), dark, rotation=(math.radians(0), angle, 0)))
    # skids and struts
    for side in (-1, 1):
        parts.append(cyl(f'Heli_Skid_{side}', (side * 0.62, -0.15, 0.32), 0.055, 2.35, metal,
                         rotation=(math.radians(90), 0, 0), vertices=10))
        for y in (-0.95, 0.65):
            parts.append(cyl(f'Heli_Strut_{side}_{y}', (side * 0.52, y, 0.70), 0.045, 0.75, metal,
                             rotation=(math.radians(15), 0, 0), vertices=8))
    # door and livery
    parts.append(cube('Heli_Door', (0, -0.48, 1.30), (0.06, 0.55, 0.58), red))
    parts.append(cube('Heli_Belly', (0, 0.02, 0.88), (0.74, 1.55, 0.08), red))

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.gltf(filepath=str(OUT / 'helicopter.glb'),
                               export_format='GLB', use_selection=True,
                               export_apply=True, export_yup=True)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    make_airplane()
    make_helicopter()
    print('wrote', OUT / 'airplane.glb', (OUT / 'airplane.glb').stat().st_size)
    print('wrote', OUT / 'helicopter.glb', (OUT / 'helicopter.glb').stat().st_size)
