"""第 32 轮 · S8（掠月）只改时间：把时间表里 S8 那一段换成「变速」——起跳、上升、俯冲按真实速度（压弯快一点、俯冲略快），
只在鸟过月亮那一段慢到 0.3×（进 8 帧、出 6 帧），鸟嘴碰水那一下几乎停 3 帧；后面所有的时间（镜头表、字幕、深度计）跟着往前挪整数帧。

实际播放速度 = 时间表的快慢（旧屏幕时间 ÷ 新时间）× m8 自己的慢放（故事时间 ÷ 旧屏幕时间，SLO 0.2，46.05–48.20 s）。
这里先定「实际播放速度」怎么走（按旧时间里的事件定位），再反过来解出时间表；S8 里每帧一个节点（PCHIP 过节点，等于逐帧给定）。
声音脚本要求时间表严格递增，所以「停 3 帧」不是真停，是那 3 帧只走约 0.003 s 的旧时间。

S8 以外一帧都不变：PCHIP 在一个节点上的斜率由它两边的两段决定，所以 S8 两头的节点（41.0 s、S8 结尾）斜率要和原来一模一样——
第一帧的快慢、入水停顿的长短是解出来的（第一帧约 1×，停顿约 3 帧）；S8 之后的节点平移整数帧（帧对齐的时间写成 帧号/60，
和播放时 frame / fps 算出来的是同一个浮点数，镜头、字幕的边界落在同一帧上）。

用法：python s8_retime.py [check]   （check 只打印，不写）
写 harness-rag-opening/src/ch2r32/timemap.json；改之前那份存到 ch2_concept/out25/tune/r32/s8/timemap_pre_s8.json（只存一次）。
"""
import os, sys, json, shutil
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TM = os.path.join(HERE, '..', 'harness-rag-opening', 'src', 'ch2r32', 'timemap.json')
KEEP = os.path.join(HERE, 'out25', 'tune', 'r32', 's8', 'timemap_pre_s8.json')
if not os.path.exists(KEEP):
    shutil.copy(TM, KEEP)
MAP0 = json.load(open(KEEP, encoding='utf-8'))                    # always rebuild from the map as it was before this step
FPS = 60


def slope_mid(h0, d0, h1, d1):
    """PCHIP slope at an inner knot from the interval and secant on its left (h0, d0) and on its right (h1, d1)"""
    w1, w2 = 2 * h1 + h0, h1 + 2 * h0
    return (w1 + w2) / (w1 / d0 + w2 / d1)


def pchip_m(ts, ys):
    """knot slopes of the monotone cubic in scripts/sfx_ch2_r32.py / src/ch2camp/model.ts"""
    ts, ys = np.asarray(ts, float), np.asarray(ys, float); n = len(ts); h = np.diff(ts); d = np.diff(ys) / h; m = np.zeros(n)
    for k in range(1, n - 1):
        if d[k - 1] * d[k] <= 0: continue
        m[k] = slope_mid(h[k - 1], d[k - 1], h[k], d[k])

    def end(h0, h1, d0, d1):
        e = ((2 * h0 + h1) * d0 - h0 * d1) / (h0 + h1)
        if np.sign(e) != np.sign(d0): e = 0.0
        elif np.sign(d0) != np.sign(d1) and abs(e) > abs(3 * d0): e = 3 * d0
        return e
    m[0] = end(h[0], h[1], d[0], d[1]); m[-1] = end(h[-1], h[-2], d[-1], d[-2])
    return h, m


def pchip_fn(ts, ys):
    """the same monotone cubic as scripts/sfx_ch2_r32.py / src/ch2camp/model.ts"""
    ts, ys = np.asarray(ts, float), np.asarray(ys, float); n = len(ts); h, m = pchip_m(ts, ys)

    def f(t):
        t = np.clip(np.asarray(t, float), ts[0], ts[-1]); k = np.clip(np.searchsorted(ts, t, side='right') - 1, 0, n - 2)
        u = (t - ts[k]) / h[k]; u2, u3 = u * u, u * u * u
        return (2 * u3 - 3 * u2 + 1) * ys[k] + (u3 - 2 * u2 + u) * h[k] * m[k] + (-2 * u3 + 3 * u2) * ys[k + 1] + (u3 - u2) * h[k] * m[k + 1]
    return f


def sstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


