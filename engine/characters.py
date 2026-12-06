"""@bru3D characters — a real armature rig plus verified GLB imports.

* :class:`StylizedCharacter` builds a Blender armature (``hips``, ``torso``,
  ``head``, ``arm_L``, ``arm_R``, ``leg_L``, ``leg_R``) with smooth rounded
  limbs, an expressive visor, optional hard hat, toon clothes and ink outlines.
* :func:`spawn_glb` imports a real ``.glb`` from ``assets/``, converts every
  imported material to a @bru3D Toon material (preserving image textures) and
  adds outlines.
* :func:`play_glb_action` maps an embedded animation onto an arbitrary frame
  range with an NLA strip.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

from .materials import PALETTE, add_outline, make_toon_mat
from .scene_core import hex_to_rgb

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
MANIFEST_PATH = ASSETS_DIR / "MANIFEST.json"

BONE_NAMES = ("hips", "torso", "head", "arm_L", "arm_R", "leg_L", "leg_R")


# ---------------------------------------------------------------------------
# Asset manifest helpers
# ---------------------------------------------------------------------------

def load_manifest() -> dict:
    if not MANIFEST_PATH.exists():
        return {"assets": []}
    with MANIFEST_PATH.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def resolve_asset(asset_key_or_path) -> Path:
    """Resolve a manifest key, relative path or absolute path to a .glb."""
    value = str(asset_key_or_path)
    candidate = Path(value).expanduser()
    if candidate.is_file():
        return candidate

    relative = ASSETS_DIR / value
    if relative.is_file():
        return relative

    manifest = load_manifest()
    for entry in manifest.get("assets", []):
        if value in (entry.get("key"), entry.get("file"), Path(entry.get("file", "")).name):
            path = ASSETS_DIR / entry["file"]
            if path.is_file():
                return path

    for path in ASSETS_DIR.rglob("*.glb"):
        if value in (path.name, path.stem):
            return path
    raise FileNotFoundError(f"Could not resolve GLB asset {value!r} under {ASSETS_DIR}")


# ---------------------------------------------------------------------------
# Stylized armature character
# ---------------------------------------------------------------------------

class StylizedCharacter:
    """A rigged, outlined, expressive toon character.

    ``height`` is in metres (default 1.75).  ``loc`` is the world position of
    the character's feet.
    """

    def __init__(self, name: str = "Hero", loc=(0.0, 0.0, 0.0),
                 height: float = 1.75, hard_hat: bool = True,
                 visor: bool = True, colors: dict | None = None):
        self.name = name
        self.height = float(height)
        self.scale = self.height / 1.75
        self.loc = Vector(loc)
        self.parts = []
        self.colors = {
            "skin": PALETTE["warm_cream"],
            "shirt": PALETTE["pastel_blue"],
            "pants": PALETTE["light_slate"],
            "boots": PALETTE["ink"],
            "hat": PALETTE["amber_gold"],
            "visor": PALETTE["ink"],
            "eye": PALETTE["cyan"],
        }
        if colors:
            self.colors.update(colors)

        self.armature = self._build_armature()
        self._build_body(hard_hat=hard_hat, visor=visor)
        self.armature.location = self.loc
        self.root = self.armature
        self.armature["bru3d_character"] = name

    # -- construction ------------------------------------------------------
    def _build_armature(self):
        s = self.scale
        armature_data = bpy.data.armatures.new(f"{self.name}_Armature")
        armature = bpy.data.objects.new(f"{self.name}_Rig", armature_data)
        bpy.context.scene.collection.objects.link(armature)
        armature.show_in_front = True

        bpy.ops.object.select_all(action="DESELECT")
        armature.select_set(True)
        bpy.context.view_layer.objects.active = armature
        bpy.ops.object.mode_set(mode="EDIT")

        bones = armature_data.edit_bones

        hips = bones.new("hips")
        hips.head = (0.0, 0.0, 0.92 * s)
        hips.tail = (0.0, 0.0, 1.02 * s)

        torso = bones.new("torso")
        torso.head = (0.0, 0.0, 1.02 * s)
        torso.tail = (0.0, 0.0, 1.44 * s)
        torso.parent = hips
        torso.use_connect = True

        head = bones.new("head")
        head.head = (0.0, 0.0, 1.44 * s)
        head.tail = (0.0, 0.0, 1.74 * s)
        head.parent = torso
        head.use_connect = True

        arm_l = bones.new("arm_L")
        arm_l.head = (0.20 * s, 0.0, 1.40 * s)
        arm_l.tail = (0.23 * s, 0.0, 0.99 * s)
        arm_l.parent = torso

        arm_r = bones.new("arm_R")
        arm_r.head = (-0.20 * s, 0.0, 1.40 * s)
        arm_r.tail = (-0.23 * s, 0.0, 0.99 * s)
        arm_r.parent = torso

        # The lower-leg bone reaches all the way to the ankle (z = 0.14 m).
        # Keeping the ankle here (instead of mid-shin) is what lets the shoe
        # ride the end of the leg during every pose.
        leg_l = bones.new("leg_L")
        leg_l.head = (0.10 * s, 0.0, 0.92 * s)
        leg_l.tail = (0.10 * s, 0.0, 0.14 * s)
        leg_l.parent = hips

        leg_r = bones.new("leg_R")
        leg_r.head = (-0.10 * s, 0.0, 0.92 * s)
        leg_r.tail = (-0.10 * s, 0.0, 0.14 * s)
        leg_r.parent = hips

        bpy.ops.object.mode_set(mode="OBJECT")
        for pose_bone in armature.pose.bones:
            pose_bone.rotation_mode = "XYZ"
        return armature

    def _bind(self, obj, bone: str):
        group = obj.vertex_groups.new(name=bone)
        group.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
        modifier = obj.modifiers.new("BRU3D_Armature", "ARMATURE")
        modifier.object = self.armature
        obj.parent = self.armature
        obj.matrix_parent_inverse = self.armature.matrix_world.inverted()
        add_outline(obj, thickness=0.014 * self.scale)
        self.parts.append(obj)
        return obj

    def _shoe(self, name, size, loc, color, bone, bevel=0.0):
        """Create a shoe object parented directly to ``bone``.

        Bone-parenting keeps the shoe rigidly attached to the *ankle end* of
        the lower leg.  A skinned shoe (the old v1 behaviour) inherited the
        bone's rotation around the hip and could read as detached when the
        leg was shortened by the pose; direct bone parenting preserves the
        local ankle offset for walk / climb / sit / react.
        """
        from .world_builders import make_box
        mat = make_toon_mat(f"{self.name}_{name}_Mat", color, ambient=0.4)
        obj = make_box(f"{self.name}_{name}", size, loc, mat=mat,
                       bevel=bevel, outline=None)

        obj.parent = self.armature
        obj.parent_type = "BONE"
        obj.parent_bone = bone
        pose_bone = self.armature.pose.bones.get(bone)
        if pose_bone is not None:
            # Blender's ``BONE`` parenting anchors children at the bone
            # *tail*, not the head.  Cancel that parent matrix so the shoe
            # keeps its authored world-space ankle offset.
            parent_matrix = (
                self.armature.matrix_world
                @ pose_bone.matrix
                @ Matrix.Translation((0.0, pose_bone.length, 0.0))
            )
            obj.matrix_parent_inverse = parent_matrix.inverted()
            ankle_world = self.armature.matrix_world @ pose_bone.tail
            obj["bru3d_ankle_offset"] = tuple(
                round(v, 5) for v in (obj.matrix_world.translation - ankle_world)
            )
        obj["bru3d_shoe"] = bone
        add_outline(obj, thickness=0.014 * self.scale)
        self.parts.append(obj)
        return obj

    def _mesh_box(self, name, size, loc, color, bone, bevel=0.0, ambient=0.4):
        from .world_builders import make_box
        mat = make_toon_mat(f"{self.name}_{name}_Mat", color, ambient=ambient)
        obj = make_box(f"{self.name}_{name}", size, loc, mat=mat,
                       bevel=bevel, outline=None)
        return self._bind(obj, bone)

    def _mesh_sphere(self, name, radius, loc, color, bone, scale=(1, 1, 1),
                     ambient=0.4, smooth=True):
        from .world_builders import make_sphere
        mat = make_toon_mat(f"{self.name}_{name}_Mat", color, ambient=ambient)
        obj = make_sphere(f"{self.name}_{name}", radius, loc, scale=scale,
                          mat=mat, outline=None, smooth=smooth)
        return self._bind(obj, bone)

    def _mesh_cyl(self, name, radius, depth, loc, color, bone,
                  ambient=0.4, smooth=True):
        from .world_builders import make_cyl
        mat = make_toon_mat(f"{self.name}_{name}_Mat", color, ambient=ambient)
        obj = make_cyl(f"{self.name}_{name}", radius, depth, loc,
                       vertices=16, mat=mat, outline=None, smooth=smooth)
        return self._bind(obj, bone)

    def _build_body(self, hard_hat: bool = True, visor: bool = True):
        s = self.scale
        self._mesh_box("Pelvis", (0.30 * s, 0.22 * s, 0.20 * s),
                       (0.0, 0.0, 0.96 * s), self.colors["pants"], "hips",
                       bevel=0.04 * s)

        self._mesh_sphere("Torso", 0.19 * s, (0.0, 0.0, 1.24 * s),
                          self.colors["shirt"], "torso",
                          scale=(1.05, 0.82, 1.22))

        self._mesh_sphere("Head", 0.17 * s, (0.0, 0.0, 1.60 * s),
                          self.colors["skin"], "head",
                          scale=(1.0, 0.92, 1.06))

        for side, bone in ((1.0, "arm_L"), (-1.0, "arm_R")):
            self._mesh_cyl(f"Arm_{bone}", 0.052 * s, 0.40 * s,
                           (side * 0.215 * s, 0.0, 1.20 * s),
                           self.colors["shirt"], bone)
            self._mesh_sphere(f"Hand_{bone}", 0.058 * s,
                              (side * 0.225 * s, 0.0, 0.99 * s),
                              self.colors["skin"], bone)

        for side, bone in ((1.0, "leg_L"), (-1.0, "leg_R")):
            # Full-length trouser leg: hip (0.92 m) down to the ankle
            # (0.12 m), so the shoe at ground level is never visually adrift.
            self._mesh_cyl(f"Leg_{bone}", 0.068 * s, 0.80 * s,
                           (side * 0.10 * s, 0.0, 0.52 * s),
                           self.colors["pants"], bone)
            # Bottom face sits exactly on z = 0.0 in the rest pose.
            self._shoe(f"Foot_{bone}", (0.14 * s, 0.24 * s, 0.11 * s),
                       (side * 0.10 * s, -0.05 * s, 0.055 * s),
                       self.colors["boots"], bone, bevel=0.03 * s)

        if visor:
            visor_mat = make_toon_mat(f"{self.name}_Visor_Mat",
                                      self.colors["visor"], ambient=0.25)
            visor_obj = self._mesh_box("Visor", (0.24 * s, 0.06 * s, 0.085 * s),
                                       (0.0, -0.145 * s, 1.625 * s),
                                       self.colors["visor"], "head",
                                       bevel=0.02 * s)
            visor_obj.data.materials[0] = visor_mat
            eye_mat = make_toon_mat(f"{self.name}_Eye_Mat", self.colors["eye"],
                                    ambient=0.1)
            eye_mat.node_tree.nodes["TOON"].inputs["Color"].default_value = (
                *hex_to_rgb(self.colors["eye"]), 1.0)
            emission = eye_mat.node_tree.nodes.get("AMBIENT_EM")
            if emission is not None:
                emission.inputs["Strength"].default_value = 3.0
            for side in (1.0, -1.0):
                eye = self._mesh_sphere(
                    f"Eye_{'L' if side > 0 else 'R'}", 0.022 * s,
                    (side * 0.065 * s, -0.178 * s, 1.635 * s),
                    self.colors["eye"], "head")
                eye.data.materials[0] = eye_mat
                for modifier in list(eye.modifiers):
                    if modifier.type == "SOLIDIFY":
                        eye.modifiers.remove(modifier)

        if hard_hat:
            hat_mat = make_toon_mat(f"{self.name}_Hat_Mat", self.colors["hat"],
                                    ambient=0.35)
            brim = self._mesh_cyl("HardHat_Brim", 0.205 * s, 0.045 * s,
                                  (0.0, 0.0, 1.755 * s), self.colors["hat"], "head")
            brim.data.materials[0] = hat_mat
            dome = self._mesh_sphere("HardHat_Dome", 0.185 * s,
                                     (0.0, 0.0, 1.775 * s),
                                     self.colors["hat"], "head",
                                     scale=(1.0, 1.0, 0.62))
            dome.data.materials[0] = hat_mat

    # -- pose helpers ------------------------------------------------------
    def _pose(self, bone: str, frame: int, rotation=None, location=None,
              scale=None):
        pose_bone = self.armature.pose.bones.get(bone)
        if pose_bone is None:
            return
        if rotation is not None:
            pose_bone.rotation_mode = "XYZ"
            pose_bone.rotation_euler = rotation
            pose_bone.keyframe_insert("rotation_euler", frame=frame)
        if location is not None:
            pose_bone.location = location
            pose_bone.keyframe_insert("location", frame=frame)
        if scale is not None:
            pose_bone.scale = scale
            pose_bone.keyframe_insert("scale", frame=frame)

    def _root_key(self, frame: int, location, rotation_z: float | None = None):
        self.armature.location = location
        self.armature.keyframe_insert("location", frame=frame)
        if rotation_z is not None:
            self.armature.rotation_euler = (0.0, 0.0, rotation_z)
            self.armature.keyframe_insert("rotation_euler", frame=frame)

    def _reset_pose(self, frame: int):
        for bone in BONE_NAMES:
            self._pose(bone, frame, rotation=(0.0, 0.0, 0.0),
                       location=(0.0, 0.0, 0.0))

    # -- locomotion --------------------------------------------------------
    def walk_to(self, p0, p1, f0: int, f1: int):
        """Walk on the ground from ``p0`` to ``p1`` with a proper stride."""
        start = Vector((p0[0], p0[1], 0.0))
        end = Vector((p1[0], p1[1], 0.0))
        direction = end - start
        heading = math.atan2(direction.x, -direction.y) if direction.length > 1e-6 else 0.0

        self._root_key(f0, start, heading)
        self._root_key(f1, end, heading)

        duration = max(1, f1 - f0)
        steps = max(2, int(duration / 9))
        samples = steps * 2
        for index in range(samples + 1):
            frame = f0 + int(round(duration * index / samples))
            phase = math.pi * index
            swing = math.sin(phase)
            self._pose("leg_L", frame, rotation=(0.55 * swing, 0.0, 0.0))
            self._pose("leg_R", frame, rotation=(-0.55 * swing, 0.0, 0.0))
            self._pose("arm_L", frame, rotation=(-0.42 * swing, 0.0, 0.0))
            self._pose("arm_R", frame, rotation=(0.42 * swing, 0.0, 0.0))
            self._pose("torso", frame, rotation=(0.06 * abs(swing), 0.0, 0.0))
            self._pose("hips", frame, rotation=(0.0, 0.0, 0.04 * swing))
            self._pose("head", frame, rotation=(-0.03 * abs(swing), 0.0, 0.0))
        self._reset_pose(f1)
        return self

    def climb(self, x: float, y: float, z0: float, z1: float,
              f0: int, f1: int):
        """Climb a vertical surface with alternating arm reaches."""
        self._root_key(f0, (x, y, z0), 0.0)
        self._root_key(f1, (x, y, z1), 0.0)
        duration = max(1, f1 - f0)
        cycles = max(2, int(duration / 12))
        samples = cycles * 2
        for index in range(samples + 1):
            frame = f0 + int(round(duration * index / samples))
            phase = math.pi * index
            self._pose("arm_L", frame, rotation=(-1.9 + 0.7 * math.sin(phase), 0.0, 0.0))
            self._pose("arm_R", frame, rotation=(-1.9 - 0.7 * math.sin(phase), 0.0, 0.0))
            self._pose("leg_L", frame, rotation=(0.55 - 0.35 * math.sin(phase), 0.0, 0.0))
            self._pose("leg_R", frame, rotation=(0.55 + 0.35 * math.sin(phase), 0.0, 0.0))
            self._pose("torso", frame, rotation=(-0.12, 0.0, 0.0))
        self._reset_pose(f1)
        return self

    def sit_on(self, pos, f0: int):
        """Sit at ``pos`` (seat contact) with bent legs and a relaxed torso."""
        self._root_key(f0, (pos[0], pos[1], 0.0), 0.0)
        self._pose("leg_L", f0, rotation=(-1.35, 0.0, 0.10))
        self._pose("leg_R", f0, rotation=(-1.35, 0.0, -0.10))
        self._pose("torso", f0, rotation=(-0.12, 0.0, 0.0))
        self._pose("arm_L", f0, rotation=(0.35, 0.0, 0.25))
        self._pose("arm_R", f0, rotation=(0.35, 0.0, -0.25))
        self._pose("head", f0, rotation=(0.05, 0.0, 0.0))
        return self

    def point_at(self, target, f0: int, f1: int):
        """Aim the right arm at a world-space target and hold."""
        target = Vector(target)
        shoulder_world = self.armature.matrix_world @ Vector(
            (-0.20 * self.scale, 0.0, 1.40 * self.scale))
        local_direction = (self.armature.matrix_world.inverted().to_3x3()
                           @ (target - shoulder_world))
        if local_direction.length < 1e-6:
            return self
        local_direction.normalize()
        rest_direction = Vector((-0.03 * self.scale, 0.0, -0.41 * self.scale)).normalized()
        quaternion = rest_direction.rotation_difference(local_direction)

        pose_bone = self.armature.pose.bones.get("arm_R")
        if pose_bone is not None:
            pose_bone.rotation_mode = "QUATERNION"
            pose_bone.rotation_quaternion = quaternion
            pose_bone.keyframe_insert("rotation_quaternion", frame=f0)
            pose_bone.keyframe_insert("rotation_quaternion", frame=f1)
        self._pose("torso", f0, rotation=(0.0, 0.0, -0.18))
        self._pose("head", f0, rotation=(0.0, 0.0, -0.12))
        return self

    def react(self, kind: str, f0: int, f1: int):
        """Play a short reaction: surprise, nod, wave, shake, shrug, jump."""
        mid = int(round((f0 + f1) / 2))
        kind = kind.lower()

        if kind == "surprise":
            self._root_key(f0, self.armature.location, 0.0)
            self._root_key(mid, (self.armature.location.x,
                                 self.armature.location.y,
                                 self.armature.location.z + 0.16), 0.0)
            self._root_key(f1, (self.armature.location.x,
                                self.armature.location.y,
                                self.armature.location.z), 0.0)
            for frame in (f0, mid, f1):
                raise_arm = -2.3 if frame == mid else 0.0
                self._pose("arm_L", frame, rotation=(raise_arm, 0.0, 0.25))
                self._pose("arm_R", frame, rotation=(raise_arm, 0.0, -0.25))
                self._pose("head", frame, rotation=(-0.3 if frame == mid else 0.0, 0.0, 0.0))
                self._pose("torso", frame, rotation=(-0.1 if frame == mid else 0.0, 0.0, 0.0))

        elif kind == "nod":
            self._pose("head", f0, rotation=(0.0, 0.0, 0.0))
            self._pose("head", mid, rotation=(0.34, 0.0, 0.0))
            self._pose("head", f1, rotation=(0.0, 0.0, 0.0))

        elif kind == "shake":
            for index, frame in enumerate((f0, f0 + (f1 - f0) // 3,
                                           f0 + 2 * (f1 - f0) // 3, f1)):
                angle = 0.30 if index % 2 else -0.30
                self._pose("head", frame, rotation=(0.0, 0.0, angle if index not in (0, 3) else 0.0))

        elif kind == "wave":
            self._pose("arm_R", f0, rotation=(-2.4, 0.0, 0.0))
            for index, frame in enumerate((f0 + (f1 - f0) // 4,
                                           f0 + (f1 - f0) // 2,
                                           f0 + 3 * (f1 - f0) // 4)):
                self._pose("arm_R", frame, rotation=(-2.4, 0.0, 0.45 if index % 2 == 0 else -0.45))
            self._pose("arm_R", f1, rotation=(0.0, 0.0, 0.0))
            self._pose("head", mid, rotation=(0.0, 0.0, 0.12))

        elif kind == "shrug":
            self._pose("arm_L", mid, rotation=(0.0, 0.0, 0.85))
            self._pose("arm_R", mid, rotation=(0.0, 0.0, -0.85))
            self._pose("arm_L", f1, rotation=(0.0, 0.0, 0.0))
            self._pose("arm_R", f1, rotation=(0.0, 0.0, 0.0))
            self._pose("torso", mid, rotation=(0.0, 0.0, 0.0))

        elif kind == "jump":
            base = self.armature.location.copy()
            self._root_key(f0, base, 0.0)
            self._root_key(mid, (base.x, base.y, base.z + 0.45), 0.0)
            self._root_key(f1, base, 0.0)
            for frame in (f0, mid, f1):
                bend = -0.8 if frame == mid else 0.0
                self._pose("leg_L", frame, rotation=(bend, 0.0, 0.0))
                self._pose("leg_R", frame, rotation=(bend, 0.0, 0.0))
                self._pose("arm_L", frame, rotation=(-2.0 if frame == mid else 0.0, 0.0, 0.0))
                self._pose("arm_R", frame, rotation=(-2.0 if frame == mid else 0.0, 0.0, 0.0))
        else:
            raise ValueError("react kind must be one of: surprise, nod, wave, "
                             "shake, shrug, jump")
        return self


# ---------------------------------------------------------------------------
# GLB import + toon conversion
# ---------------------------------------------------------------------------

def _find_image_texture(material):
    if material is None or not material.use_nodes:
        return None
    for node in material.node_tree.nodes:
        if node.type == "TEX_IMAGE" and node.image is not None:
            return node.image
    return None


def _principled_base_color(material):
    if material is None or not material.use_nodes:
        return None
    for node in material.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            socket = node.inputs.get("Base Color")
            if socket is not None and not socket.is_linked:
                return tuple(socket.default_value)
    return None


def _toonify_material(material, cache: dict):
    if material is None:
        return make_toon_mat("Toon_Default", PALETTE["light_slate"])
    if material.get("bru3d_toon"):
        return material
    if material.name in cache:
        return cache[material.name]

    image = _find_image_texture(material)
    base = _principled_base_color(material)

    if image is not None:
        mat = bpy.data.materials.new(f"Toon_{material.name}")
        mat.use_nodes = True
        mat["bru3d_toon"] = True
        mat["bru3d_source_texture"] = image.name
        tree = mat.node_tree
        nodes = tree.nodes
        links = tree.links
        nodes.clear()

        output = nodes.new("ShaderNodeOutputMaterial")
        output.location = (600, 0)
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.location = (-620, 120)
        uv = nodes.new("ShaderNodeTexCoord")
        uv.location = (-840, 120)
        toon = nodes.new("ShaderNodeBsdfToon")
        toon.location = (160, 140)
        toon.inputs["Size"].default_value = 0.55
        toon.inputs["Smooth"].default_value = 0.0
        emission = nodes.new("ShaderNodeEmission")
        emission.location = (160, -140)
        emission.inputs["Strength"].default_value = 1.0
        mix = nodes.new("ShaderNodeMixShader")
        mix.location = (400, 20)
        mix.inputs["Fac"].default_value = 0.35

        links.new(uv.outputs["UV"], tex.inputs["Vector"])
        links.new(tex.outputs["Color"], toon.inputs["Color"])
        links.new(tex.outputs["Color"], emission.inputs["Color"])
        links.new(toon.outputs["BSDF"], mix.inputs[1])
        links.new(emission.outputs["Emission"], mix.inputs[2])
        links.new(mix.outputs["Shader"], output.inputs["Surface"])
        cache[material.name] = mat
        return mat

    color = base[:3] if base is not None else hex_to_rgb(PALETTE["light_slate"])
    mat = make_toon_mat(f"Toon_{material.name}", color, ambient=0.35)
    mat["bru3d_source_material"] = material.name
    cache[material.name] = mat
    return mat


def _convert_meshes_to_toon(objects, cache=None):
    cache = cache if cache is not None else {}
    converted = []
    for obj in objects:
        if obj.type != "MESH":
            continue
        for slot in obj.material_slots:
            slot.material = _toonify_material(slot.material, cache)
        converted.append(obj)
    return converted


def _world_bbox(objects):
    points = []
    for obj in objects:
        if obj.type != "MESH":
            continue
        for corner in obj.bound_box:
            points.append(obj.matrix_world @ Vector(corner))
    if not points:
        return None
    min_corner = Vector((min(p.x for p in points),
                         min(p.y for p in points),
                         min(p.z for p in points)))
    max_corner = Vector((max(p.x for p in points),
                         max(p.y for p in points),
                         max(p.z for p in points)))
    return min_corner, max_corner


def spawn_glb(asset_key_or_path, loc=(0.0, 0.0, 0.0), scale: float = 1.0,
              rotation=(0.0, 0.0, 0.0), toon: bool = True,
              outline: float = 0.015):
    """Import a verified ``.glb`` and turn it into a @bru3D toon actor.

    ``asset_key_or_path`` may be a key from ``assets/MANIFEST.json``, a path
    relative to ``assets/`` or an absolute path.  Returns the root object.
    """
    path = resolve_asset(asset_key_or_path)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    imported = [obj for obj in bpy.data.objects if obj not in before]

    if not imported:
        raise RuntimeError(f"GLB import produced no objects: {path}")

    # The glTF importer adds hidden Icosphere meshes as custom bone shapes.
    # Remove them so they never render or pollute the toon conversion.
    armatures = [obj for obj in imported if obj.type == "ARMATURE"]
    bone_shapes = set()
    for armature in armatures:
        for pose_bone in armature.pose.bones:
            if pose_bone.custom_shape is not None:
                bone_shapes.add(pose_bone.custom_shape)
    for shape in bone_shapes:
        if shape in imported:
            imported.remove(shape)
        try:
            bpy.data.objects.remove(shape, do_unlink=True)
        except Exception:
            pass

    roots = [obj for obj in imported if obj.parent is None]
    if len(roots) == 1:
        root = roots[0]
    else:
        root = bpy.data.objects.new(f"{path.stem}_Root", None)
        bpy.context.scene.collection.objects.link(root)
        for child in roots:
            child.parent = root

    base_scale = root.scale.copy()
    base_rotation = root.rotation_euler.copy()
    root.location = loc
    root.rotation_euler = (base_rotation.x + rotation[0],
                           base_rotation.y + rotation[1],
                           base_rotation.z + rotation[2])
    root.scale = (base_scale.x * scale, base_scale.y * scale,
                  base_scale.z * scale)
    bpy.context.view_layer.update()
    root["bru3d_asset_key"] = path.stem
    root["bru3d_source"] = str(path)

    meshes = [obj for obj in imported if obj.type == "MESH"]
    if toon:
        _convert_meshes_to_toon(meshes)

    if outline and outline > 0.0:
        local_outline = float(outline) / max(0.001, float(scale))
        for mesh in meshes:
            add_outline(mesh, thickness=local_outline)

    bounds = _world_bbox(meshes)
    if bounds is not None:
        root["bru3d_height_m"] = round(bounds[1].z - bounds[0].z, 4)

    armatures = [obj for obj in imported if obj.type == "ARMATURE"]
    if armatures:
        root["bru3d_armature"] = armatures[0].name

    return root


def play_glb_action(obj, action_name: str, f0: int, f1: int,
                    loop: bool = True):
    """Play an embedded GLB action on ``obj`` between ``f0`` and ``f1``.

    Uses an NLA strip so the action can be retimed without touching its
    original keyframes.  Returns the created strip (or ``None``).
    """
    if f1 <= f0:
        raise ValueError("f1 must be greater than f0")

    armature = None
    if getattr(obj, "type", None) == "ARMATURE":
        armature = obj
    elif hasattr(obj, "children"):
        for child in obj.children_recursive:
            if child.type == "ARMATURE":
                armature = child
                break
    if armature is None and getattr(obj, "parent", None) is not None:
        if obj.parent.type == "ARMATURE":
            armature = obj.parent
    if armature is None:
        raise RuntimeError("No armature found for play_glb_action")

    action = bpy.data.actions.get(action_name)
    if action is None:
        lowered = action_name.lower()
        for candidate in bpy.data.actions:
            if lowered in candidate.name.lower():
                action = candidate
                break
    if action is None:
        raise KeyError(f"Action {action_name!r} not found on {armature.name}")

    armature.animation_data_create()
    for track in armature.animation_data.nla_tracks:
        track.mute = True
    track = armature.animation_data.nla_tracks.new()
    track.name = action.name
    strip = track.strips.new(action.name, int(f0), action)
    strip.action_frame_start = action.frame_range[0]
    strip.action_frame_end = action.frame_range[1]
    strip.frame_start = float(f0)
    strip.frame_end = float(f1)
    strip.extrapolation = "HOLD"
    if loop:
        source = max(1e-3, action.frame_range[1] - action.frame_range[0])
        strip.repeat = max(1.0, (f1 - f0) / source)
    armature.animation_data.action = None
    bpy.context.scene.frame_end = max(bpy.context.scene.frame_end, int(f1))
    return strip


def list_glb_actions(path_or_key) -> list:
    """Import a GLB temporarily and return its embedded action names."""
    path = resolve_asset(path_or_key)
    before_objects = set(bpy.data.objects)
    before_actions = set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=str(path))
    actions = sorted(action.name for action in bpy.data.actions
                     if action not in before_actions)
    imported = [obj for obj in bpy.data.objects if obj not in before_objects]
    for obj in imported:
        bpy.data.objects.remove(obj, do_unlink=True)
    for action in list(bpy.data.actions):
        if action not in before_actions and action.users == 0:
            bpy.data.actions.remove(action)
    return actions
