# F6a (new) — inside the cloud well, near-level telephoto: the meteor's glyphs coil into the kingfisher
import sys, time, math, os
import numpy as np, cv2
from PIL import Image, ImageDraw
from core import *
from clouds import fbm_tile
from frames2 import overlay_img, paste_rgba, add_mask_hdr, remap_wrap, cloud_puff, comp_puff, stroke_path
from bird import kingfisher
from scipy_free import catmull

CH = list('出玉门关玄奘独行莫贺延碛四夜五日滴水未进')

def vgrad(H, W, stops):
    y = np.linspace(0, 1, H)[:, None]
    out = np.zeros((H, 1, 3), np.float32)
    ys = [s[0] for s in stops]
    for c in range(3):
        out[:, 0, c] = np.interp(y[:, 0], ys, [s[1][c] for s in stops])
    return np.repeat(out, W, 1)

def tex(W, H, per, beta, seed, kmin=1, sx=1.0, sy=1.0):
    T = fbm_tile(256, beta, seed, kmin=kmin)
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    return remap_wrap(T, xs / per * 64 * sx, ys / per * 64 * sy)

def beam_frame(W, H, sc, p0, p1):
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.array(p1, float) - np.array(p0, float); L = np.linalg.norm(d); d /= L
    n = np.array([-d[1], d[0]])
    rx, ry = xs - p0[0], ys - p0[1]
    along = (rx * d[0] + ry * d[1]) / L                  # 0 at top, 1 at bottom
    perp = rx * n[0] + ry * n[1]
    return along, perp, d, n

