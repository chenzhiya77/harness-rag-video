"""F8b: the cut face of the 玄奘 root = the table of contents of its Wiki page.
centre hole = entry name + summary, ring of 8 big holes = sections, outer small holes = sources (出处)."""
import math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
from core import *
from clouds import fbm_tile
from hero8 import mixc

SECTIONS = ['生平', '出家', '西行', '求法', '归国', '译经', '著述', '影响']
SEC_ANG = [-102 + 45 * k for k in range(8)]          # screen degrees (y down); 西行 at -12 (toward the page on the right)
WEST = 2
SRC_ANG = [a + 22.5 for a in SEC_ANG]                 # small rim holes between the big ones
SRC_HOT = {1: '#02', 2: '#07'}                         # the two sources used by the 西行 sentence (either side of 西行)

def face_texture2(N=1024, seed=5, lamp_dir=(0.70, -0.62), dim=False):
    rng = np.random.default_rng(seed)
    c = N / 2; R = N * 0.47
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    X = (xx + 0.5 - c) / R; Y = (yy + 0.5 - c) / R
    r = np.hypot(X, Y); th = np.arctan2(Y, X)
    disc = np.clip((1 - r) * R / 1.5 + 0.5, 0, 1)
    n1 = cv2.resize(fbm_tile(256, 2.2, seed, kmin=3), (N, N))
    pol = cv2.remap(fbm_tile(512, 1.6, seed + 1, kmin=8), ((th / (2 * np.pi) % 1) * 511).astype(np.float32), (r * 90 % 512).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    flesh = mixc(hexlin('#F3EAD6'), hexlin('#DCCBA6'), np.clip(0.35 + 0.25 * np.tanh(n1) + 0.12 * np.tanh(pol), 0, 1))
    dots = np.zeros((N, N), np.float32)
    for _ in range(420):
        rr_ = math.sqrt(rng.uniform(0.02, 0.9)); aa = rng.uniform(0, 2 * np.pi)
        cv2.circle(dots, (int(c + rr_ * R * math.cos(aa)), int(c + rr_ * R * math.sin(aa))), int(rng.uniform(1.5, 3.5) * N / 1024), 1.0, -1, cv2.LINE_AA)
    dots = cv2.GaussianBlur(dots, (0, 0), 1.0)
    flesh = flesh * (1 - 0.25 * dots[..., None]) + hexlin('#C8B48A') * (0.25 * dots)[..., None]
    # fresh break: fibrous, slightly torn texture radiating out (it was snapped, not sliced)
    tear = cv2.remap(fbm_tile(512, 1.2, seed + 3, kmin=30), ((th / (2 * np.pi) % 1) * 511 * 6 % 511).astype(np.float32), (r * 40 % 512).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    flesh = flesh * (0.96 + 0.05 * np.tanh(tear))[..., None]
    skin = smoothstep(0.945, 0.965, r)
    flesh = mixc(flesh, hexlin('#9C7B52'), skin * 0.9)
    flesh = flesh * (1 - 0.35 * smoothstep(0.985, 1.0, r))[..., None]
    holes = []
    hm = np.zeros((N, N), np.float32); hq = np.ones((N, N), np.float32) * 9; hid = -np.ones((N, N), np.int32)
    def add_hole(cx_, cy_, ar, at_, ang, k):
        ca, sa = math.cos(ang), math.sin(ang)
        s = (X - cx_) * ca + (Y - cy_) * sa; t = -(X - cx_) * sa + (Y - cy_) * ca
        ate = at_ * (1 + 0.28 * np.clip(s / ar, -1, 1))
        q = np.sqrt((s / ar) ** 2 + (t / ate) ** 2)
        m = np.clip((1 - q) * ar * R / 1.4 + 0.5, 0, 1)
        sel = q < hq
        hq[sel] = q[sel]; hid[sel & (m > 0)] = k
        np.maximum(hm, m, out=hm)
    for k, ttl in enumerate(SECTIONS):
        a = math.radians(SEC_ANG[k])
        cx_, cy_ = 0.56 * math.cos(a), 0.56 * math.sin(a)
        add_hole(cx_, cy_, 0.205, 0.172, a, k)
        holes.append(dict(title=ttl, ang=SEC_ANG[k], c=(c + cx_ * R, c + cy_ * R), ar=0.205 * R, at=0.172 * R))
    srcs = []
    for j in range(8):
        a = math.radians(SRC_ANG[j])
        add_hole(0.87 * math.cos(a), 0.87 * math.sin(a), 0.050, 0.046, a, 100 + j)
        srcs.append(dict(c=(c + 0.87 * math.cos(a) * R, c + 0.87 * math.sin(a) * R), hot=SRC_HOT.get(j), r=0.05 * R))
    add_hole(0.0, 0.0, 0.150, 0.150, 0.0, 200)
    lx, ly = lamp_dir
    ed = smoothstep(0.80, 0.97, hq) * (1 - smoothstep(0.97, 1.03, hq))
    gx = cv2.Sobel(hq, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(hq, cv2.CV_32F, 0, 1, ksize=3)
    gn = np.sqrt(gx * gx + gy * gy) + 1e-6
    face_l = np.clip(-(gx * lx + gy * ly) / gn, 0, 1)
    lamp = 0.30 + 0.70 * np.clip(0.5 + 0.5 * (X * lx + Y * ly), 0, 1) ** 1.5
    col = flesh * hexlin('#FFE3B8') * (0.05 + 0.26 * lamp)[..., None] + flesh * hexlin('#6FB8BE') * 0.02
    halo = np.exp(-np.clip(hq - 1.0, 0, None) / 0.22) * (hq > 1.0)
    big = (hid >= 0) & (hid < 8)
    wts = np.full(8, 0.45, np.float32); wts[WEST] = 1.6
    hw_ = np.where(big, wts[np.clip(hid, 0, 7)], 0.12)
    if dim: hw_ = hw_ * 0.25
    col += hexlin('#FFC98A') * (halo * hw_ * 0.05)[..., None] * flesh / hexlin('#F3EAD6')
    spk = smoothstep(2.3, 3.2, cv2.resize(fbm_tile(512, 0.8, seed + 7, kmin=40), (N, N))) * (lamp ** 2)
    col += hexlin('#FFF6E6') * (spk * 0.06)[..., None]
    wall = smoothstep(0.55, 1.0, hq)
    inner = mixc(hexlin('#3A2410') * 0.05, hexlin('#D9B47A') * 0.10, wall * np.clip(0.4 + 0.6 * (X * 0.6 + Y * 0.8 + 0.2), 0, 1))
    col = col * (1 - hm[..., None]) + inner * hm[..., None]
    col += hexlin('#FFF1D2') * (ed * face_l * (1 - hm * 0.3) * 0.10)[..., None]
    em = np.zeros((N, N, 3), np.float32)
    for k in range(8):
        g = np.exp(-(hq / 0.62) ** 2) * (hid == k)
        amp = 0.45 if k != WEST else 4.2
        if dim: amp = 0.08
        em += hexlin('#FFC98A') * (g * 0.16 * amp)[..., None]
    for j in range(8):
        sel = (hid == 100 + j)
        if SRC_HOT.get(j) and not dim:
            em += hexlin('#FFC46B') * (np.exp(-(hq / 0.75) ** 2) * sel * 0.30)[..., None]
        else:
            em += hexlin('#7FE3FF') * (np.exp(-(hq / 0.7) ** 2) * sel * (0.006 if dim else 0.014))[..., None]
    cen = (hid == 200)
    em += hexlin('#7FE3FF' if not dim else '#8BF0C2') * (np.exp(-(hq / 0.8) ** 2) * cen * (0.05 if not dim else 0.16))[..., None]
    return col * disc[..., None], disc, em * disc[..., None], holes, srcs, hm, hid, hq

def section_cards(N, holes, R, skip=WEST):
    """a small folded card deep in each section hole, titled with the section name (西行's card has flown out;
    skip=None keeps it in its hole, as at 52.9 s before it slides out)."""
    img = Image.new('RGBA', (N, N), (0, 0, 0, 0))
    for k, h in enumerate(holes):
        if k == skip: continue
        cx, cy = h['c']
        w, hh = h['at'] * 1.22, h['ar'] * 0.98
        pg = Image.new('RGBA', (int(w), int(hh)), (0, 0, 0, 0)); pd = ImageDraw.Draw(pg)
        pd.rounded_rectangle((0, 0, w - 1, hh - 1), radius=int(w * 0.07), fill=(250, 238, 210, 235))
        fs = int(min(w / 2.5, hh * 0.40))
        pd.text((w / 2, hh * 0.34), h['title'], font=font(SERIF, fs), fill=(66, 42, 20, 255), anchor='mm')
        for j in range(2):
            y = hh * (0.64 + 0.15 * j)
            pd.rounded_rectangle((w * 0.16, y, w * (0.84 if j < 1 else 0.58), y + hh * 0.055), radius=2, fill=(120, 95, 70, 150))
        img.alpha_composite(pg, (int(cx - 0.06 * h['at'] - pg.size[0] / 2), int(cy - 0.08 * h['ar'] - pg.size[1] / 2)))
    # the centre: entry name + one-line summary on a round paper lid, ringed in the entity's cyan
    c = N / 2; rc = 0.150 * R * 0.86
    dr = ImageDraw.Draw(img)
    dr.ellipse((c - rc, c - rc, c + rc, c + rc), fill=(250, 240, 216, 245), outline=(127, 227, 255, 255), width=max(2, int(rc * 0.07)))
    dr.text((c, c - rc * 0.16), '玄奘', font=font(SERIF, int(rc * 0.62)), fill=(48, 32, 18, 255), anchor='mm')
    dr.rounded_rectangle((c - rc * 0.52, c + rc * 0.36, c + rc * 0.52, c + rc * 0.44), radius=2, fill=(120, 95, 70, 160))
    dr.rounded_rectangle((c - rc * 0.38, c + rc * 0.56, c + rc * 0.38, c + rc * 0.64), radius=2, fill=(120, 95, 70, 140))
    return img

if __name__ == '__main__':
    N = 1024
    col, al, em, holes, srcs, hm, hid, hq = face_texture2(N)
    cards = np.asarray(section_cards(N, holes, N * 0.47)).astype(np.float32) / 255
    pa = cards[..., 3] * np.clip(hm * 2 - 0.6, 0, 1) if False else cards[..., 3]
    col = col * (1 - pa[..., None]) + (cards[..., :3] ** 2.2) * 0.42 * pa[..., None]
    out = finish(bloom((col + em).astype(np.float32), 0.5), bg_top='#03100F', bg_bot='#06100E', vignette=0.0, seed=1)
    save(out, '/tmp/face8b.png')
