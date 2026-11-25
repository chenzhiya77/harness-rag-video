"""第 30 轮 · 水下 49.85–57 s 的 Python 标准答案（块面）.
画法 = 关键帧 F8a / F8r / F8b 那一套（uw9r.py：藕是 SDF、茎是胶囊体，月光从浮叶的缝里下来、焦散、月光的高度图阴影、froxel 体积光、
水面背面的斯涅尔窗），收尾照关键帧（泛光 0.30、ACES、暗角 0.30、颗粒）。
位置照预演（第 30 轮定的第 3 条）：scene.json seg8 的 239 根茎和它们的浮叶、142 节藕、玄奘那节和断面（和 pond9 的一样）、灯笼的路径、
镜头（m8，和预演同一份）；关键帧的做法补上：藕的断面朝镜头走的路、名字签条、茎的弯、藕带、卷着的嫩叶、泥上的落叶和旧莲蓬。
块面这一步还没有：须根、苦草、田螺、泥雾、气泡、银丝、显影的分层、灯笼的样子（只有它的光）。鱼是第 30 轮的 3D 鱼（final30_chars）。
Usage (from ch2_concept/):
  python final30_under.py ref 51.0 52.9 54.0 [--ss 1.0]   -> out30/under/ref_51.00.png (+ _hdr.npy)
  python final30_under.py cmp                              -> F8a / F8r / F8b vs the reference at 51.0 / 52.9 / 54.0
"""
import os, sys, math, json, time
import numpy as np, cv2
from uw9r import *
from uw9 import NAMES, seg_make, make_stem
import m8
from face8b import face_texture2, section_cards

