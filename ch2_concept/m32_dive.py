"""第 32 轮 · 30 s 出云俯冲的运动块面（建议 A + 落叶朝西）：旧章节时间 30.0–36.0 s 的镜头和鸟重新编排。

画法一点不动：只换 cloud.json 里的 cam / bird 两列行数据（60 Hz，格式照旧），另给 S7 的站立、S8 起跳前的下蹲一个朝向表。
第 7 步换成了 m32_rider.py（贴背跟坠，定稿）；这里只剩共用的函数，直接跑时产物写到 out25/tune/r32/m32_kept/m32.json（不进 public/）。

拍子（旧时间；animatic 新时间约 = 旧 − 1.1 s）：
  30.0–30.15 穿云（遮挡，m32 让它流动）
  30.15–30.8 冲出：鸟从镜头跟前（约 5 m，画面上半）往下掉远，掉进目标方向；镜头穿过近处的碎云
  30.8–31.6 看清目标：鸟和镜头差不多同速，在抖
  31.6–33.2 越掉越快：鸟比镜头快，往下甩开；镜头一路低头（−63° → −90°）、转约 27° 进 F7 的朝向，颠簸随速度加大
  33.2–34.3 镜头刹车；鸟接着扎，贴水拉起（J）
  34.3–35.6 贴水压翅掉头（发卡弯，绕在月亮那一侧）
  35.6–36.0 张翅刹住，落叶，朝西（285°，就是起跳方向）
用法：python m32_dive.py [check]   （check 只打印读数、出曲线图，不写 public/）
"""
import os, sys, json, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
PUB = os.path.join(ROOT, 'harness-rag-opening', 'public')
CL = json.load(open(os.path.join(PUB, 'ch2final', 'cloud', 'cloud.json'), encoding='utf-8'))
SC = json.load(open(os.path.join(PUB, 'ch2previz', 'scene.json'), encoding='utf-8'))
M = 0.39                                      # m per u
HZ = 60
T0C = CL['t0'] + CL['row_i0'] / CL['hz']      # 30.0
OLD_CAM = np.array(CL['cam'], float)
OLD_BIRD = np.array(CL['bird'], float)
N = len(OLD_CAM)                              # 379 rows: 30.0 .. 36.3
T = T0C + np.arange(N) / HZ
VFOV = 39.8
ASPECT = 16 / 9
TANV = math.tan(math.radians(VFOV / 2)); TANH = TANV * ASPECT


def nrm(v):
    v = np.asarray(v, float); return v / np.linalg.norm(v, axis=-1, keepdims=True)


def sstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def s5(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t ** 3 * (10 - 15 * t + 6 * t * t)


def basis_from_q(q):
    x, y, z, w = q
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    return R[:, 0], R[:, 1], -R[:, 2]          # right, up, forward (as cloudframe.qBasis)


def q_from_basis(r, u, f):
    R = np.stack([r, u, -f], 1)
    tr = R[0, 0] + R[1, 1] + R[2, 2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2; w = 0.25 * s
        x = (R[2, 1] - R[1, 2]) / s; y = (R[0, 2] - R[2, 0]) / s; z = (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2; w = (R[2, 1] - R[1, 2]) / s
        x = 0.25 * s; y = (R[0, 1] + R[1, 0]) / s; z = (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2; w = (R[0, 2] - R[2, 0]) / s
        x = (R[0, 1] + R[1, 0]) / s; y = 0.25 * s; z = (R[1, 2] + R[2, 1]) / s
    else:
        s = math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2; w = (R[1, 0] - R[0, 1]) / s
        x = (R[0, 2] + R[2, 0]) / s; y = (R[1, 2] + R[2, 1]) / s; z = 0.25 * s
    q = np.array([x, y, z, w]); return q / np.linalg.norm(q)


def cam_basis(yaw, pitch, roll=0.0):
    """yaw = azimuth atan2(x, z) of the forward (or of the up vector when looking straight down), pitch < 0 looks down"""
    ps, th = math.radians(yaw), math.radians(pitch)
    f = np.array([math.cos(th) * math.sin(ps), math.sin(th), math.cos(th) * math.cos(ps)])
    u = np.array([-math.sin(th) * math.sin(ps), math.cos(th), -math.sin(th) * math.cos(ps)])
    r = np.cross(u, -f)
    if roll:
        c, s = math.cos(math.radians(roll)), math.sin(math.radians(roll))
        r, u = r * c + u * s, -r * s + u * c
    return nrm(r), nrm(u), nrm(f)


# ------------------------------------------------------------------ 0. sanity: the quaternion convention round-trips on the old rows
for i in (0, 120, 266, 360):
    r, u, f = basis_from_q(OLD_CAM[i, 3:7]); q2 = q_from_basis(r, u, f)
    r2, u2, f2 = basis_from_q(q2)
    assert np.allclose([r, u, f], [r2, u2, f2], atol=1e-6), 'quaternion convention'

# ------------------------------------------------------------------ 1. the camera: the old dive line, re-timed; new pitch / yaw / buffet
P_old = OLD_CAM[:, :3] * M
seg = np.linalg.norm(np.diff(P_old, axis=0), axis=1); S_old = np.concatenate([[0], np.cumsum(seg)])
i36 = int(round((36.0 - T0C) * HZ)); L36 = S_old[i36]


def path_at(s):
    s = np.clip(s, 0, S_old[-1]); return np.stack([np.interp(s, S_old, P_old[:, k]) for k in range(3)], -1)


# the camera's height (m) by knots: most of the drop before 33.35 (the rush), the brake, a slow settle onto the old 36.0 pose (20.07 m)
H_T = [30.0, 30.8, 31.6, 32.4, 33.0, 33.3, 33.6, 34.0, 34.5, 35.2, 36.0, 36.3]
H_H = [353.06, 313.0, 257.0, 175.0, 101.0, 68.0, 47.0, 35.0, 28.0, 25.0, 20.07, 19.54]


def pchip(xk, yk, x):
    xk = np.asarray(xk, float); yk = np.asarray(yk, float); x = np.asarray(x, float)
    h = np.diff(xk); d = np.diff(yk) / h; m = np.zeros_like(yk)
    for k in range(1, len(xk) - 1):
        if d[k - 1] * d[k] > 0:
            w1, w2 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]; m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])
    m[0], m[-1] = d[0], d[-1]
    i = np.clip(np.searchsorted(xk, x) - 1, 0, len(xk) - 2); t = (x - xk[i]) / h[i]
    h00, h10, h01, h11 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t, -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
    return h00 * yk[i] + h10 * h[i] * m[i] + h01 * yk[i + 1] + h11 * h[i] * m[i + 1]


H_cam = pchip(H_T, H_H, T)
_ho = P_old[::-1, 1]
P_cam = np.stack([np.interp(H_cam, _ho, P_old[::-1, k]) for k in range(3)], -1)      # the old dive line, at the new heights
v_cam = np.linalg.norm(np.gradient(P_cam, 1 / HZ, axis=0), axis=1)

pitch = -63.0 - 27.0 * s5(30.15, 33.8, T)
yaw = 179.06 - 27.05 * s5(31.0, 34.4, T)
spd = np.clip(v_cam / 120.0, 0, 1)
amp = (0.10 + 0.30 * spd ** 2) * (sstep(30.2, 30.6, T) * (1 - sstep(33.6, 34.2, T)))   # degrees
bf_y = amp * (0.55 * np.sin(2 * math.pi * 7.3 * T + 0.4) + 0.45 * np.sin(2 * math.pi * 11.7 * T + 1.9))
bf_p = amp * (0.55 * np.sin(2 * math.pi * 8.9 * T + 2.3) + 0.45 * np.sin(2 * math.pi * 13.1 * T + 0.7))
bf_r = amp * 0.8 * (0.6 * np.sin(2 * math.pi * 6.1 * T + 1.1) + 0.4 * np.sin(2 * math.pi * 10.3 * T + 2.9))
SMOOTH = [cam_basis(yaw[i], pitch[i]) for i in range(N)]                       # the un-buffeted lens (the bird is placed off this)
CAM = []
for i in range(N):
    if T[i] >= 36.0 - 1e-9:                                                       # from 36.0 the old rows exactly (the top-down stretch)
        CAM.append(list(OLD_CAM[i])); continue
    r, u, f = cam_basis(yaw[i] + bf_y[i], pitch[i] + bf_p[i], bf_r[i])
    CAM.append([*(P_cam[i] / M), *q_from_basis(r, u, f), VFOV, 28])
CAM = np.array(CAM)

# ------------------------------------------------------------------ 2. the bird
def cam_frame(i):
    r, u, f = basis_from_q(CAM[i, 3:7]); return CAM[i, :3] * M, r, u, f


def screen_dir(i, sx, sy):
    """unit world direction through normalised screen point (sx right, sy up) of the un-buffeted lens at row i"""
    r, u, f = SMOOTH[i]; return P_cam[i], nrm(f + sx * TANH * r + sy * TANV * u)


# 2a. camera-relative part (30.0 .. 32.9): screen point and distance
BK_T = [30.00, 30.15, 30.45, 30.80, 31.20, 31.60, 32.10, 32.60, 32.90]
BK_X = [-0.06, -0.08, -0.14, -0.20, -0.24, -0.27, -0.30, -0.32, -0.33]
BK_Y = [0.50, 0.46, 0.18, -0.16, -0.24, -0.31, -0.40, -0.46, -0.47]
BK_D = [4.6, 4.8, 7.0, 10.6, 11.2, 12.0, 16.0, 25.0, 34.0]
PB_rel = np.zeros((N, 3))
for i in range(N):
    t = T[i]
    if t <= BK_T[-1]:
        sx, sy, d = (float(pchip(BK_T, BK_X, t)), float(pchip(BK_T, BK_Y, t)), float(pchip(BK_T, BK_D, t)))
        P, dv = screen_dir(i, sx, sy); PB_rel[i] = P + dv * d

# 2b. world part (32.9 .. 36.0): the J pull-out, the hairpin round the moon side, the final approach into the leaf
E_UP = np.array([math.sin(math.radians(152.0)), 0, math.cos(math.radians(152.0))])     # F7's screen up (the moon side)
E_RT = np.array([math.sin(math.radians(62.0)), 0, math.cos(math.radians(62.0))])       # F7's screen right
W = lambda sx, sy, y: sx * E_RT + sy * E_UP + np.array([0, y, 0])
LAUNCH = SC['bird'][int(round((45.0 - SC['t0']) * SC['fps_samples']))]
FW_L = nrm(np.array(LAUNCH[3:6])); FW_L[1] = 0; FW_L = nrm(FW_L)                       # 285.1 deg, level
LEAF = np.array([0.0, 1.2, 0.0])                                                     # where the bird stands (m)
# key states (time, position, velocity) -- the hairpin in F7 screen metres (sx right, sy up)
i29 = int(round((32.9 - T0C) * HZ))
p0 = PB_rel[i29]; v0 = (PB_rel[i29] - PB_rel[i29 - 2]) * HZ / 2
KS = [
    (32.90, p0, v0),
    (33.75, W(-3.0, -5.2, 4.0), 30.0 * nrm(W(0.62, 0.78, -0.16))),          # bottom of the J: low over the water, heading up-right past the leaf
    (34.25, W(2.6, 0.2, 3.0), 23.0 * nrm(W(0.74, 0.67, -0.03))),
    (34.70, W(5.3, 3.4, 2.8), 16.5 * nrm(W(-0.05, 1.0, 0.0))),               # the turn, banked, round the moon side
    (35.14, W(2.4, 5.5, 2.5), 12.5 * nrm(W(-0.80, -0.60, -0.05))),           # out of the hairpin, heading down-left at the leaf
    (35.62, LEAF + FW_L * -2.4 + np.array([0, 0.5, 0]), 6.2 * nrm(FW_L + np.array([0, -0.12, 0]))),
    (36.00, LEAF, np.zeros(3)),
]


def hermite(p0, v0, p1, v1, t0, t1, t):
    h = t1 - t0; u = (t - t0) / h
    h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
    return h00 * p0 + h10 * h * v0 + h01 * p1 + h11 * h * v1


PB = PB_rel.copy()
for i in range(N):
    t = T[i]
    if t >= KS[0][0]:
        if t >= KS[-1][0]:
            PB[i] = LEAF; continue
        k = max(j for j in range(len(KS) - 1) if KS[j][0] <= t)
        (ta, pa, va), (tb, pb, vb) = KS[k], KS[k + 1]
        PB[i] = hermite(pa, va, pb, vb, ta, tb, t)

# the camera's sideways bend over the leaf (33.2-33.6) would leave the bird behind, off the bottom of the frame:
# from 32.9 the bird takes on the camera's horizontal deviation from its straight continuation, fading out by the bottom of the J
i0 = int(round((KS[0][0] - T0C) * HZ)); vxz0 = (P_cam[i0 + 1] - P_cam[i0 - 1]) * HZ / 2; vxz0[1] = 0
for i in range(N):
    t = T[i]
    if KS[0][0] < t < KS[1][0]:
        dev = P_cam[i] - P_cam[i0] - vxz0 * (t - KS[0][0]); dev[1] = 0
        PB[i] = PB[i] + dev * (1 - s5(KS[0][0], KS[1][0], t))

# velocity, acceleration
VB = np.gradient(PB, 1 / HZ, axis=0); AB = np.gradient(VB, 1 / HZ, axis=0)
SPD = np.linalg.norm(VB, axis=1)

# 2c. orientation: forward = the velocity direction (no cheat; the renderer's top pose shows the silhouette until the pull-out),
# banked into the turns, flutter growing with speed; then level on the leaf facing the launch
G = np.array([0, -9.81, 0])
FWD = np.zeros((N, 3)); UPV = np.zeros((N, 3)); SPREAD = np.zeros(N)
fw_s = nrm(VB + 1e-6)
for i in range(N):
    t = T[i]
    if t < 35.8 and SPD[i] > 0.5:
        fw = fw_s[i]
    else:
        fw = FW_L
    # bank: lean the up vector toward the centripetal acceleration (lateral part of a - g)
    lat = AB[i] - G; lat = lat - fw * np.dot(lat, fw)
    up0 = np.array([0, 1.0, 0]) - fw * fw[1]
    if np.linalg.norm(up0) < 1e-3: up0 = -cam_frame(i)[3]
    up0 = nrm(up0)
    bank_w = sstep(33.5, 33.8, t) * (1 - sstep(35.55, 35.9, t))
    up = nrm(up0 * (1 - 0.85 * bank_w) + nrm(lat + 1e-9) * 0.85 * bank_w) if np.linalg.norm(lat) > 1 else up0
    up = nrm(up - fw * np.dot(up, fw))
    # flutter: small yaw / roll wobble, bigger with speed, gone in the flare
    fl = (0.6 + 1.6 * min(SPD[i] / 110.0, 1.0)) * (1 - sstep(35.5, 35.8, t))
    a1 = math.radians(fl * math.sin(2 * math.pi * 9.3 * t + 0.6)); a2 = math.radians(0.8 * fl * math.sin(2 * math.pi * 12.7 * t + 2.0))
    side = nrm(np.cross(fw, up))
    fw = nrm(fw + side * a1); up = nrm(up + side * a2); up = nrm(up - fw * np.dot(up, fw))
    if t >= 35.8:
        up = nrm(np.array([0, 1.0, 0]) * sstep(35.8, 36.0, t) + up * (1 - sstep(35.8, 36.0, t))); up = nrm(up - fw * np.dot(up, fw))
    FWD[i] = fw; UPV[i] = up
    # wings: tight dart in the dive (trembling), half open through the pull-out and the turn, the flare, folding on the leaf
    sp = 0.16 + 0.025 * math.sin(2 * math.pi * 13.0 * t + 0.3) * (1 - sstep(33.4, 33.7, t))
    sp = sp + (0.52 - sp) * sstep(33.35, 33.75, t)
    sp = sp + (1.0 - sp) * sstep(35.55, 35.95, t)
    SPREAD[i] = sp

BIRD = np.array([[*(PB[i] / M), *FWD[i], *UPV[i], SPREAD[i], 1.0, 0.0] for i in range(N)])

# ------------------------------------------------------------------ 3. read-outs (what the lens sees)
def project(i, P):
    C, r, u, f = cam_frame(i); d = P - C; z = np.dot(d, f)
    return np.dot(d, r) / z / TANH, np.dot(d, u) / z / TANV, z


def readout():
    rows = []
    for i in range(0, N, 6):
        t = T[i]; sx, sy, z = project(i, PB[i]); C, r, u, f = cam_frame(i)
        h = C[1]; vz = -(CAM[min(i + 1, N - 1), 1] - CAM[max(i - 1, 0), 1]) * M * HZ / (min(i + 1, N - 1) - max(i - 1, 0))
        g = np.linalg.norm(AB[i] - G) / 9.81
        width = 1.5 / max(z, 1e-3) / (2 * TANH) * 100
        pit = math.degrees(math.asin(np.clip(f[1], -1, 1)))
        rows.append((t, h, v_cam[i], pit, sx, sy, z, width, SPD[i], PB[i][1], g, SPREAD[i]))
    print('  old   camH  camV  pitch |  bird sx    sy   dist  %W   speed  birdH   g   spread')
    for (t, h, v, p, sx, sy, z, w, s, bh, g, spr) in rows:
        print(f'{t:6.2f} {h:6.1f} {v:5.1f} {p:6.1f} | {sx:+6.2f} {sy:+6.2f} {z:6.1f} {w:5.1f} {s:6.1f} {bh:6.1f} {g:5.1f}  {spr:.2f}')


def plots():
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    out = os.path.join(HERE, 'out25', 'tune', 'r32', 'diag30', 'm32_curves.png')
    fig, ax = plt.subplots(2, 2, figsize=(14, 9), dpi=90)
    sx_ = []; sy_ = []; z_ = []
    for i in range(N):
        a, b, z = project(i, PB[i]); sx_.append(a); sy_.append(b); z_.append(z)
    ax[0, 0].plot(T, sx_, label='bird sx'); ax[0, 0].plot(T, sy_, label='bird sy'); ax[0, 0].axhline(1, c='k', lw=.5); ax[0, 0].axhline(-1, c='k', lw=.5); ax[0, 0].legend(); ax[0, 0].set_title('bird on screen (ndc)')
    ax[0, 1].plot(T, CAM[:, 1] * M, label='cam h'); ax[0, 1].plot(T, PB[:, 1], label='bird h'); ax[0, 1].set_yscale('log'); ax[0, 1].legend(); ax[0, 1].set_title('heights (m)')
    ax[1, 0].plot(T, SPD, label='bird speed'); ax[1, 0].plot(T, v_cam, label='cam speed'); ax[1, 0].plot(T, np.linalg.norm(AB - G, axis=1) / 9.81 * 5, label='bird g x5'); ax[1, 0].legend(); ax[1, 0].set_title('speed m/s')
    xs = [np.dot(p, E_RT) for p in PB]; ys = [np.dot(p, E_UP) for p in PB]
    m = T >= 32.6
    ax[1, 1].plot(np.array(xs)[m], np.array(ys)[m]); ax[1, 1].plot([0], [0], 'go'); ax[1, 1].set_aspect('equal'); ax[1, 1].set_title('bird path, F7 screen metres (from 32.6)')
    ax[1, 1].set_xlim(-14, 14); ax[1, 1].set_ylim(-12, 12)
    fig.tight_layout(); fig.savefig(out); print(out)


if __name__ == '__main__':
    readout()
    if len(sys.argv) > 1 and sys.argv[1] == 'check':
        plots(); sys.exit(0)
    # the stand (S7) and the crouch before the press (S8), in the top / pond rows' local frame: the launch pose at 45.0 held from 36.0,
    # a crouch 44.0-44.6 (head down 10 deg, 0.18 local units lower), springing back into the press 44.6-45.0
    OUT = dict(
        _='第 32 轮 m32（m32_dive.py）：出云俯冲 30.0–36.0 s 的 cam / bird 行（格式同 cloud.json），站立朝西和下蹲（top / pond 的 bird 行）',
        cam=[[round(float(v), 6) for v in r] for r in CAM], bird=[[round(float(v), 6) for v in r] for r in BIRD],
        top_pose=[33.8, 34.2], ease_t=[34.3, 35.6],
        stand=dict(t=[36.0, 45.0], ref_t=45.0, crouch=[44.0, 44.6, 45.0], crouch_deg=-10.0, crouch_dy=-0.18),
        scud=[dict(t=30.98, z0=110.0, zb=75.0), dict(t=31.72, z0=110.0, zb=75.0)],
    )
    p = os.path.join(HERE, 'out25', 'tune', 'r32', 'm32_kept', 'm32.json')        # superseded by m32_rider.py (第 32 轮第 7 步); kept for reference
    json.dump(OUT, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
    print('wrote', p, os.path.getsize(p))
