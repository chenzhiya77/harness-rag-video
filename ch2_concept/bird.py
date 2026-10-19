"""Stylised kingfisher (翠鸟) painter: back = entity cyan, belly = chunk amber."""
import numpy as np, cv2, math
from core import hexlin, smoothstep

def cr_closed(P, n=14):
    P = np.asarray(P, np.float64); N = len(P); out = []
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    for i in range(N):
        p0, p1, p2, p3 = P[(i - 1) % N], P[i], P[(i + 1) % N], P[(i + 2) % N]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return np.vstack(out)

def cr_open(P, n=40):
    P = np.asarray(P, np.float64)
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    segs = len(P) - 3
    for i in range(segs):
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        t = np.linspace(0, 1, n, endpoint=(i == segs - 1))[:, None]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return np.vstack(out)

def scallop(curve, nf, amp, outward_sign=1.0, sharp=0.6):
    """add rounded feather tips along a polyline (outward = left normal * sign)"""
    c = np.asarray(curve, np.float64)
    d = np.gradient(c, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-12
    nrm = np.stack([-d[:, 1], d[:, 0]], 1) * outward_sign
    s = np.linspace(0, 1, len(c))
    bump = np.abs(np.cos(np.pi * nf * s)) ** sharp
    return c + nrm * (amp * (bump - 0.85))[:, None]

# ---------------------------------------------------------------- profile geometry (body length = 1, x forward, y up)
BODY_K = [(0.700, 0.060), (0.680, 0.112), (0.632, 0.146), (0.568, 0.148), (0.514, 0.126), (0.470, 0.100), (0.400, 0.088),
        (0.320, 0.078), (0.245, 0.064), (0.190, 0.050), (0.160, 0.034), (0.164, 0.006), (0.204, -0.030), (0.266, -0.064),
        (0.344, -0.088), (0.432, -0.096), (0.522, -0.086), (0.592, -0.066), (0.650, -0.046), (0.690, -0.030), (0.708, 0.014)]
BODY = cr_closed(BODY_K, 10)
TAIL = cr_closed([(0.200, 0.050), (0.120, 0.060), (0.040, 0.070), (0.006, 0.066), (-0.006, 0.036), (0.004, 0.002), (0.040, -0.004), (0.120, 0.004), (0.200, 0.006)], 6)
BEAK = cr_closed([(0.690, 0.060), (0.780, 0.046), (0.880, 0.025), (0.962, 0.004), (0.958, -0.003), (0.880, 0.002), (0.780, -0.010), (0.690, -0.026)], 6)

LEAD = [(0.500, 0.086), (0.498, 0.160), (0.476, 0.240), (0.432, 0.318), (0.360, 0.392), (0.282, 0.448), (0.208, 0.482), (0.160, 0.492)]
TRAIL = [(0.160, 0.492), (0.150, 0.452), (0.165, 0.395), (0.190, 0.320), (0.214, 0.240), (0.240, 0.165), (0.262, 0.105), (0.290, 0.076)]

def wing_poly(raise_deg=0.0, length=1.0, base=(0.47, 0.085), spread=1.0, folded=False):
    """near wing outline (upper surface): returns polygon, leading edge, notch points, tip, wrist"""
    if folded:
        lead = cr_open([(0.50, 0.090), (0.44, 0.116), (0.34, 0.118), (0.24, 0.102), (0.15, 0.080)], 24)
        tb = cr_open([(0.15, 0.080), (0.20, 0.056), (0.30, 0.044), (0.40, 0.044), (0.47, 0.056)], 30)
        t1 = scallop(tb, 4.5, 0.010, -1.0)
        notches = [t1[min(len(t1) - 1, int((j + 0.5) / 4.5 * (len(t1) - 1)))] for j in range(4)]
        return np.vstack([lead, t1]), lead, np.array(notches), lead[-1], np.array([0.42, 0.11])
    lead = cr_open(LEAD, 26)
    tb = cr_open(TRAIL, 40)
    k = len(tb) * 3 // 7
    segs = ((tb[:k], 4.5, 0.026, 0.5), (tb[k:], 5.5, 0.016, 0.7))
    parts, notches = [], []
    for seg, nf, amp, sh in segs:
        t = scallop(seg, nf, amp, -1.0, sh); parts.append(t)
        for j in range(int(nf)):
            notches.append(t[min(len(t) - 1, int((j + 0.5) / nf * (len(t) - 1)))])
    P = np.vstack([lead] + parts)
    b = np.array(base); a = math.radians(raise_deg)
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    S = np.array([length, length * spread])
    T = lambda X: (np.asarray(X) - b) @ R.T * S + b
    return T(P), T(lead), T(np.array(notches)), T(lead[-1]), T(np.array((0.432, 0.318)))

def _raster(P, M, off, shape, ss):
    q = (np.asarray(P) @ M[:, :2].T + M[:, 2]) * ss - np.asarray(off) * ss
    m = np.zeros(shape, np.uint8)
    cv2.fillPoly(m, [np.round(q * 16).astype(np.int32)], 255, lineType=cv2.LINE_AA, shift=4)
    return m.astype(np.float32) / 255.0

def _ell(U, V, cx, cy, rx, ry, ang=0.0, soft=0.004):
    c, s = math.cos(ang), math.sin(ang)
    x = (U - cx) * c + (V - cy) * s; y = -(U - cx) * s + (V - cy) * c
    r = np.sqrt((x / rx) ** 2 + (y / ry) ** 2)
    return smoothstep(1.0 + soft / min(rx, ry), 1.0 - soft / min(rx, ry), r)

def _shade(mask, sig, L):
    """pillow normals from a blurred mask -> (lambert, rim factor)"""
    b = cv2.GaussianBlur(mask, (0, 0), sig)
    gy, gx = np.gradient(b)
    nz = np.full_like(b, 1.0 / max(sig, 1e-3) * 0.6)
    nx, ny = -gx, -gy
    nn = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny, nz = nx / nn, ny / nn, nz / nn
    lam = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1)
    edge = np.clip(1 - nz, 0, 1)
    return lam, edge, nx, ny

