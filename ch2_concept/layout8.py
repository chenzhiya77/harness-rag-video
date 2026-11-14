"""layout8 - 40–58 s 机位布局：侧立面（s–y）+ 平面（s–l）+ 构图条，全部从 m8 运动模型算出（月亮 15°，方案 1；v7 一弧掠月）"""
import math, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import Polygon, Circle, FancyArrowPatch
from PIL import Image, ImageFont
import m8, sketch8 as S
from m8 import cam_pos, cam_rot, bird_pos, vfov, vf2mm, moon_state

FR = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Regular.otf'
FM = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Medium.otf'
FB = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Bold.otf'
for f in (FR, FM, FB): fm.fontManager.addfont(f)
fr = fm.FontProperties(fname=FR); fmd = fm.FontProperties(fname=FM); fb = fm.FontProperties(fname=FB)
plt.rcParams['font.family'] = fr.get_name(); plt.rcParams['axes.unicode_minus'] = False
BG = '#0B0A1C'; PANEL = '#121130'; GRID = '#2A2A55'; TXT = '#E8E6F5'; DIM = '#9C9AC0'
CYAN = '#7FE3FF'; AMBER = '#FFC46B'; GOLD = '#FFD27A'; LAV = '#B9B2F0'; GREEN = '#7CC9A0'; MOONC = '#EEF3FF'; ROSE = '#F29BB0'

W_, H_ = 20.0, 16.0
fig = plt.figure(figsize=(W_, H_), dpi=120, facecolor=BG)
fig.text(0.035, 0.988, 'F7 → F8b · 40–58 s 机位布局（侧立面 · 平面 · 构图条）', fontproperties=fb, fontsize=21, color=TXT, va='top')
fig.text(0.035, 0.963, '月亮 15°（方案 1）· v7 一弧掠月 · 全部由运动模型算出 · 单位 m · 原点 =「玄奘」立叶茎下的水面，s 轴指向月亮（方位 26°），l 向右，y 向上',
         fontproperties=fr, fontsize=12.5, color=DIM, va='top')

def style(ax):
    ax.set_facecolor(PANEL)
    for s_ in ax.spines.values(): s_.set_color(GRID)
    ax.tick_params(colors=DIM, labelsize=10)
    ax.grid(True, color=GRID, lw=0.6, alpha=0.7)

tt = np.arange(40.0, 58.0 + 1e-9, 1 / 120)
C = cam_pos(tt); PHI, PIT = cam_rot(tt); B = bird_pos(tt); VF = vfov(tt)
def at(t): i = int(round((t - 40.0) * 120)); return C[i], PHI[i], PIT[i], VF[i], B[i]

# ================================================================== side elevation (s–y)
S0, S1, Y0, Y1 = -17.6, 7.6, -5.35, 14.9
ax = fig.add_axes([0.035, 0.345, 0.49, 0.565]); style(ax); ax.set_anchor('NW')
ax.set_xlim(S0, S1); ax.set_ylim(Y0, Y1); ax.set_aspect('equal', adjustable='box')
ax.set_title('侧立面（沿 l 轴投影；楔形 = 镜头俯仰 ± 半个竖直视角）', fontproperties=fmd, fontsize=13, color=TXT, loc='left', pad=8)
ax.axhspan(-m8.DEPTH, 0, color='#0F3442', alpha=0.85, lw=0, zorder=0)
ax.axhspan(Y0, -m8.DEPTH, color='#3B3129', alpha=0.95, lw=0, zorder=0)
ax.axhline(0, color='#58B7CC', lw=1.4, zorder=1)
ax.text(S0 + 0.15, -0.12, '水面 0', fontproperties=fr, fontsize=10, color='#58B7CC', va='top')
ax.text(S0 + 0.15, -m8.DEPTH - 0.12, '泥面 −4.6（= previz v5 潭心）', fontproperties=fr, fontsize=9.5, color='#C9A98A', va='top')
for s_, l_, r_ in zip(S.LS, S.LL, S.LR):
    if abs(l_) < 1.6 and S0 < s_ < S1 and abs(s_) + abs(l_) > 0.3:
        ax.plot([s_ - r_, s_ + r_], [0.03, 0.03], color='#3F7F5E', lw=3.2, solid_capstyle='butt', zorder=2)
