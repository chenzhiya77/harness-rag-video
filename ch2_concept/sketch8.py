"""sketch8 - flat 'grey-box' composition sketches for 44-49.5 s, rendered straight from the m8 motion model
(previz terrain + leaves, moon 15 deg / az 26, 玄奘 standing leaf, bird + gold trail).  Used by curve8.py / layout8.py."""
import json, math, numpy as np
from PIL import Image, ImageDraw, ImageFont
import m8
from m8 import Cam, bird_pos, leaf_top, tau, LEAF_H, EL_M, MOON_D, sl2world, world2sl

ROOT = '/data/harness-rag-opening/public/ch2previz/'
_D = json.load(open(ROOT + 'scene.json')); MU = _D['m_per_u']
_N = _D['grid']['N']; _gx = np.array(_D['grid']['x']) * MU; _gz = np.array(_D['grid']['z']) * MU
_h = np.fromfile(ROOT + 'terrain_h.bin', dtype=np.float32).reshape(_N, _N) * MU; _ix = np.arange(_N)
def terrain(x, z):
    fx = np.clip(np.interp(x, _gx, _ix), 0, _N - 1.001); fz = np.clip(np.interp(z, _gz, _ix), 0, _N - 1.001)
    i = fz.astype(int); j = fx.astype(int); a = fx - j; b = fz - i
    return _h[i, j] * (1 - a) * (1 - b) + _h[i, j + 1] * a * (1 - b) + _h[i + 1, j] * (1 - a) * b + _h[i + 1, j + 1] * a * b
_L = _D['leaves']; LX, LZ = np.array(_L['x']) * MU, np.array(_L['z']) * MU
LS, LL = world2sl(LX, LZ); LR = np.array(_L['r']) * MU; LENT = np.array(_L['ent'])
XZ = int(np.argmin(np.hypot(LX, LZ)))                         # 玄奘 = the leaf at T_W
_F = np.array(_D['fire']) * MU; FIRE = np.array([*world2sl(_F[0], _F[2]), _F[1] + 0.4])
def skyline(c, phis):
    """per bearing (deg, right of s): skyline elevation (deg) and distance to the shore (m) from the camera"""
    r = np.geomspace(0.5, 1500, 2600); el = np.zeros(len(phis)); shore = np.zeros(len(phis))
    for k, ph in enumerate(phis):
        a = math.radians(ph); s = c.pos[0] + r * math.cos(a); l = c.pos[1] + r * math.sin(a)
        x, z = sl2world(s, l); hh = terrain(x, z)
        el[k] = np.degrees(np.arctan2(hh - c.pos[2], r)).max(); i = np.argmax(hh > 0.02); shore[k] = r[i] if hh[i] > 0.02 else 1e4
    return el, shore

def hexc(h): h = h.lstrip('#'); return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float) / 255
SKY_T, SKY_H = hexc('#050817'), hexc('#2A3868'); DUNE = hexc('#171A30'); DUNE_RIM = hexc('#3A3550')
WATER_N, WATER_F = hexc('#0A2630'), hexc('#123A48'); LEAF = hexc('#1E4636'); LEAF_E = hexc('#4E8C6C')
CYAN, GOLD, MOONC, FIREC, ORANGE = hexc('#7FE3FF'), hexc('#FFD27A'), hexc('#EEF3FF'), hexc('#FFB04D'), hexc('#FF9A4A')

def _labels(dr, c, W, H, label, font, small):
    if label and font:
        dr.rounded_rectangle([6, 6, 6 + font.getlength(label) + 14, 6 + font.size + 10], 6, fill=(11, 10, 28, 170))
        dr.text((13, 9), label, font=font, fill=(232, 230, 245, 255))
    if small:
        sub = '俯仰 %+.0f° · %.0f mm · %s %.1f m' % (c.pitch, m8.vf2mm(c.vf), '离水' if c.pos[2] >= 0 else '水下', abs(c.pos[2]))
        fs = small; w = fs.getlength(sub)
        dr.rounded_rectangle([6, H - fs.size - 16, 6 + w + 14, H - 6], 6, fill=(11, 10, 28, 170))
        dr.text((13, H - fs.size - 13), sub, font=fs, fill=(200, 198, 225, 255))

