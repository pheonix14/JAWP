# Apple Vision Pro "Skins" Research vs OREGION 2

## What Apple Vision Pro (visionOS) Actually Has
Apple Vision Pro does **not** have a native global OS theme feature called "skins" (in everyday usage, "Vision Pro skins" refers to physical vinyl wraps/covers for the headset exterior). Inside visionOS itself, visual personalization uses four systems:

1. **Environments** — Immersive 3D backdrops (Yosemite, Mount Hood, Bora Bora, White Sands, Moon, plus personal 2D panoramas converted to spatial backdrops) controlled with the Digital Crown immersion dial to smoothly blend between real-world passthrough and full VR.
2. **Glass Material (System UI)** — Frosted translucent windows, docks, and bars that refract light, cast depth shadows, and adapt brightness/tint to room lighting.
3. **Spatial Widgets** — Persistent widgets anchored to walls/desks/rooms with adjustable frame thickness, materials, and colors (via WidgetKit / visionOS updates).
4. **Personas** — Scanned digital avatars with hair/skin/clothing and virtual glasses options (separate from window styling).

## How OREGION 2 Mirrors This (Software Parity)
In `F:\JAWP\oregion2\Content\Python\init_unreal.py` (synced with `F:\JAWP\oregion2\data\settings.json` `hideCamera` and `activeSkin`):

| Key / Setting | Behavior |
|---|---|
| `H` / `hideCamera: true` | Hides live webcam passthrough immediately (swaps `CamTex` back to fallback texture) so you never see yourself when you do not want to. |
| `S` / `activeSkin` | Cycles 5 Environment Skins: `PASSTHROUGH` (real room camera + auto luminance boost), `GLASS_DARK` (deep midnight slate), `AURORA` (cool cyan-indigo), `ICELAND_MIST` (soft glacier mist), `WARM_CEDAR` (warm amber-slate studio). |
| `Tab` | Shows/hides the floating Vision Pro window panels & dock. |
| `V` | Triggers headless EN/HI voice caption script. |

## Next Upgrades (Good Tasks for Claude / Codex)
1. Replace solid color tints with actual **360° equirectangular panorama/sky-dome Environments** (using Blender 5.3.1 in `F:\Tools\Blender` or UE 5.8 sky spheres).
2. Add an **immersion blend slider** (0% real room -> 100% virtual Environment) analogous to the Digital Crown dial.
3. Add **clickable 3D UI hit-testing** against the `OR2_HandDot_0` / `OR2_HandDot_1` pinch position (now that `JAWH` byte offset `32` and magic `0x4A415748` are fixed!).
