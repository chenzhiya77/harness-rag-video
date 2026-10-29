"""m28 - 58-62.2 s motion model: the return -- 上浮 -> 破水 -> 过荷塘 -> 穿云 -> 收星 -> 出瞳孔 (round 28).
Shared by previz_export.py (ret) and curve28.py.

Three spaces, two cuts.  Under water and in the air: m8's local frame (s toward the moon azimuth, l to the right, y up from the
water; metres).  The nebula: galaxy units gu (m15 / core.py's frame, y up).  The cloud cut (60.6 s) is hidden in a white flash, as
the 26.0 s one; the pupil (62.2 s) ends in the previz's dark (sRGB 7 / 6 / 26), where Ch2Camp takes over.

Round 28 decisions (all as proposed):
  1. the camera no longer comes to rest at 58.0 (m8's last key, PCHIP end slope 0): positions are re-shaped from 57.0, angles from
     57.2, the 58.0 pose itself is unchanged.  The answer bead pops out of the 西行 hole at 58.0 and rises straight up in its bubble
     (from 0.8 m/s, accelerating), rises in at the bottom edge, the camera takes it up to the zenith and under it: 59.2 = F9, 1.2 m
     under the bead, looking straight up, the Snell window at F9's 862 px.
  2. the bead breaks the surface first; the camera follows through the crown; the cut into the nebula is in the white at 60.6.
  3. looking up all the way; the air leg is one curve from the breach into the cloud well's mouth (log distance, faster and faster).
  4. the nebula leg goes straight up #02's fall line, out of F5's cloud sea, past the disk, to the eye window 12 gu above it; the gold
     threads reel #02 then #07 in; F10 (61.4): the window is 56 % of the frame height.
  5. the bead leaves first through the window (88 -> 18 px by 62.0, where Ch2Camp picks it up at 62.25), the window's dark centre
     fills the frame, 62.05-62.13 the previz's dark (an overlay in Ch2Previz.tsx).
"""
import math, numpy as np
import m8 as M8

nrm = lambda v: np.asarray(v, float) / np.linalg.norm(v)
def sstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def quint(t0, s0, t1, s1, t):
    """C2 quintic between two states s = (p, v, a) (arrays or scalars), evaluated at t (array -> leading axis)"""
    p0, v0, a0 = (np.asarray(x, float) for x in s0); p1, v1, a1 = (np.asarray(x, float) for x in s1); T = t1 - t0
    x = np.clip((np.asarray(t, float) - t0) / T, 0, 1)
    x = x.reshape(x.shape + (1,) * p0.ndim); x3, x4, x5 = x ** 3, x ** 4, x ** 5
    return (p0 * (1 - 10 * x3 + 15 * x4 - 6 * x5) + v0 * T * (x - 6 * x3 + 8 * x4 - 3 * x5) + a0 * T * T * (x * x - 3 * x3 + 3 * x4 - x5) / 2
            + a1 * T * T * (x3 - 2 * x4 + x5) / 2 + v1 * T * (-4 * x3 + 7 * x4 - 3 * x5) + p1 * (10 * x3 - 15 * x4 + 6 * x5))
def left_state(f, t, h=1e-4):
    """position, velocity, acceleration of f at t, from the left (m8's pchip is only C1 at its knots)"""
    p = np.array([f(t - 2 * h), f(t - h), f(t)], float)
    return p[2], (3 * p[2] - 4 * p[1] + p[0]) / (2 * h), (p[2] - 2 * p[1] + p[0]) / h ** 2

