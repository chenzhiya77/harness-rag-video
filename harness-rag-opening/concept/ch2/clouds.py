import numpy as np, cv2, math
from core import *

def fbm_tile(N, beta, seed, kmin=1.0):
    rng = np.random.default_rng(seed)
    kx = np.fft.fftfreq(N) * N; ky = np.fft.rfftfreq(N) * N
    K = np.sqrt(kx[:, None] ** 2 + ky[None, :] ** 2)
    amp = np.where(K >= kmin, (np.maximum(K, 1e-6)) ** (-beta / 2), 0)
    ph = rng.normal(0, 1, K.shape) + 1j * rng.normal(0, 1, K.shape)
    f = np.fft.irfft2(amp * ph, s=(N, N))
    f = (f - f.mean()) / f.std()
    return f.astype(np.float32)

def make_heightfield(N=1024, L=64.0, seed=1, cache='/data/ch2_concept/hf.npz'):
    import os
    if cache and os.path.exists(cache):
        z = np.load(cache); h = z['h']
    else:
        rng = np.random.default_rng(seed)
        base = fbm_tile(N, 4.2, seed, kmin=1.0) * 0.55
        h = base.copy() - 0.6
        texel = L / N
        yy, xx = np.mgrid[0:N, 0:N]
        def dome(cx, cz, r, ytop, flat=0.55):
            R = int(math.ceil(r / texel)) + 1
            ix, iz = int(cx / texel), int(cz / texel)
            xs = (np.arange(ix - R, ix + R + 1)) ; zs = (np.arange(iz - R, iz + R + 1))
            X, Z = np.meshgrid(xs, zs)
            dx = (X + 0.5) * texel - cx; dz = (Z + 0.5) * texel - cz
            q = r * r - dx * dx - dz * dz
            val = np.where(q > 0, ytop - r * flat + np.sqrt(np.maximum(q, 0)) * flat, -1e9)
            Xi, Zi = X % N, Z % N
            h[Zi, Xi] = np.maximum(h[Zi, Xi], val)
        def bump(cx, cz, r, amp):
            R = int(math.ceil(r / texel)) + 1
            ix, iz = int(cx / texel), int(cz / texel)
            X, Z = np.meshgrid(np.arange(ix - R, ix + R + 1), np.arange(iz - R, iz + R + 1))
            dx = (X + 0.5) * texel - cx; dz = (Z + 0.5) * texel - cz
            q = np.clip(1 - (dx * dx + dz * dz) / (r * r), 0, 1)
            h[Z % N, X % N] += amp * np.sqrt(q) * q ** 0.35
        for i in range(170):
            cx, cz = rng.uniform(0, L), rng.uniform(0, L); r = rng.uniform(2.3, 4.4)
            b = base[int(cz / texel) % N, int(cx / texel) % N]
            dome(cx, cz, r, b + r * 0.55 * rng.uniform(0.7, 1.0))
        for (cnt, rmin, rmax, a) in [(1100, 0.8, 1.6, 0.26), (3600, 0.35, 0.75, 0.13)]:
            for i in range(cnt):
                cx, cz = rng.uniform(0, L), rng.uniform(0, L); r = rng.uniform(rmin, rmax)
                bump(cx, cz, r, a * r * rng.uniform(0.6, 1.2))
        h = h + 0.035 * fbm_tile(N, 2.6, seed + 7, kmin=24)
        p = 16; hp = np.pad(h.astype(np.float32), p, mode='wrap')
        h = cv2.GaussianBlur(hp, (0, 0), 0.9)[p:-p, p:-p]
        if cache: np.savez(cache, h=h)
    h = h - np.percentile(h, 50)
    texel = L / N
    hp = np.pad(h, 24, mode='wrap'); hs = cv2.GaussianBlur(hp.astype(np.float32), (0, 0), 2.2)[24:-24, 24:-24]
    gz, gx = np.gradient(hs, texel)
    return dict(h=h.astype(np.float32), gx=gx.astype(np.float32), gz=gz.astype(np.float32), N=N, L=L,
                hmin=float(h.min()), hmax=float(h.max()))

def sample(tex, x, z, hf):
    N, L = hf['N'], hf['L']
    mx = ((x / L) % 1.0 * N).astype(np.float32); mz = ((z / L) % 1.0 * N).astype(np.float32)
    return cv2.remap(tex, mx, mz, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)

