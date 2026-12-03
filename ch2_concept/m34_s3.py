#!/usr/bin/env python3
"""
第 34 轮：S3 穿旋臂的逆光（新时间 11.0–17.5 s = 旧 11.0–19.5 s；Ch2Final / Ch2Animatic32 的 s3fx 开关，默认关）。镜头是原来的。
用户看了以后不要的（代码、数据和当时的改动都留在 ch2_concept/out25/tune/r32/s3/ 下，不入库）：
  - 第 1 步的贴身镜头「贴着它穿过去」（A）：「有点不自然」（kept_A/）
  - 第 2 步的近处的尘：「与星系中的星混在一起了」——从后面看，尘和星系的星从同一个灭点往外放射，颜色、粗细也差不多（kept_A/）。
    弓形光、尾流在原来的镜头上也不成立：镜头离星球的尾巴只有 8–29°，跟在它后面的东西都是冲着镜头来的——弓形光是罩住星球的
    一团雾，尾流近的成了拉到画面角上的长划痕（12.4 s）、远的成了围着星球的一圈亮点（16.0 s）
  - 第 3 步的共鸣（问题环蓄力打出一圈波、琥珀色的亮路、三颗擦肩星的字）：「不用共鸣，这样效果不好」（kept_res/）
留下的：逆光——原来的镜头一直在星球的右后方（离尾巴 8–29°，2–14 gu），光（前面的星团，Lb）在星球后面（d·L 0.76–0.94），
镜头看到的是它背光的一面，原来的着色是一个平的灰球，只有上边一道偏紫的细亮边。改成边上一圈亮边和一层薄光晕，颜色跟光走（lcol，暖），
脸上的补光压暗（nebula.ts PLANET_FS_RIM）。
按旧时间、和 neb.json 同一格（1/120 s）逐行给权重 rimb（S3 还在时间表里）；Ch2Final 开着 s3fx 时在建星云之前把它换进 neb.json 的行
（src/ch2r32/s3.ts）。表两头的行权重是 0：F1、F3 逐位不变。
neb.json 重导以后（final30_nebula.py export）要重跑这个。
用法（工作目录随意；调参时可以用环境变量 S3_RIM_AMP、S3_RIM_POW……覆盖默认值）：
  python m34_s3.py report     -> 打印各时刻原来的镜头在星球哪一边、多远、光在哪，和逆光的权重
  python m34_s3.py export     -> ../harness-rag-opening/public/ch2final/s3/s3.json
"""
import json, math, os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import m15 as M  # noqa: E402
from core import norm  # noqa: E402

PUB = os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2final', 's3')
SRC = os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2final', 'neb.json')
TM = json.load(open(os.path.join(HERE, '..', 'harness-rag-opening', 'src', 'ch2r32', 'timemap.json'), encoding='utf-8'))
KN = np.asarray(TM['knots'], float)
UP = np.array([0.0, 1.0, 0.0])
R = M.R


def sstep(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0); return t * t * (3 - 2 * t)
def old_of(t): return float(M.pchip(KN[:, 0], KN[:, 1], t)[0])
_G = np.linspace(10.0, 18.5, 85001); _OG = M.pchip(KN[:, 0], KN[:, 1], _G)
def new_of(T): return float(np.interp(T, _OG, _G))
def pframe(h):
    sd = norm(np.cross(h, UP)); return h, sd, np.cross(sd, h)
def to_path(v, h):
    """(azimuth, elevation deg, distance) of v in the path frame of heading h (az ±180 = straight behind, + to its right)"""
    f, sd, up = pframe(h); d = float(np.linalg.norm(v)); u = v / d
    return math.degrees(math.atan2(u @ sd, u @ f)), math.degrees(math.asin(float(np.clip(u @ up, -1, 1)))), d


