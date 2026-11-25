"""第 32 轮 · 30 s 下坠「贴背跟坠」（rider cam）的运动块面：镜头骑在鸟背上，和鸟一起掉、一起滚、一起刹，落叶时松手，再拉开到 F7。

和 m32_dive.py（镜头旁观、鸟甩开的那一版）比：
  - 镜头挂在鸟身上：鸟背后约 2.6 m、背上 0.8 m、偏一侧 0.45 m，20 mm（竖向视角 59°），看过鸟的肩头往前看目标；
    转动跟鸟（弹簧滞后约 0.1 s），受力跟鸟（鸟刹车时镜头惯性贴上去，鸟加速时被甩后一点）
  - 鸟一路陡扎，在俯冲里慢慢滚转 106°（背从朝北转到朝西 285°）；张半翅刹车；张翅抬头时就朝着起跳方向，不要发卡弯
  - 35.1 s 起镜头松手：刹住、停在叶子上方约 4.6 m 往下看，镜头从 20 mm 收到 28 mm（和正俯视那套一样）
  - 最后一段（旧 34.45–35.05 s）交叉淡化给正俯视那套渲染（S7 的叶子），镜头和鸟照这里的走：top 行的两套镜头列、鸟的列
  - S7 开头（旧 36.0–39.0 s）从落叶的特写往上拉开、转回 F7 的朝向，39.0 s 接回原来的镜头
产物 harness-rag-opening/public/ch2final/cloud/m32_rider.json（Ch2Final / Ch2Animatic32 的 m32='rider'）。
用法：python m32_rider.py [check]
"""
import os, sys, json, math, gzip
import numpy as np
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('m32_dive', os.path.join(HERE, 'm32_dive.py'))
B = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(B)       # shared helpers, the old rows, the launch pose
T, N, HZ, M, nrm, sstep, s5, pchip = B.T, B.N, B.HZ, B.M, B.nrm, B.sstep, B.s5, B.pchip
PUB = B.PUB
FW_L, LEAF = B.FW_L, B.LEAF
SC = B.SC                                                                      # previz scene.json (world, u)
V_DIVE, V_LAND = 59.0, 39.8                                                    # vertical field of view: 20 mm in the dive, 28 mm from the landing on

# ------------------------------------------------------------------ 0. the world -> top-row frames (fitted on the previz / top rows)
TOPJ = json.load(open(os.path.join(PUB, 'ch2final', 'top', 'top.json'), encoding='utf-8'))
TROWS = np.frombuffer(gzip.decompress(open(os.path.join(PUB, 'ch2final', 'top', 'rows.bin.gz'), 'rb').read()), dtype=np.float32).reshape(-1, TOPJ['row_w'])
trow = lambda t: TROWS[min(max(round(t * TOPJ['row_hz']) - TOPJ['row_i0'], 0), len(TROWS) - 1)].astype(float)
srow = lambda t: np.array(SC['cam'][int(round((t - SC['t0']) * SC['fps_samples']))], float)


def fit_rot(pairs):
    """least-squares 2-D rotation + offset: dst = R src + o (pairs of (src xz, dst xz))"""
    S = np.array([p[0] for p in pairs]); D = np.array([p[1] for p in pairs]); ms, md = S.mean(0), D.mean(0)
    H = (S - ms).T @ (D - md); U, _, Vt = np.linalg.svd(H); R = (U @ Vt).T
    if np.linalg.det(R) < 0: Vt[1] *= -1; R = (U @ Vt).T
    return R, md - R @ ms


_pc0, _pc1 = [], []
for t in np.arange(43.6, 45.4, 0.05):
    w = srow(t)[:3] * M; r = trow(t)
    _pc0.append((np.array([w[0], w[2]]), np.array([r[0], r[1]])))
    _pc1.append((np.array([w[0], w[2]]), np.array([r[13], r[15]])))
R0, O0 = fit_rot(_pc0); R1, O1 = fit_rot(_pc1)
H1 = float(np.mean([trow(t)[14] - srow(t)[1] * M for t in np.arange(43.6, 45.4, 0.05)]))   # the air frame's height offset (water at 4.6)


def w2c0(p):  return np.array([*(R0 @ np.array([p[0], p[2]]) + O0), p[1]])
def w2c0d(v): return np.array([*(R0 @ np.array([v[0], v[2]])), v[1]])
def w2air(p): x, z = R1 @ np.array([p[0], p[2]]) + O1; return np.array([x, p[1] + H1, z])
def w2aird(v): x, z = R1 @ np.array([v[0], v[2]]); return np.array([x, v[1], z])


