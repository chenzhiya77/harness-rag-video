# bendpond.py — the 河湾 for F6b/F6c: wide belly (潭) + two arms that run out through the two top corners
# (the user's sketch, fitted: left leaves the arc at 30°, right at 39°).  Drop-in replacement for the frames6 crescent:
#   pond_sd(x, z, jitter) (world units, <0 in water), terrain(x, z, with_d), plus helpers for leaves / fireflies / shore points.
import os, math, numpy as np, cv2
import frames6 as F6
from core import smoothstep
from geo7 import M_PER_U, ground_hit
from band_geo import bend_side
U = M_PER_U

def horn(phi_deg, hw_a):
    m1 = math.radians(phi_deg) * 101.0
    return dict(l1=m1 - 20, l2=m1 + 20, l3=m1 + 60, l4=m1 + 100, phi_f=phi_deg, hw_a=hw_a)
KW = dict(hw_c=28.0, left=horn(30, 17.0), right=horn(39, 15.5))

def centreline(hw_c=28.0, hw_a=16.5, lw=75.0, s_c=-14.1, n0=1.0, hdg=8.0, L=900.0, left=None, right=None):
    parts = []
    for side, kw in ((-1, dict(left or {})), (1, dict(right or {}))):
        ha = kw.pop('hw_a', hw_a)
        l, phi, ds, dn = bend_side(L, **kw)
        parts.append((s_c + side * ds, n0 + dn, ha + (hw_c - ha) * np.exp(-(l / lw) ** 2), side * l))
    j = lambda k: np.concatenate([parts[0][k][::-1], parts[1][k][1:]])
    s, n, hw, ll = j(0), j(1), j(2), j(3)
    h = math.radians(hdg)
    x = s * math.cos(h) - n * math.sin(h); z = s * math.sin(h) + n * math.cos(h)
    return np.stack([x / U + F6.T_W[0], z / U + F6.T_W[2]], 1), hw, ll      # world units, metres, metres (signed)

C_W, HW0, LL = centreline(**KW)

def half_widths(l, fine=True):
    """near (outer, s>0) / far (inner, s<0) half widths in metres at signed arc length l (m) — same wobble as band_geo.bend_edges"""
    hw = np.interp(l, LL, HW0)
    w = hw * (1 + 0.05 * np.sin(l / 37 + 0.5) + 0.03 * np.sin(l / 13 + 1.7))
    hN = w * (1 + 0.04 * np.sin(l / 23 + 2.2)); hF = w * (1 + 0.04 * np.sin(l / 29 + 0.9))
    if fine:   # small scallops like the old shore (~28 m / ~12 m)
        hN = hN * (1 + 0.035 * np.sin(l / 4.4 + 0.7) + 0.022 * np.sin(l / 1.9 + 2.1))
        hF = hF * (1 + 0.035 * np.sin(l / 4.1 + 1.9) + 0.022 * np.sin(l / 2.1 + 0.4))
    return hN, hF

# ---------------------------------------------------------------- curvilinear rasters (signed offset s, arc length l), metres
RES = 2.0                                                    # world units per texel
BIG = 5000.0
CACHE = '/data/ch2_concept/bendpond_cache.npz'
def _build(cams, margin=900.0):
    pts = []
    for cam in cams:
        for t in np.linspace(0, 1, 41):
            for sx, sy in ((t * cam.W, 0), (t * cam.W, cam.H - 1), (0, t * cam.H), (cam.W - 1, t * cam.H)):
                pts.append(ground_hit(cam, sx, sy)[[0, 2]])
    pts = np.array(pts)
    X0, Z0 = pts.min(0) - margin; X1, Z1 = pts.max(0) + margin
    xs = np.arange(X0, X1, RES); zs = np.arange(Z0, Z1, RES)
    Zg, Xg = np.meshgrid(zs, xs, indexing='ij')
    P = np.stack([Xg.ravel(), Zg.ravel()], 1)
    Cc = C_W[::16]; n = len(C_W)
    S = np.empty(len(P), np.float32); Lr = np.empty(len(P), np.float32)
    tg = np.gradient(C_W, axis=0); tg /= np.linalg.norm(tg, axis=1, keepdims=True)
    offs = np.arange(-24, 25)
    for i0 in range(0, len(P), 40000):
        p = P[i0:i0 + 40000]
        d2 = (p[:, :1] - Cc[None, :, 0]) ** 2 + (p[:, 1:] - Cc[None, :, 1]) ** 2
        ib = np.clip(np.argmin(d2, 1)[:, None] * 16 + offs[None], 0, n - 1)
        q = C_W[ib]
        d2 = ((p[:, None, :] - q) ** 2).sum(-1)
        i = ib[np.arange(len(p)), np.argmin(d2, 1)]
        best_d = np.full(len(p), np.inf); best_s = np.zeros(len(p)); best_l = np.zeros(len(p))
        for a_, b_ in ((np.maximum(i - 1, 0), i), (i, np.minimum(i + 1, n - 1))):
            A, B = C_W[a_], C_W[b_]; ab = B - A; L2 = (ab ** 2).sum(1) + 1e-9
            t = np.clip(((p - A) * ab).sum(1) / L2, 0, 1)
            pr = A + ab * t[:, None]; dv = p - pr; dd = np.hypot(dv[:, 0], dv[:, 1])
            tt = tg[a_] * (1 - t[:, None]) + tg[b_] * t[:, None]
            sg = np.sign(dv[:, 0] * -tt[:, 1] + dv[:, 1] * tt[:, 0])        # + on the near (outer) side
            better = dd < best_d
            best_d = np.where(better, dd, best_d); best_s = np.where(better, sg * dd, best_s)
            best_l = np.where(better, LL[a_] * (1 - t) + LL[b_] * t, best_l)
        S[i0:i0 + len(p)] = best_s * U; Lr[i0:i0 + len(p)] = best_l
    S = S.reshape(Xg.shape); Lr = Lr.reshape(Xg.shape)
    np.savez(CACHE, S=S, L=Lr, X0=X0, Z0=Z0, kw=repr(KW))
    return S, Lr, X0, Z0
