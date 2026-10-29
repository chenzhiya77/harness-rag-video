#!/usr/bin/env python3
"""
第 24 轮 · 回程两张关键帧（程序化粗渲）。两张都是仰拍，答案珠钉在画面正中（§5：屏幕位置一直不变）。
  python3 return24.py breach [S]   F9 · 0:59.2 破水：珠下 1.2 m 正仰拍，斯涅尔窗长满画面
  python3 return24.py stars [S]    F10 · 1:01.4 收星：刚穿过云井口，星云里往上升，前方是小黄鸭的「呆萌」圆眼
S = 超采样倍数（默认 2；1 用来快速看）。输出 out24/ret_<which>_raw.png + _info.json；
字幕、标签、批注在 return24_notes.py。
第 28 轮：照预演 59.2 / 61.4 s 的机位重出（m28.py：F9 10.7 mm、水 n = 1.2，井口偏在珠的正上方，云底按预演；
F10 #02 / #07 的位置照预演）。RET24_V1=1 出第 24 轮版（17 mm、n = 1.333、正中的大井口），逐像素和旧版一样。
"""
import sys, os, math, time, json
import numpy as np, cv2
from PIL import Image, ImageDraw
sys.path.insert(0, '/data/ch2_concept')
from core import font, SERIF
from clouds import fbm_tile

WHICH = sys.argv[1] if len(sys.argv) > 1 else 'breach'
S = int(sys.argv[2]) if len(sys.argv) > 2 else 2
BREACH = WHICH == 'breach'
W, H = 1920, 1080
WS, HS = W * S, H * S
CX, CY = 960.0, 540.0          # the answer bead, pinned to frame centre in every 3D shot of the return (§5)
BEAD_R = 88.0
# r28: F9 / F10 re-shot from the previz cameras at 59.2 / 61.4 s (m28.py).  RET24_V1=1 renders round 24's versions (out/old/).
V1 = os.environ.get('RET24_V1') == '1'
FPX = 760.0                    # focal length in final px: vertical FOV 70.8° (F10; F9 v1)
NW = 1.333                     # F9 v1: real water
if BREACH and not V1:
    NW = 1.2                   # the previz's water (Snell window 56.4°)
    FPX = 862.0 / math.tan(math.asin(1 / NW))   # 573 px (vfov 86.7°, the previz's 10.7 mm): the window is still F9's 862 px
t0 = time.time()
rng = np.random.default_rng(59 if BREACH else 61)

def L(c):
    """sRGB (tuple 0-255 or '#rrggbb') -> linear float3"""
    if isinstance(c, str): c = tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    return (np.asarray(c, np.float32) / 255.0) ** 2.2

