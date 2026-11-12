#!/usr/bin/env python3
"""
第 30 轮（续 13）· 荷塘 ④ 半水半天的 Python 块面（块面，没有入水的特效）。
预演（world8.ts）把镜头当成一个半径 0.48 m 的圆顶镜头：镜头离水 < 0.48 m 时水线横过画面，水线的仰角 = asin(−离水高度 / 0.48) − 俯仰，
49.18 s 从画面下沿升上来，49.5 s 正好在中线，49.94 s 出上沿。上半是空中那套（final30_pond，镜头不低于水面 AIR_MIN），下半是水下那套
（final30_under，镜头不高于 UW_MAX），照 F8w 在 HDR 里拼：水线软边、水线下一道暗、一条亮线；收尾照两段（泛光 0.30、× 1.05、暗角 0.30）。
python final30_half.py ref 49.5 [--ss 0.5] [--sub 1]   -> out30/half/h_49.500.png（+ _nograin）
python final30_half.py span                            -> 水线出现 / 消失的时刻
"""
import os, sys, math, time, copy
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import final30_under as FU
import final30_pond as FP
from core import hexlin, smoothstep, bloom, finish, save

OUTD = os.path.join(HERE, 'out30', 'half')
YS, U_ = FU.YS, FU.U_
RHO = 0.48                                            # m: the dome port's radius (world8.ts)
AIR_MIN, UW_MAX = 0.12 * U_, -0.08 * U_               # m: the lowest air-pass lens / the highest water-pass lens (world8.ts, in u)

def waterline(cam):
    """the waterline's row (from the top, px; the water is below it): -inf = all water, +inf = all air (world8.ts' dome port)"""
    y = float(cam.pos[1] - YS)
    if abs(y) >= RHO: return math.inf if y > 0 else -math.inf
    pitch = math.asin(float(np.clip(cam.f[1], -1, 1)))
    dE = math.asin(-y / RHO) - pitch
    if dE >= 1.5: return -math.inf
    if dE <= -1.5: return math.inf
    return cam.H / 2 - math.tan(dE) * cam.F
def span(dt=1 / 240.0):
    """the first time the water shows at the bottom and the first time it fills the frame"""
    t, a, b = 48.9, None, None
    while t < 50.3:
        r = waterline(FU.cam_at(t))
        if a is None and r < 1080: a = t
        if a is not None and r <= 0: b = t; break
        t += dt
    return a, b
def passes(cam):
    """the air pass's and the water pass's lenses (the same direction, clamped to their side of the surface)"""
    ca, cu = copy.copy(cam), copy.copy(cam)
    ca.pos = np.asarray(cam.pos, float).copy(); ca.pos[1] = max(ca.pos[1], YS + AIR_MIN)
    cu.pos = np.asarray(cam.pos, float).copy(); cu.pos[1] = min(cu.pos[1], YS + UW_MAX)
    return ca, cu

MENISC = hexlin('#BFD6EE')
def composite(hA, hU, row, k):
    """F8w's waterline: a soft edge (0.8 px), the water darker for a few px under the line, a bright thin line on it"""
    H, W = hA.shape[:2]; yy = np.arange(H, dtype=np.float32)[:, None] + np.zeros((1, W), np.float32)
    if row == math.inf: return hA
    if row == -math.inf: return hU
    m = smoothstep(row - 0.8 * k, row + 0.8 * k, yy)
    hdr = hA * (1 - m[..., None]) + hU * m[..., None]
    dy_ = yy - row
    hdr = hdr * (1 - 0.42 * np.exp(-((dy_ - 7 * k) / (5 * k)) ** 2) * (dy_ > 0))[..., None]
    hdr = hdr + MENISC[None, None] * (np.exp(-(dy_ / (1.0 * k)) ** 2) * 0.10 + np.exp(-((dy_ + 3 * k) / (4 * k)) ** 2) * 0.012)[..., None]
    return hdr.astype(np.float32)

def frame_hdr(t, ss=1.0, dune=None, verbose=False):
    """one sub-frame: (hdr, the bird's coverage in the air half, the waterline row)"""
    Wd, H0 = int(1920 * ss), int(1080 * ss); k = Wd / 1920
    cam = FU.cam_at(t, Wd, H0); row = waterline(cam); ca, cu = passes(cam)
    hA = cA = hU = None
    if row > 0:                                                       # some air
        hA, cA = FP.frame_hdr(t, ss, dune, verbose, cam=ca)
    if row < H0:                                                      # some water
        hU = FU.frame_hdr(t, ss, verbose, True, cam=cu)
    if hA is None: return hU, np.zeros(hU.shape[:2], np.float32), row
    if hU is None: return hA, cA, row
    yy = np.arange(H0, dtype=np.float32)[:, None]
    hdr = composite(hA, hU, row, k)
    drops(hdr, t, row, k)
    return hdr, cA * (yy < row), row

# ---------------------------------------------------------------- water drops on the dome above the line (F8w's nine, r30 续 14): the splash's spray
# lands on the lens from 49.55 s, the drops slide down and go under as the waterline rises
DROPS = [(118, 470, 15), (298, 318, 9), (514, 494, 19), (668, 118, 7), (1574, 474, 15), (1722, 252, 11), (1842, 424, 8), (1192, 500, 6), (1010, 210, 5)]
T_DROP = 49.55
def drop_at(j, t, k):
    """drop j at t: (centre x, y, radius px) or None"""
    cx, cy, R = DROPS[j]; a = t - (T_DROP + 0.012 * j)
    if a <= 0: return None
    return cx * k, (cy + 25 * a + 60 * a * a) * k, R * k * float(smoothstep(0.0, 0.03, a))