PA, A = m8.P_A, m8.A
tl = lambda s, el: PA[2] + (s - PA[0]) * math.tan(math.radians(el))
ax.plot([PA[0], S1], [PA[2], tl(S1, m8.EL_M)], color=MOONC, lw=1.1, ls=(0, (6, 4)), alpha=0.75, zorder=3)
ax.plot([PA[0], S1], [PA[2], tl(S1, 10.5)], color='#8A86B0', lw=1.0, ls=(0, (2, 3)), alpha=0.9, zorder=3)
ax.text(S1 - 0.15, tl(S1, m8.EL_M) + 0.15, '→ 月亮 15°', fontproperties=fmd, fontsize=10.5, color=MOONC, ha='right', va='bottom')
ax.text(-7.4, tl(-7.4, m8.EL_M) + 0.2, '47.3 镜头 — 鸟 — 月 三点一线', fontproperties=fr, fontsize=9.5, color=MOONC, rotation=15, rotation_mode='anchor', alpha=0.9)
ax.text(S1 - 0.15, tl(S1, 10.5) - 0.18, '→ 鸣沙山脊 ≈10.5°\n（≈80 m 外，高约 20 m）', fontproperties=fr, fontsize=9.5, color='#A8A4CC', ha='right', va='top')
def leaf_shape(t, **kw):
    ls_, ly_ = m8.leaf_top(np.array([t])); ls_, ly_ = float(ls_[0]) * m8.JD[0], float(ly_[0])   # v7: bend along JD, seen in s
    tilt = 0.35 * (m8.LEAF_H - ly_) / 0.62 + 0.12
    ss = np.linspace(-1.03, 1.03, 2); ax.plot(ls_ + ss, ly_ + ss * tilt, **kw)
    sb = m8.STEM_BASE; u = np.linspace(0, 1, 30)
    ax.plot(sb[0] + (ls_ - sb[0]) * u ** 2.2, sb[2] + (ly_ - sb[2]) * u, lw=kw.get('lw', 2) * 0.55, color=kw['color'],
            alpha=kw.get('alpha', 1), ls=kw.get('ls', '-'), zorder=kw.get('zorder', 4))
leaf_shape(45.55, color='#4FA3B8', lw=2.6, alpha=0.75, ls=(0, (3, 2)), zorder=4)
leaf_shape(44.0, color=CYAN, lw=3.4, zorder=5)
ax.annotate('「玄奘」立叶 1.05 m\n（previz v5 已立起来）', (0.75, 1.25), (3.4, 2.3), fontproperties=fmd, fontsize=10, color=CYAN,
            arrowprops=dict(arrowstyle='-', color=CYAN, lw=0.8, alpha=0.7), va='center')
_ls, _ly = (float(v[0]) for v in m8.leaf_top(np.array([45.55]))); _ds = _ls * m8.JD[0]; _tl = 0.35 * (m8.LEAF_H - _ly) / 0.62 + 0.12
ax.annotate('虚线 = 45.55 压弯：叶面压到 %.2f m，\n朝起跳反方向倒 %.2f m；45.7 回弹出手' % (_ly, -_ls), (_ds + 0.8, _ly + 0.8 * _tl), (1.55, 0.6), fontproperties=fr, fontsize=9.2,
            color='#8FD3E4', arrowprops=dict(arrowstyle='-', color='#8FD3E4', lw=0.8, alpha=0.7), va='bottom')
ax_ = -m8.FACE_N; F_ = m8.FACE; R_ = m8.FACE_R
r0, r1 = F_, F_ + ax_ * 2.6
ax.add_patch(Polygon([[r0[0], r0[2] - R_], [r1[0], r1[2] - R_], [r1[0], r1[2] + R_], [r0[0], r0[2] + R_]], closed=True, fc='#8C7660', ec='#B49A78', lw=0.8, zorder=4))
ax.plot([F_[0], F_[0]], [F_[2] - R_, F_[2] + R_], color=GOLD, lw=3.0, zorder=5)
ax.annotate('「玄奘」那节藕，断面朝镜头', (0.2, F_[2] - 0.1), (1.6, -5.0), fontproperties=fmd, fontsize=10, color=GOLD,
            arrowprops=dict(arrowstyle='-', color=GOLD, lw=0.8, alpha=0.7), va='center')
