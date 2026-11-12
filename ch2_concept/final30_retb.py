#!/usr/bin/env python3
"""
第 30 轮（续 21）· 回程 B ② 59.3–60.6 s：出水以后头顶的天、云井口、喉部——F9 的天（return24.sky_layer 第 28 轮版）做成 3D。
Python 标准答案；GPU 照它逐像素搬（retframe.ts 的 earth 段）。用户定的：回程 B 三处全照建议（2026-11-10）。
镜头、珠照预演（ret.json earth：u = 0.39 m，60 Hz，位置线性、朝向 slerp）：一路正仰冲向云井口，珠钉在画面正中（88 px）。
  - 云底：925 u 高的平面（预演的 deck）。F9 的式子在光线和平面的交点上算，换成 F9 的米（59.2 s 镜头的屏幕轴：井口在 (19.4, 92.8) m，
    F9 是 (19.4, 92.7)）；井口按到光柱轴的垂直距离（喉部是顺着光柱的斜圆柱），口沿软一个像素；近了（最后 300 → 60 m）加一层 36 m 的细起伏
  - 喉部：顺着光柱、半径 = 口沿最大半径的圆柱，夹在云底和云顶（高 170 m，预演）之间；F9 的紫墙（越往上越亮），纹理贴在墙上（绕轴一圈
    整数个周期，没有接缝）；出了顶是 F9 的星云（按方向）
  - 夜空照 F9（深蓝、月亮的光晕、地平线的亮边）；星按方向撒：夜空 700 颗（F9 的亮度、颜色），光柱四周 40° 里 6000 颗（口里的星云，
    F9 的密度）；被云底、墙挡住的地方没有
  - 金丝：从珠到 #02 / #07（预演 world28 的 starA：水下的方向折射到空气里），回程 C 的画法；两颗星是回程 C 的 F10 星
  - 珠：回程 C 的图（R = 88 px，F9 / F10 的画法），「莫贺延碛」59.2–59.35 s 亮起来（预演：没字、有字两张图按 sstep 混）
  - 收尾、快门同回程 C：return24.finish（发光层半尺寸），180°、8 个子帧
用法（ch2_concept/ 里）：python final30_retb.py ref 59.5 60.1   -> out30/retb/b_59.500.png（+ _nograin）
                         python final30_retb.py ref1 59.5          （一个子帧，快看）
                         python final30_retb.py stage 59.5         -> out30/retb/stage_59.500_{sky,stars,all}.npy（一个子帧，和 GPU 逐段比）
                         python final30_retb.py export             -> harness-rag-opening/public/ch2final/ret/（retb.json + 几张 fbm 图）
"""
import json, math, os, sys, time

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import final30_ret as RC  # noqa: E402  (the bead sprite, the F10 star, blobs, the finish, the shutter)
from core import Cam, add_gauss, smoothstep  # noqa: E402
from clouds import fbm_tile  # noqa: E402

f32 = np.float32
W, H = RC.W, RC.H
CX, CY = RC.CX, RC.CY
L_ = RC.L_
OUT = os.path.join(HERE, 'out30', 'retb')
E = RC.SCN['earth']; DK = E['deck']; MU = 0.39
T0B, T1B = 59.28, float(RC.m28.TCL)                    # this leg: out of the water (the lens is above it from 59.273 s; the crossing, step ①, covers it) to the cut
HC = np.array(DK['hc'], np.float64); BEAM = np.array(DK['beam'], np.float64); BEAM /= np.linalg.norm(BEAM)
CEIL = float(DK['ceil'])
TH_Y = 170.0 / MU * float(BEAM[1])                       # the throat: from the cloud base up to the cloud top (the previz's 170 m along the beam)
def ss(a, b, x): return smoothstep(f32(a), f32(b), x)

# ---------------------------------------------------------------- the previz's rows (ret.json earth: 60 Hz from 57.0 s)
def qb(q):
    q = np.asarray(q, np.float64); q = q / np.linalg.norm(q); x, y, z, w = q
    m = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    return m[:, 0], m[:, 1], -m[:, 2]
