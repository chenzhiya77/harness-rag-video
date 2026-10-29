#!/usr/bin/env python3
"""
第 27 轮 · 第 5 步 · 回答气泡里的字、出处珠：给 Ch2Camp 出贴图（62.2–68 s）
  python camp27_answer.py [ask]
照 camp24.py 的 draw_bubble（F11 · 1:04.8）：气泡本身在合成里画（背景模糊、压暗、暖色、内边光、描边、外光，gl.ts），这里只出
  字：put_glyph（39 px 衬线字、「莫贺延碛」金色、投影 0.3）的遮罩，和问题的字同一种编码（camp27_glyphs.py）
  出处珠 ①②：琥珀小球 + 数字，按 camp24 在黑底、白底上各画一遍，相减得预乘颜色和 alpha（2 倍分辨率）
  光标「·」、出处珠的光晕：光点（参数写进 answer.json）
字的排法（每个字、珠、光标的位置）照 camp24 渲 answer 时记下的（info['motion']['answer']）；没有就先渲一遍 answer（只存字那组，约 20 秒）
输出 harness-rag-opening/public/ch2camp/<which>/a/：glyphs_m / _s / _e.png（字）、beads_c / _a.png（珠）、answer.json
"""
import sys, os, json, math, subprocess, tempfile
import numpy as np, cv2
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import font, SANS_M
import camp27_glyphs as G

WHICH = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else 'ask'
S, W, H = G.S, G.W, G.H
LAYM = G.LAYM
OUT = os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2camp', WHICH, 'a') + os.sep
SHADOW = 0.3                     # draw_bubble's put_glyph(..., shadow=0.3)


def layout():
    info = json.load(open(LAYM + '%s_info.json' % WHICH, encoding='utf-8'))
    if 'answer' in info.get('motion', {}) and info['motion']['answer'].get('items'):
        return info['motion']['answer']
    tmp = tempfile.mkdtemp(prefix='camp27_answer_') + os.sep
    env = dict(os.environ, PYTHONUTF8='1', CAMP_LAYERS=tmp, BG='0', CAMP_TAG='answer', CAMP_SAVE_GROUPS='text')
    p = subprocess.run([sys.executable, os.path.join(HERE, 'camp24.py'), 'answer', '2'], cwd=HERE, env=env, capture_output=True)
    assert p.returncode == 0, p.stderr.decode('utf-8', 'replace')[-2000:]
    a = json.load(open(tmp + 'answer_info.json', encoding='utf-8'))['motion']['answer']
    info.setdefault('motion', {})['answer'] = a                      # keep it with the split's info (camp27_export copies it to camp.json)
    json.dump(info, open(LAYM + '%s_info.json' % WHICH, 'w', encoding='utf-8'), ensure_ascii=False)
    return a


def bead_sprite(i, bx, by, size=39.0):
    """camp24.draw_bubble's bead i at (bx, by): a lit amber ball + its number, on black and on white -> premultiplied colour, alpha (S-res)"""
    rr = size * 0.31
    m = int(math.ceil(rr + 6))
    x0, y0 = int(math.floor((bx - m) * S)), int(math.floor((by - m) * S))
    x0 -= x0 % 2; y0 -= y0 % 2                                       # whole 2x2 blocks of the frame's pixels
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
        fnum = font(SANS_M, 17 * S)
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


if __name__ == '__main__':
    lay = layout()
    os.makedirs(OUT, exist_ok=True)
    items = lay['items']
    glyphs = [it for it in items if it['kind'] == 'glyph']
    beads = [it for it in items if it['kind'] == 'bead']
    # ---- glyph sprites: the question's encoding (halo g1(1-a), inner g2(1-a), a, shadow sh(1-a)), 2x, trimmed to whole 2x2 blocks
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

    def pack(arrs, width):
        x = y = rowh = 0; pos = []
        for arr in arrs:
            h_, w_ = arr.shape[:2]
            if x + w_ + 8 > width: x, y, rowh = 0, y + rowh + 8, 0
            pos.append((x + 4, y + 4)); x += w_ + 8 + (w_ % 2); rowh = max(rowh, h_ + (h_ % 2))
        return pos, y + rowh + 8
    aw = 1024
    pos, ah = pack([s_[0] for s_ in sprites], aw)
    atlas = np.zeros((ah, aw, 4), np.uint8)
    for (arr, _, _), (px, py) in zip(sprites, pos): atlas[py:py + arr.shape[0], px:px + arr.shape[1]] = arr
    epos, eh = pack([e[0] for e in ems], 256)
    eatlas = np.zeros((eh, 256), np.uint8)
    for (arr, _, _), (px, py) in zip(ems, epos): eatlas[py:py + arr.shape[0], px:px + arr.shape[1]] = arr
    Image.fromarray(np.ascontiguousarray(atlas[..., :3]), 'RGB').save(OUT + 'glyphs_m.png', optimize=True)
    Image.fromarray(np.ascontiguousarray(atlas[..., 3]), 'L').save(OUT + 'glyphs_s.png', optimize=True)
    Image.fromarray(eatlas, 'L').save(OUT + 'glyphs_e.png', optimize=True)
    # ---- bead sprites: premultiplied colour sqrt-encoded + alpha
    bsp = [bead_sprite(i, b['x'], b['y']) for i, b in enumerate(beads)]
    bpos, bh = pack([c_ for c_, _, _, _ in bsp], 256)
    bc = np.zeros((bh, 256, 3), np.uint8); ba = np.zeros((bh, 256), np.uint8)
    for (C, A, _, _), (px, py) in zip(bsp, bpos):
        bc[py:py + C.shape[0], px:px + C.shape[1]] = G.q8(C, True); ba[py:py + A.shape[0], px:px + A.shape[1]] = G.q8(A, False)
    Image.fromarray(bc, 'RGB').save(OUT + 'beads_c.png', optimize=True)
    Image.fromarray(ba, 'L').save(OUT + 'beads_a.png', optimize=True)
    meta = {'S': S, 'atlas': [aw, ah], 'eatlas': [256, eh], 'batlas': [256, bh], 'shadow': SHADOW, 'bubble': lay['bubble'], 'items': []}
    gi = bi = 0
    for it in items:
        rec = dict(it)
        if it['kind'] == 'glyph':
            (arr, sx, sy), (px, py), (earr, ex, ey), (qx, qy) = sprites[gi], pos[gi], ems[gi], epos[gi]
            rec.update(rect=[int(px), int(py), int(arr.shape[1]), int(arr.shape[0])], origin=[sx / S, sy / S],
                       erect=[int(qx), int(qy), int(earr.shape[1]), int(earr.shape[0])], eorigin=[ex * 2.0, ey * 2.0]); gi += 1
        elif it['kind'] == 'bead':
            C, A, bx0, by0 = bsp[bi]; px, py = bpos[bi]
            rec.update(rect=[int(px), int(py), int(C.shape[1]), int(C.shape[0])], origin=[bx0 / S, by0 / S], rr=39.0 * 0.31); bi += 1
        meta['items'].append(rec)
    json.dump(meta, open(OUT + 'answer.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('answer: %d glyphs, %d beads, cursor; atlas %dx%d, %.0f KB in all' % (len(glyphs), len(beads), aw, ah,
          sum(os.path.getsize(OUT + f) for f in os.listdir(OUT)) / 1024))