# ------------------------------------------------------------------ beats (screen time, s)
T57, T572, T58 = 57.0, 57.2, 58.0           # handoff: positions re-shaped from 57.0 (an m8 key), angles from 57.2 (an m8 key)
TBR = 59.2                                  # the bead breaks the surface = F9
TCL = 60.6                                  # the cloud cut, in the white (60.55-60.75)
TF10 = 61.4
R02, R07 = (60.85, 61.2), (61.1, 61.6)      # the gold threads reel #02, then #07 in (while both are still ahead of the camera)
T_LEAD = 61.75                              # the bead pulls ahead into the window
T_DARK0, T_DARK, TOUT = 62.05, 62.13, 62.2  # fade into the previz's dark; the dark held; Ch2Camp
PH = [(T58, 58.6, '珠出孔'), (58.6, TBR, '上浮'), (TBR, 59.5, '破水 · 过荷塘'), (59.5, 60.4, '升向云井口'), (60.4, 60.55, '进井口'),
      (60.55, 60.75, '白 · 穿云'), (60.75, 61.0, '冲出云海'), (61.0, 61.7, '收星'), (61.7, T_DARK0, '推进圆窗'), (T_DARK0, TOUT, '进瞳孔 · 黑')]

# ================================================================== under water and in the air (m8's frame, metres)
MU = 0.39                                   # metres per previz world unit
CEIL_U = 925.0                              # cloud base (u) = geo7.CEIL
_DB = nrm([0.139 * math.cos(math.radians(75)), -math.sin(math.radians(75)), -0.990 * math.cos(math.radians(75))])   # geo7.DB (the beam, downwards)
_HC_U = -_DB * (CEIL_U / -_DB[1])           # where the moon beam leaves the cloud base (world u; T_W is the origin)
def w2l(p):
    s, l = M8.world2sl(p[0] * MU, p[2] * MU); return np.array([s, l, p[1] * MU])
MOUTH = w2l(_HC_U)                          # the cloud well's mouth (centre, on the cloud base)
BEAM = nrm(MOUTH)                           # up the moon beam (T_W -> mouth): zenith 15 deg, ~162 deg from s
R_MOUTH = 230.0 * MU                        # the well's radius at the base (previz_export.wall_r)
HOLE = M8.FACE + np.array([0.0, 0.0, 0.62 * M8.FACE_R]) + 0.012 * np.array([M8.FACE_N[0], M8.FACE_N[1], 0.0])   # the 西行 hole (top of the face)
BREACH = np.array([HOLE[0], HOLE[1], 0.0])
HD = 1.2                                    # F9: the camera 1.2 m under the bead
R_B = 0.186                                 # bead radius (m): 88 px at 1.2 m on F9's lens (window radius 862 px with n = 1.2)
VF_BR = 2 * math.degrees(math.atan(540.0 / (862.0 / math.tan(math.radians(M8.SNELL)))))   # 86.6 deg: F9's window size with n = 1.2
# ---- the bead under water: pops out of the hole at V0_B, accelerates up (constant), reaches the surface at TBR
V0_B = 0.8
A_B = 2 * (-HOLE[2] - V0_B * (TBR - T58)) / (TBR - T58) ** 2
V_BR = V0_B + A_B * (TBR - T58)
def bead_uw(t):
    t = np.atleast_1d(np.asarray(t, float)); tau = np.clip(t - T58, 0, TBR - T58)
    return np.stack([HOLE[0] + 0 * tau, HOLE[1] + 0 * tau, HOLE[2] + V0_B * tau + 0.5 * A_B * tau ** 2], -1)
def bead_r_uw(t):
    return R_B * (0.15 + 0.85 * sstep(T58, 59.0, t))             # out of a 2.6 cm hole, grows as it rises (88 px on screen by F9)
# ---- the air leg: one cubic from the breach (leaving vertically) into the well's throat (arriving along the beam)
D_THROAT, D_END = 30.0, 20.0                # the curve ends 30 m up the throat; at the cut the bead is 20 m short of that end
K1, K2 = 110.0, 140.0
_E = MOUTH + BEAM * D_THROAT
_BZ = [BREACH, BREACH + np.array([0, 0, K1]), _E - K2 * BEAM, _E]
_uu = np.linspace(0, 1, 40001)
def _bez(u):
    u = np.asarray(u, float)[..., None]
    return (1 - u) ** 3 * _BZ[0] + 3 * (1 - u) ** 2 * u * _BZ[1] + 3 * (1 - u) * u * u * _BZ[2] + u ** 3 * _BZ[3]
