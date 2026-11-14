#!/usr/bin/env python3
"""
第 30 轮（续 8、9）· 荷塘 36.0–49.85 s 的 Python 标准答案（GPU 以后照它逐像素搬）。先做空中那一段 43.6–49.5 s（F8m、F8w 的上半）的块面。
画法 = 关键帧 F8m / F8w 那一套：air9.AirScene（水面：月亮和立叶的倒影、碎光、月光路、薄雾；浮叶；立叶和茎），dune10 的鸣沙山和篝火，
uw9r 的天（月亮、#02 / #07、星）在画面附近按 0.02° 一格重采（f8m.sky_window），air9.lotus_side 的荷花，m8 的金色轨迹（f8m 的画法），
final30_chars 的翠鸟（F8m 的光），萤火（f8m 的画法），收尾照 F8m（泛光 0.30、鸟身上压住泛光、×1.05、ACES、暗角 0.30、颗粒）。
位置照预演（第 30 轮定的第 3 条）：水面的布局在 final30_surf（和水下殿堂同一份：预演的 967 片浮叶、55 个花苞，立叶林、粉荷 r25、
俯冲时挪开的 6 片）；「玄奘」立叶照预演压弯回弹，鸟站着时平、45.7–46.6 s 弹走后回到 F8a / F8m / F8w 的斜度（续 9 用户定的）；镜头（m8）、
鸟（scene.json + m8）；萤火在世界里不动（关键帧是照着镜头撒的）、金色轨迹上掉下的字也是。
用法（ch2_concept/ 里）：python final30_pond.py ref 47.3 [--ss 0.5] [--sub 1] [--tilt rec|f8m|flat]  -> out30/pond/p_47.300.png（+ _nograin）
"""
import os, sys, math, json, time, copy
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import final30_under as FU                       # frames (u -> sl -> uw), the m8 camera; its uw9r patches (empty samp, NaN rims)
from uw9r import *
from ov9 import *
import uw9, air9, dune10, m8
from uw9 import MOON_AIR, dvec, samp, cam_rays
from air9 import AirScene, lotus_side, paste_sprite
from clouds import fbm_tile
from hero8 import mixc
import final30_chars as FC
import final30_surf as FS                        # the pond's surface: one layout with the hall (r30 续 9)
from final30_surf import I_XZ, STEM_B

OUTD = os.path.join(HERE, 'out30', 'pond')
SCN = FU.SCN; U_ = FU.U_; LV = SCN['leaves']
P_['moon'] = 5.5; P_['amb'] = 11.0                   # as f8m.py / f9w.py (uw9r's globals)
LAX = FU.udir2uw(SCN['seg8']['leaf_ax'])             # the previz bends the leaf about this axis
N_TILT = nz(np.array([0.30, 1.0, -0.62]))            # pond9's 玄奘 tilt (F8a / F8m / F8w)
T_TILT = (45.7, 46.6)                                # flat while the bird stands on it, tilted once it has sprung back (decided: user, 续 9)
TILT = 'rec'                                         # 'rec' (that), 'f8m' (always tilted), 'flat' (always flat, as the previz) -- --tilt
T_AIR0, T_AIR1 = 43.6, 49.5

def xz_at(t):
    """玄奘's leaf at t: centre (uw) and normal — the previz's bend (seg8 rows: centre, angle about leaf_ax), on top of the rest tilt"""
    rows = SCN['seg8']['leaf']; f = (t - SCN['seg8']['t0']) * 60.0
    if f <= 0: r = np.array(rows[0], float)
    elif f >= len(rows) - 1: r = np.array(rows[-1], float)
    else:
        i0 = int(f); w = f - i0; r = np.array(rows[i0], float) * (1 - w) + np.array(rows[i0 + 1], float) * w
    c = FU.u2uw(r[:3])[0]
    w = float(smoothstep(T_TILT[0], T_TILT[1], t)) if TILT == 'rec' else (1.0 if TILT == 'f8m' else 0.0)
    n0 = nz(np.array([0.0, 1.0, 0.0]) * (1 - w) + N_TILT * w)
    a = float(r[3]); k = LAX
    n = n0 * math.cos(a) + np.cross(k, n0) * math.sin(a) + k * (k @ n0) * (1 - math.cos(a))      # Rodrigues
    return c, nz(n)
def set_time(W, t):
    c, n = xz_at(t); xs = W['xs']
    xs.update(x=float(c[0]), z=float(c[2]), h=float(c[1] - YS), n=n)
    P0 = W['xstem0']; top0 = P0[-1]; top = np.array([c[0], c[1], c[2]]); s = np.linspace(0, 1, len(P0))[:, None]
    W['xstem']['P'] = P0 + (top - top0)[None] * (s * s * (3 - 2 * s))      # the stalk follows the leaf (its foot stays)

# ---------------------------------------------------------------- the sky (r30 续 9): f8m.sky_window's sky on one fixed 0.02-degree lattice
# (f8m laid its window from the frame's own azimuths, so its texels would slide from frame to frame).  A ray reads the 4 lattice texels
# round it (exact bilinear); a texel is sky_window's formula at its centre: gradient, moon glow, nebula band, stars (0.3248 b exp(-r^2/2s^2)
# in degrees of (az, el)), moon disc, #02 / #07 (sized by the zoom, ZR).  Every ray with el >= 0 (y clipped, as uw9.sky_lookup) -- no
# low-res sky left in the air (the keyframe's reflections far outside the frame read uw9's 0.09-degree sky).  pondsky (GPU) does the same.
SKY_SEED = 3 + 8; RES = 0.02; SKY_NX, SKY_NY = 18000, 4500; SIG_STAR = 0.024
_SKY = {}
def sky_data():
    if not _SKY:
        rng = np.random.default_rng(SKY_SEED); n = 6000; W_, H_ = 4096, 1024          # sky_window's draws, in its order
        e_ = np.degrees(np.arcsin(rng.uniform(0.0, 1.0, n))); a_ = rng.uniform(-180, 180, n)
        b_ = np.minimum(rng.pareto(1.6, n) * 0.6 + 0.15, 9.0)
        xi = ((a_ + 180) / 360 * W_).astype(int) % W_; yi = np.clip((e_ / 90 * H_).astype(int), 0, H_ - 1)
        _SKY.update(sa=(xi + 0.5) / W_ * 360 - 180, se=(yi + 0.5) / H_ * 90, sb=b_.astype(np.float64),
                    nbf=cv2.resize(fbm_tile(512, 2.6, SKY_SEED + 3, kmin=2), (W_, H_)))
    return _SKY
def star_sum(ix, iy):
    """the stars' splats at the (unique) lattice texels (ix, iy)"""
    S = sky_data(); st = np.zeros(ix.shape, np.float64)
    key = iy.astype(np.int64) * SKY_NX + ix.astype(np.int64); order = np.argsort(key); ks = key[order]
    sx = np.floor((S['sa'] + 180) / RES).astype(np.int64); sy = np.floor(S['se'] / RES).astype(np.int64)
    for dy in range(-6, 7):
        for dx in range(-6, 7):
            tx = (sx + dx) % SKY_NX; ty = sy + dy; k = ty * SKY_NX + tx
            pos = np.clip(np.searchsorted(ks, k), 0, len(ks) - 1); hit = (ty >= 0) & (ty < SKY_NY) & (ks[pos] == k)
            if not hit.any(): continue
            gx = (tx[hit] + 0.5) * RES - 180.0 - S['sa'][hit]; gx = (gx + 180.0) % 360.0 - 180.0
            gy = (ty[hit] + 0.5) * RES - S['se'][hit]
            np.add.at(st, order[pos[hit]], 0.3248 * S['sb'][hit] * np.exp(-(gx * gx + gy * gy) / (2 * SIG_STAR ** 2)))
    return st
