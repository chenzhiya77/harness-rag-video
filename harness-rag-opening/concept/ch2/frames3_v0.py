import sys, time, math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
from core import *
from clouds import fbm_tile
from bird import kingfisher_top
from frames2 import overlay_img, paste_rgba

ENT = {'P': '#7FE3FF', 'L': '#8BF0C2', 'W': '#CDB0FF'}
LIGHT = np.array([-0.45, -0.55, 0.70]); LIGHT = LIGHT / np.linalg.norm(LIGHT)

def leaf_sprite(R, rng, sc, old=False):
    pad = int(4 * sc) + 3
    S = int(2 * R + 2 * pad) | 1
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    c = S / 2
    dx, dy = xx + 0.5 - c, yy + 0.5 - c
    ta = rng.uniform(0, np.pi); tilt = rng.uniform(0.0, 0.09)
    ca, sa = math.cos(ta), math.sin(ta)
    u = dx * ca + dy * sa; v = (-dx * sa + dy * ca) / (1 - tilt)
    r = np.hypot(u, v); th = np.arctan2(dy, dx)
    ph = rng.uniform(0, 6.283, 5)
    edge = R * (1 + 0.020 * np.sin(5 * th + ph[0]) + 0.013 * np.sin(9 * th + ph[1]) + 0.008 * np.sin(17 * th + ph[2]) + 0.005 * np.sin(31 * th + ph[3]))
    alpha = np.clip((edge - r) / 1.1 + 0.5, 0, 1)
    rn = np.clip(r / edge, 0, 1.2)
    nv = int(rng.integers(19, 24)); vph = rng.uniform(0, 6.283); curl = rng.uniform(-0.25, 0.25)
    thv = th - curl * rn ** 2
    k = (thv - vph) * nv / (2 * np.pi); da = np.abs(k - np.round(k)) * (2 * np.pi / nv)
    dperp = da * r
    vw = (0.8 * sc + 0.35) * (1.3 - 0.75 * rn)
    v1 = smoothstep(vw + 0.7, vw - 0.5, dperp) * smoothstep(0.05, 0.09, rn)
    k2 = (thv - vph) * nv / np.pi + 0.5
    da2 = np.abs(k2 - np.round(k2)) * (np.pi / nv); d2 = da2 * r
    v2 = smoothstep(vw * 0.7 + 0.6, vw * 0.7 - 0.4, d2) * smoothstep(0.56, 0.70, rn) * 0.75
    veins = np.maximum(v1, v2) * smoothstep(1.0, 0.94, rn)
    navel = smoothstep(0.08, 0.045, rn)
    cup = rng.uniform(0.15, 0.55); lip = rng.uniform(0.0, 0.35)
    dh = 2 * cup * rn + 8 * lip * rn ** 7
    nx = -dh * 0.9 * np.cos(th); ny = -dh * 0.9 * np.sin(th); nz = np.ones_like(nx)
    nn = np.sqrt(nx ** 2 + ny ** 2 + nz ** 2)
    lam = np.clip((nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2]) / nn, 0, 1)
    tex = cv2.resize(fbm_tile(128, 2.6, int(rng.integers(0, 9999)), kmin=3), (S, S))
    return dict(S=S, alpha=alpha, veins=veins, navel=navel, rn=rn, th=th, lam=lam, tex=tex, r=r)

def leaf_color(sp, rng, pool, old=False, tone=1.0):
    rn = sp['rn']; lam = sp['lam']
    base = hexlin('#2B5A4A') * (1 - (t := rng.uniform(0, 1))) + hexlin('#1D4237') * t
    wax = hexlin('#4A7480')
    alb = base[None, None] * np.ones_like(rn)[..., None]
    alb = alb * (1 - (0.30 * (1 - rn))[..., None]) + wax * (0.30 * (1 - rn))[..., None]
    alb = alb * (0.92 + 0.08 * np.tanh(sp['tex']))[..., None]
    alb = alb * (1 - sp['veins'][..., None] * 0.0) + hexlin('#4E8470') * (sp['veins'] * 0.55)[..., None]
    alb = alb * (1 - sp['navel'][..., None]) + hexlin('#A3BC98') * sp['navel'][..., None]
    alb = alb * (1 - 0.25 * smoothstep(0.92, 1.0, rn))[..., None]
    if old:
        br = smoothstep(0.78, 0.98, rn + 0.06 * np.tanh(sp['tex']))
        alb = alb * (1 - br[..., None]) + hexlin('#5B4A28') * br[..., None] * 0.8
    col = alb * (0.10 + 0.95 * lam[..., None]) * pool * tone
    # waxy sheen: soft specular toward the light
    spec = np.exp(-((lam - 1.0) / 0.08) ** 2) * (1 - rn) * 0.25
    col += hexlin('#BFD8F0') * (spec * pool * tone)[..., None]
    return col.astype(np.float32)

