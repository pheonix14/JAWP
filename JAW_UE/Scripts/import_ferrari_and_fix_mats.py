"""Fix missing M_BasaltRock / M_GlacialRiver material warnings from Map Check,
and import C:\\Users\\Roset\\Downloads\\ferrari_daytona_sp3__www.vecarz.com.glb
parked side-by-side beside the DeLorean on the South Iceland scenic road for racing!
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

def ensure_mat(name, r, g, b, rough=0.8, spec=0.4):
    path = f"/Game/SouthIceland/Materials/{name}"
    if editor_asset_lib.does_asset_exist(path):
        m = unreal.load_asset(path)
        if isinstance(m, unreal.Material):
            m.set_editor_property("two_sided", True)
            editor_asset_lib.save_asset(path)
            return m
    mat = asset_tools.create_asset(name, "/Game/SouthIceland/Materials", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("two_sided", True)
    c = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -280, -80)
    c.constant = unreal.LinearColor(r, g, b, 1.0)
    mat_lib.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rc = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -280, 80)
    rc.r = rough
    mat_lib.connect_material_property(rc, "", unreal.MaterialProperty.MP_ROUGHNESS)
    sc = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -280, 160)
    sc.r = spec
    mat_lib.connect_material_property(sc, "", unreal.MaterialProperty.MP_SPECULAR)
    mat_lib.recompile_material(mat)
    editor_asset_lib.save_asset(path)
    return mat

# 1. Guarantee M_BasaltRock & M_GlacialRiver exist and are cleanly saved!
m_basalt = ensure_mat("M_BasaltRock", 0.20, 0.22, 0.26, rough=0.78, spec=0.35)
m_river = ensure_mat("M_GlacialRiver", 0.12, 0.42, 0.54, rough=0.08, spec=0.85)
unreal.log("[FERRARI] Ensured M_BasaltRock and M_GlacialRiver exist & saved")

# 2. Import Ferrari Daytona SP3 GLB into /Game/JAWS/Ferrari
ferrari_glb = r"C:\Users\Roset\Downloads\ferrari_daytona_sp3__www.vecarz.com.glb"
dest_dir = "/Game/JAWS/Ferrari"
if not editor_asset_lib.does_directory_exist(dest_dir):
    editor_asset_lib.make_directory(dest_dir)

existing = [p for p in editor_asset_lib.list_assets(dest_dir, recursive=True, include_folder=False)
            if isinstance(unreal.load_asset(p), unreal.StaticMesh)]
if not existing and os.path.exists(ferrari_glb):
    task = unreal.AssetImportTask()
    task.filename = ferrari_glb
    task.destination_path = dest_dir
    task.destination_name = "FerrariDaytonaSP3"
    task.replace_existing = True
    task.automated = True
    task.save = True
    asset_tools.import_asset_tasks([task])
    existing = [p for p in editor_asset_lib.list_assets(dest_dir, recursive=True, include_folder=False)
                if isinstance(unreal.load_asset(p), unreal.StaticMesh)]
unreal.log(f"[FERRARI] StaticMeshes ready in {dest_dir}: {len(existing)}")

meshes = [unreal.load_asset(p) for p in existing]
meshes = [m for m in meshes if isinstance(m, unreal.StaticMesh)]

# 3. Load SouthIceland.umap, re-bind M_BasaltRock / M_GlacialRiver on terrain/river/pillars, and place Ferrari beside DeLorean!
editor_level_lib.load_level("/Game/Maps/SouthIceland")
world = editor_level_lib.get_editor_world()
sx, sy, sz = META["spawn_xyz"]

for act in list(editor_level_lib.get_all_level_actors()):
    lbl = act.get_actor_label()
    if lbl.startswith("JAWS_Ferrari_"):
        editor_level_lib.destroy_actor(act)
    elif lbl == "SouthIceland_GlacialRiver":
        act.static_mesh_component.set_material(0, m_river)
    elif lbl.startswith("SouthIceland_BasaltPillar"):
        act.static_mesh_component.set_material(0, m_basalt)

# Also re-bind BasaltRock slot on SM_SouthIceland_Terrain
tmesh = unreal.load_asset("/Game/SouthIceland/Meshes/SM_SouthIceland_Terrain")
if tmesh:
    mats = tmesh.get_editor_property("static_materials")
    for sm in mats:
        if "basalt" in str(sm.material_slot_name).lower():
            sm.material_interface = m_basalt
    tmesh.set_editor_property("static_materials", mats)
    editor_asset_lib.save_asset("/Game/SouthIceland/Meshes/SM_SouthIceland_Terrain")

# Normalize Ferrari Daytona SP3 to real ~468 cm length and park side-by-side in right lane next to DeLorean!
if meshes:
    mnx = min(m.get_bounds().origin.x - m.get_bounds().box_extent.x for m in meshes)
    mxx = max(m.get_bounds().origin.x + m.get_bounds().box_extent.x for m in meshes)
    mny = min(m.get_bounds().origin.y - m.get_bounds().box_extent.y for m in meshes)
    mxy = max(m.get_bounds().origin.y + m.get_bounds().box_extent.y for m in meshes)
    mnz = min(m.get_bounds().origin.z - m.get_bounds().box_extent.z for m in meshes)
    mxz = max(m.get_bounds().origin.z + m.get_bounds().box_extent.z for m in meshes)
    raw_len = max(1e-3, max(mxx - mnx, mxy - mny))
    f_scale = 468.0 / raw_len
    f_yaw = -66.4
    rad = math.radians(f_yaw)
    cx = 0.5 * (mnx + mxx) * f_scale
    cy = 0.5 * (mny + mxy) * f_scale
    cz = mnz * f_scale
    rcx = cx * math.cos(rad) - cy * math.sin(rad)
    rcy = cx * math.sin(rad) + cy * math.cos(rad)

    # Park Ferrari ~380 cm beside DeLorean (sx+280, sy-640) on the scenic road!
    ox = -380.0 * math.cos(rad)
    oy = -380.0 * math.sin(rad)
    tx, ty = sx + 280.0 + ox, sy - 640.0 + oy

    # Raycast pure terrain height beneath Ferrari
    non_terr = [a for a in editor_level_lib.get_all_level_actors() if a.get_actor_label() != "SouthIceland_Terrain_LandAndMountains"]
    res = unreal.SystemLibrary.line_trace_single(
        world, unreal.Vector(tx, ty, 42000.0), unreal.Vector(tx, ty, -5000.0),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, non_terr,
        unreal.DrawDebugTrace.NONE, True)
    gz = float(res.to_tuple()[4].z) if (res and res.to_tuple()[0]) else 8996.0

    anchor = unreal.Vector(tx - rcx, ty - rcy, gz - cz + 2.0)
    for idx, m in enumerate(meshes):
        a = editor_level_lib.spawn_actor_from_class(unreal.StaticMeshActor, anchor)
        a.set_actor_label(f"JAWS_Ferrari_{idx+1}")
        a.static_mesh_component.set_static_mesh(m)
        a.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=f_yaw, roll=0.0), False)
        a.set_actor_scale3d(unreal.Vector(f_scale, f_scale, f_scale))
    unreal.log(f"[FERRARI] Placed {len(meshes)} Ferrari Daytona SP3 parts scale={f_scale:.4f} raw_len={raw_len:.1f} ground_z={gz:.1f}")

saved = editor_level_lib.save_current_level()
unreal.log(f"[FERRARI] Saved SouthIceland.umap -> {saved}")
