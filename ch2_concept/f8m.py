"""F8m (0:47.3 顶点 · 一弧掠月) - the apex keyframe, between F7 and F8w.  The m8 camera at 47.3 s: 1 m above the water,
14.9 m short of the apex, looking up the moon ray (vfov 39.8).  The kingfisher is at the top of its one arc, wings fully open,
right across the moon: backlit - a dark silhouette with a moonlit rim, the wing feathers glowing through where they cover
the disc, the cyan back / amber belly kept by a faint 字迹 glow.  Its gold trail rises from 玄奘's standing leaf to the tail.
Pose = the previz (scene.json row (47.3 - 26) * 60: position, heading, back, spread 1), drawn from the previz proxy
(world.ts kingfisher) refined.  The sky texture is re-sampled finer around the frame (0.02 deg / texel: crisp limb and
stars at this focal length); #02 / #07 keep their on-screen size from F8w.  The three unnamed standing leaves within
10 m of the camera are dropped (the camera's lane; the previz has none there).  The bloom is held back over the bird
(a crisp silhouette, as through a clean lens), otherwise the moon's glare washes it out.
Usage: python3 f8m.py 1.333 out9/F8m  -> out9/F8m_clean.png / _labeled.png (2559 px; ~10 s with the cached base render).
Env: F8M_FRESH=1 re-render the cached base (/tmp/f8m_A*.npy, ~25 s); F8M_BASE_ONLY=1 base only (-> _base.png);
     F8M_BIRD=1 stop after the bird (-> _bird.png: moon crop with / without bloom)."""
import sys, os, time, math, json, numpy as np, cv2
from uw9r import *
from ov9 import *
import uw9, air9, dune10, m8
from air9 import AirScene, lotus_side, paste_sprite, MOON_C
from clouds import fbm_tile
from hero8 import mixc
from notes8 import Notes

SS = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
OUT = sys.argv[2] if len(sys.argv) > 2 else 'out9/f8m_test'
T_KEY = 47.3
BASE_V = 2                                   # bump when the cached base render changes (2: r25, the lotus moved)
t0 = time.time()
Wd, H0 = int(1920 * SS), int(1080 * SS); sc = k = Wd / 1920
P_['moon'] = 5.5; P_['amb'] = 11.0
W = move_lotus(pond9()); TX = textures()             # r25: the pink lotus just outside 玄奘's leaf (uw9r.move_lotus)

def sl2uw(P):
    P = np.atleast_2d(np.asarray(P, float)); xz = m8.UW_LEAF + P[:, :1] * m8._f - P[:, 1:2] * m8._lft
    return np.stack([xz[:, 0], P[:, 2] + m8.DEPTH, xz[:, 1]], -1)
def sl2uw_dir(d):
    d = np.asarray(d, float); xz = d[0] * m8._f - d[1] * m8._lft
    v = np.array([xz[0], d[2], xz[1]]); return v / np.linalg.norm(v)
C8 = m8.Cam(T_KEY)
cam = make_cam(tuple(sl2uw(C8.pos)[0]), -C8.phi - 10.0, C8.pitch, C8.vf, Wd, H0)
print('cam sl', np.round(C8.pos, 3), 'phi %.3f pitch %.3f vf %.2f' % (C8.phi, C8.pitch, C8.vf))

# ---- drop the unnamed standing leaves within 10 m in front of the camera (+ their stalks)
def _in_front(p): return float(np.dot(p - cam.pos, cam.f)) > 0
drop = [l for l in W['stand'] if l['name'] is None and np.linalg.norm(np.array([l['x'], YS + l['h'], l['z']]) - cam.pos) < 10.0
        and _in_front(np.array([l['x'], YS + l['h'], l['z']]))]
dl = {l['leaf'] for l in drop}
W['stand'] = [l for l in W['stand'] if l['leaf'] not in dl]
for st in W['stems']:
    if st.get('leaf') in dl: st['skip'] = True
print('dropped standing leaves', sorted(dl))

