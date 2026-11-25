# F7 -> F8b (40–58 s): pitch / heading, height, speed, subject share; bands for phase, lens, moon-in-frame, slow-mo; thumbnails
import math, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from PIL import Image, ImageFont
import m8, sketch8 as S
from m8 import cam_pos, cam_rot, bird_pos, vfov, vf2mm, moon_state, subject_share, Cam

FR = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Regular.otf'
FM = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Medium.otf'
FB = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Bold.otf'
for f in (FR, FM, FB): fm.fontManager.addfont(f)
fr = fm.FontProperties(fname=FR); fmd = fm.FontProperties(fname=FM); fb = fm.FontProperties(fname=FB)
plt.rcParams['font.family'] = fr.get_name(); plt.rcParams['axes.unicode_minus'] = False
BG = '#0B0A1C'; PANEL = '#121130'; GRID = '#2A2A55'; TXT = '#E8E6F5'; DIM = '#9C9AC0'
CYAN = '#7FE3FF'; AMBER = '#FFC46B'; GOLD = '#FFD27A'; LAV = '#B9B2F0'; GREEN = '#7CC9A0'; FISH = '#5EC8E8'; MOONC = '#EEF3FF'
CO = '/data/harness-rag-opening/concept/ch2/out/'

# ------------------------------------------------------------------ data (screen time)
t = np.arange(40.0, 58.0 + 1e-9, 1 / 120)
C = cam_pos(t); PHI, PIT = cam_rot(t); B = bird_pos(t); VF = vfov(t); MM = m8.SENSOR_H / 2 / np.tan(np.radians(VF / 2))
cv = np.linalg.norm(np.gradient(C, t, axis=0), axis=1)
bv = np.linalg.norm(np.gradient(B, t, axis=0), axis=1); bv[t < m8.TL] = 0.0
ts = np.arange(40.0, 58.0 + 1e-9, 1 / 30)
sh = np.array([subject_share(x)[0] for x in ts]) * 100
def face_share(x):
    c = Cam(x); q = c.proj(m8.FACE)[0]
    if c.pos[2] > 0 or q[2] <= 0 or not (0 <= q[0] <= c.W and 0 <= q[1] <= c.H) or np.dot(m8.FACE_N, c.pos - m8.FACE) <= 0: return np.nan
    return 2 * m8.FACE_R * c.F / np.linalg.norm(m8.FACE - c.pos) / c.H * 100
fsh = np.array([face_share(x) for x in ts])
tm = np.arange(40.0, 58.0 + 1e-9, 0.02); ms = np.array([moon_state(x) for x in tm])
spans = []; cur, st = ms[0], tm[0]
for x, m in zip(tm, ms):
    if m != cur: spans.append((st, x, int(cur))); cur, st = m, x
spans.append((st, tm[-1], int(cur)))
iat = lambda x: int(round((x - 40.0) * 120))
pr = np.gradient(PIT, t); sw = (t > m8.TL) & (t < 47.3); i_pr = np.argmax(np.abs(pr * sw))   # v7: after the launch (the swing peaks about the same)
_w = (t > m8.TP1) & (t < m8.tA); T_LEVEL = float(t[_w][np.argmax(PIT[_w] >= 0)])                 # pitch crosses level
dg = lambda v: ('−%.0f' % -v) if v < -0.5 else ('+%.0f' % v)
Z_LEAF = float(bird_pos(np.array([m8.TP0]))[0][2]); Z_APEX = float(bird_pos(np.array([m8.tA]))[0][2])

# ------------------------------------------------------------------ figure
fig = plt.figure(figsize=(16, 15), dpi=120, facecolor=BG)
fig.text(0.045, 0.978, 'F7 → F8b · 40–58 s 镜头曲线（弹射 · 入水 · 入殿）', fontproperties=fb, fontsize=21, color=TXT, va='top')
fig.text(0.045, 0.953, '正俯视慢推 → 绕「玄奘」摆下来、边降边抬头 → 镜头后撤到三点一线 → 顶点慢放（一弧掠月）→ 收半翅俯冲、镜头前推、拉广到 10 mm → 入水 → 沉入殿 → 贴茎下移 → 显影 → 读 → 牵丝',
         fontproperties=fr, fontsize=12, color=DIM, va='top')
