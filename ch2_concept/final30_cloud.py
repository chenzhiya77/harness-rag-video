#!/usr/bin/env python3
"""
第 30 轮（续 16）· 云海 ① 出云俯冲 30.0–35.3 s 的 Python 标准答案。
F6b / F6c（frames8.py）的画法，逐项改成任意镜头、任意时刻都成立、GPU 能逐像素照做的写法（镜头、鸟照预演 scene.json）：
  - 地面：bendpond 的地形（1 u）、潭的距离场（0.5 u）、潭心权重、朝 L_KEY 的软阴影烘成网格（bake），按世界坐标双线性取；
    光线照 frames6.march 走，着色照 frames6.render_world（沙、湿岸、风纹、山脊亮边、光柱落点、水、云底的倒影、水上的亮光、雾）
  - 叶子：scene.json 的 967 片（和预演、正俯视那段同一份），每个像素 4 × 4 个子样本和水面上的圆比（缺口、内圈、边）
  - 塘里的光（frames8.add_pond_life8）：露珠、实体的光、关系线（scene.json 的 28 条）、粉苞、萤火、潭的光晕；
    30.6–32.6 s 从「一团光」（F6b）过渡到「星图」（F6c），关系线 31.4–33.0 s 淡入（预演的时间）
  - 营火、脚印、光柱体积（frames7.beam_volume7，每个像素的抖动换成整数哈希），斜光（god_rays，30.4–31.2 s 淡掉）
  - 残云的光圈（frames8 的 cloud_iris8，R0 0.72）分两层，按镜头沿视线走过的距离从灭点往外放大：30.2 s 正好是 F6b 的
  - 翠鸟：final30_chars 的 3D 鸟（预演的位置、朝向、翅膀，F6b 的光），身后的光晕照 bird_paste；
    光尾 = 鸟尾巴走过的路投到画面上，按 F6b（白的笔触 + 青金两条光 + 字）画，32.6–33.4 s 换成 F6c 的两条光
  - 收尾 core.finish(bloom(hdr, 0.8))（F6b / F6c 的：#07061A / #0A1418、暗角 0.3）
  - 续 19（第 ④ 步）：cut_cover —— 藏刀的那团云。云井那边（final30_well，mode 0）它跟着往下甩从画面底下涌上来、29.96 s 盖满；
    这边（mode 1）30.03–30.11 s 从灭点撕开（预演的 cut 曲线），两边画的是同一团光、里面没有纹理，换镜头在全盖住的时候
python final30_cloud.py bake                       # 烘地形 -> out30/cloud/bake.npz（约 2 分钟）
python final30_cloud.py ref 30.2 [--ss 0.5] [--sub 1]   -> out30/cloud/c_30.200.png（+ _nograin）
python final30_cloud.py stage 30.2 world [--ss 0.5]     -> 这一段为止的 hdr（npy）
python final30_cloud.py export                     # -> harness-rag-opening/public/ch2final/cloud/
"""
import os, sys, math, json, time, re
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
_cwd = os.getcwd()
import frames8 as F8                                  # (chdirs to ch2_concept)
os.chdir(_cwd)
import frames7 as F7
import frames6 as F6
import frames2 as F2
import bendpond as BP
from core import hexlin, smoothstep, bloom, finish, save
from clouds import fbm_tile
import final30_chars as FC

R = os.path.abspath(os.path.join(HERE, '..'))
PUB = os.path.join(R, 'harness-rag-opening', 'public')
SCN = json.load(open(os.path.join(PUB, 'ch2previz', 'scene.json'), encoding='utf-8'))
OUTD = os.path.join(HERE, 'out30', 'cloud')
U_ = 0.39
T0, T1 = 30.0, 35.3
TC = float(SCN['keys']['TC'])                         # 30.0: the cut (camera rows before it belong to the cloud well)
T_S = 32.6                                            # the bird leaves the shoulder
MB_N, SHUTTER = 8, 1.0 / 60                           # sub-frames at t + (2k - 7) / 1920
f32 = np.float32

_CB, _CC = F7.cams7(1.0)
F8.install((_CB, _CC)); F7.foot_path = F8.foot_path8
HCv = np.asarray(F7.HC, np.float64)                   # where the beam leaves the cloud base (u)
DBEAM, A_G, _ = F7.beam_geo7(HCv, F6.T_W)             # beam axis (down), length cloud base -> water
L_KEY = np.asarray(F6.L_KEY, np.float64)
CEIL = float(F7.CEIL)                                 # 925 u: F6.CEIL_Y for the water's reflection
S_CL = F6.S_CL
RB_TOP, RB_BOT = F7.RB_TOP, F7.RB_BOT
HMAX = F6.HMAX

# ======================================================================== the bake (world grid, u)
BK = dict(x0=-780.0, z0=-800.0, x1=880.0, z1=360.0)
BK_D = 0.5                                            # pond distance (the shore)
BK_H = 1.0                                            # height, belly weight, shadow
SH_BOX = (-760.0, -520.0, 760.0, 340.0)               # shadow only where the frames can see (x0, z0, x1, z1)
_BAKE = None
def bake_path(): return os.path.join(OUTD, 'bake.npz')
def bilc(T, gx, gz):
    """clamp-to-edge bilinear, node (i, j) at (gx, gz) = (i, j); T[z, x]; float32 like the GPU (texelFetch x 4)"""
    nz_, nx_ = T.shape[:2]
    gx = np.clip(gx, f32(0), f32(nx_ - 1)); gz = np.clip(gz, f32(0), f32(nz_ - 1))
    x0 = np.floor(gx); z0 = np.floor(gz); fx = gx - x0; fz = gz - z0
    ix = x0.astype(np.int32); iz = z0.astype(np.int32)
    ix1 = np.minimum(ix + 1, nx_ - 1); iz1 = np.minimum(iz + 1, nz_ - 1)
    a, b, c, d = T[iz, ix], T[iz, ix1], T[iz1, ix], T[iz1, ix1]
    if T.ndim == 3: fx, fz = fx[..., None], fz[..., None]
    return (a * (f32(1) - fx) + b * fx) * (f32(1) - fz) + (c * (f32(1) - fx) + d * fx) * fz
def bilw(T, u, v):
    """wrap bilinear, texel centres at integers (remap_wrap's convention); T[v, u]"""
    N0, N1 = T.shape[:2]
    x0 = np.floor(u); y0 = np.floor(v); fx = u - x0; fy = v - y0
    ix = x0.astype(np.int64) % N1; iy = y0.astype(np.int64) % N0; ix1 = (ix + 1) % N1; iy1 = (iy + 1) % N0
    a, b, c, d = T[iy, ix], T[iy, ix1], T[iy1, ix], T[iy1, ix1]
    return (a * (f32(1) - fx) + b * fx) * (f32(1) - fy) + (c * (f32(1) - fx) + d * fx) * fy

def bake(verbose=True):
    """H (terrain), BW (belly weight), SH (soft shadow toward L_KEY) on the 1 u grid; D (pond distance, jitter on) on the 0.5 u grid"""
    os.makedirs(OUTD, exist_ok=True); t0 = time.time()
    nxh = int(round((BK['x1'] - BK['x0']) / BK_H)) + 1; nzh = int(round((BK['z1'] - BK['z0']) / BK_H)) + 1
    nxd = int(round((BK['x1'] - BK['x0']) / BK_D)) + 1; nzd = int(round((BK['z1'] - BK['z0']) / BK_D)) + 1
    Hh = np.zeros((nzh, nxh), np.float32); BW = np.zeros((nzh, nxh), np.float32)
    xs = BK['x0'] + np.arange(nxh) * BK_H
    for j0 in range(0, nzh, 256):
        zz = BK['z0'] + np.arange(j0, min(nzh, j0 + 256)) * BK_H
        Z, X = np.meshgrid(zz, xs, indexing='ij')
        Hh[j0:j0 + len(zz)] = BP.terrain(X, Z).astype(np.float32)
        BW[j0:j0 + len(zz)] = BP.belly_w(X, Z).astype(np.float32)
    if verbose: print('  H, BW %d x %d  %.1fs' % (nxh, nzh, time.time() - t0), flush=True)
    D = np.zeros((nzd, nxd), np.float32); xs = BK['x0'] + np.arange(nxd) * BK_D
    for j0 in range(0, nzd, 256):
        zz = BK['z0'] + np.arange(j0, min(nzd, j0 + 256)) * BK_D
        Z, X = np.meshgrid(zz, xs, indexing='ij')
        D[j0:j0 + len(zz)] = BP.pond_sd(X, Z).astype(np.float32)
    if verbose: print('  D %d x %d  %.1fs' % (nxd, nzd, time.time() - t0), flush=True)
    # soft shadow (frames6.shadow on the baked height): every land node inside SH_BOX
    SH = np.ones((nzh, nxh), np.float32)
    i0, i1 = int((SH_BOX[0] - BK['x0']) / BK_H), int((SH_BOX[2] - BK['x0']) / BK_H) + 1
    j0, j1 = int((SH_BOX[1] - BK['z0']) / BK_H), int((SH_BOX[3] - BK['z0']) / BK_H) + 1
    Z, X = np.meshgrid(BK['z0'] + np.arange(j0, j1) * BK_H, BK['x0'] + np.arange(i0, i1) * BK_H, indexing='ij')
    hb = Hh[j0:j1, i0:i1]; land = hb >= 0
    P = np.stack([X[land], np.maximum(hb[land], 0) + 0.25, Z[land]], 1).astype(np.float32)
    res = shadow_baked(P, Hh)
    S2 = np.ones(hb.shape, np.float32); S2[land] = res; SH[j0:j1, i0:i1] = S2
    if verbose: print('  SH %d land nodes  %.1fs' % (int(land.sum()), time.time() - t0), flush=True)
    np.savez(bake_path(), H=Hh, BW=BW, SH=SH, D=D)
    return dict(H=Hh, BW=BW, SH=SH, D=D)
def surf_b(Hh, x, z):
    return np.maximum(bilc(Hh, (x - f32(BK['x0'])) / f32(BK_H), (z - f32(BK['z0'])) / f32(BK_H)), f32(0))
def shadow_baked(P, Hh, k=10.0, tmax=520.0, iters=110):
    L = L_KEY.astype(np.float32); n = P.shape[0]
    res = np.ones(n, np.float32); t = np.full(n, 1.5, np.float32); alive = np.ones(n, bool)
    for it in range(iters):
        idx = np.nonzero(alive)[0]
        if idx.size == 0: break
        ti = t[idx]; p = P[idx] + L[None] * ti[:, None]
        g = p[:, 1] - surf_b(Hh, p[:, 0], p[:, 2])
        res[idx] = np.minimum(res[idx], np.clip(f32(k) * g / ti, 0, 1))
        t[idx] = ti + np.maximum(g * f32(0.6), f32(0.6) + ti * f32(0.02))
        stop = (res[idx] < 0.01) | (p[:, 1] > HMAX) | (t[idx] > tmax)
        alive[idx[stop]] = False
    return res
def baked():
    global _BAKE
    if _BAKE is None:
        if not os.path.exists(bake_path()): _BAKE = bake()
        else:
            z = np.load(bake_path()); _BAKE = {k: z[k] for k in ('H', 'BW', 'SH', 'D')}
        _BAKE['HBS'] = np.stack([_BAKE['H'], _BAKE['BW'], _BAKE['SH']], -1).astype(np.float32)
    return _BAKE
def gH(x, z):  # H, BW, SH at world (x, z)
    return bilc(baked()['HBS'], (x - f32(BK['x0'])) / f32(BK_H), (z - f32(BK['z0'])) / f32(BK_H))
