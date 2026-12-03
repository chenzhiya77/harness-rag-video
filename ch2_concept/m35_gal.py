#!/usr/bin/env python3
"""
第 35 轮：星系换成 M81 的可见光版（Ch2Final / Ch2Animatic32 的 m81 开关，默认关）。
星系的做法在 out25/tune/r32/s3/gal/gal7.py（不入库；照片在同一目录的 ref/m81_photo.webp：用户给的 NASA/JPL-Caltech/ESA/
Harvard-Smithsonian CfA 的 M81 合成图）：M81 的布局（转 39°、缩到 0.85，镜头不动），颜色换成眼睛看到的——金色的平台核、
金到浅褐的连续的盘、蓝白的云臂、几百个粉红的结、褐色的尘（臂内侧的尘带、内盘的细丝、一层薄的弥散尘）。
片子这边跟着改的，开关开着才生效（nebula.ts）：
  - 尘按通道挡光：att = e^(−τ·kappa_rgb)，kappa_rgb (0.70, 1, 1.35)，更挡蓝，所以是褐色
  - 每个柔光离镜头近了就化成星点：在自身宽度的 gas_res[1]·k 到 gas_res[0]·k 倍之间淡出（k 每个柔光一个，盘 6、臂 14、粉结 20；
    galaxy.bin 'GAG3' 的第 8 个数）
  - 柔光不再加亮（look 的 gas_gain 一律 1；原来的星系穿臂时 1 → 3）
  - 曝光表重算：和 final30_nebula.cmd_expo 一样（每 0.1 s 一张整幅、p99.5、log 里 σ 0.15 s 平滑），只是用这个星系；
    F5 的带也重算，带的 gas_gain 也是 1；带的曝光按「整条带的光和原来一样多」定——照原来的规矩（final30_fall.band_expo：
    0.42 / p99.7）新星系金色的大核整块顶到 0.42，云海上的天上成了一道橙色的火光；光一样多还是亮一半（原来的光在稀疏的星迹里，
    过 ACES 时削掉了），所以再乘 0.3，画面上和原来一样亮
测光的规矩没改（整个星系一起算）。目标星团的 64 颗星还是原来的那些，排在最后（marks、hit 的数据照用）。
第 35 轮 v4（11-27，用户「按这个改」，docs/img/r35_galaxy_m81g_sand.jpg）：远处和中间是 M81 的光，镜头近处换回原来片子自己的星。
全按离镜头的深度来（F1 离盘最近 126 gu，不变）；F5 云海上那条带（线性相机在盘里）照旧，不用这一套：
  - 近处那层星：原来片子的星（core.build_galaxy），旧 10.8–26.0 s 里任何一刻在画面上（60 px 边）、深度 41 gu 以内的那些，插在目标星团的
    64 颗前面；只在镜头 40 gu 以内出现、20 gu 以内全有（LOD_NEAR），亮度 x0.7
  - M81 自己的臂星、盘星：120 → 55 gu 之间 4 % 变亮（Pareto，多数 6–26 倍，极少数到 180 倍），其余暗到一半（LOD_STAR）；45 → 20 gu
    之间全部淡出（LOD_FADE）
  - 柔光的下限（LOD_GAS：40 gu 以内到底，100 gu 以外不动）：星团的柔光 0.4（M81 版是原来片子的 3.6 倍），臂 0.45，星团周围的臂再乘
    0.35（18 → 60 gu 回到 1）
  - 测光照旧：所有星都算（曝光表用这个星系重算）
  galaxy.bin 'GAG4'：每颗星多两个数（中间距离的倍数、种类 0 普通 / 1 M81 的星 / 2 只在近处），每个柔光多一个下限（共 9 个数）；
  m81.json 的 lod 是四个窗口。
第 35 轮 v5（11-27，用户「按这个改」，docs/img/r35_galaxy_m81h_target.jpg）：命中区域靠星团自己的光，不靠空泡的壳。也全按离镜头的深度：
  - 壳上的 420 颗亮星：中间距离的倍数 0（120 gu 起淡，55 gu 以内没有）；壳的柔光：下限 0
  - 星团的光：近了换回原来片子自己的 1800 个柔光（亮度 x2.2，原来片子穿臂以后柔光的加亮；只在近处亮：下限 -1，淡出的倍数 0.3，
    排在柔光的最后），M81 版的那团（下限 0）在 100 -> 40 gu 之间交给它
  - 星团周围 M81 的盘光：下限 0.35（星团 18 gu 以内到底，60 gu 回到 1）
  - F5 的带照旧：只在近处亮的柔光在带里不亮
第 35 轮 v7（11-28，用户「先做 B」，docs/img/r35_galaxy_m81j_depth.jpg）：镜头离星团还远的时候，离镜头 60–125 gu 的臂化成星
（12.67 s 近处那段外圈、13.3 s 的近臂）。按镜头离星团的距离开关：105–215 gu 全开，65 gu 以内、240 gu 以外全关
（F1 在 249 gu，和 v5 一样；新时间 12.0–13.85 s 全开；15.2 s 以后和 v5 一样）。
  - 星：v5 挑出来变亮的 4 % 再亮一倍，另外再挑到 10 %（Pareto，大多数 12–50 倍），其余暗到 0.4；窗口 LOD_MID（60 gu 以内全有，125 gu 以外没有）。
    存成多出来的一项 gB − 1：亮度 = 1 + (g − 1)·nr·(1 − 开关) + (gB − 1)·nr2·开关
  - 臂的柔光：同一个窗口里降到 0.3（留一层薄雾），乘开关
  - F1 不变（开关在那里是关的：F1 时有几颗 M81 的星离镜头只有 106 gu，在窗口里）；F5 的带照旧（不用这一套）
  galaxy.bin 'GAG6'（'GAG5' 是退回的 v6）：每颗星 9 个数（多 gB − 1），每个柔光 10 个数（多 B 的下限）；m81.json 的 lod 多 mid、gate、T。
第 35 轮 v8（11-28，用户「行，接着做 A」）：核球立起来、内盘加厚（stand_core，和草图 A2 粒子逐个一样；只动位置和柔光的大小，片子那边不用改）：
  - 核：30 gu 以内的盘光按离中心的远近（10 gu 以内全挑，30 gu 以外不挑），约占全部柔光的 18 %，高度改从一个扁 0.5 的核球里取
    （照片里核的等光线 b/a 0.72–0.77，盘 0.55：斜着 57° 看，核球扁 0.4–0.6 才这么圆），大小照核球柔光的规矩
  - 内盘：45 gu 以内厚 2.4 倍（62 gu 回到原来），高度改成指数分布，15 % 放到 3 倍高的厚盘里；盘里那些暗星一样
  - 星团 22 gu 以内的粒子一个不动；曝光表重算
第 35 轮 v9（11-28，用户「做第 3 步」）：镜头下面的地面星、粉结成串（floor、knots；星和柔光原有的个数、次序都不变，A、B 不动）：
  - 地面：原来片子自己在 M81 盘边外的星（离中心 95 → 110 gu 之间渐渐全要，目标星团的 64 颗除外），亮度 ×1.4，种类 3——只在 B 开着时出现
    （B 的窗口里），离镜头 40 gu 以内交给近处那层星（这些星在近处那层里也有）；插在目标星团的 64 颗前面
  - 粉结：277 个柔光改成沿臂脊线的 75 串珠子（串的起点在旧粉结里按最远点挑，方向是 3 gu 以内臂光的主轴），间距不匀，大小 0.15–0.9 gu，
    颜色往淡紫白退 35 %，离镜头近了更早化开（淡出倍数 20 → 30）；粉结上的 548 颗年轻星跟着挪到珠子上
用法（工作目录随意）：
  python m35_gal.py expo          -> out30/neb_expo_m81.json（11.0–19.5 s 每 0.1 s，约 25 分钟）
  python m35_gal.py export        -> ../harness-rag-opening/public/ch2final/m81/galaxy.bin、m81.json
  python m35_gal.py ref t [t ...] -> out30/m81/ref_<t>.png：Ch2Final 开着 m81 的标准答案（final30_nebula.render_ref）
neb.json 重导以后（final30_nebula.py export）要重跑 export。
"""
import json, math, os, sys, time

