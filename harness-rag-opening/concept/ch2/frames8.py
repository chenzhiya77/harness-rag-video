# F6b / F6c with the 河湾: wide belly (潭) + two arms that follow the user's sketch out through the two top corners.
# Same cameras as frames7 (solved from the old crescent before anything is patched); terrain + water swapped via bendpond.
import sys, time, math, os
import numpy as np, cv2
from PIL import Image
sys.path.insert(0, '/data/ch2_concept'); os.chdir('/data/ch2_concept')
import frames7 as F7
from frames7 import *
import frames6 as F6
import bendpond as BP
from frames6 import _ts

LMAX = 360.0                                         # leaves / candidates out to this arc length (m)
ARM_LEAF = float(os.environ.get('ARM_LEAF', '0.10'))  # leaf density in the arms relative to the 潭
ARM_AURA = float(os.environ.get('ARM_AURA', '0.25'))

def install(cams):
    BP.init(cams)
    F6.pond_sd = BP.pond_sd; F6.terrain = BP.terrain; F7.pond_sd = BP.pond_sd
    F6.add_leaves = add_leaves8

def _area_old():
    th = np.linspace(-PHI, PHI, 4001)
    return 2 * RC * np.trapezoid(F6.pond_hw(th, False), th)
def _area_new():
    l = np.linspace(-LMAX, LMAX, 4001); hN, hF = BP.half_widths(l, True)
    return np.trapezoid(hN + hF, l) / BP.U ** 2