def render_clouds(cam, hf, Lm, res=0.5, steps=150, tmax=420.0, point_lights=(), fog_d=150.0, shadow_steps=14):
    W, H = int(cam.W * res), int(cam.H * res)
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    d = cam.ray((xs + 0.5) / res, (ys + 0.5) / res).astype(np.float32)
    dx, dy, dz = d[..., 0], d[..., 1], d[..., 2]
    cx, cy, cz = [np.float32(v) for v in cam.pos]
    hmax, hmin = hf['hmax'], hf['hmin']
    down = dy < -1e-4
    t0 = np.where(down, np.maximum((cy - hmax) / -np.minimum(dy, -1e-4), 0), 0).astype(np.float32)
    t1 = np.where(down, np.minimum((cy - hmin) / -np.minimum(dy, -1e-4), tmax), 0).astype(np.float32)
    hit = np.zeros((H, W), bool); th = np.full((H, W), np.inf, np.float32)
    tp = t0.copy(); dp_ = (cy + dy * tp) - sample(hf['h'], cx + dx * tp, cz + dz * tp, hf)
    jit = np.random.default_rng(0).random((H, W)).astype(np.float32)
    for k in range(1, steps + 1):
        f = (np.clip(k - jit * (k < steps), 0, steps) / steps) ** 1.6
        t = t0 + (t1 - t0) * f
        y = cy + dy * t
        hh = sample(hf['h'], cx + dx * t, cz + dz * t, hf)
        diff = y - hh
        new = (diff < 0) & (~hit) & down
        if new.any():
            tt = tp + (t - tp) * dp_ / np.maximum(dp_ - diff, 1e-6)
            th = np.where(new, tt, th); hit |= new
        tp = t; dp_ = diff
    tt = np.where(hit, th, 0)
    X = cx + dx * tt; Z = cz + dz * tt
    hh = sample(hf['h'], X, Z, hf); Y = hh
    gx = sample(hf['gx'], X, Z, hf); gz = sample(hf['gz'], X, Z, hf)
    Nn = np.stack([-gx, np.ones_like(gx), -gz], -1); Nn /= np.linalg.norm(Nn, axis=-1, keepdims=True)
    Lm = norm(Lm).astype(np.float32)
    ndl = (Nn * Lm).sum(-1)
    # soft shadows toward the moon
    shad = np.ones((H, W), np.float32)
    lxz = np.array([Lm[0], Lm[2]], np.float32); lxz_n = np.linalg.norm(lxz); lxz = lxz / lxz_n
    tanel = Lm[1] / lxz_n
    for j in range(1, shadow_steps + 1):
        sdist = 0.25 * (1.45 ** j)
        hs = sample(hf['h'], X + lxz[0] * sdist, Z + lxz[1] * sdist, hf)
        occ = (hs - (Y + 0.05 + sdist * tanel)) / (0.3 * sdist + 0.12)
        shad = np.minimum(shad, np.clip(1 - occ, 0, 1))
    shad = shad ** 1.5
    V = -d
    ndv = np.clip((Nn * V).sum(-1), 0, 1)
    hnorm = np.clip((Y - hmin) / (hmax - hmin), 0, 1)
    ao = 0.25 + 0.75 * hnorm ** 0.8
    c_sh, c_mid, c_lit, c_fog = hexlin('#262257'), hexlin('#5A55A8'), hexlin('#C9C3F2'), hexlin('#4B4590')
    sky = np.clip(0.5 + 0.5 * Nn[..., 1], 0, 1) * ao
    diff = np.clip((ndl + 0.15) / 1.15, 0, 1) ** 1.3 * (0.25 + 0.75 * shad)
    wrap = np.clip((ndl + 0.6) / 1.6, 0, 1) * (0.5 + 0.5 * shad)
    col = c_sh[None, None] * (1 - sky[..., None]) * 0.22 + c_mid[None, None] * sky[..., None] * 0.17
    col = col + c_lit[None, None] * (diff[..., None] * 0.95 + wrap[..., None] * 0.06)
    # silver lining when looking toward the moon
    fwd = np.clip((d * Lm).sum(-1), 0, 1)
    rim = (1 - ndv) ** 3 * fwd ** 6 * (0.3 + 0.7 * shad)
    col += c_lit[None, None] * rim[..., None] * 0.9
    # point lights (meteor)
    for (Pl, colL, I, rad) in point_lights:
        Lv = np.stack([Pl[0] - X, Pl[1] - Y, Pl[2] - Z], -1)
        dist = np.linalg.norm(Lv, axis=-1); Lv /= dist[..., None]
        nd = np.clip((Nn * Lv).sum(-1) * 0.7 + 0.3, 0, 1)
        col += colL[None, None] * (I * nd / (dist * dist + rad * rad))[..., None]
    # fog
    fogc = c_fog[None, None] * 0.42 * (1 - fwd[..., None] ** 6) + (0.5 * c_lit + 0.5 * c_fog)[None, None] * 0.8 * fwd[..., None] ** 6
    fg = 1 - np.exp(-tt / fog_d)
    col = col * (1 - fg[..., None]) + fogc * fg[..., None]
    col = np.where(hit[..., None], col, 0).astype(np.float32)
    alpha = hit.astype(np.float32)
    # beyond tmax but below horizon: fog continuation
    below = down & ~hit
    col = np.where(below[..., None], fogc, col)
    alpha = np.where(below, 1.0, alpha)
    col = cv2.resize(col, (cam.W, cam.H), interpolation=cv2.INTER_CUBIC)
    alpha = cv2.resize(alpha, (cam.W, cam.H), interpolation=cv2.INTER_LINEAR)
    depth = cv2.resize(np.where(hit, th, tmax).astype(np.float32), (cam.W, cam.H), interpolation=cv2.INTER_NEAREST)
    return np.maximum(col, 0), np.clip(alpha, 0, 1), depth
