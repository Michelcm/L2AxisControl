"""Bakes the GM of the panel's header: assets/gm_px.png (96 x 96 a drawing, side by side) and assets/gm_px2.png
(the same at twice the size, for scaled displays), and writes the CAST and IDLE tables into ui.html.

The figure is the author's own reference sheet: every pose is cut out of it, bent a little (breath, coat, lean) at the
sheet's size and then reduced smoothly. Only two details are made here: the closed eyes of the blink, and the
side-looking head set on the standing body.

    python tools/pixelart/gm_sprite.py <reference sheet> [preview.png]

Needs Pillow, numpy and scipy (only to bake; the panel itself does not)."""
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import map_coordinates

ROOT = Path(__file__).resolve().parents[2]
N = 96            # a drawing, in page pixels
S = 0.372         # page pixels per sheet pixel
C = round(N / S)  # a drawing, in sheet pixels
FEET = C * 0.375  # column of the planted boot
TALL = 246        # every figure is made this tall, so he does not grow when he casts

# box in the sheet; in the cut: row of the chin, row of the hip, column of the planted boot, the ball's hand
POSES = {
    "stand": dict(box=(280, 42, 130, 262), chin=125, foot=50),
    "ready": dict(box=(1040, 660, 178, 330), chin=124, hip=190, foot=40, hand=(141, 156)),
    "low": dict(box=(1232, 660, 172, 330), chin=124, hip=190, foot=38, hand=(146, 186)),
    "gather": dict(box=(1610, 660, 155, 330), chin=124, hip=190, foot=38, hand=(136, 186)),
    "flour": dict(box=(1828, 660, 170, 330), chin=122, hip=190, foot=55, hand=(149, 118)),
    "release": dict(box=(55, 1085, 175, 335), chin=120, hip=186, foot=36, hand=(154, 138)),
    "back": dict(box=(790, 1480, 155, 280), chin=116, hip=150, foot=42, hand=(132, 158)),
}
TURN_X, TURN_Y = 24, 9   # room added around the standing figure for the head that looks to the side

# ---------------------------------------------------------------- cutting
CLOTH = np.array([[17, 15, 22], [27, 24, 34], [40, 36, 49], [56, 51, 66], [74, 68, 84]], float)
GOLD = np.array([214, 170, 84])


def grown(m, size):
    return np.array(Image.fromarray((m * 255).astype("uint8")).filter(ImageFilter.MaxFilter(size))) > 0


def groups(m, reach=1):
    """The connected groups of a mask, as lists of (row, column)."""
    h, w = m.shape
    seen, out = np.zeros((h, w), bool), []
    for y, x in zip(*np.where(m)):
        if seen[y, x]:
            continue
        seen[y, x], todo, g = True, [(y, x)], []
        while todo:
            a, b = todo.pop()
            g.append((a, b))
            for i in range(max(0, a - reach), min(h, a + reach + 1)):
                for j in range(max(0, b - reach), min(w, b + reach + 1)):
                    if m[i, j] and not seen[i, j]:
                        seen[i, j] = True
                        todo.append((i, j))
        out.append(g)
    return out


