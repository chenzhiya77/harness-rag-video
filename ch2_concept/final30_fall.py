#!/usr/bin/env python3
"""
第 30 轮（续 27）· 星云 ③ 24.4–26.0 s：坠落、F5 的云海和天、撞进云顶、白闪（frames.f5 的画法，运动照预演 m15 / world1.ts）。
final30_nebula 在 t ≥ 24.4 s 用这里的：
  weights(t)   权重（导进 neb.json 的行）：wb（云海、天、F5 的星河显出来：sstep(24.4, 25.0)，预演的 sea）、crash（25.70 s 撞进云顶，
               从里面亮到白闪）、white（25.92–26.0 s，显示空间盖 #EEF3FF，26.0 s 起云井那段接着退）、head（流星头进云就灭）、trail（尾巴进云后 0.15 s 淡掉）
  band_cam(t)  F5 的星河：F5 自己那个机位（盘里 r 58、高 2.2 gu、对着银心、倾 8°、视角 80°）渲的，按方向挂在天上——镜头相对 25.0 s 的转动
               同样转给它，焦距跟着镜头变（25.0 s 正好是 F5 那张）；用户定的：24.4–25.0 s 云海显出来的同时，3D 的星系换成它
  clouds(cam)  clouds.render_clouds 的同一套（高度场上的光线步进 170 步、月光的软阴影 14 步、银边、点光、雾），高度场存成半浮点
               （GPU 读同一份），双线性自己插（cv2.remap 的 1/32 不要），抖动换成 PCG 哈希（GPU 一样算）；高度场照预演摆
               （最高那团在 #02 的落点下面），竖直方向挪了 0.097 gu，让全分辨率的云顶正好在 25.70 s 碰上流星
  sky / mist / haze / moon   F5 的天（地平线上下的渐变、月晕）、薄雾（F5 的 fbm 贴图，跟着地平线走）、地平线的雾带、月牙；月亮照 F5 的位置
  meteor       流星头（续 26 变重的那颗，F5 的画法）、F5 的尾巴（沿真走过的路，最近 0.6 s，四档模糊）、12 个字（F5 的 glyph_trail 的样子，
               照预演每 0.11 s 从流星上掉一个、漂 0.9 s）、撞进云顶后云里的光（点光加亮、一团暖光）
收尾：泛光 1.0 -> 0.9、暗角 0.35 -> 0.32 跟着 wb 过渡（F5 的设置）。
"""
import json, math, os, sys

import cv2
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import Cam, add_gauss, add_star_sprite, aim, arm_th, font, hexlin, hexs, norm, smoothstep, SERIF, splat  # noqa: E402
import m15 as M  # noqa: E402

