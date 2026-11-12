#!/usr/bin/env python3
"""
第 30 轮（续 14）· 入水（49.5 s 起）：时间照预演（world8.ts），画法照 F8w（f9w.py）。用户定的五处：「All as recommended」。
空中那遍（final30_pond.frame_hdr 调 air_extras）：入水点的涟漪、水冠（一圈薄水墙升起又落回、30 根水柱按抛物线升落、柱尖掉珠）、
  水珠（抛物线，22 % 带金）、泡沫圈（散开、淡掉）、水下透上来的一点金光；鸟穿过水面那一下按水面切开（final30_chars 的 clip）
水下那遍（final30_under.frame_hdr 调 water_extras / water_gain）：水面下的鸟（预演 49.6–49.8 s 缩没）、空腔气泡（入水带下去的几个大泡，
  浮上去在水面破掉）、水下那截金色轨迹（到 49.75 s，50.0–50.6 s 淡掉）、字迹云（预演：49.55–49.9 s 在气泡里松开，49.9–50.25 s 缠成鱼；
  F8w 的金色宋体字、三层光晕、金尘）、鱼头先成形（fish_form，49.95–50.25 s）、水下半边照 F8w 提亮（水线在画里时 × 1.7，50.5 s 回到原样）
半水半天的拼合和圆顶上的水珠在 final30_half。所有随机数一次抽好（固定种子），GPU 照同一张表。
"""
import math, os
import numpy as np, cv2
import final30_under as FU
import m8
from core import hexlin, smoothstep, font, SERIF

TENT = 49.5                                           # m8 / the previz: the bird meets the water
YS, U_ = FU.YS, FU.U_
GOLD = hexlin('#FFC46B'); MOON_C = hexlin('#DCE6F5'); WATERC = hexlin('#6C86B8') * 0.22; FOAMC = hexlin('#C9D6EE')
G = 9.8

def sl2uw(q): return FU.sl2uw(np.atleast_2d(np.asarray(q, float)))
E = sl2uw(np.asarray(m8.bird_pos(TENT)).reshape(-1, 3)[:1])[0]       # the entry point (uw, on the water)
E[1] = YS

# ---------------------------------------------------------------- splats (f9w.py's)
def splat(L, x, y, sig, amp, mode='add'):
    Hh, Ww = L.shape[:2]; r = int(sig * 3.2 + 2)
    x0, x1 = max(0, int(x - r)), min(Ww, int(x + r + 1)); y0, y1 = max(0, int(y - r)), min(Hh, int(y + r + 1))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    g = np.exp(-((xx + 0.5 - x) ** 2 + (yy + 0.5 - y) ** 2) / (2 * sig * sig)) * amp
    if mode == 'max': L[y0:y1, x0:x1] = np.maximum(L[y0:y1, x0:x1], g)
    else: L[y0:y1, x0:x1] += g
def splat_e(L, x, y, sx_, sy_, ang, amp):
    """elliptical gaussian (a motion streak); ang = the long axis"""
    Hh, Ww = L.shape[:2]; r = int(max(sx_, sy_) * 3.2 + 2)
    x0, x1 = max(0, int(x - r)), min(Ww, int(x + r + 1)); y0, y1 = max(0, int(y - r)), min(Hh, int(y + r + 1))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32); dx = xx + 0.5 - x; dy = yy + 0.5 - y
    c, s_ = math.cos(ang), math.sin(ang); a_ = dx * c + dy * s_; b_ = -dx * s_ + dy * c
    L[y0:y1, x0:x1] += np.exp(-a_ ** 2 / (2 * sx_ * sx_) - b_ ** 2 / (2 * sy_ * sy_)) * amp
def P2(cam, p):
    sx, sy, z = cam.project(np.asarray(p, float).reshape(-1, 3)); return np.stack([sx, sy], -1).astype(np.float64), z

