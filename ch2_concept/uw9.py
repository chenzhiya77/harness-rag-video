"""uw9 - the underwater lotus-root hall, v9 (F8w / F8a / F8b).
World: y up, mud at y=0, water surface at y=YS; the camera looks roughly +z down the aisle.
One leaf = one entity -> one stem -> one root segment = that entity's Wiki page.
Segments are pre-cut: one end is a flat face (the page's table of contents, silted over), the other a rounded node."""
import math, numpy as np, cv2
from PIL import Image, ImageDraw
from core import *
from clouds import fbm_tile
from hero8 import mixc

YS = 4.6
NEFF = 1.20                                   # stylised: Snell window a bit wider than real water (1.33)
MOON_EL, MOON_AZ = 15.0, -10.0                # moon in air (deg)

def dvec(el, az):
    e, a = math.radians(el), math.radians(az)
    return np.array([math.cos(e) * math.sin(a), math.sin(e), math.cos(e) * math.cos(a)])

MOON_AIR = dvec(MOON_EL, MOON_AZ)
EW = math.degrees(math.acos(math.cos(math.radians(MOON_EL)) / NEFF))
LW = dvec(EW, MOON_AZ)                        # toward the moon as seen from under water
SIG_T = np.array([0.26, 0.120, 0.110], np.float32)
SIG_S = np.array([0.040, 0.075, 0.082], np.float32)
P_ = dict(moon=2.6, amb=1.0, caus=0.9, fog_amb=1.0, shaft=1.0)
MOON_E = hexlin('#C9DDF5')
AMB_TOP, AMB_BOT = hexlin('#4A8C96') * 0.085, hexlin('#2A4A46') * 0.040

# ---------------------------------------------------------------- sampling
def samp(tex, u, v, wrap=False):
    """bilinear sample tex (h,w[,c]) at pixel coords u (x), v (y); u,v any shape"""
    sh = np.shape(u); u = np.asarray(u, np.float32).ravel(); v = np.asarray(v, np.float32).ravel()
    n = u.size; w = 4096; h = (n + w - 1) // w
    U = np.zeros(h * w, np.float32); V = np.zeros(h * w, np.float32); U[:n] = u; V[:n] = v
    out = cv2.remap(tex, U.reshape(h, w), V.reshape(h, w), cv2.INTER_LINEAR,
                    borderMode=cv2.BORDER_WRAP if wrap else cv2.BORDER_REPLICATE)
    out = out.reshape(h * w, -1)[:n]
    return out.reshape(sh + ((tex.shape[2],) if tex.ndim == 3 else ()))

