import sys, time, math, numpy as np, cv2
from PIL import Image, ImageDraw
from core import *
from planet import *

Q_TEXT = '唐僧西行时，差点渴死在哪儿？ · '

def overlay_img(W, H):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0)); return img, ImageDraw.Draw(img)

def fg_stars(hdr, sc, seed=0, n=5, avoid=(), amp=1.0):
    rng = np.random.default_rng(seed)
    H, W = hdr.shape[:2]; k = 0; tries = 0
    while k < n and tries < 500:
        tries += 1
        x, y = rng.uniform(0.03, 0.97) * W, rng.uniform(0.05, 0.95) * H
        if any(math.hypot(x - ax, y - ay) < ar for ax, ay, ar in avoid): continue
        a = rng.uniform(0.25, 1.0) ** 2 * amp
        col = hexlin(['#DCE2FF', '#BFC6FF', '#FFF2D8', '#E8DCFF'][k % 4])
        add_star_sprite(hdr, x, y, col, amp=a * 0.35, core=1.0 * sc + 0.4, halo=5 * sc, spikes=0.22 * a, spike_len=(14 + 34 * a) * sc, angle=math.radians(12))
        k += 1

def f1(sc, G):
    W, H = int(1920 * sc), int(1080 * sc)
    # r26 (route B): the camera is the 6–26 s previz's at 11.0 s (m15.py F1_AZ): moved ~137 deg around the galaxy (it was T's
    # azimuth + 18 deg), so that F1 -> F2 is one forward dive into arm 0's inner part; distance 215 and elevation 26 deg as before
    phi = math.radians(310.0); e = math.radians(26); D = 215
    pos = np.array([D * math.cos(e) * math.cos(phi), D * math.sin(e), D * math.cos(e) * math.sin(phi)])
    cam = aim(pos, (0, 0, 0), 1230 * sc, 400 * sc, vfov=52, W=W, H=H)
    hdr = render_galaxy(G, cam, K=10, kappa=6.0)
    hdr *= 0.30 / np.percentile(hdr.mean(-1), 99.5)
    tx, ty, tz = cam.project(T[None]); tx, ty = float(tx[0]), float(ty[0]); print('T at', tx / sc, ty / sc)
    # planet: one size for 6–26 s (m15.R = 0.3 gu); 2.035 gu from the lens gives the same 165 px radius as before (was 9 gu, 1.33 gu)
    dp = 2.035
    dirp = cam.ray(np.array(520 * sc), np.array(735 * sc))
    P = cam.pos + dirp * dp
    Rp = dp * math.sin(math.atan(165 * sc / cam.F))
    Lb = norm(np.zeros(3) - P)
    n, e1, e2 = ring_frame(cam, P, 29, -8)
    tex = make_text_strip(Q_TEXT, reps=3, size=int(96 * max(sc, 0.5)))
    ring = dict(n=n, e1=e1, e2=e2, r_in=1.36 * Rp, r_out=1.68 * Rp, tex=tex, phase=1 / 6, amp=2.2, band_amp=0.4, back=0.2)
    info = render_planet(hdr, cam, P, Rp, Lb, ring=ring, ss=2, halo=0.3, halo_amp=0.3, fill_amp=0.03)
    fg_stars(hdr, sc, seed=5, avoid=[(info['px'], info['py'], info['rpx'] * 1.9), (1230 * sc, 400 * sc, 700 * sc)])
    hdr = bloom(hdr)
    disp = finish(hdr, seed=1)
    img, dr = overlay_img(W, H)
    callout(dr, (tx - 8 * sc, ty - 6 * sc), (tx - 130 * sc, ty - 120 * sc), '目标星团 · 你的星云放在这条旋臂上', scale=sc, anchor='rm')
    f = font(SANS_R, 24 * sc)
    dr.text((W - 60 * sc, 54 * sc), '知识库 · 3,460 个切片', font=f, fill=(236, 232, 255, 190), anchor='rm')
    disp = over(disp, img)
    disp = tag(disp, 'F1 · 0:11', '星系现身 —— 从星球轮廓后面升起', scale=sc)
    return disp

def text_glimpse(W, H, n_lines=3, chars=11, size=18, seed=0):
    rng = np.random.default_rng(seed)
    pool = '出玉门关后玄奘独行穿越莫贺延碛四夜五日滴水未进沙河八百余里三藏法师长安西域经卷'
    f = font(SANS_R, size)
    img = Image.new('L', (W, H), 0); dr = ImageDraw.Draw(img)
    for i in range(n_lines):
        k = chars - int(rng.integers(0, 4))
        txt = ''.join(rng.choice(list(pool), k))
        dr.text((4, 4 + i * size * 1.5), txt, font=f, fill=255)
    return np.asarray(img, np.float32) / 255.0

