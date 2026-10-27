"""F8w v11 (0:49.5 入水) - over-under.  Top: F7's moonlit pond; the kingfisher folds its wings and plunges in (down-left, as in m8).
Its gold trail is the m8 bird path 45.7 -> 49.5 seen from this camera: straight up out of frame from 玄奘's standing leaf, the apex
(一弧掠月, F8m) out of frame, then slanting down into the bird's tail; the moon sits between the two legs.
Bottom: F8a's lotus-root hall; in the bubbles the bird's 字迹 loosen and wind again into a fish (head first, tail still text).
One leaf -> one stem -> one root segment (pre-cut, silted, faintly lit)."""
import sys, os, time, math, pickle, numpy as np, cv2
from PIL import Image, ImageDraw
from uw9r import *
from ov9 import *
import fish9, bird
from hero8 import bubble
from notes8 import Notes
from air9 import lotus_side, paste_sprite, MOON_C
from clouds import fbm_tile
from scipy_free import catmull

SS = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
OUT = sys.argv[2] if len(sys.argv) > 2 else 'out9/f9w_test'
t0 = time.time()
Wd, H0 = int(1920 * SS), int(1080 * SS); sc = k = Wd / 1920
P_['moon'] = 5.5; P_['amb'] = 11.0
CP = (2.2, 1.6); YAW, PITCH, VF = 7.0, -12.0, 90.0
W = move_lotus(pond9()); TX = textures()             # r25: the pink lotus just outside 玄奘's leaf (uw9r.move_lotus)
camA = make_cam((CP[0], YS + 0.10, CP[1]), YAW, PITCH, VF, Wd, H0)
camU = make_cam((CP[0], YS - 0.05, CP[1]), YAW, PITCH, VF, Wd, H0)
XC = np.array([-0.25, 0.30, 5.6])
opt = dict(faces={0: face_leak(amt=0.30)}, lamps=[], xflow=0.6, stem_rim=0.5, xstem=0.9, label_em=0.6, spot=(XC, 0.62, 1.5, 3.0))
ctx = make_ctx(W, TX, opt)
CV = 2                                         # base cache version, as f9w_base.py (2: r25, the lotus moved)
if not os.path.exists('/tmp/f9w_A%d_%d.npy' % (CV, Wd)) or not os.path.exists('/tmp/f9w_U%d_%d.npy' % (CV, Wd)):
    os.system('"%s" f9w_base.py %s' % (sys.executable, SS))      # the running Python (python3 may not be it, e.g. on Windows)
hdrU = np.load('/tmp/f9w_U%d_%d.npy' % (CV, Wd)).astype(np.float32); hdrA = np.load('/tmp/f9w_A%d_%d.npy' % (CV, Wd)).astype(np.float32)
TA = np.load('/tmp/f9w_TA%d_%d.npy' % (CV, Wd))
with open('/tmp/f9w_tr%d_%d.pkl' % (CV, Wd), 'rb') as f: tr = pickle.load(f)
print('loaded %.1fs' % (time.time() - t0), flush=True)
tr['fogN_d'] = 2.1; tr['fogN'] = fog_at(tr, 2.1)

yy, xx = np.mgrid[0:H0, 0:Wd].astype(np.float32)
def P2(cam, p):
    sx, sy, z = cam.project(np.asarray(p, float).reshape(-1, 3)); return np.stack([sx, sy], -1).astype(np.float64), z
PA = lambda p: P2(camA, p)[0][0]
PU = lambda p: P2(camU, p)[0][0]
ux = np.arange(Wd) / sc
YW = ((520 + 5.0 * ((ux - 960) / 960) ** 2 + 1.6 * np.sin(ux / 1920 * 2 * np.pi * 2.3 + 0.7) + 0.9 * np.sin(ux / 1920 * 2 * np.pi * 5.1 + 2.1)) * sc).astype(np.float32)
def yw(x): return float(YW[int(np.clip(x, 0, Wd - 1))])
rng = np.random.default_rng(11)
S = {g['name']: g for g in W['segs']}; xz = S['玄奘']
fh = camA.f.copy(); fh[1] = 0; fh /= np.linalg.norm(fh); rh = np.cross(fh, Y_); rh /= np.linalg.norm(rh)
E = np.array([CP[0], YS, CP[1]]) + fh * 1.7 - rh * 0.34
Es = PA(E); dE = float(np.linalg.norm(E - camA.pos)); ppm = camA.F / dE
print('E', np.round(E, 2), np.round(Es / k), 'px/m %.0f' % (ppm / k))

def splat(L, x, y, sig, amp, mode='add'):
    Hh, Ww = L.shape[:2]; r = int(sig * 3.2 + 2)
    x0, x1 = max(0, int(x - r)), min(Ww, int(x + r + 1)); y0, y1 = max(0, int(y - r)), min(Hh, int(y + r + 1))
    if x0 >= x1 or y0 >= y1: return
    g = np.exp(-((xx[y0:y1, x0:x1] + 0.5 - x) ** 2 + (yy[y0:y1, x0:x1] + 0.5 - y) ** 2) / (2 * sig * sig)) * amp
    if mode == 'max': L[y0:y1, x0:x1] = np.maximum(L[y0:y1, x0:x1], g)
    else: L[y0:y1, x0:x1] += g
def splat_e(L, x, y, sx_, sy_, ang, amp):
    """elliptical gaussian (motion streak), ang = direction of the long axis"""
    Hh, Ww = L.shape[:2]; r = int(max(sx_, sy_) * 3.2 + 2)
    x0, x1 = max(0, int(x - r)), min(Ww, int(x + r + 1)); y0, y1 = max(0, int(y - r)), min(Hh, int(y + r + 1))
    if x0 >= x1 or y0 >= y1: return
    dx = xx[y0:y1, x0:x1] + 0.5 - x; dy = yy[y0:y1, x0:x1] + 0.5 - y
    c, s_ = math.cos(ang), math.sin(ang)
    a_ = dx * c + dy * s_; b_ = -dx * s_ + dy * c
    L[y0:y1, x0:x1] += np.exp(-a_ ** 2 / (2 * sx_ * sx_) - b_ ** 2 / (2 * sy_ * sy_)) * amp

