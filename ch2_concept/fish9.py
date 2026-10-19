"""fish9 - the kingfisher-coloured fish (the chunk after it dives: 翠蓝背, 橙腹, white throat, orange cheek, gold 字迹 along the flank)."""
import math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
from core import *
from scipy_free import catmull

TEXT = '出玉门关后玄奘独行穿越莫贺延碛四夜五日滴水未进'
TOP = [(0.0, 0.0), (0.035, -0.036), (0.11, -0.079), (0.24, -0.104), (0.42, -0.109), (0.60, -0.088), (0.75, -0.051), (0.845, -0.030)]
BOT = [(0.845, 0.027), (0.77, 0.037), (0.63, 0.070), (0.47, 0.095), (0.30, 0.099), (0.15, 0.079), (0.05, 0.042), (0.0, 0.006)]
CAUDAL = [(0.835, -0.036), (0.90, -0.085), (0.965, -0.150), (1.0, -0.162), (0.982, -0.10), (0.945, -0.02), (0.94, 0.0),
          (0.945, 0.02), (0.982, 0.095), (1.0, 0.155), (0.965, 0.142), (0.90, 0.08), (0.835, 0.032)]
DORSAL = [(0.37, -0.122), (0.42, -0.200), (0.47, -0.226), (0.52, -0.205), (0.585, -0.112)]
PECT = [(0.185, 0.045), (0.25, 0.095), (0.31, 0.135), (0.335, 0.118), (0.27, 0.060), (0.215, 0.035)]
PELV = [(0.44, 0.104), (0.49, 0.150), (0.535, 0.168), (0.545, 0.140), (0.50, 0.100)]
ANAL = [(0.62, 0.082), (0.66, 0.130), (0.72, 0.140), (0.75, 0.098), (0.745, 0.050)]

def _poly(pts, n=12, closed=True):
    P = np.asarray(pts, np.float64)
    if closed: P = np.vstack([P, P[:1]])
    return catmull(P, n * len(pts))

