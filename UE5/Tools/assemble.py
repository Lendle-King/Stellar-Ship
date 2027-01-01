"""Runs once inside the full UE 5.6 editor. Do not run with system Python."""

import json
import os
from pathlib import Path

import unreal as ue

PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
SRC = PROJECT / "Payload"
OPT = PROJECT / "Optimized"
FLIGHT = OPT / "Flight"
optics = json.loads((FLIGHT / "Optics.json").read_text(encoding="utf8"))
live = os.environ.get("KESTREL_STATIC_METAL") != "1"
SURFACES = OPT / "Surfaces"
catalog = json.loads((SURFACES / "catalog.json").read_text(encoding="utf8"))
details = {tile for _, tile in catalog.values() if tile}
ROOT = "/Game/Optimized"
MAP = ROOT + "/Habitat"
assets = ue.AssetToolsHelpers.get_asset_tools()
lib = ue.EditorAssetLibrary
levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
mel = ue.MaterialEditingLibrary


def require(status, reason):
    if not status:
        raise RuntimeError(reason)


def props(obj, **values):
    for name, value in values.items():
        obj.set_editor_property(name, value)
    return obj


def import_one(path, kind, folder, options=None):
    # Separate folders: e.g. Details.fbx and Details.png have the same stem.
    task = props(
        ue.AssetImportTask(),
        filename=str(path),
        destination_path=ROOT + "/" + folder,
        automated=True,
        replace_existing=True,
        replace_existing_settings=True,
        save=True,
    )
    if options:
        props(task, options=options, factory=ue.FbxFactory())
    assets.import_asset_tasks([task])
    found = [v for v in task.get_objects() if isinstance(v, kind)]
    require(
        len(found) == 1,
        f"Expected a single {kind} in {path}. Got {task.imported_object_paths}",
    )
    return found[0]


inks = dict(
    Stars=(1.8, 2.2, 3),
    Warm=(1.0, 0.52, 0.18),
    Ink=(0.008, 0.013, 0.02),
    Pearl=(0.77, 0.83, 0.83),
    Mint=(0.29, 0.89, 0.72),
)
textures = {}
materials = {}


def sample(key):
    if key in textures:
        return textures[key]
    if key in details or key == "Weave":
        folder = OPT if key == "Weave" else SURFACES
        tex = import_one(folder / (key + ".png"), ue.Texture2D, "Light")
        props(
            tex,
            srgb=True,
            compression_settings=(
                ue.TextureCompressionSettings.TC_BC7
                if key == "Weave"
                else ue.TextureCompressionSettings.TC_DEFAULT
            ),
            address_x=ue.TextureAddress.TA_WRAP,
            address_y=ue.TextureAddress.TA_WRAP,
        )
        require(lib.save_loaded_asset(tex, False), "Cannot save detail tile")
    else:
        path = {
            "Orbit": OPT / "BlueMarble.png",
            "Upholstery": OPT / "Upholstery.png",
        }.get(key, SRC / (key + ".png"))
        if key in catalog:
            path = (
                SURFACES / (catalog[key][0] + ".png")
                if key == "Fabric"
                else FLIGHT / ("Flight_" + key + ".png")
            )
        tex = import_one(path, ue.Texture2D, "Light")
        # Avoid accidental normal-map detection on the blue Earth.
        props(
            tex,
            compression_settings=ue.TextureCompressionSettings.TC_DEFAULT,
            srgb=True,
            address_x=ue.TextureAddress.TA_CLAMP,
            address_y=ue.TextureAddress.TA_CLAMP,
        )
        if key in ("Orbit", "Fabric"):
            props(
                tex,
                compression_settings=ue.TextureCompressionSettings.TC_BC7,
                mip_gen_settings=ue.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE,
            )
        if key == "Upholstery":
            # 512 x 512 light palette and contact pads. Never mix neighbouring fabrics via mips.
            props(
                tex, compression_settings=ue.TextureCompressionSettings.TC_EDITOR_ICON
            )
        if key in ("Upholstery", "Screen"):
            props(
                tex,
                never_stream=True,
                mip_gen_settings=ue.TextureMipGenSettings.TMGS_NO_MIPMAPS,
            )
        require(lib.save_loaded_asset(tex, False), "Cannot save " + key + " atlas")
    textures[key] = tex
    return tex


