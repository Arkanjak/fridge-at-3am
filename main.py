#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

A single 1024x1024 PNG rendered with the Python standard library only.
Scene: inside a dark fridge at night, a big chocolate cake with a huge
bite missing whistles innocently under a tilted halo while a milk-carton
guard catches it in a flashlight beam. Eggs, a pickle and a carrot point
at the cake in shock. No words anywhere; the joke reads at thumbnail size.
Output: /output/entry.png when available, else ./entry.png.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2  # supersampling factor, box-downscaled for anti-aliasing

# Palette: deep night blues against warm bulb yellow and saturated food.
INK = (6, 16, 34)
NAVY_TOP = (5, 13, 34)
NAVY_BOT = (13, 34, 66)
FRAME = (196, 226, 232)
FRAME_SHADE = (126, 168, 184)
CAVITY = (18, 58, 86)
CAVITY_DARK = (10, 38, 64)
SHELF = (168, 205, 214)
SHELF_EDGE = (96, 140, 160)
GLOW = (255, 226, 140)
BULB = (255, 244, 190)
CHOC = (104, 52, 26)
CHOC_DARK = (74, 34, 16)
SPONGE = (246, 205, 140)
FROST = (244, 114, 164)
FROST_DARK = (214, 74, 128)
CREAM = (255, 240, 214)
MILK_WHITE = (250, 252, 252)
MILK_BLUE = (38, 110, 200)
CAP_NAVY = (18, 42, 92)
EGG = (255, 250, 238)
PICKLE = (62, 168, 74)
PICKLE_DARK = (34, 116, 52)
CARROT = (244, 124, 32)
LEAF = (52, 168, 84)
GOLD = (255, 196, 48)
BLUSH = (248, 150, 150)
JAR_A = (44, 96, 120)
JAR_B = (72, 64, 120)
JAR_C = (36, 110, 104)


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


class Canvas:
    """RGB raster in supersampled space; design coords are 1024-based."""

    def __init__(self):
        self.w = SIZE * SS
        self.h = SIZE * SS
        self.buf = bytearray(self.w * self.h * 3)
        self.clip = (0, 0, self.w, self.h)

    def span(self, y, x0, x1, color):
        cx0, cy0, cx1, cy1 = self.clip
        if y < cy0 or y >= cy1:
            return
        x0 = max(x0, cx0, 0)
        x1 = min(x1, cx1, self.w)
        if x1 <= x0:
            return
        i = (y * self.w + x0) * 3
        self.buf[i:i + (x1 - x0) * 3] = bytes(color) * (x1 - x0)

    def span_alpha(self, y, x0, x1, color, alpha):
        cx0, cy0, cx1, cy1 = self.clip
        if y < cy0 or y >= cy1:
            return
        x0 = max(x0, cx0, 0)
        x1 = min(x1, cx1, self.w)
        if x1 <= x0:
            return
        buf = self.buf
        inv = 255 - alpha
        r, g, b = color
        i = (y * self.w + x0) * 3
        end = i + (x1 - x0) * 3
        while i < end:
            buf[i] = (r * alpha + buf[i] * inv) // 255
            buf[i + 1] = (g * alpha + buf[i + 1] * inv) // 255
            buf[i + 2] = (b * alpha + buf[i + 2] * inv) // 255
            i += 3

    def rect(self, x, y, w, h, color):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS), int((y + h) * SS)
        for yy in range(y0, y1):
            self.span(yy, x0, x1, color)

    def rect_alpha(self, x, y, w, h, color, alpha):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS), int((y + h) * SS)
        for yy in range(y0, y1):
            self.span_alpha(yy, x0, x1, color, alpha)

    def rrect(self, x, y, w, h, r, color):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS), int((y + h) * SS)
        rr = int(r * SS)
        for yy in range(y0, y1):
            if yy < y0 + rr:
                dy = (y0 + rr) - yy
            elif yy >= y1 - rr:
                dy = yy - (y1 - rr) + 1
            else:
                dy = 0
            if dy > rr:
                continue
            inset = rr - int(math.sqrt(max(0, rr * rr - dy * dy))) if dy else 0
            self.span(yy, x0 + inset, x1 - inset, color)

    def ellipse(self, cx, cy, rx, ry, color, alpha=None):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0, y1 = int(cy - ry), int(cy + ry) + 1
        for yy in range(y0, y1):
            t = (yy - cy) / ry if ry else 0
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            if alpha is None:
                self.span(yy, int(cx - dx), int(cx + dx) + 1, color)
            else:
                self.span_alpha(yy, int(cx - dx), int(cx + dx) + 1, color, alpha)

    def circle(self, cx, cy, r, color, alpha=None):
        self.ellipse(cx, cy, r, r, color, alpha)

    def poly(self, pts, color, alpha=None):
        sp = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in sp]
        y0, y1 = int(min(ys)), int(max(ys)) + 1
        n = len(sp)
        for yy in range(y0, y1):
            nodes = []
            for i in range(n):
                x_a, y_a = sp[i]
                x_b, y_b = sp[(i + 1) % n]
                if (y_a <= yy < y_b) or (y_b <= yy < y_a):
                    nodes.append(x_a + (yy - y_a) * (x_b - x_a) / (y_b - y_a))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                if alpha is None:
                    self.span(yy, int(nodes[i]), int(nodes[i + 1]) + 1, color)
                else:
                    self.span_alpha(yy, int(nodes[i]), int(nodes[i + 1]) + 1,
                                    color, alpha)

    def line(self, p1, p2, width, color):
        x1, y1 = p1
        x2, y2 = p2
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / max(1.0, width / 3.0)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                        width / 2.0, color)

    def outlined_line(self, p1, p2, width, color):
        self.line(p1, p2, width + 7, INK)
        self.line(p1, p2, width, color)

    def arc_stamps(self, cx, cy, rx, ry, a0, a1, width, color, tilt=0.0):
        steps = 90
        ca, sa = math.cos(tilt), math.sin(tilt)
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            self.circle(cx + ex * ca - ey * sa, cy + ex * sa + ey * ca,
                        width / 2.0, color)