X0, XW, XL, XR = 0.07, 0.86, 39.8, 58.2
def mkax(y, h):
    ax = fig.add_axes([X0, y, XW, h], facecolor=PANEL)
    for s_ in ax.spines.values(): s_.set_color(GRID)
    ax.tick_params(colors=DIM, labelsize=10.5); ax.set_xlim(XL, XR); return ax
PCOL = {'蔓延（续）': GREEN, '转身': LAV, '压弯\n回弹': AMBER, '上升': GOLD, '顶点慢放 0.2×': MOONC, '收翅': '#8A88B0', '收半翅': '#8A88B0', '俯冲': CYAN,
        '入水': '#58B7CC', '入殿': '#6FA8DC', '下移': '#6FA8DC', '显影': GOLD, '读': AMBER, '牵丝': GOLD}
axph = mkax(0.745, 0.027); axln = mkax(0.714, 0.027); axmo = mkax(0.683, 0.027); axsl = mkax(0.652, 0.027)
for ax in (axph, axln, axmo, axsl): ax.set_ylim(0, 1); ax.set_yticks([]); ax.set_xticks([])
for a, b, lab in m8.PH:
    c = PCOL.get(lab, TXT); lab2 = '顶点慢放\n0.2×' if '慢放' in lab else lab
    axph.axvspan(a, b, 0.08, 0.92, color=c, alpha=0.2, lw=0)
    axph.text((a + b) / 2, 0.5, lab2, fontproperties=fmd, fontsize=10 if '\n' not in lab2 else 7.8, color=c, ha='center', va='center', linespacing=0.95)
axph.text(XL - 0.1, 0.5, '阶段', fontproperties=fmd, fontsize=11, color=TXT, ha='right', va='center')
LN = [(40.0, m8.SM3, '28 mm · vfov 40°（接 F7，不变焦）', CYAN), (m8.SM3, m8.TW, '28→10 拉广', AMBER), (m8.TW, m8.TA8, '10 → 13', '#58B7CC'),
      (m8.TA8, m8.TB8, '13 → 22 mm（慢慢收窄）', '#6FA8DC'), (m8.TB8, 58.0, '22 mm', AMBER)]
for a, b, lab, c in LN:
    axln.axvspan(a, b, 0.1, 0.9, color=c, alpha=0.18, lw=0)
    axln.text((a + b) / 2, 0.5, lab, fontproperties=fr, fontsize=10, color=c, ha='center', va='center')
axln.text(XL - 0.1, 0.5, '焦段', fontproperties=fmd, fontsize=11, color=TXT, ha='right', va='center')
MS = {1: ('倒影', '#AFC4EE', 0.22), 2: ('月亮在画内', MOONC, 0.22), 3: ('斯涅尔窗里的月亮', '#AFC4EE', 0.16)}
for a, b, m in spans:
    if m == 0: continue
    lab, c, al = MS[m]; axmo.axvspan(a, b, 0.1, 0.9, color=c, alpha=al, lw=0)
    axmo.text((a + b) / 2, 0.5, lab if b - a > 1.0 else ('窗里' if m == 3 else lab), fontproperties=fmd, fontsize=9.8, color=c, ha='center', va='center')
axmo.text(42.6, 0.5, '— 看不到月亮（正俯视）', fontproperties=fr, fontsize=9.5, color=DIM, ha='center', va='center')
axmo.text(54.4, 0.5, '— 看不到月亮（贴着泥面读）', fontproperties=fr, fontsize=9.5, color=DIM, ha='center', va='center')
axmo.text(XL - 0.1, 0.5, '月亮', fontproperties=fmd, fontsize=11, color=TXT, ha='right', va='center')
slv = m8.slow(t); axsl.fill_between(t, 0.1, 0.1 + 0.8 * (1 - slv) / (1 - m8.SLO), color=MOONC, alpha=0.25, lw=0)
axsl.text((m8.SM1 + m8.SM2) / 2, 0.5, '0.2×', fontproperties=fmd, fontsize=10, color=MOONC, ha='center', va='center')
axsl.text(m8.SM0 - 0.1, 0.5, '%.2f 起减速' % m8.SM0, fontproperties=fr, fontsize=9, color=DIM, ha='right', va='center')
axsl.text(m8.SM3 + 0.1, 0.5, '%.1f 回到 1×' % m8.SM3, fontproperties=fr, fontsize=9, color=DIM, ha='left', va='center')
axsl.text(XL - 0.1, 0.5, '慢放', fontproperties=fmd, fontsize=11, color=TXT, ha='right', va='center')

