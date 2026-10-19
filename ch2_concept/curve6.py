# F6 dive: camera pitch / altitude vs time, with F6a / F6b / F7 thumbnails
import numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.offsetbox import OffsetImage, AnnotationBbox
from PIL import Image

FR = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Regular.otf'
FM = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Medium.otf'
FB = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Bold.otf'
for f in (FR, FM, FB): fm.fontManager.addfont(f)
fr = fm.FontProperties(fname=FR); fmd = fm.FontProperties(fname=FM); fb = fm.FontProperties(fname=FB)
plt.rcParams['font.family'] = fm.FontProperties(fname=FR).get_name()
plt.rcParams['axes.unicode_minus'] = False

BG = '#0B0A1C'; PANEL = '#121130'; GRID = '#2A2A55'; TXT = '#E8E6F5'; DIM = '#9C9AC0'
CYAN = '#7FE3FF'; AMBER = '#FFC46B'; GOLD = '#FFD27A'; PINK = '#FF9CC2'

def pchip(xk, yk, x):
    xk = np.asarray(xk, float); yk = np.asarray(yk, float)
    h = np.diff(xk); dl = np.diff(yk) / h
    m = np.zeros_like(yk)
    for i in range(1, len(xk) - 1):
        if dl[i - 1] * dl[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / dl[i - 1] + w2 / dl[i])
    m[0], m[-1] = dl[0] * 0.5, dl[-1] * 0.5
    out = np.empty_like(x)
    for j, xx in enumerate(x):
        i = min(max(np.searchsorted(xk, xx) - 1, 0), len(xk) - 2)
        t = (xx - xk[i]) / h[i]
        h00, h10, h01, h11 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t, -2 * t**3 + 3 * t**2, t**3 - t**2
        out[j] = h00 * yk[i] + h10 * h[i] * m[i] + h01 * yk[i + 1] + h11 * h[i] * m[i + 1]
    return out

tk = [30.0, 30.5, 31.5, 32.8, 34.5, 35.5, 36.0]
pk = [-8.0, -9.0, -25.0, -35.0, -75.0, -90.0, -90.0]
ak = [205, 195, 150, 55, 16, 8, 8]
bk = [192, 178, 128, 40, 9.5, 2.6, 0.55]
t = np.linspace(30.0, 36.0, 600)
pitch = pchip(tk, pk, t)
alt = np.exp(pchip(tk, np.log(ak), t)); balt = np.exp(pchip(tk, np.log(bk), t))
VF = 70.0

fig = plt.figure(figsize=(16, 11.25), dpi=120, facecolor=BG)
fig.text(0.045, 0.962, 'F6 俯冲段 · 镜头俯仰角与高度', fontproperties=fb, fontsize=21, color=TXT)
fig.text(0.045, 0.936, '坠落 24–30 s　·　俯冲 30–36 s（从坠落借 1 s）　·　vfov 70° 全程不变，只靠低头让地平线出画', fontproperties=fr, fontsize=12.5, color=DIM)

X0, XW = 0.065, 0.80
axp = fig.add_axes([X0, 0.36, XW, 0.345], facecolor=PANEL)
axa = fig.add_axes([X0, 0.075, XW, 0.235], facecolor=PANEL, sharex=axp)
for ax in (axp, axa):
    for s_ in ax.spines.values(): s_.set_color(GRID)
    ax.tick_params(colors=DIM, labelsize=11)
    ax.grid(True, color=GRID, lw=0.7, alpha=0.8)

# ---- pitch panel
axp.axhspan(-VF / 2, 5, color=CYAN, alpha=0.06, lw=0)
axp.axhline(-VF / 2, color=CYAN, lw=1.3, ls=(0, (6, 4)), alpha=0.9)
axp.text(35.88, 2.0, '画面里有地平线', fontproperties=fmd, fontsize=12, color=CYAN, alpha=0.9, ha='right', va='top')
axp.text(30.04, -96.5, '画面里没有天：只剩沙丘和水', fontproperties=fmd, fontsize=12, color=DIM, ha='left', va='center')
axp.plot(t, pitch, color=TXT, lw=2.6, solid_capstyle='round', zorder=4)
axp.scatter(tk[:-1], pk[:-1], s=46, color=BG, edgecolor=TXT, lw=1.8, zorder=5)
axp.scatter([36.0], [-90], s=70, color=GOLD, edgecolor=GOLD, zorder=5)
ev = [(30.0, -8, '出云 −8°：地平线离画面顶 40%，月牙泉只是远处一弯光', (30.07, -2.6), 'left', TXT),
      (31.5, -25, '鸟开始俯冲，镜头跟着低头', (31.6, -19.0), 'left', TXT),
      (32.8, -35, '−35°（= −vfov/2）：地平线出了画面上沿', (32.92, -29.6), 'left', CYAN),
      (34.5, -75, '刹车：离水 ≈16 m，\n同时开始转约 20°', (34.36, -86.0), 'right', TXT),
      (35.5, -90, '正俯视 −90°', (35.36, -96.3), 'right', TXT),
      (36.0, -90, '鸟落叶 → F7', (35.86, -74.0), 'right', GOLD)]