# ---- finer sky around the frame: the same sky as uw9.sky_tex(seed=11), evaluated at 0.02 deg / texel
SKY_SEED = 3 + 8                              # uw9r.textures(): sky_tex(seed=seed + 8)
ZR = math.tan(math.radians(45.0)) / math.tan(math.radians(C8.vf / 2))   # focal length vs F8w (vfov 90): #02 / #07 keep their pixel size
RES = 0.02
def sky_window(az0, az1, el1, res=RES, seed=SKY_SEED, W_=4096, H_=1024, sig_star=0.024):
    nx = int(math.ceil((az1 - az0) / res)); ny = int(math.ceil(el1 / res))
    el = (np.arange(ny, dtype=np.float32) + 0.5) * res; az = az0 + (np.arange(nx, dtype=np.float32) + 0.5) * res
    E, A = np.meshgrid(np.radians(el), np.radians(az), indexing='ij')
    d = np.stack([np.cos(E) * np.sin(A), np.sin(E), np.cos(E) * np.cos(A)], -1).astype(np.float32)
    ang = np.degrees(np.arccos(np.clip(d @ MOON_AIR.astype(np.float32), -1, 1)))
    col = mixc(hexlin('#2B3966') * 1.0, hexlin('#060A1C'), (E / (np.pi / 2)) ** 0.55)
    col += hexlin('#A9BEEA') * (0.30 * np.exp(-ang / 7.0) + 0.08 * np.exp(-ang / 28.0))[..., None]
    nbf = cv2.resize(fbm_tile(512, 2.6, seed + 3, kmin=2), (W_, H_))
    nb = samp(nbf, (np.degrees(A) + 180) / 360 * W_ - 0.5, np.degrees(E) / 90 * H_ - 0.5)
    band = np.exp(-((np.degrees(E) - 40 - 8 * np.sin(A * 1.5)) / 14.0) ** 2)
    col += hexlin('#6E5AB8')[None, None] * (0.05 * np.clip(0.6 + 0.5 * nb, 0, 2) * band)[..., None]
    # field stars: the same draws, centred on their base texels, same peak (0.325 b), ~1 px wide here (as in F8w)
    rng = np.random.default_rng(seed); n = 6000
    e_ = np.degrees(np.arcsin(rng.uniform(0.0, 1.0, n))); a_ = rng.uniform(-180, 180, n)
    b_ = np.minimum(rng.pareto(1.6, n) * 0.6 + 0.15, 9.0)
    xi = ((a_ + 180) / 360 * W_).astype(int) % W_; yi = np.clip((e_ / 90 * H_).astype(int), 0, H_ - 1)
    azc = (xi + 0.5) / W_ * 360 - 180; elc = (yi + 0.5) / H_ * 90
    st = np.zeros((ny, nx), np.float32); r = int(math.ceil(4 * sig_star / res))
    for a0, e0, b0 in zip(azc, elc, b_):
        cx, cy = (a0 - az0) / res - 0.5, e0 / res - 0.5
        if not (-r < cx < nx + r and -r < cy < ny + r): continue
        x0, x1 = max(0, int(cx) - r), min(nx, int(cx) + r + 2); y0, y1 = max(0, int(cy) - r), min(ny, int(cy) + r + 2)
        if x0 >= x1 or y0 >= y1: continue
        gx = (np.arange(x0, x1) - cx) * res; gy = (np.arange(y0, y1) - cy) * res
        st[y0:y1, x0:x1] += 0.3248 * b0 * np.exp(-(gy[:, None] ** 2 + gx[None] ** 2) / (2 * sig_star ** 2))
    col += (hexlin('#DCE6FF') * 1.0)[None, None] * (st * 0.9)[..., None] * smoothstep(0.0, 6.0, np.degrees(E))[..., None]
    md = smoothstep(2.005, 1.895, ang)       # same disc (half at 1.95 deg), limb 0.11 deg (~4 px, as F8w's at its focal length)
    col = col * (1 - md[..., None]) + hexlin('#FFF4DC')[None, None] * (22.0 * md * (0.85 + 0.15 * smoothstep(2.0, 0.0, ang)))[..., None]
    for (el2, az2, kk) in ((24.0, -27.0, 1.0), (29.0, 9.0, 1.0)):
        dd = dvec(el2, az2).astype(np.float32)
        a2 = np.degrees(np.arccos(np.clip(d @ dd, -1, 1)))
        col += hexlin('#FFC46B')[None, None] * (kk * (40.0 * np.exp(-(a2 / (0.22 / ZR)) ** 2) + 1.2 * np.exp(-a2 / (1.2 / ZR))))[..., None]
    return col.astype(np.float32), (az0, az0 + nx * res, ny * res)
D_ = cam_rays(cam).reshape(-1, 3)
az_ = np.degrees(np.arctan2(D_[:, 0], D_[:, 2])); el_ = np.degrees(np.arcsin(np.clip(D_[:, 1], -1, 1)))
SKW, (AZ0, AZ1, EL1) = sky_window(float(az_.min()) - 4.0, float(az_.max()) + 4.0, float(el_.max()) + 3.0)
del D_, az_, el_
print('sky window az %.1f..%.1f el 0..%.1f  %s  %.1fs' % (AZ0, AZ1, EL1, SKW.shape[:2], time.time() - t0), flush=True)
_lookup0 = uw9.sky_lookup
def sky_lookup_hr(sky, dirs):
    out = _lookup0(sky, dirs)
    if sky is not TX['sky']: return out
    x, y, z = dirs[..., 0], np.clip(dirs[..., 1], 0, 1), dirs[..., 2]
    el = np.degrees(np.arcsin(y)); az = np.degrees(np.arctan2(x, z))
    m = (az > AZ0 + 0.05) & (az < AZ1 - 0.05) & (el < EL1 - 0.05)
    if m.any(): out[m] = samp(SKW, (az[m] - AZ0) / RES - 0.5, el[m] / RES - 0.5)
    return out
air9.sky_lookup = sky_lookup_hr

# ---- base render (cached)
CA = '/tmp/f8m_A%d_%d.npy' % (BASE_V, Wd); CT = '/tmp/f8m_T%d_%d.npy' % (BASE_V, Wd)
if os.path.exists(CA) and os.path.exists(CT) and not os.environ.get('F8M_FRESH'):
    hdr = np.load(CA).astype(np.float32); TA = np.load(CT).astype(np.float32)
else:
    dune = dune10.DuneEnv(cam.pos)
    A = AirScene(W, TX, cam, dune=dune); hdr = A.render().astype(np.float32); TA = A.T.astype(np.float32)
    np.save(CA, hdr); np.save(CT, TA)
print('base %.1fs' % (time.time() - t0), flush=True)
if os.environ.get('F8M_BASE_ONLY'):
    d0 = finish(bloom(hdr.copy(), 0.30) * 1.05, bg_top='#000000', bg_bot='#000000', vignette=0.30, grain=0.010, seed=3)
    save(d0, OUT + '_base.png'); sys.exit(0)

