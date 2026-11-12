#!/usr/bin/env python3
"""
第 30 轮（续 10）· 荷塘正俯视 36.0–45.5 s 的 Python 标准答案（块面）。
F7（f7bend25.py）的画法改写成逐像素、按世界坐标算（m8 的局部坐标 s, l, y，米），任意镜头都成立，44.0–45.5 s 和空中那套（final30_pond）交叉淡化：
  - 水下：4.6 m 深的潭——泥和焦散、光柱的落点、「玄奘」周围光斑和潭的青光、光斑下的几节藕（殿堂的藕）、所有的茎（殿堂的茎）、
    水里的月光柱和浮游的点；都按斯涅尔折射看进去（seen 推广到任意镜头）
  - 水面：光斑照亮的水、着陆的涟漪、扫过的一圈、碎光（世界里的闪点）、关系的光丝和光珠
  - 叶子：每片浮叶就是 F7 的那张贴图——f7bend25 的叶脉、波浪边、杯形法线、纹理、颜色、露珠都照它（同一套随机数），只是挂在世界里：
    贴图的坐标是「40 s 那一帧的像素」，镜头推近就跟着放大（线宽、抗锯齿按屏幕像素不变）
  - 立着的：「玄奘」立叶（1.05 m，跟着压弯回弹）、立叶林、粉荷（r25；俯视的 lotus_bloom2，水平放在 0.78 m）、莫贺延碛开的花、翠鸟
  - 萤火（和空中同一群）、近处的散景、四角的雾、标签（显示空间叠上去）；收尾照 F7（泛光阈值 0.06、暗角 0.33、S 曲线）
时间：镜头 36–40 s 取预演的行（离水 20 → 14 m，朝向和 m8 一样），40 s 起 m8；蔓延的节拍按临时声音的时间（sfx_ch2.py）。
python final30_top.py ref 40.0 [--ss 0.5] [--sub 1]   -> out30/top/t_40.000.png（+ _nograin）
"""
import os, sys, math, json, time, copy, re
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import final30_under as FU
from uw9r import YS, nz, tsamp, GOLD, CYAN
from uw9 import caustic_tile, samp
from core import hexlin, smoothstep, add_gauss, add_star_sprite, bloom, finish, save
from clouds import fbm_tile
from frames3 import ENT, GREY, MOONC, mixc
import m8
import final30_surf as FS

OUTD = os.path.join(HERE, 'out30', 'top')
SCN = FU.SCN; U_ = FU.U_; S8 = SCN['seg8']; LV = SCN['leaves']
T0, T1 = 36.0, 45.5                                   # this stretch; 44.0–45.5 crossfades into final30_pond
TX0, TX1 = 44.0, 45.5
K40 = None                                            # px per metre on the water at 40 s (1920 wide), set below
DEPTH, NW, SIG = m8.DEPTH, 1.333, 0.26

# ---------------------------------------------------------------- frames: uw <-> m8 (s, l, y)
_F3 = np.array([m8._f[0], 0.0, m8._f[1]]); _L3 = np.array([m8._lft[0], 0.0, m8._lft[1]]); _UWL = np.array([m8.UW_LEAF[0], 0.0, m8.UW_LEAF[1]])
def m8dir(d):
    d = np.asarray(d, float); return np.stack([d @ _F3, -(d @ _L3), d[..., 1]], -1)
def m8pos(p):
    p = np.asarray(p, float); v = p - _UWL; return np.stack([v @ _F3, -(v @ _L3), p[..., 1] - DEPTH], -1)
def uwpos(q): return FU.sl2uw(np.atleast_2d(q))
class CamM:
    """a camera in m8 coordinates (O, f, r, u, F, W, H) + its uw twin (for final30_chars / final30_pond)"""
    def __init__(s, cu):
        s.cu = cu; s.O = m8pos(cu.pos); s.f, s.r, s.u = m8dir(cu.f), m8dir(cu.r), m8dir(cu.u); s.F, s.W, s.H = cu.F, cu.W, cu.H
    def rays(s):
        dx = ((np.arange(s.W, dtype=np.float64) + 0.5) - s.W / 2) / s.F; dy = -((np.arange(s.H, dtype=np.float64) + 0.5) - s.H / 2) / s.F
        D = s.f[None, None] + dx[None, :, None] * s.r[None, None] + dy[:, None, None] * s.u[None, None]
        return D / np.linalg.norm(D, axis=-1, keepdims=True)
    def proj(s, q):
        d = np.atleast_2d(np.asarray(q, float)) - s.O; z = d @ s.f
        zz = np.where(np.abs(z) < 1e-6, 1e-6, z)
        return np.stack([s.W / 2 + s.F * (d @ s.r) / zz, s.H / 2 - s.F * (d @ s.u) / zz], -1), z
    def kpx(s, q):
        """px per metre at m8 point(s) q (perpendicular to the view)"""
        d = np.atleast_2d(np.asarray(q, float)) - s.O; return s.F / np.maximum(d @ s.f, 1e-6)

def cam_uw(t, W=1920, H=1080):
    """36–40 s: the previz's own rows (the camera above 玄奘, 20 -> 14 m; m8 extrapolates them wrong); from 40 s: m8 (FU.cam_at)"""
    if t >= 40.0: return FU.cam_at(t, W, H)
    rows = SCN['cam']; f = (t - SCN['t0']) * SCN['fps_samples']; i0 = int(math.floor(f)); w = f - i0
    h = (rows[i0][1] * (1 - w) + rows[min(i0 + 1, len(rows) - 1)][1] * w) * U_
    c = copy.copy(FU.cam_at(40.0, W, H)); c.pos = uwpos([0.0, 0.0, h])[0].astype(np.float64)
    return c
C40 = CamM(cam_uw(40.0)); K40 = float(C40.kpx([0.0, 0.0, 0.0])[0])          # 106.2 px / m

# ---------------------------------------------------------------- the beats (provisional sound cues, sfx_ch2.py) and the handover
T_LAND = 36.0
T_LOTUS = (36.4, 37.0)                                # the pink lotus opens
T_POD = (36.9, 37.3)                                  # its golden pod lights
T_FLIP = (37.6, 37.9)                                 # 「唐僧」 -> 「玄奘」 (the alias merge), 玄奘's veins light
HOPS = {57: 38.30, 311: 38.42, 707: 38.54}            # one hop, left to right as the cue pans: 玉门关, 瓜州, 莫贺延碛
T_BLOOM = (38.9, 39.5)                                # 莫贺延碛 blooms
T_HOP2 = 39.2                                         # 伊吾, two hops, faint (cue 39.5 -> 39.2)
PRUNE = {526: 39.40, 801: 39.45}                      # 唐太宗, 长安: light up and die (cue 40.6 -> 39.4): F7 at 40.0 s shows them pruned
TRAVEL, FILL = 0.28, 0.55                             # s: light along a thread; filling the child's veins
def wF7(t): return 1.0 - float(smoothstep(TX0, TX1, t))
def beats(t):
    """the spread's state at t"""
    S = dict(t=t)
    S['lotus'] = 0.3 + 0.7 * float(smoothstep(*T_LOTUS, t)); S['pod'] = 0.55 * float(smoothstep(*T_POD, t))
    S['flip'] = float(smoothstep(*T_FLIP, t)); S['xz'] = float(smoothstep(T_FLIP[0], T_FLIP[0] + 0.5, t))
    S['bloom'] = 0.85 * float(smoothstep(*T_BLOOM, t))
    S['sweep'] = max(0.0, 1.8 * (t - T_LAND))                         # m: the ring the landing sends out (F7: 7.2 m at 40 s)
    rel = {}
    for c_, r_ in REL.items():
        ts = HOPS.get(c_, T_HOP2 if c_ == 296 else PRUNE.get(c_, None))
        if ts is None: continue
        if c_ == 296: ts = T_HOP2
        go = float(np.clip((t - ts) / TRAVEL, 0, 1)); fill = float(np.clip((t - ts - TRAVEL) / FILL, 0, 1))
        if r_.get('pruned'):                                          # it lights as the light arrives, flashes, dies down to F7's grey
            arr = ts + TRAVEL; up = float(smoothstep(arr - 0.05, arr + 0.08, t)); die = float(smoothstep(arr + 0.10, arr + 0.32, t))
            rel[c_] = dict(go=go, fill=fill, I=r_['I'] * (1 + 2.0 * up * (1 - die)), pruned=die, on=up)
        else: rel[c_] = dict(go=go, fill=fill, I=r_['I'], pruned=0.0, on=go)
    S['rel'] = rel
    return S

# ---------------------------------------------------------------- the world: the shared surface (pads, the forest, flowers), the hall (stems, 藕)
SURF = FS.surface()
HALL = None
def hall():
    global HALL
    if HALL is None: HALL = FU.world_from_previz()
    return HALL
LS_, LL_ = m8.world2sl(np.array(LV['x']) * U_, np.array(LV['z']) * U_); LR = np.array(LV['r']) * U_; ENTF = np.array(LV['ent'])
XZ = FS.I_XZ; LEAF_H, LEAF_R = m8.LEAF_H, float(SURF['xs']['R'])
NAME = {XZ: '玄奘', 707: '莫贺延碛', 296: '伊吾', 57: '玉门关', 526: '唐太宗', 801: '长安', 311: '瓜州'}
KIND = {XZ: 'P', 707: 'L', 296: 'L', 57: 'L', 526: 'P', 801: 'L', 311: 'L'}
REL = {707: dict(par=XZ, rel='独涉', I=1.0, front=1.0), 57: dict(par=XZ, rel='出关', I=0.9, front=1.0), 311: dict(par=XZ, rel='', I=0.9, front=1.0),
       296: dict(par=707, rel='通往', I=0.34, front=0.58), 526: dict(par=XZ, rel='召见', I=0.30, front=0.34, pruned=True),
       801: dict(par=XZ, rel='出发', I=0.30, front=0.34, pruned=True)}
EDGES = [(a, b) for a, b, h in SCN['edges']]
def cen(i): return np.array([LS_[i], LL_[i]])
def rad(i): return LEAF_R if i == XZ else LR[i]
def rim_pt(i, toward):
    d = np.asarray(toward, float) - cen(i); return cen(i) + d / np.linalg.norm(d) * rad(i)
TH = {c_: (rim_pt(r_['par'], cen(c_)), rim_pt(c_, cen(r_['par']))) for c_, r_ in REL.items()}   # (s, l) on the water: parent rim -> child rim

# the 40 s frame: F7's screen axes on the water (its sprites, noise tiles and "px" live there)
EX40 = np.array([C40.r[0], C40.r[1]]); EX40 /= np.linalg.norm(EX40)
EY40 = -np.array([C40.u[0], C40.u[1]]); EY40 /= np.linalg.norm(EY40)
def to40(s, l):
    """m8 (s, l) on the water -> F7's 40 s screen px (1920 x 1080)"""
    x, z = C40.proj(np.stack([np.ravel(s), np.ravel(l), np.zeros(np.size(s))], -1))
    return x[:, 0].reshape(np.shape(s)), x[:, 1].reshape(np.shape(s))

# ---------------------------------------------------------------- lights (f7bend25: the key light at the moon's azimuth, 40 deg up; the cloud-well beam)
def w2sl(v):
    s_, l_ = m8.world2sl(np.array([v[0]]), np.array([v[2]])); return np.array([s_[0], l_[0], v[1]])
_lk = nz(w2sl(np.array(SCN['L_KEY']))); _lh = nz(np.array([_lk[0], _lk[1], 0.0]))
LK3 = _lh * math.cos(math.radians(40.0)) + np.array([0, 0, 1.0]) * math.sin(math.radians(40.0))
LB3 = nz(w2sl(-np.array(SCN['DB'])))
def sl2scr40(v): v = np.asarray(v, float); return np.array([v[0] * EX40[0] + v[1] * EX40[1], v[0] * EY40[0] + v[1] * EY40[1], v[2]])
LK = nz(sl2scr40(LK3)); LB = nz(sl2scr40(LB3)); HK = nz(LK + np.array([0, 0, 1.0])); HB = nz(LB + np.array([0, 0, 1.0]))
BEAMC = hexlin('#DCEBFF'); A_AMB, A_KEY, A_BEAM = 0.25, 1.10, 0.95
HZ = hexlin('#0E5866') * 0.17; WBC = np.array([0.0062, 0.0152, 0.0166])

# ---------------------------------------------------------------- noise anchored to F7's 40 s frame (its screen-sized fbm tiles, periodic past it)
def bil(tex, u, v, wrap=False):
    """exact bilinear at texel coordinates (u, v) (texel centres at integers), clamped or wrapped -- the GPU's (no 1/32 grid)"""
    H, W = tex.shape[:2]; u = np.asarray(u, np.float64); v = np.asarray(v, np.float64)
    x0 = np.floor(u); y0 = np.floor(v); fx = u - x0; fy = v - y0; x0 = x0.astype(np.int64); y0 = y0.astype(np.int64)
    if wrap: xa, xb, ya, yb = x0 % W, (x0 + 1) % W, y0 % H, (y0 + 1) % H
    else: xa, xb, ya, yb = np.clip(x0, 0, W - 1), np.clip(x0 + 1, 0, W - 1), np.clip(y0, 0, H - 1), np.clip(y0 + 1, 0, H - 1)
    if tex.ndim == 3: fx = fx[..., None]; fy = fy[..., None]
    return (tex[ya, xa] * (1 - fx) + tex[ya, xb] * fx) * (1 - fy) + (tex[yb, xa] * (1 - fx) + tex[yb, xb] * fx) * fy
def tile40(tile, s, l):
    x, y = to40(s, l); n = tile.shape[0]
    return bil(tile, x * n / 1920.0 - 0.5, y * n / 1080.0 - 0.5, wrap=True)
N1T = fbm_tile(256, 2.8, 7, kmin=2).astype(np.float32); N3T = fbm_tile(256, 1.6, 9, kmin=3).astype(np.float32)
SILT = fbm_tile(256, 1.8, 47, kmin=3).astype(np.float32); MISTT = fbm_tile(256, 3.0, 31, kmin=2).astype(np.float32)
CAU, CT = caustic_tile(512, 4.0, 14)