def _dirs(c, W, H):
    jj, ii = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    D = (c.f[None, None] + ((jj - W / 2) / c.F)[..., None] * c.r[None, None] - ((ii - H / 2) / c.F)[..., None] * c.u[None, None])
    return D / np.linalg.norm(D, axis=-1, keepdims=True)

def _fish(dr, c, t, col):
    B = bird_pos(np.array([t]))[0]; qb = c.proj(B)[0]
    if qb[2] < 0.15: return
    Bn = bird_pos(np.array([t + 0.05]))[0]; qn = c.proj(Bn)[0]; v = qn[:2] - qb[:2]; nv = np.linalg.norm(v)
    u = v / nv if nv > 0.5 else np.array([1.0, 0.25]) / 1.03
    Lp = m8.FISH_L * c.F / qb[2]; n = np.array([-u[1], u[0]]); p = qb[:2]
    body = [p + u * Lp * 0.5, p + u * Lp * 0.2 + n * Lp * 0.13, p - u * Lp * 0.25 + n * Lp * 0.06, p - u * Lp * 0.32,
            p - u * Lp * 0.25 - n * Lp * 0.06, p + u * Lp * 0.2 - n * Lp * 0.13]
    tail = [p - u * Lp * 0.3, p - u * Lp * 0.52 + n * Lp * 0.14, p - u * Lp * 0.46, p - u * Lp * 0.52 - n * Lp * 0.14]
    dr.polygon([tuple(x) for x in tail], fill=col(GOLD, 220))
    dr.polygon([tuple(x) for x in body], fill=col(hexc('#47B8E0'), 255))
    dr.polygon([tuple(x) for x in (p + u * Lp * 0.35 - n * Lp * 0.05, p + u * Lp * 0.05 - n * Lp * 0.11, p - u * Lp * 0.2 - n * Lp * 0.04)],
               fill=col(ORANGE, 255))

def _cyl(dr, c, P0, P1, R, fill, n=2):
    q = c.proj(np.array([P0, P1]))
    if (q[:, 2] < 0.1).any(): return
    a, b = q[0, :2], q[1, :2]; d = b - a; L = np.linalg.norm(d)
    if L < 1e-6: return
    nrm = np.array([-d[1], d[0]]) / L; ra, rb = R * c.F / q[0, 2], R * c.F / q[1, 2]
    dr.polygon([tuple(a + nrm * ra), tuple(b + nrm * rb), tuple(b - nrm * rb), tuple(a - nrm * ra)], fill=fill)