# ======================================================================== overlays
hdr0 = hdr.copy()                                 # sky + pond only (what is behind the trail / bird)
yy, xx = np.mgrid[0:H0, 0:Wd].astype(np.float32)
def P2(p):
    sx, sy, z = cam.project(np.asarray(p, float).reshape(-1, 3)); return np.stack([sx, sy], -1).astype(np.float64), z
PA = lambda p: P2(p)[0][0]
rng = np.random.default_rng(47)
def splat(L, x, y, sig, amp):
    Hh, Ww = L.shape[:2]; r = int(sig * 3.2 + 2)
    x0, x1 = max(0, int(x - r)), min(Ww, int(x + r + 1)); y0, y1 = max(0, int(y - r)), min(Hh, int(y + r + 1))
    if x0 >= x1 or y0 >= y1: return
    L[y0:y1, x0:x1] += np.exp(-((xx[y0:y1, x0:x1] + 0.5 - x) ** 2 + (yy[y0:y1, x0:x1] + 0.5 - y) ** 2) / (2 * sig * sig)) * amp
S_ = {g['name']: g for g in W['stand'] if g['name']}
LEAF = np.array([S_['玄奘']['x'], YS + S_['玄奘']['h'], S_['玄奘']['z']]); leaf_s = PA(LEAF)
B0 = sl2uw(m8.bird_pos(T_KEY))[0]; bird_s = PA(B0); dB = float(np.linalg.norm(B0 - cam.pos))
moon_s = PA(cam.pos + 100.0 * MOON_AIR)
print('玄奘 leaf', np.round(leaf_s / k), ' bird', np.round(bird_s / k, 1), 'd %.2f m' % dB, ' moon', np.round(moon_s / k, 1))

# ---- lotus flowers on their stalks (玄奘's pink lotus with the golden pod; the rest pale / buds) - as F8w
hero_xy = None
for i in sorted(range(len(W['flowers'])), key=lambda j: -float(np.linalg.norm(np.asarray(W['flowers'][j], float) - cam.pos))):
    top = np.asarray(W['flowers'][i], float)        # far to near: the buds behind the (r25: bigger) lotus don't cover it
    s_, z_ = P2(top); sx_, sy_ = s_[0]
    if z_[0] < 0.5 or not (-80 * k < sx_ < Wd + 80 * k) or not (0 < sy_ < H0 + 40 * k): continue
    d = float(np.linalg.norm(top - cam.pos)); hero = (i == 0)
    Hpx = (0.88 if hero else 0.40) * cam.F / d      # r25: the pink lotus x1.6 (0.55 -> 0.88 m tall), F7's size against the leaf
    if Hpx < 3.5 * k: continue
    c, a, g, anc, sz = lotus_side(Hpx, seed=1 + i, glow=1.0 if hero else 0.35, pale=0.0 if hero else 0.55, bud=(not hero and i % 3 == 1))
    add = GOLD[None, None] * (cv2.GaussianBlur(g, (0, 0), max(1.0, 0.08 * Hpx)) * 0.30)[..., None] if hero else None
    paste_sprite(hdr, c, a, sx_ - anc[0], sy_ - anc[1], Tbuf=TA, depth=d - 0.08, mul=0.5 if hero else 0.13, add=add)
    if hero:
        hero_xy = (sx_, sy_ - 0.5 * Hpx)
        add_gauss(hdr, hero_xy[0], hero_xy[1], 0.6 * Hpx, GOLD, 0.05)
        add_gauss(hdr, hero_xy[0], hero_xy[1], 1.4 * Hpx, GOLD, 0.008)   # r25: halo hugs the flower
        for j in range(16):
            q = (hero_xy[0] + rng.normal(0, 0.35 * Hpx), hero_xy[1] - abs(rng.normal(0, 0.9 * Hpx)) - 0.2 * Hpx)
            add_gauss(hdr, q[0], q[1], 0.6 * k, GOLD, rng.uniform(0.15, 0.7))
    print('  flower %d at %s  %.0f px  d %.1f m' % (i, np.round(np.array([sx_, sy_]) / k), Hpx / k, d))
print('flowers %.1fs' % (time.time() - t0), flush=True)

# ---- gold trail: the m8 bird path from the launch (45.7 s) to now - the rising half of the one arc, ending in the bird's tail.
# Brightness by age as F8w (previz 25 % -> 100 %, lifted to 45 % so the old part reads).
TT = np.arange(m8.TL, T_KEY + 1e-9, 0.0005)
BP3 = sl2uw(np.asarray(m8.bird_pos(TT)).reshape(len(TT), -1)[:, :3])
PP, zP = P2(BP3); dP = np.linalg.norm(BP3 - cam.pos[None], axis=1)
TF = (TT - m8.TL) / (T_KEY - m8.TL)
L_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(PP, axis=0), axis=1))]
DS = 0.5 * k; u_ = np.arange(0, L_[-1], DS)
RS = np.stack([np.interp(u_, L_, PP[:, 0]), np.interp(u_, L_, PP[:, 1]), np.interp(u_, L_, TF), np.interp(u_, L_, dP)], -1)
print('trail %d px on screen, %s -> %s' % (L_[-1] / k, np.round(PP[0] / k), np.round(PP[-1] / k)))
vis = np.array([not (0 <= x_ < Wd and 0 <= y_ < H0) or TA[int(y_), int(x_)] >= d_ - 0.05 for x_, y_, f_, d_ in RS])
tl = np.zeros((H0, Wd), np.float32)
AMP = 0.27 * DS / (1.14 * k)
for (x_, y_, f_, d_), v_ in zip(RS, vis):
    if v_: splat(tl, x_, y_, (0.6 + 0.9 * f_) * k, AMP * (0.45 + 0.55 * f_) * (0.55 + 0.75 * f_) / (0.6 + 0.9 * f_))   # F8w's peak, a little wider
