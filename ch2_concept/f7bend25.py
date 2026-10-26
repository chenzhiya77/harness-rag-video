#!/usr/bin/env python3
"""
第 25 轮 · F7 0:40 荷塘蔓延，按河湾重出（程序化粗渲，正俯视）：叶子、关系网、机位都照预演 40 s
- 机位 m8.Cam(40.0)：正俯视、28 mm、离水 14.05 m，画面 18.1 × 10.2 m（水面上 1 m ≈ 106 px），画面上方 = 月亮方向（方位 26°）
- 叶子、实体、关系线取 public/ch2previz/scene.json（第 25 轮挪过入水点上的两片叶）。名字：707 莫贺延碛（一跳，开花）、
  296 伊吾（二跳，淡）、57 玉门关（一跳）、526 唐太宗 / 801 长安（剪掉：亮一下就灭）、311 瓜州（一跳，在画面下方外）
- 叶子、荷花、翠鸟沿用旧 F7（frames3.py）的画法；光照预演：主光从画面上方低低照来（河湾地形的主光 L_KEY，和月亮同方位），
  云井的光柱（DB，仰 75°）从左下落在「玄奘」叶上，水下透出深潭的青光，画面里没有月亮倒影；扫过的叶子又暗回去
  python f7bend25.py [SS]   SS 超采样（默认 1.5 → 2880×1620，约 1 分钟；1.0 快速看）
输出 out25/f7bend_raw.png（1920×1080，不带字）+ f7bend_info.json（标签、批注用的屏幕坐标，1920 宽）；
标签、字幕、批注在 f7bend25_notes.py。
"""
import os, sys, time, math, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); os.chdir(HERE)
import numpy as np, cv2
from core import *
from clouds import fbm_tile
from frames3 import dew, ENT, GREY, MOONC, mixc
from frames2 import paste_rgba
from frames import bokeh
from bird import kingfisher_top
from lotus2 import lotus_bloom2
import m8

