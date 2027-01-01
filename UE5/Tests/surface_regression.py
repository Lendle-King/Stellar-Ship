"""Blender -b -P Tests/surface_regression.py -- path/to/previous/UE5"""

import json
import sys
from pathlib import Path
import numpy as np
from io_scene_fbx import parse_fbx

now = Path(__file__).resolve().parents[1] / "Optimized"
old = Path(sys.argv[sys.argv.index("--") + 1]) / "Optimized"
layout = json.loads((now / "layout.json").read_text())
previous = json.loads((old / "layout.json").read_text())
assert previous.keys() == layout.keys()
same_pages = (old / "Surfaces" / "catalog.json").exists()
catalog = json.loads((now / "Surfaces/catalog.json").read_text())


def read(path):
    def get(node, key):
        return next(n for n in node.elems if n.id == key)

    tree, _ = parse_fbx.parse(str(path))
    geom = get(get(tree, b"Objects"), b"Geometry")
    p = np.array(get(geom, b"Vertices").props[0])
    f = np.array(get(geom, b"PolygonVertexIndex").props[0])
    layers = []
    for elem in geom.elems:
        if elem.id == b"LayerElementUV":
            uv = np.array(get(elem, b"UV").props[0]).reshape(-1, 2)
            layers.append(uv[get(elem, b"UVIndex").props[0]])
    return p, f, layers


def chart_grid(mapping):
    grid = np.full((2048, 2048), -1, np.int32)
    for k, (lo, hi) in enumerate(zip(mapping["lo"], mapping["hi"])):
        a, b = np.rint(lo * 2048).astype(int) - 4
        c, d = np.ceil(hi * 2048).astype(int) + 4
        assert min(a, b) >= 0 and max(c, d) <= 2048
        assert (grid[b:d, a:c] == -1).all()
        grid[b:d, a:c] = k
    return grid


def groups(folder, items, restore=False):
    # Preserve corner winding, positions and all UV channels while allowing a
    # closed component to change draw group within its own material family.
    collected = {}
    count = changed = 0
    for name, meta in items.items():
        key = meta["source"]
        if key in catalog and meta["grain"]:
            assert catalog[key][1]
        path = (
            folder
            if name not in ("Stars", "Orbit", "Screen")
            else folder.parent / "Payload"
        ) / (name + ".fbx")
        p, f, layers = read(path)
        assert len(f) == 3 * meta["triangles"]
        assert (f.reshape(-1, 3)[:, 2] < 0).all()
        f[f < 0] = -f[f < 0] - 1
        transform = now / "Surfaces" / (key + ".npz")
        if transform.exists():
            data = dict(np.load(transform))
            grid = chart_grid(data)
            idx = grid[tuple(np.floor(layers[0][:, ::-1] * 2048).astype(int).T)]
            assert (idx >= 0).all()
            assert np.all(idx.reshape(-1, 3) == idx[::3, None])
            if restore:
                layers[0] = (layers[0] - data["bias"][idx]) / data["scale"][idx, None]
            changed += 1
        family = (key, meta["single"], meta["grain"], meta["vista"], len(layers))
        corners = np.column_stack([p.reshape(-1, 3)[f]] + layers)
        assert np.isfinite(corners).all()
        collected.setdefault(family, []).append(corners.reshape(len(f) // 3, -1))
        count += len(f) // 3
    assert count == 526660
    if folder == now:
        assert changed == 11
    return {k: np.concatenate(v) for k, v in collected.items()}


def ordered(a):
    return a[np.lexsort(a.T[::-1])]


before = groups(old, previous)
after = groups(now, layout, restore=not same_pages)
assert before.keys() == after.keys()
for key, a in before.items():
    b = after[key]
    assert a.shape == b.shape, key
    a, b = ordered(a), ordered(b)
    if same_pages:
        assert np.array_equal(a, b), key
    else:
        stride = 3 + 2 * key[-1]
        a, b = a.reshape(-1, stride), b.reshape(-1, stride)
        assert np.array_equal(a[:, :3], b[:, :3]) and np.array_equal(
            a[:, 5:], b[:, 5:]
        ), key
        if key[-1]:
            assert abs(a[:, 3:5] - b[:, 3:5]).max() < 1e-6, key
print(
    "SURFACE_GEOMETRY_PASS",
    len(layout),
    sum(len(a) for a in after.values()),
    "same pages",
    same_pages,
)
