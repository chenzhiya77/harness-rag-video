"""m15 - 6-26 s motion model: 成形 -> 追（F1 -> F2 -> F3）-> 命中（F4）-> 坠落（F5）-> 26.0 白闪入云.
Shared by previz_export.py (sky), curve15.py (camera curves) and frames.py (F1 is re-shot from this model's 11.0 s camera).

Units: galaxy units gu (core.py's galaxy, radius 128 gu), y up -- the same frame as core.py / frames.py, and the previz
three.js scene for 6-26 s uses it directly.  Round 26 decisions: route B (F1 moved around the galaxy so that F1 -> F2 is one
straight line on the ground); F2 / F3 / F4 cameras as drawn; one planet size (R = 0.3 gu) with the keyframes' screen sizes made
by the camera distance; the 26.0 s seam is a cut hidden in a white flash.  Cont. 3: the line dives to the disk early and crosses
arm 1, the branch and arm 0 low (F2 16.5 s); the camera follows the planet until it brakes right before the hit (F3 19.5 s).
Cont. 5: 6-11 s is a side view -- the camera pushes in on the planet from its left-rear, rides beside it, then circles round its
tail and rises; the galaxy swings in from the lower left and the planet eclipses its core on the way to F1.  11-16.5 s is one
swoop like v1's: dive, pull out the whole way past arm 1 and the branch, bottom out inside arm 0, pull up toward the cluster.
"""
import math, numpy as np
from core import T, arm_pos, arm_th, aim, norm

W, H = 1920, 1080
SENSOR_H = 20.25                                    # previz sensor 36 x 20.25 mm (as m8)
vf2mm = lambda v: SENSOR_H / 2 / np.tan(np.radians(v) / 2)

def sstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def sstep5(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * t * (t * (6 * t - 15) + 10)
def pchip(xk, yk, x):
    xk = np.asarray(xk, float); yk = np.asarray(yk, float); x = np.atleast_1d(np.asarray(x, float))
    h = np.diff(xk); dl = np.diff(yk) / h; m = np.zeros_like(yk)
    for i in range(1, len(xk) - 1):
        if dl[i - 1] * dl[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]; m[i] = (w1 + w2) / (w1 / dl[i - 1] + w2 / dl[i])
    i = np.clip(np.searchsorted(xk, x) - 1, 0, len(xk) - 2); t = (x - xk[i]) / h[i]
    h00, h10, h01, h11 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t, -2 * t**3 + 3 * t**2, t**3 - t**2
    return h00 * yk[i] + h10 * h[i] * m[i] + h01 * yk[i + 1] + h11 * h[i] * m[i + 1]
def hermite(p0, v0, p1, v1, t0, t1, t):
    """cubic Hermite between two states (vectors), t may be an array"""
    T_ = t1 - t0; s = np.clip((np.asarray(t, float) - t0) / T_, 0, 1)[..., None]
    return ((2 * s**3 - 3 * s**2 + 1) * p0 + (s**3 - 2 * s**2 + s) * T_ * v0 + (-2 * s**3 + 3 * s**2) * p1 + (s**3 - s**2) * T_ * v1)

# ------------------------------------------------------------------ beats (screen time, s)
T0, TE = 6.0, 26.0
T_DOT = 6.15                      # the 「？」's dot starts to swell, ~7 gu off (r26 cont. 5: side view; was 6.6, in front of the lens)
T_FORM = 6.75                     # fully swollen (R) -- small on screen: ~1/4 of its size when the camera is beside it
T_NEAR = 8.2                      # closest (1.3 gu), side by side: the ring has wound round it
T_SWING = 8.25                    # it pulls away and dives; the camera drops behind it, circles round its tail and rises
T_ECL, T_F1 = 10.0, 11.0          # the camera crosses the core-planet line (the eclipse); F1
# solved below: T_GAL (the galaxy's edge swings into the frame), T_ECL0 / T_ECL1 (the core behind the planet: 2nd / 3rd contact)
T_F2 = 16.5                       # F2, just inside arm 0 (r26 cont. 3: was 15.0 -- the crossings got the 1.5 s the hit used to wait)
T_BRK0, T_BRK1, T_F3 = 19.1, 19.3, 19.5   # the camera brakes right before the hit (speed halves in 0.2 s), stops = F3 (was 18.0)
# solved below: T_PULL (steepest, the pull-out starts), T_X1..T_X3 (over the three arms), T_LOW (lowest, in arm 0), T_OUT (out of arm 0), T_GRAZE
T_SIL = 19.9                      # 6 frames of silence (sound only, 60 fps)
T_HIT = 20.0                      # impact on #02
SLO0, SLO1, SLO = 20.0, 20.9, 0.25                       # impact slow-mo
T_OPEN0, T_OPEN1 = 20.3, 21.0     # #02 opens like a flower, the chunk card unfolds
T_REF0, T_REF1 = 20.7, 21.6       # the shards re-form the question above the card, match lines draw
T_F4 = 21.0
T_HOLD0, T_HOLD1 = 21.6, 24.0     # read; the camera sinks to the star's height and levels out (§5: 平视 0°)
T_HEAVY = 24.0                    # card + question fold back into #02, it turns heavy
T_DROP = 24.4                     # it drops (straight down, out of the disk)
T_F5 = 25.0
T_FL0, T_FLP, T_FL1 = 25.92, 26.00, 26.25                # white flash: rise, full white, gone (26.0+ = the existing previz)

# ------------------------------------------------------------------ time warp for the impact (story time tau)
_tg = np.linspace(T0, TE, 20001)
def slow(t):
    t = np.asarray(t, float); return 1 - (1 - SLO) * (sstep(SLO0 - 0.03, SLO0 + 0.03, t) - sstep(SLO1 - 0.1, SLO1 + 0.08, t))
_tau = np.concatenate([[T0], T0 + np.cumsum((slow(_tg[1:]) + slow(_tg[:-1])) / 2 * np.diff(_tg))])
tau = lambda t: np.interp(t, _tg, _tau)

# ------------------------------------------------------------------ keyframe cameras (frames.py) and the stars
R = 0.3                           # planet radius (gu); the question ring spans 1.36 R .. 1.68 R (planet.py)
RING_IN, RING_OUT = 1.36 * R, 1.68 * R
F1_AZ, F1_EL, F1_D = 310.0, 26.0, 215.0        # route B: F1 moved ~137 deg around the galaxy (was T's azimuth + 18 = 86.6)
def _f1_pos():
    e, p = math.radians(F1_EL), math.radians(F1_AZ)
    return np.array([F1_D * math.cos(e) * math.cos(p), F1_D * math.sin(e), F1_D * math.cos(e) * math.sin(p)])
CAM1 = aim(_f1_pos(), (0, 0, 0), 1230, 400, vfov=52, W=W, H=H)
C2 = arm_pos(47.0, 0, d=-0.6) + np.array([0, 1.15, 0]); VDIR = norm(T - C2)
CAM2 = aim(C2, T, 1050, 455, vfov=64, W=W, H=H)
C3 = T - VDIR * 25 + np.array([0, 6.5, 0])
CAM3 = aim(C3, T, 820, 520, vfov=50, W=W, H=H)
P02 = C3 + CAM3.ray(np.array(760.), np.array(540.)) * 25.0
P07 = C3 + CAM3.ray(np.array(640.), np.array(650.)) * 22.5
CORE = np.zeros(3)
def _pdist(rpx, cam):            # camera-centre distance at which the planet's screen radius is rpx
    return R / math.sin(math.atan(rpx / cam.F))
PK = [(T_F1, 520.0, 735.0, _pdist(165, CAM1)), (T_F2, 905.0, 585.0, _pdist(66, CAM2)), (T_F3, 560.0, 720.0, _pdist(24, CAM3))]

# ------------------------------------------------------------------ route A, 11-16.5 s (r26 cont. 5): one swoop on v1's straight line
# The ground track is v1's (a cubic from F1 to F2 that leaves along the F1 -> F2 chord and arrives along F2 -> F3: it turns 3.9 deg
# in 173 gu -- a straight line, so the stars stream out of one spot).  The height is one swoop, as v1's was: from F1 (94 gu above the
# disk) it dives at 38 deg, steepest ~45 deg, then pulls out the whole way -- never level, never reversing -- bottoms out inside arm
# 0's dense edge and pulls up onto the F2 -> F3 climb.  One downhill brings the arms closer one by one: arm 1 passes ~14 gu below
# (the dive's buffer), the branch's star sheet ~4.5 gu below (still descending 10 deg), the lowest point is in arm 0.  The shape is
# given by the path angle along the ground (pchip: -SW_TH0 at F1, steepest at SW_SM -- solved so the curve lands on F2 --, -SW_TH2
# over the branch, 0 at SW_SB, F2 -> F3's climb at F2): continuous curvature, and the pull-out never stalls.  (Cont. 3 dived to 59
# deg, levelled off and skimmed -- a dead stretch where nothing turned; cont. 4's swell in it read as forced.)
DIR_A0 = norm(C2 - CAM1.pos); DIR_A1 = norm(C3 - C2); L1 = float(np.linalg.norm(C2 - CAM1.pos)); LB = float(np.linalg.norm(C3 - C2))
def _bez(P0, P1, P2, P3, n):
    s_ = np.linspace(0, 1, n)[:, None]; return (1 - s_) ** 3 * P0 + 3 * (1 - s_) ** 2 * s_ * P1 + 3 * (1 - s_) * s_ * s_ * P2 + s_ ** 3 * P3
def _dang(a_, b_): return (a_ - b_ + np.pi) % (2 * np.pi) - np.pi
_g0 = _bez(CAM1.pos, CAM1.pos + 0.35 * L1 * DIR_A0, C2 - 0.30 * L1 * DIR_A1, C2, 8001)[:, [0, 2]]     # v1's route A, its ground track
_sh0 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(_g0, axis=0), axis=1))]); _SH = float(_sh0[-1])
_sh = np.linspace(0, _SH, int(_SH / 0.05) + 1)
_g = np.stack([np.interp(_sh, _sh0, _g0[:, 0]), np.interp(_sh, _sh0, _g0[:, 1])], 1)
def _first_cross(arm, rlim=None):
    r_ = np.hypot(_g[:, 0], _g[:, 1]); d_ = _dang(np.arctan2(_g[:, 1], _g[:, 0]), arm_th(r_, arm)); s_ = np.sign(d_)
    for i in np.where((s_[1:] * s_[:-1] < 0) & (np.abs(d_[1:] - d_[:-1]) < 1.0))[0]:
        if rlim is None or rlim[0] < r_[i] < rlim[1]: return int(i)
X3_EDGE = 8.0                     # arm 0's dense edge lies this far before its centreline on the track (column density > ~1000)
_i1, _i2, _i3c = _first_cross(1), _first_cross(2, (38, 118)), _first_cross(0)
_i3 = int(np.searchsorted(_sh, _sh[_i3c] - X3_EDGE))
SW_TH0, SW_TH2, SW_SM, SW_SB = 38.0, 10.0, 60.0, 165.0   # path angle (deg down) at F1 / over the branch; ground gu of the steepest / lowest point
_climb = DIR_A1[1] / np.linalg.norm(DIR_A1[[0, 2]])  # F2 -> F3 climbs: the profile ends on it
def _swoop(thm):
    th = pchip([0.0, SW_SM, _sh[_i2], SW_SB, _SH], [-math.radians(SW_TH0), -thm, -math.radians(SW_TH2), 0.0, math.atan(_climb)], _sh)
    return th, CAM1.pos[1] + np.concatenate([[0], np.cumsum((np.tan(th[1:]) + np.tan(th[:-1])) / 2 * np.diff(_sh))])