# ======================================================================== AIR HALF (F7 continued)
# ---- lotus flowers on their stalks (玄奘's pink lotus with the golden pod; the rest pale / buds)
hero_xy = None
for i in sorted(range(len(W['flowers'])), key=lambda j: -float(np.linalg.norm(np.asarray(W['flowers'][j], float) - camA.pos))):
    top = np.asarray(W['flowers'][i], float)        # far to near: the buds behind the (r25: bigger) lotus don't cover it
    s_, z_ = P2(camA, top); sx_, sy_ = s_[0]
    if z_[0] < 0.5 or not (-80 * k < sx_ < Wd + 80 * k) or not (0 < sy_ < yw(sx_)): continue
    d = float(np.linalg.norm(top - camA.pos)); hero = (i == 0)
    if not hero and abs(sx_ - Es[0]) < 150 * k: continue
    Hpx = (0.88 if hero else 0.40) * camA.F / d      # r25: the pink lotus x1.6 (0.55 -> 0.88 m tall), F7's size against the leaf
    if Hpx < 3.5 * k: continue
    c, a, g, anc, sz = lotus_side(Hpx, seed=1 + i, glow=1.0 if hero else 0.35, pale=0.0 if hero else 0.55, bud=(not hero and i % 3 == 1))
    add = GOLD[None, None] * (cv2.GaussianBlur(g, (0, 0), max(1.0, 0.08 * Hpx)) * 0.30)[..., None] if hero else None
    paste_sprite(hdrA, c, a, sx_ - anc[0], sy_ - anc[1], Tbuf=TA, depth=d - 0.08, mul=0.5 if hero else 0.13, add=add)
    if hero:
        hero_xy = (sx_, sy_ - 0.5 * Hpx)
        add_gauss(hdrA, hero_xy[0], hero_xy[1], 0.6 * Hpx, GOLD, 0.05)
        add_gauss(hdrA, hero_xy[0], hero_xy[1], 1.4 * Hpx, GOLD, 0.008)   # r25: halo hugs the flower
        for j in range(16):
            splat(hdrA[..., 0], 0, 0, 1, 0)   # (no-op keeps rng order stable)
            q = (hero_xy[0] + rng.normal(0, 0.35 * Hpx), hero_xy[1] - abs(rng.normal(0, 0.9 * Hpx)) - 0.2 * Hpx)
            add_gauss(hdrA, q[0], q[1], 0.6 * k, GOLD, rng.uniform(0.15, 0.7))
print('flowers', hero_xy, flush=True)

# ---- fireflies (+ their broken reflections)
FF = hexlin('#FFD27A')
for j in range(46):
    p = np.array([rng.uniform(-5.5, 7.0), YS + 0.10 + 1.6 * rng.random() ** 1.6, rng.uniform(3.5, 15.0)])
    s_ = PA(p); d = float(np.linalg.norm(p - camA.pos)); a_ = rng.uniform(0.3, 1.0) ** 1.5
    if not (2 <= s_[0] < Wd - 2 and 2 <= s_[1] < yw(s_[0]) - 4 * k): continue
    if TA[int(s_[1]), int(s_[0])] < d - 0.05: continue
    if math.hypot(*(s_ - Es)) < 170 * k: continue
    add_gauss(hdrA, s_[0], s_[1], max(0.55 * k, 0.010 * camA.F / d), FF, a_ * 2.0)
    add_gauss(hdrA, s_[0], s_[1], 6 * k, FF, a_ * 0.02)
    q = p.copy(); q[1] = 2 * YS - p[1]; r_ = PA(q)
    if 0 <= r_[0] < Wd and 0 < r_[1] < yw(r_[0]) - 2 * k:
        for t in np.linspace(-1, 1, 5):
            add_gauss(hdrA, r_[0] + rng.normal(0, 0.5 * k), r_[1] + t * 3 * k, 0.8 * k, FF, a_ * 0.16 * (1 - 0.5 * abs(t)))

# ---- ripple rings around the entry (bright on the far side, broken by glints)
lay = np.zeros((H0, Wd), np.float32)
mz = MOON_AIR.copy(); mz[1] = 0; mz /= np.linalg.norm(mz)
toC = camA.pos - E; toC[1] = 0; toC /= np.linalg.norm(toC)
for rr, amp in ((0.16, 0.55), (0.29, 0.40), (0.44, 0.25), (0.62, 0.13)):
    th = np.linspace(0, 2 * np.pi, 900, endpoint=False)
    P = E[None] + np.stack([np.cos(th) * rr, np.full_like(th, 0.004), np.sin(th) * rr], -1)
    s2, _ = P2(camA, P); dd = np.linalg.norm(P - camA.pos[None], axis=1)
    dirs = np.stack([np.cos(th), np.zeros_like(th), np.sin(th)], -1)
    far = np.clip(-(dirs @ toC), 0, 1); moon = np.clip(dirs @ mz, 0, 1)
    b = amp * (0.22 + 0.78 * far ** 1.5) * (0.6 + 0.6 * moon) * (0.5 + 1.1 * rng.random(th.size) ** 3)
    for j in range(th.size):
        x0_, y0_ = s2[j]; x1_, y1_ = s2[(j + 1) % th.size]
        if not (0 <= x0_ < Wd and 0 <= y0_ < H0): continue
        if TA[int(y0_), int(x0_)] < dd[j] - 0.04: continue
        cv2.line(lay, (int(x0_ * 16), int(y0_ * 16)), (int(x1_ * 16), int(y1_ * 16)), float(b[j]), max(1, int(1.0 * k + 0.5)), cv2.LINE_AA, 4)
lay = cv2.GaussianBlur(lay, (0, 0), 0.45 * k + 0.2)
hdrA += MOON_C[None, None] * (lay * 0.55)[..., None]
# faint gold under the surface around the entry (the bird's 字迹 light, seen through the water)
gw = np.exp(-((xx - Es[0]) / (70 * k)) ** 2 - ((yy - Es[1] - 2 * k) / (9 * k)) ** 2) * (yy > Es[1] - 2 * k)
hdrA += GOLD[None, None] * (gw * 0.05)[..., None]

