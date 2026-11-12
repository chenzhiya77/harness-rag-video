#!/usr/bin/env python3
"""
第 30 轮（续 28）· 星云 ④ 6.0–11.0 s 侧看开场（没有关键帧；续 24 定的：照块面画）。final30_nebula 在 t < 11.0 s 用这里的：
  weights(t)   权重（导进 neb.json 的行）：字的透明度、尘埃的淡入淡出（6.0–6.3 s 起，9.5–10.5 s 星系转进画以后淡掉）、「？」和点、
               环 7.85–8.15 s 显出来（字飞到了）、钻石环的小星芒（T_ECL1 10.24 s 前后 0.3 s）
  glyphs       问题的 13 个字（连逗号）照预演（world1.ts）的路线：串在「？」前面、沿星球的航线飘，6.9–7.9 s 从两侧飞回来、落到环上
               自己那个字的位置（环的字条的排法）；画法照 Ch2Camp 0–6 s 飞进眼睛的那些字（camp24.put_glyph：衬线粗体、投影、暖金的光晕、
               内光、象牙白到热白的字身，每个字的热度、金色照 Ch2Camp），字形先在 96 px 上画好，按投影的大小 3 × 3 超采样缩放
  dot / qmark  「？」6.0–6.55 s（同一套字）；点用关键帧的星（add_star_sprite）6.05–7.05 s，一边胀成星球（m15.planet_scale）一边淡掉
  dust         预演的 1600 粒前景尘埃，画成小星点（σ 随距离、跟着快门拉长）；星球前后分两遍（被星球挡住的在星球之前画）
  diamond      银心从星球右上的边上出来那一刻（m15.T_ECL1），在边上点一颗关键帧画法的星芒，0.3 s
星系、星球、问题环照 F1（final30_nebula.look 在 11.0 s 以前就是 F1 的参数），曝光用 F1 的（表的第一格）。
"""
import json, math, os, sys

import cv2
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import add_star_sprite, font, hexlin, norm, smoothstep, soft_layer, SERIF  # noqa: E402
import m15 as M  # noqa: E402

