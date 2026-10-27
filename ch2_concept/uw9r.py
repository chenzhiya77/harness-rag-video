"""uw9r - world assembly, deferred tracer, shading and froxel in-scatter for the underwater hall (v9)."""
import math, numpy as np, cv2
from PIL import Image, ImageDraw
from core import *
from uw9 import *
from hero8 import mixc
from clouds import fbm_tile
from face8b import face_texture2

Y_ = np.array([0.0, 1.0, 0.0])
np.seterr(invalid='ignore', over='ignore', divide='ignore')
def nz(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
def ntile(N, beta, seed, kmin=1.0):
    t = fbm_tile(N, beta, seed, kmin=kmin).astype(np.float32); return (t - t.mean()) / (t.std() + 1e-9)
def tsamp(tex, x, z, T):
    N = tex.shape[0]; return samp(tex, np.asarray(x) / T * N - 0.5, np.asarray(z) / T * N - 0.5, wrap=True)
def dot_tile(N, n, rmin, rmax, seed):
    rng = np.random.default_rng(seed); m = np.zeros((N, N), np.float32)
    for _ in range(n):
        x, y = rng.uniform(0, N, 2); r = rng.uniform(rmin, rmax); v = rng.uniform(0.5, 1.0)
        for ox in (-N, 0, N):
            for oy in (-N, 0, N):
                cv2.circle(m, (int((x + ox) * 4), int((y + oy) * 4)), int(r * 4), v, -1, cv2.LINE_AA, 2)
    return wblur(m, 0.7)
def wblur(img, sig):
    p = int(sig * 3.5) + 2
    q = np.pad(img, ((p, p), (p, p)) + ((0, 0),) * (img.ndim - 2), mode='wrap')
    return cv2.GaussianBlur(q, (0, 0), sig)[p:-p, p:-p]
def HG(c, g): return (1 - g * g) / (4 * np.pi * (1 + g * g - 2 * g * c) ** 1.5)

SKIN = hexlin('#CDB98F'); SKIN_D = hexlin('#75553A'); MUD_ST = hexlin('#463726'); SILT = hexlin('#8E846C')
STEM_G = hexlin('#4D7B3A'); STEM_B = hexlin('#5A5536'); CYAN = hexlin('#7FE3FF'); GREEN = hexlin('#8BF0A0')
GOLD = hexlin('#FFC46B'); WARM = hexlin('#FFC98A'); SILVER = hexlin('#DDEBFF')

def textures(seed=3):
    TX = dict(n1=ntile(512, 2.4, seed + 1, 2), n2=ntile(512, 1.5, seed + 2, 6), n3=ntile(256, 1.0, seed + 3, 20),
              dots=dot_tile(512, 520, 2.0, 5.5, seed + 4), prick=dot_tile(256, 200, 1.0, 1.9, seed + 5))
    c, Tc = caustic_tile(512, 4.0, seed + 6)
    TX['caus'] = (c, Tc); TX['causL'] = (wblur(c, 6), Tc)
    TX['wave'] = wave_tex(512, 6.0, seed + 7, slope=0.03)
    TX['sky'] = sky_tex(seed=seed + 8)
    return TX

# ---------------------------------------------------------------- the pond (one world for F8w / F8a / F8b)
LAYOUT = [
    dict(C=(-0.25, 0, 5.6), u=(0.42, 0, -0.906), L=2.1, r=0.27, name='玄奘', kind='x', leaf=(-1.25, 7.65, 0.80), yc=0.235),
    dict(C=(1.75, 0, 6.9), u=(-0.55, 0, -0.835), L=2.0, r=0.25, name='莫贺延碛', kind='g', leaf=(2.95, 8.75, 0.85)),
    dict(C=(-2.55, 0, 9.3), u=(0.72, 0, -0.69), L=1.9, r=0.24, name='玉门关', kind='g', leaf=(-3.95, 10.6, 0.8)),
    dict(C=(2.9, 0, 11.6), u=(-0.62, 0, -0.78), L=2.0, r=0.24, name='伊吾', kind='n', leaf=(4.1, 13.2, 0.85)),
    dict(C=(-3.7, 0, 13.4), u=(0.66, 0, -0.75), L=2.0, r=0.24, name='瓜州', kind='n', leaf=(-5.0, 14.9, 0.8)),
]
CLEAR = [(-1.69, 12.1, 1.15), (-0.35, 5.2, 1.15), (0.5, 0.6, 1.8), (2.6, 14.4, 0.75), (-4.6, 16.6, 0.85), (1.2, 19.2, 0.7),
         (4.9, 9.3, 0.55), (-3.3, 7.0, 0.5), (0.6, 9.4, 0.45), (-0.8, 9.2, 0.75), (-2.3, 10.35, 0.6)]
REGION = (-22, 22, -8, 40)
LINKS = ['莫贺延碛', '玉门关', '伊吾', '瓜州']
KEEPOUT = [(0.45, 0.9, 1.7), (0.38, 4.1, 1.1), (-0.1, 4.4, 1.3), (1.0, 3.0, 1.2)]   # camera zones of F8a / F8b / F8w: no stems

def pond9(seed=7):
    W = build_world([dict(d) for d in LAYOUT], seed=seed, region=REGION, aisle=(1.35, 13.5), leaf_aisle=(0, 0), clear=CLEAR,
                    leaf_r=(0.55, 1.1), seg_zone=(12.0, 26.0), cover=0.70)
    rng = np.random.default_rng(seed + 100)
    segs, leaves, stems = W['segs'], W['leaves'], W['stems']
    stand = []
    for i, l in enumerate(leaves):
        h = None
        if l['name'] == '玄奘': h = 1.05
        elif l['seg'] < 0 and rng.random() < 0.11: h = rng.uniform(0.35, 1.4)
        elif l['seg'] >= 0 and l['kind'] == 'n' and rng.random() < 0.18: h = rng.uniform(0.4, 1.2)
        if h is None: continue
        l['stand'] = h
        st = stems[i]
        rr = 0.058 if l['name'] == '玄奘' else st['r'][0] / 1.125
        stems[i] = make_stem(st['P'][0], np.array([l['x'], YS + h, l['z']]), rng, r=rr, kind=l['kind'], leaf=i, name=l['name'], n=10, bend=0.22)
        tl = (0.30, -0.62) if l['name'] == '玄奘' else (rng.normal(0, 0.18), rng.normal(0, 0.18))
        stand.append(dict(x=l['x'], z=l['z'], h=h, R=l['R'] * (1.12 if l['name'] == '玄奘' else 0.92), kind=l['kind'], name=l['name'], leaf=i,
                          n=nz(np.array([tl[0], 1.0, tl[1]])), rot=l['rot']))
    W['stand'] = stand
    for i, st in enumerate(stems):
        if st['name'] is not None: continue
        P = st['P']
        if any((np.hypot(P[:, 0] - kx, P[:, 2] - kz) < kr).any() for kx, kz, kr in KEEPOUT):
            st['skip'] = True; leaves[i]['skip'] = True
    W['stand'] = [l for l in stand if 'skip' not in leaves[l['leaf']]]
    W['float'] = [l for l in leaves if 'stand' not in l and 'skip' not in l]
    xz = segs[0]
    extras = []
    # flower stalks (one from the 玄奘 node: the pink lotus of F7)
    W['flowers'] = []
    fl = [(xz, (-0.62, YS + 0.78, 8.15))]
    for s in segs[5:40]:
        if rng.random() < 0.12: fl.append((s, (s['top'][0] + rng.normal(0, 0.4), YS + rng.uniform(0.4, 0.9), s['top'][2] + rng.normal(0, 0.4))))
    for s, top in fl:
        b = s['top'] + np.array([rng.normal(0, 0.05), 0, rng.normal(0, 0.05)])
        st = make_stem(b, np.array(top), rng, r=0.030, kind='n', leaf=-1, name=None, n=10, bend=0.25)
        st['mat'] = 3; stems.append(st); W['flowers'].append(np.array(top))
    # rolled young leaves (荷钱 still furled, not yet at the surface)
    for k in range(14):
        x, z = rng.uniform(-9, 9), rng.uniform(2.5, 22)
        if abs(x) < 1.0 and z < 9: continue
        ytop = rng.uniform(1.6, 3.9)
        st = make_stem(np.array([x, -0.05, z]), np.array([x + rng.normal(0, 0.2), ytop, z + rng.normal(0, 0.2)]), rng, r=0.022, n=6, bend=0.18)
        stems.append(st)
        p0 = st['P'][-1]; d = nz(np.array([rng.normal(0, 0.25), 1.0, rng.normal(0, 0.25)]))
        extras.append(dict(P=np.array([p0, p0 + d * 0.22, p0 + d * 0.46 + np.array([rng.normal(0, 0.03), 0, 0])]), r=np.array([0.034, 0.042, 0.03]), mat=4))
    # 藕带: slender white shoots creeping from nodes through the mud
    for s in segs[:46]:
        if s['name'] not in ('玄奘', '莫贺延碛') and rng.random() > 0.45: continue
        d = -s['u'] if rng.random() < 0.6 else nz(np.cross(s['u'], Y_) * rng.choice([-1, 1]) - s['u'] * 0.5)
        p = s['K'] - s['u'] * s['rk'] * 0.4; p = np.array([p[0], 0.035, p[2]])
        pts = [p]
        for j in range(4):
            d = nz(d + np.array([rng.normal(0, 0.25), 0, rng.normal(0, 0.25)])); p = p + d * rng.uniform(0.25, 0.4)
            pts.append(np.array([p[0], 0.03 - 0.012 * j, p[2]]))
        extras.append(dict(P=np.array(pts), r=np.linspace(0.026, 0.016, len(pts)), mat=5))
    W['extras'] = extras
    # mud decals: fallen leaf fragments and old seed pods
    dec = []
    for k in range(150):
        x, z = rng.uniform(-11, 11), rng.uniform(0.5, 26)
        dec.append(dict(x=x, z=z, R=rng.uniform(0.18, 0.5), rot=rng.uniform(0, 6.28), kind='leaf', seed=k))
    for k in range(34):
        x, z = rng.uniform(-8, 8), rng.uniform(1.0, 16)
        dec.append(dict(x=x, z=z, R=rng.uniform(0.07, 0.11), rot=rng.uniform(0, 6.28), kind='pod', seed=k))
    dec.append(dict(x=0.62, z=4.7, R=0.10, rot=0.4, kind='pod', seed=99))
    dec.append(dict(x=0.25, z=3.05, R=0.11, rot=1.4, kind='pod', seed=97))
    dec.append(dict(x=-1.15, z=4.3, R=0.10, rot=2.4, kind='pod', seed=96))
    dec.append(dict(x=0.55, z=2.75, R=0.38, rot=0.3, kind='leaf', seed=95))
    dec.append(dict(x=-1.15, z=4.25, R=0.42, rot=1.1, kind='leaf', seed=98))
    W['decals'] = dec
    return W

LOTUS_R25 = np.array([0.052, YS + 0.78, 8.743])     # 1.7 m from 玄奘's leaf centre (-1.25, 7.65), bearing -60 deg in m8's (s, l)
def move_lotus(W, top=LOTUS_R25):
    """r25: F8w / F8m put 玄奘's pink lotus just outside its leaf's rim (1.7 m from the centre, as F7; bearing -60 deg where F7 has
    -17: a cheat, so that the shots looking toward the moon show it whole beside the leaf instead of behind it). Its stalk leans
    over from the same 藕 node. The underwater frames (F8a, F8b, F8r) keep pond9()'s lotus (0.8 m out), so they stay as delivered."""
    old = W['flowers'][0]
    st = [s for s in W['stems'] if s.get('mat') == 3 and np.allclose(s['P'][-1], old)][0]
    t = np.linspace(0, 1, len(st['P']))[:, None]
    st['P'] = st['P'] + (np.asarray(top, float) - old)[None] * (t * t * (3 - 2 * t))
    W['flowers'][0] = np.asarray(top, float)
    return W

# ---------------------------------------------------------------- capsule table
def cap_table(W):
    PA, PB, R, own, mat, S0, S1 = [], [], [], [], [], [], []
    MAT = {'n': 0, 'x': 1, 'g': 2}
    for i, st in enumerate(W['stems']):
        if st.get('skip'): continue
        P, r = st['P'], st['r']; acc = 0.0; m = st.get('mat', MAT.get(st['kind'], 0))
        for k in range(len(P) - 1):
            L = float(np.linalg.norm(P[k + 1] - P[k]))
            PA.append(P[k]); PB.append(P[k + 1]); R.append(0.5 * (r[k] + r[k + 1])); own.append(i); mat.append(m)
            S0.append(acc); S1.append(acc + L); acc += L
    for j, e in enumerate(W['extras']):
        P, r = e['P'], e['r']; acc = 0.0
        for k in range(len(P) - 1):
            L = float(np.linalg.norm(P[k + 1] - P[k]))
            PA.append(P[k]); PB.append(P[k + 1]); R.append(0.5 * (r[k] + r[k + 1])); own.append(-1 - j); mat.append(e['mat'])
            S0.append(acc); S1.append(acc + L); acc += L
    A = lambda v, t=np.float64: np.array(v, t)
    return dict(PA=A(PA), PB=A(PB), R=A(R), own=A(own, np.int32), mat=A(mat, np.int32), S0=A(S0), S1=A(S1))

# ---------------------------------------------------------------- light-space max-height map (moon shadows of roots + stems)
class LightMap:
    def __init__(s, W, caps, region=(-14, 14, -4, 34), res=0.025):
        s.kx, s.kz = LW[0] / LW[1], LW[2] / LW[1]
        X0, X1, Z0, Z1 = region
        X0 += min(0, -s.kx * YS) - 0.5; X1 += max(0, -s.kx * YS) + 0.5; Z0 += min(0, -s.kz * YS) - 0.5; Z1 += max(0, -s.kz * YS) + 0.5
        s.X0, s.Z0, s.res = X0, Z0, res
        s.Wd, s.Hd = int((X1 - X0) / res), int((Z1 - Z0) / res)
        s.hm = np.full((s.Hd, s.Wd), -9.0, np.float32); s.id = -np.ones((s.Hd, s.Wd), np.int32)
        az = np.array([LW[0], LW[2]]); az /= np.linalg.norm(az); pp = np.array([-az[1], az[0]])
        se = LW[1]
        for i, g in enumerate(W['segs']):
            pts = []
            for c, r in ((g['A'] - g['u'] * g['rk'] * 0.4, g['rk']), (g['C'], g['r'])):
                q = np.array(s.pix(c))
                th = np.linspace(0, 2 * np.pi, 24, endpoint=False)
                pts += list(q[None] + (np.cos(th)[:, None] * az[None] * (r / se) + np.sin(th)[:, None] * pp[None] * r) / res)
            hull = cv2.convexHull(np.round(np.array(pts)).astype(np.int32))
            s.put(hull, g['C'][1] + 0.45 * g['r'], i)
        for j in range(len(caps['R'])):
            pa, pb, r = caps['PA'][j], caps['PB'][j], caps['R'][j]
            if min(pa[1], pb[1]) > YS: continue
            pb2 = pb if pb[1] <= YS else pa + (pb - pa) * (YS - pa[1]) / (pb[1] - pa[1])
            q0, q1 = np.array(s.pix(pa)), np.array(s.pix(pb2))
            d = q1 - q0; L = np.linalg.norm(d)
            d = d / L if L > 1e-6 else np.array([1.0, 0]); n = np.array([-d[1], d[0]]); w = r / res + 0.6
            poly = np.array([q0 - d * w + n * w, q1 + d * w + n * w, q1 + d * w - n * w, q0 - d * w - n * w])
            o = caps['own'][j]
            s.put(np.round(poly).astype(np.int32), max(pa[1], pb2[1]), 1000 + o if o >= 0 else 5000 - o)
    def pix(s, P):
        P = np.asarray(P, np.float64)
        return (P[..., 0] - s.kx * P[..., 1] - s.X0) / s.res, (P[..., 2] - s.kz * P[..., 1] - s.Z0) / s.res
    def put(s, poly, val, oid):
        x0, y0 = poly.reshape(-1, 2).min(0); x1, y1 = poly.reshape(-1, 2).max(0) + 1
        x0, y0 = max(0, x0), max(0, y0); x1, y1 = min(s.Wd, x1), min(s.Hd, y1)
        if x0 >= x1 or y0 >= y1: return
        m = np.zeros((y1 - y0, x1 - x0), np.uint8)
        cv2.fillPoly(m, [poly.reshape(-1, 1, 2) - np.array([x0, y0], np.int32)], 1)
        sub = s.hm[y0:y1, x0:x1]; sid = s.id[y0:y1, x0:x1]
        sel = (m > 0) & (val > sub); sub[sel] = val; sid[sel] = oid
    def shadow(s, P, oid=None, rad=1.1, bil=True):
        u, v = s.pix(P); y = np.asarray(P)[..., 1]
        acc = np.zeros(np.shape(y), np.float32)
        for du, dv in ((0, 0), (rad, 0.35 * rad), (-rad, -0.35 * rad), (0.35 * rad, -rad), (-0.35 * rad, rad)):
            if not bil:
                ui = np.clip(np.round(u + du).astype(np.int32), 0, s.Wd - 1); vi = np.clip(np.round(v + dv).astype(np.int32), 0, s.Hd - 1)
                occ = s.hm[vi, ui] > y + 0.03
                if oid is not None: occ &= s.id[vi, ui] != oid
                acc += occ; continue
            uu, vv = u + du, v + dv
            u0 = np.floor(uu).astype(np.int32); v0 = np.floor(vv).astype(np.int32)
            fu = (uu - u0).astype(np.float32); fv = (vv - v0).astype(np.float32)
            for a, b, w in ((0, 0, (1 - fu) * (1 - fv)), (1, 0, fu * (1 - fv)), (0, 1, (1 - fu) * fv), (1, 1, fu * fv)):
                ui = np.clip(u0 + a, 0, s.Wd - 1); vi = np.clip(v0 + b, 0, s.Hd - 1)
                occ = s.hm[vi, ui] > y + 0.03
                if oid is not None: occ &= s.id[vi, ui] != oid
                acc += occ * w
        return 1 - acc / 5.0

class Canopy2(Canopy):
    """floating leaves + the long low-moon shadows of the standing leaves on the water surface"""
    def __init__(s, W, region=REGION, res=0.025):
        Canopy.__init__(s, W['float'], region, res)
        m = np.zeros_like(s.mask)
        ka = math.cos(math.radians(MOON_EL)) / math.sin(math.radians(MOON_EL))
        az = np.array([MOON_AIR[0], MOON_AIR[2]]); az /= np.linalg.norm(az)
        for l in W['stand']:
            c = np.array([l['x'], l['z']]) - az * l['h'] * ka
            cx, cy = (c[0] - s.X0) / res, (c[1] - s.Z0) / res
            ang = math.degrees(math.atan2(az[1], az[0]))
            cv2.ellipse(m, (int(cx * 4), int(cy * 4)), (int(l['R'] / math.sin(math.radians(MOON_EL)) / res * 4 * 0.9), int(l['R'] / res * 4)),
                        ang, 0, 360, 0.70, -1, cv2.LINE_AA, 2)
        s.soft = np.maximum(s.soft, cv2.GaussianBlur(m, (0, 0), 0.25 / res))

def ao_map(W, caps, region=(-14, 14, -4, 34), res=0.03):
    X0, X1, Z0, Z1 = region
    Wd, Hd = int((X1 - X0) / res), int((Z1 - Z0) / res)
    m = np.zeros((Hd, Wd), np.float32)
    P = lambda p: (int(((p[0] - X0) / res) * 4), int(((p[2] - Z0) / res) * 4))
    for g in W['segs']:
        a = g['A'] - g['u'] * g['rk'] * 0.3
        cv2.line(m, P(a), P(g['C']), 1.0, max(1, int(2 * g['r'] / res * 1.05)), cv2.LINE_AA, 2)
    for j in range(len(caps['R'])):
        pa, pb = caps['PA'][j], caps['PB'][j]
        if pa[1] < 0.25:
            cv2.circle(m, P(pa), int(caps['R'][j] * 2.2 / res * 4), 0.8, -1, cv2.LINE_AA, 2)
    m = cv2.GaussianBlur(m, (0, 0), 0.16 / res)
    return dict(m=m, X0=X0, Z0=Z0, res=res)

# ---------------------------------------------------------------- tracing
def trace(W, cam, caps, tmax=60.0):
    Hh, Ww = cam.H, cam.W
    D = cam_rays(cam); o = cam.pos.astype(np.float64)
    dy = D[..., 1]
    tf = np.where(dy < -1e-6, -o[1] / np.minimum(dy, -1e-6), np.inf).astype(np.float32)
    tc = np.where(dy > 1e-6, (YS - o[1]) / np.maximum(dy, 1e-6), np.inf).astype(np.float32)
    T = np.minimum(tf, tc); K = np.where(tf < tc, 1, 2).astype(np.int8)
    I = -np.ones((Hh, Ww), np.int32); PT = np.zeros((Hh, Ww), np.int8)
    for i, s in enumerate(W['segs']):
        if np.linalg.norm(s['C'] - o) > tmax: continue
        pts = np.array([s['A'] - s['u'] * s['rk'] * 0.7, s['C']])
        bb = proj_bbox(cam, pts.min(0) - s['r'] - 0.03, pts.max(0) + s['r'] + 0.03, Ww, Hh)
        if bb is None: continue
        x0, x1, y0, y1 = bb
        t, part = isect_segment(o, D[y0:y1, x0:x1].reshape(-1, 3).astype(np.float64), s)
        t = t.reshape(y1 - y0, x1 - x0); part = part.reshape(y1 - y0, x1 - x0)
        sub = T[y0:y1, x0:x1]; m = t < sub
        if m.any():
            sub[m] = t[m]; K[y0:y1, x0:x1][m] = 3; I[y0:y1, x0:x1][m] = i; PT[y0:y1, x0:x1][m] = part[m]
    for j in range(len(caps['R'])):
        pa, pb, r = caps['PA'][j], caps['PB'][j], caps['R'][j]
        if min(pa[1], pb[1]) > YS or np.linalg.norm(pa - o) > tmax: continue
        bb = proj_bbox(cam, np.minimum(pa, pb) - r, np.maximum(pa, pb) + r, Ww, Hh, pad=2)
        if bb is None: continue
        x0, x1, y0, y1 = bb
        t = isect_capsule(o, D[y0:y1, x0:x1].reshape(-1, 3).astype(np.float64), pa, pb, r).reshape(y1 - y0, x1 - x0)
        sub = T[y0:y1, x0:x1]; m = t < sub
        if m.any():
            sub[m] = t[m]; K[y0:y1, x0:x1][m] = 4; I[y0:y1, x0:x1][m] = j
    return dict(D=D, T=T, K=K, I=I, PT=PT)

# ---------------------------------------------------------------- lighting
def amb_y(y): return (0.45 + 0.55 * np.clip(y / YS, 0, 1))[:, None]

def spot_gain(Qx, Qz, opt, fog=False):
    """the hero shaft: a brighter patch where the moon comes straight through one gap (opt['spot'] = (P, R, gain[, fog_gain]))"""
    sp = opt.get('spot')
    if sp is None: return 1.0
    p, R, g = np.asarray(sp[0], np.float64), sp[1], sp[2]
    if fog and len(sp) > 3: g = sp[3]
    du = (YS - p[1]) / LW[1]; qx, qz = p[0] + LW[0] * du, p[2] + LW[2] * du
    return 1.0 + g * np.exp(-((Qx - qx) ** 2 + (Qz - qz) ** 2) / (R * R))

def light(P, N, alb, Dd, ctx, oid=None, ao=None, wrap=0.0):
    can, LM, TX, opt = ctx['can'], ctx['LM'], ctx['TX'], ctx['opt']
    y = P[:, 1]
    ndl = np.clip((N @ LW + wrap) / (1 + wrap), 0, 1)
    du = np.clip(YS - y, 0, None) / LW[1]
    Tl = np.exp(-SIG_T[None] * du[:, None])
    Qx, Qz = P[:, 0] + LW[0] * du, P[:, 2] + LW[2] * du
    vis = can.vis(Qx, Qz) * spot_gain(Qx, Qz, opt)
    c = tsamp(TX['caus'][0], Qx, Qz, TX['caus'][1])
    caus = 0.42 + 0.58 * c * smoothstep(0.0, 1.2, du)
    sh = LM.shadow(P, oid, rad=opt.get('sh_rad', 1.1)) if oid is not None or True else 1.0
    if opt.get('sh_fill'): sh = opt['sh_fill'] + (1 - opt['sh_fill']) * sh   # moonlight scattered forward into the shadows (F8r)
    Lm = MOON_E[None] * P_['moon'] * (ndl * vis * caus * sh)[:, None] * Tl
    a = (AMB_TOP[None] * (0.55 + 0.45 * N[:, 1:2]) + AMB_BOT[None] * (0.45 - 0.45 * N[:, 1:2])) * P_['amb'] * amb_y(y)
    if ao is not None: a = a * ao[:, None]
    L = Lm + a
    for (lp, lc, li) in opt.get('lamps', []):
        l = np.asarray(lp)[None] - P; d2 = (l * l).sum(-1); d = np.sqrt(d2)
        nl = np.clip(((N * l).sum(-1) / np.maximum(d, 1e-6) + 0.15) / 1.15, 0, 1)
        if oid is None: li = li * opt.get('lamp_floor', 1.0)
        L = L + np.asarray(lc)[None] * (li * nl / (d2 + 0.08))[:, None] * np.exp(-SIG_T[None] * d[:, None])
    return alb * L

# ---------------------------------------------------------------- materials
def face_generic(N=512, seed=11):
    col, disc, em, holes, srcs, hm, hid, hq = face_texture2(N, seed=seed, dim=True)
    nn = cv2.resize(ntile(256, 1.6, seed + 4, 3), (N, N)); n2 = cv2.resize(ntile(256, 0.9, seed + 5, 30), (N, N))
    hb = cv2.GaussianBlur(hm, (0, 0), N / 160)
    c = N / 2; yy, xx = np.mgrid[0:N, 0:N].astype(np.float32); r = np.hypot(xx + 0.5 - c, yy + 0.5 - c) / (N * 0.47)
    hs = cv2.GaussianBlur(hm, (0, 0), N / 330)
    alb = SILT[None, None] * (0.88 + 0.12 * nn + 0.05 * n2)[..., None] * (1 - 0.20 * hb - 0.62 * hs)[..., None]
    rim = smoothstep(0.93, 0.975, r)
    alb = mixc(alb, SKIN_D * 0.9, rim * 0.85)
    alb = alb * (1 - 0.35 * smoothstep(0.985, 1.0, r))[..., None]
    return dict(alb=alb.astype(np.float32), em=None, hm=hm, hb=hb, r=r, N=N)

def face_leak(N=512, seed=11, amt=0.05):
    """玄奘's face in F8a: silted like the rest, but the table of contents glows faintly through the silt"""
    g = face_generic(N, seed)
    col, disc, em, holes, srcs, hm, hid, hq = face_texture2(N, seed=5, dim=False)
    th = cv2.resize(ntile(256, 1.8, seed + 9, 3), (N, N))
    leak = np.clip(0.35 + 0.35 * th, 0.05, 1)[..., None]
    e = cv2.GaussianBlur(em, (0, 0), N / 200) * leak * amt
    cen = np.exp(-((g['r'] / 0.16) ** 2))
    e += CYAN[None, None] * (cen * 0.05 * amt / 0.05)[..., None] * leak
    g['em'] = e.astype(np.float32)
    return g

def seg_frames(S):
    U = np.array([s['u'] for s in S]); E1 = nz(np.cross(Y_[None], U)); E2 = np.cross(U, E1)
    return dict(C=np.array([s['C'] for s in S]), U=U, R=np.array([s['r'] for s in S]), A2=np.array([s['A2'] for s in S]),
                K=np.array([s['K'] for s in S]), RK=np.array([s['rk'] for s in S]), E1=E1, E2=E2, RF=np.array([s.get('rf', s['r']) for s in S]), seed=np.array([s['seed'] for s in S], np.float64))

def label_tex(name, kind, w=420, h=104):
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
    edge = {'x': (127, 227, 255, 255), 'g': (139, 240, 160, 255)}.get(kind, (150, 122, 86, 255))
    dr.rounded_rectangle((4, 4, w - 5, h - 5), radius=10, fill=(236, 226, 200, 255), outline=edge, width=7 if kind != 'n' else 4)
    fs = int(h * 0.56) if len(name) <= 3 else int(min(h * 0.56, (w - 40) / len(name)))
    dr.text((w / 2, h / 2 + 2), name, font=font(SERIF, fs), fill=(52, 34, 18, 255), anchor='mm')
    a = np.asarray(img).astype(np.float32) / 255
    emm = np.zeros((h, w), np.float32)
    if kind != 'n':
        e = Image.new('L', (w, h), 0); de = ImageDraw.Draw(e)
        de.rounded_rectangle((4, 4, w - 5, h - 5), radius=10, outline=255, width=9)
        emm = np.asarray(e).astype(np.float32) / 255
    return a[..., :3] ** 2.2, a[..., 3], emm

def shade_floor(P, Dd, t, ctx, idxmap):
    TX, W, cam, opt = ctx['TX'], ctx['W'], ctx['cam'], ctx['opt']
    x, z = P[:, 0], P[:, 2]
    n1 = tsamp(TX['n1'], x, z, 11.0); n2 = tsamp(TX['n2'], x, z, 3.1); n3 = tsamp(TX['n3'], x + 0.3, z, 0.8)
    base = mixc(hexlin('#3A3428'), hexlin('#7E6F55'), np.clip(0.42 + 0.15 * n1 + 0.08 * n2 + 0.04 * n3, 0, 1))
    k = 2 * np.pi / 0.17
    ph = (x * 0.83 + z * 0.56) * k + 2.4 * n1 + 0.9 * n2
    fade = smoothstep(15.0, 4.0, t) * np.clip(0.5 + 0.45 * n1, 0, 1)
    sn, cs = np.sin(ph), np.cos(ph)
    alb = base * (0.90 + 0.17 * (0.5 + 0.5 * sn) * fade)[:, None]
    A = 0.0045
    N = nz(np.stack([-A * k * cs * 0.83 * fade, np.ones_like(x), -A * k * cs * 0.56 * fade], -1))
    em = np.zeros_like(alb)
    for d in W['decals']:
        if math.hypot(d['x'] - cam.pos[0], d['z'] - cam.pos[2]) > 22: continue
        R = d['R'] * 1.15
        bb = proj_bbox(cam, np.array([d['x'] - R, 0, d['z'] - R]), np.array([d['x'] + R, 0.001, d['z'] + R]), cam.W, cam.H, pad=2)
        if bb is None: continue
        x0, x1, y0, y1 = bb
        sub = idxmap[y0:y1, x0:x1]; ii = sub[sub >= 0]
        if ii.size == 0: continue
        cr, sr = math.cos(d['rot']), math.sin(d['rot'])
        lx = ((x[ii] - d['x']) * cr + (z[ii] - d['z']) * sr) / d['R']; lz = (-(x[ii] - d['x']) * sr + (z[ii] - d['z']) * cr) / d['R']
        rr = np.hypot(lx, lz); th = np.arctan2(lz, lx)
        if d['kind'] == 'leaf':
            ph1 = d['seed'] * 1.7
            Re = 1 + 0.09 * np.sin(5 * th + ph1) + 0.05 * np.sin(11 * th + 2 * ph1) + 0.12 * tsamp(TX['n2'], lx * 0.6 + d['seed'], lz * 0.6, 1.0) * 0.5
            Re = Re * np.where(np.cos(th - ph1) > 0.55, 0.55 + 0.45 * smoothstep(0.55, 1.0, np.cos(th - ph1)) * 0 + 0.0, 1.0) if d['seed'] % 3 == 0 else Re
            a = smoothstep(1.0, 0.95, rr / Re)
            hole = smoothstep(0.62, 0.95, tsamp(TX['n2'], lx * 0.9 + 5 * d['seed'], lz * 0.9, 1.6)) * smoothstep(0.2, 0.6, rr)
            a = a * (1 - hole)
            nv = 17; q = np.abs(((th / (2 * np.pi) * nv) % 1.0) - 0.5) * 2
            vein = np.exp(-((1 - q) * nv * rr * 0.9) ** 2 / 0.6) * smoothstep(0.03, 0.12, rr)
            lc = mixc(hexlin('#3A2B19'), hexlin('#5E4626'), np.clip(0.5 + 0.35 * tsamp(TX['n1'], lx + d['seed'], lz, 2.0), 0, 1))
            lc = lc * (1 + 0.35 * vein)[:, None] * (1 - 0.3 * smoothstep(0.8, 1.0, rr / Re))[:, None]
            silt = np.clip(0.35 + 0.4 * tsamp(TX['n2'], lx * 0.5, lz * 0.5 + d['seed'], 1.2), 0, 0.85)
            lc = mixc(lc, alb[ii], silt)
            alb[ii] = mixc(alb[ii], lc, a)
        else:
            a = smoothstep(1.0, 0.93, rr)
            pc = hexlin('#3B2914') * (0.8 + 0.3 * smoothstep(0.9, 0.5, rr))[:, None]
            hl = np.zeros_like(rr)
            for k2 in range(9):
                if k2 == 0: hx, hz = 0.0, 0.0
                else: aa = k2 * 2 * np.pi / 8 + d['seed']; hx, hz = 0.55 * math.cos(aa), 0.55 * math.sin(aa)
                hl = np.maximum(hl, smoothstep(0.17, 0.11, np.hypot(lx - hx, lz - hz)))
            pc = pc * (1 - 0.8 * hl)[:, None]
            rim = np.exp(-((rr - 0.93) / 0.07) ** 2)
            pc = pc * (1 + 0.6 * rim)[:, None]
            alb[ii] = mixc(alb[ii], pc, a)
            N[ii] = nz(N[ii] + np.stack([lx, np.zeros_like(lx), lz], -1) * (rim * 0.8)[:, None])
    aom = ctx['AO']
    u = (x - aom['X0']) / aom['res'] - 0.5; v = (z - aom['Z0']) / aom['res'] - 0.5
    ao = 1 - 0.62 * np.clip(samp(aom['m'], u, v), 0, 1)
    return alb, N, em, ao

def shade_segs(P, Dd, t, ii, part, ctx):
    TX, W, cam, opt, F = ctx['TX'], ctx['W'], ctx['cam'], ctx['opt'], ctx['SF']
    C, u, r, A2, Kc, rk, E1, E2 = F['C'][ii], F['U'][ii], F['R'][ii], F['A2'][ii], F['K'][ii], F['RK'][ii], F['E1'][ii], F['E2'][ii]
    sd = F['seed'][ii]
    N = np.zeros_like(P); part = np.zeros(P.shape[0], np.int8)
    for key in np.unique(ii):
        g = W['segs'][int(key)]; j = np.nonzero(ii == key)[0]
        _, pp, _ = lotus_sdf(P[j], g, parts=True); part[j] = pp
        N[j] = lotus_normal(P[j], g)
        jf = j[pp == 1]; N[jf] = g['u'][None]
    d = P - A2
    sax = (d * u).sum(-1)
    phi = np.arctan2((d * E2).sum(-1), (d * E1).sum(-1))
    arc = phi * r
    sp = tsamp(TX['dots'], sax + sd * 3.1, arc + sd * 1.3, 0.62)
    n2 = tsamp(TX['n2'], sax * 1.3 + sd * 7, arc * 1.3, 1.7); n1 = tsamp(TX['n1'], sax * 0.6 + sd * 5, arc * 0.6, 3.0)
    alb = SKIN[None] * (0.90 + 0.09 * n2)[:, None]
    alb = mixc(alb, SKIN_D, np.clip(0.75 * sp, 0, 0.8))
    lng = 0.5 + 0.5 * np.sin(arc * 2 * np.pi / 0.05 + n2 * 0.6)
    alb = alb * (0.96 + 0.05 * lng)[:, None]
    st = smoothstep(0.10, -0.55, N[:, 1] + 0.15 * n1) * 0.85 + smoothstep(0.22, 0.02, P[:, 1] + 0.04 * n2) * 0.6
    alb = mixc(alb, MUD_ST, np.clip(st, 0, 0.92))
    sl = smoothstep(0.30, 0.85, N[:, 1] + 0.18 * n1) * opt.get('silt_top', 0.8)
    alb = mixc(alb, SILT * (0.9 + 0.12 * n2)[:, None], sl)
    sA = sax + r                                   # distance from the node along the axis
    nb = np.exp(-((sA / r - 0.10) / 0.10) ** 2) * (part == 0)
    alb = mixc(alb, SKIN_D * 0.55, np.clip(nb * 0.8 + (part == 3) * 0.55 + (part == 4) * 0.25, 0, 0.9))
    ring = np.exp(-((sA / r + 0.02) / 0.05) ** 2) * (part != 1)
    alb = alb * (1 - 0.45 * ring)[:, None]
    em = np.zeros_like(alb)
    # cut faces
    mf = part == 1
    if mf.any():
        jf = np.nonzero(mf)[0]
        rf = F['RF'][ii[jf]]
        fx = ((P[jf] - C[jf]) * E1[jf]).sum(-1) / rf; fy = ((P[jf] - C[jf]) * E2[jf]).sum(-1) / rf
        for key in np.unique(ii[jf]):
            tex = opt['faces'].get(int(key), ctx['FG'])
            sel = ii[jf] == key; j2 = jf[sel]
            Nn = tex['N']; c = Nn / 2; Rt = Nn * 0.47
            uu, vv = c + fx[sel] * Rt - 0.5, c - fy[sel] * Rt - 0.5
            if tex.get('prelit'):
                alb[j2] = 0.0
                em[j2] = samp(tex['em'], uu, vv)
                if tex.get('alb') is not None:
                    a2 = samp(tex['silt_a'], uu, vv)
                    alb[j2] = samp(tex['alb'], uu, vv) * a2[:, None]; em[j2] *= (1 - a2)[:, None]
            else:
                alb[j2] = samp(tex['alb'], uu, vv)
                if tex.get('em') is not None: em[j2] = samp(tex['em'], uu, vv)
    # 签条 labels
    for key in np.unique(ii):
        g = W['segs'][int(key)]
        if not g.get('label') or g['name'] is None: continue
        if np.linalg.norm(g['C'] - cam.pos) > opt.get('label_far', 16): continue
        lab = ctx['labels'].get(g['name'])
        if lab is None:
            lab = ctx['labels'][g['name']] = label_tex(g['name'], g['kind'])
        sel = (ii == key) & (part == 0); jj = np.nonzero(sel)[0]
        if jj.size == 0: continue
        Ls = min(0.62, 0.42 * g['L']); s0 = 0.14 * g['L'] + 0.05; wphi = 0.075 / g['r']
        vc = cam.pos - g['C']; vc = vc - (vc @ g['u']) * g['u']
        e1, e2 = F['E1'][key], F['E2'][key]
        phic = math.atan2(vc @ e2, vc @ e1); phic = phic + 0.55 * (math.pi / 2 - phic) * 0.6
        sp_ = ((g['C'] - P[jj]) * g['u']).sum(-1)
        dphi = (phi[jj] - phic + np.pi) % (2 * np.pi) - np.pi
        a_ = (sp_ - s0) / Ls; b_ = (dphi + wphi) / (2 * wphi)
        ok = (a_ >= 0) & (a_ <= 1) & (b_ >= 0) & (b_ <= 1)
        if not ok.any(): continue
        def wpt(sv, ph):
            q = g['A2'] + g['u'] * (np.dot(g['C'] - g['A2'], g['u']) - sv) + g['r'] * (math.cos(ph) * e1 + math.sin(ph) * e2)
            X, Yy, _ = cam.project(q[None]); return X[0], Yy[0]
        pa0, pa1 = wpt(s0, phic), wpt(s0 + Ls, phic)
        pb0, pb1 = wpt(s0 + Ls / 2, phic - wphi), wpt(s0 + Ls / 2, phic + wphi)
        aa = a_ if pa1[0] > pa0[0] else 1 - a_
        bb = 1 - b_ if pb1[1] < pb0[1] else b_
        lc, la, le = lab
        hh, ww = la.shape
        uu, vv = aa[ok] * (ww - 1), bb[ok] * (hh - 1)
        j3 = jj[ok]
        al = samp(la, uu, vv) * opt.get('label_alpha', {}).get(g['kind'], 0.62)
        alb[j3] = mixc(alb[j3], samp(lc, uu, vv) * 0.85, al)
        if g['kind'] != 'n':
            ec = CYAN if g['kind'] == 'x' else GREEN
            em[j3] += ec[None] * (samp(le, uu, vv) * opt.get('label_em', 0.5))[:, None]
    ao = 0.30 + 0.70 * smoothstep(-0.02, 0.20, P[:, 1]) * (0.75 + 0.25 * np.clip(N[:, 1] + 0.6, 0, 1))
    ao = np.where(part == 1, np.maximum(ao, opt.get('face_ao', 0.62)), ao)
    return alb, N, em, ao

def shade_caps(P, Dd, t, ci, ctx):
    TX, caps, opt = ctx['TX'], ctx['caps'], ctx['opt']
    pa, pb, r, mat = caps['PA'][ci], caps['PB'][ci], caps['R'][ci], caps['mat'][ci]
    ab = pb - pa; L2 = np.maximum((ab * ab).sum(-1), 1e-9)
    tau = np.clip(((P - pa) * ab).sum(-1) / L2, 0, 1)
    N = nz(P - (pa + ab * tau[:, None]))
    s = caps['S0'][ci] + tau * (caps['S1'][ci] - caps['S0'][ci])
    a = ab / np.sqrt(L2)[:, None]
    ref = np.where((np.abs(a[:, 1]) > 0.9)[:, None], np.array([1.0, 0, 0])[None], Y_[None])
    e1 = nz(np.cross(a, ref)); e2 = np.cross(a, e1)
    phi = np.arctan2((N * e2).sum(-1), (N * e1).sum(-1))
    own = caps['own'][ci]
    arc = phi * r + own * 0.37
    pr = tsamp(TX['prick'], arc, s + own * 0.71, 0.32)
    n2 = tsamp(TX['n2'], arc * 2 + own, s * 0.5, 2.0)
    alb = mixc(STEM_B, STEM_G, smoothstep(0.15, 1.4, s + 0.2 * n2)) * (0.92 + 0.08 * np.sin(phi * 22 + n2))[:, None]
    alb = alb * (1 - 0.45 * pr)[:, None]
    em = np.zeros_like(alb)
    m4 = mat == 4
    if m4.any():
        sp = 0.5 + 0.5 * np.sin(phi[m4] * 1.0 + s[m4] * 34)
        alb[m4] = mixc(hexlin('#6E8A3E'), hexlin('#A3B865'), 0.35 + 0.5 * sp)
    m5 = mat == 5
    if m5.any():
        alb[m5] = mixc(hexlin('#E3D8BE'), hexlin('#C9A99A'), smoothstep(0.6, 1.3, s[m5])) * (0.9 + 0.1 * n2[m5])[:, None]
        alb[m5] = mixc(alb[m5], MUD_ST, np.clip(smoothstep(0.2, -0.6, N[m5, 1]) * 0.8, 0, 1))
    rim = (1 - np.abs((N * Dd).sum(-1))) ** 2.2
    back = np.clip(0.35 + 0.65 * (Dd @ LW), 0, 1)
    tl = np.exp(-SIG_T[None] * (np.clip(YS - P[:, 1:2], 0, None) / LW[1]))
    stem = (mat <= 3)
    em += hexlin('#A9D47A')[None] * (0.10 * rim * back * stem)[:, None] * tl * opt.get('stem_rim', 1.0)
    m1 = mat == 1
    if m1.any():
        fl = opt.get('xflow', 0.0)
        pulse = sum(np.exp(-(((s[m1] - fl - k * 0.9) % 3.6 - 1.8) / 0.22) ** 2) for k in range(4))
        core = np.abs((N[m1] * Dd[m1]).sum(-1)) ** 2
        em[m1] += CYAN[None] * ((0.05 + 0.20 * pulse) * (0.35 + 0.65 * core) * opt.get('xstem', 1.0))[:, None]
        alb[m1] = mixc(alb[m1], hexlin('#5E9A8A'), 0.35)
    m2 = mat == 2
    if m2.any():
        em[m2] += GREEN[None] * (0.025 * opt.get('gstem', 1.0)) * np.ones((m2.sum(), 1))
    return alb, N, em

# ---------------------------------------------------------------- ceiling (water surface from below)
def shade_ceiling(P, Dd, ctx):
    TX, W, can, opt = ctx['TX'], ctx['W'], ctx['can'], ctx['opt']
    x, z = P[:, 0], P[:, 2]
    g, Tw = TX['wave']; Nw = g.shape[0]
    gs = samp(g, x / Tw * Nw - 0.5, z / Tw * Nw - 0.5, wrap=True)
    nd = nz(np.stack([gs[:, 0], -np.ones_like(x), gs[:, 1]], -1))
    cosi = -(Dd * nd).sum(-1)
    eta = NEFF
    k = 1 - eta * eta * (1 - cosi * cosi)
    tir = k < 0
    ck = np.sqrt(np.maximum(k, 0))
    Ta = nz(eta * Dd + (eta * cosi - ck)[:, None] * nd)
    F0 = ((eta - 1) / (eta + 1)) ** 2
    Fr = np.where(tir, 1.0, F0 + (1 - F0) * (1 - ck) ** 5)
    sky = sky_lookup(TX['sky'], Ta) * opt.get('sky_k', 1.0)
    sil = np.zeros_like(x); silc = np.zeros((x.size, 3), np.float32)
    win = ~tir
    for l in W['stand']:
        hh = l['h']; nL = l['n']
        den = Ta @ nL
        tt = ((l['x'] - x) * nL[0] + hh * nL[1] + (l['z'] - z) * nL[2]) / np.where(np.abs(den) < 1e-4, 1e-4, den)
        tt = np.where(tt > 0, tt, 1e9)
        X = x + Ta[:, 0] * tt; Yh = Ta[:, 1] * tt; Z = z + Ta[:, 2] * tt
        dv = np.stack([X - l['x'], Yh - hh, Z - l['z']], -1)
        rr = np.linalg.norm(dv, axis=-1) / l['R']
        e1 = nz(np.cross(nL, np.array([0, 0, 1.0]))); e2 = np.cross(nL, e1)
        th = np.arctan2(dv @ e2, dv @ e1) - l['rot']
        Re = 1 + 0.05 * np.sin(6 * th) + 0.03 * np.sin(11 * th + 1)
        a = smoothstep(1.0, 0.97, rr / Re) * win
        q = np.abs(((th / (2 * np.pi) * 19) % 1.0) - 0.5) * 2
        vein = np.exp(-((1 - q) * 19 * rr * 0.55) ** 2 / 0.5) * smoothstep(0.04, 0.15, rr)
        back = np.clip((Ta @ MOON_AIR - 0.80) / 0.2, 0, 1)
        c = hexlin('#22331A')[None] * 0.05 + hexlin('#B8D86A')[None] * (0.10 * back * (1 - 0.7 * vein))[:, None]
        if l['kind'] == 'x': c = c + CYAN[None] * (0.9 * vein + 0.04)[:, None] * opt.get('xleaf', 1.0)
        c = c + hexlin('#DDEBFF')[None] * (smoothstep(0.90, 0.99, rr / Re) * (0.25 + 1.2 * back))[:, None]
        # stem above water (vertical-ish line from the surface up to the leaf)
        ts = np.clip(((l['x'] - x) * Ta[:, 0] + (l['z'] - z) * Ta[:, 2]) / np.maximum(Ta[:, 0] ** 2 + Ta[:, 2] ** 2, 1e-6), 0, None)
        hs = Ta[:, 1] * ts
        ds = np.hypot(x + Ta[:, 0] * ts - l['x'], z + Ta[:, 2] * ts - l['z'])
        sa = smoothstep(0.05, 0.03, ds) * (hs < hh) * win * (1 - a)
        a = np.maximum(a, sa)
        new = a > sil
        silc[new] = c[new] * (a[new] > 0.01)[:, None] if False else c[new]
        silc[sa > 0.5] = hexlin('#1A2414')[None] * 0.2 + (CYAN[None] * 0.3 if l['kind'] == 'x' else 0)
        sil = np.maximum(sil, a)
    air = sky * (1 - sil)[:, None] + silc * sil[:, None]
    mirror = AMB_TOP[None] * 0.55 * (0.8 + 0.4 * (gs[:, 0:1] * 4 + 0.5))
    water = air * (1 - Fr)[:, None] + mirror * Fr[:, None]
    # floating leaves (undersides)
    lid, lr, lth, msk = can.near(x, z)
    out = water
    hit = msk > 0.02
    if hit.any():
        j = np.nonzero(hit)[0]
        rr = np.clip(lr[j], 0, 1); th = lth[j]
        lk = np.array([W['float'][i]['kind'] if i >= 0 else 'n' for i in lid[j]])
        nv = 21; q = np.abs(((th / (2 * np.pi) * nv) % 1.0) - 0.5) * 2
        vein = np.exp(-((1 - q) * nv * rr * 0.5) ** 2 / 0.45) * smoothstep(0.03, 0.12, rr) * (1 - 0.5 * rr)
        sub = tsamp(TX['n2'], x[j] * 1.5, z[j] * 1.5, 1.5)
        cell = 0.5 + 0.5 * np.sin(rr * 60 + sub * 2)
        lam = hexlin('#3E5226') * (0.10 + 0.05 * cell)[:, None] * (1 - 0.65 * vein)[:, None]
        lam = lam + hexlin('#5A2A3A')[None] * 0.03 * smoothstep(0.6, 1.0, rr)[:, None]
        lam = lam * (1 - 0.7 * smoothstep(0.08, 0.0, rr))[:, None]
        rim = smoothstep(0.93, 0.99, rr) * (1 - smoothstep(0.99, 1.02, rr))
        lam = lam + (hexlin('#CFE6E0') * 0.10)[None] * rim[:, None] * (0.3 + 1.2 * win[j])[:, None]
        cx = (lk == 'x')[:, None]; cg = (lk == 'g')[:, None]
        lam = lam + CYAN[None] * (vein * 1.4 + 0.06)[:, None] * cx * opt.get('xleaf', 1.0) + GREEN[None] * (vein * 0.5 + 0.02)[:, None] * cg
        a = np.clip(msk[j], 0, 1)[:, None]
        out[j] = out[j] * (1 - a) + lam * a
    return out

# ---------------------------------------------------------------- froxel in-scatter
def froxels(cam, ctx, w=480, nk=24, tmax=48.0, sub=3, seed=0):
    can, LM, TX, opt = ctx['can'], ctx['LM'], ctx['TX'], ctx['opt']
    c2 = Cam.__new__(Cam); c2.__dict__.update(cam.__dict__)
    c2.W = w; c2.H = int(round(w * cam.H / cam.W)); c2.F = cam.F * c2.H / cam.H
    Dl = cam_rays(c2).reshape(-1, 3); n = Dl.shape[0]; o = cam.pos.astype(np.float32)
    edges = (tmax * (np.arange(nk + 1) / nk) ** 1.7).astype(np.float32)
    out = np.zeros((nk + 1, c2.H, c2.W, 3), np.float32)
    cosd = Dl @ LW.astype(np.float32)
    ph = (opt.get('hg_w', 0.35) * HG(cosd, 0.5) + (1 - opt.get('hg_w', 0.35)) / (4 * np.pi)).astype(np.float32)
    rng = np.random.default_rng(seed); jit = rng.random(n).astype(np.float32)
    S = np.zeros((n, 3), np.float32)
    lamps = opt.get('lamps', [])
    for k in range(nk):
        t0, t1 = edges[k], edges[k + 1]; dt = (t1 - t0) / sub
        for j in range(sub):
            tt = t0 + (j + jit) * dt
            X = o[None] + Dl * tt[:, None]; y = X[:, 1]
            inside = ((y > 0) & (y < YS)).astype(np.float32)
            du = np.clip(YS - y, 0, None) / LW[1]
            Tl = np.exp(-SIG_T[None] * du[:, None])
            Qx, Qz = X[:, 0] + LW[0] * du, X[:, 2] + LW[2] * du
            vis = can.vis(Qx, Qz) * spot_gain(Qx, Qz, opt, fog=True)
            cl = tsamp(TX['causL'][0], Qx * 0.7, Qz * 0.7, TX['causL'][1])
            sh = LM.shadow(X, None, rad=1.6, bil=False)
            Tv = np.exp(-SIG_T[None] * tt[:, None])
            L = MOON_E[None] * P_['moon'] * P_['shaft'] * (vis * (0.55 + 0.45 * cl) * sh * ph)[:, None] * Tl
            L = L + (AMB_BOT + (AMB_TOP - AMB_BOT) * np.clip(y / YS, 0, 1)[:, None]) * P_['fog_amb'] * 0.25
            for (lp, lc, li) in lamps:
                dd = X - np.asarray(lp, np.float32)[None]; d2 = (dd * dd).sum(-1)
                L = L + np.asarray(lc)[None] * (li / (4 * np.pi * (d2 + 0.03)))[:, None] * np.exp(-SIG_T[None] * np.sqrt(d2)[:, None]) * opt.get('lamp_fog', 1.0)
            S += Tv * SIG_S[None] * L * (dt * inside)[:, None]
        out[k + 1] = S.reshape(c2.H, c2.W, 3)
    return edges, out

def apply_froxels(T, edges, out):
    H, W = T.shape
    t = np.clip(np.where(np.isfinite(T), T, edges[-1]), 0, edges[-1])
    acc = np.zeros((H, W, 3), np.float32)
    for k in range(len(edges)):
        lo = edges[k - 1] if k > 0 else edges[0] - 1; hi = edges[k + 1] if k + 1 < len(edges) else edges[-1] + 1
        wk = np.where(t <= edges[k], (t - lo) / max(edges[k] - lo, 1e-6), (hi - t) / max(hi - edges[k], 1e-6))
        wk = np.clip(wk, 0, 1)
        if k == 0: wk = np.where(t <= edges[0], 1.0, wk)
        if not (wk > 0).any(): continue
        acc += cv2.resize(out[k], (W, H), interpolation=cv2.INTER_LINEAR) * wk[..., None]
    return acc

# ---------------------------------------------------------------- full render
def make_ctx(W, TX, opt):
    for g in W['segs']: seg_extra(g)
    caps = cap_table(W)
    ctx = dict(W=W, TX=TX, opt=opt, caps=caps, can=Canopy2(W), LM=LightMap(W, caps, res=opt.get('lm_res', 0.025)), AO=ao_map(W, caps),
               SF=seg_frames(W['segs']), FG=face_generic(), labels={})
    return ctx

def render(ctx, cam, fro_w=480, nk=24, verbose=True):
    import time; t0 = time.time()
    W, opt = ctx['W'], ctx['opt']; ctx['cam'] = cam
    tr = trace_v91(W, cam, ctx['caps'])
    if verbose: print('trace %.1fs' % (time.time() - t0), flush=True)
    D, T, K, I, PT = tr['D'], tr['T'], tr['K'], tr['I'], tr['PT']
    H, Wd = T.shape
    o = cam.pos.astype(np.float32)
    Tc = np.where(np.isfinite(T), T, 80.0).astype(np.float32)
    rad = np.zeros((H, Wd, 3), np.float32)
    # floor
    m = K == 1; rows, cols = np.nonzero(m)
    idxmap = -np.ones((H, Wd), np.int32); idxmap[rows, cols] = np.arange(rows.size)
    P = o[None] + D[rows, cols] * Tc[rows, cols, None]
    alb, N, em, ao = shade_floor(P, D[rows, cols], Tc[rows, cols], ctx, idxmap)
    rad[rows, cols] = light(P, N, alb, D[rows, cols], ctx, oid=None, ao=ao) + em
    # segments
    rows, cols = np.nonzero(K == 3)
    if rows.size:
        P = o[None] + D[rows, cols] * Tc[rows, cols, None]; ii = I[rows, cols]
        alb, N, em, ao = shade_segs(P, D[rows, cols], Tc[rows, cols], ii, None, ctx)
        rad[rows, cols] = light(P, N, alb, D[rows, cols], ctx, oid=ii, ao=ao) + em
    # capsules
    rows, cols = np.nonzero(K == 4)
    if rows.size:
        P = o[None] + D[rows, cols] * Tc[rows, cols, None]; ci = I[rows, cols]
        alb, N, em = shade_caps(P, D[rows, cols], Tc[rows, cols], ci, ctx)
        own = ctx['caps']['own'][ci]; oid = np.where(own >= 0, 1000 + own, 5000 - own)
        rad[rows, cols] = light(P, N, alb, D[rows, cols], ctx, oid=oid, ao=None, wrap=0.25) + em
    # ceiling
    rows, cols = np.nonzero(K == 2)
    if rows.size:
        P = o[None] + D[rows, cols] * Tc[rows, cols, None]
        rad[rows, cols] = shade_ceiling(P, D[rows, cols], ctx)
    if verbose: print('shade %.1fs' % (time.time() - t0), flush=True)
    hdr = rad * np.exp(-SIG_T[None, None] * np.minimum(Tc, 200)[..., None])
    edges, fx = froxels(cam, ctx, w=fro_w, nk=nk)
    hdr += apply_froxels(Tc, edges, fx)
    if verbose: print('fog %.1fs' % (time.time() - t0), flush=True)
    tr['Tc'] = Tc; tr['fro'] = (edges, fx)
    return hdr, tr

# ---------------------------------------------------------------- v9.1: fusiform lotus segments (SDF ray-march) with node waist + next-segment stub
def PROF(x, Lx):
    """fusiform 藕 profile: narrow neck at the node, full belly, slightly narrower at the cut"""
    return 0.44 + 0.56 * np.clip(np.sin(np.pi * np.clip(x / Lx, 0, 1)), 0, 1) ** 0.72

def seg_extra(g, rng=None):
    """attach the stub of the next segment beyond the node (dipping into the mud)"""
    if 'u2' in g: return g
    rng = rng or np.random.default_rng(g['seed'])
    side = nz(np.cross(g['u'], Y_)); b = math.radians(rng.uniform(4, 9)); gam = rng.normal(0, 0.22)
    u2 = nz(-g['u'] * math.cos(b) - Y_ * math.sin(b) + side * gam)
    g['u2'] = u2; g['L2'] = g['L'] * rng.uniform(0.75, 0.95); g['r2'] = g['r'] * rng.uniform(0.86, 0.96)
    g['Lf'] = g['L'] / 0.84
    g['rf'] = g['r'] * float(PROF(np.array([g['L'] + 0.05 * g['r']]), g['Lf'])[0])
    return g

def lotus_sdf(P, g, parts=False):
    A, u, r, L, Lf = g['A'], g['u'], g['r'], g['L'], g['Lf']
    d0 = P - A[None]
    s = d0 @ u; q = d0 - s[:, None] * u[None]; rho = np.sqrt((q * q).sum(-1))
    prof = PROF
    R = r * prof(s + 0.05 * r, Lf)
    db = (rho - R) * 0.8
    dface = s - L
    db = np.maximum(db, dface); db = np.maximum(db, -s)
    dk_ = P - g['K'][None]; sk = dk_ @ u
    dk = (np.sqrt((sk / 0.56) ** 2 + ((dk_ * dk_).sum(-1) - sk * sk)) - g['rk']) * 0.56
    u2 = g['u2']; s2 = d0 @ u2; q2 = d0 - s2[:, None] * u2[None]; rho2 = np.sqrt((q2 * q2).sum(-1))
    R2 = g['r2'] * prof(s2 + 0.05 * r, g['L2'] / 0.9)
    ds = np.maximum(np.maximum((rho2 - R2) * 0.8, -s2), s2 - g['L2'])
    d = np.minimum(np.minimum(db, dk), ds)
    if not parts: return d
    part = np.zeros(P.shape[0], np.int8)
    part[(db <= dk) & (db <= ds) & (np.abs(db - dface) < 1e-6)] = 1
    part[(dk < db) & (dk <= ds)] = 3
    part[(ds < db) & (ds < dk)] = 4
    return d, part, s

def lotus_bounds(g):
    pts = np.array([g['A'] - g['u'] * g['rk'] * 0.9, g['C'], g['A'] + g['u2'] * g['L2']])
    R = max(g['r'], g['r2']) * 1.02 + 0.02
    return pts.min(0) - R, pts.max(0) + R

def isect_lotus(o, D, g, steps=60):
    lo, hi = lotus_bounds(g)
    inv = 1.0 / np.where(np.abs(D) < 1e-9, 1e-9, D)
    t0 = (lo[None] - o[None]) * inv; t1 = (hi[None] - o[None]) * inv
    tn = np.maximum(np.minimum(t0, t1).max(1), 0.0); tf = np.maximum(t0, t1).min(1)
    t = np.full(D.shape[0], np.inf, np.float32)
    act = np.nonzero(tf > tn)[0]
    if act.size == 0: return t
    tt = tn[act].copy(); Da = D[act]; done = np.zeros(act.size, bool); hit = np.zeros(act.size, bool)
    for it in range(steps):
        idx = np.nonzero(~done)[0]
        if idx.size == 0: break
        P = o[None] + Da[idx] * tt[idx, None]
        d = lotus_sdf(P, g)
        h = d < 0.0012
        hit[idx[h]] = True; done[idx[h]] = True
        tt[idx[~h]] += np.maximum(d[~h], 0.0015)
        out = tt > tf[act]
        done |= out
    t[act[hit]] = tt[hit]
    return t

def lotus_normal(P, g, e=0.003):
    ex = np.array([e, 0, 0]); ey = np.array([0, e, 0]); ez = np.array([0, 0, e])
    n = np.stack([lotus_sdf(P + ex, g) - lotus_sdf(P - ex, g), lotus_sdf(P + ey, g) - lotus_sdf(P - ey, g),
                  lotus_sdf(P + ez, g) - lotus_sdf(P - ez, g)], -1)
    return nz(n)

def trace_v91(W, cam, caps, tmax=60.0):
    Hh, Ww = cam.H, cam.W
    D = cam_rays(cam); o = cam.pos.astype(np.float64)
    dy = D[..., 1]
    tf = np.where(dy < -1e-6, -o[1] / np.minimum(dy, -1e-6), np.inf).astype(np.float32)
    tc = np.where(dy > 1e-6, (YS - o[1]) / np.maximum(dy, 1e-6), np.inf).astype(np.float32)
    T = np.minimum(tf, tc); K = np.where(tf < tc, 1, 2).astype(np.int8)
    I = -np.ones((Hh, Ww), np.int32); PT = np.zeros((Hh, Ww), np.int8)
    for i, g in enumerate(W['segs']):
        seg_extra(g)
        if np.linalg.norm(g['C'] - o) > tmax: continue
        lo, hi = lotus_bounds(g)
        bb = proj_bbox(cam, lo, hi, Ww, Hh)
        if bb is None: continue
        x0, x1, y0, y1 = bb
        Ds = D[y0:y1, x0:x1].reshape(-1, 3).astype(np.float64)
        t = isect_lotus(o, Ds, g).reshape(y1 - y0, x1 - x0)
        sub = T[y0:y1, x0:x1]; m = t < sub
        if m.any():
            sub[m] = t[m]; K[y0:y1, x0:x1][m] = 3; I[y0:y1, x0:x1][m] = i
    for j in range(len(caps['R'])):
        pa, pb, r = caps['PA'][j], caps['PB'][j], caps['R'][j]
        if min(pa[1], pb[1]) > YS or np.linalg.norm(pa - o) > tmax: continue
        bb = proj_bbox(cam, np.minimum(pa, pb) - r, np.maximum(pa, pb) + r, Ww, Hh, pad=2)
        if bb is None: continue
        x0, x1, y0, y1 = bb
        t = isect_capsule(o, D[y0:y1, x0:x1].reshape(-1, 3).astype(np.float64), pa, pb, r).reshape(y1 - y0, x1 - x0)
        sub = T[y0:y1, x0:x1]; m = t < sub
        if m.any():
            sub[m] = t[m]; K[y0:y1, x0:x1][m] = 4; I[y0:y1, x0:x1][m] = j
    return dict(D=D, T=T, K=K, I=I, PT=PT)