L = np.array([-math.cos(math.radians(m8.EW)), -math.sin(math.radians(m8.EW))])
end = np.array([F_[0] + 0.6, -m8.DEPTH + 0.3]); top = end - L * (end[1] / L[1])
ax.add_patch(Polygon([[top[0] - 0.35, 0], [top[0] + 0.35, 0], [end[0] + 0.35, end[1]], [end[0] - 0.35, end[1]]], closed=True,
                     fc=(0.66, 0.76, 0.94, 0.13), ec='none', zorder=2))
ax.text(4.6, -1.25, '月光柱 36.4°\n（指路光）\n落在那节藕上', fontproperties=fr, fontsize=9.5, color='#AFC4EE', ha='left', va='top')
UA = m8.UW_A; hw = math.tan(math.radians(m8.SNELL)) * (-UA[2])
ax.add_patch(Polygon([[UA[0], UA[2]], [UA[0] - hw, 0], [UA[0] + hw, 0]], closed=True, fc=(0.5, 0.6, 0.9, 0.06), ec=(0.6, 0.7, 1.0, 0.45), lw=0.9, ls=(0, (3, 3)), zorder=2))
ax.text(UA[0] - hw + 0.25, -0.2, '斯涅尔窗\n±56.4°', fontproperties=fr, fontsize=9.2, color='#AFC4EE', ha='left', va='top')
mu = (-UA[2]) / math.tan(math.radians(m8.EW))
ax.plot([UA[0], UA[0] + mu], [UA[2], 0], color=MOONC, lw=0.9, ls=(0, (5, 3)), alpha=0.7, zorder=3)
ax.text(UA[0] + mu * 0.70 + 0.1, UA[2] * 0.30 - 0.05, '水下看月 36.4°', fontproperties=fr, fontsize=9, color=MOONC, alpha=0.85, rotation=36.4,
        rotation_mode='anchor', ha='right', va='bottom')
# bird + fish
air = (tt >= m8.TL) & (tt <= m8.TENT); uw = tt >= m8.TENT
ax.plot(B[air, 0], B[air, 2], color=GOLD, lw=2.0, zorder=6)
ax.plot(B[uw, 0], B[uw, 2], color='#5EC8E8', lw=1.8, ls=(0, (4, 2)), zorder=6)
tk = np.arange(45.7, 49.45 + 1e-9, 0.1); Pk = bird_pos(tk)
ax.scatter(Pk[:, 0], Pk[:, 2], s=9, color=GOLD, zorder=7, lw=0)
def mark(p, lab, off, c, ha='left', va='center', fs=10, fp=None, s=46, ec=BG):
    ax.scatter([p[0]], [p[1]], s=s, color=c if ec == BG else BG, edgecolor=ec, lw=1.4, zorder=8)
    ax.annotate(lab, (p[0], p[1]), xytext=off, textcoords='offset points', fontproperties=fp or fmd, fontsize=fs, color=c, ha=ha, va=va, zorder=9,
                linespacing=1.1, arrowprops=dict(arrowstyle='-', color=c, lw=0.6, alpha=0.6, shrinkA=0, shrinkB=3) if abs(off[0]) + abs(off[1]) > 24 else None)