_BP = _bez(_uu); _ARC = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(_BP, axis=0), axis=1))]); L_AIR = float(_ARC[-1])
PA = 1.5
R0 = V_BR / L_AIR                           # push rate at the breach (continues the bead's speed)
R1 = R0 + (math.log(L_AIR / D_END) / (TCL - TBR) - R0) * (PA + 1)
def dist_air(t):
    """bead: arc length still to go to the end of the curve (log distance, the rate R0 -> R1 accelerating)"""
    x = np.clip((np.asarray(t, float) - TBR) / (TCL - TBR), 0, None)
    I = (TCL - TBR) * (R0 * x + (R1 - R0) * x ** (PA + 1) / (PA + 1)); return L_AIR * np.exp(-I)
def _on_curve(s):
    s = np.atleast_1d(s); u = np.interp(s, _ARC, _uu)
    p = _bez(u); h = 1e-4; tg = _bez(np.clip(u + h, 0, 1)) - _bez(np.clip(u - h, 0, 1))
    return p, tg / np.linalg.norm(tg, axis=-1, keepdims=True)
def bead_air(t):
    return _on_curve(L_AIR - dist_air(t))[0]
def tangent_air(t):
    return _on_curve(L_AIR - dist_air(t))[1]
# ---- the camera, 57.0-59.2: m8 until 57.0 (positions) / 57.2 (angles); quintics through 58.0 (m8's pose, kept) and 58.5 to 1.2 m
# under the bead at 59.2.  It backs off a little more, settles while the bead rises into view, then takes off after it.
_C57 = left_state(lambda x: float(M8.cam_pos(np.array([x]))[0][0]), T57), left_state(lambda x: float(M8.cam_pos(np.array([x]))[0][1]), T57), \
    left_state(lambda x: float(M8.cam_pos(np.array([x]))[0][2]), T57)
S57 = tuple(np.array([c[k] for c in _C57]) for k in range(3))
C58 = M8.cam_pos(np.array([T58]))[0]
_DH = nrm(np.array([HOLE[0] - C58[0], HOLE[1] - C58[1], 0.0]))   # horizontally toward the hole
S58 = (C58, np.array([-0.04, -0.01, 0.20]), np.zeros(3))
S585 = (C58 + 0.20 * _DH + np.array([0.0, 0.0, 0.07]), 0.75 * _DH + np.array([0.0, 0.0, 0.35]), 2.2 * _DH + np.array([0.0, 0.0, 1.8]))
S59 = (np.array([BREACH[0], BREACH[1], -HD]), np.array([0.0, 0.0, V_BR]), np.array([0.0, 0.0, A_B]))
def cam_uw(t):
    t = np.clip(np.atleast_1d(np.asarray(t, float)), T57, TBR); out = np.zeros((t.size, 3))
    for (a, sa), (b, sb) in (((T57, S57), (T58, S58)), ((T58, S58), (58.5, S585)), ((58.5, S585), (TBR, S59))):
        m = (t >= a) & (t <= b)
        if m.any(): out[m] = quint(a, sa, b, sb, t[m])
    return out
def cam_air(t):
    return bead_air(t) - HD * tangent_air(t)
# ---- angles under water (heading phi right of s, pitch; deg): m8 until 57.2, a quintic to 58.0's pose (still tilting up), the tilt
# slows while the bead rises in at the bottom edge (T_IN), then the bead slides up to the centre (T_LOCK) and the camera rides it
# to the zenith.  The pitch is the bead's own elevation plus an offset that eases to 0, so nothing overshoots.
_A572 = [left_state(lambda x: float(M8.cam_rot(np.array([x]))[k][0]), T572) for k in (0, 1)]
OM_TILT = 24.0                              # deg/s at 58.0 (m8's tilt was 43 deg/s at 57.5 and came to rest at 58.0)
OM_IN = 10.0                                # deg/s when the bead comes in
T_LOCK = 59.15                              # the bead is centred from here on (about centred from 59.0)
def _angles_57_58(t):
    ph = quint(T572, tuple(_A572[0]), T58, (-7.0, 0.0, 0.0), t); pt = quint(T572, tuple(_A572[1]), T58, (36.0, OM_TILT, 0.0), t)
    return ph, pt