import numpy as np
import cv2

HERE = os.path.dirname(os.path.abspath(__file__))
GAL = os.path.join(HERE, 'out25', 'tune', 'r32', 's3', 'gal')
sys.path.insert(0, HERE)
sys.path.insert(0, GAL)
os.chdir(HERE)
import final30_nebula as FN  # noqa: E402
import final30_fall as FL  # noqa: E402
import concept as C  # noqa: E402   (gal/: render_e = final30_nebula.render_galaxy_e with kappa_rgb, gas_res and the r35 v4 LOD keys)
from core import T, smoothstep, hexlin  # noqa: E402
from gal7 import build_galaxy7, P0 as GAL7_P0  # noqa: E402

OUT = os.path.join(HERE, 'out30')
EXPO = os.path.join(OUT, 'neb_expo_m81.json')
PUB = os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2final', 'm81')
NEB = os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2final', 'neb.json')
BAND_GAS_GAIN = 1.0
BAND_SCREEN = 0.3          # F5's band: as bright on screen as the film's band now (frame 1380 of Ch2Animatic32: mean luma 0.219 vs 0.203).
                           # The same HDR light shows ~1.5x brighter: the old band's light sat in sparse star streaks that clip in ACES,
                           # the new one is a broad glow
# r35 v4: far and mid range = the M81 light, near the lens = the film's own stars (all by depth from the lens)
LOD_STAR = (55.0, 120.0)     # M81's arm / disc stars: from 120 gu in to 55 gu a few brighten, the rest dim (RESOLVE)
LOD_FADE = (20.0, 45.0)      # ... then from 45 gu in to 20 gu they all fade out
LOD_NEAR = (20.0, 40.0)      # the near layer (the film's own stars): full inside 20 gu, gone at 40 gu
LOD_GAS = (40.0, 100.0)      # glow floors: reached inside 40 gu, none beyond 100 gu
RESOLVE = dict(frac=0.04, alpha=1.6, cap=30.0, mean=15.0, others=0.5, seed=3)
NEAR_K = 0.7                 # the near layer's brightness, x the film's own
FLOOR_TARGET, FLOOR_ARM, CLEAR = 0.0, 0.45, (18.0, 60.0, 0.35)   # the target's glow (v4: 0.4); the arms' glow, x the clearing round T
# r35 v5: the hit region reads by the target's own light (the film's), not by the clearing's shell
FLOOR_WALL, GAIN_WALLSTAR = 0.0, 0.0     # the clearing's shell glow and its 420 bright stars: gone near the lens
TNEAR_K, TNEAR_RES = 2.2, 0.3            # the film's own target glow (its 1800, near-only): x2.2 (its gas gain after the arm); fade factor
DISC_CLEAR = 0.35                        # M81's disc glow round the target near the lens (x the clearing's 18 -> 60 gu ramp)
# r35 v7 (B): the arms 60-125 gu from the lens resolve into stars while the lens is still far from the target (12.0-13.85 s: the near
# outer ring at 12.67 s, the near arms at 13.3 s); from 15.2 s (the lens within 65 gu of the target) it is v5 again
LOD_MID = (60.0, 125.0)      # B's depth window: full inside 60 gu, none beyond 125 gu (F1's nearest disc is 126 gu away)
MID_GATE = (65.0, 105.0, 215.0, 240.0)   # B's weight by the lens's distance to the target: none within 65 gu, full from 105 to 215 gu,
                                         # none beyond 240 gu (F1 at 249 gu: a few M81 stars are 106 gu from the lens there)