def render_uw(c, t, W, H, label=None, font=None, small=None):
    """under water: Snell window, leaf silhouettes, stems as the hall's pillars, 玄奘's root + cut face, moon shafts, fish"""
    D = _dirs(c, W, H); dz = D[..., 2]; pz = c.pos[2]; dep = m8.DEPTH
    img = np.zeros((H, W, 3)); WAT = hexc('#0E3644'); WAT_D = hexc('#08202B')
    up = dz > 1e-4; dn = dz < -1e-4
    th = np.degrees(np.arccos(np.clip(dz, -1, 1)))                       # angle from straight up
    # water body (fog colour), a little brighter toward the surface
    img[:] = WAT_D * (1 - np.clip(dz * 0.5 + 0.5, 0, 1)[..., None]) + WAT * np.clip(dz * 0.5 + 0.5, 0, 1)[..., None]
    # surface from below
    rs = np.where(up, -pz / np.maximum(dz, 1e-4), 1e9); fog_s = np.exp(-rs / 9.0)
    win = up & (th < m8.SNELL)
    sa = np.clip(m8.NEFF * np.sin(np.radians(th)), 0, 1); el_air = 90 - np.degrees(np.arcsin(sa))
    sky = SKY_H * (1 - np.clip(el_air / 60, 0, 1)[..., None] ** 0.6) + SKY_T * np.clip(el_air / 60, 0, 1)[..., None] ** 0.6
    mang = np.degrees(np.arccos(np.clip(D @ m8.MOON_UW, -1, 1)))
    sky = sky * 1.5 + hexc('#9FB4E8')[None, None] * (0.55 * np.exp(-mang / 7.0) + 0.18 * np.exp(-mang / 22.0))[..., None]
    rim = np.exp(-((m8.SNELL - th) / 2.2) ** 2)[..., None] * hexc('#5C7AB0')[None, None] * 0.9
    tir = hexc('#103E4C') * 1.0
    surf = np.where(win[..., None], sky + rim, tir[None, None])
    img = np.where(up[..., None], surf * fog_s[..., None] + img * (1 - fog_s[..., None]), img)
    img[win & (mang < MOON_D * 0.42)] = MOONC
    # mud floor (warm grey-brown, ripples), fading into the water
    rm = np.where(dn, (pz + dep) / np.maximum(-dz, 1e-4), 1e9); fog_m = np.exp(-rm / 6.5)
    ms = c.pos[0] + rm * D[..., 0]; ml = c.pos[1] + rm * D[..., 1]
    rip = 0.5 + 0.5 * np.sin(ms * 7.0 + 1.3 * np.sin(ml * 1.7))
    mud = hexc('#5B4C42')[None, None] * (0.86 + 0.14 * rip[..., None])
    img = np.where(dn[..., None], mud * fog_m[..., None] + img * (1 - fog_m[..., None]), img)
    im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)); dr = ImageDraw.Draw(im, 'RGBA')
    col = lambda v, a=255: tuple(int(x * 255) for x in v) + (a,)
    fogc = lambda z: float(np.exp(-z / 8.0))
    # leaf silhouettes on the surface (玄奘 stands 1.05 m above it)
    dist = np.hypot(LS - c.pos[0], LL - c.pos[1]); ang = np.linspace(0, 2 * np.pi, 32, endpoint=False)
    for k in np.argsort(-dist):
        if dist[k] > 30: continue
        P = np.stack([LS[k] + LR[k] * np.cos(ang), LL[k] + LR[k] * np.sin(ang), np.zeros(ang.size)], -1)
        qq = c.proj(P)
        if (qq[:, 2] < 0.2).any(): continue
        xs, ys = qq[:, 0], qq[:, 1]
        if xs.max() < 0 or xs.min() > W or ys.max() < 0 or ys.min() > H: continue
        dr.polygon([tuple(p[:2]) for p in qq], fill=(6, 20, 22, int(215 * fogc(float(qq[:, 2].mean())) + 25)))
    # moon shafts through the leaf gaps (light travels toward -s, 36.4 deg down); the brightest lands on 玄奘's root
    Ld = np.array([-math.cos(math.radians(m8.EW)), 0.0, -math.sin(math.radians(m8.EW))])
    for (ss, ll, w, a) in ((m8.FACE[0] + 0.6, m8.FACE[1], 0.42, 46), (-5.5, -1.6, 0.3, 22), (-1.0, 1.4, 0.26, 18), (-8.0, 0.8, 0.3, 16)):
        end = np.array([ss, ll, -dep + 0.3]); k0 = -end[2] / Ld[2]; top = end - Ld * k0
        side = np.array([0.0, w, 0.0]); quad = np.array([top + side, end + side, end - side, top - side])
        qq = c.proj(quad)
        if (qq[:, 2] > 0.1).all(): dr.polygon([tuple(p[:2]) for p in qq], fill=(170, 195, 240, a))
    # stems = the hall's pillars (far -> near), 玄奘's stem in front
    for k in np.argsort(-dist):
        if dist[k] > 16 or k == XZ: continue
        P0 = np.array([LS[k], LL[k], 0.0]); P1 = np.array([LS[k] - 0.15, LL[k], -dep + 0.25])
        q = c.proj(np.array([P0, P1]))
        if (q[:, 2] < 0.15).any(): continue
        z = float(q[:, 2].mean()); a = int(235 * fogc(z))
        _cyl(dr, c, P0, P1, 0.035, (26, 62, 58, a))
    lit = float(np.clip((t - 52.55) / 0.5, 0, 1))
    # 玄奘: stem down to its root; the root lies on the mud with its cut face toward the camera
    ls_, ly_ = leaf_top(np.array([t])); top = np.array([*(float(ls_[0]) * m8.JD), 0.0])
    _cyl(dr, c, top, m8.STEM_BASE, 0.045, col(hexc('#3F8E80'), 255))
    ax_ = -m8.FACE_N; R = m8.FACE_R
    r0, r1 = m8.FACE, m8.FACE + ax_ * 2.6
    _cyl(dr, c, r1, r0, R, col(hexc('#8C7660'), 255))
    u1 = np.cross(ax_, [0, 0, 1.0]); u1 /= np.linalg.norm(u1); u2 = np.cross(ax_, u1)
    ring = np.array([m8.FACE + R * (math.cos(a) * u1 + math.sin(a) * u2) for a in np.linspace(0, 2 * np.pi, 48, endpoint=False)])
    qq = c.proj(ring)
    if (qq[:, 2] > 0.1).all() and float(np.dot(m8.FACE_N, c.pos - m8.FACE)) > 0:
        fc = hexc('#6E5A46') * (1 - lit) + hexc('#F2D59A') * lit
        dr.polygon([tuple(p[:2]) for p in qq], fill=col(fc, 255), outline=col(GOLD, int(90 + 160 * lit)))
        cx = c.proj(m8.FACE)[0]
        for j in range(8):                                                       # 8 chapter holes around the centre
            a = 2 * np.pi * j / 8; P = m8.FACE + 0.62 * R * (math.cos(a) * u1 + math.sin(a) * u2); q = c.proj(P)[0]
            rr = 0.075 * R * c.F / q[2] * 1.6
            hc = (255, 214, 140, int(60 + 195 * lit)) if j != 2 else (255, 236, 170, int(90 + 165 * lit))
            dr.ellipse([q[0] - rr, q[1] - rr, q[0] + rr, q[1] + rr], fill=hc)
        rr = 0.22 * R * c.F / cx[2]; dr.ellipse([cx[0] - rr, cx[1] - rr, cx[0] + rr, cx[1] + rr], fill=(255, 226, 160, int(70 + 185 * lit)))
    # 牵丝: two gold threads pull taut and rise toward #02 / #07 in the Snell window
    g = float(np.clip((t - 56.0) / 1.2, 0, 1))
    if g > 0:
        for dl, ds in ((-0.25, 1.4), (0.3, 2.3)):
            P0 = m8.FACE + np.array([0.02, dl * 0.4, 0.05]); P1 = np.array([P0[0] + ds, P0[1] + dl * 3, -0.05])
            P = np.array([P0 + (P1 - P0) * f for f in np.linspace(0, 0.25 + 0.75 * g, 30)]); q = c.proj(P)
            ok = q[:, 2] > 0.1
            dr.line([tuple(p[:2]) for p in q[ok]], fill=col(GOLD, 235), width=max(1, int(W / 300)))
    _fish(dr, c, t, col)
    _labels(dr, c, W, H, label, font, small)
    return im

