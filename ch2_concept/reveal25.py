#!/usr/bin/env python3
"""
第 25 轮 · F8r 0:52.9 显影（程序化粗渲）：鱼尾刚扫过「玄奘」的断面，淤泥被推开，目录按层点亮
（中心全亮 → 8 章亮到一半、「西行」最先亮最亮 → 外圈出处和金边还暗），通往「莫贺延碛」的银丝闪一下。
- 机位、鱼的位置和朝向、断面大小都取运动模型 m8.py 的 52.9 s（离泥 0.6 m、19.7 mm、俯 14.6°，断面 24% 画高）
- 点亮和淤泥的进度取预演 world8.ts 在 52.9 s 的值；马灯取预演 scene.json 的路径（52.9 s 还在画外左上）
- 场景和渲染沿用 F8a / F8b（uw9r.py + ov9.py：泥、签条、月光柱、马灯）
  python reveal25.py [SS] [base|face]   SS 超采样（默认 1.333 → 2560×1440，约 2–3 分钟；0.5 快速看）；base 只出底图，
  face 只摊平断面贴图（反照率 | 自发光 | 淤泥）
输出 out25/reveal_raw.png（1920×1080，不带字）+ reveal_info.json（批注用的屏幕坐标，1920 宽）；
字幕、标签、批注在 reveal25_notes.py。
"""
import os, sys, time, math, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); os.chdir(HERE)
import numpy as np, cv2
from uw9r import *
from ov9 import *
import fish9, m8
from face8b import face_texture2, section_cards, WEST, SRC_HOT
from clouds import fbm_tile
from hero8 import bubble

SS = float(sys.argv[1]) if len(sys.argv) > 1 else 1.333
STAGE = sys.argv[2] if len(sys.argv) > 2 else 'all'
T = 52.9
OUTD = os.path.join(HERE, 'out25'); os.makedirs(OUTD, exist_ok=True)
t0 = time.time()
Wd, H0 = int(1920 * SS), int(1080 * SS); sc = Wd / 1920
P_['moon'] = 5.5; P_['amb'] = 11.0
W = pond9(); TX = textures()
S = {g['name']: g for g in W['segs']}
xz = S['玄奘']; seg_extra(xz)
C, u, rf = xz['C'], xz['u'], xz['rf']
E1 = nz(np.cross(Y_, u)); E2 = np.cross(u, E1)
clamp = lambda x: float(min(max(x, 0.0), 1.0))
def sstep(a, b, x): x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x)

# ---------------------------------------------------------------- reveal state at T (the same ramps as world8.ts)
LV = dict(base=clamp((T - 52.55) / 0.5), centre=clamp((T - 52.55) / 0.3), chapters=clamp((T - 52.7) / 0.35), rim=clamp((T - 52.9) / 0.4))
SILT_ON = sstep(52.42, 52.6, T) * (1 - sstep(53.0, 53.45, T)); SU = clamp((T - 52.42) / 1.0)
print('reveal @%.1f: %s, silt %.2f (spread %.2f)' % (T, ', '.join('%s %.2f' % kv for kv in LV.items()), SILT_ON, SU))

# ---------------------------------------------------------------- camera / fish from m8, lantern from the previz path
def sl2uw(p):
    """m8 local (s, l, y) metres -> the uw9 hall (inverse of m8.uw2sl)"""
    s, l, y = p; v = s * m8._f - l * m8._lft
    return np.array([m8.UW_LEAF[0] + v[0], y + m8.DEPTH, m8.UW_LEAF[1] + v[1]])