MID = dict(frac=0.10, alpha=1.6, cap=80.0, mean=30.0, others=0.4, arm_floor=0.3, seed=9)   # v5's picks x2 + new ones to 10 %; the arms'
                                                                                             # glow down to 0.3 (a thin haze stays)
# r35 v8 (A): the core stands up (about 18 % of the glow light, the inner disc's inside 10-30 gu, into an oblate bulge: M81's own core
# isophotes are rounder than its disc, b/a 0.72-0.77 vs 0.55) and the inner disc gets real thickness (x2.4 inside 45 gu, back to as built
# by 62 gu, exponential in height, 15 % in a thick disc at x3); nothing within 22 gu of the target moves
CORE = dict(q0=0.5, a=7.0, r1=10.0, r2=30.0, hmul=2.4, rt0=45.0, rt1=62.0, thick=0.15, thick_k=3.0, keep_T=22.0, seed=21)
# r35 v9 (step 3): the floor (the film's own stars beyond M81's edge, only while B is on) and the pink knots as beads along the ridges
FLOOR = dict(r0=95.0, r1=110.0, k=1.4, seed=31)          # k: x the film's own brightness (the near layer has 0.7)
KNOT = dict(chains=75, size_med=0.33, size_sig=0.45, desat=0.35, white='#F3E9FF', light=0.85, res_k=30.0,
            star_col=['#E8EEFF', '#FFFFFF', '#FFE8F0'], seed=41)
LOD_KEYS = ('lod', 'lod_s', 'lod_f', 'lod_fade', 'lod_n', 'near_win', 'lod_gf', 'lod_g_win', 'star_kind',
            'lod_s2', 'lod2', 'lod_gf2', 'lod_g_win2', 'lod_gate_win', 'lod_T', 'lod_m')


def near_layer():
    """the film's own stars (core.build_galaxy, not the target's 64) that are on screen (60 px margin) within LOD_NEAR[1] + 1 gu of depth
    at some camera pose of old 10.8-26.0 s (every 0.05 s)"""
    from core import build_galaxy
    O = build_galaxy()
    sp, sc, sl = O['sp'][:-64], O['sc'][:-64], O['sl'][:-64]
    keep = np.zeros(len(sp), bool)
    for t in np.arange(10.8, 26.0 + 1e-9, 0.05):
        cam, _ = FN.cam_at(float(t))
        x, y, z = cam.project(sp)
        keep |= (z > 0.05) & (z < LOD_NEAR[1] + 1.0) & (x > -60) & (x < cam.W + 60) & (y > -60) & (y < cam.H + 60)
    return sp[keep], sc[keep], sl[keep]


