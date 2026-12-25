"""Convert SouthIceland_Height_1009.r16 into modular UE 5.8 meshes (no waterfalls):
- SouthIceland_Terrain.obj (257x257 grid with biome material groups: BlackSand, MossLava, BasaltRock, GlacierIce)
- SouthIceland_RiverWater.obj (winding glacial river water ribbon)
- BasaltPillar.obj (hexagonal volcanic rock stack)
- SouthIceland_Meta.json (exact spawn height & world bounds)
"""
import json
import math
import os
import numpy as np
from PIL import Image

RAW_DIR = r"F:\JAWP\JAW_UE\RawAssets"
os.makedirs(RAW_DIR, exist_ok=True)

h_full = np.fromfile(os.path.join(RAW_DIR, "SouthIceland_Height_1009.r16"), dtype=np.uint16).reshape((1009, 1009)).astype(np.float32) / 65535.0
w_sand = np.array(Image.open(os.path.join(RAW_DIR, "Weight_BlackSand_1009.png")), dtype=np.float32) / 255.0
w_moss = np.array(Image.open(os.path.join(RAW_DIR, "Weight_MossLava_1009.png")), dtype=np.float32) / 255.0
w_rock = np.array(Image.open(os.path.join(RAW_DIR, "Weight_BasaltRock_1009.png")), dtype=np.float32) / 255.0
w_ice = np.array(Image.open(os.path.join(RAW_DIR, "Weight_GlacierIce_1009.png")), dtype=np.float32) / 255.0

# Downsample to 201x201 (~80k tris) for fast headless UE 5.8 import & smooth real-time FPS
STEP = 5
h = h_full[::STEP, ::STEP]
ws = w_sand[::STEP, ::STEP]
wm = w_moss[::STEP, ::STEP]
wr = w_rock[::STEP, ::STEP]
wi = w_ice[::STEP, ::STEP]
M = h.shape[0]

# World scale in UE centimeters: 1.6 km x 1.6 km, max height ~380 m
WORLD_SIZE_CM = 160000.0
HEIGHT_SCALE_CM = 38000.0
SEA_LEVEL_CM = 0.166 * HEIGHT_SCALE_CM

half = WORLD_SIZE_CM * 0.5
xs = np.linspace(-half, half, M)
ys = np.linspace(-half, half, M)

# Write terrain OBJ with 4 material groups
mtl_path = os.path.join(RAW_DIR, "SouthIceland_Terrain.mtl")
with open(mtl_path, "w") as f:
    f.write("newmtl BlackSand\nKd 0.08 0.085 0.10\n\n")
    f.write("newmtl MossLava\nKd 0.27 0.36 0.18\n\n")
    f.write("newmtl BasaltRock\nKd 0.16 0.17 0.21\n\n")
    f.write("newmtl GlacierIce\nKd 0.84 0.90 0.97\n\n")

# Compute smooth vertex normals
dz_dy, dz_dx = np.gradient(h * HEIGHT_SCALE_CM, WORLD_SIZE_CM / (M - 1))
nx = -dz_dx
ny = -dz_dy
nz = np.ones_like(nx)
inv_n = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
nx *= inv_n; ny *= inv_n; nz *= inv_n

dom = np.argmax(np.stack([ws, wm, wr, wi], axis=0), axis=0)
mat_names = ["BlackSand", "MossLava", "BasaltRock", "GlacierIce"]
buckets = [[], [], [], []]

for r in range(M - 1):
    for c in range(M - 1):
        v00 = r * M + c + 1
        v10 = r * M + (c + 1) + 1
        v01 = (r + 1) * M + c + 1
        v11 = (r + 1) * M + (c + 1) + 1
        m_id = int(dom[r, c])
        buckets[m_id].append((v00, v10, v01))
        buckets[m_id].append((v10, v11, v01))

obj_path = os.path.join(RAW_DIR, "SouthIceland_Terrain.obj")
with open(obj_path, "w") as f:
    f.write("mtllib SouthIceland_Terrain.mtl\n")
    for r in range(M):
        y = float(ys[r])
        for c in range(M):
            x = float(xs[c])
            z = float(h[r, c] * HEIGHT_SCALE_CM)
            f.write(f"v {x:.1f} {y:.1f} {z:.1f}\n")
    for r in range(M):
        for c in range(M):
            f.write(f"vn {nx[r,c]:.4f} {ny[r,c]:.4f} {nz[r,c]:.4f}\n")
    for m_id, tris in enumerate(buckets):
        if not tris:
            continue
        f.write(f"usemtl {mat_names[m_id]}\n")
        for a, b, cc in tris:
            f.write(f"f {a}//{a} {b}//{b} {cc}//{cc}\n")

