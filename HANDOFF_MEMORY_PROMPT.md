# Handoff & Memory Prompts for Claude (Free Tier) and Codex

Both **Claude Desktop** (`jawp-files` filesystem MCP pointing to `F:\JAWP` + `blender-mcp` extension; **restart Claude Desktop once** to activate `jawp-files`) and **Codex Desktop** (`[projects.'f:\jawp']` trusted in `~/.codex/config.toml`) are configured to read `F:\JAWP`.

- **Claude auto-read / reference file**: `F:\JAWP\CLAUDE.md`
- **Codex auto-read file**: `F:\JAWP\AGENTS.md`

---

## 1. Memory Prompt for Claude (Copy & Paste in a New Chat — Free-Tier Optimized)

```text
You are continuing work on JAWP / OREGION 2 at F:\JAWP (Windows 11, PowerShell 5.1, use ; not &&).
I am on Claude Free, so keep replies concise and read ONLY the exact file I ask for—never scan build/, Intermediate/, DerivedDataCache/, Saved/, toolchains/, third_party/, or jawssources/. Read F:\JAWP\CLAUDE.md first if you have filesystem MCP (jawp-files), otherwise ask me to paste the 1 file we are editing.

Current Workspace State (2026-12-25):
- Desktop now holds shortcuts only: JAWP.lnk, OREGION2.lnk, grape-of-apple.lnk, Blender 5.3.lnk. Moved grape-of-apple to F:\JAWP\grape-of-apple and updated oregion2_service.py MEDIA_DIRS.
- JAWcore (F:\JAWP\JAWcore, repo pheonix14/JAWcore): Added Hide Cam checkbox (hides raw RGB preview while keeping 2D skeleton/hands/radar), OREGION 1 / OREGION 2 launcher selector, and widened side panel to 356px. Rebuilt & passing 18/18 jaw_tests + ONNX DirectML self-test.
- oregion2 (F:\JAWP\oregion2, repo pheonix14/JAWP): Fixed JAWH UDP parsing bug in Content/Python/init_unreal.py (magic 0x4A415748 LE=b"HWAJ", landmarks start at byte 32 not 28). Added H key (Hide Camera), S key (Apple Vision Pro-inspired Environment Skins: PASSTHROUGH, GLASS_DARK, AURORA, ICELAND_MIST, WARM_CEDAR), and settings.json sync with server/oregion2_service.py (:11245).
- Blender 5.3.1 installed at F:\Tools\Blender\blender-5.3.1-windows-x64\blender.exe (BLENDER_PATH & PATH set; Rigify, FBX, glTF 2.0, BVH, and official Blender Lab MCP add-on enabled; keep installs off C:\ which only has ~5.6 GB free).

Verify commands:
$env:PATH="E:\toolchains\llvm-mingw\bin;$env:PATH"; cmake --build F:\JAWP\JAWcore\build --target jaw jaw_tests jaw_bench
F:\JAWP\JAWcore\build\jaw_tests.exe
F:\JAWP\JAWS_server\test_oregion.exe
python F:\JAWP\oregion2\scripts\test_oregion2.py

Rules: never output .env secrets, always use keyword args on unreal.Rotator(roll=..., pitch=..., yaw=...). Ask what update I want to build next.
```

---

## 2. Startup Prompt for Codex (Open `F:\JAWP` as Project Folder)

```text
Read F:\JAWP\AGENTS.md and continue on JAWP / OREGION 2 from the current workspace state. Never scan Intermediate/, DerivedDataCache/, Saved/, build/, toolchains/, or jawssources/. Keep installs off C:\. Verify affected tests before finishing.
```

---

## 3. Using Blender MCP + Rigging for Unreal Engine 5.8
1. Open **Blender 5.3** from the Desktop shortcut (`Blender 5.3.lnk`). The MCP add-on (`bl_ext.user_default.mcp`) auto-starts on `localhost:9876`.
2. In Claude Desktop, `ant.dir.gh.blender.blender-mcp` is already enabled.
3. `Rigify`, `FBX`, `glTF 2.0`, and `BVH` are already enabled (`Add -> Armature -> Human (Meta-Rig)` -> `Generate Rig`, then export FBX/GLB into `F:\JAWP\oregion2\Content_Src` or `F:\JAWP\JAW_UE\RawAssets`).
