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
RC, PHI, WMAX = 260.0, math.radians(58.0), 120.0
TH_T = math.radians(-8.0)                     # where the 唐僧 leaf sits on the arc
PSI = math.radians(float(os.environ.get('PSI', '90')))
T_LOC = np.array([RC * math.cos(TH_T), RC * math.sin(TH_T)])
NT = np.array([math.cos(TH_T), math.sin(TH_T)]); TT = np.array([-math.sin(TH_T), math.cos(TH_T)])
T_W = np.array([0.0, 0.0, 0.0])
_cP, _sP = math.cos(PSI), math.sin(PSI)
LT = 2800.0                                   # tile period of the dune field (m)
GN = 4096

def to_local(x, z):
    """world (x,z) -> pond-local (u,v): arc centre at origin, arc = radius RC, horns at +-PHI"""
    xb = x * _cP - z * _sP; zb = x * _sP + z * _cP
    a, b = -xb, -zb
    return T_LOC[0] + a * NT[0] + b * TT[0], T_LOC[1] + a * NT[1] + b * TT[1]

def to_world(u, v):
    w0, w1 = u - T_LOC[0], v - T_LOC[1]
    xb = -(w0 * NT[0] + w1 * NT[1]); zb = -(w0 * TT[0] + w1 * TT[1])
    return xb * _cP + zb * _sP, -xb * _sP + zb * _cP

# ---------------------------------------------------------------- terrain
_TX = {}
def _tex(name, N, beta, seed, kmin):
    if name not in _TX: _TX[name] = fbm_tile(N, beta, seed, kmin=kmin)
    return _TX[name]

def _ts(name, x, z, period, N=256, beta=2.2, seed=1, kmin=2):
    T = _tex(name, N, beta, seed, kmin)
    return remap_wrap(T, x / period * N, z / period * N)

def dune_proc(x, z):
    # warps must stay smooth (beta >= 5) and weak enough that the phase never folds back
    w1 = _ts('w1', x, z, LT / 2, 256, 5.0, 11, 1)
    w2 = _ts('w2', x, z, LT / 8, 256, 5.0, 12, 1)
    ph = (3 * x + 11 * z) / LT + 0.30 * w1 + 0.05 * w2
    u = ph - np.floor(ph)
    a = 0.72
    f = np.where(u < a, 1 - np.clip(1 - u / a, 0, 1) ** 1.6, (1 - u) / (1 - a))
    A = 26 + 15 * np.tanh(_ts('am', x, z, LT / 2, 256, 5.0, 13, 1) * 0.8)
    A = A * (0.72 + 0.28 * np.tanh(_ts('ac', x, z, LT / 8, 256, 5.0, 14, 1)))
    sw = 16 * _ts('sw', x, z, LT / 2, 256, 5.0, 15, 1) + 5 * _ts('sw2', x, z, LT / 8, 256, 5.0, 16, 1)
    det = 1.6 * _ts('dt', x, z, LT / 16, 256, 5.0, 17, 1)
    return (A * f + sw + det + 24).astype(np.float32)

_G = {}
def dune_grid():
    if 'g' in _G: return _G['g']
    cache = '/data/ch2_concept/dunes6_%d.npy' % GN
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

def pond_polar(x, z):
    u, v = to_local(x, z)
    return np.hypot(u, v), np.arctan2(v, u)

def pond_hw(th, jitter=True):
    jit = 1.0 + 0.06 * np.sin(th * 23 + 0.7) + 0.04 * np.sin(th * 51 + 2.1) if jitter else 1.0
    uu = np.clip(np.abs(th) / PHI, 0, 1)
    return WMAX * 0.5 * np.clip(1 - uu ** 2.2, 0, 1) ** 0.75 * jit

def pond_sd(x, z, jitter=True):
    """signed distance (m) to the crescent shore, negative inside"""
    r, th = pond_polar(x, z)
    d_in = np.abs(r - RC) - pond_hw(th, jitter)
    over = np.maximum(np.abs(th) - PHI, 0) * r
    return np.where(np.abs(th) <= PHI, d_in, np.hypot(over, np.abs(r - RC)))

def big_ridge(v):
    ur = 70 - 0.001 * v * v + 7 * np.sin(v / 57 + 0.5)
    Hb = 66 * np.exp(-(v / 280) ** 2) * (0.88 + 0.12 * np.cos(v / 45 + 0.3))
    return ur, Hb

def big_dune(x, z):
    """鸣沙山: a tall dune inside the crescent's concave side, slip face toward the water"""
    u, v = to_local(x, z)
    ur, Hb = big_ridge(v)
    zeta = u - ur
    ext = Hb / 0.62 + 1e-3
    s = np.clip(zeta / ext, 0, 1.2)
    face = np.clip(1 - s, 0, 1) ** 1.08
    back = np.clip(1 + zeta / 380.0, 0, 1) ** 1.5
    return Hb * np.where(zeta > 0, face, back)

def smax(a, b, k=6.0):
    h = np.clip(0.5 + 0.5 * (a - b) / k, 0, 1)
    return a * h + b * (1 - h) + k * h * (1 - h)

def terrain(x, z, with_d=False):
    d = pond_sd(x, z)
    dn = dune_field(x, z)
    dp = np.maximum(pond_sd(x, z, False), 0)
    beach = 30.0 * np.tanh((0.4 + 0.07 * dp + 0.0020 * dp ** 2) / 30.0)   # soft cap: no crease ring
    dnz = dp + 85.0 * _ts('bn', x, z, 700.0, 128, 5.0, 23, 1) + 20.0 * _ts('bn2', x, z, 175.0, 128, 5.0, 24, 1)
    b = smoothstep(10.0, 210.0, dnz)
    dn = dn * (0.45 + 0.55 * smoothstep(20.0, 300.0, dnz))
    base = beach * (1 - b) + np.maximum(dn, beach * 0.6) * b
    h = smax(base, big_dune(x, z) * smoothstep(4.0, 24.0, d), 7.0)
    bed = -3.0 + 2.6 * smoothstep(-9.0, 0.0, d)
    h = np.where(d < 0, bed, h)
    return (h, d) if with_d else h

def surf(x, z):
    return np.maximum(terrain(x, z), 0.0)

HMAX = 140.0
def march(o, D, tmax=14000.0, iters=300):
    n = D.shape[0]
    dy = D[:, 1]; sl = np.hypot(D[:, 0], D[:, 2])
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
        out = (t[idx] > tmax) | (p[:, 1] > max(o[1], HMAX) + 50)
        alive[idx[done | out]] = False
    return t, hit

