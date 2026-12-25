"""Import the Dream Glass & Cedar House, scenic asphalt road, and seamless PBR textures
into /Game/Maps/SouthIceland.umap with complex-as-simple walk-in collision & real warm lighting.
"""
import json
import math
import os
import unreal

RAW_DIR = r"F:\JAWP\JAW_UE\RawAssets"
with open(os.path.join(RAW_DIR, "SouthIceland_Meta.json"), "r") as f:
    META = json.load(f)

editor_level_lib = unreal.EditorLevelLibrary
editor_asset_lib = unreal.EditorAssetLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
mat_lib = unreal.MaterialEditingLibrary

for d in ["/Game/Dream", "/Game/Dream/Meshes", "/Game/Dream/Materials", "/Game/Dream/Textures"]:
    if not editor_asset_lib.does_directory_exist(d):
        editor_asset_lib.make_directory(d)

def import_asset(filename, dest, name):
    task = unreal.AssetImportTask()
    task.filename = os.path.join(RAW_DIR, filename)
    task.destination_path = dest
    task.destination_name = name
    task.replace_existing = True
    task.automated = True
    task.save = True
    asset_tools.import_asset_tasks([task])
    return unreal.load_asset(f"{dest}/{name}")

t_moss = import_asset("T_Iceland_Moss.png", "/Game/Dream/Textures", "T_Iceland_Moss")
t_wood = import_asset("T_Dream_Wood.png", "/Game/Dream/Textures", "T_Dream_Wood")
t_road = import_asset("T_Volcanic_Road.png", "/Game/Dream/Textures", "T_Volcanic_Road")

def make_tex_mat(name, tex, rough=0.72, spec=0.45, uv_scale=1.0, two_sided=True):
    path = f"/Game/Dream/Materials/{name}"
    if editor_asset_lib.does_asset_exist(path):
        mat = unreal.load_asset(path)
        mat_lib.delete_all_material_expressions(mat)
    else:
        mat = asset_tools.create_asset(name, "/Game/Dream/Materials", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("two_sided", two_sided)
    ts = mat_lib.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -220, -60)
    if tex:
        ts.texture = tex
    tc = mat_lib.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -480, -60)
    tc.u_tiling = uv_scale
    tc.v_tiling = uv_scale
    mat_lib.connect_material_expressions(tc, "", ts, "UVs")
    mat_lib.connect_material_property(ts, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    rc = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -220, 140)
    rc.r = rough
    mat_lib.connect_material_property(rc, "", unreal.MaterialProperty.MP_ROUGHNESS)
    sc = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -220, 220)
    sc.r = spec
    mat_lib.connect_material_property(sc, "", unreal.MaterialProperty.MP_SPECULAR)
    mat_lib.recompile_material(mat)
    editor_asset_lib.save_asset(path)
    return mat

def make_solid_mat(name, r, g, b, rough=0.5, metallic=0.0, em=(0,0,0), opacity=1.0):
    path = f"/Game/Dream/Materials/{name}"
    if editor_asset_lib.does_asset_exist(path):
        mat = unreal.load_asset(path)
        mat_lib.delete_all_material_expressions(mat)
    else:
        mat = asset_tools.create_asset(name, "/Game/Dream/Materials", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("two_sided", True)
    if opacity < 0.99:
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    c = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -280, -80)
    c.constant = unreal.LinearColor(r, g, b, 1.0)
    mat_lib.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rc = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -280, 60)
    rc.r = rough
    mat_lib.connect_material_property(rc, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mc = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -280, 140)
    mc.r = metallic
    mat_lib.connect_material_property(mc, "", unreal.MaterialProperty.MP_METALLIC)
    if em[0] + em[1] + em[2] > 0.01:
        ec = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -280, 220)
        ec.constant = unreal.LinearColor(em[0], em[1], em[2], 1.0)
        mat_lib.connect_material_property(ec, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    if opacity < 0.99:
        oc = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -280, 320)
        oc.r = opacity
        mat_lib.connect_material_property(oc, "", unreal.MaterialProperty.MP_OPACITY)
    mat_lib.recompile_material(mat)
    editor_asset_lib.save_asset(path)
    return mat

m_moss_tex = make_tex_mat("M_IcelandMossTex", t_moss, rough=0.86, spec=0.22, uv_scale=1.0)
m_wood = make_tex_mat("M_DreamWood", t_wood, rough=0.62, spec=0.35, uv_scale=1.0)
m_road = make_tex_mat("M_VolcanicRoad", t_road, rough=0.68, spec=0.50, uv_scale=1.0)
m_stone = make_solid_mat("M_DreamStone", 0.24, 0.26, 0.29, rough=0.84)
m_steel = make_solid_mat("M_DreamSteel", 0.11, 0.13, 0.16, rough=0.36, metallic=0.85)
m_glass = make_solid_mat("M_DreamGlass", 0.50, 0.78, 0.92, rough=0.06, metallic=0.1, opacity=0.28)
m_ember = make_solid_mat("M_DreamEmber", 1.0, 0.40, 0.08, rough=0.4, em=(9.0, 2.8, 0.45))
m_fabric = make_solid_mat("M_DreamFabric", 0.16, 0.22, 0.30, rough=0.92)

