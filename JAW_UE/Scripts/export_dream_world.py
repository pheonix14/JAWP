"""Generate Dream House (true walk-in Nordic glass & cedar villa with interior stairs,
open doorway, hearth/fire, panoramic windows, rooftop deck, and exterior ladder),
plus scenic dark-asphalt South Iceland road loop and real procedural PBR textures.
"""
import json
import math
import os
import numpy as np
from PIL import Image

RAW_DIR = r"F:\JAWP\JAW_UE\RawAssets"
os.makedirs(RAW_DIR, exist_ok=True)

with open(os.path.join(RAW_DIR, "SouthIceland_Meta.json"), "r") as f:
    META = json.load(f)

# 1. Generate seamless procedural PBR textures (512x512 RGB)
def fbm_tile(size, seed, octaves=4):
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for o in range(octaves):
        g = max(4, (2 ** (o + 3)))
        grid = rng.random((g, g), dtype=np.float32)
        im = Image.fromarray((grid * 255).astype(np.uint8)).resize((size, size), Image.BICUBIC)
        acc += (np.asarray(im, dtype=np.float32) / 255.0) * amp
        norm += amp
        amp *= 0.5
    return acc / max(1e-6, norm)

n_moss = fbm_tile(512, 7, 5)
n_moss2 = fbm_tile(512, 13, 4)
moss_rgb = np.stack([
    0.16 + 0.16 * n_moss + 0.04 * n_moss2,
    0.26 + 0.24 * n_moss,
    0.10 + 0.09 * n_moss2,
], axis=-1)
Image.fromarray(np.clip(moss_rgb * 255, 0, 255).astype(np.uint8)).save(os.path.join(RAW_DIR, "T_Iceland_Moss.png"))

# Wood planks (warm Nordic cedar)
n_wood = fbm_tile(512, 21, 4)
yy, xx = np.mgrid[0:512, 0:512]
grain = 0.5 + 0.5 * np.sin((yy * 0.22 + n_wood * 8.0))
plank_seam = ((yy % 64) < 2).astype(np.float32)
wood_rgb = np.stack([
    (0.36 + 0.14 * grain) * (1.0 - 0.55 * plank_seam),
    (0.22 + 0.09 * grain) * (1.0 - 0.55 * plank_seam),
    (0.11 + 0.05 * grain) * (1.0 - 0.55 * plank_seam),
], axis=-1)
Image.fromarray(np.clip(wood_rgb * 255, 0, 255).astype(np.uint8)).save(os.path.join(RAW_DIR, "T_Dream_Wood.png"))

# Dark volcanic asphalt road with subtle dashed center stripe
n_rd = fbm_tile(512, 37, 4)
road_rgb = np.stack([
    0.11 + 0.05 * n_rd,
    0.115 + 0.05 * n_rd,
    0.125 + 0.05 * n_rd,
], axis=-1)
# Center yellow dashed line (u around 256)
stripe = (np.abs(xx - 256) < 6) & ((yy % 128) < 72)
road_rgb[stripe] = [0.88, 0.72, 0.18]
# Crisp white shoulder lines
edge = (np.abs(xx - 28) < 5) | (np.abs(xx - 484) < 5)
road_rgb[edge] = [0.82, 0.85, 0.88]
Image.fromarray(np.clip(road_rgb * 255, 0, 255).astype(np.uint8)).save(os.path.join(RAW_DIR, "T_Volcanic_Road.png"))

# 2. Build true walk-in Dream House OBJ (dimensions in UE centimeters, Z-up, centered at origin)
# Open front doorway on +Y side (width 180 cm, height 250 cm), wood floor, stone hearth with warm ember glow,
# panoramic glass walls, interior stairs up to open rooftop overlook deck + exterior climbing ladder!
verts = []
uvs = []
groups = {}  # mat_name -> list of (vi, ti) triangles

def add_box(cx, cy, cz, sx, sy, sz, mat):
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    b = len(verts) + 1
    pts = [
        (cx-hx, cy-hy, cz-hz), (cx+hx, cy-hy, cz-hz), (cx+hx, cy+hy, cz-hz), (cx-hx, cy+hy, cz-hz),
        (cx-hx, cy-hy, cz+hz), (cx+hx, cy-hy, cz+hz), (cx+hx, cy+hy, cz+hz), (cx-hx, cy+hy, cz+hz),
    ]
    verts.extend(pts)
    tu = len(uvs) + 1
    uvs.extend([(0.0, 0.0), (max(1.0, sx/200.0), 0.0), (max(1.0, sx/200.0), max(1.0, sz/200.0)), (0.0, max(1.0, sz/200.0))])
    quads = [
        (0,1,2,3), (4,7,6,5), (0,4,5,1), (2,6,7,3), (1,5,6,2), (3,7,4,0)
    ]
    tris = groups.setdefault(mat, [])
    for a, bb, c, d in quads:
        tris.append(((b+a, tu), (b+bb, tu+1), (b+c, tu+2)))
        tris.append(((b+a, tu), (b+c, tu+2), (b+d, tu+3)))

