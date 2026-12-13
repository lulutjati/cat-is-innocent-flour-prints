#!/usr/bin/env python3
"""The Cat Is Innocent - one single-frame visual gag, drawn from scratch.

A prim orange cat sits with closed eyes and folded paws, radiating innocence.
Beside it a tipped flour sack, and a trail of big white pawprints in spilled
flour leads across the dark floor straight to its flour-white paws. A perfect
white pawprint is stamped on its forehead.

Pure standard library: shapes are scanline-rasterised at 2x and box-downscaled
for anti-aliasing, then written as a PNG with zlib. Deterministic.
Writes /output/entry.png (falls back to ./entry.png if /output is absent).
"""
import math
import os
import struct
import zlib

S = 2            # supersampling factor
W = H = 1024     # final size
CW = W * S
CH = H * S


def C(hexs):
    return (int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16))


# palette
WALL_TOP = C("#35797e")
WALL_BOT = C("#265c61")
FLOOR = C("#5a3d2b")
FLOOR_D = C("#4a3020")
CREAM = C("#f6ead2")
PAPER = C("#e8d9b8")
SACK = C("#d9b77c")
SACK_D = C("#b89355")
BROWN = C("#6b4a2a")
FLOUR = C("#fdfaf2")
FLOUR_SH = C("#e9e2d0")
ORANGE = C("#f08c2e")
ORANGE_D = C("#d96f16")
ORANGE_XD = C("#b9550d")
CAT_CREAM = C("#ffe3bd")
PINK = C("#f2a0a8")
PINK_D = C("#e56b7c")
INK = C("#3a2415")
TEAL_D = C("#1d464b")


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def span(self, y, x0, x1, col, alpha=255):
        if y < 0 or y >= CH:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(CW - 1, int(round(x1)))
        if x1 < x0:
            return
        i = (y * CW + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[i:i + n * 3] = bytes(col) * n
        else:
            a = alpha / 255.0
            b = 1.0 - a
            r, g, bl = col
            for k in range(i, i + n * 3, 3):
                self.px[k] = int(self.px[k] * b + r * a)
                self.px[k + 1] = int(self.px[k + 1] * b + g * a)
                self.px[k + 2] = int(self.px[k + 2] * b + bl * a)

    def rect(self, x, y, w, h, col, alpha=255):
        for yy in range(int(y * S), int((y + h) * S)):
            self.span(yy, x * S, (x + w) * S - 1, col, alpha)

    def ellipse(self, cx, cy, rx, ry, col, alpha=255, rot=0.0):
        if rot == 0.0:
            y0 = int((cy - ry) * S)
            y1 = int((cy + ry) * S)
            for yy in range(y0, y1 + 1):
                dy = (yy / S - cy) / ry
                if abs(dy) > 1:
                    continue
                dx = rx * math.sqrt(1 - dy * dy)
                self.span(yy, (cx - dx) * S, (cx + dx) * S - 1, col, alpha)
        else:
            self.poly(ellipse_pts(cx, cy, rx, ry, rot), col, alpha)

    def poly(self, pts, col, alpha=255):
        pts = [(x * S, y * S) for x, y in pts]
        ys = [p[1] for p in pts]
        y0 = max(0, int(math.floor(min(ys))))
        y1 = min(CH - 1, int(math.ceil(max(ys))))
        n = len(pts)
        for yy in range(y0, y1 + 1):
            yc = yy + 0.5
            nodes = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                    nodes.append(x1 + (yc - yy1) / (yy2 - yy1) * (x2 - x1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, nodes[i], nodes[i + 1] - 1, col, alpha)

    def line(self, x1, y1, x2, y2, w, col, alpha=255):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist / (w * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                         w / 2, w / 2, col, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, w, col, alpha=255):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / (w * 0.35)))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], p[0], p[1], w, col, alpha)
            prev = p

    def rrect(self, x, y, w, h, r, col, alpha=255):
        self.rect(x + r, y, w - 2 * r, h, col, alpha)
        self.rect(x, y + r, w, h - 2 * r, col, alpha)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.ellipse(cx, cy, r, r, col, alpha)