def layout(W, H, sc, keys, rng, n_try=9000):
    leaves = [dict(k) for k in keys]
    for _ in range(n_try):
        x, y = rng.uniform(-60, W + 60), rng.uniform(-60, H + 60)
        R = (rng.uniform(0.0, 1.0) ** 1.6 * 85 + 34) * sc
        ok = True
        for L in leaves:
            d = math.hypot(x - L['x'], y - L['y'])
            lim = (R + L['R']) * (0.90 if not L.get('key') else 0.99)
            if d < lim: ok = False; break
        if ok:
            leaves.append(dict(x=x, y=y, R=R, z=rng.uniform(0, 1)))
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

def f7(sc, G=None):
    W, H = int(1920 * sc), int(1080 * sc)
    rng = np.random.default_rng(77)
    C0 = np.array([880.0, 575.0]) * sc
    def at(base, R0, R1, ang, ov=6):
        d = (R0 + R1 - ov * sc); return base + d * np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))])
    R0 = 120 * sc
    keys = [dict(name='玄奘', ent='P', x=C0[0], y=C0[1], R=R0, z=0.75, key=True, I=1.0, hop=0)]
    def addk(name, ent, parent, R, ang, I, hop, z=0.4, front=None):
        p = keys[parent]; c = at(np.array([p['x'], p['y']]), p['R'], R, ang)
        keys.append(dict(name=name, ent=ent, x=c[0], y=c[1], R=R, z=z, key=True, I=I, hop=hop, parent=parent, ang=ang, front=front))
    addk('莫贺延碛', 'L', 0, 96 * sc, 32, 1.0, 1, z=0.55)
    addk('玉门关', 'L', 0, 88 * sc, 188, 0.9, 1, z=0.45)
    addk('长安', 'L', 0, 80 * sc, 244, 0.16, 1, z=0.35)
    addk('唐太宗', 'P', 0, 74 * sc, 112, 0.14, 1, z=0.3)
    addk('伊吾', 'L', 1, 80 * sc, -8, 0.42, 2, z=0.35, front=0.75)
    addk('瓜州', 'L', 2, 76 * sc, 205, 0.38, 2, z=0.3, front=0.6)
    leaves = layout(W, H, sc, keys, rng)
    print('leaves', len(leaves))
    # ---- water
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dpool = np.hypot((xx - C0[0] + 60 * sc) / 1.0, (yy - C0[1] + 40 * sc) / 0.9)
    pool = (0.22 + 0.78 * np.exp(-(dpool / (520 * sc)) ** 2))[..., None]
    wt = cv2.resize(fbm_tile(512, 2.4, 7, kmin=3), (W, H)); wt2 = cv2.resize(fbm_tile(512, 3.2, 8, kmin=1), (W, H))
    hdr = (hexlin('#06201C') * 0.020 + hexlin('#0E2E36') * 0.020 * (0.6 + 0.4 * np.tanh(wt2))[..., None]) * np.ones((H, W, 1), np.float32)
    hdr = hdr * (0.4 + 1.6 * pool) + hexlin('#9FB9D8') * (0.012 * pool[..., 0] * smoothstep(0.4, 1.8, wt))[..., None]
    # landing ripples around the hit leaf
    dd = np.hypot(xx - C0[0], yy - C0[1])
    for rr_, a_ in ((178, 0.9), (232, 0.6), (300, 0.38), (385, 0.2)):
        ring = np.exp(-((dd - rr_ * sc) / (2.2 * sc + 0.6)) ** 2)
        ringd = np.exp(-((dd - rr_ * sc - 5 * sc) / (3.0 * sc + 0.6)) ** 2)
        sidel = 0.55 + 0.45 * np.clip(-((xx - C0[0]) * LIGHT[0] + (yy - C0[1]) * LIGHT[1]) / np.maximum(dd, 1) * -1, -1, 1)
        hdr += hexlin('#BFD6F0')[None, None] * (ring * a_ * 0.05 * sidel * pool[..., 0])[..., None]
        hdr *= (1 - 0.25 * ringd * a_)[..., None]
    # ---- sweep ring (most of the pond is lit briefly, then goes dark again)
    Rs = 790 * sc
    for L in leaves:
        d = math.hypot(L['x'] - C0[0], L['y'] - C0[1])
        L['sweep'] = 0.0 if L.get('key') else (math.exp(-((d - Rs) / (55 * sc)) ** 2) * 0.9 + (0.0 if d > Rs else math.exp(-(Rs - d) / (120 * sc)) * 0.30))
    ringw = np.exp(-((dd - Rs) / (6 * sc + 1)) ** 2) * 0.05 + np.exp(-((dd - Rs) / (40 * sc)) ** 2) * 0.012
    hdr += hexlin('#9FEFFF')[None, None] * ringw[..., None]
    # ---- leaves (height order) with shadows
    order = sorted(range(len(leaves)), key=lambda i: leaves[i]['z'])
    emis_all = np.zeros_like(hdr)
    sparks = []
    for i in order:
        L = leaves[i]
        sp = leaf_sprite(L['R'], rng, sc, old=(not L.get('key') and rng.random() < 0.08))
        S = sp['S']; x0, y0 = int(round(L['x'] - S / 2)), int(round(L['y'] - S / 2))
        xa, ya = max(0, x0), max(0, y0); xb, yb = min(W, x0 + S), min(H, y0 + S)
        if xa >= xb or ya >= yb: continue
        # shadow (light from upper-left -> shadow toward lower-right)
        z = L['z']; off = (8 + 34 * z) * sc
        sh = cv2.GaussianBlur(sp['alpha'], (0, 0), (2 + 7 * z) * sc + 0.5)
        sx0, sy0 = int(x0 + off * 0.62), int(y0 + off * 0.78)
        sxa, sya = max(0, sx0), max(0, sy0); sxb, syb = min(W, sx0 + S), min(H, sy0 + S)
        if sxa < sxb and sya < syb:
            hdr[sya:syb, sxa:sxb] *= (1 - 0.72 * sh[sya - sy0:syb - sy0, sxa - sx0:sxb - sx0])[..., None]
        pl = pool[ya:yb, xa:xb]
        lp = float(pool[int(np.clip(L['y'], 0, H - 1)), int(np.clip(L['x'], 0, W - 1)), 0])
        col = leaf_color(sp, rng, lp, old=False, tone=1.0)
        a = sp['alpha'][ya - y0:yb - y0, xa - x0:xb - x0, None]
        hdr[ya:yb, xa:xb] = hdr[ya:yb, xa:xb] * (1 - a) + col[ya - y0:yb - y0, xa - x0:xb - x0] * a
        # emissive light along veins
        I = L.get('I', 0.0); swp = L.get('sweep', 0.0)
        if I > 0 or swp > 0.02:
            ec = hexlin(ENT[L['ent']]) if L.get('key') else hexlin('#BFEFFF')
            vm = sp['veins'] * sp['alpha']
            if L.get('key') and L.get('front') is not None:
                p = keys[L['parent']]
                ex, ey = (p['x'] + L['x']) / 2, (p['y'] + L['y']) / 2
                yy2, xx2 = np.mgrid[0:S, 0:S].astype(np.float32)
                de = np.hypot(xx2 + x0 - ex, yy2 + y0 - ey)
                vm = vm * smoothstep(L['front'] * 2 * L['R'], L['front'] * 2 * L['R'] - 40 * sc, de)
            amp = I * 1.5 if L.get('key') else swp * 0.35
            em = vm[..., None] * ec * amp + (sp['navel'] * sp['alpha'])[..., None] * ec * amp * 1.5
            if L.get('key') and I > 0.5:
                em += (sp['alpha'] * (1 - sp['rn']) ** 2 * 0.06 * I)[..., None] * ec
            emis_all[ya:yb, xa:xb] += em[ya - y0:yb - y0, xa - x0:xb - x0]
        if L.get('key') and L.get('parent') is not None:
            p = keys[L['parent']]
            dx_, dy_ = L['x'] - p['x'], L['y'] - p['y']; dn_ = math.hypot(dx_, dy_)
            cp = (p['x'] + dx_ / dn_ * p['R'], p['y'] + dy_ / dn_ * p['R'])
            sparks.append((cp, L['I'], L['ent']))
    hdr += emis_all
    for (cp, I, ent) in sparks:
        add_star_sprite(hdr, cp[0], cp[1], hexlin(ENT[ent]), amp=0.6 * I, core=1.2 * sc + 0.4, halo=10 * sc, spikes=0.25 * I, spike_len=40 * sc, angle=math.radians(45))
    np.save('/tmp/f7_hdr.npy', hdr)
    return hdr, dict(keys=keys, C0=C0, leaves=leaves, Rs=Rs)

if __name__ == '__main__':
    which = sys.argv[1]; sc = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
    t0 = time.time()
    if which == 'F7raw':
        hdr, info = f7(sc)
        hdr = bloom(hdr, 0.7)
        disp = finish(hdr, bg_top='#040B0C', bg_bot='#06100F', vignette=0.32, seed=7)
        save(disp, 'out/F7raw_%s.png' % ('full' if sc >= 1 else 'prev'))
    print('done %.1fs' % (time.time() - t0))