def with_lod(G):
    """the r35 v4 / v5 keys for concept.render_e (and galaxy.bin 'GAG4'): the near layer before the target's 64, per-star gains / kinds,
    per-glow floors (negative = near-only), the film's own target glow appended to the glows"""
    rng = np.random.default_rng(RESOLVE['seed'])
    H = dict(G)
    st = G['s_tag'].astype(str)
    m = np.isin(st, ['astar', 'dstar'])
    idx = np.nonzero(m)[0]
    pick = rng.random(len(idx)) < RESOLVE['frac']
    x = np.minimum((1 - rng.random(int(pick.sum()))) ** (-1 / RESOLVE['alpha']), RESOLVE['cap'])
    x *= RESOLVE['mean'] / x.mean()
    g = np.ones(len(st), np.float32); g[idx] = RESOLVE['others']; g[idx[pick]] = x
    g[st == 'wallstar'] = GAIN_WALLSTAR                                  # v5: the shell's stars go near the lens
    kind = m.astype(np.float32)                                          # 1 = an M81 star (fades out near the lens)
    # v7 (B): mid-range gains -- v5's picks x2 plus new picks up to MID['frac'] (Pareto), all other M81 stars dimmer; stored as the extra
    # term gB - 1 (render: 1 + (g - 1) nr (1 - gate) + (gB - 1) nr2 gate)
    rb = np.random.default_rng(MID['seed'])
    extra = (~pick) & (rb.random(len(idx)) < (MID['frac'] - RESOLVE['frac']) / (1.0 - RESOLVE['frac']))
    xb = np.minimum((1 - rb.random(int(extra.sum()))) ** (-1 / MID['alpha']), MID['cap'])
    xb *= MID['mean'] / xb.mean()
    gb = np.full(len(idx), MID['others'], np.float32); gb[pick] = x * (MID['mean'] / RESOLVE['mean']); gb[extra] = xb
    s2 = np.zeros(len(st), np.float32); s2[idx] = gb - 1.0
    gt = G['g_tag'].astype(str)
    d = np.linalg.norm((G['gp'] - T.astype(np.float32)) * np.array([1, 2.0, 1], np.float32), axis=1)
    u = np.clip((d - CLEAR[0]) / (CLEAR[1] - CLEAR[0]), 0, 1); u = u * u * (3 - 2 * u)
    H['lod_gf'] = np.select([np.isin(gt, ['tcore', 'twisp']), gt == 'arm', gt == 'wall', gt == 'disc'],
                            [FLOOR_TARGET, FLOOR_ARM * (CLEAR[2] + (1 - CLEAR[2]) * u), FLOOR_WALL, DISC_CLEAR + (1 - DISC_CLEAR) * u],
                            1.0).astype(np.float32)
    H['lod_g_win'] = np.float32(LOD_GAS)
    # v5: the film's own target glow (core.build_galaxy's last 1800 glows), near-only (floor -1), after the galaxy's glows
    from core import build_galaxy
    O = build_galaxy()
    nt = 1800
    H['gp'] = np.concatenate([G['gp'], O['gp'][-nt:]]).astype(np.float32)
    H['gc'] = np.concatenate([G['gc'], O['gc'][-nt:]]).astype(np.float32)
    H['gl'] = np.concatenate([G['gl'], O['gl'][-nt:] * TNEAR_K]).astype(np.float32)
    H['gs'] = np.concatenate([G['gs'], O['gs'][-nt:]]).astype(np.float32)
    H['g_tag'] = np.concatenate([gt, np.full(nt, 'tnear')])
    H['gas_res_k'] = np.concatenate([G['gas_res_k'], np.full(nt, TNEAR_RES, np.float32)])
    H['lod_gf'] = np.concatenate([H['lod_gf'], np.full(nt, -1.0, np.float32)])
    # v7 (B): the arms' glow down to MID['arm_floor'] 60-125 gu from the lens, by the gate (the target's 1800 untouched)
    H['lod_gf2'] = np.concatenate([np.where(gt == 'arm', MID['arm_floor'], 1.0), np.ones(nt)]).astype(np.float32)
    H['lod_g_win2'] = np.float32(LOD_MID)
    H['lod_gate_win'] = np.float32(MID_GATE)
    H['lod_T'] = T.astype(np.float32)
    p, c, l = near_layer()
    n0, n = len(G['sp']) - 64, len(p)
    ins = lambda a, b: np.concatenate([a[:n0], b, a[n0:]])
    H['sp'] = ins(G['sp'], p.astype(np.float32)); H['sc'] = ins(G['sc'], c.astype(np.float32))
    H['sl'] = ins(G['sl'], (l * NEAR_K).astype(np.float32)); H['s_tag'] = ins(G['s_tag'], np.full(n, 'near'))
    H['lod_s'] = ins(g, np.ones(n, np.float32)); H['lod'] = np.float32(LOD_STAR)
    H['lod_f'] = ins(kind, np.zeros(n, np.float32)); H['lod_fade'] = np.float32(LOD_FADE)
    H['lod_n'] = ins(np.zeros(len(G['sp']), np.float32), np.ones(n, np.float32)); H['near_win'] = np.float32(LOD_NEAR)
    H['star_kind'] = ins(kind, np.full(n, 2.0, np.float32))             # 0 plain, 1 M81 (fades near), 2 near-only
    H['lod_s2'] = ins(s2, np.zeros(n, np.float32)); H['lod2'] = np.float32(LOD_MID)
    assert np.allclose(H['sp'][-64:], G['tcs'])
    return H


_BV = {}


