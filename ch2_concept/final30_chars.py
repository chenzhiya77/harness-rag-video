"""第 30 轮 · 翠鸟和鱼的 3D 模型、着色（Python 标准答案；GPU 版是 harness-rag-opening/src/ch2final/chars.ts，同一套公式）.

Kingfisher = F8m's 3D bird (SDF body ray-marched, feathered wing planes, front-to-back composite with light through the
feathers) generalised:
  - each wing is two planes sharing the shoulder frame: the arm (coverts + 9 secondaries) and the hand (outer coverts +
    8 primaries), the hand turning back about the wrist (on the leading edge) -> open (spread 1) / arrowhead (0.35) /
    folded (0); at spread 1 the two merge into F8m's single wing, pixel for pixel
  - folded (spread < 0.2): the planes droop onto the flank and fade, bird.py's folded wing (coverts on top) is painted
    on the flank instead
  - shading = F8m's (sky / water ambient, moon key, backlit rim, 字迹 glow) with the light and the amounts as presets per
    keyframe, plus bird.py's details (wing spots, leading-edge margin, dark flight feathers, belly gradient, catchlight)
Fish = fish9's outline lofted into 3D: elliptic sections, laterally compressed, the body bends by a domain warp; dorsal /
anal / caudal fins on the (bent) median surface, pectoral / pelvic fins hinged out from the flank; fish9's colours as
decals in side-view coordinates; the 字迹 along the lateral line read upright on both flanks (head-to-tail on the +x
flank, tail-to-head on the -x flank, as fish9's mirror_text).

Frames: character-local x = side, y = back (up), z = forward (beak / nose), units = the previz's u at scale 1
(1 u = 0.39 m); world = P + MU * R @ local, R = [x, y, z] = [cross(up, fwd), up, fwd] (world.ts / F8m).

Usage (from ch2_concept/):
  python final30_chars.py f8m            exact check against F8m (runs f8m.py's own code up to the bird, no files written)
  python final30_chars.py sheet          turnaround sheets -> out30/chars/sheet_*.png
  python final30_chars.py key NAME...    keyframe-matched renders -> out30/chars/key_*.png
  python final30_chars.py export         textures + params for the GPU -> ../harness-rag-opening/public/ch2final/chars*
"""
import os, sys, math, json, time
import numpy as np, cv2
from PIL import Image, ImageDraw
from core import hexlin, hexs, smoothstep, Cam, font, SERIF, bloom, finish, save
from scipy_free import catmull

