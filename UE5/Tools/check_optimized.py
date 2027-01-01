"""Read the raw FBX payload, verify axes, bounds and UVs, and render a round-trip preview."""

import json
import sys
from pathlib import Path

import bpy
import numpy as np
from io_scene_fbx import parse_fbx
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
directory = root / "Payload"
capture = "--probes" in sys.argv
flight_capture = "--flight-probes" in sys.argv
legacy = capture or "--baseline" in sys.argv
capture = capture or flight_capture
live = not (legacy or capture or "--previous" in sys.argv or "--static" in sys.argv)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def child(node, k):
    return next(it for it in node.elems if it.id == k.encode())


def values(node, k):
    return np.array(child(node, k).props[0])


def decode(path):
    f, _ = parse_fbx.parse(str(path))
    objs = child(f, "Objects")
    geom = child(objs, "Geometry")
    assert sum(o.id == b"Geometry" for o in objs.elems) == 1
    params = child(child(objs, "Model"), "Properties70")
    for p in params.elems:
        if p.props[0] in (b"Lcl Rotation", b"Lcl Translation", b"Lcl Scaling"):
            assert np.allclose(
                p.props[-3:], 1 if p.props[0] == b"Lcl Scaling" else 0, atol=1e-4
            ), p.props
    pos = values(geom, "Vertices").reshape(-1, 3)
    assert np.isfinite(pos).all()
    # FBX to UE and then UE to Blender
    pos[:, 1] *= -1
    face = values(geom, "PolygonVertexIndex").reshape(-1, 3)
    assert (face[:, 2] < 0).all()
    face[:, 2] = -face[:, 2] - 1
    assert face.min() >= 0 and face.max() < len(pos)
    name = path.stem
    me = bpy.data.meshes.new(name)
    me.from_pydata((pos[:, [1, 0, 2]] * 0.01).tolist(), [], face.tolist())
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    meta = layout[name]
    source = meta["source"]
    material = bpy.data.materials.new(name)
    me.materials.append(material)
    material.use_nodes = True
    nt = material.node_tree
    light = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(light.outputs[0], nt.nodes.get("Material Output").inputs[0])
    inks = {
        "Stars": (1.8, 2.2, 3),
        "Warm": (1, 0.52, 0.18),
        "Mint": (0.29, 0.89, 0.72),
        "Ink": (0.008, 0.013, 0.02),
        "Pearl": (0.77, 0.83, 0.83),
    }
    if source in inks:
        light.inputs[0].default_value = (*inks[source], 1)
    else:

        def sample(layer, key, folder):
            uv = values(layer, "UV").reshape(-1, 2)[values(layer, "UVIndex")]
            if legacy and key in ("Shell", "Portal", "Airlock", "Berth"):
                # Invert the stored page transform to recover the V2 light UV.
                with np.load(optimized / "Surfaces" / (key + ".npz")) as table:
                    grid = np.full((2048, 2048), -1, np.int32)
                    for k, (lo, hi) in enumerate(zip(table["lo"], table["hi"])):
                        a, b = np.floor(lo * 2048 - 0.5).astype(int)
                        c, d = np.ceil(hi * 2048 + 0.5).astype(int)
                        grid[b : d + 1, a : c + 1] = k
                    idx = grid[tuple(np.floor(uv[:, ::-1] * 2048).astype(int).T)]
                    assert (idx >= 0).all()
                    uv = (uv - table["bias"][idx]) / table["scale"][idx, None]
            assert np.isfinite(uv).all()
            layername = me.uv_layers.new(name=key)
            layername.data.foreach_set("uv", uv.astype("f").ravel())
            coord = nt.nodes.new("ShaderNodeUVMap")
            coord.uv_map = layername.name
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = bpy.data.images.load(
                str(folder / (key + ".png")), check_existing=True
            )
            if key in ("Satin", "Loom", "Brush", "Desk"):
                assert tuple(tex.image.size) == (512, 512)
            if key.startswith(("KS_", "Flight_")):
                resolution = 1024 if key in ("KS_Lounge", "Flight_Lounge") else 2048
                assert tuple(tex.image.size) == (resolution, resolution)
                assert (uv >= -1e-5).all() and (uv <= 1.00001).all(), (
                    name,
                    uv.min(),
                    uv.max(),
                )
                tex.extension = "EXTEND"
            if key in ("Upholstery", "BlueMarble"):
                expected = (512, 512) if key == "Upholstery" else (4096, 2048)
                assert tuple(tex.image.size) == expected
                assert (uv >= 0).all() and (uv <= 1).all()
                tex.extension = "EXTEND"
            nt.links.new(coord.outputs[0], tex.inputs[0])
            return tex.outputs[0]

        layers = [n for n in geom.elems if n.id == b"LayerElementUV"]
        if source == "Orbit":
            color = sample(layers[0], "BlueMarble", optimized)
        elif source == "Upholstery":
            color = sample(layers[0], source, optimized)
        elif legacy or source == "Screen":
            color = sample(layers[0], source, directory)
        elif source != "Fabric" and "--previous" not in sys.argv:
            color = sample(layers[0], "Flight_" + source, optimized / "Flight")
        else:
            color = sample(layers[0], catalog[source][0], surfaces)
        if live and meta.get("polished"):
            color = metal_preview.build(nt, color, optics[name], optimized / "Flight")
        elif meta["grain"]:
            tile = "Weave" if source == "Upholstery" else "Finish"
            if source != "Upholstery" and not legacy:
                grain = sample(layers[1], catalog[source][1], surfaces)
            else:
                grain = sample(layers[1], tile, optimized)
            mix = nt.nodes.new("ShaderNodeVectorMath")
            mix.operation = "MULTIPLY"
            nt.links.new(color, mix.inputs[0])
            nt.links.new(grain, mix.inputs[1])
            color = mix.outputs[0]
            light.inputs[1].default_value = 2
        nt.links.new(color, light.inputs[0])
        if name == "Orbit":
            light.inputs[1].default_value = 1.18
    if meta.get("polished"):
        layer = child(geom, "LayerElementNormal")
        mapping = child(layer, "MappingInformationType").props[0]
        assert mapping in (b"ByPolygonVertex", b"ByVertice")
        normals = values(layer, "Normals").reshape(-1, 3)[:, [1, 0, 2]] * [-1, 1, 1]
        if child(layer, "ReferenceInformationType").props[0] == b"IndexToDirect":
            normals = normals[values(layer, "NormalsIndex")]
        if mapping == b"ByVertice":
            normals = normals[face.ravel()]
        me.polygons.foreach_set("use_smooth", np.ones(len(face), bool))
        me.normals_split_custom_set(normals.tolist())
    if source == "Upholstery":
        assert meta["single"] and meta["grain"]
        assert len(layers) == 2
        coords = values(layers[0], "UV").reshape(-1, 2)[values(layers[0], "UVIndex")]
        quadrants = coords.reshape(-1, 3, 2) >= 0.5
        assert (quadrants == quadrants[:, :1]).all(), "Pad palette boundary crossed"
        geom_node = nt.nodes.new("ShaderNodeNewGeometry")
        mix_shader = nt.nodes.new("ShaderNodeMixShader")
        clear = nt.nodes.new("ShaderNodeBsdfTransparent")
        nt.links.new(geom_node.outputs["Backfacing"], mix_shader.inputs[0])
        nt.links.new(light.outputs[0], mix_shader.inputs[1])
        nt.links.new(clear.outputs[0], mix_shader.inputs[2])
        nt.links.new(mix_shader.outputs[0], nt.nodes.get("Material Output").inputs[0])
    assert len(face) == meta["triangles"]
    assert np.allclose(pos.min(0), meta["low"], atol=0.01)
    assert np.allclose(pos.max(0), meta["high"], atol=0.01)


