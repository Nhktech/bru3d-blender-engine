"""@bru3D materials — pastel toon identity, procedural surfaces, safe outlines.

Everything here is Cycles-first:

* ``make_toon_mat``        flat Toon BSDF + ambient Emission lift
* procedural patterns      tiles / brick / wood / soil_grass (never blank)
* ``flash_highlight``      keyframeable Lime Green / Coral Red glow
* ``make_outline_mat``     inverted-hull ink that ignores shadow rays
* ``add_outline``          Bevel -> Solidify (flipped normals) outline stack
"""

from __future__ import annotations

import math

import bpy

from .scene_core import hex_to_rgb, rgba

# ---------------------------------------------------------------------------
# @bru3D palette (exact hex values from the visual identity)
# ---------------------------------------------------------------------------

PALETTE = {
    "warm_cream": "#e8dfc8",
    "soft_sage": "#b9cfb8",
    "pale_mint": "#cde3d4",
    "light_slate": "#cfd8df",
    "honey_oak": "#c9884c",
    "terracotta": "#d96b43",
    "pastel_blue": "#78a8d1",
    "sage_green": "#9ec28b",
    "foliage": "#87b57a",
    "coral_red": "#e64833",
    "amber_gold": "#f2b632",
    "cyan": "#38bdf8",
    "lime_green": "#4ade80",
    "ink": "#181818",
}

LIME = PALETTE["lime_green"]
CORAL = PALETTE["coral_red"]
INK = PALETTE["ink"]

PATTERNS = ("tiles", "brick", "wood", "soil_grass")
OUTLINE_MAT_NAME = "BRU3D_Ink_Outline"
RIM_OUTLINE_MAT_NAME = "BRU3D_Ink_Rim"


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _socket(node, name):
    return node.inputs.get(name)


def _set(node, name, value):
    socket = node.inputs.get(name)
    if socket is not None:
        socket.default_value = value


def _scale_rgb(rgb, factor):
    return tuple(min(1.0, max(0.0, c * factor)) for c in rgb[:3])


def _mix_rgb(rgb_a, rgb_b, factor):
    return tuple(a * (1.0 - factor) + b * factor for a, b in zip(rgb_a[:3], rgb_b[:3]))


def _lighten(rgb, amount):
    return _mix_rgb(rgb, (1.0, 1.0, 1.0), amount)


def _darken(rgb, amount):
    return _mix_rgb(rgb, (0.0, 0.0, 0.0), amount)


def _ensure_alpha_mode(mat):
    """Best-effort alpha configuration across Blender 4.0 / 4.2."""
    for attr, value in (("blend_method", "BLEND"),
                        ("shadow_method", "HASHED"),
                        ("surface_render_method", "DITHERED")):
        if hasattr(mat, attr):
            try:
                setattr(mat, attr, value)
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Procedural patterns
# ---------------------------------------------------------------------------