_lo, _hi = math.radians(SW_TH0) * 0.5, math.radians(70.0)
for _ in range(60):                   # the steepest angle that lands the curve on F2's height
    SW_THM = (_lo + _hi) / 2; _thA, _yAs = _swoop(SW_THM)
    if _yAs[-1] > C2[1]: _lo = SW_THM
    else: _hi = SW_THM
_thA, _yAs = _swoop(SW_THM); _yAs[-1] = C2[1]
def _yA(s): return np.interp(s, _sh, _yAs)
_PA = np.stack([_g[:, 0], _yA(_sh), _g[:, 1]], 1)
_LA3 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(_PA, axis=0), axis=1))]); LA = float(_LA3[-1])
T_A0 = norm(_PA[3] - _PA[0])                                     # route A's first direction (segment 0 arrives along it)
def _posA(sa): return np.stack([np.interp(sa, _LA3, _PA[:, j]) for j in range(3)], -1)

# ------------------------------------------------------------------ camera speed, 6-19.5 s (one curve) and the arc length
# Before F1 the camera follows the opening's own path; these knots time route A and F2 -> F3 (and set the slope at F1).  From
# F1's 20 gu/s, v1's shape: up to a peak in the steep part of the dive (VPK), then slowing all through the pull-out -- what reads as
# speed is how fast the stars sweep past, ~ speed / distance, so it is fast while nothing is near and gives speed back as the disk
# comes close: ~38 over the branch, ~21 into arm 0 (dragged like into water), F2 20; out of the arm it glides on, ~12 -> 9 gu/s,
# brakes 19.1-19.5 (halves in 0.2 s) and stops at F3.  VPK and VA are solved for the route lengths.
V6, V_NEAR, V11, V16 = 1.8, 0.9, 20.0, 20.0
def _vknots(pk, va):
    return ([T0, T_NEAR, 9.2, 10.2, T_F1, 12.7, 14.6, 16.1, T_F2, 17.4, T_BRK0, T_BRK1, T_F3],
            [V6, V_NEAR, 3.5, 11.5, V11, pk, 38.0, 21.5, V16, va, 9.0, 4.5, 0.0])
_tv = np.linspace(T0, T_F3, 36001)
def _integ(kn):
    v = pchip(*kn, _tv); return v, np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 * np.diff(_tv))])
VPK, VA = 70.0, 11.0
for _ in range(30):
    lo, hi = 30.0, 200.0
    for _k in range(40):              # dive peak: route A in 11-16.5 s
        VPK = (lo + hi) / 2; _v, _s = _integ(_vknots(VPK, VA))
        if np.interp(T_F2, _tv, _s) - np.interp(T_F1, _tv, _s) > LA: hi = VPK
        else: lo = VPK
    lo, hi = 1.0, 40.0
    for _k in range(40):              # glide speed: F2 -> F3
        VA = (lo + hi) / 2; _v, _s = _integ(_vknots(VPK, VA))
        if np.interp(T_F3, _tv, _s) - np.interp(T_F2, _tv, _s) > LB: hi = VA
        else: lo = VA
_v, _s = _integ(_vknots(VPK, VA)); L0 = float(np.interp(T_F1, _tv, _s))
T_X1, T_X2, T_X3 = [float(np.interp(L0 + _LA3[i], _s, _tv)) for i in (_i1, _i2, _i3)]
T_PULL = float(np.interp(L0 + _LA3[int(np.searchsorted(_sh, SW_SM))], _s, _tv))   # steepest: from here it pulls out
T_LOW = float(np.interp(L0 + _LA3[int(np.argmin(_yAs))], _s, _tv))                 # the lowest point, inside arm 0's edge
S_OUT = 8.0                       # out of arm 0: this far along F2 -> F3 the column density is under ~1000 (it climbs out of the arm)
T_OUT = float(np.interp(L0 + LA + S_OUT, _s, _tv))

# ------------------------------------------------------------------ the camera's path; before F1 it is the opening's (_open_state, below)
def _cam_path(t):
    tt = np.atleast_1d(np.asarray(t, float)); s = np.interp(tt, _tv, _s); out = np.empty(s.shape + (3,))
    a_ = tt < T_F1; b_ = (~a_) & (s <= L0 + LA); c_ = (~a_) & (s > L0 + LA)
    for i in np.where(a_)[0]: out[i] = _open_state(float(tt[i]))[0]
    out[b_] = _posA(np.maximum(s[b_] - L0, 0))
    out[c_] = C2 + DIR_A1 * np.clip(s[c_] - L0 - LA, 0, LB)[:, None]       # F2 -> F3: v1's straight chord
    return out

# ------------------------------------------------------------------ camera orientation helpers
def basis_aim(pos, target, sx, sy, vfov):
    c = aim(pos, target, sx, sy, vfov=vfov, W=W, H=H); return c.r, c.u, c.f
def basis_pitch(f_h, pitch):
    """camera looking along the horizontal direction f_h, pitched (deg), no roll"""
    p = math.radians(pitch); f = np.array([f_h[0] * math.cos(p), math.sin(p), f_h[2] * math.cos(p)])
    r = norm(np.cross(f, [0, 1, 0])); u = np.cross(r, f); return r, u, f
