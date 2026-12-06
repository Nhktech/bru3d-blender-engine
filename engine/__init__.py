"""@bru3D Toon Animation Engine for Blender 4.0 – 4.2+.

Import inside Blender::

    from engine import scene_core, materials, camera_rig
    from engine import world_builders, characters, overlays_3d, render_runner
"""

__version__ = "1.0.0"
__author__ = "@bru3D"

from . import (  # noqa: F401
    camera_rig,
    characters,
    materials,
    overlays_3d,
    render_runner,
    scene_core,
    world_builders,
)

__all__ = [
    "scene_core",
    "materials",
    "camera_rig",
    "world_builders",
    "characters",
    "overlays_3d",
    "render_runner",
]