def _build_pattern(nodes, links, pattern: str, base_rgb):
    """Create a procedural pattern and return ``(color_socket, bump_socket)``."""
    texcoord = nodes.new("ShaderNodeTexCoord")
    texcoord.name = "PAT_TexCoord"
    texcoord.label = "Pattern Coordinates"
    texcoord.location = (-980, 0)

    if pattern in ("tiles", "brick"):
        brick = nodes.new("ShaderNodeTexBrick")
        brick.name = f"PAT_{pattern.upper()}"
        brick.label = f"{pattern.title()} Pattern"
        brick.location = (-720, 40)
        brick.offset = 0.5
        brick.offset_frequency = 2
        brick.squash = 1.0
        brick.squash_frequency = 2
        if pattern == "tiles":
            _set(brick, "Scale", 7.0)
            _set(brick, "Mortar Size", 0.035)
            _set(brick, "Brick Width", 0.5)
            _set(brick, "Row Height", 0.5)
            _set(brick, "Bias", 0.0)
            # Low-contrast floor tiles: readable up close, but far too
            # subtle to alias into moire stripes at 360x640.
            color_a = _scale_rgb(base_rgb, 0.94)
            color_b = _scale_rgb(base_rgb, 1.02)
            mortar = _darken(base_rgb, 0.68)
        else:
            _set(brick, "Scale", 4.0)
            _set(brick, "Mortar Size", 0.05)
            _set(brick, "Brick Width", 0.62)
            _set(brick, "Row Height", 0.28)
            _set(brick, "Bias", 0.0)
            # Brick exteriors get a little more character than interiors.
            color_a = _scale_rgb(base_rgb, 0.82)
            color_b = _scale_rgb(base_rgb, 1.04)
            mortar = _lighten(base_rgb, 0.18)
        brick.inputs["Color1"].default_value = (*color_a, 1.0)
        brick.inputs["Color2"].default_value = (*color_b, 1.0)
        brick.inputs["Mortar"].default_value = (*mortar, 1.0)
        links.new(texcoord.outputs["Object"], brick.inputs["Vector"])
        return brick.outputs["Color"], brick.outputs["Fac"]

    if pattern == "wood":
        wave = nodes.new("ShaderNodeTexWave")
        wave.name = "PAT_WOOD"
        wave.label = "Wood Grain"
        wave.location = (-720, 40)
        wave.wave_type = "BANDS"
        wave.bands_direction = "X"
        wave.wave_profile = "SIN"
        _set(wave, "Scale", 2.4)
        _set(wave, "Distortion", 7.0)
        _set(wave, "Detail", 3.0)
        _set(wave, "Detail Scale", 1.4)
        _set(wave, "Detail Roughness", 0.55)
        _set(wave, "Phase Offset", 0.0)

        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.name = "PAT_WOOD_Ramp"
        ramp.location = (-480, 40)
        ramp.color_ramp.elements[0].position = 0.18
        ramp.color_ramp.elements[0].color = (*_darken(base_rgb, 0.55), 1.0)
        ramp.color_ramp.elements[1].position = 0.72
        ramp.color_ramp.elements[1].color = (*_lighten(base_rgb, 0.12), 1.0)

        links.new(texcoord.outputs["Object"], wave.inputs["Vector"])
        links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
        return ramp.outputs["Color"], wave.outputs["Fac"]

    if pattern == "soil_grass":
        noise = nodes.new("ShaderNodeTexNoise")
        noise.name = "PAT_SOIL_GRASS"
        noise.label = "Soil / Grass Noise"
        noise.location = (-720, 40)
        _set(noise, "Scale", 7.0)
        _set(noise, "Detail", 5.0)
        _set(noise, "Roughness", 0.6)
        _set(noise, "Distortion", 0.25)

        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.name = "PAT_SOIL_GRASS_Ramp"
        ramp.location = (-460, 40)
        soil = hex_to_rgb("#6b4f35")
        grass = hex_to_rgb(PALETTE["foliage"])
        ramp.color_ramp.elements[0].position = 0.34
        ramp.color_ramp.elements[0].color = (*soil, 1.0)
        ramp.color_ramp.elements[1].position = 0.58
        ramp.color_ramp.elements[1].color = (*grass, 1.0)
        mid = ramp.color_ramp.elements.new(0.48)
        mid.color = (*_mix_rgb(soil, grass, 0.5), 1.0)

        links.new(texcoord.outputs["Object"], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        return ramp.outputs["Color"], noise.outputs["Fac"]

    raise ValueError(f"Unknown pattern {pattern!r}; choose from {PATTERNS}")


def _add_bump(nodes, links, height_socket, strength: float):
    bump = nodes.new("ShaderNodeBump")
    bump.name = "PAT_Bump"
    bump.location = (-220, -180)
    _set(bump, "Strength", strength)
    _set(bump, "Distance", 0.04)
    links.new(height_socket, bump.inputs["Height"])
    return bump.outputs["Normal"]


# ---------------------------------------------------------------------------
# Toon material
# ---------------------------------------------------------------------------

def make_toon_mat(name: str, color: str, ambient: float = 0.40,
                  highlight: bool = False, alpha: float = 1.0,
                  pattern: str | None = None) -> bpy.types.Material:
    """Create a @bru3D toon material.

    Parameters
    ----------
    name      unique material name
    color     hex string (e.g. ``"#c9884c"``) or 3/4-tuple
    ambient   flat Emission mix amount (0..1)
    highlight adds ``HL_EM`` + ``HL_MIX`` nodes for ``flash_highlight``
    alpha     1.0 opaque, <1.0 Cutaway / X-Ray transparency
    pattern   ``"tiles"``, ``"brick"``, ``"wood"`` or ``"soil_grass"``
    """
    if isinstance(color, str):
        base_rgb = hex_to_rgb(color)
        base_hex = color
    else:
        base_rgb = tuple(color[:3])
        base_hex = "#%02x%02x%02x" % tuple(int(c * 255) for c in base_rgb)

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*base_rgb, alpha)
    mat["bru3d_base_color"] = base_hex
    mat["bru3d_ambient"] = float(ambient)
    mat["bru3d_alpha"] = float(alpha)
    mat["bru3d_pattern"] = pattern or "none"
    mat["bru3d_toon"] = True

    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    output.name = "OUT"
    output.location = (720, 0)

    toon = nodes.new("ShaderNodeBsdfToon")
    toon.name = "TOON"
    toon.label = "Toon BSDF"
    toon.location = (200, 160)
    _set(toon, "Color", (*base_rgb, 1.0))
    _set(toon, "Size", 0.55)
    _set(toon, "Smooth", 0.0)

    emission = nodes.new("ShaderNodeEmission")
    emission.name = "AMBIENT_EM"
    emission.label = "Flat Ambient"
    emission.location = (200, -120)
    _set(emission, "Color", (*base_rgb, 1.0))
    _set(emission, "Strength", 1.0)

    color_socket = toon.inputs["Color"]
    emission_color_socket = emission.inputs["Color"]
    bump_socket = None

    if pattern:
        pattern_color, pattern_height = _build_pattern(nodes, links, pattern, base_rgb)
        links.new(pattern_color, color_socket)
        links.new(pattern_color, emission_color_socket)
        strength = 0.08 if pattern in ("tiles", "brick") else 0.06
        bump_socket = _add_bump(nodes, links, pattern_height, strength)

    mix = nodes.new("ShaderNodeMixShader")
    mix.name = "AMBIENT_MIX"
    mix.location = (430, 60)
    _set(mix, "Fac", float(ambient))
    links.new(toon.outputs["BSDF"], mix.inputs[1])
    links.new(emission.outputs["Emission"], mix.inputs[2])

    if bump_socket is not None:
        links.new(bump_socket, toon.inputs["Normal"])

    last = mix.outputs["Shader"]
    transparent = None

    if alpha < 0.99:
        transparent = nodes.new("ShaderNodeBsdfTransparent")
        transparent.name = "ALPHA_TRANSPARENT"
        transparent.location = (430, -200)
        alpha_mix = nodes.new("ShaderNodeMixShader")
        alpha_mix.name = "ALPHA_MIX"
        alpha_mix.label = "Cutaway / X-Ray"
        alpha_mix.location = (580, 0)
        _set(alpha_mix, "Fac", float(alpha))
        links.new(transparent.outputs["BSDF"], alpha_mix.inputs[1])
        links.new(last, alpha_mix.inputs[2])
        last = alpha_mix.outputs["Shader"]
        _ensure_alpha_mode(mat)

    if highlight:
        hl_em = nodes.new("ShaderNodeEmission")
        hl_em.name = "HL_EM"
        hl_em.label = "Highlight Glow"
        hl_em.location = (430, -360)
        _set(hl_em, "Color", (*hex_to_rgb(LIME), 1.0))
        _set(hl_em, "Strength", 0.0)

        hl_mix = nodes.new("ShaderNodeMixShader")
        hl_mix.name = "HL_MIX"
        hl_mix.label = "Highlight Mix"
        hl_mix.location = (580, 120)
        _set(hl_mix, "Fac", 0.0)
        links.new(last, hl_mix.inputs[1])
        links.new(hl_em.outputs["Emission"], hl_mix.inputs[2])
        last = hl_mix.outputs["Shader"]

    # Transparent surfaces must not cast shadow-ray speckles onto themselves
    # or the floor.  The final mix makes every shadow ray see a completely
    # transparent BSDF, while camera / reflection rays keep the alpha blend.
    # This is deliberately the *last* node so highlights cannot re-introduce
    # noisy shadow energy.
    if alpha < 0.99:
        shadow_path = nodes.new("ShaderNodeLightPath")
        shadow_path.name = "ALPHA_LIGHT_PATH"
        shadow_path.location = (620, -320)
        shadow_mix = nodes.new("ShaderNodeMixShader")
        shadow_mix.name = "SHADOW_ALPHA_MIX"
        shadow_mix.label = "No Shadow Speckles"
        shadow_mix.location = (760, 0)
        # Fac=1 on shadow rays selects the transparent BSDF (input 2).
        links.new(shadow_path.outputs["Is Shadow Ray"], shadow_mix.inputs["Fac"])
        links.new(last, shadow_mix.inputs[1])
        links.new(transparent.outputs["BSDF"], shadow_mix.inputs[2])
        last = shadow_mix.outputs["Shader"]
        mat["bru3d_shadowless_alpha"] = True

    links.new(last, output.inputs["Surface"])
    return mat