def sky_texels(ix, iy, ZR):
    """f8m.sky_window's colour at the lattice texel centres (ix from -180 deg, iy from el 0)"""
    S = sky_data()
    el = (iy + 0.5) * RES; az = (ix + 0.5) * RES - 180.0; E, A = np.radians(el), np.radians(az)
    d = np.stack([np.cos(E) * np.sin(A), np.sin(E), np.cos(E) * np.cos(A)], -1)
    ang = np.degrees(np.arccos(np.clip(d @ MOON_AIR, -1, 1)))
    col = mixc(hexlin('#2B3966') * 1.0, hexlin('#060A1C'), (E / (np.pi / 2)) ** 0.55).astype(np.float64)
    col += hexlin('#A9BEEA') * (0.30 * np.exp(-ang / 7.0) + 0.08 * np.exp(-ang / 28.0))[..., None]
    nb = samp(S['nbf'], (az + 180) / 360 * 4096 - 0.5, el / 90 * 1024 - 0.5)
    band = np.exp(-((el - 40 - 8 * np.sin(A * 1.5)) / 14.0) ** 2)
    col += hexlin('#6E5AB8')[None] * (0.05 * np.clip(0.6 + 0.5 * nb, 0, 2) * band)[..., None]
    col += (hexlin('#DCE6FF') * 1.0)[None] * (star_sum(ix, iy) * 0.9 * smoothstep(0.0, 6.0, el))[..., None]
    md = smoothstep(2.005, 1.895, ang)
    col = col * (1 - md[..., None]) + hexlin('#FFF4DC')[None] * (22.0 * md * (0.85 + 0.15 * smoothstep(2.0, 0.0, ang)))[..., None]
    for (el2, az2, kk) in ((24.0, -27.0, 1.0), (29.0, 9.0, 1.0)):
        a2 = np.degrees(np.arccos(np.clip(d @ dvec(el2, az2), -1, 1)))
        col += hexlin('#FFC46B')[None] * (kk * (40.0 * np.exp(-(a2 / (0.22 / ZR)) ** 2) + 1.2 * np.exp(-a2 / (1.2 / ZR))))[..., None]
    return col