def add_leaves8(gcol, cam, sc, info):
    H, W = gcol.shape[:2]; F = cam.F; o = cam.pos
    water = info['water']
    rng = np.random.default_rng(12)
    dens0 = int(70000 / LS ** 2) / (2 * PHI * RC * WMAX)       # candidates per u² in the old sampler
    nL = int(dens0 * _area_new())
    LX, LZ, Ll = BP.water_samples(nL, lmax=LMAX, seed=12)
    dL = BP.pond_sd(LX, LZ)
    f1 = _ts('lf1', LX, LZ, 140.0, 256, 3.4, 51, 2); f2 = _ts('lf2', LX, LZ, 90.0, 256, 3.2, 52, 3)
    blobs = smoothstep(-0.35, 0.65, f1)
    chan = np.clip(1 - np.abs(f2) / 0.22, 0, 1) ** 2
    dT = np.hypot(LX - T_W[0], LZ - T_W[2])
    dens = np.clip(np.maximum(blobs * (1 - 0.9 * chan), smoothstep(52, 16, dT)), 0, 1)
    dens *= smoothstep(-1.5, -9.0, dL)
    wB = np.exp(-(np.abs(Ll) / 75.0) ** 2)
    dens *= ARM_LEAF + (1 - ARM_LEAF) * wB                       # 潭 full of leaves, arms mostly open water
    acc = (dL < -1.5) & (rng.random(len(LX)) < dens * 0.70) & (dT > 3.2)
    LX, LZ, dT = LX[acc], LZ[acc], dT[acc]
    lr = rng.uniform(0.32, 0.55, len(LX)) * LS
    LX = np.append(LX, T_W[0]); LZ = np.append(LZ, T_W[2]); dT = np.append(dT, 0.0); lr = np.append(lr, 0.60 * LS)
    PL = np.stack([LX, np.zeros_like(LX), LZ], 1)
    px_, py_, pz_ = cam.project(PL)
    rpx = lr * F / np.maximum(pz_, 1e-3)
    ok = (pz_ > 1) & (px_ > -rpx - 4) & (px_ < W + rpx + 4) & (py_ > -rpx - 4) & (py_ < H + rpx + 4)
    px_, py_, pz_, lr, LX, LZ, dT, rpx, PL = px_[ok], py_[ok], pz_[ok], lr[ok], LX[ok], LZ[ok], dT[ok], rpx[ok], PL[ok]
    dist = np.linalg.norm(PL - o[None], axis=1)
    sing = o[1] / dist
    qLv, _, _ = info['beam_q'](PL)
    litL = smoothstep(1.15, 0.55, qLv)
    lum = 0.55 + 0.45 * rng.random(len(px_))
    SS = 2
    can = np.zeros((H * SS, W * SS, 3), np.float32)
    inner = np.zeros((H * SS, W * SS), np.float32)
    for i in np.argsort(-pz_):
        cx, cy = int(round(px_[i] * SS * 16)), int(round(py_[i] * SS * 16))
        a = max(rpx[i] * SS, 0.8); b = max(a * float(sing[i]), 0.8)
        nang = float(hash01(LX[i], LZ[i], 9) * 360)
        cv2.ellipse(can, (cx, cy), (int(a * 16), int(b * 16)), 0, 0, 360, (1.0, float(lum[i]), float(litL[i])), -1, cv2.LINE_8, 4)
        if a > 5:
            cv2.ellipse(can, (cx, cy), (int(a * 16), int(b * 16)), nang, -9, 9, (0.0, 0.0, 0.0), -1, cv2.LINE_8, 4)
            cv2.ellipse(inner, (cx, cy), (int(a * 0.62 * 16), int(b * 0.62 * 16)), 0, 0, 360, 1.0, -1, cv2.LINE_8, 4)
        else:
            cv2.ellipse(inner, (cx, cy), (int(a * 16), int(b * 16)), 0, 0, 360, 0.0, -1, cv2.LINE_8, 4)
    edge = np.clip(can[..., 0] - cv2.erode(can[..., 0], np.ones((3, 3), np.uint8)), 0, 1)
    can = cv2.resize(can, (W, H), interpolation=cv2.INTER_AREA)
    inner = cv2.resize(inner, (W, H), interpolation=cv2.INTER_AREA)
    edge = cv2.resize(edge, (W, H), interpolation=cv2.INTER_AREA)
    cv_ = np.clip(can[..., 0], 0, 1) * water
    lum_px = can[..., 1] / np.maximum(can[..., 0], 1e-4); lit_px = can[..., 2] / np.maximum(can[..., 0], 1e-4)
    leafc = hexlin('#24493F') * (0.045 + 0.05 * lum_px[..., None]) + hexlin('#8CC4A6') * (0.30 * lit_px[..., None]) + hexlin('#9FB0D8') * 0.006
    leafc = leafc * (1 - 0.25 * inner[..., None]) + hexlin('#A9D6C2') * ((0.040 + 0.20 * lit_px) * edge)[..., None]
    gcol = gcol * (1 - cv_[..., None]) + leafc * cv_[..., None]
    info['leaves'] = dict(px=px_, py=py_, LX=LX, LZ=LZ, lit=litL, rpx=rpx, dT=dT, dist=dist)
    info['leafcov'] = cv_
    print('  leaves', len(px_), 'of', nL, 'candidates')
    return gcol

