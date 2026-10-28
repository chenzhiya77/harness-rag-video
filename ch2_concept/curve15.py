# F1 -> F5 (6–26 s): pitch, distance to the target cluster, speed, planet share; bands for phase, lens, slow-mo, cloud sea / moon;
# thumbnails of F1–F5.  Motion model: m15.py.  -> out/ch2_F1_curve.png (local) + harness-rag-opening/concept/ch2/out/ch2_F1_curve.svg
# F1_SRC / F2_SRC / F3_SRC=path override the thumbnails (to draw them before re-shot keyframes replace the delivered ones)
import math, os, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from PIL import Image
import m15 as M

FR = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Regular.otf'
FM = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Medium.otf'
FB = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Bold.otf'
for f in (FR, FM, FB): fm.fontManager.addfont(f)
fr = fm.FontProperties(fname=FR); fmd = fm.FontProperties(fname=FM); fb = fm.FontProperties(fname=FB)
plt.rcParams['font.family'] = fr.get_name(); plt.rcParams['axes.unicode_minus'] = False
BG = '#0B0A1C'; PANEL = '#121130'; GRID = '#2A2A55'; TXT = '#E8E6F5'; DIM = '#9C9AC0'
CYAN = '#7FE3FF'; AMBER = '#FFC46B'; GOLD = '#FFD27A'; LAV = '#B9B2F0'; MOONC = '#EEF3FF'; PINK = '#C9A8FF'
CO = '/data/harness-rag-opening/concept/ch2/out/'

# ------------------------------------------------------------------ data (screen time)
t = np.round(np.arange(M.T0, M.TE + 1e-9, 1 / 60), 6)
S = [M.state(x) for x in t]
C = np.array([s['C'] for s in S]); P = np.array([s['P'] for s in S]); F = np.array([s['f'] for s in S]); VF = np.array([s['vf'] for s in S])
PIT = np.degrees(np.arcsin(np.clip(F[:, 1], -1, 1))); MM = M.vf2mm(VF)
cv = np.linalg.norm(np.gradient(C, t, axis=0), axis=1)
pv = np.linalg.norm(np.gradient(P, t, axis=0), axis=1)
hit = t >= M.T_HIT
STAR = np.array([M.meteor(x) for x in t])
dC = np.linalg.norm(C - M.T, axis=1)
dY = np.where(hit, np.linalg.norm(STAR - M.T, axis=1), np.linalg.norm(P - M.T, axis=1))
sv = np.linalg.norm(np.gradient(STAR, t, axis=0), axis=1)
FPX = 540 / np.tan(np.radians(VF / 2))
dP = np.linalg.norm(P - C, axis=1)
sh = np.where((t >= M.T_DOT) & (~hit), 100 * 2 * M.R * np.array([M.planet_scale(x) for x in t]) * FPX / dP / 1920, np.nan)
iat = lambda x: int(round((x - M.T0) * 60))
# the core's centre comes out from behind the planet's limb (screen space)
def _core_gap(x):
    s = M.state(x); Fp = 540 / math.tan(math.radians(s['vf'] / 2))
    pr = lambda X: np.array([(X - s['C']) @ s['r'], (X - s['C']) @ s['u']]) / ((X - s['C']) @ s['f'])
    return Fp * np.linalg.norm(pr(M.CORE) - pr(s['P'])) - Fp * M.R * M.planet_scale(x) / ((s['P'] - s['C']) @ s['f'])
T_CORE = M.T_ECL1                 # the core comes out past the planet's upper-right limb (cont. 5: after the eclipse)
dg = lambda v: ('−%.0f' % -v) if v < -0.5 else ('%.0f' % v)

# ------------------------------------------------------------------ figure
fig = plt.figure(figsize=(16, 15), dpi=120, facecolor=BG)
fig.text(0.045, 0.978, 'F1 → F5 · 6–26 s 镜头曲线（成形 · 追 · 命中 · 坠落）', fontproperties=fb, fontsize=21, color=TXT, va='top')
fig.text(0.045, 0.953, '侧看推近、并肩，问题绕成环 → 绕到身后抬高，星系从左下推进来、蚀 → 一整个俯冲：飞过 1 号臂、掠过支臂、在 0 号臂里到底 → 出旋臂、刹车 → 星球撞上 #02（慢放）→ 读卡 → 坠落 → 白闪入云',
         fontproperties=fr, fontsize=11, color=DIM, va='top')
