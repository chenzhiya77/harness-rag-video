#!/usr/bin/env python3
"""
第 30 轮（续 18）· 云海 ③ 云井化鸟 26.0–29.6 s 的 Python 标准答案。
F6a（f6a_cloud.py，一张屏幕上的画）的画法挂到预演的云井里（镜头、鸟照预演 scene.json：135 mm、俯 −5°、每秒掉 20.7 m、绕光柱转 15°）：
  - 云带：44 条，每条一圈柱面（绕着光柱的轴，半径 = 预演的井壁 + 0…130 u），上沿是 F6a 的 billow_edge（换成世界单位，κ = 27.0 s 远壁上一个像素的长度），
    往下是一幅帘子（约 19 u，下沿软）；远的先画、近的后画。亮顶、本身的暗、月光、银边、云底的青光照 F6a 的式子：
    月光（上亮下暗）和青光（越近云底越青）按世界的高度算——镜头往下掉，井越来越暗、越来越青；远近的雾（near_k）按这条云带在画面里的高低算
  - 井里的空气（F6a 的竖直渐变，按光线的仰角）、井口洒下来的月光、整体轻轻模糊（0.9 px）
  - 月光柱：屏幕上的光束，中线 = 光柱的轴投到画面上（穿过鸟），宽度、条纹照 F6a；光里的尘是世界里的点（离镜头约 30 m，往上流）
  - 两侧近处的井壁：F6a 的团块，按镜头往下掉的距离往上流（当成 100 u 远）
  - 字迹：26.05–27.15 s F6a 的金带从光柱上方落下来、绕着鸟收紧（u = 预演的 sstep(26.25, 27.05)），带上 40 个字；27.1–29.75 s 照预演从尾巴一个个掉下去
  - 翠鸟：final30_chars 的 3D 鸟（预演的位置、朝向、翅膀），26.45–27.2 s 从嘴往尾成形（没成形的部分没有，成形的那条边金色），26.55–27.6 s 刹车举翅（F6a 的举翅），
    之后照预演扇翅；身后一层青光（F6a 的 glow）；尾巴掉下的火星是世界里的点
  - 前景云絮：F6a 的 5 团 + 几团别的，按离镜头的距离（20–60 u）往上掠
  - 白闪：26.0–26.25 s 退掉（预演：显示空间盖一层 #EEF3FF）
  - 收尾照 F6a：finish(bloom(hdr, 0.8))、#07061A / #0A1418、暗角 0.32
  - 续 19（第 ④ 步）29.6–30.0 s：预演收翅、往下甩（俯 −5° → −28°，最快 120°/s）；屏幕上的层（近处的井壁、云絮）跟着甩（whip_px = F tan Δ），
    29.85 s 起一团月光照着的云从画面底下涌上来（final30_cloud.cut_cover mode 0，按 60 u 远往上流 + 甩），29.96 s 盖满、30.0 s 在里面换镜头；
    暗角 0.32 → 0.30（F6b 的）
python final30_well.py ref 27.0 [--ss 0.5] [--sub 1]   -> out30/well/w_27.000.png（+ _nograin）
python final30_well.py stage 27.0 bands [--ss 0.5]
python final30_well.py export                        # -> harness-rag-opening/public/ch2final/well/
"""
import os, sys, math, json, time, re
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import final30_cloud as CL                               # (rows, samplers, splat, add_gauss, gblur, Cam)
import final30_chars as FC
import final30_dive as DV
from core import hexlin, smoothstep, bloom, finish, save
from clouds import fbm_tile
from scipy_free import catmull

f32 = np.float32
SCN = CL.SCN; U_ = CL.U_
OUTD = os.path.join(HERE, 'out30', 'well')
T0, T1 = 26.0, CL.TC                                     # 26.0 (the white flash) .. 30.0 (the cut, step ④)
I_TC = CL.I_TC
MB_N, SHUTTER = 8, 1.0 / 60
DB = np.asarray(SCN['DB'], np.float64); TW = np.asarray(SCN['T_W'], np.float64)
CEIL = 925.0
def C(h): return hexlin(h).astype(np.float32)
def sstep(a, b, x): return float(smoothstep(a, b, x))
def lerp(a, b, s): return a + (b - a) * s

# ======================================================================== camera, bird (previz rows before the cut)
def _row(t):
    f = (t - SCN['t0']) * SCN['fps_samples']; i0 = int(math.floor(f))
    i0 = min(max(i0, 0), I_TC - 2); w = min(max(f - i0, 0.0), 1.0)
    return i0, i0 + 1, w
def cam_at(t, W=1920, H=1080):
    i0, i1, w = _row(t); r0, r1 = np.array(SCN['cam'][i0], float), np.array(SCN['cam'][i1], float)
    pos = r0[:3] * (1 - w) + r1[:3] * w; q = CL.slerp(r0[3:7], r1[3:7], w)
    r, u, f = CL.q_basis(q)
    return CL.Cam(pos, r, u, f, r0[7], W, H)
def bird_at(t):
    i0, i1, w = _row(t); b0, b1 = np.array(SCN['bird'][i0], float), np.array(SCN['bird'][i1], float)
    b = b0 * (1 - w) + b1 * w
    return b[:3], b[3:6] / np.linalg.norm(b[3:6]), b[6:9] / np.linalg.norm(b[6:9]), float(b[9]), float(b[10])
def beam_at(y): return TW + DB * (y / DB[1])
def axis_xz(y): return TW[[0, 2]] + DB[[0, 2]] * (y / DB[1])

