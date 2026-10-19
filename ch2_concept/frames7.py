# F6b / F6c (new) — top-down over-the-shoulder dive out of the cloud well onto the crescent pond
import sys, time, math, os
import numpy as np, cv2
from PIL import Image, ImageDraw
from core import *
from clouds import fbm_tile
import frames2
from frames2 import overlay_img, paste_rgba, add_mask_hdr, remap_wrap, cloud_puff, comp_puff, stroke_path
from bird import kingfisher_top
import frames6 as F6
from frames6 import (RC, PHI, WMAX, T_W, to_world, to_local, pond_sd, pond_hw, surf, _ts, hash01, vis_test, seg_layer)
from geo7 import (CEIL, VF, DB, HC, M_PER_U, bbox_frac, solve_B, solve_C, SH)

LS = 4.4                                       # leaves ~1.5 m across (1 u ~ 0.39 m)
F6.CEIL_Y = CEIL
RB_TOP, RB_BOT = 30.0, 24.0                    # moon shaft radius at the cloud base / at the water (u)

def beam_geo7(Hc, T):
    D = norm(T - Hc); a_g = float(np.linalg.norm(T - Hc))
    def q(P):
        rel = P - Hc
        a = rel @ D
        perp = rel - a[..., None] * D
        rho = np.linalg.norm(perp, axis=-1)
        Rb = RB_TOP + (RB_BOT - RB_TOP) * np.clip(a / a_g, 0, 1.2)
        return rho / Rb, a, perp
    return D, a_g, q
F6.beam_geo = beam_geo7
F6.hole_radius = lambda th, r0=RB_TOP / F6.S_CL * 1.3, seed=8: frames2.hole_radius(th, r0, seed)

# ---------------------------------------------------------------- lotus leaves as real discs (~1.5 m)
def add_leaves7(gcol, cam, sc, info):
    H, W = gcol.shape[:2]; F = cam.F; o = cam.pos
    water = info['water']
    rng = np.random.default_rng(12)
    nL = int(70000 / LS ** 2)
    th = rng.uniform(-PHI, PHI, nL); rr = rng.uniform(RC - WMAX * 0.5, RC + WMAX * 0.5, nL)
    LX, LZ = to_world(rr * np.cos(th), rr * np.sin(th))
    dL = pond_sd(LX, LZ)
    f1 = _ts('lf1', LX, LZ, 140.0, 256, 3.4, 51, 2); f2 = _ts('lf2', LX, LZ, 90.0, 256, 3.2, 52, 3)
    blobs = smoothstep(-0.35, 0.65, f1)
    chan = np.clip(1 - np.abs(f2) / 0.22, 0, 1) ** 2
    dT = np.hypot(LX - T_W[0], LZ - T_W[2])
    dens = np.clip(np.maximum(blobs * (1 - 0.9 * chan), smoothstep(52, 16, dT)), 0, 1)
    dens *= smoothstep(-1.5, -9.0, dL)
    acc = (dL < -1.5) & (rng.random(nL) < dens * 0.70) & (dT > 3.2)
    LX, LZ, dT = LX[acc], LZ[acc], dT[acc]
    lr = rng.uniform(0.32, 0.55, len(LX)) * LS
    # the destination leaf (唐僧) itself
    LX = np.append(LX, T_W[0]); LZ = np.append(LZ, T_W[2]); dT = np.append(dT, 0.0); lr = np.append(lr, 0.60 * LS)
    PL = np.stack([LX, np.zeros_like(LX), LZ], 1)
    px_, py_, pz_ = cam.project(PL)
    rpx = lr * F / np.maximum(pz_, 1e-3)
    ok = (pz_ > 1) & (px_ > -rpx - 4) & (px_ < W + rpx + 4) & (py_ > -rpx - 4) & (py_ < H + rpx + 4)
    px_, py_, pz_, lr, LX, LZ, dT, rpx, PL = px_[ok], py_[ok], pz_[ok], lr[ok], LX[ok], LZ[ok], dT[ok], rpx[ok], PL[ok]
    dist = np.linalg.norm(PL - o[None], axis=1)
    sing = o[1] / dist
    qLv, _, _ = info['beam_q'](PL)
    litL = smoothstep(1.15, 0.55, qLv)
    lum = 0.55 + 0.45 * rng.random(len(px_))
    # rasterise far -> near at 2x, then area-downsample (AA coverage); top leaf wins
    SS = 2
    can = np.zeros((H * SS, W * SS, 3), np.float32)
    inner = np.zeros((H * SS, W * SS), np.float32)
    order = np.argsort(-pz_)
    for i in order:
        cx, cy = int(round(px_[i] * SS * 16)), int(round(py_[i] * SS * 16))
        a = max(rpx[i] * SS, 0.8); b = max(a * float(sing[i]), 0.8)
        nang = float(hash01(LX[i], LZ[i], 9) * 360)
        cv2.ellipse(can, (cx, cy), (int(a * 16), int(b * 16)), 0, 0, 360, (1.0, float(lum[i]), float(litL[i])), -1, cv2.LINE_8, 4)
        # notch toward the stem (lotus leaves are split to the centre)
        if a > 5:
            cv2.ellipse(can, (cx, cy), (int(a * 16), int(b * 16)), nang, -9, 9, (0.0, 0.0, 0.0), -1, cv2.LINE_8, 4)
            cv2.ellipse(inner, (cx, cy), (int(a * 0.62 * 16), int(b * 0.62 * 16)), 0, 0, 360, 1.0, -1, cv2.LINE_8, 4)
        else:
            cv2.ellipse(inner, (cx, cy), (int(a * 16), int(b * 16)), 0, 0, 360, 0.0, -1, cv2.LINE_8, 4)
    edge = np.clip(can[..., 0] - cv2.erode(can[..., 0], np.ones((3, 3), np.uint8)), 0, 1)
    can = cv2.resize(can, (W, H), interpolation=cv2.INTER_AREA)
    inner = cv2.resize(inner, (W, H), interpolation=cv2.INTER_AREA)
    edge = cv2.resize(edge, (W, H), interpolation=cv2.INTER_AREA)
    cv_ = np.clip(can[..., 0], 0, 1) * water
    lum_px = can[..., 1] / np.maximum(can[..., 0], 1e-4); lit_px = can[..., 2] / np.maximum(can[..., 0], 1e-4)
    leafc = hexlin('#24493F') * (0.045 + 0.05 * lum_px[..., None]) + hexlin('#8CC4A6') * (0.30 * lit_px[..., None]) + hexlin('#9FB0D8') * 0.006
    leafc = leafc * (1 - 0.25 * inner[..., None]) + hexlin('#A9D6C2') * ((0.040 + 0.20 * lit_px) * edge)[..., None]
    gcol = gcol * (1 - cv_[..., None]) + leafc * cv_[..., None]
    info['leaves'] = dict(px=px_, py=py_, LX=LX, LZ=LZ, lit=litL, rpx=rpx, dT=dT, dist=dist)
    info['leafcov'] = cv_
    print('  leaves', len(px_))
    return gcol