# ---------------------------------------------------------------- the splash's tables (f9w.py's draws, rng 61)
CS = 1.15
def _tables():
    rng = np.random.default_rng(61)
    th = np.linspace(0, 2 * np.pi, 200, endpoint=False)
    wall = dict(th=th, hw=CS * (0.035 + 0.02 * np.sin(th * 5 + 1.0) + 0.012 * np.sin(th * 11 + 2.0)), spk=rng.random((200, 8)) < 0.25)
    jets = []
    for j in range(30):
        th_ = 2 * np.pi * j / 30 + rng.normal(0, 0.06)
        jets.append((th_, CS * (0.045 + 0.15 * rng.random() ** 0.8), CS * (0.060 + 0.012 * rng.random()), CS * (0.02 + 0.05 * rng.random()),
                     CS * (0.010 + 0.008 * rng.random()), rng.random(2)))
    drops = []
    for j in range(90):
        drops.append((rng.uniform(0, 2 * np.pi), rng.uniform(0.3, 1.1), rng.uniform(0.8, 1.9), rng.uniform(0.0, 0.05), rng.uniform(0.0008, 0.0030),
                      rng.uniform(0.25, 1.1), rng.random() < 0.22))
    foam = [(rng.uniform(0, 2 * np.pi), 0.07 + 0.035 * rng.random(), rng.uniform(0.7, 1.6), rng.uniform(0.3, 1.0)) for _ in range(140)]
    rings = [(0.00, 0.55), (0.04, 0.40), (0.08, 0.25), (0.12, 0.13)]
    cav = [(rng.uniform(0, 0.05), rng.normal(0, 0.06), rng.uniform(0.04, 0.24), rng.normal(0, 0.06), rng.uniform(0.5, 0.9), rng.uniform(0.025, 0.07))
           for _ in range(8)]                                         # (birth after TENT, dx, depth, dz, rise m/s, radius m)
    dust = rng.normal(0, 1, (27, 6, 2)), rng.uniform(0.45, 0.8, (27, 6)), rng.uniform(0.2, 0.9, (27, 6))
    return dict(wall=wall, jets=jets, drops=drops, foam=foam, rings=rings, cav=cav, dust=dust)
TAB = _tables()

# ---------------------------------------------------------------- air pass: ripples, crown, droplets, foam, the gold under the surface
WALL_T = 0.32                                         # s: the thin wall rises and falls back
def ripples(hdr, TA, cam, tau, k):
    """rings on the water round E: born every 0.04 s, 0.55 m/s; bright on the far side and towards the moon, broken into glints"""
    H0, Wd = hdr.shape[:2]
    rr = [(0.06 + 0.55 * (tau - b), a * float(np.exp(-(tau - b) / 0.45)) * float(smoothstep(0.0, 0.03, tau - b))) for b, a in TAB['rings'] if tau > b]
    if not rr: return
    D = FU_rays(cam)
    tq = (YS - cam.pos[1]) / np.where(D[..., 1] < -1e-6, D[..., 1], -1e-6); ok = (D[..., 1] < -1e-6) & (TA > tq - 0.04)
    X = cam.pos[None, None] + D * tq[..., None]; dx, dz = X[..., 0] - E[0], X[..., 2] - E[2]; dE = np.hypot(dx, dz)
    toC = cam.pos - E; toC[1] = 0; toC /= np.linalg.norm(toC)
    from uw9 import MOON_AIR
    mz = np.array([MOON_AIR[0], 0, MOON_AIR[2]]); mz /= np.linalg.norm(mz)
    ux, uz = dx / np.maximum(dE, 1e-6), dz / np.maximum(dE, 1e-6)
    far = np.clip(-(ux * toC[0] + uz * toC[2]), 0, 1); moon = np.clip(ux * mz[0] + uz * mz[2], 0, 1)
    ang = np.floor((np.arctan2(dz, dx) + np.pi) / (2 * np.pi) * 900.0)
    nz_ = hash01(ang)
    b = (0.22 + 0.78 * far ** 1.5) * (0.6 + 0.6 * moon) * (0.5 + 1.1 * nz_ ** 3)
    w = 1.1 / np.maximum(cam.F / np.maximum(tq, 1e-3), 1e-3)            # ~1.1 px wide at that distance
    lay = np.zeros(dE.shape, np.float32)
    for r_, a_ in rr: lay += (np.exp(-((dE - r_) / w) ** 2) * a_).astype(np.float32)
    hdr += MOON_C[None, None] * (lay * b * ok * 0.55)[..., None]
