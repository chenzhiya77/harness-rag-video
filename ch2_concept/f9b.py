"""F8b v9 (0:54 读): the fish's tail has swept the silt off 玄奘's pre-cut face -> the table of contents is lit;
西行 slides out of its hole as the page; silver silk to 莫贺延碛 lights up, gold silk runs from the two source holes through the footnotes up toward #02/#07."""
import sys, time, math, numpy as np, cv2
from uw9r import *
from ov9 import *
import fish9
from notes8 import Notes
from core import aim
from face8b import face_texture2, section_cards, SECTIONS, SEC_ANG, WEST, SRC_ANG, SRC_HOT
from clouds import fbm_tile

SS = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
OUT = sys.argv[2] if len(sys.argv) > 2 else 'out9/f9b_test'
STAGE = sys.argv[3] if len(sys.argv) > 3 else 'all'
t0 = time.time()
Wd, H0 = int(1920 * SS), int(1080 * SS); sc = Wd / 1920
P_['moon'] = 5.5; P_['amb'] = 11.0
W = pond9(); TX = textures()
S = {g['name']: g for g in W['segs']}
xz = S['玄奘']; seg_extra(xz)
C, u, rf = xz['C'], xz['u'], xz['rf']
E1 = nz(np.cross(Y_, u)); E2 = np.cross(u, E1)

def face_read(N=1024, ems=1.0):
    """玄奘's face after the sweep: lamp-lit flesh, 8 section holes with their cards (西行's has flown out), source holes, silt left at the rim"""
    col, disc, em, holes, srcs, hm, hid, hq = face_texture2(N, seed=5, lamp_dir=(0.0, 0.0), dim=False)
    alb = np.clip(col / (0.192 * hexlin('#FFE3B8'))[None, None], 0, 0.92)
    cards = np.asarray(section_cards(N, holes, N * 0.47)).astype(np.float32) / 255
    pa = cards[..., 3]
    alb = alb * (1 - pa[..., None]) + (cards[..., :3] ** 2.2) * 0.70 * pa[..., None]
    c = N / 2; yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    X, Y = (xx + 0.5 - c) / (N * 0.47), (yy + 0.5 - c) / (N * 0.47); r = np.hypot(X, Y)
    n1 = cv2.resize(fbm_tile(256, 1.7, 41, kmin=4), (N, N)); n2 = cv2.resize(fbm_tile(256, 1.1, 42, kmin=12), (N, N))
    # silt the tail did not reach: a ragged ring at the rim, heavier lower-left (the sweep went up-right -> down-left), a few streaks
    th = np.arctan2(Y, X)
    lowleft = np.clip(0.5 + 0.5 * np.cos(th - math.radians(135)), 0, 1)
    ring = smoothstep(0.74 - 0.10 * lowleft, 0.95, r) * np.clip(0.55 + 0.35 * n1 + 0.25 * lowleft, 0, 1)
    streak = np.clip(np.sin((X * 0.62 + Y * 0.78) * 38 + 2.5 * n2), 0, 1) ** 6 * smoothstep(0.35, 0.9, r) * lowleft * 0.55
    a2 = np.clip(ring + streak * (1 - hm) * 0.8, 0, 0.92) * (r < 1.02)
    silt = SILT[None, None] * (0.85 + 0.12 * n1 + 0.05 * n2)[..., None]
    alb = alb * (1 - a2[..., None]) + silt * a2[..., None]
    em = em * ems * (1 - a2[..., None])
    return dict(alb=alb.astype(np.float32), em=em.astype(np.float32), N=N), holes, srcs, a2

FT, HOLES, SRCS, SILT_A = face_read(1024, ems=float(sys.argv[4]) if len(sys.argv) > 4 else 1.0)
NN = FT['N']; Rt = NN * 0.47
def tex2w(px, py):
    """face texture px -> world point on the face"""
    X, Y = (px - NN / 2) / Rt, (py - NN / 2) / Rt
    return C + u * 0.002 + rf * (X * E1 - Y * E2)

CPOS = C + u * 0.90 + E1 * 0.62 + Y_ * 0.32
cam = aim(CPOS, C, 560 * sc, 600 * sc, vfov=50, W=Wd, H=H0)
def unproj(px, py, zd):
    D = cam.ray(np.array(px * sc), np.array(py * sc)); return cam.pos + D * (zd / float(D @ cam.f))