def add_pond_life8(hdr, cam, sc, info, lod):
    H, W = hdr.shape[:2]; F = cam.F; o = cam.pos
    Lv = info['leaves']; fa = info['fa']
    px, py, LX, LZ, lit, rpx, dT, dist = (Lv[k] for k in ('px', 'py', 'LX', 'LZ', 'lit', 'rpx', 'dT', 'dist'))
    vis = vis_test(info, px, py, dist, tol=0.05)
    h1, h2, h3 = hash01(LX, LZ, 1), hash01(LX, LZ, 2), hash01(LX, LZ, 3)
    att = (1 - fa[np.clip(py.astype(int), 0, H - 1), np.clip(px.astype(int), 0, W - 1)])
    star = lod == 'star'
    gm = vis & (h1 < 0.10 + 0.30 * lit)
    I = ((h2 ** 3) * 0.9 + 0.05) * (1 + 2.5 * lit) * att * (1.0 if star else 0.7)
    colr = np.where((h3 < 0.18)[:, None], hexlin('#9FEFFF')[None], np.where((h3 > 0.95)[:, None], hexlin('#FFD9A0')[None], hexlin('#E6EEFF')[None]))
    jx = (hash01(LX, LZ, 11) - 0.5) * rpx * 1.2; jy = (hash01(LX, LZ, 12) - 0.5) * rpx * 1.2
    g = splat(H, W, px[gm] + jx[gm], py[gm] + jy[gm], (colr[gm] * I[gm, None]).astype(np.float32))
    hdr += cv2.GaussianBlur(g, (0, 0), 0.5 * max(sc, 0.5) + 0.2)
    ent = vis & (hash01(LX, LZ, 4) < 0.11)
    ent |= (dT < 0.5)
    near = np.clip(1.0 - dT / 260.0, 0, 1)
    In = (0.30 + 0.70 * hash01(LX, LZ, 5)) * (0.35 + 0.65 * near) * (1 + 1.6 * lit) * att
    In = np.where(dT < 0.5, 3.0, In)
    gold = hash01(LX, LZ, 6) < 0.06
    ncol = np.where(gold[:, None], hexlin('#FFD27A')[None], np.where((hash01(LX, LZ, 7) < 0.4)[:, None], hexlin('#7FE3FF')[None], hexlin('#C9F6FF')[None]))
    lay = splat(H, W, px[ent], py[ent], (ncol[ent] * In[ent, None]).astype(np.float32))
    if star:
        hdr += cv2.GaussianBlur(lay, (0, 0), 0.7 * sc + 0.45) * 1.6 + cv2.GaussianBlur(lay, (0, 0), 4.0 * sc + 1.0) * 0.9 + cv2.GaussianBlur(lay, (0, 0), 16 * sc + 2) * 0.5
    else:
        hdr += cv2.GaussianBlur(lay, (0, 0), 0.6 * sc + 0.4) * 1.1 + cv2.GaussianBlur(lay, (0, 0), 5 * sc + 1) * 1.2 + cv2.GaussianBlur(lay, (0, 0), 22 * sc + 2) * 1.6
    Rth = 230.0
    idx = np.where(ent & (dT < Rth))[0]
    if star and len(idx) > 3:
        from collections import deque
        NX = np.stack([LX[idx], LZ[idx]], 1); NP = np.stack([px[idx], py[idx]], 1)
        i0 = int(np.argmin(dT[idx]))
        Dm = np.hypot(NX[:, None, 0] - NX[None, :, 0], NX[:, None, 1] - NX[None, :, 1]); np.fill_diagonal(Dm, 1e9)
        edges = set()
        for i in range(len(idx)):
            for j in np.argsort(Dm[i])[: (5 if i == i0 else 2)]:
                if Dm[i, j] < (75 if i == i0 else 48): edges.add((min(i, j), max(i, j)))
        adj = {i: [] for i in range(len(idx))}
        for (i, j) in edges: adj[i].append(j); adj[j].append(i)
        hop = np.full(len(idx), 99); hop[i0] = 0; dq = deque([i0])
        while dq:
            i = dq.popleft()
            for j in adj[i]:
                if hop[j] > hop[i] + 1: hop[j] = hop[i] + 1; dq.append(j)
        P0, P1, A_, C_ = [], [], [], []
        for (i, j) in edges:
            hm = min(hop[i], hop[j])
            if hm > 5: continue
            a = [0.60, 0.34, 0.20, 0.11, 0.06, 0.035][hm]
            fall = math.exp(-0.5 * float(dT[idx[i]] + dT[idx[j]]) / 160.0)
            P0.append(NP[i]); P1.append(NP[j]); A_.append(a * fall * (1.0 if star else 0.35)); C_.append(hexlin('#7FE3FF'))
        lay = seg_layer(H, W, P0, P1, A_, C_)
        hdr += cv2.GaussianBlur(lay, (0, 0), 0.5 * sc + 0.3) * 1.2 + cv2.GaussianBlur(lay, (0, 0), 3 * sc + 0.5) * 0.5
        info['graph'] = dict(NP=NP, hop=hop, i0=i0, idx=idx)
    bud = vis & (hash01(LX, LZ, 8) < 0.02 + 0.10 * smoothstep(110, 20, dT))
    lay = splat(H, W, px[bud] + jx[bud] * 0.5, py[bud] - rpx[bud] * 0.25, (np.repeat(hexlin('#FF9CC2')[None], bud.sum(), 0) * (0.5 + 0.5 * h2[bud, None]) * att[bud, None]).astype(np.float32))
    hdr += cv2.GaussianBlur(lay, (0, 0), 0.8 * sc + 0.4) * (1.6 if star else 0.9) + cv2.GaussianBlur(lay, (0, 0), 4 * sc + 1) * 0.5
    # fireflies over the 潭 and its shores (same count / brightness as before, now along the bend)
    rng = np.random.default_rng(31)
    nf = 110 if star else 200
    lf = rng.uniform(-115.0, 115.0, nf)
    hN, hF = BP.half_widths(lf, False)
    off = rng.normal(0, 1, nf) * 0.55 * np.where(rng.random(nf) < 0.5, hN, hF)
    fx, fz = BP.at(lf, off)
    fy = rng.uniform(1.0, 9.0, nf) + np.maximum(surf(fx, fz), 0)
    FP = np.stack([fx, fy, fz], 1)
    qx, qy, qz = cam.project(FP)
    fd = np.linalg.norm(FP - o[None], axis=1)
    okf = (qz > 1) & vis_test(info, qx, qy, fd, tol=0.0)
    for i in np.where(okf)[0]:
        s = float(np.clip(0.25 * F / fd[i], 0.35, 3.0))
        a = rng.uniform(0.15, 1.0) ** 2 * (0.35 if star else 0.22)
        add_gauss(hdr, qx[i], qy[i], s, hexlin('#FFD27A'), a)
        add_gauss(hdr, qx[i], qy[i], s * 5 + 1, hexlin('#FFB45C'), a * 0.04)
    # the 潭 breathes one soft aura; the arms only a little
    P = info['P']
    wB = BP.belly_w(P[..., 0], P[..., 2]).astype(np.float32)
    wpx = info['water'].astype(np.float32) * (ARM_AURA + (1 - ARM_AURA) * wB)
    aura = cv2.GaussianBlur(wpx * (0.5 + info['leafcov']), (0, 0), (14 if not star else 30) * sc + 2)
    hdr += aura[..., None] * hexlin('#5FD3E8') * (0.05 if not star else 0.016)

