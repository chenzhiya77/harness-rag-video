#!/usr/bin/env python3
"""
第 30 轮（续）· 成片的星云段：关键帧的画法按时间铺开（先做 11.0–16.5 s 样片，F1 → F2）。
三个用处：look(t) 定义每个时刻的画法参数；ref 渲 Python 标准答案（任意时刻）；export 给 GPU（Ch2Final，nebula.ts）导出数据。
- 运动全用预演那一份：镜头、星球、问题环的法线是 m15.state(t) / m15.ring_normal(t)，擦肩星是 m15.FLY
- 画法照 frames.py 的 F1 / F2：core.render_galaxy（按深度分层叠星、气、挡光的尘埃）→ 曝光 → 目标星团的辉光 → planet.render_planet
  （月长石纹、轮廓光、光晕、问题环）→ 前景星 / 擦肩星（add_star_sprite）→ core.bloom → core.finish
- F1、F2 两组参数之间按时间过渡（look()）。F2 那几样近处才起作用的（znear、soft、star_near、gas_near、star_thin）在 F1 那么远时
  不起作用，全程用 F2 的
- 去掉关键帧里会闪的四处：深度分层用固定的对数边界（Z0–Z1 分 K 层，关键帧是每张按深度的分位数取、K 10 / 16）；曝光不再每帧按
  99.5 分位定，用平滑过的表（expo：每 0.1 s 一个自动曝光，再平滑）；前景星、擦肩星不在屏幕上随机撒，改成 3D 里的点
  （F1 的 5 颗前景星反投到无穷远的方向）；近处的星按 hash 抽稀时一颗颗渐隐，不一刀切（一刀切时 14.6 s 以后每帧有几百颗
  亮的近星一下亮一下灭）：每颗在自己的门槛深度前后、镜头 THIN_TAU 秒走过的那段里淡入淡出，平均颗数和一刀切一样
- 快门 180°（60 fps → 1/120 s），尾随：星从 t − 1/120 s 的位置拉到 t 的位置（F2 的光迹是镜头沿视线退 0.2 gu，16.5 s 约 1/100 s）
- 问题环的文字起点固定在世界里（预演 world1.ts 的做法：F1 镜头方向投到环面上，文字每秒漂 0.012 圈）；F1 时和关键帧一样
- 第 30 轮（续 25）接到 19.5 s（F2 -> F3：出 0 号臂、滑行、刹车）：
  - 星系的参数在 16.5–19.5 s 从 F2 的平滑过渡到 F3 的（frames.setup34）；抽稀的深度 14 -> 12 在 18.6 s 前过渡完（镜头还在走，
    每颗星有渐隐），pmin 留在 F2 的 0.06（F3 0.05：只差 2.9 gu 以内的几颗）；曝光的目标 0.30 -> 0.28，表接到 19.5 s，之后镜头不动、照 19.5 s 的
  - F2 的星团辉光淡掉；F3 的 #02 / #07、九颗最近的星里的字纹（F3 时最近的那九颗，固定）、星球后面的拖尾（就是星球真走过的路：
    120 Hz 的星球位置线性插值，最近 0.28 s，五条线照 F3 的偏移和亮度）跟着淡入；星球的光从照星团转到照 #02，环的模糊 σ3 -> σ2、亮度照 F3
  - F3 的三团散景是三颗 3D 的近星（19.5 s 深 6 / 7.5 / 5 gu、正好在 F3 的位置），虚焦的半径 ∝ |1/z − 1/z_星团|，19.5 s 正好是 F3 的大小；
    18.6–19.4 s 刹车时淡入
用法（工作目录随意，输出写到本脚本旁边的 out30/）：
  python final30_nebula.py ref 11.0 13.0 16.5 [--grain] [--sc 0.5]  -> out30/ref/neb_11.000.png（默认不加颗粒，方便逐像素比）
  python final30_nebula.py expo [--all]                             -> out30/neb_expo.json（16.5 s 以前表里有的不重算，约 2 分钟；--all 全算约 10 分钟）
  python final30_nebula.py export                                   -> ../harness-rag-opening/public/ch2final/（星系、问题环文字、擦肩星的字、neb.json）
"""
import json, math, os, sys, time

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import Cam, add_gauss, add_star_sprite, aces, bloom, build_galaxy, hexlin, hexs, norm, smoothstep, soft_layer, splat, streak_samples, T  # noqa: E402
from planet import make_text_strip, render_planet  # noqa: E402
import frames as FR  # noqa: E402
import m15 as M  # noqa: E402
import final30_hit as HT  # noqa: E402  (r30 续 26: 19.5–24.4 s, the hit and the card)
import final30_fall as FL  # noqa: E402  (r30 续 27: 24.4–26.0 s, the fall into F5's cloud sea)
import final30_open as OP  # noqa: E402  (r30 续 28: 6.0–11.0 s, the side-view opening)