def gD(x, z):
    return bilc(baked()['D'], (x - f32(BK['x0'])) / f32(BK_D), (z - f32(BK['z0'])) / f32(BK_D))

# ======================================================================== tiles (fbm), lumps, tables
TILES = {   # name: (N, beta, seed, kmin) -- frames6._tex / frames7 / frames8 / frames2's own
    'al1': (128, 4.0, 21, 1), 'al2': (128, 4.0, 22, 1), 'al3': (128, 4.5, 26, 1), 'mn': (128, 3.4, 31, 1),
    'rw': (256, 3.4, 77, 2), 'wrip': (256, 3.0, 41, 4), 'lf1': (256, 3.4, 51, 2), 'lf2': (256, 3.2, 52, 3), 'wgl': (256, 2.8, 43, 6),
    'e1': (256, 2.4, 35, 4), 'e2': (256, 2.0, 36, 8), 'e3': (256, 3.0, 31, 2),
    'beam': (256, 2.6, 61, 2), 'brk': (256, 2.0, 77, 2), 'trail': (256, 2.2, 93, 4),
    'ir_big': (256, 3.2, 16, 1), 'ir_mid': (256, 2.6, 17, 1), 'ir_fin': (256, 2.2, 18, 3), 'ir_nr': (256, 3.4, 26, 1),
}
_T = {}
def tile(name):
    if name not in _T: N, b, s, km = TILES[name]; _T[name] = fbm_tile(N, b, s, kmin=km)
    return _T[name]
def tl(name, x, z, period):
    N = TILES[name][0]; return bilw(tile(name), x / f32(period) * f32(N), z / f32(period) * f32(N))
_L = {}
def lumps():
    if 'm' not in _L:
        mips, texel = F2.make_lumps()
        big = fbm_tile(512, 3.6, 71, kmin=1.5)
        _L['m'] = [m.astype(np.float32) for m in mips]; _L['texel'] = float(texel)
        _L['b'] = [big] + [F2.wrap_blur(big, 2.0 ** k).astype(np.float32) for k in range(1, 6)]
    return _L
def mip_s(mips, u, v, lod):
    n = len(mips); lod = np.clip(lod, f32(0), f32(n - 1.001)); l0 = np.floor(lod); f = lod - l0; l0 = l0.astype(np.int32)
    out = np.zeros(u.shape, np.float32)
    for k in range(n - 1):
        m = l0 == k
        if m.any(): out[m] = (f32(1) - f[m]) * bilw(mips[k], u[m], v[m]) + f[m] * bilw(mips[k + 1], u[m], v[m])
    return out
def _hole_ph():
    rng = np.random.default_rng(8); return [(k, a, rng.uniform(0, 6.28)) for k, a in ((2, 0.12), (3, 0.10), (5, 0.07), (7, 0.05), (11, 0.04), (17, 0.03), (29, 0.02), (47, 0.012))]
HOLE_PH = _hole_ph(); HOLE_R0 = RB_TOP / S_CL * 1.3
def _ray_tables():
    rng = np.random.default_rng(3); out = []
    for res, w in ((0.45, 0.55), (1.3, 0.30), (3.5, 0.15)):
        N = int(round(360 / res)); v = rng.random(N + 3).astype(np.float32)
        v = np.convolve(np.r_[v[-2:], v, v[:2]], [0.25, 0.5, 0.25], 'same')[2:-2].astype(np.float32)
        out.append((res, w, N, v))
    return out
RAY_T = _ray_tables()

# ======================================================================== cameras, the bird (previz rows)
def q_basis(q):
    x, y, z, w = q
    m = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    return m[:, 0], m[:, 1], -m[:, 2]
def slerp(q0, q1, a):
    d = float(np.dot(q0, q1))
    if d < 0: q1 = -q1; d = -d
    if d > 0.9995: q = q0 + a * (q1 - q0); return q / np.linalg.norm(q)
    th = math.acos(d); return (math.sin((1 - a) * th) * q0 + math.sin(a * th) * q1) / math.sin(th)
I_TC = int(round((TC - SCN['t0']) * SCN['fps_samples']))
def _row(t):
    f = (max(t, TC) - SCN['t0']) * SCN['fps_samples']; i0 = int(math.floor(f)); w = f - i0
    i0 = max(i0, I_TC); n = len(SCN['cam']); i1 = min(i0 + 1, n - 1)
    return i0, i1, w
class Cam:
    """core.Cam with an explicit basis (float64), F from the previz's vfov"""
    def __init__(s, pos, r, u, f, vfov, W, H):
        s.pos = np.asarray(pos, np.float64); s.r, s.u, s.f = (np.asarray(v, np.float64) / np.linalg.norm(v) for v in (r, u, f))
        s.W, s.H = W, H; s.F = (H / 2) / math.tan(math.radians(vfov) / 2); s.vfov = vfov
    def project(s, P):
        d = np.asarray(P, np.float64) - s.pos; z = d @ s.f
        zz = np.where(np.abs(z) < 1e-6, 1e-6, z)
        return s.W / 2 + s.F * (d @ s.r) / zz, s.H / 2 - s.F * (d @ s.u) / zz, z
    def ray(s, sx, sy):
        dx = (np.asarray(sx, np.float64) - s.W / 2) / s.F; dy = -(np.asarray(sy, np.float64) - s.H / 2) / s.F
        d = s.f + dx[..., None] * s.r + dy[..., None] * s.u
        return d / np.linalg.norm(d, axis=-1, keepdims=True)
def cam_at(t, W=1920, H=1080):
    i0, i1, w = _row(t); r0, r1 = np.array(SCN['cam'][i0], float), np.array(SCN['cam'][i1], float)
    pos = r0[:3] * (1 - w) + r1[:3] * w; q = slerp(r0[3:7], r1[3:7], w)
    r, u, f = q_basis(q)
    return Cam(pos, r, u, f, r0[7], W, H)
def bird_at(t):
    """(P, forward, dorsal, spread, scale) from the previz rows (after the cut)"""
    i0, i1, w = _row(t); b0, b1 = np.array(SCN['bird'][i0], float), np.array(SCN['bird'][i1], float)
    b = b0 * (1 - w) + b1 * w
    fw = b[3:6] / np.linalg.norm(b[3:6]); up = b[6:9] / np.linalg.norm(b[6:9])
    return b[:3], fw, up, float(b[9]), float(b[10])
V_RIDE = (np.array(SCN['bird'][I_TC + 1][:3]) - np.array(SCN['bird'][I_TC][:3])) * SCN['fps_samples']
LT_TAIL = 0.40 * 3.1 / 0.945                           # the painter's tail: 0.40 S behind the centre, S = 3.1 u / 0.945
def tail_at(t):
    if t < TC:
        P, fw, _, _, _ = bird_at(TC); return P - fw * LT_TAIL + V_RIDE * (t - TC)
    P, fw, _, _, _ = bird_at(t); return P - fw * LT_TAIL
def cam_travel(t):
    """distance (u) the camera has gone along the 30.2 s view axis since 30.2 s (negative before)"""
    c0 = cam_at(30.2); c = cam_at(t); return float((c.pos - c0.pos) @ c0.f)

# ======================================================================== the beats (LOD, fades)
def sstep(a, b, x): return float(smoothstep(a, b, x))
def lod_star(t): return sstep(30.6, 32.6, t)           # F6b's single glow -> F6c's star map (previz: entities brighten)
def lod_graph(t): return sstep(31.4, 33.0, t)          # previz: relation lines fade in
def rays_amp(t): return 1.0 - sstep(30.4, 31.2, t)     # F6b's god rays fade (F6c has none)
def trail_c(t): return sstep(T_S, 33.4, t)              # F6b's trail -> F6c's streak
IR_Z0 = (110.0, 75.0)                                   # the iris layers' distance ahead along the view at 30.2 s (u): far body, near corner wisps
def iris_zoom(t):
    s = cam_travel(t); return tuple(z0 / max(z0 - s, 1e-3) for z0 in IR_Z0)
IRIS_END = 30.85                                        # both layers are out of the frame by then
# r30 续 17 (step ②): 33.4–35.3 s F6c's look eases toward F7's (the top-down stretch at 36.0 s), 35.3–36.0 s the crossfade
EASE_T = (33.4, 35.3); XF_T = (35.3, 36.0)
EASE = dict(spot=6.7 / 24.0, mist=1.0, sheen=1.0, beam=0.7, aura=1.0, graph=0.75, bg=1.0, water=(0.0018, 0.0090, 0.0095))
def xf_w(t): return sstep(*XF_T, t)                      # the top-down stretch's weight in the crossfade
def ease(t): return sstep(*EASE_T, t)
def spot_scale(t): return lerp(1.0, EASE['spot'], ease(t))
def lerp(a, b, s): return a + (b - a) * s

# ======================================================================== leaves, entities, relations, fireflies, footprints (fixed data)
LV = SCN['leaves']
LX = np.array(LV['x'], np.float64); LZ = np.array(LV['z'], np.float64); LR = np.array(LV['r'], np.float64)
ENT = np.array(LV['ent'], bool); BUD = np.array(LV['bud'], bool); DT = np.array(LV['dT'], np.float64)
NLEAF = len(LX)
def _leaf_consts():
    h = {k: F6.hash01(LX, LZ, k) for k in (1, 2, 3, 5, 6, 7, 8, 9, 11, 12)}
    qLv, _, _ = F7.beam_geo7(HCv, F6.T_W)[2](np.stack([LX, np.zeros_like(LX), LZ], 1))
    lum = 0.55 + 0.45 * np.random.default_rng(12).random(NLEAF)      # frames8 draws it per visible leaf; here per leaf
    return h, qLv, lum
LH, LQ, LLUM = _leaf_consts()
def leaf_lit(t):
    """frames8's litL = smoothstep(1.15, 0.55, q) at the leaf; the spot shrinks toward F7's pool in 33.4–35.3 s"""
    return smoothstep(1.15, 0.55, LQ / spot_scale(t))
LLIT = leaf_lit(T0)
EDGES = [tuple(e) for e in SCN['edges']]
HOP_A = [0.60, 0.34, 0.20, 0.11, 0.06, 0.035]
def _fireflies(star):
    rng = np.random.default_rng(31); nf = 110 if star else 200
    lf = rng.uniform(-115.0, 115.0, nf); hN, hF = BP.half_widths(lf, False)
    off = rng.normal(0, 1, nf) * 0.55 * np.where(rng.random(nf) < 0.5, hN, hF)
    fx, fz = BP.at(lf, off); fy = rng.uniform(1.0, 9.0, nf) + np.maximum(F6.surf(fx, fz), 0)
    a = rng.uniform(0.15, 1.0, nf) ** 2 * (0.35 if star else 0.22)
    return np.stack([fx, fy, fz], 1), a
FF = {s: _fireflies(s) for s in (False, True)}
def _footprints():
    Q = F7.foot_path(); seg = np.hypot(*np.diff(Q, axis=0).T); s = np.concatenate([[0], np.cumsum(seg)])
    step = 0.85 / U_; ss = np.arange(0.8, s[-1], step)
    x = np.interp(ss, s, Q[:, 0]); z = np.interp(ss, s, Q[:, 1])
    tx = np.gradient(x); tz = np.gradient(z); tl_ = np.hypot(tx, tz) + 1e-6
    side = np.where(np.arange(len(ss)) % 2 == 0, 1.0, -1.0) * 0.16 / U_
    fx_ = x - tz / tl_ * side; fz_ = z + tx / tl_ * side; fy_ = F6.surf(fx_, fz_) + 0.05
    return np.stack([fx_, fy_, fz_], 1)
