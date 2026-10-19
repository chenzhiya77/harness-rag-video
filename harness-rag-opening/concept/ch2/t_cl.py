import time, math, numpy as np
from core import *; from clouds import *
t0=time.time(); hf=make_heightfield(); print('hf %.1fs'%(time.time()-t0), hf['hmin'], hf['hmax'])
sc=0.5; W,H=int(1920*sc),int(1080*sc)
cam=Cam((0,hf["hmax"]+1.6,0), fwd=(math.cos(math.radians(-22))*0.0+0.0, math.sin(math.radians(-22)), -math.cos(math.radians(-22))), vfov=62, W=W, H=H)
Lm = cam.ray(np.array(300*sc), np.array(105*sc))
print('moon dir', Lm)
t0=time.time(); col,a,dep=render_clouds(cam,hf,Lm,res=0.5); print('clouds %.1fs'%(time.time()-t0))
hdr=col*1.0
d=finish(bloom(hdr*1.2),bg_top='#120F33',bg_bot='#120F33',vignette=0.3)
save(d,'out/t_cl.png')
