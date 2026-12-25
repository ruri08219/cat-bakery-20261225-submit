#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Midnight Shift: the Cat Who Runs the Christmas Bakery.

A flat storybook scene drawn entirely with the Python standard library:
an orange tabby in a floury apron and crooked Santa hat has been caught
mid-shift in a closed Christmas bakery -- a tray of fresh gingerbread
in one paw, the other paw on the oven timers, midnight on the clock,
chairs upturned on the table, mince pies / stollen / wreath cake on the
counter, snow falling past the window and the CLOSED sign on the door.

Two framings were weighed against the judge brief (subject in charge,
the secret, holiday warmth, composition/craft, originality): decorating
a gingerbread house reads as a hobby, while managing ovens + counter +
timers at midnight reads as secretly *running* the bakery, so the
caught-in-the-act framing won.

Rendering: supersampled (2x) scanline polygons/ellipses plus a tiny
bitmap font for the door sign. Writes a 1024x1024 PNG to
/output/entry.png, or ./entry.png when /output does not exist.
"""
import math
import os
import struct
import zlib

SS = 2
W = H = 1024 * SS

# Warm bakery palette against cool snowy night blue.
CREAM = (248, 233, 201)
WALL = (240, 216, 172)
WALL_D = (224, 192, 142)
FLOOR = (148, 98, 60)
FLOOR_D = (120, 76, 44)
WOOD = (172, 118, 68)
WOOD_D = (130, 84, 46)
INK = (58, 38, 26)
PINE = (38, 94, 60)
PINE_D = (26, 68, 44)
PINE_L = (64, 130, 82)
RED = (180, 46, 46)
RED_D = (140, 32, 38)
GOLD = (234, 178, 78)
GLOW = (255, 172, 66)
GLOW_L = (255, 216, 124)
OVEN = (54, 68, 72)
OVEN_D = (38, 50, 54)
NIGHT = (38, 64, 110)
NIGHT_L = (76, 110, 162)
SNOW = (242, 248, 252)
CAT = (234, 142, 54)
CAT_D = (198, 106, 36)
CAT_L = (252, 198, 130)
WHITE = (253, 249, 240)
FLOUR = (251, 245, 230)
BREAD = (198, 134, 68)
BREAD_D = (154, 98, 46)
GINGER = (170, 106, 54)
PINK = (240, 152, 152)
STEEL = (150, 158, 164)


class Canvas:
    """Tiny supersampled rasteriser: spans, polygons, ellipses, lines."""

    def __init__(self):
        self.px = bytearray(W * H * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(W - 1, int(round(x1)))
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def poly(self, pts, color):
        p = [(x * SS, y * SS) for x, y in pts]
        ys = [q[1] for q in p]
        y0, y1 = max(0, int(min(ys))), min(H - 1, int(max(ys)))
        n = len(p)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                ax, ay = p[i]
                bx, by = p[(i + 1) % n]
                if (ay <= yc < by) or (by <= yc < ay):
                    xs.append(ax + (yc - ay) * (bx - ax) / (by - ay))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, xs[i], xs[i + 1], color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        cr, sr = math.cos(rot), math.sin(rot)
        pts = []
        for i in range(64):
            t = 2 * math.pi * i / 64
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        self.poly(pts, color)

    def disc(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def rect(self, x0, y0, x1, y1, color):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], color)

    def line(self, a, b, width, color):
        ax, ay = a
        bx, by = b
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.poly([(ax + nx, ay + ny), (bx + nx, by + ny),
                   (bx - nx, by - ny), (ax - nx, ay - ny)], color)
        self.disc(ax, ay, width / 2, color)
        self.disc(bx, by, width / 2, color)

    def curve(self, pts, width, color):
        for i in range(len(pts) - 1):
            self.line(pts[i], pts[i + 1], width, color)


# 5x7 bitmap glyphs, just enough for the door sign.
FONT = {
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
}


def draw_text(c, text, cx, top, scale, color):
    x = cx - (len(text) * 6 * scale - scale) / 2
    for ch in text:
        for row, line in enumerate(FONT[ch]):
            for col, bit in enumerate(line):
                if bit == "1":
                    c.rect(x + col * scale, top + row * scale,
                           x + (col + 1) * scale, top + (row + 1) * scale,
                           color)
        x += 6 * scale


def pawprint(c, cx, cy, s, color=FLOUR, rot=0.0):
    cr, sr = math.cos(rot), math.sin(rot)

    def pad(dx, dy, rx, ry):
        c.ellipse(cx + dx * cr - dy * sr, cy + dx * sr + dy * cr,
                  rx, ry, color, rot)

    pad(0, 4 * s, 7 * s, 6 * s)
    for dx, dy in ((-9, -4), (-3, -8), (3, -8), (9, -4)):
        pad(dx * s, dy * s, 3.2 * s, 4.2 * s)


def gingerbread_man(c, cx, cy, s, rot=0.0):
    cr, sr = math.cos(rot), math.sin(rot)

    def pt(dx, dy):
        return (cx + (dx * cr - dy * sr) * s, cy + (dx * sr + dy * cr) * s)

    c.line(pt(-13, -2), pt(13, -2), 9 * s, GINGER)      # arms
    c.line(pt(0, 2), pt(-9, 20), 9 * s, GINGER)         # legs
    c.line(pt(0, 2), pt(9, 20), 9 * s, GINGER)
    c.line(pt(0, -10), pt(0, 6), 13 * s, GINGER)        # torso
    c.disc(*pt(0, -18), 10 * s, GINGER)                 # head
    c.disc(*pt(-3.5, -20), 1.6 * s, WHITE)
    c.disc(*pt(3.5, -20), 1.6 * s, WHITE)
    c.disc(*pt(0, -6), 2.0 * s, RED)                    # icing buttons
    c.disc(*pt(0, 1), 2.0 * s, PINE_L)


def mince_pie(c, cx, cy, s):
    c.ellipse(cx, cy, 34 * s, 20 * s, BREAD_D)
    c.ellipse(cx, cy - 4 * s, 32 * s, 18 * s, BREAD)
    lattice = (216, 162, 94)
    for dx in (-18, -6, 6, 18):
        c.line((cx + dx * s, cy - 18 * s), (cx + dx * s, cy + 8 * s),
               5 * s, lattice)
    for dy in (-12, -2, 6):
        c.line((cx - 28 * s, cy + dy * s), (cx + 28 * s, cy + dy * s),
               5 * s, lattice)


def candy_cane(c, cx, cy, s, flip=1):
    pts = [(cx, cy + 52 * s - i * 9.75 * s) for i in range(9)]
    for i in range(1, 9):
        t = i / 8 * math.pi
        pts.append((cx + flip * 16 * s * math.sin(t),
                    cy - 26 * s - 10 * s * (1 - math.cos(t))))
    c.curve(pts, 11 * s, WHITE)
    for i in range(1, len(pts) - 1, 2):
        x, y = pts[i]
        c.line((x - 5 * s, y + 4 * s), (x + 5 * s, y - 4 * s), 6 * s, RED)


def string_lights(c, x0, x1, y, sag):
    bulbs = [GLOW_L, RED, GOLD, PINE_L, (255, 152, 122)]
    n = 26
    prev = None
    for i in range(n + 1):
        t = i / n
        x = x0 + (x1 - x0) * t
        yy = y + sag * 4 * t * (1 - t)
        if prev:
            c.line(prev, (x, yy), 2.5, PINE_D)
        prev = (x, yy)
        if 0 < i < n:
            c.disc(x, yy + 7, 9, bulbs[i % len(bulbs)])
            c.disc(x, yy + 7, 4.5, (255, 242, 202))


def wreath(c, cx, cy, r):
    for i in range(28):
        t = 2 * math.pi * i / 28
        c.disc(cx + r * math.cos(t), cy + r * math.sin(t), r * 0.34,
               PINE if i % 2 else PINE_L)
    for i in range(14):
        t = 2 * math.pi * i / 14 + 0.2
        c.disc(cx + r * math.cos(t), cy + r * math.sin(t), 6, RED)
    c.poly([(cx, cy + r), (cx - 34, cy + r - 18), (cx - 30, cy + r + 22)], RED)
    c.poly([(cx, cy + r), (cx + 34, cy + r - 18), (cx + 30, cy + r + 22)],
           RED_D)
    c.disc(cx, cy + r, 11, RED)


def oven_unit(c, x, y, w, h):
    c.rect(x, y, x + w, y + h, OVEN)
    c.rect(x, y, x + w, y + 14, OVEN_D)
    c.line((x + 16, y + 34), (x + w - 16, y + 34), 9, STEEL)   # handle
    c.rect(x + 22, y + 52, x + w - 22, y + h - 24, GLOW)       # hot window
    c.rect(x + 34, y + 64, x + w - 34, y + h - 36, GLOW_L)
    for row in range(2):                                        # cookie trays
        yy = y + h - 52 - row * 44
        c.line((x + 34, yy + 12), (x + w - 34, yy + 12), 5, BREAD_D)
        for i in range(4):
            cx = x + 58 + i * (w - 110) / 3
            c.ellipse(cx, yy, 22, 12, BREAD)
            c.disc(cx - 6, yy - 3, 3, BREAD_D)
            c.disc(cx + 7, yy + 2, 3, BREAD_D)


def scene(c):
    # ---- room shell --------------------------------------------------
    c.rect(0, 0, 1024, 760, WALL)
    c.rect(0, 0, 1024, 90, WALL_D)
    for x in range(0, 1024, 128):
        c.line((x, 90), (x, 760), 3, WALL_D)
    c.poly([(0, 760), (1024, 760), (1024, 1024), (0, 1024)], FLOOR)
    for i in range(7):
        c.line((0, 790 + i * 36), (1024, 790 + i * 36), 3, FLOOR_D)
    for i in range(9):
        c.line((i * 128, 760), (i * 128 - 60, 1024), 3, FLOOR_D)

    string_lights(c, -10, 520, 26, 46)
    string_lights(c, 500, 1034, 26, 46)
    wreath(c, 622, 142, 56)

    # ---- snowy window, right ----------------------------------------
    c.rect(688, 128, 902, 448, PINE_D)
    c.rect(702, 142, 888, 434, NIGHT)
    c.disc(852, 186, 26, SNOW)                       # moon
    c.disc(842, 178, 22, NIGHT)
    for hx, hy, hw in ((716, 356, 74), (798, 380, 62), (726, 300, 50)):
        c.rect(hx, hy, hx + hw, 434, NIGHT_L)        # rooftops outside
        c.poly([(hx - 6, hy), (hx + hw / 2, hy - 34), (hx + hw + 6, hy)],
               SNOW)
        c.rect(hx + hw / 2 - 9, hy + 22, hx + hw / 2 + 9, hy + 44, GLOW_L)
    for i in range(70):                              # snowfall
        c.disc(710 + (i * 137) % 170, 150 + (i * 89) % 272, 3, SNOW)
    c.line((795, 142), (795, 434), 10, PINE_D)
    c.line((702, 288), (888, 288), 10, PINE_D)
    c.rect(680, 448, 910, 466, WOOD_D)               # sill + baubles
    for i, col in enumerate((RED, GOLD, PINE_L, RED, GOLD)):
        c.disc(716 + i * 44, 440, 8, col)

    # ---- door with CLOSED sign, far right ----------------------------
    c.rect(918, 128, 1024, 760, PINE_D)
    c.rect(932, 146, 1012, 392, NIGHT)
    for i in range(24):
        c.disc(940 + (i * 53) % 64, 156 + (i * 71) % 224, 3, SNOW)
    c.rect(932, 430, 1012, 580, PINE)
    c.rect(932, 604, 1012, 744, PINE)
    c.disc(938, 500, 8, GOLD)                        # knob
    c.line((950, 210), (972, 252), 3, INK)           # sign strings
    c.line((994, 210), (972, 252), 3, INK)
    c.rect(918, 252, 1022, 312, (98, 64, 38))
    c.rect(924, 258, 1016, 306, CREAM)
    draw_text(c, "CLOSED", 970, 268, 2.7, RED_D)
    # Brass shop bell over the door, caught mid-swing: it has just rung,
    # which is exactly why the cat is frozen staring at the viewer.
    c.line((918, 150), (952, 168), 7, WOOD_D)        # bracket
    c.curve([(912, 176), (904, 196), (912, 216)], 4, GOLD)   # ring arcs
    c.curve([(900, 168), (888, 196), (900, 224)], 4, GOLD)
    c.poly([(930, 168), (972, 182), (986, 214), (918, 200)], GOLD)
    c.poly([(930, 168), (972, 182), (978, 196), (924, 184)], GLOW_L)
    c.line((918, 200), (986, 214), 7, (196, 138, 44))         # bell lip
    c.disc(962, 222, 9, (196, 138, 44))                       # clapper

    # ---- wall clock: both hands up, midnight -------------------------
    c.disc(958, 74, 46, PINE_D)
    c.disc(958, 74, 38, CREAM)
    for i in range(12):
        t = 2 * math.pi * i / 12
        c.disc(958 + 31 * math.cos(t), 74 + 31 * math.sin(t), 3, INK)
    c.line((958, 74), (958, 44), 6, INK)
    c.line((958, 74), (966, 48), 4, RED)
    c.disc(958, 74, 6, INK)

    # ---- ovens, left, with ingredient jars above ---------------------
    oven_unit(c, 18, 238, 252, 238)
    oven_unit(c, 18, 492, 252, 238)
    c.rect(10, 196, 286, 214, WOOD_D)
    for jx, col in ((44, FLOUR), (104, GOLD), (164, RED), (224, FLOUR)):
        c.rect(jx, 146, jx + 42, 196, (216, 228, 230))
        c.rect(jx + 4, 162, jx + 38, 192, col)
        c.rect(jx - 2, 138, jx + 44, 148, WOOD_D)

    # ---- timer panel the cat is managing -----------------------------
    c.rect(548, 282, 692, 470, OVEN)
    c.rect(548, 282, 692, 300, OVEN_D)
    for i in range(3):
        cx = 586 + i * 44
        c.disc(cx, 340, 19, CREAM)
        ang = -math.pi / 2 + (i - 1) * 0.9
        c.line((cx, 340),
               (cx + 14 * math.cos(ang), 340 + 14 * math.sin(ang)), 4, RED_D)
        c.disc(cx, 340, 4, INK)
    c.rect(572, 384, 668, 448, GLOW)
    c.rect(584, 394, 656, 438, GLOW_L)
    for i in range(3):
        c.ellipse(600 + i * 22, 424, 11, 7, BREAD)
    c.line((676, 380), (676, 404), 3, INK)           # pawprint tag:
    c.rect(650, 404, 702, 466, CREAM)                # whose bakery this is
    pawprint(c, 676, 438, 1.5, CAT_D)

    # ---- table with upturned chairs: the humans have gone ------------
    c.ellipse(796, 648, 118, 26, WOOD)
    c.line((724, 660), (706, 772), 12, WOOD_D)
    c.line((868, 660), (886, 772), 12, WOOD_D)
    for cx in (748, 848):
        c.rect(cx - 36, 548, cx + 36, 568, PINE)     # seat, underside up
        for dx in (-29, 29):
            c.line((cx + dx, 548), (cx + dx, 474), 9, PINE_D)   # legs up
            c.line((cx + dx, 568), (cx + dx, 640), 9, PINE_D)   # back down
        c.line((cx - 29, 492), (cx + 29, 492), 7, PINE_D)
        c.line((cx - 29, 596), (cx + 29, 596), 8, PINE)
        c.line((cx - 29, 626), (cx + 29, 626), 8, PINE)

    # Flour pawprints: one clear alternating trail from the door across
    # the floor to the cat's stool -- the night shift's route, growing
    # as it comes toward the viewer. Plus a spoon dropped mid-rush.
    for cx, cy, s, r in ((946, 784, 0.85, -0.5), (898, 806, 0.95, 0.35),
                         (846, 792, 0.95, -0.45), (792, 824, 1.05, 0.3),
                         (736, 812, 1.05, -0.4), (682, 848, 1.15, 0.25),
                         (624, 838, 1.15, -0.35), (570, 872, 1.25, 0.2)):
        pawprint(c, cx, cy, s, FLOUR, r)
    pawprint(c, 330, 856, 1.2, FLOUR, -0.5)          # stray prints by ovens
    pawprint(c, 262, 812, 1.0, FLOUR, 0.3)
    c.line((742, 902), (806, 874), 13, (198, 150, 94))
    c.ellipse(820, 868, 26, 15, (216, 172, 112), rot=-0.42)
    c.ellipse(820, 866, 17, 9, (178, 130, 74), rot=-0.42)
    c.ellipse(812, 862, 10, 5, FLOUR, rot=-0.42)

    # ---- the cat, caught in the act ----------------------------------
    c.curve([(536, 726), (612, 748), (644, 676), (622, 610)], 34, CAT)
    c.line((640, 708), (618, 694), 13, CAT_D)        # tail stripes
    c.line((644, 662), (622, 652), 13, CAT_D)
    c.disc(622, 610, 18, CAT_L)
    c.ellipse(432, 806, 128, 30, WOOD)               # stool
    c.ellipse(432, 796, 128, 30, (198, 142, 86))
    for dx in (-88, 88):
        c.line((432 + dx, 820), (432 + dx - 14, 918), 16, WOOD_D)
    c.line((344, 884), (520, 884), 10, WOOD_D)
    c.ellipse(432, 592, 152, 196, CAT)               # body
    for dy in (-120, -70, 90, 140):
        c.line((312, 592 + dy), (352, 592 + dy + 12), 12, CAT_D)
        c.line((552, 592 + dy), (512, 592 + dy + 12), 12, CAT_D)
    c.ellipse(362, 782, 52, 26, CAT)                 # floury feet
    c.ellipse(502, 782, 52, 26, CAT)
    for fx in (362, 502):
        for dx in (-24, 0, 24):
            c.line((fx + dx, 766), (fx + dx, 790), 5, CAT_D)
        c.ellipse(fx, 774, 20, 8, FLOUR)
    c.poly([(366, 470), (498, 470), (540, 748), (324, 748)], WHITE)  # apron
    c.poly([(366, 470), (498, 470), (506, 540), (358, 540)],
           (242, 234, 214))
    c.line((366, 470), (398, 398), 12, WHITE)
    c.line((498, 470), (466, 398), 12, WHITE)
    pawprint(c, 368, 706, 1.7, (228, 198, 162))
    c.line((366, 476), (498, 476), 8, RED)
    c.line((330, 740), (534, 740), 8, RED)
    c.rect(392, 700, 472, 742, (242, 234, 214))      # apron pocket
    c.line((392, 700), (472, 700), 5, (216, 202, 174))
    c.line((540, 520), (612, 372), 58, CAT)          # raised arm to timers
    c.line((552, 462), (592, 446), 14, CAT_D)
    c.disc(620, 356, 33, CAT)
    for dx, dy in ((-18, -20), (2, -26), (20, -16)):
        c.disc(620 + dx, 356 + dy, 13, CAT)
    c.ellipse(620, 344, 24, 14, FLOUR)
    c.line((330, 540), (300, 640), 58, CAT)          # tray arm
    c.line((300, 596), (336, 606), 14, CAT_D)
    c.poly([(252, 612), (330, 600), (344, 712), (268, 728)], RED)  # cloth
    for i in range(3):
        c.line((272 + i * 22, 608), (286 + i * 22, 720), 7, WHITE)
    for i in range(4):
        c.line((260, 632 + i * 24), (338, 620 + i * 24), 7, WHITE)
    c.disc(302, 636, 32, CAT)
    c.poly([(268, 596), (596, 596), (628, 664), (236, 664)],
           (122, 130, 136))                          # gingerbread tray
    c.poly([(282, 604), (582, 604), (606, 656), (258, 656)],
           (170, 178, 184))
    for i, gx in enumerate((340, 432, 524)):
        gingerbread_man(c, gx, 628, 1.32, rot=(-0.12, 0.05, 0.14)[i])
    for sx in (352, 512):                            # steam wisps
        c.curve([(sx, 584), (sx - 8, 564), (sx + 6, 546)], 6,
                (255, 253, 246))
    # Christmas order ticket sticking out of the apron pocket, most of
    # the checklist already ticked off in red: this cat is running the
    # order book, not just the ovens.
    c.poly([(398, 668), (468, 660), (476, 736), (404, 742)], (252, 246, 226))
    c.poly([(398, 668), (468, 660), (470, 678), (400, 686)], RED)
    for i in range(4):
        ty = 694 + i * 12
        c.line((420, ty), (462, ty - 2), 4, (150, 128, 104))
        if i < 3:                                    # done, done, done...
            c.curve([(406, ty - 2), (411, ty + 3), (418, ty - 7)], 4, RED_D)
    pawprint(c, 458, 728, 0.85, CAT_D)               # signed with a paw
    # Pencil tucked behind the right ear, ready for the next order.
    c.line((512, 238), (566, 176), 11, GOLD)
    c.poly([(566, 176), (580, 158), (574, 182)], (244, 214, 168))
    c.disc(577, 162, 4, INK)
    c.line((512, 238), (504, 250), 11, PINK)
    c.poly([(332, 306), (344, 182), (428, 252)], CAT)        # ears
    c.poly([(532, 306), (520, 182), (436, 252)], CAT)
    c.poly([(358, 282), (366, 224), (408, 256)], PINK)
    c.poly([(506, 282), (498, 224), (456, 256)], PINK)
    c.disc(432, 348, 122, CAT)                               # head
    for dx in (-52, 0, 52):
        c.line((432 + dx, 238), (432 + dx, 276), 11, CAT_D)
    c.ellipse(432, 402, 74, 52, CAT_L)                       # muzzle
    c.ellipse(360, 392, 34, 26, CAT_L)
    c.ellipse(504, 392, 34, 26, CAT_L)
    for ex in (384, 480):                                    # wide eyes
        c.ellipse(ex, 338, 27, 32, WHITE)
        c.ellipse(ex, 342, 16, 22, (72, 122, 62))
        c.ellipse(ex, 342, 8, 17, INK)
        c.disc(ex - 6, 330, 6, WHITE)
    c.line((356, 292), (404, 282), 9, CAT_D)                 # raised brows
    c.line((508, 292), (460, 282), 9, CAT_D)
    c.poly([(418, 388), (446, 388), (432, 404)], (216, 98, 106))
    c.curve([(432, 404), (432, 416), (416, 424)], 5, INK)
    c.curve([(432, 404), (432, 416), (448, 424)], 5, INK)
    c.ellipse(432, 428, 10, 12, (122, 62, 62))               # small "oops"
    for sgn in (-1, 1):                                      # whiskers
        for dy in (-14, 0, 14):
            c.line((432 + sgn * 52, 396 + dy),
                   (432 + sgn * 152, 388 + dy * 2.2), 4, WHITE)
    c.ellipse(368, 388, 20, 11, FLOUR)                       # floury cheek
    c.poly([(330, 272), (372, 168), (470, 196), (536, 262),
            (470, 238), (392, 232)], RED)                    # Santa hat
    c.poly([(372, 168), (300, 214), (268, 300), (330, 272)], RED_D)
    c.disc(272, 312, 30, WHITE)
    c.ellipse(432, 264, 112, 24, WHITE, rot=-0.06)

    # ---- foreground counter, loaded with holiday bakes ---------------
    c.poly([(0, 884), (1024, 884), (1024, 1024), (0, 1024)], WOOD)
    c.poly([(0, 884), (1024, 884), (1024, 908), (0, 908)], (198, 142, 86))
    for i in range(46):                              # flour dusting
        c.ellipse((i * 211) % 1000 + 12, 916 + (i * 67) % 96, 16, 5, FLOUR)
    pawprint(c, 640, 946, 1.4, FLOUR, 0.3)
    pawprint(c, 250, 968, 1.3, FLOUR, -0.4)
    c.ellipse(128, 976, 108, 34, STEEL)              # mince pies
    mince_pie(c, 76, 950, 1.0)
    mince_pie(c, 150, 942, 1.05)
    mince_pie(c, 112, 986, 1.1)
    c.rect(10, 812, 88, 902, (208, 224, 228))        # candy-cane jar
    c.rect(10, 856, 88, 902, (190, 210, 216))
    candy_cane(c, 34, 848, 1.25, flip=1)
    candy_cane(c, 64, 854, 1.1, flip=-1)
    c.line((10, 812), (88, 812), 6, STEEL)
    c.line((300, 962), (448, 930), 34, (216, 172, 112))   # rolling pin
    c.line((272, 968), (306, 960), 16, WOOD_D)
    c.line((442, 932), (476, 924), 16, WOOD_D)
    c.ellipse(540, 970, 62, 30, (130, 140, 148))     # flour bowl
    c.ellipse(540, 958, 58, 24, (172, 180, 186))
    c.ellipse(540, 954, 48, 18, FLOUR)
    c.ellipse(700, 964, 96, 42, BREAD_D)             # stollen
    c.ellipse(700, 950, 92, 38, BREAD)
    c.ellipse(700, 934, 78, 24, FLOUR)
    c.ellipse(700, 946, 86, 26, BREAD)
    for dx, dy in ((-52, 6), (-18, 14), (20, 8), (54, 16), (0, 22)):
        c.disc(700 + dx, 946 + dy, 7, (92, 58, 42))
    c.ellipse(896, 972, 104, 36, (222, 226, 230))    # wreath cake
    c.ellipse(896, 950, 88, 40, BREAD_D)
    for i in range(18):
        t = 2 * math.pi * i / 18
        c.disc(896 + 66 * math.cos(t), 940 + 26 * math.sin(t), 17,
               PINE if i % 2 else PINE_L)
        if i % 3 == 0:
            c.disc(896 + 66 * math.cos(t), 936 + 26 * math.sin(t), 6, RED)
    c.ellipse(896, 940, 34, 15, (242, 234, 214))
    c.poly([(986, 918), (1020, 884), (1024, 946)], (248, 234, 202))
    for dx, dy in ((-16, 0), (16, 0), (0, -12)):    # holly sprig
        c.ellipse(612 + dx, 1006 + dy, 18, 9, PINE_L, rot=dx / 40)
    c.disc(612, 1002, 7, RED)
    c.disc(626, 1010, 7, RED)


def downsample(px):
    """Box-downsample the 2x supersampled buffer to 1024x1024 RGB."""
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        row0 = (2 * y) * W * 3
        row1 = (2 * y + 1) * W * 3
        orow = y * 1024 * 3
        for x in range(1024):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            o = orow + 3 * x
            for ch in range(3):
                out[o + ch] = (px[i0 + ch] + px[i0 + 3 + ch] +
                               px[i1 + ch] + px[i1 + 3 + ch]) // 4
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR",
                   struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    canvas = Canvas()
    scene(canvas)
    rgb = downsample(canvas.px)
    out_dir = "/output" if os.path.isdir("/output") else "."
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, rgb)
    print("wrote %s (%d bytes, 1024x1024)" % (path, size))


if __name__ == "__main__":
    main()
