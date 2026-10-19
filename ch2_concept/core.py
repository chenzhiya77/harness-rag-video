import numpy as np, cv2, math, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SERIF = ('/usr/share/fonts/google-noto-cjk/NotoSerifCJK-Bold.ttc', 2)
SERIF_R = ('/usr/share/fonts/google-noto-cjk/NotoSerifCJK-Regular.ttc', 2)
SERIF_M = ('/usr/share/fonts/google-noto-cjk/NotoSerifCJK-Medium.ttc', 2)
SANS_M = ('/usr/share/fonts/google-noto-cjk/NotoSansSC-Medium.otf', 0)
SANS_R = ('/usr/share/fonts/google-noto-cjk/NotoSansSC-Regular.otf', 0)
SANS_B = ('/usr/share/fonts/google-noto-cjk/NotoSansSC-Bold.otf', 0)
SANS_L = ('/usr/share/fonts/google-noto-cjk/NotoSansSC-Light.otf', 0)

def font(spec, size):
    return ImageFont.truetype(spec[0], int(size), index=spec[1])

def hexs(h):
    h = h.lstrip('#'); return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], np.float32) / 255.0
def hexlin(h): return hexs(h) ** 2.2

def norm(v):
    v = np.asarray(v, np.float64); return v / np.linalg.norm(v, axis=-1, keepdims=True)

def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

# ---------------------------------------------------------------- camera
class Cam:
    def __init__(s, pos, target=None, up=(0, 1, 0), vfov=52.0, W=1920, H=1080, roll=0.0, fwd=None):
        s.pos = np.array(pos, np.float64)
        f = norm(fwd) if fwd is not None else norm(np.array(target, np.float64) - s.pos)
        r = norm(np.cross(f, up)); u = np.cross(r, f)
        if roll:
            c, sn = math.cos(math.radians(roll)), math.sin(math.radians(roll))
            r, u = c * r + sn * u, -sn * r + c * u
        s.f, s.r, s.u = f, r, u
        s.W, s.H = W, H
        s.F = (H / 2) / math.tan(math.radians(vfov) / 2)
    def project(s, P):
        d = np.asarray(P, np.float32) - s.pos.astype(np.float32)
        z = d @ s.f.astype(np.float32); x = d @ s.r.astype(np.float32); y = d @ s.u.astype(np.float32)
        zz = np.where(np.abs(z) < 1e-6, 1e-6, z)
        return s.W / 2 + s.F * x / zz, s.H / 2 - s.F * y / zz, z
    def ray(s, sx, sy):
        dx = (np.asarray(sx, np.float64) - s.W / 2) / s.F; dy = -(np.asarray(sy, np.float64) - s.H / 2) / s.F
        d = s.f + dx[..., None] * s.r + dy[..., None] * s.u
        return d / np.linalg.norm(d, axis=-1, keepdims=True)
    def moved(s, delta):
        c = Cam.__new__(Cam); c.__dict__.update(s.__dict__); c.pos = s.pos + np.asarray(delta, np.float64); return c

def aim(pos, point, sx, sy, vfov=52.0, W=1920, H=1080, up=(0, 1, 0), roll=0.0):
    f = norm(np.asarray(point, np.float64) - np.asarray(pos, np.float64))
    for _ in range(30):
        c = Cam(pos, fwd=f, up=up, vfov=vfov, W=W, H=H, roll=roll)
        px, py, _z = c.project(np.asarray(point)[None])
        ex = (px[0] - sx) / c.F; ey = (py[0] - sy) / c.F
        if abs(ex) + abs(ey) < 1e-6: break
        f = norm(c.f + ex * c.r - ey * c.u)
    return c

# ---------------------------------------------------------------- splatting
def splat(h, w, x, y, wt):
    if wt.ndim == 1: wt = wt[:, None]
    C = wt.shape[1]
    x = np.asarray(x, np.float32) - 0.5; y = np.asarray(y, np.float32) - 0.5
    x0 = np.floor(x); y0 = np.floor(y)
    fx = x - x0; fy = y - y0
    x0 = x0.astype(np.int64); y0 = y0.astype(np.int64)
    idxs, ws = [], []
    for dx, dy, f in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        xi = x0 + dx; yi = y0 + dy
        m = (xi >= 0) & (xi < w) & (yi >= 0) & (yi < h)
        idxs.append(yi[m] * w + xi[m]); ws.append(wt[m] * f[m, None])
    idx = np.concatenate(idxs); ww = np.concatenate(ws)
    out = np.empty((h * w, C), np.float32)
    for c in range(C):
        out[:, c] = np.bincount(idx, weights=ww[:, c], minlength=h * w)
    return out.reshape(h, w, C)

