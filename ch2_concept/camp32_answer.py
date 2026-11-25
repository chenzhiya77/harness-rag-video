#!/usr/bin/env python3
"""
第 32 轮 · S11 回答气泡的新版式：给 Ch2Camp 出贴图（harness-rag-opening/public/ch2camp/<which>/a32/）
  python camp32_answer.py [ask]
先给答案那个词，再给一句话（docs/ch2_r32_proposal.md §4 S11）：
  第 1 行  「莫贺延碛。」  84 px、金色
  第 2 行  「玄奘在那里四夜五日滴水未进」① 「，」   50 px
  第 3 行  「那是八百里沙河」② 「。」 光标「·」      50 px
三行放不进胶囊，气泡改成圆角 70 px 的板；答案珠落地时半径 100 px，四个字先缩在珠里，珠摊开成板时长到 84 px。
版式在这里直接排（不经过 camp24.py 的 draw_bubble：这一轮的 hero 帧由合成出，定稿以后就是新的关键帧）；
字形的遮罩、出处珠的画法照 camp27_glyphs.py / camp27_answer.py（同一种编码），合成 src/ch2camp/answer.ts 按 answer.json 摆。
旧版式的贴图 a/ 不动（Ch2Camp 不传 ans32 时用它，和原来逐像素一样）。
"""
import sys, os, json, math
import numpy as np, cv2
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import font, SERIF, SANS_M
import camp27_glyphs as G

WHICH = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else 'ask'
S = G.S
OUT = os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2camp', WHICH, 'a32') + os.sep
SHADOW = 0.3

BIG, BODY = 84.0, 50.0
X0, Y0 = 826.0, 152.0            # the board's top-left: clear of the horse's muzzle (x 789), under the two amber stars (y 132 / 90);
PADX, PADT, PADB = 58.0, 24.0, 30.0   # its bottom (y 445) stays above the duck's hat (y 450)
RADIUS = 70.0
PEARL_R = 100.0                  # the answer bead when it lands (the return's bead is 88 px)
LINES = [
    (BIG, [('莫贺延碛', 'gold'), ('。', 'gold')]),
    (BODY, [('玄奘在那里四夜五日滴水未进', ''), ('①', 'bead'), ('，', '')]),
    (BODY, [('那是八百里沙河', ''), ('②', 'bead'), ('。', ''), ('·', 'cursor')]),
]
GAP1 = 14.0                      # between the answer word and the sentence
LH = BODY * 1.5                  # the sentence's line height
BEAD_K = 0.37                    # a source bead's radius over the glyph size (F11's capsule: 0.31)


def layout():
    dt = ImageDraw.Draw(Image.new('L', (8, 8)))
    fonts = {BIG: font(SERIF, BIG * S), BODY: font(SERIF, BODY * S)}
    items, widths = [], []
    y = Y0 + PADT
    for li, (size, parts) in enumerate(LINES):
        cy = y + size * 0.5 + (4.0 if size == BIG else 0.0)
        x = X0 + PADX
        for t_, kind in parts:
            if kind == 'bead':
                items.append(dict(kind='bead', x=float(x + size * 0.42), y=float(cy + size * 0.04), line=li, size=float(size)))
                x += size * 0.84
            elif kind == 'cursor':
                items.append(dict(kind='cursor', x=float(x + size * 0.24), y=float(cy + size * 0.08), line=li))
                x += size * 0.5
            else:
                for ch in t_:
                    cw = dt.textlength(ch, font=fonts[size]) / S
                    items.append(dict(kind='glyph', ch=ch, x=float(x + cw / 2), y=float(cy), size=float(size), gold=1.0 if kind == 'gold' else 0.0, line=li))
                    x += cw
        widths.append(x - (X0 + PADX))
        y += (size * 1.12 + GAP1) if size == BIG else LH
    y1 = y - LH + BODY * 1.12 + PADB
    box = [X0, Y0, round(X0 + PADX * 2 + max(widths)), round(y1)]
    return dict(bubble=box, items=items, widths=widths)


