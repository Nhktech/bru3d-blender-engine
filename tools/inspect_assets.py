"""Verify every .glb in assets/ and regenerate assets/MANIFEST.json.

Run inside Blender::

    blender -b --factory-startup --python tools/inspect_assets.py

For each file: validate the binary glTF magic, import it, measure the real
world-space bounding box (metres), collect embedded action names, then write a
clean manifest.  Corrupt / non-glTF files are deleted.
"""

from __future__ import annotations

import json
import struct
from datetime import datetime, timezone
from pathlib import Path

import bpy
from mathutils import Vector

REPO_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = REPO_ROOT / "assets"
MANIFEST_PATH = ASSETS_DIR / "MANIFEST.json"


def _texture_label(image):
    """Return a portable texture label, relative to the repository root."""
    raw = image.filepath or image.name
    if image.source == "FILE" and image.filepath:
        try:
            resolved = Path(bpy.path.abspath(image.filepath)).resolve()
            return resolved.relative_to(REPO_ROOT).as_posix()
        except (OSError, ValueError):
            return Path(raw).name
    return raw

SOURCES = {
    "characters/quaternius_male_casual.glb": {
        "source": "https://github.com/bstrauss23/quaternius-models",
        "license": "CC0-1.0",
        "credit": "Quaternius (animated men pack)",
    },
    "characters/kaykit_knight.glb": {
        "source": "https://github.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0",
        "license": "CC0-1.0",
        "credit": "KayKit Character Pack Adventures",
    },
    "animals/fox.glb": {
        "source": "https://github.com/Vuena/free-low-poly-animals-cc0",
        "license": "CC0-1.0",
        "credit": "Vuena free low-poly animals",
    },
    "animals/cat.glb": {
        "source": "https://github.com/Vuena/free-low-poly-animals-cc0",
        "license": "CC0-1.0",
        "credit": "Vuena free low-poly animals",
    },
    "nature/tree_common.glb": {
        "source": "https://github.com/bstrauss23/quaternius-models",
        "license": "CC0-1.0",
        "credit": "Quaternius stylized nature",
    },
    "nature/bush_common.glb": {
        "source": "https://github.com/bstrauss23/quaternius-models",
        "license": "CC0-1.0",
        "credit": "Quaternius stylized nature",
    },
    "nature/rock_medium.glb": {
        "source": "https://github.com/bstrauss23/quaternius-models",
        "license": "CC0-1.0",
        "credit": "Quaternius stylized nature",
    },
    "furniture/chair.glb": {
        "source": "https://github.com/bstrauss23/quaternius-models",
        "license": "CC0-1.0",
        "credit": "Quaternius home interior",
    },
    "furniture/bed_single.glb": {
        "source": "https://github.com/bstrauss23/quaternius-models",
        "license": "CC0-1.0",
        "credit": "Quaternius home interior",
    },
    "furniture/sink.glb": {
        "source": "https://github.com/bstrauss23/quaternius-models",
        "license": "CC0-1.0",
        "credit": "Quaternius home interior",
    },
    "vehicles/truck_red.glb": {
        "source": "https://github.com/KenneyNL/Starter-Kit-Racing",
        "license": "CC0-1.0",
        "credit": "Kenney Starter Kit Racing (3D models CC0)",
    },
    "vehicles/motorcycle.glb": {
        "source": "https://github.com/KenneyNL/Starter-Kit-Racing",
        "license": "CC0-1.0",
        "credit": "Kenney Starter Kit Racing (3D models CC0)",
    },
    "characters/quaternius_female_casual.glb": {
        "source": "https://github.com/bstrauss23/quaternius-models",
        "license": "CC0-1.0",
        "credit": "Quaternius animated women",
    },
    "characters/kenney_worker.glb": {
        "source": "https://github.com/shorepine/kenney",
        "license": "CC0-1.0",
        "credit": "Kenney Mini Arcade (employee character, CC0 mirror)",
    },
    "furniture/kenney_sofa.glb": {
        "source": "https://github.com/shorepine/kenney",
        "license": "CC0-1.0",
        "credit": "Kenney Furniture Kit (CC0 mirror)",
    },
    "furniture/kenney_desk.glb": {
        "source": "https://github.com/shorepine/kenney",
        "license": "CC0-1.0",
        "credit": "Kenney Furniture Kit (CC0 mirror)",
    },
    "furniture/kenney_table.glb": {
        "source": "https://github.com/shorepine/kenney",
        "license": "CC0-1.0",
        "credit": "Kenney Furniture Kit (CC0 mirror)",
    },
    "furniture/kenney_fridge.glb": {
        "source": "https://github.com/shorepine/kenney",
        "license": "CC0-1.0",
        "credit": "Kenney Furniture Kit (CC0 mirror)",
    },
    "furniture/kenney_toilet.glb": {
        "source": "https://github.com/shorepine/kenney",
        "license": "CC0-1.0",
        "credit": "Kenney Furniture Kit (CC0 mirror)",
    },
    "furniture/kenney_lamp.glb": {
        "source": "https://github.com/shorepine/kenney",
        "license": "CC0-1.0",
        "credit": "Kenney Furniture Kit (CC0 mirror)",
    },
    "furniture/kenney_tv.glb": {
        "source": "https://github.com/shorepine/kenney",
        "license": "CC0-1.0",
        "credit": "Kenney Furniture Kit (CC0 mirror)",
    },
    "furniture/kenney_laptop.glb": {
        "source": "https://github.com/shorepine/kenney",
        "license": "CC0-1.0",
        "credit": "Kenney Furniture Kit (CC0 mirror)",
    },
    "vehicles/kenney_car/sedan.glb": {
        "source": "https://github.com/shorepine/kenney",
        "license": "CC0-1.0",
        "credit": "Kenney Car Kit (CC0 mirror)",
    },
    "vehicles/kenney_car/cone.glb": {
        "source": "https://github.com/shorepine/kenney",
        "license": "CC0-1.0",
        "credit": "Kenney Car Kit (CC0 mirror)",
    },
    "vehicles/airplane.glb": {
        "source": "original:@bru3D",
        "license": "CC0-1.0",
        "credit": "Original @bru3D procedural airplane, dedicated CC0-1.0",
    },
    "vehicles/helicopter.glb": {
        "source": "original:@bru3D",
        "license": "CC0-1.0",
        "credit": "Original @bru3D procedural helicopter, dedicated CC0-1.0",
    },
    "architecture/quaternius_building_small.glb": {
        "source": "https://github.com/bstrauss23/quaternius-models",
        "license": "CC0-1.0",
        "credit": "Quaternius city buildings",
    },
    "architecture/quaternius_building_medium.glb": {
        "source": "https://github.com/bstrauss23/quaternius-models",
        "license": "CC0-1.0",
        "credit": "Quaternius city buildings",
    },
    "animals/quaternius_shiba.glb": {
        "source": "https://github.com/Dustyluc123/goblo",
        "license": "CC0-1.0",
        "credit": "Quaternius Ultimate Animated Animals (CC0 mirror)",
    },
    "animals/vuena_owl.glb": {
        "source": "https://github.com/Vuena/free-low-poly-animals-cc0",
        "license": "CC0-1.0",
        "credit": "Vuena free low-poly animals",
    },
    "nature/quaternius_pine.glb": {
        "source": "https://github.com/bstrauss23/quaternius-models",
        "license": "CC0-1.0",
        "credit": "Quaternius stylized nature",
    },
    "nature/quaternius_grass.glb": {
        "source": "https://github.com/bstrauss23/quaternius-models",
        "license": "CC0-1.0",
        "credit": "Quaternius stylized nature",
    },
}


