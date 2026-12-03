#!/usr/bin/env python3
"""
第 35 轮收尾 · S3 穿旋臂的新关键帧 F1 / F2 / F3（M81 的星系）——由合成出（Ch2Animatic32，m81 / s3fx 开着，不带时间码、字幕、深度计），
这里只加标签和分镜批注（照 s2_notes.py 的样子）；位置按 final30_nebula 的镜头算（星球、星系中心、目标星团）。
旧版（第 26 轮照预演重出的概念帧）挪进 concept/ch2/out/old/（_v2）。
  cd harness-rag-opening
  BUNDLE=out/bundle GL=angle TIMEOUT=240000 SCALE=1 FMT=png COMP=Ch2Animatic32 PROPS='{"tc":false,"subs":false,"gauge":false}' FRAMES=660,922,1050 node scripts/stills.mjs out/r35close/kf
  cd ../ch2_concept && python m35_notes.py
输出 harness-rag-opening/concept/ch2/out/ch2_F1.jpg、ch2_F2.jpg、ch2_F3.jpg 和各自的 _clean。
"""
import sys, os, json, shutil
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import tag, T  # noqa: E402
from notes8 import Notes  # noqa: E402
import final30_nebula as FN  # noqa: E402
import m15 as M15  # noqa: E402

HO = os.path.join(HERE, '..', 'harness-rag-opening') + os.sep
SRC = HO + os.path.join('out', 'r35close', 'kf') + os.sep
OUTD = HO + os.path.join('concept', 'ch2', 'out') + os.sep
D = os.path.join(HERE, 'out') + os.sep
TM = json.load(open(HO + os.path.join('src', 'ch2r32', 'timemap.json'), encoding='utf-8'))
KN = np.asarray(TM['knots'], float)


def old_of(t): return float(M15.pchip(KN[:, 0], KN[:, 1], t)[0])
def load(f): return np.asarray(Image.open(SRC + f).convert('RGB'), np.float32) / 255.0


def save(d, name):
    Image.fromarray((np.clip(d, 0, 1) * 255 + 0.5).astype(np.uint8)).save(D + name, quality=92)
    shutil.copy(D + name, OUTD + name)


def scr(cam, X):
    x, y, z = cam.project(np.asarray(X, np.float32)[None])
    return float(x[0]), float(y[0])


def frame(fr, label, sub, notes):
    t = fr / 60.0
    cam, s = FN.cam_at(old_of(t))
    disp = load('s%d.png' % fr); H, W = disp.shape[:2]; sc = W / 1920
    name = 'ch2_' + label.split(' ')[0]
    save(disp, name + '_clean.jpg')
    lab = tag(disp, label, sub, scale=sc)
    N = Notes(W, H, sc)
    P = np.asarray(s['P'], float)
    pts = dict(planet=scr(cam, P), core=scr(cam, (0.0, 0.0, 0.0)), bulge=scr(cam, (0.0, 6.0, 0.0)), T=scr(cam, T),
               beyondT=scr(cam, np.asarray(T, float) + 45.0 * cam.f * np.array([1.0, 0.0, 1.0])))
    rp = cam.F * 0.3 / float((P - cam.pos) @ cam.f)
    for key, off, q, lines, att in notes:
        if key == 'abs':                       # a point picked on the frame itself (px, 1920 x 1080)
            p = (off[0] * sc, off[1] * sc)
        else:
            p = pts[key]; p = (p[0] + off[0] * rp, p[1] + off[1] * rp)
        N.note(p, q, lines, attach=att)
    save(N.apply(lab), name + '.jpg')
    print('ok', label, {k: tuple(round(v) for v in p) for k, p in pts.items()}, 'planet r %.0f px' % rp)


if __name__ == '__main__':
    frame(660, 'F1 · 0:11.0', 'M81 现身：金色的核、蓝白的云臂、褐色的尘带，问题还绕在环上', [
        ('bulge', (0, 0), (1260, 70), ['核是立体的核球（照片里核比盘圆）：', '从盘上鼓起来，不是平贴的金板'], 'l'),
        ('planet', (0.62, -0.55), (60, 160), ['星球右上一道暖白的逆光，', '把它从后面的星里勾出来'], 'r'),
        ('planet', (-0.2, 1.25), (60, 960), ['问题的字绕在环上（S2 收进来的）'], 'r'),
    ])
    frame(922, 'F2 · 0:15.4', '在盘里穿过：近处的星划过，内盘侧看是一道有厚度的暖带', [
        ('abs', (1760, 436), (1240, 120), ['内盘侧着看：有上下层次的暖带，', '核球在画外右边，带往那边越来越暖'], 'l'),
        ('T', (0, 0), (980, 330), ['目标星团的暖光在前方'], 'l'),
        ('planet', (-0.9, 0.9), (60, 960), ['近处是原来片子自己的星（40 gu 以内），', '中距离是 M81 化成的星，一路划过'], 'r'),
        ('planet', (1.4, 0.0), (1300, 960), ['问题环侧成一条线'], 'l'),
    ])
    frame(1050, 'F3 · 0:17.5', '刹车：空地里暖金色的目标星团，后面是 M81 的远臂', [
        ('T', (0, 0), (60, 300), ['目标星团靠自己的光显出范围，', '周围没有被挤开的亮星、没有白雾'], 'r'),
        ('beyondT', (0, 0), (1260, 100), ['后面那段 M81 的远臂：白色云带，', '粉结成串、淡了'], 'l'),
        ('planet', (0, 0), (60, 960), ['星球被甩出去'], 'r'),
    ])
