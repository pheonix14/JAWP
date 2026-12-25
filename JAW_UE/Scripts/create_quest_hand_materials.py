"""Creates Meta Quest-style translucent Fresnel rim-glow hand and pinch ring materials in UE 5.8.
- /Game/JAWS/Materials/M_QuestHand: frosted translucent slate core + cool cyan Fresnel edge rim
- /Game/JAWS/Materials/M_QuestPinchRing: calm warm-gold Fresnel indicator ring (no blinding bloom)
"""
import unreal

asset_lib = unreal.EditorAssetLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
mat_lib = unreal.MaterialEditingLibrary

def _ensure_dir(path):
    if not asset_lib.does_directory_exist(path):
        asset_lib.make_directory(path)

def _build_fresnel_material(pkg_path, mat_name, base_rgb, rim_rgb, base_opacity, rim_opacity, fresnel_exp=2.8):
    full = f"{pkg_path}/{mat_name}"
    if asset_lib.does_asset_exist(full):
        asset_lib.delete_asset(full)
    mat = asset_tools.create_asset(mat_name, pkg_path, unreal.Material, unreal.MaterialFactoryNew())
    if not isinstance(mat, unreal.Material):
        raise RuntimeError(f"Failed to create material {full}")

    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("two_sided", True)
    try:
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    except Exception:
        pass

    fres = mat_lib.create_material_expression(mat, unreal.MaterialExpressionFresnel, -420, 0)
    fres.set_editor_property("exponent", fresnel_exp)
    fres.set_editor_property("base_reflect_fraction", 0.04)

    c_base = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -420, -220)
    c_base.constant = unreal.LinearColor(base_rgb[0], base_rgb[1], base_rgb[2], 1.0)

    c_rim = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -420, -100)
    c_rim.constant = unreal.LinearColor(rim_rgb[0], rim_rgb[1], rim_rgb[2], 1.0)

    lerp_col = mat_lib.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -160, -140)
    mat_lib.connect_material_expressions(c_base, "", lerp_col, "A")
    mat_lib.connect_material_expressions(c_rim, "", lerp_col, "B")
    mat_lib.connect_material_expressions(fres, "", lerp_col, "Alpha")

    s_a = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -420, 140)
    s_a.set_editor_property("r", base_opacity)
    s_b = mat_lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -420, 220)
    s_b.set_editor_property("r", rim_opacity)

    lerp_op = mat_lib.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -160, 160)
    mat_lib.connect_material_expressions(s_a, "", lerp_op, "A")
    mat_lib.connect_material_expressions(s_b, "", lerp_op, "B")
    mat_lib.connect_material_expressions(fres, "", lerp_op, "Alpha")

    mat_lib.connect_material_property(lerp_col, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mat_lib.connect_material_property(lerp_op, "", unreal.MaterialProperty.MP_OPACITY)

    mat_lib.recompile_material(mat)
    asset_lib.save_asset(full)
    unreal.log(f"[QUEST_MAT] Saved {full}")

_ensure_dir("/Game/JAWS/Materials")
_build_fresnel_material(
    "/Game/JAWS/Materials", "M_QuestHand",
    base_rgb=(0.06, 0.14, 0.24),
    rim_rgb=(0.30, 0.85, 1.00),
    base_opacity=0.18,
    rim_opacity=0.72,
    fresnel_exp=2.6,
)
_build_fresnel_material(
    "/Game/JAWS/Materials", "M_QuestPinchRing",
    base_rgb=(0.25, 0.72, 0.95),
    rim_rgb=(1.00, 0.82, 0.28),
    base_opacity=0.22,
    rim_opacity=0.78,
    fresnel_exp=2.2,
)
unreal.log("[QUEST_MAT] DONE")
