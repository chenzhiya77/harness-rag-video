# F6 new design (26–40 s): pitch / lens / pond share / speed / altitude, with F6a F6b F6c F7 thumbnails
import numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from math import exp, log
from PIL import Image

FR = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Regular.otf'
FM = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Medium.otf'
FB = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Bold.otf'
for f in (FR, FM, FB): fm.fontManager.addfont(f)
fr = fm.FontProperties(fname=FR); fmd = fm.FontProperties(fname=FM); fb = fm.FontProperties(fname=FB)
plt.rcParams['font.family'] = fr.get_name()
plt.rcParams['axes.unicode_minus'] = False

BG = '#0B0A1C'; PANEL = '#121130'; GRID = '#2A2A55'; TXT = '#E8E6F5'; DIM = '#9C9AC0'
CYAN = '#7FE3FF'; AMBER = '#FFC46B'; GOLD = '#FFD27A'; LAV = '#B9B2F0'; GREEN = '#7CC9A0'

def pchip(xk, yk, x):
    xk = np.asarray(xk, float); yk = np.asarray(yk, float); x = np.atleast_1d(np.asarray(x, float))
    h = np.diff(xk); dl = np.diff(yk) / h
    m = np.zeros_like(yk)
    for i in range(1, len(xk) - 1):
        if dl[i - 1] * dl[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / dl[i - 1] + w2 / dl[i])
    m[0], m[-1] = 0.0, 0.0
    out = np.empty_like(x)
    for j, xx in enumerate(x):
        i = min(max(np.searchsorted(xk, xx) - 1, 0), len(xk) - 2)
        t = (xx - xk[i]) / h[i]
        h00, h10, h01, h11 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t, -2 * t**3 + 3 * t**2, t**3 - t**2
        out[j] = h00 * yk[i] + h10 * h[i] * m[i] + h01 * yk[i + 1] + h11 * h[i] * m[i + 1]
    return out

# ------------------------------------------------------------------ motion model
T0, TC, T1, T3, TB, TL, TE = 26.0, 30.0, 30.2, 33.4, 34.4, 36.0, 40.0
H1, V0, V1 = 340.0, 45.0, 90.0                 # exit cloud at 340 m, 45 -> 90 m/s uniform acceleration
ACC = (V1 - V0) / (T3 - T1)                    # 14.06 m/s^2 ~ 1.43 g
H3 = H1 - (V0 * (T3 - T1) + 0.5 * ACC * (T3 - T1) ** 2)   # 124 m
R0 = V1 / H3; TF = 0.25; RS = 0.39; TAU = 15.54            # brake: perceived push rate r = v/h, fast part halves v in 0.4 s
def cam_h(t):
    if t <= T1: return H1 + V0 * (T1 - t)
    if t <= T3: s = t - T1; return H1 - (V0 * s + 0.5 * ACC * s * s)
    s = t - T3; I = (R0 - RS) * TF * (1 - exp(-s / TF)) + RS * TAU * (1 - exp(-s / TAU))
    return H3 * exp(-I)
def cam_v(t):
    if t <= T1: return V0
    if t <= T3: return V0 + ACC * (t - T1)
    s = t - T3; return ((R0 - RS) * exp(-s / TF) + RS * exp(-s / TAU)) * cam_h(t)
D_B = 10.4                                      # bird rides ~10 m ahead/below (28 u at -73 deg) until the brake
HB3 = H3 - D_B; PB = V1 * (TL - T3) / HB3       # then keeps diving and flares onto the leaf at 36.0
def bird_h(t):
    if t <= 29.6: return cam_h(t)
    if t <= T1: return cam_h(t) - D_B * (t - 29.6) / (T1 - 29.6)
    if t <= T3: return cam_h(t) - D_B
    if t < TL: return HB3 * (1 - (t - T3) / (TL - T3)) ** PB
    return 0.0
def bird_v(t):
    if t <= T3: return cam_v(t)
    if t < TL: return V1 * (1 - (t - T3) / (TL - T3)) ** (PB - 1)
    return 0.0