# ---------------------------------------------------------------------------
# Highlight animation
# ---------------------------------------------------------------------------

def _ensure_highlight(mat: bpy.types.Material):
    """Add HL_EM / HL_MIX nodes to an existing toon material if missing."""
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    hl_em = nodes.get("HL_EM")
    hl_mix = nodes.get("HL_MIX")
    if hl_em is not None and hl_mix is not None:
        return hl_em, hl_mix

    output = nodes.get("OUT")
    hl_em = nodes.new("ShaderNodeEmission")
    hl_em.name = "HL_EM"
    hl_em.label = "Highlight Glow"
    hl_em.location = (430, -360)
    _set(hl_em, "Color", (*hex_to_rgb(LIME), 1.0))
    _set(hl_em, "Strength", 0.0)

    hl_mix = nodes.new("ShaderNodeMixShader")
    hl_mix.name = "HL_MIX"
    hl_mix.label = "Highlight Mix"
    hl_mix.location = (580, 120)
    _set(hl_mix, "Fac", 0.0)

    # Keep the alpha shadow mix at the very end of the chain.  Inserting the
    # highlight before it means shadow rays still bypass the whole surface.
    shadow = nodes.get("SHADOW_ALPHA_MIX")
    target = shadow.inputs[1] if shadow is not None else (
        output.inputs["Surface"] if output is not None else None
    )
    if target is not None:
        surface_link = target.links
        if surface_link:
            links.new(surface_link[0].from_socket, hl_mix.inputs[1])
        links.new(hl_mix.outputs["Shader"], target)
    links.new(hl_em.outputs["Emission"], hl_mix.inputs[2])
    return hl_em, hl_mix