for k, (x, y, s_, (tx, ty), ha, c) in enumerate(ev):
    axp.annotate(s_, (x, y), (tx, ty), fontproperties=fr, fontsize=11.5, color=c, ha=ha, va='center',
                 arrowprops=None if k == 0 else dict(arrowstyle='-', color=DIM, lw=0.9, ls=(0, (2, 2)), shrinkA=3, shrinkB=5))
axp.set_ylim(-100, 5); axp.set_xlim(29.85, 36.15)
yt = [0, -15, -30, -45, -60, -75, -90]
axp.set_yticks(yt); axp.set_yticklabels(['%d°' % v if v == 0 else '−%d°' % -v for v in yt])
axp.set_ylabel('镜头俯仰角', fontproperties=fmd, fontsize=13, color=TXT)
plt.setp(axp.get_xticklabels(), visible=False)

# ---- altitude panel (log)
axa.set_yscale('log')
for lo, hi, lab, c in ((110, 320, '一团光', '#8FA0D8'), (24, 110, '星图', CYAN), (0.4, 24, '叶子', '#7CC9A0')):
    axa.axhspan(lo, hi, color=c, alpha=0.08, lw=0)
    axa.text(36.22, np.sqrt(lo * hi), lab, fontproperties=fmd, fontsize=12, color=c, va='center', ha='left', clip_on=False)
for yb in (110, 24):
    axa.axhline(yb, color='#4A4A80', lw=0.9, ls=(0, (1, 2.5)))
axa.text(36.22, 520, '画面里看到的', fontproperties=fr, fontsize=10.5, color=DIM, va='center', ha='left', clip_on=False)
axa.plot(t, alt, color=TXT, lw=2.4, label='镜头高度')
axa.plot(t, balt, color=AMBER, lw=1.8, ls=(0, (5, 3)), label='翠鸟高度')
axa.scatter(tk[:-1], ak[:-1], s=34, color=BG, edgecolor=TXT, lw=1.5, zorder=5)
for x, a in zip(tk[:-1], ak[:-1]):
    if x == 30.5: continue
    axa.text(x + 0.03, a * 1.32, '%g m' % a, fontproperties=fr, fontsize=10, color=DIM, ha='left', va='bottom')
axa.annotate('镜头停在 8 m，\n鸟继续往下落', (35.5, 8), (34.62, 2.0), fontproperties=fr, fontsize=11, color=TXT, ha='right', va='center',
             arrowprops=dict(arrowstyle='-', color=DIM, lw=0.9, ls=(0, (2, 2)), shrinkB=4))
axa.set_ylim(0.4, 320)
axa.set_yticks([1, 10, 50, 200]); axa.set_yticklabels(['1 m', '10 m', '50 m', '200 m'])
axa.set_ylabel('离水高度', fontproperties=fmd, fontsize=13, color=TXT)
axa.set_xticks([30, 31, 32, 33, 34, 35, 36]); axa.set_xticklabels(['0:30', '0:31', '0:32', '0:33', '0:34', '0:35', '0:36'])
leg = axa.legend(loc='lower left', frameon=False, prop=fr, fontsize=11)
for tx in leg.get_texts(): tx.set_color(TXT); tx.set_fontproperties(fr)
axa.set_xlabel('时间', fontproperties=fmd, fontsize=12, color=DIM)

# ---- thumbnails (vertical connectors drop straight onto their keyframe)
thumbs = [('out/F6a_raw.png', 30.0, 'F6a · 0:30　出云平视', 0.17),
          ('out/F6b_raw.png', 32.8, 'F6b · 0:33　低头俯冲', 0.47),
          ('out/F7raw_full.png', 36.0, 'F7 · 0:40　正俯视（构图不变）', 0.77)]
YB = 0.735
for path, tt, lab, xf in thumbs:
    im = Image.open(path).convert('RGB'); im.thumbnail((372, 210), Image.LANCZOS)
    w_, h_ = im.size
    fw, fh = w_ / fig.bbox.width, h_ / fig.bbox.height
    ax = fig.add_axes([xf - fw / 2, YB, fw, fh]); ax.imshow(np.asarray(im)); ax.set_xticks([]); ax.set_yticks([])
    for s_ in ax.spines.values(): s_.set_color('#5A5A90'); s_.set_linewidth(1.2)
    fig.text(xf, YB + fh + 0.008, lab, fontproperties=fmd, fontsize=12, color=TXT, ha='center')
    py = float(pchip(tk, pk, np.array([tt]))[0])
    xd, yd = axp.transData.transform((tt, py))
    xfig, yfig = fig.transFigure.inverted().transform((xd, yd))
    fig.add_artist(matplotlib.lines.Line2D([xfig, xfig], [YB, yfig + 0.011], color='#6A6AA0', lw=0.9, ls=(0, (3, 3))))
fig.savefig('out/old/ch2_F6_curve_v1.png', facecolor=BG)
print('saved')
