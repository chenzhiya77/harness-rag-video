#!/usr/bin/env python3
"""
第 32 轮 · S11：F11（回答）的新关键帧——这一轮的 hero 帧由合成出（Ch2Animatic32 的 67.36 s，回答的新版式 ans32），
这里只加标签和分镜批注（照 camp24_notes.py 的样子）。
  cd harness-rag-opening
  GL=angle TIMEOUT=240000 SCALE=1 FMT=png COMP=Ch2Animatic32 PROPS='{"tc":false}' FRAMES=4042 node scripts/stills.mjs out/r32/f11_new
  cd ../ch2_concept && python camp32_notes.py [合成出的那一帧，默认 ../harness-rag-opening/out/r32/f11_new/s4042.png]
输出 out24/ch2_F11_answer(_clean).jpg，并拷到 harness-rag-opening/concept/ch2/out/（第 25 轮的那两张先挪进 old/，叫 _v2）。
"""
import sys, os, json, shutil
import numpy as np
from PIL import Image
sys.path.insert(0, '/data/ch2_concept')
from core import tag
from notes8 import Notes

SRC = sys.argv[1] if len(sys.argv) > 1 else '/data/harness-rag-opening/out/r32/f11_new/s4042.png'
D = '/data/ch2_concept/out24/'
OUTD = '/data/harness-rag-opening/concept/ch2/out/'
info = json.load(open(D + 'camp_answer_info.json', encoding='utf-8'))
meta = json.load(open('/data/harness-rag-opening/public/ch2camp/ask/a32/answer.json', encoding='utf-8'))
disp = np.asarray(Image.open(SRC).convert('RGB'), np.float32) / 255.0
H, W = disp.shape[:2]
sc = W / 1920

for name in ('ch2_F11_answer.jpg', 'ch2_F11_answer_clean.jpg'):          # keep round 25's pair as _v2 (once)
    old = OUTD + 'old/' + name.replace('answer', 'answer_v2')
    if not os.path.exists(old):
        shutil.copy(OUTD + name, old)


def save(d, name):
    Image.fromarray((np.clip(d, 0, 1) * 255 + 0.5).astype(np.uint8)).save(D + name, quality=92)
    shutil.copy(D + name, OUTD + name)


save(disp, 'ch2_F11_answer_clean.jpg')
lab = tag(disp, 'F11 · 1:07.4', '回答：先给答案那个词，再给一句话；①② 落在分句末尾', scale=sc)
N = Notes(W, H, sc)
bx0, by0, bx1, by1 = meta['bubble']
items = meta['items']
beads = [(it['x'], it['y']) for it in items if it['kind'] == 'bead']
cur = next((it['x'], it['y']) for it in items if it['kind'] == 'cursor')
s2, s7 = info['star2'], info['star7']
horse_eye = (info['horse'][0] + 650 * 0.86, info['horse'][1] + 130 * 0.86)
N.note((bx1 - 90, by1), (1300, 560), ['答案珠在火堆上方摊开成一块圆角的板（比胶囊暗）：', '「莫贺延碛。」84 px 先到、自己停一拍，', '再流式出那句话（50 px）'], attach='t')
N.note([tuple(beads[1]), tuple(beads[0])], (1300, 700), ['①② = 两颗琥珀小珠（出处），', '挂在答案珠上出瞳孔，分句写完时跳进句尾'], attach='t')
N.note(tuple(cur), (1220, 500), ['句尾「·」光标还在呼吸'], attach='l')
N.note([(s7[0] + 70, s7[1] - 34), (s2[0] - 60, s2[1] - 34)], (1420, 30), ['①② 落下时，天上的 #02、#07 各亮一下、', '标出来；退回宽景前收掉'], attach='l')
N.note(horse_eye, (40, 112), ['马「开心」，马灯火苗落回平稳'])
N.note((760, 628), (40, 846), ['小黄鸭说完换「眯眼笑」；', '用户点一下头'], attach='r')
N.note((1700, 760), (1290, 880), ['出齐以后停 2.8 s，镜头带着余速慢慢往后漂，', '不锁死；然后沿升崖的路退回宽景'], attach='r')
lab = N.apply(lab)
save(lab, 'ch2_F11_answer.jpg')
print('ok F11 (r32)')