bp = lambda t: bird_pos(np.array([t]))[0][[0, 2]]
mark(bp(m8.TL), '45.7 出手', (-8, 6), GOLD, ha='right', va='bottom')
mark(bp(m8.SM1), '%.2f 进慢放' % m8.SM1, (24, -30), GOLD, va='top')
mark(bp(m8.tA), '47.3 顶点', (0, 36), GOLD, ha='center', va='bottom')
mark(bp(m8.SM3), '%.1f 收半翅 · 俯冲' % m8.SM3, (-36, 18), GOLD, ha='right', va='bottom')
mark(bp(49.0), '49.0', (8, 6), GOLD, va='bottom')
mark(bp(m8.TENT), '49.5 入水', (10, 10), GOLD, va='bottom')
mark(bp(50.2), '50.2 缠成鱼', (10, -2), '#8FDDF2', fp=fr, fs=9.5, s=34)
mark(bp(m8.TA8), '51', (8, 6), '#8FDDF2', fp=fr, fs=9.5, s=34, va='bottom')
mark(bp(52.55), '52.55 扫泥', (6, 16), '#8FDDF2', fp=fr, fs=9.5, s=34, va='bottom')
mark(bp(m8.TB8), '54 停在断面旁', (18, 14), '#8FDDF2', fp=fr, fs=9.5, s=34, va='bottom')
ax.text(bp(m8.tA)[0] + 1.2, 6.55, '金点每 0.1 s 一个：\n慢放里挤在一起', fontproperties=fr, fontsize=9, color='#E9C987', ha='left', va='bottom')
# camera
ax.plot(C[:, 0], C[:, 2], color=TXT, lw=2.0, zorder=6, solid_capstyle='round')
tk = np.arange(40.0, 58.0 + 1e-9, 0.25); Ck = cam_pos(tk)
ax.scatter(Ck[:, 0], Ck[:, 2], s=8, color=TXT, zorder=7, lw=0)
def wedge(t_, Lw, lab, off, ha='left', va='center', c=TXT, fs=10):
    p, ph, pt, vf, _ = at(t_)
    a0, a1 = math.radians(pt - vf / 2), math.radians(pt + vf / 2)
    q0 = [p[0] + Lw * math.cos(a0), p[2] + Lw * math.sin(a0)]; q1 = [p[0] + Lw * math.cos(a1), p[2] + Lw * math.sin(a1)]
    ec = (1.0, 0.77, 0.42, 0.75) if c == AMBER else (0.91, 0.9, 0.96, 0.55)
    ax.add_patch(Polygon([[p[0], p[2]], q0, q1], closed=True, fc=(0.91, 0.9, 0.96, 0.09), ec=ec, lw=0.8, zorder=5))
    ax.plot([p[0], p[0] + Lw * 1.08 * math.cos(math.radians(pt))], [p[2], p[2] + Lw * 1.08 * math.sin(math.radians(pt))], color=c, lw=1.0, alpha=0.8, zorder=5)
    mark((p[0], p[2]), lab, off, c, ha=ha, va=va, fs=fs, s=50, ec=c)
wedge(40.0, 2.3, 'F7 40.0', (10, 2), ha='left', c=AMBER)
wedge(44.6, 2.0, '44.6', (-10, 2), ha='right')
wedge(45.55, 2.0, '45.55 压弯', (-10, 2), ha='right')
wedge(m8.tA, 2.4, 'F8m 47.3', (0, -12), ha='center', va='top', c=AMBER)
wedge(m8.TW, 1.7, 'F8w 49.5', (-30, 30), ha='right', va='bottom', c=AMBER)
wedge(m8.TA8, 1.4, 'F8a 51', (-10, -10), ha='right', va='top', c=AMBER)
wedge(52.9, 1.1, 'F8r 52.9', (-6, -22), ha='center', va='top', c=AMBER)
wedge(m8.TB8, 1.2, 'F8b 54', (-4, -34), ha='center', va='top', c=AMBER)
wedge(58.0, 1.4, '58', (-14, 8), ha='right', va='bottom')
_rt = (tt > m8.TP1) & (tt < m8.tA); _pu = (tt > m8.tA) & (tt < m8.TW); _len = lambda w: float(np.linalg.norm(np.diff(C[w], axis=0), axis=1).sum())
ax.annotate('45.55–47.3 后撤 ≈%.1f m，退到三点一线上：\n离叶 %.1f m、离水 %.1f m，47.3 横移着掉头（不停）' % (_len(_rt), math.hypot(*at(m8.tA)[0][:2]), at(m8.tA)[0][2]),
            tuple(at(46.35)[0][[0, 2]]), (S0 + 0.25, 7.0), fontproperties=fr, fontsize=10, color=TXT, arrowprops=dict(arrowstyle='-', color=DIM, lw=0.9, ls=(0, (2, 2))), va='center')
ax.annotate('43.6–45.55 绕「玄奘」摆下来：半径 ≈10 m，\n边降边抬头，最快 9.1 m/s（44.75）', tuple(at(44.9)[0][[0, 2]]), (S0 + 0.25, 12.6), fontproperties=fr, fontsize=10, color=TXT,
            arrowprops=dict(arrowstyle='-', color=DIM, lw=0.9, ls=(0, (2, 2))), va='center')
