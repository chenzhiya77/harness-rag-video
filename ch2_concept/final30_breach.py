#!/usr/bin/env python3
"""
第 30 轮（续 22）· 回程 B ① 59.2–59.33 s：破水、穿过水面（Python 标准答案；GPU 照它搬：breach.ts）。用户：「继续」（2026-11-10）。
  - 破水（水下那套里画，59.2–59.27 s，屏幕上围着珠）：F9 的 draw_burst 改成解析的形状、按时间铺开——泡壳的撕裂边从 1.35 倍珠径胀到 2.25 倍、
    淡掉（预演 sstep(59.2, 59.28)），缺口越撕越大；26 根水柱 0.03 s 里射出来、拉长、断成水珠往外飞；水冠的扇边；壳外被拉起来的水面；
    珠外一圈金色的闪光（F9 的亮环）和一团软的闪光（预演 59.23 s 的那一亮）
  - 穿过水面（显示空间盖一层湿镜头，水下那套和天上那段都画，所以 59.2667 / 59.2833 s 两帧换镜头时一样）：预演的 crown 曲线
    （59.245–59.265 s 盖上、59.29–59.33 s 退掉），从四周往中间盖、再从中间往外退；水是夜里的深青、几道慢慢转的旋和细亮的纹，中间透着珠的金光；
    74 颗水珠留在镜头上（每颗是一个倒过来的小像），59.31–59.40 s 滑掉
python final30_breach.py export   -> harness-rag-opening/public/ch2final/breach.json（GPU 的常数）
"""
import json, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
f32 = np.float32
TBR = 59.2
def ss(a, b, x):
    t = np.clip((np.asarray(x, np.float32) - f32(a)) / (f32(b) - f32(a)), 0, 1); return t * t * (f32(3) - f32(2) * t)
def sst(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0); return t * t * (3 - 2 * t)
def L_(c): return (np.asarray(c, np.float32) / f32(255.0)) ** f32(2.2)

# ---------------------------------------------------------------- the burst's fixed draws (F9's ranges; px at R = 88)
def _ang_coef(seed, kmin, kmax, beta):
    r = np.random.default_rng(seed)
    ks = np.arange(kmin, kmax + 1); amps = ks ** (-beta) * r.uniform(0.6, 1.0, len(ks)); ph = r.uniform(0, 2 * np.pi, len(ks))
    return [[float(k), float(a / (amps.sum() * 0.6)), float(p)] for k, a, p in zip(ks, amps, ph)]
TEAR = _ang_coef(41, 2, 9, 0.9)                      # F9's tear
SCAL = _ang_coef(43, 6, 22, 0.8)                     # F9's scalloped sheet
def angn(coef, a):
    acc = np.zeros_like(a, dtype=np.float32)
    for k, am, p in coef: acc = acc + f32(am) * np.sin(f32(k) * a + f32(p))
    return acc
def _jets():
    rng = np.random.default_rng(559); out = []; drops = []
    nj = 26
    for j in range(nj):
        a0 = 2 * math.pi * (j + rng.uniform(-0.42, 0.42)) / nj
        l0 = rng.uniform(10, 52) * (0.55 + 0.45 * abs(math.sin(a0 * 2.3 + 1)))
        wb = rng.uniform(4.5, 8.0); sz = rng.uniform(2.8, 4.4)
        out.append([a0, l0, wb, sz])
        for i in range(int(rng.integers(0, 3))):
            drops.append([j, rng.uniform(24, 100) * (1 + 0.4 * i), rng.normal(0, 0.04), max(1.4, sz * (0.72 - 0.15 * i))])
    return out, drops
JETS, XDROPS = _jets()

def burst_t(t):
    """(b, gj, ja, da, fk, fk2): the shell's burst (previz), the jets' growth / their bodies / the droplets, the gold ring, the soft flash"""
    tau = t - TBR
    return (sst(TBR, TBR + 0.08, t), sst(0.0, 0.03, tau), 1 - sst(0.035, 0.07, tau), sst(0.004, 0.02, tau) * (1 - sst(0.06, 0.09, tau)),
            sst(0.0, 0.012, tau) * (1 - sst(0.02, 0.06, tau)), sst(0.005, 0.02, tau) * (1 - sst(0.03, 0.065, tau)))