W, H = 1920, 1080
FPS = 60
SHUTTER = 0.5 / FPS                  # 180° at 60 fps
T_A, T_B = M.T_F1, M.T_F2           # 11.0 / 16.5: F1 -> F2
T_O = M.T0                           # 6.0: r30 续 28, the rows start here (6.0–11.0 s: F1's look along the previz's side view)
T_C = M.T_F3                         # 19.5: F2 -> F3 (r30 续 25)
T_D = M.T_DROP                       # 24.4: r30 续 26 ran to here (the hit, the card, the read, #02 turns heavy)
T_E = M.TE                           # 26.0: r30 续 27, the rows run to here (the fall, F5's cloud sea, the crash, the white; 26.0 s is the well's)
T_THIN = 18.6                        # star_thin's depth 14 -> 12 done by here, while the camera still moves (each star fades)
T_EXPO1 = 20.0                       # the exposure table runs to here (the camera stands still from T_C: same galaxy, same value)
Z0, Z1, K = 0.4, 500.0, 32          # fixed log depth slices: edges[0] = 0, edges[-1] = 1e9 as in core.render_galaxy
THIN_TAU = 0.15                      # a thinned near star fades over the depth the camera covers in THIN_TAU, centred on its threshold
OUT = os.path.join(HERE, 'out30')
PUB = os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2final')
EXPO = os.path.join(OUT, 'neb_expo.json')
F1_COL, F2_COL = '#FFE9D0', '#FFE0B8'


def edges(k=K, z0=Z0, z1=Z1):
    e = np.exp(np.linspace(math.log(z0), math.log(z1), k + 1))
    e[0] = 0.0
    e[-1] = 1e9
    return e


def cam_at(t, w=W, h=H):
    s = M.state(float(t))
    return Cam(s['C'], fwd=s['f'], up=(0, 1, 0), vfov=s['vf'], W=w, H=h), s


def sstep(a, b, x):
    return float(smoothstep(a, b, np.asarray(x, float)))


def slerp(a, b, w):
    a, b = norm(a), norm(b)
    d = float(np.clip(a @ b, -1, 1))
    th = math.acos(d)
    if th < 1e-6:
        return a
    return (math.sin((1 - w) * th) * a + math.sin(w * th) * b) / math.sin(th)


# ---------------------------------------------------------------- the look at a time t (11.0–16.5 s)
def w_aim(t):
    """m15's aim weight: 0 on the galaxy core at F1, 1 on the target cluster from 65 % of F1 -> F2 (0 before F1: no extrapolation)"""
    if t < T_A:
        return 0.0
    return float(np.clip(M.pchip([k[0] for k in M.AK], [k[1] for k in M.AK], t)[0], 0, 1))


def w_ring(t):
    """m15.ring_normal's blend F1 -> F2 (the ring turns edge-on over 20–80 % of the swoop)"""
    return sstep(T_A + 0.2 * (T_B - T_A), T_A + 0.8 * (T_B - T_A), t)


def look(t):
    w = sstep(T_A, T_B, t)                     # galaxy parameters
    wa, wr = w_aim(t), w_ring(t)
    w3, wt = sstep(T_B, T_C, t), sstep(T_B, T_THIN, t)     # r30 续 25: F2 -> F3 (frames.setup34 / f3); 0 up to 16.5 s
    return dict(
        kappa=6.0 + (4.0 - 6.0) * w, gas_gain=1.0 + (3.0 - 1.0) * w + (2.2 - 3.0) * w3,
        soft=0.6 + (0.8 - 0.6) * w3, znear=0.4, gas_near=(2.5 + 0.5 * w3, 8.0 + 1.0 * w3), star_near=(1.2 + 0.3 * w3, 3.5 + 0.5 * w3),
        star_thin=(14.0 + (12.0 - 14.0) * wt, 0.06), star_gain=1.0,
        beacon=sstep(M.T_X2, T_B, t) * (1 - w3),   # the cluster's warm glow ahead (F2), from the branch on; gone by F3
        wa=wa, wr=wr,
        lcol=(1 - wa) * hexlin(F1_COL) + wa * hexlin(F2_COL),
        halo_amp=0.3 + (0.5 - 0.3) * w, fill_amp=0.03 + (0.05 - 0.03) * w,
        ring_amp=2.2 + (6.0 - 2.2) * wr + (4.0 - 6.0) * w3, band_amp=0.4 + (2.0 - 0.4) * wr + (1.2 - 2.0) * w3,
        back=0.2 + (0.7 - 0.2) * wr + (0.6 - 0.7) * w3, ring_blur=wr, ring_blur2=w3,
        ring_phase=1 / 6 - 0.012 * (t - T_A),
        f3=w3, bokeh=sstep(BOKEH_T[0], BOKEH_T[1], t) * (1 - sstep(M.T_HIT, M.T_HIT + 0.3, t)), expo_target=0.30 + (0.28 - 0.30) * w3,
        **HT.weights(t),                       # r30 续 26: neutral before the graze
        **FL.weights(t),                       # r30 续 27: neutral before 24.4 s
        **OP.weights(t),                       # r30 续 28: neutral from 11.0 s
    )


# ---------------------------------------------------------------- exposure: smoothed auto-exposure (frames.py: 0.30 / p99.5)
_EXPO = None


def expo(t):
    global _EXPO
    if _EXPO is None:
        _EXPO = json.load(open(EXPO, encoding='utf-8'))
    E = _EXPO
    return float(math.exp(np.interp(t, E['t'], E['log_smooth'])))


