#!/usr/bin/env python3
"""STRAW HAT VOYAGE — animated voxel hero scene for polaris-local-ai.

Isometric voxel diorama with an original design: a pirate ship with a lion
figurehead and a straw-hat emblem on the main sail, a tiny grass deck with
crew, and an Asian-style castle island with cherry blossom on the horizon,
orbited by the camera. Runs 100% local: Pillow only, no network, no model.

    python3 scripts/hero-scene.py out.png [frame]
    python3 scripts/hero-scene.py --range 0 869 --outdir frames/
    scripts/hero-scene.sh                 # render + encode the 29 s video
"""
import math
import sys

from PIL import Image, ImageDraw, ImageFont

W, H = 1600, 900
SCALE = 14.5
CX, CY = 900.0, 545.0
COS30, SIN30 = 0.8660254, 0.5
FPS = 30
FRAMES = 870  # 29 s

# sea
WATER = (54, 154, 220)
WATER_D = (38, 128, 196)
WATER_L = (86, 182, 232)
FOAM = (176, 228, 250)
# land
GRASS = (94, 176, 78)
GRASS_D = (76, 150, 62)
SAND = (240, 224, 160)
DIRT = (140, 104, 74)
STONE = (116, 96, 86)
# ship
WOOD_D = (92, 62, 40)
WOOD = (146, 98, 60)
WOOD_L = (188, 140, 88)
DECK = (206, 164, 108)
DECK_D = (176, 132, 82)
RED = (200, 54, 48)
RED_D = (152, 36, 40)
GOLD = (246, 198, 69)
GOLD_D = (214, 168, 48)
MANE = (232, 132, 40)
MANE_D = (196, 100, 30)
CREAM = (250, 244, 224)
BLACK = (34, 38, 48)
WHITE = (246, 246, 242)
SKIN = (240, 202, 166)
SAIL = (246, 244, 236)
SAIL_D = (228, 224, 212)
BLUE = (64, 124, 200)
GREEN = (86, 164, 82)
GREEN_D = (64, 136, 64)
PINK = (246, 174, 198)
PINK_D = (226, 132, 166)
ROOF = (44, 84, 92)
ROOF_L = (72, 124, 128)
WALL = (244, 238, 224)
GLASS = (150, 210, 240)
GULL = (58, 66, 78)

VOXELS = {}
SEA_TOP = set()
SEA_R = 31.0
ISLAND = (-19, 12)
SHIP = (2, -3)


def rot(x, y, th):
    c, s = math.cos(th), math.sin(th)
    return x * c - y * s, x * s + y * c


def proj(x, y, z, th):
    rx, ry = rot(x, y, th)
    return (CX + (rx - ry) * COS30 * SCALE,
            CY + ((rx + ry) * SIN30 - z) * SCALE)


def depth(x, y, z, th):
    rx, ry = rot(x, y, th)
    return rx + ry + z


def shade(color, f):
    return tuple(max(0, min(255, int(c * f))) for c in color)


def put(x, y, z, color):
    VOXELS[(x, y, z)] = color


def build_sea():
    r = SEA_R
    ir = int(r) + 1
    for x in range(-ir, ir + 1):
        for y in range(-ir, ir + 1):
            d = math.hypot(x + 0.5, y + 0.5)
            if d <= r:
                put(x, y, -1, WATER)
                SEA_TOP.add((x, y, -1))
                if d > r - 2.4:
                    put(x, y, -2, shade(WATER_D, 0.7))


