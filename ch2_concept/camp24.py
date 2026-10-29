#!/usr/bin/env python3
"""
第 24 轮 · 崖顶篝火关键帧（过肩对坐：用户在右前景，篝火在中间偏右，小黄鸭坐在火左边的鞍袋上，方块马侧身站在它身后）
  python3 camp24.py ask|answer [S=2]
  ask    = F0b · 0:03     提问：问题从用户头上逐字飘起，像火星，划弧越过火堆，从右往左飞进小黄鸭的右眼（像弹幕，读的顺序才对）
  answer = F11 · 1:04.8   回答：答案珠在火堆上方压扁成暖色胶囊，整句出完；小黄鸭「眯眼笑」，马「开心」
环境（天空、沙海、烽燧、崖顶后沿、营地地面、崖沿缺口）在 camp25_env.py（第 25 轮续四，视平线 540 → 470），这里只画人物
输出 out24/camp_<which>_raw.png（1920×1080，S 倍超采样后缩回）；标注版、干净版由 camp24_notes.py 出
CAMP_DUMP_ENV=1：另存人物之前的环境层和平面编号（out24/camp_<which>_env.npy / _pid.npy，量指标用）
CAMP_PAD=左,上,右,下（终像素，偶数）：画布四周留边（第 27 轮：Ch2Camp 镜头退远、压低时，近处几层会露出画框外的部分）：
  地面、沙海、崖沿缺口往外延伸，用户补上背影的下半截（坐在崖沿上），用户也挡火光、在身后的地上投影；画框里由 camp25_layers.py 换回定稿的层
CAMP_MOTION=1（第 27 轮续三，配合拆层）：会动的东西各成一组（camp25_env），火星、问题（字、火屑、光线、光标）的参数记进 _info.json；
  CAMP_FIRE_FRAMES=N 再渲 N - 1 帧火苗（fire_f01…，火舌的高矮、摆动随相位变，第 0 帧就是定稿）；CAMP_SCARF_FRAMES=N 再渲 N - 1 帧围巾尾巴飘（user_f01…）
  CAMP_FIRE_GAIN / CAMP_LAMP_GAIN（默认 1）：火光、马灯的光乘这个数（0 = 关，拆出它们那一份，Ch2Camp 拿来闪）
  CAMP_DUCK_EYE / CAMP_HORSE_EYET（第 27 轮第 4 步）：换表情渲（3.2 s 接住：小黄鸭 daimeng「呆萌」、马 eyeT 4.95「惊讶」，要先渲 out/horsestand15_4.95）
CAMP_LAYERS=<目录> BG=0|1：拆层模式（第 25 轮续四 · 第 4 步），每组画在新的常数画布上存成 <目录>/<which>_<组>_bg<BG>.npy，不出整帧；
  由 camp25_layers.py 调用（黑底、白底各一遍，相减得 alpha），camp25_parallax.py 用这些层出视差测试
依赖：方块马的透明 PNG（harness-rag-opening/out/ 不入库，沙盒重置后重渲）：
  cd harness-rag-opening
  for E in 3.183 5.3 4.95; do PROPS='{"T":3.183,"eyeT":'$E'}' BUNDLE=out/bundle_dev BUNDLE_OUT=out/bundle_dev COMP=MascotPose FRAMES=0 SCALE=1.5 FMT=png node scripts/stills.mjs out/horsestand15_$E; done
  （3.183 = 正常眼，5.3 = 开心，4.95 = 惊讶）
"""
import sys, math, time, json, os, copy
import numpy as np, cv2
from PIL import Image, ImageDraw
sys.path.insert(0, '/data/ch2_concept')
from core import font, SERIF, SANS_R, SANS_M
import mascot24 as M
import camp25_env

WHICH = sys.argv[1] if len(sys.argv) > 1 else 'ask'
S = int(sys.argv[2]) if len(sys.argv) > 2 else 2
ASK = WHICH == 'ask'
W, H = 1920, 1080
PAD = tuple(int(v) for v in os.environ.get('CAMP_PAD', '0,0,0,0').split(','))
PL, PT, PR, PB = PAD                       # r27: canvas margin around the frame (final px); frame px (x, y) sits at canvas (x + PL, y + PT)
PADDED = any(PAD)
MOTION = os.environ.get('CAMP_MOTION') == '1'
FIRE_GAIN = float(os.environ.get('CAMP_FIRE_GAIN', '1'))
LAMP_GAIN = float(os.environ.get('CAMP_LAMP_GAIN', '1'))
FIRE_FRAMES = int(os.environ.get('CAMP_FIRE_FRAMES', '0'))
SCARF_FRAMES = int(os.environ.get('CAMP_SCARF_FRAMES', '0'))
MOTION_INFO = {}                           # r27: what the moving parts look like at 0:03 (the keyframe), for Ch2Camp
WS, HS = (W + PL + PR) * S, (H + PT + PB) * S
rng = np.random.default_rng(24)
t0 = time.time()

def L(c):
    """sRGB (tuple 0-255 or '#rrggbb') -> linear float3"""
    if isinstance(c, str): c = tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    return (np.asarray(c, np.float32) / 255.0) ** 2.2

