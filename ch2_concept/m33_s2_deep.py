#!/usr/bin/env python3
"""
第 33 轮 · 第 3 步：S2 的深空层（Ch2Animatic32 的 s2deep；跟着 s2 的运动走）。全是星系那一套粒子（星 / 气 / 尘，galaxy.bin 同样的格式），
GPU 上接在星系的粒子后面、用同一支笔画（nebula.ts appendDeep），只是乘一个逐帧的权重（s2.json 每行的 deep：6.5–6.7 s 淡入，10.0–10.9 s
淡出，11.0 s 起是原来的 S3）。另外一遍很宽的光晕：画外的星系把光漏进来（GLOW，朝亮核方向，按角度衰减）。
  - 星流：一条从星系拖出来的星河，和星球的航线平行、在它右边约 13 gu、略低：追的时候往远处收成一条斜线（透视 = 纵深），贴身时在星球
    后面以每帧十几 px 往后流（远星不动、尘埃几十 px：视差的梯子）
  - 远处的星：3000 gu 外一整圈，亮度按幂律（大多数刚好看得见，少数亮），颜色照星系的星
  - 小星系：就是这个星系抽样、缩小、换个角度，放在 1100–1700 gu 外镜头会扫过的天上（五个）
  - 远星云带和暗尘带：2500 gu 外一条很淡的气带（星系的气的颜色），前面一点一条挡光的尘
用法：
  python m33_s2_deep.py preview 7.0 7.9 [--sc 0.5]   -> out25/tune/r32/s2/deep_prev_<t>.png（Python 参考：星系 + 深空层 + 光晕，不画星球）
  python m33_s2_deep.py export                       -> ../harness-rag-opening/public/ch2final/s2/deep.bin + s2.json 里的 deep / glow
"""
import json, math, os, sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import m33_s2 as S  # noqa: E402
from core import Cam, build_galaxy, hexlin, norm  # noqa: E402

PUB = os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2final', 's2')
TUNE = os.path.join(HERE, 'out25', 'tune', 'r32', 's2')
UP = np.array([0.0, 1.0, 0.0])
HZ0, SD0 = S.lframe(S.H0)
UPH = np.cross(SD0, S.H0)
GLOW = dict(amp=float(os.environ.get('GLOW_AMP', 0.022)), sig_deg=float(os.environ.get('GLOW_SIG', 70.0)), col='#8A80CC')      # the galaxy's light leaking in from off-frame (HDR, after exposure)


def hframe_dir(az, el):
    a, e = math.radians(az), math.radians(el)
    return norm(math.cos(e) * (math.cos(a) * HZ0 + math.sin(a) * SD0) + math.sin(e) * UP)


def deep_w(t):
    return S.sstep(S.TA, S.TA + 0.2, t) * (1 - S.sstep(9.5, 10.6, t))


TINTS_STAR = [hexlin(c) for c in ('#C9D2FF', '#E6E2FF', '#B8C4FF', '#FFE9D0', '#F4E2FF')]
TINTS_GAS = [hexlin(c) for c in ('#7E6CD8', '#B07CC8', '#8F7BE0', '#5C4FC0')]
TINTS_BAND = [hexlin(c) for c in ('#8A84B8', '#9C88B8', '#7E7AAE', '#A496C2')]     # the far band: greyer than the galaxy's gas


def _stars(rng, P, sl, n_tint_p=(0.32, 0.30, 0.20, 0.08, 0.10)):
    n = len(P); ci = rng.choice(len(TINTS_STAR), n, p=list(n_tint_p))
    col = np.array(TINTS_STAR, np.float32)[ci] * rng.uniform(0.85, 1.1, (n, 1)).astype(np.float32)
    return np.concatenate([P, col * sl[:, None]], 1).astype(np.float32)


def _gas(rng, P, gl, gs, tints=TINTS_GAS):
    n = len(P); ci = rng.integers(0, len(tints), n)
    col = np.array(tints, np.float32)[ci]
    return np.concatenate([P, col * gl[:, None], gs[:, None]], 1).astype(np.float32)