def pond_frac(t):                               # bbox share of frame, calibrated: 1/9 @ 30.2 (340 m) and 3/4 @ 33.4 (124 m)
    k = log(0.75 / 0.111) / log(H1 / H3)
    return min(1.0, 0.111 * (H1 / cam_h(t)) ** k)

t = np.linspace(T0, TE, 1400)
ch = np.array([cam_h(x) for x in t]); cv = np.array([cam_v(x) for x in t])
bh = np.array([bird_h(x) for x in t]); bv = np.array([bird_v(x) for x in t])
def t_for_frac(f):
    tt = np.linspace(T1, TE, 20000); fr_ = np.array([pond_frac(x) for x in tt]); return float(tt[np.argmax(fr_ >= f)])
t13, tfull = t_for_frac(1 / 3), t_for_frac(0.999)
print('H3 %.1f  ACC %.2f (%.2f g)  t(1/3) %.2f  t(100%%) %.2f' % (H3, ACC, ACC / 9.81, t13, tfull))
for x in (30.2, 31.8, 33.4, 33.8, 34.4, 36.0, 40.0):
    print('t %.1f  h %.1f  v %.1f  r %.2f/s  bird h %.1f v %.1f  pond %.0f%%' % (x, cam_h(x), cam_v(x), cam_v(x) / cam_h(x), bird_h(x), bird_v(x), 100 * pond_frac(x)))

# pitch: in-cloud level, whip down while the bird tucks, cut inside the cloud cover, then top-down OTS
tA = t[t <= TC]; pA = np.where(tA <= 29.6, -5.0, -5.0 - 27.0 * ((tA - 29.6) / (TC - 29.6)) ** 2)
kB = ([TC, T1, 31.8, T3, 33.9, TB, 35.2, TE], [-72.9, -73.0, -74.4, -76.0, -84.5, -90.0, -90.0, -90.0])
tB = t[t >= TC]; pB = pchip(*kB, tB)
pitch_at = lambda x: float(pchip(*kB, [x])[0]) if x >= TC else (-5.0 if x <= 29.6 else -5.0 - 27.0 * ((x - 29.6) / 0.4) ** 2)

# ------------------------------------------------------------------ figure
fig = plt.figure(figsize=(16, 13.5), dpi=120, facecolor=BG)
fig.text(0.045, 0.972, 'F6 出云俯冲段 · 26–40 s 镜头曲线（新版）', fontproperties=fb, fontsize=21, color=TXT, va='top')
fig.text(0.045, 0.944, '云中长焦平视 → 收翅下甩，云遮挡里切成 28mm 俯视 → 45→90 m/s 匀加速下坠 → 3/4 刹车回正 → 慢推进 F7',
         fontproperties=fr, fontsize=12.5, color=DIM, va='top')
X0, XW, XL, XR = 0.07, 0.80, 25.8, 40.25
def mkax(y, h, **kw):
    ax = fig.add_axes([X0, y, XW, h], facecolor=PANEL, **kw)
    for s_ in ax.spines.values(): s_.set_color(GRID)
    ax.tick_params(colors=DIM, labelsize=10.5)
    ax.set_xlim(XL, XR)
    return ax
PH = [(T0, 29.6, '云中 · 化鸟', LAV), (29.6, T1, '收翅\n遮挡', '#8A88B0'), (T1, T3, '匀加速下坠  45 → 90 m/s', CYAN),
      (T3, TB, '刹车 + 回正', AMBER), (TB, TE, '慢推（36.0 鸟落叶）→ F7', GREEN)]
axph = mkax(0.748, 0.026); axln = mkax(0.716, 0.026)
for ax in (axph, axln):
    ax.set_ylim(0, 1); ax.set_yticks([]); ax.set_xticks([])
for a, b, lab, c in PH:
    axph.axvspan(a, b, 0.08, 0.92, color=c, alpha=0.22, lw=0)
    axph.text((a + b) / 2, 0.5, lab, fontproperties=fmd, fontsize=10.5 if '\n' not in lab else 8.2, color=c, ha='center', va='center', linespacing=0.95)