def add_mask_hdr(hdr, mask, x, y, col, amp=1.0):
    h, w = mask.shape[:2]; H, W = hdr.shape[:2]
    x0, y0 = int(x), int(y)
    xa, ya = max(0, x0), max(0, y0); xb, yb = min(W, x0 + w), min(H, y0 + h)
    if xa >= xb or ya >= yb: return
    hdr[ya:yb, xa:xb] += mask[ya - y0:yb - y0, xa - x0:xb - x0, None] * np.asarray(col, np.float32) * amp

def bow_shock(hdr, cx, cy, r, sc, amp=1.0, seed=3):
    H, W = hdr.shape[:2]
    R = int(r * 4.5)
    x0, x1 = max(0, int(cx - R)), min(W, int(cx + R)); y0, y1 = max(0, int(cy - R)), min(H, int(cy + R))
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx, dy = xx - cx, yy - cy; rr = np.hypot(dx, dy) + 1e-3; th = np.arctan2(dy, dx)
    rng = np.random.default_rng(seed)
    shell = np.exp(-((rr - 1.55 * r) / (0.12 * r)) ** 2) * 0.5 + np.exp(-((rr - 1.55 * r) / (0.5 * r)) ** 2) * 0.12
    ang = np.zeros_like(th)
    for k in range(60):
        a0 = rng.uniform(-np.pi, np.pi); wdt = rng.uniform(0.01, 0.035); ln = rng.uniform(1.2, 3.2) * r
        dth = np.angle(np.exp(1j * (th - a0)))
        ang += np.exp(-(dth / wdt) ** 2) * np.exp(-np.maximum(rr - 1.55 * r, 0) / ln) * (rr > 1.45 * r) * rng.uniform(0.2, 0.7)
    m = (shell + 0.35 * ang) * amp
    hdr[y0:y1, x0:x1] += m[..., None] * hexlin('#CFC6FF')

def f2(sc, G):
    W, H = int(1920 * sc), int(1080 * sc)
    C = arm_pos(47.0, 0, d=-0.6) + np.array([0, 1.15, 0])
    vdir = norm(T - C)
    cam = aim(C, T, 1050 * sc, 455 * sc, vfov=64, W=W, H=H)
    dt = 0.2
    cam0 = cam.moved(-vdir * dt)
    hdr = render_galaxy(G, cam, K=16, kappa=4.0, soft=0.6, znear=0.4, gas_near=(2.5, 8.0), star_near=(1.2, 3.5), streak=(cam0, cam), star_gain=1.0, gas_gain=3.0, star_thin=(14.0, 0.06))
    hdr *= 0.30 / np.percentile(hdr.mean(-1), 99.5)
    tx, ty, tz = cam.project(T[None]); print('T at', tx / sc, ty / sc, tz)
    # gold beacon glow ahead
    add_gauss(hdr, float(tx[0]), float(ty[0]), 60 * sc, hexlin('#FFBE6A'), 0.10)
    add_gauss(hdr, float(tx[0]), float(ty[0]), 16 * sc, hexlin('#FFE0A8'), 0.25)
    # planet ahead, ring edge-on
    dirp = cam.ray(np.array(905 * sc), np.array(585 * sc)); dp = 12.0
    P = cam.pos + dirp * dp
    Rp = dp * math.sin(math.atan(66 * sc / cam.F))
    n, e1, e2 = ring_frame(cam, P, 4.0, -7)
    tex = make_text_strip(Q_TEXT, reps=3, size=int(96 * max(sc, 0.5)))
    tex = (cv2.GaussianBlur(tex[0], (0, 0), 3), tex[1])
    ring = dict(n=n, e1=e1, e2=e2, r_in=1.36 * Rp, r_out=1.68 * Rp, tex=tex, phase=0.0, amp=6.0, band_amp=2.0, back=0.7)
    info = render_planet(hdr, cam, P, Rp, norm(T - P + cam.u * 8), ring=ring, ss=3, halo=0.3, halo_amp=0.5, fill_amp=0.05, Lcol='#FFE0B8')
    # hero fly-by star (right, near) with streak and text glimpse
    hx, hy = 1590 * sc, 300 * sc
    add_star_sprite(hdr, hx, hy, hexlin('#DCE2FF'), amp=1.6, core=2.2 * sc + 0.5, halo=16 * sc, spikes=0.5, spike_len=150 * sc, anamorph=0.25, ana_len=520 * sc, angle=math.radians(8))
    gm = text_glimpse(int(300 * sc), int(110 * sc), n_lines=3, chars=12, size=max(9, int(20 * sc)), seed=4)
    k = max(3, int(8 * sc)); ker = np.zeros((1, k), np.float32); ker[0] = 1.0 / k
    gm = cv2.filter2D(gm, -1, ker)
    add_mask_hdr(hdr, gm, hx - 150 * sc, hy + 18 * sc, hexlin('#E6EBFF'), 0.12)
    hdr = bloom(hdr)
    disp = finish(hdr, seed=2)
    disp = subtitle(disp, '每颗星，都是一个切片', scale=sc)
    img, dr = overlay_img(W, H)
    callout(dr, (hx - 40 * sc, hy + 60 * sc), (hx - 90 * sc, hy + 190 * sc), '擦肩而过：只闪 2–3 帧看不清的字', scale=sc, anchor='rm')
    callout(dr, (info['px'] - info['rpx'] * 1.8, info['py']), (info['px'] - 330 * sc, info['py'] + 120 * sc), '问题环侧转成一条线', scale=sc, anchor='rm')
    callout(dr, (float(tx[0]), float(ty[0]) - 14 * sc), (float(tx[0]) + 120 * sc, float(ty[0]) - 150 * sc), '前方：金色目标星团', scale=sc)
    disp = over(disp, img)
    disp = tag(disp, 'F2 · 0:16.5', '穿过旋臂 —— 群星擦肩而过', scale=sc)
    return disp