def sky_air(dirs, ZR):
    sh = dirs.shape[:-1]; D = dirs.reshape(-1, 3).astype(np.float64)
    if D.shape[0] == 0: return np.zeros(sh + (3,), np.float32)          # (looking straight down there is no sky)
    el = np.degrees(np.arcsin(np.clip(D[:, 1], 0, 1))); az = np.degrees(np.arctan2(D[:, 0], D[:, 2]))
    u = (az + 180) / RES - 0.5; v = el / RES - 0.5
    i0 = np.floor(u).astype(np.int64); fx = u - i0; j0 = np.floor(v).astype(np.int64); fy = v - j0
    ix = np.stack([i0, i0 + 1, i0, i0 + 1], -1) % SKY_NX; iy = np.clip(np.stack([j0, j0, j0 + 1, j0 + 1], -1), 0, SKY_NY - 1)
    uk, inv = np.unique((iy * SKY_NX + ix).reshape(-1), return_inverse=True)
    C = sky_texels(uk % SKY_NX, uk // SKY_NX, ZR)[inv.reshape(-1)].reshape(ix.shape + (3,))
    w = np.stack([(1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy], -1)
    return (C * w[..., None]).sum(-2).astype(np.float32).reshape(sh + (3,))
def zoom_r(cam):
    return math.tan(math.radians(45.0)) / math.tan(math.atan(cam.H / 2 / cam.F))
_lookup0 = uw9.sky_lookup
def install_sky(cam, TX):
    ZR = zoom_r(cam)
    def lookup(sky, dirs):
        return sky_air(dirs, ZR) if sky is TX['sky'] else _lookup0(sky, dirs)
    air9.sky_lookup = lookup

# ---------------------------------------------------------------- the glints (r30 续 9): world-anchored, in place of AirScene.sparkle
# (a screen pattern: it would stand still on the screen while the water slides under it).  One glint per cell of a grid on the water, the
# grid picked per pixel (two levels blended) so a pixel sees the keyframe's density -- one per 140 px -- and its shape, 1.6 x 0.5 px
# (across x along the view); brightness pareto(2.2) + 0.2, the mean 0.35 like the keyframe's normalisation.  Integer hash: the GPU's.
GL_S0, GL_SEED = 0.002, 7
def _pcg(v):
    v = (v * np.uint32(747796405) + np.uint32(2891336453)).astype(np.uint32)
    w = (((v >> ((v >> np.uint32(28)) + np.uint32(4))) ^ v) * np.uint32(277803737)).astype(np.uint32)
    return ((w >> np.uint32(22)) ^ w).astype(np.uint32)
def _u01(h): return (h >> np.uint32(8)).astype(np.float64) / 16777216.0
def sparkle_ws(Pw, fpx, fpz, lat, fwd):
    fg = np.sqrt(fpx * fpz); lam = np.log2(math.sqrt(140.0) * fg / GL_S0); L0 = np.floor(lam); f = lam - L0
    out = np.zeros(Pw.shape[0]); norm = 0.35 / (1.0 / 1.2 + 0.2) / (2 * math.pi * 1.6 * 0.5)
    with np.errstate(over='ignore'):
        for Lk, wk in ((L0, 1 - f), (L0 + 1, f)):
            s_ = GL_S0 * np.exp2(Lk); cx = np.floor(Pw[:, 0] / s_); cz = np.floor(Pw[:, 2] / s_)
            hl = _pcg((Lk.astype(np.int64) + 64).astype(np.uint32) ^ np.uint32(GL_SEED)); amp = wk * norm * s_ * s_ / (fpx * fpz)
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    h1 = _pcg((cx + dx).astype(np.int64).astype(np.uint32) ^ _pcg((cz + dz).astype(np.int64).astype(np.uint32) ^ hl))
                    h2 = _pcg(h1); h3 = _pcg(h2)
                    ddx = Pw[:, 0] - (cx + dx + _u01(h1)) * s_; ddz = Pw[:, 2] - (cz + dz + _u01(h2)) * s_
                    v = (1 - _u01(h3)) ** (-1 / 2.2) - 1 + 0.2
                    dl = (ddx * lat[0] + ddz * lat[2]) / (1.6 * fpx); df = (ddx * fwd[0] + ddz * fwd[2]) / (0.5 * fpz)
                    out += amp * v * np.exp(-0.5 * (dl * dl + df * df))
    return out
class AirScene30(AirScene):
    """air9.AirScene with the glints anchored on the water (sparkle_ws)"""
    def render(s, verbose=False):
        cam, W = s.cam, s.W
        H, Wd = cam.H, cam.W
        D = cam_rays(cam); o = cam.pos.astype(np.float64); h0 = o[1] - YS
        Df = D.reshape(-1, 3).astype(np.float64); n = Df.shape[0]
        col = np.zeros((n, 3), np.float32); T = np.full(n, np.inf)
        down = Df[:, 1] < -1e-5
        tw = np.where(down, h0 / np.maximum(-Df[:, 1], 1e-5), np.inf)
        horiz = tw * np.sqrt(np.maximum(1 - Df[:, 1] ** 2, 0))
        water = down & (horiz < air9.SHORE)
        sk = ~water
        col[sk] = s.sky_full(Df[sk], h0)
        iw = np.nonzero(water)[0]
        Pw = o[None] + Df[iw] * tw[iw, None]
        fpz = tw[iw] / cam.F / np.maximum(-Df[iw, 1], 1e-3)
        refl, F, trans, Rr, nW = s.shade_water(Pw, Df[iw], tw[iw], fpz)
        s._water = dict(iw=iw, Pw=Pw, R=Rr, F=F, refl=refl, trans=trans, fpz=fpz)
        T[iw] = tw[iw]
        s.reflect_objects(iw, Pw, Rr, refl, H, Wd)
        wc = refl * F[:, None] + trans * (1 - F)[:, None]
        yy, xx = np.divmod(iw, Wd)
        G = s.glitter(Df[iw], tw[iw], xx, yy); s._G = G
        lat = nz(np.array([cam.r[0], 0, cam.r[2]])); fwd = nz(np.array([cam.f[0], 0, cam.f[2]]))
        sp = sparkle_ws(Pw, tw[iw] / cam.F, fpz, lat, fwd)
        far = smoothstep(2.0, 14.0, horiz[iw])
        wc = wc + air9.MOON_C[None] * (G * (0.25 + 2.6 * sp * (1 - 0.55 * far) + 0.4 * far))[:, None]
        a, Lm = s.mist_path(Df[iw], tw[iw], h0)
        wc = wc * (1 - a)[:, None] + Lm * a[:, None]
        col[iw] = wc
        s.float_leaves(col, T, Df, o, tw, water, H, Wd)
        s.standing(col, T, Df, o, H, Wd, h0)
        s.T = T.reshape(H, Wd); s.D = D
        return col.reshape(H, Wd, 3)

# ---------------------------------------------------------------- overlays (f8m.py's, for any time)
def splat(L, xx, yy, x, y, sig, amp):
    Hh, Ww = L.shape[:2]; r = int(sig * 3.2 + 2)
    x0, x1 = max(0, int(x - r)), min(Ww, int(x + r + 1)); y0, y1 = max(0, int(y - r)), min(Hh, int(y + r + 1))
    if x0 >= x1 or y0 >= y1: return
    L[y0:y1, x0:x1] += np.exp(-((xx[y0:y1, x0:x1] + 0.5 - x) ** 2 + (yy[y0:y1, x0:x1] + 0.5 - y) ** 2) / (2 * sig * sig)) * amp
def project(cam, p):
    sx, sy, z = cam.project(np.asarray(p, float).reshape(-1, 3)); return np.stack([sx, sy], -1).astype(np.float64), z
def lotus_eval(X3, Y3, S, glow=1.0, pale=0.0, bud=False):
    """air9.lotus_side's flower at points (X3, Y3) of its 3x grid relative to its anchor (the receptacle base), S = 3 Hpx: premultiplied
    colour (lotus_side's sm(out * al)), alpha, the pod glow -- before the 3 x 3 average"""
    C = lambda h: hexlin(h).astype(np.float64)
    white, pink, deep, gold = C('#FFF3F4'), C('#F4A0C2'), C('#D84A84'), C('#FFC46B')
    if pale: pink = pink * (1 - pale) + white * pale; deep = deep * (1 - pale) + C('#F2A7C6') * pale
    out = np.zeros(X3.shape + (3,)); al = np.zeros(X3.shape)
    def petal(phi, L, w, inner, shade=1.0, bend=0.10, gold_in=0.0, dx=0.0):
        nonlocal out, al
        ph = math.radians(phi); d = (math.sin(ph), -math.cos(ph)); p = (math.cos(ph), math.sin(ph))
        X, Y = X3 - dx * S, Y3
        sl = (X * d[0] + Y * d[1]) / (L * S); tl0 = (X * p[0] + Y * p[1]) / S
        tl0 = tl0 - bend * np.clip(sl, 0, 1) ** 2 * math.copysign(1.0, phi if phi != 0 else 1.0) * (abs(phi) > 1)
        sc_ = np.clip(sl, 0, 1); hw = w * np.sin(np.pi * sc_ ** 1.6) ** 0.7 * (sl > 0) * (sl < 1)
        edge = (hw - np.abs(tl0)) * S / 3
        a = np.clip(edge * 1.2 + 0.5, 0, 1) * smoothstep(0.0, 0.04, hw / w)
        tl = tl0 / np.maximum(hw, 1e-4)
        tcol = smoothstep(0.30, 0.92, sl)[..., None]; c = white * (1 - tcol) + pink * tcol
        tip = (smoothstep(0.78, 1.0, sl) * 0.75)[..., None]; c = c * (1 - tip) + deep * tip
        marg = (smoothstep(0.6, 1.0, np.abs(tl)) * smoothstep(0.25, 0.7, sl))[..., None]; c = c * (1 - 0.45 * marg) + deep * (0.45 * marg)
        c = c * (0.90 + 0.10 * (0.5 + 0.5 * np.cos(tl * 11 * np.pi)))[..., None]
        mid = np.exp(-(tl / 0.18) ** 2) * smoothstep(0.1, 0.5, sl) * (1 - smoothstep(0.75, 1.0, sl))
        if inner:
            gin = (gold_in * np.exp(-sl * 2.2) * (1 - 0.5 * np.abs(tl)))[..., None]
            c = c * (0.62 + 0.18 * mid[..., None]) + gold * gin * 1.6
        else:
            c = c * (0.70 + 0.22 * (1 - np.abs(tl) ** 2) + 0.15 * mid)[..., None]
        c = c * shade
        out = out * (1 - a[..., None]) + c * a[..., None]; al = al + a * (1 - al)
    gl = np.zeros(X3.shape)
    if bud:
        for phi, L, w, sh in ((-9, 0.92, 0.17, 0.80), (9, 0.92, 0.17, 0.80), (0, 0.98, 0.20, 1.0)):
            petal(phi, L, w, False, sh, bend=-0.02)
    else:
        for phi, L, w in ((-42, 0.86, 0.15), (42, 0.86, 0.15), (-22, 0.92, 0.16), (22, 0.92, 0.16), (0, 0.95, 0.165)):
            petal(phi, L, w, True, 0.95, bend=0.06, gold_in=0.65 * glow)
        gl = np.exp(-((X3 / (0.30 * S)) ** 2 + ((Y3 + 0.50 * S) / (0.20 * S)) ** 2) * 1.4)
        out += gold * (gl * 0.9 * glow)[..., None]
        for phi, L, w, sh, dx in ((-58, 0.80, 0.15, 0.78, -0.02), (58, 0.80, 0.15, 0.78, 0.02), (-38, 0.86, 0.165, 0.88, -0.01),
                                  (38, 0.86, 0.165, 0.88, 0.01), (-17, 0.86, 0.175, 0.98, 0.0), (17, 0.86, 0.175, 0.98, 0.0)):
            petal(phi, L, w, False, sh, bend=0.10, dx=dx)
    rec = np.clip(1.0 - ((X3 / (0.07 * S)) ** 2 + ((Y3 - 0.015 * S) / (0.045 * S)) ** 2), 0, 1) ** 0.5
    out = out * (1 - rec[..., None] * 0.9) + C('#4F6E33')[None] * 0.30 * rec[..., None] * 0.9; al = np.maximum(al, rec * 0.9)
    return out * al[..., None], al, gl
def lotus_box(sx, sy, Hpx, Wd, H0):
    """the screen pixels a flower anchored at (sx, sy) can touch (lotus_side's canvas: 1.9 S wide, 0.86 / 0.14 of 1.55 S above / below)"""
    return (max(0, int(math.floor(sx - 0.95 * Hpx)) - 1), min(Wd, int(math.ceil(sx + 0.95 * Hpx)) + 2),
            max(0, int(math.floor(sy - 1.34 * Hpx)) - 1), min(H0, int(math.ceil(sy + 0.22 * Hpx)) + 2))
def lotus_px(Hpx, sx, sy, box, **kw):
    """lotus_eval averaged over 3 x 3 sub-samples of every pixel in box -- lotus_side + INTER_AREA + paste_sprite, at the exact position
    (paste_sprite rounded it to whole pixels: the flower would step across the screen)"""
    x0, x1, y0, y1 = box; S = 3 * Hpx
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float64)
    col = 0; al = 0; gl = 0
    for ky in range(3):
        for kx in range(3):
            c, a, g = lotus_eval(3 * (xx + (kx + 0.5) / 3 - sx) - 0.5, 3 * (yy + (ky + 0.5) / 3 - sy) - 0.5, S, **kw)
            col = col + c; al = al + a; gl = gl + g
    return col / 9, al / 9, gl / 9
LOT_EL = (40.0, 60.0)                                # r30 续 12: 玄奘's lotus seen from above this elevation (deg) = the top-down stretch's card
def lotus_top_w(cam, top):
    """how much of 玄奘's lotus is the top view: smoothstep over the elevation of the view ray to it (60 deg and steeper: all; 40 and lower: none)"""
    d = np.asarray(top, float) - np.asarray(cam.pos, float); el = math.degrees(math.asin(float(np.clip(-d[1] / np.linalg.norm(d), -1, 1))))
    return float(smoothstep(LOT_EL[0], LOT_EL[1], el))
def draw_flowers(hdr, TA, cam, W, k):
    """air9.lotus_side's flowers on their stalks, far to near (f8m.py): 玄奘's pink lotus with its golden pod, the rest pale / buds.
    r30 续 12: while the camera still looks steeply down, 玄奘's lotus dissolves from final30_top's card (the same flower the top-down stretch
    draws: one flower through the 44.0–45.5 s crossfade) into the side view"""
    rng = np.random.default_rng(47); H0, Wd = hdr.shape[:2]; info = None
    for i in sorted(range(len(W['flowers'])), key=lambda j: -float(np.linalg.norm(np.asarray(W['flowers'][j], float) - cam.pos))):
        top = np.asarray(W['flowers'][i], float); s_, z_ = project(cam, top); sx_, sy_ = s_[0]
        if z_[0] < 0.5 or not (-80 * k < sx_ < Wd + 80 * k) or not (0 < sy_ < H0 + 40 * k): continue
        d = float(np.linalg.norm(top - cam.pos)); hero = (i == 0)
        Hpx = (0.88 if hero else 0.40) * cam.F / d
        if Hpx < 3.5 * k: continue
        box = lotus_box(sx_, sy_, Hpx, Wd, H0); x0, x1, y0, y1 = box
        if x0 >= x1 or y0 >= y1: continue
        mh = W['fkind'][i] == 'mhyq'                                 # 莫贺延碛's bloom: pink, open (F7)
        c, a, g = lotus_px(Hpx, sx_, sy_, box, glow=1.0 if hero else 0.35, pale=0.0 if (hero or mh) else 0.55, bud=(not hero and not mh and i % 3 == 1))
        wt = lotus_top_w(cam, top) if hero else 0.0; ws = 1.0 - wt          # top view / side view
        vis = (TA[y0:y1, x0:x1] > d - 0.08).astype(np.float64) * ws; mul = 0.5 if hero else 0.13
        hdr[y0:y1, x0:x1] = hdr[y0:y1, x0:x1] * (1 - (a * vis)[..., None]) + c * (mul * vis)[..., None]
        if hero:
            sg = max(1.0, 0.08 * Hpx); pd = int(math.ceil(4 * sg)) + 2
            G2 = np.zeros((y1 - y0 + 2 * pd, x1 - x0 + 2 * pd)); G2[pd:-pd, pd:-pd] = g
            G2 = cv2.GaussianBlur(G2, (0, 0), sg, borderType=cv2.BORDER_CONSTANT)
            X0, Y0 = x0 - pd, y0 - pd; xa, xb, ya, yb = max(0, X0), min(Wd, X0 + G2.shape[1]), max(0, Y0), min(H0, Y0 + G2.shape[0])
            hdr[ya:yb, xa:xb] += GOLD[None, None] * (G2[ya - Y0:yb - Y0, xa - X0:xb - X0] * 0.30 * ws)[..., None]
            hx, hy = sx_, sy_ - 0.5 * Hpx; info = (hx, hy)
            add_gauss(hdr, hx, hy, 0.6 * Hpx, GOLD, 0.05 * ws); add_gauss(hdr, hx, hy, 1.4 * Hpx, GOLD, 0.008 * ws)
            for j in range(16):
                q = (hx + rng.normal(0, 0.35 * Hpx), hy - abs(rng.normal(0, 0.9 * Hpx)) - 0.2 * Hpx)
                add_gauss(hdr, q[0], q[1], 0.6 * k, GOLD, rng.uniform(0.15, 0.7) * ws)
            if wt > 0:
                import final30_top as FT
                FT.hero_card_air(hdr, TA, cam, top, wt)
    return info
# the trail's loose 字迹: shed along the arc at fixed story places (world-fixed, so they don't flicker), sinking a little as they age
_SHED = np.random.default_rng(48)
SHED = dict(u=_SHED.uniform(0, 1, 600), off=_SHED.normal(0, 1, (600, 3)), sz=_SHED.uniform(0.45, 0.85, 600), a=_SHED.uniform(0.15, 1.0, 600))
def draw_trail(hdr, TA, cam, t, k):
    """the gold trail: the m8 bird path from the launch (45.7 s) to now, brightness by age (f8m.py: F8w's peak, a little wider)"""
    if t <= m8.TL + 1e-3: return None
    H0, Wd = hdr.shape[:2]; yy, xx = np.mgrid[0:H0, 0:Wd].astype(np.float32)
    TT = np.arange(m8.TL, min(t, m8.TENT) + 1e-9, 0.0005)
    BP3 = FU.sl2uw(np.asarray(m8.bird_pos(TT)).reshape(len(TT), -1)[:, :3])
    PP, zP = project(cam, BP3); dP = np.linalg.norm(BP3 - cam.pos[None], axis=1)
    ok = zP > 0.2
    if ok.sum() < 2: return None
    PP, dP, TT = PP[ok], dP[ok], TT[ok]
    TF = (TT - m8.TL) / max(t - m8.TL, 1e-3)
    L_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(PP, axis=0), axis=1))]
    DS = 0.5 * k; u_ = np.arange(0, L_[-1], DS)
    if u_.size < 2: return None
    RS = np.stack([np.interp(u_, L_, PP[:, 0]), np.interp(u_, L_, PP[:, 1]), np.interp(u_, L_, TF), np.interp(u_, L_, dP)], -1)
    vis = np.array([not (0 <= x_ < Wd and 0 <= y_ < H0) or TA[int(y_), int(x_)] >= d_ - 0.05 for x_, y_, f_, d_ in RS])
    tl = np.zeros((H0, Wd), np.float32); AMP = 0.27 * DS / (1.14 * k)
    for (x_, y_, f_, d_), v_ in zip(RS, vis):
        if v_ and -20 < x_ < Wd + 20 and -20 < y_ < H0 + 20:
            splat(tl, xx, yy, x_, y_, (0.6 + 0.9 * f_) * k, AMP * (0.45 + 0.55 * f_) * (0.55 + 0.75 * f_) / (0.6 + 0.9 * f_))
    ts = m8.TL + SHED['u'] * (m8.TENT - m8.TL); live = ts < t
    if live.any():
        Q = FU.sl2uw(np.asarray(m8.bird_pos(ts[live])).reshape(live.sum(), -1)[:, :3])
        age = (t - ts[live]) / max(t - m8.TL, 1e-3)
        Q = Q + SHED['off'][live] * (0.02 + 0.10 * age)[:, None] - np.array([0, 1, 0])[None] * (0.15 * age)[:, None]
        q, zq = project(cam, Q); dq = np.linalg.norm(Q - cam.pos[None], axis=1)
        for (x_, y_), z_, d_, s_, a_, g_ in zip(q, zq, dq, SHED['sz'][live], SHED['a'][live], age):
            if z_ < 0.2 or not (0 <= x_ < Wd and 0 <= y_ < H0) or TA[int(y_), int(x_)] < d_ - 0.05: continue
            splat(tl, xx, yy, x_, y_, s_ * k, a_ * (0.25 + 0.75 * (1 - g_)) * 0.9)
    hdr += GOLD[None, None] * (tl + cv2.GaussianBlur(tl, (0, 0), 3 * k) * 0.6 + cv2.GaussianBlur(tl, (0, 0), 12 * k) * 0.25)[..., None]
    add_star_sprite(hdr, PP[0][0], PP[0][1], GOLD, amp=0.08, core=1.0 * k + 0.3, halo=8 * k)
    return RS