sm_house = import_asset("DreamHouse.obj", "/Game/Dream/Meshes", "SM_DreamHouse")
sm_road = import_asset("DreamRoad.obj", "/Game/Dream/Meshes", "SM_DreamRoad")

if sm_house:
    bs = sm_house.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    hmats = sm_house.get_editor_property("static_materials")
    hmap = {
        "DreamWood": m_wood, "DreamStone": m_stone, "DreamSteel": m_steel,
        "DreamGlass": m_glass, "DreamEmber": m_ember, "DreamFabric": m_fabric,
    }
    for sm in hmats:
        sn = str(sm.material_slot_name)
        for k, mat in hmap.items():
            if k.lower() in sn.lower():
                sm.material_interface = mat
    sm_house.set_editor_property("static_materials", hmats)
    editor_asset_lib.save_asset("/Game/Dream/Meshes/SM_DreamHouse")

if sm_road:
    bs = sm_road.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    rmats = sm_road.get_editor_property("static_materials")
    for sm in rmats:
        sm.material_interface = m_road
    sm_road.set_editor_property("static_materials", rmats)
    editor_asset_lib.save_asset("/Game/Dream/Meshes/SM_DreamRoad")

# Also upgrade M_MossLava to use textured moss pattern (WorldAligned? simple nice green texture via TexCoord or rich color)
# Note: SM_SouthIceland_Terrain has no UVs, so keep M_MossLava clean vivid Icelandic moss color!

editor_level_lib.load_level("/Game/Maps/SouthIceland")
world = editor_level_lib.get_editor_world()
sx, sy, sz = META["spawn_xyz"]

# Remove any old DreamHouse / DreamRoad / old blocky House_1 (right where Dream House sits!)
for act in list(editor_level_lib.get_all_level_actors()):
    lbl = act.get_actor_label()
    if lbl.startswith("DREAM_") or lbl in ("JAW_IcelandHouse_1", "JAW_WoodenStairs_1", "JAW_ClimbingLadder_1"):
        editor_level_lib.destroy_actor(act)

# Trace pure terrain ground Z
non_terr = [a for a in editor_level_lib.get_all_level_actors() if a.get_actor_label() != "SouthIceland_Terrain_LandAndMountains"]
def trace_terr(x, y, fallback):
    res = unreal.SystemLibrary.line_trace_single(
        world, unreal.Vector(x, y, 42000.0), unreal.Vector(x, y, -5000.0),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, non_terr,
        unreal.DrawDebugTrace.NONE, True)
    if res and res.to_tuple()[0]:
        return float(res.to_tuple()[4].z)
    return fallback

# Place DREAM_House right beside the DeLorean clearing, doorway facing toward spawn & DeLorean!
hx, hy = sx - 680.0, sy - 1100.0
hz = trace_terr(hx, hy, sz + 200.0)
if sm_house:
    h_act = editor_level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(hx, hy, hz - 4.0))
    h_act.set_actor_label("DREAM_GlassHouse")
    h_act.static_mesh_component.set_static_mesh(sm_house)
    h_act.set_actor_scale3d(unreal.Vector(1.0, -1.0, 1.0))  # match OBJ Y-convention cleanly!
    h_act.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=18.0, roll=0.0), False)
    unreal.log(f"[DREAM] Placed DREAM_GlassHouse at ({hx:.1f},{hy:.1f},{hz:.1f})")

# Warm glowing hearth PointLight inside Dream House (MOVABLE, no lighting rebuild needed!)
fire_light = editor_level_lib.spawn_actor_from_class(unreal.PointLight, unreal.Vector(hx - 320.0, hy, hz + 95.0))
fire_light.set_actor_label("DREAM_HearthLight")
flc = fire_light.light_component
flc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
flc.set_editor_property("intensity", 18000.0)
flc.set_editor_property("attenuation_radius", 1100.0)
flc.set_editor_property("light_color", unreal.Color(255, 168, 78, 255))

# Ceiling warm pendant light inside Dream House so the interior looks stunning on camera!
ceil_light = editor_level_lib.spawn_actor_from_class(unreal.PointLight, unreal.Vector(hx, hy, hz + 315.0))
ceil_light.set_actor_label("DREAM_InteriorLight")
clc = ceil_light.light_component
clc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
clc.set_editor_property("intensity", 14000.0)
clc.set_editor_property("attenuation_radius", 1200.0)
clc.set_editor_property("light_color", unreal.Color(255, 224, 178, 255))

# Place scenic dark-asphalt highway right beneath DeLorean!
if sm_road:
    r_act = editor_level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0.0, 0.0, -8.0))
    r_act.set_actor_label("DREAM_ScenicRoad")
    r_act.static_mesh_component.set_static_mesh(sm_road)
    r_act.set_actor_scale3d(unreal.Vector(1.0, -1.0, 1.0))  # match Terrain Y-unflip!
    unreal.log("[DREAM] Placed DREAM_ScenicRoad")

saved = editor_level_lib.save_current_level()
unreal.log(f"[DREAM] Saved SouthIceland.umap -> {saved}")
