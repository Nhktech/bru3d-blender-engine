"""@bru3D continuous camera choreography.

One camera, one unbroken move.  :class:`CameraRig` owns ``Cam`` and
``CamTarget`` (a ``TRACK_TO`` constraint) and bakes every frame of a waypoint
list, so there are no cuts and no interpolation surprises.

The nine adaptive modes
-----------------------
1. ``LOCKED_HOLD``            steady framing, optional breathing
2. ``FOLLOW_PATH``            tracks a moving target / object
3. ``WHIP_SWOOP``             fast curved arc, lifts over cutaway walls
4. ``ORBIT_INSPECT``          smooth arc orbit around a target
5. ``DOLLY_REVEAL``           macro push-in or hero pull-back
6. ``PLAN_TOP_DOWN``          90-degree overhead architectural view
7. ``VERT_TILT_PAN``          vertical tilt across stacked components
8. ``SIDE_PROFILE_COMPARE``   level side-on before/after comparison
9. ``MACRO_TO_MICRO_DIVE``    exterior context diving into an internal layer
"""

from __future__ import annotations

import math

import bpy
from mathutils import Vector

CAMERA_MODES = (
    "LOCKED_HOLD",
    "FOLLOW_PATH",
    "WHIP_SWOOP",
    "ORBIT_INSPECT",
    "DOLLY_REVEAL",
    "PLAN_TOP_DOWN",
    "VERT_TILT_PAN",
    "SIDE_PROFILE_COMPARE",
    "MACRO_TO_MICRO_DIVE",
)


# ---------------------------------------------------------------------------
# Easing
# ---------------------------------------------------------------------------

def ease(u: float, kind: str = "smoothstep") -> float:
    """Normalised easing on ``u`` in [0, 1]."""
    u = min(1.0, max(0.0, float(u)))
    if kind in ("linear", "none"):
        return u
    if kind == "cosine":
        return 0.5 - 0.5 * math.cos(math.pi * u)
    if kind == "ease_in":
        return u * u
    if kind == "ease_out":
        return 1.0 - (1.0 - u) * (1.0 - u)
    if kind == "smootherstep":
        return u * u * u * (u * (u * 6.0 - 15.0) + 10.0)
    # default: smoothstep / cubic bezier-like
    return u * u * (3.0 - 2.0 * u)


def _lerp(a, b, t):
    return a + (b - a) * t


def _lerp_vec(a: Vector, b: Vector, t: float) -> Vector:
    return a + (b - a) * t


def _as_vector(value, fallback=(0.0, 0.0, 1.0)) -> Vector:
    if value is None:
        return Vector(fallback)
    if isinstance(value, Vector):
        return value.copy()
    if isinstance(value, str):
        obj = bpy.data.objects.get(value)
        if obj is None:
            return Vector(fallback)
        return obj.matrix_world.translation.copy()
    if callable(value):
        return _as_vector(value(), fallback)
    if hasattr(value, "matrix_world"):
        return value.matrix_world.translation.copy()
    return Vector(value)


def _resolve_target(value, frame: int, fallback: Vector) -> Vector:
    """Resolve a target reference for a given frame."""
    if value is None:
        return fallback.copy()
    if isinstance(value, str):
        obj = bpy.data.objects.get(value)
        if obj is None:
            return fallback.copy()
        bpy.context.scene.frame_set(frame)
        return obj.matrix_world.translation.copy()
    if hasattr(value, "matrix_world"):
        bpy.context.scene.frame_set(frame)
        return value.matrix_world.translation.copy()
    if callable(value):
        return _as_vector(value(), tuple(fallback))
    return Vector(value)


def _target_offset(waypoint) -> Vector:
    return Vector(waypoint.get("target_offset", (0.0, 0.0, 0.0)))


# ---------------------------------------------------------------------------
# Camera rig
# ---------------------------------------------------------------------------

