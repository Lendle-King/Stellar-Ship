"""Track fixed points on the portal handrail over the first shot of optics_walk.py."""

from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates

saved = Path(__file__).resolve().parents[1] / "Saved"
a = np.load(saved / "Materials" / "Portal.npz")
p, q, r = a["xyz"][a["faces"][a["names"][a["obj"]] == "Handhold"]].transpose(1, 0, 2)


def unit(v):
    return v / np.linalg.norm(v)


def find(source, dest):
    direction = unit(dest - source)
    h = np.cross(direction, r - p)
    det = ((q - p) * h).sum(1)
    inv = 1 / np.where(abs(det) > 1e-10, det, np.nan)
    u = inv * ((source - p) * h).sum(1)
    cross = np.cross(source - p, q - p)
    v = inv * (direction * cross).sum(1)
    t = inv * ((r - p) * cross).sum(1)
    return source + direction * t[(t > 0) & (u >= 0) & (v >= 0) & (u + v <= 1)].min()


points = [
    find(np.array([0.605, -0.475, 1.53]), np.array([1.16, 0.23, z]))
    for z in np.linspace(1.39, 1.59, 11)
]
deviations = {}
for variant in ["Static", "After"]:
    samples = []
    for i in range(48):
        t = (1 - np.cos(np.pi * i / 47)) / 2
        eye = np.array([0.31 + 0.59 * t, -0.57 + 0.19 * t, 1.64 - 0.22 * t])
        d = unit([1.16, 0.24, 1.454] - eye)
        right = unit(np.cross(d, [0, 0, 1]))
        up = np.cross(right, d)
        length = (47 - 10 * t) * 640 / 36
        delta = points - eye
        x = 319.5 + length * (delta @ right) / (delta @ d)
        y = 179.5 - length * (delta @ up) / (delta @ d)
        im = np.asarray(
            Image.open(saved / f"Walk{variant}/{i:03d}.jpg").convert("L")
        ).astype(float)
        samples.append(map_coordinates(im, [y, x], order=1))
    deviations[variant] = np.std(samples, axis=0)
    print(
        variant,
        np.round(np.min(samples, axis=0)),
        np.round(np.max(samples, axis=0)),
        np.round(np.std(samples, axis=0), 1),
    )

assert np.median(deviations["Static"]) < 2
assert np.median(deviations["After"]) > 4
print(
    "VIEW_RESPONSE_PASS",
    {k: round(float(np.median(v)), 2) for k, v in deviations.items()},
)
