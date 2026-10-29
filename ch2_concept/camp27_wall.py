#!/usr/bin/env python3
"""
第 27 轮 · Ch2Camp 0–1.6 s 升过崖沿：营地尺度的崖壁（镜头贴着它沉到崖沿下、再升过崖沿）
  python camp27_wall.py
崖壁挂在崖沿下面（崖沿是 F0b 左下角缺口那条线 LIP，往两边延伸，见 LIP_XZ），在「崖壁坐标」里画：X 沿崖壁往右（米，营地的世界坐标），
b 是崖沿往下多少米。第一章的崖壁在 0.5–0.64 s 换成它，所以窟窗、小洞窟、栈道照第一章末帧的位置摆（第一章 1 px = M 米，见 ch1_cliff.json），
颜色照第一章的紫（远看换过去不跳），近看是营地的画法：一层层的砾岩、檐下的暗、冲沟和竖纹、岩层上的积沙、沙从崖沿往下流（被风吹向左）、
窟窗的光从下往上照。崖壁朝外，篝火在崖沿后面照不到，只有崖沿的边上沾一点火光。
输出 harness-rag-opening/public/ch2camp/wall/：coarse.jpg（远看，80 px/m）、detail.jpg（近看崖沿下 4.5 m，256 px/m）、wall.json
颜色是线性光，按 y = (x / (1 + x)) ^ (1 / 2.2) 编码（和 camp27_export.py 一样），着色器里解码；另出 wall_preview.jpg（显示用）
"""
import os, json, math, time
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2camp', 'wall') + os.sep
F, HOR, HC = 1228.0, 470.0, 1.6
# the camp's world and chapter 1's cliff (harness-rag-opening/src/ch2camp/model.ts: P0, CLIFF_Z)
FIRE_Z = 4.216
FIRE_X = (1150 - 960) * FIRE_Z / F
P0Z = FIRE_Z - 210.0
P0X = FIRE_X - (1092 - 960) * 210.0 / F
M = (2.0 - P0Z) / F                      # metres per chapter-1 px on the cliff face
RIM_V = 625.6                            # chapter 1's rim at the camp (y)
COARSE = dict(x0=-24.0, x1=18.0, b0=0.0, b1=16.0, ppm=80)
WALL_X0, WALL_X1 = COARSE['x0'], COARSE['x1']
DETAIL = dict(x0=-7.0, x1=6.0, b0=0.0, b1=4.5, ppm=256)


def LIP(x): return 930 + 0.00034 * x * x + 3 * math.sin(x / 37.0)


def lip_xz():
    """the rim in the camp's world (X, Z): F0b's notch lip between x -300 and 1600, the bay closing on the left, a straight face on the right"""
    pts = [[-60.0, 2.0], [-14.0, 2.1], [-8.0, 2.6], [-5.6, 3.55]]
    for x in range(-300, 1601, 50):
        z = F * HC / (LIP(x) - HOR)
        pts.append([round((x - 960) * z / F, 4), round(z, 4)])
    pts += [[0.89, 1.16], [1.2, 1.0], [60.0, 1.0]]
    return pts


def L(c):
    """a display colour (sRGB 0-255) -> the linear light that camp24's tone (x / (1 + 0.2 x), gamma 2.2) turns back into it"""
    v = (np.asarray(c, np.float64) / 255.0) ** 2.2
    return v / (1 - 0.2 * v)


def hash2(i, j, seed):
    return np.modf(np.sin(i * 127.1 + j * 311.7 + seed * 74.7) * 43758.5453)[0] % 1.0


def vnoise(x, y, seed):
    xi, yi = np.floor(x), np.floor(y)
    xf, yf = x - xi, y - yi
    u, v = xf * xf * (3 - 2 * xf), yf * yf * (3 - 2 * yf)
    a, b = hash2(xi, yi, seed), hash2(xi + 1, yi, seed)
    c, d = hash2(xi, yi + 1, seed), hash2(xi + 1, yi + 1, seed)
    return (a + (b - a) * u) + ((c + (d - c) * u) - (a + (b - a) * u)) * v