# ---------------------------------------------------------------- textures
def sky_tex(stars02=True, seed=4, W=4096, H=1024):
    """equirect night sky: az -180..180 (x), el 0..90 (y, row 0 = horizon)"""
    el = np.radians((np.arange(H, dtype=np.float32) + 0.5) / H * 90.0)
    az = np.radians((np.arange(W, dtype=np.float32) + 0.5) / W * 360.0 - 180.0)
    E, A = np.meshgrid(el, az, indexing='ij')
    d = np.stack([np.cos(E) * np.sin(A), np.sin(E), np.cos(E) * np.cos(A)], -1)
    ang = np.degrees(np.arccos(np.clip(d @ MOON_AIR.astype(np.float32), -1, 1)))
    t = E / (np.pi / 2)
    col = mixc(hexlin('#2B3966') * 1.0, hexlin('#060A1C'), t ** 0.55)
    col += hexlin('#A9BEEA') * (0.30 * np.exp(-ang / 7.0) + 0.08 * np.exp(-ang / 28.0))[..., None]
    # faint nebula band (the chunk galaxy of the opening), high in the sky
    nb = cv2.resize(fbm_tile(512, 2.6, seed + 3, kmin=2), (W, H))
    band = np.exp(-((np.degrees(E) - 40 - 8 * np.sin(A * 1.5)) / 14.0) ** 2)
    col += (hexlin('#6E5AB8') * 0.05 * np.clip(0.6 + 0.5 * nb, 0, 2) * band)[..., None] * np.ones(3, np.float32) if False else \
        hexlin('#6E5AB8')[None, None] * (0.05 * np.clip(0.6 + 0.5 * nb, 0, 2) * band)[..., None]
    rng = np.random.default_rng(seed)
    st = np.zeros((H, W), np.float32)
    n = 6000
    e_ = np.degrees(np.arcsin(rng.uniform(0.0, 1.0, n))); a_ = rng.uniform(-180, 180, n)
    b_ = np.minimum(rng.pareto(1.6, n) * 0.6 + 0.15, 9.0)
    xi = ((a_ + 180) / 360 * W).astype(int) % W; yi = np.clip((e_ / 90 * H).astype(int), 0, H - 1)
    np.add.at(st, (yi, xi), b_)
    st = cv2.GaussianBlur(st, (0, 0), 0.7)
    col += (hexlin('#DCE6FF') * 1.0)[None, None] * (st * 0.9)[..., None] * smoothstep(0.0, 6.0, np.degrees(E))[..., None]
    # moon disc (big, stylised) with soft limb
    md = smoothstep(2.1, 1.8, ang)
    col = col * (1 - md[..., None]) + hexlin('#FFF4DC')[None, None] * (22.0 * md * (0.85 + 0.15 * smoothstep(2.0, 0.0, ang)))[..., None]
    if stars02:
        for (el2, az2, k) in ((24.0, -27.0, 1.0), (29.0, 9.0, 1.0)):     # #02, #07: golden chunk stars
            dd = dvec(el2, az2).astype(np.float32)
            a2 = np.degrees(np.arccos(np.clip(d @ dd, -1, 1)))
            col += hexlin('#FFC46B')[None, None] * (k * (40.0 * np.exp(-(a2 / 0.22) ** 2) + 1.2 * np.exp(-a2 / 1.2)))[..., None]
    return col.astype(np.float32)

STAR02 = [(24.0, -27.0, '#02'), (29.0, 9.0, '#07')]

def sky_lookup(sky, dirs):
    x, y, z = dirs[..., 0], np.clip(dirs[..., 1], 0, 1), dirs[..., 2]
    el = np.degrees(np.arcsin(y)); az = np.degrees(np.arctan2(x, z))
    H, W = sky.shape[:2]
    return samp(sky, (az + 180) / 360 * W - 0.5, el / 90 * H - 0.5)

def wave_tex(N=512, T=10.0, seed=21, slope=0.075):
    h = fbm_tile(N, 3.6, seed, kmin=2)
    gz, gx = np.gradient(h)
    s = np.sqrt((gx ** 2 + gz ** 2).mean())
    return np.stack([gx / s * slope, gz / s * slope], -1).astype(np.float32), T

def caustic_tile(N=512, T=5.0, seed=8, k=1.0):
    """photon-splatted caustic pattern, tileable, mean 1"""
    h = fbm_tile(N, 3.8, seed, kmin=3)
    gz, gx = np.gradient(h); s = np.sqrt((gx ** 2 + gz ** 2).mean())
    gx, gz = gx / s, gz / s
    acc = np.zeros(N * N, np.float32)
    for oy in (0.25, 0.75):
        for ox in (0.25, 0.75):
            yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
            px = (xx + ox + gx * 2.6 * k) % N; py = (yy + oy + gz * 2.6 * k) % N
            np.add.at(acc, (py.astype(np.int32) * N + px.astype(np.int32)).ravel(), 1.0)
    c = acc.reshape(N, N)
    p = 8; c = cv2.GaussianBlur(np.pad(c, p, mode='wrap'), (0, 0), 0.9)[p:-p, p:-p]
    return (c / c.mean()).astype(np.float32), T

def noise_tile(N, beta, seed, kmin=1.0):
    return fbm_tile(N, beta, seed, kmin=kmin)

