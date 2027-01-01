"""Pack disjoint coating and hardware pages in each atlas. Offline only."""

from pathlib import Path
import numpy as np
from scipy import ndimage as nd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

root = Path(__file__).resolve().parents[1]
tmp = root / "Saved" / "Materials"
out = root / "Optimized" / "Surfaces"
out.mkdir(exist_ok=True)


def pack(size, height, wh, ids, padding):
    # Nonrotating skyline placement keeps every tangent frame intact.
    skyline = np.zeros(size, dtype=int)
    dims = np.ceil(wh[ids]).astype(int) + padding * 2
    offset = np.empty_like(dims)
    for j in np.argsort(-dims[:, 1], kind="stable"):
        w, h = dims[j]
        if w > size:
            return None
        levels = nd.maximum_filter1d(skyline, w, origin=-(w // 2))[: size - w + 1]
        x = levels.argmin()
        y = levels[x]
        if y + h > height:
            return None
        skyline[x : x + w] = y + h
        offset[j] = x + padding, y + padding
    return offset


def charts(key, size=2048):
    d = np.load(tmp / (key + ".npz"))
    uv = d["uv"]
    _, index = np.unique(uv.reshape(-1, 2), axis=0, return_inverse=True)
    i = index.ravel()
    j = np.roll(index.reshape(-1, 3), 1, 1).ravel()
    total, chart = connected_components(
        csr_matrix((np.ones(len(i)), (i, j))), directed=False
    )
    group = chart[index.reshape(-1, 3)[:, 0]]
    lo = np.ones((total, 2))
    hi = np.zeros((total, 2))
    np.minimum.at(lo, group, uv.min(1))
    np.maximum.at(hi, group, uv.max(1))
    obj = d["obj"]
    name = d["names"][obj]
    mat = d["mats"][obj]
    priority = np.ones(len(obj))
    hardware = np.isin(mat, ["Alloy", "Titanium", "Stud", "Brass", "Trim"])
    priority[hardware] = 1.2
    priority[
        np.isin(
            name,
            [
                "Liner",
                "Shell",
                "DeckCore",
                "Bulkhead",
                "Pod",
                "Isolation groove",
                "Pressure web",
                "Aft duct",
                "Side gasket",
                "Gasket",
                "Rear gasket",
            ],
        )
    ] = 0.45
    priority[
        np.isin(
            name,
            [
                "Cassette",
                "Supply bin",
                "LockerDoor",
                "Drawer",
                "Locker",
                "Padding",
                "Head",
                "Service hatch",
                "Hatch leaf",
                "Door insert",
                "Access door",
            ],
        )
    ] = 1.35
    priority[
        np.isin(
            name,
            [
                "Grip",
                "Drawer lever",
                "Riser",
                "Fastener well",
                "Handhold bush",
                "Handhold anchor",
                "Reading pocket",
                "Door status",
                "Hinge",
                "Travel pouch",
            ],
        )
    ] = 2.3
    priority[
        np.isin(name, ["pillow_03", "Grip sleeve", "Handhold", "Reading lamp"])
    ] = 4.3
    weight = np.zeros(total)
    np.maximum.at(weight, group, priority)
    metal = np.zeros(total, bool)
    np.logical_or.at(metal, group, hardware)
    span = (hi - lo) * weight[:, None]
    area = span.prod(1)
    split = round(np.clip(area[metal].sum() / area.sum(), 0.14, 0.52) * size)
    offset = np.zeros_like(lo)
    ratio = np.zeros(total)
    for page, y, h in [(metal, 0, split), (~metal, split, size - split)]:
        ids = np.flatnonzero(page)
        scale = np.sqrt(h * size / area[page].sum())
        for _ in range(50):
            pos = pack(size, h, span * scale, ids, 4)
            if pos is not None:
                break
            scale *= 0.948
        assert pos is not None
        offset[ids] = pos + [0, y]
        ratio[ids] = weight[ids] * scale / size
    bias = offset / size - lo * ratio[:, None]
    remapped = uv * ratio[group, None, None] + bias[group, None, :]
    assert remapped.min() >= 0 and remapped.max() <= 1
    occupied = np.zeros((size, size), dtype=bool)
    for a, b in zip(offset, offset + (hi - lo) * ratio[:, None] * size):
        x, y = np.rint(a).astype(int) - 4
        right, top = np.ceil(b).astype(int) + 4
        assert min(x, y) >= 0 and max(top, right) <= size
        assert not occupied[y:top, x:right].any()
        occupied[y:top, x:right] = True
    assert total < 65536
    np.savez_compressed(
        out / (key + ".npz"),
        chart=group.astype(np.uint16),
        scale=ratio,
        bias=bias,
        lo=offset / size,
        hi=offset / size + (hi - lo) * ratio[:, None],
    )
    print(
        key, total, split, np.round(np.percentile(ratio, [0, 50, 100]), 2), flush=True
    )


if __name__ == "__main__":
    for key in ("Airlock", "Berth", "Portal", "Shell"):
        charts(key)