def bird_pose(t):
    """the previz's bird (scene.json rows: heading, back, spread, scale) at m8's position (as f8m.py)"""
    rows = SCN['bird']; f = (t - SCN['t0']) * SCN['fps_samples']; i0 = int(math.floor(f)); w = f - i0
    b = np.array(rows[i0], float) * (1 - w) + np.array(rows[min(i0 + 1, len(rows) - 1)], float) * w
    SW8 = np.array([m8.FSH, 0.0, m8.FSL]); LW8 = np.array([m8.RSH, 0.0, m8.RSL])
    w2sl = lambda v: np.array([v @ SW8, v @ LW8, v[1]])
    sl2uw_dir = lambda d: nz(np.array([*(d[0] * m8._f - d[1] * m8._lft)[[0]], d[2], *(d[0] * m8._f - d[1] * m8._lft)[[1]]]))
    Fb = sl2uw_dir(w2sl(b[3:6])); Ub = sl2uw_dir(w2sl(b[6:9]))
    P = FU.sl2uw(np.asarray(m8.bird_pos(t)).reshape(-1, 3)[:1])[0]
    return FC.Pose(P, Fb, Ub, U_ * float(b[10])), float(b[9])
FF_N = 520                                            # fireflies: f8m's density (48 in its view wedge) over 60 x 60 m round 玄奘
_FF = np.random.default_rng(49)
FFP = dict(xz=_FF.uniform(-30, 30, (FF_N, 2)), y=YS + 0.10 + 1.6 * _FF.random(FF_N) ** 1.6, a=_FF.uniform(0.3, 1.0, FF_N) ** 1.5,
           ph=_FF.uniform(0, 6.283, FF_N), sp=_FF.uniform(0.3, 0.9, FF_N))