def build_castle_island(cx, cy):
    r = 8.5
    for x in range(-10, 11):
        for y in range(-10, 11):
            d = math.hypot(x + 0.5, y + 0.5)
            if d <= r:
                if d > 6.9:
                    put(cx + x, cy + y, 0, SAND)
                else:
                    put(cx + x, cy + y, 0, GRASS if (x + y) % 2 else GRASS_D)
                for k in (1, 2):
                    put(cx + x, cy + y, -k, DIRT if k == 1 else STONE)

    # cherry blossom tree on the left of the castle
    tx, ty = cx - 4, cy - 3
    for z in range(1, 5):
        put(tx, ty, z, WOOD_D)
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            if abs(dx) + abs(dy) <= 3:
                put(tx + dx, ty + dy, 5, PINK if (dx + dy) % 2 else PINK_D)
                if abs(dx) + abs(dy) <= 2:
                    put(tx + dx, ty + dy, 6, PINK if (dx + dy) % 2 else PINK_D)
    put(tx, ty, 7, PINK)

    # Asian-style castle: stone plinth, white walls, red beams, three teal roofs
    px, py = cx + 1, cy + 1
    for dx in range(-4, 5):
        for dy in range(-4, 5):
            put(px + dx, py + dy, 1, STONE if (dx + dy) % 2 else shade(STONE, 0.88))

    # tier 1: 7x7 walls, z=2..5
    for z in range(2, 6):
        for dx in range(-3, 4):
            for dy in range(-3, 4):
                if abs(dx) != 3 and abs(dy) != 3:
                    continue
                pillar = (abs(dx) == 3 and abs(dy) == 3) or dx == 0 or dy == 0
                if pillar:
                    c = RED_D if z != 3 else RED
                elif z in (2, 5):
                    c = RED_D
                else:
                    c = WALL if (dx + dy) % 2 else shade(WALL, 0.92)
                window = (z in (3, 4) and not pillar and
                          ((abs(dx) == 3 and dy in (-2, -1, 1, 2)) or
                           (abs(dy) == 3 and dx in (-2, -1, 1, 2))))
                put(px + dx, py + dy, z, GLASS if window else c)
    # tier-1 roof: 9x9 overhang with upturned corners
    for dx in range(-4, 5):
        for dy in range(-4, 5):
            if abs(dx) + abs(dy) <= 7:
                put(px + dx, py + dy, 6, ROOF if (dx + dy) % 2 else ROOF_L)
    for dx, dy in ((-4, -4), (-4, 4), (4, -4), (4, 4)):
        put(px + dx, py + dy, 6, ROOF_L)
        put(px + dx, py + dy, 7, ROOF_L)

    # tier 2: 5x5 walls, z=7..9
    for z in range(7, 10):
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                if abs(dx) != 2 and abs(dy) != 2:
                    continue
                pillar = (abs(dx) == 2 and abs(dy) == 2) or dx == 0 or dy == 0
                if pillar:
                    c = RED_D if z != 8 else RED
                elif z in (7, 9):
                    c = RED_D
                else:
                    c = WALL if (dx + dy) % 2 else shade(WALL, 0.92)
                window = (z == 8 and not pillar and
                          ((abs(dx) == 2 and dy in (-1, 1)) or
                           (abs(dy) == 2 and dx in (-1, 1))))
                put(px + dx, py + dy, z, GLASS if window else c)
    # tier-2 roof: 7x7 with upturned corners
    for dx in range(-3, 4):
        for dy in range(-3, 4):
            put(px + dx, py + dy, 10, ROOF if (dx + dy) % 2 else ROOF_L)
    for dx, dy in ((-3, -3), (-3, 3), (3, -3), (3, 3)):
        put(px + dx, py + dy, 10, ROOF_L)
        put(px + dx, py + dy, 11, ROOF_L)

    # tier 3: 3x3 walls, z=11..12
    for dx in range(-1, 2):
        for dy in range(-1, 2):
            if dx == 0 and dy == 0:
                continue
            if abs(dx) == 1 and abs(dy) == 1:
                put(px + dx, py + dy, 11, RED_D)
                put(px + dx, py + dy, 12, RED_D)
            else:
                put(px + dx, py + dy, 11, GLASS)
                put(px + dx, py + dy, 12, RED_D)
    # tier-3 roof: 5x5 with upturned corners + gold spire
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            put(px + dx, py + dy, 13, ROOF if (dx + dy) % 2 else ROOF_L)
    for dx, dy in ((-2, -2), (-2, 2), (2, -2), (2, 2)):
        put(px + dx, py + dy, 13, ROOF_L)
        put(px + dx, py + dy, 14, ROOF_L)
    put(px, py, 14, GOLD)
    put(px, py, 15, GOLD_D)
    put(px, py, 16, GOLD)


