#!/usr/bin/env python3
"""Grandpa fast asleep in his armchair while his family freezes
mid-birthday-surprise around him: cake, balloons, party hats, confetti.

Pure-stdlib raster drawing (row-span shapes, stamped thick strokes),
PNG encoded with zlib/struct. Writes /output/entry.png, falling back
to entry.png beside this script.
"""
import math
import os
import struct
import zlib

W = H = 1024
buf = bytearray(W * H * 3)


def _blend_px(x, y, c, a):
    if a <= 0 or not (0 <= x < W and 0 <= y < H):
        return
    i = (y * W + x) * 3
    if a >= 1:
        buf[i], buf[i + 1], buf[i + 2] = c
    else:
        buf[i] = int(buf[i] * (1 - a) + c[0] * a)
        buf[i + 1] = int(buf[i + 1] * (1 - a) + c[1] * a)
        buf[i + 2] = int(buf[i + 2] * (1 - a) + c[2] * a)


def _span(y, x0, x1, c, alpha=1.0):
    if not (0 <= y < H) or x1 < 0 or x0 > W - 1:
        return
    ix0, ix1 = int(math.floor(x0)), int(math.floor(x1))
    if alpha >= 1:
        a, b = max(ix0 + 1, 0), min(ix1 - 1, W - 1)
        if b >= a:
            i = (y * W + a) * 3
            buf[i:i + (b - a + 1) * 3] = bytes(c) * (b - a + 1)
        _blend_px(ix0, y, c, 1 - (x0 - ix0))
        _blend_px(ix1, y, c, x1 - ix1)
    else:
        for x in range(max(ix0, 0), min(ix1, W - 1) + 1):
            edge = min(1.0, x - x0 + 0.5, x1 - x + 0.5)
            _blend_px(x, y, c, alpha * max(0.0, edge))


def ellipse(cx, cy, rx, ry, c, alpha=1.0):
    for y in range(max(0, int(cy - ry)), min(H - 1, int(cy + ry)) + 1):
        t = (y + 0.5 - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(y, cx - dx, cx + dx, c, alpha)


def circle(cx, cy, r, c, alpha=1.0):
    ellipse(cx, cy, r, r, c, alpha)


def rect(x, y, w, h, c, alpha=1.0):
    for yy in range(max(0, int(y)), min(H, int(y + h))):
        _span(yy, x, x + w - 1, c, alpha)


def rrect(x, y, w, h, r, c, alpha=1.0):
    for yy in range(max(0, int(y)), min(H, int(y + h))):
        cy = yy + 0.5
        if cy < y + r:
            dy = (y + r - cy) / r
            inset = r - r * math.sqrt(max(0.0, 1 - dy * dy))
        elif cy > y + h - r:
            dy = (cy - (y + h - r)) / r
            inset = r - r * math.sqrt(max(0.0, 1 - dy * dy))
        else:
            inset = 0
        _span(yy, x + inset, x + w - 1 - inset, c, alpha)


def poly(points, c, alpha=1.0):
    ys = [p[1] for p in points]
    for y in range(max(0, int(min(ys))), min(H - 1, int(max(ys))) + 1):
        cy = y + 0.5
        xs = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= cy < y2) or (y2 <= cy < y1):
                xs.append(x1 + (cy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, xs[i], xs[i + 1], c, alpha)


def line(x1, y1, x2, y2, width, c, alpha=1.0):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(dist / max(1.0, width * 0.35)))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, c, alpha)


def curve(points, width, c, alpha=1.0):
    for a, b in zip(points, points[1:]):
        line(a[0], a[1], b[0], b[1], width, c, alpha)


def ring(cx, cy, rx, ry, width, c, a0=0.0, a1=2 * math.pi, alpha=1.0):
    steps = max(24, int((a1 - a0) * max(rx, ry) / 3))
    prev = None
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        p = (cx + rx * math.cos(t), cy + ry * math.sin(t))
        if prev:
            line(prev[0], prev[1], p[0], p[1], width, c, alpha)
        prev = p


