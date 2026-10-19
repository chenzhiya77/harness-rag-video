import sys, time, math, numpy as np, cv2
from PIL import Image, ImageDraw
from core import *
from clouds import fbm_tile
from bird import kingfisher

def overlay_img(W, H):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0)); return img, ImageDraw.Draw(img)

def add_mask_hdr(hdr, mask, x, y, col, amp=1.0):
    h, w = mask.shape[:2]; H, W = hdr.shape[:2]
    x0, y0 = int(x), int(y)
    xa, ya = max(0, x0), max(0, y0); xb, yb = min(W, x0 + w), min(H, y0 + h)
    if xa >= xb or ya >= yb: return
    hdr[ya:yb, xa:xb] += mask[ya - y0:yb - y0, xa - x0:xb - x0, None] * np.asarray(col, np.float32) * amp

def paste_rgba(hdr, col, al, x0, y0, emis=1.0):
    """composite premultiplied (col, al) at integer offset"""
    h, w = al.shape; H, W = hdr.shape[:2]
    xa, ya = max(0, x0), max(0, y0); xb, yb = min(W, x0 + w), min(H, y0 + h)
    if xa >= xb or ya >= yb: return
    a = al[ya - y0:yb - y0, xa - x0:xb - x0, None]
    hdr[ya:yb, xa:xb] = hdr[ya:yb, xa:xb] * (1 - a) + col[ya - y0:yb - y0, xa - x0:xb - x0] * emis

def wrap_blur(img, sig):
    p = int(sig * 3.5) + 2
    q = np.pad(img, ((p, p), (p, p)), mode='wrap')
    return cv2.GaussianBlur(q, (0, 0), sig)[p:-p, p:-p]

