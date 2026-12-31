"""Split the active area off as a single UV plane and capture its editor-only default."""

from math import cos, sin
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

d = Path(__file__).resolve().parents[1] / "Payload"
d.mkdir(exist_ok=True)
sc = bpy.context.scene
center = Vector((1.572, -0.406, 1.237))
a = -1.30
right = Vector((cos(a), sin(a), 0))
normal = Vector((sin(a), -cos(a), 0))
up = Vector((0, 0, 1))
sc.camera.data.type = "ORTHO"
sc.camera.data.ortho_scale = 1.017
sc.camera.location = center + normal * 0.22
sc.camera.rotation_euler = (-normal).to_track_quat("-Z", "Y").to_euler()
sc.cycles.samples = 5
sc.render.resolution_x = 1024
sc.render.resolution_y = 488
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.filepath = str(d / "Screen.png")
bpy.ops.render.render(write_still=True)
me = bpy.data.meshes.new("Screen")
uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
m = Matrix(((0, 100, 0), (-100, 0, 0), (0, 0, 100)))
me.from_pydata(
    [
        m
        @ (
            center
            + normal * 0.038
            + right * ((u - 0.5) * 1.017)
            + up * ((v - 0.5) * 0.486)
        )
        for u, v in uv
    ],
    [],
    [(0, 1, 2, 3)],
)
layer = me.uv_layers.new()
for i, c in enumerate(uv):
    layer.data[i].uv = c
bpy.ops.object.select_all(action="DESELECT")
o = bpy.data.objects.new("Screen", me)
sc.collection.objects.link(o)
bpy.context.view_layer.objects.active = o
o.select_set(True)
sc.unit_settings.scale_length = 0.01
bpy.ops.export_scene.fbx(
    filepath=str(d / "Screen.fbx"),
    use_selection=True,
    object_types={"MESH"},
    axis_forward="Y",
    axis_up="Z",
    bake_anim=False,
    apply_unit_scale=True,
    mesh_smooth_type="FACE",
    use_triangles=True,
    colors_type="NONE",
)