axp = mkax(0.452, 0.19); axh = mkax(0.305, 0.138); axv = mkax(0.178, 0.118); axs = mkax(0.05, 0.118)
for ax in (axp, axh, axv, axs):
    ax.grid(True, color=GRID, lw=0.7, alpha=0.8)
    for a, b, lab in m8.PH: ax.axvspan(a, b, color=PCOL.get(lab, TXT), alpha=0.03, lw=0)
    ax.axvspan(m8.SM1, m8.SM2, color=MOONC, alpha=0.045, lw=0)
    ax.axvspan(m8.TCUT, 58.2, color='#0F3442', alpha=0.25, lw=0)
    for x in (m8.TW, m8.TA8, m8.TB8): ax.axvline(x, color=AMBER, lw=0.9, ls=(0, (2, 3)), alpha=0.55)
    ax.axvline(m8.tA, color=MOONC, lw=0.9, ls=(0, (2, 3)), alpha=0.5)
    ax.set_xticks(range(40, 59))
    if ax is not axs: plt.setp(ax.get_xticklabels(), visible=False)
axs.set_xticklabels(['0:%02d' % s for s in range(40, 59)])
axs.set_xlabel('时间（屏幕时间）', fontproperties=fmd, fontsize=12, color=DIM)
def ann(ax, xy, txy, s, c=TXT, ha='left', va='center', fs=10.5, arrow=True, fp=None):
    ax.annotate(s, xy, txy, fontproperties=fp or fr, fontsize=fs, color=c, ha=ha, va=va, linespacing=1.2,
                arrowprops=dict(arrowstyle='-', color=DIM, lw=0.9, ls=(0, (2, 2)), shrinkA=3, shrinkB=4) if arrow else None)
P = lambda x: float(PIT[iat(x)]); H = lambda x: float(PHI[iat(x)])

# ---- pitch + heading
axp.axhline(0, color='#4A4A80', lw=0.9)
axp.plot(t, PHI, color=LAV, lw=1.6, ls=(0, (5, 3)), label='朝向（偏左为负）', zorder=3)
axp.plot(t, PIT, color=TXT, lw=2.6, solid_capstyle='round', label='俯仰', zorder=4)
for x in (43.6, 44.6, m8.TP1, T_LEVEL, m8.SM3, 52.5, 58.0):
    axp.scatter([x], [P(x)], s=40, color=BG, edgecolor=TXT, lw=1.7, zorder=5)
