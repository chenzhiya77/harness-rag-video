import os
import sys, time, math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
from core import *
from clouds import fbm_tile
from frames2 import overlay_img, paste_rgba, add_mask_hdr
from frames import bokeh

ENT = {'P': '#7FE3FF', 'L': '#8BF0C2', 'W': '#CDB0FF'}
MOONC = hexlin('#CFDDF2')
def mixc(a, b, t):
    t = np.asarray(t, np.float32)
    if t.ndim: t = t[..., None]
    return a * (1 - t) + b * t

YS, YB, LAM = 4.6, -3.0, 9.5        # surface height, bed height, fog length (m)
FOG_HI, FOG_MID, FOG_LO = hexlin('#2A7F8C'), hexlin('#0E4450'), hexlin('#04171C')

def fog_col(dy):
    """colour of the water volume seen along direction with vertical component dy"""
    c = mixc(FOG_LO, FOG_MID, smoothstep(-0.55, 0.05, dy))
    c = mixc(c, FOG_HI, smoothstep(0.0, 0.75, dy))
    return c

def surface_leaves(rng, n=900):
    """leaf discs on the water surface (world XZ), plus the lit ones."""
    L = []
    keys = [('玄奘', 'P', 2.7, 7.6, 1.25, 1.0), ('莫贺延碛', 'L', 0.1, 9.8, 1.05, 0.85), ('玉门关', 'L', 5.5, 9.4, 0.95, 0.75),
            ('伊吾', 'L', -2.4, 12.2, 0.9, 0.3), ('瓜州', 'L', 8.0, 11.9, 0.85, 0.28)]
    for (nm, e, x, z, r, I) in keys:
        L.append(dict(x=x, z=z, r=r, key=nm, ent=e, I=I))
    tries = 0
    while len(L) < n and tries < 40000:
        tries += 1
        x, z = rng.uniform(-26, 26), rng.uniform(0.5, 52)
        r = rng.uniform(0.35, 1.0) ** 1.0 * 1.25 + 0.15
        ok = True
        for l in L[-260:] + L[:5]:
            if math.hypot(l['x'] - x, l['z'] - z) < (l['r'] + r) * (0.95 if not l.get('key') else 1.05): ok = False; break
        if ok: L.append(dict(x=x, z=z, r=r))
    return L

def leaf_tex(L, N=2048, X0=-26.0, X1=26.0, Z0=0.0, Z1=52.0, rng=None):
    """rasterise leaf coverage + emissive veins (for lit leaves) in world XZ"""
    cov = np.zeros((N, N), np.float32); em = np.zeros((N, N, 3), np.float32)
    sx = N / (X1 - X0); sz = N / (Z1 - Z0)
    for l in L:
        cx, cz = (l['x'] - X0) * sx, (l['z'] - Z0) * sz
        rr = l['r'] * sx
        pad = int(rr + 4)
        x0, x1 = max(0, int(cx - pad)), min(N, int(cx + pad + 1)); z0, z1 = max(0, int(cz - pad)), min(N, int(cz + pad + 1))
        if x0 >= x1 or z0 >= z1: continue
        zz, xx = np.mgrid[z0:z1, x0:x1].astype(np.float32)
        dx, dz = xx + 0.5 - cx, zz + 0.5 - cz
        r = np.hypot(dx, dz); th = np.arctan2(dz, dx)
        ph = rng.uniform(0, 6.283, 3)
        edge = rr * (1 + 0.03 * np.sin(5 * th + ph[0]) + 0.02 * np.sin(9 * th + ph[1]))
        a = np.clip((edge - r) / 1.2 + 0.5, 0, 1)
        cov[z0:z1, x0:x1] = np.maximum(cov[z0:z1, x0:x1], a)
        if l.get('key'):
            nv = 21; k = (th - ph[2]) * nv / (2 * np.pi); da = np.abs(k - np.round(k)) * (2 * np.pi / nv)
            rn = r / rr
            vein = smoothstep(1.6, 0.4, da * r) * smoothstep(0.06, 0.12, rn) * a
            col = hexlin(ENT[l['ent']])
            em[z0:z1, x0:x1] += (vein * 0.55 + smoothstep(0.12, 0.0, rn) * 1.6 + a * (0.22 + 0.25 * (1 - rn)))[..., None] * col * l['I']
    return cov, em, (X0, X1, Z0, Z1, N)

