# OREGION 2 (Standalone Unreal Engine 5.8 Project)

Separate Unreal Engine 5.8 Spatial XR Home project combining Meta Quest Horizon OS curved dock + multi-window ergonomics and Apple Vision Pro visionOS frosted glass aesthetics with every Grape OS feature, real `MediaPlayer` cinema video playback, headless EN/HI voice captions, and live `JAWS OREGION` tracking + Ring Manager floor rings.

This project (`F:\JAWP\oregion2\Oregion2.uproject`) is completely separate from `F:\JAWP\JAW_UE\JAW.uproject` (South Iceland world).

## Structure

- `Oregion2.uproject` - Standalone UE 5.8 project (no uncompiled C++ module, opens immediately without MSVC prompt).
- `Config/DefaultEngine.ini`, `Config/DefaultGame.ini` - Boots straight into `/Game/Oregion2/Maps/Oregion2Home` (DX12, Lumen GI, smooth motion-blur-free XR profile).
- `Scripts/build_oregion2_home.py` - Builds the Spatial Home level, reflective studio floor, architectural horizon monoliths, 3-panel curved frosted-glass window arc, curved dock, 4 room-boundary floor rings, custom Fresnel materials, and `MP_Oregion2Demo` / `FMS_Oregion2Demo` / `MT_Oregion2Demo` media assets.
- `Content/Python/init_unreal.py` - Auto-loaded live controller (`WASD`, `Space`, `Tab`, `1..9`, `P` video play/pause, `V` EN/HI headless voice caption, `R` recenter arc, `Esc` hide), live `JORG` head-look + Ring Manager floor-ring scaling, and async `:11245` Grape OS feed.
- `server/oregion2_service.py` - Local HTTP/JSON + HTTP 206 Range media streaming backend (port `11245`) for all Grape OS apps (Apps, Video, Music, Map, Travel Reports, AI Voice, Messages, News/Alerts, Settings, Identity/Gold Rewards).
- `media/oregion2_demo.mp4` - Original sample XR cinema video played by UE 5.8 `MediaPlayer`.
- `META_QUEST_VS_OREGION2.md` - Honest field-by-field comparison vs real Meta Quest 3 (Horizon OS) and Apple Vision Pro (visionOS).
- `scripts/start_oregion2.ps1` - Launches `jaws_server.exe`, `oregion2_service.py`, `jaw.exe`, and `Oregion2.uproject`.
- `scripts/test_oregion2.py` - Automated verification suite.

## Controls

- `WASD` / `Space`: Move and jump inside the Spatial Home
- `Tab`: Show / hide curved dock and glass windows
- `1..9`: Switch center window (`1:Apps`, `2:Video`, `3:Music`, `4:Map`, `5:Travel`, `6:AI`, `7:Messages`, `8:Settings`, `9:Identity`)
- `P`: Play / pause `oregion2_demo.mp4` via UE 5.8 `MediaPlayer`
- `V`: Trigger headless EN/HI voice caption (pure translucent graffiti text, no modal)
- `R`: Recenter curved window arc in front of your current gaze
- `Esc`: Hide active center window

## Quick Start

```powershell
powershell -ExecutionPolicy Bypass -File "F:\JAWP\oregion2\scripts\start_oregion2.ps1"
```
