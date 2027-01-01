"""Run with Blender 4.3 on v2/Kestrel.blend. Identify authored surfaces before the FBX join."""

from pathlib import Path
import bpy
from mathutils.kdtree import KDTree
import numpy as np
from io_scene_fbx import parse_fbx

root = Path(__file__).resolve().parents[1]
temp = root / "Saved" / "Materials"
temp.mkdir(parents=True, exist_ok=True)
sc = bpy.context.scene
deps = bpy.context.evaluated_depsgraph_get()
groups = {
    "Shell": "Deck Ceiling Port Starboard Aft Structure",
    "Portal": "Portal Window",
    "Airlock": "Airlock",
    "Berth": "Bunk Personal",
    "Fabric": "Linen",
    "Console": "Station Chair",
    "Details": "Accessories Fieldwork Garden Display",
    "Lounge": "Bench Observation",
}


def payload(group):
    def get(node, tag):
        return next(n for n in node.elems if n.id == tag.encode())

    tree, _ = parse_fbx.parse(str(root / "Payload" / (group + ".fbx")))
    geo = get(get(tree, "Objects"), "Geometry")
    p = np.array(get(geo, "Vertices").props[0]).reshape(-1, 3)
    f = np.array(get(geo, "PolygonVertexIndex").props[0]).reshape(-1, 3)
    f[:, 2] = -1 - f[:, 2]
    layer = get(geo, "LayerElementUV")
    uv = np.array(get(layer, "UV").props[0]).reshape(-1, 2)[
        get(layer, "UVIndex").props[0]
    ]
    return p[:, [1, 0, 2]] * [-0.01, 0.01, 0.01], f, uv.reshape(-1, 3, 2)


for group, collections in groups.items():
    vertices, labels, names, bounds, mats = [], [], [], [], []
    for collection in collections.split():
        for ob in sc.collection.children[collection].objects:
            if ob.type not in {"MESH", "CURVE", "FONT"}:
                continue
            obj = ob.evaluated_get(deps)
            mesh = obj.to_mesh()
            if mesh and len(mesh.vertices):
                a = np.empty((len(mesh.vertices), 3), np.float32)
                mesh.vertices.foreach_get("co", a.ravel())
                world = np.array(obj.matrix_world)
                pts = a @ world[:3, :3].T + world[:3, 3]
                mat = mesh.materials[0] if mesh.materials else None
                vertices.extend(pts.tolist())
                labels.extend([len(names)] * len(pts))
                names.append(ob.name.split(".")[0])
                bounds.append([pts.min(0), pts.max(0)])
                mats.append(mat.name if mat else "-")
            obj.to_mesh_clear()
    index = KDTree(len(vertices))
    for j, vertex in enumerate(vertices):
        index.insert(vertex, labels[j])
    index.balance()
    p, f, uv = payload(group)
    match = np.array([index.find(pos)[1:] for pos in p])
    a, b, c = match[f, 0].astype(int).T
    ids = np.where(b == c, b, a)
    bad = match[f, 1].max(1) > 0.0002
    # Preserve the legacy bake if no owner is within 0.2 mm or all corners disagree.
    ids[bad | ((a != b) & (a != c) & (b != c))] = len(names)
    names.append("Unknown")
    mats.append("-")
    bounds.append([[0, 0, 0], [0, 0, 0]])
    print(
        group,
        len(p),
        len(f),
        "unmatched",
        int((ids == len(names) - 1).sum()),
        flush=True,
    )
    if (ids == len(names) - 1).mean() > 0.005:
        raise RuntimeError("Wrong V2 source or changed topology in " + group)
    np.savez(
        temp / (group + ".npz"),
        xyz=p,
        faces=f,
        uv=uv,
        obj=ids,
        names=names,
        mats=mats,
        bounds=bounds,
    )