def sample_tex(tex, X, Z, ext):
    X0, X1, Z0, Z1, N = ext
    mx = ((X - X0) / (X1 - X0) * N - 0.5).astype(np.float32); mz = ((Z - Z0) / (Z1 - Z0) * N - 0.5).astype(np.float32)
    out = []
    # chunk columns (cv2.remap dst size limit)
    return cv2.remap(tex, mx, mz, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def draw_stem(hdr, emis, cam, P0, P1, r, rng, glow=None, gI=0.0, bend=0.25, n=60, phase=0.0):
    """vertical lotus stalk from bed point P0 to surface point P1 (world), fogged by distance"""
    H, W = hdr.shape[:2]
    t = np.linspace(0, 1, n)
    P = P0[None] * (1 - t[:, None]) + P1[None] * t[:, None]
    P[:, 0] += bend * np.sin(np.pi * t) * rng.uniform(-1, 1)
    P[:, 2] += bend * 0.5 * np.sin(np.pi * t * 1.3) * rng.uniform(-1, 1)
    sx, sy, z = cam.project(P)
    ok = z > 0.3
    if ok.sum() < 3: return
    sx, sy, z, t = sx[ok], sy[ok], z[ok], t[ok]
    hw = r * cam.F / z
    o = np.argsort(sy); sxs, sys_, hws, zs, ts = sx[o], sy[o], hw[o], z[o], t[o]
    y0, y1 = max(0, int(sys_[0])), min(H, int(sys_[-1]) + 1)
    if y0 >= y1: return
    rows = np.arange(y0, y1) + 0.5
    cx = np.interp(rows, sys_, sxs); hwr = np.interp(rows, sys_, hws); zr = np.interp(rows, sys_, zs); tr = np.interp(rows, sys_, ts)
    x0, x1 = max(0, int((cx - hwr).min()) - 2), min(W, int((cx + hwr).max()) + 3)
    if x0 >= x1: return
    xx = np.arange(x0, x1)[None, :] + 0.5
    u = (xx - cx[:, None]) / np.maximum(hwr[:, None], 0.3)
    m = np.clip((hwr[:, None] - np.abs(xx - cx[:, None])) + 0.5, 0, 1)
    if hwr.max() < 1.0: m *= hwr.max()
    fog = np.exp(-zr / LAM)[:, None]
    # shading: dark core, light from above on the -u side, cool rim from the water behind
    shade = 0.35 + 0.65 * np.clip(1 - (u + 0.35) ** 2, 0, 1) ** 0.7
    rim = smoothstep(0.55, 1.0, np.abs(u))
    top = 0.6 + 0.6 * tr[:, None]
    col = hexlin('#24402F')[None, None] * (0.05 * shade * top)[..., None] + hexlin('#7FC8C8') * (0.035 * rim * top)[..., None]
    sub = hdr[y0:y1, x0:x1]
    fc = sub  # fog colour = what is behind (already fog)
    c = col * fog[..., None] + fc * (1 - fog[..., None])
    hdr[y0:y1, x0:x1] = sub * (1 - m[..., None]) + c * m[..., None]
    if glow is not None and gI > 0:
        pulse = (0.5 + 0.5 * np.cos(2 * np.pi * (tr * 5.0 + phase))) ** 4
        core = np.exp(-(u ** 2) / 0.12) * m
        e = (core * (0.35 + 0.9 * pulse[:, None]) * gI * (0.4 + 0.6 * fog))[..., None] * glow
        emis[y0:y1, x0:x1] += e
        g = np.exp(-((xx - cx[:, None]) ** 2) / (2 * (hwr[:, None] * 3 + 2) ** 2)) * gI * 0.05 * fog
        emis[y0:y1, x0:x1] += g[..., None] * glow

def seg_dist(PX, PZ, A, B):
    ax, az = A; bx, bz = B
    vx, vz = bx - ax, bz - az; L2 = vx * vx + vz * vz
    tt = np.clip(((PX - ax) * vx + (PZ - az) * vz) / L2, 0, 1)
    return np.hypot(PX - ax - tt * vx, PZ - az - tt * vz), tt

CY = 0.0
YS = 4.6

def cyl_hit(o, D, A, B, r):
    """ray vs finite open cylinder A-B (no caps); returns t (inf if miss), axial param s"""
    ba = B - A; L = np.linalg.norm(ba); ax = ba / L
    oa = o - A
    dpar = D @ ax; opar = oa @ ax
    dp = D - dpar[..., None] * ax; op = oa - opar * ax
    a = (dp * dp).sum(-1); b = 2 * (dp @ op); c = op @ op - r * r
    h = b * b - 4 * a * c
    t = np.full(D.shape[:-1], np.inf, np.float32); s_ = np.zeros(D.shape[:-1], np.float32)
    ok = h >= 0
    for sgn in (-1, 1):
        tt = (-b + sgn * np.sqrt(np.maximum(h, 0))) / (2 * np.maximum(a, 1e-9))
        ss = (opar + tt * dpar) / L
        good = ok & (tt > 0) & (ss >= 0) & (ss <= 1) & (tt < t)
        t = np.where(good, tt, t); s_ = np.where(good, ss, s_)
    return t, s_

# lotus-root network on the bed (xz); the related ones carry light
NET = [((2.2, 7.2), (0.4, 9.6), 'L', 0.85), ((2.2, 7.2), (5.2, 9.1), 'L', 0.75),
       ((0.4, 9.6), (-2.2, 12.2), 'L', 0.3), ((5.2, 9.1), (7.8, 11.9), 'L', 0.28),
       ((2.2, 7.2), (3.6, 13.5), None, 0), ((0.4, 9.6), (-1.0, 16.0), None, 0), ((5.2, 9.1), (10.5, 8.0), None, 0),
       ((-2.2, 12.2), (-6.5, 13.0), None, 0), ((7.8, 11.9), (11.0, 15.0), None, 0), ((-1.0, 16.0), (2.5, 19.0), None, 0),
       ((3.6, 13.5), (2.5, 19.0), None, 0), ((-6.5, 13.0), (-9.0, 9.0), None, 0), ((10.5, 8.0), (12.0, 4.5), None, 0),
       ((0.4, 9.6), (-3.2, 6.4), None, 0), ((-3.2, 6.4), (-6.0, 5.2), None, 0), ((3.6, 13.5), (7.8, 11.9), None, 0)]
KEYLEAF = {'玄奘': ((3.2, 9.2), (2.2, 7.2), 'P', 1.0), '莫贺延碛': ((0.2, 11.2), (0.4, 9.6), 'L', 0.85), '玉门关': ((6.3, 10.6), (5.2, 9.1), 'L', 0.75),
           '伊吾': ((-2.6, 13.6), (-2.2, 12.2), 'L', 0.30), '瓜州': ((8.6, 13.4), (7.8, 11.9), 'L', 0.28)}
J0 = (2.2, 7.2)

def surface_leaves2(rng, n=800):
    L = []
    for nm, (pos, base, e, I) in KEYLEAF.items():
        L.append(dict(x=pos[0], z=pos[1], r=1.1 if nm == '玄奘' else 0.9, key=nm, ent=e, I=I, base=base))
    tries = 0
    while len(L) < n and tries < 30000:
        tries += 1
        x, z = rng.uniform(-26, 26), rng.uniform(0.5, 52)
        r = rng.uniform(0.3, 1.0)
        ok = True
        for l in L[-220:] + L[:5]:
            if math.hypot(l['x'] - x, l['z'] - z) < (l['r'] + r) * (1.06 if not l.get('key') else 1.25): ok = False; break
        if ok: L.append(dict(x=x, z=z, r=r))
    return L

def world(sc, rng):
    W, H = int(1920 * sc), int(1080 * sc)
    o = np.array([0.0, CY, 0.0])
    cam = Cam(o, fwd=(0, math.sin(math.radians(5)), math.cos(math.radians(5))), vfov=64, W=W, H=H)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    D = cam.ray(xx + 0.5, yy + 0.5).astype(np.float32)
    dy = D[..., 1]
    hdr = fog_col(dy).astype(np.float32) * 0.9
    # ---- surface ceiling seen from below
    leaves = surface_leaves2(rng)
    cov, em, ext = leaf_tex(leaves, rng=rng)
    covs = [cov, cv2.GaussianBlur(cov, (0, 0), 2.0), cv2.GaussianBlur(cov, (0, 0), 6)]
    ems = [em, cv2.GaussianBlur(em, (0, 0), 2.0), cv2.GaussianBlur(em, (0, 0), 6)]
    up = dy > 0.02
    t = np.where(up, (YS - CY) / np.maximum(dy, 1e-3), 0)
    X = D[..., 0] * t; Z = D[..., 2] * t
    lod = np.clip((t - 7) / 9, 0, 2)
    def mip(texs):
        a = [sample_tex(T_, X, Z, ext) for T_ in texs]
        w1 = np.clip(lod, 0, 1); w2 = np.clip(lod - 1, 0, 1)
        if a[0].ndim == 3: w1 = w1[..., None]; w2 = w2[..., None]
        return (a[0] * (1 - w1) + a[1] * w1) * (1 - w2) + a[2] * w2
    c = mip(covs); e = mip(ems)
    rip = fbm_tile(512, 2.0, 41, kmin=6)
    rp = cv2.remap(rip, ((X * 9.0) % 512).astype(np.float32), ((Z * 9.0) % 512).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    snell = smoothstep(0.25, 0.9, dy)
    sky = hexlin('#A8E2EA') * (0.13 + 0.55 * snell)[..., None] * (0.8 + 0.35 * np.tanh(rp))[..., None]
    leafc = hexlin('#06201C') * 0.30 + hexlin('#2F7A5A') * 0.03
    surf = mixc(sky, leafc, c) + e * 0.9
    f = np.exp(-t / (LAM * 1.25))
    hdr = np.where(up[..., None], surf * f[..., None] + hdr * (1 - f[..., None]), hdr)
    # ---- river bed seen from above
    dn = dy < -0.02
    tb = np.where(dn, (YB - CY) / np.minimum(dy, -1e-3), 1e4)
    Xb = D[..., 0] * tb; Zb = D[..., 2] * tb
    sand = fbm_tile(512, 2.6, 43, kmin=2)
    sv = cv2.remap(sand, ((Xb * 24) % 512).astype(np.float32), ((Zb * 24) % 512).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    ca1 = fbm_tile(512, 2.4, 44, kmin=3); ca2 = fbm_tile(512, 2.4, 45, kmin=3)
    u1 = cv2.remap(ca1, ((Xb * 40) % 512).astype(np.float32), ((Zb * 40) % 512).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    u2 = cv2.remap(ca2, ((Xb * 40 + 100) % 512).astype(np.float32), ((Zb * 40 + 37) % 512).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    caust = (np.clip(1 - np.abs(u1), 0, 1) ** 10 + np.clip(1 - np.abs(u2), 0, 1) ** 10) * smoothstep(16, 5, tb)
    bed = hexlin('#3B3A2A') * (0.06 + 0.02 * np.tanh(sv))[..., None] + hexlin('#BFE6EE') * (caust * 0.05)[..., None]
    fb = np.exp(-tb / LAM)
    hdr = np.where(dn[..., None], bed * fb[..., None] + hdr * (1 - fb[..., None]), hdr)
    em_b = np.zeros_like(hdr)
    rad = 0.26
    for (A, B, e_, I) in NET:
        d, tt = seg_dist(Xb, Zb, A, B)
        Lseg = math.hypot(B[0] - A[0], B[1] - A[1])
        m = np.clip((rad - d) / (0.012 * tb + 0.01), 0, 1) * dn
        if m.max() <= 0: continue
        q = np.clip(d / rad, 0, 1)
        nodes = np.abs(((tt * Lseg) / 1.6) % 1.0 - 0.5)
        ring = smoothstep(0.46, 0.5, nodes)
        shade = (0.35 + 0.65 * np.sqrt(np.clip(1 - q * q, 0, 1))) * (1 - 0.5 * ring)
        col = hexlin('#D2BF98') * (0.09 * shade)[..., None] + hexlin('#BFE6EE') * (caust * 0.03)[..., None]
        fog_b = np.exp(-tb / LAM)[..., None]
        hdr = hdr * (1 - m[..., None]) + (col * fog_b + hdr * (1 - fog_b)) * m[..., None]
        if e_ is not None:
            gl = np.exp(-(d / (0.05 + 0.004 * tb)) ** 2) * dn
            pulse = (0.5 + 0.5 * np.cos(2 * np.pi * (tt * Lseg / 2.2 - 0.2))) ** 4
            em_b += (gl * I * (0.25 + 0.8 * pulse) * np.exp(-tb / (LAM * 1.4)))[..., None] * hexlin(ENT[e_])
    for (A, B, e_, I) in NET[:4]:
        for P in (A, B):
            sx_, sy_, z_ = cam.project(np.array([[P[0], YB + rad, P[1]]]))
            if z_[0] > 0.5:
                add_star_sprite(em_b, sx_[0], sy_[0], hexlin(ENT[e_]), amp=0.5 * I, core=1.2 * sc + 0.4, halo=10 * sc, spikes=0.0)
    # ---- stalks: far to near; the related ones carry light down to the roots
    emis = np.zeros_like(hdr)
    stalks = []
    for l in leaves:
        if l['z'] < 5.0 or l['z'] > 40 or abs(l['x']) > 26: continue
        if not l.get('key') and rng.random() < 0.3: continue
        base = np.array([l['x'] + rng.uniform(-0.5, 0.5), YB, l['z'] + rng.uniform(-0.4, 0.4)])
        if l.get('key'): base = np.array([l['base'][0], YB + rad, l['base'][1]])
        stalks.append((l, base))
    stalks.sort(key=lambda p: -p[0]['z'])
    for (l, base) in stalks:
        top = np.array([l['x'], YS, l['z']])
        r = 0.04 + 0.02 * rng.random()
        if l.get('key'):
            draw_stem(hdr, emis, cam, base, top, r * 1.3, rng, glow=hexlin(ENT[l['ent']]), gI=l['I'], bend=0.15, phase=rng.random())
        else:
            draw_stem(hdr, emis, cam, base, top, r, rng, bend=0.35)
    hdr += em_b + emis
    # ---- god rays from the gaps between the leaves
    VP = np.array([W * 0.46, -H * 1.7])
    yref = int(0.10 * H)
    gap = (1 - c[yref]) * up[yref]
    gap = cv2.GaussianBlur(gap[None].astype(np.float32), (0, 0), 3 * sc + 1)[0]
    xr = VP[0] + (xx - VP[0]) * (yref - VP[1]) / (yy - VP[1])
    sh = np.interp(xr.ravel(), np.arange(W) + 0.5, gap).reshape(H, W)
    nz = cv2.resize(fbm_tile(256, 2.0, 47, kmin=2), (W, H))
    decay = np.exp(-np.clip(yy - yref, 0, None) / (0.55 * H)) * smoothstep(yref, yref + 0.25 * H, yy)
    rays = sh ** 2 * decay * np.clip(0.6 + 0.5 * nz, 0, 1.5)
    hdr += hexlin('#9FE0E6') * (rays * 0.05)[..., None]
    info = dict(cam=cam, D=D, leaves=leaves, up=up, c=c)
    return hdr.astype(np.float32), info



from hero8 import face_texture, hole_pages, wiki_page, page_to_hdr, lantern, bubble, fish_school, HOLES, PAGE_W, PAGE_H
from bird import kingfisher

def warp_into(hdr, col, al, em, Hm, W, H):
    """perspective-warp premultiplied col/alpha/emissive into hdr"""
    cw = cv2.warpPerspective(col, Hm, (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
    aw = cv2.warpPerspective(al, Hm, (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
    hdr *= (1 - aw[..., None]); hdr += cw
    if em is not None:
        hdr += cv2.warpPerspective(em, Hm, (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
    return aw

def hpt(Hm, p):
    v = Hm @ np.array([p[0], p[1], 1.0]); return v[:2] / v[2]

def thread(hdr, pts, sc, amp=1.0, col=None, w=1.2, glints=8, rng=None):
    H, W = hdr.shape[:2]
    from scipy_free import catmull
    P = catmull(np.asarray(pts, np.float64), 220)
    m = np.zeros((H * 2, W * 2), np.float32)
    cv2.polylines(m, [np.round(P * 2 * 4).astype(np.int32)], False, 1.0, max(1, int(w * sc * 2 + 0.5)), cv2.LINE_AA, 2)
    m = cv2.resize(m, (W, H), interpolation=cv2.INTER_AREA)
    c = col if col is not None else hexlin('#E8F4FF')
    hdr += c * (m * 0.5 * amp)[..., None]
    hdr += c * (cv2.GaussianBlur(m, (0, 0), 3 * sc + 0.5) * 0.25 * amp)[..., None]
    if rng is not None:
        for k in rng.choice(len(P), glints, replace=False):
            add_star_sprite(hdr, P[k][0], P[k][1], c, amp=0.35 * amp, core=0.8 * sc + 0.3, halo=5 * sc, spikes=0.15, spike_len=14 * sc)
    return P


NODE_S = 2.7
def root_render(hdr, cam, D, Pf, axd, Rf, sc, rng):
    """the 玄奘 lotus root behind its cut face: two plump segments, a waisted node with root hairs,
    diving into the riverbed. sphere-traced surface of revolution."""
    H, W = hdr.shape[:2]
    o = cam.pos
    A0 = Pf; A1 = Pf + axd * NODE_S
    ax2 = axd + np.array([0.10, -0.30, 0.02]); ax2 = ax2 / np.linalg.norm(ax2)
    A2 = A1 + ax2 * 8.0
    segs = [(A0, A1, 0.0), (A1, A2, NODE_S)]
    def rprof(s_):
        r = Rf * (1 + 0.045 * np.sin(np.clip(s_ / NODE_S, 0, 1) * np.pi))
        r = r * (1 - 0.50 * np.exp(-((s_ - NODE_S) / 0.30) ** 2))
        r = np.where(s_ > NODE_S, r * (0.94 + 0.04 * np.sin(np.clip((s_ - NODE_S) / 3.6, 0, 1) * np.pi)), r)
        return r
    def sdf(p):
        best = np.full(p.shape[0], np.inf, np.float32); sb = np.zeros(p.shape[0], np.float32)
        for (A, B, s0) in segs:
            ba = B - A; L = np.linalg.norm(ba); u = ba / L
            t = np.clip((p - A) @ u, 0, L)
            d = np.linalg.norm(p - (A + t[:, None] * u), axis=1) - rprof(s0 + t)
            m = d < best; best = np.where(m, d, best); sb = np.where(m, s0 + t, sb)
        cut = -((p - Pf) @ axd)
        return np.maximum(best, cut), sb
    # candidate pixels: bbox of the projected chain
    pts = []
    for (A, B, s0) in segs:
        for tt in np.linspace(0, 1, 12):
            c = A + (B - A) * tt
            for dx in (-1, 1):
                for dy in (-1, 1):
                    for dz in (-1, 1):
                        pts.append(c + np.array([dx, dy, dz]) * Rf * 1.1)
    sx, sy, sz = cam.project(np.array(pts))
    ok = sz > 0.05
    x0 = int(max(0, sx[ok].min() - 4)); x1 = int(min(W, sx[ok].max() + 4))
    y0 = int(max(0, sy[ok].min() - 4)); y1 = int(min(H, sy[ok].max() + 4))
    Db = D[y0:y1, x0:x1].reshape(-1, 3).astype(np.float64)
    Db = Db / np.linalg.norm(Db, axis=1)[:, None]
    n_ = Db.shape[0]
    t = np.full(n_, 0.6); alive = np.ones(n_, bool); hit = np.zeros(n_, bool)
    for it in range(110):
        idx = np.nonzero(alive)[0]
        if idx.size == 0: break
        p = o + Db[idx] * t[idx, None]
        d, _ = sdf(p)
        t[idx] += np.maximum(d * 0.75, 0.0015)
        h_ = d < 0.002
        hit[idx[h_]] = True
        dead = h_ | (t[idx] > 16) | (p[:, 1] < YB)
        alive[idx[dead]] = False
    p = o + Db * t[:, None]
    hit &= p[:, 1] > YB
    idx = np.nonzero(hit)[0]
    P = p[idx]
    d0, sP = sdf(P)
    e = 0.004
    nrm = np.zeros_like(P)
    for k in range(3):
        dv = np.zeros(3); dv[k] = e
        nrm[:, k] = sdf(P + dv)[0] - sdf(P - dv)[0]
    nrm /= np.linalg.norm(nrm, axis=1)[:, None] + 1e-9
    # surface params: theta around the local axis
    e1n = np.cross(axd, [0, 1, 0]); e1n /= np.linalg.norm(e1n); e2n = np.cross(axd, e1n)
    rad = nrm - (nrm @ axd)[:, None] * axd
    th = np.arctan2(rad @ e2n, rad @ e1n)
    vv = -Db[idx]
    tP = t[idx]
    # lights
    Lp = Pf + np.array([-1.15, 0.95, -0.35])
    lv = Lp - P; ld = np.linalg.norm(lv, axis=1); lv /= ld[:, None]
    lamb = np.clip((nrm * lv).sum(1), 0, 1) * np.exp(-ld / 1.8)
    sky = np.clip(nrm[:, 1] * 0.55 + 0.45, 0, 1) ** 1.6
    hh = lv + vv; hh /= np.linalg.norm(hh, axis=1)[:, None]
    spec = np.clip((nrm * hh).sum(1), 0, 1) ** 50 * np.exp(-ld / 1.6)
    hs = vv + np.array([0.0, 1.0, 0.0]); hs /= np.linalg.norm(hs, axis=1)[:, None]
    spec2 = np.clip((nrm * hs).sum(1), 0, 1) ** 24
    rim = (1 - np.abs((nrm * vv).sum(1))) ** 3 * sky
    # skin: tan with lengthwise streaks, lenticel dots, muddy underside, dark node band
    T1 = fbm_tile(256, 1.6, 71, kmin=4); T2 = fbm_tile(512, 1.0, 72, kmin=48)
    u_ = ((th / (2 * np.pi)) % 1.0)
    def samp(T, uu, vv_):
        N_ = T.shape[0]
        fx = (uu % 1.0) * N_; fy = (vv_ % 1.0) * N_
        ix = np.floor(fx).astype(np.int64); iy = np.floor(fy).astype(np.int64); ax_ = fx - ix; ay_ = fy - iy
        ix0, iy0 = ix % N_, iy % N_; ix1, iy1 = (ix + 1) % N_, (iy + 1) % N_
        return (T[iy0, ix0] * (1 - ax_) * (1 - ay_) + T[iy0, ix1] * ax_ * (1 - ay_) + T[iy1, ix0] * (1 - ax_) * ay_ + T[iy1, ix1] * ax_ * ay_)
    st = samp(T1, u_ * 3 % 1.0, sP / 9.0)           # streaks (stretched along s)
    dots = smoothstep(0.9, 1.6, samp(T2, u_ * 2 % 1.0, sP / 2.2))
    alb = hexlin('#CDB287') * (0.86 + 0.14 * np.tanh(st * 1.5))[:, None]
    alb = alb * (1 - 0.45 * dots)[:, None] + hexlin('#7A5A38') * (0.45 * dots)[:, None] * 0.6
    under = smoothstep(0.0, 0.9, -nrm[:, 1])
    alb = mixc(alb, hexlin('#57492F'), np.clip(under * 0.55 + smoothstep(5.0, 10.0, sP) * 0.35, 0, 1))
    node = np.exp(-((sP - NODE_S) / 0.10) ** 2)
    nodering = np.exp(-((sP - NODE_S - 0.16) / 0.05) ** 2) + np.exp(-((sP - NODE_S + 0.16) / 0.05) ** 2)
    alb = alb * (1 - 0.55 * node)[:, None]
    col = alb * hexlin('#6FB8BE') * (0.12 * sky + 0.012)[:, None] + alb * hexlin('#FFC98A') * (0.55 * lamb)[:, None]
    col += hexlin('#FFE3B8') * (spec * 0.10)[:, None] + hexlin('#BFE6EE') * (spec2 * sky * 0.012)[:, None]
    col += hexlin('#9FE0E6') * (rim * 0.04)[:, None]
    lf = np.array([0.75, 0.55, -0.35]); lf /= np.linalg.norm(lf)
    fill = np.clip((nrm * lf).sum(1), 0, 1)
    col += alb * hexlin('#8FD4DA') * (fill * 0.06)[:, None]
    col += alb * hexlin('#9FE0E6') * (nodering * (0.4 + sky) * 0.06)[:, None]
    ff = np.exp(-tP / LAM)[:, None]
    fogc = fog_col(Db[idx, 1]).astype(np.float32) * 0.9
    out = col * ff + fogc * (1 - ff)
    reg = hdr[y0:y1, x0:x1].reshape(-1, 3).copy()
    # anti-aliased edge: soft coverage from the hit mask
    cov = np.zeros(n_, np.float32); cov[idx] = 1.0
    covi = cov.reshape(y1 - y0, x1 - x0)
    covs = cv2.GaussianBlur(covi, (0, 0), 0.6)
    covs = np.where(covi > 0, np.maximum(covs, 0.5 + 0.5 * covs), covs).ravel()
    full = reg.copy(); full[idx] = out
    # spread colour into the edge pixels from nearest hit
    if idx.size:
        fi = cv2.dilate(full.reshape(y1 - y0, x1 - x0, 3).astype(np.float32) * covi[..., None], np.ones((3, 3), np.uint8))
        ci = cv2.dilate(covi, np.ones((3, 3), np.uint8))
        edgecol = (fi / np.maximum(ci[..., None], 1e-6)).reshape(-1, 3)
        full = np.where((cov > 0)[:, None], full, edgecol)
    reg = reg * (1 - covs[:, None]) + full * covs[:, None]
    hdr = hdr.copy(); hdr[y0:y1, x0:x1] = reg.reshape(y1 - y0, x1 - x0, 3)
    # silt kicked up where the root enters the bed
    tb = (YB - A1[1]) / ax2[1]
    Pe = A1 + ax2 * tb
    ex, ey, ez = cam.project(Pe[None])
    if ez[0] > 0 and 0 <= ex[0] < W * 1.2:
        add_gauss(hdr, ex[0], ey[0], 60 * sc, hexlin('#2A3A30'), -0.010)
    # fine root hairs from the node
    hm_ = np.zeros((H * 2, W * 2), np.float32)
    for k in range(70):
        a0 = rng.uniform(0, 2 * math.pi)
        rdir = math.cos(a0) * e1n + math.sin(a0) * e2n
        p0 = A1 + axd * rng.uniform(-0.06, 0.06) + rdir * Rf * 0.52
        pts = [p0]
        dd = rdir * 0.8 + axd * rng.uniform(-0.1, 0.5) + np.array([0, -0.5, 0])
        for j in range(9):
            dd = dd + rng.normal(0, 0.22, 3) + np.array([0, -0.08, 0]); dd = dd / np.linalg.norm(dd)
            pts.append(pts[-1] + dd * rng.uniform(0.05, 0.11))
        q = np.array(pts)
        # skip hairs hidden behind the root
        sx, sy, sz = cam.project(q)
        if np.any(sz <= 0.1): continue
        c_ = A1 - o; vis = ((q - A1) @ (-c_ / np.linalg.norm(c_))) > -Rf * 0.2
        if vis.mean() < 0.5: continue
        cv2.polylines(hm_, [np.round(np.stack([sx, sy], -1) * 8).astype(np.int32)], False, 1.0, max(1, int(1.6 * sc)), cv2.LINE_AA, 2)
    hm_ = cv2.resize(hm_, (W, H), interpolation=cv2.INTER_AREA)
    hdr = hdr * (1 - 0.5 * hm_[..., None]) + hexlin('#9C8458') * (hm_ * 0.012)[..., None]
    return hdr

BIRD_ANG = float(os.environ.get('BIRD_ANG', '24'))
def f8(sc):
    W, H = int(1920 * sc), int(1080 * sc)
    rng = np.random.default_rng(88)
    hdr, info = world(sc, rng)
    cam = info['cam']
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # ---- far marine snow
    for i in range(420):
        x_, y_ = rng.uniform(0, W), rng.uniform(0, H)
        add_gauss(hdr, x_, y_, rng.uniform(0.5, 1.0) * sc + 0.3, hexlin('#BFE6EE'), rng.uniform(0.02, 0.08))
    # ---- silver fish school drifting through the pillars (upper left)
    fish_school(hdr, sc, rng, [(60 * sc, 360 * sc), (220 * sc, 250 * sc), (420 * sc, 210 * sc), (560 * sc, 240 * sc)], n=70, fog=0.45)
    # ---- the 玄奘 root: its cut face is the round window
    Pf = np.array([0.615, 0.064, 1.75]); Rf = 0.595
    axd = np.array([0.633, -0.38, 0.675]); axd = axd / np.linalg.norm(axd)
    nf = -axd
    D = info['D']; o = cam.pos
    hdr = root_render(hdr, cam, D, Pf, axd, Rf, sc, rng)
    _nx, _ny, _ = cam.project((Pf + axd * NODE_S)[None]); nodep = np.array([_nx[0], _ny[0]])
    # face plane basis (texture x -> screen right, texture y -> screen down)
    e1 = cam.r - (cam.r @ nf) * nf; e1 /= np.linalg.norm(e1)
    e2 = np.cross(nf, e1); e2 /= np.linalg.norm(e2)
    if e2 @ cam.u > 0: e2 = -e2
    N = 1024; Rt = N * 0.47; cN = N / 2
    src = np.float32([[0, 0], [N, 0], [N, N], [0, N]])
    def tex2w(px, py): return Pf + Rf * ((px - cN) / Rt * e1 + (py - cN) / Rt * e2)
    dst = []
    for (px, py) in src:
        sx, sy, _ = cam.project(tex2w(px, py)[None]); dst.append([sx[0], sy[0]])
    Hm = cv2.getPerspectiveTransform(src, np.float32(dst))
    fcol, fal, fem, holes, hm, hid = face_texture(N)
    yv, xv = np.mgrid[0:N, 0:N].astype(np.float32)
    Xn, Yn = (xv - cN) / Rt, (yv - cN) / Rt
    gl = np.clip(0.5 + 0.55 * (Xn * 0.78 - Yn * 0.62), 0, 1)
    fcol = fcol * (0.26 + 0.86 * gl ** 1.2)[..., None] + fcol * hexlin('#6FB8BE') * ((1 - gl) * 0.45)[..., None]
    pg = np.asarray(hole_pages(N, holes)).astype(np.float32) / 255.0
    pa = pg[..., 3] * (hm > 0.5)
    pcol = (pg[..., :3] ** 2.2) * 0.42
    fcol = fcol * (1 - pa[..., None]) + pcol * pa[..., None] * fal[..., None]
    fem = fem + hexlin('#FFC98A') * (pa * 0.07)[..., None]
    big = ((hid >= 0) & (hid < 8)).astype(np.float32) * hm
    sss = cv2.GaussianBlur(big, (0, 0), N * 0.028) * (1 - hm) * fal
    fem = fem + hexlin('#FFC98A') * (sss * 0.05)[..., None]
    # small glow halo of the window onto the water
    halo = cv2.GaussianBlur(cv2.warpPerspective(fal, Hm, (W, H)), (0, 0), 40 * sc)
    hdr += hexlin('#FFC98A') * (halo * 0.03)[..., None]
    faw = warp_into(hdr, fcol, fal, fem, Hm, W, H)
    main = hpt(Hm, holes[0]['c'])
    # ---- the page has flown out of the main hole and unfolds toward us
    quad = np.float32([[1075, 298], [1725, 262], [1748, 742], [1088, 718]]) * sc
    img, hl, fn, fy = wiki_page()
    pcol2, pal2, pem2 = page_to_hdr(img, hl)
    Hp = cv2.getPerspectiveTransform(np.float32([[0, 0], [PAGE_W, 0], [PAGE_W, PAGE_H], [0, PAGE_H]]), quad)
    # light ribbon + motion echoes from the hole to the page
    hq = np.float32([main + np.array([-38, -46]) * sc, main + np.array([30, -50]) * sc, main + np.array([40, 44]) * sc, main + np.array([-30, 50]) * sc])
    rib = np.zeros((H, W), np.float32)
    cv2.fillPoly(rib, [np.round(np.array([hq[1], quad[0], quad[3], hq[2]]) * 4).astype(np.int32)], 1.0, cv2.LINE_AA, 2)
    gx = np.clip((xx - main[0]) / max(quad[0][0] - main[0], 1), 0, 1)
    rib = cv2.GaussianBlur(rib, (0, 0), 10 * sc + 1) * (1 - 0.75 * gx)
    streaks = np.clip(0.6 + 0.6 * cv2.resize(fbm_tile(256, 1.6, 73, kmin=6), (W, H)), 0, 1.5)
    hdr += hexlin('#FFE3B8') * (rib * streaks * 0.12)[..., None]
    for k, tt in enumerate((0.34, 0.58, 0.80)):
        qd = hq * (1 - tt) + quad * tt
        m = np.zeros((H, W), np.float32)
        cv2.polylines(m, [np.round(qd * 4).astype(np.int32)], True, 1.0, max(1, int(1.2 * sc)), cv2.LINE_AA, 2)
        f_ = np.zeros((H, W), np.float32); cv2.fillPoly(f_, [np.round(qd * 4).astype(np.int32)], 1.0, cv2.LINE_AA, 2)
        f_ = cv2.GaussianBlur(f_, (0, 0), 1.5 * sc + 0.5); m = cv2.GaussianBlur(m, (0, 0), 0.8 * sc + 0.3)
        hdr += hexlin('#F2E2C2') * ((m * 0.06 + f_ * 0.022) * (0.4 + 0.6 * tt))[..., None]
    # silk threads still tying the page to the root (藕断丝连)
    for j in range(4):
        a0 = main + np.array([rng.uniform(5, 35), rng.uniform(-30, 30)]) * sc
        b0 = quad[0] * (1 - (0.25 + 0.17 * j)) + quad[3] * (0.25 + 0.17 * j)
        mid = (a0 + b0) / 2 + np.array([0, 22 + 10 * j]) * sc
        thread(hdr, [a0, mid, b0], sc, amp=0.45, w=0.9, glints=3, rng=rng)
    # the lamp's beam crossing the water onto the highlighted lines
    lampc = np.array([1005.0, 205.0]) * sc
    hlA = hpt(Hp, (40, 340)); hlB = hpt(Hp, (720, 400))
    cone = np.zeros((H, W), np.float32)
    cv2.fillPoly(cone, [np.round(np.array([lampc + np.array([-30, 20]) * sc, lampc + np.array([40, -10]) * sc, hlB + np.array([0, -40]) * sc, hlB + np.array([0, 60]) * sc, hlA + np.array([0, 60]) * sc]) * 4).astype(np.int32)], 1.0, cv2.LINE_AA, 2)
    cone = cv2.GaussianBlur(cone, (0, 0), 22 * sc + 1)
    hdr += hexlin('#FFD58E') * (cone * 0.06)[..., None]
    paw = warp_into(hdr, cv2.warpPerspective(pcol2 * pal2[..., None], np.eye(3), (PAGE_W, PAGE_H)), pal2, pem2, Hp, W, H)
    # a fresh 藕丝 being drawn out of the footnotes, rising toward the surface (next beat follows it up)
    f7p = hpt(Hp, fn['#07']); f2p = hpt(Hp, fn['#02'])
    up1 = thread(hdr, [f7p, f7p + np.array([60, -150]) * sc, np.array([1470, 40]) * sc, np.array([1520, -40]) * sc], sc, amp=1.2, w=1.3, glints=8, rng=rng)
    thread(hdr, [f2p, f2p + np.array([120, -90]) * sc, f7p + np.array([60, -150]) * sc, np.array([1470, 40]) * sc], sc, amp=0.9, w=1.1, glints=4, rng=rng)
    for p_ in (f7p, f2p):
        add_star_sprite(hdr, p_[0] + 14 * sc, p_[1] - 10 * sc, hexlin('#FFC46B'), amp=0.6, core=1.3 * sc + 0.4, halo=10 * sc, spikes=0.3, spike_len=26 * sc)
    # ---- 马灯 inside an air bubble: the big model reading the page
    lcol, lal, lem, lc = lantern(118 * sc)
    lx0, ly0 = int(lampc[0] - lc[0]), int(lampc[1] - lc[1])
    add_gauss(hdr, lampc[0], lampc[1], 120 * sc, hexlin('#FF8A3A'), 0.05)
    add_gauss(hdr, lampc[0], lampc[1], 45 * sc, hexlin('#FFA650'), 0.12)
    paste_rgba(hdr, lcol, lal, lx0, ly0)
    add_mask_hdr(hdr, lem, lx0, ly0, np.ones(3, np.float32), 1.0) if False else None
    h_, w_ = lal.shape
    xa, ya, xb, yb = max(0, lx0), max(0, ly0), min(W, lx0 + w_), min(H, ly0 + h_)
    hdr[ya:yb, xa:xb] += lem[ya - ly0:yb - ly0, xa - lx0:xb - lx0]
    bubble(hdr, lampc[0], lampc[1] + 4 * sc, 98 * sc, sc, amp=1.0, warm=1.0)
    # ---- kingfisher gliding from the window toward the page, wrapped in a film of silver air
    rimp = np.array([935.0, 772.0]) * sc
    bcol, bal, Mb, binf = kingfisher(200 * sc, angle_deg=BIRD_ANG, wing='folded', ss=3 if sc < 1 else 2, glow=0.6)
    anc = np.array([0.40, -0.04]) @ Mb[:, :2].T + Mb[:, 2]
    bx0, by0 = int(rimp[0] - anc[0]), int(rimp[1] - anc[1])
    paste_rgba(hdr, bcol * 0.55, bal, bx0, by0)
    k3 = max(3, int(5 * sc) | 1)
    er = cv2.erode(bal, np.ones((k3, k3), np.float32))
    edge = np.clip(bal - er, 0, 1)
    add_mask_hdr(hdr, cv2.GaussianBlur(edge, (0, 0), 1.2 * sc + 0.3), bx0, by0, MOONC, 0.40)
    add_mask_hdr(hdr, cv2.GaussianBlur(bal, (0, 0), 7 * sc + 1) * (1 - bal), bx0, by0, MOONC, 0.05)
    cnts, _ = cv2.findContours((bal > 0.5).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if cnts:
        cpts = max(cnts, key=len)[:, 0, :]
        for k in rng.choice(len(cpts), 40, replace=False):
            px_, py_ = cpts[k] + np.array([bx0, by0])
            bubble(hdr, px_, py_, rng.uniform(1.6, 4.5) * sc + 0.6, sc, amp=0.9)
    # bubble wake streaming back toward the window, drifting up
    tp = np.array(binf['tail'], np.float64) + np.array([bx0, by0]) if 'tail' in binf else rimp - np.array([90, -20]) * sc
    x_, y_ = tp
    for k in range(34):
        x_ -= rng.uniform(6, 13) * sc; y_ += rng.uniform(-6, 2) * sc + 1.5 * sc
        bubble(hdr, x_ + rng.normal(0, 5) * sc, y_ - k * rng.uniform(0.0, 2.2) * sc, rng.uniform(1.4, 5.5) * sc + 0.5, sc, amp=0.75)
    for k in range(16):
        y2 = rimp[1] - (20 + 26 * k) * sc; x2 = rimp[0] - 30 * sc + math.sin(k * 0.8) * 7 * sc
        bubble(hdr, x2, y2, rng.uniform(1.8, 5.0) * sc + 0.5, sc, amp=0.6)
    # ---- near particles / bokeh
    for i in range(14):
        bokeh(hdr, rng.uniform(0, W), rng.uniform(0, H), rng.uniform(6, 20) * sc, hexlin('#BFE6EE'), amp=0.012, rim=0.4)
    for i in range(120):
        add_gauss(hdr, rng.uniform(0, W), rng.uniform(0, H), rng.uniform(0.8, 1.6) * sc + 0.3, hexlin('#D8F0F4'), rng.uniform(0.05, 0.15))
    return hdr, dict(main=main, Hm=Hm, Hp=Hp, quad=quad, lampc=lampc, rimp=rimp, nodep=nodep, holes=holes, fn=fn, up1=up1, cN=cN, Rt=Rt)

if __name__ == '__main__':
    which = sys.argv[1]; sc = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
    t0 = time.time()
    rng = np.random.default_rng(88)
    if which == 'bg':
        hdr, info = world(sc, rng)
        disp = finish(bloom(hdr, 0.6), bg_top='#03100F', bg_bot='#020A0B', vignette=0.3, seed=8)
        save(disp, 'out/F8bg_prev.png')
    if which == 'F8raw':
        hdr, inf = f8(sc)
        disp = finish(bloom(hdr, 0.7), bg_top='#03100F', bg_bot='#020A0B', vignette=0.3, seed=8)
        save(disp, 'out/F8raw_%s.png' % ('full' if sc >= 1 else 'prev'))
    if which == 'F8':
        from core import callout, subtitle, tag, over, font, SANS_R, to_u8
        from frames2 import overlay_img
        from PIL import Image
        hdr, inf = f8(sc)
        disp = finish(bloom(hdr, 0.7), bg_top='#03100F', bg_bot='#020A0B', vignette=0.3, seed=8)
        disp = subtitle(disp, '顺着实体找到它的 Wiki，读整理好的知识', scale=sc)
        img, dr = overlay_img(disp.shape[1], disp.shape[0])
        S_ = lambda x, y: (x * sc, y * sc)
        def callout2(p, q, lines, anchor='lm'):
            callout(dr, tuple(p), q, lines[0], scale=sc, anchor=anchor)
            f = font(SANS_R, 22 * sc); off = 8 * sc if anchor[0] == 'l' else -8 * sc
            for k, ln in enumerate(lines[1:]):
                dr.text((q[0] + off, q[1] + (k + 1) * 31 * sc), ln, font=f, fill=(255, 255, 255, 200), anchor=anchor)
        Hm, Hp = inf['Hm'], inf['Hp']
        hole = hpt(Hm, inf['holes'][5]['c'])
        callout2(hole, S_(60, 292), ['玄奘这节藕的横断面 = 圆窗', '每个孔里一页 Wiki（呼应第一章的窟窗）'])
        callout2(hpt(Hp, (430, 420)), S_(1240, 806), ['推进去，页面展开：回答要用的那句亮起来'])
        callout2(inf['lampc'] + np.array([-62, -58]) * sc, S_(902, 96), ['马灯 = 大模型：暖光扫过页面，读出要用的句子'], anchor='rm')
        up = inf['up1']; k_ = int(np.argmin(np.abs(up[:, 1] - 150 * sc)))
        callout2(up[k_], S_(1585, 112), ['藕断丝连：脚注里抽出一根藕丝', '下一拍顺着它回到 #02、#07'])
        callout2(inf['nodep'], S_(60, 902), ['藕节相连：水面上分开的叶，水下是同一张网', '茎秆像柱子，退进雾里'])
        callout2(inf['rimp'] + np.array([12, -6]) * sc, S_(1000, 878), ['翠鸟带路，身上裹着一层银色气泡'])
        disp = over(disp, img)
        disp = tag(disp, 'F8 · 0:54', '莲根殿堂 —— 藕孔里的 Wiki', scale=sc)
        save(disp, 'out/F8_%s.png' % ('full' if sc >= 1 else 'prev'))
        if sc >= 1:
            Image.fromarray(to_u8(disp)).save('out/old/ch2_F8.jpg', quality=92)
    print('done %.1fs' % (time.time() - t0))