ax.annotate('40–44 正俯视慢推\n14.1 → 11.7 m', (0.0, 13.0), (1.2, 13.6), fontproperties=fr, fontsize=10, color=TXT,
            arrowprops=dict(arrowstyle='-', color=DIM, lw=0.9, ls=(0, (2, 2))), va='center')
ax.annotate('47.3–49.5 前推 ≈%.1f m 接 F8w，\n%.1f 起 28 → 10 mm 拉广' % (_len(_pu), m8.SM3), tuple(at(48.4)[0][[0, 2]]), (S0 + 0.25, -1.05), fontproperties=fr, fontsize=10, color=TXT,
            arrowprops=dict(arrowstyle='-', color=DIM, lw=0.9, ls=(0, (2, 2))), va='center')
ax.annotate('49.85 过水面（藏刀③）\n50–51 沉进殿堂', (-6.62, -1.6), (S0 + 0.25, -2.55), fontproperties=fr, fontsize=10, color=TXT,
            arrowprops=dict(arrowstyle='-', color=DIM, lw=0.9, ls=(0, (2, 2))), va='center')
ax.annotate('51.5–52.5 贴茎下移\n53.3–56 读 · 56–58 抬头', (-4.9, -3.85), (S0 + 0.25, -3.75), fontproperties=fr, fontsize=10, color=TXT,
            arrowprops=dict(arrowstyle='-', color=DIM, lw=0.9, ls=(0, (2, 2))), va='center')
# legend
lx, ly = 2.2, 11.6
ax.plot([lx, lx + 0.9], [ly, ly], color=TXT, lw=2); ax.scatter([lx + 0.45], [ly], s=8, color=TXT)
ax.text(lx + 1.1, ly, '镜头（白点每 0.25 s）', fontproperties=fr, fontsize=9.5, color=TXT, va='center')
ax.plot([lx, lx + 0.9], [ly - 0.65, ly - 0.65], color=GOLD, lw=2); ax.text(lx + 1.1, ly - 0.65, '鸟（金点每 0.1 s）', fontproperties=fr, fontsize=9.5, color=GOLD, va='center')
ax.plot([lx, lx + 0.9], [ly - 1.3, ly - 1.3], color='#5EC8E8', lw=1.8, ls=(0, (4, 2))); ax.text(lx + 1.1, ly - 1.3, '鱼', fontproperties=fr, fontsize=9.5, color='#8FDDF2', va='center')
ax.add_patch(Polygon([[lx, ly - 1.95], [lx + 0.9, ly - 1.7], [lx + 0.9, ly - 2.2]], closed=True, fc=(0.91, 0.9, 0.96, 0.09), ec=(1.0, 0.77, 0.42, 0.75), lw=0.8))
ax.text(lx + 1.1, ly - 1.95, '镜头视角（橙 = 已有概念图）', fontproperties=fr, fontsize=9.5, color=TXT, va='center')
ax.set_xlabel('s（m，朝月亮）', fontproperties=fmd, fontsize=11, color=DIM, labelpad=2); ax.set_ylabel('y（m）', fontproperties=fmd, fontsize=11, color=DIM)
ax.set_xticks(range(-16, 8, 2)); ax.set_yticks(range(-4, 15, 2))
ax.apply_aspect(); _p = ax.get_position(); _d = math.hypot(*(m8.A - m8.P_A)[:2])
fig.text(_p.x0, _p.y0 - 0.034, '为什么 47.3 镜头要退这么远：月亮在无穷远，三点一线只要求镜头落在鸟顶点的月光反方向上（仰 15°），跟鸟往哪飞无关。\n'
         '鸟顶点离水 %.0f m、镜头离水 %.0f m → 镜头在顶点后 %.1f m（离叶 %.1f m）；代价是 47.3–49.5 再前推 ≈%.1f m 接回 F8w。'
         % (m8.A[2], m8.P_A[2], _d, math.hypot(*m8.P_A[:2]), _len(_pu)), fontproperties=fr, fontsize=11, color=DIM, va='top', linespacing=1.5)

