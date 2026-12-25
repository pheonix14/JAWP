"""Fix South Iceland visibility & lighting in UE 5.8:
1. Enable two_sided on ALL /Game/SouthIceland/Materials/* & /Game/JAWS/Materials/*
   (fixes backface-culled OBJ terrain, river, ocean, basalt pillars, houses, stairs, ladders).
2. Switch DirectionalLight & SkyLight to MOVABLE + force_no_precomputed_lighting=True
   (removes 'LIGHTING NEEDS TO BE REBUILT' red warning permanently).
3. Verify terrain & DeLorean material assignments + check DeLorean actor transforms.
4. Frame PlayerStart overlooking the clearing: Kara on left, DeLorean + glowing DoorRedDot center,
   houses/stairs/ladders around clearing, Aircraft on ridge.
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
mat_lib = unreal.MaterialEditingLibrary

# 1. Enable two_sided on ALL materials in SouthIceland, JAWS, and DeLorean/Kara/Plane
fixed_mats = 0
for folder in ["/Game/SouthIceland/Materials", "/Game/JAWS/Materials", "/Game/JAWS/DeLorean"]:
    if not editor_asset_lib.does_directory_exist(folder):
        continue
    for p in editor_asset_lib.list_assets(folder, recursive=True, include_folder=False):
        obj = unreal.load_asset(p)
        if isinstance(obj, unreal.Material):
            try:
                obj.set_editor_property("two_sided", True)
                mat_lib.recompile_material(obj)
                editor_asset_lib.save_asset(p)
                fixed_mats += 1
            except Exception as e:
                unreal.log_warning(f"[JAWS_POLISH] mat skip {p}: {e}")
unreal.log(f"[JAWS_POLISH] Set two_sided=True on {fixed_mats} materials")

# Also check if terrain mesh itself has material slots wired properly
tmesh = unreal.load_asset("/Game/SouthIceland/Meshes/SM_SouthIceland_Terrain")
if tmesh:
    mats = tmesh.get_editor_property("static_materials")
    slot_map = {
        "BlackSand": "/Game/SouthIceland/Materials/M_BlackSand",
        "MossLava": "/Game/SouthIceland/Materials/M_MossLava",
        "BasaltRock": "/Game/SouthIceland/Materials/M_BasaltRock",
        "GlacierIce": "/Game/SouthIceland/Materials/M_GlacierIce",
    }
    changed = False
    for sm in mats:
        sn = str(sm.material_slot_name)
        for k, mp in slot_map.items():
            if k.lower() in sn.lower():
                m = unreal.load_asset(mp)
                if m:
                    sm.material_interface = m
                    changed = True
    if changed:
        tmesh.set_editor_property("static_materials", mats)
        editor_asset_lib.save_asset("/Game/SouthIceland/Meshes/SM_SouthIceland_Terrain")
    unreal.log(f"[JAWS_POLISH] Terrain material slots={len(mats)} updated={changed}")

# 2. Load level, make lights MOVABLE, enable force_no_precomputed_lighting
editor_level_lib.load_level("/Game/Maps/SouthIceland")
ws = editor_level_lib.get_editor_world().get_world_settings()
try:
    ws.set_editor_property("force_no_precomputed_lighting", True)
except Exception as e:
    unreal.log_warning(f"[JAWS_POLISH] force_no_precomputed_lighting skip: {e}")

sx, sy, sz = META["spawn_xyz"]

def rot_xy(lx, ly, yaw_deg):
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    return lx * c - ly * s, lx * s + ly * c

delorean_loc = unreal.Vector(sx + 280.0, sy - 640.0, sz + 2.0)
delorean_yaw = -66.4
dot_dx, dot_dy = rot_xy(-126.0, 12.0, delorean_yaw)

# Check terrain material visibility + set mobility on all lights + inspect DeLorean visibility
delorean_count = 0
for act in editor_level_lib.get_all_level_actors():
    lbl = act.get_actor_label()
    cls = act.get_class().get_name()
    if cls in ("DirectionalLight", "SkyLight", "PointLight", "SpotLight", "RectLight"):
        comp = act.get_component_by_class(unreal.LightComponent)
        if comp:
            comp.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
            unreal.log(f"[JAWS_POLISH] Set MOVABLE on {lbl}")
    elif lbl == "SouthIceland_Terrain_LandAndMountains":
        # Make sure collision & visibility are enabled and cast shadow on
        smc = act.static_mesh_component
        smc.set_editor_property("visible", True)
        smc.set_editor_property("hidden_in_game", False)
        unreal.log(f"[JAWS_POLISH] Terrain visible={smc.get_editor_property('visible')} loc={act.get_actor_location()} scale={act.get_actor_scale3d()}")
    elif lbl.startswith("JAWS_DeLorean_") and lbl != "JAWS_DeLorean_DoorRedDot":
        delorean_count += 1
        smc = act.static_mesh_component
        smc.set_editor_property("visible", True)
        smc.set_editor_property("hidden_in_game", False)
    elif lbl == "JAWS_DeLorean_DoorRedDot":
        act.set_actor_location(unreal.Vector(delorean_loc.x + dot_dx, delorean_loc.y + dot_dy, delorean_loc.z + 96.0), False, False)
        act.set_actor_scale3d(unreal.Vector(0.24, 0.24, 0.24))
    elif lbl == "JAW_PlayerStart":
        # Pull PlayerStart slightly back & higher so you see BOTH the ground, DeLorean, red dot, Kara, houses & mountains!
        ps_x = sx - 120.0
        ps_y = sy + 320.0
        ps_z = sz + 185.0
        dx = delorean_loc.x - ps_x
        dy = delorean_loc.y - ps_y
        aim_yaw = math.degrees(math.atan2(dy, dx))
        act.set_actor_location(unreal.Vector(ps_x, ps_y, ps_z), False, False)
        act.set_actor_rotation(unreal.Rotator(pitch=-10.0, yaw=aim_yaw, roll=0.0), False)
        unreal.log(f"[JAWS_POLISH] PlayerStart moved to ({ps_x:.1f},{ps_y:.1f},{ps_z:.1f}) yaw={aim_yaw:.1f}")
    elif lbl.startswith("JAWS_Kara"):
        # Shift Kara slightly left-forward of PlayerStart so she doesn't block the DeLorean!
        act.set_actor_location(unreal.Vector(sx - 280.0, sy - 420.0, sz), False, False)

unreal.log(f"[JAWS_POLISH] DeLorean mesh parts checked={delorean_count}")
saved = editor_level_lib.save_current_level()
unreal.log(f"[JAWS_POLISH] Saved SouthIceland.umap -> {saved}")