FFP['jit'] = np.random.default_rng(50).normal(0, 1, (FF_N, 5))      # r30 续 9: each reflection's own jitter (was one rng in visiting order)
def draw_fireflies(hdr, TA, cam, t, k, RS=None, bird_s=None):
    H0, Wd = hdr.shape[:2]; n = 0; FF = hexlin('#FFD27A')
    X0 = np.array([m8.UW_LEAF[0], 0.0, m8.UW_LEAF[1]])
    for j in range(FF_N):
        p = np.array([X0[0] + FFP['xz'][j, 0] + 0.25 * math.sin(FFP['sp'][j] * t + FFP['ph'][j]), FFP['y'][j] + 0.08 * math.sin(1.3 * FFP['sp'][j] * t + 2 * FFP['ph'][j]),
                      X0[2] + FFP['xz'][j, 1] + 0.25 * math.cos(0.8 * FFP['sp'][j] * t + FFP['ph'][j])])
        s_, z_ = project(cam, p); s_ = s_[0]; d = float(np.linalg.norm(p - cam.pos)); a_ = FFP['a'][j]
        if z_[0] < 1.0 or d > 26 or not (2 <= s_[0] < Wd - 2 and 2 <= s_[1] < H0 - 2): continue
        if TA[int(s_[1]), int(s_[0])] < d - 0.05: continue
        if RS is not None and np.min(np.hypot(RS[:, 0] - s_[0], RS[:, 1] - s_[1])) < 40 * k: continue
        if bird_s is not None and math.hypot(*(s_ - bird_s)) < 120 * k: continue
        add_gauss(hdr, s_[0], s_[1], max(0.55 * k, 0.010 * cam.F / d), FF, a_ * 2.0)
        add_gauss(hdr, s_[0], s_[1], 6 * k, FF, a_ * 0.02); n += 1
        q = p.copy(); q[1] = 2 * YS - p[1]; r_, zr = project(cam, q); r_ = r_[0]
        if zr[0] < 0.5 or not (0 <= r_[0] < Wd and 0 <= r_[1] < H0): continue
        Dq = (q - cam.pos) / np.linalg.norm(q - cam.pos); tw_ = (cam.pos[1] - YS) / max(1e-6, -Dq[1])
        if TA[int(r_[1]), int(r_[0])] < tw_ - 0.1: continue
        for q_, tq in enumerate(np.linspace(-1, 1, 5)):
            add_gauss(hdr, r_[0] + FFP['jit'][j, q_] * 0.5 * k, r_[1] + tq * 3 * k, 0.8 * k, FF, a_ * 0.16 * (1 - 0.5 * abs(tq)))
    return n