def fbm(x, y, seed, octaves=5, lac=2.03, gain=0.5):
    s, amp, tot = 0.0, 1.0, 0.0
    for k in range(octaves):
        s = s + vnoise(x * lac ** k, y * lac ** k, seed + 13 * k) * amp
        tot += amp; amp *= gain
    return s / tot


def arch_sdf(X, b, cx, cb, w, h):
    """signed distance (m) to a round-topped arch (centre cx, cb; width w, height h; b grows downward); < 0 inside:
    the union of the box under the round top's centre line and the full disc of the top"""
    r = w / 2
    top = cb - h / 2 + r
    qx, qy = np.abs(X - cx) - r, np.abs(b - (top + (cb + h / 2)) / 2) - ((cb + h / 2) - top) / 2
    box = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0)
    disc = np.hypot(X - cx, b - top) - r
    return np.minimum(box, disc)


def cliff_features():
    d = json.load(open(os.path.join(HERE, 'ch1_cliff.json'), encoding='utf-8'))
    tow = lambda u: P0X + (u - 960) * M
    wins = [dict(x=tow(w['x']), b=(w['y'] - RIM_V) * M, w=w['w'] * M, h=w['h'] * M) for w in d['windows'][1:]]
    minor = [dict(x=tow(w['x']), b=(w['y'] - RIM_V) * M, w=w['w'] * M, h=w['h'] * M) for w in d['minor']]
    walks = []
    for ri, ry in enumerate(d['rows']):
        xs = [w['x'] for w in d['windows'][1:] if w['row'] == ri]
        left, right = [x for x in xs if x < 985], [x for x in xs if x > 985]
        if left: walks.append((tow(min(left) - 26), tow(985 - 44), (ry + 17 - RIM_V) * M))
        if right: walks.append((tow(985 + 44), tow(max(right) + 26), (ry + 17 - RIM_V) * M))
    return wins, minor, walks


WINS, MINOR, WALKS = cliff_features()
# sand pouring over the rim (X at the top, length in m), blown left as it falls
POURS = [(-14.6, 3.6, 0.22), (-9.4, 2.4, 0.16), (-5.9, 4.6, 0.26), (-3.1, 1.7, 0.12), (-1.85, 3.1, 0.2), (2.4, 2.2, 0.15), (6.6, 3.9, 0.24), (11.2, 2.8, 0.18), (15.6, 3.3, 0.2)]