def hash01(i):
    """lowbias32 of an integer (array) -> [0, 1): the same bits on the GPU (uint ops wrap)"""
    x = (np.asarray(i, np.float64).astype(np.int64) % 900).astype(np.uint32)
    with np.errstate(over='ignore'):
        x ^= x >> np.uint32(16); x = (x * np.uint32(0x7feb352d)).astype(np.uint32); x ^= x >> np.uint32(15)
        x = (x * np.uint32(0x846ca68b)).astype(np.uint32); x ^= x >> np.uint32(16)
    return x.astype(np.float64) / 4294967296.0
def FU_rays(cam):
    W, H = cam.W, cam.H
    dx = ((np.arange(W, dtype=np.float64) + 0.5) - W / 2) / cam.F; dy = -((np.arange(H, dtype=np.float64) + 0.5) - H / 2) / cam.F
    D = np.asarray(cam.f, float)[None, None] + dx[None, :, None] * np.asarray(cam.r, float)[None, None] + dy[:, None, None] * np.asarray(cam.u, float)[None, None]
    return D / np.linalg.norm(D, axis=-1, keepdims=True)
def crown(hdr, cam, tau, k):
    """the thin wall and the 30 columns (f9w.crown), rising and falling back; beads at the tips while they rise"""
    H0, Wd = hdr.shape[:2]; ppm = cam.F / float(np.linalg.norm(E - cam.pos)); Y_ = np.array([0, 1.0, 0])
    al = np.zeros((H0, Wd), np.float32); em = np.zeros((H0, Wd), np.float32)
    wenv = math.sin(math.pi * min(max(tau / WALL_T, 0.0), 1.0))
    if wenv > 0.01:
        Wl = TAB['wall']
        for t_, h_, sp in zip(Wl['th'], Wl['hw'], Wl['spk']):
            o = np.array([math.cos(t_), 0, math.sin(t_)]); B = E + o * 0.058 * CS * (1 + 1.2 * tau); h_ = h_ * wenv
            q, _ = P2(cam, B[None] + o[None] * (0.012 * np.linspace(0, 1, 8))[:, None] + Y_[None] * (h_ * np.linspace(0, 1, 8))[:, None])
            for j, s_ in enumerate(np.linspace(0, 1, 8)):
                splat(al, q[j, 0], q[j, 1], max(0.8 * k, 0.008 * ppm), 0.16 * (1 - 0.6 * s_) * wenv, 'max')
                if sp[j]: splat(em, q[j, 0], q[j, 1], 0.5 * k, (0.05 + 0.10 * s_) * wenv)
            splat(em, q[-1, 0], q[-1, 1], 0.5 * k, 0.25 * wenv)
    for th_, h, rc, lean, wid, rb in TAB['jets']:
        v = math.sqrt(2 * G * h); Hj = v * tau - 0.5 * G * tau * tau
        if Hj <= 0.002: continue
        o = np.array([math.cos(th_), 0, math.sin(th_)]); B = E + o * rc * (1 + 0.8 * tau); qh = Hj / h
        ss_ = np.linspace(0, 1, 26)[:, None]
        Pp = B[None] + o[None] * (lean * qh) * (ss_ + 0.6 * ss_ ** 2) + Y_[None] * Hj * (ss_ - 0.18 * ss_ ** 2)
        s2, _ = P2(cam, Pp)
        for jj, t in enumerate(ss_[:, 0]):
            wpx = max(0.5 * k, wid * 0.55 * (1 - 0.8 * t) * ppm)
            splat(al, s2[jj, 0], s2[jj, 1], wpx * 0.45, 0.22 * (1 - 0.5 * t), 'max')
            splat(em, s2[jj, 0], s2[jj, 1], 0.45 * k, 0.025 + 0.10 * t ** 2)
        if tau < v / G:                                               # beads breaking off the rising tips
            for b_ in range(2):
                D_ = Pp[-1] + o * (0.008 + 0.012 * b_) + Y_ * (0.012 + 0.02 * b_) * rb[b_]
                dq, _ = P2(cam, D_[None])
                splat(em, dq[0, 0], dq[0, 1], max(0.5 * k, 0.0022 * ppm * (1 - 0.4 * b_)), 0.9 - 0.4 * b_)
    hdr[:] = hdr * (1 - al[..., None]) + WATERC[None, None] * al[..., None]
    hdr += MOON_C[None, None] * (em * 0.75 + cv2.GaussianBlur(em, (0, 0), 2.0 * k) * 0.30)[..., None]
