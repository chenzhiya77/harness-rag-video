#!/usr/bin/env python3
"""
第 27 轮（续三）· Ch2Camp 用的拆层：画布留边 + 会动的东西各成一层 + 火光 / 马灯的光单拆 + 火苗、围巾的帧
  python camp27_layers.py [ask] [--process | --expr]      （--process：不重渲，接着处理上次渲好、还没处理的；--expr：只重做表情帧）
camp24.py 渲 12 遍（挨个渲，约 20 分钟）：正常（黑底、白底；再渲火苗 60 帧、围巾 12 帧）；火光关、马灯关（CAMP_FIRE_GAIN / CAMP_LAMP_GAIN = 0，
只存被照亮的几层，黑底）；表情四对（黑底、白底，只存小黄鸭 / 马）：3.2 s 接住（小黄鸭「呆萌」、马「惊讶」，第 4 步）；回答（第 5 步）：
说话时嘴半开 / 全开（「呆萌」眼，马「开心」）、说完「眯眼笑」（F11）。
画布留边 400 / 64 / 700 / 800（CAMP_PAD），会动的东西各成一组（CAMP_MOTION=1，见 camp25_env）。
输出 out24/layers_motion/：
  <层>.npz      C 预乘线性颜色 / A / E 发光（半分辨率），float16；被火光照的层另有 CF / EF，被马灯照的另有 CL / EL（= 正常减去关掉以后，≥ 0）
  <层>_fNN.npz  火苗（fire_f01…f59）、围巾（user_f01…f11）的其余帧，小黄鸭、马的表情（duck_f01 呆萌、f02 / f03 说话嘴半开 / 全开、f04 眯眼笑；horse_f01 惊讶、f02 开心）：只存外框里的 C、A 和外框在画布上的位置 off
  <which>_layers.json  层序、类型、深度、叠法、有哪些附加（cf / cl / frames）、pad；<which>_info.json 关键帧的信息（含 motion：火星、问题、火苗亮度）
画框里：内容没变的层换回定稿（out24/layers/，用户层画框边 8 px 例外，见第 27 轮续二）；拆出东西的层（天、沙海、地面、缺口）用新渲的。
把底层和拆出来的层按原顺序叠回去（火苗、围巾取第 0 帧，火光、灯光取 1），照 camp24 收尾，和整帧渲染比（打印差多少级）
"""
import sys, os, json, subprocess, time, glob
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import camp25_layers as CL

WHICH = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else 'ask'
PROCESS_ONLY = '--process' in sys.argv
EXPR_ONLY = '--expr' in sys.argv
# the expressions, as frames 1.. of the duck / horse layers: (render tag, duck eye, beak open, horse eyeT, frames made: (layer, frame no.))
EXPRS = [('X', 'daimeng', 0.0, '4.95', (('duck', 1), ('horse', 1))),       # 3.2 s caught: 呆萌 eyes, the horse 惊讶
         ('X2', 'daimeng', 0.35, '5.3', (('duck', 2), ('horse', 2))),      # 63–64.5 s talking (beak half open), the horse 开心 after
         ('X3', 'daimeng', 0.75, '5.3', (('duck', 3),)),                  # talking (open)
         ('X4', 'miyanxiao', 0.0, '5.3', (('duck', 4),))]                 # 64.5 s on (F11): 眯眼笑
EXPR_FRAMES = {'duck': 5, 'horse': 3}
def expr_env(eye, beak, eyet, names):
    return dict(CAMP_DUCK_EYE=eye, CAMP_DUCK_BEAK=str(beak), CAMP_HORSE_EYET=eyet, CAMP_SAVE_GROUPS=','.join(names))