def bokeh(hdr, x, y, r, col, amp=0.06, rim=0.5):
    H, W = hdr.shape[:2]
    R = int(r + 4)
    x0, x1 = max(0, int(x - R)), min(W, int(x + R)); y0, y1 = max(0, int(y - R)), min(H, int(y + R))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d = np.hypot(xx - x, yy - y)
    disc = np.clip((r - d) / 2.0 + 0.5, 0, 1)
    edge = np.exp(-((d - r * 0.93) / (0.06 * r)) ** 2)
    hdr[y0:y1, x0:x1] += (disc * (1 - rim) + edge * rim + disc * 0.25 * (d / r) ** 2)[..., None] * col * amp

def setup34(sc, G):
    W, H = int(1920 * sc), int(1080 * sc)
    C2 = arm_pos(47.0, 0, d=-0.6) + np.array([0, 1.15, 0])
    vdir = norm(T - C2)
    C = T - vdir * 25 + np.array([0, 6.5, 0])
    cam = aim(C, T, 820 * sc, 520 * sc, vfov=50, W=W, H=H)
    hdr = render_galaxy(G, cam, K=16, kappa=4.0, soft=0.8, znear=0.4, gas_near=(3.0, 9.0), star_near=(1.5, 4.0), gas_gain=2.2, star_thin=(12.0, 0.05))
    hdr *= 0.28 / np.percentile(hdr.mean(-1), 99.5)
    # chunk stars #02 and #07 (world), chosen by screen placement
    p02 = cam.pos + cam.ray(np.array(760 * sc), np.array(540 * sc)) * 25.0
    p07 = cam.pos + cam.ray(np.array(640 * sc), np.array(650 * sc)) * 22.5
    s = dict(cam=cam, hdr=hdr, p02=p02, p07=p07, W=W, H=H, sc=sc)
    # cluster stars on screen
    x, y, z = cam.project(G['tcs']); s['tcs'] = (x, y, z)
    return s

def glyph_marks(hdr, s, G, n=9, amp=0.14, seed=7):
    sc = s['sc']; x, y, z = s['tcs']
    order = np.argsort(z)[:n]
    for i, k in enumerate(order):
        gm = text_glimpse(int(80 * sc) + 4, int(44 * sc) + 4, n_lines=2, chars=4, size=max(6, int(11 * sc)), seed=seed + i)
        gm = cv2.GaussianBlur(gm, (0, 0), 0.6)
        add_mask_hdr(hdr, gm, x[k] + 7 * sc, y[k] - 5 * sc, hexlin('#FFE0A8'), amp)
    return [(x[k], y[k]) for k in order]

