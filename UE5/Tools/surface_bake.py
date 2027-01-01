"""Offline surface shader and UV rasterizer. Run with CPython, NumPy, SciPy and Pillow."""

import io
import sys
import zipfile
import numpy as np
from scipy import ndimage as nd
from PIL import Image
from atlas_geometry import root, temp, out, sizes, unit, normals
from cc0_inputs import folder, manifest, verify

for path, meta in manifest.items():
    verify(folder / path, meta)


def texture(src):
    with Image.open(src) as image:
        return np.asarray(image.convert("RGB"), np.float32)[::-1] / 255


def output(name, linear):
    if not np.isfinite(linear).all():
        raise ValueError(name)
    rgb = np.clip(linear, 0, 1)
    encoded = np.where(rgb < 0.0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - 0.055)
    Image.fromarray(np.rint(encoded[::-1] * 255).astype("uint8")).save(
        out / (name + ".png"), compress_level=5
    )


def channels(name):
    # Preserve OpenGL normal Y orientation. Albedo is sRGB, other inputs linear.
    if name in ("wool_boucle", "cotton_jersey"):

        def load(k):
            return texture(folder / (name + "_" + k + "_1k.jpg"))

        albedo, normal, arm = load("diff"), load("nor_gl"), load("arm")
        rough, metal = arm[:, :, 1], arm[:, :, 2]
    else:
        with zipfile.ZipFile(folder / (name + ".zip")) as z:

            def load(k):
                return texture(io.BytesIO(z.read(name + "_1K-PNG_" + k + ".png")))

            albedo, normal, rough = (
                load("Color"),
                load("NormalGL"),
                load("Roughness")[:, :, 0],
            )
            metal = (
                load("Metalness")[:, :, 0]
                if name.startswith("Metal")
                else np.zeros_like(rough)
            )
    # Extract neutral value from the scan. Keep Kestrel's own paint and dye colours.
    albedo = (albedo**2.2).mean(2)
    return np.stack(
        [
            albedo / max(albedo.mean(), 0.001) - 1,
            normal[:, :, 0] * 2 - 1,
            normal[:, :, 1] * 2 - 1,
            rough,
            metal,
        ],
        axis=-1,
    )


paint, oxide, steel, rib, stitch, cotton, wool = [
    channels(k)
    for k in (
        "Plastic010",
        "Metal011",
        "Metal032",
        "Fabric026",
        "Fabric048",
        "cotton_jersey",
        "wool_boucle",
    )
]


def detail(name, signal, strength):
    # Same UV1 and one sample as the previous Finish node. No real-time PBR graph.
    s = signal.reshape(512, 2, 512, 2).mean((1, 3))
    s = (s - s.mean()) / max(s.std(), 1e-5)
    value = np.clip(0.5 + strength * s, 0.29, 0.71)
    output(name, np.repeat(value[:, :, None], 3, 2))


detail("Satin", paint[:, :, 3] - 0.7 * paint[:, :, 1] + 0.08 * oxide[:, :, 0], 0.021)
detail("Brush", steel[:, :, 3] + 0.13 * oxide[:, :, 0] + 0.65 * steel[:, :, 2], 0.036)
detail(
    "Loom",
    0.38 * cotton[:1024, :, 0] + cotton[:1024, :, 2] + 0.15 * paint[:, :, 3],
    0.034,
)
detail("Desk", 0.10 * rib[:, :, 0] + paint[:, :, 3] + 0.46 * paint[:, :, 2], 0.027)


# Low-pass the scan channels at the size of their material-space footprint.
# The separate UV1 tiles above retain the full near-field grain.
for scan, width in (
    (steel, 2.1),
    (oxide, 2.3),
    (paint, 2.0),
    (rib, 1.4),
    (cotton, 1.8),
    (wool, 1.1),
):
    nd.gaussian_filter(scan, (width, width, 0), output=scan, mode="wrap")