# ---------------------------------------------------------------- looking into the water (f7bend25.seen, for any lens above the water)
def seen(cm, p):
    """m8 points under the water -> (screen px, metres of water on the view ray, radial shrink): refracted at the flat surface"""
    p = np.atleast_2d(np.asarray(p, float)); G = cm.O[:2]; HC = float(cm.O[2])
    dv = p[:, :2] - G[None]; rq = np.hypot(dv[:, 0], dv[:, 1]); d = np.clip(-p[:, 2], 0, None)
    rx = rq * HC / (HC + d / NW)
    for _ in range(6):
        s2 = rx / np.hypot(rx, HC) / NW; c2 = np.sqrt(1 - s2 * s2)
        rx = rx - (rx + d * s2 / c2 - rq) / (1 + d * HC * HC / ((rx * rx + HC * HC) ** 1.5 * NW * c2 ** 3))
    s2 = rx / np.hypot(rx, HC) / NW; kq = np.where(rq > 1e-9, rx / np.maximum(rq, 1e-9), 1.0)
    sp = np.concatenate([G[None] + dv * kq[:, None], np.zeros((len(p), 1))], 1)
    return cm.proj(sp)[0], d / np.sqrt(1 - s2 * s2), kq

def water_base(cm, D, t, S):
    """the water seen from above (per pixel, D: rays (H, W, 3) in m8): returns hdr, the water point (s, l), pool, glow, LITP0, dd"""
    H, W = D.shape[:2]
    tw = np.where(D[..., 2] < -1e-6, cm.O[2] / np.maximum(-D[..., 2], 1e-6), 1e6)
    s = cm.O[0] + D[..., 0] * tw; l = cm.O[1] + D[..., 1] * tw; dd = np.hypot(s, l)
    n1 = tile40(N1T, s, l); n3 = tile40(N3T, s, l)
    pool = (smoothstep(2.6 + 0.22, 2.6 - 0.22, dd) * (0.85 + 0.15 * np.exp(-(dd / 1.6) ** 2))).astype(np.float32)
    LITP0 = np.exp(-(dd / 5.6) ** 2).astype(np.float32)
    glow = (0.08 + 0.92 * np.exp(-(dd / 3.4) ** 2)) * (0.85 + 0.15 * np.tanh(1.5 * n1))
    sin_i = np.hypot(D[..., 0], D[..., 1]); s2 = sin_i / NW; c2 = np.sqrt(1 - s2 * s2)
    Tf = np.exp(-SIG * DEPTH / c2); Tf3 = np.exp(-np.array([0.40, 0.22, 0.19])[None, None] * (DEPTH / c2)[..., None])
    hx = D[..., 0] / np.maximum(sin_i, 1e-9); hy = D[..., 1] / np.maximum(sin_i, 1e-9); run = DEPTH * s2 / c2
    Qs, Ql = s + hx * run, l + hy * run                                 # where the refracted ray meets the floor
    cau = bil(CAU, Qs / CT * CAU.shape[1] - 0.5, Ql / CT * CAU.shape[0] - 0.5, wrap=True)
    foot = np.zeros_like(dd)
    for row in S8['shafts']:
        e_ = w2sl3(row[3:6]); sg = 1.6 * row[6] * U_
        foot += np.exp(-((Qs - e_[0]) ** 2 + (Ql - e_[1]) ** 2) / (2 * sg * sg)) * row[7] / 0.18
    FLc = hexlin('#2A2418')[None, None] * (0.020 + 0.08 * pool + 0.010 * np.tanh(n3) + (0.010 + 0.06 * pool + 0.05 * foot) * cau)[..., None]
    FA, FLo = ou_layer(Qs, Ql, s, l, cm)
    hdr = HZ[None, None] * (glow * (1 - Tf))[..., None] + (FLc * (1 - FA[..., None]) + FLo * FA[..., None]) * Tf3 * 1.1
    hdr += WBC[None, None] * (0.9 + 0.1 * np.tanh(n3))[..., None]
    # 玄奘's cut face, about to be read: a faint glow leaks through (on the floor round its apparent place)
    fx = FACE_SL; sgf = 18.0 / (K40 * FACE_KQ40); sgf2 = 5.0 / (K40 * FACE_KQ40)
    r2 = (Qs - fx[0]) ** 2 + (Ql - fx[1]) ** 2
    hdr += hexlin(ENT['P'])[None, None] * (0.0035 * np.exp(-r2 / (2 * sgf * sgf)))[..., None] + hexlin('#DFF8FF')[None, None] * (0.0045 * np.exp(-r2 / (2 * sgf2 * sgf2)))[..., None]
    return hdr.astype(np.float32), s, l, pool, glow, LITP0, dd, n1

def w2sl3(q):
    """previz world point (u) -> m8 (s, l, y) metres"""
    s_, l_ = m8.world2sl(np.array([q[0] * U_]), np.array([q[2] * U_])); return np.array([s_[0], l_[0], q[1] * U_])
FACE_SL = w2sl3(S8['face'])
FACE_KQ40 = float(seen(C40, FACE_SL[None])[2][0])

# ---------------------------------------------------------------- the 藕 on the floor (f7bend25.capsule; the hall's 藕): the few under the beam's spot and 玄奘's
def ou_list():
    """(axis points (n, 2) on the floor, half widths, colour) of the lit 藕, F7's choice (the 6 nearest under the spot + 玄奘's)"""
    if '_ou' in globals(): return globals()['_ou']
    Hw = hall(); out = []; lit = []
    SPR = 2.6 * K40
    for j, g in enumerate(Hw['segs']):
        A = m8pos(g['A']); Cc = m8pos(g['C']); ms_, _, _ = seen(C40, (0.5 * (A + Cc))[None])
        C0 = C40.proj(np.zeros((1, 3)))[0][0]; dm = float(np.hypot(ms_[0, 0] - C0[0], ms_[0, 1] - C0[1]))
        if g['name'] == '玄奘': lit.append((-1.0, j, A, Cc, g['r'], hexlin('#CDB98F') * 0.04))
        elif dm < 1.15 * SPR: lit.append((dm, j, A, Cc, g['r'], hexlin('#CDB98F') * 0.025 * (1 - 0.5 * dm / (1.15 * SPR))))
    lit.sort(key=lambda q: q[0]); lit = [q for q in lit if q[0] < 0] + [q for q in lit if q[0] >= 0][:6]
    for dm, j, A, Cc, r_, col in lit:
        rr = np.random.default_rng(j + 1); Lr = float(np.linalg.norm(Cc[:2] - A[:2])); ns = max(1, int(round(Lr / 0.75)))
        side = nz(np.array([-(Cc[1] - A[1]), Cc[0] - A[0]])); bend = rr.uniform(-0.08, 0.08)
        secs = []
        for k_ in range(ns):
            ta, tb = k_ / ns + (0.05 / Lr if k_ else 0.0), (k_ + 1) / ns - (0.05 / Lr if k_ < ns - 1 else 0.0)
            ts = np.linspace(ta, tb, 6); pts = A[None, :2] + (Cc[:2] - A[:2])[None] * ts[:, None] + side[None] * (bend * np.sin(np.pi * ts))[:, None]
            secs.append((pts, r_ * rr.uniform(0.85, 1.1)))
        out.append((secs, col))
    globals()['_ou'] = out
    return out
def ou_layer(Qs, Ql, s, l, cm):
    """their alpha and colour at the floor points (Qs, Ql): soft (4.6 m down), silt eating into them"""
    FA = np.zeros(Qs.shape, np.float32); FLo = np.zeros(Qs.shape + (3,), np.float32)
    sg = 5.0 / (K40 * 0.8)                                            # F7: blurred ~5 px at 40 s, seen ~0.8x through the water
    for secs, col in ou_list():
        a = np.zeros(Qs.shape, np.float32)
        for pts, hw in secs:
            lo = pts.min(0) - hw - 4 * sg; hi = pts.max(0) + hw + 4 * sg
            m = (Qs > lo[0]) & (Qs < hi[0]) & (Ql > lo[1]) & (Ql < hi[1])
            if not m.any(): continue
            dmin = np.full(m.sum(), 1e9)
            for j in range(len(pts) - 1):
                p0, p1 = pts[j], pts[j + 1]; v = p1 - p0; L2 = max(float(v @ v), 1e-12)
                tt = np.clip(((Qs[m] - p0[0]) * v[0] + (Ql[m] - p0[1]) * v[1]) / L2, 0, 1)
                dmin = np.minimum(dmin, np.hypot(Qs[m] - p0[0] - v[0] * tt, Ql[m] - p0[1] - v[1] * tt))
            a[m] = np.maximum(a[m], 0.5 * (1 + erf_((hw - dmin) / (sg * 1.4142))))
        FLo = FLo * (1 - a[..., None]) + col[None, None] * a[..., None]; FA = np.maximum(FA, a)
    FA = FA * smoothstep(-0.4, 0.5, tile40(SILT, s, l))
    return FA, FLo
def erf_(x):
    """Abramowitz-Stegun 7.1.26 (|err| < 1.5e-7): the GPU uses the same"""
    x = np.asarray(x, float); sg = np.sign(x); a = np.abs(x); tq = 1 / (1 + 0.3275911 * a)
    y = 1 - (((((1.061405429 * tq - 1.453152027) * tq) + 1.421413741) * tq - 0.284496736) * tq + 0.254829592) * tq * np.exp(-a * a)
    return sg * y

# ---------------------------------------------------------------- under the water: the stems (the hall's), the moon shafts, the motes (f7bend25)
STC = hexlin('#16302A'); SHC = hexlin('#BFD6FF')
def stems_under(hdr, cm, glow):
    """every stem's underwater part, refracted (f7bend25: 26 points, constant screen width 2.2 + 1.6 trp px, fading with the water in front)"""
    H, W = hdr.shape[:2]; k = W / 1920
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    for st in hall()['stems']:
        P = m8pos(st['P']); under = P[:, 2] < -0.03
        if under.sum() < 2: continue
        P = P[under]
        u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; ts = np.linspace(0, u[-1], 26)
        pts = np.stack([np.interp(ts, u, P[:, c]) for c in range(3)], -1)
        scr, path, kq = seen(cm, pts)
        if not ((scr[:, 0] > -40 * k) & (scr[:, 0] < W + 40 * k) & (scr[:, 1] > -40 * k) & (scr[:, 1] < H + 40 * k)).any(): continue
        trs = np.exp(-SIG * path).astype(np.float32)
        x0, y0 = int(max(0, scr[:, 0].min() - 10 * k)), int(max(0, scr[:, 1].min() - 10 * k))
        x1, y1 = int(min(W, scr[:, 0].max() + 10 * k)), int(min(H, scr[:, 1].max() + 10 * k))
        if x0 >= x1 or y0 >= y1: continue
        X, Y = xx[y0:y1, x0:x1], yy[y0:y1, x0:x1]
        dmin = np.full(X.shape, 1e9, np.float32); trp = np.zeros(X.shape, np.float32)
        for j in range(len(pts) - 1):
            p0, p1 = scr[j], scr[j + 1]; v_ = p1 - p0; L_ = max(float(np.linalg.norm(v_)), 1e-3); u_ = v_ / L_
            t_ = np.clip(((X + 0.5 - p0[0]) * u_[0] + (Y + 0.5 - p0[1]) * u_[1]) / L_, 0, 1)
            d_ = np.hypot(X + 0.5 - p0[0] - u_[0] * t_ * L_, Y + 0.5 - p0[1] - u_[1] * t_ * L_)
            m_ = d_ < dmin; dmin[m_] = d_[m_]; trp[m_] = (trs[j] + (trs[j + 1] - trs[j]) * t_)[m_]
        wpx = (2.2 + 1.6 * trp) * k
        al_ = (np.clip((wpx - dmin) / (1.2 * k) + 0.5, 0, 1) * (0.35 + 0.4 * trp))[..., None]
        sub = hdr[y0:y1, x0:x1]
        col = STC * trp[..., None] * 0.7 + sub * (1 - 0.7 * trp[..., None])
        rimc = HZ * 2.6 * (0.3 + 0.7 * glow[y0:y1, x0:x1, None]) * (np.exp(-((dmin - wpx * 0.65) / (0.87 * k)) ** 2) * trp)[..., None]
        hdr[y0:y1, x0:x1] = sub * (1 - al_) + col * al_ + rimc * al_
def shafts_under(hdr, cm):
    """the moon shafts in the water (previz seg8): splats along them, refracted; the first one (onto 玄奘's 藕) the brightest"""
    H, W = hdr.shape[:2]; k = W / 1920; out = []
    for j, row in enumerate(S8['shafts']):
        top, end = w2sl3(row[0:3]), w2sl3(row[3:6]); wdt = row[6] * U_; a0 = row[7] * (2.4 if j == 0 else 0.6)
        pts = top[None] + (end - top)[None] * np.linspace(0, 1, 70)[:, None]
        scr, path, kq = seen(cm, pts)
        kp = cm.kpx(np.c_[pts[:, :2], np.zeros(len(pts))])
        for (x, y), pl, kk, kq_ in zip(scr, path, kq, kp):
            if not (-80 * k < x < W + 80 * k and -80 * k < y < H + 80 * k): continue
            add_gauss(hdr, x, y, 0.35 * wdt * kq_ * kk, SHC, 0.024 * a0 * float(np.exp(-SIG * pl)))
        out.append((top, end, wdt))
    return out
_RM = np.random.default_rng(31)
MOTES = np.stack([_RM.uniform(-10, 10, 380), _RM.uniform(-10, 10, 380), -_RM.uniform(0.3, DEPTH - 0.3, 380)], 1)
MOTE_U = np.random.default_rng(32).random(380)                     # each mote's own size (F7 drew them from the rng in visiting order)
def motes_under(hdr, cm, shafts):
    H, W = hdr.shape[:2]; k = W / 1920
    lt = np.zeros(len(MOTES))
    for top, end, wdt in shafts:
        v = end - top; t_ = np.clip(((MOTES - top) @ v) / (v @ v), 0, 1); dq = np.linalg.norm(MOTES - (top + t_[:, None] * v), axis=1)
        lt += np.exp(-(dq / (0.9 * wdt + 0.15)) ** 2)
    lt += 0.6 * np.exp(-(np.hypot(MOTES[:, 0], MOTES[:, 1]) / 2.7) ** 2) + 0.08
    ms, mp, mk = seen(cm, MOTES)
    for (x, y), pl, l_, u_ in zip(ms, mp, lt, MOTE_U):
        if 0 <= x < W and 0 <= y < H and l_ > 0.12:
            add_gauss(hdr, x, y, (0.6 + 0.5 * u_) * k + 0.2, hexlin('#D8F2FF'), 0.55 * min(l_, 1.5) * float(np.exp(-SIG * pl)))