# ---------------------------------------------------------------- the galaxy with fixed depth slices (core.render_galaxy otherwise)
def render_galaxy_e(G, cam, edg, kappa=1.0, gas_gain=1.0, soft=0.0, znear=0.05, gas_near=(0.0, 0.0), star_near=(0.0, 0.0),
                    streak=None, star_gain=1.0, star_thin=None, max_sig=400, thin_dz=0.0):
    Hh, Ww, F = cam.H, cam.W, cam.F
    sx, sy, sz = cam.project(G['sp'])
    base = sz > znear
    sm = base & (sx > -60) & (sx < Ww + 60) & (sy > -60) & (sy < Hh + 60)
    mth = np.ones(len(sz), np.float32)
    if star_thin is not None:
        # near stars thinned by a hash, as core.render_galaxy: kept while hash < max(pmin, (z / zt)^2), i.e. while z > zt·sqrt(hash)
        # (always when hash < pmin).  Cut hard, hundreds of bright near stars pop every frame once the camera is in the arms; here each
        # fades over thin_dz (the depth the camera covers in THIN_TAU) centred on its threshold -- as many stars on average, ~9 frames each
        zt, pmin = star_thin
        hsh = ((np.arange(len(sz), dtype=np.uint64) * np.uint64(2654435761)) % np.uint64(1000003)).astype(np.float32) / 1000003.0
        zth = np.where(hsh < pmin, 0.0, zt * np.sqrt(hsh)).astype(np.float32)
        if thin_dz > 0:
            mth = smoothstep(zth - thin_dz / 2, zth + thin_dz / 2, sz).astype(np.float32)
            mth[zth <= 0] = 1.0
        else:
            mth = (sz > zth).astype(np.float32)
        sm &= mth > 0
    gx, gy, gz = cam.project(G['gp'])
    gsig = G['gs'] * F / np.maximum(gz, 1e-3)
    gm = (gz > znear) & (gx > -3 * gsig - 20) & (gx < Ww + 3 * gsig + 20) & (gy > -3 * gsig - 20) & (gy < Hh + 3 * gsig + 20)
    dx, dy, dz = cam.project(G['dp'])
    dsig = G['ds'] * F / np.maximum(dz, 1e-3)
    dm = (dz > znear) & (dx > -3 * dsig - 20) & (dx < Ww + 3 * dsig + 20) & (dy > -3 * dsig - 20) & (dy < Hh + 3 * dsig + 20)
    out = np.zeros((Hh, Ww, 3), np.float32)
    if streak is not None:
        cam0, cam1 = streak
        ax, ay, az = cam0.project(G['sp'])
        bx, by, bz = cam1.project(G['sp'])
        sm &= (az > znear) & (bz > znear)
        # a streak stays while either end is within the margin (core.render_galaxy looks at the head only: a long streak whose
        # head leaves the margin would vanish with its tail still on screen)
        tail_in = (ax > -60) & (ax < Ww + 60) & (ay > -60) & (ay < Hh + 60)
        sm |= base & tail_in & (az > znear) & (bz > znear) & (mth > 0)
    for k in range(len(edg) - 2, -1, -1):
        lo, hi = edg[k], edg[k + 1]
        E = np.zeros((Hh, Ww, 3), np.float32)
        TAU = np.zeros((Hh, Ww, 1), np.float32)
        si = np.nonzero(sm & (sz >= lo) & (sz < hi))[0]
        if len(si):
            z = sz[si]
            wgt = G['sc'][si] * (G['sl'][si] * mth[si] * star_gain * F * F / (z * z + soft * soft))[:, None]
            if star_near[1] > 0:
                wgt *= smoothstep(star_near[0], star_near[1], z)[:, None]
            if streak is not None:
                xs, ys, ww = streak_samples(ax[si], ay[si], bx[si], by[si], wgt)
                E += splat(Hh, Ww, xs, ys, ww)
            else:
                E += splat(Hh, Ww, sx[si], sy[si], wgt)
        gi = np.nonzero(gm & (gz >= lo) & (gz < hi))[0]
        if len(gi):
            z = gz[gi]
            sg = gsig[gi]
            wgt = G['gc'][gi] * (G['gl'][gi] * gas_gain * F * F / (z * z))[:, None]
            if gas_near[1] > 0:
                wgt *= smoothstep(gas_near[0], gas_near[1], z)[:, None]
            lev = np.clip(np.round(np.log2(np.maximum(sg, 0.5)) * 2) / 2, -1, math.log2(max_sig))
            for L in np.unique(lev):
                j = lev == L
                E += soft_layer(Hh, Ww, gx[gi][j], gy[gi][j], wgt[j], 2 ** L)
        di = np.nonzero(dm & (dz >= lo) & (dz < hi))[0]
        if len(di):
            z = dz[di]
            sg = dsig[di]
            wgt = (G['dm'][di] * kappa * F * F / (z * z)) / (G['ds'][di] ** 2) * 0.004
            if gas_near[1] > 0:
                wgt *= smoothstep(gas_near[0], gas_near[1], z)
            lev = np.clip(np.round(np.log2(np.maximum(sg, 0.5)) * 2) / 2, -1, math.log2(max_sig))
            for L in np.unique(lev):
                j = lev == L
                TAU += soft_layer(Hh, Ww, dx[di][j], dy[di][j], wgt[j], 2 ** L)
        att = np.exp(-TAU)
        out = out * att + E * np.sqrt(att)
    return out


def galaxy_at(G, t, w=W, h=H, k=K):
    """the exposed-1 galaxy HDR at t with this round's slicing and the trailing 180° shutter"""
    cam, s = cam_at(t, w, h)
    cam0, _ = cam_at(t - SHUTTER, w, h)
    L = look(t)
    hdr = render_galaxy_e(G, cam, edges(k), kappa=L['kappa'], gas_gain=L['gas_gain'], soft=L['soft'], znear=L['znear'],
                          gas_near=L['gas_near'], star_near=L['star_near'], streak=(cam0, cam), star_gain=L['star_gain'],
                          star_thin=L['star_thin'], thin_dz=float(np.linalg.norm(cam.pos - cam0.pos)) / SHUTTER * THIN_TAU)
    return hdr, cam, s, L