FOOT = _footprints()
FIRE = np.array(SCN['fire'], np.float64)
def _sparks():
    rng = np.random.default_rng(9); return [(rng.normal(0, 1), rng.uniform(0.5, 4.0), rng.uniform(0.1, 0.4)) for _ in range(8)]
FIRE_SP = _sparks()

# ======================================================================== small 2D helpers (cv2-exact on both sides)
def gblur(img, sig):
    return cv2.GaussianBlur(img, (0, 0), sig) if sig > 0 else img
def splat(H, W, x, y, wt):
    from core import splat as _sp
    if len(x) == 0: return np.zeros((H, W, 3 if np.ndim(wt) > 1 else 1), np.float32)
    return _sp(H, W, np.asarray(x, np.float32), np.asarray(y, np.float32), np.asarray(wt, np.float32))
def add_gauss(img, cx, cy, sig, col, amp=1.0):
    H, W = img.shape[:2]; r = int(sig * 4 + 2)
    x0, x1 = max(0, int(cx - r)), min(W, int(cx + r + 1)); y0, y1 = max(0, int(cy - r)), min(H, int(cy + r + 1))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    g = np.exp(-((xx + f32(0.5) - f32(cx)) ** 2 + (yy + f32(0.5) - f32(cy)) ** 2) / f32(2 * sig * sig)) * f32(amp)
    img[y0:y1, x0:x1] += g[..., None] * np.asarray(col, np.float32)
def u32hash(i):
    x = np.asarray(i, np.int64).astype(np.uint32)
    with np.errstate(over='ignore'):
        x ^= x >> np.uint32(16); x = (x * np.uint32(0x7feb352d)).astype(np.uint32); x ^= x >> np.uint32(15)
        x = (x * np.uint32(0x846ca68b)).astype(np.uint32); x ^= x >> np.uint32(16)
    return (x >> np.uint32(8)).astype(np.float32) / f32(16777216.0)

# ======================================================================== 1. the world (frames6.render_world)
SAND = hexlin('#D6C3A2').astype(np.float32)
def C(h): return hexlin(h).astype(np.float32)
def fog_col(dy):
    lo = C('#2E3866') * f32(0.20); hz = C('#7F8EC8') * f32(0.17)
    s = smoothstep(f32(-0.30), f32(0.0), dy)[..., None]
    return lo * (f32(1) - s) + hz * s
def beam_q(P):
    rel = P - HCv.astype(np.float32); a = rel @ DBEAM.astype(np.float32)
    perp = rel - a[..., None] * DBEAM.astype(np.float32); rho = np.sqrt((perp * perp).sum(-1))
    Rb = f32(RB_TOP) + f32(RB_BOT - RB_TOP) * np.clip(a / f32(A_G), f32(0), f32(1.2))
    return rho / Rb, a, perp
def rays_of(cam, xs, ys):
    """normalised ray directions (float32) for pixel coordinates xs, ys (pixel centres = x + 0.5)"""
    F = f32(cam.F); W, H = cam.W, cam.H
    dx = (xs - f32(W / 2)) / F; dy = -(ys - f32(H / 2)) / F
    f, r, u = (v.astype(np.float32) for v in (cam.f, cam.r, cam.u))
    d = f + dx[..., None] * r + dy[..., None] * u
    return d / np.sqrt((d * d).sum(-1, keepdims=True))
def march(o, D, tmax=14000.0, iters=300):
    n = D.shape[0]; dy = D[:, 1]; sl = np.sqrt(D[:, 0] * D[:, 0] + D[:, 2] * D[:, 2])
    t = np.where(o[1] > HMAX, (o[1] - f32(HMAX)) / np.maximum(-dy, f32(1e-6)), f32(0)).astype(np.float32)
    alive = (dy < 0.03) & (t < tmax); hit = np.zeros(n, bool)
    den = np.maximum(-dy, f32(0)) + f32(0.80) * sl
    ytop = f32(max(float(o[1]), HMAX) + 50)
    for it in range(iters):
        idx = np.nonzero(alive)[0]
        if idx.size == 0: break
        ti = t[idx]; p = o + D[idx] * ti[:, None]
        g = p[:, 1] - surf_b(baked()['H'], p[:, 0], p[:, 2])
        tol = f32(0.03) + ti * f32(0.0006); done = g < tol
        hit[idx[done]] = True
        step = np.maximum(g * f32(0.85) / den[idx], f32(0.04) + ti * f32(0.0015))
        t[idx] = np.where(done, ti + np.minimum(g, f32(0)) / np.maximum(den[idx], f32(1e-3)), ti + step)
        out = (t[idx] > tmax) | (p[:, 1] > ytop)
        alive[idx[done | out]] = False
    return t, hit

def cloud_view(Xc, Zc, tc, dy, F):
    """frames6.cloud_view for the water's reflection (up = water): the cloud base seen from below at (Xc, Zc) on y = CEIL"""
    L = lumps(); texel = f32(L['texel'])
    X, Z = Xc / f32(S_CL), Zc / f32(S_CL)
    fpc = tc / f32(F) / np.maximum(np.abs(dy), f32(0.05)) ** f32(0.75) / f32(S_CL)
    # ceil_shade
    lod = np.log2(np.maximum(fpc / texel, f32(1))) + f32(1)
    u, v = X / texel, Z / texel
    b = mip_s(L['m'], u, v, lod)
    e = np.maximum(fpc / texel, f32(1)) * f32(1.5)
    bx = mip_s(L['m'], u + e, v, lod) - mip_s(L['m'], u - e, v, lod)
    bz = mip_s(L['m'], u, v + e, lod) - mip_s(L['m'], u, v - e, lod)
    gx, gz = bx / (f32(2) * e * texel), bz / (f32(2) * e * texel)
    bt = f32(120.0 / 512); lodb = np.log2(np.maximum(fpc / bt, f32(1)))
    g = mip_s(L['b'], X / bt, Z / bt, lodb)
    thick = f32(0.30) * np.clip(b, 0, 1.3) + f32(0.65) * smoothstep(f32(-1.6), f32(1.8), g) + f32(0.08)
    trans = np.exp(f32(-2.4) * thick)
    side = np.clip(f32(0.6) + f32(0.8) * (-gx * f32(0.8) + gz * f32(0.5)), 0.2, 1.5)
    tq = (trans / f32(0.55))[..., None]
    col = C('#11162E') * f32(0.5) + C('#3D4A7E') * np.clip(tq, 0, 1) * f32(0.30) + C('#A3B2E4') * np.clip(tq, 0, 1.6) ** f32(2.2) * f32(0.55)
    col = col * side[..., None]
    # the hole the beam punched (frames7: hole_radius r0 = RB_TOP / S_CL * 1.3)
    hx_, hz_ = X - f32(HCv[0] / S_CL), Z - f32(HCv[2] / S_CL)
    rr = np.sqrt(hx_ * hx_ + hz_ * hz_); th = np.arctan2(hz_, hx_)
    rh = np.ones_like(th)
    for k, a, ph in HOLE_PH: rh = rh + f32(a) * np.sin(f32(k) * th + f32(ph))
    rh = rh * f32(HOLE_R0)
    rim = (rr >= rh).astype(np.float32)
    rimg = np.exp(-np.maximum(rr - rh, 0) / f32(3.5)) * rim
    col = col + C('#DCE6FF') * f32(1.6) * (rimg ** 2)[..., None] + C('#9AAAE0') * (f32(0.30) * np.exp(-np.maximum(rr - rh, 0) / f32(12)) * rim)[..., None]
    farside = np.clip(-hz_ / np.maximum(rr, f32(1e-3)), -1, 1)
    edgen = bilw(tile('e1'), X * f32(1.6), Z * f32(1.6)); edgen2 = bilw(tile('e2'), X * f32(3.0), Z * f32(3.0))
    sd = rh - rr + f32(1.4) * np.tanh(edgen) + f32(0.5) * np.tanh(edgen2)
    eb = smoothstep(f32(-0.8), f32(1.2), sd)
    wbw = f32(1.6) + f32(8.5) * smoothstep(f32(-0.3), f32(0.9), farside)
    wband = np.exp(-np.maximum(sd, 0) / wbw) * smoothstep(f32(-0.4), f32(0.4), sd + f32(0.4))
    wtx = bilw(tile('e3'), X * f32(2.5), Z * f32(2.5))
    fs = smoothstep(f32(-0.2), f32(0.9), farside)
    wallc = C('#E3EBFF') * ((f32(0.7) + f32(0.9) * fs) * (f32(0.7) + f32(0.3) * np.tanh(wtx)))[..., None] * f32(1.3)
    skyc = C('#22307A') * f32(0.55) + C('#5868B0') * (f32(0.12) * np.exp(-np.maximum(sd, 0) / f32(6.0)) * (f32(0.4) + f32(0.6) * fs))[..., None]
    hole_c = skyc * (f32(1) - wband[..., None]) + wallc * wband[..., None]
    return col * (f32(1) - eb[..., None]) + hole_c * eb[..., None]