# ======================================================================== reference frame (27.0 s): what F6a's pixels mean in the world
CAM27 = cam_at(27.0)
Y_CAM27 = float(CAM27.pos[1]); F1080 = CAM27.F; PITCH0 = math.radians(-5.0)
def far_root(o, d, R):
    """far intersection of rays o + d s with the horizontal circles |xz - axis(y)| = R (the camera is inside)"""
    a0 = o[..., [0, 2]] - (TW[[0, 2]] + DB[[0, 2]] * (o[..., 1:2] / DB[1]))
    a1 = d[..., [0, 2]] - DB[[0, 2]] * (d[..., 1:2] / DB[1])
    A = (a1 * a1).sum(-1); B = 2 * (a0 * a1).sum(-1); Cc = (a0 * a0).sum(-1) - R * R
    s = (-B + np.sqrt(np.maximum(B * B - 4 * A * Cc, 0))) / (2 * A)
    return s, a0 + a1 * s[..., None]
def wall_r(y): return 230.0 + 0.20 * (y - CEIL)
D_REF = float(far_root(CAM27.pos, CAM27.f, wall_r(Y_CAM27))[0])
KAPPA = D_REF / F1080                                    # u per px on the near wall at 27.0 s (F6a's px -> world)
_ax27 = CAM27.pos[[0, 2]] + CAM27.f[[0, 2]] * D_REF - axis_xz(Y_CAM27)
PHI_C = math.atan2(_ax27[1], _ax27[0])                   # azimuth (about the axis) of the view centre on the wall at 27.0 s
def yf_el(el, H=1080):
    """F6a's row fraction for a ray at elevation el (rad) as the 27.0 s camera (pitch -5) sees it"""
    F = F1080 * H / 1080
    return (H / 2 - F * np.tan(el - PITCH0) - 0.5) / (H - 1)
def yf_w(y):
    """F6a's row fraction of world height y on the near wall at 27.0 s (moonlight from above, the pond's cyan from below)"""
    return yf_el(np.arctan2(y - Y_CAM27, D_REF))

# ======================================================================== the bands (F6a's layers, on cylinders)
NB = 40; SP = (0.88 - 0.03) / 8 * 1080 * KAPPA          # F6a's tops: linspace(0.03, 0.88, 9) H
X_TAB = 8000                                             # profile tables over x in [-X_TAB, X_TAB] px (reference px)
CH = list('出玉门关玄奘独行莫贺延碛四夜五日滴水未进')
def billow(rmin, rmax, seed, x0, x1):
    """f6a_cloud.billow_edge's height above the baseline (px, up) on the 1-px grid x0..x1 (sc 1)"""
    r_ = np.random.default_rng(seed); x1d = np.arange(x0, x1 + 1, dtype=np.float32)
    prof = np.zeros(len(x1d), np.float32); x = x0 - 0.1 * 1920
    while x < x1 + 0.1 * 1920:
        r = r_.uniform(rmin, rmax); hgt = r * r_.uniform(0.30, 0.55)
        m = np.abs(x1d - x) < r
        prof[m] = np.maximum(prof[m], hgt * np.sqrt(np.clip(1 - ((x1d[m] - x) / r) ** 2, 0, 1)) + r_.uniform(-0.15, 0.15) * r)
        x += r * r_.uniform(0.55, 1.05)
    for (a, b, hk) in ((0.22, 0.42, 0.45), (0.07, 0.15, 0.40)):
        add = np.zeros(len(x1d), np.float32); x = x0 - 0.1 * 1920
        while x < x1 + 0.1 * 1920:
            r = r_.uniform(a * rmin, b * rmax)
            m = np.abs(x1d - x) < r
            add[m] = np.maximum(add[m], r * hk * r_.uniform(0.6, 1.2) * np.sqrt(np.clip(1 - ((x1d[m] - x) / r) ** 2, 0, 1)))
            x += r * r_.uniform(0.7, 1.3)
        prof += add
    nk = int(math.ceil((x1 - x0) / (1920 / 39))) + 1
    n1 = np.interp(x1d, np.linspace(x0, x0 + (nk - 1) * 1920 / 39, nk), r_.normal(0, 1, nk)) * 5
    return (prof - n1).astype(np.float32)
def _bands():
    rng = np.random.default_rng(18); B = []
    for j in range(NB):
        Y = 1127.0 - j * SP + rng.uniform(-0.035, 0.035) * 1080 * KAPPA
        dr = rng.uniform(0.0, 25.0); jit = rng.uniform(-0.12, 0.12)
        B.append(dict(Y=Y, R=wall_r(Y) + dr, jit=jit, L=6 * SP, seed=70 + j, tex=j % 10))
    return B
BANDS = _bands()
_PT = {}
def prof_tab():
    if 'p' not in _PT:
        _PT['p'] = np.stack([billow(110, 320, b['seed'], -X_TAB, X_TAB) for b in BANDS], 0) * f32(KAPPA)   # u above the baseline
    return _PT['p']
TILES = {'band%d' % i: (256, 3.0, 80 + i, 1) for i in range(10)}
TILES.update({'shaft': (256, 2.4, 61, 2), 'ribbon': (256, 2.2, 95, 4)})
_T = {}
def tile(name):
    if name not in _T: N, b, s, km = TILES[name]; _T[name] = fbm_tile(N, b, s, kmin=km)
    return _T[name]
ORDER = sorted(range(NB), key=lambda j: -BANDS[j]['Y'])        # F6a's order: the higher (hazier) first, each lower one over it
_ST = {}
def screen_tile(name, W, H):
    """cv2.resize(tile, (W, H)) INTER_LINEAR (the ribbon's texture)"""
    if (name, W, H) not in _ST: _ST[(name, W, H)] = cv2.resize(tile(name), (W, H), interpolation=cv2.INTER_LINEAR)
    return _ST[(name, W, H)]