def shadow(P, L, k=10.0, tmax=520.0, iters=110):
    """soft shadow toward a directional light (1 = lit)"""
    n = P.shape[0]
    res = np.ones(n, np.float32)
    t = np.full(n, 1.5, np.float32)
    alive = np.ones(n, bool)
    for it in range(iters):
        idx = np.nonzero(alive)[0]
        if idx.size == 0: break
        ti = t[idx]
        p = P[idx] + L[None] * ti[:, None]
        g = p[:, 1] - surf(p[:, 0], p[:, 2])
        res[idx] = np.minimum(res[idx], np.clip(k * g / ti, 0, 1))
        t[idx] = ti + np.maximum(g * 0.6, 0.6 + ti * 0.02)
        stop = (res[idx] < 0.01) | (p[:, 1] > HMAX) | (t[idx] > tmax)
        alive[idx[stop]] = False
    return res

# ---------------------------------------------------------------- shading helpers
SAND = hexlin('#D6C3A2')
L_KEY = norm(np.array([0.40, 0.42, -0.81]))          # low skylight from the clear band ahead-right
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
        Rb = 9.0 + 5.0 * np.clip(a / a_g, 0, 1.2)
        return rho / Rb, a, perp
    return D, a_g, q

def cloud_view(Xc, Zc, tc, dy, Hc, mips, texel, F, up):
    """cloud base seen from below at metres (Xc,Zc) on y=CEIL_Y, incl. the punched hole"""
    X, Z = Xc / S_CL, Zc / S_CL
    fpc = tc / F / np.maximum(np.abs(dy), 0.05) ** 0.75 / S_CL
    ccol, cb = ceil_shade(mips, texel, X, Z, fpc)
    hx_, hz_ = X - Hc[0] / S_CL, Z - Hc[2] / S_CL
    th = np.arctan2(hz_, hx_); rr = np.hypot(hx_, hz_)
    rh = hole_radius(th)
    rim = up & (rr >= rh)
    rimg = np.exp(-np.maximum(rr - rh, 0) / 3.5) * rim
    ccol = ccol + (hexlin('#DCE6FF') * 1.6)[None, None] * (rimg ** 2.0)[..., None] + hexlin('#9AAAE0') * (0.30 * np.exp(-np.maximum(rr - rh, 0) / 12) * rim)[..., None]
    farside = np.clip(-hz_ / np.maximum(rr, 1e-3), -1, 1)
    edgen = remap_wrap(_tex('e1', 256, 2.4, 35, 4), X * 1.6, Z * 1.6)
    edgen2 = remap_wrap(_tex('e2', 256, 2.0, 36, 8), X * 3.0, Z * 3.0)
    sd = rh - rr + 1.4 * np.tanh(edgen) + 0.5 * np.tanh(edgen2)
    eb = smoothstep(-0.8, 1.2, sd) * up
    wband_w = 1.6 + 8.5 * smoothstep(-0.3, 0.9, farside)
    wband = np.exp(-np.maximum(sd, 0) / wband_w) * smoothstep(-0.4, 0.4, sd + 0.4)
    wtx = remap_wrap(_tex('e3', 256, 3.0, 31, 2), X * 2.5, Z * 2.5)
    wallc = hexlin('#E3EBFF')[None, None] * ((0.7 + 0.9 * smoothstep(-0.2, 0.9, farside)) * (0.7 + 0.3 * np.tanh(wtx)))[..., None] * 1.3
    skyc = hexlin('#22307A')[None, None] * 0.55 + hexlin('#5868B0') * (0.12 * np.exp(-np.maximum(sd, 0) / 6.0) * (0.4 + 0.6 * smoothstep(-0.2, 0.9, farside)))[..., None]
    hole_c = skyc * (1 - wband[..., None]) + wallc * wband[..., None]
    ccol = ccol * (1 - eb[..., None]) + hole_c * eb[..., None]
    sky_in = up & (sd > 1.5 + 2.5 * smoothstep(-0.2, 0.9, farside))
    return ccol, sky_in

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
    t0 = time.time()
    # ---- terrain / water
    t, hit = march(o, d.reshape(-1, 3))
    t = t.reshape(H, W); hit = hit.reshape(H, W)
    print('  march %.1fs' % (time.time() - t0))
    P = o + d * t[..., None]
    hts, dsd = terrain(P[..., 0], P[..., 2], with_d=True)
    water = hit & (hts < 0.0)
    land = hit & ~water
    tw = np.where(water, o[1] / np.maximum(-dy, 1e-6), t)
    P = np.where(water[..., None], o + d * tw[..., None], P)
    t = np.where(water, tw, t)
    dsd = np.where(water, pond_sd(P[..., 0], P[..., 2]), dsd)
    Px, Pz = P[..., 0], P[..., 2]
    fp = t / F                                   # metres per pixel
    # ---- land normals (footprint-filtered)
    e = np.clip(fp * 0.9, 1.2, 18.0)
    h0 = surf(Px, Pz)
    hx1 = surf(Px + e, Pz); hx0 = surf(Px - e, Pz); hz1 = surf(Px, Pz + e); hz0 = surf(Px, Pz - e)
    nrm = np.stack([-(hx1 - hx0) / (2 * e), np.ones_like(hx1), -(hz1 - hz0) / (2 * e)], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    lap = (hx1 + hx0 + hz1 + hz0) * 0.25 - h0
    crest = smoothstep(0.03, 0.14, -lap / e) * smoothstep(5.0, 0.8, fp) * land
    # wind ripples (shading only), faded by footprint
    kx, kz = 3 / math.hypot(3, 11), 11 / math.hypot(3, 11)
    swp = (kx * Px + kz * Pz) / 1.5 + 2.0 * _ts('rw', Px, Pz, 40.0, 256, 3.4, 77, 2)
    rip_amp = 0.25 * smoothstep(0.35, 0.06, fp) * (dsd > 3) * land
    rr_ = np.cos(2 * math.pi * swp) * rip_amp
    nrm = nrm + np.stack([rr_ * kx, np.zeros_like(rr_), rr_ * kz], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    # ---- lights
    ndl = (nrm * L_KEY).sum(-1)
    key = np.clip((ndl + 0.08) / 1.08, 0, 1) ** 1.25
    if opts.get('shadow', True):
        t1 = time.time()
        m = hit.reshape(-1) & (key.reshape(-1) > 0.002)
        sh = np.ones(H * W, np.float32)
        Pf = P.reshape(-1, 3)[m].copy(); Pf[:, 1] = np.maximum(Pf[:, 1], 0.0) + 0.25
        sh[m] = shadow(Pf, L_KEY)
        sh = sh.reshape(H, W)
        print('  shadow %.1fs' % (time.time() - t1))
    else:
        sh = np.ones((H, W), np.float32)
    amb = 0.55 + 0.45 * nrm[..., 1]
    v1 = _ts('al1', Px, Pz, 700.0, 128, 4.0, 21, 1)
    v2 = _ts('al2', Px, Pz, 110.0, 128, 4.0, 22, 1) * smoothstep(3.0, 0.6, fp)
    v3 = _ts('al3', Px, Pz, 240.0, 128, 4.5, 26, 1)
    alb = SAND * (0.86 + 0.07 * np.tanh(v1) + 0.06 * np.tanh(v2) + 0.06 * np.tanh(1.4 * v3))[..., None]
    wet = smoothstep(6.0, 0.4, dsd) * land
    alb = alb * (1 - 0.55 * wet[..., None])
    qL, aL, _ = beam_q(P)
    spot = smoothstep(1.25, 0.6, qL) * (aL > 0)
    spot_soft = smoothstep(3.2, 0.5, qL) * (aL > 0)
    lambB = np.clip((nrm * -Db).sum(-1), 0, 1)
    kI = opts.get('key', 0.17)
    lcol = alb * (hexlin('#B8C8F2') * (kI * key * sh)[..., None] + hexlin('#3A4A86') * (opts.get('amb', 0.032) * amb)[..., None])
    lcol += alb * hexlin('#DCE6FF') * (0.9 * spot * lambB)[..., None]
    lcol += hexlin('#C9D6FF') * (0.035 * crest * (0.25 + 0.75 * sh) * (0.3 + key))[..., None] * alb
    # ---- water: reflection of the luminous cloud base (+ hole)
    sg = np.maximum(-dy, 1e-4)
    srf = (CEIL_Y - 0.0) / sg
    rip = _ts('wrip', Px, Pz, 23.0, 256, 3.0, 41, 4) * smoothstep(2.0, 0.2, fp)
    Xr = Px + dx * srf + rip * 2.2; Zr = Pz + dz * srf + rip * 1.6
    rcol, _ = cloud_view(Xr, Zr, t + srf, -dy, Hc, mips, texel, F, water)
    fres = 0.02 + 0.98 * (1 - np.clip(sg, 0, 1)) ** 5
    shore_dark = smoothstep(-14.0, -1.0, dsd)
    wcol = hexlin('#041A17') * 0.30 + rcol * hexlin('#CFE6E6') * (fres * (0.9 + 0.25 * rip) * (1 - 0.35 * shore_dark))[..., None]
    wcol += hexlin('#9FB7E8') * (0.02 * spot)[..., None]
    shn = opts.get('sheen', 0.0)
    if shn > 0:   # open water between leaf clusters catches a moonlit sheen
        f1p = _ts('lf1', Px, Pz, 140.0, 256, 3.4, 51, 2); f2p = _ts('lf2', Px, Pz, 90.0, 256, 3.2, 52, 3)
        openw = 1 - smoothstep(-0.35, 0.65, f1p) * (1 - 0.9 * np.clip(1 - np.abs(f2p) / 0.22, 0, 1) ** 2)
        gl = _ts('wgl', Px, Pz, 12.0, 256, 2.8, 43, 6)
        wcol += hexlin('#8FA6D6') * (shn * openw ** 2.5 * (0.65 + 0.35 * np.tanh(1.2 * gl)) * (1 + 1.5 * spot_soft)
                                     * smoothstep(-0.5, -4.0, dsd) * water)[..., None]
    gcol = np.where(water[..., None], wcol, lcol)
    # ---- sky / cloud base (rays that miss the ground)
    sky = ~hit
    up = sky & (dy > 0.0)
    if up.any():
        tc = np.where(up, np.minimum((CEIL_Y - o[1]) / np.maximum(dy, 1e-5), 20000), 0)
        Xc, Zc = o[0] + dx * tc, o[2] + dz * tc
        ccol, sky_in = cloud_view(Xc, Zc, tc, dy, Hc, mips, texel, F, up)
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
    info = dict(cam=cam, t=t, hit=hit, water=water, land=land, P=P, dsd=dsd, spot=spot, spot_soft=spot_soft,
                Db=Db, a_g=a_g, beam_q=beam_q, fp=fp)
    # ---- lotus leaves
    if opts.get('leaves', True):
        gcol = add_leaves(gcol, cam, sc, info)
    # ---- low mist over the pond: glows with the pond's own light
    mist_d = smoothstep(40.0, -10.0, dsd) * hit
    mn = 0.55 + 0.45 * np.tanh(_ts('mn', Px, Pz, 170.0, 128, 3.4, 31, 1) * 1.3)
    path = np.minimum(6.0 / np.maximum(-dy, 0.03), 80.0)
    mist = mist_d * mn * path
    mI = opts.get('mist', 0.0016)
    gcol += hexlin('#A9DCEB') * (mI * mist * (1 + 3.0 * spot_soft))[..., None]
    info['mist'] = mist
    # ---- aerial perspective
    fa = np.where(hit, fog_amt(t, o[1], P[..., 1]), 1.0)
    gcol = gcol * (1 - fa[..., None]) + fog_col(dy) * fa[..., None]
    hdr = np.where(hit[..., None], gcol, hdr)
    info['fa'] = fa
    return hdr, info

def add_leaves(gcol, cam, sc, info):
    H, W = gcol.shape[:2]; F = cam.F; o = cam.pos
    water = info['water']
    rng = np.random.default_rng(12)
    nL = 70000
    th = rng.uniform(-PHI, PHI, nL); rr = rng.uniform(RC - WMAX * 0.5, RC + WMAX * 0.5, nL)
    LX, LZ = to_world(rr * np.cos(th), rr * np.sin(th))
    dL = pond_sd(LX, LZ)
    f1 = _ts('lf1', LX, LZ, 140.0, 256, 3.4, 51, 2); f2 = _ts('lf2', LX, LZ, 90.0, 256, 3.2, 52, 3)
    blobs = smoothstep(-0.35, 0.65, f1)
    chan = np.clip(1 - np.abs(f2) / 0.22, 0, 1) ** 2
    dT = np.hypot(LX - T_W[0], LZ - T_W[2])
    dens = np.clip(np.maximum(blobs * (1 - 0.9 * chan), smoothstep(26, 8, dT)), 0, 1)
    dens *= smoothstep(-1.0, -7.0, dL)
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
    qLv, _, _ = info['beam_q'](PL[ok])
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
    info['leaves'] = dict(px=px_, py=py_, LX=LX, LZ=LZ, lit=litL, rpx=rpx, dT=dT, dist=dist)
    info['leafcov'] = cv_
    return gcol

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

# ---------------------------------------------------------------- pond life (entities, relations, dew, buds, fireflies, reeds, campfire)
def hash01(x, z, k=0.0):
    v = np.sin(x * 12.9898 + z * 78.233 + k * 37.719) * 43758.5453
    return v - np.floor(v)

def vis_test(info, px, py, dist, tol=0.03):
    H, W = info['t'].shape
    inside = (px >= 0) & (px < W - 1) & (py >= 0) & (py < H - 1)
    ix = np.clip(px.astype(int), 0, W - 1); iy = np.clip(py.astype(int), 0, H - 1)
    return inside & info['hit'][iy, ix] & (info['t'][iy, ix] > dist * (1 - tol))

def seg_layer(H, W, P0, P1, amps, cols):
    """splat anti-aliased-ish segments (screen space) -> HxWx3 layer"""
    pts, wts = [], []
    for p0, p1, a, c in zip(P0, P1, amps, cols):
        L = float(np.hypot(*(p1 - p0)))
        n = max(2, int(L / 0.6))
        t = np.linspace(0, 1, n)
        pts.append(p0[None] * (1 - t[:, None]) + p1[None] * t[:, None])
        wts.append(np.repeat((np.asarray(c) * a * 0.6)[None], n, 0))
    if not pts: return np.zeros((H, W, 3), np.float32)
    P = np.vstack(pts); Wt = np.vstack(wts).astype(np.float32)
    return splat(H, W, P[:, 0], P[:, 1], Wt)

def add_pond_life(hdr, cam, sc, info, mode):
    H, W = hdr.shape[:2]; F = cam.F; o = cam.pos
    Lv = info['leaves']; fa = info['fa']
    px, py, LX, LZ, lit, rpx, dT, dist = (Lv[k] for k in ('px', 'py', 'LX', 'LZ', 'lit', 'rpx', 'dT', 'dist'))
    vis = vis_test(info, px, py, dist)
    h1, h2, h3 = hash01(LX, LZ, 1), hash01(LX, LZ, 2), hash01(LX, LZ, 3)
    att = (1 - fa[np.clip(py.astype(int), 0, H - 1), np.clip(px.astype(int), 0, W - 1)])
    # ---- dew glints: the star map's dust
    gm = vis & (h1 < (0.05 + 0.45 * lit if mode == 'A' else 0.035 + 0.08 * lit))
    I = ((h2 ** 3) * 0.9 + 0.05) * (1 + (5 if mode == 'A' else 2.2) * lit) * att
    colr = np.where((h3 < 0.18)[:, None], hexlin('#9FEFFF')[None], np.where((h3 > 0.95)[:, None], hexlin('#FFD9A0')[None], hexlin('#E6EEFF')[None]))
    g = splat(H, W, px[gm], py[gm] - rpx[gm] * 0.15, (colr[gm] * I[gm, None]).astype(np.float32))
    hdr += cv2.GaussianBlur(g, (0, 0), 0.5 * max(sc, 0.5) + 0.2) * (0.8 if mode == 'A' else 1.0)
    # ---- entity nodes (every ~9th leaf carries a light)
    ent = vis & (hash01(LX, LZ, 4) < 0.11)
    near = np.clip(1.0 - dT / 260.0, 0, 1)
    In = (0.30 + 0.70 * hash01(LX, LZ, 5)) * (0.35 + 0.65 * near) * (1 + (3.0 if mode == 'A' else 1.4) * lit) * att
    gold = hash01(LX, LZ, 6) < 0.06
    ncol = np.where(gold[:, None], hexlin('#FFD27A')[None], np.where((hash01(LX, LZ, 7) < 0.4)[:, None], hexlin('#7FE3FF')[None], hexlin('#C9F6FF')[None]))
    amp_core = 0.6 if mode == 'A' else 0.55
    lay = splat(H, W, px[ent], py[ent], (ncol[ent] * In[ent, None]).astype(np.float32))
    hdr += cv2.GaussianBlur(lay, (0, 0), 0.6 * sc + 0.35) * amp_core * 2.0 + cv2.GaussianBlur(lay, (0, 0), 3.5 * sc + 1.0) * 0.9 + cv2.GaussianBlur(lay, (0, 0), 14 * sc + 2) * 0.6
    # ---- relation threads near the target (hop-based)
    idx = np.where(ent & (dT < (90 if mode == 'B' else 70)))[0]
    if len(idx) > 3:
        NX = np.stack([LX[idx], LZ[idx]], 1); NP = np.stack([px[idx], py[idx]], 1)
        i0 = int(np.argmin(dT[idx]))
        from collections import deque
        Dm = np.hypot(NX[:, None, 0] - NX[None, :, 0], NX[:, None, 1] - NX[None, :, 1]); np.fill_diagonal(Dm, 1e9)
        edges = set()
        for i in range(len(idx)):
            for j in np.argsort(Dm[i])[: (5 if i == i0 else 2)]:
                if Dm[i, j] < (16 if i == i0 else 11): edges.add((min(i, j), max(i, j)))
        adj = {i: [] for i in range(len(idx))}
        for (i, j) in edges: adj[i].append(j); adj[j].append(i)
        hop = np.full(len(idx), 99); hop[i0] = 0; dq = deque([i0])
        while dq:
            i = dq.popleft()
            for j in adj[i]:
                if hop[j] > hop[i] + 1: hop[j] = hop[i] + 1; dq.append(j)
        P0, P1, A_, C_ = [], [], [], []
        for (i, j) in edges:
            hm = min(hop[i], hop[j])
            if hm > 5: continue
            a = [0.60, 0.32, 0.17, 0.09, 0.05, 0.03][hm]
            fall = math.exp(-0.5 * float(dT[idx[i]] + dT[idx[j]]) / 50.0)
            P0.append(NP[i]); P1.append(NP[j]); A_.append(a * fall * (1.0 if mode == 'B' else 0.6)); C_.append(hexlin('#7FE3FF'))
        lay = seg_layer(H, W, P0, P1, A_, C_)
        hdr += cv2.GaussianBlur(lay, (0, 0), 0.45 * sc + 0.3) * 1.1 + cv2.GaussianBlur(lay, (0, 0), 3 * sc + 0.5) * 0.5
        info['graph'] = dict(NP=NP, hop=hop, i0=i0, idx=idx)
    # ---- pink buds near the target
    bud = vis & (hash01(LX, LZ, 8) < 0.012 + 0.05 * smoothstep(60, 10, dT))
    lay = splat(H, W, px[bud], py[bud] - rpx[bud] * 0.3, (np.repeat(hexlin('#FF9CC2')[None], bud.sum(), 0) * (0.5 + 0.5 * h2[bud, None]) * att[bud, None]).astype(np.float32))
    hdr += cv2.GaussianBlur(lay, (0, 0), 0.7 * sc + 0.4) * 1.6 + cv2.GaussianBlur(lay, (0, 0), 4 * sc + 1) * 0.5
    # ---- fireflies drifting over the water and the shore
    rng = np.random.default_rng(31)
    nf = 420
    th = rng.uniform(-PHI, PHI, nf); rr = RC + rng.normal(0, WMAX * 0.45, nf)
    fx, fz = to_world(rr * np.cos(th), rr * np.sin(th))
    fy = rng.uniform(0.8, 6.0, nf)
    FP = np.stack([fx, fy, fz], 1)
    qx, qy, qz = cam.project(FP)
    fd = np.linalg.norm(FP - o[None], axis=1)
    ok = (qz > 1) & vis_test(info, qx, qy, fd, tol=0.0) | ((qz > 1) & (qx > 0) & (qx < W) & (qy > 0) & (qy < H) & ~info['hit'][np.clip(qy.astype(int), 0, H - 1), np.clip(qx.astype(int), 0, W - 1)])
    for i in np.where(ok)[0]:
        s = float(np.clip(0.10 * F / fd[i], 0.35, 3.0))
        a = rng.uniform(0.15, 1.0) ** 2 * (0.9 if mode == 'B' else 0.6)
        add_gauss(hdr, qx[i], qy[i], s, hexlin('#FFD27A'), a)
        add_gauss(hdr, qx[i], qy[i], s * 5 + 1, hexlin('#FFB45C'), a * 0.04)

def add_reeds(hdr, cam, sc, info):
    """reed clumps along the shore (dark silhouettes, moonlit tips)"""
    H, W = hdr.shape[:2]; F = cam.F; o = cam.pos
    rng = np.random.default_rng(41)
    cen = []
    for side in (-1, 1):
        n = int(2 * PHI * RC / 4.5)
        th = np.linspace(-PHI * 0.97, PHI * 0.97, n) + rng.normal(0, 0.004, n)
        keep = rng.random(n) < 0.55 + 0.35 * np.abs(th) / PHI
        th = th[keep]
        r = RC + side * (pond_hw(th) + rng.uniform(-7.0, 1.5, len(th)))
        cen.append(np.stack(to_world(r * np.cos(th), r * np.sin(th)), 1))
    cen = np.vstack(cen)
    lay_dark = np.zeros((H, W), np.float32); lay_lit = np.zeros((H, W, 3), np.float32)
    lean = np.array([0.18, 0.0, 0.55])
    nd = 0
    for cx, cz in cen:
        k = rng.integers(5, 16)
        bx = cx + rng.normal(0, 0.55, k); bz = cz + rng.normal(0, 0.55, k)
        hgt = rng.uniform(1.4, 3.3, k)
        base = np.stack([bx, np.maximum(surf(bx, bz), 0.0), bz], 1)
        spr = 0.24 * hgt   # stems fan out from a tight clump
        tip = base + np.stack([0.08 * hgt + rng.normal(0, 1, k) * spr, hgt, 0.10 * hgt + rng.normal(0, 1, k) * spr], 1)
        b2 = cam.project(base); t2 = cam.project(tip)
        dist = np.linalg.norm(base - o[None], axis=1)
        vis = vis_test(info, b2[0], b2[1], dist, tol=0.06) & (b2[2] > 1)
        for i in np.where(vis)[0]:
            p0 = np.array([b2[0][i], b2[1][i]]); p1 = np.array([t2[0][i], t2[1][i]])
            L = float(np.hypot(*(p1 - p0)))
            if L < 1.2: continue
            nd += 1
            n = max(3, int(L / 0.5)); t = np.linspace(0, 1, n)
            P = p0[None] * (1 - t[:, None]) + p1[None] * t[:, None]
            wgt = (0.9 - 0.5 * t) * min(1.0, 0.05 * F / dist[i] + 0.25)
            ix = np.clip(P[:, 0].astype(int), 0, W - 1); iy = np.clip(P[:, 1].astype(int), 0, H - 1)
            np.maximum.at(lay_dark, (iy, ix), wgt.astype(np.float32))
            np.add.at(lay_lit, (iy, ix), (hexlin('#9FB4DC')[None] * (0.022 + 0.05 * t[:, None] ** 3 + 0.16 * smoothstep(0.78, 0.97, t)[:, None]) * wgt[:, None]).astype(np.float32))
    print('  reeds drawn', nd, 'of', len(cen))
    lay_dark = cv2.GaussianBlur(lay_dark, (0, 0), 0.45)
    hdr *= (1 - 0.6 * np.clip(lay_dark, 0, 1))[..., None]
    hdr += cv2.GaussianBlur(lay_lit, (0, 0), 0.5)

def campfire_pos():
    v = -75.0
    ur, Hb = big_ridge(np.array(v))
    x, z = to_world(np.array(float(ur) - 2.0), np.array(v))
    return np.array([float(x), float(surf(np.array([x]), np.array([z]))[0]) + 0.6, float(z)])

def add_campfire(hdr, cam, sc, info):
    H, W = hdr.shape[:2]
    C = campfire_pos()
    qx, qy, qz = cam.project(C[None])
    d = float(np.linalg.norm(C - cam.pos))
    if qz[0] < 1 or not (0 <= qx[0] < W and 0 <= qy[0] < H): return None
    ix, iy = int(qx[0]), int(qy[0])
    if info['t'][min(iy + 1, H - 1), ix] < d * 0.97 and info['hit'][min(iy + 1, H - 1), ix]: pass
    s = max(0.5, 1.6 * cam.F / d)
    add_gauss(hdr, qx[0], qy[0], s * 0.5 + 0.35, hexlin('#FFE2A8'), 1.1)
    add_gauss(hdr, qx[0], qy[0], s * 2.0 + 0.8, hexlin('#FF9A3C'), 0.10)
    add_gauss(hdr, qx[0], qy[0] + s, s * 8 + 2, hexlin('#FF7A2A'), 0.012)
    rng = np.random.default_rng(9)
    for k in range(8):
        add_gauss(hdr, qx[0] + rng.normal(0, s * 0.8), qy[0] - rng.uniform(0.5, 4.0) * s, 0.3 + 0.15 * sc, hexlin('#FFC46B'), rng.uniform(0.1, 0.4))
    return (float(qx[0]), float(qy[0]))

# ---------------------------------------------------------------- the kingfisher
def bird_A(hdr, sc, Tx, Ty, Hx, Hy):
    """F6a: just burst out of the cloud base (side view, wings raised), trail back to the hole"""
    from scipy_free import catmull
    from frames import glyph_trail
    H, W = hdr.shape[:2]
    rng = np.random.default_rng(66)
    # dust motes in the beam
    for i in range(int(260 * sc) + 40):
        t = rng.uniform(0.05, 0.95)
        x = Hx + (Tx - Hx) * t + rng.normal(0, 30 * sc * (0.6 + t)); y = Hy + (Ty - Hy) * t + rng.normal(0, 20 * sc)
        add_gauss(hdr, x, y, rng.uniform(0.5, 1.4) * sc + 0.3, hexlin('#DCE6FF'), rng.uniform(0.05, 0.45) ** 2)
    bx, by = 820 * sc, 405 * sc
    ang = math.degrees(math.atan2(Ty - by, Tx - bx)) - 8
    col, al, M, binfo = kingfisher(440 * sc, angle_deg=ang, wing='raised', ss=3 if sc < 1 else 2, wing_raise=-4)
    bw, bh = binfo['size']
    anchor = (np.array([0.45, 0.02]) @ M[:, :2].T + M[:, 2])
    ox, oy = int(bx - anchor[0]), int(by - anchor[1])
    tail = binfo['tail'] + (ox, oy); tip = binfo['tip'] + (ox, oy)
    def trail(p0, w0, bend=(0, 0), seed=1):
        P = catmull(np.array([p0, (p0 * 0.55 + np.array([Hx, Hy]) * 0.45) + np.array(bend) * sc, np.array([Hx + 30 * sc, Hy + 18 * sc])]), 260)
        tt = np.linspace(0, 1, len(P))
        widths = w0 * (1 - tt) ** 1.4 + 2 * sc
        m = stroke_path(H, W, P, widths)
        tex = cv2.resize(fbm_tile(256, 2.2, seed, kmin=4), (W, H))
        m = cv2.GaussianBlur(m, (0, 0), 3 * sc + 0.5) * np.clip(0.6 + 0.5 * tex, 0, 1)
        return m, P
    m1, P1 = trail(tail, 90 * sc, bend=(-60, 80), seed=91)
    m2, P2 = trail(tip, 26 * sc, bend=(30, -20), seed=92)
    vap = np.clip(m1 * 0.55 + m2 * 0.45, 0, 1)
    hdr += vap[..., None] * (hexlin('#C9D6FF') * 0.16) + cv2.GaussianBlur(vap, (0, 0), 14 * sc)[..., None] * hexlin('#9FB4F0') * 0.10
    for P, colr, amp, off_ in ((P1, '#7FE3FF', 0.9, -7), (P1, '#FFC46B', 0.75, 7)):
        Q = P + np.array([0, off_ * sc]) * np.linspace(1, 0.2, len(P))[:, None]
        tt = np.linspace(0, 1, len(Q))
        lay = splat(H, W, Q[:, 0], Q[:, 1], (hexlin(colr)[None] * ((1 - tt) ** 1.6 * amp * (0.35 + 0.65 * smoothstep(0.0, 0.08, tt)))[:, None]).astype(np.float32))
        hdr += cv2.GaussianBlur(lay, (0, 0), 1.2 * sc + 0.5) * 2.2 + cv2.GaussianBlur(lay, (0, 0), 6 * sc) * 3.5 + cv2.GaussianBlur(lay, (0, 0), 22 * sc) * 3.0
    glyph_trail(hdr, P1[: int(len(P1) * 0.5)], sc, seed=12, n=10)
    glow = cv2.GaussianBlur(al, (0, 0), 18 * sc)
    gl_full = np.zeros((H, W), np.float32)
    ya, yb = max(0, oy), min(H, oy + bh); xa, xb = max(0, ox), min(W, ox + bw)
    gl_full[ya:yb, xa:xb] = glow[ya - oy:yb - oy, xa - ox:xb - ox]
    hdr += gl_full[..., None] * hexlin('#7FE3FF') * 0.08
    dirv = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))])
    for k in range(7):
        c0 = np.array([bx, by]) - dirv * rng.uniform(60, 260) * sc + np.array([-dirv[1], dirv[0]]) * rng.normal(0, 70) * sc
        a, top, off = cloud_puff(W, H, c0[0], c0[1], rng.uniform(40, 90) * sc, rng.uniform(10, 22) * sc, 100 + k, sc, flat=0.1)
        comp_puff(hdr, a, top, off, hexlin('#C9D4F6'), hexlin('#5A6698'), amp=0.20, alpha=0.30)
    for k in range(26):
        p = np.array([bx, by]) + np.array([-dirv[1], dirv[0]]) * rng.normal(0, 150) * sc - dirv * rng.uniform(-100, 300) * sc
        q = p - dirv * rng.uniform(80, 260) * sc
        P = np.linspace(p, q, 60); tt = np.linspace(0, 1, 60)
        lay = splat(H, W, P[:, 0], P[:, 1], (hexlin('#DCE6FF')[None] * ((1 - tt) * 0.05)[:, None]).astype(np.float32))
        hdr += cv2.GaussianBlur(lay, (0, 0), 0.8 * sc + 0.3)
    sh = (int(round(4 * sc)) + 1, int(round(3 * sc)) + 1)
    alp = np.pad(al, 8)
    nb = np.roll(np.roll(alp, sh[0], 0), sh[1], 1)[8:-8, 8:-8]
    rim = cv2.GaussianBlur(np.clip(al - nb, 0, 1), (0, 0), 0.7 * sc + 0.3)
    colb = col * 0.82 + (hexlin('#E8F0FF') * 0.9)[None, None] * rim[..., None] * al[..., None]
    paste_rgba(hdr, colb, al, ox, oy)
    for k in range(3):
        c0 = np.array([bx, by]) - dirv * rng.uniform(-40, 140) * sc + np.array([-dirv[1], dirv[0]]) * rng.normal(0, 90) * sc
        a, top, off = cloud_puff(W, H, c0[0], c0[1], rng.uniform(50, 110) * sc, rng.uniform(8, 16) * sc, 120 + k, sc, flat=0.1)
        comp_puff(hdr, a, top, off, hexlin('#D5DEFA'), hexlin('#6370A2'), amp=0.22, alpha=0.22)
    return dict(bird=(bx, by), tip=tip, tail=tail)