def cut(ref, name):
    x, y, w, h = POSES[name]["box"]
    c = ref[y:y + h, x:x + w].astype(int)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    lum = .299 * r + .587 * g + .114 * b
    # the sheet's background: the fill from the border walks only where 3 x 3 pixels are background, so it cannot
    # slip through a thin outline and eat the dark boots; then it grows back to the outline
    bg = (lum > 15) & (lum < 47) & (b - r > 4) & (c.max(2) - c.min(2) < 32)
    core = np.array(Image.fromarray((bg * 255).astype("uint8")).filter(ImageFilter.MinFilter(3))) > 0
    core[0] = core[-1] = True
    core[:, 0] = core[:, -1] = True
    out = np.zeros_like(bg)
    for p in next(q for q in groups(core) if (0, 0) in q):
        out[p] = True
    for _ in range(2):
        out = grown(out, 3) & (bg | out)
    m = ~out
    Y, X = np.arange(h)[:, None], np.arange(w)[None, :]
    if name == "release":   # the water in front of the hands
        skin = (r > 140) & (r > g + 15) & (g > b)
        m &= ~((X > 148) & ~(skin | ((lum < 45) & (X < 166)))) & ~(X > 167)
    body = np.zeros_like(m)
    for p in max(groups(m), key=len):
        body[p] = True
    m = body
    # the coat: its mustard becomes the hat's near-black, shade for shade; its lit edges stay gold
    dr, dg = r - b, g - b
    red = (r - g) / np.maximum(1, dr)
    band = next(i for i in range(h) if ((lum[i] > 185) & (abs(dr[i]) < 40) & m[i]).sum() > 12)
    skin = (red > .52) & (lum > 118) & (dr > 30) & m
    for q in groups(skin):
        if len(q) < 30:
            for p in q:
                skin[p] = False
    near = grown(skin, 7)
    coat = m & (dr >= 12) & (dg >= 4) & (Y > band + 30) & ~(skin | near & (red > .42))
    stand = name == "stand"
    lit = coat & ((dr > 78) & (lum > 112) if stand else (dr > 100) & (lum > 132))
    for q in groups(lit, 2):
        ys, xs = [p[0] for p in q], [p[1] for p in q]
        crumb = len(q) < 6 if stand else (len(q) < 24 or max(ys) - min(ys) < 14 and len(q) < 60
                                          or name == "release" and max(ys) < 172 and max(xs) < 112)
        if crumb:
            for p in q:
                lit[p] = False
    t = np.clip((lum - 28) / 125, 0, .999) * 4
    k = t.astype(int)
    f = (t - k)[..., None]
    o = c.copy()
    o[coat] = (CLOTH[k] * (1 - f) + CLOTH[k + 1] * f)[coat]
    o[lit] = np.clip(np.clip(lum / 175, .7, 1.08)[..., None] * GOLD, 0, 255)[lit]
    if not stand:           # the side poses are drawn with darker skin than the one that looks out
        t = m & (skin | near & ~coat & (dr > 25) & (red > .42) & (lum > 60) & (Y > band + 22))
        o[t] = np.clip(o[t] * [1.17, 1.17, 1.28], 0, [242, 190, 160])
    a = np.dstack([o, m * 255]).astype("uint8")
    ys, xs = np.where(m)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def turned(a, r):
    """The standing figure with the head of the casting poses, looking to his side."""
    h, w = a.shape[:2]
    o = np.zeros((h + TURN_Y, 150, 4), "uint8")
    o[TURN_Y:, TURN_X:TURN_X + w] = a
    Y, X = np.mgrid[0:h + TURN_Y, 0:150]
    y, x = Y - TURN_Y, X - TURN_X
    o[y < 112] = 0
    o[(y >= 112) & (y < 119) & ((x < 20) | (x > 74))] = 0
    o[(y >= 112) & (y < 133) & (abs(x - 48) < 20 - np.maximum(0, y - 122))] = [27, 24, 34, 255]  # inside the collar
    o[(y >= 120) & (y < 136) & (abs(x - 52) < 8 - (y - 120) * .3)] = [150, 98, 78, 255]          # the neck
    head = r[:127]
    yy, xx = np.mgrid[0:127, 0:r.shape[1]]
    keep = (head[..., 3] > 0) & ((yy < 104) | ((xx > 62) & (xx < 104) & (yy < 117))
                                 | ((xx > 70) & (xx < 101) & (yy < 127 - abs(xx - 86) * .3)))
    keep &= ~((yy >= 100) & (xx < 58))
    ys, xs = np.where(keep)
    o[ys + TURN_Y - 1, xs + TURN_X - 29] = head[ys, xs]
    return o


def shut(a):
    a = a.copy()
    for x0, x1 in ((46, 57), (64, 73)):
        a[93:103, x0:x1, :3] = [226, 168, 140]
        a[101:103, x0:x1, :3] = [120, 76, 66]
    return a


# ---------------------------------------------------------------- bending and reducing
def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def draw(a, name, lean=0, squash=1, tail=0, breath=0, hip=0, dx=0):
    """One drawing, premultiplied, C x C. lean: the head this far forward; tail: the coat blown back; breath: the
    chest up; hip: the weight on one leg. All in sheet pixels."""
    p, h = POSES[name], a.shape[0]
    ox, oy = (TURN_X, TURN_Y) if name == "turn" else (0, 0)
    tall, chin, foot = TALL + oy, p["chin"], p["foot"]
    Y, X = np.mgrid[0:C, 0:C].astype(float)
    up = (C - 1 - Y) / squash
    want = tall - chin          # what is left for the body under the chin
    if name == "back":
        want *= .86
    head = chin - 1 - (up - want)
    if "hip" not in p:
        yy = np.where(up < want, h - 1 - up * (h - chin) / want, head)
    else:                       # the chest and arms keep more of their height than the long legs
        chest = (p["hip"] - chin) * .9
        legs = want - chest
        yy = np.where(up < legs, h - 1 - up * (h - p["hip"]) / legs,
                      np.where(up < want, p["hip"] - (up - legs) / .9, head))
    yy = yy + breath * smooth((up - want * .45) / (want * .5))
    q = np.clip(up / tall, 0, 1)
    x = X - FEET + foot - dx - lean * q * q * (3 - 2 * q) - hip * np.sin(np.pi * np.clip(up / (want * 1.25), 0, 1))
    if tail and "hip" in p:     # only what hangs behind the back leg, and never past the leg's edge
        low = smooth((yy / h - .52) / .42)
        edge = foot + 24 - 44 * smooth((yy / h - .6) / .22)
        w = smooth((edge - x) / 26)
        x = np.where(x < edge, np.minimum(x + tail * low * w, edge), x)
        yy = yy + abs(tail) * .25 * low * w
    elif tail:                  # both sides of the hem
        u, v = x - ox, yy - oy
        x = x + tail * np.where(u < 50, smooth((34 - u) / 16), smooth((u - 68) / 16)) * smooth((v - 150) / 45) * (v < 224)
    f = a.astype(float)
    f[..., :3] *= f[..., 3:] / 255
    return np.dstack([map_coordinates(f[..., i], [yy, x], order=1, cval=0) for i in range(4)])