# ---------------------------------------------------------------- world
NAMES = ['玉门关', '伊吾', '瓜州', '长安', '高昌', '唐太宗', '凉州', '第一烽', '野马泉', '老马', '石槃陀', '葫芦河',
         '王祥', '慧威', '麹文泰', '敦煌', '那烂陀寺', '戒贤', '天竺', '龟兹', '焉耆', '素叶城', '铁门', '曲女城', '戒日王',
         '洛阳', '弘福寺', '大唐西域记', '李昌', '屈支', '迦湿弥罗', '缚喝', '飒秣建', '跋禄迦']

def seg_make(C, u, L, r, name, kind='n', yc=None, seed=0):
    u = np.asarray(u, np.float64); u = u / np.linalg.norm(u)
    C = np.asarray(C, np.float64).copy()
    if yc is not None: C[1] = yc
    A = C - u * L
    A2 = A + u * r                               # centre of the rounded node end
    K = A + u * (0.12 * r); rk = 0.66 * r       # node knob
    top = K + np.array([0, rk * 0.92, 0])        # where the stem leaves the node
    return dict(C=C, u=u, L=L, r=r, A=A, A2=A2, K=K, rk=rk, top=top, name=name, kind=kind, seed=seed)

def seg_dist2d(a, b):
    """min xz distance between two segment axes"""
    def ps(p, q0, q1):
        d = q1 - q0; t = np.clip(np.dot(p - q0, d) / max(np.dot(d, d), 1e-9), 0, 1); return np.linalg.norm(p - (q0 + d * t))
    a0, a1 = a['A'][[0, 2]] - a['u'][[0, 2]] * a['rk'] * 0.5, a['C'][[0, 2]]
    b0, b1 = b['A'][[0, 2]] - b['u'][[0, 2]] * b['rk'] * 0.5, b['C'][[0, 2]]
    return min(ps(a0, b0, b1), ps(a1, b0, b1), ps(b0, a0, a1), ps(b1, a0, a1))