axph.text(XL - 0.12, 0.5, '阶段', fontproperties=fmd, fontsize=11, color=TXT, ha='right', va='center')
axln.axvspan(T0, TC, 0.1, 0.9, color=LAV, alpha=0.25, lw=0); axln.axvspan(TC, TE, 0.1, 0.9, color=CYAN, alpha=0.16, lw=0)
axln.text((T0 + TC) / 2, 0.5, '135 mm · vfov ≈ 9°（只给鸟和云）', fontproperties=fr, fontsize=10.5, color=LAV, ha='center', va='center')
axln.text((TC + TE) / 2, 0.5, '28 mm · vfov ≈ 40° · 鸟后上方 OTS（之后不再变焦）', fontproperties=fr, fontsize=10.5, color=CYAN, ha='center', va='center')
axln.axvline(TC, color=TXT, lw=1.2)
axln.text(XL - 0.12, 0.5, '焦段', fontproperties=fmd, fontsize=11, color=TXT, ha='right', va='center')

axp = mkax(0.502, 0.198); axf = mkax(0.352, 0.135); axv = mkax(0.222, 0.115); axa = mkax(0.055, 0.152)
for ax in (axp, axf, axv, axa):
    ax.grid(True, color=GRID, lw=0.7, alpha=0.8)
    for a, b, lab, c in PH: ax.axvspan(a, b, color=c, alpha=0.035, lw=0)
    ax.axvspan(29.6, T1, color='#000000', alpha=0.18, lw=0)
    ax.axvline(TL, color=GOLD, lw=0.9, ls=(0, (2, 3)), alpha=0.6)
    ax.set_xticks(range(26, 41))
    if ax is not axa: plt.setp(ax.get_xticklabels(), visible=False)
axa.set_xticklabels(['0:%02d' % s for s in range(26, 41)])
axa.set_xlabel('时间', fontproperties=fmd, fontsize=12, color=DIM)
def ann(ax, xy, txy, s, c=TXT, ha='left', va='center', fs=11, arrow=True, fp=None):
    ax.annotate(s, xy, txy, fontproperties=fp or fr, fontsize=fs, color=c, ha=ha, va=va, linespacing=1.25,
                arrowprops=dict(arrowstyle='-', color=DIM, lw=0.9, ls=(0, (2, 2)), shrinkA=3, shrinkB=4) if arrow else None)

# ---- pitch
axp.plot(tA, pA, color=TXT, lw=2.6, solid_capstyle='round', zorder=4)
axp.plot(tB, pB, color=TXT, lw=2.6, solid_capstyle='round', zorder=4)
axp.plot([TC, TC], [pA[-1], pB[0]], color=TXT, lw=1.3, ls=(0, (2, 2)), zorder=3)
axp.axvspan(29.93, 30.07, color='#000000', alpha=0.35, lw=0)
for x in (27.0, T1, T3, TB):
    axp.scatter([x], [pitch_at(x)], s=44, color=BG, edgecolor=TXT, lw=1.8, zorder=5)
axp.scatter([TL, TE], [-90, -90], s=64, color=GOLD, zorder=5)
ann(axp, (27.0, -5), (26.1, -20), '云中：准平视 −5°，看不到天也看不到地\n（高度先藏住）', arrow=True)
ann(axp, (29.75, -8.5), (29.45, -38), '收翅 + 镜头下甩', ha='right')
ann(axp, (TC, -52), (29.86, -52), '云遮挡 4–6 帧\n里切镜头', ha='right', fs=10.5, c=DIM, arrow=False)
ann(axp, (T1, -73), (30.45, -55), '出云 −73°：池塘 1/9，鸟在左下 1/3', c=TXT)
ann(axp, (T3, -76), (32.0, -88), '3/4 交棒 −76°', ha='center')
ann(axp, (TB, -90), (34.62, -66), '回正到 −90°\n（顺带转约 20°）')
ann(axp, (TL, -90), (36.15, -79), '鸟落叶', c=GOLD)
ann(axp, (TE, -90), (39.88, -79), 'F7', c=GOLD, ha='right')
axp.set_ylim(-100, 5)
yt = [0, -15, -30, -45, -60, -75, -90]
axp.set_yticks(yt); axp.set_yticklabels(['%d°' % v if v == 0 else '−%d°' % -v for v in yt])
axp.set_ylabel('镜头俯仰角', fontproperties=fmd, fontsize=12.5, color=TXT)

