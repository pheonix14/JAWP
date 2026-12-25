import json
import unreal

editor_asset_lib = unreal.EditorAssetLibrary
res = {"kara_bones": [], "kara_meshes": [], "delorean_meshes": [], "has_subobj_subsys": False}

try:
    sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    res["has_subobj_subsys"] = sub is not None
except Exception:
    pass

for p in editor_asset_lib.list_assets("/Game/JAWS/Kara", recursive=True, include_folder=False):
    obj = unreal.load_asset(p)
    if isinstance(obj, unreal.SkeletalMesh):
        res["kara_meshes"].append(obj.get_name())
        if not res["kara_bones"]:
            skel = obj.get_editor_property("skeleton")
            if skel:
                try:
                    ref = obj.get_editor_property("ref_skeleton")
                except Exception:
                    ref = None
                try:
                    pose_names = unreal.AnimationLibrary.get_bone_names_from_skeleton(skel) if hasattr(unreal.AnimationLibrary, "get_bone_names_from_skeleton") else []
                    res["kara_bones"] = [str(n) for n in pose_names]
                except Exception as e:
                    res["kara_bones_err"] = str(e)
            # Alternative via skeletal_mesh_component in editor or get_bone_names
            try:
                tmp_a = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, -50000))
                comp = tmp_a.skeletal_mesh_component
                comp.set_skeletal_mesh_asset(obj)
                num = comp.get_num_bones()
                res["kara_bones"] = [str(comp.get_bone_name(i)) for i in range(num)]
                unreal.EditorLevelLibrary.destroy_actor(tmp_a)
            except Exception as e:
                res["kara_comp_err"] = str(e)
    elif isinstance(obj, unreal.Skeleton):
        res["kara_skeleton"] = p
    elif isinstance(obj, unreal.AnimSequence):
        res.setdefault("kara_anims", []).append(p)

for p in editor_asset_lib.list_assets("/Game/JAWS/DeLorean", recursive=True, include_folder=False):
    obj = unreal.load_asset(p)
    if isinstance(obj, unreal.StaticMesh):
        b = obj.get_bounds()
        res["delorean_meshes"].append({
            "name": obj.get_name(),
            "origin": [round(b.origin.x, 1), round(b.origin.y, 1), round(b.origin.z, 1)],
            "ext": [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)],
        })

with open(r"F:\JAWP\JAW_UE\RawAssets\kara_delorean_rig.json", "w") as f:
    json.dump(res, f, indent=2)
unreal.log(f"[JAWS_RIG] kara_bones={len(res['kara_bones'])} kara_meshes={len(res['kara_meshes'])} delorean={len(res['delorean_meshes'])}")
