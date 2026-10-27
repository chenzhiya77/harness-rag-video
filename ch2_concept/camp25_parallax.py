#!/usr/bin/env python3
"""
第 25 轮（续四）· 第 4 步：用 camp25_layers.py 拆出的层出 2.5D 视差测试
  python camp25_parallax.py [ask] [秒数=3] [前推米数=0.4] [fps=30] [输出.mp4]
镜头沿光轴往前推（扩展中心在视平线正中 (960, 470)），从关键帧开始，先慢后快再慢（smootherstep）；
每层按自己的深度放大：广告牌层 d / (d - Δ)；地面层逐行按深度（近处那几行动得最多）；问题文字从用户头上 2.2 m 斜到小黄鸭眼睛 4.6 m。
泛光、色调、暗角和 camp24 一样，颗粒每帧换一次。火光闪动、火星、烟、驼队这些自己的动作这里没有，留给 Ch2Camp。
输出：mp4（ffmpeg，H.264）+ 同名 _strip.jpg（0 s / 中间 / 末帧三格 + 各层放大倍数）
"""
import sys, os, json, subprocess, shutil, time
import numpy as np, cv2
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import font, SANS_R, SANS_M
import camp25_layers as CL

WHICH = sys.argv[1] if len(sys.argv) > 1 else 'ask'
SECS = float(sys.argv[2]) if len(sys.argv) > 2 else 3.0
PUSH = float(sys.argv[3]) if len(sys.argv) > 3 else 0.4
FPS = int(sys.argv[4]) if len(sys.argv) > 4 else 30
OUTMP4 = sys.argv[5] if len(sys.argv) > 5 else os.path.join(HERE, 'out24', 'layers', '%s_parallax.mp4' % WHICH)
W, H, HOR, K = CL.W, CL.H, CL.HOR, CL.K
FOE = (960.0, float(HOR))

def ease(u): return u * u * u * (u * (6 * u - 15) + 10)

def src_maps(kind, depth, dz, scale):
    """inverse maps (source pixel index for every output pixel) at final res (scale 1) or half res (scale 0.5)"""
    h, w = int(H * scale), int(W * scale)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    X, Y = (xx + 0.5) / scale, (yy + 0.5) / scale                     # output position, final px
    if kind == 'billboard':
        s = depth / (depth - dz)
        xs, ys = FOE[0] + (X - FOE[0]) / s, FOE[1] + (Y - FOE[1]) / s
    elif kind == 'ground':
        u2 = np.maximum(Y - HOR, 0.0)
        u = u2 * K / (K + dz * u2)
        xs = 960.0 + (X - 960.0) * (K - dz * u) / K
        ys = np.where(Y > HOR, HOR + u, Y)
    elif kind == 'tilt':
        x0, d0, x1, d1 = depth
        xs, ys = X.copy(), Y.copy()
        for _ in range(4):
            d = d0 + (d1 - d0) * np.clip((x0 - xs) / (x0 - x1), 0, 1)
            s = d / (d - dz)
            xs, ys = FOE[0] + (X - FOE[0]) / s, FOE[1] + (Y - FOE[1]) / s
    return (xs * scale - 0.5).astype(np.float32), (ys * scale - 0.5).astype(np.float32)

def scale_at(kind, depth, dz):
    if kind == 'inf': return 1.0
    if kind == 'billboard': return depth / (depth - dz)
    if kind == 'tilt': return depth[1] / (depth[1] - dz), depth[3] / (depth[3] - dz)
    return None

if __name__ == '__main__':
    t0 = time.time()
    man, layers = CL.load_layers(WHICH)
    tmp = os.path.join(HERE, 'out24', 'layers', '_frames_%s' % WHICH)
    shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    n = int(round(SECS * FPS))
    keep = {}
    for i in range(n):
        dz = PUSH * ease(i / (n - 1))
        out = np.zeros((H, W, 3), np.float32); em = np.zeros((H // 2, W // 2, 3), np.float32)
        for L_, C, A, E in layers:
            kind, depth = L_['kind'], L_['depth_m']
            if kind == 'inf' or dz < 1e-6:
                Cw, Aw, Ew = C, A, E
            else:
                mx, my = src_maps(kind, depth, dz, 1.0)
                Cw = cv2.remap(C, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                Aw = cv2.remap(A, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                hx, hy = src_maps(kind, depth, dz, 0.5)
                Ew = cv2.remap(E, hx, hy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            out = Cw + (1 - Aw[..., None]) * out
            em += Ew
        fr = (CL.finish(out, em, seed=1000 + i) * 255 + 0.5).astype(np.uint8)
        Image.fromarray(fr).save(os.path.join(tmp, 'f%04d.png' % i))
        if i in (0, n // 2, n - 1): keep[i] = fr
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', os.path.join(tmp, 'f%04d.png'),
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'slow', '-movflags', '+faststart', OUTMP4], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    # strip: first / middle / last frame + how much each layer grows
    tw, th = 960, 540
    strip = Image.new('RGB', (tw * 3 + 40, th + 330), (16, 16, 24))
    dr = ImageDraw.Draw(strip); f = font(SANS_R, 22); fb = font(SANS_M, 24)
    for j, i in enumerate(sorted(keep)):
        strip.paste(Image.fromarray(keep[i]).resize((tw, th), Image.LANCZOS), (10 + j * (tw + 10), 46))
        dr.text((10 + j * (tw + 10), 12), '%.1f s · 前推 %.2f m' % (i / FPS, PUSH * ease(i / (n - 1))), font=fb, fill=(240, 236, 228))
    rows = []
    for L_, C, A, E in layers:
        sc = scale_at(L_['kind'], L_['depth_m'], PUSH)
        if L_['kind'] == 'ground': rows.append('%s：逐行，后沿 ×%.2f，画面底边 ×%.2f' % (L_['label'], K / (K - PUSH * 178), K / (K - PUSH * 610)))
        elif L_['kind'] == 'tilt': rows.append('%s：×%.2f → ×%.2f' % (L_['label'], sc[0], sc[1]))
        else: rows.append('%s：×%.3f' % (L_['label'], sc))
    for k, ln in enumerate(rows):
        dr.text((10 + (k % 2) * (tw * 3 // 2), th + 62 + (k // 2) * 34), ln, font=f, fill=(210, 206, 230))
    strip.save(OUTMP4.replace('.mp4', '_strip.jpg'), quality=88)
    print('%d frames, %s, %.0fs' % (n, OUTMP4, time.time() - t0))