def _widths_r(Lr):
    hN, hF = half_widths(Lr.astype(np.float64), False)
    return hN.astype(np.float32), hF.astype(np.float32)

_R = {}
def init(cams):
    if os.path.exists(CACHE):
        c = np.load(CACHE)
        if str(c['kw']) == repr(KW):
            S, Lr, X0, Z0 = c['S'], c['L'], float(c['X0']), float(c['Z0'])
        else: S, Lr, X0, Z0 = _build(cams)
    else: S, Lr, X0, Z0 = _build(cams)
    hN, hF = _widths_r(Lr)
    _R.update(S=S, L=Lr, A=np.abs(Lr), HN=hN, HF=hF, X0=float(X0), Z0=float(Z0))

def _remap(img, gx, gz, border):
    shp = gx.shape; n = gx.size
    Cw = 4096; R = (n + Cw - 1) // Cw; pad = R * Cw - n
    uu = np.pad(gx.astype(np.float32).ravel(), (0, pad)).reshape(R, Cw)
    vv = np.pad(gz.astype(np.float32).ravel(), (0, pad)).reshape(R, Cw)
    out = cv2.remap(img, uu, vv, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=border)
    return out.ravel()[:n].reshape(shp)

def curvi(x, z, with_abs=False):
    """signed offset from the centre line (m, + = outer/near side), signed arc length (m) [, |arc length| sampled
    separately so weights don't dip where the nearest point jumps from one arm to the other]"""
    x = np.asarray(x, np.float64); z = np.asarray(z, np.float64)
    gx = (x - _R['X0']) / RES; gz = (z - _R['Z0']) / RES
    s = _remap(_R['S'], gx, gz, BIG).astype(np.float64); l = _remap(_R['L'], gx, gz, 0.0).astype(np.float64)
    hw = np.where(s >= 0, _remap(_R['HN'], gx, gz, 16.0), _remap(_R['HF'], gx, gz, 16.0)).astype(np.float64)
    if not with_abs: return s, l, hw
    return s, l, hw, _remap(_R['A'], gx, gz, 900.0).astype(np.float64)

def _fine(l, s):
    j = np.where(s >= 0, 0.035 * np.sin(l / 4.4 + 0.7) + 0.022 * np.sin(l / 1.9 + 2.1), 0.035 * np.sin(l / 4.1 + 1.9) + 0.022 * np.sin(l / 2.1 + 0.4))
    return 1 + j

def sd_from(s, l, hw, fine=True):
    """world units, <0 in water.  fine scallops only near the shore (arc length is only trusted there)"""
    if fine:
        near = smoothstep(30.0, 12.0, np.abs(s) - hw)
        hw = hw * (1 + (_fine(l, s) - 1) * near)
    return (np.abs(s) - hw) / U

def pond_sd(x, z, jitter=True):
    s, l, hw = curvi(x, z)
    return sd_from(s, l, hw, jitter)