# ---- pond share of frame (bbox)
tf_ = t[t >= TC]; ff = np.array([pond_frac(x) for x in tf_]) * 100
iris = tf_ <= T1
axf.plot(tf_[iris], ff[iris], color=CYAN, lw=2.0, ls=(0, (1.5, 2)))
axf.plot(tf_[~iris], ff[~iris], color=CYAN, lw=2.6)
axf.axhspan(100, 112, color=CYAN, alpha=0.05, lw=0)
axf.text((T0 + 29.6) / 2, 50, '在云里：还看不到池塘', fontproperties=fr, fontsize=11.5, color=DIM, ha='center', va='center')
pts = [(T1, '1/9 · 一团光', (30.25, 40), 'left'), (31.8, '20%（中点：前慢后猛）', (31.0, 68), 'left'),
       (t13, '1/3 · 叶簇 + 水道', (31.5, 92), 'left'), (T3, '3/4 · 星图', (33.62, 58), 'left')]
for x, lab, txy, ha in pts:
    y = 100 * pond_frac(x)
    axf.scatter([x], [y], s=40, color=BG, edgecolor=CYAN, lw=1.7, zorder=5)
    ann(axf, (x, y), txy, lab, c=CYAN if '·' in lab else TXT, ha=ha, fp=fmd if '·' in lab else fr)
axf.annotate('', (30.95, 5), (30.2, 5), arrowprops=dict(arrowstyle='|-|', color=DIM, lw=0.9, mutation_scale=4))
axf.text(31.05, 5, '在 1/9 附近停 ≈0.75 s，让观众认出目的地', fontproperties=fr, fontsize=9.5, color=DIM, ha='left', va='center')
ann(axf, (tfull, 100), (34.7, 82), '≈33.6 s 池塘撑满画面 → 之后满屏都是叶子（36.0 鸟落叶）', c=TXT)
axf.set_ylim(0, 112); axf.set_yticks([0, 25, 50, 75, 100]); axf.set_yticklabels(['0', '25%', '50%', '75%', '100%'])
axf.set_ylabel('池塘占画面\n（外接框）', fontproperties=fmd, fontsize=12, color=TXT, linespacing=1.1)

# ---- speed
axv.plot(t, cv, color=TXT, lw=2.4, label='镜头')
axv.plot(t, bv, color=AMBER, lw=1.8, ls=(0, (5, 3)), label='翠鸟')
ann(axv, (28.0, 45), (27.0, 66), '45 m/s：接云中段的速度，不从零加速')
ann(axv, (31.8, cam_v(31.8)), (30.35, 88), '≈1.4 g 匀加速')
ann(axv, (T3, 90), (33.55, 96), '90 m/s', va='center')
ann(axv, (33.8, cam_v(33.8)), (34.75, 74), '镜头 0.4 s 内减半 → %d m/s' % round(cam_v(33.8)))
ann(axv, (35.2, bird_v(35.2)), (35.45, 42), '鸟继续扎下去，36.0 收翅落叶', c=AMBER)
ann(axv, (39.0, cam_v(39.0)), (38.2, 26), '慢推 ≈%d m/s 进 F7' % round(cam_v(TE)), ha='center')
axv.set_ylim(0, 105); axv.set_yticks([0, 45, 90]); axv.set_yticklabels(['0', '45', '90'])
axv.set_ylabel('速度 m/s', fontproperties=fmd, fontsize=12, color=TXT)
leg = axv.legend(loc='upper left', frameon=False, prop=fr, fontsize=10.5, ncol=2, bbox_to_anchor=(0.0, 1.02))
for tx in leg.get_texts(): tx.set_color(TXT); tx.set_fontproperties(fr)

# ---- altitude (linear) with what the frame shows
bands = [(360, 560, '云层', LAV), (250, 360, '一团光', '#8FA0D8'), (150, 250, '叶簇 + 水道', '#6FC3D8'), (50, 150, '星图', CYAN), (0, 50, '叶子', GREEN)]
for lo, hi, lab, c in bands:
    axa.axhspan(lo, hi, color=c, alpha=0.07, lw=0)
    axa.text(XR + 0.12, (lo + hi) / 2, lab, fontproperties=fmd, fontsize=10.5, color=c, va='center', ha='left', clip_on=False)