def prefilter():
    # Horizontal wrap on the panorama, clamp at the poles. Filter in linear radiance.
    levels = []
    for i in range(5):
        env = np.load(temp / ("capture%d.npy" % i))
        # Restore light-source range lost to the old LDR light maps.
        env = env * (
            1 + 3.2 * np.clip((env.max(2, keepdims=True) - 0.66) / 0.34, 0, 1) ** 2
        )
        levels.append(
            [
                nd.gaussian_filter(env, (s, s, 0), mode=("nearest", "wrap", "nearest"))
                for s in (2.6, 9, 24)
            ]
        )
    return np.asarray(levels)


probes = np.load(temp / "probes.npy").astype("f")
environment = prefilter()


def reflection(point, n, r, probe):
    # One representative eye per zone. This reflection is intentionally static.
    eye = unit(probes[probe] - point)
    nv = (n * eye).sum(1)
    ray = 2 * nv[:, None] * n - eye
    u = (np.arctan2(ray[:, 0], ray[:, 1]) / (2 * np.pi) + 0.5) * 1024
    v = (np.arcsin(np.clip(ray[:, 2], -1, 1)) / np.pi + 0.5) * 512
    ix = np.floor(u).astype(int) % 1024
    iy = np.clip(v.astype(int), 0, 511)
    band = np.clip((r - 0.14) * 4, 0, 1.999)
    low = band.astype(int)
    a = environment[probe, low, iy, ix]
    b = environment[probe, low + 1, iy, ix]
    return a + (b - a) * (band - low)[:, None], np.abs(nv)


def beam(d, width):
    return np.exp(-((d / width) ** 2))


def dot(a, b):
    return (a * b).sum(1)


def sample(tex, u, v):
    return tex[
        np.floor(v * 1024).astype(int) % len(tex),
        np.floor(u * 1024).astype(int) % tex.shape[1],
    ].T


METAL, PAINT, CLOTH, RUBBER, CASE, DUVET, PILLOW, LEATHER = range(1, 9)


def records(data):
    result = []
    for name, mat in zip(data["names"], data["mats"]):
        k = 0
        if mat in ("Trim", "Stud", "Alloy", "Titanium", "Brass"):
            k = METAL
        if mat in ("Ivory", "Pearl", "Lacquer"):
            k = PAINT
        if mat in ("Pillow", "Sage", "Wool", "Linen"):
            k = CLOTH
        if mat in ("Seal", "Slate", "Mat"):
            k = RUBBER
        if mat == "Leather":
            k = LEATHER
        if name in (
            "LockerDoor",
            "Supply bin",
            "Access door",
            "Door insert",
            "Locker",
            "Drawer",
            "Service hatch",
            "Storage",
            "Hatch leaf",
        ):
            k = CASE
        if name == "Duvet":
            k = DUVET
        if name == "pillow_03":
            k = PILLOW
        result.append(
            (
                k,
                {
                    "Trim": 0.18,
                    "Stud": 0.70,
                    "Titanium": 0.56,
                    "Brass": 0.67,
                    "Alloy": 0.88,
                }.get(mat, 0),
                mat == "Brass",
                name in ("Cassette", "Hatch", "Tile"),
                name in ("Padding", "Head"),
                name in ("Grip sleeve", "Handhold", "Riser", "Drawer lever", "Grip"),
                name in ("Mat", "Tile"),
            )
        )
    return np.array(result, dtype="f")