def auto_expo(hdr, target=0.30):
    return target / float(np.percentile(hdr.mean(-1), 99.5))


# ---------------------------------------------------------------- planet + ring, sprites (the keyframes' calls, parameters from look())
_STRIP = None


def ring_strips():
    global _STRIP
    if _STRIP is None:
        g, b = make_text_strip(FR.Q_TEXT, reps=3, size=96)
        _STRIP = (g, b, cv2.GaussianBlur(g, (0, 0), 3))      # F2 blurs the glyphs (the ring spins past): σ 3 strip px
    return _STRIP


_STRIP2 = None


def ring_strip2():
    """F3's ring glyphs: blurred σ 2 (frames.f3)"""
    global _STRIP2
    if _STRIP2 is None:
        _STRIP2 = cv2.GaussianBlur(ring_strips()[0], (0, 0), 2)
    return _STRIP2


def ring_basis(t, n):
    """e1 from the F1 camera direction projected on the current ring plane (fixed in the world, as world1.ts); e2's sign as F1's"""
    s1 = M.state(T_A)
    ref = s1['C'] - s1['P']
    e1 = norm(ref - (ref @ n) * n)
    e2 = np.cross(n, e1)
    n1 = M.ring_normal(T_A)
    e11 = norm(ref - (ref @ n1) * n1)
    rr = s1['r'] - (s1['r'] @ n1) * n1
    if np.cross(n1, e11) @ rr < 0:                             # planet.ring_frame flips e2 toward the camera's right at F1
        e2 = -e2
    return e1, e2


def lcol_hex(L):
    """the key light's colour, F1's -> F2's, as the hex render_planet takes (the GPU gets hexlin of the same string)"""
    return '#%02X%02X%02X' % tuple(int(round(min(1.0, float(c)) ** (1 / 2.2) * 255)) for c in L['lcol'])


def planet_light(t, cam, s, L):
    P = np.asarray(s['P'], float)
    l1 = norm(np.zeros(3) - P)                                  # F1: lit from the galaxy core
    l2 = norm(T - P + cam.u * 8)                                # F2: from the target cluster, a little from above
    l12 = slerp(l1, l2, L['wa'])
    if L.get('f3', 0.0) <= 0:
        return l12
    return slerp(l12, norm(np.asarray(M.P02) - P), L['f3'])     # F3: toward #02 (r30 续 25)


def planet_at(hdr, t, cam, s, L):
    P = np.asarray(s['P'], float)
    if L['ps'] <= 0.015:                       # r30 续 26: merged into #02 (the previz hides it below 0.015)
        return None
    Rp = M.R * L['ps']
    n = norm(M.ring_normal(t))
    e1, e2 = ring_basis(t, n)
    g, b, gb = ring_strips()
    gl = (1 - L['ring_blur']) * g + L['ring_blur'] * gb
    if L.get('ring_blur2', 0.0) > 0:
        gl = (1 - L['ring_blur2']) * gl + L['ring_blur2'] * ring_strip2()
    tex = (gl, b)
    ring = dict(n=n, e1=e1, e2=e2, r_in=1.36 * Rp, r_out=1.68 * Rp, tex=tex, phase=L['ring_phase'], amp=L['ring_amp'],
                band_amp=L['band_amp'], back=L['back'])
    ra = L['ring_a'] * L['ring_in']
    if ra < 1:
        ring['fade'] = lambda phi, a=ra: a              # the ring scatters at the hit; r30 续 28: it comes in as the glyphs arrive (7.85–8.15 s)
    return render_planet(hdr, cam, P, Rp, planet_light(t, cam, s, L), Lcol=lcol_hex(L), ring=ring, ss=3, halo=0.3,
                         halo_amp=L['halo_amp'], fill_amp=L['fill_amp'])


_FG = None


def fg_star_dirs():
    """F1's five foreground stars (frames.fg_stars, seed 5, same avoid list), as world directions from F1's camera"""
    global _FG
    if _FG is not None:
        return _FG
    cam, s = cam_at(T_A)
    F = cam.F
    px, py, pz = cam.project(np.asarray(s['P'])[None])
    dist = np.linalg.norm(np.asarray(s['P']) - cam.pos)
    rpx = F * math.tan(math.asin(min(0.999, M.R / dist)))
    avoid = [(float(px[0]), float(py[0]), rpx * 1.9), (1230.0, 400.0, 700.0)]
    rng = np.random.default_rng(5)
    out, k, tries = [], 0, 0
    while k < 5 and tries < 500:
        tries += 1
        x, y = rng.uniform(0.03, 0.97) * W, rng.uniform(0.05, 0.95) * H
        if any(math.hypot(x - ax, y - ay) < ar for ax, ay, ar in avoid):
            continue
        a = rng.uniform(0.25, 1.0) ** 2
        col = ['#DCE2FF', '#BFC6FF', '#FFF2D8', '#E8DCFF'][k % 4]
        out.append(dict(d=cam.ray(np.array(x), np.array(y)).tolist(), a=float(a), col=col))
        k += 1
    _FG = out
    return out


def fly_near(t, tk):
    return math.exp(-((t - tk) ** 2) / (2 * 0.12 ** 2))


GLIMPSE_W, GLIMPSE_H = 300, 110


def glimpse(k):
    gm = FR.text_glimpse(GLIMPSE_W, GLIMPSE_H, n_lines=3, chars=12, size=20, seed=k + 3)
    ker = np.full((1, 8), 1 / 8, np.float32)
    return cv2.filter2D(gm, -1, ker)


