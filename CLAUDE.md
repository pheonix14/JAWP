# CLAUDE.md — JAWP Workspace (Compact for Free / Non-Pro Tier)

Root: `F:\JAWP` (Desktop shortcuts only: `JAWP.lnk`, `OREGION2.lnk`, `grape-of-apple.lnk`, `Blender 5.3.lnk`).
Never scan `build/`, `Intermediate/`, `DerivedDataCache/`, `Saved/`, `toolchains/`, `third_party/`, or `jawssources/` unless asked — read only the specific file needed to save context/message quota.

## Subprojects & GitHub Repos
- `JAWcore/` -> `https://github.com/pheonix14/JAWcore` (C++17 DirectML tracker, `jaw.exe`, release `v2.3.0`)
- `oregion2/` + `JAW_UE/` + `JAWS_server/` + `JAW_phone/` -> `https://github.com/pheonix14/JAWP`
  - `oregion2/`: Standalone UE 5.8 Vision Pro x Quest Spatial XR Home (`Oregion2.uproject`, Blueprint/Python only)
  - `JAW_UE/`: Separate UE 5.8 South Iceland world (`JAW.uproject`)
  - `JAWS_server/`: C++17 sensor-fusion relay (`jaws_server.exe`, `jaws_oregion.hpp`, `test_oregion.exe`)
  - `JAW_phone/`: Android thin-client camera/IMU app (`jaw_cam_client`) + local NDK
- `grape-of-apple/` -> `https://github.com/pheonix14/grape-of-apple` (moved off Desktop; media used by `oregion2_service.py`; `.env` stays local-only)
- `jawssources/` -> local raw GLB/ZIP assets (excluded from git due to >100 MB archives)

## Tools & Drives
- Keep installs off `C:\` (~5.6 GB free). `F:\` has ~147 GB free.
- UE 5.8: `E:\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe`
- Compiler: `E:\toolchains\llvm-mingw\bin\clang++.exe` (MinGW Makefiles)
- Portable Blender 5.3.1: `F:\Tools\Blender\blender-5.3.1-windows-x64\blender.exe` (`BLENDER_PATH` & `PATH` set; `mcp` add-on `bl_ext.user_default.mcp`, `rigify`, `io_scene_fbx`, `io_scene_gltf2`, `io_anim_bvh`, `use_online_access=True` all enabled)

## Ports
- `TCP :11237` — Phone -> JAWcore `JCMP`; JAWcore -> Phone `JAWM` hands
- `UDP :11236` — JAWcore -> UE 5.8 `JAW2` (`0x4A415732`) + `JAWH` (`0x4A415748`, LE bytes `b"HWAJ"`, landmarks start at byte `32`)
- `UDP :11238` — Phone -> JAWS_server `JIMU`
- `TCP :11239` / `:11240` — JAWS_server control / `JFRM` stream
- `UDP :11242` — JAWS_server -> UE 5.8 `JORG` (68B fused state + Ring Manager scale)
- `UDP :11243` — JAWcore -> JAWS_server `JBDY`
- `HTTP :11245` — `oregion2/server/oregion2_service.py` (Grape OS API + HTTP 206 media from `oregion2/media` and `grape-of-apple/static/media`)

## Key Files
- `JAWcore/src/app/main_win32.cpp` — Win32 UI (`Hide Cam`, `OREGION 1`/`OREGION 2` selector, Ring Manager, `SCAN ROOM`)
- `JAWcore/src/app/renderer_gdi.cpp` — 2D skeleton pane (hides raw RGB when `Hide Cam` is checked) + radar
- `JAWcore/src/core/udp_protocol.hpp` — Packed binary structs (`JAW1`, `JAW2`, `JAWH`)
- `oregion2/Content/Python/init_unreal.py` — UE 5.8 runtime (`H`=Hide Cam, `S`=Skin cycle, `Tab`=UI, `V`=Voice, `JORG` + `JAWH` offset `32`, `settings.json` sync)
- `oregion2/server/oregion2_service.py` — Local JSON + Range media backend (`:11245`)
- `oregion2/scripts/start_oregion2.ps1` — Full stack launcher
- `oregion2/ENVIRONMENT_SKINS_RESEARCH.md` — Apple Vision Pro Environments/Glass/Widgets vs OREGION 2 skins

## Build & Verify (Windows PowerShell 5.1 — no `&&`)
```powershell
$env:PATH = "E:\toolchains\llvm-mingw\bin;$env:PATH"
cmake --build "F:\JAWP\JAWcore\build" --target jaw jaw_tests jaw_bench
& "F:\JAWP\JAWcore\build\jaw_tests.exe"
& "F:\JAWP\JAWS_server\test_oregion.exe"
python "F:\JAWP\oregion2\scripts\test_oregion2.py"
```

## Rules
- Never expose `.env` values, `gh` tokens, or keys.
- Keep responses brief and single-file targeted (free-tier quota friendly).
- Always use explicit keyword args on `unreal.Rotator(roll=..., pitch=..., yaw=...)`.
- No unrequested edits to `JAW_UE` when working on `oregion2`.
