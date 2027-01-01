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
            assert np.isfinite(uv).all()
            layername = me.uv_layers.new(name=key)
            layername.data.foreach_set("uv", uv.astype("f").ravel())
            coord = nt.nodes.new("ShaderNodeUVMap")
            coord.uv_map = layername.name
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = bpy.data.images.load(
                str(folder / (key + ".png")), check_existing=True
            )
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
        else:
            color = sample(layers[0], source, directory)
        if meta["grain"]:
            tile = "Weave" if source == "Upholstery" else "Finish"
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
layout = json.loads((optimized / "layout.json").read_text())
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
for name, eye, at, mm in [
    ("Seat", (-0.35, 1.115, 1.51), (-0.39, 2.38, 0.465), 37),
    ("Earth", (0, 2.38, 1.42), (0, 50, 3.1), 24.77),
    ("Zoom", (0, 2.38, 1.42), (0, 50, -5.5), 58.87),
    ("Hero", (0, -2.94, 1.51), (0, 2.9, 0.885), 20.7),
    ("Office", (-0.196, -2.236, 1.708), (1.567, -0.771, 1.119), 30),
    ("Bed", (0.351, -1.683, 1.358), (-1.779, -0.382, 1.095), 31),
    ("Rear", (-0.24, 0.326, 1.441), (-0.037, -3.412, 1.243), 18.3),
]:
    sc.camera.location = eye
    sc.camera.rotation_euler = (
        (Vector(at) - sc.camera.location).to_track_quat("-Z", "Y").to_euler()
    )
    cam.lens = mm
    sc.render.filepath = str(root / "Saved" / ("Optimized" + name + ".jpg"))
    bpy.ops.render.render(write_still=True)
