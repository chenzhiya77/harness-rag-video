"""dune10 - 鸣沙山 far background for F8w v10 (0:49.5 入水).

An environment map (uw9 yaw psi x elevation) of the previz dune ring (public/ch2previz/terrain_h.bin) seen from the
F8w camera, so the skyline matches the previz / m8 model: 12.2 deg right under the moon (moon 15 deg), rising to
~18 deg on the left, 4-5 deg on the right, gaps at the far left / right edges.  The moon is behind the ridge: the
faces toward the camera are dark, the crest catches a thin silver rim (strongest under the moon), flanks that turn
toward the moon get a little silver light.  The campfire sits on the crest 4.9 deg left of the moon (~86 m): flame,
warm light on the sand around it, a thin moonlit smoke wisp.  Used by air9.AirScene(dune=DuneEnv(...))."""
import math, time, numpy as np, cv2
import m8, sketch8 as S
from core import hexlin, smoothstep
from uw9 import samp
from clouds import fbm_tile

UP = 6
class Terrain:
    """previz terrain (metres above the water) upsampled x6 with a cubic filter -> smooth normals"""
    def __init__(s):
        s.h = cv2.resize(S._h.astype(np.float32), (S._N * UP, S._N * UP), interpolation=cv2.INTER_CUBIC)
        s.n = s.h.shape[0]; s.ix = np.arange(S._N, dtype=np.float64)       # the previz grid is not uniform (denser at the pond)
    def __call__(s, x, z):
        fx = np.clip((np.interp(x, S._gx, s.ix) + 0.5) * UP - 0.5, 0, s.n - 1.001)
        fz = np.clip((np.interp(z, S._gz, s.ix) + 0.5) * UP - 0.5, 0, s.n - 1.001)
        j = fx.astype(np.int32); i = fz.astype(np.int32); a = (fx - j).astype(np.float32); b = (fz - i).astype(np.float32)
        h = s.h
        return (h[i, j] * (1 - a) + h[i, j + 1] * a) * (1 - b) + (h[i + 1, j] * (1 - a) + h[i + 1, j + 1] * a) * b
    def sl(s, s_, l_):
        x, z = m8.sl2world(s_, l_); return s(x, z)

SAND_AMB = hexlin('#4A5476'); SAND_MOON = hexlin('#C9CDE4'); RIM_C = hexlin('#E2EAF8'); FIRE_C = hexlin('#FF8F45')
FLAME_IN = hexlin('#FFE9B8'); FLAME_OUT = hexlin('#FF7A30'); SMOKE_C = hexlin('#A7B3D6')
PSI_MOON = -10.0                      # uw9 yaw of the moon

