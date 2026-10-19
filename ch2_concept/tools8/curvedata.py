import numpy as np, math, m8
from m8 import Cam, cam_pos, cam_rot, bird_pos, vfov, vf2mm, moon_state, subject_share
t = np.arange(40.0, 58.0001, 1/60)
C = cam_pos(t); phi, pit = cam_rot(t); B = bird_pos(t)
cv = np.linalg.norm(np.gradient(C, t, axis=0), axis=1); bv = np.linalg.norm(np.gradient(B, t, axis=0), axis=1)
T = m8.tau(t); bvs = np.linalg.norm(np.gradient(B, T, axis=0), axis=1)   # story-time speed
prate = np.gradient(pit, t); yrate = np.gradient(phi, t)
ms = np.array([moon_state(x) for x in t[::3]])
# spans of moon states
spans = []; cur = ms[0]; st = t[0]
for x, m in zip(t[::3], ms):
    if m != cur: spans.append((st, x, int(cur))); cur = m; st = x
spans.append((st, t[-1], int(cur))); print('moon spans', [(round(a,2), round(b,2), m) for a, b, m in spans])
for x in (40, 44, 44.6, 45.0, 45.55, 45.7, 46.0, 46.3, 46.6, 47.0, 47.3, 47.7, 48.1, 48.6, 49.0, 49.5, 49.85, 50.0, 50.5, 51.0, 51.5, 52.0, 52.5, 53.3, 54.0, 56.0, 57.0, 58.0):
    i = int(round((x - 40) * 60)); sh, d = subject_share(x)
    c = Cam(x); fd = np.linalg.norm(m8.FACE - c.pos); fsh = 2 * m8.FACE_R * c.F / fd / c.H
    print('%.2f cam (%.2f,%.2f,%.2f) pit %+.1f phi %+.1f %.1fmm v %.2f | bird y %.2f v %.2f (story %.2f) share %.1f%% d %.1f | face %.1f%% | prate %+.0f yrate %+.0f' % (
        x, *C[i], pit[i], phi[i], vf2mm(vfov(x)[0]), cv[i], B[i, 2], bv[i], bvs[i], 100 * sh, d, 100 * fsh, prate[i], yrate[i]))
print('max |pitch rate| 43.6-47.3: %.0f at %.2f' % (np.abs(prate[(t>43.6)&(t<47.3)]).max(), t[(t>43.6)&(t<47.3)][np.argmax(np.abs(prate[(t>43.6)&(t<47.3)]))]))
print('max cam v %.1f at %.2f' % (cv.max(), t[np.argmax(cv)]), 'max bird screen v %.1f at %.2f' % (bv[t<49.5].max(), t[t<49.5][np.argmax(bv[t<49.5])]))