def f6a(sc):
    W, H = int(1920 * sc), int(1080 * sc)
    rng = np.random.default_rng(27)
    # ---- 1. the well's air: moonlit above, pond-cyan below (no sky, no ground)
    # ---- beam geometry (slanted ~12 deg from vertical, through the bird)
    bird_xy = np.array([0.455 * W, 0.315 * H])
    p0 = (0.535 * W, -0.08 * H); p1 = (0.355 * W, 1.10 * H)
    along, perp, bd, bn = beam_frame(W, H, sc, p0, p1)
    wB = (95 + 70 * np.clip(along, 0, 1)) * sc
    prof = np.exp(-(perp / wB) ** 2)
    prof_w = np.exp(-(perp / (wB * 3.2)) ** 2)
    # ---- 2. the far side of the well, stacked into layers by the long lens (every layer backed by the next: no sky)
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    yf = ys / H
    air = vgrad(H, W, [(0.0, hexlin('#3A3488') * 0.12), (0.5, hexlin('#221F58') * 0.05), (1.0, hexlin('#1D7686') * 0.10)])
    hdr = air.copy()
    x1 = np.arange(W, dtype=np.float32)
    def billow_edge(y_top, rmin, rmax, seed):
        r_ = np.random.default_rng(seed)
        prof = np.zeros(W, np.float32)
        x = -0.1 * W
        while x < 1.1 * W:                                   # big domes
            r = r_.uniform(rmin, rmax) * sc; hgt = r * r_.uniform(0.30, 0.55)
            m = np.abs(x1 - x) < r
            prof[m] = np.maximum(prof[m], hgt * np.sqrt(np.clip(1 - ((x1[m] - x) / r) ** 2, 0, 1)) + r_.uniform(-0.15, 0.15) * r)
            x += r * r_.uniform(0.55, 1.05)
        for (a, b, hk) in ((0.22, 0.42, 0.45), (0.07, 0.15, 0.40)):   # cauliflower on top
            add = np.zeros(W, np.float32); x = -0.1 * W
            while x < 1.1 * W:
                r = r_.uniform(a * rmin, b * rmax) * sc
                m = np.abs(x1 - x) < r
                add[m] = np.maximum(add[m], r * hk * r_.uniform(0.6, 1.2) * np.sqrt(np.clip(1 - ((x1[m] - x) / r) ** 2, 0, 1)))
                x += r * r_.uniform(0.7, 1.3)
            prof += add
        n1 = np.interp(x1, np.linspace(0, W, 40), r_.normal(0, 1, 40)) * 5 * sc
        return y_top - prof + n1
    NLy = 10
    r0 = np.random.default_rng(9)
    tops = np.concatenate([[-0.12], np.linspace(0.03, 0.88, NLy - 1) + r0.uniform(-0.035, 0.035, NLy - 1)])
    for k in range(NLy):
        t = k / (NLy - 1)
        near_k = np.clip(0.40 + 0.55 * t + r0.uniform(-0.12, 0.12), 0.3, 1.0)
        edge = billow_edge(tops[k] * H, 110, 320, 70 + k)
        d = ys - edge[None, :]
        inside = smoothstep(-3.0 * sc, 3.0 * sc, d)
        nb = tex(W, H, (240 + 60 * k) * sc, 3.0, 80 + k, 1, sx=1.0, sy=1.6)
        lam = (60 + 35 * np.tanh(nb)) * sc * (1.3 - 0.5 * t)
        topfade = np.exp(-np.maximum(d, 0) / lam)
        rimv = np.exp(-np.maximum(d, 0) / (6 * sc + 1))
        moon = (1.0 - 0.55 * yf) * (1 + 1.4 * prof_w)
        cyan = smoothstep(0.45, 1.05, yf) * (1 - topfade)
        lit = hexlin('#DCD6FA') * (0.24 * near_k) * (moon * (0.20 + 0.80 * topfade))[..., None]
        body = hexlin('#2E2A66') * (0.036 + 0.022 * (1 - near_k)) * (1 + 0.25 * np.tanh(nb))[..., None] + hexlin('#3FC6DA') * (0.11 * near_k * cyan)[..., None]
        col = body + lit + hexlin('#EEF2FF') * (0.08 * near_k * rimv * moon)[..., None]
        col = col * near_k + air * (1 - near_k) * 0.9
        halo = np.exp(-np.maximum(-d, 0) / (14 * sc + 1)) * (1 - inside)       # silver lining bleeding past the edge
        hdr = hdr * (1 - inside[..., None]) + col * inside[..., None] + hexlin('#C9D4F6') * (0.035 * near_k * halo * moon)[..., None]
    # moonlight pouring down the well: the upper frame glows
    hdr += hexlin('#B8B2EA') * (0.07 * (1 - smoothstep(0.0, 0.50, yf)) * (0.6 + 0.4 * prof_w))[..., None]
    hdr = cv2.GaussianBlur(hdr, (0, 0), 0.9 * sc + 0.3)
    # ---- 3. the moon shaft
    # rotate streak texture into the shaft direction
    T = fbm_tile(256, 2.4, 61, kmin=2)
    u = perp / (40 * sc) * 6; v = along * 3
    stk = remap_wrap(T, u + 30, v + 30)
    Ib = prof * (0.30 + 0.70 * smoothstep(-0.6, 1.4, stk) ** 1.3) * (1.0 - 0.45 * np.clip(along, 0, 1))
    hdr += hexlin('#C9D8FF') * (0.17 * Ib)[..., None] + hexlin('#9FB0E8') * (0.03 * prof_w)[..., None]
    # motes in the shaft
    for i in range(int(420 * sc) + 60):
        a_ = rng.uniform(0, 1); pp = rng.normal(0, 0.55)
        q = np.array(p0) + (np.array(p1) - np.array(p0)) * a_ + bn * pp * (95 + 70 * a_) * sc
        add_gauss(hdr, q[0], q[1], rng.uniform(0.5, 1.2) * sc + 0.3, hexlin('#DCE6FF'), rng.uniform(0.05, 0.5) ** 2 * 0.6)
    # ---- 4. near walls of the well (out of focus, streaming up)
    for side in (-1, 1):
        r_ = np.random.default_rng(300 + side)
        hn = np.zeros((H, W), np.float32) - 1e3
        y = -0.1 * H
        while y < 1.15 * H:
            rx = r_.uniform(220, 380) * sc; ry = rx * r_.uniform(0.7, 1.0)
            cx = (0.0 if side < 0 else 1.0) * W + side * (-1) * r_.uniform(-40, 150) * sc
            xa, xb = int(max(0, cx - rx)), int(min(W, cx + rx)); ya, yb = int(max(0, y - ry)), int(min(H, y + ry))
            if xa < xb and ya < yb:
                d2 = ((xs[ya:yb, xa:xb] - cx) / rx) ** 2 + ((ys[ya:yb, xa:xb] - y) / ry) ** 2
                hb = np.where(d2 < 1, ry * np.sqrt(np.clip(1 - d2, 0, 1)), -1e3)
                hn[ya:yb, xa:xb] = np.maximum(hn[ya:yb, xa:xb], hb)
            y += ry * r_.uniform(0.8, 1.3)
        an = smoothstep(0, 30 * sc, hn).astype(np.float32)
        hn2 = np.where(hn < -100, 0, hn)
        gy, gx = np.gradient(cv2.GaussianBlur(hn2, (0, 0), 3 * sc + 1))
        nn = np.stack([-gx, -gy, np.ones_like(gx)], -1); nn /= np.linalg.norm(nn, axis=-1, keepdims=True)
        Lb = norm(np.array([-side * 0.8, -0.3, 0.5]))       # rim light from the shaft in the middle
        rim = np.clip((nn * Lb).sum(-1), 0, 1) ** 3
        cn = hexlin('#16143A') * 0.016 + hexlin('#C4BEEE') * (0.14 * rim)[..., None] + hexlin('#3FC6DA') * (0.05 * rim * smoothstep(0.5, 1.0, yf))[..., None]
        lay = np.concatenate([cn * an[..., None], an[..., None]], -1).astype(np.float32)
        lay = cv2.GaussianBlur(lay, (0, 0), sigmaX=9 * sc + 1, sigmaY=30 * sc + 1)
        hdr[:] = hdr * (1 - np.clip(lay[..., 3:], 0, 1)) + lay[..., :3]
    # ---- 5. the meteor's glyph ribbon: comes down the shaft, then coils round the bird (front loops drawn after it)
    B = bird_xy
    BA = math.radians(-38)                                   # bird axis (beak up-right)
    ax = np.array([math.cos(BA), math.sin(BA)]); ay = np.array([-ax[1], ax[0]])
    C0 = B + ax * 0.02 * 400 * sc
    th = np.linspace(-0.35 * math.pi, 2.9 * math.pi, 900)
    f_ = (th - th[0]) / (th[-1] - th[0])
    ra = 400 * sc * (0.78 - 0.62 * f_ ** 0.85); rb = ra * 0.40
    loop = C0[None] + (ra * np.cos(th))[:, None] * ax[None] + (rb * np.sin(th))[:, None] * ay[None]
    s0 = loop[0]
    inc = catmull(np.array([[0.600 * W, -0.12 * H], [0.590 * W, -0.03 * H], [0.5 * (0.59 * W + s0[0]) + 30 * sc, 0.5 * (-0.03 * H + s0[1])], s0]), 300)
    P = np.vstack([inc, loop])
    front = np.concatenate([np.ones(len(inc), bool), np.sin(th) > 0.0])
    tt = np.linspace(0, 1, len(P))
    def ribbon(mask_sel, amp):
        Pm = P.copy(); sel = mask_sel
        widths = (30 * (1 - tt) ** 0.8 + 5) * sc
        m = np.zeros((H, W), np.float32)
        for i in range(len(P) - 1):
            if not (sel[i] and sel[i + 1]): continue
            w = max(1, int(round(widths[i])))
            cv2.line(m, (int(P[i][0] * 4), int(P[i][1] * 4)), (int(P[i + 1][0] * 4), int(P[i + 1][1] * 4)), 1.0, w, cv2.LINE_AA, 2)
        texr = cv2.resize(fbm_tile(256, 2.2, 95, kmin=4), (W, H))
        m = cv2.GaussianBlur(m, (0, 0), 4 * sc + 0.5) * np.clip(0.5 + 0.6 * texr, 0, 1)
        hdr[:] += (m[..., None] * hexlin('#FFC46B') * 0.12 + cv2.GaussianBlur(m, (0, 0), 24 * sc)[..., None] * hexlin('#FF9A3C') * 0.07) * amp
        k = sel
        lay = splat(H, W, P[k, 0], P[k, 1], (hexlin('#FFD49A')[None] * (0.50 * (0.30 + 0.70 * tt[k]))[:, None]).astype(np.float32))
        hdr[:] += (cv2.GaussianBlur(lay, (0, 0), 1.1 * sc + 0.5) * 1.5 + cv2.GaussianBlur(lay, (0, 0), 7 * sc) * 1.6 + cv2.GaussianBlur(lay, (0, 0), 30 * sc) * 1.1) * amp
    def glyphs(sel_fn):
        r_ = np.random.default_rng(5)
        nG = 40
        for i in range(nG):
            f = (i + r_.uniform(0, 0.6)) / nG
            k = min(len(P) - 2, int(f * (len(P) - 1)))
            jx, jy = r_.normal(0, 1, 2) * (1 - f) * 14 * sc
            if not sel_fn(k): continue
            x, y = P[k] + (jx, jy); dx, dy = P[k + 1] - P[k]
            size = int((36 * (1 - f) ** 1.1 + 9) * sc) + 3
            fnt = font(SERIF, size)
            im = Image.new('L', (size * 2, size * 2), 0); ImageDraw.Draw(im).text((size, size), CH[i % len(CH)], font=fnt, fill=255, anchor='mm')
            im = im.rotate(-math.degrees(math.atan2(dy, dx)) + 90 + r_.normal(0, 20), resample=Image.BILINEAR)
            mk = cv2.GaussianBlur(np.asarray(im, np.float32) / 255.0, (0, 0), 0.5 + 0.8 * f * sc)
            add_mask_hdr(hdr, mk, int(x - size), int(y - size), hexlin('#FFE2B0'), 0.60 * (1 - 0.5 * f) + 0.1)
            add_mask_hdr(hdr, cv2.GaussianBlur(mk, (0, 0), 5 * sc + 1), int(x - size), int(y - size), hexlin('#FF9A3C'), 0.22)
    ribbon(~front, 0.75)
    glyphs(lambda k: not front[k])
    # ---- 6. the kingfisher: wings thrown open to brake; its rear still unravelling into glyph sparks
    S = 400 * sc
    col, al, M, binfo = kingfisher(S, angle_deg=-38, wing='raised', ss=3 if sc < 1 else 2, wing_raise=24)
    bh, bw = al.shape
    ctr = np.array([0.45, 0.02]) @ M[:, :2].T + M[:, 2]
    ox, oy = int(B[0] - ctr[0]), int(B[1] - ctr[1])
    # bird-space u coordinate per canvas pixel (0 tail .. 1 beak)
    Ai = np.linalg.inv(M[:, :2])
    yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
    U = Ai[0, 0] * (xx - M[0, 2]) + Ai[0, 1] * (yy - M[1, 2])
    nz = cv2.resize(fbm_tile(256, 2.0, 77, kmin=6), (bw, bh))
    keep = smoothstep(0.10, 0.36, U + 0.10 * np.tanh(1.5 * nz))
    edge = np.clip(1 - np.abs(keep - 0.5) * 2, 0, 1) * (al > 0.05)
    al2 = al * keep
    col2 = col * keep[..., None]
    glow = cv2.GaussianBlur(al2, (0, 0), 16 * sc)
    add_mask_hdr(hdr, glow, ox, oy, hexlin('#7FE3FF'), 0.10)
    sh = (int(round(4 * sc)) + 1, int(round(3 * sc)) + 1)
    alp = np.pad(al2, 8)
    nb = np.roll(np.roll(alp, sh[0], 0), sh[1], 1)[8:-8, 8:-8]
    rim = cv2.GaussianBlur(np.clip(al2 - nb, 0, 1), (0, 0), 0.7 * sc + 0.3)
    colb = col2 * 0.85 + (hexlin('#E8F0FF') * 0.9)[None, None] * rim[..., None] * al2[..., None]
    paste_rgba(hdr, colb, al2, ox, oy)
    add_mask_hdr(hdr, cv2.GaussianBlur(edge, (0, 0), 1.2 * sc + 0.4), ox, oy, hexlin('#FFC46B'), 0.9)
    add_mask_hdr(hdr, cv2.GaussianBlur(edge, (0, 0), 8 * sc + 1), ox, oy, hexlin('#FF9A3C'), 0.25)
    ribbon(front, 1.0)
    glyphs(lambda k: bool(front[k]))
    # sparks shedding from the unravelling rear, drifting up (we fall faster than they do)
    tail = binfo['tail'] + (ox, oy)
    for i in range(int(90 * sc) + 30):
        p = tail + np.array([rng.normal(-10, 45), rng.normal(-70, 50)]) * sc
        L = rng.uniform(6, 26) * sc
        Pq = np.linspace(p, p + np.array([0, L]), 20); t2 = np.linspace(0, 1, 20)
        lay = splat(H, W, Pq[:, 0], Pq[:, 1], (hexlin('#FFD49A' if rng.random() < 0.7 else '#9FEFFF')[None] * ((1 - t2) * rng.uniform(0.1, 0.5))[:, None]).astype(np.float32))
        hdr += cv2.GaussianBlur(lay, (0, 0), 0.6 * sc + 0.3) * 1.5
    # ---- 7. foreground wisps rushing up past the lens
    for k, (cx, cy, rx, ry, a_) in enumerate(((0.12, 0.92, 420, 120, 0.55), (0.88, 0.80, 380, 110, 0.45), (0.55, 1.05, 520, 120, 0.40), (0.02, 0.45, 260, 160, 0.35), (0.97, 0.30, 240, 140, 0.30))):
        a, top, off = cloud_puff(W, H, cx * W, cy * H, rx * sc, ry * sc, 500 + k, sc, flat=0.1)
        lay = np.zeros((H, W, 4), np.float32)
        x0, y0 = off; h, w = a.shape
        xa, ya = max(0, x0), max(0, y0); xb, yb = min(W, x0 + w), min(H, y0 + h)
        if xa >= xb or ya >= yb: continue
        aa = a[ya - y0:yb - y0, xa - x0:xb - x0]; tt2 = top[ya - y0:yb - y0, xa - x0:xb - x0]
        cc = hexlin('#2A3266') * 0.05 * (1 - tt2[..., None]) + hexlin('#AEBBE6') * 0.13 * tt2[..., None] + hexlin('#3FC6DA') * (0.05 * cy) * (1 - tt2[..., None])
        lay[ya:yb, xa:xb, :3] = cc * aa[..., None] * a_; lay[ya:yb, xa:xb, 3] = aa * a_
        lay = cv2.GaussianBlur(lay, (0, 0), sigmaX=8 * sc + 1, sigmaY=60 * sc + 1)
        hdr[:] = hdr * (1 - np.clip(lay[..., 3:], 0, 1)) + lay[..., :3]
    return hdr, dict(bird=tuple(B), tail=tuple(tail), P=P, p0=p0, p1=p1)

