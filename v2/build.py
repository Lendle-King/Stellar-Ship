"""Blender 4.3, run in a clean background session. All dimensions in metres."""

import json
import os
import random
from math import cos, pi, sin
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
cfg = json.loads((ROOT / "room.json").read_text(encoding="utf8"))
assert bpy.app.background, (
    "Use blender -b --factory-startup. Do not run in a live file."
)
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.unit_settings.system = "METRIC"
R = cfg["width"] / 2
H = cfg["height"]
Y = cfg["front"]
B = cfg["back"]
D = cfg["desk_z"]
Z = cfg["bed_z"]
rng = random.Random(cfg["seed"])
M = {}
g = None


def group(name):
    global g
    g = bpy.data.collections.new(name)
    s.collection.children.link(g)


def mat(name, hex, metal=0, rough=0.48, emit=0, bump=0):
    c = tuple((int(hex[i : i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)) + (1,)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = c
    M[name] = m
    b = m.node_tree.nodes.get("Principled BSDF")
    p = b.inputs
    p["Base Color"].default_value = c
    p["Roughness"].default_value = rough
    p["Metallic"].default_value = metal
    if emit:
        p["Emission Color"].default_value = c
        p["Emission Strength"].default_value = emit
    if bump:
        nd = m.node_tree.nodes.new
        link = m.node_tree.links.new
        tex = nd("ShaderNodeTexCoord")
        tex.location = (-870, -200)
        noise = nd("ShaderNodeTexNoise")
        noise.location = (-620, -200)
        noise.inputs["Scale"].default_value = 310 if bump > 0.15 else 165
        link(tex.outputs["Object"], noise.inputs["Vector"])
        bn = nd("ShaderNodeBump")
        bn.location = (-300, -200)
        bn.inputs["Strength"].default_value = bump
        bn.inputs["Distance"].default_value = 0.0012
        link(noise.outputs["Fac"], bn.inputs["Height"])
        link(bn.outputs["Normal"], p["Normal"])


for a in [
    ("Ivory", "d6d3c9", 0, 0.37, 0, 0.055),
    ("Pearl", "abaea9", 0, 0.43),
    ("Slate", "474747", 0.08, 0.313, 0, 0.085),
    ("Trim", "252d32", 0.65, 0.34),
    ("Seal", "151b20", 0, 0.68),
    ("Alloy", "b5b6b4", 1, 0.265),
    ("Titanium", "717d85", 1, 0.36),
    ("Brass", "bd8458", 0.88, 0.31),
    ("Clay", "a45632", 0, 0.5),
    ("Linen", "b49c80", 0, 0.84),
    ("Sage", "5a6658", 0, 0.78),
    ("Wool", "48545a", 0, 0.84),
    ("Pillow", "eee2cb", 0, 0.88),
    ("Warm", "ffbf81", 0, 0.37, 3),
    ("Panel", "ffddb4", 0, 0.4, 2.6),
    ("Ink", "13232a", 0, 0.29, 0.4),
    ("Mint", "98dfc6", 0, 0.32, 0.96),
    ("UI", "47626a", 0, 0.35, 0.6),
    ("Paper", "e4d8bd"),
    ("Night", "060b14", 0, 1, 0.35),
    ("Star", "bbd8ff", 0, 0.6, 2.5),
    ("Leaf", "5a7742"),
]:
    mat(*a)


def mesh(name, v, f, m, bevel=0, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.update()
    ob = bpy.data.objects.new(name, me)
    g.objects.link(ob)
    me.materials.append(M[m])
    if bevel:
        b = ob.modifiers.new("Radius", "BEVEL")
        b.width = bevel
        b.segments = 2 if bevel <= 0.003 else 3 if bevel < 0.009 else 5
        b.harden_normals = True
        w = ob.modifiers.new("Normals", "WEIGHTED_NORMAL")
        w.keep_sharp = True
    if smooth or bevel:
        for p in me.polygons:
            p.use_smooth = True
    return ob


def box(tag, xyz, dim, m, b=0.006, rot=(0, 0, 0)):
    x, y, z = [a / 2 for a in dim]
    assert min(x, y, z) > 0, tag
    v = [
        (-x, -y, -z),
        (x, -y, -z),
        (x, y, -z),
        (-x, y, -z),
        (-x, -y, -z + 2 * z),
        (x, -y, z),
        (x, y, z),
        (-x, y, z),
    ]
    ob = mesh(
        tag,
        v,
        [
            (3, 2, 1, 0),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (1, 2, 6, 5),
            (2, 3, 7, 6),
            (3, 0, 4, 7),
        ],
        m,
        min(b, 0.94 * min(x, y, z)),
    )
    ob.location = xyz
    ob.rotation_euler = rot
    return ob


def cyl(tag, xyz, r, h, m, axis="Z", n=32, b=0.002):
    v = [
        (r * cos(i * 2 * pi / n), r * sin(i * 2 * pi / n), a * h / 2)
        for a in [-1, 1]
        for i in range(n)
    ]
    f = [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [
        (i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)
    ]
    ob = mesh(tag, v, f, m, min(b, h * 0.4, r * 0.38))
    ob.location = xyz
    ob.rotation_euler = {"Z": (0, 0, 0), "X": (0, pi / 2, 0), "Y": (pi / 2, 0, 0)}[axis]
    return ob


def pin(x, y, z, axis="Y"):
    cyl("Torx", (x, y, z), 0.012, 0.004, "Titanium", axis, 12, 0.001)
    cyl("Socket", (x, y, z), 0.005, 0.005, "Seal", axis, 6, 0)


def ring(name, y, w, h, cz, r, t, dep, m):
    # Extruded continuous rounded rectangle in the XZ plane.
    v = []
    f = []
    for yy in (y - dep / 2, y + dep / 2):
        for q in (0, t):
            for k, (a, b) in enumerate([(1, 1), (-1, 1), (-1, -1), (1, -1)]):
                for j in range(9):
                    u = (k + j / 8) * pi / 2
                    v.append(
                        (
                            a * (w / 2 - r) + (r - q) * cos(u),
                            yy,
                            cz + b * (h / 2 - r) + (r - q) * sin(u),
                        )
                    )
    n = len(v) // 4
    for i in range(n):
        j = (i + 1) % n
        for a, b in [(0, 1), (1, 3), (3, 2), (2, 0)]:
            f.append((a * n + i, a * n + j, b * n + j, b * n + i))
    return mesh(name, v, f, m, min(0.008, t * 0.25))


def sheet(tag, n, k, fn, m, thick):
    v = [fn(i / n, j / k) for j in range(k + 1) for i in range(n + 1)]
    f = [
        (a, a + 1, a + n + 2, a + n + 1)
        for j in range(k)
        for i in range(n)
        for a in [j * (n + 1) + i]
    ]
    o = mesh(tag, v, f, m, 0, True)
    if thick:
        mod = o.modifiers.new("Hem", "SOLIDIFY")
        mod.thickness = thick
        mod = o.modifiers.new("Edge", "BEVEL")
        mod.width = thick * 0.32
        mod.segments = 3
        mod.angle_limit = 0.94
    return o


# Local metric texture space: keep fibre and brushing sizes fixed across components.
assets = ROOT / "assets"
with bpy.data.libraries.load(str(assets / "library.blend"), link=False) as (src, dst):
    dst.objects = src.objects
lib = {ob.name: ob for ob in dst.objects}


def place(name, pos, scale, material=None, yaw=0):
    base = lib[name]
    ob = base.copy()
    ob.data = base.data.copy()
    g.objects.link(ob)
    ob.location = pos
    ob.rotation_mode = "XYZ"
    ob.rotation_euler = (0, 0, yaw)
    ob.scale = scale
    if material:
        ob.data.materials.clear()
        ob.data.materials.append(M[material])
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0001)
        bm.to_mesh(ob.data)
        bm.free()
        if name == "pillow_03":
            for v in ob.data.vertices:
                v.co.x *= 0.96
                v.co.z -= 0.078 * (v.co.x / 0.24) ** 4 * max(0, v.co.z / 0.3)
            ob.data.update()
        for p in ob.data.polygons:
            p.use_smooth = True
        sub = ob.modifiers.new("Fabric finish", "SUBSURF")
        sub.levels = 1
        sub.render_levels = 2
    return ob


mat("Cover", "5b644f", 0, 0.85)
mat("Leather", "87472a", 0, 0.48, 0, 0.11)
mat("Stud", "8b8b86", 0.98, 0.29)
mat("Mat", "272b2d", 0, 0.57, 0, 0.11)
mat("Glow", "ffbc75", 0, 0.5, 5.2)
mat("Lacquer", "867b6e", 0.08, 0.33)


def surface(key, filename, repeat, bump, metal=False):
    tree = M[key].node_tree

    def add(id, x, y):
        o = tree.nodes.new("ShaderNode" + id)
        o.location = (x, y)
        return o

    link = tree.links.new
    t = add("TexCoord", -1240, 180)
    vec = add("VectorMath", -1040, 180)
    vec.operation = "MULTIPLY"
    vec.inputs[1].default_value = repeat
    link(t.outputs["Object"], vec.inputs[0])
    tex = add("TexImage", -800, 180)
    tex.image = bpy.data.images.load(str(assets / filename), check_existing=True)
    tex.image.colorspace_settings.name = "Non-Color"
    tex.projection = "BOX"
    tex.projection_blend = 0.3
    link(vec.outputs[0], tex.inputs[0])
    bs = tree.nodes.get("Principled BSDF").inputs
    b = add("Bump", -350, -320)
    b.inputs["Distance"].default_value = 0.0016
    b.inputs["Strength"].default_value = bump
    link(tex.outputs[0], b.inputs["Height"])
    link(b.outputs[0], bs["Normal"])
    if metal:
        ramp = add("MapRange", -370, 360)
        ramp.inputs[3].default_value = 0.115
        ramp.inputs[4].default_value = 0.45
        link(tex.outputs[0], ramp.inputs[0])
        link(ramp.outputs[0], bs["Roughness"])
        if "Anisotropic" in bs:
            bs["Anisotropic"].default_value = 0.41
    else:
        tint = add("MixRGB", -325, 380)
        tint.blend_type = "MULTIPLY"
        tint.inputs[0].default_value = 0.78
        tint.inputs[1].default_value = bs["Base Color"].default_value[:]
        link(tex.outputs[0], tint.inputs[2])
        link(tint.outputs[0], bs["Base Color"])
        bs["Sheen Weight"].default_value = 0.24
        bs["Sheen Roughness"].default_value = 0.58


surface("Alloy", "metal.png", (3.4, 0.82, 3.4), 0.15, True)
for name in ["Sage", "Linen", "Pillow", "Wool", "Cover"]:
    wool = name in ["Cover", "Wool"]
    surface(
        name,
        ("wool_boucle" if wool else "cotton_jersey") + "_diff_1k.jpg",
        (1.78,) * 3 if wool else (2.7,) * 3,
        0.46 if wool else 0.37,
    )


def wire(name, points, r, m, closed=False):
    path = bpy.data.curves.new(name, "CURVE")
    path.dimensions = "3D"
    path.bevel_depth = r
    path.bevel_resolution = 1 if r < 0.002 else 3
    line = path.splines.new("POLY")
    line.points.add(len(points) - 1)
    for k, v in enumerate(points):
        line.points[k].co = (*v, 1)
    line.use_cyclic_u = closed
    ob = bpy.data.objects.new(name, path)
    g.objects.link(ob)
    path.materials.append(M[m])
    return ob


def label(name, txt, pos, h, m, rot=(pi / 2, 0, 0)):
    f = bpy.data.curves.new(name, "FONT")
    f.body = txt
    f.size = h
    f.align_x = "CENTER"
    f.align_y = "CENTER"
    ob = bpy.data.objects.new(name, f)
    g.objects.link(ob)
    ob.location = pos
    ob.rotation_euler = rot
    f.materials.append(M[m])
    return ob


group("Deck")
box("DeckCore", (0, (Y + B) / 2, -0.09), (2 * R + 0.22, Y - B + 0.4, 0.13), "Seal")
for i in range(5):
    for j in range(7):
        a = 2 * R / 5
        d = (Y - B) / 7
        x = -R + (i + 0.5) * a
        y = B + (j + 0.5) * d
        box("Tile", (x, y, -0.015), (a - 0.006, d - 0.006, 0.03), "Slate", 0.003)
for x in (-1.04, 1.04):
    box("Spine", (x, -0.3, 0.001), (0.032, 6.64, 0.004), "Titanium")
    box("Inlay", (x, -0.3, 0.003), (0.006, 6.64, 0.002), "Seal")
group("Ceiling")
box("Liner", (0, (Y + B) / 2, H + 0.07), (2 * R, Y - B, 0.14), "Trim")
for i in range(6):
    a = (Y - B) / 6
    y = B + (i + 0.5) * a
    for x in [-1.56, 0, 1.56]:
        box("Hatch", (x, y, H - 0.025), (1.47, a - 0.009, 0.055), "Ivory", 0.012)
    for x in [-0.78, 0.78]:
        box("Housing", (x, y, H - 0.05), (0.086, a - 0.024, 0.034), "Alloy")
        box("Diffuser", (x, y, H - 0.069), (0.057, a - 0.083, 0.008), "Panel")
for side, name in [(-1, "Port"), (1, "Starboard")]:
    group(name)
    box(
        "Shell",
        (side * (R + 0.09), (Y + B) / 2, H / 2),
        (0.18, Y - B + 0.12, H),
        "Trim",
    )
    for i in range(8):
        y = B + (i + 0.5) * (Y - B) / 8
        a = (Y - B) / 8 - 0.009
        for z, h in [(0.32, 0.623), (1.27, 1.25), (2.36, 0.90)]:
            box("Cassette", (side * (R - 0.027), y, z), (0.054, a, h), "Ivory", 0.012)
            for v in [-1, 1]:
                pin(side * (R - 0.054), y + v * (a / 2 - 0.044), z + h / 2 - 0.047, "X")
        box("Lock", (side * (R - 0.057), y, 1.993), (0.013, 0.18, 0.034), "Titanium")
        box("Recess", (side * (R - 0.067), y, 1.993), (0.01, 0.13, 0.019), "Seal")
    box("Sill", (side * (R - 0.042), -0.30, 0.094), (0.11, 6.7, 0.185), "Titanium")
    box("Track", (side * (R - 0.1), -0.3, 0.124), (0.01, 6.66, 0.016), "Warm")
group("Aft")
box("Bulkhead", (0, B - 0.09, H / 2), (2 * R, 0.18, H), "Pearl")


# Local profiles for pressure frames, rounded consoles and articulated hardware.
def profile(name, points, y, depth, m, bevel=0.004, horizontal=False):
    n = len(points)
    verts = [
        (x, z, v) if horizontal else (x, v, z)
        for v in [y - depth / 2, y + depth / 2]
        for x, z in points
    ]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    faces += [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    ob = mesh(name, verts, faces, m, bevel)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def rounded(name, x, y, z, w, d, h, r, m, b=0.005):
    outline = []
    for j, (a, c) in enumerate([(1, 1), (-1, 1), (-1, -1), (1, -1)]):
        for i in range(11):
            t = (j + i / 10) * pi / 2
            outline.append(
                (x + a * (w / 2 - r) + r * cos(t), y + c * (d / 2 - r) + r * sin(t))
            )
    return profile(name, outline, z, h, m, b, True)


def link(name, a, b, width, depth, m, r=0.004):
    a, b = Vector(a), Vector(b)
    ob = box(name, (a + b) / 2, (width, depth, (b - a).length), m, r)
    ob.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    return ob


def pipe(name, a, b, r, m):
    a, b = Vector(a), Vector(b)
    ob = cyl(name, (a + b) / 2, r, (b - a).length, m, n=20, b=0.001)
    ob.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    return ob


def conduit(name, points, r, m):
    path = bpy.data.curves.new(name, "CURVE")
    path.dimensions = "3D"
    path.resolution_u = 8
    path.bevel_depth = r
    path.bevel_resolution = 3
    spline = path.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for pt, co in zip(spline.bezier_points, points):
        pt.co = co
        pt.handle_left_type = "AUTO"
        pt.handle_right_type = "AUTO"
    ob = bpy.data.objects.new(name, path)
    g.objects.link(ob)
    path.materials.append(M[m])
    return ob


group("Portal")
# Continuous pressure sill and segmented jambs. Expose the seal section at the throat.
box("Lintel", (0, 0.86, 2.688), (4.59, 0.61, 0.316), "Ivory", 0.028)
for side in [-1, 1]:
    box(
        "Pressure web",
        (side * 1.803, 0.873, 1.342),
        (0.993, 0.641, 2.69),
        "Pearl",
        0.028,
    )
    for i in range(3):
        box(
            "Service hatch",
            (side * 1.817, 0.532, 0.452 + i * 0.906),
            (0.874, 0.083, 0.897),
            "Ivory",
            0.021,
        )
    # Knees at the corners of the frame carry into the overhead beam.
    profile(
        "Knee",
        [
            (side * x, z)
            for x, z in [
                (0.96, 2.59),
                (1.32, 2.23),
                (1.55, 2.085),
                (1.55, 2.746),
                (0.96, 2.746),
            ]
        ],
        0.851,
        0.601,
        "Pearl",
        0.016,
    )


def frame(name, w, top, c, t, y, dep, mat):
    # Hollow profiled extrusion, straight bevels spliced into both jambs.
    def contour(q):
        x = w - q
        z = top - q
        k = c - q * 0.586
        return [
            (-x, -0.15),
            (x, -0.15),
            (x, z - k),
            (x - k, z),
            (-x + k, z),
            (-x, z - k),
        ]

    n = 6
    v = [
        (x, p, z)
        for p in (y - dep / 2, y + dep / 2)
        for q in (0, t)
        for x, z in contour(q)
    ]
    f = []
    for i in range(n):
        j = (i + 1) % n
        for a, b in [(0, 1), (1, 3), (3, 2), (2, 0)]:
            f.append((a * n + i, a * n + j, b * n + j, b * n + i))
    return mesh(name, v, f, mat, min(0.012, t * 0.28))


frame("Pressure surround", 1.375, 2.718, 0.291, 0.158, 0.752, 0.708, "Ivory")
frame("Isolation groove", 1.224, 2.567, 0.199, 0.025, 0.789, 0.726, "Trim")
frame("Extruded jamb", 1.203, 2.546, 0.189, 0.086, 0.794, 0.70, "Alloy")
frame("Bulb seal", 1.122, 2.465, 0.14, 0.022, 0.922, 0.129, "Seal")
frame("Retaining flange", 1.124, 2.467, 0.146, 0.041, 1.093, 0.16, "Pearl")
for side in [-1, 1]:
    x = side * 1.294
    for z in (0.179, 0.761, 1.776, 2.284):
        pin(x, 0.397, z)
    for z in (0.158, 2.143):
        box("Keeper", (side * 1.16, 0.431, z), (0.071, 0.041, 0.134), "Titanium", 0.009)
        for dz in (-0.041, 0.041):
            pin(side * 1.16, 0.41, z + dz)
        box("Latch tongue", (side * 1.16, 0.406, z), (0.043, 0.013, 0.03), "Trim")
    for z in (0.237, 1.933):
        box("Latch split", (x, 0.396, z), (0.143, 0.004, 0.004), "Titanium", 0)
    box(
        "Heel plate",
        (side * 1.249, 0.521, 0.055),
        (0.243, 0.267, 0.108),
        "Titanium",
        0.008,
    )
    for j in range(2):
        pin(side * (0.816 + j * 0.149), 0.397, 2.635)
    for z in (1.063, 1.64):
        cyl("Handhold anchor", (side * 1.16, 0.431, z), 0.047, 0.035, "Trim", "Y")
        cyl("Handhold bush", (side * 1.16, 0.399, z), 0.035, 0.05, "Stud", "Y")
    conduit(
        "Handhold",
        [
            (side * 1.16, 0.399, 1.063),
            (side * 1.16, 0.309, 1.063),
            (side * 1.16, 0.26, 1.112),
            (side * 1.16, 0.26, 1.591),
            (side * 1.16, 0.309, 1.64),
            (side * 1.16, 0.399, 1.64),
        ],
        0.0215,
        "Alloy",
    )
    cyl("Grip sleeve", (side * 1.16, 0.26, 1.35), 0.023, 0.266, "Titanium")
    for z in (1.206, 1.498):
        cyl("Grip collar", (side * 1.16, 0.26, z), 0.024, 0.013, "Brass")
    box("Safety marking", (side * 1.297, 0.394, 1.982), (0.083, 0.007, 0.014), "Clay")
    # Paired guide shoes on inside faces.
    for z in (0.42, 2.017):
        box("Guide shoe", (side * 1.109, 0.683, z), (0.031, 0.256, 0.093), "Titanium")
        for dy in (-0.089, 0.089):
            pin(side * 1.091, 0.683 + dy, z, "X")
for i in range(2):
    box(
        "Threshold",
        (0, 0.645 + i * 0.298, 0.003),
        (2.24, 0.067, 0.006),
        "Titanium",
        0.002,
    )
    box(
        "Leaf channel",
        (0, 0.645 + i * 0.298, 0.006),
        (2.24, 0.023, 0.003),
        "Seal",
        0.001,
    )
    for sign in [-1, 1]:
        for j in range(5):
            box(
                "Caution",
                (sign * (0.666 + 0.079 * j), 0.645 + i * 0.298, 0.007),
                (0.032, 0.052, 0.002),
                "Brass",
                0,
                (0, 0, -0.39),
            )
box("Indicator well", (0, 0.39, 2.636), (0.56, 0.03, 0.086), "Titanium", 0.013)
box("Room id", (0, 0.369, 2.636), (0.544, 0.016, 0.073), "Trim", 0.007)
label("Observation id", "0 7   /   C U P O L A", (0, 0.359, 2.636), 0.037, "Pearl")
for i in [-1, 1]:
    box("Interlock", (i * 0.222, 0.358, 2.636), (0.042, 0.008, 0.009), "Mint")
# Pressure status and guarded release, right side only.
box("Equalizer", (1.296, 0.379, 1.752), (0.129, 0.066, 0.313), "Trim", 0.016)
cyl("Gauge body", (1.296, 0.341, 1.82), 0.049, 0.019, "Titanium", "Y")
cyl("Gauge", (1.296, 0.329, 1.82), 0.041, 0.01, "Ink", "Y")
for j in range(13):
    t = (j - 6) * 0.36
    box(
        "Tick",
        (1.296 + 0.034 * sin(t), 0.323, 1.82 + 0.034 * cos(t)),
        (0.002, 0.002, 0.007),
        "Mint" if j < 10 else "Clay",
        0,
        (0, t, 0),
    )
link("Needle", (1.296, 0.32, 1.82), (1.314, 0.32, 1.843), 0.003, 0.003, "Paper")
label("Pressure", "kPa", (1.296, 0.32, 1.804), 0.012, "Pearl")
for j, m in enumerate(["Mint", "Titanium", "Warm"]):
    box("Status", (1.296, 0.342, 1.741 - 0.017 * j), (0.071, 0.012, 0.006), m)
box("Trigger", (1.296, 0.34, 1.65), (0.066, 0.029, 0.048), "Clay")
for a in [-1, 1]:
    box(
        "Trigger guard",
        (1.296 + 0.041 * a, 0.332, 1.65),
        (0.009, 0.039, 0.057),
        "Alloy",
    )
# Bridge floor and overhead. Keep the centre aisle clear.
group("Structure")
for side in [-1, 1]:
    for x in (0.607, 0.914):
        box(
            "Cable chase",
            (x * side, -1.43, 2.779),
            (0.033, 3.7, 0.042),
            "Titanium",
            0.008,
        )
    for j in range(3):
        y = -0.21 - 1.101 * j
        box(
            "Strip bezel", (0.78 * side, y, 2.767), (0.207, 1.082, 0.037), "Trim", 0.012
        )
        box("Light guide", (0.78 * side, y, 2.742), (0.142, 1, 0.017), "Panel")
    box(
        "Air duct",
        (side * 1.447, -1.233, 2.672),
        (0.735, 3.48, 0.29),
        "Ivory",
        0.022,
        (0, side * 0.794, 0),
    )
    # Longitudinal seat tracks with individual tie-down sockets.
    for j in range(10):
        yy = -2.053 + j * 0.258
        box(
            "Track socket",
            (side * 1.04, yy, 0.005),
            (0.019, 0.058, 0.004),
            "Seal",
            0.002,
        )
    for j in range(2):
        yy = 0.311 + j * 1.268
        rounded(
            "Deck buckle",
            side * 0.361,
            yy,
            0.002,
            0.104,
            0.067,
            0.004,
            0.013,
            "Titanium",
            0.001,
        )
        rounded(
            "Deck latch",
            side * 0.361,
            yy,
            0.005,
            0.085,
            0.042,
            0.003,
            0.011,
            "Trim",
            0.001,
        )
        box("Flush lever", (side * 0.361, yy, 0.007), (0.059, 0.022, 0.005), "Alloy")
    for x in (0.502, 1.341):
        box(
            "Crown runner",
            (side * x, 2.018, 2.718),
            (0.25, 1.662, 0.112),
            "Ivory",
            0.026,
        )
        box("Cove gasket", (side * x, 2.018, 2.656), (0.161, 1.581, 0.019), "Trim")
        box("Cove guide", (side * x, 2.018, 2.641), (0.123, 1.55, 0.017), "Panel")

group("Window")
box("Header", (0, Y, 2.664), (R * 2, 0.32, 0.45), "Ivory", 0.032)
box("Apron", (0, Y, 0.273), (R * 2, 0.34, 0.55), "Trim")
ring("Storm", Y - 0.02, R * 2, 2.215, 1.483, 0.29, 0.14, 0.36, "Alloy")
ring("Gasket", Y - 0.036, R * 2 - 0.25, 1.964, 1.483, 0.165, 0.061, 0.33, "Seal")
ring("Capture", Y + 0.023, R * 2 - 0.35, 1.867, 1.483, 0.116, 0.024, 0.28, "Titanium")
for a in [-1, 1]:
    for m, w, d in [
        ("Seal", 0.128, 0.24),
        ("Alloy", 0.083, 0.264),
        ("Trim", 0.034, 0.27),
    ]:
        box("Mullion", (a * 1.227, Y, 1.49), (w, d, 2.0), m, 0.009, (0, -a * 0.185, 0))
    for z in (0.82, 1.42, 2.17):
        pin(a * (R - 0.068), Y - 0.2, z)
for j in range(14):
    box("Vent", ((j - 6.5) * 0.067, Y - 0.165, 2.668), (0.036, 0.016, 0.138), "Trim")


# Tapered glazing, with a separate storm clamp and gasket on each lite.
def lite(name, half, bottom, top, r, lean, y, depth, t, m):
    mid = (top + bottom) / 2
    rim = ring(name, y, half * 2, top - bottom, mid, r, t, depth, m)
    for v in rim.data.vertices:
        v.co.x *= 1 - lean * (v.co.z - mid)
    return rim


lite("Window clamp", 1.213, 0.488, 2.49, 0.211, 0.157, 2.874, 0.146, 0.094, "Pearl")
lite("Seal land", 1.129, 0.57, 2.409, 0.151, 0.157, 2.866, 0.135, 0.047, "Trim")
lite("Pressure rim", 1.092, 0.608, 2.37, 0.122, 0.157, 2.886, 0.139, 0.024, "Alloy")
lite("Window seal", 1.075, 0.625, 2.35, 0.11, 0.157, 2.926, 0.121, 0.025, "Seal")
for side in [-1, 1]:
    profile(
        "Corner gusset",
        [
            (side * x, z)
            for x, z in [(0.89, 2.439), (1.083, 2.439), (1.185, 1.83), (1.08, 1.907)]
        ],
        2.906,
        0.141,
        "Pearl",
        0.016,
    )
    for z in (1.028, 1.938):
        x = side * 1.167 * (1 - 0.157 * (z - 1.489))
        pin(x, 2.80, z)
    box(
        "Shade motor",
        (side * 1.552, 2.751, 2.521),
        (0.565, 0.192, 0.139),
        "Pearl",
        0.029,
    )
    box("Shade slot", (side * 1.552, 2.654, 2.511), (0.392, 0.009, 0.019), "Trim")
    for i in [-1, 1]:
        pin(side * 1.552 + 0.236 * i, 2.651, 2.529)
    box("Window heat", (side * 1.09, 2.755, 0.613), (0.142, 0.11, 0.102), "Trim", 0.014)
    for i in range(3):
        box(
            "Demist",
            (side * 1.09 - 0.039 + i * 0.039, 2.697, 0.613),
            (0.019, 0.007, 0.048),
            "Titanium",
        )
    box(
        "Sill tray", (side * 2.112, 2.018, 0.773), (0.276, 1.349, 0.107), "Pearl", 0.026
    )
    for z in (1.166, 1.94):
        cyl("Observation mount", (side * 2.174, 1.618, z), 0.048, 0.21, "Titanium", "X")
    conduit(
        "Observation grip",
        [
            (side * 2.111, 1.618, 1.166),
            (side * 2.016, 1.618, 1.2),
            (side * 2.016, 1.618, 1.906),
            (side * 2.111, 1.618, 1.94),
        ],
        0.024,
        "Alloy",
    )
    for j in range(3):
        box(
            "Brow segment",
            (side * (0.677 + 0.335 * j), 2.803, 2.633),
            (0.328, 0.199, 0.145),
            "Pearl",
            0.014,
        )
        pin(side * (0.677 + 0.335 * j), 2.701, 2.634)
box("Vent recess", (0, 2.814, 2.658), (1.011, 0.148, 0.143), "Trim", 0.016)
for i in range(25):
    box(
        "Louver",
        ((i - 12) * 0.038, 2.722, 2.658),
        (0.014, 0.059, 0.118),
        "Titanium",
        0.003,
        (0, 0, 0.434),
    )
for side in [-1, 1]:
    box(
        "Deck duct", (side * 1.541, 2.091, 2.716), (1.129, 1.718, 0.192), "Pearl", 0.041
    )
    box("Crown inset", (side * 1.542, 2.111, 2.617), (0.795, 1.452, 0.027), "Trim")
    for j in range(12):
        box(
            "Heat sink",
            (side * 1.544, 1.487 + 0.111 * j, 2.597),
            (0.754, 0.055, 0.047),
            "Titanium",
        )

group("Bench")
for side in [-1, 1]:
    for j in range(7):
        pin(side * (0.085 + 0.276 * j), Y - 0.21, 2.512)
    box(
        "Floor valance",
        (side * 2.181, 2.106, 0.352),
        (0.375, 1.72, 0.713),
        "Ivory",
        0.066,
    )
    box("Cove", (side * 2.062, 2.121, 0.676), (0.105, 1.432, 0.069), "Titanium")
    box("Wash", (side * 2.059, 2.121, 0.715), (0.07, 1.4, 0.013), "Warm")
box("SeatBase", (0, 2.524, 0.195), (4.1, 0.82, 0.39), "Pearl", 0.055)
box("Toe shadow", (0, 2.097, 0.065), (4.03, 0.042, 0.12), "Slate", 0.021)
box("ToeLight", (0, 2.07, 0.098), (3.934, 0.017, 0.021), "Glow")
for i in range(5):
    x = (i - 2) * 0.802
    box("Drawer", (x, 2.089, 0.249), (0.791, 0.062, 0.272), "Ivory", 0.014)
    box("Pull", (x, 2.051, 0.304), (0.165, 0.015, 0.027), "Titanium")
    box("Cushion", (x, 2.536, 0.453), (0.801, 0.774, 0.137), "Wool", 0.057)
    box("Welt", (x, 2.536, 0.47), (0.806, 0.778, 0.008), "Slate", 0.004)
place("blanket_01", (-0.49, 2.395, 0.211), (1.08, 0.889, 0.9), "Linen", -0.028)
place("pillow_01", (-0.909, 2.633, 0.512), (1.21, 1.05, 1.12), "Sage", -0.28)
group("Bunk")
box("Pod", (-1.753, -0.65, Z / 2), (1.22, 2.75, Z), "Ivory", 0.061)
box("Rail", (-1.133, -0.65, Z - 0.123), (0.04, 2.6, 0.064), "Alloy", 0.012)
for j in range(3):
    y = -1.52 + j * 0.867
    box("Locker", (-1.136, y, 0.22), (0.04, 0.85, 0.32), "Pearl", 0.019)
    box("Latch", (-1.109, y, 0.29), (0.018, 0.174, 0.034), "Trim")
    box("Padding", (-2.166, y, 1.16), (0.197, 0.858, 1.19), "Linen", 0.064)
box("Pad", (-1.735, -0.68, Z + 0.092), (1.1, 2.55, 0.217), "Pillow", 0.094)
box("Head", (-1.80, 0.547, 1.227), (1.135, 0.115, 1.31), "Linen", 0.056)
pillow = place(
    "pillow_03", (-1.677, 0.108, 0.753), (1.59, 1.38, 1.15), "Pillow", -0.079
)
pillow.rotation_euler.x = -0.434
box("Reading pocket", (-2.048, -0.065, 1.168), (0.061, 0.417, 0.265), "Linen", 0.027)
box("Pocket opening", (-2.047, -0.065, 1.307), (0.05, 0.394, 0.018), "Leather", 0.005)
for off, tip in [(-0.023, 0.18), (0.074, -0.07)]:
    box(
        "Field guide",
        (-2.036, off, 1.358),
        (0.012, 0.135, 0.162),
        "Paper",
        0.004,
        (tip, 0, 0),
    )
for j in (-1, 1):
    cyl("Pocket stud", (-2.009, -0.065 + 0.17 * j, 1.252), 0.012, 0.018, "Brass", "X")
box("Night rail", (-1.112, -0.816, 0.084), (0.037, 2.302, 0.036), "Trim")
box("Guide light", (-1.099, -0.816, 0.073), (0.025, 2.292, 0.009), "Glow")
box("Niche top", (-1.154, -0.686, 1.853), (0.072, 2.636, 0.067), "Stud", 0.018)
box("Canopy", (-1.729, -0.664, 1.938), (1.19, 2.728, 0.18), "Ivory", 0.049)
box("Track", (-1.24, -0.664, 1.85), (0.082, 2.68, 0.032), "Alloy")
box("Reading lamp", (-1.899, -0.363, 1.586), (0.133, 0.369, 0.076), "Brass", 0.028)
box("Reflector", (-1.899, -0.363, 1.546), (0.097, 0.325, 0.016), "Glow")
for i in range(4):
    box(
        "LockerDoor",
        (-1.732, -1.67 + 0.667 * i, 2.401),
        (1.19, 0.657, 0.746),
        "Ivory",
        0.025,
    )
    box("Grip", (-1.126, -1.67 + 0.667 * i, 2.124), (0.026, 0.163, 0.03), "Titanium")
    for side in (-1, 1):
        pin(-1.138, -1.67 + 0.667 * i + side * 0.27, 2.179, "X")
group("Linen")
place("curtain_01", (-1.193, -1.955, 0.44), (1.57, 0.441, 0.407), "Linen")
with np.load(assets / "quilt32.npz") as cache:
    nx, ny = int(cache["nx"]), int(cache["ny"])
    xyz = cache["co"].copy()


# Relax solver chatter before adding thickness. Preserve the broad simulated folds.
grid = xyz.reshape((ny + 1, nx + 1, 3))
for i in range(6):
    grid[1:-1, 1:-1] = 0.48 * grid[1:-1, 1:-1] + 0.13 * (
        grid[1:-1, :-2] + grid[1:-1, 2:] + grid[:-2, 1:-1] + grid[2:, 1:-1]
    )
    grid[:, -1] = grid[:, -1] * 0.6 + 0.4 * grid[:, -2]


def quilt(u, v):
    x, y, z = xyz[round(v * ny) * (nx + 1) + round(u * nx)]
    # Shape the simulated hem for clearance over the drawer pulls.
    h = max(0, min(1, (0.74 - z) / 0.17))
    if z < 0.719:
        x = min(x, -1.12 + 0.048 * (0.72 - z) + 0.025 * sin(v * 19))
    # Broad displaced folds around the turned-down head, tapering into the foot.
    t = v - 0.83 + 0.048 * cos(5 * u) + 0.064 * u
    ridge = 0.082 * np.exp(-((t / 0.062) ** 2)) + 0.042 * np.exp(
        -(((t + 0.126) / 0.052) ** 2)
    )
    ridge += 0.021 * sin(19 * v + 7 * u) * np.exp(-(((v - 0.54) / 0.20) ** 2))
    ridge += 0.018 * sin(17 * u + 12 * v) * np.exp(-(((v - 0.764) / 0.34) ** 2))
    return x - 0.016 * h, y, z + 0.704 * max(0, 0.74 - z) + 0.016 + (1 - h) * ridge


duvet = sheet("Duvet", nx, ny, quilt, "Cover", 0.034)
duvet.modifiers["Hem"].offset = 0
sub = duvet.modifiers.new("Soft folds", "SUBSURF")
sub.levels = 1
sub.render_levels = 2
smooth = duvet.modifiers.new("Fill loft", "SMOOTH")
smooth.iterations = 4
smooth.factor = 0.68

group("Station")
# Continuous work surface, stacked return, elastomer desk inlay.
rounded(
    "Lower return", 1.615, -0.878, D - 0.071, 1.343, 2.797, 0.087, 0.137, "Pearl", 0.013
)
rounded("Reveal", 1.615, -0.878, D - 0.048, 1.362, 2.812, 0.018, 0.137, "Trim", 0.005)
rounded(
    "Brushed lip", 1.615, -0.878, D - 0.02, 1.394, 2.846, 0.044, 0.137, "Alloy", 0.008
)
rounded("Mat", 1.623, -0.803, D + 0.006, 1.218, 2.529, 0.009, 0.098, "Mat", 0.003)
for y in (-1.868, 0.285):
    box(
        "Pedestal",
        (1.947, y, (D - 0.105) / 2),
        (0.674, 0.462, D - 0.105),
        "Pearl",
        0.018,
    )
    for i in range(3):
        box(
            "Storage",
            (1.593, y, 0.139 + i * 0.198),
            (0.052, 0.44, 0.185),
            "Ivory",
            0.013,
        )
        box("Recess", (1.565, y, 0.18 + i * 0.198), (0.018, 0.181, 0.028), "Seal")
        box("Pull", (1.551, y, 0.189 + i * 0.198), (0.014, 0.177, 0.015), "Alloy")
for i in range(4):
    pin(0.916, -1.92 + i * 0.736, D - 0.02, "X")
box("Lighting rail", (2.11, -0.632, 1.853), (0.406, 2.369, 0.086), "Ivory", 0.022)


for i in range(6):
    h = rng.uniform(0.186, 0.24)
    y = 0.012 + i * 0.052
    box(
        "Manual",
        (2.092, y, 1.898 + h / 2),
        (0.197, 0.05, h),
        ["Wool", "Clay", "Sage", "Paper"][i % 4],
    )
    box("Band", (1.992, y, 1.928), (0.006, 0.045, 0.014), "Brass")
group("Display")
ang = -1.30


def local(t, x, y, z, a, b, c, m, r=0.003, angle=ang, origin=(1.572, -0.406)):
    return box(
        t,
        (
            origin[0] + x * cos(angle) - y * sin(angle),
            origin[1] + x * sin(angle) + y * cos(angle),
            z,
        ),
        (a, b, c),
        m,
        r,
        (0, 0, angle),
    )


# Parallelogram monitor arm, pivot bearings and visible service loop.
box("Power rail", (2.209, -0.657, 1.29), (0.086, 0.124, 0.986), "Titanium", 0.015)
box("Bus channel", (2.157, -0.657, 1.29), (0.019, 0.065, 0.91), "Trim")
A = (2.139, -0.657, 1.382)
J = (1.922, -0.731, 1.01)
K = (1.676, -0.399, 1.242)
for a, b in [(A, J), (J, K)]:
    for i in [-1, 1]:
        delta = Vector((0, 0, i * 0.038))
        link(
            "Monitor arm",
            Vector(a) + delta,
            Vector(b) + delta,
            0.034,
            0.035,
            "Titanium",
            0.005,
        )
    link("Strut", a, b, 0.03, 0.024, "Seal")
for center in [A, J, K]:
    x, y, z = center
    for d, r, h, m in [
        (0, 0.067, 0.083, "Trim"),
        (-0.049, 0.054, 0.027, "Titanium"),
        (-0.065, 0.031, 0.009, "Alloy"),
        (-0.071, 0.012, 0.006, "Seal"),
    ]:
        cyl("Bearing", (x + d, y, z), r, h, m, "X", 24 if m != "Seal" else 6)
box("VESA", (1.669, -0.411, 1.237), (0.085, 0.204, 0.179), "Trim", 0.018, (0, 0, 0.271))
conduit(
    "Power umbilical",
    [
        (2.15, -0.656, 1.148),
        (2.122, -0.661, 0.969),
        (1.93, -0.731, 0.924),
        (1.699, -0.406, 1.12),
        (1.672, -0.409, 1.221),
    ],
    0.009,
    "Seal",
)
for z in (0.885, 1.51, 1.746):
    pin(2.145, -0.658, z, "X")
for q in [-1, 1]:
    box(
        "Lamp base",
        (2.184, -0.554 + q * 0.229, 1.654),
        (0.107, 0.073, 0.217),
        "Titanium",
        0.011,
    )
    link(
        "Task boom",
        (2.153, -0.554 + q * 0.229, 1.704),
        (1.845, -0.554 + q * 0.229, 1.68),
        0.029,
        0.041,
        "Trim",
    )
    for x, z in [(2.147, 1.711), (1.852, 1.678)]:
        cyl("Boom pivot", (x, -0.554 + q * 0.229, z), 0.027, 0.056, "Alloy", "Y")
        pin(x, -0.587 + q * 0.229, z)
box("Task head", (1.846, -0.554, 1.675), (0.147, 0.643, 0.066), "Titanium", 0.014)
box("Baffle", (1.846, -0.554, 1.647), (0.131, 0.613, 0.023), "Trim", 0.008)
box("Task strip", (1.846, -0.554, 1.63), (0.101, 0.592, 0.014), "Panel")

local("Shell", 0, 0.023, 1.237, 1.061, 0.065, 0.536, "Alloy", 0.027)
local("Bezel", 0, 0, 1.237, 1.054, 0.055, 0.529, "Trim", 0.021)
local("Display", 0, -0.03, 1.237, 1.017, 0.009, 0.486, "Ink")


def ui(txt, x, z, h, m="Pearl"):
    label(
        "UI",
        txt,
        (
            1.572 + x * cos(ang) + 0.038 * sin(ang),
            -0.406 + x * sin(ang) - 0.038 * cos(ang),
            z,
        ),
        h,
        m,
        (pi / 2, 0, ang),
    )


# The values read here appear on the screen and are saved with the scene.
log = json.loads(
    Path(os.environ.get("KESTREL_LOG", ROOT / "log.example.json")).read_text(
        encoding="utf8"
    )
)
goals = log["goals"]
history = log["focus_minutes"]
assert len(goals) == 5 and len(history) == 14
assert 1 <= len(log["time"]) <= 5 and len(log["day"]) <= 5
assert all(isinstance(t, int) and 0 <= t <= 1440 for t in history)
ui("K E S T R E L    /    0 7", -0.336, 1.429, 0.023, "Mint")
ui("PERSONAL    LOG", 0.336, 1.429, 0.018)
local("Divider", 0, -0.036, 1.394, 0.912, 0.004, 0.002, "UI")
local("Separator", 0.182, -0.036, 1.222, 0.0015, 0.004, 0.288, "UI")
for i, (txt, minutes, target) in enumerate(goals):
    assert (
        txt.isascii()
        and 1 <= len(txt) <= 12
        and 0 <= minutes <= 1440
        and 0 < target <= 1440
    )
    progress = min(1, minutes / target)
    z = 1.34 - i * 0.058
    ui(txt, -0.385, z, 0.023)
    ui(f"{minutes:02} / {target:02}", 0.109, z, 0.016, "Pearl")
    local("Gauge", -0.118, -0.036, z, 0.31, 0.003, 0.012, "UI")
    if progress:
        local(
            "Progress",
            -0.273 + 0.155 * progress,
            -0.038,
            z,
            0.31 * progress,
            0.003,
            0.012,
            "Mint" if i < 3 else "Pearl",
        )
ui("FOCUS   /   14 DAYS", 0.33, 1.339, 0.017)
ui(f"{history[-1]}  MIN", 0.33, 1.279, 0.054, "Mint")
for i, value in enumerate(history):
    h = 0.128 * value / max(1, max(history))
    local(
        "History",
        0.225 + 0.016 * i,
        -0.036,
        1.095 + max(h, 0.002) / 2,
        0.011,
        0.004,
        max(h, 0.002),
        "Mint" if i in (6, 13) else "UI",
    )
ui(f"DAY   {log['day']}     /     {log['time']}   UTC", -0.336, 1.038, 0.017)
ui("TODAY    /    MINUTES", 0.326, 1.038, 0.015)

local("LED", 0.412, -0.029, 0.983, 0.023, 0.004, 0.003, "Mint")


# Mechanical keyboard with a staggered layout and a recessed base.
def key(t, x, y, z, a, b, c, m, r=0.003):
    return local(t, x, y, z, a, b, c, m, r, -1.184, (1.311, -0.793))


key("Frame", 0, 0, D + 0.022, 0.46, 0.18, 0.023, "Titanium", 0.011)
key("Tray", 0, 0, D + 0.036, 0.448, 0.17, 0.009, "Seal")
for j in range(5):
    for i in range(15):
        if j == 0 and 4 < i < 11:
            continue
        key(
            "Keycap",
            0.029 * (i - 7 + (3 if i == 4 and j == 0 else 0)),
            0.032 * (j - 2),
            D + 0.049,
            0.201 if i == 4 and j == 0 else 0.0265,
            0.029,
            0.018,
            "Slate" if i != 14 else "Lacquer",
            0.004,
        )
        if j:
            key(
                "Legend",
                0.029 * (i - 7),
                0.032 * (j - 2),
                D + 0.058,
                0.006,
                0.0012,
                0.0005,
                "Pearl",
                0,
            )
group("Accessories")
# Two scanned leaves over a flexible leather cover, and a brass pen.
local(
    "Journal",
    0,
    0,
    D + 0.019,
    0.395,
    0.254,
    0.016,
    "Leather",
    0.008,
    0.25,
    (1.349, -1.364),
)
for i in (-1, 1):
    x = 1.349 + i * 0.094 * cos(0.25)
    y = -1.364 + i * 0.094 * sin(0.25)
    place("office_notepads_a4_stack", (x, y, D + 0.027), (0.874, 0.826, 1), None, 0.25)
    place("office_notepads_a4_b", (x, y, D + 0.0375), (0.875, 0.826, 1), None, 0.25)
    for j in range(13):
        local(
            "Ruling",
            i * 0.094,
            0.086 - j * 0.015,
            D + 0.0381,
            0.14,
            0.00052,
            0.00018,
            "Lacquer",
            0,
            0.25,
            (1.349, -1.364),
        )
for j in range(3):
    local(
        "Binding",
        0,
        0.076 - j * 0.076,
        D + 0.038,
        0.028,
        0.004,
        0.007,
        "Brass",
        0.002,
        0.25,
        (1.349, -1.364),
    )
for idx, length in enumerate([0.078, 0.061, 0.114, 0.064, 0.102, 0.055]):
    local(
        "Field note",
        -0.161 + length * 0.5,
        0.089 - idx * 0.015,
        D + 0.0383,
        length,
        0.0016,
        0.00021,
        "Slate",
        0,
        0.25,
        (1.349, -1.364),
    )
cyl("Pen", (1.071, -1.363, D + 0.019), 0.008, 0.195, "Brass", "Y")
cyl("Nib", (1.071, -1.471, D + 0.019), 0.004, 0.022, "Trim", "Y")
wire(
    "Pocket clip",
    [(1.071, -1.27, D + 0.024), (1.071, -1.28, D + 0.03), (1.071, -1.31, D + 0.03)],
    0.001,
    "Trim",
)
for z, r, h, m in [
    (0.019, 0.094, 0.017, "Alloy"),
    (0.029, 0.081, 0.005, "Trim"),
    (0.108, 0.061, 0.151, "Lacquer"),
    (0.047, 0.064, 0.027, "Titanium"),
    (0.184, 0.064, 0.014, "Stud"),
    (0.198, 0.065, 0.017, "Seal"),
    (0.208, 0.053, 0.009, "Trim"),
]:
    cyl("Flask", (1.741, -1.089, D + z), r, h, m, n=72)
for j in range(5):
    cyl(
        "Ridge",
        (1.741, -1.089, D + 0.053 + 0.003 * j),
        0.064,
        0.0015,
        "Stud",
        n=72,
        b=0.0005,
    )
box("Tab", (1.69, -1.105, D + 0.213), (0.039, 0.025, 0.013), "Brass")
for name in lib:
    if name.startswith("potted_plant_04"):
        place(name, (2.006, -0.492, 1.896), (1.31,) * 3)
# Pen tray and recessed power strip, deliberately clear of the keyboard.
box("Power bank", (1.853, 0.406, 0.887), (0.535, 0.145, 0.223), "Pearl", 0.029)
box("Recess", (1.853, 0.326, 0.886), (0.436, 0.022, 0.153), "Trim", 0.009)
for j in range(3):
    cyl("Socket", (1.716 + j * 0.081, 0.315, 0.89), 0.026, 0.011, "Titanium", "Y")
    cyl("Seal", (1.716 + j * 0.081, 0.307, 0.89), 0.017, 0.012, "Seal", "Y")
for j in range(3):
    box("USB", (2.01, 0.312, 0.921 - j * 0.028), (0.058, 0.012, 0.011), "Pearl")
for j in range(2):
    box(
        "Cartridge",
        (1.687, -1.658, 0.806 + j * 0.059),
        (0.346, 0.176, 0.056),
        ("Slate", "Sage")[j],
        0.014,
        (0, 0, 0.132 - j * 0.061),
    )
    box(
        "Index tab",
        (1.544, -1.672, 0.808 + j * 0.059),
        (0.023, 0.168, 0.059),
        "Leather",
        0.004,
        (0, 0, 0.132 - j * 0.061),
    )
# Datum marks on the console frame and the service bay.
label(
    "Frame badge",
    "K E S T R E L    /    H A B    0 7",
    (1.696, 0.49, 2.304),
    0.028,
    "Trim",
)
box("Dial mount", (1.673, -0.141, 0.791), (0.243, 0.119, 0.042), "Trim", 0.013)
for i in range(3):
    x = 1.598 + 0.072 * i
    cyl("Knob", (x, -0.141, 0.829), 0.027, 0.051, "Titanium", n=48)
    cyl("Knob cap", (x, -0.141, 0.855), 0.022, 0.003, "Slate", n=48)
    box("Dial mark", (x, -0.128, 0.857), (0.002, 0.011, 0.001), "Mint")
group("Chair")
# Tapered, curved backrest and twin rails.
cyl("Foot", (0.694, -1.442, 0.046), 0.26, 0.076, "Titanium")
cyl("Stem", (0.694, -1.442, 0.238), 0.048, 0.36, "Trim")
box("Seat", (0.7, -1.442, 0.458), (0.478, 0.545, 0.117), "Wool", 0.056, (0, 0, 0.24))


def chair(u, v):
    q = u - 0.5
    return (
        0.468 + 0.233 * q * q - 0.112 * v - 0.126 * q,
        -1.498 + q * (0.587 - 0.034 * v),
        0.481 + 0.612 * v - 0.049 * (2 * q) ** 8,
    )


back = sheet("Wrapped back", 32, 21, chair, "Wool", 0.101)
back.modifiers["Edge"].width = 0.038
back.modifiers["Edge"].segments = 6
for i in (-1, 1):
    wire(
        "Back rail",
        [
            (0.694, -1.442 + i * 0.116, 0.376),
            (0.403, -1.517 + i * 0.116, 0.385),
            (0.332 - 0.027 * i, -1.537 + i * 0.116, 0.471),
            (0.312 - 0.027 * i, -1.54 + i * 0.116, 0.74),
        ],
        0.021,
        "Titanium",
    )
box(
    "Spine",
    (0.301, -1.54, 0.68),
    (0.057, 0.344, 0.157),
    "Trim",
    0.025,
    (0, -0.12, 0.24),
)
# Offset the chair from the keyboard to leave the controls visible.
for ob in g.objects:
    ob.location += Vector(
        (
            0.054,
            -0.25,
            -0.036 if ob.name.startswith(("Back", "Wrapped", "Spine")) else 0,
        )
    )
# Pad seam and recessed fasteners.
for sign in (-1, 1):
    cyl(
        "Retainer",
        (0.335 - 0.021 * sign, -1.789 + sign * 0.106, 0.646),
        0.016,
        0.055,
        "Alloy",
        "X",
    )
group("Personal")
# Crew berth. A rigid bracket bolted to the wall carries the swivelling light.
for j in [-1, 1]:
    box(
        "Reading hinge",
        (-2.04, -0.363 + 0.133 * j, 1.59),
        (0.078, 0.052, 0.153),
        "Titanium",
        0.009,
    )
    link(
        "Light arm",
        (-2.024, -0.363 + 0.133 * j, 1.561),
        (-1.924, -0.363 + 0.133 * j, 1.59),
        0.027,
        0.031,
        "Trim",
    )
    for z in (1.544, 1.638):
        pin(-1.998, -0.363 + 0.133 * j, z, "X")
    cyl("Hinge barrel", (-1.943, -0.363 + 0.133 * j, 1.588), 0.022, 0.059, "Alloy", "Y")
box(
    "Map book",
    (-2.038, -0.142, 1.382),
    (0.028, 0.177, 0.173),
    "Sage",
    0.004,
    (0.175, 0, 0),
)
box(
    "Book band",
    (-2.023, -0.184, 1.384),
    (0.003, 0.009, 0.179),
    "Leather",
    0.001,
    (0.175, 0, 0),
)
# Small sleep timer in a recessed tactile panel.
box("Bed controls", (-2.046, -0.549, 1.177), (0.067, 0.291, 0.128), "Lacquer", 0.015)
box("Clock lens", (-2.01, -0.59, 1.177), (0.011, 0.15, 0.082), "Ink")
label("Alarm", "06 : 34", (-2.003, -0.59, 1.177), 0.034, "Warm", (pi / 2, 0, pi / 2))
for i in range(2):
    cyl(
        "Reading button", (-2.004, -0.451, 1.151 + i * 0.052), 0.019, 0.024, "Trim", "X"
    )
    cyl("Button face", (-1.99, -0.451, 1.151 + i * 0.052), 0.015, 0.006, "Stud", "X")
# Woven edge piping around the pocket and a row of snaps at the curtain rail.
wire(
    "Pocket edge",
    [
        (-2.013, -0.254, 1.27),
        (-2.013, -0.254, 1.058),
        (-2.013, 0.123, 1.058),
        (-2.013, 0.123, 1.27),
    ],
    0.003,
    "Leather",
)
for j in range(8):
    y = -1.988 + 0.051 * j
    cyl("Curtain glide", (-1.195, y, 1.832), 0.017, 0.043, "Alloy", "X")
    box("Runner", (-1.197, y, 1.807), (0.019, 0.018, 0.051), "Linen")
for j in range(4):
    y = -1.67 + 0.667 * j
    box("Handle pocket", (-1.135, y, 2.124), (0.011, 0.21, 0.079), "Trim", 0.005)
    box("Locker tag", (-1.132, y - 0.225, 2.124), (0.011, 0.101, 0.059), "Pearl")
    label(
        "Locker number",
        f"0{j + 1}",
        (-1.125, y - 0.225, 2.124),
        0.032,
        "Trim",
        (pi / 2, 0, pi / 2),
    )
# Soft leather zip pouch resting on the duvet at the foot.
for z, w, d, h, m in [
    (0.846, 0.231, 0.32, 0.105, "Leather"),
    (0.886, 0.234, 0.323, 0.008, "Trim"),
    (0.899, 0.227, 0.316, 0.023, "Leather"),
]:
    rounded("Travel pouch", -1.399, -1.417, z, w, d, h, 0.038, m, 0.009)
for i in range(21):
    box("Zip", (-1.28, -1.54 + i * 0.012, 0.885), (0.003, 0.006, 0.006), "Brass", 0.001)
box(
    "Zip pull",
    (-1.274, -1.487, 0.864),
    (0.008, 0.022, 0.054),
    "Brass",
    0.002,
    (0.51, 0.18, 0),
)
box("Pouch patch", (-1.385, -1.419, 0.912), (0.085, 0.128, 0.004), "Lacquer")
label("Kit id", "HAB   07", (-1.385, -1.419, 0.915), 0.023, "Trim", (0, 0, pi / 2))
# A soft bolster between the pillow and the head wall.
box(
    "Bolster",
    (-1.688, 0.367, 0.875),
    (0.786, 0.197, 0.268),
    "Linen",
    0.093,
    (-0.178, 0, 0.025),
)
# Trailing vine. Alternate leaves emerge from nodes, with rolled edges and a midrib.
group("Garden")
mat("Fern", "698040", 0, 0.56)
mat("Olive", "53692a", 0, 0.54)
leaf_rng = random.Random(cfg["seed"] + 100)
for j in range(5):
    tip = -0.253 + 0.089 * j
    drop = [0.197, 0.381, 0.267, 0.412, 0.176][j]

    def stem(t, j=j, tip=tip, drop=drop):
        return Vector(
            (
                1.873 - 0.077 * t + 0.025 * cos(t * 8 + j),
                tip + 0.068 * sin(t * 6 + j),
                1.949 - drop * t,
            )
        )

    conduit(
        "Vine",
        [(2.051, -0.13, 2.062), (1.945, tip, 2.044)] + [stem(i / 7) for i in range(8)],
        0.0028,
        "Leaf",
    )
    for i in range(9):
        t = i / 9
        base = stem(t)
        flip = (-1) ** i
        axis = Vector(
            (
                leaf_rng.uniform(-0.084, 0.013),
                flip * leaf_rng.uniform(0.03, 0.084),
                -0.065,
            )
        ) * (1 - 0.37 * t)
        normal = Vector((-0.79, -0.48, leaf_rng.uniform(-0.04, 1.04)))
        across = axis.cross(normal).normalized()
        up = across.cross(axis).normalized()

        def blade(u, v, t=t, base=base, axis=axis, across=across, up=up):
            k = 2 * u - 1
            w = 0.042 * (1 - 0.27 * t) * sin(pi * v) ** 0.76 * (1.3 - 0.77 * v)
            return (
                base
                + axis * v
                + across * w * k
                + up * (0.017 * sin(v * pi) - 0.011 * abs(k) - 0.012 * v * v)
            )

        sheet("Leaf", 6, 10, blade, ["Fern", "Olive", "Leaf"][i % 3], 0)
        wire("Midrib", [blade(0.5, q / 10) for q in range(9)], 0.00051, "Fern")
for z in (2.032, 2.205):
    box("Book rail", (1.963, 0.158, z), (0.011, 0.575, 0.011), "Alloy")
for j in range(6):
    for z in (1.96, 1.967, 2.074):
        box("Spine foil", (1.992, 0.012 + j * 0.052, z), (0.005, 0.035, 0.003), "Paper")
# Plant root and a small pot captured in a shelf ring.
for r, z, h, m in [
    (0.104, 1.97, 0.145, "Sage"),
    (0.108, 2.041, 0.017, "Brass"),
    (0.096, 2.05, 0.01, "Mat"),
]:
    cyl("Vine pot", (2.054, -0.151, z), r, h, m)
group("Fieldwork")
# A small pinboard with postcards above the equipment case.
box("Board gasket", (2.217, -1.34, 1.323), (0.051, 0.784, 0.668), "Trim", 0.023)
box("Felt board", (2.188, -1.34, 1.323), (0.023, 0.746, 0.631), "Wool", 0.011)
for j in range(4):
    box(
        "Board rail",
        (2.173, -1.34, 1.111 + 0.139 * j),
        (0.012, 0.71, 0.009),
        "Titanium",
    )
for j, (yc, zc, a) in enumerate(
    [(-1.459, 1.438, 0.115), (-1.161, 1.382, -0.113), (-1.42, 1.19, -0.061)]
):

    def cardpt(y, z, x=2.161, yc=yc, zc=zc, a=a):
        return x, yc + y * cos(a) - z * sin(a), zc + z * cos(a) + y * sin(a)

    box("Postcard", cardpt(0, 0), (0.006, 0.241, 0.193), "Paper", 0.001, (a, 0, 0))
    box(
        "Sky print",
        cardpt(0, 0.009, 2.157),
        (0.002, 0.217, 0.143),
        ["UI", "Clay", "Sage"][j],
        0,
        (a, 0, 0),
    )
    cyl("Sun print", cardpt(0.043, 0.034, 2.155), 0.023, 0.001, "Paper", "X", 32, 0)
    for k, m in enumerate(["Slate", "Ink"]):
        points = [(-0.109, -0.063), (0.109, -0.063)] + [
            (0.109 - 0.0218 * i, -0.026 + leaf_rng.random() * 0.074 - k * 0.028)
            for i in range(11)
        ]
        mesh(
            "Ridge print",
            [cardpt(y, z, 2.154 - 0.001 * k) for y, z in points],
            [tuple(range(len(points)))],
            m,
        )
    label(
        "Location",
        ("ALTA   /   12", "SAHARA   /   04", "ANDES   /   08")[j],
        cardpt(0, -0.08, 2.154),
        0.012,
        "Slate",
        (pi / 2 - a, 0, -pi / 2),
    )
    cyl("Clip", cardpt(0, 0.081, 2.15), 0.014, 0.021, "Brass", "X")
# Over-ear headset hanging from a short peg.
box("Headset plate", (2.202, -1.891, 1.369), (0.106, 0.111, 0.204), "Titanium", 0.012)
cyl("Headset peg", (2.117, -1.891, 1.436), 0.018, 0.237, "Alloy", "X")
for r, m, t in [(0.138, "Trim", 0.012), (0.152, "Stud", 0.005), (0.122, "Mat", 0.015)]:
    wire(
        "Headband",
        [
            (2.067, -1.891 + r * cos(i * pi / 36), 1.33 + r * sin(i * pi / 36))
            for i in range(37)
        ],
        t,
        m,
    )
for sign in [-1, 1]:
    y = -1.891 + sign * 0.138
    box("Fork", (2.067, y, 1.279), (0.026, 0.023, 0.123), "Titanium")
    for offset, r, h, m in [
        (0, 0.084, 0.055, "Trim"),
        (-0.04, 0.078, 0.04, "Mat"),
        (0.03, 0.068, 0.012, "Titanium"),
        (0.039, 0.054, 0.009, "Slate"),
    ]:
        cyl("Earcup", (2.067, y + sign * offset, 1.179), r, h, m, "Y", 36, 0.005)


# Technical field sketch, printed on the open notebook in its local coordinates.
def note(x, y):
    return (
        1.349 + x * cos(0.25) - y * sin(0.25),
        -1.364 + x * sin(0.25) + y * cos(0.25),
        D + 0.039,
    )


for r in (0.044, 0.047, 0.059, 0.063):
    wire(
        "Hatch study",
        [
            note(0.092 + r * cos(i * pi / 32), 0.015 + r * sin(i * pi / 32))
            for i in range(64)
        ],
        0.00048,
        "Slate",
        True,
    )
for i in range(12):
    a = i * pi / 6
    wire(
        "Bolt pattern",
        [note(0.092 + r * cos(a), 0.015 + r * sin(a)) for r in (0.045, 0.063)],
        0.00056,
        "Slate",
    )
for y in (-0.061, 0.091):
    wire("Dimension", [note(0.022, y), note(0.165, y)], 0.00041, "Slate")
for x in (0.025, 0.159):
    wire("Extension", [note(x, -0.076), note(x, 0.106)], 0.00039, "Slate")
label(
    "Sketch title",
    "PORT   /   04     -     RING     B",
    note(0.098, -0.089),
    0.01,
    "Trim",
    (0, 0, 0.25),
)
for j in range(6):
    for k in range(4):
        local(
            "Checklist",
            -0.146 + k * 0.034,
            -0.023 - j * 0.012,
            D + 0.039,
            0.014 + 0.016 * leaf_rng.random(),
            0.00086,
            0.00028,
            "Slate",
            0,
            0.25,
            (1.349, -1.364),
        )
for i in (-1, 1):
    box(
        "Flask clasp",
        (1.68, -1.089 + 0.027 * i, D + 0.185),
        (0.014, 0.012, 0.049),
        "Alloy",
        0.004,
    )
box("Flask latch", (1.675, -1.089, D + 0.178), (0.013, 0.05, 0.031), "Titanium")
pin(1.667, -1.089, D + 0.174, "X")
for z in (0.138, 0.147):
    cyl("Flask band", (1.741, -1.089, D + z), 0.062, 0.002, "Brass", n=48)
# Handheld trackball beside the keyboard.
rounded("Trackball foot", 1.271, -1.128, 0.78, 0.157, 0.099, 0.018, 0.041, "Seal")
rounded("Trackball", 1.271, -1.128, 0.794, 0.153, 0.096, 0.033, 0.04, "Slate", 0.016)
cyl("Trackball bezel", (1.296, -1.128, 0.812), 0.032, 0.006, "Trim")


def ball(u, v):
    a = 2 * pi * u
    t = v * 1.39
    return (
        1.296 + 0.029 * cos(a) * sin(t),
        -1.128 + 0.029 * sin(a) * sin(t),
        0.809 + 0.029 * cos(t),
    )


sheet("Roller", 32, 12, ball, "Titanium", 0)
# A pair of binoculars, eyepieces facing the bench, with a folded strap.
group("Observation")
for side in [-1, 1]:
    x = 0.842 + 0.079 * side
    for y, r, d, m in [
        (2.444, 0.056, 0.18, "Sage"),
        (2.54, 0.062, 0.055, "Mat"),
        (2.379, 0.061, 0.05, "Trim"),
        (2.32, 0.031, 0.071, "Titanium"),
        (2.278, 0.034, 0.034, "Seal"),
        (2.26, 0.024, 0.003, "Ink"),
    ]:
        cyl("Optics barrel", (x, y, 0.583), r, d, m, "Y", 36, 0.004)
    for j in range(5):
        cyl("Rubber ring", (x, 2.493 - j * 0.017, 0.583), 0.057, 0.006, "Trim", "Y")
box("Focus bridge", (0.842, 2.431, 0.597), (0.151, 0.069, 0.044), "Mat")
cyl("Focus wheel", (0.842, 2.395, 0.628), 0.025, 0.07, "Titanium", "Y")
conduit(
    "Wrist loop",
    [
        (0.972, 2.383, 0.581),
        (1.028, 2.303, 0.528),
        (1.211, 2.31, 0.527),
        (1.131, 2.403, 0.526),
        (0.984, 2.424, 0.567),
    ],
    0.006,
    "Leather",
)
for i in range(5):
    x = (i - 2) * 0.802
    for sign in [-1, 1]:
        pin(x + sign * 0.324, 2.057, 0.24)
    box("Baggage id", (x + 0.206, 2.053, 0.306), (0.121, 0.013, 0.037), "Pearl")
    label("Bin", f"ST   /   0{i + 1}", (x + 0.206, 2.045, 0.306), 0.018, "Trim")
# Two textile seams trace the sides of the chair and continue around its crown.
for u in (0.016, 0.984):
    wire(
        "Chair seam",
        [Vector(chair(u, i / 24)) + Vector((0.054, -0.25, -0.036)) for i in range(25)],
        0.0035,
        "Linen",
    )
wire(
    "Crown seam",
    [Vector(chair(i / 40, 1)) + Vector((0.054, -0.25, -0.036)) for i in range(41)],
    0.0035,
    "Slate",
)
# Returning to the cabin from the observatory shows a sealed rear service hatch.
group("Airlock")
for name, y, w, h, r, t, depth, m in [
    ("Pressure collar", -3.604, 1.792, 2.604, 0.281, 0.169, 0.191, "Ivory"),
    ("Rear flange", -3.573, 1.491, 2.31, 0.178, 0.081, 0.154, "Titanium"),
    ("Rear gasket", -3.56, 1.347, 2.168, 0.139, 0.036, 0.128, "Seal"),
    ("Rear retainer", -3.56, 1.278, 2.097, 0.129, 0.022, 0.104, "Alloy"),
]:
    ring(name, y, w, h, 1.104, r, t, depth, m)
for side in [-1, 1]:
    # Door leaves split down the centre. Rounded corner blocks conceal their guides.
    box(
        "Hatch leaf",
        (side * 0.319, -3.601, 1.076),
        (0.631, 0.104, 2.148),
        "Ivory",
        0.007,
    )
    box("Lock seam", (side * 0.022, -3.545, 1.067), (0.018, 0.017, 2.036), "Titanium")
    for z in (0.432, 1.926):
        box(
            "Door insert",
            (side * 0.33, -3.541, z),
            (0.471, 0.025, 0.313),
            "Pearl",
            0.012,
        )
        box(
            "Nomenclature",
            (side * 0.329, -3.526, z),
            (0.403, 0.017, 0.249),
            "Ivory",
            0.008,
        )
        for j in range(2):
            pin(side * (0.167 + 0.311 * j), -3.516, z + 0.085)
    for z in (0.32, 1.196, 1.916):
        box(
            "Dog mount",
            (side * 0.757, -3.481, z),
            (0.176, 0.074, 0.159),
            "Titanium",
            0.021,
        )
        cyl("Dog bearing", (side * 0.746, -3.426, z), 0.059, 0.077, "Seal", "Y")
        cyl("Dog face", (side * 0.746, -3.381, z), 0.047, 0.022, "Alloy", "Y")
        pin(side * 0.746, -3.368, z)
        box("Safety tab", (side * 0.855, -3.439, z), (0.041, 0.021, 0.093), "Clay")
    for z in (0.921, 1.39):
        cyl("Standoff", (side * 0.506, -3.481, z), 0.035, 0.14, "Titanium", "Y")
    cyl("Entry pull", (side * 0.506, -3.42, 1.155), 0.022, 0.528, "Alloy")
    for i in range(4):
        x = side * (1.125 + 0.312 * i)
        box("Aft duct", (x, -3.531, 2.468), (0.301, 0.249, 0.567), "Ivory", 0.023)
        box("Vent frame", (x, -3.405, 2.331), (0.242, 0.026, 0.202), "Trim")
        for k in range(7):
            box(
                "Air grille",
                (x, -3.385, 2.251 + 0.027 * k),
                (0.217, 0.026, 0.012),
                "Titanium",
                0.003,
            )
    box("Aft strip", (side * 1.58, -3.429, 2.153), (1.177, 0.155, 0.056), "Trim")
    box("Aft strip light", (side * 1.58, -3.355, 2.136), (1.119, 0.047, 0.023), "Panel")
    for k in range(3):
        z = 0.28 + 0.512 * k
        box(
            "Supply bin",
            (side * 1.683, -3.485, z),
            (0.867, 0.326, 0.497),
            "Ivory",
            0.028,
        )
        box(
            "Fastener well",
            (side * 1.683, -3.321, z + 0.124),
            (0.186, 0.017, 0.059),
            "Trim",
        )
        box(
            "Drawer lever",
            (side * 1.683, -3.303, z + 0.124),
            (0.162, 0.026, 0.027),
            "Alloy",
        )
        box(
            "Store label",
            (side * 1.953, -3.313, z - 0.148),
            (0.209, 0.018, 0.092),
            "Pearl",
        )
        label(
            "Store code",
            ("S  /  " if side == 1 else "P  /  ") + f"0{k + 1}",
            (side * 1.953, -3.301, z - 0.148),
            0.036,
            "Trim",
            (pi / 2, 0, pi),
        )
    for j in range(2):
        x = side * (1.037 + 0.093 * j)
        cyl("Riser", (x, -3.516, 1.087), 0.036, 2.174, ("Alloy", "Trim")[j])
        for z in (0.26, 0.328, 1.469, 1.535, 2.02):
            cyl("Riser union", (x, -3.516, z), 0.044, 0.031, "Titanium", n=12)
        for z in (0.205, 1.427, 1.985):
            box(
                "Riser strap", (side * 1.079, -3.453, z), (0.259, 0.062, 0.047), "Pearl"
            )
    box("Footlight", (side * 1.623, -3.312, 0.064), (1.049, 0.043, 0.021), "Warm")
    box("Door status", (side * 0.766, -3.492, 1.601), (0.036, 0.047, 0.358), "Mint")
for i in range(8):
    y = -3.347 + 0.13 * i
    for side in [-1, 1]:
        box(
            "Heel grip",
            (side * 0.65, y, 0.003),
            (0.286, 0.023, 0.006),
            "Trim",
            0.002,
            (0, 0, -side * 0.3),
        )
box("Exit display", (0, -3.506, 2.323), (0.807, 0.039, 0.113), "Trim", 0.012)
label(
    "Airlock id",
    "0 6    /    T R A N S I T",
    (0, -3.485, 2.325),
    0.055,
    "Mint",
    (pi / 2, 0, pi),
)
for z in (0.96, 1.327):
    box("Locking bar", (0, -3.51, z), (0.364, 0.064, 0.117), "Titanium", 0.016)
    box("Indicator", (0, -3.476, z), (0.268, 0.009, 0.044), "Trim")
    for j in range(5):
        box(
            "Latch tooth",
            ((j - 2) * 0.05, -3.469, z),
            (0.032, 0.008, 0.028),
            "Brass",
            0.001,
            (0, 0.28, 0),
        )
# Side wall fold-down emergency station, clear of the bunk entrance.
for side in [-1, 1]:
    box(
        "Side gasket",
        (side * 2.206, -2.721, 1.281),
        (0.108, 0.624, 1.024),
        "Trim",
        0.042,
    )
    box(
        "Side panel",
        (side * 2.146, -2.721, 1.281),
        (0.086, 0.591, 0.977),
        "Ivory",
        0.032,
    )
    for z in (0.946, 1.619):
        box("Side latch", (side * 2.095, -2.721, z), (0.03, 0.261, 0.055), "Titanium")
    if side < 0:
        for h, w in [(0.061, 0.234), (0.234, 0.061)]:
            box("First aid", (side * 2.097, -2.721, 1.281), (0.017, w, h), "Clay")
    else:
        for j in range(9):
            box(
                "Air return",
                (side * 2.098, -2.721, 1.073 + j * 0.051),
                (0.024, 0.431, 0.023),
                "Trim",
            )
# Recessed louvres and a small service document pocket over the aft lockers.
for side in [-1, 1]:
    box(
        "Aft access",
        (side * 1.679, -3.57, 1.841),
        (0.826, 0.175, 0.483),
        "Titanium",
        0.028,
    )
    box(
        "Access door",
        (side * 1.679, -3.468, 1.841),
        (0.793, 0.044, 0.458),
        "Pearl",
        0.017,
    )
    for j in range(6):
        box(
            "Cooling slot",
            (side * 1.839, -3.44, 1.737 + 0.043 * j),
            (0.307, 0.018, 0.017),
            "Trim",
        )
    box("Part code", (side * 1.496, -3.441, 1.861), (0.268, 0.016, 0.189), "Trim")
    label(
        "Panel code",
        "E C L S",
        (side * 1.496, -3.43, 1.881),
        0.044,
        "Pearl",
        (pi / 2, 0, pi),
    )
    for j in range(3):
        box(
            "Bus status",
            (side * 1.496 + (j - 1) * 0.043, -3.43, 1.823),
            (0.024, 0.012, 0.008),
            "Mint" if j < 2 else "Warm",
        )

group("Optics")
mat("Glass", "cbdde3", 1, 0.075)
m = M["Glass"]
nt = m.node_tree
tr = nt.nodes.new("ShaderNodeBsdfTransparent")
tr.location = (-240, 285)
mix = nt.nodes.new("ShaderNodeMixShader")
mix.location = (280, 170)
mix.inputs[0].default_value = 0.016
nt.links.new(tr.outputs[0], mix.inputs[1])
nt.links.new(nt.nodes.get("Principled BSDF").outputs[0], mix.inputs[2])
nt.links.new(mix.outputs[0], nt.nodes.get("Material Output").inputs[0])
mesh(
    "Observation glass",
    [
        (-2.151, 3.191, 0.524),
        (2.151, 3.191, 0.524),
        (2.151, 3.191, 2.437),
        (-2.151, 3.191, 2.437),
    ],
    [(0, 1, 2, 3)],
    "Glass",
)
group("Orbit")
# A section of a sphere oriented by the tangent cone from the central viewing point.
# Scale is compressed for the camera clip planes. The stars are farther than the limb.
stars = []
for i in range(635):
    x = rng.uniform(-390, 390)
    z = rng.uniform(-27, 226)
    r = rng.uniform(0.12, 0.43) * (1.42 if i % 23 == 0 else 0.81)
    stars.extend([(x - r, 420, z), (x, 420, z - r), (x + r, 420, z), (x, 420, z + r)])
mesh(
    "Star field",
    stars,
    [(i, i + 1, i + 2, i + 3) for i in range(0, len(stars), 4)],
    "Star",
)

w, h = 2816, 1024
v, u = np.mgrid[0:h, 0:w].astype("f")
u /= w - 1
v /= h - 1
rand = np.random.default_rng(cfg["seed"])


def noise(x, y, n):
    q = rand.random((n + 1, n + 1), dtype=np.float32)
    q[-1, :] = q[0, :]
    q[:, -1] = q[:, 0]
    a = x * n % n
    b = y * n % n
    i = a.astype(np.int32)
    j = b.astype(np.int32)
    a -= i
    b -= j
    a = a * a * (3 - 2 * a)
    b = b * b * (3 - 2 * b)
    return (q[j, i] * (1 - a) + q[j, i + 1] * a) * (1 - b) + (
        q[j + 1, i] * (1 - a) + q[j + 1, i + 1] * a
    ) * b


# Surface coordinates are angular, so real curvature compresses cloud banks at the limb.
a = (u - 0.5) * 2.4
b = (0.875 - v) * 0.95
sx, sy = a - 0.128, b - 0.301
swirl = 1.04 * np.exp(-32 * (sx**2 + sy**2))
ac = 0.128 + sx * np.cos(swirl) - sy * np.sin(swirl)
bc = 0.301 + sy * np.cos(swirl) + sx * np.sin(swirl)
ac += (
    0.006 * noise(a, b, 189)
    + 0.006 * np.sin(b * 51)
    + 0.062 * noise(a, b, 11)
    + 0.009 * noise(a, b, 76)
)
bc += (
    0.009 * noise(a, b, 137)
    + 0.041 * np.cos(a * 17 + b * 3)
    + 0.044 * noise(a, b, 15)
    + 0.012 * noise(a, b, 45)
)
cl = sum(
    noise(ac, bc, n) * amp
    for n, amp in [
        (11, 0.177),
        (32, 0.185),
        (81, 0.163),
        (162, 0.135),
        (282, 0.119),
        (471, 0.102),
        (792, 0.071),
        (1300, 0.048),
    ]
)
cloud = np.clip((cl - 0.537) * 6.21, 0, 0.94)
rgb = np.array([0.002, 0.016, 0.059], dtype="f") + cloud[:, :, None] * np.array(
    [0.736, 0.814, 0.916], dtype="f"
)
rgb *= np.clip(0.32 + 1.24 * b[:, :, None], 0.29, 1)
rgb += np.exp(-np.maximum(0, b[:, :, None]) * 6.6) * np.array([0.033, 0.129, 0.349])
rgb += np.exp(-np.abs(b[:, :, None]) * 36) * np.array([0.77, 0.87, 1])
outside = b < 0
rgb[outside] = (
    np.exp(b[outside, None] * 46) * [0.049, 0.319, 0.99]
    + np.exp(b[outside, None] * 210) * [0.52, 0.688, 0.915]
    + [0.0005, 0.001, 0.003]
)
im = bpy.data.images.new("SyntheticHorizon", width=w, height=h, alpha=False)
pixels = np.ones((h, w, 4), np.float32)
pixels[:, :, :3] = np.clip(rgb, 0, 1) ** (1 / 2.2)
im.pixels.foreach_set(pixels.ravel())
im.update()
im.pack()
mat("Vista", "ffffff", 0, 1, 4.5)
m = M["Vista"]
node = m.node_tree.nodes.new("ShaderNodeTexImage")
node.image = im
node.location = (-540, 60)
p = m.node_tree.nodes.get("Principled BSDF").inputs
m.node_tree.links.new(node.outputs[0], p["Emission Color"])
m.node_tree.links.new(node.outputs[0], p["Base Color"])
node.extension = "EXTEND"
radius, offset = 240, 139
length = (radius**2 + offset**2) ** 0.5
tangent = np.arctan2(offset, radius)


def earth(u, v):
    az = (u - 0.5) * 3.20
    b = tangent * (min(v / 0.875, 1) * 0.94 + 0.06)
    extra = 1 + max(0, v - 0.875) * 0.538
    lateral = sin(b) * cos(az) * extra
    x = radius * sin(b) * sin(az) * extra
    y = offset + radius * (-offset * cos(b) + radius * lateral) / length
    z = -radius + radius * (radius * cos(b) + offset * lateral) / length
    # Roll the earth relative to the cabin and tilt its horizon upward.
    return (
        x * cos(0.131) - z * sin(0.131),
        y - 2,
        1.34 + z * cos(0.131) + x * sin(0.131) + y * 0.032,
    )


earth_ob = sheet("Orbital arc", 232, 72, earth, "Vista", 0)
earth_ob["radius_m"] = radius
uv = earth_ob.data.uv_layers.new()
for loop in earth_ob.data.loops:
    j, i = divmod(loop.vertex_index, 233)
    uv.data[loop.index].uv = (i / 232, j / 72)
# The sky and planet are distant emissive scenery, not near-field light sources.
for ob in g.objects:
    ob.visible_diffuse = False
    ob.visible_shadow = False


def aim(o, target):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()


group("Rig")
for name, pos, target, wide, deep, power, lum, k in cfg["lights"]:
    l = bpy.data.lights.new(name, "AREA")
    o = bpy.data.objects.new(name, l)
    g.objects.link(o)
    o.location = pos
    aim(o, target)
    l.shape = "RECTANGLE"
    l.size = wide
    l.size_y = deep
    l.energy = power
    l.color = (
        (1, 0.63, 0.329)
        if k < 3100
        else (1, 0.723, 0.474)
        if k < 3500
        else (1, 0.755, 0.544)
        if k < 5000
        else (0.57, 0.775, 1)
    )
for side in (-1, 1):
    led = bpy.data.lights.new("Floor wash", "AREA")
    led.energy = 4
    led.color = (1, 0.48, 0.195)
    led.shape = "RECTANGLE"
    led.size = 0.075
    led.size_y = 2.22
    obj = bpy.data.objects.new("Courtesy", led)
    g.objects.link(obj)
    obj.location = side * 1.098, -0.817, 0.062
    aim(obj, (side * 1.06, -0.817, 0.0))
cam = bpy.data.cameras.new("Hero")
cam.clip_end = 700
cam.lens = cfg["lens_mm"]
o = bpy.data.objects.new("Hero", cam)
g.objects.link(o)
s.camera = o
o.location = cfg["eye"]
aim(o, cfg["aim"])
s.world = bpy.data.worlds.new("Space")
s.world.color = (0.002, 0.004, 0.008)
s.render.engine = "CYCLES"
s.cycles.use_denoising = True
s.cycles.max_bounces = 5
s.cycles.use_adaptive_sampling = True
s.cycles.sample_clamp_indirect = 3
s.cycles.blur_glossy = 0.7
s.render.resolution_x = 1920
s.render.resolution_y = 1080
s.render.resolution_percentage = 100
s.render.filepath = "//preview/Hero.png"
s.view_settings.exposure = -0.523
s.view_settings.look = "AgX - Medium High Contrast"
s.render.image_settings.file_format = "PNG"
bpy.context.preferences.filepaths.save_version = 0


def camera(name, eye, at, focal):
    cam = bpy.data.cameras.new(name)
    cam.clip_end = 700
    cam.lens = focal
    ob = bpy.data.objects.new(name, cam)
    g.objects.link(ob)
    ob.location = eye
    aim(ob, at)


camera("Rest", (0.351, -1.683, 1.358), (-1.779, -0.382, 1.095), 31)
camera("Studio", (-0.196, -2.236, 1.708), (1.567, -0.771, 1.119), 30)
camera("Lookout", (0.03, 0.251, 1.264), (0, 2.994, 1.29), 18.3)
camera("Materials", (0.517, -1.768, 1.046), (1.582, -1.095, 0.897), 45)
camera("Return", (-0.24, 0.326, 1.441), (-0.037, -3.412, 1.243), 18.3)
camera("Cabin", (1, -2.297, 1.378), (-0.707, 0.512, 1.22), 19)
camera("DeskView", (-0.84, -2.504, 1.295), (0.89, 0.59, 1.24), 18.6)
s.cycles.samples = 64
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.region_3d.view_perspective = "CAMERA"
            space.overlay.show_overlays = False
            space.shading.color_type = "MATERIAL"
            space.shading.show_cavity = True
bpy.context.view_layer.update()
bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "Kestrel.blend"), compress=True)