SS = float(sys.argv[1]) if len(sys.argv) > 1 else 1.5
T = 40.0
OUTD = os.path.join(HERE, 'out25'); os.makedirs(OUTD, exist_ok=True)
t0 = time.time()
W, H = int(1920 * SS), int(1080 * SS); sc = SS
SCN = json.load(open(os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2previz', 'scene.json'), encoding='utf-8'))
U = SCN['m_per_u']

# ---------------------------------------------------------------- camera (m8 40 s) and the lights, in screen axes (x right, y down, z up)
cam = m8.Cam(T)
def P2(p):
    """m8 (s, l, y) metres -> screen px at this render's size"""
    d = np.asarray(p, float) - cam.pos; z = d @ cam.f
    return np.array([W / 2 + cam.F * SS * (d @ cam.r) / z, H / 2 - cam.F * SS * (d @ cam.u) / z])
def kpx(y=0.0): return cam.F * SS / (cam.pos[2] - y)                 # px per metre at height y (straight down)
def sl2scr(v):
    """m8 direction (s, l, y) -> screen axes"""
    v = np.asarray(v, float); return np.array([v @ cam.r, -(v @ cam.u), v[2]])
def w2sl(v):
    """previz world direction (x, y, z) -> m8 (s, l, y)"""
    s_, l_ = m8.world2sl(np.array([v[0]]), np.array([v[2]])); return np.array([s_[0], l_[0], v[1]])
LK3 = norm(w2sl(np.array(SCN['L_KEY']))); LK = norm(sl2scr(LK3))  # key light: the river bend's L_KEY, the moon's azimuth, 25 deg up
LB3 = norm(w2sl(-np.array(SCN['DB']))); LB = norm(sl2scr(LB3))      # the cloud-well beam, 75 deg up, from the lower left
HK = norm(LK + np.array([0.0, 0.0, 1.0]))
BEAMC = hexlin('#A9BCFF')
A_AMB, A_KEY, A_BEAM = 0.04, 0.75, 0.85
print('key light (screen) %s, beam %s' % (np.round(LK, 3), np.round(LB, 3)))

# ---------------------------------------------------------------- leaves, entities, relations (previz scene.json)
Lv = SCN['leaves']
LS_, LL_ = m8.world2sl(np.array(Lv['x']) * U, np.array(Lv['z']) * U)
LR = np.array(Lv['r']) * U; ENTF = np.array(Lv['ent'])
XZ = int(np.argmin(np.array(Lv['dT'])))
ST = SCN['stand']; LEAF_H, LEAF_R = ST['h'] * U, ST['r'] * U                # 1.05 m, 1.03 m
k0 = kpx(0.0)
C0 = P2([0.0, 0.0, 0.0])                                             # 玄奘's stalk on the water = the frame centre
NAME = {XZ: '玄奘', 707: '莫贺延碛', 296: '伊吾', 57: '玉门关', 526: '唐太宗', 801: '长安', 311: '瓜州'}
KIND = {XZ: 'P', 707: 'L', 296: 'L', 57: 'L', 526: 'P', 801: 'L', 311: 'L'}
REL = {707: dict(par=XZ, rel='独涉', I=1.0, front=1.0), 57: dict(par=XZ, rel='出关', I=0.9, front=1.0),
       311: dict(par=XZ, rel='', I=0.9, front=1.0),                  # 瓜州: one hop, just below the frame
       296: dict(par=707, rel='通往', I=0.34, front=0.58),
       526: dict(par=XZ, rel='召见', I=0.30, front=0.34, pruned=True), 801: dict(par=XZ, rel='出发', I=0.30, front=0.34, pruned=True)}
EDGES = [(a, b) for a, b, h in SCN['edges']]
for c_, r_ in REL.items(): assert (r_['par'], c_) in EDGES or (c_, r_['par']) in EDGES, (r_['par'], c_)
cen = {i: P2([LS_[i], LL_[i], 0.0]) for i in range(len(LS_))}
rad = {i: LR[i] * k0 for i in range(len(LS_))}
rad[XZ] = LEAF_R * k0                                                # its rim straight below, on the water

def rim_pt(i, toward):
    """the point on leaf i's rim (on the water) facing the point `toward`"""
    d = np.asarray(toward, float) - cen[i]; return cen[i] + d / np.linalg.norm(d) * rad[i]
TH = {c_: (rim_pt(r_['par'], cen[c_]), rim_pt(c_, cen[r_['par']])) for c_, r_ in REL.items()}   # thread: parent rim -> child rim

# ---------------------------------------------------------------- shadows of the raised things (玄奘's leaf 1.05 m, the lotus 0.78 m)
def put(dst, src, x0, y0, op):
    """dst[y0:, x0:] op= src, clipped to the frame (op: 'max' | 'mul' | 'add')"""
    h_, w_ = src.shape[:2]; Hh, Ww = dst.shape[:2]
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(Ww, x0 + w_), min(Hh, y0 + h_)
    if xa >= xb or ya >= yb: return
    s_ = src[ya - y0:yb - y0, xa - x0:xb - x0]
    if op == 'max': dst[ya:yb, xa:xb] = np.maximum(dst[ya:yb, xa:xb], s_)
    elif op == 'mul': dst[ya:yb, xa:xb] *= s_
    else: dst[ya:yb, xa:xb] += s_
SHK = np.zeros((H, W), np.float32); SHB = np.zeros((H, W), np.float32)   # shadow from the key light / from the beam, on the water plane
def cast(alpha, p3, amp_k, amp_b, blur):
    """a horizontal sprite at m8 point p3 (its alpha drawn at p3's height) casts onto the water along each light"""
    for L3, amp, dst, bl in ((LK3, amp_k, SHK, blur * 3.5), (LB3, amp_b, SHB, blur)):
        if amp <= 0: continue
        q = np.asarray(p3, float) - p3[2] / L3[2] * L3; qs = P2(q); f_ = k0 / kpx(p3[2])
        a = cv2.resize(alpha, (max(1, int(alpha.shape[1] * f_)), max(1, int(alpha.shape[0] * f_))), interpolation=cv2.INTER_AREA)
        a = cv2.GaussianBlur(a, (0, 0), bl * sc + 0.5) * amp
        put(dst, a, int(round(qs[0] - a.shape[1] / 2)), int(round(qs[1] - a.shape[0] / 2)), 'max')
rngX = np.random.default_rng(966)
RX = LEAF_R * kpx(LEAF_H); CX = P2([0.0, 0.0, LEAF_H])
LOT = np.array([1.4 * 0.96, -1.4 * 0.29, 0.78])                   # the pink lotus: F8w had it 0.8 m out under the standing leaf -> 1.4 m
FB = P2(LOT); RB = 0.25 * kpx(LOT[2])
rng = np.random.default_rng(25)
colb, alb, emb = lotus_bloom2(RB, sc, rng, open_frac=1.0, pod_glow=0.55)

# ---------------------------------------------------------------- water: dark, the 潭 glows cyan from below, the beam's pool and its column
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
dd = np.hypot(xx - C0[0], yy - C0[1])
n1 = cv2.resize(fbm_tile(256, 2.8, 7, kmin=2), (W, H)); n2 = cv2.resize(fbm_tile(512, 1.4, 8, kmin=20), (W, H))
deep = np.exp(-(dd / (7.5 * k0)) ** 2)
pool = np.exp(-(dd / (2.7 * k0)) ** 2)                              # the beam's inner core is 2.7 m across where it meets the water
hdr = (hexlin('#020B10') * (0.75 + 0.25 * np.tanh(n1))[..., None]).astype(np.float32)
hdr += hexlin('#0D5260') * ((0.08 + 0.20 * deep) * (0.85 + 0.15 * np.tanh(1.5 * n1)))[..., None]   # 深潭的青光
POOLW = hexlin('#9FE3F0') * (0.045 * pool * (0.8 + 0.2 * np.tanh(n1)))[..., None]                    # the beam lighting the water
bx_ = norm(LB[:2])                                                   # the beam column above the water, seen from above: a wedge
along = (xx - C0[0]) * bx_[0] + (yy - C0[1]) * bx_[1]; across = -(xx - C0[0]) * bx_[1] + (yy - C0[1]) * bx_[0]
wedge = smoothstep(0.3 * k0, 1.5 * k0, along) * np.exp(-(across / (0.13 * along + 0.9 * k0)) ** 2)
hdr += BEAMC * (0.010 * wedge)[..., None]
for rr_, a_ in ((2.3, 0.7), (3.1, 0.5), (4.0, 0.32), (5.0, 0.18)):     # the landing's ripples, 4 s on
    ring = np.exp(-((dd - rr_ * k0) / (2.0 * sc + 0.6)) ** 2); ringd = np.exp(-((dd - rr_ * k0 - 5 * sc) / (3.0 * sc + 0.6)) ** 2)
    side = 0.45 + 0.55 * np.clip(-((xx - C0[0]) * LK[0] + (yy - C0[1]) * LK[1]) / np.maximum(dd, 1), 0, 1)
    hdr += MOONC * (ring * a_ * 0.020 * side)[..., None]; hdr *= (1 - 0.18 * ringd * a_)[..., None]
Rs = 7.2 * k0                                                        # the sweep has passed; what it lit has gone dark again
band = np.exp(-((dd - Rs) / (16 * sc + 1)) ** 2)
sweep = (band + np.where(dd < Rs, np.exp(-(Rs - dd) / (90 * sc)), 0.0) * 0.22).astype(np.float32)
hdr += hexlin('#A8F0FF') * (np.exp(-((dd - Rs) / (5.0 * sc + 0.8)) ** 2) * 0.012 + band * 0.004)[..., None]

# ---------------------------------------------------------------- relation threads on the water (the light jumps rim -> rim)
def thread(hdr, a, b, col, amp, w=1.0):
    L_ = float(np.linalg.norm(b - a))
    if L_ < 2: return
    x0, y0 = int(max(0, min(a[0], b[0]) - 30 * sc)), int(max(0, min(a[1], b[1]) - 30 * sc))
    x1, y1 = int(min(W, max(a[0], b[0]) + 30 * sc)), int(min(H, max(a[1], b[1]) + 30 * sc))
    if x0 >= x1 or y0 >= y1: return
    X, Y = xx[y0:y1, x0:x1], yy[y0:y1, x0:x1]; u_ = (b - a) / L_
    t_ = np.clip(((X - a[0]) * u_[0] + (Y - a[1]) * u_[1]) / L_, 0, 1)
    d_ = np.hypot(X - a[0] - u_[0] * t_ * L_, Y - a[1] - u_[1] * t_ * L_)
    g = np.exp(-(d_ / (0.9 * w * sc + 0.3)) ** 2) + 0.12 * np.exp(-(d_ / (6.0 * w * sc)) ** 2)
    hdr[y0:y1, x0:x1] += col * (g * amp * (0.55 + 0.45 * t_))[..., None]
lit = set([XZ]) | set(REL)
inframe = lambda p, m=0: -m < p[0] < W + m and -m < p[1] < H + m
for a, b in EDGES:                                                   # the rest of the net: there, but not lit
    if {a, b} & lit and (a in REL and REL[a]['par'] == b or b in REL and REL[b]['par'] == a): continue
    if not (inframe(cen[a], 400 * sc) or inframe(cen[b], 400 * sc)): continue
    thread(hdr, rim_pt(a, cen[b]), rim_pt(b, cen[a]), hexlin('#7FD8E8'), 0.035, w=0.8)
for c_, r_ in REL.items():
    a, b = TH[c_]
    col = mixc(hexlin(ENT[KIND[c_]]), hexlin(GREY), 0.65) * 0.8 if r_.get('pruned') else hexlin(ENT[KIND[c_]])
    thread(hdr, a, b, col, (0.10 if r_.get('pruned') else 0.42) * r_['I'], w=0.9)

# ---------------------------------------------------------------- floating leaves (the previz's draw order: later on top)
def leaf_sprite(R, rng):
    """frames3.leaf_sprite (veins, wavy rim, cup, texture), keeping the normals (two lights here)"""
    pad = int(6 * sc) + 3; S = int(2 * R + 2 * pad) | 1
    yy_, xx_ = np.mgrid[0:S, 0:S].astype(np.float32); c = S / 2
    dx, dy = xx_ + 0.5 - c, yy_ + 0.5 - c
    ta = rng.uniform(0, np.pi); tilt = rng.uniform(0.0, 0.06); ca, sa = math.cos(ta), math.sin(ta)
    u, v = dx * ca + dy * sa, (-dx * sa + dy * ca) / (1 - tilt)
    r = np.hypot(u, v); th = np.arctan2(dy, dx); ph = rng.uniform(0, 6.283, 6); wv = 0.018
    edge = R * (1 + wv * np.sin(5 * th + ph[0]) + 0.6 * wv * np.sin(9 * th + ph[1]) + 0.4 * wv * np.sin(17 * th + ph[2]) + 0.25 * wv * np.sin(31 * th + ph[3]))
    alpha = np.clip((edge - r) / 1.1 + 0.5, 0, 1); rn = np.clip(r / edge, 0, 1.2)
    nv = int(rng.integers(19, 24)); vph = rng.uniform(0, 6.283); curl = rng.uniform(-0.25, 0.25)
    thv = th - curl * rn ** 2
    k_ = (thv - vph) * nv / (2 * np.pi); dperp = np.abs(k_ - np.round(k_)) * (2 * np.pi / nv) * r
    vw = (0.55 * sc + 0.3) * (1.25 - 0.7 * rn)
    v1 = smoothstep(vw + 0.6, vw - 0.4, dperp) * smoothstep(0.05, 0.09, rn)
    k2 = (thv - vph) * nv / np.pi + 0.5; d2 = np.abs(k2 - np.round(k2)) * (np.pi / nv) * r
    v2 = smoothstep(vw * 0.7 + 0.5, vw * 0.7 - 0.4, d2) * smoothstep(0.58, 0.72, rn) * 0.7
    veins = np.maximum(v1, v2) * smoothstep(1.0, 0.93, rn); navel = smoothstep(0.075, 0.04, rn)
    cup = rng.uniform(0.12, 0.45); lip = rng.uniform(0.0, 0.3)
    dh = 2 * cup * rn + 8 * lip * rn ** 7
    nx, ny = -dh * 0.9 * np.cos(th), -dh * 0.9 * np.sin(th); nn = np.sqrt(nx ** 2 + ny ** 2 + 1)
    tex = cv2.resize(fbm_tile(128, 2.6, int(rng.integers(0, 9999)), kmin=3), (S, S))
    return dict(S=S, alpha=alpha, veins=veins, navel=navel, rn=rn, th=th, N=np.stack([nx / nn, ny / nn, 1 / nn], -1), tex=tex, R=R)

def leaf_col(sp, rng, spot, old=False, shk=0.0, shb=0.0):
    """frames3.leaf_color, lit by the key light from the top of the frame + the beam's pool (spot, per pixel)"""
    rn = sp['rn']
    base = mixc(hexlin('#244A3B'), hexlin('#173630'), rng.uniform(0, 1))
    if rng.random() < 0.25: base = mixc(base, hexlin('#3B5631'), rng.uniform(0.2, 0.5))
    if rng.random() < 0.2: base = mixc(base, hexlin('#1C3E44'), rng.uniform(0.2, 0.5))
    alb = base[None, None] * np.ones_like(rn)[..., None]
    wb = (0.35 * np.clip(1 - rn, 0, 1) ** 1.5)[..., None]; alb = alb * (1 - wb) + hexlin('#466E77') * wb
    alb = alb * (0.88 + 0.12 * np.tanh(sp['tex']))[..., None]
    v = sp['veins'][..., None]; alb = alb * (1 - 0.45 * v) + hexlin('#5F917C') * (0.45 * v)
    nv = sp['navel'][..., None]; alb = alb * (1 - nv) + hexlin('#9DB596') * nv
    alb = alb * (1 - 0.3 * smoothstep(0.93, 1.0, rn))[..., None]
    if old:
        br = smoothstep(0.80, 0.99, rn + 0.06 * np.tanh(sp['tex'])); alb = alb * (1 - br[..., None]) + hexlin('#4F4224') * (br * 0.9)[..., None]
    N = sp['N']; lk = np.clip(N @ LK, 0, 1); lb = np.clip(N @ LB, 0, 1); hk = np.clip(N @ HK, 0, 1)
    kk = 1 - shk; kb = 1 - shb
    col = alb * (MOONC * (A_AMB + A_KEY * lk * kk)[..., None] + BEAMC * (A_BEAM * spot * lb * kb)[..., None])
    col += MOONC * ((hk ** 30 * 0.30 + hk ** 5 * 0.035) * (0.55 + 0.45 * (1 - rn)) * 0.05 * kk)[..., None]
    rim = smoothstep(0.90, 0.985, rn) * np.clip(-(np.cos(sp['th']) * LK[0] + np.sin(sp['th']) * LK[1]), 0, 1)
    col += MOONC * (rim * 0.03 * kk)[..., None]                       # the rims facing the key light catch it
    return col.astype(np.float32)

def place(sp, p):
    S = sp['S']; x0, y0 = int(round(p[0] - S / 2)), int(round(p[1] - S / 2))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + S), min(H, y0 + S)
    return x0, y0, xa, ya, xb, yb

emis = np.zeros_like(hdr)
info = dict(ent={}, names={}, threads={}, rel={})
def leaf_emission(i, sp, x0, y0, S):
    """glowing veins: 玄奘 pulses from its navel; a lit neighbour from where the thread reaches its rim (frames3.f7)"""
    vm = sp['veins'] * sp['alpha']; em = np.zeros((S, S, 3), np.float32)
    if i == XZ:
        ec = hexlin(ENT['P']); rr2 = np.clip(sp['rn'], 0, 1)
        pulse = (0.5 + 0.5 * np.cos(2 * np.pi * (rr2 * 2.6 - 0.15))) ** 6
        em += (vm * (0.55 + 0.45 * (1 - rr2)) * (1 + 1.3 * pulse) * 1.25)[..., None] * ec
        em += (sp['navel'] * sp['alpha'] * 2.5)[..., None] * ec + (sp['alpha'] * (1 - rr2) ** 2 * 0.05)[..., None] * ec
    elif i in REL:
        r_ = REL[i]; ec = hexlin(ENT[KIND[i]])
        if r_.get('pruned'): ec = mixc(ec, hexlin(GREY), 0.65) * 0.8
        cp = TH[i][1]; yy_, xx_ = np.mgrid[0:S, 0:S].astype(np.float32)
        de = np.hypot(xx_ + x0 - cp[0], yy_ + y0 - cp[1]); F = r_['front'] * 2 * sp['R']
        reach = smoothstep(F, F - 45 * sc, de)
        pulse = (0.5 + 0.5 * np.cos(2 * np.pi * (de / (0.55 * sp['R']) - 0.35))) ** 6
        flow = reach * (0.45 + 0.55 * np.exp(-de / (1.3 * sp['R']))) * (1 + 1.2 * pulse * (not r_.get('pruned')))
        em += (vm * flow * r_['I'] * 1.3)[..., None] * ec
        nav_on = smoothstep(F - 10 * sc, F - 60 * sc, float(np.linalg.norm(cen[i] - cp)))
        em += (sp['navel'] * sp['alpha'] * 2.2 * r_['I'] * nav_on)[..., None] * ec + (sp['alpha'] * reach * 0.03 * r_['I'])[..., None] * ec
        if r_.get('pruned'):
            em += ((vm * 0.06 + sp['navel'] * sp['alpha'] * 0.3) * sp['alpha'])[..., None] * hexlin(GREY)
            em += (smoothstep(0.90, 0.99, sp['rn']) * sp['alpha'] * 0.10)[..., None] * hexlin(GREY)
        em += (smoothstep(0.90, 0.99, sp['rn']) * sp['alpha'] * 0.10 * r_['I'])[..., None] * ec
    elif ENTF[i]:                                                    # an entity the question does not reach: just its dot
        em += (sp['navel'] * sp['alpha'] * 0.35)[..., None] * hexlin('#7FD8E8')
    else:                                                            # the sweep went past
        swp = np.zeros((S, S), np.float32); xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + S), min(H, y0 + S)
        swp[ya - y0:yb - y0, xa - x0:xb - x0] = sweep[ya:yb, xa:xb]
        em += ((vm * 0.08 + sp['alpha'] * 0.006 + sp['navel'] * sp['alpha'] * 0.25) * swp)[..., None] * hexlin('#A8F0FF')
    return em