# ================================================================== plan (s–l), l down = right of the s axis
L0, L1 = -4.8, 2.6
ap = fig.add_axes([0.545, 0.735, 0.44, 0.175]); style(ap); ap.set_anchor('NW')
ap.set_xlim(S0, S1); ap.set_ylim(L1, L0); ap.set_aspect('equal', adjustable='box')
ap.set_title('平面（俯视，向下 = 镜头右手边；鸟的一弧在同一竖直面里：叶 → 入水点 %.1f m）' % math.hypot(*m8.E[:2]), fontproperties=fmd, fontsize=13, color=TXT, loc='left', pad=8)
for s_, l_, r_, e_ in zip(S.LS, S.LL, S.LR, S.LENT):
    if S0 - 2 < s_ < S1 + 2 and L0 - 2 < l_ < L1 + 2:
        ap.add_patch(Circle((s_, l_), r_, fc='#1E4636' if not e_ else '#2A5A44', ec='#4E8C6C', lw=0.5, alpha=0.45, zorder=1))
ap.add_patch(Circle((0, 0), 1.03, fc='#24604E', ec=CYAN, lw=1.8, zorder=2))
ap.text(0.0, 1.25, '「玄奘」', fontproperties=fmd, fontsize=10, color=CYAN, ha='center', va='top', zorder=9)
ap.plot([r0[0], r1[0]], [r0[1], r1[1]], color='#B49A78', lw=4.5, alpha=0.9, zorder=3, solid_capstyle='butt')
fn = np.array([-ax_[1], ax_[0]]) * R_
ap.plot([F_[0] - fn[0], F_[0] + fn[0]], [F_[1] - fn[1], F_[1] + fn[1]], color=GOLD, lw=3, zorder=4)
ap.text(F_[0] + 0.1, F_[1] + 0.42, '断面', fontproperties=fmd, fontsize=9.5, color=GOLD, ha='center', va='top', zorder=9)
ap.plot(B[air, 0], B[air, 1], color=GOLD, lw=2.0, zorder=6); ap.plot(B[uw, 0], B[uw, 1], color='#5EC8E8', lw=1.6, ls=(0, (4, 2)), zorder=6)
ap.plot(C[:, 0], C[:, 1], color=TXT, lw=2.0, zorder=6)
for t_, lab, c_, Lw, off, ha in ((m8.tA, 'F8m', AMBER, 4.0, (0, 12), 'center'), (m8.TW, 'F8w', AMBER, 2.4, (-10, -8), 'right'),
                                 (m8.TA8, 'F8a', AMBER, 2.2, (-8, 10), 'right'), (52.9, 'F8r', AMBER, 1.8, (-8, -12), 'right'),
                                 (m8.TB8, 'F8b', AMBER, 2.0, (0, 12), 'center')):
    p, ph, pt, vf, _ = at(t_); hf = 2 * math.degrees(math.atan(16 / 9 * math.tan(math.radians(vf / 2))))
    a0, a1 = math.radians(ph - hf / 2), math.radians(ph + hf / 2)
    ap.add_patch(Polygon([[p[0], p[1]], [p[0] + Lw * math.cos(a0), p[1] + Lw * math.sin(a0)], [p[0] + Lw * math.cos(a1), p[1] + Lw * math.sin(a1)]],
                         closed=True, fc=(1.0, 0.77, 0.42, 0.10) if c_ == AMBER else (0.91, 0.9, 0.96, 0.08),
                         ec=(1.0, 0.77, 0.42, 0.8) if c_ == AMBER else (0.91, 0.9, 0.96, 0.6), lw=0.9, zorder=5))
    ap.scatter([p[0]], [p[1]], s=40, color=BG, edgecolor=c_, lw=1.5, zorder=8)
    ap.annotate(lab, (p[0], p[1]), xytext=off, textcoords='offset points', fontproperties=fmd, fontsize=9.5, color=c_, ha=ha, va='center', zorder=9)