def wall_color(X, b, px_m):
    """linear radiance of the wall at (X, b) (2-D arrays, metres); px_m = metres per texel (for anti-aliasing).
    Painted the way F0b's notch is: a dark purple face, darkest under the lip, soft trickle stains, faint beds, warm light rising
    from the windows below; the windows and caves where chapter 1 has them"""
    sh = X.shape
    t = np.clip(b / 14.0, 0, 1)[..., None]
    col = L((30, 24, 68)) * (1 - t) + L((36, 28, 72)) * t                        # the face, a little warmer lower down
    col = col * (0.9 + 0.2 * fbm(X / 6.0, b / 3.0, 3, 3))[..., None]           # broad tonal variation
    col = col * (0.96 + 0.08 * fbm(X / 0.7, b / 0.35, 4, 4))[..., None]        # a little grain
    # faint beds: soft darker bands with a hint of light above, irregular spacing, a gentle wobble
    rng = np.random.default_rng(271)
    planes = np.cumsum(rng.uniform(0.6, 2.2, 20)) + 0.4
    wob = 0.09 * np.sin(X / 3.1 + 1.3) + 0.05 * np.sin(X / 1.1 + 0.4)
    bb = b - wob
    beds = np.zeros(sh)
    for k_, pk in enumerate(planes):
        a = 0.10 + 0.06 * ((k_ * 7919) % 5) / 4
        beds += -a * np.exp(-((bb - pk) / 0.11) ** 2) + 0.04 * np.exp(-((bb - pk + 0.17) / 0.09) ** 2)
    col = col * (1 + beds)[..., None]
    # trickle stains: soft light streaks down from the lip (sand that ran down), a few darker ones; leaning left with the wind
    r2 = np.random.default_rng(611)
    xcol = X[0]
    for _ in range(int((WALL_X1 - WALL_X0 + 8) * 0.9)):                    # the same streaks in the coarse and the detail texture
        xs = r2.uniform(WALL_X0 - 4, WALL_X1 + 4); ln = r2.uniform(1.0, 9.0); w = r2.uniform(0.05, 0.28)
        amp = r2.uniform(0.05, 0.16) * (1 if r2.uniform() < 0.75 else -0.8)
        j0, j1 = np.searchsorted(xcol, xs - 0.12 * ln - 4 * w * 2), np.searchsorted(xcol, xs + 4 * w * 2)
        if j1 <= j0: continue
        Xs, bs = X[:, j0:j1], b[:, j0:j1]
        u = np.clip(bs / ln, 0, 1)
        st = np.exp(-((Xs - (xs - 0.12 * u ** 1.5 * ln)) / (w * (1 + u))) ** 2) * (1 - u) ** 1.2 * (bs < ln)
        col[:, j0:j1] = col[:, j0:j1] * (1 + amp * st)[..., None] + (st * max(amp, 0) * 0.5)[..., None] * L((96, 88, 150)) * 0.15
    # the windows' light, rising up the face from below (and a little everywhere deeper down)
    warm = L((200, 118, 56))
    glow = np.zeros(sh)
    for wdw in WINS:
        if wdw['b'] > 45: continue
        rr = np.hypot((X - wdw['x']) / (wdw['w'] * 1.4), np.where(b < wdw['b'], (b - wdw['b']) / (wdw['h'] * 2.4), (b - wdw['b']) / (wdw['h'] * 1.0)))
        glow += np.exp(-rr ** 2)
    col += (0.07 * glow + 0.05 * np.clip(b / 10.0, 0, 1) ** 1.4)[..., None] * warm
    # sand pouring over the rim: soft falls, widening, blown left; a pale stain on the face under each
    sandc = L((132, 120, 170))
    for x0, ln, w0 in POURS:                                                   # straight, soft, a slight lean to the left
        j0, j1 = np.searchsorted(xcol, x0 - 0.2 * ln - 6 * w0), np.searchsorted(xcol, x0 + 6 * w0)
        if j1 <= j0: continue
        Xs, bs = X[:, j0:j1], b[:, j0:j1]
        u = np.clip(bs / ln, 0, 1)
        cxp = x0 - 0.15 * u ** 1.3 * ln
        wpo = w0 * (0.5 + 1.0 * u)
        fall = np.exp(-((Xs - cxp) / wpo) ** 2) * (1 - u) ** 1.1 * (bs < ln) * (0.65 + 0.35 * fbm(Xs / 0.05, bs / 0.6 - 3 * x0, 31, 3))
        col[:, j0:j1] = col[:, j0:j1] * (1 - 0.24 * fall[..., None]) + sandc * (0.24 * fall)[..., None] * (1 + 0.6 * u[..., None] * warm / sandc.max())
    # small dark caves, the lit windows (mid-tone, warm), the walkways (chapter 1's positions)
    for c in MINOR:
        if c['b'] > 45: continue
        d_ = arch_sdf(X, b, c['x'], c['b'], c['w'], c['h'])
        m = np.clip(0.5 - d_ / max(px_m, 0.03), 0, 1)
        col = col * (1 - 0.85 * m[..., None]) + (0.85 * m)[..., None] * L((10, 8, 30))
    for wdw in WINS:
        if wdw['b'] > 45: continue
        d_ = arch_sdf(X, b, wdw['x'], wdw['b'], wdw['w'], wdw['h'])
        frame = np.clip(0.5 - d_ / max(px_m, 0.02), 0, 1)
        lit = np.clip(0.5 - (d_ + 0.3) / max(px_m, 0.02), 0, 1)
        g = np.clip((b - (wdw['b'] - wdw['h'] / 2)) / wdw['h'], 0, 1)[..., None]
        col = col * (1 - frame[..., None]) + frame[..., None] * L((8, 6, 26))
        col = col * (1 - lit[..., None] * 0.95) + (lit * 0.95)[..., None] * (L((255, 230, 176)) * (1 - g) + L((232, 145, 58)) * g) * 0.75
    for xa, xb, wb in WALKS:
        x_lo, x_hi = min(xa, xb), max(xa, xb)
        on = np.clip((X - x_lo) / 0.3, 0, 1) * np.clip((x_hi - X) / 0.3, 0, 1)
        plank = np.clip(1 - np.abs(b - wb) / (0.09 + px_m), 0, 1) * on
        col = col * (1 - plank[..., None]) + plank[..., None] * L((36, 30, 80))
        col += (np.clip(1 - np.abs(b - (wb - 0.08)) / (0.03 + px_m), 0, 1) * on * 0.8)[..., None] * L((81, 72, 166)) * 0.5
        post = (np.abs(((X - x_lo) / (46 * M)) % 1.0 - 0.5) * 46 * M < 0.07 + px_m) & (b > wb) & (b < wb + 1.5) & (on > 0.5)
        col = np.where(post[..., None], L((20, 16, 52)), col)
    # under the lip: the darkest band; the lip itself a crisp warm line (lit from below), cool sky on its top edge
    col = col * (1 - 0.65 * np.exp(-b / 0.35))[..., None]
    col += (np.exp(-(b / max(0.012, px_m)) ** 2) * 0.62)[..., None] * L((255, 176, 104))
    col += (np.exp(-((b + 0.006) / max(0.008, px_m)) ** 2) * 0.3)[..., None] * L((150, 142, 232))
    return col


