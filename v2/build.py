"""Blender 4.3, run in a clean background session. All dimensions in metres."""

import json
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
        b.segments = 5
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
    path.bevel_resolution = 3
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
group("Portal")
# Structural portal with pocket door tracks and separate pressure flanges.
for side in (-1, 1):
    box(
        "Service column",
        (side * 1.87, 0.917, 1.383),
        (0.87, 0.461, 2.764),
        "Ivory",
        0.052,
    )
    box(
        "Inner column",
        (side * 1.481, 0.653, 1.408),
        (0.262, 0.135, 2.74),
        "Pearl",
        0.035,
    )
    box("Door track", (side * 1.461, 0.581, 1.36), (0.039, 0.023, 2.58), "Seal")
    for j in range(3):
        box(
            "Panel",
            (side * 1.724, 0.658, 0.46 + 0.91 * j),
            (0.318, 0.117, 0.895),
            "Ivory",
            0.026,
        )
    for z in (0.31, 1.34, 2.51):
        pin(side * 1.563, 0.571, z)
    for z in (0.834, 1.36):
        cyl("Handle mount", (side * 1.418, 0.531, z), 0.032, 0.13, "Titanium", "Y")
    cyl("Grip", (side * 1.418, 0.456, 1.10), 0.023, 0.602, "Alloy")
    for z in (0.82, 1.38):
        cyl("Grip collar", (side * 1.418, 0.456, z), 0.026, 0.037, "Stud")
    box("Lock panel", (side * 1.57, 0.567, 1.611), (0.091, 0.035, 0.213), "Trim", 0.012)
    for j in range(3):
        box(
            "Lamp",
            (side * 1.57, 0.545, 1.671 - j * 0.034),
            (0.052, 0.008, 0.01),
            "Mint" if j == 0 else "Titanium",
        )
# Keep the reading niche flush against the port-side bulkhead.
for fixture in list(g.objects):
    if fixture.location.x < 0 and fixture.name.startswith(
        ("Lock panel", "Handle mount", "Lamp", "Grip")
    ):
        bpy.data.objects.remove(fixture, do_unlink=True)
box("Lintel", (0, 0.945, 2.714), (3.97, 0.515, 0.327), "Ivory", 0.043)


def doorway(name, y, width, height, r, t, depth, m):
    ob = ring(name, y, width, height, height / 2 - 0.286, r, t, depth, m)
    return ob


doorway("Outer", 0.87, 2.964, 3.009, 0.368, 0.131, 0.58, "Ivory")
doorway("Inner", 0.873, 2.736, 2.894, 0.254, 0.106, 0.558, "Alloy")
doorway("Seal", 1.02, 2.551, 2.806, 0.167, 0.028, 0.158, "Trim")
doorway("Back", 1.111, 2.514, 2.784, 0.147, 0.036, 0.144, "Ivory")
for i in range(2):
    box(
        "Threshold",
        (0, 0.758 + i * 0.177, 0.004),
        (2.65, 0.054, 0.008),
        "Titanium",
        0.003,
    )
for obj in g.objects:
    if obj.name.startswith(("Outer", "Inner", "Back", "Seal", "Threshold")):
        obj.scale.x = 1.118
    elif abs(obj.location.x) > 1:
        obj.location.x += 0.154 * (1 if obj.location.x > 0 else -1)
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
        box("Mullion", (a * 1.38, Y, 1.49), (w, d, 2.0), m, 0.009, (0, a * 0.102, 0))
    for z in (0.82, 1.42, 2.17):
        pin(a * (R - 0.068), Y - 0.2, z)
for j in range(14):
    box("Vent", ((j - 6.5) * 0.067, Y - 0.165, 2.668), (0.036, 0.016, 0.138), "Trim")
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
place("blanket_01", (-0.63, 2.395, 0.211), (1.08, 0.889, 0.9), "Linen", -0.028)
place("pillow_01", (-1.237, 2.56, 0.512), (1.24, 1.06, 1.07), "Sage", 0.24)
group("Bunk")
box("Pod", (-1.753, -0.65, Z / 2), (1.22, 2.75, Z), "Ivory", 0.061)
box("Rail", (-1.13, -0.65, Z - 0.078), (0.04, 2.6, 0.086), "Alloy", 0.012)
for j in range(3):
    y = -1.52 + j * 0.867
    box("Locker", (-1.136, y, 0.22), (0.04, 0.85, 0.32), "Pearl", 0.019)
    box("Latch", (-1.109, y, 0.29), (0.018, 0.174, 0.034), "Trim")
    box("Padding", (-2.166, y, 1.16), (0.197, 0.858, 1.19), "Linen", 0.064)
