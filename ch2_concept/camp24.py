#!/usr/bin/env python3
"""
第 24 轮 · 崖顶篝火关键帧（过肩对坐：用户在右前景，篝火在中间偏右，小黄鸭坐在火左边的鞍袋上，方块马侧身站在它身后）
  python3 camp24.py ask|answer [S=2]
  ask    = F0b · 0:03     提问：问题从用户头上逐字飘起，像火星，划弧越过火堆，从右往左飞进小黄鸭的右眼（像弹幕，读的顺序才对）
  answer = F11 · 1:04.8   回答：答案珠在火堆上方压扁成暖色胶囊，整句出完；小黄鸭「眯眼笑」，马「开心」
输出 out24/camp_<which>_raw.png（1920×1080，S 倍超采样后缩回）；标注版、干净版由 camp24_notes.py 出
依赖：方块马的透明 PNG（harness-rag-opening/out/ 不入库，沙盒重置后重渲）：
  cd harness-rag-opening
  for E in 3.183 5.3; do PROPS='{"T":3.183,"eyeT":'$E'}' BUNDLE=out/bundle_dev BUNDLE_OUT=out/bundle_dev COMP=MascotPose FRAMES=0 SCALE=1.5 FMT=png node scripts/stills.mjs out/horsestand15_$E; done
  （3.183 = 正常眼，5.3 = 开心）
"""
import sys, math, time, json
import numpy as np, cv2
from PIL import Image, ImageDraw
sys.path.insert(0, '/data/ch2_concept')
from core import font, SERIF, SANS_R, SANS_M
import mascot24 as M

WHICH = sys.argv[1] if len(sys.argv) > 1 else 'ask'
S = int(sys.argv[2]) if len(sys.argv) > 2 else 2
ASK = WHICH == 'ask'
W, H = 1920, 1080
WS, HS = W * S, H * S
rng = np.random.default_rng(24)
t0 = time.time()

def L(c):
    """sRGB (tuple 0-255 or '#rrggbb') -> linear float3"""
    if isinstance(c, str): c = tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    return (np.asarray(c, np.float32) / 255.0) ** 2.2

# ------------------------------------------------------------------ layout (final px)
HOR = 540                                  # the flat cliff top meets the dunes
FIRE = (1150, 936)                         # base centre of the fire
LF = (1150, 860)                           # fire light centre (flame body)
DUCK_S, DUCK_CX, DUCK_BOX = 0.30, 815, 790 # duck: asset px -> final px, centre x, box bottom (sits on the bag)
DX0 = DUCK_CX - M.D['splitX'] * DUCK_S
DY0 = DUCK_BOX - M.D['boxBottom'] * DUCK_S
BAG = (650, 778, 980, 890)                 # saddle bag the duck sits on (top surface 778-800, front face below)
HORSE_S, HX, HY = 0.86, 120, 196           # standing horse (SCALE 1.5 render) scale + top-left; hooves at HY + 709 * HORSE_S (= 806, behind the bag)
LOOK = 0.8                                 # the duck looks right, at the user
_e1 = M.D['eyes']['normal']['eye_1']['rect']
EYE = (DX0 + (_e1['x'] + _e1['w'] / 2 + M.D['eyeShift'][0] * LOOK) * DUCK_S, DY0 + (_e1['y'] + _e1['h'] / 2) * DUCK_S)
LANT = (HX + 400 * HORSE_S, HY + 380 * HORSE_S)   # lantern pivot: front-bottom corner of the saddle
LK = 1.5 * HORSE_S                         # lantern = the opening's HorseLantern x LK
LAMP = (LANT[0], LANT[1] + (30 + 14) * LK) # glass centre
STAR2, STAR7 = (1078, 132), (1300, 90)     # #02 / #07, faint amber above the fire
USER = dict(hx0=1482, hy0=598, hx1=1754, hy1=868, tx0=1352, ty0=884)