def kingfisher(scale, angle_deg=0.0, flip=False, wing='raised', ss=3, light=(-0.55, -0.75, 0.38), glow=1.0,
               wing_raise=0.0, wing_len=1.0, far_wing=True, seed=3, bubble=0.0):
    """Render a profile kingfisher. scale = px per body length.  Returns (rgb_premult, alpha, M) where
    M maps bird space -> canvas px (canvas includes margin).  angle: rotation in screen degrees (positive = beak down)."""
    a = math.radians(angle_deg)
    sx = -1.0 if flip else 1.0
    # bird -> screen (y down): rotate then scale
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    A = R @ np.diag([scale * sx, -scale])
    pts_all = [np.asarray(BODY), np.asarray(TAIL), np.asarray(BEAK)]
    WP, WL, WN, wtip, wwrist = wing_poly(wing_raise, wing_len, folded=(wing == 'folded'))
    pts_all.append(WP)
    FWP = None
    if far_wing and wing != 'folded':
        FWP, FWL, FWN, ftip, _ = wing_poly(wing_raise - 14, wing_len * 0.92, base=(0.50, 0.09))
        sh = np.array([0.055, 0.02]); FWP, FWL, FWN = FWP + sh, FWL + sh, FWN + sh
        pts_all.append(FWP)
    allp = np.vstack(pts_all) @ A.T
    mn = allp.min(0) - 0.12 * scale; mx = allp.max(0) + 0.12 * scale
    W = int(math.ceil(mx[0] - mn[0])); H = int(math.ceil(mx[1] - mn[1]))
    M = np.hstack([A, -mn[:, None]])            # bird -> canvas
    Ws, Hs = W * ss, H * ss
    # inverse map canvas(ss) -> bird coords
    Ai = np.linalg.inv(A)
    yy, xx = np.mgrid[0:Hs, 0:Ws].astype(np.float32)
    cxp = (xx + 0.5) / ss + mn[0]; cyp = (yy + 0.5) / ss + mn[1]
    U = Ai[0, 0] * cxp + Ai[0, 1] * cyp; V = Ai[1, 0] * cxp + Ai[1, 1] * cyp
    shape = (Hs, Ws)
    Mz = np.hstack([A, np.zeros((2, 1))]); off = mn
    m_body = _raster(BODY, Mz, off, shape, ss); m_tail = _raster(TAIL, Mz, off, shape, ss); m_beak = _raster(BEAK, Mz, off, shape, ss)
    m_wing = _raster(WP, Mz, off, shape, ss)
    m_fw = _raster(FWP, Mz, off, shape, ss) if FWP is not None else np.zeros(shape, np.float32)
    L = np.array(light, np.float64); L /= np.linalg.norm(L)
    px = scale * ss
    C = lambda h: hexlin(h).astype(np.float32)
    cy_d, cy_m, cy_l, azure = C('#16648C'), C('#2FA9D6'), C('#7FE3FF'), C('#B8F8FF')
    am_d, am_m, am_l = C('#C9601F'), C('#FFB04E'), C('#FFE0A6')
    cream = C('#FFF3E2'); ink = C('#120E22')
    # ---------------- body albedo
    split = 0.016 - 0.034 * np.clip((U - 0.16) / 0.52, 0, 1)
    back_t = smoothstep(-0.010, 0.012, V - split)
    vb = np.clip((split - V) / 0.09, 0, 1)
    belly = am_l * (1 - smoothstep(0.0, 0.5, vb))[..., None] + am_m * (smoothstep(0.0, 0.5, vb) * (1 - smoothstep(0.5, 1.0, vb)))[..., None] + am_d * smoothstep(0.5, 1.0, vb)[..., None]
    belly = belly * 0.85 + am_m * 0.15
    crown = smoothstep(0.50, 0.56, U) * smoothstep(0.088, 0.108, V)
    bars = 0.5 + 0.5 * np.sin(U * 260 + V * 40)
    backc = cy_m[None, None] * np.ones_like(U)[..., None]
    backc = backc * (1 - crown[..., None]) + (cy_d * (0.6 + 0.4 * bars[..., None]) + cy_l * 0.25 * bars[..., None]) * crown[..., None]
    # bright azure back stripe along the top edge (mantle to rump)
    top_line = np.interp(U, [0.16, 0.24, 0.32, 0.40, 0.478, 0.52], [0.040, 0.058, 0.070, 0.078, 0.088, 0.10])
    stripe = smoothstep(0.035, 0.0, np.abs(V - (top_line - 0.008))) * smoothstep(0.15, 0.2, U) * smoothstep(0.52, 0.46, U)
    backc = backc * (1 - stripe[..., None]) + azure * stripe[..., None]
    alb = belly * (1 - back_t[..., None]) + backc * back_t[..., None]
    # head patches
    cheek = _ell(U, V, 0.588, 0.060, 0.072, 0.022, math.radians(-6))
    lore = _ell(U, V, 0.672, 0.070, 0.016, 0.012)
    must = _ell(U, V, 0.604, 0.026, 0.090, 0.012, math.radians(-4))
    neck = _ell(U, V, 0.508, 0.058, 0.021, 0.032, math.radians(10))
    throat = _ell(U, V, 0.640, -0.012, 0.052, 0.024, math.radians(-14))
    for msk, col in ((throat, cream), (must, cy_d * 1.2), (cheek, am_m), (lore, am_l), (neck, cream)):
        alb = alb * (1 - msk[..., None]) + col * msk[..., None]
    eye = _ell(U, V, 0.636, 0.084, 0.018, 0.018)
    # ---------------- shading body
    lam, edge, nx, ny = _shade(np.maximum(m_body, m_tail * 0.0), 0.05 * px, L)
    emis_body = (am_m * 0.5 * (1 - back_t[..., None]) + cy_l * 0.18 * back_t[..., None]) * glow
    col_body = alb * (0.30 + 0.85 * lam[..., None]) + emis_body * 0.45
    rimf = np.clip(nx * L[0] + ny * L[1], 0, 1) * smoothstep(0.25, 0.9, edge)
    col_body += C('#E6F2FF') * (rimf ** 1.5 * 0.9)[..., None]
    col_body = col_body * (1 - eye[..., None]) + ink * eye[..., None]
    eh = _ell(U, V, 0.631, 0.089, 0.005, 0.005)
    col_body += C('#FFFFFF') * (eh * 1.6)[..., None]
    # tail
    tl, te, tnx, tny = _shade(m_tail, 0.02 * px, L)
    col_tail = (cy_d * 0.9 + cy_m * 0.1 * smoothstep(0.03, 0.05, V)[..., None]) * (0.35 + 0.8 * tl[..., None]) + cy_l * 0.12 * glow
    col_tail += C('#E6F2FF') * (np.clip(tnx * L[0] + tny * L[1], 0, 1) * smoothstep(0.3, 0.9, te) * 0.6)[..., None]
    # beak
    bl, be, bnx, bny = _shade(m_beak, 0.012 * px, L)
    ridge = smoothstep(0.012, 0.0, np.abs(V - np.interp(U, [0.69, 0.96], [0.048, 0.004])))
    col_beak = ink * (0.6 + 0.6 * bl[..., None]) + C('#55545E') * (ridge * 0.45)[..., None] + am_d * (0.25 * smoothstep(0.75, 0.70, U) * smoothstep(0.0, -0.015, V))[..., None]
    gape = smoothstep(0.003, 0.0, np.abs(V - np.interp(U, [0.69, 0.88], [0.012, 0.010]))) * smoothstep(0.88, 0.80, U)
    col_beak *= (1 - 0.6 * gape)[..., None]
    # ---------------- wings
    def to_c(X): return (np.asarray(X) @ A.T - mn) * ss
    def wing_col(mw, lead, notches, dark=1.0, spots_on=True):
        wl, we, wnx, wny = _shade(mw, 0.035 * px, L)
        img = np.full(shape, 255, np.uint8)
        cv2.polylines(img, [np.round(to_c(lead) * 4).astype(np.int32)], False, 0, 1, cv2.LINE_8, 2)
        dl = cv2.distanceTransform(img, cv2.DIST_L2, 5) / px
        dist = cv2.distanceTransform((mw > 0.5).astype(np.uint8), cv2.DIST_L2, 5) / px
        cov = smoothstep(0.115, 0.085, dl)
        marg = smoothstep(0.03, 0.012, dl)
        flight = 1 - cov
        tipdark = smoothstep(0.05, 0.0, dist) * flight
        base_c = C('#36B8E0') * cov[..., None] + C('#0F4A6E') * flight[..., None]
        base_c = base_c * (1 - marg[..., None]) + cy_l * marg[..., None]
        c = base_c * (0.34 + 0.85 * wl[..., None]) * dark
        c *= (1 - 0.35 * tipdark)[..., None]
        # separation lines notch -> towards leading edge (stop at coverts)
        lines = np.zeros(shape, np.float32)
        Lc = to_c(lead)
        for p in to_c(notches):
            j = np.argmin(((Lc - p) ** 2).sum(1)); q = p + (Lc[j] - p) * 0.62
            cv2.line(lines, tuple(np.round(p * 16).astype(int)), tuple(np.round(q * 16).astype(int)), 1.0, max(1, int(0.006 * px)), cv2.LINE_AA, 4)
        lines = cv2.GaussianBlur(lines, (0, 0), 0.5 * ss) * mw * smoothstep(0.06, 0.1, dl)
        # light edge just beside each separation line (feather vane edge)
        lit = cv2.GaussianBlur(np.roll(lines, (int(0.008 * px), int(0.004 * px)), (0, 1)), (0, 0), 0.8 * ss) * (1 - lines)
        c = c * (1 - 0.55 * lines[..., None]) + cy_l * (0.35 * lit * dark)[..., None]
        if spots_on:
            spots = np.zeros(shape, np.float32)
            Lw = np.asarray(lead); seg = np.cumsum(np.r_[0, np.linalg.norm(np.diff(Lw, axis=0), axis=1)])
            srng = np.random.default_rng(seed + 11)
            for row, off in enumerate((0.034, 0.066)):
                for s0 in np.arange(0.05 + 0.014 * row, seg[-1] * (0.72 - 0.2 * row), 0.034):
                    if srng.random() < 0.35: continue
                    s0 += srng.uniform(-0.008, 0.008); off_j = off + srng.uniform(-0.008, 0.008)
                    j = np.searchsorted(seg, s0); j = min(max(j, 1), len(Lw) - 1)
                    d = Lw[j] - Lw[j - 1]; d = d / (np.linalg.norm(d) + 1e-9); n = np.array([-d[1], d[0]])
                    pc = Lw[j] + n * off_j
                    rr = (0.0052 - 0.0012 * row) * srng.uniform(0.7, 1.1)
                    spots = np.maximum(spots, _ell(U, V, pc[0], pc[1], rr, rr * 0.8, srng.uniform(0, 3)))
            spots *= mw * cov
            c = c * (1 - spots[..., None] * 0.4) + C('#C9F7FF') * (spots * 0.45 * dark)[..., None]
        c += cy_l * (0.10 * glow) * mw[..., None]
        rim = np.clip(wnx * L[0] + wny * L[1], 0, 1) * smoothstep(0.3, 0.9, we)
        c += C('#E6F2FF') * (rim ** 1.4 * 0.8 * dark)[..., None]
        return c
    out = np.zeros((Hs, Ws, 3), np.float32); al = np.zeros(shape, np.float32)
    def comp(c, m):
        nonlocal out, al
        out = out * (1 - m[..., None]) + c * m[..., None]; al = al + m * (1 - al)
    if FWP is not None:
        comp(wing_col(m_fw, FWL, FWN, dark=0.5, spots_on=False), m_fw)
    comp(col_tail, m_tail)
    comp(col_body, m_body)
    comp(col_beak, m_beak)
    comp(wing_col(m_wing, WL, WN), m_wing)
    # down-sample
    out = cv2.resize(out * al[..., None], (W, H), interpolation=cv2.INTER_AREA)
    al = cv2.resize(al, (W, H), interpolation=cv2.INTER_AREA)
    tipc = (np.array(wtip) @ A.T - mn)
    headc = (np.array([0.63, 0.06]) @ A.T - mn)
    bellyc = (np.array([0.40, -0.04]) @ A.T - mn)
    return out, al, M, dict(tip=tipc, head=headc, belly=bellyc, beak=(np.array([1.0, 0.0]) @ A.T - mn),
                            tail=(np.array([0.0, 0.03]) @ A.T - mn), size=(W, H))

