# previz_export.py — scene + camera / bird paths for the ch2 26–40 s three.js previz (Remotion: Ch2Previz)
# units: world units u (1 u = 0.39 m), y up.  Output -> harness-rag-opening/public/ch2previz/
import sys, os, math, json
sys.argv = ['x']
os.chdir('/data/ch2_concept'); sys.path.insert(0, '/data/ch2_concept')
import numpy as np
from math import exp, log
import frames8 as F8
from frames8 import *
import frames6 as F6, bendpond as BP
from frames6 import _ts
from geo7 import solve_B, DB, HC, CEIL, M_PER_U

OUT = '/data/harness-rag-opening/public/ch2previz'
os.makedirs(OUT, exist_ok=True)
W, H = 1920, 1080
camB, Bb = solve_B(1 / 9, 0.30 * W, 0.72 * H, 28.0, W, H)
_, camC = cams7(1.0)
F8.install((camB, camC))
U_ = M_PER_U

# ------------------------------------------------------------------ motion model (same code as curve7.py)
_src = open('curve7.py').read()
exec(_src[_src.index('def pchip'):_src.index('# ------------------------------------------------------------------ figure')].split('t = np.linspace(T0, TE, 1400)')[0])
kB = ([TC, T1, 31.8, T3, 33.9, TB, 35.2, TE], [-72.9, -73.0, -74.4, -76.0, -84.5, -90.0, -90.0, -90.0])
pitch_k = lambda t: float(pchip(*kB, [t])[0])

def nrm(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
def sstep(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def sstep5(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * t * (t * (6 * t - 15) + 10)
def basis_from(f, up=(0, 1, 0), roll=0.0):
    f = nrm(f); r = nrm(np.cross(f, up)); u = np.cross(r, f)
    if roll:
        c, s = math.cos(math.radians(roll)), math.sin(math.radians(roll)); r, u = c * r + s * u, -s * r + c * u
    return r, u, f
def quat_from_basis(r, u, f):            # three.js camera: X = r, Y = u, Z = -f
    m = np.stack([r, u, -f], 1)
    tr = m[0, 0] + m[1, 1] + m[2, 2]
    if tr > 0:
        s = 0.5 / math.sqrt(tr + 1.0); w = 0.25 / s; x = (m[2, 1] - m[1, 2]) * s; y = (m[0, 2] - m[2, 0]) * s; z = (m[1, 0] - m[0, 1]) * s
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = 2.0 * math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]); w = (m[2, 1] - m[1, 2]) / s; x = 0.25 * s; y = (m[0, 1] + m[1, 0]) / s; z = (m[0, 2] + m[2, 0]) / s
    elif m[1, 1] > m[2, 2]:
        s = 2.0 * math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]); w = (m[0, 2] - m[2, 0]) / s; x = (m[0, 1] + m[1, 0]) / s; y = 0.25 * s; z = (m[1, 2] + m[2, 1]) / s
    else:
        s = 2.0 * math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]); w = (m[1, 0] - m[0, 1]) / s; x = (m[0, 2] + m[2, 0]) / s; y = (m[1, 2] + m[2, 1]) / s; z = 0.25 * s
    q = np.array([x, y, z, w]); return q / np.linalg.norm(q)
def slerp(q0, q1, a):
    d = float(np.dot(q0, q1))
    if d < 0: q1 = -q1; d = -d
    if d > 0.9995: q = q0 + a * (q1 - q0); return q / np.linalg.norm(q)
    th = math.acos(d); return (math.sin((1 - a) * th) * q0 + math.sin(a * th) * q1) / math.sin(th)
def q_to_basis(q):
    x, y, z, w = q
    m = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    return m[:, 0], m[:, 1], -m[:, 2]
def beam_at(y):                           # point on the moon beam (through the target) at height y
    return T_W + DB * (y / DB[1])