_err = max(np.linalg.norm(w2c0(srow(t)[:3] * M) - trow(t)[0:3]) for t in (44.0, 44.6, 45.0))
assert _err < 0.01, f'cam0 frame fit {_err}'

# ------------------------------------------------------------------ 1. the bird: a steep dive, a slow roll, its own brake, the flare
HB_T = [30.0, 30.8, 31.6, 32.4, 33.0, 33.4, 33.8, 34.3, 34.8, 35.3, 35.7, 36.0, 36.3]
HB_H = [349.4, 309.0, 250.0, 165.0, 95.0, 58.0, 33.0, 17.0, 9.0, 4.6, 2.3, 1.2, 1.2]
hb = pchip(HB_T, HB_H, T)
start = np.array([B.OLD_BIRD[0, 0], B.OLD_BIRD[0, 2]]) * M
u_ = np.clip((T - 30.0) / 5.0, 0, 1)
F_ = -1.205 * u_ ** 3 + 1.41 * u_ ** 2 + 0.795 * u_                            # horizontal share: ~15 m/s at the exit, over the leaf from 35.0
P = np.stack([start[0] * (1 - F_), hb, start[1] * (1 - F_)], -1)
P[T >= 36.0 - 1e-9] = LEAF
V = np.gradient(P, 1 / HZ, axis=0); SPD = np.linalg.norm(V, axis=1); A = np.gradient(V, 1 / HZ, axis=0)

ROLL = 179.0 + 106.0 * s5(30.5, 35.0, T)                                        # the back's azimuth: north -> west (285)
FW = np.zeros((N, 3)); UP = np.zeros((N, 3)); SP = np.zeros(N)
for i in range(N):
    t = T[i]
    fw_d = nrm(V[i]) if SPD[i] > 0.5 else np.array([0, -1.0, 0])
    D = np.array([math.sin(math.radians(ROLL[i])), 0, math.cos(math.radians(ROLL[i]))])
    up_d = nrm(D - fw_d * np.dot(D, fw_d))
    a = s5(35.45, 35.95, t)                                                       # the flare: head up toward the back -> level, facing 285
    fw = nrm(fw_d * (1 - a) + FW_L * a); up = nrm(up_d * (1 - a) + np.array([0, 1.0, 0]) * a); up = nrm(up - fw * np.dot(up, fw))
    fl = (0.6 + 1.6 * min(SPD[i] / 110.0, 1.0)) * (1 - a)
    side = nrm(np.cross(fw, up))
    fw = nrm(fw + side * math.radians(fl * math.sin(2 * math.pi * 9.3 * t + 0.6)))
    up = nrm(up + side * math.radians(0.8 * fl * math.sin(2 * math.pi * 12.7 * t + 2.0))); up = nrm(up - fw * np.dot(up, fw))
    FW[i] = fw; UP[i] = up
    sp = 0.15 + 0.025 * math.sin(2 * math.pi * 13.0 * t + 0.3) * (1 - sstep(33.1, 33.4, t))
    sp = sp + (0.55 - sp) * sstep(33.1, 33.6, t)                                  # the air brake: half-open wings
    sp = sp - 0.12 * sstep(34.2, 34.8, t) * (1 - sstep(35.3, 35.5, t))
    sp = sp + (1.0 - sp) * sstep(35.45, 35.95, t)                                 # the flare
    SP[i] = sp
FW[T >= 36.0 - 1e-9] = FW_L; UP[T >= 36.0 - 1e-9] = np.array([0, 1.0, 0])

# ------------------------------------------------------------------ 2. the lens on its back (spring-lagged, surging), released into a hover
BACK, ABOVE, SIDE, AHEAD = 2.6, 0.8, 0.45, 9.0
PSI_END = 225.0
PSI_CAM = 179.0 + (PSI_END - 179.0) * s5(30.5, 35.0, T)                           # the frame's up: 46 of the bird's 106 degrees of roll
ideal_P = np.zeros((N, 3)); ideal_L = np.zeros((N, 3)); ideal_U = np.zeros((N, 3))
for i in range(N):
    fw = FW[i]
    dv = nrm(V[i]) if SPD[i] > 0.5 else fw
    Dc = np.array([math.sin(math.radians(PSI_CAM[i])), 0, math.cos(math.radians(PSI_CAM[i]))])
    cu = nrm(Dc - dv * np.dot(Dc, dv)); sd = nrm(np.cross(dv, cu))                 # the lens's side of the bird (takes part of its roll)
    ideal_P[i] = P[i] - dv * BACK + cu * ABOVE + sd * SIDE
    ideal_L[i] = P[i] + dv * AHEAD
    ideal_U[i] = cu


