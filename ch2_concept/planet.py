import numpy as np, cv2, math
from PIL import Image, ImageDraw
from core import *

def make_text_strip(text, reps=2, size=84, spec=SERIF, tracking=0.10, Ht=None):
    f = font(spec, size)
    chars = list(text)
    adv = [f.getlength(c) + tracking * size for c in chars]
    unit = sum(adv)
    Wt = int(round(unit * reps)); Ht = Ht or int(size * 1.75)
    img = Image.new('L', (Wt, Ht), 0); dr = ImageDraw.Draw(img)
    for k in range(reps):
        x = k * unit
        for c, a in zip(chars, adv):
            dr.text((x + tracking * size / 2, Ht / 2 + size * 0.04), c, font=f, fill=255, anchor='lm')
            x += a
    band = Image.new('L', (Wt, Ht), 0); db = ImageDraw.Draw(band)
    db.rectangle((0, 2, Wt, 4), fill=170); db.rectangle((0, Ht - 5, Wt, Ht - 3), fill=170)
    for x in range(0, Wt, 22):
        db.rectangle((x, 8, x + 2, 10), fill=100); db.rectangle((x, Ht - 11, x + 2, Ht - 9), fill=100)
    return np.asarray(img, np.float32) / 255.0, np.asarray(band, np.float32) / 255.0

def ring_frame(cam, P, elev_deg, roll_deg=0.0):
    """ring plane normal so that the camera sees the ring from elev_deg above its plane"""
    d = norm(np.asarray(P, float) - cam.pos)
    up = norm(cam.u - (cam.u @ d) * d)
    e = math.radians(elev_deg)
    n = norm(math.cos(e) * up - math.sin(e) * d)
    if roll_deg:
        a = math.radians(roll_deg); k = d
        n = n * math.cos(a) + np.cross(k, n) * math.sin(a) + k * (k @ n) * (1 - math.cos(a))
    toC = cam.pos - np.asarray(P, float)
    e1 = norm(toC - (toC @ n) * n)
    e2 = np.cross(n, e1)
    rr = cam.r - (cam.r @ n) * n
    if e2 @ rr < 0: e2 = -e2
    return n, e1, e2

def moonstone(N):
    x, y, z = N[..., 0], N[..., 1], N[..., 2]
    w1 = np.sin(3.1 * x + 1.7 * np.sin(2.3 * y + 0.5) + 1.3 * np.sin(4.1 * z + 1.1))
    w2 = np.sin(7.3 * y + 2.1 * np.sin(5.1 * x + 0.2) + 0.9 * np.sin(6.7 * z))
    w3 = np.sin(13.0 * z + 3.0 * w1 + 2.0 * np.sin(11.0 * x))
    bands = 0.5 + 0.5 * np.sin(4.2 * (y + 0.28 * w1 + 0.12 * w2) + 0.25 * w3)
    veil = 0.5 + 0.5 * np.sin(2.0 * x + 1.5 * w2 + 0.8 * z)
    return bands, veil