optimized = root / "Optimized"
surfaces = optimized / "Surfaces"
catalog = json.loads((surfaces / "catalog.json").read_text())
layout = json.loads((optimized / "layout.json").read_text())
if live:
    sys.path.insert(0, str(root / "Tools"))
    import metal_preview

    optics = json.loads((optimized / "Flight" / "Optics.json").read_text())
for key in layout:
    decode(
        (directory if key in ("Stars", "Screen", "Orbit") else optimized)
        / (key + ".fbx")
    )
assert {k for k, v in layout.items() if v["vista"]} == {"Stars", "Orbit"}
print("KESTREL_GEOMETRY_PASS", sum(m["triangles"] for m in layout.values()))
cam = bpy.data.cameras.new("Camera")
sc.camera = bpy.data.objects.new("Camera", cam)
sc.collection.objects.link(sc.camera)
cam.clip_end = 800
sc.render.engine = "CYCLES"
sc.cycles.samples = 5
sc.cycles.max_bounces = 0
sc.cycles.use_denoising = False
sc.render.resolution_x = 1280
sc.render.resolution_y = 720
sc.render.resolution_percentage = 100
sc.view_settings.view_transform = "Standard"
sc.render.image_settings.file_format = "JPEG"
sc.render.image_settings.quality = 95
if capture:
    # Equirectangular linear radiance. Centre = +Y, right = +X, up = +Z.
    sc.render.resolution_x, sc.render.resolution_y = 1024, 512
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_depth = "16"
    sc.render.image_settings.color_mode = "RGB"
    cam.type = "PANO"
    cam.panorama_type = "EQUIRECTANGULAR"
    sc.camera.rotation_euler = (np.pi / 2, 0, 0)
    target = root / "Saved" / ("Flight" if flight_capture else "Materials")
    target.mkdir(parents=True, exist_ok=True)
    probes = [
        (0, -2.43, 1.47),
        (-1.45, -0.69, 1.23),
        (1.39, -0.82, 1.24),
        (0, 0.03, 1.52),
        (0, 1.98, 1.45),
    ]
    if flight_capture:
        probes = [
            (0.0, -2.46, 1.42),
            (-1.44, -0.75, 1.27),
            (1.32, -0.88, 1.29),
            (0, 0.055, 1.44),
            (0, 1.76, 1.48),
        ]
    for i, location in enumerate(probes):
        sc.camera.location = location
        sc.render.filepath = str(target / ("capture%d.exr" % i))
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(sc.render.filepath)
        px = np.empty((512, 1024, 4), np.float32)
        im.pixels.foreach_get(px.ravel())
        np.save(target / ("capture%d.npy" % i), px[:, :, :3])
        bpy.data.images.remove(im)
    np.save(target / "probes.npy", np.array(probes))
    print("KESTREL_PROBES_PASS")