# ---------------------------------------------------------------- on the water: the pool's light, the landing's ripples, the sweep, the glints
def tile_blur(tile, sx, sy):
    p = int(max(sx, sy) * 4) + 2; q = np.pad(tile, ((p, p), (p, p)), mode='wrap')
    return cv2.GaussianBlur(q, (0, 0), sigmaX=sx, sigmaY=sy)[p:-p, p:-p]
def _glint_tiles():
    """F7's glints, anchored to its 40 s frame: the 1024 fbm tiles x2 (cubic), thresholded, blurred like F7 (in 40 s px), periodic"""
    out = []
    for seed, (a, b), (sx, sy) in ((61, (2.6, 3.3), (1.3, 0.5)), (62, (2.9, 3.6), (0.5, 1.6))):
        t = fbm_tile(1024, 0.6, seed, kmin=60).astype(np.float32)
        t2 = cv2.resize(np.pad(t, ((4, 4), (4, 4)), mode='wrap'), (2064, 2064), interpolation=cv2.INTER_CUBIC)[8:-8, 8:-8]
        out.append(tile_blur(smoothstep(a, b, t2).astype(np.float32), sx * 2048 / 1920, sy * 2048 / 1080))
    return out
GLB, GLK = _glint_tiles()
def surface_fx(hdr, s, l, dd, pool, n1, LITP0, t, S, SHB, cm):
    k = hdr.shape[1] / 1920
    lkh = nz(np.array([LK3[0], LK3[1]]))
    side = 0.45 + 0.55 * np.clip(-(s * lkh[0] + l * lkh[1]) / np.maximum(dd, 1e-6), 0, 1)
    dt = max(0.0, t - T_LAND)
    for v_, a0 in ((0.575, 0.7), (0.775, 0.5), (1.0, 0.32), (1.25, 0.18)):   # the landing's ripple train (F7: 2.3 / 3.1 / 4.0 / 5.0 m at 4 s)
        if dt <= 0: break
        rr_ = v_ * dt; a_ = a0 * float(smoothstep(0.0, 0.4, dt)) * float(np.exp(-max(0.0, dt - 4.0) / 1.5))
        ring = np.exp(-((dd - rr_) / (2.6 / K40)) ** 2); ringd = np.exp(-((dd - rr_ - 5.0 / K40) / (3.4 / K40)) ** 2)
        hdr += MOONC[None, None] * (ring * a_ * 0.020 * side)[..., None]; hdr *= (1 - 0.18 * ringd * a_)[..., None]
    Rs = S['sweep']
    band = np.exp(-((dd - Rs) / (16.7 / K40)) ** 2)
    sweep = (band + np.where(dd < Rs, np.exp(-(Rs - dd) / (90.0 / K40)), 0.0) * 0.22).astype(np.float32) * (Rs > 0)
    hdr += hexlin('#A8F0FF')[None, None] * ((np.exp(-((dd - Rs) / (5.5 / K40)) ** 2) * 0.012 + band * 0.004) * (Rs > 0))[..., None]
    x40, y40 = to40(s, l); u = x40 * 1024 / 1920 - 0.5; v = y40 * 1024 / 1080 - 0.5
    gl_b = bil(GLB, u * 2 + 0.5, v * 2 + 0.5, wrap=True) * pool * (0.6 + 0.4 * smoothstep(-0.5, 1.0, n1))
    gl_k = bil(GLK, u * 2 + 0.5, v * 2 + 0.5, wrap=True) * (0.10 + 0.55 * smoothstep(1080 * 1.05, -0.1 * 1080, y40)) * (0.3 + 0.7 * LITP0)
    hdr += BEAMC[None, None] * (gl_b * 1.4)[..., None] + MOONC[None, None] * (gl_k * 0.45)[..., None]
    return sweep

# ---------------------------------------------------------------- the relation threads on the water, the light beads riding out
def seg_px(cm, a, b):
    """a thread on the water (s, l) -> screen endpoints"""
    p, z = cm.proj(np.array([[a[0], a[1], 0.0], [b[0], b[1], 0.0]])); return p[0], p[1], bool((z > 0.05).all())
def thread(hdr, cm, a, b, col, amp, w=1.0, fade=(0.55, 1.0), upto=1.0):
    H, W = hdr.shape[:2]; k = W / 1920
    A, B, ok = seg_px(cm, a, b)
    if not ok: return
    if upto < 1.0: B = A + (B - A) * upto
    L_ = float(np.linalg.norm(B - A))
    if L_ < 2: return
    x0, y0 = int(max(0, min(A[0], B[0]) - 30 * k)), int(max(0, min(A[1], B[1]) - 30 * k))
    x1, y1 = int(min(W, max(A[0], B[0]) + 30 * k)), int(min(H, max(A[1], B[1]) + 30 * k))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32); u_ = (B - A) / L_
    t_ = np.clip(((xx - A[0]) * u_[0] + (yy - A[1]) * u_[1]) / L_, 0, 1)
    d_ = np.hypot(xx - A[0] - u_[0] * t_ * L_, yy - A[1] - u_[1] * t_ * L_)
    g = np.exp(-(d_ / ((0.9 * w + 0.2) * k)) ** 2) + 0.12 * np.exp(-(d_ / (6.0 * w * k)) ** 2)
    hdr[y0:y1, x0:x1] += col[None, None] * (g * amp * (fade[0] + (fade[1] - fade[0]) * t_ * upto))[..., None]
def rel_col(c_, st):
    ec = hexlin(ENT[KIND[c_]]); gc = mixc(ec, hexlin(GREY), 0.65) * 0.8
    return ec * (1 - st['pruned']) + gc * st['pruned']
def threads(hdr, cm, S):
    H, W = hdr.shape[:2]; k = W / 1920
    lit = set([XZ]) | set(REL)
    for a, b in EDGES:                                                # the rest of the net: there, not lit
        if {a, b} & lit and (a in REL and REL[a]['par'] == b or b in REL and REL[b]['par'] == a): continue
        if np.hypot(*(cen(a) - cm.O[:2])) > 40 and np.hypot(*(cen(b) - cm.O[:2])) > 40: continue
        thread(hdr, cm, rim_pt(a, cen(b)), rim_pt(b, cen(a)), hexlin('#7FD8E8'), 0.035, w=0.8)
    for c_, r_ in REL.items():
        st = S['rel'].get(c_)
        if st is None or st['go'] <= 0: continue
        a, b = TH[c_]; col = rel_col(c_, st)
        amp = (0.50 * (1 - st['pruned']) + 0.16 * st['pruned']) * st['I']
        thread(hdr, cm, a, b, col, amp, w=0.9, fade=(1.0, 0.45), upto=st['go'])
        if st['pruned'] < 1:                                         # the beads ride out (F7 at 40 s: 0.22 / 0.48 / 0.74 along)
            A, B, ok = seg_px(cm, a, b)
            for kq in range(3):
                tb = (0.22 + 0.26 * kq + 0.4 * (S['t'] - 40.0)) % 1.0
                if tb > st['go']: continue
                q_ = A + (B - A) * tb; f_ = float(smoothstep(0.0, 0.08, tb) * smoothstep(1.0, 0.9, tb)) * (1 - st['pruned'])
                add_gauss(hdr, q_[0], q_[1], (1.6 + 0.27) * k, col, 0.9 * st['I'] * (1.1 - 0.6 * tb) * f_)
                add_gauss(hdr, q_[0], q_[1], 7 * k, col, 0.05 * st['I'] * f_)

# ---------------------------------------------------------------- the leaves: F7's sprites, in the world
# A leaf's sprite lives in "F7 px": SS 1.5 px of the 40 s frame (k = K40 * 1.5 per metre on the water, kpx40(h) * 1.5 at height h); its random
# draws are f7bend25's (leaf_sprite -> leaf_col -> dew, same generator, same order).  AA and vein widths stay constant in screen px.
SC = 1.5                                              # F7's supersampling: its px sizes "a * sc + b" are SS px
def kss(h=0.0):
    """F7 px per metre at height h (40 s)"""
    return SC * C40.F / (C40.O[2] - h)
def sprite_params(R, rng):
    """f7bend25.leaf_sprite's draws (R in F7 px)"""
    pad = int(6 * SC) + 3; S = int(2 * R + 2 * pad) | 1
    p = dict(R=R, S=S, ta=rng.uniform(0, np.pi), tilt=rng.uniform(0.0, 0.06), ph=rng.uniform(0, 6.283, 6), nv=int(rng.integers(19, 24)),
             vph=rng.uniform(0, 6.283), curl=rng.uniform(-0.25, 0.25), cup=rng.uniform(0.12, 0.45), lip=rng.uniform(0.0, 0.3))
    p['tile'] = fbm_tile(128, 2.6, int(rng.integers(0, 9999)), kmin=3).astype(np.float32)   # (F7 resized it to the sprite: sampled straight here)
    return p
def col_params(rng):
    """f7bend25.leaf_col's draws: the leaf's base colour"""
    base = mixc(hexlin('#244A3B'), hexlin('#173630'), rng.uniform(0, 1))
    if rng.random() < 0.25: base = mixc(base, hexlin('#3B5631'), rng.uniform(0.2, 0.5))
    if rng.random() < 0.2: base = mixc(base, hexlin('#1C3E44'), rng.uniform(0.2, 0.5))
    return np.asarray(base, np.float64)
def dew_params(rng, p, n):
    """frames3.dew's draws (bead centres relative to the sprite centre, radii, in F7 px); beads cut by the sprite box are skipped, as F7"""
    S, R = p['S'], p['R']; c = S / 2; out = []
    for _ in range(n):
        a = rng.uniform(0, 2 * np.pi); rr = R * rng.uniform(0, 0.62) ** 0.8
        bx, by = c + rr * math.cos(a), c + rr * math.sin(a)
        br = (rng.uniform(0.8, 3.2) if rng.random() < 0.85 else rng.uniform(3.5, 6.0)) * SC + 0.35
        w = int(br * 2 + 4)
        x0, y0 = int(bx - w), int(by - w); x1, y1 = int(bx + w + 1), int(by + w + 1)
        if x0 < 0 or y0 < 0 or x1 > S or y1 > S: continue
        out.append((bx - c, by - c, br))
    return out
_LEAF = {}
def leaf_look(i):
    """a floating pad's F7 look (its sprite, colour, dew), drawn the way f7bend25 drew pad i"""
    if i in _LEAF: return _LEAF[i]
    lr_ = np.random.default_rng(1000 + i); R = LR[i] * kss(0.0)
    p = sprite_params(R, lr_); old = lr_.random() < 0.0
    p['base'] = col_params(lr_)
    dd0 = math.hypot(LS_[i], LL_[i]); pool0 = float(smoothstep(2.82, 2.38, dd0) * (0.85 + 0.15 * math.exp(-(dd0 / 1.6) ** 2)))
    litp0 = math.exp(-(dd0 / 5.6) ** 2)
    lit = set([XZ]) | set(REL)
    n = int(lr_.poisson((1.5 + 2.5 * (R / (100 * SC))) * (1 + 1.6 * litp0))) if (i in lit or lr_.random() < 0.7) else 0
    p['dew'] = dew_params(lr_, p, n); p['dew_lit'] = 0.35 + 0.65 * pool0; p['k'] = kss(0.0)
    _LEAF[i] = p
    return p
def xz_look():
    if 'xz' in _LEAF: return _LEAF['xz']
    rngX = np.random.default_rng(966); R = LEAF_R * kss(LEAF_H)
    p = sprite_params(R, rngX); p['base'] = col_params(rngX); p['dew'] = dew_params(rngX, p, 16); p['dew_lit'] = 1.0; p['k'] = kss(LEAF_H)
    _LEAF['xz'] = p
    return p

def sprite_eval(p, dx, dy, sig):
    """f7bend25.leaf_sprite at F7-px offsets (dx, dy) from the centre; sig = screen px per F7 px now / at 40 s (AA, vein widths)"""
    R = p['R']; ca, sa = math.cos(p['ta']), math.sin(p['ta'])
    u = dx * ca + dy * sa; v = (-dx * sa + dy * ca) / (1 - p['tilt'])
    r = np.hypot(u, v); th = np.arctan2(dy, dx); ph = p['ph']; wv = 0.018
    edge = R * (1 + wv * np.sin(5 * th + ph[0]) + 0.6 * wv * np.sin(9 * th + ph[1]) + 0.4 * wv * np.sin(17 * th + ph[2]) + 0.25 * wv * np.sin(31 * th + ph[3]))
    s_ = np.maximum(sig, 1e-3)
    alpha = np.clip((edge - r) / (3.2 / s_) + 0.5, 0, 1); rn = np.clip(r / edge, 0, 1.2)
    nv = p['nv']; thv = th - p['curl'] * rn ** 2
    k_ = (thv - p['vph']) * nv / (2 * np.pi); dperp = np.abs(k_ - np.round(k_)) * (2 * np.pi / nv) * r
    vw = (0.55 * SC + 0.3) * (1.25 - 0.7 * rn)
    v1 = smoothstep((vw + 1.0) / s_, (vw - 0.8) / s_, dperp) * smoothstep(0.05, 0.09, rn)
    k2 = (thv - p['vph']) * nv / np.pi + 0.5; d2 = np.abs(k2 - np.round(k2)) * (np.pi / nv) * r
    v2 = smoothstep((vw * 0.7 + 0.9) / s_, (vw * 0.7 - 0.8) / s_, d2) * smoothstep(0.58, 0.72, rn) * 0.7
    veins = np.maximum(v1, v2) * smoothstep(1.0, 0.93, rn); navel = smoothstep(0.075, 0.04, rn)
    dh = 2 * p['cup'] * rn + 8 * p['lip'] * rn ** 7
    nx, ny = -dh * 0.9 * np.cos(th), -dh * 0.9 * np.sin(th); nn = np.sqrt(nx ** 2 + ny ** 2 + 1)
    S = p['S']; c = S / 2
    tex = bil(p['tile'], (dx + c) * 128.0 / S - 0.5, (dy + c) * 128.0 / S - 0.5)
    return dict(alpha=alpha, rn=rn, th=th, veins=veins, navel=navel, N=np.stack([nx / nn, ny / nn, 1 / nn], -1), tex=tex)