def shade(key, k, base, pos, n, limits, record):
    x, y, z = pos.T
    major = np.argmax(abs(n), axis=1)
    rows = np.arange(len(x))
    i = np.where(major == 0, 1, 0)
    j = np.where(major == 2, 1, 2)
    u, v = pos[rows, i], pos[rows, j]
    # Signed distance to the perimeter in object space, independent of UV charts.
    left = u - limits[rows, 0, i]
    right = limits[rows, 1, i] - u
    bottom = v - limits[rows, 0, j]
    top = limits[rows, 1, j] - v
    d = np.minimum(np.minimum(left, right), np.minimum(bottom, top))
    probe = np.where(
        y > 1.03,
        4,
        np.where(y < -2.18, 0, np.where(x < -0.93, 1, np.where(x > 0.93, 2, 3))),
    )
    if key == "Portal":
        probe = np.where(y < 1.15, 3, 4)
    if key == "Airlock":
        probe[:] = 0
    if key == "Berth":
        probe = np.where(n[:, 0] > 0.65, 3, 1)
    rgb = base.copy()
    if k in (METAL, PAINT, CASE, RUBBER, LEATHER):
        if k == METAL:
            # Axis-aligned grain and roughness for satin stainless and anodised trim.
            grain = sample(oxide, u / 0.46, v / 0.46)
            a, s, t, r, m = sample(steel, u / 0.31, v / 0.47)
            r = np.clip(
                0.31
                + 0.94 * (r - 0.407)
                + 0.55 * (grain[3] - 0.53)
                + 0.036 * record[:, 5],
                0.24,
                0.48,
            )
            a = a + 0.5 * grain[0]
            s += grain[1] * 0.85
            t += grain[2] * 0.85
        elif k in (PAINT, CASE):
            a, s, t, r, m = sample(paint, u / 0.78, v / 0.78)
            fine = sample(oxide, u / 0.62, v / 0.62)
            a += 0.145 * fine[0]
            r = np.clip(r + (0.06 if k == PAINT else -0.05), 0.23, 0.53)
        else:
            a, s, t, r, m = sample(rib, u / 0.73, v / 0.69)
            r = np.clip(0.66 + 0.28 * (r - 0.75), 0.48, 0.78)
        bumpy = n.copy()
        bumpy[rows, i] += s * 0.59
        bumpy[rows, j] += t * 0.59
        env, nv = reflection(pos, unit(bumpy), r, probe)
        fresnel = (1 - np.minimum(nv, 1)) ** 5
        if k == METAL:
            value = record[:, 1] * m
            # Keep the original indirect light and dark crevices. Compress bright sources.
            radiance = env / (1 + 0.63 * env)
            tint = np.where(
                record[:, 2, None] > 0.5, [1.5, 0.86, 0.43], [0.89, 0.99, 1.12]
            )
            visibility = np.clip(np.sqrt(base.mean(1) / 0.055), 0.12, 1)
            spec = (0.09 + 0.59 * value + 0.12 * fresnel) * visibility
            rgb = (
                base * (0.75 + 0.18 * value)[:, None] + radiance * tint * spec[:, None]
            )
            # Broad strips at the upper cove, warm work lamp and cold window.
            # A fixed, anisotropic lobe keeps highlights coherent around cylinders.
            view = unit(probes[probe] - pos)
            for point, tone in [
                ([0, 0.68, 2.67], [0.33, 0.26, 0.17]),
                ([0.15, 2.91, 1.81], [0.18, 0.34, 0.52]),
                ([1.62, -0.81, 1.84], [0.31, 0.195, 0.083]),
            ]:
                incident = unit(point - pos)
                h = unit(incident + view)
                lobe = np.maximum(dot(n, h), 0) ** (2 / (r * r))
                weight = lobe * np.clip(dot(n, incident) * 2, 0, 1) * value * visibility
                rgb += weight[:, None] * tone

            rgb *= np.clip(1 + 0.69 * a + 2.0 * t, 0.76, 1.24)[:, None]
            # Machined ferrules and the knurled centre of the grab rail.
            grip = (record[:, 5] > 0.5) & (abs(n[:, 2]) < 0.52)
            ribbing = 0.5 + 0.5 * np.cos(z * 2 * np.pi / 0.012)
            rgb *= (1 - 0.105 * grip * ribbing)[:, None]
        elif k in (PAINT, CASE):
            exposure = np.clip(base.mean(1) / 0.125, 0.04, 1.0)
            spec = (0.046 + 0.13 * fresnel) * (1 - 0.7 * r) * exposure
            rgb = base * (1 + 0.88 * a - 0.25 * (r - 0.39))[:, None] + (
                spec[:, None] * env
            ) / (1 + 0.38 * env)
            # Soft enamel edge and an inset seam with a light-catching lip.
            face = np.abs(n).max(1) > 0.982
            line = 0.043 if k == CASE else 0.033
            enabled = face * ((record[:, 3] > 0.5) | (k == CASE))
            rim = beam(d - line, 0.0044)
            bevel = beam(d - line - 0.008, 0.004)
            rgb *= (1 + enabled * (-0.31 * rim + 0.145 * bevel))[:, None]
            if k == CASE:
                rgb *= np.where(
                    (d < line)[:, None], [0.83, 0.865, 0.88], [0.973, 1, 1.035]
                )
                # A narrow anodised bronze indicator across the lower left of storage fronts.
                inlay = (
                    face
                    & (bottom > 0.061)
                    & (bottom < 0.071)
                    & (left > 0.066)
                    & (left < 0.165)
                    & (right > 0.12)
                )
                rgb[inlay] *= [0.88, 0.53, 0.26]
            else:
                rgb *= np.array([0.976, 1, 1.025])
        else:
            rgb = base * np.clip(1 + 0.117 * a + 0.20 * t, 0.77, 1.23)[:, None]
            rgb += (
                env
                * (0.02 + 0.055 * fresnel)[:, None]
                * np.clip(base.mean(1)[:, None] * 13, 0.12, 1)
            )
            rgb *= (1 - 0.42 * beam(d - 0.028, 0.003) * record[:, 6])[:, None]
    else:
        fold = k == DUVET
        if fold:
            u = x + 0.68 * (0.765 - z).clip(0)
            v = y + 0.09 * z
        if k == PILLOW:
            u = x + 0.52 * y
            v = y - 0.92 * z
        a, s, t, r, m = sample(wool if fold else cotton, u / 0.338, v / 0.338)
        fiber = np.clip(
            1 + 0.27 * a + 0.46 * t - 0.22 * s - 0.10 * (r - 0.76), 0.72, 1.29
        )
        if fold:
            # Recolour the old plaid using its luminance, retain folds and contact.
            light = base.mean(1)
            rgb = 0.46 * base + 0.65 * light[:, None] * [0.83, 1.26, 1.04]
            # Woven linen bands, a broken double running stitch and soft quilt channels.
            edge = np.abs(v + 0.635 + 0.019 * np.sin(7 * u) + 0.19 * (z - 0.75))
            band = (
                beam(edge - 0.026, 0.0055)
                + 0.58 * beam(edge - 0.044, 0.0034)
                + 0.37 * beam(edge, 0.014)
            )
            rgb = rgb * (1 - 0.24 * band[:, None]) + light[:, None] * band[:, None] * [
                2.33,
                1.93,
                1.26,
            ]
            seam = np.abs((v + 0.034) % 0.265 - 0.1325)
            rgb *= (1 - 0.19 * beam(seam, 0.007) + 0.115 * beam(seam - 0.012, 0.006))[
                :, None
            ]
            rgb += (light * 0.22 * beam(seam, 0.002) * ((u % 0.012) < 0.006))[:, None]
        elif k == PILLOW:
            # Suppress old low-resolution occlusion speckles on the linen pillow.
            sky = np.clip(
                0.245 + 0.52 * n[:, 2] + 0.10 * n[:, 0] - 0.18 * n[:, 1], 0.09, 1
            )
            shade = np.clip((z - 0.764) * 12, 0.12, 1)
            rgb = 0.29 * base + (0.71 * sky * shade)[:, None] * [0.86, 0.585, 0.391]
            # Small piping shadow on the rolled rim, in local height.
            rim = z - 0.86 - 0.37 * y
            rgb *= (1 - 0.18 * beam(rim, 0.004) + 0.10 * beam(rim - 0.007, 0.004))[
                :, None
            ]
        else:
            pad = record[:, 4]
            pattern = sample(stitch, u / 1.65, v / 1.65)
            fiber *= np.clip(
                1 + pad * (0.51 * pattern[0] + 0.32 * pattern[2]), 0.57, 1.29
            )
            rgb *= (
                1
                + pad * (-0.35 * beam(d - 0.048, 0.005) + 0.16 * beam(d - 0.057, 0.004))
            )[:, None]
        rgb *= fiber[:, None]
    return rgb


