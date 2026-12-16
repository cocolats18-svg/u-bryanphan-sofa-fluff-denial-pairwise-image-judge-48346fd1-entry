#!/usr/bin/env python3
"""Sofa Fluff Denial - original pure-stdlib cartoon renderer.

Draws a proud golden retriever sitting amid exploded sofa-cushion fluff,
insisting it has never seen the sofa. No third-party libraries: a small
scanline rasteriser at 2x supersampling plus a zlib PNG encoder.
"""
import math
import os
import struct
import zlib

W = H = 1024
S = 2                      # supersample factor
SW, SH = W * S, H * S
buf = bytearray(SW * SH * 3)


def C(hexs):
    return (int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16))


# palette
WALL = C("#f3e2c2"); WALL2 = C("#ecd3ac"); FLOOR = C("#b97e4e")
FLOOR2 = C("#a56c3e"); RUG = C("#c8553d"); RUG2 = C("#e0a458")
SOFA = C("#2e7d7b"); SOFA_D = C("#22605e"); SOFA_L = C("#3f9a94")
CUSH = C("#e9b44c"); CUSH_D = C("#cf9432")
FLUFF = C("#fffaf0"); FLUFF_S = C("#e8dcc4"); FLUFF_D = C("#d8c8a6")
GOLD = C("#e0a83e"); GOLD_L = C("#f2c464"); GOLD_D = C("#b97c22")
CREAM = C("#fdf0d0"); EAR = C("#c98a2e"); NOSE = C("#33241c")
INK = C("#3a2a1e"); WHITE = C("#ffffff"); PINK = C("#e88ca0")
RED = C("#c23b2e"); TEAL_D = C("#173f3e")


def px(x, y, col):
    if 0 <= x < SW and 0 <= y < SH:
        i = (y * SW + x) * 3
        buf[i:i + 3] = bytes(col)


def span(y, x0, x1, col):
    if y < 0 or y >= SH:
        return
    x0 = max(0, x0); x1 = min(SW - 1, x1)
    if x1 < x0:
        return
    i = (y * SW + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def rect(x, y, w, h, col):
    for yy in range(int(y * S), int((y + h) * S)):
        span(yy, int(x * S), int((x + w) * S) - 1, col)


def ellipse(cx, cy, rx, ry, col, rot=0.0):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    if rot == 0.0:
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            span(yy, int(cx - dx), int(cx + dx), col)
        return
    ca, sa = math.cos(rot), math.sin(rot)
    ext = math.sqrt((rx * ca) ** 2 + (ry * sa) ** 2)
    exty = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)
    for yy in range(int(cy - exty), int(cy + exty) + 1):
        for xx in range(int(cx - ext), int(cx + ext) + 1):
            dx, dy = xx - cx, yy - cy
            u = (dx * ca + dy * sa) / rx
            v = (-dx * sa + dy * ca) / ry
            if u * u + v * v <= 1.0:
                px(xx, yy, col)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def poly(points, col):
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]; x1, y1 = pts[(i + 1) % n]
            if (y0 <= yy < y1) or (y1 <= yy < y0):
                nodes.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(yy, int(nodes[i]), int(nodes[i + 1]), col)


def line(x0, y0, x1, y1, w, col):
    dist = math.hypot(x1 - x0, y1 - y0)
    steps = max(1, int(dist * 2))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, col)


def polyline(points, w, col, close=False):
    pts = list(points) + ([points[0]] if close else [])
    for a, b in zip(pts, pts[1:]):
        line(a[0], a[1], b[0], b[1], w, col)


def rrect(x, y, w, h, r, col):
    rect(x + r, y, w - 2 * r, h, col)
    rect(x, y + r, w, h - 2 * r, col)
    for cx, cy in [(x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)]:
        circle(cx, cy, r, col)