VF_A = math.degrees(2 * math.atan(10.125 / 135.0))     # 135 mm on the 16:9 full-frame crop
VF_B = VF                                              # 28 mm
HF_A = math.degrees(2 * math.atan(18.0 / 135.0))
hd = nrm([DB[0], DB[2]])
qB = quat_from_basis(camB.r, camB.u, camB.f); qC = quat_from_basis(camC.r, camC.u, camC.f)
pB = math.degrees(math.asin(camB.f[1])); pC = math.degrees(math.asin(camC.f[1]))
yB, yC = camB.pos[1], camC.pos[1]
OFF_B = Bb - camB.pos                                  # bird rides at a fixed offset until the brake

def rel_A(t):                                          # bird height relative to camera (m), in-cloud beats
    if t < 26.45: s = (t - 26.0) / 0.45; return -2.6 + 8.6 * (1 - s) ** 2
    if t < 27.6: return -2.6 + 0.8 * sstep(26.45, 27.6, t)
    if t < 29.6: return -1.8 + 0.12 * math.sin((t - 27.6) * 2.3)
    return -1.8 + 0.12 * math.sin(2.0 * 2.3) - 8.6 * ((t - 29.6) / 0.4) ** 2

def pose_A(t):
    orb = math.radians(-15.0) * (1 - sstep(26.0, 29.6, t))
    c, s = math.cos(orb), math.sin(orb); dh2 = np.array([c * hd[0] - s * hd[1], s * hd[0] + c * hd[1]])
    pit = -5.0 if t <= 29.6 else -5.0 - 27.0 * ((t - 29.6) / 0.4) ** 2
    dh_m = 30.0 - 15.0 * sstep(29.6, 30.0, t)
    yb = (cam_h(t) + rel_A(t)) / U_; Pb = beam_at(yb)
    yc = cam_h(t) / U_
    right_h = np.array([-dh2[1], dh2[0]])               # horizontal right of the view direction
    lat = (dh_m / U_) * math.tan(math.radians(0.045 * HF_A))
    cx = Pb[0] - dh2[0] * dh_m / U_ + right_h[0] * lat * 0; cz = Pb[2] - dh2[1] * dh_m / U_
    f = np.array([math.cos(math.radians(pit)) * dh2[0], math.sin(math.radians(pit)), math.cos(math.radians(pit)) * dh2[1]])
    shake = 0.05 * math.sin(t * 17.0) + 0.03 * math.sin(t * 29.0 + 1.3)
    r, u, f = basis_from(f, roll=shake)
    return np.array([cx, yc, cz]), r, u, f, VF_A, Pb, dh2

def h_u(t):
    if t <= T3: return yB + (cam_h(t) - cam_h(T1)) * (yB - yC) / (cam_h(T1) - cam_h(T3))
    return yC * cam_h(t) / cam_h(T3)
def line_pos(h):
    a = (yB - h) / (yB - yC); return camB.pos + a * (camC.pos - camB.pos)

# final top-down orientation: image-up turned ~20 deg; pick the sign that leaves the bird pointing up-right on screen
fC_h = nrm([camC.f[0], camC.f[2]])
BIRD_T3 = None
def top_quat(sign):
    a = math.radians(20.0 * sign); upv = np.array([math.cos(a) * fC_h[0] - math.sin(a) * fC_h[1], 0, math.sin(a) * fC_h[0] + math.cos(a) * fC_h[1]])
    f = np.array([0.0, -1.0, 0.0]); r = nrm(np.cross(f, upv)); u = np.cross(r, f)
    return quat_from_basis(r, u, f), r, u

def pose_BC(t):
    h = h_u(t)
    if t <= T3:
        P = line_pos(h)
        a = np.clip((pitch_k(t) - pB) / (pC - pB), 0, 1); q = slerp(qB, qC, a)
    else:
        PL = line_pos(h); PF = np.array([T_W[0], h, T_W[2]])
        w = sstep5(T3, TB + 0.6, t); P = PL + w * (PF - PL); P[1] = h
        a = np.clip((pitch_k(t) - pC) / (-90.0 - pC), 0, 1); q = slerp(qC, QF, a)
    r, u, f = q_to_basis(q)
    return P, r, u, f, VF_B