W, H = 1920, 1080
T_DROP, T_F5, T_CRASH, T_FL0, T_E = M.T_DROP, M.T_F5, M.T_CRASH, M.T_FL0, M.TE
SKY = json.load(open(os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2previz', 'sky.json'), encoding='utf-8'))
F62 = 540.0 / math.tan(math.radians(31.0))
F80 = 540.0 / math.tan(math.radians(40.0))
BAND_S = F62 / F80                     # F5 pastes an 80° render into a 62° frame
BAND_LOOK = dict(kappa=5.0, soft=1.0, znear=0.5, gas_near=(4.0, 12.0), star_near=(2.0, 6.0), star_thin=(12.0, 0.08), gas_gain=1.5)
TRAIL_T = 0.6                          # the trail = the last 0.6 s of the fall (F5's streak is the whole fall so far: 24.4 -> 25.0)
GLY_T0, GLY_DT, GLY_LIFE = T_DROP + 0.08, 0.11, 0.9    # the previz: a glyph drops off the meteor every 0.11 s and drifts for 0.9 s
WHITE = '#EEF3FF'
CLOUD_GAIN = 0.88                      # the previz's patch of the sea turns more lit tops to the moon than F5's: 25.0 s matched to F5's L* (r30 续 27)


def sstep(a, b, x):
    return float(smoothstep(a, b, np.asarray(x, float)))


def weights(t):
    """neutral before 24.4 s"""
    return dict(wb=sstep(T_DROP, T_F5, t), crash=sstep(T_CRASH, T_FL0 + 0.04, t), white=sstep(T_FL0, T_E, t),
                head=1 - sstep(T_CRASH, T_CRASH + 0.03, t), trail=1 - sstep(T_CRASH, T_CRASH + 0.15, t))


# ---------------------------------------------------------------- the cloud sea (clouds.make_heightfield, placed as the previz, half floats)
_HF = None


def hfield():
    global _HF
    if _HF is None:
        from clouds import make_heightfield
        hf = make_heightfield()
        q = {k: hf[k].astype(np.float16).astype(np.float32) for k in ('h', 'gx', 'gz')}
        cl = SKY['cloud']
        sc, x0, z0 = float(cl['scale']), float(cl['x0']), float(cl['z0'])
        N, L = int(hf['N']), float(hf['L'])
        px, pz = (M.P02[0] - x0) / sc, (M.P02[2] - z0) / sc
        hc = float(bilin(q['h'], np.array([px], np.float32), np.array([pz], np.float32), N, L)[0])
        y0 = float(M.Y_CLOUD - hc * sc)              # the full-res cloud top under #02's fall line is at m15.Y_CLOUD (25.70 s)
        _HF = dict(q, N=N, L=L, sc=sc, x0=x0, y0=y0, z0=z0, hmin=float(q['h'].min()), hmax=float(q['h'].max()), y0_previz=float(cl['y0']))
    return _HF


def bilin(tex, x, z, N, L):
    """clouds.sample's convention (cv2.remap, pixel centres at integers, wrap), exact float32 bilinear"""
    mx = (np.mod(x / np.float32(L), np.float32(1.0)) * np.float32(N)).astype(np.float32)
    mz = (np.mod(z / np.float32(L), np.float32(1.0)) * np.float32(N)).astype(np.float32)
    i0 = np.floor(mx).astype(np.int64)
    j0 = np.floor(mz).astype(np.int64)
    fu = (mx - i0).astype(np.float32)
    fv = (mz - j0).astype(np.float32)
    i0 %= N
    j0 %= N
    i1, j1 = (i0 + 1) % N, (j0 + 1) % N
    return ((np.float32(1) - fu) * (np.float32(1) - fv) * tex[j0, i0] + fu * (np.float32(1) - fv) * tex[j0, i1]
            + (np.float32(1) - fu) * fv * tex[j1, i0] + fu * fv * tex[j1, i1]).astype(np.float32)


def to_hf(P):
    F_ = hfield()
    return np.array([(P[0] - F_['x0']) / F_['sc'], (P[1] - F_['y0']) / F_['sc'], (P[2] - F_['z0']) / F_['sc']])


def pcg(v):
    v = v.astype(np.uint64)
    st = (v * np.uint64(747796405) + np.uint64(2891336453)) & np.uint64(0xFFFFFFFF)
    wd = (((st >> ((st >> np.uint64(28)) + np.uint64(4))) ^ st) * np.uint64(277803737)) & np.uint64(0xFFFFFFFF)
    return ((wd >> np.uint64(22)) ^ wd) & np.uint64(0xFFFFFFFF)


def jitter(xs, ys):
    return ((pcg((xs.astype(np.uint64) + pcg(ys)) & np.uint64(0xFFFFFFFF)) >> np.uint64(8)).astype(np.float32) / np.float32(16777216.0))


MOON = None


def moon_dir():
    """F5's moon spot (300, 105) at the previz's 25.0 s camera (m15.moon_dir puts it ~3° off, at (223, 88))"""
    global MOON
    if MOON is None:
        s = M.state(T_F5)
        MOON = norm(Cam(s['C'], fwd=s['f'], up=(0, 1, 0), vfov=s['vf']).ray(np.array(300.), np.array(105.)))
    return MOON


def light_at(t):
    """the meteor's point light in hf units: on the meteor; in the cloud it stays just under the top, brighter as the cloud lights up"""
    w = weights(t)
    P = np.asarray(M.meteor(t), float)
    P[1] = max(P[1], M.Y_CLOUD - 0.8)
    return to_hf(P), 2.2 * (1 + 8 * w['crash'])


def sub_at(t):
    """the meteor's light is inside the cloud: the dome glows through (render_clouds' surface light would leave the face right above it dark)"""
    return sstep(T_CRASH - 0.05, T_CRASH + 0.05, t)


def clouds(cam, t):
    """clouds.render_clouds (steps 170, fog_d 110, shadow_steps 14, F5's colours) from cam (world gu); returns col (HDR), alpha"""
    F_ = hfield()
    N, L, sc = F_['N'], F_['L'], F_['sc']
    f32 = np.float32
    ys, xs = np.mgrid[0:H, 0:W]
    d = cam.ray(xs + 0.5, ys + 0.5).astype(f32)
    dx, dy, dz = d[..., 0], d[..., 1], d[..., 2]
    ch = to_hf(cam.pos).astype(f32)
    cx, cy, cz = ch[0], ch[1], ch[2]
    hmax, hmin = f32(F_['hmax']), f32(F_['hmin'])
    col = np.zeros((H, W, 3), f32)
    alpha = np.zeros((H, W), f32)
    down = dy < f32(-1e-4)
    if not down.any():
        return col, alpha
    sel = np.nonzero(down)
    dx_, dy_, dz_ = dx[sel], dy[sel], dz[sel]
    ndy = -np.minimum(dy_, f32(-1e-4))
    t0 = np.maximum((cy - hmax) / ndy, f32(0)).astype(f32)
    t1 = np.minimum((cy - hmin) / ndy, f32(420.0)).astype(f32)
    jit = jitter(xs[sel], ys[sel])
    tp = t0.copy()
    dp_ = ((cy + dy_ * tp) - bilin(F_['h'], cx + dx_ * tp, cz + dz_ * tp, N, L)).astype(f32)
    hit = np.zeros(len(dx_), bool)
    th = np.full(len(dx_), np.inf, f32)
    steps = 170
    for k in range(1, steps + 1):
        kk = f32(k) - jit * f32(1 if k < steps else 0)
        f = np.power(np.clip(kk, f32(0), f32(steps)) / f32(steps), f32(1.6)).astype(f32)
        tt = (t0 + (t1 - t0) * f).astype(f32)
        y = (cy + dy_ * tt).astype(f32)
        diff = (y - bilin(F_['h'], cx + dx_ * tt, cz + dz_ * tt, N, L)).astype(f32)
        new = (diff < 0) & ~hit
        if new.any():
            tc = (tp + (tt - tp) * dp_ / np.maximum(dp_ - diff, f32(1e-6))).astype(f32)
            th = np.where(new, tc, th)
            hit |= new
        tp, dp_ = tt, diff
    tq = np.where(hit, th, f32(0)).astype(f32)
    X, Z = (cx + dx_ * tq).astype(f32), (cz + dz_ * tq).astype(f32)
    Y = bilin(F_['h'], X, Z, N, L)
    gx, gz = bilin(F_['gx'], X, Z, N, L), bilin(F_['gz'], X, Z, N, L)
    Nn = np.stack([-gx, np.ones_like(gx), -gz], -1)
    Nn = (Nn / np.sqrt((Nn * Nn).sum(-1, keepdims=True))).astype(f32)
    Lm = moon_dir().astype(f32)
    ndl = (Nn * Lm).sum(-1)
    shad = np.ones(len(dx_), f32)
    lxz = np.array([Lm[0], Lm[2]], f32)
    lxz_n = f32(math.sqrt(float(lxz @ lxz)))
    lxz = lxz / lxz_n
    tanel = Lm[1] / lxz_n
    for j in range(1, 15):
        sd = f32(0.25 * 1.45 ** j)
        hs = bilin(F_['h'], X + lxz[0] * sd, Z + lxz[1] * sd, N, L)
        occ = (hs - (Y + f32(0.05) + sd * tanel)) / (f32(0.3) * sd + f32(0.12))
        shad = np.minimum(shad, np.clip(f32(1) - occ, f32(0), f32(1)))
    shad = np.power(shad, f32(1.5))
    dv = np.stack([dx_, dy_, dz_], -1)
    ndv = np.clip(-(Nn * dv).sum(-1), f32(0), f32(1))
    hnorm = np.clip((Y - hmin) / (hmax - hmin), f32(0), f32(1))
    ao = f32(0.25) + f32(0.75) * np.power(hnorm, f32(0.8))
    c_sh, c_mid, c_lit, c_fog = [hexlin(c).astype(f32) for c in ('#262257', '#5A55A8', '#C9C3F2', '#4B4590')]
    skyw = np.clip(f32(0.5) + f32(0.5) * Nn[:, 1], f32(0), f32(1)) * ao
    dif = np.power(np.clip((ndl + f32(0.15)) / f32(1.15), f32(0), f32(1)), f32(1.3)) * (f32(0.25) + f32(0.75) * shad)
    wrp = np.clip((ndl + f32(0.6)) / f32(1.6), f32(0), f32(1)) * (f32(0.5) + f32(0.5) * shad)
    c = c_sh[None] * (f32(1) - skyw[:, None]) * f32(0.22) + c_mid[None] * skyw[:, None] * f32(0.17)
    c = c + c_lit[None] * (dif[:, None] * f32(0.95) + wrp[:, None] * f32(0.06))
    fwd = np.clip((dv * Lm).sum(-1), f32(0), f32(1))
    rim = np.power(f32(1) - ndv, f32(3)) * np.power(fwd, f32(6)) * (f32(0.3) + f32(0.7) * shad)
    c = c + c_lit[None] * rim[:, None] * f32(0.9)
    Pl, Il = light_at(t)
    Pl = Pl.astype(f32)
    Lv = np.stack([Pl[0] - X, Pl[1] - Y, Pl[2] - Z], -1)
    dist = np.sqrt((Lv * Lv).sum(-1))
    nd = np.clip((Nn * Lv).sum(-1) / dist * f32(0.7) + f32(0.3), f32(0), f32(1))
    nd = np.maximum(nd, f32(sub_at(t)))            # in the cloud the light glows through: no dark spot right above it
    c = c + hexlin('#FFB45C').astype(f32)[None] * (f32(Il) * nd / (dist * dist + f32(0.36)))[:, None]
    f6 = np.power(fwd, f32(6))
    fogc = c_fog[None] * f32(0.42) * (f32(1) - f6[:, None]) + (f32(0.5) * c_lit + f32(0.5) * c_fog)[None] * f32(0.8) * f6[:, None]
    fg = f32(1) - np.exp(-tq / f32(110.0))
    c = c * (f32(1) - fg[:, None]) + fogc * fg[:, None]
    out = np.where(hit[:, None], c, fogc)              # beyond tmax below the horizon: the fog colour
    col[sel] = out.astype(f32)
    alpha[sel] = 1.0
    return col, alpha


# ---------------------------------------------------------------- F5's band (its own camera), fixed in direction
_SCAM = None


def scam():
    global _SCAM
    if _SCAM is None:
        thI = arm_th(58.0, 0) + np.pi / 2
        S = np.array([58 * math.cos(thI), 2.2, 58 * math.sin(thI)])
        _SCAM = aim(S, (0, 0, 0), 1480, 150, vfov=80, W=W, H=H, roll=-8)
    return _SCAM


class LinCam:
    """a 'camera' for render_galaxy_e: screen = perspective of L·(X − S) with the real camera's focal; depth along F5's band camera's axis"""

    def __init__(s, S, Lr, Lu, Lf, fz, F, Fs):
        s.pos = np.asarray(S, np.float64)
        s.Lr, s.Lu, s.Lf, s.fz = [np.asarray(v, np.float64) for v in (Lr, Lu, Lf, fz)]
        s.Fp, s.F, s.W, s.H = float(F), float(Fs), W, H

    def project(s, P):
        d = np.asarray(P, np.float32) - s.pos.astype(np.float32)
        den = d @ s.Lf.astype(np.float32)
        z = d @ s.fz.astype(np.float32)
        dd = np.where(np.abs(den) < 1e-6, np.float32(1e-6), den)
        x = s.W / 2 + s.Fp * (d @ s.Lr.astype(np.float32)) / dd
        y = s.H / 2 - s.Fp * (d @ s.Lu.astype(np.float32)) / dd
        return x, y, np.where(den > 1e-3, z, np.float32(-1))


def band_row(t):
    """the band's linear camera at t: the real camera's rotation since 25.0 s applied to F5's band camera (screen F = the real one)"""
    s25, st = M.state(T_F5), M.state(t)
    B25 = np.stack([s25['r'], s25['u'], s25['f']], 1)
    Bt = np.stack([st['r'], st['u'], st['f']], 1)
    Q = B25.T @ Bt
    sc_ = scam()
    Bs = np.stack([sc_.r, sc_.u, sc_.f], 1)
    Lm_ = Q.T @ np.diag([1 / BAND_S, 1 / BAND_S, 1.0]) @ Bs.T
    Ft = 540.0 / math.tan(math.radians(st['vf']) / 2)
    return dict(S=sc_.pos.tolist(), Lr=Lm_[0].tolist(), Lu=Lm_[1].tolist(), Lf=Lm_[2].tolist(), fz=sc_.f.tolist(), F=Ft, Fs=Ft / BAND_S)


def band_cam(t):
    b = band_row(t)
    return LinCam(b['S'], b['Lr'], b['Lu'], b['Lf'], b['fz'], b['F'], b['Fs'])


_BEXP = None


def band_expo(G):
    """F5: 0.42 / p99.7 of its band render (at 25.0 s it is exactly F5's camera)"""
    global _BEXP
    if _BEXP is None:
        import final30_nebula as NB
        g = NB.render_galaxy_e(G, band_cam(T_F5), NB.edges(), **BAND_LOOK)
        _BEXP = 0.42 / float(np.percentile(g.mean(-1), 99.7))
    return _BEXP


def band_at(G, t):
    import final30_nebula as NB
    return NB.render_galaxy_e(G, band_cam(t), NB.edges(), streak=(band_cam(t - NB.SHUTTER), band_cam(t)), **BAND_LOOK) * band_expo(G)


# ---------------------------------------------------------------- F5's sky, mist, haze, moon (screen-space, tied to the horizon)
_MIST = None


def mist_tex():
    """frames.f5's mist (fbm 512, β 3.2, seed 21, resized to 0.6 H then H) through smoothstep(0.2, 1.6), 8 bits"""
    global _MIST
    if _MIST is None:
        from clouds import fbm_tile
        m = fbm_tile(512, 3.2, 21, kmin=2)
        m = cv2.resize(m, (W, int(H * 0.6)), interpolation=cv2.INTER_CUBIC)
        m = cv2.resize(m, (W, H), interpolation=cv2.INTER_CUBIC)
        q8 = (smoothstep(0.2, 1.6, m) * 255 + 0.5).clip(0, 255).astype(np.uint8)
        _MIST = (q8, q8.astype(np.float32) / 255.0)
    return _MIST


def horizon(cam):
    pitch = math.asin(max(-1.0, min(1.0, float(cam.f[1]))))
    return H / 2 - cam.F * math.tan(-pitch)


def moon_xy(cam):
    x, y, _ = cam.project((cam.pos + moon_dir() * 1e4)[None])
    return float(x[0]), float(y[0])


HY25 = None


def hy25():
    global HY25
    if HY25 is None:
        s = M.state(T_F5)
        HY25 = horizon(Cam(s['C'], fwd=s['f'], up=(0, 1, 0), vfov=s['vf']))
    return HY25


def sky_layers(cam, band):
    """F5's sky (gradient about the horizon + the moon's glow) + the band (above the horizon); and the additive mist, haze, moon disk"""
    hy = horizon(cam)
    mx, my = moon_xy(cam)
    yy = np.arange(H, dtype=np.float32)[:, None, None]
    xx = np.arange(W, dtype=np.float32)[None, :, None]
    tsky = np.clip((hy - yy) / max(hy, 1), 0, 1)
    sky = (hexlin('#3A3478') * 0.55 * (1 - tsky) ** 3 + hexlin('#120F33') * 0.25) * np.ones((1, W, 1), np.float32)
    dm = np.hypot(xx - mx, yy - my)
    sky = sky + hexlin('#C9C3F2') * (0.20 * np.exp(-dm / 160) + 0.05 * np.exp(-dm / 520))
    if band is not None:
        sky = sky + band * smoothstep(hy + 2, hy - 46, yy[..., 0])[..., None]
    # additive: mist (tied to the horizon), haze, the crescent
    m8 = mist_tex()[1]
    ry = np.arange(H, dtype=np.float64) - (hy - hy25())
    r0 = np.floor(ry).astype(np.int64)
    fr = (ry - r0).astype(np.float32)
    a0, a1 = np.clip(r0, 0, H - 1), np.clip(r0 + 1, 0, H - 1)
    mist = m8[a0] * (1 - fr)[:, None] + m8[a1] * fr[:, None]
    env = smoothstep(hy - 4, hy + 60, yy[..., 0]) * np.exp(-np.maximum(yy[..., 0] - hy, 0) / 420)
    add = (mist * env)[..., None] * (hexlin('#5A55A8') * 0.10 + hexlin('#C9C3F2') * 0.03)
    haze = np.exp(-np.abs(yy - hy) / 24) * 0.5 + np.exp(-np.maximum(yy - hy, 0) / 110) * (yy > hy) * 0.18
    add = add + haze * (hexlin('#4B4590') * 0.35 + hexlin('#C9C3F2') * 0.12 * np.exp(-np.abs(xx - mx) / 500))
    R = 30.0
    d1 = np.hypot(xx[..., 0] - mx, yy[..., 0] - my)
    d2 = np.hypot(xx[..., 0] - (mx + 0.42 * R), yy[..., 0] - (my - 0.18 * R))
    disk = np.clip(R - d1 + 0.5, 0, 1)
    cut = np.clip(d2 - R * 0.96 + 0.5, 0, 1)
    add = add + (disk * cut)[..., None] * hexlin('#F4F0FF') * 2.2 + (disk * (1 - cut))[..., None] * hexlin('#5A55A8') * 0.06
    return sky.astype(np.float32), add.astype(np.float32)


# ---------------------------------------------------------------- the meteor: trail, head, glyphs, the crash
_GLY = None


def glyphs():
    """frames.glyph_trail's 12 glyphs (rng 9): character, the offset from the trail, size, rotation (blurred 0.6); 8-bit masks"""
    global _GLY
    if _GLY is None:
        rng = np.random.default_rng(9)
        chars = list('出玉门关玄奘独行莫贺延碛四夜五日滴水未进')
        out = []
        for i in range(12):
            kf = rng.uniform(0.04, 0.45)
            ox, oy = rng.normal(0, 46), rng.normal(0, 20)
            size = int(rng.uniform(10, 20)) + 3
            im = Image.new('L', (size * 2, size * 2), 0)
            ImageDraw.Draw(im).text((size, size), chars[i % len(chars)], font=font(SERIF, size), fill=255, anchor='mm')
            im = im.rotate(rng.uniform(-90, 90), resample=Image.BILINEAR)
            m = cv2.GaussianBlur(np.asarray(im, np.float32) / 255.0, (0, 0), 0.6)
            q8 = (np.clip(m, 0, 1) * 255 + 0.5).astype(np.uint8)
            out.append(dict(kf=float(kf), ox=float(ox), oy=float(oy), size=size, q8=q8, m=q8.astype(np.float32) / 255.0,
                            te=GLY_T0 + GLY_DT * i, drift=[0.9 * math.sin(i * 2.3), 0.6, 0.9 * math.cos(i * 1.7)]))
        _GLY = out
    return _GLY


def trail_points(cam, t, Wt):
    """F5's trail along the meteor's own fall (last TRAIL_T s, never above the drop point, never into the cloud): 900 points, F5's colours"""
    span = min(TRAIL_T, t - T_DROP)
    if span <= 0.01 or Wt['trail'] <= 1e-4:
        return None
    tt = np.linspace(0, 1, 900)
    P = np.array([M.meteor(x) for x in t - tt * span])
    P[:, 1] = np.maximum(P[:, 1], M.Y_CLOUD)
    x, y, z = cam.project(P)
    if not (z > 0.05).all():
        return None
    wcol = (hexlin('#FFB45C')[None] * (1 - tt[:, None]) ** 1.4 * 0.5 + hexlin('#FFF2D8')[None] * (1 - tt[:, None]) ** 6 * 0.7) * 0.45 * Wt['trail']
    return x, y, wcol.astype(np.float32)


def meteor_at(hdr, t, cam, Wt):
    """after the cloud composite (F5's order): the trail (4 blurs), the head and its glow, the glyphs, the crash"""
    tp = trail_points(cam, t, Wt)
    if tp is not None:
        lay = splat(H, W, tp[0], tp[1], tp[2])
        hdr += cv2.GaussianBlur(lay, (0, 0), 1.7) * 0.7 + cv2.GaussianBlur(lay, (0, 0), 5) * 1.6 + cv2.GaussianBlur(lay, (0, 0), 18) * 2.2 \
            + cv2.GaussianBlur(lay, (0, 0), 60) * 2.0
    hx, hy, hz = cam.project(np.asarray(M.meteor(t), float)[None])
    hx, hy = float(hx[0]), float(hy[0])
    hv = Wt['heavy'] * Wt['head']
    if hv > 1e-4 and hz[0] > 0.05:
        add_star_sprite(hdr, hx, hy, hexlin('#FFD49A'), amp=3.0 * hv, core=3.1, halo=26.0, spikes=0.6 * hv, spike_len=120.0, anamorph=0.2 * hv,
                        ana_len=380.0, angle=math.radians(-20))
        add_gauss(hdr, hx, hy + 60, 160.0, hexlin('#FFB45C'), 0.05 * Wt['wb'] * Wt['head'])
    import frames as FR
    for g in glyphs():
        age = t - g['te']
        if age < 0 or age > GLY_LIFE:
            continue
        P = np.asarray(M.meteor(g['te']), float) + np.array(g['drift']) * age
        P[1] = max(P[1], M.Y_CLOUD)
        x, y, z = cam.project(P[None])
        if z[0] <= 0.05:
            continue
        spread = sstep(0.0, 0.3, age)
        fade = 1 - g['kf'] / 0.45
        a = (0.3 * fade + 0.05) * (1 - age / GLY_LIFE) * sstep(0.0, 0.08, age)
        FR.add_mask_hdr(hdr, g['m'], float(x[0]) + g['ox'] * spread - g['size'], float(y[0]) + g['oy'] * spread - g['size'], hexlin('#FFD49A'), a)
    if Wt['crash'] > 1e-4:
        cp = np.array([M.P02[0], M.Y_CLOUD + 1.5, M.P02[2]])
        x, y, z = cam.project(cp[None])
        if z[0] > 0.05:
            add_gauss(hdr, float(x[0]), float(y[0]), 40.0 + 160.0 * Wt['crash'], hexlin('#FFE6C8'), 0.6 * Wt['crash'])


# ---------------------------------------------------------------- export (public/ch2final/fall/)
def export(PUB, G):
    import gzip
    os.makedirs(PUB, exist_ok=True)
    F_ = hfield()
    hf = np.stack([F_['h'], F_['gx'], F_['gz']], -1).astype(np.float16)
    with gzip.open(os.path.join(PUB, 'hf.bin.gz'), 'wb', compresslevel=6) as fo:
        fo.write(hf.tobytes())
    Image.fromarray(mist_tex()[0]).convert('RGB').save(os.path.join(PUB, 'mist.png'))
    gl = glyphs()
    GW = max(g['q8'].shape[1] for g in gl)
    Image.fromarray(np.concatenate([np.pad(g['q8'], ((0, 0), (0, GW - g['q8'].shape[1]))) for g in gl], 0)).convert('RGB').save(
        os.path.join(PUB, 'glyphs.png'))
    row0, gj = 0, []
    for g in gl:
        gj.append(dict(kf=g['kf'], ox=g['ox'], oy=g['oy'], size=g['size'], te=g['te'], drift=g['drift'], row0=row0, w=int(g['q8'].shape[1]),
                       h=int(g['q8'].shape[0])))
        row0 += g['q8'].shape[0]
    out = dict(hf=dict(N=F_['N'], L=F_['L'], sc=F_['sc'], x0=F_['x0'], y0=F_['y0'], z0=F_['z0'], hmin=F_['hmin'], hmax=F_['hmax']),
               moon=moon_dir().tolist(), hy25=hy25(), band_expo=band_expo(G), band_look=dict(BAND_LOOK, gas_near=list(BAND_LOOK['gas_near']),
                                                                                           star_near=list(BAND_LOOK['star_near']),
                                                                                           star_thin=list(BAND_LOOK['star_thin'])),
               y_cloud=float(M.Y_CLOUD), p02=list(map(float, M.P02)), v_fall=float(M.V_FALL), t_jolt=float(M.T_JOLT), trail_t=TRAIL_T,
               gly=gj, gly_life=GLY_LIFE, white=WHITE, cloud_gain=CLOUD_GAIN,
               keys=dict(T_DROP=T_DROP, T_F5=T_F5, T_CRASH=T_CRASH, T_FL0=T_FL0, T_E=T_E))
    json.dump(out, open(os.path.join(PUB, 'fall.json'), 'w', encoding='utf-8'), separators=(',', ':'))
    print('fall: hf %dx%d half floats (%d KB gz), y0 %.3f (previz %.3f), band exposure %.6g, %d glyphs' % (
        F_['N'], F_['N'], os.path.getsize(os.path.join(PUB, 'hf.bin.gz')) >> 10, F_['y0'], F_['y0_previz'], band_expo(G), len(gl)))
