"""第 24 轮：片头新角色的取材（小黄鸭在 Python 里按 duck.json 原尺寸拼；方块马用 Remotion 的 MascotPose 渲成透明 PNG）"""
import json, math
import numpy as np
from PIL import Image

R = '/data/harness-rag-opening/public/mascot/'
D = json.load(open(R + 'duck.json'))
_cache = {}

def _img(f):
    if f not in _cache: _cache[f] = Image.open(R + f).convert('RGBA')
    return _cache[f]

def _paste(c, f, rect, dx=0.0, dy=0.0, rot=0.0, pivot=None):
    w, h = max(1, round(rect['w'])), max(1, round(rect['h']))
    im = _img(f).resize((w, h), Image.LANCZOS)
    x, y = rect['x'] + dx, rect['y'] + dy
    if rot:
        px, py = pivot if pivot else (x + w / 2, y)
        pad = int(max(w, h))
        big = Image.new('RGBA', (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0)); big.alpha_composite(im, (pad, pad))
        big = big.rotate(rot, resample=Image.BICUBIC, center=(px - x + pad, py - y + pad))
        c.alpha_composite(big, (round(x) - pad, round(y) - pad))
    else:
        c.alpha_composite(im, (round(x), round(y)))

def _contour(pts, x):
    xs = [p[0] for p in pts]
    if x <= xs[0]: return pts[0][1]
    if x >= xs[-1]: return pts[-1][1]
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        if xa <= x <= xb: return ya + (yb - ya) * (x - xa) / max(1e-9, xb - xa)
    return pts[-1][1]

def _mouth(c, beak, bx, by):
    """DuckMascot.mouth: the open mouth between the beaks (dark red, lighter at the bottom), drawn before the lower beak moves down"""
    dy = D['beakOpen'] * beak
    if dy < 1: return
    up, lo = D['upperBeak'], D['lowerBeak']
    x0, x1 = max(up[0][0], lo[0][0]) + 14, min(up[-1][0], lo[-1][0]) - 14
    xs = list(range(int(x0), int(x1) + 1, 4))
    top = [(x + bx, _contour(up, x) - 10 + by) for x in xs]
    bot = [(x + bx, _contour(lo, x) + dy + 10 + by) for x in reversed(xs)]
    ys = [p[1] for p in top + bot]; y0, y1 = min(ys), max(ys)
    from PIL import ImageDraw
    m = Image.new('L', c.size, 0); ImageDraw.Draw(m).polygon(top + bot, fill=255)
    g = np.zeros((c.size[1], c.size[0], 4), np.uint8)
    v = np.clip((np.arange(c.size[1])[:, None] - y0) / max(1.0, y1 - y0), 0, 1)
    ca, cb = np.array([0x34, 0x10, 0x14], np.float32), np.array([0x68, 0x22, 0x28], np.float32)
    g[..., :3] = (ca * (1 - v[..., None]) + cb * v[..., None]).astype(np.uint8)
    g[..., 3] = np.asarray(m)
    c.alpha_composite(Image.fromarray(g, 'RGBA'))

def duck(eye='normal', lx=0.0, ly=0.0, dangle=0.0, beak=0.0):
    """full-res duck (canvas = duck.json canvas). eye: one of the 9 eye states; lx/ly: look (-1..1) -> eyes / beak shift like DuckMascot;
    dangle: 0..1 boots swing out a little (sitting on a bag, legs hanging); beak (r27 step 5): 0..1 open, like DuckMascot (the lower beak
    drops beakOpen px, the mouth shows between)"""
    cw, ch = D['canvas']['w'], D['canvas']['h']
    c = Image.new('RGBA', (cw, ch + 120), (0, 0, 0, 0))  # room below for dangling boots
    es, bs = D['eyeShift'], D['beakShift']
    for k, v in D['layers'].items():
        f, rect = v['file'], v['rect']
        if k in ('boot_l', 'boot_r'):
            side = -1 if k == 'boot_l' else 1
            (ax, ay), hw = D['shaft'][k]
            _paste(c, f, rect, dx=side * 10 * dangle, dy=3 * D['u'] * dangle * 0.5, rot=-side * 10 * dangle, pivot=(ax, ay))
        elif k in ('eye_0', 'eye_1'):
            e = D['eyes'][eye][k]
            _paste(c, e['file'], e['rect'], dx=es[0] * lx, dy=es[1] * ly)
        elif k in ('beak_lower', 'beak_upper'):
            if k == 'beak_lower' and beak > 0:
                _mouth(c, beak, bs[0] * lx, bs[1] * ly)
                _paste(c, f, rect, dx=bs[0] * lx, dy=bs[1] * ly + D['beakOpen'] * beak)
            else:
                _paste(c, f, rect, dx=bs[0] * lx, dy=bs[1] * ly)
        else:
            _paste(c, f, rect)
    return c

def eye_center(i, eye='normal', lx=0.0, ly=0.0):
    e = D['eyes'][eye]['eye_%d' % i]['rect']; es = D['eyeShift']
    return (e['x'] + e['w'] / 2 + es[0] * lx, e['y'] + e['h'] / 2 + es[1] * ly)

def horse(eyeT='3.183', flip=True):
    """standing horse from out/horsestand15_<eyeT>/s000.png (SCALE 1.5), cropped to its bbox; flip=True -> head to the left"""
    im = Image.open('/data/harness-rag-opening/out/horsestand15_%s/s000.png' % eyeT).convert('RGBA')
    im = im.crop(im.getbbox())
    return im.transpose(Image.FLIP_LEFT_RIGHT) if flip else im