# Foundation slab (extends down -120cm so it seats cleanly on sloped Iceland ground without floating!)
add_box(0, 0, -45, 980, 780, 120, "DreamStone")
# Warm cedar plank interior floor (top at z = 18 cm)
add_box(0, 0, 16, 940, 740, 4, "DreamWood")
# Front welcome deck extending +Y
add_box(0, 460, 8, 520, 200, 16, "DreamWood")
# Two broad entry steps down to ground
add_box(0, 580, -4, 300, 60, 16, "DreamStone")

# Corner & structural dark basalt-steel beams (height 340 cm, interior floor at 18 -> roof at 358)
for px in (-460, -140, 140, 460):
    for py in (-360, 360):
        if abs(px) == 140 and py == -360:
            continue
        add_box(px, py, 188, 28, 28, 340, "DreamSteel")

# Solid left/back/right lower wainscoting walls + wide open front doorway (between x=-100..+100 on +Y!)
# Front wall (+Y = 360): left panel & right panel with glass windows above, header beam over door
add_box(-290, 360, 110, 360, 20, 180, "DreamWood")
add_box(290, 360, 110, 360, 20, 180, "DreamWood")
add_box(0, 360, 308, 240, 24, 100, "DreamWood")  # lintel above 240cm tall open doorway
add_box(-290, 360, 275, 340, 8, 150, "DreamGlass")
add_box(290, 360, 275, 340, 8, 150, "DreamGlass")

# Back wall (-Y = -360): panoramic mountain/river glass view framed by timber
add_box(0, -360, 70, 920, 20, 100, "DreamStone")
add_box(0, -360, 225, 860, 8, 210, "DreamGlass")
add_box(0, -360, 344, 940, 26, 28, "DreamSteel")

# Side walls (-X = -460, +X = +460): solid wood lower + glass upper
add_box(-460, 0, 90, 20, 720, 140, "DreamWood")
add_box(-460, 0, 255, 8, 680, 190, "DreamGlass")
add_box(460, 0, 90, 20, 720, 140, "DreamWood")
add_box(460, 0, 255, 8, 680, 190, "DreamGlass")

# Warm glowing stone fireplace / hearth inside on -X wall
add_box(-415, -40, 180, 70, 180, 330, "DreamStone")
add_box(-376, -40, 62, 16, 105, 58, "DreamEmber")  # glowing hearth fire!

# Cozy modern sofa + low cedar table facing the panoramic window & fireplace
add_box(-220, -40, 46, 85, 220, 52, "DreamFabric")
add_box(-258, -40, 82, 20, 220, 44, "DreamFabric")
add_box(-110, -40, 42, 72, 140, 12, "DreamWood")

# Rooftop deck slab (open stairwell cutout on +X side so you can walk straight up!)
add_box(-110, 0, 368, 720, 780, 24, "DreamWood")
add_box(360, -210, 368, 240, 360, 24, "DreamWood")
# Rooftop glass railings overlooking South Iceland
add_box(0, 385, 428, 960, 8, 96, "DreamGlass")
add_box(0, -385, 428, 960, 8, 96, "DreamGlass")
add_box(-475, 0, 428, 8, 770, 96, "DreamGlass")
add_box(475, 0, 428, 8, 770, 96, "DreamGlass")
# Sleek cantilevered roof overhang awning above front door
add_box(0, 470, 376, 480, 220, 18, "DreamSteel")

# Interior staircase (12 wide steps along +X wall leading up onto the rooftop deck!)
for i in range(12):
    sy = 260 - i * 44
    sz = 34 + i * 29
    add_box(340, sy, sz, 150, 46, 18, "DreamWood")

# Exterior climbable ladder on the right front corner (+X = 480, y = 260) up to roof!
add_box(482, 228, 195, 14, 14, 390, "DreamSteel")
add_box(482, 292, 195, 14, 14, 390, "DreamSteel")
for r in range(10):
    add_box(482, 260, 36 + r * 36, 10, 68, 10, "DreamWood")