def reflection(node, base, record):
    index = record["probe"]
    env = import_one(FLIGHT / f"Env{index}.png", ue.Texture2D, "Light")
    props(
        env,
        compression_settings=ue.TextureCompressionSettings.TC_BC7,
        srgb=True,
        address_x=ue.TextureAddress.TA_CLAMP,
        address_y=ue.TextureAddress.TA_CLAMP,
        never_stream=True,
        mip_gen_settings=ue.TextureMipGenSettings.TMGS_NO_MIPMAPS,
    )
    require(lib.save_loaded_asset(env, False), "Cannot save probe")
    sources = {
        "KsBase": base,
        "KsEnv": props(
            node(ue.MaterialExpressionTextureObject, -650, 290), texture=env
        ),
        "KsN": node(ue.MaterialExpressionPixelNormalWS, -650, 560),
        "KsV": node(ue.MaterialExpressionCameraVectorWS, -650, 710),
        "KsP": node(ue.MaterialExpressionWorldPosition, -650, 860),
    }

    def literal(values):
        return "float3(" + ",".join("%.6f" % v for v in values) + ")"

    x, y, z = record["lamp"]
    code = (FLIGHT / "Metal.ush").read_text(encoding="utf8")
    code = code.replace("@LAMP@", literal((100 * y, 100 * x, 100 * z))).replace(
        "@TINT@", literal(record["light"])
    )
    inputs = [props(ue.CustomInput(), input_name=ue.Name(k)) for k in sources]
    custom = props(
        node(ue.MaterialExpressionCustom, -280),
        inputs=inputs,
        output_type=ue.CustomMaterialOutputType.CMOT_FLOAT3,
        code=code,
    )
    for name, source in sources.items():
        require(
            mel.connect_material_expressions(source, "", custom, name),
            "Metal input " + name,
        )
    return custom


def material(meta, mesh_key):
    key = meta["source"]
    label = "M_" + key + ("_Body" if meta["single"] else "_Thin")
    active = live and meta.get("polished", False)
    if active:
        label = "M_Live_" + mesh_key
    if label in materials:
        return materials[label]
    mpath = ROOT + "/Surface/" + label
    if lib.does_asset_exist(mpath):
        mat = lib.load_asset(mpath)
        mel.delete_all_material_expressions(mat)
    else:
        mat = assets.create_asset(
            label, ROOT + "/Surface", ue.Material, ue.MaterialFactoryNew()
        )
    require(mat, "Could not create " + label)
    props(
        mat,
        shading_model=ue.MaterialShadingModel.MSM_UNLIT,
        two_sided=not meta["single"],
    )

    def node(cls, x, y=0):
        return mel.create_material_expression(mat, cls, x, y)

    if key in inks:
        output = props(
            node(ue.MaterialExpressionConstant3Vector, -300),
            constant=ue.LinearColor(*inks[key], 1),
        )
    else:
        tex = sample(key)
        output = props(
            node(ue.MaterialExpressionTextureSampleParameter2D, -600),
            texture=tex,
            parameter_name=ue.Name("ScreenFeed" if key == "Screen" else "Radiance"),
        )
        if active:
            output = reflection(node, output, optics[mesh_key])
        elif meta["grain"]:
            # Baked radiance on UV0, repeated physical finish on UV1.
            tile = props(
                node(ue.MaterialExpressionTextureSample, -890, 320),
                texture=sample("Weave" if key == "Upholstery" else catalog[key][1]),
                const_coordinate=1,
            )
            gain = props(node(ue.MaterialExpressionMultiply, -620, 320), const_b=2.0)
            mix = node(ue.MaterialExpressionMultiply, -300)
            for start, end, pin in [
                (tile, gain, "A"),
                (gain, mix, "B"),
                (output, mix, "A"),
            ]:
                require(
                    mel.connect_material_expressions(start, "", end, pin),
                    label + " " + pin,
                )
            output = mix
        if key == "Orbit":
            mul = props(node(ue.MaterialExpressionMultiply, -300), const_b=1.18)
            require(
                mel.connect_material_expressions(output, "", mul, "A"),
                "Orbit connection",
            )
            output = mul
    require(
        mel.connect_material_property(
            output, "", ue.MaterialProperty.MP_EMISSIVE_COLOR
        ),
        "Emissive connection failed",
    )
    mel.recompile_material(mat)
    require(lib.save_loaded_asset(mat, False), "Cannot save " + label)
    materials[label] = mat
    return mat