HERE = os.path.dirname(os.path.abspath(__file__))
OUTD = os.path.join(HERE, 'out30', 'under')
SCN = json.load(open(os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2previz', 'scene.json')))
S8 = SCN['seg8']; U_ = SCN['m_per_u']
REGION_P = (-30.0, 30.0, -14.0, 46.0)                 # canopy / light map region (uw9 metres), wider than pond9's
import uw9r as _UW, uw9 as _U9
_samp0 = _U9.samp
def _samp_safe(tex, u, v, wrap=False):
    """uw9.samp, also for no points (r30 续 6: looking straight up there is no mud in the frame, and cv2.remap refuses an empty map)"""
    if np.size(u) == 0: return np.zeros(np.shape(u) + ((tex.shape[2],) if tex.ndim == 3 else ()), np.float32)
    return _samp0(tex, u, v, wrap)
_U9.samp = _samp_safe; _UW.samp = _samp_safe
_shade_caps0 = _UW.shade_caps
def _shade_caps_safe(*a, **k):
    """uw9r.shade_caps with rim = (1 - |N.D|)^2.2 kept real: a ray straight at a capsule's axis rounds |N.D| past 1 -> NaN (r30 续 4,
    one pixel at 50.3 s, blacked a box out through the bloom); the GPU clamps the same way (undershade.ts shadeCap)"""
    alb, N, em = _shade_caps0(*a, **k)
    return alb, N, np.nan_to_num(em, nan=0.0)
_UW.shade_caps = _shade_caps_safe
MOON_K_EXPO = 1.0                                     # overall exposure (kept at 1)
K_MOON = 0.8                                          # moonlight against F8a (51.0 s tones; 0.75 -> 3.6 pt off, 1.0 -> 12): the previz pads are sparser than pond9's, more moon gets in
CLEAR_R = 1.7                                         # no stems within this horizontal distance of the lens path 49.85–57 s (r30; F8a's KEEPOUT)

# ---------------------------------------------------------------- frames: previz world u -> m8 (s, l, y) -> uw9 (x, y, z)
def u2sl(p):
    p = np.atleast_2d(np.asarray(p, float)) * U_
    return np.stack([p[:, 0] * m8.FSH + p[:, 2] * m8.FSL, p[:, 0] * m8.RSH + p[:, 2] * m8.RSL, p[:, 1]], -1)
def sl2uw(P):                                           # f8m.py / reveal25.py
    P = np.atleast_2d(np.asarray(P, float)); xz = m8.UW_LEAF + P[:, :1] * m8._f - P[:, 1:2] * m8._lft
    return np.stack([xz[:, 0], P[:, 2] + m8.DEPTH, xz[:, 1]], -1)
def u2uw(p): return sl2uw(u2sl(p))
def udir2uw(d):
    d = np.asarray(d, float); s = d[0] * m8.FSH + d[2] * m8.FSL; l = d[0] * m8.RSH + d[2] * m8.RSL
    xz = s * m8._f - l * m8._lft; v = np.array([xz[0], d[1], xz[1]]); return v / np.linalg.norm(v)
def cam_at(t, W=1920, H=1080):
    c = m8.Cam(t); return make_cam(tuple(sl2uw(c.pos)[0]), -c.phi - 10.0, c.pitch, c.vf, W, H)

# ---------------------------------------------------------------- the hall from the previz layout
def pond_surface():
    """the pond's surface (final30_surf.world_pond: the forest of standing leaves, the flowers, the 6 pads cleared off the dive): one layout
    for the air and under water (r30 续 9).  Imported here, late (final30_surf imports this module)"""
    sys.modules.setdefault('final30_under', sys.modules[__name__])      # (run as __main__: the same module, not a second copy)
    import final30_surf
    return final30_surf.surface()
def world_from_previz(seed=7, surf=True):
    rng = np.random.default_rng(seed + 300)
    names = [n for n in NAMES if n not in ('玄奘',)]; rng.shuffle(names)
    L0 = LAYOUT[0]
    xz = seg_make(L0['C'], L0['u'], L0['L'], L0['r'], '玄奘', 'x', yc=L0['yc'], seed=3); xz['label'] = True
    segs = [xz]
    tc = np.arange(49.85, 57.0, 1 / 30.0); CP = np.array([cam_at(t).pos for t in tc])
    for k, r in enumerate(S8['roots']):
        Q0, Q1 = u2uw(r[:3])[0], u2uw(r[3:6])[0]; R = r[6] * U_
        d0 = np.min(np.linalg.norm(CP - Q0, axis=1)); d1 = np.min(np.linalg.norm(CP - Q1, axis=1))
        A_, C_ = (Q1, Q0) if d0 < d1 else (Q0, Q1)          # the cut face looks toward where the camera goes (pond9's aisle)
        u = C_ - A_; u[1] = 0; Lr = float(np.linalg.norm(u)); u /= Lr
        g = seg_make(C_, u, Lr, R, names[k % len(names)], 'n', yc=R * 0.52, seed=len(segs) + 3); g['label'] = True
        segs.append(g)
    # surface: every previz pad in the region floats, except 玄奘's (it stands, 1.05 m up)
    LV = SCN['leaves']; leaves = []
    P = u2uw(np.stack([np.array(LV['x']), np.zeros(len(LV['x'])), np.array(LV['z'])], -1))
    X0, X1, Z0, Z1 = REGION_P
    for i in range(len(LV['x'])):
        x, z = P[i, 0], P[i, 2]
        if not (X0 - 2 < x < X1 + 2 and Z0 - 2 < z < Z1 + 2) or LV['r'][i] * U_ < 0.05: continue     # (one previz pad is hidden with r = 0)
        leaves.append(dict(x=float(x), z=float(z), R=float(LV['r'][i] * U_), rot=float(rng.uniform(0, 6.28)), kind='n', name=None, seg=-1, idx=i))
    i_xz = int(np.argmin([math.hypot(l['x'] - m8.UW_LEAF[0], l['z'] - m8.UW_LEAF[1]) for l in leaves]))
    lxz = leaves[i_xz]; lxz.update(kind='x', name='玄奘', seg=0)
    stems = []
    for s in S8['stems']:
        Pt, Pb = u2uw(s[:3])[0], u2uw(s[3:6])[0]
        j = int(np.argmin([math.hypot(l['x'] - Pt[0], l['z'] - Pt[2]) for l in leaves]))
        top = np.array([leaves[j]['x'], YS - 0.03, leaves[j]['z']]); base = np.array([Pb[0], -0.05, Pb[2]])
        stems.append(make_stem(base, top, rng, r=rng.uniform(0.032, 0.05), kind='n', leaf=j, name=None))
    st = make_stem(xz['top'], np.array([lxz['x'], YS + 1.05, lxz['z']]), rng, r=0.058, kind='x', leaf=i_xz, name='玄奘', n=10, bend=0.22)
    stems.append(st)
    stand = [dict(x=lxz['x'], z=lxz['z'], h=1.05, R=lxz['R'] * 1.12, kind='x', name='玄奘', leaf=i_xz, n=nz(np.array([0.30, 1.0, -0.62])), rot=lxz['rot'])]
    W = dict(segs=segs, leaves=leaves, stems=stems, stand=stand, rng=rng)
    W['float'] = [l for i, l in enumerate(leaves) if i != i_xz]
    # pond9's dressing on the new layout: the pink lotus from 玄奘's node, rolled young leaves, 藕带, mud decals
    flowers = [(xz, np.array([-0.62, YS + 0.78, 8.15]))]
    for g in segs[1:40]:
        if rng.random() < 0.12: flowers.append((g, np.array([g['top'][0] + rng.normal(0, 0.4), YS + rng.uniform(0.4, 0.9), g['top'][2] + rng.normal(0, 0.4)])))
    def lane_hit(Pts, rad=0.45):
        Pts = np.asarray(Pts, float); return bool((np.linalg.norm(Pts[:, None] - CP[None], axis=-1) < rad).any())
    W['flowers'] = []
    for g, top in flowers:
        b = g['top'] + np.array([rng.normal(0, 0.05), 0, rng.normal(0, 0.05)])
        f = make_stem(b, top, rng, r=0.030, kind='n', leaf=-1, name=None, n=10, bend=0.25); f['mat'] = 3
        if g is not xz and lane_hit(f['P']): continue
        stems.append(f); W['flowers'].append(top)
    extras = []
    for k in range(14):
        x, z = rng.uniform(-9, 9), rng.uniform(2.5, 22)
        if abs(x) < 1.0 and z < 9: continue
        e = make_stem(np.array([x, -0.05, z]), np.array([x + rng.normal(0, 0.2), rng.uniform(1.6, 3.9), z + rng.normal(0, 0.2)]), rng, r=0.022, n=6, bend=0.18)
        if lane_hit(e['P']): continue
        stems.append(e)
        p0 = e['P'][-1]; d = nz(np.array([rng.normal(0, 0.25), 1.0, rng.normal(0, 0.25)]))
        extras.append(dict(P=np.array([p0, p0 + d * 0.22, p0 + d * 0.46 + np.array([rng.normal(0, 0.03), 0, 0])]), r=np.array([0.034, 0.042, 0.03]), mat=4))
    for g in segs[:46]:
        if g['name'] != '玄奘' and rng.random() > 0.45: continue
        d = -g['u'] if rng.random() < 0.6 else nz(np.cross(g['u'], Y_) * rng.choice([-1, 1]) - g['u'] * 0.5)
        p = g['K'] - g['u'] * g['rk'] * 0.4; p = np.array([p[0], 0.035, p[2]]); pts = [p]
        for j in range(4):
            d = nz(d + np.array([rng.normal(0, 0.25), 0, rng.normal(0, 0.25)])); p = p + d * rng.uniform(0.25, 0.4)
            pts.append(np.array([p[0], 0.03 - 0.012 * j, p[2]]))
        extras.append(dict(P=np.array(pts), r=np.linspace(0.026, 0.016, len(pts)), mat=5))
    W['extras'] = extras
    hero_top = flowers[0][1]
    if surf:
        # r30 续 9 (user: all as recommended): the surface is the pond's (final30_surf) -- the 6 pads cleared off the dive go, the forest's
        # pads stand (their previz stems go, the forest's own stems come in), the flowers are the pond's (the pink lotus at r25, its stalk
        # from 玄奘's node).  Everything above was drawn as before, so the hall's random draws (pads' turn, stems, 藕带, mud) don't move.
        S = pond_surface(); X0, X1, Z0, Z1 = REGION_P
        stand_by = {s['idx']: s for s in S['stand'] if s['kind'] != 'x'}
        gone = set(S['info']['cleared']) | set(stand_by)
        uwi = {l['idx']: k for k, l in enumerate(leaves)}
        stems[:] = [s for s in stems if s.get('mat') != 3 and not (s.get('leaf', -1) >= 0 and s['kind'] == 'n' and leaves[s['leaf']]['idx'] in gone)]
        for l in leaves:
            if l['idx'] in S['info']['cleared']: l['skip'] = True
            elif l['idx'] in stand_by: l['stand'] = stand_by[l['idx']]['h']
        W['float'] = [l for k, l in enumerate(leaves) if k != i_xz and 'skip' not in l and 'stand' not in l]
        for idx, s in stand_by.items():
            if idx in uwi: stand.append(dict(s, leaf=uwi[idx]))
        W['flowers'] = []
        for s in S['stems']:
            if s.get('mat') == 3:
                top = s['P'][-1]
                if s.get('hero') or (X0 < top[0] < X1 and Z0 < top[2] < Z1):
                    stems.append(dict(s, P=s['P'].copy(), r=s['r'].copy())); W['flowers'].append(np.asarray(top, float))
            elif s['kind'] == 'n' and s['leaf'] >= 0:
                idx = S['leaves'][s['leaf']]['idx']
                if idx in stand_by and idx in uwi: stems.append(dict(s, P=s['P'].copy(), r=s['r'].copy(), leaf=uwi[idx]))
        hero_top = S['flowers'][0]
        W['surf'] = dict(cleared=sorted(set(S['info']['cleared']) & set(uwi)), stand=len(stand) - 1, flowers=len(W['flowers']))
    # r30 (user: clear them, as the keyframes): no stem within CLEAR_R (horizontal) of the lens path (F8a kept 1.7 m clear);
    # the pads stay (the pond above is shared with 36–49.5 s), only their stems go.  玄奘's own stem and its lotus stalk stay.
    def seg_dist(P):                                   # horizontal, as pond9's KEEPOUT (F8a kept 1.7 m clear around its camera)
        a, b = P[:-1, [0, 2]], P[1:, [0, 2]]; ab = b - a; C2 = CP[:, [0, 2]]
        tt = np.clip((((C2[:, None, :] - a[None]) * ab[None]).sum(-1)) / np.maximum((ab * ab).sum(-1), 1e-9)[None], 0, 1)
        return float(np.min(np.linalg.norm(C2[:, None, :] - (a[None] + tt[..., None] * ab[None]), axis=-1)))
    keep = []
    for st in stems:
        hero = st.get('name') == '玄奘' or (st.get('mat') == 3 and np.allclose(st['P'][-1], hero_top))
        if hero or seg_dist(st['P']) >= CLEAR_R: keep.append(st)
    gone = [st for st in stems if not any(st is k_ for k_ in keep)]
    W['cleared'] = len(stems) - len(keep); stems[:] = keep
    # the rolled young leaves sat on top of some of those stems: they go with them (r30 续 4: one floated at 50.3 s)
    W['extras'] = [x for x in W['extras'] if not (x['mat'] == 4 and any(np.allclose(x['P'][0], st['P'][-1]) for st in gone))]
    dec = [dict(x=rng.uniform(-11, 11), z=rng.uniform(-4, 26), R=rng.uniform(0.18, 0.5), rot=rng.uniform(0, 6.28), kind='leaf', seed=k) for k in range(170)]
    dec += [dict(x=rng.uniform(-8, 8), z=rng.uniform(-2, 16), R=rng.uniform(0.07, 0.11), rot=rng.uniform(0, 6.28), kind='pod', seed=k) for k in range(40)]
    W['decals'] = dec
    return W

# ---------------------------------------------------------------- the face textures (copied from f9b.py: F8b's face after the sweep)
def face_read(N=1024, ems=1.0):
    col, disc, em, holes, srcs, hm, hid, hq = face_texture2(N, seed=5, lamp_dir=(0.0, 0.0), dim=False)
    alb = np.clip(col / (0.192 * hexlin('#FFE3B8'))[None, None], 0, 0.92)
    cards = np.asarray(section_cards(N, holes, N * 0.47)).astype(np.float32) / 255
    pa = cards[..., 3]
    alb = alb * (1 - pa[..., None]) + (cards[..., :3] ** 2.2) * 0.70 * pa[..., None]
    c = N / 2; yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    X, Y = (xx + 0.5 - c) / (N * 0.47), (yy + 0.5 - c) / (N * 0.47); r = np.hypot(X, Y)
    n1 = cv2.resize(fbm_tile(256, 1.7, 41, kmin=4), (N, N)); n2 = cv2.resize(fbm_tile(256, 1.1, 42, kmin=12), (N, N))
    th = np.arctan2(Y, X)
    lowleft = np.clip(0.5 + 0.5 * np.cos(th - math.radians(135)), 0, 1)
    ring = smoothstep(0.74 - 0.10 * lowleft, 0.95, r) * np.clip(0.55 + 0.35 * n1 + 0.25 * lowleft, 0, 1)
    streak = np.clip(np.sin((X * 0.62 + Y * 0.78) * 38 + 2.5 * n2), 0, 1) ** 6 * smoothstep(0.35, 0.9, r) * lowleft * 0.55
    a2 = np.clip(ring + streak * (1 - hm) * 0.8, 0, 0.92) * (r < 1.02)
    silt = SILT[None, None] * (0.85 + 0.12 * n1 + 0.05 * n2)[..., None]
    alb = alb * (1 - a2[..., None]) + silt * a2[..., None]
    em = em * ems * (1 - a2[..., None])
    return dict(alb=alb.astype(np.float32), em=em.astype(np.float32), N=N)
_FACES = {}
def face_at(t):
    """F8a's silted face (faint glow leaking) -> F8r's reveal, lit layer by layer (face_reveal_parts, lv_at) -> F8b's swept face (face_w)"""
    if 'a' not in _FACES:
        a = face_leak(amt=0.16); b = face_read(1024)
        a2 = dict(alb=cv2.resize(a['alb'], (1024, 1024), interpolation=cv2.INTER_LINEAR), em=cv2.resize(a['em'], (1024, 1024), interpolation=cv2.INTER_LINEAR), N=1024)
        _FACES.update(a=a2, b=b)
    wA, wR, wB = face_w(t)
    A, B = _FACES['a'], _FACES['b']
    if wR <= 0:
        if wB <= 0: return A
        if wA <= 0 and wB >= 1: return B
        return dict(alb=A['alb'] * wA + B['alb'] * wB, em=A['em'] * wA + B['em'] * wB, N=1024)
    if 'r' not in _FACES: _FACES['r'] = face_reveal_parts(1024)
    R = _FACES['r']
    emR = sum(w * m for w, m in zip(face_em_w(t), R['M']))
    return dict(alb=A['alb'] * wA + R['alb'] * wR + B['alb'] * wB, em=A['em'] * wA + emR * wR + B['em'] * wB, N=1024)

# ---------------------------------------------------------------- per-time options (keyframe settings, eased between their times)
def lant_at(t):
    j = int(np.clip(round((t - 40.0) * 60) - 1, 0, len(S8['lant']) - 1)); r = S8['lant'][j]
    return u2uw(r[:3])[0], float(r[3])
def opt_at(t, faces=True):
    w = float(smoothstep(51.0, 52.5, t)); w2 = float(smoothstep(52.9, 54.0, t))
    lp, la = lant_at(t)
    LI = (3.0 * (1 - w) + 0.9 * w) * la
    return dict(faces={0: face_at(t)} if faces else {}, lamps=[(lamp_light(t), WARM, LI), face_light(t)], xflow=0.6 + 0.3 * w, stem_rim=0.5, xstem=0.8 + 0.2 * w, label_em=0.6 + 0.2 * w,
                face_ao=0.62 + 0.28 * w, lamp_floor=1.0 - 0.55 * w2, lm_res=0.012, label_alpha={'x': 0.97}, spot=(np.array([-0.25, 0.30, 5.6]), 0.62, 1.5, 3.0),
                lamp_fog=1.0 - 0.75 * w2, sh_fill=0.2 * w * (1 - w2), sh_rad=1.1 + 1.4 * w * (1 - w2))

# ---------------------------------------------------------------- the fish (final30_chars), placed and lit as fish9.place did
FORM = (49.95, 50.25)                                 # r30 续 14: the fish forms head first at full size (F8w) where the previz grows it
def fish_pose(t):
    B = SCN['bird']; i = int(np.clip(round((t - SCN['t0']) * SCN['fps_samples']), 0, len(B) - 1)); b = B[i]
    import final30_chars as FC
    P = u2uw(b[:3])[0]; Fv = udir2uw(b[3:6]); Uv = udir2uw(b[6:9])
    if FORM[0] <= t < FORM[1]: return FC.Pose(P, Fv, Uv, U_), 1.0
    return FC.Pose(P, Fv, Uv, U_ * max(b[11], 1e-3)), float(b[11])

# ---------------------------------------------------------------- details (r30 续 4): the fish's tail beat, marine snow, the lantern
def _fish_speed(t):
    B = SCN['bird']; f = SCN['fps_samples']
    i = int(np.clip(round((t - SCN['t0']) * f), 1, len(B) - 2))
    return float(np.linalg.norm(np.array(B[i + 1][:3]) - np.array(B[i - 1][:3])) * U_ * f / 2)
_SW = {}
def fish_rig(t):
    """tail beat (r30: the amplitude follows the swimming speed, almost none when it stops); phase integrated at 240 Hz"""
    if 'tt' not in _SW:
        tt = np.arange(49.85, 58.0 + 1e-9, 1 / 240.0)
        v = np.array([_fish_speed(x) for x in tt], np.float64)
        v = cv2.GaussianBlur(v[None], (0, 0), 12)[0]                          # 0.05 s
        freq = 1.0 + 1.5 * np.clip(v / 2.0, 0, 1)
        _SW.update(tt=tt, v=v, ph=np.concatenate([[0.0], np.cumsum(2 * np.pi * freq[:-1] / 240.0)]))
    v = float(np.interp(t, _SW['tt'], _SW['v'])); ph = float(np.interp(t, _SW['tt'], _SW['ph']))
    return dict(swim=1.6 * min(max(v / 2.0, 0.0), 1.0) ** 0.7 + 0.12, phase=ph)

SNOW_DENS = 0.8                                       # specks per m3 (ov9.particles: 1500 inside F8a's frustum within 11 m)
def snow_field(seed=21):
    """persistent marine snow around the lens path (ov9.particles re-draws random specks per frame: they would flicker)"""
    tc = np.arange(49.85, 57.0, 1 / 30.0); CP = np.array([cam_at(t).pos for t in tc])
    lo = CP.min(0) - 12.0; hi = CP.max(0) + 12.0; lo[1] = 0.03; hi[1] = YS - 0.06
    rng = np.random.default_rng(seed); n = int(np.prod(hi - lo) * SNOW_DENS)
    P = lo + rng.random((n, 3)) * (hi - lo)
    m = []                                            # F8a's motes in the hero shaft (f9a.py shaft_pts)
    for k in range(70):
        tt_ = rng.random(); base = np.array([-0.7, 0.35, 6.5]) + rng.normal(0, 0.45, 3) * np.array([1, 0.2, 1])
        m.append(base + LW * tt_ * 7.0)
    P = np.vstack([P, np.array(m)])
    return P, rng.random(len(P)), rng.random((len(P), 3)) * 2 * np.pi
def snow_at(t, F):
    P0, r, ph = F; dt = t - 49.85
    P = P0 + np.stack([0.03 * np.sin(0.5 * dt + ph[:, 0]), -0.012 * dt + 0.02 * np.sin(0.7 * dt + ph[:, 1]), 0.03 * np.sin(0.45 * dt + ph[:, 2])], -1)
    return P, r
def particles3d(hdr, cam, tr, ctx, P, rr, dmax=11.0, amp=1.0, kk=None):
    """ov9.particles' shading for persistent specks: moonlight at the speck (canopy, shadow), ambient, the water; gauss or bokeh"""
    from ov9 import light_at
    from frames import bokeh
    H, W = hdr.shape[:2]; sc = W / 1920
    sx, sy, z = cam.project(P); d = np.linalg.norm(P - cam.pos[None], axis=1)
    ok = (z > 0.3) & (d < dmax) & (sx > -20) & (sx < W + 20) & (sy > -20) & (sy < H + 20) & (P[:, 1] > 0.02) & (P[:, 1] < YS - 0.05)
    idx = np.nonzero(ok)[0]
    if idx.size == 0: return 0
    L, v = light_at(P[idx], ctx)
    Tc = tr['Tc']; n = 0
    for k in np.argsort(-d[idx]):
        i = idx[k]
        xi, yi = int(np.clip(sx[i], 0, W - 1)), int(np.clip(sy[i], 0, H - 1))
        if Tc[yi, xi] < d[i]: continue
        tm = np.exp(-SIG_T * d[i])
        b = (L[k] * 0.35 + AMB_TOP * P_['amb'] * 0.6) * tm * amp * (0.4 + 0.6 * rr[i]) * (1.0 if kk is None else kk[i])
        size = 0.004 * cam.F / d[i]
        if size > 2.2 * sc: bokeh(hdr, sx[i], sy[i], size * 1.6, hexlin('#CFE8E0') * b.mean() * 4, amp=0.10, rim=0.45)
        else: add_gauss(hdr, sx[i], sy[i], max(0.55 * sc, size * 0.6), hexlin('#E8F2EA'), amp=float(b.mean()) * 6 * (1 + 2.5 * v[k]))
        n += 1
    return n
def lantern_at(hdr, cam, tr, t):
    """ov9.lantern3d on the previz path, faded in with it (50.4–50.95 s); its size and glow from the keyframes (lant_look)"""
    from hero8 import lantern, bubble
    from frames2 import paste_rgba
    lp, la = lant_at(t)
    if la <= 0.01: return
    H, W = hdr.shape[:2]; sc = W / 1920
    sx, sy, z = cam.project(np.asarray(lp, float)[None])
    if z[0] <= 0.05: return
    h0 = hdr.copy(); lk = lant_look(t)
    d = float(np.linalg.norm(np.asarray(lp) - cam.pos)); Hl = LANT_H * cam.F / d
    col, al, em, cen = lantern(Hl)
    x0, y0 = int(sx[0] - cen[0]), int(sy[0] - cen[1])
    tm = float(np.exp(-SIG_T * d).mean())
    paste_rgba(hdr, col * (0.6 + 0.4 * tm), al, x0, y0)
    h, w = al.shape
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xa < xb and ya < yb: hdr[ya:yb, xa:xb] += em[ya - y0:yb - y0, xa - x0:xb - x0] * lk['amp']
    add_gauss(hdr, sx[0], sy[0], lk['s1'] * Hl, WARM, amp=lk['a1'])
    add_gauss(hdr, sx[0], sy[0], lk['s2'] * Hl, WARM, amp=lk['a2'])
    bubble(hdr, sx[0], sy[0] + Hl * 0.06, Hl * 1.25 * 0.62, sc, amp=0.9, warm=0.6)
    if la < 1.0: hdr[:] = h0 + (hdr - h0) * la

# ---------------------------------------------------------------- details 2 (r30 续 4): the lantern's size / glow / light, the reveal (F8r), silt, bubbles
K_MOON_KEYS = (K_MOON, 1.08, 1.0, 1.0, 0.25)        # moonlight at 51.0 / 52.9 / 54.0 against F8a / F8r / F8b (52.9: 1.0 -> 3.9 pt off, 1.15 -> 1.8 / L* +1.9);
K_MOON_T = (51.0, 52.9, 54.0, 57.0, 59.2)             # r30 续 6: held to 57.0, then down to F9's dark window by 59.2 (0.5 -> 9.9 pt off, 0.25 -> 3.3)
def k_moon(t): return keyed(t, K_MOON_KEYS, K_MOON_T)
LANT_H = 0.245                                        # m: on the previz path this draws F8a's lantern (Hl 86 px at 51.0) and F8b's (190 px at 54.0)
_LK_T = (51.0, 52.9, 54.0)
_LK = dict(s1=(0.237, 0.57, 0.90), s2=(0.92, 2.45, 3.50), a1=(0.81, 0.77, 0.36), a2=(0.09, 0.10, 0.0), amp=(0.9, 0.85, 0.8))
# r31: from 54.0 s no wide glow (F8b's warm fog over the whole frame, 3.5 Hl, lifted every dark to L* 21+) and the near one halved
def keyed(t, vals, ts=_LK_T):
    """piecewise smoothstep between the values at the keyframe times (held outside)"""
    if t <= ts[0]: return float(vals[0])
    for i in range(len(ts) - 1):
        if t <= ts[i + 1]:
            w = float(smoothstep(ts[i], ts[i + 1], t)); return float(vals[i] * (1 - w) + vals[i + 1] * w)
    return float(vals[-1])
def lant_look(t):
    """the lantern's glow in units of its drawn height Hl: F8a (0.38 m, sigma 0.09 / 0.35 F/d, amp 0.9) -> F8r (out of frame, its warmth
    leaks in: 460 px, 0.10) -> F8b (a 0.10 m lantern 0.53 m from the lens: sigma 197 / 765 px, amp 0.8)"""
    return {k: keyed(t, v) for k, v in _LK.items()}
_FF = {}
def face_frame():
    """玄奘's cut face: centre, normal u (out of the face), radius, in-plane axes"""
    if not _FF:
        W = _CTX['W'] if 'W' in _CTX else world_from_previz()
        xz = W['segs'][0]; seg_extra(xz)
        E1 = nz(np.cross(Y_, xz['u'])); _FF.update(C=xz['C'], u=xz['u'], rf=xz['rf'], E1=E1, E2=np.cross(xz['u'], E1))
    return _FF
def facept(X, Y, out=0.0):
    """face-plane point at normalised (X right, Y down) as seen from the front, pushed out along the normal by out (m) (reveal25.py)"""
    F = face_frame(); return F['C'] + F['u'] * out + F['rf'] * (X * F['E1'] - Y * F['E2'])
def tex2w(px, py, N=1024):
    return facept((px - N / 2) / (N * 0.47), (py - N / 2) / (N * 0.47), 0.002)
READ_U = 0.30                                         # F8b: the lamp 0.30 m in front of the face
def lamp_light(t, cam=None):
    """where the lantern's light comes from: the lantern itself until it sinks behind the face plane (53.3 s on: the previz parks it
    0.2 m behind the face, above the 藕); then the point on the lens ray through it 0.30 m in front of the face, as F8b lit it
    (on screen the same place; the face lit from the front)"""
    lp, la = lant_at(t); F = face_frame()
    du = float((lp - F['C']) @ F['u'])
    if du >= READ_U: return lp
    if cam is None: cam = cam_at(t)
    D = lp - cam.pos; s = (READ_U - float((cam.pos - F['C']) @ F['u'])) / float(D @ F['u'])
    return cam.pos + D * s
def lv_at(t):
    """the reveal's layer ramps (world8.ts uLB / uLC / uLH / uLR)"""
    c = lambda x: min(max(x, 0.0), 1.0)
    return dict(base=c((t - 52.55) / 0.5), centre=c((t - 52.55) / 0.3), chapters=c((t - 52.7) / 0.35), rim=c((t - 52.9) / 0.4))
FLC = hexlin('#FFD9A8')
def face_light(t):
    """F8r: the lit table of contents throws a little warm light onto the mud and the silt in front of it (from just behind the face
    plane); gone once the lantern reads (F8b has none)"""
    L = lv_at(t)
    return facept(0, 0, -0.03), FLC, 0.07 * (0.5 * L['centre'] + 0.5 * L['chapters']) * (1 - float(smoothstep(53.3, 54.0, t)))
def face_reveal_parts(N=1024):
    """F8r's face (reveal25.face_reveal: all 8 cards in their holes, the silt swept off by the tail) split into what the layer ramps
    multiply: the albedo, and 7 emission maps for centre, chapters, rim, base, base*centre, base*chapters, base*rim, each already
    times (1 - silt)^1.5; rounded to half floats, as the GPU reads them"""
    from face8b import WEST
    col, disc, em0, holes, srcs, hm, hid, hq = face_texture2(N, seed=5, lamp_dir=(0.0, 0.0), dim=False)
    alb = np.clip(col / (0.192 * hexlin('#FFE3B8'))[None, None], 0, 0.92)
    cards = np.asarray(section_cards(N, holes, N * 0.47, skip=None)).astype(np.float32) / 255
    pa = cards[..., 3]; cl = cards[..., :3] ** 2.2
    alb = alb * (1 - pa[..., None]) + cl * 0.70 * pa[..., None]
    c = N / 2; R = N * 0.47
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    X, Y = (xx + 0.5 - c) / R, (yy + 0.5 - c) / R; r = np.hypot(X, Y); th = np.arctan2(Y, X)
    mC = (hid == 200).astype(np.float32); mH = ((hid >= 0) & (hid < 8)).astype(np.float32); mR = ((hid >= 100) & (hid != 200)).astype(np.float32)
    wk = np.where(hid == WEST, 1.5, 1.0).astype(np.float32)
    cream, amber = hexlin('#FFF0D6'), hexlin('#FFD08E')
    Mc = em0 * (4 * mC)[..., None] + cl * (pa * mC * 1.4)[..., None] * cream \
        + hexlin('#7FE3FF') * (smoothstep(0.16, 0.135, r) * smoothstep(0.115, 0.135, r) * 1.6)[..., None]
    Mh = em0 * (4 * mH)[..., None] + cl * (pa * mH * 0.9 * wk)[..., None] * amber
    Mr = em0 * (4 * mR)[..., None] + cl * (pa * mR * 0.9 * wk)[..., None] * amber
    warm = hexlin('#FFC98A')
    gc = np.exp(-np.clip(r / 0.15 - 1, 0, None) / 0.9)
    gh = np.zeros_like(r)
    for kk, h in enumerate(holes):
        a_ = math.radians(h['ang']); hx, hy = (h['c'][0] - c) / R, (h['c'][1] - c) / R
        s_ = (X - hx) * math.cos(a_) + (Y - hy) * math.sin(a_); t_ = -(X - hx) * math.sin(a_) + (Y - hy) * math.cos(a_)
        qh = np.sqrt((s_ / 0.205) ** 2 + (t_ / 0.172) ** 2)
        gh = gh + (1.6 if kk == WEST else 0.45) * np.exp(-np.clip(qh - 1, 0, None) / 0.45)
    gr = np.zeros_like(r)
    for s in srcs:
        qh = np.hypot(X - (s['c'][0] - c) / R, Y - (s['c'][1] - c) / R) / 0.05
        gr = gr + 0.6 * np.exp(-np.clip(qh - 1, 0, None) / 0.8)
    fl = alb * (1 - hm)[..., None]
    Mb = fl * 0.30 * hexlin('#FFE3C0'); Gc = fl * (gc * 0.30)[..., None] * warm; Gh = fl * (gh * 0.30)[..., None] * warm; Gr = fl * (gr * 0.30)[..., None] * warm
    # silt: the tail came in over 西行 (right), swept through the middle and left over the upper-left rim (reveal25.py, SILT_ON = 1)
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
    ridge = 0.35 * np.exp(-((dist - wb - 0.10) / 0.07) ** 2) * (1 - smoothstep(0.85, 1.0, r))
    across = (X - q0[0]) * (-dq[1]) + (Y - q0[1]) * dq[0]
    streak = np.clip(np.sin(across * 46 + 2.5 * n2), 0, 1) ** 3
    tear = smoothstep(0.55, 0.95, tq) * smoothstep(0.55, 0.95, r) * smoothstep(wb + 0.35, wb, dist)
    a2 = np.clip(base + ridge, 0, 1) * (1 - clear) * (1 - 0.6 * tear * (1 - streak))
    a2 = np.clip(a2, 0, 0.92) * (r < 1.02)
    hb = cv2.GaussianBlur(hm, (0, 0), N / 160); hs = cv2.GaussianBlur(hm, (0, 0), N / 330)
    a2 = cv2.GaussianBlur(a2.astype(np.float32), (0, 0), N / 400)
    silt = SILT[None, None] * (0.78 + 0.14 * n1 + 0.06 * n2)[..., None] * (1 - 0.15 * hb - 0.35 * hs)[..., None]
    albR = alb * (1 - a2[..., None]) + silt * a2[..., None]
    k15 = ((1 - a2) ** 1.5)[..., None]
    q = lambda a: np.asarray(a, np.float32).astype(np.float16).astype(np.float32)
    return dict(alb=q(albR), M=[q(m * k15) for m in (Mc, Mh, Mr, Mb, Gc, Gh, Gr)], N=N, holes=holes, srcs=srcs)
def face_w(t):
    """F8a's silted face -> the reveal (the tail sweeps 52.42–52.6, the fish's body hides most of it) -> F8b's read face (53.3–53.7,
    西行's card leaves its hole as the page slides out)"""
    s_in = float(smoothstep(52.42, 52.6, t)); s_out = float(smoothstep(53.3, 53.7, t))
    return 1 - s_in, s_in * (1 - s_out), s_out
def face_em_w(t):
    L = lv_at(t); b = L['base']
    return [L['centre'], L['chapters'], L['rim'], b, b * L['centre'], b * L['chapters'], b * L['rim']]

# silt the tail kicked off the face: F8r's ring and plume (52.42–53.45, world8.ts's silt sprites), F8b's cloud drifting up-left (53.0–56.5)
_SB = {}
def _silt_consts():
    if not _SB:
        rng = np.random.default_rng(29)
        _SB['ring'] = [(j * 2.399 + rng.normal(0, 0.15), rng.uniform(0.95, 1.15), rng.random(), rng.uniform(0.0, 0.04), rng.uniform(0.025, 0.045)) for j in range(30)]
        _SB['plume'] = [rng.normal(0, 1.0, 3) for j in range(44)]
    return _SB
def silt_ctl(t):
    so = float(smoothstep(52.42, 52.6, t)) * (1 - float(smoothstep(53.0, 53.45, t))); su = min(max((t - 52.42) / 1.0, 0.0), 1.0)
    cl = float(smoothstep(53.0, 53.6, t)) * (1 - float(smoothstep(55.5, 56.5, t)))
    return so, su, cl
SILT_NB = 78                                          # 30 ring + 44 plume + 4 cloud, fixed slots (alpha 0 when off)
def silt_blobs(t, cam):
    """every silt puff at t: (p, R m, a, stretch, screen angle deg, amt, noise (n0, k1, k2, max), light (amb, moon, lamp, face))"""
    so, su, cl = silt_ctl(t); K = _silt_consts(); F = face_frame(); out = []
    for (a, rrk, uo, yo, R0) in K['ring']:                # pushed off the rim, a little in front of the face (heaviest lower-left)
        ll = 0.5 + 0.5 * math.cos(a - math.radians(135)); rr = (0.92 + 0.30 * su) * rrk
        p = facept(rr * math.cos(a), rr * math.sin(a), 0.02 + (0.04 + 0.10 * su) * uo) + Y_ * yo
        out.append((p, R0 * (1 + 0.6 * su), (0.40 + 0.45 * ll) * so, 1.8, math.degrees(a) + 90, 0.40, (0.75, 0.30, 0.12, 1.3), (1.5, 0.35, 0.35, 0.16)))
    FP = fish_pose(min(t, 52.9))[0].P                    # the wake off the upper-left rim toward the fish, rolling into a curl
    PL0 = facept(-0.70, -0.66, 0.04)
    q0 = np.array([float(v[0]) for v in cam.project(PL0[None])[:2]]); q1 = np.array([float(v[0]) for v in cam.project(FP[None])[:2]])
    B0 = nz(FP - PL0); B1 = nz(np.cross(B0, Y_)); B2 = np.cross(B1, B0); Lw = float(np.linalg.norm(FP - PL0))
    grow = 1 + 0.8 * max(t - 52.9, 0.0)
    for j, g in enumerate(K['plume']):
        s_ = j / 43.0; ph = 2.2 * math.pi * s_ ** 1.3; rad = 0.035 + 0.05 * s_
        p = PL0 + B0 * (0.50 * s_ * Lw) + (B2 * math.sin(ph) + B1 * (math.cos(ph) - 1)) * rad * s_ + g * (0.008 + 0.012 * s_)
        ang = math.degrees(math.atan2(q1[1] - q0[1], q1[0] - q0[0])) + math.degrees(ph) * 0.35
        out.append((p, (0.016 + 0.035 * s_) * grow, (1.0 - 0.55 * s_) * so, 2.8 - 1.2 * s_, ang, 0.40, (0.75, 0.30, 0.12, 1.3), (1.5, 0.8, 0.35, 0.3)))
    rimL = tex2w(1024 * 0.5 - 1024 * 0.47 * 0.95, 1024 * 0.5 + 1024 * 0.47 * 0.35)
    drift = (-F['E1'] * 0.06 + Y_ * 0.05) * (t - 54.0); gr = 1 + 0.15 * (t - 54.0)
    for (p, R, a) in ((rimL + F['u'] * 0.10 - F['E1'] * 0.05, 0.16, 1.0), (rimL + F['u'] * 0.20 - F['E1'] * 0.22 + Y_ * 0.12, 0.20, 0.8),
                      (rimL + F['u'] * 0.25 - F['E1'] * 0.42 + Y_ * 0.30, 0.24, 0.55), (tex2w(512, 512 + 1024 * 0.47) + F['u'] * 0.15 - F['E1'] * 0.05, 0.18, 0.7)):
        # f9b.silt_cloud: an upright ellipse rp x 0.62 rp = a puff of radius 0.62 R stretched 1 / 0.62 along x
        out.append((p + drift, 0.62 * R * gr, a * cl, 1 / 0.62, 0.0, 0.35, (0.5, 0.4, 0.25, 1.5), (0.9, 0.0, 1.0, 0.0)))
    return out
def silt_lit(t, cam, ctx):
    """the puffs with their light: ambient + the moon at the puff (backlit, like the snow) + the lantern + the face (FLI is tuned for the
    mud; this close it would turn the silt orange)"""
    from ov9 import light_at
    B = silt_blobs(t, cam); o = opt_at(t); (LP, _, LI) = o['lamps'][0]; (FL, _, FLI) = o['lamps'][1]
    Lmoon = light_at(np.array([b[0] for b in B]), ctx)[0]
    res = []
    for b, Lm_ in zip(B, Lmoon):
        p = b[0]; ka, km, kl, kf = b[7]
        Lm = AMB_TOP * P_['amb'] * ka + Lm_ * km + WARM * kl * LI / (float(np.sum((p - LP) ** 2)) + 0.1) + FLC * (kf * FLI) / (float(np.sum((p - FL) ** 2)) + 0.05)
        res.append((*b[:7], Lm))
    return res
_NZ = {}
def silt_draw(hdr, cam, tr, ctx, t):
    """reveal25.puffs for every puff: soft, depth tested, noise-broken alpha, lit, the water's transmission and in-scatter at its distance"""
    from ov9 import fog_at
    H, W = hdr.shape[:2]
    if (W, H) not in _NZ:
        _NZ[(W, H)] = (cv2.resize(fbm_tile(256, 1.8, 5, kmin=3), (W, H)), cv2.resize(fbm_tile(256, 1.2, 6, kmin=8), (W, H)))
    NZ1, NZ2 = _NZ[(W, H)]; n = 0
    ts = 49.85 + round((t - 49.85) * 120) / 120.0; m0 = P_['moon']; P_['moon'] = 5.5 * k_moon(ts)     # the table's row (120 Hz) and its moon
    lit = silt_lit(ts, cam_at(ts, W, H), ctx); P_['moon'] = m0
    for (p, R, a, st, ang, amt, nzk, Lm) in lit:
        if a * amt <= 1e-4: continue
        d = float(np.linalg.norm(p - cam.pos)); sx, sy, z = cam.project(p[None])
        if z[0] <= 0.05: continue
        c = (float(sx[0]), float(sy[0])); rp = R * cam.F / d; ext = 3.2 * rp * max(st, 1.0)
        x0, x1 = int(max(0, c[0] - ext)), int(min(W, c[0] + ext)); y0, y1 = int(max(0, c[1] - ext)), int(min(H, c[1] + ext))
        if x0 >= x1 or y0 >= y1: continue
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        dx, dy = xx - c[0], yy - c[1]
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        s_, t_ = (dx * ca + dy * sa) / (rp * st), (-dx * sa + dy * ca) / rp
        mm = a * np.exp(-(s_ * s_ + t_ * t_))
        al = np.clip(mm * np.clip(nzk[0] + nzk[1] * NZ1[y0:y1, x0:x1] + nzk[2] * NZ2[y0:y1, x0:x1], 0, nzk[3]), 0, 1) * amt
        al = al * (tr['Tc'][y0:y1, x0:x1] > d - 0.05)
        col = SILT * Lm * np.exp(-SIG_T * d) + fog_at(tr, d)[y0:y1, x0:x1] * 0.9
        hdr[y0:y1, x0:x1] = hdr[y0:y1, x0:x1] * (1 - al[..., None]) + col * al[..., None]; n += 1
    return n

# bubbles breathing out of the opened holes: F8r freed a few from the centre and 西行 as the silt lifted; F8b 1–3 over every hole, 7 over 西行
BUB_T1 = 56.0
def bubble_field(seed=31):
    """(source: -1 centre / hole k, birth, rise m/s, radius m, wobble phase, side offset m, outward m); a burst when the tail lifts
    the silt (52.48–52.65), then a steady breathing from every lit hole"""
    from face8b import WEST
    rng = np.random.default_rng(seed); B = []
    for src, n, t0 in ((-1, 3, 52.48), (WEST, 4, 52.50)):
        for j in range(n): B.append((src, t0 + rng.uniform(0, 0.15), rng.uniform(0.25, 0.55), rng.uniform(0.003, 0.007), rng.uniform(0, 6.28), rng.normal(0, 0.02), rng.uniform(0, 0.05)))
    for src, t0, per in [(-1, 53.2, 0.6)] + [(k, 53.1 if k == WEST else 53.25, 0.11 if k == WEST else 0.5) for k in range(8)]:
        tb = t0 + rng.uniform(0, per)
        while tb < BUB_T1:
            B.append((src, tb, rng.uniform(0.12, 0.20), rng.uniform(0.0018, 0.0045), rng.uniform(0, 6.28), rng.normal(0, 0.006), rng.uniform(0, 0.03)))
            tb += per * rng.uniform(0.6, 1.4)
    return B
BUB_LIFE = 3.0
def bubble_pos(b, t, holes):
    """centre (3), radius m, fade; None when not there"""
    src, tb, v, r, ph, off, du = b; age = t - tb
    if age < 0 or age > BUB_LIFE: return None
    F = face_frame()
    p0 = facept(0, 0, 0.02) if src < 0 else tex2w(*holes[src]['c']) + F['u'] * 0.018
    p = p0 + F['u'] * du + Y_ * (v * age) + F['E1'] * (off + 0.006 * math.sin(9.0 * age + ph))
    return p, r * min(1.0, age / 0.08), 1.0 - float(smoothstep(BUB_LIFE - 0.5, BUB_LIFE, age))
def bubble2(hdr, cx, cy, Rb, amp=0.6, fade=1.0):
    """hero8.bubble (no warm) with a fade that scales the darkening too (the GPU's premultiplied blend)"""
    from hero8 import MOONC_
    H, W = hdr.shape[:2]
    x0, x1 = max(0, int(cx - Rb - 4)), min(W, int(cx + Rb + 5)); y0, y1 = max(0, int(cy - Rb - 4)), min(H, int(cy + Rb + 5))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d = np.hypot(xx + 0.5 - cx, yy + 0.5 - cy) / Rb
    disk = np.clip((1 - d) * Rb / 1.2 + 0.5, 0, 1)
    rim = np.exp(-((d - 0.96) / 0.035) ** 2) + 0.35 * smoothstep(0.6, 1.0, d) * disk
    hx, hy = cx - 0.42 * Rb, cy - 0.45 * Rb
    hg = np.exp(-(((xx - hx) / (0.16 * Rb)) ** 2 + ((yy - hy) / (0.10 * Rb)) ** 2))
    hdr[y0:y1, x0:x1] = hdr[y0:y1, x0:x1] * (1 - 0.15 * disk * fade)[..., None] + MOONC_ * ((rim * 0.10 * amp + hg * 0.5 * amp) * fade)[..., None]
def bubbles_draw(hdr, cam, t):
    H, W = hdr.shape[:2]; sc = W / 1920
    if 'bub' not in _CTX: _CTX['bub'] = bubble_field()
    holes = face_holes(); n = 0
    for b in _CTX['bub']:
        q = bubble_pos(b, t, holes)
        if q is None: continue
        p, r, fa = q
        if p[1] > YS - 0.02: continue
        sx, sy, z = cam.project(p[None])
        if z[0] <= 0.05: continue
        d = float(np.linalg.norm(p - cam.pos))
        bubble2(hdr, float(sx[0]), float(sy[0]), max(1.2 * sc, r * cam.F / d), amp=0.6, fade=fa); n += 1
    return n
def face_holes():
    if 'holes' not in _CTX:
        col, disc, em0, holes, srcs, hm, hid, hq = face_texture2(1024, seed=5, lamp_dir=(0.0, 0.0), dim=False)
        _CTX['holes'], _CTX['srcs'] = holes, srcs
    return _CTX['holes']

# ---------------------------------------------------------------- details 3 (r30 续 4): the page out of 西行's hole and its light (F8b), the silver silk (F8r's
# flash, F8b lit), the gold silk (F8r dim -> F8b via the footnotes -> taut toward #02 / #07 from 56 s, as the previz threads)
# Everything here is drawn the way the GPU draws it (underfx.ts): analytic AA lines, 4 x 4 supersampled polygons, cv2.GaussianBlur, bilinear page warp.
from uw9 import STAR02, dvec
from core import add_star_sprite
PAGE_T0, PAGE_T1, PAGE_F0, PAGE_F1 = 53.35, 53.9, 56.0, 56.5
PAGE_Q = [(1150, 140), (1745, 116), (1762, 548), (1162, 540)]       # f9b.py's quad on F8b's screen
PAGE_Z = [1.30, 1.58, 1.58, 1.30]                     # f9b.py's own (r31: the lens turns to F8b's framing, so the page is clear of the 藕 again)
def page_assets():
    """the page (r31: hero8.wiki_page_answer, the answer first, lit by page_to_hdr) as half floats; its place: F8b's screen quad and
    depths, unprojected with this film's 54.0 s camera (r31: m8's reading turn gives it F8b's framing, so this is F8b's own place)"""
    if 'pg' not in _CTX:
        from hero8 import wiki_page_answer, page_to_hdr, PAGE_W, PAGE_H
        img, hl, fn, fy, kw, cone, route = wiki_page_answer(); pcol, pal, pem = page_to_hdr(img, hl, v0=0.54, kw=kw)
        q = lambda a: np.asarray(a, np.float32).astype(np.float16).astype(np.float32)
        c54 = cam_at(54.0)
        def unproj(px, py, zd):
            D = c54.ray(np.array(float(px)), np.array(float(py))); return c54.pos + D * (zd / float(D @ c54.f))
        _CTX['pg'] = dict(ca=q(np.dstack([pcol * pal[..., None], pal])), em=q(pem), fn={k: tuple(map(float, v)) for k, v in fn.items()}, W=PAGE_W, H=PAGE_H,
                          PC3=np.array([unproj(x, y, z) for (x, y), z in zip(PAGE_Q, PAGE_Z)]), top=np.array([unproj(1560 + 40 * j, -80, 2.4) for j in (0, 1, 2)]),
                          cone=[list(map(float, q)) for q in cone], route={k: [list(map(float, q)) for q in v] for k, v in route.items()})
    return _CTX['pg']
def page_quad(t):
    """the page's corners at t: a card in 西行's hole lifts out along the face normal and opens to its place (53.35–53.9), stays,
    fades as the lens tilts up (56.0–56.5); (corners, slide 0..1, fade)"""
    from face8b import WEST
    G = page_assets(); F = face_frame(); hw = face_holes()[WEST]; hc = hw['c']
    e = float(smoothstep(PAGE_T0, PAGE_T1, t))
    s0 = [tex2w(hc[0] + dx * hw['at'] * 0.6, hc[1] + dy * hw['ar'] * 0.6) + F['u'] * 0.01 for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    Q = np.array([s * (1 - e) + p * e + F['u'] * (0.10 * math.sin(math.pi * e)) for s, p in zip(s0, G['PC3'])])
    fade = float(smoothstep(PAGE_T0, PAGE_T0 + 0.1, t)) * (1 - float(smoothstep(PAGE_F0, PAGE_F1, t)))
    return Q, e, fade
def page3(Q, px, py, G):
    a, b = px / G['W'], py / G['H']
    return Q[0] * (1 - a) * (1 - b) + Q[1] * a * (1 - b) + Q[2] * a * b + Q[3] * (1 - a) * b
def quad_h(quad, PW, PH):
    """homography page px -> screen (Heckbert's square-to-quad, scaled): same arithmetic as underfx.ts quadH"""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = [tuple(map(float, p)) for p in quad]
    dx1, dx2, dx3 = x1 - x2, x3 - x2, x0 - x1 + x2 - x3; dy1, dy2, dy3 = y1 - y2, y3 - y2, y0 - y1 + y2 - y3
    den = dx1 * dy2 - dx2 * dy1
    g = (dx3 * dy2 - dx2 * dy3) / den; h = (dx1 * dy3 - dx3 * dy1) / den
    a, b, c = x1 - x0 + g * x1, x3 - x0 + h * x3, x0
    d, e, f = y1 - y0 + g * y1, y3 - y0 + h * y3, y0
    return np.array([[a, b, c], [d, e, f], [g, h, 1.0]]) @ np.diag([1.0 / PW, 1.0 / PH, 1.0])
def bilin0(tex, u, v):
    """bilinear at texel coords (centres at integers), zero outside"""
    Hh, Ww = tex.shape[:2]
    x0 = np.floor(u).astype(np.int64); y0 = np.floor(v).astype(np.int64); fx = (u - x0).astype(np.float32); fy = (v - y0).astype(np.float32)
    out = 0
    for dx, dy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        xi, yi = x0 + dx, y0 + dy; ok = (xi >= 0) & (xi < Ww) & (yi >= 0) & (yi < Hh)
        val = tex[np.clip(yi, 0, Hh - 1), np.clip(xi, 0, Ww - 1)] * ok[..., None]
        out = out + val * w[..., None]
    return out
def ss16(H, W, bb):
    """4 x 4 sample points of the pixels in bb = (x0, y0, x1, y1): (h, w, 16) x and y (pixel (x, y) spans [x, x + 1])"""
    x0, y0, x1, y1 = bb
    o = (np.arange(4) + 0.5) / 4
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float64)
    sx = xx[..., None] + np.tile(o, 4)[None, None]; sy = yy[..., None] + np.repeat(o, 4)[None, None]
    return sx, sy
def bbox_of(P, H, W, pad):
    P = np.asarray(P, np.float64)
    x0 = int(max(0, math.floor(P[:, 0].min() - pad))); x1 = int(min(W, math.ceil(P[:, 0].max() + pad))); y0 = int(max(0, math.floor(P[:, 1].min() - pad))); y1 = int(min(H, math.ceil(P[:, 1].max() + pad)))
    return x0, y0, x1, y1
def poly_mask(P, H, W):
    """coverage of a polygon (even-odd), 4 x 4 samples per pixel"""
    m = np.zeros((H, W), np.float32); bb = bbox_of(P, H, W, 1)
    if bb[0] >= bb[2] or bb[1] >= bb[3]: return m
    sx, sy = ss16(H, W, bb); ins = np.zeros(sx.shape, bool); n = len(P)
    for i in range(n):
        ax, ay = map(float, P[i]); bx, by = map(float, P[(i + 1) % n])
        c = (ay > sy) != (by > sy)
        xc = (bx - ax) * (sy - ay) / np.where(by - ay == 0, 1e-30, by - ay) + ax
        ins ^= c & (sx < xc)
    m[bb[1]:bb[3], bb[0]:bb[2]] = ins.mean(-1)
    return m
def seg_dist(sx, sy, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy
    tt = np.clip(((sx - ax) * dx + (sy - ay) * dy) / max(L2, 1e-12), 0, 1)
    return np.hypot(sx - (ax + tt * dx), sy - (ay + tt * dy))
def outline_mask(P, H, W, width):
    """coverage of a closed polyline of the given width, 4 x 4 samples per pixel"""
    m = np.zeros((H, W), np.float32); bb = bbox_of(P, H, W, width + 1)
    if bb[0] >= bb[2] or bb[1] >= bb[3]: return m
    sx, sy = ss16(H, W, bb); dmin = np.full(sx.shape, 1e9); n = len(P)
    for i in range(n):
        ax, ay = map(float, P[i]); bx, by = map(float, P[(i + 1) % n])
        dmin = np.minimum(dmin, seg_dist(sx, sy, ax, ay, bx, by))
    m[bb[1]:bb[3], bb[0]:bb[2]] = (dmin <= width / 2).mean(-1)
    return m
def gblur(m, sig): return cv2.GaussianBlur(m, (0, 0), sig)
def star_sprite(hdr, cx, cy, col, amp, core, halo, spikes, spike_len):
    """core.add_star_sprite (4 spikes, no anamorph)"""
    add_star_sprite(hdr, cx, cy, col, amp=amp, core=core, halo=halo, spikes=spikes, spike_len=spike_len)
def page_draw(hdr, cam, tr, t):
    """f9b.py's page and its light at t, before the lantern: the ribbon out of 西行's hole, three ghost outlines between hole and page,
    the hole's glow, the lantern's cone onto the highlighted lines, the page (warped, depth tested at its centre, the water and the fog
    at its distance)"""
    from ov9 import fog_at
    from face8b import WEST
    Q, e, fade = page_quad(t)
    if fade <= 0.002: return 0
    H, W = hdr.shape[:2]; k = W / 1920; G = page_assets(); F = face_frame()
    P2 = lambda p: np.array([float(v[0]) for v in cam.project(np.asarray(p, float)[None])[:2]])
    quad = np.array([P2(p) for p in Q])
    hw = face_holes()[WEST]; hc = hw['c']; west = P2(tex2w(*hc))
    hq = np.array([P2(tex2w(hc[0] + dx * hw['at'] * 0.9, hc[1] + dy * hw['ar'] * 0.9)) for dx, dy in ((-0.6, -0.8), (0.7, -0.7), (0.8, 0.6), (-0.6, 0.8))])
    fr = float(smoothstep(53.4, 53.8, t)) * fade                      # the trail: ribbon + ghosts, once the page is out
    if fr > 0.002:
        if 'streak' not in _NZ or _NZ['streak'].shape != (H, W): _NZ['streak'] = cv2.resize(fbm_tile(256, 1.6, 73, kmin=6), (W, H))
        rib = gblur(poly_mask(np.array([hq[0], hq[1], quad[0], quad[3], hq[2], hq[3]]), H, W), 12 * k + 1)
        xx = np.arange(W, dtype=np.float32)[None, :]
        gx = np.clip((xx - west[0]) / max(quad[0][0] - west[0], 1), 0, 1)
        streaks = np.clip(0.6 + 0.6 * _NZ['streak'], 0, 1.5)
        hdr += WARM * (rib * (1 - 0.65 * gx) * streaks * (0.22 * fr))[..., None]
        for tt in (0.30, 0.55, 0.78):
            qd = hq * (1 - tt) + quad * tt
            m = gblur(outline_mask(qd, H, W, max(1.0, 1.2 * k)), 0.8 * k + 0.3); f_ = gblur(poly_mask(qd, H, W), 1.5 * k + 0.5)
            hdr += hexlin('#F2E2C2') * ((m * 0.12 + f_ * 0.03) * ((0.4 + 0.6 * tt) * fr))[..., None]
    fw = float(smoothstep(53.3, 53.6, t)) * (1 - float(smoothstep(56.3, 56.8, t)))   # the open hole glows
    if fw > 0.002:
        star_sprite(hdr, west[0], west[1], hexlin('#FFD9A0'), 0.7 * fw, 3.0 * k + 0.5, 34 * k, 0.15, 50 * k)
        add_gauss(hdr, west[0], west[1], 90 * k, WARM, 0.05 * fw)
    Hp = quad_h(quad, G['W'], G['H'])
    fc = float(smoothstep(53.7, 54.0, t)) * fade                       # the lantern's cone onto the highlighted lines
    if fc > 0.002:
        lc_ = P2(lant_at(t)[0]); hp_ = lambda p: (lambda v: v[:2] / v[2])(Hp @ np.array([p[0], p[1], 1.0]))
        hlA, hlB = hp_(G['cone'][0]), hp_(G['cone'][1])             # r31: the answer page's lines (was (40, 340), (720, 400))
        cone = poly_mask(np.array([lc_ + np.array([-20, 20]) * k, lc_ + np.array([30, -10]) * k, hlB + np.array([0, -40]) * k, hlB + np.array([0, 60]) * k, hlA + np.array([0, 60]) * k]), H, W)
        hdr += hexlin('#FFD58E') * (gblur(cone, 22 * k + 1) * (0.045 * fc))[..., None]
    # the page itself
    bb = bbox_of(quad, H, W, 2)
    if bb[0] < bb[2] and bb[1] < bb[3]:
        Mi = np.linalg.inv(Hp)
        yy, xx = np.mgrid[bb[1]:bb[3], bb[0]:bb[2]].astype(np.float64)
        X = Mi[0, 0] * (xx + 0.5) + Mi[0, 1] * (yy + 0.5) + Mi[0, 2]; Y = Mi[1, 0] * (xx + 0.5) + Mi[1, 1] * (yy + 0.5) + Mi[1, 2]; Wh = Mi[2, 0] * (xx + 0.5) + Mi[2, 1] * (yy + 0.5) + Mi[2, 2]
        u_, v_ = X / Wh - 0.5, Y / Wh - 0.5
        ca = bilin0(G['ca'], u_, v_); em = bilin0(G['em'], u_, v_)
        dpage = float(np.linalg.norm(Q.mean(0) - cam.pos)); tmp = np.exp(-SIG_T * dpage)
        vis = (tr['Tc'][bb[1]:bb[3], bb[0]:bb[2]] > dpage - 0.05).astype(np.float32) * fade
        fogp = fog_at(tr, dpage)[bb[1]:bb[3], bb[0]:bb[2]]
        a = ca[..., 3] * vis
        sub = hdr[bb[1]:bb[3], bb[0]:bb[2]]
        hdr[bb[1]:bb[3], bb[0]:bb[2]] = sub * (1 - a[..., None]) + (ca[..., :3] * tmp + fogp * ca[..., 3:4] * 0.6) * vis[..., None] + em * vis[..., None]
    return 1

# the silk: curves of SILK_N points (catmull through control points, resampled evenly), brightness per point (times SILVER / GOLD)
SILK_N = 400
def resample(P, n=SILK_N):
    P = np.asarray(P, np.float64); L = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    s = np.linspace(0, L[-1], n)
    return np.stack([np.interp(s, L, P[:, i]) for i in range(3)], -1), L[-1]
def catmull_n(ctrl):
    from scipy_free import catmull
    return catmull(np.asarray(ctrl, np.float64), SILK_N)
def skin_pt(g, toward, frac=0.55, up=0.55):
    p = g['A2'] + g['u'] * (np.dot(g['C'] - g['A2'], g['u']) * frac)
    side = np.asarray(toward, float) - p; side = side - (side @ g['u']) * g['u']; side[1] = 0; side = nz(side)
    return p + (side * math.cos(up) + Y_ * math.sin(up)) * g['r'] * 1.0
SILK_LEAVES = ((707, True), (296, False), (311, False))          # world8.ts SILK_LINKS: 莫贺延碛 (flashes), 伊吾, 瓜州
SILK_T0, SILK_D = 52.8, 0.3; SILK_P = math.log(0.2) / math.log(1 / 3)
def silver_geo():
    """world8.ts buildSilk on this hall (F8b's skin_pt): from the top of 玄奘's 藕 to the side of the 藕 under each linked leaf, sagging up"""
    if 'silver' not in _CTX:
        W = _CTX['W'] if 'W' in _CTX else world_from_previz(); L = SCN['leaves']; xz = W['segs'][0]; out = []
        for leaf, hot in SILK_LEAVES:
            st = next(s for s in S8['stems'] if math.hypot(s[0] - L['x'][leaf], s[2] - L['z'][leaf]) < 0.05)
            dd = [math.hypot((r[0] + r[3]) / 2 - st[3], (r[2] + r[5]) / 2 - st[5]) for r in S8['roots']]; kk = int(np.argmin(dd))
            if dd[kk] >= 1.0: continue
            g = W['segs'][kk + 1]; seg_extra(g)
            a = skin_pt(xz, g['C'], 0.62, 0.9); b = skin_pt(g, xz['C'], 0.5)
            m = (a + b) / 2 + Y_ * (0.10 if hot else 0.55)
            ctrl = [a, a + (m - a) * 0.45 + Y_ * (0.10 if hot else 0.22), m, b + (m - b) * 0.5 + Y_ * 0.05, b]
            out.append(dict(ctrl=np.array(ctrl), P=resample(catmull_n(ctrl))[0], hot=hot))
        _CTX['silver'] = out
    return _CTX['silver']
SILVER_GLINT_S = np.sort(np.random.default_rng(9).uniform(0.04, 0.96, 10))           # F8b: 10 glints on the lit one
SILVER_TAIL = (0.03, 0.06, 0.10, 0.13, 0.16)                                            # F8r: small stars behind the flash head
def silver_look(t):
    """the lit one: F8a's (1.0 x 0.32, w 0.9) -> F8r's base (0.8 x 0.30) -> F8b's (1.4 x 0.9, w 1.0) by 53.5 s; flash head 52.8–53.25"""
    a2 = float(smoothstep(52.95, 53.5, t))
    head = min(max((t - SILK_T0) / SILK_D, 0.0), 1.0) ** SILK_P
    flash = (1 - float(smoothstep(SILK_T0 + SILK_D, SILK_T0 + SILK_D + 0.15, t))) if t >= SILK_T0 else 0.0
    return dict(amp=keyed(t, (0.32, 0.24), (51.0, 52.9)) + 1.02 * a2, w=0.9 + 0.1 * a2, head=head, flash=flash, glint=a2)
def silver_bright(t, hot):
    s = np.linspace(0, 1, SILK_N)
    if not hot: return np.full(SILK_N, keyed(t, (0.126, 0.096), (51.0, 52.9))), keyed(t, (0.9, 0.8), (51.0, 52.9))     # F8a 0.7 x 0.18, w 0.9 -> F8r / F8b 0.6 x 0.16, w 0.8
    lk = silver_look(t); d = s - lk['head']
    hb = 1.8 * np.exp(-(d / 0.06) ** 2) + 0.5 * np.exp(-((d + 0.10) / 0.10) ** 2) * (d < 0)
    return lk['amp'] + lk['flash'] * 1.4 * hb, lk['w']
def gold_geo():
    """the two citation silks' fixed parts: source hole p0, F8r's rise toward the star (p1, p3), the previz thread's direction"""
    if 'gold' not in _CTX:
        _ = face_holes(); srcs = _CTX['srcs']; F = face_frame(); out = []
        for j, (el, az, lab) in zip((1, 2), STAR02):
            p0 = tex2w(*srcs[j]['c']) + F['u'] * 0.01
            ew = math.degrees(math.acos(math.cos(math.radians(el)) / NEFF)); dv = dvec(ew, az)
            p1 = p0 + F['u'] * 0.35 + Y_ * 0.25; p3 = p1 + dv * (YS - p1[1]) / dv[1]
            Pi = resample(catmull_n([p0, p1, p1 + (p3 - p1) * 0.4 + np.array([0.05, 0, 0]), p3]))[0]
            D = udir2uw(S8['stars'][j - 1]); end = p0 + D * (YS - 0.02 - p0[1]) / D[1]
            Piii = resample(np.array([p0, (p0 + end) / 2, end]))[0]
            out.append(dict(j=j, tag=lab, p0=p0, Pi=Pi, Piii=Piii))
        _CTX['gold'] = out
    return _CTX['gold']
GOLD_GLINT_S = (np.sort(np.random.default_rng(10).uniform(0.05, 0.95, 4)), np.sort(np.random.default_rng(11).uniform(0.05, 0.95, 8)))   # F8b: 4 on the way in, 8 on the rise
def gold_curves(t):
    """(points, brightness per point, width, piece split s, page fade) per citation silk at t"""
    G = page_assets(); Q, e, fade = page_quad(t); rim = lv_at(t)['rim']; e3 = float(smoothstep(56.0, 56.6, t)); out = []
    for g in gold_geo():
        j = g['j']; p0 = g['p0']; rt = G.get('route', {}).get(g['tag'])        # r31: into the footnote tag, round the margins (off the text)
        fp = page3(Q, *(rt[0] if rt else G['fn'][g['tag']]), G)
        pm = (p0 + fp) / 2 + np.array([0, -0.06, 0]) + face_frame()['u'] * 0.12; top = G['top'][j]
        rise1 = fp + (top - fp) * 0.35 + np.array([0.04 * j, 0.05, 0]); rise2 = fp + (top - fp) * 0.7
        A = catmull_n([p0, pm, fp]); B = catmull_n([fp] + [page3(Q, *w, G) for w in rt[1:]] + [top] if rt else [fp, rise1, rise2, top])
        Pii, Ltot = resample(np.vstack([A, B[1:]])); sA = float(np.sum(np.linalg.norm(np.diff(A, axis=0), axis=1))) / Ltot
        s = np.linspace(0, 1, SILK_N)
        bi = np.full(SILK_N, keyed(t, (0.22, 0.10), (51.0, 52.9)) + 0.6 * rim)                     # F8a 0.22 -> F8r 0.10 + 0.6 rim
        bii = np.where(s < sA, 1.08, 1.2 * (1.0 if j == 2 else 0.8)); biii = np.full(SILK_N, 1.2)
        P = (g['Pi'] * (1 - e) + Pii * e) * (1 - e3) + g['Piii'] * e3
        b = ((bi * (1 - e) + bii * e) * (1 - e3) + biii * e3) * (1 - float(smoothstep(58.0, 58.2, t)))   # r30 续 6: the bead's threads take over
        w = (0.9 * (1 - e) + 1.0 * e) * (1 - e3) + 1.0 * e3
        out.append(dict(P=P, b=b, w=w, sA=sA, e=e, e3=e3, fade=fade, p0=p0, fp=fp, j=j))
    return out
def silk_draw(hdr, cam, tr, P, b, col, w):
    """ov9.silk as the GPU draws it: per segment between two visible points an AA line (coverage clamp(w/2 + 0.5 - dist)), brightness
    b x water (exp(-mean sigma d 0.8)), max over the curve; + its blur (3 px) x 0.25. Returns the projected points, visibility, water"""
    H, W = hdr.shape[:2]; sc = W / 1920
    sx, sy, z = cam.project(P); sx = sx.astype(np.float64); sy = sy.astype(np.float64); d = np.linalg.norm(P - cam.pos[None], axis=1)
    xi = np.clip(np.round(sx).astype(int), 0, W - 1); yi = np.clip(np.round(sy).astype(int), 0, H - 1)
    vis = (z > 0.1) & (tr['Tc'][yi, xi] > d - 0.08) & (sx >= -50) & (sx < W + 50) & (sy >= -50) & (sy < H + 50)
    att = np.exp(-SIG_T.mean() * d * 0.8)
    hw = w * sc / 2; m = np.zeros((H, W), np.float32)
    for j in range(len(P) - 1):
        if not (vis[j] and vis[j + 1]): continue
        bb = bbox_of(np.array([[sx[j], sy[j]], [sx[j + 1], sy[j + 1]]]), H, W, hw + 2)
        if bb[0] >= bb[2] or bb[1] >= bb[3]: continue
        yy, xx = np.mgrid[bb[1]:bb[3], bb[0]:bb[2]].astype(np.float64)
        cov = np.clip(hw + 0.5 - seg_dist(xx + 0.5, yy + 0.5, sx[j], sy[j], sx[j + 1], sy[j + 1]), 0, 1) * (att[j] * b[j])
        m[bb[1]:bb[3], bb[0]:bb[2]] = np.maximum(m[bb[1]:bb[3], bb[0]:bb[2]], cov.astype(np.float32))
    if m.max() <= 0: return sx, sy, vis, att
    hdr += np.asarray(col, np.float32) * (m * 0.5)[..., None]
    hdr += np.asarray(col, np.float32) * (gblur(m, 3 * sc + 0.5) * 0.25)[..., None]
    return sx, sy, vis, att
def silks_draw(hdr, cam, tr, t):
    """the silver silk, then the gold (f9b.py's order), with their glints and stars"""
    H, W = hdr.shape[:2]; k = W / 1920
    at_s = lambda P, s: P[int(round(s * (SILK_N - 1)))]
    P2 = lambda p: np.array([float(v[0]) for v in cam.project(np.asarray(p, float)[None])[:2]])
    for sv in silver_geo():
        b, w = silver_bright(t, sv['hot'])
        sx, sy, vis, att = silk_draw(hdr, cam, tr, sv['P'], b, SILVER, w)
        if not sv['hot']: continue
        lk = silver_look(t)
        if lk['glint'] > 0.002:
            for s in SILVER_GLINT_S:
                i = int(round(s * (SILK_N - 1)))
                if vis[i]: star_sprite(hdr, sx[i], sy[i], SILVER * 1.4, 0.27 * att[i] * lk['glint'], 0.8 * k + 0.3, 5 * k, 0.15, 14 * k)
        if lk['flash'] > 0.002:
            q = P2(at_s(sv['P'], lk['head']))
            star_sprite(hdr, q[0], q[1], SILVER, 0.55 * lk['flash'], 1.6 * k + 0.4, 16 * k, 0.35, 40 * k)
            for dl in SILVER_TAIL:
                if lk['head'] - dl < 0: continue
                q = P2(at_s(sv['P'], lk['head'] - dl)); star_sprite(hdr, q[0], q[1], SILVER, 0.20 * lk['flash'], 0.8 * k + 0.3, 5 * k, 0.15, 12 * k)
    for gc in gold_curves(t):
        sx, sy, vis, att = silk_draw(hdr, cam, tr, gc['P'], gc['b'], GOLD, gc['w'])
        ge = gc['e'] * (1 - gc['e3'])                                   # F8b's glints and stars come with the page
        if ge > 0.002:
            for s in GOLD_GLINT_S[0] * gc['sA']:
                i = int(round(s * (SILK_N - 1)))
                if vis[i]: star_sprite(hdr, sx[i], sy[i], GOLD * 1.2, 0.27 * att[i] * ge, 0.8 * k + 0.3, 5 * k, 0.15, 14 * k)
            for s in gc['sA'] + GOLD_GLINT_S[1] * (1 - gc['sA']):
                i = int(round(s * (SILK_N - 1)))
                if vis[i]: star_sprite(hdr, sx[i], sy[i], GOLD * 1.2, 0.30 * (1.0 if gc['j'] == 2 else 0.8) * att[i] * ge, 0.8 * k + 0.3, 5 * k, 0.15, 14 * k)
        gs = gc['e'] * (1 - float(smoothstep(56.8, 57.2, t)))
        if gs > 0.002:
            q = P2(gc['p0']); star_sprite(hdr, q[0], q[1], GOLD, 0.45 * gs, 1.6 * k + 0.4, 11 * k, 0.2, 18 * k)
        gf = gc['e'] * gc['fade']
        if gf > 0.002:
            q = P2(gc['fp']); star_sprite(hdr, q[0] + 10 * k, q[1], GOLD, 0.5 * gf, 1.3 * k + 0.4, 10 * k, 0.3, 24 * k)

# ---------------------------------------------------------------- details 4 (r30 续 4): F8a's small things — root hairs at the nodes, eelgrass, snails, bubbles from the mud —
# the entry bubbles (previz 49.5–50.1) and F8b's silt motes by the left rim; drawn as underfx4.ts draws them
HAIR_N, HAIR_DMAX = 20, 12.0
HAIR_COL = hexlin('#3B2A1A')
def hair_geo(seed=5):
    """ov9.root_hairs' hairs (a 6-step walk down from the node ring), HAIR_N per node, fixed: (藕 index, 7 points)"""
    if 'hairs' not in _CTX:
        W = _CTX['W'] if 'W' in _CTX else world_from_previz(); rng = np.random.default_rng(seed); out = []
        for gi, g in enumerate(W['segs']):
            for k in range(HAIR_N):
                a = rng.uniform(0, 2 * np.pi); el = rng.uniform(-1.2, 0.1)
                dirv = np.array([math.cos(a) * math.cos(el), math.sin(el), math.sin(a) * math.cos(el)])
                pts = [g['K'] + dirv * g['rk'] * 0.95]; L = rng.uniform(0.10, 0.28)
                for j in range(6):
                    dirv = nz(dirv + np.array([rng.normal(0, 0.3), -0.35, rng.normal(0, 0.3)]))
                    p = pts[-1] + dirv * L / 6; p[1] = max(p[1], 0.0); pts.append(p)
                out.append((gi, np.array(pts)))
        _CTX['hairs'] = out
    return _CTX['hairs']
def hairs_draw(hdr, cam, tr, t):
    """ov9.root_hairs: thin dark lines, depth tested at the node (Tc > d - 1.5 rk), max coverage 0.85, the nearest node's distance per
    pixel for the water and the fog (fog_at at that distance); faded out 10–12 m (no popping as the lens moves)"""
    from ov9 import fog_at
    H, W = hdr.shape[:2]; sc = W / 1920; segs = _CTX['W']['segs']
    lay = np.zeros((H, W), np.float32); dep = np.full((H, W), np.inf, np.float32)
    for gi, pts in hair_geo():
        g = segs[gi]; d = float(np.linalg.norm(g['K'] - cam.pos))
        if d > HAIR_DMAX: continue
        kx, ky, kz = cam.project(g['K'][None])
        if kz[0] < 0.3 or not (-200 < kx[0] < W + 200 and -200 < ky[0] < H + 200): continue
        fade = 1 - float(smoothstep(10.0, HAIR_DMAX, d)); hw = max(1, int(1.1 * sc * 6 / max(d, 1))) / 2
        sx, sy, z = cam.project(pts); sx = sx.astype(np.float64); sy = sy.astype(np.float64)
        for j in range(6):
            if z[j] < 0.05 or z[j + 1] < 0.05: continue
            bb = bbox_of(np.array([[sx[j], sy[j]], [sx[j + 1], sy[j + 1]]]), H, W, hw + 2)
            if bb[0] >= bb[2] or bb[1] >= bb[3]: continue
            yy, xx = np.mgrid[bb[1]:bb[3], bb[0]:bb[2]].astype(np.float64)
            cov = (np.clip(hw + 0.5 - seg_dist(xx + 0.5, yy + 0.5, sx[j], sy[j], sx[j + 1], sy[j + 1]), 0, 1) * (0.85 * fade)).astype(np.float32)
            upd = (cov > 0) & (tr['Tc'][bb[1]:bb[3], bb[0]:bb[2]] > d - g['rk'] * 1.5)
            L_ = lay[bb[1]:bb[3], bb[0]:bb[2]]; D_ = dep[bb[1]:bb[3], bb[0]:bb[2]]
            L_[upd] = np.maximum(L_[upd], cov[upd]); D_[upd] = np.minimum(D_[upd], d)
    sel = lay > 0
    if not sel.any(): return 0
    col = HAIR_COL * (AMB_TOP * P_['amb'] * 1.5)
    for dv in np.unique(dep[sel]):
        m = sel & (dep == dv); a = lay[m][:, None]
        hdr[m] = hdr[m] * (1 - a) + (col[None] * np.exp(-SIG_T * float(dv))[None] + fog_at(tr, float(dv))[m]) * a
    return int(sel.sum())

EEL_CLUMPS = [(2.6, 2.4, 4, 1.25), (-2.2, 2.5, 4, 1.35), (3.6, 5.45, 4, 1.2), (-3.95, 6.3, 4, 1.1)]   # F8a's; the last two moved off this hall's 藕
EEL_DARK, EEL_GREEN = hexlin('#1C3520'), hexlin('#6E9A44')
def eel_geo(seed=5):
    """ov9.eelgrass' blades, fixed; their light from the top of the blade at rest (ctx needed once)"""
    if 'eel' not in _CTX:
        from ov9 import light_at
        rng = np.random.default_rng(seed); out = []
        for (x, z, n, hmax) in EEL_CLUMPS:
            for k in range(n):
                b = np.array([x + rng.normal(0, 0.12), 0.0, z + rng.normal(0, 0.12)])
                h = rng.uniform(0.55, 1.0) * hmax; w = rng.uniform(0.010, 0.018)
                lean = np.array([rng.normal(0, 0.35), 0, rng.normal(0, 0.35)]); ph = rng.uniform(0, 6.28)
                out.append(dict(b=b, h=h, w=w, lean=lean, ph=ph))
        for bl in out: bl['L'] = light_at(eel_pts(bl, 49.85)[-6:], world_ctx())[0].mean(0) / P_['moon']     # per unit moon
        _CTX['eel'] = out
    return _CTX['eel']
def eel_pts(bl, t):
    """the blade's 24 points; F8a's bend sways slowly (0.9 rad/s)"""
    s = np.linspace(0, 1, 24)[:, None]; ph = bl['ph'] + 0.9 * (t - 49.85)
    sway = np.stack([np.sin(s[:, 0] * 3 + ph) * 0.12, np.zeros(24), np.cos(s[:, 0] * 2.5 + ph) * 0.10], -1)
    return bl['b'][None] + np.array([0, 1, 0])[None] * (s * bl['h']) + bl['lean'][None] * (s ** 2) * bl['h'] * 0.6 + sway * s * bl['h'] * 0.5
def eel_draw(hdr, cam, tr, t):
    """ov9.eelgrass: each blade a ribbon (4 x 4 supersampled), dark base -> translucent backlit top, back to front, depth tested at its
    middle, the water and the fog (fog_at) at that distance"""
    from ov9 import fog_at
    H, W = hdr.shape[:2]; n = 0
    bl_ = [(bl, eel_pts(bl, t)) for bl in eel_geo()]
    bl_.sort(key=lambda q: -float(np.linalg.norm(q[1][12] - cam.pos)))
    for bl, pts in bl_:
        dmid = float(np.linalg.norm(pts[12] - cam.pos))
        sx, sy, z = cam.project(pts)
        if (z < 0.2).any(): continue
        tg = np.gradient(pts, axis=0); vd = nz(pts - cam.pos[None]); side = nz(np.cross(tg, vd))
        wv = bl['w'] * (1 - 0.75 * np.linspace(0, 1, 24) ** 2)[:, None]
        x1, y1, _ = cam.project(pts + side * wv); x2, y2, _ = cam.project(pts - side * wv)
        poly = np.concatenate([np.stack([x1, y1], -1), np.stack([x2, y2], -1)[::-1]]).astype(np.float64)
        bb = bbox_of(poly, H, W, 1)
        if bb[0] >= bb[2] or bb[1] >= bb[3]: continue
        cov = poly_mask(poly, H, W)[bb[1]:bb[3], bb[0]:bb[2]]
        top_y, bot_y = float(sy.min()), float(sy.max())
        tt = np.clip((np.arange(bb[1], bb[3], dtype=np.float64)[:, None] - bot_y) / min(-1.0, top_y - bot_y), 0, 1) * np.ones((1, bb[2] - bb[0]))
        col = EEL_DARK[None, None] * (0.6 + 0.4 * tt[..., None]) * (AMB_TOP * P_['amb'] * 1.6)[None, None] + EEL_GREEN[None, None] * (tt[..., None] ** 1.8) * (0.03 + 0.10 * bl['L'] * P_['moon'])[None, None]
        a = cov * (tr['Tc'][bb[1]:bb[3], bb[0]:bb[2]] > dmid - 0.3) * 0.96
        sub = hdr[bb[1]:bb[3], bb[0]:bb[2]]
        hdr[bb[1]:bb[3], bb[0]:bb[2]] = sub * (1 - a[..., None]) + (col * np.exp(-SIG_T * dmid)[None, None] + fog_at(tr, dmid)[bb[1]:bb[3], bb[0]:bb[2]]) * a[..., None]
        n += 1
    return n

SNAIL_PX = 128
def snail_geo():
    """F8a's snails (three on the mud, one on 玄奘's 藕): position, sprite (128 px: colour, alpha), light at the shell"""
    if 'snails' not in _CTX:
        from ov9 import snail_sprite, light_at
        F = face_frame(); r0 = (_CTX['W'] if 'W' in _CTX else world_from_previz())['segs'][0]['r']
        P = [np.array(p) for p in ((0.48, 0.02, 3.2), (-0.95, 0.02, 4.45), (0.05, 0.02, 2.85))] + [np.array([F['C'][0] - 0.2, r0 * 1.5 + 0.02, F['C'][2] + 0.75])]
        out = []
        for i, p in enumerate(P):
            col, al = snail_sprite(SNAIL_PX, seed=i)
            q = lambda a: np.asarray(a, np.float32).astype(np.float16).astype(np.float32)
            out.append(dict(p=p, col=q(col * al[..., None]), al=q(al), L=light_at(p[None] + np.array([[0, 0.05, 0]]), world_ctx())[0][0] / P_['moon']))
        _CTX['snails'] = out
    return _CTX['snails']
def area_resize(img, n):
    """cv2 INTER_AREA from S x S to n x n, written out: each output pixel averages the input it covers, weighted by overlap"""
    S = img.shape[0]; s = S / n; Wm = np.zeros((n, S), np.float64)
    for i in range(n):
        a, b = i * s, (i + 1) * s
        for j in range(int(math.floor(a)), min(S, int(math.ceil(b)))):
            Wm[i, j] = max(0.0, min(b, j + 1) - max(a, j))
    Wm /= Wm.sum(1, keepdims=True)
    return np.einsum('ij,jk...->ik...', Wm, np.einsum('ij,kj...->ki...', Wm, img))
def snails_draw(hdr, cam, tr, t):
    """ov9.snails: the sprite at 0.06 F / d (>= 6 px), its foot at the point, depth tested, lit, the water and the fog at its distance"""
    from ov9 import fog_at
    H, W = hdr.shape[:2]; n = 0
    for sn in snail_geo():
        p = sn['p']; d = float(np.linalg.norm(p - cam.pos)); sx, sy, z = cam.project(p[None])
        if z[0] < 0.3: continue
        px = max(6.0, 0.06 * cam.F / d); m = int(px)
        x0, y0 = int(sx[0] - px / 2), int(sy[0] - px * 0.8)
        xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + m), min(H, y0 + m)
        if xa >= xb or ya >= yb: continue
        al = area_resize(sn['al'], m); cp = area_resize(sn['col'], m)
        vis = (tr['Tc'][ya:yb, xa:xb] > d - 0.1).astype(np.float32); a = al[ya - y0:yb - y0, xa - x0:xb - x0] * vis
        lit = sn['L'] * P_['moon'] * 0.35 + AMB_TOP * P_['amb'] * 1.4
        c = cp[ya - y0:yb - y0, xa - x0:xb - x0] * (lit * np.exp(-SIG_T * d))[None, None] * vis[..., None] + fog_at(tr, d)[ya:yb, xa:xb] * a[..., None]
        hdr[ya:yb, xa:xb] = hdr[ya:yb, xa:xb] * (1 - a[..., None]) + c
        n += 1
    return n

MUD_VENTS = [(0.85, 0.0, 4.6), (-1.7, 0.0, 5.0), (1.2, 0.0, 7.4)]               # F8a's
def mud_bubbles(seed=13):
    """ov9.bubble_trail as a steady stream: a bubble every ~0.25 s from each vent, rising 1.3 m in 2.2 s (accelerating, as F8a's
    spacing), fading in its last 0.3 m: (vent, birth, side x, side z)"""
    if 'mudb' not in _CTX:
        rng = np.random.default_rng(seed); B = []
        for v in range(len(MUD_VENTS)):
            tb = 49.85 - 2.2 + rng.uniform(0, 0.25)
            while tb < 57.2: B.append((v, tb, rng.normal(0, 0.008), rng.uniform(0, 6.28))); tb += rng.uniform(0.18, 0.32)
        _CTX['mudb'] = B
    return _CTX['mudb']
def prnd(k, s):
    x = math.sin(k * 127.1 + s * 311.7) * 43758.5453; return x - math.floor(x)
def entry_bubbles(t):
    """world8.ts's 40 entry bubbles (TENT 49.5): born along the fish's dive, rising back up; (centre, radius m, fade)"""
    out = []; n = 40; tE = SCN['keys8']['TENT']; B = SCN['bird']
    for k in range(n):
        ts = tE - 0.02 + (k / n) * 0.55 + prnd(k, 1) * 0.05; life = 0.6 + 0.5 * prnd(k, 2); age = t - ts
        if age < 0 or age > life: continue
        src = B[min(len(B) - 1, max(0, int(round((ts - SCN['t0']) * SCN['fps_samples']))))]
        y = min(src[1] - 0.15 + (1.4 + 1.6 * prnd(k, 3)) * age, -0.03)
        if not y < -0.04: continue
        P = u2uw([src[0] + (prnd(k, 4) - 0.5) * 0.6 + 0.08 * math.sin(age * 12 + k), y, src[2] + (prnd(k, 5) - 0.5) * 0.6])[0]
        out.append((P, (0.06 + 0.1 * prnd(k, 6)) * 0.5 * U_ * 0.35, 0.75 * (1 - age / life)))
    return out
def bubbles2_draw(hdr, cam, tr, t):
    """the mud's streams (F8a) and the entry bubbles (previz), as bubble2, depth tested at the centre"""
    H, W = hdr.shape[:2]; sc = W / 1920; n = 0
    items = []
    for (v, tb, sx_, ph) in mud_bubbles():
        age = t - tb
        if age < 0: continue
        h = 1.3 * (age / 2.2) ** 1.3
        if h > 1.3: continue
        base = np.array(MUD_VENTS[v]); k = h / 1.3
        p = np.array([base[0] + 0.02 * math.sin(ph + 5 * age) + sx_, base[1] + h, base[2] + 0.02 * math.cos(ph + 4 * age)])
        items.append((p, 0.014 * (0.5 + 0.5 * k), 0.8 * 2.0, 1 - float(smoothstep(1.0, 1.3, h)), 0.7))
    for (p, r, f) in entry_bubbles(t): items.append((p, r, 0.8, f, 0.7))
    for (p, r, amp, fade, rmin) in items:
        d = float(np.linalg.norm(p - cam.pos)); sx, sy, z = cam.project(p[None])
        if z[0] < 0.2 or fade <= 0.002: continue
        xi, yi = int(np.clip(sx[0], 0, W - 1)), int(np.clip(sy[0], 0, H - 1))
        if tr['Tc'][yi, xi] < d: continue
        bubble2(hdr, float(sx[0]), float(sy[0]), max(rmin * sc, r * cam.F / d), amp=amp * float(np.exp(-SIG_T * d).mean()), fade=fade); n += 1
    return n

def silt_motes(seed=17):
    """F8b's 160 silt motes by the left rim (f9b.py mot), drifting with the cloud"""
    if 'motes' not in _CTX:
        rng = np.random.default_rng(seed); F = face_frame()
        rimL = tex2w(1024 * 0.5 - 1024 * 0.47 * 0.95, 1024 * 0.5 + 1024 * 0.47 * 0.35)
        P = np.array([rimL + F['u'] * rng.uniform(0.0, 0.35) - F['E1'] * rng.uniform(-0.1, 0.6) + Y_ * rng.uniform(-0.05, 0.5) for k in range(160)])
        _CTX['motes'] = (P, rng.random(160))
    return _CTX['motes']
def motes_at(t):
    """positions, brightness factor (0.4 + 0.6 r) x the cloud's presence"""
    P, r = silt_motes(); so, su, cl = silt_ctl(t); F = face_frame()
    return P + (-F['E1'] * 0.06 + Y_ * 0.05) * (t - 54.0), r, cl

# ---------------------------------------------------------------- details 5 (r30 续 6): the return under water, 57.0–59.2 s (回程 A): m28's lens, the answer bead
# in its bubble, F9's cloud base and well mouth in the window (from 58.0 s, as the previz), the gold threads carried up by the bead
import m28
from core import Cam
T_END = 59.271                                       # r30 续 22: on through the breach (the lens crosses the surface at 59.273 s)
_cam_m8 = cam_at
def _sl_dir(v):
    v = np.asarray(v, float); xz = v[0] * m8._f - v[1] * m8._lft; d = np.array([xz[0], v[2], xz[1]]); return d / np.linalg.norm(d)
def cam_at(t, W=1920, H=1080):
    """m8 until 57.0 s; then m28 (positions re-shaped from 57.0, angles from 57.2, straight up at 59.2). The basis is make_cam's
    written out, so it stays defined at the zenith"""
    if t <= 57.0: return _cam_m8(t, W, H)
    tt = min(t, T_END)
    if tt > m28.TBR:                                  # r30 续 22: after the breach the lens rides the air leg after the bead (m28.earth_state), still under
        s_ = m28.earth_state(tt); c = Cam.__new__(Cam)
        c.pos = sl2uw(s_['C'])[0].astype(np.float64); c.pos[1] = min(c.pos[1], YS - 0.03)
        c.f, c.r, c.u = (_sl_dir(s_[q]) for q in ('f', 'r', 'u')); c.W, c.H = W, H
        c.F = (H / 2) / math.tan(math.radians(float(s_['vf'])) / 2)
        return c
    ph, pt = m28.angles_uw(tt); ph, pt = float(ph[0]), float(pt[0])
    y, p = math.radians(-ph - 10.0), math.radians(pt)
    f = np.array([math.sin(y) * math.cos(p), math.sin(p), math.cos(y) * math.cos(p)])
    r = np.array([-math.cos(y), 0.0, math.sin(y)]); u = np.cross(r, f)
    c = Cam.__new__(Cam)
    c.pos = sl2uw(m28.cam_uw(tt))[0].astype(np.float64); c.f, c.r, c.u = f, r, u; c.W, c.H = W, H
    c.F = (H / 2) / math.tan(math.radians(float(m28.vfov_earth(tt))) / 2)
    return c
def bead_at(t):
    """the answer bead (m28): out of the 西行 hole at 58.0 s (below the frame), rising straight up, accelerating; (centre, radius m)"""
    if t < m28.T58: return None
    tt = min(t, T_END)
    if tt > m28.TBR: return sl2uw(m28.bead_air(tt))[0], float(m28.R_B)        # r30 续 22: out of the water, up the air leg
    return sl2uw(m28.bead_uw(tt))[0], float(m28.bead_r_uw(tt))
FINE_HALF, FINE_RES = 4.5, 0.0025                       # the floating leaves seen from just under them (57.0 s on): a 9 m tile round the breach at 2.5 mm
def canopy_fine():
    """uw9.Canopy of the floating leaves round the breach point at 2.5 mm (the 2.5 cm canopy shows its texels 1.2 m under the leaves)"""
    if 'canf' not in _CTX:
        from uw9 import Canopy
        W = _CTX['W'] if 'W' in _CTX else world_from_previz(); B = sl2uw(m28.BREACH)[0]
        _CTX['canf'] = Canopy(W['float'], (B[0] - FINE_HALF, B[0] + FINE_HALF, B[2] - FINE_HALF, B[2] + FINE_HALF), FINE_RES)
    return _CTX['canf']
def near_fine(can, X, Z):
    """Canopy.near, from the fine tile wherever it covers the point (the coarse one elsewhere)"""
    lid, lr, lth, m = type(can).near(can, X, Z)
    cf = canopy_fine(); u, v = cf.uv(X, Z)
    ins = (u >= 0) & (u <= cf.shape[1] - 1) & (v >= 0) & (v <= cf.shape[0] - 1)
    if ins.any():
        l2, r2, t2, m2 = cf.near(X[ins], Z[ins])
        lid = lid.copy(); lr = lr.copy(); lth = lth.copy(); m = m.copy()
        lid[ins], lr[ins], lth[ins], m[ins] = l2, r2, t2, m2
    return lid, lr, lth, m
def deck_w(t):
    """the cloud base in the window: the previz shows it from 58.0 s (before, the lens never looks this high)"""
    return float(smoothstep(57.5, 58.0, t))

# F9's sky (return24.py sky_layer, round 28), as directions: the deck 362 m up, an annulus round the well's mouth
def _ang_noise(seed, kmin=3, kmax=10, beta=1.2):
    r = np.random.default_rng(seed)
    ks = np.arange(kmin, kmax + 1); amps = ks ** (-beta) * r.uniform(0.6, 1.0, len(ks)); ph = r.uniform(0, 2 * np.pi, len(ks))
    norm_ = amps.sum() * 0.6
    def f(a):
        a = np.asarray(a, np.float32)
        return sum(np.float32(am) * np.sin(k * a + p) for k, am, p in zip(ks, amps, ph)) / norm_
    return f
def _tile_sampler(N, beta, seed, period):
    t = fbm_tile(N, beta, seed)
    gy_, gx_ = np.gradient(t)
    gx_ = gx_ * (N / period); gy_ = gy_ * (N / period)
    def f(x, y, grad=False):
        u = (np.asarray(x, np.float32) / period * N) % N; v = (np.asarray(y, np.float32) / period * N) % N
        val = cv2.remap(t, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        if not grad: return val
        return val, cv2.remap(gx_, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP), cv2.remap(gy_, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    return f
F9_H_DECK = 361.0 + 1.2
F9_MOUTH_XY = (94.7 * math.cos(math.radians(78.2)), 94.7 * math.sin(math.radians(78.2)))
F9_R_MOUTH, F9_R_DECK, F9_MOON_AZ = 89.7, 269.0, 277.0
F9_GREY = 0.4                                         # the window's clear sky greyed this much toward F9 (0.5 -> C* 13.9, F9 15.3; 0 -> 19.8)
def f9_axes():
    """F9's screen axes (x right, y up) at 59.2 s, where the lens looks straight up"""
    c = cam_at(T_END); return c.r, c.u
def f9_dir(za, az):
    """F9's (air zenith, screen polar azimuth) -> a direction (uw)"""
    r, u = f9_axes(); za, az = math.radians(za), math.radians(az)
    return math.cos(za) * Y_ + math.sin(za) * (math.cos(az) * r + math.sin(az) * u)
def sky_ret(sky0, seed=59):
    """the window's sky from 58.0 s: F9's cloud base, the mouth's purple walls and the nebula inside it, over this film's night sky
    (its moon, stars, #02 / #07: F9 has them where this sky has them, within a few degrees)"""
    H, W = sky0.shape[:2]; r, u = f9_axes()
    el = np.radians((np.arange(H, dtype=np.float32) + 0.5) / H * 90.0)
    az = np.radians((np.arange(W, dtype=np.float32) + 0.5) / W * 360.0 - 180.0)
    E, A = np.meshgrid(el, az, indexing='ij')
    d = np.stack([np.cos(E) * np.sin(A), np.sin(E), np.cos(E) * np.cos(A)], -1)
    za = np.pi / 2 - E; azF = np.arctan2(d @ u.astype(np.float32), d @ r.astype(np.float32))
    nh, nc = _ang_noise(5, 3, 11), _ang_noise(6, 2, 7)
    big = _tile_sampler(512, 4.0, 21, 320.0); det = _tile_sampler(512, 3.7, 22, 140.0)
    gas = _tile_sampler(512, 3.2, 23, 260.0); gas2 = _tile_sampler(512, 3.2, 24, 110.0)
    ne = _ang_noise(8, 6, 24, 0.7)
    amr = math.radians(F9_MOON_AZ)
    tz = np.tan(np.minimum(za, math.radians(89.0)))
    cxm, cym = 100.0 * tz * np.cos(azF), 100.0 * tz * np.sin(azF)
    Px, Py = F9_H_DECK * tz * np.cos(azF), F9_H_DECK * tz * np.sin(azF)
    dmx, dmy = Px - F9_MOUTH_XY[0], Py - F9_MOUTH_XY[1]
    dm = np.sqrt(dmx * dmx + dmy * dmy); am_ = np.arctan2(dmy, dmx)
    rim_r = F9_R_MOUTH * (1 + 0.035 * nh(am_))
    out_r = F9_R_DECK * (0.80 + 0.26 * np.clip(0.5 + 0.5 * nc(am_), 0, 1) + 0.07 * ne(am_))
    L_ = lambda c: (np.asarray(c, np.float32) / 255.0) ** 2.2
    g1 = gas(cxm * 3, cym * 3); g2 = gas2(cxm * 3, cym * 3)
    neb = L_((34, 20, 84)) + L_((150, 90, 225)) * (0.20 * np.clip(g1 + 0.2, 0, None) ** 1.5)[..., None] + L_((225, 110, 190)) * (0.10 * np.clip(g2 - 0.3, 0, None) ** 2)[..., None]
    bv, bgx, bgy = big(Px * 0.8, Py * 0.8, grad=True); dv = det(Px * 0.8, Py * 0.8)
    v = np.clip(0.5 + 0.34 * bv, 0, 1)
    billow = 1 - np.clip(np.abs(dv), 0, 1.5) / 1.5
    side = np.clip((bgx * math.cos(amr) + bgy * math.sin(amr)) * 25.0, -1, 1)
    nearm = (np.cos(azF - amr) * 0.5 + 0.5) ** 3
    thr = -0.25 + 1.25 * smoothstep(out_r - 85, out_r + 10, dm)
    pond = np.exp(-(np.sqrt(Px * Px + Py * Py) / 170.0) ** 2)
    moonside = smoothstep(out_r - 90, out_r, dm)
    cov = smoothstep(thr - 0.10, thr + 0.10, v)
    gapedge = np.exp(-((v - thr) / 0.12) ** 2)
    bright = (0.35 + 0.30 * v + 0.12 * side * v) * (1 - 0.30 * gapedge) * (0.82 + 0.25 * billow) * (1 - 0.45 * smoothstep(out_r - 150, out_r, dm))
    cloud = L_((92, 100, 148)) * bright[..., None] + L_((205, 212, 232)) * (0.06 * nearm * moonside * (0.5 + 0.5 * billow))[..., None]
    cloud = cloud + L_((58, 150, 160)) * (0.20 * pond * (0.6 + 0.4 * v))[..., None]
    cloud = cloud + L_((190, 140, 240)) * (0.10 * np.exp(-((dm - rim_r) / 22.0) ** 2) * (0.7 + 0.3 * billow))[..., None]
    inner = rim_r * 0.86
    m_neb = smoothstep(inner + 2.0, inner - 2.0, dm)
    m_wall = (1 - m_neb) * smoothstep(rim_r + 1.5, rim_r - 1.5, dm)
    fw = np.clip((dm - inner) / (rim_r - inner), 0, 1)
    wall_col = L_((200, 140, 240)) * ((0.36 - 0.26 * fw) * (0.70 + 0.45 * billow) * (0.85 + 0.3 * v))[..., None]
    din = 1 - smoothstep(out_r, out_r + 40.0, dm)
    v2_ = np.clip(0.5 + 0.34 * big(Px * 1.7 + 410.0, Py * 1.7 - 230.0), 0, 1)
    thr2 = 0.72 + 0.45 * smoothstep(out_r, 2.0 * out_r, dm)
    cov = cov * din + smoothstep(thr2 - 0.07, thr2 + 0.07, v2_) * (1 - din) * 0.70
    deck = (1 - m_neb - m_wall) * (np.degrees(za) < 88.5)
    cd = (cov * deck)[..., None]
    # the clear band: this sky (its moon, stars, #02 / #07), greyed toward F9's (its window reads less blue: C* 15 against 20)
    lum = (sky0 @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None]
    clear = sky0 * (1 - F9_GREY) + lum * F9_GREY
    col = neb * m_neb[..., None] + wall_col * m_wall[..., None] + cloud * cd + clear * (1 - m_neb - m_wall - cov * deck)[..., None]
    # stars through the mouth (F9: 900, splatted): directions -> equirect texels
    rng = np.random.default_rng(seed); n = 900
    q = np.sqrt(rng.uniform(0, 1, n)) * F9_R_MOUTH * 0.84; b_ = rng.uniform(0, 2 * np.pi, n)
    qx, qy = F9_MOUTH_XY[0] + q * np.cos(b_), F9_MOUTH_XY[1] + q * np.sin(b_)
    amp = rng.pareto(1.8, n) * 0.06 + 0.02
    cols = np.array([L_((230, 225, 255)), L_((190, 200, 255)), L_((255, 230, 210)), L_((220, 190, 255))])[rng.integers(0, 4, n)]
    st = np.zeros_like(col)
    for k in range(n):
        dd = nz(qx[k] * r + qy[k] * u + F9_H_DECK * Y_)
        e_ = math.degrees(math.asin(min(1.0, dd[1]))); a_ = math.degrees(math.atan2(dd[0], dd[2]))
        xi = (a_ + 180) / 360 * W - 0.5; yi = e_ / 90 * H - 0.5
        ix, iy = int(math.floor(xi)), int(math.floor(yi)); fx, fy = xi - ix, yi - iy
        for ox, oy, w_ in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
            if 0 <= iy + oy < H: st[iy + oy, (ix + ox) % W] += w_ * amp[k] * cols[k]
    col = col + cv2.GaussianBlur(st, (0, 0), 1.0) * (2 * math.pi) * m_neb[..., None]
    return col.astype(np.float32)

def bead_look(t):
    """the shell (bubble round the bead under water) and the breach (previz: the shell tears 59.2–59.28, the name lights 59.2–59.35)"""
    return dict(shell=1 - float(smoothstep(m28.TBR, m28.TBR + 0.08, t)), text=float(smoothstep(m28.TBR, m28.TBR + 0.15, t)))
BEAD_LITE = hexlin('#FFB054')
def bead_draw(hdr, cam, t):
    """return24.draw_bead (F9 / F10's gold glass bead, lit from the upper left) at the bead's place, its glow; the bubble round it"""
    b = bead_at(t)
    if b is None or b[1] < 1e-4: return 0
    P, rb = b; H, W = hdr.shape[:2]
    if P[1] > YS:                                      # r30 续 22: above the surface: seen through it (centre and rim refracted)
        cx, cy, z0 = refr_px(cam, P); ex, ey, _ = refr_px(cam, P + cam.r * rb)
        if z0 <= 0.05: return 0
        R = math.hypot(ex - cx, ey - cy)
    else:
        sx, sy, z = cam.project(P[None])
        if z[0] <= 0.05: return 0
        cx, cy = float(sx[0]), float(sy[0]); d = float(np.linalg.norm(P - cam.pos)); R = rb * cam.F / d
    import final30_breach as BR
    BR.burst_draw(hdr, cx, cy, R, t)                    # r30 续 22: the breach (59.2–59.3 s; nothing before)
    L_ = lambda c: (np.asarray(c, np.float32) / 255.0) ** 2.2
    x0, x1 = max(0, int(math.floor(cx - R - 4))), min(W, int(math.ceil(cx + R + 4))); y0, y1 = max(0, int(math.floor(cy - R - 4))), min(H, int(math.ceil(cy + R + 4)))
    if x0 < x1 and y0 < y1:
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        ox, oy = (xx + 0.5 - cx) / R, (cy - yy - 0.5) / R
        dd = np.sqrt(ox * ox + oy * oy)
        cov = np.clip((R - dd * R) + 0.5, 0, 1)
        body = L_((120, 52, 12)) * (0.85 + 0.35 * (1 - dd * dd))[..., None] + L_((255, 176, 80)) * (1.25 * np.exp(-dd * dd / 0.30))[..., None]
        rimw = smoothstep(0.80, 0.985, dd) * (1 - smoothstep(0.985, 1.0, dd))
        body = body + L_((255, 214, 150)) * (0.9 * rimw)[..., None]
        sp = np.exp(-((ox + 0.36) ** 2 + (oy - 0.42) ** 2) / (2 * 0.10 ** 2))
        body = body + L_((255, 250, 236)) * (2.6 * sp)[..., None]
        ang = np.arctan2(oy, ox)
        cres = np.exp(-((dd - 0.70) / 0.12) ** 2) * np.clip(np.cos(ang + math.pi / 4), 0, 1) ** 2
        body = body + L_((255, 196, 110)) * (0.55 * cres)[..., None]
        hdr[y0:y1, x0:x1] = hdr[y0:y1, x0:x1] * (1 - cov[..., None]) + body * cov[..., None]
    add_gauss(hdr, cx, cy, 0.75 * R, L_((255, 176, 84)), 0.70)
    add_gauss(hdr, cx, cy, 1.5 * R, L_((255, 150, 60)), 0.12)
    lk = bead_look(t)
    if lk['shell'] > 0.002: bubble2(hdr, cx, cy, 1.35 * R, amp=0.9, fade=lk['shell'])
    return 1

# the gold threads from the bead (previz: along #02 / #07's directions, to the surface; then, through the window, on toward the stars)
def star_dirs():
    """#02 / #07: (direction under water, in the air) (world8.ts / world28.ts starW, starA)"""
    out = []
    for s in S8['stars']:
        dw = udir2uw(s); h = math.hypot(dw[0], dw[2]); e = math.acos(min(1.0, NEFF * h))
        out.append((dw, np.array([dw[0] / h * math.cos(e), math.sin(e), dw[2] / h * math.cos(e)])))
    return out
def refr_px(cam, X):
    """a point above the water seen from under it through a flat surface (return24.fwd): its screen position"""
    C = cam.pos; hc = YS - C[1]; t_ = max(X[1] - YS, 1e-9)
    h = np.array([X[0] - C[0], X[2] - C[2]]); rho = float(np.hypot(*h))
    if rho < 1e-9: Q = np.array([C[0], YS, C[2]])
    else:
        lo, hi = 0.0, rho
        for _ in range(48):
            s = (lo + hi) / 2
            g = NEFF * math.sin(math.atan2(s, hc)) - math.sin(math.atan2(rho - s, t_))
            if g > 0: hi = s
            else: lo = s
        s = (lo + hi) / 2; Q = np.array([C[0] + h[0] / rho * s, YS, C[2] + h[1] / rho * s])
    sx, sy, z = cam.project(Q[None]); return float(sx[0]), float(sy[0]), float(z[0])
THREAD_AIR = 101.0                                    # m (the previz: 260 u)
def bead_threads(t, cam):
    """from 58.0 s: [(under-water points (3D), air points (screen px))] per thread"""
    b = bead_at(t)
    if b is None: return []
    P, rb = b; out = []
    for dw, da in star_dirs():
        if P[1] < YS:
            S_ = P + dw * (YS - P[1]) / dw[1]
            uw = np.linspace(0, 1, 60)[:, None] * (S_ - P)[None] + P[None]
        else: S_ = P; uw = None
        air = [refr_px(cam, S_ + da * (THREAD_AIR * s ** 2) + Y_ * 1e-6) for s in np.linspace(0, 1, 120)]
        out.append((uw, np.array(air)))
    return out
F9_THREAD = 1.9                                       # F9's thread colour (255, 196, 96) x 1.9, in GOLD's units
def silk2d_draw(hdr, pts, b, col, w):
    """silk_draw for points already on the screen (seen through the window: no depth test)"""
    H, W = hdr.shape[:2]; sc = W / 1920; hw = w * sc / 2; m = np.zeros((H, W), np.float32)
    for j in range(len(pts) - 1):
        (ax, ay, az_), (bx, by, bz) = pts[j], pts[j + 1]
        if az_ <= 0.1 or bz <= 0.1: continue
        bb = bbox_of(np.array([[ax, ay], [bx, by]]), H, W, hw + 2)
        if bb[0] >= bb[2] or bb[1] >= bb[3]: continue
        yy, xx = np.mgrid[bb[1]:bb[3], bb[0]:bb[2]].astype(np.float64)
        cov = np.clip(hw + 0.5 - seg_dist(xx + 0.5, yy + 0.5, ax, ay, bx, by), 0, 1) * b
        m[bb[1]:bb[3], bb[0]:bb[2]] = np.maximum(m[bb[1]:bb[3], bb[0]:bb[2]], cov.astype(np.float32))
    if m.max() <= 0: return
    hdr += np.asarray(col, np.float32) * (m * 0.5)[..., None]
    hdr += np.asarray(col, np.float32) * (gblur(m, 3 * sc + 0.5) * 0.25)[..., None]
def threads_draw(hdr, cam, tr, t):
    """the bead's threads (58.0 s on): under water as silk (depth tested), through the window as a curve to the star; F9's star there"""
    H, W = hdr.shape[:2]; k = W / 1920; n = 0
    for (uw, air), (dw, da) in zip(bead_threads(t, cam), star_dirs()):
        kb = F9_THREAD * float(smoothstep(58.0, 58.2, t))
        if uw is not None: silk_draw(hdr, cam, tr, uw, np.full(len(uw), kb), GOLD, 1.2)
        silk2d_draw(hdr, air, kb, GOLD, 1.2); n += 1
        sx, sy, z = cam.project((cam.pos + dw * 1000.0)[None])
        if z[0] > 0: star_sprite(hdr, float(sx[0]), float(sy[0]), hexlin('#FFC468'), 1.0, 1.4, 7.0, 0.15, 44 * k)
    return n

def fish_in_view(cam, pose, pad=6.0):
    """final30_chars.ray_window's box is not empty and every corner is in front of the lens"""
    import final30_chars as FC
    cs = np.array([cam.project(pose.l2w(c)[None]) for c in FC.FISH_CORNERS])[:, :, 0]
    if (cs[:, 2] <= 0.05).any(): return False
    X0, X1 = int(max(0, cs[:, 0].min() - pad)), int(min(cam.W, cs[:, 0].max() + pad + 1))
    Y0, Y1 = int(max(0, cs[:, 1].min() - pad)), int(min(cam.H, cs[:, 1].max() + pad + 1))
    return X1 > X0 and Y1 > Y0

# ---------------------------------------------------------------- render
_CTX = {}
MB_N, MB_SHUTTER = 8, 1 / 120.0                     # r30 续 4: motion blur, 8 sub-frames over a 180 deg shutter at 60 fps (4 left the snow dotted at 14 px / frame)
ROWS_HZ = 1920                                        # the per-frame table: the sub-frames t + (2k - 7) / 1920 fall on it
ROWS_T0 = 49.15                                       # r30 续 14: from before the half-water (final30_half's water pass)
def sub_times(t, n=MB_N):
    """the sub-frame times: t + (2k - (n - 1)) / (2 n) * shutter (n = 8: t + (2k - 7) / 1920, on the per-frame table's grid)"""
    return [t] if n <= 1 else [t + (2 * k - (n - 1)) / (2 * n) * MB_SHUTTER for k in range(n)]
def ref(t, ss=1.0, verbose=True, details=True, sub=MB_N):
    """the frame at t: mean hdr of the sub-frames, then bloom + finish (as underframe.ts)"""
    t0 = time.time(); acc = None
    for tk in sub_times(t, sub):
        h = frame_hdr(tk, ss, verbose and sub == 1, details)
        h = np.where(np.isfinite(h), h, 0.0)             # as the GPU's accumulation (underframe.ts ACC_FS)
        acc = h if acc is None else acc + h
    hdr = acc / max(sub, 1)
    hb = bloom(hdr, 0.30) * MOON_K_EXPO * 1.05
    disp = finish(hb, bg_top='#000000', bg_bot='#000000', vignette=0.30, grain=0.010, seed=3)
    os.makedirs(OUTD, exist_ok=True)
    import final30_breach as BR                                     # r30 续 22: the crossing's wet lens (display space)
    disp = BR.wet_lens(disp, t, 0.010, 1000 + int(round(t * 60)))
    tag = '%05.2f' % t if abs(t * 100 - round(t * 100)) < 1e-6 else '%06.3f' % t
    save(disp, os.path.join(OUTD, 'ref_%s.png' % tag)); np.save(os.path.join(OUTD, 'ref_%s_hdr.npy' % tag), hdr.astype(np.float16))
    save(BR.wet_lens(finish(hb, bg_top='#000000', bg_bot='#000000', vignette=0.30, grain=0.0, seed=3), t), os.path.join(OUTD, 'ref_%s_nograin.png' % tag))   # vs the GPU
    if verbose: print('t %.2f done (%d sub-frames) %.1fs' % (t, sub, time.time() - t0), flush=True)
    return disp
def frame_hdr(t, ss=1.0, verbose=True, details=True, cam=None):
    """one sub-frame's hdr: hall + fog, the small things, page, lantern, silk, silt, bubbles, fish, snow"""
    import final30_chars as FC
    t0 = time.time()
    P_['moon'] = 5.5 * k_moon(t); P_['amb'] = 11.0; P_['shaft'] = 1.0
    Wd, H0 = int(1920 * ss), int(1080 * ss)
    if 'W' not in _CTX:
        _CTX['W'] = world_from_previz(); _CTX['TX'] = textures()
        if verbose: print('world: %d 藕, %d stems, %d pads  %.1fs' % (len(_CTX['W']['segs']), len(_CTX['W']['stems']), len(_CTX['W']['float']), time.time() - t0), flush=True)
    opt = opt_at(t)
    if 'ctx' not in _CTX:
        W = _CTX['W']
        for g in W['segs']: seg_extra(g)
        caps = cap_table(W)
        _CTX['ctx'] = dict(W=W, TX=_CTX['TX'], opt=opt, caps=caps, can=Canopy2(W, region=REGION_P), LM=LightMap(W, caps, region=REGION_P, res=opt['lm_res']),
                           AO=ao_map(W, caps, region=REGION_P), SF=seg_frames(W['segs']), FG=face_generic(), labels={})
        if verbose: print('ctx (canopy, light map, AO) %.1fs' % (time.time() - t0), flush=True)
    ctx = _CTX['ctx']; ctx['opt'] = opt
    if 'sky0' not in _CTX: _CTX['sky0'] = ctx['TX']['sky']
    wd = deck_w(t)
    if wd > 0 and 'skyR' not in _CTX: _CTX['skyR'] = sky_ret(_CTX['sky0'])
    can_ = ctx['can']                                   # the fine leaves from 57.0 s (the lens rises under them)
    if t > 57.0: can_.near = lambda X, Z, c=can_: near_fine(c, X, Z)
    elif 'near' in can_.__dict__: del can_.near
    ctx['TX']['sky'] = _CTX['sky0'] if wd <= 0 else (_CTX['skyR'] if wd >= 1 else _CTX['sky0'] * (1 - wd) + _CTX['skyR'] * wd)
    if cam is None: cam = cam_at(t, Wd, H0)                 # (final30_half's water pass: its own lens)
    hdr, tr = render(ctx, cam, fro_w=int(560 * max(ss, 0.75)), verbose=verbose)
    from ov9 import fog_at
    if details:
        nh = hairs_draw(hdr, cam, tr, t); ne = eel_draw(hdr, cam, tr, t); nsn = snails_draw(hdr, cam, tr, t); nb2 = bubbles2_draw(hdr, cam, tr, t)
        if verbose: print('  hair px %d, eelgrass %d, snails %d, mud / entry bubbles %d' % (nh, ne, nsn, nb2), flush=True)
        page_draw(hdr, cam, tr, t)
        lantern_at(hdr, cam, tr, t)
        silks_draw(hdr, cam, tr, t)
        ns = silt_draw(hdr, cam, tr, ctx, t); nb = bubbles_draw(hdr, cam, t)
        if verbose: print('  silt puffs %d, bubbles %d' % (ns, nb), flush=True)
        threads_draw(hdr, cam, tr, t); bead_draw(hdr, cam, t)
    import final30_dive as DV                                      # r30 续 14: the dive (the bird under the surface, cavity bubbles, the trail)
    DV.water_extras(hdr, cam, tr, t, Wd / 1920)
    pose, fs = fish_pose(t); fm = DV.fish_form(t)                   # (fish_pose: full size while it forms)
    if fs > 0.01 and not fish_in_view(cam, pose): fs = 0.0           # r30 续 6: looking up, the fish is out of the frame (or behind)
    if fs > 0.01:
        dfish = float(np.linalg.norm(pose.P - cam.pos)); tm = np.exp(-SIG_T * dfish * 0.35)
        fx, fy, _ = cam.project(pose.P[None]); fx, fy = int(np.clip(fx[0], 0, Wd - 1)), int(np.clip(fy[0], 0, H0 - 1))
        fog = fog_at(tr, dfish)[fy, fx] * 0.8
        env = FC.fish_env('paint', tint=np.asarray(tm, float) * 1.05, fog=np.asarray(fog, float))
        rg = fish_rig(t) if details else dict(swim=0.0)
        if fm is not None: rg['form'] = fm
        hdr, cov, _ = FC.render_fish(cam, pose, rg, env, hdr.astype(np.float32), NS=3, light_w=np.array([0, 1.0, 0]))
    DV.glyphs_draw(hdr, cam, tr, t, Wd / 1920)
    if details:
        if 'snow' not in _CTX: _CTX['snow'] = snow_field()
        P, rr = snow_at(t, _CTX['snow']); kk = np.ones(len(P))
        Pm, rm, cl = motes_at(t)
        if cl > 0.002: P = np.vstack([P, Pm]); rr = np.concatenate([rr, rm]); kk = np.concatenate([kk, np.full(len(Pm), cl)])
        ns = particles3d(hdr, cam, tr, ctx, P, rr, kk=kk)
        if verbose: print('  snow: %d specks drawn' % ns, flush=True)
    g_ = DV.water_gain(t)
    if g_ != 1.0: hdr = hdr * g_                                     # r30 续 14: F8w's brighter water while the waterline shows, easing back by 50.5 s
    return hdr

# ---------------------------------------------------------------- export for the GPU (under.ts)
UPUB = os.path.normpath(os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2final', 'under'))
TEST_T = [50.3, 51.0, 52.9, 54.0, 56.5]
def cam_json(c): return dict(pos=c.pos.tolist(), f=c.f.tolist(), r=c.r.tolist(), u=c.u.tolist(), F=float(c.F), W=int(c.W), H=int(c.H))
def cmd_export(W_=960, H_=540):
    os.makedirs(UPUB, exist_ok=True); os.makedirs(OUTD, exist_ok=True)
    W = world_from_previz()
    for g in W['segs']: seg_extra(g)
    caps = cap_table(W)
    segs = []
    for g in W['segs']:
        lo, hi = lotus_bounds(g)
        segs.append([*g['A'], *g['u'], g['r'], g['L'], g['Lf'], *g['K'], g['rk'], *g['u2'], g['L2'], g['r2'], *lo, *hi, *g['C']])
    capl = [[*caps['PA'][j], *caps['PB'][j], caps['R'][j], int(caps['own'][j]), int(caps['mat'][j]), caps['S0'][j], caps['S1'][j]] for j in range(len(caps['R']))]
    J = dict(YS=YS, segs=np.round(np.array(segs, float), 6).tolist(), caps=np.round(np.array(capl, float), 6).tolist(), seg_w=len(segs[0]), cap_w=len(capl[0]),
             tests=[dict(t=t, cam=cam_json(cam_at(t, W_, H_))) for t in TEST_T])
    json.dump(J, open(os.path.join(UPUB, 'hall.json'), 'w'), separators=(',', ':'))
    print('hall.json: %d 藕, %d capsules  %.0f KB' % (len(segs), len(capl), os.path.getsize(os.path.join(UPUB, 'hall.json')) / 1024))
    for t in TEST_T:                                       # Python's trace at the test size, for the G-buffer check
        tr = trace_v91(W, cam_at(t, W_, H_), caps)
        np.savez_compressed(os.path.join(OUTD, 'trace_%05.2f.npz' % t), T=tr['T'], K=tr['K'], I=tr['I'])
        print('  trace %.2f: floor %d, ceiling %d, 藕 %d, capsules %d px' % (t, *[(tr['K'] == k).sum() for k in (1, 2, 3, 4)]), flush=True)

def save_bin(name, arr, dtype='f16'):
    """gzip'd raw texture for under.ts (f16 = half floats, f32, u16 = uint16); returns its header"""
    import gzip
    a = np.ascontiguousarray(np.asarray(arr).astype({'f16': np.float16, 'f32': np.float32, 'u16': np.uint16}[dtype]))
    with gzip.open(os.path.join(UPUB, name + '.bin.gz'), 'wb', compresslevel=6) as f: f.write(a.tobytes())
    return dict(name=name, w=int(a.shape[1]), h=int(a.shape[0]), c=1 if a.ndim == 2 else int(a.shape[2]), dtype=dtype)
def world_ctx():
    if 'ctx' not in _CTX:
        _CTX['W'] = world_from_previz(); _CTX['TX'] = textures()
        W = _CTX['W']
        for g in W['segs']: seg_extra(g)
        caps = cap_table(W)
        _CTX['ctx'] = dict(W=W, TX=_CTX['TX'], opt=opt_at(51.0), caps=caps, can=Canopy2(W, region=REGION_P), LM=LightMap(W, caps, region=REGION_P, res=0.012),
                           AO=ao_map(W, caps, region=REGION_P), SF=seg_frames(W['segs']), FG=face_generic(), labels={})
    return _CTX['ctx']
def cmd_export_shade():
    """textures and per-frame settings for under.ts's shading / fog passes (big binaries: not in git, regenerate with this)"""
    t0 = time.time(); os.makedirs(UPUB, exist_ok=True)
    P_['amb'] = 11.0; P_['shaft'] = 1.0                    # as ref() (the silt table's light uses them)
    ctx = world_ctx(); W, TX, can, LM, AO = ctx['W'], ctx['TX'], ctx['can'], ctx['LM'], ctx['AO']
    tex = []                                               # packed so the shading pass stays within 16 samplers
    tex.append(save_bin('tex512', np.dstack([TX['n1'], TX['n2'], TX['dots'], TX['caus'][0]])))
    tex.append(save_bin('tex256', np.dstack([TX['n3'], TX['prick']])))
    tex.append(save_bin('wave', TX['wave'][0])); tex.append(save_bin('causL', TX['causL'][0]))
    sky0 = _CTX.get('sky0', TX['sky'])
    tex.append(save_bin('sky', np.concatenate([sky0, sky_ret(sky0)], 0)))          # r30 续 6: the night sky, then F9's with the cloud base (from 58.0 s)
    cf = canopy_fine(); kinds_ = {'n': 1, 'g': 2, 'x': 3}; Wf = _CTX['W']['float']
    kf = np.zeros(cf.lid.shape, np.float32); sel_ = cf.lid >= 0
    kf[sel_] = np.array([kinds_[l['kind']] for l in Wf], np.float32)[cf.lid[sel_]]
    tex.append(save_bin('canopy_f', np.dstack([cf.mask, kf, cf.lr, cf.lth])))
    kinds = {'n': 1, 'g': 2, 'x': 3}
    kmap = np.zeros(can.lid.shape, np.uint16); sel = can.lid >= 0
    kmap[sel] = np.array([kinds[W['float'][i]['kind']] for i in range(len(W['float']))], np.uint16)[can.lid[sel]]
    tex.append(save_bin('canopy', np.dstack([can.soft, can.mask, can.lr, can.lth]))); tex.append(save_bin('canopy_k', kmap, 'u16'))
    tex.append(save_bin('lm_h', LM.hm)); tex.append(save_bin('lm_id', (LM.id + 1).astype(np.int64), 'u16'))
    tex.append(save_bin('ao', AO['m']))
    A, B = face_at(51.0), face_at(54.0); FG = ctx['FG']
    g512 = np.zeros((1024, 1024, 3), np.float32); g512[:512, :512] = FG['alb']        # face_generic stays at its own 512
    R = face_reveal_parts(1024)                            # the reveal: its albedo at rows 3072.., the 7 emission maps at 4096 + 1024 k
    tex.append(save_bin('face_alb', np.concatenate([A['alb'], B['alb'], g512, R['alb'], *R['M']], 0))); tex.append(save_bin('face_em', np.concatenate([A['em'], B['em']], 0)))
    names = sorted({g['name'] for g in W['segs'] if g.get('label') and g['name']})
    labs = [label_tex(n, next(g['kind'] for g in W['segs'] if g['name'] == n)) for n in names]
    tex.append(save_bin('labels_c', np.concatenate([c for c, a, e in labs], 0)))
    tex.append(save_bin('labels_ae', np.concatenate([np.dstack([a, e]) for c, a, e in labs], 0)))
    for fw, (Wo, Ho) in ((420, (960, 540)), (560, (1920, 1080))):      # froxel jitter (uw9r.froxels: default_rng(0).random(n))
        h2 = int(round(fw * Ho / Wo)); tex.append(save_bin('jit%d' % fw, np.random.default_rng(0).random(fw * h2).astype(np.float32).reshape(h2, fw), 'f32'))
    print('textures %.1fs' % (time.time() - t0), flush=True)
    # per-frame settings, 120 Hz (camera at 1920 x 1080; scale F for other sizes)
    rows = []; silt = []
    for t in np.round(np.arange(49.85, T_END + 1e-9, 1 / 120.0), 5):             # the silt table: 120 Hz
        c = cam_at(float(t)); P_['moon'] = 5.5 * k_moon(float(t))
        for b in silt_lit(float(t), c, ctx):
            silt.append([*b[0], b[1], b[2], b[3], b[4], b[5], *b[6], *b[7], 0.0])
    nsilt = len(silt) // SILT_NB
    import final30_dive as DV
    for t in np.round(np.arange(ROWS_T0, T_END + 1e-9, 1.0 / ROWS_HZ), 7):       # the per-frame table at ROWS_HZ (the sub-frames; from the half-water)
        c = cam_at(float(t)); o = opt_at(float(t), faces=False); (lp, lc, li) = o['lamps'][0]
        pose, fs = fish_pose(float(t))
        fr = fish_rig(float(t)); la = lant_at(float(t))[1]
        lk = lant_look(float(t)); (flp, _, fli) = o['lamps'][1]
        rows.append([float(t), *c.pos, *c.f, *c.r, *c.u, float(c.F), *lp, li, o['xflow'], o['xstem'], o['label_em'], o['face_ao'], o['lamp_floor'],
                     o['lamp_fog'], o['sh_fill'], o['sh_rad'], float(smoothstep(52.5, 53.3, t)), *pose.P, *pose.R.T.ravel(), pose.MU, fs, fr['swim'], fr['phase'], la,
                     *lant_at(float(t))[0], lk['s1'], lk['s2'], lk['a1'], lk['a2'], lk['amp'], *flp, fli, *face_w(float(t)), *face_em_w(float(t)), 5.5 * k_moon(float(t)),
                     *(bead_at(float(t)) or (np.zeros(3), 0.0))[0], (bead_at(float(t)) or (None, 0.0))[1], deck_w(float(t)), 1.0 if t > 57.0 else 0.0,
                     bead_look(float(t))['shell'], bead_look(float(t))['text'],
                     (DV.fish_form(float(t)) if DV.fish_form(float(t)) is not None else -1.0), DV.water_gain(float(t))])
    P_['moon'] = 5.5 * K_MOON
    tex.append(save_bin('rows', np.array(rows, np.float32), 'f32'))
    dec = [[d['x'], d['z'], d['R'], d['rot'], 1 if d['kind'] == 'leaf' else 2, d['seed']] for d in W['decals']]
    SP, SR, SPH = snow_field()
    from hero8 import lantern
    lc, lal, lem, _ = lantern(400.0)
    tex.append(save_bin('lant_ca', np.dstack([lc, lal]))); tex.append(save_bin('lant_em', lem))
    tex.append(save_bin('silt', np.array(silt, np.float32).reshape(nsilt, SILT_NB * 4, 4), 'f32'))       # 4 texels per puff per row
    tex.append(save_bin('silt_nz', np.dstack([fbm_tile(256, 1.8, 5, kmin=3), fbm_tile(256, 1.2, 6, kmin=8), fbm_tile(256, 1.6, 73, kmin=6)]), 'f32'))
    G = page_assets(); tex.append(save_bin('page_ca', G['ca'])); tex.append(save_bin('page_em', G['em']))
    from face8b import WEST
    hw = face_holes()[WEST]; hc = hw['c']; Fq = face_frame()
    page = dict(W=G['W'], H=G['H'], PC3=G['PC3'].tolist(), top=G['top'].tolist(), fn=G['fn'], T=[PAGE_T0, PAGE_T1, PAGE_F0, PAGE_F1], cone=G['cone'], route=G['route'],
                s0=[(tex2w(hc[0] + dx * hw['at'] * 0.6, hc[1] + dy * hw['ar'] * 0.6) + Fq['u'] * 0.01).tolist() for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
                hq=[tex2w(hc[0] + dx * hw['at'] * 0.9, hc[1] + dy * hw['ar'] * 0.9).tolist() for dx, dy in ((-0.6, -0.8), (0.7, -0.7), (0.8, 0.6), (-0.6, 0.8))],
                west=tex2w(*hc).tolist())
    hz = hair_geo(); segs_ = _CTX['W']['segs']
    tex.append(save_bin('hairs', np.array([np.vstack([np.hstack([pts, np.zeros((7, 1))]), np.r_[segs_[gi]['K'], segs_[gi]['rk']][None]]) for gi, pts in hz], np.float32), 'f32'))
    sn = snail_geo(); tex.append(save_bin('snails', np.concatenate([np.dstack([q['col'], q['al']]) for q in sn], 0)))
    b0 = u2uw([0.0, 0.0, 0.0])[0]; A_ = np.stack([u2uw(e)[0] - b0 for e in np.eye(3)], -1)
    tE = SCN['keys8']['TENT']; Bd = SCN['bird']; entry = []
    for k in range(40):
        ts = tE - 0.02 + (k / 40) * 0.55 + prnd(k, 1) * 0.05; src = Bd[min(len(Bd) - 1, max(0, int(round((ts - SCN['t0']) * SCN['fps_samples']))))]
        entry.append([ts, 0.6 + 0.5 * prnd(k, 2), *src[:3]])
    small = dict(hair_n=HAIR_N, hair_dmax=HAIR_DMAX, hair_col=HAIR_COL.tolist(), eel=[dict(b=q['b'].tolist(), h=q['h'], w=q['w'], lean=q['lean'].tolist(), ph=q['ph'], L=q['L'].tolist()) for q in eel_geo()],
                 eel_dark=EEL_DARK.tolist(), eel_green=EEL_GREEN.tolist(), snails=[dict(p=q['p'].tolist(), L=q['L'].tolist()) for q in sn], snail_px=SNAIL_PX,
                 vents=[list(v) for v in MUD_VENTS], mudb=[list(m) for m in mud_bubbles()], entry=entry, u2uw=dict(A=A_.tolist(), b=b0.tolist()), U=U_, nmotes=160)
    silk = dict(N=SILK_N, T0=SILK_T0, D=SILK_D, P=SILK_P, silver=[dict(P=np.round(sv['P'], 7).tolist(), hot=sv['hot']) for sv in silver_geo()],
                silver_glint=SILVER_GLINT_S.tolist(), silver_tail=list(SILVER_TAIL),
                gold=[dict(j=g['j'], tag=g['tag'], p0=g['p0'].tolist(), Pi=np.round(g['Pi'], 7).tolist(), Piii=np.round(g['Piii'], 7).tolist()) for g in gold_geo()],
                gold_glint=[GOLD_GLINT_S[0].tolist(), GOLD_GLINT_S[1].tolist()], SILVER=SILVER.tolist(), GOLD=GOLD.tolist())
    holes = face_holes(); F = face_frame()
    bub = [[*(facept(0, 0, 0.02) if b[0] < 0 else tex2w(*holes[b[0]]['c']) + F['u'] * 0.018), *b[1:]] for b in bubble_field()]
    st = [[l['x'], l['z'], l['h'], l['R'], kinds[l['kind']], *l['n'], l['rot']] for l in W['stand']]
    seg_names = [names.index(g['name']) if g.get('label') and g['name'] in names else -1 for g in W['segs']]
    J = json.load(open(os.path.join(UPUB, 'hall.json')))
    J.pop('rows', None)
    J.update(tex=tex, rows_hz=ROWS_HZ, rows_t0=ROWS_T0, silt_hz=120, silt_t0=49.85, mb=dict(n=MB_N, shutter=MB_SHUTTER), row_cols=['t', 'pos3', 'f3', 'r3', 'u3', 'F', 'lamp3', 'li', 'xflow', 'xstem', 'label_em', 'face_ao',
             'lamp_floor', 'lamp_fog', 'sh_fill', 'sh_rad', 'face_w', 'fishP3', 'fishR9', 'fishMU', 'fish_s', 'swim', 'phase', 'lant_a',
             'lant3', 'ls1', 'ls2', 'la1', 'la2', 'lamp_amp', 'fl3', 'fli', 'fwA', 'fwR', 'fwB', 'few7', 'moon', 'bead3', 'bead_r', 'deck_w', 'fine', 'shell', 'text'],
             canopy=dict(X0=can.X0, Z0=can.Z0, res=can.res), lm=dict(X0=LM.X0, Z0=LM.Z0, res=LM.res, kx=LM.kx, kz=LM.kz), ao=dict(X0=AO['X0'], Z0=AO['Z0'], res=AO['res']),
             periods=dict(caus=TX['caus'][1], wave=TX['wave'][1]), decals=dec, stand=st, labels=names, seg_label=seg_names,
             snow=np.round(np.vstack([np.hstack([SP, SR[:, None], SPH, np.zeros((len(SP), 1))]),
                                      np.hstack([silt_motes()[0], silt_motes()[1][:, None], np.zeros((160, 3)), np.ones((160, 1))])]), 5).tolist(), lant_hl=400.0, lant_h=LANT_H, silt_nb=SILT_NB,
             bubbles=np.array(bub).tolist(), bub_life=BUB_LIFE, face=dict(u=F['u'].tolist(), E1=F['E1'].tolist()), page=page, silk=silk, small=small,
             canopy_f=dict(X0=cf.X0, Z0=cf.Z0, res=cf.res), t_end=T_END,
             ret=dict(stars=[dict(dw=dw.tolist(), da=da.tolist()) for dw, da in star_dirs()], thread_air=THREAD_AIR, f9_thread=F9_THREAD, YS=YS, NEFF=NEFF),
             consts=dict(YS=YS, NEFF=NEFF, SIG_T=SIG_T.tolist(), SIG_S=SIG_S.tolist(), MOON_E=MOON_E.tolist(), MOON_AIR=MOON_AIR.tolist(), LW=LW.tolist(),
                         AMB_TOP=AMB_TOP.tolist(), AMB_BOT=AMB_BOT.tolist(), moon=5.5 * K_MOON, amb=11.0, caus=P_['caus'], fog_amb=P_['fog_amb'], shaft=P_['shaft'], hg_w=0.35,
                         causL_T=TX['causL'][1], FLC=FLC.tolist(), SILT=SILT.tolist(), WARM=WARM.tolist(),
                         spot=[-0.25, 0.30, 5.6, 0.62, 1.5, 3.0]))
    json.dump(J, open(os.path.join(UPUB, 'hall.json'), 'w'), separators=(',', ':'))
    tot = sum(os.path.getsize(os.path.join(UPUB, f)) for f in os.listdir(UPUB))
    print('export shade done %.1fs, under/ %.1f MB' % (time.time() - t0, tot / 1e6))

def cmd_export_rows():
    """r30 续 22: only the per-frame table (rows.bin.gz) and hall.json's entry for it, to T_END (the textures stay as they are)"""
    import final30_dive as DV
    t0 = time.time(); P_['amb'] = 11.0; P_['shaft'] = 1.0; rows = []
    for t in np.round(np.arange(ROWS_T0, T_END + 1e-9, 1.0 / ROWS_HZ), 7):
        c = cam_at(float(t)); o = opt_at(float(t), faces=False); (lp, lc, li) = o['lamps'][0]
        pose, fs = fish_pose(float(t))
        fr = fish_rig(float(t)); la = lant_at(float(t))[1]
        lk = lant_look(float(t)); (flp, _, fli) = o['lamps'][1]
        rows.append([float(t), *c.pos, *c.f, *c.r, *c.u, float(c.F), *lp, li, o['xflow'], o['xstem'], o['label_em'], o['face_ao'], o['lamp_floor'],
                     o['lamp_fog'], o['sh_fill'], o['sh_rad'], float(smoothstep(52.5, 53.3, t)), *pose.P, *pose.R.T.ravel(), pose.MU, fs, fr['swim'], fr['phase'], la,
                     *lant_at(float(t))[0], lk['s1'], lk['s2'], lk['a1'], lk['a2'], lk['amp'], *flp, fli, *face_w(float(t)), *face_em_w(float(t)), 5.5 * k_moon(float(t)),
                     *(bead_at(float(t)) or (np.zeros(3), 0.0))[0], (bead_at(float(t)) or (None, 0.0))[1], deck_w(float(t)), 1.0 if t > 57.0 else 0.0,
                     bead_look(float(t))['shell'], bead_look(float(t))['text'],
                     (DV.fish_form(float(t)) if DV.fish_form(float(t)) is not None else -1.0), DV.water_gain(float(t))])
    P_['moon'] = 5.5 * K_MOON
    h = save_bin('rows', np.array(rows, np.float32), 'f32')
    J = json.load(open(os.path.join(UPUB, 'hall.json')))
    J['tex'] = [h if q['name'] == 'rows' else q for q in J['tex']]; J['t_end'] = T_END
    json.dump(J, open(os.path.join(UPUB, 'hall.json'), 'w'), separators=(',', ':'))
    print('rows %d (to %.4f s) %.1fs' % (len(rows), T_END, time.time() - t0))

def cmd_parts(W_=960, H_=540):
    """the hall alone at the test size (no fish, no post): ACES + gamma of (rad * transmittance) and of the full hdr with the
    fog, for the GPU check (out30/under/parts_%.2f_{rad,fog}.png)"""
    P_['moon'] = 5.5; P_['amb'] = 11.0
    ctx = world_ctx()
    disp = lambda h: np.clip(np.clip((h * (2.51 * h + 0.03)) / (h * (2.43 * h + 0.59) + 0.14), 0, 1), 0, 1) ** (1 / 2.2)
    for t in TEST_T:
        ctx['opt'] = opt_at(t); cam = cam_at(t, W_, H_)
        hdr, tr = render(ctx, cam, fro_w=int(560 * 0.75), verbose=False)
        edges, fx = tr['fro']; fog = apply_froxels(tr['Tc'], edges, fx)
        save(disp(hdr - fog), os.path.join(OUTD, 'parts_%05.2f_rad.png' % t)); save(disp(hdr), os.path.join(OUTD, 'parts_%05.2f_fog.png' % t))
        np.save(os.path.join(OUTD, 'parts_%05.2f_hdr.npy' % t), hdr.astype(np.float32)); np.save(os.path.join(OUTD, 'parts_%05.2f_fog.npy' % t), fog.astype(np.float32))
        print('parts %.2f' % t, flush=True)

KEYS = {51.0: 'ch2_F8a_v9_clean.jpg', 52.9: 'ch2_F8r_clean.jpg', 54.0: 'old/ch2_F8b_v9_clean.jpg'}   # (r32: the round-30 key moved to old/; F8b v10 is the reads version)
KEYD = os.path.join(HERE, '..', 'harness-rag-opening', 'concept', 'ch2', 'out')
def cmd_cmp():
    import final30_cmp as CMP
    res = {}
    for t, kf in KEYS.items():
        a = CMP.load(os.path.join(OUTD, 'ref_%05.2f.png' % t)); b = CMP.load(os.path.join(KEYD, kf))
        r = CMP.compare(a, b, 1.2); res[t] = r
        print('%.1f vs %-22s mean %.1f  tone %s / %s (d %.1f)  L* %.1f / %.1f  C* %.1f / %.1f  flat %.0f / %.0f  %s' % (
            t, kf, r['mean'], '/'.join('%d' % round(r['a'][k] * 100) for k in ('dark', 'mid', 'light')), '/'.join('%d' % round(r['b'][k] * 100) for k in ('dark', 'mid', 'light')),
            r['d_tone'], r['a']['Lmed'], r['b']['Lmed'], r['a']['C'], r['b']['C'], r['a'].get('flat', 0) * 100, r['b'].get('flat', 0) * 100, 'PASS' if r['pass'] else 'over'))
    json.dump({str(k): dict(mean=v['mean'], d_tone=v['d_tone'], d_L=v['d_L'], d_C=v['d_C'], a=v['a'], b=v['b'], pass_=v['pass']) for k, v in res.items()},
              open(os.path.join(OUTD, 'cmp.json'), 'w'), indent=1, default=float)
    return res

if __name__ == '__main__':
    args = sys.argv[1:]
    ss = 1.0
    if '--ss' in args: i = args.index('--ss'); ss = float(args[i + 1]); args = args[:i] + args[i + 2:]
    if args and args[0] == 'ref':
        for a in args[1:]: ref(float(a), ss)
    elif args and args[0] == 'cmp': cmd_cmp()
    elif args and args[0] == 'export': cmd_export()
    elif args and args[0] == 'export_shade': cmd_export_shade()
    elif args and args[0] == 'export_rows': cmd_export_rows()          # r30 续 22: the per-frame table only
    elif args and args[0] == 'parts': cmd_parts()