def build_world(layout, seed=7, region=(-24, 24, -8, 46), aisle=(1.35, 13.5), clear=(), leaf_r=(0.55, 1.15),
                seg_zone=(13.0, 24.0), cover=0.62, leaf_aisle=None):
    """layout: list of hand-placed segments (dict(C, u, L, r, name, kind, leaf=(x, z, R) optional))"""
    rng = np.random.default_rng(seed)
    segs, leaves, stems = [], [], []
    names = list(NAMES); rng.shuffle(names); ni = 0
    used = set(s['name'] for s in layout)
    names = [n for n in names if n not in used]
    for s in layout:
        sg = seg_make(s['C'], s['u'], s['L'], s['r'], s['name'], s.get('kind', 'n'), yc=s.get('yc', s['r'] * 0.52), seed=len(segs) + 3)
        sg['label'] = s.get('label', True); segs.append(sg)
        lx, lz, lR = s.get('leaf', (sg['A'][0] + rng.normal(0, 0.15), sg['A'][2] + rng.normal(0, 0.15), rng.uniform(*leaf_r)))
        leaves.append(dict(x=lx, z=lz, R=lR, rot=rng.uniform(0, 6.28), kind=sg['kind'], name=sg['name'], seg=len(segs) - 1))
    X0, X1, Z0, Z1 = region
    def in_aisle(x, z, R=0.0):
        return abs(x) < aisle[0] + R * 0.3 and z < aisle[1]
    la = leaf_aisle if leaf_aisle is not None else aisle
    def in_laisle(x, z, R=0.0):
        return abs(x) < la[0] + R * 0.3 and z < la[1]
    def clear_hit(x, z, R):
        return any(math.hypot(x - cx, z - cz) < cr + R * 0.6 for (cx, cz, cr) in clear)
    # poisson-ish leaf field
    tries = 0
    area = (X1 - X0) * (Z1 - Z0); target_n = int(area * cover / (math.pi * np.mean(leaf_r) ** 2 * 1.15))
    while len(leaves) < target_n and tries < target_n * 40:
        tries += 1
        x, z = rng.uniform(X0, X1), rng.uniform(Z0, Z1); R = rng.uniform(*leaf_r) * (1.0 + 0.35 * (z > 20))
        if in_laisle(x, z, R) or clear_hit(x, z, R): continue
        if any(math.hypot(x - l['x'], z - l['z']) < (R + l['R']) * 0.78 for l in leaves[-400:]): continue
        if any(math.hypot(x - l['x'], z - l['z']) < (R + l['R']) * 0.78 for l in leaves[:len(layout)]): continue
        leaves.append(dict(x=x, z=z, R=R, rot=rng.uniform(0, 6.28), kind='n', name=None, seg=-1))
    # segments under leaves in the visible zone
    for l in leaves[len(layout):]:
        if abs(l['x']) > seg_zone[0] or l['z'] > seg_zone[1] or l['z'] < -2: continue
        ok = False
        for k in range(8):
            ang = rng.uniform(0, 2 * np.pi) if k > 1 else math.atan2(-l['x'], -2.0 + rng.normal(0, 1.5))
            u = np.array([math.sin(ang), 0, math.cos(ang)])
            if u[0] * (-np.sign(l['x'])) < -0.2 and k < 4: continue    # faces roughly toward the aisle
            L = rng.uniform(1.5, 2.4); r = rng.uniform(0.21, 0.30)
            A = np.array([l['x'] + rng.normal(0, 0.12), 0, l['z'] + rng.normal(0, 0.12)])
            C = A + u * L
            if in_aisle(C[0], C[2], 0.6) or in_aisle((A[0] + C[0]) / 2, (A[2] + C[2]) / 2, 0.6): continue
            sg = seg_make(C, u, L, r, None, 'n', yc=r * 0.52, seed=len(segs) + 3)
            if any(seg_dist2d(sg, o) < sg['r'] + o['r'] + 0.18 for o in segs): continue
            ok = True; break
        if ok:
            sg['name'] = names[ni % len(names)]; ni += 1; sg['label'] = True
            segs.append(sg); l['seg'] = len(segs) - 1; l['name'] = sg['name']
    # stems: from each node top to its leaf (1:1). leaves without a visible segment: stem from the mud
    for i, l in enumerate(leaves):
        top = np.array([l['x'], YS - 0.03, l['z']])
        if l['seg'] >= 0:
            base = segs[l['seg']]['top'].copy()
        else:
            base = np.array([l['x'] + rng.normal(0, 0.35), -0.05, l['z'] + rng.normal(0, 0.35)])
        stems.append(make_stem(base, top, rng, r=rng.uniform(0.032, 0.05) * (1.15 if l['kind'] != 'n' else 1.0),
                               kind=l['kind'], leaf=i, name=l['name']))
    return dict(segs=segs, leaves=leaves, stems=stems, rng=rng)

def bez3(p0, p1, p2, p3, n):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3

def make_stem(base, top, rng, r=0.04, kind='n', leaf=-1, name=None, n=8, bend=0.35, taper=0.25):
    h = top[1] - base[1]
    p1 = base + np.array([rng.normal(0, bend), h * 0.35, rng.normal(0, bend)])
    p2 = top + np.array([rng.normal(0, bend), -h * 0.35, rng.normal(0, bend)])
    P = bez3(base, p1, p2, top, n + 1)
    rr = r * (1 + taper * 0.5 - taper * np.linspace(0, 1, n + 1))
    return dict(P=P, r=rr, kind=kind, leaf=leaf, name=name, seed=int(rng.integers(1 << 30)))