def remap_wrap(tex, u, v):
    N0, N1 = tex.shape[:2]
    shp = u.shape; n = u.size
    C = 4096; R = (n + C - 1) // C; pad = R * C - n
    uu = np.pad(np.mod(u, N1).astype(np.float32).ravel(), (0, pad)).reshape(R, C)
    vv = np.pad(np.mod(v, N0).astype(np.float32).ravel(), (0, pad)).reshape(R, C)
    out = cv2.remap(tex, uu, vv, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    return out.ravel()[:n].reshape(shp)

def mip_sample(mips, u, v, lod):
    """trilinear-ish sampling: mips[k] blurred by 2^k texels (same res)"""
    lod = np.clip(lod, 0, len(mips) - 1.001)
    l0 = np.floor(lod).astype(np.int32); f = (lod - l0).astype(np.float32)
    out = np.zeros(u.shape, np.float32)
    for k in range(len(mips)):
        for kk, w in ((k, None),):
            pass
        sel0 = l0 == k; sel1 = (l0 + 1) == k
        sel = sel0 | sel1
        if not sel.any(): continue
        w = np.where(sel0, 1 - f, f)[sel]
        out[sel] += w * remap_wrap(mips[k], u[sel], v[sel])
    return out

# ---------------------------------------------------------------- F6 world
CEIL = 64.0
def make_lumps(N=1024, Lw=192.0, seed=4, cache='/data/ch2_concept/lumps.npz'):
    import os
    if os.path.exists(cache):
        z = np.load(cache); return [z['m%d' % k] for k in range(int(z['n']))], float(z['texel'])
    rng = np.random.default_rng(seed)
    texel = Lw / N
    B = np.zeros((N, N), np.float32)
    cell = 6.5; nc = int(round(Lw / cell)); cell = Lw / nc
    for i in range(nc):
        for j in range(nc):
            cx = (i + rng.uniform(0.2, 0.8)) * cell; cz = (j + rng.uniform(0.2, 0.8)) * cell
            r = rng.uniform(3.0, 5.6)
            R = int(r / texel) + 2
            ix, iz = int(cx / texel), int(cz / texel)
            X, Z = np.meshgrid(np.arange(ix - R, ix + R + 1), np.arange(iz - R, iz + R + 1))
            dx = (X + 0.5) * texel - cx; dz = (Z + 0.5) * texel - cz
            q = np.clip(1 - (dx * dx + dz * dz) / (r * r), 0, 1)
            val = (q ** 0.55) * rng.uniform(0.75, 1.0)
            B[Z % N, X % N] = np.maximum(B[Z % N, X % N], val)
    det = fbm_tile(N, 3.0, seed + 1, kmin=6)
    B = B + 0.10 * det
    B = wrap_blur(B, 1.2)
    mips = [B] + [wrap_blur(B, 2.0 ** k) for k in range(1, 7)]
    np.savez(cache, n=len(mips), texel=texel, **{'m%d' % k: m for k, m in enumerate(mips)})
    return mips, texel

_BIG = {}
def ceil_shade(mips, texel, X, Z, fp, hole=None):
    if 'f' not in _BIG:
        big = fbm_tile(512, 3.6, 71, kmin=1.5)
        _BIG['f'] = [big] + [wrap_blur(big, 2.0 ** k) for k in range(1, 6)]
    lod = np.log2(np.maximum(fp / texel, 1.0)) + 1.0
    u, v = X / texel, Z / texel
    b = mip_sample(mips, u, v, lod)
    e = np.maximum(fp / texel, 1.0) * 1.5
    bx = mip_sample(mips, u + e, v, lod) - mip_sample(mips, u - e, v, lod)
    bz = mip_sample(mips, u, v + e, lod) - mip_sample(mips, u, v - e, lod)
    gx, gz = bx / (2 * e * texel), bz / (2 * e * texel)
    bt = 120.0 / 512  # metres per texel of big field
    lodb = np.log2(np.maximum(fp / bt, 1.0))
    g = mip_sample(_BIG['f'], X / bt, Z / bt, lodb)
    thick = 0.30 * np.clip(b, 0, 1.3) + 0.65 * smoothstep(-1.6, 1.8, g) + 0.08
    trans = np.exp(-2.4 * thick)
    side = np.clip(0.6 + 0.8 * (-gx * 0.8 + gz * 0.5), 0.2, 1.5)
    dark, mid, lite = hexlin('#11162E'), hexlin('#3D4A7E'), hexlin('#A3B2E4')
    t = (trans / 0.55)[..., None]
    col = dark * 0.5 + mid * np.clip(t, 0, 1) * 0.30 + lite * np.clip(t, 0, 1.6) ** 2.2 * 0.55
    col = col * side[..., None]
    return col.astype(np.float32), b

def hole_radius(th, r0=12.0, seed=8):
    rng = np.random.default_rng(seed)
    r = np.ones_like(th)
    for k, a in ((2, 0.12), (3, 0.10), (5, 0.07), (7, 0.05), (11, 0.04), (17, 0.03), (29, 0.02), (47, 0.012)):
        r = r + a * np.sin(k * th + rng.uniform(0, 6.28))
    return r0 * r

def f6_world(sc, G=None):
    W, H = int(1920 * sc), int(1080 * sc)
    camY = 40.0
    pitch, vfov, roll = -6.0, 74.0, -3.0
    fwd = (0.0, math.sin(math.radians(pitch)), -math.cos(math.radians(pitch)))
    cam = Cam((0, camY, 0), fwd=fwd, vfov=vfov, W=W, H=H, roll=roll)
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    d = cam.ray(xs + 0.5, ys + 0.5).astype(np.float32)
    dx, dy, dz = d[..., 0], d[..., 1], d[..., 2]
    F = cam.F
    mips, texel = make_lumps()
    hdr = np.zeros((H, W, 3), np.float32)
    up = dy >= 0; dn = dy < 0
    fogc = hexlin('#3E4C7A') * 0.20 + hexlin('#8C9AD0') * 0.06
    # ---- hole + beam geometry
    Hsx, Hsy = 420 * sc, 185 * sc
    rH = cam.ray(np.array(Hsx), np.array(Hsy))
    Hc = cam.pos + rH * ((CEIL - camY) / rH[1])
    Tsx, Tsy = 1250 * sc, 800 * sc
    rT = cam.ray(np.array(Tsx), np.array(Tsy))
    T = cam.pos + rT * (camY / -rT[1])
    D = norm(T - Hc)
    a_g = np.linalg.norm(T - Hc)
    print('T', T, 'D', D, 'beam len', a_g)
    # ---- ceiling
    tc = np.where(up, np.minimum((CEIL - camY) / np.maximum(dy, 1e-5), 6000), 0)
    Xc, Zc = dx * tc, dz * tc
    fpc = tc / F / np.maximum(dy, 0.05) ** 0.75
    ccol, cb = ceil_shade(mips, texel, Xc, Zc, fpc)
    # hole
    hx, hz = Xc - Hc[0], Zc - Hc[2]
    th = np.arctan2(hz, hx); rr = np.hypot(hx, hz)
    rh = hole_radius(th)
    rim = up & (rr >= rh)
    rimg = np.exp(-np.maximum(rr - rh, 0) / 3.5) * rim
    ccol = ccol + (hexlin('#DCE6FF') * 1.6)[None, None] * (rimg ** 2.0)[..., None] + hexlin('#9AAAE0') * (0.30 * np.exp(-np.maximum(rr - rh, 0) / 12) * rim)[..., None]
    # art-directed skylight: sky inside, moonlit inner wall as a bright band along the far edge
    farside = np.clip(-hz / np.maximum(rr, 1e-3), -1, 1)
    edgen = remap_wrap(fbm_tile(256, 2.4, 35, kmin=4), Xc * 1.6, Zc * 1.6)
    edgen2 = remap_wrap(fbm_tile(256, 2.0, 36, kmin=8), Xc * 3.0, Zc * 3.0)
    sd = rh - rr + 1.4 * np.tanh(edgen) + 0.5 * np.tanh(edgen2)       # metres inside the opening
    eb = smoothstep(-0.8, 1.2, sd) * up
    wband_w = 1.6 + 8.5 * smoothstep(-0.3, 0.9, farside)
    wband = np.exp(-np.maximum(sd, 0) / wband_w) * smoothstep(-0.4, 0.4, sd + 0.4)
    wtx = remap_wrap(fbm_tile(256, 3.0, 31, kmin=2), Xc * 2.5, Zc * 2.5)
    wallc = hexlin('#E3EBFF')[None, None] * ((0.7 + 0.9 * smoothstep(-0.2, 0.9, farside)) * (0.7 + 0.3 * np.tanh(wtx)))[..., None] * 1.3
    skyc = hexlin('#22307A')[None, None] * 0.55 + hexlin('#5868B0') * (0.12 * np.exp(-np.maximum(sd, 0) / 6.0) * (0.4 + 0.6 * smoothstep(-0.2, 0.9, farside)))[..., None]
    hole_c = skyc * (1 - wband[..., None]) + wallc * wband[..., None]
    ccol = ccol * (1 - eb[..., None]) + hole_c * eb[..., None]
    sky_in = up & (sd > 1.5 + 2.5 * smoothstep(-0.2, 0.9, farside))
    fgc = 1 - np.exp(-tc / 380.0)
    ccol = ccol * (1 - fgc[..., None]) + fogc * fgc[..., None]
    hdr = np.where(up[..., None], ccol, hdr)
    # stars through the hole
    rng = np.random.default_rng(3)
    n = int(5200 * sc * sc) + 80
    sx_, sy_ = rng.uniform(0, W, n), rng.uniform(0, H, n)
    okk = sky_in[np.clip(sy_.astype(int), 0, H - 1), np.clip(sx_.astype(int), 0, W - 1)]
    for x_, y_ in zip(sx_[okk], sy_[okk]):
        add_gauss(hdr, x_, y_, 0.7 * sc + 0.35, hexlin('#E8ECFF'), rng.uniform(0.3, 1.2) ** 2 * 2.0)
    # ---- ground
    tg = np.where(dn, np.minimum(camY / np.maximum(-dy, 1e-5), 6000), 0)
    Xg, Zg = dx * tg, dz * tg
    sg = np.maximum(-dy, 1e-4)
    # reflection of the ceiling
    srf = CEIL / sg
    rip = cv2.resize(fbm_tile(512, 2.6, 41, kmin=4), (W, H))
    Xr, Zr = Xg + dx * srf + rip * 3.0, Zg + dz * srf + rip * 2.0
    fpr = (tg + srf) / F / np.sqrt(np.maximum(sg, 0.04))
    rcol, _ = ceil_shade(mips, texel, Xr, Zr, fpr)
    fres = 0.02 + 0.98 * (1 - np.clip(sg, 0, 1)) ** 5
    water = hexlin('#041A17') * 0.30 + (rcol * hexlin('#CFE6E6') * 0.95) * fres[..., None] * (0.85 + 0.3 * rip[..., None])
    # lotus density field (world, metres)
    f1 = fbm_tile(512, 3.4, 51, kmin=2); f2 = fbm_tile(512, 3.0, 52, kmin=3)
    f3 = fbm_tile(512, 3.2, 53, kmin=2)
    def dens_at(x, z):
        a = remap_wrap(f1, x / 1.6, z / 1.6); b = remap_wrap(f2, x / 1.1 + 100, z / 1.1)
        c = remap_wrap(f3, x / 0.35 + 50, z / 0.35)
        blobs = smoothstep(0.25, 0.95, a) * (0.75 + 0.25 * np.tanh(c))
        small = smoothstep(0.9, 1.6, c)
        ridges = np.clip(1 - np.abs(b), 0, 1) ** 14
        dT = np.hypot(x - T[0], z - T[2])
        dd = np.clip(np.maximum.reduce([blobs, small * 0.9, ridges * 0.85, smoothstep(22, 9, dT)]), 0, 1)
        return np.where(dd < 0.15, 0, dd)
    # explicit leaves (with distance thinning)
    rng = np.random.default_rng(12)
    def sample_ring(n, dmin, dmax, mode):
        if mode == 'area':
            dd = np.sqrt(rng.uniform(dmin ** 2, dmax ** 2, n))
        else:
            dd = np.exp(rng.uniform(math.log(dmin), math.log(dmax), n))
        az = rng.uniform(-1.0, 1.0, n)
        return dd * np.sin(az), -dd * np.cos(az), dd
    rho = 2.0; d0 = 140.0
    n1 = int(rho * 1.0 * (d0 ** 2 - 30 ** 2)); n2 = int(rho * 2.0 * d0 ** 2 * math.log(1400 / d0))
    x1, z1, dd1 = sample_ring(n1, 30, d0, 'area'); x2, z2, dd2 = sample_ring(n2, d0, 1400, 'log')
    LX = np.r_[x1, x2]; LZ = np.r_[z1, z2]; LD = np.r_[dd1, dd2]
    thin = np.where(LD > d0, (d0 / LD) ** 2, 1.0)
    acc = rng.random(len(LX)) < dens_at(LX, LZ)
    LX, LZ, LD, thin = LX[acc], LZ[acc], LD[acc], thin[acc]
    print('leaves', len(LX))
    lr = rng.uniform(0.28, 0.50, len(LX))
    P = np.stack([LX, np.zeros_like(LX), LZ], 1)
    px_, py_, pz_ = cam.project(P)
    ok = (pz_ > 1) & (px_ > -10) & (px_ < W + 10) & (py_ > -10) & (py_ < H + 10)
    px_, py_, pz_, lr, thin, LX, LZ = px_[ok], py_[ok], pz_[ok], lr[ok], thin[ok], LX[ok], LZ[ok]
    dist = np.sqrt(LX ** 2 + LZ ** 2 + camY ** 2)
    sing = camY / dist
    A_px = math.pi * lr ** 2 * sing * F * F / (dist * dist) / thin
    rpx = np.sqrt(A_px / math.pi)
    # beam footprint lighting on ground (distance to beam axis in the ground plane, along D)
    def beam_q(Px, Py, Pz):
        rel = np.stack([Px - Hc[0], Py - Hc[1], Pz - Hc[2]], -1)
        a = rel @ D
        perp = rel - a[..., None] * D
        rho_ = np.linalg.norm(perp, axis=-1)
        Rb = 8.5 + 3.5 * np.clip(a / a_g, 0, 1.2)
        return rho_ / Rb, a, perp
    qL, _, _ = beam_q(LX, np.zeros_like(LX), LZ)
    litL = smoothstep(1.15, 0.7, qL)
    vrng = rng.random(len(px_))
    lum = 0.55 + 0.45 * vrng
    cov = np.zeros((H, W), np.float32); lcol = np.zeros((H, W), np.float32); llit = np.zeros((H, W), np.float32)
    bins = [0, 0.8, 1.4, 2.2, 3.4, 5.0, 99]
    for b0, b1 in zip(bins[:-1], bins[1:]):
        m = (rpx >= b0) & (rpx < b1)
        if not m.any(): continue
        w = np.stack([A_px[m], A_px[m] * lum[m], A_px[m] * litL[m]], 1).astype(np.float32)
        lay = splat(H, W, px_[m], py_[m], w)
        rm = float(np.median(rpx[m])); smean = float(np.median(sing[m]))
        sxg = max(0.45, rm * 0.55); syg = max(0.45, rm * 0.55 * max(smean, 0.25))
        lay = cv2.GaussianBlur(lay, (0, 0), sigmaX=sxg, sigmaY=syg)
        cov += lay[..., 0]; lcol += lay[..., 1]; llit += lay[..., 2]
    cv_ = 1 - np.exp(-cov * 1.1)
    lum_px = lcol / np.maximum(cov, 1e-4); lit_px = llit / np.maximum(cov, 1e-4)
    leafc = hexlin('#24493F') * (0.025 + 0.035 * lum_px[..., None]) + hexlin('#8CC4A6') * (0.34 * lit_px[..., None])
    # far-field statistical coverage blend
    gcol = water * (1 - cv_[..., None]) + leafc * cv_[..., None]
    # beam spot on water
    qG, aG, _ = beam_q(Xg, np.zeros_like(Xg), Zg)
    spot = smoothstep(1.15, 0.55, qG) * dn
    gcol = gcol + hexlin('#9FB7E8') * (0.015 * spot)[..., None] * (1 - cv_[..., None]) + hexlin('#BFE8D4') * (0.05 * spot)[..., None] * cv_[..., None]
    fgg = 1 - np.exp(-tg / 520.0)
    gcol = gcol * (1 - fgg[..., None]) + fogc * fgg[..., None]
    kt = (0.55 * smoothstep(0.45 * H, 1.0 * H, ys))[..., None]
    gcol = gcol * (1 - kt) + gcol * hexlin('#A6E3D2')[None, None] * 1.25 * kt
    hdr = np.where(dn[..., None], gcol, hdr)
    # glints = dew pearls (star map)
    gm = rng.random(len(px_)) < (0.09 + 0.5 * litL) * np.clip(d0 / dist, 0.15, 1.0) ** 0.8
    I = (rng.random(len(px_)) ** 3) * 0.9 + 0.05
    I = I * (1 + 6 * litL) * np.exp(-dist / 900.0) * gm
    hue = rng.random(len(px_))
    gcolr = np.where((hue < 0.18)[:, None], hexlin('#9FEFFF')[None], np.where((hue > 0.94)[:, None], hexlin('#FFD9A0')[None], hexlin('#E6EEFF')[None]))
    gl = splat(H, W, px_, py_ - rpx * 0.15, (gcolr * I[:, None]).astype(np.float32))
    gl = cv2.GaussianBlur(gl, (0, 0), 0.55 * max(sc, 0.5) + 0.2)
    hdr += gl * 2.2
    leaves = dict(px=px_, py=py_, LX=LX, LZ=LZ, lit=litL, rpx=rpx)
    pk = np.where((litL > 0.6) & (rng.random(len(px_)) < 0.012))[0]
    for i in pk[:40]:
        add_gauss(hdr, px_[i], py_[i], 0.8 * sc + 0.35, hexlin('#FF9CC2'), 0.9)
    # ---- beam volume
    O = cam.pos
    rel0 = O - Hc
    tend = np.where(dn, tg, np.where(up, tc, 2000.0))
    K = 40
    Ib = np.zeros((H, W), np.float32)
    st = fbm_tile(256, 2.6, 61, kmin=2)
    e1 = norm(np.cross(D, [0, 1, 0])); e2 = np.cross(D, e1)
    jit = np.random.default_rng(1).random((H, W)).astype(np.float32)
    # interval where ray is within radius Rmax of the axis
    Rmax = 13.0
    dd_ = d - (d @ D)[..., None] * D
    oo = rel0 - (rel0 @ D) * D
    qa = (dd_ * dd_).sum(-1); qb = 2 * (dd_ * oo).sum(-1); qc = (oo * oo).sum() - Rmax ** 2
    disc = qb * qb - 4 * qa * qc
    ok = disc > 0
    sq = np.sqrt(np.maximum(disc, 0))
    t1 = np.clip((-qb - sq) / (2 * np.maximum(qa, 1e-6)), 0.3, None); t2 = np.minimum((-qb + sq) / (2 * np.maximum(qa, 1e-6)), tend)
    ok &= t2 > t1
    span = np.where(ok, t2 - t1, 0)
    for k in range(K):
        tt = t1 + span * ((k + jit) / K)
        Px = O[0] + dx * tt; Py = O[1] + dy * tt; Pz = O[2] + dz * tt
        q, a, perp = beam_q(Px, Py, Pz)
        u = (perp @ e1) / 1.6; v = (perp @ e2) / 1.6
        streak = remap_wrap(st, u * 2.2 + 50, v * 2.2 + 50)
        den = smoothstep(1.0, 0.78, q) * (a > 0) * (a < a_g) * (0.18 + 0.82 * smoothstep(-0.3, 1.5, streak) ** 1.4) * smoothstep(0.0, 4.0, a)
        den *= np.exp(-tt / 700.0) * (0.30 + 0.70 * np.exp(-np.maximum(a, 0) / 55)) * (1 - 0.6 * smoothstep(0.75, 1.0, a / a_g))
        Ib += den * (span / K)
    Ib *= ok
    hdr += hexlin('#C9D8FF')[None, None] * (Ib * 0.024)[..., None]
    np.save('/tmp/f6_hdr.npy', hdr)
    return hdr, cam, dict(T=(Tsx, Tsy), Hc=Hc, D=D, Hs=(Hsx, Hsy), Tw=T, leaves=leaves)

def cloud_puff(W, H, cx, cy, rx, ry, seed, sc, flat=0.35):
    """soft screen-space cloud: returns alpha, top-light factor (local box)"""
    x0, x1 = int(cx - rx * 1.4), int(cx + rx * 1.4); y0, y1 = int(cy - ry * 1.6), int(cy + ry * 1.3)
    w, h = x1 - x0, y1 - y0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = (xx + x0 - cx) / rx; v = (yy + y0 - cy) / ry
    n1 = cv2.resize(fbm_tile(256, 3.0, seed, kmin=2), (w, h)); n2 = cv2.resize(fbm_tile(256, 2.4, seed + 1, kmin=6), (w, h))
    base = 1 - (u * u + (v * (1 + flat * (v > 0))) ** 2)
    dens = base + 0.35 * n1 + 0.12 * n2
    a = smoothstep(0.0, 0.55, dens)
    top = smoothstep(0.6, -0.9, v + 0.25 * n1)
    return a, top, (x0, y0)

def comp_puff(hdr, a, top, off, lit_col, shade_col, amp=1.0, alpha=0.85):
    x0, y0 = off; h, w = a.shape; H, W = hdr.shape[:2]
    xa, ya = max(0, x0), max(0, y0); xb, yb = min(W, x0 + w), min(H, y0 + h)
    if xa >= xb or ya >= yb: return
    aa = a[ya - y0:yb - y0, xa - x0:xb - x0, None] * alpha
    tt = top[ya - y0:yb - y0, xa - x0:xb - x0, None]
    col = (shade_col * (1 - tt) + lit_col * tt) * amp
    hdr[ya:yb, xa:xb] = hdr[ya:yb, xa:xb] * (1 - aa) + col * aa

def stroke_path(H, W, pts, widths, ss=1):
    """soft polyline mask with varying width (px)"""
    m = np.zeros((H, W), np.float32)
    for i in range(len(pts) - 1):
        w = max(1, int(round(widths[i])))
        cv2.line(m, (int(pts[i][0] * 4), int(pts[i][1] * 4)), (int(pts[i + 1][0] * 4), int(pts[i + 1][1] * 4)), 1.0, w, cv2.LINE_AA, 2)
    return m

def f6(sc, G=None):
    from scipy_free import catmull
    hdr, cam, info = f6_world(sc)
    H, W = hdr.shape[:2]
    Tx, Ty = info['T']; Hx, Hy = info['Hs']
    rng = np.random.default_rng(66)
    # ---- residual cloud layers (parallax) + low mist
    for (cx, cy, rx, ry, seed, amp, al) in ((1600, 492, 360, 40, 81, 0.16, 0.42), (1230, 455, 170, 18, 83, 0.14, 0.35), (260, 520, 240, 22, 84, 0.12, 0.30)):
        a, top, off = cloud_puff(W, H, cx * sc, cy * sc, rx * sc, ry * sc, seed, sc)
        comp_puff(hdr, a, top, off, hexlin('#AEBBE6'), hexlin('#3A4878'), amp=amp, alpha=al)
    # dust motes in the beam + fireflies over the pond
    for i in range(int(260 * sc) + 40):
        t = rng.uniform(0.05, 0.95)
        x = Hx + (Tx - Hx) * t + rng.normal(0, 40 * sc * (0.6 + t)); y = Hy + (Ty - Hy) * t + rng.normal(0, 25 * sc)
        add_gauss(hdr, x, y, rng.uniform(0.5, 1.4) * sc + 0.3, hexlin('#DCE6FF'), rng.uniform(0.05, 0.5) ** 2)
    for (x, y, a_) in ((140, 930, 0.5), (420, 1010, 0.35), (1700, 960, 0.45), (1820, 760, 0.25), (95, 700, 0.2)):
        add_gauss(hdr, x * sc, y * sc, 1.6 * sc + 0.4, hexlin('#FFD27A'), a_)
        add_gauss(hdr, x * sc, y * sc, 9 * sc, hexlin('#FFB45C'), 0.03 * a_)
    # ---- latent star-map threads around the target leaf
    Lv = info['leaves']; Tw = info['Tw']
    dT = np.hypot(Lv['LX'] - Tw[0], Lv['LZ'] - Tw[2])
    cand = np.where((dT < 48) & (dT > 3) & (Lv['py'] < Ty + 150 * sc))[0]
    rng2 = np.random.default_rng(5); rng2.shuffle(cand)
    nodes = [(-1, Tw[0], Tw[2], Tx, Ty)]
    for i in cand:
        x, z = Lv['LX'][i], Lv['LZ'][i]
        if all(math.hypot(x - n[1], z - n[2]) > 6.5 for n in nodes):
            nodes.append((i, x, z, Lv['px'][i], Lv['py'][i]))
        if len(nodes) >= 34: break
    NX = np.array([[n[1], n[2]] for n in nodes]); NP = np.array([[n[3], n[4]] for n in nodes])
    Dm = np.hypot(NX[:, None, 0] - NX[None, :, 0], NX[:, None, 1] - NX[None, :, 1]); np.fill_diagonal(Dm, 1e9)
    edges = set()
    for i in range(len(nodes)):
        for j in np.argsort(Dm[i])[: (5 if i == 0 else 2)]:
            if Dm[i, j] < 22 and np.linalg.norm(NP[i] - NP[j]) < 230 * sc: edges.add((min(i, j), max(i, j)))
    hop = np.full(len(nodes), 9); hop[0] = 0
    for _ in range(6):
        for (i, j) in edges:
            hop[j] = min(hop[j], hop[i] + 1); hop[i] = min(hop[i], hop[j] + 1)
    th_ = np.zeros((H, W, 3), np.float32)
    for (i, j) in edges:
        hmin = min(hop[i], hop[j])
        amp = [0.55, 0.22, 0.10][min(hmin, 2)]
        P = np.linspace(NP[i], NP[j], 80)
        th_ += splat(H, W, P[:, 0], P[:, 1], (hexlin('#7FE3FF')[None] * amp / 80 * np.linalg.norm(NP[i] - NP[j]) / (1.0 * sc + 0.2) * 0.35).astype(np.float32).repeat(80, 0))
    hdr += cv2.GaussianBlur(th_, (0, 0), 0.6 * sc + 0.3) * 1.0 + cv2.GaussianBlur(th_, (0, 0), 4 * sc) * 0.8
    for k, (i, x, z, px0, py0) in enumerate(nodes):
        a_ = [2.4, 0.9, 0.45][min(hop[k], 2)] if hop[k] < 9 else 0.25
        add_gauss(hdr, px0, py0, 0.9 * sc + 0.4, hexlin('#BFF4FF'), a_)
    add_gauss(hdr, Tx, Ty, 14 * sc, hexlin('#7FE3FF'), 0.10)
    info['nodes'] = NP
    # ---- the kingfisher (hero, foreground)
    bx, by = 820 * sc, 405 * sc
    ang = math.degrees(math.atan2(Ty - by, Tx - bx)) - 8
    col, al, M, binfo = kingfisher(440 * sc, angle_deg=ang, wing='raised', ss=3 if sc < 1 else 2, wing_raise=-4)
    bw, bh = binfo['size']
    anchor = (np.array([0.45, 0.02]) @ M[:, :2].T + M[:, 2])
    ox, oy = int(bx - anchor[0]), int(by - anchor[1])
    # vapour trail (perspective: wide near bird, narrow toward the hole) from tail & wing tip
    tail = binfo['tail'] + (ox, oy); tip = binfo['tip'] + (ox, oy)
    def trail(p0, w0, amp, colr, n=260, bend=(0, 0), seed=1):
        P = catmull(np.array([p0, (p0 * 0.55 + np.array([Hx, Hy]) * 0.45) + np.array(bend) * sc, np.array([Hx + 30 * sc, Hy + 18 * sc])]), n)
        tt = np.linspace(0, 1, len(P))
        widths = w0 * (1 - tt) ** 1.4 + 2 * sc
        m = stroke_path(H, W, P, widths * 4 / 4)
        tex = cv2.resize(fbm_tile(256, 2.2, seed, kmin=4), (W, H))
        m = cv2.GaussianBlur(m, (0, 0), 3 * sc + 0.5) * np.clip(0.6 + 0.5 * tex, 0, 1)
        fade = np.zeros((H, W), np.float32)
        return m, P
    m1, P1 = trail(tail, 90 * sc, 1, None, bend=(-60, 80), seed=91)
    m2, P2 = trail(tip, 26 * sc, 1, None, bend=(30, -20), seed=92)
    vap = np.clip(m1 * 0.55 + m2 * 0.45, 0, 1)
    hdr += vap[..., None] * (hexlin('#C9D6FF') * 0.16) + cv2.GaussianBlur(vap, (0, 0), 14 * sc)[..., None] * hexlin('#9FB4F0') * 0.10
    # light core of the trail (cyan + amber ribbons)
    for P, colr, amp, off_ in ((P1, '#7FE3FF', 0.9, -7), (P1, '#FFC46B', 0.75, 7)):
        Q = P + np.array([0, off_ * sc]) * np.linspace(1, 0.2, len(P))[:, None]
        tt = np.linspace(0, 1, len(Q))
        lay = splat(H, W, Q[:, 0], Q[:, 1], (hexlin(colr)[None] * ((1 - tt) ** 1.6 * amp * (0.35 + 0.65 * smoothstep(0.0, 0.08, tt)))[:, None]).astype(np.float32))
        hdr += cv2.GaussianBlur(lay, (0, 0), 1.2 * sc + 0.5) * 2.2 + cv2.GaussianBlur(lay, (0, 0), 6 * sc) * 3.5 + cv2.GaussianBlur(lay, (0, 0), 22 * sc) * 3.0
    # glyph sparks shed by the bird
    from frames import glyph_trail
    glyph_trail(hdr, P1[: int(len(P1) * 0.5)], sc, seed=12, n=10)
    # bird glow then bird
    glow = cv2.GaussianBlur(al, (0, 0), 18 * sc)
    gl_full = np.zeros((H, W), np.float32)
    ya, yb = max(0, oy), min(H, oy + bh); xa, xb = max(0, ox), min(W, ox + bw)
    gl_full[ya:yb, xa:xb] = glow[ya - oy:yb - oy, xa - ox:xb - ox]
    hdr += gl_full[..., None] * hexlin('#7FE3FF') * 0.08
    # torn cloud fragments streaming off the bird (behind it)
    dirv = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))])
    for k in range(7):
        c0 = np.array([bx, by]) - dirv * rng.uniform(60, 260) * sc + np.array([-dirv[1], dirv[0]]) * rng.normal(0, 70) * sc
        a, top, off = cloud_puff(W, H, c0[0], c0[1], rng.uniform(40, 90) * sc, rng.uniform(10, 22) * sc, 100 + k, sc, flat=0.1)
        comp_puff(hdr, a, top, off, hexlin('#C9D4F6'), hexlin('#5A6698'), amp=0.20, alpha=0.30)
    # speed streaks along the dive
    for k in range(26):
        p = np.array([bx, by]) + np.array([-dirv[1], dirv[0]]) * rng.normal(0, 150) * sc - dirv * rng.uniform(-100, 300) * sc
        q = p - dirv * rng.uniform(80, 260) * sc
        P = np.linspace(p, q, 60); tt = np.linspace(0, 1, 60)
        lay = splat(H, W, P[:, 0], P[:, 1], (hexlin('#DCE6FF')[None] * ((1 - tt) * 0.05)[:, None]).astype(np.float32))
        hdr += cv2.GaussianBlur(lay, (0, 0), 0.8 * sc + 0.3)
    # moon rim light on the bird (edge facing upper-left)
    sh = (int(round(4 * sc)) + 1, int(round(3 * sc)) + 1)
    alp = np.pad(al, 8)
    nb = np.roll(np.roll(alp, sh[0], 0), sh[1], 1)[8:-8, 8:-8]
    rim = np.clip(al - nb, 0, 1)
    rim = cv2.GaussianBlur(rim, (0, 0), 0.7 * sc + 0.3)
    colb = col * 0.82 + (hexlin('#E8F0FF') * 0.9)[None, None] * rim[..., None] * al[..., None]
    paste_rgba(hdr, colb, al, ox, oy)
    # torn wisps in front of the bird (partly occluding)
    for k in range(3):
        c0 = np.array([bx, by]) - dirv * rng.uniform(-40, 140) * sc + np.array([-dirv[1], dirv[0]]) * rng.normal(0, 90) * sc
        a, top, off = cloud_puff(W, H, c0[0], c0[1], rng.uniform(50, 110) * sc, rng.uniform(8, 16) * sc, 120 + k, sc, flat=0.1)
        comp_puff(hdr, a, top, off, hexlin('#D5DEFA'), hexlin('#6370A2'), amp=0.22, alpha=0.22)
    info.update(bird=(bx, by), tip=tip, tail=tail)
    return hdr, cam, info

