"""m8 - 40-58 s motion model: F7 -> 弹射 -> 入水 -> F8a -> F8b (shared by curve8.py / layout8.py).

Local frame (metres): origin = 玄奘's standing leaf (previz T_W), s = horizontal toward the moon azimuth,
l = to the right of s, y = up from the water surface.  Previz world: az 0 = -z, +90 = +x (same as scene.json).
Under-water geometry is taken from the v9 concept scene (uw9: mud at y=0, surface at YS=4.6) via uw2sl()."""
import math, numpy as np

G = 9.81
EL_M, AZ_M = 15.0, 26.0            # moon in air: elevation (= F8w) / azimuth (= terrain key light 26.3 deg, 40 s screen-up 28 deg)
NEFF = 1.20                        # uw9's stylised water
EW = math.degrees(math.acos(math.cos(math.radians(EL_M)) / NEFF))   # moon seen from under water (36.4 deg)
SNELL = math.degrees(math.asin(1 / NEFF))                          # Snell-window half angle (56.4 deg)
DEPTH = 4.6                        # hall depth (uw9 YS)
LEAF_H = 1.05                      # 玄奘 standing leaf above water (uw9 stand h)
BIRD_L, BIRD_SPAN, FISH_L = 1.5, 2.4, 0.78
MOON_D = 4.7                       # stylised moon diameter (deg), measured on F8w
SENSOR_H = 20.25                   # previz: 36 x 20.25 mm (28 mm <-> vfov 39.8 deg)
mm2vf = lambda f: 2 * math.degrees(math.atan(SENSOR_H / 2 / f))
vf2mm = lambda v: SENSOR_H / 2 / math.tan(math.radians(v / 2))
FSH, FSL = math.sin(math.radians(AZ_M)), -math.cos(math.radians(AZ_M))       # s axis in previz (x, z)
RSH, RSL = math.sin(math.radians(AZ_M + 90)), -math.cos(math.radians(AZ_M + 90))
def world2sl(x, z):   # previz metres -> (s, l)
    return x * FSH + z * FSL, x * RSH + z * RSL
def sl2world(s, l):
    return s * FSH + l * RSH, s * FSL + l * RSL
# uw9 -> local: uw9 yaw psi (atan2(x, z)) maps to bearing phi = -(psi + 10) (moon at uw9 yaw -10, 17 deg right of F8w's axis)
UW_LEAF = np.array([-1.25, 7.65]); _f = np.array([math.sin(math.radians(-10)), math.cos(math.radians(-10))])
_lft = np.array([math.sin(math.radians(80)), math.cos(math.radians(80))])
def uw2sl(p):
    v = np.array([p[0], p[2]]) - UW_LEAF
    return np.array([v @ _f, -(v @ _lft), p[1] - DEPTH])
uwyaw = lambda yaw: -(yaw + 10.0)

def sstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def pchip(xk, yk, x):
    xk = np.asarray(xk, float); yk = np.asarray(yk, float); x = np.atleast_1d(np.asarray(x, float))
    h = np.diff(xk); dl = np.diff(yk) / h; m = np.zeros_like(yk)
    for i in range(1, len(xk) - 1):
        if dl[i - 1] * dl[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]; m[i] = (w1 + w2) / (w1 / dl[i - 1] + w2 / dl[i])
    i = np.clip(np.searchsorted(xk, x) - 1, 0, len(xk) - 2); t = (x - xk[i]) / h[i]
    h00, h10, h01, h11 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t, -2 * t**3 + 3 * t**2, t**3 - t**2
    return h00 * yk[i] + h10 * h[i] * m[i] + h01 * yk[i + 1] + h11 * h[i] * m[i + 1]

# ------------------------------------------------------------------ beats (screen time, s)
T0, TE = 40.0, 58.0
TB = 44.0                                   # spread ends
TS0 = 43.6                                  # camera eases into the swing a little before
TP0, TP1, TL = 45.0, 45.55, 45.70           # crouch + stem bend, rebound, launch
SM0, SM1, SM2, SM3, SLO = 46.20, 46.60, 47.70, 48.10, 0.20   # apex slow-mo ramp/hold/ramp
TW, TCUT = 49.50, 49.85                     # F8w; lens passes the surface (藏刀③)
TA8, TB8 = 51.0, 54.0                       # F8a, F8b
PH = [(40.0, TB, '蔓延（续）'), (TB, TP0, '转身'), (TP0, TL, '压弯\n回弹'), (TL, SM1, '上升'), (SM1, SM2, '顶点慢放 0.2×'),
      (SM2, SM3, '收翅'), (SM3, TW, '俯冲'), (TW, 50.0, '入水'), (50.0, 51.5, '入殿'), (51.5, 52.5, '下移'),
      (52.5, 53.3, '显影'), (53.3, 56.0, '读'), (56.0, 58.0, '牵丝')]