X0, XW, XL, XR = 0.07, 0.86, 5.8, 26.2
def mkax(y, h):
    ax = fig.add_axes([X0, y, XW, h], facecolor=PANEL)
    for s_ in ax.spines.values(): s_.set_color(GRID)
    ax.tick_params(colors=DIM, labelsize=10.5); ax.set_xlim(XL, XR); return ax
PCOL = {'黑': '#8C88C8', '推近 · 绕成环': LAV, '甩开 · 绕到身后': '#9FB4E8', '蚀': '#D6CCFF', '破开': PINK, '俯冲': CYAN, '一路拉起': '#5FC7E8', '0 号臂里到底': '#6FB8E8', '出旋臂': '#86B8FF', '刹车': AMBER,
        '甩出': GOLD, '命中': '#FFE0A8', '停': '#FFB86B', '变重': '#FF9E7A', '坠落': LAV, '白闪': MOONC}
axph = mkax(0.745, 0.027); axln = mkax(0.714, 0.027); axsl = mkax(0.683, 0.027); axmo = mkax(0.652, 0.027)
for ax in (axph, axln, axsl, axmo): ax.set_ylim(0, 1); ax.set_yticks([]); ax.set_xticks([])
for a, b, lab in M.PH:
    if lab == '停': a = M.T_HOLD0
    c = PCOL.get(lab, TXT)
    axph.axvspan(a, b, 0.08, 0.92, color=c, alpha=0.2, lw=0)
    lab2 = {'刹车': '刹\n车', '甩出': '甩\n出', '变重': '变\n重', '白闪': '白\n闪', '破开': '破\n开', '0 号臂里到底': '0 号臂\n里到底', '甩开 · 绕到身后': '甩开 ·\n绕到身后'}.get(lab, lab)
    axph.text((a + b) / 2, 0.5, lab2, fontproperties=fmd, fontsize=10 if '\n' not in lab2 else 7.8, color=c, ha='center', va='center', linespacing=0.95)
axph.text(XL - 0.1, 0.5, '阶段', fontproperties=fmd, fontsize=11, color=TXT, ha='right', va='center')
LN = [(M.T0, M.T_F1, '52° ≈ 21 mm（F1）', LAV), (M.T_F1, M.T_F2, '52° → %.0f°（俯冲最快时最宽）→ 64°' % VF[t <= M.T_F2].max(), CYAN), (M.T_F2, 18.6, '64° ≈ 16 mm（F2）', CYAN),
      (18.6, M.T_F3, '→ 50°', AMBER), (M.T_F3, M.T_DROP, '50° ≈ 22 mm（F3 / F4）', GOLD), (M.T_DROP, M.TE, '→ 62° ≈ 17 mm（F5）', LAV)]
for a, b, lab, c in LN:
    axln.axvspan(a, b, 0.1, 0.9, color=c, alpha=0.18, lw=0)
    axln.text((a + b) / 2, 0.5, lab, fontproperties=fr, fontsize=9.6 if b - a > 1.2 else 8.8, color=c, ha='center', va='center')