def world(cam, verbose=False, stop=None, t=T0):
    """frames6.render_world (frames8's options) -> hdr (H x W x 3), G (dict: t, hit, water, P, fa, dy, leafcov, spot_soft)"""
    W, H = cam.W, cam.H; F = cam.F; t0 = time.time(); tq = t
    sp_k = f32(spot_scale(tq)); e_ = ease(tq)
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32); xs += f32(0.5); ys += f32(0.5)
    d = rays_of(cam, xs, ys); o = cam.pos.astype(np.float32)
    t, hit = march(o, d.reshape(-1, 3)); t = t.reshape(H, W); hit = hit.reshape(H, W)
    assert hit.all(), 'rays that miss the ground (not in 30–36 s)'
    if verbose: print('  march %.1fs' % (time.time() - t0), flush=True)
    dx_, dy_, dz_ = d[..., 0], d[..., 1], d[..., 2]
    P = o + d * t[..., None]
    water = gD(P[..., 0], P[..., 2]) < 0                   # (terrain h < 0  <=>  pond distance < 0)
    tw = np.where(water, o[1] / np.maximum(-dy_, f32(1e-6)), t)
    P = np.where(water[..., None], o + d * tw[..., None], P); t = tw
    Px, Pz = P[..., 0], P[..., 2]
    dsd = gD(Px, Pz); land = ~water
    fp = t / f32(F)
    # ---- land: normals (footprint-filtered), crest, wind ripples
    e = np.clip(fp * f32(0.9), f32(1.2), f32(18.0))
    Hh = baked()['H']
    h0 = surf_b(Hh, Px, Pz); hx1 = surf_b(Hh, Px + e, Pz); hx0 = surf_b(Hh, Px - e, Pz); hz1 = surf_b(Hh, Px, Pz + e); hz0 = surf_b(Hh, Px, Pz - e)
    nrm = np.stack([-(hx1 - hx0) / (f32(2) * e), np.ones_like(hx1), -(hz1 - hz0) / (f32(2) * e)], -1)
    nrm = nrm / np.sqrt((nrm * nrm).sum(-1, keepdims=True))
    lap = (hx1 + hx0 + hz1 + hz0) * f32(0.25) - h0
    crest = smoothstep(f32(0.03), f32(0.14), -lap / e) * smoothstep(f32(5.0), f32(0.8), fp) * land
    kx, kz = f32(3 / math.hypot(3, 11)), f32(11 / math.hypot(3, 11))
    swp = (kx * Px + kz * Pz) / f32(1.5) + f32(2.0) * tl('rw', Px, Pz, 40.0)
    rip_amp = f32(0.25) * smoothstep(f32(0.35), f32(0.06), fp) * (dsd > 3) * land
    rr_ = np.cos(f32(2 * math.pi) * (swp - np.floor(swp))) * rip_amp
    nrm = nrm + np.stack([rr_ * kx, np.zeros_like(rr_), rr_ * kz], -1)
    nrm = nrm / np.sqrt((nrm * nrm).sum(-1, keepdims=True))
    # ---- lights
    Lk = L_KEY.astype(np.float32)
    ndl = (nrm * Lk).sum(-1); key = np.clip((ndl + f32(0.08)) / f32(1.08), 0, 1) ** f32(1.25)
    hbs = gH(Px, Pz); sh = hbs[..., 2]
    amb = f32(0.55) + f32(0.45) * nrm[..., 1]
    v1 = tl('al1', Px, Pz, 700.0); v2 = tl('al2', Px, Pz, 110.0) * smoothstep(f32(3.0), f32(0.6), fp); v3 = tl('al3', Px, Pz, 240.0)
    alb = SAND * (f32(0.86) + f32(0.07) * np.tanh(v1) + f32(0.06) * np.tanh(v2) + f32(0.06) * np.tanh(f32(1.4) * v3))[..., None]
    wet = smoothstep(f32(6.0), f32(0.4), dsd) * land
    alb = alb * (f32(1) - f32(0.55) * wet)[..., None]
    qL, aL, _ = beam_q(P); qL = qL / sp_k
    spot = smoothstep(f32(1.25), f32(0.6), qL) * (aL > 0); spot_soft = smoothstep(f32(3.2), f32(0.5), qL) * (aL > 0)
    lambB = np.clip((nrm * -DBEAM.astype(np.float32)).sum(-1), 0, 1)
    lcol = alb * (C('#B8C8F2') * (f32(0.17) * key * sh)[..., None] + C('#3A4A86') * (f32(0.08) * amb)[..., None])
    lcol = lcol + alb * C('#DCE6FF') * (f32(0.9) * spot * lambB)[..., None]
    lcol = lcol + C('#C9D6FF') * (f32(0.035) * crest * (f32(0.25) + f32(0.75) * sh) * (f32(0.3) + key))[..., None] * alb
    # ---- water: the cloud base's reflection (+ the hole), sheen
    sg = np.maximum(-dy_, f32(1e-4)); srf = f32(CEIL) / sg
    rip = tl('wrip', Px, Pz, 23.0) * smoothstep(f32(2.0), f32(0.2), fp)
    wcol = np.zeros_like(lcol)
    wi = np.nonzero(water)
    if len(wi[0]):
        Xr = Px[wi] + dx_[wi] * srf[wi] + rip[wi] * f32(2.2); Zr = Pz[wi] + dz_[wi] * srf[wi] + rip[wi] * f32(1.6)
        rcol = cloud_view(Xr, Zr, t[wi] + srf[wi], -dy_[wi], F)
        fres = f32(0.02) + f32(0.98) * (f32(1) - np.clip(sg[wi], 0, 1)) ** 5
        shore_dark = smoothstep(f32(-14.0), f32(-1.0), dsd[wi])
        wc = C('#041A17') * f32(0.30) + rcol * C('#CFE6E6') * (fres * (f32(0.9) + f32(0.25) * rip[wi]) * (f32(1) - f32(0.35) * shore_dark))[..., None]
        wc = wc + C('#9FB7E8') * (f32(0.02) * spot[wi])[..., None]
        f1p = tl('lf1', Px[wi], Pz[wi], 140.0); f2p = tl('lf2', Px[wi], Pz[wi], 90.0)
        openw = f32(1) - smoothstep(f32(-0.35), f32(0.65), f1p) * (f32(1) - f32(0.9) * np.clip(f32(1) - np.abs(f2p) / f32(0.22), 0, 1) ** 2)
        gl_ = tl('wgl', Px[wi], Pz[wi], 12.0)
        wc = wc + C('#8FA6D6') * (f32(0.020 * (1 - EASE['sheen'] * e_)) * openw ** f32(2.5) * (f32(0.65) + f32(0.35) * np.tanh(f32(1.2) * gl_)) * (f32(1) + f32(1.5) * spot_soft[wi])
                                  * smoothstep(f32(-0.5), f32(-4.0), dsd[wi]))[..., None]
        wc = wc + np.asarray(EASE['water'], np.float32) * f32(e_)       # 33.4–35.3 s: F7's dark teal water level
        wcol[wi] = wc
    gcol = np.where(water[..., None], wcol, lcol).astype(np.float32)
    if verbose: print('  shade %.1fs' % (time.time() - t0), flush=True)
    G = dict(t=t, hit=hit, water=water, P=P, dy=dy_, spot_soft=spot_soft, dsd=dsd)
    if stop == 'ground':
        return gcol, G
    gcol, cv_ = leaves(gcol, cam, G, tq)
    G['leafcov'] = cv_
    if verbose: print('  leaves %.1fs' % (time.time() - t0), flush=True)
    # ---- low mist, aerial perspective
    mist_d = smoothstep(f32(40.0), f32(-10.0), dsd)
    mn = f32(0.55) + f32(0.45) * np.tanh(tl('mn', Px, Pz, 170.0) * f32(1.3))
    path = np.minimum(f32(6.0) / np.maximum(-dy_, f32(0.03)), f32(80.0))
    mist = mist_d * mn * path
    gcol = gcol + C('#A9DCEB') * (f32(0.0025 * (1 - EASE['mist'] * e_)) * mist * (f32(1) + f32(3.0) * spot_soft))[..., None]
    ym = np.maximum((o[1] + P[..., 1]) * f32(0.5), f32(0))
    dens = f32(0.25) + f32(1.4) * np.exp(-ym / f32(70.0))
    fa = f32(1) - np.exp(-t * dens / f32(2600.0))
    gcol = gcol * (f32(1) - fa[..., None]) + fog_col(dy_) * fa[..., None]
    G['fa'] = fa
    return gcol.astype(np.float32), G

# ======================================================================== 1b. leaves (frames8.add_leaves8 -> discs on the water, 4 x 4 per pixel)
SUB = (np.arange(4, dtype=np.float32) + f32(0.5)) / f32(4)
COS9 = math.cos(math.radians(9.0))
def leaf_list(cam):
    """leaves in front of the camera with a screen box: (index, px, py, pz, rpx, box) far -> near"""
    PL = np.stack([LX, np.zeros_like(LX), LZ], 1)
    px, py, pz = cam.project(PL)
    rpx = LR * cam.F / np.maximum(pz, 1e-3)
    ok = (pz > 1) & (LR > 0) & (px > -rpx - 4) & (px < cam.W + rpx + 4) & (py > -rpx - 4) & (py < cam.H + rpx + 4)
    idx = np.nonzero(ok)[0]; idx = idx[np.argsort(-pz[idx], kind='stable')]
    out = []
    for i in idx:
        cs = np.array([[LX[i] + sx * LR[i], 0.0, LZ[i] + sz * LR[i]] for sx in (-1, 1) for sz in (-1, 1)])
        qx, qy, qz = cam.project(cs)
        if (qz <= 0.5).any(): continue
        x0 = max(0, int(math.floor(qx.min() - 2))); x1 = min(cam.W, int(math.ceil(qx.max() + 2)))
        y0 = max(0, int(math.floor(qy.min() - 2))); y1 = min(cam.H, int(math.ceil(qy.max() + 2)))
        if x0 >= x1 or y0 >= y1: continue
        out.append((int(i), float(px[i]), float(py[i]), float(pz[i]), float(rpx[i]), (x0, x1, y0, y1)))
    return out
def leaf_dirs():
    nang = np.radians(LH[9] * 360.0); return np.stack([np.cos(nang), np.sin(nang)], 1)
NDIR = leaf_dirs()
def leaves(gcol, cam, G, t=T0):
    H, W = gcol.shape[:2]; LLIT = leaf_lit(t)
    can = np.zeros((H, W, 3), np.float32); inner = np.zeros((H, W), np.float32); edge = np.zeros((H, W), np.float32)
    o = cam.pos.astype(np.float32); F = f32(cam.F)
    f, r, u = (v.astype(np.float32) for v in (cam.f, cam.r, cam.u))
    for (i, px, py, pz, rpx, (x0, x1, y0, y1)) in leaf_list(cam):
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        sx = (xx[..., None, None] + SUB[None, None, None, :]); sy = (yy[..., None, None] + SUB[None, None, :, None])
        dx = (sx - f32(W / 2)) / F; dy = -(sy - f32(H / 2)) / F
        Dx = f[0] + dx * r[0] + dy * u[0]; Dy = f[1] + dx * r[1] + dy * u[1]; Dz = f[2] + dx * r[2] + dy * u[2]
        tt = o[1] / np.maximum(-Dy, f32(1e-6))
        X = o[0] + Dx * tt - f32(LX[i]); Z = o[2] + Dz * tt - f32(LZ[i])
        rr = np.sqrt(X * X + Z * Z); Rl = f32(LR[i])
        ins = (rr < Rl) & (Dy < 0)
        big = rpx > 2.5
        if big:
            nd = NDIR[i].astype(np.float32)
            notch = (X * nd[0] + Z * nd[1]) > rr * f32(COS9)
            ins = ins & ~notch
            inn = (rr < Rl * f32(0.62)) & ins
        else: inn = np.zeros_like(ins)
        kpx = F / f32(pz)
        edg = ins & ((Rl - rr) * kpx < f32(0.5))
        cov = ins.mean((-1, -2)).astype(np.float32); icov = inn.mean((-1, -2)).astype(np.float32); ecov = edg.mean((-1, -2)).astype(np.float32)
        m = cov > 0
        if not m.any(): continue
        sl_ = (slice(y0, y1), slice(x0, x1))
        a = cov[..., None]
        can[sl_] = can[sl_] * (f32(1) - a) + np.stack([cov, cov * f32(LLUM[i]), cov * f32(LLIT[i])], -1)
        inner[sl_] = inner[sl_] * (f32(1) - cov) + icov
        edge[sl_] = edge[sl_] * (f32(1) - cov) + ecov
    cv_ = np.clip(can[..., 0], 0, 1) * G['water']
    lum_px = can[..., 1] / np.maximum(can[..., 0], f32(1e-4)); lit_px = can[..., 2] / np.maximum(can[..., 0], f32(1e-4))
    leafc = C('#24493F') * (f32(0.045) + f32(0.05) * lum_px[..., None]) + C('#8CC4A6') * (f32(0.30) * lit_px[..., None]) + C('#9FB0D8') * f32(0.006)
    leafc = leafc * (f32(1) - f32(0.25) * inner[..., None]) + C('#A9D6C2') * ((f32(0.040) + f32(0.20) * lit_px) * edge)[..., None]
    gcol = gcol * (f32(1) - cv_[..., None]) + leafc * cv_[..., None]
    return gcol.astype(np.float32), cv_.astype(np.float32)

# ======================================================================== 2. pond life (frames8.add_pond_life8, glow -> star)
def vis_test(G, px, py, dist, tol):
    H, W = G['t'].shape
    inside = (px >= 0) & (px < W - 1) & (py >= 0) & (py < H - 1)
    ix = np.clip(px.astype(np.int64), 0, W - 1); iy = np.clip(py.astype(np.int64), 0, H - 1)
    return inside & G['hit'][iy, ix] & (G['t'][iy, ix] > dist * (1 - tol))
def node_blurs(k, sL):
    g = ((0.6 * k + 0.4, 1.1), (5 * k + 1, 1.2), (22 * k + 2, 1.6)); s = ((0.7 * k + 0.45, 1.6), (4.0 * k + 1.0, 0.9), (16 * k + 2, 0.5))
    return [(lerp(a[0], b[0], sL), lerp(a[1], b[1], sL)) for a, b in zip(g, s)]
