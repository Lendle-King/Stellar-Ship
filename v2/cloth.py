"""Drop an oversize quilt over a rounded mattress. Cache positions, not a simulation dependency."""

from math import cos, exp, sin
from pathlib import Path

import bpy
import numpy as np

assert bpy.app.background
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene


def obstacle(pos, dim, bevel):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    o = bpy.context.object
    o.dimensions = dim
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    m = o.modifiers.new("Edge", "BEVEL")
    m.width = bevel
    m.segments = 5
    o.modifiers.new("Contact", "COLLISION")
    o.collision.thickness_outer = 0.015


obstacle((-1.725, -0.68, 0.64), (1.1, 2.55, 0.217), 0.08)
obstacle((-1.714, -0.667, 0.28), (1.135, 2.7, 0.56), 0.045)
obstacle((-2.158, -0.67, 1.2), (0.178, 2.7, 1.4), 0.035)
nx, ny = 54, 82
v = []
for j in range(ny + 1):
    for i in range(nx + 1):
        u = i / nx
        t = j / ny
        x = -2.004 + 1.139 * u + 0.024 * cos(6 * t + 2 * u) * u
        y = -1.924 + 1.982 * t + 0.072 * cos(8 * u + 4) * t + 0.024 * sin(9 * u)
        z = (
            1.03
            + 0.048 * sin(10 * u + 7 * t)
            + 0.019 * cos(17 * u - 17 * t)
            + 0.009 * sin(27 * u + 15 * t)
            + 0.009 * sin(29 * t + 5 * u)
            + 0.061 * exp(-(((t - 0.892) * 19) ** 2))
        )
        v.append((x, y, z))
faces = [
    (k, k + 1, k + nx + 2, k + nx + 1)
    for j in range(ny)
    for i in range(nx)
    for k in [j * (nx + 1) + i]
]
me = bpy.data.meshes.new("Quilt")
me.from_pydata(v, [], faces)
me.update()
o = bpy.data.objects.new("Cover", me)
s.collection.objects.link(o)
c = o.modifiers.new("Drop", "CLOTH")
cfg = c.settings
cfg.quality = 12
cfg.mass = 0.27
cfg.bending_stiffness = 4.8
cfg.tension_stiffness = 24
cfg.compression_stiffness = 22
cfg.shear_stiffness = 14
hold = o.vertex_groups.new(name="Tucked")
hold.add([j * (nx + 1) for j in range(ny + 1)], 1.0, "REPLACE")
for i in range(ny + 1):
    me.vertices[i * (nx + 1)].co.z = 0.802
cfg.vertex_group_mass = hold.name
cc = c.collision_settings
cc.use_self_collision = True
cc.self_distance_min = 0.009
cc.distance_min = 0.014
cc.collision_quality = 3
for frame in range(1, 33):
    s.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg).data
    if frame == 32:
        co = np.asarray([tuple(p.co) for p in ev.vertices], dtype="f")
        print(frame, co.min(0), co.max(0), flush=True)
        assert np.isfinite(co).all() and co[:, 2].min() > 0 and co[:, 2].max() < 1.6
        np.savez_compressed(
            Path(__file__).parent / "assets" / f"quilt{frame}.npz",
            co=co,
            nx=nx,
            ny=ny,
        )
