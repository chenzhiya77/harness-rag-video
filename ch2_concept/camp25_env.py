"""
第 25 轮（续四）· 崖顶营地的环境（F0b 提问、F11 回答共用；camp24.py 先画环境，再画人物）
「一览众山小」：视平线抬到 y 470（镜头略高于用户头顶、轻微俯视）。营地坐在一道窄崖顶上，马身后约 5 m 是崖顶后沿，
后沿之外是脚下的沙海；第一章的烽燧 ①–⑥ 排成来时的路，越近越大；左下角崖沿缺口往下看是窟窗（第一章的书库）。
平面（远 → 近），编号写进 pid（量指标、以后拆 2.5D 层用）：
  1 天空：天光贴着视平线，星越往下越稀，#02 / #07
  2 远山：鸣沙山的大沙丘贴着视平线，几乎溶进天光；玉门关 ①、烽燧 ②
  3 远沙丘：一排小沙丘铺满远山脚下，沙霭积在沙谷里
  4 中沙丘 2：烽燧 ③④⑤
  5 中沙丘 1：烽燧 ⑥（点着这堆篝火的那座）、驼队
  6 崖顶后沿：冷色亮边的暗剪影，石堆、路标、骆驼刺
  7 营地地面：沙纹近疏远密，蹄印从后沿走到马脚下，碎石近大远小，篝火 / 马灯照亮
  8 崖沿缺口（左下角，略失焦）：两扇拱窗、栈道、沙从崖沿往下流；窗光从下往上照亮崖沿和崖沿上方的空气
光（第 25 轮续四 · 第 2 步）：地面的火光按「离火堆多远（地面上的米数）」算，约 3 m 一圈光池，边缘柔和但看得出；
  马、小黄鸭 + 鞍袋挡住火光，在地面投出放射状的长影（从火焰上 9 个点逐像素做射线检测，越远越虚）；石圈投短影；
  每道沙丘脊都有一条天光亮边
风（第 3 步）：风从右往左，沙从崖顶后沿和近处的沙丘脊上被吹起来，崖沿往下流的沙也被吹偏
用法：ENV = camp25_env.build(img, EM, S, rng, which, hor=..., lf=..., lamp=..., stars=..., star_k=..., occluders=..., stones=...)
  occluders：[(alpha（S 倍整帧）, 脚底的屏幕 y)]，按广告牌处理；stones：火堆石圈 [(x, y, 宽, 高)]
画布留边（第 27 轮，CAMP_PAD）：build(pad=(左, 上, 右, 下)) 时画布四周多出这些终像素，画框里的坐标照旧（画框的 (x, y) 在画布的 (x + 左, y + 上)）；
  沙海、地面、崖沿缺口往外延伸（画框外另撒沙纹、沙粒、碎石，用另外的随机数，画框里的不动），用户坐处有一圈接触影
会动的东西（第 27 轮续三，CAMP_MOTION=1）：星、#02 / #07、烽燧的火和烟、驼队、吹起的沙、崖沿往下流的沙和光尘各成一组（stars / amber / beacons /
  caravan / seawisps / groundwisps / trickles），让 Ch2Camp 去动；CAMP_FIRE_GAIN / CAMP_LAMP_GAIN 调地面、天上的火光和马灯的光（拆出火光、灯光那一份）
拆层（第 4 步，给 2.5D 用）：LAYER_BG = 0 / 1 时，每组（sky / sea / ground / notch，camp24 的人物各组也用同一个 group()）
  都画在一张填满该常数的新画布上，画完存 LAYER_DIR/<which>_<组>_bg<0|1>.npy 和 _em.npy；黑底、白底各渲一遍，相减得 alpha
  img / EM 是 camp24 的线性画布（S 倍）和半分辨率的发光层；rng 是 camp24 的随机数（星空的抽取次数和第 24 轮一样，
  篝火火星、字边的火屑因此不变）；返回烽燧、驼队、后沿、窟窗的位置（给批注用）和 pid。
"""
import math, os
from contextlib import contextmanager
import numpy as np, cv2
from PIL import Image, ImageDraw

W, H = 1920, 1080
PL = PT = PR = PB = 0                  # canvas pad (final px), set by build()
MOTION = os.environ.get('CAMP_MOTION') == '1'                 # r27: the things that move each get their own group
FIRE_GAIN = float(os.environ.get('CAMP_FIRE_GAIN', '1'))      # r27: firelight / lantern light gains (0 = off, to separate their share)
LAMP_GAIN = float(os.environ.get('CAMP_LAMP_GAIN', '1'))
DEFER = []                             # MOTION: beacon fires / smoke and the caravan, drawn after the sea in their own groups
img = EM = pid = None
S = 2
HOR = 470
LF = (1150, 860)
LAMP = (464, 571)

def L(c):
    if isinstance(c, str): c = tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    return (np.asarray(c, np.float32) / 255.0) ** 2.2

# ------------------------------------------------------------------ painter helpers (same conventions as camp24.py)
def grid(x0, y0, x1, y1):
    WS, HS = (W + PL + PR) * S, (H + PT + PB) * S
    a, b = max(0, int(math.floor((x0 + PL) * S))), min(WS, int(math.ceil((x1 + PL) * S)))
    c, d = max(0, int(math.floor((y0 + PT) * S))), min(HS, int(math.ceil((y1 + PT) * S)))
    b, d = max(a, b), max(c, d)
    yy, xx = np.mgrid[c:d, a:b].astype(np.float32)
    return (slice(c, d), slice(a, b)), (xx + 0.5) / S - PL, (yy + 0.5) / S - PT

def comp(sl, col, a, plane=0):
    a3 = a[..., None]
    img[sl] = img[sl] * (1 - a3) + np.broadcast_to(col, img[sl].shape) * a3
    if plane: pid[sl][a > 0.5] = plane

def blob(x, y, sig, col, amp=1.0, target='em'):
    col = np.asarray(col, np.float32)
    if target == 'em':
        cx, cy, s2 = (x + PL) / 2, (y + PT) / 2, max(0.35, sig / 2)
        r = int(s2 * 4 + 3)
        x0, x1 = max(0, int(cx - r)), min(EM.shape[1], int(cx + r + 1)); y0, y1 = max(0, int(cy - r)), min(EM.shape[0], int(cy + r + 1))
        if x0 >= x1 or y0 >= y1: return
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        EM[y0:y1, x0:x1] += np.exp(-((xx + 0.5 - cx) ** 2 + (yy + 0.5 - cy) ** 2) / (2 * s2 * s2))[..., None] * col * amp
    else:
        sl, xx, yy = grid(x - sig * 4 - 1, y - sig * 4 - 1, x + sig * 4 + 1, y + sig * 4 + 1)
        if xx.size == 0: return
        img[sl] += (np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * sig * sig)) * amp)[..., None] * col

def mask_draw(box, fn, ss=2):
    sl, _, _ = grid(*box)
    ys, xs = sl
    w, h = xs.stop - xs.start, ys.stop - ys.start
    k = S * ss
    im = Image.new('L', (max(1, w * ss), max(1, h * ss)), 0)
    fn(ImageDraw.Draw(im), k, xs.start / S - PL, ys.start / S - PT)
    if ss > 1: im = im.resize((max(1, w), max(1, h)), Image.BOX)
    return sl, (np.asarray(im, np.float32) / 255.0)[:h, :w]