def ellipse_pts(cx, cy, rx, ry, rot, n=40):
    cr, sr = math.cos(rot), math.sin(rot)
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        ex, ey = rx * math.cos(a), ry * math.sin(a)
        pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
    return pts


def pawprint(cv, cx, cy, scale, rot, col, alpha=255):
    """One pawprint: main pad + four toes, rotated by rot radians."""
    cr, sr = math.cos(rot), math.sin(rot)

    def place(dx, dy, rx, ry):
        x = cx + (dx * cr - dy * sr) * scale
        y = cy + (dx * sr + dy * cr) * scale
        cv.ellipse(x, y, rx * scale, ry * scale, col, alpha, rot=rot)

    place(0, 14, 26, 20)                       # main pad
    for dx, dy in ((-30, -14), (-11, -24), (11, -24), (30, -14)):
        place(dx, dy, 10, 13)                  # toes


FONT = {
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
}


def draw_text(cv, text, cx, cy, px, col):
    w = len(text) * 6 * px - px
    x = cx - w / 2
    y = cy - 3.5 * px
    for ch in text:
        for row, line in enumerate(FONT[ch]):
            for col_i, bit in enumerate(line):
                if bit == "1":
                    cv.rrect(x + col_i * px, y + row * px, px, px,
                             px * 0.32, col)
        x += 6 * px