def _bead_elev(t):
    """elevation of the bead seen from the camera (deg), in the heading plane"""
    c, b = cam_uw(t)[0], bead_uw(t)[0]; d = b - c
    return math.degrees(math.atan2(d[2], max(1e-6, math.hypot(d[0], d[1]))))
_TF = np.arange(T58, TBR + 1e-9, 1 / 600.0)
def _pitch_58():
    """the free tilt carries on, slowing to OM_IN; the bead comes in where it crosses the frame's bottom edge (T_IN); from there the
    pitch is the bead's elevation plus an offset that decays (the bead slides up to the centre without overshooting), 0 by T_LOCK"""
    be = np.array([_bead_elev(t) for t in _TF]); bd = np.gradient(be, _TF); vf = vfov_earth(_TF)
    om = OM_IN + (OM_TILT - OM_IN) * np.exp(-(_TF - T58) / 0.15)
    free = 36.0 + np.concatenate([[0.0], np.cumsum((om[1:] + om[:-1]) / 2 * np.diff(_TF))])
    i_in = int(np.argmax(be > free - 0.47 * vf))
    d0, k = free[i_in] - be[i_in], max(1e-3, (bd[i_in] - om[i_in]) / max(free[i_in] - be[i_in], 1e-3))
    # (r28 detail: one quintic for the offset, from the bead's entry to 59.15 -- the brake into the zenith is now the bead's own
    # geometry, 580 deg/s^2 at most instead of 840; the bead overshoots the centre by 0.5 deg)
    dl = quint(float(_TF[i_in]), (d0, -k * d0, 0.0), T_LOCK, (0.0, 0.0, 0.0), _TF)
    return np.where(np.arange(_TF.size) < i_in, free, be + np.where(_TF < T_LOCK, dl, 0.0)), float(_TF[i_in])
# vertical field of view: 50 (m8 from 54.0) -> F9's 86.6 at 59.2, kept in the air
def vfov_earth(t):
    return 50.0 + (VF_BR - 50.0) * sstep(58.25, TBR, t)
_PT58, T_IN = _pitch_58()
def angles_uw(t):
    t = np.atleast_1d(np.asarray(t, float)); ph = np.full(t.size, -7.0); pt = np.interp(t, _TF, _PT58)
    m = t < T58
    if m.any(): ph[m], pt[m] = _angles_57_58(t[m])
    m = t < T572
    if m.any(): ph[m], pt[m] = M8.cam_rot(t[m])
    return ph, pt
def basis_local(f, phi_ref=-7.0):
    """camera basis in m8's frame: r from the heading plane (no roll), u = f x r (m8's convention, mapped component-wise)"""
    r0 = np.array([-math.sin(math.radians(phi_ref)), math.cos(math.radians(phi_ref)), 0.0])
    r = nrm(r0 - (r0 @ f) * f); return r, np.cross(f, r), f
def earth_state(t):
    """camera (pos, r, u, f, vfov), bead (pos, radius) at t (57.0 <= t < TCL), m8's frame (m)"""
    t = float(t)
    if t <= TBR:
        c = cam_uw(t)[0]; ph, pt = angles_uw(t); ph, pt = math.radians(float(ph[0])), math.radians(float(pt[0]))
        f = np.array([math.cos(pt) * math.cos(ph), math.cos(pt) * math.sin(ph), math.sin(pt)])
        r = np.array([-math.sin(ph), math.cos(ph), 0.0]); u = np.cross(f, r)          # as m8.Cam (no roll)
        if t >= T58: b, rb = bead_uw(t)[0], float(bead_r_uw(t))
        else: b, rb = HOLE.copy(), 0.0
    else:
        b = bead_air(t)[0]; f = tangent_air(t)[0]; c = b - HD * f; rb = R_B
        r, u, f = basis_local(f)                                                       # the heading is -7 from 58.0 on: continuous
    return dict(C=c, r=r, u=u, f=f, vf=float(vfov_earth(t)), B=b, rb=rb)

