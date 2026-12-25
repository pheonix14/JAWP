# Meta Quest 3 (Horizon OS) vs Apple Vision Pro (visionOS) vs OREGION 2

Honest, field-by-field engineering comparison showing where **OREGION 2** matches commercial XR headsets in software/UX, where it is partial, and where dedicated headset hardware still wins.

Status legend:
- **MATCHED** - Implemented with comparable interaction model and behavior in software.
- **PARTIAL** - Working core behavior on phone + PC hardware, with lower fidelity than dedicated silicon/optics.
- **HW-LIMITED** - Physically impossible to match without dedicated IR cameras, pancake optics, binocular displays, or SLAM ASICs.

| Field | Meta Quest 3 (Horizon OS) | Apple Vision Pro (visionOS) | OREGION 2 (PC + Android Phone + UE 5.8) | Status |
|---|---|---|---|---|
| Windowing & Spatial Shell | Curved floating multi-window panels arranged around user | Frosted glass rounded windows, bottom grab bar, depth shadow, smooth spring motion | Curved arc frosted-glass windows in Android Canvas + UE 5.8 `M_Oregion2Glass`, close/minimize/recenter controls, smooth spring parallax | MATCHED |
| Bottom Dock / App Launcher | Persistent curved Horizon OS floating dock + universal app library | Floating pill launcher + grid of circular spatial icons with specular rim | Persistent curved translucent dock (11 icons) + full App Library launching XR apps and PC apps (`JAWcore`, `UE 5.8`, `Explorer`, `Notepad`, `Calc`) | MATCHED |
| Hand Rendering Style | Frosted Fresnel rim-glow 21-joint hands, fades smoothly on low confidence | Subtle hand occlusion over glass panels | 21-joint translucent frosted palm + two-pass Fresnel rim glow (`M_QuestHand` in UE 5.8 + Canvas shader pass on phone) with confidence fade-in/out | MATCHED |
| Pinch Gesture Mechanics | Analog pinch strength, shrinking ring/cursor, Schmitt hysteresis, debounce | Gaze-target + thumb-index indirect pinch click | Analog `grab_strength` (0..1), shrinking `PinchRing` + 360 deg progress arc, hysteresis (`0.44` engage / `0.66` release), `260ms` deliberate hold + cooldown | MATCHED |
| Gaze / Pointer Targeting | Ray pointer + hover glow | Eye-tracking focus highlight + pinch | Center head-tracked gaze reticle + index-tip hover cursor glow + touch fallback | PARTIAL |
| Voice Assistant & Captions | Meta AI voice prompt | Siri + floating dictations | Headless floating translucent graffiti captions (`V` / Mic, zero blocking modal), ElevenLabs `eleven_multilingual_v2` (EN/HI/29 langs) + Windows SAPI fallback | MATCHED |
| Media & Video Playback | Horizon TV / YouTube / local MP4 cinema mode | Apple TV / Spatial Cinema / curved dimmed environment | Native Android `VideoView` + UE 5.8 `MediaPlayer` streaming Range-capable HTTP 206 MP4 (`oregion2_demo.mp4` + local library) + Grape OS MP3 Music Hub with visualizer | MATCHED |
| Integrated World / Game Engine | OpenXR native games | RealityKit / Unity spatial scenes | Direct Unreal Engine 5.8 South Iceland world (`SouthIceland.umap`, Dream House, DeLorean, Kara, 246 exploration actors) live-synced via `JORG` + `JFRM` | MATCHED |
| Multi-Sensor Room Fusion | Inside-out 6DoF VIO SLAM (4 tracking cameras + IMU) | 12 cameras + LiDAR + TrueDepth + R1 chip | Phone 8-sensor IMU (`GAME_ROTATION_VECTOR` gimbal-lock-free, Gyro, LinAcc, Grav, Acc, Step, Mag) + gated GPS (`<=8m`) + laptop GPU RTMO-s body cam (`JBDY`) -> `JORG 68B` with ZUPT | PARTIAL |
| Room Boundary / Guardian | Drawn 3D Guardian grid wall when approaching edge | Soft passthrough fade when walking | Depth-based concentric rings (`SAFE` green close/normal, `WALK` cyan, `RUN` orange, `EDGE` red) with close-range physical guard so leaning close stays green | PARTIAL |
| Mixed-Reality Passthrough | Color stereo passthrough (~12 ms photon-to-photon via XR2 Gen 2) | Color stereo passthrough (~12 ms via R1) | Phone rear Camera2 live feed behind floating windows (`PASSTHROUGH` mode, monocular, ~45-80 ms) plus `WORLD` (UE 5.8) and `VOID` modes | PARTIAL |
| Tactical OS Apps (Grape OS) | Browser, Store, Social, Horizon Feed | Safari, Messages, Maps, Notes, Music | All Grape OS apps alive natively: Tactical Map (no API key), Travel Reports (South Iceland + India), Browse Hub (News/Music/Alerts), Messages, Compass, Virtual Keyboard, Settings/Control Center, Identity Portal, Gold Rewards | MATCHED |
| Stereoscopic Optics & Display | Dual 2064x2208 LCD, pancake lenses, hardware IPD wheel | Dual 3660x3200 micro-OLED, motorized IPD | Single landscape phone screen (`WORLD`/`PASSTHROUGH` fullscreen) + optional lensless Cardboard dual-eye split calibration (`STEREO` mode with software IPD/voff/vscale sliders) | HW-LIMITED |
| Refresh Rate & Latency | 90/120 Hz native on-headset render | 90/100 Hz native on-headset render | 60-90 Hz local phone UI + ~20-25 fps Wi-Fi JPEG world stream (`960x540` `JFRM` TCP `:11240`) + UE 5.8 smoothness CVars (`t.MaxFPS 90`) | HW-LIMITED |
| Eye Tracking | None on Quest 3 (Quest Pro has IR eye tracking) | IR eye cameras + LED ring (~1-2 deg accuracy) | Head-gaze reticle + hand pointer only (no IR eye cameras on phone) | HW-LIMITED |
| Weight & Cable-Free Compute | 515 g standalone Snapdragon XR2 Gen 2 | 600-650 g M2 + R1 + external battery pack | Phone visor + PC GPU offload over Wi-Fi (heavy DirectML + UE 5.8 compute runs off-head so phone stays light and cool) | PARTIAL |
| Developer Ecosystem Cost | $499 headset + Meta Store SDK | $3,499 headset + visionOS SDK | $0 extra hardware using existing laptop GPU + Android phone + UE 5.8 + open ONNX models | MATCHED |

## Honest Bottom Line

- **Interaction UX & Spatial OS parity:** OREGION 2 achieves strong software parity across floating frosted glass windows, curved dock navigation, frosted Fresnel hands, analog pinch rings with hysteresis, headless EN/HI voice captions, Range-streamed videos/music, live UE 5.8 world fusion, and the complete Grape OS suite.
- **Hardware delta:** Dedicated XR headsets retain a physical advantage in binocular pancake/micro-OLED optics, 6DoF inside-out camera SLAM, IR eye tracking, and 12 ms stereo passthrough. Offloading GPU AI and Unreal Engine 5.8 rendering to the PC keeps the phone lightweight while letting you run full AAA-class environments and custom spatial apps immediately.
