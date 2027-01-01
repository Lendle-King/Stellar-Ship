"""GGX preintegration for Kestrel's five fixed roughness zones. No runtime convolution."""

from pathlib import Path
import json
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates

root = Path(__file__).resolve().parents[1]
flight = root / "Optimized" / "Flight"


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def directions():
    # One pixel outside each folded edge continues the opposite hemisphere.
    p = (np.arange(128) + 0.5 - 64) / 63
    x, y = np.meshgrid(p, p)
    z = 1 - np.abs(x) - np.abs(y)
    t = np.maximum(-z, 0)
    return unit(
        np.stack([x - np.sign(x) * t, y - np.sign(y) * t, z], axis=-1).reshape(-1, 3)
    )


def integrate(env, roughness, count=256):
    # Unreal +X = Blender +Y. bottom-up equirectangular capture.
    n = directions()
    tangent = unit(np.cross([0.0, 0.0, 1.0], n))
    bitangent = np.cross(n, tangent)
    total = np.zeros_like(n)
    weight = 0.0
    # Restore contrast on the clipped, already display-referred emissive strips.
    env = env * (
        1 + 3.4 * np.clip((env.max(axis=2, keepdims=True) - 0.68) / 0.32, 0, 1) ** 2
    )
    for i in range(count):
        xi = (i + 0.5) / count
        cos2 = (1 - xi) / (1 + (roughness**4 - 1) * xi)
        ndl = 2 * cos2 - 1
        if ndl <= 0:
            break
        phi = i * 2.399963229728653
        l = ndl * n + 2 * np.sqrt(cos2 * (1 - cos2)) * (
            np.cos(phi) * tangent + np.sin(phi) * bitangent
        )
        u = (np.arctan2(l[:, 1], l[:, 0]) / (2 * np.pi) + 0.5) * env.shape[1] - 0.5
        v = (np.arcsin(np.clip(l[:, 2], -1, 1)) / np.pi + 0.5) * env.shape[0] - 0.5
        for j in range(3):
            total[:, j] += ndl * map_coordinates(
                env[..., j], [v.clip(0, env.shape[0] - 1), u], order=1, mode="grid-wrap"
            )
        weight += ndl
    return (total / weight).reshape(128, 128, 3)


if __name__ == "__main__":
    for record in json.loads((flight / "Optics.json").read_text()).values():
        i = record["probe"]
        linear = integrate(
            np.load(root / "Saved" / "Flight" / f"capture{i}.npy"), record["roughness"]
        )
        assert np.isfinite(linear).all()
        print(i, np.percentile(linear, [0, 50, 90, 99, 100]))
        x = np.clip(linear / 4, 0, 1)
        encoded = np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)
        Image.fromarray(np.rint(255 * encoded).astype("uint8")).save(
            flight / f"Env{i}.png"
        )