def leaf_colour(p, sp, spot, shk, shb, litp, young=False):
    """f7bend25.leaf_col at the sprite samples"""
    rn = sp['rn']; th = sp['th']
    alb = p['base'][None] * np.ones(rn.shape + (1,))
    wb = (0.35 * np.clip(1 - rn, 0, 1) ** 1.5)[..., None]; alb = alb * (1 - wb) + hexlin('#466E77') * wb
    alb = alb * (0.88 + 0.12 * np.tanh(sp['tex']))[..., None]
    v = sp['veins'][..., None]; alb = alb * (1 - 0.45 * v) + hexlin('#5F917C') * (0.45 * v)
    nv = sp['navel'][..., None]; alb = alb * (1 - nv) + hexlin('#9DB596') * nv
    alb = alb * (1 - 0.3 * smoothstep(0.93, 1.0, rn))[..., None]
    N = sp['N']; lk = np.clip(N @ LK, 0, 1); lb = np.clip(N @ LB, 0, 1); hk = np.clip(N @ HK, 0, 1); hb = np.clip(N @ HB, 0, 1)
    kk = (1 - shk) * litp; kb = 1 - shb
    col = alb * (MOONC * (A_AMB * litp + A_KEY * lk * kk)[..., None] + BEAMC * (A_BEAM * spot * lb * kb)[..., None])
    col += MOONC * ((hk ** 30 * 0.30 + hk ** 5 * 0.035) * (0.55 + 0.45 * (1 - rn)) * 0.05 * kk)[..., None]
    rim = smoothstep(0.90, 0.985, rn) * np.clip(-(np.cos(th) * LK[0] + np.sin(th) * LK[1]), 0, 1)
    col += MOONC * (rim * 0.035 * kk)[..., None]
    rlit = smoothstep(0.88, 0.99, rn) * np.clip((np.cos(th) * LK[0] + np.sin(th) * LK[1]) / math.hypot(LK[0], LK[1]), 0, 1) ** 1.5
    col += MOONC * (rlit * 0.07 * kk)[..., None]
    col += MOONC * (sp['veins'] * (0.02 + 0.07 * lk) * kk)[..., None]
    col += MOONC * ((hb ** 260 * 0.16) * spot * kb)[..., None]
    return col
def dew_apply(col, p, dx, dy, lit):
    """frames3.dew on the sprite samples (bead positions / radii in F7 px)"""
    for bx, by, br in p['dew']:
        ex, ey = dx - bx, dy - by
        m = (np.abs(ex) < 2 * br + 5) & (np.abs(ey) < 2 * br + 5)
        if not m.any(): continue
        d = np.hypot(ex[m], ey[m]); disk = np.clip((br - d) / 0.8 + 0.5, 0, 1)
        dsh = np.hypot(ex[m] - 0.45 * br, ey[m] - 0.55 * br); shadow = np.clip((br - dsh) / 0.8 + 0.5, 0, 1) * (1 - disk)
        rim = smoothstep(0.45 * br, br, d) * disk
        sub = col[m]
        sub = sub * (1 - 0.35 * shadow - 0.45 * rim)[..., None]; sub = sub + sub * (0.6 * disk * (1 - rim))[..., None]
        hs = max(0.35, 0.2 * br)
        g = np.exp(-((ex[m] + 0.36 * br) ** 2 + (ey[m] + 0.42 * br) ** 2) / (2 * hs * hs)); sub = sub + MOONC * (g * 0.9 * lit)[..., None]
        g2 = np.exp(-((ex[m] - 0.3 * br) ** 2 + (ey[m] - 0.36 * br) ** 2) / (2 * (0.35 * br) ** 2)) * disk; sub = sub + hexlin('#9FE8C8') * (g2 * 0.05 * lit)[..., None]
        col[m] = sub
def emission(i, p, sp, dx, dy, S_, swp):
    """f7bend25.leaf_emission at the sprite samples, in time: 玄奘 pulses from its navel; a lit neighbour fills from where its thread arrives"""
    vm = sp['veins'] * sp['alpha']; em = np.zeros(vm.shape + (3,)); t = S_['t']; R = p['R']
    if i == XZ:
        ec = hexlin(ENT['P']); rr2 = np.clip(sp['rn'], 0, 1); g = S_['xz']
        pulse = (0.5 + 0.5 * np.cos(2 * np.pi * (rr2 * 2.6 - 0.15 - 1.2 * (t - 40.0)))) ** 6
        em += ec * ((vm * (0.55 + 0.45 * (1 - rr2)) * (1 + 1.3 * pulse) * 1.25 + sp['navel'] * sp['alpha'] * 2.5 + sp['alpha'] * (1 - rr2) ** 2 * 0.05) * g)[..., None]
    elif i in REL and S_['rel'].get(i) is not None and S_['rel'][i]['fill'] > 0:
        r_ = REL[i]; st = S_['rel'][i]; ec = rel_col(i, st)
        cp = TH[i][1]; cpx = ((cp[0] - LS_[i]) * EX40[0] + (cp[1] - LL_[i]) * EX40[1]) * p['k'], ((cp[0] - LS_[i]) * EY40[0] + (cp[1] - LL_[i]) * EY40[1]) * p['k']
        de = np.hypot(dx - cpx[0], dy - cpx[1]); F = r_['front'] * st['fill'] * 2 * R
        reach = smoothstep(F, F - 45 * SC, de)
        pulse = (0.5 + 0.5 * np.cos(2 * np.pi * (de / (0.55 * R) - 0.35 - 1.2 * (t - 40.0)))) ** 6
        flow = reach * (0.45 + 0.55 * np.exp(-de / (1.3 * R))) * (1 + 1.2 * pulse * (1 - st['pruned']))
        em += ec * (vm * flow * st['I'] * 1.3)[..., None]
        nav_on = float(smoothstep(F - 10 * SC, F - 60 * SC, R))
        em += ec * (sp['navel'] * sp['alpha'] * 2.2 * st['I'] * nav_on + sp['alpha'] * reach * 0.03 * st['I'])[..., None]
        em += hexlin(GREY) * (((vm * 0.06 + sp['navel'] * sp['alpha'] * 0.3) * sp['alpha'] + smoothstep(0.90, 0.99, sp['rn']) * sp['alpha'] * 0.10) * st['pruned'])[..., None]
        em += ec * (smoothstep(0.90, 0.99, sp['rn']) * sp['alpha'] * 0.10 * st['I'] * min(1.0, st['fill'] * 3))[..., None]
    elif ENTF[i] or i in REL:
        em += hexlin('#7FD8E8') * (sp['navel'] * sp['alpha'] * 0.35)[..., None]
    else:
        em += hexlin('#A8F0FF') * ((vm * 0.06 + sp['alpha'] * 0.004 + sp['navel'] * sp['alpha'] * 0.20) * swp)[..., None]
    return em

# ---------------------------------------------------------------- shadows of the raised things on the water (along the key light and the beam)
def litp_at(s_, l_): return 0.62 + 0.38 * math.exp(-(math.hypot(s_, l_) / 5.6) ** 2)
def soft_disc(x, y, R, sg): return 0.5 * (1 + erf_((R - np.hypot(x, y)) / (sg * 1.4142)))
def casters(t):
    """(centre m8, radius m, amp key, amp beam, sigma key m, sigma beam m) -- 玄奘's leaf, the forest; the lotus separately"""
    k0 = kss(0.0); out = []
    for s_ in SURF['stand']:
        c = m8pos(np.array([s_['x'], YS + s_['h'], s_['z']]))
        if math.hypot(c[0], c[1]) > 30: continue
        out.append((c, LEAF_R if s_['kind'] == 'x' else s_['R'], 0.50, 0.80, (14 * SC + 0.5) / k0, (4 * SC + 0.5) / k0))
    return out
def shadows_water(s, l, t, lot):
    SHK = np.zeros(s.shape, np.float32); SHB = np.zeros(s.shape, np.float32)
    for c, R, ak, ab, sk, sb in casters(t):
        for L3, amp, sg, dst in ((LK3, ak, sk, SHK), (LB3, ab, sb, SHB)):
            q = c[2] / L3[2]; x = s + L3[0] * q - c[0]; y = l + L3[1] * q - c[1]
            m = (np.abs(x) < R + 4 * sg) & (np.abs(y) < R + 4 * sg)
            if m.any(): dst[m] = np.maximum(dst[m], amp * soft_disc(x[m], y[m], R, sg))
    if lot is not None:                                               # the lotus: its own outline, pre-blurred per light
        for L3, amp, key, dst in ((LK3, 0.25, 'ak', SHK), (LB3, 0.55, 'ab', SHB)):
            q = lot['c'][2] / L3[2]; x = s + L3[0] * q - lot['c'][0]; y = l + L3[1] * q - lot['c'][1]
            a = card_sample(lot, lot[key], x, y)
            dst[:] = np.maximum(dst, amp * a)
    return SHK, SHB

# ---------------------------------------------------------------- top-view flowers (lotus2.lotus_bloom2 textures on horizontal cards)
from lotus2 import lotus_bloom2
_LOT = {}
def _bloom_tex(key, R, rng0, f, pod):
    """lotus_bloom2 textures: premultiplied colour, alpha, emission at pod glow 0 and 1 (the emission is linear in it)"""
    kk = (key, round(f, 4))
    if kk in _LOT: return _LOT[kk]
    c, a, e0 = lotus_bloom2(R, SC, copy.deepcopy(rng0), open_frac=f, pod_glow=0.0)
    _, _, e1 = lotus_bloom2(R, SC, copy.deepcopy(rng0), open_frac=f, pod_glow=1.0)
    _LOT[kk] = (c.astype(np.float32), a.astype(np.float32), e0.astype(np.float32), e1.astype(np.float32))
    return _LOT[kk]
F_STEPS = np.round(np.linspace(0.0, 1.0, 21), 4)
def bloom_at(key, R, rng0, f, pod):
    """the texture at open fraction f: blend the two nearest of 21 steps"""
    j = int(np.clip(np.searchsorted(F_STEPS, f) - 1, 0, len(F_STEPS) - 2)); w = (f - F_STEPS[j]) / (F_STEPS[j + 1] - F_STEPS[j])
    A = _bloom_tex(key, R, rng0, F_STEPS[j], pod); B = _bloom_tex(key, R, rng0, F_STEPS[j + 1], pod)
    mix = lambda a, b: a * (1 - w) + b * w
    c, a, e0, e1 = [mix(A[q], B[q]) for q in range(4)]
    return c, a, e0 + (e1 - e0) * pod
RNG_HERO = np.random.default_rng(25)
_r = copy.deepcopy(RNG_HERO); lotus_bloom2(75 * SC, SC, _r, open_frac=1.0, pod_glow=0.55); RNG_707 = _r      # F7's generator after the hero
LOT_M8 = m8pos(FS.LOTUS)                                              # r25 (decided), 0.78 m up
def card(c3, tex, a, e, kpm):
    """a horizontal card at c3 (m8): its texture px per metre = kpm (F7 px at its height); returns a sampler dict"""
    return dict(c=c3, col=tex, a=a, e=e, kpm=kpm, S=a.shape[0])
def card_xy(cd, x, y):
    """m8 offsets (x, y) on the card's plane from its centre -> texture px"""
    u = (x * EX40[0] + y * EX40[1]) * cd['kpm'] + cd['S'] / 2 - 0.5; v = (x * EY40[0] + y * EY40[1]) * cd['kpm'] + cd['S'] / 2 - 0.5
    return u, v
def card_sample(cd, tex, x, y):
    u, v = card_xy(cd, x, y); S = cd['S']
    out = bil(tex, u, v); inside = (u > -1) & (u < S) & (v > -1) & (v < S)
    return out * (inside if tex.ndim == 2 else inside[..., None])
def hero_card(S_):
    R = 75 * SC; c, a, e = bloom_at('hero', R, RNG_HERO, S_['lotus'], S_['pod'])
    cd = card(LOT_M8, c, a, e, kss(LOT_M8[2]))
    if 'ak' not in _LOT:                                              # its shadows: the outline blurred like F7's cast() (in its own px)
        a1 = _bloom_tex('hero', R, RNG_HERO, 1.0, 0.55)[1]; f_ = kss(LOT_M8[2]) / kss(0.0)
        _LOT['ak'] = cv2.GaussianBlur(a1, (0, 0), (3 * 3.5 * SC + 0.5) * f_); _LOT['ab'] = cv2.GaussianBlur(a1, (0, 0), (3 * SC + 0.5) * f_)
    cd['ak'], cd['ab'] = _LOT['ak'], _LOT['ab']
    return cd
def hero_card_air(hdr, TA, cam, top, w):
    """r30 续 12: the air stretch's pink lotus while it is still seen from above (final30_pond.draw_flowers, weight w): this stretch's card
    (open, pod 0.55) on its plane through the flower (uw y = top's), hidden behind nearer things by the air's depth map TA, and its two glows"""
    H0, Wd = hdr.shape[:2]; cd = hero_card(dict(lotus=1.0, pod=0.55)); c3 = cd['c']; top = np.asarray(top, float)
    dx = ((np.arange(Wd, dtype=np.float64) + 0.5) - Wd / 2) / cam.F; dy = -((np.arange(H0, dtype=np.float64) + 0.5) - H0 / 2) / cam.F
    D = np.asarray(cam.f, float)[None, None] + dx[None, :, None] * np.asarray(cam.r, float)[None, None] + dy[:, None, None] * np.asarray(cam.u, float)[None, None]
    D /= np.linalg.norm(D, axis=-1, keepdims=True)
    tq = (top[1] - cam.pos[1]) / np.where(np.abs(D[..., 1]) < 1e-9, 1e-9, D[..., 1]); ok = tq > 0
    Q = m8pos(np.asarray(cam.pos, float)[None, None] + D * tq[..., None]); x_, y_ = Q[..., 0] - c3[0], Q[..., 1] - c3[1]
    vis = (ok & (TA > tq - 0.08)).astype(np.float64) * w
    a = card_sample(cd, cd['a'], x_, y_) * vis
    co = card_sample(cd, cd['col'], x_, y_) * vis[..., None]; eo = card_sample(cd, cd['e'], x_, y_) * vis[..., None]
    hdr[:] = hdr * (1 - a[..., None]) + co * 0.66 + eo * 1.2
    sx, sy, z = cam.project(top[None]); lam_ = cam.F / max(float((top - cam.pos) @ np.asarray(cam.f, float)), 1e-6)
    RBp = 75.0 * lam_ / kss(c3[2]) * SC
    add_gauss(hdr, float(sx[0]), float(sy[0]), 0.75 * RBp, hexlin('#FFB3CF'), 0.035 * w); add_gauss(hdr, float(sx[0]), float(sy[0]), 0.22 * RBp, hexlin('#FFC860'), 0.20 * w)
