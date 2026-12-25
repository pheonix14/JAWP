import json
import unreal

asset_lib = unreal.EditorAssetLibrary

def dump_dir(d):
    out = []
    for p in asset_lib.list_assets(d, recursive=True, include_folder=False):
        obj = unreal.load_asset(p)
        cls = obj.get_class().get_name() if obj else "None"
        info = {"path": p, "name": obj.get_name() if obj else "", "cls": cls}
        if isinstance(obj, unreal.StaticMesh):
            b = obj.get_bounds()
            info["origin"] = [round(b.origin.x, 1), round(b.origin.y, 1), round(b.origin.z, 1)]
            info["ext"] = [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)]
        elif isinstance(obj, unreal.SkeletalMesh):
            b = obj.get_imported_bounds()
            info["origin"] = [round(b.origin.x, 1), round(b.origin.y, 1), round(b.origin.z, 1)]
            info["ext"] = [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)]
        else:
            continue
        out.append(info)
    return out

res = {
    "DeLorean": dump_dir("/Game/JAWS/DeLorean"),
    "Kara": dump_dir("/Game/JAWS/Kara"),
    "Plane": dump_dir("/Game/JAWS/Plane"),
}

with open(r"F:\JAWP\JAW_UE\RawAssets\jaws_mesh_catalog.json", "w") as f:
    json.dump(res, f, indent=2)
unreal.log(f"[JAWS_CAT] DeLorean={len(res['DeLorean'])} Kara={len(res['Kara'])} Plane={len(res['Plane'])}")