# the standing leaf and the lotus throw their shadows first: long and faint toward the bottom (the key light is low), short toward
# the upper right inside the beam's pool; the pool's light on the water goes, the 潭's glow from below stays
spX = leaf_sprite(RX, rngX)
cast(spX['alpha'], [0.0, 0.0, LEAF_H], 0.35, 0.65, 4)
cast(alb, LOT, 0.25, 0.55, 3)
hdr += POOLW * (1 - SHB)[..., None]
order = [i for i in range(len(LS_)) if LR[i] > 0 and i != XZ and inframe(cen[i], rad[i] + 10 * sc)]
order = [i for i in order if not ENTF[i]] + [i for i in order if ENTF[i]]   # the entities' pads on top (positions as the previz)
print('floating leaves in frame', len(order))
cover = np.zeros((H, W), np.float32)
for i in order:
    lr_ = np.random.default_rng(1000 + i)
    sp = leaf_sprite(rad[i], lr_); S = sp['S']
    x0, y0, xa, ya, xb, yb = place(sp, cen[i])
    if xa >= xb or ya >= yb: continue
    sh_ = cv2.GaussianBlur(sp['alpha'], (0, 0), 3 * sc + 0.5)          # a soft contact shadow (the pad lies on the water)
    hdr[ya:yb, xa:xb] *= (1 - 0.45 * sh_[ya - y0:yb - y0, xa - x0:xb - x0])[..., None]
    def crop(m):
        z = np.zeros((S, S), np.float32); z[ya - y0:yb - y0, xa - x0:xb - x0] = m[ya:yb, xa:xb]; return z
    col = leaf_col(sp, lr_, crop(pool), old=(i not in lit and not ENTF[i] and lr_.random() < 0.09), shk=crop(SHK), shb=crop(SHB))
    dew(col, sp, lr_, sc, 0.35 + 0.65 * float(pool[int(np.clip(cen[i][1], 0, H - 1)), int(np.clip(cen[i][0], 0, W - 1))]),
        int(lr_.poisson(1.5 + 2.5 * (rad[i] / (100 * sc)))) if (i in lit or lr_.random() < 0.6) else 0)
    a = sp['alpha'][ya - y0:yb - y0, xa - x0:xb - x0, None]
    hdr[ya:yb, xa:xb] = hdr[ya:yb, xa:xb] * (1 - a) + col[ya - y0:yb - y0, xa - x0:xb - x0] * a
    emis[ya:yb, xa:xb] *= (1 - a)
    emis[ya:yb, xa:xb] += leaf_emission(i, sp, x0, y0, S)[ya - y0:yb - y0, xa - x0:xb - x0]
    cover[ya:yb, xa:xb] = np.maximum(cover[ya:yb, xa:xb], a[..., 0])
    if ENTF[i] or i in REL:
        info['ent'][str(i)] = [*(cen[i] / sc).tolist(), rad[i] / sc]
