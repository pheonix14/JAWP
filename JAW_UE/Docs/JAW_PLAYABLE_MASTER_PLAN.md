# JAW Playable Avatar, Hand Rig, Drivable DeLorean & Gyro Headset Plan

Date: 2026-12-20
Status: Proposed (awaiting user approval before installing VS 2022 Build Tools and modifying C++ modules)

## Why It Feels Broken Right Now (Verified Evidence)
1. **Camera is low and floating with no gravity**: `JAW.uproject` has no custom `GameMode` or `Character` class, so Unreal Engine 5.8 spawns `DefaultPawn` (a floating sphere with no legs, no gravity, and a low eye point next to the DeLorean). That is why `WASD` flies through the air and looks up at the car door.
2. **`E` and real-time pinch do not enter the DeLorean**: There is no gameplay code or Blueprint attached to `JAWS_DeLorean_*` or `JAWS_DeLorean_DoorRedDot`. Pressing `E` currently just raises `DefaultPawn` vertically.
3. **Phone gyro uses mouse injection**: `jaws_server.cpp` currently converts `JGYR` packets into Windows `SendInput` mouse deltas because UE 5.8 has no UDP receiver running inside the game module yet.
4. **Kara is fragmented and T-posing**: `kara_-_detroit_become_human.glb` imported as 14 separate `SkeletalMesh` assets (`Object_7` through `Object_20`) sharing `Object_7_Skeleton` with **66 Mixamo bones** (including **all 30 finger bones**: `Thumb1..4`, `Index1..4`, `Middle1..4`, `Ring1..4`, `Pinky1..4` on both hands) plus `Kara_Anim`. They need to be combined under one `ACharacter` with `SetLeaderPoseComponent` so they move together as a single animated avatar.
5. **No MSVC compiler installed**: `vswhere.exe` and `cl.exe` are absent. Drive `C:` has `18.12 GB` free, `E:` has `104.53 GB` free, and `F:` has `147.67 GB` free.

## Available UE 5.8 Precompiled Plugins (Verified)
- `ChaosVehiclesPlugin`, `ControlRig`, `IKRig`, `LiveLink`, `EnhancedInput`, `OSC`, `PythonScriptPlugin`, `AnimationWarping`.

## Proposed Approaches

### Option A (Recommended): Native C++ UE 5.8 Gameplay Module (`F:\BuildTools` MSVC)
Install Visual Studio 2022 Build Tools (`Desktop development with C++` + Windows SDK) onto `F:\BuildTools` (~6 GB on `F:` so `C:` stays clean; requires one elevated UAC prompt), then convert `JAW` into a real C++ UE 5.8 project:
- **`AJAWGameMode`**: Spawns `AJAWKaraCharacter` on solid terrain with gravity enabled (no more floating).
- **`AJAWKaraCharacter` (`ACharacter`)**:
  - `CapsuleComponent` physics/gravity grounded on `SouthIceland_Terrain_LandAndMountains` (`half-height=88 cm`, eye height `~160 cm`).
  - Assembles all 14 Kara `SkeletalMesh` parts (`Object_7` leader + `Object_8..Object_20` via `SetLeaderPoseComponent`).
  - `SpringArmComponent` + `CameraComponent` for 3rd-person view behind Kara (and toggleable 1st-person headset view).
  - Full `WASD` movement, `Space` jump, `E` interact, ground-aligned walking/idle/jump locomotion.
  - **Live body + 30-finger hand animation**: `UJAWSNetworkComponent` reads `JAWcore` `UDP :11236` (`JAW2` body + `JAWH` 21-landmark hands) natively inside UE 5.8 and drives Kara's `mixamorig_*` shoulder, elbow, wrist, and all 5 finger curl/pinch chains in real time (zero latency, zero mouse hack).
