# JAW / JAWS / JAWcore Architecture, Animations & Engineering Roadmap

Date: 2026-12-20
Ecosystem: **JAWcore** (PC C++17 GPU Tracker) + **JAWS** (Just A World Server C++17) + **JAW** (UE 5.8 South Iceland World) + **JAWcore World** (Android Thin-Client AR/VR Headset)

## 1. Verified System Topology & Wire Protocols

```mermaid
flowchart LR
    Phone["Android Headset (JAWcoreCam.apk)\nZero ML | Landscape | Auto-Start | No Top Bar"]
    JAWS["JAWS Central Server (jaws_server.exe)\nStatic C++17 | 795 KB"]
    JAWcore["JAWcore Desktop (jaw.exe)\nDirectML GPU RTMO-s + Hand/Pinch"]
    UE5["Unreal Engine 5.8 (JAW / SouthIceland.umap)\ninit_unreal.py Live Controller"]

    Phone -->|"TCP :11237 JCMP JPEG (upright landscape)"| JAWcore
    JAWcore -->|"TCP :11237 JAWQ 24B (pinch + 2 dots/hand)"| Phone
    Phone -->|"TCP :11239 START_JAW"| JAWS
    Phone -->|"UDP :11238 JGYR 12B (abs yaw/pitch + pinch + gear)"| JAWS
    JAWS -->|"UDP 127.0.0.1:11242 JGYR relay (no mouse hijack)"| UE5
    JAWcore -->|"UDP 127.0.0.1:11236 JAW2 + JAWH"| UE5
    UE5 -->|"PrintWindow(2) borderless 960x540"| JAWS
    JAWS -->|"TCP :11240 JFRM JPEG stream"| Phone
```

| Protocol | Port | Direction | Payload & Purpose |
|---|---|---|---|
| `JCMP` | TCP `:11237` | Phone -> `JAWcore` | `'J','C','M','P'` + `uint32 len` + upright landscape JPEG (fixed LE byte-compare bug) |
| `JAWQ` | TCP `:11237` | `JAWcore` -> Phone | 24 bytes: L/R pinch flags, strength, depth, yaw, `hand_flags`, L/R `(index_tip, thumb_tip)` `0..255` (2 dots/hand) |
| `START_JAW` | TCP `:11239` | Phone -> `JAWS` | Launches `jaw.exe --auto-start` and `UnrealEditor.exe "F:\UE_Projects\JAW\JAW.uproject"` (blocking accepted socket fix) |
| `JGYR` | UDP `:11238` -> `:11242` | Phone -> `JAWS` -> UE 5.8 | 12 bytes: **absolute** centered `yaw_x10`, `pitch_x10`, `flags` (head-on, pinch, car, gear up/dn), steer, throttle, gear. Zero `SendInput` mouse hijacking |
| `JFRM` | TCP `:11240` | `JAWS` -> Phone | `'J','F','R','M'` + `uint32 len` + WIC-encoded 960x540 JPEG of UE 5.8 viewport (`PrintWindow` flag 2, crops Editor toolbar) |
| `JAW2` + `JAWH` | UDP `:11236` | `JAWcore` -> UE 5.8 | 15 solved body bones + depth/yaw + 21-landmark hand joints + pinch state + mic speaking level |

## 2. Current Build Reality vs Production Target