# ------------------------------------------------------------------ time warp (story time tau)
_tg = np.linspace(T0, TE, 18001)
def slow(t):
    t = np.asarray(t, float)
    return 1 - (1 - SLO) * (sstep(SM0, SM1, t) - sstep(SM2, SM3, t))
_tau = np.concatenate([[T0], T0 + np.cumsum((slow(_tg[1:]) + slow(_tg[:-1])) / 2 * np.diff(_tg))])
tau = lambda t: np.interp(t, _tg, _tau)
untau = lambda T: np.interp(T, _tau, _tg)

# ------------------------------------------------------------------ 玄奘 leaf: bend back toward the camera, rebound forward
def leaf_top(t):
    """(s, y) of the leaf centre; the stem base is fixed at (0, 0)"""
    T = tau(t)
    b = np.where(T < TL, sstep(TP0, TP1, T) - sstep(TP1, TL, T), 0.0)       # 0 -> 1 -> 0
    x = np.clip(T - TL, 0, None); ring = np.where(T > TL, np.exp(-x / 0.45) * np.sin(2 * np.pi * x / 0.55), 0.0)
    return -0.55 * b + 0.30 * ring, LEAF_H - 0.62 * b + 0.12 * ring

# ------------------------------------------------------------------ bird / fish (story-time physics)
A = np.array([3.5, 0.0, 5.0])               # apex: 3.5 m beyond the leaf, 5 m above water (3.8 m above the leaf)
Y0 = LEAF_H + 0.15
TUP = math.sqrt(2 * (A[2] - Y0) / G); VY0 = G * TUP; VS0 = A[0] / TUP
TA = float(tau(TL)) + TUP                   # story time of the apex
tA = float(untau(TA))                       # screen time of the apex
# F8w (uw9): camera 7.0 m from the leaf, leaf 37 deg right of the axis, moon 17 deg right; entry 3.4 m ahead, 0.68 m left
# (same ray as the v9 concept's 1.7 / 0.34 m; at 3.4 m the 1.5 m bird spans ~12% of the frame width, as drawn in F8w)
C_W = np.array([-7.0 * math.cos(math.radians(20)), -7.0 * math.sin(math.radians(20)), 0.10])
PHI_W, PIT_W, VF_W = -17.0, -12.0, 90.0
_fw = np.array([math.cos(math.radians(PHI_W)), math.sin(math.radians(PHI_W))])
_lw = np.array([math.sin(math.radians(PHI_W)), -math.cos(math.radians(PHI_W))])
E_D = 3.4
E = np.array([*(C_W[:2] + E_D * _fw + 0.2 * E_D * _lw), 0.0])
TENT = 49.50                                # bird's centre crosses the surface = F8w (half in, half out)
BZ = [A, A + np.array([1.6, -0.25, 0.45]), E + np.array([0.45, 0.55, 2.3]), E]
def bez(u):
    u = np.asarray(u, float)[..., None]
    return ((1 - u) ** 3 * BZ[0] + 3 * (1 - u) ** 2 * u * BZ[1] + 3 * (1 - u) * u * u * BZ[2] + u ** 3 * BZ[3])
_uu = np.linspace(0, 1, 4001); _bp = bez(_uu); _bs = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(_bp, axis=0), axis=1))])
LDIVE = float(_bs[-1]); TDIVE = float(tau(TENT)) - TA
# dive speed profile (story): starts at the ballistic speed, dips in the wing-over, then folds and accelerates
_x = np.linspace(0, 1, 2001); _g = 0.55 - 0.28 * np.sin(np.pi * np.clip(_x / 0.5, 0, 1)) + 1.05 * _x ** 1.9
_gs = np.concatenate([[0], np.cumsum((_g[1:] + _g[:-1]) / 2 * np.diff(_x))]); KDIVE = LDIVE / (TDIVE * _gs[-1])
def _entry_speed():
    T1 = float(tau(TENT)); h = 1e-3
    return float(np.linalg.norm(bez(np.interp(np.interp((T1 - TA) / TDIVE, _x, _gs) * KDIVE * TDIVE, _bs, _uu)) -
                                bez(np.interp(np.interp((T1 - h - TA) / TDIVE, _x, _gs) * KDIVE * TDIVE, _bs, _uu))) / h)
