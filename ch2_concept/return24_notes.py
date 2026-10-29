#!/usr/bin/env python3
"""
第 24 轮 · 回程两张关键帧的字幕 / 标签 / 分镜批注（读 return24.py 的 out24/ret_<which>_raw.png + _info.json）
  python3 return24.py breach && python3 return24.py stars      # S=2，各约 60 s / 10 s
  python3 return24_notes.py
输出 out24/ch2_F9_breach(_clean).jpg、ch2_F10_stars(_clean).jpg，并拷到 harness-rag-opening/concept/ch2/out/
第 28 轮：两张照预演 59.2 / 61.4 s 的机位重出。RET24_V1=1 跑出来的第 24 轮版（info 里 v1）按旧批注，
带 _v1 写到 out/old/，不覆盖当前版。
"""
import sys, json, shutil
import numpy as np
from PIL import Image
sys.path.insert(0, '/data/ch2_concept')
from core import subtitle, tag
from notes8 import Notes

D = '/data/ch2_concept/out24/'
OUTD = '/data/harness-rag-opening/concept/ch2/out/'
V1 = False

def load(which):
    global V1
    info = json.load(open(D + 'ret_%s_info.json' % which, encoding='utf-8'))
    V1 = bool(info.get('v1', False))
    disp = np.asarray(Image.open(D + 'ret_%s_raw.png' % which).convert('RGB'), np.float32) / 255.0
    return info, disp

def save(d, name):
    dst = OUTD
    if V1:
        name = name.replace('_clean.jpg', '_v1_clean.jpg') if name.endswith('_clean.jpg') else name.replace('.jpg', '_v1.jpg')
        dst = OUTD + 'old/'
    Image.fromarray((np.clip(d, 0, 1) * 255 + 0.5).astype(np.uint8)).save(D + name, quality=92)
    shutil.copy(D + name, dst + name)

def plain(N, q, lines, col=(255, 255, 255, 215)):
    for k, ln in enumerate(lines):
        yy = q[1] + (k + 0.5) * N.lh
        N.dr.text((q[0], yy), ln, font=N.f, fill=col, anchor='lm')
        N.ds.text((q[0], yy), ln, font=N.f, fill=255, anchor='lm')

def P(p): return (float(p[0]), float(p[1]))

# ---------------------------------------------------------------- F9 · 0:59.2 破水
info, disp = load('breach')
H, W = disp.shape[:2]
clean = subtitle(disp, '答案浮上来，金丝连着出处')
save(clean, 'ch2_F9_breach_clean.jpg')
lab = tag(clean, 'F9 · 0:59.2', '破水 —— 答案珠顶破水面，斯涅尔窗长满画面')
N = Notes(W, H, 1.0)
cx, cy = info['bead']
if V1:
    N.note((cx + 92, cy - 92), (1300, 128), ['59.2 s 气泡顶破水面：泡壳撕开，溅起一圈水冠', '珠上亮出「莫贺延碛」= 小黄鸭想到了'], attach='lb')
    N.note([P(info['star2']), P(info['star7'])], (742, 112), ['两根金丝连着 #02、#07 = 两处出处'], attach='b')
    N.note((1890, 262), (1440, 236), ['斯涅尔窗长满画面，只剩四角还是水下', '（藏刀③：水面；窗沿一圈压着沙脊）'], attach='r')
    N.note((1345, 470), (1440, 380), ['窗里套着下一扇窗：云层的井口，', '口里被星云染成紫色（60.6 s 穿过，藏刀②）'], attach='l')
    mx, my = info['moon']
    gx, gy = info['campfire']
    N.note([(mx + 14, my + 4), (gx, gy - 5)], (40, 190), ['15° 的低月亮压扁在窗沿，', '左边那点暖光 = 崖顶的篝火'], attach='b')
    N.note(P(info['flower']), (40, 690), ['粉荷的金色莲蓬亮一下', '（59.2–60.6 s 过荷塘时擦过）'], attach='r')
    lx, ly = info['leaf']
    N.note((lx + 40, ly + 60), (1300, 1000), ['「玄奘」立叶从窗边擦过', '（来时翠鸟就从这片叶上起飞）'], attach='t')
    plain(N, (40, 1004), ['59.2 s 入水后变闷的声音重新打开', '茎都从窗口往外辐射：镜头仰着，从它们中间升上去'])