def leaf_screen(cam, G):
    PL = np.stack([LX, np.zeros_like(LX), LZ], 1)
    px, py, pz = cam.project(PL); dist = np.linalg.norm(PL - cam.pos[None], axis=1)
    rpx = LR * cam.F / np.maximum(pz, 1e-3)
    vis = vis_test(G, px, py, dist, 0.05) & (pz > 1) & (LR > 0)
    H, W = G['t'].shape
    att = 1 - G['fa'][np.clip(py.astype(np.int64), 0, H - 1), np.clip(px.astype(np.int64), 0, W - 1)]
    return px, py, pz, rpx, vis, att
def pond_life(hdr, cam, G, t, k):
    H, W = hdr.shape[:2]; sL = lod_star(t); sG = lod_graph(t)
    px, py, pz, rpx, vis, att = leaf_screen(cam, G)
    h1, h2, h3 = LH[1], LH[2], LH[3]; lit = leaf_lit(t)
    # dew glints
    gm = vis & (h1 < 0.10 + 0.30 * lit)
    I = ((h2 ** 3) * 0.9 + 0.05) * (1 + 2.5 * lit) * att * lerp(0.7, 1.0, sL)
    colr = np.where((h3 < 0.18)[:, None], hexlin('#9FEFFF')[None], np.where((h3 > 0.95)[:, None], hexlin('#FFD9A0')[None], hexlin('#E6EEFF')[None]))
    jx = (LH[11] - 0.5) * rpx * 1.2; jy = (LH[12] - 0.5) * rpx * 1.2
    g = splat(H, W, px[gm] + jx[gm], py[gm] + jy[gm], colr[gm] * I[gm, None])
    hdr += gblur(g, 0.5 * max(k, 0.5) + 0.2)
    # entity nodes
    ent = (vis & ENT) | (DT < 0.5)
    near = np.clip(1.0 - DT / 260.0, 0, 1)
    In = (0.30 + 0.70 * LH[5]) * (0.35 + 0.65 * near) * (1 + 1.6 * lit) * att
    In = np.where(DT < 0.5, 3.0, In)
    gold = LH[6] < 0.06
    ncol = np.where(gold[:, None], hexlin('#FFD27A')[None], np.where((LH[7] < 0.4)[:, None], hexlin('#7FE3FF')[None], hexlin('#C9F6FF')[None]))
    lay = splat(H, W, px[ent], py[ent], ncol[ent] * In[ent, None])
    for sg_, w_ in node_blurs(k, sL): hdr += gblur(lay, sg_) * f32(w_)
    # relation lines (scene.json's graph), clipped to the frame
    if sG > 0:
        lay = graph_layer(cam, H, W, sG * (1 - EASE['graph'] * ease(t)))
        hdr += gblur(lay, 0.5 * k + 0.3) * f32(1.2) + gblur(lay, 3 * k + 0.5) * f32(0.5)
    # pink buds
    bud = vis & BUD
    lay = splat(H, W, px[bud] + jx[bud] * 0.5, py[bud] - rpx[bud] * 0.25, np.repeat(hexlin('#FF9CC2')[None], bud.sum(), 0) * (0.5 + 0.5 * h2[bud, None]) * att[bud, None])
    hdr += gblur(lay, 0.8 * k + 0.4) * f32(lerp(0.9, 1.6, sL)) + gblur(lay, 4 * k + 1) * f32(0.5)
    # fireflies (both sets, crossfaded)
    for star, wgt in ((False, 1 - sL), (True, sL)):
        if wgt <= 0: continue
        FP, A = FF[star]; qx, qy, qz = cam.project(FP); fd = np.linalg.norm(FP - cam.pos[None], axis=1)
        okf = (qz > 1) & vis_test(G, qx, qy, fd, 0.0)
        for i in np.nonzero(okf)[0]:
            s = float(np.clip(0.25 * cam.F / fd[i], 0.35, 3.0)); a = float(A[i]) * wgt
            add_gauss(hdr, qx[i], qy[i], s, hexlin('#FFD27A'), a)
            add_gauss(hdr, qx[i], qy[i], s * 5 + 1, hexlin('#FFB45C'), a * 0.04)
    # the pool's aura
    wB = gH(G['P'][..., 0], G['P'][..., 2])[..., 1]
    wpx = G['water'].astype(np.float32) * (f32(F8.ARM_AURA) + f32(1 - F8.ARM_AURA) * wB)
    aura = gblur(wpx * (f32(0.5) + G['leafcov']), lerp(14, 30, sL) * k + 2)
    hdr += aura[..., None] * C('#5FD3E8') * f32(lerp(0.05, 0.016, sL) * (1 - EASE['aura'] * ease(t)))
def clip_seg(p0, p1, W, H, m=2.0):
    """Liang–Barsky against [-m, W + m] x [-m, H + m]: (q0, q1) or None"""
    x0, y0 = p0; dx, dy = p1[0] - x0, p1[1] - y0; u0, u1 = 0.0, 1.0
    for p, q in ((-dx, x0 + m), (dx, W + m - x0), (-dy, y0 + m), (dy, H + m - y0)):
        if p == 0:
            if q < 0: return None
        else:
            r = q / p
            if p < 0: u0 = max(u0, r)
            else: u1 = min(u1, r)
    if u0 > u1: return None
    return (x0 + u0 * dx, y0 + u0 * dy), (x0 + u1 * dx, y0 + u1 * dy)
def graph_points(cam, W, H, sG):
    """the relation lines as seg_layer's points: (x, y, weight)"""
    PL = np.stack([LX, np.zeros_like(LX), LZ], 1); px, py, pz = cam.project(PL)
    pts = []
    col = hexlin('#7FE3FF')
    for (i, j, hop) in EDGES:
        if pz[i] <= 1 or pz[j] <= 1 or hop > 5: continue
        a = HOP_A[hop] * math.exp(-0.5 * float(DT[i] + DT[j]) / 160.0) * sG
        cs = clip_seg((px[i], py[i]), (px[j], py[j]), W, H)
        if cs is None: continue
        q0, q1 = np.array(cs[0]), np.array(cs[1])
        L = float(np.hypot(*(q1 - q0))); n = max(2, int(L / 0.6)); tt = np.linspace(0, 1, n)
        P = q0[None] * (1 - tt[:, None]) + q1[None] * tt[:, None]
        pts.append(np.concatenate([P, np.repeat((col * a * 0.6)[None], n, 0)], 1))
    return np.concatenate(pts, 0) if pts else np.zeros((0, 5))
def graph_layer(cam, H, W, sG):
    G_ = graph_points(cam, W, H, sG)
    return splat(H, W, G_[:, 0], G_[:, 1], G_[:, 2:5])

# ======================================================================== 3. the campfire, footprints
def campfire(hdr, cam, k):
    H, W = hdr.shape[:2]; qx, qy, qz = cam.project(FIRE[None]); qx, qy, qz = float(qx[0]), float(qy[0]), float(qz[0])
    if qz < 1 or not (0 <= qx < W and 0 <= qy < H): return None
    d = float(np.linalg.norm(FIRE - cam.pos)); s = max(0.5, 1.6 * cam.F / d)
    add_gauss(hdr, qx, qy, s * 0.5 + 0.35, hexlin('#FFE2A8'), 1.1)
    add_gauss(hdr, qx, qy, s * 2.0 + 0.8, hexlin('#FF9A3C'), 0.10)
    add_gauss(hdr, qx, qy + s, s * 8 + 2, hexlin('#FF7A2A'), 0.012)
    for (nx, uy, a) in FIRE_SP:
        add_gauss(hdr, qx + nx * s * 0.8, qy - uy * s, 0.3 + 0.15 * k, hexlin('#FFC46B'), a)
    return (qx, qy)
def foot_sigma(cam):
    qx, qy, qz = cam.project(FOOT)
    on = (qz > 1) & (qx >= 0) & (qx < cam.W - 1) & (qy >= 0) & (qy < cam.H - 1)
    fpx = (0.13 / U_) * cam.F / np.maximum(qz, 1)
    return (float(np.median(fpx[on])) * 0.7 + 0.35) if on.any() else 0.5, qx, qy, qz, fpx
def footprints(hdr, cam, G):
    H, W = hdr.shape[:2]; sig, qx, qy, qz, fpx = foot_sigma(cam)
    d = np.linalg.norm(FOOT - cam.pos[None], axis=1)
    vis = vis_test(G, qx, qy, d, 0.02) & (qz > 1)
    if not vis.any(): return
    dark = splat(H, W, qx[vis], qy[vis], np.ones(vis.sum(), np.float32))[..., 0]
    lite = splat(H, W, qx[vis] + 0.5 * fpx[vis], qy[vis] - 0.5 * fpx[vis], np.ones(vis.sum(), np.float32))[..., 0]
    dark = gblur(dark, sig); lite = gblur(lite, sig)
    hdr *= (f32(1) - np.clip(dark * f32(1.4), 0, 0.55))[..., None]
    hdr += lite[..., None] * C('#C9D6FF') * f32(0.05)

# ======================================================================== 4. the moon shaft's volume (frames7.beam_volume7)
def beam_volume(hdr, cam, G, sat, K=56, core_r=4.5, amp=1.0):
    H, W = hdr.shape[:2]
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    d = rays_of(cam, xs + f32(0.5), ys + f32(0.5))
    Db = DBEAM.astype(np.float32); O = cam.pos.astype(np.float32); rel0 = O - HCv.astype(np.float32)
    tend = G['t']; Rmax = f32(RB_TOP * 1.15)
    dd_ = d - (d @ Db)[..., None] * Db; oo = rel0 - (rel0 @ Db) * Db
    qa = (dd_ * dd_).sum(-1); qb = f32(2) * (dd_ * oo).sum(-1); qc = (oo * oo).sum() - Rmax * Rmax
    disc = qb * qb - f32(4) * qa * qc; ok = disc > 0
    sq = np.sqrt(np.maximum(disc, 0))
    t1 = np.maximum((-qb - sq) / (f32(2) * np.maximum(qa, f32(1e-6))), f32(0.3)); t2 = np.minimum((-qb + sq) / (f32(2) * np.maximum(qa, f32(1e-6))), tend)
    ok &= t2 > t1
    span = np.where(ok, t2 - t1, f32(0))
    e1 = np.cross(Db, [0, 1, 0]).astype(np.float32); e1 = e1 / np.linalg.norm(e1); e2 = np.cross(Db, e1).astype(np.float32)
    jit = u32hash(ys.astype(np.int64) * 2048 + xs.astype(np.int64))
    Ib = np.zeros((H, W), np.float32); Ic = np.zeros((H, W), np.float32)
    idx = np.nonzero(ok)
    dI, t1I, spI, jI = d[idx], t1[idx], span[idx], jit[idx]
    ib = np.zeros(len(t1I), np.float32); ic = np.zeros(len(t1I), np.float32)
    st = tile('beam'); Hc = HCv.astype(np.float32); ag = f32(A_G)
    for kk in range(K):
        tt = t1I + spI * ((f32(kk) + jI) / f32(K))
        Pp = O + dI * tt[:, None]
        rel = Pp - Hc; a = rel @ Db; perp = rel - a[:, None] * Db; rho = np.sqrt((perp * perp).sum(-1))
        Rb = f32(RB_TOP) + f32(RB_BOT - RB_TOP) * np.clip(a / ag, f32(0), f32(1.2)); q = rho / Rb
        uu = (perp @ e1) / f32(2.0); vv = (perp @ e2) / f32(2.0)
        streak = bilw(st, uu * f32(2.6) + f32(50), vv * f32(2.6) + f32(50))
        col_ = smoothstep(f32(1.0), f32(0.7), q) * (f32(0.15) + f32(0.85) * smoothstep(f32(-0.3), f32(1.5), streak) ** f32(1.6))
        cor_ = np.exp(-(rho / f32(core_r)) ** 2) * (f32(0.6) + f32(0.4) * smoothstep(f32(-0.5), f32(1.0), streak))
        fall = (a > 0) * (a < ag) * (f32(0.55) + f32(0.45) * np.exp(-np.maximum(a, 0) / f32(400))) * (f32(1) - f32(0.6) * smoothstep(f32(0.80), f32(1.0), a / ag))
        ib += col_ * fall * (spI / f32(K)); ic += cor_ * fall * (spI / f32(K))
    Ib[idx] = ib; Ic[idx] = ic
    Ic = f32(sat) * (f32(1) - np.exp(-Ic / f32(sat)))
    tot = Ib * f32(1.5e-5) + Ic * f32(3.4e-3)
    hdr += C('#C9D8FF')[None, None] * (tot * f32(amp))[..., None]

