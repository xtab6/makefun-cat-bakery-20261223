#!/usr/bin/env python3
"""A cat secretly running a Christmas bakery.

Pure-stdlib deterministic renderer: draws the whole storybook scene with
scanline spans on a 2x supersampled canvas, box-downscales to 1024x1024,
and writes a PNG with zlib. No Pillow (the grader image lacks it), no
network, no bundled image asset.
"""
import math
import os
import random
import struct
import zlib

S = 2                 # supersample factor
W = H = 1024
CW = CH = W * S
buf = bytearray(CW * CH * 3)
INK = (58, 32, 24)


def C(hexs):
    return tuple(int(hexs[i:i + 2], 16) for i in (1, 3, 5))


def blend(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def span(y, x0, x1, col):
    if y < 0 or y >= CH:
        return
    x0 = max(0, int(x0)); x1 = min(CW - 1, int(x1))
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def rect(x, y, w, h, col):
    for yy in range(int(y * S), int((y + h) * S)):
        span(yy, x * S, (x + w) * S - 1, col)


def rrect(x, y, w, h, r, col):
    for yy in range(int(y * S), int((y + h) * S)):
        ly = yy / S
        dy = 0.0
        if ly < y + r:
            dy = (y + r) - ly
        elif ly > y + h - r:
            dy = ly - (y + h - r)
        dx = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0.0
        span(yy, (x + dx) * S, (x + w - dx) * S - 1, col)


def ell(cx, cy, rx, ry, col):
    for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
        ly = (yy / S - cy) / ry
        if abs(ly) > 1:
            continue
        dx = rx * math.sqrt(1 - ly * ly)
        span(yy, (cx - dx) * S, (cx + dx) * S - 1, col)


def circ(cx, cy, r, col):
    ell(cx, cy, r, r, col)


def poly(pts, col):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
        ly = yy / S
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= ly < y2) or (y2 <= ly < y1):
                xs.append(x1 + (ly - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, xs[i] * S, xs[i + 1] * S - 1, col)


def line(x1, y1, x2, y2, w, col):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * 2))
    for i in range(steps + 1):
        t = i / steps
        circ(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, col)


def outline_ell(cx, cy, rx, ry, col, w=5):
    ell(cx, cy, rx + w, ry + w, INK)
    ell(cx, cy, rx, ry, col)


def outline_rrect(x, y, w, h, r, col, lw=5):
    rrect(x - lw, y - lw, w + 2 * lw, h + 2 * lw, r + lw, INK)
    rrect(x, y, w, h, r, col)


def outline_poly(pts, col, lw=5):
    poly(pts, col)
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        line(a[0], a[1], b[0], b[1], lw, INK)


def star(cx, cy, r, col, rot=-math.pi / 2):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.45
        a = rot + i * math.pi / 5
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    poly(pts, col)


FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001",
    "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01110 10001 10000 10000 10000 10001 01110",
    "D": "11100 10010 10001 10001 10001 10010 11100",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01110 10001 10000 10111 10001 10001 01111",
    "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "01110 00100 00100 00100 00100 00100 01110",
    "K": "10001 10010 10100 11000 10100 10010 10001",
    "L": "10000 10000 10000 10000 10000 10001 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001",
    "N": "10001 11001 10101 10011 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110",
    "P": "11110 10001 10001 11110 10000 10000 10000",
    "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110",
    "Y": "10001 10001 01010 00100 00100 00100 00100",
    "-": "00000 00000 00000 01110 00000 00000 00000",
    "!": "00100 00100 00100 00100 00100 00000 00100",
    " ": "00000 00000 00000 00000 00000 00000 00000",
}


def text(s, cx, y, px, col):
    w = len(s) * 6 * px - px
    x = cx - w / 2
    for ch in s:
        rows = FONT[ch].split()
        for r, row in enumerate(rows):
            for c, bit in enumerate(row):
                if bit == "1":
                    rect(x + c * px, y + r * px, px, px, col)
        x += 6 * px


def paw(cx, cy, s, col, ang=0.0):
    ca, sa = math.cos(ang), math.sin(ang)
    def rot(dx, dy):
        return cx + dx * ca - dy * sa, cy + dx * sa + dy * ca
    x, y = rot(0, 4 * s)
    ell(x, y, 9 * s, 7 * s, col)
    for dx, dy in ((-10, -4), (-3.5, -8), (3.5, -8), (10, -4)):
        x, y = rot(dx * s, dy * s)
        ell(x, y, 3.4 * s, 4.4 * s, col)