# ---------------------------------------------------------------- a frame
_W = {}
def world():
    """the pond's surface (final30_surf: one layout with the hall), copied -- set_time moves 玄奘's leaf and stalk on it"""
    if 'W' not in _W: _W['W'] = copy.deepcopy(FS.surface())
    return _W['W']
_TX = None
MB_N = 8
def frame_hdr(t, ss=1.0, dune=None, verbose=False, cam=None, bird=True):
    """one sub-frame before the bloom: (hdr, the bird's coverage).  cam / bird: final30_half's air pass (its lens, the bird only above the water)"""
    global _TX
    t0 = time.time(); Wd, H0 = int(1920 * ss), int(1080 * ss); k = Wd / 1920
    W = world(); set_time(W, t)
    if _TX is None: _TX = textures()
    if cam is None: cam = FU.cam_at(t, Wd, H0)
    install_sky(cam, _TX)
    if dune is None: dune = dune10.DuneEnv(cam.pos, verbose=False)
    A = AirScene30(W, _TX, cam, dune=dune); hdr = A.render().astype(np.float32); TA = A.T.astype(np.float32)
    if verbose: print('  %.4f base %.1fs' % (t, time.time() - t0), flush=True)
    hdr0 = hdr.copy()
    draw_flowers(hdr, TA, cam, W, k)
    RS = draw_trail(hdr, TA, cam, t, k)
    pose, spread = bird_pose(t)
    bs = cv2.GaussianBlur(hdr0, (0, 0), 4 * k); rm = cv2.GaussianBlur(hdr0, (0, 0), 6 * k).mean(-1) / 20.0
    rig = dict(spread=spread, flap=float(m8.wing_flap(t)), tv=FC.top_view(cam, pose))      # flap: r31's slow stroke over the top
    if t > 49.4: rig['clip'] = (YS, 1.0)                          # r30 续 14: cut at the water as it dives in
    if bird and float(pose.P[1]) > YS - 0.35: hdr, cov, win = FC.render_bird(cam, pose, rig, FC.ENV['F8m'], hdr, bs, rm, NS=4, light_w=MOON_AIR)
    else: cov = np.zeros(hdr.shape[:2], np.float32)
    if t >= 49.5:
        import final30_dive as DV
        DV.air_extras(hdr, TA, cam, t, k)
    bsx = project(cam, pose.P)[0][0]
    draw_fireflies(hdr, TA, cam, t, k, RS, bsx)
    return hdr, cov
def ref(t, ss=1.0, verbose=True, tag='', sub=MB_N):
    """the frame at t: the mean of the sub-frames (the dune's view from the lens at t), then F8m's finish"""
    t0 = time.time(); os.makedirs(OUTD, exist_ok=True); k = ss
    dune = dune10.DuneEnv(FU.cam_at(t).pos, verbose=False)
    acc = None; cv = None
    for tk in FU.sub_times(t, sub):
        h, c = frame_hdr(tk, ss, dune, verbose and sub == 1)
        h = np.where(np.isfinite(h), h, 0.0)
        acc = h if acc is None else acc + h; cv = c if cv is None else cv + c
    hdr = acc / max(sub, 1); cov = cv / max(sub, 1)
    hb = bloom(hdr, 0.30); att = cv2.GaussianBlur(cov, (0, 0), 1.0 * k + 0.3)
    hdr = hdr + (hb - hdr) * (1 - 0.92 * att)[..., None]
    for grain, suf in ((0.010, ''), (0.0, '_nograin')):
        disp = finish(hdr * 1.05, bg_top='#000000', bg_bot='#000000', vignette=0.30, grain=grain, seed=int(round(t * 60)))
        save(disp, os.path.join(OUTD, 'p_%06.3f%s%s.png' % (t, tag, suf)))
    np.save(os.path.join(OUTD, 'p_%06.3f%s_hdr.npy' % (t, tag)), hdr.astype(np.float16))
    if verbose: print('%.3f done (%d sub-frames) %.1fs' % (t, sub, time.time() - t0), flush=True)
    return hdr

# ---------------------------------------------------------------- export for the GPU (r30 续 9): public/ch2final/pond/
PUB = os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2final', 'pond')
TEST_T = [44.2, 46.2, 47.3, 48.5, 49.3]
def save_bin(name, arr, dtype='f32'):
    """gzip'd raw texture (row 0 = numpy row 0); returns its header"""
    import gzip
    a = np.ascontiguousarray(np.asarray(arr).astype({'f16': np.float16, 'f32': np.float32}[dtype]))
    with gzip.open(os.path.join(PUB, name + '.bin.gz'), 'wb', compresslevel=6) as f: f.write(a.tobytes())
    return dict(name=name, w=int(a.shape[1]) if a.ndim > 1 else int(a.shape[0]), h=int(a.shape[0]) if a.ndim > 1 else 1,
                c=1 if a.ndim <= 2 else int(a.shape[2]), dtype=dtype)
DUNE_TAB = 0.25                                       # m: the inverse tables of the previz grid (x -> fractional texel of the x6 terrain)
def dune_inputs():
    """dune10.DuneEnv's camera-independent inputs: the x6 terrain, the grid's inverse tables, the angle grids, the noise tiles"""
    import sketch8 as S
    T = dune10.Terrain(); de = dune10
    D0 = dict(psi0=-66.0, psi1=80.0, dpsi=0.04, el1=21.0, de=0.02, k_amb=0.19, k_moon=0.10, k_fire=1.6, k_rim=0.50, k_crest=0.03, k_dir=0.45,
              k_pool=0.12, k_cg=0.0, k_glow=1.8, k_smoke=1.8, k_flame=2.0)
    psi = np.arange(D0['psi0'], D0['psi1'] + 1e-9, D0['dpsi']).astype(np.float32); el = np.arange(0.0, D0['el1'] + 1e-9, D0['de']).astype(np.float32)
    nP, nE = psi.size, el.size
    tabs = {}
    for nm, g in (('x', S._gx), ('z', S._gz)):           # the grid, and per 0.25 m cell the interval its start falls in (np.interp, exactly)
        xs = g[0] + np.arange(int(math.ceil((g[-1] - g[0]) / DUNE_TAB)) + 1) * DUNE_TAB
        tabs[nm] = dict(x0=float(g[0]), n=int(xs.size), v=np.clip(np.searchsorted(g, xs, 'right') - 1, 0, len(g) - 2).astype(np.float32), g=g.astype(np.float32))
    nzt = fbm_tile(512, 2.2, 31, kmin=2).astype(np.float32); nz_ = cv2.resize(nzt, (nP, nE))
    st = fbm_tile(512, 2.0, 41, kmin=3).astype(np.float32); st = (st - st.mean()) / (st.std() + 1e-6)
    st64 = cv2.resize(st, (nP * 2, 64))[:, ::2]
    smk = fbm_tile(256, 2.0, 37, kmin=2).astype(np.float32); smk = (smk - smk.mean()) / (smk.std() + 1e-6)
    return dict(T=T, D0=D0, psi=psi, el=el, tabs=tabs, nzt=nzt, nz_mean=float(nz_.mean()), nz_std=float(nz_.std()), st64=np.ascontiguousarray(st64),
                smk=smk, r=np.geomspace(3.0, 1800.0, 4500), tsh=np.geomspace(0.4, 700.0, 140), FIRE=np.asarray(S.FIRE, float))