def bake(key):
    data = dict(np.load(temp / (key + ".npz")))
    size = sizes[key]
    cache = dict(np.load(temp / ("raster_" + key + ".npz")))
    face = cache["face"]
    ids = face[face >= 0]
    coords = data["xyz"][data["faces"]].astype("f")
    smooth = normals(data).astype("f")
    uv = data["uv"].astype("f")
    light = texture(root / "Payload" / (key + ".png"))
    light = np.where(light <= 0.04045, light / 12.92, ((light + 0.055) / 1.055) ** 2.4)
    result = np.zeros((len(ids), 3), np.float32)
    kinds = records(data)
    owner = data["obj"][ids]
    bounds = data["bounds"].astype("f")
    tags = kinds[owner, 0]
    for k in range(9):
        idx = np.flatnonzero(tags == k)
        for start in range(0, len(idx), 131072):
            dst = idx[start : start + 131072]
            f = ids[dst]
            w = cache["w"][dst]
            weights = np.column_stack([1 - w.sum(1), w])

            def interp(arr):
                return np.einsum("ij,ijk->ik", weights, arr[f])

            pixel = interp(uv).T * len(light) - 0.5
            base = np.stack(
                [
                    nd.map_coordinates(ch, pixel[::-1], order=1, mode="nearest")
                    for ch in light.transpose(2, 0, 1)
                ],
                axis=1,
            )
            o = owner[dst]
            result[dst] = (
                shade(
                    key,
                    k,
                    base,
                    interp(coords),
                    unit(interp(smooth)),
                    bounds[o],
                    kinds[o],
                )
                if k
                else base
            )
    atlas = np.zeros((size, size, 3), np.float32)
    atlas[face >= 0] = result
    # Preserving original islands on unmodified charts also protects subpixel glyphs.
    if not (out / (key + ".npz")).exists():
        atlas[face < 0] = light[face < 0]
    else:
        mapping = dict(np.load(out / (key + ".npz")))
        filled = face >= 0
        # Extend only within the island's own rectangle first. For tiny fasteners
        # narrower than a sample, recover colour from the original light map.
        for chart, (lo, hi) in enumerate(zip(mapping["lo"], mapping["hi"])):
            x0, y0 = np.rint(lo * size).astype(int) - 4
            x1, y1 = np.ceil(hi * size).astype(int) + 4
            sl = np.s_[y0:y1, x0:x1]
            tile = atlas[sl]
            matte = filled[sl]
            if matte.any():
                ids_near = nd.distance_transform_edt(
                    ~matte, return_distances=False, return_indices=True
                )
                tile[:] = tile[tuple(ids_near)]
            else:
                uv = (0.5 * (lo + hi) - mapping["bias"][chart]) / mapping["scale"][
                    chart
                ]
                x, y = np.clip((uv * len(light)).astype(int), 0, len(light) - 1)
                tile[:] = light[y, x]
            matte[:] = True
        nearest = nd.distance_transform_edt(
            ~filled, return_distances=False, return_indices=True
        )
        atlas[~filled] = atlas[tuple(nearest[:, ~filled])]
    output("KS_" + key, atlas)
    print(
        "SURFACE",
        key,
        len(ids),
        "shaded",
        int((tags != 0).sum()),
        "metal",
        int((tags == METAL).sum()),
        flush=True,
    )


for name in sys.argv[1:] or sizes:
    bake(name)