def band_view(G):
    """F5's band (a linear camera inside the disc) is drawn as before: no LOD, the near layer and the near-only glows dark"""
    if id(G) not in _BV:
        B = {k: v for k, v in G.items() if k not in LOD_KEYS}
        B['sl'] = np.where((G['lod_n'] > 0) | (G['lod_m'] > 0 if 'lod_m' in G else False), 0.0, G['sl']).astype(np.float32)
        B['gl'] = np.where(G['lod_gf'] < 0, 0.0, G['gl']).astype(np.float32)
        _BV[id(G)] = B
    return _BV[id(G)]


def render_m81(G, cam, edg, **k):
    """the film's standard answer for this galaxy: concept.render_e, except F5's band without the LOD"""
    if 'lod_n' in G and isinstance(cam, FL.LinCam):
        G = band_view(G)
    return C.render_e(G, cam, edg, **k)


def use_m81():
    """the film's standard answer with this galaxy: render_e, gas gain 1, this exposure table, F5's band redone"""
    FN.render_galaxy_e = render_m81
    FN.look = C.look_new
    FN.EXPO = EXPO
    FN._EXPO = None
    FL.BAND_LOOK = dict(FL.BAND_LOOK, gas_gain=BAND_GAS_GAIN)
    FL._BEXP = None


def _cond_u(R, a, rng):
    """u ~ p(u | R) for a 3-D density exp(-m / a), m^2 = R^2 + u^2 (u = height / q0), both signs (inverse CDF per R bin)"""
    ug = np.linspace(0, 14 * a, 4001)
    Rb = np.linspace(0, float(R.max()) + 1e-3, 151)
    k = np.clip(np.round(R / Rb[-1] * 150).astype(int), 0, 150)
    u = np.empty(len(R)); rr = rng.random(len(R))
    for j in np.unique(k):
        r = Rb[j]; p = np.exp(-(np.sqrt(r * r + ug * ug) - r) / a)
        c = np.cumsum(p); c /= c[-1]
        m = k == j; u[m] = np.interp(rr[m], c, ug)
    return u * np.where(rng.random(len(R)) < 0.5, -1.0, 1.0)


def stand_core(G):
    """r35 v8 (A): the core stands up and the inner disc gets real thickness, on the galaxy with_lod made (the sketch A2 in
    out25/tune/r32/s3/gal/r36/prev.py, the same random draws). Particles within CORE['keep_T'] gu of the target keep their heights."""
    rng = np.random.default_rng(CORE['seed'])
    h0, h1, hc, rc = GAL7_P0['h_old']
    h_old = lambda r: h0 + h1 * r + hc * np.exp(-(r / rc) ** 2)
    H = dict(G)
    gp, gs = G['gp'].copy(), G['gs'].copy()
    gt = G['g_tag'].astype(str)
    R = np.hypot(gp[:, 0], gp[:, 2])
    nearT = np.linalg.norm(gp - T.astype(np.float32), axis=1) < CORE['keep_T']
    # the core: inner disc glows (all inside r1, none beyond r2) re-drawn in height from an oblate spheroid (q0, exp(-m / a))
    sel = (gt == 'disc') & (rng.random(len(R)) < 1 - smoothstep(CORE['r1'], CORE['r2'], R)) & ~nearT
    y = _cond_u(R[sel], CORE['a'], rng) * CORE['q0']
    gp[sel, 1] = y
    gs[sel] = np.clip(0.12 * (R[sel] + 0.6 * np.abs(y)) + 0.25, 0.25, 2.0)            # the bulge glows' size rule (gal7)
    # the inner disc: hmul x the height inside rt0 (back to as built by rt1), exponential (Laplace) in height, a thick-disc share
    rest = (gt == 'disc') & ~sel & ~nearT
    w = 1 - smoothstep(CORE['rt0'], CORE['rt1'], R[rest])
    h = h_old(R[rest]) * (1 + (CORE['hmul'] - 1) * w)
    Lp = np.clip(rng.laplace(0, 1 / math.sqrt(2), rest.sum()), -4, 4)
    yn = h * Lp * np.where(rng.random(rest.sum()) < CORE['thick'] * w, CORE['thick_k'], 1.0)
    gp[rest, 1] = gp[rest, 1] + w * (yn - gp[rest, 1])
    gs[rest] = np.maximum(gs[rest], 0.45 * h)
    # the old disc's faint stars the same way
    sp = G['sp'].copy()
    st = G['s_tag'].astype(str)
    Rs = np.hypot(sp[:, 0], sp[:, 2])
    ds = (st == 'dstar') & (np.linalg.norm(sp - T.astype(np.float32), axis=1) > CORE['keep_T'])
    ws = 1 - smoothstep(CORE['rt0'], CORE['rt1'], Rs[ds])
    hs = h_old(Rs[ds]) * (1 + (CORE['hmul'] - 1) * ws)
    Lq = np.clip(rng.laplace(0, 1 / math.sqrt(2), ds.sum()), -4, 4)
    yq = hs * Lq * np.where(rng.random(ds.sum()) < CORE['thick'] * ws, CORE['thick_k'], 1.0)
    sp[ds, 1] = sp[ds, 1] + ws * (yq - sp[ds, 1])
    H['gp'], H['gs'], H['sp'] = gp, gs, sp
    assert np.allclose(H['sp'][-64:], G['tcs'])
    return H