# ------------------------------------------------------------------ the rows (old time) and the planet's heading
J = json.load(open(SRC, encoding='utf-8')); ROWS = J['rows']; DT = J['dt']
TR = np.array([r['t'] for r in ROWS]); PA = np.array([r['P'] for r in ROWS])
_hr = np.gradient(PA, TR, axis=0); _nr = np.linalg.norm(_hr, axis=1); _ok = _nr > 1e-6
_hr[_ok] /= _nr[_ok][:, None]
for _i in range(1, len(_hr)):
    if not _ok[_i]: _hr[_i] = _hr[_i - 1]
_sig = 0.10 / DT; _k = np.exp(-0.5 * (np.arange(-40, 41) / _sig) ** 2); _k /= _k.sum()
HS = np.stack([np.convolve(np.pad(_hr[:, j], 40, mode='edge'), _k, mode='valid') for j in range(3)], 1); HS /= np.linalg.norm(HS, axis=1)[:, None]

# ------------------------------------------------------------------ the rim
FX3 = dict(rim=dict(col=[float(x) for x in os.environ.get('S3_RIM_COL', '1.0,0.9,0.78').split(',')], amp=float(os.environ.get('S3_RIM_AMP', 1.3)),
                    pow=float(os.environ.get('S3_RIM_POW', 4.5)), wid=float(os.environ.get('S3_RIM_WID', 0.03)), halo=float(os.environ.get('S3_RIM_HALO', 0.6)),
                    fillk=float(os.environ.get('S3_FILLK', 0.6))))


def fx_weights(t):
    """new time t: the rim comes in over F1's first half second and is gone before F3"""
    return dict(rimb=sstep(11.0, 11.6, t) * (1 - sstep(16.3, 17.0, t)))


def table():
    """the rows from just past F1 to the first row after the effects are gone (so the table's last row is all 0, like the old rows after it)"""
    i_f1 = int(np.searchsorted(TR, M.T_F1 - 1e-9)); i_f3 = int(np.searchsorted(TR, M.T_F3 + 1e-9))
    rows, keep = [], []
    for i in range(i_f1 + 1, i_f3):
        w = fx_weights(new_of(TR[i]))
        rows.append(dict(t=ROWS[i]['t'], **{k: round(v, 5) for k, v in w.items()})); keep.append(i)
        if new_of(TR[i]) > 13.0 and all(v == 0 for v in w.values()): break
    assert rows[-1]['rimb'] == 0 and all(v == 0 for v in fx_weights(new_of(TR[i_f1])).values())
    return keep, rows


def report():
    print(' new    old    lens az   el     d   planet%W  light d.L   rimb')
    for tn in np.arange(11.0, 17.51, 0.25):
        to = old_of(tn); i = int(round((to - J['t0']) / J['dt'])); r = ROWS[i]
        P, C = np.asarray(r['P']), np.asarray(r['C']); az, el, d = to_path(C - P, HS[i])
        Lb = np.asarray(r['Lb']) / np.linalg.norm(r['Lb']); rad = r['F'] * math.tan(math.asin(min(0.999, R / d))); w = fx_weights(tn)
        print(f"{tn:5.2f}  {to:5.2f}   {az:6.1f} {el:5.1f} {d:6.2f}   {2 * rad / 19.2:5.1f}     {-(Lb @ (C - P)) / d:5.2f}     {w['rimb']:.2f}")
    keep, rows = table()
    print(f'table: rows {keep[0]}..{keep[-1]} ({len(keep)}), old {TR[keep[0]]:.4f}..{TR[keep[-1]]:.4f}; FX {FX3}')


def export():
    keep, rows = table()
    os.makedirs(PUB, exist_ok=True)
    D = dict(t0=J['t0'], dt=J['dt'], i0=keep[0], n=len(rows), rows=rows, fx=FX3)
    p = os.path.join(PUB, 's3.json')
    json.dump(D, open(p, 'w', encoding='utf-8'), separators=(',', ':'))
    print('wrote', os.path.normpath(p), f'{os.path.getsize(p) / 1e3:.0f} kB, rows {keep[0]}..{keep[-1]}')


if __name__ == '__main__':
    {'report': report, 'export': export}[sys.argv[1]]()
