"""Headless UE 5.8 builder: creates /Game/Maps/SouthIceland.umap with real 3D land,
mountains, winding glacial river, black-sand coast, basalt pillars, hero mesh,
Arctic atmosphere, PlayerStart, and 5 lying physics apples (NO waterfalls).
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

for d in ["/Game/Maps", "/Game/SouthIceland", "/Game/SouthIceland/Meshes", "/Game/SouthIceland/Materials"]:
    if not editor_asset_lib.does_directory_exist(d):
        editor_asset_lib.make_directory(d)

def import_obj(filename, dest_path, asset_name):
    full = os.path.join(RAW_DIR, filename)
    task = unreal.AssetImportTask()
    task.filename = full
    task.destination_path = dest_path
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = True
    asset_tools.import_asset_tasks([task])
    obj_path = f"{dest_path}/{asset_name}"
    mesh = unreal.load_asset(obj_path)
    if mesh:
        unreal.log(f"[JAW] Imported mesh: {obj_path}")
    else:
        unreal.log_warning(f"[JAW] Could not load imported mesh: {obj_path}")
    return mesh

def make_pbr_mat(name, r, g, b, roughness=0.8, metallic=0.0, specular=0.4):
    path = f"/Game/SouthIceland/Materials/{name}"
    if editor_asset_lib.does_asset_exist(path):
        return unreal.load_asset(path)
    factory = unreal.MaterialFactoryNew()
    mat = asset_tools.create_asset(name, "/Game/SouthIceland/Materials", unreal.Material, factory)
    c = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, -100)
    c.constant = unreal.LinearColor(r, g, b, 1.0)
    mat_lib.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rc = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 100)
    rc.r = roughness
    mat_lib.connect_material_property(rc, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mc = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 200)
    mc.r = metallic
    mat_lib.connect_material_property(mc, "", unreal.MaterialProperty.MP_METALLIC)
    sc = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 300)
    sc.r = specular
    mat_lib.connect_material_property(sc, "", unreal.MaterialProperty.MP_SPECULAR)
    mat_lib.recompile_material(mat)
    editor_asset_lib.save_asset(path)
    return mat

# 1. Create materials (authentic South Iceland palette)
m_sand = make_pbr_mat("M_BlackSand", 0.045, 0.048, 0.056, roughness=0.92, specular=0.25)
m_moss = make_pbr_mat("M_MossLava", 0.16, 0.24, 0.09, roughness=0.88, specular=0.20)
m_rock = make_pbr_mat("M_BasaltRock", 0.09, 0.10, 0.13, roughness=0.82, specular=0.35)
m_ice = make_pbr_mat("M_GlacierIce", 0.78, 0.86, 0.96, roughness=0.28, specular=0.65)
m_river = make_pbr_mat("M_GlacialRiver", 0.12, 0.38, 0.48, roughness=0.08, specular=0.85)
m_ocean = make_pbr_mat("M_OceanAtlantic", 0.03, 0.10, 0.18, roughness=0.06, specular=0.90)
m_apple = make_pbr_mat("M_AppleRed", 0.68, 0.06, 0.06, roughness=0.22, specular=0.65)
m_skin = make_pbr_mat("M_HeroSkin", 0.86, 0.62, 0.50, roughness=0.55, specular=0.30)
m_hair = make_pbr_mat("M_HeroHair", 0.02, 0.02, 0.03, roughness=0.45, specular=0.50)
m_jeans = make_pbr_mat("M_HeroJeans", 0.09, 0.11, 0.14, roughness=0.86, specular=0.18)

# 2. Import 3D meshes (skip if already imported)
def load_or_import(asset_name, filename, dest_path):
    p = f"{dest_path}/{asset_name}"
    if editor_asset_lib.does_asset_exist(p):
        m = unreal.load_asset(p)
        if m:
            return m
    return import_obj(filename, dest_path, asset_name)

terrain_mesh = load_or_import("SM_SouthIceland_Terrain", "SouthIceland_Terrain.obj", "/Game/SouthIceland/Meshes")
river_mesh = load_or_import("SM_SouthIceland_River", "SouthIceland_RiverWater.obj", "/Game/SouthIceland/Meshes")
basalt_mesh = load_or_import("SM_BasaltPillar", "BasaltPillar.obj", "/Game/SouthIceland/Meshes")
hero_mesh = load_or_import("SM_JAW_Hero", "JAW_Hero.obj", "/Game/SouthIceland/Meshes")

# Apply complex-as-simple collision on terrain so player/apples rest on exact mountain & valley surface
if terrain_mesh:
    bs = terrain_mesh.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    # Assign imported material slots
    mats = terrain_mesh.get_editor_property("static_materials")
    slot_map = {"BlackSand": m_sand, "MossLava": m_moss, "BasaltRock": m_rock, "GlacierIce": m_ice}
    for sm in mats:
        sn = str(sm.material_slot_name)
        for k, mat in slot_map.items():
            if k.lower() in sn.lower():
                sm.material_interface = mat
    terrain_mesh.set_editor_property("static_materials", mats)
    editor_asset_lib.save_asset("/Game/SouthIceland/Meshes/SM_SouthIceland_Terrain")

if hero_mesh:
    hmats = hero_mesh.get_editor_property("static_materials")
    hmap = {"Skin": m_skin, "Hair": m_hair, "Jeans": m_jeans}
    for sm in hmats:
        sn = str(sm.material_slot_name)
        for k, mat in hmap.items():
            if k.lower() in sn.lower():
                sm.material_interface = mat
    hero_mesh.set_editor_property("static_materials", hmats)
    editor_asset_lib.save_asset("/Game/SouthIceland/Meshes/SM_JAW_Hero")

# 3. Create /Game/Maps/SouthIceland.umap
map_path = "/Game/Maps/SouthIceland"
editor_level_lib.new_level(map_path)

# Lighting & Arctic South Iceland atmosphere
sun = editor_level_lib.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 20000))
sun.set_actor_label("SouthIceland_Sun")
sun.set_actor_rotation(unreal.Rotator(pitch=-19.0, yaw=132.0, roll=0.0), False)
sun.light_component.set_editor_property("intensity", 7.0)
sun.light_component.set_editor_property("atmosphere_sun_light", True)
sun.light_component.set_editor_property("light_color", unreal.Color(255, 232, 206, 255))

editor_level_lib.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0)).set_actor_label("SouthIceland_SkyAtmosphere")
skylight = editor_level_lib.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 10000))
skylight.set_actor_label("SouthIceland_SkyLight")
skylight.light_component.set_editor_property("real_time_capture", True)
skylight.light_component.set_editor_property("intensity", 1.25)

editor_level_lib.spawn_actor_from_class(unreal.VolumetricCloud, unreal.Vector(0, 0, 0)).set_actor_label("SouthIceland_Clouds")

fog = editor_level_lib.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 6000))
fog.set_actor_label("SouthIceland_Fog")
fog.component.set_editor_property("fog_density", 0.0045)
try:
    fog.component.set_editor_property("enable_volumetric_fog", True)
except Exception as e:
    unreal.log_warning(f"[JAW] Volumetric fog skipped: {e}")
fog.component.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.36, 0.46, 0.62, 1.0))

# Terrain actor (land + mountains + coast)
if terrain_mesh:
    t_actor = editor_level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
    t_actor.set_actor_label("SouthIceland_Terrain_LandAndMountains")
    t_actor.static_mesh_component.set_static_mesh(terrain_mesh)

# Winding glacial river water actor (NO waterfalls)
if river_mesh:
    r_actor = editor_level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
    r_actor.set_actor_label("SouthIceland_GlacialRiver")
    r_actor.static_mesh_component.set_static_mesh(river_mesh)
    r_actor.static_mesh_component.set_material(0, m_river)
    r_actor.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)

# North Atlantic ocean plane
sea_z = float(META["sea_level_cm"])
ocean = editor_level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 35000, sea_z))
ocean.set_actor_label("SouthIceland_Ocean")
plane_mesh = unreal.load_asset("/Engine/BasicShapes/Plane")
if plane_mesh:
    ocean.static_mesh_component.set_static_mesh(plane_mesh)
    ocean.static_mesh_component.set_material(0, m_ocean)
ocean.set_actor_scale3d(unreal.Vector(3200.0, 2600.0, 1.0))
ocean.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)

# Scatter basalt rock formations around the scenic overlook & riverbanks
sx, sy, sz = META["spawn_xyz"]
if basalt_mesh:
    offsets = [
        (-2800, -1400, 1.8, 25),
        (-3600, 900, 2.3, 110),
        (2400, -2100, 1.6, -40),
        (3200, 1600, 2.1, 75),
        (-1600, -4800, 3.0, 145),
        (1900, -5600, 2.6, 15),
        (-12000, 16000, 6.5, 42),
        (14000, 18000, 7.0, 128),
    ]
    for i, (ox, oy, sc, yaw) in enumerate(offsets):
        p = editor_level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(sx + ox, sy + oy, sz - 120))
        p.set_actor_label(f"SouthIceland_BasaltPillar_{i+1}")
        p.static_mesh_component.set_static_mesh(basalt_mesh)
        p.static_mesh_component.set_material(0, m_rock)
        p.set_actor_scale3d(unreal.Vector(sc, sc, sc))
        p.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=float(yaw), roll=0.0), False)

# PlayerStart facing north toward the river valley & glacier mountains
ps = editor_level_lib.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(sx, sy, sz + 110))
ps.set_actor_label("JAW_PlayerStart")
ps.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=-90.0, roll=0.0), False)

# Place custom Hero character preview right in front of spawn clearing
if hero_mesh:
    hero = editor_level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(sx - 260, sy - 420, sz))
    hero.set_actor_label("JAW_Hero_Preview")
    hero.static_mesh_component.set_static_mesh(hero_mesh)
    hero.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=90.0, roll=0.0), False)

# Place 5 lying physics-simulated red apples in the clearing ready to grab
sphere_mesh = unreal.load_asset("/Engine/BasicShapes/Sphere")
for i in range(5):
    loc = unreal.Vector(sx - 120 + i * 65, sy - 220 + (i % 2) * 45, sz + 18)
    apple = editor_level_lib.spawn_actor_from_class(unreal.StaticMeshActor, loc)
    apple.set_actor_label(f"JAW_Apple_{i+1}")
    if sphere_mesh:
        apple.static_mesh_component.set_static_mesh(sphere_mesh)
        apple.static_mesh_component.set_material(0, m_apple)
    apple.set_actor_scale3d(unreal.Vector(0.11, 0.11, 0.11))
    apple.static_mesh_component.set_simulate_physics(True)

saved = editor_level_lib.save_current_level()
unreal.log(f"[JAW] Saved /Game/Maps/SouthIceland.umap -> {saved}")
