# JAW - South Iceland (Unreal Engine 5.8)

Project path: `F:\UE_Projects\JAW\JAW.uproject`
Engine: Unreal Engine `5.8` (`E:\UE_5.8`)
Build mode: Blueprint-ready right now (no Visual Studio Build Tools required to open, build the terrain, or run PIE). C++ `JAWLiveLink` plugin compilation requires Visual Studio 2022 (`17.14`) Build Tools (`C:\Users\Roset\Desktop\JAW\scripts\install-vs-buildtools.ps1`, elevated).

## Map Design: Full South Iceland
Generated at `1009x1009` 16-bit heightmap (`F:\UE_Projects\JAW\RawAssets\SouthIceland_Height_1009.r16` + `.png`) with 4 biome weightmaps:
1. **North Ridge (`GlacierIce`)** - Towering Vatnajokull/Myrdalsjokull-inspired snow and glacier peaks.
2. **Escarpment (`BasaltRock`)** - Steep dark volcanic cliffs framing a north-to-south waterfall/glacial gorge.
3. **Highland & Sandur Plain (`MossLava`)** - Olive Icelandic moss over undulating volcanic lava fields.
4. **Coast & Sea Stacks (`BlackSand`)** - Reynisfjara-inspired black volcanic sand beach dropping into the North Atlantic with 3 volcanic sea stacks.
5. **Apple-Grab Clearing** - Flattened plateau overlooking both the glacier cliffs and sea, seeded with 5 physics-simulated grabbable apple placeholders (`JAW_Apple_1..5`).

## Open & Build the Map in UE 5.8
1. Open `F:\UE_Projects\JAW\JAW.uproject` in Unreal Engine 5.8.
2. Run **Tools -> Execute Python Script** -> `F:\UE_Projects\JAW\Scripts\build_south_iceland.py` to generate `/Game/Maps/SouthIceland` (lighting, low Arctic sun, volumetric clouds, fog, ocean plane, PlayerStart, and 5 physics apples).
3. Switch to **Landscape Mode -> Manage -> New -> Import From File**:
   - Heightmap: `F:\UE_Projects\JAW\RawAssets\SouthIceland_Height_1009.r16` (1009x1009, recommended Scale `X=100, Y=100, Z=140`).
   - Paint/import the 4 biome weightmaps from `F:\UE_Projects\JAW\RawAssets\Weight_*.png`.
4. Replace `SouthIceland_Ocean_Ref` with a `WaterBodyOcean` actor (Water plugin is enabled).

## Live Body + Hand/Grab + Speaking Hook (`JAWcore v2`)
- **UDP `:11236`** receives `JawPosePacketV2` (`JAW2`) + `JawHandPacketV1` (`JAWH`) from `C:\Users\Roset\Desktop\JAW\build\jaw.exe`.
- **Phone Thin Client (`TCP :11237`)** streams JPEG frames from `JAWcoreCam.apk` (zero ML on phone; laptop DirectML GPU tracks fingers and pinch/grab).
- **Root Depth (`Depth F/B`) + Body Turning (`facing_yaw_deg`)** map straight onto the player rig; `speaking_level` drives jaw/mouth blendshape; `is_grabbing` attaches/detaches `JAW_Apple_*`.