F6.add_leaves = add_leaves7

# ---------------------------------------------------------------- moon shaft (camera rides inside it)
def beam_volume7(hdr, cam, info, sc, amp=1.0, K=56, core_r=4.5, sat=35.0):
    H, W = hdr.shape[:2]
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    d = cam.ray(xs + 0.5, ys + 0.5)
    Db, a_g, beam_q = info['Db'], info['a_g'], info['beam_q']
    O = cam.pos; rel0 = O - HC
    tend = np.where(info['hit'], info['t'], 20000.0)
    Rmax = RB_TOP * 1.15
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
    Ib = np.zeros((H, W), np.float32); Ic = np.zeros((H, W), np.float32)
    for k in range(K):
        tt = t1 + span * ((k + jit) / K)
        Pp = O + d * tt[..., None]
        q, a, perp = beam_q(Pp)
        u = (perp @ e1) / 2.0; v = (perp @ e2) / 2.0
        streak = remap_wrap(st, u * 2.6 + 50, v * 2.6 + 50)
        rho = q * (RB_TOP + (RB_BOT - RB_TOP) * np.clip(a / a_g, 0, 1.2))
        col_ = smoothstep(1.0, 0.7, q) * (0.15 + 0.85 * smoothstep(-0.3, 1.5, streak) ** 1.6)
        cor_ = np.exp(-(rho / core_r) ** 2) * (0.6 + 0.4 * smoothstep(-0.5, 1.0, streak))
        fall = (a > 0) * (a < a_g) * (0.55 + 0.45 * np.exp(-np.maximum(a, 0) / 400)) * (1 - 0.6 * smoothstep(0.80, 1.0, a / a_g))
        Ib += col_ * fall * (span / K); Ic += cor_ * fall * (span / K)
    Ib *= ok; Ic *= ok
    Ic = sat * (1 - np.exp(-Ic / sat))
    tot = Ib * 1.5e-5 + Ic * 3.4e-3
    hdr += hexlin('#C9D8FF')[None, None] * (tot * amp)[..., None]
    return tot
    return Ib

