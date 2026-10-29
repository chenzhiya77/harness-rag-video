#!/usr/bin/env python3
"""
第 27 轮 · 把崖顶营地的 2.5D 层（camp25_layers.py 拆出的 .npz）转成 Remotion 用的 8 位 PNG（Ch2Camp）
  python camp27_export.py [ask|answer]
每层三张（只存有内容的外框，manifest 里记外框）：
  <层>_c.png  预乘的线性颜色，按 y = (x / (1 + x)) ^ (1 / 2.2) 编码（x 可以大于 1：火、发光的字），着色器里 v = y^2.2、x = v / (1 - v) 解回来
  <层>_a.png  alpha（叠加光的层没有：烟、火星）
  <层>_e.png  半分辨率的发光层（泛光用），同样编码；没有发光的层不存
camp.json：画布、镜头模型（焦距 1228 px、离地 1.6 m、视平线 y 470）、层序（类型、深度、叠加方式、外框）和关键帧的信息（_info.json）
输出 harness-rag-opening/public/ch2camp/<which>/，并把 8 位的层按原顺序叠回去、走 camp24 的收尾，和 .npz 叠回去的比（打印差多少级）
第 27 轮：有 out24/layers_pad/（CAMP_PAD 拆的、画布四周留了边）就用它；外框是画布坐标，camp.json 记 pad（画框的 (0, 0) 在画布的 (左, 上)）
第 27 轮续三：有 out24/layers_motion/（camp27_layers.py）就用它：另出火光 / 马灯那一份（<层>_cf / _ef / _cl / _el.png）、
  火苗和围巾的其余帧（<层>_fNN_c / _a.png，外框各自记），camp.json 带上 motion（火星、问题的字和火屑、火苗各帧的亮度）
"""
import sys, os, json, time
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import camp25_layers as CL

WHICH = sys.argv[1] if len(sys.argv) > 1 else 'ask'
LAY = os.path.join(HERE, 'out24', 'layers') + os.sep
LAYP = os.path.join(HERE, 'out24', 'layers_pad') + os.sep
LAYM = os.path.join(HERE, 'out24', 'layers_motion') + os.sep


def save_part(arr, name, box_off=(0, 0), mask=None, w=None, h=None):
    """8-bit part (already encoded) cropped to its content; returns (file, box in canvas px) or (None, None)"""
    m = (arr.max(-1) > 0) if arr.ndim == 3 else (arr > 0)
    if mask is not None: m = m | mask
    bb = bbox(m, PAD, arr.shape[1], arr.shape[0])
    if not bb: return None, None
    x0, y0, x1, y1 = bb
    Image.fromarray(arr[y0:y1, x0:x1]).save(OUT + name, optimize=True)
    return name, [x0 + box_off[0], y0 + box_off[1], x1 + box_off[0], y1 + box_off[1]]
OUT = os.path.join(HERE, '..', 'harness-rag-opening', 'public', 'ch2camp', WHICH) + os.sep
PAD = 2


def enc(x):
    x = np.maximum(x, 0)
    return np.round(np.clip((x / (1 + x)) ** (1 / 2.2), 0, 1) * 255).astype(np.uint8)


def dec(y):
    v = (y.astype(np.float32) / 255) ** 2.2
    return v / np.maximum(1 - v, 1e-4)


def bbox(mask, pad, w, h):
    ys, xs = np.nonzero(mask)
    if len(xs) == 0: return None
    return [max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad), min(w, int(xs.max()) + 1 + pad), min(h, int(ys.max()) + 1 + pad)]