def burst_draw(hdr, cx, cy, R, t):
    """the breach round the bead at (cx, cy), bead radius R px (F9's draw_burst made analytic, in time); into hdr in place"""
    tau = t - TBR
    if tau <= 0 or tau > 0.1: return
    H, W = hdr.shape[:2]; k = R / 88.0; ks = W / 1920.0
    b, gj, ja, da, fk, fk2 = burst_t(t)
    RB = R * (1.35 + 0.9 * b)
    ext = RB + 260 * k
    x0, x1 = max(0, int(math.floor(cx - ext))), min(W, int(math.ceil(cx + ext))); y0, y1 = max(0, int(math.floor(cy - ext))), min(H, int(math.ceil(cy + ext)))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32); X = xx + f32(0.5); Y = yy + f32(0.5)
    ox, oy = X - f32(cx), f32(cy) - Y
    d = np.sqrt(ox * ox + oy * oy); a = np.arctan2(oy, ox)
    # ---- the torn shell, its film, the surface pulled up round it (all fading as the bead leaves)
    tr = angn(TEAR, a)
    keep = ss(-0.35 + 0.9 * b, 0.05 + 0.9 * b, tr)
    ragged = f32(RB - 6 * k) - f32(10 * k) * np.clip(-angn(TEAR, a + f32(0.3)), 0, 1)
    shell = (np.exp(-((d - f32(RB - 1.5 * k)) / f32(2.4 * k)) ** 2) * f32(1.3) + f32(0.35) * np.exp(-((d - f32(RB - 10 * k)) / f32(8 * k)) ** 2)) * (f32(0.25) + f32(0.75) * keep) * f32(1 - b)
    film = ss(0, 1, (d - (ragged - f32(2 * k))) / f32(4 * k)) * (f32(1) - ss(0, 1, (d - f32(RB - k)) / f32(2 * k))) * keep * f32(1 - b)
    irid = f32(0.5) + f32(0.5) * np.sin(f32(3) * a + f32(0.15) * d / f32(k))
    colr = L_((200, 235, 255)) * (f32(1) - irid)[..., None] + L_((255, 214, 236)) * irid[..., None]
    men = (np.exp(-((d - f32(RB + 12 * k)) / f32(5 * k)) ** 2) * f32(0.10) + np.exp(-((d - f32(RB + 26 * k)) / f32(9 * k)) ** 2) * f32(0.04)) * f32(1 - b)
    sub = hdr[y0:y1, x0:x1]
    sub[:] = sub * (f32(1) - f32(0.18) * film)[..., None] + (shell * f32(0.30) + film * f32(0.06))[..., None] * colr + men[..., None] * L_((170, 220, 235))
    # ---- the crown: the scalloped sheet at the rim, 26 jets shooting out and breaking up, a droplet off each tip, a few more farther out
    scal = (f32(7) + f32(5) * angn(SCAL, a)) * f32(k * gj)
    sheet = ss(0, 1, (d - f32(RB - k)) / f32(3 * k)) * (f32(1) - ss(0, 1, (d - (f32(RB) + scal - f32(3 * k))) / f32(4 * k)))
    sheet = sheet * (f32(0.24) + f32(0.26) * ss(0, 1, (d - f32(RB + k)) / np.maximum(scal - f32(k), f32(1e-3)))) * f32(ja)
    lay = sheet.copy()
    for (a0, l0, wb, sz) in JETS:
        Lj = l0 * k * gj * (1 + 2 * sst(0.03, 0.08, tau))
        if Lj > 0.05:
            ca, sa = math.cos(a0), math.sin(a0); r0 = RB + 3 * k
            s_ = (ox * f32(ca) + oy * f32(sa)) - f32(r0); e_ = -ox * f32(sa) + oy * f32(ca)
            inside = (s_ >= 0) & (s_ <= f32(Lj))
            w_ = f32(wb * k) * np.clip(f32(1) - s_ / f32(Lj), 0, 1) ** f32(0.9) + f32(1.1 * k)
            cov = np.clip(w_ / f32(2) + f32(0.5) - np.abs(e_), 0, 1) * inside * f32(0.62 * ja)
            lay = np.maximum(lay, cov)
            rd = r0 + Lj + sz * k * 0.9 + 1.5 * k + 260 * k * max(tau - 0.03, 0)
            dx, dy = ox - f32(rd * ca), oy - f32(rd * sa)
            lay = np.maximum(lay, np.clip(f32(sz * k / 2) + f32(0.5) - np.sqrt(dx * dx + dy * dy), 0, 1) * f32(da))
    for (j, rr, dda, sz2) in XDROPS:
        a0 = JETS[j][0] + dda; ca, sa = math.cos(a0), math.sin(a0)
        Lj = JETS[j][1] * k * gj * (1 + 2 * sst(0.03, 0.08, tau))
        rd = RB + 3 * k + Lj + rr * k * (0.3 + 0.7 * gj) + 320 * k * max(tau - 0.02, 0)
        dx, dy = ox - f32(rd * ca), oy - f32(rd * sa)
        lay = np.maximum(lay, np.clip(f32(sz2 * k / 2) + f32(0.5) - np.sqrt(dx * dx + dy * dy), 0, 1) * f32(0.85 * da))
    import cv2
    full = np.zeros((H, W), np.float32); full[y0:y1, x0:x1] = lay
    full = cv2.GaussianBlur(full, (0, 0), 0.6 * ks)
    lay = full[y0:y1, x0:x1]
    wm = f32(1) - ss(0, 1, (d - f32(RB + 2 * k)) / f32(38 * k))
    sub[:] = sub + lay[..., None] * (L_((220, 242, 252)) * f32(0.90)) + (lay * wm)[..., None] * (L_((255, 196, 110)) * f32(0.45))
    # ---- the gold ring just outside the bead (F9), the soft flash (the previz's 59.23 s)
    fl = (np.exp(-((d - f32(R + 9 * k)) / f32(3 * k)) ** 2) * f32(0.35) + np.exp(-((d - f32(R + 9 * k)) / f32(14 * k)) ** 2) * f32(0.08)) * f32(fk)
    gl = np.exp(-(d / f32(1.8 * R)) ** 2) * f32(0.6 * fk2)
    sub[:] = sub + fl[..., None] * L_((255, 200, 110)) + gl[..., None] * L_((255, 226, 180))

