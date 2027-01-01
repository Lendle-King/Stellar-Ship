"""Bake Kestrel's graphite, porcelain and guidance-light finish onto the existing surface UVs."""

import sys
import numpy as np
from scipy import ndimage as nd
from PIL import Image
from atlas_geometry import out, temp, sizes

dest = out.parent / "Flight"
dest.mkdir(exist_ok=True)
ice = np.array([0.17, 0.81, 1.0])
warm = np.array([1.0, 0.36, 0.065])
graphite = np.array([0.068, 0.129, 0.19])
navy = np.array([0.113, 0.221, 0.312])
ceramic = np.array([0.855, 1.012, 1.108])


def glow(distance, width):
    q = distance / width
    return np.exp(-q * q) + 0.14 * np.exp(-0.068 * q * q)


def finish(key, name, pos, c, bounds):
    x, y, z = pos.T
    ax = np.abs(x)
    lo, hi = bounds
    center = (lo + hi) * 0.5
    side = [0, 2] if key in ("Airlock", "Portal", "Lounge") else [1, 2]
    i, j = side
    a = pos[:, i] - lo[i]
    b = pos[:, j] - lo[j]
    width, height = hi[i] - lo[i], hi[j] - lo[j]
    edge = np.minimum(np.minimum(a, width - a), np.minimum(b, height - b))

    def trace(dist, thick=0.008, power=0.65, color=ice):
        c[:] += glow(dist, thick)[:, None] * power * color

    def tone(tint, mask=True):
        c[mask] *= tint

    if key == "Shell":
        if name == "Tile":
            tone([0.50, 0.68, 0.84])
            # Recessed longitudinal runners; break at panel joints and tie-downs.
            d = np.abs(ax - 0.437)
            active = ((y + 0.73) % 0.957 > 0.104) & (y < 1.91) & (y > -3.18)
            tone(graphite, (d < 0.044) & active)
            trace(ax - 0.433, 0.010, 0.44 * active[:, None])
            trace(ax - 0.401, 0.007, 0.16 * active[:, None])
            p = (y + 0.59) % 0.957
            ticks = (
                (p > 0.38)
                & (p < 0.51)
                & ((p + 0.45 * ax) % 0.054 > 0.028)
                & (ax > 0.474)
                & (ax < 0.552)
            )
            c[ticks] = warm * 0.46
            # Subtle reflected light on the outer deck.
            trace(ax - 0.91, 0.12, 0.039)
        elif name == "Hatch":
            tone(navy if abs(center[0]) < 0.5 else [0.49, 0.66, 0.76])
            if abs(center[0]) < 0.5:
                d = np.maximum(ax - 0.53, np.abs(y - center[1]) - 0.42)
                tone(graphite, np.abs(d) < 0.023)
                trace(
                    d,
                    0.009,
                    0.26 * ((ax > 0.48) & (abs(y - center[1]) < 0.34))[:, None],
                )
        elif name in ("Light guide", "Diffuser", "Cove guide"):
            c[:] = c.mean(1)[:, None] * [0.67, 0.95, 1.18]
        elif name in ("Air duct", "Crown runner"):
            tone(ceramic)
            if name == "Air duct":
                trace(ax - 1.52, 0.014, 0.30)
        elif name == "Cassette":
            middle = 0.8 < center[2] < 1.83
            tone(ceramic if middle else navy)
            if middle:
                # Offset service spine with an amber alignment marker.
                tone(graphite, (b > 0.93) & (b < 1.061))
                trace(
                    b - 0.952, 0.009, 0.65 * ((a > 0.14) & (a < width - 0.07))[:, None]
                )
                c[(a > 0.045) & (a < 0.105) & (b > 0.968) & (b < 1.016)] = warm * 0.68
            else:
                trace(edge - 0.036, 0.008, 0.11)
        elif name == "Track":
            tone([0.3, 1.05, 1.6])
    elif key == "Portal":
        if name in ("Pressure surround", "Isolation groove"):
            # Signed radius in the straight sections and rounded crown.
            radial = np.hypot(np.maximum(ax - 1.084, 0), np.maximum(z - 2.427, 0))
            d = radial - 0.196
            active = (
                (z > 0.14) & (np.abs(z - 1.33) > 0.225) & ((ax > 0.36) | (z < 2.36))
            )
            tone(
                [0.115, 0.214, 0.295]
                if name == "Pressure surround"
                else [0.5, 0.73, 0.83]
            )
            if name == "Pressure surround":
                tone([1.72, 1.84, 1.96], d > 0.05)
                trace(d, 0.013, 0.8 * active[:, None])
                trace(d - 0.043, 0.006, 0.21 * active[:, None])
                c[
                    (abs(d) < 0.025)
                    & ((abs(z - 0.315) < 0.026) | (abs(z - 1.918) < 0.025))
                ] = (warm * 0.72)
        elif name in (
            "Pressure web",
            "Header",
            "Lintel",
            "Crown inset",
            "Corner gusset",
            "Deck duct",
        ):
            tone(navy)
        elif name == "Service hatch":
            tone(ceramic)
            tone(graphite, (b < 0.165) & (b > 0.065))
            trace(b - 0.126, 0.008, 0.49 * ((a > 0.063) & (a < width - 0.14))[:, None])
        elif name == "Window clamp":
            tone([0.37, 0.58, 0.72])
            trace(ax - 1.27, 0.008, 0.48 * ((z > 0.65) & (z < 2.29))[:, None])
        elif name in ("Status", "Window heat"):
            trace(z - center[2], 0.005, 0.48)
    elif key == "Airlock":
        if name == "Pressure collar":
            tone(graphite)
            r = np.hypot(np.maximum(ax - 0.615, 0), np.maximum(z - 2.125, 0))
            trace(r - 0.211, 0.009, 0.87 * ((ax > 0.43) & (z > 0.115))[:, None])
        elif name == "Hatch leaf":
            tone([0.67, 0.86, 1.025])
            tone(navy, (abs(z - 1.21) < 0.275) | (ax < 0.123))
            trace(ax - 0.15, 0.006, 0.43 * ((z > 0.635) & (z < 1.69))[:, None])
            # Diagonal lock marks.
            bars = (
                (ax > 0.27)
                & (ax < 0.49)
                & (abs(z - 1.355) < 0.037)
                & ((ax - 0.52 * z) % 0.057 < 0.032)
            )
            c[bars] = warm * 0.78
        elif name == "Door insert":
            tone(navy)
            trace(edge - 0.047, 0.006, 0.34)
        elif name in ("Side gasket", "Aft duct", "Side panel"):
            tone(navy)
        elif name in ("Access door", "Supply bin"):
            tone(ceramic)
            tone(navy, (b < 0.087) | (a < 0.065))
            trace(b - 0.052, 0.006, 0.41 * ((a > 0.1) & (a < 0.26))[:, None])
        elif name in ("Aft strip light", "Bus status"):
            tone([0.35, 1.0, 1.44])
    elif key == "Berth":
        if name in ("LockerDoor", "Locker"):
            tone(ceramic)
            tone(navy, (b < 0.162) & (b > 0.052))
            trace(b - 0.069, 0.006, 0.64 * ((a > 0.058) & (a < width - 0.124))[:, None])
            c[(a > width - 0.104) & (a < width - 0.068) & (abs(b - 0.103) < 0.018)] = (
                warm * 0.62
            )
        if name in ("Pod", "Canopy"):
            tone([0.31, 0.44, 0.57])
        if name == "Light arm":
            tone([0.98, 1.18, 1.37])
    elif key == "Console":
        if name == "Lower return":
            tone(navy)
        if name == "Lighting rail":
            tone(navy)
            trace(z - lo[2] - 0.029, 0.006, 0.75)
        if name == "Mat":
            tone([0.65, 0.97, 1.21])
            d = np.minimum(x - 1.037, np.minimum(y + 2.04, 0.435 - y))
            trace(d - 0.026, 0.003, 0.15)
            tick = (
                (x > 1.10)
                & (x < 1.24)
                & (y < -1.86)
                & (y > -1.898)
                & ((x - y * 0.43) % 0.035 < 0.019)
            )
            c[tick] = ice * 0.56
    elif key == "Lounge":
        if name == "Drawer":
            tone(ceramic)
            tone(navy, b < 0.068)
            trace(b - 0.039, 0.006, 0.46 * ((a > 0.058) & (a < 0.31))[:, None])
        if name == "SeatBase":
            tone(navy)
        if name in ("ToeLight", "Wash"):
            c[:] = c.mean(1)[:, None] * [0.25, 0.94, 1.43]
    elif key == "Details":
        if name == "Bezel":
            trace(
                z - lo[2] - 0.013, 0.002, 0.75 * ((abs(y - center[1]) < 0.28))[:, None]
            )
        if name in ("Power bank", "Keycap"):
            tone([0.75, 0.93, 1.19])
        if name == "Felt board":
            tone([0.5, 0.81, 1.13])
        if name == "Task strip":
            tone([0.83, 1.01, 1.09])
    return c