else:
    # r28: the previz's camera at 59.2 s (1.2 m under the bead, looking straight up, 10.7 mm); the mouth is off the axis, above the bead
    mx_, my_ = info['mouth_top']
    s2, s7 = P(info['star2']), P(info['star7'])
    lx, ly = info['leaf']
    N.note((cx + 128, cy + 8), (1300, 470), ['59.2 s 气泡顶破水面：泡壳撕开，溅起一圈水冠', '珠上亮出「莫贺延碛」= 小黄鸭想到了'], attach='l')
    N.note((mx_ - 6, my_ + 46), (1250, 214), ['珠顶上露出下一扇窗：云底的井口', '（离水 362 m、宽 180 m，月光柱从这儿上去），', '口里被星云染成紫色（60.6 s 穿过，藏刀②）'], attach='l')
    N.note((760, 268), (40, 128), ['井口四周是云底：暗蓝灰，挨着荷塘的一面透一点青，', '往外撕成一团团，再往外是晴的夜空'], attach='b')
    N.note([s2, (cx + 0.62 * (s7[0] - cx), cy + 0.62 * (s7[1] - cy))], (40, 590), ['两根金丝连着 #02、#07 = 两处出处', '（#07 在「玄奘」立叶后面，和预演一样）'], attach='r')
    N.note((1890, 262), (1440, 112), ['斯涅尔窗长满画面，只剩四角还是水下', '（藏刀③：水面；窗沿一圈压着沙脊）'], attach='rb')
    fx, fy = info['flower']
    N.note((fx + 62, fy - 6), (1440, 610), ['粉荷的金色莲蓬亮一下', '（59.2–60.6 s 过荷塘时擦过）'], attach='l')
    N.note((lx + 60, ly - 60), (1440, 830), ['「玄奘」立叶从窗边擦过', '（来时翠鸟就从这片叶上起飞）'], attach='l')
    plain(N, (40, 1004), ['59.2 s 入水后变闷的声音重新打开；镜头在珠下 1.2 m 正朝上，背对月亮（月亮、篝火都在画下面外）', '茎都从窗口往外辐射：镜头仰着，从它们中间升上去'])
lab = N.apply(lab)
save(lab, 'ch2_F9_breach.jpg')

# ---------------------------------------------------------------- F10 · 1:01.4 收星
info, disp = load('stars')
H, W = disp.shape[:2]
clean = subtitle(disp, '出处收成小珠，挂在答案上')
save(clean, 'ch2_F10_stars_clean.jpg')
lab = tag(clean, 'F10 · 1:01.4', '收星 —— 星云里往上升，前方是小黄鸭的圆眼')
N = Notes(W, H, 1.0)
cx, cy = info['bead']
ex, ey, EA, EB = info['eye']
lx, ly = info['lantern']
s7 = P(info['star7']); b2 = P(info['bead2'])
N.note((s7[0] + 14, s7[1] - 4), (990, 112), ['#07 还在路上：金丝绷着往回收（= ②）', '身后拖一道琥珀色的尾巴'], attach='l')
N.note((lx + 0.20 * EA + 4, ly), (1300, 330), ['右上这团亮光 = 马灯的火苗', '从外面看，就是圆眼里那颗高光'], attach='l')
N.note((ex + EA - 4, ey + 70), (1300, 470), ['暖色圆窗 = 从里面看出去的「呆萌」圆眼，', '只透篝火的光（火在下面，糊成一片光斑）'], attach='l')
N.note((cx + 70, cy + 56), (1300, 640), ['答案珠钉在画面正中，「莫贺延碛」还亮着'], attach='l')
if V1:
    N.note((b2[0] - 17, b2[1]), (380, 466), ['#02 已经收成琥珀小珠', '挂在答案珠上（= ①）'], attach='r')
else:
    N.note((b2[0] - 22, b2[1]), (380, 466), ['#02 已经收成琥珀小珠', '贴在答案珠上（= ①）'], attach='r')
N.note((230, 330), (40, 128), ['60.6 s 刚穿过云井口（藏刀②），云絮被甩出画'], attach='b')
N.note((520, 760), (40, 800), ['星星拉成放射线：越往上越快'], attach='t')
plain(N, (40, 1004), ['62.2 s 穿过瞳孔（藏刀①：黑），镜头在黑里掉头，', '出来就在用户肩后（F11），3D 换回 2.5D'])
lab = N.apply(lab)
save(lab, 'ch2_F10_stars.jpg')
print('ok')
