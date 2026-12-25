"""Creates Apple Vision Pro / Meta Quest-inspired translucent spatial materials in UE 5.8.
Assets saved under /Game/Oregion2/Materials/:
  - M_Oregion2Glass       (frosted slate glass + soft specular Fresnel rim)
  - M_Oregion2Dock        (dark translucent Horizon OS curved dock shelf)
  - M_Oregion2Accent      (cyan/gold active hover glow)
  - M_Oregion2VideoScreen (clean unlit dark cinema plane ready for MediaTexture playback)
"""
import unreal

asset_lib = unreal.EditorAssetLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
mat_lib = unreal.MaterialEditingLibrary

def _ensure_dir(path):
    if not asset_lib.does_directory_exist(path):
        asset_lib.make_directory(path)

def _make_fresnel_glass(pkg_path, mat_name, base_rgb, rim_rgb, base_op, rim_op, exp_val=2.4):
    full = f"{pkg_path}/{mat_name}"
    if asset_lib.does_asset_exist(full):
        asset_lib.delete_asset(full)
    mat = asset_tools.create_asset(mat_name, pkg_path, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("two_sided", True)
    try:
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    except Exception:
        pass
    fres = mat_lib.create_material_expression(mat, unreal.MaterialExpressionFresnel, -420, 0)
    fres.set_editor_property("exponent", exp_val)
    fres.set_editor_property("base_reflect_fraction", 0.05)

    c0 = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -420, -220)
    c0.constant = unreal.LinearColor(base_rgb[0], base_rgb[1], base_rgb[2], 1.0)
    c1 = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -420, -100)
    c1.constant = unreal.LinearColor(rim_rgb[0], rim_rgb[1], rim_rgb[2], 1.0)

    lc = mat_lib.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -160, -140)
    mat_lib.connect_material_expressions(c0, "", lc, "A")
    mat_lib.connect_material_expressions(c1, "", lc, "B")
    mat_lib.connect_material_expressions(fres, "", lc, "Alpha")

    s0 = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -420, 140)
    s0.set_editor_property("r", base_op)
    s1 = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -420, 220)
    s1.set_editor_property("r", rim_op)

    lo = mat_lib.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -160, 160)
    mat_lib.connect_material_expressions(s0, "", lo, "A")
    mat_lib.connect_material_expressions(s1, "", lo, "B")
    mat_lib.connect_material_expressions(fres, "", lo, "Alpha")

    mat_lib.connect_material_property(lc, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mat_lib.connect_material_property(lo, "", unreal.MaterialProperty.MP_OPACITY)
    mat_lib.recompile_material(mat)
    asset_lib.save_asset(full)
    unreal.log(f"[OREGION2_MAT] Saved {full}")

def _make_solid_unlit(pkg_path, mat_name, rgb):
    full = f"{pkg_path}/{mat_name}"
    if asset_lib.does_asset_exist(full):
        asset_lib.delete_asset(full)
    mat = asset_tools.create_asset(mat_name, pkg_path, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("two_sided", True)
    try:
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    except Exception:
        pass
    c0 = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -280, -40)
    c0.constant = unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0)
    mat_lib.connect_material_property(c0, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mat_lib.recompile_material(mat)
    asset_lib.save_asset(full)
    unreal.log(f"[OREGION2_MAT] Saved {full}")

_ensure_dir("/Game/Oregion2/Materials")
_make_fresnel_glass("/Game/Oregion2/Materials", "M_Oregion2Glass", (0.04, 0.08, 0.14), (0.58, 0.86, 1.00), 0.56, 0.88, 2.6)
_make_fresnel_glass("/Game/Oregion2/Materials", "M_Oregion2Dock",  (0.02, 0.04, 0.08), (0.32, 0.78, 1.00), 0.72, 0.92, 3.0)
_make_fresnel_glass("/Game/Oregion2/Materials", "M_Oregion2Accent",(0.18, 0.72, 0.98), (1.00, 0.84, 0.34), 0.35, 0.86, 2.0)
_make_solid_unlit("/Game/Oregion2/Materials", "M_Oregion2VideoScreen", (0.02, 0.03, 0.06))
unreal.log("[OREGION2_MAT] DONE")