# ======================================================================== 1. the wall: air, bands, the moon pouring down, F6a's soft blur
AIR = [(0.0, hexlin('#3A3488') * 0.12), (0.5, hexlin('#221F58') * 0.05), (1.0, hexlin('#1D7686') * 0.10)]
def air_col(yf):
    yf = np.clip(yf, 0, 1); out = np.zeros(yf.shape + (3,), np.float32)
    for c in range(3): out[..., c] = np.interp(yf, [s[0] for s in AIR], [s[1][c] for s in AIR])
    return out
def shaft_line(cam):
    """the moon shaft on the screen: the axis projected, cut at y = -0.08 H and 1.10 H (F6a's p0, p1)"""
    a = cam.project(beam_at(cam.pos[1] + 100.0)[None]); b = cam.project(beam_at(cam.pos[1] - 300.0)[None])
    ax, ay, bx, by = float(a[0][0]), float(a[1][0]), float(b[0][0]), float(b[1][0])
    def at_y(yy): s = (yy - ay) / (by - ay); return (ax + s * (bx - ax), yy)
    return at_y(-0.08 * cam.H), at_y(1.10 * cam.H)
def beam_frame(cam, xs, ys):
    p0, p1 = shaft_line(cam)
    d = np.array(p1, float) - np.array(p0, float); L = float(np.linalg.norm(d)); d /= L; n = np.array([-d[1], d[0]])
    rx, ry = xs - f32(p0[0]), ys - f32(p0[1])
    along = (rx * f32(d[0]) + ry * f32(d[1])) / f32(L); perp = rx * f32(n[0]) + ry * f32(n[1])
    return along, perp
def band_t(cam, b):
    """the band's place in the frame (F6a's t = k / 9) from its top's elevation where the view centre meets its cylinder"""
    dh = np.array([cam.f[0], 0.0, cam.f[2]]); dh /= np.linalg.norm(dh)
    s, _ = far_root(cam.pos[None], dh[None], b['R'])
    return float(np.clip(yf_el(math.atan2(b['Y'] - cam.pos[1], float(s[0])), cam.H), 0, 1))
def wall(cam, stop=None):
    W, H = cam.W, cam.H; k = W / 1920; F = f32(cam.F)
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    d = CL.rays_of(cam, xs + f32(0.5), ys + f32(0.5)); o = cam.pos
    el = np.arcsin(np.clip(d[..., 1], -1, 1))
    yfe = yf_el(el, H).astype(np.float32)
    air = air_col(yfe)
    along, perp = beam_frame(cam, xs, ys)
    wB = (f32(95) + f32(70) * np.clip(along, 0, 1)) * f32(k)
    prof_w = np.exp(-(perp / (wB * f32(3.2))) ** 2)
    hdr = air.copy()
    P = prof_tab(); fcam = cam.f.astype(np.float32)
    D64 = d.astype(np.float64)
    for j in ORDER:
        b = BANDS[j]; R = b['R']
        s, rel = far_root(o[None, None], D64, R)
        Qy = (o[1] + D64[..., 1] * s).astype(np.float32)
        phi = np.arctan2(rel[..., 1], rel[..., 0]); dphi = (phi - PHI_C + np.pi) % (2 * np.pi) - np.pi
        xpx = (dphi * R / KAPPA).astype(np.float32)
        gx = np.clip(xpx + f32(X_TAB), 0, 2 * X_TAB - 1.001); i0 = np.floor(gx).astype(np.int32); fx = gx - i0
        e = P[j, i0] * (f32(1) - fx) + P[j, i0 + 1] * fx
        ytop = f32(b['Y']) + e
        zdep = (s * (D64 @ cam.f.astype(np.float64))).astype(np.float32)
        dpx = (ytop - Qy) * F / zdep
        ins_top = smoothstep(f32(-3 * k), f32(3 * k), dpx)
        inside = ins_top * smoothstep(ytop - f32(b['L']), ytop - f32(0.6 * b['L']), Qy)
        per = (240 + 60 * b['tex']) * KAPPA
        nb = CL.bilw(tile('band%d' % b['tex']), xpx * f32(KAPPA / per * 64.0), (f32(Y_CAM27) - Qy) * f32(1.0 / per * 64.0 * 1.6))
        t_ = band_t(cam, b); nk = float(np.clip(0.40 + 0.55 * t_ + b['jit'], 0.3, 1.0))
        lam = (f32(60) + f32(35) * np.tanh(nb)) * f32(k * (1.3 - 0.5 * t_))
        topfade = np.exp(-np.maximum(dpx, 0) / lam); rimv = np.exp(-np.maximum(dpx, 0) / f32(6 * k + 1))
        yw = yf_w(Qy).astype(np.float32)
        moon = (f32(1) - f32(0.55) * np.clip(yw, -0.5, 1.4)) * (f32(1) + f32(1.4) * prof_w)
        cyan = smoothstep(f32(0.45), f32(1.05), yw) * (f32(1) - topfade)
        lit = C('#DCD6FA') * (f32(0.24 * nk) * (moon * (f32(0.20) + f32(0.80) * topfade)))[..., None]
        body = C('#2E2A66') * (f32(0.036 + 0.022 * (1 - nk)) * (f32(1) + f32(0.25) * np.tanh(nb)))[..., None] + C('#3FC6DA') * (f32(0.11 * nk) * cyan)[..., None]
        col = body + lit + C('#EEF2FF') * (f32(0.08 * nk) * rimv * moon)[..., None]
        col = col * f32(nk) + air * f32((1 - nk) * 0.9)
        halo = np.exp(-np.maximum(-dpx, 0) / f32(14 * k + 1)) * (f32(1) - ins_top)
        hdr = hdr * (f32(1) - inside[..., None]) + col * inside[..., None] + C('#C9D4F6') * (f32(0.035 * nk) * halo * moon)[..., None]
    if stop == 'bands': return hdr.astype(np.float32), dict(along=along, perp=perp, prof_w=prof_w)
    hdr = hdr + C('#B8B2EA') * (f32(0.07) * (f32(1) - smoothstep(f32(0.0), f32(0.5), yfe)) * (f32(0.6) + f32(0.4) * prof_w))[..., None]
    hdr = CL.gblur(hdr.astype(np.float32), 0.9 * k + 0.3)
    return hdr, dict(along=along, perp=perp, prof_w=prof_w, wB=wB)

