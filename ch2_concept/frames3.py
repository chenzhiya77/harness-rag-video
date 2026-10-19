import sys, time, math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
from core import *
from clouds import fbm_tile
from bird import kingfisher_top
from frames2 import overlay_img, paste_rgba, add_mask_hdr
from frames import bokeh
from lotus2 import lotus_bloom2

ENT = {'P': '#7FE3FF', 'L': '#8BF0C2', 'W': '#CDB0FF'}
GREY = '#8FA6AC'
LIGHT = np.array([-0.45, -0.55, 0.70]); LIGHT = LIGHT / np.linalg.norm(LIGHT)

HALF = norm(LIGHT + np.array([0.0, 0.0, 1.0]))
MOONC = hexlin('#CFDDF2')

def mixc(a, b, t): return a * (1 - t) + b * t

def leaf_sprite(R, rng, sc, raised=0.0):
    pad = int(6 * sc) + 3
    S = int(2 * R + 2 * pad) | 1
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    c = S / 2
    dx, dy = xx + 0.5 - c, yy + 0.5 - c
    ta = rng.uniform(0, np.pi); tilt = rng.uniform(0.0, 0.06) + 0.12 * raised * rng.uniform(0.3, 1)
    ca, sa = math.cos(ta), math.sin(ta)
    u = dx * ca + dy * sa; v = (-dx * sa + dy * ca) / (1 - tilt)
    r = np.hypot(u, v); th = np.arctan2(dy, dx)
    ph = rng.uniform(0, 6.283, 6)
    wv = 0.018 + 0.03 * raised
    edge = R * (1 + wv * np.sin(5 * th + ph[0]) + 0.6 * wv * np.sin(9 * th + ph[1]) + 0.4 * wv * np.sin(17 * th + ph[2]) + 0.25 * wv * np.sin(31 * th + ph[3]))
    alpha = np.clip((edge - r) / 1.1 + 0.5, 0, 1)
    rn = np.clip(r / edge, 0, 1.2)
    nv = int(rng.integers(19, 24)); vph = rng.uniform(0, 6.283); curl = rng.uniform(-0.25, 0.25)
    thv = th - curl * rn ** 2
    k = (thv - vph) * nv / (2 * np.pi); da = np.abs(k - np.round(k)) * (2 * np.pi / nv)
    dperp = da * r
    vw = (0.55 * sc + 0.3) * (1.25 - 0.7 * rn)
    v1 = smoothstep(vw + 0.6, vw - 0.4, dperp) * smoothstep(0.05, 0.09, rn)
    k2 = (thv - vph) * nv / np.pi + 0.5
    da2 = np.abs(k2 - np.round(k2)) * (np.pi / nv); d2 = da2 * r
    v2 = smoothstep(vw * 0.7 + 0.5, vw * 0.7 - 0.4, d2) * smoothstep(0.58, 0.72, rn) * 0.7
    veins = np.maximum(v1, v2) * smoothstep(1.0, 0.93, rn)
    navel = smoothstep(0.075, 0.04, rn)
    cup = rng.uniform(0.12, 0.45) + 0.55 * raised; lip = rng.uniform(0.0, 0.3) + 0.45 * raised
    dh = 2 * cup * rn + 8 * lip * rn ** 7 + raised * 2.0 * rn ** 6 * np.sin(7 * th + ph[4])
    nx = -dh * 0.9 * np.cos(th); ny = -dh * 0.9 * np.sin(th); nz = np.ones_like(nx)
    nn = np.sqrt(nx ** 2 + ny ** 2 + nz ** 2)
    lam = np.clip((nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2]) / nn, 0, 1)
    ndh = np.clip((nx * HALF[0] + ny * HALF[1] + nz * HALF[2]) / nn, 0, 1)
    tex = cv2.resize(fbm_tile(128, 2.6, int(rng.integers(0, 9999)), kmin=3), (S, S))
    return dict(S=S, alpha=alpha, veins=veins, navel=navel, rn=rn, th=th, lam=lam, ndh=ndh, tex=tex, r=r, R=R)

def leaf_color(sp, rng, lit, old=False, raised=0.0):
    rn = sp['rn']; lam = sp['lam']; ndh = sp['ndh']
    base = mixc(hexlin('#244A3B'), hexlin('#173630'), rng.uniform(0, 1))
    if rng.random() < 0.25: base = mixc(base, hexlin('#3B5631'), rng.uniform(0.2, 0.5))
    if rng.random() < 0.2: base = mixc(base, hexlin('#1C3E44'), rng.uniform(0.2, 0.5))
    alb = base[None, None] * np.ones_like(rn)[..., None]
    wb = (0.35 * np.clip(1 - rn, 0, 1) ** 1.5)[..., None]
    alb = alb * (1 - wb) + hexlin('#466E77') * wb
    alb = alb * (0.88 + 0.12 * np.tanh(sp['tex']))[..., None]
    v = sp['veins'][..., None]
    alb = alb * (1 - 0.45 * v) + hexlin('#5F917C') * (0.45 * v)
    nv = sp['navel'][..., None]
    alb = alb * (1 - nv) + hexlin('#9DB596') * nv
    alb = alb * (1 - 0.3 * smoothstep(0.93, 1.0, rn))[..., None]
    if old:
        br = smoothstep(0.80, 0.99, rn + 0.06 * np.tanh(sp['tex']))
        alb = alb * (1 - br[..., None]) + hexlin('#4F4224') * (br * 0.9)[..., None]
    col = alb * MOONC * (0.08 + 0.80 * lam[..., None]) * (0.62 * lit)
    sheen = ndh ** 30 * 0.30 + ndh ** 5 * 0.035
    col += MOONC * (sheen * lit * (0.55 + 0.45 * (1 - rn)) * 0.06)[..., None]
    if raised > 0:
        rim = smoothstep(0.90, 0.985, rn) * np.clip(-(np.cos(sp['th']) * LIGHT[0] + np.sin(sp['th']) * LIGHT[1]), 0, 1)
        col += MOONC * (rim * 0.025 * lit)[..., None]
    return col.astype(np.float32)