def render(key):
    data = dict(np.load(temp / (key + ".npz")))
    cache = dict(np.load(temp / ("raster_" + key + ".npz")))
    f = cache["face"]
    mask = f >= 0
    idx = f[mask]
    w = cache["w"]
    xyz = data["xyz"][data["faces"]].astype("f")
    image = Image.open(out / ("KS_" + key + ".png")).convert("RGB")
    atlas = np.asarray(image, dtype="f")[::-1].copy() / 255
    atlas = np.where(atlas < 0.04045, atlas / 12.92, ((atlas + 0.055) / 1.055) ** 2.4)
    surface = atlas[mask]
    owner = data["obj"][idx]
    order = np.argsort(owner, kind="stable")
    for inds in np.split(order, np.flatnonzero(np.diff(owner[order])) + 1):
        o = owner[inds[0]]
        bary = np.column_stack([1 - w[inds].sum(1), w[inds]])
        p = np.einsum("ij,ijk->ik", bary, xyz[idx[inds]])
        surface[inds] = finish(
            key, data["names"][o], p, surface[inds], data["bounds"][o]
        )
    atlas[mask] = surface
    # Extend the new finish inside each packed island gutter, including thin strips.
    if (out / (key + ".npz")).exists():
        d = dict(np.load(out / (key + ".npz")))
        for lo, hi in zip(d["lo"], d["hi"]):
            x, y = np.rint(lo * len(f)).astype(int) - 4
            u, v = np.ceil(hi * len(f)).astype(int) + 4
            valid = mask[y:v, x:u]
            tile = atlas[y:v, x:u]
            if valid.any():
                nearest = nd.distance_transform_edt(
                    ~valid, return_distances=False, return_indices=True
                )
                tile[:] = tile[tuple(nearest)]
    rgb = np.clip(atlas, 0, 1)
    encoded = np.where(rgb < 0.0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - 0.055)
    Image.fromarray(np.rint(encoded[::-1] * 255).astype("uint8")).save(
        dest / ("Flight_" + key + ".png")
    )
    print("FLIGHT", key, flush=True)


if __name__ == "__main__":
    for key in sys.argv[1:] or [k for k in sizes if k != "Fabric"]:
        render(key)