def bird_B(hdr, sc, Tx, Ty):
    """F6b: seen from above-behind, wings half folded, diving at the spot"""
    from scipy_free import catmull
    from frames import glyph_trail
    H, W = hdr.shape[:2]
    rng = np.random.default_rng(67)
    bc = np.array([880 * sc, 430 * sc])
    dv = np.array([Tx, Ty]) - bc; dv /= np.linalg.norm(dv)
    ang = math.degrees(math.atan2(dv[1], dv[0]))
    S = 380 * sc
    col, al, M, inf = kingfisher_top(S, ang, spread=0.8, glow=1.0)
    hk, wk = al.shape
    bx0, by0 = int(round(bc[0] - inf['center'][0])), int(round(bc[1] - inf['center'][1]))
    pv = np.array([-dv[1], dv[0]])
    tail = bc - dv * 0.40 * S
    # trail: comes from behind/above the camera, so it widens toward the frame edge
    P = catmull(np.array([tail, tail - dv * 260 * sc + pv * 40 * sc, tail - dv * 620 * sc + pv * 150 * sc, tail - dv * 1100 * sc + pv * 330 * sc]), 300)
    tt = np.linspace(0, 1, len(P))
    widths = 8 * sc + 110 * sc * tt ** 1.3
    m = stroke_path(H, W, P, widths)
    tex = cv2.resize(fbm_tile(256, 2.2, 93, kmin=4), (W, H))
    m = cv2.GaussianBlur(m, (0, 0), 6 * sc + 0.5) * np.clip(0.55 + 0.5 * tex, 0, 1) * 0.5
    hdr += m[..., None] * (hexlin('#C9D6FF') * 0.10) + cv2.GaussianBlur(m, (0, 0), 22 * sc)[..., None] * hexlin('#9FB4F0') * 0.06
    for colr, amp, off_ in (('#7FE3FF', 0.45, -1), ('#FFC46B', 0.36, 1)):
        Q = P + pv[None] * (off_ * (8 * sc + 45 * sc * tt))[:, None]
        lay = splat(H, W, Q[:, 0], Q[:, 1], (hexlin(colr)[None] * (amp * (1 - tt) ** 1.2 * (0.35 + 0.65 * smoothstep(0.0, 0.05, tt)))[:, None]).astype(np.float32))
        hdr += cv2.GaussianBlur(lay, (0, 0), 1.4 * sc + 0.5) * 1.6 + cv2.GaussianBlur(lay, (0, 0), 7 * sc) * 2.2 + cv2.GaussianBlur(lay, (0, 0), 26 * sc) * 1.6
    glyph_trail(hdr, P[: int(len(P) * 0.5)], sc, seed=14, n=8)
    # zoom streaks converging on the spot (the dive)
    for k in range(40):
        a = rng.uniform(0, 2 * math.pi); r0 = rng.uniform(260, 900) * sc
        p = np.array([Tx, Ty]) + r0 * np.array([math.cos(a), math.sin(a)])
        q = p + (p - np.array([Tx, Ty])) * rng.uniform(0.12, 0.3)
        Pq = np.linspace(p, q, 50); t2 = np.linspace(0, 1, 50)
        lay = splat(H, W, Pq[:, 0], Pq[:, 1], (hexlin('#DCE6FF')[None] * (t2 * (1 - t2) * 4 * 0.03)[:, None]).astype(np.float32))
        hdr += cv2.GaussianBlur(lay, (0, 0), 0.8 * sc + 0.3)
    # sparks shed from the wings
    for k in range(26):
        p = bc + pv * rng.normal(0, 0.35) * S - dv * rng.uniform(0.2, 1.4) * S
        add_gauss(hdr, p[0], p[1], rng.uniform(0.5, 1.3) * sc + 0.3, hexlin('#FFD49A' if rng.random() < 0.5 else '#9FEFFF'), rng.uniform(0.2, 0.9))
    halo = cv2.GaussianBlur(al, (0, 0), 10 * sc + 1)
    add_mask_hdr(hdr, halo, bx0, by0, hexlin('#7FE3FF'), 0.10)
    paste_rgba(hdr, col * 0.95, al, bx0, by0)
    return dict(bird=tuple(bc), dv=dv, S=S)