def render(t, W=640, H=360, trail=True, label=None, font=None, small=None):
    c = Cam(t, W, H)
    if c.pos[2] < 0: return render_uw(c, t, W, H, label, font, small)
    jj, ii = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    D = (c.f[None, None] + ((jj - W / 2) / c.F)[..., None] * c.r[None, None] - ((ii - H / 2) / c.F)[..., None] * c.u[None, None])
    D /= np.linalg.norm(D, axis=-1, keepdims=True)
    el = np.degrees(np.arcsin(np.clip(D[..., 2], -1, 1))); ph = np.degrees(np.arctan2(D[..., 1], D[..., 0]))
    img = np.zeros((H, W, 3))
    # sky
    ts = np.clip(el / 60, 0, 1) ** 0.6
    img[:] = SKY_H * (1 - ts[..., None]) + SKY_T * ts[..., None]
    mang = np.degrees(np.arccos(np.clip(D @ m8.MOON, -1, 1)))
    img += (hexc('#9FB4E8') * 0.32)[None, None] * (np.exp(-mang / 6.0) + 0.25 * np.exp(-mang / 25.0))[..., None] * (el > -1)[..., None]
    # terrain / water
    pmin, pmax = ph.min() - 1, ph.max() + 1
    if el.min() < 25:
        phis = np.arange(pmin, pmax + 0.5, 0.5); sk, sh = skyline(c, phis)
        skp = np.interp(ph, phis, sk); shp = np.interp(ph, phis, sh)
        rw = np.where(el < 0, c.pos[2] / np.tan(np.radians(np.clip(-el, 1e-3, 90))), 1e9)
        water = (el < 0) & (rw < shp); dune = (~water) & (el < skp)
        img[dune] = DUNE; rim = dune & (el > skp - 0.35); img[rim] = DUNE_RIM
        fw = np.clip(np.log1p(rw) / np.log1p(80), 0, 1)
        wc = WATER_N * (1 - fw[..., None]) + WATER_F * fw[..., None]
        refl = np.degrees(np.arccos(np.clip(D * np.array([1, 1, -1]) @ m8.MOON, -1, 1)))
        gl = np.exp(-(np.abs(ph - 0) / 2.2) ** 2) * np.clip(1.3 - np.abs(el + EL_M) / 18, 0, 1) * 0.55 + 0.9 * np.exp(-refl / 2.0)
        wc = wc + MOONC[None, None] * gl[..., None] * 0.6
        img[water] = wc[water]
    # moon disc
    img[mang < MOON_D / 2] = MOONC
    img = np.clip(img, 0, 1)
    im = Image.fromarray((img * 255).astype(np.uint8)); dr = ImageDraw.Draw(im, 'RGBA')
    col = lambda v, a=255: tuple(int(x * 255) for x in v) + (a,)
    # campfire
    q = c.proj(FIRE)[0]
    if q[2] > 0 and 0 <= q[0] < W and 0 <= q[1] < H:
        for rr, a in ((5, 50), (2.6, 140), (1.4, 255)): dr.ellipse([q[0] - rr, q[1] - rr, q[0] + rr, q[1] + rr], fill=col(FIREC, a))
    # leaves (far -> near); 玄奘 is a standing leaf on a stem that bends back and springs forward
    ls, ly = leaf_top(np.array([t])); ls, ly = float(ls[0]), float(ly[0])
    dist = np.hypot(LS - c.pos[0], LL - c.pos[1]); order = np.argsort(-dist)
    ang = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    for k in order:
        if dist[k] > 70: continue
        if k == XZ: cs, cl, cy, R = ls * m8.JD[0], ls * m8.JD[1], ly, LR[k]
        else: cs, cl, cy, R = LS[k], LL[k], 0.03, LR[k]
        P = np.stack([cs + R * np.cos(ang), cl + R * np.sin(ang), np.full(ang.size, cy)], -1)
        if k == XZ:   # tilt the standing leaf with the bend (v7: back against the launch direction JD when pressed)
            P[:, 2] += ((P[:, 0] - cs) * m8.JD[0] + (P[:, 1] - cl) * m8.JD[1]) * (0.35 * (LEAF_H - cy) / 0.62 + 0.12)
            st = np.array([[0, 0, 0.0], [cs * 0.4, cl * 0.4, cy * 0.55], [cs, cl, cy]])
            qs = c.proj(st)
            if (qs[:, 2] > 0.2).all(): dr.line([tuple(p[:2]) for p in qs], fill=col(CYAN * 0.8, 230), width=max(1, int(W / 320)))
        qq = c.proj(P)
        if (qq[:, 2] < 0.2).any(): continue
        poly = [tuple(p[:2]) for p in qq]
        xs, ys = qq[:, 0], qq[:, 1]
        if xs.max() < 0 or xs.min() > W or ys.max() < 0 or ys.min() > H: continue
        fc = LEAF * (1.25 if LENT[k] else 0.9)
        dr.polygon(poly, fill=col(fc, 255), outline=col(CYAN if k == XZ else LEAF_E, 255))
        if k == XZ: dr.line(poly + [poly[0]], fill=col(CYAN, 255), width=max(1, int(W / 300)))
    # gold trail (the bird's 字迹 light), then the bird
    B = bird_pos(np.array([t]))[0]
    if trail and t > m8.TL:
        tt = np.linspace(m8.TL, t, 160); P = bird_pos(tt); qq = c.proj(P); ok = qq[:, 2] > 0.2
        pts = [tuple(p[:2]) for p in qq[ok]]
        for j in range(1, len(pts)):
            a = int(60 + 170 * j / len(pts)); dr.line([pts[j - 1], pts[j]], fill=col(GOLD, a), width=max(1, int(W / 360)))
    qb = c.proj(B)[0]
    if qb[2] > 0.2:
        # 3D body axis along the velocity, wings across it; the part already under the water is clipped
        T = float(tau(t)); dt = 0.01
        if t < m8.TL: vh = np.array([1.0, 0.0, 0.0])
        else:
            P2 = bird_pos(np.array([float(m8.untau(T - dt)), float(m8.untau(T + dt))])); vh = P2[1] - P2[0]
            vh = vh / max(np.linalg.norm(vh), 1e-9)
        L = m8.BIRD_L; hd, tl = B + 0.5 * L * vh, B - 0.5 * L * vh
        if hd[2] < 0 < tl[2]: hd = tl + (hd - tl) * (tl[2] / (tl[2] - hd[2]))
        wv = np.cross(vh, [0.0, 0.0, 1.0]); wv = wv / np.linalg.norm(wv) if np.linalg.norm(wv) > 1e-3 else np.array([0.0, 1.0, 0.0])
        if t <= m8.TL: sw = 0.0
        elif t < m8.SM1: sw = 0.45 + 0.55 * (t - m8.TL) / (m8.SM1 - m8.TL)
        elif t < m8.SM2: sw = 1.0
        elif t < m8.SM3: sw = 1.0 - (t - m8.SM2) / (m8.SM3 - m8.SM2)
        else: sw = 0.0
        q = c.proj(np.array([hd, tl, B + 0.5 * m8.BIRD_SPAN * sw * wv, B - 0.5 * m8.BIRD_SPAN * sw * wv]))
        if (q[:, 2] > 0.1).all():
            ph, pt = q[0, :2], q[1, :2]; v2 = ph - pt; Lf = np.linalg.norm(v2); Lw = L * c.F / qb[2]
            u = v2 / Lf if Lf > 1e-3 else np.array([0.0, -1.0]); n = np.array([-u[1], u[0]]); Lf = max(Lf, 0.18 * Lw)
            p = (ph + pt) / 2
            if sw > 0.02:
                for tip in (q[2, :2], q[3, :2]):
                    dr.polygon([tuple(p + u * Lf * 0.10), tuple(tip), tuple(tip - u * Lw * 0.12 + (p - tip) * 0.12),
                                tuple(p - u * Lf * 0.14)], fill=col(hexc('#2F8FB8'), 255))
            a, w = u * Lf, n * Lw
            body = [p + a * 0.50, p + a * 0.31 + w * 0.035, p + a * 0.24 + w * 0.09, p + a * 0.05 + w * 0.12, p - a * 0.36 + w * 0.035,
                    p - a * 0.50 + w * 0.08, p - a * 0.46, p - a * 0.50 - w * 0.08, p - a * 0.36 - w * 0.035, p + a * 0.05 - w * 0.12,
                    p + a * 0.24 - w * 0.09, p + a * 0.31 - w * 0.035]
            dr.polygon([tuple(x) for x in body], fill=col(hexc('#47B8E0'), 255))
            dr.polygon([tuple(x) for x in (p + a * 0.22 - w * 0.07, p + a * 0.02 - w * 0.11, p - a * 0.24 - w * 0.03, p - a * 0.05)],
                       fill=col(ORANGE, 255))
    _labels(dr, c, W, H, label, font, small)
    return im