# ================================================================== the nebula (gu)
import m15 as M15
P02, P07, Y_CLOUD = np.array(M15.P02, float), np.array(M15.P07, float), float(M15.Y_CLOUD)
C6 = np.array(M15.state(M15.T0)['C'], float)
VF_NEB = 2 * math.degrees(math.atan(540.0 / 760.0))       # F10's lens (760 px)
FPX_NEB = 760.0
YW = 12.0                                   # the eye window's plane, above the disk over the cluster
EA, EB = 4.0, 4.0 * 301.0 / 280.0           # the window's half axes (the 呆萌 eye: 113.5 x 122 sprite)
OFF = 3.0                                   # the camera's line, this far beside #02 (square to #02 -> #07), so #02 / #07 come in from the side
_d27 = (P07 - P02)[[0, 2]]; _o = nrm([-_d27[1], _d27[0]])
def _pol(d, r, u): return math.degrees(math.atan2(d @ u, d @ r)) % 360
def _pick():
    """which side of #02 the camera line runs, and the roll: #02 should come in from the left (F10 polar 160), #07 from above (98)"""
    best = None
    for sg in (1, -1):
        A = P02[[0, 2]] + sg * OFF * _o
        d2, d7 = nrm(P02[[0, 2]] - A), nrm(P07[[0, 2]] - A)
        for psi in np.radians(np.arange(0, 360, 0.5)):
            r = np.array([math.cos(psi), math.sin(psi)]); u = np.array([-math.sin(psi), math.cos(psi)])   # (x, z) of r and u = r x f
            e = abs(((_pol(d2, r, u) - 160 + 180) % 360) - 180) + abs(((_pol(d7, r, u) - 98 + 180) % 360) - 180)
            if best is None or e < best[0]: best = (e, sg, psi, A)
    return best
_E_PICK, _SG, PSI, AXIS = _pick()
R_NEB = np.array([math.cos(PSI), 0.0, math.sin(PSI)]); F_NEB = np.array([0.0, 1.0, 0.0]); U_NEB = np.cross(R_NEB, F_NEB)
D0_NEB = YW - Y_CLOUD
D_F10 = EB / (301.0 / FPX_NEB)              # F10: the window's half height is 301 px
D_END_NEB = 1.3
# push rate (-dlnD/dt) rising linearly; fitted so that D(F10) = D_F10 and D(62.2) = D_END_NEB
_I1, _I2 = math.log(D0_NEB / D_F10), math.log(D_F10 / D_END_NEB)
_KR = (_I2 - _I1) / (0.8 * 0.8)            # r(t) = RA + KR (t - TCL): integral over [0, .8] = .8 RA + .32 KR, over [.8, 1.6] = .8 RA + .96 KR
RA_NEB = (_I1 - 0.32 * _KR) / 0.8
def neb_D(t):
    x = np.clip(np.asarray(t, float) - TCL, 0, None); return D0_NEB * np.exp(-(RA_NEB * x + 0.5 * _KR * x * x))
def neb_cam(t):
    D = neb_D(t); return np.stack([np.full_like(np.atleast_1d(D), AXIS[0]), YW - np.atleast_1d(D), np.full_like(np.atleast_1d(D), AXIS[1])], -1)
R_BN = 0.1505                               # bead radius (gu): 88 px at 1.3 gu on F10's lens
B_LEAD = 1.3                                # bead ahead of the camera (gu)
def neb_bead_px(t):
    """screen radius of the bead (px): 88, then it pulls ahead into the window (Ch2Camp picks it up at 18 px)"""
    t = np.asarray(t, float)
    return np.where(t < T_LEAD, 88.0, np.exp(np.interp(t, [T_LEAD, 61.9, 62.0, 62.08, 62.12], np.log([88.0, 40.0, 18.0, 10.0, 7.0]))))
