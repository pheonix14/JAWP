"""Enrich SouthIceland.umap with grounded exploration landmarks, Nordic village,
Stone Bridge, Basalt Watchtower, Pine/Spruce Grove, Golden Apple Orchard,
Trail Lanterns, Stone Waypoint Arches, and Collectible Sector Relics.
All actors are placed using line_trace_single onto SouthIceland terrain (zero floating!).
"""
import math
import unreal

level_lib = unreal.EditorLevelLibrary
asset_lib = unreal.EditorAssetLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
mat_lib = unreal.MaterialEditingLibrary

def _ensure_mat(name, rgb, rough=0.72, metal=0.0, emissive_rgb=None):
    pkg = "/Game/Explore/Materials"
    if not asset_lib.does_directory_exist(pkg):
        asset_lib.make_directory(pkg)
    full = f"{pkg}/{name}"
    if asset_lib.does_asset_exist(full):
        return unreal.load_asset(full)
    m = asset_tools.create_asset(name, pkg, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("two_sided", True)
    c = mat_lib.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -360, -80)
    c.constant = unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0)
    mat_lib.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    r = mat_lib.create_material_expression(m, unreal.MaterialExpressionConstant, -360, 80)
    r.set_editor_property("r", rough)
    mat_lib.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mt = mat_lib.create_material_expression(m, unreal.MaterialExpressionConstant, -360, 160)
    mt.set_editor_property("r", metal)
    mat_lib.connect_material_property(mt, "", unreal.MaterialProperty.MP_METALLIC)
    if emissive_rgb:
        em = mat_lib.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -360, 240)
        em.constant = unreal.LinearColor(emissive_rgb[0], emissive_rgb[1], emissive_rgb[2], 1.0)
        mat_lib.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mat_lib.recompile_material(m)
    asset_lib.save_asset(full)
    return m

# Clean previous EXPLORE_* actors so script is cleanly re-runnable
for a in list(level_lib.get_all_level_actors()):
    if a.get_actor_label().startswith("EXPLORE_"):
        level_lib.destroy_actor(a)

world = level_lib.get_editor_world()
non_terr = [a for a in level_lib.get_all_level_actors() if a.get_actor_label() != "SouthIceland_Terrain_LandAndMountains"]

def ground_z(x, y, fallback=9000.0):
    res = unreal.SystemLibrary.line_trace_single(
        world, unreal.Vector(x, y, 42000.0), unreal.Vector(x, y, -5000.0),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, non_terr,
        unreal.DrawDebugTrace.NONE, True)
    if res and res.to_tuple()[0]:
        return float(res.to_tuple()[4].z)
    return fallback

cube = unreal.load_asset("/Engine/BasicShapes/Cube")
cyl = unreal.load_asset("/Engine/BasicShapes/Cylinder")
cone = unreal.load_asset("/Engine/BasicShapes/Cone")
sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")

m_wood   = _ensure_mat("M_ExpWood",   (0.24, 0.14, 0.08), rough=0.82)
m_slate  = _ensure_mat("M_ExpSlate",  (0.16, 0.18, 0.22), rough=0.72)
m_stone  = _ensure_mat("M_ExpStone",  (0.32, 0.34, 0.36), rough=0.88)
m_pine   = _ensure_mat("M_ExpPine",   (0.08, 0.22, 0.12), rough=0.86)
m_moss   = _ensure_mat("M_ExpMoss",   (0.16, 0.26, 0.14), rough=0.92)
m_gold   = _ensure_mat("M_ExpGold",   (1.00, 0.78, 0.18), rough=0.20, metal=0.92, emissive_rgb=(1.35, 0.88, 0.15))
m_lanter = _ensure_mat("M_ExpLantern",(1.00, 0.78, 0.38), rough=0.35, emissive_rgb=(1.65, 0.92, 0.28))
m_ember  = _ensure_mat("M_ExpFire",   (1.00, 0.42, 0.08), rough=0.40, emissive_rgb=(2.10, 0.65, 0.10))
m_banner = _ensure_mat("M_ExpCyan",   (0.22, 0.76, 0.96), rough=0.30, emissive_rgb=(0.35, 1.05, 1.35))

