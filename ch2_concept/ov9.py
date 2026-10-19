"""ov9 - depth-tested overlays for the v9 underwater frames: particles, eelgrass, root hairs, snails, bubbles, silk threads, lantern."""
import math, numpy as np, cv2
from PIL import Image, ImageDraw
from core import *
from uw9 import *
from uw9r import nz, tsamp, CYAN, GREEN, GOLD, WARM, SILVER
from scipy_free import catmull

def fog_at(tr, d):
    """in-scatter accumulated from the camera to distance d along every pixel ray (full res)"""
    edges, fx = tr['fro']; H, W = tr['T'].shape
    d = float(np.clip(d, 0, edges[-1])); k = int(np.clip(np.searchsorted(edges, d) - 1, 0, len(edges) - 2))
    w = (d - edges[k]) / max(edges[k + 1] - edges[k], 1e-6)
    return cv2.resize(fx[k] * (1 - w) + fx[k + 1] * w, (W, H), interpolation=cv2.INTER_LINEAR)

def comp(hdr, tr, a, col, d, emis=None, fog=None):
    """composite a layer at camera distance d: alpha a (H,W), linear colour col (H,W,3) (unattenuated)"""
    vis = (tr['Tc'] > d - 0.02).astype(np.float32)
    a = a * vis
    if fog is None: fog = fog_at(tr, d)
    Tm = np.exp(-SIG_T * d)[None, None]
    hdr[:] = hdr * (1 - a[..., None]) + (col * Tm + fog) * a[..., None]
    if emis is not None: hdr += emis * (Tm ** 0.5) * vis[..., None]

def light_at(P, ctx):
    can, LM = ctx['can'], ctx['LM']
    P = np.atleast_2d(P); y = P[:, 1]
    du = np.clip(YS - y, 0, None) / LW[1]
    vis = can.vis(P[:, 0] + LW[0] * du, P[:, 2] + LW[2] * du)
    sh = LM.shadow(P, None)
    Tl = np.exp(-SIG_T[None] * du[:, None])
    return MOON_E[None] * P_['moon'] * (vis * sh)[:, None] * Tl, vis * sh

# ---------------------------------------------------------------- marine snow / motes
def particles(hdr, cam, tr, ctx, rng, n=1400, dmax=11.0, near_bokeh=True, amp=1.0, shaft_pts=None):
    H, W = hdr.shape[:2]; sc = W / 1920
    sx = rng.uniform(0, W, n); sy = rng.uniform(0, H, n)
    d = dmax * rng.uniform(0.02, 1, n) ** (1 / 3)
    D = cam.ray(sx, sy); P = cam.pos[None] + D * d[:, None]
    if shaft_pts is not None:
        P = np.vstack([P, shaft_pts]); 
    sx, sy, z = cam.project(P); d = np.linalg.norm(P - cam.pos[None], axis=1)
    ok = (z > 0.3) & (sx > -20) & (sx < W + 20) & (sy > -20) & (sy < H + 20) & (P[:, 1] > 0.02) & (P[:, 1] < YS - 0.05)
    P, sx, sy, d = P[ok], sx[ok], sy[ok], d[ok]
    L, v = light_at(P, ctx)
    Tc = tr['Tc']
    for i in np.argsort(-d):
        xi, yi = int(np.clip(sx[i], 0, W - 1)), int(np.clip(sy[i], 0, H - 1))
        if Tc[yi, xi] < d[i]: continue
        tm = np.exp(-SIG_T * d[i])
        b = (L[i] * 0.35 + AMB_TOP * P_['amb'] * 0.6) * tm * amp * (0.4 + 0.6 * rng.random())
        size = 0.004 * cam.F / d[i]
        if near_bokeh and size > 2.2 * sc:
            from frames import bokeh
            bokeh(hdr, sx[i], sy[i], size * 1.6, hexlin('#CFE8E0') * b.mean() * 4, amp=0.10, rim=0.45)
        else:
            add_gauss(hdr, sx[i], sy[i], max(0.55 * sc, size * 0.6), hexlin('#E8F2EA'), amp=float(b.mean()) * 6 * (1 + 2.5 * v[i]))