def slerp(q0, q1, a):
    q0, q1 = np.asarray(q0, np.float64), np.asarray(q1, np.float64); d = float(q0 @ q1)
    if d < 0: q1 = -q1; d = -d
    if d > 0.9995: q = q0 + a * (q1 - q0); return q / np.linalg.norm(q)
    th = math.acos(d); return (math.sin((1 - a) * th) * q0 + math.sin(a * th) * q1) / math.sin(th)
def _row(rows, t):
    f = (t - E['t0']) * 60.0; i0 = int(math.floor(f)); i0 = min(max(i0, 0), len(rows) - 2); w = min(max(f - i0, 0.0), 1.0)
    return np.asarray(rows[i0], np.float64), np.asarray(rows[i0 + 1], np.float64), w
def cam_at(t, w=W, h=H):
    a, b, wt = _row(E['cam'], t)
    c = Cam.__new__(Cam)
    c.pos = a[:3] * (1 - wt) + b[:3] * wt
    r, u, f = qb(slerp(a[3:7], b[3:7], wt))
    c.r, c.u, c.f = (v / np.linalg.norm(v) for v in (r, u, f))
    c.W, c.H = w, h; c.F = (h / 2) / math.tan(math.radians(a[7]) / 2)
    return c
_C59 = cam_at(59.2)
P59, R59, U59 = _C59.pos.copy(), _C59.r.copy(), _C59.u.copy()      # F9's frame: the lens looks straight up, screen x right, y up
UP = np.array([0.0, 1.0, 0.0])
def f9_dir(za, az):
    za, az = math.radians(za), math.radians(az); return math.cos(za) * UP + math.sin(za) * (math.cos(az) * R59 + math.sin(az) * U59)
