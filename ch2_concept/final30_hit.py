#!/usr/bin/env python3
"""
第 30 轮（续 26）· 星云 ② 19.5–24.4 s：擦过 #07、命中、切片卡、读、收回、变重（F3 -> F4，frames.f4 的画法，时序照预演：m15、world1.ts、
Ch2Previz.tsx 的 HitCard）。final30_nebula 用这里的三样：
  weights(t)  每个时刻的权重（导进 neb.json 的行，GPU 读同一份）
  hdr_at      泛光以前加进 HDR 的：星团按相似度亮（F4 的 sim）、#07 擦过以后的一圈波、#02 的闪光（六芒、横光、120 px 的暖光）和
              变重的流星头（F5 的画法）、两圈冲击波（ring_wave）、字屑扎进 #02（预演的 26 片，画成小光点）、往外迸的字（F4 的 glyph_sparks）
  ui_at       收尾以后叠的（和 F4 一样不带颗粒）：切片卡、拼回的问题、对词线、引线、「#07 · 0.87 · Top-2」、相似度数字
时序（照预演，几处压到 21.0 s 正好是 F4）：
  - 19.87 s 环擦过 #07：#07 亮一下（0.2 s 退），慢慢变成 F4 的样子（亮一些、长一点的芒、一圈 34 × 24 px 的波）
  - 20.0 s 撞上：#02 的闪光 0.04 s 起来；亮度跟着故事时间 S（慢放 0.25 倍）退，21.0 s 正好是 F4 的（amp 5），之后退到 F4 的两成，读的时候是一颗亮星
  - 两圈波按 S 往外扩（0.45 / 0.6 故事秒），21.0 s 正好是 F4 的大小和亮度，21.1 / 21.25 s 散完
  - 字屑：预演的 26 片，从环上往 #02 收（S 0.18 s，错开）；往外迸的字：F4 的 16 个，S 0.03 s 起往外走，21.0 s 正好在 F4 的位置，21.0–21.6 s 淡掉
  - 星团按相似度亮：sstep(20.1, 21.0)，24.0–24.4 s 变重时暗下去；F3 的字纹、散景 20.0–20.3 s 淡掉；星球 0.04 故事秒缩进 #02，环 0.05 故事秒散掉
  - 切片卡：20.5–21.0 s 从上沿往下展开（预演）；三块高亮 20.70–21.0 s、对词线 20.75–21.0 s、问题逐字 20.70–21.0 s（预演到 21.05 / 21.25 s，
    压到 21.0 s 好让 F4 那一帧是齐的）；24.0–24.3 s 整个往 #02 缩、淡掉（预演）
  - 24.0–24.4 s #02 变重：闪光换成 F5 的流星头
版式全照 frames.f4（字体、位置、颜色），拆成一个个元素（覆盖率遮罩 + 墨色），按 F4 的顺序合成：暗底 -> 光晕（σ 10 模糊、×0.35、滤色）-> 卡和字
（真正的 alpha 叠加）。遮罩打进一张图集（ui.png：R 覆盖率，G/B 线的弧长参数 16 位），GPU 和这里读同一份 8 位的值。
"""
import json, math, os, sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import add_gauss, add_star_sprite, font, hexlin, norm, smoothstep, SANS_M, SANS_R, SERIF, SERIF_M  # noqa: E402
import frames as FR  # noqa: E402
import m15 as M  # noqa: E402

W, H = 1920, 1080
T_GRAZE, T_HIT, T_F3, T_F4 = M.T_GRAZE, M.T_HIT, M.T_F3, M.T_F4
T_OPEN0, T_OPEN1, T_HOLD0, T_HEAVY, T_DROP = M.T_OPEN0, M.T_OPEN1, M.T_HOLD0, M.T_HEAVY, M.T_DROP
P02, P07 = np.asarray(M.P02, float), np.asarray(M.P07, float)
WAVES = [dict(ax=210.0, ay=120.0, col='#FFD9A0', amp=0.55, width=2.6, inner=0.25, D=0.45),     # frames.f4's two shock waves
         dict(ax=120.0, ay=68.0, col='#FFE6C0', amp=0.25, width=1.9, inner=0.15, D=0.60)]      # (D: story seconds to fade out)
WAVE_ANG = -0.12
SPARK_S0 = 0.03                     # story seconds after the hit the sparks leave #02
N_SHARD = 26


def sstep(a, b, x):
    return float(smoothstep(a, b, np.asarray(x, float)))


def S(t):
    """story seconds since the hit (m15.tau: the 0.25x slow-mo 20.0–20.9 s)"""
    return float(M.tau(t) - M.tau(T_HIT))


S4 = S(T_F4)


