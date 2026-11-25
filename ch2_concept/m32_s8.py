"""第 32 轮第 11 步 · S8 掠月的力量（块面）：在空中那张逐帧表（public/ch2final/pond/rows.bin.gz，旧时间 1920 Hz）上改四样，
鸟的位置（m8 的弧）不动，所以金色轨迹、掉的字、入水点都还对得上。

  1. 起跳：压弯时鸟低头蓄力（喙从水平压到 −12°，原来是往上翘到 25°，读成「站起来」）；回弹那一下 4 帧里喙甩到起跳线（72°），
     翅膀 2 帧张开、高举，再 5 帧往下猛扇（flap +1.2 → −0.6），然后收成一支箭（spread 0.3）往上冲，快到月亮时再张开（原来的 0.9）
  2. 镜头慢半拍：回弹开始的那一刻镜头停住 0.12 s（旧时间；朝向停在那一刻），鸟自己的速度把它带上画面，镜头再 0.3 s 追上原来的构图
  3. 推拉变焦：起跳后镜头照旧后撤（9.3 → 15.5 m），焦距同时从 28 mm 推到 50 / 70 mm（两档），鸟大小差不多不变、月亮在它身后胀大；
     鸟在画面上的位置照原来的构图（只换焦距、重新对准）；过了月亮 0.45 s 里拉回 28 mm，接原来的广角俯冲（到 F8w 的 90°）
  4. 俯冲：出月亮时翅膀 0.17 s 收成箭形（原来 0.45 s 慢慢收）
另外导出起跳时从叶面甩起来的水珠（每颗是一个小亮点，TS 里按抛物线画）和入水的闪光、放大的水花参数（s8f.json）。

用法：python m32_s8.py   -> public/ch2final/pond/rows_s8f50.bin.gz、rows_s8f70.bin.gz、s8f.json（时间表要先是第 11 步那份）
"""
import os, sys, json, gzip, math
import importlib.util
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
HO = os.path.join(HERE, '..', 'harness-rag-opening')
PUB = os.path.join(HO, 'public', 'ch2final', 'pond')
P = json.load(open(os.path.join(PUB, 'pond.json'), encoding='utf-8'))
ROWS0 = np.frombuffer(gzip.decompress(open(os.path.join(PUB, 'rows.bin.gz'), 'rb').read()), dtype=np.float32).reshape(-1, P['row_w']).astype(np.float64)
HZ, I0, YS = P['row_hz'], P['row_i0'], P['YS']
T = (I0 + np.arange(len(ROWS0))) / HZ                       # old chapter time of each row

_s = importlib.util.spec_from_file_location('pc', os.path.join(HERE, 's8_retime.py'))
TMJ = json.load(open(os.path.join(HO, 'src', 'ch2r32', 'timemap.json'), encoding='utf-8'))


def _pchip(ts, ys):
    ts, ys = np.asarray(ts, float), np.asarray(ys, float); n = len(ts); h = np.diff(ts); d = np.diff(ys) / h; m = np.zeros(n)
    for k in range(1, n - 1):
        if d[k - 1] * d[k] > 0:
            w1, w2 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]; m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])
    m[0], m[-1] = d[0], d[-1]

    def f(t):
        t = np.clip(np.asarray(t, float), ts[0], ts[-1]); k = np.clip(np.searchsorted(ts, t, side='right') - 1, 0, n - 2)
        u = (t - ts[k]) / h[k]
        return (2 * u**3 - 3 * u**2 + 1) * ys[k] + (u**3 - 2 * u**2 + u) * h[k] * m[k] + (-2 * u**3 + 3 * u**2) * ys[k + 1] + (u**3 - u**2) * h[k] * m[k + 1]
    return f


_old = _pchip([k[0] for k in TMJ['knots']], [k[1] for k in TMJ['knots']])
_gn = np.linspace(38.0, 47.0, 90001); _go = _old(_gn)
new_of = lambda o: np.interp(o, _go, _gn)                  # old chapter time -> animatic time (the step-11 map)


def s5(a, b, x):
    u = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return u ** 3 * (10 - 15 * u + 6 * u * u)


# ---------------------------------------------------------------- beats (old chapter time)
T_DUCK0, T_DUCK1 = 45.00, 45.50                   # the leaf bends: the bird ducks its beak (-12 deg) instead of tipping it up
DUCK = -12.0
T_SNAP0, T_SNAP1 = 45.556, 45.620                 # the leaf snaps back: the beak swings to the launch line
P_LAUNCH = 72.0
T_VEL, T_BACK0, T_BACK1 = 45.75, 46.00, 46.30     # then along the flight path, back to the export's pose by 46.3
W_OPEN, W_UP, W_DOWN, W_FOLD = (45.556, 45.585), (45.556, 45.585), (45.585, 45.660), (45.660, 45.800)
SPREAD_DART, W_REOPEN = 0.30, (46.25, 46.56)
FLAP_UP, FLAP_DOWN = 1.2, -0.6
D_FOLD = (47.75, 47.92)                           # out of the moon: the wings fold into the arrowhead (0.35) in 0.17 s
LAG_T0, LAG_D, LAG_C = 45.556, 0.12, 0.30         # the lens is late on the snap: its aim stalls 0.12 s (old) while the bird's own speed carries
                                                  # it up the frame, then catches up over 0.30 s (aim = the export's aim LAG_D late, easing back)
