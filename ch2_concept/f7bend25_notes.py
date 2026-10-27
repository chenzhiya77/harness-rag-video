#!/usr/bin/env python3
"""
第 25 轮 · F7 0:40 按河湾重出的标签 / 字幕 / 分镜批注（读 f7bend25.py 的 out25/f7bend_raw.png + f7bend_info.json）
  python f7bend25_notes.py
画面里的字（实体名、「唐僧 → 玄奘」翻牌、关系词）是故事的一部分，干净版也带；批注和左上标签只在带标注版。
输出 out25/ch2_F7_bend(_clean).jpg，并拷到 harness-rag-opening/concept/ch2/out/
"""
import os, sys, json, math, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from PIL import Image, ImageDraw
from core import subtitle, tag, over, add_glow_layer, font, SANS_R
from frames3 import pill, leader, flip_label, rgb_of, ENT
from notes8 import Notes

D = os.path.join(HERE, 'out25')
OUTD = os.path.join(HERE, '..', 'harness-rag-opening', 'concept', 'ch2', 'out')
info = json.load(open(os.path.join(D, 'f7bend_info.json'), encoding='utf-8'))
disp = np.asarray(Image.open(os.path.join(D, 'f7bend_raw.png')).convert('RGB'), np.float32) / 255.0
H, W = disp.shape[:2]
sc = W / 1920
q = lambda x, y: (x * sc, y * sc)
E = {n: info['ent'][i] for n, i in info['names'].items() if i in info['ent']}       # name -> [x, y, r] (1920 px)
TH = info['threads']