def droplets(hdr, cam, tau, k):
    """f9w's 90 airborne drops, ballistic from the launch (τ0 0–0.05 s), gone into the water; 22 % catch the bird's gold"""
    H0, Wd = hdr.shape[:2]; ppm = cam.F / float(np.linalg.norm(E - cam.pos)); Y_ = np.array([0, 1.0, 0])
    dl = np.zeros((H0, Wd), np.float32); dg = np.zeros((H0, Wd), np.float32)
    for th_, vh, vv, t0, rr, amp, gold in TAB['drops']:
        a = tau - t0
        if a <= 0: continue
        y = 0.08 + vv * a - 0.5 * G * a * a
        if y <= 0: continue
        o = np.array([math.cos(th_), 0, math.sin(th_)]); p = E + o * (0.06 + vh * a) + Y_ * y; v3 = o * vh + Y_ * (vv - G * a)
        q, z = P2(cam, p[None]); q2, _ = P2(cam, (p + v3 * 0.01)[None])
        if z[0] < 0.2: continue
        ang = math.atan2(q2[0, 1] - q[0, 1], q2[0, 0] - q[0, 0]); rpx = max(0.45 * k, rr * ppm)
        splat_e(dg if gold else dl, q[0, 0], q[0, 1], rpx * 1.5, rpx, ang, amp)
    hdr += MOON_C[None, None] * (dl * 0.9)[..., None] + GOLD[None, None] * (dg * 0.9 + cv2.GaussianBlur(dg, (0, 0), 3 * k) * 0.5)[..., None]
def foam(hdr, cam, tau, k):
    H0, Wd = hdr.shape[:2]; ppm = cam.F / float(np.linalg.norm(E - cam.pos))
    f_ = float(smoothstep(0.0, 0.03, tau)) * math.exp(-tau / 0.5)
    if f_ < 0.01: return
    fm = np.zeros((H0, Wd), np.float32)
    for t_, rr, sz, amp in TAB['foam']:
        q, _ = P2(cam, (E + np.array([math.cos(t_) * rr * (1 + 1.5 * tau), 0.003, math.sin(t_) * rr * (1 + 1.5 * tau)]))[None])
        splat(fm, q[0, 0], q[0, 1], max(0.7 * k, 0.006 * ppm) * sz, amp * f_, 'max')
    hdr[:] = hdr * (1 - fm[..., None] * 0.45) + FOAMC[None, None] * (fm * 0.10)[..., None]