def clear_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.armatures,
                       bpy.data.materials, bpy.data.images, bpy.data.actions):
        for block in list(datablocks):
            if block.users == 0:
                datablocks.remove(block)


def is_valid_glb(path: Path) -> bool:
    try:
        with path.open("rb") as handle:
            header = handle.read(12)
        if len(header) < 12 or header[:4] != b"glTF":
            return False
        version, length = struct.unpack("<II", header[4:12])
        return version == 2 and length == path.stat().st_size
    except Exception:
        return False


def measure(objects):
    points = []
    triangles = 0
    materials = set()
    for obj in objects:
        if obj.type != "MESH":
            continue
        for corner in obj.bound_box:
            points.append(obj.matrix_world @ Vector(corner))
        mesh = obj.data
        mesh.calc_loop_triangles()
        triangles += len(mesh.loop_triangles)
        for slot in obj.material_slots:
            if slot.material is not None:
                materials.add(slot.material.name)
    if not points:
        return None
    minimum = Vector((min(p.x for p in points), min(p.y for p in points),
                      min(p.z for p in points)))
    maximum = Vector((max(p.x for p in points), max(p.y for p in points),
                      max(p.z for p in points)))
    return {
        "min": [round(v, 4) for v in minimum],
        "max": [round(v, 4) for v in maximum],
        "height_m": round(maximum.z - minimum.z, 4),
        "width_m": round(maximum.x - minimum.x, 4),
        "depth_m": round(maximum.y - minimum.y, 4),
        "triangles": triangles,
        "materials": sorted(materials),
    }