# ---------------------------------------------------------------- annotation
def annotate(disp, which, sc, pts):
    img, dr = overlay_img(disp.shape[1], disp.shape[0])
    f22 = font(SANS_R, 22 * sc)
    def co(p, q, text, anchor='lm', extra=None):
        """lm labels sit right of their target, rm labels left of it; 2nd line goes on the side away from the target"""
        lines = [text] + ([extra] if extra else [])
        below = p[1] > q[1]
        ys = [q[1] - 31 * sc * (len(lines) - 1 - i) for i in range(len(lines))] if below else [q[1] + 31 * sc * i for i in range(len(lines))]
        callout(dr, p, (q[0], ys[0]) if False else q, '', scale=sc, anchor=anchor)
        off = 8 * sc if anchor[0] == 'l' else -8 * sc
        for t_, y_ in zip(lines, ys):
            dr.text((q[0] + off, y_), t_, font=f22, fill=(255, 255, 255, 200), anchor=anchor)
    S = lambda x, y: (x * sc, y * sc)
    Tx, Ty = pts['T']; bx, by = pts['bird']; Hx, Hy = pts['H']
    if which == 'A':
        fx, fy = pts.get('fire') or (Tx + 60 * sc, Ty - 140 * sc)
        bp = (Hx + 0.30 * (Tx - Hx), Hy + 0.30 * (Ty - Hy))
        co(bp, (bp[0] - 90 * sc, bp[1] + 100 * sc), '云洞漏下的月光柱，指着目的地', anchor='rm')
        co((bx + 60 * sc, by - 60 * sc), (bx + 330 * sc, by - 175 * sc), '翠鸟：背羽实体青 · 腹羽切片琥珀')
        co((fx, fy), (fx + 110 * sc, fy - 90 * sc), '远处沙脊上一点篝火 = 开场的营地')
        cx, cy = pts['crescent']
        co((cx, cy), (cx - 100 * sc, cy + 100 * sc), '刚出云：镜头微俯 −8°，还看不到叶子，', anchor='rm', extra='荷塘只是一弯光')
        dp = pts['dune']
        co(dp, (dp[0] + 70 * sc, dp[1] - 45 * sc), '沙丘把荷塘围起来：有边界、有尺度', extra='（沙 = 第一章的原文）')
        disp = over(disp, img)
        disp = subtitle(disp, '切片化作翠鸟，扑向它提到的实体', scale=sc)
        disp = tag(disp, 'F6a · 0:30', '出云平视 —— 沙海里的一弯月牙泉', scale=sc)
    else:
        co(S(1500, 22), S(1290, 110), '镜头跟着鸟低头，约 −35° 时地平线出画', anchor='rm')
        sp = pts['shore']
        co(sp, (sp[0] - 100 * sc, sp[1] - 120 * sc), '看得到的水都在月牙泉以内，', anchor='rm', extra='岸和沙丘留在画面边上当画框')
        cp = pts['const']
        co(cp, (cp[0] + 90 * sc, cp[1] + 110 * sc), '高处看像星图：亮点 = 实体叶，细线 = 关系')
        co((Tx + 40 * sc, Ty + 25 * sc), (Tx + 150 * sc, Ty + 150 * sc), '月光光斑一直在画面中下部，当视线的落点')
        hp = pts['chan']
        co(hp, (hp[0] - 40 * sc, hp[1] - 200 * sc), '叶子按群成簇，簇间留出倒映月光的水道；', anchor='rm', extra='岸边变稀，长芦苇')
        disp = over(disp, img)
        disp = subtitle(disp, '切片化作翠鸟，扑向它提到的实体', scale=sc)
        disp = tag(disp, 'F6b · 0:33', '低头俯冲 —— 地平线出画，月牙泉占满画面', scale=sc)
    return disp

