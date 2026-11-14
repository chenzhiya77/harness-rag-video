import math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
from core import *
from clouds import fbm_tile

def mixc(a, b, t):
    t = np.asarray(t, np.float32)
    if t.ndim: t = t[..., None]
    return a * (1 - t) + b * t

HOLES = [  # (title, angle deg (screen coords, y down), weight)
    ('玄奘', -28, 1.0), ('莫贺延碛', 17, 0.75), ('伊吾', 62, 0.4), ('《大唐西域记》', 107, 0.35),
    ('长安', 152, 0.3), ('高昌', 197, 0.3), ('瓜州', 242, 0.4), ('玉门关', 287, 0.7)]

def face_texture(N=1024, seed=5, lamp_dir=(0.75, -0.55)):
    """canonical cut face of the 玄奘 lotus root. returns albedo-lit colour (linear, premult by disc), alpha, emissive,
    and hole centres (in texture px)."""
    rng = np.random.default_rng(seed)
    c = N / 2; R = N * 0.47
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    X = (xx + 0.5 - c) / R; Y = (yy + 0.5 - c) / R
    r = np.hypot(X, Y); th = np.arctan2(Y, X)
    disc = np.clip((1 - r) * R / 1.5 + 0.5, 0, 1)
    # flesh: creamy, fibrous, with tiny vascular dots
    n1 = cv2.resize(fbm_tile(256, 2.2, seed, kmin=3), (N, N))
    pol = cv2.remap(fbm_tile(512, 1.6, seed + 1, kmin=8), ((th / (2 * np.pi) % 1) * 511).astype(np.float32), (r * 90 % 512).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    flesh = mixc(hexlin('#F3EAD6'), hexlin('#DCCBA6'), np.clip(0.35 + 0.25 * np.tanh(n1) + 0.12 * np.tanh(pol), 0, 1))
    dots = np.zeros((N, N), np.float32)
    for _ in range(420):
        rr_ = math.sqrt(rng.uniform(0.02, 0.9)); aa = rng.uniform(0, 2 * np.pi)
        cv2.circle(dots, (int(c + rr_ * R * math.cos(aa)), int(c + rr_ * R * math.sin(aa))), int(rng.uniform(1.5, 3.5) * N / 1024), 1.0, -1, cv2.LINE_AA)
    dots = cv2.GaussianBlur(dots, (0, 0), 1.0)
    flesh = flesh * (1 - 0.25 * dots[..., None]) + hexlin('#C8B48A') * (0.25 * dots)[..., None]
    # skin band and bevel
    skin = smoothstep(0.945, 0.965, r)
    flesh = mixc(flesh, hexlin('#9C7B52'), skin * 0.9)
    flesh = flesh * (1 - 0.35 * smoothstep(0.985, 1.0, r))[..., None]
    # holes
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
    for k, (ttl, ang, wgt) in enumerate(HOLES):
        a = math.radians(ang)
        cx_, cy_ = 0.55 * math.cos(a), 0.55 * math.sin(a)
        add_hole(cx_, cy_, 0.205, 0.168, a, k)
        holes.append(dict(title=ttl, w=wgt, ang=ang, c=(c + cx_ * R, c + cy_ * R), ar=0.205 * R, at=0.168 * R))
    for k in range(8):
        a = math.radians(HOLES[k][1] + 22.5)
        add_hole(0.865 * math.cos(a), 0.865 * math.sin(a), 0.048, 0.045, a, 100 + k)
    add_hole(0.0, 0.0, 0.085, 0.085, 0.0, 200)
    # wet rim of each hole, catching the lamp
    lx, ly = lamp_dir
    ed = smoothstep(0.80, 0.97, hq) * (1 - smoothstep(0.97, 1.03, hq))
    gx = cv2.Sobel(hq, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(hq, cv2.CV_32F, 0, 1, ksize=3)
    gn = np.sqrt(gx * gx + gy * gy) + 1e-6
    face_l = np.clip(-(gx * lx + gy * ly) / gn, 0, 1)
    # lighting of the flesh: lamp from upper right, ambient teal, holes glowing warm
    lamp = 0.30 + 0.70 * np.clip(0.5 + 0.5 * (X * lx + Y * ly), 0, 1) ** 1.5
    col = flesh * hexlin('#FFE3B8') * (0.05 + 0.26 * lamp)[..., None] + flesh * hexlin('#6FB8BE') * 0.02
    # subsurface: light from the lit holes diffuses into the flesh around them
    halo = np.exp(-np.clip(hq - 1.0, 0, None) / 0.22) * (hq > 1.0)
    wts = np.array([1.0 if k == 0 else (0.35 + 0.65 * HOLES[k][2]) if k < 8 else 0.2 for k in range(9)], np.float32)
    hw_ = np.where((hid >= 0) & (hid < 8), wts[np.clip(hid, 0, 7)], 0.15)
    col += hexlin('#FFC98A') * (halo * hw_ * 0.05)[..., None] * flesh / hexlin('#F3EAD6')
    # wet sheen speckles on the lamp side
    spk = smoothstep(2.3, 3.2, cv2.resize(fbm_tile(512, 0.8, seed + 7, kmin=40), (N, N))) * (lamp ** 2)
    col += hexlin('#FFF6E6') * (spk * 0.06)[..., None]
    # inner tunnel walls (holes): deep, glowing, with a page in each
    # tunnel: inner wall visible on the lower-right (depth offset), dark ring, glowing far end
    wall = smoothstep(0.55, 1.0, hq)
    inner = mixc(hexlin('#3A2410') * 0.05, hexlin('#D9B47A') * 0.10, wall * np.clip(0.4 + 0.6 * (X * 0.6 + Y * 0.8 + 0.2), 0, 1))
    col = col * (1 - hm[..., None]) + inner * hm[..., None]
    col += hexlin('#FFF1D2') * (ed * face_l * (1 - hm * 0.3) * 0.10)[..., None]
    em = np.zeros((N, N, 3), np.float32)
    for k, h in enumerate(holes):
        sel = (hid == k)
        g = np.exp(-(hq / 0.62) ** 2) * sel
        amp = 0.35 + 0.65 * h['w']
        if k == 0: amp = 4.0
        em += hexlin('#FFC98A') * (g * 0.16 * amp)[..., None]
    smallh = (hid >= 100) & (hid < 200)
    em += hexlin('#7FE3FF') * (np.exp(-(hq / 0.7) ** 2) * smallh * 0.012)[..., None]
    cen = (hid == 200)
    em += hexlin('#7FE3FF') * (np.exp(-(hq / 0.7) ** 2) * cen * 0.07)[..., None]
    return col * disc[..., None], disc, em * disc[..., None], holes, hm, hid

def hole_pages(N, holes, sc_tex=1.0):
    """little glowing pages sitting deep in each hole (except the main one, whose page has flown out)"""
    img = Image.new('RGBA', (N, N), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
    for k, h in enumerate(holes):
        if k == 0: continue
        cx, cy = h['c']
        w, hh = h['at'] * 1.10, h['ar'] * 0.84
        ang = h['ang']
        a = int(255 * (0.55 + 0.45 * h['w']))
        pg = Image.new('RGBA', (int(w), int(hh)), (0, 0, 0, 0)); pd = ImageDraw.Draw(pg)
        pd.rounded_rectangle((0, 0, w - 1, hh - 1), radius=int(w * 0.06), fill=(250, 236, 205, a))
        ttl = h['title']
        fs = int(min(w / (len(ttl) + 0.6), hh * 0.24))
        f = font(SERIF, fs)
        pd.text((w / 2, hh * 0.22), ttl, font=f, fill=(70, 46, 24, 255), anchor='mm')
        for j in range(4):
            y = hh * (0.42 + 0.13 * j)
            pd.rounded_rectangle((w * 0.14, y, w * (0.86 if j < 3 else 0.6), y + hh * 0.045), radius=2, fill=(120, 95, 70, 150))
        pg = pg.rotate(-(ang + 90) * 0.0 + 0, expand=True, resample=Image.BICUBIC)
        ox, oy = -0.10 * h['at'], -0.12 * h['ar']
        img.alpha_composite(pg, (int(cx + ox - pg.size[0] / 2), int(cy + oy - pg.size[1] / 2)))
    return img

# ---------------------------------------------------------------- the unfolded Wiki page
PAGE_W, PAGE_H = 1000, 720
def wiki_page():
    """canonical page (RGBA uint8, display-referred) + highlight mask + footnote anchor points"""
    img = Image.new('RGBA', (PAGE_W, PAGE_H), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
    dr.rounded_rectangle((0, 0, PAGE_W - 1, PAGE_H - 1), radius=26, fill=(247, 237, 214, 255), outline=(206, 180, 132, 255), width=3)
    hl = Image.new('L', (PAGE_W, PAGE_H), 0); dh = ImageDraw.Draw(hl)
    ink, soft, link = (52, 36, 22, 255), (120, 98, 72, 255), (40, 120, 104, 255)
    x0 = 62
    f_t = font(SERIF, 66); f_m = font(SANS_R, 25); f_h = font(SANS_B, 29); f_b = font(SERIF_R, 30); f_hb = font(SERIF_M, 31)
    f_s = font(SANS_B, 17); f_f = font(SANS_R, 21); f_tag = font(SANS_M, 22)
    dr.text((x0, 52), '玄奘', font=f_t, fill=ink, anchor='lt')
    tw = dr.textlength('玄奘', font=f_t)
    dr.rounded_rectangle((x0 + tw + 22, 70, x0 + tw + 22 + 70, 104), radius=17, fill=(127, 227, 255, 255))
    dr.text((x0 + tw + 57, 87), '人物', font=f_tag, fill=(8, 40, 52, 255), anchor='mm')
    dr.text((x0, 140), '唐代高僧 · 别名：唐僧、三藏法师 · 著《大唐西域记》', font=f_m, fill=soft, anchor='lt')
    dr.line((x0, 186, PAGE_W - x0, 186), fill=(206, 180, 132, 255), width=2)
    dr.text((x0, 210), '西行', font=f_h, fill=ink, anchor='lt')
    def run(x, y, parts, f):
        for (txt, kind) in parts:
            col = link if kind == 'link' else (soft if kind == 'soft' else ink)
            dr.text((x, y), txt, font=f, fill=col, anchor='ls')
            w = dr.textlength(txt, font=f)
            if kind == 'link':
                dr.line((x, y + 5, x + w, y + 5), fill=(40, 120, 104, 160), width=2)
            x += w
        return x
    y = 290
    run(x0, y, [('他从', 'soft'), ('长安', 'link'), ('出发，经凉州、', 'soft'), ('瓜州', 'link'), ('西行，夜里偷渡出关。', 'soft')], f_b)
    # the sentence the answer needs: highlighted
    yA, yB = 352, 404
    fn = {}; sups = []
    for (yy, parts) in ((yA, [('贞观三年，玄奘出', None), ('玉门关', 'link'), ('，独涉', None), ('莫贺延碛', 'link'), ('#07', 'sup'), ('，', None)]),
                        (yB, [('四夜五日滴水未进', None), ('#02', 'sup'), ('，几近渴死。', None)])):
        x = x0
        x_start = x
        for (txt, kind) in parts:
            if kind == 'sup':
                w = dr.textlength(txt, font=f_s) + 6
                dr.rounded_rectangle((x + 2, yy - 40, x + w, yy - 20), radius=5, fill=(255, 196, 107, 255))
                dr.text((x + 3 + (w - 4) / 2, yy - 30), txt, font=f_s, fill=(90, 50, 8, 255), anchor='mm')
                fn[txt] = (x + w / 2, yy - 30)
                sups.append((x + 1, yy - 41, x + w + 1, yy - 19))
                x += w + 2
                continue
            col = (40, 110, 96, 255) if kind == 'link' else (40, 24, 8, 255)
            dr.text((x, yy), txt, font=f_hb, fill=col, anchor='ls')
            w = dr.textlength(txt, font=f_hb)
            if kind == 'link': dr.line((x, yy + 5, x + w, yy + 5), fill=(40, 110, 96, 170), width=2)
            x += w
        dh.rounded_rectangle((x_start - 10, yy - 38, x + 10, yy + 12), radius=8, fill=255)
    for r_ in sups: dh.rounded_rectangle(r_, radius=5, fill=0)
    y = 466
    run(x0, y, [('第五夜，老马寻到一处水草，他才活了下来，', 'soft')], f_b)
    run(x0, y + 50, [('随后抵达', 'soft'), ('伊吾', 'link'), ('。', 'soft')], f_b)
    dr.line((x0, 576, PAGE_W - x0, 576), fill=(206, 180, 132, 200), width=1)
    fy = {}
    for j, (k, txt) in enumerate((('#02', '出玉门关后，玄奘独行穿越莫贺延碛，四夜五日滴水未进'), ('#07', '三藏法师独涉莫贺延碛，长八百余里，古曰沙河'))):
        yy = 612 + j * 40
        dr.rounded_rectangle((x0, yy - 13, x0 + 50, yy + 13), radius=5, fill=(255, 196, 107, 255))
        dr.text((x0 + 25, yy), k, font=f_s, fill=(90, 50, 8, 255), anchor='mm')
        dr.text((x0 + 64, yy), txt, font=f_f, fill=soft, anchor='lm')
        fy[k] = (x0, yy)
    # paper texture
    a = np.asarray(img).astype(np.float32)
    n = cv2.resize(fbm_tile(256, 2.4, 61, kmin=3), (PAGE_W, PAGE_H))
    paper = (a[..., 0] > 200) & (a[..., 1] > 190)
    for ch in range(3): a[..., ch] = np.where(paper, a[..., ch] * (0.96 + 0.035 * np.tanh(n)), a[..., ch])
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    hl = np.asarray(hl.filter(ImageFilter.GaussianBlur(3)), np.float32) / 255.0
    return img, hl, fn, fy

def wiki_page_answer():
    """r31: the film's page (Ch2Final 53.35-56.5 s), read in ~2 s on a small screen: the answer is the page.  Title and 西行 as
    wiki_page; the answer sentence 50 px (31) in three lines, 莫贺延碛 alone on the middle one, bold, on a deeper marker that glows
    (kw); the lines before / after it faint; footnotes as wiki_page.  Returns img, hl, fn, fy (as wiki_page), kw (keyword mask),
    cone (page px the lantern's cone falls between), route (the gold threads' page px: tag -> points, into the footnote tag and
    round the bottom / right margins, off the text; final30_under.gold_curves / underfx3)"""
    img = Image.new('RGBA', (PAGE_W, PAGE_H), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
    dr.rounded_rectangle((0, 0, PAGE_W - 1, PAGE_H - 1), radius=26, fill=(247, 237, 214, 255), outline=(206, 180, 132, 255), width=3)
    hl = Image.new('L', (PAGE_W, PAGE_H), 0); dh = ImageDraw.Draw(hl); kwm = Image.new('L', (PAGE_W, PAGE_H), 0); dk = ImageDraw.Draw(kwm)
    ink, soft, faint, link = (30, 18, 6, 255), (120, 98, 72, 255), (156, 136, 108, 255), (24, 96, 84, 255)
    x0 = 62
    f_t = font(SERIF, 66); f_m = font(SANS_R, 25); f_h = font(SANS_B, 29); f_c = font(SERIF_R, 25); f_a = font(SERIF_M, 50); f_k = font(SERIF, 54)
    f_s = font(SANS_B, 21); f_f = font(SANS_R, 21); f_tag = font(SANS_M, 22); f_s0 = font(SANS_B, 17)
    dr.text((x0, 52), '玄奘', font=f_t, fill=ink, anchor='lt')
    tw = dr.textlength('玄奘', font=f_t)
    dr.rounded_rectangle((x0 + tw + 22, 70, x0 + tw + 22 + 70, 104), radius=17, fill=(127, 227, 255, 255))
    dr.text((x0 + tw + 57, 87), '人物', font=f_tag, fill=(8, 40, 52, 255), anchor='mm')
    dr.text((x0, 140), '唐代高僧 · 别名：唐僧、三藏法师 · 著《大唐西域记》', font=f_m, fill=soft, anchor='lt')
    dr.line((x0, 186, PAGE_W - x0, 186), fill=(206, 180, 132, 255), width=2)
    dr.text((x0, 210), '西行', font=f_h, fill=ink, anchor='lt')
    dr.text((x0, 276), '他从长安出发，经凉州、瓜州西行，夜里偷渡出关。', font=f_c, fill=faint, anchor='ls')
    fn = {}; sups = []
    for (yy, parts) in ((346, [('贞观三年，玄奘出', None), ('玉门关', 'link'), ('，', None)]),
                        (416, [('独涉', None), ('莫贺延碛', 'kw'), ('#07', 'sup'), ('，', None)]),
                        (486, [('四夜五日滴水未进', None), ('#02', 'sup'), ('，几近渴死。', None)])):
        x = x_start = x0
        for (txt, kind) in parts:
            if kind == 'sup':
                w = dr.textlength(txt, font=f_s) + 8
                dr.rounded_rectangle((x + 3, yy - 52, x + w + 1, yy - 26), radius=6, fill=(255, 196, 107, 255))
                dr.text((x + 3 + (w - 2) / 2, yy - 39), txt, font=f_s, fill=(90, 50, 8, 255), anchor='mm')
                fn[txt] = (x + w / 2, yy - 39); sups.append((x + 2, yy - 53, x + w + 2, yy - 25)); x += w + 3
                continue
            f_ = f_k if kind == 'kw' else f_a; w = dr.textlength(txt, font=f_)
            dr.text((x, yy), txt, font=f_, fill=link if kind == 'link' else ink, anchor='ls')
            if kind == 'link': dr.line((x, yy + 7, x + w, yy + 7), fill=(24, 96, 84, 190), width=3)
            if kind == 'kw':
                dr.line((x, yy + 9, x + w, yy + 9), fill=(214, 128, 24, 255), width=5)
                dk.rounded_rectangle((x - 8, yy - 56, x + w + 8, yy + 16), radius=10, fill=255)
            x += w
        dh.rounded_rectangle((x_start - 12, yy - 54, x + 12, yy + 16), radius=10, fill=255)
    for r_ in sups: dh.rounded_rectangle(r_, radius=6, fill=0); dk.rounded_rectangle(r_, radius=6, fill=0)
    dr.text((x0, 540), '第五夜，老马寻到一处水草，他才活了下来，随后抵达伊吾。', font=f_c, fill=faint, anchor='ls')
    dr.line((x0, 572, PAGE_W - x0, 572), fill=(206, 180, 132, 200), width=1)
    fy = {}
    for j, (k, txt) in enumerate((('#07', '三藏法师独涉莫贺延碛，长八百余里，古曰沙河'), ('#02', '出玉门关后，玄奘独行穿越莫贺延碛，四夜五日滴水未进'))):
        yy = 610 + j * 40
        dr.rounded_rectangle((x0, yy - 13, x0 + 50, yy + 13), radius=5, fill=(255, 196, 107, 255))
        dr.text((x0 + 25, yy), k, font=f_s0, fill=(90, 50, 8, 255), anchor='mm')
        dr.text((x0 + 64, yy), txt, font=f_f, fill=soft, anchor='lm')
        fy[k] = (x0, yy)
    a = np.asarray(img).astype(np.float32)
    n = cv2.resize(fbm_tile(256, 2.4, 61, kmin=3), (PAGE_W, PAGE_H))
    paper = (a[..., 0] > 200) & (a[..., 1] > 190)
    for ch in range(3): a[..., ch] = np.where(paper, a[..., ch] * (0.96 + 0.035 * np.tanh(n)), a[..., ch])
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    hl = np.asarray(hl.filter(ImageFilter.GaussianBlur(3)), np.float32) / 255.0
    kw = np.asarray(kwm.filter(ImageFilter.GaussianBlur(4)), np.float32) / 255.0
    # the gold threads plug into the footnote tags and run round the page's bottom and right margins to the stars, off the text:
    # #07 (top 1640 px) outside, #02 (1600 px) inside, so they do not cross
    route = {'#07': [(62, 610), (24, 614), (24, 704), (500, 704), (978, 704), (978, 360), (978, 14)],
             '#02': [(62, 650), (42, 654), (42, 688), (500, 688), (962, 688), (962, 360), (962, 30)]}
    return img, hl, fn, fy, kw, [(40, 330), (760, 450)], route

def page_to_hdr(img, hl, lamp_uv=(0.02, -0.30), v0=0.53, kw=None):
    """linear page colour lit by the lamp sweep, alpha, emissive highlight (r31: v0 = the sweep's row, kw = a keyword marked
    deeper and glowing more, for wiki_page_answer)"""
    a = np.asarray(img).astype(np.float32) / 255.0
    col = a[..., :3] ** 2.2; al = a[..., 3]
    h, w = al.shape
    lum = a[..., :3].mean(-1)
    paper = smoothstep(0.55, 0.80, lum)              # 1 on paper, 0 on ink
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = xx / w, yy / h
    # the lamp's light sweeps along the highlighted lines (moving left -> right)
    band = np.exp(-((v - v0) / 0.13) ** 2) * (0.35 + 0.65 * smoothstep(-0.1, 0.55, u)) * (1 - 0.6 * smoothstep(0.75, 1.05, u))
    dl = np.hypot(u - lamp_uv[0], (v - lamp_uv[1]) * 0.72)
    fall = 1 / (1 + (dl / 0.7) ** 2)
    light = 0.20 + 0.30 * fall + 0.38 * band
    lit = col * hexlin('#FFE6BE') * light[..., None] + col * hexlin('#7FC8C8') * 0.035
    hp = hl * paper
    lit = lit * (1 - hp[..., None]) + hexlin('#FFC870') * (0.55 * (0.6 + 0.4 * band))[..., None] * hp[..., None]
    em = hexlin('#FFC46B') * (hp * (0.10 + 0.25 * band))[..., None]
    if kw is not None:
        kp = kw * paper
        lit = lit * (1 - kp[..., None]) + hexlin('#FFAE45') * 0.62 * kp[..., None]
        em = em + hexlin('#FFB54F') * (0.30 * kp)[..., None]
    return lit.astype(np.float32), al.astype(np.float32), em.astype(np.float32)

# ---------------------------------------------------------------- 马灯 in an air bubble
def lantern(Hl, ss=4):
    """hurricane lantern (ch.1 colours). returns premult linear colour, alpha, emissive (final res), centre of globe"""
    S = int(Hl * 2.2 * ss); c = S / 2
    U = lambda x: c + x * Hl * ss
    img = Image.new('RGBA', (S, S), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
    glow = Image.new('L', (S, S), 0); dg = ImageDraw.Draw(glow)
    metal, metal_l = (46, 32, 20, 255), (150, 96, 46, 255)
    lw = max(2, int(0.022 * Hl * ss))
    # bail handle
    dr.arc((U(-0.30), U(-1.02), U(0.30), U(-0.46)), start=200, end=340, fill=metal_l, width=lw)
    # top cap + chimney
    dr.polygon([(U(-0.12), U(-0.62)), (U(0.12), U(-0.62)), (U(0.24), U(-0.47)), (U(-0.24), U(-0.47))], fill=metal)
    dr.rectangle((U(-0.07), U(-0.70), U(0.07), U(-0.61)), fill=metal)
    dr.line((U(-0.24), U(-0.47), U(0.24), U(-0.47)), fill=metal_l, width=lw)
    # glass globe
    gx0, gy0, gx1, gy1 = U(-0.30), U(-0.47), U(0.30), U(0.36)
    dr.ellipse((gx0, gy0, gx1, gy1), fill=(255, 199, 102, 235))
    dg.ellipse((gx0, gy0, gx1, gy1), fill=255)
    # air tubes + guard wires
    for sgn in (-1, 1):
        dr.line((U(0.38 * sgn), U(-0.50), U(0.38 * sgn), U(0.40)), fill=metal_l, width=lw)
        dr.line((U(0.24 * sgn), U(-0.40), U(0.30 * sgn), U(-0.05)), fill=metal, width=lw)
        dr.line((U(0.30 * sgn), U(-0.05), U(0.24 * sgn), U(0.30)), fill=metal, width=lw)
    dr.line((U(0), U(-0.47), U(0), U(-0.40)), fill=metal, width=lw)
    # fount / base
    dr.rounded_rectangle((U(-0.40), U(0.36), U(0.40), U(0.58)), radius=int(0.06 * Hl * ss), fill=metal)
    dr.line((U(-0.40), U(0.37), U(0.40), U(0.37)), fill=metal_l, width=lw)
    a = np.asarray(img).astype(np.float32) / 255.0
    gm = np.asarray(glow).astype(np.float32) / 255.0
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    X = (xx - c) / (Hl * ss); Y = (yy - c) / (Hl * ss)
    # globe colour: hot centre -> amber -> rust edge, plus a cool highlight streak
    rg = np.hypot(X / 0.30, (Y + 0.055) / 0.415)
    gl = mixc(hexlin('#FFF4C8'), hexlin('#FFC766'), smoothstep(0.0, 0.55, rg))
    gl = mixc(gl, hexlin('#D9782E'), smoothstep(0.55, 1.0, rg))
    streak = np.exp(-((X + 0.17) / 0.035) ** 2) * smoothstep(0.9, 0.3, np.abs(Y + 0.05) / 0.4)
    col = a[..., :3] ** 2.2 * 0.25
    col = col * (1 - gm[..., None]) + (gl * 0.9 + hexlin('#FFFFFF') * (streak * 0.25)[..., None]) * gm[..., None]
    # metal catches the flame (warm rim on the sides facing the globe)
    near = np.exp(-np.clip(rg - 1, 0, None) / 0.35) * (1 - gm)
    col += hexlin('#FFA650') * (near * 0.25 * a[..., 3])[..., None]
    # flame
    fl = np.hypot(X / 0.055, (Y - 0.02) / 0.14 * (1 + 0.6 * np.clip((0.02 - Y) / 0.14, 0, 1)))
    flame = smoothstep(1.0, 0.4, fl)
    col = col * (1 - flame[..., None]) + hexlin('#FFFDF0') * 2.0 * flame[..., None]
    al = np.maximum(a[..., 3], flame)
    em = (gl * 0.8 * gm[..., None] + hexlin('#FFFDF0') * 3.0 * flame[..., None])
    f = 1.0 / ss
    S2 = int(S * f)
    col = cv2.resize(col * al[..., None], (S2, S2), interpolation=cv2.INTER_AREA)
    em = cv2.resize(em, (S2, S2), interpolation=cv2.INTER_AREA)
    al = cv2.resize(al, (S2, S2), interpolation=cv2.INTER_AREA)
    return col, al, em, (S2 / 2, S2 / 2)

def bubble(hdr, cx, cy, Rb, sc, amp=1.0, warm=0.0):
    """air bubble: bright fresnel rim, small highlight, faint warm reflection inside"""
    H, W = hdr.shape[:2]
    x0, x1 = max(0, int(cx - Rb - 4)), min(W, int(cx + Rb + 5)); y0, y1 = max(0, int(cy - Rb - 4)), min(H, int(cy + Rb + 5))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d = np.hypot(xx + 0.5 - cx, yy + 0.5 - cy) / Rb
    disk = np.clip((1 - d) * Rb / 1.2 + 0.5, 0, 1)
    rim = np.exp(-((d - 0.96) / 0.035) ** 2) + 0.35 * smoothstep(0.6, 1.0, d) * disk
    hdr[y0:y1, x0:x1] *= (1 - 0.15 * disk)[..., None]
    hdr[y0:y1, x0:x1] += MOONC_ * (rim * 0.10 * amp)[..., None]
    hx, hy = cx - 0.42 * Rb, cy - 0.45 * Rb
    hg = np.exp(-(((xx - hx) / (0.16 * Rb)) ** 2 + ((yy - hy) / (0.10 * Rb)) ** 2))
    hdr[y0:y1, x0:x1] += MOONC_ * (hg * 0.5 * amp)[..., None]
    if warm > 0:
        lower = np.exp(-((d - 0.85) / 0.10) ** 2) * smoothstep(-0.2, 0.7, (yy - cy) / Rb)
        hdr[y0:y1, x0:x1] += hexlin('#FFC766') * (lower * 0.12 * warm)[..., None]

MOONC_ = hexlin('#CFDDF2')

# ---------------------------------------------------------------- fish
def fish_school(hdr, sc, rng, path, n=70, fogc=None, fog=0.45):
    H, W = hdr.shape[:2]
    P = np.asarray(path, np.float32)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seg)])
    for i in range(n):
        s = rng.uniform(0, cum[-1]); j = min(np.searchsorted(cum, s) - 1, len(seg) - 1); j = max(j, 0)
        t = (s - cum[j]) / max(seg[j], 1e-6)
        p = P[j] * (1 - t) + P[j + 1] * t
        tg = (P[j + 1] - P[j]) / max(seg[j], 1e-6)
        nrm = np.array([-tg[1], tg[0]])
        p = p + nrm * rng.normal(0, 26 * sc) + tg * rng.normal(0, 10 * sc)
        ang = math.atan2(tg[1], tg[0]) + rng.normal(0, 0.25)
        L = rng.uniform(13, 26) * sc + 2
        k = int(L * 1.6) + 4
        yy, xx = np.mgrid[0:k, 0:k].astype(np.float32) - k / 2
        ca, sa = math.cos(ang), math.sin(ang)
        u = (xx * ca + yy * sa) / L; v = (-xx * sa + yy * ca) / L
        body = np.clip((1 - np.hypot(u / 0.42, v / 0.12)) * L * 0.12, 0, 1)
        tail = ((u < -0.36) & (u > -0.58) & (np.abs(v) < (-(u + 0.36)) * 0.6 + 0.01)).astype(np.float32)
        m = np.clip(body + tail * 0.8, 0, 1)
        belly = np.clip(0.5 + v / 0.24, 0, 1)
        c = mixc(hexlin('#4F6B78') * 0.04, hexlin('#DDEBF2') * 0.16, belly)
        if rng.random() < 0.2: c = c + MOONC_ * 0.25 * np.exp(-((u - 0.05) / 0.2) ** 2)[..., None]
        x0, y0 = int(p[0] - k / 2), int(p[1] - k / 2)
        xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + k), min(H, y0 + k)
        if xa >= xb or ya >= yb: continue
        sub = hdr[ya:yb, xa:xb]
        mm = m[ya - y0:yb - y0, xa - x0:xb - x0, None] * (1 - fog * 0.6)
        cc = c[ya - y0:yb - y0, xa - x0:xb - x0]
        hdr[ya:yb, xa:xb] = sub * (1 - mm) + (cc * (1 - fog) + sub * fog) * mm