hdr += emis
print('water covered by pads in frame: %.0f%%' % (100 * cover.mean()))
for c_, r_ in REL.items():                                          # the light arriving at each lit rim
    cp = TH[c_][1]
    if not inframe(cp): continue
    ec = hexlin(ENT[KIND[c_]]); I = r_['I']
    amp = 0.9 * I if not r_.get('pruned') else 0.10
    add_star_sprite(hdr, cp[0], cp[1], ec, amp=amp, core=1.3 * sc + 0.4, halo=12 * sc, spikes=0.3 * I, spike_len=46 * sc * (0.5 + I), angle=math.radians(45))
    add_gauss(hdr, cp[0], cp[1], 26 * sc, ec, 0.10 * I)

# ---------------------------------------------------------------- 玄奘's standing leaf (1.05 m up: 8% bigger than at the water)
x0, y0, xa, ya, xb, yb = place(spX, CX); S = spX['S']
spot = np.zeros((S, S), np.float32); spot[ya - y0:yb - y0, xa - x0:xb - x0] = pool[ya:yb, xa:xb]
col = leaf_col(spX, rngX, spot * 1.15)
dew(col, spX, rngX, sc, 1.0, 9)
a = spX['alpha'][ya - y0:yb - y0, xa - x0:xb - x0, None]
hdr[ya:yb, xa:xb] = hdr[ya:yb, xa:xb] * (1 - a) + col[ya - y0:yb - y0, xa - x0:xb - x0] * a
hdr[ya:yb, xa:xb] += (leaf_emission(XZ, spX, x0, y0, S) * spX['alpha'][..., None])[ya - y0:yb - y0, xa - x0:xb - x0]
add_gauss(hdr, CX[0], CX[1], 1.6 * RX, hexlin(ENT['P']), 0.025)
info['ent'][str(XZ)] = [*(CX / sc).tolist(), RX / sc]