def dew(col, sp, rng, sc, lit, n):
    """water beads on a leaf sprite (in place)."""
    S = sp['S']; R = sp['R']; c = S / 2
    for _ in range(n):
        a = rng.uniform(0, 2 * np.pi); rr = R * rng.uniform(0, 0.62) ** 0.8
        bx, by = c + rr * math.cos(a), c + rr * math.sin(a)
        br = (rng.uniform(0.8, 3.2) if rng.random() < 0.85 else rng.uniform(3.5, 6.0)) * sc + 0.35
        w = int(br * 2 + 4)
        x0, y0 = int(bx - w), int(by - w); x1, y1 = int(bx + w + 1), int(by + w + 1)
        if x0 < 0 or y0 < 0 or x1 > S or y1 > S: continue
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        d = np.hypot(xx + 0.5 - bx, yy + 0.5 - by)
        disk = np.clip((br - d) / 0.8 + 0.5, 0, 1)
        dsh = np.hypot(xx + 0.5 - bx - 0.45 * br, yy + 0.5 - by - 0.55 * br)
        shadow = np.clip((br - dsh) / 0.8 + 0.5, 0, 1) * (1 - disk)
        rim = smoothstep(0.45 * br, br, d) * disk
        sub = col[y0:y1, x0:x1]
        sub *= (1 - 0.35 * shadow - 0.45 * rim)[..., None]
        sub += sub * (0.6 * disk * (1 - rim))[..., None]
        hs = max(0.35, 0.2 * br)
        g = np.exp(-((xx + 0.5 - bx + 0.36 * br) ** 2 + (yy + 0.5 - by + 0.42 * br) ** 2) / (2 * hs * hs))
        sub += MOONC * (g * 0.9 * lit)[..., None]
        g2 = np.exp(-((xx + 0.5 - bx - 0.3 * br) ** 2 + (yy + 0.5 - by - 0.36 * br) ** 2) / (2 * (0.35 * br) ** 2)) * disk
        sub += hexlin('#9FE8C8') * (g2 * 0.05 * lit)[..., None]

def layout(W, H, sc, keys, rng, dens, n_try=16000):
    xs = [k['x'] for k in keys]; ys = [k['y'] for k in keys]; Rs_ = [k['R'] for k in keys]
    fl = [2] * len(keys)   # 2 key, 1 raised, 0 floating
    leaves = [dict(k) for k in keys]
    for _ in range(n_try):
        x, y = rng.uniform(-90 * sc, W + 90 * sc), rng.uniform(-90 * sc, H + 90 * sc)
        if rng.random() > dens(x, y): continue
        u = rng.random()
        R = (rng.uniform(16, 36) if u < 0.16 else (rng.uniform(40, 95) if u < 0.87 else rng.uniform(95, 150))) * sc
        z = rng.uniform(0, 1); raised = 1 if (z > 0.80 and R > 45 * sc) else 0
        X = np.array(xs); Y = np.array(ys); RR = np.array(Rs_); F = np.array(fl)
        d = np.hypot(X - x, Y - y)
        lim = np.where(F == 2, R + RR + 16 * sc, np.where((F == 1) | (raised == 1), (R + RR) * 0.70, (R + RR) * 0.93))
        if np.any(d < lim): continue
        xs.append(x); ys.append(y); Rs_.append(R); fl.append(raised)
        leaves.append(dict(x=x, y=y, R=R, z=z if not raised else 0.8 + 0.2 * z, raised=raised))
    return leaves

