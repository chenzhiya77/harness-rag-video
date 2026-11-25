#!/usr/bin/env python3
"""
第 32 轮 · S8（掠月，加力量，定稿：50 mm）：F8m / F8w 的新关键帧——这一轮的 hero 帧由合成出（Ch2Animatic32，s8 默认 50），
这里只加标签和分镜批注（照 rider32_notes.py 的样子）。批注的指点位置按逐帧表（rows_s8f50）投出来。
  cd harness-rag-opening
  GL=angle TIMEOUT=240000 SCALE=1 FMT=png COMP=Ch2Animatic32 PROPS='{"tc":false,"subs":false,"gauge":false}' FRAMES=2561,2663 node scripts/stills.mjs out/r32/f8_s8f
  cd ../ch2_concept && python s8f_notes.py
输出 harness-rag-opening/concept/ch2/out/ch2_F8m(_clean).svg（覆盖）、ch2_F8w_v13(_clean).svg（新版本）；
原来的 F8m 缩到 2/3 收进 old/ch2_F8m_v2*.svg，F8w v12 缩到 2/3 挪进 old/ch2_F8w_v12*.svg（只做一次），old/README.md 各加一行。
"""
import sys, os, json, gzip, math
import numpy as np
from PIL import Image
sys.path.insert(0, '/data/ch2_concept')
from core import tag
from notes8 import Notes
import svgjpg

HO = '/data/harness-rag-opening/'
SRC = HO + 'out/r32/f8_s8f/'
OUTD = HO + 'concept/ch2/out/'
SCR = '/data/ch2_concept/out25/tune/r32/s8/'