def reduced(f, size):
    a = np.clip(f[..., 3], 0, 255)
    c = np.where(a[..., None] > 0, f[..., :3] * 255 / np.maximum(a, 1)[..., None], 0)
    im = Image.fromarray(np.dstack([np.clip(c, 0, 255), a]).astype("uint8"), "RGBA").convert("RGBa")
    return im.resize((size, size), Image.LANCZOS).convert("RGBA")


# ---------------------------------------------------------------- the drawings
STEPS = 12        # drawings of one breath
D = {}


def add(key, pose, **bend):
    D[key] = (pose, bend)


def chest(i):
    return 3.4 * (.5 - .5 * math.cos(2 * math.pi * i / STEPS))


def hem(i):
    return 2.6 * math.sin(2 * math.pi * (i - 2) / STEPS)


for i in range(STEPS):
    add(f"f{i}", "stand", breath=chest(i), tail=hem(i))                   # looks out
for i in range(STEPS):
    add(f"t{i}", "turn", breath=chest(i), tail=hem(i))                    # looks to his side
for i in range(STEPS):                                                     # weight on one leg
    add(f"h{i}", "stand", breath=chest(i), tail=hem(i) * 1.4, hip=float(-5.5 * smooth(min(1, i / 3, (STEPS - i) / 3))))
add("b0", "shut", breath=chest(0), tail=hem(0))
add("b6", "shut", breath=chest(6), tail=hem(6))
add("r0", "ready", lean=-5, tail=-4)
add("r1", "ready")
add("l0", "low", lean=3, tail=-5)
add("l1", "low", lean=5)
add("g1", "gather", tail=3)
add("g2", "gather", squash=.975, tail=7)
add("g3", "gather", squash=.95, lean=3, tail=11)
add("g4", "gather", squash=.94, lean=3, tail=8)
add("k1", "back", lean=-4, tail=-5)
add("k2", "back", lean=-15, squash=.97, tail=-9)
add("k3", "back", lean=-18, squash=.965, tail=-10)
add("x1", "release", lean=20, squash=.95, tail=10, dx=4)
add("x2", "release", lean=22, squash=.96, tail=13, dx=6)
add("x3", "release", lean=16, squash=.98, tail=15, dx=5)
add("x4", "release", lean=10, tail=11, dx=3)
add("x5", "release", lean=5, tail=9, dx=1)
add("x6", "release", lean=2, tail=-3)
add("x7", "release", tail=-6)
add("x8", "release")
add("o1", "flour", lean=-5, tail=6)
add("o2", "flour", lean=2)
add("o3", "flour", tail=-3)
add("n1", "ready", squash=.955, tail=9)
add("n2", "ready", squash=.985, tail=3)
KEYS = list(D)

# ---------------------------------------------------------------- the timing
AT = (80, 53)     # where fx_hydro.png draws the ball, in a drawing's page pixels
SIDE = (69, 60)   # where it floats at rest
# the cast at 30 fps: drawing, frames, the ball's centre from the hand
LINE = [("t0", 2, 14, 0), ("r0", 1, 9, -2), ("r1", 2, 9, -2), ("l0", 2, 8, 0), ("l1", 3, 8, 0), ("g1", 4, 10, 0), ("g2", 4, 12, 0),
        ("g3", 3, 14, 0), ("g4", 3, 14, 0), ("k1", 2, 12, -1), ("k2", 3, 12, -1), ("k3", 3, 12, -1),
        ("x1", 1, 8, 0), ("x2", 2, 8, 0), ("x3", 3, 8, 0), ("x4", 3, 8, 0), ("x5", 3, 8, 0), ("x6", 2, 8, 0), ("x7", 2, 8, 0),
        ("x8", 3, 8, 0), ("o1", 3, 8, -2), ("o2", 3, 8, -2), ("o3", 4, 8, -2), ("n1", 2, 8, -2), ("n2", 2, 8, -2),
        ("t0", 2, 0, 0), ("f0", 1, 0, 0)]