MC = m8.Cam(T)
cam = make_cam(sl2uw(MC.pos), -MC.phi - 10.0, MC.pitch, MC.vf, Wd, H0)
P2 = lambda p: np.array([float(v[0]) for v in cam.project(np.asarray(p, float)[None])[:2]])
_fb = m8.bird_pos(np.array([T - 0.01, T, T + 0.01]))
FPOS = sl2uw(_fb[1]); FDIR = nz(sl2uw(_fb[2]) - sl2uw(_fb[0]))
SCN = json.load(open(os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2previz', 'scene.json'), encoding='utf-8'))
S8 = SCN['seg8']; _row = S8['lant'][int(round((T - S8['t0']) * SCN['fps_samples'])) - 1]
_d = (np.array(_row[:3]) - np.array(SCN['T_W'])) * SCN['m_per_u']
LAMP = sl2uw([_d @ np.array(S8['sw']), _d @ np.array(S8['lw']), _d[1]])
LI = 0.9                                            # F8b's lantern, just not close yet
print('cam uw9 %s yaw %.2f pitch %.2f vfov %.2f (%.1f mm), face %.2f m, fish %.2f m, lantern %s (%.2f m from the face)' % (
      np.round(cam.pos, 3), -MC.phi - 10.0, MC.pitch, MC.vf, m8.vf2mm(MC.vf), np.linalg.norm(C - cam.pos),
      np.linalg.norm(FPOS - cam.pos), np.round(LAMP, 3), np.linalg.norm(LAMP - C)))

# ---------------------------------------------------------------- 玄奘's face half-way through the reveal
def face_reveal(N=1024):
    """F8b's table of contents (all 8 cards still in their holes), lit layer by layer: centre lid LV['centre'],
    chapter holes LV['chapters'] (西行 brightest), sources / gold rim LV['rim']; silt swept off the middle by the tail,
    pushed out into a ring (heaviest lower-left, as left over in F8b), torn off in streaks at the upper-left where the tail left"""
    col, disc, em0, holes, srcs, hm, hid, hq = face_texture2(N, seed=5, lamp_dir=(0.0, 0.0), dim=False)
    alb = np.clip(col / (0.192 * hexlin('#FFE3B8'))[None, None], 0, 0.92)
    cards = np.asarray(section_cards(N, holes, N * 0.47, skip=None)).astype(np.float32) / 255
    pa = cards[..., 3]; cl = cards[..., :3] ** 2.2
    alb = alb * (1 - pa[..., None]) + cl * 0.70 * pa[..., None]
    c = N / 2; R = N * 0.47
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    X, Y = (xx + 0.5 - c) / R, (yy + 0.5 - c) / R; r = np.hypot(X, Y); th = np.arctan2(Y, X)
    lev = np.where(hid == 200, LV['centre'], np.where((hid >= 0) & (hid < 8), LV['chapters'], np.where(hid >= 100, LV['rim'], 0.0)))
    lev = lev.astype(np.float32)
    em = em0 * (lev * 4.0)[..., None]
    isc = (hid == 200).astype(np.float32)                                            # the lit lid glows cream, the half-lit cards amber
    wk = np.where(hid == WEST, 1.5, 1.0).astype(np.float32)
    em += cl * (pa * lev * (isc * 1.4 + (1 - isc) * 0.9 * wk))[..., None] * (isc[..., None] * hexlin('#FFF0D6') + (1 - isc[..., None]) * hexlin('#FFD08E'))
    warm = hexlin('#FFC98A')
    glow = LV['centre'] * 1.0 * np.exp(-np.clip(r / 0.15 - 1, 0, None) / 0.9)           # light spilling out of the lit holes onto the flesh
    for kk, h in enumerate(holes):
        a_ = math.radians(h['ang']); hx, hy = (h['c'][0] - c) / R, (h['c'][1] - c) / R
        s_ = (X - hx) * math.cos(a_) + (Y - hy) * math.sin(a_); t_ = -(X - hx) * math.sin(a_) + (Y - hy) * math.cos(a_)
        qh = np.sqrt((s_ / 0.205) ** 2 + (t_ / 0.172) ** 2)
        glow = glow + LV['chapters'] * (1.6 if kk == WEST else 0.45) * np.exp(-np.clip(qh - 1, 0, None) / 0.45)
    for s in srcs:
        qh = np.hypot(X - (s['c'][0] - c) / R, Y - (s['c'][1] - c) / R) / 0.05
        glow = glow + LV['rim'] * 0.6 * np.exp(-np.clip(qh - 1, 0, None) / 0.8)
    em += alb * (glow[..., None] * 0.30 * warm + 0.30 * hexlin('#FFE3C0')) * ((1 - hm) * LV['base'])[..., None]   # the clean flesh brightens (uLB)
    em += hexlin('#7FE3FF') * (smoothstep(0.16, 0.135, r) * smoothstep(0.115, 0.135, r) * LV['centre'] * 1.6)[..., None]   # cyan ring
    # silt: the tail came in over 西行 (right), swept through the middle and left over the upper-left rim (m8 52.5 -> 52.9 s);
    # the middle and that band are clean, the silt is bulldozed to both sides of the band and piles at the rim (heaviest
    # lower-left, as F8b keeps it), and at the exit it is torn off in streaks into the plume
    n1 = cv2.resize(fbm_tile(256, 1.7, 41, kmin=4), (N, N)); n2 = cv2.resize(fbm_tile(256, 1.1, 42, kmin=12), (N, N))
    n3 = cv2.resize(fbm_tile(256, 2.8, 43, kmin=2), (N, N))
    q0, q1 = np.array([0.66, -0.08]), np.array([-0.86, -0.70])
    dq = q1 - q0; Lq = float(np.linalg.norm(dq)); dq /= Lq
    tq = np.clip(((X - q0[0]) * dq[0] + (Y - q0[1]) * dq[1]) / Lq, 0, 1)
    dist = np.hypot(X - (q0[0] + dq[0] * Lq * tq), Y - (q0[1] + dq[1] * Lq * tq))
    wb = 0.17 + 0.11 * np.sin(tq * np.pi)
    clear = np.maximum(smoothstep(0.40, 0.28, r + 0.05 * np.tanh(n1)), smoothstep(wb + 0.07, wb - 0.05, dist + 0.05 * np.tanh(n1)))
    lowleft = np.clip(0.5 + 0.5 * np.cos(th - math.radians(135)), 0, 1)
    base = np.clip(0.45 + 0.22 * np.tanh(n3) + 0.50 * smoothstep(0.62, 0.90, r) + 0.18 * lowleft, 0, 1)
    ridge = 0.35 * np.exp(-((dist - wb - 0.10) / 0.07) ** 2) * (1 - smoothstep(0.85, 1.0, r))   # bulldozed up along the band
    across = (X - q0[0]) * (-dq[1]) + (Y - q0[1]) * dq[0]
    streak = np.clip(np.sin(across * 46 + 2.5 * n2), 0, 1) ** 3
    tear = smoothstep(0.55, 0.95, tq) * smoothstep(0.55, 0.95, r) * smoothstep(wb + 0.35, wb, dist)
    a2 = np.clip(base + ridge, 0, 1) * (1 - clear) * (1 - 0.6 * tear * (1 - streak))
    a2 = np.clip(a2 * SILT_ON + (1 - SILT_ON) * 0.9, 0, 0.92) * (r < 1.02)
    hb = cv2.GaussianBlur(hm, (0, 0), N / 160); hs = cv2.GaussianBlur(hm, (0, 0), N / 330)
    a2 = cv2.GaussianBlur(a2, (0, 0), N / 400)
    silt = SILT[None, None] * (0.78 + 0.14 * n1 + 0.06 * n2)[..., None] * (1 - 0.15 * hb - 0.35 * hs)[..., None]
    alb = alb * (1 - a2[..., None]) + silt * a2[..., None]
    em = em * (1 - a2[..., None]) ** 1.5
    return dict(alb=alb.astype(np.float32), em=em.astype(np.float32), N=N), holes, srcs, a2

FT, HOLES, SRCS, SILT_A = face_reveal(1024)
NN = FT['N']; Rt = NN * 0.47
if STAGE == 'face':                                   # flat look at the face texture: albedo under a neutral light | emission | silt
    flat = np.concatenate([FT['alb'] * 0.6, FT['em'] * 3.0, np.repeat(SILT_A[..., None], 3, -1) * 0.5], 1)
    save(np.clip(flat, 0, 1) ** (1 / 2.2), os.path.join(OUTD, 'reveal_face.png')); sys.exit(0)
def tex2w(px, py):
    """face texture px -> world point on the face (same mapping as shade_segs / f9b.py)"""
    X, Y = (px - NN / 2) / Rt, (py - NN / 2) / Rt
    return C + u * 0.002 + rf * (X * E1 - Y * E2)
def facept(X, Y, out=0.0):
    """face-plane point at normalised (X right, Y down) as seen from the front, pushed out along the normal by out (m)"""
    return C + u * out + rf * (X * E1 - Y * E2)

# the lit table of contents throws a little warm light onto the mud and the silt in front of it (a point just behind the face
# plane: it reaches only what is in front of the face, not the face itself)
FL, FLC, FLI = C - u * 0.03, hexlin('#FFD9A8'), 0.07 * (0.5 * LV['centre'] + 0.5 * LV['chapters'])
# the hero shaft lands on 玄奘, so the root's moon shadow is the darkest shape in the frame: soften it (penumbra) and let the
# forward-scattered moonlight fill it, so the eye stays on the face
opt = dict(faces={0: FT}, lamps=[(LAMP, WARM, LI), (FL, FLC, FLI)], xflow=0.8, stem_rim=0.5, xstem=1.0, label_em=0.8, face_ao=0.9, lamp_floor=1.0,
           lm_res=0.012, label_alpha={'x': 0.97}, spot=(np.array([-0.25, 0.30, 5.6]), 0.62, 1.5, 3.0), lamp_fog=0.6,
           sh_fill=0.2, sh_rad=2.5)
ctx = make_ctx(W, TX, opt)
hdr, tr = render(ctx, cam, fro_w=int(560 * max(SS, 0.75)))
tr['fogN_d'] = 2.0; tr['fogN'] = fog_at(tr, 2.0)
if STAGE == 'base':
    disp = finish(bloom(hdr, 0.3) * 1.05, bg_top='#000000', bg_bot='#000000', vignette=0.25, grain=0.0, seed=3)
    save(disp, os.path.join(OUTD, 'reveal_base.png')); print('base %.1fs' % (time.time() - t0)); sys.exit(0)

rng = np.random.default_rng(29)
k = sc
yy, xx = np.mgrid[0:H0, 0:Wd].astype(np.float32)
info = {}
# ---------------------------------------------------------------- root hairs at the nodes (texture brief, as F8a)
root_hairs(hdr, cam, tr, ctx, W['segs'], rng, dmax=9.0)
# ---------------------------------------------------------------- silver silk (page links): the one to 莫贺延碛 flashes from this end
def skin_pt(g, toward, frac=0.55, up=0.55):
    p = g['A2'] + g['u'] * (np.dot(g['C'] - g['A2'], g['u']) * frac)
    side = np.asarray(toward, float) - p; side = side - (side @ g['u']) * g['u']; side[1] = 0; side = nz(side)
    return p + (side * math.cos(up) + Y_ * math.sin(up)) * g['r'] * 1.0
from scipy_free import catmull
for nm in LINKS:
    g = S[nm]; hot = nm == '莫贺延碛'
    a = skin_pt(xz, g['C'], 0.62, 0.9); b = skin_pt(g, xz['C'], 0.5)
    m = (a + b) / 2 + np.array([0, (0.10 if hot else 0.5) + 0.1 * rng.random(), 0])
    pts = [a, a + (m - a) * 0.45 + np.array([0, 0.10 if hot else 0.22, 0]), m, b + (m - b) * 0.5 + np.array([0, 0.05, 0]), b]
    if not hot:
        silk(hdr, cam, tr, pts, SILVER * 0.6, amp=0.16, w=0.8); continue
    P = catmull(np.asarray(pts, np.float64), 600)
    sl = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); sl /= sl[-1]
    S0 = 0.18                                         # the flash has just left 玄奘, ~1/5 of the way toward 莫贺延碛
    silk(hdr, cam, tr, P[::6], SILVER * 0.8, amp=0.30, w=0.9)
    for j0 in range(0, len(P) - 8, 8):
        s_ = sl[j0 + 4]; amp = 1.8 * math.exp(-((s_ - S0) / 0.06) ** 2) + 0.5 * math.exp(-((s_ - S0 + 0.10) / 0.10) ** 2) * (s_ < S0)
        if amp > 0.03: silk(hdr, cam, tr, P[j0:j0 + 9], SILVER * 1.4, amp=amp, w=1.1)
    head = P[int(np.searchsorted(sl, S0))]; hx = P2(head)
    add_star_sprite(hdr, hx[0], hx[1], SILVER, amp=0.55, core=1.6 * k + 0.4, halo=16 * k, spikes=0.35, spike_len=40 * k)
    for j in rng.choice(np.nonzero((sl > S0 - 0.18) & (sl < S0))[0], 5, replace=False):
        q = P2(P[j]); add_star_sprite(hdr, q[0], q[1], SILVER, amp=0.20, core=0.8 * k + 0.3, halo=5 * k, spikes=0.15, spike_len=12 * k)
    info['silk_start'] = (P2(a) / k).tolist(); info['silk_head'] = (hx / k).tolist(); info['silk_mid'] = (P2(P[int(len(P) * 0.55)]) / k).tolist()
# ---------------------------------------------------------------- gold silk (citations): always there, still dark (the rim lights 52.9–53.3)
for j, (el, az, lab) in zip((1, 2), STAR02):
    p0 = tex2w(*SRCS[j]['c']) + u * 0.01
    ew = math.degrees(math.acos(math.cos(math.radians(el)) / NEFF)); dv = dvec(ew, az)
    p1 = p0 + u * 0.35 + Y_ * 0.25; p3 = p1 + dv * (YS - p1[1]) / dv[1]
    silk(hdr, cam, tr, [p0, p1, p1 + (p3 - p1) * 0.4 + np.array([0.05, 0, 0]), p3], GOLD, amp=0.10 + 0.6 * LV['rim'], w=0.9)
# ---------------------------------------------------------------- silt the tail kicked up: a ring pushed off the face + a plume curling after the tail
NZ1 = cv2.resize(fbm_tile(256, 1.8, 5, kmin=3), (Wd, H0)); NZ2 = cv2.resize(fbm_tile(256, 1.2, 6, kmin=8), (Wd, H0))
_fogc = {}
def fogd(d):
    q = round(d, 2)
    if q not in _fogc: _fogc[q] = fog_at(tr, q)
    return _fogc[q]
def puffs(blobs, amt=0.30, moon=0.8, face=0.3):
    """soft silt puffs (p, R m, a, stretch, screen angle deg), depth tested, lit by the ambient, the moon shaft (backlit, like
    the marine snow), a little of the lantern and of the face (FLI is tuned for the mud; this close it would turn the silt orange)"""
    for (p, R, a, st, ang) in blobs:
        p = np.asarray(p, float); d = float(np.linalg.norm(p - cam.pos)); c = P2(p); rp = R * cam.F / d
        ext = 3.2 * rp * max(st, 1.0)
        x0, x1 = int(max(0, c[0] - ext)), int(min(Wd, c[0] + ext)); y0, y1 = int(max(0, c[1] - ext)), int(min(H0, c[1] + ext))
        if x0 >= x1 or y0 >= y1: continue
        dx, dy = xx[y0:y1, x0:x1] - c[0], yy[y0:y1, x0:x1] - c[1]
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        s_, t_ = (dx * ca + dy * sa) / (rp * st), (-dx * sa + dy * ca) / rp
        mm = a * np.exp(-(s_ * s_ + t_ * t_))
        al = np.clip(mm * np.clip(0.75 + 0.30 * NZ1[y0:y1, x0:x1] + 0.12 * NZ2[y0:y1, x0:x1], 0, 1.3), 0, 1) * amt
        al = al * (tr['Tc'][y0:y1, x0:x1] > d - 0.05)
        Lm = AMB_TOP * P_['amb'] * 1.5 + light_at(p, ctx)[0][0] * moon + WARM * 0.35 * LI / (np.sum((p - LAMP) ** 2) + 0.1) \
            + FLC * (face * FLI) / (np.sum((p - FL) ** 2) + 0.05)
        col = SILT * Lm * np.exp(-SIG_T * d) + fogd(d)[y0:y1, x0:x1] * 0.9
        hdr[y0:y1, x0:x1] = hdr[y0:y1, x0:x1] * (1 - al[..., None]) + col * al[..., None]
ring, plume = [], []
for j in range(30):                                   # the ring: pushed off the rim, a little in front of the face (heaviest lower-left)
    a = j * 2.399 + rng.normal(0, 0.15); ll = 0.5 + 0.5 * math.cos(a - math.radians(135))
    rr = (0.92 + 0.30 * SU) * rng.uniform(0.95, 1.15)
    p = facept(rr * math.cos(a), rr * math.sin(a), rng.uniform(0.02, 0.06 + 0.10 * SU)) + Y_ * rng.uniform(0.0, 0.04)
    ring.append((p, rng.uniform(0.025, 0.045) * (1 + 0.6 * SU), (0.40 + 0.45 * ll) * SILT_ON, 1.8, math.degrees(a) + 90))
TAIL = FPOS - FDIR * 0.39
PL0 = facept(-0.70, -0.66, 0.04)                     # where the tail left the face (upper-left rim)
q0, q1 = P2(PL0), P2(FPOS)
B0 = nz(FPOS - PL0); B1 = nz(np.cross(B0, Y_)); B2 = np.cross(B1, B0)
for j in range(44):                                   # the plume: a wisp off the rim along the tail's wake, rolling up into a curl
    s_ = j / 43.0; ph = 2.2 * math.pi * s_ ** 1.3; rad = 0.035 + 0.05 * s_
    p = PL0 + B0 * (0.50 * s_ * np.linalg.norm(FPOS - PL0)) + (B2 * math.sin(ph) + B1 * (math.cos(ph) - 1)) * rad * s_ + rng.normal(0, 0.008 + 0.012 * s_, 3)
    ang = math.degrees(math.atan2(q1[1] - q0[1], q1[0] - q0[0])) + math.degrees(ph) * 0.35
    plume.append((p, 0.016 + 0.035 * s_, (1.0 - 0.55 * s_) * SILT_ON, 2.8 - 1.2 * s_, ang))
puffs(ring, amt=0.40, moon=0.35, face=0.16)          # the ring sits in the root's lee: faint, so it does not veil the face
puffs(plume, amt=0.40)                               # the wake catches the shaft and glows
info['rim_ul'] = (P2(PL0) / k).tolist(); info['tail'] = (P2(TAIL) / k).tolist()
info['ring_ll'] = (P2(facept(-0.85, 0.85, 0.08)) / k).tolist()
# ---------------------------------------------------------------- a few bubbles freed from the centre and 西行 as the silt lifts
for hole, n in ((None, 3), (HOLES[WEST], 4)):
    p0 = C + u * 0.02 if hole is None else tex2w(*hole['c']) + u * 0.02
    for jj in range(n):
        pp = p0 + u * rng.uniform(0.0, 0.05) + Y_ * rng.uniform(0.02, 0.25) + E1 * rng.normal(0, 0.02)
        q = P2(pp); dd = np.linalg.norm(pp - cam.pos)
        bubble(hdr, q[0], q[1], max(1.2 * k, rng.uniform(0.004, 0.009) * cam.F / dd), sc, amp=0.6)
# ---------------------------------------------------------------- the fish (m8 52.9 s): centre and heading from the model, swimming away
# up-left; it is turning away from the lens, so the side-view sprite is shortened until the tail fin just clears the upper-left rim
nose3, tail3 = FPOS + FDIR * 0.39, FPOS - FDIR * 0.39
qn, qt = P2(nose3), P2(tail3); ang = math.degrees(math.atan2(qt[1] - qn[1], qt[0] - qn[0]))
dfish = float(np.linalg.norm(FPOS - cam.pos)); Lfull = m8.FISH_L * cam.F / dfish
fc = P2(FPOS); dirv = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))])
rim = np.float32([P2(facept(math.cos(a_), math.sin(a_))) for a_ in np.linspace(0, 2 * math.pi, 145)])
t_in = next(t_ for t_ in np.arange(0, Lfull, 0.5) if cv2.pointPolygonTest(rim, (float(fc[0] + dirv[0] * t_), float(fc[1] + dirv[1] * t_)), False) >= 0)
Lpx = float(np.clip(2 * (t_in + 10 * k), 0.6 * Lfull, Lfull))
nose = (fc[0] - 0.5 * Lpx * dirv[0], fc[1] - 0.5 * Lpx * dirv[1])
Fs = fish9.fish_sprite(int(Lpx * 1.2) + 40, drift=0, seed=3)
tm = np.exp(-SIG_T * dfish * 0.35)
lay = np.zeros_like(hdr)
wa, _ = fish9.place(lay, Fs, nose, ang, Lpx, flip=False, tint=tm * 0.72, fog=fogd(dfish)[int(np.clip(fc[1], 0, H0 - 1)), int(np.clip(fc[0], 0, Wd - 1))] * 0.9,
                    gold=0.9, bend=0.35)