def render_planet(hdr, cam, P, Rp, Lb, Lcol='#FFE9D0', rim_col='#ECE6FF', ring=None, ss=2, halo=0.55,
                  halo_amp=0.5, bright=1.0, fill_dir=None, fill_amp=0.06, tex_rot=None, extra=None):
    H, W = hdr.shape[:2]
    P = np.asarray(P, np.float64)
    px, py, pz = cam.project(P[None]); px, py, pz = float(px[0]), float(py[0]), float(pz[0])
    dist = np.linalg.norm(P - cam.pos)
    rpx = cam.F * math.tan(math.asin(min(0.999, Rp / dist)))
    ext = rpx * (1.0 + 4.0 * halo) * 1.05
    if ring is not None: ext = max(ext, cam.F * ring['r_out'] / max(pz - ring['r_out'], 0.05) * 1.1)
    x0, x1 = int(max(0, px - ext - 4)), int(min(W, px + ext + 4)); y0, y1 = int(max(0, py - ext - 4)), int(min(H, py + ext + 4))
    if x0 >= x1 or y0 >= y1: return dict(px=px, py=py, rpx=rpx)
    xs = (np.arange(x0 * ss, x1 * ss) + 0.5) / ss; ys = (np.arange(y0 * ss, y1 * ss) + 0.5) / ss
    XX, YY = np.meshgrid(xs, ys)
    d = cam.ray(XX, YY)
    oc = cam.pos - P
    b = d @ oc; c = oc @ oc - Rp * Rp; disc = b * b - c
    hit = disc > 0
    t = np.where(hit, -b - np.sqrt(np.maximum(disc, 0)), np.inf)
    Q = cam.pos + d * np.where(hit, t, 0)[..., None]
    N = (Q - P) / Rp
    Nt = N @ tex_rot if tex_rot is not None else N
    Lb = norm(Lb); V = -d
    ndl = (N * Lb).sum(-1); ndv = np.clip((N * V).sum(-1), 0, 1)
    bands, veil = moonstone(Nt)
    alb = (hexlin('#B9B1E6') * (1 - bands[..., None]) + hexlin('#ECE6FF') * bands[..., None]) * (0.8 + 0.2 * veil[..., None])
    diff = np.clip(ndl, 0, 1) ** 0.85
    wrap = np.clip((ndl + 0.3) / 1.3, 0, 1) ** 2
    rim = (1 - ndv) ** 3.2
    fd = norm(fill_dir) if fill_dir is not None else norm(cam.r * -0.6 + cam.u * 0.4 - cam.f * 0.7)
    fill = np.clip((N * fd).sum(-1), 0, 1)
    sheen = np.exp(-((ndv - 0.5) / 0.2) ** 2) * (0.4 + 0.6 * veil)
    col = alb * (diff[..., None] * hexlin(Lcol) * 1.6 + fill[..., None] * fill_amp + 0.012)
    col += rim[..., None] * hexlin(rim_col) * (0.03 + 1.5 * wrap[..., None] ** 1.5)
    col += sheen[..., None] * hexlin('#9FC2FF') * 0.05 * (0.3 + wrap[..., None])
    col *= bright
    a_p = hit.astype(np.float32)
    Cpm = (col * a_p[..., None]).astype(np.float32)
    # halo / atmosphere outside the limb
    q = np.sqrt(np.maximum(oc @ oc - b * b, 0))
    cp = cam.pos + d * (-b)[..., None]
    side = (norm(cp - P) * Lb).sum(-1)
    side = np.clip(side * 0.5 + 0.5, 0, 1) ** 3.0
    g = np.where(q >= Rp, np.exp(-(q - Rp) / (0.07 * Rp)) * 0.7 + np.exp(-(q - Rp) / (halo * Rp)) * 0.3, 0)
    win = 1 - smoothstep(Rp * (1 + 2.0 * halo), Rp * (1 + 3.8 * halo), q)
    g = g * win * (0.15 + 0.85 * side) * halo_amp * bright
    Cpm += g[..., None].astype(np.float32) * hexlin(rim_col)
    A = a_p.copy()
    info = dict(px=px, py=py, rpx=rpx)
    if ring is not None:
        n, e1, e2 = ring['n'], ring['e1'], ring['e2']
        den = d @ n
        tr = ((P - cam.pos) @ n) / np.where(np.abs(den) < 1e-6, 1e-6, den)
        Qr = cam.pos + d * tr[..., None]
        v = Qr - P
        rho = np.linalg.norm(v, axis=-1)
        r_in, r_out = ring['r_in'], ring['r_out']
        m = (tr > 0) & (rho >= r_in) & (rho <= r_out) & (tr < t)
        phi = np.arctan2(v @ e2, v @ e1)
        glyph, band = ring['tex']
        Ht, Wt = glyph.shape
        u = ((phi / (2 * np.pi) + ring.get('phase', 0.0)) % 1.0) * Wt
        vv = (rho - r_in) / (r_out - r_in) * (Ht - 1)
        mx = u.astype(np.float32); my = vv.astype(np.float32)
        gs = cv2.remap(glyph, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        bs = cv2.remap(band, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        fb = ((v / np.maximum(rho, 1e-6)[..., None]) @ e1)
        fac = ring.get('back', 0.4) + (1 - ring.get('back', 0.4)) * smoothstep(-0.3, 0.3, fb)
        fade = ring.get('fade', None)
        if fade is not None: fac = fac * fade(phi)
        gsm = np.where(m, gs * fac, 0).astype(np.float32); bsm = np.where(m, bs * fac, 0).astype(np.float32)
        em = gsm[..., None] * hexlin(ring.get('col', '#FFF2D8')) * ring.get('amp', 2.0) + bsm[..., None] * hexlin('#CFC6FF') * ring.get('band_amp', 0.5)
        ar = np.clip(gsm * 0.55 + bsm * 0.2, 0, 1)
        Cpm = em.astype(np.float32) + Cpm * (1 - ar[..., None])
        A = 1 - (1 - ar) * (1 - A)
    if ss > 1:
        w, h = x1 - x0, y1 - y0
        Cpm = cv2.resize(Cpm, (w, h), interpolation=cv2.INTER_AREA)
        A = cv2.resize(A.astype(np.float32), (w, h), interpolation=cv2.INTER_AREA)
    reg = hdr[y0:y1, x0:x1]
    hdr[y0:y1, x0:x1] = reg * (1 - A[..., None]) + Cpm
    return info