def puff(cx, cy, r, col=FLUFF, shade=FLUFF_S):
    """A cloud of cushion stuffing."""
    for dx, dy, rr in [(-0.55, 0.15, 0.55), (0.0, -0.25, 0.7), (0.55, 0.12, 0.58),
                       (-0.25, 0.35, 0.5), (0.3, 0.38, 0.52), (0, 0.1, 0.62)]:
        circle(cx + dx * r, cy + dy * r, rr * r, shade)
    for dx, dy, rr in [(-0.55, 0.05, 0.52), (0.0, -0.35, 0.66), (0.55, 0.02, 0.55),
                       (-0.25, 0.25, 0.47), (0.3, 0.28, 0.49), (0, 0.0, 0.58)]:
        circle(cx + dx * r, cy + dy * r, rr * r, col)


def feather(cx, cy, length, angle, col=WHITE):
    ca, sa = math.cos(angle), math.sin(angle)
    ellipse(cx, cy, length / 2, length / 6, col, rot=angle)
    line(cx - ca * length / 2, cy - sa * length / 2,
         cx + ca * length / 2, cy + sa * length / 2, 3, FLUFF_D)


FONT = {
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "?": ["01110", "10001", "00001", "00010", "00100", "00000", "00100"],
    " ": ["00000"] * 7,
}


def text(cx, cy, s, scale, col):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2
    for ch in s:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    rrect(x + gx * scale, cy + gy * scale, scale, scale,
                          scale * 0.32, col)
        x += 6 * scale


def speech():
    # The denial, in so many words.
    poly([(428, 190), (500, 302), (540, 190)], INK)
    poly([(440, 190), (502, 288), (528, 190)], WHITE)
    rrect(266, 52, 492, 152, 68, INK)
    rrect(274, 60, 476, 136, 60, WHITE)
    text(512, 96, "WHAT SOFA?", 7.5, TEAL_D)


# ---------------------------------------------------------------- scene
def background():
    rect(0, 0, 1024, 700, WALL)
    for x in range(0, 1024, 128):            # subtle wall panels
        rect(x, 0, 5, 700, WALL2)
    rect(0, 688, 1024, 14, C("#d9b77e"))     # skirting
    rect(0, 702, 1024, 322, FLOOR)
    for i, y in enumerate(range(730, 1024, 52)):
        rect(0, y, 1024, 5, FLOOR2)
        for x in range((i * 173) % 340, 1024, 340):
            rect(x, y - 46, 5, 46, FLOOR2)
    ellipse(512, 905, 455, 105, RUG)         # rug
    ellipse(512, 905, 400, 86, RUG2)
    ellipse(512, 905, 350, 70, RUG)
    # window, left
    rrect(52, 66, 196, 252, 14, C("#8a5a33"))
    rrect(68, 82, 164, 220, 8, C("#bfe3ea"))
    circle(112, 132, 26, C("#ffd95e"))
    puff(178, 150, 34, WHITE, C("#dceef2"))
    rect(144, 82, 8, 220, C("#8a5a33")); rect(68, 186, 164, 8, C("#8a5a33"))
    poly([(52, 318), (248, 318), (232, 348), (68, 348)], C("#8a5a33"))
    # crooked picture frame, right (knocked askew by the blast)
    cx, cy, a = 858, 168, 0.16
    def rotp(x, y):
        return (cx + x * math.cos(a) - y * math.sin(a),
                cy + x * math.sin(a) + y * math.cos(a))
    poly([rotp(-92, -74), rotp(92, -74), rotp(92, 74), rotp(-92, 74)], C("#8a5a33"))
    poly([rotp(-76, -58), rotp(76, -58), rotp(76, 58), rotp(-76, 58)], C("#fdf3d8"))
    hx, hy = rotp(0, 6)
    circle(hx, hy, 34, GOLD)                 # little dog portrait
    ellipse(hx - 36, hy + 6, 13, 30, EAR, rot=0.3)
    ellipse(hx + 36, hy + 6, 13, 30, EAR, rot=-0.3)
    ellipse(hx, hy + 16, 20, 14, CREAM)
    circle(hx, hy + 8, 7, NOSE)
    circle(hx - 14, hy - 8, 4, INK); circle(hx + 14, hy - 8, 4, INK)


