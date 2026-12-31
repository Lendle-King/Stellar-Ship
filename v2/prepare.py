"""Select CC0 model components from the downloaded sets. No external .blend is run."""

from pathlib import Path

import bpy
from mathutils import Matrix, Vector

assert bpy.app.background
root = Path(__file__).resolve().parent
base = root / "sources"
bpy.ops.wm.read_factory_settings(use_empty=True)
for f in ["textiles.glb", "office_notepads.gltf", "potted_plant_04.gltf"]:
    bpy.ops.import_scene.gltf(filepath=str(base / f))
    for o in list(bpy.context.selected_objects):
        if o.type != "MESH" or not (
            o.name
            in (
                "pillow_01",
                "pillow_03",
                "blanket_01",
                "curtain_01",
                "office_notepads_note_stack",
                "office_notepads_note_sheet",
                "office_notepads_a4_stack",
                "office_notepads_a4_b",
            )
            or o.name.startswith("potted_plant_04")
        ):
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        if f == "textiles.glb":
            o.data.materials.clear()
        o.data.transform(o.matrix_world)
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
        if not o.name.startswith("potted_plant_04"):
            vv = list(zip(*[v.co[:] for v in o.data.vertices]))
            center = Vector(
                [
                    (max(axis) + min(axis)) / 2 if i < 2 else min(axis)
                    for i, axis in enumerate(vv)
                ]
            )
            for v in o.data.vertices:
                v.co -= center
        o.data.update()
bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(
    filepath=str(root / "assets" / "library.blend"), compress=True
)