HERE = os.path.dirname(os.path.abspath(__file__))
OUTD = os.path.join(HERE, 'out30', 'chars')
PUB = os.path.normpath(os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2final'))

C = lambda h: hexlin(h).astype(np.float64)
def mixc_(a, b, t): t = np.asarray(t, np.float64)[..., None]; return a * (1 - t) + b * t
def patch(p, c, r, soft=0.35):
    q = (p - np.asarray(c, np.float64)) / np.asarray(r, np.float64); return smoothstep(1.0, 1.0 - soft, np.sqrt((q * q).sum(-1)))
def nrm(v): v = np.asarray(v, np.float64); return v / np.linalg.norm(v, axis=-1, keepdims=True)
def samp(tex, u, v):
    """bilinear sample tex (h, w[, c]) at pixel coords (x = u, y = v), clamp to edge (cv2.remap in chunks of 4096)"""
    sh = np.shape(u); u = np.asarray(u, np.float32).ravel(); v = np.asarray(v, np.float32).ravel()
    n = u.size; w = 4096; h = max(1, (n + w - 1) // w)
    U = np.zeros(h * w, np.float32); V = np.zeros(h * w, np.float32); U[:n] = u; V[:n] = v
    out = cv2.remap(tex, U.reshape(h, w), V.reshape(h, w), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    out = out.reshape(h * w, -1)[:n]
    return out.reshape(sh + ((tex.shape[2],) if tex.ndim == 3 else ()))

# palette (bird.py / F8m)
cy_d, cy_m, cy_l, azure = C('#16648C'), C('#2FA9D6'), C('#7FE3FF'), C('#B8F8FF')
am_d, am_m, am_l = C('#C9601F'), C('#FFB04E'), C('#FFE0A6')
cream, ink = C('#FFF3E2'), C('#141220')

# ======================================================================== kingfisher: body
# 'f8m': F8m's SDF (ellipsoids: the previz proxy refined) -- kept for the exact check against F8m.
# 'v2' : bird.py's profile (the painted keyframes F6a / F6b / F8w) lofted -- elliptic sections between the profile's top
#        and bottom, about as wide as deep -- with F8m's dagger beak and square tail reshaped to the profile.
def sd_ell(p, c, r):
    q = (p - c) / r; k0 = np.sqrt((q * q).sum(-1)); k1 = np.sqrt(((q / r) ** 2).sum(-1))
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)
def smin(a, b, kk):
    h = np.clip(0.5 + 0.5 * (b - a) / kk, 0, 1); return b * (1 - h) + a * h - kk * h * (1 - h)
def sd_beak(p):                                       # F8m dagger: elliptic cone, deeper than wide
    zb, zt = 1.40, 2.475; s = np.clip((p[..., 2] - zb) / (zt - zb), 0, 1)
    e = np.sqrt((p[..., 0] / 0.115) ** 2 + ((p[..., 1] - (0.05 - 0.035 * s)) / 0.16) ** 2)
    return np.maximum((e - (1 - s)) * 0.112, np.maximum(zb - p[..., 2], p[..., 2] - zt))
def sd_tail(p):                                       # F8m: short square tail, fanning a little toward the tip
    z = p[..., 2]; bx = 0.13 + 0.07 * np.clip((-0.95 - z) / 0.85, 0, 1)
    q = np.stack([np.abs(p[..., 0]) - (bx - 0.02), np.abs(p[..., 1] - 0.02) - 0.03, np.abs(z + 1.35) - 0.455], -1)
    return np.sqrt((np.maximum(q, 0) ** 2).sum(-1)) + np.minimum(q.max(-1), 0) - 0.02
C_BODY, R_BODY = np.array([0, 0.0, 0.0]), np.array([0.50, 0.42, 1.05])
C_BEL, R_BEL = np.array([0, -0.16, 0.05]), np.array([0.42, 0.30, 0.85])
C_HEAD, R_HEAD = np.array([0, 0.09, 1.10]), np.array([0.45, 0.44, 0.47])
def bird_sdf_f8m(p):
    d = smin(sd_ell(p, C_BODY, R_BODY), sd_ell(p, C_BEL, R_BEL), 0.12)
    d = smin(d, sd_ell(p, C_HEAD, R_HEAD), 0.20); d = smin(d, sd_tail(p), 0.10)
    return smin(d, sd_beak(p), 0.05)

PK, PZ0 = 4.47, -1.825                                # bird.py profile (U, V) -> local z = PZ0 + PK U, y = PK V (same length)
def _loft_tables(n=640):
    import bird as B2D
    P = B2D.BODY; i0 = int(np.argmax(P[:, 0])); i1 = int(np.argmin(P[:, 0])); N = len(P)
    top = P[[(i0 + k) % N for k in range((i1 - i0) % N + 1)]]; bot = P[[(i1 + k) % N for k in range((i0 - i1) % N + 1)]]
    top = top[np.argsort(top[:, 0])]; bot = bot[np.argsort(bot[:, 0])]
    U = np.linspace(P[i1, 0], P[i0, 0], n)
    yt = np.interp(U, top[:, 0], top[:, 1]); yb = np.interp(U, bot[:, 0], bot[:, 1])
    kw = np.interp(U, [0.158, 0.25, 0.40, 0.52, 0.62, 0.708], [0.80, 1.05, 1.15, 1.05, 0.95, 0.85])
    h = PK * (yt - yb) / 2
    return PZ0 + PK * U, PK * (yt + yb) / 2, h, kw * h
LZ, LYC, LH, LW = _loft_tables()
Z_LO, Z_HI = PZ0 + PK * 0.17, PZ0 + PK * 0.70
def loft_at(z):
    zc = np.clip(z, Z_LO, Z_HI)
    return np.interp(zc, LZ, LYC), np.maximum(np.interp(zc, LZ, LH), 0.03), np.maximum(np.interp(zc, LZ, LW), 0.03), zc
def sd_loft(p):
    yc, h, w, zc = loft_at(p[..., 2])
    qx = p[..., 0] / w; qy = (p[..., 1] - yc) / h
    k0 = np.sqrt(qx * qx + qy * qy); k1 = np.sqrt((qx / w) ** 2 + (qy / h) ** 2)
    d = k0 * (k0 - 1.0) / np.maximum(k1, 1e-9); dz = np.abs(p[..., 2] - zc)
    return np.where(dz > 0, np.sqrt(np.maximum(d, 0) ** 2 + dz * dz), d)
BK = dict(zb=PZ0 + PK * 0.69, zt=PZ0 + PK * 0.962, hb=PK * 0.043, yb=PK * 0.017, yt=PK * 0.002, wb=0.115)
def sd_beak2(p):
    zb, zt = BK['zb'], BK['zt']; s = np.clip((p[..., 2] - zb) / (zt - zb), 0, 1)
    e = np.sqrt((p[..., 0] / BK['wb']) ** 2 + ((p[..., 1] - (BK['yb'] + (BK['yt'] - BK['yb']) * s)) / BK['hb']) ** 2)
    return np.maximum((e - (1 - s)) * 0.11, np.maximum(zb - p[..., 2], p[..., 2] - zt))
TL2 = dict(z0=PZ0 + PK * 0.030, z1=PZ0 + PK * 0.20, yc=PK * 0.032, hh0=0.13, hh1=0.10, w0=0.16, w1=0.33, r=0.07)
def sd_tail2(p):                                      # bird.py's short square tail: a little above the axis, fanning, thinning
    z = p[..., 2]; zc, hl = (TL2['z0'] + TL2['z1']) / 2, (TL2['z1'] - TL2['z0']) / 2
    f = np.clip((TL2['z1'] - z) / (2 * hl), 0, 1); r = TL2['r']
    bx = TL2['w0'] + (TL2['w1'] - TL2['w0']) * f; hh = TL2['hh0'] + (TL2['hh1'] - TL2['hh0']) * f
    q = np.stack([np.abs(p[..., 0]) - (bx - r), np.abs(p[..., 1] - TL2['yc']) - np.maximum(hh - r, 0.005), np.abs(z - zc) - (hl - r)], -1)
    return np.sqrt((np.maximum(q, 0) ** 2).sum(-1)) + np.minimum(q.max(-1), 0) - r
def bird_sdf_v2(p):
    return smin(smin(sd_loft(p), sd_tail2(p), 0.12), sd_beak2(p), 0.06)
SHAPES = {'f8m': dict(sdf=bird_sdf_f8m, bound=(np.array([0.0, 0.0, 0.3]), 2.35), root=np.array([0.32, 0.16, 0.25]), step=0.9),
          'v2': dict(sdf=bird_sdf_v2, bound=(np.array([0.0, 0.1, 0.3]), 2.40), root=np.array([0.30, 0.30, 0.28]), step=0.75)}
def surf_x(z, y):
    """+x surface point of the v2 loft at (z, y)"""
    yc, h, w, _ = loft_at(np.asarray(z, float)); return w * np.sqrt(np.clip(1 - ((y - yc) / h) ** 2, 0, 1))

# ======================================================================== kingfisher: wing texture
# F8m's wing (texture space: u span from the shoulder, w chord, + toward the leading edge; 1 u = previz u) + bird.py's
# details (leading-edge margin, rows of pale spots on the coverts).  t1 = alpha, layers / 8, shafts, edge distance;
# t2 = coverts (blurred), spots, margin.  Sweep / fold = a smooth bend about the wrist on the leading edge + the chord
# closing (the feathers sliding over each other), applied to the texture coordinates of the one wing plane.
WU0, WU1, WW0, WW1, WRES = -0.15, 2.55, -0.92, 0.62, 400
W0 = np.array([1.02, 0.42])                           # wrist on the leading edge
def wing_textures(res=WRES):
    nx, ny = int((WU1 - WU0) * res), int((WW1 - WW0) * res)
    def to_px(P): P = np.asarray(P, float); return np.stack([(P[:, 0] - WU0) * res, (WW1 - P[:, 1]) * res], -1)
    def fill(P):
        m = np.zeros((ny, nx), np.uint8); cv2.fillPoly(m, [np.round(to_px(P) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
        return m.astype(np.float32) / 255
    def line(P, w):
        m = np.zeros((ny, nx), np.uint8); cv2.polylines(m, [np.round(to_px(P) * 16).astype(np.int32)], False, 255, max(1, int(w * res)), cv2.LINE_AA, 4)
        return m.astype(np.float32) / 255
    def feather(b, t, hw, bend=0.0, lead=1.0, s0=0.80, pw=2.6):
        b, t = np.asarray(b, float), np.asarray(t, float); s = np.linspace(0, 1, 80)[:, None]
        dv = t - b; L = np.linalg.norm(dv); n = np.array([-dv[1], dv[0]]) / L
        ctr = b + dv * s + n * bend * L * 4 * s * (1 - s)
        h = hw * (1 - np.clip((s - s0) / (1 - s0), 0, 1) ** pw) ** (1 / pw) * (0.55 + 0.45 * np.clip(s / 0.35, 0, 1))
        P = np.vstack([ctr + n * h * lead, (ctr - n * h * (2 - lead))[::-1]])
        return fill(P), line(ctr[4:70], 0.010)
    LE = np.array([(-0.12, 0.38), (0.30, 0.44), (0.70, 0.46), (1.00, 0.42), (1.35, 0.33), (1.70, 0.21), (2.00, 0.10), (2.24, 0.0)])
    CB = np.array([(-0.12, -0.20), (0.30, -0.22), (0.70, -0.19), (1.00, -0.10), (1.35, 0.0), (1.70, 0.07), (2.00, 0.06), (2.24, 0.0)])
    le = catmull(LE, 280); cb = catmull(CB, 280)
    sv = np.linspace(0, 1, len(cb)); cb = cb + np.stack([np.zeros_like(sv), -0.022 * np.abs(np.sin(np.pi * 13 * sv)) ** 0.7], -1) * (sv < 0.9)[:, None]
    cov = fill(np.vstack([le, cb[::-1]]))
    layers = cov * 2.5; alpha = cov.copy(); shafts = np.zeros_like(cov)
    ui = 1.18 - np.arange(9) * 0.135
    for u in ui:                                       # secondaries: straight back from the forearm
        tip = (u - 0.03, float(np.interp(u, [0.0, 0.6, 1.4], [-0.56, -0.72, -0.64])))
        m, sh = feather((u + 0.02, 0.16), tip, 0.124, bend=-0.03)
        layers += m; alpha = np.maximum(alpha, m); shafts = np.maximum(shafts, sh * m)
    PB = np.linspace([1.05, 0.22], [1.95, 0.08], 8)
    PT = [(1.36, -0.66), (1.56, -0.64), (1.76, -0.58), (1.95, -0.49), (2.11, -0.38), (2.24, -0.25), (2.32, -0.11), (2.33, 0.02)]
    for j, (b, t) in enumerate(zip(PB, PT)):          # primaries: fan out of the hand, outer vanes narrower
        m, sh = feather(b, t, (0.130, 0.130, 0.126, 0.120, 0.112, 0.104, 0.095, 0.085)[j], bend=0.03, lead=0.75, s0=0.76, pw=2.2)
        layers += m; alpha = np.maximum(alpha, m); shafts = np.maximum(shafts, sh * m)
    alpha = np.clip(alpha, 0, 1)
    dist = cv2.distanceTransform((alpha > 0.5).astype(np.uint8), cv2.DIST_L2, 5) / res
    covs = cv2.GaussianBlur(cov, (0, 0), 0.02 * res)
    yy, xx = np.mgrid[0:ny, 0:nx].astype(np.float32)
    U = WU0 + xx / res; Wv = WW1 - yy / res
    img = np.full((ny, nx), 255, np.uint8)
    cv2.polylines(img, [np.round(to_px(le) * 4).astype(np.int32)], False, 0, 1, cv2.LINE_8, 2)
    dl = cv2.distanceTransform(img, cv2.DIST_L2, 5) / res
    margin = smoothstep(0.045, 0.018, dl) * cov
    spots = np.zeros((ny, nx), np.float32); srng = np.random.default_rng(14)
    segl = np.cumsum(np.r_[0, np.linalg.norm(np.diff(le, axis=0), axis=1)])
    for row, off in enumerate((0.075, 0.150, 0.225)):
        for s0 in np.arange(0.10 + 0.04 * row, segl[-1] * (0.78 - 0.16 * row), 0.085):
            if srng.random() < 0.30: continue
            s1 = s0 + srng.uniform(-0.02, 0.02); j = int(np.clip(np.searchsorted(segl, s1), 1, len(le) - 1))
            d = le[j] - le[j - 1]; d = d / (np.linalg.norm(d) + 1e-9); n = np.array([d[1], -d[0]])   # into the wing
            pc = le[j] + n * (off + srng.uniform(-0.02, 0.02)); rr = (0.016 - 0.003 * row) * srng.uniform(0.75, 1.15)
            q = np.sqrt(((U - pc[0]) / rr) ** 2 + ((Wv - pc[1]) / (rr * 0.8)) ** 2)
            spots = np.maximum(spots, smoothstep(1.15, 0.85, q))
    spots *= cov
    t1 = np.stack([alpha, layers / 8.0, shafts, np.minimum(dist, 1.0)], -1).astype(np.float32)
    t2 = np.stack([covs, spots, margin, np.zeros_like(cov)], -1).astype(np.float32)
    return t1, t2

# bird.py's folded wing, painted on the flank (profile coords U along the bird, V up -> local z = PZ0 + PK U, y = PK V).
FU0, FU1, FV0, FV1, FRES = 0.10, 0.56, 0.00, 0.16, 2000
def fold_texture():
    import bird
    nx, ny = int((FU1 - FU0) * FRES), int((FV1 - FV0) * FRES)
    WP, WL, WN, wtip, _ = bird.wing_poly(folded=True)
    def to_px(P): P = np.asarray(P, float); return np.stack([(P[:, 0] - FU0) * FRES, (FV1 - P[:, 1]) * FRES], -1)
    m = np.zeros((ny, nx), np.uint8); cv2.fillPoly(m, [np.round(to_px(WP) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    mw = m.astype(np.float32) / 255
    img = np.full((ny, nx), 255, np.uint8)
    cv2.polylines(img, [np.round(to_px(WL) * 4).astype(np.int32)], False, 0, 1, cv2.LINE_8, 2)
    dl = cv2.distanceTransform(img, cv2.DIST_L2, 5) / FRES
    dist = cv2.distanceTransform((mw > 0.5).astype(np.uint8), cv2.DIST_L2, 5) / FRES
    covv = smoothstep(0.034, 0.024, dl); marg = smoothstep(0.009, 0.0035, dl); flight = 1 - covv
    base = C('#36B8E0')[None, None] * covv[..., None] + C('#1A6696')[None, None] * flight[..., None]
    base = base * (1 - marg[..., None]) + cy_l * marg[..., None]
    base *= (1 - 0.30 * smoothstep(0.012, 0.0, dist) * flight)[..., None]
    lines = np.zeros((ny, nx), np.float32); Lc = to_px(WL)
    for p in to_px(WN):
        j = np.argmin(((Lc - p) ** 2).sum(1)); q = p + (Lc[j] - p) * 0.62
        cv2.line(lines, tuple(np.round(p * 16).astype(int)), tuple(np.round(q * 16).astype(int)), 1.0, max(1, int(0.0018 * FRES)), cv2.LINE_AA, 4)
    lines = cv2.GaussianBlur(lines, (0, 0), 1.2) * mw * smoothstep(0.018, 0.03, dl)
    base = base * (1 - 0.55 * lines[..., None])
    yy, xx = np.mgrid[0:ny, 0:nx].astype(np.float32); Uf = FU0 + xx / FRES; Vf = FV1 - yy / FRES
    spots = np.zeros((ny, nx), np.float32); srng = np.random.default_rng(3 + 11)
    Lw = np.asarray(WL); seg = np.cumsum(np.r_[0, np.linalg.norm(np.diff(Lw, axis=0), axis=1)])
    for row, off in enumerate((0.010, 0.019)):
        for s0 in np.arange(0.02 + 0.006 * row, seg[-1] * (0.8 - 0.2 * row), 0.014):
            if srng.random() < 0.3: continue
            j = int(np.clip(np.searchsorted(seg, s0 + srng.uniform(-0.003, 0.003)), 1, len(Lw) - 1))
            d = Lw[j] - Lw[j - 1]; d = d / (np.linalg.norm(d) + 1e-9); n = np.array([d[1], -d[0]])
            if n[1] > 0: n = -n                                  # into the wing (down from the leading edge)
            pc = Lw[j] + n * (off + srng.uniform(-0.002, 0.002)); rr = (0.0024 - 0.0005 * row) * srng.uniform(0.8, 1.15)
            spots = np.maximum(spots, smoothstep(1.15, 0.85, np.sqrt(((Uf - pc[0]) / rr) ** 2 + ((Vf - pc[1]) / (rr * 0.8)) ** 2)))
    base = base * (1 - 0.4 * spots[..., None] * covv[..., None]) + C('#C9F7FF') * (0.5 * spots * covv)[..., None]
    return np.dstack([base, mw]).astype(np.float32)

# ======================================================================== kingfisher: rig
UB0, UB1 = 0.45, 2.05                                 # the bend zone along the span (wide: the fan closes without folding over)
def rig_params(spread):
    s = float(np.clip(spread, 0.0, 1.0))
    return dict(s=s, beta=0.72 * smoothstep(1.0, 0.35, s) * (1 - 0.30 * smoothstep(0.35, 0.0, s)),
                chord=1.0 - 0.50 * smoothstep(0.75, 0.25, s), droop=0.6 * smoothstep(0.30, 0.0, s), fade=smoothstep(0.08, 0.24, s))
def wing_frames(spread, flap=0.0, root=SHAPES['v2']['root']):
    """per side: the wing plane's frame in bird space (root, span eu, chord ew, upper normal nu) + bend / chord / fade"""
    rp = rig_params(spread); s = rp['s']; out = []
    for side in (1.0, -1.0):
        b_, c_ = side * (1.0 - s) * 1.42, side * (-0.12 + 0.32 * s + flap)
        Ry = np.array([[math.cos(b_), 0, math.sin(b_)], [0, 1, 0], [-math.sin(b_), 0, math.cos(b_)]])
        Rz = np.array([[math.cos(c_), -math.sin(c_), 0], [math.sin(c_), math.cos(c_), 0], [0, 0, 1]])
        a_ = -side * rp['droop']
        Rx = np.array([[1, 0, 0], [0, math.cos(a_), -math.sin(a_)], [0, math.sin(a_), math.cos(a_)]])
        R = Ry @ Rz @ Rx                                   # three.js Euler XYZ (x = 0) as world.ts, then the droop about the span
        out.append(dict(side=side, root=np.array([side * root[0], root[1], root[2]]), eu=R @ np.array([side, 0.0, 0.0]),
                        ew=R @ np.array([0.0, 0.0, 1.0]), nu=R @ np.array([0.0, 1.0, 0.0]), **rp))
    return out
def wing_unbend(uu, ww, beta, chord, iters=6):
    """plane coords -> texture coords: undo the bend about the wrist (Newton on the texture u: the turn depends on u
    only), then the chord closing"""
    hu, hw = uu.copy(), ww.copy()
    if beta > 1e-6:
        pu, pw = uu - W0[0], ww - W0[1]; L = UB1 - UB0
        for _ in range(iters):
            t = np.clip((hu - UB0) / L, 0, 1); th = beta * t * t * (3 - 2 * t); dth = beta * 6 * t * (1 - t) / L
            c, s = np.cos(th), np.sin(th)
            f = W0[0] + c * pu - s * pw - hu; df = -dth * (s * pu + c * pw) - 1.0
            hu = hu - f / df
        t = np.clip((hu - UB0) / L, 0, 1); th = beta * t * t * (3 - 2 * t)
        hw = W0[1] + np.sin(th) * pu + np.cos(th) * pw
    if chord < 1.0: hw = W0[1] + (hw - W0[1]) / chord_at(hu, chord)
    return hu, hw
def chord_at(u, chord):
    """the fan closes from the hand inward: the arm keeps most of its width"""
    return 1.0 - (1.0 - chord) * (0.35 + 0.65 * smoothstep(0.4, 1.7, u))

# ======================================================================== shading presets
ENV = {
    # F8m: night, the moon right behind (f8m.py) -- the exact keyframe look
    'F8m': dict(sky=C('#8FA8E0'), amb_sky=0.16, hemi=1.0, gnd=C('#3E5A86'), amb_gnd=0.05, key=C('#FFF1DA'), key_amp=0.35,
                key_dir=None, glow_belly=am_m * 0.12, glow_back=cy_m * 0.075 + cy_l * 0.010, glow=1.0, rim_bg=1.3,
                rim_key=0.0, detail=0.0, wing_up=cy_m * 0.75 + cy_d * 0.25, wing_dn=cy_m * 0.45 + cy_d * 0.55,
                wing_glow=1.0, edge_bg=0.9, tau=1.0, glow_ndv=0.4),
    # bird.py's painter look (F6a / F6b / F6c / F8w): flat 0.30 ambient + 0.85 key from the screen's upper left, strong glow
    'paint': dict(sky=C('#FFFFFF'), amb_sky=0.30, hemi=0.0, gnd=C('#000000'), amb_gnd=0.0, key=C('#FFFFFF'), key_amp=0.85,
                  key_cam=(-0.55, 0.75, 0.38), glow_belly=am_m * 0.225, glow_back=cy_l * 0.081, glow=1.0, rim_bg=0.0,
                  rim_key=0.9, detail=1.0, wing_up=cy_m * 0.75 + cy_d * 0.25, wing_dn=cy_m * 0.45 + cy_d * 0.55,
                  wing_glow=2.0, edge_bg=0.0, tau=1.0, glow_ndv=0.0, pillow=1.2),
    # turnaround sheet: soft sky + a warm key from above-front-left, some glow
    'sheet': dict(sky=C('#B8C4E8'), amb_sky=0.32, hemi=0.7, gnd=C('#3E5A86'), amb_gnd=0.08, key=C('#FFF1DA'), key_amp=0.85,
                  key_dir=nrm([-0.45, 0.75, 0.50]), glow_belly=am_m * 0.10, glow_back=cy_l * 0.04, glow=1.0, rim_bg=0.0,
                  rim_key=0.5, detail=1.0, wing_up=cy_m * 0.75 + cy_d * 0.25, wing_dn=cy_m * 0.45 + cy_d * 0.55,
                  wing_glow=1.0, edge_bg=0.0, tau=1.0, glow_ndv=0.4),
}
MOON_DIR = np.array([math.cos(math.radians(15)) * math.sin(math.radians(-10)), math.sin(math.radians(15)),
                     math.cos(math.radians(15)) * math.cos(math.radians(-10))])       # uw9.MOON_AIR (el 15, az -10)
def key_light(env, cam):
    if env.get('key_dir') is not None: return np.asarray(env['key_dir'], float)
    if env.get('key_cam') is None: return MOON_DIR
    x, y, z = env['key_cam']; return nrm(x * cam.r + y * cam.u - z * cam.f)
def env_get(name, **kw):
    e = dict(ENV[name]); e.update(kw); return e

# ======================================================================== render (shared by bird and fish)
class Pose:
    """P world position, F forward (beak / nose), U back (up), MU world units per local unit"""
    def __init__(s, P, F, U, MU):
        F = nrm(F); U = np.asarray(U, float); U = nrm(U - (U @ F) * F); X = np.cross(U, F)
        s.P = np.asarray(P, float); s.R = np.stack([X, U, F], 1); s.MU = float(MU)
    def l2w(s, p): return s.P + s.MU * (np.asarray(p, float) @ s.R.T)

def ray_window(cam, pose, corners, pad, NS, win=None):
    if win is None:
        cs = np.array([cam.project(pose.l2w(c)[None])[:2] for c in corners])[:, :, 0]
        X0, X1 = int(max(0, cs[:, 0].min() - pad)), int(min(cam.W, cs[:, 0].max() + pad + 1))
        Y0, Y1 = int(max(0, cs[:, 1].min() - pad)), int(min(cam.H, cs[:, 1].max() + pad + 1))
    else: X0, X1, Y0, Y1 = win
    bw, bh = X1 - X0, Y1 - Y0
    gy, gx = np.mgrid[0:bh * NS, 0:bw * NS]
    Dw = cam.ray((X0 + (gx + 0.5) / NS).ravel(), (Y0 + (gy + 0.5) / NS).ravel())
    PIX = ((gy // NS) * bw + gx // NS).ravel()
    return (X0, X1, Y0, Y1), Dw, PIX

def sphere_trace(sdf, Ol, Dl, c0, R0, iters=160, eps=1.5e-3, step=0.9):
    NR = len(Dl); oc = Ol - c0; bq = Dl @ oc; disc = bq * bq - (oc @ oc - R0 * R0)
    ii = np.nonzero(disc > 0)[0]; sq = np.sqrt(disc[ii]); tq = np.maximum(-bq[ii] - sq, 0.0); tx = -bq[ii] + sq
    thit = np.full(NR, np.inf); act = np.arange(len(ii))
    for it in range(iters):
        p = Ol + tq[act, None] * Dl[ii[act]]
        d = sdf(p); tq[act] += step * d
        hit = d < eps; out = tq[act] > tx[act]
        thit[ii[act[hit]]] = tq[act[hit]]
        act = act[~(hit | out)]
        if len(act) == 0: break
    return thit

def composite(LAY, Bg, Bs):
    """front to back: L = sum T_i a_i c_i + T_clear B + (T_all - T_clear) B_soft (light through a feather = diffused)"""
    NR = len(Bg)
    TS = np.stack([l[0] for l in LAY], 1); order = np.argsort(TS, 1, kind='stable')
    Lacc = np.zeros((NR, 3)); Tall = np.ones((NR, 3)); Tclr = np.ones(NR)
    for j in range(len(LAY)):
        sel = order[:, j]
        a = np.choose(sel, [l[1] for l in LAY]); a = np.where(np.isfinite(np.choose(sel, [l[0] for l in LAY])), a, 0.0)
        c = np.stack([np.choose(sel, [l[2][:, m] for l in LAY]) for m in range(3)], -1)
        ta = np.stack([np.choose(sel, [l[3][:, m] for l in LAY]) for m in range(3)], -1)
        Lacc += Tall * a[:, None] * c
        Tall = Tall * (1 - a[:, None] + a[:, None] * ta); Tclr = Tclr * (1 - a)
    return Lacc + Tclr[:, None] * Bg + np.maximum(Tall - Tclr[:, None], 0) * Bs, Tclr

_WT = {}
QUANT = True                                          # the reference reads the exported 8-bit textures (as the GPU does)
def _png(name, gray=False):
    im = cv2.imread(os.path.join(PUB, name), cv2.IMREAD_GRAYSCALE if gray else cv2.IMREAD_COLOR)
    if im is None: return None
    return (im if gray else cv2.cvtColor(im, cv2.COLOR_BGR2RGB)).astype(np.float32) / 255.0
def wing_tex(quant=None):
    quant = QUANT if quant is None else quant
    key = 'q' if quant else 'f'
    if key not in _WT:
        if quant and os.path.exists(os.path.join(PUB, 'chars_wing_a.png')):
            a, b, c = _png('chars_wing_a.png'), _png('chars_wing_b.png'), _png('chars_wing_c.png')
            fc, fa = _png('chars_fold.png'), _png('chars_fold_a.png', True)
            t1 = np.dstack([a[..., 0], a[..., 1], a[..., 2], b[..., 0] * 0.25]); t2 = np.dstack([b[..., 1], b[..., 2], c[..., 0], np.zeros_like(c[..., 0])])
            _WT[key] = dict(t1=t1.astype(np.float32), t2=t2.astype(np.float32), fold=np.dstack([fc ** 2.2, fa]).astype(np.float32))
        else:
            t1, t2 = wing_textures(); _WT[key] = dict(t1=t1, t2=t2, fold=fold_texture())
    return _WT[key]

def albedo_f8m(Pb):
    """F8m's patches (exact)"""
    x_, y_, z_ = Pb[:, 0], Pb[:, 1], Pb[:, 2]; P_m = np.stack([np.abs(x_), y_, z_], -1)
    ysplit = np.interp(z_, [-1.2, -0.5, 0.3, 0.85, 1.1], [-0.30, -0.22, -0.17, -0.10, -0.04])
    back = smoothstep(-0.035, 0.035, y_ - ysplit)
    alb = mixc_(mixc_(am_m * 0.85 + am_d * 0.15, am_l, smoothstep(-0.10, -0.30, y_) * 0.3), cy_m, back)
    alb = mixc_(alb, azure, patch(P_m, (0, 0.40, -0.25), (0.13, 0.10, 0.75)))
    tailm = smoothstep(-0.80, -1.00, z_)
    alb = mixc_(alb, cy_d * 0.8 + cy_m * 0.2, tailm)
    crown = smoothstep(0.20, 0.32, y_) * smoothstep(0.80, 0.95, z_)
    alb = mixc_(alb, cy_d * (0.7 + 0.3 * (0.5 + 0.5 * np.sin(z_ * 60 + x_ * 20)))[:, None] + cy_l * 0.15, crown)
    alb = mixc_(alb, cream, patch(P_m, (0, -0.20, 1.30), (0.30, 0.16, 0.24)))
    alb = mixc_(alb, cy_d * 1.1, patch(P_m, (0.36, -0.08, 1.18), (0.15, 0.06, 0.26)))
    alb = mixc_(alb, am_m, patch(P_m, (0.37, 0.03, 1.20), (0.15, 0.08, 0.30)))
    alb = mixc_(alb, am_l, patch(P_m, (0.30, 0.05, 1.45), (0.10, 0.05, 0.08)))
    alb = mixc_(alb, cream, patch(P_m, (0.37, -0.02, 0.86), (0.13, 0.12, 0.10)))
    eye = patch(P_m, (0.418, 0.17, 1.25), (0.065, 0.065, 0.065), 0.25)
    beak = smoothstep(0.004, 0.0, sd_beak(Pb))
    return mixc_(alb, ink, np.maximum(eye, beak)), back, tailm, eye, beak

def ell2(Pm, Uc, Vc, rU, rV, ang=0.0, rx=0.30, soft=0.15):
    """bird.py's head markings (profile ellipses) placed on the v2 surface, both cheeks"""
    z0, y0 = PZ0 + PK * Uc, PK * Vc; x0 = float(surf_x(z0, y0))
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    dz, dy = Pm[:, 2] - z0, Pm[:, 1] - y0
    a = (dz * c + dy * s) / (PK * rU); b = (-dz * s + dy * c) / (PK * rV); e = (Pm[:, 0] - x0) / rx
    return smoothstep(1.0 + soft, 1.0 - soft, np.sqrt(a * a + b * b + e * e))

def albedo_v2(Pb, Nl, det, fold_a, T):
    """bird.py's colouring on the v2 body: profile coordinates (U, V) = side projection; markings on both cheeks"""
    x_, y_, z_ = Pb[:, 0], Pb[:, 1], Pb[:, 2]; Pm = np.stack([np.abs(x_), y_, z_], -1)
    U = (z_ - PZ0) / PK; V = y_ / PK
    split = 0.016 - 0.034 * np.clip((U - 0.16) / 0.52, 0, 1) + 0.022 * smoothstep(0.20, 0.30, U) * smoothstep(0.64, 0.50, U)
    back = smoothstep(-0.010, 0.012, V - split)
    vb = np.clip((split - V) / 0.09, 0, 1)
    belly = mixc_(mixc_(am_l, am_m, smoothstep(0.0, 0.5, vb)), am_d, smoothstep(0.5, 1.0, vb)) * 0.85 + am_m * 0.15
    belly = mixc_(am_m * 0.85 + am_d * 0.15, belly, det)
    crown = smoothstep(0.50, 0.56, U) * smoothstep(0.088, 0.108, V)
    bars = 0.5 + 0.5 * np.sin(U * 420 + V * 60 + 6 * np.sin(x_ * 7))
    backc = cy_m[None] * np.ones((len(U), 1))
    backc = mixc_(backc, cy_d * (0.72 + 0.28 * bars)[:, None] + cy_l * (0.20 * bars)[:, None], crown)
    yc, h, w, _ = loft_at(z_)
    stripe = smoothstep(0.42, 0.14, np.abs(x_) / w) * smoothstep(0.35, 0.75, (y_ - yc) / h) * smoothstep(0.15, 0.22, U) * smoothstep(0.56, 0.48, U)
    backc = mixc_(backc, azure, stripe)
    alb = mixc_(belly, backc, back)
    tailm = smoothstep(0.215, 0.185, U)
    alb = mixc_(alb, cy_d * 0.9 + cy_m * 0.1 * smoothstep(0.03, 0.05, V)[:, None], tailm)
    if fold_a > 0:                                     # the folded wing, painted on the flank
        fw = samp(T['fold'], (U - FU0) * FRES, (FV1 - V) * FRES)
        alb = mixc_(alb, fw[:, :3], fw[:, 3] * smoothstep(0.30, 0.60, np.abs(Nl[:, 0])) * fold_a)
    for (uc, vc, ru, rv, ang, col, rx) in ((0.640, -0.012, 0.052, 0.024, -14, cream, 0.6), (0.604, 0.026, 0.090, 0.012, -4, cy_d * 1.2, 0.3),
                                           (0.588, 0.060, 0.072, 0.022, -6, am_m, 0.3), (0.672, 0.070, 0.016, 0.012, 0, am_l, 0.3),
                                           (0.508, 0.058, 0.017, 0.026, 10, cream, 0.3)):
        alb = mixc_(alb, col, ell2(Pm, uc, vc, ru, rv, ang, rx))
    eye = ell2(Pm, 0.636, 0.084, 0.018, 0.018, 0, 0.25, 0.12)
    beak = smoothstep(0.004, 0.0, sd_beak2(Pb))
    s_b = np.clip((z_ - BK['zb']) / (BK['zt'] - BK['zb']), 0, 1); cl = BK['yb'] + (BK['yt'] - BK['yb']) * s_b
    ridge = smoothstep(0.05, 0.0, np.abs(x_)) * (y_ > cl)
    beakc = ink + C('#55545E') * (0.45 * ridge * det)[:, None] + am_d * (0.25 * det * smoothstep(PZ0 + PK * 0.76, PZ0 + PK * 0.72, z_) * (y_ < cl - 0.03))[:, None]
    alb = mixc_(alb, ink, eye)
    alb = mixc_(alb, beakc, beak)
    return alb, back, tailm, eye, beak

# r30 续 12: F7's kingfisher from above (bird.kingfisher_top) on the 3D bird: amber flanks from the shoulders forward, a narrow bright azure stripe
# down the back, orange cheeks.  rig['tv'] = how straight down we look on its back (top_view: 1 from above, 0 from the side), so side views are unchanged
TOPV = dict(flank=(0.74, 0.90, -0.35, 0.00, 0.30, 0.38, 0.64, 0.58), stripe=(0.20, 0.07, 0.30, 0.70, 0.22, 0.30, 0.62, 0.56),
            cheek=(0.45, 0.70, -0.20, 0.15, 0.95, 0.65, 0.622, 0.035), glow=0.40, cos=(0.80, 0.95))
def top_view(cam, pose):
    """tv: smoothstep over the cosine between the view ray and the bird's back axis (1 looking straight down on it)"""
    d = np.asarray(pose.P, float) - np.asarray(cam.pos, float); d /= np.linalg.norm(d)
    return float(smoothstep(*TOPV['cos'], float(-d @ np.asarray(pose.R)[:, 1])))
def top_marks(Pb, alb, eye, beak, tv):
    x_, y_, z_ = Pb[:, 0], Pb[:, 1], Pb[:, 2]; U = (z_ - PZ0) / PK
    yc, h, w, _ = loft_at(z_); sx = np.abs(x_) / w; up = (y_ - yc) / h
    f, st, ch = TOPV['flank'], TOPV['stripe'], TOPV['cheek']
    flank = smoothstep(f[0], f[1], sx) * smoothstep(f[2], f[3], up) * smoothstep(f[4], f[5], U) * smoothstep(f[6], f[7], U)
    stripe = smoothstep(st[0], st[1], sx) * smoothstep(st[2], st[3], up) * smoothstep(st[4], st[5], U) * smoothstep(st[6], st[7], U)
    cheek = smoothstep(ch[0], ch[1], sx) * smoothstep(ch[2], ch[3], up) * smoothstep(ch[4], ch[5], up) * smoothstep(1.0, 0.55, np.abs(U - ch[6]) / ch[7])
    keep = (1 - np.maximum(eye, beak)) * tv
    alb = mixc_(alb, am_m, flank * keep); alb = mixc_(alb, azure, stripe * keep); alb = mixc_(alb, am_m, cheek * keep)
    return alb, stripe * keep

def bird_layers(Ol, Dl, Dw, pose, rig, env, Bs, Rm, light_w):
    """body + wing layers for rays (local origin Ol / dir Dl, world dir Dw); returns LAY list and body hit t"""
    NR = len(Dl); T = wing_tex(quant=False if rig.get('shape', 'v2') == 'f8m' else None); SH = SHAPES[rig.get('shape', 'v2')]
    thit = sphere_trace(SH['sdf'], Ol, Dl, *SH['bound'], step=SH['step'], iters=160 if SH['step'] > 0.8 else 220)
    hb = np.nonzero(np.isfinite(thit))[0]
    Pb = Ol + thit[hb, None] * Dl[hb]
    e_ = 2e-3; Nl = np.stack([SH['sdf'](Pb + np.eye(3)[j] * e_) - SH['sdf'](Pb - np.eye(3)[j] * e_) for j in range(3)], -1)
    Nl /= np.linalg.norm(Nl, axis=1, keepdims=True) + 1e-12
    Nw = Nl @ pose.R.T; Vw = -Dw[hb]
    E = env; det = E['detail']; rp = rig_params(rig['spread'])
    if E.get('pillow', 0) > 0: Nw = nrm(Nw + E['pillow'] * Vw)   # painter's 'pillow' normals: flat interior, round edges
    if rig.get('shape', 'v2') == 'f8m': alb, back, tailm, eye, beak = albedo_f8m(Pb)
    else: alb, back, tailm, eye, beak = albedo_v2(Pb, Nl, det, 1.0 - rp['fade'], T)
    tv = float(rig.get('tv', 0.0)); st_top = None
    if tv > 0: alb, st_top = top_marks(Pb, alb, eye, beak, tv)
    glow_b = (1 - np.maximum(eye, beak))
    if rig.get('shape', 'v2') != 'f8m': back = np.maximum(back, tailm)
    ndv = np.clip((Nw * Vw).sum(-1), 0, 1)
    gn = E.get('glow_ndv', 0.4)
    emis = mixc_(E['glow_belly'], E['glow_back'], back) * (glow_b * ((1 - gn) + gn * ndv) * E['glow'])[:, None]
    if st_top is not None: emis = emis + azure[None] * (TOPV['glow'] * st_top)[:, None]
    amb = E['sky'] * (E['amb_sky'] * ((1 - E['hemi']) + E['hemi'] * (0.55 + 0.45 * Nw[:, 1])))[:, None] + E['gnd'] * (E['amb_gnd'] * np.clip(-Nw[:, 1], 0, 1))[:, None]
    lam = np.clip(Nw @ light_w, 0, 1)
    dif = E['key'] * (E['key_amp'] * lam)[:, None]
    rimb = E['key'] * (E['rim_bg'] * Rm[hb] * (1 - ndv) ** 6)[:, None]
    col_b = alb * (amb + dif) + emis + rimb * ((0.35 + 0.65 * (1 - beak)) * (1 - 0.5 * tailm))[:, None]
    if E['rim_key'] > 0:                               # bird.py: the edges facing the light catch it
        col_b += C('#E6F2FF') * (E['rim_key'] * smoothstep(0.25, 0.9, 1 - ndv) ** 1.5 * lam)[:, None]
    if det > 0:                                        # catchlight in the eye
        hv = nrm(light_w[None] + Vw); spec = np.clip((Nw * hv).sum(-1), 0, 1) ** 60
        col_b += C('#FFFFFF') * (det * 4.0 * eye * spec)[:, None]
    COLB = np.zeros((NR, 3)); COLB[hb] = col_b
    LAY = [(thit, np.isfinite(thit).astype(np.float64), COLB, np.zeros((NR, 3)))]
    for wf in wing_frames(rig['spread'], rig.get('flap', 0.0), SH['root']):
        if wf['fade'] <= 0: continue
        LAY += wing_layers(Ol, Dl, Dw, pose, wf, env, Rm, light_w, T)
    if rig.get('clip') is not None:                    # r30 续 14: cut at the water (y0, side +1: keep above, -1: keep below)
        y0, sd = rig['clip']; R1 = np.asarray(pose.R)[1]
        def keep(tl):
            tl_ = np.where(np.isfinite(tl), tl, 0.0); yw = pose.P[1] + pose.MU * ((Ol[None] + tl_[:, None] * Dl) @ R1)
            return ((yw - y0) * sd > 0).astype(np.float64)
        LAY = [(tl, a * keep(tl), c, ta) for (tl, a, c, ta) in LAY]
    if rig.get('form') is not None:                    # r30 续 18: the kingfisher forms beak first out of the glyphs (F6a): front 0 (beak) .. 1 (tail)
        fm = float(rig['form']); gold = hexlin('#FFB347').astype(np.float64)
        def fmask(tl):
            tl_ = np.where(np.isfinite(tl), tl, 0.0); Q = Ol[None] + tl_[:, None] * Dl
            return form_mask(1.0 - (Q[:, 2] - PZ0) / PK, -Q[:, 1] / PK, fm)
        out = []
        for i, (tl, a, c, ta) in enumerate(LAY):
            f_ = fmask(tl)
            if i == 0: c = c + gold[None] * (0.55 * 4 * f_ * (1 - f_))[:, None]
            out.append((tl, a * f_, c, ta))
        LAY = out
    return LAY, thit

def wing_layers(Ol, Dl, Dw, pose, wf, env, Rm, light_w, T):
    E = env; nn = wf['nu']; root, eu, ew = wf['root'], wf['eu'], wf['ew']
    den = Dl @ nn; tw = ((root - Ol) @ nn) / np.where(np.abs(den) < 1e-9, 1e-9, den)
    q = Ol + tw[:, None] * Dl - root; uu = q @ eu; ww = q @ ew
    hu, hw = wing_unbend(uu, ww, wf['beta'], wf['chord'])
    ok = (tw > 0) & (hu > WU0) & (hu < WU1) & (hw > WW0) & (hw < WW1)
    tx_, ty_ = (hu - WU0) * WRES, (WW1 - hw) * WRES
    s1 = samp(T['t1'], tx_, ty_); s2 = samp(T['t2'], tx_, ty_)
    a_w = np.clip(s1[:, 0], 0, 1) * ok * wf['fade']; Ly, sh, dist = s1[:, 1] * 8, s1[:, 2], s1[:, 3]
    covs, spots, marg = s2[:, 0], s2[:, 1], s2[:, 2]
    nuw = pose.R @ nn; facing_up = (Dw @ nuw) < 0
    nf = np.where(facing_up[:, None], nuw[None], -nuw[None])
    alb_w = np.where(facing_up[:, None], E['wing_up'][None], E['wing_dn'][None]) * (1 - 0.25 * sh[:, None])
    alb_w = mixc_(alb_w, cy_m * 0.9 + cy_l * 0.1, covs * 0.6)
    det = E['detail']
    if det > 0:                                        # bird.py: dark flight feathers, light coverts, margin, spots
        dl_ = C('#36B8E0') * covs[:, None] + C('#0F4A6E') * (1 - covs)[:, None]
        dl_ = mixc_(dl_, cy_l, marg); dl_ = dl_ * (1 - 0.25 * sh[:, None])
        dl_ = mixc_(dl_, C('#C9F7FF'), spots * 0.55)
        alb_w = mixc_(alb_w, np.where(facing_up[:, None], dl_, dl_ * 0.55 + cy_d * 0.2), det)
    amb_w = E['sky'] * (E['amb_sky'] * ((1 - E['hemi']) + E['hemi'] * (0.55 + 0.45 * nf[:, 1])))[:, None] + E['gnd'] * (E['amb_gnd'] * np.clip(-nf[:, 1], 0, 1))[:, None]
    lam = np.clip(nf @ light_w, 0, 1)
    dif_w = E['key'] * (E['key_amp'] * lam)[:, None]
    edge = np.exp(-dist / 0.022)
    col_w = alb_w * (amb_w + dif_w) + cy_m * ((0.045 + 0.03 * covs) * E['wing_glow'])[:, None] + E['key'] * (E['edge_bg'] * Rm * edge)[:, None]
    if E['rim_key'] > 0:
        col_w += C('#E6F2FF') * (E['rim_key'] * 0.8 * edge * lam)[:, None]
    tau = (0.035 * np.exp(-0.9 * np.maximum(Ly - 1, 0)) * (1 - 0.6 * sh) + 0.06 * edge)[:, None] * np.array([0.55, 0.9, 1.0])[None] * E['tau']
    tw = np.where(a_w > 0.002, tw, np.inf)
    return [(tw, a_w, col_w, tau)]

BIRD_CORNERS = np.array([[x, y, z] for x in (-2.8, 2.8) for y in (-1.6, 1.6) for z in (-2.7, 2.6)])

def render_bird(cam, pose, rig, env, bg, bg_soft, Rm_img, NS=4, pad=8.0, win=None, light_w=None):
    """composite the bird over bg (HDR, H x W x 3); bg_soft: blurred bg (light through feathers); Rm_img: H x W backlight.
    rig: spread (0 folded .. 1 open), flap (rad), shape ('v2' / 'f8m').  Returns (hdr, coverage, window)."""
    (X0, X1, Y0, Y1), Dw, PIX = ray_window(cam, pose, BIRD_CORNERS, pad, NS, win)
    bw, bh = X1 - X0, Y1 - Y0
    Dl = Dw @ pose.R; Ol = (cam.pos - pose.P) @ pose.R / pose.MU
    W_ = lambda img: img[Y0:Y1, X0:X1].reshape(bh * bw, -1)[PIX]
    Bg, Bs = W_(bg), W_(bg_soft); Rm = W_(Rm_img[..., None])[:, 0]
    if light_w is None: light_w = key_light(env, cam)
    LAY, thit = bird_layers(Ol, Dl, Dw, pose, rig, env, Bs, Rm, np.asarray(light_w, float))
    Lb, Tclr = composite(LAY, Bg, Bs)
    def pix_mean(v): return np.bincount(PIX, weights=v, minlength=bh * bw).reshape(bh, bw) / (NS * NS)
    out = bg.copy()
    out[Y0:Y1, X0:X1] = np.stack([pix_mean(Lb[:, m]) for m in range(3)], -1).astype(np.float32)
    cov = np.zeros(bg.shape[:2], np.float32); cov[Y0:Y1, X0:X1] = pix_mean(1 - Tclr)
    return out, cov, (X0, X1, Y0, Y1)

# ======================================================================== F8m check
def f8m_inputs():
    """run f8m.py's own code up to the bird (cached base, SS 1.333) and through the bird: returns dict with the camera,
    the pose, hdr before / after F8m's bird and the inputs the bird used"""
    src = open(os.path.join(HERE, 'f8m.py'), encoding='utf-8').read()
    i0 = src.index('# ---- the kingfisher at the apex.'); i1 = src.index('def bloom_bird(h):')
    argv0 = sys.argv; sys.argv = ['f8m.py', '1.333', os.path.join(OUTD, '_f8m_unused')]
    g = {'__name__': 'f8m_exec', '__file__': os.path.join(HERE, 'f8m.py')}
    try:
        exec(compile(src[:i0], 'f8m.py', 'exec'), g)
        before = g['hdr'].copy()
        exec(compile(src[i0:i1], 'f8m.py', 'exec'), g)
    finally: sys.argv = argv0
    return dict(cam=g['cam'], B0=g['B0'], RB=g['RB'], MU=g['MU'], SPREAD=g['SPREAD'], before=before, after=g['hdr'].copy(),
                hdr0=g['hdr0'], k=g['k'], MOON_AIR=g['MOON_AIR'], BMASK=g['BMASK'], win=(g['X0'], g['X1'], g['Y0'], g['Y1']))

def cmd_f8m():
    os.makedirs(OUTD, exist_ok=True)
    t0 = time.time(); I = f8m_inputs(); print('f8m.py up to the bird + its bird: %.1fs' % (time.time() - t0), flush=True)
    cam, k = I['cam'], I['k']
    pose = Pose(I['B0'], I['RB'][:, 2], I['RB'][:, 1], I['MU'])
    print('pose R err', np.abs(pose.R - I['RB']).max())
    bs = cv2.GaussianBlur(I['hdr0'], (0, 0), 4 * k); rm = cv2.GaussianBlur(I['hdr0'], (0, 0), 6 * k).mean(-1) / 20.0
    t1 = time.time()
    out, cov, win = render_bird(cam, pose, dict(spread=I['SPREAD'], shape='f8m'), ENV['F8m'], I['before'], bs, rm, NS=4, light_w=I['MOON_AIR'])
    print('ours %.1fs window %s (F8m %s)' % (time.time() - t1, win, I['win']), flush=True)
    X0, X1, Y0, Y1 = I['win']
    d = np.abs(out - I['after'])[Y0:Y1, X0:X1]
    print('|ours - F8m| in the bird window (HDR): max %.3g  mean %.3g  p99.9 %.3g' % (d.max(), d.mean(), np.percentile(d, 99.9)))
    print('coverage diff max %.3g' % np.abs(cov - I['BMASK']).max())
    disp = lambda h: finish(h * 1.05, bg_top='#000000', bg_bot='#000000', vignette=0.0, grain=0.0)
    a = disp(I['after'][Y0:Y1, X0:X1]); b = disp(out[Y0:Y1, X0:X1])
    dd = np.abs(a - b).max(-1)
    print('display diff (8-bit levels): max %.2f mean %.4f' % (dd.max() * 255, dd.mean() * 255))
    img = np.concatenate([a, b, np.clip(np.abs(a - b) * 20, 0, 1)], 1)
    save(cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST), os.path.join(OUTD, 'f8m_check.png'))
    # the v2 body (bird.py's profile) at the same pose and light: how much F8m's bird changes
    out2, cov2, _ = render_bird(cam, pose, dict(spread=I['SPREAD']), ENV['F8m'], I['before'], bs, rm, NS=4, light_w=I['MOON_AIR'])
    fin = lambda h: finish(h * 1.05, bg_top='#000000', bg_bot='#000000', vignette=0.30, grain=0.0, seed=3)
    full_a, full_b = fin(I['after']), fin(out2)
    ma, mb = I['BMASK'] > 0.5, cov2 > 0.5
    sA, sB = lab_stats(full_a, ma.astype(np.float32)), lab_stats(full_b, mb.astype(np.float32))
    iou = float((ma & mb).sum() / max((ma | mb).sum(), 1))
    print('F8m bird (1920 scale area): F8m %d px, v2 %d px, IoU %.2f | L %.1f / %.1f  C %.1f / %.1f  h %.0f / %.0f' % (
        ma.sum() / k / k, mb.sum() / k / k, iou, sA['L'], sB['L'], sA['C'], sB['C'], sA['h'], sB['h']))
    from final30_cmp import compare
    r = compare(cv2.resize(full_a, (1920, 1080), interpolation=cv2.INTER_AREA), cv2.resize(full_b, (1920, 1080), interpolation=cv2.INTER_AREA), 1.2, None)
    print('whole frame F8m vs v2: mean %.3f  tone d %.2f  L* d %.2f  C* d %.2f  pass %s' % (r['mean'], r['d_tone'], r['d_L'], r['d_C'], r['pass']))
    cx, cy = int(np.mean(np.nonzero(ma)[1])), int(np.mean(np.nonzero(ma)[0])); r_ = int(130 * k)
    crop = np.concatenate([full_a[cy - r_:cy + r_, cx - int(1.6 * r_):cx + int(1.6 * r_)], full_b[cy - r_:cy + r_, cx - int(1.6 * r_):cx + int(1.6 * r_)]], 1)
    save(cv2.resize(crop, None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC), os.path.join(OUTD, 'f8m_v2.png'))
    json.dump(dict(F8m=sA, v2=sB, iou=iou, frame=dict(mean=r['mean'], d_tone=r['d_tone'], d_L=r['d_L'], d_C=r['d_C'])), open(os.path.join(OUTD, 'f8m_v2.json'), 'w'), indent=1)
    return I, out

# ======================================================================== turnaround sheet
VIEWS = [('side', (1.0, 0.05, 0.0)), ('top', (0.0, 1.0, -0.02)), ('front 3/4', (0.75, 0.35, 0.85)), ('rear 3/4', (-0.7, 0.45, -0.75)),
         ('below', (0.35, -0.85, 0.25)), ('front', (0.0, 0.15, 1.0))]
def sheet_cam(vdir, dist=30.0, vfov=10.5, W=420, H=300, target=(0, 0.0, 0.0)):
    v = nrm(vdir); up = (0, 1, 0) if abs(v[1]) < 0.95 else (0, 0, 1)
    pos = np.asarray(target, float) + v * dist
    return Cam(pos, target=target, up=up, vfov=vfov, W=W, H=H)
def neutral_bg(W, H, top='#26304F', bot='#0E1224', amp=0.55):
    t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    return ((C(top) * (1 - t) + C(bot) * t) * amp * np.ones((1, W, 1))).astype(np.float32)
def label(img, text, xy=(8, 6), size=18, col=(235, 235, 245)):
    im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    d.text(xy, text, font=font(SERIF, size), fill=col); return np.asarray(im).astype(np.float32) / 255
def cmd_sheet_bird(env_name='sheet', spreads=(1.0, 0.6, 0.35, 0.15, 0.0), NS=3):
    os.makedirs(OUTD, exist_ok=True)
    env = ENV[env_name]; rows = []
    for sp in spreads:
        cells = []
        for name, vd in VIEWS:
            cam = sheet_cam(vd, target=(0, 0.0, -0.1)); bg = neutral_bg(cam.W, cam.H)
            out, cov, _ = render_bird(cam, Pose((0, 0, 0), (0, 0, 1), (0, 1, 0), 1.0), dict(spread=sp), env, bg, cv2.GaussianBlur(bg, (0, 0), 6), np.zeros(bg.shape[:2], np.float32), NS=NS)
            d = finish(bloom(out, 0.25), bg_top='#000000', bg_bot='#000000', vignette=0.0, grain=0.0)
            cells.append(label(d, '%s · spread %.2f' % (name, sp), size=15))
        rows.append(np.concatenate(cells, 1))
    img = np.concatenate(rows, 0)
    save(img, os.path.join(OUTD, 'sheet_bird_%s.png' % env_name)); print('sheet', img.shape)

# ======================================================================== fish: body
# fish9's side view (X 0 nose .. 1 tail-fork end, Y down) -> local z = FZ_NOSE - FL X, y = -FL Y (FL = 2.0 u = 0.78 m, the
# previz fish).  Elliptic sections between fish9's back and belly lines, laterally compressed (width / depth 0.4 .. 0.6).
# The body bends by a domain warp: the centre line moves sideways (swim, bend) or up / down (fish9's 'bend' arch).
FL, FZ_NOSE = 2.0, 0.90
def _fish_tables(n=640):
    import fish9
    P = fish9._poly(fish9.TOP[:-1] + [fish9.TOP[-1]] + fish9.BOT, 14); N = len(P)
    i0 = int(np.argmin(P[:, 0])); i1 = int(np.argmax(P[:, 0]))
    top = P[[(i0 + k) % N for k in range((i1 - i0) % N + 1)]]; bot = P[[(i1 + k) % N for k in range((i0 - i1) % N + 1)]]
    if top[:, 1].mean() > bot[:, 1].mean(): top, bot = bot, top          # top = the back (Y negative)
    top = top[np.argsort(top[:, 0])]; bot = bot[np.argsort(bot[:, 0])]
    X = np.linspace(max(0.0, P[i0, 0]), 0.93, n)
    Xc = np.minimum(X, P[i1, 0] - 0.002)
    yt = -FL * np.interp(Xc, top[:, 0], top[:, 1]); yb = -FL * np.interp(Xc, bot[:, 0], bot[:, 1])
    kw = np.interp(X, [0.0, 0.08, 0.25, 0.50, 0.75, 0.86, 0.93], [0.55, 0.62, 0.60, 0.52, 0.42, 0.38, 0.40])
    h = (yt - yb) / 2 * np.interp(X, [0.0, 0.83, 0.93], [1.0, 1.0, 0.22])         # past the peduncle: a short taper into the fin
    return FZ_NOSE - FL * X, (yt + yb) / 2, h, kw * h
FTZ, FTYC, FTH, FTW = [a[::-1].copy() for a in _fish_tables()]     # ascending z
FZ_LO, FZ_HI = FZ_NOSE - FL * 0.925, FZ_NOSE - FL * 0.004
def fish_sec(z):
    zc = np.clip(z, FZ_LO, FZ_HI)
    return np.interp(zc, FTZ, FTYC), np.maximum(np.interp(zc, FTZ, FTH), 0.012), np.maximum(np.interp(zc, FTZ, FTW), 0.008), zc

def fish_warp(p, rig):
    """bent space -> straight fish space (the centre line x_c(z), y_c(z))"""
    z = p[..., 2]; t = np.clip((FZ_NOSE - z) / FL, 0, 1.2)
    f = FL * 0.12 * t * t
    xc = rig.get('bend_x', 0.0) * f + rig.get('swim', 0.0) * FL * 0.06 * (t ** 1.6) * np.sin(2 * np.pi * (0.9 * t) - rig.get('phase', 0.0))
    yc = -rig.get('bend_y', 0.0) * f                    # fish9's bend: the tail arches down on the sprite (Y down) -> up / down
    q = p.copy(); q[..., 0] = p[..., 0] - xc; q[..., 1] = p[..., 1] - yc
    return q
def sd_fish_straight(q):
    yc, h, w, zc = fish_sec(q[..., 2])
    qx = q[..., 0] / w; qy = (q[..., 1] - yc) / h
    k0 = np.sqrt(qx * qx + qy * qy); k1 = np.sqrt((qx / w) ** 2 + (qy / h) ** 2)
    d = k0 * (k0 - 1.0) / np.maximum(k1, 1e-9); dz = np.abs(q[..., 2] - zc)
    return np.where(dz > 0, np.sqrt(np.maximum(d, 0) ** 2 + dz * dz), d)
FISH_BOUND = (np.array([0.0, 0.0, -0.1]), 1.40)

# ======================================================================== fish: textures (side-view coords X, Y as fish9)
FX0, FX1, FY0, FY1, FXRES = -0.03, 1.06, -0.27, 0.23, 1400
def fish_fin_textures():
    """median fins (dorsal, caudal, anal) and paired fins (pectoral, pelvic) in fish9's side view: RGBA (sRGB colour as
    fish9's fin(): body colour + rays at 0.7, alpha), one image each"""
    import fish9
    nx, ny = int((FX1 - FX0) * FXRES), int((FY1 - FY0) * FXRES)
    U = lambda p: ((p[0] - FX0) * FXRES, (p[1] - FY0) * FXRES)
    def fin(pts, col, alpha, rays):
        lay = Image.new('RGBA', (nx, ny), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        poly = [U(p) for p in fish9._poly(pts, 10)]
        d.polygon(poly, fill=col + (alpha,))
        P = np.asarray(pts); b0 = P[0]; b1 = P[-1]
        for k in range(rays):
            t = (k + 0.5) / rays; bp = b0 * (1 - t) + b1 * t
            j = min(len(P) - 2, max(1, int(round(1 + t * (len(P) - 3)))))
            d.line([U(bp), U(P[j] * 0.92 + bp * 0.08)], fill=tuple(int(c * 0.7) for c in col) + (min(255, alpha + 50),), width=max(1, int(FXRES * 0.0022)))
        return lay
    med = Image.new('RGBA', (nx, ny), (0, 0, 0, 0))
    for lay in (fin(fish9.DORSAL, (40, 150, 200), 150, 8), fin(fish9.CAUDAL, (34, 140, 196), 175, 12), fin(fish9.ANAL, (236, 128, 52), 150, 6)):
        med.alpha_composite(lay)
    par = Image.new('RGBA', (nx, ny), (0, 0, 0, 0))
    for lay in (fin(fish9.PELV, (240, 140, 60), 160, 5), fin(fish9.PECT, (246, 150, 64), 175, 6)):
        par.alpha_composite(lay)
    return np.asarray(med).astype(np.float32) / 255, np.asarray(par).astype(np.float32) / 255

GLYPH_PX, GLYPH_CELL = 100, 128
def glyph_atlas(text):
    """one 128 px cell per character (em 100 px, centred as PIL anchor 'mm'): R = glyph, G = blurred (ink under it),
    B = wide blur (gold glow)"""
    n = len(text); A = np.zeros((GLYPH_CELL, GLYPH_CELL * n, 3), np.float32)
    f = font(SERIF, GLYPH_PX)
    for k, ch in enumerate(text):
        im = Image.new('L', (GLYPH_CELL, GLYPH_CELL), 0); ImageDraw.Draw(im).text((GLYPH_CELL / 2, GLYPH_CELL / 2), ch, font=f, fill=255, anchor='mm')
        g = np.asarray(im).astype(np.float32) / 255
        A[:, k * GLYPH_CELL:(k + 1) * GLYPH_CELL, 0] = g
        A[:, k * GLYPH_CELL:(k + 1) * GLYPH_CELL, 1] = cv2.GaussianBlur(g, (0, 0), 2.2)
        A[:, k * GLYPH_CELL:(k + 1) * GLYPH_CELL, 2] = cv2.GaussianBlur(g, (0, 0), 7.0)
    return A
FISH_TEXT = '出玉门关后玄奘独行穿越莫贺延碛四夜五日滴水未进'
N_FLANK = 14
def flank_slots():
    """fish9's 14 slots along the lateral line: X, Y, em size (X units), brightness"""
    t = np.arange(N_FLANK) / (N_FLANK - 1)
    return 0.23 + t * 0.56, -0.004 + 0.012 * np.sin(t * 3.0) - 0.004, 0.036 * (1 - 0.45 * t), 0.95 - 0.3 * t
_FT = {}
def fish_tex(quant=None):
    quant = QUANT if quant is None else quant
    key = 'q' if quant else 'f'
    if key not in _FT:
        if quant and os.path.exists(os.path.join(PUB, 'chars_fin_med.png')):
            al = _png('chars_fin_alpha.png')
            _FT[key] = dict(med=np.dstack([_png('chars_fin_med.png'), al[..., 0]]), par=np.dstack([_png('chars_fin_par.png'), al[..., 1]]),
                            glyph=_png('chars_glyph.png'))
        else:
            med, par = fish_fin_textures(); _FT[key] = dict(med=med, par=par, glyph=glyph_atlas(FISH_TEXT[:N_FLANK]))
    return _FT[key]

def flank_glyphs(X, Y, side, T):
    """the 字迹 on the flank: (glyph, ink, glow) at side-view coords; side +1: head-to-tail, -1: tail-to-head (read upright
    from either side, as fish9's mirror_text)"""
    xs, ys, hs, br = flank_slots(); out = np.zeros((len(X), 3), np.float32)
    k0 = np.clip(np.round((X - xs[0]) / (xs[1] - xs[0])).astype(int), 0, N_FLANK - 1)
    for dk in (-1, 0, 1):
        k = np.clip(k0 + dk, 0, N_FLANK - 1)
        u = (X - xs[k]) / hs[k] * side; v = (Y - ys[k]) / hs[k]
        inside = (np.abs(u) < 0.62) & (np.abs(v) < 0.62)
        ch = np.where(side > 0, k, N_FLANK - 1 - k)
        px = ch * GLYPH_CELL + (0.5 + u * GLYPH_PX / GLYPH_CELL) * GLYPH_CELL; py = (0.5 + v * GLYPH_PX / GLYPH_CELL) * GLYPH_CELL
        g = samp(T['glyph'], px - 0.5, py - 0.5) * (inside * br[k])[:, None]
        out = np.maximum(out, g)
    return out

def fish_albedo(X, Y, side, T, mouth_open=0.0):
    """fish9's colours (sRGB, then linear) at side-view coords; returns linear albedo, glyph (glow) amount, eye mask"""
    H_ = lambda h: hexs(h).astype(np.float64)
    split = 0.012 + 0.02 * np.clip(X, 0, 1)
    tb = np.clip((Y - split) / 0.05 + 0.5, 0, 1)
    tback = np.clip(-Y / 0.12, 0, 1)
    back = H_('#2FC0E8') * (1 - tback[:, None] ** 0.8) + H_('#0A4F86') * (tback[:, None] ** 0.8)
    bl = np.clip((Y - 0.03) / 0.08, 0, 1)[:, None]
    belly = H_('#E8701E') * (1 - bl) + H_('#FFB25A') * bl
    col = back * (1 - tb[:, None]) + belly * tb[:, None]
    sheen = 0.5 + 0.5 * np.sin(X * 46 + Y * 18)
    col = col + H_('#9AF4FF') * (0.10 * sheen * (1 - tb) * np.clip(1 - tback * 1.2, 0, 1))[:, None]
    sx, sy = X * 70, Y * 70 + 0.5 * np.sin(X * 35)
    cell = np.hypot((sx % 1) - 0.5, (sy % 1) - 0.0)
    scl = np.clip(1 - np.abs(cell - 0.48) / 0.08, 0, 1) * np.clip((X - 0.18) / 0.06, 0, 1) * np.clip((0.84 - X) / 0.05, 0, 1)
    col = col * (1 - 0.10 * scl[:, None])
    def ell(cx, cy, rx, ry, soft=0.25):
        d = np.hypot((X - cx) / rx, (Y - cy) / ry); return np.clip((1 - d) / soft, 0, 1)
    for m, c in ((ell(0.125, 0.012, 0.050, 0.030), '#F08A2C'), (ell(0.07, 0.042, 0.055, 0.022) * np.clip((Y - 0.018) / 0.02, 0, 1), '#F4F1E6'),
                 (ell(0.178, -0.022, 0.011, 0.014), '#EAF6F4')):
        col = col * (1 - m[:, None]) + H_(c) * m[:, None]
    crown = np.clip((-Y - 0.01) / 0.03, 0, 1) * np.clip((0.2 - X) / 0.05, 0, 1)
    col = col * (1 - 0.5 * crown[:, None]) + H_('#1E8FCB') * (0.5 * crown)[:, None]
    gill = np.clip(1 - np.abs(np.hypot((X - 0.10) / 1.0, (Y - 0.005) / 1.35) - 0.088) / 0.004, 0, 1) * (X > 0.12) * (np.abs(Y) < 0.08)
    col = col * (1 - 0.35 * gill[:, None])
    # mouth line, eye (gold ring, pupil, highlight)
    a_, b_ = np.array([0.0, 0.004]), np.array([0.045, 0.012 + mouth_open])
    tt = np.clip(((X - a_[0]) * (b_[0] - a_[0]) + (Y - a_[1]) * (b_[1] - a_[1])) / ((b_ - a_) ** 2).sum(), 0, 1)
    dm = np.hypot(X - (a_[0] + tt * (b_[0] - a_[0])), Y - (a_[1] + tt * (b_[1] - a_[1])))
    mth = smoothstep(0.0032, 0.0018, dm) * 0.86
    col = col * (1 - mth[:, None]) + H_('#3C1E14') * mth[:, None]
    er = 0.021; de = np.hypot(X - 0.072, Y + 0.018)
    ring = smoothstep(er * 1.25 + 0.0015, er * 1.25 - 0.0015, de); pup = smoothstep(er + 0.0012, er - 0.0012, de)
    col = col * (1 - ring[:, None]) + H_('#ECC878') * ring[:, None]
    col = col * (1 - pup[:, None]) + H_('#0C0E14') * pup[:, None]
    hl = smoothstep(1.05, 0.9, np.hypot((X - (0.072 - 0.30 * er)) / (0.25 * er), (Y - (-0.018 - 0.40 * er)) / (0.25 * er)))
    col = col * (1 - hl[:, None]) + H_('#F0FAFF') * hl[:, None]
    g = flank_glyphs(X, Y, side, T)
    body = smoothstep(0.86, 0.80, X)                   # no glyphs past the peduncle
    ink = g[:, 1] * body
    col = col * (1 - 0.55 * ink[:, None]) + H_('#7A4A10') * (0.55 * ink)[:, None]
    return np.clip(col, 0, 1) ** 2.2, g[:, 0] * body, g[:, 2] * body, np.maximum(ring, pup)

FISH_ENV = {
    # fish9's own baked look (no water): flank 0.80 .. 1.0 lit, a moonlit rim along the back
    'paint': dict(amb_top=1.0, amb_bot=0.80, key_amp=0.0, key_dir=(0, 1.0, 0), rim=0.75, rim_col=hexlin('#DFFBFF').astype(np.float64),
                  gold=1.0, fin_lit=1.0, tint=np.ones(3), fog=np.zeros(3)),
}
def fish_env(name, **kw):
    e = dict(FISH_ENV[name]); e.update(kw); return e

# ======================================================================== fish: render
PECT_ANG, PELV_ANG = math.radians(62), math.radians(34)
def _paired_frames(rig):
    """pectoral / pelvic fins: planes through their base on the body side, swung out from the flank"""
    import fish9
    out = []
    for pts, ang in ((fish9.PECT, PECT_ANG), (fish9.PELV, PELV_ANG)):
        P = np.asarray(pts, float); b0, b1 = P[0], P[-1]; bc = (b0 + b1) / 2
        a1 = (b1 - b0) / np.linalg.norm(b1 - b0); a2 = np.array([-a1[1], a1[0]])
        if (P.mean(0) - bc) @ a2 < 0: a2 = -a2
        for side in (1.0, -1.0):
            z, y = FZ_NOSE - FL * bc[0], -FL * bc[1]
            yc, h, w, _ = fish_sec(np.array(z)); x = side * float(w * np.sqrt(np.clip(1 - ((y - yc) / h) ** 2, 0, 1)))
            A1 = np.array([0.0, -a1[1], -a1[0]]); A1 /= np.linalg.norm(A1)          # (X, Y) -> (z, y) = (-FL X, -FL Y)
            A2s = np.array([0.0, -a2[1], -a2[0]]); A2s /= np.linalg.norm(A2s)
            A2 = math.cos(ang) * A2s + math.sin(ang) * np.array([side, 0, 0])
            bb = (P[:, 0].min() - 0.01, P[:, 1].min() - 0.01, P[:, 0].max() + 0.01, P[:, 1].max() + 0.01)
            out.append(dict(O=np.array([x, y, z]), A1=A1, A2=A2 / np.linalg.norm(A2), b=bc, a1=a1, a2=a2, side=side, bb=bb))
    return out

def form_mask(X, Y, front):
    """how formed the fish is at its side-view coords (X 0 nose .. 1 tail): the front sweeps nose -> tail, a ragged edge (F8w's form)"""
    nzz = 0.5 + 0.25 * np.sin(37 * X + 11 * Y) + 0.25 * np.sin(23 * X - 41 * Y + 1.7)
    return smoothstep(front + 0.18, front - 0.18, X + 0.16 * (nzz - 0.5))
def fish_layers(Ol, Dl, Dw, pose, rig, env, light_w):
    NR = len(Dl); T = fish_tex(); E = env
    sdf = lambda p: sd_fish_straight(fish_warp(p, rig))
    lip = 1.0 + 0.6 * abs(rig.get('bend_x', 0.0)) + 0.6 * abs(rig.get('bend_y', 0.0)) + 0.3 * rig.get('swim', 0.0)
    thit = sphere_trace(sdf, Ol, Dl, *FISH_BOUND, step=0.7 / lip, iters=260, eps=1.0e-3)
    hb = np.nonzero(np.isfinite(thit))[0]
    Pb = Ol + thit[hb, None] * Dl[hb]
    e_ = 1.5e-3; Nl = np.stack([sdf(Pb + np.eye(3)[j] * e_) - sdf(Pb - np.eye(3)[j] * e_) for j in range(3)], -1)
    Nl /= np.linalg.norm(Nl, axis=1, keepdims=True) + 1e-12
    Nw = Nl @ pose.R.T; Vw = -Dw[hb]
    Q = fish_warp(Pb, rig)
    X = (FZ_NOSE - Q[:, 2]) / FL; Y = -Q[:, 1] / FL; side = np.where(Q[:, 0] >= 0, 1.0, -1.0)
    alb, gl, glow, eye = fish_albedo(X, Y, side, T, rig.get('mouth', 0.0))
    fm = rig.get('form')                               # r30 续 14: the fish forms head first (F8w): front 0 (nose) .. 1 (tail)
    ndv = np.clip((Nw * Vw).sum(-1), 0, 1)
    up = np.clip(Nl[:, 1], -1, 1)
    amb = E['amb_bot'] + (E['amb_top'] - E['amb_bot']) * smoothstep(-0.6, 0.5, up)
    lam = np.clip(Nw @ np.asarray(E['key_dir'] if light_w is None else light_w, float), 0, 1)
    col = alb * (amb + E['key_amp'] * lam)[:, None]
    col += E['rim_col'] * (E['rim'] * smoothstep(0.55, 0.95, 1 - ndv) * smoothstep(0.1, 0.6, up))[:, None]
    gold = hexlin('#FFB347').astype(np.float64)
    col += gold * ((gl * 0.75 + glow * 0.9) * E['gold'])[:, None]
    col = col * E['tint'][None] + E['fog'][None]
    AB = np.isfinite(thit).astype(np.float64)
    if fm is not None:
        f_ = form_mask(X, Y, fm); col = col + gold * (0.55 * 4 * f_ * (1 - f_) * E['gold'])[:, None]; AB[hb] = AB[hb] * (0.12 + 0.88 * f_)
    COLB = np.zeros((NR, 3)); COLB[hb] = col
    LAY = [(thit, AB, COLB, np.zeros((NR, 3)))]
    # median fins: the (bent) median surface x = x_c(z); Newton on t from the straight plane x = 0
    den = np.where(np.abs(Dl[:, 0]) < 1e-9, 1e-9, Dl[:, 0]); t = -Ol[0] / den
    for _ in range(6):
        p = Ol + t[:, None] * Dl; f = fish_warp(p, rig)[:, 0]
        p2 = Ol + (t + 1e-4)[:, None] * Dl; f2 = fish_warp(p2, rig)[:, 0]
        df = (f2 - f) / 1e-4; t = t - f / np.where(np.abs(df) < 1e-9, 1e-9, df)
    p = Ol + t[:, None] * Dl; Qm = fish_warp(p, rig)
    Xm = (FZ_NOSE - Qm[:, 2]) / FL; Ym = -Qm[:, 1] / FL
    s_ = samp(T['med'], (Xm - FX0) * FXRES - 0.5, (Ym - FY0) * FXRES - 0.5)
    oc = Ol - FISH_BOUND[0]; bq = Dl @ oc; disc = bq * bq - (oc @ oc - FISH_BOUND[1] ** 2)          # converged, inside the bounds
    sq = np.sqrt(np.maximum(disc, 0)); inb = (disc > 0) & (t >= -bq - sq) & (t <= -bq + sq)
    ok = (t > 0) & (Xm > FX0) & (Xm < FX1) & (Ym > FY0) & (Ym < FY1) & (np.abs(Qm[:, 0]) < 1e-4) & inb
    a = s_[:, 3] * ok
    if fm is not None: a = a * (0.12 + 0.88 * form_mask(Xm, Ym, fm))
    cm = (s_[:, :3] ** 2.2) * (E['fin_lit'] * 0.92) * E['tint'][None] + E['fog'][None]
    LAY.append((np.where(a > 0.003, t, np.inf), a, cm, np.zeros((NR, 3))))
    # paired fins
    for fr in _paired_frames(rig):
        O = fr['O'].copy(); O[:2] += O[:2] - fish_warp(O[None], rig)[0, :2]          # rides on the bent body
        nn = np.cross(fr['A1'], fr['A2']); dn = Dl @ nn
        tp = ((O - Ol) @ nn) / np.where(np.abs(dn) < 1e-9, 1e-9, dn)
        q = Ol + tp[:, None] * Dl - O; al1 = q @ fr['A1'] / FL; al2 = q @ fr['A2'] / FL
        XY = fr['b'][None] + al1[:, None] * fr['a1'][None] + al2[:, None] * fr['a2'][None]
        s_ = samp(T['par'], (XY[:, 0] - FX0) * FXRES - 0.5, (XY[:, 1] - FY0) * FXRES - 0.5)
        ok = (tp > 0) & (al2 > -0.002) & (XY[:, 0] > fr['bb'][0]) & (XY[:, 0] < fr['bb'][2]) & (XY[:, 1] > fr['bb'][1]) & (XY[:, 1] < fr['bb'][3])
        a = s_[:, 3] * ok
        if fm is not None: a = a * (0.12 + 0.88 * form_mask(XY[:, 0], XY[:, 1], fm))
        cp = (s_[:, :3] ** 2.2) * (E['fin_lit'] * 0.95) * E['tint'][None] + E['fog'][None]
        LAY.append((np.where(a > 0.003, tp, np.inf), a, cp, np.zeros((NR, 3))))
    return LAY, thit

FISH_CORNERS = np.array([[x, y, z] for x in (-0.6, 0.6) for y in (-0.6, 0.6) for z in (-1.25, 1.0)])
def render_fish(cam, pose, rig, env, bg, NS=4, pad=6.0, win=None, light_w=None):
    """composite the fish over bg (HDR).  rig: bend_x / bend_y (fish9 'bend'), swim (amplitude), phase, mouth."""
    (X0, X1, Y0, Y1), Dw, PIX = ray_window(cam, pose, FISH_CORNERS, pad, NS, win)
    bw, bh = X1 - X0, Y1 - Y0
    Dl = Dw @ pose.R; Ol = (cam.pos - pose.P) @ pose.R / pose.MU
    W_ = lambda img: img[Y0:Y1, X0:X1].reshape(bh * bw, -1)[PIX]
    Bg = W_(bg)
    LAY, thit = fish_layers(Ol, Dl, Dw, pose, rig, env, light_w)
    Lb, Tclr = composite(LAY, Bg, Bg)
    def pix_mean(v): return np.bincount(PIX, weights=v, minlength=bh * bw).reshape(bh, bw) / (NS * NS)
    out = bg.copy()
    out[Y0:Y1, X0:X1] = np.stack([pix_mean(Lb[:, m]) for m in range(3)], -1).astype(np.float32)
    cov = np.zeros(bg.shape[:2], np.float32); cov[Y0:Y1, X0:X1] = pix_mean(1 - Tclr)
    return out, cov, (X0, X1, Y0, Y1)

# ======================================================================== 2D painter vs 3D (same view, light, size, post)
def lab_stats(disp, mask):
    """median L*, mean chroma C*, mean hue (deg) of display pixels under mask"""
    lab = cv2.cvtColor(np.clip(disp, 0, 1).astype(np.float32), cv2.COLOR_RGB2Lab)
    m = mask > 0.5
    if m.sum() < 10: return dict(L=float('nan'), C=float('nan'), h=float('nan'), n=int(m.sum()))
    L, a, b = lab[..., 0][m], lab[..., 1][m], lab[..., 2][m]
    return dict(L=float(np.median(L)), C=float(np.mean(np.hypot(a, b))), h=float(np.degrees(np.arctan2(b.mean(), a.mean())) % 360), n=int(m.sum()))
BIRD_CASES = {
    # name: (painter, painter kwargs, view, 3D rig, env overrides, post gain, keyframe crop file, crop box)
    'F6a': ('side', dict(angle_deg=-38, wing='raised', wing_raise=24), dict(flip=False), dict(spread=0.85, flap=1.75), dict(), 1.0),
    'F6b': ('top', dict(angle_deg=-30, spread=0.62, fold=0.85), dict(), dict(spread=0.35), dict(key_cam=(-0.45, 0.55, 0.70), amb_sky=0.35, key_amp=0.8, glow_belly=am_m * 0.10, glow_back=cy_l * 0.12), 1.0),
    'F7': ('top', dict(angle_deg=-90, spread=0.0, fold=0.0, glow=0.8), dict(), dict(spread=0.0), dict(key_cam=(-0.45, 0.55, 0.70), amb_sky=0.35, key_amp=0.8, glow=0.8, glow_belly=am_m * 0.10, glow_back=cy_l * 0.12), 0.62),
    'F8w': ('side', dict(angle_deg=-72, wing='folded', glow=1.2, light=(0.6, -0.6, -0.25)), dict(flip=True), dict(spread=0.0), dict(key_cam=(0.6, 0.6, -0.25), glow=1.2), 1.0),
}
def painter_bird(kind, S, kw, flip=False):
    import bird
    if kind == 'side':
        kw = dict(kw); col, al, M, info = bird.kingfisher(S, flip=flip, ss=3, **kw); ref = M[:, :2] @ np.array([0.45, 0.0]) + M[:, 2]
    else:
        col, al, M, info = bird.kingfisher_top(S, ss=3, **kw); ref = info['center']
    return col, al, ref
def view3d(kind, a_deg, flip, S, W, H, ref_xy):
    """camera + pose so the 3D bird matches the painter's view: same angle, size (S px per painter unit), anchor"""
    a = math.radians(a_deg); vf = 8.0; F = (H / 2) / math.tan(math.radians(vf / 2))
    if kind == 'side':
        k = PK; zc = PZ0 + PK * 0.45
        if not flip: Fv, Uv, cpos = np.array([0, -math.sin(a), math.cos(a)]), np.array([0, math.cos(a), math.sin(a)]), np.array([-1.0, 0, 0])
        else: Fv, Uv, cpos = np.array([0, math.sin(a), math.cos(a)]), np.array([0, math.cos(a), -math.sin(a)]), np.array([1.0, 0, 0])
        up = (0, 1, 0)
    else:
        k = 4.577; zc = -1.85 + k * (0.45 - 0.065)
        Fv, Uv, cpos = np.array([-math.sin(a), 0, math.cos(a)]), np.array([0, 1.0, 0]), np.array([0, 1.0, 0])
        up = (1, 0, 0)
    d = k * F / S
    pose = Pose((0, 0, 0), Fv, Uv, 1.0)
    anchor = pose.l2w(np.array([0, 0, zc]))
    cam = Cam(anchor + cpos * d, target=anchor, up=up, vfov=vf, W=W, H=H)
    # shift so the anchor lands on ref_xy (translate the bird in the image plane)
    dx, dy = (ref_xy[0] - W / 2) / F * d, (ref_xy[1] - H / 2) / F * d
    pose.P = pose.P + cam.r * dx - cam.u * dy
    return cam, pose
def cmd_vs2d_bird(names=None, S=300, W=720, H=520, NS=3):
    os.makedirs(OUTD, exist_ok=True); rows = []; stats = {}
    for name in (names or list(BIRD_CASES)):
        kind, pkw, vopt, rig, eo, gain = BIRD_CASES[name]
        flip = vopt.get('flip', False)
        bg = neutral_bg(W, H, '#26304F', '#0E1224', 0.55)
        col, al, ref = painter_bird(kind, S, pkw, flip)
        h_, w_ = al.shape; ox, oy = int(round(W / 2 - ref[0])), int(round(H / 2 - ref[1]))
        A = bg.copy(); m2 = np.zeros((H, W), np.float32)
        y0, x0 = max(0, oy), max(0, ox); y1, x1 = min(H, oy + h_), min(W, ox + w_)
        sub_a = al[y0 - oy:y1 - oy, x0 - ox:x1 - ox]; sub_c = col[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
        A[y0:y1, x0:x1] = A[y0:y1, x0:x1] * (1 - sub_a[..., None]) + sub_c * gain; m2[y0:y1, x0:x1] = sub_a
        cam, pose = view3d(kind, pkw.get('angle_deg', 0.0), flip, S, W, H, (W / 2, H / 2))
        env = env_get('paint', **eo)
        B, m3, _ = render_bird(cam, pose, rig, env, bg, cv2.GaussianBlur(bg, (0, 0), 6), np.zeros((H, W), np.float32), NS=NS)
        if gain != 1.0: B = bg + (B - bg) * gain
        post = lambda h: finish(bloom(h, 0.5), bg_top='#000000', bg_bot='#000000', vignette=0.0, grain=0.0)
        dA, dB = post(A), post(B)
        sA, sB = lab_stats(dA, m2), lab_stats(dB, m3)
        inter = ((m2 > 0.5) & (m3 > 0.5)).sum(); union = ((m2 > 0.5) | (m3 > 0.5)).sum()
        stats[name] = dict(painter=sA, model=sB, iou=float(inter / max(union, 1)), area=(int((m2 > 0.5).sum()), int((m3 > 0.5).sum())))
        print('%-4s painter L %.1f C %.1f h %.0f | 3D L %.1f C %.1f h %.0f | IoU %.2f  area %d / %d' % (
            name, sA['L'], sA['C'], sA['h'], sB['L'], sB['C'], sB['h'], stats[name]['iou'], *stats[name]['area']), flush=True)
        rows.append(np.concatenate([label(dA, name + ' · 2D (bird.py)', size=16), label(dB, name + ' · 3D', size=16)], 1))
    img = np.concatenate(rows, 0); save(img, os.path.join(OUTD, 'vs2d_bird.png'))
    json.dump(stats, open(os.path.join(OUTD, 'vs2d_bird.json'), 'w'), indent=1)
    return stats

def cmd_vs2d_fish(Lpx=560, W=760, H=380, NS=3):
    import fish9
    os.makedirs(OUTD, exist_ok=True); rows = []; stats = {}
    for name, mirror in (('fish · head left (+x flank)', False), ('fish · head right (-x flank)', True)):
        bg = neutral_bg(W, H, '#1B4E5C', '#0B2530', 0.5)
        F = fish9.fish_sprite(Lpx, drift=0, seed=3, mirror_text=mirror)
        A = bg.copy()
        nose = (W / 2 - Lpx / 2, H / 2) if not mirror else (W / 2 + Lpx / 2, H / 2)
        wa, _ = fish9.place(A, F, nose, 180.0 if mirror else 0.0, Lpx, flip=mirror, gold=1.0)
        vf = 8.0; Fp = (H / 2) / math.tan(math.radians(vf / 2)); d = FL * Fp / Lpx
        cpos = np.array([-1.0, 0, 0]) if mirror else np.array([1.0, 0, 0])
        anchor = np.array([0, 0, FZ_NOSE - FL * 0.5])
        cam = Cam(anchor + cpos * d, target=anchor, up=(0, 1, 0), vfov=vf, W=W, H=H)
        B, m3, _ = render_fish(cam, Pose((0, 0, 0), (0, 0, 1), (0, 1, 0), 1.0), dict(), fish_env('paint'), bg, NS=NS)
        post = lambda h: finish(bloom(h, 0.3), bg_top='#000000', bg_bot='#000000', vignette=0.0, grain=0.0)
        dA, dB = post(A), post(B)
        sA, sB = lab_stats(dA, wa), lab_stats(dB, m3)
        inter = ((wa > 0.5) & (m3 > 0.5)).sum(); union = ((wa > 0.5) | (m3 > 0.5)).sum()
        stats[name] = dict(painter=sA, model=sB, iou=float(inter / max(union, 1)))
        print('%-28s painter L %.1f C %.1f h %.0f | 3D L %.1f C %.1f h %.0f | IoU %.2f' % (name, sA['L'], sA['C'], sA['h'], sB['L'], sB['C'], sB['h'], stats[name]['iou']), flush=True)
        rows.append(np.concatenate([label(dA, '2D (fish9)', size=16), label(dB, '3D', size=16)], 1))
    save(np.concatenate(rows, 0), os.path.join(OUTD, 'vs2d_fish.png'))
    json.dump(stats, open(os.path.join(OUTD, 'vs2d_fish.json'), 'w'), indent=1)
FISH_VIEWS = [('side', (1.0, 0.0, 0.0)), ('top', (0.0, 1.0, 0.02)), ('front 3/4', (0.7, 0.3, 0.8)), ('rear 3/4', (-0.6, 0.35, -0.75)),
              ('below', (0.3, -0.9, 0.2)), ('front', (0.05, 0.1, 1.0))]
def cmd_sheet_fish(NS=3):
    os.makedirs(OUTD, exist_ok=True); rows = []
    for rig in (dict(), dict(bend_x=0.6), dict(swim=1.0, phase=0.0), dict(bend_y=0.30)):
        cells = []
        for name, vd in FISH_VIEWS:
            cam = sheet_cam(vd, dist=14.0, vfov=10.5, target=(0, 0.0, -0.1)); bg = neutral_bg(cam.W, cam.H, '#1B4E5C', '#0B2530', 0.5)
            out, cov, _ = render_fish(cam, Pose((0, 0, 0), (0, 0, 1), (0, 1, 0), 1.0), rig, fish_env('paint'), bg, NS=NS)
            d = finish(bloom(out, 0.3), bg_top='#000000', bg_bot='#000000', vignette=0.0, grain=0.0)
            cells.append(label(d, '%s · %s' % (name, ', '.join('%s %.2g' % kv for kv in rig.items()) or 'rest'), size=15))
        rows.append(np.concatenate(cells, 1))
    img = np.concatenate(rows, 0); save(img, os.path.join(OUTD, 'sheet_fish.png')); print('sheet', img.shape)

# ======================================================================== export for the GPU (chars.ts)
def cmd_export():
    os.makedirs(PUB, exist_ok=True)
    def png(name, img):
        img = np.clip(np.asarray(img, np.float32), 0, 1)
        u8 = (img * 255 + 0.5).astype(np.uint8)
        cv2.imwrite(os.path.join(PUB, name), u8 if u8.ndim == 2 else cv2.cvtColor(u8, cv2.COLOR_RGB2BGR))
        print('  %-22s %s %6.0f KB' % (name, u8.shape, os.path.getsize(os.path.join(PUB, name)) / 1024))
    t1, t2 = wing_textures(); fold = fold_texture(); med, par = fish_fin_textures(); gl = glyph_atlas(FISH_TEXT[:N_FLANK])
    png('chars_wing_a.png', t1[..., :3]); png('chars_wing_b.png', np.dstack([np.minimum(t1[..., 3] / 0.25, 1), t2[..., 0], t2[..., 1]]))
    png('chars_wing_c.png', np.dstack([t2[..., 2], np.zeros_like(t2[..., 2]), np.zeros_like(t2[..., 2])]))
    png('chars_fold.png', np.clip(fold[..., :3], 0, 1) ** (1 / 2.2)); png('chars_fold_a.png', fold[..., 3])
    png('chars_fin_med.png', med[..., :3]); png('chars_fin_par.png', par[..., :3])
    png('chars_fin_alpha.png', np.dstack([med[..., 3], par[..., 3], np.zeros_like(med[..., 3])]))
    png('chars_glyph.png', gl)
    xs, ys, hs, br = flank_slots()
    J = dict(
        bird=dict(PK=PK, PZ0=PZ0, loft=dict(z0=float(LZ[0]), z1=float(LZ[-1]), n=len(LZ), yc=LYC.round(6).tolist(), h=LH.round(6).tolist(), w=LW.round(6).tolist()),
                  Z_LO=Z_LO, Z_HI=Z_HI, beak=BK, tail=TL2, bound=dict(c=SHAPES['v2']['bound'][0].tolist(), r=SHAPES['v2']['bound'][1]),
                  root=SHAPES['v2']['root'].tolist(), step=SHAPES['v2']['step'],
                  wing=dict(u0=WU0, u1=WU1, w0=WW0, w1=WW1, res=WRES, wrist=W0.tolist(), ub0=UB0, ub1=UB1, size=[t1.shape[1], t1.shape[0]]),
                  fold=dict(u0=FU0, u1=FU1, v0=FV0, v1=FV1, res=FRES, size=[fold.shape[1], fold.shape[0]])),
        fish=dict(FL=FL, FZ_NOSE=FZ_NOSE, table=dict(z0=float(FTZ[0]), z1=float(FTZ[-1]), n=len(FTZ), yc=FTYC.round(6).tolist(), h=FTH.round(6).tolist(), w=FTW.round(6).tolist()),
                  FZ_LO=FZ_LO, FZ_HI=FZ_HI, bound=dict(c=FISH_BOUND[0].tolist(), r=FISH_BOUND[1]),
                  tex=dict(x0=FX0, x1=FX1, y0=FY0, y1=FY1, res=FXRES, size=[med.shape[1], med.shape[0]]),
                  glyph=dict(px=GLYPH_PX, cell=GLYPH_CELL, n=N_FLANK, xs=xs.tolist(), ys=ys.tolist(), hs=hs.tolist(), br=br.tolist(), text=FISH_TEXT[:N_FLANK]),
                  paired=[dict(O=f['O'].tolist(), A1=f['A1'].tolist(), A2=f['A2'].tolist(), b=f['b'].tolist(), a1=f['a1'].tolist(), a2=f['a2'].tolist(), bb=list(f['bb'])) for f in _paired_frames({})]))
    J['env'] = dict(bird={k: _jsonable(v) for k, v in ENV.items()}, fish={k: _jsonable(v) for k, v in FISH_ENV.items()})
    json.dump(J, open(os.path.join(PUB, 'chars.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('chars.json %.0f KB' % (os.path.getsize(os.path.join(PUB, 'chars.json')) / 1024))

# ======================================================================== test shots (Python reference vs GPU, chars.ts)
SHOT_W, SHOT_H = 960, 540
def _shot_list():
    S = []
    birdviews = [('side', (1.0, 0.05, 0.0)), ('top', (0.0, 1.0, -0.02)), ('front 3/4', (0.75, 0.35, 0.85)), ('rear 3/4', (-0.7, 0.45, -0.75)), ('below', (0.35, -0.85, 0.25))]
    for sp, envn, views in ((1.0, 'sheet', birdviews), (0.35, 'paint', birdviews[:4]), (0.0, 'paint', birdviews[:3]), (0.6, 'F8m', [('front 3/4', (0.75, 0.35, 0.85))])):
        for vn, vd in views:
            S.append(dict(kind='bird', name='bird %s · spread %.2f · %s' % (vn, sp, envn), view=vd, rig=dict(spread=sp, flap=0.0), env=envn))
    S.append(dict(kind='bird', name='bird side · wings up (F6a) · paint', view=(-1.0, 0.0, 0.0), rig=dict(spread=0.85, flap=1.75), env='paint'))
    S.append(dict(kind='bird', name='bird rear 3/4 · spread 0.15 · paint', view=(-0.7, 0.45, -0.75), rig=dict(spread=0.15, flap=0.0), env='paint'))
    for rig, vn, vd in ((dict(), 'side', (1.0, 0.0, 0.0)), (dict(), 'side -x', (-1.0, 0.0, 0.0)), (dict(), 'front 3/4', (0.7, 0.3, 0.8)),
                        (dict(bend_x=0.6), 'top', (0.0, 1.0, 0.02)), (dict(swim=1.0, phase=1.3), 'rear 3/4', (-0.6, 0.35, -0.75)),
                        (dict(bend_y=0.3, mouth=0.01), 'below', (0.3, -0.9, 0.2))):
        S.append(dict(kind='fish', name='fish %s · %s' % (vn, ', '.join('%s %.2g' % kv for kv in rig.items()) or 'rest'), view=vd, rig=rig, env='paint'))
    return S
def _jsonable(v):
    if isinstance(v, np.ndarray): return v.tolist()
    if isinstance(v, (np.floating,)): return float(v)
    if isinstance(v, dict): return {k: _jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)): return [_jsonable(x) for x in v]
    return v
def cmd_shots(NS=3):
    od = os.path.join(OUTD, 'shots'); os.makedirs(od, exist_ok=True)
    out = []
    for i, sh in enumerate(_shot_list()):
        W, H = SHOT_W, SHOT_H
        if sh['kind'] == 'bird':
            cam = sheet_cam(sh['view'], dist=26.0, vfov=12.0, W=W, H=H, target=(0, 0.0, -0.1)); env = ENV[sh['env']]
            bg = neutral_bg(W, H, '#26304F', '#0E1224', 0.55); bgd = dict(top='#26304F', bot='#0E1224', amp=0.55)
            pose = Pose((0, 0, 0), (0, 0, 1), (0, 1, 0), 1.0); L = key_light(env, cam)
            hdr, cov, win = render_bird(cam, pose, sh['rig'], env, bg, bg, np.zeros((H, W), np.float32), NS=NS, light_w=L)
            envx = {k: v for k, v in env.items() if k not in ('key_dir', 'key_cam')}
        else:
            cam = sheet_cam(sh['view'], dist=11.0, vfov=12.0, W=W, H=H, target=(0, 0.0, -0.1)); env = fish_env(sh['env'])
            bg = neutral_bg(W, H, '#1B4E5C', '#0B2530', 0.5); bgd = dict(top='#1B4E5C', bot='#0B2530', amp=0.5)
            pose = Pose((0, 0, 0), (0, 0, 1), (0, 1, 0), 1.0); L = np.asarray(env['key_dir'], float)
            hdr, cov, win = render_fish(cam, pose, sh['rig'], env, bg, NS=NS, light_w=L)
            envx = {k: v for k, v in env.items() if k != 'key_dir'}
        disp = np.clip(np.clip((hdr * (2.51 * hdr + 0.03)) / (hdr * (2.43 * hdr + 0.59) + 0.14), 0, 1), 0, 1) ** (1 / 2.2)
        np.save(os.path.join(od, 'shot_%02d.npy' % i), hdr.astype(np.float32)); save(disp, os.path.join(od, 'shot_%02d.png' % i))
        out.append(_jsonable(dict(kind=sh['kind'], name=sh['name'], W=W, H=H, NS=NS, bg=bgd, cam=dict(pos=cam.pos, f=cam.f, r=cam.r, u=cam.u, F=cam.F),
                                  pose=dict(P=pose.P, R=pose.R, MU=pose.MU), rig=sh['rig'], env=envx, light=L, win=list(win))))
        print('shot %02d %-46s win %s' % (i, sh['name'], win), flush=True)
    json.dump(out, open(os.path.join(PUB, 'chars_shots.json'), 'w', encoding='utf-8'), ensure_ascii=False)

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'f8m'
    if cmd == 'f8m': cmd_f8m()
    elif cmd == 'sheet':
        for e in (sys.argv[2:] or ['sheet']): cmd_sheet_bird(e)
    elif cmd == 'vs2d': cmd_vs2d_bird(sys.argv[2:] or None)
    elif cmd == 'vs2d_fish': cmd_vs2d_fish()
    elif cmd == 'sheet_fish': cmd_sheet_fish()
    elif cmd == 'export': cmd_export()
    elif cmd == 'shots': cmd_shots()