# ---------------------------------------------------------------- dunes that run along the arms
LAM = F6.LT / math.hypot(3, 11)                       # ridge spacing of the original field (u)
def dune_par(x, z, s):
    LT = F6.LT; x = x.astype(np.float32); z = z.astype(np.float32)
    w1 = F6._ts('w1', x, z, LT / 2, 256, 5.0, 11, 1); w2 = F6._ts('w2', x, z, LT / 8, 256, 5.0, 12, 1)
    ph = (s / U) / LAM + 0.22 * w1 + 0.05 * w2 + 0.35
    u = ph - np.floor(ph); a = 0.72
    f = np.where(u < a, 1 - np.clip(1 - u / a, 0, 1) ** 1.6, (1 - u) / (1 - a))
    A = 26 + 15 * np.tanh(F6._ts('am', x, z, LT / 2, 256, 5.0, 13, 1) * 0.8)
    A = A * (0.72 + 0.28 * np.tanh(F6._ts('ac', x, z, LT / 8, 256, 5.0, 14, 1)))
    sw = 16 * F6._ts('sw', x, z, LT / 2, 256, 5.0, 15, 1) + 5 * F6._ts('sw2', x, z, LT / 8, 256, 5.0, 16, 1)
    det = 1.6 * F6._ts('dt', x, z, LT / 16, 256, 5.0, 17, 1)
    return (A * f + sw + det + 24).astype(np.float32)

PAR = dict(l0=40.0, l1=130.0, s0=430.0, s1=290.0, beach_arm=130.0, dune_fade=60.0)   # metres; beach_arm: dune-free band (u) along the arms
def w_arm(a):
    return smoothstep(PAR['l0'], PAR['l1'], a)
def w_par(s, a):
    return w_arm(a) * smoothstep(PAR['s0'], PAR['s1'], np.abs(s))

def terrain(x, z, with_d=False):
    s, l, hw, a = curvi(x, z, True)
    d = sd_from(s, l, hw, True)
    dp = np.maximum(sd_from(s, l, hw, False), 0)
    dn = F6.dune_field(x, z)
    wa = w_arm(a)
    wp = wa * smoothstep(PAR['s0'], PAR['s1'], np.abs(s))
    if np.any(wp > 0):
        dn = dn * (1 - wp) + dune_par(x, z, s) * wp
    beach = 30.0 * np.tanh((0.4 + 0.07 * dp + 0.0020 * dp ** 2) / 30.0)
    dnz = dp + 85.0 * F6._ts('bn', x, z, 700.0, 128, 5.0, 23, 1) + 20.0 * F6._ts('bn2', x, z, 175.0, 128, 5.0, 24, 1)
    bhi = 210.0 + (PAR['beach_arm'] - 210.0) * wa
    b = smoothstep(10.0, bhi, dnz)
    dn = dn * (0.45 + 0.55 * smoothstep(20.0, 300.0, dnz))
    base = beach * (1 - b) + np.maximum(dn, beach * 0.6) * b
    h = F6.smax(base, F6.big_dune(x, z) * smoothstep(4.0, 24.0 + PAR['dune_fade'] * wa, d), 7.0)
    bed = -3.0 + 2.6 * smoothstep(-9.0, 0.0, d)
    h = np.where(d < 0, bed, h)
    return (h, d) if with_d else h

def belly_w(x, z):
    """1 in the 潭 (belly), -> 0 along the arms"""
    s, l, hw, a = curvi(x, z, True)
    return np.exp(-(a / 70.0) ** 2)

def water_samples(n, lmax=360.0, seed=12, inset=0.0):
    """uniform-area random points inside the water out to |l| <= lmax (m); returns world x, z and l"""
    rng = np.random.default_rng(seed)
    l = rng.uniform(-lmax, lmax, n * 3)
    hN, hF = half_widths(l, True)
    side = rng.random(len(l)) < 0.5
    hw = np.where(side, hN, hF)
    keep = rng.random(len(l)) < hw / np.max(hw)                 # area ∝ width
    l, hw, side = l[keep][:n], hw[keep][:n], side[keep][:n]
    off = rng.random(len(l)) * np.maximum(hw - inset, 0) * np.where(side, 1, -1)
    x, z = at(l, off)
    return x, z, l

def at(l, off):
    """world point at arc length l (m) and lateral offset off (m, + outer)"""
    cx = np.interp(l, LL, C_W[:, 0]); cz = np.interp(l, LL, C_W[:, 1])
    tg = np.gradient(C_W, axis=0); tg /= np.linalg.norm(tg, axis=1, keepdims=True)
    tx = np.interp(l, LL, tg[:, 0]); tz = np.interp(l, LL, tg[:, 1])
    return cx + (-tz) * off / U, cz + tx * off / U

def shore_point(l, outer=True, extra=0.0):
    hN, hF = half_widths(np.array([l], float), True)
    off = (hN[0] + extra) if outer else -(hF[0] + extra)
    x, z = at(np.array([l]), np.array([off]))
    return float(x[0]), float(z[0])