class CameraRig:
    """A camera + tracked target pair with baked waypoint choreography."""

    def __init__(self, scene=None, aspect: str = "9:16", lens: float | None = None,
                 name: str = "BRU3D"):
        self.scene = scene or bpy.context.scene
        self.aspect = aspect
        self.lens = float(lens) if lens is not None else (32.0 if aspect == "9:16" else 50.0)

        default_names = name in (None, "", "BRU3D")
        camera_name = "Cam" if default_names else f"{name}_Cam"
        target_name = "CamTarget" if default_names else f"{name}_CamTarget"

        camera_data = bpy.data.cameras.new(f"{camera_name}Data")
        camera_data.lens = self.lens
        camera_data.sensor_fit = "AUTO"
        camera_data.clip_start = 0.03
        camera_data.clip_end = 500.0

        self.cam = bpy.data.objects.new(camera_name, camera_data)
        self.target = bpy.data.objects.new(target_name, None)
        self.target.empty_display_type = "SPHERE"
        self.target.empty_display_size = 0.18

        self.scene.collection.objects.link(self.cam)
        self.scene.collection.objects.link(self.target)

        self.cam.location = (4.0, -6.0, 2.6)
        self.target.location = (0.0, 0.0, 1.0)

        constraint = self.cam.constraints.new("TRACK_TO")
        constraint.name = "BRU3D_TrackTarget"
        constraint.target = self.target
        constraint.track_axis = "TRACK_NEGATIVE_Z"
        constraint.up_axis = "UP_Y"

        self.scene.camera = self.cam
        self.cam["bru3d_camera"] = True

    # -- helpers ----------------------------------------------------------
    def look_at(self, position, target, frame: int | None = None):
        """Place the camera and target immediately (or keyframe them)."""
        position = _as_vector(position)
        target = _as_vector(target)
        self.cam.location = position
        self.target.location = target
        if frame is not None:
            self.cam.keyframe_insert("location", frame=frame)
            self.target.keyframe_insert("location", frame=frame)
        return self

    def set_lens(self, lens: float, frame: int | None = None):
        self.cam.data.lens = float(lens)
        self.lens = float(lens)
        if frame is not None:
            self.cam.data.keyframe_insert("lens", frame=frame)
        return self

    # -- waypoint evaluation ----------------------------------------------
    def evaluate_waypoints(self, waypoints, fps: int = 24):
        """Bake a single continuous camera move from a waypoint list.

        Each waypoint is a dict::

            {
                "t": 0.0,                     # seconds (or use "frame")
                "pos": (4, -6, 2.4),          # camera position
                "target": (0, 0, 1.1),        # look-at point / object name
                "mode": "WHIP_SWOOP",         # mode for the segment leaving here
                "lift": 1.4,                  # WHIP_SWOOP arc height
                "ease": "smoothstep",         # optional
                "lens": 35,                   # optional focal length
                "follow": "Actor",            # FOLLOW_PATH target object
            }

        Returns the baked samples as a list of dicts.
        """
        if not waypoints:
            return []
        if len(waypoints) == 1:
            only = waypoints[0]
            frame = self._waypoint_frame(only, 0, fps)
            self.look_at(only.get("pos", self.cam.location),
                         only.get("target", self.target.location), frame)
            return [{"frame": frame}]

        normalized = []
        for index, waypoint in enumerate(waypoints):
            wp = dict(waypoint)
            wp["_frame"] = self._waypoint_frame(waypoint, index, fps)
            wp["_pos"] = _as_vector(waypoint.get("pos"), (4.0, -6.0, 2.6))
            wp["_target"] = _as_vector(waypoint.get("target"), (0.0, 0.0, 1.0))
            normalized.append(wp)
        normalized.sort(key=lambda item: item["_frame"])

        samples = []
        for index in range(len(normalized) - 1):
            start = normalized[index]
            end = normalized[index + 1]
            f0 = int(start["_frame"])
            f1 = int(end["_frame"])
            if f1 <= f0:
                continue
            mode = (start.get("mode") or end.get("mode") or "LOCKED_HOLD").upper()
            if mode not in CAMERA_MODES:
                raise ValueError(f"Unknown camera mode {mode!r}; use {CAMERA_MODES}")

            ease_kind = start.get("ease") or end.get("ease") or "smoothstep"
            lens0 = start.get("lens", self.lens)
            lens1 = end.get("lens", lens0)

            first_frame = f0 if index == 0 else f0 + 1
            for frame in range(first_frame, f1 + 1):
                u = (frame - f0) / float(f1 - f0)
                position, target = self._sample_segment(
                    start, end, mode, u, ease_kind, frame, fps
                )
                self.cam.location = position
                self.target.location = target
                self.cam.keyframe_insert("location", frame=frame)
                self.target.keyframe_insert("location", frame=frame)

                lens = _lerp(float(lens0), float(lens1), ease(u, ease_kind))
                self.cam.data.lens = lens
                self.cam.data.keyframe_insert("lens", frame=frame)
                samples.append({
                    "frame": frame,
                    "mode": mode,
                    "pos": tuple(position),
                    "target": tuple(target),
                })

        # A final hold at the last waypoint guarantees a clean end frame.
        last = normalized[-1]
        last_frame = int(last["_frame"])
        if samples and samples[-1]["frame"] < last_frame:
            self.look_at(last["_pos"], last["_target"], last_frame)
            samples.append({"frame": last_frame, "mode": "LOCKED_HOLD",
                            "pos": tuple(last["_pos"]),
                            "target": tuple(last["_target"])})

        self._make_linear()
        self.scene.frame_end = max(self.scene.frame_end, last_frame)
        self.lens = float(normalized[-1].get("lens", self.lens))
        return samples

    # -- internals --------------------------------------------------------
    @staticmethod
    def _waypoint_frame(waypoint, index: int, fps: int) -> int:
        if "frame" in waypoint:
            return int(waypoint["frame"])
        if "t" in waypoint:
            return int(round(float(waypoint["t"]) * fps)) + 1
        return index * fps + 1

    def _sample_segment(self, start, end, mode, u, ease_kind, frame, fps):
        e = ease(u, ease_kind)
        pos0, pos1 = start["_pos"], end["_pos"]
        tgt0, tgt1 = start["_target"], end["_target"]
        position = _lerp_vec(pos0, pos1, e)
        target = _lerp_vec(tgt0, tgt1, e)

        if mode == "LOCKED_HOLD":
            breath = math.sin(2.0 * math.pi * 3.0 * u) * float(start.get("breathing", 0.008))
            position.z += breath
            target.x += math.sin(2.0 * math.pi * 2.0 * u) * breath * 0.35

        elif mode == "FOLLOW_PATH":
            follow = start.get("follow") or end.get("follow")
            if follow is not None:
                current = _resolve_target(follow, frame, tgt1)
                initial = _resolve_target(follow, int(start["_frame"]), tgt1)
                delta = current - initial
                factor = float(start.get("follow_factor", 1.0))
                position += delta * factor
                target = current + _target_offset(end)

        elif mode == "WHIP_SWOOP":
            lift = float(start.get("lift", end.get("lift", 1.5)))
            sway = float(start.get("sway", lift * 0.28))
            arc = math.sin(math.pi * u)
            position.z += arc * lift
            travel = pos1 - pos0
            flat = Vector((travel.x, travel.y, 0.0))
            if flat.length > 1e-6:
                perp = Vector((-flat.y, flat.x, 0.0)).normalized()
                position += perp * arc * sway

        elif mode == "ORBIT_INSPECT":
            center = _lerp_vec(tgt0, tgt1, e)
            rel0 = pos0 - tgt0
            rel1 = pos1 - tgt1
            angle0 = math.atan2(rel0.y, rel0.x)
            angle1 = math.atan2(rel1.y, rel1.x)
            while angle1 - angle0 > math.pi:
                angle1 -= 2.0 * math.pi
            while angle1 - angle0 < -math.pi:
                angle1 += 2.0 * math.pi
            turns = float(start.get("orbits", 0.0))
            angle = _lerp(angle0, angle1, e) + turns * 2.0 * math.pi * e
            radius = _lerp(rel0.xy.length, rel1.xy.length, e)
            height = _lerp(rel0.z, rel1.z, e)
            position = center + Vector((math.cos(angle) * radius,
                                        math.sin(angle) * radius,
                                        height))
            target = center

        elif mode == "DOLLY_REVEAL":
            dist0 = (pos0 - tgt0).length
            dist1 = (pos1 - tgt1).length
            direction = (pos1 - tgt1)
            if direction.length < 1e-6:
                direction = Vector((0.0, -1.0, 0.2))
            direction.normalize()
            push_in = dist1 < dist0
            d_ease = ease(u, "ease_in" if push_in else "ease_out")
            distance = _lerp(dist0, dist1, d_ease)
            target = _lerp_vec(tgt0, tgt1, d_ease)
            position = target + direction * distance

        elif mode == "PLAN_TOP_DOWN":
            height = float(start.get("height", end.get("height", 6.0)))
            overhead = Vector((target.x, target.y, height))
            position = _lerp_vec(position, overhead, e)
            ground = Vector((target.x, target.y, 0.0))
            target = _lerp_vec(target, ground, e)

        elif mode == "VERT_TILT_PAN":
            vertical = ease(u, "smootherstep")
            position.z = _lerp(pos0.z, pos1.z, vertical)
            target.z = _lerp(tgt0.z, tgt1.z, vertical)
            position.x = _lerp(pos0.x, pos1.x, e)
            position.y = _lerp(pos0.y, pos1.y, e)
            target.x = _lerp(tgt0.x, tgt1.x, e)
            target.y = _lerp(tgt0.y, tgt1.y, e)

        elif mode == "SIDE_PROFILE_COMPARE":
            # Level, side-on framing: camera height matches the subject.
            position.z = _lerp(pos0.z, pos1.z, e)
            target.z = _lerp(tgt0.z, tgt1.z, e)
            position.z = target.z + float(start.get("eye_height", 0.06))
            compare = float(start.get("compare_shift", 0.0))
            target.x += math.sin(math.pi * u) * compare

        elif mode == "MACRO_TO_MICRO_DIVE":
            dive = u ** 3
            position = _lerp_vec(pos0, pos1, dive)
            target = _lerp_vec(tgt0, tgt1, dive)

        return position, target

    def _make_linear(self):
        for obj in (self.cam, self.target):
            data = obj.animation_data
            if data is None or data.action is None:
                continue
            for fcurve in data.action.fcurves:
                for keyframe in fcurve.keyframe_points:
                    keyframe.interpolation = "LINEAR"