slow = lambda o: float(1 - 0.8 * (sstep(46.05, 46.75, o) - sstep(47.75, 48.20, o)))   # m8.slow: story s per old-screen s

K0 = np.array(MAP0['knots'], float)
old_of0 = pchip_fn(K0[:, 0], K0[:, 1]); _, M0 = pchip_m(K0[:, 0], K0[:, 1])
g0 = np.linspace(0, MAP0['dur'], int(MAP0['dur'] * 2000) + 1); og0 = old_of0(g0)
new_of0 = lambda T: float(np.interp(T, og0, g0))

# ------------------------------------------------------------------ the S8 profile, anchored on story events (old screen time)
S8_NEW0, S8_OLD0 = 41.0, 45.0                     # S7 / S8 boundary stays (frame 2460)
S8_END0, O_END = 46.5, 49.5                       # where S8 ended on the old map (frame 2790): S9 starts
O_LAUNCH, O_MOON_IN, O_MOON_OUT, O_CONTACT = 45.55, 46.56, 47.70, 49.488
R_PRESS, R_RISE, R_MOON, R_DIVE, R_HIT = 1.25, 1.0, 0.30, 1.15, 0.06
RAMP_IN, RAMP_OUT, HIT = 8 / FPS, 6 / FPS, 3 / FPS
dt = 1 / 2400
kidx = lambda t: int(np.flatnonzero(np.abs(K0[:, 0] - t) < 1e-9)[0])
I0, I1 = kidx(S8_NEW0), kidx(S8_END0)

# start: the first frame's rate that keeps the PCHIP slope at 41.0 as it was (so S7 does not change at all); the press follows
hp, dp = S8_NEW0 - K0[I0 - 1, 0], (S8_OLD0 - K0[I0 - 1, 1]) / (S8_NEW0 - K0[I0 - 1, 0])
w1, w2 = 2 / FPS + hp, 1 / FPS + 2 * hp
R_FIRST = w2 / ((w1 + w2) / M0[I0] - w1 / dp)
assert 0.3 < R_FIRST < 2.0, R_FIRST

# step 2 (第 11 步): the dive builds speed -- R_D0 right after the moon, rising as u^P_RAMP to R_D1 at the contact (gravity, the
# entry at full force); R_D1 is solved so the beak still touches the water on step 1's frame (S8's length and everything after it
# stay).  DIVE_RAMP = None gives step 1 (a flat R_DIVE).
DIVE_RAMP = (0.85, 2.0)                           # (R_D0, P_RAMP)


def run(rd1=None):
    """integrate the playback rate from S8's second frame to the contact; rd1 None: step 1's flat dive. -> samples, contact time"""
    t, o = S8_NEW0 + 1 / FPS, S8_OLD0 + R_FIRST / FPS
    state, t_state = 'press', t
    samples = [(S8_NEW0, S8_OLD0, R_FIRST), (t, o, R_PRESS)]
    rd0 = R_DIVE if rd1 is None else DIVE_RAMP[0]
    while o < O_CONTACT:
        if state == 'press' and o >= O_LAUNCH: state, t_state = 'rise', t
        if state == 'rise' and o >= O_MOON_IN: state, t_state = 'ramp_in', t
        if state == 'ramp_in' and t - t_state >= RAMP_IN: state, t_state = 'moon', t
        if state == 'moon' and o >= O_MOON_OUT: state, t_state = 'ramp_out', t
        if state == 'ramp_out' and t - t_state >= RAMP_OUT: state, t_state = 'dive', t
        u = (t - t_state)
        if state == 'dive':
            R = rd0 if rd1 is None else rd0 + (rd1 - rd0) * min(1.0, u / max(T_C1 - t_state, 1e-6)) ** DIVE_RAMP[1]
        else:
            R = {'press': R_PRESS, 'rise': R_RISE, 'moon': R_MOON,
                 'ramp_in': R_RISE + (R_MOON - R_RISE) * float(sstep(0, RAMP_IN, u)),
                 'ramp_out': R_MOON + (rd0 - R_MOON) * float(sstep(0, RAMP_OUT, u))}[state]
        o += R / max(slow(o), 1e-3) * dt; t += dt
        samples.append((t, o, R))
    S_ = np.array(samples)
    return S_, float(np.interp(O_CONTACT, S_[:, 1], S_[:, 0]))


