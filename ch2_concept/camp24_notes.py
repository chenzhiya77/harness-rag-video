#!/usr/bin/env python3
"""
第 24 轮 · 篝火关键帧的字幕 / 标签 / 分镜批注（读 camp24.py 的 out24/camp_<which>_raw.png + _info.json）
第 25 轮（续四）：环境换成 camp25_env.py（视平线 470、崖顶后沿、沙海、烽燧 ①–⑥、崖沿缺口），批注跟着改
  python3 camp24_notes.py ask|answer
输出 out24/ch2_F0b_ask(_clean).jpg、ch2_F11_answer(_clean).jpg，并拷到 harness-rag-opening/concept/ch2/out/
"""
import sys, json, math, shutil
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, '/data/ch2_concept')
from core import subtitle, tag, over
from notes8 import Notes

WHICH = sys.argv[1] if len(sys.argv) > 1 else 'ask'
D = '/data/ch2_concept/out24/'
info = json.load(open(D + 'camp_%s_info.json' % WHICH))
disp = np.asarray(Image.open(D + 'camp_%s_raw.png' % WHICH).convert('RGB'), np.float32) / 255.0
H, W = disp.shape[:2]
sc = W / 1920
OUTD = '/data/harness-rag-opening/concept/ch2/out/'

def save(d, name):
    Image.fromarray((np.clip(d, 0, 1) * 255 + 0.5).astype(np.uint8)).save(D + name, quality=92)
    shutil.copy(D + name, OUTD + name)

def dashed_rect(img, x0, y0, x1, y1, col=(255, 255, 255, 215), dash=10, w=2):
    dr = ImageDraw.Draw(img)
    for (ax, ay, bx, by) in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
        L_ = math.hypot(bx - ax, by - ay); n = max(1, int(L_ / dash))
        for i in range(0, n, 2):
            u0, u1 = i / n, min(n, i + 1) / n
            dr.line([(ax + (bx - ax) * u0, ay + (by - ay) * u0), (ax + (bx - ax) * u1, ay + (by - ay) * u1)], fill=col, width=w)

def plain(N, q, lines, col=(255, 255, 255, 215)):
    """a note without a leader (same font / shadow as Notes.note)"""
    for k, ln in enumerate(lines):
        yy = q[1] + (k + 0.5) * N.lh
        N.dr.text((q[0], yy), ln, font=N.f, fill=col, anchor='lm')
        N.ds.text((q[0], yy), ln, font=N.f, fill=255, anchor='lm')

U = info['user']
eye = info['eye']; lamp = info['lamp']; s2, s7 = info['star2'], info['star7']
horse_eye = (info['horse'][0] + 650 * 0.86, info['horse'][1] + 130 * 0.86)
ENV = info['env']

