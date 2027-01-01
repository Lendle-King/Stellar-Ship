"""Blender 4.3, factory startup. Rebuild optimized UE meshes from the audited FBX payload."""

from pathlib import Path
import sys
import hashlib
import json
import bpy
import numpy as np
from io_scene_fbx import parse_fbx

root = Path(__file__).resolve().parents[1]
src = root / "Payload"
out = root / "Optimized"
out.mkdir(exist_ok=True)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upholstery
import surface_manifest
from cache_order import optimize_batch

metal_groups = np.load(out / "Flight" / "MetalParts.npz")
partial = "--metal-only" in sys.argv
layout = json.loads((out / "layout.json").read_text()) if partial else {}
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.scale_length = 0.01


def child(node, key):
    return next(n for n in node.elems if n.id == key.encode())


def read(path):
    tree, _ = parse_fbx.parse(str(path))
    geo = child(child(tree, "Objects"), "Geometry")
    pos = np.asarray(child(geo, "Vertices").props[0]).reshape(-1, 3)
    faces = np.array(child(geo, "PolygonVertexIndex").props[0]).reshape(-1, 3)
    assert (faces[:, 2] < 0).all()
    faces[:, 2] = -1 - faces[:, 2]
    layers = []
    for layer in geo.elems:
        if layer.id == b"LayerElementUV":
            coords = np.asarray(child(layer, "UV").props[0]).reshape(-1, 2)
            layers.append(coords[child(layer, "UVIndex").props[0]].reshape(-1, 3, 2))
    return pos, faces, layers