_FOOT0 = F7.foot_path
def foot_path8():
    Q = _FOOT0()
    d = BP.pond_sd(Q[:, 0], Q[:, 1], False)
    wet = np.where(d < 1.5)[0]
    return Q[: wet[0]] if len(wet) else Q

src = inspect_src = __import__('inspect').getsource(F7.cloud_iris).replace('def cloud_iris(', 'def cloud_iris8(').replace(
    're = np.hypot(nx, ny * 1.05) / math.sqrt(2)', 're = np.hypot(nx * KX8, ny * KY8) / math.sqrt(2)')
exec(src, F7.__dict__)
F7.KX8, F7.KY8 = float(os.environ.get('IRKX', '0.85')), 1.05

def annotate8(disp, which, sc, pts):
    img, dr = overlay_img(disp.shape[1], disp.shape[0])
    co = co_factory(dr, sc)
    S = lambda x, y: (x * sc, y * sc)
    Tx, Ty = pts['T']; bx, by = pts['bird']
    if which == 'B':
        ip = pts['iris']
        co(ip, (ip[0] + 250 * sc, ip[1] + 130 * sc), '刚穿出云底：残云像光圈围住画面，', anchor='rm', extra='从中心往外散开')
        pp = pts['pond']
        co(pp, (pp[0] + 210 * sc, pp[1] + 140 * sc), '湾心是一汪潭：最宽、最亮，远看是一团光')
        ap = pts['arm']
        co(ap, (ap[0] + 20 * sc, ap[1] + 240 * sc), '两臂顺着沙谷，', anchor='rm', extra='一直伸进两个上角的云里')
        co((bx - 40 * sc, by + 40 * sc), (bx - 150 * sc, by + 170 * sc), '翠鸟在左下三分之一：背对镜头、收翅，', anchor='rm', extra='头指向湾心，不挡水面')
        bp = pts['beam']
        co(bp, (bp[0] + 60 * sc, bp[1] + 200 * sc), '月光柱从左下汇向目标：鸟的路线 = 镜头轴线')
        if pts.get('fire'):
            fx, fy = pts['fire']
            co((fx, fy), (fx + 150 * sc, fy - 60 * sc), '沙脊上的篝火 = 开场的营地，', extra='一串足迹顺着沙坡走到岸边')
        co(S(1395, 22), S(1280, 98), '28mm · 俯 −73° · 离水面约 340 m', anchor='rm')
        disp = over(disp, img)
        disp = subtitle(disp, '切片化作翠鸟，扑向它提到的实体', scale=sc)
        disp = tag(disp, 'F6b · 0:30', '出云俯视 —— 河湾居中，两臂伸进两个上角', scale=sc)
    else:
        sp = pts['shore']
        co(sp, (0.068 * disp.shape[1], 0.89 * disp.shape[0]), '水面约占六成：两边还看得到岸，', anchor='lm', extra='知道自己在哪')
        cp = pts['const']
        co(cp, (cp[0] + 80 * sc, cp[1] + 125 * sc), '高处看像星图：', anchor='lm', extra='亮点 = 实体叶，细线 = 关系')
        co((bx + 25 * sc, by + 20 * sc), (bx + 160 * sc, by + 150 * sc), '翠鸟离开肩头，冲向中心，越飞越小')
        co((Tx + 18 * sc, Ty - 14 * sc), (Tx + 140 * sc, Ty - 150 * sc), '月光落在目标叶上：1.5 m 的叶 ≈ 鸟落下时的大小')
        co(S(1395, 22), S(1280, 98), '镜头 0.4 s 内刹车：90 → 45 m/s，开始回正到 −90°', anchor='rm')
        disp = over(disp, img)
        disp = subtitle(disp, '切片化作翠鸟，扑向它提到的实体', scale=sc)
        disp = tag(disp, 'F6c · 0:33', '水面过半 —— 主体交给河湾', scale=sc)
    return disp