def gradient(top, bottom, y0=0, y1=H):
    for y in range(y0, y1):
        t = (y - y0) / max(1, y1 - y0 - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        i = y * W * 3
        buf[i:i + W * 3] = bytes(c) * W


def party_hat(cx, cy, w, h, c, stripe, tilt=0):
    """Cone hat with its base centred at (cx, cy), tip leaning by tilt px."""
    poly([(cx - w / 2, cy), (cx + w / 2, cy), (cx + tilt, cy - h)], c)
    for t in (0.32, 0.58, 0.82):
        y = cy - h * t
        half = (w / 2) * (1 - t)
        line(cx + tilt * t - half, y, cx + tilt * t + half, y, 9, stripe)
    circle(cx + tilt, cy - h, 15, stripe)


def balloon(cx, cy, rx, ry, c, dark):
    curve([(cx, cy + ry + 12), (cx - 16, cy + ry + 70),
           (cx + 12, cy + ry + 130)], 4, (120, 100, 90))
    ellipse(cx, cy, rx, ry, c)
    poly([(cx - 11, cy + ry - 2), (cx + 11, cy + ry - 2),
          (cx, cy + ry + 16)], dark)
    ellipse(cx - rx * 0.38, cy - ry * 0.42, rx * 0.26, ry * 0.34,
            (255, 255, 255), 0.5)


SKIN, SKIN_D = (250, 205, 168), (232, 176, 132)
INK = (56, 40, 36)
WHITE = (252, 252, 250)
CHAIR, CHAIR_D, CHAIR_L = (154, 62, 72), (120, 44, 56), (182, 86, 94)


def scene():
    gradient((253, 240, 220), (248, 218, 182), 0, 780)
    gradient((198, 144, 98), (160, 106, 66), 780, H)
    rect(0, 766, W, 14, (230, 200, 164))
    ellipse(512, 940, 470, 74, (96, 128, 140))
    ellipse(512, 940, 420, 60, (120, 156, 166))
    ellipse(512, 940, 340, 44, (146, 182, 188))

    # bunting: two swags of flags
    flag_cols = [(232, 84, 84), (250, 190, 70), (84, 170, 190),
                 (120, 196, 120), (238, 130, 180)]
    for x0, x1, sag in [(-10, 512, 96), (512, 1034, 96)]:
        pts = []
        for i in range(41):
            t = i / 40
            pts.append((x0 + (x1 - x0) * t, 26 + sag * 4 * t * (1 - t)))
        curve(pts, 5, (140, 110, 90))
        for k in range(7):
            t = (k + 0.5) / 7
            fx = x0 + (x1 - x0) * t
            fy = 26 + sag * 4 * t * (1 - t)
            poly([(fx - 34, fy), (fx + 34, fy), (fx, fy + 66)],
                 flag_cols[k % len(flag_cols)])

    balloon(88, 268, 62, 78, (232, 84, 84), (190, 56, 62))
    balloon(168, 196, 52, 66, (250, 190, 70), (214, 150, 44))
    balloon(940, 258, 62, 78, (84, 170, 190), (56, 132, 154))
    balloon(862, 186, 50, 64, (238, 130, 180), (204, 94, 148))

    # confetti frozen mid-air
    conf = [(262, 300), (330, 220), (700, 210), (772, 310), (420, 150),
            (612, 140), (238, 470), (800, 480), (356, 330), (676, 330),
            (300, 610), (736, 600), (470, 210), (566, 196)]
    for i, (x, y) in enumerate(conf):
        c = flag_cols[i % len(flag_cols)]
        a = i * 0.9
        dx, dy = math.cos(a) * 15, math.sin(a) * 15
        line(x - dx, y - dy, x + dx, y + dy, 9, c)

    # ---------------- armchair ----------------
    ellipse(512, 884, 270, 42, (90, 52, 34), 0.35)
    rrect(322, 296, 380, 470, 86, CHAIR_D)
    rrect(348, 322, 328, 430, 70, CHAIR)
    ellipse(356, 430, 58, 150, CHAIR_L)          # wings
    ellipse(668, 430, 58, 150, CHAIR_L)
    for bx in (430, 512, 594):                   # tufting buttons
        for by in (400, 490, 580):
            circle(bx, by, 9, CHAIR_D)
    rrect(278, 566, 118, 258, 52, CHAIR)         # arms
    rrect(628, 566, 118, 258, 52, CHAIR)
    rrect(278, 566, 118, 64, 30, CHAIR_L)
    rrect(628, 566, 118, 64, 30, CHAIR_L)
    rect(330, 818, 32, 56, (110, 70, 42))
    rect(662, 818, 32, 56, (110, 70, 42))

    # ---------------- grandpa, out cold ----------------
    # body in a cardigan, belly rising and falling (in spirit)
    ellipse(512, 632, 152, 178, (66, 104, 128))
    ellipse(512, 668, 104, 132, (84, 126, 150))
    poly([(472, 500), (512, 566), (552, 500), (552, 470), (472, 470)],
         (250, 244, 230))                        # shirt V
    for by in (596, 650, 704):
        circle(512, by, 9, (44, 72, 92))         # cardigan buttons
    # arms resting on the armrests, hands slack
    curve([(392, 540), (348, 606), (338, 648)], 62, (66, 104, 128))
    curve([(632, 540), (676, 606), (686, 648)], 62, (66, 104, 128))
    ellipse(338, 664, 34, 26, SKIN)
    ellipse(686, 664, 34, 26, SKIN)
    for hx in (322, 338, 354, 670, 686, 702):
        line(hx, 676, hx, 692, 6, SKIN_D)
    # plaid blanket over the lap
    rrect(392, 706, 240, 128, 34, (196, 84, 74))
    for sx in range(424, 620, 48):
        line(sx, 714, sx, 826, 10, (232, 150, 120), 0.8)
    for sy in range(738, 830, 44):
        line(400, sy, 624, sy, 10, (232, 150, 120), 0.8)
    # trouser legs + slippers poking out
    rrect(428, 820, 62, 84, 20, (96, 88, 110))
    rrect(534, 820, 62, 84, 20, (96, 88, 110))
    ellipse(452, 918, 56, 28, (150, 96, 62))
    ellipse(572, 918, 56, 28, (150, 96, 62))
    ellipse(452, 906, 56, 20, (178, 122, 82))
    ellipse(572, 906, 56, 20, (178, 122, 82))

    # head tipped back, mouth open
    circle(404, 396, 30, SKIN)                   # ears
    circle(620, 396, 30, SKIN)
    ellipse(512, 392, 112, 108, SKIN)
    ellipse(512, 452, 84, 58, (252, 216, 182))   # jowls
    # white hair only at the sides, bald dome shining
    for hx, hy, hr in [(414, 330, 40), (402, 386, 36), (610, 330, 40),
                       (622, 386, 36), (438, 300, 30), (586, 300, 30)]:
        circle(hx, hy, hr, WHITE)
    ellipse(512, 318, 66, 40, (253, 222, 190))   # dome
    # party hat slipped sideways over one ear
    party_hat(452, 322, 88, 118, (84, 170, 190), (250, 190, 70), tilt=-74)
    # bushy brows, eyes shut in bliss
    curve([(436, 376), (468, 364), (498, 374)], 15, WHITE)
    curve([(526, 374), (556, 364), (588, 376)], 15, WHITE)
    ring(467, 392, 27, 17, 8, INK, 0.1 * math.pi, 0.9 * math.pi)
    ring(557, 392, 27, 17, 8, INK, 0.1 * math.pi, 0.9 * math.pi)
    # spectacles askew, sliding down the nose
    ring(462, 404, 40, 38, 7, (90, 70, 60))
    ring(562, 416, 40, 38, 7, (90, 70, 60))
    line(502, 406, 522, 414, 7, (90, 70, 60))
    line(422, 398, 402, 388, 7, (90, 70, 60))
    # big nose, white moustache, open snoring mouth
    ellipse(512, 428, 26, 32, SKIN_D)
    ellipse(512, 446, 18, 13, (240, 190, 148))
    ellipse(472, 470, 44, 20, WHITE)
    ellipse(552, 470, 44, 20, WHITE)
    ellipse(512, 500, 30, 34, (122, 52, 52))     # open mouth
    ellipse(512, 518, 20, 15, (226, 120, 128))   # tongue
    ellipse(428, 452, 30, 18, (248, 160, 140), 0.5)
    ellipse(596, 452, 30, 18, (248, 160, 140), 0.5)
    # snore ripples + sleep bubbles drifting up from the open mouth
    for rr in (52, 76):
        ring(512, 500, rr, rr * 0.82, 6, (196, 150, 120),
             1.15 * math.pi, 1.85 * math.pi, alpha=0.7)
    for bx, by, br in [(566, 468, 14), (612, 410, 20), (664, 340, 28)]:
        ring(bx, by, br, br, 6, (150, 200, 226), alpha=0.85)
        circle(bx - br * 0.35, by - br * 0.35, br * 0.22,
               (255, 255, 255), 0.8)

    # ---------------- mum with the cake, whispering "shhh" ----------------
    poly([(118, 560), (238, 560), (272, 896), (84, 896)], (238, 130, 180))
    poly([(118, 560), (238, 560), (248, 700), (108, 700)], (246, 158, 198))
    ellipse(178, 896, 66, 22, (150, 70, 110))    # shoes hem shadow
    circle(178, 338, 40, (92, 58, 44))           # bun
    ellipse(178, 448, 76, 96, (92, 58, 44))      # hair behind
    ellipse(178, 452, 62, 68, SKIN)
    ellipse(178, 404, 64, 40, (92, 58, 44))      # fringe
    party_hat(206, 388, 76, 96, (250, 190, 70), (232, 84, 84), tilt=20)
    for ex in (152, 204):                        # wide eyes glancing at grandpa
        ellipse(ex, 452, 15, 18, WHITE)
        circle(ex + 6, 452, 8, INK)
        circle(ex + 9, 447, 3, WHITE)
    curve([(138, 424), (152, 416), (166, 422)], 7, (92, 58, 44))
    curve([(190, 422), (204, 416), (218, 424)], 7, (92, 58, 44))
    ellipse(178, 496, 13, 16, (160, 74, 74))     # little o mouth
    ellipse(128, 486, 18, 12, (248, 160, 140), 0.6)
    ellipse(228, 486, 18, 12, (248, 160, 140), 0.6)
    # one arm balancing the cake tray, other hand: finger to lips
    curve([(226, 596), (282, 636), (318, 648)], 40, SKIN)
    curve([(128, 596), (120, 530), (158, 500)], 38, SKIN)
    line(166, 512, 172, 478, 13, SKIN)           # shhh finger
    circle(160, 512, 20, SKIN)
    # cake: three layers, candles lit, nobody daring to sing
    ellipse(322, 656, 104, 20, (210, 214, 220))
    ellipse(322, 650, 104, 20, (238, 240, 244))
    rrect(238, 588, 168, 62, 14, (250, 240, 226))
    rrect(238, 588, 168, 24, 12, (246, 158, 198))
    rrect(262, 540, 120, 52, 12, (250, 240, 226))
    rrect(262, 540, 120, 20, 10, (120, 196, 220))
    for i, cx in enumerate((282, 308, 334, 360)):
        rect(cx - 5, 492, 10, 50, flag_cols[i % len(flag_cols)])
        ellipse(cx, 478, 9, 15, (252, 176, 60))
        ellipse(cx, 482, 5, 9, (255, 226, 140))
    for cx in (262, 292, 322, 352, 382):
        circle(cx, 612, 10, (232, 84, 84))       # cherries

    # ---------------- dad, arms up, frozen mid-cheer ----------------
    poly([(788, 566), (916, 566), (936, 896), (768, 896)], (84, 150, 110))
    poly([(788, 566), (916, 566), (922, 700), (782, 700)], (104, 176, 132))
    curve([(800, 596), (736, 520), (724, 440)], 44, SKIN)   # arms thrown up
    curve([(904, 596), (962, 516), (968, 436)], 44, SKIN)
    circle(722, 428, 24, SKIN)
    circle(970, 424, 24, SKIN)
    for fx in (706, 722, 738, 954, 970, 986):
        line(fx, 414, fx, 392, 9, SKIN)
    ellipse(852, 458, 66, 72, SKIN)
    ellipse(852, 404, 68, 42, (58, 44, 40))      # hair
    party_hat(830, 388, 80, 102, (232, 84, 84), (250, 240, 226), tilt=-16)
    for ex in (826, 878):                        # eyes on grandpa
        ellipse(ex, 456, 15, 18, WHITE)
        circle(ex - 6, 456, 8, INK)
        circle(ex - 3, 451, 3, WHITE)
    curve([(812, 428), (826, 420), (840, 426)], 7, (58, 44, 40))
    curve([(864, 426), (878, 420), (892, 428)], 7, (58, 44, 40))
    ellipse(852, 502, 16, 20, (160, 74, 74))     # cheer dying in his throat
    ellipse(800, 490, 18, 12, (248, 160, 140), 0.5)
    ellipse(904, 490, 18, 12, (248, 160, 140), 0.5)

    # ---------------- kid in front, party horn drooping ----------------
    poly([(688, 776), (800, 776), (828, 950), (660, 950)], (250, 190, 70))
    ellipse(744, 700, 58, 62, SKIN)
    ellipse(744, 652, 60, 38, (70, 50, 40))
    party_hat(766, 636, 70, 92, (120, 196, 120), (232, 84, 84), tilt=24)
    for ex in (722, 766):
        ellipse(ex, 700, 14, 17, WHITE)
        circle(ex - 5, 700, 7, INK)
        circle(ex - 2, 695, 3, WHITE)
    ellipse(744, 742, 12, 14, (160, 74, 74))
    # horn unrolled but sagging, mid-toot that never came
    poly([(732, 746), (622, 812), (640, 848), (740, 764)], (238, 130, 180))
    line(700, 772, 688, 798, 10, (250, 240, 226))
    line(664, 790, 652, 818, 10, (250, 240, 226))
    poly([(622, 812), (576, 792), (584, 862), (640, 848)], (250, 190, 70))
    curve([(700, 800), (676, 782), (664, 806)], 32, SKIN)
    circle(662, 812, 18, SKIN)
    ellipse(696, 732, 16, 11, (248, 160, 140), 0.6)
    ellipse(792, 732, 16, 11, (248, 160, 140), 0.6)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += buf[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    scene()
    try:
        os.makedirs("/output", exist_ok=True)
        write_png("/output/entry.png")
    except OSError:
        write_png(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "entry.png"))


if __name__ == "__main__":
    main()