def bead_sprite(i, bx, by, size):
    """camp27_answer.bead_sprite at the sentence's size: a lit amber ball + its number, on black and on white -> premultiplied colour, alpha"""
    rr = size * BEAD_K
    m = int(math.ceil(rr + 6))
    x0, y0 = int(math.floor((bx - m) * S)), int(math.floor((by - m) * S))
    x0 -= x0 % 2; y0 -= y0 % 2
    n_ = int(math.ceil(2 * m * S)) + 4; n_ += n_ % 2
    yy, xx = np.mgrid[y0:y0 + n_, x0:x0 + n_].astype(np.float32)
    xx, yy = (xx + 0.5) / S, (yy + 0.5) / S
    out = []
    for bgv in (0.0, 1.0):
        img = np.full((n_, n_, 3), bgv, np.float32)
        d2 = np.sqrt((xx - bx) ** 2 + (yy - by) ** 2)
        inb = (np.abs(xx - bx) <= rr + 3) & (np.abs(yy - by) <= rr + 3)
        cov = np.clip((rr - d2) * S + 0.5, 0, 1) * inb
        sh_ = np.clip(np.sqrt((xx - bx + rr * 0.35) ** 2 + (yy - by + rr * 0.4) ** 2) / rr, 0, 1)[..., None]
        col = G.L((255, 214, 140)) * (2.6 - 1.4 * sh_) * G.L((255, 170, 70))
        img = img * (1 - cov[..., None]) + col * cov[..., None]
        fnum = font(SANS_M, 17 * size / 39.0 * BEAD_K / 0.31 * S)
        nn = int(rr * 2 * S) + 6
        im = Image.new('L', (nn, nn), 0)
        ImageDraw.Draw(im).text((nn / 2, nn / 2 + 0.3 * S), str(i + 1), font=fnum, fill=255, anchor='mm')
        a = np.asarray(im, np.float32) / 255.0
        ox, oy = int(round(bx * S - nn / 2)) - x0, int(round(by * S - nn / 2)) - y0
        sl = (slice(oy, oy + nn), slice(ox, ox + nn))
        img[sl] = img[sl] * (1 - a[..., None] * 0.9) + G.L((96, 46, 10)) * (a[..., None] * 0.9)
        out.append(img)
    C = out[0]; A = np.clip(1 - (out[1] - out[0]).mean(-1), 0, 1)
    return C, A, x0, y0


def pack(arrs, width):
    x = y = rowh = 0; pos = []
    for arr in arrs:
        h_, w_ = arr.shape[:2]
        if x + w_ + 8 > width: x, y, rowh = 0, y + rowh + 8, 0
        pos.append((x + 4, y + 4)); x += w_ + 8 + (w_ % 2); rowh = max(rowh, h_ + (h_ % 2))
    return pos, y + rowh + 8