def draw():
    cv = Canvas()

    # --- room: teal wall gradient, dark plank floor -------------------------
    for y in range(712):
        t = y / 712
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        cv.rect(0, y, W, 1, col)
    # soft spotlight halo behind the cat
    for r_scale, a in ((1.0, 13), (0.88, 13), (0.76, 13), (0.64, 13)):
        cv.ellipse(745, 480, 345 * r_scale, 375 * r_scale,
                   C("#6db3b6"), alpha=a)
    # crooked picture frame (someone brushed past it...)
    tilt = 0.10
    cx, cy = 200, 215
    for hw, hh, col in ((118, 92, BROWN), (100, 74, CREAM)):
        pts = []
        for dx, dy in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)):
            pts.append((cx + dx * math.cos(tilt) - dy * math.sin(tilt),
                        cy + dx * math.sin(tilt) + dy * math.cos(tilt)))
        cv.poly(pts, col)
    # little fish in the frame
    fx, fy = cx, cy + 8
    cv.ellipse(fx - 8, fy, 52, 26, TEAL_D, rot=tilt)
    cv.poly([(fx + 38, fy), (fx + 72, fy - 30), (fx + 72, fy + 30)], TEAL_D)
    cv.ellipse(fx - 38, fy - 6, 6, 6, CREAM)
    # baseboard + floor
    cv.rect(0, 688, W, 26, CREAM)
    cv.rect(0, 714, W, H - 714, FLOOR)
    for i, y in enumerate(range(714, H, 62)):
        cv.rect(0, y, W, 4, FLOOR_D)
        for jx in range((i % 2) * 180 + 90, W, 360):
            cv.rect(jx, y, 4, 62, FLOOR_D)
    cv.rect(0, 714, W, 10, C("#000000"), alpha=45)  # wall shadow on floor

    # --- tipped flour sack (left) -------------------------------------------
    cv.ellipse(225, 902, 185, 34, C("#000000"), alpha=70)      # shadow
    # sack body, leaning, slumped
    cv.poly([(92, 898), (104, 640), (150, 565), (300, 552),
             (348, 640), (362, 898)], SACK)
    cv.poly([(300, 552), (348, 640), (362, 898), (308, 898),
             (300, 660)], SACK_D, alpha=160)                   # shaded side
    cv.ellipse(227, 898, 135, 26, SACK)                        # slumped base
    # open mouth with flour mounding out
    cv.ellipse(226, 562, 82, 30, C("#8a6a38"))
    cv.ellipse(226, 556, 74, 28, FLOUR)
    cv.ellipse(200, 546, 34, 18, FLOUR)
    cv.ellipse(250, 543, 28, 16, FLOUR)
    cv.ellipse(226, 534, 20, 14, FLOUR)
    # folded cuff
    cv.poly([(140, 585), (314, 572), (322, 618), (146, 632)], SACK_D)
    cv.poly([(140, 585), (314, 572), (316, 592), (144, 605)], C("#c9a45f"))
    # label
    cv.rrect(138, 668, 182, 168, 18, PAPER)
    cv.rrect(150, 680, 158, 144, 12, CREAM)
    draw_text(cv, "FLOUR", 229, 728, 5.4, BROWN)
    # wheat stalk under the word
    cv.line(229, 814, 229, 772, 4, SACK_D)
    for i in range(4):
        yy = 808 - i * 10
        cv.ellipse(215, yy, 10, 4.5, SACK_D, rot=-0.65)
        cv.ellipse(243, yy, 10, 4.5, SACK_D, rot=0.65)
    # stitching down the sack
    for yy in range(650, 880, 34):
        cv.line(118, yy, 118, yy + 16, 5, SACK_D)

    # --- spilled flour + pawprint trail to the cat ---------------------------
    pawprint(cv, 302, 852, 0.52, 0.45, FLOUR, alpha=235)  # print on the sack
    cv.ellipse(398, 920, 138, 40, FLOUR_SH)
    cv.ellipse(390, 908, 116, 38, FLOUR)
    cv.ellipse(330, 890, 60, 28, FLOUR)
    cv.ellipse(462, 902, 52, 24, FLOUR)
    for dx, dy, r in ((300, 930, 12), (520, 940, 10), (255, 905, 9),
                      (555, 905, 8)):
        cv.ellipse(dx, dy, r, r * 0.55, FLOUR, alpha=200)
    # one print even made it onto the baseboard
    pawprint(cv, 470, 700, 0.55, 0.5, FLOUR, alpha=215)

    # --- the cat: prim, serene, blameless ------------------------------------
    cv.ellipse(748, 932, 235, 40, C("#000000"), alpha=75)      # shadow
    # sitting body (pear) and haunches
    cv.ellipse(748, 725, 192, 228, ORANGE)
    cv.ellipse(600, 845, 82, 105, ORANGE, rot=0.35)
    cv.ellipse(896, 845, 82, 105, ORANGE, rot=-0.35)
    # body stripes
    for x, y, rot in ((585, 700, 0.5), (578, 765, 0.4),
                      (912, 700, -0.5), (918, 765, -0.4)):
        cv.ellipse(x, y, 34, 12, ORANGE_D, rot=rot)
    # cream chest
    cv.ellipse(748, 712, 102, 168, CAT_CREAM)
    # hind paws, toes white with flour
    for hx in (596, 900):
        cv.ellipse(hx, 928, 62, 30, ORANGE)
        cv.ellipse(hx, 942, 50, 15, FLOUR)
        for tx in (-30, 0, 30):
            cv.line(hx + tx, 930, hx + tx, 950, 5, ORANGE_D, alpha=140)
    # front legs held neatly together, paws flour-white
    for lx in (706, 790):
        cv.rrect(lx - 30, 700, 60, 218, 28, ORANGE)
        cv.rrect(lx - 30, 848, 60, 70, 28, FLOUR)
        cv.line(lx - 12, 892, lx - 12, 912, 5, FLOUR_SH)
        cv.line(lx + 12, 892, lx + 12, 912, 5, FLOUR_SH)
    cv.line(748, 712, 748, 900, 6, ORANGE_D, alpha=120)        # leg divide
    # tail curled down the right side, tip dusted white with flour
    tail_pts = [(905, 745), (945, 830), (938, 905), (895, 945)]
    for i in range(len(tail_pts) - 1):
        cv.line(*tail_pts[i], *tail_pts[i + 1], 48, ORANGE)
    for x, y in ((938, 845), (930, 905)):
        cv.line(x - 20, y - 6, x + 18, y + 8, 14, ORANGE_D)
    cv.ellipse(893, 947, 30, 23, FLOUR, rot=-0.5)              # floury tip
    # head
    cv.poly([(622, 352), (640, 196), (736, 292)], ORANGE)      # left ear
    cv.poly([(874, 352), (856, 196), (760, 292)], ORANGE)      # right ear
    cv.poly([(648, 330), (658, 240), (714, 300)], PINK)
    cv.poly([(848, 330), (838, 240), (782, 300)], PINK)
    cv.ellipse(748, 425, 172, 156, ORANGE)
    cv.ellipse(748, 492, 108, 82, CAT_CREAM)                   # muzzle/chin
    # forehead stripes
    for dx, dy in ((-58, -118), (0, -132), (58, -118)):
        cv.line(748 + dx, 425 + dy, 748 + dx * 0.8, 425 + dy + 44,
                13, ORANGE_D)
    for sx, sy, rot in ((596, 452, 0.25), (900, 452, -0.25),
                        (606, 505, 0.45), (890, 505, -0.45)):
        cv.ellipse(sx, sy, 30, 10, ORANGE_D, rot=rot)          # cheek stripes
    # THE stamp: a perfect white pawprint on the forehead
    pawprint(cv, 748, 338, 0.78, 0.18, FLOUR)
    # serene closed eyes (little downward arcs), brows raised in innocence
    cv.arc(668, 428, 34, 26, math.pi * 0.08, math.pi * 0.92, 10, INK)
    cv.arc(828, 428, 34, 26, math.pi * 0.08, math.pi * 0.92, 10, INK)
    cv.arc(668, 402, 36, 20, math.pi * 1.15, math.pi * 1.85, 7, ORANGE_XD)
    cv.arc(828, 402, 36, 20, math.pi * 1.15, math.pi * 1.85, 7, ORANGE_XD)
    # nose + tiny smug mouth
    cv.poly([(732, 478), (764, 478), (748, 496)], PINK_D)
    cv.arc(730, 492, 19, 15, math.pi * 0.05, math.pi * 0.95, 7, INK)
    cv.arc(766, 492, 19, 15, math.pi * 0.05, math.pi * 0.95, 7, INK)
    # blush + flour dust on the cheeks and nose
    cv.ellipse(632, 505, 30, 16, PINK, alpha=150)
    cv.ellipse(864, 505, 30, 16, PINK, alpha=150)
    for dx, dy, r in ((-96, 30, 9), (-78, 52, 6), (92, 38, 8),
                      (74, 58, 5), (-14, 66, 6), (18, 70, 5)):
        cv.ellipse(748 + dx, 462 + dy, r, r * 0.7, FLOUR, alpha=225)
    # whiskers
    for sgn in (-1, 1):
        for dy, lift in ((-6, -16), (10, 2), (26, 20)):
            cv.line(748 + sgn * 62, 488 + dy,
                    748 + sgn * 196, 488 + dy + lift, 5, CREAM, alpha=235)
    # THE trail: big white prints marching from the spill, across the dark
    # floor in front of the cat, straight to its flour-white paws
    trail = [(455, 852, 0.55), (535, 922, 0.80), (630, 966, 0.55),
             (732, 962, 0.80)]
    for x, y, rot in trail:
        pawprint(cv, x, y, 0.90, rot, FLOUR)
    return cv


def write_png(cv, path):
    # box-downscale 2x for anti-aliasing
    raw = bytearray()
    px = cv.px
    for y in range(H):
        raw.append(0)
        row0 = (2 * y) * CW * 3
        row1 = (2 * y + 1) * CW * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            for c in range(3):
                raw.append((px[i0 + c] + px[i0 + 3 + c] +
                            px[i1 + c] + px[i1 + 3 + c] + 2) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    size = write_png(draw(), out)
    print(f"wrote {out} ({size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
