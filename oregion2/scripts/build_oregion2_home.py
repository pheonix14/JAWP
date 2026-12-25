"""Builds the standalone OREGION 2 Spatial XR Home inside UE 5.8:
  /Game/Oregion2/Materials/M_Or2Glass
  /Game/Oregion2/Materials/M_Or2Dock
  /Game/Oregion2/Materials/M_Or2Accent
  /Game/Oregion2/Materials/M_Or2Floor
  /Game/Oregion2/Materials/M_Or2RingSafe
  /Game/Oregion2/Materials/M_Or2RingWalk
  /Game/Oregion2/Materials/M_Or2RingRun
  /Game/Oregion2/Materials/M_Or2RingEdge
  /Game/Oregion2/Materials/M_Or2VideoScreen
  /Game/Oregion2/Media/MP_Oregion2Demo + FMS_Oregion2Demo + MT_Oregion2Demo
  /Game/Oregion2/Maps/Oregion2Home
"""
import math
import unreal

asset_lib = unreal.EditorAssetLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
mat_lib = unreal.MaterialEditingLibrary
level_lib = unreal.EditorLevelLibrary
level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)

def ensure_dir(p):
    if not asset_lib.does_directory_exist(p):
        asset_lib.make_directory(p)

def make_fresnel_mat(pkg, name, base_rgb, rim_rgb, base_op, rim_op, exp_val=2.4):
    full = f"{pkg}/{name}"
    if asset_lib.does_asset_exist(full):
        asset_lib.delete_asset(full)
    m = asset_tools.create_asset(name, pkg, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("two_sided", True)
    try:
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    except Exception:
        pass
    fres = mat_lib.create_material_expression(m, unreal.MaterialExpressionFresnel, -420, 0)
    fres.set_editor_property("exponent", exp_val)
    fres.set_editor_property("base_reflect_fraction", 0.05)
    c0 = mat_lib.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -420, -220)
    c0.constant = unreal.LinearColor(base_rgb[0], base_rgb[1], base_rgb[2], 1.0)
    c1 = mat_lib.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -420, -100)
    c1.constant = unreal.LinearColor(rim_rgb[0], rim_rgb[1], rim_rgb[2], 1.0)
    lc = mat_lib.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -160, -140)
    mat_lib.connect_material_expressions(c0, "", lc, "A")
    mat_lib.connect_material_expressions(c1, "", lc, "B")
    mat_lib.connect_material_expressions(fres, "", lc, "Alpha")

    s0 = mat_lib.create_material_expression(m, unreal.MaterialExpressionConstant, -420, 140)
    s0.set_editor_property("r", base_op)
    s1 = mat_lib.create_material_expression(m, unreal.MaterialExpressionConstant, -420, 220)
    s1.set_editor_property("r", rim_op)
    lo = mat_lib.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -160, 160)
    mat_lib.connect_material_expressions(s0, "", lo, "A")
    mat_lib.connect_material_expressions(s1, "", lo, "B")
    mat_lib.connect_material_expressions(fres, "", lo, "Alpha")

    mat_lib.connect_material_property(lc, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mat_lib.connect_material_property(lo, "", unreal.MaterialProperty.MP_OPACITY)
    mat_lib.recompile_material(m)
    asset_lib.save_asset(full)
    unreal.log(f"[OR2_BUILD] Saved {full}")
    return m

def make_pbr_floor(pkg, name, rgb, roughness=0.22, metallic=0.35):
    full = f"{pkg}/{name}"
    if asset_lib.does_asset_exist(full):
        asset_lib.delete_asset(full)
    m = asset_tools.create_asset(name, pkg, unreal.Material, unreal.MaterialFactoryNew())
    c0 = mat_lib.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -300, -100)
    c0.constant = unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0)
    sr = mat_lib.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 60)
    sr.set_editor_property("r", roughness)
    sm = mat_lib.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 140)
    sm.set_editor_property("r", metallic)
    mat_lib.connect_material_property(c0, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mat_lib.connect_material_property(sr, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mat_lib.connect_material_property(sm, "", unreal.MaterialProperty.MP_METALLIC)
    mat_lib.recompile_material(m)
    asset_lib.save_asset(full)
    unreal.log(f"[OR2_BUILD] Saved {full}")
    return m

def make_emissive_solid(pkg, name, rgb):
    full = f"{pkg}/{name}"
    if asset_lib.does_asset_exist(full):
        asset_lib.delete_asset(full)
    m = asset_tools.create_asset(name, pkg, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("two_sided", True)
    try:
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    except Exception:
        pass
    c0 = mat_lib.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -280, -40)
    c0.constant = unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0)
    mat_lib.connect_material_property(c0, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mat_lib.recompile_material(m)
    asset_lib.save_asset(full)
    unreal.log(f"[OR2_BUILD] Saved {full}")
    return m

def make_media_assets_and_screen():
    mpkg = "/Game/Oregion2/Media"
    ensure_dir(mpkg)
    mat_pkg = "/Game/Oregion2/Materials"
    media_tex = None
    try:
        mp_path = f"{mpkg}/MP_Oregion2Demo"
        fms_path = f"{mpkg}/FMS_Oregion2Demo"
        mt_path = f"{mpkg}/MT_Oregion2Demo"
        for p in (mt_path, mp_path, fms_path):
            if asset_lib.does_asset_exist(p):
                asset_lib.delete_asset(p)

        fms = asset_tools.create_asset("FMS_Oregion2Demo", mpkg, unreal.FileMediaSource, unreal.FileMediaSourceFactoryNew())
        fms.set_editor_property("file_path", r"F:\JAWP\oregion2\media\oregion2_demo.mp4")
        asset_lib.save_asset(fms_path)

        mp = asset_tools.create_asset("MP_Oregion2Demo", mpkg, unreal.MediaPlayer, unreal.MediaPlayerFactoryNew())
        mp.set_editor_property("play_on_open", True)
        mp.set_editor_property("loop", True)
        asset_lib.save_asset(mp_path)

        mt = asset_tools.create_asset("MT_Oregion2Demo", mpkg, unreal.MediaTexture, unreal.MediaTextureFactoryNew())
        mt.set_media_player(mp)
        mt.update_resource()
        asset_lib.save_asset(mt_path)
        media_tex = mt
        unreal.log("[OR2_BUILD] Created MediaPlayer + FileMediaSource + MediaTexture for oregion2_demo.mp4")
    except Exception as e:
        unreal.log_warning(f"[OR2_BUILD] Media asset setup fallback: {e}")

    full = f"{mat_pkg}/M_Or2VideoScreen"
    if asset_lib.does_asset_exist(full):
        asset_lib.delete_asset(full)
    m = asset_tools.create_asset("M_Or2VideoScreen", mat_pkg, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("two_sided", True)
    try:
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    except Exception:
        pass
    if media_tex:
        tex_expr = mat_lib.create_material_expression(m, unreal.MaterialExpressionTextureSample, -320, -40)
        tex_expr.set_editor_property("texture", media_tex)
        tex_expr.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_EXTERNAL)
        mat_lib.connect_material_property(tex_expr, "RGB", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    else:
        c0 = mat_lib.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -280, -40)
        c0.constant = unreal.LinearColor(0.03, 0.06, 0.12, 1.0)
        mat_lib.connect_material_property(c0, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mat_lib.recompile_material(m)
    asset_lib.save_asset(full)
    unreal.log(f"[OR2_BUILD] Saved {full}")
    return m

def main():
    ensure_dir("/Game/Oregion2")
    ensure_dir("/Game/Oregion2/Materials")
    ensure_dir("/Game/Oregion2/Maps")

    m_glass = make_fresnel_mat("/Game/Oregion2/Materials", "M_Or2Glass", (0.04, 0.07, 0.13), (0.62, 0.88, 1.00), 0.52, 0.88, 2.5)
    m_dock  = make_fresnel_mat("/Game/Oregion2/Materials", "M_Or2Dock",  (0.02, 0.03, 0.07), (0.34, 0.80, 1.00), 0.72, 0.92, 3.0)
    m_acc   = make_fresnel_mat("/Game/Oregion2/Materials", "M_Or2Accent",(0.14, 0.62, 0.98), (1.00, 0.82, 0.32), 0.32, 0.86, 2.1)
    m_floor = make_pbr_floor("/Game/Oregion2/Materials", "M_Or2Floor", (0.018, 0.024, 0.042), roughness=0.22, metallic=0.45)
    m_safe  = make_fresnel_mat("/Game/Oregion2/Materials", "M_Or2RingSafe", (0.05, 0.35, 0.18), (0.26, 0.95, 0.52), 0.18, 0.82, 1.8)
    m_walk  = make_fresnel_mat("/Game/Oregion2/Materials", "M_Or2RingWalk", (0.05, 0.25, 0.42), (0.28, 0.86, 1.00), 0.12, 0.68, 1.8)
    m_run   = make_fresnel_mat("/Game/Oregion2/Materials", "M_Or2RingRun",  (0.36, 0.18, 0.04), (1.00, 0.66, 0.20), 0.10, 0.62, 1.8)
    m_edge  = make_fresnel_mat("/Game/Oregion2/Materials", "M_Or2RingEdge", (0.38, 0.05, 0.06), (1.00, 0.30, 0.30), 0.08, 0.58, 1.8)
    m_pill  = make_pbr_floor("/Game/Oregion2/Materials", "M_Or2Monolith", (0.03, 0.05, 0.09), roughness=0.14, metallic=0.72)
    m_vid   = make_media_assets_and_screen()
    m_grid  = make_emissive_solid("/Game/Oregion2/Materials", "M_Or2GridLine", (0.09, 0.32, 0.52))

    # Build fresh Spatial Home map
    map_path = "/Game/Oregion2/Maps/Oregion2Home"
    if asset_lib.does_asset_exist(map_path):
        asset_lib.delete_asset(map_path)
    if not level_sub.new_level(map_path):
        raise RuntimeError(f"Failed to create level {map_path}")

    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    cyl  = unreal.load_asset("/Engine/BasicShapes/Cylinder")
    plane = unreal.load_asset("/Engine/BasicShapes/Plane")

    def spawn_mesh(lbl, mesh, mat, loc, scale, rot=(0.0, 0.0, 0.0), collide=False):
        a = level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*loc))
        a.set_actor_label(lbl)
        a.static_mesh_component.set_static_mesh(mesh)
        if mat:
            a.static_mesh_component.set_material(0, mat)
        a.set_actor_scale3d(unreal.Vector(*scale))
        a.set_actor_rotation(unreal.Rotator(pitch=rot[0], yaw=rot[1], roll=rot[2]), False)
        a.static_mesh_component.set_collision_enabled(
            unreal.CollisionEnabled.QUERY_AND_PHYSICS if collide else unreal.CollisionEnabled.NO_COLLISION)
        return a

    # 1. Expansive reflective dark obsidian studio floor + subtle spatial grid lines
    spawn_mesh("OR2_Floor", cube, m_floor, (0.0, 0.0, -25.0), (140.0, 140.0, 0.5), collide=True)
    for i in range(-10, 11):
        p = i * 250.0
        spawn_mesh(f"OR2_GridX_{i}", cube, m_grid, (p, 0.0, 0.6), (0.025, 52.0, 0.01))
        spawn_mesh(f"OR2_GridY_{i}", cube, m_grid, (0.0, p, 0.6), (52.0, 0.025, 0.01))

    # 2. Architectural Horizon Monoliths arranged in a calm Vision Pro / Quest Home semicircle
    for k in range(12):
        ang = math.radians(-165.0 + k * 30.0)
        dist = 1450.0
        x, y = math.cos(ang) * dist, math.sin(ang) * dist
        h_sc = 5.5 + (k % 3) * 1.8
        spawn_mesh(f"OR2_Monolith_{k}", cube, m_pill, (x, y, h_sc * 50.0), (0.45, 2.2, h_sc), rot=(0.0, math.degrees(ang), 0.0))
        spawn_mesh(f"OR2_MonolithRim_{k}", cube, m_acc, (x * 0.985, y * 0.985, h_sc * 100.0 + 6.0), (0.06, 2.25, 0.06), rot=(0.0, math.degrees(ang), 0.0))

    # 3. Overhead halo ring framing the Spatial Home sky
    spawn_mesh("OR2_SkyHalo", cyl, m_acc, (0.0, 0.0, 1150.0), (26.0, 26.0, 0.08))

    # 4. Physical 3D Room-Boundary Floor Rings (scaled live by Body Tracker Ring Manager!)
    spawn_mesh("OR2_FloorRing_Edge", cyl, m_edge, (0.0, 0.0, 1.2), (2.40, 2.40, 0.012))
    spawn_mesh("OR2_FloorRing_Run",  cyl, m_run,  (0.0, 0.0, 2.0), (1.45, 1.45, 0.012))
    spawn_mesh("OR2_FloorRing_Walk", cyl, m_walk, (0.0, 0.0, 2.8), (0.72, 0.72, 0.012))
    spawn_mesh("OR2_FloorRing_Safe", cyl, m_safe, (0.0, 0.0, 3.6), (0.38, 0.38, 0.012))

    # 5. Curved Vision Pro / Meta Quest Spatial Multi-Window Arc + Dock + Video Cinema Screen
    spawn_mesh("OR2_Win_Center", cube, m_glass, (320.0, 0.0, 178.0), (0.04, 2.35, 1.26))
    spawn_mesh("OR2_Win_Left",   cube, m_glass, (260.0, -205.0, 172.0), (0.04, 1.35, 0.98), rot=(0.0, 26.0, 0.0))
    spawn_mesh("OR2_Win_Right",  cube, m_glass, (260.0, 205.0, 172.0), (0.04, 1.35, 0.98), rot=(0.0, -26.0, 0.0))
    spawn_mesh("OR2_VideoScreen", plane, m_vid, (314.0, 0.0, 180.0), (1.96, 1.10, 1.0), rot=(0.0, 90.0, 90.0))
    spawn_mesh("OR2_DockBar",    cube, m_dock,  (292.0, 0.0, 88.0),  (0.05, 2.65, 0.20))

    # 6. Studio 3-point XR lighting + Sky Atmosphere + Soft Height Fog (smooth Lumen reflections)
    dl = level_lib.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0.0, 0.0, 900.0))
    dl.set_actor_label("OR2_KeyLight")
    dl.set_actor_rotation(unreal.Rotator(pitch=-38.0, yaw=135.0, roll=0.0), False)
    dlc = dl.get_component_by_class(unreal.DirectionalLightComponent)
    dlc.set_intensity(2.2)
    dlc.set_light_color(unreal.LinearColor(0.84, 0.92, 1.00))

    sl = level_lib.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0.0, 0.0, 800.0))
    sl.set_actor_label("OR2_SkyLight")
    slc = sl.get_component_by_class(unreal.SkyLightComponent)
    slc.set_intensity(1.35)
    slc.set_light_color(unreal.LinearColor(0.32, 0.56, 0.92))

    for idx, (lx, ly, lz, rgb, inten) in enumerate([
        (260.0, -240.0, 320.0, (0.28, 0.80, 1.00), 12.0),
        (260.0, 240.0, 320.0,  (0.58, 0.42, 1.00), 10.0),
        (0.0, 0.0, 340.0,      (0.88, 0.94, 1.00), 8.0),
    ]):
        pl = level_lib.spawn_actor_from_class(unreal.PointLight, unreal.Vector(lx, ly, lz))
        pl.set_actor_label(f"OR2_AccentLight_{idx}")
        plc = pl.get_component_by_class(unreal.PointLightComponent)
        plc.set_intensity(inten)
        plc.set_attenuation_radius(1400.0)
        plc.set_light_color(unreal.LinearColor(*rgb))

    fog = level_lib.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0.0, 0.0, 100.0))
    fog.set_actor_label("OR2_Fog")
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    fc.set_editor_property("fog_density", 0.015)
    try:
        fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.015, 0.03, 0.065, 1.0))
    except Exception:
        pass

    ps = level_lib.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0.0, 0.0, 92.0))
    ps.set_actor_label("OR2_Spawn")
    ps.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False)

    level_sub.save_current_level()
    unreal.log("[OR2_BUILD] Saved /Game/Oregion2/Maps/Oregion2Home SUCCESS!")

main()