def bird_BC(t):
    if t <= T3:
        P, *_ = pose_BC(t); return P + OFF_B
    b3 = pose_BC(T3)[0] + OFF_B
    if t >= TL: return np.array([T_W[0], 0.35, T_W[2]])
    hb = bird_h(t) / U_ * (b3[1] / (bird_h(T3) / U_))
    a = 1 - hb / b3[1]
    P = b3 + a * (np.array([T_W[0], 0.35, T_W[2]]) - b3); P[1] = max(hb, 0.35); return P

# choose the yaw sign
b3 = pose_BC(T3)[0] + OFF_B; land_dir = nrm([T_W[0] - b3[0], T_W[2] - b3[2]])
best = None
for sg in (1, -1):
    q, r, u = top_quat(sg)
    ang = math.degrees(math.atan2(float(np.dot([land_dir[0], 0, land_dir[1]], r)), float(np.dot([land_dir[0], 0, land_dir[1]], u))))  # + = clockwise from up
    if best is None or abs(ang - 30) < abs(best[1] - 30): best = (sg, ang, q)
YAW_SIGN, LAND_ANG, QF = best
print('yaw sign', YAW_SIGN, 'bird heading on screen at landing %.0f deg from up' % LAND_ANG)

# ------------------------------------------------------------------ bird after the cut: rides, then peels off in SCREEN space
# v2: the bird no longer turns a corner at T3.  It rides the camera until T_S, then its on-screen position eases from the
# shoulder to the target leaf (40 % of the way at F6c 33.4 s, as drawn) while its depth eases from 10 m to the leaf.
T_S = 32.6
T_LAND = np.array([T_W[0], 0.35, T_W[2]])
def cam_M(t):
    P, r, u, f, vf = pose_BC(t); return P, np.stack([r, u, -f], 1), vf
def sig(L): return np.array([L[0] / -L[2], L[1] / -L[2]]), -L[2]
L_RIDE3 = cam_M(T3)[1].T @ OFF_B
def ride_local(t):
    return cam_M(t)[1].T @ OFF_B if t <= T3 else L_RIDE3
def hermite(ts_, ps, ms, t):
    if t <= ts_[0]: return ps[0]
    if t >= ts_[-1]: return ps[-1]
    k = max(i for i in range(len(ts_) - 1) if ts_[i] <= t)
    h = ts_[k + 1] - ts_[k]; s = (t - ts_[k]) / h
    return ((2 * s**3 - 3 * s**2 + 1) * ps[k] + (s**3 - 2 * s**2 + s) * h * ms[k]
            + (-2 * s**3 + 3 * s**2) * ps[k + 1] + (s**3 - s**2) * h * ms[k + 1])
E_T, E_P, E_M = [T_S, T3, TB, TL], [0.0, 0.40, 0.80, 1.0], [0.0, 0.55, 0.25, 0.0]
e_sc = lambda t: hermite(E_T, E_P, E_M, t)
# depth from the bird's own altitude profile (no braking with the camera): rides at the camera's speed until T_S,
# pulls ahead to 100 m/s by F6c (depth ratio 1.4 there, as drawn), then decelerates to touch the leaf at TL with v = 0
def ray_w(t, s):
    P, M, vf = cam_M(t); return P, M @ nrm([s[0], s[1], -1.0])
def scr_b(t):
    P, M, vf = cam_M(t); sr = sig(ride_local(t))[0]; st = sig(M.T @ (T_LAND - P))[0]
    return sr + e_sc(t) * (st - sr)
