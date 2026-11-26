#!/usr/bin/env python3
"""
第 33 轮 · 第 2 步：S2 问题成星「问号点火，收字成环」的运动块面（新时间 6.5–11.0 s，Ch2Animatic32 的 s2 开关）。
提案（docs/ch2_progress.md 第 33 轮，用户「都按建议」）：
  6.50–6.62 黑（瞳孔那一刀）：问号和字串还带着进瞳孔那一推往前走（约 5 gu/s），问号的点就在镜头前
  6.62 点火：点一闪、问号的钩散掉，0.18 s 冲到约 13.5 gu/s；镜头慢半拍（还是 5 gu/s），被它甩开
  6.95 追：它从字串里穿过去，被超过的字甩到身后成了尾巴；镜头一路加速追上来
  7.40–8.40 贴身 · 收字：字一个个顺着尾流卷进环里，进一个、环上那一格亮一个
  8.40–11.0 它转弯俯冲向星系，星系从左下进画，10.0 s 它从亮核前掠过（蚀），11.0 s 正好是 F1（位置、朝向、速度都接上）
镜头（第 33 轮改版「跟着它飞」，用户「按提案改」；原来那版绕到星球正侧面再绕回身后，像换着角度拍它）：镜头挂在星球身后，
在它自己的坐标里（航向连俯仰一起算）摆：直飞时在左后方约 37°、约 1 gu 几乎不动（点火时被甩开到 1.4 gu，0.5 s 追上）；8.4 s 起
跟着它转弯，只往一个方向绕（到 F1 一共 64°），让它往前拉开（1.1 → 2.0 gu），只在转弯时往弯里压（最多 6°）。光从头就是星系亮核的
（半边亮、亮面朝左下 = 星系要来的方向）。抖只在有力的时候：点火的冲击、贴身高速的细震和慢浮动（S6 的语法，约 2/3 大），8.4–9.3 s 停。
全按新时间算（这一段退出时间表）；11.0 s 以后还是原来的 S3。和 m15 一样的做法：星球自己的路线（速度 × 航向，从 F1 的星球往回积），
镜头按（方位、仰角、距离）摆，再按屏幕位置瞄准；最后接 F1 的几个点照俯冲的值，保证 11.0 s 的斜率接上。
用法（工作目录随意）：
  python m33_s2.py report                 -> 打印速度、大小、交接
  python m33_s2.py export                 -> ../harness-rag-opening/public/ch2final/s2/s2.json（逐行 120 Hz：镜头、星球、环、光、权重、字、环上每一格）
"""
import json, math, os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import m15 as M  # noqa: E402
from core import aim, font, hexlin, norm, SERIF  # noqa: E402