W, H = 1920, 1080
T0, T_DOT, T_FORM, T_NEAR, T_ECL1, T_F1 = M.T0, M.T_DOT, M.T_FORM, M.T_NEAR, M.T_ECL1, M.T_F1
SKY = json.load(open(os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2previz', 'sky.json'), encoding='utf-8'))
QS = list(SKY['question'])          # 14: 13 characters + '？'
NQ = len(QS) - 1
SREF = 96                           # the glyph patches are drawn at this font size (camp24.glyph_patch, S = 1)
DUST = np.asarray(SKY['dust'], np.float64)
DUST_FADE = (9.5, 10.5)


def sstep(a, b, x):
    return float(smoothstep(a, b, np.asarray(x, float)))


def weights(t):
    """neutral from 11.0 s on (the sample and later are unchanged)"""
    xd = (t - T_ECL1) / 0.32
    return dict(
        gop=0.9 * sstep(T0, T0 + 0.3, t) * (1 - sstep(T_NEAR - 0.25, T_NEAR - 0.05, t)),
        dust=1.2 * sstep(T0, T0 + 0.3, t) * (1 - sstep(DUST_FADE[0], DUST_FADE[1], t)),
        qop=0.9 * sstep(T0, T0 + 0.2, t) * (1 - sstep(T_DOT, T_DOT + 0.4, t)),
        dot=sstep(T0 + 0.05, T0 + 0.45, t) * (1 - 0.7 * sstep(T_DOT + 0.4, T_FORM, t)) * (1 - sstep(T_FORM + 0.1, T_FORM + 0.3, t)),
        dgrow=sstep(T0, T_DOT, t) * (1 - sstep(T_DOT, T_FORM, t)),
        ring_in=sstep(T_NEAR - 0.35, T_NEAR - 0.05, t),
        dia=sstep(-0.15, 0.05, xd) * (1 - sstep(0.15, 1.0, xd)),
        bgk=sstep(T0, T0 + 0.3, t),            # Ch2Camp ends on a flat #07061A: the keyframes' background gradient and vignette come in
    )


# ---------------------------------------------------------------- Ch2Camp's glyphs (camp24.put_glyph), drawn once at SREF
_ATLAS = None


def _shift(a, dx, dy):
    return cv2.warpAffine(a, np.float32([[1, 0, dx], [0, 1, dy]]), (a.shape[1], a.shape[0]), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def atlas():
    """per glyph (13 + '？'): coverage a, halo g1, inner glow g2, shadow sh (camp24.glyph_patch at SREF, upright); heat / gold as Ch2Camp"""
    global _ATLAS
    if _ATLAS is None:
        pad = int(SREF * 1.1)
        w = int(SREF * 1.25) + 2 * pad
        out = []
        for i, ch in enumerate(QS):
            im = Image.new('L', (w, w), 0)
            ImageDraw.Draw(im).text((w / 2, w / 2), ch, font=font(SERIF, SREF), fill=255, anchor='mm')
            a = np.asarray(im, np.float32) / 255.0
            chans = [a, cv2.GaussianBlur(a, (0, 0), 0.32 * SREF), cv2.GaussianBlur(a, (0, 0), 0.08 * SREF),
                     cv2.GaussianBlur(_shift(a, 0, 0.04 * SREF), (0, 0), 0.18 * SREF)]
            q8 = [(np.clip(c, 0, 1) * 255 + 0.5).astype(np.uint8) for c in chans]
            heat = math.exp(-0.42 * (len(QS) - 1 - i))
            out.append(dict(ch=ch, q8=q8, m=[q.astype(np.float32) / 255.0 for q in q8], heat=heat, gold=0.2 * (1 - i / len(QS))))
        _ATLAS = dict(w=w, gl=out)
    return _ATLAS


def glyph_colors(heat, gold):
    """camp24.put_glyph's colours for one glyph (linear)"""
    halo = (np.array([255, 196, 110], np.float32) / 255) ** 2.2 * 0.6 * (0.34 + 0.65 * heat + 0.25 * gold) * 1.5
    inner = (np.array([255, 236, 200], np.float32) / 255) ** 2.2 * 1.4 * 0.5 * (0.18 + 0.65 * heat)
    base = hexlin('#FFF5E6') * (1 - gold) + hexlin('#FFC870') * gold
    hw = min(1.0, heat * 0.9)
    body = (base * (1 - hw) + hexlin('#FFFFFF') * hw) * (1.2 + 0.9 * heat)
    return halo.astype(np.float32), inner.astype(np.float32), body.astype(np.float32)


SUB = (np.arange(3) + 0.5) / 3


def sample_patch(chans, w, cx, cy, fpx):
    """the patch (w × w texels, SREF font) placed with its centre at (cx, cy), font size fpx on screen: 3 × 3 supersampled bilinear.
    Returns the screen box and the 4 channels"""
    s = SREF / fpx                                     # texels per screen px
    half = w / 2 / s
    X0, X1 = max(0, int(math.floor(cx - half))), min(W, int(math.ceil(cx + half)))
    Y0, Y1 = max(0, int(math.floor(cy - half))), min(H, int(math.ceil(cy + half)))
    if X0 >= X1 or Y0 >= Y1:
        return None
    yy, xx = np.mgrid[Y0:Y1, X0:X1].astype(np.float64)
    acc = [np.zeros(xx.shape, np.float64) for _ in chans]
    for sj in SUB:
        for si in SUB:
            u = (xx + si - cx) * s + w / 2 - 0.5
            v = (yy + sj - cy) * s + w / 2 - 0.5
            i0, j0 = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
            fu, fv = u - i0, v - j0
            for c, A in enumerate(chans):
                def tap(ii, jj):
                    ok = (ii >= 0) & (jj >= 0) & (ii < w) & (jj < w)
                    o = np.zeros(ii.shape, np.float64)
                    o[ok] = A[jj[ok], ii[ok]]
                    return o
                acc[c] += (1 - fu) * (1 - fv) * tap(i0, j0) + fu * (1 - fv) * tap(i0 + 1, j0) + (1 - fu) * fv * tap(i0, j0 + 1) + fu * fv * tap(i0 + 1, j0 + 1)
    return (Y0, Y1, X0, X1), [a / 9.0 for a in acc]


def put_glyph(hdr, gi, cx, cy, fpx, alpha):
    """camp24.put_glyph on the HDR: shadow (×), halo + inner glow (+), the body (alpha over)"""
    A = atlas()
    g = A['gl'][gi]
    r = sample_patch(g['m'], A['w'], cx, cy, fpx)
    if r is None or alpha < 1e-4:
        return
    (Y0, Y1, X0, X1), (a, g1, g2, sh) = r
    halo, inner, body = glyph_colors(g['heat'], g['gold'])
    reg = hdr[Y0:Y1, X0:X1]
    reg *= (1 - np.clip(sh * 0.42 * alpha, 0, 1))[..., None]
    reg += (g1 * alpha)[..., None] * halo + (g2 * alpha)[..., None] * inner
    aa = (a * alpha)[..., None]
    hdr[Y0:Y1, X0:X1] = reg * (1 - aa) + body * aa


# ---------------------------------------------------------------- the glyphs' paths (world1.ts)
def strip_u(k):
    """u of character k's centre in the ring strip (planet.make_text_strip's layout, first of the 3 repeats)"""
    import frames as FR
    f = font(SERIF, 96)
    adv = [f.getlength(c) + 9.6 for c in FR.Q_TEXT]
    return (sum(adv[:k]) + adv[k] / 2) / (sum(adv) * 3)


_SU = None


def strip_us():
    global _SU
    if _SU is None:
        _SU = [strip_u(k) for k in range(NQ)]
    return _SU


def ring_pt(t, u, rfrac=0.5):
    import final30_nebula as NB
    s = M.state(t)
    n = norm(M.ring_normal(t))
    e1, e2 = NB.ring_basis(t, n)
    phi = 2 * math.pi * (u - (1 / 6 - 0.012 * (t - 11.0)))
    r = (1.36 + (1.68 - 1.36) * rfrac) * M.R
    return np.asarray(s['P']) + (math.cos(phi) * e1 + math.sin(phi) * e2) * r


def glyph_states(t):
    """world1.ts: strung ahead along the planet's line of flight, flying back to their slots on the ring by T_NEAR"""
    if t > T_NEAR + 0.05:
        return []
    P = np.asarray(M.state(t)['P'], float)
    hdir = norm(np.asarray(M.state(min(t + 0.05, T_F1))['P'], float) - P)
    sdr = norm(np.cross(hdir, [0, 1.0, 0]))
    upr = np.cross(sdr, hdir)
    us = strip_us()
    out = []
    for k in range(NQ):
        j = NQ - 1 - k
        st = (P + hdir * (0.75 + 0.42 * j) + upr * (0.1 * math.sin(1.3 * k) + 0.01 * math.cos(t * 1.3 + 2 * k))
              + sdr * (0.12 * math.cos(0.9 * k) + 0.012 * math.sin(t * 1.7 + k)))
        tgt = ring_pt(t, us[k])
        mid = 0.5 * (st + tgt) + upr * ((1 if k % 2 else -1) * 0.55) - hdir * 0.35
        u = sstep(T_FORM + 0.25 + 0.04 * k, T_NEAR - 0.45 + 0.03 * k, t)
        a, b = st + (mid - st) * u, mid + (tgt - mid) * u
        out.append((k, a + (b - a) * u, 0.17 - 0.08 * u))
    return out


def glyphs_at(hdr, t, cam, Wt, zP, behind):
    """the 13 glyphs (and '？' while it is on), far to near, the half behind / in front of the planet"""
    items = []
    if Wt['gop'] > 1e-4:
        for k, p, sz in glyph_states(t):
            items.append((k, p, sz, Wt['gop']))
    if Wt['qop'] > 1e-4:
        s = M.state(t)
        items.append((NQ, np.asarray(s['P'], float) + np.asarray(s['u']) * 0.075, 0.22, Wt['qop']))
    drawn = []
    for gi, p, sz, op in items:
        x, y, z = cam.project(np.asarray(p, float)[None])
        z = float(z[0])
        if z <= 0.05 or (z > zP) != behind:
            continue
        drawn.append((z, gi, float(x[0]), float(y[0]), cam.F * sz * 0.72 / z, op))
    for z, gi, x, y, fpx, op in sorted(drawn, key=lambda d: (-d[0], d[1])):
        put_glyph(hdr, gi, x, y, fpx, op)


# ---------------------------------------------------------------- dust, the dot, the diamond-ring flare
def dust_at(hdr, cam, cam0, Wt, zmin, zmax):
    """the previz's foreground dust as tiny soft points: σ = 0.0175 gu · F / z · 0.3 (0.6–5 px, half octaves), streaked over the shutter"""
    amp = Wt['dust']
    if amp < 1e-4:
        return
    x1, y1, z1 = cam.project(DUST)
    x0, y0, z0 = cam0.project(DUST)
    m = (z1 > 0.05) & (z0 > 0.05) & (z1 >= zmin) & (z1 < zmax) & (x1 > -40) & (x1 < W + 40) & (y1 > -40) & (y1 < H + 40)
    if not m.any():
        return
    x0, y0, x1, y1, z1 = x0[m], y0[m], x1[m], y1[m], z1[m]
    sig = np.clip(0.0175 * cam.F / z1 * 0.3, 0.6, 5.0)
    lev = np.round(np.log2(sig) * 2) / 2
    col = hexlin('#9FA8FF')
    for L in np.unique(lev):
        j = lev == L
        n = np.clip(np.ceil(np.hypot(x1[j] - x0[j], y1[j] - y0[j]) / 0.7), 1, 300).astype(np.int64)
        idx = np.repeat(np.arange(int(j.sum())), n)
        off = np.cumsum(n) - n
        tt = ((np.arange(idx.size) - off[idx]) + 0.5) / n[idx]
        xs = x0[j][idx] + tt * (x1[j] - x0[j])[idx]
        ys = y0[j][idx] + tt * (y1[j] - y0[j])[idx]
        wt = ((amp / n[idx])[:, None] * col[None]).astype(np.float32)
        hdr += soft_layer(H, W, xs, ys, wt, float(2 ** L))


def dot_at(hdr, t, cam, Wt):
    """the '？' dot: a keyframe star (add_star_sprite) that grows a little, then goes as the planet swells round it"""
    if Wt['dot'] <= 1e-4:
        return
    x, y, z = cam.project(np.asarray(M.state(t)['P'], float)[None])
    if z[0] > 0.05:
        a = Wt['dot']
        add_star_sprite(hdr, float(x[0]), float(y[0]), hexlin('#FFF2D8'), amp=0.8 * a, core=1.6, halo=8.0 + 20.0 * Wt['dgrow'], spikes=0.3 * a,
                        spike_len=40.0, angle=math.radians(10))


def diamond_at(hdr, t, cam, Wt):
    """10.24 s: where the galaxy core comes out past the planet's limb, a keyframe star flare (the previz's 「钻石环」)"""
    a = Wt['dia']
    if a <= 1e-4:
        return
    P = np.asarray(M.state(t)['P'], float)
    toC = norm(-P)
    vv = norm(P - cam.pos)
    limb = norm(toC - (toC @ vv) * vv)
    x, y, z = cam.project((P + limb * M.R * 1.02)[None])
    if z[0] > 0.05:
        add_star_sprite(hdr, float(x[0]), float(y[0]), hexlin('#FFF4DE'), amp=1.4 * a, core=2.2, halo=14.0, spikes=0.6 * a, spike_len=110.0,
                        anamorph=0.25 * a, ana_len=300.0, angle=math.radians(8))


# ---------------------------------------------------------------- export (public/ch2final/open/)
def export(PUB):
    os.makedirs(PUB, exist_ok=True)
    A = atlas()
    w, n = A['w'], len(A['gl'])
    cols = 7
    rows_ = (n + cols - 1) // cols
    img = np.zeros((rows_ * w, cols * w, 3), np.uint8)
    shd = np.zeros((rows_ * w, cols * w), np.uint8)
    pos = []
    for i, g in enumerate(A['gl']):
        r, c = divmod(i, cols)
        img[r * w:(r + 1) * w, c * w:(c + 1) * w] = np.stack(g['q8'][:3], -1)
        shd[r * w:(r + 1) * w, c * w:(c + 1) * w] = g['q8'][3]
        halo, inner, body = glyph_colors(g['heat'], g['gold'])
        pos.append(dict(x=c * w, y=r * w, halo=halo.tolist(), inner=inner.tolist(), body=body.tolist()))
    Image.fromarray(img).save(os.path.join(PUB, 'glyphs.png'))
    Image.fromarray(shd).convert('RGB').save(os.path.join(PUB, 'shadow.png'))
    out = dict(w=w, sref=SREF, glyphs=pos, strip_u=strip_us(), dust=DUST.tolist(), nq=NQ, R=M.R,
               keys=dict(T0=T0, T_DOT=T_DOT, T_FORM=T_FORM, T_NEAR=T_NEAR, T_ECL1=T_ECL1, T_F1=T_F1))
    json.dump(out, open(os.path.join(PUB, 'open.json'), 'w', encoding='utf-8'), separators=(',', ':'))
    print('open: %d glyph patches %d px (atlas %dx%d), %d dust motes' % (n, w, img.shape[1], img.shape[0], len(DUST)))
