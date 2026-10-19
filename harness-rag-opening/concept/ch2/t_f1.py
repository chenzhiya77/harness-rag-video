import sys, time, math, numpy as np
from core import *
t0=time.time(); G=build_galaxy(); print('build %.1fs'%(time.time()-t0), len(G['sp']), len(G['gp']), len(G['dp']))
sc=float(sys.argv[1]); W,H=int(1920*sc),int(1080*sc)
thT=math.atan2(T[2],T[0]); print('T',T,'thT',math.degrees(thT))
offs=[float(v) for v in sys.argv[2].split(',')]; kap=float(sys.argv[3]) if len(sys.argv)>3 else 30
ims=[]
for i,off in enumerate(offs):
    phi=thT+math.radians(off); e=math.radians(26); D=175
    pos=np.array([D*math.cos(e)*math.cos(phi), D*math.sin(e), D*math.cos(e)*math.sin(phi)])
    cam=aim(pos,(0,0,0),1180*sc,420*sc,vfov=52,W=W,H=H)
    t0=time.time(); hdr=render_galaxy(G,cam,K=10,kappa=kap); print('render %.1fs'%(time.time()-t0))
    lum=hdr.mean(-1); hdr*=0.35/np.percentile(lum,99.5)
    tx,ty,tz=cam.project(T[None]); print('off',off,'T screen',tx/sc,ty/sc)
    hdr=bloom(hdr); d=finish(hdr); ims.append(to_u8(d))
cv2.imwrite('out/sheet.png',cv2.cvtColor(np.vstack(ims),cv2.COLOR_RGB2BGR))