def tp(pts, k, ox, oy): return [((x - ox) * k, (y - oy) * k) for x, y in pts]
def poly(pts): return lambda d, k, ox, oy: d.polygon(tp(pts, k, ox, oy), fill=255)

AMB = L((58, 56, 108)); WARM = L((255, 196, 136)); LAMPC = L((255, 210, 150))
def fire_I(xx, yy, R=330.0, gain=2.6, p=1.5):
    return FIRE_GAIN * gain * (1 + ((xx - LF[0]) ** 2 + (1.25 * (yy - LF[1])) ** 2) / (R * R)) ** -p
def lamp_I(xx, yy, R=80.0, gain=1.0):
    return LAMP_GAIN * gain / (1 + ((xx - LAMP[0]) ** 2 + (yy - LAMP[1]) ** 2) / (R * R))

# ------------------------------------------------------------------ ground model: the firelight on the ground and its shadows
F_PX, HC = 1228.0, 1.6                 # focal length (final px) and camera height (m): fire 4.2 m away, the horse's hooves 5.9 m, the brow 11 m
FIRE_BASE = (1150.0, 936.0)            # where the fire sits on the ground (screen)
POOL_GAIN, POOL_R, POOL_W = 1.25, 2.8, 0.35    # the pool of firelight: even out to ~2.5 m, edge at 2.8 +- 0.35 m
SH = None                              # fire shadow on the ground (S-res, 0..1), set in build()
SAND_CRESTS = []                       # crests of the nearest dunes, for the wisps of blown sand
LAYER_BG, LAYER_DIR, LAYER_TAG = None, '', ''     # layer mode (camp24 sets these): None = a normal render

SAVE_ONLY = set(filter(None, os.environ.get('CAMP_SAVE_GROUPS', '').split(',')))   # r27: a variant render only needs some groups

@contextmanager
def group(name, box=None):
    """layer mode: draw this group on a fresh canvas filled with LAYER_BG and save it (final res, linear) + its emissive.
    r27: box (frame px) saves only that part of the canvas (.npz with its offset; the extra flame / scarf frames); motion renders
    keep half floats; CAMP_SAVE_GROUPS limits which groups are written"""
    if LAYER_BG is None:
        yield
        return
    img[:] = LAYER_BG
    EM[:] = 0.0
    yield
    if SAVE_ONLY and name not in SAVE_ONLY: return
    dt = np.float16 if MOTION else np.float32
    full = cv2.resize(img, (W + PL + PR, H + PT + PB), interpolation=cv2.INTER_AREA)
    if box is None:
        np.save(LAYER_DIR + '%s_%s_bg%d.npy' % (LAYER_TAG, name, int(LAYER_BG)), full.astype(dt))
        np.save(LAYER_DIR + '%s_%s_em.npy' % (LAYER_TAG, name), EM.astype(dt))
    else:
        x0, y0 = max(0, int(box[0] + PL)), max(0, int(box[1] + PT))
        x1, y1 = min(full.shape[1], int(math.ceil(box[2] + PL))), min(full.shape[0], int(math.ceil(box[3] + PT)))
        np.savez(LAYER_DIR + '%s_%s_bg%d.npz' % (LAYER_TAG, name, int(LAYER_BG)), img=full[y0:y1, x0:x1].astype(dt), off=np.int32([x0, y0]))

def ground_xz(xx, yy):
    z = F_PX * HC / np.maximum(np.asarray(yy, np.float32) - HOR, 0.5)
    return (np.asarray(xx, np.float32) - 960.0) * z / F_PX, z

def pool(xx, yy):
    """firelight on the ground by distance on the ground (m): bright near the fire, a soft but readable edge at ~3 m"""
    xg, zg = ground_xz(xx, yy)
    xf, zf = ground_xz(*FIRE_BASE)
    dist = np.hypot(xg - xf, zg - zf)
    t = np.clip((dist - (POOL_R - POOL_W)) / (2 * POOL_W), 0, 1)
    return FIRE_GAIN * POOL_GAIN / (1 + (dist / 2.4) ** 2) * (1 - 0.85 * t * t * (3 - 2 * t)), dist