_dS = 1.0 / 240
yS = (cam_M(T_S)[0] + OFF_B)[1]
vS = ((cam_M(T_S + _dS)[0] + OFF_B)[1] - (cam_M(T_S - _dS)[0] + OFF_B)[1]) / (2 * _dS)
_P3, _r3 = ray_w(T3, scr_b(T3))
_d3 = 1.4 * np.linalg.norm(L_RIDE3)
y3 = _P3[1] + _r3[1] * _d3
V3 = -100.0 / U_
HB = ([T_S, T3, TL], [yS, y3, T_LAND[1]], [vS, V3, 0.0])
print('bird alt: %.1f m @%.1f (v %.0f m/s) -> %.1f m @F6c (v %.0f) -> leaf @%.1f' % (yS * U_, T_S, vS * U_, y3 * U_, V3 * U_, TL))
def bird_sep(t):
    P, ry = ray_w(t, scr_b(t)); hb = hermite(*HB, t)
    return P + ry * (hb - P[1]) / ry[1]
def bird_BC2(t):
    if t >= TL: return T_LAND.copy()
    if t <= T_S: P, M, vf = cam_M(t); return P + OFF_B
    return bird_sep(t)

# ------------------------------------------------------------------ sample paths
FPS_S = 60
ts = np.round(np.arange(T0, TE + 1e-9, 1.0 / FPS_S), 6)
cam_rows, bird_rows = [], []
BETA = math.radians(32.0)          # body tilted 32 deg into the screen: reads as a profile, as drawn in F6b / F6c
prev_sd = None
for t in ts:
    if t < TC:
        P, r, u, f, vf, Pb, dh2 = pose_A(t); lens = 135
        # bird: head right-up while forming / riding, rotating into the dive during the tuck
        fwdA = nrm(0.95 * r + 0.30 * np.array([0, 1, 0]))
        tuck = sstep(29.6, 29.95, t)
        fb = nrm((1 - tuck) * fwdA + tuck * DB)
        dors = nrm(np.array([0, 1, 0]) * (1 - tuck) + (-f) * 0.6 + tuck * (-np.array([dh2[0], 0, dh2[1]])))
        if t < 26.45: spread, scale = 1.0, 0.0
        elif t < 27.6: spread, scale = 1.0, sstep(26.45, 26.95, t)
        elif t < 29.6: spread, scale = 1.0 - 0.55 * sstep(27.6, 28.2, t), 1.0
        else: spread, scale = 0.45 * (1 - sstep(29.6, 29.9, t)), 1.0
        BP_ = Pb
    else:
        P, r, u, f, vf = pose_BC(t); lens = 28
        M = np.stack([r, u, -f], 1)
        BP_ = bird_BC2(t)
        V = nrm(BP_ - P)
        sb = sig(M.T @ (BP_ - P))[0]; st = sig(M.T @ (T_LAND - P))[0]
        ds = st - sb
        if np.linalg.norm(ds) > 0.02 or prev_sd is None:
            sd = nrm(ds[0] * r + ds[1] * u); prev_sd = sd
        else: sd = prev_sd
        sd = nrm(sd - np.dot(sd, V) * V)
        fb = nrm(math.cos(BETA) * sd + math.sin(BETA) * V)
        dors = nrm(-V - np.dot(-V, fb) * fb)
        # landing: level the body, back up
        land_h = np.array([land_dir[0], 0, land_dir[1]])
        lv = sstep(TL - 0.45, TL - 0.02, t)
        fb = nrm((1 - lv) * fb + lv * land_h)
        dors = nrm((1 - lv) * dors + lv * np.array([0.0, 1.0, 0.0]))
        flare = sstep(TL - 0.32, TL - 0.05, t) * (1 - sstep(TL + 0.05, TL + 0.5, t))
        spread = max(0.35 - 0.2 * sstep(T_S, T3 + 0.4, t), flare) if t < TL + 0.05 else flare
        scale = 1.0
    cam_rows.append([round(float(v), 4) for v in P] + [round(float(v), 6) for v in quat_from_basis(r, u, f)] + [round(float(vf), 4), lens])
    dors = dors - np.dot(dors, fb) * fb
    rgt = nrm(np.cross(dors, fb)); dors = np.cross(fb, rgt)
    bird_rows.append([round(float(v), 4) for v in BP_] + [round(float(v), 5) for v in [*fb, *dors]] + [round(float(spread), 4), round(float(scale), 4)])

