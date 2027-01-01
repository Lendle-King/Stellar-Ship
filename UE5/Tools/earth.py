"""Build the single-sample day arc from NASA Blue Marble (see README for sources)."""

import hashlib
import sys
from pathlib import Path

import bpy
import numpy as np

tools = Path(__file__).resolve().parent
sys.path.insert(0, str(tools))
from upholstery import save_texture

folder = Path(sys.argv[sys.argv.index("--") + 1]).resolve()


def source(name, digest):
    path = folder / name
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Unexpected NASA input " + name)
    image = bpy.data.images.load(str(path))
    w, h = image.size
    rgba = np.empty((h, w, 4), np.float32)
    image.pixels.foreach_get(rgba.ravel())
    bpy.data.images.remove(image)
    return rgba[:, :, :3]


def sample(data, x, y):
    h, w = data.shape[:2]
    x = np.clip(x * w - 0.5, 0, w - 1.001)
    y = np.clip(y * h - 0.5, 0, h - 1.001)
    i, j = x.astype(int), y.astype(int)
    a, b = (x - i)[..., None], (y - j)[..., None]
    return (1 - b) * ((1 - a) * data[j, i] + a * data[j, i + 1]) + b * (
        (1 - a) * data[j + 1, i] + a * data[j + 1, i + 1]
    )


land = source(
    "bluemarble-east-4096.png",
    "d8e3c27035a4be3b1beb96b443d37db8d2852e9421d77dfd16ce86b25171e039",
)
cloud = source(
    "cloud_combined_2048.jpg",
    "daddaad84d7a33bbbc86cdda3f591099f57cee8607b7bcf3b67eb7e4f7a1c793",
)
cloud = cloud[:, :, :1] ** 0.4545
w, h = 4096, 2048
rgb = np.empty((h, w, 3), np.float32)
az = ((np.arange(w) + 0.5) / w - 0.5) * 3.20
# The original arc maps v=.875 to the tangent. Unroll polar UV into the
# eastern hemisphere, looking north across maritime Southeast Asia.
for row in range(0, h, 64):
    v = (np.arange(row, row + 64)[:, None] + 0.5) / h
    r = np.minimum(1.0, v / 0.875) * 0.94 + 0.06
    east = (0.11 + 0.89 * r) * np.sin(az)
    north = r * np.cos(az)
    lon = 113 + 63 * east - 10 * north
    lat = -39 + 79 * north + 11 * east
    base = sample(land, lon / 180, 0.5 + lat / 180)
    # Rotate and rescale the independent weather composite. Not live weather.
    u = 0.50 + 0.452 * east - 0.15 * north
    t = 0.18 + 0.61 * north + 0.12 * east

    def mirror(a):
        return 1 - np.abs(1 - a % 2)

    def coverage(x, y):
        a = sample(cloud, x, y)
        b = sample(cloud, mirror(0.16 + 2.76 * x), mirror(0.35 + 2.8 * y))
        c = sample(cloud, mirror(0.87 + 6.8 * x), mirror(0.2 + 7.2 * y))
        return np.clip((a - 0.08) * 1.1, 0, 1) ** 1.33 * (0.54 + 0.47 * b + 0.46 * c)

    cover = coverage(u, t)
    shadow = coverage(u - 0.0011, t + 0.0024)
    surface = base * [0.48, 0.60, 0.65] + [0.001, 0.016, 0.061]
    surface *= 1 - 0.54 * shadow
    surface = surface * (1 - cover) + cover * [0.91, 0.962, 1.0]
    # Oblique atmospheric path and thin sunlit shell, precomputed in linear RGB.
    s = (v - 0.875) / 0.125
    haze = 0.035 + 0.24 * r**5 + 0.53 * r**22
    day = surface * (1 - haze[..., None]) + haze[..., None] * [0.094, 0.33, 0.82]
    rim = np.exp(-abs(s) * 14)[..., None]
    air = np.exp(-np.maximum(s, 0) * 5.7)[..., None] * [0.081, 0.32, 0.90]
    rgb[row : row + 64] = np.where((s <= 0)[..., None], day, air) + rim * [
        0.55,
        0.56,
        0.30,
    ]
save_texture(tools.parent / "Optimized" / "BlueMarble.png", rgb)