# ======================================================================== 2. the moon shaft, its motes
def _motes():
    rng = np.random.default_rng(27); n = 10000
    y = rng.uniform(CEIL - 60.0, 1140.0, n); lat = rng.normal(0, 0.55, n)
    a = rng.uniform(0.05, 0.5, n) ** 2 * 0.6; sg = rng.uniform(0.5, 1.2, n)
    rh = np.array([CAM27.r[0], 0.0, CAM27.r[2]]); rh /= np.linalg.norm(rh)
    P = np.stack([beam_at(yy) for yy in y], 0) + rh[None] * (lat * 130 * (77.0 / F1080))[:, None]
    return P, a, sg
MOTES = _motes()
def shaft(hdr, cam, G):
    k = cam.W / 1920; along, perp, prof_w, wB = G['along'], G['perp'], G['prof_w'], G['wB']
    prof = np.exp(-(perp / wB) ** 2)
    u = perp / f32(40 * k) * f32(6); v = along * f32(3)
    stk = CL.bilw(tile('shaft'), u + f32(30), v + f32(30))
    Ib = prof * (f32(0.30) + f32(0.70) * smoothstep(f32(-0.6), f32(1.4), stk) ** f32(1.3)) * (f32(1.0) - f32(0.45) * np.clip(along, 0, 1))
    hdr += C('#C9D8FF') * (f32(0.17) * Ib)[..., None] + C('#9FB0E8') * (f32(0.03) * prof_w)[..., None]
    P, a, sg = MOTES; qx, qy, qz = cam.project(P)
    for i in np.nonzero((qz > 1) & (qx > -20) & (qx < cam.W + 20) & (qy > -20) & (qy < cam.H + 20))[0]:
        CL.add_gauss(hdr, qx[i], qy[i], sg[i] * k + 0.3, hexlin('#DCE6FF'), a[i])

# ======================================================================== 3. the near walls (F6a step 4), streaming up
D_NW = 100.0
def scroll_px(cam, d):
    """how far (px) things d u away have streamed up since 27.0 s (the camera's fall)"""
    return (Y_CAM27 - cam.pos[1]) * cam.F / d
def whip_px(cam):
    """r30 续 19: 29.6–30.0 s the previz pitches the camera down (-5 -> -28 deg): the screen layers (near walls, wisps, the cut's bank)
    whip up by F tan(d) (0 before: the previz holds -5 deg to 1e-6 rad)"""
    d = max(PITCH0 - math.asin(max(-1.0, min(1.0, float(cam.f[1])))) - 2e-6, 0.0)
    return cam.F * math.tan(d)
def _near_lumps(side, H=1080, W=1920):
    """F6a's own walk (rng 300 + side from -0.1 H: exact in its frame at 27.0 s), continued below; a second walk above it"""
    r_ = np.random.default_rng(300 + side); out = []
    y = -0.1 * H
    while y < 1.15 * H + 16000.0:
        rx = r_.uniform(220, 380); ry = rx * r_.uniform(0.7, 1.0)
        cx = (0.0 if side < 0 else 1.0) * W + side * (-1) * r_.uniform(-40, 150)
        out.append((cx, y, rx, ry)); y += ry * r_.uniform(0.8, 1.3)
    r2 = np.random.default_rng(310 + side); y = -0.1 * H
    while y > -0.1 * H - 6000.0:
        rx = r2.uniform(220, 380); ry = rx * r2.uniform(0.7, 1.0)
        cx = (0.0 if side < 0 else 1.0) * W + side * (-1) * r2.uniform(-40, 150)
        y -= ry * r2.uniform(0.8, 1.3); out.append((cx, y, rx, ry))
    return np.array(out, np.float64)