def weights(t):
    """every time-dependent weight of 19.5–24.4 s (neutral before the graze: the sample and ① are unchanged)"""
    s = S(t)
    ign = sstep(T_HIT, T_HIT + 0.04, t)
    heavy = sstep(T_HEAVY, T_DROP, t)
    fold = 1 - sstep(T_HEAVY, T_HEAVY + 0.3, t)
    q = [sstep(20.70 + 0.015 * j, 20.80 + 0.015 * j, t) for j in range(14)]
    return dict(
        S=s, ign=ign, heavy=heavy, fold=fold,
        flash=ign * (0.2 + 0.8 * math.exp(-(s - S4) / 0.3)) if ign > 0 else 0.0,
        lit=sstep(T_HIT + 0.1, T_OPEN1, t) * (1 - heavy),
        graze=math.exp(-max(0.0, t - T_GRAZE) / 0.2) * sstep(T_GRAZE - 0.08, T_GRAZE, t),
        s7=sstep(T_GRAZE - 0.08, T_GRAZE + 0.3, t) * (1 - heavy),
        w07=sstep(T_GRAZE, T_GRAZE + 0.4, t),
        hfade=1 - sstep(T_HIT, T_HIT + 0.3, t),
        trail_m=sstep(T_HIT, T_HIT + 0.3, t), trail_a=1 - sstep(T_HOLD0, T_HOLD0 + 0.6, t),
        ps=float(M.planet_scale(t)), ring_a=1 - sstep(T_HIT, T_HIT + 0.05, t),
        spark=sstep(T_HIT, T_HIT + 0.05, t) * (1 - sstep(T_F4, T_HOLD0, t)),
        open=sstep(T_OPEN0 + 0.2, T_OPEN1, t) * fold,
        lab07=sstep(T_GRAZE, T_GRAZE + 0.25, t) * fold,
        hl=[sstep(20.70 + 0.05 * i, 20.90 + 0.05 * i, t) for i in range(3)],
        ln=[sstep(20.75 + 0.05 * i, 20.90 + 0.05 * i, t) for i in range(3)],
        q=q, qA=float(np.mean(q)),
    )


# ---------------------------------------------------------------- static data (F4's camera, F4's random draws)
_CAM4 = None


def cam4():
    global _CAM4
    if _CAM4 is None:
        import final30_nebula as NB
        _CAM4 = NB.cam_at(T_F4)[0]
    return _CAM4


def proj(cam, P):
    x, y, z = cam.project(np.asarray(P, float).reshape(-1, 3))
    return x, y, z


_SIM = None


def sim_stars(G):
    """frames.f4: the 64 cluster stars lit by similarity to #02 (rng 3), fixed at F4's camera"""
    global _SIM
    if _SIM is None:
        cam = cam4()
        tx, ty, tz = proj(cam, G['tcs'])
        x02, y02, _ = proj(cam, P02)
        rng = np.random.default_rng(3)
        dd = np.hypot(tx - float(x02[0]), ty - float(y02[0]))
        sim = np.clip(0.86 - dd / 900 + rng.normal(0, 0.04, len(dd)), 0.3, 0.84)
        amp = np.maximum(0.0, sim - 0.45) ** 1.6 * 1.6
        _SIM = (np.asarray(G['tcs'], np.float64), sim, amp)
    return _SIM


_SPARKS = None