# path report: bird on screen + speed
def _scr(i):
    c = cam_rows[i]; b = bird_rows[i]; P = np.array(c[:3]); r, u, f = q_to_basis(np.array(c[3:7]))
    d = np.array(b[:3]) - P; z = np.dot(d, f); th = math.tan(math.radians(c[7] / 2))
    return 0.5 + 0.5 * np.dot(d, r) / z / (th * 16 / 9), 0.5 - 0.5 * np.dot(d, u) / z / th, np.linalg.norm(d) * U_
for tt in (30.2, 32.0, 32.6, 33.0, 33.4, 33.6, 33.8, 34.0, 34.4, 35.0, 35.5, 36.0):
    i = int(round((tt - T0) * FPS_S)); sx, sy, dd = _scr(i)
    v = np.linalg.norm(np.array(bird_rows[min(i + 1, len(ts) - 1)][:3]) - np.array(bird_rows[i - 1][:3])) * FPS_S / 2 * U_
    print('  %.1f bird screen (%.3f, %.3f)  %.1f m from camera  bird speed %.0f m/s  bird alt %.1f m' % (tt, sx, sy, dd, v, bird_rows[i][1] * U_))
_by = np.array([b[1] for b in bird_rows]); _i0 = int((TC - T0) * FPS_S) + 1
print('bird altitude monotone after the cut:', bool(np.all(np.diff(_by[_i0:]) <= 1e-6)))

