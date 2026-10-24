#!/usr/bin/env python3
"""Draw the mainline-added horse eye states (blink, happy) into pieces/.

The source pack ships normal + surprised only. These two closed-eye states keep
the pack's ink colour (#0a0b0b) and the rounded-stroke language of the duck's
miyanxiao eye, and sit on the normal eye's centre in the 320x431 head canvas.

Usage: python draw_eye_states.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
OUT = HERE / "pieces"

HEAD_SCALE = 8                     # saved px per head-canvas px (normal eye is ~8.2x)
DRAW_SCALE = 32                    # supersample before downsampling to HEAD_SCALE
INK = (10, 11, 11, 255)

# shape = quadratic control points in head-canvas px + stroke width
STATES = {
    "blink": {
        "rect": (78, 208, 48, 18),
        "p0": (85, 215),
        "c": (102, 221),
        "p1": (119, 215),
        "width": 10,
    },
    "happy": {
        "rect": (77, 189, 50, 38),
        "p0": (84, 220),
        "c": (102, 196),
        "p1": (120, 220),
        "width": 9,
    },
}


def quad(p0, c, p1, n=160):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u * u * p0[0] + 2 * u * t * c[0] + t * t * p1[0],
                    u * u * p0[1] + 2 * u * t * c[1] + t * t * p1[1]))
    return out


for name, s in STATES.items():
    x, y, w, h = s["rect"]
    img = Image.new("RGBA", (w * DRAW_SCALE, h * DRAW_SCALE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pts = [((px - x) * DRAW_SCALE, (py - y) * DRAW_SCALE)
           for px, py in quad(s["p0"], s["c"], s["p1"])]
    width = s["width"] * DRAW_SCALE
    draw.line(pts, fill=INK, width=width, joint="curve")
    r = width / 2
    for px, py in (pts[0], pts[-1]):
        draw.ellipse([px - r, py - r, px + r, py + r], fill=INK)
    img = img.resize((w * HEAD_SCALE, h * HEAD_SCALE), Image.LANCZOS)
    path = OUT / f"eye_{name}.png"
    img.save(path)
    print(f"{path.name}: {img.width}x{img.height}, rect x={x} y={y} w={w} h={h}")

# sanity: arc peak of each stroke (head-canvas y at t=0.5)
for name, s in STATES.items():
    peak = (s["p0"][1] + 2 * s["c"][1] + s["p1"][1]) / 4
    print(f"{name}: stroke centre at x=102 is y={peak:.1f}")