def spring(x, tau):
    y = np.zeros_like(x); v = np.zeros_like(x[0]); y[0] = x[0]; w = 1.0 / tau; dt = 1 / HZ
    for i in range(1, len(x)):
        a = w * w * (x[i] - y[i - 1]) - 2 * w * v
        v = v + a * dt; y[i] = y[i - 1] + v * dt
    return y


CP = spring(ideal_P - P, 0.10) + P
surge = spring(-A * 0.012, 0.08)
ns = np.linalg.norm(surge, axis=1, keepdims=True); surge = surge * np.minimum(1.0, 0.9 / np.maximum(ns, 1e-9))
CP = CP + surge
CL = spring(ideal_L - P, 0.14) + P
CU = spring(ideal_U, 0.12)
# the release: from 35.1 the lens lets go, brakes and hangs 4.6 m over the leaf, a little behind the bird, looking down (frame up = 285)
HOV_U = np.array([math.sin(math.radians(PSI_END)), 0, math.cos(math.radians(PSI_END))])
HOV_P = LEAF + np.array([0.0, 4.4, 0.0]) - HOV_U * 1.7
HOV_L = P - np.array([[0.0, 0.6, 0.0]])                                          # keep the bird held (a little above centre) while it flares
wr = s5(35.15, 35.95, T)[:, None]
CP = CP * (1 - wr) + HOV_P * wr; CL = CL * (1 - wr) + HOV_L * wr; CU = CU * (1 - wr) + HOV_U * wr
VF = V_DIVE + (V_LAND - V_DIVE) * s5(34.9, 35.8, T)

amp = (0.08 + 0.35 * np.clip(SPD / 120.0, 0, 1) ** 2) * sstep(30.15, 30.5, T) * (1 - sstep(33.4, 34.0, T))
SY_HOLD = -0.22                                                                 # the bird a little below centre in the landing close-up
CAM = []; BAS = []
for i in range(N):
    f = nrm(CL[i] - CP[i]); up = nrm(CU[i] - f * np.dot(CU[i], f))
    if wr[i, 0] > 0:                                                              # the release: hold the bird at screen height SY_HOLD
        d = nrm(P[i] - CP[i]); uu = nrm(CU[i] - d * np.dot(CU[i], d))
        th = math.atan(-SY_HOLD * math.tan(math.radians(VF[i] / 2)))
        fa = nrm(d * math.cos(th) + uu * math.sin(th))
        f = nrm(f * (1 - wr[i, 0]) + fa * wr[i, 0]); up = nrm(CU[i] - f * np.dot(CU[i], f))
    r = nrm(np.cross(up, -f))
    t = T[i]
    ay = math.radians(amp[i] * (0.55 * math.sin(2 * math.pi * 7.3 * t + 0.4) + 0.45 * math.sin(2 * math.pi * 11.7 * t + 1.9)))
    ap = math.radians(amp[i] * (0.55 * math.sin(2 * math.pi * 8.9 * t + 2.3) + 0.45 * math.sin(2 * math.pi * 13.1 * t + 0.7)))
    f = nrm(f + r * ay + up * ap); up = nrm(up - f * np.dot(up, f)); r = nrm(np.cross(up, -f))
    BAS.append((CP[i].copy(), r, up, f))
    CAM.append([*(CP[i] / M), *B.q_from_basis(r, up, f), float(VF[i]), 20])
CAM = np.array(CAM)
BIRD = np.array([[*(P[i] / M), *FW[i], *UP[i], SP[i], 1.0, 0.0] for i in range(N)])

# ------------------------------------------------------------------ 3. the top stretch: the rider lens until 36.0, then the pull-back to the old path by 39.0
TOP_T0, TOP_T1, BIRD_T1 = 34.2, 39.2, 36.0
F_of = lambda vf: 540.0 / math.tan(math.radians(vf / 2))                       # focal (px at 1080)


def old_cam_world(t):
    """the previz lens (world, m) at t as (pos, r, u, f)"""
    c = srow(t); r, u, f = B.basis_from_q(c[3:7]); return c[:3] * M, r, u, f


def blend_basis(b0, b1, w):
    f = nrm(b0[3] * (1 - w) + b1[3] * w); u = nrm(b0[2] * (1 - w) + b1[2] * w); u = nrm(u - f * np.dot(u, f)); r = nrm(np.cross(u, -f))
    return r, u, f