NEAR = {s: _near_lumps(s) for s in (-1, 1)}
def near_walls(hdr, cam):
    W, H = cam.W, cam.H; k = W / 1920; off = scroll_px(cam, D_NW) + whip_px(cam)
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32); yf = ys / f32(H - 1)
    for side in (-1, 1):
        hn = np.full((H, W), -1e3, np.float32)
        for (cx, cy, rx, ry) in NEAR[side]:
            cx, cy, rx, ry = cx * k, cy * k - off, rx * k, ry * k
            xa, xb = int(max(0, cx - rx)), int(min(W, cx + rx)); ya, yb = int(max(0, cy - ry)), int(min(H, cy + ry))
            if xa >= xb or ya >= yb: continue
            d2 = ((xs[ya:yb, xa:xb] - f32(cx)) / f32(rx)) ** 2 + ((ys[ya:yb, xa:xb] - f32(cy)) / f32(ry)) ** 2
            hb = np.where(d2 < 1, f32(ry) * np.sqrt(np.clip(f32(1) - d2, 0, 1)), f32(-1e3))
            hn[ya:yb, xa:xb] = np.maximum(hn[ya:yb, xa:xb], hb)
        an = smoothstep(f32(0), f32(30 * k), hn).astype(np.float32)
        hn2 = np.where(hn < -100, f32(0), hn)
        gy, gx = np.gradient(CL.gblur(hn2, 3 * k + 1))
        nn = np.stack([-gx, -gy, np.ones_like(gx)], -1); nn = nn / np.sqrt((nn * nn).sum(-1, keepdims=True))
        Lb = np.array([-side * 0.8, -0.3, 0.5]); Lb = (Lb / np.linalg.norm(Lb)).astype(np.float32)
        rim = np.clip((nn * Lb).sum(-1), 0, 1) ** 3
        cn = C('#16143A') * f32(0.016) + C('#C4BEEE') * (f32(0.14) * rim)[..., None] + C('#3FC6DA') * (f32(0.05) * rim * smoothstep(f32(0.5), f32(1.0), yf))[..., None]
        lay = np.concatenate([cn * an[..., None], an[..., None]], -1).astype(np.float32)
        lay = cv2.GaussianBlur(lay, (0, 0), sigmaX=9 * k + 1, sigmaY=30 * k + 1)
        hdr[:] = hdr * (f32(1) - np.clip(lay[..., 3:], 0, 1)) + lay[..., :3]

# ======================================================================== 4. the glyphs: F6a's ribbon coiling into the bird, then shed from the tail
def coil_u(t): return sstep(26.25, 27.05, t)
def ribbon_amp(t): return sstep(26.05, 26.25, t) * (1.0 - sstep(26.95, 27.15, t))
def bird_screen(cam, t):
    P, fw, up, spread, scale = bird_at(t)
    q = cam.project(P[None]); B = np.array([float(q[0][0]), float(q[1][0])])
    q2 = cam.project((P + fw * 1.0)[None]); ang = math.atan2(float(q2[1][0]) - B[1], float(q2[0][0]) - B[0])
    S = FC.PK * cam.F / float(np.linalg.norm(P - cam.pos))       # the painter's px per body length at this distance
    return B, ang, S
def ribbon_path(cam, t):
    """F6a's ribbon: the incoming arc down the shaft, then the loop round the bird, contracting with the coil (screen px; front mask; tt)"""
    W, H = cam.W, cam.H; k = W / 1920
    B, BA, S = bird_screen(cam, t); u = coil_u(t)
    ax = np.array([math.cos(BA), math.sin(BA)]); ay = np.array([-ax[1], ax[0]])
    C0 = B + ax * 0.02 * S
    th = np.linspace(-0.35 * math.pi, 2.9 * math.pi, 900); f_ = (th - th[0]) / (th[-1] - th[0])
    ra = S * (0.78 - 0.62 * f_ ** 0.85) * (1.0 - 0.85 * u ** 1.5); rb = ra * 0.40
    loop = C0[None] + (ra * np.cos(th))[:, None] * ax[None] + (rb * np.sin(th))[:, None] * ay[None]
    s0 = loop[0]; p0, p1 = shaft_line(cam)
    def on_shaft(yy): s_ = (yy - p0[1]) / (p1[1] - p0[1]); return np.array([p0[0] + s_ * (p1[0] - p0[0]), yy])
    a0, a1 = on_shaft(-0.12 * H), on_shaft(-0.03 * H)
    inc = catmull(np.array([a0, a1, [0.5 * (a1[0] + s0[0]) + 30 * k, 0.5 * (a1[1] + s0[1])], s0]), 300)
    P = np.vstack([inc, loop])
    front = np.concatenate([np.ones(len(inc), bool), np.sin(th) > 0.0])
    return P, front, np.linspace(0, 1, len(P)), B, S
def _glyph_tab():
    r_ = np.random.default_rng(5); out = []
    for i in range(40):
        f = (i + r_.uniform(0, 0.6)) / 40; jx, jy = r_.normal(0, 1, 2); rot = r_.normal(0, 20)
        out.append((f, jx, jy, rot, DV.glyph_atlas()[1].index(CH[i % len(CH)])))
    return out
GLY = _glyph_tab()
def ribbon(hdr, cam, t, front_pass, L1, L2):
    """f6a_cloud's ribbon(mask, amp) + glyphs(...): the back loops (amp 0.75) or the incoming arc and front loops (1.0)"""
    am = ribbon_amp(t)
    if am <= 0: return
    W, H = cam.W, cam.H; k = W / 1920
    P, front, tt, B, S = ribbon_path(cam, t)
    sel = front if front_pass else ~front; amp = (1.0 if front_pass else 0.75) * am
    widths = (30 * (1 - tt) ** 0.8 + 5) * k
    segs = [(P[i], P[i + 1], widths[i]) for i in range(len(P) - 1) if sel[i] and sel[i + 1]]
    m = stroke_segs(H, W, segs)
    texr = screen_tile('ribbon', W, H)
    m = CL.gblur(m, 4 * k + 0.5) * np.clip(f32(0.5) + f32(0.6) * texr, 0, 1)
    hdr += (m[..., None] * C('#FFC46B') * f32(0.12) + CL.gblur(m, 24 * k)[..., None] * C('#FF9A3C') * f32(0.07)) * f32(amp)
    kk = np.nonzero(sel)[0]
    lay = CL.splat(H, W, P[kk, 0], P[kk, 1], hexlin('#FFD49A')[None] * (0.50 * (0.30 + 0.70 * tt[kk]))[:, None])
    hdr += (CL.gblur(lay, 1.1 * k + 0.5) * f32(1.5) + CL.gblur(lay, 7 * k) * f32(1.6) + CL.gblur(lay, 30 * k) * f32(1.1)) * f32(amp)
    for (f, jx, jy, rot, cell) in GLY:
        i = min(len(P) - 2, int(f * (len(P) - 1)))
        if bool(sel[i]) != True: continue
        x, y = P[i] + np.array([jx, jy]) * (1 - f) * 14 * k; dx, dy = P[i + 1] - P[i]
        size = int((36 * (1 - f) ** 1.1 + 9) * k) + 3
        ang = -math.degrees(math.atan2(dy, dx)) + 90 + rot
        DV.put_glyph(L1, cell, x, y, size * 64 / 50, -ang, (0.60 * (1 - 0.5 * f) + 0.1) * am)
        DV.put_glyph(L2, cell, x, y, size * 64 / 50, -ang, 0.22 * am)