- **`AJAWDeLorean` (Drivable Physics Pawn)**:
  - Anchors all 43 DeLorean meshes under a physics-simulated chassis with suspension/wheel spin + 5-speed + Reverse (`R/N/1/2/3/4/5`) torque curve and `G`/`LeftShift` gear up, `B`/`LeftControl` gear down, `W`/`S` throttle/brake, `A`/`D` steer.
  - **Enter / Exit Animation**: Pressing **`E`** or **real-time pinch near the glowing driver-door red dot** triggers a timed montage/sequence (door swings open -> Kara steps & rotates into driver seat -> camera smoothly blends from 3rd-person to cockpit seeing steering wheel, gear shifter, and windshield -> door closes). Pressing **`E`** or pinch exits back to 3rd person.
- **Native Phone Gyro Camera (Zero Mouse Hijacking)**:
  - `UJAWSNetworkComponent` binds `UDP :11238` (`JGYR`) directly inside UE 5.8 and rotates `CameraComponent` / `SpringArmComponent` relative yaw/pitch/roll from the phone's `Game Rotation Vector` sensor without ever calling `SendInput` or touching your Windows mouse cursor.
- **Android Headset Auto-Start & Fullscreen Zero-Bar Mode**:
  - Opening `JAWcore World` immediately starts live `JFRM` streaming + camera `JCMP` sending + `JGYR` gyro sending with **no top bar** (`GONE` by default; small invisible corner long-press or double-tap reveals settings only if needed) and **only 2 dots per hand** (pointer + pinch).
- **World Fixes**:
  - Re-ground floating `SouthIceland_BasaltPillar_*` actors, crop UE window title bar from `jaws_server.cpp` `JFRM` stream, and launch `jaw.exe --auto-start` from `jaws_server.cpp`.
- **Verification**: Automated UE 5.8 C++ functional tests (`AJAWKaraCharacter` grounded gravity drop, `E`/pinch enter-exit state machine, gear shift curve `R..5`, `JGYR`/`JAWH` packet decoder) + real live side-by-side PC & phone screenshots.

### Option B: Zero-MSVC Blueprint + OSC + Python Only
Keep no C++ compiler installed; use UE 5.8's built-in `OSC` + `ControlRig` + `Blueprints` to wire movement, camera, and simple door tween manually in Unreal Editor.
- Trade-off: Much harder to automate cleanly headless (complex Blueprint graphs & AnimBP nodes cannot be authored/verified reliably from text/Python alone), no native `JAW2`/`JAWH` binary UDP parser inside UE 5.8, and much more manual editor clicking for you.

### Option C: Do Only World/Phone Polish Now
Fix floating basalt pillars, crop UE title bar from `JFRM`, pass `--auto-start` to `jaw.exe`, and make the Android app auto-start with no top bar, deferring playable Kara/driving/animations.
- Trade-off: Fast, zero installs, does not solve floating `DefaultPawn`, `E`/pinch door entry, drivable car, or hand bone animation.

## Specification Summary (For Option A)
- **Inputs**: `WASD`, `Space`, `E`, `G`/`LeftShift`, `B`/`LeftControl`, `C`, `JAW2`/`JAWH` UDP `:11236`, `JGYR` UDP `:11238`, phone `JCMP` TCP `:11237`.
- **Outputs**: Live UE 5.8 `JFRM` borderless stream TCP `:11240`, `JAWQ` 2-dot hand coordinates TCP `:11237`.
- **Acceptance Criteria**:
  - [ ] Kara spawns grounded on `SouthIceland_Terrain` with all 14 parts united under one skeleton; eye height ~160 cm (never floating/under terrain).
  - [ ] `WASD` moves Kara on ground with gravity; `Space` jumps and lands back on ground.
  - [ ] Pressing `E` or pinching within interaction range of the DeLorean red dot plays enter transition, seats Kara in cockpit showing steering wheel + gear shifter, and enables `WASD` + gear shifting (`R/N/1/2/3/4/5`).
  - [ ] Phone gyroscope rotates the in-game headset camera directly inside UE 5.8 with zero Windows mouse movement (`SendInput` removed from `jaws_server.cpp`).
  - [ ] Detected hands animate Kara's arms and all 5 fingers on both hands via `mixamorig_*` bones.
  - [ ] Android app auto-starts streaming immediately on launch with zero top bar and only 2 dots per hand.