PAD = (400, 64, 700, 800)
PL, PT, PR, PB = PAD
W, H, HOR, F_PX, HC = 1920, 1080, 470, 1228.0, 1.6
CW, CH = W + PL + PR, H + PT + PB
OUT = os.path.join(HERE, 'out24', 'layers_motion') + os.sep
FRAME_DIR = os.path.join(HERE, 'out24', 'layers') + os.sep
FIRE_FRAMES, SCARF_FRAMES = 60, 12          # flames: a 2 s loop at 30 fps (round 27 decision 2); the scarf: 12 frames
foot = CL.foot
# draw order = camp24's in motion mode; kind / depth decide how a layer moves (Ch2Camp gl.ts); 'blend' is decided from the alpha
LAYERS = [
    ('sky', 'inf', None, '星空的底色（天光、地平线的光、火光映的一点暖）'),
    ('stars', 'inf', None, '星（Ch2Camp 里会闪）'),
    ('amber', 'inf', None, '#02 / #07'),
    ('sea', 'billboard', 400.0, '沙海：远山、三排沙丘、烽燧'),
    ('beacons', 'billboard', 400.0, '烽燧的火和烟'),
    ('caravan', 'billboard', 400.0, '驼队'),
    ('seawisps', 'billboard', 400.0, '沙丘脊上吹起的沙'),
    ('ground', 'ground', None, '崖顶地面：后沿、石堆路标、沙纹蹄印、光池和长影'),
    ('groundwisps', 'ground', None, '后沿吹起的沙、地上往缺口吹的沙'),
    ('notch', 'billboard', 3.6, '崖沿缺口：窟窗、栈道'),
    ('trickles', 'billboard', 3.6, '崖沿往下流的沙、光尘'),
    ('smoke', 'billboard', 4.8, '篝火的烟'),
    ('horse', 'billboard', foot(806), '马、水囊、马灯'),
    ('duck', 'billboard', foot(882), '小黄鸭、鞍袋'),
    ('bedroll', 'billboard', foot(946), '铺盖卷'),
    ('fire', 'billboard', foot(936), '篝火、石圈'),
    ('wood', 'billboard', foot(990), '柴堆'),
    ('sparks', 'billboard', foot(936), '火星（Ch2Camp 里用粒子重做，这层只作对照）'),
    ('text', 'tilt', (1604, 2.2, 875, 4.6), '问题（Ch2Camp 里逐字飞，这层只作对照）'),
    ('user', 'billboard', 1.8, '用户背影（失焦）'),
]
LIT = ['sky', 'ground', 'horse', 'duck', 'bedroll', 'wood', 'user']          # lit by the fire and / or the lantern
KEEP_FRAME = {'smoke', 'horse', 'duck', 'bedroll', 'fire', 'wood', 'sparks', 'text', 'user'}   # content unchanged: the approved frame stays
EDGE_BAND = {'user': 8}


def render(tag, bg, extra):
    env = dict(os.environ, PYTHONUTF8='1', CAMP_LAYERS=OUT, BG=str(bg), CAMP_TAG=tag, CAMP_MOTION='1', CAMP_PAD='%d,%d,%d,%d' % PAD, **extra)
    p = subprocess.run([sys.executable, os.path.join(HERE, 'camp24.py'), WHICH, '2'], cwd=HERE, env=env, capture_output=True)
    assert p.returncode == 0, p.stdout.decode('utf-8', 'replace')[-2000:] + p.stderr.decode('utf-8', 'replace')[-2000:]


def load(tag, name, bg):
    a = np.load(OUT + '%s_%s_bg%d.npy' % (tag, name, bg)).astype(np.float32)
    os.remove(OUT + '%s_%s_bg%d.npy' % (tag, name, bg))
    return a


def load_em(tag, name):
    a = np.load(OUT + '%s_%s_em.npy' % (tag, name)).astype(np.float32)
    os.remove(OUT + '%s_%s_em.npy' % (tag, name))
    return a