def enc(x):
    x = np.maximum(x, 0)
    return np.round(np.clip((x / (1 + x)) ** (1 / 2.2), 0, 1) * 255).astype(np.uint8)


def render(spec, name, rows=256):
    w, h = int(round((spec['x1'] - spec['x0']) * spec['ppm'])), int(round((spec['b1'] - spec['b0']) * spec['ppm']))
    out = np.zeros((h, w, 3), np.uint8)
    px = 1.0 / spec['ppm']
    for r0 in range(0, h, rows):
        r1 = min(h, r0 + rows)
        yy, xx = np.mgrid[r0:r1, 0:w].astype(np.float64)
        X = spec['x0'] + (xx + 0.5) * px
        b = spec['b0'] + (yy + 0.5) * px
        out[r0:r1] = enc(wall_color(X, b, px))
    Image.fromarray(out).save(OUT + name + '.jpg', quality=92)
    return w, h, out


if __name__ == '__main__':
    t0 = time.time()
    os.makedirs(OUT, exist_ok=True)
    meta = {'note': 'wall below the rim in wall coordinates: X (m, camp world), b (m below the rim); colour = linear light, y = (x/(1+x))^(1/2.2)',
            'lip_xz': lip_xz(), 'm_per_ch1_px': M, 'p0x': P0X}
    for spec, name in ((COARSE, 'coarse'), (DETAIL, 'detail')):
        w, h, img = render(spec, name)
        meta[name] = dict(spec, file=name + '.jpg', w=w, h=h)
        print(name, w, h, '%.1f MB' % (os.path.getsize(OUT + name + '.jpg') / 1e6), '%.0fs' % (time.time() - t0))
        if name == 'coarse':
            v = (img.astype(np.float64) / 255) ** 2.2
            x = v / np.maximum(1 - v, 1e-4)
            disp = np.clip(x / (1 + 0.2 * x), 0, 1) ** (1 / 2.2)
            Image.fromarray((disp * 255 + 0.5).astype(np.uint8)).resize((w // 2, h // 2), Image.LANCZOS).save(
                os.path.join(HERE, 'out25', 'tune', 'r27', 'wall_preview.jpg'), quality=90)
    json.dump(meta, open(OUT + 'wall.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('done %.0fs' % (time.time() - t0))