### Working & Verified Right Now (No MSVC Required)
- **`JAWcore` (`C:\Users\Roset\Desktop\JAW\build\jaw.exe`)**: DirectML GPU single-stage **`RTMO-s`** body tracker (works headless) + MediaPipe palm/hand pinch-only detector + One-Euro stabilization + mic speaking envelope + `JAWS TEST RUNNER` button + `Run->Enter` cadence trigger + `15/15` unit tests passing + `SELF-TEST PASS` on all 5 ONNX models.
- **`JAWS` (`F:\JAWS_server\jaws_server.exe`, 795 KB static)**: Singleton mutex, zero `libc++.dll`/`libunwind.dll`, handles `:11239` remote launch, `:11238 -> :11242` UDP gyro relay, and `:11240` `JFRM` DX12 viewport stream.
- **`JAWcore World` (`F:\JAW_phone\jaw_cam_client\build\JAWcoreCam.apk`, 205 KB)**: Auto-starts immediately on launch, zero top bar by default (double-tap toggles settings), `1x1` `alpha=0` hidden Camera2 anchor (no square camera box), dynamic `JPEG_ORIENTATION` upright landscape capture, 51 Hz `Game Rotation Vector` absolute gyro, **only 2 dots per hand** (`L` cyan, `R` green, gold+line on pinch), `COCKPIT` HUD with steering wheel/H-pattern shifter/speedometer.
- **`JAW` (`F:\UE_Projects\JAW\`)**:
  - Terrain `Y`-unflipped to match metadata (`trace(sx,+sy)=8978.3`), `r.AllowStaticLighting=False`, `r.GenerateMeshDistanceFields=True`, `MOVABLE` sun & skylight (zero red lighting/Lumen warnings).
  - Real imported AAA GLBs: **DeLorean DMC-12** (43 parts, 1:1 scale, Time Circuits, Plutonium gauges, glowing door red dot, glowing steering beacon), **Kara** (14 `SkeletalMesh` parts, 66 Mixamo bones incl. all 30 finger bones + `Kara_Anim`), **Aircraft** (24 parts grounded on ridge), **Ferrari Daytona SP3** (importing from `Downloads`), **Dream Glass & Cedar House** (walk-in floor, hearth/lights, stairs, rooftop deck, glowing door/window beacons), **Scenic Volcanic Road**, 3 PBR textures, 5 physics apples.
  - **`Content\Python\init_unreal.py`**: Slate post-tick live controller supporting grounded walking + gravity + `Space` jump, smooth 1.25s `E`/pinch enter/exit DeLorean animation, visible L/R cockpit hands gripping wheel & reaching to gear shifter on shift, 5-speed+R driving (`W/S/A/D`, `G`/`LeftShift`, `B`/`LeftControl`), `Kara_Anim` playback, `F11` Immersive Game View, and zero-mouse-hijack absolute phone gyro.

### Honest Engineering Bottlenecks & Next Upgrade Paths
1. **True Standalone `-game` `.exe` + Native C++ UE 5.8 Gameplay/Vehicle Physics**:
   - Currently blocked because **Visual Studio 2022 Build Tools (MSVC)** is not installed (`C:` has ~18 GB free, `F:` has ~147 GB free).
   - **Most effective fix**: Install VS 2022 Build Tools (`Desktop development with C++` + Win11 SDK) onto **`F:\BuildTools`** (~6 GB, zero impact on `C:`), then port `init_unreal.py` into a compiled C++ `JAW` UE 5.8 module:
     - `AJAWKaraCharacter` (`ACharacter` + `SetLeaderPoseComponent` uniting `Object_7..20` + `UAnimInstance` blendspace Idle/Walk/Run/Jump/Climb/Seated + real-time 30-finger `JAWH` hand pose modification).
     - `AJAWDeLorean` & `AJAWFerrari` (`AWheeledVehiclePawn` via `ChaosVehiclesPlugin` — real tire friction, suspension compression, drift, gullwing door bone/pivot hinge animation, interactive steering wheel mesh, gear shifter mesh).
     - `UJAWSNetworkComponent` (native `FUdpSocketBuilder` reading `:11236` & `:11242` inside `-game` and packaged builds).
2. **Kara Inside `JAWcore` Desktop (`viewport3d.cpp`)**:
   - `jaw.exe` uses a lightweight native Win32 software Z-buffer with no glTF loader.
   - **Most effective fix**: Run a one-time offline Python script using `trimesh`/`pygltflib` to decimate Kara (`~6-8k` tris) into a compact static binary mesh + bone weights file (`assets/kara.jawmesh`), skinned by `BoneSolver`'s 15 bone quaternions directly inside `viewport3d.cpp` — keeps `jaw.exe` 100% dependency-free, instant startup, and matches Kara visually on both PC and UE 5.8.
3. **Why Phone Looks Gray When No Stream/Hands Are Active**:
   - The phone APK is a pure thin-client display. When `JAWS` isn't focused on the UE 5.8 viewport (or UE is compiling shaders / closed), `JFRM` sends the dark gray Editor/desktop window, and `JAWQ` hides the 2 hand dots whenever `hand_flags == 0`.
   - **Fix**: Keep UE 5.8 viewport in Immersive Game View (`F11`) and have `jaws_server.cpp` show a clean "WAITING FOR UE 5.8 RENDER" status frame instead of capturing random desktop/terminal windows when UE isn't open.
4. **Animation Architecture Plan (Kara + Vehicles + House)**:
   - **Kara**: `Object_7` (leader mesh) + `Object_8..20` (`SetLeaderPoseComponent`) -> 1D Locomotion BlendSpace (`Idle -> Walk -> Run`, plus `Jump`/`Climb`) -> Upper-Body Layered Blend (`mixamorig_Spine1+` from `JAW2`) -> Hand/Finger Additive Layer (`mixamorig_*Thumb/Index/Middle/Ring/Pinky 1..3` from `JAWH` 21-point landmarks!).
   - **DeLorean vs Ferrari Race**: Spawn both side-by-side on `DREAM_ScenicRoad` (extend road into a 2 km closed coastal South Iceland loop with guardrails, checkpoints, start/finish arch, and split-time HUD); `E`/pinch selects whichever car's glowing door dot you reach.
   - **Dream House Interactions**: Separate `DREAM_DoorPanel` & `DREAM_WindowPanel` meshes with hinge pivots; `E`/pinch near `DREAM_DoorGlow` or `DREAM_WinGlow` smoothly lerps rotation `0 <-> 95 deg` with collision toggled open.
5. **Stream Latency & Visual Quality (Next Level)**:
   - Current: GDI `PrintWindow` + CPU WIC JPEG at `960x540` (~20-25 FPS).
   - Upgrade path: **DXGI Desktop Duplication / WGC (`Windows.Graphics.Capture`)** + **NVENC H.264 on RTX 4070** -> Android `MediaCodec` hardware decode (`1280x720 @ 60 FPS`, `<25 ms` glass-to-glass, sharp textures even in motion!).
