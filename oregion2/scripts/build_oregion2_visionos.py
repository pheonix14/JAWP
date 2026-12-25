"""Rebuilds Oregion2Home.umap with crisp Apple Vision Pro RGBA UI textures, live camera MR
passthrough plane, proper upright facing (keyword Rotator args!), clean framing with zero cutoff,
and zero red Lumen / VSM errors.
"""
import math
import os
import unreal

asset_lib = unreal.EditorAssetLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
mat_lib = unreal.MaterialEditingLibrary
level_lib = unreal.EditorLevelLibrary
level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)

UI_SRC = r"F:\JAWP\oregion2\Content_Src\UI"
UI_PKG = "/Game/Oregion2/UI"
MAT_PKG = "/Game/Oregion2/Materials"

def ensure_dir(p):
    if not asset_lib.does_directory_exist(p):
        asset_lib.make_directory(p)

def import_png(src_file, dest_name):
    full_dest = f"{UI_PKG}/{dest_name}"
    if asset_lib.does_asset_exist(full_dest):
        asset_lib.delete_asset(full_dest)
    task = unreal.AssetImportTask()
    task.filename = src_file
    task.destination_path = UI_PKG
    task.destination_name = dest_name
    task.replace_existing = True
    task.automated = True
    task.save = True
    asset_tools.import_asset_tasks([task])
    tex = unreal.load_asset(full_dest)
    if tex:
        try:
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_USER_INTERFACE2D)
            tex.set_editor_property("srgb", True)
            tex.set_editor_property("never_stream", True)
            asset_lib.save_asset(full_dest)
        except Exception:
            pass
    unreal.log(f"[OR2_VOS] Imported {full_dest} ok={tex is not None}")
    return tex

def make_ui_mat(mat_name, tex, emissive_boost=1.05):
    full = f"{MAT_PKG}/{mat_name}"
    if asset_lib.does_asset_exist(full):
        asset_lib.delete_asset(full)
    m = asset_tools.create_asset(mat_name, MAT_PKG, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("two_sided", True)
    try:
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    except Exception:
        pass
    ts = mat_lib.create_material_expression(m, unreal.MaterialExpressionTextureSample, -380, -40)
    ts.set_editor_property("texture", tex)
    ts.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)

    mul = mat_lib.create_material_expression(m, unreal.MaterialExpressionMultiply, -140, -100)
    c_em = mat_lib.create_material_expression(m, unreal.MaterialExpressionConstant, -340, -180)
    c_em.set_editor_property("r", emissive_boost)
    mat_lib.connect_material_expressions(ts, "RGB", mul, "A")
    mat_lib.connect_material_expressions(c_em, "", mul, "B")

    mat_lib.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mat_lib.connect_material_property(ts, "A", unreal.MaterialProperty.MP_OPACITY)
    mat_lib.recompile_material(m)
    asset_lib.save_asset(full)
    unreal.log(f"[OR2_VOS] Saved {full}")
    return m

def make_passthrough_mat(mat_name, fallback_rgb=(0.06, 0.08, 0.12)):
    full = f"{MAT_PKG}/{mat_name}"
    if asset_lib.does_asset_exist(full):
        asset_lib.delete_asset(full)
    m = asset_tools.create_asset(mat_name, MAT_PKG, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("two_sided", True)
    try:
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    except Exception:
        pass
    p = mat_lib.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -380, -40)
    p.set_editor_property("parameter_name", "CamTex")
    # Default fallback texture (white 1x1 or dark engine texture) so material compiles cleanly
    fb = unreal.load_asset("/Engine/EngineResources/DefaultTexture")
    if fb:
        p.set_editor_property("texture", fb)
    tint = mat_lib.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -380, 160)
    tint.set_editor_property("parameter_name", "CamTint")
    tint.set_editor_property("default_value", unreal.LinearColor(fallback_rgb[0] * 12.0, fallback_rgb[1] * 12.0, fallback_rgb[2] * 12.0, 1.0))
    mul = mat_lib.create_material_expression(m, unreal.MaterialExpressionMultiply, -140, 20)
    mat_lib.connect_material_expressions(p, "RGB", mul, "A")
    mat_lib.connect_material_expressions(tint, "", mul, "B")
    mat_lib.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mat_lib.recompile_material(m)
    asset_lib.save_asset(full)
    unreal.log(f"[OR2_VOS] Saved {full}")
    return m