# ---------------------------------------------------------------- pond life at the new scale
def add_pond_life7(hdr, cam, sc, info, lod):
    H, W = hdr.shape[:2]; F = cam.F; o = cam.pos
    Lv = info['leaves']; fa = info['fa']
    px, py, LX, LZ, lit, rpx, dT, dist = (Lv[k] for k in ('px', 'py', 'LX', 'LZ', 'lit', 'rpx', 'dT', 'dist'))
    vis = vis_test(info, px, py, dist, tol=0.05)
    h1, h2, h3 = hash01(LX, LZ, 1), hash01(LX, LZ, 2), hash01(LX, LZ, 3)
    att = (1 - fa[np.clip(py.astype(int), 0, H - 1), np.clip(px.astype(int), 0, W - 1)])
    star = lod == 'star'
    # dew glints
    gm = vis & (h1 < 0.10 + 0.30 * lit)
    I = ((h2 ** 3) * 0.9 + 0.05) * (1 + 2.5 * lit) * att * (1.0 if star else 0.7)
    colr = np.where((h3 < 0.18)[:, None], hexlin('#9FEFFF')[None], np.where((h3 > 0.95)[:, None], hexlin('#FFD9A0')[None], hexlin('#E6EEFF')[None]))
    jx = (hash01(LX, LZ, 11) - 0.5) * rpx * 1.2; jy = (hash01(LX, LZ, 12) - 0.5) * rpx * 1.2
    g = splat(H, W, px[gm] + jx[gm], py[gm] + jy[gm], (colr[gm] * I[gm, None]).astype(np.float32))
    hdr += cv2.GaussianBlur(g, (0, 0), 0.5 * max(sc, 0.5) + 0.2)
    # entity nodes: every ~9th leaf carries a light
    ent = vis & (hash01(LX, LZ, 4) < 0.11)
    ent |= (dT < 0.5)
    near = np.clip(1.0 - dT / 260.0, 0, 1)
    In = (0.30 + 0.70 * hash01(LX, LZ, 5)) * (0.35 + 0.65 * near) * (1 + 1.6 * lit) * att
    In = np.where(dT < 0.5, 3.0, In)
    gold = hash01(LX, LZ, 6) < 0.06
    ncol = np.where(gold[:, None], hexlin('#FFD27A')[None], np.where((hash01(LX, LZ, 7) < 0.4)[:, None], hexlin('#7FE3FF')[None], hexlin('#C9F6FF')[None]))
    lay = splat(H, W, px[ent], py[ent], (ncol[ent] * In[ent, None]).astype(np.float32))
    if star:
        hdr += cv2.GaussianBlur(lay, (0, 0), 0.7 * sc + 0.45) * 1.6 + cv2.GaussianBlur(lay, (0, 0), 4.0 * sc + 1.0) * 0.9 + cv2.GaussianBlur(lay, (0, 0), 16 * sc + 2) * 0.5
    else:   # one glow: at 1/9 the pond reads as a single mass of light
        hdr += cv2.GaussianBlur(lay, (0, 0), 0.6 * sc + 0.4) * 1.1 + cv2.GaussianBlur(lay, (0, 0), 5 * sc + 1) * 1.2 + cv2.GaussianBlur(lay, (0, 0), 22 * sc + 2) * 1.6
    # relation threads around the destination (hop-based fade)
    Rth = 230.0
    idx = np.where(ent & (dT < Rth))[0]
    if star and len(idx) > 3:
        from collections import deque
        NX = np.stack([LX[idx], LZ[idx]], 1); NP = np.stack([px[idx], py[idx]], 1)
        i0 = int(np.argmin(dT[idx]))
        Dm = np.hypot(NX[:, None, 0] - NX[None, :, 0], NX[:, None, 1] - NX[None, :, 1]); np.fill_diagonal(Dm, 1e9)
        edges = set()
        for i in range(len(idx)):
            for j in np.argsort(Dm[i])[: (5 if i == i0 else 2)]:
                if Dm[i, j] < (75 if i == i0 else 48): edges.add((min(i, j), max(i, j)))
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
            a = [0.60, 0.34, 0.20, 0.11, 0.06, 0.035][hm]
            fall = math.exp(-0.5 * float(dT[idx[i]] + dT[idx[j]]) / 160.0)
            P0.append(NP[i]); P1.append(NP[j]); A_.append(a * fall * (1.0 if star else 0.35)); C_.append(hexlin('#7FE3FF'))
        lay = seg_layer(H, W, P0, P1, A_, C_)
        hdr += cv2.GaussianBlur(lay, (0, 0), 0.5 * sc + 0.3) * 1.2 + cv2.GaussianBlur(lay, (0, 0), 3 * sc + 0.5) * 0.5
        info['graph'] = dict(NP=NP, hop=hop, i0=i0, idx=idx)
    # pink buds near the destination
    bud = vis & (hash01(LX, LZ, 8) < 0.02 + 0.10 * smoothstep(110, 20, dT))
    lay = splat(H, W, px[bud] + jx[bud] * 0.5, py[bud] - rpx[bud] * 0.25, (np.repeat(hexlin('#FF9CC2')[None], bud.sum(), 0) * (0.5 + 0.5 * h2[bud, None]) * att[bud, None]).astype(np.float32))
    hdr += cv2.GaussianBlur(lay, (0, 0), 0.8 * sc + 0.4) * (1.6 if star else 0.9) + cv2.GaussianBlur(lay, (0, 0), 4 * sc + 1) * 0.5
    # fireflies over water and shore
    rng = np.random.default_rng(31)
    nf = 110 if star else 200
    th = rng.uniform(-PHI * 1.0, PHI * 1.0, nf); rr = RC + rng.normal(0, WMAX * 0.22, nf)
    fx, fz = to_world(rr * np.cos(th), rr * np.sin(th))
    fy = rng.uniform(1.0, 9.0, nf) + np.maximum(surf(fx, fz), 0)
    FP = np.stack([fx, fy, fz], 1)
    qx, qy, qz = cam.project(FP)
    fd = np.linalg.norm(FP - o[None], axis=1)
    okf = (qz > 1) & vis_test(info, qx, qy, fd, tol=0.0)
    for i in np.where(okf)[0]:
        s = float(np.clip(0.25 * F / fd[i], 0.35, 3.0))
        a = rng.uniform(0.15, 1.0) ** 2 * (0.35 if star else 0.22)
        add_gauss(hdr, qx[i], qy[i], s, hexlin('#FFD27A'), a)
        add_gauss(hdr, qx[i], qy[i], s * 5 + 1, hexlin('#FFB45C'), a * 0.04)
    # at 1/9 the whole pond also breathes one soft aura
    aura = cv2.GaussianBlur(info['water'].astype(np.float32) * (0.5 + info['leafcov']), (0, 0), (14 if not star else 30) * sc + 2)
    hdr += aura[..., None] * hexlin('#5FD3E8') * (0.05 if not star else 0.016)

