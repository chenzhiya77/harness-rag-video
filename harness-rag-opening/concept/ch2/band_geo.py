# 长河 / 河湾 geometry helpers (recovered: only the parts bendpond.py needs)
import os, sys, math, numpy as np, cv2
sys.path.insert(0, '/data/ch2_concept')
import frames6 as F6
from geo7 import M_PER_U
from core import Cam

def topdown_cam(alt_m, W, H, hdg=-82.0, ground=(0.0, 0.0)):
    from geo7 import VF
    p = math.radians(-89.5); h = math.radians(hdg)
    f = np.array([math.cos(h) * math.cos(p), math.sin(p), math.sin(h) * math.cos(p)])
    G = np.array([ground[0] / M_PER_U, 0.0, ground[1] / M_PER_U])
    return Cam(G - f * (alt_m / M_PER_U) / -f[1], fwd=f, vfov=VF, W=W, H=H)

# ---------------------------------------------------------------- 河湾: crescent belly kept, horns opened into arms that run out of frame
def _sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def bend_side(L, R=101.0, l1=55.0, l2=115.0, l3=140.0, l4=260.0, phi_f=8.0, n=900):
    """tangent angle phi(l) (rad) and centre-line offsets (ds, dn) for one side, l from 0..L (m).
    curvature 1/R (the crescent arc) for l<l1, reverses between l1..l2 and relaxes to 0 by l4 so the arm leaves at phi_f"""
    l = np.linspace(0, L, n)
    m1, m2 = (l1 + l2) / 2, (l3 + l4) / 2
    r = (m1 - math.radians(phi_f) * R) / (m2 - m1)
    k = (1 / R) * ((1 - _sstep(l1, l2, l)) + r * (_sstep(l3, l4, l) - _sstep(l1, l2, l)))
    phi = np.concatenate([[0], np.cumsum(0.5 * (k[1:] + k[:-1]) * np.diff(l))])
    ds = np.concatenate([[0], np.cumsum(0.5 * (np.cos(phi[1:]) + np.cos(phi[:-1])) * np.diff(l))])
    dn = -np.concatenate([[0], np.cumsum(0.5 * (np.sin(phi[1:]) + np.sin(phi[:-1])) * np.diff(l))])
    return l, phi, ds, dn

def bend_edges(hw_c=28.0, hw_a=16.5, lw=75.0, s_c=-14.1, n0=1.0, hdg=8.0, L=900.0, left=None, right=None, wob=1.0):
    """near (outer/convex) edge, far (inner) edge, centre line; world units.  left/right: dicts of bend_side kwargs (+ hw_a)"""
    left = dict(left or {}); right = dict(right or {})
    parts = []
    for side, kw in ((-1, left), (1, right)):
        ha = kw.pop('hw_a', hw_a)
        l, phi, ds, dn = bend_side(L, **kw)
        s = s_c + side * ds; nn_ = n0 + dn
        ns = side * np.sin(phi); nnv = np.cos(phi)                  # outward (near-side) normal in (s,n)
        hw = ha + (hw_c - ha) * np.exp(-(l / lw) ** 2)
        sl = side * l                                               # signed arc length -> wobble continuous across the belly
        hw = hw * (1 + wob * (0.05 * np.sin(sl / 37 + 0.5) + 0.03 * np.sin(sl / 13 + 1.7)))
        hwN = hw * (1 + wob * 0.04 * np.sin(sl / 23 + 2.2)); hwF = hw * (1 + wob * 0.04 * np.sin(sl / 29 + 0.9))
        parts.append((s, nn_, ns, nnv, hwN, hwF, side * l))
    def join(fn):
        a = fn(parts[0])[::-1]; b = fn(parts[1])[1:]
        return np.concatenate([a, b])
    s = join(lambda p: p[0]); nn_ = join(lambda p: p[1]); ns = join(lambda p: p[2]); nnv = join(lambda p: p[3])
    hwN = join(lambda p: p[4]); hwF = join(lambda p: p[5]); ll = join(lambda p: p[6])
    h = math.radians(hdg)
    def to3(S, N):
        x = S * math.cos(h) - N * math.sin(h); z = S * math.sin(h) + N * math.cos(h)
        return np.stack([x / M_PER_U + F6.T_W[0], np.zeros(len(x)), z / M_PER_U + F6.T_W[2]], 1)
    near = to3(s + hwN * ns, nn_ + hwN * nnv); far = to3(s - hwF * ns, nn_ - hwF * nnv)
    return near, far, to3(s, nn_), ll

def bend_poly(**kw):
    near, far, _, _ = bend_edges(**kw)
    return np.concatenate([near, far[::-1]])