def bil(img, u, v):
    """exact bilinear (texel centres at integers), reflected at the borders (cv2.BORDER_REFLECT) -- the GPU's"""
    H, W = img.shape[:2]
    def refl(i, n): i = np.where(i < 0, -i - 1, i); return np.where(i >= n, 2 * n - 1 - i, i)
    x0 = np.floor(u); y0 = np.floor(v); fx = (u - x0)[..., None]; fy = (v - y0)[..., None]; x0 = x0.astype(np.int64); y0 = y0.astype(np.int64)
    xa, xb, ya, yb = refl(x0, W), refl(x0 + 1, W), refl(y0, H), refl(y0 + 1, H)
    return (img[ya, xa] * (1 - fx) + img[ya, xb] * fx) * (1 - fy) + (img[yb, xa] * (1 - fx) + img[yb, xb] * fx) * fy
MOONC_ = hexlin('#DCE6F5')
def drops(hdr, t, row, k):
    """f9w.py's drops (a tiny inverted lens each: the picture through it, upside down; a dark rim, a highlight), gone under the waterline"""
    H0, Wd = hdr.shape[:2]; base = hdr.copy()
    for j in range(len(DROPS)):
        d = drop_at(j, t, k)
        if d is None: continue
        cx_, cy_, R = d
        if R < 0.5 or cy_ - R * 1.15 > row: continue
        x0, x1, y0, y1 = int(cx_ - R - 3), int(cx_ + R + 4), int(cy_ - R * 1.15 - 3), int(cy_ + R * 1.15 + 4)
        x0, y0 = max(0, x0), max(0, y0); x1, y1 = min(Wd, x1), min(H0, y1)
        if x0 >= x1 or y0 >= y1: continue
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float64)
        gx2, gy2 = xx + 0.5 - cx_, (yy + 0.5 - cy_) / 1.12
        rho = np.hypot(gx2, gy2) / R
        disk = np.clip((1 - rho) * R + 0.5, 0, 1) * smoothstep(row - 1.0 * k, row - 5.0 * k, yy + 0.5)     # (what is under the line is water)
        inv = bil(base, cx_ - gx2 * 2.6 - 0.5, cy_ - gy2 * 1.12 * 2.6 - 0.5)
        inv = inv * (0.55 + 0.45 * (1 - rho ** 3).clip(0, 1))[..., None]
        rimd = np.exp(-((rho - 0.93) / 0.07) ** 2)
        out = base[y0:y1, x0:x1] * (1 - disk[..., None]) + inv * disk[..., None]
        out = out * (1 - 0.55 * rimd * disk)[..., None]
        hx, hy = gx2 / R - 0.35, gy2 / R + 0.40
        out = out + MOONC_[None, None] * (np.exp(-(hx ** 2 + hy ** 2) / 0.012) * 0.35 * disk)[..., None]
        lo = np.exp(-((rho - 0.70) / 0.12) ** 2) * smoothstep(0.1, 0.8, gy2 / R)
        out = out + MENISC[None, None] * (lo * 0.03 * disk)[..., None]
        hdr[y0:y1, x0:x1] = out.astype(np.float32)

def ref(t, ss=1.0, verbose=True, tag='', sub=FU.MB_N):
    """the frame at t: the sub-frames' mean, the bloom held back on the bird (as the air stretch), x 1.05, vignette 0.30"""
    t0 = time.time(); os.makedirs(OUTD, exist_ok=True); k = ss
    ca, _ = passes(FU.cam_at(t)); dune = FP.dune10.DuneEnv(ca.pos, verbose=False)
    acc = None; cv = None; rows = []
    for tk in FU.sub_times(t, sub):
        h, c, r = frame_hdr(tk, ss, dune, verbose and sub == 1)
        h = np.where(np.isfinite(h), h, 0.0); rows.append(r)
        acc = h if acc is None else acc + h; cv = c if cv is None else cv + c
    hdr = acc / max(sub, 1); cov = cv / max(sub, 1)
    hb = bloom(hdr, 0.30); att = cv2.GaussianBlur(cov, (0, 0), 1.0 * k + 0.3)
    hdr = hdr + (hb - hdr) * (1 - 0.92 * att)[..., None]
    for grain, suf in ((0.010, ''), (0.0, '_nograin')):
        save(finish(hdr * 1.05, bg_top='#000000', bg_bot='#000000', vignette=0.30, grain=grain, seed=int(round(t * 60))),
             os.path.join(OUTD, 'h_%06.3f%s%s.png' % (t, tag, suf)))
    if verbose: print('%.3f done (%d sub-frames, waterline rows %s) %.1fs' % (t, sub, np.round(np.array(rows) / ss, 1).tolist(), time.time() - t0), flush=True)
    return hdr

if __name__ == '__main__':
    a = sys.argv[1:]
    ss = float(a[a.index('--ss') + 1]) if '--ss' in a else 1.0
    sub = int(a[a.index('--sub') + 1]) if '--sub' in a else FU.MB_N
    skip = {a.index(f) + 1 for f in ('--ss', '--sub') if f in a}
    ts = [float(x) for j, x in enumerate(a[1:], 1) if j not in skip and not x.startswith('--')]
    if a and a[0] == 'ref':
        for t in ts: ref(t, ss, sub=sub)
    elif a and a[0] == 'span':
        s0, s1 = span(); print('the water shows from %.4f s, fills the frame from %.4f s' % (s0, s1))
        for t in np.arange(49.15, 49.96, 0.05):
            c = FU.cam_at(float(t)); print('  %.2f  lens %+.3f m  waterline row %s' % (t, c.pos[1] - YS, round(waterline(c), 1)))
