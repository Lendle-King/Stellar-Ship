"""Runs once inside the full UE 5.6 editor. Do not run with system Python."""

import json
from pathlib import Path

import unreal as ue

PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
SRC = PROJECT / "Payload"
ROOT = "/Game/Generated"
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


def material(key):
    label = "M_" + key
    mpath = ROOT + "/Surface/" + label
    if lib.does_asset_exist(mpath):
        mat = lib.load_asset(mpath)
        mel.delete_all_material_expressions(mat)
    else:
        mat = assets.create_asset(
            label, ROOT + "/Surface", ue.Material, ue.MaterialFactoryNew()
        )
    require(mat, "Could not create " + label)
    props(mat, shading_model=ue.MaterialShadingModel.MSM_UNLIT, two_sided=True)

    def node(cls, x, y=0):
        return mel.create_material_expression(mat, cls, x, y)

    if key == "Stars":
        output = props(
            node(ue.MaterialExpressionConstant3Vector, -300),
            constant=ue.LinearColor(1.8, 2.2, 3, 1),
        )
    else:
        tex = import_one(SRC / (key + ".png"), ue.Texture2D, "Light")
        # Avoid accidental normal-map detection on the blue Earth.
        props(
            tex,
            compression_settings=ue.TextureCompressionSettings.TC_DEFAULT,
            srgb=True,
            address_x=ue.TextureAddress.TA_CLAMP,
            address_y=ue.TextureAddress.TA_CLAMP,
        )
        if key in ("Orbit", "Screen"):
            props(
                tex,
                never_stream=True,
                mip_gen_settings=ue.TextureMipGenSettings.TMGS_NO_MIPMAPS,
            )
        require(lib.save_loaded_asset(tex, False), "Cannot save " + key + " atlas")
        output = props(
            node(ue.MaterialExpressionTextureSampleParameter2D, -600),
            texture=tex,
            parameter_name=ue.Name("ScreenFeed" if key == "Screen" else "Radiance"),
        )
        if key == "Orbit":
            mul = props(node(ue.MaterialExpressionMultiply, -300), const_b=2.7)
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
    mesh = import_one(SRC / (key + ".fbx"), ue.StaticMesh, "Geometry", ui)
    bbox = mesh.get_bounding_box()
    for field, expected in (("min", meta["low"]), ("max", meta["high"])):
        vec = bbox.get_editor_property(field)
        actual = [vec.x, vec.y, vec.z]
        require(
            max(abs(a - b) for a, b in zip(actual, expected)) < 1.0,
            f"{key} {field}: expected cm {expected}, got {actual}. Check legacy FBX import axes.",
        )
    require(mesh.get_num_triangles(0) > 0, key + " has no triangles")
    return mesh


def generate():
    layout = json.loads((SRC / "layout.json").read_text(encoding="utf8"))
    require(len(layout) == 11 and "Screen" in layout, "Incomplete payload")
    for folder in ["Geometry", "Light", "Surface"]:
        if not lib.does_directory_exist(ROOT + "/" + folder):
            lib.make_directory(ROOT + "/" + folder)
    meshes = []
    for key, meta in layout.items():
        ue.log("KESTREL importing " + key)
        obj = geometry(key, meta)
        mat = material(key)
        obj.set_material(0, mat)
        require(lib.save_loaded_asset(obj, False), "Cannot save mesh " + key)
        meshes.append((key, obj, mat))
    if (PROJECT / "Content" / "Generated" / "Habitat.umap").is_file():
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
        props(actor, tags=[ue.Name("KS_Auto"), ue.Name("KS_" + key)])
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
        (PROJECT / "Content" / "Generated" / "Habitat.umap").is_file(),
        "Map file missing",
    )
    (PROJECT / "Saved" / "Kestrel.ready").write_text(
        "11 mesh sections\n", encoding="utf8"
    )
    ue.log("KESTREL_IMPORT_PASS")


generate()