# ---------------------------------------------------------------- footprints: camp on the ridge -> the shore
def foot_path():
    from scipy_free import catmull
    C = F6.campfire_pos()
    cu, cv = to_local(np.array(C[0]), np.array(C[2]))
    th = math.radians(-27.0); r = RC - float(pond_hw(np.array(th), False)) + 3.0
    eu, ev = r * math.cos(th), r * math.sin(th)
    ctrl = np.array([[float(cu) + 4, float(cv)], [float(cu) + 30, float(cv) - 22], [float(cu) + 62, float(cv) + 10], [float(cu) + 95, float(cv) - 16 + 0.5 * (ev - float(cv))], [eu - 18, ev + 12], [eu, ev]])
    P = catmull(ctrl, 400)
    x, z = to_world(P[:, 0], P[:, 1])
    return np.stack([x, z], 1)

def add_footprints(hdr, cam, sc, info):
    H, W = hdr.shape[:2]
    Q = foot_path()
    seg = np.hypot(*np.diff(Q, axis=0).T); s = np.concatenate([[0], np.cumsum(seg)])
    step = 0.85 / M_PER_U                                   # stride ~0.85 m
    ss = np.arange(0.8, s[-1], step)
    x = np.interp(ss, s, Q[:, 0]); z = np.interp(ss, s, Q[:, 1])
    tx = np.gradient(x); tz = np.gradient(z); tl = np.hypot(tx, tz) + 1e-6
    side = np.where(np.arange(len(ss)) % 2 == 0, 1.0, -1.0) * 0.16 / M_PER_U
    fx_ = x - tz / tl * side; fz_ = z + tx / tl * side
    fy_ = surf(fx_, fz_) + 0.05
    P = np.stack([fx_, fy_, fz_], 1)
    qx, qy, qz = cam.project(P)
    d = np.linalg.norm(P - cam.pos[None], axis=1)
    vis = vis_test(info, qx, qy, d, tol=0.02) & (qz > 1)
    fpx = (0.13 / M_PER_U) * cam.F / np.maximum(qz, 1)
    dark = splat(H, W, qx[vis], qy[vis], np.ones(vis.sum(), np.float32))
    lite = splat(H, W, qx[vis] + 0.5 * fpx[vis], qy[vis] - 0.5 * fpx[vis], np.ones(vis.sum(), np.float32))
    sig = float(np.median(fpx[vis])) * 0.7 + 0.35 if vis.any() else 0.5
    dark = cv2.GaussianBlur(dark, (0, 0), sig); lite = cv2.GaussianBlur(lite, (0, 0), sig)
    hdr *= (1 - np.clip(dark * 1.4, 0, 0.55))[..., None]
    hdr += lite[..., None] * hexlin('#C9D6FF') * 0.05
    q = cam.project(np.stack([Q[:, 0], surf(Q[:, 0], Q[:, 1]), Q[:, 1]], 1))
    return np.stack([q[0], q[1]], 1)