def process(name, kind, depth, label, man):
    """one group: C / A / E (+ firelight / lantern shares) -> <which>_<name>.npz, its frames -> <which>_<name>_fNN.npz; resumes when done before"""
    fy, fx, hy, hx = slice(PT, PT + H), slice(PL, PL + W), slice(PT // 2, PT // 2 + H // 2), slice(PL // 2, PL // 2 + W // 2)
    enc = lambda x: np.clip(np.maximum(x, 0) / (1 + np.maximum(x, 0)), 0, 1) ** (1 / 2.2) * 255
    out_npz = OUT + '%s_%s.npz' % (WHICH, name)
    rec = {'name': name, 'kind': kind, 'depth_m': depth, 'label': label}
    if os.path.exists(OUT + '%s_%s_bg0.npy' % (WHICH, name)):
        b0, b1 = load(WHICH, name, 0), load(WHICH, name, 1)
        E = load_em(WHICH, name)
        A = np.clip(1 - (b1 - b0).mean(-1), 0, 1); C = b0; del b1
        extra = {}
        for v, key in (('F0', 'F'), ('L0', 'L')):
            if not os.path.exists(OUT + '%s_%s_%s_bg0.npy' % (WHICH, v, name)): continue
            Cv = load(WHICH + '_' + v, name, 0); Ev = load_em(WHICH + '_' + v, name)
            dC, dE = np.maximum(C - Cv, 0), np.maximum(E - Ev, 0)
            if dC.max() > 1e-4 or dE.max() > 1e-4:
                extra['C' + key], extra['E' + key] = dC, dE
            del Cv, Ev
        if name in KEEP_FRAME and os.path.exists(FRAME_DIR + '%s_%s.npz' % (WHICH, name)):
            with np.load(FRAME_DIR + '%s_%s.npz' % (WHICH, name)) as z:
                Cf, Af, Ef = z['C'].astype(np.float32), z['A'].astype(np.float32), z['E'].astype(np.float32)
            band = np.zeros((H, W), bool); band[:, :8] = band[:, -8:] = band[-8:, :] = True
            dC_ = np.abs(enc(C[fy, fx]) - enc(Cf)).max(-1)
            man['seam_levels'][name] = {'colour_max': round(float(dC_[band].max()), 1), 'colour_mean_band': round(float(dC_[band].mean()), 3),
                                        'colour_mean_frame': round(float(dC_.mean()), 4)}
            k = EDGE_BAND.get(name, 0)
            if k:
                C[PT + k:PT + H - k, PL + k:PL + W - k], A[PT + k:PT + H - k, PL + k:PL + W - k] = Cf[k:-k, k:-k], Af[k:-k, k:-k]
            else:
                C[fy, fx], A[fy, fx] = Cf, Af
            E[hy, hx] = Ef
        np.savez_compressed(out_npz, C=C.astype(np.float16), A=A.astype(np.float16), E=E.astype(np.float16),
                            **{k_: v_.astype(np.float16) for k_, v_ in extra.items()})
        keys = list(extra)
    else:
        with np.load(out_npz) as z:
            C, A, E = z['C'].astype(np.float32), z['A'].astype(np.float32), z['E'].astype(np.float32)
            keys = [k_ for k_ in z.files if k_ in ('CF', 'CL')]
        print('%-12s (processed before)' % name, flush=True)
    rec['blend'] = 'add' if float(A.max()) < 0.05 else 'over'
    if 'CF' in keys: rec['cf'] = True
    if 'CL' in keys: rec['cl'] = True
    if name in EXPR_FRAMES:
        for tag, _, _, _, made in EXPRS:
            for n_, k_ in made:
                if n_ == name: expr_frame(name, C, A, tag, k_)
    nf = FIRE_FRAMES if name == 'fire' else SCARF_FRAMES if name == 'user' else EXPR_FRAMES.get(name, 0)
    if nf:
        rec['frames'] = nf
        for k_ in range(1, nf):
            r0, r1 = OUT + '%s_%s_f%02d_bg0.npz' % (WHICH, name, k_), OUT + '%s_%s_f%02d_bg1.npz' % (WHICH, name, k_)
            if os.path.exists(r0) and os.path.exists(r1):
                with np.load(r0) as z0, np.load(r1) as z1:
                    c0, c1, off = z0['img'].astype(np.float32), z1['img'].astype(np.float32), z0['off'].copy()
                np.savez_compressed(OUT + '%s_%s_f%02d.npz' % (WHICH, name, k_), C=c0.astype(np.float16), A=np.clip(1 - (c1 - c0).mean(-1), 0, 1).astype(np.float16), off=off)
                os.remove(r0); os.remove(r1)
            assert os.path.exists(OUT + '%s_%s_f%02d.npz' % (WHICH, name, k_)), 'missing frame %s %d' % (name, k_)
    man['layers'].append(rec)
    print('%-12s %s%s%s%s' % (name, rec['blend'], ' cf' if rec.get('cf') else '', ' cl' if rec.get('cl') else '', ' frames %d' % nf if nf else ''), flush=True)
    return C, A, E


def expr_frame(name, C, A, tag='X', k=1):
    """frame k of the duck / horse layer = an expression render (tag), cropped to where it differs from frame 0"""
    r0, r1 = OUT + '%s_%s_%s_bg0.npy' % (WHICH, tag, name), OUT + '%s_%s_%s_bg1.npy' % (WHICH, tag, name)
    if not (os.path.exists(r0) and os.path.exists(r1)): return
    b0, b1 = load(WHICH + '_' + tag, name, 0), load(WHICH + '_' + tag, name, 1)
    Ax = np.clip(1 - (b1 - b0).mean(-1), 0, 1); Cx = b0; del b1
    enc = lambda x: np.clip(np.maximum(x, 0) / (1 + np.maximum(x, 0)), 0, 1) ** (1 / 2.2) * 255
    d = np.maximum(np.abs(enc(Cx) - enc(C)).max(-1), np.abs(Ax - A) * 255)
    # the eyes are the big blobs; the horse's Remotion render also differs by a few stray anti-aliasing specks: leave those out
    n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.dilate((d > 2.0).astype(np.uint8), np.ones((5, 5), np.uint8)))
    big = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= 0.25 * st[1:, cv2.CC_STAT_AREA].max() and d[lab == i].max() >= 20]
    xs = np.r_[[st[i, 0] for i in big], [st[i, 0] + st[i, 2] for i in big]]; ys = np.r_[[st[i, 1] for i in big], [st[i, 1] + st[i, 3] for i in big]]
    x0, x1 = max(0, xs.min() - 8), min(CW, xs.max() + 8); y0, y1 = max(0, ys.min() - 8), min(CH, ys.max() + 8)
    np.savez_compressed(OUT + '%s_%s_f%02d.npz' % (WHICH, name, k), C=Cx[y0:y1, x0:x1].astype(np.float16), A=Ax[y0:y1, x0:x1].astype(np.float16), off=np.int32([x0, y0]))
    print('%-12s expression frame %d (%s): canvas box x %d-%d y %d-%d (frame x %d-%d y %d-%d)' % (name, k, tag, x0, x1, y0, y1, x0 - PL, x1 - PL, y0 - PT, y1 - PT), flush=True)