# ---------------------------------------------------------------- the pink lotus with the golden pod: off the rim, still upper left
# (F8w: 0.8 m from the leaf centre, under the standing leaf -> 1.4 m out; 0.78 m tall, ~0.5 m across, read by its golden halo)
hb_, wb_ = alb.shape
x0, y0 = int(round(FB[0] - wb_ / 2)), int(round(FB[1] - hb_ / 2))
paste_rgba(hdr, colb * 0.55, alb, x0, y0)
put(hdr, emb * 1.2, x0, y0, 'add')
add_gauss(hdr, FB[0], FB[1], 3.2 * RB, hexlin('#FFD27A'), 0.05)          # read by its golden halo
add_gauss(hdr, FB[0], FB[1], 1.0 * RB, hexlin('#FFD27A'), 0.10)
add_gauss(hdr, FB[0], FB[1], 2.0 * RB, hexlin('#FFB3CF'), 0.025)
info['lotus'] = (FB / sc).tolist(); info['lotus_r'] = RB / sc
# the bud on 莫贺延碛's pad has opened
u1 = (cen[707] - C0) / np.linalg.norm(cen[707] - C0)
BB = cen[707] + u1 * 0.45 * rad[707] + np.array([0, 6 * sc])
colu, alu, emu = lotus_bloom2(0.17 * kpx(0.3), sc, rng, open_frac=0.85)
hu, wu = alu.shape; x0, y0 = int(round(BB[0] - wu / 2)), int(round(BB[1] - hu / 2))
put(hdr, (1 - 0.5 * cv2.GaussianBlur(alu, (0, 0), 4 * sc + 1))[..., None], x0, y0 + int(14 * sc), 'mul')   # its short shadow
paste_rgba(hdr, colu * 0.5, alu, x0, y0)
put(hdr, emu * 0.9, x0, y0, 'add')
add_gauss(hdr, BB[0], BB[1], 30 * sc, hexlin('#FFB3CF'), 0.03)
info['bloom707'] = (BB / sc).tolist()