def streak_samples(x0, y0, x1, y1, w, step=0.7, maxn=600, head=0.35):
    L = np.hypot(x1 - x0, y1 - y0)
    n = np.clip(np.ceil(L / step), 1, maxn).astype(np.int64)
    idx = np.repeat(np.arange(len(n)), n)
    off = np.cumsum(n) - n
    t = ((np.arange(idx.size) - off[idx]) + 0.5) / n[idx]
    t = t.astype(np.float32)
    xs = x0[idx] + t * (x1 - x0)[idx]; ys = y0[idx] + t * (y1 - y0)[idx]
    prof = (head + (1 - head) * t)
    prof = prof / (head + (1 - head) * 0.5)
    ww = w[idx] * (prof / n[idx])[:, None]
    return xs, ys, ww

def gblur(img, sig):
    if sig < 0.3: return img
    return cv2.GaussianBlur(img, (0, 0), sig, borderType=cv2.BORDER_CONSTANT)

def soft_layer(H, W, x, y, wt, sig):
    """splat + gaussian blur of std sig (px) using a pyramid for large sig"""
    d = 1
    while sig / d > 3.0 and d < 256: d *= 2
    h, w = (H + d - 1) // d, (W + d - 1) // d
    img = splat(h, w, x / d, y / d, wt / (d * d))
    img = gblur(img, sig / d)
    if img.ndim == 2: img = img[..., None]
    if d > 1:
        img = cv2.resize(img, (w * d, h * d), interpolation=cv2.INTER_LINEAR)
        if img.ndim == 2: img = img[..., None]
        img = img[:H, :W]
    return img

# ---------------------------------------------------------------- galaxy model
PITCH = math.radians(19.0); KP = 1 / math.tan(PITCH); R0 = 5.0
ARM_OFF = np.array([0.0, np.pi, np.pi + 1.05])
def arm_th(r, a):
    r = np.maximum(np.asarray(r, np.float64), 1e-3); a = np.asarray(a)
    return KP * np.log(r / R0) + ARM_OFF[a] + 0.10 * np.sin(0.105 * r + 1.3 * a) + 0.045 * np.sin(0.33 * r + 2.1 * a)
def arm_pos(r, a, d=0.0, y=0.0):
    r = np.asarray(r, np.float64); th = arm_th(r, a); rr = r + d
    return np.stack([rr * np.cos(th), y + 0 * rr, rr * np.sin(th)], -1)
def arm_tan(r, a, h=0.05):
    p1 = arm_pos(np.asarray(r, np.float64) + h, a); p0 = arm_pos(np.asarray(r, np.float64) - h, a)
    t = p1 - p0
    return t / np.linalg.norm(t, axis=-1, keepdims=True)
def arm_sample(rng, n, rmin, rmax, scale, branch=0.22):
    r = rng.gamma(2.0, scale, int(n * 1.3)); r = r[(r > rmin) & (r < rmax)][:n]
    a = rng.integers(0, 2, len(r))
    b = (rng.random(len(r)) < branch) & (r > 38) & (r < 118); a[b] = 2
    return r, a

T_R = 64.0
T = arm_pos(T_R, 0) + np.array([0, 0.4, 0])
T_TAN = arm_tan(T_R, 0)
CLEAR_R = 13.0

def pareto(rng, n, a=1.7, cap=60.0):
    return np.minimum((1 - rng.random(n)) ** (-1 / a), cap).astype(np.float32)

def jitter_col(rng, base, n, amt=0.06):
    c = np.repeat(np.asarray(base, np.float32)[None], n, 0) if np.ndim(base) == 1 else np.asarray(base, np.float32)
    return np.clip(c * (1 + amt * rng.normal(0, 1, (n, 1)).astype(np.float32)) * (1 + 0.5 * amt * rng.normal(0, 1, (n, 3)).astype(np.float32)), 0, None)

def pick_cols(rng, n, cols, probs=None):
    cols = np.array([hexlin(c) for c in cols], np.float32)
    return cols[rng.choice(len(cols), n, p=probs)]