def annotate_a(disp, sc, pts):
    from frames7 import co_factory
    img, dr = overlay_img(disp.shape[1], disp.shape[0])
    co = co_factory(dr, sc)
    S = lambda x, y: (x * sc, y * sc)
    bx, by = pts['bird']
    co((bx + 70 * sc, by - 95 * sc), (bx + 330 * sc, by - 175 * sc), '流星的字迹缠成翠鸟：张开翅膀减速，', extra='尾巴还在散成字')
    co(S(1450, 540), S(1560, 640), '长焦 ≈135mm（vfov≈9°）：', extra='井壁和光柱被压成一层一层')
    co(S(1560, 1040), S(1640, 905), '云底被池塘的青光染亮：目标在下面', anchor='rm')
    co(S(330, 950), S(300, 800), '前景云絮往上掠 = 我们在往下掉', anchor='lm')
    co(S(760, 30), S(640, 120), '准平视 −5°：看不到天，也看不到地', anchor='rm', extra='（高度先藏住）')
    disp = over(disp, img)
    disp = subtitle(disp, '切片化作翠鸟，扑向它提到的实体', scale=sc)
    disp = tag(disp, 'F6a · 0:27', '云中化鸟 —— 准平视 + 长焦，只给鸟和云', scale=sc)
    return disp

if __name__ == '__main__':
    sc = float(sys.argv[1]) if len(sys.argv) > 1 else 0.4
    t0 = time.time()
    hdr, pts = f6a(sc)
    disp = finish(bloom(hdr, 0.8), bg_top='#07061A', bg_bot='#0A1418', vignette=0.32, seed=7)
    save(disp, 'out/N6a_raw.png')
    dl = annotate_a(disp, sc, pts)
    save(dl, 'out/N6a_lab.png')
    if sc >= 0.99:
        Image.fromarray(to_u8(dl)).save('out/ch2_F6a_new.jpg', quality=92)
    print('done %.1fs' % (time.time() - t0))