def stroke_segs(H, W, segs):
    """soft segments, max-combined (final30_cloud.stroke's coverage)"""
    m = np.zeros((H, W), np.float32)
    for a, b, wv in segs:
        w = max(1.0, round(float(wv)))
        x0 = max(0, int(min(a[0], b[0]) - w)); x1 = min(W, int(max(a[0], b[0]) + w) + 2)
        y0 = max(0, int(min(a[1], b[1]) - w)); y1 = min(H, int(max(a[1], b[1]) + w) + 2)
        if x0 >= x1 or y0 >= y1: continue
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32); cx = xx + f32(0.5); cy = yy + f32(0.5)
        d = np.array(b - a, np.float32); L2 = max(float(d @ d), 1e-12)
        tq = np.clip(((cx - f32(a[0])) * d[0] + (cy - f32(a[1])) * d[1]) / f32(L2), 0, 1)
        ex = cx - (f32(a[0]) + tq * d[0]); ey = cy - (f32(a[1]) + tq * d[1])
        m[y0:y1, x0:x1] = np.maximum(m[y0:y1, x0:x1], np.clip(f32(w / 2 + 0.5) - np.sqrt(ex * ex + ey * ey), 0, 1))
    return m
def shed_glyphs(cam, t, L1, L2):
    """the previz's glyphs peeling off the tail, 27.1–29.75 s (28 of them, 0.7 s each)"""
    if not (27.1 <= t < 29.75): return
    for kk in range(28):
        te = 27.1 + (kk / 28) * 2.6; age = t - te
        if age < 0 or age > 0.7: continue
        P, fw, _, _, _ = bird_at(te)
        Q = P - fw * 1.4 + np.array([math.sin(kk * 3.1) * age * 2.0, age * 1.5, math.cos(kk * 1.7) * age * 2.0])
        q = cam.project(Q[None]); z = float(q[2][0])
        if z < 1: continue
        size = 0.45 * cam.F / z; op = 0.8 * (1 - age / 0.7)
        cell = DV.glyph_atlas()[1].index(CH[kk % len(CH)])
        DV.put_glyph(L1, cell, float(q[0][0]), float(q[1][0]), size * 64 / 50, (kk * 37) % 50 - 25, 0.60 * op)
        DV.put_glyph(L2, cell, float(q[0][0]), float(q[1][0]), size * 64 / 50, (kk * 37) % 50 - 25, 0.22 * op)
def glyph_comp(hdr, cam, L1, L2):
    k = cam.W / 1920
    hdr += CL.gblur(L1, 0.9 * k)[..., None] * C('#FFE2B0') + CL.gblur(L2, 5 * k + 1)[..., None] * C('#FF9A3C')

# ======================================================================== 5. the kingfisher: forms beak first, brakes with its wings up, sheds sparks
def bird_form(t): return lerp(-0.2, 1.25, sstep(26.45, 27.2, t))
def bird_flap(t):
    up = 1.75 * sstep(26.55, 26.85, t) * (1.0 - sstep(27.3, 27.7, t))            # the brake (F6a's raised wings)
    return up + (0.10 * math.sin(t * 19) if 27.6 < t < 29.6 else 0.0)        # then the previz's beat
def bird(hdr, cam, t):
    P, fw, up, spread, scale = bird_at(t)
    fm = bird_form(t)
    if fm < -0.15: return np.zeros(hdr.shape[:2], np.float32)
    k = cam.W / 1920
    pose = FC.Pose(P, fw, up, 1.0)
    bs = CL.gblur(hdr, 4 * k); rm = CL.gblur(hdr, 6 * k).mean(-1) / 20.0
    rig = dict(spread=spread, flap=bird_flap(t), tv=FC.top_view(cam, pose))
    if fm < 1.2: rig['form'] = fm
    out, cov, win = FC.render_bird(cam, pose, rig, FC.ENV['paint'], hdr, bs, rm, NS=4)
    glow = CL.gblur(cov, 16 * k)[..., None] * C('#7FE3FF') * f32(0.10)
    hdr[:] = out + glow * (f32(1) - cov[..., None])
    return cov
def _sparks():
    rng = np.random.default_rng(66); n = 140
    te = np.sort(rng.uniform(26.6, 29.75, n)); off = np.stack([rng.normal(-10, 45, n), rng.normal(-70, 50, n)], 1)
    amp = rng.uniform(0.1, 0.5, n); gold = rng.random(n) < 0.7
    return te, off, amp, gold