# ======================================================================== 5. god rays (frames7.god_rays), the iris (cloud_iris8), the trail, the bird
def vpoint(cam):
    q = cam.project((cam.pos + F7.DB * 1e5)[None]); return float(q[0][0]), float(q[1][0])
_BRK = {}
def screen_tile(name, W, H):
    """cv2.resize(tile, (W, H)) INTER_LINEAR (the god rays' breakup, the trail's texture)"""
    if (name, W, H) not in _BRK: _BRK[(name, W, H)] = cv2.resize(tile(name), (W, H), interpolation=cv2.INTER_LINEAR)
    return _BRK[(name, W, H)]
def god_rays(hdr, vp, dir_deg, k, amp, half=15.0):
    H, W = hdr.shape[:2]
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = xs - f32(vp[0]); dy = ys - f32(vp[1])
    r = np.sqrt(dx * dx + dy * dy) + f32(1e-3)
    th = np.degrees(np.arctan2(dy, dx)).astype(np.float32)
    dth = (th - f32(dir_deg) + f32(180.0)) % f32(360.0) - f32(180.0)
    sector = np.exp(f32(-0.5) * (dth / f32(half)) ** 2)
    noise = np.zeros_like(r)
    for res, w, N, v in RAY_T:
        u = ((th + f32(180.0)) / f32(res)) % f32(N); i0 = np.floor(u).astype(np.int32); f = u - i0
        f = f * f * (f32(3) - f32(2) * f)
        noise += f32(w) * (v[i0 % N] * (f32(1) - f) + v[(i0 + 1) % N] * f)
    streak = smoothstep(f32(0.50), f32(0.80), noise)
    brk = screen_tile('brk', W, H); brk = f32(0.65) + f32(0.35) * np.clip(f32(0.5) + brk, 0, 1)
    radial = smoothstep(f32(40 * k), f32(220 * k), r) * np.exp(-r / f32(650 * k))
    I = sector * streak * radial * brk * f32(0.085 * amp)
    I = gblur(I, 1.2 * k + 0.4)
    hdr += C('#D2DCFF')[None, None] * I[..., None]

IR_KX, IR_KY = 0.85, 1.05                               # frames8's cloud_iris8 (IRKX)
def _iris_tables():
    rng = np.random.default_rng(5); ph = [(kk, a, rng.uniform(0, 6.28)) for kk, a in ((1, 0.10), (2, 0.12), (3, 0.08), (4, 0.06), (6, 0.045), (9, 0.03))]
    return ph, rng
IRIS_PH, _irng = _iris_tables()
def _iris_drops(k):
    rng = np.random.default_rng(5); [rng.uniform(0, 6.28) for _ in range(6)]
    return [(rng.uniform(0, 2 * math.pi), rng.uniform(0.95, 1.7), rng.uniform(0.04, 0.16), rng.uniform(0.015, 0.05)) for _ in range(int(110 * k) + 20)]
def bilr(T, u, v):
    """bilinear with BORDER_REFLECT (cv2.remap's border in cloud_iris), T[v, u] (H x W x C)"""
    Hh, Ww = T.shape[:2]
    def refl(i, n):
        i = np.where(i < 0, -i - 1, i); i = np.where(i >= n, 2 * n - 1 - i, i); return np.clip(i, 0, n - 1)
    x0 = np.floor(u); y0 = np.floor(v); fx = (u - x0)[..., None]; fy = (v - y0)[..., None]
    ix = x0.astype(np.int64); iy = y0.astype(np.int64)
    ix0, ix1, iy0, iy1 = refl(ix, Ww), refl(ix + 1, Ww), refl(iy, Hh), refl(iy + 1, Hh)
    return (T[iy0, ix0] * (f32(1) - fx) + T[iy0, ix1] * fx) * (f32(1) - fy) + (T[iy1, ix0] * (f32(1) - fx) + T[iy1, ix1] * fx) * fy
def iris(hdr, vp, k, zA, zB, zb=0.06):
    """frames8's cloud_iris8 (R0 0.72) seen at zoom zA (the body) / zB (the corner wisps) about the vanishing point -> alpha"""
    H, W = hdr.shape[:2]; n = 16
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    def field_xy(z):
        return f32(vp[0]) + (xs - f32(vp[0])) / f32(z), f32(vp[1]) + (ys - f32(vp[1])) / f32(z)
    def scr(name, x, y, per):
        return bilw(tile(name), x / f32(per * k) * f32(256 / 4), y / f32(per * k) * f32(256 / 4))
    # ---- the body (zoom zA)
    x, y = field_xy(zA)
    nx = (x - f32(vp[0])) / f32(W / 2); ny = (y - f32(vp[1])) / f32(H / 2)
    re = np.sqrt((nx * f32(IR_KX)) ** 2 + (ny * f32(IR_KY)) ** 2) / f32(math.sqrt(2))
    th = np.arctan2(ny, nx)
    Rth = np.ones_like(th)
    for kk, a, ph in IRIS_PH: Rth = Rth + f32(a) * np.sin(f32(kk) * th + f32(ph))
    Rth = Rth * f32(0.72)
    n_big = scr('ir_big', x, y, 900.0); n_mid = scr('ir_mid', x, y, 380.0); n_fin = scr('ir_fin', x, y, 160.0)
    sdist = re - Rth + f32(0.14) * np.tanh(f32(1.3) * n_big) + f32(0.040) * np.tanh(n_mid) + f32(0.008) * np.tanh(n_fin)
    a = smoothstep(f32(-0.02), f32(0.20), sdist)
    veil = smoothstep(f32(-0.16), f32(-0.01), sdist) * (f32(1) - a) * np.clip(f32(0.4) + f32(0.6) * np.tanh(n_mid * f32(1.4)), 0, 1) * f32(0.08)
    a = np.clip(a + veil, 0, 1)
    shade = np.clip(f32(0.50) + f32(0.40) * np.tanh(f32(1.6) * n_mid) + f32(0.07) * np.tanh(n_fin) + f32(0.18) * np.tanh(n_big), 0, 1)
    depth = smoothstep(f32(0.0), f32(0.35), sdist)
    lit = C('#B9C6EA') * f32(0.22); mid = C('#58649A') * f32(0.075); dk = C('#232B55') * f32(0.03)
    col = dk * ((f32(1) - shade) ** 2)[..., None] + mid * (f32(2) * shade * (f32(1) - shade))[..., None] * f32(2) + lit * (shade ** f32(2.2))[..., None]
    col = col * (f32(1) - f32(0.55) * depth)[..., None]
    rim = np.exp(-np.abs(sdist - f32(0.01)) / f32(0.03))
    col = col + C('#DCE6FF') * (f32(0.11) * rim * (f32(0.4) + f32(0.6) * shade))[..., None] + C('#7FE3FF') * (f32(0.05) * rim)[..., None]
    lay = np.concatenate([col * a[..., None], a[..., None]], -1).astype(np.float32)
    acc = np.zeros_like(lay)
    for kk in range(n):
        s_ = f32(1.0 + zb * kk / (n - 1))
        acc += bilr(lay, f32(vp[0]) + (xs + f32(0.5) - f32(vp[0])) / s_ - f32(0.5), f32(vp[1]) + (ys + f32(0.5) - f32(vp[1])) / s_ - f32(0.5))
    lay = acc / f32(n)
    al = np.clip(lay[..., 3], 0, 1)
    hdr[:] = hdr * (f32(1) - al[..., None]) + lay[..., :3]
    # ---- the nearest wisps, toward the corners (zoom zB)
    x, y = field_xy(zB)
    nx = (x - f32(vp[0])) / f32(W / 2); ny = (y - f32(vp[1])) / f32(H / 2)
    reB = np.sqrt((nx * f32(IR_KX)) ** 2 + (ny * f32(IR_KY)) ** 2) / f32(math.sqrt(2))
    n_nr = scr('ir_nr', x, y, 1300.0); n_midB = scr('ir_mid', x, y, 380.0)
    an = smoothstep(f32(0.80), f32(1.05), reB + f32(0.12) * np.tanh(n_nr * f32(1.5))) * np.clip(f32(0.3) + f32(0.7) * np.tanh(f32(1.2) * n_nr + f32(0.4)), 0, 1) * f32(0.75)
    cn = C('#9AA8D8') * f32(0.10) * np.clip(f32(0.5) + f32(0.5) * np.tanh(n_midB), 0, 1)[..., None] + C('#1E2550') * f32(0.02)
    lay = np.concatenate([cn * an[..., None], an[..., None]], -1).astype(np.float32)
    acc = np.zeros_like(lay)
    for kk in range(n):
        s_ = f32(1.0 + 2.5 * zb * kk / (n - 1))
        acc += bilr(lay, f32(vp[0]) + (xs + f32(0.5) - f32(vp[0])) / s_ - f32(0.5), f32(vp[1]) + (ys + f32(0.5) - f32(vp[1])) / s_ - f32(0.5))
    lay = acc / f32(n)
    al2 = np.clip(lay[..., 3], 0, 1)
    hdr[:] = hdr * (f32(1) - al2[..., None]) + lay[..., :3]
    al = f32(1) - (f32(1) - al) * (f32(1) - al2)
    # droplets / flecks streaking outward (in the body's zoom)
    pts = []
    for (ang, rf, ext, amp) in _iris_drops(k):
        r0 = 0.72 * rf * zA
        p = np.array(vp) + r0 * math.sqrt(2) * np.array([math.cos(ang) * W / 2, math.sin(ang) * H / 2])
        q = p + (p - np.array(vp)) * ext
        Pq = np.linspace(p, q, 40); t2 = np.linspace(0, 1, 40)
        pts.append(np.concatenate([Pq, (hexlin('#DCE6FF')[None] * (t2 * (1 - t2) * 4 * amp)[:, None])], 1))
    Pq = np.concatenate(pts, 0)
    hdr += gblur(splat(H, W, Pq[:, 0], Pq[:, 1], Pq[:, 2:5]), 0.7 * k + 0.3)
    return al

# ---- the trail (bird_ots's E layer)
NT_TRAIL = 160; DTAU = 1.0 / 480
def trail_path(cam, t):
    """the tail's past positions projected: 2D polyline from the tail outward (until it leaves the frame by 10 % or goes behind)"""
    pts = []
    for j in range(NT_TRAIL):
        q = cam.project(tail_at(t - j * DTAU)[None]); x, y, z = float(q[0][0]), float(q[1][0]), float(q[2][0])
        if z < 0.5: break
        pts.append((x, y))
        if not (-0.1 * cam.W <= x <= 1.1 * cam.W and -0.1 * cam.H <= y <= 1.1 * cam.H): break
    return np.array(pts, np.float64)
