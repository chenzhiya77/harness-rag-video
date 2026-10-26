#!/usr/bin/env python3
"""
第 25 轮 · F8r 0:52.9 显影的字幕 / 标签 / 分镜批注（读 reveal25.py 的 out25/reveal_raw.png + reveal_info.json）
  python reveal25_notes.py
输出 out25/ch2_F8r(_clean).jpg，并拷到 harness-rag-opening/concept/ch2/out/
"""
import os, sys, json, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
from core import subtitle, tag
from notes8 import Notes

D = os.path.join(HERE, 'out25')
OUTD = os.path.join(HERE, '..', 'harness-rag-opening', 'concept', 'ch2', 'out')
info = json.load(open(os.path.join(D, 'reveal_info.json'), encoding='utf-8'))
disp = np.asarray(Image.open(os.path.join(D, 'reveal_raw.png')).convert('RGB'), np.float32) / 255.0
H, W = disp.shape[:2]
sc = W / 1920
q = lambda x, y: (x * sc, y * sc)
P = lambda nm: q(*info[nm])                           # reveal_info.json is in 1920-wide screen px

def save(d, name):
    Image.fromarray((np.clip(d, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(D, name), quality=92)
    shutil.copy(os.path.join(D, name), os.path.join(OUTD, name))

def plain(N, q, lines, col=(255, 255, 255, 215)):
    """a note without a leader (same font / shadow as Notes.note)"""
    for k, ln in enumerate(lines):
        yy = q[1] + (k + 0.5) * N.lh
        N.dr.text((q[0], yy), ln, font=N.f, fill=col, anchor='lm')
        N.ds.text((q[0], yy), ln, font=N.f, fill=255, anchor='lm')

clean = subtitle(disp, '找到这一页，读整理好的知识', scale=sc)
save(clean, 'ch2_F8r_clean.jpg')
lab = tag(clean, 'F8r · 0:52.9', '显影：鱼尾扫开淤泥，目录按层点亮', scale=sc)
N = Notes(W, H, sc)
plume = q(900, 360)                                   # the wake of silt above the tail (reveal25: rim_ul -> the fish)
cam = info['cam']
plain(N, q(40, 112), ['马灯（大模型）还在画外左上方，53.3 s 起才靠近'])
N.note([P('fish_tail'), plume], q(40, 700), ['鱼尾刚扫过断面：泥被推到边沿，堆成一圈；', '一股泥雾跟着鱼尾往左上卷（到 F8b 就落下去了）'])
N.note([P('centre'), q(*info['srcs'][5])], q(40, 830), ['目录按层点亮：中心「玄奘」（词条名和摘要）先全亮，',
                                                      '一圈 8 章亮到一半，外圈出处小孔和金丝还暗（53.3 s 亮齐）'])
N.note(P('silk_head'), q(1000, 130), ['银丝闪了一下：「西行」亮的那一刻，通往「莫贺延碛」那节藕的', '页面链接从断面这头闪过去（F8b 里它已经稳稳亮着）'])
N.note(P('west'), q(1240, 640), ['「西行」最先亮、最亮：签还在孔里，', '53.3 s 起滑出来，展开成整理好的一页（F8b）'])
plain(N, q(40, 985), ['机位 = 运动模型 52.9 s：离泥 %.1f m、%.0f mm、俯 %.0f°' % (cam['mud'], cam['mm'], -cam['pitch']),
                     '断面占 %.0f%% 画高（F8a 5%% → F8b 39%%）' % (100 * info['face_h'])])
lab = N.apply(lab)
save(lab, 'ch2_F8r.jpg')
print('ok F8r')
