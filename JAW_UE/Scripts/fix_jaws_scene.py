"""Fix JAWS scene actor scales, multi-part Kara SkeletalMesh assembly,
Aircraft centering/scale, DeLorean driver-door Red Dot alignment,
and remove ClimbingLadder_3 overlap with DeLorean.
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

editor_level_lib.load_level("/Game/Maps/SouthIceland")
sx, sy, sz = META["spawn_xyz"]

# 1. Remove old placed JAWS actors so we rebuild cleanly without duplicates
removed = 0
for act in list(editor_level_lib.get_all_level_actors()):
    lbl = act.get_actor_label()
    if lbl.startswith("JAWS_") or lbl == "JAW_Hero_Preview":
        editor_level_lib.destroy_actor(act)
        removed += 1
unreal.log(f"[JAWS_FIX] Removed {removed} old JAWS actors")

# 2. Helper to list typed meshes in a content folder
def list_static(d):
    out = []
    for p in editor_asset_lib.list_assets(d, recursive=True, include_folder=False):
        obj = unreal.load_asset(p)
        if isinstance(obj, unreal.StaticMesh):
            out.append(obj)
    return out

def list_skeletal(d):
    out = []
    for p in editor_asset_lib.list_assets(d, recursive=True, include_folder=False):
        obj = unreal.load_asset(p)
        if isinstance(obj, unreal.SkeletalMesh):
            out.append(obj)
    return out

def rot_xy(lx, ly, yaw_deg):
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    return lx * c - ly * s, lx * s + ly * c

# 3. DeLorean DMC-12 Time Machine (1:1 UE cm, driver side -X faces PlayerStart)
delorean_loc = unreal.Vector(sx + 280.0, sy - 640.0, sz + 2.0)
delorean_yaw = -66.4
delorean_meshes = list_static("/Game/JAWS/DeLorean")
for idx, m in enumerate(delorean_meshes):
    a = editor_level_lib.spawn_actor_from_class(unreal.StaticMeshActor, delorean_loc)
    a.set_actor_label(f"JAWS_DeLorean_{idx+1}")
    a.static_mesh_component.set_static_mesh(m)
    a.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=delorean_yaw, roll=0.0), False)
    a.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))

# Glowing RED DOT precisely on the outer surface of the driver door (-X = -126, y = +12, z = +96)
dot_dx, dot_dy = rot_xy(-126.0, 12.0, delorean_yaw)
m_red = unreal.load_asset("/Game/JAWS/Materials/M_DoorRedDot")
sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")
dot = editor_level_lib.spawn_actor_from_class(
    unreal.StaticMeshActor,
    unreal.Vector(delorean_loc.x + dot_dx, delorean_loc.y + dot_dy, delorean_loc.z + 96.0))
dot.set_actor_label("JAWS_DeLorean_DoorRedDot")
if sphere:
    dot.static_mesh_component.set_static_mesh(sphere)
if m_red:
    dot.static_mesh_component.set_material(0, m_red)
dot.set_actor_scale3d(unreal.Vector(0.20, 0.20, 0.20))
dot.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)

# 4. Kara (Detroit: Become Human) - assemble ALL 14 SkeletalMesh parts at 100x scale (meters -> UE cm, ~170 cm tall!)
kara_loc = unreal.Vector(sx - 230.0, sy - 460.0, sz)
kara_yaw = 115.0
kara_meshes = list_skeletal("/Game/JAWS/Kara")
for idx, sk in enumerate(kara_meshes):
    a = editor_level_lib.spawn_actor_from_class(unreal.SkeletalMeshActor, kara_loc)
    a.set_actor_label(f"JAWS_Kara_Part_{idx+1}" if idx > 0 else "JAWS_Kara_Player")
    a.skeletal_mesh_component.set_skeletal_mesh_asset(sk)
    a.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=kara_yaw, roll=0.0), False)
    a.set_actor_scale3d(unreal.Vector(100.0, 100.0, 100.0))

# 5. Aircraft - normalize giant CAD pivot & scale to ~20m wingspan parked clear of houses/DeLorean/spawn
plane_meshes = list_static("/Game/JAWS/Plane")
plane_scale = 0.05
plane_yaw = -35.0
if plane_meshes:
    mnx = min(m.get_bounds().origin.x - m.get_bounds().box_extent.x for m in plane_meshes)
    mxx = max(m.get_bounds().origin.x + m.get_bounds().box_extent.x for m in plane_meshes)
    mny = min(m.get_bounds().origin.y - m.get_bounds().box_extent.y for m in plane_meshes)
    mxy = max(m.get_bounds().origin.y + m.get_bounds().box_extent.y for m in plane_meshes)
    mnz = min(m.get_bounds().origin.z - m.get_bounds().box_extent.z for m in plane_meshes)
    cx = 0.5 * (mnx + mxx) * plane_scale
    cy = 0.5 * (mny + mxy) * plane_scale
    cz = mnz * plane_scale
    rcx, rcy = rot_xy(cx, cy, plane_yaw)
    target_px, target_py, target_pz = sx + 3100.0, sy - 2600.0, sz + 5.0
    plane_anchor = unreal.Vector(target_px - rcx, target_py - rcy, target_pz - cz)
    for idx, m in enumerate(plane_meshes):
        a = editor_level_lib.spawn_actor_from_class(unreal.StaticMeshActor, plane_anchor)
        a.set_actor_label(f"JAWS_Aircraft_{idx+1}")
        a.static_mesh_component.set_static_mesh(m)
        a.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=plane_yaw, roll=0.0), False)
        a.set_actor_scale3d(unreal.Vector(plane_scale, plane_scale, plane_scale))
    unreal.log(f"[JAWS_FIX] Plane normalized: anchor=({plane_anchor.x:.1f},{plane_anchor.y:.1f},{plane_anchor.z:.1f}) parts={len(plane_meshes)}")

# 6. Move JAW_ClimbingLadder_3 clear of the DeLorean + aim PlayerStart at DeLorean
for act in editor_level_lib.get_all_level_actors():
    lbl = act.get_actor_label()
    if lbl == "JAW_ClimbingLadder_3":
        act.set_actor_location(unreal.Vector(sx - 440.0, sy - 860.0, sz), False, False)
        unreal.log("[JAWS_FIX] Moved JAW_ClimbingLadder_3 clear of DeLorean")
    elif lbl == "JAW_PlayerStart":
        act.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=delorean_yaw, roll=0.0), False)
        unreal.log(f"[JAWS_FIX] Aimed JAW_PlayerStart yaw={delorean_yaw}")

saved = editor_level_lib.save_current_level()
unreal.log(f"[JAWS_FIX] Done! DeLorean={len(delorean_meshes)} Kara={len(kara_meshes)} Plane={len(plane_meshes)} saved={saved}")