def resample(P, n):
    seg = np.hypot(*np.diff(P, axis=0).T); s = np.concatenate([[0], np.cumsum(seg)])
    if s[-1] < 1e-6: return np.repeat(P[:1], n, 0)
    u = np.linspace(0, s[-1], n); return np.stack([np.interp(u, s, P[:, 0]), np.interp(u, s, P[:, 1])], 1)
def stroke(H, W, P, widths):
    """soft polyline mask (cv2.line LINE_AA's look): coverage = clip(w / 2 + 0.5 - distance, 0, 1), max over segments"""
    m = np.zeros((H, W), np.float32)
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]; w = max(1.0, round(float(widths[i])))
        x0 = max(0, int(min(a[0], b[0]) - w)); x1 = min(W, int(max(a[0], b[0]) + w) + 2)
        y0 = max(0, int(min(a[1], b[1]) - w)); y1 = min(H, int(max(a[1], b[1]) + w) + 2)
        if x0 >= x1 or y0 >= y1: continue
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32); cx = xx + f32(0.5); cy = yy + f32(0.5)
        d = np.array(b - a, np.float32); L2 = max(float(d @ d), 1e-12)
        tt = np.clip(((cx - f32(a[0])) * d[0] + (cy - f32(a[1])) * d[1]) / f32(L2), 0, 1)
        ex = cx - (f32(a[0]) + tt * d[0]); ey = cy - (f32(a[1]) + tt * d[1])
        cov = np.clip(f32(w / 2 + 0.5) - np.sqrt(ex * ex + ey * ey), 0, 1)
        m[y0:y1, x0:x1] = np.maximum(m[y0:y1, x0:x1], cov)
    return m
def _sparks67():
    rng = np.random.default_rng(67); out = []
    for kk in range(60):
        nrm_, uu = rng.normal(0, 0.30), rng.uniform(0.25, 1.5)
        sg = rng.uniform(0.5, 1.2); gold = rng.random() < 0.5; a = rng.uniform(0.2, 0.8)
        out.append((nrm_, uu, sg, gold, a))
    return out
SPARKS = _sparks67()
def _glyph_trail_tab():
    rng = np.random.default_rng(14); chars = list('出玉门关玄奘独行莫贺延碛四夜五日滴水未进'); out = []
    for i in range(9):
        kf = rng.uniform(0.04, 0.45); jx = rng.normal(0, 46); jy = rng.normal(0, 20); sz = rng.uniform(10, 20); rot = rng.uniform(-90, 90)
        out.append((kf, jx, jy, sz, rot, chars[i % len(chars)]))
    return out
GTRAIL = _glyph_trail_tab()
def bird_screen(cam, t):
    P, fw, up, spread, scale = bird_at(t)
    q = cam.project(P[None]); dist = float(np.linalg.norm(P - cam.pos))
    S = 3.1 * cam.F / dist / 0.945
    tq = cam.project(np.array([[0.0, 0.0, 0.0]]))
    bc = np.array([float(q[0][0]), float(q[1][0])]); tg = np.array([float(tq[0][0]), float(tq[1][0])])
    dv = tg - bc; dv = dv / max(np.linalg.norm(dv), 1e-6)
    return bc, S, dv, dist
def trail_layer(cam, t, k):
    """E: the light trail (F6b: soft stroke + cyan / gold lines + glyphs) -> F6c (the two lines only), + sparks"""
    import final30_dive as DV
    H, W = cam.H, cam.W; E = np.zeros((H, W, 3), np.float32)
    bc, S, dv, _ = bird_screen(cam, t); wc = trail_c(t)
    P0 = trail_path(cam, t)
    if len(P0) >= 2:
        P = resample(P0, 300); tt = np.linspace(0, 1, len(P))
        trail_w = 150 * k
        if wc < 1:
            widths = 0.04 * S + trail_w * tt ** 1.3
            m = stroke(H, W, P, widths)
            tex = screen_tile('trail', W, H)
            m = gblur(m, 6 * k + 0.5) * np.clip(f32(0.55) + f32(0.5) * tex, 0, 1) * f32(0.5 * (1 - wc))
            E += m[..., None] * (C('#C9D6FF') * f32(0.09)) + gblur(m, 22 * k)[..., None] * C('#9FB4F0') * f32(0.05)
        nrm_ = np.gradient(P, axis=0); nrm_ = np.stack([-nrm_[:, 1], nrm_[:, 0]], 1); nrm_ /= np.linalg.norm(nrm_, axis=1, keepdims=True) + 1e-6
        for colr, ampB, ampC, off_ in (('#7FE3FF', 0.50, 0.55, -1), ('#FFC46B', 0.40, 0.42, 1)):
            offB = 0.03 * S + 0.42 * trail_w * tt; offC = 0.05 * S * (0.4 + tt)
            Q = P + nrm_ * (off_ * lerp(offB, offC, wc))[:, None]
            wB_ = ampB * (1 - tt) ** 1.1 * (0.35 + 0.65 * smoothstep(0.0, 0.05, tt)); wC_ = ampC * (1 - tt) ** 1.4
            lay = splat(H, W, Q[:, 0], Q[:, 1], hexlin(colr)[None] * lerp(wB_, wC_, wc)[:, None])
            for (sb, wb), (sc_, wcc) in zip(((1.3 * k + 0.5, 1.6), (7 * k, 2.0), (26 * k, 1.4)), ((0.9 * k + 0.4, 1.5), (5 * k, 1.5), (18 * k, 1.0))):
                E += gblur(lay, lerp(sb, sc_, wc)) * f32(lerp(wb, wcc, wc))
        if wc < 1:                                      # frames.glyph_trail along the first 60 %
            Pg = P[: int(len(P) * 0.6)]; scg = k * S / 380 * 2.2
            L = np.zeros((H, W), np.float32)
            for (kf, jx, jy, sz, rot, ch) in GTRAIL:
                kk = int(len(Pg) * kf); x, y = Pg[kk]; x += jx * scg; y += jy * scg
                size = sz * scg + 3; fade = 1 - kk / len(Pg) / 0.45
                DV.put_glyph(L, DV.glyph_atlas()[1].index(ch), x, y, size * 64 / 50, -rot, (0.3 * fade + 0.05) * (1 - wc))
            E += gblur(L, 0.6)[..., None] * C('#FFD49A')
    # sparks behind the bird (bird_ots: 18 + 10 S / 200 of them)
    pv = np.array([-dv[1], dv[0]]); nsp = 18 + 10 * S / 200
    for kk, (nrm_, uu, sg, gold, a) in enumerate(SPARKS):
        w_ = float(np.clip(nsp - kk, 0, 1))
        if w_ <= 0: break
        p = bc + pv * nrm_ * S - dv * uu * S
        add_gauss(E, p[0], p[1], sg * k + 0.3, hexlin('#FFD49A' if gold else '#9FEFFF'), a * w_)
    return E

def top_pose(cam, P, fw, up, t):
    """F6b / F6c draw a top view: the previz tilts the body 32° into the screen (BETA, for its polygon bird); here its back faces
    the lens and the heading stays (until the landing, where the previz levels the body itself)"""
    w = 1.0 - sstep(35.4, 35.9, t)
    V = (P - cam.pos) / np.linalg.norm(P - cam.pos)
    f2 = fw - (fw @ V) * V; f2 = f2 / np.linalg.norm(f2)
    fw2 = fw * (1 - w) + f2 * w; up2 = up * (1 - w) + (-V) * w
    return fw2 / np.linalg.norm(fw2), up2 / np.linalg.norm(up2)
BIRD_ENV = FC.env_get('paint', key_cam=(-0.45, 0.55, 0.70), amb_sky=0.35, key_amp=0.8, glow_belly=FC.am_m * 0.10, glow_back=FC.cy_l * 0.12)
def bird(hdr, cam, t, k):
    """the 3D kingfisher (previz pose, F6b's light), its halos under it (bird_paste) -> coverage"""
    P, fw, up, spread, scale = bird_at(t)
    if scale < 0.01: return np.zeros(hdr.shape[:2], np.float32)
    fw, up = top_pose(cam, P, fw, up, t)
    pose = FC.Pose(P, fw, up, scale)
    bs = gblur(hdr, 4 * k); rm = gblur(hdr, 6 * k).mean(-1) / 20.0
    rig = dict(spread=spread, tv=FC.top_view(cam, pose))
    out, cov, win = FC.render_bird(cam, pose, rig, BIRD_ENV, hdr, bs, rm, NS=4)
    _, S, _, _ = bird_screen(cam, t)
    halo = gblur(cov, 0.06 * S + 1)[..., None] * C('#7FE3FF') * f32(0.12) + gblur(cov, 0.22 * S + 2)[..., None] * C('#5FD3E8') * f32(0.05)
    hdr[:] = out + halo * (f32(1) - cov[..., None])
    return cov

# ======================================================================== r30 续 19 (step ④): the cut (29.9–30.11 s) inside a bank of cloud
# final30_well whips down (the previz: pitch -5 -> -28 deg, 120 deg/s); a bank of moonlit cloud rides up from below with the whip (mode 0) and
# covers the frame by ~29.96 s; the descent's first frames punch through it from the vanishing point (mode 1, 30.03–30.11 s: the previz's
# cut curve). Both draw the same glow and its texture fades out deep inside, so the camera switch happens under a plain, even cover.
CUT_C = (0.50, 0.52)                                     # the glow's centre (frame fractions): the shaft / the vanishing point are near it
CUT_LT, CUT_DK = ('#C6CCEE', 0.14), ('#5A6298', 0.24)    # its centre / its edges (HDR): about L* 50 / 30 after the finish
CUT_OPEN = (30.03, 30.11)
def cut_rho_h(t): return lerp(-0.45, 1.6, sstep(*CUT_OPEN, t))     # the hole's radius (the iris's metric) in the descent
def cut_zoom(t): return 1.0 / (1.0 - 0.8 * min(max((t - TC) / 0.11, 0.0), 1.0))
def cut_cover(hdr, k, mode, S=0.0, YF=0.0, vp=(0.0, 0.0), t=TC):
    """mode 0 (the well): the bank lies below the front YF (layer px; the layer has moved up S px since, streaked up the frame);
    mode 1 (the descent): the cover with a hole about vp opening (its texture zooms out). Composited over hdr in place -> alpha"""
    H, W = hdr.shape[:2]
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32); px = xs + f32(0.5); py = ys + f32(0.5)
    if mode == 0:
        fx, fy, sv = px, py + f32(S), 2.0                     # billows a little taller than wide (the motion blur streaks them)
        e0 = (fy - f32(YF)) / f32(H)
    else:
        z = f32(cut_zoom(t)); fx = f32(vp[0]) + (px - f32(vp[0])) / z; fy = f32(vp[1]) + (py - f32(vp[1])) / z; sv = 1.0
        nx = (px - f32(vp[0])) / f32(W / 2); ny = (py - f32(vp[1])) / f32(H / 2)
        e0 = np.sqrt((nx * f32(IR_KX)) ** 2 + (ny * f32(IR_KY)) ** 2) / f32(math.sqrt(2)) - f32(cut_rho_h(t))
    def nz(name, per): return bilw(tile(name), fx / f32(per * k) * f32(64), fy / f32(per * k * sv) * f32(64))
    nb = np.tanh(f32(1.3) * nz('ir_big', 500.0)); nm = np.tanh(nz('ir_mid', 200.0))
    e = e0 + f32(0.12) * nb + f32(0.035) * nm
    a = smoothstep(f32(-0.03), f32(0.16), e)
    veil = f32(0.40) * smoothstep(f32(-0.30), f32(-0.03), e) * (f32(1) - a) * np.clip(f32(0.2) + f32(0.9) * np.tanh(f32(1.3) * nz('ir_nr', 400.0)), 0, 1)
    al = np.clip(a + veil, 0, 1)
    rr = ((px - f32(CUT_C[0] * W)) / f32(W / 2)) ** 2 + ((py - f32(CUT_C[1] * H)) / f32(H / 2)) ** 2
    g = np.exp(-rr / f32(0.9))[..., None]
    base = C(CUT_DK[0]) * f32(CUT_DK[1]) * (f32(1) - g) + C(CUT_LT[0]) * f32(CUT_LT[1]) * g
    tex = np.clip(f32(0.5) + f32(0.5) * np.tanh(f32(1.2) * nz('ir_mid', 380.0)), 0, 1)
    at = f32(0.36) * (f32(1) - smoothstep(f32(0.15), f32(0.6), e))
    col = base * ((f32(1) - f32(0.5) * at + at * tex) * (f32(1) + f32(0.35) * smoothstep(f32(0.12), f32(0.0), e)))[..., None]
    hdr[:] = hdr * (f32(1) - al[..., None]) + col * al[..., None]
    return al

