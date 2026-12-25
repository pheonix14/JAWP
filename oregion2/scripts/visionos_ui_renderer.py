"""Generates ultra-crisp Apple Vision Pro (visionOS) frosted glass RGBA UI textures
for Unreal Engine 5.8 OREGION 2 using proper RGBA alpha compositing (zero opaque bugs!).
"""
import os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT_DIR = r"F:\JAWP\oregion2\Content_Src\UI"
os.makedirs(OUT_DIR, exist_ok=True)

def load_font(size, bold=False):
    candidates = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold else
        [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def glass_panel(w, h, radius=56, tint=(14, 18, 28, 152), rim_alpha=175, shadow=True):
    pad = 28 if shadow else 6
    cw, ch = w + pad * 2, h + pad * 2
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([pad, pad + 10, pad + w, pad + h + 10], radius=radius, fill=(0, 0, 0, 140))
        sh = sh.filter(ImageFilter.GaussianBlur(16))
        img = Image.alpha_composite(img, sh)

    body = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(body).rounded_rectangle([pad, pad, pad + w, pad + h], radius=radius, fill=tint)
    img = Image.alpha_composite(img, body)

    # Soft optical top-to-bottom sheen clipped inside squircle
    sheen = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    shd = ImageDraw.Draw(sheen)
    for y in range(h // 2):
        a = int(32 * (1.0 - y / max(1, h // 2)))
        shd.line([(pad + 1, pad + y), (pad + w - 1, pad + y)], fill=(255, 255, 255, a))
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).rounded_rectangle([pad, pad, pad + w, pad + h], radius=radius, fill=255)
    sheen_c = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    sheen_c.paste(sheen, (0, 0), mask)
    img = Image.alpha_composite(img, sheen_c)

    # Subtle specular border rim
    rim = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim)
    rd.rounded_rectangle([pad, pad, pad + w, pad + h], radius=radius, outline=(255, 255, 255, rim_alpha), width=2)
    rd.rounded_rectangle([pad + 2, pad + 2, pad + w - 2, pad + h - 2], radius=max(1, radius - 2), outline=(145, 214, 255, 58), width=1)
    img = Image.alpha_composite(img, rim)
    return img, pad

def draw_glyph(draw, cx, cy, r, kind, fg=(255, 255, 255, 250)):
    w = max(3, int(r * 0.14))
    if kind == "cinema":
        draw.polygon([(cx - r * 0.28, cy - r * 0.42), (cx - r * 0.28, cy + r * 0.42), (cx + r * 0.46, cy)], fill=fg)
    elif kind == "music":
        draw.ellipse([cx - r * 0.46, cy + r * 0.10, cx - r * 0.08, cy + r * 0.48], fill=fg)
        draw.ellipse([cx + r * 0.08, cy + r * 0.00, cx + r * 0.46, cy + r * 0.38], fill=fg)
        draw.rectangle([cx - r * 0.16, cy - r * 0.44, cx - r * 0.06, cy + r * 0.28], fill=fg)
        draw.rectangle([cx + r * 0.36, cy - r * 0.54, cx + r * 0.46, cy + r * 0.18], fill=fg)
        draw.polygon([(cx - r * 0.16, cy - r * 0.44), (cx + r * 0.46, cy - r * 0.56), (cx + r * 0.46, cy - r * 0.36), (cx - r * 0.16, cy - r * 0.24)], fill=fg)
    elif kind == "map":
        draw.ellipse([cx - r * 0.46, cy - r * 0.46, cx + r * 0.46, cy + r * 0.46], outline=fg, width=w)
        draw.polygon([(cx, cy - r * 0.30), (cx + r * 0.16, cy), (cx, cy + r * 0.30), (cx - r * 0.16, cy)], fill=fg)
    elif kind == "travel":
        draw.ellipse([cx - r * 0.46, cy - r * 0.46, cx + r * 0.46, cy + r * 0.46], outline=fg, width=w)
        draw.ellipse([cx - r * 0.20, cy - r * 0.46, cx + r * 0.20, cy + r * 0.46], outline=fg, width=max(2, w - 1))
        draw.line([(cx - r * 0.46, cy), (cx + r * 0.46, cy)], fill=fg, width=max(2, w - 1))
    elif kind == "ai":
        draw.polygon([(cx + r * 0.06, cy - r * 0.50), (cx - r * 0.34, cy + r * 0.06), (cx + r * 0.02, cy + r * 0.06),
                      (cx - r * 0.08, cy + r * 0.52), (cx + r * 0.36, cy - r * 0.08), (cx + r * 0.02, cy - r * 0.08)], fill=fg)
    elif kind == "messages":
        draw.rounded_rectangle([cx - r * 0.46, cy - r * 0.36, cx + r * 0.46, cy + r * 0.26], radius=int(r * 0.24), fill=fg)
        draw.polygon([(cx - r * 0.24, cy + r * 0.20), (cx - r * 0.04, cy + r * 0.20), (cx - r * 0.34, cy + r * 0.48)], fill=fg)
    elif kind == "apps":
        for gx in (-0.30, 0.08):
            for gy in (-0.30, 0.08):
                draw.rounded_rectangle([cx + r * gx, cy + r * gy, cx + r * (gx + 0.24), cy + r * (gy + 0.24)], radius=6, fill=fg)
    elif kind == "custom":
        draw.line([(cx - r * 0.36, cy), (cx + r * 0.36, cy)], fill=fg, width=w + 2)
        draw.line([(cx, cy - r * 0.36), (cx, cy + r * 0.36)], fill=fg, width=w + 2)
    elif kind == "settings":
        draw.ellipse([cx - r * 0.40, cy - r * 0.40, cx + r * 0.40, cy + r * 0.40], outline=fg, width=w + 1)
        draw.ellipse([cx - r * 0.16, cy - r * 0.16, cx + r * 0.16, cy + r * 0.16], fill=fg)
    elif kind == "world":
        draw.polygon([(cx, cy - r * 0.44), (cx + r * 0.44, cy + r * 0.34), (cx - r * 0.44, cy + r * 0.34)], outline=fg, width=w)
        draw.line([(cx - r * 0.22, cy + r * 0.06), (cx + r * 0.22, cy + r * 0.06)], fill=fg, width=max(2, w - 1))
    elif kind == "identity":
        draw.ellipse([cx - r * 0.22, cy - r * 0.42, cx + r * 0.22, cy + r * 0.02], fill=fg)
        draw.pieslice([cx - r * 0.44, cy + r * 0.04, cx + r * 0.44, cy + r * 0.72], 180, 360, fill=fg)
    elif kind == "browse":
        draw.rounded_rectangle([cx - r * 0.42, cy - r * 0.34, cx + r * 0.42, cy + r * 0.34], radius=10, outline=fg, width=w)
        draw.line([(cx - r * 0.26, cy - r * 0.10), (cx + r * 0.26, cy - r * 0.10)], fill=fg, width=max(2, w - 2))
        draw.line([(cx - r * 0.26, cy + r * 0.12), (cx + r * 0.14, cy + r * 0.12)], fill=fg, width=max(2, w - 2))

def icon_circle(img, cx, cy, r, c_top, c_bot, glyph_kind, label=None, font=None):
    # Soft drop shadow
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([cx - r, cy - r + 8, cx + r, cy + r + 8], fill=(0, 0, 0, 128))
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    img.alpha_composite(sh)

    d = r * 2
    grad = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for y in range(d):
        t = y / max(1, d - 1)
        col = tuple(int(c_top[i] * (1 - t) + c_bot[i] * t) for i in range(3)) + (248,)
        gd.line([(0, y), (d, y)], fill=col)
    # Soft glossy sheen composited cleanly (NOT opaque overwrite!)
    gloss = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    ImageDraw.Draw(gloss).ellipse([int(d * 0.14), int(d * 0.04), int(d * 0.86), int(d * 0.46)], fill=(255, 255, 255, 58))
    gloss = gloss.filter(ImageFilter.GaussianBlur(3))
    grad = Image.alpha_composite(grad, gloss)

    mask = Image.new("L", (d, d), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, d - 1, d - 1], fill=255)
    disc = Image.new("RGBA", img.size, (0, 0, 0, 0))
    disc.paste(grad, (cx - r, cy - r), mask)
    img.alpha_composite(disc)

    # Crisp rim + glyph overlay
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255, 165), width=2)
    draw_glyph(od, cx, cy, r * 0.66, glyph_kind)
    if label and font:
        bb = od.textbbox((0, 0), label, font=font)
        tw = bb[2] - bb[0]
        od.text((cx - tw // 2 + 1, cy + r + 15), label, font=font, fill=(0, 0, 0, 170))
        od.text((cx - tw // 2, cy + r + 14), label, font=font, fill=(246, 249, 255, 248))
    img.alpha_composite(ov)

def build_home_view():
    w, h = 1180, 660
    img, pad = glass_panel(w, h, radius=62, tint=(14, 18, 28, 138), rim_alpha=155, shadow=True)
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)

    dr.text((pad + 56, pad + 36), "OREGION 2", font=load_font(34, bold=True), fill=(255, 255, 255, 250))
    dr.text((pad + 266, pad + 47), "Spatial OS   |   Live Camera AR + Hand Pinch + Custom Apps", font=load_font(19), fill=(208, 228, 252, 220))

    # Translucent status pill (alpha-composited!)
    dr.rounded_rectangle([pad + w - 260, pad + 38, pad + w - 48, pad + 82], radius=22,
                         fill=(255, 255, 255, 30), outline=(255, 255, 255, 110), width=1)
    dr.ellipse([pad + w - 238, pad + 52, pad + w - 222, pad + 68], fill=(64, 232, 138, 255))
    dr.text((pad + w - 210, pad + 47), "CAMERA AR LIVE", font=load_font(18, bold=True), fill=(242, 252, 246, 245))
    img.alpha_composite(ov)

    apps = [
        ("Cinema",      "cinema",   (255, 94, 112),  (168, 24, 58)),
        ("Music",       "music",    (255, 76, 134),  (196, 28, 86)),
        ("Maps",        "map",      (74, 206, 255),  (28, 112, 232)),
        ("Travel",      "travel",   (86, 224, 168),  (22, 138, 118)),
        ("AI Voice",    "ai",       (182, 128, 255), (96, 52, 212)),
        ("Messages",    "messages", (84, 236, 134),  (24, 168, 72)),
        ("Browse",      "browse",   (112, 198, 255), (42, 108, 224)),
        ("Custom Apps", "custom",   (255, 198, 84),  (224, 118, 24)),
        ("World",       "world",    (68, 224, 184),  (24, 128, 148)),
        ("Settings",    "settings", (142, 152, 174), (72, 82, 104)),
    ]
    for i, (label, kind, c1, c2) in enumerate(apps):
        icon_circle(img, pad + 150 + (i % 5) * 220, pad + (225 if i < 5 else 448), 60, c1, c2, kind, label, load_font(22, bold=True))

    # Bottom Vision Pro window grab bar + round close circle (clean translucent!)
    ov2 = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d2 = ImageDraw.Draw(ov2)
    bar_w, bar_h = 220, 12
    bx = pad + (w - bar_w) // 2 + 24
    by = pad + h - 38
    d2.rounded_rectangle([bx, by, bx + bar_w, by + bar_h], radius=6, fill=(255, 255, 255, 185))
    d2.ellipse([bx - 50, by - 12, bx - 14, by + 24], fill=(255, 255, 255, 42), outline=(255, 255, 255, 145), width=2)
    d2.text((bx - 38, by - 8), "x", font=load_font(22, bold=True), fill=(255, 255, 255, 240))
    img.alpha_composite(ov2)

    out = os.path.join(OUT_DIR, "visionos_home.png")
    img.save(out)
    print("SAVED", out, img.size)

def build_sidebar():
    w, h = 112, 390
    img, pad = glass_panel(w, h, radius=56, tint=(18, 24, 38, 165), rim_alpha=155, shadow=True)
    for i, (kind, c1, c2) in enumerate([
        ("apps", (86, 198, 255), (28, 108, 224)),
        ("custom", (255, 198, 84), (214, 118, 22)),
        ("identity", (184, 148, 255), (96, 62, 204)),
        ("settings", (148, 158, 178), (74, 84, 106)),
    ]):
        icon_circle(img, pad + w // 2, pad + 60 + i * 90, 32, c1, c2, kind)
    out = os.path.join(OUT_DIR, "visionos_sidebar.png")
    img.save(out)
    print("SAVED", out, img.size)

def build_dock():
    w, h = 980, 124
    img, pad = glass_panel(w, h, radius=62, tint=(16, 20, 32, 178), rim_alpha=172, shadow=True)
    items = [
        ("apps", (86, 198, 255), (28, 112, 232)),
        ("cinema", (255, 94, 112), (168, 24, 58)),
        ("music", (255, 76, 134), (196, 28, 86)),
        ("map", (74, 206, 255), (28, 112, 232)),
        ("travel", (86, 224, 168), (22, 138, 118)),
        ("ai", (182, 128, 255), (96, 52, 212)),
        ("messages", (84, 236, 134), (24, 168, 72)),
        ("settings", (142, 152, 174), (72, 82, 104)),
    ]
    step = 112
    sx = pad + (w - (len(items) - 1) * step) // 2
    for i, (kind, c1, c2) in enumerate(items):
        icon_circle(img, sx + i * step, pad + h // 2, 36, c1, c2, kind)
    out = os.path.join(OUT_DIR, "visionos_dock.png")
    img.save(out)
    print("SAVED", out, img.size)

def build_side_card(filename, title, subtitle, rows, accent=(92, 214, 255)):
    w, h = 500, 420
    img, pad = glass_panel(w, h, radius=44, tint=(14, 18, 28, 162), rim_alpha=155, shadow=True)
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    dr.text((pad + 36, pad + 32), title, font=load_font(28, bold=True), fill=(255, 255, 255, 250))
    dr.text((pad + 36, pad + 68), subtitle, font=load_font(15, bold=True), fill=accent + (240,))
    dr.line([(pad + 36, pad + 100), (pad + w - 36, pad + 100)], fill=(255, 255, 255, 58), width=1)
    y = pad + 122
    f_rt, f_rb = load_font(20, bold=True), load_font(16)
    for rt, rb in rows:
        dr.rounded_rectangle([pad + 28, y, pad + w - 28, y + 60], radius=18,
                             fill=(255, 255, 255, 24), outline=(255, 255, 255, 48), width=1)
        dr.text((pad + 46, y + 8), rt, font=f_rt, fill=(246, 250, 255, 248))
        dr.text((pad + 46, y + 34), rb, font=f_rb, fill=(198, 218, 240, 224))
        y += 72
    img.alpha_composite(ov)
    out = os.path.join(OUT_DIR, filename)
    img.save(out)
    print("SAVED", out, img.size)

def build_status_pill():
    w, h = 440, 74
    img, pad = glass_panel(w, h, radius=37, tint=(14, 18, 28, 165), rim_alpha=155, shadow=True)
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    dr.ellipse([pad + 26, pad + 26, pad + 46, pad + 46], fill=(64, 232, 138, 255))
    dr.text((pad + 62, pad + 21), "SAFE  |  RINGS 1.00x  |  CAMERA AR", font=load_font(20, bold=True), fill=(246, 250, 255, 248))
    img.alpha_composite(ov)
    out = os.path.join(OUT_DIR, "visionos_status.png")
    img.save(out)
    print("SAVED", out, img.size)

if __name__ == "__main__":
    build_home_view()
    build_sidebar()
    build_dock()
    build_side_card("visionos_left_env.png", "Environment", "LIVE ROOM ANALYSIS + JAWS RINGS", [
        ("Passthrough Camera", "Real room visible behind glass UI"),
        ("Hand + Pinch Input", "Auto phone cam or laptop webcam"),
        ("Room Zone Guard", "Close range locked to GREEN SAFE"),
        ("Ring Manager", "Adjust RING - / + and SCAN ROOM"),
    ], accent=(76, 232, 168))
    build_side_card("visionos_right_grape.png", "Grape OS Live", "TRAVEL REPORTS + NEWS + VOICE", [
        ("TR-ISL-03 Golden Orchard", "+100G relics | pinch to collect"),
        ("TR-ISL-02 Nordic Village", "4 cabins + campfire | CLEAR"),
        ("AI Voice (EN / HI)", "ElevenLabs multilingual + SAPI"),
        ("Custom Apps Ready", "Drop plugins in oregion2/apps/"),
    ], accent=(255, 212, 118))
    build_status_pill()