TOPC = []; TOPB = []
tt = np.arange(TOP_T0, TOP_T1 + 1e-9, 1 / HZ)
i36 = int(round((36.0 - T[0]) * HZ))
for t in tt:
    if t < 36.0 - 1e-9:
        i = int(round((t - T[0]) * HZ)); Pc, r, u, f = BAS[i]; F = F_of(VF[i])
    else:                                                                           # the pull-back: rise and turn from the landing close-up to the old path
        w = float(s5(36.0, TOP_T1, t))
        P0, r0, u0, f0 = BAS[i36]; P1, r1, u1, f1 = old_cam_world(t)
        Pc = P0 * (1 - w) + P1 * w
        # turn the frame's up through the short way (285 -> 152), keep it horizontal-ish while looking down
        a0 = math.atan2(u0[0], u0[2]); a1 = math.atan2(u1[0], u1[2]); da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        ang = a0 + da * w
        f = nrm(f0 * (1 - w) + f1 * w)
        uh = np.array([math.sin(ang), 0, math.cos(ang)]); u = nrm(uh - f * np.dot(uh, f)); r = nrm(np.cross(u, -f))
        F = F_of(V_LAND)
    TOPC.append([*w2c0(Pc), *w2c0d(f), *w2c0d(r), *w2c0d(u), F, *w2air(Pc), *w2aird(f), *w2aird(r), *w2aird(u)])
    if t < BIRD_T1 - 1e-9:
        i = int(round((t - T[0]) * HZ))
        X = nrm(np.cross(UP[i], FW[i])); Xa, Ua, Fa = w2aird(X), w2aird(UP[i]), w2aird(FW[i])
        TOPB.append([*w2air(P[i]), Xa[0], Ua[0], Fa[0], Xa[1], Ua[1], Fa[1], Xa[2], Ua[2], Fa[2], 0.39, float(SP[i])])

# sanity: at 39.0 the pull-back lands on the old top row (both frames)
_r39 = trow(TOP_T1); _c = np.array(TOPC[-1])
assert np.linalg.norm(_c[0:3] - _r39[0:3]) < 0.02 and np.linalg.norm(_c[13:16] - _r39[13:16]) < 0.02, (_c[0:3], _r39[0:3])


def project(i, X):
    Pc, r, u, f = BAS[i]; d = X - Pc; z = np.dot(d, f); tv = math.tan(math.radians(VF[i] / 2)); th = tv * 16 / 9
    return np.dot(d, r) / z / th, np.dot(d, u) / z / tv, z, th


def readout():
    print('  old   birdH  speed  dist   sx     sy   bird%W  roll  vfov  spread')
    for i in range(0, N, 12):
        sx, sy, z, th = project(i, P[i]); d = np.linalg.norm(P[i] - BAS[i][0])
        print(f'{T[i]:6.2f} {P[i][1]:6.1f} {SPD[i]:6.1f} {d:5.1f} {sx:+6.2f} {sy:+6.2f} {1.5 / max(z, 0.1) / (2 * th) * 100:6.1f} {ROLL[i]:6.1f} {VF[i]:5.1f}  {SP[i]:.2f}')


if __name__ == '__main__':
    readout()
    print('fit: R0', np.degrees(math.atan2(R0[1, 0], R0[0, 0])).round(3), 'O0', O0.round(4), 'R1', np.degrees(math.atan2(R1[1, 0], R1[0, 0])).round(3), 'O1', O1.round(4), 'H1', round(H1, 4))
    if len(sys.argv) > 1 and sys.argv[1] == 'check': sys.exit(0)
    OUT = dict(_='第 32 轮 m32 rider（m32_rider.py）：贴背跟坠', cam=[[round(float(v), 6) for v in r] for r in CAM],
               bird=[[round(float(v), 6) for v in r] for r in BIRD], top_pose=[29.0, 29.05], ease_t=[33.6, 34.6], xf_t=[34.45, 35.05],
               stand=dict(t=[36.0, 45.0], ref_t=45.0, crouch=[44.0, 44.6, 45.0], crouch_deg=-10.0, crouch_dy=-0.18),
               scud=[dict(t=30.98, z0=110.0, zb=75.0), dict(t=31.72, z0=110.0, zb=75.0)],
               top=dict(t0=TOP_T0, hz=HZ, cam_t1=TOP_T1, bird_t1=BIRD_T1,
                        cam=[[round(float(v), 6) for v in r] for r in TOPC], bird=[[round(float(v), 6) for v in r] for r in TOPB]))
    p = os.path.join(PUB, 'ch2final', 'cloud', 'm32_rider.json')
    json.dump(OUT, open(p, 'w', encoding='utf-8'), ensure_ascii=False); print('wrote', p, os.path.getsize(p))