Z_IN, Z_OUT = (45.75, 46.56), (47.72, 48.20)      # the dolly zoom: in over the rise, out after the moon (into the old widening)
F28 = 1080 / 2 / math.tan(math.radians(39.8 / 2))
F_MM = lambda mm: 1080 / 2 / (20.25 / 2 / mm)     # previz sensor 36 x 20.25 mm
REAIM = (45.50, 48.25)


def lag_d(t):
    """how late (old s) the lens aims at old time t"""
    x = t - LAG_T0
    if x <= 0: return 0.0
    if x < LAG_D: return x
    return LAG_D * (1 - float(s5(LAG_T0 + LAG_D, LAG_T0 + LAG_D + LAG_C, t)))


def basis(f):
    f = f / np.linalg.norm(f); r = np.cross(f, [0.0, 1.0, 0.0]); r /= np.linalg.norm(r); u = np.cross(r, f); return f, r, u


def proj(O, f, r, u, F, B):
    d = B - O; z = d @ f; return np.array([960 + F * (d @ r) / z, 540 - F * (d @ u) / z])


def aim(O, F, B, target, f0):
    """yaw / pitch so that B lands on target (px) with focal F (no roll, as m8)"""
    yaw, pit = math.atan2(f0[0], f0[2]), math.asin(np.clip(f0[1], -1, 1))
    fv = lambda y_, p_: np.array([math.cos(p_) * math.sin(y_), math.sin(p_), math.cos(p_) * math.cos(y_)])
    for _ in range(12):
        q = proj(O, *basis(fv(yaw, pit)), F, B) - target
        if np.abs(q).max() < 1e-3: break
        h = 1e-5
        J = np.stack([(proj(O, *basis(fv(yaw + h, pit)), F, B) - proj(O, *basis(fv(yaw, pit)), F, B)) / h,
                      (proj(O, *basis(fv(yaw, pit + h)), F, B) - proj(O, *basis(fv(yaw, pit)), F, B)) / h], 1)
        dy, dp = np.linalg.solve(J, q); yaw -= dy; pit -= dp
    return basis(fv(yaw, pit))


def build(mm):
    R = ROWS0.copy(); FT = F_MM(mm)
    B = R[:, 19:22]
    vel = np.gradient(B, T, axis=0)                     # the bird's velocity (story m per old s)
    pv = np.degrees(np.arcsin(np.clip(vel[:, 1] / np.maximum(np.linalg.norm(vel, axis=1), 1e-6), -1, 1)))
    i45 = int(np.argmin(np.abs(T - T_DUCK0)))
    for i, t in enumerate(T):
        if t < T_DUCK0 - 1e-9 or t > 49.5: continue
        r = R[i]; Rm = r[22:31].reshape(3, 3); X, U, Fb = Rm[:, 0], Rm[:, 1], Rm[:, 2]
        p0 = math.degrees(math.asin(np.clip(Fb[1], -1, 1)))
        # 1. the beak's pitch
        p = None
        if t < T_DUCK1: pr = math.degrees(math.asin(np.clip(ROWS0[i45, 22:31].reshape(3, 3)[1, 2], -1, 1))); p = pr + (DUCK - pr) * float(s5(T_DUCK0, T_DUCK1, t))
        elif t < T_SNAP0: p = DUCK
        elif t < T_SNAP1: p = DUCK + (P_LAUNCH - DUCK) * float(s5(T_SNAP0, T_SNAP1, t))
        elif t < T_VEL: p = P_LAUNCH + (pv[i] - P_LAUNCH) * float(s5(T_SNAP1, T_VEL, t))
        elif t < T_BACK1: p = pv[i] + (p0 - pv[i]) * float(s5(T_BACK0, T_BACK1, t))
        if p is not None:
            a = math.radians(p - p0); ca, sa = math.cos(a), math.sin(a)
            Fn, Un = Fb * ca + U * sa, U * ca - Fb * sa
            r[22:31] = np.stack([X, Un, Fn], 1).reshape(-1)
        # 2. the wings
        sp0, fl0 = r[32], r[33]; sp, fl = sp0, fl0
        if W_OPEN[0] <= t < W_REOPEN[1]:
            sp = float(s5(*W_OPEN, t)) * (1 - float(s5(*W_FOLD, t))) + SPREAD_DART * float(s5(*W_FOLD, t))
            if t >= W_REOPEN[0]: sp = SPREAD_DART + (sp0 - SPREAD_DART) * float(s5(*W_REOPEN, t))
            fl = FLAP_UP * float(s5(*W_UP, t)) + (FLAP_DOWN - FLAP_UP) * float(s5(*W_DOWN, t)) - FLAP_DOWN * float(s5(*W_FOLD, t))
            if t >= W_REOPEN[0]: fl = fl0 * float(s5(*W_REOPEN, t))
        if D_FOLD[0] <= t <= 49.0:
            sp = min(sp0, 1.0 - (1.0 - 0.35) * float(s5(*D_FOLD, t)))
        r[32], r[33] = sp, fl
        # 3. the lens: the dolly zoom
        F0 = r[12]
        if Z_IN[0] <= t < Z_OUT[1]:
            win = float(s5(*Z_IN, t)); wout = float(s5(*Z_OUT, t))
            r[12] = (F0 + (FT - F0) * win) * (1 - wout) + F0 * wout
        # 4. re-aim: the bird where the export framed it (+ the late lens on the snap)
        if REAIM[0] <= t <= REAIM[1]:
            O, f0 = r[0:3], r[3:6]
            d = lag_d(t); fd = ROWS0[int(round((t - d) * HZ)) - I0, 3:6] if d > 0 else f0      # the export's aim, d late
            tgt = proj(O, *basis(fd), F0, B[i])
            f1, r1, u1 = aim(O, r[12], B[i], tgt, f0)
            r[3:6], r[6:9], r[9:12] = f1, r1, u1
    return R