def flash_highlight(mat: bpy.types.Material, f0: int = 1, f1: int = 10,
                    color: str = LIME, strength: float = 6.0,
                    peak: float = 1.0) -> dict:
    """Keyframe a Lime Green (or Coral Red) highlight glow on ``mat``.

    The glow rises from 0 at ``f0`` to ``peak`` at the midpoint and falls back
    to 0 at ``f1``.  Works on materials created with ``highlight=True`` and
    auto-installs the nodes on older materials.
    """
    hl_em, hl_mix = _ensure_highlight(mat)
    hl_em.inputs["Color"].default_value = (*hex_to_rgb(color), 1.0)

    mid = int(round((f0 + f1) / 2))
    for frame, value in ((f0, 0.0), (mid, float(peak)), (f1, 0.0)):
        hl_mix.inputs["Fac"].default_value = value
        hl_mix.inputs["Fac"].keyframe_insert("default_value", frame=frame)
        hl_em.inputs["Strength"].default_value = strength * value
        hl_em.inputs["Strength"].keyframe_insert("default_value", frame=frame)

    mat["bru3d_highlight_color"] = color
    return {"material": mat, "f0": f0, "f1": f1, "color": color}


def set_alpha(mat: bpy.types.Material, alpha: float, frame: int | None = None):
    """Drive Cutaway / X-Ray transparency (optionally keyframed).

    The helper can also retrofit transparency onto an opaque ``make_toon_mat``
    material.  Whenever the value drops below 0.99 the final shadow-ray bypass
    is installed, so glass, water, cutaway shells and cell membranes never
    produce noisy shadow speckles.
    """
    if not mat.use_nodes or mat.node_tree is None:
        return None
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    output = nodes.get("OUT")
    if output is None:
        return None

    alpha = float(alpha)
    shadow = nodes.get("SHADOW_ALPHA_MIX")
    transparent = nodes.get("ALPHA_TRANSPARENT")
    mix = nodes.get("ALPHA_MIX")

    if mix is None:
        # Insert the alpha blend immediately before the output (or before an
        # existing shadow bypass, if one was somehow left behind).
        target = shadow.inputs[1] if shadow is not None else output.inputs["Surface"]
        source_links = target.links
        source = source_links[0].from_socket if source_links else None

        transparent = nodes.new("ShaderNodeBsdfTransparent")
        transparent.name = "ALPHA_TRANSPARENT"
        transparent.location = (430, -200)
        mix = nodes.new("ShaderNodeMixShader")
        mix.name = "ALPHA_MIX"
        mix.label = "Cutaway / X-Ray"
        mix.location = (580, 0)
        links.new(transparent.outputs["BSDF"], mix.inputs[1])
        if source is not None:
            links.new(source, mix.inputs[2])
        links.new(mix.outputs["Shader"], target)
        _ensure_alpha_mode(mat)

    mix.inputs["Fac"].default_value = alpha
    if frame is not None:
        mix.inputs["Fac"].keyframe_insert("default_value", frame=frame)
    mat["bru3d_alpha"] = alpha

    # Ensure / remove the final shadow bypass to match the current alpha.
    shadow = nodes.get("SHADOW_ALPHA_MIX")
    if alpha < 0.99 and shadow is None:
        if transparent is None:
            transparent = nodes.get("ALPHA_TRANSPARENT")
        if transparent is None:
            transparent = nodes.new("ShaderNodeBsdfTransparent")
            transparent.name = "ALPHA_TRANSPARENT"
            transparent.location = (430, -200)
            links.new(transparent.outputs["BSDF"], mix.inputs[1])

        target = output.inputs["Surface"]
        source_links = target.links
        source = source_links[0].from_socket if source_links else None

        shadow_path = nodes.new("ShaderNodeLightPath")
        shadow_path.name = "ALPHA_LIGHT_PATH"
        shadow_path.location = (620, -320)
        shadow = nodes.new("ShaderNodeMixShader")
        shadow.name = "SHADOW_ALPHA_MIX"
        shadow.label = "No Shadow Speckles"
        shadow.location = (760, 0)
        links.new(shadow_path.outputs["Is Shadow Ray"], shadow.inputs["Fac"])
        if source is not None:
            links.new(source, shadow.inputs[1])
        links.new(transparent.outputs["BSDF"], shadow.inputs[2])
        links.new(shadow.outputs["Shader"], target)
        mat["bru3d_shadowless_alpha"] = True
    elif alpha >= 0.99 and shadow is not None:
        source_links = shadow.inputs[1].links
        if source_links:
            links.new(source_links[0].from_socket, output.inputs["Surface"])
        nodes.remove(shadow)
        leftover = nodes.get("ALPHA_LIGHT_PATH")
        if leftover is not None:
            nodes.remove(leftover)
        mat["bru3d_shadowless_alpha"] = False

    return mix