def gold_under(hdr, cam, tau, k):
    """a faint gold under the surface round the entry (the bird's 字迹 seen through the water), fading"""
    a = 0.05 * math.exp(-tau / 0.35)
    if a < 0.002: return
    H0, Wd = hdr.shape[:2]; q, _ = P2(cam, E[None]); Ex, Ey = q[0]
    yy, xx = np.mgrid[0:H0, 0:Wd].astype(np.float32)
    gw = np.exp(-((xx - Ex) / (70 * k)) ** 2 - ((yy - Ey - 2 * k) / (9 * k)) ** 2) * (yy > Ey - 2 * k)
    hdr += GOLD[None, None] * (gw * a)[..., None]
T_HIT = TENT - 0.012                                  # the beak meets the water (the bird's centre does at TENT, 9 m/s, 0.2 m long)
def air_extras(hdr, TA, cam, t, k):
    """the air pass's entry (after the bird): ripples, the gold under the surface, the crown, the drops, the foam"""
    tau = t - T_HIT
    if tau < 0 or tau > 1.2: return
    ripples(hdr, TA, cam, tau, k); gold_under(hdr, cam, tau, k); crown(hdr, cam, tau, k); droplets(hdr, cam, tau, k); foam(hdr, cam, tau, k)

# ---------------------------------------------------------------- water pass
GLYPHS = 27                                           # the previz's glyph sprites
GA = (49.55, 49.65, 50.15, 50.32); U1 = (49.55, 49.9); U2 = (49.9, 50.25)
FORM = FU.FORM                                        # the fish forms head first (the previz grows it here)
TRAIL_END, TRAIL_FADE = 49.75, (50.0, 50.6)
GAIN, GAIN_OFF = 1.45, (49.95, 50.5)                  # the water half x 1.45 while the waterline is in the picture (49.5 s vs F8w: L* 33.3), back to 1 by 50.5 s
def water_gain(t): return 1.0 + (GAIN - 1.0) * (1.0 - float(smoothstep(*GAIN_OFF, t)))

def bird_row(t):
    B = FU.SCN['bird']; f = (t - FU.SCN['t0']) * FU.SCN['fps_samples']; i0 = int(math.floor(f)); w = f - i0
    return np.array(B[i0], float) * (1 - w) + np.array(B[min(i0 + 1, len(B) - 1)], float) * w
def glyph_cloud(t):
    """world8.ts: the 27 glyphs round the bird (then the fish): (centre uw, alpha) per glyph, or None"""
    gA = float(smoothstep(GA[0], GA[1], t)) * (1 - float(smoothstep(GA[2], GA[3], t)))
    if gA <= 0.001: return None
    pose, _ = FU.fish_pose(t); P = pose.P; bf = pose.R[:, 2]; bd = pose.R[:, 1]; br = np.cross(bd, bf); br /= np.linalg.norm(br)   # (the previz's bird = the fish: its rows on the GPU)
    u1 = float(smoothstep(*U1, t)); u2 = float(smoothstep(*U2, t))
    out = []
    for kk in range(GLYPHS):
        ang = kk * 2.399 + t * 7.0; rad = (0.25 + 1.1 * u1) * (1 - 0.85 * u2); along = (kk / 27 - 0.5) * (1.8 - 0.9 * u2)
        out.append(P + (bf * along + br * math.cos(ang) * rad + bd * math.sin(ang) * rad) * U_)
    return np.array(out), 0.85 * gA

_ATLAS = {}
CELL = 64
def glyph_atlas():
    """fish9.TEXT's 23 characters (F8w's serif), white on black, one 64 px cell each in a row: (array 64 x 1472, the text)"""
    if 'a' not in _ATLAS:
        import fish9
        from PIL import Image, ImageDraw
        txt = fish9.TEXT; im = Image.new('L', (CELL * len(txt), CELL), 0); dr = ImageDraw.Draw(im); f = font(SERIF, 50)
        for j, ch in enumerate(txt): dr.text((CELL * j + CELL / 2, CELL / 2), ch, font=f, fill=255, anchor='mm')
        _ATLAS['a'] = np.asarray(im, np.float32) / 255.0; _ATLAS['txt'] = txt
    return _ATLAS['a'], _ATLAS['txt']
