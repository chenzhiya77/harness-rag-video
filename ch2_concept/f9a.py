"""F8a v9 (0:51 入殿): Snell window + moon shafts, the fish swims down along 玄奘's stem toward its pre-cut root."""
import sys, time, math, numpy as np, cv2
from uw9r import *
from ov9 import *
import fish9
from notes8 import Notes
from face8b import SRC_ANG, SRC_HOT

SS = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
OUT = sys.argv[2] if len(sys.argv) > 2 else 'out9/f9a_test'
t0 = time.time()
Wd, H0 = int(1920 * SS), int(1080 * SS); sc = Wd / 1920
P_['moon'] = 5.5; P_['amb'] = 11.0
W = pond9(); TX = textures()
LAMP = np.array([1.5, 3.0, 3.6])
XC = np.array([-0.25, 0.30, 5.6])
opt = dict(faces={0: face_leak(amt=0.16)}, lamps=[(LAMP, WARM, 3.0)], xflow=0.6, stem_rim=0.5, xstem=0.8, label_em=0.6,
           spot=(XC, 0.62, 1.5, 3.0))
ctx = make_ctx(W, TX, opt)
cam = make_cam((0.45, 1.45, 0.9), -8.0, 9.0, 76.0, Wd, H0)
hdr, tr = render(ctx, cam, fro_w=int(560 * max(SS, 0.75)))
tr['fogN_d'] = 4.0; tr['fogN'] = fog_at(tr, 4.0)
rng = np.random.default_rng(5)
S = {g['name']: g for g in W['segs']}
xz = S['玄奘']
P2 = lambda p: tuple(float(v[0]) for v in cam.project(np.asarray(p, float)[None])[:2])

# root hairs + 藕带 are part of the texture brief
root_hairs(hdr, cam, tr, ctx, W['segs'], rng, dmax=12.0)
# silver silk = page links (dim, always there); 莫贺延碛 / 玉门关 are the two the question needs
def skin_pt(g, toward, frac=0.55, up=0.55):
    p = g['A2'] + g['u'] * (np.dot(g['C'] - g['A2'], g['u']) * frac)
    side = np.asarray(toward, float) - p; side = side - (side @ g['u']) * g['u']; side[1] = 0; side = nz(side)
    return p + (side * math.cos(up) + Y_ * math.sin(up)) * g['r'] * 1.02
mids = {}
for nm in LINKS:
    g = S[nm]
    a = skin_pt(xz, g['C'], 0.5); b = skin_pt(g, xz['C'], 0.5)
    m = (a + b) / 2 + np.array([0, 0.45 + 0.1 * rng.random(), 0])
    pts = [a, a + (m - a) * 0.5 + np.array([0, 0.18, 0]), m, b + (m - b) * 0.5 + np.array([0, 0.15, 0]), b]
    hot = nm in ('莫贺延碛', '玉门关')
    silk(hdr, cam, tr, pts, SILVER * (1.0 if hot else 0.7), amp=0.32 if hot else 0.18, w=0.9, glint=1 if hot else 0, rng=rng)
    mids[nm] = m
# gold silk = citations, from the two source holes up toward #02 / #07 in the window (very dim before reading)
e1, e2 = ctx['SF']['E1'][0], ctx['SF']['E2'][0]
for j, (el, az, lab) in zip((1, 2), STAR02):
    a = math.radians(SRC_ANG[j])
    p0 = xz['C'] + xz['r'] * 0.87 * (math.cos(a) * e1 - math.sin(a) * e2) + xz['u'] * 0.01
    ew = math.degrees(math.acos(math.cos(math.radians(el)) / NEFF))
    dv = dvec(ew, az)
    p1 = p0 + xz['u'] * 0.35 + Y_ * 0.25
    p3 = p1 + dv * (YS - p1[1]) / dv[1]
    silk(hdr, cam, tr, [p0, p1, p1 + (p3 - p1) * 0.4 + np.array([0.05, 0, 0]), p3], GOLD, amp=0.22, w=0.9)
# eelgrass at the edges, snails, mud bubbles
eelgrass(hdr, cam, tr, ctx, [(2.6, 2.4, 4, 1.25), (-2.2, 2.5, 4, 1.35), (3.6, 5.0, 4, 1.2), (-3.6, 6.0, 4, 1.1)], rng)
snails(hdr, cam, tr, ctx, [(0.48, 0.02, 3.2), (-0.95, 0.02, 4.45), (0.05, 0.02, 2.85), (xz['C'][0] - 0.2, xz['r'] * 1.5 + 0.02, xz['C'][2] + 0.75)], rng)
for b in [(0.85, 0.0, 4.6), (-1.7, 0.0, 5.0), (1.2, 0.0, 7.4)]:
    bubble_trail(hdr, cam, tr, np.array(b), 9, rng, rise=1.3, rmax=0.014, amp=0.8)