# ---------------------------------------------------------------------------
# Outline materials
# ---------------------------------------------------------------------------

def make_outline_mat() -> bpy.types.Material:
    """Cycles-safe inverted-hull ink outline material.

    * ``Geometry -> Backfacing`` renders the *inside* of the solidified shell
      as ink and leaves front faces transparent.
    * ``Light Path -> Is Shadow Ray`` forces shadow rays transparent, so the
      outline never casts black self-shadows and never turns solid black.
    """
    existing = bpy.data.materials.get(OUTLINE_MAT_NAME)
    if existing is not None:
        return existing

    mat = bpy.data.materials.new(OUTLINE_MAT_NAME)
    mat.use_nodes = True
    mat.diffuse_color = (*hex_to_rgb(INK), 1.0)
    mat["bru3d_outline"] = True
    mat["bru3d_base_color"] = INK
    _ensure_alpha_mode(mat)

    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    output.name = "OUT"
    output.location = (620, 0)

    geometry = nodes.new("ShaderNodeNewGeometry")
    geometry.name = "GEOMETRY"
    geometry.location = (-620, 180)

    light_path = nodes.new("ShaderNodeLightPath")
    light_path.name = "LIGHT_PATH"
    light_path.location = (-620, -160)

    # Solidify flips the shell normals.  The near surface is then backfacing
    # and must be transparent; the far surface is front-facing and becomes the
    # ink silhouette (it is occluded by the real mesh everywhere else).
    max_node = nodes.new("ShaderNodeMath")
    max_node.name = "SHADOW_TRANSPARENT"
    max_node.operation = "MAXIMUM"
    max_node.location = (-180, 60)
    links.new(geometry.outputs["Backfacing"], max_node.inputs[0])
    links.new(light_path.outputs["Is Shadow Ray"], max_node.inputs[1])

    ink = nodes.new("ShaderNodeEmission")
    ink.name = "INK_EM"
    ink.location = (-180, 240)
    ink.inputs["Color"].default_value = (*hex_to_rgb(INK), 1.0)
    ink.inputs["Strength"].default_value = 1.0

    transparent = nodes.new("ShaderNodeBsdfTransparent")
    transparent.name = "TRANSPARENT"
    transparent.location = (-180, -140)

    mix = nodes.new("ShaderNodeMixShader")
    mix.name = "OUTLINE_MIX"
    mix.location = (160, 40)
    links.new(max_node.outputs["Value"], mix.inputs["Fac"])
    links.new(ink.outputs["Emission"], mix.inputs[1])
    links.new(transparent.outputs["BSDF"], mix.inputs[2])

    links.new(mix.outputs["Shader"], output.inputs["Surface"])
    return mat


