"""Bake bench fabrics in surface space. Inputs are the original V2 FBX centimetres."""

from math import cos, sin, sqrt
import bpy
from mathutils.bvhtree import BVHTree
import numpy as np


def contact_tiles(q, cloth):
    # The pads have very large planar triangles. Resolve the blanket and pillow
    # contact there per texel, without subdividing or adding a material slot.
    tree = BVHTree.FromPolygons(q.tolist(), cloth.tolist(), all_triangles=True)
    yy, xx = ((np.indices((256, 256)) + 0.5) / 256 - 0.5) * 1.06
    edge = np.maximum(np.abs(xx) - 0.344, np.abs(yy) - 0.330)
    bevel = np.clip(edge / 0.094, 0, 1)
    falloff = np.where(yy < -0.32, 0.72, 0.64)
    base = (1 - 0.09 * (xx / 0.4) ** 2) * (1 - falloff * bevel**1.5)
    freq = np.fft.fftfreq(256) ** 2

    def soften(a, width):
        kernel = np.exp(-2 * np.pi**2 * width**2 * (freq[None, :] + freq[:, None]))
        return np.fft.ifft2(np.fft.fft2(a) * kernel).real

    for center in (-0.802, 0.0, 1.604):
        mask = np.zeros_like(xx)
        if center <= 0:
            for i, j in np.ndindex(mask.shape):
                hit = tree.ray_cast(
                    (xx[i, j] + center, yy[i, j] + 2.536, 0.494), (0, 0, 1), 0.49
                )[3]
                if hit is not None:
                    mask[i, j] = np.exp(-max(hit - 0.028, 0) / 0.115)
        occlusion = 0.61 * soften(mask, 2.8) + 0.37 * soften(mask, 10)
        yield (base * (1 - occlusion))[:, :, None] * [0.064, 0.131, 0.194]


def fabrics(p, faces, out):
    xyz = p[:, [1, 0, 2]] * [-0.01, 0.01, 0.01]
    # Identify whole connected components. Never clip a face at the bench bounds.
    parent = list(range(len(p)))

    def root(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b, c in faces.tolist():
        parent[root(a)] = parent[root(b)] = root(c)
    groups = np.array([root(i) for i in range(len(p))])
    roots, counts = np.unique(groups, return_counts=True)
    material = np.full(len(p), -1)
    for r, count in zip(roots, counts):
        if count not in (13058, 6368, 216):
            continue
        ids = np.flatnonzero(groups == r)
        points = xyz[ids]
        mid = (points.min(0) + points.max(0)) / 2
        if count == 13058 and np.allclose(mid, (-0.493, 2.39, 0.40), atol=0.01):
            material[ids] = 0
        if count == 6368 and np.allclose(mid, (-0.91, 2.634, 0.719), atol=0.01):
            material[ids] = 1
        if count == 216 and np.allclose(mid[1:], (2.536, 0.453), atol=0.002):
            material[ids] = 2
    assert np.bincount(material[material >= 0]).tolist() == [13058, 6368, 1080]
    mask = material[faces[:, 0]] >= 0
    ids, index = np.unique(faces[mask], return_inverse=True)
    f = index.reshape(-1, 3)
    kind = material[ids]
    # Ease the hem forward by up to 14 mm over the drawer pull.
    x, y, z = xyz[ids].T
    pull = (kind == 0) * np.exp(
        -(((x + 0.755) / 0.112) ** 4) - ((z - 0.304) / 0.077) ** 2
    )
    xyz[ids, 1] -= 0.014 * pull
    q = xyz[ids]
    t = q[f]
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1.0e-12)
    norm = np.zeros_like(q)
    for k in f.T:
        np.add.at(norm, k, n)
    norm /= np.maximum(np.linalg.norm(norm, axis=1, keepdims=True), 1.0e-12)
    # Sample cosine-weighted hemispheres against the complete furniture,
    # smoothing only across edges connected within the same piece of cloth.
    tree = BVHTree.FromPolygons(xyz.tolist(), faces.tolist(), all_triangles=True)
    occ = np.zeros(len(q))
    weight = np.zeros(len(q))
    # A few inner blanket triangles poke through the outer shell by ~1 mm.
    # Clear these during AO sampling. The shell is verified closed before culling.
    origins = (q + norm * np.where(kind == 0, 0.0035, 0.00045)[:, None]).tolist()
    for k in range(96):
        z = (k + 0.5) / 48 - 1
        a = k * 2.3999632297
        d = (sqrt(1 - z * z) * cos(a), sqrt(1 - z * z) * sin(a), z)
        w = np.maximum(0, norm @ d)
        weight += w
        for i in np.flatnonzero(w > 0.02):
            distance = tree.ray_cast(origins[i], d, 0.26)[3]
            if distance is not None:
                occ[i] += w[i] * (1 - distance / 0.26) ** 2
    ao = occ / np.maximum(weight, 1.0e-6)
    # Large planar pad triangles must not carry dark corner values across the seat.
    pad = kind == 2
    ao[pad] *= 0.32
    sky = np.maximum(0, norm @ [0.30, 0.42, 0.855])
    fill = np.maximum(0, norm @ [-0.5, -0.74, 0.45])
    shade = (0.135 + 0.86 * sky + 0.29 * fill) * (1 - 0.91 * ao) ** 1.45
    a = f.ravel()
    b = np.roll(f, 1, axis=1).ravel()
    w = np.exp(-np.linalg.norm(q[a] - q[b], axis=1) / 0.022)
    for _ in range(3):
        avg = np.bincount(a, weights=w * shade[b]) / np.maximum(
            np.bincount(a, weights=w), 1.0e-7
        )
        shade = 0.52 * shade + 0.48 * avg
    # One palette lookup per fragment. Shared vertices have exactly the same
    # outgoing radiance, independent of the old light atlas and its UV islands.
    uv = np.stack([np.clip(shade / 1.35, 0.006, 0.994), (kind + 0.5) / 4], axis=1)
    x, y, z = q.T
    uv[~pad, 0] *= 0.5
    center = np.round(x[pad] / 0.802) * 0.802
    local = np.stack([x[pad] - center, y[pad] - 2.536], axis=1)
    # Radial extension wraps the top texels around the bevel and front face.
    local *= (1 + (0.5215 - z[pad, None]) * 1.7) / 1.06
    sector = np.where(center == -0.802, 0, np.where(center == 0, 1, 2))
    offsets = np.array([[0, 1], [1, 1], [1, 0]])
    uv[pad] = (offsets[sector] + 0.5 + local) / 2
    tiles(out, contact_tiles(q, f[~pad[f[:, 0]]]))
    weave = np.stack([x + 0.14 * y, y - 0.94 * z], axis=1)
    weave[kind == 1, 1] = (z - 0.62 * y)[kind == 1]
    weave[pad, 1] = (y + z)[pad]
    positions = q[:, [1, 0, 2]] * [100, -100, 100]
    return mask, positions[f], uv[f], (weave / 0.235)[f]