# ---- the kingfisher: wings folded, beak and head already in; v11: diving down-left (m8 entry direction, ~19 deg off vertical)
LB = 225 * k
CS = 1.15   # crown scale
bc, ba, BM, binfo = bird.kingfisher(LB, angle_deg=-72, flip=True, wing='folded', glow=1.2, light=(0.6, -0.6, -0.25))
surf_b = BM[:, :2] @ np.array([0.64, 0.0]) + BM[:, 2]
bx0, by0 = Es[0] - surf_b[0], Es[1] - surf_b[1] - 1.5 * k
bh, bw = ba.shape
tail_s = np.array([bx0, by0]) + binfo['tail']; beak_s = np.array([bx0, by0]) + binfo['beak']
ax_b = (beak_s - tail_s) / np.linalg.norm(beak_s - tail_s)
gyc, gxc = np.mgrid[0:bh, 0:bw].astype(np.float32); Ysc, Xsc = gyc + by0, gxc + bx0
surf_line = Es[1] + 1.0 * k * np.sin(Xsc / (4.0 * k)) + 0.6 * k * np.sin(Xsc / (1.7 * k) + 1.0)
clip = smoothstep(surf_line + 1.0 * k, surf_line - 1.0 * k, Ysc)
BT = 0.52
# reflection first (mirrored about the surface line, broken by the ripples)
ry0 = 2 * Es[1] - (by0 + bh)
rc_, ra_ = bc[::-1].copy(), ba[::-1].copy()
Yr = gyc + ry0
brk = np.clip(0.5 + 0.8 * np.sin(Yr / (1.3 * k) + 2.0 * np.sin(Xsc / (9 * k))), 0, 1) ** 1.5
fade = smoothstep(Es[1] + 1 * k, Es[1] + 4 * k, Yr) * np.exp(-np.clip(Yr - Es[1], 0, None) / (38 * k))
ra_ = ra_ * brk * fade * 0.30
shift = (2.0 * k * np.sin(Yr[:, 0] / (2.2 * k))).astype(np.float32)
mx_ = (gxc - shift[:, None]).astype(np.float32); my_ = gyc.astype(np.float32)
rc_ = cv2.remap(rc_, mx_, my_, cv2.INTER_LINEAR) * (brk * fade * 0.30)[..., None]; ra_ = cv2.remap(ra_, mx_, my_, cv2.INTER_LINEAR)
paste_sprite(hdrA, rc_ * BT, ra_, bx0, ry0)

# ---- splash crown: back half, bird, front half, droplets, foam
SP = []
for j in range(30):
    th_ = 2 * np.pi * j / 30 + rng.normal(0, 0.06)
    SP.append((th_, CS * (0.045 + 0.15 * rng.random() ** 0.8), CS * (0.060 + 0.012 * rng.random()), CS * (0.02 + 0.05 * rng.random()), CS * (0.010 + 0.008 * rng.random())))
zE = float((E - camA.pos) @ camA.f)
WATERC = hexlin('#6C86B8') * 0.22
def crown(front):
    al = np.zeros((H0, Wd), np.float32); em = np.zeros((H0, Wd), np.float32)
    # the sheet: a ragged, very thin translucent wall with bright streaks where it catches the moon
    th = np.linspace(0, 2 * np.pi, 200, endpoint=False)
    hw = CS * (0.035 + 0.02 * np.sin(th * 5 + 1.0) + 0.012 * np.sin(th * 11 + 2.0))
    for t_, h_ in zip(th, hw):
        o = np.array([math.cos(t_), 0, math.sin(t_)]); B = E + o * 0.058 * CS
        if (float((B - camA.pos) @ camA.f) < zE) != front: continue
        for s_ in np.linspace(0, 1, 8):
            q = PA(B + o * 0.012 * s_ + Y_ * h_ * s_)
            splat(al, q[0], q[1], max(0.8 * k, 0.008 * ppm), 0.16 * (1 - 0.6 * s_), 'max')
            if rng.random() < 0.25: splat(em, q[0], q[1], 0.5 * k, 0.05 + 0.10 * s_)
        q = PA(B + o * 0.012 + Y_ * h_)
        splat(em, q[0], q[1], 0.5 * k, 0.25)
    for th_, h, rc, lean, wid in SP:
        o = np.array([math.cos(th_), 0, math.sin(th_)]); B = E + o * rc
        if (float((B - camA.pos) @ camA.f) < zE) != front: continue
        ss_ = np.linspace(0, 1, 26)[:, None]
        Pp = B[None] + o[None] * (lean * ss_ + 0.6 * lean * ss_ ** 2) + Y_[None] * h * (ss_ - 0.18 * ss_ ** 2)
        s2, _ = P2(camA, Pp)
        for jj, t in enumerate(ss_[:, 0]):
            wpx = max(0.5 * k, wid * 0.55 * (1 - 0.8 * t) * ppm)
            splat(al, s2[jj, 0], s2[jj, 1], wpx * 0.45, 0.22 * (1 - 0.5 * t), 'max')
            splat(em, s2[jj, 0], s2[jj, 1], 0.45 * k, 0.025 + 0.10 * t ** 2)
        # beads breaking off the tip
        for b_ in range(2):
            D_ = Pp[-1] + o * (0.008 + 0.012 * b_) + Y_ * (0.012 + 0.02 * b_) * rng.random()
            dq = PA(D_)
            splat(em, dq[0], dq[1], max(0.5 * k, 0.0022 * ppm * (1 - 0.4 * b_)), 0.9 - 0.4 * b_)
    return al, em
def apply_crown(al, em):
    global hdrA
    hdrA = hdrA * (1 - al[..., None]) + WATERC[None, None] * al[..., None]
    hdrA += MOON_C[None, None] * (em * 0.75 + cv2.GaussianBlur(em, (0, 0), 2.0 * k) * 0.30)[..., None]