# ------------------------------------------------------------------ layout (final px)
HOR = 470                                  # eye line (r25 续四: 540 -> 470, everything past the brow lies below it; camp25_env.py)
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
DUCK_EYE = os.environ.get('CAMP_DUCK_EYE') or ('normal' if ASK else 'miyanxiao')     # r27 step 4: the expression renders
HORSE_EYET = os.environ.get('CAMP_HORSE_EYET') or ('3.183' if ASK else '5.3')
DUCK_BEAK = float(os.environ.get('CAMP_DUCK_BEAK', '0'))                         # r27 step 5: talking (the beak open 0..1)
_ed = M.D['eyes']['daimeng']['eye_1']['rect']                                     # r27 step 4: the 呆萌 right eye (Ch2Camp pushes into it)
EYE_DAIMENG = (DX0 + (_ed['x'] + M.D['eyeShift'][0] * LOOK) * DUCK_S, DY0 + _ed['y'] * DUCK_S, _ed['w'] * DUCK_S, _ed['h'] * DUCK_S)
LANT = (HX + 400 * HORSE_S, HY + 380 * HORSE_S)   # lantern pivot: front-bottom corner of the saddle
LK = 1.5 * HORSE_S                         # lantern = the opening's HorseLantern x LK
LAMP = (LANT[0], LANT[1] + (30 + 14) * LK) # glass centre
STAR2, STAR7 = (1078, 132), (1300, 90)     # #02 / #07, faint amber above the fire
USER = dict(hx0=1482, hy0=598, hx1=1754, hy1=868, tx0=1352, ty0=884)
# camp gear (r25 续四 · 第 3 步)
WSKIN = (330, 532)                          # the waterskin's strap meets the back of the saddle here
ROLL = (436, 888, 620, 948)                 # bedroll on the ground, left of the bag (in the firelight)
WOOD = [(1290, 982, 1408, 972, 17), (1298, 962, 1402, 980, 15), (1308, 948, 1394, 950, 14), (1336, 992, 1372, 926, 12)]     # firewood right of the fire, partly behind the user's shoulder: sticks (x0, y0, x1, y1, thickness)

