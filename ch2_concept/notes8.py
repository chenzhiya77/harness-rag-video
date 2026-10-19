import math, numpy as np, cv2
from PIL import Image, ImageDraw
from core import font, SANS_R, over

class Notes:
    """storyboard callouts: dashed leader from target p to the nearest edge of a text block at q (top-left), soft shadow under text"""
    def __init__(s, W, H, sc):
        s.W, s.H, s.sc = W, H, sc
        s.img = Image.new('RGBA', (W, H), (0, 0, 0, 0)); s.dr = ImageDraw.Draw(s.img)
        s.sh = Image.new('L', (W, H), 0); s.ds = ImageDraw.Draw(s.sh)
        s.f = font(SANS_R, 22 * sc); s.lh = 31 * sc
    def note(s, p, q, lines, col=(255, 255, 255, 215), dot=True, attach=None):
        sc, dr = s.sc, s.dr
        w = max(dr.textlength(l, font=s.f) for l in lines); h = s.lh * len(lines)
        x0, y0 = q; x1, y1 = x0 + w, y0 + h
        g = 9 * sc
        cands = {'l': (x0 - g, y0 + s.lh * 0.5), 'r': (x1 + g, y0 + s.lh * 0.5), 't': (x0 + min(w * 0.5, 60 * sc), y0 - g * 0.4),
                 'b': (x0 + min(w * 0.5, 60 * sc), y1 + g * 0.2), 'lb': (x0 - g, y1 - s.lh * 0.5), 'rb': (x1 + g, y1 - s.lh * 0.5)}
        ps = [p] if np.ndim(p[0]) == 0 else list(p)
        lw = max(1, int(1.4 * sc))
        for p in ps:
            a = cands[attach] if attach else min(cands.values(), key=lambda c: math.hypot(c[0] - p[0], c[1] - p[1]))
            L = math.hypot(a[0] - p[0], a[1] - p[1]); n = max(1, int(L / (9 * sc)))
            for i in range(0, n, 2):
                u0, u1 = i / n, min(n, i + 1) / n
                seg = [(p[0] + (a[0] - p[0]) * u0, p[1] + (a[1] - p[1]) * u0), (p[0] + (a[0] - p[0]) * u1, p[1] + (a[1] - p[1]) * u1)]
                dr.line(seg, fill=col, width=lw); s.ds.line(seg, fill=150, width=lw + 2)
            if dot:
                r = 4 * sc
                dr.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), outline=col, width=lw)
        for k, ln in enumerate(lines):
            yy = y0 + (k + 0.5) * s.lh
            dr.text((x0, yy), ln, font=s.f, fill=col, anchor='lm')
            s.ds.text((x0, yy), ln, font=s.f, fill=255, anchor='lm')
        return (x0, y0, x1, y1)
    def apply(s, disp, shadow=0.55):
        shm = cv2.GaussianBlur(np.asarray(s.sh, np.float32) / 255.0, (0, 0), 2.6 * s.sc + 0.4)
        disp = disp * (1 - np.clip(shm * shadow, 0, 1))[..., None]
        return over(disp, s.img)
