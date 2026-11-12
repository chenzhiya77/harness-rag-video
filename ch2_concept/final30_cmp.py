#!/usr/bin/env python3
"""
第 30 轮（续）· 成片和关键帧 / Python 标准答案的比对（这一轮定的标准：三调占比各差 ≤ 3 个百分点、中位 L* 差 ≤ 2、彩度差 ≤ 2；
和标准答案比时另看逐像素差）。三调和第 25 轮同一个算法：显示亮度模糊 3 px，暗 < 0.12 ≤ 中 < 0.30 ≤ 亮。
  python final30_cmp.py A.png B.png [--blur 1] [--box x0,y0,x1,y1] [--fig out.jpg --la 成片 --lb 关键帧]
--blur：逐像素差之前两边都先高斯模糊（σ px），用来压掉颗粒；--box：只比这一块（例如去掉字幕）。
也可以当模块用：metrics(img) / compare(a, b)。
"""
import json, os, sys

import cv2
import numpy as np


def load(p):
    im = cv2.imread(p, cv2.IMREAD_COLOR)
    if im is None:
        raise SystemExit('cannot read ' + p)
    im = im[:, :, ::-1].astype(np.float32) / 255.0
    if im.shape[:2] != (1080, 1920):
        im = cv2.resize(im, (1920, 1080), interpolation=cv2.INTER_AREA)
    return im


def luma(im):
    return im @ np.float32([0.2126, 0.7152, 0.0722])


def Lstar(im):
    lin = np.where(im <= 0.04045, im / 12.92, ((im + 0.055) / 1.055) ** 2.4)
    Y = lin @ np.float32([0.2126, 0.7152, 0.0722])
    return np.where(Y > 216 / 24389, 116 * np.cbrt(Y) - 16, Y * 24389 / 27)


def notan(im):
    y = cv2.GaussianBlur(luma(im), (0, 0), 3)
    n = np.zeros(y.shape, np.uint8)
    n[y >= 0.12] = 1
    n[y >= 0.30] = 2
    return n


def metrics(im, mask=None):
    m = np.ones(im.shape[:2], bool) if mask is None else mask
    n = notan(im)
    L = Lstar(cv2.GaussianBlur(im, (0, 0), 1.5))
    lab = cv2.cvtColor(im, cv2.COLOR_RGB2Lab)
    C = np.hypot(lab[..., 1], lab[..., 2])
    mu = cv2.blur(L, (41, 41))
    sd = np.sqrt(np.maximum(cv2.blur(L * L, (41, 41)) - mu * mu, 0))
    return dict(dark=float((n[m] == 0).mean()), mid=float((n[m] == 1).mean()), light=float((n[m] == 2).mean()),
                Lmed=float(np.median(L[m])), C=float(C[m].mean()), flat=float((sd < 1.5)[m].mean()))


def compare(a, b, blur=0.0, box=None):
    mask = None
    if box is not None:
        mask = np.zeros(a.shape[:2], bool)
        x0, y0, x1, y1 = box
        mask[y0:y1, x0:x1] = True
    ma, mb = metrics(a, mask), metrics(b, mask)
    aa, bb = (cv2.GaussianBlur(a, (0, 0), blur), cv2.GaussianBlur(b, (0, 0), blur)) if blur > 0 else (a, b)
    d = np.abs(aa - bb) * 255
    if mask is not None:
        d = d[mask]
    dm = d.max(-1)
    res = dict(mean=float(d.mean()), p99=float(np.percentile(dm, 99)), max=float(dm.max()),
               over4=float((dm > 4).mean()), over8=float((dm > 8).mean()), over16=float((dm > 16).mean()),
               a=ma, b=mb,
               d_tone=max(abs(ma[k] - mb[k]) for k in ('dark', 'mid', 'light')) * 100, d_L=ma['Lmed'] - mb['Lmed'], d_C=ma['C'] - mb['C'])
    res['pass'] = bool(res['d_tone'] <= 3 and abs(res['d_L']) <= 2 and abs(res['d_C']) <= 2)
    return res


def line(r):
    return ('mean %.2f  p99 %.1f  max %.0f  >4 %.2f%%  >8 %.2f%%  >16 %.2f%% | tone A %d/%d/%d B %d/%d/%d (Δ %.1f pt)  L* %.1f/%.1f (Δ %+.1f)  C* %.1f/%.1f (Δ %+.1f)  flat %d/%d%%  %s' % (
        r['mean'], r['p99'], r['max'], r['over4'] * 100, r['over8'] * 100, r['over16'] * 100,
        round(r['a']['dark'] * 100), round(r['a']['mid'] * 100), round(r['a']['light'] * 100),
        round(r['b']['dark'] * 100), round(r['b']['mid'] * 100), round(r['b']['light'] * 100), r['d_tone'],
        r['a']['Lmed'], r['b']['Lmed'], r['d_L'], r['a']['C'], r['b']['C'], r['d_C'], round(r['a']['flat'] * 100), round(r['b']['flat'] * 100),
        'PASS' if r['pass'] else 'over'))


def figure(a, b, out, la='A', lb='B', blur=0.0):
    """A | B | |A − B| ×4 (blurred like the numbers), 960 wide each"""
    aa, bb = (cv2.GaussianBlur(a, (0, 0), blur), cv2.GaussianBlur(b, (0, 0), blur)) if blur > 0 else (a, b)
    d = np.clip(np.abs(aa - bb).max(-1) * 4, 0, 1)
    heat = cv2.applyColorMap((d * 255).astype(np.uint8), cv2.COLORMAP_INFERNO)[:, :, ::-1].astype(np.float32) / 255
    row = np.concatenate([cv2.resize(x, (960, 540), interpolation=cv2.INTER_AREA) for x in (a, b, heat)], 1)
    img = (np.clip(row, 0, 1) * 255 + 0.5).astype(np.uint8)[:, :, ::-1].copy()
    for k, s in enumerate((la, lb, '|A - B| x4')):
        cv2.putText(img, s, (12 + 960 * k, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(out, img, [cv2.IMWRITE_JPEG_QUALITY, 90])


if __name__ == '__main__':
    args = sys.argv[1:]
    opt = {}
    pos = []
    i = 0
    while i < len(args):
        if args[i].startswith('--'):
            opt[args[i][2:]] = args[i + 1]
            i += 2
        else:
            pos.append(args[i])
            i += 1
    a, b = load(pos[0]), load(pos[1])
    box = tuple(int(v) for v in opt['box'].split(',')) if 'box' in opt else None
    r = compare(a, b, float(opt.get('blur', 0)), box)
    print(line(r))
    if 'json' in opt:
        json.dump(r, open(opt['json'], 'w'), indent=1)
    if 'fig' in opt:
        figure(a, b, opt['fig'], opt.get('la', 'A'), opt.get('lb', 'B'), float(opt.get('blur', 0)))
