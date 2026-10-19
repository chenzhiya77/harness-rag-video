import math, numpy as np, cv2
from core import *
LIGHT = np.array([-0.45, -0.55, 0.70]); LIGHT = LIGHT / np.linalg.norm(LIGHT)

def lotus_bloom2(R, sc, rng, open_frac=1.0, ss=2, pod_glow=0.5):
    """top-view lotus: ovate cupped petals in 3 rings, stamen fringe, golden seed pod.
    returns premultiplied col, alpha, emissive (all at final resolution)."""
    S = int(2.3 * R * ss) | 1
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    c = S / 2; X = (xx + 0.5 - c) / (R * ss); Y = (yy + 0.5 - c) / (R * ss)
    rr = np.hypot(X, Y)
    col = np.zeros((S, S, 3), np.float32); al = np.zeros((S, S), np.float32)
    Lxy = -np.array([LIGHT[0], LIGHT[1]]); Lxy /= np.linalg.norm(Lxy)     # direction away from the light
    tip, mid, base = hexlin('#D9487E'), hexlin('#F29BBD'), hexlin('#FFF1F4')
    f = open_frac
    def petal(phi, s0, Lp, Wp, light, a=0.5, b=0.8, lift=0.0):
        nonlocal col, al
        ca, sa = math.cos(phi), math.sin(phi)
        s = X * ca + Y * sa; t = -X * sa + Y * ca
        q = (s - s0) / Lp
        qm = a / (a + b)
        qc = np.clip(q, 1e-4, 1 - 1e-4)
        w = Wp * (qc / qm) ** a * ((1 - qc) / (1 - qm)) ** b
        tn = t / np.maximum(w, 1e-4)
        inside = (np.abs(tn) < 1) & (q > 0) & (q < 1)
        m = np.clip((w - np.abs(t)) * R * ss / 1.2, 0, 1) * (q > 0) * (q < 1)
        if m.max() <= 0: return
        g = np.clip(q, 0, 1)
        pc = mixc3(base, mid, smoothstep(0.28, 0.78, g)); pc = mixc3(pc, tip, smoothstep(0.72, 1.0, g) * 0.85)
        # cupped petal: midrib ridge lighter, edges curl (darker band then bright translucent rim)
        ridge = 1 - np.abs(np.clip(tn, -1, 1))
        shade = 0.72 + 0.28 * ridge ** 0.6
        rim = smoothstep(0.78, 0.98, np.abs(np.clip(tn, -1, 1))) * smoothstep(0.2, 0.5, g)
        veins = 0.5 + 0.5 * np.cos(tn * np.pi * 6.5)
        pc = pc * (shade * (0.94 + 0.06 * veins))[..., None] + mid * (rim * 0.25)[..., None]
        # inner faces of petals pointing away from the light catch it
        dirl = ca * Lxy[0] + sa * Lxy[1]
        pc = pc * (0.70 + 0.30 * dirl + 0.08 * (1 - g))[..., None] * light
        # soft occlusion shadow from this petal onto what is below (toward lower right)
        mb = cv2.GaussianBlur(m, (0, 0), 0.035 * R * ss)
        Ms = np.float32([[1, 0, 0.02 * R * ss], [0, 1, 0.026 * R * ss]])
        mb = cv2.warpAffine(mb, Ms, (S, S))
        col = col * (1 - 0.35 * mb[..., None] * (1 - m[..., None]))
        col = col * (1 - m[..., None]) + pc * m[..., None]; al = al + m * (1 - al)
    if f <= 0.6:
        cd = np.clip((0.22 - rr) * R * ss / 1.5, 0, 1)
        cc = mixc3(base, mid, smoothstep(0.0, 0.22, rr) * 0.6) * (0.85 + 0.15 * smoothstep(0.22, 0.0, rr))[..., None]
        col = col * (1 - cd[..., None]) + cc * cd[..., None]; al = np.maximum(al, cd)
    n1 = 10; r1 = rng.uniform(0, 1)
    for k in range(n1):
        petal(r1 + k * 2 * np.pi / n1 + rng.uniform(-0.07, 0.07), 0.10 * f, (0.86 + rng.uniform(-0.05, 0.05)) * (0.45 + 0.55 * f), 0.30, 0.82)
    n2 = 8; r2 = r1 + np.pi / n1
    for k in range(n2):
        petal(r2 + k * 2 * np.pi / n2 + rng.uniform(-0.08, 0.08), 0.08 * f, (0.64 + rng.uniform(-0.04, 0.04)) * (0.5 + 0.5 * f), 0.27, 0.95)
    n3 = 6; r3 = rng.uniform(0, 1)
    for k in range(n3):
        petal(r3 + k * 2 * np.pi / n3 + rng.uniform(-0.1, 0.1), 0.06 * f, (0.42 + rng.uniform(-0.03, 0.03)) * (0.6 + 0.4 * f), 0.22 * (0.6 + 0.4 * f), 1.08)
    emis = np.zeros((S, S, 3), np.float32)
    if f > 0.6:
        st = np.zeros((S, S), np.float32); an = np.zeros((S, S), np.float32)
        for k in range(90):
            a = k * 2 * np.pi / 90 + rng.uniform(-0.03, 0.03)
            r0, r1_ = 0.165, 0.27 + rng.uniform(-0.03, 0.03)
            p0 = (c + math.cos(a) * r0 * R * ss, c + math.sin(a) * r0 * R * ss); p1 = (c + math.cos(a) * r1_ * R * ss, c + math.sin(a) * r1_ * R * ss)
            cv2.line(st, (int(p0[0] * 4), int(p0[1] * 4)), (int(p1[0] * 4), int(p1[1] * 4)), 0.8, max(1, int(0.006 * R * ss)), cv2.LINE_AA, 2)
            cv2.circle(an, (int(p1[0] * 4), int(p1[1] * 4)), max(1, int(0.012 * R * ss * 4)), 1.0, -1, cv2.LINE_AA, 2)
        st = np.maximum(st, an)
        stc = hexlin('#F6D27E')
        col = col * (1 - st[..., None]) + stc * (0.8 + 0.2 * an)[..., None] * st[..., None]; al = np.maximum(al, st)
        emis += stc * (an * 0.15)[..., None]
        pm = np.clip((0.165 - rr) * R * ss / 1.2, 0, 1)
        pod = mixc3(hexlin('#FFD27A'), hexlin('#C9902E'), smoothstep(0.03, 0.165, rr))
        pts = [(0, 0)] + [(0.07 * math.cos(a), 0.07 * math.sin(a)) for a in np.linspace(0, 2 * np.pi, 7, endpoint=False) + 0.3] + \
              [(0.125 * math.cos(a), 0.125 * math.sin(a)) for a in np.linspace(0, 2 * np.pi, 12, endpoint=False) + 0.1]
        dmin = np.min([np.hypot(X - a, Y - b) for a, b in pts], axis=0)
        hole = smoothstep(0.022, 0.014, dmin)
        hl = smoothstep(0.022, 0.012, np.min([np.hypot(X - a + 0.006, Y - b + 0.007) for a, b in pts], axis=0)) * (1 - hole)
        pod = pod * (1 - 0.55 * hole[..., None]) + hexlin('#FFF0C0') * (hl * 0.5)[..., None]
        rimp = smoothstep(0.12, 0.165, rr)
        pod = pod * (1 - 0.3 * rimp[..., None])
        col = col * (1 - pm[..., None]) + pod * pm[..., None]; al = np.maximum(al, pm)
        emis += hexlin('#FFC46B') * (pm * pod_glow * (1 - 0.6 * hole))[..., None]
    else:
        core = smoothstep(0.14, 0.03, rr) * al
        emis += hexlin('#FFE0C0') * (core * 0.25)[..., None]
    emis += hexlin('#FF9CC2') * (al * 0.05)[..., None]
    col = cv2.resize(col * al[..., None], (S // ss, S // ss), interpolation=cv2.INTER_AREA)
    emis = cv2.resize(emis, (S // ss, S // ss), interpolation=cv2.INTER_AREA)
    al = cv2.resize(al, (S // ss, S // ss), interpolation=cv2.INTER_AREA)
    return col, al, emis

def mixc3(a, b, t):
    t = np.asarray(t, np.float32)
    if t.ndim: t = t[..., None]
    return a * (1 - t) + b * t

if __name__ == '__main__':
    rng = np.random.default_rng(3)
    out = []
    for f, R in ((1.0, 300), (0.42, 160)):
        col, al, em = lotus_bloom2(R, 1.0, rng, open_frac=f)
        bg = np.ones(col.shape, np.float32) * hexlin('#0B2420') * 0.1
        hdr = bg * (1 - al[..., None]) + col * 0.42 + em
        out.append(aces(hdr) ** (1 / 2.2))
    a, b = out
    canvas = np.zeros((max(a.shape[0], b.shape[0]), a.shape[1] + b.shape[1], 3), np.float32)
    canvas[:a.shape[0], :a.shape[1]] = a; canvas[:b.shape[0], a.shape[1]:] = b
    save(canvas, '/tmp/lotus2.png')