def build_galaxy(seed=11, cache='/data/ch2_concept/galaxy.npz'):
    if cache and os.path.exists(cache):
        z = np.load(cache); return {k: z[k] for k in z.files}
    rng = np.random.default_rng(seed)
    SP, SC, SL = [], [], []
    GP, GC, GL, GS = [], [], [], []
    DP, DM, DS = [], [], []
    TOPIC = []  # (center, tint)
    # --- young arm stars
    r, a = arm_sample(rng, 400_000, 7, 128, 22.0); n = len(r)
    wid = 1.0 + 0.05 * r
    d = rng.normal(0, 1, n) * wid
    m = rng.random(n) < 0.2; d[m] *= 2.8
    th = arm_th(r, a) + rng.normal(0, 0.012, n)
    rr = r + d
    y = rng.normal(0, 1, n) * (0.28 + 0.006 * r)
    SP.append(np.stack([rr * np.cos(th), y, rr * np.sin(th)], 1))
    SC.append(jitter_col(rng, pick_cols(rng, n, ['#A9B8FF', '#BFC6FF', '#DCE2FF', '#FFFFFF', '#8FA4FF'], [0.3, 0.25, 0.2, 0.1, 0.15]), n))
    SL.append(pareto(rng, n, 1.6, 60) * 1.0)
    # --- old disk stars
    n = 330_000
    r = rng.gamma(2.0, 15.5, n); r = r[(r > 2.5) & (r < 125)]; n = len(r)
    th = rng.uniform(0, 2 * np.pi, n)
    m = rng.random(n) < 0.45
    a = rng.integers(0, 2, m.sum())
    th[m] = arm_th(r[m], a) + rng.normal(0, 1, m.sum()) * (2.5 + 0.08 * r[m]) / r[m]
    y = rng.normal(0, 1, n) * (0.6 + 0.012 * r)
    SP.append(np.stack([r * np.cos(th), y, r * np.sin(th)], 1))
    SC.append(jitter_col(rng, pick_cols(rng, n, ['#D9D2F0', '#E9DFF0', '#F2E2C8', '#C9C6EE'], [0.35, 0.25, 0.2, 0.2]), n))
    SL.append(pareto(rng, n, 1.9, 30) * 0.55)
    # --- bulge (+bar)
    n = 170_000
    rb = rng.gamma(1.5, 2.7, n)
    dirs = norm(rng.normal(0, 1, (n, 3)))
    p = dirs * rb[:, None]; p[:, 1] *= 0.55; p[:, 0] *= 1.45; p[:, 2] *= 0.85
    ang = math.radians(25); c, s = math.cos(ang), math.sin(ang)
    p = np.stack([c * p[:, 0] - s * p[:, 2], p[:, 1], s * p[:, 0] + c * p[:, 2]], 1)
    SP.append(p)
    SC.append(jitter_col(rng, pick_cols(rng, n, ['#FFE3B3', '#FFEBCB', '#FFD9A0', '#F6E6FF'], [0.4, 0.3, 0.2, 0.1]), n))
    SL.append(pareto(rng, n, 2.2, 20) * 0.9)
    # --- HII clumps on the outer edge of arms
    rc, ac = arm_sample(rng, 1300, 9, 118, 20.0); nc = len(rc)
    cc = arm_pos(rc, ac, d=(0.8 + 0.035 * rc) + rng.normal(0, 1, nc) * (0.6 + 0.02 * rc), y=rng.normal(0, 0.2, nc))
    tints = np.array([hexlin(h) for h in ['#FF86C8', '#B58CFF', '#FF9AD6', '#C7A0FF', '#8FB4FF']], np.float32)
    tsel = rng.choice(len(tints), nc, p=[0.32, 0.3, 0.13, 0.15, 0.1])
    for i in range(nc):
        k = int(rng.integers(18, 48)); sz = rng.uniform(0.35, 1.1)
        GP.append(cc[i] + rng.normal(0, 1, (k, 3)) * np.array([sz, 0.35 * sz, sz]))
        GC.append(jitter_col(rng, tints[tsel[i]], k, 0.05)); GL.append(np.full(k, rng.uniform(1.2, 3.6), np.float32)); GS.append(np.full(k, 0.6 * sz + 0.3, np.float32))
        k2 = int(rng.integers(3, 9))
        SP.append(cc[i] + rng.normal(0, 0.6 * sz, (k2, 3)))
        SC.append(jitter_col(rng, hexlin('#CFE0FF'), k2)); SL.append(pareto(rng, k2, 1.4, 50) * 3.0)
    # --- diffuse arm glow
    r, a = arm_sample(rng, 90_000, 6, 125, 22.0); n = len(r)
    d = rng.normal(0, 1, n) * (1.8 + 0.06 * r)
    th = arm_th(r, a)
    rr = r + d
    GP.append(np.stack([rr * np.cos(th), rng.normal(0, 1, n) * (0.35 + 0.005 * r), rr * np.sin(th)], 1))
    GC.append(jitter_col(rng, pick_cols(rng, n, ['#7F8CFF', '#A89BFF', '#9FB4FF'], None), n, 0.05))
    GL.append(np.full(n, 0.22, np.float32)); GS.append(rng.uniform(1.8, 4.0, n).astype(np.float32))
    # --- bulge glow gas
    n = 20_000
    p = norm(rng.normal(0, 1, (n, 3))) * rng.gamma(1.4, 3.2, n)[:, None]; p[:, 1] *= 0.5
    GP.append(p); GC.append(jitter_col(rng, hexlin('#FFE3B3'), n, 0.04)); GL.append(np.full(n, 0.5, np.float32)); GS.append(rng.uniform(1.5, 3.5, n).astype(np.float32))
    # --- dust lanes (inner edge) clumpy seeds
    rs, asd = arm_sample(rng, 9000, 5, 120, 20.0); ns = len(rs)
    ds = -(0.9 + 0.045 * rs) + rng.normal(0, 1, ns) * (0.35 + 0.012 * rs)
    cs = arm_pos(rs, asd, d=ds, y=rng.normal(0, 0.06, ns))
    ts = arm_tan(rs, asd)
    ns_ = np.stack([ts[:, 2], 0 * rs, -ts[:, 0]], 1)
    per = 30
    u = rng.normal(0, 1, (ns, per)) * (2.2 + 0.035 * rs)[:, None]
    v = rng.normal(0, 1, (ns, per)) * (0.35 + 0.008 * rs)[:, None]
    w = rng.normal(0, 1, (ns, per)) * (0.10 + 0.0018 * rs)[:, None]
    P = cs[:, None, :] + u[..., None] * ts[:, None, :] + v[..., None] * ns_[:, None, :] + w[..., None] * np.array([0, 1, 0])
    DP.append(P.reshape(-1, 3)); DM.append(np.full(ns * per, 1.0, np.float32)); DS.append(np.repeat((0.45 + 0.008 * rs).astype(np.float32), per))
    # --- feathers / spurs
    nf = 300
    rf = rng.uniform(14, 115, nf); af = rng.integers(0, 2, nf)
    cf = arm_pos(rf, af, d=rng.normal(0, 3, nf), y=0)
    tf = arm_tan(rf, af)
    ang = rng.uniform(0.5, 0.9, nf) * np.where(rng.random(nf) < 0.5, 1, -1)
    ca, sa = np.cos(ang), np.sin(ang)
    df = np.stack([ca * tf[:, 0] - sa * tf[:, 2], 0 * rf, sa * tf[:, 0] + ca * tf[:, 2]], 1)
    per = 70
    u = rng.normal(0, 1, (nf, per)) * (2.5 + 0.045 * rf)[:, None]
    v = rng.normal(0, 1, (nf, per)) * 0.2
    nf_ = np.stack([df[:, 2], 0 * rf, -df[:, 0]], 1)
    P = cf[:, None, :] + u[..., None] * df[:, None, :] + v[..., None] * nf_[:, None, :] + rng.normal(0, 0.12, (nf, per, 1)) * np.array([0, 1, 0])
    DP.append(P.reshape(-1, 3)); DM.append(np.full(nf * per, 0.45, np.float32)); DS.append(np.full(nf * per, 0.45, np.float32))
    # --- topic clusters
    tint_names = ['#8FB4FF', '#B58CFF', '#FF86C8', '#7FE0E6']
    ntop = 30
    rt = rng.uniform(16, 108, ntop); at_ = rng.integers(0, 2, ntop)
    ok = np.linalg.norm(arm_pos(rt, at_) - T, axis=1) > 30
    rt, at_ = rt[ok], at_[ok]
    ct = arm_pos(rt, at_, d=rng.normal(0, 1.0, len(rt)), y=rng.normal(0, 0.3, len(rt)))
    for i in range(len(rt)):
        tint = hexlin(tint_names[i % 4]); k = int(rng.integers(40, 140)); sg = rng.uniform(1.0, 2.4)
        SP.append(ct[i] + rng.normal(0, 1, (k, 3)) * np.array([sg, 0.6 * sg, sg]))
        SC.append(jitter_col(rng, 0.65 * hexlin('#FFF4E8') + 0.35 * tint, k)); SL.append(pareto(rng, k, 1.5, 30) * 7.0)
        kg = 260
        GP.append(ct[i] + rng.normal(0, 1, (kg, 3)) * np.array([1.6 * sg, 0.7 * sg, 1.6 * sg]))
        GC.append(jitter_col(rng, tint, kg, 0.04)); GL.append(np.full(kg, 1.6, np.float32)); GS.append(np.full(kg, 0.9 * sg, np.float32))
        TOPIC.append(np.concatenate([ct[i], tint]))
    # --- assemble and carve the clearing around T
    sp = np.concatenate(SP).astype(np.float32); sc = np.concatenate(SC).astype(np.float32); sl = np.concatenate(SL).astype(np.float32)
    gp = np.concatenate(GP).astype(np.float32); gc = np.concatenate(GC).astype(np.float32); gl = np.concatenate(GL).astype(np.float32); gs = np.concatenate(GS).astype(np.float32)
    dp = np.concatenate(DP).astype(np.float32); dm = np.concatenate(DM).astype(np.float32); dsz = np.concatenate(DS).astype(np.float32)
    def keep(p, r0, r1):
        dd = np.linalg.norm((p - T.astype(np.float32)) * np.array([1, 2.0, 1], np.float32), axis=1)
        return rng.random(len(p)) < smoothstep(r0, r1, dd) ** 1.5
    k = keep(sp, CLEAR_R * 0.55, CLEAR_R * 1.05); sp, sc, sl = sp[k], sc[k], sl[k]
    k = keep(gp, CLEAR_R * 0.7, CLEAR_R * 1.1); gp, gc, gl, gs = gp[k], gc[k], gl[k], gs[k]
    k = keep(dp, CLEAR_R * 0.8, CLEAR_R * 1.25); dp, dm, dsz = dp[k], dm[k], dsz[k]
    # bubble wall: a faint violet/gold shell + some young stars on the wall
    nb = 5000
    dirs = norm(rng.normal(0, 1, (nb, 3))); dirs[:, 1] *= 0.35
    pw = T + dirs * (CLEAR_R * rng.normal(1.0, 0.05, nb))[:, None]
    gp = np.concatenate([gp, pw.astype(np.float32)]); gc = np.concatenate([gc, jitter_col(rng, pick_cols(rng, nb, ['#B58CFF', '#FFBE6A', '#FF86C8'], [0.55, 0.25, 0.2]), nb)])
    gl = np.concatenate([gl, np.full(nb, 0.16, np.float32)]); gs = np.concatenate([gs, np.full(nb, 1.0, np.float32)])
    # target cluster (gold)
    ktc = 64
    tcs = (T + rng.normal(0, 1, (ktc, 3)) * np.array([3.0, 1.4, 3.0])).astype(np.float32)
    sp = np.concatenate([sp, tcs]); sc = np.concatenate([sc, jitter_col(rng, 0.55 * hexlin('#FFE0A8') + 0.45 * hexlin('#FFF6E6'), ktc)])
    sl = np.concatenate([sl, (pareto(rng, ktc, 2.0, 4) * 40.0).astype(np.float32)])
    kg = 1800
    gp = np.concatenate([gp, (T + rng.normal(0, 1, (kg, 3)) * np.array([4.2, 1.6, 4.2])).astype(np.float32)])
    gc = np.concatenate([gc, jitter_col(rng, pick_cols(rng, kg, ['#FFBE6A', '#FFD49A', '#FFA85C'], [0.5, 0.3, 0.2]), kg, 0.04)])
    gl = np.concatenate([gl, np.full(kg, 6.0, np.float32)]); gs = np.concatenate([gs, rng.uniform(1.6, 3.4, kg).astype(np.float32)])
    G = dict(sp=sp, sc=sc, sl=sl, gp=gp, gc=gc, gl=gl, gs=gs, dp=dp, dm=dm, ds=dsz, tcs=tcs, topics=np.array(TOPIC, np.float32))
    if cache: np.savez(cache, **G)
    return G