def leaf_drops(n=72, seed=811):
    """water flung off 玄奘's leaf as it snaps back: (t0, x, y, z, vx, vy, vz, radius m, amp, gold) in the uw frame"""
    g = np.random.default_rng(seed); out = []
    Rl = P['xs']['R']
    for j in range(n):
        t0 = 45.556 + 0.075 * g.random() ** 1.5
        i = int(round(t0 * HZ)) - I0; r = ROWS0[i]; c, nrm = r[13:16], r[16:19] / np.linalg.norm(r[16:19])
        e1 = np.cross(nrm, [0.0, 0.0, 1.0]); e1 /= np.linalg.norm(e1); e2 = np.cross(nrm, e1)
        ang = 2 * math.pi * g.random(); rad = Rl * (0.35 + 0.6 * math.sqrt(g.random()))
        p0 = c + rad * (math.cos(ang) * e1 + math.sin(ang) * e2) + 0.02 * nrm
        # the leaf's own snap velocity (its centre's, from the rows) + a spray along its normal and outwards
        vc = (ROWS0[i + 8, 13:16] - ROWS0[i - 8, 13:16]) / (16 / HZ)
        v = 0.55 * vc + nrm * (1.6 + 2.6 * g.random()) + (math.cos(ang) * e1 + math.sin(ang) * e2) * (0.5 + 1.4 * g.random())
        out.append([t0, *p0, *v, 0.003 + 0.006 * g.random() ** 2, 0.55 + 0.45 * g.random(), 1.0 if g.random() < 0.15 else 0.0])
    return out


if __name__ == '__main__':
    J = dict(_='第 32 轮第 11 步（ch2_concept/m32_s8.py）：S8 掠月的力量。rows_s8f{50,70}：空中那张逐帧表（同 rows.bin.gz），'
                '45.0–49.5 s 改了鸟的姿态、翅膀、镜头的焦距和朝向；drops：起跳时叶面甩起来的水珠；flash / boost：入水的闪光、放大的水花',
             T0=float(T[0]), row_hz=HZ, row_i0=I0, variants={}, drops=leaf_drops(), G=9.8, YS=YS,
             flash=dict(t0=49.488, core=4.0, core_tau=0.035, halo=0.7, halo_tau=0.07),
             boost=dict(wall=3.0, jets=3.5, drops_v=2.0, drops_h=1.4, drop_r=1.6, ring=1.3, crown_r=1.5, tau_max=1.8, amp=1.5))
    MOON = np.array(P['consts']['MOON_AIR'], float)
    for mm in (50, 70):
        R = build(mm); name = f'rows_s8f{mm}.bin.gz'
        open(os.path.join(PUB, name), 'wb').write(gzip.compress(R.astype('<f4').tobytes(), 6))
        J['variants'][str(mm)] = name
        print(f'--- {mm} mm -> {name}')
        print('   old     new     bird px        bird w%   moon px          moon h%   F')
        for o in (45.5, 45.56, 45.6, 45.62, 45.65, 45.7, 45.8, 46.0, 46.3, 46.56, 47.0, 47.3, 47.7, 47.9, 48.2, 48.6, 49.0, 49.4):
            i = int(round(o * HZ)) - I0; r = R[i]; O, f, rr, u, F = r[0:3], r[3:6], r[6:9], r[9:12], r[12]
            b = proj(O, f, rr, u, F, r[19:22]); d = np.linalg.norm(r[19:22] - O)
            mz = MOON @ f; m = np.array([960 + F * (MOON @ rr) / mz, 540 - F * (MOON @ u) / mz])
            print(f'  {o:6.3f} {float(new_of(o)):6.3f}  ({b[0]:6.0f},{b[1]:6.0f})  {100 * 1.5 * F / d / 1920:6.1f}   ({m[0]:6.0f},{m[1]:6.0f})  {100 * 2 * F * math.tan(math.radians(1.95)) / 1080:6.1f}   {F:5.0f}')
    json.dump(J, open(os.path.join(PUB, 's8f.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('wrote', os.path.join(PUB, 's8f.json'))