count = 0
def spawn_part(lbl, mesh, mat, x, y, z, sx, sy, sz, yaw=0.0, pitch=0.0, roll=0.0, collide=True):
    global count
    a = level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, z))
    a.set_actor_label(lbl)
    a.static_mesh_component.set_static_mesh(mesh)
    a.static_mesh_component.set_material(0, mat)
    a.set_actor_rotation(unreal.Rotator(pitch=pitch, yaw=yaw, roll=roll), False)
    a.set_actor_scale3d(unreal.Vector(sx, sy, sz))
    a.static_mesh_component.set_collision_enabled(
        unreal.CollisionEnabled.QUERY_AND_PHYSICS if collide else unreal.CollisionEnabled.NO_COLLISION)
    non_terr.append(a)
    count += 1
    return a

def spawn_pine(tag, x, y, h_scale=1.0):
    gz = ground_z(x, y)
    spawn_part(f"EXPLORE_TreeTrunk_{tag}", cyl, m_wood, x, y, gz + 90.0 * h_scale, 0.34 * h_scale, 0.34 * h_scale, 2.2 * h_scale)
    spawn_part(f"EXPLORE_TreeCrownA_{tag}", cone, m_pine, x, y, gz + 250.0 * h_scale, 2.3 * h_scale, 2.3 * h_scale, 2.8 * h_scale, collide=False)
    spawn_part(f"EXPLORE_TreeCrownB_{tag}", cone, m_pine, x, y, gz + 410.0 * h_scale, 1.7 * h_scale, 1.7 * h_scale, 2.4 * h_scale, collide=False)
    spawn_part(f"EXPLORE_TreeCrownC_{tag}", cone, m_pine, x, y, gz + 540.0 * h_scale, 1.1 * h_scale, 1.1 * h_scale, 1.9 * h_scale, collide=False)

def spawn_lantern(tag, x, y):
    gz = ground_z(x, y)
    spawn_part(f"EXPLORE_Post_{tag}", cyl, m_wood, x, y, gz + 120.0, 0.14, 0.14, 2.6, collide=False)
    spawn_part(f"EXPLORE_Arm_{tag}", cube, m_wood, x + 22.0, y, gz + 245.0, 0.55, 0.10, 0.10, collide=False)
    spawn_part(f"EXPLORE_Lamp_{tag}", sphere, m_lanter, x + 42.0, y, gz + 222.0, 0.28, 0.28, 0.34, collide=False)

def spawn_archway(tag, x, y, yaw=0.0):
    gz = ground_z(x, y)
    rad = math.radians(yaw)
    rx, ry = -math.sin(rad), math.cos(rad)
    spawn_part(f"EXPLORE_ArchL_{tag}", cube, m_stone, x - rx * 230.0, y - ry * 230.0, gz + 190.0, 0.75, 0.75, 4.2, yaw=yaw)
    spawn_part(f"EXPLORE_ArchR_{tag}", cube, m_stone, x + rx * 230.0, y + ry * 230.0, gz + 190.0, 0.75, 0.75, 4.2, yaw=yaw)
    spawn_part(f"EXPLORE_ArchTop_{tag}", cube, m_slate, x, y, gz + 410.0, 0.95, 5.8, 0.65, yaw=yaw)
    spawn_part(f"EXPLORE_ArchRune_{tag}", cube, m_banner, x, y, gz + 388.0, 0.18, 2.6, 0.14, yaw=yaw, collide=False)

def spawn_cabin(tag, x, y, yaw=0.0):
    gz = ground_z(x, y)
    rad = math.radians(yaw)
    def loc(lx, ly, lz):
        return (x + lx * math.cos(rad) - ly * math.sin(rad),
                y + lx * math.sin(rad) + ly * math.cos(rad), gz + lz)
    spawn_part(f"EXPLORE_CabinFloor_{tag}", cube, m_stone, *loc(0, 0, -10), 5.6, 4.4, 0.6, yaw=yaw)
    spawn_part(f"EXPLORE_CabinBody_{tag}", cube, m_wood, *loc(0, 0, 145), 5.0, 3.8, 2.8, yaw=yaw)
    spawn_part(f"EXPLORE_CabinRoofL_{tag}", cube, m_slate, *loc(0, -110, 325), 5.5, 2.9, 0.28, yaw=yaw, roll=-32.0)
    spawn_part(f"EXPLORE_CabinRoofR_{tag}", cube, m_slate, *loc(0,  110, 325), 5.5, 2.9, 0.28, yaw=yaw, roll= 32.0)
    spawn_part(f"EXPLORE_CabinWin_{tag}", cube, m_lanter, *loc(252, -75, 140), 0.12, 0.95, 0.95, yaw=yaw, collide=False)
    spawn_part(f"EXPLORE_CabinWin2_{tag}", cube, m_lanter, *loc(252,  75, 140), 0.12, 0.95, 0.95, yaw=yaw, collide=False)
    spawn_part(f"EXPLORE_CabinDoor_{tag}", cube, m_slate, *loc(251, 0, 95), 0.14, 0.95, 1.9, yaw=yaw)
    spawn_part(f"EXPLORE_CabinChim_{tag}", cube, m_stone, *loc(-140, 100, 340), 0.85, 0.85, 2.4, yaw=yaw)