# ======================================================================== a sub-frame, a frame
STAGES = ['ground', 'world', 'life', 'fire', 'foot', 'beam', 'rays', 'trail', 'iris', 'bird', 'all']
def frame_hdr(t, ss=1.0, verbose=False, stop=None):
    W, H = int(1920 * ss), int(1080 * ss); k = W / 1920; t0 = time.time()
    cam = cam_at(t, W, H)
    hdr, G = world(cam, verbose, stop='ground' if stop == 'ground' else None, t=t)
    if stop in ('ground', 'world'): return hdr, cam
    pond_life(hdr, cam, G, t, k)
    if stop == 'life': return hdr, cam
    campfire(hdr, cam, k)
    if stop == 'fire': return hdr, cam
    footprints(hdr, cam, G)
    if stop == 'foot': return hdr, cam
    beam_volume(hdr, cam, G, lerp(25.0, 35.0, lod_star(t)), amp=1.0 - EASE['beam'] * ease(t))
    if stop == 'beam': return hdr, cam
    vp = vpoint(cam); bc, S, dv, _ = bird_screen(cam, t)
    ra = rays_amp(t)
    if ra > 0: god_rays(hdr, vp, math.degrees(math.atan2(bc[1] - vp[1], bc[0] - vp[0])), k, ra)
    if stop == 'rays': return hdr, cam
    E = trail_layer(cam, t, k); hdr += E
    if stop == 'trail': return hdr, cam
    if t < IRIS_END:
        zA, zB = iris_zoom(t); al = iris(hdr, vp, k, zA, zB)
        hdr += E * (f32(0.55) * al)[..., None]
    if stop == 'iris': return hdr, cam
    bird(hdr, cam, t, k)
    if stop == 'bird': return hdr, cam
    if t < CUT_OPEN[1]: cut_cover(hdr, k, 1, vp=vp, t=t)          # 30.0–30.11 s: out of the cloud bank that hid the cut
    if verbose: print('  %.3f done %.1fs' % (t, time.time() - t0), flush=True)
    return hdr, cam
def sub_times(t, n=MB_N): return [t + (2 * kk - (n - 1)) * SHUTTER / (2 * n) for kk in range(n)] if n > 1 else [t]
BG_TOP, BG_BOT = '#07061A', '#0A1418'
def _bgk(h, k):
    v = [int(round(int(h[i:i + 2], 16) * k)) for i in (1, 3, 5)]; return '#%02X%02X%02X' % tuple(v)
def post(hdr, grain=0.012, seed=6, t=T0):
    """F6b / F6c's finish; 33.4–35.3 s its background lift eases to F7's black (bg x (1 - e), rounded to 8 bits as hexs reads it)"""
    k = 1.0 - EASE['bg'] * ease(t)
    return finish(bloom(hdr, 0.8), bg_top=_bgk(BG_TOP, k), bg_bot=_bgk(BG_BOT, k), vignette=0.3, grain=grain, seed=seed)
def top_display(t, ss, sub, grain):
    """final30_top.ref's display (F7's post + words) at t, before it is saved"""
    import final30_top as FT
    acc = None
    for tk in FT.FU.sub_times(t, sub):
        h, cov, cm, S = FT.frame_f7(tk, ss); acc = h if acc is None else acc + h
    h7 = acc / max(sub, 1); cm = FT.CamM(FT.cam_uw(t, int(1920 * ss), int(1080 * ss))); S = FT.beats(t)
    return FT.labels(FT.post_f7(h7, ss, grain, int(round(t * 60))), cm, S)
def ref(t, ss=1.0, sub=MB_N, verbose=True, tag=''):
    os.makedirs(OUTD, exist_ok=True); t0 = time.time()
    acc = None
    for ts in sub_times(t, sub):
        h, _ = frame_hdr(max(ts, TC), ss, verbose=verbose)
        acc = h if acc is None else acc + h
    acc = acc / f32(sub)
    sfx = ('' if sub == MB_N else '_mb%d' % sub) + tag
    p = os.path.join(OUTD, 'c_%06.3f%s.png' % (t, sfx))
    w = xf_w(t)
    for grain, path in ((0.0, p.replace('.png', '_nograin.png')), (0.012, p)):
        d = post(acc, grain, int(round(t * 60)), t=t)
        if w > 0: d = top_display(t, ss, sub, grain) * f32(w) + d * f32(1 - w)      # 35.3–36.0 s: into the top-down stretch
        save(d, path)
    np.save(p.replace('.png', '_hdr.npy'), acc)
    if verbose: print('%.3f -> %s  %.1fs' % (t, p, time.time() - t0), flush=True)
    return acc

# ======================================================================== export for the GPU (cloudframe.ts)
EXPD = os.path.join(PUB, 'ch2final', 'cloud')
TILE_ORDER = {256: [n for n in TILES if TILES[n][0] == 256], 128: [n for n in TILES if TILES[n][0] == 128]}
def cmd_export(json_only=False):
    import gzip
    os.makedirs(EXPD, exist_ok=True)
    B = baked(); L = lumps(); hdrs = []
    def wbin(name, arr):
        a_ = np.ascontiguousarray(arr.astype(np.float32)); h_, w_ = a_.shape[:2]; c_ = 1 if a_.ndim == 2 else a_.shape[2]
        if not json_only:
            with gzip.open(os.path.join(EXPD, name + '.bin.gz'), 'wb', compresslevel=6) as fh: fh.write(a_.tobytes())
        hdrs.append(dict(name=name, w=w_, h=h_, c=c_, dtype='f32')); print('  %s %d x %d x %d' % (name, w_, h_, c_), flush=True)
    wbin('hbs', B['HBS']); wbin('d', B['D'])
    wbin('t256', np.concatenate([tile(n) for n in TILE_ORDER[256]], 0)); wbin('t128', np.concatenate([tile(n) for n in TILE_ORDER[128]], 0))
    wbin('lumps', np.concatenate(L['m'], 0)); wbin('big', np.concatenate(L['b'], 0))
    rt = np.zeros((3, max(N for _, _, N, _ in RAY_T)), np.float32)
    for i, (_, _, N, v) in enumerate(RAY_T): rt[i, :N] = v[:N]
    wbin('raytab', rt)
    i1 = int(round((36.3 - SCN['t0']) * SCN['fps_samples']))
    J = dict(
        tex=hdrs, T0=T0, T1=T1, TC=TC, T_S=T_S, mb=dict(n=MB_N, shutter=SHUTTER), t0=SCN['t0'], hz=SCN['fps_samples'], row_i0=I_TC,
        cam=[SCN['cam'][i] for i in range(I_TC, i1 + 1)], bird=[SCN['bird'][i] for i in range(I_TC, i1 + 1)],
        bk=dict(x0=BK['x0'], z0=BK['z0'], dH=BK_H, dD=BK_D), tiles={str(k): v for k, v in TILE_ORDER.items()},
        tile_n={n: TILES[n][0] for n in TILES}, lumps=dict(n=len(L['m']), N=L['m'][0].shape[0], texel=L['texel']), big=dict(n=len(L['b']), N=L['b'][0].shape[0]),
        HC=HCv.tolist(), DB=DBEAM.tolist(), DBV=np.asarray(F7.DB, float).tolist(), A_G=float(A_G), L_KEY=L_KEY.tolist(), CEIL=CEIL, S_CL=S_CL,
        RB_TOP=RB_TOP, RB_BOT=RB_BOT, HMAX=HMAX, HOLE_PH=[list(p) for p in HOLE_PH], HOLE_R0=HOLE_R0,
        RAY_T=[[res, w, N] for res, w, N, _ in RAY_T], IRIS_PH=[list(p) for p in IRIS_PH], IR_K=[IR_KX, IR_KY], IR_Z0=list(IR_Z0), IRIS_END=IRIS_END,
        drops=[list(d_) for d_ in _iris_drops(1.0)], V_RIDE=V_RIDE.tolist(), LT_TAIL=LT_TAIL, NT_TRAIL=NT_TRAIL, DTAU=DTAU,
        EASE=EASE, EASE_T=list(EASE_T), XF_T=list(XF_T), BG=[BG_TOP, BG_BOT],
        leaves=dict(x=LX.tolist(), z=LZ.tolist(), r=LR.tolist(), lum=LLUM.tolist(), q=LQ.tolist(), nd=NDIR.tolist(), ent=ENT.astype(int).tolist(),
                    bud=BUD.astype(int).tolist(), dT=DT.tolist(), h={str(k): LH[k].tolist() for k in (1, 2, 3, 5, 6, 7, 11, 12)}),
        edges=[list(e) for e in EDGES], HOP_A=HOP_A, ARM_AURA=F8.ARM_AURA,
        ff={('star' if s else 'glow'): dict(p=FF[s][0].tolist(), a=FF[s][1].tolist()) for s in (False, True)},
        foot=FOOT.tolist(), fire=FIRE.tolist(), fire_sp=[list(x) for x in FIRE_SP],
        sparks=[[n_, u_, s_, int(g_), a_] for (n_, u_, s_, g_, a_) in SPARKS],
        gtrail=[[kf, jx, jy, sz, rot, __import__('final30_dive').glyph_atlas()[1].index(ch)] for (kf, jx, jy, sz, rot, ch) in GTRAIL],
        bird_env={k: (np.asarray(v).tolist() if not isinstance(v, (int, float)) else v) for k, v in BIRD_ENV.items() if v is not None},
    )
    json.dump(J, open(os.path.join(EXPD, 'cloud.json'), 'w'), separators=(',', ':'))
    print('export ->', EXPD)

if __name__ == '__main__':
    a = sys.argv[1:]
    ss = float(a[a.index('--ss') + 1]) if '--ss' in a else 1.0
    sub = int(a[a.index('--sub') + 1]) if '--sub' in a else MB_N
    skip = {a.index(f) + 1 for f in ('--ss', '--sub') if f in a}
    ts = [float(x) for j, x in enumerate(a[1:], 1) if j not in skip and not x.startswith('--') and re.match(r'^-?[0-9.]+$', x)]
    if a and a[0] == 'bake': bake()
    elif a and a[0] == 'export': cmd_export('json' in a)            # python final30_cloud.py export json: cloud.json only
    elif a and a[0] == 'ref':
        for t in ts: ref(t, ss, sub=sub)
    elif a and a[0] == 'stage':
        h, _ = frame_hdr(ts[0], ss, verbose=True, stop=a[2]); os.makedirs(OUTD, exist_ok=True)
        np.save(os.path.join(OUTD, 'stage_%06.3f_%s.npy' % (ts[0], a[2])), h.astype(np.float32)); print('stage', a[2], h.shape)