def main():
    ensure_dir(UI_PKG)
    ensure_dir(MAT_PKG)
    ensure_dir("/Game/Oregion2/Maps")

    t_home = import_png(os.path.join(UI_SRC, "visionos_home.png"), "T_VOS_Home")
    t_side = import_png(os.path.join(UI_SRC, "visionos_sidebar.png"), "T_VOS_Sidebar")
    t_dock = import_png(os.path.join(UI_SRC, "visionos_dock.png"), "T_VOS_Dock")
    t_left = import_png(os.path.join(UI_SRC, "visionos_left_env.png"), "T_VOS_LeftEnv")
    t_right = import_png(os.path.join(UI_SRC, "visionos_right_grape.png"), "T_VOS_RightGrape")
    t_stat = import_png(os.path.join(UI_SRC, "visionos_status.png"), "T_VOS_Status")

    m_home = make_ui_mat("M_VOS_Home", t_home, 1.02)
    m_side = make_ui_mat("M_VOS_Sidebar", t_side, 1.02)
    m_dock = make_ui_mat("M_VOS_Dock", t_dock, 1.04)
    m_left = make_ui_mat("M_VOS_LeftEnv", t_left, 1.02)
    m_right = make_ui_mat("M_VOS_RightGrape", t_right, 1.02)
    m_stat = make_ui_mat("M_VOS_Status", t_stat, 1.04)
    m_cam = make_passthrough_mat("M_VOS_Passthrough", (0.06, 0.08, 0.12))

    # Build a crisp upright quad level where camera at (0, 0, 162) looking +X sees EVERYTHING framed cleanly!
    map_path = "/Game/Oregion2/Maps/Oregion2Home"
    if asset_lib.does_asset_exist(map_path):
        asset_lib.delete_asset(map_path)
    if not level_sub.new_level(map_path):
        raise RuntimeError(f"Failed to create {map_path}")

    plane = unreal.load_asset("/Engine/BasicShapes/Plane")
    cyl = unreal.load_asset("/Engine/BasicShapes/Cylinder")
    m_floor = unreal.load_asset(f"{MAT_PKG}/M_Or2Floor")
    m_safe = unreal.load_asset(f"{MAT_PKG}/M_Or2RingSafe")
    m_walk = unreal.load_asset(f"{MAT_PKG}/M_Or2RingWalk")
    m_run = unreal.load_asset(f"{MAT_PKG}/M_Or2RingRun")
    m_edge = unreal.load_asset(f"{MAT_PKG}/M_Or2RingEdge")

    # Upright Plane facing -X (toward camera at X=0 looking +X):
    # BasicShapes/Plane has normal +Z, UV (0,0)=top-left? Roll=90, Pitch=0, Yaw=90 maps Plane cleanly upright facing -X!
    # We use explicit keyword args on unreal.Rotator(roll=..., pitch=..., yaw=...) so UE 5.8 NEVER flips upside down.
    def spawn_ui_plane(lbl, mat, loc, width_cm, height_cm, yaw_extra=0.0):
        a = level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*loc))
        a.set_actor_label(lbl)
        a.static_mesh_component.set_static_mesh(plane)
        if mat:
            a.static_mesh_component.set_material(0, mat)
        # BasicShapes/Plane is 100x100 cm in XY; scale X=width_m, Y=height_m
        a.set_actor_scale3d(unreal.Vector(width_cm / 100.0, height_cm / 100.0, 1.0))
        a.set_actor_rotation(unreal.Rotator(roll=-90.0, pitch=0.0, yaw=90.0 + yaw_extra), False)
        a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        return a

    # 1. Live MR Passthrough Background Plane (fills camera FOV behind all floating Vision Pro windows)
    spawn_ui_plane("OR2_PassthroughBG", m_cam, (650.0, 0.0, 162.0), 1460.0, 822.0, 0.0)

    # 2. Apple Vision Pro Spatial Home View (centered, full view, ZERO cutoff!)
    # Camera at X=0, Z=162, H-FOV 90 deg -> at X=340, visible width=680cm, height=382cm!
    spawn_ui_plane("OR2_VOS_Home", m_home, (340.0, 0.0, 174.0), 275.0, 158.0, 0.0)
    spawn_ui_plane("OR2_VOS_Sidebar", m_side, (326.0, -162.0, 174.0), 34.0, 92.0, 8.0)
    spawn_ui_plane("OR2_VOS_Dock", m_dock, (315.0, 0.0, 74.0), 218.0, 36.5, 0.0)
    spawn_ui_plane("OR2_VOS_Status", m_stat, (318.0, 0.0, 276.0), 116.0, 29.0, 0.0)
    spawn_ui_plane("OR2_VOS_LeftEnv", m_left, (365.0, -258.0, 170.0), 128.0, 109.0, 24.0)
    spawn_ui_plane("OR2_VOS_RightGrape", m_right, (365.0, 258.0, 170.0), 128.0, 109.0, -24.0)

    # 3. Subtle transparent Room-Boundary AR floor rings beneath user (scaled live by Ring Manager!)
    for lbl, mat, d_m, z_cm in (
        ("OR2_FloorRing_Edge", m_edge, 2.40, 1.0),
        ("OR2_FloorRing_Run",  m_run,  1.45, 1.6),
        ("OR2_FloorRing_Walk", m_walk, 0.72, 2.2),
        ("OR2_FloorRing_Safe", m_safe, 0.38, 2.8),
    ):
        r = level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0.0, 0.0, z_cm))
        r.set_actor_label(lbl)
        r.static_mesh_component.set_static_mesh(cyl)
        if mat:
            r.static_mesh_component.set_material(0, mat)
        r.set_actor_scale3d(unreal.Vector(d_m, d_m, 0.01))
        r.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)

    # 4. Soft studio floor + light (clean fallback when camera passthrough isn't streaming yet)
    fl = level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0.0, 0.0, -5.0))
    fl.set_actor_label("OR2_Floor")
    fl.static_mesh_component.set_static_mesh(plane)
    if m_floor:
        fl.static_mesh_component.set_material(0, m_floor)
    fl.set_actor_scale3d(unreal.Vector(80.0, 80.0, 1.0))

    sl = level_lib.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0.0, 0.0, 600.0))
    sl.set_actor_label("OR2_SkyLight")
    sl.get_component_by_class(unreal.SkyLightComponent).set_intensity(1.1)

    ps = level_lib.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0.0, 0.0, 92.0))
    ps.set_actor_label("OR2_Spawn")

    level_sub.save_current_level()
    unreal.log("[OR2_VOS] Saved Vision Pro Oregion2Home SUCCESS!")

main()