# Build winding glacial river surface mesh matching river_cx in generate_south_iceland.py
riv_verts = []
riv_faces = []
R_SEGS = 90
for i in range(R_SEGS):
    t = i / (R_SEGS - 1)
    v = 0.20 + t * 0.72
    u_c = 0.48 + 0.08 * math.sin(v * 6.5)
    # Sample approximate terrain height beside river banks so river sits just inside valley
    ri = min(M - 1, int(v * (M - 1)))
    ci = min(M - 1, int(u_c * (M - 1)))
    z_bank = float(h[ri, ci] * HEIGHT_SCALE_CM)
    z_water = max(SEA_LEVEL_CM + 20.0, z_bank + 280.0)
    half_w = (0.020 + 0.048 * min(1.0, max(0.0, (v - 0.30) / 0.56))) * WORLD_SIZE_CM
    y = -half + v * WORLD_SIZE_CM
    xc = -half + u_c * WORLD_SIZE_CM
    riv_verts.append((xc - half_w, y, z_water))
    riv_verts.append((xc + half_w, y, z_water))
for i in range(R_SEGS - 1):
    a = i * 2 + 1
    riv_faces.append((a, a + 1, a + 2))
    riv_faces.append((a + 1, a + 3, a + 2))

riv_path = os.path.join(RAW_DIR, "SouthIceland_RiverWater.obj")
with open(riv_path, "w") as f:
    for vx, vy, vz in riv_verts:
        f.write(f"v {vx:.1f} {vy:.1f} {vz:.1f}\n")
    for a, b, c in riv_faces:
        f.write(f"f {a} {b} {c}\n")

# Build hexagonal basalt pillar cluster mesh
b_verts = []
b_faces = []
def add_hex(cx, cy, rad, height):
    base = len(b_verts) + 1
    for z in (0.0, height):
        for k in range(6):
            ang = k * (math.pi / 3.0)
            b_verts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad, z))
    top_c = len(b_verts) + 1
    b_verts.append((cx, cy, height + rad * 0.15))
    for k in range(6):
        kn = (k + 1) % 6
        b_faces.append((base + k, base + kn, base + 6 + k))
        b_faces.append((base + kn, base + 6 + kn, base + 6 + k))
        b_faces.append((top_c, base + 6 + k, base + 6 + kn))

add_hex(0, 0, 110, 420)
add_hex(160, 80, 95, 310)
add_hex(-150, 95, 90, 260)
add_hex(40, -170, 100, 350)
basalt_path = os.path.join(RAW_DIR, "BasaltPillar.obj")
with open(basalt_path, "w") as f:
    for vx, vy, vz in b_verts:
        f.write(f"v {vx:.1f} {vy:.1f} {vz:.1f}\n")
    for a, b, c in b_faces:
        f.write(f"f {a} {b} {c}\n")

# Save exact spawn coordinates (on flattened scenic overlook overlooking mountains & river)
su, sv = 0.56, 0.66
s_ri = int(sv * (M - 1))
s_ci = int(su * (M - 1))
spawn_x = float(xs[s_ci])
spawn_y = float(ys[s_ri])
spawn_z = float(h[s_ri, s_ci] * HEIGHT_SCALE_CM)

meta = {
    "world_size_cm": WORLD_SIZE_CM,
    "height_scale_cm": HEIGHT_SCALE_CM,
    "sea_level_cm": SEA_LEVEL_CM,
    "spawn_xyz": [spawn_x, spawn_y, spawn_z],
    "terrain_grid": M,
    "terrain_tris": sum(len(b) for b in buckets),
}
with open(os.path.join(RAW_DIR, "SouthIceland_Meta.json"), "w") as f:
    json.dump(meta, f, indent=2)

print(f"Exported terrain ({M}x{M}, {meta['terrain_tris']} tris), river, basalt pillars, and meta.")
print(f"Spawn point: ({spawn_x:.1f}, {spawn_y:.1f}, {spawn_z:.1f}) sea={SEA_LEVEL_CM:.1f}")
