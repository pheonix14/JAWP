"""Export sculpted JAW Hero character (.obj + .mtl) matching the user's manhwa reference for UE 5.8."""
import math
import os

OUT_DIR = r"F:\JAWP\JAW_UE\RawAssets"
os.makedirs(OUT_DIR, exist_ok=True)

verts = []
faces = []  # (a, b, c, mat)

def add_ellipsoid(cx, cy, cz, rx, ry, rz, mat, jaw_taper=0.0, lat=12, lon=16):
    base = len(verts) + 1
    for i in range(lat + 1):
        v = i / lat
        phi = (v - 0.5) * math.pi
        cp, sp = math.cos(phi), math.sin(phi)
        taper = max(0.28, 1.0 + jaw_taper * sp) if (jaw_taper > 0 and sp < 0) else 1.0
        chin = (-sp * 2.4) if (jaw_taper > 0 and -0.85 < sp < 0) else 0.0
        for j in range(lon):
            th = 2.0 * math.pi * j / lon
            ct, st = math.cos(th), math.sin(th)
            x = (cp * ct) * rx * taper + (chin * ct if ct > 0 else 0.0)
            y = (cp * st) * ry * taper
            z = sp * rz
            verts.append((cx + x, cy + y, cz + z))
    for i in range(lat):
        for j in range(lon):
            jn = (j + 1) % lon
            a = base + i * lon + j
            b = base + i * lon + jn
            c = base + (i + 1) * lon + j
            d = base + (i + 1) * lon + jn
            faces.append((a, b, c, mat))
            faces.append((b, d, c, mat))

def add_loft(p0, p1, rx0, ry0, rx1, ry1, bulge, mat, segs=14, rings=6):
    base = len(verts) + 1
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    ln = max(1e-6, math.sqrt(dx*dx + dy*dy + dz*dz))
    wx, wy, wz = dx/ln, dy/ln, dz/ln
    # Orthogonal frame
    rx_ref = (1.0, 0.0, 0.0) if abs(wx) < 0.85 else (0.0, 1.0, 0.0)
    vx = wy * rx_ref[2] - wz * rx_ref[1]
    vy = wz * rx_ref[0] - wx * rx_ref[2]
    vz = wx * rx_ref[1] - wy * rx_ref[0]
    vl = max(1e-6, math.sqrt(vx*vx + vy*vy + vz*vz))
    vx, vy, vz = vx/vl, vy/vl, vz/vl
    ux = vy * wz - vz * wy
    uy = vz * wx - vx * wz
    uz = vx * wy - vy * wx
    for ri in range(rings + 1):
        t = ri / rings
        b = 1.0 + bulge * math.sin(math.pi * t)
        cap = 0.72 if (ri == 0 or ri == rings) else 1.0
        rx = (rx0 + (rx1 - rx0) * t) * b * cap
        ry = (ry0 + (ry1 - ry0) * t) * b * cap
        cx, cy, cz = p0[0] + dx*t, p0[1] + dy*t, p0[2] + dz*t
        for si in range(segs):
            ang = 2.0 * math.pi * si / segs
            ca, sa = math.cos(ang), math.sin(ang)
            verts.append((cx + ux*ca*rx + vx*sa*ry,
                          cy + uy*ca*rx + vy*sa*ry,
                          cz + uz*ca*rx + vz*sa*ry))
    for ri in range(rings):
        r0 = base + ri * segs
        r1 = base + (ri + 1) * segs
        for si in range(segs):
            sn = (si + 1) % segs
            faces.append((r0 + si, r0 + sn, r1 + si, mat))
            faces.append((r0 + sn, r1 + sn, r1 + si, mat))

# Centimeter UE Z-up coordinates (~184 cm tall, +X forward, +Y right, +Z up)
# Pelvis & dark charcoal jeans
add_ellipsoid(0, 0, 96, 11.8, 15.8, 11.5, "Jeans")
add_loft((0, 0, 102), (0, 0, 107), 11.4, 15.4, 11.0, 14.8, 0.0, "JeansBand")
# Torso (V-taper, pecs, abs)
add_loft((0, 0, 106), (0, 0, 118), 10.4, 13.8, 10.6, 14.2, 0.0, "Skin")
add_loft((0, 0, 116), (0, 0, 146), 10.6, 14.6, 12.8, 21.5, 0.07, "Skin")
for s in (-1, 1):
    add_ellipsoid(8.8, s * 9.2, 139, 6.0, 9.5, 7.2, "Skin")
    add_ellipsoid(0, s * 22.5, 142, 6.8, 7.2, 6.8, "Skin")
    for row in range(3):
        az = 131 - row * 7.2
        sc = 1.0 - row * 0.08
        add_ellipsoid(9.6, s * 3.8, az, 2.8, 3.8 * sc, 3.0, "Skin")
# Neck, sharp jaw head, hair crown
add_loft((0, 0, 148), (0, 0, 158), 6.0, 6.2, 5.2, 5.2, -0.04, "Skin")
add_ellipsoid(0, 0, 168, 9.8, 8.4, 11.4, "Skin", jaw_taper=0.42)
add_ellipsoid(-1.6, 0, 171.6, 11.2, 10.2, 9.6, "Hair")
add_ellipsoid(-4.8, 0, 167.0, 7.2, 9.4, 9.2, "Hair")
# Arms & legs (A-pose neutral)
for s in (-1, 1):
    add_loft((0, s * 22.5, 142), (0, s * 28.0, 112), 5.6, 5.4, 4.4, 4.4, 0.14, "Skin")
    add_loft((0, s * 28.0, 112), (0, s * 32.0, 86), 4.3, 4.2, 3.1, 2.8, 0.11, "Skin")
    add_loft((0, s * 32.0, 86), (0, s * 33.5, 76), 3.0, 1.8, 2.4, 1.4, 0.16, "Skin")
    add_loft((0, s * 10.5, 96), (0, s * 11.0, 50), 8.2, 7.8, 5.8, 5.6, 0.08, "Jeans")
    add_loft((0, s * 11.0, 50), (0, s * 11.0, 6), 5.6, 5.5, 4.2, 4.0, 0.08, "Jeans")
    add_loft((-3.5, s * 11.0, 3), (14.5, s * 11.0, 2.5), 3.4, 4.0, 2.2, 4.4, 0.05, "Skin")

mtl_path = os.path.join(OUT_DIR, "JAW_Hero.mtl")
with open(mtl_path, "w") as f:
    f.write("newmtl Skin\nKd 0.94 0.80 0.72\nKs 0.14 0.14 0.14\nNs 20\n\n")
    f.write("newmtl Hair\nKd 0.07 0.07 0.09\nKs 0.25 0.25 0.28\nNs 28\n\n")
    f.write("newmtl Jeans\nKd 0.23 0.26 0.29\nKs 0.06 0.06 0.06\nNs 10\n\n")
    f.write("newmtl JeansBand\nKd 0.18 0.21 0.24\nKs 0.08 0.08 0.08\nNs 12\n")

obj_path = os.path.join(OUT_DIR, "JAW_Hero.obj")
with open(obj_path, "w") as f:
    f.write("mtllib JAW_Hero.mtl\n")
    for vx, vy, vz in verts:
        f.write(f"v {vx:.3f} {vy:.3f} {vz:.3f}\n")
    cur_mat = None
    for a, b, c, mat in faces:
        if mat != cur_mat:
            f.write(f"usemtl {mat}\n")
            cur_mat = mat
        f.write(f"f {a} {b} {c}\n")
print(f"Exported {obj_path}: {len(verts)} verts, {len(faces)} tris")