def put_glyph(L, j, cx, cy, size, rot, amp):
    """atlas cell j centred at (cx, cy), size px per cell, rotated rot (deg): exact bilinear in the cell, added x amp"""
    A, _ = glyph_atlas(); Hh, Ww = L.shape[:2]; R = int(size * 0.75 + 2)
    x0, x1 = max(0, int(cx - R)), min(Ww, int(cx + R + 1)); y0, y1 = max(0, int(cy - R)), min(Hh, int(cy + R + 1))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float64); dx = xx + 0.5 - cx; dy = yy + 0.5 - cy
    c, s_ = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    u = (dx * c + dy * s_) / size * CELL + CELL / 2 - 0.5; v = (-dx * s_ + dy * c) / size * CELL + CELL / 2 - 0.5
    inside = (u > -1) & (u < CELL) & (v > -1) & (v < CELL)
    uf = np.floor(u); vf = np.floor(v); fu = u - uf; fv = v - vf
    ia = np.clip(uf, 0, CELL - 1).astype(int); ib = np.clip(uf + 1, 0, CELL - 1).astype(int); ja = np.clip(vf, 0, CELL - 1).astype(int); jb = np.clip(vf + 1, 0, CELL - 1).astype(int)
    o = CELL * j
    s = (A[ja, o + ia] * (1 - fu) + A[ja, o + ib] * fu) * (1 - fv) + (A[jb, o + ia] * (1 - fu) + A[jb, o + ib] * fu) * fv
    L[y0:y1, x0:x1] += (s * inside * amp).astype(np.float32)
def glyphs_draw(hdr, cam, tr, t, k):
    """the cloud as F8w draws its helix: gold serif glyphs (cell height 0.078 m, the previz's sprite), three glows, gold dust"""
    gc = glyph_cloud(t)
    if gc is None: return 0
    P, a = gc; H0, Wd = hdr.shape[:2]; _, txt = glyph_atlas()
    em = np.zeros((H0, Wd), np.float32); rb = np.zeros((H0, Wd), np.float32); n = 0
    dn, dsz, damp = TAB['dust']
    for kk, p in enumerate(P):
        d = float(np.linalg.norm(p - cam.pos)); q, z = P2(cam, p[None])
        if z[0] < 0.2: continue
        att = float(np.exp(-FU.SIG_T.mean() * d * 0.35))
        size = 0.078 * cam.F / d; rot = ((kk * 37) % 40 - 20) + 25 * math.sin(1.3 * t + kk)
        put_glyph(em, kk % len(txt), q[0, 0], q[0, 1], size, rot, a * att); n += 1
        for j in range(6):
            splat(rb, q[0, 0] + dn[kk, j, 0] * size * 0.6, q[0, 1] + dn[kk, j, 1] * size * 0.6, dsz[kk, j] * k, damp[kk, j] * a * att * 0.5)
    hdr += GOLD[None, None] * (em * 0.95 + cv2.GaussianBlur(em, (0, 0), 1.6 * k) * 0.55 + cv2.GaussianBlur(em, (0, 0), 7 * k) * 0.22)[..., None]
    hdr += GOLD[None, None] * (rb + cv2.GaussianBlur(rb, (0, 0), 2.5 * k) * 0.5)[..., None] * 0.9
    return n
def cavity(t):
    """the big bubbles the bird drags down: (centre uw, radius m, fade) -- they rise and pop at the surface"""
    out = []
    for t0, dx, dep, dz, vr, r in TAB['cav']:
        a = t - TENT - t0
        if a <= 0: continue
        y = YS - dep + vr * a
        if y > YS - 0.3 * r: continue
        out.append((E + np.array([dx, y - YS, dz]), r, float(smoothstep(0.0, 0.03, a))))
    return out