pE = m8.E; ap.scatter([pE[0]], [pE[1]], s=40, color=GOLD, edgecolor=BG, zorder=8)
ap.annotate('入水点', (pE[0], pE[1]), xytext=(8, -6), textcoords='offset points', fontproperties=fr, fontsize=9.5, color=GOLD, va='bottom')
ap.scatter([A[0]], [A[1]], s=40, color=GOLD, edgecolor=BG, zorder=8)
ap.annotate('顶点（离水 5 m）', (A[0], A[1]), xytext=(8, 0), textcoords='offset points', fontproperties=fr, fontsize=9.5, color=GOLD, ha='left', va='center')
ap.annotate('', (S1 - 0.1, L0 + 0.55), (S1 - 2.0, L0 + 0.55), arrowprops=dict(arrowstyle='->', color=MOONC, lw=1.4))
ap.text(S1 - 2.1, L0 + 0.55, '月亮 方位 26°', fontproperties=fmd, fontsize=10, color=MOONC, ha='right', va='center')
ap.annotate('', (S1 - 0.1, L0 + 1.35), (S1 - 2.0, L0 + 1.35 + 1.9 * math.tan(math.radians(7))), arrowprops=dict(arrowstyle='->', color='#FFB04D', lw=1.2))
ap.text(S1 - 2.1, L0 + 1.55, '篝火 ≈80 m（偏左 7°）', fontproperties=fr, fontsize=9.5, color='#FFB04D', ha='right', va='center')
na = math.radians(-26); nx, ny = S0 + 0.8, L1 - 0.6
ap.annotate('', (nx + 0.9 * math.cos(na), ny + 0.9 * math.sin(na)), (nx, ny), arrowprops=dict(arrowstyle='->', color=DIM, lw=1.1))
ap.text(nx + 1.2 * math.cos(na), ny + 1.2 * math.sin(na), '北', fontproperties=fmd, fontsize=9.5, color=DIM, ha='center', va='center')
ap.set_xlabel('s（m）', fontproperties=fmd, fontsize=11, color=DIM, labelpad=1); ap.set_ylabel('l（m）', fontproperties=fmd, fontsize=11, color=DIM)
ap.set_xticks(range(-16, 8, 2)); ap.set_yticks([-4, -2, 0, 2])

# ================================================================== keyframe table
KT = [(40.0, 'F7 蔓延（续）'), (44.6, '转身 · 摆下'), (45.55, '压弯'), (46.2, '上升 · 平视'), (m8.tA, 'F8m 顶点 · 掠月'), (m8.SM3, '收半翅 → 俯冲'),
      (m8.TW, 'F8w 入水'), (m8.TCUT, '过水面'), (m8.TA8, 'F8a 入殿'), (52.9, 'F8r 显影'), (m8.TB8, 'F8b 读'), (58.0, '牵丝 · 抬头')]
cols = [0.548, 0.592, 0.66, 0.765, 0.83, 0.875]
hdr = ['时间', '段落', '镜头位置 (s, l, y)', '朝向 / 俯仰', '焦段', '主体：距离 · 占画宽']
ty = 0.655
fig.text(0.548, ty + 0.024, '机位关键帧（模型数值）', fontproperties=fmd, fontsize=13, color=TXT, va='bottom')
for x_, h_ in zip(cols, hdr): fig.text(x_, ty, h_, fontproperties=fmd, fontsize=10.5, color=DIM, va='top')
fig.add_artist(matplotlib.lines.Line2D([0.548, 0.985], [ty - 0.019, ty - 0.019], color=GRID, lw=1))
for j, (t_, nm) in enumerate(KT):
    y_ = ty - 0.025 - j * 0.0188; p, ph, pt, vf, b = at(t_); sh, d = m8.subject_share(t_)
    who = '鸟' if t_ <= m8.TENT else '鱼'
    vals = [('%.2f' % t_).rstrip('0') if abs(t_ * 10 - round(t_ * 10)) > 1e-6 else '%.1f' % t_, nm, '(%.1f, %.1f, %+.1f)' % (p[0], p[1], p[2]), '%+.0f° / %+.0f°' % (ph, pt),
            '%.0f mm' % vf2mm(vf), '%s %.1f m · %.0f%%' % (who, d, 100 * sh)]
    for x_, v_ in zip(cols, vals):
        fig.text(x_, y_, v_, fontproperties=fmd if x_ == cols[0] else fr, fontsize=10.5, color=AMBER if nm[:1] == 'F' else TXT, va='top')
