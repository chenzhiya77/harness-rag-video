"""air9 - the above-water half of F8w (0:49.5 over-under): the moonlit pond at duck's-eye height.
Same world as uw9r.pond9(): floating leaves on the surface, standing leaves on stalks, flower stalks; same sky (moon, #02, #07)."""
import math, numpy as np, cv2
from PIL import Image, ImageDraw
from core import *
from uw9 import YS, MOON_AIR, dvec, samp, sky_lookup, wave_tex, cam_rays, proj_bbox
from uw9r import nz, Y_, CYAN, GREEN, GOLD, WARM, SILVER, ntile, tsamp, HG
from clouds import fbm_tile

NW = 1.33; F0W = ((NW - 1) / (NW + 1)) ** 2
SHORE = 62.0
MIST_RHO, MIST_H = 0.020, 0.55
MIST_C = hexlin('#7088B2')
E_MOON = 0.60
MOON_C = hexlin('#DCE6F5')
LEAF_TOP = hexlin('#173A2E'); LEAF_UND = hexlin('#45665A'); VEIN_N = hexlin('#62C9AE')
STEM_C = hexlin('#3A5A2C')

def smooth(a, b, x): return smoothstep(a, b, x)

# ---------------------------------------------------------------- far shore: trees "like a cloud of smoke"
def tree_profile(n=8192, seed=5, hills=True):
    rng = np.random.default_rng(seed)
    az = (np.arange(n) + 0.5) / n * 360 - 180
    a = np.radians(az); h = np.zeros(n)
    for k in range(1, 90):
        h += np.sin(a * k + rng.uniform(0, 6.283)) / k ** 1.1
    h = (h - h.min()) / (h.max() - h.min())
    lob = np.zeros(n)
    for k in range(520):
        c = rng.uniform(-180, 180); w = rng.uniform(0.4, 2.2); amp = rng.uniform(0.2, 1.0)
        d = (az - c + 180) % 360 - 180
        lob = np.maximum(lob, amp * np.sqrt(np.clip(1 - (d / w) ** 2, 0, 1)))
    el = 1.2 + 2.4 * h + 1.1 * lob
    if not hills:                                   # F8w v10: the low far hills are replaced by the 鸣沙山 ring (dune10)
        return az.astype(np.float32), (0.9 + 1.7 * h + 0.8 * lob).astype(np.float32)
    for c, w, hh in ((-40, 6.5, 3.2), (22, 5.0, 2.6), (-70, 7.0, 2.8), (48, 8.0, 2.0), (-12, 3.0, 1.2)):
        d = (az - c + 180) % 360 - 180
        el = np.maximum(el, 1.2 + hh * np.clip(1 - (d / w) ** 2, 0, 1) ** 0.5 + 1.1 * h + 0.6 * lob)
    return az.astype(np.float32), el.astype(np.float32)

