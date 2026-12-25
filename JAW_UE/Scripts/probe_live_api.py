import unreal, socket, sys
sub = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
unreal.log(f"[JAWS_API] get_cam={hasattr(sub,'get_level_viewport_camera_info')} set_cam={hasattr(sub,'set_level_viewport_camera_info')} tick={hasattr(unreal,'register_slate_post_tick_callback')} py={sys.version.split()[0]}")
# Also test exact DeLorean mesh bounds & find interior/seat height
for act in unreal.EditorLevelLibrary.get_all_level_actors():
    lbl = act.get_actor_label()
    if lbl in ("JAWS_DeLorean_DoorRedDot", "JAWS_DeLorean_1", "JAW_PlayerStart"):
        unreal.log(f"[JAWS_API] {lbl} loc={act.get_actor_location()} rot={act.get_actor_rotation()}")