_D = cam.ray(np.array(905.0 * sc), np.array(118.0 * sc))
LAMP = cam.pos + _D * ((0.30 - float((cam.pos - C) @ u)) / float(_D @ u))
print('lamp dist', np.linalg.norm(LAMP - cam.pos), 'to face', np.linalg.norm(LAMP - C))
opt = dict(faces={0: FT}, lamps=[(LAMP, WARM, float(sys.argv[5]) if len(sys.argv) > 5 else 0.9)], xflow=0.9, stem_rim=0.5, xstem=1.0,
           label_em=0.8, face_ao=0.9, lamp_floor=0.45, lm_res=0.012, label_alpha={'x': 0.97}, spot=(np.array([-0.25, 0.30, 5.6]), 0.62, 1.5, 3.0), lamp_fog=0.25)
ctx = make_ctx(W, TX, opt)
hdr, tr = render(ctx, cam, fro_w=int(560 * max(SS, 0.75)))
tr['fogN_d'] = 2.0; tr['fogN'] = fog_at(tr, 2.0)
np.save('/tmp/f9b_hdr.npy', hdr.astype(np.float16))
if STAGE == 'base':
    disp = finish(bloom(hdr, 0.3) * 1.05, bg_top='#000000', bg_bot='#000000', vignette=0.25, grain=0.0, seed=3)
    save(disp, OUT + '_base.png'); print('base %.1fs' % (time.time() - t0)); sys.exit(0)

from hero8 import wiki_page, page_to_hdr, PAGE_W, PAGE_H, bubble
from frames4 import warp_into, hpt
rng = np.random.default_rng(9)
P2 = lambda p: np.array([float(v[0]) for v in cam.project(np.asarray(p, float)[None])[:2]])
k = sc
yy, xx = np.mgrid[0:H0, 0:Wd].astype(np.float32)

# ---------------------------------------------------------------- page (3D quad: left edge nearer, turned toward the face)
PQ = [(1150, 140), (1745, 116), (1762, 548), (1162, 540)]
PZ = [1.30, 1.58, 1.58, 1.30]
PC3 = [unproj(x, y, z) for (x, y), z in zip(PQ, PZ)]
quad = np.float32([P2(p) for p in PC3])
img, hl, fn, fy = wiki_page()
pcol, pal, pem = page_to_hdr(img, hl)
PG = float(sys.argv[6]) if len(sys.argv) > 6 else 1.0
Hp = cv2.getPerspectiveTransform(np.float32([[0, 0], [PAGE_W, 0], [PAGE_W, PAGE_H], [0, PAGE_H]]), quad)
def page3(px, py):
    a, b = px / PAGE_W, py / PAGE_H
    return (PC3[0] * (1 - a) * (1 - b) + PC3[1] * a * (1 - b) + PC3[2] * a * b + PC3[3] * (1 - a) * b)
dpage = float(np.linalg.norm((PC3[0] + PC3[2]) / 2 - cam.pos))
# ---------------------------------------------------------------- the 西行 hole: open, glowing; the light ribbon to the page
hw = HOLES[WEST]; hc = hw['c']
west = P2(tex2w(*hc))
hq_ = np.float32([P2(tex2w(hc[0] + dx * hw['at'] * 0.9, hc[1] + dy * hw['ar'] * 0.9)) for dx, dy in ((-0.6, -0.8), (0.7, -0.7), (0.8, 0.6), (-0.6, 0.8))])
rib = np.zeros((H0, Wd), np.float32)
cv2.fillPoly(rib, [np.round(np.array([hq_[0], hq_[1], quad[0], quad[3], hq_[2], hq_[3]]) * 4).astype(np.int32)], 1.0, cv2.LINE_AA, 2)
gx = np.clip((xx - west[0]) / max(quad[0][0] - west[0], 1), 0, 1)
rib = cv2.GaussianBlur(rib, (0, 0), 12 * k + 1) * (1 - 0.65 * gx)
streaks = np.clip(0.6 + 0.6 * cv2.resize(fbm_tile(256, 1.6, 73, kmin=6), (Wd, H0)), 0, 1.5)
RIB = float(sys.argv[7]) if len(sys.argv) > 7 else 0.22
hdr += WARM * (rib * streaks * RIB)[..., None]
for j, tt in enumerate((0.30, 0.55, 0.78)):
    qd = hq_ * (1 - tt) + quad * tt
    m = np.zeros((H0, Wd), np.float32)
    cv2.polylines(m, [np.round(qd * 4).astype(np.int32)], True, 1.0, max(1, int(1.2 * k)), cv2.LINE_AA, 2)
    f_ = np.zeros((H0, Wd), np.float32); cv2.fillPoly(f_, [np.round(qd * 4).astype(np.int32)], 1.0, cv2.LINE_AA, 2)
    f_ = cv2.GaussianBlur(f_, (0, 0), 1.5 * k + 0.5); m = cv2.GaussianBlur(m, (0, 0), 0.8 * k + 0.3)
    hdr += hexlin('#F2E2C2') * ((m * 0.12 + f_ * 0.03) * (0.4 + 0.6 * tt))[..., None]