def project1(cam, x, z, y=0.8):
    q = cam.project(np.array([[float(x), y, float(z)]]))
    return float(q[0][0]), float(q[1][0]), float(q[2][0])

if __name__ == '__main__':
    which = sys.argv[1]; sc = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
    tagn = os.environ.get('TAG', 'W')
    t0 = time.time()
    camB, camC = cams7(sc)                       # frozen cameras (old crescent bbox)
    install((camB, camC))
    F7.foot_path = foot_path8
    cam = camB if which == 'B' else camC
    W, H = cam.W, cam.H
    print('cam', cam.pos.round(1), 'pitch %.1f' % math.degrees(math.asin(cam.f[1])))
    hdr, info = F6.render_world(cam, sc, HC, dict(leaves=True, shadow=os.environ.get('SH', '1') == '1', sheen=float(os.environ.get('SHEEN', '0.020')),
                                                   key=0.17, amb=float(os.environ.get('AMB', '0.08')), mist=float(os.environ.get('MIST', '0.0025'))))
    print('world %.1fs  water %.1f%%' % (time.time() - t0, 100 * info['water'].mean()))
    lod = 'glow' if which == 'B' else 'star'
    add_pond_life8(hdr, cam, sc, info, lod)
    fire = F6.add_campfire(hdr, cam, sc, info)
    add_footprints(hdr, cam, sc, info)
    beam_volume7(hdr, cam, info, sc, amp=float(os.environ.get('BAMP', '1.0')), sat=float(os.environ.get('BSAT', '25' if which == 'B' else '35')))
    T2 = cam.project(T_W[None]); Tx, Ty = float(T2[0][0]), float(T2[1][0])
    vp = cam.project((cam.pos + DB * 1e5)[None]); vp = (float(vp[0][0]), float(vp[1][0]))
    pts = dict(T=(Tx, Ty), fire=fire, vp=vp)
    al_ir = None
    if which == 'B':
        S_ = 0.945 ** -1 * (3.1 * cam.F / 28.0)
        E = np.zeros_like(hdr)
        bird_xy = (0.30 * W, 0.72 * H)
        god_rays(hdr, vp, math.degrees(math.atan2(bird_xy[1] - vp[1], bird_xy[0] - vp[0])), sc, half=float(os.environ.get('GRH', '15')), amp=float(os.environ.get('GRA', '0.085')))
        binfo = bird_ots(E, sc, (0.30 * W, 0.72 * H), (Tx, Ty), S_, float(os.environ.get('SPR', '0.62')), trail_to=(-0.06 * W, 1.10 * H), trail_w=150 * sc, paste=False, fold=float(os.environ.get('FOLD_B', '0.85')))
        hdr += E
        al_ir = F7.cloud_iris8(hdr, sc, vp, R0=float(os.environ.get('IR', '0.72')))
        hdr += E * (0.55 * al_ir)[..., None]
        bird_paste(hdr, binfo)
        a0 = math.radians(-35)
        pts['iris'] = (vp[0] + 0.66 * math.cos(a0) * W / 2 * math.sqrt(2) * 0.80, vp[1] + 0.66 * math.sin(a0) * H / 2 * math.sqrt(2) * 0.80)
        bx_, bz_ = BP.at(np.array([20.0]), np.array([6.0])); pts['pond'] = project1(cam, bx_[0], bz_[0])[:2]
        ax_, az_ = BP.at(np.array([-200.0]), np.array([0.0])); pts['arm'] = project1(cam, ax_[0], az_[0])[:2]
        bp = np.array(binfo['bird']) * 0.35 + np.array([Tx, Ty]) * 0.65
        pts['beam'] = (float(bp[0]), float(bp[1]))
    else:
        sh = (0.30 * W, 0.72 * H)
        bc = (sh[0] + 0.45 * (Tx - sh[0]), sh[1] + 0.45 * (Ty - sh[1]))
        S_ = 0.945 ** -1 * (3.1 * cam.F / 62.0)
        binfo = bird_ots(hdr, sc, bc, (Tx, Ty), S_, 0.62, trail_to=None, trail_w=0, streak=(sh[0] - 0.05 * W, sh[1] + 0.08 * H), fold=float(os.environ.get('FOLD_C', '1.0')))
        x_, z_ = BP.shore_point(-55.0, outer=True, extra=2.5)    # near shore, left side
        pts['shore'] = project1(cam, x_, z_)[:2]
        g = info.get('graph'); c = []
        if g is not None:
            NP, hop = g['NP'], g['hop']
            c = [i for i in range(len(NP)) if hop[i] in (2, 3, 4) and Tx + 220 * sc < NP[i][0] < W - 400 * sc and Ty + 50 * sc < NP[i][1] < Ty + 260 * sc]
            c.sort(key=lambda i: (NP[i][0] - (Tx + 350 * sc)) ** 2 + (NP[i][1] - (Ty + 110 * sc)) ** 2)
        pts['const'] = tuple(NP[c[0]]) if c else (Tx + 350 * sc, Ty + 110 * sc)
    pts['bird'] = binfo['bird']
    disp = finish(bloom(hdr, 0.8), bg_top='#07061A', bg_bot='#0A1418', vignette=0.3, seed=6)
    save(disp, 'out/%s6%s_raw.png' % (tagn, which.lower()))
    np.save('out/%s6%s_water.npy' % (tagn, which.lower()), np.packbits(info['water']))
    if al_ir is not None: np.save('out/%s6%s_iris.npy' % (tagn, which.lower()), al_ir.astype(np.float16))
    print({k: (tuple(round(float(x), 1) for x in v) if isinstance(v, (tuple, list)) else v) for k, v in pts.items()})
    dl = annotate8(disp, which, sc, pts)
    if sc >= 0.99:
        Image.fromarray(to_u8(dl)).save('out/ch2_F6%s_bend.jpg' % ('b' if which == 'B' else 'c'), quality=92)
    save(dl, 'out/%s6%s_lab.png' % (tagn, which.lower()))
    print('done %.1fs' % (time.time() - t0))