def f3(sc, G):
    s = setup34(sc, G); cam, hdr, W, H = s['cam'], s['hdr'], s['W'], s['H']
    x02, y02, _ = cam.project(s['p02'][None]); x07, y07, _ = cam.project(s['p07'][None])
    x02, y02, x07, y07 = float(x02[0]), float(y02[0]), float(x07[0]), float(y07[0])
    add_star_sprite(hdr, x02, y02, hexlin('#FFE0A8'), amp=0.9, core=1.6 * sc + 0.4, halo=9 * sc, spikes=0.25, spike_len=40 * sc, angle=math.radians(10))
    add_star_sprite(hdr, x07, y07, hexlin('#FFE6C0'), amp=0.7, core=1.5 * sc + 0.4, halo=8 * sc, spikes=0.2, spike_len=34 * sc, angle=math.radians(10))
    gl = glyph_marks(hdr, s, G)
    # planet: small, flying toward #02, passing near #07
    dirp = cam.ray(np.array(560 * sc), np.array(720 * sc)); dp = 9.0
    P = cam.pos + dirp * dp
    Rp = dp * math.sin(math.atan(24 * sc / cam.F))
    n, e1, e2 = ring_frame(cam, P, 12.0, -10)
    tex = make_text_strip(Q_TEXT, reps=3, size=int(96 * max(sc, 0.5)))
    tex = (cv2.GaussianBlur(tex[0], (0, 0), 2), tex[1])
    ring = dict(n=n, e1=e1, e2=e2, r_in=1.36 * Rp, r_out=1.68 * Rp, tex=tex, phase=0.0, amp=4.0, band_amp=1.2, back=0.6)
    info = render_planet(hdr, cam, P, Rp, norm(s['p02'] - P), ring=ring, ss=3, halo=0.3, halo_amp=0.5, fill_amp=0.05, Lcol='#FFE0B8')
    # wake behind the planet
    px, py = info['px'], info['py']
    for k in range(5):
        ox = (k - 2) * 3.5 * sc
        L = (260 - 25 * abs(k - 2)) * sc
        xs = np.linspace(0, 1, 200)
        xx = px - 0.62 * L * xs + ox; yy = py + 0.78 * L * xs + ox * 0.3
        w = np.full((200, 3), 1.0, np.float32) * hexlin('#CFC6FF') * (0.06 * (1 - xs) ** 1.5)[:, None] * (1.0 if k == 2 else 0.45)
        hdr += cv2.GaussianBlur(splat(H, W, xx, yy, w), (0, 0), 1.2 * sc + 0.3)
    # bokeh foreground stars
    rng = np.random.default_rng(12)
    for (bx, by, br, c) in [(1720, 150, 120, '#8FB4FF'), (1830, 880, 95, '#FFBE6A'), (120, 950, 150, '#B58CFF')]:
        bokeh(hdr, bx * sc, by * sc, br * sc, hexlin(c), amp=0.018, rim=0.35)
    hdr = bloom(hdr)
    disp = finish(hdr, seed=3)
    disp = subtitle(disp, '意思相近的切片，聚成星团', scale=sc)
    img, dr = overlay_img(W, H)
    callout(dr, (x02 + 6 * sc, y02 - 6 * sc), (x02 + 150 * sc, y02 - 160 * sc), '#02 · 将被命中', scale=sc)
    callout(dr, (x07 - 6 * sc, y07 - 4 * sc), (x07 - 150 * sc, y07 - 70 * sc), '#07 · 将被擦过', scale=sc, anchor='rm')
    gx, gy = max(gl, key=lambda p: p[0])
    callout(dr, (gx + 30 * sc, gy), (gx + 260 * sc, gy - 150 * sc), '星里只有淡淡字纹，命中前不展开切片', scale=sc)
    disp = over(disp, img)
    disp = tag(disp, 'F3 · 0:19.5', '刹车 —— 空地里的“亮灯村落”', scale=sc)
    return disp