# ---------------------------------------------------------------- the kingfisher: wings folded, standing on 玄奘, facing the moon
fs_ = sl2scr([1.0, 0.0, 0.0]); ANG = math.degrees(math.atan2(fs_[1], fs_[0]))
BL = m8.BIRD_L * kpx(m8.Y0)
colk, alk, Mk, infk = kingfisher_top(BL, ANG, spread=0.0, fold=0.0, glow=0.8)
BC = P2([0.0, 0.0, m8.Y0]) + np.array([math.cos(math.radians(ANG)), math.sin(math.radians(ANG))]) * (-0.06 * BL)
bx0, by0 = int(round(BC[0] - infk['center'][0])), int(round(BC[1] - infk['center'][1]))
off = -LB[:2] / LB[2] * 0.15 * kpx(LEAF_H)                          # it stands 0.15 m above the leaf: a short contact shadow (beam)
put(hdr, (1 - 0.7 * cv2.GaussianBlur(alk, (0, 0), 3 * sc + 1))[..., None], int(bx0 + off[0]), int(by0 + off[1]), 'mul')
halo = np.clip(cv2.GaussianBlur(alk, (0, 0), 6 * sc + 1) - alk * 0.9, 0, 1)
put(hdr, halo[..., None] * hexlin('#FFC46B') * 0.06, bx0, by0, 'add')
paste_rgba(hdr, colk * 0.62, alk, bx0, by0)
add_gauss(hdr, BC[0], BC[1], 0.5 * BL, BEAMC, 0.02)
hd_ = BC + np.array([math.cos(math.radians(ANG)), math.sin(math.radians(ANG))]) * 0.45 * BL
info['bird'] = (BC / sc).tolist(); info['bird_head'] = (hd_ / sc).tolist(); info['bird_ang'] = ANG