class AirScene:
    def __init__(s, W, TX, cam, seed=5, dune=None):
        s.W, s.TX, s.cam = W, TX, cam
        s.dune = dune                                   # dune10.DuneEnv (F8w v10: 鸣沙山 ridge + campfire), None = v9 far shore
        s.fp = math.degrees(1.0 / cam.F)                # pixel footprint (deg) of the primary rays
        s.sky = TX['sky']
        s.taz, s.tel = tree_profile(seed=seed, hills=dune is None)
        s.shore = SHORE if dune is None else 30.0       # with the dune: reeds / shrubs on the previz shoreline (~30 m)
        s.tnoise = ntile(512, 1.6, seed + 1, 4)
        g, T = wave_tex(512, 2.4, seed + 2, slope=0.075)
        s.wave = [(g, T)]
        for k in range(5):
            g = cv2.pyrDown(np.pad(g, ((8, 8), (8, 8), (0, 0)), mode='wrap'))[4:-4, 4:-4]
            s.wave.append((g, T))
        s.wave_big = wave_tex(512, 9.0, seed + 3, slope=0.035)
        s.cell = ntile(256, 1.2, seed + 4, 12)
        s.dots = TX['dots']
        s.rng = np.random.default_rng(seed + 9)

    # ------------------------------------------------------------ sky + trees + mist for rays leaving height h0
    def sky_full(s, Dd, h0=0.0, mist=True, fp=None):
        y = np.clip(Dd[:, 1], -1, 1)
        el = np.degrees(np.arcsin(y)); az = np.degrees(np.arctan2(Dd[:, 0], Dd[:, 2]))
        col = sky_lookup(s.sky, Dd)
        if s.dune is not None:
            col, dal, ddist = s.dune.composite(col, az, el, s.fp if fp is None else fp)
        te = np.interp(az, s.taz, s.tel)
        tr = smooth(te + 0.05, te - 0.05, el)
        # tree mass: very dark, faintly moonlit crowns, smoky texture
        u = (az + 180) / 360 * 512 * 6; v = np.clip(el, 0, 10) / 10 * 512
        tx = samp(s.tnoise, u % 512, v, wrap=True)
        crown = smooth(te - 0.9, te, el) * (0.5 + 0.5 * np.clip(Dd @ MOON_AIR, 0, 1) ** 4)
        tc = hexlin('#070C16')[None] * (0.55 + 0.12 * tx)[:, None] + hexlin('#5A6F8F')[None] * (0.020 * crown * (0.6 + 0.4 * tx))[:, None]
        col = col * (1 - tr)[:, None] + tc * tr[:, None]
        if mist:
            yy = np.maximum(y, 0.004)
            dist = np.where(tr > 0.5, s.shore / np.maximum(np.cos(np.radians(el)), 0.2), 1e4)
            if s.dune is not None: dist = np.where((tr <= 0.5) & (dal > 0.5), ddist, dist)
            tau = MIST_RHO * MIST_H / yy * math.exp(-h0 / MIST_H) * (1 - np.exp(-np.minimum(dist * yy / MIST_H, 60)))
            # extra low haze band hugging the far water
            tau = tau + 0.9 * np.exp(-np.maximum(el, 0) / 0.6) * smooth(1.5, 0.0, el)
            a = 1 - np.exp(-tau)
            cm = Dd @ MOON_AIR
            Lm = MIST_C[None] * (0.085 * (0.40 + 2.2 * HG(cm, 0.62)))[:, None]
            col = col * (1 - a)[:, None] + Lm * a[:, None]
        return col.astype(np.float32)

    def mist_path(s, Dd, t, h0):
        """mist optical depth + in-scatter for a finite segment from height h0 along Dd for length t"""
        y = Dd[:, 1]
        yy = np.where(np.abs(y) < 1e-4, 1e-4, y)
        tau = MIST_RHO * MIST_H / yy * math.exp(-h0 / MIST_H) * (1 - np.exp(-np.clip(t * yy / MIST_H, -40, 40)))
        tau = np.clip(tau, 0, 8)
        a = 1 - np.exp(-tau)
        Lm = MIST_C[None] * (0.085 * (0.40 + 2.2 * HG(Dd @ MOON_AIR, 0.62)))[:, None]
        return a, Lm

    # ------------------------------------------------------------ the water surface (from above, grazing)
    def wave_at(s, x, z, fp):
        """filtered wave slope at (x,z) for a footprint fp (m)"""
        g0, T = s.wave[0]; N = g0.shape[0]; texel = T / N
        lev = np.clip(np.log2(np.maximum(fp, 1e-6) / texel), 0, len(s.wave) - 1.001)
        out = np.zeros((x.size, 2), np.float32)
        l0 = np.floor(lev).astype(int); fr = (lev - l0).astype(np.float32)
        for L in range(len(s.wave) - 1):
            m = l0 == L
            if not m.any(): continue
            ga, _ = s.wave[L]; gb, _ = s.wave[L + 1]
            na, nb = ga.shape[0], gb.shape[0]
            A = samp(ga, x[m] / T * na - 0.5, z[m] / T * na - 0.5, wrap=True)
            B = samp(gb, x[m] / T * nb - 0.5, z[m] / T * nb - 0.5, wrap=True)
            out[m] = A * (1 - fr[m, None]) + B * fr[m, None]
        gB, TB = s.wave_big
        out += tsamp(gB, x, z, TB)
        return out

    def shade_water(s, P, Dd, tw, fp_z):
        x, z = P[:, 0], P[:, 2]
        g = s.wave_at(x, z, fp_z)
        n = nz(np.stack([-g[:, 0], np.ones_like(x), -g[:, 1]], -1))
        cosi = np.clip(-(Dd * n).sum(1), 1e-3, 1)
        R = Dd + 2 * cosi[:, None] * n
        R[:, 1] = np.maximum(R[:, 1], 0.003); R = nz(R)
        F = F0W + (1 - F0W) * (1 - cosi) ** 5
        refl = s.sky_full(R, 0.0, fp=0.30)
        trans = hexlin('#0C2E31')[None] * 0.05
        return refl, F, trans, R, n

    def glitter(s, Dd, tw, sx, sy, sigma=0.085, amp=1.0, seed=3):
        V = -Dd; Hh = nz(MOON_AIR[None] + V)
        sxl = -Hh[:, 0] / Hh[:, 1]; szl = -Hh[:, 2] / Hh[:, 1]
        p = np.exp(-(sxl ** 2 + szl ** 2) / (2 * sigma ** 2))
        cv_ = np.clip(V[:, 1], 0.02, 1)
        Fh = F0W + (1 - F0W) * (1 - np.clip((Hh * V).sum(1), 0, 1)) ** 5
        G = amp * Fh * p / (4 * cv_) * 0.0042 * 22.0 / (2 * np.pi * sigma ** 2)
        return G

    # ------------------------------------------------------------ geometry helpers
    @staticmethod
    def leaf_frame(n, rot):
        n = nz(np.asarray(n, np.float64))
        e1 = nz(np.cross(n, np.array([0, 0, 1.0]))); e2 = np.cross(n, e1)
        c, sn = math.cos(rot), math.sin(rot)
        return n, c * e1 + sn * e2, -sn * e1 + c * e2

    @staticmethod
    def isect_para(O, D, c, n, e1, e2, R, k):
        """cupped leaf: w = k r^2 / R along n. O (m,3) or (3,), D (m,3). returns t, u, v"""
        oc = O - c
        ou, ov, ow = oc @ e1, oc @ e2, oc @ n
        du, dv, dw = D @ e1, D @ e2, D @ n
        kk = k / R
        a = kk * (du * du + dv * dv); b = 2 * kk * (ou * du + ov * dv) - dw; cc = kk * (ou * ou + ov * ov) - ow
        disc = b * b - 4 * a * cc
        ok = disc >= 0
        sq = np.sqrt(np.where(ok, disc, 0))
        q = -0.5 * (b + np.where(b >= 0, sq, -sq))
        q = np.where(np.abs(q) < 1e-12, 1e-12, q)
        a_ = np.where(np.abs(a) < 1e-12, 1e-12, a)
        t1 = np.where(np.abs(a) < 1e-9, -cc / np.where(np.abs(b) < 1e-12, 1e-12, b), q / a_); t2 = cc / q
        lo = np.minimum(t1, t2); hi = np.maximum(t1, t2)
        best = np.full(np.shape(du), np.inf)
        for tt in (lo, hi):
            uu = ou + tt * du; vv = ov + tt * dv
            rr = np.hypot(uu, vv) / R
            good = ok & (tt > 1e-4) & (rr < 1.12) & ~np.isfinite(best)
            best = np.where(good, tt, best)
        t = best
        tt = np.where(np.isfinite(t), t, 0)
        return t, ou + tt * du, ov + tt * dv

    @staticmethod
    def ray_seg(O, D, pa, pb):
        """closest approach between rays (O,D) and segment pa-pb: returns t along ray, s in [0,1], dist"""
        ba = pb - pa; L2 = ba @ ba
        w0 = O - pa
        a = 1.0; b = D @ ba; c = L2; d = (D * w0).sum(-1) if np.ndim(w0) > 1 else D @ w0; e = w0 @ ba if np.ndim(w0) == 1 else w0 @ ba
        den = a * c - b * b
        den = np.where(np.abs(den) < 1e-12, 1e-12, den)
        t = (b * e - c * d) / den; s_ = (a * e - b * d) / den
        s_ = np.clip(s_, 0, 1)
        t = (s_ * b - d) / a
        P = O + D * t[:, None]; Q = pa[None] + ba[None] * s_[:, None]
        dist = np.linalg.norm(P - Q, axis=1)
        return t, s_, dist, Q

    # ------------------------------------------------------------ shading
    def shade_float(s, l, r, th, P, Dd, Rr, near):
        nv = 21
        q = np.abs(((th / (2 * np.pi) * nv) % 1.0) - 0.5) * 2
        vein = np.exp(-((1 - q) * nv * r * 0.5) ** 2 / 0.45) * smooth(0.03, 0.12, r) * (1 - 0.4 * r)
        cell = tsamp(s.cell, P[:, 0] * 2.0, P[:, 2] * 2.0, 1.0)
        base = LEAF_TOP[None] * (0.75 + 0.12 * cell)[:, None] * (0.05 + E_MOON * 0.26 * (0.8 + 0.2 * r))[:, None]
        base = base * (1 - 0.35 * vein)[:, None]
        # waxy grazing sheen: blurred sky in the mirror direction
        sheen = s.sky_full(Rr, 0.0, mist=False) * 0.14
        rim = smooth(0.90, 0.985, r) * (1 - smooth(0.985, 1.02, r))
        back = np.clip(-(Dd[:, [0, 2]] @ MOON_AIR[[0, 2]]) * 0 + (Dd @ MOON_AIR), 0, 1) ** 6
        # broad waxy moon sheen (rougher than the water: a soft highlight band in the moon's column)
        Hh = nz(MOON_AIR[None] - Dd); sxl = -Hh[:, 0] / Hh[:, 1]; szl = -Hh[:, 2] / Hh[:, 1]
        msh = np.exp(-(sxl ** 2 + szl ** 2) / (2 * 0.22 ** 2)) * 0.10
        c = base + sheen + MOON_C[None] * msh[:, None] + hexlin('#CFE6E0')[None] * ((0.07 + 0.45 * back) * rim)[:, None]
        k = l['kind']
        vc = CYAN * 1.1 if k == 'x' else (GREEN * 0.30 if k == 'g' else VEIN_N * 0.10)
        c = c + vc[None] * (vein * (0.6 + 0.4 * near))[:, None] + (vc * (0.10 if k != 'n' else 0.03))[None] * np.ones_like(r)[:, None]
        # dew beads catching the moon
        dw = samp(s.dots, (r * np.cos(th) * 0.5 + 0.5) * 511, (r * np.sin(th) * 0.5 + 0.5) * 511, wrap=True)
        c = c + hexlin('#EAF2FF')[None] * (0.35 * dw ** 2 * near * smooth(0.15, 0.3, r))[:, None]
        return c

    def shade_stand(s, l, r, th, Nw, Dd, glow=1.0):
        """r: normalised radius, th: angle (leaf frame), Nw: world normal (upper side), Dd: ray dir"""
        nv = 19
        q = np.abs(((th / (2 * np.pi) * nv) % 1.0) - 0.5) * 2
        vein = np.exp(-((1 - q) * nv * r * 0.55) ** 2 / 0.5) * smooth(0.04, 0.15, r)
        q2 = np.abs(((th / (2 * np.pi) * nv * 2 + 0.5) % 1.0) - 0.5) * 2
        vein2 = np.exp(-((1 - q2) * nv * 2 * r * 0.42) ** 2 / 0.5) * smooth(0.40, 0.65, r) * 0.55
        vv = np.maximum(vein, vein2)
        top = (Dd * Nw).sum(1) < 0
        NL = Nw @ MOON_AIR
        back = np.clip((Dd @ MOON_AIR - 0.82) / 0.18, 0, 1) ** 1.5
        k = l['kind']
        # upper side (facing the camera when the leaf is tilted toward it)
        ct = LEAF_TOP[None] * (0.55 + 0.45 * smooth(0.0, 0.7, r))[:, None] * (0.05 + E_MOON * np.clip(NL, 0, 1) * 0.9)[:, None]
        ct = ct * (1 - 0.4 * vv)[:, None]
        navel = smooth(0.09, 0.03, r)
        ct = ct + hexlin('#9CC79A')[None] * (0.02 * navel)[:, None]
        # under side: paler, ribs, translucent toward the moon
        cu = LEAF_UND[None] * (0.03 + E_MOON * np.clip(-NL, 0, 1) * 0.6 + 0.02)[:, None] * (1 - 0.25 * vv)[:, None]
        trans = hexlin('#B8D86A')[None] * ((0.05 + 0.55 * back) * np.clip(NL, 0, 1) * (1 - 0.75 * vv))[:, None] * 0.6
        cu = cu + trans
        c = np.where(top[:, None], ct, cu)
        Re = 1 + 0.05 * np.sin(6 * th) + 0.03 * np.sin(11 * th + 1)
        rim = smooth(0.90, 0.99, r / Re)
        c = c + hexlin('#DDEBFF')[None] * (rim * (0.02 + 0.45 * back))[:, None]
        if k == 'x':
            c = c + CYAN[None] * ((0.95 * vv + 0.05 + 0.10 * rim) * glow)[:, None]
        elif k == 'g':
            c = c + GREEN[None] * (0.25 * vv + 0.02)[:, None]
        else:
            c = c + VEIN_N[None] * (0.045 * vv * (0.4 + 0.6 * top))[:, None]
        return c

    def shade_stem(s, st, sN, Dd, along, xstem=1.0):
        NL = np.clip(sN @ MOON_AIR, 0, 1)
        V = -Dd; fres = (1 - np.abs((sN * V).sum(1))) ** 3
        back = np.clip((Dd @ MOON_AIR - 0.6) / 0.4, 0, 1)
        c = STEM_C[None] * (0.04 + E_MOON * NL * 0.8)[:, None] + hexlin('#A9C4B0')[None] * ((0.03 + 0.35 * back) * fres)[:, None]
        # prickles: tiny lit points along the stalk
        h = np.sin(along * 173.0 + st['seed'] % 97) * np.sin(along * 91.0 + (sN[:, 0] * 7))
        pr = smooth(0.92, 0.99, h) * fres
        c = c + hexlin('#C9DCCB')[None] * (0.10 * pr)[:, None]
        if st.get('kind') == 'x':
            c = c + CYAN[None] * (0.10 + 0.25 * fres)[:, None] * xstem
        return c

    # ------------------------------------------------------------ render
    def render(s, verbose=True):
        import time; t0 = time.time()
        cam, W = s.cam, s.W
        H, Wd = cam.H, cam.W
        D = cam_rays(cam); o = cam.pos.astype(np.float64); h0 = o[1] - YS
        Df = D.reshape(-1, 3).astype(np.float64)
        n = Df.shape[0]
        col = np.zeros((n, 3), np.float32); T = np.full(n, np.inf)
        down = Df[:, 1] < -1e-5
        tw = np.where(down, h0 / np.maximum(-Df[:, 1], 1e-5), np.inf)
        horiz = tw * np.sqrt(np.maximum(1 - Df[:, 1] ** 2, 0))
        water = down & (horiz < SHORE)
        # sky / far trees
        sk = ~water
        col[sk] = s.sky_full(Df[sk], h0)
        # water
        iw = np.nonzero(water)[0]
        Pw = o[None] + Df[iw] * tw[iw, None]
        fpz = tw[iw] / cam.F / np.maximum(-Df[iw, 1], 1e-3)
        refl, F, trans, Rr, nW = s.shade_water(Pw, Df[iw], tw[iw], fpz)
        s._water = dict(iw=iw, Pw=Pw, R=Rr, F=F, refl=refl, trans=trans, fpz=fpz)
        T[iw] = tw[iw]
        if verbose: print('  air: sky+water %.1fs' % (time.time() - t0), flush=True)
        # reflections of standing leaves + stems (mirrored world)
        s.reflect_objects(iw, Pw, Rr, refl, H, Wd)
        wc = refl * F[:, None] + trans * (1 - F)[:, None]
        yy, xx = np.divmod(iw, Wd)
        G = s.glitter(Df[iw], tw[iw], xx, yy)
        s._G = G
        sp = s.sparkle(H, Wd).reshape(-1)[iw]
        far = smooth(2.0, 14.0, horiz[iw])
        wc = wc + MOON_C[None] * (G * (0.25 + 2.6 * sp * (1 - 0.55 * far) + 0.4 * far))[:, None]
        # mist over the water segment
        a, Lm = s.mist_path(Df[iw], tw[iw], h0)
        wc = wc * (1 - a)[:, None] + Lm * a[:, None]
        col[iw] = wc
        if verbose: print('  air: reflections %.1fs' % (time.time() - t0), flush=True)
        # floating leaves (composited far -> near over the water)
        s.float_leaves(col, T, Df, o, tw, water, H, Wd)
        if verbose: print('  air: floating leaves %.1fs' % (time.time() - t0), flush=True)
        # standing leaves + stems above the water, depth tested
        s.standing(col, T, Df, o, H, Wd, h0)
        if verbose: print('  air: standing %.1fs' % (time.time() - t0), flush=True)
        s.T = T.reshape(H, Wd); s.D = D
        return col.reshape(H, Wd, 3)

    def sparkle(s, H, Wd, seed=11):
        rng = np.random.default_rng(seed)
        m = np.zeros((H, Wd), np.float32)
        nn = int(H * Wd / 140)
        ys = rng.integers(0, H, nn); xs = rng.integers(0, Wd, nn)
        m[ys, xs] = rng.pareto(2.2, nn).astype(np.float32) + 0.2
        k = max(1.0, Wd / 1920)
        m = cv2.GaussianBlur(m, (0, 0), sigmaX=1.6 * k, sigmaY=0.5 * k)
        return m / (m.mean() + 1e-9) * 0.35

    def reflect_objects(s, iw, Pw, Rr, refl, H, Wd):
        cam = s.cam
        yy, xx = np.divmod(iw, Wd)
        lookup = -np.ones(H * Wd, np.int64); lookup[iw] = np.arange(iw.size)
        Rm = Rr * np.array([1, -1, 1.0])[None]
        best = np.full(iw.size, np.inf)
        M = np.array([1, -1, 1.0])
        objs = s.objects()
        for ob in objs:
            if ob['type'] == 'leaf':
                l = ob['l']; c = ob['c'] * M + np.array([0, 2 * YS, 0]); R = l['R']
                lo, hi = c - R * 1.15, c + R * 1.15
            else:
                pa = ob['pa'] * M + np.array([0, 2 * YS, 0]); pb = ob['pb'] * M + np.array([0, 2 * YS, 0])
                lo, hi = np.minimum(pa, pb) - ob['r'], np.maximum(pa, pb) + ob['r']
            bb = proj_bbox(cam, lo, hi, Wd, H, pad=10)
            if bb is None: continue
            x0, x1, y0, y1 = bb
            sub = lookup.reshape(H, Wd)[y0:y1, x0:x1].ravel(); sub = sub[sub >= 0]
            if sub.size == 0: continue
            O = Pw[sub]; Dm = Rm[sub]
            if ob['type'] == 'leaf':
                n_, e1, e2 = ob['frame']
                t, u, v = s.isect_para(O, Dm, c, n_ * M, e1 * M, e2 * M, R, ob['k'])
                r = np.hypot(u, v) / R; th = np.arctan2(v, u)
                Re = 1 + 0.05 * np.sin(6 * th) + 0.03 * np.sin(11 * th + 1)
                hit = np.isfinite(t) & (r < Re) & (t < best[sub])
                if not hit.any(): continue
                j = sub[hit]
                kk = ob['k'] / R
                Nl = nz(-2 * kk * u[hit, None] * e1[None] - 2 * kk * v[hit, None] * e2[None] + n_[None])
                cc = s.shade_stand(l, r[hit], th[hit], Nl, Rr[j], glow=0.6)
                refl[j] = cc; best[j] = t[hit]
            else:
                t, sp_, dist, Q = s.ray_seg(O, Dm, pa, pb)
                hit = (dist < ob['r']) & (t > 0) & (t < best[sub])
                if not hit.any(): continue
                j = sub[hit]
                Qr = Q[hit] * M + np.array([0, 2 * YS, 0])
                Ph = (O[hit] + Dm[hit] * t[hit, None]) * M + np.array([0, 2 * YS, 0])
                sN = nz(Ph - Qr)
                cc = s.shade_stem(ob['st'], sN, Rr[j], ob['s0'] + sp_[hit] * ob['len'])
                refl[j] = cc; best[j] = t[hit]

    def objects(s):
        if hasattr(s, '_objs'): return s._objs
        W = s.W; objs = []
        for l in W['stand']:
            c = np.array([l['x'], YS + l['h'], l['z']])
            n_, e1, e2 = s.leaf_frame(l['n'], l['rot'])
            k = 0.16 if l['kind'] == 'x' else 0.24
            objs.append(dict(type='leaf', l=l, c=c, frame=(n_, e1, e2), k=k, d=np.linalg.norm(c - s.cam.pos)))
        for i, st in enumerate(W['stems']):
            if st.get('skip'): continue
            P = st['P']; rr = st['r']
            if P[:, 1].max() <= YS: continue
            acc = 0.0
            for j in range(len(P) - 1):
                pa, pb = P[j].copy(), P[j + 1].copy()
                if pb[1] <= YS and pa[1] <= YS: continue
                if pa[1] < YS:
                    f = (YS - pa[1]) / (pb[1] - pa[1]); pa = pa + (pb - pa) * f
                ln = float(np.linalg.norm(pb - pa))
                # stop the stalk inside the leaf: the last segment ends at the leaf centre (hidden by the leaf)
                objs.append(dict(type='stem', st=st, pa=pa, pb=pb, r=float(rr[j]) * 0.95, s0=acc, len=ln,
                                 d=np.linalg.norm((pa + pb) / 2 - s.cam.pos)))
                acc += ln
        objs.sort(key=lambda ob: -ob['d'])
        s._objs = objs
        return objs

    def float_leaves(s, col, T, Df, o, tw, water, H, Wd):
        cam = s.cam
        lookup = -np.ones(H * Wd, np.int64); iw = np.nonzero(water)[0]; lookup[iw] = iw
        Wst = s._water
        widx = -np.ones(H * Wd, np.int64); widx[Wst['iw']] = np.arange(Wst['iw'].size)
        lat = nz(np.array([cam.r[0], 0, cam.r[2]])); fwd = nz(np.array([cam.f[0], 0, cam.f[2]]))
        leaves = sorted(s.W['float'], key=lambda l: -math.hypot(l['x'] - o[0], l['z'] - o[2]))
        for l in leaves:
            R = l['R']; c = np.array([l['x'], YS, l['z']])
            bb = proj_bbox(cam, c - np.array([R * 1.1, 0.01, R * 1.1]), c + np.array([R * 1.1, 0.01, R * 1.1]), Wd, H, pad=3)
            if bb is None: continue
            x0, x1, y0, y1 = bb
            sub = lookup.reshape(H, Wd)[y0:y1, x0:x1].ravel(); sub = sub[sub >= 0]
            if sub.size == 0: continue
            P = o[None] + Df[sub] * tw[sub, None]
            dx, dz = P[:, 0] - l['x'], P[:, 2] - l['z']
            rr = np.hypot(dx, dz)
            th = np.arctan2(dz, dx) - l['rot']
            Re = R * (1 + 0.035 * np.sin(7 * th) + 0.02 * np.sin(13 * th + 1.3) + 0.012 * np.sin(23 * th))
            fpx = tw[sub] / cam.F; fpz = fpx / np.maximum(-Df[sub, 1], 1e-3)
            ux = np.abs((dx * lat[0] + dz * lat[2]) / np.maximum(rr, 1e-6)); uz = np.abs((dx * fwd[0] + dz * fwd[2]) / np.maximum(rr, 1e-6))
            fp = np.sqrt((fpx * ux) ** 2 + (fpz * uz) ** 2) + 1e-6
            a = np.clip((Re - rr) / fp + 0.5, 0, 1)
            m = a > 0.002
            if not m.any(): continue
            j = sub[m]; a = a[m]
            r_n = np.clip(rr[m] / Re[m], 0, 1.05)
            wi = widx[j]
            near = smooth(9.0, 2.5, tw[j])
            cc = s.shade_float(l, r_n, th[m], P[m], Df[j], Wst['R'][wi], near)
            am, Lm = s.mist_path(Df[j], tw[j], o[1] - YS)
            cc = cc * (1 - am)[:, None] + Lm * am[:, None]
            col[j] = col[j] * (1 - a)[:, None] + cc * a[:, None]

    def standing(s, col, T, Df, o, H, Wd, h0):
        cam = s.cam
        for ob in s.objects():
            if ob['type'] == 'leaf':
                l = ob['l']; c = ob['c']; R = l['R']
                bb = proj_bbox(cam, c - R * 1.15, c + R * 1.15, Wd, H, pad=3)
            else:
                lo = np.minimum(ob['pa'], ob['pb']) - ob['r']; hi = np.maximum(ob['pa'], ob['pb']) + ob['r']
                bb = proj_bbox(cam, lo, hi, Wd, H, pad=3)
            if bb is None: continue
            x0, x1, y0, y1 = bb
            yy, xx = np.mgrid[y0:y1, x0:x1]
            sub = (yy * Wd + xx).ravel()
            Dd = Df[sub]
            if ob['type'] == 'leaf':
                n_, e1, e2 = ob['frame']
                t, u, v = s.isect_para(o, Dd, c, n_, e1, e2, R, ob['k'])
                r = np.hypot(u, v) / R; th = np.arctan2(v, u)
                Re = 1 + 0.05 * np.sin(6 * th) + 0.03 * np.sin(11 * th + 1)
                tt = np.where(np.isfinite(t), t, 1e9)
                kk = ob['k'] / R
                Nl = nz(-2 * kk * u[:, None] * e1[None] - 2 * kk * v[:, None] * e2[None] + n_[None])
                cosv = np.abs((Dd * Nl).sum(1))
                fp = tt / cam.F / np.maximum(cosv, 0.12) / R
                a = np.clip((Re - r) / fp + 0.5, 0, 1) * np.isfinite(t)
                m = (a > 0.002) & (tt < T[sub])
                if not m.any(): continue
                j = sub[m]
                cc = s.shade_stand(l, r[m], th[m], Nl[m], Dd[m])
                am, Lm = s.mist_path(Dd[m], tt[m], h0)
                cc = cc * (1 - am)[:, None] + Lm * am[:, None]
                col[j] = col[j] * (1 - a[m])[:, None] + cc * a[m][:, None]
                T[j] = np.where(a[m] > 0.5, tt[m], T[j])
            else:
                t, sp_, dist, Q = s.ray_seg(o[None].repeat(sub.size, 0), Dd, ob['pa'], ob['pb'])
                fpx = np.maximum(t, 1e-3) / cam.F
                a = np.clip((ob['r'] - dist) / fpx + 0.5, 0, 1) * (t > 0)
                m = (a > 0.002) & (t < T[sub])
                if not m.any(): continue
                j = sub[m]
                # surface point / normal on the near side
                Pn = o[None] + Dd[m] * t[m, None]
                off = Pn - Q[m]; off = off - (Dd[m] * (off * Dd[m]).sum(1, keepdims=True))
                dd = np.linalg.norm(off, axis=1, keepdims=True)
                side = off / np.maximum(dd, 1e-9)
                zz = np.sqrt(np.clip(1 - (dd[:, 0] / ob['r']) ** 2, 0, 1))
                sN = nz(side * (dd / ob['r']) - Dd[m] * zz[:, None])
                cc = s.shade_stem(ob['st'], sN, Dd[m], ob['s0'] + sp_[m] * ob['len'])
                am, Lm = s.mist_path(Dd[m], t[m], h0)
                cc = cc * (1 - am)[:, None] + Lm * am[:, None]
                col[j] = col[j] * (1 - a[m])[:, None] + cc * a[m][:, None]
                T[j] = np.where(a[m] > 0.5, t[m], T[j])