# ---------------------------------------------------------------- galaxy renderer
def render_galaxy(G, cam, K=14, exposure=1.0, gas_gain=1.0, kappa=1.0, soft=0.0, znear=0.05,
                  gas_near=(0.0, 0.0), star_near=(0.0, 0.0), streak=None, star_mask=None, max_sig=400, verbose=True,
                  star_gain=1.0, sky_mask=None, star_thin=None):
    H, W, F = cam.H, cam.W, cam.F
    sx, sy, sz = cam.project(G['sp'])
    sm = (sz > znear) & (sx > -60) & (sx < W + 60) & (sy > -60) & (sy < H + 60)
    if star_mask is not None: sm &= star_mask
    if star_thin is not None:
        zt, pmin = star_thin
        hsh = ((np.arange(len(sz), dtype=np.uint64) * np.uint64(2654435761)) % np.uint64(1000003)).astype(np.float32) / 1000003.0
        sm &= hsh < np.maximum(pmin, np.clip(sz / zt, 0, 1) ** 2)
    gx, gy, gz = cam.project(G['gp'])
    gsig = G['gs'] * F / np.maximum(gz, 1e-3)
    gm = (gz > znear) & (gx > -3 * gsig - 20) & (gx < W + 3 * gsig + 20) & (gy > -3 * gsig - 20) & (gy < H + 3 * gsig + 20)
    dx, dy, dz = cam.project(G['dp'])
    dsig = G['ds'] * F / np.maximum(dz, 1e-3)
    dm = (dz > znear) & (dx > -3 * dsig - 20) & (dx < W + 3 * dsig + 20) & (dy > -3 * dsig - 20) & (dy < H + 3 * dsig + 20)
    zall = np.concatenate([sz[sm], gz[gm], dz[dm]])
    z0 = max(np.percentile(zall, 0.01), znear); z1 = np.percentile(zall, 99.99) * 1.001
    edges = np.exp(np.linspace(np.log(z0), np.log(z1), K + 1)); edges[0] = 0; edges[-1] = 1e9
    out = np.zeros((H, W, 3), np.float32)
    if streak is not None:
        cam0, cam1 = streak
        ax, ay, az = cam0.project(G['sp']); bx, by, bz = cam1.project(G['sp'])
        sm &= (az > znear) & (bz > znear)
    for k in range(K - 1, -1, -1):
        lo, hi = edges[k], edges[k + 1]
        E = np.zeros((H, W, 3), np.float32); TAU = np.zeros((H, W, 1), np.float32)
        # stars
        si = np.nonzero(sm & (sz >= lo) & (sz < hi))[0]
        if len(si):
            z = sz[si]
            wgt = G['sc'][si] * (G['sl'][si] * star_gain * F * F / (z * z + soft * soft))[:, None]
            if star_near[1] > 0: wgt *= smoothstep(star_near[0], star_near[1], z)[:, None]
            if streak is not None:
                xs, ys, ww = streak_samples(ax[si], ay[si], bx[si], by[si], wgt)
                E += splat(H, W, xs, ys, ww)
            else:
                E += splat(H, W, sx[si], sy[si], wgt)
        # gas
        gi = np.nonzero(gm & (gz >= lo) & (gz < hi))[0]
        if len(gi):
            z = gz[gi]; sg = gsig[gi]
            wgt = G['gc'][gi] * (G['gl'][gi] * gas_gain * F * F / (z * z))[:, None]
            if gas_near[1] > 0: wgt *= smoothstep(gas_near[0], gas_near[1], z)[:, None]
            lev = np.clip(np.round(np.log2(np.maximum(sg, 0.5)) * 2) / 2, -1, math.log2(max_sig))
            for L in np.unique(lev):
                j = lev == L
                E += soft_layer(H, W, gx[gi][j], gy[gi][j], wgt[j], 2 ** L)
        # dust
        di = np.nonzero(dm & (dz >= lo) & (dz < hi))[0]
        if len(di):
            z = dz[di]; sg = dsig[di]
            wgt = (G['dm'][di] * kappa * F * F / (z * z)) / (G['ds'][di] ** 2) * 0.004
            if gas_near[1] > 0: wgt *= smoothstep(gas_near[0], gas_near[1], z)
            lev = np.clip(np.round(np.log2(np.maximum(sg, 0.5)) * 2) / 2, -1, math.log2(max_sig))
            for L in np.unique(lev):
                j = lev == L
                TAU += soft_layer(H, W, dx[di][j], dy[di][j], wgt[j], 2 ** L)
        att = np.exp(-TAU)
        out = out * att + E * np.sqrt(att)
    if verbose:
        lum = out.mean(-1)
        print('galaxy hdr: p50 %.4f p90 %.4f p99 %.4f p99.9 %.4f max %.2f' % tuple(np.percentile(lum, [50, 90, 99, 99.9]).tolist() + [lum.max()]))
    return out * exposure

