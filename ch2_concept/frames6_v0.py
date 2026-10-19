# F6a / F6b — the lotus pond is a crescent oasis (月牙泉) ringed by moonlit dunes
import sys, time, math, os
import numpy as np, cv2
from PIL import Image, ImageDraw
from core import *
from clouds import fbm_tile
from frames2 import (overlay_img, paste_rgba, add_mask_hdr, wrap_blur, remap_wrap, mip_sample, make_lumps,
                     ceil_shade, hole_radius, cloud_puff, comp_puff, stroke_path)
from bird import kingfisher, kingfisher_top

CEIL_Y = 230.0
S_CL = 1.25                                   # F6 cloud units -> metres
RC, PHI, WMAX = 230.0, math.radians(42.0), 92.0
T_W = np.array([RC * math.sin(math.radians(8)), 0.0, RC * math.cos(math.radians(8))])   # the 唐僧 leaf
LT = 2800.0                                   # tile period of the dune field (m)
GN = 4096

# ---------------------------------------------------------------- terrain
_TX = {}
def _tex(name, N, beta, seed, kmin):
    if name not in _TX: _TX[name] = fbm_tile(N, beta, seed, kmin=kmin)
    return _TX[name]

def _ts(name, x, z, period, N=256, beta=2.2, seed=1, kmin=2):
    T = _tex(name, N, beta, seed, kmin)
    return remap_wrap(T, x / period * N, z / period * N)

def dune_proc(x, z):
    w1 = _ts('w1', x, z, LT / 4, 256, 2.6, 11, 1)
    w2 = _ts('w2', x, z, LT / 16, 256, 2.2, 12, 2)
    ph = (11 * x + 4 * z) / LT + 0.33 * w1 + 0.06 * w2
    u = ph - np.floor(ph)
    a = 0.72
    f = np.where(u < a, 1 - np.clip(1 - u / a, 0, 1) ** 1.6, (1 - u) / (1 - a))
    A = 26 + 15 * np.tanh(_ts('am', x, z, LT / 2, 256, 2.4, 13, 1) * 0.8)
    A = A * (0.72 + 0.28 * np.tanh(_ts('ac', x, z, LT / 8, 256, 2.0, 14, 2)))
    sw = 16 * _ts('sw', x, z, LT / 2, 256, 2.8, 15, 1) + 5 * _ts('sw2', x, z, LT / 8, 256, 2.4, 16, 2)
    det = 0.9 * _ts('dt', x, z, LT / 64, 256, 2.0, 17, 3)
    return (A * f + sw + det + 24).astype(np.float32)

_G = {}
def dune_grid():
    if 'g' in _G: return _G['g']
    cache = '/data/ch2_concept/dunes_%d.npy' % GN
    if os.path.exists(cache):
        g = np.load(cache)
    else:
        xs = (np.arange(GN, dtype=np.float32) + 0.5) / GN * LT
        g = np.zeros((GN, GN), np.float32)
        for r0 in range(0, GN, 512):
            Z, X = np.meshgrid(xs[r0:r0 + 512], xs, indexing='ij')
            g[r0:r0 + 512] = dune_proc(X, Z)
        np.save(cache, g)
    _G['g'] = g
    return g

def dune_field(x, z):
    g = dune_grid()
    return remap_wrap(g, x / LT * GN - 0.5, z / LT * GN - 0.5)

def pond_sd(x, z):
    """signed distance (m) to the crescent shore, negative inside"""
    r = np.hypot(x, z); th = np.arctan2(x, z)
    jit = 1.0 + 0.07 * np.sin(th * 23 + 0.7) + 0.05 * np.sin(th * 51 + 2.1)
    u = np.clip(np.abs(th) / PHI, 0, 1)
    w = WMAX * 0.5 * np.clip(1 - u ** 2.2, 0, 1) ** 0.75 * jit
    d_in = np.abs(r - RC) - w
    over = np.maximum(np.abs(th) - PHI, 0) * r
    return np.where(np.abs(th) <= PHI, d_in, np.hypot(over, np.abs(r - RC)))

