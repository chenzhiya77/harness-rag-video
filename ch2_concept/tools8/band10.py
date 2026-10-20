"""F8w v10 far-band preview: sky + 鸣沙山 (dune10) + far shore only, no water / leaves / bird.
python3 tools8/band10.py SS TAG Y0 Y1 [k=v ...]   rows Y0..Y1 in 1080 scale; TAG v9 = no dune; k=v -> DuneEnv kwargs
writes /tmp/ex/band_TAG.png (+ .npy HDR)."""
import sys, os, time, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from uw9r import *
from air9 import AirScene
import dune10
SS = float(sys.argv[1]); tag = sys.argv[2]; y0r, y1r = int(sys.argv[3]), int(sys.argv[4])
kw = {a.split('=')[0]: float(a.split('=')[1]) for a in sys.argv[5:]}
Wd, H0 = int(1920 * SS), int(1080 * SS)
CP = (2.2, 1.6); camA = make_cam((CP[0], YS + 0.10, CP[1]), 7.0, -12.0, 90.0, Wd, H0)
W = pond9(); TX = textures()
D = dune10.DuneEnv(camA.pos, **kw) if tag != 'v9' else None
A = AirScene(W, TX, camA, dune=D)
Dr = cam_rays(camA)[int(y0r * SS):int(y1r * SS)]; h, w = Dr.shape[:2]
t0 = time.time()
col = A.sky_full(Dr.reshape(-1, 3).astype(np.float64), camA.pos[1] - YS).reshape(h, w, 3)
print('sky %.1fs' % (time.time() - t0))
os.makedirs('/tmp/ex', exist_ok=True)
np.save('/tmp/ex/band_%s.npy' % tag, col)
col = bloom(col, 0.30)
disp = finish(col * 1.05, bg_top='#000000', bg_bot='#000000', vignette=0.0, grain=0.0, seed=3)
save(disp, '/tmp/ex/band_%s.png' % tag)
