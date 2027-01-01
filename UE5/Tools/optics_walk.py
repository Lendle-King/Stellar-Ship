"""Deterministic lateral move at the portal, then dolly through the central aisle."""

from math import cos, pi
from mathutils import Vector
import bpy


def render(sc, root, variant):
    sc.render.use_persistent_data = True
    sc.render.resolution_x, sc.render.resolution_y = 640, 360
    sc.cycles.samples = 4
    dest = root / "Saved" / ("Walk" + variant)
    dest.mkdir(parents=True, exist_ok=True)
    for i in range(96):
        t = (1 - cos(pi * (i % 48) / 47)) / 2
        if i < 48:
            eye = (0.31 + 0.59 * t, -0.57 + 0.19 * t, 1.64 - 0.22 * t)
            aim = (1.16, 0.24, 1.454)
            lens = 47 - 10 * t
        else:
            eye = (-0.16 + 0.35 * t, -2.95 + 1.82 * t, 1.52)
            aim = (0.09, 1.5, 1.16)
            lens = 20.7
        sc.camera.location = eye
        sc.camera.rotation_euler = (
            (Vector(aim) - sc.camera.location).to_track_quat("-Z", "Y").to_euler()
        )
        sc.camera.data.lens = lens
        sc.render.filepath = str(dest / f"{i:03d}.jpg")
        bpy.ops.render.render(write_still=True)