def _solve_kpl():
    D = float(np.linalg.norm(np.array([0.05, 0.20, -1.10]))); dt = 49.70 - TENT; ve = _entry_speed(); lo, hi = 0.05, 30.0
    for _ in range(60):
        k = (lo + hi) / 2; v0 = D * k / (1 - math.exp(-k)) / dt
        lo, hi = (k, hi) if v0 < ve else (lo, k)
    return (lo + hi) / 2
def bird_pos(t):
    t = np.atleast_1d(np.asarray(t, float)); T = tau(t); out = np.zeros((t.size, 3))
    ls, ly = leaf_top(t)
    pre = T < TL
    out[pre] = np.stack([ls[pre], np.zeros(pre.sum()), ly[pre] + 0.15], -1)
    up = (T >= TL) & (T < TA); x = T[up] - float(tau(TL))
    out[up] = np.stack([VS0 * x, 0 * x, Y0 + VY0 * x - 0.5 * G * x * x], -1)
    dv = (T >= TA) & (t <= TENT); xd = (T[dv] - TA) / TDIVE
    sd = np.interp(xd, _x, _gs) * KDIVE * TDIVE
    out[dv] = bez(np.interp(sd, _bs, _uu))
    # under water: the plunge slows, 字迹 re-wind into a fish, which swims to the root face
    wk = [(TENT, E), (49.70, E + [0.05, 0.20, -1.10]), (50.20, [-3.90, -2.50, -1.70]), (TA8, [-4.63, -0.33, -2.65]),
          (52.30, [-2.85, -0.55, -4.05]), (52.55, [-2.55, -0.75, -4.18]), (53.30, [-1.95, -1.50, -4.08]),
          (TB8, [-1.07, -2.67, -3.96]), (56.0, [-0.90, -2.90, -3.80]), (TE, [-0.90, -2.90, -3.70])]
    uw = t > TENT
    if uw.any():
        kt = [k[0] for k in wk]; kp = np.array([k[1] for k in wk], float)
        out[uw] = np.stack([pchip(kt, kp[:, j], t[uw]) for j in range(3)], -1)
        # the plunge keeps the entry speed (~12.7 m/s) and is braked by the water within ~0.1 s (no stop at the surface)
        pl = uw & (t < wk[1][0])
        if pl.any():
            u = (t[pl] - TENT) / (wk[1][0] - TENT); g = (1 - np.exp(-u * KPL)) / (1 - math.exp(-KPL))
            out[pl] = E + (np.asarray(wk[1][1], float) - E) * g[:, None]
    return out
KPL = _solve_kpl()

# ------------------------------------------------------------------ camera
P_A = A - (A[2] - 1.0) / math.tan(math.radians(EL_M)) * np.array([1.0, 0.0, math.tan(math.radians(EL_M))])  # apex on the moon ray
P_A[2] = 1.0
UW_A = uw2sl([0.45, 1.45, 0.9]); UW_B = uw2sl([-0.434, 0.555, 4.523])          # F8a / F8b camera positions
FACE = uw2sl([-0.25, 0.235, 5.6]); FACE_N = np.array([-0.966, -0.257, 0.0]); FACE_R = 0.206
STEM_BASE = uw2sl([-1.12, 0.40, 7.48]); ROOT_END = uw2sl([-1.133, 0.235, 7.505])
H40 = 14.05; V40 = 1.25; TAU40 = 2.0
SW = [(TS0, 90.0, None), (44.0, 86.0, 10.55), (44.5, 70.0, 10.20), (45.0, 46.0, 9.70), (TP1, 27.0, 9.40), (TL, 23.0, 9.45),
      (46.0, 15.0, 9.60), (46.3, 8.5, 10.10), (SM1, 4.0, 10.70), (47.0, 1.2, 11.20), (None, None, None), (SM2, None, None)]