# ---------------------------------------------------------------- fireflies, a little near bokeh, mist toward the corners
for j in range(16):
    x_, y_ = rng.uniform(0, W), rng.uniform(0, H)
    if math.hypot(x_ - C0[0], y_ - C0[1]) < 330 * sc: continue
    add_gauss(hdr, x_, y_, 1.2 * sc + 0.3, hexlin('#E9FFB8'), 1.4); add_gauss(hdr, x_, y_, 9 * sc, hexlin('#C8FF8A'), 0.05)
for (bx1, by1, br_, a_) in ((150, 120, 52, 0.020), (1800, 960, 70, 0.016), (1660, 120, 36, 0.020), (300, 1010, 44, 0.018)):
    bokeh(hdr, bx1 * sc, by1 * sc, br_ * sc, hexlin('#D8FFB0'), amp=a_, rim=0.45)
mist = cv2.resize(fbm_tile(256, 3.0, 31, kmin=2), (W, H))
m_ = smoothstep(0.0, 1.4, mist) * smoothstep(380 * sc, 900 * sc, dd)
hdr = hdr * (1 - 0.35 * m_)[..., None] + MOONC * (0.010 * m_)[..., None]
print('overlays %.1fs' % (time.time() - t0), flush=True)
hdr = bloom(hdr, 0.7)
disp = finish(hdr, bg_top='#040B0C', bg_bot='#06100F', vignette=0.30, seed=7)
out = cv2.resize(disp, (1920, 1080), interpolation=cv2.INTER_AREA) if W != 1920 else disp
save(out, os.path.join(OUTD, 'f7bend_raw.png'))

# ---------------------------------------------------------------- screen points for the labels / notes (1920 wide)
for c_, r_ in REL.items():
    a, b = TH[c_]; info['threads'][NAME[c_]] = [(a / sc).tolist(), (b / sc).tolist()]; info['rel'][NAME[c_]] = r_['rel']
info['names'] = {NAME[i]: str(i) for i in NAME}
info.update(centre=(C0 / sc).tolist(), xz_r=RX / sc, k0=k0 / sc, sweep_r=Rs / sc, beam_dir=bx_.tolist(), unconnected=['303', '379'],
            cam=dict(mm=m8.vf2mm(cam.vf), h=float(cam.pos[2]), frame_m=[1920 / (k0 / sc), 1080 / (k0 / sc)], key_light=LK.tolist(), beam=LB.tolist()))
json.dump(info, open(os.path.join(OUTD, 'f7bend_info.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('done %.1fs' % (time.time() - t0))