img = np.zeros((HS, WS, 3), np.float32)    # linear radiance, S-res
EM = np.zeros((H // 2, W // 2, 3), np.float32)   # emissive at final/2 -> bloom

# ------------------------------------------------------------------ helpers
def grid(x0, y0, x1, y1):
    a, b = max(0, int(math.floor(x0 * S))), min(WS, int(math.ceil(x1 * S)))
    c, d = max(0, int(math.floor(y0 * S))), min(HS, int(math.ceil(y1 * S)))
    yy, xx = np.mgrid[c:d, a:b].astype(np.float32)
    return (slice(c, d), slice(a, b)), (xx + 0.5) / S, (yy + 0.5) / S

def comp(sl, col, a):
    a3 = a[..., None]
    img[sl] = img[sl] * (1 - a3) + np.broadcast_to(col, img[sl].shape) * a3

def add_em(sl, rgb):
    """S-res emissive patch at img[sl] -> EM (final/2)"""
    ys, xs = sl
    h, w = rgb.shape[:2]
    ex, ey = int(round(xs.start / S / 2)), int(round(ys.start / S / 2))
    tw, th = max(1, int(round(w / S / 2))), max(1, int(round(h / S / 2)))
    small = cv2.resize(rgb.astype(np.float32), (tw, th), interpolation=cv2.INTER_AREA)
    ex1, ey1 = min(W // 2, ex + tw), min(H // 2, ey + th)
    EM[ey:ey1, ex:ex1] += small[:ey1 - ey, :ex1 - ex]

def mask_draw(box, fn, ss=2):
    """AA mask over the S-res box; fn(draw, k, ox, oy): final-px p -> (p - o) * k"""
    sl, _, _ = grid(*box)
    ys, xs = sl
    w, h = xs.stop - xs.start, ys.stop - ys.start
    k = S * ss
    im = Image.new('L', (w * ss, h * ss), 0)
    fn(ImageDraw.Draw(im), k, xs.start / S, ys.start / S)
    if ss > 1: im = im.resize((w, h), Image.BOX)
    return sl, np.asarray(im, np.float32) / 255.0

def tp(pts, k, ox, oy): return [((x - ox) * k, (y - oy) * k) for x, y in pts]
def poly(pts): return lambda d, k, ox, oy: d.polygon(tp(pts, k, ox, oy), fill=255)
def rrect(x0, y0, x1, y1, r, outline=0):
    def f(d, k, ox, oy):
        q = tp([(x0, y0), (x1, y1)], k, ox, oy)
        if outline: d.rounded_rectangle([q[0], q[1]], radius=r * k, outline=255, width=max(1, int(outline * k)))
        else: d.rounded_rectangle([q[0], q[1]], radius=r * k, fill=255)
    return f

def blob(x, y, sig, col, amp=1.0, target='em'):
    """additive gaussian at final-px (x, y), sigma in final px, into EM or img"""
    col = np.asarray(col, np.float32)
    if target == 'em':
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
        img[sl] += g[..., None] * col

def shift(a, dx, dy):
    Mx = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(a, Mx, (a.shape[1], a.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)

def rim(a, toward, w, soft=0.6):
    """band of alpha a on the side facing `toward` (unit screen vector), width w (S px)"""
    e = np.clip(a - shift(a, -toward[0] * w, -toward[1] * w), 0, 1)
    return cv2.GaussianBlur(e, (0, 0), soft * S + 0.3)

def unit(dx, dy):
    n = math.hypot(dx, dy); return (dx / n, dy / n)

def dil(a, r):
    k = int(2 * r * S) | 1
    return cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))

# ------------------------------------------------------------------ lights
AMB = L((58, 56, 108))                     # night ambient on everything near the camp (multiplies albedo)
WARM = L((255, 196, 136))                  # firelight
LAMPC = L((255, 210, 150))                 # lantern

def fire_I(xx, yy, R=330.0, gain=2.6, p=1.5):
    d2 = (xx - LF[0]) ** 2 + (1.25 * (yy - LF[1])) ** 2
    return gain * (1 + d2 / (R * R)) ** -p

def lamp_I(xx, yy, R=80.0, gain=1.0):
    d2 = (xx - LAMP[0]) ** 2 + (yy - LAMP[1]) ** 2
    return gain / (1 + d2 / (R * R))

# ------------------------------------------------------------------ 1. sky + stars
def sky():
    sl, xx, yy = grid(0, 0, W, HOR + 80)
    t = np.clip(yy / (HOR + 10), 0, 1)
    stops = [(0.0, (11, 9, 36)), (0.45, (19, 15, 54)), (0.78, (33, 26, 80)), (1.0, (58, 44, 116))]
    col = np.zeros(xx.shape + (3,), np.float32)
    for (ta, ca), (tb, cb) in zip(stops[:-1], stops[1:]):
        m = (t >= ta) & (t <= tb)
        u = ((t - ta) / (tb - ta))[..., None]
        col = np.where(m[..., None], L(ca) * (1 - u) + L(cb) * u, col)
    g = np.exp(-(((xx - 960) / 1000) ** 2 + ((yy - HOR) / 220) ** 2))
    col += g[..., None] * L((40, 28, 86)) * 0.5
    gw = np.exp(-(((xx - LF[0]) / 380) ** 2 + ((yy - HOR - 40) / 220) ** 2))
    col += gw[..., None] * L((130, 64, 40)) * 0.10
    img[sl] = col
    n = 1500
    xs = rng.uniform(0, W, n); ys = rng.uniform(0, HOR, n)
    keep = rng.uniform(0, 1, n) > (ys / HOR) ** 2 * 0.7
    for x, y in zip(xs[keep], ys[keep]):
        bb = rng.uniform(0, 1) ** 7
        col = L((255, 236, 214)) if rng.uniform() < 0.18 else L((214, 220, 255))
        blob(x, y, 0.42 + 0.5 * bb, col, 0.05 + 1.0 * bb, target='img')
        if bb > 0.55: blob(x, y, 3.0, col, 0.05 * bb)
    k = 0.42 if ASK else 0.62
    for (x, y), a in ((STAR2, 1.0), (STAR7, 0.74)):
        amb = L((255, 184, 90))
        blob(x, y, 1.1, L((255, 238, 200)), 2.2 * a * k, target='img')
        blob(x, y, 2.6, amb, 0.55 * a * k, target='img')
        blob(x, y, 9.0, amb, 0.30 * a * k)
        blob(x, y, 26.0, amb, 0.06 * a * k)
        for ang in (0, math.pi / 2):
            for sg in (-1, 1):
                for i in range(1, 13):
                    blob(x + sg * math.cos(ang) * i * 1.1, y + sg * math.sin(ang) * i * 1.1, 0.7, amb, 0.32 * a * k * (1 - i / 13) ** 2, target='img')

# ------------------------------------------------------------------ 2. Mingsha Shan (three layers of dunes) + chapter 1's far beacons
def ridge(peaks, xs, soft=9.0):
    ys = []
    for px, py, hl, wl, wr in peaks:
        dx = xs - px
        w = np.where(dx < 0, wl, wr)
        ys.append(py + hl * (1 - np.exp(-(np.abs(dx) / w) ** 1.35)))
    Y = np.stack(ys); m = Y.min(0)
    return m - soft * np.log(np.exp(-(Y - m) / soft).sum(0))

F0 = [(-80, 420, 120, 300, 260), (300, 436, 100, 260, 300), (1480, 404, 140, 300, 260), (1840, 376, 160, 260, 320)]
F1 = [(-120, 468, 80, 260, 200), (230, 456, 80, 230, 260), (560, 474, 70, 240, 200), (860, 466, 70, 220, 260),
      (1140, 490, 60, 220, 240), (1440, 450, 90, 260, 230), (1720, 430, 100, 210, 300), (2060, 456, 90, 260, 200)]
F2 = [(-60, 512, 50, 200, 260), (360, 500, 50, 260, 230), (720, 522, 40, 220, 200), (1010, 508, 50, 200, 260),
      (1340, 520, 40, 240, 220), (1640, 498, 60, 230, 260), (2000, 514, 50, 220, 240)]

def dune_layer(peaks, top, bot, crest, crest_w=1.4, band=60):
    sl, xx, yy = grid(0, 300, W, 620)
    r = ridge(peaks, xx[0])[None, :]
    d = yy - r
    cov = np.clip(d * S + 0.5, 0, 1)
    u = np.clip(d / band, 0, 1)[..., None]
    col = L(top) * (1 - u) + L(bot) * u
    col = col + np.exp(-(d / crest_w) ** 2)[..., None] * L(crest) * 0.55 + np.exp(-np.clip(d, 0, None) / 8)[..., None] * L(crest) * 0.10
    comp(sl, col, cov)

def beacon(x, k=1.0):
    y = float(ridge(F1, np.array([x]))[0]) + 2
    sl, m = mask_draw((x - 12, y - 30, x + 12, y + 3), poly([(x - 4.2 * k, y), (x - 3.2 * k, y - 15 * k), (x + 3.2 * k, y - 15 * k), (x + 4.2 * k, y)]))
    comp(sl, L((30, 24, 66)), m)
    blob(x, y - 17 * k, 1.1, L((255, 214, 150)), 1.4, target='img')
    blob(x, y - 17 * k, 3.0, L((255, 150, 60)), 0.5)
    blob(x, y - 17 * k, 12.0, L((255, 140, 60)), 0.06)
    sl, xx, yy = grid(x - 14, y - 200, x + 14, y - 18)
    t = np.clip((y - 18 - yy) / 180, 0, 1)
    sm = np.exp(-((xx - x - 3 * t ** 2) / (1.2 + 5 * t)) ** 2) * (1 - t) ** 1.4 * 0.09
    img[sl] += sm[..., None] * L((190, 180, 230))

# ------------------------------------------------------------------ 3. the flat cliff top, lit by the fire
def ground():
    sl, xx, yy = grid(0, 470, W, H)
    rr = np.interp(xx[0], np.arange(W) + 0.5, ridge(F2, np.arange(W) + 0.5))[None, :]
    cov = np.clip((yy - rr - 6) * S + 0.5, 0, 1)
    t = np.clip((yy - HOR) / (H - HOR), 0, 1)[..., None]
    base = L((40, 32, 86)) * (1 - t) ** 1.2 + L((15, 12, 36)) * (1 - (1 - t) ** 1.2)
    # faint wind ripples (perspective: wider when closer), broken up by noise
    z = np.clip(yy - HOR + 6, 1, None)
    ph = 520.0 / z ** 0.55 * 9 + 0.9 * np.sin(xx / 97.0 + yy / 61.0) + 0.6 * np.sin(xx / 37.0 - yy / 29.0)
    nz = 0.5 + 0.5 * np.sin(xx / 53.0) * np.sin(yy / 17.0 + xx / 131.0)
    rip = (0.5 + 0.5 * np.sin(ph * 2 * math.pi)) ** 4 * nz
    alb = L((196, 162, 132))
    I = fire_I(xx, yy, R=400, gain=1.7) * np.clip((yy - HOR) / 140, 0, 1)
    Il = lamp_I(xx, yy, R=140, gain=0.5) * np.clip((yy - 640) / 80, 0, 1)
    light = I[..., None] * WARM + Il[..., None] * LAMPC
    col = base * (0.96 + 0.08 * rip[..., None]) + alb * light * (0.30 + 0.06 * rip[..., None])
    comp(sl, col, cov)

def shadow_ellipse(cx, cy, rx, ry, amt, ang=0.0):
    sl, xx, yy = grid(cx - rx * 2.2, cy - ry * 2.2 - abs(math.sin(ang)) * rx * 2, cx + rx * 2.2, cy + ry * 2.2 + abs(math.sin(ang)) * rx * 2)
    ca, sa = math.cos(ang), math.sin(ang)
    u = ((xx - cx) * ca + (yy - cy) * sa) / rx; v = (-(xx - cx) * sa + (yy - cy) * ca) / ry
    g = np.exp(-(u * u + v * v)) * amt
    img[sl] *= (1 - g[..., None])

# ------------------------------------------------------------------ sprites
def place_sprite(pil, x, y, scale):
    w, h = pil.size
    tw, th = max(1, round(w * scale * S)), max(1, round(h * scale * S))
    im = np.asarray(pil.resize((tw, th), Image.LANCZOS), np.float32) / 255.0
    ox, oy = int(round(x * S)), int(round(y * S))
    a0, b0 = max(0, ox), min(WS, ox + tw); c0, d0 = max(0, oy), min(HS, oy + th)
    sl = (slice(c0, d0), slice(a0, b0))
    yy, xx = np.mgrid[c0:d0, a0:b0].astype(np.float32)
    sub = im[c0 - oy:d0 - oy, a0 - ox:b0 - ox]
    return sl, sub[..., :3] ** 2.2, sub[..., 3].copy(), (xx + 0.5) / S, (yy + 0.5) / S

def light_sprite(rgb, a, xx, yy, fire_gain=1.0, lamp_gain=1.0, shadow=None, fire_dir=None, cool_rim=0.3, warm_rim=1.0, amb=1.0):
    I = fire_I(xx, yy) * fire_gain
    if shadow is not None: I = I * (1 - shadow)
    Il = lamp_I(xx, yy) * lamp_gain
    out = rgb * (AMB * amb + I[..., None] * WARM + Il[..., None] * LAMPC)
    if fire_dir is not None and warm_rim > 0:
        rw = rim(a, fire_dir, 3.0 * S) * a
        out += (rw * np.clip(I, 0, 1.5))[..., None] * WARM * 0.55 * warm_rim
    if cool_rim > 0:
        rc = rim(a, (0.2, -0.98), 2.0 * S) * a
        out += rc[..., None] * L((170, 176, 255)) * cool_rim
    return out

# ------------------------------------------------------------------ 4. horse + lantern
def draw_horse(duck_alpha):
    h = M.horse('3.183' if ASK else '5.3', flip=False)
    sl, rgb, a, xx, yy = place_sprite(h, HX, HY, HORSE_S)
    ys, xs = sl
    # the duck's shadow thrown back onto the horse (fire is in front, low, to the right)
    da = duck_alpha[ys, xs]
    cx, cy = (LF[0] - xs.start / S) * S, (LF[1] - ys.start / S) * S
    k = 1.25
    Mx = np.float32([[k, 0, cx * (1 - k) - 20 * S], [0, k, cy * (1 - k) - 12 * S]])
    sh = cv2.GaussianBlur(cv2.warpAffine(da, Mx, (da.shape[1], da.shape[0]), flags=cv2.INTER_LINEAR), (0, 0), 8 * S) * 0.8
    # ground shadows first (under the horse)
    k_ = HORSE_S
    for fx_ in (175, 232, 470, 556):
        shadow_ellipse(HX + fx_ * k_, HY + 708 * k_, 36 * k_, 6 * k_, 0.5)
    shadow_ellipse(HX + 360 * k_, HY + 712 * k_, 240 * k_, 14 * k_, 0.35)
    out = light_sprite(rgb, a, xx, yy, fire_gain=1.0, lamp_gain=0.9, shadow=sh, fire_dir=unit(1, 0.3), cool_rim=0.30, warm_rim=1.2, amb=1.0)
    u = np.clip((xx - HX - 100 * k_) / (600 * k_), 0, 1)        # the rear half turns away from the fire into the night
    out *= (0.6 + 0.4 * u * u * (3 - 2 * u))[..., None]
    comp(sl, out, a)

def draw_lantern():
    x, y, k = LANT[0], LANT[1], LK
    Lc, gy = 30, 30
    box = (x - 26 * k, y - 6 * k, x + 26 * k, y + (Lc + 36) * k)
    def P(px, py): return (x + px * k, y + py * k)
    sl, m = mask_draw(box, lambda d, kk, ox, oy: d.line(tp([P(0, -2), P(0, Lc - 7)], kk, ox, oy), fill=255, width=max(1, int(1.7 * k * kk))))
    comp(sl, L((23, 24, 39)), m)
    def handle(d, kk, ox, oy):
        pts = [P(-10 + i, Lc + 6 - 18 * (1 - ((i / 20) * 2 - 1) ** 2) * 0.5 * 2 / 2) for i in range(21)]
        d.line(tp(pts, kk, ox, oy), fill=255, width=max(1, int(1.5 * k * kk)))
    sl, m = mask_draw(box, handle)
    comp(sl, L((42, 43, 64)), m)
    sl, xx, yy = grid(x - 12 * k, y + (gy + 1) * k, x + 12 * k, y + (gy + 27) * k)
    r = np.sqrt(((xx - x) / (10 * k)) ** 2 + ((yy - (y + (gy + 14) * k)) / (12.5 * k)) ** 2)
    cov = np.clip((1 - r) * 10 * k * S, 0, 1)
    u = np.clip(np.sqrt(((xx - (x - 2 * k)) / (13 * k)) ** 2 + ((yy - (y + (gy + 11) * k)) / (13 * k)) ** 2), 0, 1)[..., None]
    c0, c1, c2 = L('#FFF4C8') * 2.4, L('#FFC766') * 1.8, L('#D9782E') * 1.2
    comp(sl, np.where(u < 0.45, c0 * (1 - u / 0.45) + c1 * (u / 0.45), c1 * (1 - (u - 0.45) / 0.55) + c2 * ((u - 0.45) / 0.55)), cov)
    def flame(d, kk, ox, oy):
        side = [(3.3 * math.sin(math.pi * s) * (1 - 0.3 * s), gy + 3 + 14.5 * s) for s in np.linspace(0, 1, 25)]
        pts = [P(px, py) for px, py in side] + [P(-px, py) for px, py in reversed(side)]
        d.polygon(tp(pts, kk, ox, oy), fill=255)
    sl, m = mask_draw(box, flame)
    comp(sl, L('#FFF8E2') * 3.2, m * 0.95)
    def bars(d, kk, ox, oy):
        for bx, b0, b1 in ((-9.5, 5, 23), (9.5, 5, 23), (-4.5, 2, 26), (4.5, 2, 26)):
            d.line(tp([P(bx, gy + b0), P(bx, gy + b1)], kk, ox, oy), fill=255, width=max(1, int(1.2 * k * kk)))
    sl, m = mask_draw(box, bars)
    comp(sl, L('#2B2638'), m * 0.85)
    def cap(d, kk, ox, oy):
        d.polygon(tp([P(-9, gy + 3), P(9, gy + 3), P(6, gy - 4), P(-6, gy - 4)], kk, ox, oy), fill=255)
        q = tp([P(-3, gy - 8), P(3, gy - 4)], kk, ox, oy); d.rounded_rectangle([q[0], q[1]], radius=1.2 * k * kk, fill=255)
        q = tp([P(-11, gy + 24), P(11, gy + 30)], kk, ox, oy); d.rounded_rectangle([q[0], q[1]], radius=2.2 * k * kk, fill=255)
    sl, m = mask_draw(box, cap)
    comp(sl, L('#3B3448'), m)
    sl, m = mask_draw(box, lambda d, kk, ox, oy: d.rectangle(tp([P(-11, gy + 24), P(11, gy + 25.7)], kk, ox, oy), fill=255))
    comp(sl, L('#FFC58A') * 1.4, m * 0.7)
    cx, cy = LAMP
    blob(cx, cy, 6 * k, L((255, 214, 150)), 1.0)
    blob(cx, cy, 22 * k, L((255, 166, 80)), 0.26)
    blob(cx, cy, 70 * k, L((255, 140, 60)), 0.05)

# ------------------------------------------------------------------ 5. saddle bag + duck
def draw_bag():
    x0, y0, x1, y1 = BAG
    box = (x0 - 16, y0 - 16, x1 + 30, y1 + 16)
    _, xx, yy = grid(*box)
    def lit(alb, gain=1.0, lamp=0.4):
        return L(alb) * (AMB + (fire_I(xx, yy) * gain)[..., None] * WARM + (lamp_I(xx, yy) * lamp)[..., None] * LAMPC)
    # long soft shadow on the sand, thrown away from the fire (to the back-left)
    shadow_ellipse(x0 + 40, y1 - 10, 260, 22, 0.45, ang=math.radians(-6))
    shadow_ellipse((x0 + x1) / 2, y1 + 1, 190, 9, 0.55)
    INK = L((24, 13, 9))
    # silhouette pieces: top surface (seen from a little above), front face, right side face (toward the fire)
    top = [(x0 + 14, y0 + 2), (x1 - 14, y0 + 2), (x1 - 2, y0 + 22), (x0 + 2, y0 + 22)]
    sl, m_out = mask_draw(box, lambda d, k, ox, oy: (d.rounded_rectangle([tp([(x0 - 5, y0 - 3)], k, ox, oy)[0], tp([(x1 + 19, y1 + 5)], k, ox, oy)[0]], radius=30 * k, fill=255)))
    _, m_front = mask_draw(box, rrect(x0, y0 + 16, x1, y1, 26))
    _, m_top = mask_draw(box, rrect(x0 + 6, y0, x1 - 6, y0 + 30, 14))
    _, m_side = mask_draw(box, lambda d, k, ox, oy: d.polygon(tp([(x1 - 20, y0 + 8), (x1 + 14, y0 + 20), (x1 + 14, y1 - 20), (x1 - 4, y1 - 2), (x1 - 20, y1 - 10)], k, ox, oy), fill=255))
    comp(sl, INK, m_out)
    comp(sl, lit((118, 70, 40)), m_side)
    v = np.clip((yy - y0) / (y1 - y0), 0, 1)[..., None]
    comp(sl, lit((126, 76, 44), 0.85) * (1.0 - 0.3 * v), m_front * np.clip(1 - m_side * 0, 0, 1))
    comp(sl, lit((160, 104, 62), 1.0, 0.6), m_top)
    # flap over the top half of the front, rounded lower edge, with stitching
    fl = [(x0 + 4, y0 + 22)] + [(x0 + 4 + (x1 - x0 - 8) * i / 30, y0 + 70 + 10 * math.sin(math.pi * i / 30)) for i in range(31)] + [(x1 - 4, y0 + 22)]
    _, m_flo = mask_draw(box, poly([(px, py + (3 if 0 < i < len(fl) - 1 else 0)) for i, (px, py) in enumerate(fl)]))
    _, m_fl = mask_draw(box, poly(fl))
    comp(sl, INK, np.clip(m_flo - m_fl, 0, 1))
    comp(sl, lit((142, 88, 50), 0.95) * (1.06 - 0.25 * v), m_fl)
    def stitch(d, k, ox, oy):
        for i in range(1, 29):
            xa = x0 + 4 + (x1 - x0 - 8) * i / 30
            ya = y0 + 62 + 10 * math.sin(math.pi * i / 30)
            d.line(tp([(xa, ya), (xa + 6, ya + 0.6)], k, ox, oy), fill=255, width=max(1, int(1.5 * k)))
        for i in range(int((x1 - x0 - 60) / 13)):
            xa = x0 + 30 + i * 13
            d.line(tp([(xa, y1 - 14), (xa + 6, y1 - 14)], k, ox, oy), fill=255, width=max(1, int(1.5 * k)))
    _, ms = mask_draw(box, stitch)
    comp(sl, lit((222, 178, 124), 0.9), ms * 0.75)
    # strap + buckle between the boots
    bx = (x0 + x1) / 2
    _, mst = mask_draw(box, rrect(bx - 15, y0 + 40, bx + 15, y1 - 10, 5))
    comp(sl, INK, np.clip(dil(mst, 2.2), 0, 1))
    comp(sl, lit((90, 50, 28)), mst)
    _, mbk = mask_draw(box, rrect(bx - 21, y0 + 58, bx + 21, y0 + 88, 6, outline=5))
    comp(sl, lit((240, 200, 112), 1.3), mbk)
    rw = rim(np.maximum(m_front, m_side), unit(1, 0.0), 3 * S)
    img[sl] += (rw * fire_I(xx, yy))[..., None] * WARM * L((214, 150, 100)) * 1.4

def duck_sprite():
    return M.duck('normal' if ASK else 'miyanxiao', lx=LOOK, ly=0.0, dangle=1.0)

def draw_duck(d):
    sl, rgb, a, xx, yy = place_sprite(d, DX0, DY0, DUCK_S)
    # boots throw a small shadow down-left onto the bag front
    ys, xs = sl
    boots = (yy > DUCK_BOX + 2) * a
    sb = cv2.GaussianBlur(shift(boots, -6 * S, 7 * S), (0, 0), 3 * S) * 0.55
    img[sl] *= (1 - sb * (1 - a))[..., None]
    # contact shadow of the box on the bag top
    shadow_ellipse(DUCK_CX - 10, DUCK_BOX + 4, 140, 6, 0.5)
    out = light_sprite(rgb, a, xx, yy, fire_gain=1.0, lamp_gain=0.7, fire_dir=unit(1, 0.25), cool_rim=0.26, warm_rim=1.0, amb=1.0)
    comp(sl, out, a)

# ------------------------------------------------------------------ 6. the fire
def rot_rect(cx, cy, L_, T_, ang, r):
    pts = []
    hx, hy = L_ / 2 - r, T_ / 2 - r
    for (sx, sy, a0) in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(7):
            a = math.radians(a0 + i * 15)
            pts.append((sx * hx + r * math.cos(a), sy * hy + r * math.sin(a)))
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]

def tongue(cx, by, w, h, sway, ph=0.0, n=48):
    left, right = [], []
    for i in range(n + 1):
        v = i / n
        hw = 0.5 * w * (1 - v) ** 0.75 * (1 + 0.9 * v * (1 - v))
        c = cx + sway * w * v ** 2 + 0.07 * w * math.sin(2 * math.pi * 1.2 * v + ph) * v
        left.append((c - hw, by - h * v)); right.append((c + hw, by - h * v))
    base = [(cx + 0.5 * w * math.cos(math.pi * k / 16), by + 0.3 * w * math.sin(math.pi * k / 16)) for k in range(17)]
    return left[::-1] + base + right

def draw_fire():
    fx, fy = FIRE
    box = (fx - 200, fy - 260, fx + 200, fy + 50)
    _, xx, yy = grid(*box)
    I = fire_I(xx, yy, R=150, gain=3.6)
    stones = []
    for i in range(9):
        a = 2 * math.pi * i / 9 + 0.35
        stones.append((fx + 128 * math.cos(a), fy + 2 + 26 * math.sin(a), 46 + 9 * math.sin(i * 2.3), 30 + 5 * math.cos(i * 1.7), 8 * math.sin(i * 3.1), math.sin(a)))
    def draw_stones(front):
        for (sx, sy, sw, shh, sa, s) in stones:
            if (s > 0) != front: continue
            sl, mo = mask_draw(box, poly(rot_rect(sx, sy, sw + 7, shh + 7, sa, 12)))
            _, m = mask_draw(box, poly(rot_rect(sx, sy, sw, shh, sa, 9)))
            _, mt = mask_draw(box, poly(rot_rect(sx, sy - shh * 0.24, sw - 8, shh * 0.42, sa, 6)))
            comp(sl, L((16, 12, 22)), mo)
            comp(sl, L((86, 78, 104)) * (AMB + I[..., None] * WARM * (0.32 if front else 0.75)), m)
            comp(sl, L((130, 118, 136)) * (AMB + I[..., None] * WARM * (0.6 if front else 1.0)), mt * 0.8)
    draw_stones(False)
    sl, _, _ = grid(*box)
    g = np.exp(-(((xx - fx) / 120) ** 2 + ((yy - fy) / 22) ** 2))
    img[sl] += g[..., None] * L((255, 120, 46)) * 0.7
    # embers bed
    for i in range(80):
        blob(fx + rng.normal(0, 40), fy - 4 + rng.normal(0, 6), rng.uniform(1.2, 2.8), L((255, 110 + rng.uniform(0, 80), 36)), rng.uniform(0.3, 1.5), target='img')
    def log(lx_, ly_, ll, lt, la, glow_ends=True):
        sl, mo = mask_draw(box, poly(rot_rect(lx_, ly_, ll + 7, lt + 7, la, 13)))
        _, m = mask_draw(box, poly(rot_rect(lx_, ly_, ll, lt, la, 10)))
        ca, sa_ = math.cos(math.radians(la)), math.sin(math.radians(la))
        _, mt = mask_draw(box, poly(rot_rect(lx_ + sa_ * lt * 0.2, ly_ - ca * lt * 0.2, ll - 12, lt * 0.36, la, 5)))
        comp(sl, L((14, 8, 6)), mo)
        comp(sl, L((98, 58, 34)) * (AMB * 0.7 + I[..., None] * WARM * 0.55), m)
        comp(sl, L((176, 108, 58)) * (AMB * 0.7 + I[..., None] * WARM * 0.9), mt * 0.85)
        # end grain: a ring + glowing heart on the end nearest the fire's middle
        for sg in (-1, 1):
            ex, ey = lx_ + sg * (ll / 2 - 7) * ca, ly_ + sg * (ll / 2 - 7) * sa_
            if math.hypot(ex - fx, ey - fy) < 70 and glow_ends:
                blob(ex, ey, 4.5, L((255, 120, 40)), 1.0, target='img'); blob(ex, ey, 12.0, L((255, 110, 40)), 0.2)
    # back logs, flames, front log
    log(fx - 44, fy - 12, 190, 32, -16)
    log(fx + 46, fy - 10, 184, 32, 18)
    FH = 0.86                                   # flame height (a cosy fire, about 2/3 of the duck)
    tg = [(fx, fy - 18, 104, 190 * FH, 0.08, 0.3), (fx - 40, fy - 14, 74, 128 * FH, -0.30, 1.7), (fx + 42, fy - 16, 78, 140 * FH, 0.28, 2.6),
          (fx - 76, fy - 6, 46, 70 * FH, -0.42, 0.9), (fx + 80, fy - 8, 46, 76 * FH, 0.40, 3.9), (fx + 10, fy - 22, 54, 226 * FH, -0.14, 5.1)]
    layers = [(1.00, (255, 84, 30), 1.4, 0.93), (0.78, (255, 128, 40), 1.9, 0.95), (0.56, (255, 176, 70), 2.3, 0.97), (0.30, (255, 220, 140), 2.7, 1.0)]
    for shrink, col, gain, op in layers:
        def fn(d, k, ox, oy, shrink=shrink):
            for (cx, by, w, hh, sw, ph) in tg:
                d.polygon(tp(tongue(cx, by + (1 - shrink) * 8, w * shrink, hh * (0.3 + 0.7 * shrink), sw, ph), k, ox, oy), fill=255)
        sl, m = mask_draw(box, fn)
        m = cv2.GaussianBlur(m, (0, 0), (0.5 + 1.6 * (1 - shrink)) * S)
        comp(sl, L(col) * gain, m * op)
        add_em(sl, (m * op)[..., None] * L(col) * gain * 0.5)
    for (cx, cy, w, hh, sw, ph) in []:
        sl, m = mask_draw(box, lambda d, k, ox, oy: d.polygon(tp(tongue(cx, cy, w, hh, sw, ph), k, ox, oy), fill=255))
        m = cv2.GaussianBlur(m, (0, 0), 1.0 * S)
        comp(sl, L((255, 140, 56)) * 1.9, m * 0.8)
        add_em(sl, m[..., None] * L((255, 130, 50)) * 0.9)
    log(fx + 2, fy + 6, 176, 34, 4)
    draw_stones(True)
    blob(fx, fy - 80, 56, L((255, 150, 60)), 0.55)
    blob(fx, fy - 70, 160, L((255, 120, 50)), 0.15)
    blob(fx, fy - 30, 380, L((255, 110, 50)), 0.03)

def sparks(n=36):
    fx, fy = FIRE
    for i in range(n):
        h = rng.uniform(0.04, 1.0) ** 1.3
        y = fy - 200 - h * 400
        x = fx + rng.normal(0, 30 + 110 * h) - 30 * h
        amp = (1 - h) ** 1.2 * rng.uniform(0.5, 1.6)
        col = L((255, 160 + 60 * rng.uniform(), 60))
        ln, ang = rng.uniform(4, 12), -math.pi / 2 + rng.normal(0, 0.35)
        for k in range(7):
            u = k / 6
            blob(x - math.cos(ang) * ln * u, y - math.sin(ang) * ln * u, 0.85, col, amp * (1 - 0.8 * u) * 1.4, target='img')
        blob(x, y, 4.0, col, amp * 0.22)

def smoke():
    sl, xx, yy = grid(760, 160, 1400, 720)
    t = np.clip((700 - yy) / 520, 0, 1)
    cx = FIRE[0] - 10 - 240 * t ** 1.6 + 26 * np.sin(t * 7)
    wdt = 24 + 140 * t
    n = 0.6 + 0.4 * np.sin(yy / 23 + xx / 51) * np.sin(yy / 37 - xx / 29)
    s = np.exp(-((xx - cx) / wdt) ** 2) * (1 - t) ** 0.8 * t ** 0.3 * 0.05 * n
    img[sl] += s[..., None] * L((176, 160, 214))

# ------------------------------------------------------------------ 7. the user (right foreground): box-style back, hood + scarf, never the face
def squircle(x0, y0, x1, y1, n=4.2, m=120, top_pinch=0.0):
    cx, cy, a, b = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    pts = []
    for i in range(m):
        th = 2 * math.pi * i / m
        c, s = math.cos(th), math.sin(th)
        x = a * np.sign(c) * abs(c) ** (2 / n); y = b * np.sign(s) * abs(s) ** (2 / n)
        if y < 0: x *= 1 - top_pinch * (-y / b) ** 2
        pts.append((cx + x, cy + y))
    return pts

def draw_user():
    """drawn into an empty layer, then defocused (the user is nearer than the focus plane at the duck) and laid over the scene"""
    U = USER
    hx0, hy0, hx1, hy1, tx0, ty0 = U['hx0'], U['hy0'], U['hx1'], U['hy1'], U['tx0'], U['ty0']
    box = (1250, 560, W + 60, H + 60)
    sl, xx, yy = grid(*box)
    bg = img[sl].copy()
    img[sl] = 0.0
    head = squircle(hx0, hy0, hx1, hy1, n=4.0, top_pinch=0.06)
    side = squircle(hx0 - 16, hy0 + 10, hx1 - 40, hy1 - 6, n=4.0, top_pinch=0.06)     # the left cheek of the box head, turned a little to the fire
    # shoulders slope away from the neck; the left one is rounded and catches the fire, the right one runs out of frame
    sh_l = [(tx0 + 70 - 70 * math.sin(math.pi / 2 * u), ty0 + 90 * (1 - math.cos(math.pi / 2 * u))) for u in np.linspace(0, 1, 12)]
    torso = [(hx0 + 40, hy1 - 12), (tx0 + 70, ty0)] + sh_l + [(tx0 - 14, H + 80), (W + 80, H + 80), (W + 80, hy1 + 70)] + \
            [(hx1 + 20 + 150 * u, hy1 + 4 + 60 * u ** 1.4) for u in np.linspace(1, 0, 10)] + [(hx1 - 30, hy1 - 12)]
    tside = [(tx0 + 60, ty0 + 2)] + [(tx0 + 60 - 80 * math.sin(math.pi / 2 * u), ty0 + 100 * (1 - math.cos(math.pi / 2 * u))) for u in np.linspace(0, 1, 12)] + \
            [(tx0 - 34, H + 80), (tx0 + 40, H + 80), (tx0 + 40, ty0 + 60)]
    _, mh = mask_draw(box, poly(head))
    _, mhs = mask_draw(box, poly(side))
    _, mt = mask_draw(box, poly(torso))
    _, mts = mask_draw(box, poly(tside))
    mts = mts * mt
    # scarf: a thick roll around the neck + a short tail over the left shoulder blade (the side toward the fire)
    roll = squircle(hx0 - 22, hy1 - 34, hx1 + 18, hy1 + 40, n=3.0)
    tail = [(hx0 + 20, hy1 + 18), (hx0 + 86, hy1 + 26), (hx0 + 80, hy1 + 96), (hx0 + 66, hy1 + 140), (hx0 + 46, hy1 + 131), (hx0 + 27, hy1 + 144), (hx0 + 10, hy1 + 134), (hx0 + 14, hy1 + 70)]
    _, mr = mask_draw(box, poly(roll))
    _, mtl = mask_draw(box, poly(tail))
    allm = np.clip(np.maximum.reduce([mh, mhs, mt, mr, mtl]), 0, 1)
    I = fire_I(xx, yy)
    INK = L((7, 6, 16))
    A = np.clip(dil(allm, 2.4), 0, 1)
    comp(sl, INK, A)
    tv = np.clip((yy - ty0) / 200, 0, 1)[..., None]
    comp(sl, L((19, 18, 40)) * (1 - 0.5 * tv), mt)
    comp(sl, L((150, 96, 80)) * (AMB * 0.25 + I[..., None] * WARM * 0.7) * (1 - 0.45 * tv), mts)
    hv = np.clip((yy - hy0) / (hy1 - hy0), 0, 1)[..., None]
    comp(sl, L((150, 96, 80)) * (AMB * 0.25 + I[..., None] * WARM * 0.8) * (1.05 - 0.4 * hv), mhs * np.clip(1 - mh, 0, 1))
    hu = np.clip((xx - hx0) / (hx1 - hx0), 0, 1)[..., None]
    comp(sl, L((25, 24, 52)) * (1.2 - 0.55 * hv - 0.25 * hu) + L((120, 70, 50)) * (I[..., None] * 0.05) * (1 - hu), mh)
    # hood seam, faint
    seam = np.exp(-((xx - (hx0 + hx1) / 2 - 8 - 0.05 * (yy - hy0)) / 1.5) ** 2) * (yy > hy0 + 30) * (yy < hy1 - 70) * mh
    img[sl] *= (1 - seam * 0.35)[..., None]
    # scarf colours: dark red, lit on the left
    sv = L((96, 32, 44))
    comp(sl, INK, np.clip(dil(np.maximum(mr, mtl), 2.0), 0, 1) * np.clip(1 - mh, 0, 1))
    comp(sl, sv * (AMB * 0.5 + I[..., None] * WARM * 0.45) * (1.0 - 0.35 * np.clip((yy - hy1) / 150, 0, 1))[..., None], mtl)
    comp(sl, sv * (AMB * 0.5 + I[..., None] * WARM * 0.55), mr)
    fold = (np.exp(-((yy - hy1 - 2 - 0.08 * (xx - hx0)) / 1.6) ** 2) + np.exp(-((yy - hy1 - 20 + 0.05 * (xx - hx0)) / 1.4) ** 2)) * mr
    img[sl] *= (1 - np.clip(fold, 0, 1) * 0.45)[..., None]
    # rims: warm on the edges facing the fire (left), cool skylight on top edges
    rw = rim(allm, unit(-1, 0.15), 4.0 * S) * allm
    img[sl] += (rw * np.clip(I, 0, 1.4))[..., None] * WARM * 1.0
    rc = rim(allm, (0.15, -1.0), 2.0 * S) * allm
    img[sl] += rc[..., None] * L((150, 150, 230)) * 0.2
    # defocus + lay over the scene
    sg = 2.0 * S
    P = cv2.GaussianBlur(img[sl], (0, 0), sg)
    Ab = cv2.GaussianBlur(A, (0, 0), sg)
    img[sl] = bg * (1 - Ab[..., None]) + P

# ------------------------------------------------------------------ 8. foreground: cliff-edge sand + camel thorn, defocused
def foreground():
    box = (-40, 860, 800, H + 40)
    sl, xx, yy = grid(*box)
    def fn(d, k, ox, oy):
        pts = [(-40, 1046)] + [(x, 1036 - 28 * math.exp(-((x - 210) / 180) ** 2) - 5 * math.sin(x / 57)) for x in range(-40, 801, 16)] + [(800, H + 40), (-40, H + 40)]
        d.polygon(tp(pts, k, ox, oy), fill=255)
        r = np.random.default_rng(7)
        for cx, cy, sc in ((96, 1010, 1.0), (262, 1020, 0.8), (500, 1040, 0.55)):
            for j in range(30):
                a = math.radians(-90 + r.normal(0, 40))
                ln = sc * r.uniform(40, 120)
                x1, y1 = cx + math.cos(a) * ln, cy + math.sin(a) * ln
                d.line(tp([(cx, cy), (x1, y1)], k, ox, oy), fill=255, width=max(1, int(3.0 * sc * k)))
                for q in range(3):
                    u = r.uniform(0.3, 0.9); bx, by = cx + (x1 - cx) * u, cy + (y1 - cy) * u
                    b = a + r.choice([-1, 1]) * r.uniform(0.5, 1.0)
                    d.line(tp([(bx, by), (bx + math.cos(b) * ln * 0.22, by + math.sin(b) * ln * 0.22)], k, ox, oy), fill=255, width=max(1, int(2.0 * sc * k)))
    _, m = mask_draw(box, fn)
    m = cv2.GaussianBlur(m, (0, 0), 2.6 * S)
    I = fire_I(xx, yy)
    rw = rim(m, unit(1, -0.4), 3 * S) * m
    col = L((12, 10, 26)) + (I * 0.04)[..., None] * WARM
    comp(sl, col, m)
    img[sl] += (rw * I * 0.25)[..., None] * WARM

# ------------------------------------------------------------------ 9. text
def glyph_patch(ch, size, angle=0.0):
    f = font(SERIF, size * S)
    pad = int(size * S * 1.1)
    w = int(size * S * 1.25) + 2 * pad
    im = Image.new('L', (w, w), 0)
    ImageDraw.Draw(im).text((w / 2, w / 2), ch, font=f, fill=255, anchor='mm')
    if angle: im = im.rotate(angle, resample=Image.BICUBIC, center=(w / 2, w / 2))
    a = np.asarray(im, np.float32) / 255.0
    return a, cv2.GaussianBlur(a, (0, 0), 0.32 * size * S), cv2.GaussianBlur(a, (0, 0), 0.08 * size * S), cv2.GaussianBlur(shift(a, 0, 0.04 * size * S), (0, 0), 0.18 * size * S), w

def patch_slice(ox, oy, w, h):
    a0, b0 = max(0, ox), min(WS, ox + w); c0, d0 = max(0, oy), min(HS, oy + h)
    return (slice(c0, d0), slice(a0, b0)), (slice(c0 - oy, d0 - oy), slice(a0 - ox, b0 - ox))

def put_glyph(ch, x, y, size, heat=0.0, angle=0.0, gold=0.0, alpha=1.0, shadow=0.42):
    """like the opening's StreamingTitle glyph: ivory / gold serif, warm halo, hot white when just emitted, soft dark drop shadow"""
    a, g1, g2, sh, w = glyph_patch(ch, size, angle)
    sl, ps = patch_slice(int(round(x * S - w / 2)), int(round(y * S - w / 2)), w, w)
    a, g1, g2, sh = a[ps], g1[ps], g2[ps], sh[ps]
    img[sl] *= (1 - np.clip(sh * shadow * alpha, 0, 1))[..., None]
    halo = L((255, 196, 110)) * 0.6 * (0.34 + 0.65 * heat + 0.25 * gold) * 1.5
    img[sl] += (g1 * alpha)[..., None] * halo
    img[sl] += (g2 * alpha * 0.5 * (0.18 + 0.65 * heat))[..., None] * L((255, 236, 200)) * 1.4
    base = L('#FFF5E6') * (1 - gold) + L('#FFC870') * gold
    hw = min(1.0, heat * 0.9)
    comp(sl, (base * (1 - hw) + L('#FFFFFF') * hw) * (1.2 + 0.9 * heat), a * alpha)
    add_em(sl, (g1 * alpha)[..., None] * halo * 0.7)

Q = '唐僧西行时，差点渴死在哪儿？'
ARC = ((1604, 578), (1480, 262), (1086, 500), (EYE[0] + 8, EYE[1] - 2))   # cubic: user's head -> over the fire -> the duck's right eye
def cubic(t):
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = ARC
    u = 1 - t
    return (u ** 3 * x0 + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t ** 3 * x3, u ** 3 * y0 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t ** 3 * y3)

def draw_question():
    ts = np.linspace(0, 1, 2001)
    P = np.array([cubic(t) for t in ts])
    seg = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    Ltot = seg[-1]
    gx, gy = np.gradient(P[:, 0]), np.gradient(P[:, 1])
    size_at = lambda s: 64 - 33 * (s / Ltot) ** 0.9
    pos, s = [], Ltot - 50
    for i, ch in enumerate(Q):
        sz = size_at(s)
        pos.append((ch, s, sz))
        nxt = Q[i + 1] if i + 1 < len(Q) else ''
        s -= sz * (0.70 if ch == '，' or nxt == '，' else 1.08)
    # ember dust along the arc (a little wider near the user, where the glyphs are fresh)
    for k in range(300):
        u = rng.uniform(0, 1) ** 0.8
        t = float(np.interp(u * Ltot, seg, ts)); x, y = cubic(t)
        j = int(t * 2000); nn = math.hypot(gx[j], gy[j]); nx, ny = -gy[j] / nn, gx[j] / nn
        n = rng.normal(0, 6 + 9 * (1 - u))
        blob(x + nx * n, y + ny * n, rng.uniform(0.6, 1.2), L((255, 190, 110)), rng.uniform(0.08, 0.45) * (0.4 + 0.6 * (1 - u)), target='img')
    nG = len(pos)
    out = []
    for i, (ch, s, sz) in enumerate(pos):
        t = float(np.interp(s, seg, ts)); x, y = cubic(t)
        j = int(t * 2000)
        ang = math.degrees(math.atan2(-gy[j], -gx[j]))    # direction of flight (towards the duck), screen angle
        tilt = -ang * 0.22 if abs(ang) < 90 else 0.0
        heat = math.exp(-0.42 * (nG - 1 - i))
        gx_, gy_ = x, y
        if ch == '，':                                   # the comma's ink sits bottom-left in its em box: slide it into the gap
            nn = math.hypot(gx[j], gy[j]); gx_, gy_ = x - gx[j] / nn * 0.3 * sz, y - gy[j] / nn * 0.3 * sz
        put_glyph(ch, gx_, gy_, sz, heat=heat, angle=tilt, gold=0.2 * (1 - i / nG))
        for q in range(9):
            tt = max(0.0, t - 0.0042 * (q + 1))
            ex, ey = cubic(tt)
            blob(ex, ey + sz * 0.34, 0.9, L((255, 200, 120)), 0.22 * (1 - (q + 1) / 10) * (0.5 + heat), target='img')
        out.append((ch, x, y, sz))
    # the cursor bead where the words leave the user's head (the opening's StreamingTitle cursor)
    # a faint light thread the words ride on, brightest near the user, fading into the duck's eye
    for t in np.linspace(0.0, 0.985, 520):
        x, y = cubic(float(t))
        blob(x, y, 0.9, L((255, 214, 150)), 0.10 * (1 - t) ** 0.7 + 0.02, target='img')
        blob(x, y, 3.0, L((255, 190, 110)), 0.012 * (1 - t) + 0.003)
    bx, by = cubic(0.0)
    blob(bx, by, 2.2, L((255, 255, 255)), 1.6, target='img')
    blob(bx, by, 4.5, L('#FFE2A8'), 0.55, target='img')
    blob(bx, by, 9.0, L('#FFE2A8'), 0.5)
    blob(bx, by, 26.0, L((255, 196, 110)), 0.08)
    return out, (bx, by)

ANS = [[('莫贺延碛', 'gold'), ('。玄奘在那里四夜五日滴水未进', ''), ('①', 'bead'), ('，', '')],
       [('那是八百里沙河', ''), ('②', 'bead'), ('。', ''), ('·', 'cursor')]]
BUB = (836, 236, 1736, 404)   # clear of the horse's muzzle

def draw_bubble():
    x0, y0, x1, y1 = BUB
    r = (y1 - y0) / 2
    box = (x0 - 70, y0 - 70, x1 + 70, y1 + 70)
    sl, m = mask_draw(box, rrect(x0, y0, x1, y1, r))
    _, xx, yy = grid(*box)
    bg = img[sl].copy()
    img[sl] = bg * (1 - m[..., None]) + cv2.GaussianBlur(bg, (0, 0), 7 * S) * m[..., None]
    v = np.clip((yy - y0) / (y1 - y0), 0, 1)[..., None]
    img[sl] = img[sl] * (1 - m[..., None] * 0.30) + L((255, 176, 96)) * (0.20 - 0.08 * v) * m[..., None]
    e = np.clip(m - cv2.GaussianBlur(cv2.erode(m, np.ones((int(6 * S) | 1,) * 2, np.uint8)), (0, 0), 9 * S), 0, 1)
    img[sl] += (e * 0.18)[..., None] * L((255, 200, 130))
    _, mr = mask_draw(box, rrect(x0, y0, x1, y1, r, outline=2.0))
    img[sl] += (mr * 0.5)[..., None] * L((255, 222, 168)) * 1.2
    add_em(sl, (mr * 0.3 + m * 0.05)[..., None] * L((255, 180, 100)))
    og = cv2.GaussianBlur(m, (0, 0), 22 * S)
    img[sl] += (np.clip(og - m, 0, 1) * 0.10)[..., None] * L((255, 170, 90))
    size = 39
    f = font(SERIF, size * S)
    dt = ImageDraw.Draw(Image.new('L', (8, 8)))
    def width(parts):
        return sum(size * 0.72 if k == 'bead' else size * 0.5 if k == 'cursor' else dt.textlength(t_, font=f) / S for t_, k in parts)
    lh, cy = size * 1.55, (y0 + y1) / 2
    xl = (x0 + x1) / 2 - width(ANS[0]) / 2
    beads, cursor = [], None
    for li, parts in enumerate(ANS):
        x = xl
        y = cy + (li - 0.5) * lh
        for t_, kind in parts:
            if kind == 'bead':
                beads.append((x + size * 0.36, y + size * 0.04)); x += size * 0.72; continue
            if kind == 'cursor':
                cursor = (x + size * 0.24, y + size * 0.08)
                blob(*cursor, size * 0.07, L((255, 255, 255)), 3.0, target='img')
                blob(*cursor, size * 0.16, L((255, 226, 168)), 0.9, target='img')
                blob(*cursor, size * 0.5, L((255, 190, 110)), 0.35)
                x += size * 0.5; continue
            for ch in t_:
                cw = dt.textlength(ch, font=f) / S
                put_glyph(ch, x + cw / 2, y, size, gold=1.0 if kind == 'gold' else 0.0, shadow=0.3)
                x += cw
    fnum = font(SANS_M, 17 * S)
    for i, (bx, by) in enumerate(beads):
        rr = size * 0.31
        sl2, xx2, yy2 = grid(bx - rr - 3, by - rr - 3, bx + rr + 3, by + rr + 3)
        d2 = np.sqrt((xx2 - bx) ** 2 + (yy2 - by) ** 2)
        cov = np.clip((rr - d2) * S + 0.5, 0, 1)
        sh_ = np.clip(np.sqrt((xx2 - bx + rr * 0.35) ** 2 + (yy2 - by + rr * 0.4) ** 2) / rr, 0, 1)[..., None]
        comp(sl2, L((255, 214, 140)) * (2.6 - 1.4 * sh_) * L((255, 170, 70)), cov)
        blob(bx, by, rr * 1.6, L((255, 170, 70)), 0.5)
        blob(bx, by, rr * 4.0, L((255, 160, 60)), 0.10)
        n = int(rr * 2 * S) + 6
        im = Image.new('L', (n, n), 0)
        ImageDraw.Draw(im).text((n / 2, n / 2 + 0.3 * S), str(i + 1), font=fnum, fill=255, anchor='mm')
        a = np.asarray(im, np.float32) / 255.0
        s3, ps = patch_slice(int(round(bx * S - n / 2)), int(round(by * S - n / 2)), n, n)
        comp(s3, L((96, 46, 10)), a[ps] * 0.9)
    return beads, cursor

# ================================================================== build
sky()
dune_layer(F0, (70, 57, 136), (60, 49, 120), (150, 140, 222), 1.3, band=70)
dune_layer(F1, (56, 45, 116), (48, 39, 102), (140, 130, 212), 1.4)
beacon(1876, 1.0); beacon(1210, 0.75)
dune_layer(F2, (47, 38, 100), (40, 32, 88), (122, 112, 196), 1.2)
ground()
smoke()
print('bg %.1fs' % (time.time() - t0), flush=True)
duck = duck_sprite()
_sl, _rgb, _a, _x, _y = place_sprite(duck, DX0, DY0, DUCK_S)
duck_alpha = np.zeros((HS, WS), np.float32); duck_alpha[_sl] = _a
del _rgb, _x, _y
draw_horse(duck_alpha)
del duck_alpha
draw_lantern()
draw_bag()
draw_duck(duck)
print('chars %.1fs' % (time.time() - t0), flush=True)
draw_fire()
sparks()
print('fire %.1fs' % (time.time() - t0), flush=True)
info = {'which': WHICH, 'eye': EYE, 'lamp': LAMP, 'star2': STAR2, 'star7': STAR7, 'fire': FIRE, 'user': USER, 'duck_cx': DUCK_CX, 'duck_box': DUCK_BOX,
        'duck_top': DY0, 'horse': (HX, HY, HX + 778 * HORSE_S, HY + 709 * HORSE_S), 'bag': BAG, 'arc': ARC, 'bubble': BUB}
if ASK: info['glyphs'], info['cursor'] = draw_question()
else:
    b, c = draw_bubble(); info['beads'] = b; info['cursor'] = c
draw_user()
foreground()
print('text/user %.1fs' % (time.time() - t0), flush=True)

# ------------------------------------------------------------------ bloom, tone, grain
small = cv2.resize(img, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
src = EM + np.maximum(small - 0.85, 0) * 0.5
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
disp = disp * (1 - 0.30 * np.clip(rr, 0, 1.6) ** 1.4)[..., None]
disp = np.clip(disp + np.random.default_rng(3).normal(0, 0.010, (H, W, 1)).astype(np.float32) * (0.5 + 0.5 * disp), 0, 1)
OUT = '/data/ch2_concept/out24/camp_%s' % WHICH
Image.fromarray((disp * 255 + 0.5).astype(np.uint8)).save(OUT + '_raw.png')
json.dump(info, open(OUT + '_info.json', 'w'), ensure_ascii=False, default=lambda o: o.tolist() if hasattr(o, 'tolist') else float(o))
print('done %.1fs' % (time.time() - t0))
