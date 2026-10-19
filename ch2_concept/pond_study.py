# value study: current crescent vs proposed round pond, same cameras (F6b / F6c)
import os, sys, math, numpy as np, cv2
sys.path.insert(0, '/data/ch2_concept'); os.chdir('/data/ch2_concept')
from PIL import Image, ImageDraw, ImageFont
import frames7 as F7m
import frames6 as F6
from geo7 import SH, M_PER_U
exec(open('/data/ch2_concept/pond_frac.py').read().split("area = lambda")[0].split("camB, camC = F7m.cams7(sc)")[1])   # mask_poly, disc_pts
sc = 0.5
camB, camC = F7m.cams7(sc)
D_PROP = 140.0
FR = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Regular.otf'; FMED = '/usr/share/fonts/google-noto-cjk/NotoSansSC-Medium.otf'
def luma(path, W, H):
    a = np.asarray(Image.open(path).convert('RGB').resize((W, H), Image.LANCZOS)).astype(np.float32) / 255
    return a @ np.array([0.299, 0.587, 0.114], np.float32)
def panel(cam, raw, bird_box, which):
    W, H = cam.W, cam.H
    L = luma(raw, W, H)
    Mc = mask_poly(cam, SH); P = disc_pts(D_PROP, notch=0.12); Md = mask_poly(cam, P)
    T = cam.project(F6.T_W[None]); tx, ty = float(T[0][0]), float(T[1][0])
    cur = cv2.GaussianBlur(L, (0, 0), 5)
    # proposal: inpaint the crescent away, darken + flatten the surroundings, bright water with the target brightest
    hole = cv2.dilate((Mc > 0.02).astype(np.uint8), np.ones((9, 9), np.uint8))
    land = cv2.inpaint((L * 255).astype(np.uint8), hole, 9, cv2.INPAINT_TELEA).astype(np.float32) / 255
    mu = cv2.GaussianBlur(land, (0, 0), 60)
    land = (mu + (land - mu) * 0.55) * 0.62
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rr = np.hypot(xx - tx, yy - ty)
    edge = cv2.distanceTransform((Md > 0.5).astype(np.uint8), cv2.DIST_L2, 5)
    water = 0.46 + 0.36 * np.exp(-(rr / (0.16 * H)) ** 2) + 0.10 * np.exp(-edge / 3.0)
    V = land * (1 - Md) + water * Md
    x0, y0, x1, y1 = bird_box                                                # keep the bird + trail at full value (soft mask, no box edge)
    cx, cy, ax, ay = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    win = np.clip(1.6 - np.hypot((xx - cx) / ax, (yy - cy) / ay), 0, 1)
    th = np.clip((L - cv2.GaussianBlur(L, (0, 0), 10)) / 0.06, 0, 1)
    keep = cv2.GaussianBlur(cv2.dilate(th, np.ones((5, 5), np.uint8)) * win, (0, 0), 2.5)
    keep = np.clip(keep * 1.6, 0, 1)
    V = V * (1 - keep) + np.maximum(V, L) * keep
    prop = cv2.GaussianBlur(V, (0, 0), 5)
    return cur, prop, 100 * Mc.mean(), 100 * Md.mean()
cb, pb, fcb, fpb = panel(camB, 'out/N6b_raw.png', (130, 300, 360, 470), 'B')
cc, pc, fcc, fpc = panel(camC, 'out/N6c_raw.png', (250, 320, 440, 400), 'C')
W, H = camB.W, camB.H
G, TOP, LEFT = 24, 120, 120
img = Image.new('RGB', (LEFT + 2 * W + 3 * G, TOP + 2 * H + 2 * G + 20), (11, 10, 28))
dr = ImageDraw.Draw(img)
f30 = ImageFont.truetype(FMED, 30); f20 = ImageFont.truetype(FR, 20); f22 = ImageFont.truetype(FMED, 22); f18 = ImageFont.truetype(FR, 18)
dr.text((LEFT, 22), '池塘主体性 · 同一机位、眯眼看明暗', font=f30, fill=(232, 230, 245))
dr.text((LEFT, 66), '左：现在的月牙（实际渲染模糊成灰度）　右：建议的圆塘（直径约 140 m，四周压暗）', font=f20, fill=(156, 154, 192))
rows = [('F6b · 0:30', cb, pb, fcb, fpb), ('F6c · 0:33', cc, pc, fcc, fpc)]
for i, (lab, cur, prop, fc, fp) in enumerate(rows):
    y = TOP + i * (H + G)
    dr.text((LEFT - 14, y + H / 2), lab.replace(' · ', '\n'), font=f22, fill=(232, 230, 245), anchor='rm', align='right')
    for j, (V, txt) in enumerate(((cur, '月牙 · 水面约占 %.0f%%' % fc), (prop, '圆塘 · 水面约占 %.0f%%' % fp))):
        x = LEFT + G + j * (W + G)
        g = (np.clip(V, 0, 1) * 255).astype(np.uint8)
        img.paste(Image.fromarray(np.stack([g] * 3, -1)), (x, y))
        dr.rounded_rectangle((x + 14, y + H - 50, x + 14 + dr.textlength(txt, font=f20) + 24, y + H - 14), 8, fill=(11, 10, 28))
        dr.text((x + 26, y + H - 32), txt, font=f20, fill=(127, 227, 255) if j else (232, 230, 245), anchor='lm')
img.save('out/pond_study.png')
print('fractions', round(fcb, 1), round(fpb, 1), round(fcc, 1), round(fpc, 1))