# the lantern following the fish in
lx, ly, lh = lantern3d(hdr, cam, tr, LAMP, height_m=0.38, amp=0.9)
# the fish: head down along 玄奘's stem, heading for its root
FPOS = np.array([-0.12, 1.95, 3.15])
fx0, fy0 = P2(FPOS); dfish = float(np.linalg.norm(FPOS - cam.pos))
Lpx = 0.78 * cam.F / dfish
ang = -118.0                                    # nose -> tail points up-left: the fish dives down-right toward the root
nose = (fx0 - 0.5 * Lpx * math.cos(math.radians(ang)), fy0 - 0.5 * Lpx * math.sin(math.radians(ang)))
F = fish9.fish_sprite(int(Lpx * 1.2) + 40, drift=5, seed=3, mirror_text=True)
tm = np.exp(-SIG_T * dfish * 0.35)
fwa, fM = fish9.place(hdr, F, nose, ang, Lpx, flip=True, tint=tm * 1.05, fog=tr['fogN'][int(fy0), int(fx0)] * 0.8, gold=1.0)
# marine snow + motes in the main shaft
shaft = []
for k in range(70):
    t = rng.random(); base = np.array([-0.7, 0.35, 6.5]) + rng.normal(0, 0.45, 3) * np.array([1, 0.2, 1])
    shaft.append(base + LW * t * 7.0)
particles(hdr, cam, tr, ctx, rng, n=int(1500 * max(SS, 0.6)), dmax=11.0, shaft_pts=np.array(shaft), amp=1.0)
print('overlays %.1fs' % (time.time() - t0), flush=True)
hdr = bloom(hdr, 0.30)
disp = finish(hdr * 1.05, bg_top='#000000', bg_bot='#000000', vignette=0.30, grain=0.010, seed=3)
np.save('/tmp/f9a_disp.npy', disp.astype(np.float16))
clean = subtitle(disp, '顺着实体，找到它的那页 Wiki', scale=sc)
save(clean, OUT + '_clean.png')
# ---- labelled storyboard version
lab = tag(clean, 'F8a · 0:51', '入殿：窗 + 月光柱，鱼顺茎下游', scale=sc)
N = Notes(Wd, H0, sc)
mx, my = P2(cam.pos + LW * 12)
N.note((mx, my + 6 * sc), (mx + 120 * sc, 26 * sc), ['Snell 窗：水面上的整个夜空被压进头顶这一圈', '月亮、#02/#07 两颗金星、玄奘那片立叶都在窗里'])
fx, fy = P2(FPOS)
N.note((fx, fy), (fx + 90 * sc, fy - 40 * sc), ['翠鸟入水化成鱼（翠蓝背、橙腹）', '身上的金色字迹 = 切片原文', '鱼顺着玄奘的茎往下游，镜头跟着'])
cx_, cy_ = P2(xz['C'])
N.note((cx_ - 20 * sc, cy_ + 8 * sc), (cx_ + 175 * sc, cy_ + 35 * sc), ['每节藕早就切好：断面朝外、蒙着一层泥', '玄奘这一面隐约透光（下一拍鱼尾扫开）'])
sx_, sy_ = P2(np.array([-0.7, 0.9, 6.5]) + LW * 1.2)
N.note((sx_, sy_), (sx_ - 520 * sc, sy_ - 150 * sc), ['最亮的一束月光从叶隙漏下，', '正好落在玄奘这节藕上'])
mm = mids['莫贺延碛']; qx, qy = P2(mm)
N.note((qx, qy), (qx - 470 * sc, qy + 60 * sc), ['藕与藕之间的银丝 = 页面互链', '平时暗着，读到时才亮'])
g2 = S['玉门关']; ax_, ay_ = P2(g2['A2'] + g2['u'] * 0.5 * g2['L'] + Y_ * g2['r'])
N.note((ax_, ay_), (40 * sc, ay_ + 90 * sc), ['藕皮上的签条 = 页面名', '像藏经阁里经卷的签'])
N.note((lx, ly), (lx + 70 * sc, ly - 70 * sc), ['马灯（大模型）跟着进来'])
N.note([(0.86 * Wd, 0.74 * H0)], (0.73 * Wd, 0.60 * H0), ['泥底：沙纹、落叶、旧莲蓬、田螺、', '须根与藕带、冒泡、边上的苦草'])
lab = N.apply(lab)
save(lab, OUT + '_labeled.png')
print('done %.1fs' % (time.time() - t0))