def hand(cuts, key):
    """Where the hand is in a drawing, in page pixels: the same bend applied to a mark on the hand."""
    pose, bend = D[key]
    mark = np.zeros_like(cuts[pose])
    x, y = POSES[pose]["hand"]
    mark[max(0, y - 3):y + 4, max(0, x - 3):x + 4] = 255
    m = draw(mark, pose, **bend)[..., 3]
    Y, X = np.mgrid[0:C, 0:C]
    return (X * m).sum() / m.sum() * S, (Y * m).sum() / m.sum() * S


def cast_table(cuts):
    release = sum(c for _, c, _, _ in LINE[:12])

    def spot(key, ox, oy):
        if "hand" not in POSES[D[key][0]]:
            return SIDE
        x, y = hand(cuts, key)
        return x + ox, y + oy
    steps, (px, py) = [], SIDE
    for key, count, ox, oy in LINE:
        x, y = spot(key, ox, oy)
        for j in range(1, count + 1):
            steps.append((KEYS.index(key), px + (x - px) * j / count, py + (y - py) * j / count))
        px, py = x, y
    hx, hy = spot("x3", 8, 0)
    table = []
    for i, (pose, x, y) in enumerate(steps):
        # the water's pictures: 0-12 it gathers, from 13 it is launched, from 36 the ball comes back
        fx = (i // 2 if i < 20 else 10 + i % 2 if i < 25 else 12) if i < release else min(44, 13 + i - release)
        if 13 <= fx < 36:
            x, y = hx, hy
        table.append([pose, fx, round(x - AT[0]), round(y - AT[1])])
    return table


def idle_table():
    """Four breaths: he looks out, shifts his weight, looks out and blinks, and watches the ball go round.
    The ball moves together with him: every step makes the window draw itself again, so there are few of them."""
    ms = 230
    events = []
    for n, row in enumerate("fhft"):
        for i in range(STEPS):
            key = KEYS.index(f"{row}{i}")
            if n == 0 and i == 6:
                events += [(KEYS.index("b6"), 130), (key, ms - 130)]
            elif i == 0 and n in (0, 3):     # he blinks as he turns
                events += [(KEYS.index("b0"), 100), (key, ms - 100)]
            else:
                events.append((key, ms))
    table, t, start = [], 0, 3 * STEPS * ms + 400
    for pose, length in events:
        end = t + length
        while t < end:
            d = min(ms // 2, end - t) if start <= t < start + 2000 else end - t
            x, y = SIDE[0], SIDE[1] + 2.2 * math.sin(2 * math.pi * (t + d / 2) / (STEPS * ms))
            u = (t - start) / 2000
            if 0 <= u <= 1:
                a = float(smooth(u)) * 2 * math.pi
                x += 9 * math.sin(a)
                y -= 17 * (1 - math.cos(a))
            step = [pose, round(x - AT[0]), round(y - AT[1])]
            if table and table[-1][:3] == step:
                table[-1][3] += d
            else:
                table.append(step + [d])
            t += d
    return table


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ref = np.array(Image.open(sys.argv[1]).convert("RGB"))
    cuts = {k: cut(ref, k) for k in POSES}
    cuts["turn"], cuts["shut"] = turned(cuts["stand"], cuts["ready"]), shut(cuts["stand"])
    stand = POSES["stand"]
    POSES["shut"] = stand
    POSES["turn"] = dict(chin=stand["chin"] + TURN_Y, foot=stand["foot"] + TURN_X)
    one, two = Image.new("RGBA", (N * len(D), N)), Image.new("RGBA", (2 * N * len(D), 2 * N))
    for i, (pose, bend) in enumerate(D.values()):
        f = draw(cuts[pose], pose, **bend)
        one.paste(reduced(f, N), (i * N, 0))
        two.paste(reduced(f, 2 * N), (i * 2 * N, 0))
    one.save(ROOT / "assets/gm_px.png", optimize=True)
    two.save(ROOT / "assets/gm_px2.png", optimize=True)
    ui = ROOT / "ui.html"
    with open(ui, encoding="utf-8", newline="") as fh:
        text = fh.read()
    for name, table in (("CAST", cast_table(cuts)), ("IDLE", idle_table())):
        text, n = re.subn(rf"(const {name} = )\[\[.*?\]\];", lambda m: m[1] + json.dumps(table, separators=(",", ":")) + ";", text)
        assert n == 1, name
    with open(ui, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    if len(sys.argv) > 2:
        cols, size = 10, 2 * N
        sheet = Image.new("RGB", (cols * size, -(-len(D) // cols) * size), (48, 38, 28))
        for i in range(len(D)):
            f = two.crop((i * size, 0, (i + 1) * size, size))
            sheet.paste(f, (i % cols * size, i // cols * size), f)
        sheet.save(sys.argv[2])
    print(f"{len(D)} drawings, tables written to ui.html")


if __name__ == "__main__":
    main()