# ---------------------------------------------------------------- the wet lens (display space)
CROWN = (59.245, 59.265, 59.29, 59.33)
def crown(t): return sst(CROWN[0], CROWN[1], t) * (1 - sst(CROWN[2], CROWN[3], t))
def drops_w(t): return sst(59.25, 59.27, t) * (1 - sst(59.31, 59.40, t))
def wet_on(t): return crown(t) > 0 or drops_w(t) > 0
WASH_N = [[float(k), float(a), float(p), float(wr)] for k, a, p, wr in
          zip((3, 5, 8, 13, 21, 34), (0.30, 0.24, 0.18, 0.13, 0.09, 0.06), np.random.default_rng(560).uniform(0, 2 * np.pi, 6), (2.0, -3.0, 5.0, -7.0, 11.0, -13.0))]
WASH_N2 = [[float(k), float(a), float(p), float(wr)] for k, a, p, wr in                  # broad swirls of the sheet
           zip((2, 3, 4, 6, 7), (0.50, 0.38, 0.28, 0.20, 0.15), np.random.default_rng(562).uniform(0, 2 * np.pi, 5), (3.0, -4.0, 5.0, -6.0, 4.5))]
def _drops():
    """the previz's 74 drops (Ch2Previz.tsx WetLens: hashed positions round the centre), as a seeded draw here"""
    rng = np.random.default_rng(561); out = []
    for k in range(74):
        a = rng.uniform(0, 2 * np.pi); r = 150 + 900 * math.sqrt(rng.uniform())
        out.append([960 + math.cos(a) * r * 1.25, 540 + math.sin(a) * r * 0.8, 8 + 46 * rng.uniform() ** 2, 0.5 + 0.5 * rng.uniform()])
    return out
DROPS = _drops()
def _bil(img, x, y):
    """exact bilinear of a display image at pixel coords (texel centres at integers), clamped"""
    H, W = img.shape[:2]
    x = np.clip(x, 0, W - 1); y = np.clip(y, 0, H - 1)
    x0 = np.floor(x); y0 = np.floor(y); fx = (x - x0)[..., None]; fy = (y - y0)[..., None]
    ix = x0.astype(np.int64); iy = y0.astype(np.int64); ix1 = np.minimum(ix + 1, W - 1); iy1 = np.minimum(iy + 1, H - 1)
    return (img[iy, ix] * (f32(1) - fx) + img[iy, ix1] * fx) * (f32(1) - fy) + (img[iy1, ix] * (f32(1) - fx) + img[iy1, ix1] * fx) * fy