def garland(x0, x1, y, sag, bulbs=True):
    cols = [C("#e8452c"), C("#f6b73c"), C("#3fae6a"), C("#4a90d9"), C("#f2e3c6")]
    for i in range(61):
        t = i / 60
        x = x0 + (x1 - x0) * t
        yy = y + sag * 4 * t * (1 - t)
        circ(x, yy, 5, C("#1e5c3a"))
    if bulbs:
        for i in range(13):
            t = i / 12
            x = x0 + (x1 - x0) * t
            yy = y + sag * 4 * t * (1 - t)
            circ(x, yy + 13, 11, blend(cols[i % 5], C("#ffffff"), 0.25))
            circ(x, yy + 13, 7.5, cols[i % 5])
            circ(x - 2.5, yy + 10, 2.2, C("#ffffff"))


def jar(x, y, col, lid=C("#b03a2e")):
    outline_rrect(x, y, 44, 62, 10, C("#f3e2c2"), 4)
    rrect(x + 5, y + 22, 34, 35, 7, col)
    rrect(x - 2, y - 10, 48, 14, 5, lid)


def loaf(x, y, s=1.0, col=C("#d99a4e")):
    outline_ell(x, y, 42 * s, 24 * s, col, 4)
    for dx in (-22, 0, 22):
        line(x + dx * s - 7 * s, y - 12 * s, x + dx * s + 7 * s, y - 4 * s, 5 * s, C("#a96a2c"))


def pie(x, y, s=1.0):
    outline_ell(x, y, 40 * s, 20 * s, C("#c8ccd2"), 4)
    ell(x, y - 4 * s, 34 * s, 16 * s, C("#e0a458"))
    for dx in (-20, 0, 20):
        line(x + dx * s, y - 17 * s, x + dx * s, y + 8 * s, 5 * s, C("#b97a33"))
    line(x - 30 * s, y - 5 * s, x + 30 * s, y - 5 * s, 5 * s, C("#b97a33"))
    circ(x, y - 8 * s, 5 * s, C("#c0392b"))


def gingerbread_man(x, y, s=1.0):
    col = C("#a85f2a")
    circ(x, y - 26 * s, 15 * s, INK); circ(x, y - 26 * s, 12 * s, col)
    rrect(x - 12 * s, y - 14 * s, 24 * s, 34 * s, 9 * s, col)
    line(x - 10 * s, y - 6 * s, x - 30 * s, y + 8 * s, 13 * s, col)
    line(x + 10 * s, y - 6 * s, x + 30 * s, y + 8 * s, 13 * s, col)
    line(x - 6 * s, y + 16 * s, x - 16 * s, y + 38 * s, 13 * s, col)
    line(x + 6 * s, y + 16 * s, x + 16 * s, y + 38 * s, 13 * s, col)
    circ(x - 4.5 * s, y - 29 * s, 2 * s, C("#ffffff"))
    circ(x + 4.5 * s, y - 29 * s, 2 * s, C("#ffffff"))
    for dy in (-4, 6, 16):
        circ(x, y + dy * s, 2.6 * s, C("#e8452c"))


def cupcake(x, y, s=1.0, frost=C("#f6c6d8")):
    outline_poly([(x - 24 * s, y), (x + 24 * s, y), (x + 16 * s, y + 34 * s),
                  (x - 16 * s, y + 34 * s)], C("#c0392b"), 4)
    for dx in (-12, 0, 12):
        line(x + dx * s, y + 4 * s, x + dx * 0.7 * s, y + 30 * s, 3.5 * s, C("#f2e3c6"))
    ell(x, y - 6 * s, 27 * s, 17 * s, frost)
    ell(x, y - 20 * s, 18 * s, 13 * s, frost)
    circ(x, y - 34 * s, 7 * s, C("#c0392b"))
    circ(x - 2 * s, y - 37 * s, 2 * s, C("#ffffff"))