def bloom707_pos():
    """F7's 莫贺延碛 bloom: the shared world's flower (final30_surf; F7's place: on its pad, 0.45 R out from 玄奘, 6 px down the 40 s frame, 0.3 m up)"""
    return m8pos(np.asarray(SURF['flowers'][SURF['fkind'].index('mhyq')], float))

# ---------------------------------------------------------------- F7's little things on the water: young pads, duckweed, fallen petals (rngy 40)
def _little():
    rngy = np.random.default_rng(40); k0 = kss(0.0)
    C0 = C40.proj(np.zeros((1, 3)))[0][0]
    TH40 = {c_: (C40.proj(np.array([[*TH[c_][0], 0.0]]))[0][0], C40.proj(np.array([[*TH[c_][1], 0.0]]))[0][0]) for c_ in REL}
    def free_at(q, r_, pad=0.06):
        if math.hypot(q[0], q[1]) < 1.75 + r_: return False
        if (np.hypot(LS_ - q[0], LL_ - q[1]) < LR + r_ + pad).any(): return False
        p_ = C40.proj(np.array([[q[0], q[1], 0.0]]))[0][0]
        if not (12 < p_[0] < 1920 - 12 and 12 < p_[1] < 1080 - 12): return False
        for c_ in REL:
            a_, b_ = TH40[c_]; v_ = b_ - a_; t_ = np.clip(((p_ - a_) @ v_) / (v_ @ v_), 0, 1)
            if np.linalg.norm(p_ - (a_ + t_ * v_)) < r_ * K40 + 14: return False
        return True
    young = []; nb_ = [i for i in range(len(LS_)) if LR[i] > 0 and abs(LS_[i]) < 6.5 and abs(LL_[i]) < 10.5]
    while len(young) < 28:
        j_ = nb_[int(rngy.integers(len(nb_)))]; a_ = rngy.uniform(0, 2 * np.pi); r_ = rngy.uniform(0.08, 0.30)
        q = np.array([LS_[j_], LL_[j_]]) + (LR[j_] + r_ + rngy.uniform(0.04, 0.45)) * np.array([math.cos(a_), math.sin(a_)])
        if free_at(q, r_) and all(np.hypot(q[0] - y_[0], q[1] - y_[1]) > r_ + y_[2] + 0.04 for y_ in young): young.append((q[0], q[1], r_))
    yl = []
    for (qs, ql, r_) in young:
        lr_ = np.random.default_rng(int(1e4 + 997 * qs + ql * 13) % 2 ** 31)
        p = sprite_params(r_ * k0, lr_); p['base'] = col_params(lr_); p['bright'] = 1.0 + 0.15 * lr_.random(); p['k'] = k0; p['dew'] = []
        yl.append((np.array([qs, ql]), p))
    duck = []; nd = 0
    while nd < 15:
        q = np.array([rngy.uniform(-5.4, 5.4), rngy.uniform(-9.4, 9.4)])
        if not free_at(q, 0.3): continue
        nd += 1
        for _ in range(int(rngy.integers(14, 34))):
            qq = q + rngy.normal(0, 0.12, 2); duck.append((qq[0], qq[1], rngy.uniform(0.012, 0.024)))
    pet = []; npet = 0
    while npet < 6:
        q = np.array([rngy.uniform(-4.5, 4.5), rngy.uniform(-8.5, 8.5)]) if npet > 1 else LOT_M8[:2] + rngy.normal(0, 0.9, 2)
        if not free_at(q, 0.08): continue
        npet += 1; pet.append((q[0], q[1], rngy.uniform(0, np.pi), rngy.uniform(0.07, 0.11)))
    return yl, np.array(duck), pet
YOUNG, DUCK, PETALS = _little()

# ---------------------------------------------------------------- a frame (F7's look), before the post
def lam(cm, X):
    """screen px per metre at m8 points X (perpendicular footprint)"""
    d = X - cm.O; return cm.F / np.maximum(d @ cm.f, 1e-6)
def plane_hit(cm, D, c, n):
    """rays from the lens onto the plane through c with normal n: points (H, W, 3), valid mask"""
    den = D @ n; t_ = ((c - cm.O) @ n) / np.where(np.abs(den) < 1e-9, 1e-9, den)
    return cm.O[None, None] + D * t_[..., None], t_ > 0
def box_of(cm, c, Rm, H, W, h=0.0):
    """the screen box (x0, x1, y0, y1) of a horizontal disc (centre c (s, l), radius Rm, height h)"""
    q = np.array([[c[0] + a * Rm, c[1] + b * Rm, h] for a in (-1, 1) for b in (-1, 1)]); p, z = cm.proj(q)
    if (z < 0.05).any(): return None
    x0, x1 = int(max(0, p[:, 0].min() - 2)), int(min(W, p[:, 0].max() + 3)); y0, y1 = int(max(0, p[:, 1].min() - 2)), int(min(H, p[:, 1].max() + 3))
    return None if x0 >= x1 or y0 >= y1 else (x0, x1, y0, y1)
def top_pads():
    """the floating pads this stretch ever sees (36.0–45.5 s every 0.05 s, boxes 1.4 R + 0.1 m): Python and the GPU both draw just these"""
    out = set()
    for t in np.arange(T0, T1 + 1e-9, 0.05):
        cm = CamM(cam_uw(float(t), 192, 108))
        for l_ in SURF['float']:
            i = l_['idx']
            if i != XZ and i not in out and box_of(cm, cen(i), LR[i] * 1.4 + 0.1, 108, 192) is not None: out.add(i)
    return out
TOP_PADS = top_pads()
def frame_f7(t, ss=1.0, stop=None):
    """the hdr of one sub-frame in F7's look, the bird's coverage, the lens; stop: return the hdr after that stage (the GPU check)"""
    Wd, H0 = int(1920 * ss), int(1080 * ss); k = Wd / 1920
    cu = cam_uw(t, Wd, H0); cm = CamM(cu); S = beats(t)
    D = cm.rays()
    hdr, s, l, pool, glow, LITP0, dd, n1 = water_base(cm, D, t, S)
    if stop == 'water': return hdr, None, cm, S
    stems_under(hdr, cm, glow)
    if stop == 'stems': return hdr, None, cm, S
    sh = shafts_under(hdr, cm); motes_under(hdr, cm, sh)
    if stop == 'under': return hdr, None, cm, S
    lot = hero_card(S)
    SHK, SHB = shadows_water(s, l, t, lot)
    sweep = surface_fx(hdr, s, l, dd, pool, n1, LITP0, t, S, SHB, cm)
    if stop == 'surface': return hdr, None, cm, S
    threads(hdr, cm, S)
    if stop == 'threads': return hdr, None, cm, S
    hdr += hexlin('#9FE3F0')[None, None] * (0.011 * pool * (0.8 + 0.2 * np.tanh(n1)) * (1 - SHB))[..., None]
    LITP = (0.62 + 0.38 * LITP0).astype(np.float32)
    COVER = np.zeros((H0, Wd), np.float32); emis = np.zeros_like(hdr)
    Pw = np.stack([s, l, np.zeros_like(s)], -1); kp = lam(cm, Pw)
    def leaf_on_water(c, p, young=False, i=-1):
        """one floating pad (F7 sprite p at m8 centre c): contact shadow, colour, dew, composite, emission"""
        Rm = p['R'] / p['k']; bb = box_of(cm, c, Rm * 1.25 + 0.06, H0, Wd)
        if bb is None: return
        x0, x1, y0, y1 = bb; ws = (slice(y0, y1), slice(x0, x1))
        ox, oy = s[ws] - c[0], l[ws] - c[1]
        dx = (ox * EX40[0] + oy * EX40[1]) * p['k']; dy = (ox * EY40[0] + oy * EY40[1]) * p['k']
        sig = kp[ws] / K40
        if not young:                                                 # F7: a contact shadow, nudged away from the key light
            lkx, lky = LK[0] / math.hypot(LK[0], LK[1]), LK[1] / math.hypot(LK[0], LK[1])
            off = -(lkx * EX40 + lky * EY40) * 6.0 / K40
            shd = soft_disc(ox - off[0], oy - off[1], Rm, (4 * SC + 0.5) / kss(0.0))
            hdr[ws] *= (1 - 0.30 * shd)[..., None]
        sp = sprite_eval(p, dx, dy, sig)
        if young: sp['veins'] = sp['veins'] * 0.35
        col = leaf_colour(p, sp, pool[ws], SHK[ws], SHB[ws], LITP[ws])
        if young:
            col = col * p['bright'] * np.array([0.95, 1.05, 0.92])
            hdr[ws] *= (1 - 0.35 * soft_disc(ox, oy, Rm, (2 * SC + 0.5) / kss(0.0)))[..., None]
        else: dew_apply(col, p, dx, dy, p['dew_lit'])
        a = sp['alpha'][..., None]
        hdr[ws] = hdr[ws] * (1 - a) + col * a
        COVER[ws] = np.maximum(COVER[ws], a[..., 0])
        if not young:
            emis[ws] *= (1 - a); emis[ws] += emission(i, p, sp, dx, dy, S, sweep[ws])
    if stop == 'pool': return hdr, None, cm, S
    for c, p in YOUNG: leaf_on_water(c, p, young=True)
    if stop == 'young': return hdr, None, cm, S
    for qs, ql, rr_ in DUCK:                                          # duckweed
        q, z = cm.proj(np.array([[qs, ql, 0.0]]))
        if z[0] <= 0.05: continue
        lp = litp_at(qs, ql)
        add_gauss(hdr, q[0, 0], q[0, 1], rr_ * float(lam(cm, np.array([qs, ql, 0.0]))), hexlin('#5E8F3A'), 0.10 * lp)
    for qs, ql, ang, Lm in PETALS:                                    # fallen petals: soft ellipses
        bb = box_of(cm, (qs, ql), Lm * 1.6, H0, Wd)
        if bb is None: continue
        x0, x1, y0, y1 = bb; ws = (slice(y0, y1), slice(x0, x1)); ox, oy = s[ws] - qs, l[ws] - ql
        px_, py_ = ox * EX40[0] + oy * EX40[1], ox * EY40[0] + oy * EY40[1]
        u = px_ * math.cos(ang) + py_ * math.sin(ang); v = -px_ * math.sin(ang) + py_ * math.cos(ang)
        e = np.hypot(u / Lm, v / (0.42 * Lm)); m = np.clip((1 - e) * Lm * kp[ws] / (0.6 * k + 0.3) * 0.5 + 0.5, 0, 1)
        lp = litp_at(qs, ql)
        hdr[ws] = hdr[ws] * (1 - 0.75 * m)[..., None] + hexlin('#E7B5C2') * (m * 0.75 * (0.035 + 0.09 * lp))[..., None]
    flowers_top(hdr, cm, s, l, LITP)
    if stop == 'little': return hdr, None, cm, S
    order = [l_['idx'] for l_ in SURF['float'] if l_['idx'] != XZ and l_['idx'] in TOP_PADS]
    order = [i for i in order if not ENTF[i]] + [i for i in order if ENTF[i]]
    for i in order: leaf_on_water(cen(i), leaf_look(i), i=i)
    if stop == 'floats': return hdr, None, cm, S
    hdr += emis
    if stop == 'emis': return hdr, None, cm, S
    rim_stars(hdr, cm, S)
    if stop == 'stars': return hdr, None, cm, S
    raised_leaves(hdr, cm, D, t, S, pool, LITP, COVER)
    if stop == 'raised': return hdr, None, cm, S
    # the pink lotus (top view, 0.78 m up)
    X, ok = plane_hit(cm, D, lot['c'], np.array([0, 0, 1.0]))
    x_, y_ = X[..., 0] - lot['c'][0], X[..., 1] - lot['c'][1]
    a = card_sample(lot, lot['a'], x_, y_) * ok; colb = card_sample(lot, lot['col'], x_, y_) * ok[..., None]; emb = card_sample(lot, lot['e'], x_, y_) * ok[..., None]
    hdr[:] = hdr * (1 - a[..., None]) + colb * 0.66 + emb * 1.2; np.maximum(COVER, a, out=COVER)
    q, z = cm.proj(lot['c'][None]); RBp = 75.0 / 1.0 * float(lam(cm, lot['c'][None])[0]) / kss(lot['c'][2]) * SC
    add_gauss(hdr, q[0, 0], q[0, 1], 0.75 * RBp, hexlin('#FFB3CF'), 0.035 * (0.4 + 0.6 * S['lotus']))
    add_gauss(hdr, q[0, 0], q[0, 1], 0.22 * RBp, hexlin('#FFC860'), 0.20 * S['pod'] / 0.55)
    if stop == 'lotus': return hdr, None, cm, S
    ring_ = np.clip((cv2.GaussianBlur(COVER, (0, 0), 3.0 * k) - COVER) * 1.6, 0, 1) * (1 - COVER)
    hdr += (WBC * 0.45 + MOONC * 0.0015)[None, None] * ring_[..., None]
    if stop == 'ring': return hdr, None, cm, S
    bloom707(hdr, cm, D, s, l, S)
    if stop == 'b707': return hdr, None, cm, S
    hdr0 = hdr.copy()
    hdr, cov = bird_top(hdr, hdr0, cu, cm, t, k)
    if stop == 'bird': return hdr, None, cm, S
    fireflies_top(hdr, cm, t, k)
    for (bx1, by1, br_, a_) in ((150, 120, 52, 0.020), (1800, 960, 70, 0.016), (1660, 120, 36, 0.020), (300, 1010, 44, 0.018)):
        bokeh_(hdr, bx1 * k, by1 * k, br_ * k, hexlin('#D8FFB0'), a_, 0.45)
    yy, xx = np.mgrid[0:H0, 0:Wd].astype(np.float32); ddp = np.hypot(xx + 0.5 - Wd / 2, yy + 0.5 - H0 / 2)
    m_ = smoothstep(0.0, 1.4, tile40(MISTT, s, l)) * smoothstep(380 * k, 900 * k, ddp)
    hdr *= (1 - 0.40 * m_)[..., None]
    return hdr, cov, cm, S
