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

# ------------------------------------------------------------------ v5 (round 17): 「玄奘」 stands, the 潭 is deep
# 「玄奘」 is a standing leaf 1.05 m above the water (= m8.LEAF_H, uw9r); the bird lands on top of it, its centre 0.15 m
# above the leaf (= m8 Y0).  The 潭 floor is dug to −4.6 m (= m8.DEPTH, the uw9 hall): bendpond's shallow shelf (−1.2 m)
# is kept for the first 6 m off the shore, then the bank drops to −4.6 m by 16 m off the shore; along the arms the dig
# fades out between 40 and 110 m of arc length.  The shelf is untouched, so the land heights and the shore line (and
# everything sketch8 / dune10 read from terrain_h.bin) stay bit-identical.  Only the previz terrain changes: the concept
# frames keep bendpond.terrain().  Keep these in step with m8.py.
LEAF_H_M, STEM_R_M, BED_M, SHELF_M, BANK_M = 1.05, 0.058, 4.6, 6.0, 10.0
Y_LAND = (LEAF_H_M + 0.15) / U_
def deepen(x, z, h, d):
    """previz pond bed (u): bendpond's bed, with the 潭 (|arc| < 40 m) dug to −BED_M beyond the shore shelf"""
    a = BP.curvi(x, z, True)[3]
    dig = smoothstep(-SHELF_M / U_, -(SHELF_M + BANK_M) / U_, d) * smoothstep(110.0, 40.0, a)
    return np.where(d < 0, h + (-BED_M / U_ - h) * dig, h)

# ------------------------------------------------------------------ motion model (same code as curve7.py)
_src = open('curve7.py').read()
exec(_src[_src.index('def pchip'):_src.index('# ------------------------------------------------------------------ figure')].split('t = np.linspace(T0, TE, 1400)')[0])
kB = ([TC, T1, 31.8, T3, 33.9, TB, 35.2, TE], [-72.9, -73.0, -74.4, -76.0, -84.5, -90.0, -90.0, -90.0])
pitch_k = lambda t: float(pchip(*kB, [t])[0])

# ------------------------------------------------------------------ v3 (33.8–36 s): the camera follows the bird down
# The F6c brake is kept (90 -> 45 m/s in 0.4 s); its deceleration tapers to zero by 33.9, then the camera HOLDS ~42 m/s
# and dives with the bird (perceived push r = v/h climbs 0.44 -> 1.1 /s as the ground comes up), and both decelerate into
# the landing at 36.0.  The camera stops at 20 m (was 45 m) and pushes in slowly at constant r to F7 (14 m @ 40.0).
_cam_h7, _cam_v7 = cam_h, cam_v
TF_, TT_, H36 = T3 + 0.4, 0.1, 20.0
RE_ = log(H36 / _cam_h7(TE)) / (TE - TL)                 # constant push rate 36 -> 40 s
VEND = RE_ * H36
_h0, _v0 = _cam_h7(TF_), _cam_v7(TF_)
_a0 = (_cam_v7(TF_ + 1e-4) - _cam_v7(TF_ - 1e-4)) / 2e-4  # brake deceleration left at 33.8 (m/s^2, < 0)
VH = _v0 + 0.5 * _a0 * TT_                               # hold speed after the taper
def _vfun(t, td):
    if t <= TF_ + TT_: s = t - TF_; return _v0 + _a0 * s - 0.5 * _a0 * s * s / TT_
    if t <= td: return VH
    x = min(max((t - td) / (TL - td), 0.0), 1.0); return VEND + (VH - VEND) * (1 - x * x * (3 - 2 * x))
_tt = np.linspace(TF_, TL, 4401)
def _drop(td):
    vv = np.array([_vfun(x, td) for x in _tt]); return vv, np.concatenate([[0], np.cumsum((vv[1:] + vv[:-1]) / 2 * np.diff(_tt))])
_lo, _hi = TF_ + TT_, TL - 0.05
for _ in range(60):
    TD = (_lo + _hi) / 2; _vv, _D = _drop(TD)
    if _h0 - _D[-1] > H36: _lo = TD                      # still too high at 36.0 -> start decelerating later
    else: _hi = TD
TD = (_lo + _hi) / 2; _vv, _D = _drop(TD); _hh = _h0 - _D
def cam_h(t):
    if t <= TF_: return _cam_h7(t)
    if t >= TL: return H36 * exp(-RE_ * (t - TL))
    return float(np.interp(t, _tt, _hh))