axln.text(XL - 0.1, 0.5, '视角', fontproperties=fmd, fontsize=11, color=TXT, ha='right', va='center')
slv = M.slow(t); axsl.fill_between(t, 0.1, 0.1 + 0.8 * (1 - slv) / (1 - M.SLO), color=MOONC, alpha=0.25, lw=0)
axsl.text(M.SLO1 + 0.12, 0.5, '撞击慢放 0.25×（20.0–20.9 只走 %.2f s）' % (float(M.tau(20.9)) - float(M.tau(20.0))), fontproperties=fmd, fontsize=9.8, color=MOONC, ha='left', va='center')
axsl.axvline(M.T_SIL, 0.1, 0.9, color='#FF7A6B', lw=2.0)
axsl.text(M.T_SIL - 0.1, 0.5, '19.9 静音 6 帧', fontproperties=fr, fontsize=9.5, color='#FF7A6B', ha='right', va='center')
axsl.text(XL - 0.1, 0.5, '慢放', fontproperties=fmd, fontsize=11, color=TXT, ha='right', va='center')
axmo.axvspan(M.T_DROP, M.T_FL0, 0.1, 0.9, color=LAV, alpha=0.18, lw=0)
axmo.text((M.T_DROP + M.T_FL0) / 2, 0.5, '云海、月亮显出来', fontproperties=fmd, fontsize=9.6, color=LAV, ha='center', va='center')
axmo.axvspan(M.T_FL0, M.TE, 0.1, 0.9, color=MOONC, alpha=0.35, lw=0)
axmo.text((M.T_GAL + T_CORE) / 2, 0.5, '星系推进来 · 蚀', fontproperties=fr, fontsize=9.2, color=PINK, ha='center', va='center')
axmo.axvspan(M.T_GAL, T_CORE, 0.1, 0.9, color=PINK, alpha=0.12, lw=0)
axmo.axvline(T_CORE, 0.1, 0.9, color=PINK, lw=1.6)
axmo.text(T_CORE + 0.1, 0.5, '%.2f 亮核从右上轮廓露出来' % T_CORE, fontproperties=fr, fontsize=9.2, color=PINK, ha='left', va='center')
axmo.text(16.6, 0.5, '— 星系里没有云海和月亮', fontproperties=fr, fontsize=9.5, color=DIM, ha='center', va='center')
axmo.text(XL - 0.1, 0.5, '环境', fontproperties=fmd, fontsize=11, color=TXT, ha='right', va='center')

axp = mkax(0.452, 0.19); axd = mkax(0.305, 0.138); axv = mkax(0.178, 0.118); axs = mkax(0.05, 0.118)
for ax in (axp, axd, axv, axs):
    ax.grid(True, color=GRID, lw=0.7, alpha=0.8)
    for a, b, lab in M.PH: ax.axvspan(a, b, color=PCOL.get(lab, TXT), alpha=0.03, lw=0)
    ax.axvspan(M.SLO0, M.SLO1, color=MOONC, alpha=0.045, lw=0)
    for x in (M.T_F1, M.T_F2, M.T_F3, M.T_F4, M.T_F5): ax.axvline(x, color=AMBER, lw=0.9, ls=(0, (2, 3)), alpha=0.55)
    ax.axvline(M.TE, color=MOONC, lw=1.2, alpha=0.6)
    ax.set_xticks(range(6, 27))
    if ax is not axs: plt.setp(ax.get_xticklabels(), visible=False)
axs.set_xticklabels(['0:%02d' % s for s in range(6, 27)])
axs.set_xlabel('时间（屏幕时间）', fontproperties=fmd, fontsize=12, color=DIM)
def ann(ax, xy, txy, s, c=TXT, ha='left', va='center', fs=10.5, fp=None):
    ax.annotate(s, xy, txy, fontproperties=fp or fr, fontsize=fs, color=c, ha=ha, va=va, linespacing=1.2,
                arrowprops=dict(arrowstyle='-', color=DIM, lw=0.9, ls=(0, (2, 2)), shrinkA=3, shrinkB=4))
Pt = lambda x: float(PIT[iat(x)])