# (t, camera elevation seen from the leaf (deg), distance (m)); the camera reaches the moon ray exactly at the apex
CK = [  # t, s, l, y after the swing
    (SM3, P_A[0] + 0.25, -0.08, 0.96), (48.6, -10.0, -0.55, 0.78), (49.05, -8.25, -1.35, 0.46), (TW, C_W[0], C_W[1], C_W[2]),
    (TCUT, C_W[0] + 0.15, C_W[1] + 0.12, -0.02), (50.0, -6.55, -2.15, -0.40), (50.5, -6.70, -1.30, -1.75),
    (TA8, UW_A[0], UW_A[1], UW_A[2]), (51.5, -6.55, -0.46, -3.42), (52.0, -5.30, -0.38, -3.75), (52.5, -4.25, -0.32, -3.94),
    (53.3, -3.48, -0.27, -4.03), (TB8, UW_B[0], UW_B[1], UW_B[2]), (56.0, UW_B[0] + 0.05, UW_B[1], UW_B[2] + 0.01),
    (57.0, -3.28, -0.28, -3.95), (TE, -3.50, -0.32, -3.62)]
def _h_push(t): return H40 - V40 * TAU40 * (1 - np.exp(-(np.asarray(t) - T0) / TAU40))
_y44 = float(_h_push(TS0)); SW[0] = (TS0, 90.0, _y44 - LEAF_H - 0.15)
_bP = math.degrees(math.atan2(P_A[2] - LEAF_H - 0.15, -P_A[0])); _rP = math.hypot(P_A[0], P_A[2] - LEAF_H - 0.15)
SW[-2] = (tA, _bP, _rP); SW[-1] = (SM2, _bP - 0.2, _rP + 0.03)
_st = [k[0] for k in SW]; _sb = [k[1] for k in SW]; _sr = [k[2] for k in SW]
def _swing(t):
    b = np.radians(pchip(_st, _sb, t)); r = pchip(_st, _sr, t)
    return np.stack([-r * np.cos(b), 0 * r, LEAF_H + 0.15 + r * np.sin(b)], -1)
_pS = _swing(np.array([SM2]))[0]
_kt = [SM2] + [k[0] for k in CK]; _kp = np.array([list(_pS)] + [list(k[1:]) for k in CK], float)
def cam_pos(t):
    t = np.atleast_1d(np.asarray(t, float)); out = np.stack([pchip(_kt, _kp[:, j], t) for j in range(3)], -1)
    sw = (t >= TS0) & (t < SM2)
    if sw.any(): out[sw] = _swing(t[sw])
    pre = t < TS0
    out[pre] = np.stack([0 * t[pre], 0 * t[pre], _h_push(t[pre])], -1)
    return out
# vertical field of view (deg)
VK = [(T0, 39.8), (SM3, 39.8), (48.6, 47.0), (49.05, 66.0), (TW, VF_W), (50.0, 88.0), (TA8, 76.0), (51.5, 72.0), (52.5, 58.0),
      (53.3, 52.0), (TB8, 50.0), (TE, 50.0)]
def vfov(t): return pchip([k[0] for k in VK], [k[1] for k in VK], t)
# framing: where the subject sits on screen (deg right / up of the axis) while the camera tracks it (跟而不锁)
FK_T = [TS0, 44.6, TP1, TL, 46.0, 46.3, SM1, SM2, SM3, 48.6]
FK_X = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -1.0, -3.0]
FK_Y = [0.0, -3.0, -5.0, -6.0, 1.0, 4.0, 6.0, 6.5, 6.0, 6.0]
WB0, WB1 = 48.45, 49.35                      # hand the framing over from the bird to F8w's fixed composition
# under water the camera is keyed directly (heading phi right of s, pitch)
UK = [(TW, PHI_W, PIT_W), (TCUT, -15.5, -13.0), (50.0, -13.0, -16.0), (50.5, -8.0, -4.0), (TA8, uwyaw(-8.0), 9.0),
      (51.5, -6.0, 2.0), (52.0, -10.0, -8.0), (52.5, -14.0, -13.0), (53.3, -18.0, -15.5), (TB8, uwyaw(9.7), -16.3),
      (56.0, -19.0, -15.0), (56.5, -17.5, -10.0), (57.2, -12.0, 10.0), (TE, -7.0, 36.0)]
def _angles_to(d):
    h = math.hypot(d[0], d[1]); return math.degrees(math.atan2(d[1], d[0])), math.degrees(math.atan2(d[2], h))