add_star_sprite(hdr, west[0], west[1], hexlin('#FFD9A0'), amp=0.7, core=3.0 * k + 0.5, halo=34 * k, spikes=0.15, spike_len=50 * k)
add_gauss(hdr, west[0], west[1], 90 * k, WARM, 0.05)
# ---------------------------------------------------------------- lamp cone onto the highlighted lines, then the page itself
lx, ly = P2(LAMP)
hlA = hpt(Hp, (40, 340)); hlB = hpt(Hp, (720, 400))
cone = np.zeros((H0, Wd), np.float32)
lc_ = np.array([lx, ly])
cv2.fillPoly(cone, [np.round(np.array([lc_ + np.array([-20, 20]) * k, lc_ + np.array([30, -10]) * k, hlB + np.array([0, -40]) * k, hlB + np.array([0, 60]) * k, hlA + np.array([0, 60]) * k]) * 4).astype(np.int32)], 1.0, cv2.LINE_AA, 2)
hdr += hexlin('#FFD58E') * (cv2.GaussianBlur(cone, (0, 0), 22 * k + 1) * 0.045)[..., None]
vis_p = (tr['Tc'] > dpage - 0.05).astype(np.float32)
fogp = fog_at(tr, dpage)
tmp = np.exp(-SIG_T * dpage)
cw = cv2.warpPerspective(pcol * pal[..., None], Hp, (Wd, H0), flags=cv2.INTER_LINEAR)
aw = cv2.warpPerspective(pal, Hp, (Wd, H0), flags=cv2.INTER_LINEAR) * vis_p
ew = cv2.warpPerspective(pem, Hp, (Wd, H0), flags=cv2.INTER_LINEAR) * vis_p[..., None]
hdr[:] = hdr * (1 - aw[..., None]) + (cw * PG * tmp[None, None] + fogp * aw[..., None] * 0.6) * vis_p[..., None] + ew * PG
# ---------------------------------------------------------------- lantern
lantern3d(hdr, cam, tr, LAMP, height_m=0.10, amp=0.8)
# ---------------------------------------------------------------- silver silk (page links): 莫贺延碛 is read -> bright; the rest stay dim
def skin_pt(g, toward, frac=0.55, up=0.55):
    p = g['A2'] + g['u'] * (np.dot(g['C'] - g['A2'], g['u']) * frac)
    side = np.asarray(toward, float) - p; side = side - (side @ g['u']) * g['u']; side[1] = 0; side = nz(side)
    return p + (side * math.cos(up) + Y_ * math.sin(up)) * g['r'] * 1.0
for nm in LINKS:
    g = S[nm]
    a = skin_pt(xz, g['C'], 0.62, 0.9); b = skin_pt(g, xz['C'], 0.5)
    hot = nm == '莫贺延碛'
    m = (a + b) / 2 + np.array([0, (0.02 if hot else 0.5) + 0.1 * rng.random(), 0])
    pts = [a, a + (m - a) * 0.45 + np.array([0, 0.06 if hot else 0.22, 0]), m, b + (m - b) * 0.5 + np.array([0, 0.05, 0]), b]
    silk(hdr, cam, tr, pts, SILVER * (1.4 if hot else 0.6), amp=0.9 if hot else 0.16, w=1.0 if hot else 0.8, glint=10 if hot else 0, rng=rng)