# ---------------------------------------------------------------- sprites (HDR, additive)
def add_gauss(img, cx, cy, sig, col, amp=1.0):
    H, W = img.shape[:2]
    r = int(sig * 4 + 2)
    x0, x1 = max(0, int(cx - r)), min(W, int(cx + r + 1)); y0, y1 = max(0, int(cy - r)), min(H, int(cy + r + 1))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    g = np.exp(-((xx + 0.5 - cx) ** 2 + (yy + 0.5 - cy) ** 2) / (2 * sig * sig)) * amp
    img[y0:y1, x0:x1] += g[..., None] * np.asarray(col, np.float32)

def add_star_sprite(img, cx, cy, col, amp=1.0, core=1.4, halo=10.0, spikes=0.0, spike_len=120, anamorph=0.0, ana_len=300, angle=0.0, nspk=4):
    H, W = img.shape[:2]
    col = np.asarray(col, np.float32)
    add_gauss(img, cx, cy, core, col * 0 + 1.0, amp * 6.0)
    add_gauss(img, cx, cy, core * 2.5, col, amp * 1.5)
    add_gauss(img, cx, cy, halo, col, amp * 0.12)
    add_gauss(img, cx, cy, halo * 3.0, col, amp * 0.02)
    R = int(max(spike_len, ana_len) + 4)
    x0, x1 = max(0, int(cx - R)), min(W, int(cx + R + 1)); y0, y1 = max(0, int(cy - R)), min(H, int(cy + R + 1))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx = xx + 0.5 - cx; dy = yy + 0.5 - cy
    acc = np.zeros_like(dx)
    if spikes > 0:
        for i in range(nspk):
            a = angle + i * math.pi / (nspk / 2) / 2 * 2 if False else angle + i * (2 * math.pi / nspk)
            ux, uy = math.cos(a), math.sin(a)
            along = dx * ux + dy * uy; perp = -dx * uy + dy * ux
            m = along > 0
            acc += np.where(m, np.exp(-along / (spike_len * 0.33)) * np.exp(-perp ** 2 / (2 * 0.9 ** 2)), 0) * spikes
    if anamorph > 0:
        acc_a = np.exp(-np.abs(dx) / (ana_len * 0.35)) * np.exp(-dy ** 2 / (2 * 1.3 ** 2)) * anamorph
        img[y0:y1, x0:x1] += acc_a[..., None] * (0.5 * col + 0.5 * hexlin('#AFC0FF'))
    img[y0:y1, x0:x1] += acc[..., None] * col