def _unit(c):
    c = np.asarray(c, np.float32)
    return c / (c @ np.float32([0.2126, 0.7152, 0.0722]))[..., None]


def knots(G):
    """r35 v9: the pink knots (the 'hii' glows, same count) strung along the arms' ridges as beads -- chains seeded by farthest-point
    sampling over the old knots (which follow the photo's pink map), each along the local arm direction (the light-weighted principal axis of
    the arm glows within 3 gu), irregular spacing, varied sizes, softer colour, dissolving earlier near the lens; their 'hstar' stars (same
    count) on the beads. Same counts, so no index moves (stand_core's draws and B's picks stay)."""
    LW = np.float32([0.2126, 0.7152, 0.0722])
    rng = np.random.default_rng(int(KNOT['seed']))
    H = dict(G)
    gt = G['g_tag'].astype(str); st = G['s_tag'].astype(str)
    hi = np.nonzero(gt == 'hii')[0]; hs = np.nonzero(st == 'hstar')[0]
    nk = len(hi)
    P0 = G['gp'][hi].astype(np.float64); L0 = G['gl'][hi] * (G['gc'][hi] @ LW)
    arm = np.nonzero(gt == 'arm')[0]
    AXZ = G['gp'][arm][:, [0, 2]].astype(np.float64)
    La = G['gl'][arm] * (G['gc'][arm] @ LW)
    nc = int(KNOT['chains'])
    xz = P0[:, [0, 2]]
    seeds = [int(np.argmax(L0))]
    dmin = np.linalg.norm(xz - xz[seeds[0]], axis=1)
    for _ in range(nc - 1):
        j = int(np.argmax(dmin)); seeds.append(j); dmin = np.minimum(dmin, np.linalg.norm(xz - xz[j], axis=1))
    seeds = np.array(seeds)
    k = rng.poisson(nk / nc - 1, nc) + 1
    while k.sum() > nk:
        i = int(rng.integers(nc))
        if k[i] > 1: k[i] -= 1
    while k.sum() < nk: k[int(rng.integers(nc))] += 1
    pos, size = [], []
    for s, kk in zip(seeds, k):
        c = P0[s]
        idx = np.nonzero(((AXZ - c[[0, 2]]) ** 2).sum(1) < 9.0)[0]
        if len(idx) >= 5:
            q = AXZ[idx]; w = La[idx]
            d = q - (w[:, None] * q).sum(0) / w.sum()
            ev, evec = np.linalg.eigh((w[:, None, None] * d[:, :, None] * d[:, None, :]).sum(0))
            u = evec[:, 1]
        else:
            u = np.array([-c[2], c[0]]); u /= np.linalg.norm(u)
        gap = 0.25 + rng.gamma(2.0, 0.45, kk)
        off = np.cumsum(gap) - gap.sum() / 2
        sz = np.clip(np.exp(np.log(KNOT['size_med']) + KNOT['size_sig'] * rng.normal(0, 1, kk)), 0.15, 0.9)
        sz[np.argmin(np.abs(off))] *= 1.3
        for o, z_ in zip(off, sz):
            pj = rng.normal(0, 0.25)
            pp = c.copy(); pp[0] += o * u[0] + pj * -u[1]; pp[2] += o * u[1] + pj * u[0]
            pp[1] = 0.35 + rng.normal(0, 0.08)
            pos.append(pp); size.append(z_)
    pos = np.array(pos, np.float32)[:nk]; size = np.array(size, np.float32)[:nk]
    Lk = size ** 1.5 * np.exp(rng.normal(0, 0.5, nk)); Lk *= KNOT['light'] * L0.sum() / Lk.sum()
    col = _unit(_unit(G['gc'][hi]) * (1 - KNOT['desat']) + _unit(hexlin(KNOT['white']))[None] * KNOT['desat'])
    gp, gs, gl, gc = G['gp'].copy(), G['gs'].copy(), G['gl'].copy(), G['gc'].copy()
    gp[hi] = pos; gs[hi] = size; gl[hi] = Lk.astype(np.float32); gc[hi] = col.astype(np.float32)
    H['gp'], H['gs'], H['gl'], H['gc'] = gp, gs, gl, gc
    rk = G['gas_res_k'].copy(); rk[hi] = KNOT['res_k']; H['gas_res_k'] = rk
    sp, sl, sc = G['sp'].copy(), G['sl'].copy(), G['sc'].copy()
    host = np.argsort(-size)[np.arange(len(hs)) % nk]
    sp[hs] = pos[host] + rng.normal(0, 1, (len(hs), 3)).astype(np.float32) * (size[host, None] * np.array([0.6, 0.3, 0.6], np.float32))
    Ls = np.minimum((1 - rng.random(len(hs))) ** (-1 / 2.5), 6.0); Ls *= float(G['sl'][hs].sum()) / Ls.sum()
    sl[hs] = Ls.astype(np.float32)
    cs = np.array([_unit(hexlin(c)) for c in KNOT['star_col']], np.float32)
    sc[hs] = cs[rng.integers(0, len(cs), len(hs))]
    H['sp'], H['sl'], H['sc'] = sp, sl, sc
    return H