al_b, em_b = crown(False); apply_crown(al_b, em_b)
# the bird itself, clipped at the surface
ba_v = ba * clip; bc_v = bc * clip[..., None] * BT
paste_sprite(hdrA, bc_v, ba_v, bx0, by0)
bmask = np.zeros((H0, Wd), np.float32); _ix, _iy = int(round(bx0)), int(round(by0))
_xa, _ya, _xb, _yb = max(0, _ix), max(0, _iy), min(Wd, _ix + bw), min(H0, _iy + bh)
bmask[_ya:_yb, _xa:_xb] = ba_v[_ya - _iy:_yb - _iy, _xa - _ix:_xb - _ix]
# moon rim on the edge facing the moon (up-right)
rim = np.clip(ba_v - np.roll(np.roll(ba_v, -2, 1), 2, 0) * 1.0, 0, 1)
rim = cv2.GaussianBlur(rim, (0, 0), 0.7 * k + 0.2)
paste_sprite(hdrA, MOON_C[None, None] * rim[..., None] * 0.35, np.zeros_like(rim), bx0, by0)
# gold flecks peeling off the bird where it meets the water (字迹 beginning to loosen)
for j in range(18):
    t = rng.random()
    p = tail_s + (beak_s - tail_s) * (0.40 + 0.25 * t) + np.array([rng.normal(0, 16) - 10, rng.normal(0, 7)]) * k
    if p[1] > Es[1]: continue
    add_gauss(hdrA, p[0], p[1], 0.6 * k, GOLD, rng.uniform(0.3, 1.2))
al_f, em_f = crown(True); apply_crown(al_f, em_f)
# airborne droplets (ballistic) - a few catch the bird's gold
dl = np.zeros((H0, Wd), np.float32); dg = np.zeros((H0, Wd), np.float32)
for j in range(90):
    th_ = rng.uniform(0, 2 * np.pi); o = np.array([math.cos(th_), 0, math.sin(th_)])
    vh, vv, tau = rng.uniform(0.3, 1.1), rng.uniform(0.8, 1.9), rng.uniform(0.06, 0.24)
    p = E + o * (0.06 + vh * tau) + Y_ * max(0.0, 0.08 + vv * tau - 4.9 * tau * tau)
    v3 = o * vh + Y_ * (vv - 9.8 * tau)
    q = PA(p); q2 = PA(p + v3 * 0.01)
    if 0 <= q[0] < Wd and 0 <= q[1] < H0 and bmask[int(q[1]), int(q[0])] > 0.3 and rng.random() < 0.8: continue
    ang = math.atan2(q2[1] - q[1], q2[0] - q[0]); rpx = max(0.45 * k, rng.uniform(0.0008, 0.0030) ** 1.0 * ppm)
    tgt = dg if rng.random() < 0.22 else dl
    splat_e(tgt, q[0], q[1], rpx * 1.5, rpx, ang, rng.uniform(0.25, 1.1))
hdrA += MOON_C[None, None] * (dl * 0.9)[..., None] + GOLD[None, None] * (dg * 0.9 + cv2.GaussianBlur(dg, (0, 0), 3 * k) * 0.5)[..., None]
# foam ring at the base
fm = np.zeros((H0, Wd), np.float32)
for t_ in np.linspace(0, 2 * np.pi, 140, endpoint=False):
    rr = 0.07 + 0.035 * rng.random()
    q = PA(E + np.array([math.cos(t_) * rr, 0.003, math.sin(t_) * rr]))
    splat(fm, q[0], q[1], max(0.7 * k, 0.006 * ppm) * rng.uniform(0.7, 1.6), rng.uniform(0.3, 1.0), 'max')
hdrA = hdrA * (1 - fm[..., None] * 0.45) + hexlin('#C9D6EE')[None, None] * (fm * 0.10)[..., None]
print('splash + bird %.1fs' % (time.time() - t0), flush=True)

# ---- gold trail (v11): the m8 bird path 45.7 -> 49.5 s seen from camA.  Rising leg: from 玄奘's leaf straight up out of frame;
# the apex (47.3 s, 一弧掠月 = F8m) is above the frame; falling leg: slanting in from the top, down into the bird's tail.
# Brightness by age (previz: oldest 25 %, newest 100 %; here 45 % so the thin rising leg still reads).  The last stretch is bent onto this frame's bird (its entry
# point is 1.6 m nearer the camera than m8's E, but lands within ~20 px of it on screen).
LEAF = np.array([-1.25, YS + 1.05, 7.65]); leaf_s = PA(LEAF)   # 玄奘's standing leaf (for the note)
import m8
def sl2uw(P):
    P = np.atleast_2d(np.asarray(P, float)); q = m8.UW_LEAF + P[:, :1] * m8._f - P[:, 1:2] * m8._lft
    return np.stack([q[:, 0], P[:, 2] + m8.DEPTH, q[:, 1]], -1)
TT = np.arange(m8.TL, m8.TENT + 1e-9, 0.0005)
BP3 = sl2uw(np.asarray(m8.bird_pos(TT)).reshape(len(TT), -1)[:, :3])
PP = P2(camA, BP3)[0]; dP = np.linalg.norm(BP3 - camA.pos[None], axis=1)
TF = (TT - m8.TL) / (m8.TENT - m8.TL)
tgt = tail_s + ax_b * 4 * k
fall = np.where(TT > 48.8)[0]
icut = int(fall[np.argmin(np.linalg.norm(PP[fall] - tgt[None], axis=1))])
bend = smoothstep(49.10, float(TT[icut]), TT)[:, None] * (tgt - PP[icut])[None]
PP = (PP + bend)[:icut + 1]; dP = dP[:icut + 1]; TF = TF[:icut + 1]
print('trail: leaf %s  cut %.3fs %s  bend %s px' % (np.round(PP[0] / k), TT[icut], np.round(PP[-1] / k), np.round((tgt - (PP[-1] - bend[icut])) / k, 1)))
inside = (PP[:, 0] > -30 * k) & (PP[:, 0] < Wd + 30 * k) & (PP[:, 1] > -30 * k) & (PP[:, 1] < H0)
legs, j = [], 0
while j < len(PP):
    if inside[j]:
        j1 = j
        while j1 + 1 < len(PP) and inside[j1 + 1]: j1 += 1
        if j1 - j > 3: legs.append((j, j1))
        j = j1 + 1
    else: j += 1