nb = max(3, int(round(7 * k)) | 1); ker = np.zeros((nb, nb), np.float32)      # a little motion blur along the swim direction
cv2.line(ker, (int(nb / 2 - dirv[0] * nb / 2), int(nb / 2 - dirv[1] * nb / 2)), (int(nb / 2 + dirv[0] * nb / 2), int(nb / 2 + dirv[1] * nb / 2)), 1.0, 1)
ker /= ker.sum()
lay = cv2.filter2D(lay, -1, ker); wa = cv2.filter2D(wa, -1, ker)
hdr[:] = hdr * (1 - wa[..., None]) + lay
info['fish'] = (fc / k).tolist(); info['fish_nose'] = (np.array(nose) / k).tolist()
info['fish_tail'] = ((fc + 0.5 * Lpx * dirv) / k).tolist(); info['fish_share'] = Lfull / Wd; info['fish_drawn'] = Lpx / Wd
print('fish: m8 %.1f%% of the frame width, drawn %.1f%% (turning away), heading %.0f deg on screen' % (100 * Lfull / Wd, 100 * Lpx / Wd, ang + 180))
# ---------------------------------------------------------------- marine snow; silt motes in the plume / ring (no bokeh: they are fine silt)
particles(hdr, cam, tr, ctx, rng, n=int(1100 * max(SS, 0.6)), dmax=9.0, amp=0.9)
lx_, ly_ = P2(LAMP)                                   # the lantern is just out of frame, top-left: its warmth leaks in (53.3 s it comes in)
add_gauss(hdr, lx_, ly_, 460 * k, WARM, amp=0.10)
info['lamp_px'] = [lx_ / k, ly_ / k]
print('overlays %.1fs' % (time.time() - t0), flush=True)
hdr = bloom(hdr, 0.30)
disp = finish(hdr * 1.05, bg_top='#000000', bg_bot='#000000', vignette=0.28, grain=0.010, seed=4)
out = cv2.resize(disp, (1920, 1080), interpolation=cv2.INTER_AREA) if Wd != 1920 else disp
save(out, os.path.join(OUTD, 'reveal_raw.png'))
# screen points for the notes (1920 wide)
cen = P2(C) / k
info.update(face=cen.tolist(), face_r_px=float(np.ptp([P2(facept(math.cos(a_), math.sin(a_)))[1] for a_ in np.linspace(0, 2 * math.pi, 73)]) / k / 2),
            centre=(P2(tex2w(NN / 2, NN / 2)) / k).tolist(), west=(P2(tex2w(*HOLES[WEST]['c'])) / k).tolist(),
            holes={h['title']: (P2(tex2w(*h['c'])) / k).tolist() for h in HOLES},
            srcs=[(P2(tex2w(*s_['c'])) / k).tolist() for s_ in SRCS], lamp=(P2(LAMP) / k).tolist(),
            label=(P2(xz['A2'] + xz['u'] * 1.2 + Y_ * xz['r']) / k).tolist(),
            cam=dict(pos=cam.pos.tolist(), yaw=-MC.phi - 10.0, pitch=MC.pitch, vfov=MC.vf, mm=m8.vf2mm(MC.vf), mud=float(cam.pos[1]),
                     depth=float(YS - cam.pos[1])), face_h=float(np.ptp([P2(facept(math.cos(a_), math.sin(a_)))[1] for a_ in np.linspace(0, 2 * math.pi, 73)]) / H0),
            lv=LV, silt=dict(on=SILT_ON, spread=SU))
json.dump(info, open(os.path.join(OUTD, 'reveal_info.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)   # Windows 默认 cp936
print('done %.1fs' % (time.time() - t0))