# ---------------------------------------------------------------- cloud iris (the last of the cloud base, zoom-blurred)
def cloud_iris(hdr, sc, vp, R0=0.62, seed=5):
    """billowy cloud skirts around the frame (we just dropped out of the base), opening from the centre, zoom-blurred"""
    H, W = hdr.shape[:2]
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xs - vp[0]) / (W / 2); ny = (ys - vp[1]) / (H / 2)
    re = np.hypot(nx, ny * 1.05) / math.sqrt(2)
    th = np.arctan2(ny, nx)
    rng = np.random.default_rng(seed)
    Rth = np.ones_like(th)
    for k, a in ((1, 0.10), (2, 0.12), (3, 0.08), (4, 0.06), (6, 0.045), (9, 0.03)):
        Rth += a * np.sin(k * th + rng.uniform(0, 6.28))
    Rth *= R0
    def scr(seed_, beta, per, kmin=1):
        T = fbm_tile(256, beta, seed_, kmin=kmin)
        return remap_wrap(T, xs / (per * sc) * 256 / 4, ys / (per * sc) * 256 / 4)
    n_big = scr(seed + 11, 3.2, 900.0)     # lobes of the cloud mass
    n_mid = scr(seed + 12, 2.6, 380.0)
    n_fin = scr(seed + 13, 2.2, 160.0, 3)
    sdist = re - Rth + 0.14 * np.tanh(1.3 * n_big) + 0.040 * np.tanh(n_mid) + 0.008 * np.tanh(n_fin)
    a = smoothstep(-0.02, 0.20, sdist)
    # translucent veils just inside the opening
    veil = smoothstep(-0.16, -0.01, sdist) * (1 - a) * np.clip(0.4 + 0.6 * np.tanh(n_mid * 1.4), 0, 1) * 0.08
    a = np.clip(a + veil, 0, 1)
    shade = np.clip(0.50 + 0.40 * np.tanh(1.6 * n_mid) + 0.07 * np.tanh(n_fin) + 0.18 * np.tanh(n_big), 0, 1)
    depth = smoothstep(0.0, 0.35, sdist)                       # deeper into the skirt -> thicker, darker
    lit = hexlin('#B9C6EA') * 0.22; mid = hexlin('#58649A') * 0.075; dk = hexlin('#232B55') * 0.03
    col = dk * (1 - shade[..., None]) ** 2 + mid * (2 * shade * (1 - shade))[..., None] * 2 + lit * (shade ** 2.2)[..., None]
    col *= (1 - 0.55 * depth)[..., None]
    rim = np.exp(-np.abs(sdist - 0.01) / 0.03)               # edge facing the moon shaft: silver, + pond cyan from below
    col += hexlin('#DCE6FF') * (0.11 * rim * (0.4 + 0.6 * shade))[..., None] + hexlin('#7FE3FF') * (0.05 * rim)[..., None]
    lay = np.concatenate([col * a[..., None], a[..., None]], -1).astype(np.float32)
    acc = np.zeros_like(lay); n = 16
    zb = float(os.environ.get('ZB', '0.06'))
    for k in range(n):
        s_ = 1.0 + zb * k / (n - 1)
        mx = (vp[0] + (xs - vp[0]) / s_).astype(np.float32); my = (vp[1] + (ys - vp[1]) / s_).astype(np.float32)
        acc += cv2.remap(lay, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    lay = acc / n
    al = np.clip(lay[..., 3], 0, 1)
    hdr[:] = hdr * (1 - al[..., None]) + lay[..., :3]
    # nearest wisps: only toward the corners, big and strongly smeared outward
    n_nr = scr(seed + 21, 3.4, 1300.0)
    an = smoothstep(0.80, 1.05, re + 0.12 * np.tanh(n_nr * 1.5)) * np.clip(0.3 + 0.7 * np.tanh(1.2 * n_nr + 0.4), 0, 1) * 0.75
    cn = (hexlin('#9AA8D8') * 0.10 * np.clip(0.5 + 0.5 * np.tanh(n_mid), 0, 1)[..., None] + hexlin('#1E2550') * 0.02)
    lay = np.concatenate([cn * an[..., None], an[..., None]], -1).astype(np.float32)
    acc = np.zeros_like(lay)
    for k in range(n):
        s_ = 1.0 + 2.5 * zb * k / (n - 1)
        mx = (vp[0] + (xs - vp[0]) / s_).astype(np.float32); my = (vp[1] + (ys - vp[1]) / s_).astype(np.float32)
        acc += cv2.remap(lay, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    lay = acc / n
    al2 = np.clip(lay[..., 3], 0, 1)
    hdr[:] = hdr * (1 - al2[..., None]) + lay[..., :3]
    al = 1 - (1 - al) * (1 - al2)
    # droplets / flecks streaking outward, only in the cloud
    for k in range(int(110 * sc) + 20):
        ang = rng.uniform(0, 2 * math.pi); r0 = R0 * rng.uniform(0.95, 1.7)
        p = np.array(vp) + r0 * math.sqrt(2) * np.array([math.cos(ang) * W / 2, math.sin(ang) * H / 2])
        q = p + (p - np.array(vp)) * rng.uniform(0.04, 0.16)
        Pq = np.linspace(p, q, 40); t2 = np.linspace(0, 1, 40)
        lay2 = splat(H, W, Pq[:, 0], Pq[:, 1], (hexlin('#DCE6FF')[None] * (t2 * (1 - t2) * 4 * rng.uniform(0.015, 0.05))[:, None]).astype(np.float32))
        hdr += cv2.GaussianBlur(lay2, (0, 0), 0.7 * sc + 0.3)
    return al

# ---------------------------------------------------------------- the kingfisher, over the shoulder
def god_rays(hdr, vp, dir_deg, sc, half=13.0, amp=0.05, seed=3):
    """screen-space crepuscular streaks converging on the beam's vanishing point, in a sector around dir_deg"""
    H, W = hdr.shape[:2]
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = xs - vp[0]; dy = ys - vp[1]
    r = np.sqrt(dx * dx + dy * dy) + 1e-3
    th = np.degrees(np.arctan2(dy, dx))
    dth = (th - dir_deg + 180.0) % 360.0 - 180.0
    sector = np.exp(-0.5 * (dth / half) ** 2)
    rng = np.random.default_rng(seed)
    noise = np.zeros_like(r)
    for res, w in ((0.45, 0.55), (1.3, 0.30), (3.5, 0.15)):       # degrees per sample, weight
        N = int(round(360 / res)); v = rng.random(N + 3).astype(np.float32)
        v = np.convolve(np.r_[v[-2:], v, v[:2]], [0.25, 0.5, 0.25], 'same')[2:-2]
        u = ((th + 180.0) / res) % N; i0 = np.floor(u).astype(np.int32); f = u - i0
        f = f * f * (3 - 2 * f)
        noise += w * (v[i0 % N] * (1 - f) + v[(i0 + 1) % N] * f)
    streak = smoothstep(0.50, 0.80, noise)
    rad = fbm_tile(256, 2.0, 77, kmin=2)
    brk = cv2.resize(rad, (W, H)); brk = 0.65 + 0.35 * np.clip(0.5 + brk, 0, 1)
    radial = smoothstep(40 * sc, 220 * sc, r) * np.exp(-r / (650 * sc))
    I = sector * streak * radial * brk * amp
    I = cv2.GaussianBlur(I, (0, 0), 1.2 * sc + 0.4)
    hdr += hexlin('#D2DCFF')[None, None] * I[..., None]
    return I

def bird_ots(hdr, sc, bc, tgt, S, spread, trail_to, trail_w, glow=1.0, seed=67, streak=None, paste=True, fold=0.0):
    from scipy_free import catmull
    from frames import glyph_trail
    H, W = hdr.shape[:2]
    rng = np.random.default_rng(seed)
    bc = np.asarray(bc, float)
    dv = np.asarray(tgt, float) - bc; dv /= np.linalg.norm(dv)
    ang = math.degrees(math.atan2(dv[1], dv[0]))
    col, al, M, inf = kingfisher_top(S, ang, spread=spread, glow=glow, ss=3 if sc < 1 else 2, fold=fold)
    bx0, by0 = int(round(bc[0] - inf['center'][0])), int(round(bc[1] - inf['center'][1]))
    pv = np.array([-dv[1], dv[0]])
    tail = bc - dv * 0.40 * S
    if trail_to is not None:
        e = np.asarray(trail_to, float)
        mid = tail * 0.55 + e * 0.45 + pv * 0.06 * np.linalg.norm(e - tail)
        P = catmull(np.array([tail, tail * 0.8 + mid * 0.2, mid, e]), 300)
        tt = np.linspace(0, 1, len(P))
        widths = 0.04 * S + trail_w * tt ** 1.3
        m = stroke_path(H, W, P, widths)
        tex = cv2.resize(fbm_tile(256, 2.2, 93, kmin=4), (W, H))
        m = cv2.GaussianBlur(m, (0, 0), 6 * sc + 0.5) * np.clip(0.55 + 0.5 * tex, 0, 1) * 0.5
        hdr += m[..., None] * (hexlin('#C9D6FF') * 0.09) + cv2.GaussianBlur(m, (0, 0), 22 * sc)[..., None] * hexlin('#9FB4F0') * 0.05
        nrm_ = np.gradient(P, axis=0); nrm_ = np.stack([-nrm_[:, 1], nrm_[:, 0]], 1); nrm_ /= np.linalg.norm(nrm_, axis=1, keepdims=True) + 1e-6
        for colr, amp, off_ in (('#7FE3FF', 0.50, -1), ('#FFC46B', 0.40, 1)):
            Q = P + nrm_ * (off_ * (0.03 * S + 0.42 * trail_w * tt))[:, None]
            lay = splat(H, W, Q[:, 0], Q[:, 1], (hexlin(colr)[None] * (amp * (1 - tt) ** 1.1 * (0.35 + 0.65 * smoothstep(0.0, 0.05, tt)))[:, None]).astype(np.float32))
            hdr += cv2.GaussianBlur(lay, (0, 0), 1.3 * sc + 0.5) * 1.6 + cv2.GaussianBlur(lay, (0, 0), 7 * sc) * 2.0 + cv2.GaussianBlur(lay, (0, 0), 26 * sc) * 1.4
        glyph_trail(hdr, P[: int(len(P) * 0.6)], sc * S / 380 * 2.2, seed=14, n=9)
    if streak is not None:   # light streak left behind as the bird leaves the shoulder
        e = np.asarray(streak, float)
        P = np.linspace(tail, e, 200); tt = np.linspace(0, 1, 200)
        for colr, amp, off_ in (('#7FE3FF', 0.55, -1), ('#FFC46B', 0.42, 1)):
            Q = P + pv[None] * (off_ * 0.05 * S * (0.4 + tt))[:, None]
            lay = splat(H, W, Q[:, 0], Q[:, 1], (hexlin(colr)[None] * (amp * (1 - tt) ** 1.4)[:, None]).astype(np.float32))
            hdr += cv2.GaussianBlur(lay, (0, 0), 0.9 * sc + 0.4) * 1.5 + cv2.GaussianBlur(lay, (0, 0), 5 * sc) * 1.5 + cv2.GaussianBlur(lay, (0, 0), 18 * sc) * 1.0
    for k in range(int(18 + 10 * S / 200)):
        p = bc + pv * rng.normal(0, 0.30) * S - dv * rng.uniform(0.25, 1.5) * S
        add_gauss(hdr, p[0], p[1], rng.uniform(0.5, 1.2) * sc + 0.3, hexlin('#FFD49A' if rng.random() < 0.5 else '#9FEFFF'), rng.uniform(0.2, 0.8))
    info_ = dict(bird=tuple(bc), dv=dv, S=S, ang=ang, col=col, al=al, x0=bx0, y0=by0)
    if not paste: return info_
    bird_paste(hdr, info_)
    return info_

def bird_paste(hdr, I):
    col, al, bx0, by0, S = I['col'], I['al'], I['x0'], I['y0'], I['S']
    p1 = int(0.2 * S) + 4
    halo = cv2.GaussianBlur(np.pad(al, p1), (0, 0), 0.06 * S + 1)
    add_mask_hdr(hdr, halo, bx0 - p1, by0 - p1, hexlin('#7FE3FF'), 0.12)
    halo2 = cv2.GaussianBlur(np.pad(al, int(0.5 * S)), (0, 0), 0.22 * S + 2)
    add_mask_hdr(hdr, halo2, bx0 - int(0.5 * S), by0 - int(0.5 * S), hexlin('#5FD3E8'), 0.05)
    paste_rgba(hdr, col * 0.95, al, bx0, by0)

# ---------------------------------------------------------------- annotation
def co_factory(dr, sc):
    f22 = font(SANS_R, 22 * sc)
    def co(p, q, text, anchor='lm', extra=None):
        lines = [text] + ([extra] if extra else [])
        below = p[1] > q[1]
        ys = [q[1] - 31 * sc * (len(lines) - 1 - i) for i in range(len(lines))] if below else [q[1] + 31 * sc * i for i in range(len(lines))]
        callout(dr, p, q, '', scale=sc, anchor=anchor)
        off = 8 * sc if anchor[0] == 'l' else -8 * sc
        for t_, y_ in zip(lines, ys):
            dr.text((q[0] + off, y_), t_, font=f22, fill=(255, 255, 255, 200), anchor=anchor)
    return co

def annotate7(disp, which, sc, pts):
    img, dr = overlay_img(disp.shape[1], disp.shape[0])
    co = co_factory(dr, sc)
    S = lambda x, y: (x * sc, y * sc)
    Tx, Ty = pts['T']; bx, by = pts['bird']
    if which == 'B':
        ip = pts['iris']
        co(ip, (ip[0] + 250 * sc, ip[1] + 130 * sc), '刚穿出云底：残云像光圈围住画面，', anchor='rm', extra='从中心往外散开')
        pp = pts['pond']
        co(pp, (pp[0] + 200 * sc, pp[1] + 150 * sc), '池塘只占中间一格（1/9）：远看是一团光')
        co((bx - 40 * sc, by + 40 * sc), (bx - 150 * sc, by + 170 * sc), '翠鸟在左下三分之一：背对镜头、收翅，', anchor='rm', extra='头指向画面中心，不挡池塘')
        bp = pts['beam']
        co(bp, (bp[0] + 60 * sc, bp[1] + 200 * sc), '月光柱从左下汇向目标：鸟的路线 = 镜头轴线')
        fx, fy = pts['fire']
        co((fx, fy), (fx + 150 * sc, fy - 60 * sc), '沙脊上的篝火 = 开场的营地，', extra='一串足迹顺着沙坡走到岸边')
        co(S(1395, 22), S(1280, 98), '28mm · 俯 −73° · 离水面约 340 m', anchor='rm')
        disp = over(disp, img)
        disp = subtitle(disp, '切片化作翠鸟，扑向它提到的实体', scale=sc)
        disp = tag(disp, 'F6b · 0:30', '出云俯视 —— 池塘占 1/9，残云像光圈', scale=sc)
    else:
        sp = pts['shore']
        co(sp, (sp[0] - 60 * sc, sp[1] - 110 * sc), '池塘占到 3/4：两边还看得到岸，', anchor='rm', extra='知道自己在哪')
        cp = pts['const']
        co(cp, (cp[0] + 80 * sc, cp[1] + 125 * sc), '高处看像星图：', anchor='lm', extra='亮点 = 实体叶，细线 = 关系')
        co((bx + 25 * sc, by + 20 * sc), (bx + 160 * sc, by + 150 * sc), '翠鸟离开肩头，冲向中心，越飞越小')
        co((Tx + 18 * sc, Ty - 14 * sc), (Tx + 140 * sc, Ty - 150 * sc), '月光落在目标叶上：1.5 m 的叶 ≈ 鸟落下时的大小')
        co(S(1395, 22), S(1280, 98), '镜头 0.4 s 内刹车：90 → 45 m/s，开始回正到 −90°', anchor='rm')
        disp = over(disp, img)
        disp = subtitle(disp, '切片化作翠鸟，扑向它提到的实体', scale=sc)
        disp = tag(disp, 'F6c · 0:33', '3/4 交棒 —— 主体交给池塘', scale=sc)
    return disp

# ---------------------------------------------------------------- main
def cams7(sc):
    W, H = int(1920 * sc), int(1080 * sc)
    camB, Bb = solve_B(1 / 9, 0.30 * W, 0.72 * H, 28.0, W, H)
    camC = solve_C(0.75, float(os.environ.get('PC', '-76')), W, H, roll=float(os.environ.get('RC7', '0')))
    return camB, camC

if __name__ == '__main__':
    which = sys.argv[1]; sc = float(sys.argv[2]) if len(sys.argv) > 2 else 0.35
    t0 = time.time()
    camB, camC = cams7(sc)
    cam = camB if which == 'B' else camC
    W, H = cam.W, cam.H
    fr, bb = bbox_frac(cam)
    print('cam', cam.pos.round(1), 'pitch %.1f' % math.degrees(math.asin(cam.f[1])), 'bbox frac %.3f' % fr)
    hdr, info = F6.render_world(cam, sc, HC, dict(leaves=True, shadow=os.environ.get('SH', '1') == '1', sheen=float(os.environ.get('SHEEN', '0.020')),
                                                   key=0.17, amb=float(os.environ.get('AMB', '0.08')), mist=float(os.environ.get('MIST', '0.0025'))))
    print('world %.1fs' % (time.time() - t0))
    lod = 'glow' if which == 'B' else 'star'
    add_pond_life7(hdr, cam, sc, info, lod)
    fire = F6.add_campfire(hdr, cam, sc, info)
    fpath = add_footprints(hdr, cam, sc, info)
    Ib = beam_volume7(hdr, cam, info, sc, amp=float(os.environ.get('BAMP', '1.0')), sat=float(os.environ.get('BSAT', '25' if which == 'B' else '35')))
    T2 = cam.project(T_W[None]); Tx, Ty = float(T2[0][0]), float(T2[1][0])
    vp = cam.project((cam.pos + DB * 1e5)[None]); vp = (float(vp[0][0]), float(vp[1][0]))
    pts = dict(T=(Tx, Ty), fire=fire, vp=vp)
    if which == 'B':
        S = 0.945 ** -1 * (3.1 * cam.F / 28.0)
        E = np.zeros_like(hdr)
        bird_xy = (0.30 * W, 0.72 * H)
        god_rays(hdr, vp, math.degrees(math.atan2(bird_xy[1] - vp[1], bird_xy[0] - vp[0])), sc, half=float(os.environ.get('GRH', '15')), amp=float(os.environ.get('GRA', '0.085')))
        binfo = bird_ots(E, sc, (0.30 * W, 0.72 * H), (Tx, Ty), S, float(os.environ.get('SPR', '0.62')), trail_to=(-0.06 * W, 1.10 * H), trail_w=150 * sc, paste=False, fold=float(os.environ.get('FOLD_B', '0.85')))
        hdr += E
        al_ir = cloud_iris(hdr, sc, vp, R0=float(os.environ.get('IR', '0.62')))
        hdr += E * (0.55 * al_ir)[..., None]          # the light trail glows through the cloud it came out of
        bird_paste(hdr, binfo)
        # iris callout point: upper-right rim
        a0 = math.radians(-35)
        pts['iris'] = (vp[0] + 0.66 * math.cos(a0) * W / 2 * math.sqrt(2) * 0.80, vp[1] + 0.66 * math.sin(a0) * H / 2 * math.sqrt(2) * 0.80)
        pts['pond'] = ((bb[0] + bb[2]) / 2 + 0.17 * (bb[2] - bb[0]), bb[1] + 0.62 * (bb[3] - bb[1]))
        bp = np.array(binfo['bird']) * 0.35 + np.array([Tx, Ty]) * 0.65
        pts['beam'] = (float(bp[0]), float(bp[1]))
    else:
        sh = (0.30 * W, 0.72 * H)
        bc = (sh[0] + 0.45 * (Tx - sh[0]), sh[1] + 0.45 * (Ty - sh[1]))
        S = 0.945 ** -1 * (3.1 * cam.F / 62.0)
        binfo = bird_ots(hdr, sc, bc, (Tx, Ty), S, 0.62, trail_to=None, trail_w=0, streak=(sh[0] - 0.05 * W, sh[1] + 0.08 * H), fold=float(os.environ.get('FOLD_C', '1.0')))
        best = None
        for thd in np.linspace(-40, -56, 33):
            th = math.radians(thd); r = RC + float(pond_hw(np.array(th), False)) + 6
            cx, cz = to_world(np.array(r * math.cos(th)), np.array(r * math.sin(th)))
            q = cam.project(np.array([[float(cx), 0.8, float(cz)]]))
            if 0 < q[0][0] < W and 0 < q[1][0] < H: best = (float(q[0][0]), float(q[1][0])); break
        pts['shore'] = best or (300 * sc, 300 * sc)
        g = info.get('graph')
        c = []
        if g is not None:
            NP, hop = g['NP'], g['hop']
            c = [i for i in range(len(NP)) if hop[i] in (2, 3, 4) and Tx + 220 * sc < NP[i][0] < W - 400 * sc and Ty + 50 * sc < NP[i][1] < Ty + 260 * sc]
            c.sort(key=lambda i: (NP[i][0] - (Tx + 350 * sc)) ** 2 + (NP[i][1] - (Ty + 110 * sc)) ** 2)
        pts['const'] = tuple(NP[c[0]]) if c else (Tx + 350 * sc, Ty + 110 * sc)
    pts['bird'] = binfo['bird']
    disp = finish(bloom(hdr, 0.8), bg_top='#07061A', bg_bot='#0A1418', vignette=0.3, seed=6)
    save(disp, 'out/N6%s_raw.png' % which.lower())
    print({k: (tuple(round(float(x), 1) for x in v) if isinstance(v, (tuple, list)) else v) for k, v in pts.items()})
    dl = annotate7(disp, which, sc, pts)
    if sc >= 0.99:
        Image.fromarray(to_u8(dl)).save('out/old/ch2_F6%s_crescent.jpg' % ('b' if which == 'B' else 'c'), quality=92)
    save(dl, 'out/N6%s_lab.png' % which.lower())
    print('done %.1fs' % (time.time() - t0))