def sofa():
    ellipse(512, 742, 470, 42, C("#8f5a30"))          # shadow
    rrect(96, 352, 832, 300, 46, SOFA_D)               # back
    rrect(116, 372, 792, 262, 38, SOFA)
    # left back cushion: intact, smug
    rrect(150, 396, 300, 196, 34, SOFA_L)
    polyline([(150, 430), (450, 430)], 5, SOFA_D)
    circle(300, 494, 10, SOFA_D)
    # right back cushion: exploded
    rrect(574, 396, 300, 196, 34, SOFA_L)
    # jagged rip
    rip = [(640, 430), (700, 470), (664, 496), (736, 512), (694, 548),
           (772, 556), (724, 592), (806, 578), (780, 470), (824, 430),
           (756, 452), (720, 408), (676, 448)]
    poly(rip, C("#17403e"))
    puff(724, 492, 118)                               # stuffing bursting out
    puff(640, 548, 70); puff(812, 540, 66)
    # torn fabric flaps peeling away from the blast, both sides of the dog
    poly([(596, 420), (668, 452), (606, 500), (648, 540), (588, 560)], SOFA_D)
    poly([(852, 420), (790, 470), (856, 512), (800, 560), (862, 586)], SOFA_D)
    poly([(210, 470), (292, 440), (268, 512), (330, 540), (226, 566)], C("#17403e"))
    puff(272, 502, 62)                                 # second cushion leaking too
    # seat cushions
    rrect(150, 588, 320, 92, 26, SOFA_L)
    rrect(554, 588, 252, 92, 26, SOFA_L)
    # armrests
    rrect(76, 478, 118, 226, 42, SOFA)
    rrect(830, 478, 118, 226, 42, SOFA)
    ellipse(135, 492, 52, 30, SOFA_L); ellipse(889, 492, 52, 30, SOFA_L)
    rect(120, 700, 26, 44, C("#6e4525")); rect(878, 700, 26, 44, C("#6e4525"))
    # a loose spring boinging out of the rip
    pts = []
    for i in range(41):
        t = i / 40
        pts.append((806 + 66 * t, 452 - 92 * t + 16 * math.sin(t * 22)))
    polyline(pts, 6, C("#9aa3a8"))
    circle(876, 356, 9, C("#9aa3a8"))


def dog():
    # tail sweeping out to the right along the floor, feathered tip up
    polyline([(648, 852), (752, 884), (844, 862)], 52, GOLD_D)
    polyline([(648, 844), (750, 874), (840, 852)], 38, GOLD)
    ellipse(856, 842, 46, 26, GOLD_L, rot=-0.35)
    for dx, dy in [(0, 0), (34, -30)]:                 # wag motion arcs
        polyline([(842 + dx, 786 + dy), (872 + dx, 818 + dy),
                  (848 + dx, 848 + dy)], 6, C("#c9a876"))
    # haunches + body, sitting bolt upright and proud
    ellipse(372, 806, 104, 96, GOLD_D)
    ellipse(652, 806, 104, 96, GOLD_D)
    ellipse(512, 700, 168, 208, GOLD)
    ellipse(512, 716, 118, 176, GOLD_L)
    ellipse(512, 738, 86, 148, CREAM)                  # cream chest, puffed out
    for i in range(4):                                 # soft chest feathering
        y = 656 + i * 52
        polyline([(476, y), (512, y + 20), (548, y)], 5, C("#eed9ac"))
    # front legs: straight, formal, paws together
    rrect(438, 716, 56, 196, 26, GOLD)
    rrect(530, 716, 56, 196, 26, GOLD)
    ellipse(466, 922, 46, 28, GOLD_L); ellipse(558, 922, 46, 28, GOLD_L)
    for x in (450, 466, 482, 542, 558, 574):
        line(x, 908, x, 936, 5, GOLD_D)
    ellipse(352, 918, 60, 28, GOLD_L); ellipse(672, 918, 60, 28, GOLD_L)
    # head held high
    ellipse(512, 452, 150, 138, GOLD)
    ellipse(512, 428, 128, 112, GOLD_L)
    # floppy retriever ears, framing the face
    ellipse(378, 478, 54, 112, EAR, rot=0.18)
    ellipse(646, 478, 54, 112, EAR, rot=-0.18)
    ellipse(388, 492, 33, 86, GOLD_D, rot=0.18)
    ellipse(636, 492, 33, 86, GOLD_D, rot=-0.18)
    # muzzle
    ellipse(512, 536, 88, 62, CREAM)
    ellipse(512, 512, 62, 40, C("#fff7e0"))
    ellipse(512, 496, 34, 24, NOSE)
    ellipse(500, 488, 12, 7, C("#6b5546"))
    # smug asymmetric smile, chin up: butter wouldn't melt
    polyline([(512, 520), (512, 542)], 6, INK)
    polyline([(512, 542), (482, 556), (456, 550)], 7, INK)
    polyline([(512, 542), (548, 552), (574, 536)], 7, INK)
    circle(574, 536, 6, INK)
    # eyes: wide, innocent, looking away from the wreckage (to the left)
    for ex in (452, 572):
        ellipse(ex, 448, 30, 34, WHITE)
        circle(ex - 13, 440, 15, INK)
        circle(ex - 18, 434, 5, WHITE)
    # brows raised high and flat = pure innocence, zero concern
    polyline([(420, 390), (448, 374), (484, 376)], 9, GOLD_D)
    polyline([(540, 376), (576, 374), (604, 390)], 9, GOLD_D)
    # blush of virtue
    ellipse(408, 512, 26, 15, C("#f0b27a")); ellipse(616, 512, 26, 15, C("#f0b27a"))