def bokeh_(hdr, x, y, r, col, amp=0.06, rim=0.5):
    H, W = hdr.shape[:2]; R = int(r + 4)
    x0, x1 = max(0, int(x - R)), min(W, int(x + R)); y0, y1 = max(0, int(y - R)), min(H, int(y + R))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32); d = np.hypot(xx - x, yy - y)
    disc = np.clip((r - d) / 2.0 + 0.5, 0, 1); edge = np.exp(-((d - r * 0.93) / (0.06 * r)) ** 2)
    hdr[y0:y1, x0:x1] += (disc * (1 - rim) + edge * rim + disc * 0.25 * (d / r) ** 2)[..., None] * col * amp
def rim_stars(hdr, cm, S):
    """the light arriving at each lit rim (F7: a small star with spikes), a flash as it lands"""
    k = hdr.shape[1] / 1920
    for c_, r_ in REL.items():
        st = S['rel'].get(c_)
        if st is None or st['go'] < 1: continue
        q, z = cm.proj(np.array([[*TH[c_][1], 0.0]]))
        if z[0] <= 0.05: continue
        ec = rel_col(c_, st); I = st['I']; arr = S['t'] - (HOPS.get(c_, T_HOP2 if c_ == 296 else PRUNE.get(c_, 0.0)) + TRAVEL)
        flash = 1 + 1.5 * math.exp(-max(arr, 0.0) / 0.15)
        amp = (0.9 * I * (1 - st['pruned']) + 0.10 * st['pruned']) * flash
        add_star_sprite(hdr, q[0, 0], q[0, 1], ec, amp=amp, core=1.57 * k, halo=12 * k, spikes=0.3 * I * (1 - st['pruned']),
                        spike_len=46 * k * (0.5 + I), angle=math.radians(45))
        add_gauss(hdr, q[0, 0], q[0, 1], 12 * k, ec, 0.06 * I * (1 - st['pruned']))
def flowers_top(hdr, cm, s, l, LITP):
    """the shared world's other flowers seen from above (F7's buds: lotus_bloom2 at 0.3 open, dimmed; the open ones at 0.85)"""
    for j, top in enumerate(SURF['flowers'][1:], 1):
        if SURF['fkind'][j] == 'mhyq': continue                       # 莫贺延碛's: drawn opening (bloom707)
        c3 = m8pos(np.asarray(top, float))
        if math.hypot(c3[0] - cm.O[0], c3[1] - cm.O[1]) > 30: continue
        bud = (j % 3 == 1); Rm = 0.07 if bud else 0.17
        key = 'bud' if bud else 'pale'; rg = np.random.default_rng(700 + j)
        c, a, e = bloom_at(key + str(j), Rm * kss(c3[2]), rg, 0.3 if bud else 0.85, 0.0)
        cd = card(c3, c, a, e, kss(c3[2]))
        bb = box_of(cm, c3[:2], Rm * 1.4 + 0.05, *hdr.shape[:2], h=c3[2])
        if bb is None: continue
        x0, x1, y0, y1 = bb; ws = (slice(y0, y1), slice(x0, x1))
        D = cm.rays()[ws]; X, ok = plane_hit(cm, D, c3, np.array([0, 0, 1.0]))
        a_ = card_sample(cd, a, X[..., 0] - c3[0], X[..., 1] - c3[1]) * ok
        lp = litp_at(c3[0], c3[1])
        co = card_sample(cd, c, X[..., 0] - c3[0], X[..., 1] - c3[1]) * ok[..., None]; eo = card_sample(cd, e, X[..., 0] - c3[0], X[..., 1] - c3[1]) * ok[..., None]
        hdr[ws] = hdr[ws] * (1 - a_[..., None]) + co * (0.18 + 0.30 * lp) + eo * (0.15 + 0.35 * lp)
def bloom707(hdr, cm, D, s, l, S):
    if S['bloom'] <= 0.01: return
    c3 = bloom707_pos(); R = 0.17 * kss(0.3); c, a, e = bloom_at('707', R, RNG_707, S['bloom'] / 0.85 * 0.85, 0.0)
    cd = card(c3, c, a, e, kss(c3[2]))
    off = EY40 * 14.0 / K40                                           # its short shadow, 14 px down the 40 s frame
    shd = card_sample(cd, cv2.GaussianBlur(a, (0, 0), 4 * SC + 1), s - c3[0] - off[0], l - c3[1] - off[1])
    hdr *= (1 - 0.5 * shd)[..., None]
    X, ok = plane_hit(cm, D, c3, np.array([0, 0, 1.0]))
    a_ = card_sample(cd, a, X[..., 0] - c3[0], X[..., 1] - c3[1]) * ok
    co = card_sample(cd, c, X[..., 0] - c3[0], X[..., 1] - c3[1]) * ok[..., None]; eo = card_sample(cd, e, X[..., 0] - c3[0], X[..., 1] - c3[1]) * ok[..., None]
    hdr[:] = hdr * (1 - a_[..., None]) + co * 0.5 + eo * 0.9
    q, z = cm.proj(c3[None]); kpx_ = float(lam(cm, c3[None])[0]) / K40; g = S['bloom'] / 0.85
    add_gauss(hdr, q[0, 0], q[0, 1], 30 * kpx_ * hdr.shape[1] / 1920, hexlin('#FFB3CF'), 0.06 * g)
    add_gauss(hdr, q[0, 0], q[0, 1], 5 * kpx_ * hdr.shape[1] / 1920, hexlin('#FFD27A'), 0.12 * g)
def raised_leaves(hdr, cm, D, t, S, pool, LITP, COVER):
    """the forest's standing leaves (lowest first) and 玄奘's (its bend after 45.0 s), in F7's look"""
    import final30_pond as FP
    H0, Wd = hdr.shape[:2]
    items = sorted([s_ for s_ in SURF['stand'] if s_['kind'] != 'x'], key=lambda s_: s_['h'])
    for s_ in items:
        c3 = m8pos(np.array([s_['x'], YS + s_['h'], s_['z']])); n3 = nz(m8dir(np.asarray(s_['n'], float)))
        if math.hypot(c3[0] - cm.O[0], c3[1] - cm.O[1]) > 30: continue
        draw_raised(hdr, cm, D, c3, n3, s_['R'], leaf_look(s_['idx']), LR[s_['idx']], pool, LITP, COVER, S, None)
    cc, nn = FP.xz_at(t)
    draw_raised(hdr, cm, D, m8pos(cc), nz(m8dir(nn)), LEAF_R, xz_look(), LEAF_R, pool, LITP, COVER, S, XZ)
def draw_raised(hdr, cm, D, c3, n3, Rm, p, Rsprite_m, pool, LITP, COVER, S, i):
    H0, Wd = hdr.shape[:2]
    bb = box_of(cm, c3[:2], Rm * 1.35 + 0.1, H0, Wd, h=c3[2])
    if bb is None: return
    x0, x1, y0, y1 = bb; ws = (slice(y0, y1), slice(x0, x1))
    X, ok = plane_hit(cm, D[ws], c3, n3)
    e1 = nz(np.array([EX40[0], EX40[1], 0.0]) - n3 * (n3 @ np.array([EX40[0], EX40[1], 0.0])))
    e2 = nz(np.array([EY40[0], EY40[1], 0.0]) - n3 * (n3 @ np.array([EY40[0], EY40[1], 0.0])))
    sc_ = p['R'] / Rm                                                 # F7 px per metre of this leaf
    dx = ((X - c3) @ e1) * sc_; dy = ((X - c3) @ e2) * sc_
    sig = lam(cm, X) / (sc_ / SC)
    sp = sprite_eval(p, dx, dy, sig); sp['alpha'] = sp['alpha'] * ok
    if i == XZ:
        col = leaf_colour(p, sp, pool[ws] * 1.15, 0.0, 0.0, 1.0)
        dew_apply(col, p, dx, dy, 1.0)
        rtop = smoothstep(0.92, 1.0, sp['rn']) * np.clip((np.cos(sp['th']) * LK[0] + np.sin(sp['th']) * LK[1]) / math.hypot(LK[0], LK[1]), 0, 1) ** 2
        col += MOONC * (rtop * 0.16)[..., None]
    else:
        col = leaf_colour(p, sp, pool[ws], 0.0, 0.0, LITP[ws]); dew_apply(col, p, dx, dy, p['dew_lit'])
    a = sp['alpha'][..., None]
    hdr[ws] = hdr[ws] * (1 - a) + col * a; COVER[ws] = np.maximum(COVER[ws], a[..., 0])
    if i == XZ: hdr[ws] += emission(XZ, p, sp, dx, dy, S, np.zeros(a.shape[:2])) * a
_MOTE = np.random.default_rng(77)
GOLDM = [(_MOTE.uniform(0, 2 * np.pi), _MOTE.uniform(0.18, 0.95), _MOTE.uniform(0.9, 2.0), _MOTE.uniform(0.25, 0.7), _MOTE.random()) for _ in range(30)]
def bird_top(hdr, hdr0, cu, cm, t, k):
    """the kingfisher (final30_chars, F8m's light from the key light's direction) standing on 玄奘, its golden halo, the motes of its text settling"""
    import final30_pond as FP, final30_chars as FC
    pose, spread = FP.bird_pose(t)
    bs = cv2.GaussianBlur(hdr0, (0, 0), 4 * k); rm = cv2.GaussianBlur(hdr0, (0, 0), 6 * k).mean(-1) / 20.0
    lk_uw = nz(LK3[0] * _F3 - LK3[1] * _L3 + np.array([0, LK3[2], 0]))
    hdr, cov, win = FC.render_bird(cu, pose, dict(spread=spread, tv=FC.top_view(cu, pose)), FC.ENV['F8m'], hdr, bs, rm, NS=4, light_w=lk_uw)
    halo = np.clip(cv2.GaussianBlur(cov, (0, 0), 6 * k + 0.67) - cov * 0.9, 0, 1)
    hdr += hexlin('#FFC46B')[None, None] * (halo * 0.06)[..., None]
    cc = np.array([0.0, 0.0, LEAF_H])
    for a_, r0, sz, amp, u in GOLDM:
        q = cc + np.array([math.cos(a_), math.sin(a_), 0.0]) * r0 * LEAF_R
        p_, z = cm.proj(q[None])
        if z[0] <= 0.05: continue
        add_gauss(hdr, p_[0, 0], p_[0, 1], (sz * SC + 0.3) / SC * k, hexlin('#FFC46B'), amp)
        if u < 0.3: add_gauss(hdr, p_[0, 0], p_[0, 1], 6 * k, hexlin('#FFC46B'), 0.04)
    return hdr, cov
def fireflies_top(hdr, cm, t, k):
    """the air stretch's fireflies (one world), in F7's style; none right over 玄奘 (F7 kept 330 px clear)"""
    import final30_pond as FP
    f = FP.FFP; H0, Wd = hdr.shape[:2]; X0 = np.array([m8.UW_LEAF[0], 0.0, m8.UW_LEAF[1]])
    for j in range(FP.FF_N):
        p = np.array([X0[0] + f['xz'][j, 0] + 0.25 * math.sin(f['sp'][j] * t + f['ph'][j]), f['y'][j] + 0.08 * math.sin(1.3 * f['sp'][j] * t + 2 * f['ph'][j]),
                      X0[2] + f['xz'][j, 1] + 0.25 * math.cos(0.8 * f['sp'][j] * t + f['ph'][j])])
        q = m8pos(p)
        if math.hypot(q[0], q[1]) < 2.07: continue
        s_, z = cm.proj(q[None])
        if z[0] <= 0.5 or not (0 <= s_[0, 0] < Wd and 0 <= s_[0, 1] < H0): continue
        add_gauss(hdr, s_[0, 0], s_[0, 1], 1.4 * k, hexlin('#F6EC9A'), 1.4); add_gauss(hdr, s_[0, 0], s_[0, 1], 10 * k, hexlin('#E2D46A'), 0.06)

# ---------------------------------------------------------------- the post (F7's) and the words on the picture
def post_f7(hdr, k, grain, seed):
    hb = bloom(hdr, 0.6, sigmas=tuple(s_ / SC * k for s_ in (1.3, 4.0, 12.0, 30.0)), weights=(0.3, 0.16, 0.08, 0.03), thresh=0.06)
    disp = finish(hb, bg_top='#000000', bg_bot='#000000', vignette=0.33, grain=grain, seed=seed)
    return np.interp(disp, [0.0, 0.03, 0.06, 0.30, 0.60, 1.0], [0.0, 0.015, 0.055, 0.31, 0.63, 1.0]).astype(np.float32)
LABEL = {707: (0, 125), 57: (-150, -12), 296: (10, -100), 526: (-128, 8), 801: (128, -62)}      # F7's offsets from the pad (40 s px)
_lf = C40.proj(np.array([[1.7 * 0.96, -1.7 * 0.29, 0.78]]))[0][0]; _c0 = C40.proj(np.zeros((1, 3)))[0][0]
FLIP_OFF = (_lf[0] + 196 - _c0[0], _lf[1] + 14 - _c0[1])          # F7's 「玄奘」 label: by F7's lotus, i.e. this far from 玄奘 (40 s px)
REL_AT = {707: (0.5, 26), 57: (0.5, 26), 296: (0.5, 24), 801: (0.45, 30)}
_SPR = {}
def sprite(key, draw, w, h):
    """a word sprite (PIL RGBA, drawn centred on its canvas), cached: straight (not premultiplied) 8-bit like the PNG the GPU reads"""
    if key not in _SPR:
        from PIL import Image, ImageDraw
        img = Image.new('RGBA', (w, h), (0, 0, 0, 0)); box = draw(img, ImageDraw.Draw(img))
        _SPR[key] = (np.asarray(img).astype(np.float32) / 255.0, box)
    return _SPR[key]
def pill_spr(text, rgb, fs, bold=False):
    from frames3 import pill
    from core import SANS_B
    def dr_(img, dr): return pill(dr, 160, 40, text, rgb, 1.0, fs, 1.0, weight=SANS_B if bold else None, fill_a=185 if bold else 165)
    return sprite(('pill', text, rgb, fs, bold), dr_, 320, 80)
