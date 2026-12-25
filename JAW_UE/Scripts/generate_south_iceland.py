"""Generate a high-quality 1009x1009 16-bit South Iceland terrain heightmap + 4 biome weightmaps + preview."""
import os
import numpy as np
from PIL import Image

OUT_DIR = r"F:\JAWP\JAW_UE\RawAssets"
os.makedirs(OUT_DIR, exist_ok=True)
N = 1009

def hash2(ix, iy, seed):
    # Proper 32-bit integer mix with unsigned wrap (no overflow ambiguity)
    h = (ix.astype(np.uint64) * np.uint64(374761393) +
         iy.astype(np.uint64) * np.uint64(668265263) +
         np.uint64(seed) * np.uint64(1442695041)) & np.uint64(0xFFFFFFFF)
    h = ((h ^ (h >> np.uint64(13))) * np.uint64(1274126177)) & np.uint64(0xFFFFFFFF)
    h = h ^ (h >> np.uint64(16))
    return (h.astype(np.float32) / 4294967295.0)

def perlin2d(x, y, seed):
    ix = np.floor(x).astype(np.int64)
    iy = np.floor(y).astype(np.int64)
    fx = x - ix
    fy = y - iy
    ux = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
    uy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)

    def grad(gx, gy, dx, dy):
        ang = hash2(gx, gy, seed) * (2.0 * np.pi)
        return np.cos(ang) * dx + np.sin(ang) * dy

    n00 = grad(ix, iy, fx, fy)
    n10 = grad(ix + 1, iy, fx - 1.0, fy)
    n01 = grad(ix, iy + 1, fx, fy - 1.0)
    n11 = grad(ix + 1, iy + 1, fx - 1.0, fy - 1.0)
    nx0 = n00 * (1.0 - ux) + n10 * ux
    nx1 = n01 * (1.0 - ux) + n11 * ux
    return nx0 * (1.0 - uy) + nx1 * uy

def fbm(x, y, octaves=6, seed=11):
    val = np.zeros_like(x, dtype=np.float32)
    amp = 0.5
    norm = 0.0
    rx, ry = x.copy(), y.copy()
    for i in range(octaves):
        val += amp * perlin2d(rx, ry, seed + i * 37)
        norm += amp
        # Rotate each octave by ~37 deg to eliminate axis-aligned grid artifacts
        nx = (rx * 1.60 - ry * 1.20)
        ny = (rx * 1.20 + ry * 1.60)
        rx, ry = nx, ny
        amp *= 0.5
    return val / max(1e-6, norm)

def ridged(x, y, octaves=5, seed=71):
    val = np.zeros_like(x, dtype=np.float32)
    amp = 0.55
    weight = np.ones_like(x, dtype=np.float32)
    norm = 0.0
    rx, ry = x.copy(), y.copy()
    for i in range(octaves):
        n = 1.0 - np.abs(perlin2d(rx, ry, seed + i * 29))
        n = n * n * weight
        weight = np.clip(n * 1.8, 0.2, 1.0)
        val += amp * n
        norm += amp
        nx = (rx * 1.68 - ry * 1.18)
        ny = (rx * 1.18 + ry * 1.68)
        rx, ry = nx, ny
        amp *= 0.5
    return val / max(1e-6, norm)

def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / np.maximum(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)

yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
u = xx / (N - 1)
v = yy / (N - 1)

# Domain warp for organic Icelandic geology (never grid-like!)
wx = fbm(u * 2.6, v * 2.6, 4, seed=101) * 0.10
wy = fbm(u * 2.6 + 5.2, v * 2.6 + 1.3, 4, seed=202) * 0.10
uw = u + wx
vw = v + wy

# South Iceland north-to-south layout
sea_level = 0.16
coast = 0.84 + 0.055 * fbm(u * 3.5, v * 2.0, 3, seed=17)
cliff = 0.44 + 0.075 * fbm(uw * 3.0, vw * 3.0, 4, seed=29)

plain_detail = fbm(uw * 6.0, vw * 6.0, 6, seed=41) * 0.065 + fbm(uw * 18.0, vw * 18.0, 3, seed=47) * 0.015
peaks = ridged(uw * 3.4, vw * 3.4, 5, seed=83)

# Start at coastal sandur plain rising north toward cliffs & glacier massif
land_mask = 1.0 - smoothstep(coast - 0.055, coast + 0.055, vw)
h = np.full((N, N), sea_level - 0.11, dtype=np.float32)
plain_h = sea_level + 0.025 + 0.065 * np.clip(0.5 + plain_detail * 7.0, 0.0, 1.0) + 0.04 * (1.0 - vw)
h = h * (1.0 - land_mask) + plain_h * land_mask

# Steep eroded basalt escarpment plateau (north of cliff)
plateau_mask = 1.0 - smoothstep(cliff - 0.075, cliff + 0.055, vw)
plateau_h = 0.16 + 0.14 * np.clip(0.5 + fbm(uw * 4.5, vw * 4.5, 5, seed=61), 0.0, 1.0)
h += plateau_mask * plateau_h

# Towering Vatnajokull / Myrdalsjokull glacier peaks (headroom preserved: max ~0.88, zero clipping!)
glacier_mask = 1.0 - smoothstep(0.02, 0.46, vw)
h += glacier_mask * (0.14 + 0.36 * peaks)

