"""Rasterize the per-corner correspondence from light UV to physical surface."""

from pathlib import Path
import numpy as np

root = Path(__file__).resolve().parents[1]
temp = root / "Saved" / "Materials"
out = root / "Optimized" / "Surfaces"
sizes = {
    k: 2048
    for k in ("Berth", "Portal", "Airlock", "Shell", "Console", "Fabric", "Details")
}
sizes["Lounge"] = 1024


def raster(uv, size):
    # Conservative bounds. Pixel centres are then tested with barycentric coordinates.
    xy = uv * size - 0.5
    start = np.maximum(0, np.ceil(xy.min(1)).astype(int))
    stop = np.minimum(size, np.floor(xy.max(1)).astype(int) + 1)
    dims = np.maximum(0, stop - start)
    area = dims.prod(1)
    face = np.full(size * size, -1, np.int32)
    weights = np.zeros((size * size, 2), np.float32)
    for batch in np.split(
        np.arange(len(uv)), np.flatnonzero(np.diff(area.cumsum() // 300000)) + 1
    ):
        if not len(batch):
            continue
        counts = area[batch]
        tri = np.repeat(batch, counts)
        local = np.arange(len(tri)) - np.repeat(counts.cumsum() - counts, counts)
        col = start[tri, 0] + local % dims[tri, 0]
        row = start[tri, 1] + local // dims[tri, 0]
        a, b, c = xy[tri].transpose(1, 2, 0)
        x, y = b - a
        s, t = c - a
        u, v = col - a[0], row - a[1]
        det = x * t - y * s
        det[np.abs(det) < 1e-10] = np.nan
        p = (u * t - v * s) / det
        q = (v * x - u * y) / det
        valid = (p >= -1e-7) & (q >= -1e-7) & (p + q <= 1.0000001)
        idx = (row * size + col)[valid]
        weights[idx, 0] = p[valid]
        weights[idx, 1] = q[valid]
        face[idx] = tri[valid]
    return face.reshape(size, size), weights


def unit(n):
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1.0e-12)


def geometry(key):
    data = dict(np.load(temp / (key + ".npz")))
    uv = data["uv"]
    mapping = out / (key + ".npz")
    if mapping.exists():
        m = dict(np.load(mapping))
        g = m["chart"]
        uv = uv * m["scale"][g, None, None] + m["bias"][g, None, :]
    face, w = raster(uv, sizes[key])
    valid = face >= 0
    np.savez(temp / ("raster_" + key + ".npz"), face=face, w=w[valid.ravel()])
    print(key, "coverage", round(valid.mean(), 3), flush=True)


def normals(data):
    f = data["faces"]
    a, b, c = data["xyz"][f].transpose(1, 0, 2)
    fn = unit(np.cross(b - a, c - a))
    vn = np.zeros_like(data["xyz"])
    for i in f.T:
        np.add.at(vn, i, fn)
    vn = unit(vn)
    # Reject smoothing across hard creases. Keep broad flat panels optically flat.
    ns = vn[f]
    w = np.clip(((ns * fn[:, None, :]).sum(-1) - 0.59) * 4, 0, 1)
    span = np.max(np.linalg.norm(data["xyz"][f] - a[:, None, :], axis=2), axis=1)
    hard = np.isin(
        data["mats"][data["obj"]], ["Ivory", "Pearl", "Slate", "Mat", "Lacquer"]
    )
    w[hard & (span > 0.08)] *= 0.04
    return fn[:, None, :] + (ns - fn[:, None, :]) * w[:, :, None]


if __name__ == "__main__":
    for group in sizes:
        geometry(group)