MOON_D = f9_dir(75.0, 277.0)                                       # F9's moon (below the frame all along)
AMR = math.radians(277.0)
_BU = R59 - (R59 @ BEAM) * BEAM; _BU /= np.linalg.norm(_BU); _BV = np.cross(BEAM, _BU)   # axes round the beam (the wall's texture)
def star_dirs_air():
    """#02 / #07 in the air: world28's starA (the previz's under-water directions, refracted out with n = 1.2)"""
    S8 = json.load(open(os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2previz', 'scene.json'), encoding='utf-8'))['seg8']
    out = []
    for s in S8['stars']:
        d = np.asarray(s, np.float64); d /= np.linalg.norm(d); h = math.hypot(d[0], d[2]); e = math.acos(min(1.0, S8['neff'] * h))
        out.append(np.array([d[0] / h * math.cos(e), math.sin(e), d[2] / h * math.cos(e)]))
    return out
STAR_A = star_dirs_air()

# ---------------------------------------------------------------- F9's samplers: fbm tiles (exact bilinear, wrap; texel centres at integers) and ang_noise
F9_RM, F9_RD = 89.7, 269.0                                        # m: the mouth's radius, the cloud base round it
RT = DK['r_hole'] * 1.035                                         # u: the throat (the rim's widest)
TILES = dict(big=(512, 4.0, 21, 320.0), det=(512, 3.7, 22, 140.0), gas=(512, 3.2, 23, 260.0), gas2=(512, 3.2, 24, 110.0), fine=(512, 3.4, 25, 36.0))
_T = {}
def tile(name):
    if name not in _T:
        N, beta, seed, per = TILES[name]; t = fbm_tile(N, beta, seed).astype(np.float32); _T[name] = t
        if name == 'big':
            gy, gx = np.gradient(t); _T['big_gx'] = (gx * (N / per)).astype(np.float32); _T['big_gy'] = (gy * (N / per)).astype(np.float32)
    return _T[name]
def bilw(T, u, v):
    N0, N1 = T.shape[:2]
    x0 = np.floor(u); y0 = np.floor(v); fx = u - x0; fy = v - y0
    ix = x0.astype(np.int64) % N1; iy = y0.astype(np.int64) % N0; ix1 = (ix + 1) % N1; iy1 = (iy + 1) % N0
    a, b, c, d = T[iy, ix], T[iy, ix1], T[iy1, ix], T[iy1, ix1]
    return (a * (f32(1) - fx) + b * fx) * (f32(1) - fy) + (c * (f32(1) - fx) + d * fx) * fy
def ts(name, x, y, which=None):
    N, _, _, per = TILES[name]; T = tile(name) if which is None else (tile(name), _T[which])[1]
    return bilw(T, x / f32(per) * f32(N), y / f32(per) * f32(N))
def ang_coef(seed, kmin=3, kmax=10, beta=1.2):
    r = np.random.default_rng(seed)
    ks = np.arange(kmin, kmax + 1); amps = ks ** (-beta) * r.uniform(0.6, 1.0, len(ks)); ph = r.uniform(0, 2 * np.pi, len(ks))
    return ks.astype(np.float64), amps, ph, float(amps.sum() * 0.6)
ANG = dict(nh=ang_coef(5, 3, 11), nc=ang_coef(6, 2, 7), ne=ang_coef(8, 6, 24, 0.7))
def ang(name, a):
    ks, amps, ph, nrm_ = ANG[name]; acc = np.zeros_like(a, dtype=np.float32)
    for k, am, p in zip(ks, amps, ph): acc = acc + f32(am / nrm_) * np.sin(f32(k) * a + f32(p))
    return acc
# the wall's texture coordinates: once round the throat = whole periods of each tile (no seam)
WALL_UB, WALL_UD = 6 * 320.0 / (2 * math.pi), 12 * 140.0 / (2 * math.pi)
WALL_K, NEB_K = 1.6, 1.4                                           # the mouth at 59.35 s: L* 47.1 (F9 48.1, the film's window at 59.2 s 49.3)

# ---------------------------------------------------------------- 1. the sky: cloud base, the mouth, the throat, the nebula, the night (F9)
def sky(cam):
    """-> hdr (H, W, 3), star visibility (H, W)"""
    Wd, Hd = cam.W, cam.H
    ys, xs = np.mgrid[0:Hd, 0:Wd].astype(np.float32)
    F = f32(cam.F); fv_, rv_, uv_ = (v.astype(np.float32) for v in (cam.f, cam.r, cam.u))
    dx = (xs + f32(0.5) - f32(Wd / 2)) / F; dy = -(ys + f32(0.5) - f32(Hd / 2)) / F
    d = fv_ + dx[..., None] * rv_ + dy[..., None] * uv_; d = d / np.sqrt((d * d).sum(-1, keepdims=True))
    R9, U9 = R59.astype(np.float32), U59.astype(np.float32)
    dyc = d[..., 1]
    za = np.arctan2(np.sqrt(np.maximum(f32(1) - dyc * dyc, f32(0))), dyc); zad = za * f32(180 / math.pi)
    azF = np.arctan2(d @ U9, d @ R9)
    nearm = (np.cos(azF - f32(AMR)) * f32(0.5) + f32(0.5)) ** 3
    cm = np.clip(d @ MOON_D.astype(np.float32), -1, 1); gam = np.arctan2(np.sqrt(np.maximum(f32(1) - cm * cm, f32(0))), cm) * f32(180 / math.pi)
    clear = L_((30, 38, 82)) * (f32(0.8) + f32(0.6) * ss(72, 90, zad))[..., None] + L_((210, 210, 228)) * (f32(0.22) * np.exp(-gam / f32(8.0)) + f32(0.05) * np.exp(-gam / f32(26.0)))[..., None] \
        + L_((120, 150, 205)) * (f32(0.10) * ss(78, 88.5, zad) * (f32(0.6) + f32(0.4) * nearm))[..., None]
    # ---- the cloud base (only from below it)
    below = cam.pos[1] < CEIL
    sd = np.where(dyc > f32(1e-5), f32(CEIL - cam.pos[1]) / np.maximum(dyc, f32(1e-5)), f32(0))
    hit = (dyc > f32(1e-5)) & below
    sd = np.where(hit, sd, f32(0))
    P5 = (cam.pos - P59).astype(np.float32); PH = (cam.pos - HC).astype(np.float32); B = BEAM.astype(np.float32)
    rel = P5 + d * sd[..., None]
    Px = (rel @ R9) * f32(MU); Py = (rel @ U9) * f32(MU)
    vH = PH + d * sd[..., None]
    al = vH @ B; perp = vH - al[..., None] * B
    dm = np.sqrt((perp * perp).sum(-1)) * f32(MU)
    am_ = np.arctan2(vH @ U9, vH @ R9)
    rim_r = f32(F9_RM) * (f32(1) + f32(0.035) * ang('nh', am_))
    out_r = f32(F9_RD) * (f32(0.80) + f32(0.26) * np.clip(f32(0.5) + f32(0.5) * ang('nc', am_), 0, 1) + f32(0.07) * ang('ne', am_))
    bx, by = Px * f32(0.8), Py * f32(0.8)
    bv = ts('big', bx, by); bgx = ts('big', bx, by, 'big_gx'); bgy = ts('big', bx, by, 'big_gy'); dv = ts('det', bx, by); fn = ts('fine', Px, Py)
    near = ss(300.0, 60.0, sd * f32(MU))
    v = np.clip(f32(0.5) + f32(0.34) * bv + f32(0.10) * near * fn, 0, 1)
    billow = f32(1) - np.clip(np.abs(dv + f32(0.5) * near * fn), 0, 1.5) / f32(1.5)
    side = np.clip((bgx * f32(math.cos(AMR)) + bgy * f32(math.sin(AMR))) * f32(25.0), -1, 1)
    thr = f32(-0.25) + f32(1.25) * ss(out_r - f32(85), out_r + f32(10), dm)
    pond = np.exp(-(np.sqrt(Px * Px + Py * Py) / f32(170.0)) ** 2)
    moonside = ss(out_r - f32(90), out_r, dm)
    cov = ss(thr - f32(0.10), thr + f32(0.10), v); gapedge = np.exp(-((v - thr) / f32(0.12)) ** 2)
    bright = (f32(0.35) + f32(0.30) * v + f32(0.12) * side * v) * (f32(1) - f32(0.30) * gapedge) * (f32(0.82) + f32(0.25) * billow) * (f32(1) - f32(0.45) * ss(out_r - f32(150), out_r, dm))
    cloud = L_((92, 100, 148)) * bright[..., None] + L_((205, 212, 232)) * (f32(0.06) * nearm * moonside * (f32(0.5) + f32(0.5) * billow))[..., None]
    cloud = cloud + L_((58, 150, 160)) * (f32(0.20) * pond * (f32(0.6) + f32(0.4) * v))[..., None]
    cloud = cloud + L_((190, 140, 240)) * (f32(0.10) * np.exp(-((dm - rim_r) / f32(22.0)) ** 2) * (f32(0.7) + f32(0.3) * billow))[..., None]
    din = f32(1) - ss(out_r, out_r + f32(40.0), dm)
    v2 = np.clip(f32(0.5) + f32(0.34) * ts('big', Px * f32(1.7) + f32(410.0), Py * f32(1.7) - f32(230.0)), 0, 1)
    thr2 = f32(0.72) + f32(0.45) * ss(out_r, f32(2.0) * out_r, dm)
    cov = (cov * din + ss(thr2 - f32(0.07), thr2 + f32(0.07), v2) * (f32(1) - din) * f32(0.70)) * hit
    ew = np.maximum(f32(1.5), f32(1.2) * sd * f32(MU) / F)                       # the rim: soft over a pixel (at least 1.5 m)
    mw = np.where(hit, ss(0.0, 1.0, (rim_r + ew - dm) / (f32(2) * ew)), f32(0)) if below else np.ones_like(dm)
    # ---- the throat: from the rim crossing (or the lens, once above the base) to the wall of the slanted cylinder, or out of its top
    O = (P5 + d * sd[..., None]) if below else np.broadcast_to(P5, d.shape)
    OH = O + (P59 - HC).astype(np.float32)                                        # (O - HC)
    wp = OH - (OH @ B)[..., None] * B; dp = d - (d @ B)[..., None] * B
    qa = (dp * dp).sum(-1); qbb = f32(2) * (wp * dp).sum(-1); qc = (wp * wp).sum(-1) - f32(RT * RT)
    s2 = (-qbb + np.sqrt(np.maximum(qbb * qbb - f32(4) * qa * qc, f32(0)))) / (f32(2) * np.maximum(qa, f32(1e-9)))
    Q = OH + d * s2[..., None]                                                     # (Q - HC)
    hy = Q[..., 1] + f32(HC[1] - CEIL)                                             # height above the cloud base
    wall = hy < f32(TH_Y)
    fw = np.clip(f32(1) - hy / f32(TH_Y), 0, 1)
    phi = np.arctan2(Q @ _BV.astype(np.float32), Q @ _BU.astype(np.float32)); hq = Q @ B
    wv = ts('big', phi * f32(WALL_UB), hq * f32(MU * 0.6)); wd = ts('det', phi * f32(WALL_UD), hq * f32(MU * 1.2))      # (GPU: uMU06, uMU12)
    wbill = f32(1) - np.clip(np.abs(wd), 0, 1.5) / f32(1.5)
    wall_col = L_((200, 140, 240)) * ((f32(0.36) - f32(0.26) * fw) * (f32(0.70) + f32(0.45) * wbill) * (f32(0.85) + f32(0.3) * np.clip(f32(0.5) + f32(0.34) * wv, 0, 1)) * f32(WALL_K))[..., None]
    tz = np.tan(np.minimum(za, f32(math.radians(89.0)))); cxm, cym = f32(100.0) * tz * np.cos(azF), f32(100.0) * tz * np.sin(azF)
    g1 = ts('gas', cxm * f32(3), cym * f32(3)); g2 = ts('gas2', cxm * f32(3), cym * f32(3))
    neb = (L_((34, 20, 84)) + L_((150, 90, 225)) * (f32(0.20) * np.clip(g1 + f32(0.2), 0, None) ** f32(1.5))[..., None]
           + L_((225, 110, 190)) * (f32(0.10) * np.clip(g2 - f32(0.3), 0, None) ** 2)[..., None]) * f32(NEB_K)
    thc = np.where(wall[..., None], wall_col, neb)
    col = clear * (f32(1) - cov)[..., None] + cloud * cov[..., None]
    col = col * (f32(1) - mw)[..., None] + thc * mw[..., None]
    vis = (f32(1) - cov) * (f32(1) - mw) + mw * (~wall)
    return col.astype(np.float32), vis.astype(np.float32)

# ---------------------------------------------------------------- 2. stars (directions): the night sky and, round the beam, the nebula in the mouth
def _stars():
    rng = np.random.default_rng(591)
    n1 = 700; z1 = np.degrees(np.arccos(rng.uniform(math.cos(math.radians(75)), 1.0, n1))); a1 = rng.uniform(0, 2 * np.pi, n1)
    D1 = np.stack([f9_dir(z_, math.degrees(a_)) for z_, a_ in zip(z1, a1)], 0)
    A1 = rng.pareto(2.0, n1) * 0.04 + 0.015; C1 = np.repeat(L_((220, 225, 255))[None], n1, 0)
    n2 = 6000; c2 = rng.uniform(math.cos(math.radians(40)), 1.0, n2); b2 = rng.uniform(0, 2 * np.pi, n2); s2 = np.sqrt(1 - c2 * c2)
    D2 = c2[:, None] * BEAM[None] + s2[:, None] * (np.cos(b2)[:, None] * _BU[None] + np.sin(b2)[:, None] * _BV[None])
    A2 = rng.pareto(1.8, n2) * 0.06 + 0.02
    C2 = np.array([L_((230, 225, 255)), L_((190, 200, 255)), L_((255, 230, 210)), L_((220, 190, 255))])[rng.integers(0, 4, n2)]
    return np.concatenate([D1, D2], 0), np.minimum(np.concatenate([A1, A2]), 2.0), np.concatenate([C1, C2], 0).astype(np.float32)
STARS = _stars()
STAR_SIG = 0.75
def stars(cam):
    """F9's star splats (gaussian, sigma 0.75 px, peak = the star's amplitude) at the directions in front of the lens"""
    D, A, Cc = STARS; lay = np.zeros((cam.H, cam.W, 3), np.float32); k = cam.W / W
    z = D @ cam.f; ok = z > 0.05
    x = cam.W / 2 + cam.F * (D @ cam.r) / np.where(ok, z, 1.0); y = cam.H / 2 - cam.F * (D @ cam.u) / np.where(ok, z, 1.0)
    ok &= (x > -8) & (x < cam.W + 8) & (y > -8) & (y < cam.H + 8)
    for i in np.nonzero(ok)[0]: add_gauss(lay, float(x[i]), float(y[i]), STAR_SIG * k, Cc[i], float(A[i]))
    return lay

# ---------------------------------------------------------------- 3. the threads to #02 / #07, the two stars (as final30_ret.reel_draw), the bead
def text_w(t): return float(smoothstep(59.2, 59.35, t))                      # the previz: the name lights up as the shell tears
_BS = {}
def bead_draw2(hdr, em, t):
    if not _BS: _BS['a'] = RC.bead_sprite(txt=False); _BS['b'] = RC.bead_sprite()
    hh, ww = hdr.shape[:2]; k = ww / W; R = 88.0 * k; n = _BS['b']['n']; w = text_w(t)
    m = max(2, int(round(n * R / _BS['b']['R'])))
    c = RC.area_resize(_BS['a']['c'] * f32(1 - w) + _BS['b']['c'] * f32(w), m); a = RC.area_resize(_BS['b']['a'], m); e = RC.area_resize(_BS['b']['e'] * f32(w), m)
    x0, y0 = int(round(CX * k - m / 2)), int(round(CY * k - m / 2))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(ww, x0 + m), min(hh, y0 + m)
    hdr[ya:yb, xa:xb] = hdr[ya:yb, xa:xb] * (1 - a[ya - y0:yb - y0, xa - x0:xb - x0, None]) + c[ya - y0:yb - y0, xa - x0:xb - x0]
    eb = np.zeros_like(hdr); eb[ya:yb, xa:xb] = e[ya - y0:yb - y0, xa - x0:xb - x0]; em += RC.half(eb)
    RC.blob_em(em, CX * k, CY * k, 0.75 * R, L_((255, 176, 84)), 0.70)
    RC.blob_em(em, CX * k, CY * k, 1.5 * R, L_((255, 150, 60)), 0.12)
def threads_draw(hdr, em, cam):
    """bead -> each star's direction (a taut 2 px thread, return C's look); the star where it is in front (F10's star, its glow)"""
    hh, ww = hdr.shape[:2]; k = ww / W; Rb = 88.0 * k; thr = np.zeros((hh, ww), np.float32); out = []
    for D in STAR_A:
        z = float(D @ cam.f)
        if z <= 0.02: continue
        x = ww / 2 + cam.F * float(D @ cam.r) / z; y = hh / 2 - cam.F * float(D @ cam.u) / z; out.append((x, y))
        vx, vy = x - CX * k, y - CY * k; L = math.hypot(vx, vy)
        if L > Rb:
            ux, uy = vx / L, vy / L
            thr = np.maximum(thr, RC.line_mask(hh, ww, [(CX * k + ux * Rb * 0.92, CY * k + uy * Rb * 0.92), (x, y)], [2.0 * k], [1.0]))
        if -40 < x < ww + 40 and -40 < y < hh + 40:
            RC.star_f10(hdr, x, y, L_((255, 190, 96)), 0.85, spikes=30 * k, ang=8, core=1.6 * k, halo=6.0 * k)
            RC.blob_em(em, x, y, 10 * k, L_((255, 170, 70)), 0.6)
    g = cv2.GaussianBlur(thr, (0, 0), 3.0 * k)
    hdr += thr[..., None] * RC.GOLD_T + g[..., None] * L_((255, 170, 70)) * 0.9
    em += RC.half(thr[..., None] * L_((255, 180, 80)) * 0.5)
    return out

# ---------------------------------------------------------------- a sub-frame, a frame
STAGES = ['sky', 'stars', 'all']
def frame_hdr(t, ss_=1.0, stop=None):
    """(image, half-size emission) at t, as final30_ret.frame_hdr"""
    w, h = int(W * ss_), int(H * ss_); cam = cam_at(t, w, h)
    img, vis = sky(cam)
    em = np.zeros((h // 2, w // 2, 3), np.float32)
    if stop == 'sky': return img, em
    img += stars(cam) * vis[..., None]
    if stop == 'stars': return img, em
    threads_draw(img, em, cam)
    bead_draw2(img, em, t)
    return img, em
def frame_mb(t, ss_=1.0, sub=True):
    if sub and max(RC.sub_times(t)) >= T1B: return RC.frame_mb(t, ss_, sub)          # (the frame at the cut: both legs, under the white)
    ai = ae = None
    for tq in (RC.sub_times(t) if sub else [t]):
        i_, e_ = frame_hdr(max(tq, T0B - 0.05), ss_)
        ai = i_ if ai is None else ai + i_; ae = e_ if ae is None else ae + e_
    n = RC.MB_N if sub else 1
    return ai / n, ae / n
def ref(t, ss_=1.0, sub=True, verbose=True):
    t0 = time.time(); os.makedirs(OUT, exist_ok=True)
    hdr = frame_mb(t, ss_, sub)
    import final30_breach as BR
    for grain, suf in ((True, ''), (False, '_nograin')):
        d = BR.wet_lens(RC.finish_c(hdr, t, grain), t, 0.010 if grain else 0.0, 1000 + int(round(t * 60)))   # r30 续 22: the crossing's wet lens
        cv2.imwrite(os.path.join(OUT, 'b_%06.3f%s%s.png' % (t, '' if sub else '_mb1', suf)), cv2.cvtColor((d * 255 + 0.5).astype(np.uint8), cv2.COLOR_RGB2BGR))
    if verbose: print('%.3f done %.1fs' % (t, time.time() - t0), flush=True)
    return hdr

EXP = RC.EXP
def cmd_export():
    """-> public/ch2final/ret/: retb.json (the rows, the deck, F9's constants, the stars), f9t.bin.gz (7 tiles of 512 x 512, stacked:
    big, big_gx, big_gy, det, gas, gas2, fine), bead0_c.bin.gz (the bead without its name)"""
    import gzip
    os.makedirs(EXP, exist_ok=True)
    def wr(name, arr):
        a_ = np.ascontiguousarray(arr, np.float32)
        with gzip.open(os.path.join(EXP, name + '.bin.gz'), 'wb', compresslevel=6) as f: f.write(a_.tobytes())
        return list(a_.shape)
    for nm in TILES: tile(nm)
    order = ['big', 'big_gx', 'big_gy', 'det', 'gas', 'gas2', 'fine']
    sh = dict(f9t=wr('f9t', np.concatenate([_T[n] for n in order], 0)), bead0_c=wr('bead0_c', RC.bead_sprite(txt=False)['c']))
    i0 = int(math.floor((T0B - 0.06 - E['t0']) * 60)); i1 = len(E['cam']) - 1
    D, A, Cc = STARS
    J = dict(shapes=sh, tiles=order, tile_per=[TILES[n.replace('_gx', '').replace('_gy', '')][3] for n in order], t0=E['t0'], row_i0=i0,
             cam=[E['cam'][i] for i in range(i0, i1 + 1)], T0B=T0B, T1B=T1B, MU=MU, CEIL=CEIL, TH_Y=TH_Y, RT=RT, HC=HC.tolist(), BEAM=BEAM.tolist(),
             P59=P59.tolist(), R59=R59.tolist(), U59=U59.tolist(), MOON_D=MOON_D.tolist(), AMR=AMR, F9_RM=F9_RM, F9_RD=F9_RD,
             BU=_BU.tolist(), BV=_BV.tolist(), WALL_UB=WALL_UB, WALL_UD=WALL_UD, WALL_K=WALL_K, NEB_K=NEB_K,
             ang={k: dict(k=v[0].tolist(), a=(v[1] / v[3]).tolist(), p=v[2].tolist()) for k, v in ANG.items()},
             stars=np.concatenate([D, A[:, None], Cc], 1).tolist(), STAR_SIG=STAR_SIG, STAR_A=[d.tolist() for d in STAR_A])
    json.dump(J, open(os.path.join(EXP, 'retb.json'), 'w', encoding='utf-8'), separators=(',', ':'))
    print('exported ->', EXP, sh, 'rows', i0, '..', i1)

if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == 'export': cmd_export()
    if a and a[0] in ('ref', 'ref1'):
        for x in a[1:]: ref(float(x), sub=a[0] == 'ref')
    elif a and a[0] == 'stage':
        t = float(a[1]); os.makedirs(OUT, exist_ok=True)
        for st in STAGES:
            img, em = frame_hdr(t, 1.0, None if st == 'all' else st)
            np.save(os.path.join(OUT, 'stage_%06.3f_%s.npy' % (t, st)), img); np.save(os.path.join(OUT, 'stage_%06.3f_%s_em.npy' % (t, st)), em)
            print(st, flush=True)