# ---------------------------------------------------------------- side-view lotus (F7's pink lotus, golden pod glowing in the cup)
def lotus_side(Hpx, seed=1, opening=1.0, glow=1.0, ss=3, pale=0.0, bud=False):
    """half-open lotus seen from the side / slightly below. Hpx = flower height in px.
    returns (col premult linear, alpha, glow layer, anchor xy (receptacle base), size)"""
    rng = np.random.default_rng(seed)
    S = Hpx * ss
    Wc, Hc = int(S * 1.9), int(S * 1.55)
    bx, by = Wc / 2, Hc * 0.86
    yy, xx = np.mgrid[0:Hc, 0:Wc].astype(np.float32)
    out = np.zeros((Hc, Wc, 3), np.float32); al = np.zeros((Hc, Wc), np.float32)
    C = lambda h: hexlin(h).astype(np.float32)
    white, pink, deep, gold = C('#FFF3F4'), C('#F4A0C2'), C('#D84A84'), C('#FFC46B')
    if pale:
        pink = pink * (1 - pale) + white * pale; deep = deep * (1 - pale) + C('#F2A7C6') * pale
    def petal(phi, L, w, inner, shade=1.0, bend=0.10, gold_in=0.0, dx=0.0):
        nonlocal out, al
        ph = math.radians(phi)
        B = np.array([bx + dx * S, by])
        d = np.array([math.sin(ph), -math.cos(ph)]); p = np.array([math.cos(ph), math.sin(ph)])
        X, Y = xx - B[0], yy - B[1]
        sl = (X * d[0] + Y * d[1]) / (L * S)
        tl0 = (X * p[0] + Y * p[1]) / S
        # centre line bends outward (cupped petals open toward the tip)
        tl0 = tl0 - bend * np.clip(sl, 0, 1) ** 2 * math.copysign(1.0, phi if phi != 0 else 1.0) * (abs(phi) > 1)
        sc_ = np.clip(sl, 0, 1)
        hw = w * np.sin(np.pi * sc_ ** 1.6) ** 0.7 * (sl > 0) * (sl < 1)
        edge = (hw - np.abs(tl0)) * S / ss
        a = np.clip(edge * 1.2 + 0.5, 0, 1) * smooth(0.0, 0.04, hw / w)
        tl = tl0 / np.maximum(hw, 1e-4)
        tcol = smooth(0.30, 0.92, sl)[..., None]
        c = white * (1 - tcol) + pink * tcol
        tip = (smooth(0.78, 1.0, sl) * 0.75)[..., None]
        c = c * (1 - tip) + deep * tip
        marg = (smooth(0.6, 1.0, np.abs(tl)) * smooth(0.25, 0.7, sl))[..., None]
        c = c * (1 - 0.45 * marg) + deep * (0.45 * marg)
        veins = 0.5 + 0.5 * np.cos(tl * 11 * np.pi)
        c = c * (0.90 + 0.10 * veins[..., None])
        mid = np.exp(-(tl / 0.18) ** 2) * smooth(0.1, 0.5, sl) * (1 - smooth(0.75, 1.0, sl))
        if inner:
            gin = (gold_in * np.exp(-sl * 2.2) * (1 - 0.5 * np.abs(tl)))[..., None]
            c = c * (0.62 + 0.18 * mid[..., None]) + gold * gin * 1.6
        else:
            c = c * (0.70 + 0.22 * (1 - np.abs(tl) ** 2) + 0.15 * mid)[..., None]
        c = c * shade
        out = out * (1 - a[..., None]) + c * a[..., None]; al = al + a * (1 - al)
    o_ = opening
    gl = np.zeros((Hc, Wc), np.float32)
    if bud:
        for phi, L, w, sh in ((-9, 0.92, 0.17, 0.80), (9, 0.92, 0.17, 0.80), (0, 0.98, 0.20, 1.0)):
            petal(phi * o_, L, w, False, sh, bend=-0.02)
    else:
        # back petals: their inner faces, lit by the golden pod
        for phi, L, w in ((-42, 0.86, 0.15), (42, 0.86, 0.15), (-22, 0.92, 0.16), (22, 0.92, 0.16), (0, 0.95, 0.165)):
            petal(phi * o_, L, w, True, 0.95, bend=0.06, gold_in=0.65 * glow)
        # pod glow inside the cup
        pc = (bx, by - 0.50 * S)
        d2 = ((xx - pc[0]) / (0.30 * S)) ** 2 + ((yy - pc[1]) / (0.20 * S)) ** 2
        gl = np.exp(-d2 * 1.4).astype(np.float32)
        out += gold * (gl * 0.9 * glow)[..., None]
        # outer petals (outer faces), sides first, centre last
        for phi, L, w, sh, dx in ((-58, 0.80, 0.15, 0.78, -0.02), (58, 0.80, 0.15, 0.78, 0.02), (-38, 0.86, 0.165, 0.88, -0.01),
                                  (38, 0.86, 0.165, 0.88, 0.01), (-17, 0.86, 0.175, 0.98, 0.0), (17, 0.86, 0.175, 0.98, 0.0)):
            petal(phi * o_, L, w, False, sh, bend=0.10, dx=dx)
    # receptacle + top of the stalk
    rec = np.clip(1.0 - (((xx - bx) / (0.07 * S)) ** 2 + ((yy - by - 0.015 * S) / (0.045 * S)) ** 2), 0, 1) ** 0.5
    out = out * (1 - rec[..., None] * 0.9) + C('#4F6E33')[None, None] * 0.30 * rec[..., None] * 0.9; al = np.maximum(al, rec * 0.9)
    sm = lambda z: cv2.resize(z, (Wc // ss, Hc // ss), interpolation=cv2.INTER_AREA)
    col = sm(out * al[..., None]); a = sm(al); g = sm(gl)
    return col, a, g, (bx / ss, by / ss), (Wc // ss, Hc // ss)

def paste_sprite(hdr, col, al, x0, y0, Tbuf=None, depth=None, mul=1.0, add=None):
    H, W = hdr.shape[:2]; h, w = al.shape
    ix, iy = int(round(x0)), int(round(y0))
    xa, ya = max(0, ix), max(0, iy); xb, yb = min(W, ix + w), min(H, iy + h)
    if xa >= xb or ya >= yb: return
    sa = al[ya - iy:yb - iy, xa - ix:xb - ix].copy(); sc = col[ya - iy:yb - iy, xa - ix:xb - ix] * mul
    if Tbuf is not None and depth is not None:
        vis = (Tbuf[ya:yb, xa:xb] > depth).astype(np.float32)
        sa = sa * vis; sc = sc * vis[..., None]
    hdr[ya:yb, xa:xb] = hdr[ya:yb, xa:xb] * (1 - sa[..., None]) + sc
    if add is not None:
        hdr[ya:yb, xa:xb] += add[ya - iy:yb - iy, xa - ix:xb - ix]