DS = 0.5 * k          # resample spacing
RS = []
for (j0, j1) in legs:
    q = PP[j0:j1 + 1]; L_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    u = np.arange(0, L_[-1], DS)
    RS.append(np.stack([np.interp(u, L_, q[:, 0]), np.interp(u, L_, q[:, 1]), np.interp(u, L_, TF[j0:j1 + 1]), np.interp(u, L_, dP[j0:j1 + 1])], -1))
    print('  leg %d px, t %.2f-%.2f' % (L_[-1] / k, TT[j0], TT[j1]))
RS = np.vstack(RS)
vis = np.ones(len(RS), bool)
for i, (x_, y_, f_, d_) in enumerate(RS):
    if 0 <= x_ < Wd and 0 <= y_ < H0 and TA[int(y_), int(x_)] < d_ - 0.05: vis[i] = False
tl = np.zeros((H0, Wd), np.float32)
AMP = 0.27 * DS / (1.14 * k)
for (x_, y_, f_, d_), v_ in zip(RS, vis):
    if v_: splat(tl, x_, y_, (0.55 + 0.75 * f_) * k, AMP * (0.45 + 0.55 * f_))   # previz: 0.25 + 0.75 f; lifted so the old leg reads
# loose 字迹 shed along the way: older ones have spread and sunk a little
wts = (0.4 + 0.6 * RS[:, 2]) * vis; wts = wts / wts.sum()
nrm_all = np.gradient(RS[:, :2], axis=0); nrm_all = np.stack([-nrm_all[:, 1], nrm_all[:, 0]], -1)
nrm_all /= (np.linalg.norm(nrm_all, axis=1, keepdims=True) + 1e-9)
for jj in rng.choice(len(RS), 170, p=wts):
    t = RS[jj, 2]
    p = RS[jj, :2] + nrm_all[jj] * rng.normal(0, (2 + 13 * (1 - t)) * k) + np.array([0, (1 - t) * 10 * k * rng.random()])
    splat(tl, p[0], p[1], rng.uniform(0.45, 0.85) * k, rng.uniform(0.15, 1.0) * (0.25 + 0.75 * t) * 0.9)
hdrA += GOLD[None, None] * (tl + cv2.GaussianBlur(tl, (0, 0), 3 * k) * 0.6 + cv2.GaussianBlur(tl, (0, 0), 12 * k) * 0.25)[..., None]
add_star_sprite(hdrA, PP[0][0], PP[0][1], GOLD, amp=0.10, core=1.0 * k + 0.3, halo=8 * k)
print('trail %.1fs' % (time.time() - t0), flush=True)

# ======================================================================== UNDERWATER HALF (F8a's hall)
# v11: the air half's random draws changed (bird flipped, new trail); the underwater half picks up v10's random stream
# (captured at this line in v10) so it stays pixel-identical.
rng.bit_generator.state = {'bit_generator': 'PCG64', 'has_uint32': 0, 'uinteger': 0,      # same at 960 and 2559 px wide
                           'state': {'state': 305993882209375997850725120536403591944, 'inc': 7937318808080196428804369945471644491}}
root_hairs(hdrU, camU, tr, ctx, W['segs'], rng, dmax=12.0)
def skin_pt(g, toward, frac=0.55, up=0.55):
    p = g['A2'] + g['u'] * (np.dot(g['C'] - g['A2'], g['u']) * frac)
    side = np.asarray(toward, float) - p; side = side - (side @ g['u']) * g['u']; side[1] = 0; side = nz(side)
    return p + (side * math.cos(up) + Y_ * math.sin(up)) * g['r'] * 1.02
for nm in LINKS:
    g = S[nm]
    a = skin_pt(xz, g['C'], 0.5); b = skin_pt(g, xz['C'], 0.5)
    m = (a + b) / 2 + np.array([0, 0.45 + 0.1 * rng.random(), 0])
    pts = [a, a + (m - a) * 0.5 + np.array([0, 0.18, 0]), m, b + (m - b) * 0.5 + np.array([0, 0.15, 0]), b]
    silk(hdrU, camU, tr, pts, SILVER * 0.7, amp=0.16, w=0.9, glint=0, rng=rng)
eelgrass(hdrU, camU, tr, ctx, [(3.6, 5.0, 4, 1.2), (4.6, 8.0, 4, 1.3)], rng)
for b in [(0.85, 0.0, 4.6), (-1.7, 0.0, 5.0), (1.2, 0.0, 7.4)]:
    bubble_trail(hdrU, camU, tr, np.array(b), 9, rng, rise=1.3, rmax=0.014, amp=0.8)
# 玄奘's stem below the surface: the same cyan as its leaf veins, so leaf -> stem -> root reads as one thing
st = [s for s in W['stems'] if s['name'] == '玄奘'][0]
Pst = st['P']; Pst = Pst[Pst[:, 1] < YS - 0.02]
fine = catmull(Pst, 300)
s2, z2 = P2(camU, fine); dd2 = np.linalg.norm(fine - camU.pos[None], axis=1)
gl = np.zeros((H0, Wd), np.float32)
for j in range(len(fine) - 1):
    x0_, y0_ = s2[j]
    if not (0 <= x0_ < Wd and yw(x0_) < y0_ < H0): continue
    if tr['Tc'][int(y0_), int(x0_)] < dd2[j] - 0.15: continue
    w_ = max(1, int(0.058 * 2 * camU.F / dd2[j] * 0.8))
    cv2.line(gl, (int(s2[j, 0] * 16), int(s2[j, 1] * 16)), (int(s2[j + 1, 0] * 16), int(s2[j + 1, 1] * 16)), float(np.exp(-SIG_T.mean() * dd2[j] * 0.5)), w_, cv2.LINE_AA, 4)
