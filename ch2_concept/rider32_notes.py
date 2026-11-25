#!/usr/bin/env python3
"""
第 32 轮 · S6（30 s 下坠，贴背跟坠，定稿）：F6b / F6c 的新关键帧——这一轮的 hero 帧由合成出（Ch2Animatic32，m32 默认 rider），
这里只加标签和分镜批注（照 camp32_notes.py 的样子）。
  cd harness-rag-opening
  GL=angle TIMEOUT=240000 SCALE=1 FMT=png COMP=Ch2Animatic32 PROPS='{"tc":false,"subs":false,"gauge":false}' FRAMES=1752,2056 node scripts/stills.mjs out/r32/f6_rider
  cd ../ch2_concept && python rider32_notes.py
输出 out/ch2_F6b_bend(_clean).jpg、out/ch2_F6c_bend(_clean).jpg，并拷到 harness-rag-opening/concept/ch2/out/（河湾第一版那两张先挪进 old/，叫 _v1）。
"""
import sys, os, shutil
import numpy as np
from PIL import Image
sys.path.insert(0, '/data/ch2_concept')
from core import tag
from notes8 import Notes

SRC = '/data/harness-rag-opening/out/r32/f6_rider/'
D = '/data/ch2_concept/out/'
OUTD = '/data/harness-rag-opening/concept/ch2/out/'

for name in ('ch2_F6b_bend.jpg', 'ch2_F6c_bend.jpg'):                   # keep the first river-bend pair as _v1 (once)
    old = OUTD + 'old/' + name.replace('_bend', '_bend_v1')
    if not os.path.exists(old):
        shutil.copy(OUTD + name, old)


def load(f):
    return np.asarray(Image.open(SRC + f).convert('RGB'), np.float32) / 255.0


def save(d, name):
    Image.fromarray((np.clip(d, 0, 1) * 255 + 0.5).astype(np.uint8)).save(D + name, quality=92)
    shutil.copy(D + name, OUTD + name)


# F6b · 0:29.2 out of the cloud, riding on the bird's back
disp = load('s1752.png'); H, W = disp.shape[:2]; sc = W / 1920
save(disp, 'ch2_F6b_bend_clean.jpg')
lab = tag(disp, 'F6b · 0:29.2', '出云：骑在鸟背上，和它一起掉', scale=sc)
N = Notes(W, H, sc)
N.note((830, 700), (1240, 760), ['镜头骑在鸟背上：背后 2.6 m、背上 0.8 m，20 mm；', '跟它滚、跟它刹，鸟约占两三成，在画面下三分之一'], attach='l')
N.note((985, 515), (1240, 560), ['看过它的肩头，正前方是湾心那团光：', '要去的实体'], attach='l')
N.note((1048, 318), (1240, 150), ['沙脊上的篝火 = 开场的营地'], attach='l')
N.note((690, 860), (40, 880), ['字迹拖尾（出、门、关、莫）'], attach='r')
N.note((200, 880), (40, 700), ['刚穿出云底：近处的碎云往外甩'], attach='t')
lab = N.apply(lab)
save(lab, 'ch2_F6b_bend.jpg')

# F6c · 0:34.3 the flare: the lens lets go and hangs over the leaf; the bird lands facing west
disp = load('s2056.png'); H, W = disp.shape[:2]; sc = W / 1920
save(disp, 'ch2_F6c_bend_clean.jpg')
lab = tag(disp, 'F6c · 0:34.3', '张翅刹住：落下就朝西', scale=sc)
N = Notes(W, H, sc)
N.note((945, 640), (1290, 700), ['俯冲里鸟滚了 106°，背转到朝西；', '张翅抬头，落下就面朝起跳方向（玉门关那边），', '不再原地掉头'], attach='l')
N.note((1015, 560), (1290, 520), ['镜头松手，停在叶子上方约 4.6 m（28 mm）'], attach='l')
N.note((830, 600), (40, 560), ['还带着云里的光；落叶那一下光才褪，', '变回荷塘里的翠鸟'], attach='r')
N.note((1062, 330), (1290, 200), ['粉荷在「玄奘」叶沿外'], attach='l')
N.note((990, 860), (40, 860), ['「玄奘」叶；接着往上拉开、转 73° 回到 F7'], attach='r')
lab = N.apply(lab)
save(lab, 'ch2_F6c_bend.jpg')
print('ok F6b / F6c (r32 rider)')