def flip_spr(rgb):
    from frames3 import flip_label
    return sprite(('flip', rgb), lambda img, dr: flip_label(img, 160, 80, '玄奘', '唐僧', rgb, 1.0), 320, 120)
def word_spr(text, rgb):
    from core import font, SANS_R
    def dr_(img, dr):
        fr = font(SANS_R, 18); tw = dr.textlength(text, font=fr)
        dr.rounded_rectangle((60 - tw / 2 - 6, 20 - 13, 60 + tw / 2 + 6, 20 + 13), radius=6, fill=(3, 10, 12, 170))
        dr.text((60, 20), text, font=fr, fill=rgb + (250,), anchor='mm'); return None
    return sprite(('word', text, rgb), dr_, 120, 40)
def put_spr(L, spr, x, y, a, sc_=1.0):
    """composite a sprite (its canvas centre at screen (x, y), scaled sc_) over the premultiplied layer L, opacity a: exact bilinear"""
    if a <= 0.004: return
    im, box = spr; h, w = im.shape[:2]; H, W = L.shape[:2]
    x0, x1 = max(0, int(math.floor(x - w * sc_ / 2)) - 1), min(W, int(math.ceil(x + w * sc_ / 2)) + 1)
    y0, y1 = max(0, int(math.floor(y - h * sc_ / 2)) - 1), min(H, int(math.ceil(y + h * sc_ / 2)) + 1)
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float64)
    u = (xx + 0.5 - x) / sc_ + w / 2 - 0.5; v = (yy + 0.5 - y) / sc_ + h / 2 - 0.5
    inside = ((u > -1) & (u < w) & (v > -1) & (v < h)).astype(np.float64)
    pm = im.copy(); pm[..., :3] *= pm[..., 3:4]                       # premultiply, then sample (no dark fringes)
    sm = bil(np.pad(pm, ((1, 1), (1, 1), (0, 0))), u + 1, v + 1) * inside[..., None] * a
    L[y0:y1, x0:x1] = L[y0:y1, x0:x1] * (1 - sm[..., 3:4]) + sm
def put_line(L, p0, p1, rgb, a, w=1.3):
    """an anti-aliased line (a leader) into the premultiplied layer"""
    H, W = L.shape[:2]; x0, x1 = max(0, int(min(p0[0], p1[0]) - 4)), min(W, int(max(p0[0], p1[0]) + 5)); y0, y1 = max(0, int(min(p0[1], p1[1]) - 4)), min(H, int(max(p0[1], p1[1]) + 5))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float64); px, py = xx + 0.5, yy + 0.5
    v = np.array(p1, float) - np.array(p0, float); L2 = max(float(v @ v), 1e-9)
    t_ = np.clip(((px - p0[0]) * v[0] + (py - p0[1]) * v[1]) / L2, 0, 1); d = np.hypot(px - p0[0] - v[0] * t_, py - p0[1] - v[1] * t_)
    al = np.clip(w / 2 + 0.5 - d, 0, 1) * a
    c = np.array(rgb, float) / 255.0
    L[y0:y1, x0:x1] = L[y0:y1, x0:x1] * (1 - al[..., None]) + np.concatenate([c[None, None] * al[..., None], al[..., None]], -1)
def put_dot(L, x, y, r, rgb, a):
    H, W = L.shape[:2]; x0, x1 = max(0, int(x - r - 2)), min(W, int(x + r + 3)); y0, y1 = max(0, int(y - r - 2)), min(H, int(y + r + 3))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float64); d = np.hypot(xx + 0.5 - x, yy + 0.5 - y)
    al = np.clip(r + 0.5 - d, 0, 1) * a; c = np.array(rgb, float) / 255.0
    L[y0:y1, x0:x1] = L[y0:y1, x0:x1] * (1 - al[..., None]) + np.concatenate([c[None, None] * al[..., None], al[..., None]], -1)
def leader_(L, box, cx, cy, R, rgb, a):
    """frames3.leader: from the pill's edge to its leaf's rim (0.92 R), a dot there"""
    bx, by = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    dx, dy = bx - cx, by - cy; dn = math.hypot(dx, dy)
    ex, ey = cx + dx / dn * (R * 0.92), cy + dy / dn * (R * 0.92)
    hw, hh = (box[2] - box[0]) / 2, (box[3] - box[1]) / 2
    t = min(hw / max(abs(dx), 1e-3), hh / max(abs(dy), 1e-3)); sx, sy = bx - dx * t, by - dy * t
    if math.hypot(sx - ex, sy - ey) > 6 and math.hypot(bx - cx, by - cy) > R: put_line(L, (sx, sy), (ex, ey), rgb, a * 150 / 255.0)
    put_dot(L, ex, ey, 3.2, rgb, a * 220 / 255.0)
GREYC = (150, 168, 174)
def labels_layer(cm, S, W, H):
    """F7's in-picture words (f7bend25_notes) as sprites at sub-pixel places: names (with leaders), 「唐僧」 -> 「玄奘」, relation words;
    each comes in with its beat.  Returns the premultiplied RGBA layer (at 1920-scale sizes; k scales the places)"""
    from frames3 import rgb_of
    k = W / 1920; t = S['t']; L = np.zeros((H, W, 4))
    def pc(i):
        q, z = cm.proj(np.array([[LS_[i], LL_[i], 0.0]])); return q[0], float(lam(cm, np.array([[LS_[i], LL_[i], 0.0]]))[0]) * rad(i)
    for i, (dx, dy) in LABEL.items():
        st = S['rel'].get(i)
        if st is None or st['go'] < 1: continue
        a0 = float(np.clip((t - (start_of(i) + TRAVEL)) / 0.25, 0, 1)); (x, y), R = pc(i); ec = rgb_of(ENT[KIND[i]])
        if REL[i].get('pruned'):
            f_ = st['pruned']; fs = 21; a = (1.0 - 0.45 * f_) * a0
            sa, sg = pill_spr(NAME[i], ec, fs), pill_spr(NAME[i], GREYC, fs)
            put_spr(L, sa, x + dx * k, y + dy * k, a * (1 - f_), k); put_spr(L, sg, x + dx * k, y + dy * k, a * f_, k)
            rgb = tuple(ec[q] * (1 - f_) + GREYC[q] * f_ for q in range(3))
        else:
            fs = 21 if i == 296 else 25; a = (0.62 if i == 296 else 1.0) * a0; rgb = ec
            sa = pill_spr(NAME[i], ec, fs); put_spr(L, sa, x + dx * k, y + dy * k, a, k)
        bw, bh = sa[1][2] - sa[1][0], sa[1][3] - sa[1][1]; bx, by = x + dx * k, y + dy * k
        leader_(L, (bx - bw * k / 2, by - bh * k / 2, bx + bw * k / 2, by + bh * k / 2), x, y, R, rgb, a)
    (cx_, cy_), xr = pc(XZ); ax_, ay_ = cx_ + FLIP_OFF[0] * k, cy_ + FLIP_OFF[1] * k
    a_in = float(smoothstep(36.15, 36.45, t)); P = rgb_of(ENT['P'])
    if a_in > 0.01:
        if t < T_FLIP[0]: put_spr(L, pill_spr('唐僧', P, 34), ax_, ay_, a_in, k)
        elif t < T_FLIP[1]:                                           # the flip: the old name folds up, the new one opens
            u = (t - T_FLIP[0]) / (T_FLIP[1] - T_FLIP[0])
            if u < 0.5: put_spr(L, pill_spr('唐僧', P, 34), ax_, ay_ - 10 * k * u, 1 - u, k * (1 - 0.6 * u))
            else: put_spr(L, pill_spr('玄奘', P, 34, bold=True), ax_, ay_, u, k * (0.7 + 0.3 * u))
        else:
            fl = flip_spr(P); put_spr(L, fl, ax_, ay_ - 20 * k, 1.0, k)           # its pill centre is 20 px under the canvas centre
            box = fl[1]; bx0 = ax_ + (box[0] - 160) * k; bym = ay_ + ((box[1] + box[3]) / 2 - 80) * k
            ang = math.atan2(bym - cy_, bx0 - cx_)
            put_line(L, (bx0, bym), (cx_ + math.cos(ang) * xr * 0.95, cy_ + math.sin(ang) * xr * 0.95), P, 130 / 255.0)
    for i, (t_, off) in REL_AT.items():
        st = S['rel'].get(i)
        if st is None or st['go'] < 1: continue
        (ax, ay) = cm.proj(np.array([[*TH[i][0], 0.0]]))[0][0]; (bx, by) = cm.proj(np.array([[*TH[i][1], 0.0]]))[0][0]
        L_ = math.hypot(bx - ax, by - ay); nx, ny = -(by - ay) / L_, (bx - ax) / L_
        x, y = ax + (bx - ax) * t_ + nx * off * k, ay + (by - ay) * t_ + ny * off * k
        a0 = float(np.clip((t - (start_of(i) + TRAVEL)) / 0.25, 0, 1))
        if REL[i].get('pruned'): f_ = st['pruned']; put_spr(L, word_spr(REL[i]['rel'], rgb_of(ENT['L'])), x, y, 0.9 * a0 * (1 - f_), k); put_spr(L, word_spr(REL[i]['rel'], GREYC), x, y, 0.6 * a0 * f_, k)
        else: put_spr(L, word_spr(REL[i]['rel'], rgb_of(ENT['L'])), x, y, (0.6 if i == 296 else 0.95) * a0, k)
    st = S['rel'].get(526)
    if st is not None and st['go'] >= 1:
        (x, y), R = pc(526); a0 = float(np.clip((t - (start_of(526) + TRAVEL)) / 0.25, 0, 1)); f_ = st['pruned']
        put_spr(L, word_spr(REL[526]['rel'], rgb_of(ENT['P'])), x - 4 * k, y + R + 20 * k, 0.9 * a0 * (1 - f_), k)
        put_spr(L, word_spr(REL[526]['rel'], GREYC), x - 4 * k, y + R + 20 * k, 0.6 * a0 * f_, k)
    return L
def start_of(i): return HOPS.get(i, T_HOP2 if i == 296 else PRUNE.get(i, 0.0))
def labels(disp, cm, S):
    """the word layer over the display image: a soft glow (core.add_glow_layer: sigma 7 px, 0.45, screen) then over"""
    H, W = disp.shape[:2]; L = labels_layer(cm, S, W, H)
    g = cv2.GaussianBlur(L[..., :3].astype(np.float32), (0, 0), 7 * W / 1920)
    pic = 1 - (1 - disp) * (1 - np.clip(g * 0.45, 0, 1))
    return (pic * (1 - L[..., 3:4]) + L[..., :3]).astype(np.float32)

# ---------------------------------------------------------------- the frame: 8 sub-frames, F7's post, the words; 44.0–45.5 s crossfaded into the air stretch
MB_N = 8
def ref(t, ss=1.0, verbose=True, tag='', sub=MB_N):
    t0 = time.time(); os.makedirs(OUTD, exist_ok=True); k = ss; w7 = wF7(t)
    out = {}
    if w7 > 0:
        acc = None
        for tk in FU.sub_times(t, sub):
            h, cov, cm, S = frame_f7(tk, ss)
            acc = h if acc is None else acc + h
        h7 = acc / max(sub, 1); cm = CamM(cam_uw(t, int(1920 * ss), int(1080 * ss))); S = beats(t)
        for grain, suf in ((0.012, ''), (0.0, '_nograin')):
            out[suf] = labels(post_f7(h7, k, grain, int(round(t * 60))), cm, S)
    if w7 < 1:
        import final30_pond as FP
        FP.ref(t, ss, verbose=False, tag='_top', sub=sub)
        for suf in ('', '_nograin'):
            d8 = cv2.imread(os.path.join(FP.OUTD, 'p_%06.3f_top%s.png' % (t, suf)))[..., ::-1].astype(np.float32) / 255
            out[suf] = d8 if suf not in out else out[suf] * w7 + d8 * (1 - w7)
    for suf, d in out.items(): save(d, os.path.join(OUTD, 't_%06.3f%s%s.png' % (t, tag, suf)))
    if verbose: print('%.3f done (w F7 %.2f, %d sub-frames) %.1fs' % (t, w7, sub, time.time() - t0), flush=True)


# ---------------------------------------------------------------- export for the GPU (r30 续 11): public/ch2final/top/
PUB = os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2final', 'top')
ROW_HZ = 1920
ROW_T0 = 35.3                                          # r30 续 17: rows from final30_cloud.XF_T[0] (the crossfade into this stretch)
JSON_ONLY = False
def save_bin(name, arr, dtype='f32'):
    import gzip
    a = np.ascontiguousarray(np.asarray(arr).astype({'f16': np.float16, 'f32': np.float32}[dtype]))
    if not JSON_ONLY:
        with gzip.open(os.path.join(PUB, name + '.bin.gz'), 'wb', compresslevel=6) as f: f.write(a.tobytes())
    return dict(name=name, w=int(a.shape[1]) if a.ndim > 1 else int(a.shape[0]), h=int(a.shape[0]) if a.ndim > 1 else 1,
                c=1 if a.ndim <= 2 else int(a.shape[2]), dtype=dtype)
def row_top(t):
    """one sub-frame row: the lens in m8 (O f r u F) and uw (pos f r u), 玄奘's leaf (centre, normal; m8), the bird (uw P, R, MU, spread)"""
    import final30_pond as FP
    cu = cam_uw(t); cm = CamM(cu); cc, nn = FP.xz_at(t); pose, spread = FP.bird_pose(t)
    return [*cm.O, *cm.f, *cm.r, *cm.u, cm.F, *cu.pos, *cu.f, *cu.r, *cu.u, *m8pos(cc), *nz(m8dir(nn)), *pose.P, *np.asarray(pose.R).reshape(-1), pose.MU, spread]
def sprite_row(p):
    """a sprite's numbers: R S k ta tilt ph0..3 nv vph curl cup lip base(3) dew_lit"""
    return [p['R'], p['S'], p['k'], p['ta'], p['tilt'], *p['ph'][:4], p['nv'], p['vph'], p['curl'], p['cup'], p['lip'], *p['base'], p.get('dew_lit', 0.0)]