if __name__ == '__main__':
    import sys
    from core import aces, save, bloom
    col, al, M, info = kingfisher(560, angle_deg=30, wing='raised')
    H, W = al.shape
    bg = np.ones((H + 80, W + 80, 3), np.float32) * hexlin('#1A2240') * 0.6
    bg[40:40 + H, 40:40 + W] = bg[40:40 + H, 40:40 + W] * (1 - al[..., None]) + col
    bg = bloom(bg, 0.5)
    save(aces(bg) ** (1 / 2.2), 'out/t_bird.png')
    print(W, H)

# ---------------------------------------------------------------- top view (landing, wings half spread)
def kingfisher_top(scale, angle_deg=0.0, ss=3, light=(-0.45, -0.55, 0.70), spread=1.0, seed=5, glow=1.0, sweep=0.0, fold=0.0):
    """bird seen from above. bird space: x forward (beak), y to the bird's LEFT. returns (col, alpha, M, info)"""
    a = math.radians(angle_deg)
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    A = R @ np.diag([scale, -scale])       # y-left -> screen up when angle 0 ... (screen y down)
    body = cr_closed([(0.70, 0.0), (0.66, 0.084), (0.58, 0.104), (0.46, 0.108), (0.34, 0.094), (0.24, 0.066), (0.19, 0.0),
                      (0.24, -0.066), (0.34, -0.094), (0.46, -0.108), (0.58, -0.104), (0.66, -0.084)], 10)
    head = cr_closed([(0.80, 0.0), (0.77, 0.060), (0.70, 0.084), (0.62, 0.078), (0.58, 0.0), (0.62, -0.078), (0.70, -0.084), (0.77, -0.060)], 10)
    beak = cr_closed([(0.785, 0.030), (0.90, 0.016), (1.01, 0.002), (1.01, -0.002), (0.90, -0.016), (0.785, -0.030)], 6)
    tail = cr_closed([(0.26, 0.044), (0.16, 0.054), (0.08, 0.060), (0.065, 0.0), (0.08, -0.060), (0.16, -0.054), (0.26, -0.044)], 6)
    def wing(side):
        s = 1.0 if side > 0 else -1.0
        lo = np.array([(0.54, 0.07), (0.60, 0.20 * spread), (0.58, 0.34 * spread), (0.50, 0.47 * spread), (0.40, 0.56 * spread), (0.32, 0.60 * spread)])
        to = np.array([(0.32, 0.60 * spread), (0.27, 0.52 * spread), (0.25, 0.40 * spread), (0.26, 0.26 * spread), (0.30, 0.14 * spread), (0.36, 0.07)])
        if fold:   # stoop pose: wings swept back into an arrowhead, tips beside the tail
            lf = np.array([(0.565, 0.046), (0.515, 0.150), (0.42, 0.205), (0.31, 0.226), (0.17, 0.212), (0.0, 0.168)])
            tf = np.array([(0.0, 0.168), (0.08, 0.136), (0.16, 0.112), (0.235, 0.084), (0.28, 0.062), (0.32, 0.042)])
            lo = lo * (1 - fold) + lf * fold; to = to * (1 - fold) + tf * fold
        lo[:, 1] *= s; to[:, 1] *= s
        lead = cr_open([tuple(p) for p in lo], 22)
        tb = cr_open([tuple(p) for p in to], 34)
        if sweep:
            c0 = np.array([0.52, 0.07 * s]); aw = math.radians(sweep) * s
            Rw = np.array([[math.cos(aw), -math.sin(aw)], [math.sin(aw), math.cos(aw)]])
            lead = (lead - c0) @ Rw.T + c0; tb = (tb - c0) @ Rw.T + c0
        k = len(tb) * 4 // 9
        t1 = scallop(tb[:k], 4.5, 0.024 * (1 - 0.45 * fold), -s, 0.5); t2 = scallop(tb[k:], 5.5, 0.015 * (1 - 0.45 * fold), -s, 0.7)
        notches = []
        for seg, nf in ((t1, 4.5), (t2, 5.5)):
            for j in range(int(nf)): notches.append(seg[min(len(seg) - 1, int((j + 0.5) / nf * (len(seg) - 1)))])
        return np.vstack([lead, t1, t2]), lead, np.array(notches)
    WL_, WR_ = wing(1), wing(-1)
    allp = np.vstack([body, head, beak, tail, WL_[0], WR_[0]]) @ A.T
    mn = allp.min(0) - 0.1 * scale; mx = allp.max(0) + 0.1 * scale
    W = int(math.ceil(mx[0] - mn[0])); H = int(math.ceil(mx[1] - mn[1]))
    M = np.hstack([A, -mn[:, None]])
    Ws, Hs = W * ss, H * ss
    Ai = np.linalg.inv(A)
    yy, xx = np.mgrid[0:Hs, 0:Ws].astype(np.float32)
    cxp = (xx + 0.5) / ss + mn[0]; cyp = (yy + 0.5) / ss + mn[1]
    U = Ai[0, 0] * cxp + Ai[0, 1] * cyp; V = Ai[1, 0] * cxp + Ai[1, 1] * cyp
    shape = (Hs, Ws); Mz = np.hstack([A, np.zeros((2, 1))]); off = mn
    C = lambda h: hexlin(h).astype(np.float32)
    L = np.array(light, np.float64); L /= np.linalg.norm(L)
    px = scale * ss
    cy_d, cy_m, cy_l, azure = C('#16648C'), C('#2FA9D6'), C('#7FE3FF'), C('#B8F8FF')
    am_m = C('#FFB04E'); cream = C('#FFF3E2'); ink = C('#120E22')
    out = np.zeros((Hs, Ws, 3), np.float32); al = np.zeros(shape, np.float32)
    def comp(c, m):
        nonlocal out, al
        out = out * (1 - m[..., None]) + c * m[..., None]; al = al + m * (1 - al)
    def to_c(X): return (np.asarray(X) @ A.T - mn) * ss
    # tail
    m = _raster(tail, Mz, off, shape, ss); l_, e_, nx_, ny_ = _shade(m, 0.02 * px, L)
    comp(cy_d * (0.4 + 0.8 * l_[..., None]) + cy_l * 0.08, m)
    def draw_wings():
      nonlocal out, al
      for (WP, lead, notches) in (WL_, WR_):
          mw = _raster(WP, Mz, off, shape, ss)
          wl, we, wnx, wny = _shade(mw, 0.03 * px, L)
          img = np.full(shape, 255, np.uint8)
          cv2.polylines(img, [np.round(to_c(lead) * 4).astype(np.int32)], False, 0, 1, cv2.LINE_8, 2)
          dl = cv2.distanceTransform(img, cv2.DIST_L2, 5) / px
          cov = smoothstep(0.12, 0.09, dl); marg = smoothstep(0.03, 0.012, dl)
          base_c = C('#36B8E0') * cov[..., None] + C('#0F4A6E') * (1 - cov)[..., None]
          base_c = base_c * (1 - marg[..., None]) + cy_l * marg[..., None]
          c = base_c * (0.38 + 0.8 * wl[..., None])
          lines = np.zeros(shape, np.float32)
          Lc = to_c(lead)
          for p in to_c(notches):
              j = np.argmin(((Lc - p) ** 2).sum(1)); q = p + (Lc[j] - p) * 0.6
              cv2.line(lines, tuple(np.round(p * 16).astype(int)), tuple(np.round(q * 16).astype(int)), 1.0, max(1, int(0.006 * px)), cv2.LINE_AA, 4)
          lines = cv2.GaussianBlur(lines, (0, 0), 0.5 * ss) * mw * smoothstep(0.07, 0.11, dl)
          c = c * (1 - 0.5 * lines[..., None])
          rngs = np.random.default_rng(seed); spots = np.zeros(shape, np.float32)
          for _ in range(16):
              j = rngs.integers(3, len(lead) - 3); d = lead[j + 1] - lead[j - 1]; d /= np.linalg.norm(d) + 1e-9
              n = np.array([-d[1], d[0]]); n = n if np.dot(n, np.array([0.45, 0]) - lead[j]) > 0 else -n
              pc = lead[j] + n * rngs.uniform(0.03, 0.08)
              spots = np.maximum(spots, _ell(U, V, pc[0], pc[1], 0.006, 0.005, rngs.uniform(0, 3)))
          c = c * (1 - 0.4 * spots[..., None] * mw[..., None]) + C('#C9F7FF') * (spots * mw * 0.45)[..., None]
          c += cy_l * 0.08 * glow
          rim = np.clip(wnx * L[0] + wny * L[1], 0, 1) * smoothstep(0.3, 0.9, we)
          c += C('#E6F2FF') * (rim ** 1.4 * 0.5)[..., None]
          comp(c, mw)
    if fold < 0.5: draw_wings()
    # body (back): cyan with azure stripe; amber flanks peeking
    m = _raster(body, Mz, off, shape, ss); bl, be, bnx, bny = _shade(m, 0.05 * px, L)
    flank = smoothstep(0.060, 0.088, np.abs(V)) * smoothstep(0.25, 0.35, U)
    stripe = smoothstep(0.022 + 0.026 * fold, 0.0, np.abs(V)) * smoothstep(0.2, 0.28, U) * smoothstep(0.62, 0.55, U)
    c = cy_m * (1 - flank[..., None]) + am_m * flank[..., None]
    stc = azure * (1 - fold) + C('#62DEFF') * fold
    c = c * (1 - stripe[..., None]) + stc * stripe[..., None]
    c = c * (0.35 + 0.8 * bl[..., None]) + cy_l * 0.12 * glow + stc * (stripe * (0.35 - 0.17 * fold) * glow)[..., None]
    comp(c, m)
    if fold >= 0.5: draw_wings()
    # head: crown bars, cheek orange, white neck patches
    m = _raster(head, Mz, off, shape, ss); hl, he, hnx, hny = _shade(m, 0.04 * px, L)
    bars = smoothstep(0.55, 1.0, 0.5 + 0.5 * np.sin(U * 240 + 9 * np.sin(V * 70)) * (0.6 + 0.4 * np.sin(V * 160)))
    c = cy_d * (0.8 + 0.2 * bars[..., None]) + cy_l * 0.22 * bars[..., None]
    for side in (1, -1):
        ch = _ell(U, V, 0.70, 0.068 * side, 0.05, 0.018); nk = _ell(U, V, 0.615, 0.074 * side, 0.016, 0.014)
        c = c * (1 - ch[..., None]) + am_m * ch[..., None]
        c = c * (1 - nk[..., None]) + cream * nk[..., None]
        ey = _ell(U, V, 0.705, 0.062 * side, 0.012, 0.010)
        c = c * (1 - ey[..., None]) + ink * ey[..., None]
    c = c * (0.4 + 0.8 * hl[..., None]) + cy_l * 0.08
    comp(c, m)
    m = _raster(beak, Mz, off, shape, ss); kl, ke, _, _ = _shade(m, 0.01 * px, L)
    comp(ink * (0.6 + 0.6 * kl[..., None]) + C('#55545E') * (smoothstep(0.006, 0.0, np.abs(V)) * 0.4)[..., None], m)
    out = cv2.resize(out * al[..., None], (W, H), interpolation=cv2.INTER_AREA)
    al = cv2.resize(al, (W, H), interpolation=cv2.INTER_AREA)
    return out, al, M, dict(size=(W, H), center=(np.array([0.45, 0.0]) @ A.T - mn))