def cam_v(t):
    if t <= TF_: return _cam_v7(t)
    if t >= TL: return RE_ * cam_h(t)
    return float(np.interp(t, _tt, _vv))
print('v3 camera: hold %.1f m/s 33.9-%.2f, decel to %.2f m/s @36.0, alt %.1f m @36.0, %.1f m @40.0, push r %.3f/s'
      % (VH, TD, VEND, cam_h(TL), cam_h(TE), RE_))

# ------------------------------------------------------------------ v4 (26–30 s): slower fall inside the cloud
# At 135 mm (vfov 8.6 deg) the cloud wall is only ~120–135 m away, so 45 m/s streamed it past at ~2.3 frame heights/s.
# In the cloud the camera now falls at 20 m/s (~1 frame height/s) and picks up to 45 m/s during the tuck (29.6–30.0),
# which is what motivates the speed-up.  From the cut (30.0) on nothing changes; the start altitude drops 529 -> ~434 m.
V_CLOUD, T_TUCK = 20.0, 29.6
_cam_h3, _cam_v3 = cam_h, cam_v
H_TC = _cam_h3(TC)                                        # 349 m at the cut, unchanged
_DV, _TAU = V0 - V_CLOUD, TC - T_TUCK
def cam_h(t):
    if t >= TC: return _cam_h3(t)
    x = min(max((t - T_TUCK) / _TAU, 0.0), 1.0)           # smoothstep ramp 20 -> 45 m/s; integral of v from t to TC:
    return H_TC + V_CLOUD * (TC - t) + _DV * _TAU * (0.5 - x ** 3 + 0.5 * x ** 4)
def cam_v(t):
    if t >= TC: return _cam_v3(t)
    x = min(max((t - T_TUCK) / _TAU, 0.0), 1.0); return V_CLOUD + _DV * x * x * (3 - 2 * x)
print('v4 cloud: %.0f m/s, tuck ramp to %.0f m/s; alt %.1f m @26.0, %.1f m @29.6, %.1f m @30.0 (old start %.1f m)'
      % (V_CLOUD, cam_v(TC - 1e-6), cam_h(T0), cam_h(T_TUCK), cam_h(TC - 1e-9), _cam_h7(T0)))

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
    if t >= TL: return np.array([T_W[0], Y_LAND, T_W[2]])
    hb = bird_h(t) / U_ * (b3[1] / (bird_h(T3) / U_))
    a = 1 - hb / b3[1]
    P = b3 + a * (np.array([T_W[0], Y_LAND, T_W[2]]) - b3); P[1] = max(hb, Y_LAND); return P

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
T_LAND = np.array([T_W[0], Y_LAND, T_W[2]])                # v5: on top of the standing leaf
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
# v3: slower screen convergence after F6c so the bird keeps gliding toward the leaf (frame centre) until it lands
E_T, E_P, E_M = [T_S, T3, 35.0, TL], [0.0, 0.40, 0.75, 1.0], [0.0, 0.55, 0.30, 0.0]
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
# v3: after F6c the bird's altitude is tied to the camera's: gap = camera alt - bird alt grows 15 -> 22.5 m while the camera
# brakes (the bird pulls ahead), then is held ~20 m (bird ~6 % of frame width) through the dive and the landing
_dhu = lambda t: (h_u(t + 1e-4) - h_u(t - 1e-4)) / 2e-4
G1_ = 20.0 / U_
GK = ([T3, 34.2, TD, TL], [_P3[1] - y3, G1_, G1_, h_u(TL) - T_LAND[1]], [_dhu(T3 + 2e-4) - V3, 0.0, 0.0, _dhu(TL - 2e-4)])
def bird_alt(t):
    if t <= T3: return hermite(*HB, t)
    if t >= TL: return T_LAND[1]
    return max(h_u(t) - hermite(*GK, t), T_LAND[1])          # v5: never below the leaf top (0.2 mm dip at 35.98)