ny_ = ty - 0.025 - len(KT) * 0.0188 - 0.006
notes = ['✓ F8w v10：远景改成鸣沙山沙脊 + 篝火（月亮刚升过脊线 ≈3°），和这个机位一致',
         '✓ F8w：入水点移到 3.4 m，鸟 ≈12% 画宽，和概念图一致',
         '✓ F8a → F8b 断面由远及近、从正对转到斜 38°（长宽比 0.93 → 0.79），设计稿已改',
         '✓ F8m：鸟正压月心，月盘 3.9°（预演同）',
         '✓ v7 一弧掠月：起跳、顶点、俯冲在同一竖直面里；三点一线只约束机位（47.3 镜头离叶 %.1f m、离水 %.1f m）' % (math.hypot(*at(m8.tA)[0][:2]), at(m8.tA)[0][2])]
for k_, n_ in enumerate(notes):
    fig.text(0.548, ny_ - k_ * 0.0185, n_, fontproperties=fr, fontsize=10.5, color=GREEN, va='top')

# ================================================================== composition strip (model sketches)
TS = [(40.0, '≈ F7 正俯视慢推'), (44.6, '转身 · 摆下'), (45.55, '压弯'), (46.0, '出手 · 上升'), (m8.SM1, '鸟进月盘 · 慢放'), (m8.tA, '≈ F8m'),
      (m8.SM3, '收半翅'), (48.9, '俯冲 · 拉广'), (m8.TW, '≈ F8w'), (50.4, '沉入殿'), (m8.TA8, '≈ F8a'), (52.9, '≈ F8r 显影'), (m8.TB8, '≈ F8b'), (57.6, '牵丝 · 抬头')]
MS = {0: None, 1: ('月倒影', (175, 196, 238)), 2: ('月亮在画内', (238, 243, 255)), 3: ('窗里的月亮', (175, 196, 238))}
fT = ImageFont.truetype(FM, 38); fS = ImageFont.truetype(FR, 28); fB = ImageFont.truetype(FM, 28)
fig.text(0.035, 0.286, '构图条（模型直出的灰盒示意，不是概念图；左下是镜头参数，右上是月亮状态）', fontproperties=fmd, fontsize=13, color=TXT, va='bottom')
GW = 0.1325; GH = GW * W_ / H_ * 9 / 16; gx0 = 0.035; gap = (0.965 - gx0 - 7 * GW) / 6
from PIL import ImageDraw
for i, (t_, cap) in enumerate(TS):
    im = S.render(t_, 960, 540, label='0:%05.2f' % t_, font=fT, small=fS)
    m = MS[moon_state(t_)]
    if m:
        d_ = ImageDraw.Draw(im, 'RGBA'); w_ = fB.getlength('● ' + m[0])
        d_.rounded_rectangle([960 - w_ - 30, 8, 952, 8 + 28 + 18], 8, fill=(11, 10, 28, 170)); d_.text((960 - w_ - 18, 14), '● ' + m[0], font=fB, fill=m[1] + (255,))
    r, cidx = divmod(i, 7); x0 = gx0 + cidx * (GW + gap); y0 = 0.152 - r * (GH + 0.03)
    a = fig.add_axes([x0, y0, GW, GH]); a.imshow(np.asarray(im)); a.set_xticks([]); a.set_yticks([])
    for s_ in a.spines.values(): s_.set_color('#5A5A90'); s_.set_linewidth(1.0)
    fig.text(x0, y0 + GH + 0.004, cap, fontproperties=fmd, fontsize=11, color=AMBER if '≈ F' in cap else TXT, va='bottom')
fig.savefig('out/ch2_F8_layout.png', facecolor=BG)
import svgjpg   # 进仓库的是 SVG 包 JPEG 版（GitHub 连接推不了二进制）
CO = '/data/harness-rag-opening/concept/ch2/out/'
_im = Image.open('out/ch2_F8_layout.png'); _im = _im.resize((_im.width * 5 // 6, _im.height * 5 // 6), Image.LANCZOS)
print('svg', svgjpg.write(_im, CO + 'ch2_F8_layout.svg', quality=84, note='ch2_F8_layout.png 缩到 5/6 转 JPEG，包成 SVG 是为了能走纯文本推送') // 1024, 'KB jpeg')
print('saved')