PUB = os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2final', 's2')
TM = json.load(open(os.path.join(HERE, '..', 'harness-rag-opening', 'src', 'ch2r32', 'timemap.json'), encoding='utf-8'))
KN = np.asarray(TM['knots'], float)
SKY = json.load(open(os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2previz', 'sky.json'), encoding='utf-8'))
HZ = 120
TA, TB = 6.5, 11.0                     # new time: the S2 window (old 6.0 / 11.0 at the time map's knots)
T_IGN, T_LAUNCH = 6.62, 6.80          # the dot ignites; full speed
UP = np.array([0.0, 1.0, 0.0])
R = M.R
NQ = len(SKY['question']) - 1         # 13 characters (the '？' is the planet)


def sstep(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def old_of(t):
    return float(M.pchip(KN[:, 0], KN[:, 1], t)[0])


def new_of(T):
    lo, hi = 0.0, float(KN[-1, 0])
    for _ in range(80):
        mid = (lo + hi) / 2
        if old_of(mid) < T: lo = mid
        else: hi = mid
    return (lo + hi) / 2


def rate(t, h=1e-4):
    return (old_of(t + h) - old_of(t - h)) / (2 * h)


def pchip(keys, t):
    return float(M.pchip([k[0] for k in keys], [k[1] for k in keys], t)[0])


def slerp(a, b, w):
    d = float(np.clip(a @ b, -1, 1)); th = math.acos(d)
    return a if th < 1e-6 else (math.sin((1 - w) * th) * a + math.sin(w * th) * b) / math.sin(th)


def lframe(h):
    hz = norm(np.array([h[0], 0.0, h[2]])); return hz, np.cross(hz, UP)


def to_frame(v, h):
    hz, sd = lframe(h); d = float(np.linalg.norm(v)); u = v / d
    return math.degrees(math.atan2(u @ sd, u @ hz)), math.degrees(math.asin(float(np.clip(u @ UP, -1, 1)))), d


def from_frame(az, el, d, h):
    hz, sd = lframe(h); a, e = math.radians(az), math.radians(el)
    return d * (math.cos(e) * (math.cos(a) * hz + math.sin(a) * sd) + math.sin(e) * UP)


def pframe(h):
    """the planet's own path frame: forward = its heading (pitch included), side (its right), up"""
    sd = norm(np.cross(h, UP)); return h, sd, np.cross(sd, h)


def to_path(v, h):
    f, sd, up = pframe(h); d = float(np.linalg.norm(v)); u = v / d
    return math.degrees(math.atan2(u @ sd, u @ f)), math.degrees(math.asin(float(np.clip(u @ up, -1, 1)))), d


def from_path(az, el, d, h):
    f, sd, up = pframe(h); a, e = math.radians(az), math.radians(el)
    return d * (math.cos(e) * (math.cos(a) * f + math.sin(a) * sd) + math.sin(e) * up)


# ---------------------------------------------------------------- F1 (old 11.0 = new 11.0) and the dive just after it, in new time
S11 = M.state(M.T_F1)
P11, C11 = np.asarray(S11['P'], float), np.asarray(S11['C'], float)
RHO11 = rate(TB)
_VP11 = (np.asarray(M.state(M.T_F1 + 1e-3)['P']) - P11) / 1e-3          # old time
H1 = norm(_VP11)
HZ0, SD0 = lframe(norm(-P11))
CROSS = float(os.environ.get('S2_CROSS', 55.0))     # deg: the core this far to the planet's left at first
# r33: the planet first flies ACROSS the line to the galaxy (the core ~85 deg to its left), then curves toward it while the lens swings
# behind (8.4-10.9 s): chased from behind it looks away from the galaxy, which stays out of frame until the swing (as agreed)
_H0h = norm(math.cos(math.radians(CROSS)) * HZ0 + math.sin(math.radians(CROSS)) * SD0)
H0 = norm(math.cos(math.radians(-6.0)) * _H0h + math.sin(math.radians(-6.0)) * UP)
POST = [0.15, 0.30]                                                     # old seconds after F1: the dive's own values set the slopes
POST_N = [new_of(M.T_F1 + d) for d in POST]


def heading(t):
    return norm(slerp(H0, H1, sstep(8.2, 10.9, t)))


# planet speed (gu per NEW second): rides with the words at the push's speed, ignites, flies at ~14, builds into the dive
V_KEYS = [(TA, 5.0), (T_IGN, 5.2), (T_LAUNCH, 13.5), (7.0, 14.0), (8.4, 14.2), (9.4, 16.5), (10.24, 19.6), (TB, float(np.linalg.norm(_VP11)) * RHO11)]
for d_, tn in zip(POST, POST_N):
    vp = (np.asarray(M.state(M.T_F1 + d_ + 1e-3)['P']) - np.asarray(M.state(M.T_F1 + d_)['P'])) / 1e-3
    V_KEYS.append((tn, float(np.linalg.norm(vp)) * rate(tn)))

_T = np.linspace(TA - 0.05, TB, 9101)
_V = np.array([pchip(V_KEYS, t) for t in _T])
_H = np.array([heading(t) for t in _T])
_seg = (_V[1:, None] * _H[1:] + _V[:-1, None] * _H[:-1]) / 2 * np.diff(_T)[:, None]
_PP = P11 - np.concatenate([np.cumsum(_seg[::-1], 0)[::-1], np.zeros((1, 3))])


def planet(t):
    if t >= TB: return P11 + (np.asarray(M.state(old_of(t))['P']) - P11)
    return np.array([np.interp(t, _T, _PP[:, j]) for j in range(3)])


# ---------------------------------------------------------------- the lens rides behind the planet: (azimuth, elevation, distance) in its PATH frame
# r33「跟着它飞」: no swing round it. Rear-left ~37 deg (-180 = right behind), ~1 gu, while it flies straight (flung back to 1.4 gu by the
# launch, caught up in 0.5 s); from 8.4 s it turns and dives toward the galaxy and the lens goes round with it in ONE direction only --
# the 64 deg from here to F1's relation -- while letting it pull ahead (1.1 -> 2.0 gu). The eclipse key puts the lens on the core-planet
# line at 10.0 s (as m15); F1 and the dive's next two points set the slopes at 11.0 s.
def _near(a, ref):
    while a - ref > 180: a -= 360.0
    while a - ref < -180: a += 360.0
    return a


def _dive_heading(d_):
    P = np.asarray(M.state(M.T_F1 + d_)['P']); return norm(np.asarray(M.state(M.T_F1 + d_ + 1e-3)['P']) - P)


T_ECL = 10.0
_ke = to_path(norm(planet(T_ECL)) * 1.72, heading(T_ECL))                 # the core right behind the planet
_KE = (_near(_ke[0], -170.0), _ke[1], _ke[2])
_kf = to_path(C11 - P11, H1)
_KF = (_near(_kf[0], _KE[0]), _kf[1], _kf[2])
REL = [(TA, -139.6, -8.6, 0.85), (T_IGN, -139.6, -8.6, 0.85),
       (6.72, -140.2, -8.7, 0.98), (T_LAUNCH, -141.0, -8.8, 1.20), (6.92, -142.0, -9.0, 1.40),      # flung back by the launch
       (7.15, -142.3, -9.0, 1.24), (7.40, -142.6, -8.6, 1.12), (7.90, -143.5, -7.8, 1.05),         # caught up: on its rear-left shoulder
       (8.40, -146.0, -7.0, 1.08),
       (9.20, -164.0, -6.5, 1.36), (T_ECL, *_KE), (TB, *_KF)]                                       # the turn: round with it, it pulls ahead
SPOT = [(TA, 960.0, 560.0), (T_IGN, 960.0, 560.0), (T_LAUNCH, 962.0, 553.0), (6.95, 970.0, 549.0), (7.30, 1010.0, 552.0),
        (7.90, 1040.0, 556.0), (8.40, 1040.0, 562.0), (9.20, 995.0, 606.0), (10.0, 850.0, 662.0), (10.55, 600.0, 727.0),
        (TB, M.PK[0][1], M.PK[0][2])]          # one way across the frame; reaching F1's spot early (else the lens pans back right 10.6-11.0)
for d_, tn in zip(POST, POST_N):
    s_ = M.state(M.T_F1 + d_); a_, e_, dd_ = to_path(np.asarray(s_['C']) - np.asarray(s_['P']), _dive_heading(d_))
    REL.append((tn, _near(a_, _KF[0]), e_, dd_)); SPOT.append((tn, *M._planet_local(M.T_F1 + d_)[:2]))
VFOV = [(TA, 52.0), (6.95, 56.0), (8.40, 56.0), (9.60, 52.0), (TB, 52.0), (POST_N[-1], 52.0)]


def rel(t):
    tk = [k[0] for k in REL]
    return (float(M.pchip(tk, [k[1] for k in REL], t)[0]), float(M.pchip(tk, [k[2] for k in REL], t)[0]),
            math.exp(float(M.pchip(tk, [math.log(k[3]) for k in REL], t)[0])))


# lean into its turn (not while it flies straight): roll follows the heading's own horizontal turn rate, 6 deg at the fastest
BANK = 6.0
_TT = np.arange(8.0, 11.2, 1 / 240)
_YR = np.gradient(np.unwrap([math.atan2(heading(float(t))[0], heading(float(t))[2]) for t in _TT]), 1 / 240)
_YRMAX = float(np.abs(_YR).max())


def roll(t):
    return 0.0 if t >= TB else BANK * float(np.interp(t, _TT, _YR)) / _YRMAX


def shake(t):
    """(yaw, pitch, roll) in degrees -- only where there is a force; zero from 9.3 s (the reveal, the eclipse, F1 are steady)"""
    y = p = r = 0.0
    if t >= 6.68:                                                   # the launch kick (the surge is 6.62-6.80)
        x = t - 6.68; e = math.exp(-x / 0.13)
        y += 0.55 * e * math.sin(2 * math.pi * 7.4 * x + 0.3)
        p += 0.95 * e * math.sin(2 * math.pi * 9.1 * x)
        r += 0.35 * e * math.sin(2 * math.pi * 6.3 * x + 1.1)
    v = pchip(V_KEYS, t)                                            # the speed tremor (S6's grammar, about 2/3 of its size)
    a = (0.05 + 0.22 * min(v / 14.0, 1.2) ** 2) * sstep(6.66, 6.90, t) * (1 - sstep(8.5, 9.3, t))
    y += a * (0.55 * math.sin(2 * math.pi * 8.3 * t + 0.9) + 0.45 * math.sin(2 * math.pi * 12.9 * t + 2.2))
    p += a * (0.55 * math.sin(2 * math.pi * 9.7 * t + 1.7) + 0.45 * math.sin(2 * math.pi * 14.3 * t + 0.4))
    fl = 0.22 * sstep(6.75, 7.05, t) * (1 - sstep(8.4, 9.4, t))     # a slow float: the hand that follows it
    y += fl * math.sin(2 * math.pi * 0.55 * t + 0.4); p += 0.7 * fl * math.sin(2 * math.pi * 0.8 * t + 2.0)
    return y, p, r


def _rot(v, ax, a):
    return v * math.cos(a) + np.cross(ax, v) * math.sin(a) + ax * (ax @ v) * (1 - math.cos(a))


def state(t):
    """new time t in [TA, TB]: camera position, basis (r, u, f), vfov (deg), focal (px), planet"""
    if t >= TB - 1e-9:
        s = M.state(old_of(t)); F = 540.0 / math.tan(math.radians(s['vf']) / 2)
        return dict(C=np.asarray(s['C']), r=np.asarray(s['r']), u=np.asarray(s['u']), f=np.asarray(s['f']), vf=s['vf'], F=F, P=np.asarray(s['P']))
    P = planet(t); C = P + from_path(*rel(t), heading(t))
    sx, sy = pchip([(k[0], k[1]) for k in SPOT], t), pchip([(k[0], k[2]) for k in SPOT], t)
    vf = pchip(VFOV, t)
    c = aim(C, P, sx, sy, vfov=vf, W=1920, H=1080, roll=roll(t))
    r, u, f = np.asarray(c.r, float), np.asarray(c.u, float), np.asarray(c.f, float)
    y, p, q = (math.radians(a) for a in shake(t))
    if y or p or q:
        r, f = _rot(r, u, y), _rot(f, u, y)
        u, f = _rot(u, r, p), _rot(f, r, p)
        r, u = _rot(r, f, q), _rot(u, f, q)
    return dict(C=C, r=r, u=u, f=f, vf=vf, F=c.F, P=P)


# ---------------------------------------------------------------- the ring: tilted toward the lens at 7.9 s (open to it), turning to F1's on the way round
def _ring_key(t, elev, roll):
    s = state(t); return M.ring_frame(s['C'], s['u'], s['r'], s['P'], elev, roll)


RN0 = _ring_key(7.9, 30.0, -8.0)


def ring_normal(t):
    if t >= TB - 1e-9: return norm(M.ring_normal(old_of(t)))
    return norm(slerp(RN0, M.RN1, sstep(9.0, 10.6, t)))


def ring_basis(n):
    import final30_nebula as NB
    return NB.ring_basis(M.T_F1, n)


def ring_phase(t):
    return 1 / 6 - 0.012 * (old_of(t) - 11.0)


# ---------------------------------------------------------------- the words: a stream ahead of the dot, overtaken, flung back, reeled into their slots
def strip_layout():
    """planet.make_text_strip's layout (one repeat of '唐僧西行时，差点渴死在哪儿？ · ' at 96 px, tracking 0.10): character edges in [0, 1]
    of ONE repeat (the GPU maps the ring's u to fract(3u)); the 13 words' slot centres as strip u (first repeat, as final30_open.strip_u)"""
    import frames as FR
    f = font(SERIF, 96); chars = list(FR.Q_TEXT)
    adv = [f.getlength(c) + 9.6 for c in chars]; tot = sum(adv)
    edges = np.concatenate([[0], np.cumsum(adv)]) / tot
    return chars, edges.tolist(), [((edges[k] + edges[k + 1]) / 2) / 3 for k in range(len(chars))]


CHARS, EDGES, CENTRES = strip_layout()
GAP = 0.52                              # stream spacing (gu); '儿' (k 12) is nearest the dot
V_WORD = (5.0, 4.4)                     # the stream's own speed: the push it was given, slowly spent
T_CAP = 0.55                            # pass -> home
RR = (1.36 + (1.68 - 1.36) * 0.5) * R


def _offsets(k):
    return 0.10 * math.sin(1.3 * k), 0.12 * math.cos(0.9 * k)      # (up, side) wobble of the stream (final30_open.glyph_states)


def _stream_s(t, k):
    """distance of word k ahead of the dot's start point along H0 at new time t (straight line, own speed)"""
    j = NQ - 1 - k
    s0 = 0.75 + GAP * j
    tt = max(t, TA) - TA
    v0, v1 = V_WORD; T = TB - TA
    return s0 + v0 * tt + (v1 - v0) * tt * tt / (2 * T)


_SP = np.concatenate([[0], np.cumsum((_V[1:] + _V[:-1]) / 2 * np.diff(_T))])     # the planet's distance travelled since TA - 0.05
_SP -= np.interp(TA, _T, _SP)


def _pass_time(k):
    ts = np.linspace(TA, 9.0, 5001)
    gap = np.array([_stream_s(t, k) - np.interp(t, _T, _SP) for t in ts])
    i = int(np.argmax(gap <= 0))
    return float(ts[i])


T_PASS = [_pass_time(k) for k in range(NQ)]
T_HOME = [tp + T_CAP for tp in T_PASS]
P_A = planet(TA)


def _stream_pos(t, k):
    hz, sd = lframe(H0); up = np.cross(sd, H0)
    a1, a2 = _offsets(k)
    return P_A + H0 * _stream_s(t, k) + up * a1 + sd * a2


def _slot(t, k):
    n = ring_normal(t); e1, e2 = ring_basis(n)
    phi = 2 * math.pi * (CENTRES[k] - ring_phase(t))
    return (math.cos(phi) * e1 + math.sin(phi) * e2) * RR, -math.sin(phi) * e1 + math.cos(phi) * e2


def word(t, k):
    """world position, size (gu), alpha of word k at new time t"""
    tp, th = T_PASS[k], T_HOME[k]
    if t <= tp:
        return _stream_pos(t, k), 0.17, 0.9
    P = planet(t)
    if t >= th:
        q, _ = _slot(t, k); fade = 1 - sstep(th, th + 0.12, t)
        return P + q, 0.09, 0.9 * fade
    # relative to the planet: a cubic from the pass (moving back at the stream's minus the planet's speed) home to the slot
    q0 = _stream_pos(tp, k) - planet(tp)
    v0 = (_stream_pos(tp + 1e-3, k) - _stream_pos(tp, k)) / 1e-3 - (planet(tp + 1e-3) - planet(tp)) / 1e-3
    q1, tan1 = _slot(th, k)
    u = (t - tp) / T_CAP
    h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
    q = h00 * q0 + h10 * v0 * T_CAP + h01 * q1 + h11 * tan1 * (0.9 * RR)
    return P + q, 0.17 - 0.08 * sstep(0.0, 1.0, u), 0.9


def slots(t):
    """the ring's per-character alpha (one repeat; all three repeats light together): a word's slot as it lands, '？' with the
    first landing, the ' · ' with the band"""
    a = []
    for k, c in enumerate(CHARS):
        if k < NQ: a.append(sstep(T_HOME[k] - 0.02, T_HOME[k] + 0.10, t))
        elif c == '？': a.append(sstep(min(T_HOME) - 0.05, min(T_HOME) + 0.15, t))
        else: a.append(sstep(7.0, 7.4, t))
    return a


# ---------------------------------------------------------------- the planet's light
# F1's rule from the start: light from the galaxy core. From behind-left the planet is half lit, its lit side toward the lower left --
# where the galaxy will come from (the light arrives before the galaxy does); it narrows to a crescent as the lens turns with it toward
# the core, is a rim at the eclipse. (The step-2 lens, out on the core's side, saw a flat full disc in this light, so it had a nose light;
# from behind, that nose light is nearly straight at the lens -- a flat grey disc.)
def light(t):
    return norm(-planet(t))


# ---------------------------------------------------------------- weights (the film's opening switches, re-timed)
def weights(t):
    xd = (t - T_ECL1) / 0.32 if T_ECL1 else -9
    return dict(
        ps=0.02 + 0.98 * sstep(T_IGN + 0.02, 7.30, t),                     # the dot swells into the planet in flight
        qop=0.9 * sstep(TA, TA + 0.04, t) * (1 - sstep(T_IGN - 0.02, T_IGN + 0.10, t)),
        dot=sstep(TA + 0.02, T_IGN, t) * (1 - 0.7 * sstep(T_IGN + 0.04, T_IGN + 0.22, t)) * (1 - sstep(6.82, 6.97, t)),
        dgrow=sstep(TA + 0.02, T_IGN + 0.02, t) * (1 - sstep(T_IGN + 0.04, T_IGN + 0.30, t)),
        gop=0.9 * sstep(TA, TA + 0.08, t),
        dust=1.2 * sstep(TA, TA + 0.12, t) * (1 - sstep(9.7, 10.6, t)),
        ring_in=sstep(6.95, 7.35, t),                                     # the band; the characters come with their slots
        dia=sstep(-0.15, 0.05, xd) * (1 - sstep(0.15, 1.0, xd)),
        bgk=sstep(TA, TA + 0.2, t),
        bow=sstep(6.75, 7.0, t) * (1 - sstep(9.2, 9.7, t)),             # r33 step 4: the bow shock, at full speed only, gone before the eclipse
        wk=sstep(6.78, 6.92, t) * (1 - sstep(8.8, 9.35, t)),            # the wake shed from its limb; gone before the reveal (round 33 close:
                                                                          # kept to 9.7-10.1 it streamed straight at the lens as a
                                                                          # starburst of lines over the galaxy coming in)
        dnear=sstep(6.80, 7.0, t) * (1 - sstep(9.1, 9.5, t)),            # the near dust along the lens's path
    )


# eclipse contacts on the new path (the core behind the planet), for the diamond-ring flare
def _core_gap(t):
    s = state(t); d = s['P'] - s['C']; z = d @ s['f']
    scr = lambda X: np.array([960 + s['F'] * ((X - s['C']) @ s['r']) / ((X - s['C']) @ s['f']), 540 - s['F'] * ((X - s['C']) @ s['u']) / ((X - s['C']) @ s['f'])])
    zc = (-s['C']) @ s['f']
    if zc <= 0: return 1e9
    return float(np.linalg.norm(scr(np.zeros(3)) - scr(s['P'])) - s['F'] * math.tan(math.asin(min(1.0, R / np.linalg.norm(d)))))


_ts = np.round(np.arange(9.0, TB, 1 / 120), 5)
_g = [_core_gap(t) for t in _ts]
_ins = [t for t, g in zip(_ts, _g) if g < 0]
T_ECL0, T_ECL1 = (float(_ins[0]), float(_ins[-1])) if _ins else (None, None)


# ---------------------------------------------------------------- dust along the new path (the film's dust brush; only where the lens now flies)
DUST_FAR = 12.0                         # gu: the new dust fades out between half this and this (nebula.ts openDust, s2 only)


def path_dust(n=3200, seed=33):
    rng = np.random.default_rng(seed)
    ts = rng.uniform(TA, 10.6, n)
    out = []
    for t in ts:
        s = state(float(t)); h = heading(float(t)); hz, sd = lframe(h); up = np.cross(sd, h)
        r = math.exp(rng.uniform(math.log(0.35), math.log(14.0)))
        a = rng.uniform(0, 2 * math.pi)
        p = s['C'] + h * rng.uniform(-1.0, 3.0) + (math.cos(a) * sd + math.sin(a) * up) * r
        out.append(p)
    # the gather (7.2-8.7 s): motes laid in the lens's view, 0.4-7 gu deep, so the world streams past it (the lens is off the tube's axis)
    for t in rng.uniform(7.2, 8.7, 700):
        s = state(float(t)); z = math.exp(rng.uniform(math.log(0.4), math.log(7.0)))
        x, y = rng.uniform(-1.05, 1.05) * z * 960 / s['F'], rng.uniform(-1.05, 1.05) * z * 540 / s['F']
        out.append(s['C'] + s['f'] * z + s['r'] * x + s['u'] * y)
    return np.asarray(out)


# ---------------------------------------------------------------- step 4 (s2fx): the wake, the near dust, the bow shock
# Chased from behind, the world streams out of a point ahead (no side-on rush past the lens), so speed has to come from things near
# the lens: (1) the planet's own wake -- motes shed from its limb that keep most of its speed (86-96 %: dragged along, so they hang
# round it as a tail that drifts out and streams back toward the lens over ~0.5-0.9 s; kept at the 55-82 % first tried they crossed the
# lens in a frame or two, hundred-pixel streaks too faint to see) -- the colour of F3's wake; (2) a near layer of dust along the lens's own path (0.12-1.4 gu off it); (3) a
# very faint bow shock: a thin glowing paraboloid ahead of it, seen from behind as an arc just outside its leading limb.
FX = dict(wake_amp=float(os.environ.get('S2_WAKE_AMP', 30.0)), wake_col=hexlin('#CFC6FF').tolist(), wake_tail=float(os.environ.get('S2_WAKE_TAIL', 0.06)),
          near_amp=float(os.environ.get('S2_NEAR_AMP', 18.0)), near_col=hexlin('#9FA8FF').tolist())
BOW = dict(z0=1.45 * R, k=1.0 * R, wid=0.02, back=0.8 * R, col=(hexlin('#C8D2FF') * float(os.environ.get('S2_BOW_AMP', 0.012))).tolist())


def wake_particles(n=int(os.environ.get('S2_WAKE_N', 1400)), seed=35):
    """(x, y, z, vx, vy, vz, born, life) per mote: born on its limb (a little behind the equator), moving at 86-96 % of its speed
    along its heading plus 0.15-0.6 gu/s outward -- so relative to the planet (and the lens) it streams back and out"""
    rng = np.random.default_rng(seed)
    out = []
    for tb in np.sort(rng.uniform(6.82, 9.9, n)):
        P, h = planet(float(tb)), heading(float(tb)); f, sd, up = pframe(h)
        a = rng.uniform(0, 2 * math.pi); rad = math.cos(a) * sd + math.sin(a) * up
        p0 = P + h * R * rng.uniform(-0.5, 0.25) + rad * R * rng.uniform(1.0, 1.2)
        v = h * pchip(V_KEYS, float(tb)) * rng.uniform(0.86, 0.96) + rad * rng.uniform(0.15, 0.6)
        out.extend([*np.round(p0, 5).tolist(), *np.round(v, 4).tolist(), round(float(tb), 5), round(float(rng.uniform(0.45, 0.9)), 4)])
    return out


def near_dust(n=int(os.environ.get('S2_NEAR_N', 600)), seed=34):
    """motes 0.4-4 gu ahead of the lens and 0.2-0.9 gu off its path (they whip past its edges), out of the planet's own swept tube"""
    rng = np.random.default_rng(seed)
    out = []
    while len(out) < n:
        ts = float(rng.uniform(6.85, 9.4)); s = state(ts); h = heading(ts); f, sd, up = pframe(h)
        a = rng.uniform(0, 2 * math.pi); r = math.exp(rng.uniform(math.log(0.2), math.log(0.9)))
        p = s['C'] + h * rng.uniform(0.4, 4.0) + (math.cos(a) * sd + math.sin(a) * up) * r
        q = p - s['P']; ax = q @ h
        if np.linalg.norm(q - ax * h) < 1.25 * R and ax > -3.0: continue      # inside the planet's swept tube: it would fly through it
        out.append(np.round(p, 4).tolist())
    return out


# ---------------------------------------------------------------- report / export
def report():
    print(f'rate at 11.0: x{RHO11:.3f}; planet at TA {np.round(planet(TA), 1)} ({np.linalg.norm(planet(TA)):.1f} gu from the core; '
          f'old opening {np.linalg.norm(M.state(6.0)["P"]):.1f}); path {float(_SP[-1]):.1f} gu')
    print(f'eclipse key {T_ECL:.2f}; contacts {T_ECL0} - {T_ECL1}')
    print('passes', [round(x, 3) for x in T_PASS]); print('homes', [round(x, 3) for x in T_HOME])
    for t in [6.5, 6.62, 6.7, 6.8, 6.95, 7.1, 7.2, 7.45, 7.7, 7.9, 8.2, 8.4, 8.75, 9.3, 9.7, 10.0, 10.5, 10.9, 11.0]:
        s0, s1 = state(t), state(min(t + 1e-3, 11.2))
        vc = np.linalg.norm(s1['C'] - s0['C']) / 1e-3; vp = np.linalg.norm(s1['P'] - s0['P']) / 1e-3
        d = np.linalg.norm(s0['P'] - s0['C']); z = (s0['P'] - s0['C']) @ s0['f']
        w = 2 * s0['F'] * R / z / 1920 * 100 * weights(t)['ps'] if t < TB else 2 * s0['F'] * R / z / 1920 * 100
        print(f'{t:5.2f}  planet {vp:5.1f} gu/s  lens {vc:5.1f} gu/s  dist {d:4.2f}  planet {w:4.1f} % wide  vfov {s0["vf"]:.1f}')
    # the hand-off at 11.0 (new time): our state vs the dive's (old 11.0 + dt mapped)
    e = 1e-3
    a0, a1 = state(TB - e), state(TB)
    b1 = M.state(old_of(TB + e))
    print('handoff: lens speed in %.2f out %.2f gu/s (new time); dir change %.2f deg/frame vs %.2f' % (
        np.linalg.norm(a1['C'] - a0['C']) / e, np.linalg.norm(np.asarray(b1['C']) - a1['C']) / e,
        math.degrees(math.acos(np.clip(a0['f'] @ a1['f'], -1, 1))) / e / 60, math.degrees(math.acos(np.clip(a1['f'] @ np.asarray(b1['f']), -1, 1))) / e / 60))
    for t in np.arange(6.5, 10.01, 0.25):
        s = state(float(t)); d = -s['C']; dist = np.linalg.norm(d); ang = math.degrees(math.acos(np.clip((d / dist) @ s['f'], -1, 1)))
        half = math.degrees(math.atan(math.hypot(16 / 9, 1) * math.tan(math.radians(s['vf'] / 2))))
        print(f'  {t:5.2f} core {ang:5.1f} deg off axis, galaxy radius {math.degrees(math.atan(128 / dist)):4.1f}, half diagonal {half:4.1f}')
    n = ring_normal(7.9); s = state(7.9)
    print('ring at 7.9: tilt toward the lens %.1f deg' % math.degrees(math.asin(abs(float(n @ norm(s['P'] - s['C']))))))


def export():
    os.makedirs(PUB, exist_ok=True)
    ts = np.round(np.arange(TA - 2 / HZ, TB + 1e-9, 1 / HZ), 6)
    rows = []
    for t in ts:
        s = state(float(t)); n = ring_normal(float(t)); e1, e2 = ring_basis(n); W_ = weights(float(t))
        g = []
        for k in range(NQ):
            p, sz, al = word(float(t), k) if W_['gop'] > 0 else (s['P'], 0.17, 0.0)
            g.extend([*np.round(p, 5).tolist(), round(sz, 4), round(al * W_['gop'] / 0.9 if W_['gop'] > 0 else 0, 4)])
        rows.append(dict(t=float(t), C=np.round(s['C'], 6).tolist(), r=np.round(s['r'], 7).tolist(), u=np.round(s['u'], 7).tolist(),
                         f=np.round(s['f'], 7).tolist(), F=round(float(s['F']), 4), P=np.round(s['P'], 6).tolist(),
                         Lb=np.round(light(float(t)) if t < TB else norm(-s['P']), 7).tolist(), n=np.round(n, 7).tolist(), e1=np.round(e1, 7).tolist(), e2=np.round(e2, 7).tolist(),
                         ring_phase=round(ring_phase(float(t)), 6), **{k: round(v, 5) for k, v in W_.items()},
                         g=g, slot=[round(a, 4) for a in slots(float(t))], hd=np.round(heading(float(min(t, TB))), 7).tolist()))
    D = dict(t0=float(ts[0]), hz=HZ, t1=TB, rows=rows, edges=EDGES, dust=np.round(path_dust(), 4).tolist(), dust_far=DUST_FAR,
             keys=dict(T_IGN=T_IGN, T_LAUNCH=T_LAUNCH, T_ECL=T_ECL, T_ECL0=T_ECL0, T_ECL1=T_ECL1, T_PASS=T_PASS, T_HOME=T_HOME),
             fx=dict(**FX, bow=BOW), wake=wake_particles(), dust_near=near_dust())
    p = os.path.join(PUB, 's2.json')
    json.dump(D, open(p, 'w', encoding='utf-8'), separators=(',', ':'))
    print(p, len(rows), 'rows', os.path.getsize(p) // 1024, 'KB')


if __name__ == '__main__':
    {'report': report, 'export': export}[sys.argv[1]]()