S1, T_C1 = run()                                  # step 1: where the contact falls
R_D1 = None
if DIVE_RAMP is None:
    S = S1
else:
    lo, hi = DIVE_RAMP[0], 6.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if run(mid)[1] < T_C1 else (mid, hi)
    R_D1 = (lo + hi) / 2
    S, _tc = run(R_D1)
    assert abs(_tc - T_C1) < 2e-4, (_tc, T_C1)
T_C = T_C1                                        # the beak touches the water (step 1's moment)

# end: the hold at the water (about 3 frames at R_HIT), then one short interval to S9's first frame. Its length is solved so the
# PCHIP slope at S8's end knot is the old one at 46.5 (so S9 onwards is the old map shifted, nothing else), and S8 ends on a frame.
hn, dn = K0[I1 + 1, 0] - S8_END0, (K0[I1 + 1, 1] - O_END) / (K0[I1 + 1, 0] - S8_END0)


def hold_for(t_end):
    g = lambda h: slope_mid(t_end - T_C - h, (O_END - O_CONTACT - R_HIT * h) / (t_end - T_C - h), hn, dn) - M0[I1]
    lo, hi = 0.2 / FPS, t_end - T_C - 0.05 / FPS
    if not lo < hi or g(lo) * g(hi) > 0: return None
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if g(lo) * g(mid) <= 0 else (mid, hi)
    return (lo + hi) / 2


F_END0 = round(S8_END0 * FPS)
n_raw = (S8_END0 - (T_C + HIT + (O_END - O_CONTACT - R_HIT * HIT) / M0[I1])) * FPS
cands = [(abs(h - HIT), n, h) for n in range(int(n_raw) - 3, int(n_raw) + 4) for h in [hold_for((F_END0 - n) / FPS)] if h is not None]
_, N_SHIFT, HOLD = min(cands)
DELTA = N_SHIFT / FPS                             # how much earlier everything after S8 comes: a whole number of frames
S8_NEW1 = (F_END0 - N_SHIFT) / FPS
T_HE, O_HE = T_C + HOLD, O_CONTACT + R_HIT * HOLD

# knots: the old 41.0 knot, one per frame inside S8 up to the contact, the contact, the hold's end, S8's end; then the old knots
# after S8, a whole number of frames earlier
F0 = round(S8_NEW0 * FPS)
s8_knots = [[S8_NEW0, S8_OLD0], [(F0 + 1) / FPS, S8_OLD0 + R_FIRST / FPS]]
s8_knots += [[f / FPS, float(np.interp(f / FPS, S[:, 0], S[:, 1]))] for f in range(F0 + 2, int(np.ceil(T_C * FPS)) + 1) if f / FPS < T_C - 1 / 600]
s8_knots += [[T_C, O_CONTACT], [T_HE, O_HE], [S8_NEW1, O_END]]


def shift(x):
    """a new time of the old map after S8 -> the same moment now (frame-aligned times stay exact frame / 60 floats)"""
    fx = x * FPS
    return (round(fx) - N_SHIFT) / FPS if abs(fx - round(fx)) < 1e-6 else x - DELTA


before = [k for k in MAP0['knots'] if k[0] < S8_NEW0 - 1e-9]
after = [[shift(k[0]), k[1]] for k in MAP0['knots'] if k[0] > S8_END0 + 1e-9]
KN = before + s8_knots + after
assert all(KN[i + 1][0] > KN[i][0] and KN[i + 1][1] > KN[i][1] for i in range(len(KN) - 1)), 'the map must stay strictly increasing'

old_of1 = pchip_fn([k[0] for k in KN], [k[1] for k in KN])
DUR1 = (round(MAP0['dur'] * FPS) - N_SHIFT) / FPS
g1 = np.linspace(0, DUR1, int(DUR1 * 2000) + 1); og1 = old_of1(g1)
assert np.all(np.diff(og1) > 0)
new_of1 = lambda T: float(np.interp(T, og1, g1))


def re(tn):
    """a new time of the old map -> the same moment on the new map"""
    if tn <= S8_NEW0 + 1e-9: return tn
    if tn >= S8_END0 - 1e-9: return shift(tn)
    return round(new_of1(float(old_of0(tn))), 4)


