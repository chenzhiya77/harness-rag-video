import os, sys, math, numpy as np, cv2
sys.path.insert(0, '/data/ch2_concept'); os.chdir('/data/ch2_concept')
import frames7 as F7m
import frames6 as F6
from geo7 import SH, M_PER_U
sc = 0.5
camB, camC = F7m.cams7(sc)
def mask_poly(cam, P, ss=4):
    x, y, z = cam.project(P)
    assert (z > 0).all()
    m = np.zeros((cam.H * ss, cam.W * ss), np.uint8)
    cv2.fillPoly(m, [np.round(np.stack([x, y], 1) * ss).astype(np.int32)], 1)
    return cv2.resize(m.astype(np.float32), (cam.W, cam.H), interpolation=cv2.INTER_AREA)
def disc_pts(D_m, n=720, notch=0.0):
    R = D_m / 2 / M_PER_U
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    cf = F6.campfire_pos(); thc = math.atan2(cf[2], cf[0])
    d = (th - thc + np.pi) % (2 * np.pi) - np.pi
    r = R * (1 + 0.035 * np.sin(3 * th + 1.0) + 0.02 * np.sin(7 * th + 2.0) + 0.012 * np.sin(13 * th + 0.4) - notch * np.exp(-(d / 0.30) ** 2))
    return np.stack([r * np.cos(th), np.zeros_like(th), r * np.sin(th)], 1)
area = lambda P: 0.5 * abs(np.dot(P[:, 0], np.roll(P[:, 2], 1)) - np.dot(P[:, 2], np.roll(P[:, 0], 1))) * M_PER_U ** 2
print('crescent area %.0f m2' % area(SH))
for D in (120, 130, 140, 150):
    P = disc_pts(D, notch=0.12)
    print('disc D %d m area %.0f m2 | F6b %.1f%% | F6c %.1f%%' % (D, area(P), 100 * mask_poly(camB, P).mean(), 100 * mask_poly(camC, P).mean()))
print('crescent | F6b %.1f%% | F6c %.1f%%' % (100 * mask_poly(camB, SH).mean(), 100 * mask_poly(camC, SH).mean()))
cf = F6.campfire_pos(); print('campfire', cf.round(1), 'dist from T %.0f m' % (math.hypot(cf[0], cf[2]) * M_PER_U))
