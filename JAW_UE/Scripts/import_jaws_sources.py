"""Import real AAA GLB models from F:\JAWP\jawssources into UE 5.8 JAW (/Game/Maps/SouthIceland.umap):
- DeLorean DMC-12 Time Machine (with red door interaction target marker!)
- Kara (Detroit: Become Human) replacing placeholder hero preview
- Aircraft (green_energy_fuat_aydn__gani_baysal (1).glb) parked near South Iceland clearing
"""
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

for d in ["/Game/JAWS", "/Game/JAWS/DeLorean", "/Game/JAWS/Kara", "/Game/JAWS/Plane", "/Game/JAWS/Materials"]:
    if not editor_asset_lib.does_directory_exist(d):
        editor_asset_lib.make_directory(d)

def import_glb(glb_path, dest_dir, asset_name):
    if not os.path.exists(glb_path):
        unreal.log_warning(f"[JAWS] Missing GLB: {glb_path}")
        return []
    task = unreal.AssetImportTask()
    task.filename = glb_path
    task.destination_path = dest_dir
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = True
    asset_tools.import_asset_tasks([task])
    assets = editor_asset_lib.list_assets(dest_dir, recursive=True, include_folder=False)
    unreal.log(f"[JAWS] Imported {glb_path} -> {len(assets)} assets in {dest_dir}")
    return assets

def find_largest_static_mesh(asset_paths):
    best = None
    best_vol = -1.0
    meshes = []
    for p in asset_paths:
        obj = unreal.load_asset(p)
        if isinstance(obj, unreal.StaticMesh):
            meshes.append((p, obj))
            try:
                ext = obj.get_bounds().box_extent
                vol = float(ext.x * ext.y * ext.z)
                if vol > best_vol:
                    best_vol = vol
                    best = obj
            except Exception:
                if best is None:
                    best = obj
    return meshes, best

def find_skeletal_mesh(asset_paths):
    for p in asset_paths:
        obj = unreal.load_asset(p)
        if isinstance(obj, unreal.SkeletalMesh):
            return obj
    return None

def make_red_dot_mat():
    path = "/Game/JAWS/Materials/M_DoorRedDot"
    if editor_asset_lib.does_asset_exist(path):
        return unreal.load_asset(path)
    mat = asset_tools.create_asset("M_DoorRedDot", "/Game/JAWS/Materials", unreal.Material, unreal.MaterialFactoryNew())
    c = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, -80)
    c.constant = unreal.LinearColor(1.0, 0.06, 0.06, 1.0)
    mat_lib.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    em = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, 80)
    em.constant = unreal.LinearColor(6.0, 0.25, 0.20, 1.0)
    mat_lib.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mat_lib.recompile_material(mat)
    editor_asset_lib.save_asset(path)
    return mat

def place_mesh_group(assets, label_prefix, base_loc, scale_val, yaw_deg):
    # Handle glTF imports that produce either a single SkeletalMesh, a Blueprint, or multiple StaticMeshes
    skel = find_skeletal_mesh(assets)
    if skel:
        a = editor_level_lib.spawn_actor_from_class(unreal.SkeletalMeshActor, base_loc)
        a.set_actor_label(label_prefix)
        a.skeletal_mesh_component.set_skeletal_mesh_asset(skel)
        a.set_actor_scale3d(unreal.Vector(scale_val, scale_val, scale_val))
        a.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=yaw_deg, roll=0.0), False)
        unreal.log(f"[JAWS] Placed SkeletalMesh {label_prefix}: {skel.get_name()}")
        return a

    meshes, largest = find_largest_static_mesh(assets)
    if not meshes:
        unreal.log_warning(f"[JAWS] No meshes found for {label_prefix}")
        return None
    # If many sub-meshes (typical GLB scene import), place all anchored at same origin
    root_actor = None
    for idx, (p, m) in enumerate(meshes):
        a = editor_level_lib.spawn_actor_from_class(unreal.StaticMeshActor, base_loc)
        a.set_actor_label(f"{label_prefix}_{idx+1}" if len(meshes) > 1 else label_prefix)
        a.static_mesh_component.set_static_mesh(m)
        a.set_actor_scale3d(unreal.Vector(scale_val, scale_val, scale_val))
        a.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=yaw_deg, roll=0.0), False)
        if m == largest:
            root_actor = a
    unreal.log(f"[JAWS] Placed {len(meshes)} StaticMesh parts for {label_prefix}")
    return root_actor

# 1. Import all 3 real GLB models from F:\JAWP\jawssources
delorean_assets = import_glb(
    r"F:\JAWP\jawssources\delorean\1985_delorean_dmc-12_time_machine_bttf.glb",
    "/Game/JAWS/DeLorean", "DeLorean")
kara_assets = import_glb(
    r"F:\JAWP\jawssources\human kara\kara_-_detroit_become_human.glb",
    "/Game/JAWS/Kara", "Kara")
plane_assets = import_glb(
    r"F:\JAWP\jawssources\plain\green_energy_fuat_aydn__gani_baysal (1).glb",
    "/Game/JAWS/Plane", "Plane")

# 2. Open SouthIceland.umap and place the real models + red door interaction dot
editor_level_lib.load_level("/Game/Maps/SouthIceland")
sx, sy, sz = META["spawn_xyz"]

# Remove old blocky hero preview if present
for act in editor_level_lib.get_all_level_actors():
    if act.get_actor_label() == "JAW_Hero_Preview":
        editor_level_lib.destroy_actor(act)

# Place DeLorean in front of PlayerStart on the flat overlook clearing
delorean_loc = unreal.Vector(sx + 280.0, sy - 640.0, sz + 2.0)
place_mesh_group(delorean_assets, "JAWS_DeLorean", delorean_loc, 1.0, 25.0)

# Place glowing RED DOT door interaction trigger on the DeLorean driver door
m_red = make_red_dot_mat()
sphere_mesh = unreal.load_asset("/Engine/BasicShapes/Sphere")
door_dot = editor_level_lib.spawn_actor_from_class(
    unreal.StaticMeshActor,
    unreal.Vector(delorean_loc.x - 105.0, delorean_loc.y - 10.0, delorean_loc.z + 92.0))
door_dot.set_actor_label("JAWS_DeLorean_DoorRedDot")
if sphere_mesh:
    door_dot.static_mesh_component.set_static_mesh(sphere_mesh)
    door_dot.static_mesh_component.set_material(0, m_red)
door_dot.set_actor_scale3d(unreal.Vector(0.18, 0.18, 0.18))
door_dot.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)

# Place Kara (Detroit: Become Human) right in front of spawn
kara_loc = unreal.Vector(sx - 180.0, sy - 460.0, sz)
place_mesh_group(kara_assets, "JAWS_Kara_Player", kara_loc, 1.0, 90.0)

# Place Plane parked on the broad mossy ridge nearby
plane_loc = unreal.Vector(sx + 1350.0, sy - 1150.0, sz + 25.0)
place_mesh_group(plane_assets, "JAWS_Aircraft", plane_loc, 1.0, -35.0)

saved = editor_level_lib.save_current_level()
unreal.log(f"[JAWS] Imported DeLorean + Kara + Plane + DoorRedDot -> saved={saved}")