if "--walk" in sys.argv:
    sys.path.insert(0, str(root / "Tools"))
    from optics_walk import render

    render(
        sc,
        root,
        "After" if live else ("Before" if "--previous" in sys.argv else "Static"),
    )
for name, eye, at, mm in (
    []
    if capture or "--walk" in sys.argv
    else [
        ("Aft", (0, -1.27, 1.48), (0, -3.5, 1.37), 22),
        ("Bridge", (-0.06, -1.81, 1.38), (0, 1.36, 1.41), 22),
        ("Arm", (0.83, -1.14, 1.25), (1.98, -0.45, 1.15), 32),
        ("Lockers", (0.06, -1.716, 1.54), (-1.08, -3.5, 1.65), 38),
        ("Rail", (0.33, -0.55, 1.62), (1.26, 0.45, 1.38), 44),
        ("Linen", (-0.486, -1.28, 1.56), (-1.62, -0.349, 0.84), 33),
        ("Panels", (0.17, 0.94, 1.65), (2.3, 1.98, 1.57), 32),
        ("Seat", (-0.35, 1.115, 1.51), (-0.39, 2.38, 0.465), 37),
        ("Earth", (0, 2.38, 1.42), (0, 50, 3.1), 24.77),
        ("Zoom", (0, 2.38, 1.42), (0, 50, -5.5), 58.87),
        ("Hero", (0, -2.94, 1.51), (0, 2.9, 0.885), 20.7),
        ("Office", (-0.196, -2.236, 1.708), (1.567, -0.771, 1.119), 30),
        ("Bed", (0.351, -1.683, 1.358), (-1.779, -0.382, 1.095), 31),
        ("Rear", (-0.24, 0.326, 1.441), (-0.037, -3.412, 1.243), 18.3),
    ]
):
    if "--only" in sys.argv and name not in sys.argv[sys.argv.index("--only") + 1 :]:
        continue
    sc.camera.location = eye
    sc.camera.rotation_euler = (
        (Vector(at) - sc.camera.location).to_track_quat("-Z", "Y").to_euler()
    )
    cam.lens = mm
    sc.render.filepath = str(
        root
        / "Saved"
        / (
            (
                "Before"
                if legacy
                else (
                    "Optimized"
                    if live
                    else "Previous" if "--previous" in sys.argv else "Static"
                )
            )
            + name
            + ".jpg"
        )
    )
    bpy.ops.render.render(write_still=True)