if __name__ == '__main__':
    which = sys.argv[1]; sc = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
    t0 = time.time()
    if which == 'F6raw':
        hdr, cam, info = f6_world(sc)
        hdr = bloom(hdr, 0.8)
        disp = finish(hdr, bg_top='#07061A', bg_bot='#0A1418', vignette=0.3, seed=6)
        save(disp, 'out/F6raw_%s.png' % ('full' if sc >= 1 else 'prev'))
    if which in ('F6c', 'F6'):
        hdr, cam, info = f6(sc)
        hdr = bloom(hdr, 0.8)
        disp = finish(hdr, bg_top='#07061A', bg_bot='#0A1418', vignette=0.3, seed=6)
        if which == 'F6':
            Tx, Ty = info['T']; Hx, Hy = info['Hs']; bx, by = info['bird']
            disp = subtitle(disp, '切片化作翠鸟，扑向它提到的实体', scale=sc)
            img, dr = overlay_img(disp.shape[1], disp.shape[0])
            callout(dr, (Hx - 60 * sc, Hy + 20 * sc), (70 * sc, Hy + 170 * sc), '鸟撞开的云洞漏下一束月光：替观众指路', scale=sc)
            callout(dr, (Tx + 40 * sc, Ty + 6 * sc), (Tx + 230 * sc, Ty + 96 * sc), '光斑里是「唐僧」那片叶子', scale=sc)
            callout(dr, (1430 * sc, 760 * sc), (1300 * sc, 600 * sc), '高处看荷塘像星图：叶 = 实体，相连的叶 = 关系', scale=sc)
            callout(dr, (bx + 50 * sc, by - 40 * sc), (bx + 330 * sc, by - 150 * sc), '翠鸟：背羽实体青 · 腹羽切片琥珀', scale=sc)
            disp = over(disp, img)
            disp = tag(disp, 'F6 · 0:33', '冲出云底 —— 云底像发光的天花板，下面是一望无际的荷塘', scale=sc)
        save(disp, 'out/%s_%s.png' % (which, 'full' if sc >= 1 else 'prev'))
    print('done %.1fs' % (time.time() - t0))