def bird_sep(t):
    P, ry = ray_w(t, scr_b(t)); hb = bird_alt(t)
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
# bird silhouette size on screen: same geometry as world.ts (body, head, beak, tail, swept wings), bbox in % of frame width
_dirs = np.array([[math.cos(a) * math.sin(b), math.cos(b), math.sin(a) * math.sin(b)] for a in np.linspace(0, 2 * math.pi, 16, endpoint=False) for b in np.linspace(0.1, math.pi - 0.1, 9)])
_WING = np.array([[0, 0.42], [0.9, 0.38], [1.7, 0.18], [2.35, -0.12], [2.2, -0.42], [1.4, -0.62], [0.6, -0.72], [0, -0.55]])
def _bird_pts(spread):
    pts = [_dirs * [0.5, 0.42, 1.05], _dirs * 0.46 + [0, 0.08, 1.1], np.array([[0, 0.04, 2.475], [0, 0.04, 1.6]]),
           np.array([[sx, sy, sz] for sx in (-0.17, 0.17) for sy in (-0.01, 0.05) for sz in (-1.825, -0.875)])]
    for side in (1, -1):
        ay, az = side * (1 - spread) * 1.42, side * (-0.12 + 0.32 * spread)
        Ry = np.array([[math.cos(ay), 0, math.sin(ay)], [0, 1, 0], [-math.sin(ay), 0, math.cos(ay)]])
        Rz = np.array([[math.cos(az), -math.sin(az), 0], [math.sin(az), math.cos(az), 0], [0, 0, 1]])
        w = np.stack([_WING[:, 0] * side, np.zeros(len(_WING)), _WING[:, 1]], 1)
        pts.append((Ry @ Rz @ w.T).T + [side * 0.32, 0.16, 0.25])
    return np.concatenate(pts)
def bird_size(i):
    c = cam_rows[i]; b = bird_rows[i]; P = np.array(c[:3]); r, u, f = q_to_basis(np.array(c[3:7]))
    fb = np.array(b[3:6]); dr = np.array(b[6:9]); rg = nrm(np.cross(dr, fb))
    L = _bird_pts(b[9]) * b[10]; Wp = np.array(b[:3]) + L[:, :1] * rg + L[:, 1:2] * dr + L[:, 2:3] * fb
    d = Wp - P; z = d @ f; th = math.tan(math.radians(c[7] / 2))
    sx = 0.5 * (d @ r) / z / (th * 16 / 9); sy = 0.5 * (d @ u) / z / th * 9 / 16
    return 100 * max(sx.max() - sx.min(), sy.max() - sy.min())
for tt in (30.2, 32.0, 32.6, 33.0, 33.4, 33.6, 33.8, 34.0, 34.2, 34.6, 35.0, 35.2, 35.4, 35.6, 35.8, 36.0, 38.0, 40.0):
    i = int(round((tt - T0) * FPS_S)); sx, sy, dd = _scr(i)
    v = np.linalg.norm(np.array(bird_rows[min(i + 1, len(ts) - 1)][:3]) - np.array(bird_rows[i - 1][:3])) * FPS_S / 2 * U_
    print('  %.1f bird screen (%.3f, %.3f)  %.1f m from camera  size %.1f%%  bird speed %.0f m/s  bird alt %.1f m  cam alt %.1f m' % (tt, sx, sy, dd, bird_size(i), v, bird_rows[i][1] * U_, cam_rows[i][1] * U_))
_by = np.array([b[1] for b in bird_rows]); _i0 = int((TC - T0) * FPS_S) + 1
print('bird altitude monotone after the cut:', bool(np.all(np.diff(_by[_i0:]) <= 1e-6)))
# chart / readout model taken from the actual sampled paths (metres); descent speed by one-sided differences at the cut
M_CH = np.array([c[1] for c in cam_rows]) * U_; M_BH = _by * U_
M_CV = -np.gradient(M_CH, 1.0 / FPS_S)
_ic = int(np.searchsorted(ts, TC))                       # first sample after the cut
M_CV[_ic - 1] = -(M_CH[_ic - 1] - M_CH[_ic - 2]) * FPS_S; M_CV[_ic] = -(M_CH[_ic + 1] - M_CH[_ic]) * FPS_S
print('model v: %s' % ', '.join('%.1f:%.0f' % (tt, M_CV[int(round((tt - T0) * FPS_S))]) for tt in (29.9, 30.0, 30.2, 33.4, 33.8, 34.2, 35.2, 35.6, 36.0, 40.0)))

