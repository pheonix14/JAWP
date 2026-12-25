"""Fix UE 5.8 MapCheck warnings on M_BasaltRock and M_GlacialRiver (missing Nanite usage flag)."""
import unreal

mat_lib = unreal.MaterialEditingLibrary
asset_lib = unreal.EditorAssetLibrary

for mp in (
    "/Game/SouthIceland/Materials/M_BasaltRock",
    "/Game/SouthIceland/Materials/M_GlacialRiver",
):
    m = unreal.load_asset(mp)
    if isinstance(m, unreal.Material):
        m.set_editor_property("used_with_nanite", True)
        mat_lib.recompile_material(m)
        asset_lib.save_asset(mp)
        unreal.log(f"[NANITE_FIX] Enabled used_with_nanite + saved {mp}")
    else:
        unreal.log_warning(f"[NANITE_FIX] Missing material {mp}")
