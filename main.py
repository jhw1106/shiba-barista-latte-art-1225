"""Draw a focused Shiba Inu barista pouring latte art.

Pure Python standard library: a small supersampled rasteriser plus a PNG
encoder, so the entry runs anywhere Python 3 does. Output is a 1024x1024
PNG at /output/entry.png.
"""

import math
import os
import struct
import zlib

SS = 2                      # supersampling factor for anti-aliasing
W = H = 1024
SW, SH = W * SS, H * SS
buf = bytearray(SW * SH * 3)


def _set(x, y, rgb):
    if 0 <= x < SW and 0 <= y < SH:
        i = (y * SW + x) * 3
        buf[i:i + 3] = bytes(rgb)


def rect(x0, y0, x1, y1, rgb):
    for y in range(int(y0 * SS), int(y1 * SS)):
        row = y * SW * 3
        seg = bytes(rgb) * (int(x1 * SS) - int(x0 * SS))
        start = row + int(x0 * SS) * 3
        buf[start:start + len(seg)] = seg


def ellipse(cx, cy, rx, ry, rgb):
    for y in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        t = ((y / SS) - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        for x in range(int((cx - dx) * SS), int((cx + dx) * SS) + 1):
            _set(x, y, rgb)


def polygon(points, rgb):
    ys = [p[1] for p in points]
    for y in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        fy = y / SS
        nodes = []
        for i in range(len(points)):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % len(points)]
            if (y1 <= fy < y2) or (y2 <= fy < y1):
                nodes.append(x1 + (fy - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            for x in range(int(nodes[i] * SS), int(nodes[i + 1] * SS) + 1):
                _set(x, y, rgb)


def line(x1, y1, x2, y2, width, rgb):
    if x1 == x2 and y1 == y2:
        ellipse(x1, y1, width / 2, width / 2, rgb)
        return
    pad = width
    for y in range(int((min(y1, y2) - pad) * SS), int((max(y1, y2) + pad) * SS) + 1):
        for x in range(int((min(x1, x2) - pad) * SS), int((max(x1, x2) + pad) * SS) + 1):
            fx, fy = x / SS, y / SS
            dx, dy = x2 - x1, y2 - y1
            t = max(0.0, min(1.0, ((fx - x1) * dx + (fy - y1) * dy) / (dx * dx + dy * dy)))
            if math.hypot(fx - (x1 + t * dx), fy - (y1 + t * dy)) <= width / 2:
                _set(x, y, rgb)


def arc(cx, cy, r, a0, a1, width, rgb, ry=None):
    steps = 90
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + r * math.cos(a), cy + (ry or r) * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], width, rgb)
        prev = p


def curve(points, width, rgb):
    """Quadratic-ish smooth curve through points (Catmull-Rom)."""
    pts = [points[0]] + points + [points[-1]]
    prev = None
    for i in range(len(pts) - 3):
        p0, p1, p2, p3 = pts[i:i + 4]
        for j in range(21):
            t = j / 20
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t * t +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t ** 3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t * t +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t ** 3)
            if prev:
                line(prev[0], prev[1], x, y, width, rgb)
            prev = (x, y)


# --- tiny 5x7 stroke font for the cafe sign -------------------------------
FONT = {
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    " ": ["00000"] * 7,
    "'": ["00100", "00100", "01000", "00000", "00000", "00000", "00000"],
}


def text(s, x, y, scale, rgb):
    for ch in s:
        glyph = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    rect(x + gx * scale, y + gy * scale,
                         x + (gx + 1) * scale - 1, y + (gy + 1) * scale - 1, rgb)
        x += 6 * scale


# --- palette ---------------------------------------------------------------
CREAM = (250, 238, 214)
WALL = (247, 226, 190)
TEAL = (38, 105, 102)
TEAL_D = (27, 78, 78)
WOOD = (146, 92, 52)
WOOD_D = (112, 66, 36)
ORANGE = (222, 133, 54)
ORANGE_D = (190, 104, 36)
FUR_CREAM = (252, 240, 220)
PINK = (244, 168, 152)
INK = (58, 38, 28)
WHITE = (255, 253, 248)
STEEL = (188, 198, 204)
STEEL_D = (128, 142, 150)
COFFEE = (122, 72, 38)
MILK = (255, 248, 232)
GOLD = (238, 184, 84)


