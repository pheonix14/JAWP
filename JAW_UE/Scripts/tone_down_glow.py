import unreal
mat_lib = unreal.MaterialEditingLibrary
asset_lib = unreal.EditorAssetLibrary
targets = {
    "/Game/JAWS/Materials/M_DoorRedDot": (1.35, 0.08, 0.08),
    "/Game/Dream/Materials/M_DreamEmber": (1.8, 0.55, 0.12),
}
for mp, (er, eg, eb) in targets.items():
    m = unreal.load_asset(mp)
    if isinstance(m, unreal.Material):
        for ex in mat_lib.get_material_expressions(m):
            if isinstance(ex, unreal.MaterialExpressionConstant3Vector) and ex.constant.r > 2.0:
                ex.constant = unreal.LinearColor(er, eg, eb, 1.0)
        mat_lib.recompile_material(m)
        asset_lib.save_asset(mp)
        unreal.log(f"[GLOW_CALM] Toned down {mp} -> ({er},{eg},{eb})")
