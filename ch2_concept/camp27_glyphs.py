#!/usr/bin/env python3
"""
第 27 轮（续三）· 问题逐字飞：给 Ch2Camp 出字形贴图
  python camp27_glyphs.py [ask]
照 camp24.py 的 put_glyph / draw_question：每个字在 F0b（0:03）的大小、倾角下画出字形的几张遮罩（2 倍分辨率，和 camp24 渲染时一样），
合成（harness-rag-opening/src/ch2camp/question.ts、gl.ts）按时间把字沿同一条弧摆、按热度上色；火屑、尾迹、光线、光标是一颗颗光点，
参数在 camp.json 的 motion 里（camp24 渲染时记的）。
输出 harness-rag-opening/public/ch2camp/<which>/q/：
  glyphs_m.png  RGB 图集：R = 光晕 g1·(1−a)，G = 内光 g2·(1−a)，B = 字形 a；R、G 开方存（暗处细一点），B 原样
  glyphs_s.png  同一图集位置的投影 sh·(1−a)，开方存（单独一张：不用 PNG 的 alpha，免得浏览器解码时预乘）
  glyphs_e.png  发光层用的光晕遮罩（半分辨率，照 camp24.add_em 缩），开方存
  合成里先解码成线性的半浮点贴图再做 mipmap（开方存的值不能直接让 GPU 插值）
  question.json 每个字在图集里的位置、遮罩左上角在画面里的位置（2 倍分辨率的像素对齐，3.0 s 时逐像素对上），F0b 里的中心、大小、倾角、热度
核对：按 camp24 的顺序（火屑 → 每个字和它的尾迹 → 光线 → 光标）照原样在 2 倍分辨率上重画一遍、再用 8 位贴图照合成的做法叠一遍，
都和拆好的问题层（out24/layers_motion/<which>_text.npz）比，打印差多少级
"""
import sys, os, json, math
import numpy as np, cv2
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import font, SERIF

WHICH = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else 'ask'
S = 2
W, H = 1920, 1080
LAYM = os.path.join(HERE, 'out24', 'layers_motion') + os.sep
OUT = os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2camp', WHICH, 'q') + os.sep


def L(c):
    if isinstance(c, str): c = tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    return (np.asarray(c, np.float32) / 255.0) ** 2.2


