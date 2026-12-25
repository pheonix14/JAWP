import json
import unreal

editor_level_lib = unreal.EditorLevelLibrary
editor_level_lib.load_level("/Game/Maps/SouthIceland")

groups = {
    "DeLorean": [],
    "Aircraft": [],
    "Kara": [],
    "DoorRedDot": [],
    "Houses": [],
    "Stairs": [],
    "Ladders": [],
    "Apples": [],
    "PlayerStart": [],
    "Terrain": [],
}

for act in editor_level_lib.get_all_level_actors():
    lbl = act.get_actor_label()
    loc = act.get_actor_location()
    org, ext = act.get_actor_bounds(False)
    entry = {
        "label": lbl,
        "cls": act.get_class().get_name(),
        "loc": [round(loc.x, 1), round(loc.y, 1), round(loc.z, 1)],
        "min": [round(org.x - ext.x, 1), round(org.y - ext.y, 1), round(org.z - ext.z, 1)],
        "max": [round(org.x + ext.x, 1), round(org.y + ext.y, 1), round(org.z + ext.z, 1)],
        "size": [round(ext.x * 2, 1), round(ext.y * 2, 1), round(ext.z * 2, 1)],
    }
    if lbl == "JAWS_DeLorean_DoorRedDot":
        groups["DoorRedDot"].append(entry)
    elif lbl.startswith("JAWS_DeLorean"):
        groups["DeLorean"].append(entry)
    elif lbl.startswith("JAWS_Aircraft"):
        groups["Aircraft"].append(entry)
    elif lbl.startswith("JAWS_Kara"):
        groups["Kara"].append(entry)
    elif lbl.startswith("JAW_IcelandHouse"):
        groups["Houses"].append(entry)
    elif lbl.startswith("JAW_WoodenStairs"):
        groups["Stairs"].append(entry)
    elif lbl.startswith("JAW_ClimbingLadder"):
        groups["Ladders"].append(entry)
    elif lbl.startswith("JAW_Apple"):
        groups["Apples"].append(entry)
    elif lbl == "JAW_PlayerStart":
        groups["PlayerStart"].append(entry)
    elif "Terrain" in lbl:
        groups["Terrain"].append(entry)

def union_box(items):
    if not items:
        return None
    mn = [min(i["min"][k] for i in items) for k in range(3)]
    mx = [max(i["max"][k] for i in items) for k in range(3)]
    sz = [round(mx[k] - mn[k], 1) for k in range(3)]
    return {"count": len(items), "min": mn, "max": mx, "size": sz, "sample_loc": items[0]["loc"]}

summary = {}
for k, items in groups.items():
    if k in ("DeLorean", "Aircraft"):
        summary[k] = union_box(items)
        # Also print top 3 largest parts for orientation/door reference
        by_vol = sorted(items, key=lambda x: x["size"][0]*x["size"][1]*x["size"][2], reverse=True)
        summary[k + "_top3"] = by_vol[:3]
    else:
        summary[k] = items

out_path = r"F:\JAWP\JAW_UE\RawAssets\bounds_report.json"
with open(out_path, "w") as f:
    json.dump(summary, f, indent=2)
unreal.log("[JAWS_BOUNDS] " + json.dumps(summary))
