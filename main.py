"""A tiny flour-dusted kitchen robot proudly holding a lopsided sourdough loaf.

Pure-stdlib procedural illustration: the scene is rasterised at 2x with
span-based shape primitives, box-downsampled to 1024x1024, and written as a
PNG to /output/entry.png. One clean comic idea: the loaf is far too big and
droops to one side, and the little robot leans the other way to balance it,
beaming.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS
H = SIZE * SS

INK = (74, 44, 42)
CREAM = (255, 246, 229)
MINT = (111, 199, 183)
MINT_DARK = (63, 148, 138)
FACE = (38, 64, 74)
GLOW = (174, 240, 226)
CHEEK = (255, 150, 138)
CRUST = (196, 116, 44)
CRUST_DARK = (150, 79, 30)
CRUST_LIGHT = (232, 168, 92)
FLOUR = (255, 252, 244)
WOOD = (166, 98, 52)
WOOD_DARK = (128, 70, 36)

canvas = bytearray(W * H * 3)


def blend(px, py, color, alpha):
    if 0 <= px < W and 0 <= py < H:
        i = (py * W + px) * 3
        if alpha >= 1.0:
            canvas[i] = color[0]
            canvas[i + 1] = color[1]
            canvas[i + 2] = color[2]
        else:
            inv = 1.0 - alpha
            canvas[i] = int(canvas[i] * inv + color[0] * alpha)
            canvas[i + 1] = int(canvas[i + 1] * inv + color[1] * alpha)
            canvas[i + 2] = int(canvas[i + 2] * inv + color[2] * alpha)


def span(y, x0, x1, color, alpha=1.0):
    a = max(0, int(round(x0 * SS)))
    b = min(W - 1, int(round(x1 * SS)))
    for dy in range(SS):
        yy = int(round(y * SS)) + dy
        if yy < 0 or yy >= H:
            continue
        if alpha >= 1.0:
            row = bytes(color) * (b - a + 1)
            i = (yy * W + a) * 3
            canvas[i:i + len(row)] = row
        else:
            for x in range(a, b + 1):
                blend(x, yy, color, alpha)


def rect(x0, y0, x1, y1, color, alpha=1.0):
    for y in range(int(y0), int(y1) + 1):
        span(y, x0, x1, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0):
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        t = (yy - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1.0 - t * t)
        span(yy, cx - dx, cx + dx, color, alpha)


def rotated_ellipse(cx, cy, a, b, deg, color, alpha=1.0):
    th = math.radians(deg)
    ct, st = math.cos(th), math.sin(th)
    reach = math.hypot(a, b) + 2
    for yy in range(int(cy - reach), int(cy + reach) + 1):
        dy = yy - cy
        # ((dx*ct + dy*st)/a)^2 + ((-dx*st + dy*ct)/b)^2 <= 1  as A dx^2+B dx+C
        qa = (ct / a) ** 2 + (st / b) ** 2
        qb = 2.0 * dy * st * ct * (1.0 / a ** 2 - 1.0 / b ** 2)
        qc = (dy * st / a) ** 2 + (dy * ct / b) ** 2 - 1.0
        disc = qb * qb - 4.0 * qa * qc
        if disc < 0:
            continue
        root = math.sqrt(disc)
        span(yy, cx + (-qb - root) / (2 * qa), cx + (-qb + root) / (2 * qa),
             color, alpha)


def polygon(points, color, alpha=1.0):
    ys = [p[1] for p in points]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        n = len(points)
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if (y0 <= yy < y1) or (y1 <= yy < y0):
                nodes.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(yy, nodes[i], nodes[i + 1], color, alpha)


def rounded_rect(x0, y0, x1, y1, r, color, alpha=1.0):
    rect(x0 + r, y0, x1 - r, y1, color, alpha)
    rect(x0, y0 + r, x1, y1 - r, color, alpha)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse(cx, cy, r, r, color, alpha)


def stamp(cx, cy, r, color, alpha=1.0):
    ellipse(cx, cy, r, r, color, alpha)


def bezier(p0, p1, p2, p3, width, color, alpha=1.0):
    steps = 90
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = (u ** 3 * p0[0] + 3 * u * u * t * p1[0]
             + 3 * u * t * t * p2[0] + t ** 3 * p3[0])
        y = (u ** 3 * p0[1] + 3 * u * u * t * p1[1]
             + 3 * u * t * t * p2[1] + t ** 3 * p3[1])
        stamp(x, y, width / 2.0, color, alpha)


def arc(cx, cy, rx, ry, start, end, width, color, alpha=1.0):
    steps = 70
    for i in range(steps + 1):
        t = start + (end - start) * i / steps
        stamp(cx + rx * math.cos(t), cy + ry * math.sin(t),
              width / 2.0, color, alpha)


def outlined_ellipse(cx, cy, rx, ry, fill, line=7):
    ellipse(cx, cy, rx + line, ry + line, INK)
    ellipse(cx, cy, rx, ry, fill)


def splat(cx, cy, scale, alpha=0.92):
    for dx, dy, r in ((0, 0, 16), (-18, 5, 10), (17, 6, 11), (-7, -11, 9),
                      (10, -10, 8), (26, -3, 6), (-27, -4, 6)):
        ellipse(cx + dx * scale, cy + dy * scale, r * scale, r * scale * 0.72,
                FLOUR, alpha)


def background():
    top = (255, 226, 170)
    bottom = (249, 178, 128)
    for y in range(SIZE):
        t = y / SIZE
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        span(y, 0, SIZE, color)
    # Warm halo arch behind the hero, like morning light in a kitchen window.
    ellipse(512, 500, 405, 405, (255, 240, 205), 0.75)
    ellipse(512, 500, 340, 340, (255, 246, 220), 0.8)
    # Wooden counter the robot stands on. Nothing else competes with the
    # one joke: an oversized sagging loaf over a tiny proud robot.
    rect(0, 848, SIZE, SIZE, WOOD)
    rect(0, 848, SIZE, 866, (196, 128, 72))
    for y in (904, 958):
        rect(0, y, SIZE, y + 5, WOOD_DARK, 0.55)
    for x in (150, 430, 700, 920):
        rect(x, 866, x + 5, SIZE, WOOD_DARK, 0.35)
    ellipse(512, 888, 300, 42, (90, 48, 26), 0.35)  # soft contact shadow
    # Flour dusted across the counter.
    for cx, cy, s in ((210, 930, 1.5), (800, 945, 1.7), (620, 905, 0.9),
                      (330, 975, 1.1), (905, 895, 0.8)):
        splat(cx, cy, s, 0.5)


def loaf():
    # The joke: a loaf nearly as wide as the robot is tall, sagging right.
    rotated_ellipse(545, 262, 322, 168, -9, INK)
    rotated_ellipse(545, 262, 312, 158, -9, CRUST)
    # Drooping right lobe, sagging down toward the robot's hand; no outline
    # of its own, so it reads as one loaf slumping, not a second ball.
    ellipse(796, 348, 112, 100, CRUST)
    arc(796, 348, 112, 100, -0.5, 2.2, 9, INK)
    rotated_ellipse(500, 205, 258, 104, -11, CRUST_LIGHT, 0.85)
    rotated_ellipse(610, 340, 240, 82, -8, CRUST_DARK, 0.55)
    ellipse(796, 312, 84, 56, CRUST_LIGHT, 0.7)
    # Sourdough scoring slashes: short diagonal cuts opening pale.
    for cx, cy in ((372, 210), (528, 172), (680, 192)):
        bezier((cx - 62, cy + 30), (cx - 18, cy - 6),
               (cx + 26, cy - 22), (cx + 66, cy - 34), 20, INK, 0.25)
        bezier((cx - 62, cy + 26), (cx - 18, cy - 10),
               (cx + 26, cy - 26), (cx + 66, cy - 38), 14, CREAM, 0.95)
    # Flour dusting baked onto the crust.
    for cx, cy, s in ((430, 250, 1.4), (640, 235, 1.1), (770, 300, 0.9),
                      (300, 285, 0.8)):
        splat(cx, cy, s, 0.55)
    # A few seeds for craft, kept sparse.
    for cx, cy in ((470, 300), (585, 285), (705, 300), (395, 330), (650, 345)):
        rotated_ellipse(cx, cy, 13, 6, -25, (255, 224, 160), 0.9)


def arm(side):
    # side=-1 left, +1 right; both arms reach up and strain under the loaf.
    shoulder = (512 + side * 118, 648)
    elbow = (512 + side * 218, 560)
    hand = (512 + side * 252, 402 if side < 0 else 438)
    bezier(shoulder, (512 + side * 190, 640), elbow, hand, 58, INK)
    bezier(shoulder, (512 + side * 190, 640), elbow, hand, 44, MINT)
    # Segment rings so the arms read as robot limbs.
    for t in (0.35, 0.62):
        x = shoulder[0] + (hand[0] - shoulder[0]) * t + side * 26 * math.sin(t * 3)
        y = shoulder[1] + (hand[1] - shoulder[1]) * t
        stamp(x, y, 25, MINT_DARK, 0.55)
    outlined_ellipse(hand[0], hand[1], 40, 34, MINT)
    for f in (-1, 0, 1):  # three stubby fingers gripping the crust
        stamp(hand[0] + f * 26, hand[1] - 34, 15, MINT)
        stamp(hand[0] + f * 26, hand[1] - 34, 15, MINT)


def robot():
    # Legs first: one planted, one kicked up with effort and pride.
    bezier((468, 800), (452, 838), (446, 856), (438, 872), 46, INK)
    bezier((468, 800), (452, 838), (446, 856), (438, 872), 34, MINT_DARK)
    bezier((560, 798), (606, 822), (632, 812), (650, 788), 46, INK)
    bezier((560, 798), (606, 822), (632, 812), (650, 788), 34, MINT_DARK)
    outlined_ellipse(430, 882, 56, 24, (232, 96, 84))   # planted shoe
    outlined_ellipse(664, 780, 52, 23, (232, 96, 84))   # kicked-up shoe

    arm(-1)
    arm(1)

    # Body leaning left, counterbalancing the loaf's rightward sag.
    polygon([(420, 620), (606, 606), (628, 806), (398, 820)], INK)
    polygon([(432, 630), (596, 617), (616, 796), (410, 808)], MINT)
    # Apron with a heart pocket.
    polygon([(462, 652), (566, 646), (582, 796), (446, 802)], FLOUR)
    polygon([(462, 652), (566, 646), (582, 796), (446, 802)], FLOUR, 0.0)
    bezier((462, 652), (510, 690), (540, 672), (566, 646), 8, (226, 205, 180))
    ellipse(498, 736, 20, 20, (232, 96, 84))
    ellipse(532, 736, 20, 20, (232, 96, 84))
    polygon([(480, 742), (550, 742), (515, 790)], (232, 96, 84))
    splat(470, 700, 0.85)
    splat(575, 775, 0.7)

    # Head: wide rounded dome, tilted up toward the loaf.
    outlined_ellipse(500, 508, 168, 138, CREAM, line=8)
    # Ear caps.
    outlined_ellipse(330, 520, 30, 44, MINT_DARK)
    outlined_ellipse(670, 508, 30, 44, MINT_DARK)
    stamp(330, 520, 13, (255, 196, 86))
    stamp(670, 508, 13, (255, 196, 86))
    # Face screen.
    ellipse(500, 520, 132, 104, FACE)
    ellipse(500, 486, 118, 66, (52, 88, 98), 0.8)
    # Big earnest eyes looking up at the loaf, sparkling.
    for cx in (446, 552):
        ellipse(cx, 500, 34, 44, GLOW)
        ellipse(cx + 6, 486, 19, 26, (20, 34, 40))
        stamp(cx + 13, 474, 8, FLOUR)
        stamp(cx - 6, 496, 5, FLOUR)
    # Raised proud brows.
    arc(446, 448, 38, 20, math.pi * 1.12, math.pi * 1.88, 11, GLOW)
    arc(552, 448, 38, 20, math.pi * 1.12, math.pi * 1.88, 11, GLOW)
    # Open delighted smile.
    ellipse(500, 572, 34, 26, (20, 34, 40))
    ellipse(500, 586, 22, 12, (255, 128, 128))
    arc(500, 560, 40, 30, math.pi * 0.08, math.pi * 0.92, 9, GLOW)
    # Rosy cheeks on the cream shell, outside the screen.
    ellipse(372, 578, 30, 19, CHEEK, 0.85)
    ellipse(628, 566, 30, 19, CHEEK, 0.85)
    # Flour all over the little baker.
    splat(408, 408, 1.05)
    splat(612, 430, 0.8)
    splat(356, 492, 0.65)
    # Tilted chef hat, slipping with the effort.
    for cx, cy, r in ((392, 372, 52), (452, 348, 62), (514, 362, 50)):
        outlined_ellipse(cx, cy, r, r * 0.82, FLOUR, line=6)
        ellipse(cx, cy, r, r * 0.82, FLOUR)
    polygon([(368, 398), (540, 378), (546, 420), (374, 442)], FLOUR)
    bezier((368, 400), (440, 388), (500, 382), (540, 380), 7, (226, 205, 180))
    splat(455, 360, 0.7, 0.6)
    # Antenna with a wheat-gold bulb peeking past the hat.
    bezier((590, 400), (626, 356), (640, 330), (652, 300), 13, INK)
    outlined_ellipse(656, 288, 21, 21, (255, 196, 86), line=6)
    stamp(649, 281, 6, FLOUR)


def foreground():
    # Flour puffs bursting at the feet and drifting in the air.
    for cx, cy, s in ((330, 862, 1.6), (700, 868, 1.4), (512, 900, 1.2)):
        splat(cx, cy, s, 0.85)
    for cx, cy, r in ((180, 470, 7), (238, 560, 5), (842, 520, 6),
                      (880, 640, 5), (150, 660, 5), (790, 180, 5),
                      (205, 240, 6), (905, 420, 7)):
        stamp(cx, cy, r, FLOUR, 0.85)
    # Motion arcs: the loaf wobbles, the robot trembles with pride.
    arc(545, 262, 368, 205, math.pi * 1.18, math.pi * 1.52, 10, INK, 0.4)
    arc(545, 262, 368, 205, math.pi * 1.62, math.pi * 1.86, 10, INK, 0.4)


def downsample():
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        for x in range(SIZE):
            i = (y * SIZE + x) * 3
            for c in range(3):
                total = 0
                for dy in range(SS):
                    row = ((y * SS + dy) * W + x * SS) * 3 + c
                    for dx in range(SS):
                        total += canvas[row + dx * 3]
                out[i + c] = total // (SS * SS)
    return bytes(out)


def write_png(path, pixels):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw.extend(pixels[y * stride:(y + 1) * stride])
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    background()
    loaf()
    robot()
    foreground()
    pixels = downsample()
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
    except OSError:
        out = "entry.png"
    size = write_png(out, pixels)
    print(f"wrote {out}: {SIZE}x{SIZE}, {size} bytes")


if __name__ == "__main__":
    main()