def fish_sprite(Lpx=600, ss=3, flank_text=TEXT, drift=5, seed=2, glow=1.0, mouth_open=0.0, mirror_text=False):
    """returns dict(col premult linear, al, em, size, nose, tail) in canvas px; fish faces LEFT (nose at x small)"""
    rng = np.random.default_rng(seed)
    S = Lpx * ss; Wc, Hc = int(S * 1.55), int(S * 0.62); ox, oy = int(S * 0.08), int(S * 0.31)
    U = lambda p: (ox + p[0] * S, oy + p[1] * S)
    body = [U(p) for p in _poly(TOP[:-1] + [TOP[-1]] + BOT, 14)]
    img = Image.new('RGBA', (Wc, Hc), (0, 0, 0, 0))
    def fin(pts, col, alpha, rays=7, base=None):
        lay = Image.new('RGBA', (Wc, Hc), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        poly = [U(p) for p in _poly(pts, 10)]
        d.polygon(poly, fill=col + (alpha,))
        P = np.asarray(pts); b0 = P[0]; b1 = P[-1]
        for k in range(rays):
            t = (k + 0.5) / rays; bp = b0 * (1 - t) + b1 * t
            tip = P[len(P) // 2] if base is None else base
            j = min(len(P) - 2, max(1, int(round(1 + t * (len(P) - 3)))))
            d.line([U(bp), U(P[j] * 0.92 + bp * 0.08)], fill=tuple(int(c * 0.7) for c in col) + (min(255, alpha + 50),), width=max(1, int(ss * 1.3)))
        return lay
    # far-side fins first (drawn behind), body, near fins
    img.alpha_composite(fin(DORSAL, (40, 150, 200), 150, 8))
    img.alpha_composite(fin(CAUDAL, (34, 140, 196), 175, 12))
    img.alpha_composite(fin(ANAL, (236, 128, 52), 150, 6))
    img.alpha_composite(fin(PELV, (240, 140, 60), 160, 5))
    mask = Image.new('L', (Wc, Hc), 0); ImageDraw.Draw(mask).polygon(body, fill=255)
    m = np.asarray(mask).astype(np.float32) / 255
    yy, xx = np.mgrid[0:Hc, 0:Wc].astype(np.float32)
    X = (xx - ox) / S; Y = (yy - oy) / S
    # back / belly split follows the body (a bit below the axis toward the head)
    split = 0.012 + 0.02 * np.clip(X, 0, 1)
    tb = np.clip((Y - split) / 0.05 + 0.5, 0, 1)
    back_hi, back_lo = np.array(hexs('#2FC0E8')), np.array(hexs('#0A4F86'))
    belly_hi, belly_lo = np.array(hexs('#FFB25A')), np.array(hexs('#E8701E'))
    tback = np.clip((-Y) / 0.12, 0, 1)
    back = back_hi * (1 - tback[..., None] ** 0.8) + back_lo * (tback[..., None] ** 0.8)
    belly = belly_lo * (1 - np.clip((Y - 0.03) / 0.08, 0, 1)[..., None]) + belly_hi * np.clip((Y - 0.03) / 0.08, 0, 1)[..., None]
    col = back * (1 - tb[..., None]) + belly * tb[..., None]
    # iridescent sheen bands on the back + scale pattern
    sheen = 0.5 + 0.5 * np.sin(X * 46 + Y * 18)
    col = col + np.array(hexs('#9AF4FF')) * (0.10 * sheen * (1 - tb) * np.clip(1 - tback * 1.2, 0, 1))[..., None]
    sx, sy = X * 70, Y * 70 + 0.5 * np.sin(X * 35)
    cell = np.hypot((sx % 1) - 0.5, (sy % 1) - 0.0)
    scale = np.clip(1 - np.abs(cell - 0.48) / 0.08, 0, 1) * np.clip((X - 0.18) / 0.06, 0, 1) * np.clip((0.84 - X) / 0.05, 0, 1)
    col = col * (1 - 0.10 * scale[..., None])
    # head: blue crown, orange cheek patch, white throat and the white neck flash (kingfisher markings)
    def ell(cx, cy, rx, ry, soft=0.25):
        d = np.hypot((X - cx) / rx, (Y - cy) / ry); return np.clip((1 - d) / soft, 0, 1)
    cheek = ell(0.125, 0.012, 0.050, 0.030)
    col = col * (1 - cheek[..., None]) + np.array(hexs('#F08A2C')) * cheek[..., None]
    throat = ell(0.07, 0.042, 0.055, 0.022) * np.clip((Y - 0.018) / 0.02, 0, 1)
    col = col * (1 - throat[..., None]) + np.array(hexs('#F4F1E6')) * throat[..., None]
    flash = ell(0.178, -0.022, 0.011, 0.014)
    col = col * (1 - flash[..., None]) + np.array(hexs('#EAF6F4')) * flash[..., None]
    crown = np.clip((-Y - 0.01) / 0.03, 0, 1) * np.clip((0.2 - X) / 0.05, 0, 1)
    col = col * (1 - 0.5 * crown[..., None]) + np.array(hexs('#1E8FCB')) * 0.5 * crown[..., None]
    # gill cover arc + mouth + eye
    gill = np.clip(1 - np.abs(np.hypot((X - 0.10) / 1.0, (Y - 0.005) / 1.35) - 0.088) / 0.004, 0, 1) * (X > 0.12) * (np.abs(Y) < 0.08)
    col = col * (1 - 0.35 * gill[..., None])
    # dorsal rim light (moon from above) and belly shade
    edge = cv2.GaussianBlur(m, (0, 0), ss * 3)
    rim = np.clip((m - edge) * 3, 0, 1) * (Y < 0)
    col = col * (0.80 + 0.20 * np.clip(1 - Y / 0.12, 0, 1))[..., None] + np.array(hexs('#DFFBFF')) * (0.55 * rim)[..., None]
    base = np.dstack([col, m])
    body_img = Image.fromarray((np.clip(base, 0, 1) * 255).astype(np.uint8), 'RGBA')
    img.alpha_composite(body_img)
    d = ImageDraw.Draw(img)
    ex, ey, er = U((0.072, -0.018))[0], U((0.072, -0.018))[1], 0.021 * S
    d.ellipse((ex - er * 1.25, ey - er * 1.25, ex + er * 1.25, ey + er * 1.25), fill=(236, 200, 120, 255))
    d.ellipse((ex - er, ey - er, ex + er, ey + er), fill=(12, 14, 20, 255))
    d.ellipse((ex - er * 0.55, ey - er * 0.65, ex - er * 0.05, ey - er * 0.15), fill=(240, 250, 255, 255))
    d.line([U((0.0, 0.004)), U((0.045, 0.012 + mouth_open))], fill=(60, 30, 20, 220), width=max(1, int(ss * 1.6)))
    img.alpha_composite(fin(PECT, (246, 150, 64), 175, 6))
    # gold 字迹 along the lateral line (emissive layer)
    em = Image.new('L', (Wc, Hc), 0); de = ImageDraw.Draw(em)
    n = 14; chars = flank_text[:n]
    # mirror_text: for place(..., flip=True) the canvas gets flipped, so each glyph is pre-mirrored and the order reversed
    # -> on screen the text reads upright from the tail to the head
    def glyph(dst, ch, xy, size, fill, rot=0.0):
        if not mirror_text and rot == 0.0:
            ImageDraw.Draw(dst).text(xy, ch, font=font(SERIF, size), fill=fill, anchor='mm'); return dst
        b = int(size * 1.6) + 4
        im = Image.new('L', (b, b), 0); ImageDraw.Draw(im).text((b / 2, b / 2), ch, font=font(SERIF, size), fill=fill, anchor='mm')
        if mirror_text: im = im.transpose(Image.FLIP_LEFT_RIGHT)
        if rot: im = im.rotate(rot, resample=Image.BICUBIC)
        lay = Image.new('L', (Wc, Hc), 0); lay.paste(im, (int(round(xy[0] - b / 2)), int(round(xy[1] - b / 2))))
        return Image.fromarray(np.maximum(np.asarray(dst), np.asarray(lay)))
    for k, ch in enumerate(chars):
        t = k / (n - 1); x = 0.23 + t * 0.56
        y = -0.004 + 0.012 * math.sin(t * 3.0) - 0.004
        hgt = 0.036 * (1 - 0.45 * t)
        if mirror_text: ch = chars[n - 1 - k]
        em = glyph(em, ch, U((x, y)), max(6, int(hgt * S)), int(255 * (0.95 - 0.3 * t)))
    # a few characters loosening off the tail
    for k in range(drift):
        ch = flank_text[n + k % max(1, len(flank_text) - n)]
        x = 1.05 + 0.09 * k + rng.normal(0, 0.012); y = rng.normal(0, 0.05)
        em = glyph(em, ch, U((x, y)), int(0.032 * S * (1 + 0.15 * k)), int(255 * (0.75 - 0.12 * k)), rot=rng.uniform(-25, 25))
    a = np.asarray(img).astype(np.float32) / 255
    e = np.asarray(em).astype(np.float32) / 255
    ink = cv2.GaussianBlur(e, (0, 0), ss * 0.8) * a[..., 3]
    a[..., :3] = a[..., :3] * (1 - 0.55 * ink[..., None]) + np.array(hexs('#7A4A10')) * (0.55 * ink)[..., None]
    sm = lambda z: cv2.resize(z, (Wc // ss, Hc // ss), interpolation=cv2.INTER_AREA)
    al = sm(a[..., 3]); col = sm((a[..., :3] ** 2.2) * a[..., 3:4]); e = sm(e)
    return dict(col=col.astype(np.float32), al=al.astype(np.float32), em=e.astype(np.float32), ss=ss,
                nose=(ox / ss, oy / ss), tail=((ox + S * 1.0) / ss, oy / ss), L=Lpx)

def place(hdr, F, nose_xy, angle_deg, Lpx, flip=False, tint=None, fog=None, gold=1.0, bend=0.0):
    """rotate/scale the sprite so its nose lands at nose_xy; angle: direction nose->tail in screen degrees (0 = tail to the right)"""
    H, W = hdr.shape[:2]
    col, al, em = F['col'], F['al'], F['em']
    if bend:
        h, w = al.shape; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        t = (xx - F['nose'][0]) / F['L']
        dy = bend * F['L'] * (t ** 2) * 0.12
        mx, my = xx, yy - dy
        col = cv2.remap(col, mx, my, cv2.INTER_LINEAR); al = cv2.remap(al, mx, my, cv2.INTER_LINEAR); em = cv2.remap(em, mx, my, cv2.INTER_LINEAR)
    k = Lpx / F['L']
    if flip:
        col, al, em = col[::-1].copy(), al[::-1].copy(), em[::-1].copy()
        nose = (F['nose'][0], al.shape[0] - F['nose'][1])
    else: nose = F['nose']
    M = cv2.getRotationMatrix2D(nose, -angle_deg, k)
    M[:, 2] += np.array(nose_xy) - np.array(nose)
    wc = cv2.warpAffine(col, M, (W, H), flags=cv2.INTER_LINEAR); wa = cv2.warpAffine(al, M, (W, H), flags=cv2.INTER_LINEAR)
    we = cv2.warpAffine(em, M, (W, H), flags=cv2.INTER_LINEAR)
    if tint is not None: wc = wc * np.asarray(tint, np.float32)[None, None]
    if fog is not None: wc = wc + fog * wa[..., None]
    hdr *= (1 - wa[..., None]); hdr += wc
    g = hexlin('#FFC46B')
    g = hexlin('#FFB347')
    hdr += g * (we * 0.75 * gold)[..., None] + g * (cv2.GaussianBlur(we, (0, 0), 3.0) * 0.9 * gold)[..., None]
    return wa, M

if __name__ == '__main__':
    F = fish_sprite(700)
    h, w = F['al'].shape
    hdr = np.zeros((h + 100, w + 100, 3), np.float32) + hexlin('#0B2A33') * 0.3
    place(hdr, F, (60 + F['nose'][0], 50 + F['nose'][1]), 0.0, 700, tint=(0.9, 0.9, 0.9))
    save(finish(bloom(hdr, 0.3), bg_top='#000000', bg_bot='#000000', vignette=0.0, grain=0.0), 'out9/fish_test.png')