def wet_lens(disp, t, grain=0.0, seed=0):
    """display -> display: the crossing's water sheet (from the edges in, from the centre out), then the drops on the lens;
    grain: the frame's grain again under the sheet (it covers the frame's own)"""
    if not wet_on(t): return disp
    H, W = disp.shape[:2]; ks = W / 1920.0; cr = crown(t); dw = drops_w(t)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); X = xx + f32(0.5); Y = yy + f32(0.5)
    nx = (X - f32(W / 2)) / f32(W / 2); ny = (Y - f32(H / 2)) / f32(H / 2)
    rho = np.sqrt(nx * nx + ny * ny) / f32(math.sqrt(2)); a = np.arctan2(ny, nx)
    n1 = np.zeros_like(rho)
    for k, am, p, wr in WASH_N: n1 = n1 + f32(am) * np.sin(f32(k) * a + f32(p) + f32(wr) * rho)
    rc = f32(1.15 * (1 - cr) - 0.12)
    al = ss(0, 1, (rho + f32(0.08) * n1 - (rc - f32(0.06))) / f32(0.16))
    n2 = np.zeros_like(rho)
    for k, am, p, wr in WASH_N2: n2 = n2 + f32(am) * np.sin(f32(k) * a + f32(p) + f32(wr) * rho)
    m = np.clip(f32(0.5) + f32(0.45) * n2, 0, 1)                                         # the sheet: dark teal, swirled
    col = (np.array([22, 52, 66], np.float32) / f32(255)) * (f32(1) - m)[..., None] + (np.array([58, 104, 122], np.float32) / f32(255)) * m[..., None]
    rid = np.sin(f32(7) * a + f32(5) * n2 + f32(11) * rho)                               # a few thin bright ridges (caustics in the film)
    brk = f32(0.5) + f32(0.5) * np.sin(f32(3) * a + f32(2) * n1 + f32(5) * rho)              # (broken up, not contour lines)
    ridge = np.exp(-(rid / (f32(0.06) + f32(0.08) * brk)) ** 2) * (f32(0.4) + f32(0.6) * ss(0.15, 0.6, rho)) * brk * brk
    col = col + (np.array([150, 205, 225], np.float32) / f32(255)) * (f32(0.22) * ridge)[..., None]
    rp = np.sqrt((X - f32(W / 2)) ** 2 + (Y - f32(H / 2)) ** 2) / f32(H / 2)           # (round in pixels)
    g = np.exp(-(rp / f32(0.40)) ** 2); halo = np.exp(-(rp / f32(0.85)) ** 2) * f32(0.12) * (f32(1) - g)   # the bead's light through the water
    col = col * (f32(1) - f32(0.8) * g)[..., None] + (np.array([255, 214, 150], np.float32) / f32(255)) * (f32(0.8) * g)[..., None] \
        + (np.array([255, 200, 140], np.float32) / f32(255)) * halo[..., None]
    out = disp * (f32(1) - al)[..., None] + col * al[..., None]
    if grain > 0:
        out = out + np.random.default_rng(seed).normal(0, grain, (H, W, 1)).astype(np.float32) * (f32(0.5) + f32(0.5) * out) * al[..., None]
    if dw > 0:
        base = out.copy()
        for (cx, cy, r, o) in DROPS:
            cx, cy, r = cx * ks, cy * ks, r * ks
            xa, xb = max(0, int(math.floor(cx - r - 1))), min(W, int(math.ceil(cx + r + 1))); ya, yb = max(0, int(math.floor(cy - r - 1))), min(H, int(math.ceil(cy + r + 1)))
            if xa >= xb or ya >= yb: continue
            qx = (X[ya:yb, xa:xb] - f32(cx)) / f32(r); qy = (Y[ya:yb, xa:xb] - f32(cy)) / f32(r); q = np.sqrt(qx * qx + qy * qy)
            aa = np.clip((f32(1) - q) * f32(r) + f32(0.5), 0, 1) * f32(o * dw)
            sm = _bil(base, f32(cx) - qx * f32(r * 0.55) - f32(0.5), f32(cy) - qy * f32(r * 0.55) - f32(0.5))
            c_ = sm * (f32(0.82) + f32(0.18) * (f32(1) - q * q))[..., None] + f32(0.30) * np.exp(-((qx + f32(0.35)) ** 2 + (qy + f32(0.35)) ** 2) / f32(0.035))[..., None] \
                + f32(0.12) * np.exp(-((q - f32(0.92)) / f32(0.05)) ** 2)[..., None]
            out[ya:yb, xa:xb] = out[ya:yb, xa:xb] * (f32(1) - aa)[..., None] + c_ * aa[..., None]
    return np.clip(out, 0, 1)

def cmd_export():
    p = os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2final', 'breach.json')
    json.dump(dict(TBR=TBR, TEAR=TEAR, SCAL=SCAL, JETS=JETS, XDROPS=XDROPS, CROWN=list(CROWN), WASH_N=WASH_N, WASH_N2=WASH_N2, DROPS=DROPS),
              open(p, 'w', encoding='utf-8'), separators=(',', ':'))
    print('exported ->', p, len(JETS), 'jets', len(XDROPS), 'extra drops', len(DROPS), 'lens drops')

if __name__ == '__main__':
    import sys
    if sys.argv[1:] == ['export']: cmd_export()
