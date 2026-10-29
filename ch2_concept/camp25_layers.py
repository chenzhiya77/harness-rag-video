#!/usr/bin/env python3
"""
第 25 轮（续四）· 第 4 步：把崖顶营地（F0b / F11）拆成 2.5D 用的层
  python camp25_layers.py [ask|answer]
camp24.py 在拆层模式（CAMP_LAYERS）下黑底、白底各渲一遍，每组相减得到 alpha：
  颜色是预乘的线性光（火光、火星、烟这类加上去的光 alpha 为 0、颜色不为 0，合成时照样加上去），另存半分辨率的发光层（泛光用）
输出 out24/layers/：<which>_<层>.npz（C 预乘颜色 / A alpha / E 发光，float16）、<which>_<层>.png（预览，直通 alpha）、
  <which>_layers.json（层序、深度、类型），<which>_layers_sheet.jpg（逐层预览）
并把全部层按原顺序叠回去、照 camp24 的收尾（泛光、色调、暗角、颗粒）出一张，和整帧渲染比对（<which>_recomposite.png）
深度（米）取 camp25_env 的地面模型：焦距 1228 px，镜头离地 1.6 m，视平线 y 470；人物按脚底的屏幕 y 算
第 27 轮：CAMP_PAD=左,上,右,下 时画布四周留边（给 Ch2Camp 的 2.5D 镜头），输出到 out24/layers_pad/，两遍挨个渲（省内存）；
  画框里换回 out24/layers/ 里定稿的层（逐像素不变），只取画框外的部分；打印各层画框边上 8 px 里新旧差多少（接缝）
"""
import sys, os, json, subprocess, time
import numpy as np, cv2
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import font, SANS_R

WHICH = sys.argv[1] if len(sys.argv) > 1 else 'ask'
PAD = tuple(int(v) for v in os.environ.get('CAMP_PAD', '0,0,0,0').split(','))
PL, PT, PR, PB = PAD
FRAME_DIR = os.path.join(HERE, 'out24', 'layers') + os.sep
OUT = os.path.join(HERE, 'out24', 'layers_pad' if any(PAD) else 'layers') + os.sep
os.makedirs(OUT, exist_ok=True)
W, H, HOR, F_PX, HC = 1920, 1080, 470, 1228.0, 1.6
CW, CH = W + PL + PR, H + PT + PB
EDGE_BAND = {'user': 8}                  # padded: these layers keep the new render in an 8 px band inside the frame edge
K = F_PX * HC
def foot(y): return round(K / (y - HOR), 3)        # depth (m) of something standing on the ground at screen y

# draw order = camp24's; depth / kind decide how a layer moves when the camera does (camp25_parallax.py)
LAYERS = [
    ('sky', 'inf', None, '星空（#02 / #07）'),
    ('sea', 'billboard', 400.0, '沙海：远山、三排沙丘、烽燧 ①–⑥、驼队'),
    ('ground', 'ground', None, '崖顶地面：后沿、石堆路标、沙纹蹄印、光池和长影'),
    ('notch', 'billboard', 3.6, '崖沿缺口：窟窗、栈道、流沙'),
    ('smoke', 'billboard', 4.8, '篝火的烟'),
    ('horse', 'billboard', foot(806), '马、水囊、马灯'),
    ('duck', 'billboard', foot(882), '小黄鸭、鞍袋'),
    ('bedroll', 'billboard', foot(946), '铺盖卷'),
    ('fire', 'billboard', foot(936), '篝火、石圈'),
    ('wood', 'billboard', foot(990), '柴堆'),
    ('sparks', 'billboard', foot(936), '火星'),
    ('text', 'tilt', (1604, 2.2, 875, 4.6), '问题（从用户头上 2.2 m 飞到小黄鸭眼睛 4.6 m）'),
    ('user', 'billboard', 1.8, '用户背影（失焦）'),
]