if __name__ == '__main__':
    lay = layout()
    os.makedirs(OUT, exist_ok=True)
    items = lay['items']
    glyphs = [it for it in items if it['kind'] == 'glyph']
    beads = [it for it in items if it['kind'] == 'bead']
    sprites, ems = [], []
    for g in glyphs:
        a, g1, g2, sh, w = G.glyph_patch(g['ch'], g['size'], 0.0)
        ox, oy = int(round(g['x'] * S - w / 2)), int(round(g['y'] * S - w / 2))
        m = np.stack([g1 * (1 - a), g2 * (1 - a), a, sh * (1 - a)], -1)
        m8 = np.pad(np.stack([G.q8(m[..., 0], True), G.q8(m[..., 1], True), G.q8(m[..., 2], False), G.q8(m[..., 3], True)], -1), ((2, 2), (2, 2), (0, 0)))
        ox_, oy_ = ox - 2, oy - 2
        nz = np.nonzero(m8.max(-1) > 0)
        y0, y1, x0, x1 = nz[0].min(), nz[0].max() + 1, nz[1].min(), nz[1].max() + 1
        x0 -= (ox_ + x0) % 2; y0 -= (oy_ + y0) % 2; x1 += (ox_ + x1) % 2; y1 += (oy_ + y1) % 2
        sprites.append((m8[y0:y1, x0:x1], ox_ + x0, oy_ + y0))
        ex, ey, tw, th = G.em_patch_box(ox, oy, w, w)
        ems.append((G.q8(cv2.resize(g1.astype(np.float32), (tw, th), interpolation=cv2.INTER_AREA), True), ex, ey))
    aw = 2048
    pos, ah = pack([s_[0] for s_ in sprites], aw)
    atlas = np.zeros((ah, aw, 4), np.uint8)
    for (arr, _, _), (px, py) in zip(sprites, pos): atlas[py:py + arr.shape[0], px:px + arr.shape[1]] = arr
    ew = 1024
    epos, eh = pack([e[0] for e in ems], ew)
    eatlas = np.zeros((eh, ew), np.uint8)
    for (arr, _, _), (px, py) in zip(ems, epos): eatlas[py:py + arr.shape[0], px:px + arr.shape[1]] = arr
    Image.fromarray(np.ascontiguousarray(atlas[..., :3]), 'RGB').save(OUT + 'glyphs_m.png', optimize=True)
    Image.fromarray(np.ascontiguousarray(atlas[..., 3]), 'L').save(OUT + 'glyphs_s.png', optimize=True)
    Image.fromarray(eatlas, 'L').save(OUT + 'glyphs_e.png', optimize=True)
    bsp = [bead_sprite(i, b['x'], b['y'], b['size']) for i, b in enumerate(beads)]
    bpos, bh = pack([c_ for c_, _, _, _ in bsp], 256)
    bc = np.zeros((bh, 256, 3), np.uint8); ba = np.zeros((bh, 256), np.uint8)
    for (C, A, _, _), (px, py) in zip(bsp, bpos):
        bc[py:py + C.shape[0], px:px + C.shape[1]] = G.q8(C, True); ba[py:py + A.shape[0], px:px + A.shape[1]] = G.q8(A, False)
    Image.fromarray(bc, 'RGB').save(OUT + 'beads_c.png', optimize=True)
    Image.fromarray(ba, 'L').save(OUT + 'beads_a.png', optimize=True)
    meta = {'S': S, 'atlas': [aw, ah], 'eatlas': [ew, eh], 'batlas': [256, bh], 'shadow': SHADOW, 'bubble': lay['bubble'],
            'radius': RADIUS, 'pearl': {'r': PEARL_R}, 'body': BODY, 'big': BIG, 'npre': 4, 'items': []}
    gi = bi = 0
    for it in items:
        rec = dict(it)
        if it['kind'] == 'glyph':
            (arr, sx, sy), (px, py), (earr, ex, ey), (qx, qy) = sprites[gi], pos[gi], ems[gi], epos[gi]
            rec.update(rect=[int(px), int(py), int(arr.shape[1]), int(arr.shape[0])], origin=[sx / S, sy / S],
                       erect=[int(qx), int(qy), int(earr.shape[1]), int(earr.shape[0])], eorigin=[ex * 2.0, ey * 2.0]); gi += 1
        elif it['kind'] == 'bead':
            C, A, bx0, by0 = bsp[bi]; px, py = bpos[bi]
            rec.update(rect=[int(px), int(py), int(C.shape[1]), int(C.shape[0])], origin=[bx0 / S, by0 / S], rr=it['size'] * BEAD_K); bi += 1
        meta['items'].append(rec)
    json.dump(meta, open(OUT + 'answer.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('answer (r32): board', lay['bubble'], 'line widths', [round(w, 1) for w in lay['widths']])
    print('  %d glyphs, %d beads, cursor; atlas %dx%d, emissive %dx%d, %.0f KB in all' % (len(glyphs), len(beads), aw, ah, ew, eh,
          sum(os.path.getsize(OUT + f) for f in os.listdir(OUT)) / 1024))