def ray_b(r, u, f, vfov, sx, sy):
    F = H / 2 / math.tan(math.radians(vfov) / 2)
    return norm(f + ((sx - W / 2) / F) * r - ((sy - H / 2) / F) * u)

# ------------------------------------------------------------------ field of view (vfov, deg): wider with speed, the zoom rides the brake
# wider with the dive's speed (§5: FOV 变宽; widest at 48% of F1 -> F2, just after the speed peak, as v1), 64 at F2, narrows to 50
# while the camera brakes (18.6-19.5: it locks onto the cluster as it stops); at the hit it punches in 2 deg over 2 frames and eases
# back to 50 inside the slow-mo (F4 at 50)
VK = [(T0, 52.0), (T_F1, 52.0), (T_F1 + 0.48 * (T_F2 - T_F1), 66.0), (T_F2, 64.0), (18.6, 64.0), (T_F3, 50.0), (T_DROP, 50.0), (T_F5, 62.0), (TE, 62.0)]
def vfov(t):
    t = np.asarray(t, float); punch = sstep(T_HIT, T_HIT + 0.067, t) * (1 - sstep(T_HIT + 0.1, SLO1, t))
    return pchip([k[0] for k in VK], [k[1] for k in VK], t) - 2.0 * np.atleast_1d(punch)

# ------------------------------------------------------------------ aim, 11-19.5 s: from the galaxy core at F1's spot to the cluster
# spread over the swoop as v1's was (on the cluster at 65% of F1 -> F2): the turn and the tilt-up ride the pull-out
AK = [(T_F1, 0.0, 1230.0, 400.0), (T_F1 + 0.65 * (T_F2 - T_F1), 1.0, 1100.0, 440.0), (T_F2, 1.0, 1050.0, 455.0), (T_F3, 1.0, 820.0, 520.0)]
def _aim_dive(t):
    w = float(pchip([k[0] for k in AK], [k[1] for k in AK], t)[0]); sx = float(pchip([k[0] for k in AK], [k[2] for k in AK], t)[0])
    sy = float(pchip([k[0] for k in AK], [k[3] for k in AK], t)[0])
    return CORE + w * (T - CORE), sx, sy
def _planet_local(t):
    """planet screen spot and centre distance in the camera, 11-16.5 s"""
    tk = [k[0] for k in PK]
    return [float(pchip(tk, [k[j] for k in PK], t)[0]) for j in (1, 2, 3)]

# ------------------------------------------------------------------ the full state at a time t (screen)
_cache = {}
def _dive_state(t):
    # no look-ahead (v1 had none): the camera's tilt comes from the aim turning to the cluster while it comes down
    C = _cam_path(t)[0]; tgt, sx, sy = _aim_dive(t); vf = float(vfov(t)[0])
    r, u, f = basis_aim(C, tgt, sx, sy, vf)
    px, py, pd = _planet_local(t)
    P = C + ray_b(r, u, f, vf, px, py) * pd
    return C, (r, u, f), P

# ------------------------------------------------------------------ 6-11 s (r26 cont. 5): a side view of the planet in flight
# The planet flies its own path, right to left on screen like the question in 0-6 s: drifting at 0.55-0.85 gu/s, then from 8.1 it
# speeds up and bends from a level-ish heading at the galaxy (6 deg down) into F1's dive.  The camera's offset from it is keyed in a
# level frame (azimuth from the planet's horizontal heading, + = right; elevation above the horizontal; distance): it pushes in from
# the left-rear (7.6 -> 1.3 gu, moving roughly where it looks -- the push into the pupil carried on), is beside it at T_NEAR, then
# drops behind as the planet pulls away, circles round its tail and rises.  The planet is held at a screen spot (no roll), so the
# galaxy stays off-frame until the circling swings it in from the lower left; at T_ECL the camera is on the core-planet line (that
# key is solved: the eclipse is where the circling passes, not staged), the core comes out at the planet's upper right, and at
# 11.0 the camera is F1's to the digit.  Growth comes from the distance: swollen 7 gu off it is ~1/4 of its size beside the camera.
_UP = np.array([0.0, 1.0, 0.0])
def _lframe(h):
    hz = norm(np.array([h[0], 0.0, h[2]])); return hz, np.cross(hz, _UP)        # horizontal heading, its right
def _slerp_v(a, b, w):
    d = float(np.clip(np.dot(a, b), -1, 1)); th = math.acos(d)
    return a if th < 1e-6 else (math.sin((1 - w) * th) * a + math.sin(w * th) * b) / math.sin(th)
_P11 = _dive_state(T_F1)[2]; _VP11 = (_dive_state(T_F1 + 1e-3)[2] - _P11) / 1e-3
OP_VK = [(6.0, 0.55), (7.3, 0.7), (8.0, 0.85), (8.5, 1.6), (9.2, 4.2), (9.9, 8.9), (10.45, 14.3), (T_F1, float(np.linalg.norm(_VP11)))]
OP_TURN, OP_H0_PITCH = (8.1, 10.9), -6.0
_top = np.linspace(T0, T_F1, 5001)
_hz0, _ = _lframe(norm(CORE - _P11))
_OH0 = norm(math.cos(math.radians(OP_H0_PITCH)) * _hz0 + math.sin(math.radians(OP_H0_PITCH)) * _UP); _OH1 = norm(_VP11)
_OHH = np.array([_slerp_v(_OH0, _OH1, float(w)) for w in sstep(OP_TURN[0], OP_TURN[1], _top)])
_ov = pchip([k[0] for k in OP_VK], [k[1] for k in OP_VK], _top)[:, None] * _OHH
_oseg = (_ov[1:] + _ov[:-1]) / 2 * np.diff(_top)[:, None]
_OPP = _P11 - np.concatenate([np.cumsum(_oseg[::-1], 0)[::-1], np.zeros((1, 3))])      # integrated back from F1's planet
def _op_planet(t): return np.array([np.interp(t, _top, _OPP[:, j]) for j in range(3)])
def _op_heading(t): return norm(np.array([np.interp(t, _top, _OHH[:, j]) for j in range(3)]))
def _op_to_frame(v, h):
    hz, sd = _lframe(h); d = float(np.linalg.norm(v)); u_ = v / d
    return math.degrees(math.atan2(u_ @ sd, u_ @ hz)), math.degrees(math.asin(float(np.clip(u_ @ _UP, -1, 1)))), d