# ---------------------------------------------------------------------------
# Module-level convenience
# ---------------------------------------------------------------------------

#: A ready-made three-beat continuous move (whip swoop -> orbit -> dolly).
CAM_WAYPOINTS = [
    {"t": 0.0, "pos": (4.2, -6.0, 2.7), "target": (0.0, 0.0, 1.0),
     "mode": "WHIP_SWOOP", "lift": 1.3, "lens": 32},
    {"t": 2.0, "pos": (2.2, -3.4, 2.1), "target": (0.0, 0.0, 1.05),
     "mode": "ORBIT_INSPECT", "lens": 34},
    {"t": 4.0, "pos": (-2.4, -3.2, 1.8), "target": (0.0, 0.0, 1.05),
     "mode": "DOLLY_REVEAL", "lens": 38},
]


def build_camera(scene=None, aspect: str = "9:16") -> CameraRig:
    """Create a :class:`CameraRig` and make it the active scene camera."""
    return CameraRig(scene=scene, aspect=aspect)


def apply_cam_waypoints(scene=None, waypoints=None, fps: int = 24,
                        aspect: str = "9:16") -> CameraRig:
    """Build a rig and bake ``waypoints`` (defaults to ``CAM_WAYPOINTS``)."""
    rig = CameraRig(scene=scene, aspect=aspect)
    rig.evaluate_waypoints(waypoints or CAM_WAYPOINTS, fps=fps)
    return rig
