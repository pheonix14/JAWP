import unreal
print("[PROBE] has Landscape:", hasattr(unreal, "Landscape"))
print("[PROBE] has LandscapeProxy:", hasattr(unreal, "LandscapeProxy"))
print("[PROBE] landscape methods:", [m for m in dir(unreal.Landscape) if "import" in m.lower() or "height" in m.lower()])
print("[PROBE] editor subsystem:", [m for m in dir(unreal.EditorLevelLibrary) if "landscape" in m.lower()])
print("[PROBE] waterbody:", hasattr(unreal, "WaterBodyOcean"), hasattr(unreal, "WaterBodyRiver"))