SPARK = _sparks()
def sparks(hdr, cam, t):
    """frames from the tail (world points left behind: they stream up), F6a's colours"""
    k = cam.W / 1920; te, off, amp, gold = SPARK
    for i in np.nonzero((te <= t) & (te > t - 0.6))[0]:
        P, fw, up, _, _ = bird_at(te[i]); x_ = np.cross(up, fw)
        Q = P - fw * 1.6 + (x_ * off[i, 0] + up * -off[i, 1]) * (77.0 / F1080)
        q = cam.project(Q[None])
        if float(q[2][0]) < 1: continue
        a = amp[i] * (1 - (t - te[i]) / 0.6)
        CL.add_gauss(hdr, float(q[0][0]), float(q[1][0]), 0.6 * k + 0.3, hexlin('#FFD49A' if gold[i] else '#9FEFFF'), a)

# ======================================================================== 6. foreground wisps (F6a step 7), rushing up
WISP = [(0.12, 0.92, 420, 120, 0.55, 30.0), (0.88, 0.80, 380, 110, 0.45, 45.0), (0.55, 1.05, 520, 120, 0.40, 60.0), (0.02, 0.45, 260, 160, 0.35, 25.0),
        (0.97, 0.30, 240, 140, 0.30, 40.0)]
def _more_wisps():
    rng = np.random.default_rng(57); out = []
    for i in range(14):
        out.append((rng.uniform(-0.05, 1.05), rng.uniform(-6.0, 9.0), rng.uniform(240, 520), rng.uniform(100, 160), rng.uniform(0.25, 0.5), rng.uniform(22, 60)))
    return out
WISPS = WISP + _more_wisps()
def wisps(hdr, cam):
    from frames2 import cloud_puff
    W, H = cam.W, cam.H; k = W / 1920
    wh = whip_px(cam)
    for i, (cx, cy, rx, ry, a_, dw) in enumerate(WISPS):
        y = cy * H - scroll_px(cam, dw) - wh
        if y < -0.6 * H or y > 1.6 * H: continue
        a, top, off = cloud_puff(W, H, cx * W, y, rx * k, ry * k, 500 + i, k, flat=0.1)
        x0, y0 = off; h, w = a.shape
        xa, ya = max(0, x0), max(0, y0); xb, yb = min(W, x0 + w), min(H, y0 + h)
        if xa >= xb or ya >= yb: continue
        lay = np.zeros((H, W, 4), np.float32)
        aa = a[ya - y0:yb - y0, xa - x0:xb - x0]; tt2 = top[ya - y0:yb - y0, xa - x0:xb - x0]
        cyf = min(max(y / H, 0.0), 1.2)
        cc = C('#2A3266') * f32(0.05) * (f32(1) - tt2[..., None]) + C('#AEBBE6') * f32(0.13) * tt2[..., None] + C('#3FC6DA') * f32(0.05 * cyf) * (f32(1) - tt2[..., None])
        lay[ya:yb, xa:xb, :3] = cc * aa[..., None] * f32(a_); lay[ya:yb, xa:xb, 3] = aa * f32(a_)
        lay = cv2.GaussianBlur(lay, (0, 0), sigmaX=8 * k + 1, sigmaY=60 * k + 1)
        hdr[:] = hdr * (f32(1) - np.clip(lay[..., 3:], 0, 1)) + lay[..., :3]

# ======================================================================== 7. r30 续 19 (step ④): the bank of cloud that hides the cut (final30_cloud.cut_cover)
D_CUT = 60.0                                             # the bank streams up like a wisp this far away (the fall) + the whip
CUT_W0 = 29.85                                           # drawn from here (its veil is still below the frame)
def cut_scroll(cam): return scroll_px(cam, D_CUT) + whip_px(cam)
CUT_YF = 1.06 * 1080 + cut_scroll(cam_at(29.9))          # the bank's top (layer px at 1080): 29.9 s just under the frame's bottom

# ======================================================================== a sub-frame, a frame
STAGES = ['bands', 'wall', 'shaft', 'near', 'back', 'bird', 'front', 'wisps', 'all']
def frame_hdr(t, ss=1.0, verbose=False, stop=None):
    W, H = int(1920 * ss), int(1080 * ss); t0 = time.time()
    cam = cam_at(t, W, H)
    hdr, G = wall(cam, stop='bands' if stop == 'bands' else None)
    if stop in ('bands', 'wall'): return hdr, cam
    shaft(hdr, cam, G)
    if stop == 'shaft': return hdr, cam
    near_walls(hdr, cam)
    if stop == 'near': return hdr, cam
    L1 = np.zeros((H, W), np.float32); L2 = np.zeros((H, W), np.float32)
    ribbon(hdr, cam, t, False, L1, L2); glyph_comp(hdr, cam, L1, L2)
    if stop == 'back': return hdr, cam
    bird(hdr, cam, t)
    if stop == 'bird': return hdr, cam
    L1[:] = 0; L2[:] = 0
    ribbon(hdr, cam, t, True, L1, L2); shed_glyphs(cam, t, L1, L2); glyph_comp(hdr, cam, L1, L2)
    sparks(hdr, cam, t)
    if stop == 'front': return hdr, cam
    wisps(hdr, cam)
    if stop == 'wisps': return hdr, cam
    if t >= CUT_W0: CL.cut_cover(hdr, W / 1920, 0, S=cut_scroll(cam), YF=CUT_YF * (W / 1920))
    if verbose: print('  %.3f done %.1fs' % (t, time.time() - t0), flush=True)
    return hdr, cam
def flash(t): return 1.0 - sstep(26.0, 26.25, t) if t >= 26.0 else 0.0
def vignette(t): return 0.32 - 0.02 * sstep(29.9, 29.97, t)          # r30 续 19: F6a's 0.32 -> F6b's 0.30 under the bank
def post(hdr, t, grain=0.012, seed=7):
    d = finish(bloom(hdr, 0.8), bg_top='#07061A', bg_bot='#0A1418', vignette=vignette(t), grain=grain, seed=seed)
    w = flash(t)
    if w > 0: d = d * f32(1 - w) + np.array([0xEE, 0xF3, 0xFF], np.float32) / f32(255) * f32(w)
    return d