def occlusion(A, zo, px, py, pz, n=9, half=0.16, jit0=None):
    """fraction of the flames hidden from world points (px, py, pz) by billboard A (S-res alpha) standing at depth zo;
    9 points across the flames, each jittered per pixel (a fixed random field) so the penumbra is smooth, not banded"""
    xf, zf = ground_xz(*FIRE_BASE)
    hl = HC - (LF[1] - HOR) * zf / F_PX
    between = (zo - pz) * (zo - zf) < 0
    sgate = np.where(between, (zo - pz) / (zf - pz), 0).astype(np.float32)
    jit = (np.random.default_rng(7).uniform(-0.5, 0.5, px.shape).astype(np.float32) if jit0 is None else jit0) * (2 * half / (n - 1))
    acc = np.zeros(px.shape, np.float32)
    for dx in np.linspace(-half, half, n):
        Qx = px + sgate * (xf + dx + jit - px)
        Qy = py + sgate * (-HC + hl - py)
        mx = ((960.0 + F_PX * Qx / zo + PL) * S - 0.5).astype(np.float32)
        my = ((HOR - F_PX * Qy / zo + PT) * S - 0.5).astype(np.float32)
        acc += cv2.remap(A, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    return np.where(between, acc / n, 0)

def billboard_shadow(A, foot, xx, yy, foot_t):
    """fire shadow from occluder A (foot at screen y `foot`) onto a billboard whose foot is at screen y `foot_t`"""
    zo, zt = F_PX * HC / (foot - HOR), F_PX * HC / (foot_t - HOR)
    return occlusion(A, zo, (xx - 960.0) * zt / F_PX, -(yy - HOR) * zt / F_PX, np.full(xx.shape, zt, np.float32))

def fire_shadows(occluders, stones):
    """long shadows thrown by the fire: from every ground pixel a ray to 9 points across the flames, tested against each
    occluder as a billboard at its foot's depth (the light is low, ~0.26 m, so anything taller throws a shadow to the brow);
    plus short radial shadows of the fire ring's stones"""
    sh = np.zeros(img.shape[:2], np.float32)
    sl, xx, yy = grid(-PL, HOR + 120, W + PR, H + PB)
    xg, zg = ground_xz(xx, yy)
    part = np.zeros(xx.shape, np.float32)
    jit0 = None
    if PL or PR or PB:                                              # r27: the frame keeps its own jitter numbers, the pad gets others
        fh, fw = grid(0, HOR + 120, W, H)[1].shape
        c0 = int(round(PL * S))
        jit0 = np.random.default_rng(8).uniform(-0.5, 0.5, xx.shape).astype(np.float32)
        jit0[:fh, c0:c0 + fw] = np.random.default_rng(7).uniform(-0.5, 0.5, (fh, fw)).astype(np.float32)
    for A, foot in occluders:
        part = np.maximum(part, occlusion(A, F_PX * HC / (foot - HOR), xg, np.full(xg.shape, -HC, np.float32), zg, jit0=jit0))
    sh[sl] = cv2.GaussianBlur(part, (0, 0), 1.2 * S)
    cx, cy = FIRE_BASE[0], FIRE_BASE[1] + 2
    for (x, y, w, h) in stones:                                     # stones: a short fan away from the fire, from the stone's foot
        dx, dy = x - cx, y - cy
        n = math.hypot(dx, dy); ux, uy = dx / n, dy / n
        ln = 0.42 * n * (1.0 if uy > 0 else 0.6)
        sl2, x2, y2 = grid(x - ln - w, y - ln - w, x + ln + w, y + ln + w)
        if x2.size == 0: continue
        u = ((x2 - x) * ux + (y2 - y) * uy) / ln                    # 0 at the stone, 1 at the fan's end
        v = (-(x2 - x) * uy + (y2 - y) * ux) / (w * 0.42 * (1 + 0.6 * np.clip(u, 0, 1)))
        fan = np.clip(1 - np.abs(v), 0, 1) ** 0.7 * np.clip(u * 4 + 0.6, 0, 1) * np.clip(1 - u, 0, 1) ** 1.2
        sh[sl2] = np.maximum(sh[sl2], fan * 0.75)
    return sh

# ------------------------------------------------------------------ 1. sky
def sky(rng, stars, star_k):
    sky_base(); sky_stars(rng); sky_amber(stars, star_k)

def sky_base():
    sl, xx, yy = grid(0, 0, W, HOR + 70)
    t = np.clip(yy / (HOR + 8), 0, 1)
    stops = [(0.0, (9, 8, 32)), (0.5, (17, 14, 50)), (0.82, (29, 23, 72)), (1.0, (46, 37, 96))]
    col = np.zeros(xx.shape + (3,), np.float32)
    for (ta, ca), (tb, cb) in zip(stops[:-1], stops[1:]):
        m = (t >= ta) & (t <= tb)
        u = ((t - ta) / (tb - ta))[..., None]
        col = np.where(m[..., None], L(ca) * (1 - u) + L(cb) * u, col)
    col += np.exp(-((yy - HOR + 2) / 30) ** 2)[..., None] * L((100, 82, 160)) * 0.26      # airglow hugging the horizon
    col += np.exp(-((yy - HOR) / 120) ** 2)[..., None] * L((64, 50, 120)) * 0.22
    col += np.exp(-(((xx - LF[0]) / 380) ** 2 + ((yy - HOR - 40) / 220) ** 2))[..., None] * L((130, 64, 40)) * 0.06 * FIRE_GAIN
    comp(sl, col, np.ones(xx.shape, np.float32), 1)

def sky_stars(rng):
    # star field: the same draws as round 24 (the rng stream that later places the sparks stays identical), y squeezed above the new eye line
    n = 1500
    xs = rng.uniform(0, W, n); ys = rng.uniform(0, HOR, n)
    keep = rng.uniform(0, 1, n) > (ys / HOR) ** 2 * 0.7
    for x, y in zip(xs[keep], ys[keep]):
        bb = rng.uniform(0, 1) ** 7
        c = L((255, 236, 214)) if rng.uniform() < 0.18 else L((214, 220, 255))
        fade = 1 - 0.6 * (y / HOR) ** 3                                                    # dimmer into the airglow
        blob(x, y, 0.42 + 0.5 * bb, c, (0.05 + 1.0 * bb) * fade, target='img')
        if bb > 0.55: blob(x, y, 3.0, c, 0.05 * bb)

def sky_amber(stars, star_k):
    for (x, y), a in zip(stars, (1.0, 0.74)):
        amb = L((255, 184, 90))
        blob(x, y, 1.1, L((255, 238, 200)), 2.2 * a * star_k, target='img')
        blob(x, y, 2.6, amb, 0.55 * a * star_k, target='img')
        blob(x, y, 9.0, amb, 0.30 * a * star_k)
        blob(x, y, 26.0, amb, 0.06 * a * star_k)
        for ang in (0, math.pi / 2):
            for sg in (-1, 1):
                for i in range(1, 13):
                    blob(x + sg * math.cos(ang) * i * 1.1, y + sg * math.sin(ang) * i * 1.1, 0.7, amb, 0.32 * a * star_k * (1 - i / 13) ** 2, target='img')

# ------------------------------------------------------------------ dunes in chapter 1's language
def dune_field(base, n, hmin, hmax, wmin, wmax, shade, lit_hi, lit_lo, rim, rim_o, seed, plane, x_lo=-150, x_hi=2070,
               haze_col=None, haze_amt=0.0, force=()):
    """crescent dunes seen from afar: sharp crest, lit windward face on the left (gradient), dark slip face on the right,
    rim along the windward crest; drawn far-to-near inside the band; haze pooled in the trough in front of each dune.
    force: extra (x, h, wl) dunes placed by hand (a beacon hill)"""
    r = np.random.default_rng(seed)
    dunes = []
    for x in np.sort(r.uniform(x_lo, x_hi, n)):
        h = r.uniform(hmin, hmax); wl = r.uniform(wmin, wmax); wr = wl * r.uniform(0.30, 0.48)
        dunes.append((base(x) + r.uniform(-0.25, 0.25) * h, x, h, wl, wr))
    for x, h, wl in force:
        dunes.append((base(x), x, h, wl, wl * 0.42))
    dunes.sort()
    for yb, x, h, wl, wr in dunes:
        if x + wr < -4 - PL or x - wl > W + PR + 4: continue
        ny = 26
        Lp = [(x - wl * (1 - u), yb - h * (1 - (1 - u) ** 2.2)) for u in np.linspace(0, 1, ny)]        # windward rise
        Rp = [(x + wr * u, yb - h * (1 - u ** 1.5)) for u in np.linspace(0, 1, ny)]                    # slip face
        box = (x - wl - 4, yb - h - 4, x + wr + 4, yb + 8)
        sl, m = mask_draw(box, poly(Lp + Rp + [(x + wr, yb + 6), (x - wl, yb + 6)]))
        _, xx, yy = grid(*box)
        comp(sl, L(shade), m, plane)
        brink = [(x + 0.5, yb - h)] + [(x - wl * 0.18 * u - 1.0, yb - h + h * u * 1.05) for u in np.linspace(0, 1, 10)]
        _, ml = mask_draw(box, poly([(x - wl - 2, yb + 6)] + Lp + brink[::-1] + [(x - wl * 0.18 - 1, yb + 6)]))
        v = np.clip((yy - (yb - h)) / (h + 6), 0, 1)[..., None]
        comp(sl, L(lit_hi) * (1 - v) + L(lit_lo) * v, ml * m)
        _, mr = mask_draw(box, lambda d, k, ox, oy: d.line(tp(Lp[ny // 3:], k, ox, oy), fill=255, width=max(1, int(1.1 * k))))
        img[sl] += (mr * m * rim_o)[..., None] * L(rim)
        _, mc = mask_draw(box, lambda d, k, ox, oy: d.line(tp(Lp[ny // 2:] + Rp[1:ny // 3], k, ox, oy), fill=255, width=max(1, int(0.8 * k))))
        img[sl] += (mc * m * (0.10 + 0.5 * rim_o))[..., None] * L((176, 168, 244))      # skyglow catching the crest from behind
        if haze_col is not None and haze_amt > 0:
            sy, sx, cxh = 0.28 * h + 3, wl * 0.9, x - wl * 0.2
            sl2, x2, y2 = grid(cxh - 3 * sx, yb + 2 - 3 * sy, cxh + 3 * sx, yb + 2 + 3 * sy)
            if x2.size:
                comp(sl2, L(haze_col), np.exp(-((y2 - yb - 2) / sy) ** 2) * np.exp(-((x2 - cxh) / sx) ** 2) * haze_amt)
    return dunes

def haze(yc, sig, amt, col, x_mod=0.45, seed=0.0):
    sl, xx, yy = grid(-PL, yc - 3 * sig, W + PR, yc + 3 * sig)
    nmod = 1 - x_mod + x_mod * (0.5 + 0.5 * np.sin(xx / 173.0 + seed) * np.sin(xx / 61.0 + 2 * seed))
    comp(sl, L(col), np.exp(-((yy - yc) / sig) ** 2) * amt * nmod)

def tower(x, y, h, w, col, plane):
    sl, m = mask_draw((x - w - 3, y - h - 4, x + w + 3, y + 2), poly([(x - w, y + 1), (x - w * 0.72, y - h), (x + w * 0.72, y - h), (x + w, y + 1)]))
    comp(sl, L(col), m, plane)
    return (x, y - h)

def flame_smoke(x, y, k, rise, lean, smoke_o=0.10):
    blob(x, y - 1.2 * k, 0.7 + 0.5 * k, L((255, 214, 150)), 0.9 + 0.5 * k, target='img')
    blob(x, y - 1.2 * k, 1.8 + 1.4 * k, L((255, 150, 60)), 0.45)
    blob(x, y, 6.0 + 7 * k, L((255, 140, 60)), 0.05 + 0.03 * k)
    sl, xx, yy = grid(x - lean - 30, y - rise - 10, x + 30, y - 2)
    t = np.clip((y - 2 - yy) / rise, 0, 1)
    cx = x - lean * t ** 1.7 + 2.5 * np.sin(t * 9 + x)
    wd = 0.8 + 1.1 * k + (4 + 9 * k) * t
    sm = np.exp(-((xx - cx) / wd) ** 2) * (1 - t) ** 1.3 * (0.35 + 0.65 * np.clip(t * 6, 0, 1)) * smoke_o
    img[sl] += sm[..., None] * L((186, 176, 230))

def crest_near(dunes, xw):
    yb, x, h, wl, wr = min(dunes, key=lambda q: abs(q[1] - xw))
    return x, yb - h

def caravan(x0, n, y, plane):
    """tiny camels walking left along a trough, two lanterns"""
    def camel(d, k, ox, oy, x, y, s):
        P = lambda px, py: ((x + px * s - ox) * k, (y + py * s - oy) * k)
        d.ellipse([P(-4.5, -7), P(4.5, -3)], fill=255)
        d.ellipse([P(-1.8, -9.4), P(2.6, -5)], fill=255)
        d.polygon([P(-4.2, -6.2), P(-6.8, -10.2), P(-8.6, -10.4), P(-8.6, -9.2), P(-6.6, -8.6), P(-5.0, -4.6)], fill=255)
        for lx in (-3.4, -1.8, 2.0, 3.6):
            d.line([P(lx, -4), P(lx + (0.6 if lx < 0 else -0.6), 0)], fill=255, width=max(1, int(0.9 * s * k)))
    pts = [(x0 + i * 15.5, y + 0.9 * i) for i in range(n)]
    def fn(d, k, ox, oy):
        for (x, yy) in pts: camel(d, k, ox, oy, x, yy, 1.05)
    sl, m = mask_draw((x0 - 12, y - 16, x0 + n * 16 + 10, y + n + 4), fn, ss=3)
    comp(sl, L((14, 11, 36)), m, plane)
    for i in (0, 3):
        x, yy = pts[i]
        blob(x - 6.5, yy - 6.5, 0.8, L((255, 214, 150)), 1.3, target='img')
        blob(x - 6.5, yy - 6.5, 3.0, L((255, 160, 70)), 0.25)
    return pts

# ------------------------------------------------------------------ 2–5. the sand sea below the eye line
def _flame(*a):
    if MOTION: DEFER.append(('flame', a))
    else: flame_smoke(*a)

def far_world(which):
    out = {}
    DEFER.clear()
    def ridge_floor(x): return HOR + 9 + 3 * np.sin(np.asarray(x, np.float32) / 140.0)
    # 3a. the sand sea's floor, from the eye line down; it takes each band's shade at that band's depth, so the dunes'
    #     feet melt into it (no seam where a row ends) and the sky never shows under the far range; faint ripple streaks
    sl, xx, yy = grid(-PL, HOR - 1, W + PR, HOR + 210)
    ys_ = HOR + np.float32([0, 12, 32, 54, 150, 210])
    cs = np.float32([L((54, 45, 102)), L((50, 42, 98)), L((37, 31, 80)), L((31, 26, 70)), L((21, 17, 50)), L((19, 15, 46))])
    fl = np.stack([np.interp(yy, ys_, cs[:, c]) for c in range(3)], -1).astype(np.float32)
    zf = np.clip(yy - HOR, 1, None)
    fl = fl * (1 + 0.10 * ((0.5 + 0.5 * np.sin(900.0 / zf + 2.2 * np.sin(xx / 83.0) + 0.7 * np.sin(xx / 29.0))) ** 3 - 0.18))[..., None]
    cov = np.clip((yy - HOR) * S + 0.5, 0, 1)
    comp(sl, fl, cov)
    band = np.where(yy < HOR + 16, 2, np.where(yy < HOR + 43, 3, np.where(yy < HOR + 100, 4, 5))).astype(np.uint8)
    pid[sl][cov > 0.5] = band[cov > 0.5]                       # the floor belongs to the band at its depth
    # 2. far range: Mingsha Shan's big dunes; the tallest crests break the eye line a little
    d2 = dune_field(lambda x: HOR + 12 + 3 * math.sin(x / 300.0), 18, 12, 34, 150, 360, (50, 42, 98), (62, 53, 118), (54, 46, 106),
                    (176, 166, 240), 0.10, seed=21, plane=2, haze_col=(90, 79, 140), haze_amt=0.14)
    # ① the pass (玉门关) at the far left, ② on the far range
    xp = 64; yp = HOR + 10
    sl, m = mask_draw((xp - 16, yp - 10, xp + 16, yp + 2), poly([(xp - 13, yp + 1), (xp - 13, yp - 6), (xp - 9, yp - 6), (xp - 9, yp - 8), (xp - 5, yp - 8), (xp - 5, yp - 6),
                                                                (xp + 5, yp - 6), (xp + 5, yp - 8), (xp + 9, yp - 8), (xp + 9, yp - 6), (xp + 13, yp - 6), (xp + 13, yp + 1)]))
    comp(sl, L((44, 36, 96)), m, 2)
    _flame(xp + 2, yp - 9, 0.25, 70, 18, 0.05)
    bx, by = crest_near(d2, 665)
    tx, ty = tower(bx, by + 1, 4, 1.8, (48, 40, 104), 2); _flame(tx, ty, 0.18, 70, 14, 0.04)
    out['b1'], out['b2'] = (xp + 2, yp - 9), (tx, ty)
    # 3b. a dense row of small dunes at the far range's foot
    dune_field(lambda x: HOR + 32 + 4 * math.sin(x / 210.0 + 2), 30, 8, 20, 70, 180, (37, 31, 80), (50, 44, 104), (42, 36, 90),
               (164, 154, 236), 0.16, seed=31, plane=3, haze_col=(90, 79, 140), haze_amt=0.15)
    # 4. mid dunes 2, beacons ③ ④ ⑤ (bigger as they come nearer)
    d4 = dune_field(lambda x: HOR + 54 + 5 * math.sin(x / 260.0), 20, 14, 32, 90, 230, (31, 26, 70), (46, 40, 98), (37, 32, 82),
                    (160, 150, 236), 0.26, seed=7, plane=4, haze_col=(80, 70, 128), haze_amt=0.20, force=((975, 26, 150), (1318, 30, 170), (1680, 32, 190)))
    for key, xw, k, rise in (('b3', 975, 0.35, 120), ('b4', 1318, 0.5, 150), ('b5', 1680, 0.7, 190)):
        bx, by = crest_near(d4, xw)
        tx, ty = tower(bx, by + 1.5, 5 + 6 * k, 2.4 + 2.4 * k, (26, 21, 62), 4)
        _flame(tx, ty - 1, k, rise, 22 + 30 * k, 0.07 + 0.04 * k)
        out[key] = (tx, ty)
    # 5. mid dunes 1: beacon ⑥ on its own hill right of the user, the caravan in a trough
    base1 = lambda x: HOR + 150 + 8 * math.sin(x / 330.0 + 1.0)
    d5 = dune_field(base1, 9, 40, 92, 200, 420, (21, 17, 50), (40, 35, 88), (28, 24, 66), (160, 150, 236), 0.34, seed=11, plane=5,
                    haze_col=(70, 62, 118), haze_amt=0.16, force=((1800, 64, 250),))
    SAND_CRESTS[:] = [(x, yb - h) for yb, x, h, wl, wr in d5 if 0 < x < W][::2]
    bx, by = crest_near(d5, 1800)
    tx, ty = tower(bx, by + 2, 20, 7.5, (18, 15, 46), 5)
    _flame(tx, ty - 1, 1.1, 300, 70, 0.13)
    if MOTION: DEFER.append(('glow', (tx, ty, 40, L((255, 140, 60)), 0.03)))
    else: blob(tx, ty, 40, L((255, 140, 60)), 0.03)
    out['b6'] = (tx, ty)
    cx0 = 1352 if which == 'ask' else 1290                    # 62 s later (F11) the caravan has walked a little further left
    if MOTION:
        DEFER.append(('caravan', (cx0, 6, base1(cx0 + 48) - 3, 5)))
        out['caravan'] = (cx0, base1(cx0 + 48) - 3)
    else:
        out['caravan'] = caravan(cx0, 6, base1(cx0 + 48) - 3, 5)[0]
    return out

# ------------------------------------------------------------------ 6–7. the plateau's back brow and the camp ground
def BROW(x):
    x = np.asarray(x, np.float32)
    return HOR + 178 + 7 * np.sin(x / 210.0 + 0.7) + 4 * np.sin(x / 67.0) - 10 * np.exp(-((x - 1405) / 60.0) ** 2) + (x - 960) * 0.008

def brow_and_ground():
    sl, xx, yy = grid(-PL, HOR + 120, W + PR, H + PB)
    b = BROW(xx[0])[None, :]
    d = yy - b
    cov = np.clip(d * S + 0.5, 0, 1)
    t = np.clip(d / (H - HOR - 170), 0, 1)
    base = L((18, 15, 42)) * (1 - t[..., None]) ** 1.1 + L((14, 11, 34)) * (1 - (1 - t[..., None]) ** 1.1)
    mott = (1 + 0.12 * np.sin(xx / 230.0 + yy / 90.0) * np.sin(yy / 57.0 - xx / 310.0) + 0.06 * np.sin(xx / 71.0 + yy / 23.0)
            + 0.07 * np.sin(xx / 41.0 + yy / 19.0) * np.sin(yy / 29.0 - xx / 53.0))[..., None]      # the sand's albedo varies, lit or not
    I = pool(xx, yy)[0] * (1 - SH[sl]) * np.clip(d / 60, 0, 1)
    Il = lamp_I(xx, yy, R=140, gain=0.5)
    light = I[..., None] * WARM + Il[..., None] * LAMPC
    alb = L((196, 162, 132))
    col = (base + alb * light * 0.30) * mott
    # the brow: a dark silhouette edge (darker than the dunes behind it) with a broken cool rim along it
    col = col * (1 - 0.85 * np.exp(-np.clip(d, 0, None) / 12))[..., None]
    rimv = 0.24 + 0.12 * np.sin(xx / 47.0) * np.sin(xx / 13.0 + 1.3)
    col = col + (np.exp(-(d / 1.0) ** 2) * rimv)[..., None] * L((150, 142, 232))
    comp(sl, col, cov, 7)
    pid[sl][(cov > 0.5) & (d < 8)] = 6
    for xs_ in (520, 1180, 1700):                             # sand spilling over the brow (pale tongues on the far side)
        sl2, x2, y2 = grid(xs_ - 40, float(BROW(xs_)) - 4, xs_ + 40, float(BROW(xs_)) + 2)
        img[sl2] += (np.exp(-((x2 - xs_) / 24) ** 2) * np.exp(-((y2 - BROW(x2) + 1.5) / 1.4) ** 2) * 0.32)[..., None] * L((150, 142, 220))

def brow_props():
    out = {}
    xc = 1405; yc = float(BROW(xc)) + 1                        # a cairn (trail marker) in the gap above the fire
    def cairn(d, k, ox, oy):
        for (w_, h_, dy, dx) in ((15, 7, 0, 0), (12, 6, -6.5, 1), (9, 5.5, -12, -0.5), (6, 4.5, -16.5, 0.8), (3.6, 3.2, -20, 0.2)):
            q = tp([(xc - w_ / 2 + dx, yc + dy - h_), (xc + w_ / 2 + dx, yc + dy)], k, ox, oy)
            d.rounded_rectangle([q[0], q[1]], radius=h_ * 0.45 * k, fill=255)
    sl, m = mask_draw((xc - 12, yc - 26, xc + 12, yc + 2), cairn, ss=3)
    comp(sl, L((12, 10, 30)), m, 6)
    img[sl] += np.clip(m - np.roll(m, 2, axis=0), 0, 1)[..., None] * L((150, 142, 232)) * 0.35
    out['cairn'] = (xc, yc - 12)
    xs_ = 1838; ys_ = float(BROW(xs_)) + 1                     # an old signpost with a red ribbon (the opening has one)
    def post(d, k, ox, oy):
        d.line(tp([(xs_, ys_), (xs_ + 1.5, ys_ - 46)], k, ox, oy), fill=255, width=max(1, int(3.0 * k)))
        d.polygon(tp([(xs_ - 15, ys_ - 38), (xs_ + 19, ys_ - 41), (xs_ + 24, ys_ - 36.5), (xs_ + 19, ys_ - 32), (xs_ - 15, ys_ - 30)], k, ox, oy), fill=255)
    sl, m = mask_draw((xs_ - 20, ys_ - 50, xs_ + 28, ys_ + 2), post, ss=3)
    comp(sl, L((13, 10, 30)), m, 6)
    sl, m = mask_draw((xs_ - 4, ys_ - 50, xs_ + 30, ys_ - 30), poly([(xs_ + 2, ys_ - 45), (xs_ + 13, ys_ - 47), (xs_ + 26, ys_ - 43), (xs_ + 15, ys_ - 42), (xs_ + 3, ys_ - 41)]), ss=3)
    comp(sl, L((120, 30, 40)), m * 0.85, 6)
    out['sign'] = (xs_, ys_ - 40)
    def thorn(d, k, ox, oy, cx, cy, sc, seed):
        r = np.random.default_rng(seed)
        for j in range(14):
            a = math.radians(-90 + r.normal(0, 38)); ln = sc * r.uniform(8, 22)
            d.line(tp([(cx, cy), (cx + math.cos(a) * ln, cy + math.sin(a) * ln)], k, ox, oy), fill=255, width=max(1, int(1.1 * sc * k)))
    for cx, sc, sd in ((52, 1.0, 3), (1892, 0.8, 4)):
        cy = float(BROW(cx)) + 1
        sl, m = mask_draw((cx - 26, cy - 26, cx + 26, cy + 2), lambda d, k, ox, oy: thorn(d, k, ox, oy, cx, cy, sc, sd), ss=3)
        comp(sl, L((12, 10, 30)), m, 6)
    return out

def wind_lines():
    """the opening's wind marks, as sand ripples: short curved strokes that break into dashes and fork now and then
    (not long parallel lines, which read as wood grain), a lit upper edge over a groove, plus loose grains;
    shorter, finer and denser toward the brow"""
    r = np.random.default_rng(41)
    strokes, grains = [], []
    for _ in range(320):
        y = HOR + 186 + (r.uniform(0, 1) ** 1.35) * 400
        x = r.uniform(-60, W + 20)
        sc = (y - HOR) / 300.0
        ln = (20 + 90 * r.uniform(0, 1) ** 1.6) * sc
        if y > float(LIP(x + ln / 2)) - 6: continue
        sag = r.choice([-1, 1]) * r.uniform(1.0, 4.0) * sc
        tilt = r.normal(0, 0.05) * ln
        P = lambda t: (x + ln * t, y + sag * math.sin(math.pi * t) + tilt * t)
        cuts = np.sort(r.uniform(0.15, 0.85, r.integers(0, 3)))     # 1-3 dashes
        edges = [0.0] + [c for c in cuts for _ in (0, 1)] + [1.0]
        w = max(1.0, 1.5 * sc)
        for i in range(0, len(edges), 2):
            t0, t1 = edges[i] + (0.04 if i else 0), edges[i + 1] - (0.04 if i + 2 < len(edges) else 0)
            if t1 - t0 > 0.05: strokes.append(([P(t) for t in np.linspace(t0, t1, 8)], w))
        if r.uniform() < 0.22:                                      # a fork (Y-junction), the tell of sand ripples
            t0 = r.uniform(0.2, 0.7); px, py = P(t0); fl = ln * r.uniform(0.25, 0.45); dy = r.choice([-1, 1]) * r.uniform(2.5, 5) * sc
            strokes.append(([(px + fl * u, py + dy * u ** 1.5) for u in np.linspace(0, 1, 6)], w * 0.85))
    for _ in range(700):
        y = HOR + 186 + (r.uniform(0, 1) ** 1.2) * 400
        x = r.uniform(0, W)
        if y > float(LIP(x)) - 4: continue
        sc = (y - HOR) / 300.0
        grains.append((x, y, r.uniform(0.5, 1.1) * sc, r.uniform() < 0.5))
    def draw(dy):
        def fn(d, k, ox, oy):
            for pts, w in strokes:
                d.line(tp([(px, py + dy * w) for px, py in pts], k, ox, oy), fill=255, width=max(1, int(round(w * k))), joint='curve')
        return fn
    def dots(light):
        def fn(d, k, ox, oy):
            for x, y, rr, lt in grains:
                if lt != light: continue
                q = tp([(x - rr, y - rr * 0.6), (x + rr, y + rr * 0.6)], k, ox, oy)
                d.ellipse([q[0], q[1]], fill=255)
        return fn
    if PL or PR or PB:
        r2 = np.random.default_rng(141)
        for X, Z in margin_ground_points(r2, 4.0):
            y = HOR + F_PX * HC / Z; x = 960.0 + F_PX * X / Z
            sc = (y - HOR) / 300.0
            ln = (20 + 90 * r2.uniform(0, 1) ** 1.6) * sc
            if y > float(LIP(x + ln / 2)) - 6: continue
            sag = r2.choice([-1, 1]) * r2.uniform(1.0, 4.0) * sc
            tilt = r2.normal(0, 0.05) * ln
            P = lambda t, x=x, y=y, ln=ln, sag=sag, tilt=tilt: (x + ln * t, y + sag * math.sin(math.pi * t) + tilt * t)
            cuts = np.sort(r2.uniform(0.15, 0.85, r2.integers(0, 3)))
            edges = [0.0] + [c for c in cuts for _ in (0, 1)] + [1.0]
            w = max(1.0, 1.5 * sc)
            if in_frame(x - 2 * w - 2, y - abs(sag) - abs(tilt) - w - 2, x + ln + 2 * w + 2, y + abs(sag) + abs(tilt) + 2.3 * w + 2): continue
            for i in range(0, len(edges), 2):
                t0, t1 = edges[i] + (0.04 if i else 0), edges[i + 1] - (0.04 if i + 2 < len(edges) else 0)
                if t1 - t0 > 0.05: strokes.append(([P(t) for t in np.linspace(t0, t1, 8)], w))
        for X, Z in margin_ground_points(r2, 9.0):
            y = HOR + F_PX * HC / Z; x = 960.0 + F_PX * X / Z
            if y > float(LIP(x)) - 4: continue
            g_ = (x, y, r2.uniform(0.5, 1.1) * (y - HOR) / 300.0, r2.uniform() < 0.5)
            if not in_frame(x - 4, y - 4, x + 4, y + 4): grains.append(g_)
    box = (0, HOR + 170, W, H) if not (PL or PR or PB) else (-PL, HOR + 170, W + PR, H + PB)
    sl, mh = mask_draw(box, draw(0.0))
    _, ms = mask_draw(box, draw(1.3))
    _, gl = mask_draw(box, dots(True))
    _, gd = mask_draw(box, dots(False))
    _, xx, yy = grid(*box)
    ms = np.clip(ms - mh, 0, 1)
    I = pool(xx, yy)[0] * (1 - SH[sl])
    hi = L((58, 52, 112)) * 0.55 + I[..., None] * WARM * L((196, 162, 132)) * 0.18
    img[sl] *= (1 - 0.45 * ms - 0.30 * gd)[..., None]
    img[sl] += (mh * 0.75 + gl * 0.45)[..., None] * hi

def wisp(x0, y0, ln, rise, amp, col=(170, 160, 236), seed=0):
    """a thread of blown sand going left (downwind) from (x0, y0): a train of soft blobs, widening and fading"""
    r = np.random.default_rng(seed)
    for u in np.linspace(0, 1, 18):
        x = x0 - ln * u + r.normal(0, 0.6)
        y = y0 - rise * u ** 0.7 + 1.6 * math.sin(u * 5 + seed)
        blob(x, y, 0.8 + 3.2 * u, L(col), amp * (1 - u) ** 1.3 * (0.4 + 0.6 * min(1.0, u * 6)), target='img')

def wind_sand(part):
    """sand blowing with the wind: 'brow' spindrift off the plateau's back edge + low drifts over the ground toward the lip
    (both on the ground layer), 'crests' wisps off the nearest dunes (on the sea layer). Same draws as before, in both calls."""
    r = np.random.default_rng(63)
    brow = [(x0, r.uniform(70, 140), r.uniform(1.5, 5), r.uniform(0.14, 0.20)) for x0 in (70, 190, 420, 488, 985, 1080, 1210, 1330, 1452, 1790, 1885)]
    crests = [(x0, y0, r.uniform(40, 80), r.uniform(4, 10), r.uniform(0.08, 0.12)) for x0, y0 in SAND_CRESTS]
    lows = []
    for i in range(7):
        x0 = r.uniform(300, 660); lows.append((x0, float(LIP(x0)) - r.uniform(6, 30), r.uniform(60, 120), r.uniform(-4, 3), r.uniform(0.05, 0.08)))
    if part == 'brow':
        for i, (x0, ln, rise, amp) in enumerate(brow):
            wisp(x0, float(BROW(x0)) - 0.8, ln, rise, amp, seed=i)
        for i, (x0, y0, ln, rise, amp) in enumerate(lows):         # low drifts over the ground toward the lip, lit by the fire
            wisp(x0, y0, ln, rise, amp, col=(230, 190, 150), seed=40 + i)
    else:
        for i, (x0, y0, ln, rise, amp) in enumerate(crests):
            wisp(x0, y0 - 0.5, ln, rise, amp, col=(176, 168, 244), seed=20 + i)

def prints():
    """hoof prints from the brow down to the horse (a line leading into depth)"""
    path = [(470, BROW(470) + 12), (452, 688), (430, 718), (404, 750), (376, 782), (344, 812), (318, 836), (300, 858)]
    P = np.array(path, np.float32)
    seg = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    for s_ in np.arange(6, seg[-1], 13):
        x = float(np.interp(s_, seg, P[:, 0])); y = float(np.interp(s_, seg, P[:, 1]))
        sc = (y - HOR) / 360.0
        side = 1 if int(s_ / 13) % 2 else -1
        rx, ry = 5.5 * sc, 2.4 * sc
        sl, xx, yy = grid(x - rx * 2.5, y - ry * 3, x + rx * 2.5 + side * 7 * sc, y + ry * 3)
        g = np.exp(-(((xx - x - side * 3.5 * sc) / rx) ** 2 + ((yy - y) / ry) ** 2))
        img[sl] *= (1 - 0.45 * g)[..., None]
        g2 = np.exp(-(((xx - x - side * 3.5 * sc) / rx) ** 2 + ((yy - y + ry * 0.9) / (ry * 0.5)) ** 2))
        img[sl] += (g2 * 0.03)[..., None] * L((210, 180, 150))

def LIP(x):
    x = np.asarray(x, np.float32)
    return 930 + 0.00034 * x ** 2 + 3 * np.sin(x / 37.0)

def in_frame(x0, y0, x1, y1):
    """r27: does a box (frame px) reach into the frame? (things drawn only for the pad must not)"""
    return x1 > 0 and x0 < W and y1 > 0 and y0 < H

def margin_ground_points(r, per_m2):
    """(X, Z) on the plateau that land in the canvas pad, not in the frame: uniform on the ground (so nearer = sparser on screen)"""
    out = []
    for _ in range(int(per_m2 * 30 * 12)):
        X, Z = r.uniform(-15, 15), r.uniform(1.0, 13.0)
        x, y = 960.0 + F_PX * X / Z, HOR + F_PX * HC / Z
        if y < HOR + 160: continue
        if -PL <= x <= W + PR and y <= H + PB and not (0 <= x <= W and y <= H):
            out.append((X, Z))
    return out

def ground_bits():
    """pebbles on the plateau: bigger and sparser toward the camera"""
    r = np.random.default_rng(31)
    def pebbles():
        for _ in range(110):
            y = HOR + 185 + (r.uniform(0, 1) ** 1.6) * 330
            x = r.uniform(0, W)
            if 600 < x < 1010 and y < 900: continue              # behind the bag / duck
            if x > 1330 and y > 600: continue                    # under the user
            if y > float(LIP(x)) - 8: continue
            yield x, y, r.uniform(2.0, 4.5), r.uniform(1.0, 2.0)
        if PL or PR or PB:                                       # r27, outside the frame: their own random numbers
            r2 = np.random.default_rng(131)
            for X, Z in margin_ground_points(r2, 1.2):
                x, y = 960.0 + F_PX * X / Z, HOR + F_PX * HC / Z
                ux, uy = r2.uniform(2.0, 4.5), r2.uniform(1.0, 2.0)
                if x > 1290 and y < 1610 and x < 2060: continue  # under the user, who sits at y 1562
                if y > float(LIP(x)) - 8: continue
                sc_ = (y - HOR) / 300.0
                if in_frame(x - ux * sc_ * 3 - 1, y - uy * sc_ * 4 - 1, x + ux * sc_ * 3 + 1, y + uy * sc_ * 3 + 1): continue
                yield x, y, ux, uy
    for x, y, ux, uy in pebbles():
        sc = (y - HOR) / 300.0
        rx, ry = ux * sc, uy * sc
        sl, xx, yy = grid(x - rx * 3, y - ry * 4, x + rx * 3, y + ry * 3)
        if xx.size == 0: continue
        sh = np.exp(-(((xx - x - rx * 0.6) / (rx * 1.3)) ** 2 + ((yy - y - ry * 0.5) / (ry * 0.8)) ** 2))
        img[sl] *= (1 - 0.35 * sh)[..., None]
        st = np.clip(1 - (((xx - x) / rx) ** 2 + ((yy - y) / ry) ** 2), 0, 1)
        I = pool(xx, yy)[0] * (1 - SH[sl])
        comp(sl, L((60, 48, 80)) * (0.5 + (I * 0.9)[..., None] * WARM), np.clip(st * 6, 0, 1))

# ------------------------------------------------------------------ 8. the cliff lip, bottom left: the library's windows glow below
def arch_pts(cx, top, w, h, n=24):
    r = w / 2
    return [(cx - r, top + h)] + [(cx - r * math.cos(math.pi * u), top + r - r * math.sin(math.pi * u)) for u in np.linspace(0, 1, n)] + [(cx + r, top + h)]

def defocus_corner():
    """the bottom-left corner is nearer than the focus plane at the duck"""
    sl3, _, _ = grid(-20 - PL, 900, 800, H + 20 + PB)              # r27: the pad only extends it left / down (the frame's part as before)
    img[sl3] = cv2.GaussianBlur(img[sl3], (0, 0), 1.3 * S)

def lip_notch(part='all'):
    """part: 'all' (as round 25), 'face' (no trickles, no motes), 'motion' (only the sand trickling over the edge + the motes, r27)"""
    if part == 'motion':
        notch_trickles(); defocus_corner(); notch_motes()
        return None
    box = (-20, 900, 780, H + 20) if not (PL or PB) else (-20 - PL, 900, 1300, H + 20 + PB)
    sl, xx, yy = grid(*box)
    d = yy - LIP(xx[0])[None, :]
    void = np.clip(d * S + 0.5, 0, 1)
    v = np.clip(d / 140.0, 0, 1)
    face = L((26, 20, 54)) * (1 - v[..., None]) + L((16, 12, 34)) * v[..., None]
    face = face + (np.clip(d / 150.0, 0, 1) ** 1.4)[..., None] * L((200, 118, 56)) * 0.16      # warm light rising from the windows
    strata = np.exp(-((d - 30 - 5 * np.sin(xx / 90)) / 1.5) ** 2) * 0.55 + np.exp(-((d - 74 - 4 * np.sin(xx / 70 + 1)) / 1.3) ** 2) * 0.4
    face = face * (1 - strata[..., None] * 0.45)
    face = face * (1 - 0.22 * (0.5 + 0.5 * np.sin(xx / 7.0 + 2.0 * np.sin(yy / 31.0))) ** 4 * np.clip(d / 30, 0, 1))[..., None]
    face = face * (1 - 0.65 * np.exp(-np.clip(d, 0, None) / 16))[..., None]                  # darkest right under the lip
    face = face + (np.exp(-((d - 150) / 60) ** 2) * 0.05)[..., None] * L((120, 110, 200))      # air between us and the windows
    comp(sl, face, void, 8)
    wins = []
    for cx, top, w, h, lit in ((128, 1006, 34, 56, 0.12), (318, 1046, 30, 50, 0.10)):           # mid tones: the fire stays the brightest thing
        _, mo = mask_draw(box, poly(arch_pts(cx, top - 3, w + 6, h + 6)))
        _, mi = mask_draw(box, poly(arch_pts(cx, top, w, h)))
        comp(sl, L('#07051A'), mo * void)
        g = np.clip((yy - top) / h, 0, 1)[..., None]
        comp(sl, (L('#FFE6B0') * (1 - g) + L('#E8913A') * g) * 0.85 * lit, mi * void)
        blob(cx, top + h * 0.45, w * 1.1, L((255, 196, 107)), 0.16 * lit)
        blob(cx, top + h * 0.45, w * 3.0, L((255, 170, 90)), 0.035 * lit)
        wins.append((cx, top + h * 0.4))
    _, mw = mask_draw(box, lambda dd, k, ox, oy: dd.line(tp([(-20 - PL, 1076), (-20, 1074), (200, 1072), (420, 1078)], k, ox, oy), fill=255, width=max(1, int(2 * k))))
    img[sl] += (mw * void * 0.25)[..., None] * L((81, 72, 166))                                # a plank walkway (chapter 1's WALKS)
    if part == 'all': notch_trickles()
    defocus_corner()
    fade = np.clip(1.25 - xx / 700, 0, 1) * (xx < 780)                                          # the lip edge, crisp, warm from below (r27: x < 780 as in the frame)
    img[sl] += (np.exp(-(d / 1.1) ** 2) * 0.62 * fade)[..., None] * L((255, 176, 104))
    # uplight: the windows' light rising past the lip, warming the air over the edge (strongest above each window)
    above = (d < 0) * np.exp(np.clip(d, None, 0) / 46)
    col_ = sum(np.exp(-((xx - cx) / 120.0) ** 2) for cx, _ in wins)
    img[sl] += (above * (0.045 + 0.06 * col_) * fade)[..., None] * L((255, 160, 90))
    if part == 'all': notch_motes()
    return wins

def notch_trickles():
    for xt, ln, w in ((60, 90, 2.0), (236, 64, 1.6), (470, 40, 1.3)):                           # sand trickling over the edge, lit from below
        y0 = float(LIP(xt))
        sl2, x2, y2 = grid(xt - 22, y0 - 1, xt + 10, y0 + ln)
        tt = np.clip((y2 - y0) / ln, 0, 1)
        a = np.exp(-((x2 - xt + 12 * tt ** 1.5) / (w * (1 + 1.5 * tt))) ** 2) * (1 - tt) ** 0.8 * 0.5      # blown left as it falls
        img[sl2] += a[..., None] * (L((210, 170, 130)) * 0.22 + L((255, 170, 90)) * 0.22 * tt[..., None])

def notch_motes():
    r = np.random.default_rng(57)
    for _ in range(14):                                                                         # motes drifting up in that light
        x = r.uniform(20, 520); y = float(LIP(x)) - r.uniform(4, 90)
        blob(x, y, r.uniform(0.6, 1.1), L((255, 200, 140)), r.uniform(0.25, 0.6) * (1 - (float(LIP(x)) - y) / 110), target='img')

# ------------------------------------------------------------------ build
def build(img_, EM_, S_, rng, which, hor=470, lf=(1150, 860), lamp=(464, 571), stars=((1078, 132), (1300, 90)), star_k=0.42,
          occluders=(), stones=(), pad=(0, 0, 0, 0)):
    global img, EM, pid, S, HOR, LF, LAMP, SH, PL, PT, PR, PB
    img, EM, S, HOR, LF, LAMP = img_, EM_, S_, hor, tuple(lf), tuple(lamp)
    PL, PT, PR, PB = pad
    pid = np.zeros(img.shape[:2], np.uint8)
    SH = fire_shadows(occluders, stones)
    if MOTION:                                                   # r27: the stars, #02 / #07 apart from the sky
        with group('sky'): sky_base()
        with group('stars'): sky_stars(rng)
        with group('amber'): sky_amber(stars, star_k)
    else:
        with group('sky'):
            sky(rng, stars, star_k)
    with group('sea'):
        out = far_world(which)
        if not MOTION: wind_sand('crests')
    if MOTION:
        with group('beacons'):
            for kind, a in DEFER:
                if kind == 'flame': flame_smoke(*a)
                elif kind == 'glow': blob(*a)
        with group('caravan'):
            for kind, a in DEFER:
                if kind == 'caravan': caravan(*a)
        with group('seawisps'):
            wind_sand('crests')
    with group('ground'):
        brow_and_ground()
        out.update(brow_props())
        wind_lines()
        prints()
        ground_bits()
        if not MOTION: wind_sand('brow')
        if PB:                                                   # r27: where the user sits on the rim (outside the frame)
            sl, xx, yy = grid(1200, 1480, 2140, 1650)
            seat = np.exp(-(((xx - 1668) / 380.0) ** 6 + ((yy - 1566) / 26.0) ** 2))
            img[sl] *= (1 - 0.6 * seat)[..., None]
        if LAYER_BG is not None: defocus_corner()
    if MOTION:
        with group('groundwisps'):
            wind_sand('brow')
            if LAYER_BG is not None: defocus_corner()
    with group('notch'):
        out['windows'] = lip_notch('face' if MOTION else 'all')
    if MOTION:
        with group('trickles'):
            lip_notch('motion')
    out['hor'] = HOR
    out['brow_y'] = [float(BROW(x)) for x in (0, 480, 960, 1440, 1920)]
    out['pid'] = pid
    out['sh'] = SH
    out['dist'] = pool(*grid(-PL, -PT, W + PR, H + PB)[1:])[1]
    return out