def fluff_field():
    # airborne puffs + feathers from the explosion
    for cx, cy, r in [(250, 330, 44), (356, 262, 34), (668, 268, 40),
                      (788, 322, 30), (150, 470, 36), (906, 452, 34)]:
        puff(cx, cy, r)
    for cx, cy, ln, a in [(300, 420, 74, 0.7), (724, 392, 82, -0.6),
                          (196, 600, 66, 1.1), (848, 616, 72, -1.0),
                          (520, 120, 64, 0.4), (120, 250, 58, -0.8)]:
        feather(cx, cy, ln, a)
    # drifts on the floor around the dog
    for cx, cy, r in [(168, 872, 92), (330, 946, 84), (700, 952, 88),
                      (872, 868, 94), (120, 760, 62), (912, 752, 64),
                      (512, 972, 76), (252, 800, 56), (778, 806, 58)]:
        puff(cx, cy, r)
    # the empty cushion carcass, flopped on the floor at left
    poly([(96, 826), (238, 792), (286, 852), (210, 908), (110, 896)], SOFA_D)
    poly([(116, 828), (230, 802), (262, 848), (204, 888), (128, 880)], SOFA_L)
    poly([(150, 836), (206, 824), (232, 852), (196, 874), (156, 868)],
         C("#17403e"))
    puff(196, 848, 40)
    # scraps of teal sofa fabric scattered through the fluff
    for pts in [[(742, 930), (796, 912), (788, 952)],
                [(300, 884), (348, 900), (306, 922)],
                [(862, 792), (906, 776), (900, 818)],
                [(168, 700), (210, 688), (202, 726)]]:
        poly(pts, SOFA)
    # one incriminating tuft on the dog's head and one on its nose
    puff(512, 322, 42)
    puff(548, 492, 20)


def main():
    background()
    sofa()
    fluff_field()
    dog()
    puff(512, 322, 42)          # head tuft above ears
    puff(550, 490, 19)          # nose tuft
    # a halo, slipped slightly askew: an angel, obviously
    halo = [(512 + 92 * math.cos(a), 292 + 26 * math.sin(a)
             - 14 * math.cos(a)) for a in
            [i * math.pi / 24 for i in range(49)]]
    polyline(halo, 13, C("#f5c542"))
    polyline(halo, 6, C("#ffe08a"))
    speech()
    # downsample 2x -> 1024
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * SW * 3
        r1 = (2 * y + 1) * SW * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x; i1 = r1 + 6 * x; j = o + 3 * x
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += out[y * stride:(y + 1) * stride]
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "entry.png"), "wb") as f:
        f.write(png)


if __name__ == "__main__":
    main()
