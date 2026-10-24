#!/usr/bin/env python3
"""
第 24 轮 · 首尾宽景的标签和分镜批注：F0 · 0:00（= 第一章第 1919 帧）/ F12 · 1:08（收尾版）
画面来自 Remotion 开发合成 Ch2Bookend（src/dev/Ch2Bookend.tsx），先渲：
  cd harness-rag-opening
  GL=angle BUNDLE=out/bundle_b BUNDLE_OUT=out/bundle_b FRAMES=0 COMP=Ch2Bookend SCALE=1 FMT=png node scripts/stills.mjs out/bookend_0
  GL=angle BUNDLE=out/bundle_b BUNDLE_OUT=out/bundle_b FRAMES=0 COMP=Ch2Bookend PROPS='{"end":true}' SCALE=1 FMT=png node scripts/stills.mjs out/bookend_end
  （GL=angle 和第一章成片同一个后端，0 s 那张才和第 1919 帧逐像素一样）
  python3 bookend24_notes.py
输出 out24/ch2_F0_open(_clean).jpg、ch2_F12_end(_clean).jpg，并拷到 harness-rag-opening/concept/ch2/out/
"""
import sys, math, shutil
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, '/data/ch2_concept')
from core import tag, over
from notes8 import Notes

D = '/data/ch2_concept/out24/'
SRC = '/data/harness-rag-opening/out/'
OUTD = '/data/harness-rag-opening/concept/ch2/out/'
STAR2, STAR7 = (1078, 132), (1300, 90)       # = camp24.py / Ch2Bookend.tsx
CAMP = (1092, 607)
EMBER = (1092, 572)
DOOR = (985, 906)

def load(p): return np.asarray(Image.open(p).convert('RGB'), np.float32) / 255.0
def save(d, name):
    Image.fromarray((np.clip(d, 0, 1) * 255 + 0.5).astype(np.uint8)).save(D + name, quality=92)
    shutil.copy(D + name, OUTD + name)

def plain(N, q, lines, col=(255, 255, 255, 215)):
    for k, ln in enumerate(lines):
        yy = q[1] + (k + 0.5) * N.lh
        N.dr.text((q[0], yy), ln, font=N.f, fill=col, anchor='lm')
        N.ds.text((q[0], yy), ln, font=N.f, fill=255, anchor='lm')

def dashed_circle(img, c, r, col=(255, 255, 255, 215), n=16, w=2):
    dr = ImageDraw.Draw(img)
    for i in range(0, n * 2, 2):
        a0, a1 = 2 * math.pi * i / (2 * n), 2 * math.pi * (i + 1) / (2 * n)
        dr.arc((c[0] - r, c[1] - r, c[0] + r, c[1] + r), math.degrees(a0), math.degrees(a1), fill=col, width=w)

W, H = 1920, 1080
# ---------------------------------------------------------------- F0 · 0:00
d0 = load(SRC + 'bookend_0/s000.png')
save(d0, 'ch2_F0_open_clean.jpg')
lab = tag(d0, 'F0 · 0:00', '首帧 = 第一章末帧（第 1919 帧），逐像素一样')
ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
for s in (STAR2, STAR7): dashed_circle(ov, s, 13)
lab = over(lab, ov)
N = Notes(W, H, 1.0)
N.note([(STAR7[0] + 13, STAR7[1] + 3), (STAR2[0] + 13, STAR2[1] + 3)], (1350, 136), ['#02、#07 的位置：首帧还没有，', '0–1.6 s 推上崖顶时才淡淡透出'], attach='l')
N.note((1424, 300), (1460, 286), ['第一章标题，0–1.6 s 淡出'], attach='l')
N.note((CAMP[0] + 4, CAMP[1]), (1180, 452), ['崖顶营地小剪影（过肩站位）：用户背影在火右边，', '小黄鸭在火左边，马在它身后、头朝火'], attach='lb')
N.note(DOOR, (1110, 868), ['满墙窟窗和九层楼 0–1.6 s 沉出画面'], attach='l')
plain(N, (1060, 962), ['0–1.6 s 升起前推：沙脊和驼队出画最快，崖壁往下沉，星空基本不动；', '崖沿从镜头下方扫过，停在用户肩后的中景（F0b）'])
lab = N.apply(lab)
save(lab, 'ch2_F0_open.jpg')
# ---------------------------------------------------------------- F12 · 1:08
d1 = load(SRC + 'bookend_end/s000.png')
save(d1, 'ch2_F12_end_clean.jpg')
lab = tag(d1, 'F12 · 1:08', '收尾：退回同一个宽景，标题换成第二章')
N = Notes(W, H, 1.0)
N.note([(STAR7[0] + 10, STAR7[1] + 4), (STAR2[0] + 10, STAR2[1] + 4)], (1350, 136), ['65.2 s 起 #02、#07 变亮', '= 回答那两处出处（①②）'], attach='l')
N.note((1306, 300), (1340, 286), ['收尾字放在第一章标题的位置，同字体、同字号'], attach='l')
N.note((EMBER[0] + 5, EMBER[1] - 2), (1180, 452), ['回答气泡缩成篝火上空一粒暖光'], attach='lb')
N.note((DOOR[0] + 6, DOOR[1]), (1110, 868), ['只有九层楼的门暖一下：第一章「玄奘」那页', '落进的就是这扇门（呼应藕孔圆窗）'], attach='l')
plain(N, (1060, 962), ['65.2–66.6 s 沿 0–1.6 s 的路退回第一章末帧的构图；', '66.6–68 s 停住，出收尾字'])
lab = N.apply(lab)
save(lab, 'ch2_F12_end.jpg')
print('ok')