# ---------------------------------------------------------------- post
def aces(x):
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    return np.clip((x * (a * x + b)) / (x * (c * x + d) + e), 0, 1)

def bloom(hdr, strength=1.0, sigmas=(1.3, 4.0, 12.0, 36.0, 100.0), weights=(0.3, 0.16, 0.09, 0.06, 0.04), thresh=0.0):
    src = np.maximum(hdr - thresh, 0) if thresh > 0 else hdr
    acc = np.zeros_like(hdr)
    H, W = hdr.shape[:2]
    for s, w in zip(sigmas, weights):
        d = 1
        while s / d > 4 and d < 64: d *= 2
        small = cv2.resize(src, (max(1, W // d), max(1, H // d)), interpolation=cv2.INTER_AREA) if d > 1 else src
        b = cv2.GaussianBlur(small, (0, 0), s / d)
        if d > 1: b = cv2.resize(b, (W, H), interpolation=cv2.INTER_LINEAR)
        acc += w * b
    return hdr + strength * acc

def finish(hdr, bg_top='#07061A', bg_bot='#120F33', vignette=0.35, grain=0.012, seed=0, sat=1.0, lift=None):
    H, W = hdr.shape[:2]
    disp = aces(hdr) ** (1 / 2.2)
    if sat != 1.0:
        g = disp.mean(-1, keepdims=True); disp = np.clip(g + (disp - g) * sat, 0, 1)
    t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    bg = hexs(bg_top) * (1 - t) + hexs(bg_bot) * t
    disp = 1 - (1 - disp) * (1 - bg)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rr = ((xx - W / 2) / (W / 2)) ** 2 * 0.6 + ((yy - H / 2) / (H / 2)) ** 2 * 0.4
    disp = disp * (1 - vignette * np.clip(rr, 0, 1.5) ** 1.3)[..., None]
    rng = np.random.default_rng(seed)
    disp = disp + rng.normal(0, grain, (H, W, 1)).astype(np.float32) * (0.6 + 0.4 * disp)
    return np.clip(disp, 0, 1)

def to_u8(disp): return (np.clip(disp, 0, 1) * 255 + 0.5).astype(np.uint8)

def save(disp, path):
    cv2.imwrite(path, cv2.cvtColor(to_u8(disp), cv2.COLOR_RGB2BGR))

# ---------------------------------------------------------------- 2D overlay helpers (display space, RGBA PIL)
def over(disp, rgba):
    """alpha-composite a PIL RGBA (same size) over float display image"""
    a = np.asarray(rgba, np.float32) / 255.0
    al = a[..., 3:4]
    return disp * (1 - al) + a[..., :3] * al

def add_glow_layer(disp, rgba, sig=6, amt=0.8):
    a = np.asarray(rgba, np.float32) / 255.0
    g = cv2.GaussianBlur(a[..., :3] * a[..., 3:4], (0, 0), sig)
    return 1 - (1 - disp) * (1 - np.clip(g * amt, 0, 1))

def subtitle(disp, text, scale=1.0, y=None):
    H, W = disp.shape[:2]
    f = font(SANS_M, 40 * scale)
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
    tw = dr.textlength(text, font=f)
    px, py = 34 * scale, 16 * scale
    yc = y if y is not None else H - 104 * scale
    h = 40 * scale * 1.45
    box = (W / 2 - tw / 2 - px, yc - h / 2 - py * 0.3, W / 2 + tw / 2 + px, yc + h / 2 + py * 0.3)
    dr.rounded_rectangle(box, radius=(box[3] - box[1]) / 2, fill=(10, 8, 28, 150))
    dr.text((W / 2, yc), text, font=f, fill=(246, 242, 255, 245), anchor='mm')
    return over(disp, img)

def tag(disp, label, sub, scale=1.0):
    H, W = disp.shape[:2]
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
    f1 = font(SANS_B, 26 * scale); f2 = font(SANS_R, 22 * scale)
    x, y = 48 * scale, 42 * scale
    w1 = dr.textlength(label, font=f1)
    dr.rounded_rectangle((x - 12 * scale, y - 8 * scale, x + w1 + 12 * scale, y + 34 * scale), radius=8 * scale, fill=(255, 255, 255, 34), outline=(255, 255, 255, 90), width=max(1, int(1.5 * scale)))
    dr.text((x, y + 13 * scale), label, font=f1, fill=(255, 255, 255, 235), anchor='lm')
    dr.text((x + w1 + 26 * scale, y + 13 * scale), sub, font=f2, fill=(230, 226, 245, 200), anchor='lm')
    return over(disp, img)

def callout(dr, p, q, text, scale=1.0, col=(255, 255, 255, 200), dash=True, anchor='lm', fsize=22):
    """annotation (storyboard note) line from p (target) to q (label)"""
    f = font(SANS_R, fsize * scale)
    w = max(1, int(1.4 * scale))
    if dash:
        L = math.hypot(q[0] - p[0], q[1] - p[1]); n = max(1, int(L / (9 * scale)))
        for i in range(0, n, 2):
            a = (p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n)
            b = (p[0] + (q[0] - p[0]) * min(n, i + 1) / n, p[1] + (q[1] - p[1]) * min(n, i + 1) / n)
            dr.line([a, b], fill=col, width=w)
    else:
        dr.line([p, q], fill=col, width=w)
    r = 4 * scale
    dr.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), outline=col, width=w)
    off = 8 * scale if anchor[0] == 'l' else -8 * scale
    dr.text((q[0] + off, q[1]), text, font=f, fill=col, anchor=anchor)
