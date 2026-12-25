"""Fix terrain Y-flip from UE 5.8 OBJ import + fix SkyLight ambient lighting + warm sun angle +
verify exact terrain surface Z under DeLorean, Kara, Houses, Stairs, Ladders, and Aircraft!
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

editor_level_lib.load_level("/Game/Maps/SouthIceland")
world = editor_level_lib.get_editor_world()
sx, sy, sz = META["spawn_xyz"]

# 1. Inspect exact vertices / raycast on terrain BEFORE & AFTER fixing Y-flip
def trace_ground(x, y):
    start = unreal.Vector(x, y, 42000.0)
    end = unreal.Vector(x, y, -5000.0)
    res = unreal.SystemLibrary.line_trace_single(
        world, start, end,
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [],
        unreal.DrawDebugTrace.NONE, True)
    if res:
        hit = res.to_tuple()
        # hit[0] = blocking_hit, hit[4] = impact_point
        if hit[0]:
            return hit[4].z
    return None

z_before_pos = trace_ground(sx, sy)
z_before_neg = trace_ground(sx, -sy)
unreal.log(f"[JAWS_TERR] Meta spawn_z={sz:.1f} | trace(sx,+sy)={z_before_pos} | trace(sx,-sy)={z_before_neg}")

# Flip Y on Terrain and River if (sx, -sy) matches spawn_z while (sx, +sy) does not!
flip_y = False
if z_before_neg is not None and (z_before_pos is None or abs(z_before_neg - sz) < abs(z_before_pos - sz)):
    flip_y = True

# Also double check raw terrain bounds and make sure scale/normals/materials are clean
for act in editor_level_lib.get_all_level_actors():
    lbl = act.get_actor_label()
    if lbl in ("SouthIceland_Terrain_LandAndMountains", "SouthIceland_GlacialRiver"):
        if flip_y:
            act.set_actor_scale3d(unreal.Vector(1.0, -1.0, 1.0))
            unreal.log(f"[JAWS_TERR] Applied Y-unflip scale (1,-1,1) to {lbl}")
        else:
            act.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
    elif lbl == "SouthIceland_SkyLight":
        comp = act.light_component
        comp.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        comp.set_editor_property("real_time_capture", True)
        comp.set_editor_property("intensity", 2.2)
        try:
            comp.set_editor_property("lower_hemisphere_is_solid_color", False)
        except Exception:
            pass
        unreal.log("[JAWS_TERR] Set SouthIceland_SkyLight MOVABLE intensity=2.2 real_time_capture=True")
    elif lbl == "SouthIceland_Sun":
        comp = act.light_component
        comp.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        comp.set_editor_property("intensity", 8.5)
        # Warm front-3/4 sunlight illuminating DeLorean, Kara, houses, and mountains!
        act.set_actor_rotation(unreal.Rotator(pitch=-32.0, yaw=-45.0, roll=0.0), False)
        unreal.log("[JAWS_TERR] Re-aimed SouthIceland_Sun pitch=-32 yaw=-45 intensity=8.5")

# Also brighten Iceland materials slightly so basalt/moss/timber look crisp, not crushed black
bright_map = {
    "M_BlackSand": (0.09, 0.095, 0.11, 0.88),
    "M_MossLava": (0.20, 0.34, 0.12, 0.85),
    "M_BasaltRock": (0.19, 0.21, 0.25, 0.78),
    "M_GlacierIce": (0.85, 0.91, 0.98, 0.25),
    "M_NordicTimber": (0.28, 0.16, 0.09, 0.72),
    "M_NordicTimberDark": (0.18, 0.11, 0.07, 0.76),
    "M_TurfRoof": (0.16, 0.30, 0.11, 0.90),
    "M_NordicStone": (0.32, 0.33, 0.36, 0.82),
}
for mname, (r, g, b, rough) in bright_map.items():
    mp = f"/Game/SouthIceland/Materials/{mname}"
    mat = unreal.load_asset(mp)
    if isinstance(mat, unreal.Material):
        mat.set_editor_property("two_sided", True)
        # Update existing Constant3Vector base color if present
        for expr in mat_lib.get_material_expressions(mat):
            if isinstance(expr, unreal.MaterialExpressionConstant3Vector):
                expr.constant = unreal.LinearColor(r, g, b, 1.0)
        mat_lib.recompile_material(mat)
        editor_asset_lib.save_asset(mp)

# Re-trace spawn ground Z after unflip!
z_after = trace_ground(sx, sy)
unreal.log(f"[JAWS_TERR] trace(sx,+sy) AFTER={z_after} (flip_y={flip_y})")
if z_after is not None and abs(z_after - sz) > 5.0:
    dz = z_after - sz
    unreal.log(f"[JAWS_TERR] Ground delta dz={dz:.1f} -> grounding scene actors!")
else:
    dz = 0.0

# Also ensure every placed actor rests flush on real terrain beneath its own (x,y)!
# Check DeLorean, Kara, DoorRedDot, Houses, Stairs, Ladders, BasaltPillars, Aircraft, Apples
def rot_xy(lx, ly, yaw_deg):
    rad = math.radians(yaw_deg)
    return lx * math.cos(rad) - ly * math.sin(rad), lx * math.sin(rad) + ly * math.cos(rad)

delorean_base_z = trace_ground(sx + 280.0, sy - 640.0)
if delorean_base_z is None:
    delorean_base_z = z_after if z_after is not None else sz
delorean_yaw = -66.4
dot_dx, dot_dy = rot_xy(-126.0, 12.0, delorean_yaw)

# Compute Aircraft base offset separately if needed
for act in editor_level_lib.get_all_level_actors():
    lbl = act.get_actor_label()
    loc = act.get_actor_location()
    if lbl.startswith("JAWS_DeLorean_") and lbl != "JAWS_DeLorean_DoorRedDot":
        act.set_actor_location(unreal.Vector(sx + 280.0, sy - 640.0, delorean_base_z + 2.0), False, False)
    elif lbl == "JAWS_DeLorean_DoorRedDot":
        act.set_actor_location(unreal.Vector(sx + 280.0 + dot_dx, sy - 640.0 + dot_dy, delorean_base_z + 98.0), False, False)
    elif lbl.startswith("JAWS_Kara"):
        kz = trace_ground(sx - 280.0, sy - 420.0)
        act.set_actor_location(unreal.Vector(sx - 280.0, sy - 420.0, kz if kz is not None else delorean_base_z), False, False)
    elif lbl.startswith("JAW_IcelandHouse") or lbl.startswith("JAW_WoodenStairs") or lbl.startswith("JAW_ClimbingLadder"):
        gz = trace_ground(loc.x, loc.y)
        if gz is not None:
            off = -15.0 if lbl.startswith("JAW_IcelandHouse") else 0.0
            act.set_actor_location(unreal.Vector(loc.x, loc.y, gz + off), False, False)
    elif lbl.startswith("SouthIceland_BasaltPillar"):
        gz = trace_ground(loc.x, loc.y)
        if gz is not None:
            act.set_actor_location(unreal.Vector(loc.x, loc.y, gz - 120.0), False, False)
    elif lbl.startswith("JAW_Apple_"):
        gz = trace_ground(loc.x, loc.y)
        if gz is not None:
            act.set_actor_location(unreal.Vector(loc.x, loc.y, gz + 18.0), False, False)
    elif lbl == "JAW_PlayerStart":
        px, py = sx - 160.0, sy + 280.0
        pz = trace_ground(px, py)
        ps_z = (pz if pz is not None else delorean_base_z) + 175.0
        yaw = math.degrees(math.atan2((sy - 640.0) - py, (sx + 280.0) - px))
        act.set_actor_location(unreal.Vector(px, py, ps_z), False, False)
        act.set_actor_rotation(unreal.Rotator(pitch=-12.0, yaw=yaw, roll=0.0), False)
        unreal.log(f"[JAWS_TERR] PlayerStart grounded at ({px:.1f},{py:.1f},{ps_z:.1f}) yaw={yaw:.1f} delorean_z={delorean_base_z:.1f}")

# Ground Aircraft if flip_y or dz changed terrain under it
if flip_y or abs(dz) > 5.0:
    agz = trace_ground(sx + 3100.0, sy - 2600.0)
    if agz is not None:
        # shift all aircraft parts relative to current min_z
        ac_actors = [a for a in editor_level_lib.get_all_level_actors() if a.get_actor_label().startswith("JAWS_Aircraft_")]
        if ac_actors:
            min_z = min(a.get_actor_bounds(False)[0].z - a.get_actor_bounds(False)[1].z for a in ac_actors)
            shift = (agz + 5.0) - min_z
            for a in ac_actors:
                l = a.get_actor_location()
                a.set_actor_location(unreal.Vector(l.x, l.y, l.z + shift), False, False)
            unreal.log(f"[JAWS_TERR] Grounded {len(ac_actors)} Aircraft parts shift={shift:.1f} ground_z={agz:.1f}")

saved = editor_level_lib.save_current_level()
unreal.log(f"[JAWS_TERR] Saved SouthIceland.umap -> {saved}")