def cavity_draw(hdr, cam, tr, t):
    H0, Wd = hdr.shape[:2]; sc = Wd / 1920; n = 0
    for p, r, fa in cavity(t):
        d = float(np.linalg.norm(p - cam.pos)); q, z = P2(cam, p[None])
        if z[0] < 0.2 or fa <= 0.002: continue
        xi, yi = int(np.clip(q[0, 0], 0, Wd - 1)), int(np.clip(q[0, 1], 0, H0 - 1))
        if tr['Tc'][yi, xi] < d: continue
        FU.bubble2(hdr, float(q[0, 0]), float(q[0, 1]), max(1.2 * sc, r * cam.F / d), amp=0.9 * float(np.exp(-FU.SIG_T * d).mean()), fade=fa); n += 1
    return n
def trail_under(hdr, cam, tr, t, k):
    """the gold trail's last stretch (the bird's dive under the surface, TENT .. 49.75 s, the previz), newest = brightest, fading 50.0–50.6 s"""
    fade = 1.0 - float(smoothstep(*TRAIL_FADE, t)); te = min(t, TRAIL_END)
    if fade <= 0 or te <= TENT + 0.004: return
    H0, Wd = hdr.shape[:2]
    TT = np.arange(TENT, te + 1e-9, 0.0005); BP = sl2uw(np.asarray(m8.bird_pos(TT)).reshape(len(TT), -1)[:, :3])
    q, z = P2(cam, BP); ok = z > 0.2
    if ok.sum() < 2: return
    q, BPo, TTo = q[ok], BP[ok], TT[ok]
    L_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; DS = 0.5 * k; u = np.arange(0, L_[-1], DS)
    if u.size < 2: return
    xs, ys = np.interp(u, L_, q[:, 0]), np.interp(u, L_, q[:, 1]); ds = np.interp(u, L_, np.linalg.norm(BPo - cam.pos[None], axis=1))
    tl = np.zeros((H0, Wd), np.float32); AMP = 0.27 * DS / (1.14 * k)
    for x_, y_, d_ in zip(xs, ys, ds):
        if not (-20 < x_ < Wd + 20 and -20 < y_ < H0 + 20): continue
        if 0 <= x_ < Wd and 0 <= y_ < H0 and tr['Tc'][int(y_), int(x_)] < d_ - 0.05: continue
        splat(tl, x_, y_, 1.5 * k, AMP * float(np.exp(-FU.SIG_T.mean() * d_ * 0.35)))
    hdr += GOLD[None, None] * ((tl + cv2.GaussianBlur(tl, (0, 0), 3 * k) * 0.6 + cv2.GaussianBlur(tl, (0, 0), 12 * k) * 0.25) * fade)[..., None]
def bird_under(hdr, cam, tr, t):
    """the bird below the surface (the previz shrinks it 49.6–49.8 s): F8m's light from above, seen through the water"""
    import final30_pond as FP, final30_chars as FC
    pose, spread = FP.bird_pose(t)
    if pose.MU < 1e-3 * U_ or float(pose.P[1]) > YS + 0.25: return
    k = hdr.shape[1] / 1920
    bs = cv2.GaussianBlur(hdr, (0, 0), 4 * k); rm = cv2.GaussianBlur(hdr, (0, 0), 6 * k).mean(-1) / 20.0
    hb, cov, win = FC.render_bird(cam, pose, dict(spread=spread, clip=(YS, -1.0)), FC.ENV['F8m'], hdr, bs, rm, NS=4, light_w=np.array([0, 1.0, 0]))
    d = float(np.linalg.norm(pose.P - cam.pos)); tm = np.exp(-FU.SIG_T * d * 0.35).astype(np.float32)
    hdr[:] = hdr + (hb - hdr) * tm[None, None]
def water_extras(hdr, cam, tr, t, k):
    """the water pass's dive, before the fish: the bird under the surface, the cavity bubbles, the trail's last stretch"""
    if t < TENT - 0.02 or t > TRAIL_FADE[1]: return
    if t < 49.82: bird_under(hdr, cam, tr, t)
    cavity_draw(hdr, cam, tr, t); trail_under(hdr, cam, tr, t, k)