def _op_from_frame(az, el, d, t):
    hz, sd = _lframe(_op_heading(t)); a, e = math.radians(az), math.radians(el)
    return d * (math.cos(e) * (math.cos(a) * hz + math.sin(a) * sd) + math.sin(e) * _UP)
_azc, _elc, _ = _op_to_frame(CORE - _op_planet(T_ECL), _op_heading(T_ECL))
_a11, _e11, _d11 = _op_to_frame(CAM1.pos - _P11, _OH1)
while _a11 > -150: _a11 -= 360.0                              # unwrapped: we come round from the left (-90) through -180
OP_RK = [(5.8, -109.0, -9.5, 8.32), (6.0, -110.0, -9.0, 7.6), (6.5, -112.0, -8.0, 5.8), (7.0, -115.0, -6.5, 4.05), (7.4, -117.0, -5.5, 2.8),
         (7.75, -118.0, -5.0, 1.95), (8.05, -119.5, -4.0, 1.45), (8.25, -121.5, -3.0, 1.31), (8.7, -136.0, 3.0, 1.40), (9.3, -152.0, 12.0, 1.52),
         (T_ECL, _azc - 180.0, -_elc, 1.72), (10.5, -190.0, 33.0, 1.88), (T_F1, _a11, _e11, _d11)]
for _dt in (0.15, 0.3):                                       # continue with the dive's offsets so the slopes at F1 match
    _C_, _, _P_ = _dive_state(T_F1 + _dt); _h_ = norm(_dive_state(T_F1 + _dt + 1e-3)[2] - _P_)
    _a_, _e_, _d_ = _op_to_frame(_C_ - _P_, _h_)
    while _a_ > _a11 + 90: _a_ -= 360.0
    OP_RK.append((T_F1 + _dt, _a_, _e_, _d_))
OP_SK = [(6.0, 1480.0, 470.0), (6.3, 1472.0, 471.0), (7.8, 1180.0, 522.0), (8.25, 1150.0, 538.0), (8.7, 1100.0, 565.0), (9.4, 1000.0, 615.0),
         (T_ECL, 930.0, 648.0), (10.5, 750.0, 702.0), (T_F1, PK[0][1], PK[0][2])] + [(T_F1 + _dt, *_planet_local(T_F1 + _dt)[:2]) for _dt in (0.15, 0.3)]
def _op_rel(t):
    tk = [k[0] for k in OP_RK]
    return (float(pchip(tk, [k[1] for k in OP_RK], t)[0]), float(pchip(tk, [k[2] for k in OP_RK], t)[0]),
            math.exp(float(pchip(tk, [math.log(k[3]) for k in OP_RK], t)[0])))
def _open_state(t):
    P = _op_planet(t); C = P + _op_from_frame(*_op_rel(t), t); tk = [k[0] for k in OP_SK]
    sx, sy = float(pchip(tk, [k[1] for k in OP_SK], t)[0]), float(pchip(tk, [k[2] for k in OP_SK], t)[0])
    c = aim(C, P, sx, sy, vfov=float(vfov(t)[0]), W=W, H=H)
    return C, (c.r, c.u, c.f), P

def state(t):
    """camera position, basis (r, u, f), vfov; planet centre"""
    t = float(t)
    if t in _cache: return _cache[t]
    vf = float(vfov(t)[0])
    if t < T_F1:
        C, (r, u, f), P = _open_state(t)
    elif t <= T_F2:
        C, (r, u, f), P = _dive_state(t)
    elif t <= T_F3:
        # the camera glides on and brakes; the planet flies its own path (planet_fly) through F3's spot toward #07 / #02
        C, (r, u, f), _ = _dive_state(t); P = planet_fly(t)
    else:
        C, (r, u, f) = cam_late(t); P = planet_late(t)
    out = dict(C=C, r=r, u=u, f=f, vf=vf, P=P)
    _cache[t] = out; return out
def _core_gap(t):
    """screen distance (px) from the planet's limb to the galaxy core, and the core's screen spot"""
    s_ = state(t); F = H / 2 / math.tan(math.radians(s_['vf']) / 2)
    def scr(X):
        d = X - s_['C']; z = d @ s_['f']; return np.array([W / 2 + F * (d @ s_['r']) / z, H / 2 - F * (d @ s_['u']) / z]), z
    pc, pz = scr(s_['P']); cc, _z = scr(CORE)
    return float(np.linalg.norm(cc - pc) - F * math.tan(math.asin(min(1.0, R / pz)))), cc
_tsc = np.round(np.arange(8.0, T_F1, 0.01), 3); _gsc = [_core_gap(x) for x in _tsc]
T_GAL = float(next(x for x, (g_, c_) in zip(_tsc, _gsc) if -300 < c_[0] < W + 300 and -300 < c_[1] < H + 300))   # disk's edge in
_ins = [x for x, (g_, c_) in zip(_tsc, _gsc) if g_ < 0]
T_ECL0, T_ECL1 = float(_ins[0]), float(_ins[-1])            # the core goes behind the planet / comes out at its upper right