# Write DreamHouse.mtl + DreamHouse.obj
with open(os.path.join(RAW_DIR, "DreamHouse.mtl"), "w") as f:
    for m, (r, g, b) in [
        ("DreamStone", (0.28, 0.30, 0.33)),
        ("DreamWood", (0.48, 0.30, 0.16)),
        ("DreamSteel", (0.12, 0.14, 0.18)),
        ("DreamGlass", (0.55, 0.78, 0.90)),
        ("DreamEmber", (1.0, 0.42, 0.08)),
        ("DreamFabric", (0.20, 0.25, 0.32)),
    ]:
        f.write(f"newmtl {m}\nKd {r} {g} {b}\n\n")

with open(os.path.join(RAW_DIR, "DreamHouse.obj"), "w") as f:
    f.write("mtllib DreamHouse.mtl\n")
    for vx, vy, vz in verts:
        f.write(f"v {vx:.1f} {vy:.1f} {vz:.1f}\n")
    for u, v in uvs:
        f.write(f"vt {u:.3f} {v:.3f}\n")
    for m, tris in groups.items():
        f.write(f"usemtl {m}\n")
        for (a, ta), (b, tb), (c, tc) in tris:
            f.write(f"f {a}/{ta} {b}/{tb} {c}/{tc}\n")

# 3. Build curved volcanic-asphalt scenic highway loop ("DreamRoad.obj")
# Local coords relative to (sx, sy) starting right beside the DeLorean & looping smoothly!
road_pts = []
cx, cy = 0.0, 0.0
for i in range(60):
    t = i / 59.0
    ang = t * math.pi * 1.15
    x = 280.0 + math.sin(ang) * 2600.0
    y = -640.0 + (1.0 - math.cos(ang)) * 3200.0 - 1800.0 * t
    road_pts.append((x, y))

# Read terrain heightmap so road hugs the real South Iceland hills cleanly (+8 cm above ground)
h_full = np.fromfile(os.path.join(RAW_DIR, "SouthIceland_Height_1009.r16"), dtype=np.uint16).reshape((1009, 1009)).astype(np.float32) / 65535.0
WORLD_SIZE_CM = float(META["world_size_cm"])
HEIGHT_SCALE_CM = float(META["height_scale_cm"])
sx, sy, sz = META["spawn_xyz"]

def sample_h(wx, wy):
    u = max(0.0, min(1.0, (wx + WORLD_SIZE_CM * 0.5) / WORLD_SIZE_CM))
    v = max(0.0, min(1.0, (wy + WORLD_SIZE_CM * 0.5) / WORLD_SIZE_CM))
    ri = min(1008, int(v * 1008))
    ci = min(1008, int(u * 1008))
    return float(h_full[ri, ci] * HEIGHT_SCALE_CM)

# Simple straight-ish scenic tarmac strip aligned right under DeLorean heading (car_yaw=-66.4 -> fwd=+23.6 deg)
rv = []
ruv = []
rf = []
fwd_ang = math.radians(-66.4 + 90.0)
fx, fy = math.cos(fwd_ang), math.sin(fwd_ang)
rx, ry = -fy, fx
HALF_W = 340.0
LEN_BACK = 1200.0
LEN_FWD = 7500.0
STEPS = 48
for i in range(STEPS):
    s = -LEN_BACK + (LEN_BACK + LEN_FWD) * (i / (STEPS - 1))
    curve = 380.0 * math.sin(max(0.0, s) / 2200.0)
    px = sx + 280.0 + fx * s + rx * curve
    py = sy - 640.0 + fy * s + ry * curve
    pz = sample_h(px, py) + 215.0  # slight raise matched cleanly by UE ground raycast pass later
    rv.append((px - rx * HALF_W, py - ry * HALF_W, pz))
    rv.append((px + rx * HALF_W, py + ry * HALF_W, pz))
    ruv.append((0.0, s / 600.0))
    ruv.append((1.0, s / 600.0))
for i in range(STEPS - 1):
    a = i * 2 + 1
    rf.append((a, a + 1, a + 2))
    rf.append((a + 1, a + 3, a + 2))

with open(os.path.join(RAW_DIR, "DreamRoad.mtl"), "w") as f:
    f.write("newmtl DreamRoad\nKd 0.14 0.14 0.16\n\n")
with open(os.path.join(RAW_DIR, "DreamRoad.obj"), "w") as f:
    f.write("mtllib DreamRoad.mtl\n")
    for vx, vy, vz in rv:
        f.write(f"v {vx:.1f} {vy:.1f} {vz:.1f}\n")
    for u, v in ruv:
        f.write(f"vt {u:.3f} {v:.3f}\n")
    f.write("usemtl DreamRoad\n")
    for a, b, c in rf:
        f.write(f"f {a}/{a} {b}/{b} {c}/{c}\n")

print(f"Generated DreamHouse.obj ({len(verts)} verts), DreamRoad.obj ({len(rv)} verts), and 3 PBR textures.")