img = np.zeros((HS, WS, 3), np.float32)
EM = np.zeros((H // 2, W // 2, 3), np.float32)   # emissive at final/2 -> bloom

# ------------------------------------------------------------------ helpers (same conventions as camp24.py)
def grid(x0, y0, x1, y1):
    a, b = max(0, int(math.floor(x0 * S))), min(WS, int(math.ceil(x1 * S)))
    c, d = max(0, int(math.floor(y0 * S))), min(HS, int(math.ceil(y1 * S)))
    b, d = max(a, b), max(c, d)                    # (r28: wholly off the frame -> empty)
    yy, xx = np.mgrid[c:d, a:b].astype(np.float32)
    return (slice(c, d), slice(a, b)), (xx + 0.5) / S, (yy + 0.5) / S

def comp(sl, col, a, dst=None):
    dst = img if dst is None else dst
    a3 = a[..., None]
    dst[sl] = dst[sl] * (1 - a3) + np.broadcast_to(col, dst[sl].shape) * a3

def add_em(sl, rgb):
    ys, xs = sl
    h, w = rgb.shape[:2]
    ex, ey = int(round(xs.start / S / 2)), int(round(ys.start / S / 2))
    tw, th = max(1, int(round(w / S / 2))), max(1, int(round(h / S / 2)))
    small = cv2.resize(rgb.astype(np.float32), (tw, th), interpolation=cv2.INTER_AREA)
    ex1, ey1 = min(W // 2, ex + tw), min(H // 2, ey + th)
    EM[ey:ey1, ex:ex1] += small[:ey1 - ey, :ex1 - ex]

def blob(x, y, sig, col, amp=1.0, target='em'):
    col = np.asarray(col, np.float32)
    if isinstance(target, str) and target == 'em':
        cx, cy, s2 = x / 2, y / 2, max(0.35, sig / 2)
        r = int(s2 * 4 + 3)
        x0, x1 = max(0, int(cx - r)), min(W // 2, int(cx + r + 1)); y0, y1 = max(0, int(cy - r)), min(H // 2, int(cy + r + 1))
        if x0 >= x1 or y0 >= y1: return
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        g = np.exp(-((xx + 0.5 - cx) ** 2 + (yy + 0.5 - cy) ** 2) / (2 * s2 * s2)) * amp
        EM[y0:y1, x0:x1] += g[..., None] * col
    else:
        sl, xx, yy = grid(x - sig * 4 - 1, y - sig * 4 - 1, x + sig * 4 + 1, y + sig * 4 + 1)
        if xx.size == 0: return
        g = np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * sig * sig)) * amp
        target_img = img if isinstance(target, str) else target
        target_img[sl] += g[..., None] * col

def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def ang_noise(seed, kmin=3, kmax=10, beta=1.2):
    """smooth periodic noise of the polar angle, roughly in [-1, 1]"""
    r = np.random.default_rng(seed)
    ks = np.arange(kmin, kmax + 1); amps = ks ** (-beta) * r.uniform(0.6, 1.0, len(ks)); ph = r.uniform(0, 2 * np.pi, len(ks))
    norm_ = amps.sum() * 0.6
    def f(a):
        a = np.asarray(a, np.float32)
        return sum(np.float32(am) * np.sin(k * a + p) for k, am, p in zip(ks, amps, ph)) / norm_
    return f

def tile_sampler(N, beta, seed, period):
    """periodic fbm tile; returns f(x, y) in metres -> value (~N(0,1)) and its gradient per metre"""
    t = fbm_tile(N, beta, seed)
    gy_, gx_ = np.gradient(t)
    gx_ = gx_ * (N / period); gy_ = gy_ * (N / period)
    def f(x, y, grad=False):
        u = (np.asarray(x, np.float32) / period * N) % N; v = (np.asarray(y, np.float32) / period * N) % N
        val = cv2.remap(t, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        if not grad: return val
        return val, cv2.remap(gx_, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP), cv2.remap(gy_, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    return f

def polar_rows(y0, y1):
    """final-px offsets from the frame centre for S-rows y0..y1 (x right, y UP)"""
    yy, xx = np.mgrid[y0:y1, 0:WS].astype(np.float32)
    return (xx + 0.5) / S - CX, CY - (yy + 0.5) / S

def splat_layer(pts, amps, cols, sig):
    """points (final px) -> S-res layer of gaussian stars of sigma sig (final px)"""
    lay = np.zeros((HS, WS, 3), np.float32)
    x = np.asarray(pts)[:, 0] * S - 0.5; y = np.asarray(pts)[:, 1] * S - 0.5
    ok = (x >= 0) & (x < WS - 1) & (y >= 0) & (y < HS - 1)
    x, y, amps, cols = x[ok], y[ok], np.asarray(amps)[ok], np.asarray(cols)[ok]
    ix, iy = np.floor(x).astype(int), np.floor(y).astype(int); fx, fy = x - ix, y - iy
    for dx_, dy_, wgt in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        for c in range(3):
            np.add.at(lay[..., c], (iy + dy_, ix + dx_), wgt * amps * cols[:, c])
    s = sig * S
    lay = cv2.GaussianBlur(lay, (0, 0), s) * (2 * math.pi * s * s)
    return lay

# ------------------------------------------------------------------ the bead (shared by both frames)
BEAD_TXT = '莫贺延碛'
def draw_bead(lit=1.0):
    """warm-gold glass bead with 「莫贺延碛」 written round its equator (spherical warp)"""
    R = BEAD_R
    sl, xx, yy = grid(CX - R - 4, CY - R - 4, CX + R + 4, CY + R + 4)
    ox, oy = (xx - CX) / R, (CY - yy) / R          # y up
    d = np.sqrt(ox * ox + oy * oy)
    cov = np.clip((R - d * R) * S + 0.5, 0, 1)
    body = L((120, 52, 12)) * (0.85 + 0.35 * (1 - d * d))[..., None]
    body = body + L((255, 176, 80)) * (1.25 * np.exp(-d * d / 0.30))[..., None]
    rimw = sstep(0.80, 0.985, d) * (1 - sstep(0.985, 1.0, d))
    body = body + L((255, 214, 150)) * (0.9 * rimw)[..., None]
    sp = np.exp(-((ox + 0.36) ** 2 + (oy - 0.42) ** 2) / (2 * 0.10 ** 2))
    body = body + L((255, 250, 236)) * (2.6 * sp)[..., None]
    ang = np.arctan2(oy, ox)
    cres = np.exp(-((d - 0.70) / 0.12) ** 2) * np.clip(np.cos(ang + math.pi / 4), 0, 1) ** 2
    body = body + L((255, 196, 110)) * (0.55 * cres)[..., None]
    comp(sl, body, cov)
    # text: flat patch -> sphere (orthographic: x = R cos(b) sin(l), y = R sin(b))
    size = 31
    f = font(SERIF, size * S)
    track = 0.10 * size * S
    dt = ImageDraw.Draw(Image.new('L', (8, 8)))
    ws = [dt.textlength(ch, font=f) for ch in BEAD_TXT]
    tw = sum(ws) + track * (len(ws) - 1)
    pw, ph = int(tw + 4 * size * S), int(size * S * 3)
    pim = Image.new('L', (pw, ph), 0)
    dr = ImageDraw.Draw(pim)
    x = pw / 2 - tw / 2
    for ch, w_ in zip(BEAD_TXT, ws):
        dr.text((x + w_ / 2, ph / 2 + 0.04 * size * S), ch, font=f, fill=255, anchor='mm'); x += w_ + track
    pa = np.asarray(pim, np.float32) / 255.0
    # inverse warp over the bead box (S px)
    bx, by = ox * R, oy * R                       # final px, y up
    sb = np.clip(by / R, -0.999, 0.999)
    beta = np.arcsin(sb)
    cb = np.maximum(np.cos(beta), 1e-3)
    sl_ = np.clip(bx / (R * cb), -1.0, 1.0)
    lam = np.arcsin(sl_)
    u = (lam * R) * S + pw / 2 - 0.5; v = (-beta * R) * S + ph / 2 - 0.5
    front = (np.abs(bx / (R * cb)) < 1.0) & (d < 1.0)
    ta = cv2.remap(pa, u.astype(np.float32), v.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT) * front * cov
    limb = np.clip(np.cos(lam), 0, 1) ** 0.6       # fade a little toward the limb
    ta = ta * limb
    glow = cv2.GaussianBlur(ta, (0, 0), 3.2 * S)
    ink = cv2.GaussianBlur(ta, (0, 0), 1.4 * S)
    img[sl] *= (1 - np.clip(ink * 0.55, 0, 0.8))[..., None]
    img[sl] += (glow * 0.9 * lit)[..., None] * L((255, 170, 70))
    comp(sl, L('#FFF1D2') * (2.2 + 1.6 * lit), ta * (0.75 + 0.25 * lit))
    add_em(sl, (glow * 0.8 * lit)[..., None] * L((255, 190, 100)))
    # bead glow
    blob(CX, CY, R * 0.75, L((255, 176, 84)), 0.70)
    blob(CX, CY, R * 1.5, L((255, 150, 60)), 0.12)

def gold_line(lay_img, p0, p1, w, col, n=None):
    """AA line on an S-res float image (final px coords)"""
    m = np.zeros((HS, WS), np.uint8)
    cv2.line(m, (int(round(p0[0] * S * 16)), int(round(p0[1] * S * 16))), (int(round(p1[0] * S * 16)), int(round(p1[1] * S * 16))),
             255, max(1, int(round(w * S))), cv2.LINE_AA, 4)
    a = m.astype(np.float32) / 255.0
    lay_img += a[..., None] * col
    return a

def star_sprite(lay, x, y, col, amp=1.0, spikes=44.0, ang=12.0, core=1.4, halo=7.0):
    blob(x, y, core, col * amp * 6.0, 1.0, target=lay)
    blob(x, y, halo, col * amp * 0.5, 1.0, target=lay)
    if spikes > 0:
        for k in range(4):
            a = math.radians(ang + 90 * k)
            n = 40
            for i in range(1, n):
                t_ = i / n
                blob(x + math.cos(a) * spikes * t_, y - math.sin(a) * spikes * t_, 0.9, col * amp * 1.6 * (1 - t_) ** 2, 1.0, target=lay)

# ================================================================== F9 · 0:59.2 破水
HD = 1.2                                       # camera depth below the surface (m)
RIM = FPX * math.tan(math.asin(1 / NW))        # Snell window radius, final px (≈ 862)
if V1:
    MOON = (75.0, 166.0, 1.95)                 # air zenith, azimuth (screen polar: 0 right, 90 up), angular radius (deg)
    ST2 = (27.0, 128.0); ST7 = (30.5, 58.0)    # #02 / #07: air zenith, azimuth
    Z_HOLE, Z_CB = 40.0, 66.0                  # cloud-well mouth / where the cloud deck ends (air zenith, deg)
else:
    # r28, from the previz at 59.2 s (m28.py; the camera looks straight up, 1.2 m under the bead, heading -7 deg: screen up = away
    # from the moon).  The mouth is where the moon beam leaves the cloud base: 94.7 m off the axis at polar 78 deg, 362 m up, 89.7 m
    # radius (air zenith 14.7 deg, ~13 deg wide); the cloud base is an annulus round it out to ~3x the mouth, ragged; #02 / #07 are
    # where 56-58 s's threads point, outside the mouth; the 15 deg moon is below the frame.
    MOON = (75.0, 277.0, 1.95)
    ST2 = (24.8, 248.8); ST7 = (37.0, 298.4)
    Z_HOLE, Z_CB = 14.7, 45.0                  # (only for the readout / star scatter: the geometry below is the deck plane's)
    H_DECK = 361.0 + HD                        # the cloud base above the lens (m)
    MOUTH_XY = (94.7 * math.cos(math.radians(78.2)), 94.7 * math.sin(math.radians(78.2)))   # m, screen axes (x right, y up)
    R_MOUTH, R_DECK = 89.7, 269.0

def za_to_r(za):
    s = math.sin(math.radians(za)) / NW; return FPX * s / math.sqrt(1 - s * s)
def dir_px(za, az):
    r = za_to_r(za); return CX + r * math.cos(math.radians(az)), CY - r * math.sin(math.radians(az))

def fwd(X, Y, t):
    """points above the water (X, Y horizontal m from the camera axis, t m above the surface) -> flat-surface screen px"""
    X, Y, t = (np.asarray(v, np.float64) for v in (X, Y, t))
    rho = np.hypot(X, Y); lo = np.zeros_like(rho); hi = rho.copy()
    for _ in range(48):
        s = (lo + hi) / 2
        g = NW * np.sin(np.arctan2(s, HD)) - np.sin(np.arctan2(rho - s, np.maximum(t, 1e-9)))
        hi = np.where(g > 0, s, hi); lo = np.where(g > 0, lo, s)
    r = FPX * (lo + hi) / 2 / HD
    a = np.arctan2(Y, X)
    return CX + r * np.cos(a), CY - r * np.sin(a)

def surf_px(X, Y):
    return CX + FPX * np.asarray(X) / HD, CY - FPX * np.asarray(Y) / HD

if V1:
    LEAF = dict(X=1.0, Y=-0.62, t=0.28, R=0.44)    # 「玄奘」立叶 (raised leaf) — the bead grazes it right after the breach
    FLOWER = dict(X=-1.0, Y=-0.30, t=0.30, R=0.18) # its pink lotus; the golden seedpod lights up at 59.2-60.6
    PADS = [(1.22, 0.74, 0.26), (-1.26, 0.70, 0.25), (-1.30, -0.72, 0.27), (1.28, -0.70, 0.25), (1.43, -0.06, 0.21), (-1.45, 0.02, 0.2)]
else:
    # r28: the previz's leaves round the breach point (scene.json, within 3.1 m; screen axes, m), the 1.05 m standing 「玄奘」 leaf;
    # the lotus is not in the previz: 1.7 m off the leaf's centre like F7 / F8w, enlarged as in round 25; its bearing is this shot's
    # (as F8w / F8m moved theirs): F7's side (toward the moon) is below the frame, the lens side is under the subtitle, so above the leaf
    LEAF = dict(X=0.90, Y=-2.11, t=1.05, R=1.03)
    FLOWER = dict(X=0.90, Y=-0.41, t=0.30, R=0.29)
    PADS = [(-1.54, 0.79, 0.77), (1.55, -1.00, 0.83), (-2.06, 0.05, 0.57), (2.17, -0.84, 0.72), (-2.26, 1.01, 0.69), (-2.02, 1.54, 0.61),
            (-1.65, 2.11, 0.90), (2.67, -1.09, 0.90), (2.14, 1.95, 0.68), (-1.72, -2.34, 0.83), (0.81, 2.85, 0.84), (-0.12, -2.98, 0.59),
            (-2.17, 2.15, 0.84)]

def sky_layer():
    """night sky above the pond in 'flat-surface' screen coordinates (what a calm surface would show)"""
    SKY = np.zeros((HS, WS, 3), np.float32)
    nh, nc, nr = ang_noise(5, 3, 11), ang_noise(6, 2, 7), ang_noise(7, 4, 16, 0.8)
    big = tile_sampler(512, 4.0, 21, 320.0); det = tile_sampler(512, 3.7, 22, 140.0)
    gas = tile_sampler(512, 3.2, 23, 260.0); gas2 = tile_sampler(512, 3.2, 24, 110.0)
    zm, am, mr = MOON
    zmr, amr = math.radians(zm), math.radians(am)
    TEAL_C, GREY_C = L((120, 205, 215)), L((150, 168, 205))
    CH = 256
    for y0 in range(0, HS, CH):
        y1 = min(HS, y0 + CH)
        px, py = polar_rows(y0, y1)
        r = np.sqrt(px * px + py * py); az = np.arctan2(py, px)
        sn = NW * np.sin(np.arctan(r / FPX))
        za = np.arcsin(np.clip(sn, 0, 0.99999)); zad = np.degrees(za)
        tz = np.tan(np.minimum(za, math.radians(89.0)))
        cxm, cym = 100.0 * tz * np.cos(az), 100.0 * tz * np.sin(az)       # cloud base at 100 m
        if V1:
            zh = Z_HOLE + 2.2 * nh(az); zc = Z_CB + 2.6 * nc(az)
        else:
            # r28: the rays hit the cloud base H_DECK up; the mouth is off the axis, the deck an annulus round it
            Px, Py = H_DECK * tz * np.cos(az), H_DECK * tz * np.sin(az)
            dmx, dmy = Px - MOUTH_XY[0], Py - MOUTH_XY[1]
            dm = np.sqrt(dmx * dmx + dmy * dmy); am_ = np.arctan2(dmy, dmx)
            rim_r = R_MOUTH * (1 + 0.035 * nh(am_))
            ne = ang_noise(8, 6, 24, 0.7)
            out_r = R_DECK * (0.80 + 0.26 * np.clip(0.5 + 0.5 * nc(am_), 0, 1) + 0.07 * ne(am_))   # (the previz: solid to 0.8 R, gone by R)
        # --- nebula seen through the top of the cloud well
        g1 = gas(cxm * 3, cym * 3); g2 = gas2(cxm * 3, cym * 3)
        neb = L((34, 20, 84)) + L((150, 90, 225)) * (0.20 * np.clip(g1 + 0.2, 0, None) ** 1.5)[..., None] \
            + L((225, 110, 190)) * (0.10 * np.clip(g2 - 0.3, 0, None) ** 2)[..., None]
        # --- cloud base: soft lumps, teal-tinted by the pond near the well, silver-blue farther out, side-lit by the low moon
        if V1: bv, bgx, bgy = big(cxm, cym, grad=True); dv = det(cxm, cym)
        else: bv, bgx, bgy = big(Px * 0.8, Py * 0.8, grad=True); dv = det(Px * 0.8, Py * 0.8)    # r28: the real cloud base (362 m up)
        v = np.clip(0.5 + 0.34 * bv, 0, 1)
        billow = 1 - np.clip(np.abs(dv), 0, 1.5) / 1.5                # puffy lumps with darker creases
        side = np.clip((bgx * math.cos(amr) + bgy * math.sin(amr)) * 25.0, -1, 1)
        nearm = (np.cos(az - amr) * 0.5 + 0.5) ** 3
        gapedge_w = 0.12
        if V1:
            thr = 0.16 + 0.56 * sstep(zc - 15, zc, zad)              # the deck breaks up toward its outer edge
            tint = sstep(Z_HOLE, Z_CB - 4, zad)[..., None]
            moonside = sstep(Z_CB - 22, Z_CB, zad)
        else:
            thr = -0.25 + 1.25 * sstep(out_r - 85, out_r + 10, dm)   # solid (the previz's deck), torn only toward its edge
            pond = np.exp(-(np.sqrt(Px * Px + Py * Py) / 170.0) ** 2)  # the pond under the lens lights it from below (teal)
            tint = (1 - pond)[..., None]
            moonside = sstep(out_r - 90, out_r, dm)
        cov = sstep(thr - 0.10, thr + 0.10, v)
        gapedge = np.exp(-((v - thr) / gapedge_w) ** 2)            # darker rims where the deck breaks up
        if V1:
            ccol = L((164, 190, 222)) * (1 - tint) + L((182, 184, 224)) * tint
            bright = (0.10 + 0.12 * v + 0.05 * side * v + 0.26 * nearm * moonside) * (1 - 0.35 * gapedge) * (0.78 + 0.30 * billow)
            cloud = ccol * bright[..., None]
        else:
            # r28: the previz's cloud base (#5E6390, teal over the pond): a dark slate-violet ceiling, silvered on the moon side
            bright = (0.35 + 0.30 * v + 0.12 * side * v) * (1 - 0.30 * gapedge) * (0.82 + 0.25 * billow) * (1 - 0.45 * sstep(out_r - 150, out_r, dm))
            cloud = L((92, 100, 148)) * bright[..., None] + L((205, 212, 232)) * (0.06 * nearm * moonside * (0.5 + 0.5 * billow))[..., None]
            cloud = cloud + L((58, 150, 160)) * (0.20 * pond * (0.6 + 0.4 * v))[..., None]
            cloud = cloud + L((190, 140, 240)) * (0.10 * np.exp(-((dm - rim_r) / 22.0) ** 2) * (0.7 + 0.3 * billow))[..., None]
        # the well's inner walls (inside the mouth), lit purple from the nebula above: brightest at the top
        if V1:
            inner = zh - 5.5
            m_neb = sstep(inner + 0.6, inner - 0.6, zad)
            m_wall = (1 - m_neb) * sstep(zh + 0.4, zh - 0.4, zad)
            fw = np.clip((zad - inner) / 5.5, 0, 1)
        else:
            inner = rim_r * 0.86
            m_neb = sstep(inner + 2.0, inner - 2.0, dm)
            m_wall = (1 - m_neb) * sstep(rim_r + 1.5, rim_r - 1.5, dm)
            fw = np.clip((dm - inner) / (rim_r - inner), 0, 1)
        wall_col = L((200, 140, 240)) * ((0.36 - 0.26 * fw) * (0.70 + 0.45 * billow) * (0.85 + 0.3 * v))[..., None]
        # --- clear band under the deck: moonlit night sky
        gam = np.degrees(np.arccos(np.clip(np.sin(za) * math.sin(zmr) * np.cos(az - amr) + np.cos(za) * math.cos(zmr), -1, 1)))
        clear = L((30, 38, 82)) * (0.8 + 0.6 * sstep(72, 90, zad))[..., None] + L((210, 210, 228)) * (0.22 * np.exp(-gam / 8.0) + 0.05 * np.exp(-gam / 26.0))[..., None] \
            + L((120, 150, 205)) * (0.10 * sstep(78, 88.5, zad) * (0.6 + 0.4 * nearm))[..., None]     # horizon glow: the window's bright rim
        moon = sstep(mr + 0.10, mr - 0.10, gam)
        maria = 0.88 + 0.12 * det(cxm * 9, cym * 9)
        # --- ridge silhouette at the very rim (dunes; compressed into a thin ring)
        e = 1.4 + 2.6 * (0.5 + 0.5 * nr(az))
        ridge = sstep(90.0 - e - 0.25, 90.0 - e + 0.25, zad)
        # --- assemble
        if V1:
            deck = (1 - m_neb - m_wall) * (1 - sstep(zc - 0.5, zc + 0.5, zad))
        else:
            din = 1 - sstep(out_r, out_r + 40.0, dm)
            # beyond it the cloud sea thins into scattered lumps, fewer toward the horizon (dim: the edge darkening above)
            v2_ = np.clip(0.5 + 0.34 * big(Px * 1.7 + 410.0, Py * 1.7 - 230.0), 0, 1)
            thr2 = 0.72 + 0.45 * sstep(out_r, 2.0 * out_r, dm)
            cov = cov * din + sstep(thr2 - 0.07, thr2 + 0.07, v2_) * (1 - din) * 0.70
            deck = (1 - m_neb - m_wall) * (zad < 88.5)
        cd = (cov * deck)[..., None]
        col = neb * m_neb[..., None] + wall_col * m_wall[..., None] + cloud * cd + clear * (1 - m_neb - m_wall - cov * deck)[..., None]
        col = col * (1 - moon[..., None]) + L((255, 247, 228)) * (6.5 * maria * moon)[..., None]
        col = col * (1 - ridge[..., None]) + L((10, 8, 20)) * ridge[..., None]
        SKY[y0:y1] = col
    # stars through the hole (and a few in the clear band)
    n = 900
    if V1:
        rr = np.sqrt(rng.uniform(0, 1, n)) * za_to_r(Z_HOLE - 5.5); aa = rng.uniform(0, 2 * np.pi, n)
    else:   # inside the mouth: points in the cloud-base plane -> directions -> flat-surface px
        q = np.sqrt(rng.uniform(0, 1, n)) * R_MOUTH * 0.84; b_ = rng.uniform(0, 2 * np.pi, n)
        qx, qy = MOUTH_XY[0] + q * np.cos(b_), MOUTH_XY[1] + q * np.sin(b_)
        aa = np.arctan2(qy, qx); rr = np.array([za_to_r(math.degrees(math.atan(math.hypot(a_, c_) / H_DECK))) for a_, c_ in zip(qx, qy)])
    pts = np.stack([CX + rr * np.cos(aa), CY - rr * np.sin(aa)], 1)
    amp = rng.pareto(1.8, n) * 0.06 + 0.02
    cols = np.array([L((230, 225, 255)), L((190, 200, 255)), L((255, 230, 210)), L((220, 190, 255))])[rng.integers(0, 4, n)]
    lay = splat_layer(pts, amp, cols, 0.75)
    n2 = 140
    zz = rng.uniform(Z_CB + 3, 86, n2); aa2 = rng.uniform(0, 2 * np.pi, n2)
    if not V1:   # only where the deck does not cover (outside ~R_DECK of the mouth)
        hx, hy = H_DECK * np.tan(np.radians(zz)) * np.cos(aa2), H_DECK * np.tan(np.radians(zz)) * np.sin(aa2)
        keep = np.hypot(hx - MOUTH_XY[0], hy - MOUTH_XY[1]) > R_DECK * 0.95
        zz, aa2 = zz[keep], aa2[keep]; n2 = int(keep.sum())
    rr2 = np.array([za_to_r(z) for z in zz])
    pts2 = np.stack([CX + rr2 * np.cos(aa2), CY - rr2 * np.sin(aa2)], 1)
    lay += splat_layer(pts2, rng.pareto(2.0, n2) * 0.04 + 0.015, np.repeat(L((220, 225, 255))[None], n2, 0), 0.7)
    SKY += lay; del lay
    return SKY

def draw_raised(SKY):
    """the 「玄奘」 raised leaf + its lotus flower, seen from below through the window (flat mapping, warped later)"""
    out = {}
    # ---- leaf
    lf = LEAF
    th = np.linspace(0, 2 * np.pi, 361)
    wav = 1 + 0.035 * np.sin(7 * th + 0.6) + 0.02 * np.sin(13 * th + 1.9)
    ex, ey = lf['X'] + lf['R'] * wav * np.cos(th), lf['Y'] + lf['R'] * wav * np.sin(th)
    qx, qy = fwd(ex, ey, lf['t'] + 0.07)
    m = Image.new('L', (WS, HS), 0); dm = ImageDraw.Draw(m)
    dm.polygon([(x * S, y * S) for x, y in zip(qx, qy)], fill=255)
    ma = cv2.GaussianBlur(np.asarray(m, np.float32) / 255.0, (0, 0), 0.6 * S)
    cxp, cyp = fwd(lf['X'], lf['Y'], lf['t'])
    out['leaf'] = (float(cxp), float(cyp))
    # underside: dark teal-green lit by the pond's glow from below, veins catch it
    yy, xx = np.mgrid[0:HS, 0:WS].astype(np.float32)
    dd = np.sqrt(((xx + 0.5) / S - cxp) ** 2 + ((yy + 0.5) / S - cyp) ** 2)
    rad_edge = np.max(np.hypot(qx - cxp, qy - cyp))
    base = L((14, 40, 36)) * (0.75 + 0.5 * np.clip(dd / rad_edge, 0, 1))[..., None]
    comp((slice(None), slice(None)), base, ma, dst=SKY)
    del dd, xx, yy
    vein = Image.new('L', (WS, HS), 0); dv = ImageDraw.Draw(vein)
    for k in range(18):
        a = 2 * np.pi * k / 18 + 0.1
        ts = np.linspace(0.04, 0.97, 24)
        vx, vy = fwd(lf['X'] + lf['R'] * ts * np.cos(a), lf['Y'] + lf['R'] * ts * np.sin(a), lf['t'] + 0.07 * ts ** 2)
        dv.line([(x * S, y * S) for x, y in zip(vx, vy)], fill=255, width=max(1, int(1.6 * S)))
    va = cv2.GaussianBlur(np.asarray(vein, np.float32) / 255.0, (0, 0), 0.7 * S) * ma
    SKY += va[..., None] * L((40, 96, 84)) * 0.6
    # moonlit rim on the side facing the moon (upper-left)
    am = math.radians(MOON[1])
    facing = np.clip(np.cos(th - am), 0, 1) ** 1.5
    rim = Image.new('L', (WS, HS), 0); dr = ImageDraw.Draw(rim)
    for i in range(len(th) - 1):
        v = int(255 * facing[i])
        if v > 4: dr.line([(qx[i] * S, qy[i] * S), (qx[i + 1] * S, qy[i + 1] * S)], fill=v, width=max(1, int(2.2 * S)))
    ra = cv2.GaussianBlur(np.asarray(rim, np.float32) / 255.0, (0, 0), 0.8 * S)
    SKY += ra[..., None] * L((205, 222, 240)) * 0.55
    # stem above the water: surface -> leaf centre
    ts = np.linspace(0, 1, 30)
    sx, sy = fwd(np.full_like(ts, lf['X']), np.full_like(ts, lf['Y']), ts * lf['t'])
    st = Image.new('L', (WS, HS), 0); ds = ImageDraw.Draw(st)
    for i in range(len(ts) - 1):
        wpx = (15 - 7 * ts[i]) * S
        ds.line([(sx[i] * S, sy[i] * S), (sx[i + 1] * S, sy[i + 1] * S)], fill=255, width=max(1, int(wpx)))
    sa = cv2.GaussianBlur(np.asarray(st, np.float32) / 255.0, (0, 0), 0.7 * S) * (1 - ma)
    comp((slice(None), slice(None)), L((10, 26, 22)), sa, dst=SKY)
    out['leaf_surf'] = (float(sx[0]), float(sy[0]))
    # ---- flower: 12 outer petals + 8 inner, pink, lit from inside by the golden seedpod
    fl = FLOWER
    fcx, fcy = fwd(fl['X'], fl['Y'], fl['t'])
    out['flower'] = (float(fcx), float(fcy))
    pet = np.zeros((HS, WS), np.float32)
    outl = Image.new('L', (WS, HS), 0); do = ImageDraw.Draw(outl)
    for ring, (npet, ln, wd, lift, off) in enumerate(((12, 1.0, 0.36, 0.10, 0.0), (8, 0.74, 0.42, 0.14, 0.4))):
        for k in range(npet):
            a = 2 * np.pi * k / npet + off + rng.uniform(-0.08, 0.08)
            u = np.linspace(0, 1, 26)
            half = wd * np.sin(np.pi * np.clip(u, 0, 1)) ** 0.8 * fl['R']
            px_l, px_r = [], []
            for uu, hw in zip(u, half):
                cxx = fl['X'] + fl['R'] * ln * uu * np.cos(a); cyy = fl['Y'] + fl['R'] * ln * uu * np.sin(a)
                nx_, ny_ = -np.sin(a), np.cos(a)
                px_l.append((cxx + nx_ * hw, cyy + ny_ * hw)); px_r.append((cxx - nx_ * hw, cyy - ny_ * hw))
            pts = px_l + px_r[::-1]
            ax_, ay_ = np.array([p[0] for p in pts]), np.array([p[1] for p in pts])
            tz_ = fl['t'] + lift * np.hypot(ax_ - fl['X'], ay_ - fl['Y']) / fl['R']
            qx2, qy2 = fwd(ax_, ay_, tz_)
            poly_ = [(x * S, y * S) for x, y in zip(qx2, qy2)]
            pm = Image.new('L', (WS, HS), 0)
            ImageDraw.Draw(pm).polygon(poly_, fill=255)
            pa = np.asarray(pm, np.float32) / 255.0
            pet = np.maximum(pet, pa * (0.8 + 0.2 * ring))
            do.line(poly_ + [poly_[0]], fill=255, width=max(1, int(1.1 * S)))
    pet = cv2.GaussianBlur(pet, (0, 0), 0.6 * S)
    oa = cv2.GaussianBlur(np.asarray(outl, np.float32) / 255.0, (0, 0), 0.6 * S)
    yy, xx = np.mgrid[0:HS, 0:WS].astype(np.float32)
    dd = np.sqrt(((xx + 0.5) / S - fcx) ** 2 + ((yy + 0.5) / S - fcy) ** 2)
    del xx, yy
    rad_f = 70.0
    inner = np.exp(-(dd / (rad_f * 0.45)) ** 2)
    pcol = L((240, 128, 172)) * (0.16 + 0.10 * np.clip(dd / rad_f, 0, 1))[..., None] + L((255, 170, 120)) * (0.14 * inner)[..., None] + L((255, 200, 90)) * (0.22 * inner ** 3)[..., None]
    pcol = pcol * (1 - 0.55 * oa)[..., None]
    comp((slice(None), slice(None)), pcol, np.clip(pet * 1.1, 0, 1), dst=SKY)
    # calyx + flower stem
    ts = np.linspace(0, 1, 24)
    sx, sy = fwd(np.full_like(ts, fl['X']), np.full_like(ts, fl['Y']), ts * fl['t'])
    st = Image.new('L', (WS, HS), 0); ds = ImageDraw.Draw(st)
    for i in range(len(ts) - 1):
        ds.line([(sx[i] * S, sy[i] * S), (sx[i + 1] * S, sy[i + 1] * S)], fill=255, width=max(1, int((10 - 4 * ts[i]) * S)))
    sa = cv2.GaussianBlur(np.asarray(st, np.float32) / 255.0, (0, 0), 0.7 * S) * (1 - np.clip(pet * 1.1, 0, 1))
    comp((slice(None), slice(None)), L((12, 30, 22)), sa, dst=SKY)
    out['flower_surf'] = (float(sx[0]), float(sy[0]))
    out['seedpod_glow'] = (float(fcx), float(fcy))
    return out

def draw_threads(SKY):
    """two gold threads: bead -> #02, #07 (radial lines in the flat mapping, so exact for a calm surface)"""
    p2, p7 = dir_px(*ST2), dir_px(*ST7)
    col = L((255, 196, 96)) * 1.9
    a_sum = np.zeros((HS, WS), np.float32)
    for p in (p2, p7):
        v = np.array(p) - np.array((CX, CY)); v /= np.linalg.norm(v)
        a_sum += gold_line(SKY, (CX + v[0] * BEAD_R * 0.9, CY + v[1] * BEAD_R * 0.9), p, 2.0, col)
    g = cv2.GaussianBlur(a_sum, (0, 0), 3.0 * S)
    SKY += g[..., None] * L((255, 170, 70)) * 0.9
    for p, amp in ((p2, 1.0), (p7, 0.9)):
        star_sprite(SKY, p[0], p[1], L((255, 196, 104)), amp, spikes=46, ang=14)
    return p2, p7

def ripple_grad(X, Y, wind):
    rho = np.sqrt(X * X + Y * Y) + 1e-6
    k = 2 * math.pi / 0.115
    A = 0.00045 * np.exp(-((rho - 0.46) / 0.30) ** 2) * np.sqrt(0.46 / np.maximum(rho, 0.1)) + 0.0008 * np.exp(-((rho - 0.27) / 0.06) ** 2)
    de = A * k * np.cos(k * (rho - 0.20))
    dome = 0.034 * np.exp(-(rho / 0.21) ** 2)
    de += -2 * rho / 0.21 ** 2 * dome
    gx, gy = de * X / rho, de * Y / rho
    _, wx, wy = wind(X, Y, grad=True)
    return gx + wx, gy + wy

def window_pass(SKY):
    """per pixel: camera ray -> rippled surface -> refract (or TIR) -> sample the flat sky; Fresnel, water tint, in-scatter"""
    wind0 = tile_sampler(512, 4.2, 31, 4.0)
    # calibrate wind slope to ~0.022 rad rms
    _, gx_, gy_ = wind0(np.random.default_rng(1).uniform(0, 2.6, 4000).astype(np.float32)[None], np.random.default_rng(2).uniform(0, 2.6, 4000).astype(np.float32)[None], grad=True)
    ks = 0.007 / (np.sqrt((gx_ ** 2 + gy_ ** 2).mean()) + 1e-9)
    def wind(x, y, grad=True):
        v, a, b = wind0(x, y, grad=True); return v, a * ks, b * ks
    TEAL = L((40, 150, 160))
    shim0 = tile_sampler(512, 3.2, 33, 1.6); shim = lambda x, y: shim0(x, y)
    shim20 = tile_sampler(256, 2.0, 34, 3.0); shim2 = lambda x, y: shim20(x, y)
    rays = ang_noise(35, 20, 90, 0.5)
    absorb = np.array([0.24, 0.07, 0.06], np.float32)
    CH = 216
    for y0 in range(0, HS, CH):
        y1 = min(HS, y0 + CH)
        px, py = polar_rows(y0, y1)
        dx, dy = px / FPX, py / FPX
        X, Y = HD * dx, HD * dy
        gx, gy = ripple_grad(X, Y, wind)
        nn = np.sqrt(gx * gx + gy * gy + 1)
        Nx, Ny, Nz = -gx / nn, -gy / nn, 1 / nn
        dn = np.sqrt(dx * dx + dy * dy + 1)
        ddx, ddy, ddz = dx / dn, dy / dn, 1 / dn
        ci = ddx * Nx + ddy * Ny + ddz * Nz
        s2 = NW * NW * (1 - ci * ci)
        tir = s2 >= 1
        ct = np.sqrt(np.clip(1 - s2, 0, 1))
        kk = NW * ci - ct
        tx, ty, tz = NW * ddx - kk * Nx, NW * ddy - kk * Ny, NW * ddz - kk * Nz
        tl = np.sqrt(tx * tx + ty * ty + tz * tz) + 1e-9
        za = np.arccos(np.clip(tz / tl, -1, 1)); az = np.arctan2(ty, tx)
        sn = np.clip(np.sin(za) / NW, 0, 0.99999)
        rf = FPX * sn / np.sqrt(1 - sn * sn)
        u = (CX + rf * np.cos(az)) * S - 0.5; v = (CY - rf * np.sin(az)) * S - 0.5
        win = cv2.remap(SKY, u.astype(np.float32), v.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        rs = ((NW * ci - ct) / (NW * ci + ct + 1e-9)) ** 2; rp = ((NW * ct - ci) / (NW * ct + ci + 1e-9)) ** 2
        Rf = np.where(tir, 1.0, 0.5 * (rs + rp)).astype(np.float32)
        # reflected ray (down into the pond): brighter toward grazing
        rz = ddz - 2 * ci * Nz
        g = np.clip(1 + rz, 0, 1)
        env = TEAL * (0.006 + 0.030 * g ** 3)[..., None]
        path = HD * dn
        Tw = np.exp(-absorb[None, None, :] * path[..., None])
        r = np.sqrt(px * px + py * py)
        insc = TEAL * (0.016 * (path / HD) + 0.022 * np.exp(-np.maximum(r - RIM, 0) / 70.0) * (r > RIM * 0.985))[..., None]
        col = (1 - Rf)[..., None] * win * Tw + Rf[..., None] * env * Tw + insc
        # chromatic fringe right at the window edge
        fr = np.exp(-((r - RIM + 3) / 4.0) ** 2)
        col += fr[..., None] * L((120, 200, 255)) * 0.025
        # the surface itself: a faint network of bright ripple edges (zero crossings of the wind swell)
        hv = shim(X, Y)
        net = np.exp(-(hv / 0.10) ** 2) * (0.5 + 0.5 * np.clip(shim2(X, Y), -1, 1))
        col += (net * 0.030 * (1 - Rf) + net * 0.010)[..., None] * L((190, 235, 240))
        # light shafts hanging under the window: seen from below they fan out from it
        aa = np.arctan2(py, px)
        ray = np.clip(rays(aa), 0, None) ** 3
        col += (ray * 0.020 * np.exp(-np.maximum(r - RIM * 0.8, 0) / 260.0) * sstep(RIM * 0.45, RIM * 0.9, r))[..., None] * L((150, 220, 225))
        img[y0:y1] = col

def draw_pads():
    am = math.radians(MOON[1])
    out = []
    for i, (X, Y, Rp) in enumerate(PADS):
        cx, cy = surf_px(X, Y); rp = FPX * Rp / HD
        out.append((float(cx), float(cy), float(rp)))
        sl, xx, yy = grid(cx - rp - 6, cy - rp - 6, cx + rp + 6, cy + rp + 6)
        if xx.size == 0: continue
        ox, oy = xx - cx, cy - yy
        d = np.sqrt(ox * ox + oy * oy); a = np.arctan2(oy, ox)
        wv = 1 + 0.03 * np.sin(6 * a + i) + 0.015 * np.sin(11 * a + 2 * i)
        cov = np.clip((rp * wv - d) * S + 0.5, 0, 1)
        if cov.max() <= 0: continue
        rr_ = np.sqrt((xx - CX) ** 2 + (yy - CY) ** 2)
        inwin = sstep(RIM + 10, RIM - 30, rr_)
        veins = np.clip(np.cos(a * 11 + i) * 6 - 5, 0, 1) * sstep(0.1, 0.4, d / rp)
        base = L((10, 30, 26)) * (0.55 + 0.45 * inwin)[..., None] + L((40, 100, 70)) * (0.05 * inwin * (1 - veins) * sstep(0.2, 1.0, d / rp))[..., None]
        comp(sl, base, cov)
        edge = np.exp(-((d - rp * wv + 1.5) / 1.6) ** 2) * (0.4 + 0.6 * np.clip(np.cos(a - am), 0, 1))
        img[sl] += (edge * (0.35 + 0.65 * inwin))[..., None] * L((150, 215, 220)) * 0.22
    return out

def draw_stems(stems):
    """stems as radial wedges: a vertical stem at horizontal distance rho seen from straight below has a constant angular width"""
    lay = np.zeros((HS, WS, 3), np.float32); al = np.zeros((HS, WS), np.float32)
    CH = 270
    am = math.radians(MOON[1])
    for y0 in range(0, HS, CH):
        y1 = min(HS, y0 + CH)
        px, py = polar_rows(y0, y1)
        r = np.sqrt(px * px + py * py); a = np.arctan2(py, px)
        for (X, Y, w, ztop) in stems:
            rho = math.hypot(X, Y); phi = math.atan2(Y, X)
            hw = math.asin(min(0.99, w / rho))
            rin = FPX * rho / ztop
            da = np.angle(np.exp(1j * (a - phi)))
            covr = np.clip((hw - np.abs(da)) * r * S + 0.5, 0, 1) * np.clip((r - rin) * S * 0.5 + 0.5, 0, 1)
            if covr.max() <= 0: continue
            z = FPX * rho / np.maximum(r, 1)
            dist = np.sqrt(rho * rho + z * z)
            fog = 1 - np.exp(-dist / 2.6)
            lit = np.clip(da / hw, -1, 1) * (1 if math.cos(phi - am + math.pi / 2) > 0 else -1)
            rimc = np.clip(lit, 0, 1) ** 4
            col = L((6, 16, 14)) * (1 - fog)[..., None] + L((40, 150, 160)) * (0.035 * fog)[..., None] + L((120, 200, 200)) * (0.05 * rimc * (1 - fog))[..., None]
            m = covr > al[y0:y1]
            lay[y0:y1][m] = col[m]; al[y0:y1] = np.maximum(al[y0:y1], covr)
    # defocus: near (outer) parts blurrier
    yy, xx = np.mgrid[0:HS, 0:WS].astype(np.float32)
    rr = np.sqrt(((xx + 0.5) / S - CX) ** 2 + ((yy + 0.5) / S - CY) ** 2); del xx, yy
    pre = lay * al[..., None]
    b1 = cv2.GaussianBlur(pre, (0, 0), 2.5 * S); a1 = cv2.GaussianBlur(al, (0, 0), 2.5 * S)
    b2 = cv2.GaussianBlur(pre, (0, 0), 7.0 * S); a2 = cv2.GaussianBlur(al, (0, 0), 7.0 * S)
    t1 = sstep(380, 700, rr); t2 = sstep(750, 1100, rr)
    pre = pre * (1 - t1)[..., None] + (b1 * (1 - t2)[..., None] + b2 * t2[..., None]) * t1[..., None]
    al = al * (1 - t1) + (a1 * (1 - t2) + a2 * t2) * t1
    del b1, b2, a1, a2, rr
    img[:] = img * (1 - al[..., None]) + pre

def draw_motes():
    n = 320
    Z = rng.uniform(0.2, HD - 0.05, n)
    sx = rng.uniform(-1.3, 1.3, n) * Z * (W / 2 / FPX); sy = rng.uniform(-1.3, 1.3, n) * Z * (H / 2 / FPX)
    pts, amps, cols = [], [], []
    for X, Y, z in zip(sx, sy, Z):
        x0, y0 = CX + FPX * X / z, CY - FPX * Y / z
        if not (-20 < x0 < W + 20 and -20 < y0 < H + 20): continue
        pts.append((x0, y0)); amps.append(rng.uniform(0.2, 1.0) * 0.05 * (0.5 + 0.5 * min(1, 0.5 / z))); cols.append(L((170, 230, 235)))
    lay = splat_layer(pts, amps, cols, 0.9)
    lay += cv2.GaussianBlur(lay, (0, 0), 3 * S) * 3.0
    img[:] += lay

def draw_bubbles():
    n = 26
    for i in range(n):
        r_ = rng.uniform(140, 420); a = rng.uniform(0, 2 * np.pi)
        if abs(math.sin(a)) < 0.2 and r_ < 200: continue
        x, y = CX + r_ * math.cos(a), CY - r_ * math.sin(a)
        rb = rng.uniform(2.5, 8.5)
        sl, xx, yy = grid(x - rb - 3, y - rb - 3, x + rb + 3, y + rb + 3)
        d = np.sqrt((xx - x) ** 2 + (yy - y) ** 2)
        ring = np.exp(-((d - rb + 0.6) / 0.9) ** 2) + 0.15 * (d < rb)
        hl = np.exp(-(((xx - x + rb * 0.35) ** 2 + (yy - y + rb * 0.35) ** 2) / (2 * (rb * 0.22) ** 2)))
        img[sl] += (ring * 0.14 + hl * 0.35)[..., None] * L((200, 240, 250))

def draw_burst():
    """the bubble meets the surface and tears open: silvery shell with a torn rim, film shards and a crown of droplets"""
    RB = 124.0
    sl, xx, yy = grid(CX - RB - 60, CY - RB - 60, CX + RB + 60, CY + RB + 60)
    ox, oy = xx - CX, CY - yy
    d = np.sqrt(ox * ox + oy * oy); a = np.arctan2(oy, ox)
    tear = ang_noise(41, 2, 9, 0.9)
    keep = sstep(-0.35, 0.05, tear(a))                      # remaining film
    ragged = RB - 6 - 10 * np.clip(-tear(a * 1.0 + 0.3), 0, 1)
    shell = (np.exp(-((d - RB + 1.5) / 2.4) ** 2) * 1.3 + 0.35 * np.exp(-((d - RB + 10) / 8) ** 2)) * (0.25 + 0.75 * keep)
    film = sstep(ragged - 2, ragged + 2, d) * (1 - sstep(RB - 1, RB + 1, d)) * keep
    irid = 0.5 + 0.5 * np.sin(a * 3 + d * 0.15)
    colr = L((200, 235, 255)) * (1 - irid)[..., None] + L((255, 214, 236)) * irid[..., None]
    img[sl] = img[sl] * (1 - 0.18 * film)[..., None] + (shell * 0.30 + film * 0.06)[..., None] * colr
    # meniscus: the surface pulled up around the bubble
    men = np.exp(-((d - RB - 12) / 5.0) ** 2) * 0.10 + np.exp(-((d - RB - 26) / 9.0) ** 2) * 0.04
    img[sl] += men[..., None] * L((170, 220, 235))
    # shards: a few short curved strips of film flung off the torn edge
    lay = np.zeros((HS, WS), np.float32)
    for k in range(7):
        a0 = rng.uniform(0, 2 * np.pi)
        r0 = RB + rng.uniform(10, 34)
        L_ = rng.uniform(0.05, 0.10)
        pts = [(CX + (r0 + 4 * math.sin(math.pi * t)) * math.cos(a0 + L_ * t), CY - (r0 + 4 * math.sin(math.pi * t)) * math.sin(a0 + L_ * t)) for t in np.linspace(0, 1, 8)]
        for p, q in zip(pts[:-1], pts[1:]):
            cv2.line(lay, (int(p[0] * S * 16), int(p[1] * S * 16)), (int(q[0] * S * 16), int(q[1] * S * 16)), 0.45, max(1, int(1.0 * S)), cv2.LINE_AA, 4)
    # crown: a scalloped sheet right at the torn rim, tapered jets rising out of it, a droplet pinching off each tip
    sl_c, xc, yc = grid(CX - RB - 80, CY - RB - 80, CX + RB + 80, CY + RB + 80)
    dc = np.sqrt((xc - CX) ** 2 + (yc - CY) ** 2); ac = np.arctan2(CY - yc, xc - CX)
    scal = 7 + 5 * ang_noise(43, 6, 22, 0.8)(ac)
    sheet = sstep(RB - 1, RB + 2, dc) * (1 - sstep(RB + scal - 3, RB + scal + 1, dc))
    sheet = sheet * (0.24 + 0.26 * sstep(RB + 1, RB + scal, dc))
    lay[sl_c] += sheet
    del xc, yc, dc, ac, scal, sheet
    drops = []
    nj = 26
    def P(r, a_):
        return (CX + r * math.cos(a_), CY - r * math.sin(a_))
    for j in range(nj):
        a0 = 2 * np.pi * (j + rng.uniform(-0.42, 0.42)) / nj
        l0 = rng.uniform(10, 52) * (0.55 + 0.45 * abs(math.sin(a0 * 2.3 + 1)))
        bend = rng.normal(0, 0.05)
        wb = rng.uniform(4.5, 8.0)
        left, right = [], []
        for t_ in np.linspace(0, 1, 10):
            r_ = RB + 3 + l0 * t_
            aa = a0 + bend * t_ * t_
            w_ = wb * (1 - t_) ** 0.9 + 1.1
            c_ = P(r_, aa)
            px_, py_ = -math.sin(aa), -math.cos(aa)
            left.append((c_[0] + px_ * w_ / 2, c_[1] + py_ * w_ / 2)); right.append((c_[0] - px_ * w_ / 2, c_[1] - py_ * w_ / 2))
        poly = (np.array(left + right[::-1]) * S * 16).astype(np.int32)
        cv2.fillPoly(lay, [poly], 0.62, cv2.LINE_AA, 4)
        r1 = RB + 3 + l0
        sz = rng.uniform(2.8, 4.4)
        x, y = P(r1 + sz * 0.9 + 1.5, a0 + bend)
        cv2.circle(lay, (int(x * S * 16), int(y * S * 16)), int(sz * S * 16 / 2), 1.0, -1, cv2.LINE_AA, 4)
        drops.append((x, y))
        for i in range(rng.integers(0, 3)):
            rr_ = r1 + rng.uniform(24, 100) * (1 + 0.4 * i)
            aa = a0 + bend + rng.normal(0, 0.04)
            sz2 = max(1.4, sz * (0.72 - 0.15 * i))
            x, y = P(rr_, aa); x1, y1 = P(rr_ - 8, aa)
            cv2.line(lay, (int(x1 * S * 16), int(y1 * S * 16)), (int(x * S * 16), int(y * S * 16)), 0.30, max(1, int(sz2 * 0.6 * S)), cv2.LINE_AA, 4)
            cv2.circle(lay, (int(x * S * 16), int(y * S * 16)), int(sz2 * S * 16 / 2), 0.85, -1, cv2.LINE_AA, 4)
            drops.append((x, y))
    lay = cv2.GaussianBlur(lay, (0, 0), 0.6 * S)
    img[:] += lay[..., None] * L((220, 242, 252)) * 0.70
    sl_c, xc, yc = grid(CX - RB - 80, CY - RB - 80, CX + RB + 80, CY + RB + 80)
    wm_ = 1 - sstep(RB + 2, RB + 40, np.sqrt((xc - CX) ** 2 + (yc - CY) ** 2))
    img[sl_c] += (lay[sl_c] * wm_)[..., None] * L((255, 196, 110)) * 0.45
    del xc, yc, wm_
    sm = cv2.resize(lay, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    EM[:] += sm[..., None] * L((200, 235, 250)) * 0.35
    # the bead 'lights up': a thin gold flash ring just outside it
    sl, xx, yy = grid(CX - BEAD_R - 40, CY - BEAD_R - 40, CX + BEAD_R + 40, CY + BEAD_R + 40)
    d = np.sqrt((xx - CX) ** 2 + (yy - CY) ** 2)
    fl_ = np.exp(-((d - BEAD_R - 9) / 3.0) ** 2) * 0.35 + np.exp(-((d - BEAD_R - 9) / 14.0) ** 2) * 0.08
    img[sl] += fl_[..., None] * L((255, 200, 110))
    add_em(sl, (fl_ * 0.5)[..., None] * L((255, 190, 100)))
    return drops

def camp_glint():
    """the cliff-top campfire: a warm point on the squashed ridge, just left of the moon (as in F8w)"""
    nr = ang_noise(7, 4, 16, 0.8)                  # same ridge profile as sky_layer()
    az = MOON[1] + 2.0                             # (r28: with the moon, below the frame)
    e = 1.4 + 2.6 * (0.5 + 0.5 * float(nr(math.radians(az))))
    x, y = dir_px(90.0 - e - 0.35, az)
    if not (-20 < x < W + 20 and -20 < y < H + 20): return (x, y)     # r28: below the frame
    blob(x, y, 1.3, L((255, 196, 120)), 3.0, target='img')
    blob(x, y, 4.5, L((255, 150, 60)), 0.25, target='img')
    blob(x, y, 6.0, L((255, 160, 70)), 0.5)
    return (x, y)

def build_breach():
    info = {'which': 'breach', 'bead': (CX, CY), 'bead_r': BEAD_R, 'rim': RIM, 'hole_r': za_to_r(Z_HOLE), 'deck_r': za_to_r(Z_CB), 'v1': V1}
    if not V1:
        info['mouth'] = dir_px(math.degrees(math.atan(math.hypot(*MOUTH_XY) / H_DECK)), 78.2)
        info['mouth_top'] = dir_px(math.degrees(math.atan((math.hypot(*MOUTH_XY) + R_MOUTH) / H_DECK)), 78.2)
    SKY = sky_layer(); print('sky %.1fs' % (time.time() - t0), flush=True)
    if V1:
        info.update(draw_raised(SKY)); print('raised %.1fs' % (time.time() - t0), flush=True)
        p2, p7 = draw_threads(SKY); info['star2'], info['star7'] = p2, p7
    else:   # r28: the standing leaf is in front of #07 (as in the previz): threads and stars first, the raised leaf over them
        p2, p7 = draw_threads(SKY); info['star2'], info['star7'] = p2, p7
        info.update(draw_raised(SKY)); print('raised %.1fs' % (time.time() - t0), flush=True)
    info['moon'] = dir_px(MOON[0], MOON[1])
    window_pass(SKY); del SKY
    info['campfire'] = camp_glint()
    print('window %.1fs' % (time.time() - t0), flush=True)
    info['pads'] = draw_pads()
    stems = [(LEAF['X'], LEAF['Y'], 0.024, HD), (FLOWER['X'], FLOWER['Y'], 0.016, HD)]
    stems += [(X, Y, 0.022, HD) for X, Y, _ in PADS]
    # young rolled leaves / buds that have not reached the surface yet
    stems += [(0.95, 0.55, 0.014, 0.80), (-0.78, 0.62, 0.012, 0.85), (-0.20, -0.95, 0.015, 0.95), (0.70, -0.78, 0.012, 0.70), (-1.05, -0.10, 0.012, 0.75), (0.10, 1.0, 0.011, 0.9)]
    draw_stems(stems); print('stems %.1fs' % (time.time() - t0), flush=True)
    draw_motes(); draw_bubbles()
    info['drops'] = draw_burst()
    draw_bead(lit=1.0)
    return info

# ================================================================== F10 · 1:01.4 收星
EA, EB = 280.0, 301.0                 # the duck's 「呆萌」 round eye seen from inside (113.5 x 122 sprite -> slightly tall)
LANT_OFF = (0.24 * EA, -0.50 * EB)    # the highlight in the sprite sits upper-left (-0.24, -0.50); from inside it is mirrored -> upper-right
A2, A7 = 160.0, 98.0                  # where #02 / #07 come in from (screen polar deg); camera has rolled since F9
R7 = 352.0
if not V1:
    A7, R7 = 107.0, 421.0             # r28: the previz at 61.4 s (#07 60 % reeled in; #02 already hangs at 160 deg)

def zoom_blur(a, k=10, step=0.012):
    acc = np.zeros_like(a)
    for i in range(k):
        sc = 1 - step * i
        M = np.float32([[sc, 0, (1 - sc) * CX * S], [0, sc, (1 - sc) * CY * S]])
        acc += cv2.warpAffine(a, M, (a.shape[1], a.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return acc / k

def full_grid():
    yy, xx = np.mgrid[0:HS, 0:WS].astype(np.float32)
    return (xx + 0.5) / S, (yy + 0.5) / S

def nebula():
    X, Y = full_grid()
    g1 = tile_sampler(1024, 3.3, 51, 1700.0)(X, Y); g2 = tile_sampler(1024, 3.0, 52, 620.0)(X, Y); g3 = tile_sampler(512, 3.6, 53, 900.0)(X, Y)
    dens = np.clip(0.45 + 0.42 * g1 + 0.18 * g2, 0, None)
    dust = sstep(0.35, 1.2, g3) * 0.75
    col = L((16, 10, 40)) + L((120, 70, 205)) * (0.16 * dens ** 1.6)[..., None] + L((215, 95, 185)) * (0.10 * np.clip(dens - 0.75, 0, None) ** 1.5)[..., None] \
        + L((70, 95, 215)) * (0.05 * np.clip(0.55 - dens, 0, None))[..., None]
    col = col * (1 - dust[..., None])
    del g1, g2, g3, dens, dust
    # the cloud well's rim we just came through: lavender wisps flung out past the frame edge
    r = np.sqrt((X - CX) ** 2 + (Y - CY) ** 2)
    cw = tile_sampler(512, 3.0, 54, 700.0)(X, Y)
    wm = sstep(-0.1, 0.9, cw) * sstep(640, 1060, r)
    del cw
    col = col * (1 - 0.7 * wm[..., None]) + L((205, 182, 238)) * (0.24 * wm)[..., None]
    col = zoom_blur(col, 10, 0.013) if V1 else zoom_blur(col, 20, 0.0065)   # r28: same length, smoother (no stepping in the wisps)
    del X, Y, r, wm
    return col

def star_streaks():
    n = 2600
    x = rng.uniform(-80, W + 80, n); y = rng.uniform(-80, H + 80, n)
    r = np.hypot(x - CX, y - CY)
    amp = rng.pareto(1.7, n) * 0.05 + 0.02
    palette = np.array([L((235, 230, 255)), L((185, 200, 255)), L((225, 190, 255)), L((255, 220, 190))])
    ci = rng.choice(4, n, p=[0.45, 0.25, 0.22, 0.08])
    pts, amps, cols = [], [], []
    kl, ka = (1.0, 1.0) if V1 else (1.5, 3.0)     # r28: longer, brighter streaks (the previz's 2600 near stars at 61.4 s)
    for i in range(n):
        k = rng.uniform(0.06, 0.12) * kl
        ln = r[i] * k
        m = max(1, int(ln / 1.4))
        ux, uy = (x[i] - CX) / max(r[i], 1), (y[i] - CY) / max(r[i], 1)
        for j in range(m):
            t_ = j / m
            pts.append((x[i] - ux * ln * (1 - t_), y[i] - uy * ln * (1 - t_)))
            amps.append(amp[i] / m * (0.4 + 0.6 * t_) * 2.2 * ka * min(1, 6 / m + 0.5)); cols.append(palette[ci[i]])
    lay = splat_layer(pts, amps, cols, 0.8)
    return lay

def draw_eye_window():
    """the duck's 「呆萌」 round eye seen from inside = a warm round window; out of focus, only firelight gets through.
    the sprite's black rim becomes the dark frame, its white highlight becomes the lantern flame's bokeh disc"""
    # 1. the nebula thins to black toward the eye (the dark inside of the head), then the eye's black rim
    sl, xx, yy = grid(0, 0, W, H)
    ex, ey = (xx - CX) / EA, (yy - CY) / EB
    re = np.sqrt(ex * ex + ey * ey)
    dark = (1 - 0.95 * np.exp(-np.maximum(re - 1.07, 0) / 0.24)) * (1 - 0.97 * sstep(1.10, 1.06, re))
    img[:] *= dark[..., None]
    del sl, xx, yy, ex, ey, re, dark
    # 2. inside the window
    sl, xx, yy = grid(CX - EA - 6, CY - EB - 6, CX + EA + 6, CY + EB + 6)
    ex, ey = (xx - CX) / EA, (yy - CY) / EB
    re = np.sqrt(ex * ex + ey * ey)
    fl = tile_sampler(256, 3.0, 61, 600.0)(xx, yy)
    yb = sstep(-0.35, 1.05, ey)
    inside = L((34, 16, 13)) + L((255, 118, 40)) * (0.36 * yb ** 2.0)[..., None] + L((255, 168, 76)) * (0.16 * sstep(0.45, 1.0, ey) ** 2)[..., None]
    inside = inside + L((255, 160, 70)) * (0.22 * np.exp(-(ex ** 2 / 0.20 + (ey - 1.0) ** 2 / 0.10)))[..., None]   # the fire itself, below the frame of the eye
    inside = inside * (0.90 + 0.10 * fl)[..., None]
    def disc(bx, by, rr, col, a, soft=2.0, ring=0.15):
        d = np.sqrt((xx - bx) ** 2 + (yy - by) ** 2)
        m = np.clip((rr - d) / soft + 0.5, 0, 1)
        rim = np.exp(-((d - rr * 0.90) / (rr * 0.10)) ** 2) * m
        return col * (a * (m + ring * rim))[..., None]
    # out-of-focus fire: big overlapping discs low in the window; sparks: small discs drifting up
    brng = np.random.default_rng(62)
    for bx, by, rr, a in ((-0.30, 0.70, 0.30, 0.10), (0.10, 0.80, 0.36, 0.12), (0.42, 0.62, 0.24, 0.08), (-0.02, 0.52, 0.26, 0.09),
                          (-0.55, 0.50, 0.20, 0.06), (0.28, 0.40, 0.17, 0.06), (-0.18, 0.92, 0.30, 0.10)):
        inside += disc(CX + bx * EA, CY + by * EB, rr * EA, L((255, 150, 58)), a * 1.1, soft=3.5)
    for k in range(16):
        bx, by = brng.uniform(-0.75, 0.75), brng.uniform(-0.55, 0.55)
        if bx * bx + by * by > 0.62 or (abs(bx) < 0.36 and abs(by) < 0.34): continue
        inside += disc(CX + bx * EA, CY + by * EB, brng.uniform(4, 11), L((255, 196, 110)), brng.uniform(0.12, 0.30), soft=1.4, ring=0.6)
    # the lantern flame, far and out of focus: a warm-white disc exactly where the sprite's highlight sits (mirrored)
    lx, ly = CX + LANT_OFF[0], CY + LANT_OFF[1]
    LR = 0.20 * EA
    inside += disc(lx, ly, LR, L((255, 238, 206)), 1.05, soft=2.2, ring=0.25)
    # the window is a little darker toward its rim (like looking out through a porthole)
    inside = inside * (0.72 + 0.28 * (1 - np.clip(re, 0, 1) ** 4))[..., None]
    cov = np.clip((1 - re) * min(EA, EB) * S / 2.4 + 0.5, 0, 1)
    comp(sl, inside, cov)
    add_em(sl, (cov * 0.035 * yb)[..., None] * L((255, 150, 70)))
    blob(lx, ly, LR * 0.55, L((255, 220, 170)), 0.55)
    blob(lx, ly, 6.0, L((255, 250, 232)), 1.6, target='img')
    return (lx, ly)

def amber_bead(x, y, rr):
    sl2, xx2, yy2 = grid(x - rr - 3, y - rr - 3, x + rr + 3, y + rr + 3)
    d2 = np.sqrt((xx2 - x) ** 2 + (yy2 - y) ** 2)
    cov = np.clip((rr - d2) * S + 0.5, 0, 1)
    edge = np.clip((rr + 1.6 - d2) * S + 0.5, 0, 1) - cov
    img[sl2] *= (1 - 0.6 * edge)[..., None]
    sh_ = np.clip(np.sqrt((xx2 - x + rr * 0.35) ** 2 + (yy2 - y + rr * 0.4) ** 2) / rr, 0, 1)[..., None]
    comp(sl2, L((255, 214, 140)) * (2.6 - 1.4 * sh_) * L((255, 170, 70)), cov)
    blob(x - rr * 0.35, y - rr * 0.38, rr * 0.18, L((255, 250, 235)), 2.0, target='img')
    blob(x, y, rr * 1.6, L((255, 170, 70)), 0.5)
    blob(x, y, rr * 4.0, L((255, 160, 60)), 0.10)

def build_stars():
    global img
    info = {'which': 'stars', 'bead': (CX, CY), 'bead_r': BEAD_R, 'eye': (CX, CY, EA, EB), 'v1': V1}
    img = nebula(); print('nebula %.1fs' % (time.time() - t0), flush=True)
    img += star_streaks(); print('stars %.1fs' % (time.time() - t0), flush=True)
    info['lantern'] = draw_eye_window()
    gold = L((255, 196, 96)) * 1.9
    a_sum = np.zeros((HS, WS), np.float32)
    # #07: still on its way in, shrinking: amber star, short taut thread, a tail back to where it was
    u7 = (math.cos(math.radians(A7)), -math.sin(math.radians(A7)))
    p7 = (CX + R7 * u7[0], CY + R7 * u7[1])
    a_sum += gold_line(img, (CX + u7[0] * BEAD_R * 0.92, CY + u7[1] * BEAD_R * 0.92), p7, 2.0, gold)
    tail = np.zeros((HS, WS), np.float32)
    n = 60
    for i in range(n):
        t_ = i / n
        q0 = (p7[0] + u7[0] * (8 + 360 * t_), p7[1] + u7[1] * (8 + 360 * t_))
        q1 = (p7[0] + u7[0] * (8 + 360 * (t_ + 1 / n)), p7[1] + u7[1] * (8 + 360 * (t_ + 1 / n)))
        cv2.line(tail, (int(q0[0] * S * 16), int(q0[1] * S * 16)), (int(q1[0] * S * 16), int(q1[1] * S * 16)), float(0.8 * (1 - t_) ** 1.8), max(1, int((11 - 9 * t_) * S)), cv2.LINE_AA, 4)
    # #02: already reeled in, a small amber bead hanging off the answer bead
    u2 = (math.cos(math.radians(A2)), -math.sin(math.radians(A2)))
    R2B, D2 = 15.0, BEAD_R + 22 + 15.0
    if not V1: R2B, D2 = 20.0, 110.0      # r28: the previz's amber bead (0.035 gu by the 0.1505 gu answer bead), touching it
    p2 = (CX + u2[0] * D2, CY + u2[1] * D2)
    a_sum += gold_line(img, (CX + u2[0] * BEAD_R * 0.95, CY + u2[1] * BEAD_R * 0.95), (p2[0] - u2[0] * R2B, p2[1] - u2[1] * R2B), 2.0, gold)
    for i in range(n):
        t_ = i / n
        q0 = (p2[0] + u2[0] * (R2B + 4 + 190 * t_), p2[1] + u2[1] * (R2B + 4 + 190 * t_))
        q1 = (p2[0] + u2[0] * (R2B + 4 + 190 * (t_ + 1 / n)), p2[1] + u2[1] * (R2B + 4 + 190 * (t_ + 1 / n)))
        cv2.line(tail, (int(q0[0] * S * 16), int(q0[1] * S * 16)), (int(q1[0] * S * 16), int(q1[1] * S * 16)), float(0.32 * (1 - t_) ** 2.6), max(1, int((8 - 7 * t_) * S)), cv2.LINE_AA, 4)
    tail = cv2.GaussianBlur(tail.astype(np.float32), (0, 0), 3.2 * S)
    img += tail[..., None] * L((255, 176, 80)) * 0.42
    EM[:] += cv2.resize(tail, (W // 2, H // 2), interpolation=cv2.INTER_AREA)[..., None] * L((255, 170, 70)) * 0.35
    g = cv2.GaussianBlur(a_sum, (0, 0), 3.0 * S)
    img += g[..., None] * L((255, 170, 70)) * 0.9
    EM[:] += cv2.resize(a_sum, (W // 2, H // 2), interpolation=cv2.INTER_AREA)[..., None] * L((255, 180, 80)) * 0.5
    star_sprite(img, p7[0], p7[1], L((255, 190, 96)), 0.85, spikes=30, ang=8, core=1.6, halo=6.0)
    blob(p7[0], p7[1], 10, L((255, 170, 70)), 0.6)
    draw_bead(lit=0.8)
    amber_bead(p2[0], p2[1], R2B)
    info['star7'], info['bead2'], info['tail7_end'] = p7, p2, (p7[0] + u7[0] * 360, p7[1] + u7[1] * 360)
    return info

# ================================================================== finish
def finish(name, info):
    global img
    small = cv2.resize(img, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    src = EM + np.maximum(small - 0.9, 0) * 0.4
    bl = np.zeros_like(src)
    for sg, wt in ((2.0, 0.45), (6.0, 0.30), (18.0, 0.20), (50.0, 0.12)):
        bl += cv2.GaussianBlur(src, (0, 0), sg) * wt
    img += cv2.resize(bl + EM * 0.6, (WS, HS), interpolation=cv2.INTER_LINEAR)
    out = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA) if S > 1 else img
    del img
    x = np.maximum(out, 0); x = x / (1 + 0.2 * x)
    disp = np.clip(x, 0, 1) ** (1 / 2.2)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rr = ((xx - W / 2) / (W / 2)) ** 2 * 0.55 + ((yy - H / 2) / (H / 2)) ** 2 * 0.45
    disp = disp * (1 - 0.22 * np.clip(rr, 0, 1.6) ** 1.4)[..., None]
    disp = np.clip(disp + np.random.default_rng(3).normal(0, 0.010, (H, W, 1)).astype(np.float32) * (0.5 + 0.5 * disp), 0, 1)
    OUT = '/data/ch2_concept/out24/ret_%s' % name
    Image.fromarray((disp * 255 + 0.5).astype(np.uint8)).save(OUT + '_raw.png')
    json.dump(info, open(OUT + '_info.json', 'w'), ensure_ascii=False, default=lambda o: o.tolist() if hasattr(o, 'tolist') else float(o))
    print('done %.1fs' % (time.time() - t0))

if __name__ == '__main__':
    if BREACH:
        finish('breach', build_breach())
    else:
        finish('stars', build_stars())
