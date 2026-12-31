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
    material = bpy.data.materials.new(name)
    me.materials.append(material)
    material.use_nodes = True
    nt = material.node_tree
    light = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(light.outputs[0], nt.nodes.get("Material Output").inputs[0])
    size = None
    if name != "Stars":
        layer = child(geom, "LayerElementUV")
        uv = values(layer, "UV").reshape(-1, 2)[values(layer, "UVIndex")]
        assert np.isfinite(uv).all() and uv.min() > -0.002 and uv.max() < 1.002, (
            name,
            uv.min(),
            uv.max(),
        )
        me.uv_layers.new().data.foreach_set("uv", uv.astype("f").ravel())
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(path.with_suffix(".png")))
        size = list(tex.image.size)
        assert min(size) > 0
        nt.links.new(tex.outputs[0], light.inputs[0])
        if name == "Orbit":
            light.inputs[1].default_value = 2.7
    else:
        light.inputs[1].default_value = 3
    return {
        "low": pos.min(0).round(3).tolist(),
        "high": pos.max(0).round(3).tolist(),
        "triangles": len(face),
        "pixels": size,
    }


data = {}
for path in sorted(directory.glob("*.fbx")):
    data[path.stem] = decode(path)
    print(path.stem, data[path.stem], flush=True)
if "--" in sys.argv:
    assert set(data) == {
        "Orbit",
        "Stars",
        "Shell",
        "Console",
        "Portal",
        "Berth",
        "Fabric",
        "Details",
        "Airlock",
        "Lounge",
        "Screen",
    }
    assert data["Berth"]["high"][1] < 0 and data["Console"]["low"][1] > 0
    assert data["Airlock"]["low"][0] < -300 and data["Lounge"]["high"][0] > 200
    assert data["Screen"]["triangles"] == 2
    (directory / "layout.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf8", newline="\n"
    )
cam = bpy.data.cameras.new("Camera")
sc.camera = bpy.data.objects.new("Camera", cam)
sc.collection.objects.link(sc.camera)
cam.clip_end = 800
sc.render.engine = "CYCLES"
sc.cycles.samples = 14
sc.cycles.max_bounces = 0
sc.cycles.use_denoising = False
sc.render.resolution_x = 1280
sc.render.resolution_y = 720
sc.render.resolution_percentage = 100
sc.view_settings.view_transform = "Standard"
sc.render.image_settings.file_format = "JPEG"
sc.render.image_settings.quality = 95
for name, eye, at, mm in [
    ("Hero", (0, -3.4, 1.435), (0, 2.9, 0.885), 20.7),
    ("Office", (-0.196, -2.236, 1.708), (1.567, -0.771, 1.119), 30),
    ("Bed", (0.351, -1.683, 1.358), (-1.779, -0.382, 1.095), 31),
    ("Rear", (-0.24, 0.326, 1.441), (-0.037, -3.412, 1.243), 18.3),
]:
    sc.camera.location = eye
    sc.camera.rotation_euler = (
        (Vector(at) - sc.camera.location).to_track_quat("-Z", "Y").to_euler()
    )
    cam.lens = mm
    sc.render.filepath = str(root / "Saved" / ("Readback" + name + ".jpg"))
    bpy.ops.render.render(write_still=True)
if "--" in sys.argv:
    import hashlib

    hashes = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(directory.iterdir())
        if p.suffix in (".fbx", ".png") or p.name == "layout.json"
    }
    assert len(hashes) == 22
    (directory / "checksums.json").write_text(
        json.dumps(hashes, indent=2) + "\n", encoding="utf8"
    )
    print("KESTREL_PAYLOAD_PASS", sum(g["triangles"] for g in data.values()))