def cams(sc):
    W, H = int(1920 * sc), int(1080 * sc)
    pa = [float(v) for v in os.environ.get('CA', '-110,200,385').split(',')]
    ta = [float(v) for v in os.environ.get('TA', '1180,800').split(',')]
    camA = aim(pa, T_W, ta[0] * sc, ta[1] * sc, vfov=70, W=W, H=H, roll=-3.0)
    r = camA.ray(np.array(420.0 * sc), np.array(185.0 * sc)); Hc = camA.pos + r * ((CEIL_Y - camA.pos[1]) / r[1])
    pb = [float(v) for v in os.environ.get('CB', '-6,55,52').split(',')]
    tb = [float(v) for v in os.environ.get('TB', '1000,700').split(',')]
    camB = aim(pb, T_W, tb[0] * sc, tb[1] * sc, vfov=70, W=W, H=H)
    return camA, camB, Hc

def find_pts(which, cam, sc, info, binfo):
    H, W = info['t'].shape
    T2 = cam.project(T_W[None]); pts = dict(T=(float(T2[0][0]), float(T2[1][0])), bird=binfo['bird'] if binfo else (0, 0), H=(420 * sc, 185 * sc), fire=info.get('fire'))
    if which == 'A':
        th = math.radians(36.0)
        cx, cz = to_world(np.array(RC * math.cos(th)), np.array(RC * math.sin(th)))
        q = cam.project(np.array([[float(cx), 0.0, float(cz)]])); pts['crescent'] = (float(q[0][0]), float(q[1][0]))
        pts['dune'] = (1450 * sc, 905 * sc)
    else:
        best = None
        for thd in np.linspace(-10, -50, 81):
            th = math.radians(thd); r = RC - float(pond_hw(np.array(th), False)) - 8
            cx, cz = to_world(np.array(r * math.cos(th)), np.array(r * math.sin(th)))
            q = cam.project(np.array([[float(cx), 0.8, float(cz)]]))
            x, y = float(q[0][0]), float(q[1][0])
            if x > 1480 * sc and 0 < y < H: best = (x, y); break
        pts['shore'] = best or (400 * sc, 420 * sc)
        g = info.get('graph')
        if g is not None:
            NP, hop = g['NP'], g['hop']
            c = [i for i in range(len(NP)) if hop[i] in (2, 3, 4, 5) and 220 * sc < NP[i][0] < 520 * sc and 640 * sc < NP[i][1] < 800 * sc]
            pts['const'] = tuple(NP[c[0]]) if c else (330 * sc, 740 * sc)
        else:
            pts['const'] = (330 * sc, 740 * sc)
        cov = cv2.GaussianBlur(info['leafcov'], (0, 0), 6 * sc + 1) + (~info['water']) * 5.0
        y0, y1, x0, x1 = int(640 * sc), int(860 * sc), int(1600 * sc), int(1850 * sc)
        sub = cov[y0:y1, x0:x1]
        iy, ix = np.unravel_index(np.argmin(sub), sub.shape)
        pts['chan'] = (float(x0 + ix), float(y0 + iy))
    return pts