def shift(a, dx, dy):
    Mx = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(a, Mx, (a.shape[1], a.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def glyph_patch(ch, size, angle=0.0):
    """camp24.glyph_patch"""
    f = font(SERIF, size * S)
    pad = int(size * S * 1.1)
    w = int(size * S * 1.25) + 2 * pad
    im = Image.new('L', (w, w), 0)
    ImageDraw.Draw(im).text((w / 2, w / 2), ch, font=f, fill=255, anchor='mm')
    if angle: im = im.rotate(angle, resample=Image.BICUBIC, center=(w / 2, w / 2))
    a = np.asarray(im, np.float32) / 255.0
    return a, cv2.GaussianBlur(a, (0, 0), 0.32 * size * S), cv2.GaussianBlur(a, (0, 0), 0.08 * size * S), cv2.GaussianBlur(shift(a, 0, 0.04 * size * S), (0, 0), 0.18 * size * S), w


SHADOW = 0.42                  # put_glyph's default (draw_question doesn't pass one)


def glyph_colours(heat, gold):
    """camp24.put_glyph's colours (alpha 1)"""
    halo = L((255, 196, 110)) * 0.6 * (0.34 + 0.65 * heat + 0.25 * gold) * 1.5
    inner = L((255, 236, 200)) * 1.4 * 0.5 * (0.18 + 0.65 * heat)
    base = L('#FFF5E6') * (1 - gold) + L('#FFC870') * gold
    hw = min(1.0, heat * 0.9)
    col = (base * (1 - hw) + L('#FFFFFF') * hw) * (1.2 + 0.9 * heat)
    return halo, inner, col


class Arc:
    """camp24's question arc: cubic, 2001 samples, arc length, np.gradient tangents"""
    def __init__(self, ctrl):
        self.c = [tuple(map(float, p)) for p in ctrl]
        self.ts = np.linspace(0, 1, 2001)
        self.P = np.array([self.cubic(t) for t in self.ts])
        self.seg = np.r_[0, np.cumsum(np.hypot(*np.diff(self.P, axis=0).T))]
        self.Ltot = self.seg[-1]
        self.gx, self.gy = np.gradient(self.P[:, 0]), np.gradient(self.P[:, 1])

    def cubic(self, t):
        (x0, y0), (x1, y1), (x2, y2), (x3, y3) = self.c
        u = 1 - t
        return (u ** 3 * x0 + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t ** 3 * x3, u ** 3 * y0 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t ** 3 * y3)


# ------------------------------------------------------------------ the S-res canvas of the text group (frame only, the text is inside it)
class Canvas:
    def __init__(self):
        self.b0 = np.zeros((H * S, W * S, 3), np.float32)
        self.b1 = np.ones((H * S, W * S, 3), np.float32)
        self.em = np.zeros((H // 2, W // 2, 3), np.float32)

    def grid(self, x0, y0, x1, y1):
        a, b = max(0, int(math.floor(x0 * S))), min(W * S, int(math.ceil(x1 * S)))
        c, d = max(0, int(math.floor(y0 * S))), min(H * S, int(math.ceil(y1 * S)))
        yy, xx = np.mgrid[c:d, a:b].astype(np.float32)
        return (slice(c, d), slice(a, b)), (xx + 0.5) / S, (yy + 0.5) / S

    def blob(self, x, y, sig, col, amp=1.0, target='em'):
        """camp24.blob"""
        col = np.asarray(col, np.float32)
        if target == 'em':
            cx, cy, s2 = x / 2, y / 2, max(0.35, sig / 2)
            r = int(s2 * 4 + 3)
            x0, x1 = max(0, int(cx - r)), min(W // 2, int(cx + r + 1)); y0, y1 = max(0, int(cy - r)), min(H // 2, int(cy + r + 1))
            if x0 >= x1 or y0 >= y1: return
            yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            self.em[y0:y1, x0:x1] += (np.exp(-((xx + 0.5 - cx) ** 2 + (yy + 0.5 - cy) ** 2) / (2 * s2 * s2)) * amp)[..., None] * col
        else:
            sl, xx, yy = self.grid(x - sig * 4 - 1, y - sig * 4 - 1, x + sig * 4 + 1, y + sig * 4 + 1)
            if xx.size == 0: return
            g = (np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * sig * sig)) * amp)[..., None] * col
            self.b0[sl] += g; self.b1[sl] += g

    def put_glyph(self, ch, x, y, size, heat, angle, gold, shadow=SHADOW):
        """camp24.put_glyph (alpha 1) on both canvases + its emissive (camp24.add_em)"""
        a, g1, g2, sh, w = glyph_patch(ch, size, angle)
        ox, oy = int(round(x * S - w / 2)), int(round(y * S - w / 2))
        sl = (slice(oy, oy + w), slice(ox, ox + w))
        halo, inner, col = glyph_colours(heat, gold)
        for b in (self.b0, self.b1):
            b[sl] *= (1 - np.clip(sh * shadow, 0, 1))[..., None]
            b[sl] += g1[..., None] * halo
            b[sl] += (g2 * 0.5 * (0.18 + 0.65 * heat))[..., None] * L((255, 236, 200)) * 1.4
            b[sl] = b[sl] * (1 - a[..., None]) + col * a[..., None]
        add_em(self.em, ox, oy, w, w, g1[..., None] * halo * 0.7)
        return a, g1, g2, sh, w, ox, oy

    def result(self):
        b0 = cv2.resize(self.b0, (W, H), interpolation=cv2.INTER_AREA)
        b1 = cv2.resize(self.b1, (W, H), interpolation=cv2.INTER_AREA)
        return b0, np.clip(1 - (b1 - b0).mean(-1), 0, 1), self.em


def em_patch_box(ox, oy, w, h):
    """camp24.add_em's placement of an S-res patch at (ox, oy) on the half-res emissive layer"""
    ex, ey = int(round(ox / S / 2)), int(round(oy / S / 2))
    tw, th = max(1, int(round(w / S / 2))), max(1, int(round(h / S / 2)))
    return ex, ey, tw, th


def add_em(EM, ox, oy, w, h, rgb):
    ex, ey, tw, th = em_patch_box(ox, oy, w, h)
    small = cv2.resize(rgb.astype(np.float32), (tw, th), interpolation=cv2.INTER_AREA)
    x0, y0 = max(0, ex), max(0, ey); x1, y1 = min(EM.shape[1], ex + tw), min(EM.shape[0], ey + th)
    EM[y0:y1, x0:x1] += small[y0 - ey:y1 - ey, x0 - ex:x1 - ex]


def question_ops(cv, arc, motion, glyph_fn):
    """camp24.draw_question's drawing order with the recorded parameters; glyph_fn(i, g) draws glyph i"""
    for u, n, sg_, am_ in motion['dust']:
        t = float(np.interp(u * arc.Ltot, arc.seg, arc.ts)); x, y = arc.cubic(t)
        j = int(t * 2000); nn = math.hypot(arc.gx[j], arc.gy[j]); nx, ny = -arc.gy[j] / nn, arc.gx[j] / nn
        cv.blob(x + nx * n, y + ny * n, sg_, L((255, 190, 110)), am_, target='img')
    for i, g in enumerate(motion['glyphs']):
        glyph_fn(i, g)
        t = g['t']; sz = g['size']; heat = g['heat']
        for q in range(9):
            tt = max(0.0, t - 0.0042 * (q + 1))
            ex, ey = arc.cubic(tt)
            cv.blob(ex, ey + sz * 0.34, 0.9, L((255, 200, 120)), 0.22 * (1 - (q + 1) / 10) * (0.5 + heat), target='img')
    for t in np.linspace(0.0, 0.985, 520):
        x, y = arc.cubic(float(t))
        cv.blob(x, y, 0.9, L((255, 214, 150)), 0.10 * (1 - t) ** 0.7 + 0.02, target='img')
        cv.blob(x, y, 3.0, L((255, 190, 110)), 0.012 * (1 - t) + 0.003)
    bx, by = arc.cubic(0.0)
    cv.blob(bx, by, 2.2, L((255, 255, 255)), 1.6, target='img')
    cv.blob(bx, by, 4.5, L('#FFE2A8'), 0.55, target='img')
    cv.blob(bx, by, 9.0, L('#FFE2A8'), 0.5)
    cv.blob(bx, by, 26.0, L((255, 196, 110)), 0.08)


def q8(v, sq):
    """8-bit storage: sqrt-encoded (sq) or linear"""
    v = np.clip(v, 0, 1)
    return np.round((np.sqrt(v) if sq else v) * 255).astype(np.uint8)


def dq8(b, sq):
    v = b.astype(np.float32) / 255.0
    return v * v if sq else v


if __name__ == '__main__':
    info = json.load(open(LAYM + '%s_info.json' % WHICH, encoding='utf-8'))
    man = json.load(open(LAYM + '%s_layers.json' % WHICH, encoding='utf-8'))
    PL, PT = man['pad'][0], man['pad'][1]
    motion = info['motion']
    arc = Arc(info['arc'])
    assert abs(arc.Ltot - motion['arc_len']) < 1e-6, (arc.Ltot, motion['arc_len'])
    os.makedirs(OUT, exist_ok=True)

    # 1. reference: camp24's own drawing, S-res, from the recorded parameters
    ref = Canvas()
    patches = []
    def ref_glyph(i, g):
        patches.append(ref.put_glyph(g['ch'], g['x'], g['y'], g['size'], g['heat'], g['tilt'], g['gold']))
    question_ops(ref, arc, motion, ref_glyph)
    C_ref, A_ref, E_ref = ref.result()

    # 2. the sprites: per glyph the S-res masks (trimmed to their content), 8-bit; the emissive mask as add_em scales it
    sprites, ems = [], []
    for i, (g, (a, g1, g2, sh, w, ox, oy)) in enumerate(zip(motion['glyphs'], patches)):
        m = np.stack([g1 * (1 - a), g2 * (1 - a), a, sh * (1 - a)], -1)
        m8 = np.pad(np.stack([q8(m[..., 0], True), q8(m[..., 1], True), q8(m[..., 2], False), q8(m[..., 3], True)], -1), ((2, 2), (2, 2), (0, 0)))
        ox_, oy_ = ox - 2, oy - 2
        nz = np.nonzero(m8.max(-1) > 0)
        y0, y1, x0, x1 = nz[0].min(), nz[0].max() + 1, nz[1].min(), nz[1].max() + 1
        x0 -= (ox_ + x0) % 2; y0 -= (oy_ + y0) % 2; x1 += (ox_ + x1) % 2; y1 += (oy_ + y1) % 2     # whole 2x2 blocks of the frame's pixels
        sprites.append((m8[y0:y1, x0:x1], ox_ + x0, oy_ + y0))
        ex, ey, tw, th = em_patch_box(ox, oy, w, w)
        e = cv2.resize(g1.astype(np.float32), (tw, th), interpolation=cv2.INTER_AREA)
        ems.append((q8(e, True), ex, ey))

    # atlas: shelf packing at even texels (the mip levels' 2x2 blocks = the frame's pixels at 3.0 s), 8 texel gaps (mip level 2
    # still doesn't reach a neighbour)
    def pack(items, width):
        x = y = rowh = 0; pos = []
        for arr in items:
            h_, w_ = arr.shape[:2]
            if x + w_ + 8 > width: x, y, rowh = 0, y + rowh + 8, 0
            pos.append((x + 4, y + 4)); x += w_ + 8 + (w_ % 2); rowh = max(rowh, h_ + (h_ % 2))
        return pos, y + rowh + 8
    aw = 1536
    pos, ah = pack([s[0] for s in sprites], aw)
    atlas = np.zeros((ah, aw, 4), np.uint8)
    for (arr, _, _), (px, py) in zip(sprites, pos): atlas[py:py + arr.shape[0], px:px + arr.shape[1]] = arr
    ew = 256
    epos, eh = pack([e[0] for e in ems], ew)
    eatlas = np.zeros((eh, ew), np.uint8)
    for (arr, _, _), (px, py) in zip(ems, epos): eatlas[py:py + arr.shape[0], px:px + arr.shape[1]] = arr
    Image.fromarray(np.ascontiguousarray(atlas[..., :3]), 'RGB').save(OUT + 'glyphs_m.png', optimize=True)
    Image.fromarray(np.ascontiguousarray(atlas[..., 3]), 'L').save(OUT + 'glyphs_s.png', optimize=True)
    Image.fromarray(eatlas, 'L').save(OUT + 'glyphs_e.png', optimize=True)
    meta = {'S': S, 'atlas': [aw, ah], 'eatlas': [ew, eh], 'shadow': SHADOW, 'glyphs': []}
    for g, (arr, sx, sy), (px, py), (earr, ex, ey), (qx, qy) in zip(motion['glyphs'], sprites, pos, ems, epos):
        meta['glyphs'].append({**g, 'rect': [int(px), int(py), int(arr.shape[1]), int(arr.shape[0])], 'origin': [sx / S, sy / S],
                               'erect': [int(qx), int(qy), int(earr.shape[1]), int(earr.shape[0])], 'eorigin': [ex * 2.0, ey * 2.0]})
    json.dump(meta, open(OUT + 'question.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('atlas %dx%d %.0f KB (+ shadow %.0f KB), em atlas %dx%d %.0f KB' % (aw, ah, os.path.getsize(OUT + 'glyphs_m.png') / 1024, os.path.getsize(OUT + 'glyphs_s.png') / 1024,
                                                                         ew, eh, os.path.getsize(OUT + 'glyphs_e.png') / 1024))

    # 3. the compositor's way: glyph sprites at final res (2x2 box of the S-res masks = bilinear at the pixel centres), premultiplied
    #    over; blobs evaluated at the S-res sample points and box-averaged (additive)
    spr = Canvas()
    C_s = np.zeros((H, W, 3), np.float32); A_s = np.zeros((H, W), np.float32); E_s = np.zeros((H // 2, W // 2, 3), np.float32)
    def flush_blobs():
        global C_s
        C_s += cv2.resize(spr.b0, (W, H), interpolation=cv2.INTER_AREA); spr.b0[:] = 0; spr.b1[:] = 1
    def spr_glyph(i, g):
        global C_s, A_s
        flush_blobs()
        arr, sx, sy = sprites[i]
        m = np.stack([dq8(arr[..., 0], True), dq8(arr[..., 1], True), dq8(arr[..., 2], False), dq8(arr[..., 3], True)], -1)
        md = cv2.resize(m, (arr.shape[1] // 2, arr.shape[0] // 2), interpolation=cv2.INTER_AREA)
        X0, Y0 = sx // 2, sy // 2
        halo, inner, col = glyph_colours(g['heat'], g['gold'])
        Cg = md[..., 0:1] * halo + md[..., 1:2] * inner + md[..., 2:3] * col
        Ag = md[..., 2] + SHADOW * md[..., 3]
        sl = (slice(Y0, Y0 + md.shape[0]), slice(X0, X0 + md.shape[1]))
        C_s[sl] = Cg + (1 - Ag[..., None]) * C_s[sl]
        A_s[sl] = Ag + (1 - Ag) * A_s[sl]
        earr, ex, ey = ems[i]
        E_s[ey:ey + earr.shape[0], ex:ex + earr.shape[1]] += dq8(earr, True)[..., None] * halo * 0.7
    question_ops(spr, arc, motion, spr_glyph)
    flush_blobs()
    E_s += spr.em

    # 4. compare with the split text layer (frame part)
    with np.load(LAYM + '%s_text.npz' % WHICH) as z:
        Cb, Ab, Eb = z['C'].astype(np.float32), z['A'].astype(np.float32), z['E'].astype(np.float32)
    Cb, Ab, Eb = Cb[PT:PT + H, PL:PL + W], Ab[PT:PT + H, PL:PL + W], Eb[PT // 2:PT // 2 + H // 2, PL // 2:PL // 2 + W // 2]
    enc = lambda x: np.clip(np.maximum(x, 0) / (1 + np.maximum(x, 0)), 0, 1) ** (1 / 2.2) * 255
    for tag, C_, A_, E_ in (('camp24 redrawn', C_ref, A_ref, E_ref), ('8-bit sprites', C_s, A_s, E_s)):
        dc = np.abs(enc(C_) - enc(Cb)).max(-1); da = np.abs(A_ - Ab) * 255; de = np.abs(enc(E_) - enc(Eb)).max(-1)
        print('%-15s colour mean %.3f max %.1f (99.9%% %.1f) | alpha mean %.3f max %.1f | emissive mean %.3f max %.1f' % (
            tag, dc.mean(), dc.max(), np.percentile(dc, 99.9), da.mean(), da.max(), de.mean(), de.max()))
    if '--diag' in sys.argv:
        da = np.abs(A_ref - Ab) * 255
        y, x = np.unravel_index(np.argmax(da), da.shape)
        print('alpha max at', x, y, 'ref', A_ref[y, x], 'baked', Ab[y, x])
        ys, xs = np.nonzero(da > 2); print('alpha >2 px:', len(xs), 'bbox', xs.min(), xs.max(), ys.min(), ys.max())
        for g in motion['glyphs']:
            r = int(g['size'] * 1.8)
            sub = da[int(g['y']) - r:int(g['y']) + r, int(g['x']) - r:int(g['x']) + r]
            print('  %s max %.1f mean %.2f' % (g['ch'], sub.max(), sub.mean()))