# ------------------------------------------------------------------ 16.5-20 s: the planet into the cluster (graze #07, hit #02)
# From F2 it leaves the camera's frame and flies its own path: F2's spot -> F3's spot (560, 720 at 14.5 gu from F3's camera) ->
# the graze point -> the hit point.  It slows with the camera while they come out of arm 0 and glide into the clearing; from 19.0
# -- the camera braking -- it locks onto #02 and speeds up: V_F3P at F3's spot, V_HIT at the impact (the camera brakes, the
# planet does not; 快 -> 慢放 -> 快).  #07 and #02 are 3.5 gu apart, so at V_HIT the graze comes 4 frames before the hit.
_z07 = float((P07 - C3) @ CAM3.f)
G07 = P07 + (12.0 * CAM3.r + 16.0 * CAM3.u) * _z07 / CAM3.F  # graze point: F4's trail passes #07 at (+12, -16) px, ~0.39 gu --
                                                             # inside the ring (0.41-0.50 gu): the ring brushes #07, the planet misses
HIT = P02 - norm(P02 - G07) * R                              # planet centre when its surface touches #02
_P16 = _dive_state(T_F2)[2]; _V16 = (_dive_state(T_F2)[2] - _dive_state(T_F2 - 1e-3)[2]) / 1e-3
_PF3 = _dive_state(T_F3)[2]                                  # F3's spot
def _hseg(p0, m0, p1, m1, n):
    x = np.linspace(0, 1, n)[:, None]
    return (2 * x**3 - 3 * x**2 + 1) * p0 + (x**3 - 2 * x**2 + x) * m0 + (-2 * x**3 + 3 * x**2) * p1 + (x**3 - x**2) * m1
_KP = [_P16, _PF3, G07, HIT]; _KT = [norm(_V16), norm(G07 - _P16), norm(HIT - _PF3), norm(HIT - G07)]
_PP = np.concatenate([_hseg(_KP[i], _KT[i] * np.linalg.norm(_KP[i + 1] - _KP[i]), _KP[i + 1], _KT[i + 1] * np.linalg.norm(_KP[i + 1] - _KP[i]), 1200)[(1 if i else 0):]
                      for i in range(3)])
_LP = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(_PP, axis=0), axis=1))]); L_PL = float(_LP[-1])
_sF3, _sG = float(_LP[1199]), float(_LP[2398])
V_F3P = 19.0
_tp = np.linspace(T_F2, T_HIT, 14001)
def _pknots(vmin, vh): return [T_F2, 17.8, 18.9, T_F3, T_HIT], [float(np.linalg.norm(_V16)), vmin, 1.05 * vmin, V_F3P, vh]
def _pinteg(kn):
    v = pchip(*kn, _tp); return v, np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 * np.diff(_tp))])
VMIN, V_HIT = 11.0, 28.0
for _ in range(40):
    lo, hi = 5.0, 80.0
    for _k in range(40):              # impact speed: at the hit point at T_HIT
        V_HIT = (lo + hi) / 2; _vp, _sp = _pinteg(_pknots(VMIN, V_HIT))
        if _sp[-1] > L_PL: hi = V_HIT
        else: lo = V_HIT
    lo, hi = 2.0, 30.0
    for _k in range(40):              # glide speed: at F3's spot at T_F3
        VMIN = (lo + hi) / 2; _vp, _sp = _pinteg(_pknots(VMIN, V_HIT))
        if np.interp(T_F3, _tp, _sp) > _sF3: hi = VMIN
        else: lo = VMIN
_vp, _sp = _pinteg(_pknots(VMIN, V_HIT))
T_GRAZE = float(np.interp(_sG, _sp, _tp))                    # the ring brushes #07
def planet_fly(t):
    s = float(np.interp(t, _tp, _sp)); return np.array([np.interp(s, _LP, _PP[:, j]) for j in range(3)])
_DIR_HIT = norm(HIT - G07)
P0 = _op_planet(T0)                                          # the 「？」 dot at 6.0 s
_SPD11 = float(np.linalg.norm(_dive_state(T_F1 + 1e-3)[2] - _dive_state(T_F1)[2]) / 1e-3)
def planet_late(t):
    if t <= T_HIT: return planet_fly(t)
    return HIT + V_HIT * _DIR_HIT * (float(tau(t)) - float(tau(T_HIT)))     # (hidden: merges into #02 by 20.15)
def planet_scale(t):
    """the dot swells 6.6-8.1 (while the camera catches up), merges into #02 at the impact (story time)"""
    if t < T_DOT: return 0.02
    if t < T_FORM: return float(0.02 + 0.98 * sstep(T_DOT, T_FORM, t) ** 0.8)
    if t < T_HIT: return 1.0
    return float(max(0.0, 1.0 - (float(tau(t)) - float(tau(T_HIT))) / 0.04))

# ------------------------------------------------------------------ the fall: #02 drops straight down out of the disk
D_H = float(np.hypot(*(P02 - C3)[[0, 2]]))                 # horizontal camera -> #02 distance (the camera does not chase)
CAM_Y = [(T_HOLD1, P02[1]), (T_DROP, P02[1]), (T_F5, -2.4), (TE, -3.4)]     # camera sinks a little (跟而不锁)
# the tilt lags the star (拽着镜头往下摇): the star is always a little below the frame centre while it pulls the camera down
PIT = [(T_HOLD1, 0.0), (T_DROP, 0.0), (24.55, -0.4), (24.75, -6.0), (T_F5, -22.0), (25.4, -24.0), (25.9, -25.0), (TE, -25.0)]
T_JOLT = 0.25                     # 24.4 -> 24.65: reaches the fall speed
T_CRASH = 25.70                   # meteor enters the cloud top; the cloud glows from inside until the flash
Y_CRASH_SCR = 960.0               # where the crash shows on screen (px, 1080 tall): low in the frame, still in it
def cam_y(t): return float(pchip([k[0] for k in CAM_Y], [k[1] for k in CAM_Y], t)[0])
def pitch_fall(t): return float(pchip([k[0] for k in PIT], [k[1] for k in PIT], t)[0])
def _drop_s(t, v):
    x = np.clip(np.asarray(t, float) - T_DROP, 0, None)
    ramp = np.where(x < T_JOLT, x ** 3 / (T_JOLT ** 2) - x ** 4 / (2 * T_JOLT ** 3), T_JOLT / 2 + (x - T_JOLT))   # integral of sstep
    return v * ramp