# ---- pitch
axp.axhline(0, color='#4A4A80', lw=0.9)
axp.plot(t, PIT, color=TXT, lw=2.6, solid_capstyle='round', label='俯仰', zorder=4)
for x in (M.T_F1, M.T_F2, M.T_F3, M.T_F4, M.T_F5): axp.scatter([x], [Pt(x)], s=60, color=AMBER, zorder=6)
for x in (M.T_NEAR, M.T_HOLD0, M.T_HOLD1, 25.9): axp.scatter([x], [Pt(x)], s=40, color=BG, edgecolor=TXT, lw=1.7, zorder=5)
ann(axp, (7.4, Pt(7.4)), (6.1, 15), '6–%.1f 从星球左后方推近、并肩，略仰（星系在画外）' % M.T_NEAR, ha='left')
ann(axp, (9.6, Pt(9.6)), (6.1, -52), '%.1f–11 绕到星球身后、抬高，镜头低头 %s° → %s°；\n星系从左下推进来，%.2f–%.2f 蚀' % (M.T_NEAR, dg(Pt(M.T_NEAR)), dg(Pt(M.T_F1)), M.T_ECL0, M.T_ECL1), ha='left')
ann(axp, (M.T_F1, Pt(M.T_F1)), (11.5, -60), 'F1 %s°：在星系外 %.0f gu' % (dg(Pt(M.T_F1)), np.linalg.norm(C[iat(M.T_F1)] - M.CORE)), c=AMBER, ha='left', fp=fmd)
ann(axp, (M.T_PULL, Pt(M.T_PULL)), (13.7, -50), '%.1f 最陡 %.0f°，开始一路拉起，镜头跟着抬头' % (M.T_PULL, math.degrees(M.SW_THM)), ha='left')
ann(axp, (M.T_X2, Pt(M.T_X2)), (11.5, 21.5), '飞过 1 号臂（%.1f）、掠过支臂（%.1f），%.1f 在 0 号臂里到底：一路抬头到 %s°' % (M.T_X1, M.T_X2, M.T_LOW, dg(Pt(M.T_LOW))), ha='left')
ann(axp, (M.T_F2, Pt(M.T_F2)), (17.6, 9), 'F2 %s°：在 0 号臂里、抬头' % dg(Pt(M.T_F2)), c=AMBER, ha='center', fp=fmd)
ann(axp, (M.T_F3, Pt(M.T_F3)), (19.4, -31), 'F3 / F4 %s°：刹住时比盘面高 7.2 gu' % dg(Pt(M.T_F3)), c=AMBER, ha='right', fp=fmd)
ann(axp, (M.T_HOLD1, Pt(M.T_HOLD1)), (22.6, 14), '21.6–24 落到和星同高，回到平视 0°（§5）', ha='center')
_w = (t > M.T_DROP) & (t < M.T_F5 + 0.2); _pr = np.gradient(PIT, t); i_pr = int(np.argmax(np.abs(_pr) * _w))
ann(axp, (t[i_pr], Pt(t[i_pr])), (22.4, -40), '星拽着镜头往下摇，最快 %.0f°/s（26–30 s 收翅甩 127°/s）' % abs(_pr[i_pr]), ha='center')
ann(axp, (M.T_F5, Pt(M.T_F5)), (25.3, -58), 'F5 %s°' % dg(Pt(M.T_F5)), c=AMBER, ha='center', fp=fmd)
ann(axp, (25.9, Pt(25.9)), (25.95, -8), '25.9 %s°' % dg(Pt(25.9)), ha='right')
axp.set_ylim(-70, 25); axp.set_yticks([20, 0, -20, -40, -60]); axp.set_yticklabels(['+20°', '0°', '−20°', '−40°', '−60°'])
axp.set_ylabel('俯仰', fontproperties=fmd, fontsize=12.5, color=TXT)

# ---- distance to the target cluster (log)
axd.set_yscale('log')
axd.axhspan(0.4, 13, color=AMBER, alpha=0.06, lw=0)
axd.text(6.1, 9.0, '星团空地（半径 13 gu）', fontproperties=fmd, fontsize=9.5, color=AMBER, va='top')
axd.plot(t, dC, color=TXT, lw=2.4, label='镜头')
pre = (t >= M.T_DOT) & (~hit)
axd.plot(t[pre], dY[pre], color=GOLD, lw=1.9, ls=(0, (5, 3)), label='星球')
axd.plot(t[hit], dY[hit], color='#FF9E7A', lw=1.9, ls=(0, (5, 3)), label='#02（撞上以后）')
for x, lab, txy, ha in ((M.T_F1, 'F1 %.0f gu', (11.3, 330), 'left'), (M.T_F2, 'F2 %.0f gu', (16.8, 110), 'left'), (M.T_F3, 'F3 / F4 %.1f gu', (20.4, 14), 'left')):
    y = float(dC[iat(x)]); axd.scatter([x], [y], s=34, color=AMBER, zorder=5); ann(axd, (x, y), txy, lab % y, c=AMBER, ha=ha, fs=9.8, fp=fmd)
ann(axd, (M.T_GRAZE, float(dY[iat(M.T_GRAZE)])), (18.0, 1.6), '%.2f 问题环擦过 #07' % M.T_GRAZE, c=GOLD, ha='right', fs=9.8)
ann(axd, (M.T_HIT, float(dY[iat(M.T_HIT)])), (20.4, 0.55), '20.0 撞上 #02（离星团中心 1.6 gu）', c=GOLD, ha='left', fs=9.8)
ann(axd, (25.6, float(dY[iat(25.6)])), (24.2, 60), '#02 往盘面下方掉', c='#FF9E7A', ha='center', fs=9.8)
axd.set_ylim(0.4, 600); axd.set_yticks([1, 10, 100]); axd.set_yticklabels(['1', '10', '100 gu'])
axd.set_ylabel('离目标星团', fontproperties=fmd, fontsize=12, color=TXT)
leg = axd.legend(loc='upper right', frameon=False, prop=fr, fontsize=10.5, ncol=3)
for tx in leg.get_texts(): tx.set_color(TXT); tx.set_fontproperties(fr)