def geometry(key, meta):
    ui = props(
        ue.FbxImportUI(),
        automated_import_should_detect_type=False,
        mesh_type_to_import=ue.FBXImportType.FBXIT_STATIC_MESH,
        import_mesh=True,
        import_as_skeletal=False,
        import_materials=False,
        import_textures=False,
        import_animations=False,
    )
    props(
        ui.get_editor_property("static_mesh_import_data"),
        combine_meshes=True,
        convert_scene=False,
        convert_scene_unit=False,
        transform_vertex_to_absolute=True,
        import_uniform_scale=1.0,
        build_nanite=False,
        generate_lightmap_u_vs=False,
        auto_generate_collision=False,
        remove_degenerates=True,
        normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
    )
    folder = SRC if key in ("Screen", "Stars", "Orbit") else OPT
    mesh = import_one(folder / (key + ".fbx"), ue.StaticMesh, "Geometry", ui)
    bbox = mesh.get_bounding_box()
    for field, expected in (("min", meta["low"]), ("max", meta["high"])):
        vec = bbox.get_editor_property(field)
        actual = [vec.x, vec.y, vec.z]
        require(
            max(abs(a - b) for a, b in zip(actual, expected)) < 1.0,
            f"{key} {field}: expected cm {expected}, got {actual}. Check legacy FBX import axes.",
        )
    require(mesh.get_num_triangles(0) > 0, key + " has no triangles")
    if meta["grain"]:
        require(
            ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem).get_num_uv_channels(
                mesh, 0
            )
            >= 2,
            key + " missing finish UV",
        )
    if meta["source"] == "Upholstery":
        # Reimport may retain LODs generated for the old LoungeThin1 asset.
        if mesh.get_num_lods() > 1:
            editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
            require(editor.remove_lods(mesh), "Could not remove old bench LODs")
        require(mesh.get_num_lods() == 1, "Unexpected upholstery LOD count")
    elif (meta["triangles"] >= 10000 or key == "BerthBody1") and key != "Orbit":
        # Keep original triangles near the viewer. Tiny vector signs never reduce.
        editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
        settings = ue.StaticMeshReductionOptions(
            False,
            [
                ue.StaticMeshReductionSettings(1.0, 1.0),
                ue.StaticMeshReductionSettings(0.65, 0.52),
                ue.StaticMeshReductionSettings(0.35, 0.24),
            ],
        )
        editor.set_lods(mesh, settings)
        require(mesh.get_num_lods() == 3, key + " LOD generation failed")
        ue.log(
            f"KESTREL {key} LOD triangles {[mesh.get_num_triangles(i) for i in range(3)]}"
        )
    return mesh


def generate():
    layout = json.loads((OPT / "layout.json").read_text(encoding="utf8"))
    require(len(layout) == 32 and "Screen" in layout, "Incomplete payload")
    require(
        {k for k, v in layout.items() if v.get("polished")} == set(optics),
        "Stale probe mapping",
    )
    ue.log(f"KESTREL view-dependent metal: {live}")
    for folder in ["Geometry", "Light", "Surface"]:
        if not lib.does_directory_exist(ROOT + "/" + folder):
            lib.make_directory(ROOT + "/" + folder)
    meshes = []
    for key, meta in layout.items():
        ue.log("KESTREL importing " + key)
        obj = geometry(key, meta)
        mat = material(meta, key)
        obj.set_material(0, mat)
        require(lib.save_loaded_asset(obj, False), "Cannot save mesh " + key)
        meshes.append((key, obj, mat))
    if (PROJECT / "Content" / "Optimized" / "Habitat.umap").is_file():
        require(levels.load_level(MAP), "Cannot open generated level")
        for actor in actors.get_all_level_actors():
            if ue.Name("KS_Auto") in actor.tags:
                require(actors.destroy_actor(actor), "Cannot refresh generated actor")
    else:
        require(levels.new_level(MAP), "Cannot create generated level")
    for key, obj, mat in meshes:
        actor = actors.spawn_actor_from_object(obj, ue.Vector(0, 0, 0))
        require(actor, "Spawn failed " + key)
        actor.set_actor_label("KS_" + key)
        tags = [ue.Name("KS_Auto"), ue.Name("KS_" + key)]
        if not layout[key]["vista"]:
            tags.append(ue.Name("KS_Interior"))
        props(actor, tags=tags)
        comp = actor.get_component_by_class(ue.StaticMeshComponent)
        comp.set_material(0, mat)
        comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        comp.set_cast_shadow(False)
        # The editor may apply its current placement snapping settings.
        require(
            actor.get_actor_location().length() < 0.01, "Unexpected transform " + key
        )
    spawn = actors.spawn_actor_from_class(ue.PlayerStart, ue.Vector(-294, 0, 101))
    props(spawn, tags=[ue.Name("KS_Auto")])
    require(levels.save_current_level(), "Level save failed")
    require(
        (PROJECT / "Content" / "Optimized" / "Habitat.umap").is_file(),
        "Map file missing",
    )
    (PROJECT / "Saved" / "Kestrel.ready").write_text(
        "32 mesh sections\n", encoding="utf8"
    )
    ue.log("KESTREL_IMPORT_PASS")


generate()