def _crash_y_screen(v):
    t = T_CRASH; ym = P02[1] - float(_drop_s(t, v)); yc = cam_y(t)
    el = math.degrees(math.atan2(ym - yc, D_H)); F = H / 2 / math.tan(math.radians(float(vfov(t)[0])) / 2)
    return H / 2 - F * math.tan(math.radians(el - pitch_fall(t)))
_lo, _hi = 1.0, 200.0
for _ in range(60):
    V_FALL = (_lo + _hi) / 2
    if _crash_y_screen(V_FALL) < Y_CRASH_SCR: _lo = V_FALL
    else: _hi = V_FALL
V_FALL = (_lo + _hi) / 2
Y_CLOUD = P02[1] - float(_drop_s(T_CRASH, V_FALL))      # cloud-top height at the crash point (the heightfield is placed to it)
def meteor(t):
    """#02's position: fixed until the drop, then straight down"""
    return P02 - np.array([0, 1.0, 0]) * float(_drop_s(t, V_FALL))

# ------------------------------------------------------------------ camera after F3
_F_H3 = norm(np.array([CAM3.f[0], 0, CAM3.f[2]]))
def cam_late(t):
    if t <= T_HOLD0:
        # stopped at F3 since 19.5 (F3 and F4 are the same camera); the hit shakes it: a 3-frame jolt (screen time) on top of a
        # short wobble (story time), both under 0.5 deg -- the 2 deg punch-in is in vfov
        C = C3.copy()
        r, u, f = basis_aim(C, T, 820.0, 520.0, float(vfov(t)[0]))
        if T_HIT <= t < T_HIT + 0.9:
            x = float(tau(t)) - float(tau(T_HIT)); y = t - T_HIT
            a = math.radians(0.4) * math.exp(-x / 0.08) * math.sin(x * 95) + math.radians(0.5) * math.exp(-y / 0.05) * math.sin(y * 2 * math.pi / 0.1)
            f = norm(f + a * u); r = norm(np.cross(f, [0, 1, 0])); u = np.cross(r, f)
        return C, (r, u, f)
    if t <= T_HOLD1:
        y = C3[1] + (P02[1] - C3[1]) * float(sstep5(T_HOLD0, T_HOLD1, t))
        C = np.array([C3[0], y, C3[2]])
        return C, basis_aim(C, P02, 760.0, 540.0, float(vfov(t)[0]))
    C = np.array([C3[0], cam_y(t), C3[2]])
    rb, ub, fb = basis_aim(np.array([C3[0], P02[1], C3[2]]), P02, 760.0, 540.0, 50.0)
    f_h = norm(np.array([fb[0], 0, fb[2]]))                  # heading kept (镜头不掉头)
    return C, basis_pitch(f_h, pitch_fall(t))

# ------------------------------------------------------------------ moon (24.4-26.0 only): F5's spot relative to the 25.0 heading
def moon_dir():
    C, (r, u, f) = cam_late(T_F5); f_h = norm(np.array([f[0], 0, f[2]])); r_h = norm(np.cross(f_h, [0, 1, 0]))
    a, e = math.radians(-36.3), math.radians(3.8)                   # 36.3 deg left of the heading, 3.8 deg above the horizon
    d = math.cos(e) * (math.cos(a) * f_h + math.sin(a) * r_h) + math.sin(e) * np.array([0, 1.0, 0]); return norm(d)

# ------------------------------------------------------------------ the ring: normal from the keyframes (planet.ring_frame)
def ring_frame(cam_pos, cam_u, cam_r, P, elev_deg, roll_deg):
    d = norm(P - cam_pos); up = norm(cam_u - (cam_u @ d) * d); e = math.radians(elev_deg)
    n = norm(math.cos(e) * up - math.sin(e) * d)
    a = math.radians(roll_deg); n = n * math.cos(a) + np.cross(d, n) * math.sin(a) + d * (d @ n) * (1 - math.cos(a))
    return n
def _ring_key(t, elev, roll):
    s = state(t); return ring_frame(s['C'], s['u'], s['r'], s['P'], elev, roll)
RN1, RN2, RN3 = _ring_key(T_F1, 29, -8), _ring_key(T_F2, 4.0, -7), _ring_key(T_F3, 12.0, -10)
RN0 = _ring_key(7.9, 32, -8)       # the side view: with F1's tilt the ring would be edge-on (a line) from the left-rear
def _slerp(a, b, w):
    d = float(np.clip(np.dot(a, b), -1, 1)); th = math.acos(d)
    if th < 1e-6: return a
    return (math.sin((1 - w) * th) * a + math.sin(w * th) * b) / math.sin(th)
def ring_normal(t):
    if t <= T_F1: return norm(_slerp(RN0, RN1, float(sstep(9.0, 10.6, t))))   # turns to F1's tilt while the camera circles behind
    if t <= T_F2: return norm(_slerp(RN1, RN2, float(sstep(T_F1 + 0.2 * (T_F2 - T_F1), T_F1 + 0.8 * (T_F2 - T_F1), t))))   # edge-on through the swoop
    return norm(_slerp(RN2, RN3, float(sstep(T_F2, T_F3, t))))