# ---- speed
axv.plot(t, cv, color=TXT, lw=2.3, label='镜头')
axv.plot(t[pre & (t >= M.T_FORM)], pv[pre & (t >= M.T_FORM)], color=GOLD, lw=1.8, ls=(0, (5, 3)), label='星球')
dr = t >= M.T_DROP
axv.plot(t[dr], sv[dr], color='#FF9E7A', lw=1.8, ls=(0, (5, 3)), label='#02 下坠')
im_ = int(np.argmax(cv))
for x, lab in ((M.T_X1, '①'), (M.T_X2, '②'), (M.T_X3, '③')):
    axv.scatter([x], [cv[iat(x)]], s=26, color=CYAN, zorder=6)
    axv.text(x + 0.02, cv[iat(x)] - 9, lab, fontproperties=fmd, fontsize=10, color=CYAN, ha='center', va='top')
_yh = lambda i: float(M._yA(M._sh[i]))
axv.text(13.75, 73, '① %.2f 飞过 1 号臂（在它上方 %.0f gu）\n② %.2f 掠过支臂（%.1f gu，还在往下 %.0f°）\n③ %.2f 扎进 0 号臂（%.1f gu，在里面到底）' % (M.T_X1, _yh(M._i1), M.T_X2, _yh(M._i2), M.SW_TH2, M.T_X3, _yh(M._i3)),
         fontproperties=fr, fontsize=9.8, color=CYAN, ha='left', va='top', linespacing=1.25)
ann(axv, (t[im_], cv[im_]), (6.3, 50), '俯冲最快 %.0f gu/s（远处没东西，速度给在这里），\n拉起时一路慢下来' % cv[im_], ha='left', fs=9.8)
_mn = (t > 8.0) & (t < 9.0); i_mn = int(np.argmin(np.where(_mn, cv, 99)))
ann(axv, (t[i_mn], cv[i_mn]), (7.2, 30), '推近 3.9 → 1.2 gu/s，%.1f 并肩后开始绕，最慢 %.1f gu/s' % (M.T_NEAR, cv[i_mn]), ha='left', fs=9.8)
ann(axv, (17.6, cv[iat(17.6)]), (17.1, 36), '出旋臂滑进空地 %.0f → %.0f gu/s' % (cv[iat(M.T_F2)], cv[iat(M.T_BRK0)]), ha='left', fs=9.8)
ann(axv, (M.T_BRK1, cv[iat(M.T_BRK1)]), (20.6, 13), '%.1f–%.1f 速度减半，%.1f 刹住' % (M.T_BRK0, M.T_BRK1, M.T_F3), c=AMBER, ha='left', fs=9.8)
ann(axv, (M.T_HIT - 0.02, pv[iat(M.T_HIT) - 1]), (20.4, 44), '星球甩出去，%.0f gu/s 撞上 #02' % M.V_HIT, c=GOLD, ha='left', fs=9.8)
ann(axv, (M.T_F5, sv[iat(M.T_F5)]), (24.0, 62), '下坠 %.0f gu/s，25.7 扎进云顶' % M.V_FALL, c='#FF9E7A', ha='center', fs=9.8)
axv.set_ylim(0, 75); axv.set_yticks([0, 25, 50, 75])
axv.set_ylabel('速度 gu/s\n（屏幕）', fontproperties=fmd, fontsize=12, color=TXT, linespacing=1.1)
leg = axv.legend(loc='upper left', bbox_to_anchor=(0.0, 1.02), frameon=False, prop=fr, fontsize=10.5, ncol=3)
for tx in leg.get_texts(): tx.set_color(TXT); tx.set_fontproperties(fr)

# ---- planet share of the frame width
axs.plot(t, sh, color=GOLD, lw=2.0, label='星球直径 / 画宽')
for x, txy in ((M.T_F1, (11.4, 26)), (M.T_F2, (16.7, 18)), (M.T_F3, (19.8, 12))):
    y = float(sh[iat(x)]); axs.scatter([x], [y], s=34, color=AMBER, zorder=5)
    rpx = {M.T_F1: 165, M.T_F2: 66, M.T_F3: 24}[x]
    ann(axs, (x, y), txy, '%.1f%%（半径 %d px = 概念图）' % (y, rpx), c=AMBER, ha='left', fs=9.8, fp=fmd)