def croissant(x, y, s=1.0):
    for dx, r in ((-34, 13), (-18, 19), (0, 23), (18, 19), (34, 13)):
        outline_ell(x + dx * s, y - abs(dx) * 0.12 * s, r * s, r * 0.78 * s,
                    C("#e2a24f"), 3.5)
    for dx in (-18, 0, 18):
        line(x + dx * s, y - 16 * s, x + dx * s, y + 12 * s, 4 * s, C("#b97a33"))


def ginger_house(x, y, s=1.0):
    outline_rrect(x - 42 * s, y - 46 * s, 84 * s, 66 * s, 6 * s, C("#9c5a28"), 4)
    outline_poly([(x - 54 * s, y - 44 * s), (x, y - 96 * s), (x + 54 * s, y - 44 * s)],
                 C("#7c421c"), 4)
    for dx in (-36, -18, 0, 18, 36):
        circ(x + dx * s, y - 44 * s + abs(dx) * 0.55 * s, 6 * s, C("#ffffff"))
    rrect(x - 13 * s, y - 26 * s, 26 * s, 46 * s, 10 * s, C("#5d3418"))
    circ(x + 6 * s, y - 4 * s, 3 * s, C("#f6b73c"))
    for dx in (-28, 28):
        rrect(x + dx * s - 9 * s, y - 34 * s, 18 * s, 18 * s, 3 * s, C("#ffd97a"))
    for dx, col in ((-30, "#e8452c"), (-10, "#3fae6a"), (10, "#f6b73c"), (30, "#4a90d9")):
        circ(x + dx * s, y - 58 * s, 4.5 * s, C(col))