for x in (m8.tA, m8.TW, m8.TA8, m8.TB8): axp.scatter([x], [P(x)], s=60, color=AMBER, zorder=6)
axp.scatter([40.0], [-90], s=60, color=GOLD, zorder=6)
ann(axp, (41.6, -90), (40.4, -66), '正俯视慢推\n（接 F7）')
ann(axp, (43.6, -90), (43.0, -45), '43.6 开始摆\n边降边抬头', ha='right')
ann(axp, (t[i_pr], P(t[i_pr])), (46.4, -52), '≈%.0f°/s 跟出手（第一章收翅甩 127°/s）' % abs(pr[i_pr]))
ann(axp, (m8.TP1, P(m8.TP1)), (44.55, -15), '45.55 压弯 %s°' % dg(P(m8.TP1)), ha='right')
ann(axp, (T_LEVEL, P(T_LEVEL)), (45.2, 17), '%.1f 平视' % T_LEVEL, ha='right')
ann(axp, (m8.tA, P(m8.tA)), (46.9, 33), '顶点 %s°：鸟、月都在画面中心' % dg(P(m8.tA)), ha='left')
ann(axp, (m8.TW, P(m8.TW)), (49.1, -38), 'F8w −12°\n偏左 17°', c=AMBER, ha='center', fp=fmd)
ann(axp, (m8.TA8, P(m8.TA8)), (50.65, 30), 'F8a +9° 抬头\n看斯涅尔窗', c=AMBER, ha='center', fp=fmd)
ann(axp, (52.5, P(52.5)), (52.2, -45), '52.5 显影 −13°', ha='center')
ann(axp, (m8.TB8, P(m8.TB8)), (54.6, -45), 'F8b −16° · 偏左 20°', c=AMBER, ha='left', fp=fmd)
ann(axp, (58.0, P(58.0)), (56.9, 24), '抬头 +36°\n看金丝上升', ha='right')
axp.set_ylim(-100, 45)
yt = [30, 0, -30, -60, -90]
axp.set_yticks(yt); axp.set_yticklabels(['+30°', '0°', '−30°', '−60°', '−90°'])
axp.set_ylabel('俯仰 / 朝向', fontproperties=fmd, fontsize=12.5, color=TXT)
leg = axp.legend(loc='lower right', frameon=False, prop=fr, fontsize=10.5, ncol=2, bbox_to_anchor=(1.0, 0.0))
for tx in leg.get_texts(): tx.set_color(TXT); tx.set_fontproperties(fr)

# ---- height
for y, lab, c, va in ((0, '水面 0', '#58B7CC', 'top'), (m8.LEAF_H, '叶面 1.05', CYAN, 'bottom'), (-m8.DEPTH, '泥面 −4.6', '#C9A98A', 'center')):
    axh.axhline(y, color=c, lw=0.9, ls=(0, (1, 2.5)) if y else '-', alpha=0.8)
    axh.text(XR + 0.08, y, lab, fontproperties=fmd, fontsize=9.5, color=c, va=va, ha='left', clip_on=False)
axh.axhspan(-m8.DEPTH, 0, color='#0F3442', alpha=0.35, lw=0)
air = t <= m8.TENT
axh.plot(t, C[:, 2], color=TXT, lw=2.4, label='镜头')
axh.plot(t[air], B[air, 2], color=GOLD, lw=1.9, ls=(0, (5, 3)), label='鸟')
axh.plot(t[~air], B[~air, 2], color=FISH, lw=1.9, ls=(0, (5, 3)), label='鱼')
for x, lab, txy, ha in ((40.0, '14.1 m', (40.15, 11.2), 'left'), (44.0, '%.1f m' % C[iat(44.0), 2], (44.15, 13.4), 'left'), (m8.tA, 'F8m 1.0 m', (47.0, -1.6), 'center'),
                        (m8.TW, 'F8w 0.1 m', (48.6, -2.4), 'center'), (m8.TA8, 'F8a −3.2', (51.25, -1.4), 'left'), (m8.TB8, 'F8b 离泥 0.56 m', (54.35, -1.4), 'left')):
    y = float(C[iat(x), 2]); axh.scatter([x], [y], s=30, color=BG, edgecolor=TXT, lw=1.4, zorder=5)
    ann(axh, (x, y), txy, lab, c=AMBER if 'F8' in lab else TXT, ha=ha, fs=9.8)
ann(axh, (m8.tA, Z_APEX), (47.85, 7.6), '鸟顶点 %.1f m（叶上 %.1f m）' % (Z_APEX, Z_APEX - Z_LEAF), c=GOLD, fs=9.8)
ann(axh, (m8.TENT, 0.0), (49.75, 3.6), '49.5 入水', c=GOLD, fs=9.8)
axh.set_ylim(-5.6, 15.5); axh.set_yticks([-4, 0, 4, 8, 12]); axh.set_yticklabels(['−4', '0', '4', '8', '12 m'])
axh.set_ylabel('离水高度', fontproperties=fmd, fontsize=12, color=TXT)
leg = axh.legend(loc='upper right', frameon=False, prop=fr, fontsize=10.5, ncol=3)
for tx in leg.get_texts(): tx.set_color(TXT); tx.set_fontproperties(fr)