def make_rim_outline_mat(threshold: float = 0.12, color: str = INK) -> bpy.types.Material:
    """Silhouette-rim ink material used for curve-based pipes and cables.

    A slightly larger tube is drawn with this shader: transparent in the
    centre, ink at grazing angles.  That produces a clean outline without
    converting the animatable curve to a mesh.
    """
    existing = bpy.data.materials.get(RIM_OUTLINE_MAT_NAME)
    if existing is not None:
        return existing

    mat = bpy.data.materials.new(RIM_OUTLINE_MAT_NAME)
    mat.use_nodes = True
    mat.diffuse_color = (*hex_to_rgb(color), 1.0)
    mat["bru3d_outline"] = True
    mat["bru3d_base_color"] = color
    _ensure_alpha_mode(mat)

    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (620, 0)

    layer_weight = nodes.new("ShaderNodeLayerWeight")
    layer_weight.location = (-620, 140)
    layer_weight.inputs["Blend"].default_value = 0.5

    ramp = nodes.new("ShaderNodeMapRange")
    ramp.name = "RIM_MAP"
    ramp.location = (-380, 140)
    ramp.inputs["From Min"].default_value = threshold
    ramp.inputs["From Max"].default_value = min(0.95, threshold + 0.28)
    ramp.inputs["To Min"].default_value = 0.0
    ramp.inputs["To Max"].default_value = 1.0
    ramp.clamp = True
    links.new(layer_weight.outputs["Facing"], ramp.inputs["Value"])

    light_path = nodes.new("ShaderNodeLightPath")
    light_path.location = (-620, -200)

    max_node = nodes.new("ShaderNodeMath")
    max_node.name = "RIM_SHADOW"
    max_node.operation = "MAXIMUM"
    max_node.location = (-160, 40)
    links.new(ramp.outputs["Result"], max_node.inputs[0])
    links.new(light_path.outputs["Is Shadow Ray"], max_node.inputs[1])

    ink = nodes.new("ShaderNodeEmission")
    ink.location = (-160, 220)
    ink.inputs["Color"].default_value = (*hex_to_rgb(color), 1.0)
    ink.inputs["Strength"].default_value = 1.0

    transparent = nodes.new("ShaderNodeBsdfTransparent")
    transparent.location = (-160, -120)

    mix = nodes.new("ShaderNodeMixShader")
    mix.location = (180, 40)
    links.new(max_node.outputs["Value"], mix.inputs["Fac"])
    links.new(ink.outputs["Emission"], mix.inputs[1])
    links.new(transparent.outputs["BSDF"], mix.inputs[2])
    links.new(mix.outputs["Shader"], output.inputs["Surface"])
    return mat