def solid_faces(pos, faces):
    # Only connected, consistently oriented, watertight components with
    # positive volume are eligible. Reject an entire island on a bad edge.
    parent = list(range(len(pos)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    counts = {}
    for a, b, c in faces.tolist():
        for i, j in ((a, b), (b, c), (c, a)):
            parent[find(i)] = find(j)
            counts[i, j] = counts.get((i, j), 0) + 1
    roots = np.array([find(i) for i in faces[:, 0].tolist()])
    bad = {find(i) for (i, j), n in counts.items() if n != 1 or counts.get((j, i)) != 1}
    volumes = np.bincount(roots, weights=np.linalg.det(pos[faces]))
    return (volumes[roots] > 0.001) & ~np.isin(roots, list(bad))


# Flat glyphs in the V2 mother scene. Keep their authored vector outlines
# independent of atlas compression, lighting mip levels and LOD reduction.
def glyphs(name, tri):
    x, y, z = (tri.mean(1) * [1, -1, 1]).T

    def plane(axis, value):
        return np.max(abs(tri[:, :, axis] - value), axis=1) < 0.001

    if name == "Airlock":
        yield "Mint", plane(0, -348.5) & (z > 228) & (abs(y) < 40)
        yield "Pearl", plane(0, -343) & (abs(z - 188.1) < 3)
        yield "Ink", plane(0, -330.1) & (abs(y) > 185)
    if name == "Portal":
        yield "Pearl", (plane(0, 35.9) & (z > 260)) | (
            plane(0, 32) & (abs(z - 180.4) < 1)
        )
    if name == "Berth":
        yield "Ink", (plane(1, 112.5) & (abs(z - 212.4) < 2)) | (
            plane(2, 91.5) & (abs(x + 141.9) < 10)
        )
        yield "Warm", plane(1, 200.3) & (abs(z - 117.7) < 2)
    if name == "Lounge":
        yield "Ink", plane(0, 204.5) & (abs(z - 30.6) < 2)
    if name == "Details":
        yield "Ink", plane(0, 49) & (abs(z - 230.4) < 2)


def emit(key, source, tri, uv, single, grain=False, tile=None, polished=False):
    if partial and not polished and (source not in metal_groups.files or not single):
        return
    if not len(tri):
        return
    if source in ("Upholstery", "Fabric"):
        tri, uv, tile = optimize_batch(key, tri, uv, tile)
    p, indices = np.unique(tri.reshape(-1, 3), axis=0, return_inverse=True)
    me = bpy.data.meshes.new(key)
    me.from_pydata(p.tolist(), [], indices.reshape(-1, 3).tolist())
    me.uv_layers.new(name="Baked").data.foreach_set("uv", uv.astype("f").ravel())
    if grain and tile is None:
        # Box projection with a fixed physical repeat distance. Only UV1 repeats.
        normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        axis = np.argmax(abs(normal), axis=1)
        tile = np.empty_like(uv)
        for a in range(3):
            tile[axis == a] = tri[axis == a][:, :, [(a + 1) % 3, (a + 2) % 3]] / 48
    if grain:
        me.uv_layers.new(name="Finish").data.foreach_set("uv", tile.astype("f").ravel())
    if polished or source in ("Upholstery", "Fabric"):
        me.polygons.foreach_set("use_smooth", np.ones(len(tri), dtype=bool))
    if polished:
        # Interpolate across cylinder segments, retain true edges on machined parts.
        me.set_sharp_from_angle(angle=np.deg2rad(44.0))
    me.uv_layers.active_index = 0
    me.uv_layers[0].active_render = True
    obj = bpy.data.objects.new(key, me)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=str(out / (key + ".fbx")),
        use_selection=True,
        axis_forward="Y",
        axis_up="Z",
        bake_anim=False,
        apply_unit_scale=True,
        mesh_smooth_type="FACE",
        use_triangles=True,
        colors_type="NONE",
    )
    obj.select_set(False)
    pts, faces, layers = read(out / (key + ".fbx"))
    if source == "Upholstery":
        assert solid_faces(pts, faces).all(), "Cannot cull open or inverted fabric"
    assert np.allclose(pts[faces], tri, atol=0.0001)
    assert np.allclose(layers[0], uv, atol=0.0001)
    if grain:
        assert np.allclose(layers[1], tile, atol=0.0001)
    ue = pts * [1, -1, 1]
    layout[key] = dict(
        source=source,
        single=single,
        grain=grain,
        triangles=len(tri),
        low=ue.min(0).round(3).tolist(),
        high=ue.max(0).round(3).tolist(),
    )
    if polished:
        layout[key]["polished"] = True
    print(key, len(tri), flush=True)
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(me)


def optimize(name):
    p, faces, layers = read(src / (name + ".fbx"))
    tri, uv = p[faces], layers[0]
    single = solid_faces(p, faces)
    # Keep legacy cloth two-sided. The new closed bench batch is audited below.
    closed = single
    if name in ("Lounge", "Fabric"):
        single = np.zeros_like(single)
    normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    length = np.linalg.norm(normal, axis=1)
    normal /= np.maximum(length[:, None], 1e-10)
    # Conservative support function of the entire eye box including all
    # seat transitions. FBX centimetres, before UE's reflection of Y.
    nearest = np.where(normal >= 0, [245, 190, 160], [-315, -190, 112])
    behind = ((nearest - tri[:, 0]) * normal).sum(1) < -0.1
    keep = (length > 1e-8) & ~(single & behind)
    for color, mask in glyphs(name, tri):
        assert mask.any() and not single[mask].any(), (name, color)
        emit(name + "Type" + color, color, tri[mask], uv[mask], False)
        keep &= ~mask
    print(
        name,
        "culled",
        int((single & behind).sum()),
        "open",
        int((keep & ~single).sum()),
    )
    if name == "Lounge":
        soft, cloth, shade, weave = upholstery.fabrics(p, faces, out)
        assert keep[soft].all() and closed[soft].all()
        emit("LoungeThin1", "Upholstery", cloth, shade, True, True, weave)
        keep &= ~soft
    if name in ("Shell", "Portal", "Airlock", "Berth"):
        # Atlas transforms are per original FBX face, before any culling or splits.
        with np.load(out / "Surfaces" / (name + ".npz")) as mapping:
            ids = mapping["chart"]
            assert len(ids) == len(uv)
            uv = uv * mapping["scale"][ids, None, None] + mapping["bias"][ids, None, :]
            assert uv.min() >= 0 and uv.max() <= 1
    for solid in (True, False):
        ids = np.flatnonzero(keep & (single == solid))
        if not len(ids):
            continue
        # Spatial partitions for static geometry. Each component has its own
        # bounds, even though all origins must remain at the UE origin.
        axis = 1 if name in ("Airlock", "Lounge", "Portal") else 0
        cuts = {
            "Airlock": [0],
            "Portal": [0],
            "Shell": [-170, 70],
            "Berth": [-90],
            "Details": [-115],
            "Fabric": [-124],
        }.get(name, [])
        zone = (
            np.digitize(tri[ids, :, axis].mean(1), cuts)
            if len(ids) > 18000
            else np.zeros(len(ids), int)
        )
        # Reuse the existing two opaque sections. No overlay geometry or added slots.
        if solid and name in metal_groups.files:
            assert len(metal_groups[name]) == len(faces)
            zone = metal_groups[name][ids].astype(int)
            assert set(zone.tolist()) == {0, 1}
        for n in np.unique(zone):
            batch = ids[zone == n]
            key = name + ("Body" if solid else "Thin") + str(n)
            polished = (solid and name in metal_groups.files and n == 1) or (
                not solid and name == "Portal"
            )
            if polished:
                assert metal_groups[name][batch].all()
            emit(
                key,
                name,
                tri[batch],
                uv[batch],
                solid,
                name in ("Shell", "Portal", "Airlock", "Berth", "Lounge", "Console")
                and solid,
                polished=polished,
            )


def finish():
    # Linear modulation, narrow range, no seams. Texture is imported as sRGB
    # and centered around 0.5 linear, then multiplied by 2 in the graph.
    rng = np.random.default_rng(706)
    noise = rng.standard_normal((512, 512))
    streak = sum(np.roll(noise, i, axis=1) for i in range(12)) / np.sqrt(12.0)
    signal = np.clip(0.5 + 0.018 * noise + 0.019 * streak, 0.39, 0.61)
    rgba = np.ones((512, 512, 4), np.float32)
    rgba[:, :, :3] = signal[:, :, None]
    image = bpy.data.images.new("Finish", width=512, height=512, float_buffer=True)
    image.pixels.foreach_set(rgba.ravel())
    bpy.context.scene.view_settings.view_transform = "Standard"
    bpy.context.scene.render.image_settings.file_format = "PNG"
    bpy.context.scene.render.image_settings.color_mode = "RGB"
    image.save_render(str(out / "Finish.png"))


original = json.loads((src / "layout.json").read_text())
for name in original:
    if partial and name not in metal_groups.files:
        continue
    if name in ("Stars", "Orbit", "Screen"):
        layout[name] = dict(original[name], source=name, single=False, grain=False)
    else:
        optimize(name)
if not partial:
    finish()
# Conservative fixed-eye visibility. Enclose a 72 degree horizontal FOV and
# aspect >= 4:3. For each unit plane a 6 degree rotation changes the dot
# product by at most 2 sin(3 degrees) times the distance. Expand, never sample.
for name, meta in layout.items():
    path = (src if name in ("Screen", "Orbit", "Stars") else out) / (name + ".fbx")
    p, f, _ = read(path)
    xyz = p[f] * [1, -1, 1] - [238, 0, 142]
    slack = 0.106 * np.linalg.norm(xyz, axis=2) + 2
    possible = np.ones(len(f), dtype=bool)
    for plane in ([1, 0, 0], [0.73, 1, 0], [0.73, -1, 0], [0.55, 0, 1], [0.55, 0, -1]):
        signed = (xyz @ plane) / np.linalg.norm(plane)
        possible &= np.any(signed >= -slack, axis=1)
    meta["vista"] = bool(possible.any())

(out / "layout.json").write_text(
    json.dumps(layout, indent=2) + "\n", encoding="utf8", newline="\n"
)
files = [out / (k + ".fbx") for k in layout if k not in ("Stars", "Orbit", "Screen")]
files += [
    out / "layout.json",
    out / "Finish.png",
    out / "Upholstery.png",
    out / "Weave.png",
    out / "BlueMarble.png",
]
hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
hashes.update(surface_manifest.entries())
(out / "checksums.json").write_text(
    json.dumps(hashes, indent=2) + "\n", encoding="utf8", newline="\n"
)
print("OPTIMIZED", len(layout), sum(m["triangles"] for m in layout.values()))