def neb_bead(t):
    b = B_LEAD * 88.0 / neb_bead_px(t); return neb_cam(t) + np.atleast_1d(b)[:, None] * F_NEB
R_SMALL = 0.035                             # the amber beads ①② (gu)
A02, A07 = math.radians(160.0), math.radians(100.0)   # where they hang on the answer bead (screen polar)
def _attach(t, a):
    return neb_bead(t) + (R_BN + R_SMALL * 1.1) * (math.cos(a) * R_NEB + math.sin(a) * U_NEB)
SNAP = 0.08                                 # the thread goes taut: the star leaves its place over this long
def neb_star(t, which):
    """#02 / #07 at t, and how far its reel is (0..1): in place; reeled in (in the camera's frame, so it stays ahead of the lens:
    its offset from the camera eases from where it was to its place on the bead); then hanging on the bead"""
    P, (a0, a1), ang = (P02, R02, A02) if which == 2 else (P07, R07, A07)
    t = np.atleast_1d(np.asarray(t, float)); u = np.clip((t - a0) / (a1 - a0), 0, 1)
    g = u * u * (3 - 2 * u)
    rel0 = P[None, :] - neb_cam(a0)                          # offset from the camera when the thread goes taut
    rel1 = _attach(t, ang) - neb_cam(t)
    rel = rel0 * (1 - g)[:, None] + rel1 * g[:, None]
    taut = sstep(a0, a0 + SNAP, t)[:, None]                 # world-fixed -> riding with the camera
    pos = (1 - taut) * P[None, :] + taut * (neb_cam(t) + rel)
    return np.where((t < a0)[:, None], P[None, :], pos), u
def window_share(t):
    return np.minimum(1.0, 2 * FPX_NEB * EB / neb_D(t) / 1080.0)

# ================================================================== readouts
def earth_window_share(st):
    """share of the frame's centre column inside the next window: the Snell window under water, the well's mouth in the air"""
    c, r, u, f, vf = st['C'], st['r'], st['u'], st['f'], st['vf']; F = 540 / math.tan(math.radians(vf / 2)); n = 0
    for y in np.linspace(-539.5, 539.5, 216):
        d = nrm(f - (y / F) * u)
        if c[2] < 0:
            n += 1 if d[2] > 0 and math.degrees(math.acos(min(1, d[2]))) < M8.SNELL else 0
        elif d[2] > 1e-6:
            p = c + d * ((MOUTH[2] - c[2]) / d[2]); n += 1 if math.hypot(p[0] - MOUTH[0], p[1] - MOUTH[1]) < R_MOUTH else 0
    return n / 216.0