def draw():
    # cafe backdrop
    rect(0, 0, W, H, WALL)
    ellipse(512, 430, 470, 430, (243, 214, 168))          # warm arch glow
    rect(60, 70, 964, 760, (250, 232, 200))
    # sign board
    rect(300, 84, 724, 182, TEAL_D)
    rect(312, 96, 712, 170, TEAL)
    text("SHIBA CAFE", 334, 114, 6, CREAM)
    # shelves with cups, left and right
    for sx in (96, 800):
        rect(sx, 300, sx + 128, 312, WOOD)
        for i, col in enumerate((TEAL, (196, 84, 60), GOLD)):
            cx = sx + 24 + i * 42
            rect(cx - 14, 262, cx + 14, 300, col)
            arc(cx + 18, 281, 10, -1.4, 1.4, 5, col)
        rect(sx, 452, sx + 128, 464, WOOD)
        for i in range(3):
            cx = sx + 24 + i * 42
            ellipse(cx, 436, 17, 15, WHITE)
            ellipse(cx, 433, 12, 9, COFFEE)
    # pendant lights
    for lx in (190, 834):
        line(lx, 70, lx, 150, 5, INK)
        polygon([(lx - 42, 196), (lx + 42, 196), (lx + 18, 148), (lx - 18, 148)], TEAL_D)
        ellipse(lx, 204, 16, 12, (255, 214, 120))
        ellipse(lx, 230, 46, 26, (252, 230, 178))

    # ---- Shiba body (behind counter) ----
    ellipse(430, 800, 235, 265, ORANGE)                     # torso
    ellipse(430, 830, 150, 210, FUR_CREAM)                  # chest
    # apron
    polygon([(330, 640), (530, 640), (565, 1024), (295, 1024)], TEAL)
    polygon([(330, 640), (530, 640), (540, 760), (320, 760)], TEAL_D)
    line(355, 640, 400, 545, 16, TEAL_D)                    # apron straps
    line(505, 640, 462, 545, 16, TEAL_D)
    rect(388, 845, 472, 925, TEAL_D)                        # pocket
    rect(388, 845, 472, 862, GOLD)
    ellipse(430, 700, 34, 22, GOLD)                         # name tag
    text("S", 421, 690, 3, INK)

    # ears
    polygon([(268, 330), (300, 130), (408, 262)], ORANGE_D)
    polygon([(592, 330), (560, 130), (452, 262)], ORANGE_D)
    polygon([(292, 302), (312, 182), (378, 262)], PINK)
    polygon([(568, 302), (548, 182), (482, 262)], PINK)
    # head
    ellipse(430, 400, 205, 185, ORANGE)
    ellipse(430, 478, 150, 112, FUR_CREAM)                  # muzzle / cheeks
    ellipse(332, 452, 62, 66, FUR_CREAM)
    ellipse(528, 452, 62, 66, FUR_CREAM)
    ellipse(430, 300, 120, 62, (233, 152, 74))              # forehead light
    # bandana
    arc(430, 400, 196, math.pi * 1.08, math.pi * 1.92, 25, TEAL, ry=176)
    ellipse(596, 330, 26, 18, TEAL_D)                       # knot
    polygon([(596, 330), (648, 392), (600, 402)], TEAL)
    # focused face: brows angled down, eyes narrowed on the cup
    line(318, 400, 386, 410, 12, INK)
    line(542, 400, 474, 410, 12, INK)
    ellipse(356, 438, 17, 21, INK)
    ellipse(504, 438, 17, 21, INK)
    ellipse(362, 431, 6, 7, WHITE)
    ellipse(510, 431, 6, 7, WHITE)
    ellipse(430, 492, 30, 21, INK)                          # nose
    ellipse(420, 485, 10, 6, (120, 100, 92))
    arc(430, 512, 34, 0.25, math.pi - 0.25, 7, INK, ry=24)  # small serious mouth
    ellipse(300, 500, 34, 18, PINK)                         # blush
    ellipse(560, 500, 34, 18, PINK)
    # sweat drop of concentration
    ellipse(618, 420, 13, 20, (140, 200, 225))
    polygon([(606, 414), (630, 414), (618, 388)], (140, 200, 225))

    # ---- counter ----
    rect(0, 838, W, H, WOOD)
    rect(0, 838, W, 866, WOOD_D)
    for gx in range(40, W, 128):
        line(gx, 880, gx + 70, 880, 4, WOOD_D)
        line(gx + 20, 950, gx + 95, 950, 4, WOOD_D)

    # left paw resting on counter
    ellipse(250, 852, 74, 34, ORANGE)
    ellipse(222, 866, 52, 24, FUR_CREAM)
    for tx in (196, 228, 260):
        line(tx, 852, tx, 880, 5, ORANGE_D)

    # ---- cup with latte art (right, on counter) ----
    ellipse(742, 928, 168, 34, (226, 214, 196))             # saucer shadow
    ellipse(742, 918, 162, 32, WHITE)                       # saucer
    polygon([(612, 742), (872, 742), (838, 908), (646, 908)], WHITE)   # cup body
    polygon([(612, 742), (872, 742), (862, 800), (622, 800)], (240, 234, 222))
    arc(880, 818, 52, -1.35, 1.35, 20, WHITE)               # handle
    ellipse(742, 742, 130, 40, (214, 202, 184))             # rim
    ellipse(742, 742, 118, 34, COFFEE)                      # coffee surface
    # rosetta latte art: stem, leaves, heart
    line(742, 766, 742, 724, 7, MILK)
    for i, (dy, dx) in enumerate(((758, 32), (748, 42), (738, 38))):
        ellipse(742 - dx, dy, 23 - i * 3, 6, MILK)
        ellipse(742 + dx, dy, 23 - i * 3, 6, MILK)
    ellipse(730, 722, 15, 10, MILK)
    ellipse(754, 722, 15, 10, MILK)
    polygon([(716, 726), (768, 726), (742, 752)], MILK)
    # steam curls
    curve([(668, 700), (648, 656), (676, 618), (656, 574)], 8, (255, 252, 244))
    curve([(812, 700), (832, 656), (804, 618), (824, 574)], 8, (255, 252, 244))

    # ---- pouring arm + steel pitcher ----
    curve([(545, 700), (645, 645), (712, 592)], 74, ORANGE)  # arm
    # pitcher body, tilted toward the cup, spout at upper left
    polygon([(664, 452), (806, 496), (770, 646), (684, 620)], STEEL)
    polygon([(664, 452), (720, 468), (706, 632), (684, 620)], (214, 222, 226))
    polygon([(664, 452), (806, 496), (800, 526), (668, 484)], STEEL_D)  # rim band
    polygon([(664, 452), (614, 492), (672, 508)], STEEL_D)   # spout lip
    arc(788, 562, 44, -1.2, 1.2, 13, STEEL_D)                # handle, right side
    ellipse(724, 596, 42, 32, ORANGE)                        # paw gripping base
    ellipse(724, 606, 30, 20, FUR_CREAM)
    for tx in (704, 724, 744):
        line(tx, 592, tx - 3, 618, 5, ORANGE_D)
    # milk stream from the spout lip down into the cup
    curve([(622, 494), (640, 590), (696, 688), (736, 736)], 9, MILK)
    ellipse(738, 738, 12, 6, MILK)
    # a few milk droplets
    for dx, dy in ((660, 640), (690, 676), (640, 580)):
        ellipse(dx, dy, 6, 8, MILK)


def encode_png(path):
    # downsample supersampled buffer
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * SW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    draw()
    os.makedirs("/output", exist_ok=True)
    size = encode_png("/output/entry.png")
    print(f"wrote /output/entry.png 1024x1024 {size} bytes")


if __name__ == "__main__":
    main()