# ---------------------------------------------------------------- archive the round-31 pair once (2/3 size, as the earlier versions)
def shrink(src, dst, note):
    im = svgjpg.read(src); w, h = im.size
    svgjpg.write(im.resize((w * 2 // 3, h * 2 // 3), Image.LANCZOS), dst, note=note)


for a, b, rm in (('ch2_F8m.svg', 'ch2_F8m_v2.svg', False), ('ch2_F8m_clean.svg', 'ch2_F8m_v2_clean.svg', False),
                 ('ch2_F8w_v12.svg', 'ch2_F8w_v12.svg', True), ('ch2_F8w_v12_clean.svg', 'ch2_F8w_v12_clean.svg', True)):
    if not os.path.exists(OUTD + 'old/' + b) and os.path.exists(OUTD + a):
        shrink(OUTD + a, OUTD + 'old/' + b, f'{a}（第 31 轮）缩到 2/3 的 JPEG，包成 SVG 是为了能走纯文本推送')
    if rm and os.path.exists(OUTD + 'old/' + b) and os.path.exists(OUTD + a):
        os.remove(OUTD + a)
readme = OUTD + 'old/README.md'
R = open(readme, encoding='utf-8').read()
if 'ch2_F8m_v2.svg' not in R:
    row1 = ('| `ch2_F8m_v2.svg`、`ch2_F8m_v2_clean.svg` | F8m · 0:47.3 顶点（28 mm：鸟张满翅掠过月盘，鸟占画宽约 7.5 %、月盘占画高约 9 %，金色轨迹从「玄奘」叶一弧升上来）。缩到 2/3 包进 SVG'
            ' | 第 32 轮：S8 加力量——起跳后镜头后撤同时推到 50 mm（推拉变焦），鸟大小不变、月亮在它身后胀大（新时间 0:42.7） | `ch2_F8m.svg`、`ch2_F8m_clean.svg` |')
    row2 = ('| `ch2_F8w_v12.svg`、`ch2_F8w_v12_clean.svg` | F8w · 0:49.5 半水半天（鸟扎进水里，水花很小，远景鸣沙山 + 篝火）。缩到 2/3 包进 SVG'
            ' | 第 32 轮：S8 加力量——俯冲加速，碰水停 3 帧、白芯金晕的闪光、画面一震，水花放大（新时间 0:44.4） | `ch2_F8w_v13.svg`、`ch2_F8w_v13_clean.svg` |')
    lines = R.split('\n'); k = max(i for i, l in enumerate(lines) if l.startswith('| `'))
    lines[k + 1:k + 1] = [row1, row2]; open(readme, 'w', encoding='utf-8').write('\n'.join(lines))

# ---------------------------------------------------------------- anchors from the rows (the frame's old time through the time map)
P = json.load(open(HO + 'public/ch2final/pond/pond.json', encoding='utf-8'))
ROWS = np.frombuffer(gzip.decompress(open(HO + 'public/ch2final/pond/rows_s8f50.bin.gz', 'rb').read()), dtype=np.float32).reshape(-1, P['row_w']).astype(float)
kn = np.array(json.load(open(HO + 'src/ch2r32/timemap.json', encoding='utf-8'))['knots'], float)
_g = np.linspace(40.0, 46.0, 60001)


def _old(tn):                                   # (the map's PCHIP is near-linear between per-frame knots in S8; a fine interp is enough for anchors)
    return float(np.interp(tn, kn[:, 0], kn[:, 1]))


row = lambda o: ROWS[int(round(o * P['row_hz'])) - P['row_i0']]


def proj(o_cam, p):
    r = row(o_cam); O, f, rr, u, F = r[0:3], r[3:6], r[6:9], r[9:12], r[12]; d = np.asarray(p, float) - O; z = d @ f
    return (960 + F * (d @ rr) / z, 540 - F * (d @ u) / z)


def proj_dir(o_cam, D):
    r = row(o_cam); f, rr, u, F = r[3:6], r[6:9], r[9:12], r[12]; z = D @ f
    return (960 + F * (D @ rr) / z, 540 - F * (D @ u) / z)


def load(f):
    return np.asarray(Image.open(SRC + f).convert('RGB'), np.float32) / 255.0


def to_im(d): return Image.fromarray((np.clip(d, 0, 1) * 255 + 0.5).astype(np.uint8))


def campfire(disp, box):
    """the campfire on the ridge: the brightest warm pixel in box (x0, y0, x1, y1)"""
    x0, y0, x1, y1 = box; c = disp[y0:y1, x0:x1]; s = c[..., 0] + c[..., 1] - 0.5 * c[..., 2]        # the flame: the brightest warm pixel
    j = int(np.argmax(s)); return (x0 + j % (x1 - x0), y0 + j // (x1 - x0))


def deliver(clean, lab, name, title):
    for im, nm in ((clean, f'{name}_clean.svg'), (lab, f'{name}.svg')):
        to_im(im).save(SCR + nm.replace('.svg', '.jpg'), quality=92)
        svgjpg.write(to_im(im), OUTD + nm, quality=86, note=f'{nm[:-4]}：{title}（Ch2Animatic32 第 32 轮 s8=50 的单帧，s8f_notes.py 加批注）的 JPEG，包成 SVG 是为了能走纯文本推送')


MOON = np.array(P['consts']['MOON_AIR'], float)

# F8m · 0:42.7 the apex: the bird over the moon, 50 mm
fr = 2561; o = _old(fr / 60)
disp = load(f's{fr}.png'); H, W = disp.shape[:2]; sc = W / 1920
r = row(o); bird = proj(o, r[19:22]); leaf = proj(o, r[13:16]); trail = proj(o, row(46.15)[19:22]); moon = proj_dir(o, MOON)
fire = campfire(disp, (500, 420, 850, 560))                                    # (left of and below the bird: its breast is orange too)
lab = tag(disp, 'F8m · 0:42.7', '掠月：鸟张着翅膀压过月盘，月亮在它身后胀大', scale=sc)
N = Notes(W, H, sc)
N.note((bird[0] + 70, bird[1] - 30), (1240, 230), ['推拉变焦：起跳后镜头后撤 9.3 → 15.5 m，焦距同时 28 → 50 mm；', '鸟大小几乎不变（占画宽 13.5 %），月亮胀大（占画高 9 % → 17 %）'], attach='l')
N.note((moon[0] + 80, moon[1] + 60), (1240, 420), ['只在过月亮这 0.64 s 慢到 0.3×（进 8 帧、出 6 帧），', '起跳、上升、俯冲都按真实速度'], attach='l')
N.note(trail, (1240, 640), ['金色轨迹：从「玄奘」叶一弧升上来；', '起跳时叶子回弹，甩起的水珠各含一个小月亮'], attach='l')
N.note((leaf[0], min(leaf[1], 1050)), (1240, 900), ['「玄奘」叶和粉荷：长焦下只露个边'], attach='l')
N.note(fire, (40, 200), ['沙脊上的篝火 = 开场的营地'], attach='r')
deliver(disp, N.apply(lab), 'ch2_F8m', 'F8m · 0:42.7 掠月')

# F8w · 0:44.4 the hit: the 3-frame hold, the flash, the jolt
fr = 2663; o = _old(fr / 60)
disp = load(f's{fr}.png'); H, W = disp.shape[:2]; sc = W / 1920
E = np.array(json.load(open(HO + 'public/ch2final/dive/dive.json', encoding='utf-8'))['E'], float)
ent = proj(o, E); tr = proj(o, row(49.30)[19:22]); moon = proj_dir(o, MOON)
lab = tag(disp, 'F8w · 0:44.4', '入水：碰水停 3 帧，一团闪光，画面一震', scale=sc)
N = Notes(W, H, sc)
N.note((ent[0] - 25, ent[1]), (40, 330), ['碰水那一下停 3 帧（几乎不走）：白芯金晕的闪光，', '画面同时一震（14 px），声音先压低再一声轰'], attach='r')
N.note(tr, (40, 150), ['俯冲从 0.85× 加速到 1.79×：', '入水前最后 8 帧鸟每帧 32 px（最快 41）'], attach='r')
N.note((ent[0] + 40, ent[1] - 20), (1240, 470), ['接着是水花：水柱 0.74 m、水珠 0.8 m', '（S9 开头，在 0.7× 里升起、落下）'], attach='l')
N.note((ent[0], 760), (1240, 820), ['半水半天（F8w 的构图）：鸟扎进水里，', '在气泡里化成鱼，接着下到殿堂'], attach='l')
deliver(disp, N.apply(lab), 'ch2_F8w_v13', 'F8w · 0:44.4 入水')
print('ok F8m / F8w (r32 s8)', 'anchors: bird', [round(v) for v in bird], 'fire', fire, 'entry', [round(v) for v in ent])