img = np.zeros((HS, WS, 3), np.float32)    # linear radiance, S-res
EM = np.zeros(((H + PT + PB) // 2, (W + PL + PR) // 2, 3), np.float32)   # emissive at final/2 -> bloom

# ------------------------------------------------------------------ helpers
def grid(x0, y0, x1, y1):
    a, b = max(0, int(math.floor((x0 + PL) * S))), min(WS, int(math.ceil((x1 + PL) * S)))
    c, d = max(0, int(math.floor((y0 + PT) * S))), min(HS, int(math.ceil((y1 + PT) * S)))
    yy, xx = np.mgrid[c:d, a:b].astype(np.float32)
    return (slice(c, d), slice(a, b)), (xx + 0.5) / S - PL, (yy + 0.5) / S - PT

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
    ex1, ey1 = min(EM.shape[1], ex + tw), min(EM.shape[0], ey + th)
    EM[ey:ey1, ex:ex1] += small[:ey1 - ey, :ex1 - ex]

def mask_draw(box, fn, ss=2):
    """AA mask over the S-res box; fn(draw, k, ox, oy): final-px p -> (p - o) * k"""
    sl, _, _ = grid(*box)
    ys, xs = sl
    w, h = xs.stop - xs.start, ys.stop - ys.start
    k = S * ss
    im = Image.new('L', (w * ss, h * ss), 0)
    fn(ImageDraw.Draw(im), k, xs.start / S - PL, ys.start / S - PT)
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
        cx, cy, s2 = (x + PL) / 2, (y + PT) / 2, max(0.35, sig / 2)
        r = int(s2 * 4 + 3)
        x0, x1 = max(0, int(cx - r)), min(EM.shape[1], int(cx + r + 1)); y0, y1 = max(0, int(cy - r)), min(EM.shape[0], int(cy + r + 1))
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
    return FIRE_GAIN * gain * (1 + d2 / (R * R)) ** -p

def lamp_I(xx, yy, R=80.0, gain=1.0):
    d2 = (xx - LAMP[0]) ** 2 + (yy - LAMP[1]) ** 2
    return LAMP_GAIN * gain / (1 + d2 / (R * R))

# ------------------------------------------------------------------ 1–3. environment: camp25_env.py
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
    ox, oy = int(round((x + PL) * S)), int(round((y + PT) * S))
    a0, b0 = max(0, ox), min(WS, ox + tw); c0, d0 = max(0, oy), min(HS, oy + th)
    sl = (slice(c0, d0), slice(a0, b0))
    yy, xx = np.mgrid[c0:d0, a0:b0].astype(np.float32)
    sub = im[c0 - oy:d0 - oy, a0 - ox:b0 - ox]
    return sl, sub[..., :3] ** 2.2, sub[..., 3].copy(), (xx + 0.5) / S - PL, (yy + 0.5) / S - PT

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
def draw_horse(duck_alpha, duckbag):
    h = M.horse(HORSE_EYET, flip=False)
    sl, rgb, a, xx, yy = place_sprite(h, HX, HY, HORSE_S)
    ys, xs = sl
    # the duck's shadow thrown back onto the horse's chest (round 24: fire in front, low, to the right)
    da = duck_alpha[ys, xs]
    cx, cy = (LF[0] + PL - xs.start / S) * S, (LF[1] + PT - ys.start / S) * S
    k = 1.25
    Mx = np.float32([[k, 0, cx * (1 - k) - 20 * S], [0, k, cy * (1 - k) - 12 * S]])
    sh = cv2.GaussianBlur(cv2.warpAffine(da, Mx, (da.shape[1], da.shape[0]), flags=cv2.INTER_LINEAR), (0, 0), 8 * S) * 0.8
    # r25 续四: plus the ray-tested fire shadow of the duck + its bag (same test as the ground's long shadows, camp25_env):
    # the horse stands in the bag's shadow, so its lower legs darken with the ground
    sh = np.maximum(sh, cv2.GaussianBlur(camp25_env.billboard_shadow(duckbag, BAG[3] - 8, xx, yy, HY + 709 * HORSE_S), (0, 0), 2 * S) * 0.85)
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
    c0, c1, c2 = L('#FFF4C8') * 2.4 * LAMP_GAIN, L('#FFC766') * 1.8 * LAMP_GAIN, L('#D9782E') * 1.2 * LAMP_GAIN
    comp(sl, np.where(u < 0.45, c0 * (1 - u / 0.45) + c1 * (u / 0.45), c1 * (1 - (u - 0.45) / 0.55) + c2 * ((u - 0.45) / 0.55)), cov)
    def flame(d, kk, ox, oy):
        side = [(3.3 * math.sin(math.pi * s) * (1 - 0.3 * s), gy + 3 + 14.5 * s) for s in np.linspace(0, 1, 25)]
        pts = [P(px, py) for px, py in side] + [P(-px, py) for px, py in reversed(side)]
        d.polygon(tp(pts, kk, ox, oy), fill=255)
    sl, m = mask_draw(box, flame)
    comp(sl, L('#FFF8E2') * 3.2 * LAMP_GAIN, m * 0.95)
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
    comp(sl, L('#FFC58A') * 1.4 * LAMP_GAIN, m * 0.7)
    cx, cy = LAMP
    blob(cx, cy, 6 * k, L((255, 214, 150)), 1.0 * LAMP_GAIN)
    blob(cx, cy, 22 * k, L((255, 166, 80)), 0.26 * LAMP_GAIN)
    blob(cx, cy, 70 * k, L((255, 140, 60)), 0.05 * LAMP_GAIN)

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
    return M.duck(DUCK_EYE, lx=LOOK, ly=0.0, dangle=1.0, beak=DUCK_BEAK)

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

# ------------------------------------------------------------------ 5b. camp gear: a half-empty waterskin on the saddle, a bedroll, firewood
WOOD_BOX = (min(q[0] for q in WOOD) - 14, min(min(q[1], q[3]) for q in WOOD) - 14, max(q[2] for q in WOOD) + 14, max(max(q[1], q[3]) for q in WOOD) + 14)

def roll_mask():
    x0, y0, x1, y1 = ROLL
    return mask_draw((x0 - 8, y0 - 8, x1 + 8, y1 + 8), rrect(x0, y0, x1, y1, (y1 - y0) / 2))

def wood_draw(widen=0.0):
    def fn(d, k, ox, oy):
        for (ax, ay, bx, by, w) in WOOD:
            ww = w + widen
            d.line(tp([(ax, ay), (bx, by)], k, ox, oy), fill=255, width=max(1, int(ww * k)))
            for (cx, cy) in ((ax, ay), (bx, by)):
                q = tp([(cx - ww / 2, cy - ww / 2), (cx + ww / 2, cy + ww / 2)], k, ox, oy); d.ellipse([q[0], q[1]], fill=255)
    return fn

def full_alpha(sl, m):
    A = np.zeros((HS, WS), np.float32); A[sl] = m
    return A

def draw_waterskin():
    """a goatskin water bag hanging behind the saddle, half empty: it sags, with creases (the question is about thirst)"""
    sx, sy = WSKIN
    cx, top = sx - 4, sy + 16
    body = [(cx - 7, top), (cx + 7, top), (cx + 19, top + 15), (cx + 33, top + 46), (cx + 34, top + 70), (cx + 25, top + 87), (cx + 4, top + 93),
            (cx - 18, top + 89), (cx - 30, top + 74), (cx - 27, top + 52), (cx - 21, top + 40), (cx - 25, top + 26), (cx - 17, top + 14), (cx - 7, top + 9)]
    box = (cx - 50, sy - 20, cx + 50, top + 110)
    sl, xx, yy = grid(*box)
    INK = L((30, 18, 12))
    _, mstrap = mask_draw(box, lambda d, k, ox, oy: d.line(tp([(sx + 10, sy - 6), (cx + 2, top + 2)], k, ox, oy), fill=255, width=max(1, int(3.2 * k))))
    comp(sl, INK, mstrap)
    _, mo = mask_draw(box, poly(body))
    comp(sl, INK, np.clip(dil(mo, 1.6), 0, 1))
    I = fire_I(xx, yy); Il = lamp_I(xx, yy)
    v = np.clip((yy - top) / 93, 0, 1)[..., None]
    lit = L((134, 84, 48)) * (AMB + I[..., None] * WARM * 0.8 + Il[..., None] * LAMPC * 0.9) * (1.08 - 0.30 * v)
    comp(sl, lit, mo)
    # creases where the skin sags (half empty) + a worn highlight on the belly facing the lantern
    _, mc = mask_draw(box, lambda d, k, ox, oy: [d.line(tp([(cx - 20 + 2 * i, top + 46 + 13 * i), (cx + 4, top + 52 + 13 * i), (cx + 26 - 3 * i, top + 47 + 13 * i)], k, ox, oy),
                                                          fill=255, width=max(1, int(1.6 * k)), joint='curve') for i in range(3)])
    comp(sl, INK * 1.0, mc * mo * 0.75)
    hl = np.exp(-(((xx - cx - 16) / 9) ** 2 + ((yy - top - 58) / 16) ** 2)) * mo
    img[sl] += (hl * 0.6)[..., None] * L((210, 160, 110)) * (0.3 + Il[..., None] * 0.8)
    # neck: a cord tie and a wooden stopper
    _, mn = mask_draw(box, rrect(cx - 7, top - 7, cx + 7, top + 4, 2))
    comp(sl, L((70, 46, 28)) * (AMB + Il[..., None] * LAMPC * 0.8), mn)
    _, mt = mask_draw(box, lambda d, k, ox, oy: d.line(tp([(cx - 9, top + 6), (cx + 9, top + 7)], k, ox, oy), fill=255, width=max(1, int(2.0 * k))))
    comp(sl, L((200, 170, 120)) * (AMB + Il[..., None] * LAMPC), mt)
    img[sl] += (rim(mo, (-0.3, -0.95), 2.0 * S) * mo * 0.22)[..., None] * L((170, 176, 255))      # cool skylight on the upper-left edge

def draw_bedroll():
    """a rolled wool blanket on the ground, strapped; the fire lights its right shoulder, the spiral end faces away"""
    x0, y0, x1, y1 = ROLL
    r = (y1 - y0) / 2
    box = (x0 - 12, y0 - 12, x1 + 12, y1 + 12)
    shadow_ellipse((x0 + x1) / 2, y1 - 1, (x1 - x0) / 2 + 8, 5, 0.55)
    sl, mo = mask_draw(box, rrect(x0 - 2.5, y0 - 2.5, x1 + 2.5, y1 + 2.5, r + 2.5))
    _, m = mask_draw(box, rrect(x0, y0, x1, y1, r))
    _, xx, yy = grid(*box)
    INK = L((28, 18, 14))
    comp(sl, INK, mo)
    I = fire_I(xx, yy); Il = lamp_I(xx, yy)
    v = np.clip((yy - y0) / (y1 - y0), 0, 1)
    u = np.clip((xx - x0) / (x1 - x0), 0, 1)
    shade = (1.05 - 0.85 * np.abs(v - 0.32) ** 1.2 * 1.6) * (0.62 + 0.38 * u)   # a cylinder: lit on its upper flank, toward the fire (right)
    shade = np.clip(shade, 0.18, 1.1)
    base = np.broadcast_to(L((168, 128, 86)), xx.shape + (3,)).copy()
    for uc, wdt, col in ((0.24, 0.03, (112, 52, 46)), (0.76, 0.03, (112, 52, 46)), (0.5, 0.018, (60, 60, 84))):
        band = (np.abs(u - uc) < wdt)[..., None]
        base = np.where(band, L(col), base)
    light = AMB * 0.9 + I[..., None] * WARM * 0.85 + Il[..., None] * LAMPC * 0.4
    comp(sl, base * light * shade[..., None], m)
    for uc in (0.37, 0.63):                                                  # leather straps with a buckle
        xs_ = x0 + uc * (x1 - x0)
        _, ms = mask_draw(box, rrect(xs_ - 5, y0 - 1.5, xs_ + 5, y1 + 1.5, 2))
        comp(sl, L((64, 40, 24)) * light * shade[..., None], ms)
        _, mb = mask_draw(box, rrect(xs_ - 6, y0 + r * 0.55, xs_ + 6, y0 + r * 0.95, 1.5, outline=1.4))
        comp(sl, L((220, 180, 110)) * light, mb * 0.8)
    # the spiral end (away from the fire)
    ex, ey, erx, ery = x0 + r * 0.5, (y0 + y1) / 2, r * 0.48, r * 0.92
    _, me = mask_draw(box, lambda d, k, ox, oy: d.ellipse([tp([(ex - erx, ey - ery)], k, ox, oy)[0], tp([(ex + erx, ey + ery)], k, ox, oy)[0]], fill=255))
    comp(sl, L((150, 112, 74)) * light * 0.75, me * m)
    sp = [(ex + erx * 0.85 * (1 - a / 15) * math.cos(a), ey + ery * 0.85 * (1 - a / 15) * math.sin(a)) for a in np.linspace(0, 13, 60)]
    _, msp = mask_draw(box, lambda d, k, ox, oy: d.line(tp(sp, k, ox, oy), fill=255, width=max(1, int(1.4 * k)), joint='curve'))
    comp(sl, INK, msp * me * 0.8)
    rw = rim(m, unit(1, -0.35), 3.0 * S) * m
    img[sl] += (rw * np.clip(I, 0, 1.5))[..., None] * WARM * 0.5
    img[sl] += (rim(m, (-0.2, -0.98), 1.6 * S) * m * 0.18)[..., None] * L((170, 176, 255))

def draw_woodpile():
    """dry tamarisk / poplar sticks by the fire, close enough to be lit hard: warm tops, dark undersides, pale cut ends"""
    box = WOOD_BOX
    sl, mo = mask_draw(box, wood_draw(3.0))
    _, m = mask_draw(box, wood_draw(0.0))
    _, xx, yy = grid(*box)
    shadow_ellipse((box[0] + box[2]) / 2, max(max(q[1], q[3]) for q in WOOD) - 4, (box[2] - box[0]) / 2, 6, 0.5)
    comp(sl, L((22, 14, 10)), mo)
    I = fire_I(xx, yy)
    v = np.clip((yy - box[1]) / (box[3] - box[1]), 0, 1)[..., None]
    comp(sl, L((62, 42, 28)) * (AMB * 0.8 + I[..., None] * WARM * 0.45) * (1.1 - 0.4 * v), m)
    # each stick: a lit top edge, a pale cut end on the end nearer the fire
    for (ax, ay, bx, by, w) in WOOD:
        dx, dy = bx - ax, by - ay; n = math.hypot(dx, dy); nx, ny = -dy / n, dx / n
        if ny > 0: nx, ny = -nx, -ny
        _, mt = mask_draw(box, lambda d, k, ox, oy: d.line(tp([(ax + nx * w * 0.28, ay + ny * w * 0.28), (bx + nx * w * 0.28, by + ny * w * 0.28)], k, ox, oy),
                                                          fill=255, width=max(1, int(w * 0.32 * k))))
        comp(sl, L((150, 102, 62)) * (AMB * 0.6 + I[..., None] * WARM * 0.75), mt * m * 0.7)
        if w < 15: continue                                                   # cut ends only on the two thick logs
        ex, ey = (ax, ay) if math.hypot(ax - FIRE[0], ay - FIRE[1]) < math.hypot(bx - FIRE[0], by - FIRE[1]) else (bx, by)
        _, me = mask_draw(box, lambda d, k, ox, oy: d.ellipse([tp([(ex - w * 0.3, ey - w * 0.38)], k, ox, oy)[0], tp([(ex + w * 0.3, ey + w * 0.38)], k, ox, oy)[0]], fill=255))
        comp(sl, L((176, 140, 96)) * (AMB * 0.6 + I[..., None] * WARM * 0.6), me * 0.9)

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

STONES = []                                 # the fire ring: (x, y, w, h, angle, sin a); also throws short shadows (camp25_env)
for i in range(9):
    a = 2 * math.pi * i / 9 + 0.35
    STONES.append((FIRE[0] + 128 * math.cos(a), FIRE[1] + 2 + 26 * math.sin(a), 46 + 9 * math.sin(i * 2.3), 30 + 5 * math.cos(i * 1.7), 8 * math.sin(i * 3.1), math.sin(a)))

FIRE_PH = np.random.default_rng(91).uniform(0, 2 * math.pi, (6, 4))   # r27: each tongue's flicker phases
FIRE_ENERGY = [0.0]                         # r27: the flames' light (luminance x coverage) of the last draw_fire

def draw_fire(phase=0.0, rng_=None):
    """phase in [0, 1): the flames' heights, sway and wiggle loop over a cycle (r27, Ch2Camp); phase 0 is the keyframe's fire"""
    R_ = rng if rng_ is None else rng_
    fx, fy = FIRE
    box = (fx - 200, fy - 260, fx + 200, fy + 50)
    _, xx, yy = grid(*box)
    I = fire_I(xx, yy, R=150, gain=3.6)
    stones = STONES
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
        blob(fx + R_.normal(0, 40), fy - 4 + R_.normal(0, 6), R_.uniform(1.2, 2.8), L((255, 110 + R_.uniform(0, 80), 36)), R_.uniform(0.3, 1.5), target='img')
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
    if phase:                                       # r27: each tongue rises and falls, leans and wiggles; integer cycles, so the loop closes
        a = 2 * math.pi * phase
        dv = lambda k, n, j: math.sin(a * n + FIRE_PH[k, j]) - math.sin(FIRE_PH[k, j])
        tg = [(cx, by, w * (1 + 0.05 * dv(k, 3, 3)), hh * (1 + 0.16 * dv(k, 2, 0) + 0.07 * dv(k, 5, 1)), sw + 0.10 * dv(k, 3, 2), ph + a * (2 + k % 2))
              for k, (cx, by, w, hh, sw, ph) in enumerate(tg)]
    layers = [(1.00, (255, 84, 30), 1.4, 0.93), (0.78, (255, 128, 40), 1.9, 0.95), (0.56, (255, 176, 70), 2.3, 0.97), (0.30, (255, 220, 140), 2.7, 1.0)]
    for shrink, col, gain, op in layers:
        def fn(d, k, ox, oy, shrink=shrink):
            for (cx, by, w, hh, sw, ph) in tg:
                d.polygon(tp(tongue(cx, by + (1 - shrink) * 8, w * shrink, hh * (0.3 + 0.7 * shrink), sw, ph), k, ox, oy), fill=255)
        sl, m = mask_draw(box, fn)
        m = cv2.GaussianBlur(m, (0, 0), (0.5 + 1.6 * (1 - shrink)) * S)
        comp(sl, L(col) * gain, m * op)
        add_em(sl, (m * op)[..., None] * L(col) * gain * 0.5)
        FIRE_ENERGY[0] += float((m * op).sum()) * gain * (L(col) @ np.float32([0.2126, 0.7152, 0.0722]))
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
        MOTION_INFO.setdefault('sparks', []).append(dict(x=float(x), y=float(y), h=float(h), amp=float(amp), col=[float(c) for c in col], ln=float(ln), ang=float(ang)))
        for k in range(7):
            u = k / 6
            blob(x - math.cos(ang) * ln * u, y - math.sin(ang) * ln * u, 0.85, col, amp * (1 - 0.8 * u) * 1.4, target='img')
        blob(x, y, 4.0, col, amp * 0.22)

def smoke():
    """the fire's smoke, carried left by the wind (r25 续四 第 3 步; the beacons' smoke, the scarf and the sand go the same way):
    thin where the question flies over the fire, clearer higher up where it bends; warm at the base, lit by the flames"""
    sl, xx, yy = grid(560, 60, 1420, 760)
    t = np.clip((740 - yy) / 660, 0, 1)
    cx = FIRE[0] - 6 - 420 * t ** 1.6 + 14 * np.sin(t * 7.3) + 6 * np.sin(t * 17.1 + 1.0)
    wd = 7 + 55 * t ** 0.9
    along = 0.65 + 0.2 * np.sin(t * 23.0 + 0.4) + 0.15 * np.sin(t * 41.0 + 2.1)      # puffs along the plume (not a grid)
    across = 1 + 0.25 * np.sin((xx - cx) / (wd * 0.6) + t * 11)                     # a little curl across it
    band = 1 - 0.75 * np.exp(-((yy - 510) / 95) ** 2)                              # thin where the question flies over the fire
    s = np.exp(-((xx - cx) / wd) ** 2) * (1 - t) ** 1.1 * np.clip(t * 5, 0, 1) ** 0.6 * 0.22 * along * across * band
    warm = np.exp(-t / 0.15)[..., None]
    img[sl] += s[..., None] * (L((176, 160, 214)) * (1 - warm) + L((255, 176, 120)) * warm * 0.9)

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

SEAT_Y = HOR + 1228.0 * 1.6 / 1.8           # r27: the user sits on the rim, 1.8 m from the camera: the seat is at y 1562 (below the frame)
USER_BOX = (1250, 560, W + 60, H + 60) if not PADDED else (1250, 560, 2070, SEAT_Y + 40)

def user_polys():
    """the user's outline (frame px). In the frame it is exactly round 24's; with a canvas pad the back goes on down to the seat
    (the left edge keeps its slope, the right shoulder rounds over and comes down), so the 2.5D camera can see the whole figure"""
    U = USER
    hx0, hy0, hx1, hy1, tx0, ty0 = U['hx0'], U['hy0'], U['hx1'], U['hy1'], U['tx0'], U['ty0']
    head = squircle(hx0, hy0, hx1, hy1, n=4.0, top_pinch=0.06)
    side = squircle(hx0 - 16, hy0 + 10, hx1 - 40, hy1 - 6, n=4.0, top_pinch=0.06)     # the left cheek of the box head, turned a little to the fire
    # shoulders slope away from the neck; the left one is rounded and catches the fire, the right one runs out of frame
    sh_l = [(tx0 + 70 - 70 * math.sin(math.pi / 2 * u), ty0 + 90 * (1 - math.cos(math.pi / 2 * u))) for u in np.linspace(0, 1, 12)]
    sh_r = [(hx1 + 20 + 150 * u, hy1 + 4 + 60 * u ** 1.4) for u in np.linspace(1, 0, 10)]
    tside_top = [(tx0 + 60, ty0 + 2)] + [(tx0 + 60 - 80 * math.sin(math.pi / 2 * u), ty0 + 100 * (1 - math.cos(math.pi / 2 * u))) for u in np.linspace(0, 1, 12)]
    if not PADDED:
        torso = [(hx0 + 40, hy1 - 12), (tx0 + 70, ty0)] + sh_l + [(tx0 - 14, H + 80), (W + 80, H + 80), (W + 80, hy1 + 70)] + sh_r + [(hx1 - 30, hy1 - 12)]
        tside = tside_top + [(tx0 - 34, H + 80), (tx0 + 40, H + 80), (tx0 + 40, ty0 + 60)]
    else:
        yb = SEAT_Y
        lx = lambda y: tx0 + (-14) * (y - (ty0 + 90)) / (H + 80 - (ty0 + 90))           # the left edge, same slope as in the frame
        lsx = lambda y: tx0 - 20 + (-14) * (y - (ty0 + 100)) / (H + 80 - (ty0 + 100))   # the lit side face's edge
        rsh = [(sh_r[0][0] + 52 * math.sin(math.pi / 2 * u), sh_r[0][1] + 80 * (1 - math.cos(math.pi / 2 * u))) for u in np.linspace(1, 0, 9)]
        torso = [(hx0 + 40, hy1 - 12), (tx0 + 70, ty0)] + sh_l + [(lx(yb - 20), yb - 20), (lx(yb - 20) + 16, yb), (2008, yb), (2026, yb - 18)] + \
                rsh + sh_r + [(hx1 - 30, hy1 - 12)]
        tside = tside_top + [(lsx(yb), yb), (tx0 + 40, yb), (tx0 + 40, ty0 + 60)]
    return head, side, torso, tside

def user_alpha():
    """the user's silhouette (head + body) as a whole-canvas alpha: a fire occluder for the ground behind them (padded renders only)"""
    head, side, torso, _ = user_polys()
    sl, m = mask_draw(USER_BOX, lambda d, k, ox, oy: [d.polygon(tp(p_, k, ox, oy), fill=255) for p_ in (head, side, torso)])
    return full_alpha(sl, m)

def draw_user(phase=0.0):
    """drawn into an empty layer, then defocused (the user is nearer than the focus plane at the duck) and laid over the scene;
    phase (r27): the scarf's tail flutters in the wind, a wave running to its frayed end (phase 0 = the keyframe)"""
    U = USER
    hx0, hy0, hx1, hy1, tx0, ty0 = U['hx0'], U['hy0'], U['hx1'], U['hy1'], U['tx0'], U['ty0']
    box = USER_BOX
    sl, xx, yy = grid(*box)
    bg = img[sl].copy()
    img[sl] = 0.0
    head, side, torso, tside = user_polys()
    _, mh = mask_draw(box, poly(head))
    _, mhs = mask_draw(box, poly(side))
    _, mt = mask_draw(box, poly(torso))
    _, mts = mask_draw(box, poly(tside))
    mts = mts * mt
    # scarf: a thick roll around the neck + a short tail over the left shoulder blade (the side toward the fire)
    roll = squircle(hx0 - 22, hy1 - 34, hx1 + 18, hy1 + 40, n=3.0)
    # r25 续四 第 3 步: the tail streams out to the left in the wind (like the smoke and the blowing sand), twisting, frayed at the end
    us = np.linspace(0, 1, 26)
    cxs = hx0 - 14 - 150 * us
    cys = hy1 + 4 - 22 * us ** 1.3 + 9 * np.sin(us * 2.8 * math.pi) * us
    hw = 13 * (1 - 0.35 * us) + 2.5 * np.sin(us * 3 * math.pi)
    if phase:
        a = 2 * math.pi * phase
        cys = cys + 7.0 * us ** 1.2 * (np.sin(a - 5.0 * us) - np.sin(-5.0 * us)) + 2.5 * us * (np.sin(2 * a + 1.0) - math.sin(1.0))
        cxs = cxs + 5.0 * us ** 1.5 * (np.sin(a + 0.7) - math.sin(0.7))
        hw = hw * (1 + 0.12 * us * (np.sin(a * 2 - 4.0 * us) - np.sin(-4.0 * us)))
    gx_, gy_ = np.gradient(cxs), np.gradient(cys); nn_ = np.hypot(gx_, gy_); nx_, ny_ = -gy_ / nn_, gx_ / nn_
    tail = [(cxs[i] + nx_[i] * hw[i], cys[i] + ny_[i] * hw[i]) for i in range(len(us))] + \
           [(cxs[-1] - 15, cys[-1] - 11), (cxs[-1] - 5, cys[-1] - 1), (cxs[-1] - 17, cys[-1] + 9)] + \
           [(cxs[i] - nx_[i] * hw[i], cys[i] - ny_[i] * hw[i]) for i in range(len(us) - 1, -1, -1)]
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
    sl, ps = patch_slice(int(round((x + PL) * S - w / 2)), int(round((y + PT) * S - w / 2)), w, w)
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
        sg_, am_ = rng.uniform(0.6, 1.2), rng.uniform(0.08, 0.45) * (0.4 + 0.6 * (1 - u))
        blob(x + nx * n, y + ny * n, sg_, L((255, 190, 110)), am_, target='img')
        MOTION_INFO.setdefault('dust', []).append([round(float(u), 5), round(float(n), 3), round(float(sg_), 3), round(float(am_), 4)])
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
        MOTION_INFO.setdefault('glyphs', []).append(dict(ch=ch, x=float(gx_), y=float(gy_), s=float(s), t=float(t), size=float(sz), heat=float(heat), tilt=float(tilt),
                                                         gold=float(0.2 * (1 - i / nG))))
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
    MOTION_INFO['arc_len'] = float(Ltot)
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
                beads.append((x + size * 0.36, y + size * 0.04)); MOTION_INFO.setdefault('answer', {}).setdefault('items', []).append(dict(kind='bead', x=float(x + size * 0.36), y=float(y + size * 0.04), line=li))
                x += size * 0.72; continue
            if kind == 'cursor':
                cursor = (x + size * 0.24, y + size * 0.08)
                MOTION_INFO.setdefault('answer', {}).setdefault('items', []).append(dict(kind='cursor', x=float(cursor[0]), y=float(cursor[1]), line=li))
                blob(*cursor, size * 0.07, L((255, 255, 255)), 3.0, target='img')
                blob(*cursor, size * 0.16, L((255, 226, 168)), 0.9, target='img')
                blob(*cursor, size * 0.5, L((255, 190, 110)), 0.35)
                x += size * 0.5; continue
            for ch in t_:
                cw = dt.textlength(ch, font=f) / S
                put_glyph(ch, x + cw / 2, y, size, gold=1.0 if kind == 'gold' else 0.0, shadow=0.3)
                MOTION_INFO.setdefault('answer', {}).setdefault('items', []).append(dict(kind='glyph', ch=ch, x=float(x + cw / 2), y=float(y), size=float(size), gold=1.0 if kind == 'gold' else 0.0, line=li))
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
        s3, ps = patch_slice(int(round((bx + PL) * S - n / 2)), int(round((by + PT) * S - n / 2)), n, n)
        comp(s3, L((96, 46, 10)), a[ps] * 0.9)
    return beads, cursor

# ================================================================== build
# the characters that block the firelight (billboards at their feet's depth): the horse, the duck + its saddle bag
duck = duck_sprite()
_sl, _rgb, _a, _x, _y = place_sprite(duck, DX0, DY0, DUCK_S)
duck_alpha = np.zeros((HS, WS), np.float32); duck_alpha[_sl] = _a
_sl, _rgb, _ah, _x, _y = place_sprite(M.horse(HORSE_EYET, flip=False), HX, HY, HORSE_S)
horse_alpha = np.zeros((HS, WS), np.float32); horse_alpha[_sl] = _ah
_slb, _mb = mask_draw((BAG[0] - 16, BAG[1] - 16, BAG[2] + 30, BAG[3] + 16), rrect(BAG[0] - 5, BAG[1] - 3, BAG[2] + 19, BAG[3] + 5, 30))
duckbag = duck_alpha.copy(); duckbag[_slb] = np.maximum(duckbag[_slb], _mb)
del _rgb, _x, _y, _ah, _mb
if os.environ.get('CAMP_LAYERS'):
    camp25_env.LAYER_BG, camp25_env.LAYER_DIR, camp25_env.LAYER_TAG = float(os.environ.get('BG', '0')), os.environ['CAMP_LAYERS'], os.environ.get('CAMP_TAG', WHICH)
roll_alpha = full_alpha(*roll_mask())
wood_alpha = full_alpha(*mask_draw(WOOD_BOX, wood_draw(0.0)))
OCC = [(horse_alpha, HY + 709 * HORSE_S), (duckbag, BAG[3] - 8), (roll_alpha, ROLL[3] - 2), (wood_alpha, 990)]
if PADDED: OCC.append((user_alpha(), SEAT_Y))          # r27: the user's own long shadow falls behind them, onto the ground outside the frame
ENV = camp25_env.build(img, EM, S, rng, WHICH, hor=HOR, lf=LF, lamp=LAMP, stars=(STAR2, STAR7), star_k=0.42 if ASK else 0.62,
                       occluders=OCC, stones=[q[:4] for q in STONES], pad=PAD)
del OCC
del roll_alpha, wood_alpha
del horse_alpha
if os.environ.get('CAMP_DUMP_ENV') and camp25_env.LAYER_BG is None:
    np.save('/data/ch2_concept/out24/camp_%s_env.npy' % WHICH, cv2.resize(img, (W + PL + PR, H + PT + PB), interpolation=cv2.INTER_AREA)[PT:PT + H, PL:PL + W])
    for k in ('pid', 'sh', 'dist'):
        np.save('/data/ch2_concept/out24/camp_%s_%s.npy' % (WHICH, k), ENV[k][S // 2::S, S // 2::S])
group = camp25_env.group
with group('smoke'):
    smoke()
if os.environ.get('CAMP_DUMP_ENV') and camp25_env.LAYER_BG is None:
    np.save('/data/ch2_concept/out24/camp_%s_envsmoke.npy' % WHICH, cv2.resize(img, (W + PL + PR, H + PT + PB), interpolation=cv2.INTER_AREA)[PT:PT + H, PL:PL + W])
print('bg %.1fs' % (time.time() - t0), flush=True)
with group('horse'):
    draw_horse(duck_alpha, duckbag)
    draw_waterskin()
    draw_lantern()
del duck_alpha, duckbag
with group('duck'):
    draw_bag()
    draw_duck(duck)
with group('bedroll'):
    draw_bedroll()
print('chars %.1fs' % (time.time() - t0), flush=True)
FIRE_RNG = copy.deepcopy(rng)              # r27: the extra flame frames reuse the keyframe's embers (the shared stream moves on once)
with group('fire'):
    FIRE_ENERGY[0] = 0.0
    draw_fire()
MOTION_INFO['fire_energy'] = [FIRE_ENERGY[0]]
if FIRE_FRAMES and camp25_env.LAYER_BG is not None:
    for k_ in range(1, FIRE_FRAMES):
        with group('fire_f%02d' % k_, box=(FIRE[0] - 200, FIRE[1] - 260, FIRE[0] + 200, FIRE[1] + 50)):
            FIRE_ENERGY[0] = 0.0
            draw_fire(phase=k_ / FIRE_FRAMES, rng_=copy.deepcopy(FIRE_RNG))
        MOTION_INFO['fire_energy'].append(FIRE_ENERGY[0])
with group('wood'):
    draw_woodpile()
with group('sparks'):
    sparks()
print('fire %.1fs' % (time.time() - t0), flush=True)
MOTION_INFO.setdefault('answer', {})['bubble'] = list(BUB)
info = {'which': WHICH, 'pad': PAD, 'seat_y': SEAT_Y, 'eye': EYE, 'eye_daimeng': EYE_DAIMENG, 'lamp': LAMP, 'star2': STAR2, 'star7': STAR7, 'fire': FIRE, 'user': USER, 'duck_cx': DUCK_CX, 'duck_box': DUCK_BOX,
        'duck_top': DY0, 'horse': (HX, HY, HX + 778 * HORSE_S, HY + 709 * HORSE_S), 'bag': BAG, 'arc': ARC, 'bubble': BUB,
        'env': {k: v for k, v in ENV.items() if k not in ('pid', 'sh', 'dist')}, 'waterskin': WSKIN, 'roll': ROLL, 'wood': WOOD_BOX}
with group('text'):
    if ASK: info['glyphs'], info['cursor'] = draw_question()
    else:
        b, c = draw_bubble(); info['beads'] = b; info['cursor'] = c
with group('user'):
    draw_user()
if SCARF_FRAMES and camp25_env.LAYER_BG is not None:
    for k_ in range(1, SCARF_FRAMES):
        with group('user_f%02d' % k_, box=USER_BOX):
            draw_user(phase=k_ / SCARF_FRAMES)
if MOTION or not ASK: info['motion'] = MOTION_INFO
if camp25_env.LAYER_BG is not None:
    json.dump(info, open(os.environ['CAMP_LAYERS'] + '%s_info.json' % camp25_env.LAYER_TAG, 'w', encoding='utf-8'), ensure_ascii=False,
              default=lambda o: o.tolist() if hasattr(o, 'tolist') else float(o))
    print('layers done %.1fs' % (time.time() - t0))
    sys.exit(0)
print('text/user %.1fs' % (time.time() - t0), flush=True)

# ------------------------------------------------------------------ bloom, tone, grain
img = img[PT * S:(PT + H) * S, PL * S:(PL + W) * S]           # the frame (a padded canvas is for the layers only)
EM = EM[PT // 2:PT // 2 + H // 2, PL // 2:PL // 2 + W // 2]
small = cv2.resize(img, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
src = EM + np.maximum(small - 0.85, 0) * 0.5
bl = np.zeros_like(src)
for sg, wt in ((2.0, 0.45), (6.0, 0.30), (18.0, 0.20), (50.0, 0.12)):
    bl += cv2.GaussianBlur(src, (0, 0), sg) * wt
img += cv2.resize(bl + EM * 0.6, (W * S, H * S), interpolation=cv2.INTER_LINEAR)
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