# ------------------------------------------------------------------ terrain (sinh-spaced grid, fine near the belly)
N = 400; EXT = 3000.0; K = 3.1
uu = np.linspace(-1, 1, N); A_ = EXT / math.sinh(K)
gx = (A_ * np.sinh(K * uu)).astype(np.float32); gz = (A_ * np.sinh(K * uu) - 60.0).astype(np.float32)
print('terrain spacing centre %.1f u, edge %.1f u' % (gx[N // 2] - gx[N // 2 - 1], gx[-1] - gx[-2]))
X, Z = np.meshgrid(gx, gz)
hgt = np.zeros_like(X, np.float32); dd = np.zeros_like(X, np.float32)
for i in range(0, N, 50):
    h_, d_ = BP.terrain(X[i:i + 50].astype(np.float64), Z[i:i + 50].astype(np.float64), with_d=True)
    hgt[i:i + 50] = h_; dd[i:i + 50] = d_
wet = np.clip(1 - np.clip(dd, 0, None) / 6.0, 0, 1) * (dd > -0.5)
hgt.astype('<f4').tofile(OUT + '/terrain_h.bin')
(np.clip(wet, 0, 1) * 255).astype(np.uint8).tofile(OUT + '/terrain_wet.bin')
print('terrain h range', float(hgt.min()), float(hgt.max()))

# ------------------------------------------------------------------ leaves (same sampler as frames8.add_leaves8, no camera culling)
rng = np.random.default_rng(12)
dens0 = int(70000 / LS ** 2) / (2 * PHI * RC * WMAX)
nL = int(dens0 * F8._area_new())
LX, LZ, Ll = BP.water_samples(nL, lmax=F8.LMAX, seed=12)
dL = BP.pond_sd(LX, LZ)
f1 = _ts('lf1', LX, LZ, 140.0, 256, 3.4, 51, 2); f2 = _ts('lf2', LX, LZ, 90.0, 256, 3.2, 52, 3)
blobs = smoothstep(-0.35, 0.65, f1); chan = np.clip(1 - np.abs(f2) / 0.22, 0, 1) ** 2
dT = np.hypot(LX - T_W[0], LZ - T_W[2])
dens = np.clip(np.maximum(blobs * (1 - 0.9 * chan), smoothstep(52, 16, dT)), 0, 1)
dens *= smoothstep(-1.5, -9.0, dL)
wB = np.exp(-(np.abs(Ll) / 75.0) ** 2); dens *= F8.ARM_LEAF + (1 - F8.ARM_LEAF) * wB
acc = (dL < -1.5) & (rng.random(len(LX)) < dens * 0.70) & (dT > 3.2)
LX, LZ, dT = LX[acc], LZ[acc], dT[acc]
lr = rng.uniform(0.32, 0.55, len(LX)) * LS
LX = np.append(LX, T_W[0]); LZ = np.append(LZ, T_W[2]); dT = np.append(dT, 0.0); lr = np.append(lr, 0.60 * LS)
ent = (hash01(LX, LZ, 4) < 0.11) | (dT < 0.5)
bud = hash01(LX, LZ, 8) < 0.02 + 0.10 * smoothstep(110, 20, dT)
# relation graph (as add_pond_life8, without the visibility test)
idx = np.where(ent & (dT < 230.0))[0]
NX = np.stack([LX[idx], LZ[idx]], 1); i0 = int(np.argmin(dT[idx]))
Dm = np.hypot(NX[:, None, 0] - NX[None, :, 0], NX[:, None, 1] - NX[None, :, 1]); np.fill_diagonal(Dm, 1e9)
edges = set()
for i in range(len(idx)):
    for j in np.argsort(Dm[i])[: (5 if i == i0 else 2)]:
        if Dm[i, j] < (75 if i == i0 else 48): edges.add((min(i, j), max(i, j)))
from collections import deque
adj = {i: [] for i in range(len(idx))}
for (i, j) in edges: adj[i].append(j); adj[j].append(i)
hop = np.full(len(idx), 99); hop[i0] = 0; dq = deque([i0])
while dq:
    i = dq.popleft()
    for j in adj[i]:
        if hop[j] > hop[i] + 1: hop[j] = hop[i] + 1; dq.append(j)
E = [[int(idx[i]), int(idx[j]), int(min(hop[i], hop[j]))] for (i, j) in edges if min(hop[i], hop[j]) <= 5]
print('leaves', len(LX), 'entities', int(ent.sum()), 'edges', len(E))

# ------------------------------------------------------------------ clouds: well walls, wisps, base skirt (the iris at 30.2)
crng = np.random.default_rng(5)
CL = []          # x y z  sx sy  r g b  a  kind
def wall_r(y): return 230.0 + 0.20 * (y - CEIL)
psiA = math.atan2(hd[1], hd[0])
# v2: the wall is built as horizontal strata (terraces, as in F6a) of banks ~0.3-0.6 frame widths wide at 135 mm,
# so the 45 m/s descent reads as terraces streaming upwards (sx, sy are half sizes)
for layer, (dr, br, a0, dy) in enumerate(((0.0, 1.0, 0.92, 15.0), (55.0, 0.9, 0.8, 19.0), (130.0, 0.8, 0.7, 25.0))):
    y = 850.0 + crng.uniform(0, dy)
    while y < 1470.0:
        ang = psiA + math.radians(-44.0 + crng.uniform(0, 4))
        while ang < psiA + math.radians(26.0):
            R = wall_r(y) + dr + crng.normal(0, 5)
            c = beam_at(y)
            sx = crng.uniform(14.0, 32.0) * (1 + 0.25 * layer); sy = sx * crng.uniform(0.30, 0.42)
            cy = np.clip((y - 900.0) / 420.0, 0, 1)
            col = np.array([0.80, 0.81, 0.97]) * (0.62 + 0.38 * cy) * br
            col = col * (0.55 + 0.45 * cy) + np.array([0.30, 0.62, 0.70]) * (1 - cy) * 0.55
            CL.append([c[0] + R * math.cos(ang), y + crng.normal(0, 1.8), c[2] + R * math.sin(ang), sx, sy, *col, a0 * crng.uniform(0.85, 1.0), 0])
            ang += 1.25 * sx / R
        y += dy * crng.uniform(0.85, 1.15)
for k in range(320):                      # the rest of the wall, sparse (seen during the whip)
    y = crng.uniform(860.0, 1460.0); a = crng.uniform(0, 2 * math.pi); R = wall_r(y) + crng.uniform(0, 160)
    c = beam_at(y); sx = crng.uniform(30, 60)
    CL.append([c[0] + R * math.cos(a), y, c[2] + R * math.sin(a), sx, sx * 0.45, 0.62, 0.64, 0.80, 0.7, 0])
# near wisps along the in-cloud camera path (streaks: we fall past them)
for k in range(70):
    t = crng.uniform(26.0, 29.9)
    P, r, u, f, vf, Pb, dh2 = pose_A(t)
    d = crng.uniform(14.0, 120.0); lat = crng.uniform(-1, 1) * d * 0.22; up_ = crng.uniform(-1, 1) * d * 0.10
    Q = P + f * d + r * lat + u * up_
    sx = crng.uniform(3.0, 9.0)
    CL.append([*Q, sx, sx * crng.uniform(2.5, 5.0), 0.86, 0.88, 1.0, crng.uniform(0.25, 0.5), 1])
# skirt hanging below the base around the dive line: the iris at 30.2, streaming outwards as we drop through
vax = camB.f
tmp = nrm(np.cross(vax, [0, 1, 0])); tmp2 = np.cross(tmp, vax)
for k in range(190):
    al = math.radians(crng.uniform(25.0, 46.0)); ph = crng.uniform(0, 2 * math.pi)
    dvec = math.cos(al) * vax + math.sin(al) * (math.cos(ph) * tmp + math.sin(ph) * tmp2)
    d = crng.uniform(30.0, 260.0)
    Q = camB.pos + 1.0 * np.array([0, 9.0 / U_ * 0.0, 0]) + dvec * d
    sx = d * math.tan(math.radians(crng.uniform(7.0, 13.0)))
    CL.append([*Q, sx, sx * crng.uniform(0.6, 1.0), 0.70, 0.72, 0.86, crng.uniform(0.35, 0.7), 2])
CL = np.array(CL, np.float32)
print('cloud sprites', len(CL))

# ------------------------------------------------------------------ write
scene = dict(
    units='u', m_per_u=U_, t0=T0, t1=TE, fps_samples=FPS_S,
    keys=dict(TC=TC, T1=T1, T3=T3, TB=TB, TL=TL, TE=TE),
    T_W=T_W.tolist(), DB=DB.tolist(), ceil=CEIL, L_KEY=F6.L_KEY.tolist(), fire=F6.campfire_pos().tolist(),
    grid=dict(N=N, x=[round(float(v), 3) for v in gx], z=[round(float(v), 3) for v in gz]),
    cam=cam_rows, bird=bird_rows,
    model=dict(t=[round(float(t), 3) for t in ts[::6]], cam_h=[round(float(cam_h(t)), 2) for t in ts[::6]],
               cam_v=[round(float(cam_v(t)), 2) for t in ts[::6]], bird_h=[round(float(bird_h(t)), 2) for t in ts[::6]]),
    leaves=dict(x=[round(float(v), 2) for v in LX], z=[round(float(v), 2) for v in LZ], r=[round(float(v), 2) for v in lr],
                ent=[int(v) for v in ent], bud=[int(v) for v in bud], dT=[round(float(v), 1) for v in dT]),
    edges=E,
    clouds=[[round(float(v), 3) for v in row] for row in CL],
)
json.dump(scene, open(OUT + '/scene.json', 'w'), separators=(',', ':'))
print('wrote', OUT, os.path.getsize(OUT + '/scene.json') // 1024, 'KB')
