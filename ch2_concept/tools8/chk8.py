import numpy as np, math
import m8
from m8 import *
print('TUP %.3f VY0 %.2f VS0 %.2f launch speed %.2f at %.1f deg' % (TUP, VY0, VS0, math.hypot(VY0, VS0), math.degrees(math.atan2(VY0, VS0))))
print('apex tau %.3f screen %.3f' % (TA, tA), ' P_A', P_A.round(2), ' E', E.round(2), ' C_W', C_W.round(2))
print('dive: path %.2f m in %.2f s story, k %.2f, v0 %.1f v_end %.1f' % (LDIVE, TDIVE, KDIVE, KDIVE*m8._g[0], KDIVE*m8._g[-1]))
print('UW_A', UW_A.round(2), 'UW_B', UW_B.round(2), 'FACE', FACE.round(2), 'STEM_BASE', STEM_BASE.round(2))
for t in [40, 42, 44, 44.5, 45.0, 45.3, 45.55, 45.7, 46.0, 46.3, 46.6, 47.0, 47.3, 47.7, 48.1, 48.4, 48.7, 49.0, 49.3, 49.45, 49.5, 49.85, 50.0, 50.5, 51, 51.5, 52.5, 53.3, 54, 56, 57, 58]:
    c = Cam(t); B = bird_pos(t)[0]; q = c.proj(B)[0]; sh, d = subject_share(t)
    mq = c.proj_dir(MOON)[0]
    print('t %5.2f tau %6.3f sl %.2f | cam %6.2f %5.2f %6.2f phi %6.1f pit %6.1f vf %5.1f(%4.1fmm) | bird %5.2f %5.2f %5.2f scr(%5.0f,%5.0f) d %5.2f %4.1f%% | moon(%5.0f,%5.0f) st %d' % (
        t, tau(t), slow(t), *c.pos, c.phi, c.pitch, c.vf, vf2mm(c.vf), *B, q[0], q[1], d, 100*sh, mq[0], mq[1], moon_state(t)))
# angular rates
ts = np.arange(40.0, 58.0, 1/60)
ph, pt = cam_rot(ts)
dp = np.abs(np.diff(pt)) * 60; dh = np.abs(np.diff(ph)) * 60
for a, b in [(44, 45.7), (45.7, 46.6), (46.6, 48.1), (48.1, 49.5), (49.5, 51.5), (51.5, 54), (54, 58)]:
    m = (ts[:-1] >= a) & (ts[:-1] < b)
    print('%.1f-%.1f  max pitch rate %.0f deg/s  max pan rate %.0f deg/s' % (a, b, dp[m].max(), dh[m].max()))
C = cam_pos(ts); v = np.linalg.norm(np.diff(C, axis=0), axis=1) * 60
for a, b in [(40, 44), (44, 47.7), (47.7, 49.5), (49.5, 51), (51, 54), (54, 58)]:
    m = (ts[:-1] >= a) & (ts[:-1] < b); print('cam speed %.1f-%.1f max %.1f m/s' % (a, b, v[m].max()))
for t in (57.0, 57.3, 57.5, 57.7, 57.9): print(t, moon_state(t))
