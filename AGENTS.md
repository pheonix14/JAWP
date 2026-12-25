# AGENTS.md — JAWP Workspace (Codex & Multi-Agent Guide)

All JAW projects live under `F:\JAWP` (Desktop holds shortcuts only: `JAWP.lnk`, `OREGION2.lnk`, `grape-of-apple.lnk`, `Blender 5.3.lnk`).

## Layout & Repos
- `JAWcore/` -> `https://github.com/pheonix14/JAWcore` (Windows C++17 DirectML tracker, `jaw.exe`, `v2.3.0`)
- `oregion2/`, `JAW_UE/`, `JAWS_server/`, `JAW_phone/` -> `https://github.com/pheonix14/JAWP`
  - `oregion2/` — Standalone UE 5.8 Vision Pro x Quest Spatial XR Home (`Oregion2.uproject`, Blueprint/Python only)
  - `JAW_UE/` — Separate UE 5.8 South Iceland world (`JAW.uproject`)
  - `JAWS_server/` — C++17 sensor fusion relay (`jaws_server.exe`, `jaws_oregion.hpp`, `test_oregion.exe`)
  - `JAW_phone/` — Android thin-client camera/IMU app (`jaw_cam_client`) + local NDK
- `grape-of-apple/` -> `https://github.com/pheonix14/grape-of-apple` (moved off Desktop; `oregion2_service.py` reads `F:\JAWP\grape-of-apple\static\media`; `.env` is local-only)
- `jawssources/` — Raw local 3D GLB/ZIP models (>100 MB archives, excluded from git)

## Environment
- OS/Shell: Windows 11, Windows PowerShell 5.1 (use `;`, not `&&`).
- Drive space: `C:\` has ~5.6 GB free; keep installs/builds on `F:\` (~147 GB free).
- UE 5.8: `E:\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe`
- Compiler: `E:\toolchains\llvm-mingw\bin\clang++.exe` (MinGW Makefiles cached in `F:\JAWP\JAWcore\build`)
- Blender 5.3.1: `F:\Tools\Blender\blender-5.3.1-windows-x64\blender.exe` (`BLENDER_PATH` and `PATH` set; `bl_ext.user_default.mcp`, `rigify`, `io_scene_fbx`, `io_scene_gltf2`, `io_anim_bvh`, and `use_online_access=True` enabled)

## Wire Contracts
- `UDP :11236`: `JAW2` (`0x4A415732`) + `JAWH` (`0x4A415748` -> LE bytes `b"HWAJ"`, `landmarks_ue` starts at byte **32**).
- `TCP :11237`: Phone `JCMP` -> JAWcore -> Phone `JAWM`.
- `UDP :11238`: Phone `JIMU` -> `JAWS_server`.
- `TCP :11239` / `:11240`: `JAWS_server` control / `JFRM` stream.
- `UDP :11242`: `JORG` (68B) -> UE 5.8.
- `UDP :11243`: `JBDY` -> `JAWS_server`.
- `HTTP :11245`: `oregion2/server/oregion2_service.py`.

## Build & Tests
```powershell
$env:PATH = "E:\toolchains\llvm-mingw\bin;$env:PATH"
cmake --build "F:\JAWP\JAWcore\build" --target jaw jaw_tests jaw_bench
& "F:\JAWP\JAWcore\build\jaw_tests.exe"
& "F:\JAWP\JAWS_server\test_oregion.exe"
python "F:\JAWP\oregion2\scripts\test_oregion2.py"
```

## Notes & Guardrails
- `oregion2/Content/Python/init_unreal.py` supports `H` (Hide Camera), `S` (Environment Skins: `PASSTHROUGH`, `GLASS_DARK`, `AURORA`, `ICELAND_MIST`, `WARM_CEDAR`), `Tab` (UI toggle), `V` (voice caption), and syncs `hideCamera` / `activeSkin` from `oregion2/data/settings.json`.
- Always pass explicit keyword args to `unreal.Rotator(roll=..., pitch=..., yaw=...)`.
- Never commit or print `.env` values or API keys.
- Ignore `Intermediate/`, `DerivedDataCache/`, `Saved/`, `build/`, `third_party/`, `toolchains/`, `jawssources/` during broad searches.
