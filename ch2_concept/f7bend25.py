#!/usr/bin/env python3
"""
第 25 轮 · F7 0:40 荷塘蔓延，按河湾重出（程序化粗渲，正俯视）。预演管运动与时序，光、色、大小、层次跟关键帧：
- 机位 m8.Cam(40.0)：正俯视、28 mm、离水 14.05 m，画面 18.1 × 10.2 m（水面上 1 m ≈ 106 px），画面上方 = 月亮方向（方位 26°）
- 叶子、实体、关系线取 public/ch2previz/scene.json（第 25 轮挪过入水点上的两片叶）。名字：707 莫贺延碛（一跳，开花）、
  296 伊吾（二跳，淡）、57 玉门关（一跳）、526 唐太宗 / 801 长安（剪掉：亮一下就灭）、311 瓜州（一跳，在画面下方外）
- 水下取预演 seg8（茎、藕、水里的月光柱），按斯涅尔折射和水深衰减画；藕只画光照得到的（光斑底下几节 +「玄奘」那节）
- 光与色按关键帧：深蓝绿的水，叶子靠明暗和水分开；主光取 L_KEY 的方位（= 月亮）、仰 40°；云井的光柱（DB）在「玄奘」
  周围落成一圈有边的光斑；荷花直径约 150 px，当第二焦点。叶子、荷花、翠鸟的画法沿用旧 F7（frames3.py）
  python f7bend25.py [SS]   SS 超采样（默认 1.5 → 2880×1620，约 25 秒；1.0 快速看）
  F7_DEBUG=1 另存叶子遮罩 out25/f7bend_cover.png；F7_NO_RODS=1 / F7_NO_OU=1 / F7_NO_OUFACE=1 去掉茎和藕 / 藕 / 断面的光（A/B）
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
_lk = norm(w2sl(np.array(SCN['L_KEY']))); _lh = norm(np.array([_lk[0], _lk[1], 0.0]))
EL_K = math.radians(40.0)                                            # key light: L_KEY's azimuth (= the moon's), raised from 25 to 40 deg for the
LK3 = _lh * math.cos(EL_K) + np.array([0.0, 0.0, 1.0]) * math.sin(EL_K); LK = norm(sl2scr(LK3))   # pads' modelling (the old F7 had 45)
LB3 = norm(w2sl(-np.array(SCN['DB']))); LB = norm(sl2scr(LB3))      # the cloud-well beam, 75 deg up, from the lower left
HK = norm(LK + np.array([0.0, 0.0, 1.0])); HB = norm(LB + np.array([0.0, 0.0, 1.0]))
BEAMC = hexlin('#DCEBFF')                                            # cool white: the lit pads stay green
A_AMB, A_KEY, A_BEAM = 0.25, 1.10, 0.95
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
LOT = np.array([1.7 * 0.96, -1.7 * 0.29, 0.78])                   # the pink lotus, upper left of 玄奘 just off its rim (F8w: 0.8 m, under it)
FB = P2(LOT); RB = 75.0 * sc                                         # size per the keyframe, not the previz: ~150 px across, the second focus
rng = np.random.default_rng(25)
colb, alb, emb = lotus_bloom2(RB, sc, rng, open_frac=1.0, pod_glow=0.55)

# ---------------------------------------------------------------- the water, bottom up: we look down into 4.6 m of clear, glowing water
# (the 潭 under 玄奘 = the uw9 hall): its floor and the 藕 on it, the stems going down from every pad, the moon shafts in it
# (previz seg8: stems / roots / shafts / face), all refracted at the flat surface and fading with the water they are seen through
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
COVER = np.zeros((H, W), np.float32)                                 # everything that sits on the water (pads, standing leaf, lotus)
DBG, NO_RODS = os.environ.get('F7_DEBUG') == '1', os.environ.get('F7_NO_RODS') == '1'   # F7_DEBUG: dump COVER; F7_NO_RODS: no 藕 / stems (A/B)
dd = np.hypot(xx - C0[0], yy - C0[1])
n1 = cv2.resize(fbm_tile(256, 2.8, 7, kmin=2), (W, H))
n3 = cv2.resize(fbm_tile(256, 1.6, 9, kmin=3), (W, H))
SPR = 2.6 * k0                                                       # the cloud-well beam lands on 玄奘: a round spot with a visible edge
pool = (smoothstep(SPR + 0.22 * k0, SPR - 0.22 * k0, dd) * (0.85 + 0.15 * np.exp(-(dd / (1.6 * k0)) ** 2))).astype(np.float32)
LITP0 = np.exp(-(dd / (5.6 * k0)) ** 2)
S8 = SCN['seg8']; NW, HC, DEPTH, SIG = 1.333, float(cam.pos[2]), m8.DEPTH, 0.26   # SIG: attenuation per metre (it glows, not muddy)
def P2v(q):
    d = np.asarray(q, float) - cam.pos; z = d @ cam.f
    return np.stack([W / 2 + cam.F * SS * (d @ cam.r) / z, H / 2 - cam.F * SS * (d @ cam.u) / z], -1)
def w2sl3(q):
    """previz world point (u) -> m8 (s, l, y) metres"""
    s_, l_ = m8.world2sl(np.array([q[0] * U]), np.array([q[2] * U])); return np.array([s_[0], l_[0], q[1] * U])
def seen(p):
    """m8 points under the water -> (screen px, metres of water on the view ray, radial shrink): refracted at the surface (Snell)"""
    p = np.atleast_2d(np.asarray(p, float)); rq = np.hypot(p[:, 0], p[:, 1]); d = np.clip(-p[:, 2], 0, None)
    rx = rq * HC / (HC + d / NW)
    for _ in range(6):
        s2 = rx / np.hypot(rx, HC) / NW; c2 = np.sqrt(1 - s2 * s2)
        rx = rx - (rx + d * s2 / c2 - rq) / (1 + d * HC * HC / ((rx * rx + HC * HC) ** 1.5 * NW * c2 ** 3))
    s2 = rx / np.hypot(rx, HC) / NW; kq = np.where(rq > 1e-9, rx / np.maximum(rq, 1e-9), 1.0)
    return P2v(np.stack([p[:, 0] * kq, p[:, 1] * kq, np.zeros(len(p))], 1)), d / np.sqrt(1 - s2 * s2), kq
rs = dd / k0; s2p = rs / np.hypot(rs, HC) / NW
Tf = np.exp(-SIG * DEPTH / np.sqrt(1 - s2p ** 2)).astype(np.float32)   # what is left of the floor's light (~0.3)
Tf3 = np.exp(-np.array([0.40, 0.22, 0.19], np.float32)[None, None] * (DEPTH / np.sqrt(1 - s2p ** 2))[..., None]).astype(np.float32)   # water eats red first: the deep goes teal
glow = (0.08 + 0.92 * np.exp(-(dd / (3.4 * k0)) ** 2)) * (0.85 + 0.15 * np.tanh(1.5 * n1))   # the 潭's glow: where the beam goes down
HZ = hexlin('#0E5866') * 0.17
# the floor: dark mud, a little light where the beam lands; the 藕 lying on it (pale, lit by the glow), 玄奘's brightest
from uw9 import caustic_tile
from uw9r import tsamp
CAU, CT = caustic_tile(512, 4.0, 14)
Rm = np.array([[cam.r[0], cam.r[1]], [-cam.u[0], -cam.u[1]]])          # screen offset / k0 = Rm @ (s, l) on the water plane
sl_ = np.linalg.solve(Rm, np.stack([(xx - W / 2).ravel(), (yy - H / 2).ravel()]) / k0).reshape(2, H, W)
s2f = rs / np.hypot(rs, HC) / NW; grow = np.where(rs > 1e-6, (rs + DEPTH * s2f / np.sqrt(1 - s2f ** 2)) / np.maximum(rs, 1e-6), 1.0)
cau = tsamp(CAU, sl_[0] * grow, sl_[1] * grow, CT).reshape(H, W).astype(np.float32)   # where each pixel's ray meets the floor
foot = np.zeros((H, W), np.float32)
for row in S8['shafts']:
    e_ = w2sl3(row[3:6]); es, ep, ek = seen(e_[None]); rr_ = 1.6 * row[6] * U * k0 * float(ek[0])
    foot += np.exp(-((xx - es[0, 0]) ** 2 + (yy - es[0, 1]) ** 2) / (2 * rr_ * rr_)) * row[7] / 0.18
FLc = (hexlin('#2A2418') * (0.020 + 0.08 * pool + 0.010 * np.tanh(n3) + (0.010 + 0.06 * pool + 0.05 * foot) * cau)[..., None]).astype(np.float32)
FA = np.zeros((H, W), np.float32); FLo = np.zeros((H, W, 3), np.float32)
def capsule(q0, q1, r_, col, lift=1.0, node=0.75, seed=0):
    """a 藕 on the floor: jointed (sections ~0.75 m pinch where they meet), a slight bend, uneven thickness"""
    rr = np.random.default_rng(seed)
    q0, q1 = np.asarray(q0, float), np.asarray(q1, float); Lr = float(np.linalg.norm(q1 - q0)); ns = max(1, int(round(Lr / node)))
    side = norm(np.cross(q1 - q0, [0.0, 0.0, 1.0])); bend = rr.uniform(-0.08, 0.08)
    m = np.zeros((H, W), np.uint8)
    for k_ in range(ns):
        ta, tb = k_ / ns + (0.05 / Lr if k_ else 0.0), (k_ + 1) / ns - (0.05 / Lr if k_ < ns - 1 else 0.0)
        ts = np.linspace(ta, tb, 6)
        scr, path, kq = seen(q0[None] + (q1 - q0)[None] * ts[:, None] + side[None] * (bend * np.sin(np.pi * ts))[:, None])
        wpx = max(2, int(round(2 * r_ * rr.uniform(0.85, 1.1) * k0 * float(kq.mean()))))
        cv2.polylines(m, [np.round(scr * 4).astype(np.int32)], False, 255, wpx, cv2.LINE_AA, 2)
    a = cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), 0.8 * sc + 0.5)
    FLo[:] = FLo * (1 - a[..., None]) + (col * lift) * a[..., None]
    np.maximum(FA, a, out=FA)
SKN = hexlin('#CDB98F')
# the 藕 are seen only where light reaches the floor: under the beam's spot round 玄奘 (a few, partly), and 玄奘's own, where the guide
# beam lands (the one page we will read). The rest stay in the dark. 4.6 m down: low contrast, soft, half buried in silt, jointed
NO_OU = NO_RODS or os.environ.get('F7_NO_OU') == '1'                # F7_NO_OU: no 藕 at all (A/B)
FACE = w2sl3(S8['face']); FN = norm(w2sl(np.array(S8['face_n']))); FR_ = S8['face_r'] * U
lit_ou = []
for j, row in enumerate(S8['roots']):
    q0, q1 = w2sl3(row[0:3]), w2sl3(row[3:6]); ms_, _, _ = seen((0.5 * (q0 + q1))[None])
    dm = float(np.hypot(ms_[0, 0] - C0[0], ms_[0, 1] - C0[1]))
    if dm < 1.15 * SPR: lit_ou.append((dm, j, q0, q1, row[6] * U))
lit_ou.sort(key=lambda t: t[0])
for dm, j, q0, q1, r_ in ([] if NO_OU else lit_ou[:6]):
    capsule(q0, q1, r_, SKN * 0.025 * (1 - 0.5 * dm / (1.15 * SPR)), seed=j)   # faint, fading toward the spot's edge
if not NO_OU: capsule(FACE, FACE - FN * S8['root_len'] * U, FR_, SKN * 0.04, seed=966)   # 玄奘's: the guide beam lands on it
print('藕 in the light: %d (of %d under the spot) + 玄奘\'s' % (0 if NO_OU else min(6, len(lit_ou)), len(lit_ou)))
FA = FA * smoothstep(-0.4, 0.5, cv2.resize(fbm_tile(256, 1.8, 47, kmin=3), (W, H)))   # silt eats into them: never a whole outline
FLo = cv2.GaussianBlur(FLo, (0, 0), 4.5 * sc + 0.5); FA = cv2.GaussianBlur(FA, (0, 0), 4.5 * sc + 0.5)   # 4.6 m down: soft
hdr = (HZ[None, None] * glow[..., None] * (1 - Tf[..., None]) + (FLc * (1 - FA[..., None]) + FLo * FA[..., None]) * Tf3 * 1.1).astype(np.float32)
WB = (np.array([0.0062, 0.0152, 0.0166], np.float32)[None, None] * (0.9 + 0.1 * np.tanh(n3))[..., None]).astype(np.float32)
hdr += WB                                                            # the water's own deep blue-green (the old F7's), not a lift of the pads
fs_, fp_, _ = seen(FACE[None]); FS = fs_[0]                          # its face, about to be read: a faint glow leaks through (F8a)
if not NO_OU and os.environ.get('F7_NO_OUFACE') != '1':        # F7_NO_OUFACE: the 藕 without their cut-face glow (A/B)
    add_gauss(hdr, FS[0], FS[1], 18 * sc, hexlin(ENT['P']), 0.0035); add_gauss(hdr, FS[0], FS[1], 5 * sc, hexlin('#DFF8FF'), 0.0045)
# the stems: from every pad straight down to its 藕; seen from above they lean in toward the centre and fade into the glow
STC = hexlin('#16302A')
for row in (S8['stems'] if not NO_RODS else []):
    a3, b3 = w2sl3(row[0:3]), w2sl3(row[3:6])
    pts = a3[None] + (b3 - a3)[None] * np.linspace(0, 1, 26)[:, None]
    scr, path, kq = seen(pts)
    if not ((scr[:, 0] > -40) & (scr[:, 0] < W + 40) & (scr[:, 1] > -40) & (scr[:, 1] < H + 40)).any(): continue
    trs = np.exp(-SIG * path).astype(np.float32)
    x0, y0 = int(max(0, scr[:, 0].min() - 10 * sc)), int(max(0, scr[:, 1].min() - 10 * sc))
    x1, y1 = int(min(W, scr[:, 0].max() + 10 * sc)), int(min(H, scr[:, 1].max() + 10 * sc))
    if x0 >= x1 or y0 >= y1: continue
    X, Y = xx[y0:y1, x0:x1], yy[y0:y1, x0:x1]
    dmin = np.full(X.shape, 1e9, np.float32); trp = np.zeros(X.shape, np.float32)
    for j in range(len(pts) - 1):                                    # one pass over the whole line: no beads where segments meet
        p0, p1 = scr[j], scr[j + 1]; v_ = p1 - p0; L_ = max(float(np.linalg.norm(v_)), 1e-3); u_ = v_ / L_
        t_ = np.clip(((X - p0[0]) * u_[0] + (Y - p0[1]) * u_[1]) / L_, 0, 1)
        d_ = np.hypot(X - p0[0] - u_[0] * t_ * L_, Y - p0[1] - u_[1] * t_ * L_)
        m_ = d_ < dmin; dmin[m_] = d_[m_]; trp[m_] = (trs[j] + (trs[j + 1] - trs[j]) * t_)[m_]
    wpx = (2.2 + 1.6 * trp) * sc
    al_ = (np.clip((wpx - dmin) / (0.8 * sc + 0.6) + 0.5, 0, 1) * (0.35 + 0.4 * trp))[..., None]
    sub = hdr[y0:y1, x0:x1]
    col = STC * trp[..., None] * 0.7 + sub * (1 - 0.7 * trp[..., None])   # deeper: more of the water in front of it
    rimc = HZ * 2.6 * (0.3 + 0.7 * glow[y0:y1, x0:x1, None]) * (np.exp(-((dmin - wpx * 0.65) / (0.9 * sc + 0.4)) ** 2) * trp)[..., None]
    hdr[y0:y1, x0:x1] = sub * (1 - al_) + col * al_ + rimc * al_
# the moon shafts in the water (previz seg8): pale streaks from where the moon gets through to the floor; the first one is the
# brightest, the one that lands on 玄奘's 藕 (F8a); motes drift in them
SHC = hexlin('#BFD6FF')
shaft_pts = []
for j, row in enumerate(S8['shafts']):
    top, end = w2sl3(row[0:3]), w2sl3(row[3:6]); wdt = row[6] * U; a0 = row[7] * (2.4 if j == 0 else 0.6)
    pts = top[None] + (end - top)[None] * np.linspace(0, 1, 70)[:, None]
    scr, path, kq = seen(pts)
    for (x, y), pl, kk in zip(scr, path, kq):
        if not (-80 * sc < x < W + 80 * sc and -80 * sc < y < H + 80 * sc): continue
        add_gauss(hdr, x, y, 0.35 * wdt * k0 * kk, SHC, 0.024 * a0 * float(np.exp(-SIG * pl)))
    shaft_pts.append((top, end, wdt))
rngm = np.random.default_rng(31)
M3 = np.stack([rngm.uniform(-10, 10, 380), rngm.uniform(-10, 10, 380), -rngm.uniform(0.3, DEPTH - 0.3, 380)], 1)
lt = np.zeros(len(M3))
for top, end, wdt in shaft_pts:                                    # how much shaft light each mote sits in
    v = end - top; t_ = np.clip(((M3 - top) @ v) / (v @ v), 0, 1); dq = np.linalg.norm(M3 - (top + t_[:, None] * v), axis=1)
    lt += np.exp(-(dq / (0.9 * wdt + 0.15)) ** 2)
lt += 0.6 * np.exp(-(np.hypot(M3[:, 0], M3[:, 1]) / 2.7) ** 2) + 0.08
ms, mp, mk = seen(M3)
for (x, y), pl, l_ in zip(ms, mp, lt):
    if 0 <= x < W and 0 <= y < H and l_ > 0.12:
        add_gauss(hdr, x, y, (0.6 + 0.5 * rngm.random()) * sc + 0.3, hexlin('#D8F2FF'), 0.55 * min(l_, 1.5) * float(np.exp(-SIG * pl)))
POOLW = hexlin('#9FE3F0') * (0.011 * pool * (0.8 + 0.2 * np.tanh(n1)))[..., None]                    # the beam lighting the water
bx_ = norm(LB[:2])                                                   # the beam's direction on screen (for the notes)
for rr_, a_ in ((2.3, 0.7), (3.1, 0.5), (4.0, 0.32), (5.0, 0.18)):     # the landing's ripples, 4 s on
    ring = np.exp(-((dd - rr_ * k0) / (2.0 * sc + 0.6)) ** 2); ringd = np.exp(-((dd - rr_ * k0 - 5 * sc) / (3.0 * sc + 0.6)) ** 2)
    side = 0.45 + 0.55 * np.clip(-((xx - C0[0]) * LK[0] + (yy - C0[1]) * LK[1]) / np.maximum(dd, 1), 0, 1)
    hdr += MOONC * (ring * a_ * 0.020 * side)[..., None]; hdr *= (1 - 0.18 * ringd * a_)[..., None]
Rs = 7.2 * k0                                                        # the sweep has passed; what it lit has gone dark again
band = np.exp(-((dd - Rs) / (16 * sc + 1)) ** 2)
sweep = (band + np.where(dd < Rs, np.exp(-(Rs - dd) / (90 * sc)), 0.0) * 0.22).astype(np.float32)
hdr += hexlin('#A8F0FF') * (np.exp(-((dd - Rs) / (5.0 * sc + 0.8)) ** 2) * 0.012 + band * 0.004)[..., None]
# glints on the small waves: the beam (75 deg up) makes the water round 玄奘 glitter; the low key light leaves sparse sparks, more
# toward the top of the frame where it comes from (the slope a wave needs to send it up to us is smaller there)
ng = cv2.resize(fbm_tile(1024, 0.6, 61, kmin=60), (W, H), interpolation=cv2.INTER_CUBIC)
ng2 = cv2.resize(fbm_tile(1024, 0.6, 62, kmin=60), (W, H), interpolation=cv2.INTER_CUBIC)
gl_b = smoothstep(2.6, 3.3, ng) * pool * (0.6 + 0.4 * smoothstep(-0.5, 1.0, n1))
gl_k = smoothstep(2.9, 3.6, ng2) * (0.10 + 0.55 * smoothstep(H * 1.05, -0.1 * H, yy)) * (0.3 + 0.7 * LITP0)
gl_b = cv2.GaussianBlur(gl_b, (0, 0), sigmaX=1.3 * sc, sigmaY=0.5 * sc)                  # little dashes on the waves, not stars
gl_k = cv2.GaussianBlur(gl_k, (0, 0), sigmaX=0.5 * sc, sigmaY=1.6 * sc)                  # stretched toward the light
hdr += BEAMC * (gl_b * 1.4)[..., None] + MOONC * (gl_k * 0.45)[..., None]

# ---------------------------------------------------------------- relation threads on the water (the light jumps rim -> rim)
def thread(hdr, a, b, col, amp, w=1.0, fade=(0.55, 1.0)):
    L_ = float(np.linalg.norm(b - a))
    if L_ < 2: return
    x0, y0 = int(max(0, min(a[0], b[0]) - 30 * sc)), int(max(0, min(a[1], b[1]) - 30 * sc))
    x1, y1 = int(min(W, max(a[0], b[0]) + 30 * sc)), int(min(H, max(a[1], b[1]) + 30 * sc))
    if x0 >= x1 or y0 >= y1: return
    X, Y = xx[y0:y1, x0:x1], yy[y0:y1, x0:x1]; u_ = (b - a) / L_
    t_ = np.clip(((X - a[0]) * u_[0] + (Y - a[1]) * u_[1]) / L_, 0, 1)
    d_ = np.hypot(X - a[0] - u_[0] * t_ * L_, Y - a[1] - u_[1] * t_ * L_)
    g = np.exp(-(d_ / (0.9 * w * sc + 0.3)) ** 2) + 0.12 * np.exp(-(d_ / (6.0 * w * sc)) ** 2)
    hdr[y0:y1, x0:x1] += col * (g * amp * (fade[0] + (fade[1] - fade[0]) * t_))[..., None]
lit = set([XZ]) | set(REL)
inframe = lambda p, m=0: -m < p[0] < W + m and -m < p[1] < H + m
for a, b in EDGES:                                                   # the rest of the net: there, but not lit
    if {a, b} & lit and (a in REL and REL[a]['par'] == b or b in REL and REL[b]['par'] == a): continue
    if not (inframe(cen[a], 400 * sc) or inframe(cen[b], 400 * sc)): continue
    thread(hdr, rim_pt(a, cen[b]), rim_pt(b, cen[a]), hexlin('#7FD8E8'), 0.035, w=0.8)
for c_, r_ in REL.items():
    a, b = TH[c_]
    col = mixc(hexlin(ENT[KIND[c_]]), hexlin(GREY), 0.65) * 0.8 if r_.get('pruned') else hexlin(ENT[KIND[c_]])
    thread(hdr, a, b, col, (0.16 if r_.get('pruned') else 0.50) * r_['I'], w=0.9, fade=(1.0, 0.45))
    if not r_.get('pruned'):                                         # light beads riding out along it
        for tb in (0.22, 0.48, 0.74):
            q_ = a + (b - a) * tb; add_gauss(hdr, q_[0], q_[1], 1.6 * sc + 0.4, col, 0.9 * r_['I'] * (1.1 - 0.6 * tb))
            add_gauss(hdr, q_[0], q_[1], 7 * sc, col, 0.05 * r_['I'])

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

def leaf_col(sp, rng, spot, old=False, shk=0.0, shb=0.0, litp=1.0):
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
    N = sp['N']; lk = np.clip(N @ LK, 0, 1); lb = np.clip(N @ LB, 0, 1); hk = np.clip(N @ HK, 0, 1); hb = np.clip(N @ HB, 0, 1)
    kk = (1 - shk) * litp; kb = 1 - shb
    col = alb * (MOONC * (A_AMB * litp + A_KEY * lk * kk)[..., None] + BEAMC * (A_BEAM * spot * lb * kb)[..., None])
    col += MOONC * ((hk ** 30 * 0.30 + hk ** 5 * 0.035) * (0.55 + 0.45 * (1 - rn)) * 0.05 * kk)[..., None]
    rim = smoothstep(0.90, 0.985, rn) * np.clip(-(np.cos(sp['th']) * LK[0] + np.sin(sp['th']) * LK[1]), 0, 1)
    col += MOONC * (rim * 0.035 * kk)[..., None]                      # the margin on the shadow side curls up and catches the sky
    rlit = smoothstep(0.88, 0.99, rn) * np.clip((np.cos(sp['th']) * LK[0] + np.sin(sp['th']) * LK[1]) / np.hypot(LK[0], LK[1]), 0, 1) ** 1.5
    col += MOONC * (rlit * 0.07 * kk)[..., None]                      # the edge toward the light: a thin bright rim
    col += MOONC * (sp['veins'] * (0.02 + 0.07 * lk) * kk)[..., None]     # the raised veins catch it too
    col += MOONC * ((hb ** 260 * 0.16) * spot * kb)[..., None]          # a crisp waxy highlight, only in the spot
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
        em += ((vm * 0.06 + sp['alpha'] * 0.004 + sp['navel'] * sp['alpha'] * 0.20) * swp)[..., None] * hexlin('#A8F0FF')
    return em

# the standing leaf and the lotus throw their shadows first: long and faint toward the bottom (the key light is low), short toward
# the upper right inside the beam's pool; the pool's light on the water goes, the 潭's glow from below stays
spX = leaf_sprite(RX, rngX)
cast(spX['alpha'], [0.0, 0.0, LEAF_H], 0.50, 0.80, 4)
cast(alb, LOT, 0.25, 0.55, 3)
hdr += POOLW * (1 - SHB)[..., None]
LITP = (0.62 + 0.38 * LITP0).astype(np.float32)   # a pool of light round 玄奘; the far pads go dark
# young pads (荷钱), fallen petals, duckweed: in the open water only (not over the previz pads, the threads, or 玄奘's ring)
def free_at(q, r_, pad=0.06):
    if np.hypot(q[0], q[1]) < 1.75 + r_: return False
    if (np.hypot(LS_ - q[0], LL_ - q[1]) < LR + r_ + pad).any(): return False
    p_ = P2([q[0], q[1], 0.0])
    if not inframe(p_, -12 * sc): return False
    for c_, r2 in REL.items():
        a_, b_ = TH[c_]; v_ = b_ - a_; t_ = np.clip(((p_ - a_) @ v_) / (v_ @ v_), 0, 1)
        if np.linalg.norm(p_ - (a_ + t_ * v_)) < r_ * k0 + 14 * sc: return False
    return True
rngy = np.random.default_rng(40); young = []; nb_ = [i for i in range(len(LS_)) if LR[i] > 0 and abs(LS_[i]) < 6.5 and abs(LL_[i]) < 10.5]
while len(young) < 28:                                              # they sprout beside the old pads, in little groups
    j_ = nb_[int(rngy.integers(len(nb_)))]; a_ = rngy.uniform(0, 2 * np.pi); r_ = rngy.uniform(0.08, 0.30)
    q = np.array([LS_[j_], LL_[j_]]) + (LR[j_] + r_ + rngy.uniform(0.04, 0.45)) * np.array([math.cos(a_), math.sin(a_)])
    if free_at(q, r_) and all(np.hypot(q[0] - y_[0], q[1] - y_[1]) > r_ + y_[2] + 0.04 for y_ in young): young.append((q[0], q[1], r_))
for (qs, ql, r_) in young:
    lr_ = np.random.default_rng(int(1e4 + 997 * qs + ql * 13) % 2 ** 31)
    sp = leaf_sprite(r_ * k0, lr_); S = sp['S']; pc = P2([qs, ql, 0.0]); sp['veins'] = sp['veins'] * 0.35   # young: faint veins
    sp['alpha'] = cv2.GaussianBlur(sp['alpha'], (0, 0), 0.7 * sc)
    x0, y0, xa, ya, xb, yb = place(sp, pc)
    if xa >= xb or ya >= yb: continue
    zc = np.zeros((S, S), np.float32); zl = zc.copy(); zl[ya - y0:yb - y0, xa - x0:xb - x0] = LITP[ya:yb, xa:xb]
    zp = zc.copy(); zp[ya - y0:yb - y0, xa - x0:xb - x0] = pool[ya:yb, xa:xb]
    col = leaf_col(sp, lr_, zp, litp=zl) * (1.0 + 0.15 * lr_.random()) * np.array([0.95, 1.05, 0.92], np.float32)   # young: a touch lighter, yellower
    a = sp['alpha'][ya - y0:yb - y0, xa - x0:xb - x0, None]
    hdr[ya:yb, xa:xb] *= (1 - 0.35 * cv2.GaussianBlur(sp['alpha'], (0, 0), 2 * sc + 0.5)[ya - y0:yb - y0, xa - x0:xb - x0])[..., None]
    hdr[ya:yb, xa:xb] = hdr[ya:yb, xa:xb] * (1 - a) + col[ya - y0:yb - y0, xa - x0:xb - x0] * a
    COVER[ya:yb, xa:xb] = np.maximum(COVER[ya:yb, xa:xb], a[..., 0])
nd = 0
while nd < 15:                                                      # duckweed: little clusters of fronds
    q = np.array([rngy.uniform(-5.4, 5.4), rngy.uniform(-9.4, 9.4)])
    if not free_at(q, 0.3): continue
    nd += 1
    for _ in range(int(rngy.integers(14, 34))):
        qq = q + rngy.normal(0, 0.12, 2); pq = P2([qq[0], qq[1], 0.0]); lp = float(LITP[int(np.clip(pq[1], 0, H - 1)), int(np.clip(pq[0], 0, W - 1))])
        add_gauss(hdr, pq[0], pq[1], rngy.uniform(0.012, 0.024) * k0, hexlin('#5E8F3A'), 0.10 * lp)
npet = 0
while npet < 6:                                                     # fallen petals, pale pink, a couple drifted near the lotus
    q = np.array([rngy.uniform(-4.5, 4.5), rngy.uniform(-8.5, 8.5)]) if npet > 1 else LOT[:2] + rngy.normal(0, 0.9, 2)
    if not free_at(q, 0.08): continue
    npet += 1; pq = P2([q[0], q[1], 0.0]); ang_ = rngy.uniform(0, np.pi); Lp = rngy.uniform(0.07, 0.11) * k0
    m = np.zeros((int(4 * Lp) | 1, int(4 * Lp) | 1), np.float32); c_ = m.shape[0] // 2
    cv2.ellipse(m, (c_, c_), (int(Lp), int(Lp * 0.42)), math.degrees(ang_), 0, 360, 1.0, -1, cv2.LINE_AA)
    m = cv2.GaussianBlur(m, (0, 0), 0.6 * sc + 0.3); lp = float(LITP[int(np.clip(pq[1], 0, H - 1)), int(np.clip(pq[0], 0, W - 1))])
    pcol = hexlin('#E7B5C2') * (0.035 + 0.09 * lp)
    put(hdr, (1 - 0.75 * m)[..., None], int(pq[0] - c_), int(pq[1] - c_), 'mul'); put(hdr, m[..., None] * pcol * 0.75, int(pq[0] - c_), int(pq[1] - c_), 'add')
nbud = 0
while nbud < 4:                                                     # pale buds on their stalks, away from the centre
    j_ = nb_[int(rngy.integers(len(nb_)))]; a_ = rngy.uniform(0, 2 * np.pi)
    q = np.array([LS_[j_], LL_[j_]]) + (LR[j_] + rngy.uniform(0.10, 0.30)) * np.array([math.cos(a_), math.sin(a_)])
    if np.hypot(q[0], q[1]) < 3.0 or not free_at(q, 0.12): continue
    nbud += 1; hb_ = rngy.uniform(0.35, 0.6); pq = P2([q[0], q[1], hb_]); lp = float(LITP[int(np.clip(pq[1], 0, H - 1)), int(np.clip(pq[0], 0, W - 1))])
    cu, au, eu = lotus_bloom2(0.07 * kpx(hb_), sc, rngy, open_frac=0.3)
    hu_, wu_ = au.shape; x0, y0 = int(round(pq[0] - wu_ / 2)), int(round(pq[1] - hu_ / 2))
    put(hdr, (1 - 0.4 * cv2.GaussianBlur(au, (0, 0), 3 * sc + 1))[..., None], x0, y0 + int(hb_ * 2.16 * k0 * 0.25), 'mul')
    paste_rgba(hdr, cu * (0.18 + 0.30 * lp), au, x0, y0); put(hdr, eu * (0.15 + 0.35 * lp), x0, y0, 'add')
print('young pads %d, duckweed %d, petals %d, buds %d' % (len(young), nd, npet, nbud))
order = [i for i in range(len(LS_)) if LR[i] > 0 and i != XZ and inframe(cen[i], rad[i] + 10 * sc)]
order = [i for i in order if not ENTF[i]] + [i for i in order if ENTF[i]]   # the entities' pads on top (positions as the previz)
print('floating leaves in frame', len(order))
cover = np.zeros((H, W), np.float32)
for i in order:
    lr_ = np.random.default_rng(1000 + i)
    sp = leaf_sprite(rad[i], lr_); S = sp['S']; sp['alpha'] = cv2.GaussianBlur(sp['alpha'], (0, 0), 0.7 * sc)   # no cut-out edge
    x0, y0, xa, ya, xb, yb = place(sp, cen[i])
    if xa >= xb or ya >= yb: continue
    sh_ = cv2.GaussianBlur(sp['alpha'], (0, 0), 4.0 * sc + 0.5)        # contact shadow, nudged to the side away from the light
    lkx, lky = LK[0] / np.hypot(LK[0], LK[1]), LK[1] / np.hypot(LK[0], LK[1])
    put(hdr, (1 - 0.30 * sh_)[..., None], x0 - int(round(lkx * 6 * sc)), y0 - int(round(lky * 6 * sc)), 'mul')
    def crop(m):
        z = np.zeros((S, S), np.float32); z[ya - y0:yb - y0, xa - x0:xb - x0] = m[ya:yb, xa:xb]; return z
    col = leaf_col(sp, lr_, crop(pool), old=(lr_.random() < 0.0), shk=crop(SHK), shb=crop(SHB), litp=crop(LITP))
    dew(col, sp, lr_, sc, 0.35 + 0.65 * float(pool[int(np.clip(cen[i][1], 0, H - 1)), int(np.clip(cen[i][0], 0, W - 1))]),
        int(lr_.poisson((1.5 + 2.5 * (rad[i] / (100 * sc))) * (1 + 1.6 * float(LITP0[int(np.clip(cen[i][1], 0, H - 1)), int(np.clip(cen[i][0], 0, W - 1))])))) if (i in lit or lr_.random() < 0.7) else 0)
    a = sp['alpha'][ya - y0:yb - y0, xa - x0:xb - x0, None]
    hdr[ya:yb, xa:xb] = hdr[ya:yb, xa:xb] * (1 - a) + col[ya - y0:yb - y0, xa - x0:xb - x0] * a
    COVER[ya:yb, xa:xb] = np.maximum(COVER[ya:yb, xa:xb], a[..., 0])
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
    add_gauss(hdr, cp[0], cp[1], 12 * sc, ec, 0.06 * I)

# ---------------------------------------------------------------- 玄奘's standing leaf (1.05 m up: 8% bigger than at the water)
x0, y0, xa, ya, xb, yb = place(spX, CX); S = spX['S']
spot = np.zeros((S, S), np.float32); spot[ya - y0:yb - y0, xa - x0:xb - x0] = pool[ya:yb, xa:xb]
col = leaf_col(spX, rngX, spot * 1.15)
dew(col, spX, rngX, sc, 1.0, 16)
rtop = smoothstep(0.92, 1.0, spX['rn']) * np.clip((np.cos(spX['th']) * LK[0] + np.sin(spX['th']) * LK[1]) / np.hypot(LK[0], LK[1]), 0, 1) ** 2
col += MOONC * (rtop * 0.16)[..., None]                               # it stands 1.05 m up: its top lip catches the low key light
a = spX['alpha'][ya - y0:yb - y0, xa - x0:xb - x0, None]
hdr[ya:yb, xa:xb] = hdr[ya:yb, xa:xb] * (1 - a) + col[ya - y0:yb - y0, xa - x0:xb - x0] * a
COVER[ya:yb, xa:xb] = np.maximum(COVER[ya:yb, xa:xb], a[..., 0])
hdr[ya:yb, xa:xb] += (leaf_emission(XZ, spX, x0, y0, S) * spX['alpha'][..., None])[ya - y0:yb - y0, xa - x0:xb - x0]
info['ent'][str(XZ)] = [*(CX / sc).tolist(), RX / sc]

# ---------------------------------------------------------------- the pink lotus with the golden pod: off the rim, still upper left
# (F8w: 0.8 m from the leaf centre, under the standing leaf -> 1.7 m out; 0.78 m tall; ~150 px across per the keyframe)
hb_, wb_ = alb.shape
x0, y0 = int(round(FB[0] - wb_ / 2)), int(round(FB[1] - hb_ / 2))
paste_rgba(hdr, colb * 0.66, alb, x0, y0); put(COVER, alb, x0, y0, 'max')
put(hdr, emb * 1.2, x0, y0, 'add')
add_gauss(hdr, FB[0], FB[1], 0.75 * RB, hexlin('#FFB3CF'), 0.035)         # a glow that hugs the flower, no cloud
add_gauss(hdr, FB[0], FB[1], 0.22 * RB, hexlin('#FFC860'), 0.20)          # the golden pod
info['lotus'] = (FB / sc).tolist(); info['lotus_r'] = RB / sc
ring_ = np.clip((cv2.GaussianBlur(COVER, (0, 0), 3.0 * sc) - COVER) * 1.6, 0, 1) * (1 - COVER)
hdr += (WB * 0.45 + MOONC * 0.0015) * ring_[..., None]               # a lighter ring of water round every pad (the meniscus catches the sky)
# the bud on 莫贺延碛's pad has opened
u1 = (cen[707] - C0) / np.linalg.norm(cen[707] - C0)
BB = cen[707] + u1 * 0.45 * rad[707] + np.array([0, 6 * sc])
colu, alu, emu = lotus_bloom2(0.17 * kpx(0.3), sc, rng, open_frac=0.85)
hu, wu = alu.shape; x0, y0 = int(round(BB[0] - wu / 2)), int(round(BB[1] - hu / 2))
put(hdr, (1 - 0.5 * cv2.GaussianBlur(alu, (0, 0), 4 * sc + 1))[..., None], x0, y0 + int(14 * sc), 'mul')   # its short shadow
paste_rgba(hdr, colu * 0.5, alu, x0, y0)
put(hdr, emu * 0.9, x0, y0, 'add')
add_gauss(hdr, BB[0], BB[1], 30 * sc, hexlin('#FFB3CF'), 0.06)
add_gauss(hdr, BB[0], BB[1], 5 * sc, hexlin('#FFD27A'), 0.12)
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
rngg = np.random.default_rng(77)
for j in range(30):                                                 # golden motes of its text settling into the leaf
    a_ = rngg.uniform(0, 2 * np.pi); r0 = rngg.uniform(0.18, 0.95) * RX
    q_ = CX + r0 * np.array([math.cos(a_), math.sin(a_)])
    add_gauss(hdr, q_[0], q_[1], rngg.uniform(0.9, 2.0) * sc + 0.3, hexlin('#FFC46B'), rngg.uniform(0.25, 0.7))
    if rngg.random() < 0.3: add_gauss(hdr, q_[0], q_[1], 6 * sc, hexlin('#FFC46B'), 0.04)
hd_ = BC + np.array([math.cos(math.radians(ANG)), math.sin(math.radians(ANG))]) * 0.45 * BL
info['bird'] = (BC / sc).tolist(); info['bird_head'] = (hd_ / sc).tolist(); info['bird_ang'] = ANG

# ---------------------------------------------------------------- fireflies, a little near bokeh, mist toward the corners
for j in range(22):
    x_, y_ = rng.uniform(0, W), rng.uniform(0, H)
    if math.hypot(x_ - C0[0], y_ - C0[1]) < 330 * sc: continue
    add_gauss(hdr, x_, y_, 1.2 * sc + 0.3, hexlin('#F6EC9A'), 1.4); add_gauss(hdr, x_, y_, 10 * sc, hexlin('#E2D46A'), 0.06)
for (bx1, by1, br_, a_) in ((150, 120, 52, 0.020), (1800, 960, 70, 0.016), (1660, 120, 36, 0.020), (300, 1010, 44, 0.018)):
    bokeh(hdr, bx1 * sc, by1 * sc, br_ * sc, hexlin('#D8FFB0'), amp=a_, rim=0.45)
mist = cv2.resize(fbm_tile(256, 3.0, 31, kmin=2), (W, H))
m_ = smoothstep(0.0, 1.4, mist) * smoothstep(380 * sc, 900 * sc, dd)
hdr = hdr * (1 - 0.40 * m_)[..., None]
print('overlays %.1fs' % (time.time() - t0), flush=True)
if DBG: cv2.imwrite(os.path.join(OUTD, 'f7bend_cover.png'), (np.clip(cv2.resize(COVER, (1920, 1080), interpolation=cv2.INTER_AREA), 0, 1) * 255).astype(np.uint8))
hdr = bloom(hdr, 0.6, sigmas=(1.3, 4.0, 12.0, 30.0), weights=(0.3, 0.16, 0.08, 0.03), thresh=0.06)   # only true highlights bloom
disp = finish(hdr, bg_top='#000000', bg_bot='#000000', vignette=0.33, seed=7)                       # no lift on the darks
disp = np.interp(disp, [0.0, 0.03, 0.06, 0.30, 0.60, 1.0], [0.0, 0.015, 0.055, 0.31, 0.63, 1.0]).astype(np.float32)   # S-curve: toe below the water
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
