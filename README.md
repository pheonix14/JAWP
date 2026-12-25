# JAWP - Unified JAW Workspace

All JAW projects, sources, resources, toolchains, and assets live under `F:\JAWP`.

| Subproject | Path | Purpose |
|---|---|---|
| `JAWcore` | `F:\JAWP\JAWcore` | Native Windows C++17 DirectML body, hand, pinch, mic, and room-plane tracker (GitHub repo: `pheonix14/JAWcore`) |
| `oregion2` | `F:\JAWP\oregion2` | Standalone Unreal Engine 5.8 Vision Pro x Quest Spatial XR Home (`Oregion2.uproject`, live passthrough/skins/Hide Cam) |
| `JAW_UE` | `F:\JAWP\JAW_UE` | Unreal Engine 5.8 South Iceland world (`JAW.uproject`), Dream Glass & Cedar House, DeLorean DMC-12, Ferrari Daytona SP3, Kara avatar, Quest-style Fresnel materials |
| `JAWS_server` | `F:\JAWP\JAWS_server` | Native Windows C++17 central relay server + `JAWS OREGION` sensor-fusion and concentric room-plane zone engine |
| `JAW_phone` | `F:\JAWP\JAW_phone` | Android thin-client AR/VR headset (`jaw_cam_client`) + local NDK toolchain |
| `grape-of-apple` | `F:\JAWP\grape-of-apple` | Grape OS backend & media library (`pheonix14/grape-of-apple`; moved off Desktop, read by `oregion2_service.py`) |
| `jawssources` | `F:\JAWP\jawssources` | Source 3D GLB assets (DeLorean, Kara, Aircraft — kept locally outside git due to >100 MB raw archives) |

## Companion Repositories & Tools
- **JAWP (UE 5.8 + OREGION 2 + JAWS_server + JAW_phone)**: `https://github.com/pheonix14/JAWP`
- **JAWcore (C++17 DirectML Tracker)**: `https://github.com/pheonix14/JAWcore`
- **Grape OS**: `https://github.com/pheonix14/grape-of-apple`
- **Blender 5.3.1**: `F:\Tools\Blender\blender-5.3.1-windows-x64\blender.exe` (Rigify, FBX, glTF 2.0, BVH, and official Blender Lab MCP add-on pre-enabled)

## Room-Plane Concentric Zone Model (`JAWS OREGION`)
The physical room is treated as a calibrated 2D plane `(room_lat_m, room_depth_m)` centered at `(0, 0)`:
- **IDLE (Center Ring)**: `r < 0.25 m` -> stationary (`0.0 m/s`), zero drift (ZUPT locked).
- **WALK Zone Ring**: `0.25 m <= r < 0.65 m` -> automatic smooth walk (`0.7 .. 1.8 m/s`) along your radial offset direction.
- **RUN Zone Ring**: `0.65 m <= r < 1.15 m` -> automatic smooth run (`2.0 .. 4.2 m/s`) along your radial offset direction.
- **EDGE Ring (Safety Warning)**: `r >= 1.15 m` -> clamps speed at max run and lights the outer safety boundary ring so you know you are near the edge of your physical room.

Hysteresis (`0.05 m`) prevents fluttering when standing right on a ring boundary. Recalibrating in `JAWcore` (or pressing recenter on the headset) resets the room-plane center `(0, 0)`.

## Wire Ports (Local / LAN)
- `TCP :11237`: Phone -> `JAWcore` `JCMP` camera frames; `JAWcore` -> Phone `JAWM` 21-joint Quest-style hands + analog pinch ring.
- `UDP :11238`: Phone -> `JAWS_server` `JIMU` (all sensors) / legacy `JGYR`.
- `TCP :11239`: Phone -> `JAWS_server` control (`START_JAW`).
- `TCP :11240`: `JAWS_server` -> Phone `JFRM` live UE 5.8 viewport stream.
- `UDP :11242`: `JAWS_server` -> UE 5.8 `JORG` (68B fused room-plane zones + position + stabilized `0.33x` look).
- `UDP :11243`: `JAWcore` -> `JAWS_server` `JBDY` (44B laptop room-body coordinates).