def hull_hw(x):
    if x <= -11:
        return 2
    if x <= -9:
        return 3
    if x <= -6:
        return 4
    if x <= 6:
        return 5
    if x <= 8:
        return 4
    if x <= 10:
        return 3
    if x <= 12:
        return 2
    return 0


SAIL_ART = (
    "WWWWWWWWWWWWW",
    "WWWWYYYYYWWWW",
    "WWWYYYYYYYWWW",
    "WWYYYYYYYYYWW",
    "WWYYYYYYYYYWW",
    "WWRRRRRRRRRWW",
    "YYYYYYYYYYYYY",
    "yYYYYYYYYYYYy",
    "WWWWWWWWWWWWW",
    "WWWWWWWWWWWWW",
    "WWWWWWWWWWWWW",
)


def build_ship(frame):
    bob = 0.42 * math.sin(frame * 0.12)

    sx, sy = SHIP

    def sp(x, y, z, c):
        put(x + sx, y + sy, z + bob, c)

    # hull shell + deck
    for x in range(-12, 13):
        hw = hull_hw(x)
        if hw <= 0:
            continue
        for y in range(-hw, hw + 1):
            edge = abs(y) == hw or x == -12 or x == 12
            sp(x, y, 0, WOOD_D)
            sp(x, y, 1, WOOD_D)
            sp(x, y, 2, WOOD)
            if edge:
                sp(x, y, 3, RED_D if (x + y) % 3 else RED)
            else:
                sp(x, y, 3, WOOD_L)
            if x > -6 or abs(y) < hw:
                sp(x, y, 4, DECK if (x + y) % 2 else DECK_D)

    # bow ram
    for y in range(-1, 2):
        sp(13, y, 2, GOLD_D)
        sp(13, y, 3, GOLD)

    # lion figurehead: mane ring + golden head + cream snout
    for y in range(-3, 4):
        for z in range(2, 9):
            d = math.hypot(y, z - 5.2)
            if 1.6 <= d <= 3.4:
                sp(13, y, z, MANE if (y + z) % 2 else MANE_D)
    for y in range(-1, 2):
        for z in range(4, 7):
            sp(14, y, z, GOLD if (y + z) % 2 else GOLD_D)
    for y in range(-1, 2):
        sp(15, y, 4, CREAM)
        sp(15, y, 5, GOLD)
    sp(15, 0, 3, GOLD_D)
    sp(15, -1, 6, BLACK)
    sp(15, 1, 6, BLACK)
    for side in (-1, 1):
        sp(14, side * 2, 7, GOLD_D)

    # paddle wheels on both sides
    for side in (-1, 1):
        wy = side * 6
        for dx in range(-3, 4):
            for dz in range(-3, 4):
                d = math.hypot(dx, dz)
                if 2.1 <= d <= 3.1:
                    sp(3 + dx, wy, 2 + dz, RED if (dx + dz) % 2 else WOOD_D)
                elif d < 1.1:
                    sp(3 + dx, wy, 2 + dz, WOOD)
        sp(3, wy, 2, GOLD_D)

    # stern cabin
    for x in range(-11, -5):
        for y in range(-3, 4):
            for z in range(5, 9):
                if not (x in (-11, -6) or abs(y) == 3):
                    continue
                c = WOOD_L
                if z == 8:
                    c = RED_D
                elif z in (6, 7) and abs(y) == 3 and x in (-10, -9, -8, -7):
                    c = GLASS
                elif x == -6 and y == 0 and z in (5, 6):
                    c = WOOD_D
                sp(x, y, z, c)
    for x in range(-12, -4):
        for y in range(-4, 5):
            sp(x, y, 9, RED if (x + y) % 2 else RED_D)
    for y in range(-4, 5):
        sp(-12, y, 10, GOLD_D)
        sp(-5, y, 10, GOLD_D)

    # lawn deck
    for x in range(-4, 5):
        for y in range(-3, 4):
            if abs(y) <= 2 and not (x == 1 and y == 0):
                sp(x, y, 5, GREEN if (x + y) % 2 else GREEN_D)

    # main mast + crow's nest
    for z in range(5, 23):
        sp(1, 0, z, WOOD_L if z % 4 else WOOD)
        sp(1, 1, z, WOOD)
    for x in range(0, 3):
        for y in range(-1, 3):
            if x in (0, 2) or y in (-1, 2):
                sp(x, y, 16, WOOD_D)
    # yard + sail (plane at x=1, y=-6..6, z=7..17) with straw-hat emblem
    for y in range(-6, 7):
        sp(1, y, 18, WOOD_D)
        sp(1, y, 6, WOOD_D)
    for r, row in enumerate(SAIL_ART):
        z = 17 - r
        for c, ch in enumerate(row):
            if ch == ".":
                continue
            color = {"W": SAIL, "Y": GOLD, "y": GOLD_D, "R": RED}[ch]
            if (c + r) % 7 == 0:
                color = shade(color, 0.94)
            sp(1, -6 + c, z, color)
    # masthead flag
    for dx in range(-3, 0):
        sp(1 + dx, 0, 21, BLACK if dx < -1 else RED)
    sp(1, 0, 23, GOLD)

    # crew on deck (tiny straw-hatted figures)
    crew = ((-3, 2, RED), (-2, -2, GREEN), (3, 3, BLUE),
            (4, -2, (236, 130, 40)), (5, 1, RED_D))
    for cx, cy, shirt in crew:
        base = 6 if -4 <= cx <= 4 and abs(cy) <= 2 else 5
        sp(cx, cy, base, (46, 52, 70))
        sp(cx, cy, base + 1, shirt)
        sp(cx, cy, base + 2, SKIN)
        sp(cx, cy, base + 3, GOLD if (cx + cy) % 2 else GOLD_D)
        sp(cx - 1, cy, base + 3, GOLD_D)
        sp(cx + 1, cy, base + 3, GOLD_D)