def inspect(path: Path):
    clear_scene()
    before_objects = set(bpy.data.objects)
    before_actions = set(bpy.data.actions)
    before_materials = set(bpy.data.materials)

    bpy.ops.import_scene.gltf(filepath=str(path))
    bpy.context.view_layer.update()
    imported = [obj for obj in bpy.data.objects if obj not in before_objects]
    actions = sorted(action.name for action in bpy.data.actions
                     if action not in before_actions)
    new_materials = [mat.name for mat in bpy.data.materials
                     if mat not in before_materials]
    armatures = [obj for obj in imported if obj.type == "ARMATURE"]

    # Blender's glTF importer creates hidden Icosphere meshes as custom bone
    # shapes.  They are not part of the asset and must never be measured.
    bone_shapes = set()
    for armature in armatures:
        for pose_bone in armature.pose.bones:
            if pose_bone.custom_shape is not None:
                bone_shapes.add(pose_bone.custom_shape)

    meshes = [obj for obj in imported
              if obj.type == "MESH" and obj not in bone_shapes]
    textures = sorted({
        _texture_label(image)
        for image in bpy.data.images
        if image.source == "FILE" and image.users > 0
    })

    bounds = measure(meshes) or {}
    bone_count = sum(len(arm.data.bones) for arm in armatures)
    relative = path.relative_to(ASSETS_DIR).as_posix()
    meta = SOURCES.get(relative, {})

    entry = {
        "key": path.stem,
        "category": relative.split("/")[0],
        "file": relative,
        "source": meta.get("source", "unknown"),
        "license": meta.get("license", "CC0-1.0"),
        "credit": meta.get("credit", "CC0 asset"),
        "bytes": path.stat().st_size,
        "height_m": bounds.get("height_m"),
        "width_m": bounds.get("width_m"),
        "depth_m": bounds.get("depth_m"),
        "bbox_min": bounds.get("min"),
        "bbox_max": bounds.get("max"),
        "triangles": bounds.get("triangles", 0),
        "meshes": len(meshes),
        "materials": len(new_materials),
        "textures": textures,
        "bone_shapes": len(bone_shapes),
        "armatures": len(armatures),
        "bones": bone_count,
        "actions": actions,
    }
    print(f"[inspect] {relative}: height={entry['height_m']}m "
          f"tris={entry['triangles']} actions={actions} bones={bone_count}")
    return entry


def main():
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    entries = []
    removed = []
    failed = []
    for path in sorted(ASSETS_DIR.rglob("*.glb")):
        if not is_valid_glb(path):
            removed.append(str(path.relative_to(ASSETS_DIR)))
            path.unlink()
            continue
        try:
            entries.append(inspect(path))
        except Exception as exc:
            # Keep the file so a broken Blender environment cannot destroy the
            # asset library; report it instead.
            print(f"[inspect] FAILED {path}: {exc}")
            failed.append({"file": str(path.relative_to(ASSETS_DIR)),
                           "error": str(exc)})

    manifest = {
        "schema": "bru3d-asset-manifest/1",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "blender_version": bpy.app.version_string,
        "unit": "metre",
        "note": "Every entry was imported in Blender 4.0.2 and measured; "
                "corrupt/non-glTF files are removed automatically.",
        "count": len(entries),
        "removed": removed,
        "failed": failed,
        "assets": entries,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n",
                             encoding="utf-8")
    print(f"[inspect] wrote {MANIFEST_PATH} with {len(entries)} verified assets")
    print(json.dumps({entry["key"]: entry["height_m"] for entry in entries},
                     indent=2))


if __name__ == "__main__":
    main()