def big_dune(x, z):
    zc = 80 + 0.0012 * x * x
    Hb = 62 * np.exp(-(x / 240) ** 2) * (0.88 + 0.12 * np.cos(x / 37 + 0.4))
    zeta = z - zc
    face = np.clip(1 - zeta / (Hb / 0.64 + 1e-3), 0, 1)
    back = np.clip(1 + zeta / 330.0, 0, 1) ** 1.35
    f = np.where(zeta > 0, face, back)
    f = np.where(zeta > 0, f, f) 
    return Hb * f

def smax(a, b, k=6.0):
    h = np.clip(0.5 + 0.5 * (a - b) / k, 0, 1)
    return a * h + b * (1 - h) + k * h * (1 - h)

def terrain(x, z, with_d=False):
    d = pond_sd(x, z)
    dn = dune_field(x, z)
    beach = np.minimum(0.4 + 0.08 * np.maximum(d, 0) + 0.0022 * np.maximum(d, 0) ** 2, 34.0)
    b = smoothstep(8.0, 170.0, d)
    base = beach * (1 - b) + dn * b
    h = smax(base, big_dune(x, z), 7.0)
    bed = -3.0 + 2.6 * smoothstep(-9.0, 0.0, d)
    h = np.where(d < 0, bed, h)
    return (h, d) if with_d else h

def surf(x, z):
    return np.maximum(terrain(x, z), 0.0)

def march(o, D, tmax=12000.0, iters=260):
    n = D.shape[0]
    dy = D[:, 1]; sl = np.hypot(D[:, 0], D[:, 2])
    HMAX = 135.0
    t = np.where(o[1] > HMAX, (o[1] - HMAX) / np.maximum(-dy, 1e-6), 0.0)
    alive = (dy < 0.03) & (t < tmax)
    hit = np.zeros(n, bool)
    den = np.maximum(-dy, 0) + 0.80 * sl
    for it in range(iters):
        idx = np.nonzero(alive)[0]
        if idx.size == 0: break
        ti = t[idx]
        p = o + D[idx] * ti[:, None]
        g = p[:, 1] - surf(p[:, 0], p[:, 2])
        tol = 0.03 + ti * 0.0006
        done = g < tol
        hit[idx[done]] = True
        step = np.maximum(g * 0.85 / den[idx], 0.04 + ti * 0.0015)
        t[idx] = np.where(done, ti + np.minimum(g, 0) / np.maximum(den[idx], 1e-3), ti + step)
        out = (t[idx] > tmax) | (p[:, 1] > o[1] + 50)
        alive[idx[done | out]] = False
    return t, hit

# ---------------------------------------------------------------- shading helpers
SAND = hexlin('#D6C3A2')
def fog_col(dy):
    lo = hexlin('#2E3866') * 0.20; hz = hexlin('#7F8EC8') * 0.17
    c = lo * (1 - smoothstep(-0.30, 0.0, dy)[..., None]) + hz * smoothstep(-0.30, 0.0, dy)[..., None]
    return c

def fog_amt(t, y0, y1):
    ym = np.maximum((y0 + y1) * 0.5, 0)
    dens = 0.25 + 1.4 * np.exp(-ym / 70.0)
    return 1 - np.exp(-t * dens / 2600.0)

def beam_geo(Hc, T):
    D = norm(T - Hc); a_g = float(np.linalg.norm(T - Hc))
    def q(P):
        rel = P - Hc
        a = rel @ D
        perp = rel - a[..., None] * D
        rho = np.linalg.norm(perp, axis=-1)
        Rb = 10.5 + 6.0 * np.clip(a / a_g, 0, 1.2)
        return rho / Rb, a, perp
    return D, a_g, q