hdrU += CYAN[None, None] * (cv2.GaussianBlur(gl, (0, 0), 0.8 * k + 0.3) * 0.10 + cv2.GaussianBlur(gl, (0, 0), 6 * k) * 0.08)[..., None]
for j in range(26):
    q = fine[rng.integers(0, len(fine))] + rng.normal(0, 0.06, 3)
    sq = PU(q)
    if 0 <= sq[0] < Wd and yw(sq[0]) < sq[1] < H0: add_gauss(hdrU, sq[0], sq[1], 0.6 * k, CYAN, rng.uniform(0.2, 0.7))
# the root's cut face: silt with the faint glow leaking through (one more soft halo so it reads at this distance)
cf = PU(xz['C'] + xz['u'] * 0.02); rfp = xz['r'] * camU.F / float(np.linalg.norm(xz['C'] - camU.pos))
E1f = nz(np.cross(Y_, xz['u'])); E2f = np.cross(xz['u'], E1f)
ring = np.array([xz['C'] + xz['u'] * 0.01 + xz['r'] * 0.97 * (math.cos(a) * E1f + math.sin(a) * E2f) for a in np.linspace(0, 2 * np.pi, 64, endpoint=False)])
rs, _ = P2(camU, ring)
fmask = np.zeros((H0, Wd), np.float32); cv2.fillPoly(fmask, [np.round(rs * 4).astype(np.int32)], 1.0, cv2.LINE_AA, 2)
nzf = cv2.resize(fbm_tile(256, 1.6, 23, kmin=5), (Wd, H0)); nzf = (nzf - nzf.min()) / (nzf.max() - nzf.min())
hdrU += hexlin('#FFD9A0')[None, None] * (cv2.GaussianBlur(fmask, (0, 0), 1.2 * k) * (0.006 + 0.020 * nzf ** 2))[..., None]
for a in np.linspace(0, 2 * np.pi, 8, endpoint=False) + 0.3:
    hp = PU(xz['C'] + xz['u'] * 0.01 + xz['r'] * 0.58 * (math.cos(a) * E1f + math.sin(a) * E2f))
    add_gauss(hdrU, hp[0], hp[1], 0.9 * k, hexlin('#FFD9A0'), rng.uniform(0.04, 0.11))
hdrU += hexlin('#FFD9A0')[None, None] * (cv2.GaussianBlur(fmask, (0, 0), rfp * 0.8) * 0.010)[..., None]
# marine snow + motes in the beam on 玄奘's root
shaft = []
for j in range(70):
    t = rng.random(); base = np.array([-0.7, 0.35, 6.5]) + rng.normal(0, 0.45, 3) * np.array([1, 0.2, 1])
    shaft.append(base + LW * t * 7.0)
particles(hdrU, camU, tr, ctx, rng, n=int(1500 * max(SS, 0.6)), dmax=11.0, shaft_pts=np.array(shaft), amp=1.0)
print('hall overlays %.1fs' % (time.time() - t0), flush=True)

# ---- the dive below the waterline: cavity bubbles, the 字迹 helix, the fish forming head first
TOP = np.array([Es[0] + 2 * k, yw(Es[0]) + 3 * k])
Lf = 0.84 * camU.F / 2.1
ANG = -157.0
TAILP = np.array([Es[0] + 34 * k, TOP[1] + 150 * k])
NOSE = TAILP - Lf * np.array([math.cos(math.radians(ANG)), math.sin(math.radians(ANG))])
axis = catmull([TOP, TOP + np.array([-9, 55]) * k, TOP + np.array([8, 108]) * k, TAILP], 600)
aseg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(axis, axis=0), axis=1))]; at = aseg / aseg[-1]
def ax_at(t): return np.array([np.interp(t, at, axis[:, 0]), np.interp(t, at, axis[:, 1])])
# warm glow in the water around the stream
add_gauss(hdrU, (TOP[0] + TAILP[0]) / 2, (TOP[1] + TAILP[1]) / 2, 80 * k, GOLD, 0.020)
add_gauss(hdrU, TOP[0], TOP[1] + 10 * k, 40 * k, GOLD, 0.022)
# helix geometry
TURNS = 2.7; PH0 = 0.4
def helix(t):
    a = ax_at(t); R = (36 * (1 - t) ** 1.2 + 6) * k; ph = PH0 + 2 * np.pi * TURNS * t
    return a + np.array([R * math.sin(ph), 0.30 * R * math.cos(ph)]), math.cos(ph), R
hs = np.linspace(0, 1, 3000); HP = np.array([helix(t)[0] for t in hs])
hl = np.r_[0, np.cumsum(np.linalg.norm(np.diff(HP, axis=0), axis=1))]
TXT = fish9.TEXT
em_back = np.zeros((H0, Wd), np.float32); em_front = np.zeros((H0, Wd), np.float32)
def put_glyph(L, ch, cx, cy, size, rot, sxk, amp):
    f = font(SERIF, max(6, int(size)))
    n = int(size * 1.8) + 4
    im = Image.new('L', (n, n), 0); ImageDraw.Draw(im).text((n / 2, n / 2), ch, font=f, fill=255, anchor='mm')
    im = im.rotate(rot, resample=Image.BICUBIC)
    g = np.asarray(im, np.float32) / 255
    g = cv2.resize(g, (max(2, int(n * sxk)), n), interpolation=cv2.INTER_AREA)
    h, w = g.shape; x0, y0 = int(cx - w / 2), int(cy - h / 2)
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(Wd, x0 + w), min(H0, y0 + h)
    if xa < xb and ya < yb: L[ya:yb, xa:xb] += g[ya - y0:yb - y0, xa - x0:xb - x0] * amp