def cmd_export_dune():
    os.makedirs(PUB, exist_ok=True); t0 = time.time()
    I = dune_inputs(); tex = []
    tex.append(save_bin('dune_h6', I['T'].h))
    for nm in ('x', 'z'): tex.append(save_bin('dune_tab' + nm, I['tabs'][nm]['v'][None])); tex.append(save_bin('dune_g' + nm, I['tabs'][nm]['g'][None]))
    tex.append(save_bin('dune_psi', I['psi'][None])); tex.append(save_bin('dune_el', I['el'][None]))
    tex.append(save_bin('dune_r', I['r'][None])); tex.append(save_bin('dune_tsh', I['tsh'][None]))
    tex.append(save_bin('dune_nzt', I['nzt'])); tex.append(save_bin('dune_st64', I['st64'])); tex.append(save_bin('dune_smk', I['smk']))
    J = dict(tex=tex, params=I['D0'], nP=int(I['psi'].size), nE=int(I['el'].size), n6=int(I['T'].n),
             tab={nm: dict(x0=I['tabs'][nm]['x0'], n=I['tabs'][nm]['n'], d=DUNE_TAB) for nm in ('x', 'z')},
             nz_mean=I['nz_mean'], nz_std=I['nz_std'], FIRE=I['FIRE'].tolist(), UP=dune10.UP, PSI_MOON=dune10.PSI_MOON, EL_M=m8.EL_M,
             m8=dict(FSH=m8.FSH, FSL=m8.FSL, RSH=m8.RSH, RSL=m8.RSL, UW_LEAF=m8.UW_LEAF.tolist(), f=m8._f.tolist(), lft=m8._lft.tolist(), DEPTH=m8.DEPTH),
             cols=dict(SAND_AMB=dune10.SAND_AMB.tolist(), SAND_MOON=dune10.SAND_MOON.tolist(), RIM_C=dune10.RIM_C.tolist(), FIRE_C=dune10.FIRE_C.tolist(),
                       FLAME_IN=dune10.FLAME_IN.tolist(), FLAME_OUT=dune10.FLAME_OUT.tolist(), SMOKE_C=dune10.SMOKE_C.tolist()),
             tests=[dict(t=t, cam=FU.cam_at(t).pos.tolist()) for t in TEST_T])
    json.dump(J, open(os.path.join(PUB, 'dune.json'), 'w'), separators=(',', ':'))
    tot = sum(os.path.getsize(os.path.join(PUB, f)) for f in os.listdir(PUB) if f.startswith('dune'))
    print('dune inputs %.1fs, %.1f MB' % (time.time() - t0, tot / 1e6))
ROW_HZ = 1920
def stem_segments(st):
    """air9.AirScene.objects' stem part: the segments above the water (the lower one cut at the surface), (pa, pb, r, s0, len)"""
    P = st['P']; rr = st['r']; out = []
    if P[:, 1].max() <= YS: return out
    acc = 0.0
    for j in range(len(P) - 1):
        pa, pb = P[j].copy(), P[j + 1].copy()
        if pb[1] <= YS and pa[1] <= YS: continue
        if pa[1] < YS: f = (YS - pa[1]) / (pb[1] - pa[1]); pa = pa + (pb - pa) * f
        ln = float(np.linalg.norm(pb - pa)); out.append((pa, pb, float(rr[j]) * 0.95, acc, ln)); acc += ln
    return out
def row_at(t):
    """one per-sub-frame row: the lens (pos f r u F at 1920 x 1080), 玄奘's leaf (centre, normal), the bird (P, R, MU, spread, flap)"""
    c = FU.cam_at(t); xc, xn = xz_at(t); pose, spread = bird_pose(t)
    return [*c.pos, *c.f, *c.r, *c.u, c.F, *xc, *xn, *pose.P, *np.asarray(pose.R).reshape(-1), pose.MU, spread, float(m8.wing_flap(t))]