# ---------------------------------------------------------------- world render
def render_world(cam, sc, Hc, opts):
    W, H = cam.W, cam.H
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    d = cam.ray(xs + 0.5, ys + 0.5)
    dx, dy, dz = d[..., 0], d[..., 1], d[..., 2]
    F = cam.F; o = cam.pos
    hdr = np.zeros((H, W, 3), np.float32)
    Db, a_g, beam_q = beam_geo(Hc, T_W)
    mips, texel = make_lumps()
    # ---- terrain / water
    t, hit = march(o, d.reshape(-1, 3))
    t = t.reshape(H, W); hit = hit.reshape(H, W)
    P = o + d * t[..., None]
    hts, dsd = terrain(P[..., 0], P[..., 1] * 0 + P[..., 2], with_d=True)
    water = hit & (hts < 0.0)
    land = hit & ~water
    tw = np.where(water, o[1] / np.maximum(-dy, 1e-6), t)
    P = np.where(water[..., None], o + d * tw[..., None], P)
    t = np.where(water, tw, t)
    # normals of the land
    e = 0.7
    hx1 = surf(P[..., 0] + e, P[..., 2]); hx0 = surf(P[..., 0] - e, P[..., 2])
    hz1 = surf(P[..., 0], P[..., 2] + e); hz0 = surf(P[..., 0], P[..., 2] - e)
    nrm = np.stack([-(hx1 - hx0) / (2 * e), np.ones_like(hx1), -(hz1 - hz0) / (2 * e)], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    # wind ripples (shading only), faded by footprint
    fp = t / F
    sw = (11 * P[..., 0] + 4 * P[..., 2]) / math.hypot(11, 4)
    wr = cv2.resize(fbm_tile(256, 2.0, 77, kmin=3), (W, H))
    rip_amp = 0.22 * smoothstep(0.5, 0.08, fp) * (dsd > 3)
    rph = 2 * math.pi * (sw / 1.6 + 0.35 * wr)
    nrm = nrm + np.stack([np.cos(rph) * rip_amp * 11 / math.hypot(11, 4), np.zeros_like(rph), np.cos(rph) * rip_amp * 4 / math.hypot(11, 4)], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    # lights: soft key from the bright cloud around the hole, sky ambient, the beam
    Lk = norm(np.array([Hc[0] - T_W[0], (CEIL_Y - 0) * 0.9, Hc[2] - T_W[2]]))
    key = np.clip(((nrm * Lk).sum(-1) + 0.15) / 1.15, 0, 1) ** 1.3
    amb = 0.55 + 0.45 * nrm[..., 1]
    var = cv2.resize(fbm_tile(512, 2.4, 78, kmin=2), (W, H))
    alb = SAND * (0.86 + 0.10 * np.tanh(var))[..., None]
    wet = smoothstep(7.0, 0.5, dsd) * land
    alb = alb * (1 - 0.55 * wet[..., None])
    qL, aL, _ = beam_q(P)
    spot = smoothstep(1.25, 0.65, qL) * (aL > 0)
    lambB = np.clip((nrm * -Db).sum(-1), 0, 1)
    lcol = alb * (hexlin('#AFC0F0') * (0.085 * key)[..., None] + hexlin('#3A4A86') * (0.040 * amb)[..., None])
    lcol += alb * hexlin('#DCE6FF') * (1.1 * spot * lambB)[..., None]
    # crest glints (moonlit brinks)
    sp = smoothstep(2.2, 3.4, cv2.resize(fbm_tile(512, 0.6, 79, kmin=60), (W, H))) * key ** 4 * smoothstep(0.5, 0.05, fp)
    lcol += hexlin('#E8EEFF') * (sp * 0.25)[..., None]
    # ---- water: reflection of the luminous cloud base
    sg = np.maximum(-dy, 1e-4)
    srf = CEIL_Y / sg
    rip = cv2.resize(fbm_tile(512, 2.6, 41, kmin=4), (W, H))
    Xr = (P[..., 0] + dx * srf) / S_CL + rip * 2.0; Zr = (P[..., 2] + dz * srf) / S_CL + rip * 1.5
    fpr = (t + srf) / F / np.sqrt(np.maximum(sg, 0.04)) / S_CL
    rcol, _ = ceil_shade(mips, texel, Xr, Zr, fpr)
    fres = 0.02 + 0.98 * (1 - np.clip(sg, 0, 1)) ** 5
    shore_dark = smoothstep(-14.0, -1.0, dsd)
    wcol = hexlin('#041A17') * 0.30 + rcol * hexlin('#CFE6E6') * (fres * (0.9 + 0.3 * rip) * (1 - 0.35 * shore_dark))[..., None]
    wcol += hexlin('#9FB7E8') * (0.02 * spot)[..., None]
    gcol = np.where(water[..., None], wcol, lcol)
    # ---- sky / cloud base (rays that miss the ground)
    sky = ~hit
    up = sky & (dy > 0.0)
    if up.any():
        tc = np.where(up, np.minimum((CEIL_Y - o[1]) / np.maximum(dy, 1e-5), 20000), 0)
        Xc, Zc = (o[0] + dx * tc) / S_CL, (o[2] + dz * tc) / S_CL
        fpc = tc / F / np.maximum(dy, 0.05) ** 0.75 / S_CL
        ccol, cb = ceil_shade(mips, texel, Xc, Zc, fpc)
        hx_, hz_ = Xc - Hc[0] / S_CL, Zc - Hc[2] / S_CL
        th = np.arctan2(hz_, hx_); rr = np.hypot(hx_, hz_)
        rh = hole_radius(th)
        rim = up & (rr >= rh)
        rimg = np.exp(-np.maximum(rr - rh, 0) / 3.5) * rim
        ccol = ccol + (hexlin('#DCE6FF') * 1.6)[None, None] * (rimg ** 2.0)[..., None] + hexlin('#9AAAE0') * (0.30 * np.exp(-np.maximum(rr - rh, 0) / 12) * rim)[..., None]
        farside = np.clip(-hz_ / np.maximum(rr, 1e-3), -1, 1)
        edgen = remap_wrap(fbm_tile(256, 2.4, 35, kmin=4), Xc * 1.6, Zc * 1.6)
        edgen2 = remap_wrap(fbm_tile(256, 2.0, 36, kmin=8), Xc * 3.0, Zc * 3.0)
        sd = rh - rr + 1.4 * np.tanh(edgen) + 0.5 * np.tanh(edgen2)
        eb = smoothstep(-0.8, 1.2, sd) * up
        wband_w = 1.6 + 8.5 * smoothstep(-0.3, 0.9, farside)
        wband = np.exp(-np.maximum(sd, 0) / wband_w) * smoothstep(-0.4, 0.4, sd + 0.4)
        wtx = remap_wrap(fbm_tile(256, 3.0, 31, kmin=2), Xc * 2.5, Zc * 2.5)
        wallc = hexlin('#E3EBFF')[None, None] * ((0.7 + 0.9 * smoothstep(-0.2, 0.9, farside)) * (0.7 + 0.3 * np.tanh(wtx)))[..., None] * 1.3
        skyc = hexlin('#22307A')[None, None] * 0.55 + hexlin('#5868B0') * (0.12 * np.exp(-np.maximum(sd, 0) / 6.0) * (0.4 + 0.6 * smoothstep(-0.2, 0.9, farside)))[..., None]
        hole_c = skyc * (1 - wband[..., None]) + wallc * wband[..., None]
        ccol = ccol * (1 - eb[..., None]) + hole_c * eb[..., None]
        sky_in = up & (sd > 1.5 + 2.5 * smoothstep(-0.2, 0.9, farside))
        fgc = 1 - np.exp(-tc / 1100.0)
        ccol = ccol * (1 - fgc[..., None]) + fog_col(dy) * fgc[..., None]
        hdr = np.where(up[..., None], ccol, hdr)
        rng = np.random.default_rng(3)
        n = int(5200 * sc * sc) + 80
        sx_, sy_ = rng.uniform(0, W, n), rng.uniform(0, H, n)
        okk = sky_in[np.clip(sy_.astype(int), 0, H - 1), np.clip(sx_.astype(int), 0, W - 1)]
        for x_, y_ in zip(sx_[okk], sy_[okk]):
            add_gauss(hdr, x_, y_, 0.7 * sc + 0.35, hexlin('#E8ECFF'), rng.uniform(0.3, 1.2) ** 2 * 2.0)
    hdr = np.where((sky & ~up)[..., None], fog_col(dy), hdr)
    # ---- lotus leaves on the pond (explicit), clustered into communities with open channels
    rng = np.random.default_rng(12)
    nL = 60000
    LX = rng.uniform(-195, 195, nL); LZ = rng.uniform(128, 284, nL)
    dL = pond_sd(LX, LZ)
    f1 = _ts('lf1', LX, LZ, 140.0, 256, 2.6, 51, 2); f2 = _ts('lf2', LX, LZ, 90.0, 256, 2.2, 52, 3)
    blobs = smoothstep(-0.35, 0.65, f1)
    chan = np.clip(1 - np.abs(f2) / 0.22, 0, 1) ** 2
    dT = np.hypot(LX - T_W[0], LZ - T_W[2])
    dens = np.clip(np.maximum(blobs * (1 - 0.9 * chan), smoothstep(26, 8, dT)), 0, 1)
    dens *= smoothstep(-1.0, -6.0, dL)
    acc = (dL < -0.8) & (rng.random(nL) < dens * 0.62)
    LX, LZ, dT = LX[acc], LZ[acc], dT[acc]
    lr = rng.uniform(0.32, 0.55, len(LX))
    PL = np.stack([LX, np.zeros_like(LX), LZ], 1)
    px_, py_, pz_ = cam.project(PL)
    ok = (pz_ > 1) & (px_ > -10) & (px_ < W + 10) & (py_ > -10) & (py_ < H + 10)
    px_, py_, pz_, lr, LX, LZ, dT = px_[ok], py_[ok], pz_[ok], lr[ok], LX[ok], LZ[ok], dT[ok]
    dist = np.sqrt((LX - o[0]) ** 2 + (LZ - o[2]) ** 2 + o[1] ** 2)
    sing = o[1] / dist
    rpx = lr * F / pz_
    A_px = math.pi * rpx ** 2 * sing
    qLv, _, _ = beam_q(PL[ok])
    litL = smoothstep(1.15, 0.6, qLv)
    lum = 0.55 + 0.45 * rng.random(len(px_))
    cov = np.zeros((H, W), np.float32); lc = np.zeros((H, W), np.float32); ll = np.zeros((H, W), np.float32)
    bins = [0, 0.8, 1.4, 2.2, 3.4, 5.0, 99]
    for b0, b1 in zip(bins[:-1], bins[1:]):
        m = (rpx >= b0) & (rpx < b1)
        if not m.any(): continue
        wgt = np.stack([A_px[m], A_px[m] * lum[m], A_px[m] * litL[m]], 1).astype(np.float32)
        lay = splat(H, W, px_[m], py_[m], wgt)
        rm = float(np.median(rpx[m])); smn = float(np.median(sing[m]))
        lay = cv2.GaussianBlur(lay, (0, 0), sigmaX=max(0.45, rm * 0.55), sigmaY=max(0.45, rm * 0.55 * max(smn, 0.25)))
        cov += lay[..., 0]; lc += lay[..., 1]; ll += lay[..., 2]
    cv_ = (1 - np.exp(-cov * 1.1)) * water
    lum_px = lc / np.maximum(cov, 1e-4); lit_px = ll / np.maximum(cov, 1e-4)
    leafc = hexlin('#24493F') * (0.022 + 0.032 * lum_px[..., None]) + hexlin('#8CC4A6') * (0.34 * lit_px[..., None]) + hexlin('#9FB0D8') * 0.006
    gcol = gcol * (1 - cv_[..., None]) + leafc * cv_[..., None]
    # dew glints (the star map's dust)
    gm = rng.random(len(px_)) < (0.07 + 0.5 * litL)
    I = ((rng.random(len(px_)) ** 3) * 0.9 + 0.05) * (1 + 6 * litL) * gm * np.exp(-dist / 1400.0)
    hue = rng.random(len(px_))
    gcolr = np.where((hue < 0.18)[:, None], hexlin('#9FEFFF')[None], np.where((hue > 0.94)[:, None], hexlin('#FFD9A0')[None], hexlin('#E6EEFF')[None]))
    glt = splat(H, W, px_, py_ - rpx * 0.15, (gcolr * I[:, None]).astype(np.float32))
    glt = cv2.GaussianBlur(glt, (0, 0), 0.55 * max(sc, 0.5) + 0.2) * water[..., None]
    # ---- aerial perspective
    fa = np.where(hit, fog_amt(t, o[1], P[..., 1]), 1.0)
    gcol = gcol * (1 - fa[..., None]) + fog_col(dy) * fa[..., None]
    hdr = np.where(hit[..., None], gcol, hdr)
    hdr += glt * 2.0 * (1 - fa[..., None])
    info = dict(cam=cam, t=t, hit=hit, water=water, P=P, fa=fa, leaves=dict(px=px_, py=py_, LX=LX, LZ=LZ, lit=litL, rpx=rpx, dT=dT),
                Db=Db, a_g=a_g, beam_q=beam_q)
    return hdr, info

def beam_volume(hdr, cam, Hc, info, sc, amp=1.0, K=48):
    H, W = hdr.shape[:2]
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    d = cam.ray(xs + 0.5, ys + 0.5)
    dx, dy, dz = d[..., 0], d[..., 1], d[..., 2]
    Db, a_g, beam_q = info['Db'], info['a_g'], info['beam_q']
    O = cam.pos
    rel0 = O - Hc
    up = dy > 0
    tc = np.where(up, (CEIL_Y - O[1]) / np.maximum(dy, 1e-5), 1e5)
    tend = np.where(info['hit'], info['t'], np.minimum(tc, 30000.0))
    Rmax = 18.0
    dd_ = d - (d @ Db)[..., None] * Db
    oo = rel0 - (rel0 @ Db) * Db
    qa = (dd_ * dd_).sum(-1); qb = 2 * (dd_ * oo).sum(-1); qc = (oo * oo).sum() - Rmax ** 2
    disc = qb * qb - 4 * qa * qc
    ok = disc > 0
    sq = np.sqrt(np.maximum(disc, 0))
    t1 = np.clip((-qb - sq) / (2 * np.maximum(qa, 1e-6)), 0.3, None); t2 = np.minimum((-qb + sq) / (2 * np.maximum(qa, 1e-6)), tend)
    ok &= t2 > t1
    span = np.where(ok, t2 - t1, 0)
    st = fbm_tile(256, 2.6, 61, kmin=2)
    e1 = norm(np.cross(Db, [0, 1, 0])); e2 = np.cross(Db, e1)
    jit = np.random.default_rng(1).random((H, W)).astype(np.float32)
    Ib = np.zeros((H, W), np.float32)
    for k in range(K):
        tt = t1 + span * ((k + jit) / K)
        Pp = O + d * tt[..., None]
        q, a, perp = beam_q(Pp)
        u = (perp @ e1) / 2.0; v = (perp @ e2) / 2.0
        streak = remap_wrap(st, u * 2.2 + 50, v * 2.2 + 50)
        den = smoothstep(1.0, 0.75, q) * (a > 0) * (a < a_g) * (0.18 + 0.82 * smoothstep(-0.3, 1.5, streak) ** 1.4) * smoothstep(0.0, 6.0, a)
        den *= np.exp(-tt / 2200.0) * (0.45 + 0.55 * np.exp(-np.maximum(a, 0) / 260)) * (1 - 0.5 * smoothstep(0.85, 1.0, a / a_g))
        Ib += den * (span / K)
    Ib *= ok
    hdr += hexlin('#C9D8FF')[None, None] * (Ib * 0.016 * amp)[..., None]
    return Ib

if __name__ == '__main__':
    which = sys.argv[1]; sc = float(sys.argv[2]) if len(sys.argv) > 2 else 0.35
    t0 = time.time()
    W, H = int(1920 * sc), int(1080 * sc)
    if which in ('A', 'B'):
        if which == 'A':
            cam = aim((-60, 200, 700), T_W, 1180 * sc, 800 * sc, vfov=70, W=W, H=H, roll=-3.0)
            r = cam.ray(np.array(420.0 * sc), np.array(185.0 * sc)); Hc = cam.pos + r * ((CEIL_Y - cam.pos[1]) / r[1])
        else:
            camA = aim((-60, 200, 700), T_W, 1180 * sc, 800 * sc, vfov=70, W=W, H=H, roll=-3.0)
            r = camA.ray(np.array(420.0 * sc), np.array(185.0 * sc)); Hc = camA.pos + r * ((CEIL_Y - camA.pos[1]) / r[1])
            cam = aim((10, 95, 322), T_W, 1100 * sc, 705 * sc, vfov=70, W=W, H=H)
        print('pitch %.1f' % math.degrees(math.asin(cam.f[1])), 'Hc', Hc.round(1))
        hdr, info = render_world(cam, sc, Hc, {})
        print('world %.1fs' % (time.time() - t0))
        beam_volume(hdr, cam, Hc, info, sc)
        disp = finish(bloom(hdr, 0.8), bg_top='#07061A', bg_bot='#0A1418', vignette=0.3, seed=6)
        save(disp, 'out/F6%s_raw.png' % which.lower())
    print('done %.1fs' % (time.time() - t0))