def beacon_at(hdr, cam, L):
    """the target cluster's warm glow ahead (F2's two gaussians), before the planet as in frames.py"""
    if L['beacon'] > 1e-4:
        tx, ty, tz = cam.project(T[None])
        if tz[0] > 0:
            add_gauss(hdr, float(tx[0]), float(ty[0]), 60, hexlin('#FFBE6A'), 0.10 * L['beacon'])
            add_gauss(hdr, float(tx[0]), float(ty[0]), 16, hexlin('#FFE0A8'), 0.25 * L['beacon'])


# ---------------------------------------------------------------- F3's elements (r30 续 25), fading in over 16.5–19.5 s
P02, P07 = np.asarray(M.P02, float), np.asarray(M.P07, float)
N_MARKS, MARK_W, MARK_H = 9, 84, 48     # frames.glyph_marks at sc 1: 9 stars, masks int(80 sc) + 4 x int(44 sc) + 4
WAKE_T = 0.28                            # the wake's centre line = the planet's last 0.28 s (260 px at 19.5 s, F3's length)
BOKEH = [(1720.0, 150.0, 120.0, '#8FB4FF', 6.0), (1830.0, 880.0, 95.0, '#FFBE6A', 7.5), (120.0, 950.0, 150.0, '#B58CFF', 5.0)]
BOKEH_T = (18.6, 19.4)                   # the bokeh fade in while the camera brakes (F3's spots and sizes at 19.5 s)
_MARKS = None


def marks(G):
    """the 9 cluster stars nearest F3's camera (frames.glyph_marks' choice, kept fixed) and their masks (seed 7 + i, blurred 0.6)"""
    global _MARKS
    if _MARKS is None:
        cam, _ = cam_at(T_C)
        x, y, z = cam.project(G['tcs'])
        order = np.argsort(z)[:N_MARKS]
        masks = [cv2.GaussianBlur(FR.text_glimpse(MARK_W, MARK_H, n_lines=2, chars=4, size=11, seed=7 + i), (0, 0), 0.6) for i in range(N_MARKS)]
        _MARKS = (np.asarray(G['tcs'], np.float64)[order], masks)
    return _MARKS


def cluster_at(hdr, t, cam, L, G):
    """F3's #02 / #07 (add_star_sprite) and the glyph marks in the 9 nearest cluster stars, × the F2 -> F3 weight; before the planet"""
    w = L.get('f3', 0.0)
    if w <= 1e-4:
        return
    HT.star02_07(hdr, t, cam, L, w)          # F3's #02 (gone at the hit) and #07 (F3 -> F4 after the graze)
    wm = w * L['hfade']                      # the glyph marks fade at the hit (F4 lights the stars by similarity instead)
    if wm <= 1e-4:
        return
    pos, masks = marks(G)
    x, y, z = cam.project(pos)
    for i in range(N_MARKS):
        if z[i] > 0.05:
            FR.add_mask_hdr(hdr, masks[i], float(x[i]) + 7, float(y[i]) - 5, hexlin('#FFE0A8'), 0.14 * wm)


_PG = None


def path_grid():
    """the planet's position on the 120 Hz grid of neb.json's rows (the GPU interpolates the same rows)"""
    global _PG
    if _PG is None:
        ts = np.round(np.arange(T_O - SHUTTER, T_E + 1e-9, SHUTTER), 6)
        _PG = (float(ts[0]), np.array([np.asarray(M.state(float(t))['P'], float) for t in ts]))
    return _PG


def planet_path(tq):
    t0, P = path_grid()
    j = (np.asarray(tq, float) - t0) / SHUTTER
    k = np.clip(np.floor(j).astype(np.int64), 0, len(P) - 2)
    f = (j - k)[:, None]
    return P[k] * (1 - f) + P[k + 1] * f


def wake_at(hdr, t, cam, L):
    """F3's wake behind the planet, along its own path: 5 lines (offsets (k − 2)·3.5 px × (1, 0.3); the centre line the last WAKE_T s,
    the others in proportion to F3's 260 / 235 / 210 px), 200 points each, 0.06 (1 − s)^1.5 × #CFC6FF, side lines × 0.45, blurred 1.5 px"""
    w = L.get('f3', 0.0) * L['trail_a']
    if w <= 1e-4:
        return
    xs = np.linspace(0, 1, 200)
    col = hexlin('#CFC6FF')
    m = L['trail_m']                         # r30 续 26: after the hit the wake stays where the planet went in and becomes F4's trail:
    te = min(t, M.T_HIT)                     # the side lines go, the centre line reaches back 0.55 s, 0.06 -> 0.05
    X, Y, Wt = [], [], []
    for k in range(5):
        ox = (k - 2) * 3.5
        if k == 2:
            dur, amp = WAKE_T + (0.55 - WAKE_T) * m, 0.06 + (0.05 - 0.06) * m
        else:
            dur, amp = WAKE_T * (260 - 25 * abs(k - 2)) / 260, 0.06 * 0.45 * (1 - m)
        if amp <= 0:
            continue
        x, y, z = cam.project(planet_path(te - xs * dur))
        if not (z > 0.05).all():
            continue
        X.append(x + ox)
        Y.append(y + ox * 0.3)
        Wt.append(col[None] * (amp * (1 - xs) ** 1.5 * w)[:, None])
    if X:
        hdr += cv2.GaussianBlur(splat(H, W, np.concatenate(X), np.concatenate(Y), np.concatenate(Wt).astype(np.float32)), (0, 0), 1.5)