for yb in (360, 250, 150, 50): axa.axhline(yb, color='#4A4A80', lw=0.8, ls=(0, (1, 2.5)))
axa.text(XR + 0.12, 600, '画面里看到的', fontproperties=fr, fontsize=9.5, color=DIM, va='center', ha='left', clip_on=False)
axa.plot(t, ch, color=TXT, lw=2.4, label='镜头')
axa.plot(t, bh, color=AMBER, lw=1.8, ls=(0, (5, 3)), label='翠鸟')
axa.scatter([TL], [0], s=60, color=GOLD, zorder=6, clip_on=False)
for x, dx, dy, ha, va in ((T0, 0.1, -58, 'left', 'top'), (T1, 0.08, 14, 'left', 'bottom'), (T3, 0.08, 14, 'left', 'bottom'),
                          (TB, 0.08, 14, 'left', 'bottom'), (TL, 0.08, 14, 'left', 'bottom'), (TE, -0.08, 14, 'right', 'bottom')):
    y = cam_h(x)
    axa.scatter([x], [y], s=30, color=BG, edgecolor=TXT, lw=1.4, zorder=5)
    axa.text(x + dx, y + dy, '%d m' % round(y), fontproperties=fr, fontsize=9.5, color=TXT if x in (T1, T3) else DIM, ha=ha, va=va)
axa.text(TL - 0.1, 10, '鸟落叶', fontproperties=fr, fontsize=9.5, color=GOLD, ha='right', va='bottom')
axa.text(27.3, 372, '云底 ≈360 m', fontproperties=fr, fontsize=9.5, color=LAV, ha='center', va='bottom')
axa.set_ylim(0, 560); axa.set_yticks([0, 100, 200, 300, 400, 500]); axa.set_yticklabels(['0', '100', '200', '300', '400', '500 m'])
axa.set_ylabel('离水高度', fontproperties=fmd, fontsize=12, color=TXT)

# ---- thumbnails, connectors drop onto their keyframe on the pitch curve
thumbs = [('out/N6a_raw.png', 27.0, 'F6a · 0:27　云中化鸟'), ('out/N6b_raw.png', T1, 'F6b · 0:30　出云 1/9'),
          ('out/N6c_raw.png', T3, 'F6c · 0:33　3/4 交棒'), ('out/F7raw_full.png', TE, 'F7 · 0:40　鸟落叶后')]
YB = 0.792
for path, tt, lab in thumbs:
    im = Image.open(path).convert('RGB'); im.thumbnail((304, 171), Image.LANCZOS)
    w_, h_ = im.size; fw, fh = w_ / fig.bbox.width, h_ / fig.bbox.height
    xd, _ = axp.transData.transform((tt, 0)); xf = fig.transFigure.inverted().transform((xd, 0))[0]
    xf = min(xf, 0.985 - fw / 2)
    ax = fig.add_axes([xf - fw / 2, YB, fw, fh]); ax.imshow(np.asarray(im)); ax.set_xticks([]); ax.set_yticks([])
    for s_ in ax.spines.values(): s_.set_color('#5A5A90'); s_.set_linewidth(1.2)
    fig.text(xf, YB + fh + 0.006, lab, fontproperties=fmd, fontsize=11.5, color=TXT, ha='center')
    xd, yd = axp.transData.transform((tt, pitch_at(tt)))
    xk, yk = fig.transFigure.inverted().transform((xd, yd))
    fig.add_artist(matplotlib.lines.Line2D([xf, xk], [YB, 0.775], color='#6A6AA0', lw=0.9, ls=(0, (3, 3))))
    fig.add_artist(matplotlib.lines.Line2D([xk, xk], [0.716, yk + 0.008], color='#6A6AA0', lw=0.9, ls=(0, (3, 3))))
fig.savefig('out/ch2_F6_curve_new.png', facecolor=BG)
print('saved')