ann(axs, (M.T_NEAR, float(sh[iat(M.T_NEAR)])), (8.9, 55), '%.1f 并肩：离镜头 %.2f gu，占画宽 %.0f%%（环离画边还有 1/4）' % (M.T_NEAR, float(dP[iat(M.T_NEAR)]), float(sh[iat(M.T_NEAR)])), ha='left', fs=9.8)
axs.text(12.6, 48, '%.2f–%.2f 在 7 gu 外胀成小球（只到并肩时的约 1/4）\n之后越推越近、越长越快——大小由距离决定' % (M.T_DOT, M.T_FORM),
         fontproperties=fr, fontsize=9.8, color=DIM, ha='left', va='top', linespacing=1.3)
axs.text(22.9, 38, '镜头 %.1f 刹住，星球被甩出去：\n离镜头 2.0（F1）→ 3.9（F2）→ 14.5（F3）→ 25 gu（撞上）' % M.T_F3, fontproperties=fr, fontsize=10, color=DIM, ha='center', linespacing=1.3)
axs.set_ylim(0, 60); axs.set_yticks([0, 20, 40]); axs.set_yticklabels(['0', '20%', '40%'])
axs.set_ylabel('占画宽', fontproperties=fmd, fontsize=12, color=TXT)
leg = axs.legend(loc='upper right', frameon=False, prop=fr, fontsize=10.5)
for tx in leg.get_texts(): tx.set_color(TXT); tx.set_fontproperties(fr)

# ---- thumbnails F1–F5; connectors drop onto the pitch curve
f1 = os.environ.get('F1_SRC', CO + 'ch2_F1.jpg')
f2 = os.environ.get('F2_SRC', CO + 'ch2_F2.jpg'); f3 = os.environ.get('F3_SRC', CO + 'ch2_F3.jpg')
TH = [(f1, M.T_F1, 'F1 · 0:11　星系现身'), (f2, M.T_F2, 'F2 · 0:16.5　在 0 号臂里'), (f3, M.T_F3, 'F3 · 0:19.5　刹车'),
      (CO + 'ch2_F4.jpg', M.T_F4, 'F4 · 0:21　命中'), (CO + 'ch2_F5.jpg', M.T_F5, 'F5 · 0:25　坠落')]
YB, n = 0.80, len(TH); TW_ = 0.172; gapx = (0.985 - 0.045 - n * TW_) / (n - 1)
for k, (path, tt_, lab) in enumerate(TH):
    im = Image.open(path).convert('RGB'); im.thumbnail((640, 360), Image.LANCZOS)
    fh = TW_ * 16 / 15 * 9 / 16; xf = 0.045 + k * (TW_ + gapx)
    ax = fig.add_axes([xf, YB, TW_, fh]); ax.imshow(np.asarray(im)); ax.set_xticks([]); ax.set_yticks([])
    for s_ in ax.spines.values(): s_.set_color(AMBER); s_.set_linewidth(1.2)
    fig.text(xf + TW_ / 2, YB + fh + 0.005, lab, fontproperties=fmd, fontsize=11.5, color=AMBER, ha='center')
    xd, yd = axp.transData.transform((tt_, Pt(tt_))); xk, yk = fig.transFigure.inverted().transform((xd, yd))
    fig.add_artist(matplotlib.lines.Line2D([xf + TW_ / 2, xk], [YB, 0.775], color='#6A6AA0', lw=0.9, ls=(0, (3, 3))))
    fig.add_artist(matplotlib.lines.Line2D([xk, xk], [0.643, yk + 0.008], color='#6A6AA0', lw=0.9, ls=(0, (3, 3))))
os.makedirs('out', exist_ok=True)
fig.savefig('out/ch2_F1_curve.png', facecolor=BG)
import svgjpg
print('svg', svgjpg.write('out/ch2_F1_curve.png', CO + 'ch2_F1_curve.svg', note='ch2_F1_curve.png 转 JPEG（6–26 s 镜头曲线，m15.py）') // 1024, 'KB jpeg')