# ---------------------------------------------------------------- canopy (top-down rasters of the floating leaves)
class Canopy:
    def __init__(s, leaves, region, res=0.025):
        X0, X1, Z0, Z1 = region
        s.X0, s.Z0, s.res = X0, Z0, res
        W = int((X1 - X0) / res); H = int((Z1 - Z0) / res)
        s.mask = np.zeros((H, W), np.float32); s.lid = -np.ones((H, W), np.int32)
        s.lr = np.zeros((H, W), np.float32); s.lth = np.zeros((H, W), np.float32)
        for i, l in enumerate(leaves):
            cx, cy = (l['x'] - X0) / res, (l['z'] - Z0) / res; Rp = l['R'] / res
            x0, x1 = max(0, int(cx - Rp * 1.1) - 2), min(W, int(cx + Rp * 1.1) + 3)
            y0, y1 = max(0, int(cy - Rp * 1.1) - 2), min(H, int(cy + Rp * 1.1) + 3)
            if x0 >= x1 or y0 >= y1: continue
            yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            dx, dy = xx + 0.5 - cx, yy + 0.5 - cy
            th = np.arctan2(dy, dx) - l['rot']
            Re = Rp * (1 + 0.035 * np.sin(7 * th) + 0.02 * np.sin(13 * th + 1.3) + 0.012 * np.sin(23 * th))
            rr = np.hypot(dx, dy) / Re
            m = np.clip((1 - rr) * Re / 1.2 + 0.5, 0, 1)
            sel = m > 0.5
            s.mask[y0:y1, x0:x1] = np.maximum(s.mask[y0:y1, x0:x1], m)
            s.lid[y0:y1, x0:x1][sel] = i; s.lr[y0:y1, x0:x1][sel] = rr[sel]; s.lth[y0:y1, x0:x1][sel] = th[sel]
        s.soft = cv2.GaussianBlur(s.mask, (0, 0), 0.07 / res)
        s.shape = (H, W)
    def uv(s, X, Z): return (X - s.X0) / s.res - 0.5, (Z - s.Z0) / s.res - 0.5
    def vis(s, X, Z, soft=True):
        u, v = s.uv(X, Z); return 1 - 0.97 * samp(s.soft if soft else s.mask, u, v)
    def near(s, X, Z):
        u, v = s.uv(X, Z)
        ui = np.clip(np.round(u).astype(np.int32), 0, s.shape[1] - 1); vi = np.clip(np.round(v).astype(np.int32), 0, s.shape[0] - 1)
        return s.lid[vi, ui], s.lr[vi, ui], s.lth[vi, ui], samp(s.mask, u, v)

# ---------------------------------------------------------------- ray tracing primitives (camera origin o fixed, D (n,3))
def isect_capsule(o, D, pa, pb, r):
    ba = pb - pa; oa = o - pa
    baba = ba @ ba; bard = D @ ba; baoa = oa @ ba; rdoa = D @ oa; oaoa = oa @ oa
    a = baba - bard * bard; b = baba * rdoa - baoa * bard; c = baba * oaoa - baoa * baoa - r * r * baba
    h = b * b - a * c
    t = np.full(D.shape[0], np.inf, np.float32)
    ok = h >= 0
    if not ok.any(): return t
    sq = np.sqrt(np.where(ok, h, 0)); a_ = np.where(np.abs(a) < 1e-12, 1e-12, a)
    tb = (-b - sq) / a_; y = baoa + tb * bard
    body = ok & (y > 0) & (y < baba) & (tb > 0)
    t[body] = tb[body]
    rest = ok & ~body
    if rest.any():
        oc = np.where((y[rest] <= 0)[:, None], oa[None], (o - pb)[None])
        Dr = D[rest]
        b2 = np.einsum('ij,ij->i', Dr, oc); c2 = np.einsum('ij,ij->i', oc, oc) - r * r
        h2 = b2 * b2 - c2
        tc = np.where(h2 > 0, -b2 - np.sqrt(np.maximum(h2, 0)), np.inf)
        tc = np.where(tc > 0, tc, np.inf)
        t[rest] = tc
    return t

