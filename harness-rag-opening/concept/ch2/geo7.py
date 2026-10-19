# geometry for the new F6b / F6c (top-down OTS dive through the cloud well)
import math, numpy as np
import frames6 as F6
from core import Cam, aim, norm

M_PER_U = 0.39                      # 1 world unit ~ 0.39 m  (pond ~172 m tip to tip)
CEIL = 925.0                        # cloud base (u) -> ~360 m
VF = 39.8                           # 28 mm on a 16:9 full-frame crop
DB = norm(np.array([0.139 * math.cos(math.radians(75)), -math.sin(math.radians(75)), -0.990 * math.cos(math.radians(75))]))
HC = F6.T_W - DB * (CEIL / -DB[1])  # where the beam leaves the cloud base

def shore_pts(n=720):
    th = np.linspace(-F6.PHI, F6.PHI, n)
    hw = F6.pond_hw(th)
    r = np.concatenate([F6.RC - hw, (F6.RC + hw)[::-1]]); t2 = np.concatenate([th, th[::-1]])
    x, z = F6.to_world(r * np.cos(t2), r * np.sin(t2))
    return np.stack([x, np.zeros_like(x), z], 1)

SH = shore_pts()
BC = np.array([SH[:, 0].min() + SH[:, 0].max(), 0, SH[:, 2].min() + SH[:, 2].max()]) * 0.5

def bbox_frac(cam):
    x, y, z = cam.project(SH)
    if (z <= 0).any(): return 9.0, None
    bb = (x.min(), y.min(), x.max(), y.max())
    return (bb[2] - bb[0]) * (bb[3] - bb[1]) / (cam.W * cam.H), bb

def ground_hit(cam, sx, sy):
    d = cam.ray(np.array(sx, float), np.array(sy, float))
    return cam.pos + d * (-cam.pos[1] / d[1])

def centre_look(C, W, H, roll=0.0, look=None, iters=6):
    """aim from C so that the SCREEN bbox of the pond is centred"""
    look = BC.copy() if look is None else look
    for _ in range(iters):
        cam = aim(C, look, W / 2, H / 2, vfov=VF, W=W, H=H, roll=roll)
        f, bb = bbox_frac(cam)
        if bb is None: break
        g1 = ground_hit(cam, 0.5 * (bb[0] + bb[2]), 0.5 * (bb[1] + bb[3]))
        look = look + (g1 - look)
    return cam

def ots_cam(yb, bsx, bsy, dist, W, H, roll=0.0, iters=6):
    """camera that sees the bird (on the beam at altitude yb) at screen (bsx,bsy), dist u away, pond bbox centred"""
    s = (HC[1] - yb) / -DB[1]
    B = HC + DB * s
    C = B - DB * dist
    for _ in range(iters):
        cam = centre_look(C, W, H, roll)
        rd = cam.ray(np.array(bsx), np.array(bsy))
        C = B - rd * dist
    return cam, B

def pitched_cam(rng_, pitch, heading, W, H, roll=0.0, iters=8):
    """camera at fixed pitch/heading, positioned so the screen bbox is centred, range rng_ to the centre ground point"""
    p = math.radians(pitch)
    f = np.array([heading[0] * math.cos(p), math.sin(p), heading[1] * math.cos(p)])
    G = BC.copy()
    for _ in range(iters):
        cam = Cam(G - f * rng_, fwd=f, vfov=VF, W=W, H=H, roll=roll)
        fr, bb = bbox_frac(cam)
        g1 = ground_hit(cam, 0.5 * (bb[0] + bb[2]), 0.5 * (bb[1] + bb[3]))
        G = G + (g1 - ground_hit(cam, W / 2, H / 2))
    return cam

def bisect(fn, frac, lo, hi, rising):
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        f, _ = bbox_frac(fn(mid))
        if (f > frac) == rising: hi = mid
        else: lo = mid
    return 0.5 * (lo + hi)

def solve_B(frac, bsx, bsy, dist, W, H, roll=0.0):
    yb = bisect(lambda y: ots_cam(y, bsx, bsy, dist, W, H, roll)[0], frac, 150.0, CEIL - 30, rising=False)
    return ots_cam(yb, bsx, bsy, dist, W, H, roll)

def solve_C(frac, pitch, W, H, roll=0.0):
    hd = norm(np.array([DB[0], DB[2]]))
    r = bisect(lambda q: pitched_cam(q, pitch, hd, W, H, roll), frac, 100.0, 900.0, rising=False)
    return pitched_cam(r, pitch, hd, W, H, roll)

if __name__ == '__main__':
    W, H = 1920, 1080
    print('DB', DB.round(4), 'HC', HC.round(1), 'BC', BC.round(1), 'shore x', SH[:, 0].min().round(1), SH[:, 0].max().round(1), 'z', SH[:, 2].min().round(1), SH[:, 2].max().round(1))
    camB, B = solve_B(1 / 9, 0.30 * W, 0.72 * H, 28.0, W, H)
    camC = solve_C(0.75, -78.0, W, H)
    for name, cam in (('B', camB), ('C', camC)):
        f, bb = bbox_frac(cam)
        T = cam.project(F6.T_W[None]); vp = cam.project((cam.pos + DB * 1e5)[None])
        print(name, 'cam', cam.pos.round(1), 'alt %.0f u (%.0f m)' % (cam.pos[1], cam.pos[1] * M_PER_U), 'pitch %.1f' % math.degrees(math.asin(cam.f[1])),
              'frac %.3f' % f, 'bbox', np.round(bb, 0), 'T', (round(float(T[0][0])), round(float(T[1][0]))), 'VP', (round(float(vp[0][0])), round(float(vp[1][0]))))
    print('bird B alt', B[1].round(1), 'off-axis', np.linalg.norm((camB.pos - B) - ((camB.pos - B) @ DB) * DB).round(2))