def glyph_sparks(hdr, cx, cy, sc, seed=5, n=16, rmin=50, rmax=230, amp=0.9):
    rng = np.random.default_rng(seed)
    H, W = hdr.shape[:2]
    chars = list('唐僧西行时差点渴死在哪儿？')
    for i in range(n):
        ch = chars[i % len(chars)]
        a = rng.uniform(0, 2 * np.pi); r = rng.uniform(rmin, rmax) * sc
        x, y = cx + r * math.cos(a), cy + r * math.sin(a) * 0.7
        size = int(rng.uniform(14, 30) * sc) + 4
        f = font(SERIF, size)
        im = Image.new('L', (size * 2, size * 2), 0); ImageDraw.Draw(im).text((size, size), ch, font=f, fill=255, anchor='mm')
        im = im.rotate(rng.uniform(-60, 60), resample=Image.BILINEAR)
        m = np.asarray(im, np.float32) / 255.0
        k = max(3, int(rng.uniform(6, 20) * sc)); ang = math.degrees(a)
        ker = np.zeros((k, k), np.float32); ker[k // 2, :] = 1.0 / k
        M = cv2.getRotationMatrix2D((k / 2 - 0.5, k / 2 - 0.5), -ang, 1.0)
        ker = cv2.warpAffine(ker, M, (k, k)); ker /= max(ker.sum(), 1e-6)
        m = cv2.filter2D(m, -1, ker)
        fade = (1 - (r / sc - rmin) / (rmax - rmin)) ** 1.2
        add_mask_hdr(hdr, m, x - size, y - size, hexlin('#FFE6B8'), amp * (0.25 + 0.75 * fade))

def ring_wave(hdr, cx, cy, ax, ay, ang, col, amp=1.0, width=2.0, inner=0.25):
    H, W = hdr.shape[:2]
    R = int(max(ax, ay) + 30)
    x0, x1 = max(0, int(cx - R)), min(W, int(cx + R)); y0, y1 = max(0, int(cy - R)), min(H, int(cy + R))
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    c, s_ = math.cos(ang), math.sin(ang)
    dx, dy = xx - cx, yy - cy
    u = (dx * c + dy * s_) / ax; v = (-dx * s_ + dy * c) / ay
    q = np.sqrt(u * u + v * v)
    d = (q - 1) * min(ax, ay)
    m = np.exp(-(d / width) ** 2) + inner * np.exp(np.minimum(d, 0) / (0.12 * min(ax, ay))) * (d < 0) + 0.15 * np.exp(-np.maximum(d, 0) / 6.0) * (d > 0)
    hdr[y0:y1, x0:x1] += m[..., None] * col * amp

def f4(sc, G):
    s = setup34(sc, G); cam, hdr, W, H = s['cam'], s['hdr'], s['W'], s['H']
    x02, y02, _ = cam.project(s['p02'][None]); x07, y07, _ = cam.project(s['p07'][None])
    x02, y02, x07, y07 = float(x02[0]), float(y02[0]), float(x07[0]), float(y07[0])
    # similarity-lit cluster stars
    tx, ty, tz = s['tcs']
    rng = np.random.default_rng(3)
    dd = np.hypot(tx - x02, ty - y02) / sc
    sim = np.clip(0.86 - dd / 900 + rng.normal(0, 0.04, len(dd)), 0.3, 0.84)
    for k in range(len(tx)):
        a = max(0.0, (sim[k] - 0.45)) ** 1.6 * 1.6
        add_star_sprite(hdr, float(tx[k]), float(ty[k]), hexlin('#FFD08A'), amp=a, core=1.2 * sc + 0.4, halo=7 * sc, spikes=0.0)
    hdr *= 1.0
    # #07 grazed
    add_star_sprite(hdr, x07, y07, hexlin('#FFE6C0'), amp=1.1, core=1.6 * sc + 0.4, halo=10 * sc, spikes=0.3, spike_len=50 * sc, angle=math.radians(10))
    ring_wave(hdr, x07, y07, 34 * sc, 24 * sc, 0.2, hexlin('#FFD08A'), amp=0.18, width=1.2 * sc + 0.3, inner=0.2)
    # graze trail: planet path lower-left -> past #07 -> #02
    pts = np.array([[520, 760], [600, 690], x07 / sc + np.array([12, -16]), [700, 590], [x02 / sc, y02 / sc]]) * sc
    tt = np.linspace(0, 1, 400)
    from scipy_free import catmull
    path = catmull(pts, 400)
    w = (np.ones((len(path), 3), np.float32) * hexlin('#CFC6FF')) * (0.05 * tt[:, None] ** 1.5)
    hdr += cv2.GaussianBlur(splat(H, W, path[:, 0], path[:, 1], w), (0, 0), 1.3 * sc + 0.3)
    # impact flash + shockwave
    add_star_sprite(hdr, x02, y02, hexlin('#FFE0A8'), amp=5.0, core=3.0 * sc + 0.6, halo=40 * sc, spikes=1.4, spike_len=260 * sc, anamorph=0.35, ana_len=600 * sc, angle=math.radians(10), nspk=6)
    add_gauss(hdr, x02, y02, 120 * sc, hexlin('#FFBE6A'), 0.12)
    ring_wave(hdr, x02, y02, 210 * sc, 120 * sc, -0.12, hexlin('#FFD9A0'), amp=0.55, width=2.2 * sc + 0.4, inner=0.25)
    ring_wave(hdr, x02, y02, 120 * sc, 68 * sc, -0.12, hexlin('#FFE6C0'), amp=0.25, width=1.6 * sc + 0.3, inner=0.15)
    glyph_sparks(hdr, x02, y02, sc, n=16, rmin=60, rmax=250, amp=0.55)
    hdr = bloom(hdr)
    disp = finish(hdr, seed=4)
    # ---- UI layer: chunk card + question + match lines
    img, dr = overlay_img(W, H)
    glow, dg = overlay_img(W, H)
    fq = font(SERIF, 38 * sc); fb = font(SERIF_M, 32 * sc); fm = font(SANS_R, 21 * sc); fs = font(SANS_M, 21 * sc)
    body = '出玉门关后，玄奘独行穿越莫贺延碛，四夜五日滴水未进。'
    q = '唐僧西行时，差点渴死在哪儿？'
    pad = 36 * sc
    bw = dr.textlength(body, font=fb)
    cx0, cy0 = 905 * sc, 600 * sc
    cw, ch = bw + 2 * pad, 172 * sc
    by = cy0 + 54 * sc
    bx0 = cx0 + pad
    qw = dr.textlength(q, font=fq); qx0 = bx0 + (bw - qw) / 2; qy = cy0 - 96 * sc
    dark, dd_ = overlay_img(W, H)
    dd_.rounded_rectangle((qx0 - 40 * sc, qy - 34 * sc, qx0 + qw + 40 * sc, qy + 34 * sc), radius=34 * sc, fill=(8, 6, 22, 150))
    dark = dark.filter(ImageFilter.GaussianBlur(14 * sc))
    def span(txt, f, x0, i, j):
        return x0 + dr.textlength(txt[:i], font=f), x0 + dr.textlength(txt[:j], font=f)
    # card
    dg.rounded_rectangle((cx0, cy0, cx0 + cw, cy0 + ch), radius=18 * sc, outline=(255, 190, 106, 255), width=int(6 * sc) + 1)
    dr.rounded_rectangle((cx0, cy0, cx0 + cw, cy0 + ch), radius=18 * sc, fill=(18, 15, 44, 205), outline=(255, 204, 140, 200), width=max(1, int(2 * sc)))
    # word highlights in body
    pairs = [((6, 10), (17, 25), 1.0), ((11, 13), (12, 16), 1.0), ((0, 2), (6, 8), 0.45)]
    for (qi, bi, strength) in pairs:
        b0, b1 = span(body, fb, bx0, *bi)
        al = int(70 * strength)
        dr.rounded_rectangle((b0 - 3 * sc, by - 24 * sc, b1 + 3 * sc, by + 24 * sc), radius=8 * sc, fill=(255, 190, 106, al))
    dr.text((bx0, by), body, font=fb, fill=(250, 244, 255, 255), anchor='lm')
    dr.line((bx0, cy0 + 104 * sc, cx0 + cw - pad, cy0 + 104 * sc), fill=(255, 255, 255, 40), width=max(1, int(1 * sc)))
    dr.text((bx0, cy0 + 136 * sc), '#02 · 玄奘西行 › 一、出玉门关', font=fm, fill=(214, 208, 240, 220), anchor='lm')
    dr.text((cx0 + cw - pad, cy0 + 136 * sc), '相似度 0.91 · Top-1', font=fs, fill=(255, 204, 140, 255), anchor='rm')
    # question (re-formed from the ring)
    dg.text((qx0, qy), q, font=fq, fill=(255, 220, 160, 255), anchor='lm')
    dr.text((qx0, qy), q, font=fq, fill=(255, 242, 216, 255), anchor='lm')
    # match lines
    for (qi, bi, strength) in pairs:
        q0, q1 = span(q, fq, qx0, *qi); b0, b1 = span(body, fb, bx0, *bi)
        al = int(230 * strength)
        dr.line((q0, qy + 26 * sc, q1, qy + 26 * sc), fill=(255, 204, 140, al), width=max(1, int(2.5 * sc)))
        p0 = np.array([(q0 + q1) / 2, qy + 28 * sc]); p1 = np.array([(b0 + b1) / 2, by - 26 * sc])
        cpts = [p0, p0 + np.array([0, 34 * sc]), p1 - np.array([0, 34 * sc]), p1]
        tt = np.linspace(0, 1, 60)[:, None]
        bz = ((1 - tt) ** 3) * cpts[0] + 3 * ((1 - tt) ** 2) * tt * cpts[1] + 3 * (1 - tt) * tt ** 2 * cpts[2] + tt ** 3 * cpts[3]
        pts_ = [tuple(p) for p in bz]
        if strength < 0.9:
            for i in range(0, len(pts_) - 1, 4): dr.line(pts_[i:i + 2], fill=(255, 204, 140, al), width=max(1, int(2 * sc)))
        else:
            dr.line(pts_, fill=(255, 204, 140, al), width=max(1, int(3 * sc)), joint='curve')
            dg.line(pts_, fill=(255, 190, 106, 255), width=int(8 * sc) + 1)
        dr.ellipse((p1[0] - 3.5 * sc, p1[1] - 3.5 * sc, p1[0] + 3.5 * sc, p1[1] + 3.5 * sc), fill=(255, 214, 160, al))
    # leader from star to card
    dr.line((x02 + 18 * sc, y02 + 10 * sc, cx0, cy0 + 40 * sc), fill=(255, 214, 160, 150), width=max(1, int(1.5 * sc)))
    # #07 label (diegetic)
    dr.text((x07 - 16 * sc, y07 + 30 * sc), '#07 · 0.87 · Top-2', font=fs, fill=(255, 214, 160, 230), anchor='rm')
    # a few similarity numbers
    order = np.argsort(-sim)[:3]
    for k in order:
        dr.text((float(tx[k]) + 10 * sc, float(ty[k]) - 12 * sc), '%.2f' % sim[k], font=font(SANS_R, 16 * sc), fill=(255, 214, 160, 150), anchor='lm')
    disp = over(disp, dark)
    disp = add_glow_layer(disp, glow, sig=10 * sc, amt=0.35)
    disp = over(disp, img)
    disp = subtitle(disp, '字不一样，意思一样', scale=sc)
    img2, d2 = overlay_img(W, H)
    callout(d2, (qx0 + qw + 6 * sc, qy), (qx0 + qw + 60 * sc, qy - 110 * sc), '问题环碎裂后，在切片上方重新拼回', scale=sc, anchor='rm')
    disp = over(disp, img2)
    disp = tag(disp, 'F4 · 0:21', '命中 —— 切片只在这一刻展开', scale=sc)
    return disp

if False:
    which = sys.argv[1]; sc = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
    t0 = time.time(); G = build_galaxy()
    d = globals()[which.lower()](sc, G)
    save(d, 'out/%s_%s.png' % (which, 'full' if sc >= 1 else 'prev'))
    print('done %.1fs' % (time.time() - t0))

def f5(sc, G):
    from clouds import make_heightfield, render_clouds
    W, H = int(1920 * sc), int(1080 * sc)
    hf = make_heightfield()
    pitch = -22.0
    fwd = (0.0, math.sin(math.radians(pitch)), -math.cos(math.radians(pitch)))
    cam = Cam((0, hf['hmax'] + 3.4, 0), fwd=fwd, vfov=62, W=W, H=H)
    hy = H / 2 - cam.F * math.tan(math.radians(-pitch))
    print('horizon y', hy / sc)
    # moon & meteor
    mx, my = 300 * sc, 105 * sc
    Lm = cam.ray(np.array(mx), np.array(my))
    hx, hyy = 1080 * sc, 710 * sc
    rd = cam.ray(np.array(hx), np.array(hyy))
    t_plane = (cam.pos[1] - 0.6) / -rd[1]
    M = cam.pos + rd * t_plane * 0.72
    print('meteor height above 0:', M[1], 'dist', t_plane * 0.72)
    col, alpha, depth = render_clouds(cam, hf, Lm, res=1.0, steps=170, point_lights=[(M, hexlin('#FFB45C'), 2.2, 0.6)], fog_d=110.0)
    # ---- sky
    yy = np.arange(H, dtype=np.float32)[:, None, None]
    tsky = np.clip((hy - yy) / max(hy, 1), 0, 1)
    sky = (hexlin('#3A3478') * 0.55 * (1 - tsky) ** 3 + hexlin('#120F33') * 0.25) * np.ones((1, W, 1), np.float32)
    xx = np.arange(W, dtype=np.float32)[None, :, None]
    dm = np.hypot(xx - mx, yy - my) / sc
    sky = sky + hexlin('#C9C3F2') * (0.20 * np.exp(-dm / 160) + 0.05 * np.exp(-dm / 520))
    # galaxy band (rendered from inside the disk)
    thI = arm_th(58.0, 0) + np.pi / 2
    S = np.array([58 * math.cos(thI), 2.2, 58 * math.sin(thI)])
    scam = aim(S, (0, 0, 0), 1480 * sc, 150 * sc, vfov=80, W=W, H=H, roll=-8)
    gal = render_galaxy(G, scam, K=12, kappa=5.0, soft=1.0, znear=0.5, gas_near=(4.0, 12.0), star_near=(2.0, 6.0), star_thin=(12.0, 0.08), gas_gain=1.5)
    gal *= 0.42 / np.percentile(gal.mean(-1), 99.7)
    hmask = smoothstep(hy + 2 * sc, hy - 46 * sc, yy[..., 0])[..., None]
    sky = sky + gal * hmask
    hdr = sky * (1 - alpha[..., None]) + col * alpha[..., None] * 0.5
    # screen-space mist (stretched fbm), thicker toward the horizon
    from clouds import fbm_tile
    mist = fbm_tile(512, 3.2, 21, kmin=2)
    mist = cv2.resize(mist, (W, int(H * 0.6)), interpolation=cv2.INTER_CUBIC)
    mist = cv2.resize(mist, (W, H), interpolation=cv2.INTER_CUBIC)
    env = smoothstep(hy - 4 * sc, hy + 60 * sc, yy[..., 0]) * np.exp(-np.maximum(yy[..., 0] - hy, 0) / (420 * sc))
    mist = smoothstep(0.2, 1.6, mist) * env
    hdr += mist[..., None] * (hexlin('#5A55A8') * 0.10 + hexlin('#C9C3F2') * 0.03)
    haze = np.exp(-np.abs(yy - hy) / (24 * sc)) * 0.5 + np.exp(-np.maximum(yy - hy, 0) / (110 * sc)) * (yy > hy) * 0.18
    hdr += haze * (hexlin('#4B4590') * 0.35 + hexlin('#C9C3F2') * 0.12 * np.exp(-np.abs(xx - mx) / (500 * sc)))
    # moon disk (crescent)
    R = 30 * sc
    ys_, xs_ = np.mgrid[0:H, 0:W].astype(np.float32)
    d1 = np.hypot(xs_ - mx, ys_ - my); d2 = np.hypot(xs_ - (mx + 0.42 * R), ys_ - (my - 0.18 * R))
    disk = np.clip(R - d1 + 0.5, 0, 1); cut = np.clip(d2 - R * 0.96 + 0.5, 0, 1)
    hdr += (disk * cut)[..., None] * hexlin('#F4F0FF') * 2.2 + (disk * (1 - cut))[..., None] * hexlin('#5A55A8') * 0.06
    # meteor trail (screen space) + head
    tail = np.array([[hx, hyy], [hx - 60 * sc, hyy - 250 * sc], [hx - 160 * sc, hyy - 500 * sc], [hx - 300 * sc, -80 * sc]])
    from scipy_free import catmull
    path = catmull(tail, 900)
    tt = np.linspace(0, 1, len(path))
    wcol = (hexlin('#FFB45C')[None] * (1 - tt[:, None]) ** 1.4 * 0.5 + hexlin('#FFF2D8')[None] * (1 - tt[:, None]) ** 6 * 0.7) * 0.45
    lay = splat(H, W, path[:, 0], path[:, 1], wcol.astype(np.float32))
    hdr += cv2.GaussianBlur(lay, (0, 0), 1.2 * sc + 0.5) * 0.7 + cv2.GaussianBlur(lay, (0, 0), 5 * sc) * 1.6 + cv2.GaussianBlur(lay, (0, 0), 18 * sc) * 2.2 + cv2.GaussianBlur(lay, (0, 0), 60 * sc) * 2.0
    add_star_sprite(hdr, hx, hyy, hexlin('#FFD49A'), amp=3.0, core=2.6 * sc + 0.5, halo=26 * sc, spikes=0.6, spike_len=120 * sc, anamorph=0.2, ana_len=380 * sc, angle=math.radians(-20))
    add_gauss(hdr, hx, hyy + 60 * sc, 160 * sc, hexlin('#FFB45C'), 0.05)
    glyph_trail(hdr, path, sc)
    hdr = bloom(hdr, strength=0.9)
    disp = finish(hdr, bg_top='#07061A', bg_bot='#120F33', vignette=0.32, seed=5)
    disp = subtitle(disp, '被命中的切片，开始下坠', scale=sc)
    img, dr = overlay_img(W, H)
    callout(dr, (1720 * sc, hy), (1700 * sc, hy + 120 * sc), '下摇约 22°：地平线还在画面上沿', scale=sc, anchor='rm')
    callout(dr, (hx + 18 * sc, hyy + 8 * sc), (hx + 220 * sc, hyy + 120 * sc), '#02 变成流星，坠向云海（进云后化鸟）', scale=sc)
    disp = over(disp, img)
    disp = tag(disp, 'F5 · 0:25', '下摇 —— 星河在上，月下云海在下（不是俯视）', scale=sc)
    return disp

def glyph_trail(hdr, path, sc, seed=9, n=12):
    rng = np.random.default_rng(seed)
    chars = list('出玉门关玄奘独行莫贺延碛四夜五日滴水未进')
    for i in range(n):
        k = int(len(path) * rng.uniform(0.04, 0.45))
        x, y = path[k]
        x += rng.normal(0, 46) * sc; y += rng.normal(0, 20) * sc
        size = int(rng.uniform(10, 20) * sc) + 3
        f = font(SERIF, size)
        im = Image.new('L', (size * 2, size * 2), 0); ImageDraw.Draw(im).text((size, size), chars[i % len(chars)], font=f, fill=255, anchor='mm')
        im = im.rotate(rng.uniform(-90, 90), resample=Image.BILINEAR)
        m = cv2.GaussianBlur(np.asarray(im, np.float32) / 255.0, (0, 0), 0.6)
        fade = (1 - k / len(path) / 0.45)
        add_mask_hdr(hdr, m, x - size, y - size, hexlin('#FFD49A'), 0.3 * fade + 0.05)

if __name__ == '__main__':
    which = sys.argv[1]; sc = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
    t0 = time.time(); G = build_galaxy()
    d = globals()[which.lower()](sc, G)
    save(d, 'out/%s_%s.png' % (which, 'full' if sc >= 1 else 'prev'))
    print('done %.1fs' % (time.time() - t0))