box("Pad", (-1.735, -0.68, Z + 0.092), (1.1, 2.55, 0.217), "Pillow", 0.094)
box("Head", (-1.73, 0.625, 1.227), (1.19, 0.153, 1.31), "Linen", 0.056)
place("pillow_03", (-1.655, 0.27, 0.735), (1.59, 1.29, 0.93), "Pillow", -0.079)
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
box("Reading lamp", (-1.878, -0.214, 1.798), (0.233, 0.763, 0.096), "Brass", 0.028)
box("Reflector", (-1.878, -0.214, 1.744), (0.193, 0.721, 0.023), "Glow")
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
place("curtain_01", (-1.211, -1.93, 0.44), (1.57, 0.441, 0.407), "Linen")
with np.load(assets / "quilt23.npz") as cache:
    nx, ny = int(cache["nx"]), int(cache["ny"])
    xyz = cache["co"].copy()


def quilt(u, v):
    x, y, z = xyz[round(v * ny) * (nx + 1) + round(u * nx)]
    # Shape the simulated hem for clearance over the drawer pulls.
    h = max(0, min(1, (0.74 - z) / 0.17))
    if z < 0.719:
        x = min(x, -1.12 + 0.048 * (0.72 - z) + 0.025 * sin(v * 19))
    return x + 0.037 * h, y, z + 0.412 * max(0, 0.74 - z)


duvet = sheet("Duvet", nx, ny, quilt, "Cover", 0.019)
sub = duvet.modifiers.new("Soft folds", "SUBSURF")
sub.levels = 1
sub.render_levels = 2
smooth = duvet.modifiers.new("Fill loft", "SMOOTH")
smooth.iterations = 4
smooth.factor = 0.68

group("Station")
# Continuous work surface, stacked return, elastomer desk inlay.
box("Lower return", (1.615, -0.878, D - 0.071), (1.343, 2.797, 0.087), "Pearl", 0.036)
box("Reveal", (1.615, -0.878, D - 0.048), (1.362, 2.812, 0.018), "Trim", 0.008)
box("Brushed lip", (1.615, -0.878, D - 0.02), (1.394, 2.846, 0.044), "Alloy", 0.014)
box("Mat", (1.623, -0.803, D + 0.006), (1.218, 2.529, 0.009), "Mat", 0.004)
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
box("Lamp track", (1.952, -0.688, 1.798), (0.135, 1.719, 0.051), "Titanium", 0.017)
box("Diffuser", (1.951, -0.688, 1.761), (0.089, 1.619, 0.028), "Warm")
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
ang = -0.941


def local(t, x, y, z, a, b, c, m, r=0.003, angle=ang, origin=(1.715, -0.549)):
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


for z, r, h, m in [
    (D + 0.02, 0.081, 0.026, "Trim"),
    (D + 0.05, 0.045, 0.055, "Alloy"),
    (1.05, 0.031, 0.503, "Titanium"),
    (1.223, 0.049, 0.112, "Alloy"),
]:
    cyl("Pivot", (2.033, -0.596, z), r, h, m)
box(
    "VESA arm",
    (1.944, -0.519, 1.218),
    (0.274, 0.071, 0.071),
    "Trim",
    0.018,
    (0, 0, -0.654),
)
wire(
    "Feed",
    [
        (2.08, -0.6, 0.775),
        (2.08, -0.57, 1.119),
        (2.047, -0.54, 1.14),
        (1.76, -0.48, 1.15),
    ],
    0.008,
    "Seal",
)
local("Shell", 0, 0.023, 1.237, 1.061, 0.065, 0.536, "Alloy", 0.027)
local("Bezel", 0, 0, 1.237, 1.054, 0.055, 0.529, "Trim", 0.021)
local("Display", 0, -0.03, 1.237, 1.017, 0.009, 0.486, "Ink")


def ui(txt, x, z, h, m="Pearl"):
    label(
        "UI",
        txt,
        (
            1.715 + x * cos(ang) + 0.038 * sin(ang),
            -0.549 + x * sin(ang) - 0.038 * cos(ang),
            z,
        ),
        h,
        m,
        (pi / 2, 0, ang),
    )


ui("K E S T R E L    /    0 7", -0.336, 1.429, 0.021, "Mint")
ui("PERSONAL   LOG", 0.337, 1.429, 0.016)
local("Divider", 0, -0.036, 1.394, 0.912, 0.004, 0.002, "UI")
for i, (txt, progress) in enumerate(
    [
        ("Navigation", 0.87),
        ("Systems", 0.54),
        ("Research", 0.69),
        ("Habitat", 0.41),
        ("Personal", 0.2),
    ]
):
    z = 1.34 - i * 0.058
    ui(txt, -0.366, z, 0.022)
    local("Gauge", -0.076, -0.036, z, 0.324, 0.003, 0.012, "UI")
    local(
        "Progress",
        -0.238 + 0.162 * progress,
        -0.038,
        z,
        0.324 * progress,
        0.003,
        0.012,
        "Mint" if i < 3 else "Pearl",
    )
