"""Run with ordinary Python. Optionally pass --compiler /path/to/glslangValidator."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from PIL import Image
import numpy as np

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "Tools"))
import prefilter

parser = argparse.ArgumentParser()
parser.add_argument("--compiler")
args = parser.parse_args()
flight = root / "Optimized" / "Flight"
layout = json.loads((flight.parent / "layout.json").read_text())
params = json.loads((flight / "Optics.json").read_text())
assert set(params) == {k for k, v in layout.items() if v.get("polished")}
assert {v["probe"] for v in params.values()} == set(range(5))
assert sum(layout[k]["triangles"] for k in params) == 51208
assert len(layout) == 32 and sum(v["triangles"] for v in layout.values()) == 526660
assert {k for k, v in layout.items() if v["vista"]} == {"Orbit", "Stars"}
assert sum(layout[k]["grain"] for k in params) == 3

# Test the material's octahedral projection against the inverse map, both hemispheres.
n = prefilter.directions().reshape(128, 128, 3)[1:-1, 1:-1]
p = n[..., :2] / np.abs(n).sum(-1, keepdims=True)
p = np.where(n[..., 2:] < 0, (1 - np.abs(p[..., ::-1])) * np.sign(p), p)
xy = np.stack(np.meshgrid(np.arange(1, 127), np.arange(1, 127)), axis=-1)
assert np.allclose(0.5 + p * 63 / 128, (xy + 0.5) / 128)
# Constant radiance must survive convolution. Synthetic axes test orientation.
assert np.allclose(prefilter.integrate(np.full((16, 32, 3), 0.25), 0.25, 16), 0.25)
u, v = np.meshgrid(
    ((np.arange(1024) + 0.5) / 1024 - 0.5) * 2 * np.pi,
    ((np.arange(512) + 0.5) / 512 - 0.5) * np.pi,
)
xyz = np.stack([np.cos(v) * np.cos(u), np.cos(v) * np.sin(u), np.sin(v)], -1)
assert np.allclose(
    prefilter.integrate(0.25 * (1 + xyz), 0, 4)[1:-1, 1:-1], 0.25 * (1 + n), atol=0.0001
)

template = (flight / "Metal.ush").read_text()
assert template.count("Texture2DSampleLevel(") == 1
for name, entry in params.items():
    with Image.open(flight / ("Env%d.png" % entry["probe"])) as img:
        assert (
            img.size == (128, 128) and img.mode == "RGB" and np.std(np.asarray(img)) > 5
        )
    if args.compiler:
        pre = """Texture2D KsEnv;
SamplerState KsEnvSampler;
#define Texture2DSampleLevel(t,s,u,l) t.SampleLevel(s,u,l)
float3 main(float3 KsN : NORMAL,float3 KsV : TEXCOORD0,float3 KsP : TEXCOORD1,float3 KsBase : COLOR) : SV_Target {
"""

        def literal(vals):
            return "float3(" + ",".join("%.6f" % v for v in vals) + ")"

        x, y, z = entry["lamp"]
        body = template.replace("@LAMP@", literal((y * 100, x * 100, z * 100))).replace(
            "@TINT@", literal(entry["light"])
        )
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / (name + ".hlsl")
            src.write_text(pre + body + "\n}")
            subprocess.run(
                [
                    args.compiler,
                    "-D",
                    "-S",
                    "frag",
                    "-e",
                    "main",
                    "-V",
                    str(src),
                    "-o",
                    str(src.with_suffix(".spv")),
                ],
                check=True,
            )
print("OPTICS_PASS", len(params), "probes")
