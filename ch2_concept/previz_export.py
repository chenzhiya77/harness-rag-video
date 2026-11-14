# previz_export.py — scene + camera / bird paths for the ch2 26–58 s three.js previz (Remotion: Ch2Previz)
# units: world units u (1 u = 0.39 m), y up.  Output -> harness-rag-opening/public/ch2previz/
# r26: `python previz_export.py sky` writes only the 6–26 s files (sky.json, galaxy.bin, cloud_h.bin) from m15.py and leaves
# scene.json untouched (re-exporting it on Windows flips last digits, see README); 26–58 s keeps coming from scene.json.
# r28: `python previz_export.py ret` writes only ret.json (57–62.2 s, the return, from m28.py); scene.json / sky.json untouched.
import sys, os, math, json
SKY = 'sky' in sys.argv[1:]
RET = 'ret' in sys.argv[1:]
sys.argv = ['x']
os.chdir('/data/ch2_concept'); sys.path.insert(0, '/data/ch2_concept')

def export_sky(OUT):
    """6–26 s (星云段): camera / planet / #02 rows at 60 Hz in galaxy units gu (core.py's frame), a galaxy sample, the F5 cloud sea"""
    import numpy as np, struct
    import m15 as M
    from core import build_galaxy, hexs
    from clouds import make_heightfield
    def quat(r, u, f):                         # three.js camera: X = r, Y = u, Z = -f
        m = np.stack([r, u, -f], 1); tr = m[0, 0] + m[1, 1] + m[2, 2]
        if tr > 0:
            s = 0.5 / math.sqrt(tr + 1.0); q = [(m[2, 1] - m[1, 2]) * s, (m[0, 2] - m[2, 0]) * s, (m[1, 0] - m[0, 1]) * s, 0.25 / s]
        elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
            s = 2.0 * math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]); q = [0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s]
        elif m[1, 1] > m[2, 2]:
            s = 2.0 * math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]); q = [(m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s]
        else:
            s = 2.0 * math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]); q = [(m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s, (m[1, 0] - m[0, 1]) / s]
        q = np.array(q); return q / np.linalg.norm(q)
    r4 = lambda v, n=4: [round(float(x), n) for x in v]
    ts = np.round(np.arange(M.T0, M.TE + 1e-9, 1 / 60), 6)
    cam, planet, m02y = [], [], []
    for t in ts:
        s = M.state(t)
        cam.append(r4(s['C']) + r4(quat(s['r'], s['u'], s['f']), 6) + [round(s['vf'], 3), round(float(M.vf2mm(s['vf'])), 1)])
        planet.append(r4(s['P']) + [round(M.planet_scale(t), 4)] + r4(M.ring_normal(t), 5))
        m02y.append(round(float(M.meteor(t)[1]), 4))
    # HUD model (10 Hz): camera distance to the cluster / speed / pitch, planet distance / share of the frame width
    C = np.array([c[:3] for c in cam]); Pp = np.array([p[:3] for p in planet])
    spd = np.linalg.norm(np.gradient(C, 1 / 60, axis=0), axis=1); k10 = np.arange(0, len(ts), 6)
    pit = [math.degrees(math.asin(M.state(t)['f'][1])) for t in ts]
    dP = np.linalg.norm(Pp - C, axis=1); F_ = 540 / np.tan(np.radians(np.array([c[7] for c in cam]) / 2))
    share = np.where(np.array([p[3] for p in planet]) > 0.02, 100 * 2 * M.R * F_ / dP / 1920, 0)
    model = dict(t=[round(float(t), 3) for t in ts[k10]], cam_dT=r4(np.linalg.norm(C - M.T, axis=1)[k10], 2), cam_v=r4(spd[k10], 2),
                 pitch=r4(np.array(pit)[k10], 2), planet_d=r4(dP[k10], 3), share=r4(share[k10], 2))
    # galaxy sample: ~250k of the 0.89 M stars (luminosity scaled up to keep the light), plus every star near the camera's path
    # from 13.4 s to F3 (the swoop past the branch's sheet, into arm 0 and out: the parallax of 穿过旋臂) and all 64 cluster stars; 16k gas
    G = build_galaxy(); rng = np.random.default_rng(26)
    sp, sc, sl = G['sp'], G['sc'], G['sl']; n = len(sp); ntc = len(G['tcs'])
    near = np.zeros(n, bool)
    for t in np.arange(13.4, M.T_F3, 0.05):
        c = M.state(t)['C']; near |= np.sum((sp - c) ** 2, 1) < 6.0 ** 2
    keep = (rng.random(n) < 250_000 / n) | near; keep[-ntc:] = True
    lum = sl * np.where(near | (np.arange(n) >= n - ntc), 1.0, n / 250_000.0)
    srgb = lambda c: np.clip(np.power(np.clip(c, 0, None) / np.maximum(c.max(1, keepdims=True), 1e-6), 1 / 2.2), 0, 1)
    gk = rng.random(len(G['gp'])) < 16_000 / len(G['gp']); gk[-1800:] = True               # keep the cluster's gold gas
    gl = G['gl'] * np.where(np.arange(len(gk)) >= len(gk) - 1800, 1.0, len(gk) / 16_000.0)
    ns, ng = int(keep.sum()), int(gk.sum())
    with open(OUT + '/galaxy.bin', 'wb') as fo:
        fo.write(struct.pack('<4sII', b'GAL1', ns, ng))
        fo.write(sp[keep].astype('<f4').tobytes()); fo.write((srgb(sc[keep]) * 255 + 0.5).astype(np.uint8).tobytes())
        fo.write(lum[keep].astype('<f4').tobytes())
        fo.write(G['gp'][gk].astype('<f4').tobytes()); fo.write((srgb(G['gc'][gk]) * 255 + 0.5).astype(np.uint8).tobytes())
        fo.write(gl[gk].astype('<f4').tobytes()); fo.write(G['gs'][gk].astype('<f4').tobytes())
    # F5's cloud sea (clouds.make_heightfield, 64 x 64 tile), scaled so the camera is as high above it at 25.0 s as F5's camera
    # (3.4 above the highest cloud), the highest dome under the crash point (#02's fall line) at the crash height
    hf = make_heightfield(); h = hf['h']; NH = 256; k = h.shape[0] // NH
    hs = h.reshape(NH, k, NH, k).mean((1, 3)).astype(np.float32)
    sc_cl = (M.cam_y(M.T_F5) - M.Y_CLOUD) / 3.4
    iz, ix = np.unravel_index(int(np.argmax(hs)), hs.shape); texel = hf['L'] / NH * sc_cl
    cloud = dict(N=NH, size=round(hf['L'] * sc_cl, 3), x0=round(float(M.P02[0] - (ix + 0.5) * texel), 3), z0=round(float(M.P02[2] - (iz + 0.5) * texel), 3),
                 y0=round(float(M.Y_CLOUD - hs.max() * sc_cl), 3), scale=round(float(sc_cl), 4))
    hs.astype('<f4').tofile(OUT + '/cloud_h.bin')
    # foreground dust around the camera path (parallax), and the 10 choreographed fly-by stars
    dust = []
    for _ in range(1600):
        t = rng.uniform(M.T0, M.T_F3); s = M.state(t); a = rng.uniform(0, 2 * math.pi); rr = rng.uniform(0.35, 3.0)
        q = s['C'] + s['f'] * rng.uniform(-2.0, 12.0) + rr * (math.cos(a) * s['r'] + math.sin(a) * s['u'])
        if np.linalg.norm(q - s['P']) > 0.8: dust.append(r4(q, 3))
    keys = {k_: getattr(M, k_) for k_ in ('T0', 'TE', 'T_DOT', 'T_FORM', 'T_NEAR', 'T_SWING', 'T_GAL', 'T_ECL0', 'T_ECL', 'T_ECL1', 'T_F1', 'T_PULL', 'T_X1', 'T_X2', 'T_X3', 'T_LOW', 'T_F2', 'T_OUT', 'T_BRK0', 'T_BRK1', 'T_F3',
                                         'T_GRAZE', 'T_SIL', 'T_HIT', 'SLO0', 'SLO1', 'T_OPEN0', 'T_OPEN1', 'T_REF0', 'T_REF1', 'T_F4',
                                         'T_HOLD0', 'T_HOLD1', 'T_HEAVY', 'T_DROP', 'T_F5', 'T_CRASH', 'T_FL0', 'T_FLP', 'T_FL1')}
    tau = [round(float(M.tau(t)), 4) for t in ts]
    sky = dict(units='gu', t0=M.T0, t1=M.TE, fps_samples=60, keys=keys, R=M.R, ring=[round(M.RING_IN, 4), round(M.RING_OUT, 4)],
               T=r4(M.T), core=[0, 0, 0], p02=r4(M.P02), p07=r4(M.P07), g07=r4(M.G07), hit=r4(M.HIT), p0=r4(M.P0),
               moon=r4(M.moon_dir(), 5), moon_d=3.8, cloud=cloud, y_cloud=round(M.Y_CLOUD, 3),
               cam=cam, planet=planet, m02y=m02y, tau=tau, model=model,
               fly=[[round(t, 3)] + r4(p, 3) for t, p in M.FLY], dust=dust,
               question='唐僧西行时，差点渴死在哪儿？', ring_text='唐僧西行时，差点渴死在哪儿？ · ',
               chunk=dict(id='#02', body='出玉门关后，玄奘独行穿越莫贺延碛，四夜五日滴水未进。', src='#02 · 玄奘西行 › 一、出玉门关', sim='相似度 0.91 · Top-1',
                          pairs=[[6, 10, 17, 25, 1.0], [11, 13, 12, 16, 1.0], [0, 2, 6, 8, 0.45]]),
               p07_label='#07 · 0.87 · Top-2')
    json.dump(sky, open(OUT + '/sky.json', 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
    print('sky: %d rows, galaxy %d stars (%d near the arm path) + %d gas, cloud tile %.0f gu (x%.2f), %d dust; sky.json %d KB, galaxy.bin %d KB' % (
        len(ts), ns, int(near.sum()), ng, cloud['size'], sc_cl, len(dust), os.path.getsize(OUT + '/sky.json') // 1024, os.path.getsize(OUT + '/galaxy.bin') // 1024))

def export_ret(OUT):
    """57–62.2 s (回程): camera / bead rows at 60 Hz -- 57.0–60.6 s in previz world units u (m8's frame mapped as for 40–58 s; 57.0–58.0
    re-shapes m8's last second so the camera no longer comes to rest at 58.0), 60.6–62.2 s in galaxy units gu (the nebula) -- plus the
    cloud base and its well mouth, #02 / #07 reeled in, the eye window, wisps, and the HUD model"""
    import numpy as np
    import m28 as R
    import m8 as M8
    MU = R.MU
    SW, LW, UP = np.array([M8.FSH, 0.0, M8.FSL]), np.array([M8.RSH, 0.0, M8.RSL]), np.array([0.0, 1.0, 0.0])
    v8 = lambda d: d[0] * SW + d[1] * LW + d[2] * UP          # m8 (s, l, y) -> world, component-wise (left-handed, as for 40–58 s)
    w8 = lambda p: v8(p) / MU                                 # T_W is the world origin
    def quat(r, u, f):                                        # three.js camera: X = r, Y = u, Z = -f
        m = np.stack([r, u, -f], 1); tr = m[0, 0] + m[1, 1] + m[2, 2]
        if tr > 0:
            s = 0.5 / math.sqrt(tr + 1.0); q = [(m[2, 1] - m[1, 2]) * s, (m[0, 2] - m[2, 0]) * s, (m[1, 0] - m[0, 1]) * s, 0.25 / s]
        elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
            s = 2.0 * math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]); q = [0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s]
        elif m[1, 1] > m[2, 2]:
            s = 2.0 * math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]); q = [(m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s]
        else:
            s = 2.0 * math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]); q = [(m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s, (m[1, 0] - m[0, 1]) / s]
        q = np.array(q); return q / np.linalg.norm(q)
    r4 = lambda v, n=4: [round(float(x), n) for x in v]
    ts = np.round(np.arange(R.T57, R.TOUT + 1e-9, 1 / 60), 6)
    earth_cam, earth_bead, neb_cam, neb_bead, s02, s07 = [], [], [], [], [], []
    hud = dict(t=[], d=[], v=[], pitch=[], bead_px=[], win=[], alt=[])
    prevC = None
    for t in ts:
        if t < R.TCL:
            s = R.earth_state(t)
            r, u, f = v8(s['r']), v8(s['u']), v8(s['f'])
            earth_cam.append(r4(w8(s['C'])) + r4(quat(r, u, f), 6) + [round(s['vf'], 4), int(round(float(M8.vf2mm(s['vf']))))])
            earth_bead.append(r4(w8(s['B'])) + [round(s['rb'] / MU, 4)])
        else:
            C = R.neb_cam(t)[0]; f, rr = R.F_NEB, R.R_NEB; u = np.cross(rr, f)
            neb_cam.append(r4(C) + r4(quat(rr, u, f), 6) + [round(R.VF_NEB, 4), round(float(M8.vf2mm(R.VF_NEB)), 1)])
            neb_bead.append(r4(R.neb_bead(t)[0]) + [R.R_BN])
            for lst, w in ((s02, 2), (s07, 7)):
                p, uu = R.neb_star(t, w); lst.append(r4(p[0]) + [round(float(uu[0]), 4)])
    # HUD model (10 Hz): distance to the next window, speed, pitch, the bead's screen radius, the next window's share of the frame height
    for t in np.round(np.arange(R.T57, R.TOUT + 1e-9, 0.1), 3):
        if t < R.TCL:
            s = R.earth_state(t); C = s['C']; h = 1e-3
            v = float(np.linalg.norm(R.earth_state(min(t + h, R.TCL - 1e-6))['C'] - R.earth_state(max(t - h, R.T57))['C']) / (2 * h))
            d = -C[2] if C[2] < 0 else max(0.0, R.MOUTH[2] - C[2]) / max(1e-3, s['f'][2])
            F = 540 / math.tan(math.radians(s['vf'] / 2)); bpx = (s['rb'] * F / max(np.linalg.norm(s['B'] - C), 1e-3)) * 1920 / 1920
            hud['alt'].append(round(float(C[2]), 3)); hud['pitch'].append(round(math.degrees(math.asin(max(-1, min(1, s['f'][2])))), 2))
            hud['win'].append(round(100 * R.earth_window_share(s), 1))
        else:
            D = float(R.neb_D(t)); h = 1e-3; v = float((R.neb_D(t - h) - R.neb_D(t + h)) / (2 * h)) if t > R.TCL + h else float(D * R.RA_NEB)
            d = D; bpx = float(R.neb_bead_px(t)); hud['alt'].append(round(float(R.YW - D), 3)); hud['pitch'].append(90.0)
            hud['win'].append(round(100 * float(R.window_share(t)), 1))
        hud['t'].append(float(t)); hud['d'].append(round(float(d), 3)); hud['v'].append(round(v, 2)); hud['bead_px'].append(round(float(bpx), 1))
    # the cloud base around the well's mouth (world u): an annulus seen from below, and wisps in the throat; the nebula's cloud-sea wisps (gu)
    rng = np.random.default_rng(28)
    HC = w8(R.MOUTH); BEAMw = v8(R.BEAM)
    wisps = []
    for k in range(90):
        a = rng.uniform(0, 2 * math.pi); rr_ = rng.uniform(2.0, 26.0) / MU; along = rng.uniform(-40.0, 34.0) / MU
        e1 = np.cross(BEAMw, [0, 0, 1.0]); e1 /= np.linalg.norm(e1); e2 = np.cross(BEAMw, e1)
        p = HC + BEAMw * along + rr_ * (math.cos(a) * e1 + math.sin(a) * e2)
        wisps.append(r4(p, 2) + [round(rng.uniform(3.0, 11.0) / MU, 2), round(rng.uniform(0.35, 0.8), 3)])
    puffs = []
    for k in range(110):
        a = rng.uniform(0, 2 * math.pi); rr_ = rng.uniform(0.4, 3.2); y = rng.uniform(R.Y_CLOUD - 2.5, R.Y_CLOUD + 6.0)
        puffs.append(r4([R.AXIS[0] + rr_ * math.cos(a), y, R.AXIS[1] + rr_ * math.sin(a)], 3) + [round(rng.uniform(0.5, 1.6), 3), round(rng.uniform(0.35, 0.8), 3)])
    # r28 detail: near stars around the nebula line, drawn as streaks along the camera's motion (星拉成放射线); thicker in the disk's
    # star layer the line crosses at 61.36 s; colour index 0 white, 1 blue, 2 lavender, 3 amber
    streak = []
    for k in range(2600):
        a = rng.uniform(0, 2 * math.pi); rr_ = 0.25 + 7.0 * rng.random() ** 1.6
        y = rng.normal(0.0, 0.9) if k < 1100 else rng.uniform(R.Y_CLOUD + 1.0, R.YW - 1.5)
        streak.append(r4([R.AXIS[0] + rr_ * math.cos(a), y, R.AXIS[1] + rr_ * math.sin(a)], 3) + [round(rng.uniform(0.25, 1.0), 3), int(rng.choice(4, p=[0.45, 0.25, 0.22, 0.08]))])
    keys = {k_: round(float(getattr(R, k_)), 4) for k_ in ('T57', 'T572', 'T58', 'T_IN', 'T_LOCK', 'TBR', 'TCL', 'TF10', 'T_LEAD', 'T_DARK0', 'T_DARK', 'TOUT')}
    keys.update(R02a=R.R02[0], R02b=R.R02[1], R07a=R.R07[0], R07b=R.R07[1])
    ret = dict(t0=R.T57, t1=R.TOUT, fps_samples=60, keys=keys, phases=[[a, b, s_] for a, b, s_ in R.PH],
               earth=dict(t0=R.T57, cam=earth_cam, bead=earth_bead, hole=r4(w8(R.HOLE)), breach=r4(w8(R.BREACH)),
                          deck=dict(hc=r4(HC, 3), beam=r4(BEAMw, 6), ceil=R.CEIL_U, r_hole=round(R.R_MOUTH / MU, 3), r_out=round(R.R_MOUTH / MU * 3.0, 3)),
                          wisps=wisps, mu=MU),
               neb=dict(t0=R.TCL, cam=neb_cam, bead=neb_bead, s02=s02, s07=s07, r_small=R.R_SMALL,
                        window=dict(c=r4([R.AXIS[0], R.YW, R.AXIS[1]]), r=r4(R.R_NEB, 6), u=r4(np.cross(R.R_NEB, R.F_NEB), 6), ea=R.EA, eb=round(R.EB, 4)),
                        puffs=puffs, streak=streak, p02=r4(R.P02), p07=r4(R.P07)),
               hud=hud)
    json.dump(ret, open(OUT + '/ret.json', 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
    print('ret: %d earth rows (57.0–%.2f s), %d nebula rows; ret.json %d KB' % (len(earth_cam), R.TCL - 1 / 60, len(neb_cam), os.path.getsize(OUT + '/ret.json') // 1024))
    c0 = np.array(earth_cam[0]); print('  57.0 camera row: %s' % c0[:7])

if SKY:
    os.makedirs('/data/harness-rag-opening/public/ch2previz', exist_ok=True)
    export_sky('/data/harness-rag-opening/public/ch2previz'); sys.exit(0)
if RET:
    os.makedirs('/data/harness-rag-opening/public/ch2previz', exist_ok=True)
    export_ret('/data/harness-rag-opening/public/ch2previz'); sys.exit(0)

import numpy as np
from math import exp, log
import frames8 as F8
from frames8 import *
import frames6 as F6, bendpond as BP
from frames6 import _ts
from geo7 import solve_B, DB, HC, CEIL, M_PER_U

OUT = '/data/harness-rag-opening/public/ch2previz'
os.makedirs(OUT, exist_ok=True)
W, H = 1920, 1080
camB, Bb = solve_B(1 / 9, 0.30 * W, 0.72 * H, 28.0, W, H)
_, camC = cams7(1.0)
F8.install((camB, camC))
U_ = M_PER_U

# ------------------------------------------------------------------ v5 (round 17): 「玄奘」 stands, the 潭 is deep
# 「玄奘」 is a standing leaf 1.05 m above the water (= m8.LEAF_H, uw9r); the bird lands on top of it, its centre 0.15 m
# above the leaf (= m8 Y0).  The 潭 floor is dug to −4.6 m (= m8.DEPTH, the uw9 hall): bendpond's shallow shelf (−1.2 m)
# is kept for the first 6 m off the shore, then the bank drops to −4.6 m by 16 m off the shore; along the arms the dig
# fades out between 40 and 110 m of arc length.  The shelf is untouched, so the land heights and the shore line (and
# everything sketch8 / dune10 read from terrain_h.bin) stay bit-identical.  Only the previz terrain changes: the concept
# frames keep bendpond.terrain().  Keep these in step with m8.py.
LEAF_H_M, STEM_R_M, BED_M, SHELF_M, BANK_M = 1.05, 0.058, 4.6, 6.0, 10.0
Y_LAND = (LEAF_H_M + 0.15) / U_
def deepen(x, z, h, d):
    """previz pond bed (u): bendpond's bed, with the 潭 (|arc| < 40 m) dug to −BED_M beyond the shore shelf"""
    a = BP.curvi(x, z, True)[3]
    dig = smoothstep(-SHELF_M / U_, -(SHELF_M + BANK_M) / U_, d) * smoothstep(110.0, 40.0, a)
    return np.where(d < 0, h + (-BED_M / U_ - h) * dig, h)

# ------------------------------------------------------------------ motion model (same code as curve7.py)
_src = open('curve7.py').read()
exec(_src[_src.index('def pchip'):_src.index('# ------------------------------------------------------------------ figure')].split('t = np.linspace(T0, TE, 1400)')[0])
kB = ([TC, T1, 31.8, T3, 33.9, TB, 35.2, TE], [-72.9, -73.0, -74.4, -76.0, -84.5, -90.0, -90.0, -90.0])
pitch_k = lambda t: float(pchip(*kB, [t])[0])

# ------------------------------------------------------------------ v3 (33.8–36 s): the camera follows the bird down
# The F6c brake is kept (90 -> 45 m/s in 0.4 s); its deceleration tapers to zero by 33.9, then the camera HOLDS ~42 m/s
# and dives with the bird (perceived push r = v/h climbs 0.44 -> 1.1 /s as the ground comes up), and both decelerate into
# the landing at 36.0.  The camera stops at 20 m (was 45 m) and pushes in slowly at constant r to F7 (14 m @ 40.0).
_cam_h7, _cam_v7 = cam_h, cam_v
TF_, TT_, H36 = T3 + 0.4, 0.1, 20.0
RE_ = log(H36 / _cam_h7(TE)) / (TE - TL)                 # constant push rate 36 -> 40 s
VEND = RE_ * H36
_h0, _v0 = _cam_h7(TF_), _cam_v7(TF_)
_a0 = (_cam_v7(TF_ + 1e-4) - _cam_v7(TF_ - 1e-4)) / 2e-4  # brake deceleration left at 33.8 (m/s^2, < 0)
VH = _v0 + 0.5 * _a0 * TT_                               # hold speed after the taper
def _vfun(t, td):
    if t <= TF_ + TT_: s = t - TF_; return _v0 + _a0 * s - 0.5 * _a0 * s * s / TT_
    if t <= td: return VH
    x = min(max((t - td) / (TL - td), 0.0), 1.0); return VEND + (VH - VEND) * (1 - x * x * (3 - 2 * x))
_tt = np.linspace(TF_, TL, 4401)
def _drop(td):
    vv = np.array([_vfun(x, td) for x in _tt]); return vv, np.concatenate([[0], np.cumsum((vv[1:] + vv[:-1]) / 2 * np.diff(_tt))])
_lo, _hi = TF_ + TT_, TL - 0.05
for _ in range(60):
    TD = (_lo + _hi) / 2; _vv, _D = _drop(TD)
    if _h0 - _D[-1] > H36: _lo = TD                      # still too high at 36.0 -> start decelerating later
    else: _hi = TD
TD = (_lo + _hi) / 2; _vv, _D = _drop(TD); _hh = _h0 - _D
def cam_h(t):
    if t <= TF_: return _cam_h7(t)
    if t >= TL: return H36 * exp(-RE_ * (t - TL))
    return float(np.interp(t, _tt, _hh))
def cam_v(t):
    if t <= TF_: return _cam_v7(t)
    if t >= TL: return RE_ * cam_h(t)
    return float(np.interp(t, _tt, _vv))
print('v3 camera: hold %.1f m/s 33.9-%.2f, decel to %.2f m/s @36.0, alt %.1f m @36.0, %.1f m @40.0, push r %.3f/s'
      % (VH, TD, VEND, cam_h(TL), cam_h(TE), RE_))

# ------------------------------------------------------------------ v4 (26–30 s): slower fall inside the cloud
# At 135 mm (vfov 8.6 deg) the cloud wall is only ~120–135 m away, so 45 m/s streamed it past at ~2.3 frame heights/s.
# In the cloud the camera now falls at 20 m/s (~1 frame height/s) and picks up to 45 m/s during the tuck (29.6–30.0),
# which is what motivates the speed-up.  From the cut (30.0) on nothing changes; the start altitude drops 529 -> ~434 m.
V_CLOUD, T_TUCK = 20.0, 29.6
_cam_h3, _cam_v3 = cam_h, cam_v
H_TC = _cam_h3(TC)                                        # 349 m at the cut, unchanged
_DV, _TAU = V0 - V_CLOUD, TC - T_TUCK
def cam_h(t):
    if t >= TC: return _cam_h3(t)
    x = min(max((t - T_TUCK) / _TAU, 0.0), 1.0)           # smoothstep ramp 20 -> 45 m/s; integral of v from t to TC:
    return H_TC + V_CLOUD * (TC - t) + _DV * _TAU * (0.5 - x ** 3 + 0.5 * x ** 4)
def cam_v(t):
    if t >= TC: return _cam_v3(t)
    x = min(max((t - T_TUCK) / _TAU, 0.0), 1.0); return V_CLOUD + _DV * x * x * (3 - 2 * x)
print('v4 cloud: %.0f m/s, tuck ramp to %.0f m/s; alt %.1f m @26.0, %.1f m @29.6, %.1f m @30.0 (old start %.1f m)'
      % (V_CLOUD, cam_v(TC - 1e-6), cam_h(T0), cam_h(T_TUCK), cam_h(TC - 1e-9), _cam_h7(T0)))

def nrm(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
def sstep(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def sstep5(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * t * (t * (6 * t - 15) + 10)
def basis_from(f, up=(0, 1, 0), roll=0.0):
    f = nrm(f); r = nrm(np.cross(f, up)); u = np.cross(r, f)
    if roll:
        c, s = math.cos(math.radians(roll)), math.sin(math.radians(roll)); r, u = c * r + s * u, -s * r + c * u
    return r, u, f
def quat_from_basis(r, u, f):            # three.js camera: X = r, Y = u, Z = -f
    m = np.stack([r, u, -f], 1)
    tr = m[0, 0] + m[1, 1] + m[2, 2]
    if tr > 0:
        s = 0.5 / math.sqrt(tr + 1.0); w = 0.25 / s; x = (m[2, 1] - m[1, 2]) * s; y = (m[0, 2] - m[2, 0]) * s; z = (m[1, 0] - m[0, 1]) * s
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = 2.0 * math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]); w = (m[2, 1] - m[1, 2]) / s; x = 0.25 * s; y = (m[0, 1] + m[1, 0]) / s; z = (m[0, 2] + m[2, 0]) / s
    elif m[1, 1] > m[2, 2]:
        s = 2.0 * math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]); w = (m[0, 2] - m[2, 0]) / s; x = (m[0, 1] + m[1, 0]) / s; y = 0.25 * s; z = (m[1, 2] + m[2, 1]) / s
    else:
        s = 2.0 * math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]); w = (m[1, 0] - m[0, 1]) / s; x = (m[0, 2] + m[2, 0]) / s; y = (m[1, 2] + m[2, 1]) / s; z = 0.25 * s
    q = np.array([x, y, z, w]); return q / np.linalg.norm(q)
def slerp(q0, q1, a):
    d = float(np.dot(q0, q1))
    if d < 0: q1 = -q1; d = -d
    if d > 0.9995: q = q0 + a * (q1 - q0); return q / np.linalg.norm(q)
    th = math.acos(d); return (math.sin((1 - a) * th) * q0 + math.sin(a * th) * q1) / math.sin(th)
def q_to_basis(q):
    x, y, z, w = q
    m = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    return m[:, 0], m[:, 1], -m[:, 2]
def beam_at(y):                           # point on the moon beam (through the target) at height y
    return T_W + DB * (y / DB[1])

VF_A = math.degrees(2 * math.atan(10.125 / 135.0))     # 135 mm on the 16:9 full-frame crop
VF_B = VF                                              # 28 mm
HF_A = math.degrees(2 * math.atan(18.0 / 135.0))
hd = nrm([DB[0], DB[2]])
qB = quat_from_basis(camB.r, camB.u, camB.f); qC = quat_from_basis(camC.r, camC.u, camC.f)
pB = math.degrees(math.asin(camB.f[1])); pC = math.degrees(math.asin(camC.f[1]))
yB, yC = camB.pos[1], camC.pos[1]
OFF_B = Bb - camB.pos                                  # bird rides at a fixed offset until the brake

def rel_A(t):                                          # bird height relative to camera (m), in-cloud beats
    if t < 26.45: s = (t - 26.0) / 0.45; return -2.6 + 8.6 * (1 - s) ** 2
    if t < 27.6: return -2.6 + 0.8 * sstep(26.45, 27.6, t)
    if t < 29.6: return -1.8 + 0.12 * math.sin((t - 27.6) * 2.3)
    return -1.8 + 0.12 * math.sin(2.0 * 2.3) - 8.6 * ((t - 29.6) / 0.4) ** 2

def pose_A(t):
    orb = math.radians(-15.0) * (1 - sstep(26.0, 29.6, t))
    c, s = math.cos(orb), math.sin(orb); dh2 = np.array([c * hd[0] - s * hd[1], s * hd[0] + c * hd[1]])
    pit = -5.0 if t <= 29.6 else -5.0 - 27.0 * ((t - 29.6) / 0.4) ** 2
    dh_m = 30.0 - 15.0 * sstep(29.6, 30.0, t)
    yb = (cam_h(t) + rel_A(t)) / U_; Pb = beam_at(yb)
    yc = cam_h(t) / U_
    right_h = np.array([-dh2[1], dh2[0]])               # horizontal right of the view direction
    lat = (dh_m / U_) * math.tan(math.radians(0.045 * HF_A))
    cx = Pb[0] - dh2[0] * dh_m / U_ + right_h[0] * lat * 0; cz = Pb[2] - dh2[1] * dh_m / U_
    f = np.array([math.cos(math.radians(pit)) * dh2[0], math.sin(math.radians(pit)), math.cos(math.radians(pit)) * dh2[1]])
    shake = 0.05 * math.sin(t * 17.0) + 0.03 * math.sin(t * 29.0 + 1.3)
    r, u, f = basis_from(f, roll=shake)
    return np.array([cx, yc, cz]), r, u, f, VF_A, Pb, dh2

def h_u(t):
    if t <= T3: return yB + (cam_h(t) - cam_h(T1)) * (yB - yC) / (cam_h(T1) - cam_h(T3))
    return yC * cam_h(t) / cam_h(T3)
def line_pos(h):
    a = (yB - h) / (yB - yC); return camB.pos + a * (camC.pos - camB.pos)

# final top-down orientation: image-up turned ~20 deg; pick the sign that leaves the bird pointing up-right on screen
fC_h = nrm([camC.f[0], camC.f[2]])
BIRD_T3 = None
def top_quat(sign):
    a = math.radians(20.0 * sign); upv = np.array([math.cos(a) * fC_h[0] - math.sin(a) * fC_h[1], 0, math.sin(a) * fC_h[0] + math.cos(a) * fC_h[1]])
    f = np.array([0.0, -1.0, 0.0]); r = nrm(np.cross(f, upv)); u = np.cross(r, f)
    return quat_from_basis(r, u, f), r, u

def pose_BC(t):
    h = h_u(t)
    if t <= T3:
        P = line_pos(h)
        a = np.clip((pitch_k(t) - pB) / (pC - pB), 0, 1); q = slerp(qB, qC, a)
    else:
        PL = line_pos(h); PF = np.array([T_W[0], h, T_W[2]])
        w = sstep5(T3, TB + 0.6, t); P = PL + w * (PF - PL); P[1] = h
        a = np.clip((pitch_k(t) - pC) / (-90.0 - pC), 0, 1); q = slerp(qC, QF, a)
    r, u, f = q_to_basis(q)
    return P, r, u, f, VF_B

def bird_BC(t):
    if t <= T3:
        P, *_ = pose_BC(t); return P + OFF_B
    b3 = pose_BC(T3)[0] + OFF_B
    if t >= TL: return np.array([T_W[0], Y_LAND, T_W[2]])
    hb = bird_h(t) / U_ * (b3[1] / (bird_h(T3) / U_))
    a = 1 - hb / b3[1]
    P = b3 + a * (np.array([T_W[0], Y_LAND, T_W[2]]) - b3); P[1] = max(hb, Y_LAND); return P

# choose the yaw sign
b3 = pose_BC(T3)[0] + OFF_B; land_dir = nrm([T_W[0] - b3[0], T_W[2] - b3[2]])
best = None
for sg in (1, -1):
    q, r, u = top_quat(sg)
    ang = math.degrees(math.atan2(float(np.dot([land_dir[0], 0, land_dir[1]], r)), float(np.dot([land_dir[0], 0, land_dir[1]], u))))  # + = clockwise from up
    if best is None or abs(ang - 30) < abs(best[1] - 30): best = (sg, ang, q)
YAW_SIGN, LAND_ANG, QF = best
print('yaw sign', YAW_SIGN, 'bird heading on screen at landing %.0f deg from up' % LAND_ANG)

# ------------------------------------------------------------------ bird after the cut: rides, then peels off in SCREEN space
# v2: the bird no longer turns a corner at T3.  It rides the camera until T_S, then its on-screen position eases from the
# shoulder to the target leaf (40 % of the way at F6c 33.4 s, as drawn) while its depth eases from 10 m to the leaf.
T_S = 32.6
T_LAND = np.array([T_W[0], Y_LAND, T_W[2]])                # v5: on top of the standing leaf
def cam_M(t):
    P, r, u, f, vf = pose_BC(t); return P, np.stack([r, u, -f], 1), vf
def sig(L): return np.array([L[0] / -L[2], L[1] / -L[2]]), -L[2]
L_RIDE3 = cam_M(T3)[1].T @ OFF_B
def ride_local(t):
    return cam_M(t)[1].T @ OFF_B if t <= T3 else L_RIDE3
def hermite(ts_, ps, ms, t):
    if t <= ts_[0]: return ps[0]
    if t >= ts_[-1]: return ps[-1]
    k = max(i for i in range(len(ts_) - 1) if ts_[i] <= t)
    h = ts_[k + 1] - ts_[k]; s = (t - ts_[k]) / h
    return ((2 * s**3 - 3 * s**2 + 1) * ps[k] + (s**3 - 2 * s**2 + s) * h * ms[k]
            + (-2 * s**3 + 3 * s**2) * ps[k + 1] + (s**3 - s**2) * h * ms[k + 1])
# v3: slower screen convergence after F6c so the bird keeps gliding toward the leaf (frame centre) until it lands
E_T, E_P, E_M = [T_S, T3, 35.0, TL], [0.0, 0.40, 0.75, 1.0], [0.0, 0.55, 0.30, 0.0]
e_sc = lambda t: hermite(E_T, E_P, E_M, t)
# depth from the bird's own altitude profile (no braking with the camera): rides at the camera's speed until T_S,
# pulls ahead to 100 m/s by F6c (depth ratio 1.4 there, as drawn), then decelerates to touch the leaf at TL with v = 0
def ray_w(t, s):
    P, M, vf = cam_M(t); return P, M @ nrm([s[0], s[1], -1.0])
def scr_b(t):
    P, M, vf = cam_M(t); sr = sig(ride_local(t))[0]; st = sig(M.T @ (T_LAND - P))[0]
    return sr + e_sc(t) * (st - sr)
_dS = 1.0 / 240
yS = (cam_M(T_S)[0] + OFF_B)[1]
vS = ((cam_M(T_S + _dS)[0] + OFF_B)[1] - (cam_M(T_S - _dS)[0] + OFF_B)[1]) / (2 * _dS)
_P3, _r3 = ray_w(T3, scr_b(T3))
_d3 = 1.4 * np.linalg.norm(L_RIDE3)
y3 = _P3[1] + _r3[1] * _d3
V3 = -100.0 / U_
HB = ([T_S, T3, TL], [yS, y3, T_LAND[1]], [vS, V3, 0.0])
print('bird alt: %.1f m @%.1f (v %.0f m/s) -> %.1f m @F6c (v %.0f) -> leaf @%.1f' % (yS * U_, T_S, vS * U_, y3 * U_, V3 * U_, TL))
# v3: after F6c the bird's altitude is tied to the camera's: gap = camera alt - bird alt grows 15 -> 22.5 m while the camera
# brakes (the bird pulls ahead), then is held ~20 m (bird ~6 % of frame width) through the dive and the landing
_dhu = lambda t: (h_u(t + 1e-4) - h_u(t - 1e-4)) / 2e-4
G1_ = 20.0 / U_
GK = ([T3, 34.2, TD, TL], [_P3[1] - y3, G1_, G1_, h_u(TL) - T_LAND[1]], [_dhu(T3 + 2e-4) - V3, 0.0, 0.0, _dhu(TL - 2e-4)])
def bird_alt(t):
    if t <= T3: return hermite(*HB, t)
    if t >= TL: return T_LAND[1]
    return max(h_u(t) - hermite(*GK, t), T_LAND[1])          # v5: never below the leaf top (0.2 mm dip at 35.98)
def bird_sep(t):
    P, ry = ray_w(t, scr_b(t)); hb = bird_alt(t)
    return P + ry * (hb - P[1]) / ry[1]
def bird_BC2(t):
    if t >= TL: return T_LAND.copy()
    if t <= T_S: P, M, vf = cam_M(t); return P + OFF_B
    return bird_sep(t)

# ------------------------------------------------------------------ sample paths
FPS_S = 60
ts = np.round(np.arange(T0, TE + 1e-9, 1.0 / FPS_S), 6)
cam_rows, bird_rows = [], []
BETA = math.radians(32.0)          # body tilted 32 deg into the screen: reads as a profile, as drawn in F6b / F6c
prev_sd = None
for t in ts:
    if t < TC:
        P, r, u, f, vf, Pb, dh2 = pose_A(t); lens = 135
        # bird: head right-up while forming / riding, rotating into the dive during the tuck
        fwdA = nrm(0.95 * r + 0.30 * np.array([0, 1, 0]))
        tuck = sstep(29.6, 29.95, t)
        fb = nrm((1 - tuck) * fwdA + tuck * DB)
        dors = nrm(np.array([0, 1, 0]) * (1 - tuck) + (-f) * 0.6 + tuck * (-np.array([dh2[0], 0, dh2[1]])))
        if t < 26.45: spread, scale = 1.0, 0.0
        elif t < 27.6: spread, scale = 1.0, sstep(26.45, 26.95, t)
        elif t < 29.6: spread, scale = 1.0 - 0.55 * sstep(27.6, 28.2, t), 1.0
        else: spread, scale = 0.45 * (1 - sstep(29.6, 29.9, t)), 1.0
        BP_ = Pb
    else:
        P, r, u, f, vf = pose_BC(t); lens = 28
        M = np.stack([r, u, -f], 1)
        BP_ = bird_BC2(t)
        V = nrm(BP_ - P)
        sb = sig(M.T @ (BP_ - P))[0]; st = sig(M.T @ (T_LAND - P))[0]
        ds = st - sb
        if np.linalg.norm(ds) > 0.02 or prev_sd is None:
            sd = nrm(ds[0] * r + ds[1] * u); prev_sd = sd
        else: sd = prev_sd
        sd = nrm(sd - np.dot(sd, V) * V)
        fb = nrm(math.cos(BETA) * sd + math.sin(BETA) * V)
        dors = nrm(-V - np.dot(-V, fb) * fb)
        # landing: level the body, back up
        land_h = np.array([land_dir[0], 0, land_dir[1]])
        lv = sstep(TL - 0.45, TL - 0.02, t)
        fb = nrm((1 - lv) * fb + lv * land_h)
        dors = nrm((1 - lv) * dors + lv * np.array([0.0, 1.0, 0.0]))
        flare = sstep(TL - 0.32, TL - 0.05, t) * (1 - sstep(TL + 0.05, TL + 0.5, t))
        spread = max(0.35 - 0.2 * sstep(T_S, T3 + 0.4, t), flare) if t < TL + 0.05 else flare
        scale = 1.0
    cam_rows.append([round(float(v), 4) for v in P] + [round(float(v), 6) for v in quat_from_basis(r, u, f)] + [round(float(vf), 4), lens])
    dors = dors - np.dot(dors, fb) * fb
    rgt = nrm(np.cross(dors, fb)); dors = np.cross(fb, rgt)
    bird_rows.append([round(float(v), 4) for v in BP_] + [round(float(v), 5) for v in [*fb, *dors]] + [round(float(spread), 4), round(float(scale), 4)])

# path report: bird on screen + speed
def _scr(i):
    c = cam_rows[i]; b = bird_rows[i]; P = np.array(c[:3]); r, u, f = q_to_basis(np.array(c[3:7]))
    d = np.array(b[:3]) - P; z = np.dot(d, f); th = math.tan(math.radians(c[7] / 2))
    return 0.5 + 0.5 * np.dot(d, r) / z / (th * 16 / 9), 0.5 - 0.5 * np.dot(d, u) / z / th, np.linalg.norm(d) * U_
# bird silhouette size on screen: same geometry as world.ts (body, head, beak, tail, swept wings), bbox in % of frame width
_dirs = np.array([[math.cos(a) * math.sin(b), math.cos(b), math.sin(a) * math.sin(b)] for a in np.linspace(0, 2 * math.pi, 16, endpoint=False) for b in np.linspace(0.1, math.pi - 0.1, 9)])
_WING = np.array([[0, 0.42], [0.9, 0.38], [1.7, 0.18], [2.35, -0.12], [2.2, -0.42], [1.4, -0.62], [0.6, -0.72], [0, -0.55]])
def _bird_pts(spread):
    pts = [_dirs * [0.5, 0.42, 1.05], _dirs * 0.46 + [0, 0.08, 1.1], np.array([[0, 0.04, 2.475], [0, 0.04, 1.6]]),
           np.array([[sx, sy, sz] for sx in (-0.17, 0.17) for sy in (-0.01, 0.05) for sz in (-1.825, -0.875)])]
    for side in (1, -1):
        ay, az = side * (1 - spread) * 1.42, side * (-0.12 + 0.32 * spread)
        Ry = np.array([[math.cos(ay), 0, math.sin(ay)], [0, 1, 0], [-math.sin(ay), 0, math.cos(ay)]])
        Rz = np.array([[math.cos(az), -math.sin(az), 0], [math.sin(az), math.cos(az), 0], [0, 0, 1]])
        w = np.stack([_WING[:, 0] * side, np.zeros(len(_WING)), _WING[:, 1]], 1)
        pts.append((Ry @ Rz @ w.T).T + [side * 0.32, 0.16, 0.25])
    return np.concatenate(pts)
def bird_size(i):
    c = cam_rows[i]; b = bird_rows[i]; P = np.array(c[:3]); r, u, f = q_to_basis(np.array(c[3:7]))
    fb = np.array(b[3:6]); dr = np.array(b[6:9]); rg = nrm(np.cross(dr, fb))
    L = _bird_pts(b[9]) * b[10]; Wp = np.array(b[:3]) + L[:, :1] * rg + L[:, 1:2] * dr + L[:, 2:3] * fb
    d = Wp - P; z = d @ f; th = math.tan(math.radians(c[7] / 2))
    sx = 0.5 * (d @ r) / z / (th * 16 / 9); sy = 0.5 * (d @ u) / z / th * 9 / 16
    return 100 * max(sx.max() - sx.min(), sy.max() - sy.min())
for tt in (30.2, 32.0, 32.6, 33.0, 33.4, 33.6, 33.8, 34.0, 34.2, 34.6, 35.0, 35.2, 35.4, 35.6, 35.8, 36.0, 38.0, 40.0):
    i = int(round((tt - T0) * FPS_S)); sx, sy, dd = _scr(i)
    v = np.linalg.norm(np.array(bird_rows[min(i + 1, len(ts) - 1)][:3]) - np.array(bird_rows[i - 1][:3])) * FPS_S / 2 * U_
    print('  %.1f bird screen (%.3f, %.3f)  %.1f m from camera  size %.1f%%  bird speed %.0f m/s  bird alt %.1f m  cam alt %.1f m' % (tt, sx, sy, dd, bird_size(i), v, bird_rows[i][1] * U_, cam_rows[i][1] * U_))
_by = np.array([b[1] for b in bird_rows]); _i0 = int((TC - T0) * FPS_S) + 1
print('bird altitude monotone after the cut:', bool(np.all(np.diff(_by[_i0:]) <= 1e-6)))
# chart / readout model taken from the actual sampled paths (metres); descent speed by one-sided differences at the cut
M_CH = np.array([c[1] for c in cam_rows]) * U_; M_BH = _by * U_
M_CV = -np.gradient(M_CH, 1.0 / FPS_S)
_ic = int(np.searchsorted(ts, TC))                       # first sample after the cut
M_CV[_ic - 1] = -(M_CH[_ic - 1] - M_CH[_ic - 2]) * FPS_S; M_CV[_ic] = -(M_CH[_ic + 1] - M_CH[_ic]) * FPS_S
print('model v: %s' % ', '.join('%.1f:%.0f' % (tt, M_CV[int(round((tt - T0) * FPS_S))]) for tt in (29.9, 30.0, 30.2, 33.4, 33.8, 34.2, 35.2, 35.6, 36.0, 40.0)))

# ------------------------------------------------------------------ terrain (sinh-spaced grid, fine near the belly)
N = 400; EXT = 3000.0; K = 3.1
uu = np.linspace(-1, 1, N); A_ = EXT / math.sinh(K)
gx = (A_ * np.sinh(K * uu)).astype(np.float32); gz = (A_ * np.sinh(K * uu) - 60.0).astype(np.float32)
print('terrain spacing centre %.1f u, edge %.1f u' % (gx[N // 2] - gx[N // 2 - 1], gx[-1] - gx[-2]))
X, Z = np.meshgrid(gx, gz)
hgt = np.zeros_like(X, np.float32); dd = np.zeros_like(X, np.float32)
for i in range(0, N, 50):
    xs, zs = X[i:i + 50].astype(np.float64), Z[i:i + 50].astype(np.float64)
    h_, d_ = BP.terrain(xs, zs, with_d=True)
    hgt[i:i + 50] = deepen(xs, zs, h_, d_); dd[i:i + 50] = d_
wet = np.clip(1 - np.clip(dd, 0, None) / 6.0, 0, 1) * (dd > -0.5)
hgt.astype('<f4').tofile(OUT + '/terrain_h.bin')
(np.clip(wet, 0, 1) * 255).astype(np.uint8).tofile(OUT + '/terrain_wet.bin')
print('terrain h range', float(hgt.min()), float(hgt.max()))
_pb = lambda x, z: float(deepen(np.array([x]), np.array([z]), *[v for v in BP.terrain(np.array([x]), np.array([z]), with_d=True)])[0])
BED_TW = _pb(T_W[0], T_W[2])
_xa, _za = BP.at(np.array([150.0]), np.array([0.0]))
print('pond bed: %.2f m under 玄奘 (T_W), %.2f m on the arm centre line at 150 m' % (BED_TW * U_, _pb(float(_xa[0]), float(_za[0])) * U_))

# ------------------------------------------------------------------ leaves (same sampler as frames8.add_leaves8, no camera culling)
rng = np.random.default_rng(12)
dens0 = int(70000 / LS ** 2) / (2 * PHI * RC * WMAX)
nL = int(dens0 * F8._area_new())
LX, LZ, Ll = BP.water_samples(nL, lmax=F8.LMAX, seed=12)
dL = BP.pond_sd(LX, LZ)
f1 = _ts('lf1', LX, LZ, 140.0, 256, 3.4, 51, 2); f2 = _ts('lf2', LX, LZ, 90.0, 256, 3.2, 52, 3)
blobs = smoothstep(-0.35, 0.65, f1); chan = np.clip(1 - np.abs(f2) / 0.22, 0, 1) ** 2
dT = np.hypot(LX - T_W[0], LZ - T_W[2])
dens = np.clip(np.maximum(blobs * (1 - 0.9 * chan), smoothstep(52, 16, dT)), 0, 1)
dens *= smoothstep(-1.5, -9.0, dL)
wB = np.exp(-(np.abs(Ll) / 75.0) ** 2); dens *= F8.ARM_LEAF + (1 - F8.ARM_LEAF) * wB
acc = (dL < -1.5) & (rng.random(len(LX)) < dens * 0.70) & (dT > 3.2)
LX, LZ, dT = LX[acc], LZ[acc], dT[acc]
lr = rng.uniform(0.32, 0.55, len(LX)) * LS
LX = np.append(LX, T_W[0]); LZ = np.append(LZ, T_W[2]); dT = np.append(dT, 0.0); lr = np.append(lr, 0.60 * LS)
ent = (hash01(LX, LZ, 4) < 0.11) | (dT < 0.5)
bud = hash01(LX, LZ, 8) < 0.02 + 0.10 * smoothstep(110, 20, dT)
# relation graph (as add_pond_life8, without the visibility test)
idx = np.where(ent & (dT < 230.0))[0]
NX = np.stack([LX[idx], LZ[idx]], 1); i0 = int(np.argmin(dT[idx]))
Dm = np.hypot(NX[:, None, 0] - NX[None, :, 0], NX[:, None, 1] - NX[None, :, 1]); np.fill_diagonal(Dm, 1e9)
edges = set()
for i in range(len(idx)):
    for j in np.argsort(Dm[i])[: (5 if i == i0 else 2)]:
        if Dm[i, j] < (75 if i == i0 else 48): edges.add((min(i, j), max(i, j)))
from collections import deque
adj = {i: [] for i in range(len(idx))}
for (i, j) in edges: adj[i].append(j); adj[j].append(i)
hop = np.full(len(idx), 99); hop[i0] = 0; dq = deque([i0])
while dq:
    i = dq.popleft()
    for j in adj[i]:
        if hop[j] > hop[i] + 1: hop[j] = hop[i] + 1; dq.append(j)
E = [[int(idx[i]), int(idx[j]), int(min(hop[i], hop[j]))] for (i, j) in edges if min(hop[i], hop[j]) <= 5]
print('leaves', len(LX), 'entities', int(ent.sum()), 'edges', len(E))
# r25: open water at the 49.5 s entry point, as in F8w (it fell on leaves 87 and 57, 0.19 / 0.45 m from their centres).
# 87 (plain, a bud) keeps its number with r = 0, so it is not drawn and the numbers after it stay (F7 names 707 / 296 / 526 /
# 801 / 311); 57 (玉门关, an entity) moves 0.86 m to m8 (s, l) = (-3.48, -2.75) m, its rim 0.60 m clear of the entry point.
# Done after the graph, so 57 keeps its flags and edges.  Neither has a stem in the hall (both sit on the fish path).
assert abs(LX[87] + 13.19) < 0.006 and abs(LZ[87] - 3.11) < 0.006 and abs(LX[57] + 12.37) < 0.006 and abs(LZ[57] - 4.31) < 0.006
lr[87] = 0.0
LX[57], LZ[57] = -10.25, 4.93; dT[57] = math.hypot(LX[57] - T_W[0], LZ[57] - T_W[2])

# ------------------------------------------------------------------ clouds: well walls, wisps, base skirt (the iris at 30.2)
crng = np.random.default_rng(5)
CL = []          # x y z  sx sy  r g b  a  kind
def wall_r(y): return 230.0 + 0.20 * (y - CEIL)
psiA = math.atan2(hd[1], hd[0])
# v2: the wall is built as horizontal strata (terraces, as in F6a) of banks ~0.3-0.6 frame widths wide at 135 mm,
# so the 45 m/s descent reads as terraces streaming upwards (sx, sy are half sizes)
for layer, (dr, br, a0, dy) in enumerate(((0.0, 1.0, 0.92, 15.0), (55.0, 0.9, 0.8, 19.0), (130.0, 0.8, 0.7, 25.0))):
    y = 850.0 + crng.uniform(0, dy)
    while y < 1470.0:
        ang = psiA + math.radians(-44.0 + crng.uniform(0, 4))
        while ang < psiA + math.radians(26.0):
            R = wall_r(y) + dr + crng.normal(0, 5)
            c = beam_at(y)
            sx = crng.uniform(14.0, 32.0) * (1 + 0.25 * layer); sy = sx * crng.uniform(0.30, 0.42)
            # v4: colour keyed to time as before (the camera now spans 434 -> 362 m instead of 529 -> 367 m by 29.6)
            y_old = _cam_h7(T_TUCK) / U_ + (y - cam_h(T_TUCK) / U_) * (_cam_h7(T0) - _cam_h7(T_TUCK)) / (cam_h(T0) - cam_h(T_TUCK))
            cy = np.clip((y_old - 900.0) / 420.0, 0, 1)
            col = np.array([0.80, 0.81, 0.97]) * (0.62 + 0.38 * cy) * br
            col = col * (0.55 + 0.45 * cy) + np.array([0.30, 0.62, 0.70]) * (1 - cy) * 0.55
            CL.append([c[0] + R * math.cos(ang), y + crng.normal(0, 1.8), c[2] + R * math.sin(ang), sx, sy, *col, a0 * crng.uniform(0.85, 1.0), 0])
            ang += 1.25 * sx / R
        y += dy * crng.uniform(0.85, 1.15)
for k in range(320):                      # the rest of the wall, sparse (seen during the whip)
    y = crng.uniform(860.0, 1460.0); a = crng.uniform(0, 2 * math.pi); R = wall_r(y) + crng.uniform(0, 160)
    c = beam_at(y); sx = crng.uniform(30, 60)
    CL.append([c[0] + R * math.cos(a), y, c[2] + R * math.sin(a), sx, sx * 0.45, 0.62, 0.64, 0.80, 0.7, 0])
# near wisps along the in-cloud camera path (streaks: we fall past them)
def _veils_bird(row, t0=26.55, t1=27.6):   # v4: keep the bird clear while it forms (F6a window)
    Q = np.array(row[:3])
    for t in np.arange(t0, t1, 0.05):
        P, r, u, f, vf, Pb, dh2 = pose_A(t)
        zb = np.dot(Pb - P, f); d = Q - P; z = np.dot(d, f)
        if z <= 1 or z >= zb: continue
        x = np.dot(d, r) / z - np.dot(Pb - P, r) / zb; y = np.dot(d, u) / z - np.dot(Pb - P, u) / zb
        if abs(x) < 0.7 * row[3] / z + 2.5 / zb and abs(y) < 0.7 * row[4] / z + 2.0 / zb: return True
    return False
for k in range(70):
    t = crng.uniform(26.0, 29.9)
    P, r, u, f, vf, Pb, dh2 = pose_A(t)
    d = crng.uniform(14.0, 120.0); lat = crng.uniform(-1, 1) * d * 0.22; up_ = crng.uniform(-1, 1) * d * 0.10
    Q = P + f * d + r * lat + u * up_
    sx = crng.uniform(3.0, 9.0)
    row = [*Q, sx, sx * crng.uniform(2.5, 5.0), 0.86, 0.88, 1.0, crng.uniform(0.25, 0.5), 1]
    if k % 2 == 0 and not _veils_bird(row): CL.append(row)   # v4: path 2.2x shorter -> every other wisp (same density per metre)
# skirt hanging below the base around the dive line: the iris at 30.2, streaming outwards as we drop through
vax = camB.f
tmp = nrm(np.cross(vax, [0, 1, 0])); tmp2 = np.cross(tmp, vax)
for k in range(190):
    al = math.radians(crng.uniform(25.0, 46.0)); ph = crng.uniform(0, 2 * math.pi)
    dvec = math.cos(al) * vax + math.sin(al) * (math.cos(ph) * tmp + math.sin(ph) * tmp2)
    d = crng.uniform(30.0, 260.0)
    Q = camB.pos + 1.0 * np.array([0, 9.0 / U_ * 0.0, 0]) + dvec * d
    sx = d * math.tan(math.radians(crng.uniform(7.0, 13.0)))
    CL.append([*Q, sx, sx * crng.uniform(0.6, 1.0), 0.70, 0.72, 0.86, crng.uniform(0.35, 0.7), 2])
CL = np.array(CL, np.float32)
print('cloud sprites', len(CL))

# ------------------------------------------------------------------ v6 (40–58 s): F7 -> 弹射 -> 入水 -> F8a -> F8b, from m8
# 40–58 s comes straight from the m8 motion model (the same code curve8 / layout8 / sketch8 draw), appended to the 26–40 s
# rows (which stay bit-identical).  m8's local frame (s, l, y), metres: s toward the moon azimuth (26 deg), l to the right,
# y up from the water, origin = T_W.  (s, l, y) is left-handed in the previz world, so vectors are mapped component-wise.
import m8 as M8
T8 = M8.TE
ts8 = np.round(TE + np.arange(1, int(round((T8 - TE) * FPS_S)) + 1) / FPS_S, 6)
SW8, LW8, UP8 = np.array([M8.FSH, 0.0, M8.FSL]), np.array([M8.RSH, 0.0, M8.RSL]), np.array([0.0, 1.0, 0.0])
def v8(d):                                    # direction (s, l, y) -> world
    d = np.asarray(d, float); return d[..., :1] * SW8 + d[..., 1:2] * LW8 + d[..., 2:3] * UP8
def w8(p): return v8(p) / U_ + T_W           # point (s, l, y) m -> world u
def rotax(x, ax, th):                         # rotate x about the unit axis ax by th
    return x * math.cos(th) + np.cross(ax, x) * math.sin(th) + ax * np.dot(ax, x) * (1 - math.cos(th))
JD8 = v8([M8.JD[0], M8.JD[1], 0.0])           # v7: launch / dive direction (leaf -> entry point), world
KA8 = v8([-M8.JD[1], M8.JD[0], 0.0])          # leaf tilt axis: KA8 x JD8 = up, so a positive tilt lifts the +JD side
def r4(v, n=4): return [round(float(x), n) for x in v]
# camera
C8 = M8.cam_pos(ts8); PH8, PT8 = M8.cam_rot(ts8); VF8 = M8.vfov(ts8)
for k in range(len(ts8)):
    ph, th = math.radians(PH8[k]), math.radians(PT8[k])
    f = np.array([math.cos(th) * math.cos(ph), math.cos(th) * math.sin(ph), math.sin(th)])
    r = np.array([-math.sin(ph), math.cos(ph), 0.0]); u = np.cross(f, r)
    cam_rows.append(r4(w8(C8[k])) + r4(quat_from_basis(v8(r), v8(u), v8(f)), 6) + [round(float(VF8[k]), 4), int(round(M8.vf2mm(VF8[k])))])
# 「玄奘」 leaf: centre (v7: bends back against the launch direction JD, springs forward along it) and tilt about KA8
# (sketch8's slope, rest tilt eased in 43.6–45)
LS8, LY8 = M8.leaf_top(ts8); LC8 = M8.leaf_c(ts8)
TH8 = np.arctan(0.35 * (M8.LEAF_H - LY8) / 0.62 + 0.12 * sstep(43.6, 45.0, ts8))
leaf8 = [r4(w8(LC8[k])) + [round(float(TH8[k]), 5)] for k in range(len(ts8))]
# bird -> fish: position from m8; body along the story-time velocity (banked by the lift a - g), spread as sketch8
# r31: the attitude is worked out on the un-turned path and turned with the lens afterwards (m8.read_turn), so the fish does not
# face the sideways slide the reading turn gives it in the world
B8 = M8.bird_pos(ts8); TAU8 = M8.tau(ts8); hS = 0.004
Bm, Bp = M8.bird_pos(M8.untau(TAU8 - hS), turn=False), M8.bird_pos(M8.untau(TAU8 + hS), turn=False)
V8s = (Bp - Bm) / (2 * hS)
# r31「慢而不停」: over the top the velocity turns ~260 deg per second of story time (~50 deg/s on screen even at 0.2x), and a
# body that follows it like a weathervane pivots on the spot while it hardly moves.  Near the apex the target is the velocity
# direction averaged over +-SIG_ATT of story time (zero phase: level at the apex, as F8m), blended in by WA_ATT round TA
SIG_ATT, WA_ATT = 0.25, 0.45
_tg8 = np.arange(float(M8.tau(M8.TL)) + 0.02, float(M8.tau(M8.TENT)) - 0.02, 0.002)
_dg8 = M8.bird_pos(M8.untau(_tg8 + hS), turn=False) - M8.bird_pos(M8.untau(_tg8 - hS), turn=False)
_dg8 = _dg8 / np.linalg.norm(_dg8, axis=1, keepdims=True)
def att_target(T, d_raw):
    """the body's target direction (s, l, y) at story time T, from the raw velocity direction d_raw"""
    wa = math.exp(-((T - M8.TA) / WA_ATT) ** 4)
    if wa < 1e-4: return d_raw
    g = np.exp(-0.5 * ((_tg8 - T) / SIG_ATT) ** 2); d_s = (g[:, None] * _dg8).sum(0); d_s = d_s / np.linalg.norm(d_s)
    d = (1 - wa) * d_raw + wa * d_s; return d / np.linalg.norm(d)
fb40 = np.array(bird_rows[-1][3:6]); psi40 = math.atan2(fb40 @ LW8, fb40 @ SW8)
psiJ = math.atan2(M8.JD[1], M8.JD[0]); dpsi = (psiJ - psi40 + math.pi) % (2 * math.pi) - math.pi   # shortest turn
LAUNCH8 = nrm(v8([M8.VS0 * M8.JD[0], M8.VS0 * M8.JD[1], M8.VY0]))
print('v7 on the leaf: turns %.1f deg (%.1f -> %.1f) to face the launch / entry direction' % (
      math.degrees(dpsi), math.degrees(psi40), math.degrees(psi40 + dpsi)))
prev_f = prev_d = None
for k, t in enumerate(ts8):
    if t < M8.TL:                             # on the leaf: turns to face the launch direction (44–44.9), rides the leaf's tilt
        psi = psi40 + dpsi * float(sstep(44.0, 44.9, t))
        fb = rotax(math.cos(psi) * SW8 + math.sin(psi) * LW8, KA8, TH8[k]); dors = rotax(UP8, KA8, TH8[k])
        wl = 0.5 * float(sstep(M8.TP1, M8.TL, t))                     # the rebound already pitches it toward the launch
        fb = nrm((1 - wl) * fb + wl * LAUNCH8)
    else:
        uw_ = t > M8.TENT; sp_ = np.linalg.norm(V8s[k])
        v = v8(V8s[k] if uw_ or sp_ < 1e-9 else att_target(float(TAU8[k]), V8s[k] / sp_) * sp_)
        tgt = v / sp_ if sp_ > (0.08 if uw_ else 0.15) else prev_f
        fb = nrm(prev_f + (tgt - prev_f) * (1 - math.exp(-(1 / FPS_S) / (0.18 if uw_ else 0.035))))
        up_p = UP8 - np.dot(UP8, fb) * fb      # v7: one arc in one vertical plane -> no bank (the v6 wing-over is gone)
        dors = nrm(prev_d + (nrm(up_p) - prev_d) * (1 - math.exp(-(1 / FPS_S) / (0.2 if uw_ else 0.06))))
    prev_f, prev_d = fb, dors
    if t <= M8.TL: spread = 0.0
    elif t < M8.SM1: spread = (0.45 + 0.55 * (t - M8.TL) / (M8.SM1 - M8.TL)) * float(sstep(M8.TL - 0.02, M8.TL + 0.15, t))
    else: spread = (1.0 - 0.65 * float(sstep(M8.SM2, M8.SM3, t))) * (1.0 - float(sstep(49.0, 49.35, t)))   # v7: half-fold, then tuck
    bscale = 1.0 - float(sstep(49.60, 49.78, t)); fscale = float(sstep(49.95, 50.20, t))
    dors = dors - np.dot(dors, fb) * fb; rgt = nrm(np.cross(dors, fb)); dors = np.cross(fb, rgt)
    fo, do = fb, dors
    if M8.read_w(t) > 0:                      # r31: the fish turns with the lens (world vectors -> (s, l, y) -> turned -> world)
        tw_ = lambda q: v8(M8.read_turn(np.array([[q @ SW8, q @ LW8, q[1]]]), t, point=False)[0])
        fo, do = tw_(fb), tw_(dors)
    bird_rows.append(r4(w8(B8[k])) + r4([*fo, *do], 5) + [round(spread, 4), round(bscale, 4), round(fscale, 4)])
for row in bird_rows[:len(ts)]: row.append(0.0)                       # 12th value: fish scale (0 before 40 s)
# continuity at 40.0 (last 26–40 row vs first m8 row, 1/60 s later)
_c0, _c1 = np.array(cam_rows[len(ts) - 1]), np.array(cam_rows[len(ts)])
_vprev = (np.array(cam_rows[len(ts) - 1][:3]) - np.array(cam_rows[len(ts) - 2][:3])) * FPS_S * U_
_vnext = (_c1[:3] - _c0[:3]) * FPS_S * U_
print('v6 seam 40.0: cam v %s -> %s m/s, quat dot %.6f, vfov %.2f -> %.2f' % (np.round(_vprev, 3), np.round(_vnext, 3),
      abs(float(np.dot(_c0[3:7], _c1[3:7]))), _c0[7], _c1[7]))
# under water: other stems (the hall's pillars), other 藕 on the mud, 玄奘's 藕 + cut face, moon shafts, 牵丝, #02 / #07
LSm, LLm = M8.world2sl(LX * U_, LZ * U_)
_tc = np.arange(49.80, T8 + 1e-9, 1 / 240); _CP = M8.cam_pos(_tc); _FP = M8.bird_pos(np.arange(M8.TENT, T8 + 1e-9, 1 / 240), turn=False)   # r31: the hall's layout as v7's
def _seg_min(P0, P1, Q):                      # min distance from points Q to the segment P0 P1
    d = P1 - P0; a = np.clip(((Q - P0) @ d) / (d @ d), 0, 1); return float(np.min(np.linalg.norm(Q - (P0 + a[:, None] * d), axis=1)))
iXZ = int(np.argmin(dT))
stems, roots, nskip = [], [], 0
rr8 = np.random.default_rng(81)
AX8 = -M8.FACE_N; R0, R1 = M8.FACE, M8.FACE + AX8 * 2.6
for i in np.argsort(np.hypot(LSm + 4.5, LLm + 1.0)):
    if i == iXZ or np.hypot(LSm[i] + 4.5, LLm[i] + 1.0) > 22.0: continue
    P0 = np.array([LSm[i], LLm[i], 0.0]); P1 = np.array([LSm[i] - 0.15, LLm[i], -M8.DEPTH + 0.25])
    if _seg_min(P0, P1, _CP) < 0.45 or _seg_min(P0, P1, _FP) < 0.30: nskip += 1; continue
    stems.append(r4(w8(P0), 3) + r4(w8(P1), 3))
    if np.hypot(LSm[i] + 4.5, LLm[i] + 1.0) < 15.0:                 # its 藕, lying on the mud under the stem
        yaw = rr8.uniform(0, 2 * math.pi); Lr = rr8.uniform(1.4, 2.4); Rr = rr8.uniform(0.13, 0.19)
        ax = np.array([math.cos(yaw), math.sin(yaw), 0.0]); c0 = np.array([P1[0], P1[1], -M8.DEPTH + Rr]) + ax * rr8.uniform(-0.3, 0.3) * Lr
        Q0, Q1 = c0 - ax * Lr / 2, c0 + ax * Lr / 2
        if _seg_min(Q0, Q1, _CP) < 0.9 or _seg_min(Q0, Q1, _FP) < 0.5: continue
        if min(_seg_min(Q0, Q1, np.linspace(R0, R1, 40)), _seg_min(R0, R1, np.linspace(Q0, Q1, 40))) < 2 * (Rr + M8.FACE_R) + 0.15: continue
        roots.append(r4(w8(Q0), 3) + r4(w8(Q1), 3) + [round(Rr / U_, 3)])
print('v6 hall: %d stems (%d skipped near the camera / fish path), %d other 藕' % (len(stems), nskip, len(roots)))
Ld8 = np.array([-math.cos(math.radians(M8.EW)), 0.0, -math.sin(math.radians(M8.EW))])
shafts = []
for (ss, ll, w, a) in ((M8.FACE[0] + 0.6, M8.FACE[1], 0.42, 46), (-5.5, -1.6, 0.3, 22), (-1.0, 1.4, 0.26, 18), (-8.0, 0.8, 0.3, 16)):
    end = np.array([ss, ll, -M8.DEPTH + 0.3]); top = end - Ld8 * (end[2] / Ld8[2])      # top on the surface (sketch8 had the sign flipped)
    shafts.append(r4(w8(top), 3) + r4(w8(end), 3) + [round(w / U_, 3), round(a / 255, 3)])
threads, stars = [], []
for dl, ds in ((-0.25, 1.4), (0.3, 2.3)):
    P0 = M8.FACE + np.array([0.02, dl * 0.4, 0.05]); P1 = np.array([P0[0] + ds, P0[1] + dl * 3, -0.05])
    threads.append(r4(w8(P0), 3) + r4(w8(P1), 3)); stars.append(r4(v8(nrm(P1 - P0)), 5))
# 马灯 (the LLM): follows in at F8a, comes close for the reading (F8b), rises with the camera at the end
def _bp(t, x, y, d):
    c = M8.Cam(t, turn=False); D = c.f + ((x - 0.5) * c.W / c.F) * c.r - ((y - 0.5) * c.H / c.F) * c.u; return c.pos + d * nrm(D)
LA, LB = _bp(M8.TA8, 0.32, 0.21, 2.0), _bp(M8.TB8, 0.44, 0.11, 1.45)
LK = [(50.40, LA + [0.35, 0.25, 1.55]), (M8.TA8, LA), (52.4, LA + (LB - LA) * 0.55 + [0, 0, 0.25]), (M8.TB8, LB),
      (56.0, LB + [0.05, 0.0, 0.05]), (T8, LB + [0.35, 0.1, 0.85])]
_lt = [k[0] for k in LK]; _lp = np.array([k[1] for k in LK])
lant = [r4(w8(M8.read_turn(np.array([[float(M8.pchip(_lt, _lp[:, j], [t])[0]) for j in range(3)]]), t)[0]), 3)   # r31: turns with the lens
        + [round(float(sstep(50.4, 50.95, t)), 3)] for t in ts8]
# HUD model (10 Hz): camera height / speed, subject height / distance / share of the frame width
_k10 = np.arange(0, len(ts8) + 1, 6); _t10 = np.concatenate([[TE], ts8])[_k10]
_C = np.concatenate([[M8.cam_pos(np.array([TE]))[0]], C8]); _B = np.concatenate([[M8.bird_pos(np.array([TE]))[0]], B8])
_spd = np.linalg.norm(np.gradient(_C, 1.0 / FPS_S, axis=0), axis=1)
_vf = np.concatenate([[39.8], VF8]); _dd = np.linalg.norm(_B - _C, axis=1)
_tt = np.concatenate([[TE], ts8]); _Ls = np.where(_tt <= M8.TENT, M8.BIRD_L, M8.FISH_L)
_sh = 100 * _Ls * (540 / np.tan(np.radians(_vf / 2))) / (_dd * 1920)
model8 = dict(t=[round(float(t), 3) for t in _t10], cam_h=r4(_C[_k10, 2], 3), cam_v=r4(_spd[_k10], 3), bird_h=r4(_B[_k10, 2], 3),
              dist=r4(_dd[_k10], 3), share=r4(_sh[_k10], 2))
for tt in (40.0, 44.6, 45.55, 46.3, 47.3, 48.1, 49.5, 49.85, 51.0, 52.5, 54.0, 58.0):
    k = int(round((tt - TE) * FPS_S)); print('  %.2f cam (%.2f, %.2f, %+.2f) m  %.1f m/s  vfov %.1f  subject %.2f m  %.1f%% of the frame width' % (
        tt, *_C[k], _spd[k], _vf[k], _dd[k], _sh[k]))
keys8 = dict(TS0=M8.TS0, TB=M8.TB, TP0=M8.TP0, TP1=M8.TP1, TL=M8.TL, SM0=M8.SM0, SM1=M8.SM1, SM2=M8.SM2, SM3=M8.SM3, tA=round(M8.tA, 3),
             TW=M8.TW, TENT=M8.TENT, TCUT=M8.TCUT, TA8=M8.TA8, TB8=M8.TB8, TE=T8)
seg8 = dict(t0=TE, leaf=leaf8, lant=lant, moon=r4(v8(M8.MOON), 5), moon_uw=r4(v8(M8.MOON_UW), 5), moon_d=M8.MOON_D,
            snell=round(M8.SNELL, 3), neff=M8.NEFF, depth=round(M8.DEPTH / U_, 4), stem_base=r4(w8(M8.STEM_BASE), 4),
            face=r4(w8(M8.FACE), 4), face_n=r4(v8(M8.FACE_N), 5), face_r=round(M8.FACE_R / U_, 4), root_len=round(2.6 / U_, 4),
            stems=stems, roots=roots, shafts=shafts, threads=threads, stars=stars, bird_l=M8.BIRD_L, fish_l=M8.FISH_L,
            sw=r4(SW8, 6), lw=r4(LW8, 6), leaf_ax=r4(KA8, 6))

# ------------------------------------------------------------------ write
scene = dict(
    units='u', m_per_u=U_, t0=T0, t1=T8, fps_samples=FPS_S,
    keys=dict(TC=TC, T1=T1, T3=T3, TB=TB, TL=TL, TE=TE),
    T_W=T_W.tolist(), DB=DB.tolist(), ceil=CEIL, L_KEY=F6.L_KEY.tolist(), fire=F6.campfire_pos().tolist(),
    stand=dict(h=round(LEAF_H_M / U_, 4), r=round(0.60 * LS, 3), stem=round(STEM_R_M / U_, 4), base=round(BED_TW, 3)),
    grid=dict(N=N, x=[round(float(v), 3) for v in gx], z=[round(float(v), 3) for v in gz]),
    cam=cam_rows, bird=bird_rows,
    model=dict(t=[round(float(t), 3) for t in ts[::6]], cam_h=[round(float(v), 2) for v in M_CH[::6]],
               cam_v=[round(float(v), 2) for v in M_CV[::6]], bird_h=[round(float(v), 2) for v in M_BH[::6]]),
    leaves=dict(x=[round(float(v), 2) for v in LX], z=[round(float(v), 2) for v in LZ], r=[round(float(v), 2) for v in lr],
                ent=[int(v) for v in ent], bud=[int(v) for v in bud], dT=[round(float(v), 1) for v in dT]),
    edges=E, keys8=keys8, seg8=seg8, model8=model8,
    clouds=[[round(float(v), 3) for v in row] for row in CL],
)
json.dump(scene, open(OUT + '/scene.json', 'w'), separators=(',', ':'))
print('wrote', OUT, os.path.getsize(OUT + '/scene.json') // 1024, 'KB')