def sparks():
    """frames.glyph_sparks (rng 5, n 16, r 60–250 px, amp 0.55): each glyph rotated and smeared along its ray, quantised to 8 bits (the atlas)"""
    global _SPARKS
    if _SPARKS is None:
        rng = np.random.default_rng(5)
        chars = list('唐僧西行时差点渴死在哪儿？')
        out = []
        for i in range(16):
            ch = chars[i % len(chars)]
            a = rng.uniform(0, 2 * np.pi)
            r = rng.uniform(60, 250)
            size = int(rng.uniform(14, 30)) + 4
            im = Image.new('L', (size * 2, size * 2), 0)
            ImageDraw.Draw(im).text((size, size), ch, font=font(SERIF, size), fill=255, anchor='mm')
            im = im.rotate(rng.uniform(-60, 60), resample=Image.BILINEAR)
            m = np.asarray(im, np.float32) / 255.0
            k = max(3, int(rng.uniform(6, 20)))
            ker = np.zeros((k, k), np.float32)
            ker[k // 2, :] = 1.0 / k
            Mr = cv2.getRotationMatrix2D((k / 2 - 0.5, k / 2 - 0.5), -math.degrees(a), 1.0)
            ker = cv2.warpAffine(ker, Mr, (k, k))
            ker /= max(ker.sum(), 1e-6)
            m = cv2.filter2D(m, -1, ker)
            q8 = (np.clip(m, 0, 1) * 255 + 0.5).astype(np.uint8)
            out.append(dict(ch=ch, a=float(a), r=float(r), size=size, m=q8.astype(np.float32) / 255.0, q8=q8))
        _SPARKS = out
    return _SPARKS


def _rnd(k, s):
    x = math.sin(k * 127.1 + s * 311.7) * 43758.5453
    return x - math.floor(x)


_SHARDS = None


def shards():
    """the previz's 26 glyph shards: points on the question ring at the hit (slot k·37 of 51, radius 0.5–0.8 of the band)"""
    global _SHARDS
    if _SHARDS is None:
        import final30_nebula as NB
        s = M.state(T_HIT)
        P = np.asarray(s['P'], float)
        n = norm(M.ring_normal(T_HIT))
        e1, e2 = NB.ring_basis(T_HIT, n)
        phase = 1 / 6 - 0.012 * (T_HIT - M.T_F1)
        rin, rout = 1.36 * M.R, 1.68 * M.R
        out = []
        for k in range(N_SHARD):
            u = ((k * 37) % 51 + 0.5) / 51
            phi = 2 * math.pi * (u - phase)
            r = rin + (rout - rin) * (0.5 + 0.3 * _rnd(k, 2))
            out.append(P + (math.cos(phi) * e1 + math.sin(phi) * e2) * r)
        _SHARDS = np.array(out)
    return _SHARDS


# ---------------------------------------------------------------- HDR elements (before the bloom)
def ring_wave(hdr, cx, cy, ax, ay, ang, col, amp, width, inner):
    """frames.ring_wave"""
    FR.ring_wave(hdr, cx, cy, ax, ay, ang, hexlin(col), amp=amp, width=width, inner=inner)


def star02_07(hdr, t, cam, Wt, w3):
    """#02's F3 sprite (gone at the hit) and #07: F3's -> F4's sprite after the graze, a 0.2 s flash on the graze (frames.f3 / f4)"""
    x, y, z = proj(cam, P02)
    if z[0] > 0.05 and w3 * (1 - Wt['ign']) > 1e-4:
        a = w3 * (1 - Wt['ign'])
        add_star_sprite(hdr, float(x[0]), float(y[0]), hexlin('#FFE0A8'), amp=0.9 * a, core=2.0, halo=9.0, spikes=0.25 * a, spike_len=40.0,
                        angle=math.radians(10))
    x, y, z = proj(cam, P07)
    if z[0] > 0.05 and w3 > 1e-4:
        s7, g = Wt['s7'], Wt['graze']
        add_star_sprite(hdr, float(x[0]), float(y[0]), hexlin('#FFE6C0'), amp=(0.7 + 0.4 * s7 + 1.2 * g) * w3, core=1.9 + 0.1 * s7,
                        halo=8.0 + 2.0 * s7, spikes=(0.2 + 0.1 * s7 + 0.3 * g) * w3, spike_len=34.0 + 16.0 * s7, angle=math.radians(10))


def hdr_at(hdr, t, cam, Wt, G):
    """F4's HDR elements in frames.f4's order (sim stars, #07's wave, the flash, the shock waves, the sparks) + the shards, the heavy head"""
    if Wt['lit'] > 1e-4:
        pos, sim, amp = sim_stars(G)
        x, y, z = proj(cam, pos)
        for k in range(len(amp)):
            if amp[k] > 0 and z[k] > 0.05:
                add_star_sprite(hdr, float(x[k]), float(y[k]), hexlin('#FFD08A'), amp=float(amp[k]) * Wt['lit'], core=1.6, halo=7.0, spikes=0.0)
    a07 = 0.18 * Wt['s7'] + 0.4 * Wt['graze']
    if a07 > 1e-4:
        x, y, z = proj(cam, P07)
        _, _, z4 = proj(cam4(), P07)
        if z[0] > 0.05:
            sc = (0.3 + 0.7 * Wt['w07']) * float(z4[0]) / float(z[0])
            ring_wave(hdr, float(x[0]), float(y[0]), 34.0 * sc, 24.0 * sc, 0.2, '#FFD08A', a07, 1.5, 0.2)
    x02, y02, z02 = proj(cam, P02)
    x02, y02 = float(x02[0]), float(y02[0])
    fl = Wt['flash'] * (1 - Wt['heavy'])
    if fl > 1e-4:
        add_star_sprite(hdr, x02, y02, hexlin('#FFE0A8'), amp=5.0 * fl, core=3.6, halo=40.0, spikes=1.4 * fl, spike_len=260.0, anamorph=0.35 * fl,
                        ana_len=600.0, angle=math.radians(10), nspk=6)
        add_gauss(hdr, x02, y02, 120.0, hexlin('#FFBE6A'), 0.12 * fl)
    if Wt['heavy'] > 1e-4 and t < T_DROP:     # from 24.4 s final30_fall draws the head (on the falling meteor, over the cloud sea)
        hv = Wt['heavy']
        add_star_sprite(hdr, x02, y02, hexlin('#FFD49A'), amp=3.0 * hv, core=3.1, halo=26.0, spikes=0.6 * hv, spike_len=120.0, anamorph=0.2 * hv,
                        ana_len=380.0, angle=math.radians(-20))
    s = Wt['S']
    if s > 0:
        for wv in WAVES:
            x = s / wv['D']
            if 0.002 < x < 1:
                x4 = S4 / wv['D']
                g = math.sqrt(x / x4)
                ring_wave(hdr, x02, y02, wv['ax'] * g, wv['ay'] * g, WAVE_ANG, wv['col'], wv['amp'] * (1 - x) / (1 - x4), wv['width'], wv['inner'])
        P0 = shards()
        for k in range(N_SHARD):
            xk = s / 0.18 - (k % 7) * 0.04
            if xk > 1.05:
                continue
            u = min(1.0, max(0.0, xk))
            op = 0.95 * (1 - sstep(0.75, 1.0, u))
            if op < 1e-4:
                continue
            x, y, z = proj(cam, P0[k] + (P02 - P0[k]) * u * u)
            if z[0] > 0.05:
                add_gauss(hdr, float(x[0]), float(y[0]), 1.0 + 0.8 * (1 - u), hexlin('#FFE0A8'), 0.6 * op)
    if Wt['spark'] > 1e-4 and s > SPARK_S0:
        rho = ((s - SPARK_S0) / (S4 - SPARK_S0)) ** 0.6
        for sp in sparks():
            R = sp['r'] * rho
            fade = max(0.0, 1 - (R - 60) / (250 - 60)) ** 1.2
            x = x02 + R * math.cos(sp['a'])
            y = y02 + R * math.sin(sp['a']) * 0.7
            FR.add_mask_hdr(hdr, sp['m'], x - sp['size'], y - sp['size'], hexlin('#FFE6B8'), 0.55 * (0.25 + 0.75 * fade) * Wt['spark'])


# ---------------------------------------------------------------- the UI layer (frames.f4's card, question, match lines, labels), as elements
CARD = dict(cx0=905.0, cy0=600.0, pad=36.0)
BODY = '出玉门关后，玄奘独行穿越莫贺延碛，四夜五日滴水未进。'
QUES = '唐僧西行时，差点渴死在哪儿？'
SRC, SIMTXT, LAB07 = '#02 · 玄奘西行 › 一、出玉门关', '相似度 0.91 · Top-1', '#07 · 0.87 · Top-2'
PAIRS = [((6, 10), (17, 25), 1.0), ((11, 13), (12, 16), 1.0), ((0, 2), (6, 8), 0.45)]
_UI = None


def _cover(draw, size=(W, H)):
    im = Image.new('L', size, 0)
    draw(ImageDraw.Draw(im))
    return np.asarray(im, np.float32) / 255.0


def _bezier(p0, p1):
    cp = [p0, p0 + np.array([0, 34.0]), p1 - np.array([0, 34.0]), p1]
    tt = np.linspace(0, 1, 60)[:, None]
    return ((1 - tt) ** 3) * cp[0] + 3 * ((1 - tt) ** 2) * tt * cp[1] + 3 * (1 - tt) * tt ** 2 * cp[2] + tt ** 3 * cp[3]


def _arc_param(mask, pts):
    """for every covered pixel, the arc-length fraction of the nearest point on the polyline pts (pixel centres, image coords)"""
    ys, xs = np.nonzero(mask > 0)
    par = np.zeros(mask.shape, np.float32)
    if not len(ys):
        return par
    P = np.stack([xs + 0.5, ys + 0.5], 1)
    seg = np.diff(pts, axis=0)
    L = np.concatenate([[0], np.cumsum(np.hypot(seg[:, 0], seg[:, 1]))])
    best = np.full(len(P), np.inf)
    bpar = np.zeros(len(P))
    for i in range(len(seg)):
        d = seg[i]
        l2 = max(float(d @ d), 1e-9)
        u = np.clip(((P - pts[i]) @ d) / l2, 0, 1)
        q = pts[i] + u[:, None] * d
        dist = np.hypot(*(P - q).T)
        m = dist < best
        best[m] = dist[m]
        bpar[m] = (L[i] + u[m] * math.sqrt(l2)) / L[-1]
    par[ys, xs] = bpar
    return par


def ui_build(G):
    """frames.f4's UI as elements, in its drawing order; each: coverage mask (full frame), ink RGBA (0–255), kind, group, anchor"""
    cam = cam4()
    fq, fb, fm, fs, fn = font(SERIF, 38), font(SERIF_M, 32), font(SANS_R, 21), font(SANS_M, 21), font(SANS_R, 16)
    tl = ImageDraw.Draw(Image.new('L', (8, 8))).textlength
    cx0, cy0, pad = CARD['cx0'], CARD['cy0'], CARD['pad']
    bw = tl(BODY, font=fb)
    cw, ch = bw + 2 * pad, 172.0
    by, bx0 = cy0 + 54, cx0 + pad
    qw = tl(QUES, font=fq)
    qx0, qy = bx0 + (bw - qw) / 2, cy0 - 96

    def span(txt, f, x0, i, j):
        return x0 + tl(txt[:i], font=f), x0 + tl(txt[:j], font=f)
    x02, y02, _ = proj(cam, P02)
    x02, y02 = float(x02[0]), float(y02[0])
    x07, y07, _ = proj(cam, P07)
    x07, y07 = float(x07[0]), float(y07[0])
    els = []

    def add(name, kind, mask, ink, grp, anchor='p02', param=None, Lpx=0.0, idx=0):
        els.append(dict(name=name, kind=kind, mask=mask, ink=ink, grp=grp, anchor=anchor, param=param, Lpx=float(Lpx), idx=idx))
    # dark pill (F4 blurs the RGBA layer with PIL GaussianBlur(14): the coverage gets the same blur here)
    m = Image.new('L', (W, H), 0)
    ImageDraw.Draw(m).rounded_rectangle((qx0 - 40, qy - 34, qx0 + qw + 40, qy + 34), radius=34, fill=255)
    add('dark', 'dark', np.asarray(m.filter(ImageFilter.GaussianBlur(14)), np.float32) / 255.0, (8, 6, 22, 150), 'qA')
    # glow layer (add_glow_layer: σ 10, ×0.35, screen): the card's outline, the question, the two solid match lines
    blur = lambda c: cv2.GaussianBlur(c, (0, 0), 10)  # noqa: E731
    add('glow_card', 'glow', blur(_cover(lambda d: d.rounded_rectangle((cx0, cy0, cx0 + cw, cy0 + ch), radius=18, outline=255, width=7))),
        (255, 190, 106, 255), 'card')
    add('glow_q', 'glow', blur(_cover(lambda d: d.text((qx0, qy), QUES, font=fq, fill=255, anchor='lm'))), (255, 220, 160, 255), 'qA')
    for i, (qi, bi, st) in enumerate(PAIRS):
        if st >= 0.9:
            q0, q1 = span(QUES, fq, qx0, *qi)
            b0, b1 = span(BODY, fb, bx0, *bi)
            pts = _bezier(np.array([(q0 + q1) / 2, qy + 28]), np.array([(b0 + b1) / 2, by - 26]))
            add('glow_line%d' % i, 'glow', blur(_cover(lambda d, p=pts: d.line([tuple(x) for x in p], fill=255, width=9))), (255, 190, 106, 255), 'ln', idx=i)
    # the card: fill, outline, highlights, body, divider, source, similarity.  F4 draws them with PIL into one RGBA layer without blending
    # (later shapes overwrite): the outline band and the three highlights replace the card's fill, so the stars show through the
    # highlights; here the fill has those holes, and each hole is filled with the card's colour until its highlight comes in
    band = _cover(lambda d: d.rounded_rectangle((cx0, cy0, cx0 + cw, cy0 + ch), radius=18, outline=255, width=2))
    hls = []
    for i, (qi, bi, st) in enumerate(PAIRS):
        b0, b1 = span(BODY, fb, bx0, *bi)
        hls.append(_cover(lambda d, b0=b0, b1=b1: d.rounded_rectangle((b0 - 3, by - 24, b1 + 3, by + 24), radius=8, fill=255)))
    fill = _cover(lambda d: d.rounded_rectangle((cx0, cy0, cx0 + cw, cy0 + ch), radius=18, fill=255)) * (1 - band) * (1 - np.maximum.reduce(hls))
    add('card_fill', 'over', fill, (18, 15, 44, 205), 'card')
    for i, hm in enumerate(hls):
        add('hole%d' % i, 'over', hm * (1 - band), (18, 15, 44, 205), 'hole', idx=i)
    add('card_line', 'over', band, (255, 204, 140, 200), 'card')
    for i, (qi, bi, st) in enumerate(PAIRS):
        add('hl%d' % i, 'over', hls[i], (255, 190, 106, int(70 * st)), 'hl', idx=i)
    add('body', 'over', _cover(lambda d: d.text((bx0, by), BODY, font=fb, fill=255, anchor='lm')), (250, 244, 255, 255), 'card')
    add('divider', 'over', _cover(lambda d: d.line((bx0, cy0 + 104, cx0 + cw - pad, cy0 + 104), fill=255, width=1)), (255, 255, 255, 40), 'card')
    add('src', 'over', _cover(lambda d: d.text((bx0, cy0 + 136), SRC, font=fm, fill=255, anchor='lm')), (214, 208, 240, 220), 'card')
    add('sim', 'over', _cover(lambda d: d.text((cx0 + cw - pad, cy0 + 136), SIMTXT, font=fs, fill=255, anchor='rm')), (255, 204, 140, 255), 'card')
    # the question, one character at a time (previz: each rises 18 px into place)
    for j, chr_ in enumerate(QUES):
        xj = qx0 + tl(QUES[:j], font=fq)
        add('q%d' % j, 'over', _cover(lambda d, xj=xj, c=chr_: d.text((xj, qy), c, font=fq, fill=255, anchor='lm')), (255, 242, 216, 255), 'q', idx=j)
    # match lines: underline (grows), the bezier (draws on: solid; fades: dashed), the dot at the body end
    for i, (qi, bi, st) in enumerate(PAIRS):
        q0, q1 = span(QUES, fq, qx0, *qi)
        b0, b1 = span(BODY, fb, bx0, *bi)
        al = int(230 * st)
        um = _cover(lambda d, q0=q0, q1=q1: d.line((q0, qy + 26, q1, qy + 26), fill=255, width=2))
        ys, xs = np.nonzero(um > 0)
        up = np.zeros_like(um)
        up[ys, xs] = np.clip((xs + 0.5 - q0) / max(q1 - q0, 1e-6), 0, 1)
        add('under%d' % i, 'over', um, (255, 204, 140, al), 'ln', param=up, Lpx=q1 - q0, idx=i)
        pts = _bezier(np.array([(q0 + q1) / 2, qy + 28]), np.array([(b0 + b1) / 2, by - 26]))
        if st < 0.9:
            bm = _cover(lambda d, p=pts: [d.line([tuple(p[k]), tuple(p[k + 1])], fill=255, width=2) for k in range(0, len(p) - 1, 4)])
            add('bez%d' % i, 'over', bm, (255, 204, 140, al), 'ln', idx=i)
        else:
            bm = _cover(lambda d, p=pts: d.line([tuple(x) for x in p], fill=255, width=3, joint='curve'))
            Lb = float(np.hypot(*np.diff(pts, axis=0).T).sum())
            add('bez%d' % i, 'over', bm, (255, 204, 140, al), 'ln', param=_arc_param(bm, pts), Lpx=Lb, idx=i)
        p1 = pts[-1]
        add('dot%d' % i, 'over', _cover(lambda d, p1=p1: d.ellipse((p1[0] - 3.5, p1[1] - 3.5, p1[0] + 3.5, p1[1] + 3.5), fill=255)),
            (255, 214, 160, al), 'ln', idx=i)
    add('leader', 'over', _cover(lambda d: d.line((x02 + 18, y02 + 10, cx0, cy0 + 40), fill=255, width=1)), (255, 214, 160, 150), 'open')
    add('lab07', 'over', _cover(lambda d: d.text((x07 - 16, y07 + 30), LAB07, font=fs, fill=255, anchor='rm')), (255, 214, 160, 230), 'lab07',
        anchor='p07')
    pos, sim, amp = sim_stars(G)
    tx, ty, _ = proj(cam, pos)
    for n_, k in enumerate(np.argsort(-sim)[:3]):
        add('num%d' % n_, 'over', _cover(lambda d, k=k: d.text((float(tx[k]) + 10, float(ty[k]) - 12), '%.2f' % sim[k], font=fn, fill=255, anchor='lm')),
            (255, 214, 160, 150), 'lit', anchor='star:%d' % int(k))
    return els, dict(cx0=cx0, cy0=cy0, x02=x02, y02=y02, x07=x07, y07=y07)


def _pack(els):
    """crop every mask to its covered box (+1 px) and shelf-pack them into one atlas (R coverage, G/B arc parameter × 65535)"""
    AW, x, y, rowh = 2048, 0, 0, 0
    recs = []
    for e in els:
        ys, xs = np.nonzero(e['mask'] > 1 / 512)
        x0, y0 = max(0, int(xs.min()) - 1), max(0, int(ys.min()) - 1)
        x1, y1 = min(W, int(xs.max()) + 2), min(H, int(ys.max()) + 2)
        w, h = x1 - x0, y1 - y0
        if x + w > AW:
            x, y, rowh = 0, y + rowh, 0
        recs.append((x, y, x0, y0, w, h))
        x += w + 1
        rowh = max(rowh, h + 1)
    AH = y + rowh
    atlas = np.zeros((AH, AW, 3), np.uint8)
    for e, (ax, ay, x0, y0, w, h) in zip(els, recs):
        atlas[ay:ay + h, ax:ax + w, 0] = (np.clip(e['mask'][y0:y0 + h, x0:x0 + w], 0, 1) * 255 + 0.5).astype(np.uint8)
        if e['param'] is not None:
            p16 = (np.clip(e['param'][y0:y0 + h, x0:x0 + w], 0, 1) * 65535 + 0.5).astype(np.uint32)
            atlas[ay:ay + h, ax:ax + w, 1] = (p16 >> 8).astype(np.uint8)
            atlas[ay:ay + h, ax:ax + w, 2] = (p16 & 255).astype(np.uint8)
    return atlas, recs


def ui_data(G):
    """the elements with their atlas rectangles; masks / params read back from the 8-bit atlas (what the GPU sees)"""
    global _UI
    if _UI is None:
        els, geo = ui_build(G)
        atlas, recs = _pack(els)
        for e, (ax, ay, x0, y0, w, h) in zip(els, recs):
            e.update(ax=ax, ay=ay, x0=x0, y0=y0, w=w, h=h)
            e['m8'] = atlas[ay:ay + h, ax:ax + w, 0].astype(np.float32) / 255.0
            e['p8'] = (atlas[ay:ay + h, ax:ax + w, 1].astype(np.float32) * 256 + atlas[ay:ay + h, ax:ax + w, 2].astype(np.float32)) / 65535.0
        _UI = (els, geo, atlas)
    return _UI


def el_state(e, Wt, cam, geo, G):
    """opacity, line progress and the forward transform of one element: X' = p02 + k·(local(X) + d − p02), local = the card's unfold
    (y scaled 0.06 -> 1 about the card's top, previz) or a character's drop into place; k, the outer opacity: the fold back into #02"""
    g, i, f = e['grp'], e['idx'], Wt['fold']
    op = {'qA': lambda: Wt['qA'], 'card': lambda: Wt['open'], 'open': lambda: Wt['open'], 'hl': lambda: Wt['open'] * Wt['hl'][i],
          'q': lambda: Wt['q'][i] * f, 'ln': lambda: Wt['open'] * Wt['ln'][i], 'lab07': lambda: Wt['lab07'], 'lit': lambda: Wt['lit'],
          'hole': lambda: Wt['open'] * (1 - Wt['hl'][i])}[g]() * f
    prog = Wt['ln'][i] if (g == 'ln' and e['param'] is not None) else 1.0
    x02, y02, _ = proj(cam, P02)
    p02 = np.array([float(x02[0]), float(y02[0])])
    k = 0.25 + 0.75 * f
    if e['anchor'] == 'p02':
        d = p02 - np.array([geo['x02'], geo['y02']])
    elif e['anchor'] == 'p07':
        x, y, _ = proj(cam, P07)
        d = np.array([float(x[0]) - geo['x07'], float(y[0]) - geo['y07']])
    else:
        pos = sim_stars(G)[0][int(e['anchor'].split(':')[1])]
        x, y, _ = proj(cam, pos)
        x4, y4, _ = proj(cam4(), pos)
        d = np.array([float(x[0]) - float(x4[0]), float(y[0]) - float(y4[0])])
    sy = 0.06 + 0.94 * Wt['open'] if g in ('card', 'hl', 'hole') else 1.0
    rise = -18.0 * (1 - Wt['q'][i]) if g == 'q' else 0.0          # previz: each character drops 18 px into place
    return op, prog, p02, k, d, sy, rise


def ui_at(disp, t, cam, Wt, G):
    """composite the UI over the finished display image (float, 0..1): dark -> glow (screen) -> the rest (alpha over), F4's order"""
    els, geo, _ = ui_data(G)
    glow = None
    cy0 = geo['cy0']
    for e in els:
        op, prog, p02, k, d, sy, rise = el_state(e, Wt, cam, geo, G)
        if op < 1e-4:
            continue
        # forward: X -> local (unfold about cy0 / rise) -> + d -> scale k about p02
        def fwd(X, Y):
            ly = cy0 + (Y - cy0) * sy + rise
            return p02[0] + k * (X + d[0] - p02[0]), p02[1] + k * (ly + d[1] - p02[1])
        cx_ = np.array([e['x0'], e['x0'] + e['w']], float)
        cy_ = np.array([e['y0'], e['y0'] + e['h']], float)
        fx, fy = fwd(cx_[[0, 1, 0, 1]], cy_[[0, 0, 1, 1]])
        X0, X1 = max(0, int(math.floor(fx.min())) - 1), min(W, int(math.ceil(fx.max())) + 1)
        Y0, Y1 = max(0, int(math.floor(fy.min())) - 1), min(H, int(math.ceil(fy.max())) + 1)
        if X0 >= X1 or Y0 >= Y1:
            continue
        yy, xx = np.mgrid[Y0:Y1, X0:X1].astype(np.float64)
        px, py = xx + 0.5, yy + 0.5
        lx = (px - p02[0]) / k + p02[0] - d[0]
        ly = (py - p02[1]) / k + p02[1] - d[1]
        sx_ = lx
        sy_ = cy0 + (ly - rise - cy0) / sy
        # bilinear on the element's texels (texel (i, j) centred at (x0 + i + 0.5, y0 + j + 0.5)), zero outside
        u = sx_ - e['x0'] - 0.5
        v = sy_ - e['y0'] - 0.5
        i0, j0 = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
        fu, fv = u - i0, v - j0

        def tap(A, ii, jj):
            ok = (ii >= 0) & (jj >= 0) & (ii < e['w']) & (jj < e['h'])
            out = np.zeros(ii.shape, np.float64)
            out[ok] = A[jj[ok], ii[ok]]
            return out

        def samp(A):
            return ((1 - fu) * (1 - fv) * tap(A, i0, j0) + fu * (1 - fv) * tap(A, i0 + 1, j0) + (1 - fu) * fv * tap(A, i0, j0 + 1)
                    + fu * fv * tap(A, i0 + 1, j0 + 1))
        cov = samp(e['m8'])
        if e['param'] is not None and prog < 1:
            par = samp(e['p8'])
            cov = cov * np.clip((prog - par) * e['Lpx'] + 0.5, 0, 1)
        cov = cov * op
        ink = np.array(e['ink'], np.float64) / 255.0
        if e['kind'] == 'glow':
            if glow is None:
                glow = np.zeros((H, W, 3), np.float64)
            glow[Y0:Y1, X0:X1] += cov[..., None] * ink[:3]
            continue
        if glow is not None:                    # the glow layer goes on right after the dark pill (F4: over(dark) -> glow -> over(img))
            disp = 1 - (1 - disp) * (1 - np.clip(glow * 0.35, 0, 1))
            glow = None
        a = (cov * ink[3])[..., None]
        disp[Y0:Y1, X0:X1] = disp[Y0:Y1, X0:X1] * (1 - a) + ink[:3] * a
    if glow is not None:
        disp = 1 - (1 - disp) * (1 - np.clip(glow * 0.35, 0, 1))
    return disp


# ---------------------------------------------------------------- export (public/ch2final/hit/)
def export(PUB, G):
    os.makedirs(PUB, exist_ok=True)
    sp = sparks()
    SW = max(s['q8'].shape[1] for s in sp)
    rows, row0 = [], 0
    for s in sp:
        rows.append(np.pad(s['q8'], ((0, 0), (0, SW - s['q8'].shape[1]))))
    Image.fromarray(np.concatenate(rows, 0)).convert('RGB').save(os.path.join(PUB, 'sparks.png'))
    sparks_j = []
    for s in sp:
        sparks_j.append(dict(a=s['a'], r=s['r'], size=s['size'], row0=row0, w=int(s['q8'].shape[1]), h=int(s['q8'].shape[0])))
        row0 += s['q8'].shape[0]
    els, geo, atlas = ui_data(G)
    Image.fromarray(atlas).save(os.path.join(PUB, 'ui.png'))
    pos, sim, amp = sim_stars(G)
    out = dict(
        S4=S4, spark_s0=SPARK_S0, waves=WAVES, wave_ang=WAVE_ANG, p02=P02.tolist(), p07=P07.tolist(),
        p07z4=float(proj(cam4(), P07)[2][0]),
        sim=dict(pos=pos.tolist(), amp=amp.tolist()), sparks=sparks_j, shards=shards().tolist(),
        ui=dict(geo=geo, els=[dict(name=e['name'], kind=e['kind'], ink=list(e['ink']), grp=e['grp'], anchor=e['anchor'], idx=e['idx'],
                                   param=e['param'] is not None, Lpx=e['Lpx'], ax=e['ax'], ay=e['ay'], x0=e['x0'], y0=e['y0'], w=e['w'], h=e['h'])
                                for e in els],
                star4={str(int(e['anchor'].split(':')[1])): [float(v[0]) for v in proj(cam4(), pos[int(e['anchor'].split(':')[1])])[:2]]
                       for e in els if e['anchor'].startswith('star:')}),
        keys=dict(T_GRAZE=T_GRAZE, T_HIT=T_HIT, T_OPEN0=T_OPEN0, T_OPEN1=T_OPEN1, T_F4=T_F4, T_HOLD0=T_HOLD0, T_HEAVY=T_HEAVY, T_DROP=T_DROP),
    )
    json.dump(out, open(os.path.join(PUB, 'hit.json'), 'w', encoding='utf-8'), separators=(',', ':'))
    print('hit: %d sparks, %d shards, %d sim stars lit, %d UI elements (atlas %dx%d)' % (len(sp), N_SHARD, int((amp > 0).sum()), len(els),
                                                                                      atlas.shape[1], atlas.shape[0]))