# Add West & East headland basalt ridges sweeping toward the sea (framing the bay)
headland_w = np.exp(-((u - 0.06) / 0.16) ** 2) * smoothstep(0.32, 0.72, v) * (1.0 - smoothstep(0.84, 0.96, v))
headland_e = np.exp(-((u - 0.94) / 0.16) ** 2) * smoothstep(0.36, 0.74, v) * (1.0 - smoothstep(0.83, 0.95, v))
h += (headland_w + headland_e) * (0.11 + 0.09 * peaks)

# Organic meandering glacial canyon & braided river outwash delta
river_cx = 0.48 + 0.08 * np.sin(vw * 6.5) + 0.055 * fbm(u * 2.5, v * 4.0, 3, seed=53)
rdist = np.abs(u - river_cx)
rwidth = 0.016 + 0.052 * smoothstep(0.30, 0.86, v)
canyon = (1.0 - smoothstep(rwidth * 0.25, rwidth * 1.9, rdist)) * smoothstep(0.14, 0.34, vw)
h -= canyon * (0.045 + 0.11 * plateau_mask)
# Carve subtle secondary braid on delta plain
braid_cx = river_cx + 0.045 * np.sin(vw * 13.0)
bdist = np.abs(u - braid_cx)
braid = (1.0 - smoothstep(0.008, 0.024, bdist)) * smoothstep(0.50, 0.85, vw) * land_mask
h -= braid * 0.022

# Jagged Reynisdrangar volcanic sea stacks
for sx, sy, sr, sh in [(0.14, 0.88, 0.032, 0.18), (0.18, 0.90, 0.022, 0.14), (0.83, 0.87, 0.036, 0.20)]:
    du = (u - sx) + wx * 0.08
    dv = (v - sy) + wy * 0.08
    d = np.sqrt(du * du + dv * dv)
    spike = np.clip(1.0 - d / sr, 0.0, 1.0) ** 2.2
    h += spike * sh * (0.65 + 0.7 * peaks)

# Flatten scenic coastal overlook + Apple-Grab clearing
su, sv = 0.56, 0.66
sd = np.sqrt((u - su) ** 2 + (v - sv) ** 2)
sb = 1.0 - smoothstep(0.025, 0.075, sd)
spawn_h = float(h[int(sv * (N - 1)), int(su * (N - 1))])
h = h * (1.0 - sb) + spawn_h * sb

# Normalize cleanly with headroom [0.02 .. 0.94] so no ridges clip flat
h_min, h_max = float(h.min()), float(h.max())
h = 0.02 + 0.92 * (h - h_min) / max(1e-6, h_max - h_min)
sea_norm = 0.02 + 0.92 * (sea_level - h_min) / max(1e-6, h_max - h_min)

# Slope + biome weightmaps
gy, gx = np.gradient(h)
slope = np.clip(np.sqrt(gx * gx + gy * gy) * 185.0, 0.0, 1.0)

w_ice = smoothstep(0.46, 0.64, h) * (1.0 - smoothstep(0.48, 0.82, slope))
w_sand = (1.0 - smoothstep(sea_norm + 0.005, sea_norm + 0.075, h)) * (1.0 - w_ice)
w_rock = np.clip(smoothstep(0.24, 0.56, slope) + 0.30 * (1.0 - w_ice) * smoothstep(0.32, 0.52, h), 0.0, 1.0)
w_moss = np.clip(1.0 - np.maximum.reduce([w_ice, w_sand, w_rock * 0.88]), 0.0, 1.0)
wsum = np.maximum(1e-5, w_ice + w_sand + w_rock + w_moss)
w_ice /= wsum; w_sand /= wsum; w_rock /= wsum; w_moss /= wsum

h16 = np.round(h * 65535.0).astype(np.uint16)
Image.fromarray(h16).save(os.path.join(OUT_DIR, "SouthIceland_Height_1009.png"))
h16.tofile(os.path.join(OUT_DIR, "SouthIceland_Height_1009.r16"))

for name, arr in [("BlackSand", w_sand), ("MossLava", w_moss), ("BasaltRock", w_rock), ("GlacierIce", w_ice)]:
    Image.fromarray(np.round(arr * 255.0).astype(np.uint8)).save(os.path.join(OUT_DIR, f"Weight_{name}_1009.png"))

# Hillshaded South Iceland preview
light = np.array([-0.55, -0.45, 0.70], dtype=np.float32)
light /= np.linalg.norm(light)
nx, ny, nz = -gx * 210.0, -gy * 210.0, np.ones_like(gx)
invn = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
shade = np.clip((nx * light[0] + ny * light[1] + nz * light[2]) * invn, 0.18, 1.0)

rgb = (w_sand[..., None] * np.array([0.11, 0.12, 0.14]) +
       w_moss[..., None] * np.array([0.31, 0.40, 0.21]) +
       w_rock[..., None] * np.array([0.19, 0.20, 0.24]) +
       w_ice[..., None]  * np.array([0.85, 0.91, 0.97]))
rgb *= shade[..., None]
water = h < sea_norm
rgb[water] = np.array([0.07, 0.18, 0.29]) * (0.65 + 0.35 * np.clip((h[water] / max(1e-5, sea_norm)), 0, 1))[..., None]
# Foam shoreline band
foam = np.exp(-((h - sea_norm) / 0.008) ** 2)
rgb = rgb * (1.0 - foam[..., None] * 0.45) + np.array([0.80, 0.88, 0.94]) * (foam[..., None] * 0.45)

Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8)).save(
    os.path.join(OUT_DIR, "SouthIceland_Preview.png")
)
print(f"Rebuilt South Iceland heightmap: min={h.min():.3f} max={h.max():.3f} sea={sea_norm:.3f} spawn={spawn_h:.3f}")