def save(d, name):
    Image.fromarray((np.clip(d, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(D, name), quality=92)
    shutil.copy(os.path.join(D, name), os.path.join(OUTD, name))

def plain(N, q_, lines, col=(255, 255, 255, 215)):
    """a note without a leader (same font / shadow as Notes.note)"""
    for k, ln in enumerate(lines):
        yy = q_[1] + (k + 0.5) * N.lh
        N.dr.text((q_[0], yy), ln, font=N.f, fill=col, anchor='lm'); N.ds.text((q_[0], yy), ln, font=N.f, fill=255, anchor='lm')

# ---------------------------------------------------------------- in-picture: names, the alias flip, relation words (old F7's style)
img = Image.new('RGBA', (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
LABEL = {'莫贺延碛': (0, 125), '玉门关': (-150, -12), '伊吾': (10, -100), '唐太宗': (-128, 8), '长安': (128, -62)}   # offset from the pad centre
GREYC = (150, 168, 174)
for nm, (dx, dy) in LABEL.items():
    x, y, r = E[nm]
    kind = 'P' if nm == '唐太宗' else 'L'
    if nm in ('唐太宗', '长安'): rgb, a, fs = GREYC, 0.55, 21           # 剪掉：亮一下就灭
    elif nm == '伊吾': rgb, a, fs = rgb_of(ENT[kind]), 0.62, 21          # 两跳淡
    else: rgb, a, fs = rgb_of(ENT[kind]), 1.0, 25
    box = pill(dr, (x + dx) * sc, (y + dy) * sc, nm, rgb, a, fs, sc)
    leader(dr, box, dict(x=x * sc, y=y * sc, R=r * sc), rgb, a, sc)
fx, fy = info['lotus']
box = flip_label(img, (fx + 196) * sc, (fy + 14) * sc, '玄奘', '唐僧', rgb_of(ENT['P']), sc)
dr = ImageDraw.Draw(img)
xz = E['玄奘']; ang = math.atan2((box[1] + box[3]) / 2 / sc - xz[1], box[0] / sc - xz[0])
dr.line([(box[0], (box[1] + box[3]) / 2), ((xz[0] + math.cos(ang) * xz[2] * 0.95) * sc, (xz[1] + math.sin(ang) * xz[2] * 0.95) * sc)],
        fill=rgb_of(ENT['P']) + (130,), width=max(1, int(1.3 * sc)))
REL_AT = {'莫贺延碛': (0.5, 26), '玉门关': (0.5, 26), '伊吾': (0.5, 24), '长安': (0.45, 30)}  # (where along the thread, offset to its right)
fr = font(SANS_R, 18 * sc)
def relword(text, x, y, rgb, a):
    tw = dr.textlength(text, font=fr)
    dr.rounded_rectangle((x - tw / 2 - 6 * sc, y - 13 * sc, x + tw / 2 + 6 * sc, y + 13 * sc), radius=6 * sc, fill=(3, 10, 12, int(170 * min(1, a + 0.3))))
    dr.text((x, y), text, font=fr, fill=rgb + (int(250 * min(1, a + 0.15)),), anchor='mm')
for nm, (t_, off) in REL_AT.items():
    (ax, ay), (bx, by) = TH[nm]; L_ = math.hypot(bx - ax, by - ay); nx, ny = -(by - ay) / L_, (bx - ax) / L_
    x, y = ax + (bx - ax) * t_ + nx * off, ay + (by - ay) * t_ + ny * off
    if nm == '长安': rgb, a = GREYC, 0.45
    elif nm == '伊吾': rgb, a = rgb_of(ENT['L']), 0.55
    else: rgb, a = rgb_of(ENT['L']), 0.9
    relword(info['rel'][nm], x * sc, y * sc, rgb, a)
tz = E['唐太宗']; relword(info['rel']['唐太宗'], (tz[0] - 4) * sc, (tz[1] + tz[2] + 20) * sc, GREYC, 0.45)   # its pad all but touches 玄奘
pic = add_glow_layer(disp, img, sig=7 * sc, amt=0.45)
pic = over(pic, img)

clean = subtitle(pic, '顺着关系找相关的实体，而且有取舍', scale=sc)
save(clean, 'ch2_F7_bend_clean.jpg')
lab = tag(clean, 'F7 · 0:40', '荷塘蔓延 —— 正俯视的「荷塘月色」（按河湾重出）', scale=sc)
N = Notes(W, H, sc)
cam = info['cam']
plain(N, q(40, 100), ['机位 = 预演 40 s：正俯视、%.0f mm、离水 %.0f m，画面 %.0f × %.0f m；叶子和关系网照预演' % (cam['mm'], cam['h'], *cam['frame_m']),
                      '光和色按关键帧：月光从画面上方来，云井的光柱在「玄奘」周围落成一圈光斑',
                      '水下：一道指路光落到「玄奘」那节藕的断面上，别的藕沉在暗里'])
N.note(q(fx, fy - 18), q(1000, 150), ['鸟落叶 → 慢放：荷花开，金色莲蓬 = 第一章合并后的金色实体'], attach='lb')
N.note(q(fx + 262, fy + 4), q(1300, 290), ['标签「唐僧」翻成「玄奘」：别名归到同一个实体'], attach='l')
bh = info['bird_head']
N.note(q(bh[0] + 6, bh[1] + 30), q(1300, 470), ['鸟收翅站在 1.05 m 的立叶上，朝着月亮（44 s 才转身）'], attach='l')
(ax, ay), (bx, by) = TH['莫贺延碛']
N.note(q(ax + (bx - ax) * 0.72, ay + (by - ay) * 0.72), q(1180, 600), ['光沿叶脉流到叶缘，再顺着水面上的光丝', '跳到下一片：一跳亮'], attach='lb')
y_ = E['伊吾']
N.note(q(y_[0] - 8, y_[1] + y_[2] * 0.9), q(1640, 850), ['两跳淡'], attach='t')
N.note(q(tz[0] - tz[2] * 0.7, tz[1] - tz[2] * 0.6), q(40, 300), ['长安、唐太宗也相连，但和问题无关：亮一下就灭'], attach='r')
sw = info['sweep_r']; cx_, cy_ = info['centre']
N.note(q(cx_ - sw * 0.985, cy_ + sw * 0.17), q(40, 840), ['扫过的叶子又暗回去：有取舍，不是全池变色'], attach='t')
(gx, gy), (hx, hy) = TH['瓜州']
t_ = (1060 - gy) / (hy - gy)
N.note(q(gx + (hx - gx) * t_, 1060), q(40, 1010), ['往下出画的那根是瓜州（一跳，在画面下沿外 1.3 m）'], attach='r')
lab = N.apply(lab)
save(lab, 'ch2_F7_bend.jpg')
print('ok F7_bend')