# ---------------------------------------------------------------- gold silk (citations): source hole -> footnote -> up toward its star
for j, tag_ in ((1, '#02'), (2, '#07')):
    sp = tex2w(*SRCS[j]['c']); fp = page3(*fn[tag_])
    p0 = sp + u * 0.01
    pm = (p0 + fp) / 2 + np.array([0, -0.06, 0]) + u * 0.12
    top = unproj(1560 + 40 * j, -80, 2.4)
    rise1 = fp + (top - fp) * 0.35 + np.array([0.04 * j, 0.05, 0])
    rise2 = fp + (top - fp) * 0.7
    silk(hdr, cam, tr, [p0, pm, fp], GOLD * 1.2, amp=0.9, w=1.0, glint=4, rng=rng)
    silk(hdr, cam, tr, [fp, rise1, rise2, top], GOLD * 1.2, amp=1.0 if j == 2 else 0.8, w=1.1, glint=8, rng=rng)
    spx = P2(sp); fpx = P2(fp)
    add_star_sprite(hdr, spx[0], spx[1], GOLD, amp=0.45, core=1.6 * k + 0.4, halo=11 * k, spikes=0.2, spike_len=18 * k)
    add_star_sprite(hdr, fpx[0] + 10 * k, fpx[1], GOLD, amp=0.5, core=1.3 * k + 0.4, halo=10 * k, spikes=0.3, spike_len=24 * k)
# ---------------------------------------------------------------- silt the tail kicked up, drifting after the fish (up-left)
def silt_cloud(blobs, amt=0.35, seed=5):
    n1 = cv2.resize(fbm_tile(256, 1.8, seed, kmin=3), (Wd, H0)); n2 = cv2.resize(fbm_tile(256, 1.2, seed + 1, kmin=8), (Wd, H0))
    for (p, R, a) in blobs:
        d = float(np.linalg.norm(p - cam.pos)); c = P2(p); rp = R * cam.F / d
        m = a * np.exp(-(((xx - c[0]) / rp) ** 2 + ((yy - c[1]) / (rp * 0.62)) ** 2))
        al = np.clip(m * np.clip(0.5 + 0.4 * n1 + 0.25 * n2, 0, 1.5), 0, 1) * amt * (tr['Tc'] > d - 0.05)
        Lm = AMB_TOP * P_['amb'] * 0.9 + WARM * 0.9 / (np.sum((p - LAMP) ** 2) + 0.1)
        col = SILT * Lm * np.exp(-SIG_T * d) + fog_at(tr, d) * 0.9
        hdr[:] = hdr * (1 - al[..., None]) + col * al[..., None]
rimL = tex2w(NN * 0.5 - Rt * 0.95, NN * 0.5 + Rt * 0.35)
silt_cloud([(rimL + u * 0.10 - E1 * 0.05, 0.16, 1.0), (rimL + u * 0.20 - E1 * 0.22 + Y_ * 0.12, 0.20, 0.8),
            (rimL + u * 0.25 - E1 * 0.42 + Y_ * 0.30, 0.24, 0.55), (tex2w(NN * 0.5, NN * 0.5 + Rt * 1.0) + u * 0.15 - E1 * 0.05, 0.18, 0.7)])
# ---------------------------------------------------------------- bubbles breathing out of the opened holes
for h in HOLES:
    p = P2(tex2w(*h['c']) + u * 0.02)
    for j in range(rng.integers(1, 4) if h['title'] != '西行' else 7):
        bubble(hdr, p[0] + rng.normal(0, 8) * k, p[1] - rng.uniform(8, 120) * k, rng.uniform(1.4, 4.0) * k + 0.5, sc, amp=0.6)