pos = 6 * k; ci = 0; glyphs = []
while ci < len(TXT):
    j = int(np.searchsorted(hl, pos))
    if j >= len(hs): break
    t = hs[j]; (gx_, gy_), cphi, R = helix(t)
    size = (25 * (1 - t) + 12 * t) * k
    nxt = HP[min(j + 8, len(HP) - 1)] - HP[max(j - 8, 0)]
    tilt = float(np.clip(-math.degrees(math.atan2(nxt[1], abs(nxt[0]) + 1e-6)) * 0.25 * np.sign(nxt[0]), -22, 22))
    sxk = 0.55 + 0.45 * abs(cphi)
    amp = (0.32 + 0.68 * smoothstep(-0.3, 0.6, cphi)) * (0.55 + 0.45 * smoothstep(0.0, 0.12, t))
    glyphs.append((TXT[ci], gx_, gy_, size, tilt, sxk, amp, cphi > -0.1))
    pos += size * (1.02 + 0.25 * (1 - abs(cphi))); ci += 1
print('helix glyphs', len(glyphs), 'of', len(TXT), flush=True)
for ch, gx_, gy_, size, tilt, sxk, amp, fr in glyphs:
    put_glyph(em_front if fr else em_back, ch, gx_, gy_, size, tilt, sxk, amp)
# loose glyph fragments right under the waterline: the bird coming apart
for j, ch in enumerate('玄奘独行'):
    cx_ = TOP[0] + rng.uniform(-52, 52) * k; cy_ = TOP[1] + rng.uniform(4, 30) * k
    put_glyph(em_back if j % 2 else em_front, ch, cx_, cy_, rng.uniform(22, 30) * k, rng.uniform(-50, 50), 1.0, rng.uniform(0.25, 0.5))
def add_em(L, gain):
    global hdrU
    hdrU += GOLD[None, None] * (L * 0.95 * gain + cv2.GaussianBlur(L, (0, 0), 1.6 * k) * 0.55 * gain + cv2.GaussianBlur(L, (0, 0), 7 * k) * 0.22 * gain)[..., None]
add_em(em_back, 0.8)
# the helix ribbon itself (faint gold thread through the glyph centres) + dust
rb = np.zeros((H0, Wd), np.float32)
for j in range(0, len(HP), 2):
    _, cphi, R = helix(hs[j])
    splat(rb, HP[j, 0], HP[j, 1], 0.6 * k, 0.05 * (0.4 + 0.6 * (cphi > 0)))
for j in range(320):
    t = rng.random(); (p0, cphi, R) = helix(t)
    p = p0 + rng.normal(0, (3 + 9 * (1 - t)) * k, 2)
    splat(rb, p[0], p[1], rng.uniform(0.45, 0.8) * k, rng.uniform(0.2, 0.9))
# bubbles: big cavity bubbles at the top, a narrowing column down to the fish
BUB = []
for (dx, dy, R) in ((-6, 10, 25), (24, 20, 15), (-30, 30, 12), (8, 44, 10), (-14, 58, 8), (30, 50, 7), (40, 14, 9), (-44, 12, 8)):
    BUB.append((TOP[0] + dx * k, TOP[1] + dy * k, R * k))
for j in range(150):
    t = rng.random() ** 0.85; a = ax_at(t)
    spread = (34 * (1 - t) + 9) * k
    R = max(0.9, (8.5 * (1 - t) ** 1.3 + 1.6) * rng.uniform(0.45, 1.25)) * k
    BUB.append((a[0] + rng.normal(0, spread), a[1] + rng.normal(0, spread * 0.45), R))
for (bx_, by_, R) in sorted(BUB, key=lambda b: b[2]):
    if by_ - R < yw(bx_): continue
    bubble(hdrU, bx_, by_, R, sc, amp=0.9, warm=0.8)
add_em(em_front, 1.0)
hdrU += GOLD[None, None] * (rb + cv2.GaussianBlur(rb, (0, 0), 2.5 * k) * 0.5)[..., None] * 0.9
# the fish: head formed, tail still glyphs
Fq = fish9.fish_sprite(int(Lf * 1.2) + 40, drift=0, seed=3, mirror_text=True)
h_, w_ = Fq['al'].shape; gy_, gx_ = np.mgrid[0:h_, 0:w_].astype(np.float32)
s_f = (gx_ - Fq['nose'][0]) / (Fq['tail'][0] - Fq['nose'][0])
nz_ = cv2.resize(fbm_tile(256, 1.5, 7, kmin=6), (w_, h_)); nz_ = (nz_ - nz_.min()) / (nz_.max() - nz_.min())
form = smoothstep(0.97, 0.52, s_f + 0.16 * (nz_ - 0.5))
al0 = Fq['al'].copy()
Fq['al'] = al0 * (0.12 + 0.88 * form); Fq['col'] = Fq['col'] * (0.12 + 0.88 * form)[..., None]
edge = np.clip(al0 - cv2.erode(al0, np.ones((3, 3), np.uint8), iterations=max(1, int(2 * k))), 0, 1)
Fq['em'] = Fq['em'] + edge * (1 - form) * 0.55
dfish = 2.1
tm = np.exp(-SIG_T * dfish * 0.35)
fc = (NOSE + TAILP) / 2
fwa, fM = fish9.place(hdrU, Fq, tuple(NOSE), ANG, Lf, flip=True, tint=tm * 1.05, fog=tr['fogN'][int(fc[1]), int(fc[0])] * 0.8, gold=1.2)
# a few glyphs swirling right at the tail where it is still being written
em2 = np.zeros((H0, Wd), np.float32)
for j, ch in enumerate('滴水未进'):
    p = TAILP + np.array([math.cos(math.radians(ANG)), math.sin(math.radians(ANG))]) * (-8 + 9 * j) * k + rng.normal(0, 3, 2) * k
    put_glyph(em2, ch, p[0], p[1], 11 * k, -(ANG + 180) + rng.uniform(-20, 20), 1.0, 0.9)
add_em(em2, 0.9)
print('dive %.1fs' % (time.time() - t0), flush=True)