def report():
    print('m28: hole %s, breach %s, mouth %s (r %.0f m), beam zenith %.1f deg / %.0f deg from s' % (
        np.round(HOLE, 3), np.round(BREACH, 2), np.round(MOUTH, 1), R_MOUTH, math.degrees(math.acos(BEAM[2])), math.degrees(math.atan2(BEAM[1], BEAM[0]))))
    print('bead under water: %.2f m in %.1f s, from %.1f to %.2f m/s (a %.2f m/s^2); radius %.3f m; F9 vfov %.1f deg (%.1f mm)' % (
        -HOLE[2], TBR - T58, V0_B, V_BR, A_B, R_B, VF_BR, M8.vf2mm(VF_BR)))
    # handoff: 57.0 / 58.0 identical, 57-58 deviation
    ts = np.arange(T57, T58 + 1e-9, 1 / 30.0); old = M8.cam_pos(ts); new = cam_uw(ts); po = M8.cam_rot(ts)[1]; pn = np.array([float(angles_uw(x)[1][0]) for x in ts])
    print('handoff: 57.0 diff %.2e m, 58.0 diff %.2e m / %.2e deg; 57-58 s max %.1f cm, max pitch %.2f deg' % (
        np.linalg.norm(old[0] - new[0]), np.linalg.norm(old[-1] - new[-1]), abs(po[-1] - pn[-1]), 100 * np.max(np.linalg.norm(old - new, axis=1)), np.max(np.abs(po - pn))))
    # the bead on screen 58.0-59.2
    t_in = t_c = None
    for t in np.arange(T58, TBR + 1e-9, 1 / 120.0):
        st = earth_state(t); d = st['B'] - st['C']; z = d @ st['f']; F = 540 / math.tan(math.radians(st['vf'] / 2))
        y = 540 - F * (d @ st['u']) / z if z > 0 else 1e9; x = 960 + F * (d @ st['r']) / z if z > 0 else 1e9
        if t_in is None and y < 1080 + st['rb'] * F / max(z, 1e-3): t_in = t
        if t_c is None and math.hypot(x - 960, y - 540) < 25: t_c = t
    print('bead: in at the bottom edge %.2f s, within 25 px of the centre %.2f s' % (t_in, t_c))
    pt = np.array([float(angles_uw(x)[1][0]) for x in _TF]); rate = np.gradient(pt, _TF)
    print('pitch 58.0-59.2: %.1f -> %.1f deg, rate min %.1f max %.1f deg/s (monotone: %s)' % (pt[0], pt[-1], rate.min(), rate.max(), bool(np.all(rate > -1e-6))))
    ts = np.arange(TBR, TCL + 1e-9, 1 / 600.0); cy = np.array([cam_air(x)[0][2] for x in ts]); t_x = float(ts[np.argmax(cy > 0)])
    cb = np.array([cam_air(x)[0] for x in ts]); sp = np.linalg.norm(np.gradient(cb, ts, axis=0), axis=1)
    t_m = float(ts[np.argmax(cb[:, 2] > MOUTH[2])]) if np.any(cb[:, 2] > MOUTH[2]) else float('nan')
    print('air: curve %.0f m, the camera crosses the surface %.3f s, the cloud base %.3f s; top speed %.0f m/s at %.2f s; push rate %.3f -> %.2f /s' % (
        L_AIR, t_x, t_m, sp.max(), ts[np.argmax(sp)], R0, R1))
    for t in (58.0, 58.5, 59.0, 59.2, 59.5, 59.8, 60.0, 60.2, 60.4, 60.55):
        print('  %.2f window share %.0f%%' % (t, 100 * earth_window_share(earth_state(t))))
    print('nebula: camera line %.1f gu beside #02 (side %+d), roll %.1f deg (fit %.1f deg); D %.1f -> %.2f gu, F10 %.2f gu; push %.2f -> %.2f /s' % (
        OFF, _SG, math.degrees(PSI), _E_PICK, D0_NEB, D_END_NEB, D_F10, RA_NEB, RA_NEB + _KR * 1.6))
    for t in (60.6, 60.8, 61.0, 61.2, 61.4, 61.6, 61.8, 62.0, 62.13):
        D = float(neb_D(t)); v = float((neb_D(t - 1e-3) - neb_D(t + 1e-3)) / 2e-3)
        print('  %.2f D %.2f gu (y %.2f), %.1f gu/s, window %.0f%%, bead %.0f px' % (t, D, YW - D, v, 100 * float(window_share(t)), float(neb_bead_px(t))))
    c = neb_cam(TF10)[0]
    for w in (2, 7):
        p, uu = neb_star(TF10, w); d = p[0] - c; z = d @ F_NEB
        x, y = FPX_NEB * (d @ R_NEB) / z, FPX_NEB * (d @ U_NEB) / z
        print('  F10 #%02d: reel %.0f%%, screen polar %.0f deg, %.0f px from the centre' % (w, 100 * uu[0], math.degrees(math.atan2(y, x)) % 360, math.hypot(x, y)))
    yd = float(np.interp(P02[1], YW - neb_D(np.linspace(TCL, TOUT, 4001)), np.linspace(TCL, TOUT, 4001)))
    print('  crosses the disk (y %.2f) at %.2f s; the 6.0 s camera is %.0f gu from #02' % (P02[1], yd, np.linalg.norm(C6 - P02)))

if __name__ == '__main__':
    report()