def eyes(c, cx, cy, gap, r, look_x, look_y=0, lid=False):
    for sgn in (-1, 1):
        ex = cx + sgn * gap
        c.ellipse(ex, cy, r + 3.5, r * 1.18 + 3.5, INK)
        c.ellipse(ex, cy, r, r * 1.18, (255, 255, 255))
        c.circle(ex + look_x, cy + look_y, r * 0.46, INK)
        c.circle(ex + look_x - r * 0.16, cy + look_y - r * 0.18,
                 r * 0.15, (255, 255, 255))
        if lid:
            c.ellipse(ex, cy - r * 0.92, r, r * 0.42, INK)


def brow(c, x1, y1, x2, y2, width=7):
    c.line((x1, y1), (x2, y2), width, INK)


def draw(c):
    # Night backdrop outside the fridge.
    for yy in range(c.h):
        t = yy / c.h
        c.span(yy, 0, c.w, lerp(NAVY_TOP, NAVY_BOT, t))

    # Fridge shell and cavity.
    c.rrect(48, 20, 928, 984, 40, INK)
    c.rrect(58, 30, 908, 964, 36, FRAME)
    c.rrect(102, 74, 820, 876, 26, CAVITY_DARK)
    c.rrect(112, 84, 800, 856, 22, CAVITY)

    # Warm bulb glow washing down the cavity (clipped to the interior).
    c.clip = (112 * SS, 84 * SS, 912 * SS, 940 * SS)
    for i in range(26, 0, -1):
        t = i / 26.0
        col = lerp((255, 214, 110), CAVITY, 0.18 + t * 0.80)
        c.ellipse(512, 150, 90 + 400 * t, 60 + 360 * t, col)
    c.ellipse(512, 470, 430, 300, (255, 220, 130), alpha=20)

    # Back-wall shelf shadows, then shelf slabs.
    for sy in (322, 646, 888):
        c.rect(112, sy + 16, 800, 26, CAVITY_DARK)
    # Top shelf bottles/jars (muted silhouettes at the sides).
    for bx, bw, bh, col in ((150, 54, 128, JAR_A), (218, 44, 96, JAR_C),
                            (856, 48, 112, JAR_B)):
        c.rrect(bx, 322 - bh, bw, bh, 12, col)
        c.rect(bx + bw * 0.3, 322 - bh - 18, bw * 0.4, 20, col)
        c.rect(bx + 8, 322 - bh + 22, 9, bh - 44, (255, 255, 255))
    # Bottom shelf: jars and a leftover bowl, kept dim.
    for bx, bw, bh, col in ((150, 92, 140, JAR_B), (262, 76, 112, JAR_A),
                            (700, 84, 128, JAR_C), (800, 92, 152, JAR_A)):
        c.rrect(bx, 888 - bh, bw, bh, 14, col)
        c.rrect(bx - 4, 888 - bh - 18, bw + 8, 22, 8, FRAME_SHADE)
        c.rect(bx + 10, 888 - bh + 26, 10, bh - 52, (255, 255, 255))
    # Egg carton with sleepy eggs on the bottom shelf.
    for ex in (420, 492, 564, 636):
        c.ellipse(ex, 806, 34, 44, INK)
        c.ellipse(ex, 806, 29, 39, EGG)
        c.arc_stamps(ex - 13, 800, 8, 6, 0.15 * math.pi, 0.85 * math.pi,
                     5, INK)
        c.arc_stamps(ex + 13, 800, 8, 6, 0.15 * math.pi, 0.85 * math.pi,
                     5, INK)
    c.rrect(372, 826, 312, 62, 12, INK)
    c.rrect(380, 834, 296, 46, 10, (196, 158, 110))
    for ex in (420, 492, 564, 636):
        c.ellipse(ex, 840, 26, 12, (170, 130, 84))
    for sy in (322, 646, 888):
        c.rrect(112, sy, 800, 18, 8, SHELF)
        c.rect(112, sy + 13, 800, 5, SHELF_EDGE)

    # Bulb on a short cord, top centre.
    c.line((512, 84), (512, 122), 7, INK)
    c.rrect(494, 118, 36, 26, 6, INK)
    c.circle(512, 172, 40, INK)
    c.circle(512, 172, 34, BULB)
    c.circle(498, 158, 11, (255, 255, 255))

    # Small wall clock reading 3:00 (no numerals, no words).
    c.circle(806, 168, 52, INK)
    c.circle(806, 168, 45, (250, 248, 238))
    for ang in range(0, 360, 30):
        a = math.radians(ang)
        c.circle(806 + 36 * math.sin(a), 168 - 36 * math.cos(a), 3.4, INK)
    c.line((806, 168), (806, 138), 7, INK)
    c.line((806, 168), (834, 168), 7, INK)
    c.circle(806, 168, 6, FROST_DARK)

    # Flashlight beam from the milk guard (right) onto the cake.
    c.poly([(656, 490), (448, 378), (524, 652)], GLOW, alpha=150)
    c.poly([(656, 490), (492, 420), (538, 624)], (255, 242, 186), alpha=120)
    c.line((656, 486), (452, 382), 6, (255, 248, 205))
    c.line((656, 496), (520, 646), 6, (255, 248, 205))

    # Ground shadows on the stage shelf.
    for sx, sr in ((205, 78), (452, 215), (668, 52), (782, 96)):
        c.ellipse(sx, 650, sr, 17, (4, 20, 40), alpha=110)

    # ---- Carrot witness (far left, leaning in, pointing right) ----
    for dx, dy in ((-26, -58), (0, -74), (26, -56)):
        c.outlined_line((168, 404), (168 + dx, 404 + dy), 15, LEAF)
    c.poly([(128, 398), (212, 398), (182, 642), (158, 642)], INK)
    c.poly([(137, 406), (203, 406), (179, 632), (161, 632)], CARROT)
    for wy in (470, 540):
        c.line((152, wy), (188, wy - 8), 7, (196, 84, 18))
    eyes(c, 170, 452, 17, 12, 5)
    c.ellipse(170, 492, 10, 14, INK)
    c.outlined_line((196, 520), (252, 492), 13, CARROT)

    # ---- Two shocked eggs (front left, pointing at the cake) ----
    for ex, ey, erx, ery in ((224, 580, 50, 66), (142, 600, 42, 52)):
        c.ellipse(ex, ey, erx + 5, ery + 5, INK)
        c.ellipse(ex, ey, erx, ery, EGG)
        c.ellipse(ex - erx * 0.34, ey - ery * 0.42, erx * 0.3, ery * 0.34,
                  (255, 255, 255))
    eyes(c, 224, 564, 18, 13, 6)
    c.ellipse(224, 604, 11, 15, INK)
    eyes(c, 142, 590, 15, 11, 5)
    c.ellipse(142, 620, 9, 12, INK)

    # ---- The cake: hero, centre stage, caught mid-whistle ----
    c.ellipse(452, 644, 232, 30, INK)
    c.ellipse(452, 638, 226, 28, (226, 240, 244))
    c.ellipse(452, 634, 196, 21, (196, 220, 228))
    c.rrect(262, 408, 384, 228, 34, INK)
    c.rrect(272, 418, 364, 208, 28, CHOC)
    c.rect(272, 540, 364, 20, CREAM)          # cream layer stripe
    c.rect(272, 560, 364, 66, CHOC_DARK)
    c.rrect(272, 560, 364, 66, 28, CHOC_DARK)
    # Pink frosting cap with drips down the front.
    c.ellipse(454, 424, 192, 52, INK)
    c.ellipse(454, 420, 184, 47, FROST)
    c.ellipse(400, 402, 110, 26, (255, 158, 196))
    for dx, dl in ((-150, 44), (-96, 66), (-38, 40), (24, 62),
                   (84, 42), (138, 58)):
        c.rrect(454 + dx - 17, 424, 34, dl, 16, FROST)
        c.circle(454 + dx, 424 + dl, 17, FROST)
    # Sprinkles on the frosting.
    sprinkle_cols = [(255, 255, 255), GOLD, (120, 220, 255), LEAF]
    sprinkle_pts = [(-130, -16), (-70, -30), (-10, -14), (55, -32),
                    (118, -16), (-100, 2), (20, 4), (88, 0)]
    for i, (dx, dy) in enumerate(sprinkle_pts):
        c.line((454 + dx, 420 + dy), (454 + dx + 16, 420 + dy + 7), 7,
               sprinkle_cols[i % len(sprinkle_cols)])
    # The missing bite: scalloped sponge revealed on the right side.
    # Concave bite notches cut into the cake's right silhouette, with a
    # pale sponge rim just inside each notch.
    for bx, by, br in ((642, 450, 38), (654, 512, 44), (638, 572, 36)):
        c.circle(bx, by, br, (52, 84, 92))
        c.arc_stamps(bx, by, br - 4, br - 4, math.pi - 1.25, math.pi + 1.25,
                     11, SPONGE)
        c.arc_stamps(bx, by, br + 1, br + 1, math.pi - 1.25, math.pi + 1.25,
                     5, INK)
    for bx, by in ((596, 468), (606, 530), (594, 556)):
        c.circle(bx, by, 6, (222, 172, 104))
    # Egg witness arm, drawn over the plate so the pointing reads clearly.
    c.outlined_line((256, 606), (312, 584), 12, EGG)
    # Crumbs: on the plate, the shelf, and one stuck to its cheek.
    for bx, by, br in ((560, 636, 10), (612, 646, 8), (660, 640, 9),
                       (700, 650, 7), (520, 648, 7)):
        c.circle(bx, by, br, SPONGE)
        c.circle(bx - 2, by - 2, br * 0.45, CHOC)
    # Innocent face: eyes sliding toward the guard, whistling mouth.
    brow(c, 330, 478, 372, 466, 8)
    brow(c, 428, 466, 470, 478, 8)
    eyes(c, 400, 512, 52, 27, 13, -3)
    c.circle(318, 562, 20, BLUSH)
    c.circle(486, 562, 20, BLUSH)
    c.ellipse(404, 580, 15, 19, INK)          # whistle "o"
    c.ellipse(404, 580, 8, 11, (120, 40, 40))
    c.circle(452, 596, 9, SPONGE)            # crumb on chin
    c.circle(449, 593, 4, CHOC)
    for px, py, pr in ((452, 548, 9), (478, 522, 12), (506, 492, 15)):
        c.arc_stamps(px, py, pr, pr, 0, math.tau, 5, (220, 240, 250))
    # Tilted halo, trying far too hard to look innocent.
    c.arc_stamps(438, 336, 96, 26, 0, math.tau, 13, GOLD, tilt=-0.16)
    c.arc_stamps(438, 336, 96, 26, math.pi * 1.05, math.pi * 1.75, 6,
                 (255, 232, 150), tilt=-0.16)

    # ---- Pickle witness (front right, below the beam, pointing up-left) ----
    c.ellipse(680, 588, 39, 66, INK)
    c.ellipse(680, 588, 33, 60, PICKLE)
    for bx, by in ((662, 548), (696, 572), (664, 612), (694, 632)):
        c.circle(bx, by, 6, PICKLE_DARK)
    eyes(c, 680, 564, 15, 12, -6)
    c.ellipse(680, 600, 10, 14, INK)
    c.outlined_line((652, 588), (606, 552), 12, PICKLE)

    # ---- Milk-carton guard (right, flashlight trained on the bite) ----
    c.poly([(716, 386), (782, 330), (848, 386)], INK)
    c.poly([(724, 384), (782, 338), (840, 384)], MILK_WHITE)
    c.poly([(782, 338), (840, 384), (782, 384)], (214, 232, 240))
    c.rrect(710, 380, 144, 266, 16, INK)
    c.rrect(718, 388, 128, 250, 12, MILK_WHITE)
    c.rect(718, 540, 128, 62, MILK_BLUE)      # label band
    c.circle(782, 571, 21, (255, 255, 255))   # plain label disc, no text
    c.circle(782, 571, 13, MILK_BLUE)
    # Guard cap.
    c.poly([(724, 352), (782, 306), (842, 352), (842, 366), (724, 366)],
           CAP_NAVY)
    c.rrect(712, 358, 150, 18, 9, INK)
    c.circle(782, 330, 11, GOLD)
    # Stern face, glaring left at the cake.
    brow(c, 736, 424, 766, 440, 9)
    brow(c, 828, 424, 798, 440, 9)
    eyes(c, 782, 466, 34, 19, -8, 2, lid=True)
    c.line((764, 516), (802, 510), 8, INK)    # flat, unimpressed mouth
    # Arm + flashlight pointing left at the bite.
    c.outlined_line((728, 528), (684, 496), 20, MILK_BLUE)
    c.poly([(702, 462), (650, 472), (650, 510), (702, 520)], INK)
    c.poly([(696, 469), (658, 477), (658, 505), (696, 513)], (52, 64, 84))
    c.ellipse(654, 491, 10, 19, (255, 244, 180))

    # Beam wash over the cake so the bite sits in the spotlight.
    c.poly([(652, 490), (448, 378), (524, 652)], GLOW, alpha=72)
    c.poly([(652, 490), (492, 420), (538, 624)], (255, 242, 186), alpha=56)

    # Night vignette: darken the cavity edges, keep the stage lit.
    for i in range(9):
        a = 16
        c.rect_alpha(112 + i * 13, 84, 13, 856, (2, 8, 24), a)
        c.rect_alpha(912 - (i + 1) * 13, 84, 13, 856, (2, 8, 24), a)
    c.rect_alpha(112, 84, 800, 46, (2, 8, 24), 60)
    # Cold sparkles drifting in the dark corners.
    for sx, sy, sr in ((356, 730, 10), (688, 730, 10), (884, 448, 9),
                       (512, 714, 8)):
        c.line((sx - sr, sy), (sx + sr, sy), 4, (196, 232, 250))
        c.line((sx, sy - sr), (sx, sy + sr), 4, (196, 232, 250))
        c.circle(sx, sy, 4, (255, 255, 255))
    c.clip = (0, 0, c.w, c.h)


def downscale(c):
    """Box-downscale the supersampled buffer to SIZE x SIZE RGB rows."""
    src = c.buf
    w = c.w
    rows = []
    for y in range(SIZE):
        row = bytearray(SIZE * 3)
        base_a = (2 * y) * w * 3
        base_b = (2 * y + 1) * w * 3
        for x in range(SIZE):
            i = base_a + 6 * x
            j = base_b + 6 * x
            o = 3 * x
            row[o] = (src[i] + src[i + 3] + src[j] + src[j + 3]) >> 2
            row[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4]) >> 2
            row[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5]) >> 2
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    raw = b"".join(b"\x00" + row for row in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    canvas = Canvas()
    draw(canvas)
    rows = downscale(canvas)
    out = os.path.join(os.getcwd(), "entry.png")
    try:
        os.makedirs("/output", exist_ok=True)
        if os.path.isdir("/output") and os.access("/output", os.W_OK):
            out = "/output/entry.png"
    except OSError:
        pass
    size = write_png(out, rows)
    print("wrote %s (%d bytes, %dx%d)" % (out, size, SIZE, SIZE))


if __name__ == "__main__":
    main()