if __name__ == '__main__':
    t0 = time.time()
    os.makedirs(OUT, exist_ok=True)
    if EXPR_ONLY:                                   # only the expression frames: render them, cut them against the processed layers
        for tag, eye, beak, eyet, made in EXPRS:
            env = expr_env(eye, beak, eyet, sorted({n_ for n_, _ in made}))
            render(WHICH + '_' + tag, 0, env); render(WHICH + '_' + tag, 1, env)
        xi = json.load(open(OUT + '%s_X_info.json' % WHICH, encoding='utf-8'))
        info = json.load(open(OUT + '%s_info.json' % WHICH, encoding='utf-8'))
        info['eye_daimeng'] = xi['eye_daimeng']                     # (a main render from before step 4 lacks it)
        json.dump(info, open(OUT + '%s_info.json' % WHICH, 'w', encoding='utf-8'), ensure_ascii=False)
        for f in glob.glob(OUT + '%s_X*_info.json' % WHICH): os.remove(f)
        man = json.load(open(OUT + '%s_layers.json' % WHICH, encoding='utf-8'))
        for rec in man['layers']:
            if rec['name'] in EXPR_FRAMES:
                with np.load(OUT + '%s_%s.npz' % (WHICH, rec['name'])) as z:
                    C0, A0 = z['C'].astype(np.float32), z['A'].astype(np.float32)
                for tag, _, _, _, made in EXPRS:
                    for n_, k_ in made:
                        if n_ == rec['name']: expr_frame(rec['name'], C0, A0, tag, k_)
                rec['frames'] = EXPR_FRAMES[rec['name']]
        json.dump(man, open(OUT + '%s_layers.json' % WHICH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('done %.0fs' % (time.time() - t0))
        sys.exit(0)
    if not PROCESS_ONLY:
        for f in glob.glob(OUT + '*.npy') + glob.glob(OUT + '*_bg?.npz'): os.remove(f)
        render(WHICH, 0, dict(CAMP_FIRE_FRAMES=str(FIRE_FRAMES), CAMP_SCARF_FRAMES=str(SCARF_FRAMES)))
        render(WHICH, 1, dict(CAMP_FIRE_FRAMES=str(FIRE_FRAMES), CAMP_SCARF_FRAMES=str(SCARF_FRAMES)))
        render(WHICH + '_F0', 0, dict(CAMP_FIRE_GAIN='0', CAMP_SAVE_GROUPS=','.join(LIT)))
        render(WHICH + '_L0', 0, dict(CAMP_LAMP_GAIN='0', CAMP_SAVE_GROUPS=','.join(LIT)))
        for tag, eye, beak, eyet, made in EXPRS:
            env = expr_env(eye, beak, eyet, sorted({n_ for n_, _ in made}))
            render(WHICH + '_' + tag, 0, env); render(WHICH + '_' + tag, 1, env)
        print('rendered %.0fs' % (time.time() - t0), flush=True)
    for f in glob.glob(OUT + '%s_F0_info.json' % WHICH) + glob.glob(OUT + '%s_L0_info.json' % WHICH) + glob.glob(OUT + '%s_X*_info.json' % WHICH): os.remove(f)
    man = {'which': WHICH, 'W': W, 'H': H, 'pad': list(PAD), 'canvas': [CW, CH], 'horizon_y': HOR, 'focal_px': F_PX, 'camera_height_m': HC,
           'layers': [], 'seam_levels': {}}
    fy, fx, hy, hx = slice(PT, PT + H), slice(PL, PL + W), slice(PT // 2, PT // 2 + H // 2), slice(PL // 2, PL // 2 + W // 2)
    comp, em = np.zeros((CH, CW, 3), np.float32), np.zeros((CH // 2, CW // 2, 3), np.float32)
    for name, kind, depth, label in LAYERS:
        C, A, E = process(name, kind, depth, label, man)
        comp = C + (1 - A[..., None]) * comp
        em += E
        del C, A, E
    json.dump(man, open(OUT + '%s_layers.json' % WHICH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    rec_ = CL.finish(comp[fy, fx], em[hy, hx])
    from PIL import Image
    ref = np.asarray(Image.open(os.path.join(HERE, 'out24', 'camp_%s_raw.png' % WHICH)).convert('RGB')).astype(np.int16)
    d = np.abs((rec_ * 255 + 0.5).astype(np.int16) - ref).max(-1)
    inner = d[16:-16, 16:-16]
    man['recomposite_vs_render'] = {'mean_levels': round(float(d.mean()), 3), 'max_levels': int(d.max()), 'inner_mean': round(float(inner.mean()), 3),
                                    'inner_max': int(inner.max()), 'pct_over_2': round(float((d > 2).mean()) * 100, 3)}
    json.dump(man, open(OUT + '%s_layers.json' % WHICH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('recomposite vs render:', man['recomposite_vs_render'])
    print('seams:', json.dumps(man['seam_levels'], ensure_ascii=False))
    print('done %.0fs' % (time.time() - t0))