# ---------------------------------------------------------------- the fish: tail has just swept the face, now rising up-left
FPX = (300, 165); FD = 2.7
FPOS = unproj(FPX[0], FPX[1], FD)
dfish = float(np.linalg.norm(FPOS - cam.pos))
Lpx = 0.78 * cam.F / dfish
ang = 20.0
nose = (FPX[0] * k - 0.5 * Lpx * math.cos(math.radians(ang)), FPX[1] * k - 0.5 * Lpx * math.sin(math.radians(ang)))
Fs = fish9.fish_sprite(int(Lpx * 1.2) + 40, drift=5, seed=3)
tm = np.exp(-SIG_T * dfish * 0.35)
fish9.place(hdr, Fs, nose, ang, Lpx, flip=False, tint=tm * 0.80, fog=fog_at(tr, dfish)[int(FPX[1] * k), int(FPX[0] * k)] * 0.8, gold=1.0, bend=0.25)
# ---------------------------------------------------------------- marine snow + silt motes around the face
mot = []
for kk in range(160):
    mot.append(rimL + u * rng.uniform(0.0, 0.35) - E1 * rng.uniform(-0.1, 0.6) + Y_ * rng.uniform(-0.05, 0.5))
particles(hdr, cam, tr, ctx, rng, n=int(1100 * max(SS, 0.6)), dmax=9.0, shaft_pts=np.array(mot), amp=0.9)
print('overlays %.1fs' % (time.time() - t0), flush=True)
hdr = bloom(hdr, 0.30)
disp = finish(hdr * 1.05, bg_top='#000000', bg_bot='#000000', vignette=0.28, grain=0.010, seed=4)
clean = subtitle(disp, '找到这一页，读整理好的知识', scale=sc)
save(clean, OUT + '_clean.png')
np.save('/tmp/f9b_info.npy', dict(west=west, quad=quad, lamp=(lx, ly), fish=FPX, fn02=P2(page3(*fn['#02'])), fn07=P2(page3(*fn['#07'])),
        node=P2(xz['A']), top=P2(xz['top'] + Y_ * 0.8), label=P2(xz['A2'] + xz['u'] * 1.2 + Y_ * xz['r']), rimL=P2(rimL), cen=P2(C)), allow_pickle=True)
# ---- labelled storyboard version
lab = tag(clean, 'F8b · 0:54', '读：断面 = 目录，「西行」展开成页', scale=sc)
N = Notes(Wd, H0, sc)
q = lambda x, y: (x * sc, y * sc)
cen = P2(C); card = P2(tex2w(*HOLES[0]['c']))
N.note([tuple(cen), tuple(card)], q(40, 832), ['断面 = 这一页的目录：中间是词条名和摘要，', '一圈大孔是章节，外圈小孔是出处'])
tail = (FPX[0] * k + 0.45 * Lpx * math.cos(math.radians(ang)), FPX[1] * k + 0.45 * Lpx * math.sin(math.radians(ang)))
N.note([tail, tuple(P2(rimL))], q(40, 560), ['鱼尾刚扫过：泥落下去，目录亮出来', '（边沿还剩一圈泥，泥雾正往左散）'])
sv = None
for nm in ['莫贺延碛']:
    g = S[nm]; a = skin_pt(xz, g['C'], 0.62, 0.9); b = skin_pt(g, xz['C'], 0.5)
    sv = P2(a + (b - a) * 0.18 + np.array([0, 0.03, 0]))
N.note([tuple(sv)], q(40, 390), ['银丝亮了：这句里的「莫贺延碛」是页面链接，', '顺着它就到隔壁那节藕'])
N.note([(lx, ly)], q(960, 26), ['马灯 = 大模型：暖光扫过这一页，读出要用的那句'])
N.note([tuple(west)], q(1180, 590), ['「西行」这一节从孔里滑出来，展开成整理好的一页'])
gp = P2(unproj(1560 + 80, -80, 2.4) * 0.25 + page3(*fn['#07']) * 0.75)
N.note([tuple(gp), tuple(P2(tex2w(*SRCS[2]['c'])))], q(1180, 652), ['金丝 = 出处：两个出处小孔 → 脚注 #02 / #07，', '再往上绷向窗里那两颗星（下一拍收回原文）'])
lb = P2(xz['C'] - xz['u'] * 0.62 + Y_ * xz['r'] * 0.95)
N.note([tuple(lb)], q(1180, 754), ['签条「玄奘」= 页面名；', '这节藕的茎还连着水面上「玄奘」那片叶'])
lab = N.apply(lab)
save(lab, OUT + '_labeled.png')
print('done %.1fs' % (time.time() - t0))