wts = (0.4 + 0.6 * RS[:, 2]) * vis; wts = wts / wts.sum()
nrm_all = np.gradient(RS[:, :2], axis=0); nrm_all = np.stack([-nrm_all[:, 1], nrm_all[:, 0]], -1)
nrm_all /= (np.linalg.norm(nrm_all, axis=1, keepdims=True) + 1e-9)
for jj in rng.choice(len(RS), 150, p=wts):              # loose 字迹 shed along the way: older ones have spread and sunk a little
    t = RS[jj, 2]
    p = RS[jj, :2] + nrm_all[jj] * rng.normal(0, (2 + 13 * (1 - t)) * k) + np.array([0, (1 - t) * 10 * k * rng.random()])
    splat(tl, p[0], p[1], rng.uniform(0.45, 0.85) * k, rng.uniform(0.15, 1.0) * (0.25 + 0.75 * t) * 0.9)
hdr += GOLD[None, None] * (tl + cv2.GaussianBlur(tl, (0, 0), 3 * k) * 0.6 + cv2.GaussianBlur(tl, (0, 0), 12 * k) * 0.25)[..., None]
add_star_sprite(hdr, PP[0][0], PP[0][1], GOLD, amp=0.08, core=1.0 * k + 0.3, halo=8 * k)
print('trail %.1fs' % (time.time() - t0), flush=True)

# ---- the kingfisher at the apex.  Pose = previz scene.json (heading, back, spread 1); shape = the previz proxy (world.ts:
# body / belly / head / beak / tail + two flat wings, 1 u = 0.39 m) with a smooth body (SDF, ray-marched) and feathered wings.
SCN = json.load(open('/data/harness-rag-opening/public/ch2previz/scene.json'))
brow = SCN['bird'][int(round((T_KEY - SCN['t0']) * SCN['fps_samples']))]
SW8 = np.array([m8.FSH, 0.0, m8.FSL]); LW8 = np.array([m8.RSH, 0.0, m8.RSL])
def w2sl(v): v = np.asarray(v, float); return np.array([v @ SW8, v @ LW8, v[1]])
Fb = sl2uw_dir(w2sl(brow[3:6])); Ub = sl2uw_dir(w2sl(brow[6:9])); SPREAD, BSC = float(brow[9]), float(brow[10])
Ub = Ub - (Ub @ Fb) * Fb; Ub /= np.linalg.norm(Ub); Xb = np.cross(Ub, Fb)
MU = SCN['m_per_u'] * BSC
RB = np.stack([Xb, Ub, Fb], 1)                       # bird local (x side, y back, z beak) -> uw
print('bird heading sl', np.round(w2sl(brow[3:6]), 3), 'spread %.2f scale %.2f' % (SPREAD, BSC))

def sd_ell(p, c, r):
    q = (p - c) / r; k0 = np.sqrt((q * q).sum(-1)); k1 = np.sqrt(((q / r) ** 2).sum(-1))
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)
def smin(a, b, kk):
    h = np.clip(0.5 + 0.5 * (b - a) / kk, 0, 1); return b * (1 - h) + a * h - kk * h * (1 - h)
def sd_beak(p):                                       # dagger: elliptic cone, deeper than wide
    zb, zt = 1.40, 2.475; s = np.clip((p[..., 2] - zb) / (zt - zb), 0, 1)
    e = np.sqrt((p[..., 0] / 0.115) ** 2 + ((p[..., 1] - (0.05 - 0.035 * s)) / 0.16) ** 2)
    return np.maximum((e - (1 - s)) * 0.112, np.maximum(zb - p[..., 2], p[..., 2] - zt))
def sd_tail(p):                                       # short square tail, fanning a little toward the tip
    z = p[..., 2]; bx = 0.13 + 0.07 * np.clip((-0.95 - z) / 0.85, 0, 1)
    q = np.stack([np.abs(p[..., 0]) - (bx - 0.02), np.abs(p[..., 1] - 0.02) - 0.03, np.abs(z + 1.35) - 0.455], -1)
    return np.sqrt((np.maximum(q, 0) ** 2).sum(-1)) + np.minimum(q.max(-1), 0) - 0.02
C_BODY, R_BODY = np.array([0, 0.0, 0.0]), np.array([0.50, 0.42, 1.05])
C_BEL, R_BEL = np.array([0, -0.16, 0.05]), np.array([0.42, 0.30, 0.85])
C_HEAD, R_HEAD = np.array([0, 0.09, 1.10]), np.array([0.45, 0.44, 0.47])
def bird_sdf(p):
    d = smin(sd_ell(p, C_BODY, R_BODY), sd_ell(p, C_BEL, R_BEL), 0.12)
    d = smin(d, sd_ell(p, C_HEAD, R_HEAD), 0.20); d = smin(d, sd_tail(p), 0.10)
    return smin(d, sd_beak(p), 0.05)

