"""Run in Blender 4.3.2 on the packed V2 file. No add-ons or external assets."""

import ctypes as ct
import os
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

root = Path(__file__).resolve().parents[1]
out = root / "Payload"
out.mkdir(exist_ok=True)
sc = bpy.context.scene
assert bpy.app.background and sc.camera.name == "Hero"
groups = {
    "Shell": (2048, "Deck Ceiling Port Starboard Aft Structure"),
    "Portal": (2048, "Portal Window"),
    "Airlock": (1024, "Airlock"),
    "Berth": (1024, "Bunk Personal"),
    "Fabric": (2048, "Linen"),
    "Console": (2048, "Station Chair"),
    "Details": (2048, "Accessories Fieldwork Garden Display"),
    "Lounge": (1024, "Bench Observation"),
}
choice = (
    sys.argv[sys.argv.index("--") + 1 :]
    if "--" in sys.argv
    else list(groups) + ["Orbit", "Stars"]
)
assert all(k in list(groups) + ["Orbit", "Stars"] for k in choice)
sc.render.engine = "CYCLES"
sc.cycles.samples = int(os.getenv("BAKE_SPP", "12"))
sc.cycles.max_bounces = 4
sc.cycles.diffuse_bounces = 3
sc.cycles.glossy_bounces = 2
sc.cycles.sample_clamp_indirect = 2
sc.cycles.use_adaptive_sampling = False
sc.cycles.use_denoising = False
sc.cycles.use_light_tree = True
# Keep the external vista out of the light sampler. Eight local area lights
# already provide its fill. Limit mirror bounce in the view-independent atlas.
for m in bpy.data.materials:
    if not m.use_nodes:
        continue
    if m.name in ("Star", "Vista"):
        m.cycles.emission_sampling_method = "NONE"
    b = m.node_tree.nodes.get("Principled BSDF")
    if b and b.inputs["Metallic"].default_value > 0.68:
        b.inputs["Metallic"].default_value = 0.54
        b.inputs["Roughness"].default_value = 0.39

sc.render.bake.use_pass_transmission = False
sc.render.bake.use_pass_glossy = True
sc.render.bake.use_pass_direct = True
sc.render.bake.use_pass_indirect = True
sc.render.bake.use_pass_emit = True
sc.render.bake.use_pass_diffuse = True
sc.render.bake.use_pass_color = True
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGB"
sc.render.image_settings.color_depth = "8"
# The screen will be drawn in world space by the running game.
for ob in list(sc.collection.children["Display"].objects):
    if ob.name.split(".")[0] in {
        "Gauge",
        "UI",
        "Divider",
        "History",
        "Separator",
        "Progress",
    }:
        bpy.data.objects.remove(ob, do_unlink=True)
bpy.data.objects["Observation glass"].hide_render = True
bpy.context.view_layer.update()


def clean(im):
    # Use the CPU OpenImageDenoise 2 library shipped with Blender 4.3.
    lib = Path(bpy.app.binary_path).parent
    candidates = [
        lib / "lib/libOpenImageDenoise.so.2",
        lib / "OpenImageDenoise.dll",
        lib / "../Resources/lib/libOpenImageDenoise.2.dylib",
    ]
    oidn = ct.CDLL(str(next(p for p in candidates if p.exists())))
    ptr, cstr, sz = ct.c_void_p, ct.c_char_p, ct.c_size_t

    def call(name, ret, args, *values):
        f = getattr(oidn, "oidn" + name)
        f.argtypes = args
        f.restype = ret
        return f(*values)

    dev = call("NewDevice", ptr, [ct.c_int], 1)
    assert dev
    call("CommitDevice", None, [ptr], dev)
    filt = call("NewFilter", ptr, [ptr, cstr], dev, b"RT")
    assert filt
    w, h = im.size
    pixels = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(pixels)
    rgba = pixels.reshape(-1, 4)
    src = np.clip(rgba[:, :3], 0, 6).copy()
    target = np.empty_like(src)
    for k, v in [(b"color", src), (b"output", target)]:
        call(
            "SetSharedFilterImage",
            None,
            [ptr, cstr, ptr, ct.c_int, sz, sz, sz, sz, sz],
            filt,
            k,
            v.ctypes.data,
            3,
            w,
            h,
            0,
            0,
            0,
        )
    call("SetFilterBool", None, [ptr, cstr, ct.c_bool], filt, b"hdr", True)
    call("CommitFilter", None, [ptr], filt)
    call("ExecuteFilter", None, [ptr], filt)
    msg = cstr()
    err = call("GetDeviceError", ct.c_int, [ptr, ct.POINTER(cstr)], dev, ct.byref(msg))
    assert err == 0, msg.value
    call("ReleaseFilter", None, [ptr], filt)
    call("ReleaseDevice", None, [ptr], dev)
    rgba[:, :3] = target
    im.pixels.foreach_set(pixels)
    im.update()