# ---------------------------------------------------------------- the stream
def stream(seed=7, n=26000, ng=2200):
    rng = np.random.default_rng(seed)
    Pm = S.planet(7.9)
    base = Pm + SD0 * 13.0 - UP * 2.5                         # beside the path, a little below
    s = np.sort(rng.uniform(-60.0, 130.0, n))
    bend = 0.0009 * (s - 20.0) ** 2                           # a gentle sweep away at both ends (a loop out of the galaxy, seen locally)
    c = base[None] + S.H0[None] * s[:, None] + SD0[None] * bend[:, None] - UP[None] * (0.004 * s)[:, None]
    rad = 1.1 + 0.012 * np.abs(s - 15.0)
    clump = 1.0 + 0.6 * np.sin(s * 0.21 + 1.3) * np.sin(s * 0.07)
    off = np.clip(rng.normal(0, 1, (n, 2)), -2.5, 2.5) * (rad * np.where(rng.random(n) < 0.22, 1.8, 1.0))[:, None] / np.maximum(clump, 0.75)[:, None]
    # (clipped: a gaussian tail divided by a thin clump put a few stars right in front of the lens -- 10 000 px streaks)
    P = c + off[:, :1] * SD0[None] + off[:, 1:] * UPH[None] * 0.6
    sl = (rng.pareto(1.7, n) + 1.0) * 0.012
    ug = rng.uniform(-60.0, 130.0, ng)
    cg = base[None] + S.H0[None] * ug[:, None] + SD0[None] * (0.0009 * (ug - 20.0) ** 2)[:, None]
    Pg = cg + rng.normal(0, 1, (ng, 3)) * (1.6 + 0.012 * np.abs(ug - 15.0))[:, None]
    return _stars(rng, P, sl), _gas(rng, Pg, np.full(ng, 0.0012, np.float32), (1.4 + 0.015 * np.abs(ug - 15.0)).astype(np.float32))