def floor(G):
    """r35 v9: the floor -- the film's own stars beyond M81's edge (kept with probability smoothstep(r0, r1, R); not the target's 64),
    x FLOOR['k'], kind 3 (lod_m): seen only with B's gate on, inside B's window (LOD_MID), handing over to the near layer inside LOD_NEAR
    (the same stars are in the near layer where the lens passes close). Inserted before the target's 64 (only their indices move)."""
    from core import build_galaxy
    rng = np.random.default_rng(int(FLOOR['seed']))
    O = build_galaxy()
    sp, sc, sl = O['sp'][:-64], O['sc'][:-64], O['sl'][:-64]
    R = np.hypot(sp[:, 0], sp[:, 2])
    keep = rng.random(len(R)) < smoothstep(FLOOR['r0'], FLOOR['r1'], R)
    p, c, l = sp[keep].astype(np.float32), sc[keep].astype(np.float32), (sl[keep] * FLOOR['k']).astype(np.float32)
    n = len(p); n0 = len(G['sp']) - 64
    ins = lambda a, b: np.concatenate([a[:n0], b, a[n0:]])
    H = dict(G)
    H['sp'] = ins(G['sp'], p); H['sc'] = ins(G['sc'], c); H['sl'] = ins(G['sl'], l)
    H['s_tag'] = ins(G['s_tag'].astype(str), np.full(n, 'floor'))
    for k_ in ('lod_s', 'lod_f', 'lod_n', 'lod_s2'):
        H[k_] = ins(G[k_], np.full(n, 1.0 if k_ == 'lod_s' else 0.0, np.float32))
    H['star_kind'] = ins(G['star_kind'], np.full(n, 3.0, np.float32))
    H['lod_m'] = ins(np.zeros(len(G['sp']), np.float32), np.ones(n, np.float32))
    assert np.allclose(H['sp'][-64:], G['tcs'])
    return H


def galaxy():
    return floor(knots(stand_core(with_lod(build_galaxy7(verbose=False)))))


def cmd_expo(args):
    """final30_nebula.cmd_expo on this galaxy: every 0.1 s from F1 to F3 on the galaxy alone (full size), then flat to T_EXPO1;
    log-smoothed with a 0.15 s gaussian"""
    os.makedirs(OUT, exist_ok=True)
    G = galaxy()
    FN.render_galaxy_e = render_m81
    FN.look = C.look_new
    ts = np.round(np.arange(FN.T_A, FN.T_C + 1e-9, 0.1), 3)
    raw = []
    for t in ts:
        t0 = time.time()
        hdr, cam, s, L = FN.galaxy_at(G, float(t))
        raw.append(FN.auto_expo(hdr, L['expo_target']))
        print('%.2f  expo %.6f  (%.1f s)' % (t, raw[-1], time.time() - t0), flush=True)
    tx = np.round(np.arange(FN.T_C + 0.1, FN.T_EXPO1 + 1e-9, 0.1), 3)
    ts = np.concatenate([ts, tx])
    raw += [raw[-1]] * len(tx)
    lg = np.log(np.array(raw))
    sig = 0.15 / 0.1
    r = int(math.ceil(3 * sig))
    pad = np.concatenate([lg[r:0:-1], lg, lg[-2:-r - 2:-1]])
    ker = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * sig * sig))
    sm = np.convolve(pad, ker / ker.sum(), mode='valid')
    json.dump(dict(t=ts.tolist(), raw=[float(x) for x in raw], log_raw=lg.tolist(), log_smooth=sm.tolist(),
                   note='m35 (M81, gal7 + r35 v4 LOD and near layer): as neb_expo.json -- 0.30 -> 0.28 / p99.5 of the galaxy HDR, '
                        'every 0.1 s, flat after %.1f s, log-smoothed with a 0.15 s gaussian' % FN.T_C),
              open(EXPO, 'w', encoding='utf-8'), indent=1)
    print('->', EXPO)