_TG = np.arange(TS0, TW + 1e-9, 1 / 240)
def _track_raw(tg):
    C = cam_pos(tg); B = bird_pos(tg); fx = pchip(FK_T, FK_X, tg); fy = pchip(FK_T, FK_Y, tg)
    d = B - C; h = np.hypot(d[:, 0], d[:, 1])
    az = np.where(h < 0.4, 0.0, np.degrees(np.arctan2(d[:, 1], d[:, 0]))); el = np.degrees(np.arctan2(d[:, 2], h))
    w = sstep(TS0, 44.8, tg)
    return (1 - w) * 2.0 + w * (az - fx), np.maximum(-90.0, el - fy)
def _follow(x, dt, om=13.0):
    y = np.empty_like(x); y[0] = x[0]; v = 0.0
    for i in range(1, x.size):
        a = om * om * (x[i] - y[i - 1]) - 2 * om * v; v += a * dt; y[i] = y[i - 1] + v * dt
    return y
_pr, _tr = _track_raw(_TG); _PF = _follow(_pr, 1 / 240); _TF = _follow(_tr, 1 / 240)
def cam_rot(t):
    """heading phi (deg, right of s) and pitch (deg) for each t"""
    t = np.atleast_1d(np.asarray(t, float))
    ut = [k[0] for k in UK]
    phi = pchip(ut, [k[1] for k in UK], t); pit = pchip(ut, [k[2] for k in UK], t)
    pre = t < TS0; phi[pre] = 2.0; pit[pre] = -90.0
    tr = (t >= TS0) & (t <= TW)
    if tr.any():
        wb = sstep(WB0, WB1, t[tr])
        phi[tr] = (1 - wb) * np.interp(t[tr], _TG, _PF) + wb * PHI_W
        pit[tr] = np.maximum(-90.0, (1 - wb) * np.interp(t[tr], _TG, _TF) + wb * PIT_W)
    return phi, pit

class Cam:
    def __init__(self, t, W=1920, H=1080):
        p, r = cam_pos(t)[0], cam_rot(t); self.t = t; self.pos = p; self.phi, self.pitch = float(r[0][0]), float(r[1][0])
        self.vf = float(vfov(t)[0]); self.W, self.H = W, H; self.F = H / 2 / math.tan(math.radians(self.vf / 2))
        ph, th = math.radians(self.phi), math.radians(self.pitch)
        self.f = np.array([math.cos(th) * math.cos(ph), math.cos(th) * math.sin(ph), math.sin(th)])
        self.r = np.array([-math.sin(ph), math.cos(ph), 0.0]); self.u = np.cross(self.f, self.r)
        self.hf = 2 * math.degrees(math.atan(W / 2 / self.F))
    def proj(self, P):
        d = np.atleast_2d(P) - self.pos; z = d @ self.f
        return np.stack([self.W / 2 + self.F * (d @ self.r) / z, self.H / 2 - self.F * (d @ self.u) / z, z], -1)
    def proj_dir(self, D):
        D = np.atleast_2d(D); z = D @ self.f
        return np.stack([self.W / 2 + self.F * (D @ self.r) / z, self.H / 2 - self.F * (D @ self.u) / z, z], -1)
def dvec(el, phi=0.0):
    e, a = math.radians(el), math.radians(phi); return np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
MOON = dvec(EL_M); MOON_REF = dvec(-EL_M); MOON_UW = dvec(EW)
def in_frame(c, D, margin=0.0):
    q = c.proj_dir(D)[0]; return q[2] > 0 and -margin <= q[0] <= c.W + margin and -margin <= q[1] <= c.H + margin
def underwater(t): return cam_pos(t)[:, 2] < 0
def moon_state(t):
    """0 none, 1 reflection only, 2 moon (+ maybe reflection), 3 moon in the Snell window (under water)"""
    c = Cam(t)
    if c.pos[2] < 0: return 3 if in_frame(c, MOON_UW) else 0
    m, r = in_frame(c, MOON), in_frame(c, MOON_REF)
    return 2 if m else (1 if r else 0)
def subject_share(t):
    """subject length as a share of frame width (bird 1.5 m in air, fish 0.78 m under water)"""
    c = Cam(t); B = bird_pos(t)[0]; d = np.linalg.norm(B - c.pos); L = BIRD_L if t <= TENT else FISH_L
    return L * c.F / d / c.W, d