class DuneEnv:
    def __init__(s, cam_uw, psi0=-66.0, psi1=80.0, dpsi=0.04, el1=21.0, de=0.02, k_amb=0.19, k_moon=0.10, k_fire=1.6,
                 k_rim=0.50, k_crest=0.03, k_dir=0.45, k_pool=0.12, k_cg=0.0, k_glow=1.8, k_smoke=1.8, k_flame=2.0, verbose=True):
        t0 = time.time()
        T = Terrain(); s.T = T
        c = m8.uw2sl(np.asarray(cam_uw, float)); s.c = c; y0 = float(c[2])
        s.psi = np.arange(psi0, psi1 + 1e-9, dpsi).astype(np.float32); s.el = np.arange(0.0, el1 + 1e-9, de).astype(np.float32)
        s.dpsi, s.de, s.k_rim, s.k_cg, s.k_glow, s.k_smoke, s.k_flame = dpsi, de, k_rim, k_cg, k_glow, k_smoke, k_flame
        nP, nE = s.psi.size, s.el.size
        r = np.geomspace(3.0, 1800.0, 4500)
        # skyline at 4x the azimuth resolution (used analytically for the anti-aliased edge + rim)
        s.psi_f = np.arange(psi0, psi1 + 1e-9, dpsi / 4)
        s.sky_f = np.zeros(s.psi_f.size, np.float32)
        for j0 in range(0, s.psi_f.size, 400):
            a = np.radians(-(s.psi_f[j0:j0 + 400] + 10.0))
            h = T.sl(c[0] + np.cos(a)[:, None] * r[None], c[1] + np.sin(a)[:, None] * r[None])
            s.sky_f[j0:j0 + 400] = np.degrees(np.arctan2(h - y0, r[None])).max(1)
        R = np.full((nE, nP), np.inf, np.float32)
        for j0 in range(0, nP, 300):
            a = np.radians(-(s.psi[j0:j0 + 300].astype(np.float64) + 10.0))
            h = T.sl(c[0] + np.cos(a)[:, None] * r[None], c[1] + np.sin(a)[:, None] * r[None])
            e = np.degrees(np.arctan2(h - y0, r[None])); M = np.maximum.accumulate(e, axis=1)
            for q in range(M.shape[0]):
                k = np.searchsorted(M[q], s.el, side='left'); ok = (k > 0) & (k < r.size); kk = np.clip(k, 1, r.size - 1)
                e0, e1 = e[q, kk - 1], e[q, kk]; t = np.clip((s.el - e0) / np.maximum(e1 - e0, 1e-6), 0, 1)
                R[:, j0 + q] = np.where(ok, r[kk - 1] + t * (r[kk] - r[kk - 1]), np.inf)
        ok = np.isfinite(R); s.R = R
        if verbose: print('  dune: rays %.1fs' % (time.time() - t0), flush=True)
        # ---- shading of the visible sand
        E_, P_ = np.meshgrid(s.el, s.psi, indexing='ij')
        a = np.radians(-(P_ + 10.0)); rr = np.where(ok, R, 50.0)
        hs = (c[0] + np.cos(a) * rr).astype(np.float32); hl = (c[1] + np.sin(a) * rr).astype(np.float32)
        hy = (y0 + rr * np.tan(np.radians(E_))).astype(np.float32)
        d = 0.9
        gs = (T.sl(hs + d, hl) - T.sl(hs - d, hl)) / (2 * d); gl = (T.sl(hs, hl + d) - T.sl(hs, hl - d)) / (2 * d)
        n = np.stack([-gs, -gl, np.ones_like(gs)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
        Ld = np.array([math.cos(math.radians(m8.EL_M)), 0.0, math.sin(math.radians(m8.EL_M))], np.float32)
        ndl = n @ Ld
        # soft moon shadows: angular clearance toward the moon, marched on a 3x coarser grid (the ring shades its own
        # camera-facing slopes; only flanks at the gaps / frame edges and a few tops are really in moonlight)
        st = 3; hs3, hl3, hy3 = hs[::st, ::st], hl[::st, ::st], hy[::st, ::st]
        EL = math.radians(m8.EL_M); clr = np.full(hs3.shape, -90.0, np.float32)
        for t in np.geomspace(0.4, 700.0, 140):
            clr = np.maximum(clr, np.degrees(np.arctan2(T.sl(hs3 + t * math.cos(EL), hl3) - hy3, t)).astype(np.float32))
        shf = cv2.resize(smoothstep(0.5, -0.5, clr - m8.EL_M).astype(np.float32), (nP, nE), interpolation=cv2.INTER_LINEAR)
        # sky fill: open sky above, and the sky is brighter on the moon side -> faces turned toward the moon get more
        amb = (0.50 + 0.50 * n[..., 2]) * np.clip(1.0 + k_dir * n[..., 0], 0.5, 1.5)
        F = np.asarray(S.FIRE, np.float32); s.fire_sl = F
        dF = np.stack([F[0] - hs, F[1] - hl, F[2] - 0.25 - hy], -1); dd = np.linalg.norm(dF, axis=-1)
        fl = np.clip((n * dF).sum(-1) / np.maximum(dd, 1e-3), 0, 1) * (0.6 / (1 + (dd / 1.4) ** 2) + k_pool / (1 + (dd / 4.5) ** 2)) \
            + 0.4 / (1 + (dd / 0.7) ** 2)
        nz_ = cv2.resize(fbm_tile(512, 2.2, 31, kmin=2).astype(np.float32), (nP, nE))
        tex = 1.0 + 0.10 * (nz_ - nz_.mean()) / (nz_.std() + 1e-6)
        # slip-face grain-flow streaks: fine in azimuth, long down the fall line (~vertical in this map)
        st = fbm_tile(512, 2.0, 41, kmin=3).astype(np.float32); st = (st - st.mean()) / (st.std() + 1e-6)
        st = cv2.resize(st, (nP * 2, 64))[:, ::2]; st = cv2.resize(st, (nP, nE), interpolation=cv2.INTER_LINEAR)
        tex = tex * (1.0 + 0.07 * st)
        # sky fill: a little brighter toward the crest (open sky, thinner shadow of the ring), darker at the foot
        sk_c = np.interp(P_, s.psi_f, s.sky_f).astype(np.float32)
        hgt = np.clip(E_ / np.maximum(sk_c, 0.5), 0, 1)
        tex = tex * (0.72 + 0.38 * hgt ** 1.3)
        # soft sand ripples along the contours (very faint), only on the lit flanks
        rip = 0.93 + 0.07 * np.sin(hy / 0.55 * 2 * np.pi + 3.0 * nz_)
        lit = np.clip(ndl, 0, 1) ** 0.9 * rip * shf
        col = (SAND_AMB * k_amb)[None, None] * (amb * tex)[..., None] + (SAND_MOON * k_moon)[None, None] * lit[..., None] \
            + (FIRE_C * k_fire)[None, None] * fl[..., None]
        # internal crests: where a nearer ridge hides a farther one, the nearer crest gets a faint rim
        # (only ridges beyond ~60 m: the low banks behind the shore reeds would just draw scribbles)
        jump = np.zeros((nE, nP), bool); jump[:-1] = ok[:-1] & ok[1:] & (R[1:] > R[:-1] * 1.20) & (R[:-1] > 60.0)
        rim = np.zeros(nP, np.float32); cr = np.zeros((nE, nP), np.float32); dk = math.exp(-de / 0.07)
        for kq in range(nE - 1, -1, -1):
            rim = np.maximum(rim * dk, jump[kq].astype(np.float32)); cr[kq] = rim
        wa = 0.25 + 0.75 * np.exp(-((P_ - PSI_MOON) / 10.0) ** 2)
        col += (RIM_C * k_crest)[None, None] * (cr * wa * smoothstep(60.0, 110.0, np.where(ok, R, 0.0)))[..., None]
        dist = np.where(ok, R / np.cos(np.radians(E_)), np.inf).astype(np.float32)
        # fill texels above the skyline with the topmost sand colour (no dark fringe when sampling the edge)
        top = np.where(ok.any(0), nE - 1 - np.argmax(ok[::-1], axis=0), 0)
        rows = np.arange(nE)[:, None]
        fillc = col[top, np.arange(nP)]; filld = dist[top, np.arange(nP)]
        above = rows > top[None]
        col = np.where(above[..., None], fillc[None], col); dist = np.where(above, filld[None], dist)
        dist = np.where(np.isfinite(dist), dist, 1e4)
        s.col = np.ascontiguousarray(col.astype(np.float32)); s.dist = np.ascontiguousarray(dist.astype(np.float32))
        # ---- campfire: direction, distance, angular scale
        v = F - c; s.fd = float(np.linalg.norm(v)); dh = math.hypot(v[0], v[1])
        s.fpsi = -math.degrees(math.atan2(v[1], v[0])) - 10.0; s.fel = math.degrees(math.atan2(v[2], dh)); s.fdh = dh
        s.smk = fbm_tile(256, 2.0, 37, kmin=2).astype(np.float32); s.smk = (s.smk - s.smk.mean()) / (s.smk.std() + 1e-6)
        if verbose:
            print('  dune: shaded %.1fs | skyline under the moon %.2f deg | fire psi %.2f el %.2f d %.1f m' % (
                time.time() - t0, float(np.interp(PSI_MOON, s.psi_f, s.sky_f)), s.fpsi, s.fel, s.fd), flush=True)

    def skyline(s, psi): return np.interp(psi, s.psi_f, s.sky_f)

    def composite(s, col, az, el, fp, moon_dir=None, Dd=None):
        """composite the dune (+ fire, smoke) over sky colours col (n,3) for directions (az = uw9 yaw, el) in degrees;
        fp = pixel footprint in degrees.  Returns (col, solid alpha, distance)."""
        u = (az - s.psi[0]) / s.dpsi; v = el / s.de
        inside = (u > -1) & (u < s.psi.size) & (el > -1.0)
        dc = samp(s.col, u, np.clip(v, 0, s.el.size - 1)); dist = samp(s.dist, u, np.clip(v, 0, s.el.size - 1))
        sk = s.skyline(az); w = np.maximum(fp, 1e-3)
        al = np.clip((sk - el) / w + 0.5, 0, 1) * inside
        wr = np.maximum(0.10, fp)
        wa = 0.22 + 0.78 * np.exp(-((az - PSI_MOON) / 9.0) ** 2)
        rim = s.k_rim * wa * np.exp(-np.clip(sk - el, 0, None) / wr) * (0.10 / wr) * al
        out = col * (1 - al)[:, None] + dc * al[:, None] + RIM_C[None] * rim[:, None]
        if s.k_cg > 0:          # soft silver just under the crest next to the moon (backlit grains + veiling glow)
            cg = s.k_cg * np.exp(-((az - PSI_MOON) / 7.0) ** 2) * np.exp(-np.clip(sk - el, 0, None) / 0.45) * al
            out = out + RIM_C[None] * cg[:, None]
        # ---- campfire on the crest: flame (bright core -> bloom does the halo), glow in the air, smoke wisp
        mx = (az - s.fpsi) * math.pi / 180 * s.fdh * -1.0          # metres, + = screen right (uw9 yaw decreases to the right)
        my = (el - s.fel) * math.pi / 180 * s.fd                   # metres above the fire point
        near = (np.abs(mx) < 30) & (my > -6) & (my < 30)
        if near.any():
            x_, y_ = mx[near], my[near]
            fpm = fp[near] * math.pi / 180 * s.fd if np.ndim(fp) else fp * math.pi / 180 * s.fd
            sx = np.sqrt(0.11 ** 2 + (0.5 * fpm) ** 2); sy = np.sqrt(np.where(y_ > 0.25, 0.42, 0.20) ** 2 + (0.5 * fpm) ** 2)
            I = np.exp(-(x_ / sx) ** 2 - ((y_ - 0.25) / sy) ** 2) * (0.11 * 0.3 / (sx * sy))
            core = np.exp(-(x_ / (sx * 0.6)) ** 2 - ((y_ - 0.18) / (sy * 0.6)) ** 2) * (0.11 * 0.3 / (sx * sy))
            fcol = (FLAME_OUT[None] * (18.0 * I)[:, None] + FLAME_IN[None] * (30.0 * core)[:, None]) * s.k_flame   # bright core -> bloom halo
            rr = np.hypot(x_, y_ - 0.3)
            glow = FIRE_C[None] * (s.k_glow * (0.060 * np.exp(-rr / 2.0) + 0.018 * np.exp(-rr / 8.0)))[:, None]
            # smoke: rises ~12 m, drifts right (toward the moon), thins out; lit from behind by the moon
            yy = np.clip(y_, 0, None); cx = 0.05 * yy ** 1.45; sw = 0.18 + 0.16 * yy
            nz = samp(s.smk, (x_ * 6.0 + 40) % 256, (y_ * 7.0 + 60) % 256)
            dens = 0.55 * np.exp(-yy / 7.0) * (1 - np.exp(-yy / 0.4)) * np.exp(-((x_ - cx - 0.25 * sw * nz) / sw) ** 2) * (0.75 + 0.35 * nz)
            dens = np.clip(dens, 0, 0.7) * (y_ > 0)
            dm = np.abs(az[near] - PSI_MOON) + np.abs(el[near] - m8.EL_M)
            o = out[near]
            # backlit by the moon: a pale, desaturated wisp a little brighter than the sky behind it; fire-lit underneath
            bl = o @ np.array([0.2126, 0.7152, 0.0722], np.float32)
            scol = (SMOKE_C / float(SMOKE_C @ np.array([0.2126, 0.7152, 0.0722], np.float32)))[None] \
                * (bl * (1.0 + s.k_smoke * (0.35 + 1.2 * np.exp(-dm / 4.0))))[:, None] + FIRE_C[None] * (0.05 * np.exp(-yy / 1.2))[:, None]
            o = o * (1 - dens)[:, None] + scol * dens[:, None]
            out[near] = o + fcol + glow
        return out, al, dist