# ------------------------------------------------------------------ terrain (sinh-spaced grid, fine near the belly)
N = 400; EXT = 3000.0; K = 3.1
uu = np.linspace(-1, 1, N); A_ = EXT / math.sinh(K)
gx = (A_ * np.sinh(K * uu)).astype(np.float32); gz = (A_ * np.sinh(K * uu) - 60.0).astype(np.float32)
print('terrain spacing centre %.1f u, edge %.1f u' % (gx[N // 2] - gx[N // 2 - 1], gx[-1] - gx[-2]))
X, Z = np.meshgrid(gx, gz)
hgt = np.zeros_like(X, np.float32); dd = np.zeros_like(X, np.float32)
for i in range(0, N, 50):
    xs, zs = X[i:i + 50].astype(np.float64), Z[i:i + 50].astype(np.float64)
    h_, d_ = BP.terrain(xs, zs, with_d=True)
    hgt[i:i + 50] = deepen(xs, zs, h_, d_); dd[i:i + 50] = d_
wet = np.clip(1 - np.clip(dd, 0, None) / 6.0, 0, 1) * (dd > -0.5)
hgt.astype('<f4').tofile(OUT + '/terrain_h.bin')
(np.clip(wet, 0, 1) * 255).astype(np.uint8).tofile(OUT + '/terrain_wet.bin')
print('terrain h range', float(hgt.min()), float(hgt.max()))
_pb = lambda x, z: float(deepen(np.array([x]), np.array([z]), *[v for v in BP.terrain(np.array([x]), np.array([z]), with_d=True)])[0])
BED_TW = _pb(T_W[0], T_W[2])
_xa, _za = BP.at(np.array([150.0]), np.array([0.0]))
print('pond bed: %.2f m under 玄奘 (T_W), %.2f m on the arm centre line at 150 m' % (BED_TW * U_, _pb(float(_xa[0]), float(_za[0])) * U_))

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
            # v4: colour keyed to time as before (the camera now spans 434 -> 362 m instead of 529 -> 367 m by 29.6)
            y_old = _cam_h7(T_TUCK) / U_ + (y - cam_h(T_TUCK) / U_) * (_cam_h7(T0) - _cam_h7(T_TUCK)) / (cam_h(T0) - cam_h(T_TUCK))
            cy = np.clip((y_old - 900.0) / 420.0, 0, 1)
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
def _veils_bird(row, t0=26.55, t1=27.6):   # v4: keep the bird clear while it forms (F6a window)
    Q = np.array(row[:3])
    for t in np.arange(t0, t1, 0.05):
        P, r, u, f, vf, Pb, dh2 = pose_A(t)
        zb = np.dot(Pb - P, f); d = Q - P; z = np.dot(d, f)
        if z <= 1 or z >= zb: continue
        x = np.dot(d, r) / z - np.dot(Pb - P, r) / zb; y = np.dot(d, u) / z - np.dot(Pb - P, u) / zb
        if abs(x) < 0.7 * row[3] / z + 2.5 / zb and abs(y) < 0.7 * row[4] / z + 2.0 / zb: return True
    return False
for k in range(70):
    t = crng.uniform(26.0, 29.9)
    P, r, u, f, vf, Pb, dh2 = pose_A(t)
    d = crng.uniform(14.0, 120.0); lat = crng.uniform(-1, 1) * d * 0.22; up_ = crng.uniform(-1, 1) * d * 0.10
    Q = P + f * d + r * lat + u * up_
    sx = crng.uniform(3.0, 9.0)
    row = [*Q, sx, sx * crng.uniform(2.5, 5.0), 0.86, 0.88, 1.0, crng.uniform(0.25, 0.5), 1]
    if k % 2 == 0 and not _veils_bird(row): CL.append(row)   # v4: path 2.2x shorter -> every other wisp (same density per metre)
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
    stand=dict(h=round(LEAF_H_M / U_, 4), r=round(0.60 * LS, 3), stem=round(STEM_R_M / U_, 4), base=round(BED_TW, 3)),
    grid=dict(N=N, x=[round(float(v), 3) for v in gx], z=[round(float(v), 3) for v in gz]),
    cam=cam_rows, bird=bird_rows,
    model=dict(t=[round(float(t), 3) for t in ts[::6]], cam_h=[round(float(v), 2) for v in M_CH[::6]],
               cam_v=[round(float(v), 2) for v in M_CV[::6]], bird_h=[round(float(v), 2) for v in M_BH[::6]]),
    leaves=dict(x=[round(float(v), 2) for v in LX], z=[round(float(v), 2) for v in LZ], r=[round(float(v), 2) for v in lr],
                ent=[int(v) for v in ent], bud=[int(v) for v in bud], dT=[round(float(v), 1) for v in dT]),
    edges=E,
    clouds=[[round(float(v), 3) for v in row] for row in CL],
)
json.dump(scene, open(OUT + '/scene.json', 'w'), separators=(',', ':'))
print('wrote', OUT, os.path.getsize(OUT + '/scene.json') // 1024, 'KB')