def isect_sphere(o, D, c, r):
    oc = o - c; b = D @ oc; cc = oc @ oc - r * r
    h = b * b - cc
    t = np.where(h > 0, -b - np.sqrt(np.maximum(h, 0)), np.inf)
    return np.where(t > 0, t, np.inf).astype(np.float32)

def isect_segment(o, D, s):
    """lotus root segment: cylinder A2..C (radius r), flat cut face at C, hemisphere at A2, knob sphere at K.
    returns t, part (0 side, 1 face, 2 hemisphere, 3 knob)"""
    u, r, A2, C = s['u'], s['r'], s['A2'], s['C']
    Lc = np.dot(C - A2, u)
    oc = o - A2; du = D @ u; ocu = oc @ u
    dp = D - du[:, None] * u[None]; op = oc - ocu * u
    a = np.einsum('ij,ij->i', dp, dp); b = 2 * (dp @ op); c = op @ op - r * r
    h = b * b - 4 * a * c
    t = np.full(D.shape[0], np.inf, np.float32); part = np.zeros(D.shape[0], np.int8)
    ok = h >= 0
    tcyl = (-b - np.sqrt(np.where(ok, h, 0))) / (2 * np.where(a < 1e-12, 1e-12, a))
    y = ocu + tcyl * du
    side = ok & (tcyl > 0) & (y >= 0) & (y <= Lc)
    t[side] = tcyl[side]
    # face cap
    den = np.where(np.abs(du) < 1e-9, 1e-9, du)
    tcap = np.dot(C - o, u) / den
    Pc = o[None] + tcap[:, None] * D
    rc = np.linalg.norm(Pc - C[None], axis=1)
    cap = (du < 0) & (tcap > 0) & (rc <= r) & (tcap < t)
    t[cap] = tcap[cap]; part[cap] = 1
    # hemisphere
    ts = isect_sphere(o, D, A2, r)
    Ps = o[None] + ts[:, None] * D
    hem = np.isfinite(ts) & (((Ps - A2[None]) @ u) <= 0) & (ts < t)
    t[hem] = ts[hem]; part[hem] = 2
    tk = isect_sphere(o, D, s['K'], s['rk'])
    kn = tk < t
    t[kn] = tk[kn]; part[kn] = 3
    return t, part

def proj_bbox(cam, lo, hi, W, H, pad=4):
    xs = [lo[0], hi[0]]; ys = [lo[1], hi[1]]; zs = [lo[2], hi[2]]
    P = np.array([[x, y, z] for x in xs for y in ys for z in zs])
    sx, sy, sz = cam.project(P)
    if (sz < 0.05).any():
        if (sz < 0.05).all(): return None
        return 0, W, 0, H
    x0, x1 = int(max(0, sx.min() - pad)), int(min(W, sx.max() + pad + 1))
    y0, y1 = int(max(0, sy.min() - pad)), int(min(H, sy.max() + pad + 1))
    if x0 >= x1 or y0 >= y1: return None
    return x0, x1, y0, y1

def cam_rays(cam):
    W, H = cam.W, cam.H
    dx = ((np.arange(W, dtype=np.float32) + 0.5) - W / 2) / cam.F
    dy = -((np.arange(H, dtype=np.float32) + 0.5) - H / 2) / cam.F
    f, r, u = [np.asarray(v, np.float32) for v in (cam.f, cam.r, cam.u)]
    D = f[None, None] + dx[None, :, None] * r[None, None] + dy[:, None, None] * u[None, None]
    D /= np.linalg.norm(D, axis=-1, keepdims=True)
    return D.astype(np.float32)

def make_cam(pos, yaw, pitch, vfov, W, H, roll=0.0):
    y, p = math.radians(yaw), math.radians(pitch)
    f = np.array([math.sin(y) * math.cos(p), math.sin(p), math.cos(y) * math.cos(p)])
    return Cam(pos, fwd=f, vfov=vfov, W=W, H=H, roll=roll)