def cmd_export():
    """public/ch2final/pond/: pond.json (world, rows, trail, fireflies, constants) + textures"""
    os.makedirs(PUB, exist_ok=True); t0 = time.time()
    W = world(); TX = textures(); A = AirScene30(W, TX, FU.cam_at(47.3, 192, 108), dune=object())   # (with a dune: the low tree line)
    k_ = lambda l: {'n': 0, 'x': 1, 'g': 2}[l['kind']]
    floats = [[l['x'], l['z'], l['R'], l['rot'], k_(l)] for l in W['float']]
    stand = [[l['x'], l['z'], l['h'], l['R'], k_(l), *nz(np.asarray(l['n'], float)), l['rot'], 0.16 if l['kind'] == 'x' else 0.24] for l in W['stand'] if l['kind'] != 'x']
    xs = W['xs']; segs = []
    for st in W['stems']:
        if st is W['xstem']: continue
        for pa, pb, r, s0, ln in stem_segments(st): segs.append([*pa, *pb, r, s0, ln, st['seed'] % 97, 1 if st.get('kind') == 'x' else 0])
    xst = W['xstem']
    # rows: 1920 Hz, every sub-frame of 43.6 .. 49.85 on the grid
    i0, i1 = int(round(T_AIR0 * ROW_HZ)) - 8, int(round(49.96 * ROW_HZ)) + 8            # (r30 续 14: through the half-water's air pass)
    rows = np.array([row_at(i / ROW_HZ) for i in range(i0, i1 + 1)], np.float64)
    # the trail: the m8 path from the launch at 0.5 ms (each frame takes its prefix), the shed glyphs' bases
    TT = np.arange(m8.TL, m8.TENT + 1e-9, 0.0005); BP3 = FU.sl2uw(np.asarray(m8.bird_pos(TT)).reshape(len(TT), -1)[:, :3])
    ts = m8.TL + SHED['u'] * (m8.TENT - m8.TL); Q0 = FU.sl2uw(np.asarray(m8.bird_pos(ts)).reshape(len(ts), -1)[:, :3])
    # the sky's stars in lattice cells of 40 x 40 texels (0.8 deg), for the GPU's neighbourhood search
    S = sky_data(); sx = np.floor((S['sa'] + 180) / RES).astype(np.int64); sy = np.floor(S['se'] / RES).astype(np.int64)
    cx, cy = sx // 40, sy // 40; NCX, NCY = SKY_NX // 40, (SKY_NY + 39) // 40
    order = np.lexsort((cx, cy)); cell = cy * NCX + cx
    start = np.searchsorted(cell[order], np.arange(NCX * NCY + 1))
    cells = np.stack([start[:-1], np.diff(start)], -1).reshape(NCY, NCX, 2)
    xi = np.round((S['sa'] + 180) / 360 * 4096 - 0.5).astype(np.int64); yi = np.round(S['se'] / 90 * 1024 - 0.5).astype(np.int64)
    stars = np.stack([sx[order], sy[order], S['sb'][order], (xi + 4096 * yi)[order]], -1).astype(np.float64)
    assert np.allclose((xi + 0.5) / 4096 * 360 - 180, S['sa']) and np.allclose((yi + 0.5) / 1024 * 90, S['se'])
    tex = [save_bin('rows', rows.astype(np.float32)), save_bin('trail', BP3.astype(np.float32)),
           save_bin('stars', stars.astype(np.float32)[None]), save_bin('star_cell', cells.astype(np.float32)),
           save_bin('nbf', S['nbf']), save_bin('tnoise', A.tnoise), save_bin('cell', A.cell), save_bin('dots', TX['dots']),
           save_bin('wave_big', A.wave_big[0]), save_bin('trees', np.stack([A.taz, A.tel], -1)[None])]
    atlas = np.zeros((512, 1008, 2), np.float32); x0 = 0                 # the 6 wave levels side by side (the GPU has 16 texture units)
    for L, (g, T) in enumerate(A.wave): n = g.shape[0]; atlas[:n, x0:x0 + n] = g; x0 += n
    tex.append(save_bin('wave_atlas', atlas))
    hx = lambda h: hexlin(h).tolist()
    J = dict(tex=tex, YS=YS, T0=T_AIR0, T1=T_AIR1, row_hz=ROW_HZ, row_i0=i0, row_w=int(rows.shape[1]), mb=dict(n=MB_N, shutter=FU.MB_SHUTTER),
             floats=floats, stand=stand, xs=dict(R=xs['R'], rot=xs['rot'], k=0.16), segs=segs,
             xstem=dict(P0=W['xstem0'].tolist(), r=xst['r'].tolist(), seed=int(xst['seed'] % 97)),
             flowers=[np.asarray(f, float).tolist() for f in W['flowers']], fkind=W['fkind'],
             trail=dict(TL=m8.TL, TENT=m8.TENT, dt=0.0005, n=int(len(TT))), shed=dict(t=ts.tolist(), Q0=Q0.tolist(), off=SHED['off'].tolist(), sz=SHED['sz'].tolist(), a=SHED['a'].tolist()),
             ff=dict(xz=FFP['xz'].tolist(), y=FFP['y'].tolist(), a=FFP['a'].tolist(), ph=FFP['ph'].tolist(), sp=FFP['sp'].tolist(), jit=FFP['jit'].tolist(), X0=[float(m8.UW_LEAF[0]), float(m8.UW_LEAF[1])]),
             sky=dict(RES=RES, NX=SKY_NX, NY=SKY_NY, SIG=SIG_STAR, NCX=int(NCX), NCY=int(NCY), n=int(len(order)), s02=[dvec(24.0, -27.0).tolist(), dvec(29.0, 9.0).tolist()]),
             glint=dict(S0=GL_S0, SEED=GL_SEED), wave_T=A.wave[0][1], wave_big_T=A.wave_big[1],
             consts=dict(MOON_AIR=MOON_AIR.tolist(), SHORE=air9.SHORE, SHORE_D=30.0, MIST_RHO=air9.MIST_RHO, MIST_H=air9.MIST_H, MIST_C=air9.MIST_C.tolist(),
                         E_MOON=air9.E_MOON, MOON_C=air9.MOON_C.tolist(), LEAF_TOP=air9.LEAF_TOP.tolist(), LEAF_UND=air9.LEAF_UND.tolist(),
                         VEIN_N=air9.VEIN_N.tolist(), STEM_C=air9.STEM_C.tolist(), CYAN=CYAN.tolist(), GREEN=GREEN.tolist(), GOLD=GOLD.tolist(), F0W=air9.F0W,
                         cols={h: hx(h) for h in ('#2B3966', '#060A1C', '#A9BEEA', '#6E5AB8', '#DCE6FF', '#FFF4DC', '#FFC46B', '#070C16', '#5A6F8F', '#0C2E31',
                                                  '#CFE6E0', '#EAF2FF', '#9CC79A', '#B8D86A', '#DDEBFF', '#A9C4B0', '#C9DCCB', '#FFD27A', '#FFF3F4', '#F4A0C2',
                                                  '#D84A84', '#F2A7C6', '#4F6E33')}),
             tests=TEST_T)
    mr = np.random.default_rng(47); J['motes'] = [[float(mr.normal(0, 1)), float(mr.normal(0, 1)), float(mr.uniform(0.15, 0.7))] for _ in range(16)]   # draw_flowers' hero motes
    json.dump(J, open(os.path.join(PUB, 'pond.json'), 'w'), separators=(',', ':'))
    tot = sum(os.path.getsize(os.path.join(PUB, f)) for f in os.listdir(PUB))
    print('pond export %.1fs: %d floating, %d standing, %d stem segments, %d rows; pond/ %.1f MB' % (time.time() - t0, len(floats), len(stand), len(segs), len(rows), tot / 1e6))
def cmd_base_ref():
    """AirScene30.render at the test times (one sub-frame, no overlays): out30/pond/base_%.1f.npz (hdr, T) -- the GPU's base check"""
    global _TX
    os.makedirs(OUTD, exist_ok=True)
    if _TX is None: _TX = textures()
    for t in TEST_T:
        t0 = time.time(); W = world(); set_time(W, t); cam = FU.cam_at(t); install_sky(cam, _TX)
        A = AirScene30(W, _TX, cam, dune=dune10.DuneEnv(cam.pos, verbose=False)); hdr = A.render()
        np.savez_compressed(os.path.join(OUTD, 'base_%.1f.npz' % t), hdr=hdr.astype(np.float32), T=np.minimum(A.T, 1e4).astype(np.float32))
        print('base %.1f %.1fs' % (t, time.time() - t0), flush=True)
def cmd_dune_ref():
    """Python's DuneEnv at the test times (col, dist, the skyline): out30/pond/dune_%.1f.npz"""
    os.makedirs(OUTD, exist_ok=True)
    for t in TEST_T:
        t0 = time.time(); D = dune10.DuneEnv(FU.cam_at(t).pos, verbose=False)
        np.savez_compressed(os.path.join(OUTD, 'dune_%.1f.npz' % t), col=D.col, dist=D.dist, sky_f=D.sky_f.astype(np.float32), R=D.R,
                            fire=np.array([D.fpsi, D.fel, D.fd, D.fdh]))
        print('dune %.1f %.1fs' % (t, time.time() - t0), flush=True)

if __name__ == '__main__':
    a = sys.argv[1:]
    ss = float(a[a.index('--ss') + 1]) if '--ss' in a else 1.0
    skip = {a.index(f) + 1 for f in ('--ss', '--tilt', '--sub') if f in a}
    if '--tilt' in a: TILT = a[a.index('--tilt') + 1]
    ts = [float(x) for j, x in enumerate(a[1:], 1) if j not in skip and not x.startswith('--')]
    if a and a[0] == 'ref':
        sub = int(a[a.index('--sub') + 1]) if '--sub' in a else MB_N
        for t in ts: ref(t, ss, tag='' if TILT == 'rec' else '_' + TILT, sub=sub)
    elif a and a[0] == 'export_dune': cmd_export_dune()
    elif a and a[0] == 'export': cmd_export()
    elif a and a[0] == 'dune_ref': cmd_dune_ref()
    elif a and a[0] == 'base_ref': cmd_base_ref()
    elif a and a[0] == 'world':
        W = world(); print(W['info'])