MAP1 = json.loads(json.dumps(MAP0))
MAP1['_'] = MAP0['_'] + ' 第 32 轮第 10 步（ch2_concept/s8_retime.py）：S8 改成变速——起跳、上升、俯冲按真实速度，只在过月亮那段慢到 0.3×，入水几乎停 3 帧；' + ('' if R_D1 is None else f'第 11 步：俯冲从 {DIVE_RAMP[0]}× 加速到 {R_D1:.2f}×（碰水那一帧不变）；') + 'S8 里每帧一个节点，' + f'后面整体提前 {N_SHIFT} 帧（{DELTA:.3f} s），S8 以外的时间表不变。'
MAP1['dur'] = DUR1
MAP1['knots'] = KN
for s in MAP1['shots']:
    s['a'], s['b'] = re(s['a']), re(s['b'])
for s in MAP1['subs']:
    s['a'], s['b'] = re(s['a']), re(s['b'])
G = MAP1['gauge']
G['show'] = [re(x) for x in G['show']]
G['depth'] = [[re(k[0]), k[1]] for k in G['depth']]
for L in G['layers']:
    L['on'] = [re(x) for x in L['on']]; L['gold'] = re(L['gold'])

if __name__ == '__main__':
    print(f'S8: new {S8_NEW0:.2f} -> {S8_NEW1:.3f} s ({S8_NEW1 - S8_NEW0:.3f} s, was 5.50); everything after {N_SHIFT} frames ({DELTA:.4f} s) earlier; length {MAP0["dur"]} -> {DUR1:.4f} s ({round(DUR1 * FPS)} frames)')
    print(f'  dive: ' + ('flat %.2fx' % R_DIVE if R_D1 is None else '%.2fx -> %.2fx (u^%.1f), contact on step 1 frame' % (DIVE_RAMP[0], R_D1, DIVE_RAMP[1])))
    print(f'  first frame {R_FIRST:.3f}x (keeps the slope at 41.0), then the press {R_PRESS}x; hold at the water {HOLD * FPS:.2f} frames, last interval {(O_END - O_HE) / (S8_NEW1 - T_HE):.3f}x over {(S8_NEW1 - T_HE) * FPS:.2f} frames')
    for lab, oo in (('launch', 45.70), ('moon in', O_MOON_IN), ('apex', 47.30), ('moon out', O_MOON_OUT), ('contact', O_CONTACT), ('S9 starts', O_END)):
        print(f'  {lab:10s} old {oo:6.3f}: new {new_of0(oo):6.3f} -> {new_of1(oo):6.3f}')
    rr = S[:, 2]; print(f'  below 0.5x: {np.sum(rr < 0.5) * dt:.2f} s (was 1.92); launch -> contact: {new_of1(O_CONTACT) - new_of1(45.70):.2f} s on screen (was {new_of0(O_CONTACT) - new_of0(45.70):.2f})')
    fb = np.arange(0, F0 + 1) / FPS
    fa0 = np.arange(F_END0, round(MAP0['dur'] * FPS) + 1); fa1 = (fa0 - N_SHIFT) / FPS
    tb = np.linspace(0, S8_NEW0, 41001); ta = np.linspace(S8_END0, MAP0['dur'], 26501)
    print(f'  frames 0..{F0}: max |old - new| = {np.max(np.abs(old_of0(fb) - old_of1(fb))):.2e} s; continuous: {np.max(np.abs(old_of0(tb) - old_of1(tb))):.2e} s')
    print(f'  frames {F_END0}.. vs {F_END0 - N_SHIFT}..: max |old - new| = {np.max(np.abs(old_of0(fa0 / FPS) - old_of1(fa1))):.2e} s; continuous: {np.max(np.abs(old_of0(ta) - old_of1(ta - DELTA))):.2e} s')
    print('  shots', [(s['id'], round(s['a'], 4), round(s['b'], 4)) for s in MAP1['shots'][6:]])
    print('  subs', [(round(s['a'], 4), round(s['b'], 4)) for s in MAP1['subs']])
    print('  gauge depth', [[round(k[0], 4), k[1]] for k in G['depth']])
    print('  knots', len(KN))
    if len(sys.argv) > 1 and sys.argv[1] == 'check': sys.exit(0)
    json.dump(MAP1, open(TM, 'w', encoding='utf-8'), ensure_ascii=False, indent=None, separators=(', ', ': '))
    print('wrote', TM)