def draw():
    rng = random.Random(20261223)
    # --- room -------------------------------------------------------------
    top, bot = C("#173f36"), C("#2c5f4c")
    for yy in range(0, int(768 * S)):
        span(yy, 0, CW - 1, blend(top, bot, yy / (768 * S)))
    rect(0, 700, 1024, 68, C("#1d4a3c"))
    rect(0, 700, 1024, 8, C("#d9b878"))
    # warm glow behind the cat
    for r, t in ((430, 0.10), (350, 0.13), (275, 0.16), (205, 0.18)):
        ell(512, 430, r, r * 0.92, blend(C("#2c5f4c"), C("#f6b73c"), t + 0.08))
    # floor
    for yy in range(int(768 * S), CH):
        span(yy, 0, CW - 1, blend(C("#8a5a33"), C("#5d3a1f"),
                                  (yy / S - 768) / 256))
    for i in range(9):
        x = i * 128
        line(x, 768, x - 60 + i * 15, 1024, 5, C("#4a2c15"))
    line(0, 830, 1024, 830, 4, C("#6e4525"))
    line(0, 925, 1024, 925, 4, C("#6e4525"))
    rect(0, 760, 1024, 10, C("#3a2413"))

    # --- snowy arched window, left ---------------------------------------
    outline_rrect(48, 118, 292, 398, 90, C("#f2e3c6"), 6)
    rrect(70, 140, 248, 354, 74, C("#16283f"))
    for _ in range(90):
        circ(rng.uniform(84, 304), rng.uniform(152, 430), rng.uniform(1.6, 3.6),
             C("#ffffff"))
    circ(258, 205, 34, C("#f7ecc8"))
    circ(244, 196, 30, C("#16283f"))
    poly([(70, 494), (70, 430), (150, 388), (230, 430), (318, 398), (318, 494)],
         C("#dfeaf2"))
    poly([(96, 440), (150, 404), (204, 440)], C("#7c421c"))
    rect(112, 440, 76, 42, C("#274b63"))
    rrect(136, 452, 22, 22, 3, C("#ffd97a"))
    line(194, 140, 194, 494, 10, C("#f2e3c6"))
    line(70, 318, 318, 318, 10, C("#f2e3c6"))
    # wreath on the window
    for a in range(0, 360, 15):
        circ(194 + 44 * math.cos(math.radians(a)),
             238 + 44 * math.sin(math.radians(a)), 15, C("#1e5c3a"))
    for a in range(0, 360, 45):
        circ(194 + 44 * math.cos(math.radians(a + 20)),
             238 + 44 * math.sin(math.radians(a + 20)), 5.5, C("#e8452c"))
    poly([(178, 282), (194, 268), (210, 282), (202, 302), (194, 290),
          (186, 302)], C("#c0392b"))
    # CLOSED sign: the humans are away
    line(140, 452, 168, 478, 4, INK)
    line(248, 452, 220, 478, 4, INK)
    outline_rrect(118, 474, 152, 52, 10, C("#f7ecd2"), 5)
    text("CLOSED", 194, 488, 3.4, C("#b03a2e"))

    # --- clock: nearly midnight ------------------------------------------
    outline_ell(402, 196, 56, 56, C("#f7ecd2"), 6)
    for a in range(0, 360, 30):
        circ(402 + 44 * math.cos(math.radians(a)),
             196 + 44 * math.sin(math.radians(a)), 3.4, INK)
    line(402, 196, 402, 158, 7, INK)
    line(402, 196, 428, 178, 7, INK)
    circ(402, 196, 6, C("#c0392b"))

    # --- shelves + oven, right -------------------------------------------
    for sy in (196, 316):
        rect(688, sy, 292, 14, C("#6e4525"))
        rect(688, sy + 14, 292, 6, C("#4a2c15"))
    jar(706, 128, C("#c0392b"))
    jar(762, 128, C("#e8a13a"), C("#1e5c3a"))
    loaf(872, 168, 0.95)
    gingerbread_man(950, 150, 0.85)
    ginger_house(758, 312, 0.82)
    pie(862, 292, 0.9)
    jar(922, 248, C("#7fb069"), C("#b03a2e"))
    # oven with glowing mouth
    outline_rrect(716, 420, 264, 300, 26, C("#33383f"), 6)
    rrect(716, 420, 264, 44, 20, C("#454c55"))
    for dx in (752, 848, 944):
        circ(dx, 442, 13, C("#22262c"))
        circ(dx, 442, 5, C("#c8ccd2"))
    rrect(748, 492, 200, 168, 70, C("#1c1f24"))
    ell(848, 600, 84, 58, C("#e8762c"))
    ell(848, 612, 60, 40, C("#f6a83c"))
    ell(848, 624, 36, 24, C("#ffd97a"))
    rect(772, 566, 152, 12, C("#22262c"))
    for dx in (-52, 0, 52):
        ell(848 + dx, 556, 24, 13, C("#e8b06a"))
    line(748, 492, 948, 492, 10, C("#c8ccd2"))
    # stockings over the oven
    for sx, col in ((752, "#c0392b"), (806, "#1e5c3a")):
        poly([(sx, 352), (sx + 34, 352), (sx + 34, 398), (sx + 52, 414),
              (sx + 44, 436), (sx + 16, 432), (sx, 412)], C(col))
        rect(sx - 3, 344, 40, 14, C("#ffffff"))

    # --- hanging sign + string lights ------------------------------------
    garland(20, 500, 26, 54)
    garland(524, 1004, 26, 54)
    line(388, 0, 420, 44, 5, INK)
    line(636, 0, 604, 44, 5, INK)
    outline_rrect(356, 42, 312, 64, 14, C("#6e4525"), 5)
    text("MERRY", 512, 54, 3.2, C("#ffd97a"))
    text("CRUMB-MAS", 512, 80, 3.2, C("#f7ecd2"))

    # --- the cat, caught in charge ---------------------------------------
    tail = [(402, 662), (330, 680), (288, 662), (278, 624)]
    for i in range(len(tail) - 1):
        line(tail[i][0], tail[i][1], tail[i + 1][0], tail[i + 1][1], 42, INK)
    for i in range(len(tail) - 1):
        line(tail[i][0], tail[i][1], tail[i + 1][0], tail[i + 1][1], 30,
             C("#e8893a"))
    for x, y in ((322, 672), (288, 650)):
        circ(x, y, 12, C("#c96a24"))
    circ(279, 620, 14, C("#f7ecd2"))
    # torso + apron
    outline_ell(512, 590, 128, 128, C("#e8893a"), 6)
    outline_poly([(442, 500), (582, 500), (612, 676), (412, 676)],
                 C("#b03a2e"), 5)
    poly([(442, 500), (582, 500), (592, 560), (432, 560)], C("#c8452f"))
    line(462, 500, 486, 452, 16, C("#b03a2e"))
    line(562, 500, 538, 452, 16, C("#b03a2e"))
    rrect(472, 592, 80, 58, 12, C("#f7ecd2"))
    paw(512, 620, 1.15, C("#b03a2e"))
    # right arm piping a cake
    line(596, 548, 672, 600, 52, INK)
    line(596, 548, 672, 600, 40, C("#e8893a"))
    # ears
    outline_poly([(402, 336), (362, 196), (486, 258)], C("#e8893a"), 6)
    outline_poly([(622, 336), (662, 196), (538, 258)], C("#e8893a"), 6)
    poly([(414, 306), (390, 232), (460, 270)], C("#f2a7a7"))
    poly([(610, 306), (634, 232), (564, 270)], C("#f2a7a7"))
    # head
    outline_ell(512, 368, 138, 122, C("#f09a45"), 6)
    for dx in (-52, 0, 52):
        line(512 + dx, 258, 512 + dx, 292, 11, C("#c96a24"))
    ell(512, 428, 78, 52, C("#fbe8cd"))
    # chef hat with holly
    for cx, cy, r in ((448, 238, 52), (512, 214, 62), (576, 238, 52)):
        outline_ell(cx, cy, r, r * 0.82, C("#ffffff"), 5)
    outline_rrect(432, 244, 160, 44, 14, C("#f2f2f2"), 5)
    circ(584, 252, 9, C("#e8452c")); circ(598, 262, 8, C("#e8452c"))
    ell(566, 240, 16, 8, C("#1e5c3a")); ell(602, 244, 16, 8, C("#1e5c3a"))
    # wide caught-in-the-act eyes, looking straight at us
    for ex in (462, 562):
        outline_ell(ex, 366, 30, 36, C("#ffffff"), 5)
        circ(ex, 372, 17, C("#2e7d4f"))
        ell(ex, 374, 8, 14, C("#14181d"))
        circ(ex - 6, 362, 5, C("#ffffff"))
    line(424, 322, 486, 310, 9, C("#c96a24"))
    line(600, 322, 538, 310, 9, C("#c96a24"))
    # nose, little "o" mouth, whiskers
    poly([(496, 416), (528, 416), (512, 434)], C("#d95f6e"))
    outline_ell(512, 452, 13, 16, C("#7c2d2d"), 4)
    for sgn in (-1, 1):
        for dy, tilt in ((-8, -14), (4, 0), (16, 14)):
            line(512 + sgn * 52, 428 + dy, 512 + sgn * 138, 428 + dy + tilt,
                 4.5, C("#f7ecd2"))
    for sx in (420, 604):
        for dy in (0, 26, 52):
            line(sx, 396 + dy, sx + (26 if sx < 512 else -26), 404 + dy, 9,
                 C("#c96a24"))
    # left paw pressed to its lips: shhh
    line(428, 556, 446, 478, 52, INK)
    line(428, 556, 446, 478, 40, C("#e8893a"))
    outline_ell(458, 458, 30, 36, C("#f7ecd2"), 5)
    for dx in (-14, 0, 14):
        line(458 + dx, 432, 458 + dx, 452, 5, C("#d9a05a"))

    # --- counter ----------------------------------------------------------
    rect(76, 676, 872, 226, C("#5d3a1f"))
    outline_rrect(60, 638, 904, 52, 16, C("#8a5a33"), 6)
    rect(76, 676, 872, 10, C("#a96a2c"))
    # glass display full of holiday bakes
    outline_rrect(118, 706, 788, 168, 18, C("#f3e2c2"), 6)
    rect(118, 788, 788, 8, C("#d9b878"))
    ginger_house(212, 782, 0.78)
    cupcake(330, 742, 0.95)
    pie(438, 762, 0.95)
    gingerbread_man(548, 742, 0.9)
    croissant(668, 762, 0.95)
    cupcake(792, 742, 0.95, C("#bfe3c8"))
    loaf(212, 848, 0.85)
    pie(336, 850, 0.9)
    cupcake(452, 822, 0.9, C("#f6d8a8"))
    gingerbread_man(566, 830, 0.85)
    loaf(688, 848, 0.85, C("#c97e3a"))
    croissant(812, 850, 0.9)
    for gx in (176, 706):
        poly([(gx, 714), (gx + 26, 714), (gx - 6, 866), (gx - 30, 866)],
             blend(C("#f3e2c2"), C("#ffffff"), 0.55))
    garland(96, 928, 892, 34, bulbs=False)
    for i, col in enumerate(("#e8452c", "#f6b73c", "#3fae6a", "#4a90d9")):
        circ(190 + i * 215, 922, 10, C(col))

    # cake being piped, on the counter
    outline_rrect(632, 588, 166, 60, 10, C("#7c421c"), 5)
    rrect(632, 588, 166, 22, 9, C("#ffffff"))
    for dx in (656, 694, 732, 770):
        ell(dx, 614, 14, 17, C("#ffffff"))
    circ(748, 574, 14, C("#c0392b"))
    circ(742, 568, 4, C("#ffffff"))
    line(748, 562, 762, 544, 5, C("#1e5c3a"))
    # piping bag in the right paw, squeezing a swirl onto the cake
    outline_poly([(628, 498), (702, 514), (690, 606)], C("#f2f2f2"), 5)
    poly([(628, 498), (702, 514), (694, 546), (644, 532)], C("#f6c6d8"))
    outline_ell(676, 582, 28, 32, C("#f7ecd2"), 5)
    ell(694, 614, 16, 10, C("#ffffff"))
    ell(694, 602, 11, 8, C("#ffffff"))
    # tray of mince pies + rolling pin + flour, left of the cat
    outline_ell(252, 646, 104, 24, C("#c8ccd2"), 5)
    for dx in (-58, 0, 58):
        pie(252 + dx, 634, 0.72)
    line(120, 612, 300, 596, 26, C("#d9a05a"))
    line(104, 614, 132, 612, 16, C("#8a5a33"))
    line(288, 597, 316, 595, 16, C("#8a5a33"))
    for x, y, r in ((356, 648, 30), (396, 656, 22), (330, 660, 18)):
        ell(x, y, r, r * 0.32, C("#ffffff"))
    paw(378, 640, 0.9, C("#e8dcc4"), 0.4)
    paw(866, 652, 0.9, C("#e8dcc4"), -0.3)

    # --- foreground: flour sack, paw-print trail, mouse accomplice -------
    outline_poly([(96, 1024), (104, 918), (150, 884), (214, 884), (240, 930),
                  (236, 1024)], C("#e8d9b8"), 6)
    ell(172, 892, 58, 20, C("#ffffff"))
    text("FLOUR", 168, 946, 3.0, C("#8a5a33"))
    paw(168, 1002, 1.0, C("#c9a86a"))
    for x, y, a in ((330, 962, 0.3), (428, 990, -0.2), (540, 956, 0.25),
                    (648, 992, -0.25), (752, 958, 0.2)):
        paw(x, y, 1.25, C("#f3e8d2"), a)
    # tiny mouse in a Santa hat, carrying a cherry
    ell(896, 982, 44, 30, C("#9aa3ad"))
    circ(942, 962, 24, C("#9aa3ad"))
    circ(930, 940, 13, C("#9aa3ad")); circ(930, 940, 7, C("#f2a7a7"))
    circ(952, 960, 4, C("#14181d"))
    circ(964, 970, 5, C("#d95f6e"))
    poly([(918, 946), (952, 916), (966, 950)], C("#c0392b"))
    circ(952, 914, 9, C("#ffffff"))
    rect(914, 944, 52, 11, C("#ffffff"))
    line(856, 990, 796, 1006, 7, C("#d9a7a7"))
    circ(886, 946, 17, C("#c0392b"))
    circ(880, 940, 5, C("#ffffff"))
    line(886, 932, 900, 916, 5, C("#1e5c3a"))
    # drifting flour dust in the warm light
    for _ in range(70):
        circ(rng.uniform(120, 920), rng.uniform(180, 640),
             rng.uniform(1.4, 3.0), C("#fff6e0"))


def downscale_png():
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        r0 = (2 * y) * CW * 3
        r1 = (2 * y + 1) * CW * 3
        row = bytearray(W * 3)
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            o = 3 * x
            row[o] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            row[o + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2
            row[o + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2
        raw += row

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + chunk(b"IEND", b""))


def main():
    draw()
    png = downscale_png()
    out = os.environ.get("MAKEFUN_OUTPUT_DIR") or (
        "/output" if os.path.isdir("/output") else "output")
    os.makedirs(out, exist_ok=True)
    for name in os.listdir(out):          # clean contents, never the folder
        p = os.path.join(out, name)
        if os.path.isfile(p):
            os.remove(p)
    with open(os.path.join(out, "entry.png"), "wb") as fh:
        fh.write(png)


if __name__ == "__main__":
    main()