# ---- speed (screen time)
axv.plot(t, cv, color=TXT, lw=2.3, label='镜头')
axv.plot(t[air & (t >= m8.TL)], bv[air & (t >= m8.TL)], color=GOLD, lw=1.8, ls=(0, (5, 3)), label='鸟')
axv.plot(t[~air], bv[~air], color=FISH, lw=1.8, ls=(0, (5, 3)), label='鱼')
im_ = int(np.argmax(cv)); ann(axv, (t[im_], cv[im_]), (42.4, 10.6), '摆下来最快 %.1f m/s' % cv[im_], ha='center')
ann(axv, (46.0, bv[iat(46.0)]), (44.15, 11.6), '出手 %.1f m/s（仰 %.0f°）' % (math.hypot(m8.VS0, m8.VY0), math.degrees(math.atan2(m8.VY0, m8.VS0))), c=GOLD, ha='center')
ann(axv, (46.9, bv[iat(46.9)]), (45.05, 2.2), '慢放：屏幕上 ≈%.1f m/s\n（故事里 ≈%.0f m/s）' % (bv[iat(47.1)], bv[iat(47.1)] / float(np.atleast_1d(m8.slow(47.1))[0])), c=GOLD, ha='center', fs=9.8)
ib = int(np.argmax(bv * (t < m8.TENT))); ann(axv, (t[ib], bv[ib]), (50.0, 12.2), '入水 %.1f m/s，0.2 s 内被水刹到 ≈%.1f m/s' % (bv[ib], bv[iat(m8.TENT + 0.2)]), c=GOLD, ha='left')
ann(axv, (49.45, cv[iat(49.45)]), (50.2, 8.6), '镜头 49.3–49.5 刹在水面', ha='left', fs=9.8)
_r = (t > m8.TP1) & (t < m8.tA); _f = (t > m8.tA) & (t < m8.TW); i_r = int(np.argmax(cv * _r)); i_f = int(np.argmax(cv * _f))
ann(axv, (t[i_r], cv[i_r]), (47.35, 12.2), '镜头后撤 ≈%.1f m\n47.3 横移着掉头（不停）' % np.linalg.norm(np.diff(C[_r], axis=0), axis=1).sum(), ha='right', fs=9.8)
ann(axv, (t[i_f], cv[i_f]), (48.8, 12.2), '前推 ≈%.1f m\n最快 %.1f m/s' % (np.linalg.norm(np.diff(C[_f], axis=0), axis=1).sum(), cv[i_f]), ha='center', fs=9.8)
ann(axv, (52.0, cv[iat(52.0)]), (52.6, 6.0), '贴茎下移 ≈2.4 m/s', ha='left', fs=9.8)
axv.set_ylim(0, 14); axv.set_yticks([0, 4, 8, 12]); axv.set_yticklabels(['0', '4', '8', '12'])
axv.set_ylabel('速度 m/s\n（屏幕）', fontproperties=fmd, fontsize=12, color=TXT, linespacing=1.1)
leg = axv.legend(loc='upper right', frameon=False, prop=fr, fontsize=10.5, ncol=3)
for tx in leg.get_texts(): tx.set_color(TXT); tx.set_fontproperties(fr)

# ---- share of frame
airs = ts <= m8.TENT
axs.plot(ts[airs], sh[airs], color=GOLD, lw=2.0, label='鸟 / 画宽')
axs.plot(ts[~airs], sh[~airs], color=FISH, lw=2.0, label='鱼 / 画宽')
axs.plot(ts, fsh, color='#F2A65A', lw=2.4, label='断面 / 画高')
ann(axs, (m8.tA, float(np.interp(m8.tA, ts, sh))), (46.4, 25), '顶点 %.1f%%（%.1f m 外）' % (100 * subject_share(m8.tA)[0], subject_share(m8.tA)[1]), c=GOLD, ha='center', fs=9.8)
ann(axs, (m8.TENT - 0.02, float(np.interp(m8.TENT - 0.02, ts, sh))), (47.6, 36), 'F8w 入水 ≈%.0f%%\n（和概念图一致）' % (100 * subject_share(m8.TENT)[0]), c=GOLD, ha='center', fs=9.8)
ann(axs, (m8.TA8, float(np.interp(m8.TA8, ts, fsh))), (50.4, 30), 'F8a 断面 5%', c='#F2A65A', ha='center', fs=9.8)
ann(axs, (m8.TB8, float(np.interp(m8.TB8, ts, fsh))), (55.2, 44), 'F8b 断面 39%（斜 38°）', c='#F2A65A', ha='left', fs=9.8)
ann(axs, (52.5, float(np.interp(52.5, ts, sh))), (52.0, 34), '显影 鱼 23%', c=FISH, ha='right', fs=9.8)
axs.set_ylim(0, 48); axs.set_yticks([0, 10, 20, 30, 40]); axs.set_yticklabels(['0', '10%', '20%', '30%', '40%'])
axs.set_ylabel('占画面', fontproperties=fmd, fontsize=12, color=TXT)
leg = axs.legend(loc='upper left', frameon=False, prop=fr, fontsize=10.5, ncol=3)
for tx in leg.get_texts(): tx.set_color(TXT); tx.set_fontproperties(fr)