def ref(t, ss=1.0, sub=MB_N, verbose=True, tag=''):
    os.makedirs(OUTD, exist_ok=True); t0 = time.time(); acc = None
    for ts in CL.sub_times(t, sub):
        h, _ = frame_hdr(max(ts, T0), ss, verbose=verbose)
        acc = h if acc is None else acc + h
    acc = acc / f32(sub)
    p = os.path.join(OUTD, 'w_%06.3f%s.png' % (t, ('' if sub == MB_N else '_mb%d' % sub) + tag))
    save(post(acc, t, 0.0), p.replace('.png', '_nograin.png')); save(post(acc, t, 0.012, int(round(t * 60))), p)
    if verbose: print('%.3f -> %s  %.1fs' % (t, p, time.time() - t0), flush=True)
    return acc

# ======================================================================== export for the GPU (wellframe.ts)
EXPD = os.path.join(CL.PUB, 'ch2final', 'well')
def wisp_tiles():
    return [fbm_tile(256, 3.0, 500 + i, kmin=2) for i in range(len(WISPS))] + [fbm_tile(256, 2.4, 501 + i, kmin=6) for i in range(len(WISPS))]
def cmd_export(json_only=False):
    import gzip
    os.makedirs(EXPD, exist_ok=True); hdrs = []
    def wbin(name, arr):
        a_ = np.ascontiguousarray(np.asarray(arr).astype(np.float32)); h_, w_ = a_.shape[:2]; c_ = 1 if a_.ndim == 2 else a_.shape[2]
        if not json_only:
            with gzip.open(os.path.join(EXPD, name + '.bin.gz'), 'wb', compresslevel=6) as fh: fh.write(a_.tobytes())
        hdrs.append(dict(name=name, w=w_, h=h_, c=c_, dtype='f32')); print('  %s %d x %d x %d' % (name, w_, h_, c_), flush=True)
    wbin('prof', prof_tab())
    wbin('tband', np.concatenate([tile('band%d' % i) for i in range(10)], 0))
    wbin('tmisc', np.concatenate([tile('shaft'), tile('ribbon')], 0))
    wbin('twisp', np.concatenate(wisp_tiles(), 0))
    wbin('tcut', np.concatenate([CL.tile(n_) for n_ in ('ir_big', 'ir_mid', 'ir_nr')], 0))      # r30 续 19: the cut's bank (final30_cloud's tiles)
    J = dict(
        D_CUT=D_CUT, CUT_W0=CUT_W0, CUT_YF=CUT_YF,
        tex=hdrs, T0=T0, T1=T1, mb=dict(n=MB_N, shutter=SHUTTER), t0=SCN['t0'], hz=SCN['fps_samples'], I_TC=I_TC,
        cam=[SCN['cam'][i] for i in range(I_TC)], bird=[SCN['bird'][i] for i in range(I_TC)],
        TW=TW.tolist(), DB=DB.tolist(), CEIL=CEIL, Y_CAM27=Y_CAM27, D_REF=D_REF, KAPPA=KAPPA, PHI_C=PHI_C, F1080=F1080, PITCH0=PITCH0,
        X_TAB=X_TAB, bands=[[b['Y'], b['R'], b['jit'], b['L'], b['tex']] for b in BANDS], order=ORDER,
        AIR=[[s_[0], *np.asarray(s_[1], float).tolist()] for s_ in AIR], D_NW=D_NW,
        motes=dict(p=MOTES[0].tolist(), a=MOTES[1].tolist(), sg=MOTES[2].tolist()),
        near={str(sd): NEAR[sd].tolist() for sd in (-1, 1)}, wisps=[list(w_) for w_ in WISPS],
        gly=[list(g_) for g_ in GLY], ch=[DV.glyph_atlas()[1].index(c_) for c_ in CH],
        spark=dict(te=SPARK[0].tolist(), off=SPARK[1].tolist(), amp=SPARK[2].tolist(), gold=SPARK[3].astype(int).tolist()),
        PK=FC.PK, env=FC.ENV['paint'] and {k_: (np.asarray(v_).tolist() if not isinstance(v_, (int, float)) else v_) for k_, v_ in FC.ENV['paint'].items() if v_ is not None},
    )
    json.dump(J, open(os.path.join(EXPD, 'well.json'), 'w'), separators=(',', ':'))
    print('export ->', EXPD)

if __name__ == '__main__':
    a = sys.argv[1:]
    ss = float(a[a.index('--ss') + 1]) if '--ss' in a else 1.0
    sub = int(a[a.index('--sub') + 1]) if '--sub' in a else MB_N
    skip = {a.index(f) + 1 for f in ('--ss', '--sub') if f in a}
    ts = [float(x) for j, x in enumerate(a[1:], 1) if j not in skip and not x.startswith('--') and re.match(r'^-?[0-9.]+$', x)]
    if a and a[0] == 'ref':
        for t in ts: ref(t, ss, sub=sub)
    elif a and a[0] == 'export': cmd_export('json' in a)
    elif a and a[0] == 'stage':
        h, _ = frame_hdr(ts[0], ss, verbose=True, stop=a[2]); os.makedirs(OUTD, exist_ok=True)
        np.save(os.path.join(OUTD, 'stage_%06.3f_%s.npy' % (ts[0], a[2])), h.astype(np.float32)); print('stage', a[2], h.shape)