def spawn_relic(tag, x, y, lift=115.0):
    gz = ground_z(x, y)
    spawn_part(f"EXPLORE_RelicPed_{tag}", cyl, m_stone, x, y, gz + 38.0, 0.75, 0.75, 0.8, collide=False)
    spawn_part(f"EXPLORE_AppleRelic_{tag}", sphere, m_gold, x, y, gz + lift, 0.42, 0.42, 0.42, collide=False)
    spawn_part(f"EXPLORE_Sector_{tag}", cyl, m_banner, x, y, gz + 4.0, 2.2, 2.2, 0.03, collide=False)

# Base anchor near DeLorean (9434, 24435)
bx, by = 9434.0, 24435.0

# 1. Waypoint Archways forming a clear visual trail across the valley
spawn_archway("TrailStart", bx + 950.0, by - 450.0, yaw=22.0)
spawn_archway("VillageGate", bx + 2600.0, by - 1150.0, yaw=18.0)
spawn_archway("OrchardGate", bx + 1200.0, by + 1600.0, yaw=82.0)
spawn_archway("WatchtowerGate", bx - 1650.0, by - 1350.0, yaw=-35.0)

# 2. Nordic Village Cluster (4 cozy slate/cedar cabins + central campfire + benches!)
vx, vy = bx + 3350.0, by - 1450.0
spawn_cabin("V1", vx - 550.0, vy + 450.0, yaw=-25.0)
spawn_cabin("V2", vx + 520.0, vy + 520.0, yaw=-145.0)
spawn_cabin("V3", vx - 420.0, vy - 560.0, yaw=30.0)
spawn_cabin("V4", vx + 620.0, vy - 420.0, yaw=150.0)
vgz = ground_z(vx, vy)
spawn_part("EXPLORE_CampRing", cyl, m_stone, vx, vy, vgz + 14.0, 1.5, 1.5, 0.25, collide=False)
spawn_part("EXPLORE_CampFire", sphere, m_ember, vx, vy, vgz + 36.0, 0.65, 0.65, 0.55, collide=False)
for bi in range(4):
    ang = bi * math.pi * 0.5 + 0.4
    spawn_part(f"EXPLORE_Bench_{bi}", cube, m_wood,
               vx + math.cos(ang) * 230.0, vy + math.sin(ang) * 230.0, vgz + 28.0,
               0.45, 1.45, 0.35, yaw=math.degrees(ang))
spawn_relic("Nordic_Village", vx + 90.0, vy - 120.0, lift=115.0)

# 3. Basalt Watchtower & Scenic Lookout
tx, ty = bx - 2200.0, by - 1850.0
tgz = ground_z(tx, ty)
spawn_part("EXPLORE_TowerBase", cyl, m_stone, tx, ty, tgz + 45.0, 4.8, 4.8, 1.2)
spawn_part("EXPLORE_TowerShaft", cyl, m_slate, tx, ty, tgz + 440.0, 3.3, 3.3, 7.6)
spawn_part("EXPLORE_TowerDeck", cyl, m_wood, tx, ty, tgz + 820.0, 4.6, 4.6, 0.5)
spawn_part("EXPLORE_TowerRoof", cone, m_slate, tx, ty, tgz + 1060.0, 5.2, 5.2, 2.8, collide=False)
spawn_part("EXPLORE_TowerBeacon", sphere, m_banner, tx, ty, tgz + 920.0, 0.9, 0.9, 0.9, collide=False)
spawn_relic("Basalt_Watchtower", tx + 420.0, ty + 240.0, lift=115.0)

# 4. Stone Bridge spanning forward valley path
brx, bry = bx + 1850.0, by - 820.0
brz = ground_z(brx, bry)
spawn_part("EXPLORE_BridgeDeck", cube, m_stone, brx, bry, brz + 45.0, 9.5, 3.4, 0.5, yaw=-22.0)
spawn_part("EXPLORE_BridgeRailL", cube, m_slate, brx - 62.0, bry - 152.0, brz + 110.0, 9.5, 0.35, 0.9, yaw=-22.0)
spawn_part("EXPLORE_BridgeRailR", cube, m_slate, brx + 62.0, bry + 152.0, brz + 110.0, 9.5, 0.35, 0.9, yaw=-22.0)
spawn_relic("Stone_Bridge", brx, bry, lift=145.0)

