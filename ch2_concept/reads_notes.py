#!/usr/bin/env python3
"""
第 32 轮 · 两处「读」（reads，用户「Keep both」）：F4 / F8b 的新关键帧——由合成出（Ch2Animatic32，reads 默认开），
这里只加标签和分镜批注（照 s8f_notes.py 的样子）。F4 的指点位置照切片卡的版式（public/ch2final/hit/hit.json 的 ui.geo / els），
F8b 的照这一帧量出来的（金珠的亮处找最亮的一团）。
  cd harness-rag-opening
  GL=angle TIMEOUT=240000 SCALE=1 FMT=png COMP=Ch2Animatic32 PROPS='{"tc":false,"subs":false,"gauge":false}' FRAMES=1262,3130 node scripts/stills.mjs out/r32/kf_reads
  cd ../ch2_concept && python reads_notes.py
输出 harness-rag-opening/concept/ch2/out/ch2_F4(_clean).jpg（覆盖；原来那张先收进 old/ch2_F4_v1.jpg）、ch2_F8b_v10(_clean).jpg（新版本；
v9 挪进 old/），old/README.md 各加一行。
"""
import sys, os, json, shutil
import numpy as np, cv2
from PIL import Image
sys.path.insert(0, '/data/ch2_concept')
from core import tag
from notes8 import Notes

HO = '/data/harness-rag-opening/'
SRC = HO + 'out/r32/kf_reads/'
OUTD = HO + 'concept/ch2/out/'
D = '/data/ch2_concept/out/'

# ---------------------------------------------------------------- archive once
if not os.path.exists(OUTD + 'old/ch2_F4_v1.jpg') and os.path.exists(OUTD + 'ch2_F4.jpg'):
    shutil.copy(OUTD + 'ch2_F4.jpg', OUTD + 'old/ch2_F4_v1.jpg')
for nm in ('ch2_F8b_v9.jpg', 'ch2_F8b_v9_clean.jpg'):
    if os.path.exists(OUTD + nm):
        if not os.path.exists(OUTD + 'old/' + nm): shutil.copy(OUTD + nm, OUTD + 'old/' + nm)
        os.remove(OUTD + nm)
readme = OUTD + 'old/README.md'
R = open(readme, encoding='utf-8').read()
if 'ch2_F4_v1.jpg' not in R:
    rows = ['| `ch2_F4_v1.jpg` | F4 · 0:21 命中（三条对词线在 0.3 s 里一起画出来，读的 2.4 s 镜头不动） | 第 32 轮：对词线 0.8 s 一条落下来、高亮跟着亮，'
            '读的时候镜头绕命中的星转出 12°（新时间 0:21.0） | `ch2_F4.jpg`、`ch2_F4_clean.jpg` |',
            '| `ch2_F8b_v9.jpg`、`ch2_F8b_v9_clean.jpg` | F8b · 0:54 读（页一下全亮出来，读的 2 s 镜头停着；金珠在孔里，和页没有看得见的关系） | 第 32 轮：'
            '马灯的光带扫过页面、答案那几行亮起来，「莫贺延碛」浮起飞进「西行」孔（新时间 0:52.2） | `ch2_F8b_v10.jpg`、`ch2_F8b_v10_clean.jpg` |']
    lines = R.split('\n'); k = max(i for i, l in enumerate(lines) if l.startswith('| `'))
    lines[k + 1:k + 1] = rows; open(readme, 'w', encoding='utf-8').write('\n'.join(lines))


def load(f): return np.asarray(Image.open(SRC + f).convert('RGB'), np.float32) / 255.0


def save(d, name):
    Image.fromarray((np.clip(d, 0, 1) * 255 + 0.5).astype(np.uint8)).save(D + name, quality=92)
    shutil.copy(D + name, OUTD + name)


# F4 · 0:21.0: the three matches landed one by one, the lens mid-arc round the hit star
J = json.load(open(HO + 'public/ch2final/hit/hit.json', encoding='utf-8')); G = J['ui']['geo']
box = {e['name']: (e['x0'] + e['w'] / 2, e['y0'] + e['h'] / 2) for e in J['ui']['els']}
disp = load('s1262.png'); H, W = disp.shape[:2]; sc = W / 1920
save(disp, 'ch2_F4_clean.jpg')
lab = tag(disp, 'F4 · 0:21.0', '对上：三条对词线一条条落下来', scale=sc)
N = Notes(W, H, sc)
N.note(box['hl0'], (1290, 860), ['① 先落「差点渴死 ↔ 四夜五日滴水未进」：', '字不一样，意思对上（0:19.0）'], attach='l')
N.note(box['hl1'], (1290, 960), ['② 再落「哪儿 ↔ 莫贺延碛」（0:19.8）'], attach='l')
N.note(box['hl2'], (560, 880), ['③ 最后「唐僧 ↔ 玄奘」，最淡：', '光靠意思对不上名字，要往下一层（0:20.6）'], attach='r')
N.note((G['x02'], G['y02'] - 20), (330, 300), ['读的 3 s 里镜头绕命中的星（#02）匀速转出 12°、推近 5 %，', '卡收起时转回来；星和卡不动，星场在后面走'], attach='r')
N.note((592, 620), (330, 470), ['先擦过的那颗（#07，相似度 0.87）'], attach='r')
save(N.apply(lab), 'ch2_F4.jpg')

# F8b · 0:52.2: the answer lines lit, 莫贺延碛 flying off the page into the 西行 hole
disp = load('s3130.png'); H, W = disp.shape[:2]; sc = W / 1920
g = cv2.GaussianBlur(disp.sum(2)[450:900, 300:1000], (0, 0), 6); y, x = np.unravel_index(np.argmax(g), g.shape); pearl = (x + 300, y + 450)
save(disp, 'ch2_F8b_v10_clean.jpg')
lab = tag(disp, 'F8b · 0:52.2', '读：答案那几行亮起来，「莫贺延碛」浮起、飞进「西行」孔', scale=sc)
N = Notes(W, H, sc)
N.note((1400, 395), (1300, 960), ['马灯的光带从页顶扫下来（0:50.5–51.3），', '扫到答案那几行，那几行亮起来'], attach='l')
N.note((1265, 290), (1300, 120), ['「莫贺延碛」一个个浮起（隔 0.12 s），', '沿弧线飞向「西行」孔'], attach='l')
N.note(pearl, (40, 960), ['到孔里一闪：金珠是这几个字凝成的（0:52.5–52.9）'], attach='r')
N.note((770, 160), (40, 200), ['读的时候镜头推近 8 %、绕页转 3°'], attach='r')
save(N.apply(lab), 'ch2_F8b_v10.jpg')
print('ok F4 / F8b (r32 reads)', 'pearl', pearl)