# ---------------------------------------------------------------- far stars
def far_stars(seed=12, n=7000, R=3000.0):
    rng = np.random.default_rng(seed)
    d = rng.normal(size=(n, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True)
    centre = S.state(8.4)['C']
    sl = np.minimum((rng.pareto(1.3, n) + 1.0) * float(os.environ.get('STAR_SL', 400.0)), 2.0e4)
    return _stars(rng, centre[None] + d * R, sl)


# ---------------------------------------------------------------- small far galaxies: this galaxy, sampled, scaled, turned
# (r33 「跟着它飞」: the lens no longer swings out to the planet's side, so the two placed for that sweep -- (82, -9) and (104, 14) --
#  were never on screen; moved to (56, -12) and (64, 14), where the new lens looks during the chase)
MINI = [(52.0, 19.0, 1300.0, 0.30, 55, 25), (56.0, -12.0, 1500.0, 0.26, 70, -40), (24.0, -13.0, 1150.0, 0.24, 35, 70),
        (-6.0, 15.0, 1700.0, 0.30, 78, 10), (64.0, 14.0, 1400.0, 0.22, 48, -15)]


def _rot(incl, roll):
    a, b = math.radians(incl), math.radians(roll)
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Rz = np.array([[math.cos(b), -math.sin(b), 0], [math.sin(b), math.cos(b), 0], [0, 0, 1]])
    return Rz @ Rx


def minis(G, seed=21, ns=30000, ng=2500, nd=2500, boost=float(os.environ.get('MINI_BOOST', 6.0))):
    rng = np.random.default_rng(seed)
    centre = S.state(8.4)['C']
    St, Ga, Du = [], [], []
    for (az, el, dist, sc, incl, roll) in MINI:
        pos = centre + hframe_dir(az, el) * dist
        Rm = _rot(incl, roll)
        i = rng.choice(len(G['sp']), ns, replace=False)
        P = (G['sp'][i] * sc) @ Rm.T + pos
        St.append(np.concatenate([P, G['sc'][i] * (G['sl'][i] * boost)[:, None]], 1))
        j = rng.choice(len(G['gp']), ng, replace=False)
        Ga.append(np.concatenate([(G['gp'][j] * sc) @ Rm.T + pos, G['gc'][j] * (G['gl'][j] * boost * 2.0)[:, None], (G['gs'][j] * sc)[:, None]], 1))
        k = rng.choice(len(G['dp']), nd, replace=False)
        ds = G['ds'][k] * sc
        Du.append(np.concatenate([(G['dp'][k] * sc) @ Rm.T + pos, (G['dm'][k] / ds ** 2 * 0.004)[:, None], ds[:, None]], 1))
    return np.concatenate(St).astype(np.float32), np.concatenate(Ga).astype(np.float32), np.concatenate(Du).astype(np.float32)


# ---------------------------------------------------------------- the far nebula band and its dark lane
LAT0 = float(os.environ.get('BAND_LAT0', 0.10))     # rad: the band lifted off its great circle, above the line of words in the chase


def band(seed=31, ng=34000, nd=9000, R=2500.0):
    rng = np.random.default_rng(seed)
    centre = S.state(8.4)['C']
    # a great circle through the sky the lens crosses (tilted ~25 deg), clumped
    nrm = norm(math.cos(math.radians(25)) * UP + math.sin(math.radians(25)) * norm(hframe_dir(60, 0) * -1 + hframe_dir(-30, 0)))
    e1 = norm(np.cross(nrm, HZ0)); e2 = np.cross(nrm, e1)
    th = rng.uniform(0, 2 * math.pi, ng)
    clump = 0.5 + 0.22 * np.sin(th * 3.0 + 0.7) + 0.16 * np.sin(th * 7.0 + 2.1) + 0.10 * np.sin(th * 17.0 + 0.4) + 0.06 * np.sin(th * 41.0 + 1.9)
    keep = rng.random(ng) < np.clip(clump, 0.05, 1) ** 1.6
    th = th[keep]
    lat = rng.normal(0, 0.040, len(th)) * np.where(rng.random(len(th)) < 0.3, 2.2, 1.0) + 0.012 * np.sin(th * 11.0 + 0.3) + LAT0
    d = np.cos(lat)[:, None] * (np.cos(th)[:, None] * e1 + np.sin(th)[:, None] * e2) + np.sin(lat)[:, None] * nrm
    Pg = centre + d * R * rng.uniform(0.95, 1.05, (len(th), 1))
    gs = np.exp(rng.uniform(math.log(10.0), math.log(55.0), len(th))).astype(np.float32)
    gl = (rng.uniform(0.5, 1.0, len(th)) * float(os.environ.get('BAND_GL', 5.2e4))).astype(np.float32)
    thd = rng.uniform(0, 2 * math.pi, nd)
    latd = rng.normal(0.010, 0.010, nd) + 0.012 * np.sin(thd * 11.0 + 0.3) + LAT0
    dd = np.cos(latd)[:, None] * (np.cos(thd)[:, None] * e1 + np.sin(thd)[:, None] * e2) + np.sin(latd)[:, None] * nrm
    Pd = centre + dd * R * 0.92
    ds = rng.uniform(12.0, 40.0, nd)
    dm = rng.uniform(0.6, 1.0, nd) * float(os.environ.get('BAND_DM', 2.0e8))
    return _gas(rng, Pg, gl, gs, TINTS_BAND), np.concatenate([Pd, (dm / ds ** 2 * 0.004)[:, None], ds[:, None]], 1).astype(np.float32)


def build(G=None):
    G = G or build_galaxy()
    s1, g1 = stream(); s2 = far_stars(); s3, g3, d3 = minis(G); g4, d4 = band()
    return np.concatenate([s1, s2, s3]), np.concatenate([g1, g3, g4]), np.concatenate([d3, d4])


# ---------------------------------------------------------------- Python preview (the film's galaxy renderer, galaxy + these with the frame's weight)
def preview(ts, sc=0.5):
    import final30_nebula as NB
    G = build_galaxy()
    st, ga, du = build(G)
    X = dict(sp=st[:, :3], sc=st[:, 3:6], sl=np.ones(len(st), np.float32), gp=ga[:, :3], gc=ga[:, 3:6], gl=np.ones(len(ga), np.float32),
             gs=ga[:, 6], dp=du[:, :3], dm=du[:, 3] * du[:, 4] ** 2 / 0.004, ds=du[:, 4])
    L = NB.look(11.0)
    W, H = int(1920 * sc), int(1080 * sc)
    for t in ts:
        s = S.state(t); s0 = S.state(t - 1 / 120)
        cam = Cam(s['C'], fwd=s['f'], up=s['u'], vfov=s['vf'], W=W, H=H); cam.r, cam.u, cam.f = s['r'], s['u'], s['f']
        cam0 = Cam(s0['C'], fwd=s0['f'], up=s0['u'], vfov=s0['vf'], W=W, H=H); cam0.r, cam0.u, cam0.f = s0['r'], s0['u'], s0['f']
        kw = dict(kappa=L['kappa'], gas_gain=L['gas_gain'], soft=L['soft'], znear=L['znear'], gas_near=L['gas_near'], star_near=L['star_near'], streak=(cam0, cam))
        hdr = NB.render_galaxy_e(G, cam, NB.edges(), star_gain=L['star_gain'], star_thin=L['star_thin'], **kw) * NB.expo(11.0)
        w = deep_w(t)
        hdr += NB.render_galaxy_e(X, cam, NB.edges(), star_gain=1.0, **kw) * NB.expo(11.0) * w
        # the glow
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        F = cam.F
        d = norm(-s['C'])
        rays = s['f'][None, None] + ((xx - W / 2) / F)[..., None] * s['r'][None, None] - ((yy - H / 2) / F)[..., None] * s['u'][None, None]
        rays /= np.linalg.norm(rays, axis=-1, keepdims=True)
        th = np.arccos(np.clip(rays @ d, -1, 1))
        hdr += (np.exp(-(th / math.radians(GLOW['sig_deg'])) ** 2) * GLOW['amp'] * w)[..., None] * hexlin(GLOW['col'])
        from core import bloom
        disp = NB.finish_ref(bloom(hdr), 8.0, grain=False, vignette=0.35, bgk=1.0)
        p = os.path.join(TUNE, f'deep_prev_{t:05.2f}.png')
        cv2.imwrite(p, cv2.cvtColor((np.clip(disp, 0, 1) * 255 + 0.5).astype(np.uint8), cv2.COLOR_RGB2BGR)); print(p, 'deep w', round(w, 3))


def export():
    st, ga, du = build()
    os.makedirs(PUB, exist_ok=True)
    p = os.path.join(PUB, 'deep.bin')
    with open(p, 'wb') as fo:
        fo.write(np.array([0x32474147, len(st), len(ga), len(du)], '<u4').tobytes())
        fo.write(st.astype('<f4').tobytes()); fo.write(ga.astype('<f4').tobytes()); fo.write(du.astype('<f4').tobytes())
    J = json.load(open(os.path.join(PUB, 's2.json'), encoding='utf-8'))
    for r in J['rows']:
        r['deep'] = round(deep_w(r['t']), 5)
    J['glow'] = dict(amp=GLOW['amp'], sig=math.radians(GLOW['sig_deg']), col=hexlin(GLOW['col']).tolist())
    json.dump(J, open(os.path.join(PUB, 's2.json'), 'w', encoding='utf-8'), separators=(',', ':'))
    print(p, len(st), 'stars', len(ga), 'gas', len(du), 'dust', os.path.getsize(p) >> 20, 'MB')


if __name__ == '__main__':
    if sys.argv[1] == 'preview':
        sc = float(sys.argv[sys.argv.index('--sc') + 1]) if '--sc' in sys.argv else 0.5
        args = sys.argv[2:]
        if '--sc' in args: i = args.index('--sc'); del args[i:i + 2]
        preview([float(a) for a in args], sc)
    else:
        export()