# ------------------------------------------------------------------ phases (screen time) for the HUD / curve figure
PH = [(T0, T_DOT, '黑'), (T_DOT, T_NEAR, '推近 · 绕成环'), (T_NEAR, T_ECL0, '甩开 · 绕到身后'), (T_ECL0, T_ECL1, '蚀'), (T_ECL1, T_F1, '破开'),
      (T_F1, T_PULL, '俯冲'), (T_PULL, T_LOW, '一路拉起'), (T_LOW, T_OUT, '0 号臂里到底'), (T_OUT, T_BRK0, '出旋臂'), (T_BRK0, T_F3, '刹车'),
      (T_F3, T_HIT, '甩出'), (T_HIT, T_REF1, '命中'), (T_HOLD0, T_HOLD1, '停'), (T_HEAVY, T_DROP, '变重'), (T_DROP, T_FL0, '坠落'), (T_FL0, TE, '白闪')]

# ------------------------------------------------------------------ fly-by stars: ~10 choreographed, left / right / overhead, each
# flashing 2-3 frames of unreadable text -- all where the camera is inside the star layer: sinking into arm 0, through it, out of it
FLY = []
_FT = [T_X3 - 0.55, T_X3 - 0.4, T_X3 - 0.25, T_X3 - 0.1, T_X3 + 0.05, T_X3 + 0.2, T_F2 - 0.05, T_F2 + 0.08, T_F2 + 0.2, T_F2 + 0.33]
for k, (ang, lat) in enumerate([(180, 0.45), (0, 0.35), (90, 0.55), (205, 0.30), (-25, 0.50), (70, 0.40), (160, 0.60), (20, 0.30), (115, 0.45), (-5, 0.55)]):
    tk = _FT[k]
    s = state(tk); a = math.radians(ang)
    FLY.append((tk, s['C'] + lat * (math.cos(a) * s['r'] + math.sin(a) * s['u'])))

def report():
    print('route B: F1 at az %.1f, %.1f gu from the cluster; 6-11 s path %.1f gu, route A %.1f gu (ground %.1f, v1 straight), F2 -> F3 %.1f gu' % (
        F1_AZ, np.linalg.norm(CAM1.pos - T), L0, LA, _SH, LB))
    _vd = lambda t: float(np.interp(t, _tv, _v))
    print('camera speed: %.0f @11.0, dive peak %.1f @12.7, 38 @14.6, 21.5 @16.1, %.0f @F2 %.1f, glide %.1f @17.4, 9 -> 4.5 in %.1f-%.1f, 0 @F3 %.1f' % (
        V11, VPK, V16, T_F2, VA, T_BRK0, T_BRK1, T_F3))
    print('swoop: %.0f deg at F1, steepest %.1f deg at %.2f s, %.0f deg over the branch, lowest %.2f gu at %.2f s, F2 on the %.1f deg climb' % (
        SW_TH0, math.degrees(SW_THM), T_PULL, SW_TH2, float(_yAs.min()), T_LOW, math.degrees(math.atan(_climb))))
    print('arms: (1) arm 1 at %.2f s (r %.0f, %.1f gu above the disk, %.0f gu/s), (2) branch at %.2f s (r %.0f, %.1f gu, %.0f gu/s), (3) arm 0 edge at %.2f s (r %.0f, %.1f gu, %.0f gu/s); out of arm 0 at %.2f s' % (
        T_X1, math.hypot(*_g[_i1]), _PA[_i1, 1], _vd(T_X1), T_X2, math.hypot(*_g[_i2]), _PA[_i2, 1], _vd(T_X2), T_X3, math.hypot(*_g[_i3]), _PA[_i3, 1], _vd(T_X3), T_OUT))
    print('planet after F2: %.1f gu/s @F2, glides %.1f, %.1f @F3 (its F3 spot), graze #07 at %.2f s, hits #02 at %.1f gu/s; path %.1f gu' % (
        float(np.linalg.norm(_V16)), VMIN, V_F3P, T_GRAZE, V_HIT, L_PL))
    print('planet: R %.2f; camera distance F1 %.3f F2 %.3f F3 %.2f; speed @11.0 %.1f gu/s; at 6.0 s %s (%.1f gu from the core)' % (
        R, PK[0][3], PK[1][3], PK[2][3], _SPD11, np.round(P0, 2), np.linalg.norm(P0)))
    print('opening: swells %.2f-%.2f (camera %.1f gu off), side by side %.2f (%.2f gu), galaxy edge in %.2f, eclipse %.2f-%.2f (camera on the core line %.2f: az %.1f el %.1f), F1 az %.1f el %.1f' % (
        T_DOT, T_FORM, np.linalg.norm(state(T_FORM)['C'] - state(T_FORM)['P']), T_NEAR, np.linalg.norm(state(T_NEAR)['C'] - state(T_NEAR)['P']),
        T_GAL, T_ECL0, T_ECL1, T_ECL, _azc - 180.0, -_elc, _a11, _e11))
    print('#02 %s  #07 %s  graze point %.2f gu from #07; hit point %s' % (np.round(P02, 2), np.round(P07, 2), np.linalg.norm(G07 - P07), np.round(HIT, 2)))
    print('fall: D_H %.1f gu, fall speed %.1f gu/s, cloud top at y %.1f gu (camera %.1f above it @25.0)' % (D_H, V_FALL, Y_CLOUD, cam_y(T_F5) - Y_CLOUD))
    print('slow-mo: story time %.3f s over 20.0-20.9' % (float(tau(20.9)) - float(tau(20.0))))

if __name__ == '__main__':
    report()