for i in range(18):
    h = 0.037 + 0.141 * rng.random()
    local(
        "Activity",
        0.17 + 0.015 * i,
        -0.036,
        1.115 + h / 2,
        0.008,
        0.004,
        h,
        "Mint" if i % 3 == 0 else "UI",
    )
ui("ORBIT   142    /    06.34   UTC", -0.308, 1.038, 0.016)
ui("RECENT   ACTIVITY", 0.303, 1.069, 0.016)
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
    (1.696, 0.594, 2.304),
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
# Friction glaze on the pressure glass. Keep only a faint cabin reflection.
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
box("Sky", (0, 12, 0), (32, 0.08, 18), "Night", 0)
for i in range(154):
    x = rng.uniform(-6, 6)
    z = rng.uniform(1.68, 5.15)
    r = rng.uniform(0.001, 0.006)
    mesh(
        "Star",
        [(x - r, 11.83, z), (x + r, 11.83, z), (x, 11.83, z + r * 1.9)],
        [(0, 1, 2)],
        "Star",
    )
# Stylized orbital vista. Generated procedural texture, no external images or data.

w = 3072
h = 1152
v, u = np.mgrid[0:h, 0:w]
u = u / w
v = v / h
rand = np.random.default_rng(cfg["seed"])


def noise(x, y, n):
    q = rand.random((n + 1, n + 1), dtype=np.float32)
    a = x * n % n
    b = y * n % n
    i = a.astype(int)
    j = b.astype(int)
    a -= i
    b -= j
    a = a * a * (3 - 2 * a)
    b = b * b * (3 - 2 * b)
    return (q[j, i] * (1 - a) + q[j, i + 1] * a) * (1 - b) + (
        q[j + 1, i] * (1 - a) + q[j + 1, i + 1] * a
    ) * b


d = 0.577 - 0.535 * (u - 0.523) ** 2 + 0.144 * (u - 0.5) - v
a = (
    u
    + 0.018 * np.sin(23 * v + 7 * u)
    + 0.023 * noise(u, v, 15)
    + 0.004 * noise(u, v, 67)
)
b = (
    np.sqrt(np.maximum(0.00001, d)) * 1.73
    + 0.023 * np.cos(12 * u + 3 * v)
    + 0.04 * noise(u, v, 13)
)
cl = sum(
    noise(a, b, n) * amp
    for n, amp in [
        (16, 0.21),
        (42, 0.22),
        (101, 0.18),
        (225, 0.13),
        (410, 0.11),
        (710, 0.09),
        (1400, 0.06),
    ]
)
cloud = np.clip((cl - 0.506) * 5.45, 0, 0.94)
rgb = np.array([0.002, 0.037, 0.126]) + cloud[:, :, None] * np.array(
    [0.81, 0.877, 0.99]
)
rgb += np.exp(-np.abs(d[:, :, None]) * 65) * np.array([0.054, 0.28, 1.05])
rgb *= np.clip(d[:, :, None] * 170 + 1, 0, 1)
rgb += np.exp(-np.abs(d[:, :, None]) * 165) * np.array([0.66, 1.25, 2.54])
rgb += np.array([0.0007, 0.0012, 0.003])
im = bpy.data.images.new("SyntheticHorizon", width=w, height=h, alpha=False)
pixels = np.ones((h, w, 4), np.float32)
pixels[:, :, :3] = np.clip(rgb, 0, 1) ** (1 / 2.2)
im.pixels.foreach_set(pixels.ravel())
im.update()
im.pack()
mat("Vista", "ffffff", 0, 1, 3.8)
m = M["Vista"]
node = m.node_tree.nodes.new("ShaderNodeTexImage")
node.image = im
node.location = (-540, 60)
p = m.node_tree.nodes.get("Principled BSDF").inputs
m.node_tree.links.new(node.outputs[0], p["Emission Color"])
m.node_tree.links.new(node.outputs[0], p["Base Color"])
o = mesh(
    "Vista",
    [(-9, 10, -4.012), (9, 10, -4.012), (9, 10, 6.774), (-9, 10, 6.774)],
    [(0, 1, 2, 3)],
    "Vista",
)
uv = o.data.uv_layers.new()
for a, t in zip(uv.data, [(0, 0), (1, 0), (1, 1), (0, 1)]):
    a.uv = t
for ob in g.objects:
    if ob.name.startswith("Star"):
        for p in ob.data.vertices:
            p.co.y = 9.85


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
    cam.lens = focal
    ob = bpy.data.objects.new(name, cam)
    g.objects.link(ob)
    ob.location = eye
    aim(ob, at)


camera("Rest", (0.351, -1.683, 1.358), (-1.779, -0.382, 1.095), 31)
camera("Studio", (-0.196, -2.236, 1.708), (1.567, -0.771, 1.119), 30)
camera("Lookout", (0.03, 0.251, 1.264), (0, 2.994, 1.29), 18.3)
camera("Materials", (0.517, -1.768, 1.046), (1.582, -1.095, 0.897), 45)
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