def fish_form(t):
    """the fish's formation front (0 nose .. 1 tail; F8w: the head first, the tail still text) while it forms, else None"""
    if not (FORM[0] <= t < FORM[1]): return None
    return float(smoothstep(*FORM, t)) * 1.4 - 0.2

# ---------------------------------------------------------------- export for the GPU (dive.ts, halfframe.ts): public/ch2final/dive/
PUB = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'harness-rag-opening', 'public', 'ch2final', 'dive')
def cmd_export():
    import json, time
    import final30_pond as FP, final30_half as HW
    from PIL import Image
    from uw9 import MOON_AIR
    os.makedirs(PUB, exist_ok=True); t0 = time.time()
    A, txt = glyph_atlas(); Image.fromarray((A * 255 + 0.5).astype(np.uint8)).save(os.path.join(PUB, 'glyphs.png'))
    rows = []                                                         # the bird under the surface: 1920 Hz, 49.47 .. 49.83 s
    i0, i1 = int(round(49.47 * 1920)), int(round(49.83 * 1920))
    for i in range(i0, i1 + 1):
        pose, spread = FP.bird_pose(i / 1920.0); rows.append([*pose.P, *np.asarray(pose.R).reshape(-1), pose.MU, spread])
    TT = np.arange(TENT, TRAIL_END + 1e-9, 0.0005); BP = sl2uw(np.asarray(m8.bird_pos(TT)).reshape(len(TT), -1)[:, :3])
    W_ = TAB['wall']; dn, dsz, damp = TAB['dust']
    J = dict(TENT=TENT, T_HIT=T_HIT, E=E.tolist(), CS=CS, WALL_T=WALL_T, G=G, GA=GA, U1=U1, U2=U2, FORM=list(FORM), TRAIL_END=TRAIL_END,
             TRAIL_FADE=TRAIL_FADE, GAIN=GAIN, GAIN_OFF=GAIN_OFF, GLYPHS=GLYPHS, CELL=CELL, ntxt=len(txt), YS=YS, U=U_,
             SIGT=[float(x) for x in np.atleast_1d(FU.SIG_T)], MOON_AIR=np.asarray(MOON_AIR, float).tolist(),
             cols=dict(GOLD=GOLD.tolist(), MOON_C=MOON_C.tolist(), WATERC=WATERC.tolist(), FOAMC=FOAMC.tolist(), MENISC=HW.MENISC.tolist()),
             wall=dict(th=W_['th'].tolist(), hw=W_['hw'].tolist(), spk=W_['spk'].astype(int).tolist()),
             jets=[[float(a) for a in j[:5]] + [float(j[5][0]), float(j[5][1])] for j in TAB['jets']],
             drops=[[float(a) for a in d[:6]] + [1.0 if d[6] else 0.0] for d in TAB['drops']],
             foam=[list(map(float, f)) for f in TAB['foam']], rings=[list(map(float, r)) for r in TAB['rings']], cav=[list(map(float, c)) for c in TAB['cav']],
             dust=dict(n=dn.tolist(), sz=dsz.tolist(), amp=damp.tolist()),
             bird=dict(i0=i0, hz=1920, rows=rows), trail=BP.tolist(),
             half=dict(RHO=HW.RHO, AIR_MIN=HW.AIR_MIN, UW_MAX=HW.UW_MAX, DROPS=HW.DROPS, T_DROP=HW.T_DROP, span=list(HW.span())))
    json.dump(J, open(os.path.join(PUB, 'dive.json'), 'w', encoding='utf-8'), separators=(',', ':'))
    print('dive export %.1fs: %d bird rows, %d trail points, atlas %s' % (time.time() - t0, len(rows), len(BP), A.shape))

if __name__ == '__main__':
    import sys
    if sys.argv[1:2] == ['export']: cmd_export()