def band_expo_matched(G):
    """F5's band: as much light in the frame as the film's band now (final30_fall.band_expo's rule on this galaxy, scaled)"""
    from core import build_galaxy
    LW = np.float32([0.2126, 0.7152, 0.0722])
    cam = FL.band_cam(FL.T_F5)
    rend, look = FN.render_galaxy_e, FL.BAND_LOOK
    FN.render_galaxy_e = C.ORIG; FL.BAND_LOOK = dict(look, gas_gain=1.5); FL._BEXP = None      # the film's band now (its own look)
    G0 = build_galaxy()
    s0 = float((FN.render_galaxy_e(G0, cam, FN.edges(), **FL.BAND_LOOK) * FL.band_expo(G0) @ LW).sum())
    FN.render_galaxy_e, FL.BAND_LOOK, FL._BEXP = rend, look, None
    rule = FL.band_expo(G)
    s7 = float((FN.render_galaxy_e(G, cam, FN.edges(), **FL.BAND_LOOK) * rule @ LW).sum())
    print("F5 band: the rule gives x%.2f of the film's light -> x%.3f of the rule, x%.3f with the screen match" % (s7 / s0, s0 / s7, s0 / s7 * BAND_SCREEN))
    FL._BEXP = rule * s0 / s7 * BAND_SCREEN       # what render_fall then uses (the standard answer, cmd_ref)
    return FL._BEXP


def cmd_export(args):
    os.makedirs(PUB, exist_ok=True)
    G = galaxy()
    use_m81()
    ns, ng, nd = len(G['sp']), len(G['gp']), len(G['dp'])
    assert np.allclose(G['sp'][-64:], G['tcs'])
    k = G['gas_res_k'].astype(np.float32) if 'gas_res_k' in G else np.ones(ng, np.float32)
    with open(os.path.join(PUB, 'galaxy.bin'), 'wb') as fo:
        fo.write(np.array([0x36474147, ns, ng, nd], '<u4').tobytes())                 # 'GAG6': + star gain / kind / B's gain term,
        fo.write(np.concatenate([G['sp'], G['sc'] * G['sl'][:, None], G['lod_s'][:, None], G['star_kind'][:, None],   # glow floor / B's floor
                                 G['lod_s2'][:, None]], 1).astype('<f4').tobytes())
        fo.write(np.concatenate([G['gp'], G['gc'] * G['gl'][:, None], G['gs'][:, None], k[:, None], G['lod_gf'][:, None],
                                 G['lod_gf2'][:, None]], 1).astype('<f4').tobytes())
        fo.write(np.concatenate([G['dp'], (G['dm'] / G['ds'] ** 2 * 0.004)[:, None], G['ds'][:, None]], 1).astype('<f4').tobytes())
    J = json.load(open(NEB, encoding='utf-8'))
    ex = [FN.expo(float(r['t'])) for r in J['rows']]
    bexp = band_expo_matched(G)
    out = dict(t0=J['t0'], dt=J['dt'], n=len(J['rows']), expo=[round(float(e), 9) for e in ex], gas_gain=1.0,
               kappa_rgb=[float(x) for x in G['kappa_rgb']], gas_res=[float(x) for x in G['gas_res']],
               band_expo=float(bexp), band_gas_gain=BAND_GAS_GAIN,
               lod=dict(star=list(LOD_STAR), fade=list(LOD_FADE), near=list(LOD_NEAR), gas=list(LOD_GAS), mid=list(LOD_MID),
                        gate=list(MID_GATE), T=[float(v) for v in G['lod_T']]),
               note='m35 (ch2_concept/m35_gal.py export): the galaxy redone from M81 in visible-light colours (gal7); r35 v4: far and mid '
                    'range the M81 light, near the lens the film\'s own stars; r35 v7: the arms 60-125 gu from the lens resolve into stars '
                    'while the lens is far from the target (galaxy.bin GAG6, lod windows)')
    json.dump(out, open(os.path.join(PUB, 'm81.json'), 'w', encoding='utf-8'), separators=(',', ':'))
    old = [float(r['expo']) for r in J['rows']]
    i11 = int(round((FN.T_A - J['t0']) / J['dt']))
    print('galaxy %d stars (%d near), %d gas (%d near), %d dust -> %s (%d MB); m81.json %d rows; exposure at F1 x%.2f of the film\'s, band x%.2f'
          % (ns, int((G['star_kind'] == 2).sum()), ng, int((G['lod_gf'] < 0).sum()), nd, PUB, os.path.getsize(os.path.join(PUB, 'galaxy.bin')) >> 20, len(ex), ex[i11] / old[i11],
             bexp / json.load(open(os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2final', 'fall', 'fall.json'), encoding='utf-8'))['band_expo']))


def cmd_ref(args):
    ts = [float(a) for a in args if not a.startswith('--')]
    d = os.path.join(OUT, 'm81'); os.makedirs(d, exist_ok=True)
    G = galaxy()
    use_m81()
    band_expo_matched(G)
    for t in ts:
        t0 = time.time()
        disp, _ = FN.render_ref(G, t, '--grain' in args)
        p = os.path.join(d, 'ref_%06.3f.png' % t)
        cv2.imwrite(p, cv2.cvtColor((np.clip(disp, 0, 1) * 255 + 0.5).astype(np.uint8), cv2.COLOR_RGB2BGR))
        print('%.3f s -> %s  (%.1f s, exposure %.5f)' % (t, p, time.time() - t0, FN.expo(t)), flush=True)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'export'
    dict(expo=cmd_expo, export=cmd_export, ref=cmd_ref)[cmd](sys.argv[2:])