def select(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def combine(name, collections):
    obs = [
        o
        for c in collections.split()
        for o in sc.collection.children[c].objects
        if o.type in {"MESH", "CURVE", "FONT"}
    ]
    # First convert to evaluated world geometry, retaining the authored UV maps.
    select(obs)
    bpy.ops.object.convert(target="MESH")
    converted = list(bpy.context.selected_objects)
    for o in converted:
        for i, uv in enumerate(o.data.uv_layers):
            uv.name = "Source" + str(i)
    select(converted)
    bpy.ops.object.join()
    ob = bpy.context.object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    ob.name = "KS_" + name
    return ob


def atlas(ob, name, size):
    me = ob.data
    if not len(me.uv_layers):
        me.uv_layers.new(name="Source0")
    me.uv_layers[0].active_render = True
    atlas = me.uv_layers.new(name="Light", do_init=False)
    me.uv_layers.active = atlas
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.18, island_margin=0, correct_aspect=False)
    bpy.ops.uv.pack_islands(
        rotate=True,
        rotate_method="CARDINAL",
        margin_method="ADD",
        margin=1.9 / size,
        shape_method="AABB",
    )
    bpy.ops.object.mode_set(mode="OBJECT")
    me.uv_layers.active = me.uv_layers["Light"]
    im = bpy.data.images.new(
        "Bake_" + name, width=size, height=size, alpha=False, float_buffer=True
    )
    for mat in me.materials:
        if not mat:
            continue
        mat.use_nodes = True
        tree = mat.node_tree
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = im
        tree.nodes.active = node
    print("BAKING", name, len(me.loop_triangles), size, flush=True)
    bpy.ops.object.bake(
        type="COMBINED",
        margin=4,
        margin_type="EXTEND",
        use_clear=True,
        uv_layer="Light",
    )
    clean(im)
    im.filepath_raw = str(out / (name + ".png"))
    im.save_render(filepath=im.filepath_raw, scene=sc)
    return im


def write(ob, name):
    # Convert the Blender metre frame to FBX centimetres. UE mirrors FBX Y.
    mesh = ob.data.copy()
    copy = bpy.data.objects.new(name, mesh)
    sc.collection.objects.link(copy)
    matrix = Matrix(((0, 100, 0, 0), (-100, 0, 0, 0), (0, 0, 100, 0), (0, 0, 0, 1)))
    mesh.transform(matrix @ ob.matrix_world)
    mesh.materials.clear()
    if name in groups:
        for layer in list(mesh.uv_layers):
            if layer.name != "Light":
                mesh.uv_layers.remove(layer)
    if len(mesh.uv_layers):
        mesh.uv_layers.active_index = 0
        mesh.uv_layers[0].active_render = True
    select([copy])
    print("EXPORT", name, len(mesh.loop_triangles), flush=True)
    sc.unit_settings.scale_length = 0.01
    bpy.ops.export_scene.fbx(
        filepath=str(out / (name + ".fbx")),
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
    sc.unit_settings.scale_length = 1
    bpy.data.objects.remove(copy, do_unlink=True)
    bpy.data.meshes.remove(mesh)


for name in choice:
    print("START", name, flush=True)
    if name in groups:
        size, collections = groups[name]
        ob = combine(name, collections)
        im = atlas(ob, name, int(os.getenv("SIZE", size)))
    elif name == "Orbit":
        ob = bpy.data.objects["Orbital arc"]
        im = bpy.data.images["SyntheticHorizon"]
        im.save(filepath=str(out / "Orbit.png"))
    else:
        ob = bpy.data.objects["Star field"]
    write(ob, name)
    print("DONE", name, flush=True)
