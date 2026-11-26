#!/usr/bin/env python3
"""
第 33 轮 · S2 问题成星：新关键帧 F1a（0:07.9，贴身跟、收字）——由合成出（Ch2Animatic32，s2 / s2deep / s2fx 开着），
这里只加标签和分镜批注（照 reads_notes.py 的样子）；位置按 m33_s2 的镜头算（星球、前进方向那一点）。
  cd harness-rag-opening
  GL=angle TIMEOUT=240000 SCALE=1 FMT=png COMP=Ch2Animatic32 PROPS='{"tc":false,"subs":false,"gauge":false,"s2":true,"s2deep":true,"s2fx":true}' FRAMES=474 node scripts/stills.mjs out/r33/kf_s2
  cd ../ch2_concept && python s2_notes.py
输出 harness-rag-opening/concept/ch2/out/ch2_F1a.jpg、ch2_F1a_clean.jpg（新的一张，没有旧版）。
"""
import sys, os, shutil, math
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import tag  # noqa: E402
from notes8 import Notes  # noqa: E402
import m33_s2 as S  # noqa: E402

HO = os.path.join(HERE, '..', 'harness-rag-opening') + os.sep
SRC = HO + os.path.join('out', 'r33', 'kf_s2') + os.sep
OUTD = HO + os.path.join('concept', 'ch2', 'out') + os.sep
D = os.path.join(HERE, 'out') + os.sep
T = 7.9


def load(f): return np.asarray(Image.open(SRC + f).convert('RGB'), np.float32) / 255.0


def save(d, name):
    Image.fromarray((np.clip(d, 0, 1) * 255 + 0.5).astype(np.uint8)).save(D + name, quality=92)
    shutil.copy(D + name, OUTD + name)


def screen(s, X):
    d = np.asarray(X) - s['C']; z = d @ s['f']
    return 960 + s['F'] * (d @ s['r']) / z, 540 - s['F'] * (d @ s['u']) / z


s = S.state(T)
px, py = screen(s, s['P']); rp = s['F'] * S.R / ((s['P'] - s['C']) @ s['f'])
fx, fy = screen(s, s['C'] + 1e4 * S.heading(T))                         # where it is flying: the point the world streams out of
disp = load('s474.png'); H, W = disp.shape[:2]; sc = W / 1920
save(disp, 'ch2_F1a_clean.jpg')
lab = tag(disp, 'F1a · 0:07.9', '贴身跟：镜头挂在它左后方一起飞，问题的字一个个卷进环里', scale=sc)
N = Notes(W, H, sc)
lit = (px - 0.62 * rp, py + 0.25 * rp)
N.note(lit, (60, 980), ['光从星系那边来（还在画外的左下）：半边亮，', '亮面朝它要去的方向——光先到，星系后到'], attach='r')
ring = (px + 0.55 * rp, py + 1.18 * rp)
N.note(ring, (1250, 1000), ['字被它超过、顺着尾流卷进环里：', '落一个、亮一格、响一个音（7.35–8.03 s）'], attach='l')
N.note((fx, fy), (60, 640), ['它往这儿飞：近处的尘从这一点往外流过镜头，', '它的尾流贴着轮廓往后拉；前缘一道很淡的弓形光'], attach='r')
N.note((px + 0.95 * rp, py - 0.55 * rp), (1300, 120), ['镜头在它左后方约 37°、约 1 gu，跟它一起飞：', '点火时被甩开、0.5 s 追上；高速时一层细震'], attach='l')
save(N.apply(lab), 'ch2_F1a.jpg')
print('ok F1a', f'planet ({px:.0f},{py:.0f}) r {rp:.0f}px, heading point ({fx:.0f},{fy:.0f})')