_BK = None


def bokeh_pts():
    """F3's three bokeh as near stars: at F3's camera, depth z3 along the ray through F3's spot; radius = K |1/z − 1/z_cluster|"""
    global _BK
    if _BK is None:
        cam, _ = cam_at(T_C)
        zf = float((T - cam.pos) @ cam.f)
        _BK = []
        for x, y, r, col, z3 in BOKEH:
            d = cam.ray(np.array(x), np.array(y))
            _BK.append((cam.pos + d * (z3 / float(d @ cam.f)), r / abs(1 / z3 - 1 / zf), col))
    return _BK


def bokeh_at(hdr, t, cam, L):
    a = L.get('bokeh', 0.0)
    if a <= 1e-4:
        return
    zf = float((T - cam.pos) @ cam.f)
    for B, Kb, col in bokeh_pts():
        x, y, z = cam.project(B[None])
        if z[0] > 0.05:
            FR.bokeh(hdr, float(x[0]), float(y[0]), Kb * abs(1 / float(z[0]) - 1 / zf), hexlin(col), amp=0.018 * a, rim=0.35)


def sprites_at(hdr, t, cam, L):
    """F1's foreground stars (far directions) and the ten fly-by stars (F2's hero star style), after the planet"""
    fa = 1.0 - L.get('f3', 0.0)                                  # r30 续 25: F1's foreground stars fade out by F3 (it has none)
    for st in fg_star_dirs():
        x, y, z = cam.project((cam.pos + np.asarray(st['d']) * 1e4)[None])
        if z[0] > 0 and fa > 1e-4:
            a = st['a']
            add_star_sprite(hdr, float(x[0]), float(y[0]), hexlin(st['col']), amp=a * 0.35 * fa, core=1.4, halo=5, spikes=0.22 * a * fa,
                            spike_len=14 + 34 * a, angle=math.radians(12))
    fade = sstep(M.T_X3 - 1.3, M.T_X3 - 0.7, t)                 # the previz: the fly-bys come in before arm 0
    for k, (tk, p) in enumerate(M.FLY):
        nr = fly_near(t, tk) * fade
        if nr < 1e-3:
            continue
        x, y, z = cam.project(np.asarray(p)[None])
        if z[0] <= 0.05:
            continue
        x, y = float(x[0]), float(y[0])
        col = hexlin('#FFF2D8' if k % 3 == 2 else '#DCE2FF')
        add_star_sprite(hdr, x, y, col, amp=1.6 * nr, core=2.7, halo=16, spikes=0.5 * nr, spike_len=150 * nr, anamorph=0.25 * nr,
                        ana_len=520 * nr, angle=math.radians(8))
        if abs(t - tk) < 0.05:                                   # 2–3 frames of unreadable text (6 at 60 fps)
            FR.add_mask_hdr(hdr, glimpse(k), x - 150, y + 18, hexlin('#E6EBFF'), 0.12)


def finish_ref(hdr, t, grain=False, vignette=0.35, white=0.0, bgk=1.0):
    """core.finish with F1/F2's settings (F5: vignette 0.32); grain off by default (the GPU's grain is its own noise: compare without);
    white: r30 续 27, the 25.92–26.0 s white over the finished image (#EEF3FF)"""
    Hh, Ww = hdr.shape[:2]
    disp = aces(hdr) ** (1 / 2.2)
    tt = np.linspace(0, 1, Hh, dtype=np.float32)[:, None, None]
    bot = hexs('#07061A') * (1 - bgk) + hexs('#120F33') * bgk          # r30 续 28: 6.0–6.3 s from Ch2Camp's flat #07061A
    bg = hexs('#07061A') * (1 - tt) + bot * tt
    disp = 1 - (1 - disp) * (1 - bg)
    yy, xx = np.mgrid[0:Hh, 0:Ww].astype(np.float32)
    rr = ((xx - Ww / 2) / (Ww / 2)) ** 2 * 0.6 + ((yy - Hh / 2) / (Hh / 2)) ** 2 * 0.4
    disp = disp * (1 - vignette * np.clip(rr, 0, 1.5) ** 1.3)[..., None]
    if grain:
        rng = np.random.default_rng(int(round(t * FPS)))
        disp = disp + rng.normal(0, 0.012, (Hh, Ww, 1)).astype(np.float32) * (0.6 + 0.4 * disp)
    disp = np.clip(disp, 0, 1)
    if white > 0:
        disp = disp * (1 - white) + hexs(FL.WHITE) * white
    return disp


def render_fall(G, t, grain=False):
    """r30 续 27, 24.4–26.0 s: the 3D galaxy (with what is left of 19.5–24.4 s) fades as F5's sky and band and the cloud sea come in
    (wb), then F5's mist, haze and moon, the meteor (trail, head, glyphs, the crash); F5's bloom 0.9 / vignette 0.32 by wb; the white"""
    cam, s = cam_at(t)
    L = look(t)
    wb = L['wb']
    hdr = np.zeros((H, W, 3), np.float32)
    if wb < 1:
        hdr3, cam, s, L = galaxy_at(G, t)
        hdr3 *= expo(t)
        cluster_at(hdr3, t, cam, L, G)
        sprites_at(hdr3, t, cam, L)
        HT.hdr_at(hdr3, t, cam, L, G)
        hdr += hdr3 * (1 - wb)
    if wb > 0:
        sky, add = FL.sky_layers(cam, FL.band_at(G, t))
        col, alpha = FL.clouds(cam, t)
        hdr = (hdr + sky * wb) * (1 - alpha * wb)[..., None] + col * (alpha * 0.5 * wb * FL.CLOUD_GAIN)[..., None] + add * wb
    FL.meteor_at(hdr, t, cam, L)
    hdr = bloom(hdr.astype(np.float32), strength=1.0 - 0.1 * wb)
    return finish_ref(hdr, t, grain, vignette=0.35 - 0.03 * wb, white=L['white']), hdr


