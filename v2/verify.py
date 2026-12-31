"""Check the saved Blender file after reopening it in a fresh process."""

import collections
import json

import bpy
import numpy as np

scene = bpy.context.scene
assert bpy.app.background and bpy.data.filepath
assert scene.render.engine == "CYCLES" and scene.camera.name == "Hero"
expected = {"Hero", "Studio", "Rest", "Materials", "Lookout"}
cams = {o.name for o in scene.objects if o.type == "CAMERA"}
assert cams == expected, cams
assert len(bpy.data.libraries) == 0, "Library not appended"
required = {
    "Bunk",
    "Station",
    "Deck",
    "Optics",
    "Display",
    "Linen",
    "Window",
    "Rig",
    "Orbit",
    "Chair",
}
assert required.issubset(c.name for c in scene.collection.children)
images = {}
for im in bpy.data.images:
    if im.source == "VIEWER":
        continue
    assert im.packed_file and min(im.size) > 0, im.name
    images[im.name] = list(im.size)
for name in [
    "metal.png",
    "SyntheticHorizon",
    "office_notepads_diff",
    "potted_plant_04_diff",
    "cotton_jersey_diff_1k.jpg",
    "wool_boucle_diff_1k.jpg",
]:
    assert name in images, name
for label in [
    "pillow_03",
    "pillow_01",
    "blanket_01",
    "curtain_01",
    "potted_plant_04_pot",
    "office_notepads_a4_b",
    "Duvet",
]:
    assert any(o.name.startswith(label) for o in scene.objects), label
assert scene.objects["Pod"].location.x < 0 < scene.objects["Brushed lip"].location.x
assert min(v.co.y for v in scene.objects["Observation glass"].data.vertices) > 3
assert abs(scene.objects["DeckCore"].dimensions.y - 7.1) < 1e-4
dg = bpy.context.evaluated_depsgraph_get()
counts = collections.Counter()
faces = collections.Counter()
area_lights = []
for ob in scene.objects:
    counts[ob.type] += 1
    if ob.type == "LIGHT":
        assert ob.data.type == "AREA" and ob.data.energy > 0
        area_lights.append(ob.name)
    if ob.type not in {"MESH", "CURVE", "FONT"}:
        continue
    assert ob.active_material, ob.name
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        points = np.empty(len(me.vertices) * 3, dtype="f")
        me.vertices.foreach_get("co", points)
        assert (
            len(points)
            and np.isfinite(points).all()
            and np.isfinite(np.array(ob.matrix_world)).all()
        ), ob.name
        faces[ob.users_collection[0].name] += len(me.loop_triangles)
    finally:
        ev.to_mesh_clear()
assert counts["LIGHT"] == 8
summary = {
    "blender": bpy.app.version_string,
    "object_types": counts,
    "area_lights": sorted(area_lights),
    "cameras": sorted(cams),
    "images": images,
    "viewport_triangles": sum(faces.values()),
    "by_collection": faces,
}
print("KESTREL_PASS", json.dumps(summary, sort_keys=True))
