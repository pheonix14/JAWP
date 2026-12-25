"""Generate modular climbable Nordic structures for JAW South Iceland (UE 5.8, cm scale):
- IcelandHouse.obj (timber cabin with dark pitched turf roof, doorway, glowing warm windows)
- WoodenStairs.obj (10 wide climbable timber steps with side stringers & handrails)
- ClimbingLadder.obj (4.2m tall climbable wooden ladder with 14 rungs spaced 30cm apart)
"""
import os

RAW_DIR = r"F:\JAWP\JAW_UE\RawAssets"
os.makedirs(RAW_DIR, exist_ok=True)

def add_box(verts, faces, cx, cy, cz, sx, sy, sz, mat):
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    b = len(verts) + 1
    pts = [
        (cx - hx, cy - hy, cz - hz),
        (cx + hx, cy - hy, cz - hz),
        (cx + hx, cy + hy, cz - hz),
        (cx - hx, cy + hy, cz - hz),
        (cx - hx, cy - hy, cz + hz),
        (cx + hx, cy - hy, cz + hz),
        (cx + hx, cy + hy, cz + hz),
        (cx - hx, cy + hy, cz + hz),
    ]
    verts.extend(pts)
    quads = [
        (0, 1, 2, 3), (4, 7, 6, 5),
        (0, 4, 5, 1), (2, 6, 7, 3),
        (1, 5, 6, 2), (0, 3, 7, 4),
    ]
    for a, b0, c0, d0 in quads:
        faces.append((b + a, b + b0, b + c0, mat))
        faces.append((b + a, b + c0, b + d0, mat))

def write_obj(name, verts, faces, mtl_defs):
    mtl_name = f"{name}.mtl"
    with open(os.path.join(RAW_DIR, mtl_name), "w") as f:
        for k, (r, g, b) in mtl_defs.items():
            f.write(f"newmtl {k}\nKd {r:.3f} {g:.3f} {b:.3f}\n\n")
    path = os.path.join(RAW_DIR, f"{name}.obj")
    with open(path, "w") as f:
        f.write(f"mtllib {mtl_name}\n")
        for x, y, z in verts:
            f.write(f"v {x:.1f} {y:.1f} {z:.1f}\n")
        cur = None
        for a, b, c, mat in faces:
            if mat != cur:
                f.write(f"usemtl {mat}\n")
                cur = mat
            f.write(f"f {a} {b} {c}\n")
    print(f"Wrote {path} ({len(verts)} verts, {len(faces)} tris)")

# 1. Nordic Icelandic House (6m x 5m footprint, pitched turf roof, stone base, warm windows)
hv, hf = [], []
add_box(hv, hf, 0, 0, 25, 620, 520, 50, "Stone")         # basalt foundation
add_box(hv, hf, 0, 0, 175, 580, 480, 250, "Timber")      # dark weathered timber walls
# Pitched A-frame roof slopes (turf moss + wood trim)
for side in (-1, 1):
    # Layered steps approximate clean gable roof without UV glitches
    for i in range(6):
        z = 305 + i * 34
        w = 620 - i * 95
        add_box(hv, hf, 0, 0, z, w, 530, 38, "TurfRoof")
add_box(hv, hf, 0, 0, 515, 90, 540, 26, "TimberDark")    # ridge beam
add_box(hv, hf, 0, -246, 125, 110, 16, 200, "TimberDark")# doorway
add_box(hv, hf, -170, -246, 185, 95, 14, 95, "Window")   # glowing warm windows
add_box(hv, hf, 170, -246, 185, 95, 14, 95, "Window")
add_box(hv, hf, 190, 110, 495, 65, 65, 160, "Stone")     # chimney
write_obj("IcelandHouse", hv, hf, {
    "Stone": (0.14, 0.15, 0.18),
    "Timber": (0.24, 0.16, 0.11),
    "TimberDark": (0.12, 0.08, 0.06),
    "TurfRoof": (0.20, 0.28, 0.12),
    "Window": (0.98, 0.78, 0.38),
})

# 2. Wooden Climbing Stairs (10 steps rising 2.2m over 3.2m run, side rails)
sv, sf = [], []
for i in range(10):
    y = -i * 32.0
    z = 11.0 + i * 22.0
    add_box(sv, sf, 0, y, z, 150, 34, 22, "Timber")
    add_box(sv, sf, -82, y, z + 52, 10, 10, 95, "TimberDark")
    add_box(sv, sf, 82, y, z + 52, 10, 10, 95, "TimberDark")
for s in (-82, 82):
    add_box(sv, sf, s, -144, 155, 12, 330, 12, "TimberDark")
write_obj("WoodenStairs", sv, sf, {
    "Timber": (0.30, 0.20, 0.13),
    "TimberDark": (0.14, 0.09, 0.06),
})

# 3. Climbable Ladder (4.2m tall, 14 rungs spaced 30cm apart)
lv, lf = [], []
add_box(lv, lf, -28, 0, 210, 9, 10, 420, "TimberDark")
add_box(lv, lf, 28, 0, 210, 9, 10, 420, "TimberDark")
for r in range(14):
    z = 22.0 + r * 30.0
    add_box(lv, lf, 0, 0, z, 54, 7, 7, "Rung")
write_obj("ClimbingLadder", lv, lf, {
    "TimberDark": (0.16, 0.10, 0.06),
    "Rung": (0.58, 0.39, 0.18),
})