# ---- thumbnails, evenly spaced; connectors drop onto the pitch curve
import svgjpg   # F8m / F8w v11 进仓库的是 SVG 包 JPEG 版，读回 PIL
fT = ImageFont.truetype(FM, 34); fS = ImageFont.truetype(FR, 26)
def sk(x): return S.render(x, 960, 540, label='模型示意 · 待出', font=fT, small=fS)
TH = [(Image.open(CO + 'ch2_F7_bend_clean.jpg'), 40.0, 'F7 · 0:40　蔓延', GOLD), (svgjpg.read(CO + 'ch2_F8m_clean.svg'), m8.tA, 'F8m · 0:47.3　顶点：一弧掠月', AMBER),
      (svgjpg.read(CO + 'ch2_F8w_v13_clean.svg'), m8.TW, 'F8w · 0:49.5　入水', AMBER), (Image.open(CO + 'ch2_F8a_v9_clean.jpg'), m8.TA8, 'F8a · 0:51　入殿', AMBER),
      (Image.open(CO + 'ch2_F8r_clean.jpg'), 52.9, 'F8r · 0:52.9　显影', AMBER), (Image.open(CO + 'ch2_F8b_v10_clean.jpg'), m8.TB8, 'F8b · 0:54　读', AMBER)]
YB, n = 0.80, len(TH); TW_ = 0.142; gapx = (0.985 - 0.045 - n * TW_) / (n - 1)
for k, (im, tt_, lab, c) in enumerate(TH):
    im = im.convert('RGB'); im.thumbnail((640, 360), Image.LANCZOS)
    fh = TW_ * 16 / 15 * 9 / 16; xf = 0.045 + k * (TW_ + gapx)
    ax = fig.add_axes([xf, YB, TW_, fh]); ax.imshow(np.asarray(im)); ax.set_xticks([]); ax.set_yticks([])
    for s_ in ax.spines.values(): s_.set_color('#5A5A90' if c == TXT else c); s_.set_linewidth(1.2)
    fig.text(xf + TW_ / 2, YB + fh + 0.005, lab, fontproperties=fmd, fontsize=11.5, color=c, ha='center')
    xd, yd = axp.transData.transform((tt_, P(tt_))); xk, yk = fig.transFigure.inverted().transform((xd, yd))
    fig.add_artist(matplotlib.lines.Line2D([xf + TW_ / 2, xk], [YB, 0.775], color='#6A6AA0', lw=0.9, ls=(0, (3, 3))))
    fig.add_artist(matplotlib.lines.Line2D([xk, xk], [0.643, yk + 0.008], color='#6A6AA0', lw=0.9, ls=(0, (3, 3))))
fig.savefig('out/ch2_F8_curve.png', facecolor=BG)
import svgjpg   # 进仓库的是 SVG 包 JPEG 版（GitHub 连接推不了二进制）
print('svg', svgjpg.write('out/ch2_F8_curve.png', CO + 'ch2_F8_curve.svg', note='ch2_F8_curve.png 转 JPEG，包成 SVG 是为了能走纯文本推送') // 1024, 'KB jpeg')
print('saved', 'moon spans', [(round(a, 2), round(b, 2), m) for a, b, m in spans])