# ---------------------------------------------------------------- eelgrass ribbons
def eelgrass(hdr, cam, tr, ctx, clumps, rng, ss=2):
    H, W = hdr.shape[:2]
    blades = []
    for (x, z, n, hmax) in clumps:
        for k in range(n):
            b = np.array([x + rng.normal(0, 0.12), 0.0, z + rng.normal(0, 0.12)])
            h = rng.uniform(0.55, 1.0) * hmax; w = rng.uniform(0.010, 0.018)
            lean = np.array([rng.normal(0, 0.35), 0, rng.normal(0, 0.35)]); ph = rng.uniform(0, 6.28)
            s = np.linspace(0, 1, 24)[:, None]
            sway = np.stack([np.sin(s[:, 0] * 3 + ph) * 0.12, np.zeros(24), np.cos(s[:, 0] * 2.5 + ph) * 0.10], -1)
            pts = b[None] + np.array([0, 1, 0])[None] * (s * h) + lean[None] * (s ** 2) * h * 0.6 + sway * s * h * 0.5
            blades.append((pts, w, np.linalg.norm(pts[len(pts) // 2] - cam.pos)))
    blades.sort(key=lambda b: -b[2])
    for pts, w, dmid in blades:
        sx, sy, z = cam.project(pts)
        if (z < 0.2).any(): continue
        tg = np.gradient(pts, axis=0); vd = nz(pts - cam.pos[None])
        side = nz(np.cross(tg, vd))
        wv = w * (1 - 0.75 * np.linspace(0, 1, len(pts)) ** 2)[:, None]
        e1 = pts + side * wv; e2 = pts - side * wv
        x1, y1, _ = cam.project(e1); x2, y2, _ = cam.project(e2)
        poly = np.concatenate([np.stack([x1, y1], -1), np.stack([x2, y2], -1)[::-1]])
        x0, y0 = int(max(0, poly[:, 0].min() - 3)), int(max(0, poly[:, 1].min() - 3))
        xa, ya = int(min(W, poly[:, 0].max() + 4)), int(min(H, poly[:, 1].max() + 4))
        if x0 >= xa or y0 >= ya: continue
        m = np.zeros(((ya - y0) * ss, (xa - x0) * ss), np.uint8)
        cv2.fillPoly(m, [np.round((poly - [x0, y0]) * ss * 4).astype(np.int32)], 255, cv2.LINE_AA, 2)
        a = cv2.resize(m.astype(np.float32) / 255, (xa - x0, ya - y0), interpolation=cv2.INTER_AREA)
        # colour: dark base, translucent backlit top, mid-rib
        yy = np.linspace(0, 1, ya - y0)[:, None] * np.ones((1, xa - x0))
        top_y, bot_y = sy.min(), sy.max()
        t = np.clip(((np.arange(y0, ya)[:, None] - bot_y) / min(-1.0, top_y - bot_y)), 0, 1) * np.ones((1, xa - x0))
        L, v = light_at(pts[-6:], ctx)
        col = hexlin('#1C3520')[None, None] * (0.6 + 0.4 * t[..., None]) * (AMB_TOP * P_['amb'] * 1.6)[None, None] \
            + hexlin('#6E9A44')[None, None] * (t[..., None] ** 1.8) * (0.03 + 0.10 * L.mean(0)[None, None])
        sub = dict(Tc=tr['Tc'][y0:ya, x0:xa], fro=None)
        vis = (tr['Tc'][y0:ya, x0:xa] > dmid - 0.3).astype(np.float32)
        a = a * vis * 0.96
        tm = np.exp(-SIG_T * dmid)[None, None]
        fog = tr['fogN'][y0:ya, x0:xa] * min(1.0, dmid / tr['fogN_d'])
        hdr[y0:ya, x0:xa] = hdr[y0:ya, x0:xa] * (1 - a[..., None]) + (col * tm + fog) * a[..., None]

# ---------------------------------------------------------------- root hairs at the nodes
def root_hairs(hdr, cam, tr, ctx, segs, rng, dmax=11.0, ss=2):
    H, W = hdr.shape[:2]; sc = W / 1920
    lay = np.zeros((H, W), np.float32); dep = np.full((H, W), np.inf, np.float32)
    for g in segs:
        d = np.linalg.norm(g['K'] - cam.pos)
        if d > dmax: continue
        sx, sy, z = cam.project(g['K'][None])
        if z[0] < 0.3 or not (-200 < sx[0] < W + 200 and -200 < sy[0] < H + 200): continue
        m = np.zeros((H, W), np.uint8)
        for k in range(int(26 if d < 6 else 16)):
            a = rng.uniform(0, 2 * np.pi); el = rng.uniform(-1.2, 0.1)
            dirv = np.array([math.cos(a) * math.cos(el), math.sin(el), math.sin(a) * math.cos(el)])
            p0 = g['K'] + dirv * g['rk'] * 0.95
            L = rng.uniform(0.10, 0.28)
            pts = [p0]
            for j in range(6):
                dirv = nz(dirv + np.array([rng.normal(0, 0.3), -0.35, rng.normal(0, 0.3)]))
                p = pts[-1] + dirv * L / 6; p[1] = max(p[1], 0.0); pts.append(p)
            X, Yy, _ = cam.project(np.array(pts))
            cv2.polylines(m, [np.round(np.stack([X, Yy], -1) * 4).astype(np.int32)], False, 255, max(1, int(1.1 * sc * 6 / max(d, 1))), cv2.LINE_AA, 2)
        mm = m.astype(np.float32) / 255 * 0.85
        upd = (mm > 0) & (tr['Tc'] > d - g['rk'] * 1.5)
        lay[upd] = np.maximum(lay[upd], mm[upd]); dep[upd] = np.minimum(dep[upd], d)
    sel = lay > 0
    if not sel.any(): return
    dd = np.where(sel, dep, 0)
    col = hexlin('#3B2A1A') * (AMB_TOP * P_['amb'] * 1.5)
    Tm = np.exp(-SIG_T[None, None] * dd[..., None])
    fog = tr['fogN'] * np.clip(dd / tr['fogN_d'], 0, 1)[..., None]
    hdr[:] = hdr * (1 - lay[..., None]) + (col[None, None] * Tm + fog) * lay[..., None]

# ---------------------------------------------------------------- snails (田螺) on mud / roots
def snail_sprite(px, seed=0):
    S = int(px * 3); img = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    rng = np.random.default_rng(seed)
    c = (S * 0.5, S * 0.62)
    d.ellipse((S * 0.18, S * 0.30, S * 0.82, S * 0.92), fill=(70, 62, 40, 255))
    for k in range(4):
        r = S * (0.30 - 0.065 * k); cy = c[1] - S * 0.12 * k
        d.ellipse((c[0] - r, cy - r * 0.9, c[0] + r, cy + r * 0.9), fill=(int(90 - 8 * k), int(82 - 6 * k), 50, 255), outline=(40, 34, 22, 255), width=max(1, S // 40))
    d.ellipse((S * 0.30, S * 0.36, S * 0.40, S * 0.44), fill=(170, 160, 120, 200))
    d.pieslice((S * 0.12, S * 0.62, S * 0.62, S * 0.98), 200, 340, fill=(30, 26, 18, 230))
    a = np.asarray(img.resize((int(px), int(px)), Image.LANCZOS)).astype(np.float32) / 255
    return a[..., :3] ** 2.2, a[..., 3]

def snails(hdr, cam, tr, ctx, pts, rng):
    H, W = hdr.shape[:2]
    for i, p in enumerate(pts):
        p = np.asarray(p, float); d = np.linalg.norm(p - cam.pos)
        sx, sy, z = cam.project(p[None]); 
        if z[0] < 0.3: continue
        px = max(6, 0.06 * cam.F / d)
        col, al = snail_sprite(px, seed=i)
        x0, y0 = int(sx[0] - px / 2), int(sy[0] - px * 0.8)
        h, w = al.shape
        xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
        if xa >= xb or ya >= yb: continue
        a = al[ya - y0:yb - y0, xa - x0:xb - x0] * (tr['Tc'][ya:yb, xa:xb] > d - 0.1)
        L, v = light_at(p[None] + np.array([[0, 0.05, 0]]), ctx)
        lit = (L[0] * 0.35 + AMB_TOP * P_['amb'] * 1.4)
        c = col[ya - y0:yb - y0, xa - x0:xb - x0] * lit[None, None] * np.exp(-SIG_T * d)[None, None] + tr['fogN'][ya:yb, xa:xb] * min(1, d / tr['fogN_d'])
        hdr[ya:yb, xa:xb] = hdr[ya:yb, xa:xb] * (1 - a[..., None]) + c * a[..., None]

# ---------------------------------------------------------------- bubbles
def bubble_trail(hdr, cam, tr, base, n, rng, rise=1.6, rmax=0.012, amp=1.0):
    H, W = hdr.shape[:2]
    for k in range(n):
        y = base[1] + rise * (k / n) ** 1.3 + rng.normal(0, 0.02)
        p = np.array([base[0] + 0.02 * math.sin(k * 1.7) + rng.normal(0, 0.008), y, base[2] + 0.02 * math.cos(k * 1.3)])
        d = np.linalg.norm(p - cam.pos); sx, sy, z = cam.project(p[None])
        if z[0] < 0.2: continue
        xi, yi = int(np.clip(sx[0], 0, W - 1)), int(np.clip(sy[0], 0, H - 1))
        if tr['Tc'][yi, xi] < d: continue
        R = max(0.7, rmax * (0.5 + 0.5 * k / n) * cam.F / d)
        from hero8 import bubble
        bubble(hdr, sx[0], sy[0], R, W / 1920, amp=amp * float(np.exp(-SIG_T * d).mean()) * 2.0)

# ---------------------------------------------------------------- silk threads (3D, depth tested, glowing)
def silk(hdr, cam, tr, pts3, col, amp=1.0, w=1.2, glint=0, rng=None, n=400, fade_far=None):
    H, W = hdr.shape[:2]; sc = W / 1920
    P = catmull(np.asarray(pts3, np.float64), n)
    sx, sy, z = cam.project(P); d = np.linalg.norm(P - cam.pos[None], axis=1)
    ok = (z > 0.1)
    xi = np.clip(np.round(sx).astype(int), 0, W - 1); yi = np.clip(np.round(sy).astype(int), 0, H - 1)
    vis = ok & (tr['Tc'][yi, xi] > d - 0.08) & (sx >= -50) & (sx < W + 50) & (sy >= -50) & (sy < H + 50)
    m = np.zeros((H * 2, W * 2), np.float32)
    att = np.exp(-SIG_T.mean() * d * 0.8)
    run = []
    for i in range(len(P)):
        if vis[i]: run.append(i)
        if (not vis[i] or i == len(P) - 1) and len(run) > 1:
            q = np.stack([sx[run], sy[run]], -1) * 2 * 4
            for a, b, j in zip(q[:-1], q[1:], run[:-1]):
                cv2.line(m, tuple(np.round(a).astype(int)), tuple(np.round(b).astype(int)), float(att[j]), max(1, int(w * sc * 2 + 0.5)), cv2.LINE_AA, 2)
            run = []
        elif not vis[i]: run = []
    m = cv2.resize(m, (W, H), interpolation=cv2.INTER_AREA)
    hdr += col * (m * 0.5 * amp)[..., None]
    hdr += col * (cv2.GaussianBlur(m, (0, 0), 3 * sc + 0.5) * 0.25 * amp)[..., None]
    if glint and rng is not None:
        idx = np.nonzero(vis)[0]
        if idx.size:
            for k in rng.choice(idx, min(glint, idx.size), replace=False):
                add_star_sprite(hdr, sx[k], sy[k], col, amp=0.30 * amp * att[k], core=0.8 * sc + 0.3, halo=5 * sc, spikes=0.15, spike_len=14 * sc)
    return P, sx, sy, vis

# ---------------------------------------------------------------- the lantern (马灯) in its air bubble
def lantern3d(hdr, cam, tr, pos, height_m=0.36, amp=1.0, bubble_r=1.25):
    from hero8 import lantern, bubble
    from frames2 import paste_rgba
    H, W = hdr.shape[:2]; sc = W / 1920
    d = np.linalg.norm(np.asarray(pos) - cam.pos); sx, sy, z = cam.project(np.asarray(pos, float)[None])
    Hl = height_m * cam.F / d
    col, al, em, cen = lantern(Hl)
    x0, y0 = int(sx[0] - cen[0]), int(sy[0] - cen[1])
    tm = float(np.exp(-SIG_T * d).mean())
    paste_rgba(hdr, col * (0.6 + 0.4 * tm), al, x0, y0)
    h, w = al.shape
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xa < xb and ya < yb:
        hdr[ya:yb, xa:xb] += em[ya - y0:yb - y0, xa - x0:xb - x0] * amp
    add_gauss(hdr, sx[0], sy[0], 0.09 * cam.F / d, WARM, amp=0.9 * amp)
    add_gauss(hdr, sx[0], sy[0], 0.35 * cam.F / d, WARM, amp=0.10 * amp)
    bubble(hdr, sx[0], sy[0] + Hl * 0.06, Hl * bubble_r * 0.62, sc, amp=0.9, warm=0.6)
    return sx[0], sy[0], Hl