if WHICH == 'ask':
    clean = subtitle(disp, '问题飞进它的眼睛，检索开始', scale=sc)
    save(clean, 'ch2_F0b_ask_clean.jpg')
    lab = tag(clean, 'F0b · 0:03', '提问：一句话从右往左飞进小黄鸭的右眼', scale=sc)
    # where the camera ends up at 6 s: a 16:9 frame on the right eye
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    fw, fh = 224, 126
    dashed_rect(ov, eye[0] - fw / 2, eye[1] - fh / 2, eye[0] + fw / 2, eye[1] + fh / 2)
    lab = over(lab, ov)
    N = Notes(W, H, sc)
    g = {c: (x, y) for c, x, y, s in info['glyphs']}
    N.note([g['渴'], tuple(info['cursor'])], (1290, 150), ['问题从用户头上逐字飘起（光珠 = 光标），', '像弹幕一样从右往左飞，越过火堆；', '「唐」先进右眼，「？」最后进去'])
    N.note((eye[0] + fw / 2, eye[1] + 20), (1012, 612), ['3.2–6 s 顺着这条弧推进右眼（虚线框）', '= 回程的第三扇圆窗'], attach='l')
    N.note([s7, s2], (1478, 40), ['#02、#07 两颗琥珀星还很淡'], attach='l')
    N.note([tuple(ENV['b6']), tuple(ENV['b5']), tuple(ENV['caravan'])], (1450, 290),
           ['第一章的烽燧 ①–⑥ 排成来时的路，越近越大；', '⑥ 就是点着这堆篝火的那座；沙谷里有驼队'], attach='b')
    N.note([tuple(ENV['cairn']), (1130, 478)], (800, 250),
           ['视平线抬到 y 470：马身后约 5 m 是崖顶后沿，', '后沿之外，整片沙海都在视平线以下', '（崖顶往下看；越远越亮、越淡）'], attach='b')
    N.note(tuple(ENV['windows'][0]), (170, 992), ['崖沿缺口：往下看是第一章的窟窗（书库）', '竖着三层：星 / 篝火 / 窟窗'], attach='l')
    rx0, ry0, rx1, ry1 = info['roll']; wx0, wy0, wx1, wy1 = info['wood']
    N.note([(560, 850), ((rx0 + rx1) / 2, ry1 - 4), (wx0 + 40, wy1 - 18)], (690, 1028), ['火光照到约 3 m（光池），铺盖卷、柴堆都在光里；鞍袋和小黄鸭的长影拖到马脚下'])
    N.note((884, 262), (836, 172), ['风从右往左：烟、围巾、吹起的沙都往左'], attach='l')
    N.note((U['hx0'] - 4, 735), (1408, 934), ['用户：方块画风的背影（兜帽 + 围巾），不露脸', '离镜头最近，略失焦；朝火的一侧勾暖边'], attach='t')
    N.note(horse_eye, (40, 112), ['方块马侧身站在小黄鸭身后，头朝火', '（片头的朝向，不用镜像）'])
    N.note([lamp, (info['waterskin'][0] - 4, info['waterskin'][1] + 62)], (40, 330), ['马灯 = 大模型，挂在鞍前，一直亮着；', '鞍后挂着半空的水囊（呼应「渴」）'])
    N.note((652, 728), (40, 846), ['小黄鸭坐在鞍袋上，「正常」眼看着用户', '3.2 s 接住问题，换「呆萌」圆眼'], attach='r')
    plain(N, (720, 36), ['2.5D 分层（远 → 近）：星空 / 远山 / 沙海（三排沙丘 + 烽燧）/ 崖顶后沿 /', '马 + 马灯 / 小黄鸭 + 鞍袋 / 篝火 / 字 / 用户 / 崖沿缺口'])
    lab = N.apply(lab)
    save(lab, 'ch2_F0b_ask.jpg')
else:
    clean = subtitle(disp, '答案带着出处，回到篝火边', scale=sc)
    save(clean, 'ch2_F11_answer_clean.jpg')
    lab = tag(clean, 'F11 · 1:04.8', '回答：整句出完，①② 落在分句末尾', scale=sc)
    N = Notes(W, H, sc)
    bx0, by0, bx1, by1 = info['bubble']
    b1, b2 = info['beads']; cur = info['cursor']
    N.note((1480, by0), (1440, 112), ['答案珠在火堆上方压扁成暖色半透明的胶囊，', '片头标题的衬线字，流式出完整句'], attach='b')
    N.note([tuple(b2), tuple(b1)], (1300, 452), ['①② = 两颗琥珀小珠（出处），不另加出处那行'], attach='t')
    N.note(tuple(cur), (1300, 520), ['句尾「·」光标还在呼吸'], attach='l')
    N.note([s7, s2], (1440, 40), ['65.2 s 起 #02、#07 变亮 = 出处'], attach='l')
    N.note(horse_eye, (40, 112), ['马「开心」，马灯火苗落回平稳'])
    N.note((760, 628), (40, 846), ['小黄鸭说完换「眯眼笑」'], attach='r')
    plain(N, (1300, 588), ['65.2–66.6 s 退回宽景时，', '气泡缩成篝火上空一粒暖光'])
    lab = N.apply(lab)
    save(lab, 'ch2_F11_answer.jpg')
print('ok', WHICH)
