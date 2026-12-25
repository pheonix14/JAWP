"""Add Nordic houses, climbing stairs, and climbable ladders into /Game/Maps/SouthIceland.umap."""
import json
import os
import unreal

RAW_DIR = r"F:\JAWP\JAW_UE\RawAssets"
with open(os.path.join(RAW_DIR, "SouthIceland_Meta.json"), "r") as f:
    META = json.load(f)

editor_level_lib = unreal.EditorLevelLibrary
editor_asset_lib = unreal.EditorAssetLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
mat_lib = unreal.MaterialEditingLibrary

def make_mat(name, r, g, b, rough=0.82, emissive=False):
    path = f"/Game/SouthIceland/Materials/{name}"
    if editor_asset_lib.does_asset_exist(path):
        return unreal.load_asset(path)
    mat = asset_tools.create_asset(name, "/Game/SouthIceland/Materials", unreal.Material, unreal.MaterialFactoryNew())
    c = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, -80)
    c.constant = unreal.LinearColor(r, g, b, 1.0)
    mat_lib.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    if emissive:
        mat_lib.connect_material_property(c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    rc = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 100)
    rc.r = rough
    mat_lib.connect_material_property(rc, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mat_lib.recompile_material(mat)
    editor_asset_lib.save_asset(path)
    return mat

def import_or_load(filename, asset_name, mat_map):
    path = f"/Game/SouthIceland/Meshes/{asset_name}"
    mesh = unreal.load_asset(path) if editor_asset_lib.does_asset_exist(path) else None
    if not mesh:
        t = unreal.AssetImportTask()
        t.filename = os.path.join(RAW_DIR, filename)
        t.destination_path = "/Game/SouthIceland/Meshes"
        t.destination_name = asset_name
        t.replace_existing = True
        t.automated = True
        t.save = True
        asset_tools.import_asset_tasks([t])
        mesh = unreal.load_asset(path)
    if mesh:
        bs = mesh.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        sms = mesh.get_editor_property("static_materials")
        for sm in sms:
            sn = str(sm.material_slot_name)
            for k, m in mat_map.items():
                if k.lower() in sn.lower():
                    sm.material_interface = m
        mesh.set_editor_property("static_materials", sms)
        editor_asset_lib.save_asset(path)
    return mesh

m_stone = make_mat("M_NordicStone", 0.14, 0.15, 0.18, 0.88)
m_timber = make_mat("M_NordicTimber", 0.24, 0.16, 0.10, 0.80)
m_dark = make_mat("M_NordicTimberDark", 0.11, 0.07, 0.05, 0.82)
m_turf = make_mat("M_TurfRoof", 0.18, 0.27, 0.11, 0.92)
m_win = make_mat("M_WarmWindow", 1.0, 0.72, 0.30, 0.25, emissive=True)
m_rung = make_mat("M_LadderRung", 0.62, 0.42, 0.18, 0.65)

house_mesh = import_or_load("IcelandHouse.obj", "SM_IcelandHouse", {
    "Stone": m_stone, "TimberDark": m_dark, "Timber": m_timber, "TurfRoof": m_turf, "Window": m_win
})
stairs_mesh = import_or_load("WoodenStairs.obj", "SM_WoodenStairs", {
    "TimberDark": m_dark, "Timber": m_timber
})
ladder_mesh = import_or_load("ClimbingLadder.obj", "SM_ClimbingLadder", {
    "TimberDark": m_dark, "Rung": m_rung
})

editor_level_lib.load_level("/Game/Maps/SouthIceland")
sx, sy, sz = META["spawn_xyz"]

# Place 3 Nordic turf-roof houses forming a small coastal village cluster near spawn
if house_mesh:
    houses = [
        (-1100, -1450, 15.0),
        (950, -1750, -22.0),
        (-2150, -2950, 48.0),
    ]
    for i, (ox, oy, yaw) in enumerate(houses):
        a = editor_level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(sx + ox, sy + oy, sz - 15))
        a.set_actor_label(f"JAW_IcelandHouse_{i+1}")
        a.static_mesh_component.set_static_mesh(house_mesh)
        a.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=yaw, roll=0.0), False)

# Place 2 climbable wooden staircases leading up toward village overlooks & roof terrace
if stairs_mesh:
    stairs = [
        (-620, -980, 15.0),
        (580, -1240, -22.0),
    ]
    for i, (ox, oy, yaw) in enumerate(stairs):
        a = editor_level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(sx + ox, sy + oy, sz))
        a.set_actor_label(f"JAW_WoodenStairs_{i+1}")
        a.static_mesh_component.set_static_mesh(stairs_mesh)
        a.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=yaw, roll=0.0), False)

# Place 3 climbable wooden ladders (right beside houses & cliff rock so user can climb immediately)
if ladder_mesh:
    ladders = [
        (-1020, -1185, 15.0),
        (820, -1495, -22.0),
        (160, -820, 0.0),  # freestanding test ladder right in front of PlayerStart
    ]
    for i, (ox, oy, yaw) in enumerate(ladders):
        a = editor_level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(sx + ox, sy + oy, sz))
        a.set_actor_label(f"JAW_ClimbingLadder_{i+1}")
        a.static_mesh_component.set_static_mesh(ladder_mesh)
        a.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=yaw, roll=0.0), False)

saved = editor_level_lib.save_current_level()
unreal.log(f"[JAW] Added houses, stairs, and ladders -> saved={saved}")
