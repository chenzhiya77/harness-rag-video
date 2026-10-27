"""F8w base renders (air half + underwater half), cached for the overlay pass"""
import sys, os, time, math, pickle, numpy as np
from uw9r import *
from ov9 import *
from air9 import AirScene
import dune10
SS = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
t0 = time.time()
Wd, H0 = int(1920 * SS), int(1080 * SS)
P_['moon'] = 5.5; P_['amb'] = 11.0
CP = (2.2, 1.6); YAW, PITCH, VF = 7.0, -12.0, 90.0
W = move_lotus(pond9()); TX = textures()             # r25: the pink lotus just outside 玄奘's leaf (uw9r.move_lotus)
CV = 2                                         # cache version, read by f9w.py (2: r25, the lotus moved)
camA = make_cam((CP[0], YS + 0.10, CP[1]), YAW, PITCH, VF, Wd, H0)
camU = make_cam((CP[0], YS - 0.05, CP[1]), YAW, PITCH, VF, Wd, H0)
XC = np.array([-0.25, 0.30, 5.6])
opt = dict(faces={0: face_leak(amt=0.30)}, lamps=[], xflow=0.6, stem_rim=0.5, xstem=0.9, label_em=0.6, spot=(XC, 0.62, 1.5, 3.0))
ctx = make_ctx(W, TX, opt)
part = sys.argv[2] if len(sys.argv) > 2 else 'both'
if part in ('both', 'U'):
    hdrU, tr = render(ctx, camU, fro_w=int(560 * max(SS, 0.75)))
    np.save('/tmp/f9w_U%d_%d.npy' % (CV, Wd), hdrU.astype(np.float32))
    with open('/tmp/f9w_tr%d_%d.pkl' % (CV, Wd), 'wb') as f: pickle.dump(tr, f)
    print('U done %.1fs' % (time.time() - t0), flush=True)
if part in ('both', 'A'):
    # v10: far background = 鸣沙山 ridge + campfire from the previz terrain (F8W_V9=1 -> the v9 low far hills)
    dune = None if os.environ.get('F8W_V9') else dune10.DuneEnv(camA.pos)
    A = AirScene(W, TX, camA, dune=dune); hdrA = A.render()
    np.save('/tmp/f9w_A%d_%d.npy' % (CV, Wd), hdrA.astype(np.float32)); np.save('/tmp/f9w_TA%d_%d.npy' % (CV, Wd), A.T.astype(np.float32))
    print('A done %.1fs' % (time.time() - t0), flush=True)