def render_ref(G, t, grain=False):
    """frames.py's order: galaxy -> exposure -> cluster glow -> planet -> stars -> bloom -> finish"""
    if t >= T_D - 1e-9:
        return render_fall(G, t, grain)
    hdr, cam, s, L = galaxy_at(G, t)
    hdr *= expo(t)
    opening = t < T_A - 1e-9             # r30 续 28: the dust and the glyphs behind the planet, the planet, those in front, the dot, the flare
    if opening:
        cam0, _ = cam_at(t - SHUTTER)
        zP = float((np.asarray(s['P'], float) - cam.pos) @ cam.f)
        OP.dust_at(hdr, cam, cam0, L, zP, 1e9)
        OP.glyphs_at(hdr, t, cam, L, zP, True)
    beacon_at(hdr, cam, L)
    cluster_at(hdr, t, cam, L, G)        # r30 续 25: F3's #02 / #07 and glyph marks (frames.f3: before the planet)
    planet_at(hdr, t, cam, s, L)
    if opening:
        OP.glyphs_at(hdr, t, cam, L, zP, False)
        OP.dust_at(hdr, cam, cam0, L, 0.0, zP)
        OP.dot_at(hdr, t, cam, L)
        OP.diamond_at(hdr, t, cam, L)
    wake_at(hdr, t, cam, L)              # F3: the wake, then the bokeh
    bokeh_at(hdr, t, cam, L)
    sprites_at(hdr, t, cam, L)
    HT.hdr_at(hdr, t, cam, L, G)         # r30 续 26: F4's sim stars, #07's wave, the flash, the shock waves, shards, sparks, the heavy head
    hdr = bloom(hdr)
    disp = finish_ref(hdr, t, grain, vignette=0.35 * L['bgk'], bgk=L['bgk'])
    if L['qA'] > 0 or L['open'] > 0 or L['lab07'] > 0 or L['lit'] > 0:
        disp = np.clip(HT.ui_at(disp.astype(np.float64), t, cam, L, G), 0, 1)   # the card etc. on the finished image (F4: no grain on it)
    return disp, hdr


# ---------------------------------------------------------------- CLI
def cmd_ref(args):
    grain = '--grain' in args
    ts = [float(a) for a in args if not a.startswith('--')]
    os.makedirs(os.path.join(OUT, 'ref'), exist_ok=True)
    G = build_galaxy()
    for t in ts:
        t0 = time.time()
        disp, _ = render_ref(G, t, grain)
        p = os.path.join(OUT, 'ref', 'neb_%06.3f%s.png' % (t, '_grain' if grain else ''))
        cv2.imwrite(p, cv2.cvtColor((np.clip(disp, 0, 1) * 255 + 0.5).astype(np.uint8), cv2.COLOR_RGB2BGR))
        print('%.3f s -> %s  (%.1f s, exposure %.4f)' % (t, p, time.time() - t0, expo(t)), flush=True)


def cmd_expo(args):
    """auto-exposure every 0.1 s on the galaxy alone (full size, this round's slicing), smoothed in log space (σ 0.15 s).
    r30 续 25: to T_C (the target 0.30 -> 0.28 with F3), then flat to T_EXPO1 (the camera stands still from T_C: same galaxy).
    Values up to T_B already in the table (same look there) are reused unless --all"""
    os.makedirs(OUT, exist_ok=True)
    G = build_galaxy()
    ts = np.round(np.arange(T_A, T_C + 1e-9, 0.1), 3)
    old = {}
    if os.path.exists(EXPO) and '--all' not in args:
        E0 = json.load(open(EXPO, encoding='utf-8'))
        old = {round(float(t), 3): float(r) for t, r in zip(E0['t'], E0['raw'])}
    raw = []
    for t in ts:
        t = float(t)
        if t <= T_B + 1e-9 and round(t, 3) in old:
            raw.append(old[round(t, 3)])
            continue
        t0 = time.time()
        hdr, cam, s, L = galaxy_at(G, t)
        raw.append(auto_expo(hdr, L['expo_target']))
        print('%.2f  expo %.6f  (%.1f s)' % (t, raw[-1], time.time() - t0), flush=True)
    tx = np.round(np.arange(T_C + 0.1, T_EXPO1 + 1e-9, 0.1), 3)
    ts = np.concatenate([ts, tx])
    raw += [raw[-1]] * len(tx)
    lg = np.log(np.array(raw))
    sig = 0.15 / 0.1
    r = int(math.ceil(3 * sig))
    pad = np.concatenate([lg[r:0:-1], lg, lg[-2:-r - 2:-1]])          # reflect at the ends
    ker = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * sig * sig))
    sm = np.convolve(pad, ker / ker.sum(), mode='valid')
    json.dump(dict(t=ts.tolist(), raw=[float(x) for x in raw], log_raw=lg.tolist(), log_smooth=sm.tolist(),
                   note='0.30 (F1, F2) -> 0.28 (F3, from 16.5 s) / p99.5 of the galaxy HDR (frames.py), every 0.1 s, flat after %.1f s '
                        '(the camera stands still), log-smoothed with a 0.15 s gaussian' % T_C),
              open(EXPO, 'w', encoding='utf-8'), indent=1)
    print('->', EXPO)


