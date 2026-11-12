#!/usr/bin/env python3
"""
第 30 轮（续 7）· 回程 C（61.0–62.2 s）：收星、圆窗、进瞳孔——F10 的画法按时间铺开（Python 标准答案，GPU 照它逐像素搬：retframe.ts）。
这一段镜头竖直朝上（m28：沿 #02 坠落线旁边 3 gu 的一条竖线，对数距离推向盘面上方 12 gu 的圆窗），从这里看星系是薄薄的一层：
3D 星系渲出来几乎全黑、零星几点，F10 画的是满屏的紫和放射状的星线（预演的注释：光和颜色照 F10）。所以照 F10 的做法：
  - 星云：屏幕上的紫色 fbm（return24.nebula），越推越往外扩（比例 = 窗的放大倍数的平方根），径向模糊的长度跟推进速度走
  - 近星：预演的 2600 颗（ret.json neb.streak，3D，1100 颗在 61.36 s 穿过的盘面那一层），每颗从它的位置拉到「刚才相对镜头的位置」
    （预演 τ = 0.06 s），越靠尾越暗；光照 F10：σ 0.8 px 的软线，星的光摊在整条线上，总的光按 61.4 s 和 F10 一样定（STREAK_K）
  - 圆窗：return24.draw_eye_window 整张按窗离镜头的距离缩放（F10 61.4 s 的半轴 280 × 301 px）；窗四周的暗、窗框、火光的焦外光斑、
    火星、马灯的光斑都跟着放大；火光一闪一闪、火星往上飘（预演）
  - #02 / #07：m28.neb_star 的位置投影；拽的时候是金星 + 绷直的金丝 + 琥珀尾巴（预演 world28 的：收线时走过的 3D 位置、
    0.3 s 内 26 个点，从现在的镜头看；画成 F10 的尾巴），挂上以后是琥珀小珠（m28 的大小）
  - 答案珠：在画面正中，大小照 m28（88 px，61.75 s 起往前冲、变小），F9 / F10 的画法加上「莫贺延碛」；62.08–62.12 s 和星、金丝一起淡掉（预演）
  - 收尾照 return24.finish（发光层半尺寸），62.05–62.13 s 淡进预演的暗蓝（sRGB 7 / 6 / 26），62.2 s 交给 Ch2Camp
  - 180° 快门：8 个子帧的 (图, 发光层) 平均以后再收尾（同 final30_under）
  - 续 23（回程 B ③）：从 60.6 s 起（云的那一刀之后）就是这一套：云絮一开始满帧、按 sstep(60.6, 61.0) 收到 61.0 s 的那一圈；星线 60.62–60.75 s
    亮起来；金丝收线以前也连着；60.55–60.75 s 盖白（#EEF3FF，显示空间）。61.0 s 起和以前逐位一样（#07 的金丝 61.0–61.1 s 多画一根）
用法（ch2_concept/ 里）：python final30_ret.py ref 61.0 61.4 61.9  -> out30/ret/c_61.400.png（+ _nograin；一帧约 55 s）
                         python final30_ret.py ref1 61.4             （一个子帧，快看）
                         python final30_ret.py export                -> harness-rag-opening/public/ch2final/ret/（GPU 的数据）
"""
import json, math, os, sys, time

import cv2
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import Cam, add_gauss, bloom, aces, font, SERIF, hexlin, smoothstep  # noqa: E402
from clouds import fbm_tile  # noqa: E402
import m28  # noqa: E402

W, H = 1920, 1080
CX, CY = 960.0, 540.0
T0, T1, TF10 = 60.6, 62.2, m28.TF10                     # r30 续 23: from the cut (回程 B ③: out of F5's cloud sea; return C proper from 61.0)
T_C = 61.0
def white(t):
    """r30 续 23: the white round the cloud cut (the previz's white2, as the 26.0 s one: display #EEF3FF)"""
    return float(sstep(60.55, 60.6, t)) * (1.0 - float(sstep(60.6, 60.75, t)))
WHITE = np.array([0xEE, 0xF3, 0xFF], np.float32) / 255.0
def wisp_par(t):
    """r30 续 23: the wisps' threshold and inner ring: 60.6 s we are still in the cloud sea (dense, the whole frame), flung out to
    return C's (61.0 s on: exactly its constants)"""
    if t >= T_C: return (-0.1, 0.9, 640.0, 1060.0)
    u = float(sstep(m28.TCL, T_C, t))
    return (-0.9 + 0.8 * u, 0.1 + 0.8 * u, -200.0 + 840.0 * u, 200.0 + 860.0 * u)