def save_texture(path, rgb):
    h, w = rgb.shape[:2]
    rgba = np.ones((h, w, 4), np.float32)
    rgba[:, :, :3] = rgb
    image = bpy.data.images.new(path.stem, width=w, height=h, float_buffer=True)
    image.pixels.foreach_set(rgba.ravel())
    sc = bpy.context.scene
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.dither_intensity = 0
    image.save_render(str(path))
    bpy.data.images.remove(image)


def tiles(out, pads):
    colors = np.array([[0.60, 0.493, 0.36], [0.115, 0.195, 0.166]])
    light = (np.arange(256) + 0.5) / 256 * 1.35
    tint = np.stack(
        [1.07 - 0.078 * light, np.ones_like(light), 0.89 + 0.145 * light], 1
    )
    rgb = colors[:, None, :] * light[None, :, None] * tint
    atlas = np.empty((512, 512, 3))
    atlas[:256, :256] = np.repeat(rgb, 128, axis=0)
    atlas[256:, :256], atlas[256:, 256:], atlas[:256, 256:] = pads
    save_texture(out / "Upholstery.png", atlas)
    # Periodic two-over-two twill with thread thickness variation.
    rng = np.random.default_rng(180)
    j, i = np.indices((512, 512))
    u = (i + 0.35 * np.sin(j * np.pi / 32)) / 4
    v = (j + 0.33 * np.sin(i * np.pi / 64)) / 4
    warp = (np.floor(u) - np.floor(v)) % 4 < 2
    cross = np.where(warp, u, v)
    irregular = rng.standard_normal(128)[i // 4] + rng.standard_normal(128)[j // 4]
    signal = (
        0.5
        - 0.062 * np.cos(2 * np.pi * cross)
        + 0.018 * irregular
        + 0.024 * (2 * warp - 1)
        + 0.022 * rng.standard_normal(i.shape)
    )
    save_texture(out / "Weave.png", signal[:, :, None])