def cmd_export(args):
    """GPU data for Ch2Final (src/ch2final/nebula.ts): the full galaxy, the ring's text strip, the fly-bys' text, the look table"""
    os.makedirs(PUB, exist_ok=True)
    G = build_galaxy()
    ns, ng, nd = len(G['sp']), len(G['gp']), len(G['dp'])
    with open(os.path.join(PUB, 'galaxy.bin'), 'wb') as fo:
        fo.write(np.array([0x32474147, ns, ng, nd], '<u4').tobytes())                 # 'GAG2'
        fo.write(np.concatenate([G['sp'], G['sc'] * G['sl'][:, None]], 1).astype('<f4').tobytes())
        fo.write(np.concatenate([G['gp'], G['gc'] * G['gl'][:, None], G['gs'][:, None]], 1).astype('<f4').tobytes())
        fo.write(np.concatenate([G['dp'], (G['dm'] / G['ds'] ** 2 * 0.004)[:, None], G['ds'][:, None]], 1).astype('<f4').tobytes())
    g, b, gb = ring_strips()
    Image.fromarray((np.stack([g, b, gb], -1) * 255 + 0.5).clip(0, 255).astype(np.uint8)).save(os.path.join(PUB, 'ring_strip.png'))
    atlas = np.concatenate([glimpse(k) for k in range(len(M.FLY))], 0)
    Image.fromarray((atlas * 255 + 0.5).clip(0, 255).astype(np.uint8)).save(os.path.join(PUB, 'glimpse.png'))
    # r30 续 25: F3's ring blur (σ 2) and the glyph marks' masks, stacked
    Image.fromarray((ring_strip2() * 255 + 0.5).clip(0, 255).astype(np.uint8)).save(os.path.join(PUB, 'ring_strip2.png'))
    mpos, masks = marks(G)
    Image.fromarray((np.concatenate(masks, 0) * 255 + 0.5).clip(0, 255).astype(np.uint8)).save(os.path.join(PUB, 'marks.png'))
    # the look at 120 Hz (every frame time and every shutter start at 60 fps are on this grid)
    ts = np.round(np.arange(T_O - SHUTTER, T_E + 1e-9, SHUTTER), 6)
    rows = []
    for t in ts:
        t = float(t)
        cam, s = cam_at(t)
        L = look(t)
        P = np.asarray(s['P'], float)
        n = norm(M.ring_normal(t))
        e1, e2 = ring_basis(t, n)
        rows.append(dict(t=round(t, 6), C=cam.pos.tolist(), r=cam.r.tolist(), u=cam.u.tolist(), f=cam.f.tolist(), F=cam.F, P=P.tolist(),
                         Lb=planet_light(t, cam, s, L).tolist(), n=n.tolist(), e1=e1.tolist(), e2=e2.tolist(),
                         lcol=[float(c) for c in hexlin(lcol_hex(L))], expo=expo(t),
                         **{k: ([float(x) for x in v] if isinstance(v, (tuple, list)) else float(v)) for k, v in L.items() if k not in ('lcol',)},
                         **({'band': FL.band_row(t)} if t >= T_D - 0.02 else {})))      # r30 续 27: F5's band camera
    neb = dict(t0=float(ts[0]), dt=SHUTTER, rows=rows, W=W, H=H, fps=FPS, shutter=SHUTTER, R=M.R, T=list(map(float, T)),
               edges=[float(x) for x in edges()], K=K, z0=Z0, z1=Z1, thin_tau=THIN_TAU,
               fly=[[float(tk)] + [float(v) for v in p] for tk, p in M.FLY], fly_fade=[M.T_X3 - 1.3, M.T_X3 - 0.7],
               fg=fg_star_dirs(), glimpse=[GLIMPSE_W, GLIMPSE_H, len(M.FLY)],
               ring_strip=list(ring_strips()[0].shape),
               f3=dict(p02=P02.tolist(), p07=P07.tolist(), marks=mpos.tolist(), mark=[MARK_W, MARK_H], wake_t=WAKE_T,
                       bokeh=[dict(p=Bp.tolist(), k=float(Kb), col=col) for Bp, Kb, col in bokeh_pts()]),
               keys=dict(T0=T_O, T_F1=T_A, T_F2=T_B, T_F3=T_C, T_DROP=T_D, T_HIT=M.T_HIT, T_E=T_E, T_X1=M.T_X1, T_X2=M.T_X2, T_X3=M.T_X3))
    json.dump(neb, open(os.path.join(PUB, 'neb.json'), 'w', encoding='utf-8'), separators=(',', ':'))
    HT.export(os.path.join(PUB, 'hit'), G)      # r30 续 26: hit.json, sparks.png, ui.png
    FL.export(os.path.join(PUB, 'fall'), G)     # r30 续 27: fall.json, hf.bin.gz, mist.png, glyphs.png
    OP.export(os.path.join(PUB, 'open'))        # r30 续 28: open.json, glyphs.png, shadow.png
    print('galaxy %d stars, %d gas, %d dust -> %s (%d MB); neb.json %d rows' % (ns, ng, nd, PUB, os.path.getsize(os.path.join(PUB, 'galaxy.bin')) >> 20, len(rows)))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'ref'
    dict(ref=cmd_ref, expo=cmd_expo, export=cmd_export)[cmd](sys.argv[2:])
