#!/usr/bin/env python3
"""The Fridge at 3 A.M. — one PNG, drawn from scratch with the stdlib only.

Scene: the leftovers hold a secret meeting around a glowing cheese lamp on
the middle shelf, a milk carton stands guard with a spoon, and a cake with
a slice missing tries to look innocent. A wall clock reads 3:00.
Rendered at 2x and box-downsampled for smooth edges; PNG encoded by hand.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor

# palette
INK = (16, 22, 44)
WALL_TOP = (38, 64, 105)
WALL_BOT = (17, 32, 61)
SHELF = (150, 190, 220)
SHELF_D = (84, 120, 160)
CREAM = (255, 243, 214)
WARM = (255, 196, 86)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w * SS, h * SS
        self.buf = bytearray(self.w * self.h * 3)

    def _row_span(self, y, x0, x1, color, alpha):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        base = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.buf[base:base + n * 3] = bytes(color) * n
        else:
            inv = 255 - alpha
            r, g, b = color
            buf = self.buf
            for i in range(base, base + n * 3, 3):
                buf[i] = (r * alpha + buf[i] * inv) // 255
                buf[i + 1] = (g * alpha + buf[i + 1] * inv) // 255
                buf[i + 2] = (b * alpha + buf[i + 2] * inv) // 255

    def rect(self, x, y, w, h, color, alpha=255):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS) - 1, int((y + h) * SS) - 1
        for yy in range(y0, y1 + 1):
            self._row_span(yy, x0, x1, color, alpha)

    def vgrad(self, x, y, w, h, top, bot):
        for i in range(int(h)):
            self.rect(x, y + i, w, 1.2, mix(top, bot, i / max(1, h - 1)))

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
        for yy in range(y0, y1 + 1):
            dy = (yy / SS - cy) / ry
            if abs(dy) >= 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self._row_span(yy, int((cx - dx) * SS), int((cx + dx) * SS),
                           color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def poly(self, pts, color, alpha=255):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
        n = len(pts)
        for yy in range(y0, y1 + 1):
            y = yy / SS
            xs = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                    xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._row_span(yy, int(xs[i] * SS), int(xs[i + 1] * SS),
                               color, alpha)

    def rrect(self, x, y, w, h, r, color, alpha=255):
        pts = []
        for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                           (x + r, y + h - r, 90), (x + r, y + r, 180)):
            for a in range(a0, a0 + 91, 15):
                pts.append((cx + r * math.cos(math.radians(a)),
                            cy + r * math.sin(math.radians(a))))
        self.poly(pts, color, alpha)

    def line(self, p1, p2, width, color, alpha=255):
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        length = math.hypot(dx, dy) or 1
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.poly([(p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny),
                   (p2[0] - nx, p2[1] - ny), (p1[0] - nx, p1[1] - ny)],
                  color, alpha)
        self.circle(p1[0], p1[1], width / 2, color, alpha)
        self.circle(p2[0], p2[1], width / 2, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=255):
        steps = max(8, int(abs(a1 - a0) / 6))
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev, p, width, color, alpha)
            prev = p

    def glow(self, cx, cy, r, color, strength=90):
        steps = 26
        for i in range(steps, 0, -1):
            self.circle(cx, cy, r * i / steps, color,
                        max(2, int(strength / steps)))

    def downsample(self):
        out = bytearray(W * H * 3)
        sw = self.w
        for y in range(H):
            for x in range(W):
                acc_r = acc_g = acc_b = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * sw + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        acc_r += self.buf[i]
                        acc_g += self.buf[i + 1]
                        acc_b += self.buf[i + 2]
                o = (y * W + x) * 3
                out[o] = acc_r // (SS * SS)
                out[o + 1] = acc_g // (SS * SS)
                out[o + 2] = acc_b // (SS * SS)
        return bytes(out)


def eyes(c, cx, cy, gap, r=17, look=(0, 0), lid=0.0):
    for s in (-1, 1):
        ex = cx + s * gap
        c.ellipse(ex, cy, r + 3.5, r * 1.18 + 3.5, INK)
        c.ellipse(ex, cy, r, r * 1.18, (255, 255, 255))
        c.circle(ex + look[0], cy + look[1], r * 0.48, INK)
        c.circle(ex + look[0] + r * 0.16, cy + look[1] - r * 0.18,
                 r * 0.16, (255, 255, 255))
        if lid:
            c.ellipse(ex, cy - r * 1.18 + lid * r, r + 2, r * 0.75,
                      INK, 0)  # placeholder, lids drawn by caller colour


def brows(c, cx, cy, gap, tilt=8, color=INK, w=9):
    c.line((cx - gap - 20, cy - tilt), (cx - gap + 18, cy + tilt), w, color)
    c.line((cx + gap + 20, cy - tilt), (cx + gap - 18, cy + tilt), w, color)


def mouth(c, cx, cy, w=34, kind="smile"):
    if kind == "smile":
        c.arc(cx, cy - 8, w, w * 0.72, 25, 155, 9, INK)
    elif kind == "o":
        c.ellipse(cx, cy, 13, 17, INK)
        c.ellipse(cx, cy + 5, 8, 9, (190, 80, 90))
    elif kind == "flat":
        c.line((cx - w * 0.7, cy), (cx + w * 0.7, cy), 9, INK)
    elif kind == "wobble":
        pts = [(cx - 30 + i * 12, cy + (7 if i % 2 else -7))
               for i in range(6)]
        for a, b in zip(pts, pts[1:]):
            c.line(a, b, 8, INK)
    elif kind == "grin":
        c.arc(cx, cy - 14, w, w * 0.85, 15, 165, 10, INK)
        c.line((cx - w * 0.92, cy - 4), (cx + w * 0.92, cy - 4), 8, INK)


def arm(c, p1, p2, color, w=22):
    c.line(p1, p2, w + 10, INK)
    c.line(p1, p2, w, color)
    c.circle(p2[0], p2[1], w * 0.72 + 5, INK)
    c.circle(p2[0], p2[1], w * 0.72, color)


def draw():
    c = Canvas(W, H)
    # ---- fridge shell ----
    c.rect(0, 0, W, H, (7, 11, 26))
    c.rrect(34, 26, 956, 972, 46, (196, 216, 236))
    c.rrect(52, 44, 920, 936, 36, INK)
    c.vgrad(64, 56, 896, 912, WALL_TOP, WALL_BOT)
    # side walls (perspective)
    c.poly([(64, 56), (150, 130), (150, 900), (64, 968)], (24, 44, 78))
    c.poly([(960, 56), (874, 130), (874, 900), (960, 968)], (24, 44, 78))
    # back panel vent slots
    for i in range(5):
        c.rrect(430 + i * 36, 92, 20, 54, 9, (20, 38, 68))
    # bulb + light cone
    c.poly([(470, 120), (554, 120), (800, 760), (224, 760)],
           WARM, 26)
    c.glow(512, 128, 190, WARM, 110)
    c.rrect(478, 62, 68, 34, 8, (120, 140, 170))
    c.circle(512, 128, 34, (255, 226, 150))
    c.circle(512, 128, 34, INK, 0)
    c.arc(512, 128, 34, 34, 0, 360, 5, (190, 150, 70))
    c.circle(500, 116, 10, (255, 252, 235))

    # ---- clock reading 3:00 ----
    c.circle(838, 196, 66, INK)
    c.circle(838, 196, 58, CREAM)
    for a in range(0, 360, 30):
        r1 = 46 if a % 90 == 0 else 50
        c.line((838 + r1 * math.cos(math.radians(a)),
                196 + r1 * math.sin(math.radians(a))),
               (838 + 54 * math.cos(math.radians(a)),
                196 + 54 * math.sin(math.radians(a))), 6, INK)
    c.line((838, 196), (838, 158), 11, INK)          # minute hand up
    c.line((838, 196), (876, 196), 13, (214, 64, 64))  # hour hand at 3
    c.circle(838, 196, 8, INK)

    # ---- top shelf with sleepy jars ----
    shelf_y = 308
    for (jx, col, lid) in ((300, (214, 84, 96), (240, 200, 90)),
                           (392, (240, 170, 60), (170, 60, 60)),
                           (640, (120, 190, 120), (240, 200, 90)),
                           (728, (156, 110, 200), (240, 200, 90))):
        c.rrect(jx - 42, shelf_y - 96, 84, 96, 16, INK)
        c.rrect(jx - 36, shelf_y - 90, 72, 84, 13, col)
        c.rrect(jx - 38, shelf_y - 116, 76, 26, 8, lid)
        c.arc(jx - 16, shelf_y - 52, 11, 9, 15, 165, 6, INK)
        c.arc(jx + 16, shelf_y - 52, 11, 9, 15, 165, 6, INK)
        c.circle(jx, shelf_y - 30, 6, INK)
    # Zzz bubbles
    for (zx, zy, s) in ((428, 214, 14), (454, 184, 18), (484, 150, 23)):
        c.line((zx - s / 2, zy - s / 2), (zx + s / 2, zy - s / 2), 7,
               (170, 205, 240))
        c.line((zx + s / 2, zy - s / 2), (zx - s / 2, zy + s / 2), 7,
               (170, 205, 240))
        c.line((zx - s / 2, zy + s / 2), (zx + s / 2, zy + s / 2), 7,
               (170, 205, 240))
    c.rect(150, shelf_y, 724, 14, SHELF)
    c.rect(150, shelf_y + 14, 724, 8, SHELF_D)

    floor_y = 806
    # shadows on the main shelf
    for (sx, sr) in ((168, 105), (512, 300), (862, 120)):
        c.ellipse(sx, floor_y + 8, sr, 26, (8, 16, 34), 150)

    # ---- meeting members behind the table ----
    # pickle (left)
    px = 336
    c.rrect(px - 58, 392, 116, 286, 56, INK)
    c.rrect(px - 50, 400, 100, 270, 48, (96, 178, 84))
    c.rrect(px - 50, 400, 34, 270, 17, (126, 204, 104))
    for (bx, by) in ((-28, 470), (24, 520), (-14, 580), (30, 440),
                     (-32, 630)):
        c.circle(px + bx, by, 7, (70, 140, 62))
    eyes(c, px, 478, 27, 16, look=(6, 2))
    brows(c, px, 440, 27, tilt=-6)
    mouth(c, px, 532, 30, "grin")
    c.ellipse(px - 40, 522, 13, 9, (244, 150, 130), 170)
    c.ellipse(px + 40, 522, 13, 9, (244, 150, 130), 170)

    # tomato (centre-left)
    tx, ty = 458, 516
    c.circle(tx, ty, 96, INK)
    c.circle(tx, ty, 88, (228, 66, 56))
    c.ellipse(tx - 34, ty - 40, 30, 20, (246, 120, 104))
    for a in (-60, -25, 0, 25, 60):
        c.poly([(tx, ty - 84),
                (tx + 52 * math.sin(math.radians(a)),
                 ty - 84 - 34 * math.cos(math.radians(a)) + 26),
                (tx + 16 * math.sin(math.radians(a + 18)), ty - 70)],
               (62, 158, 74))
    c.line((tx, ty - 86), (tx + 8, ty - 116), 12, (48, 120, 58))
    eyes(c, tx, ty - 8, 34, 19, look=(7, 3))
    mouth(c, tx, ty + 44, 34, "o")
    c.ellipse(tx - 56, ty + 34, 15, 10, (248, 150, 130), 180)
    c.ellipse(tx + 56, ty + 34, 15, 10, (248, 150, 130), 180)

    # broccoli (centre-right)
    bx = 618
    c.poly([(bx - 34, 678), (bx - 16, 560), (bx + 16, 560), (bx + 34, 678)],
           INK)
    c.poly([(bx - 26, 670), (bx - 12, 566), (bx + 12, 566), (bx + 26, 670)],
           (150, 204, 130))
    for (ox, oy, r) in ((-62, 500, 56), (0, 462, 66), (62, 500, 56),
                        (-34, 540, 50), (34, 540, 50)):
        c.circle(bx + ox, oy, r + 7, INK)
    for (ox, oy, r) in ((-62, 500, 56), (0, 462, 66), (62, 500, 56),
                        (-34, 540, 50), (34, 540, 50)):
        c.circle(bx + ox, oy, r, (58, 158, 82))
    for (ox, oy) in ((-70, 478), (-16, 440), (44, 468), (76, 522),
                     (-44, 548), (16, 520)):
        c.circle(bx + ox, oy, 13, (92, 188, 108))
    eyes(c, bx, 516, 30, 17, look=(-6, 3))
    brows(c, bx, 478, 30, tilt=-7)
    mouth(c, bx, 564, 30, "grin")

    # carrot (right of broccoli, leaning in)
    cx0 = 736
    c.poly([(cx0 - 44, 448), (cx0 + 44, 448), (cx0 + 6, 686)], INK)
    c.poly([(cx0 - 36, 456), (cx0 + 36, 456), (cx0 + 5, 672)],
           (244, 132, 52))
    for a in (-34, 0, 34):
        c.line((cx0, 452),
               (cx0 + a * 1.5, 452 - 66 + abs(a) * 0.5), 15, (62, 168, 84))
    for (ly, lw) in ((560, 22), (606, 16)):
        c.line((cx0 - lw, ly), (cx0 + lw * 0.4, ly + 6), 7,
               (206, 100, 36))
    eyes(c, cx0, 512, 24, 15, look=(-7, 2))
    mouth(c, cx0, 556, 26, "smile")

    # ---- table ----
    c.poly([(452, 712), (572, 712), (596, floor_y), (428, floor_y)],
           (96, 62, 44))
    c.ellipse(512, 700, 268, 62, INK)
    c.ellipse(512, 694, 260, 58, (146, 96, 62))
    c.ellipse(512, 688, 238, 50, (172, 116, 76))
    # cards and chips on the table
    for (kx, ky, ang, suit) in ((388, 664, -18, (214, 64, 64)),
                                (636, 664, 16, INK),
                                (448, 686, 8, INK), (582, 688, -10,
                                                      (214, 64, 64))):
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        pts = [(kx + dx * ca - dy * sa, ky + dx * sa + dy * ca)
               for dx, dy in ((-21, -29), (21, -29), (21, 29), (-21, 29))]
        c.poly([(x, y + 5) for x, y in pts], INK)
        c.poly(pts, (250, 248, 240))
        c.circle(kx, ky, 9, suit)
    for (hx, col) in ((330, (214, 64, 64)), (694, (66, 120, 214))):
        for i in range(3):
            c.ellipse(hx, 716 - i * 11, 26, 10, INK)
            c.ellipse(hx, 713 - i * 11, 26, 10, col)
            c.ellipse(hx, 713 - i * 11, 12, 5, (250, 248, 240))

    # arms reaching to the table (over tabletop edge)
    arm(c, (px + 46, 600), (398, 672), (96, 178, 84))
    arm(c, (tx - 78, 580), (428, 668), (228, 66, 56))
    arm(c, (bx + 30, 616), (604, 676), (150, 204, 130))
    arm(c, (cx0 - 26, 590), (664, 664), (244, 132, 52))

    # ---- glowing cheese lamp, centre of the table ----
    c.glow(512, 612, 215, WARM, 150)
    c.ellipse(512, 682, 104, 24, INK)
    c.ellipse(512, 678, 98, 21, (226, 232, 240))
    c.poly([(420, 678), (604, 678), (604, 566)], INK)
    c.poly([(432, 668), (594, 668), (594, 580)], (255, 196, 64))
    c.poly([(432, 668), (594, 668), (594, 636), (478, 636)],
           (255, 214, 102))
    for (hx, hy, hr) in ((546, 638, 18), (496, 654, 12), (570, 612, 11)):
        c.circle(hx, hy, hr, (232, 158, 40))
        c.circle(hx - 3, hy - 3, hr - 5, (246, 182, 66))
    # flame, tall enough to read as the meeting's campfire
    c.poly([(512, 472), (544, 552), (480, 552)], (255, 140, 40))
    c.ellipse(512, 562, 35, 48, (255, 140, 40))
    c.poly([(512, 512), (534, 572), (490, 572)], (255, 206, 84))
    c.ellipse(512, 580, 23, 32, (255, 206, 84))
    c.ellipse(512, 592, 11, 18, (255, 244, 200))

    # ---- milk carton standing guard (left) ----
    mx = 168
    arm(c, (mx - 66, 610), (mx - 108, 700), (240, 244, 248))  # back arm
    # spoon spear
    c.line((mx + 96, 806), (mx + 96, 430), 13, (150, 158, 172))
    c.ellipse(mx + 96, 392, 27, 44, INK)
    c.ellipse(mx + 96, 392, 21, 38, (198, 208, 220))
    c.ellipse(mx + 88, 378, 8, 18, (238, 244, 250))
    c.rrect(mx - 78, 446, 156, 360, 18, INK)
    c.rrect(mx - 70, 454, 140, 344, 14, (246, 248, 250))
    c.poly([(mx - 70, 454), (mx, 372), (mx + 70, 454)], INK)
    c.poly([(mx - 60, 452), (mx, 384), (mx + 60, 452)], (84, 150, 224))
    c.rect(mx - 70, 560, 140, 96, (84, 150, 224))
    c.circle(mx, 608, 34, (246, 248, 250))
    c.poly([(mx, 584), (mx + 17, 612), (mx - 17, 612)], (84, 150, 224))
    c.circle(mx, 614, 17, (84, 150, 224))
    c.circle(mx - 6, 608, 5, (190, 222, 250))
    # guard cap stripe + stern face
    eyes(c, mx, 512, 32, 18, look=(9, 0))
    brows(c, mx, 472, 32, tilt=11)
    mouth(c, mx, 544, 26, "flat")
    arm(c, (mx + 66, 620), (mx + 96, 640), (246, 248, 250))
    # feet
    c.ellipse(mx - 40, floor_y + 4, 38, 14, INK)
    c.ellipse(mx + 42, floor_y + 4, 38, 14, INK)

    # ---- cake pretending nothing happened (right) ----
    kx, ky = 862, 806
    arm(c, (kx - 92, 640), (kx - 138, 556), (250, 214, 226))  # hands up
    arm(c, (kx + 92, 640), (kx + 132, 560), (250, 214, 226))
    c.rrect(kx - 104, 612, 208, 194, 20, INK)
    c.rrect(kx - 96, 620, 192, 178, 16, (250, 214, 226))
    c.rect(kx - 96, 690, 192, 26, (246, 168, 196))
    c.ellipse(kx, 620, 104, 42, INK)
    c.ellipse(kx, 614, 98, 38, (255, 238, 244))
    # icing drips
    for dx in (-78, -44, -8, 30, 66):
        c.ellipse(kx + dx, 640, 15, 22, (255, 238, 244))
    # the missing slice: a wedge cut out of the front-left
    c.poly([(kx - 96, 798), (kx - 96, 668), (kx - 6, 726)], INK)
    c.poly([(kx - 88, 790), (kx - 88, 682), (kx - 16, 728)],
           (255, 226, 170))
    c.poly([(kx - 88, 748), (kx - 44, 718), (kx - 16, 728), (kx - 88, 772)],
           (246, 168, 196))
    # crumbs trailing away from the missing slice
    for (ox, oy, r) in ((-122, 796, 11), (-152, 806, 9), (-108, 818, 7),
                        (-182, 818, 7), (-136, 786, 6)):
        c.circle(kx + ox, oy, r, (255, 226, 170))
    # cherry + guilty face
    c.line((kx + 34, 586), (kx + 52, 548), 7, (90, 60, 40))
    c.circle(kx + 30, 592, 24, INK)
    c.circle(kx + 30, 592, 19, (214, 44, 66))
    c.circle(kx + 22, 584, 6, (255, 170, 180))
    eyes(c, kx + 18, 664, 30, 17, look=(-9, -3))
    brows(c, kx + 18, 628, 30, tilt=-9)
    mouth(c, kx + 18, 712, 24, "wobble")
    c.ellipse(kx - 34, 700, 14, 9, (248, 150, 160), 190)
    c.ellipse(kx + 70, 700, 14, 9, (248, 150, 160), 190)
    # sweat drop
    c.poly([(kx + 92, 596), (kx + 106, 626), (kx + 78, 626)],
           (140, 200, 246))
    c.circle(kx + 92, 628, 14, (140, 200, 246))

    # ---- main shelf + crisper drawer ----
    c.rect(150, floor_y + 12, 724, 16, SHELF)
    c.rect(150, floor_y + 28, 724, 9, SHELF_D)
    c.rrect(196, 862, 632, 96, 18, (52, 84, 128))
    c.rrect(210, 874, 604, 72, 14, (70, 112, 160))
    c.rrect(452, 884, 120, 16, 8, (30, 52, 88))
    # lettuce heads sleeping in the crisper
    for gx in (300, 512, 724):
        for (ox, oy, r) in ((-38, 12, 30), (0, -2, 38), (38, 12, 30)):
            c.circle(gx + ox, 928 + oy, r, (58, 128, 84))
        c.circle(gx, 922, 24, (92, 168, 106))
        c.arc(gx, 924, 15, 12, 20, 160, 5, (44, 104, 66))
    return c


def encode_png(rgb):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    png = encode_png(draw().downsample())
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or os.path.dirname(
        os.path.abspath(__file__))
    try:
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "entry.png"), "wb") as fh:
            fh.write(png)
    except OSError:
        pass  # read-only fallback: degrade silently


if __name__ == "__main__":
    main()