def cmd_export_top():
    os.makedirs(PUB, exist_ok=True); t0 = time.time()
    # rows
    i0, i1 = int(round(ROW_T0 * ROW_HZ)) - 8, int(round(T1 * ROW_HZ)) + 8          # r30 续 17: from the cloud sea's crossfade (35.3 s)
    rows = np.array([row_top(i / ROW_HZ) for i in range(i0, i1 + 1)], np.float64)
    # sprites: the pads in view (F7 order: ordinary first, then the entities), young pads, the forest, 玄奘's
    order = [l_['idx'] for l_ in SURF['float'] if l_['idx'] != XZ and l_['idx'] in TOP_PADS]
    order = [i for i in order if not ENTF[i]] + [i for i in order if ENTF[i]]
    tiles, sprites, dews = [], [], []
    def add_sprite(p, kind, c, extra):
        dews.append([d_ for d_ in p['dew']]); tiles.append(p['tile'])
        sprites.append([*sprite_row(p), kind, *c, *extra, len(tiles) - 1])
    for i in order:
        p = leaf_look(i); cp = TH[i][1] if i in REL else np.zeros(2)
        kind = 1 if i in REL else (2 if ENTF[i] else 0)
        add_sprite(p, kind, [LS_[i], LL_[i], 0.0], [i, *cp, rad(i)])
    n_float = len(sprites)
    for c, p in YOUNG: add_sprite(p, 3, [c[0], c[1], 0.0], [p['bright'], 0, 0, 0])
    n_young = len(sprites) - n_float
    forest = sorted([s_ for s_ in SURF['stand'] if s_['kind'] != 'x'], key=lambda s_: s_['h'])
    fr = []
    for s_ in forest:
        c3 = m8pos(np.array([s_['x'], YS + s_['h'], s_['z']]))
        if math.hypot(c3[0], c3[1]) > 30: continue
        add_sprite(leaf_look(s_['idx']), 4, list(c3), [*nz(m8dir(np.asarray(s_['n'], float))), s_['R']]); fr.append(s_['idx'])
    n_forest = len(sprites) - n_float - n_young
    add_sprite(xz_look(), 5, [0.0, 0.0, LEAF_H], [LEAF_R, 0, 0, 0])
    nd = np.cumsum([0] + [len(d_) for d_ in dews])
    dew = np.array([q for d_ in dews for q in d_] or [[0, 0, 0]], np.float64)
    atlas = np.zeros((128 * ((len(tiles) + 15) // 16), 128 * 16), np.float32)
    for k_, tl in enumerate(tiles): atlas[(k_ // 16) * 128:(k_ // 16 + 1) * 128, (k_ % 16) * 128:(k_ % 16 + 1) * 128] = tl
    # the lotus cards: the hero's opening (0.30 .. 1.00), 莫贺延碛's (0 .. 0.85), the other flowers; shadow outlines
    cards, ctex = [], []
    def card_tex(name, key, R, rng0, f, extra_blur=None):
        c, a_, e0, e1 = _bloom_tex(key, R, rng0, f, 0.0)
        out = dict(name=name, S=int(a_.shape[0]), f=float(f))
        ctex.append(save_bin(name + '_ca', np.concatenate([c, a_[..., None]], -1), 'f16'))
        ctex.append(save_bin(name + '_e0', e0, 'f16')); ctex.append(save_bin(name + '_e1', e1, 'f16'))
        if extra_blur: ctex.append(save_bin(name + '_sh', cv2.GaussianBlur(a_, (0, 0), extra_blur), 'f16'))
        return out
    hero = [card_tex('hero%02d' % j, 'hero', 75 * SC, RNG_HERO, float(f)) for j, f in enumerate(F_STEPS) if f >= 0.25]
    b707 = [card_tex('b707_%02d' % j, '707', 0.17 * kss(0.3), RNG_707, float(f), 4 * SC + 1) for j, f in enumerate(F_STEPS) if f <= 0.90]
    hero_card(dict(lotus=1.0, pod=0.55)); ctex.append(save_bin('hero_ak', _LOT['ak'], 'f16')); ctex.append(save_bin('hero_ab', _LOT['ab'], 'f16'))
    fl = []
    for j, top in enumerate(SURF['flowers'][1:], 1):
        if SURF['fkind'][j] == 'mhyq': continue
        c3 = m8pos(np.asarray(top, float)); bud = (j % 3 == 1); Rm = 0.07 if bud else 0.17
        fl.append(dict(c=c3.tolist(), Rm=Rm, kpm=kss(c3[2]), **card_tex('fl%02d' % j, ('bud' if bud else 'pale') + str(j), Rm * kss(c3[2]), np.random.default_rng(700 + j), 0.3 if bud else 0.85)))
    # under the water: the hall's stems (their underwater parts, 26 points), the shafts, the motes, the 藕 under the spot
    stems = []
    for st in hall()['stems']:
        P = m8pos(st['P']); under = P[:, 2] < -0.03
        if under.sum() < 2: continue
        P = P[under]; u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; ts = np.linspace(0, u[-1], 26)
        stems.append(np.stack([np.interp(ts, u, P[:, c]) for c in range(3)], -1).reshape(-1).tolist())
    shafts = [[*w2sl3(r_[0:3]), *w2sl3(r_[3:6]), r_[6] * U_, r_[7] * (2.4 if j == 0 else 0.6), r_[7]] for j, r_ in enumerate(S8['shafts'])]
    ou = [dict(col=col.tolist(), secs=[dict(pts=pts.tolist(), hw=float(hw)) for pts, hw in secs]) for secs, col in ou_list()]
    # the net: lit threads (child, parent rims), the rest near 玄奘
    net = []
    lit = set([XZ]) | set(REL)
    for a_, b_ in EDGES:
        if {a_, b_} & lit and (a_ in REL and REL[a_]['par'] == b_ or b_ in REL and REL[b_]['par'] == a_): continue
        if np.hypot(*cen(a_)) > 40 and np.hypot(*cen(b_)) > 40: continue
        net.append([*rim_pt(a_, cen(b_)), *rim_pt(b_, cen(a_))])
    casters_ = [[*c, R, ak, ab, sk, sb] for c, R, ak, ab, sk, sb in casters(40.0)]
    tex = [save_bin('rows', rows.astype(np.float32)), save_bin('atlas', atlas, 'f16'), save_bin('n1', N1T), save_bin('n3', N3T), save_bin('silt', SILT),
           save_bin('mist', MISTT), save_bin('cau', CAU), save_bin('glb', GLB, 'f16'), save_bin('glk', GLK, 'f16'),
           save_bin('sprites', np.array(sprites, np.float64)), save_bin('dew', dew)] + ctex
    J = dict(tex=tex, T0=T0, T1=T1, TX0=TX0, TX1=TX1, row_hz=ROW_HZ, row_i0=i0, row_w=int(rows.shape[1]), mb=dict(n=MB_N, shutter=FU.MB_SHUTTER),
             n_float=n_float, n_young=n_young, n_forest=n_forest, sprite_w=len(sprites[0]), dew_off=nd.tolist(),
             hero=hero, b707=b707, F_STEPS=F_STEPS.tolist(), lot=LOT_M8.tolist(), lot_kpm=kss(LOT_M8[2]), b707_c=bloom707_pos().tolist(), b707_kpm=kss(0.3), flowers=fl,
             stems=stems, shafts=shafts, motes=MOTES.tolist(), mote_u=MOTE_U.tolist(), ou=ou, net=net, casters=casters_,
             young=[[c[0], c[1]] for c, p_ in YOUNG], duck=DUCK.tolist(), petals=[list(q) for q in PETALS],
             rel={str(c_): dict(par=r_['par'], I=r_['I'], front=r_['front'], pruned=bool(r_.get('pruned')), th=[*TH[c_][0], *TH[c_][1]], kind=KIND[c_],
                                rel=r_['rel'], name=NAME[c_], cen=cen(c_).tolist(), rad=rad(c_)) for c_, r_ in REL.items()},
             xz=dict(cen=[0.0, 0.0], rad=LEAF_R, name=NAME[XZ]),
             beats=dict(T_LAND=T_LAND, T_LOTUS=T_LOTUS, T_POD=T_POD, T_FLIP=T_FLIP, HOPS={str(k_): v for k_, v in HOPS.items()}, T_BLOOM=T_BLOOM, T_HOP2=T_HOP2,
                        PRUNE={str(k_): v for k_, v in PRUNE.items()}, TRAVEL=TRAVEL, FILL=FILL),
             consts=dict(K40=K40, SC=SC, EX40=EX40.tolist(), EY40=EY40.tolist(), LK=LK.tolist(), LB=LB.tolist(), HK=HK.tolist(), HB=HB.tolist(),
                         LK3=LK3.tolist(), LB3=LB3.tolist(), C40=dict(O=C40.O.tolist(), f=C40.f.tolist(), r=C40.r.tolist(), u=C40.u.tolist(), F=C40.F),
                         DEPTH=DEPTH, NW=NW, SIG=SIG, A_AMB=A_AMB, A_KEY=A_KEY, A_BEAM=A_BEAM, HZ=HZ.tolist(), WBC=WBC.tolist(), CT=CT, LEAF_H=LEAF_H, LEAF_R=LEAF_R,
                         FACE=FACE_SL.tolist(), FACE_KQ40=FACE_KQ40, FLIP_OFF=list(FLIP_OFF), KSS0=kss(0.0),
                         LK_UW=nz(LK3[0] * _F3 - LK3[1] * _L3 + np.array([0, LK3[2], 0])).tolist(), F3=_F3.tolist(), L3=_L3.tolist(), UWL=_UWL.tolist(),
                         cols={h: hexlin(h).tolist() for h in ('#2A2418', '#DFF8FF', '#16302A', '#BFD6FF', '#D8F2FF', '#9FE3F0', '#A8F0FF', '#7FD8E8', '#466E77', '#5F917C',
                                                               '#9DB596', '#9FE8C8', '#5E8F3A', '#E7B5C2', '#FFB3CF', '#FFC860', '#FFD27A', '#FFC46B', '#F6EC9A', '#E2D46A',
                                                               '#D8FFB0', '#DCEBFF', '#CFDDF2', ENT['P'], ENT['L'], GREY)},
                         ENT=ENT, GREY=GREY),
             label=dict(LABEL={str(k_): v for k_, v in LABEL.items()}, REL_AT={str(k_): v for k_, v in REL_AT.items()},
                        order=list(LABEL), rel_order=list(REL_AT)),
             goldm=[list(map(float, q)) for q in GOLDM], dew_max=int(max(len(d_) for d_ in dews)))
    json.dump(J, open(os.path.join(PUB, 'top.json'), 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
    # the word sprites (PNG, straight alpha) and their boxes
    from frames3 import rgb_of
    from PIL import Image
    spr = {}
    def keep(name, sp):
        Image.fromarray((np.clip(sp[0], 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(PUB, name + '.png')); spr[name] = dict(box=sp[1], w=sp[0].shape[1], h=sp[0].shape[0])
    for c_ in LABEL:
        ec = rgb_of(ENT[KIND[c_]]); fs = 21 if (c_ == 296 or REL[c_].get('pruned')) else 25
        keep('pill_%d' % c_, pill_spr(NAME[c_], ec, fs))
        if REL[c_].get('pruned'): keep('pill_%d_g' % c_, pill_spr(NAME[c_], GREYC, fs))
    P_ = rgb_of(ENT['P'])
    keep('pill_ts', pill_spr('唐僧', P_, 34)); keep('pill_xz', pill_spr('玄奘', P_, 34, bold=True)); keep('flip', flip_spr(P_))
    for c_ in list(REL_AT) + [526]:
        keep('word_%d' % c_, word_spr(REL[c_]['rel'], rgb_of(ENT['P'] if c_ == 526 else ENT['L'])))
        if REL[c_].get('pruned'): keep('word_%d_g' % c_, word_spr(REL[c_]['rel'], GREYC))
    json.dump(dict(sprites=spr, GREYC=GREYC, P=P_, L=rgb_of(ENT['L']), ents={str(c_): rgb_of(ENT[KIND[c_]]) for c_ in REL}),
              open(os.path.join(PUB, 'labels.json'), 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
    tot = sum(os.path.getsize(os.path.join(PUB, f_)) for f_ in os.listdir(PUB))
    print('top export %.1fs: %d pads, %d young, %d forest, %d tiles, %d stems; top/ %.1f MB' % (time.time() - t0, n_float, n_young, n_forest, len(tiles), len(stems), tot / 1e6))

if __name__ == '__main__':
    a = sys.argv[1:]
    ss = float(a[a.index('--ss') + 1]) if '--ss' in a else 1.0
    sub = int(a[a.index('--sub') + 1]) if '--sub' in a else MB_N
    skip = {a.index(f) + 1 for f in ('--ss', '--sub') if f in a}
    ts = [float(x) for j, x in enumerate(a[1:], 1) if j not in skip and not x.startswith('--') and re.match(r'^-?[0-9.]+$', x)]
    if a and a[0] == 'ref':
        for t in ts: ref(t, ss, sub=sub)
    elif a and a[0] == 'export':
        if 'json' in a: JSON_ONLY = True                             # python final30_top.py export json: top.json (+ labels) only
        cmd_export_top()
    elif a and a[0] == 'stage':                                     # python final30_top.py stage 40.0 water [--ss 0.5]: the hdr after a stage (npy)
        h, _, _, _ = frame_f7(ts[0], ss, stop=a[2]); os.makedirs(OUTD, exist_ok=True)
        np.save(os.path.join(OUTD, 'stage_%06.3f_%s.npy' % (ts[0], a[2])), h.astype(np.float32)); print('stage', a[2], h.shape)
    elif a and a[0] == 'seq':                                       # a preview: frames t0..t1 at fps -> out30/top/seq/f_%04d.png
        t0_, t1_, fps = ts[0], ts[1], ts[2] if len(ts) > 2 else 30.0
        d_ = os.path.join(OUTD, 'seq'); os.makedirs(d_, exist_ok=True)
        for j, t in enumerate(np.arange(t0_, t1_ + 1e-9, 1.0 / fps)):
            h, cov, cm, S = frame_f7(float(t), ss)
            save(labels(post_f7(h, ss, 0.012, j), cm, S), os.path.join(d_, 'f_%04d.png' % j))
            if j % 30 == 0: print('seq %.2f' % t, flush=True)