# ---------------------------------------------------------------------------
# Outline geometry
# ---------------------------------------------------------------------------

def add_outline(obj: bpy.types.Object, thickness: float = 0.022,
                bevel: bool = False):
    """Attach a Cycles-safe inverted-hull outline to ``obj``.

    Adds ``Bevel (segments=1)`` (optional, for sharp boxes) followed by
    ``Solidify`` with ``offset=1.0``, ``use_flip_normals=True``,
    ``use_rim=False`` and a material offset that maps every original material
    slot onto a duplicated ink slot.  That makes the outline work identically
    on single-material primitives and multi-material GLB imports without
    covering the model in black.
    """
    if obj.type == "CURVE":
        return None
    if obj.type != "MESH":
        return None
    if obj.get("bru3d_outline"):
        return obj.modifiers.get("BRU3D_Outline")

    ink = make_outline_mat()

    if len(obj.data.materials) == 0:
        obj.data.materials.append(
            make_toon_mat(f"{obj.name}_Base", PALETTE["light_slate"])
        )

    # Duplicate the ink material once per existing slot.  Solidify adds
    # ``material_offset`` to each shell face's original material index, so a
    # mesh with N slots lands on slots N..2N-1 (all ink).
    slot_count = len(obj.data.materials)
    for _ in range(slot_count):
        obj.data.materials.append(ink)

    if bevel:
        bevel_mod = obj.modifiers.new("BRU3D_OutlineBevel", "BEVEL")
        bevel_mod.width = max(0.002, min(thickness * 0.55, 0.03))
        bevel_mod.segments = 1
        bevel_mod.limit_method = "ANGLE"
        bevel_mod.angle_limit = math.radians(40.0)

    solid = obj.modifiers.new("BRU3D_Outline", "SOLIDIFY")
    solid.thickness = float(thickness)
    solid.offset = 1.0
    solid.use_flip_normals = True
    solid.use_rim = False
    solid.material_offset = slot_count
    solid.use_quality_normals = True
    obj["bru3d_outline"] = True
    return solid


def apply_outline_to_meshes(objects, thickness: float = 0.018, bevel: bool = False):
    """Convenience wrapper: outline every mesh in an iterable."""
    modifiers = []
    for obj in objects:
        if obj.type == "MESH":
            result = add_outline(obj, thickness=thickness, bevel=bevel)
            if result is not None:
                modifiers.append(result)
    return modifiers
