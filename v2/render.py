import os
import sys
from pathlib import Path

import bpy

root = Path(__file__).resolve().parent
sc = bpy.context.scene
sc.cycles.samples = int(os.getenv("SPP", "32"))
sc.render.resolution_x = int(os.getenv("WIDTH", "1280"))
sc.render.resolution_y = round(sc.render.resolution_x * 9 / 16)
sc.cycles.use_denoising = os.getenv("DENOISE", "1") == "1"
sc.render.image_settings.file_format = "JPEG"
sc.render.image_settings.quality = 96
names = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
for name in names or ["Hero"]:
    if name not in {
        "Hero",
        "Studio",
        "Rest",
        "Lookout",
        "Materials",
        "Return",
        "Cabin",
        "DeskView",
    }:
        raise ValueError(name)
    sc.camera = bpy.data.objects[name]
    sc.render.filepath = str(root / "preview" / (name + ".jpg"))
    bpy.ops.render.render(write_still=True)