if __name__ == '__main__':
    t0 = time.time()
    os.makedirs(OUT, exist_ok=True)
    src = LAYM if os.path.exists(LAYM + '%s_layers.json' % WHICH) else LAYP if os.path.exists(LAYP + '%s_layers.json' % WHICH) else LAY
    man, layers = CL.load_layers(WHICH, src)
    info = json.load(open((src if os.path.exists(src + '%s_info.json' % WHICH) else LAY) + '%s_info.json' % WHICH, encoding='utf-8'))
    for f in os.listdir(OUT):
        if f.endswith('.png'): os.remove(OUT + f)
    W, H = man['W'], man['H']
    pad = man.get('pad', [0, 0, 0, 0]); CW, CH = W + pad[0] + pad[2], H + pad[1] + pad[3]
    fy, fx, hy, hx = slice(pad[1], pad[1] + H), slice(pad[0], pad[0] + W), slice(pad[1] // 2, pad[1] // 2 + H // 2), slice(pad[0] // 2, pad[0] // 2 + W // 2)
    print('layers from', os.path.basename(src.rstrip(os.sep)), 'pad', pad)
    out = {'which': WHICH, 'W': W, 'H': H, 'pad': pad, 'horizon_y': man['horizon_y'], 'focal_px': man['focal_px'],
           'camera_height_m': man['camera_height_m'], 'encoding': 'y = (x / (1 + x)) ^ (1 / 2.2), premultiplied linear', 'layers': [], 'info': info}
    comp8 = np.zeros((CH, CW, 3), np.float32); em8 = np.zeros((CH // 2, CW // 2, 3), np.float32)
    comp = np.zeros((CH, CW, 3), np.float32); em = np.zeros((CH // 2, CW // 2, 3), np.float32)
    total = 0
    for L_, C, A, E in layers:
        name = L_['name']
        c8, a8, e8 = enc(C), np.round(np.clip(A, 0, 1) * 255).astype(np.uint8), enc(E)
        add = L_['blend'] == 'add'
        bb = bbox((c8.max(-1) > 0) | (a8 > 0), PAD, CW, CH)
        eb = bbox(e8.max(-1) > 0, PAD, CW // 2, CH // 2)
        rec = {k: L_[k] for k in ('name', 'kind', 'depth_m', 'blend', 'label')}
        rec['box'] = bb
        for f in ('c', 'a', 'e'):
            p = OUT + '%s_%s.png' % (name, f)
            if os.path.exists(p): os.remove(p)
        if bb:
            x0, y0, x1, y1 = bb
            Image.fromarray(c8[y0:y1, x0:x1]).save(OUT + '%s_c.png' % name, optimize=True)
            total += os.path.getsize(OUT + '%s_c.png' % name)
            rec['c'] = '%s_c.png' % name
            if not add:
                Image.fromarray(a8[y0:y1, x0:x1]).save(OUT + '%s_a.png' % name, optimize=True)
                total += os.path.getsize(OUT + '%s_a.png' % name)
                rec['a'] = '%s_a.png' % name
        if eb:
            x0, y0, x1, y1 = eb
            Image.fromarray(e8[y0:y1, x0:x1]).save(OUT + '%s_e.png' % name, optimize=True)
            total += os.path.getsize(OUT + '%s_e.png' % name)
            rec['e'] = '%s_e.png' % name
            rec['ebox'] = eb
        # r27 step 3: the firelight / lantern shares (deltas, >= 0) and the other frames of the flames and the scarf
        if src == LAYM:
            z = np.load(src + '%s_%s.npz' % (WHICH, name))
            for key in ('F', 'L'):
                if 'C' + key in z.files:
                    f_, b_ = save_part(enc(z['C' + key].astype(np.float32)), '%s_c%s.png' % (name, key.lower()))
                    if f_: rec['c' + key.lower()], rec['c' + key.lower() + 'box'] = f_, b_; total += os.path.getsize(OUT + f_)
                    f_, b_ = save_part(enc(z['E' + key].astype(np.float32)), '%s_e%s.png' % (name, key.lower()))
                    if f_: rec['e' + key.lower()], rec['e' + key.lower() + 'box'] = f_, b_; total += os.path.getsize(OUT + f_)
            if L_.get('frames'):
                rec['frames'] = []
                for k_ in range(1, L_['frames']):
                    zf = np.load(src + '%s_%s_f%02d.npz' % (WHICH, name, k_))
                    cf8 = enc(zf['C'].astype(np.float32)); af8 = np.round(np.clip(zf['A'].astype(np.float32), 0, 1) * 255).astype(np.uint8)
                    off = [int(v) for v in zf['off']]
                    m_ = (cf8.max(-1) > 0) | (af8 > 0)
                    bbf = bbox(m_, PAD, cf8.shape[1], cf8.shape[0])
                    x0, y0, x1, y1 = bbf
                    Image.fromarray(cf8[y0:y1, x0:x1]).save(OUT + '%s_f%02d_c.png' % (name, k_), optimize=True)
                    Image.fromarray(af8[y0:y1, x0:x1]).save(OUT + '%s_f%02d_a.png' % (name, k_), optimize=True)
                    total += os.path.getsize(OUT + '%s_f%02d_c.png' % (name, k_)) + os.path.getsize(OUT + '%s_f%02d_a.png' % (name, k_))
                    rec['frames'].append({'c': '%s_f%02d_c.png' % (name, k_), 'a': '%s_f%02d_a.png' % (name, k_),
                                          'box': [x0 + off[0], y0 + off[1], x1 + off[0], y1 + off[1]]})
        out['layers'].append(rec)
        comp8 = dec(c8) + (1 - a8[..., None].astype(np.float32) / 255) * comp8; em8 += dec(e8)
        comp = C + (1 - A[..., None]) * comp; em += E
    if 'motion' in info: out['motion'] = info.pop('motion')
    json.dump(out, open(OUT + 'camp.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1,
              default=lambda o: o.tolist() if hasattr(o, 'tolist') else float(o))
    a = (CL.finish(comp8[fy, fx], em8[hy, hx]) * 255 + 0.5).astype(np.int16)
    b = (CL.finish(comp[fy, fx], em[hy, hx]) * 255 + 0.5).astype(np.int16)
    d = np.abs(a - b).max(-1)
    print('%s: %d layers, %.2f MB; 8-bit vs float16 recomposite: mean %.3f, p99 %d, max %d levels; %.0fs'
          % (WHICH, len(out['layers']), total / 1e6, d.mean(), np.percentile(d, 99), d.max(), time.time() - t0))