# ======================================================================== COMPOSITE: waterline, meniscus, lens drops
Yw2 = YW[None, :]
m = smoothstep(Yw2 - 0.8 * k, Yw2 + 0.8 * k, yy)
hdr = hdrA * (1 - m[..., None]) + hdrU * m[..., None]
dy_ = yy - Yw2
hdr *= (1 - 0.42 * np.exp(-((dy_ - 7 * k) / (5 * k)) ** 2) * (dy_ > 0))[..., None]
hdr += hexlin('#BFD6EE')[None, None] * (np.exp(-(dy_ / (1.0 * k)) ** 2) * 0.10 + np.exp(-((dy_ + 3 * k) / (4 * k)) ** 2) * 0.012)[..., None]
# water drops on the dome above the line: each a tiny inverted lens
DROPS = [(118, 470, 15), (298, 318, 9), (514, 494, 19), (668, 118, 7), (1574, 474, 15), (1722, 252, 11), (1842, 424, 8), (1192, 500, 6), (1010, 210, 5)]
base_img = hdr.copy()
for (cx_, cy_, R) in DROPS:
    cx_, cy_, R = cx_ * k, cy_ * k, R * k
    x0, x1, y0, y1 = int(cx_ - R - 3), int(cx_ + R + 4), int(cy_ - R * 1.15 - 3), int(cy_ + R * 1.15 + 4)
    x0, y0 = max(0, x0), max(0, y0); x1, y1 = min(Wd, x1), min(H0, y1)
    gx2, gy2 = xx[y0:y1, x0:x1] + 0.5 - cx_, (yy[y0:y1, x0:x1] + 0.5 - cy_) / 1.12
    rho = np.hypot(gx2, gy2) / R
    disk = np.clip((1 - rho) * R + 0.5, 0, 1)
    sx2 = (cx_ - gx2 * 2.6).astype(np.float32); sy2 = (cy_ - gy2 * 1.12 * 2.6).astype(np.float32)
    inv = cv2.remap(base_img, sx2, sy2, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    inv = inv * (0.55 + 0.45 * (1 - rho ** 3).clip(0, 1))[..., None]
    rimd = np.exp(-((rho - 0.93) / 0.07) ** 2)
    out = base_img[y0:y1, x0:x1] * (1 - disk[..., None]) + inv * disk[..., None]
    out *= (1 - 0.55 * rimd * disk)[..., None]
    hx, hy = gx2 / R - 0.35, gy2 / R + 0.40
    out += MOON_C[None, None] * (np.exp(-(hx ** 2 + hy ** 2) / 0.012) * 0.35 * disk)[..., None]
    lo = np.exp(-((rho - 0.70) / 0.12) ** 2) * smoothstep(0.1, 0.8, gy2 / R)
    out += hexlin('#BFD6EE')[None, None] * (lo * 0.03 * disk)[..., None]
    hdr[y0:y1, x0:x1] = out
print('composite %.1fs' % (time.time() - t0), flush=True)
hdr = bloom(hdr, 0.30)
disp = finish(hdr * 1.05, bg_top='#000000', bg_bot='#000000', vignette=0.30, grain=0.010, seed=3)
np.save('/tmp/f9w_disp_%d.npy' % Wd, disp.astype(np.float16))
clean = subtitle(disp, '顺着实体，找到它的那页 Wiki', scale=sc)
save(clean, OUT + '_clean.png')
# ---------------------------------------------------------------- labelled storyboard version
lab = tag(clean, 'F8w · 0:49.5', '入水：半水半天，鸟化成鱼', scale=sc)
N = Notes(Wd, H0, sc)
N.note((330 * k, yw(330 * k)), (40 * k, 556 * k), ['水线：半水半天', '上半 = F7 荷塘月色，下半 = F8a 藕殿'])
bmid = tail_s + (beak_s - tail_s) * 0.35
N.note((bmid[0] - 8 * k, bmid[1]), (bmid[0] - 520 * k, bmid[1] - 140 * k), ['翠鸟收翅扎进水里（翠蓝背、橙腹）', '金色轨迹 = 一弧掠月：从玄奘叶直上出画，', '顶点在画外（F8m），再斜着落进水里'])
hm = ax_at(0.45)
N.note([(hm[0] - 30 * k, hm[1]), (TAILP[0] + 6 * k, TAILP[1] + 14 * k)], (hm[0] - 540 * k, hm[1] + 30 * k),
       ['字迹在气泡里松开，再缠成鱼', '（= 26.55 s 化鸟倒过来）', '鱼头先成形，尾巴还是字'])
pts_leaf = [(leaf_s[0] + 100 * k, leaf_s[1] + 4 * k)] + ([hero_xy] if hero_xy else [])
N.note(pts_leaf, (leaf_s[0] + 150 * k, leaf_s[1] + 70 * k), ['玄奘立叶：青色叶脉，#02 在正上方', '旁边的粉荷金莲蓬接 F7'])
stm = PU(fine[len(fine) // 2])
N.note([(stm[0], stm[1]), (cf[0] + 10 * k, cf[1])], (cf[0] + 70 * k, cf[1] - 150 * k), ['一片叶 → 一根茎 → 一节藕', '藕早已切好：断面蒙泥、隐约透光'])
# v10: the far campfire on the 鸣沙山 crest (dune10 / previz fire), as seen from camA
import m8, sketch8 as S8
_v = np.asarray(S8.FIRE, float) - m8.uw2sl(np.asarray(camA.pos, float))
_az = math.radians(-math.degrees(math.atan2(_v[1], _v[0])) - 10.0); _el = math.atan2(_v[2], math.hypot(_v[0], _v[1]))
fire_s = PA(camA.pos + 60.0 * np.array([math.cos(_el) * math.sin(_az), math.sin(_el), math.cos(_el) * math.cos(_az)]))
print('fire on screen', np.round(np.asarray(fire_s) / k, 1))
N.note((fire_s[0], fire_s[1] + 1 * k), (1000 * k, 118 * k), ['鸣沙山脊上的篝火 = 开场的营地', '月亮刚升过沙脊，坡面背光'], attach='b')   # r25: above the moon, clear of the lotus
lab = N.apply(lab)
save(lab, OUT + '_labeled.png')
print('done %.1fs' % (time.time() - t0))