if __name__ == '__main__':
    which = sys.argv[1]; sc = float(sys.argv[2]) if len(sys.argv) > 2 else 0.35
    t0 = time.time()
    camA, camB, Hc = cams(sc)
    if which in ('A', 'B', 'PA', 'PB'):
        cam = camA if which[-1] == 'A' else camB
        print('pitch %.1f' % math.degrees(math.asin(cam.f[1])), 'Hc', Hc.round(1))
        probe = which.startswith('P')
        hdr, info = render_world(cam, sc, Hc, dict(leaves=not probe, shadow=os.environ.get('SH', '1') == '1', sheen=float(os.environ.get('SHEEN', '0.030')) if which[-1] == 'B' else 0.0))
        print('world %.1fs' % (time.time() - t0))
        binfo = None
        if not probe:
            add_pond_life(hdr, cam, sc, info, which[-1])
            if which[-1] == 'B': add_reeds(hdr, cam, sc, info)
            else: info['fire'] = add_campfire(hdr, cam, sc, info)
        beam_volume(hdr, cam, Hc, info, sc, amp=0.4)
        T2 = cam.project(T_W[None]); Tx, Ty = float(T2[0][0]), float(T2[1][0])
        if not probe and os.environ.get('BIRD', '1') == '1':
            binfo = bird_A(hdr, sc, Tx, Ty, 420 * sc, 185 * sc) if which[-1] == 'A' else bird_B(hdr, sc, Tx, Ty)
        disp = finish(bloom(hdr, 0.8), bg_top='#07061A', bg_bot='#0A1418', vignette=0.3, seed=6)
        save(disp, 'out/F6%s_raw.png' % which.lower())
        if not probe and binfo:
            pts = find_pts(which[-1], cam, sc, info, binfo)
            print(pts)
            dl = annotate(disp, which[-1], sc, pts)
            if sc >= 0.99:
                Image.fromarray(to_u8(dl)).save('out/old/ch2_F6%s_v1.jpg' % which[-1].lower(), quality=92)
            save(dl, 'out/F6%s_lab.png' % which.lower())
    print('done %.1fs' % (time.time() - t0))