def finish(lin, em, seed=3):
    """camp24's bloom / tone / vignette / grain, on a final-res linear frame + half-res emissive"""
    small = cv2.resize(lin, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    src = em + np.maximum(small - 0.85, 0) * 0.5
    bl = np.zeros_like(src)
    for sg, wt in ((2.0, 0.45), (6.0, 0.30), (18.0, 0.20), (50.0, 0.12)):
        bl += cv2.GaussianBlur(src, (0, 0), sg) * wt
    out = lin + cv2.resize(bl + em * 0.6, (W, H), interpolation=cv2.INTER_LINEAR)
    x = np.maximum(out, 0); x = x / (1 + 0.2 * x)
    disp = np.clip(x, 0, 1) ** (1 / 2.2)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rr = ((xx - W / 2) / (W / 2)) ** 2 * 0.55 + ((yy - H / 2) / (H / 2)) ** 2 * 0.45
    disp = disp * (1 - 0.30 * np.clip(rr, 0, 1.6) ** 1.4)[..., None]
    return np.clip(disp + np.random.default_rng(seed).normal(0, 0.010, (H, W, 1)).astype(np.float32) * (0.5 + 0.5 * disp), 0, 1)

def load_layers(which=WHICH, d=None):
    d = d or OUT
    man = json.load(open(d + '%s_layers.json' % which, encoding='utf-8'))
    out = []
    for L_ in man['layers']:
        z = np.load(d + '%s_%s.npz' % (which, L_['name']))
        out.append((L_, z['C'].astype(np.float32), z['A'].astype(np.float32), z['E'].astype(np.float32)))
    return man, out

if __name__ == '__main__':
    t0 = time.time()
    def run(bg):
        return subprocess.Popen([sys.executable, os.path.join(HERE, 'camp24.py'), WHICH, '2'], cwd=HERE,
                                env=dict(os.environ, CAMP_LAYERS=OUT, BG=str(bg), PYTHONUTF8='1', CAMP_PAD='%d,%d,%d,%d' % PAD),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    procs = [run(0), run(1)] if not any(PAD) else []
    for bg in ((0, 1) if any(PAD) else ()):                      # padded: one at a time (a padded canvas is ~3x the memory)
        p = run(bg); o = p.communicate()[0].decode('utf-8', 'replace'); assert p.returncode == 0, o[-2000:]
    for p in procs:
        o = p.communicate()[0].decode('utf-8', 'replace')
        assert p.returncode == 0, o[-2000:]
    print('rendered %.0fs' % (time.time() - t0))
    man = {'which': WHICH, 'W': W, 'H': H, 'pad': list(PAD), 'canvas': [CW, CH], 'horizon_y': HOR, 'focal_px': F_PX, 'camera_height_m': HC, 'layers': []}
    comp, em = np.zeros((CH, CW, 3), np.float32), np.zeros((CH // 2, CW // 2, 3), np.float32)
    fy, fx, hy, hx = slice(PT, PT + H), slice(PL, PL + W), slice(PT // 2, PT // 2 + H // 2), slice(PL // 2, PL // 2 + W // 2)
    cards = []
    for name, kind, depth, label in LAYERS:
        b0 = np.load(OUT + '%s_%s_bg0.npy' % (WHICH, name)); b1 = np.load(OUT + '%s_%s_bg1.npy' % (WHICH, name))
        E = np.load(OUT + '%s_%s_em.npy' % (WHICH, name))
        A = np.clip(1 - (b1 - b0).mean(-1), 0, 1)
        C = b0
        if any(PAD) and os.path.exists(FRAME_DIR + '%s_%s.npz' % (WHICH, name)):
            # the frame stays the approved layer, pixel for pixel; how well does the new margin continue it (an 8 px band inside the edges)?
            z = np.load(FRAME_DIR + '%s_%s.npz' % (WHICH, name))
            Cf, Af, Ef = z['C'].astype(np.float32), z['A'].astype(np.float32), z['E'].astype(np.float32)
            band = np.zeros((H, W), bool); band[:, :8] = band[:, -8:] = band[-8:, :] = True
            enc = lambda x: np.clip(np.maximum(x, 0) / (1 + np.maximum(x, 0)), 0, 1) ** (1 / 2.2) * 255
            dC = np.abs(enc(C[fy, fx]) - enc(Cf)).max(-1)[band]; dA = np.abs(A[fy, fx] - Af)[band] * 255
            man.setdefault('seam_levels', {})[name] = {'colour_max': round(float(dC.max()), 1), 'colour_mean': round(float(dC.mean()), 3),
                                                        'alpha_max': round(float(dA.max()), 1), 'alpha_mean': round(float(dA.mean()), 3)}
            k = EDGE_BAND.get(name, 0)          # the outer k px stay the new render's (the user's old edge had a rim light where the canvas cut the body)
            if k:
                C[PT + k:PT + H - k, PL + k:PL + W - k], A[PT + k:PT + H - k, PL + k:PL + W - k] = Cf[k:-k, k:-k], Af[k:-k, k:-k]
                E[hy, hx] = Ef
            else:
                C[fy, fx], A[fy, fx], E[hy, hx] = Cf, Af, Ef
        np.savez_compressed(OUT + '%s_%s.npz' % (WHICH, name), C=C.astype(np.float16), A=A.astype(np.float16), E=E.astype(np.float16))
        for f in ('bg0', 'bg1'):
            os.remove(OUT + '%s_%s_%s.npy' % (WHICH, name, f))
        os.remove(OUT + '%s_%s_em.npy' % (WHICH, name))
        add = float(A.max()) < 0.05                                  # pure light (smoke, sparks): goes on with an additive blend
        straight = np.where(A[..., None] > 0.004, C / np.maximum(A[..., None], 1e-4), C)
        rgb = (np.clip(straight / (1 + 0.2 * straight), 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)
        if add:
            Image.fromarray((np.clip(C / (1 + 0.2 * C), 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)).save(OUT + '%s_%s.png' % (WHICH, name))
        else:
            Image.fromarray(np.dstack([rgb, (A * 255 + 0.5).astype(np.uint8)]), 'RGBA').save(OUT + '%s_%s.png' % (WHICH, name))
        man['layers'].append({'name': name, 'kind': kind, 'depth_m': depth, 'blend': 'add' if add else 'over', 'label': label,
                              'png': '%s_%s.png' % (WHICH, name), 'coverage': round(float((A > 0.5).mean()), 4)})
        comp = C + (1 - A[..., None]) * comp
        em += E
        cards.append((name, label, kind, depth, C, A, add))
    json.dump(man, open(OUT + '%s_layers.json' % WHICH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    # recomposite = the full render?
    rec = finish(comp[fy, fx], em[hy, hx])
    Image.fromarray((rec * 255 + 0.5).astype(np.uint8)).save(OUT + '%s_recomposite.png' % WHICH)
    ref = np.asarray(Image.open(os.path.join(HERE, 'out24', 'camp_%s_raw.png' % WHICH)).convert('RGB')).astype(np.int16)
    d = np.abs((rec * 255 + 0.5).astype(np.int16) - ref).max(-1)
    man['recomposite_vs_render'] = {'max_levels': int(d.max()), 'mean_levels': round(float(d.mean()), 3), 'pct_over_2': round(float((d > 2).mean()) * 100, 3)}
    json.dump(man, open(OUT + '%s_layers.json' % WHICH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('recomposite vs render:', man['recomposite_vs_render'])
    if 'seam_levels' in man: print('seams (8 px band inside the frame edge, display levels):', json.dumps(man['seam_levels'], ensure_ascii=False))
    # contact sheet: every layer over a checkerboard
    tw = 480; th = int(round(tw * CH / CW))
    sheet = Image.new('RGB', (tw * 4 + 50, (th + 40) * ((len(cards) + 3) // 4) + 10), (16, 16, 24))
    dr = ImageDraw.Draw(sheet); f = font(SANS_R, 17)
    yy, xx = np.mgrid[0:CH, 0:CW]
    chk = np.where(((xx // 24) + (yy // 24)) % 2 == 0, 0.16, 0.24).astype(np.float32)[..., None]
    for i, (name, label, kind, depth, C, A, add) in enumerate(cards):
        lin = C + (1 - A[..., None]) * (chk ** 2.2) if not add else C + 0.02
        im = np.clip(lin / (1 + 0.2 * lin), 0, 1) ** (1 / 2.2)
        tile = Image.fromarray((im * 255).astype(np.uint8)).resize((tw, th), Image.LANCZOS)
        x0, y0 = 10 + (i % 4) * (tw + 10), 10 + (i // 4) * (th + 40)
        sheet.paste(tile, (x0, y0 + 30))
        dz = '∞' if kind == 'inf' else ('地面（每行按深度）' if kind == 'ground' else ('斜着 2.2–4.6 m' if kind == 'tilt' else '%.1f m' % depth))
        dr.text((x0, y0 + 4), '%d %s · %s' % (i + 1, name, dz) + (' · 叠加光' if add else ''), font=f, fill=(235, 230, 220))
    sheet.save(OUT + '%s_layers_sheet.jpg' % WHICH, quality=88)
    print('done %.0fs' % (time.time() - t0))