D10 = float(m28.neb_D(TF10))
EA10, EB10 = 280.0, 301.0                         # F10: the eye window's half axes at 61.4 s (px)
LANT = (0.24, -0.50)                              # the lantern disc (mirrored sprite highlight), in half axes
STREAK_TAU = 0.06                                  # the previz's near-star trails (s)
OUT = os.path.join(HERE, 'out30', 'ret')
SCN = json.load(open(os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2previz', 'ret.json'), encoding='utf-8'))
L_ = lambda c: (np.asarray(c, np.float32) / 255.0) ** 2.2
sstep = lambda a, b, x: smoothstep(a, b, x)


def gone_vis(t):
    """the previz (world28: gone = sstep(62.08, 62.12)): the bead, #02 / #07, the threads and tails fade out"""
    return 1.0 - float(sstep(62.08, 62.12, t))
def scale(t):
    """the window's size on screen relative to F10's (1 at 61.4 s)"""
    return D10 / float(m28.neb_D(t))


def rate(t):
    """the push: -d ln D / dt"""
    return m28.RA_NEB + m28._KR * (max(t, m28.TCL) - m28.TCL)


def cam_at(t, w=W, h=H):
    c = Cam.__new__(Cam)
    c.pos = m28.neb_cam(t)[0].astype(np.float64); c.f = m28.F_NEB.astype(np.float64); c.r = m28.R_NEB.astype(np.float64); c.u = m28.U_NEB.astype(np.float64)
    c.W, c.H = w, h; c.F = m28.FPX_NEB * h / 1080.0
    return c


# ---------------------------------------------------------------- tiles (return24.tile_sampler: periodic fbm, cv2.remap with wrap)
_T = {}
def tile(N, beta, seed, period):
    key = (N, beta, seed)
    if key not in _T: _T[key] = fbm_tile(N, beta, seed).astype(np.float32)
    t = _T[key]
    def f(x, y):
        u = (np.asarray(x, np.float32) / period * N) % N; v = (np.asarray(y, np.float32) / period * N) % N
        return cv2.remap(t, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    return f
TILES = [(1024, 3.3, 51, 1700.0), (1024, 3.0, 52, 620.0), (512, 3.6, 53, 900.0), (512, 3.0, 54, 700.0), (256, 3.0, 61, 600.0)]


# ---------------------------------------------------------------- the nebula (return24.nebula, moving)
NEB_GAMMA = 0.5
ZB_N, ZB_STEP = 20, 0.0065                         # F10's radial blur at 61.4 s
def wisp_w(t):
    """the cloud well's rim we just came through: wisps flung out past the frame (F10 has them at 61.4), gone as the window fills"""
    return 1.0 - float(sstep(61.45, 61.75, t))
def nebula_field(t, h=H, w=W):
    """the nebula before the radial blur: return24.nebula's colours, its pattern spread out as we close in"""
    k = scale(t) ** NEB_GAMMA
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    X = (xx + 0.5) * (W / w); Y = (yy + 0.5) * (H / h)
    Xs, Ys = CX + (X - CX) / k, CY + (Y - CY) / k
    g1 = tile(*TILES[0])(Xs, Ys); g2 = tile(*TILES[1])(Xs, Ys); g3 = tile(*TILES[2])(Xs, Ys)
    dens = np.clip(0.45 + 0.42 * g1 + 0.18 * g2, 0, None)
    dust = sstep(0.35, 1.2, g3) * 0.75
    col = L_((16, 10, 40)) + L_((120, 70, 205)) * (0.16 * dens ** 1.6)[..., None] + L_((215, 95, 185)) * (0.10 * np.clip(dens - 0.75, 0, None) ** 1.5)[..., None] \
        + L_((70, 95, 215)) * (0.05 * np.clip(0.55 - dens, 0, None))[..., None]
    col = col * (1 - dust[..., None])
    r = np.sqrt((X - CX) ** 2 + (Y - CY) ** 2)
    lo, hi, r0, r1 = wisp_par(t)
    wm = sstep(lo, hi, tile(*TILES[3])(Xs, Ys)) * sstep(r0, r1, r) * wisp_w(t)
    col = col * (1 - 0.7 * wm[..., None]) + L_((205, 182, 238)) * (0.24 * wm)[..., None]
    return col.astype(np.float32)
def zoom_step(t):
    return ZB_STEP * rate(t) / rate(TF10)
def zoom_blur(a, t):
    """return24.zoom_blur: the mean of ZB_N copies magnified about the centre by 1 / (1 - step i)"""
    hh, ww = a.shape[:2]; step = zoom_step(t); acc = np.zeros_like(a)
    cx, cy = CX * ww / W, CY * hh / H
    for i in range(ZB_N):
        sc = 1 - step * i
        yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32)
        mx = cx + (xx - cx) / sc; my = cy + (yy - cy) / sc        # cv2.warpAffine(M: p -> sc p + (1 - sc) c) reads src at M^-1(dst)
        acc += cv2.remap(a, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return acc / ZB_N


# ---------------------------------------------------------------- near stars (ret.json neb.streak) streaking past
PAL = np.array([hexlin('#EEEAFF'), hexlin('#B9C8FF'), hexlin('#E1C2FF'), hexlin('#FFDCB8')], np.float32)
STREAK_SIG = 0.8                                   # F10's streaks: gaussian splats of sigma 0.8 px
STREAK_K = 44.0                                    # a star's light (spread along its streak), set so 61.4 s carries F10's streak light
STREAK_LMIN = 6.0                                  # px: shorter streaks keep the light of a 6 px one (a dot)
def streak_fade(t):
    fin = float(sstep(m28.TCL + 0.02, m28.TCL + 0.15, t)) if t < T_C else 1.0   # r30 续 23: they come on after the cut (the previz's uA)
    return fin * (1.0 - float(sstep(61.85, 62.05, t)))                       # the previz (uA)
def streaks_draw(hdr, t):
    """each star: a soft line from where it is to where it was relative to us STREAK_TAU ago (the previz), bright at the head;
    the previz's brightness (b, 1.6 / (0.6 + 0.08 d^2)) spread along the streak as F10 spreads it (light / length)"""
    S = np.asarray(SCN['neb']['streak'], np.float64)
    fade = streak_fade(t)
    if fade <= 0: return 0
    c = cam_at(t, hdr.shape[1], hdr.shape[0]); c0 = cam_at(max(t - STREAK_TAU, m28.TCL), hdr.shape[1], hdr.shape[0])
    vel = c.pos - c0.pos                                        # the trail end = p + (c - c0): where it was relative to us
    hh, ww = hdr.shape[:2]; sc = ww / W; m = np.zeros((hh, ww, 3), np.float32); n = 0
    sg = STREAK_SIG * sc; pad = 3.5 * sg + 1
    for p, b, ci in zip(S[:, :3], S[:, 3], S[:, 4].astype(int)):
        a3 = p - c.pos; za = a3 @ c.f
        if za <= 0.02: continue
        e3 = p + vel - c.pos; ze = e3 @ c.f
        if ze <= 0.02: continue
        d = float(np.linalg.norm(a3))
        I = b * min(max(1.6 / (0.6 + d * d * 0.08), 0.0), 1.0)
        ax, ay = ww / 2 + c.F * (a3 @ c.r) / za, hh / 2 - c.F * (a3 @ c.u) / za
        bx, by = ww / 2 + c.F * (e3 @ c.r) / ze, hh / 2 - c.F * (e3 @ c.u) / ze
        if max(ax, bx) < -pad or min(ax, bx) > ww + pad or max(ay, by) < -pad or min(ay, by) > hh + pad: continue
        x0, x1 = max(0, int(math.floor(min(ax, bx) - pad))), min(ww, int(math.ceil(max(ax, bx) + pad)))
        y0, y1 = max(0, int(math.floor(min(ay, by) - pad))), min(hh, int(math.ceil(max(ay, by) + pad)))
        if x0 >= x1 or y0 >= y1: continue
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy
        A = I * STREAK_K * fade * sc / max(math.sqrt(L2), STREAK_LMIN * sc)
        tt = np.clip(((xx + 0.5 - ax) * dx + (yy + 0.5 - ay) * dy) / max(L2, 1e-9), 0, 1)
        d2 = (xx + 0.5 - (ax + tt * dx)) ** 2 + (yy + 0.5 - (ay + tt * dy)) ** 2
        val = np.exp(-d2 / (2 * sg * sg)) * (1 - 0.85 * tt) * A
        m[y0:y1, x0:x1] += val[..., None] * PAL[ci]; n += 1
    hdr += m
    return n


# ---------------------------------------------------------------- the eye window (return24.draw_eye_window), its size by the distance
def fire_k(t):
    return 1.0 + 0.05 * math.sin(t * 17.0) + 0.04 * math.sin(t * 29.0 + 1.3)          # the previz's flicker
_SP = None
def sparks():
    global _SP
    if _SP is None:
        brng = np.random.default_rng(62); out = []
        for k in range(16):
            bx, by = brng.uniform(-0.75, 0.75), brng.uniform(-0.55, 0.55)
            if bx * bx + by * by > 0.62 or (abs(bx) < 0.36 and abs(by) < 0.34): continue
            rr = brng.uniform(4, 11); a = brng.uniform(0.12, 0.30)       # drawn only for the kept ones (as F10)
            out.append((bx, by, rr, a))
        vr = np.random.default_rng(63).uniform(0, 1, len(out))
        _SP = [(bx, by, rr, a, 1.25 * (0.35 + 0.25 * v), i) for i, ((bx, by, rr, a), v) in enumerate(zip(out, vr))]
    return _SP
def spark_at(sp, t):
    """a spark's place (half axes, y down) at t: F10's at 61.4 s, rising at the previz's speed (1.25 (0.35 .. 0.6) half axes / s) with its
    sideways wobble (0.06 sin 3t)"""
    bx, by, rr, a, v, i = sp
    return bx + 0.06 * (math.sin(3.0 * t + i) - math.sin(3.0 * TF10 + i)), by - v * (t - TF10)
FIRE = ((-0.30, 0.70, 0.30, 0.10), (0.10, 0.80, 0.36, 0.12), (0.42, 0.62, 0.24, 0.08), (-0.02, 0.52, 0.26, 0.09),
        (-0.55, 0.50, 0.20, 0.06), (0.28, 0.40, 0.17, 0.06), (-0.18, 0.92, 0.30, 0.10))
def window_draw(hdr, em, t):
    """the dark of the head round the eye, its black rim, inside: firelight out of focus, sparks, the lantern's disc"""
    hh, ww = hdr.shape[:2]; k = ww / W; s = scale(t)
    EA, EB = EA10 * s * k, EB10 * s * k; cx, cy = CX * k, CY * k
    yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32); X, Y = xx + 0.5, yy + 0.5
    ex, ey = (X - cx) / EA, (Y - cy) / EB; re = np.sqrt(ex * ex + ey * ey)
    dark = (1 - 0.95 * np.exp(-np.maximum(re - 1.07, 0) / 0.24)) * (1 - 0.97 * sstep(1.10, 1.06, re))
    hdr *= dark[..., None]
    fl = tile(*TILES[4])(cx + (X - cx) / (s * k), cy + (Y - cy) / (s * k))     # the fire's texture travels with the window
    yb = sstep(-0.35, 1.05, ey)
    fk = fire_k(t)
    inside = L_((34, 16, 13)) + L_((255, 118, 40)) * (0.36 * yb ** 2.0 * fk)[..., None] + L_((255, 168, 76)) * (0.16 * sstep(0.45, 1.0, ey) ** 2 * fk)[..., None]
    inside = inside + L_((255, 160, 70)) * (0.22 * fk * np.exp(-(ex ** 2 / 0.20 + (ey - 1.0) ** 2 / 0.10)))[..., None]
    inside = inside * (0.90 + 0.10 * fl)[..., None]
    def disc(bx, by, rr, col, a, soft, ring):
        d = np.sqrt((X - bx) ** 2 + (Y - by) ** 2)
        m = np.clip((rr - d) / soft + 0.5, 0, 1)
        rim = np.exp(-((d - rr * 0.90) / (rr * 0.10)) ** 2) * m
        return col * (a * (m + ring * rim))[..., None]
    for bx, by, rr, a in FIRE:
        inside += disc(cx + bx * EA, cy + by * EB, rr * EA, L_((255, 150, 58)), a * 1.1 * fk, 3.5 * s * k, 0.15)
    for sp in sparks():
        bx, by = spark_at(sp, t)
        inside += disc(cx + bx * EA, cy + by * EB, sp[2] * s * k, L_((255, 196, 110)), sp[3], 1.4 * s * k, 0.6)
    lx, ly = cx + LANT[0] * EA, cy + LANT[1] * EB; LR = 0.20 * EA
    inside += disc(lx, ly, LR, L_((255, 238, 206)), 1.05, 2.2 * s * k, 0.25)
    inside = inside * (0.72 + 0.28 * (1 - np.clip(re, 0, 1) ** 4))[..., None]
    cov = np.clip((1 - re) * min(EA, EB) / 2.4 + 0.5, 0, 1)
    hdr[:] = hdr * (1 - cov[..., None]) + inside * cov[..., None]
    em += half((cov * 0.035 * yb)[..., None] * L_((255, 150, 70)))
    blob_em(em, lx, ly, LR * 0.55, L_((255, 220, 170)), 0.55)
    add_gauss(hdr, lx, ly, 6.0 * s * k, L_((255, 250, 232)), 1.6)
    return lx, ly


# ---------------------------------------------------------------- the bead (F9 / F10's gold glass bead with 「莫贺延碛」)
BEAD_TXT = '莫贺延碛'
def bead_sprite(R=88.0, lit=0.8, S=4, txt=True):
    """premultiplied colour, alpha and the extra light (glow) of the bead at R px, drawn as return24.draw_bead (4x, area-averaged);
    txt False: without 「莫贺延碛」 (r30 续 21: it lights up 59.2–59.35 s)"""
    n = int(math.ceil(R + 4)) * 2; N = n * S
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    ox, oy = ((xx + 0.5) / S - n / 2) / R, (n / 2 - (yy + 0.5) / S) / R
    d = np.sqrt(ox * ox + oy * oy)
    cov = np.clip((R - d * R) * S + 0.5, 0, 1)
    body = L_((120, 52, 12)) * (0.85 + 0.35 * (1 - d * d))[..., None] + L_((255, 176, 80)) * (1.25 * np.exp(-d * d / 0.30))[..., None]
    rimw = sstep(0.80, 0.985, d) * (1 - sstep(0.985, 1.0, d))
    body = body + L_((255, 214, 150)) * (0.9 * rimw)[..., None]
    sp = np.exp(-((ox + 0.36) ** 2 + (oy - 0.42) ** 2) / (2 * 0.10 ** 2))
    body = body + L_((255, 250, 236)) * (2.6 * sp)[..., None]
    ang = np.arctan2(oy, ox)
    body = body + L_((255, 196, 110)) * (0.55 * np.exp(-((d - 0.70) / 0.12) ** 2) * np.clip(np.cos(ang + math.pi / 4), 0, 1) ** 2)[..., None]
    img = body * cov[..., None]; al = cov.copy()
    shrink = lambda a: cv2.resize(a, (n, n), interpolation=cv2.INTER_AREA)
    if not txt:
        return dict(c=shrink(img).astype(np.float32), a=shrink(al).astype(np.float32), e=np.zeros((n, n, 3), np.float32), n=n, R=R)
    # the name round the equator (orthographic sphere)
    size = 31
    f = font(SERIF, size * S); track = 0.10 * size * S
    dt = ImageDraw.Draw(Image.new('L', (8, 8)))
    ws = [dt.textlength(ch, font=f) for ch in BEAD_TXT]; tw = sum(ws) + track * (len(ws) - 1)
    pw, ph = int(tw + 4 * size * S), int(size * S * 3)
    pim = Image.new('L', (pw, ph), 0); dr = ImageDraw.Draw(pim); x = pw / 2 - tw / 2
    for ch, w_ in zip(BEAD_TXT, ws):
        dr.text((x + w_ / 2, ph / 2 + 0.04 * size * S), ch, font=f, fill=255, anchor='mm'); x += w_ + track
    pa = np.asarray(pim, np.float32) / 255.0
    bx, by = ox * R, oy * R
    beta = np.arcsin(np.clip(by / R, -0.999, 0.999)); cb = np.maximum(np.cos(beta), 1e-3)
    lam = np.arcsin(np.clip(bx / (R * cb), -1.0, 1.0))
    u = (lam * R) * S + pw / 2 - 0.5; v = (-beta * R) * S + ph / 2 - 0.5
    front = (np.abs(bx / (R * cb)) < 1.0) & (d < 1.0)
    ta = cv2.remap(pa, u.astype(np.float32), v.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT) * front * cov
    ta = ta * np.clip(np.cos(lam), 0, 1) ** 0.6
    glow = cv2.GaussianBlur(ta, (0, 0), 3.2 * S); ink = cv2.GaussianBlur(ta, (0, 0), 1.4 * S)
    img = img * (1 - np.clip(ink * 0.55, 0, 0.8))[..., None] + (glow * 0.9 * lit)[..., None] * L_((255, 170, 70)) * al[..., None]
    tcol = hexlin('#FFF1D2') * (2.2 + 1.6 * lit); a2 = ta * (0.75 + 0.25 * lit)
    img = img * (1 - a2[..., None]) + tcol * a2[..., None]
    em = (glow * 0.8 * lit)[..., None] * L_((255, 190, 100))
    shrink = lambda a: cv2.resize(a, (n, n), interpolation=cv2.INTER_AREA)
    return dict(c=shrink(img).astype(np.float32), a=shrink(al).astype(np.float32), e=shrink(em).astype(np.float32), n=n, R=R)
_BS = None
def area_resize(img, m):
    S = img.shape[0]; s = S / m; Wm = np.zeros((m, S), np.float64)
    for i in range(m):
        a, b = i * s, (i + 1) * s
        for j in range(int(math.floor(a)), min(S, int(math.ceil(b)))): Wm[i, j] = max(0.0, min(b, j + 1) - max(a, j))
    Wm /= Wm.sum(1, keepdims=True)
    return np.einsum('ij,jk...->ik...', Wm, np.einsum('ij,kj...->ki...', Wm, img)).astype(np.float32)
def bead_draw(hdr, em, t):
    """at the centre: the sprite averaged down to the bead's size (m28.neb_bead_px), its glow"""
    global _BS
    if _BS is None: _BS = bead_sprite()
    hh, ww = hdr.shape[:2]; k = ww / W; vis = gone_vis(t)
    if vis <= 0: return 0.0
    R = float(m28.neb_bead_px(t)) * k; n = _BS['n']
    m = max(2, int(round(n * R / _BS['R'])))
    x0, y0 = int(round(CX * k - m / 2)), int(round(CY * k - m / 2))
    c, a, e = (area_resize(_BS[q], m) * vis for q in ('c', 'a', 'e'))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(ww, x0 + m), min(hh, y0 + m)
    sub = hdr[ya:yb, xa:xb]
    hdr[ya:yb, xa:xb] = sub * (1 - a[ya - y0:yb - y0, xa - x0:xb - x0, None]) + c[ya - y0:yb - y0, xa - x0:xb - x0]
    eb = np.zeros_like(hdr); eb[ya:yb, xa:xb] = e[ya - y0:yb - y0, xa - x0:xb - x0]; em += half(eb)
    blob_em(em, CX * k, CY * k, 0.75 * R, L_((255, 176, 84)), 0.70 * vis)
    blob_em(em, CX * k, CY * k, 1.5 * R, L_((255, 150, 60)), 0.12 * vis)
    return R


# ---------------------------------------------------------------- #02 / #07: reeled in by the gold threads (m28.neb_star)
GOLD_T = L_((255, 196, 96)) * 1.9
def star_px(c, P):
    d = np.asarray(P, float) - c.pos; z = d @ c.f
    return c.W / 2 + c.F * (d @ c.r) / z, c.H / 2 - c.F * (d @ c.u) / z, z
def line_mask(h, w, pts, wid, amp):
    """AA polyline of per-point width / amplitude (max over segments)"""
    m = np.zeros((h, w), np.float32)
    for j in range(len(pts) - 1):
        (ax, ay), (bx, by) = pts[j], pts[j + 1]; hw = wid[j] / 2
        x0, x1 = max(0, int(math.floor(min(ax, bx) - hw - 2))), min(w, int(math.ceil(max(ax, bx) + hw + 2)))
        y0, y1 = max(0, int(math.floor(min(ay, by) - hw - 2))), min(h, int(math.ceil(max(ay, by) + hw + 2)))
        if x0 >= x1 or y0 >= y1: continue
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy
        tt = np.clip(((xx + 0.5 - ax) * dx + (yy + 0.5 - ay) * dy) / max(L2, 1e-9), 0, 1)
        cov = np.clip(hw + 0.5 - np.hypot(xx + 0.5 - (ax + tt * dx), yy + 0.5 - (ay + tt * dy)), 0, 1) * amp[j]
        m[y0:y1, x0:x1] = np.maximum(m[y0:y1, x0:x1], cov)
    return m
N_TAIL, DT_TAIL, Z_TAIL = 26, 0.012, 0.25              # the previz's tail: 26 samples 0.012 s apart; nearer than 0.25 gu: dropped
def tail_pts(c, t, which, a0):
    """the previz's tail (world28): the star's past places while it was being reeled (t - 0.012 j, j < 26), seen from the camera at t;
    runs of consecutive samples in front of the lens -> [(x, y, j)]"""
    runs, cur = [], []
    for j in range(N_TAIL):
        tq = t - j * DT_TAIL
        Pq, uq = m28.neb_star(tq, which); Pq, uq = Pq[0], float(uq[0])
        ok = tq > a0 and uq < 0.999
        if ok:
            xq, yq, zq = star_px(c, Pq); ok = zq > Z_TAIL
        if ok: cur.append((xq, yq, j))
        elif cur: runs.append(cur); cur = []
    if cur: runs.append(cur)
    return runs
def reel_draw(hdr, em, t):
    """for each star: its tail (the previz's: where it was while reeled, seen from here; F10's line), the taut thread to the bead,
    the star or its amber bead"""
    hh, ww = hdr.shape[:2]; k = ww / W; c = cam_at(t, ww, hh)
    Rb = float(m28.neb_bead_px(t)) * k; vis = gone_vis(t)
    tail = np.zeros((hh, ww), np.float32); thr = np.zeros((hh, ww), np.float32); info = {}
    if vis <= 0: return info
    for which, (a0, a1) in ((2, m28.R02), (7, m28.R07)):
        P, u = m28.neb_star(t, which); P, u = P[0], float(u[0])
        x, y, z = star_px(c, P)
        if z <= 0.02: continue
        info[which] = (x, y, u)
        if True:                                                        # the thread: bead -> star (r30 续 23: before the reeling too, as the previz)
            vx, vy = x - CX * k, y - CY * k; L = math.hypot(vx, vy)
            if L > Rb:
                ux, uy = vx / L, vy / L
                thr = np.maximum(thr, line_mask(hh, ww, [(CX * k + ux * Rb * 0.92, CY * k + uy * Rb * 0.92), (x, y)], [2.0 * k], [1.0]))
        for run in tail_pts(c, t, which, a0):                           # F10's tail: 11 -> 2 px, 0.8 (1 - age) ^ 1.8
            if len(run) < 2: continue
            pts = [(x_, y_) for x_, y_, j in run]
            wid = [(11 - 9 * j / N_TAIL) * k for x_, y_, j in run]; amp = [0.8 * (1 - j / N_TAIL) ** 1.8 for x_, y_, j in run]
            tail = np.maximum(tail, line_mask(hh, ww, pts, wid, amp))
        if u >= 1.0:                                                    # hanging on the bead: an amber bead
            rr = m28.R_SMALL * c.F / z
            amber_bead(hdr, em, x, y, rr, vis)
        else:
            sz = 1.0 - 0.6 * u
            star_f10(hdr, x, y, L_((255, 190, 96)), 0.85 * vis, spikes=30 * k * sz, ang=8, core=1.6 * k, halo=6.0 * k * sz)
            blob_em(em, x, y, 10 * k * sz, L_((255, 170, 70)), 0.6 * vis)
    tail *= vis; thr *= vis
    tail = cv2.GaussianBlur(tail, (0, 0), 3.2 * k)
    hdr += tail[..., None] * L_((255, 176, 80)) * 0.42
    em += half(tail[..., None] * L_((255, 170, 70)) * 0.35)
    g = cv2.GaussianBlur(thr, (0, 0), 3.0 * k)
    hdr += thr[..., None] * GOLD_T + g[..., None] * L_((255, 170, 70)) * 0.9
    em += half(thr[..., None] * L_((255, 180, 80)) * 0.5)
    return info
def amber_bead(hdr, em, x, y, rr, vis=1.0):
    """return24.amber_bead: a small amber bead, a dark edge, a highlight, its glow"""
    hh, ww = hdr.shape[:2]
    x0, x1 = max(0, int(math.floor(x - rr - 3))), min(ww, int(math.ceil(x + rr + 3))); y0, y1 = max(0, int(math.floor(y - rr - 3))), min(hh, int(math.ceil(y + rr + 3)))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32); X, Y = xx + 0.5, yy + 0.5
    d2 = np.sqrt((X - x) ** 2 + (Y - y) ** 2)
    cov = np.clip(rr - d2 + 0.5, 0, 1); edge = np.clip(rr + 1.6 - d2 + 0.5, 0, 1) - cov
    cov = cov * vis; edge = edge * vis
    hdr[y0:y1, x0:x1] *= (1 - 0.6 * edge)[..., None]
    sh = np.clip(np.sqrt((X - x + rr * 0.35) ** 2 + (Y - y + rr * 0.4) ** 2) / rr, 0, 1)[..., None]
    col = L_((255, 214, 140)) * (2.6 - 1.4 * sh) * L_((255, 170, 70))
    hdr[y0:y1, x0:x1] = hdr[y0:y1, x0:x1] * (1 - cov[..., None]) + col * cov[..., None]
    add_gauss(hdr, x - rr * 0.35, y - rr * 0.38, rr * 0.18, L_((255, 250, 235)), 2.0 * vis)
    blob_em(em, x, y, rr * 1.6, L_((255, 170, 70)), 0.5 * vis)
    blob_em(em, x, y, rr * 4.0, L_((255, 160, 60)), 0.10 * vis)


# ---------------------------------------------------------------- F10's emission layer (half size, bloomed in its finish) and blobs
def blob_em(em, x, y, sig, col, amp=1.0):
    """return24.blob(target='em'): a gaussian on the half-size layer"""
    hh, ww = em.shape[:2]; cx, cy, s2 = x / 2, y / 2, max(0.35, sig / 2); r = int(s2 * 4 + 3)
    x0, x1 = max(0, int(cx - r)), min(ww, int(cx + r + 1)); y0, y1 = max(0, int(cy - r)), min(hh, int(cy + r + 1))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    g = np.exp(-((xx + 0.5 - cx) ** 2 + (yy + 0.5 - cy) ** 2) / (2 * s2 * s2)) * amp
    em[y0:y1, x0:x1] += g[..., None] * np.asarray(col, np.float32)
def half(a):
    return cv2.resize(a, (a.shape[1] // 2, a.shape[0] // 2), interpolation=cv2.INTER_AREA)
def star_f10(img, x, y, col, amp=1.0, spikes=44.0, ang=12.0, core=1.4, halo=7.0):
    """return24.star_sprite: core, halo, four spikes of small gaussians"""
    col = np.asarray(col, np.float32)
    add_gauss(img, x, y, core, col * amp * 6.0, 1.0); add_gauss(img, x, y, halo, col * amp * 0.5, 1.0)
    if spikes > 0:
        for k_ in range(4):
            a = math.radians(ang + 90 * k_)
            for i in range(1, 40):
                t_ = i / 40
                add_gauss(img, x + math.cos(a) * spikes * t_, y - math.sin(a) * spikes * t_, 0.9, col * amp * 1.6 * (1 - t_) ** 2, 1.0)

# ---------------------------------------------------------------- frame
DARK = np.array([7, 6, 26], np.float32) / 255.0                     # the previz's dark (sRGB), 62.05 -> 62.13 s, held to 62.2
EXPO = 1.0
def frame_hdr(t, ss=1.0):
    """(image, half-size emission) as return24.build_stars layers them"""
    w, h = int(W * ss), int(H * ss)
    img = zoom_blur(nebula_field(t, h, w), t)
    em = np.zeros((h // 2, w // 2, 3), np.float32)
    streaks_draw(img, t)
    window_draw(img, em, t)
    reel_draw(img, em, t)
    bead_draw(img, em, t)
    return img * EXPO, em * EXPO
MB_N = 8
def sub_times(t):
    """180-degree shutter at 60 fps: 8 sub-frames t + (2k - 7) / 1920 (final30_under.sub_times)"""
    return [t + (2 * k - (MB_N - 1)) / (MB_N * 240.0) for k in range(MB_N)]
def frame_mb(t, ss=1.0, sub=True):
    """(image, emission) averaged over the shutter (r30 续 23: sub-frames before the cut are the earth leg's, final30_retb)"""
    ai = ae = None
    for tq in (sub_times(t) if sub else [t]):
        if tq < m28.TCL:
            import final30_retb as RB
            i_, e_ = RB.frame_hdr(tq, ss)
        else:
            i_, e_ = frame_hdr(tq, ss)
        ai = i_ if ai is None else ai + i_; ae = e_ if ae is None else ae + e_
    n = MB_N if sub else 1
    return ai / n, ae / n
def finish_c(hdr, t, grain=False):
    """return24.finish: the emission layer and the image's highlights bloomed at half size, x / (1 + 0.2 x), gamma, vignette;
    then the fade into the previz's dark"""
    img, em = hdr
    hh, ww = img.shape[:2]
    src = em + np.maximum(half(img) - 0.9, 0) * 0.4
    bl = np.zeros_like(src)
    for sg, wt in ((2.0, 0.45), (6.0, 0.30), (18.0, 0.20), (50.0, 0.12)):
        bl += cv2.GaussianBlur(src, (0, 0), sg * ww / W) * wt
    img = img + cv2.resize(bl + em * 0.6, (ww, hh), interpolation=cv2.INTER_LINEAR)
    x = np.maximum(img, 0); x = x / (1 + 0.2 * x)
    disp = np.clip(x, 0, 1) ** (1 / 2.2)
    yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32)
    rr = ((xx - ww / 2) / (ww / 2)) ** 2 * 0.55 + ((yy - hh / 2) / (hh / 2)) ** 2 * 0.45
    disp = disp * (1 - 0.22 * np.clip(rr, 0, 1.6) ** 1.4)[..., None]
    if grain:
        rng = np.random.default_rng(int(round(t * 60)))
        disp = disp + rng.normal(0, 0.010, (hh, ww, 1)).astype(np.float32) * (0.5 + 0.5 * disp)
    f = float(sstep(m28.T_DARK0, m28.T_DARK, t))
    disp = disp * (1 - f) + DARK[None, None] * f
    w = white(t)
    if w > 0: disp = disp * np.float32(1 - w) + WHITE[None, None] * np.float32(w)   # r30 续 23
    return np.clip(disp, 0, 1)
def ref(t, ss=1.0, verbose=True, sub=True):
    t0 = time.time(); os.makedirs(OUT, exist_ok=True)
    hdr = frame_mb(t, ss, sub)
    for grain, suf in ((True, ''), (False, '_nograin')):
        d = finish_c(hdr, t, grain)
        cv2.imwrite(os.path.join(OUT, 'c_%06.3f%s.png' % (t, suf)), cv2.cvtColor((d * 255 + 0.5).astype(np.uint8), cv2.COLOR_RGB2BGR))
    if verbose: print('%.3f done %.1fs' % (t, time.time() - t0), flush=True)


EXP = os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2final', 'ret')
def cmd_export():
    """tiles (f32), the bead sprite (c / a / e at R 88, f32), the constants (m28's nebula leg, sparks, near stars) -> public/ch2final/ret/"""
    import gzip
    os.makedirs(EXP, exist_ok=True)
    def wr(name, arr):
        a_ = np.ascontiguousarray(arr, np.float32)
        with gzip.open(os.path.join(EXP, name + '.bin.gz'), 'wb', compresslevel=6) as f: f.write(a_.tobytes())
        return list(a_.shape)
    shapes = {}
    for i, tl in enumerate(TILES):
        tile(*tl); shapes['tile%d' % i] = wr('tile%d' % i, _T[tl[:3]])
    bs = bead_sprite()
    shapes['bead_c'] = wr('bead_c', bs['c']); shapes['bead_a'] = wr('bead_a', bs['a']); shapes['bead_e'] = wr('bead_e', bs['e'])
    J = dict(shapes=shapes, tiles=[list(tl) for tl in TILES], bead_n=bs['n'], bead_R=bs['R'],
             T0=T0, T1=T1, TF10=TF10, D10=D10, EA10=EA10, EB10=EB10, LANT=list(LANT), STREAK_TAU=STREAK_TAU,
             NEB_GAMMA=NEB_GAMMA, ZB_N=ZB_N, ZB_STEP=ZB_STEP, STREAK_SIG=STREAK_SIG, STREAK_K=STREAK_K, STREAK_LMIN=STREAK_LMIN,
             N_TAIL=N_TAIL, DT_TAIL=DT_TAIL, Z_TAIL=Z_TAIL, MB_N=MB_N, DARK=DARK.tolist(), EXPO=EXPO,
             FIRE=[list(f) for f in FIRE], sparks=[list(map(float, sp)) for sp in sparks()],
             m28=dict(AXIS=list(map(float, m28.AXIS)), YW=float(m28.YW), D0=float(m28.D0_NEB), RA=float(m28.RA_NEB), KR=float(m28._KR),
                      TCL=m28.TCL, F=m28.F_NEB.tolist(), R=m28.R_NEB.tolist(), U=m28.U_NEB.tolist(), FPX=float(m28.FPX_NEB),
                      R_BN=m28.R_BN, B_LEAD=m28.B_LEAD, T_LEAD=m28.T_LEAD, R_SMALL=m28.R_SMALL, A02=m28.A02, A07=m28.A07,
                      P02=m28.P02.tolist(), P07=m28.P07.tolist(), R02=list(m28.R02), R07=list(m28.R07), SNAP=m28.SNAP,
                      T_DARK0=m28.T_DARK0, T_DARK=m28.T_DARK, BPX_T=[m28.T_LEAD, 61.9, 62.0, 62.08, 62.12], BPX=[88.0, 40.0, 18.0, 10.0, 7.0]),
             streak=SCN['neb']['streak'], PAL=PAL.tolist())
    json.dump(J, open(os.path.join(EXP, 'ret.json'), 'w', encoding='utf-8'), separators=(',', ':'))
    print('exported ->', EXP, {k: v for k, v in shapes.items()})


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == 'ref':
        for x in a[1:]: ref(float(x))
    elif a and a[0] == 'ref1':                                       # one sub-frame (no shutter): quick looks
        for x in a[1:]: ref(float(x), sub=False)
    elif a and a[0] == 'export':
        cmd_export()