# wings: flat, in the previz wing group's plane (root (+-0.32, 0.16, 0.25), Euler (0, side (1 - spread) 1.42, side (-0.12 + 0.32 spread)));
# outline = coverts + 9 secondaries + 8 primaries (rounded tips -> the scalloped trailing edge); texture in (span u, chord w)
WU0, WU1, WW0, WW1, WRES = -0.15, 2.55, -0.92, 0.62, 400
def wing_tex():
    nx, ny = int((WU1 - WU0) * WRES), int((WW1 - WW0) * WRES)
    def to_px(P): P = np.asarray(P, float); return np.stack([(P[:, 0] - WU0) * WRES, (WW1 - P[:, 1]) * WRES], -1)
    def fill(P):
        m = np.zeros((ny, nx), np.uint8); cv2.fillPoly(m, [np.round(to_px(P) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
        return m.astype(np.float32) / 255
    def line(P, w):
        m = np.zeros((ny, nx), np.uint8); cv2.polylines(m, [np.round(to_px(P) * 16).astype(np.int32)], False, 255, max(1, int(w * WRES)), cv2.LINE_AA, 4)
        return m.astype(np.float32) / 255
    def feather(b, t, hw, bend=0.0, lead=1.0, s0=0.80, pw=2.6):
        b, t = np.asarray(b, float), np.asarray(t, float); s = np.linspace(0, 1, 80)[:, None]
        dv = t - b; L = np.linalg.norm(dv); n = np.array([-dv[1], dv[0]]) / L
        ctr = b + dv * s + n * bend * L * 4 * s * (1 - s)
        h = hw * (1 - np.clip((s - s0) / (1 - s0), 0, 1) ** pw) ** (1 / pw) * (0.55 + 0.45 * np.clip(s / 0.35, 0, 1))   # rounded-square tip
        P = np.vstack([ctr + n * h * lead, (ctr - n * h * (2 - lead))[::-1]])
        return fill(P), line(ctr[4:70], 0.010)
    LE = np.array([(-0.12, 0.38), (0.30, 0.44), (0.70, 0.46), (1.00, 0.42), (1.35, 0.33), (1.70, 0.21), (2.00, 0.10), (2.24, 0.0)])
    CB = np.array([(-0.12, -0.20), (0.30, -0.22), (0.70, -0.19), (1.00, -0.10), (1.35, 0.0), (1.70, 0.07), (2.00, 0.06), (2.24, 0.0)])
    from scipy_free import catmull
    le = catmull(LE, 280); cb = catmull(CB, 280)
    # small scallops on the covert edge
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
    dist = cv2.distanceTransform((alpha > 0.5).astype(np.uint8), cv2.DIST_L2, 5) / WRES
    covs = cv2.GaussianBlur(cov, (0, 0), 0.02 * WRES)
    return np.stack([alpha, layers, shafts, dist, covs], -1).astype(np.float32)
WT = wing_tex()
print('wing texture', WT.shape, '%.1fs' % (time.time() - t0), flush=True)
def wing_frames():
    out = []
    for side in (1.0, -1.0):
        b_, c_ = side * (1.0 - SPREAD) * 1.42, side * (-0.12 + 0.32 * SPREAD)
        Ry = np.array([[math.cos(b_), 0, math.sin(b_)], [0, 1, 0], [-math.sin(b_), 0, math.cos(b_)]])
        Rz = np.array([[math.cos(c_), -math.sin(c_), 0], [math.sin(c_), math.cos(c_), 0], [0, 0, 1]])
        R = Ry @ Rz                                   # three.js Euler XYZ with x = 0
        eu = R @ np.array([side, 0.0, 0.0]); ew = R @ np.array([0.0, 0.0, 1.0])
        out.append((side, np.array([side * 0.32, 0.16, 0.25]), eu, ew, np.cross(eu, ew)))
    return out
WF = wing_frames()

# ---- render it: 4x4 supersampled rays into bird space (1 u = MU m), body sphere-traced, wings = textured planes.
# Front-to-back: L = sum_i T_i a_i c_i + T_clear * B + (T_all - T_clear) * B_soft  (light through a feather = diffused).
def L2W(p): return B0 + MU * (np.asarray(p, float) @ RB.T)
cn = np.array([[x, y, z] for x in (-2.75, 2.75) for y in (-0.6, 0.9) for z in (-2.0, 2.6)])
cs_, _ = P2(L2W(cn)); pad = 8 * k
X0, X1 = int(max(0, cs_[:, 0].min() - pad)), int(min(Wd, cs_[:, 0].max() + pad + 1))
Y0, Y1 = int(max(0, cs_[:, 1].min() - pad)), int(min(H0, cs_[:, 1].max() + pad + 1))
bw_, bh_ = X1 - X0, Y1 - Y0; NS = 4
gy_, gx_ = np.mgrid[0:bh_ * NS, 0:bw_ * NS]
Dw = cam.ray((X0 + (gx_ + 0.5) / NS).ravel(), (Y0 + (gy_ + 0.5) / NS).ravel())
PIX = ((gy_ // NS) * bw_ + gx_ // NS).ravel()
Dl = Dw @ RB; Ol = (cam.pos - B0) @ RB / MU; NR = len(Dw)
print('bird window %d x %d px, %d rays' % (bw_, bh_, NR), flush=True)
win = lambda img: img[Y0:Y1, X0:X1].reshape(bh_ * bw_, -1)[PIX]
Bg = win(hdr); Bs = win(cv2.GaussianBlur(hdr0, (0, 0), 4 * k))
Rm = win(cv2.GaussianBlur(hdr0, (0, 0), 6 * k)).mean(-1) / 20.0          # how much moon is right behind (rim / edge glow)
# body: sphere tracing inside the bounding sphere
c0, R0 = np.array([0.0, 0.0, 0.3]), 2.35
oc = Ol - c0; bq = Dl @ oc; disc = bq * bq - (oc @ oc - R0 * R0)
ii = np.nonzero(disc > 0)[0]; sq = np.sqrt(disc[ii]); tq = np.maximum(-bq[ii] - sq, 0.0); tx = -bq[ii] + sq
thit = np.full(NR, np.inf); act = np.arange(len(ii))
for it in range(160):
    p = Ol + tq[act, None] * Dl[ii[act]]
    d = bird_sdf(p); tq[act] += 0.9 * d
    hit = d < 1.5e-3; out = tq[act] > tx[act]
    thit[ii[act[hit]]] = tq[act[hit]]
    act = act[~(hit | out)]
    if len(act) == 0: break
print('  sphere trace %d it, %d hits, %d left  %.1fs' % (it + 1, np.isfinite(thit).sum(), len(act), time.time() - t0), flush=True)
hb = np.nonzero(np.isfinite(thit))[0]
Pb = Ol + thit[hb, None] * Dl[hb]
e_ = 2e-3; Nl = np.stack([bird_sdf(Pb + np.eye(3)[j] * e_) - bird_sdf(Pb - np.eye(3)[j] * e_) for j in range(3)], -1)
Nl /= np.linalg.norm(Nl, axis=1, keepdims=True) + 1e-12
Nw = Nl @ RB.T; Vw = -Dw[hb]

C = lambda h: hexlin(h).astype(np.float64)
cy_d, cy_m, cy_l, azure = C('#16648C'), C('#2FA9D6'), C('#7FE3FF'), C('#B8F8FF')
am_d, am_m, am_l = C('#C9601F'), C('#FFB04E'), C('#FFE0A6')
cream, ink = C('#FFF3E2'), C('#141220')
SKYA, WATA, MOONL = C('#8FA8E0'), C('#3E5A86'), C('#FFF1DA')
def patch(p, c, r, soft=0.35):
    q = (p - np.asarray(c)) / np.asarray(r); return smoothstep(1.0, 1.0 - soft, np.sqrt((q * q).sum(-1)))
def mixc_(a, b, t): t = np.asarray(t)[..., None]; return a * (1 - t) + b * t
x_, y_, z_ = Pb[:, 0], Pb[:, 1], Pb[:, 2]; P_m = np.stack([np.abs(x_), y_, z_], -1)     # mirrored: patches on both cheeks
ysplit = np.interp(z_, [-1.2, -0.5, 0.3, 0.85, 1.1], [-0.30, -0.22, -0.17, -0.10, -0.04])   # orange = the lower third of the flank
back = smoothstep(-0.035, 0.035, y_ - ysplit)
alb = mixc_(mixc_(am_m * 0.85 + am_d * 0.15, am_l, smoothstep(-0.10, -0.30, y_) * 0.3), cy_m, back)
alb = mixc_(alb, azure, patch(P_m, (0, 0.40, -0.25), (0.13, 0.10, 0.75)))           # bright back stripe (on top)
tailm = smoothstep(-0.80, -1.00, z_)
alb = mixc_(alb, cy_d * 0.8 + cy_m * 0.2, tailm)                                    # tail
crown = smoothstep(0.20, 0.32, y_) * smoothstep(0.80, 0.95, z_)
alb = mixc_(alb, cy_d * (0.7 + 0.3 * (0.5 + 0.5 * np.sin(z_ * 60 + x_ * 20)))[:, None] + cy_l * 0.15, crown)
alb = mixc_(alb, cream, patch(P_m, (0, -0.20, 1.30), (0.30, 0.16, 0.24)))           # throat
alb = mixc_(alb, cy_d * 1.1, patch(P_m, (0.36, -0.08, 1.18), (0.15, 0.06, 0.26)))   # moustache
alb = mixc_(alb, am_m, patch(P_m, (0.37, 0.03, 1.20), (0.15, 0.08, 0.30)))          # cheek (beak base -> behind the eye)
alb = mixc_(alb, am_l, patch(P_m, (0.30, 0.05, 1.45), (0.10, 0.05, 0.08)))          # lore
alb = mixc_(alb, cream, patch(P_m, (0.37, -0.02, 0.86), (0.13, 0.12, 0.10)))        # white neck patch
eye = patch(P_m, (0.418, 0.17, 1.25), (0.065, 0.065, 0.065), 0.25)
beak = smoothstep(0.004, 0.0, sd_beak(Pb))
alb = mixc_(alb, ink, np.maximum(eye, beak))
glow_b = (1 - np.maximum(eye, beak))                                                  # 字迹 glow: amber belly, cyan back
emis = mixc_(am_m * 0.12, cy_m * 0.075 + cy_l * 0.010, back) * (glow_b * (0.6 + 0.4 * np.clip((Nw * -Dw[hb]).sum(-1), 0, 1)))[:, None]
ndv = np.clip((Nw * Vw).sum(-1), 0, 1)
amb = SKYA * (0.16 * (0.55 + 0.45 * Nw[:, 1]))[:, None] + WATA * (0.05 * np.clip(-Nw[:, 1], 0, 1))[:, None]
dif = MOONL * (0.35 * np.clip(Nw @ MOON_AIR, 0, 1))[:, None]
rimb = MOONL * (1.3 * Rm[hb] * (1 - ndv) ** 6)[:, None]                         # thin backlit rim (only where the moon is behind)
col_b = alb * (amb + dif) + emis + rimb * ((0.35 + 0.65 * (1 - beak)) * (1 - 0.5 * tailm))[:, None]
COLB = np.zeros((NR, 3)); COLB[hb] = col_b
print('  body shaded %.1fs' % (time.time() - t0), flush=True)

# wings
LAY = [(thit, np.isfinite(thit).astype(np.float64), COLB, np.zeros((NR, 3)))]
wcol_up, wcol_dn = cy_m * 0.75 + cy_d * 0.25, cy_m * 0.45 + cy_d * 0.55
for (side, root, eu, ew, nn) in WF:
    nu = nn if nn[1] > 0 else -nn
    den = Dl @ nn; tw = ((root - Ol) @ nn) / np.where(np.abs(den) < 1e-9, 1e-9, den)
    q = Ol + tw[:, None] * Dl - root; uu = q @ eu; ww = q @ ew
    ok = (tw > 0) & (uu > WU0) & (uu < WU1) & (ww > WW0) & (ww < WW1)
    tx_, ty_ = (uu - WU0) * WRES, (WW1 - ww) * WRES
    s1 = samp(WT[..., :3].copy(), tx_, ty_); s2 = samp(WT[..., 3:].copy(), tx_, ty_)
    a_w = np.clip(s1[:, 0], 0, 1) * ok; Ly, sh, dist, covs = s1[:, 1], s1[:, 2], s2[:, 0], s2[:, 1]
    nuw = RB @ nu; facing_up = (Dw @ nuw) < 0                                         # camera sees the upper surface
    nf = np.where(facing_up[:, None], nuw[None], -nuw[None])
    alb_w = np.where(facing_up[:, None], wcol_up[None], wcol_dn[None]) * (1 - 0.25 * sh[:, None])
    alb_w = mixc_(alb_w, cy_m * 0.9 + cy_l * 0.1, covs * 0.6)
    amb_w = SKYA * (0.16 * (0.55 + 0.45 * nf[:, 1]))[:, None] + WATA * (0.05 * np.clip(-nf[:, 1], 0, 1))[:, None]
    dif_w = MOONL * (0.35 * np.clip(nf @ MOON_AIR, 0, 1))[:, None]
    edge = np.exp(-dist / 0.022)
    col_w = alb_w * (amb_w + dif_w) + cy_m * (0.045 + 0.03 * covs)[:, None] + MOONL * (0.9 * Rm * edge)[:, None]
    tau = (0.035 * np.exp(-0.9 * np.maximum(Ly - 1, 0)) * (1 - 0.6 * sh) + 0.06 * edge)[:, None] * np.array([0.55, 0.9, 1.0])[None]
    tw = np.where(a_w > 0.002, tw, np.inf)
    LAY.append((tw, a_w, col_w, tau))
    print('  wing %+d: %d samples' % (side, (a_w > 0.002).sum()), flush=True)
TS = np.stack([l[0] for l in LAY], 1); order = np.argsort(TS, 1)
Lacc = np.zeros((NR, 3)); Tall = np.ones((NR, 3)); Tclr = np.ones(NR); cov = np.zeros(NR)
for j in range(len(LAY)):
    sel = order[:, j]
    a = np.choose(sel, [l[1] for l in LAY]); a = np.where(np.isfinite(np.choose(sel, [l[0] for l in LAY])), a, 0.0)
    c = np.stack([np.choose(sel, [l[2][:, m] for l in LAY]) for m in range(3)], -1)
    ta = np.stack([np.choose(sel, [l[3][:, m] for l in LAY]) for m in range(3)], -1)
    Lacc += Tall * a[:, None] * c
    Tall = Tall * (1 - a[:, None] + a[:, None] * ta); Tclr = Tclr * (1 - a)
Lb = Lacc + Tclr[:, None] * Bg + np.maximum(Tall - Tclr[:, None], 0) * Bs
def pix_mean(v): return np.bincount(PIX, weights=v, minlength=bh_ * bw_).reshape(bh_, bw_) / (NS * NS)
hdr[Y0:Y1, X0:X1] = np.stack([pix_mean(Lb[:, m]) for m in range(3)], -1).astype(np.float32)
BMASK = np.zeros((H0, Wd), np.float32); BMASK[Y0:Y1, X0:X1] = pix_mean(1 - Tclr)
ys_, xs_ = np.nonzero(BMASK > 0.05)
print('bird bbox px (1920 scale): x %.0f..%.0f  y %.0f..%.0f  (%.0f x %.0f)   moon %s   %.1fs' % (
    xs_.min() / k, xs_.max() / k, ys_.min() / k, ys_.max() / k, (xs_.max() - xs_.min()) / k, (ys_.max() - ys_.min()) / k,
    np.round(moon_s / k, 1), time.time() - t0), flush=True)
def bloom_bird(h):                                   # bloom, held back over the bird (a crisp silhouette, as through a clean lens)
    hb = bloom(h, 0.30); att = cv2.GaussianBlur(BMASK, (0, 0), 1.0 * k + 0.3)
    return h + (hb - h) * (1 - 0.92 * att)[..., None]
if os.environ.get('F8M_BIRD'):
    d0 = finish(bloom_bird(hdr.copy()) * 1.05, bg_top='#000000', bg_bot='#000000', vignette=0.30, grain=0.0, seed=3)
    d1 = finish(hdr.copy() * 1.05, bg_top='#000000', bg_bot='#000000', vignette=0.30, grain=0.0, seed=3)
    cx, cy = int(moon_s[0]), int(moon_s[1]); r = int(110 * k)
    cr = np.concatenate([d0[cy - r:cy + r, cx - r:cx + r], d1[cy - r:cy + r, cx - r:cx + r]], 1)
    save(cv2.resize(cr, None, fx=1.6, fy=1.6, interpolation=cv2.INTER_CUBIC), OUT + '_bird.png')
    mb = BMASK > 0.99
    print('body/wing hdr median', np.round(np.median(hdr[mb], 0), 3), ' p10', np.round(np.percentile(hdr[mb], 10, 0), 3), ' p90', np.round(np.percentile(hdr[mb], 90, 0), 3))
    sys.exit(0)

# ---- fireflies over the pond (+ their broken reflections), not on the bird / trail
FF = hexlin('#FFD27A'); fh = cam.f * np.array([1, 0, 1]); fh /= np.linalg.norm(fh); rh = np.cross(fh, [0, 1, 0]); rh /= np.linalg.norm(rh)
nff = 0
for j in range(48):
    dist = rng.uniform(4.0, 24.0); p = cam.pos + fh * dist + rh * rng.uniform(-0.6, 0.6) * dist
    p[1] = YS + 0.10 + 1.6 * rng.random() ** 1.6
    s_ = PA(p); d = float(np.linalg.norm(p - cam.pos)); a_ = rng.uniform(0.3, 1.0) ** 1.5
    if not (2 <= s_[0] < Wd - 2 and 2 <= s_[1] < H0 - 2): continue
    if TA[int(s_[1]), int(s_[0])] < d - 0.05: continue
    if np.min(np.hypot(RS[:, 0] - s_[0], RS[:, 1] - s_[1])) < 40 * k or math.hypot(*(s_ - bird_s)) < 120 * k: continue
    add_gauss(hdr, s_[0], s_[1], max(0.55 * k, 0.010 * cam.F / d), FF, a_ * 2.0)
    add_gauss(hdr, s_[0], s_[1], 6 * k, FF, a_ * 0.02); nff += 1
    q = p.copy(); q[1] = 2 * YS - p[1]; r_ = PA(q)
    if not (0 <= r_[0] < Wd and 0 <= r_[1] < H0): continue
    Dq = (q - cam.pos) / np.linalg.norm(q - cam.pos); tw_ = (cam.pos[1] - YS) / max(1e-6, -Dq[1])
    if TA[int(r_[1]), int(r_[0])] < tw_ - 0.1: continue
    for t in np.linspace(-1, 1, 5):
        add_gauss(hdr, r_[0] + rng.normal(0, 0.5 * k), r_[1] + t * 3 * k, 0.8 * k, FF, a_ * 0.16 * (1 - 0.5 * abs(t)))
print('fireflies %d  %.1fs' % (nff, time.time() - t0), flush=True)

hdr = bloom_bird(hdr)
disp = finish(hdr * 1.05, bg_top='#000000', bg_bot='#000000', vignette=0.30, grain=0.010, seed=3)
clean = subtitle(disp, '顺着实体，找到它的那页 Wiki', scale=sc)
save(clean, OUT + '_clean.png')
# ---------------------------------------------------------------- labelled storyboard version
lab = tag(clean, 'F8m · 0:47.3', '顶点：一弧掠月', scale=sc)
N = Notes(Wd, H0, sc)
N.note((bird_s[0] - 40 * k, bird_s[1] - 14 * k), (bird_s[0] - 600 * k, bird_s[1] - 210 * k),
       ['顶点 47.3 s：翠鸟张满翅，正好横过月亮', '逆光剪影：月光勾边、翅羽透光（翠蓝背、橙腹）'])
tm = RS[int(len(RS) * 0.45), :2]
N.note((tm[0] + 4 * k, tm[1]), (tm[0] + 120 * k, tm[1] - 90 * k), ['金色轨迹 = 一弧掠月的上升段', '从玄奘叶起飞（45.7 s），到这里是顶点；', '下降段见 F8w'])
pts_leaf = [(leaf_s[0] + 30 * k, leaf_s[1] + 2 * k)] + ([hero_xy] if hero_xy else [])
N.note(pts_leaf, (leaf_s[0] + 160 * k, leaf_s[1] + 110 * k), ['玄奘立叶 = 起飞点', '旁边的粉荷金莲蓬接 F7 / F8w'])
import sketch8 as S8
_v = np.asarray(S8.FIRE, float) - m8.uw2sl(np.asarray(cam.pos, float))
_az = math.radians(-math.degrees(math.atan2(_v[1], _v[0])) - 10.0); _el = math.atan2(_v[2], math.hypot(_v[0], _v[1]))
fire_s = PA(cam.pos + 60.0 * np.array([math.cos(_el) * math.sin(_az), math.sin(_el), math.cos(_el) * math.cos(_az)]))
print('fire on screen', np.round(np.asarray(fire_s) / k, 1))
if 0 < fire_s[0] < Wd and 0 < fire_s[1] < H0:
    N.note((fire_s[0], fire_s[1] + 1 * k), (fire_s[0] - 330 * k, fire_s[1] - 170 * k), ['鸣沙山脊上的篝火 = 开场的营地'])
GH = [(225 * k, 822 * k), (477 * k, 611 * k), (1577 * k, 720 * k)]            # where the dropped leaves' pads were (drop list above)
N.note(GH[:2], (70 * k, 690 * k), ['镜头航道上近处 3 片无名立叶去掉了（圈 = 原叶位）', '右边还有一片；previz 只有玄奘一片立叶'])
N.note(GH[2], (1612 * k, 648 * k), ['去掉的第 3 片'])
lab = N.apply(lab)
save(lab, OUT + '_labeled.png')
print('done %.1fs' % (time.time() - t0))