def build(frame):
    VOXELS.clear()
    SEA_TOP.clear()
    build_sea()
    build_castle_island(*ISLAND)
    build_ship(frame)


def water_color(x, y, frame):
    sx, sy = SHIP
    # wake trailing behind the ship (-x) and bow foam (+x)
    if sx - 29 <= x <= sx - 11:
        center = sy + 1.4 * math.sin(x * 0.35 + frame * 0.06)
        behind = x - (sx - 29)
        if abs(y - center) < 1.2 + behind * 0.08 and ((x + frame // 5) % 4 < 2):
            return FOAM
    if sx + 12 <= x <= sx + 20 and abs(y - sy) < 2.5:
        if (x * 13 + y * 7 + frame // 3) % 5 == 0:
            return FOAM
    ph = math.sin(x * 0.55 + y * 0.45 + frame * 0.14)
    if (x * 31 + y * 17 + frame // 3) % 97 == 0:
        return FOAM
    if ph > 0.6:
        return WATER_L
    if ph < -0.35:
        return shade(WATER_D, 0.88)
    return WATER if ph > 0 else WATER_D


def face_visible(nx, ny, nz, th):
    rx, ry = rot(nx, ny, th)
    return rx + ry + nz > 0


def face_shade(nx, ny, th):
    rx, ry = rot(nx, ny, th)
    return 0.78 if (rx - ry) > 0 else 0.62


def render(path, frame=0):
    th = 2 * math.pi * frame / FRAMES
    build(frame)

    img = Image.new("RGB", (W, H), (174, 205, 232))
    draw = ImageDraw.Draw(img, "RGBA")
    for i in range(H):
        t = i / H
        draw.line([(0, i), (W, i)],
                  fill=(int(168 + 60 * t), int(200 + 45 * t), int(232 + 20 * t)))

    for key in sorted(VOXELS, key=lambda v: depth(*v, th)):
        x, y, z = key
        color = water_color(x, y, frame) if key in SEA_TOP else VOXELS[key]
        corners = [proj(x, y, z + 1, th), proj(x + 1, y, z + 1, th),
                   proj(x + 1, y + 1, z + 1, th), proj(x, y + 1, z + 1, th),
                   proj(x, y, z, th), proj(x + 1, y, z, th),
                   proj(x + 1, y + 1, z, th), proj(x, y + 1, z, th)]
        faces = (
            ((4, 5, 6, 7), (0, 0, -1)),
            ((0, 3, 7, 4), (-1, 0, 0)),
            ((1, 2, 6, 5), (1, 0, 0)),
            ((0, 1, 5, 4), (0, -1, 0)),
            ((2, 3, 7, 6), (0, 1, 0)),
            ((0, 1, 2, 3), (0, 0, 1)),
        )
        for pts_id, (nx, ny, nz) in faces:
            if not face_visible(nx, ny, nz, th):
                continue
            f = 1.0 if nz == 1 else face_shade(nx, ny, th)
            fill = shade(color, f)
            draw.polygon([corners[i] for i in pts_id], fill=fill,
                         outline=shade(fill, 0.78))

    draw_gulls(draw, frame)
    draw_panel(draw, len(VOXELS), frame, th)
    img.save(path)
    return img


def draw_gulls(draw, frame):
    for i, (x0, y0, sp, ph) in enumerate(((0.18, 0.2, 0.0035, 0.0),
                                          (0.62, 0.13, 0.0026, 2.1),
                                          (0.4, 0.3, 0.0031, 4.0))):
        gx = (x0 + frame * sp) % 1.15 * W - 0.07 * W
        gy = y0 * H + 26 * math.sin(frame * 0.045 + ph)
        flap = 7 * math.sin(frame * 0.5 + ph)
        draw.line([(gx - 13, gy - flap), (gx - 3, gy), (gx, gy + 4)],
                  fill=GULL + (215,), width=3)
        draw.line([(gx, gy + 4), (gx + 3, gy), (gx + 13, gy - flap)],
                  fill=GULL + (215,), width=3)


def _font(size, bold=True):
    names = (["NotoSansMono-Bold.ttf", "DejaVuSansMono-Bold.ttf",
              "LiberationMono-Bold.ttf"] if bold else
             ["NotoSansMono-Regular.ttf", "DejaVuSansMono.ttf",
              "LiberationMono-Regular.ttf"])
    bases = ("/usr/share/fonts/noto/", "/usr/share/fonts/truetype/dejavu/",
             "/usr/share/fonts/truetype/liberation/")
    for name in names:
        for base in bases:
            try:
                return ImageFont.truetype(base + name, size)
            except OSError:
                continue
    return ImageFont.load_default()


def draw_panel(draw, nvox, frame, th):
    px, py, pw, ph = 24, 24, 300, 430
    draw.rounded_rectangle([px, py, px + pw, py + ph], 10, fill=(30, 34, 40, 225))
    draw.text((px + 18, py + 14), "Controls", font=_font(19), fill=(235, 238, 242))
    t_sec = int(frame / FPS)
    clock = f"17:{40 + t_sec // 60:02d}" if 40 + t_sec // 60 < 60 else "18:00"
    sliders = (("Time", clock), ("Waves", f"{0.5 + 0.3 * math.sin(frame * 0.06):.2f}"),
               ("Wind", f"{0.4 + 0.2 * math.sin(frame * 0.04 + 1.5):.2f}"))
    y = py + 52
    for i, (label, val) in enumerate(sliders):
        draw.text((px + 18, y), label, font=_font(15, False), fill=(210, 215, 222))
        draw.text((px + pw - 58, y), val, font=_font(14, False), fill=(170, 178, 188))
        y += 22
        draw.rounded_rectangle([px + 18, y, px + pw - 18, y + 8], 4, fill=(60, 66, 76))
        pos = 0.5 + 0.45 * math.sin(frame * 0.02 + i * 1.7)
        knob = px + 60 + 170 * max(0.0, min(1.0, pos))
        draw.ellipse([knob - 7, y - 4, knob + 7, y + 12], fill=(255, 105, 135))
        y += 34
    for label, on in (("Auto-rotate", True), ("Shadows", True),
                      ("Water anim", True), ("Wind", True)):
        box = [px + 18, y, px + 32, y + 14]
        draw.rounded_rectangle(box, 3, fill=(45, 120, 235) if on else (60, 66, 76))
        if on:
            draw.line([(px + 21, y + 7), (px + 25, y + 11), (px + 30, y + 3)],
                      fill=(255, 255, 255), width=2)
        draw.text((px + 42, y - 3), label, font=_font(14, False), fill=(210, 215, 222))
        y += 26
    y += 8
    for i, label in enumerate(("1 Ship", "2 Lion", "3 Sail", "4 Isle")):
        bx = px + 18 + (i % 2) * 140
        by = y + (i // 2) * 34
        active = i == (frame // 220) % 4
        draw.rounded_rectangle([bx, by, bx + 128, by + 26], 5,
                               fill=(45, 120, 235) if active else (52, 58, 68))
        draw.text((bx + 12, by + 4), label, font=_font(14, False), fill=(215, 220, 228))
    draw.text((px + 18, py + ph - 34), f"voxels: {nvox}",
              font=_font(13, False), fill=(170, 178, 188))
    draw.text((px + 138, py + ph - 34), f"orbit: {int(math.degrees(th)) % 360}°",
              font=_font(13, False), fill=(170, 178, 188))
    draw.text((px + 235, py + ph - 34), f"fps: {FPS}",
              font=_font(13, False), fill=(170, 178, 188))
    draw.text((W - 470, 30), "STRAW HAT VOYAGE", font=_font(27),
              fill=(255, 255, 255))
    draw.text((W - 470, 68), "L O C A L   A I   A R T   ·   V O X E L   D I O R A M A",
              font=_font(12, False), fill=(240, 248, 255))
    bar = [W - 470, 104, W - 60, 110]
    draw.rounded_rectangle(bar, 3, fill=(40, 52, 70, 180))
    head = W - 470 + int(410 * frame / FRAMES)
    draw.rounded_rectangle([W - 470, 104, head, 110], 3, fill=(246, 198, 69))


if __name__ == "__main__":
    argv = sys.argv[1:]
    if argv and argv[0] == "--range":
        lo, hi = int(argv[1]), int(argv[2])
        outdir = argv[argv.index("--outdir") + 1] if "--outdir" in argv else "frames"
        import os
        import time
        os.makedirs(outdir, exist_ok=True)
        t0 = time.time()
        for f in range(lo, hi + 1):
            render(f"{outdir}/f{f:04d}.png", f)
        dt = time.time() - t0
        print(f"frames {lo}..{hi}: {dt:.1f}s ({dt / (hi - lo + 1):.2f}s/frame)")
    else:
        out = argv[0] if argv else "scene.png"
        frame = int(argv[1]) if len(argv) > 1 else 0
        render(out, frame)
        print(f"wrote {out} with {len(VOXELS)} voxels")