# 5. Golden Apple Orchard Grove (walk/run up to grab glowing golden apples!)
ox, oy = bx + 1250.0, by + 2350.0
orchard_offsets = [(-420, -320), (0, -380), (420, -280), (-360, 260), (140, 320), (500, 220)]
for idx, (dx, dy) in enumerate(orchard_offsets):
    px, py = ox + dx, oy + dy
    pgz = ground_z(px, py)
    spawn_part(f"EXPLORE_OrchTrunk_{idx}", cyl, m_wood, px, py, pgz + 95.0, 0.36, 0.36, 2.0)
    spawn_part(f"EXPLORE_OrchCrown_{idx}", sphere, m_moss, px, py, pgz + 250.0, 2.8, 2.8, 2.1, collide=False)
    spawn_part(f"EXPLORE_AppleRelic_Orch_{idx}", sphere, m_gold, px + 95.0, py + 45.0, pgz + 165.0, 0.36, 0.36, 0.36, collide=False)
spawn_relic("Golden_Orchard", ox, oy, lift=115.0)

# 6. Glacier Ridge Lookout + Scenic Relic
gx, gy = bx - 850.0, by + 3100.0
spawn_archway("RidgeGate", gx, gy - 320.0, yaw=0.0)
spawn_relic("Glacier_Lookout", gx, gy + 120.0, lift=120.0)

# 7. Pine/Spruce Forest Clusters framing the entire valley
forest_pts = [
    (bx + 700, by + 650, 1.1), (bx + 1150, by + 880, 1.3), (bx + 620, by + 1350, 0.95),
    (bx + 1780, by + 950, 1.2), (bx + 2300, by + 600, 1.4), (bx + 2650, by + 120, 1.0),
    (bx + 2100, by - 1650, 1.15), (bx + 1500, by - 1850, 1.35), (bx + 920, by - 1600, 1.0),
    (bx + 420, by - 1150, 0.9), (bx - 550, by - 950, 1.25), (bx - 1100, by - 620, 1.1),
    (bx - 1400, by + 650, 1.3), (bx - 1150, by + 1450, 1.05), (bx - 1650, by + 2050, 1.2),
    (bx + 4100, by - 950, 1.25), (bx + 4250, by - 1950, 1.1), (bx + 3600, by - 2450, 1.35),
    (bx + 2800, by - 2300, 0.95), (bx - 2750, by - 1450, 1.15), (bx - 2650, by - 2450, 1.3),
    (bx + 250, by + 2650, 1.15), (bx - 350, by + 2500, 0.95), (bx + 2050, by + 2550, 1.2),
]
for i, (fx, fy, sc) in enumerate(forest_pts):
    spawn_pine(str(i), fx, fy, sc)

# 8. Mossy Valley Boulders
boulder_pts = [
    (bx + 850, by + 220, 2.2), (bx + 1420, by - 350, 1.8), (bx - 780, by - 320, 2.6),
    (bx + 2150, by - 240, 2.4), (bx + 2950, by - 880, 1.9), (bx + 680, by + 1850, 2.7),
    (bx - 1350, by - 1150, 2.1), (bx - 420, by + 2050, 2.3), (bx + 3850, by - 1650, 2.5),
]
for i, (rx, ry, sc) in enumerate(boulder_pts):
    rz = ground_z(rx, ry)
    spawn_part(f"EXPLORE_Boulder_{i}", sphere, m_stone, rx, ry, rz + sc * 22.0, sc, sc * 0.85, sc * 0.65, yaw=i * 37.0)

# 9. Trail Lanterns guiding every route from the DeLorean & Dream House
lantern_pts = [
    (bx + 520, by - 220), (bx + 1150, by - 560), (bx + 1650, by - 740),
    (bx + 2350, by - 1020), (bx + 2850, by - 1250), (bx + 3120, by - 1400),
    (bx + 520, by + 720), (bx + 920, by + 1350), (bx + 1180, by + 1950),
    (bx - 520, by - 460), (bx - 1180, by - 960), (bx - 1780, by - 1520),
    (bx - 320, by + 1150), (bx - 640, by + 2150),
]
for i, (lx, ly) in enumerate(lantern_pts):
    spawn_lantern(str(i), lx, ly)

# 10. Save updated map cleanly
map_path = "/Game/Maps/SouthIceland"
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log(f"[EXPLORE] Built {count} grounded South Iceland exploration actors and saved!")
