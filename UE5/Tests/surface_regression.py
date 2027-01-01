"""Blender -b -P Tests/surface_regression.py -- path/to/previous/UE5"""

import json
import sys
from pathlib import Path
import numpy as np
from io_scene_fbx import parse_fbx

now = Path(__file__).resolve().parents[1] / "Optimized"
old = Path(sys.argv[sys.argv.index("--") + 1]) / "Optimized"
layout = json.loads((now / "layout.json").read_text())
assert layout == json.loads((old / "layout.json").read_text())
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


changed = 0
count = 0
for name, meta in layout.items():
    key = meta["source"]
    if key in catalog and meta["grain"]:
        assert catalog[key][1]
    paths = [
        (base if name not in ("Stars", "Orbit", "Screen") else base.parent / "Payload")
        / (name + ".fbx")
        for base in (old, now)
    ]
    p, f, u = read(paths[0])
    q, g, v = read(paths[1])
    assert np.array_equal(f, g) and np.array_equal(p, q), name
    assert len(u) == len(v)
    for a, b in zip(u[1:], v[1:]):
        assert np.array_equal(a, b), name
    transform = now / "Surfaces" / (key + ".npz")
    if transform.exists():
        data = dict(np.load(transform))
        grid = chart_grid(data)
        idx = grid[tuple(np.floor(v[0][:, ::-1] * 2048).astype(int).T)]
        assert (idx >= 0).all()
        assert np.all(idx.reshape(-1, 3) == idx[::3, None])
        recovered = (v[0] - data["bias"][idx]) / data["scale"][idx, None]
        assert abs(recovered - u[0]).max() < 1e-6, name
        changed += 1
    elif u:
        assert np.array_equal(u[0], v[0]), name
    count += len(f) // 3
assert changed == 11 and count == 526660
print("SURFACE_GEOMETRY_PASS", len(layout), count, changed)