def lotus_bloom(R, sc, rng, open_frac=1.0, ss=2):
    """top view pink lotus with golden pod. returns col(premult), alpha, emissive"""
    S = int(2.3 * R * ss) | 1
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    c = S / 2; X = (xx + 0.5 - c) / (R * ss); Y = (yy + 0.5 - c) / (R * ss)
    rr = np.hypot(X, Y); th = np.arctan2(Y, X)
    col = np.zeros((S, S, 3), np.float32); al = np.zeros((S, S), np.float32)
    def petal_layer(n, rot, s0, Lp, Wp, tipc, basec, light=1.0, jit=0.06):
        nonlocal col, al
        for k in range(n):
            phi = rot + k * 2 * np.pi / n + rng.uniform(-jit, jit)
            ca, sa = math.cos(phi), math.sin(phi)
            s = X * ca + Y * sa; t = -X * sa + Y * ca
            q = (s - s0) / Lp
            w = Wp * np.clip(np.sin(np.pi * np.clip(q, 0, 1) ** 0.75), 0, 1) ** 0.9 * (1 - 0.25 * q)
            m = smoothstep(0.012, -0.012, np.abs(t) - w) * (q > 0) * (q < 1)
            m = m * smoothstep(1.0, 0.96, q)
            g = np.clip(q, 0, 1)
            pc = basec * (1 - g[..., None] ** 1.3) + tipc * g[..., None] ** 1.3
            veins = 0.5 + 0.5 * np.cos(t / np.maximum(w, 1e-3) * np.pi * 4.5)
            pc = pc * (0.92 + 0.08 * veins[..., None])
            edge = smoothstep(0.75, 1.0, np.abs(t) / np.maximum(w, 1e-3))
            pc = pc * (1 - 0.18 * edge[..., None])
            sh = 0.75 + 0.25 * (ca * -LIGHT[0] * -1 + sa * -LIGHT[1] * -1) * 0 + 0.25 * (1 - g)
            pc = pc * sh[..., None] * light
            # soft shadow onto layers below
            col = col * (1 - 0.25 * cv2.GaussianBlur(m, (0, 0), 3 * ss)[..., None]) 
            col = col * (1 - m[..., None]) + pc * m[..., None]; al = al + m * (1 - al)
    pink_t, pink_m, cream = hexlin('#E9709B'), hexlin('#F7A8C4'), hexlin('#FFF0F4')
    f = open_frac
    petal_layer(8, rng.uniform(0, 1), 0.20 * f, 0.80 * (0.5 + 0.5 * f), 0.24, pink_t, cream * 0.8 + pink_m * 0.2, 0.85)
    petal_layer(8, rng.uniform(0, 1) + np.pi / 8, 0.15 * f, 0.66 * (0.5 + 0.5 * f), 0.22, pink_t * 0.8 + pink_m * 0.2, cream, 0.95)
    petal_layer(6, rng.uniform(0, 1), 0.12 * f, 0.40 * (0.6 + 0.4 * f), 0.20, pink_m, cream, 1.05)
    emis = np.zeros((S, S, 3), np.float32)
    if f > 0.6:
        # stamens
        st = np.zeros((S, S), np.float32)
        for k in range(70):
            a = k * 2 * np.pi / 70 + rng.uniform(-0.03, 0.03)
            r0, r1 = 0.19, 0.30 + rng.uniform(-0.02, 0.03)
            p0 = (c + math.cos(a) * r0 * R * ss, c + math.sin(a) * r0 * R * ss); p1 = (c + math.cos(a) * r1 * R * ss, c + math.sin(a) * r1 * R * ss)
            cv2.line(st, (int(p0[0] * 4), int(p0[1] * 4)), (int(p1[0] * 4), int(p1[1] * 4)), 1.0, max(1, int(0.8 * ss)), cv2.LINE_AA, 2)
            cv2.circle(st, (int(p1[0] * 4), int(p1[1] * 4)), int(2.2 * ss * 4 * sc + 4), 1.0, -1, cv2.LINE_AA, 2)
        stc = hexlin('#FFD27A') * 0.9
        col = col * (1 - st[..., None]) + stc * st[..., None]; al = np.maximum(al, st)
        emis += stc * st[..., None] * 0.25
        # golden pod
        pm = smoothstep(0.205, 0.19, rr)
        pc = hexlin('#FFC46B') * (1 - smoothstep(0.1, 0.2, rr))[..., None] + hexlin('#E39A3A') * smoothstep(0.1, 0.2, rr)[..., None]
        seeds = np.zeros((S, S), np.float32)
        pts = [(0, 0)] + [(0.085 * math.cos(a), 0.085 * math.sin(a)) for a in np.linspace(0, 2 * np.pi, 7, endpoint=False)] + \
              [(0.155 * math.cos(a + 0.2), 0.155 * math.sin(a + 0.2)) for a in np.linspace(0, 2 * np.pi, 11, endpoint=False)]
        for (px_, py_) in pts:
            d = np.hypot(X - px_, Y - py_)
            seeds = np.maximum(seeds, smoothstep(0.03, 0.022, d))
        pc = pc * (1 - 0.45 * seeds[..., None]) + hexlin('#FFE7A8') * (smoothstep(0.016, 0.008, np.min([np.hypot(X - a, Y - b) for a, b in pts], axis=0)) * 0.8)[..., None]
        col = col * (1 - pm[..., None]) + pc * pm[..., None]; al = np.maximum(al, pm)
        emis += hexlin('#FFC46B') * (pm * 0.9)[..., None]
    else:
        core = smoothstep(0.16, 0.05, rr)
        emis += hexlin('#FFD9A0') * (core * 0.6)[..., None]
    emis += hexlin('#FF9CC2') * (al * 0.10)[..., None]
    col = cv2.resize(col * al[..., None], (S // ss, S // ss), interpolation=cv2.INTER_AREA)
    emis = cv2.resize(emis, (S // ss, S // ss), interpolation=cv2.INTER_AREA)
    al = cv2.resize(al, (S // ss, S // ss), interpolation=cv2.INTER_AREA)
    return col, al, emis

def add_premult(hdr, col, al, cx, cy, emis=None, emis_amp=1.0):
    h, w = al.shape
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    paste_rgba(hdr, col, al, x0, y0)
    if emis is not None:
        H, W = hdr.shape[:2]
        xa, ya = max(0, x0), max(0, y0); xb, yb = min(W, x0 + w), min(H, y0 + h)
        hdr[ya:yb, xa:xb] += emis[ya - y0:yb - y0, xa - x0:xb - x0] * emis_amp

def ent_col(L):
    c = hexlin(ENT[L['ent']])
    if L.get('pruned'): c = mixc(c, hexlin(GREY), 0.65) * 0.8
    return c

def f7(sc, G=None):
    W, H = int(1920 * sc), int(1080 * sc)
    rng = np.random.default_rng(77)
    C0 = np.array([880.0, 575.0]) * sc
    def at(base, R0, R1, ang, ov=6):
        d = (R0 + R1 - ov * sc); return base + d * np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))])
    R0 = 120 * sc
    keys = [dict(name='玄奘', ent='P', x=C0[0], y=C0[1], R=R0, z=0.70, key=True, I=1.0, hop=0)]
    def addk(name, ent, parent, R, ang, I, hop, z=0.4, front=1.0, rel='', pruned=False):
        p = keys[parent]; c = at(np.array([p['x'], p['y']]), p['R'], R, ang)
        keys.append(dict(name=name, ent=ent, x=c[0], y=c[1], R=R, z=z, key=True, I=I, hop=hop, parent=parent, ang=ang, front=front, rel=rel, pruned=pruned))
    addk('莫贺延碛', 'L', 0, 100 * sc, 30, 1.0, 1, z=0.55, rel='独涉')
    addk('玉门关', 'L', 0, 88 * sc, 178, 0.9, 1, z=0.45, rel='出关')
    addk('长安', 'L', 0, 80 * sc, 236, 0.30, 1, z=0.35, front=0.34, rel='出发', pruned=True)
    addk('唐太宗', 'P', 0, 74 * sc, 118, 0.30, 1, z=0.3, front=0.34, rel='召见', pruned=True)
    addk('伊吾', 'L', 1, 80 * sc, -6, 0.34, 2, z=0.35, front=0.58, rel='通往')
    addk('瓜州', 'L', 2, 76 * sc, 204, 0.30, 2, z=0.3, front=0.52, rel='位于')
    # ---- density: open-water channels + clearing around the hit leaf
    dn = cv2.resize(fbm_tile(256, 3.0, 21, kmin=2), (W, H))
    def dens(x, y):
        xi, yi = int(np.clip(x, 0, W - 1)), int(np.clip(y, 0, H - 1))
        v = smoothstep(-0.25, 0.40, dn[yi, xi])
        dc = math.hypot(x - C0[0], y - C0[1])
        v *= 0.35 + 0.65 * smoothstep(250 * sc, 420 * sc, dc)
        return 0.05 + 0.95 * v
    leaves = layout(W, H, sc, keys, rng, dens)
    print('leaves', len(leaves))
    # ---- water
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dpool = np.hypot((xx - C0[0] + 70 * sc), (yy - C0[1] + 50 * sc) / 0.9)
    spot = np.exp(-(dpool / (560 * sc)) ** 2)
    lit = 0.22 + 0.78 * spot
    nl = cv2.resize(fbm_tile(256, 2.8, 7, kmin=2), (W, H))
    nf = cv2.resize(fbm_tile(512, 1.4, 8, kmin=20), (W, H))
    nr = cv2.resize(fbm_tile(256, 2.2, 9, kmin=3), (W, int(H * 0.5) + 1))[:H] if False else cv2.resize(fbm_tile(256, 2.2, 9, kmin=3), (W, H))
    hdr = (hexlin('#031110') * 0.55 + hexlin('#0B2630') * (0.25 + 0.2 * np.tanh(nl))[..., None]) * (0.25 + 0.95 * lit)[..., None]
    hdr = hdr.astype(np.float32)
    hdr += MOONC * (0.010 * spot * smoothstep(0.2, 1.6, nr))[..., None]           # broken reflection of the lit cloud base
    glint = smoothstep(2.0, 2.9, nf) * spot ** 1.5
    hdr += MOONC * (glint * 0.25)[..., None]                                       # wind glints in the moon pool
    # landing ripples around the hit leaf
    dd = np.hypot(xx - C0[0], yy - C0[1])
    ang_l = ((xx - C0[0]) * LIGHT[0] + (yy - C0[1]) * LIGHT[1]) / np.maximum(dd, 1)
    for rr_, a_ in ((R0 / sc + 14, 1.0), (178, 0.85), (236, 0.6), (305, 0.4), (392, 0.22), (490, 0.1)):
        ring = np.exp(-((dd - rr_ * sc) / (2.0 * sc + 0.6)) ** 2)
        ringd = np.exp(-((dd - rr_ * sc - 5 * sc) / (3.0 * sc + 0.6)) ** 2)
        side = 0.45 + 0.55 * np.clip(-ang_l, 0, 1)
        hdr += MOONC * (ring * a_ * 0.06 * side * lit)[..., None]
        hdr *= (1 - 0.30 * ringd * a_)[..., None]
    # ---- the sweep: a ring of light moving outward; what it passed has gone dark again
    Rs = 760 * sc
    band = np.exp(-((dd - Rs) / (16 * sc + 1)) ** 2)
    trail = np.where(dd < Rs, np.exp(-(Rs - dd) / (90 * sc)), 0.0) * 0.22
    sweep = (band + trail).astype(np.float32)
    hdr += hexlin('#A8F0FF') * (np.exp(-((dd - Rs) / (3.0 * sc + 0.8)) ** 2) * 0.05 + band * 0.006)[..., None]
    # ---- leaves (height order) with shadows
    order = sorted(range(len(leaves)), key=lambda i: leaves[i]['z'])
    emis_all = np.zeros_like(hdr)
    sparks = []
    cover = np.zeros((H, W), np.float32)
    for i in order:
        L = leaves[i]
        isk = L.get('key', False)
        raised = 1.0 if L.get('raised') else 0.0
        sp = leaf_sprite(L['R'], rng, sc, raised=raised)
        S = sp['S']; x0, y0 = int(round(L['x'] - S / 2)), int(round(L['y'] - S / 2))
        xa, ya = max(0, x0), max(0, y0); xb, yb = min(W, x0 + S), min(H, y0 + S)
        if xa >= xb or ya >= yb: continue
        z = L['z']; off = (6 + 30 * z + 30 * raised) * sc
        sh = cv2.GaussianBlur(sp['alpha'], (0, 0), (2 + 6 * z + 6 * raised) * sc + 0.5)
        sx0, sy0 = int(x0 + off * 0.62), int(y0 + off * 0.78)
        sxa, sya = max(0, sx0), max(0, sy0); sxb, syb = min(W, sx0 + S), min(H, sy0 + S)
        if sxa < sxb and sya < syb:
            hdr[sya:syb, sxa:sxb] *= (1 - 0.75 * sh[sya - sy0:syb - sy0, sxa - sx0:sxb - sx0])[..., None]
            emis_all[sya:syb, sxa:sxb] *= (1 - 0.6 * sh[sya - sy0:syb - sy0, sxa - sx0:sxb - sx0])[..., None]
        lp = float(lit[int(np.clip(L['y'], 0, H - 1)), int(np.clip(L['x'], 0, W - 1))])
        old = (not isk) and rng.random() < 0.09
        col = leaf_color(sp, rng, lp, old=old, raised=raised)
        nb = int(rng.poisson(2.5 + 6 * raised + 3 * (L['R'] / (100 * sc)))) if (isk or rng.random() < 0.6) else 0
        dew(col, sp, rng, sc, lp, nb)
        a = sp['alpha'][ya - y0:yb - y0, xa - x0:xb - x0, None]
        hdr[ya:yb, xa:xb] = hdr[ya:yb, xa:xb] * (1 - a) + col[ya - y0:yb - y0, xa - x0:xb - x0] * a
        emis_all[ya:yb, xa:xb] *= (1 - a)
        cover[ya:yb, xa:xb] = np.maximum(cover[ya:yb, xa:xb], a[..., 0])
        vm = sp['veins'] * sp['alpha']
        em = np.zeros((S, S, 3), np.float32)
        yy2, xx2 = np.mgrid[0:S, 0:S].astype(np.float32)
        if isk:
            I = L['I']; ec = ent_col(L)
            if L.get('parent') is None:
                rr2 = np.clip(sp['rn'], 0, 1)
                pulse = (0.5 + 0.5 * np.cos(2 * np.pi * (rr2 * 2.6 - 0.15))) ** 6
                flow = (0.55 + 0.45 * (1 - rr2)) * (1 + 1.3 * pulse)
                em += (vm * flow * I * 1.25)[..., None] * ec
                em += (sp['navel'] * sp['alpha'] * 2.5)[..., None] * ec
                em += (sp['alpha'] * (1 - rr2) ** 2 * 0.05)[..., None] * ec
            else:
                p = keys[L['parent']]
                dx_, dy_ = L['x'] - p['x'], L['y'] - p['y']; dn_ = math.hypot(dx_, dy_)
                cp = (p['x'] + dx_ / dn_ * p['R'], p['y'] + dy_ / dn_ * p['R'])
                de = np.hypot(xx2 + x0 - cp[0], yy2 + y0 - cp[1])
                F = L['front'] * 2 * L['R']
                reach = smoothstep(F, F - 45 * sc, de)
                pulse = (0.5 + 0.5 * np.cos(2 * np.pi * (de / (0.55 * L['R']) - 0.35))) ** 6
                flow = reach * (0.45 + 0.55 * np.exp(-de / (1.3 * L['R']))) * (1 + 1.2 * pulse * (1 - L.get('pruned', False)))
                em += (vm * flow * I * 1.3)[..., None] * ec
                nav_on = smoothstep(F - 10 * sc, F - 60 * sc, math.hypot(L['x'] - cp[0], L['y'] - cp[1]))
                em += (sp['navel'] * sp['alpha'] * 2.2 * I * nav_on)[..., None] * ec
                em += (sp['alpha'] * reach * 0.03 * I)[..., None] * ec
                if L.get('pruned'):
                    em += ((vm * 0.06 + sp['navel'] * sp['alpha'] * 0.3) * sp['alpha'])[..., None] * hexlin(GREY)
                    em += (smoothstep(0.90, 0.99, sp['rn']) * sp['alpha'] * 0.10)[..., None] * hexlin(GREY)
                sparks.append((cp, I, ec, L))
            # faint entity-colored rim on lit key leaves
            em += (smoothstep(0.90, 0.99, sp['rn']) * sp['alpha'] * 0.10 * L['I'])[..., None] * ec
        else:
            sw = sweep[ya:yb, xa:xb]
            swp = np.zeros((S, S), np.float32); swp[ya - y0:yb - y0, xa - x0:xb - x0] = sw
            em += ((vm * 0.13 + sp['alpha'] * 0.008 + sp['navel'] * sp['alpha'] * 0.3) * swp)[..., None] * hexlin('#A8F0FF')
        emis_all[ya:yb, xa:xb] += em[ya - y0:yb - y0, xa - x0:xb - x0] * a[..., 0:1] ** 0
    hdr += emis_all
    for (cp, I, ec, L) in sparks:
        amp = 0.9 * I if not L.get('pruned') else 0.12
        add_star_sprite(hdr, cp[0], cp[1], ec, amp=amp, core=1.3 * sc + 0.4, halo=12 * sc, spikes=0.3 * I, spike_len=46 * sc * (0.5 + I), angle=math.radians(45))
        add_gauss(hdr, cp[0], cp[1], 26 * sc, ec, 0.10 * I)
    # ---- the lotus opens beside the hit leaf (golden pod = the merged entity from ch.1)
    fb = C0 + np.array([118.0, -142.0]) * sc
    colb, alb, emb = lotus_bloom2(96 * sc, sc, rng, open_frac=1.0, pod_glow=0.55)
    shb = cv2.GaussianBlur(alb, (0, 0), 9 * sc + 1)
    hb, wb_ = alb.shape
    o = 40 * sc
    sx0, sy0 = int(fb[0] - wb_ / 2 + o * 0.62), int(fb[1] - hb / 2 + o * 0.78)
    sxa, sya, sxb, syb = max(0, sx0), max(0, sy0), min(W, sx0 + wb_), min(H, sy0 + hb)
    hdr[sya:syb, sxa:sxb] *= (1 - 0.65 * shb[sya - sy0:syb - sy0, sxa - sx0:sxb - sx0])[..., None]
    add_premult(hdr, colb * 0.42, alb, fb[0], fb[1], emis=emb, emis_amp=1.0)
    add_gauss(hdr, fb[0], fb[1], 70 * sc, hexlin('#FFB3CF'), 0.035)
    add_gauss(hdr, fb[0], fb[1], 20 * sc, hexlin('#FFD27A'), 0.07)
    # half-open bud on 莫贺延碛 (it lights up too)
    K1 = keys[1]; u1 = np.array([K1['x'] - C0[0], K1['y'] - C0[1]]); u1 /= np.linalg.norm(u1)
    bud = np.array([K1['x'], K1['y']]) + u1 * 0.52 * K1['R'] + np.array([0, 8 * sc])
    colu, alu, emu = lotus_bloom2(46 * sc, sc, rng, open_frac=0.42)
    shu = cv2.GaussianBlur(alu, (0, 0), 5 * sc + 1); hu, wu = alu.shape
    sx0, sy0 = int(bud[0] - wu / 2 + 22 * sc * 0.62), int(bud[1] - hu / 2 + 22 * sc * 0.78)
    sxa, sya, sxb, syb = max(0, sx0), max(0, sy0), min(W, sx0 + wu), min(H, sy0 + hu)
    hdr[sya:syb, sxa:sxb] *= (1 - 0.6 * shu[sya - sy0:syb - sy0, sxa - sx0:sxb - sx0])[..., None]
    add_premult(hdr, colu * 0.42, alu, bud[0], bud[1], emis=emu, emis_amp=0.8)
    add_gauss(hdr, bud[0], bud[1], 30 * sc, hexlin('#FFB3CF'), 0.03)
    # ---- the kingfisher has just landed on 玄奘 (top view, wings still half open)
    bc = C0 + np.array([-22.0, 22.0]) * sc
    ang = math.degrees(math.atan2(fb[1] - bc[1], fb[0] - bc[0]))
    colk, alk, Mk, infk = kingfisher_top(205 * sc, ang, spread=0.62, glow=0.8)
    hk, wk = alk.shape
    bx0, by0 = int(round(bc[0] - infk['center'][0])), int(round(bc[1] - infk['center'][1]))
    shk = cv2.GaussianBlur(alk, (0, 0), 5 * sc + 1)
    o = 22 * sc
    sx0, sy0 = int(bx0 + o * 0.62), int(by0 + o * 0.78)
    sxa, sya, sxb, syb = max(0, sx0), max(0, sy0), min(W, sx0 + wk), min(H, sy0 + hk)
    hdr[sya:syb, sxa:sxb] *= (1 - 0.85 * shk[sya - sy0:syb - sy0, sxa - sx0:sxb - sx0])[..., None]
    halo = cv2.GaussianBlur(alk, (0, 0), 6 * sc + 1) - alk * 0.9
    add_mask_hdr(hdr, np.clip(halo, 0, 1), bx0, by0, hexlin('#FFC46B'), 0.07)
    paste_rgba(hdr, colk * 0.62, alk, bx0, by0)
    # landing splash: droplets frozen mid-air (slow motion)
    for j in range(46):
        a = rng.uniform(0, 2 * np.pi); r0 = rng.uniform(70, 175) * sc
        px_, py_ = bc[0] + r0 * math.cos(a), bc[1] + r0 * math.sin(a)
        br = (rng.uniform(0.8, 2.6) if rng.random() < 0.85 else rng.uniform(2.8, 4.2)) * sc + 0.4
        ln = rng.uniform(4, 16) * sc
        amp = 0.22 * (br / (2 * sc + 0.4)) * rng.uniform(0.5, 1.0)
        for t in np.linspace(0, 1, 6):
            add_gauss(hdr, px_ - ln * t * math.cos(a), py_ - ln * t * math.sin(a), br * (1 - 0.5 * t), MOONC, amp * (1 - t) ** 1.5)
        add_gauss(hdr, px_ - br * 0.3, py_ - br * 0.35, max(0.4, br * 0.35), MOONC, amp * 1.6)
    # a few amber motes (the chunk's text) settling into the leaf
    for j in range(16):
        a = rng.uniform(0, 2 * np.pi); r0 = rng.uniform(20, 120) * sc
        add_gauss(hdr, bc[0] + r0 * math.cos(a), bc[1] + r0 * math.sin(a) * 0.8, rng.uniform(1.0, 2.2) * sc + 0.3, hexlin('#FFC46B'), rng.uniform(0.2, 0.6))
    # ---- fireflies + near bokeh
    for j in range(16):
        x_, y_ = rng.uniform(0, W), rng.uniform(0, H)
        if math.hypot(x_ - C0[0], y_ - C0[1]) < 330 * sc: continue
        add_gauss(hdr, x_, y_, 1.2 * sc + 0.3, hexlin('#E9FFB8'), 1.4)
        add_gauss(hdr, x_, y_, 9 * sc, hexlin('#C8FF8A'), 0.05)
    for (bx_, by_, br_, a_) in ((150, 120, 52, 0.020), (1800, 960, 70, 0.016), (1660, 120, 36, 0.020), (300, 1010, 44, 0.018)):
        bokeh(hdr, bx_ * sc, by_ * sc, br_ * sc, hexlin('#D8FFB0'), amp=a_, rim=0.45)
    # ---- low mist veil (moonlit), heavier toward the corners
    mist = cv2.resize(fbm_tile(256, 3.0, 31, kmin=2), (W, H))
    edge_w = smoothstep(380 * sc, 900 * sc, dd)
    m = smoothstep(0.0, 1.4, mist) * edge_w
    hdr = hdr * (1 - 0.35 * m)[..., None] + MOONC * (0.012 * m)[..., None]
    np.save('/tmp/f7_hdr.npy', hdr); np.save('/tmp/f7_cover.npy', cover)
    return hdr, dict(keys=keys, C0=C0, leaves=leaves, Rs=Rs, cover=cover, lit=lit, fb=fb, bud=bud, bc=bc, sparks=[(s_[0], s_[3]['name']) for s_ in sparks])



def rgb_of(h, k=1.0): return tuple(int(min(255, v * 255 * k)) for v in hexs(h))

def pill(dr, x, y, text, rgb, a=1.0, fs=24, sc=1.0, weight=None, fill=(4, 13, 15), fill_a=165):
    f = font(weight or SANS_M, fs * sc)
    tw = dr.textlength(text, font=f)
    h = fs * sc * 1.55; px = fs * sc * 0.62
    box = (x - tw / 2 - px, y - h / 2, x + tw / 2 + px, y + h / 2)
    dr.rounded_rectangle(box, radius=h / 2, fill=fill + (int(fill_a * a),), outline=rgb + (int(215 * a),), width=max(1, int(1.6 * sc)))
    dr.text((x, y), text, font=f, fill=rgb + (int(245 * a),), anchor='mm')
    return box

def leader(dr, box, L, rgb, a, sc):
    """thin line from the pill to the rim of its leaf"""
    bx, by = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    dx, dy = bx - L['x'], by - L['y']; dn = math.hypot(dx, dy)
    ex, ey = L['x'] + dx / dn * (L['R'] * 0.92), L['y'] + dy / dn * (L['R'] * 0.92)
    # clip start to box edge
    hw, hh = (box[2] - box[0]) / 2, (box[3] - box[1]) / 2
    t = min(hw / max(abs(dx), 1e-3), hh / max(abs(dy), 1e-3))
    sx, sy = bx - dx * t * 1.0, by - dy * t * 1.0
    if math.hypot(sx - ex, sy - ey) > 6 * sc and math.hypot(bx - L['x'], by - L['y']) > L['R']:
        dr.line([(sx, sy), (ex, ey)], fill=rgb + (int(150 * a),), width=max(1, int(1.3 * sc)))
    r = 3.2 * sc
    dr.ellipse((ex - r, ey - r, ex + r, ey + r), fill=rgb + (int(220 * a),))

def flip_label(img, x, y, new, old, rgb, sc, fs=34):
    dr = ImageDraw.Draw(img)
    box = pill(dr, x, y, new, rgb, 1.0, fs, sc, weight=SANS_B, fill_a=185)
    w, h = int(box[2] - box[0] + 8), int(box[3] - box[1] + 8)
    g = Image.new('RGBA', (w, h), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
    gr = (150, 186, 196)
    ff = font(SANS_B, fs * sc)
    gd.rounded_rectangle((4, 4, w - 4, h - 4), radius=(h - 8) / 2, fill=(4, 13, 15, 120), outline=gr + (150,), width=max(1, int(1.4 * sc)))
    gd.text((w / 2, h / 2), old, font=ff, fill=gr + (190,), anchor='mm')
    sq = max(2, int(h * 0.50))
    g = g.resize((int(w * 0.94), sq), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.6 * sc))
    a = np.asarray(g).astype(np.float32); a[..., 3] *= 0.85; g = Image.fromarray(a.astype(np.uint8))
    gx, gy = int(x - g.size[0] / 2), int(box[1] - sq - 3 * sc)
    img.alpha_composite(g, (gx, gy))
    # hinge + rotation arrow
    ax, ay = box[2] + 14 * sc, (gy + box[1]) / 2 + 6 * sc
    rr = 15 * sc
    dr.arc((ax - rr, ay - rr, ax + rr, ay + rr), start=-80, end=95, fill=rgb + (190,), width=max(1, int(1.8 * sc)))
    hx, hy = ax + rr * math.cos(math.radians(95)), ay + rr * math.sin(math.radians(95))
    dr.polygon([(hx - 6 * sc, hy - 2 * sc), (hx + 4 * sc, hy - 5 * sc), (hx + 1 * sc, hy + 6 * sc)], fill=rgb + (200,))
    return box

def f7_overlay(disp, info, sc):
    H, W = disp.shape[:2]
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
    keys = info['keys']
    place = {'莫贺延碛': (30, 150), '玉门关': (0, 136), '瓜州': (-30, -128), '伊吾': (40, 128), '长安': (-40, -124), '唐太宗': (-10, 122)}
    for L in keys[1:]:
        dx, dy = place[L['name']]
        x, y = L['x'] + dx * sc, L['y'] + dy * sc
        if L.get('pruned'):
            rgb, a, fs = (150, 168, 174), 0.55, 21
        elif L['hop'] == 2:
            rgb, a, fs = rgb_of(ENT[L['ent']]), 0.62, 21
        else:
            rgb, a, fs = rgb_of(ENT[L['ent']]), 1.0, 25
        box = pill(dr, x, y, L['name'], rgb, a, fs, sc)
        leader(dr, box, L, rgb, a, sc)
    # 玄奘: label flips from the alias
    fb = info['fb']
    box = flip_label(img, fb[0] + 190 * sc, fb[1] + 16 * sc, '玄奘', '唐僧', rgb_of(ENT['P']), sc)
    dr = ImageDraw.Draw(img)
    dr.line([(box[0], (box[1] + box[3]) / 2), (fb[0] + 40 * sc, fb[1] + 6 * sc)], fill=rgb_of(ENT['P']) + (130,), width=max(1, int(1.3 * sc)))
    # relation words at the touching points
    side = {'莫贺延碛': 1, '玉门关': 1, '长安': -1, '唐太宗': 1, '伊吾': -1, '瓜州': -1}
    fr = font(SANS_R, 18 * sc)
    for L in keys[1:]:
        p = keys[L['parent']]
        dx, dy = L['x'] - p['x'], L['y'] - p['y']; dn = math.hypot(dx, dy)
        cx, cy = p['x'] + dx / dn * p['R'], p['y'] + dy / dn * p['R']
        nx, ny = -dy / dn, dx / dn
        s_ = side[L['name']]
        tx, ty = cx + nx * 30 * sc * s_, cy + ny * 30 * sc * s_
        if L.get('pruned'): rgb, a = (150, 168, 174), 0.45
        elif L['hop'] == 2: rgb, a = rgb_of(ENT[L['ent']]), 0.55
        else: rgb, a = rgb_of(ENT[L['ent']]), 0.9
        tw = dr.textlength(L['rel'], font=fr)
        dr.rounded_rectangle((tx - tw / 2 - 6 * sc, ty - 13 * sc, tx + tw / 2 + 6 * sc, ty + 13 * sc), radius=6 * sc, fill=(3, 10, 12, int(170 * min(1, a + 0.3))))
        dr.text((tx, ty), L['rel'], font=fr, fill=rgb + (int(250 * min(1, a + 0.15)),), anchor='mm')
    disp = add_glow_layer(disp, img, sig=7 * sc, amt=0.45)
    disp = over(disp, img)
    return disp

if __name__ == '__main__':
    which = sys.argv[1]; sc = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
    t0 = time.time()
    if which == 'F7raw':
        hdr, info = f7(sc)
        hdr = bloom(hdr, 0.7)
        disp = finish(hdr, bg_top='#040B0C', bg_bot='#06100F', vignette=0.32, seed=7)
        save(disp, 'out/F7raw_%s.png' % ('full' if sc >= 1 else 'prev'))
    if which == 'F7':
        hdr, info = f7(sc)
        hdr = bloom(hdr, 0.7)
        disp = finish(hdr, bg_top='#040B0C', bg_bot='#06100F', vignette=0.32, seed=7)
        disp = f7_overlay(disp, info, sc)
        disp = subtitle(disp, '顺着关系找相关的实体，而且有取舍', scale=sc)
        img, dr = overlay_img(disp.shape[1], disp.shape[0])
        S_ = lambda x, y: (x * sc, y * sc)
        fb = info['fb'] / sc
        callout(dr, S_(fb[0] - 4, fb[1] - 6), S_(1110, 172), '鸟落叶 → 慢放：荷花开，金色莲蓬 = 第一章合并后的金色实体', scale=sc)
        callout(dr, S_(fb[0] + 268, fb[1] + 6), S_(1390, 318), '标签「唐僧」翻成「玄奘」：别名归到同一个实体', scale=sc)
        callout(dr, S_(986, 636), S_(1330, 905), '光沿叶脉流到叶缘，在相接处跳到下一片：一跳亮', scale=sc)
        callout(dr, S_(1300, 650), S_(1500, 600), '两跳淡', scale=sc)
        callout(dr, S_(122, 540), S_(70, 872), '扫过的叶子又暗回去：有取舍，不是全池变色', scale=sc)
        callout(dr, S_(748, 346), S_(560, 128), '长安、唐太宗也相连，但和问题无关：亮一下就灭', scale=sc)
        disp = over(disp, img)
        disp = tag(disp, 'F7 · 0:40', '荷塘蔓延 —— 正俯视的「荷塘月色」', scale=sc)
        save(disp, 'out/F7_%s.png' % ('full' if sc >= 1 else 'prev'))
        if sc >= 1:
            Image.fromarray(to_u8(disp)).save('out/ch2_F7.jpg', quality=92)
    print('done %.1fs' % (time.time() - t0))
