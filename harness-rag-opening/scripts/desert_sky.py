"""Bake the static night sky for the desert opening: gradient, airglow, moon halo,
Milky Way (noise-modulated band, dust rift, warm core near the horizon) and ~25k faint stars.
Twinkling bright stars, the crescent moon, meteors and the constellation are animated on top in SVG.
Output: public/desert_sky.png (2000x1160, placed at x=-40, y=-40)."""
import numpy as np
from PIL import Image

W, H = 2000, 1160
OX, OY = -40, -40
rs = np.random.default_rng(42)
ys = (np.arange(H) + OY).astype(np.float32)
xs = (np.arange(W) + OX).astype(np.float32)
X, Y = np.meshgrid(xs, ys)


def grad_stops(stops):
    yv = np.array([s[0] for s in stops], np.float32)
    out = np.zeros((H, 3), np.float32)
    for c in range(3):
        out[:, c] = np.interp(ys, yv, [s[1][c] / 255 for s in stops])
    return np.broadcast_to(out[:, None, :], (H, W, 3)).copy()


img = grad_stops([
    (-40, (3, 5, 14)), (0, (4, 7, 20)), (250, (8, 13, 36)), (450, (13, 22, 56)), (580, (21, 35, 80)),
    (660, (28, 46, 94)), (720, (38, 60, 110)), (800, (34, 50, 92)), (1120, (18, 26, 52)),
])


def fbm(octaves, seed, base=(3, 5)):
    r = np.random.default_rng(seed)
    acc = np.zeros((H, W), np.float32)
    amp, tot = 1.0, 0.0
    gh, gw = base
    for _ in range(octaves):
        g = r.random((gh, gw)).astype(np.float32)
        up = np.asarray(Image.fromarray(g, mode='F').resize((W, H), Image.BICUBIC), np.float32)
        acc += up * amp
        tot += amp
        amp *= 0.55
        gh, gw = gh * 2, gw * 2
    return acc / tot


def add(rgb, w):
    img[:] += np.asarray(rgb, np.float32)[None, None, :] / 255 * w[..., None]


# airglow band + warm destination glow on the right horizon
add((26, 64, 74), 0.24 * np.exp(-((Y - 665) / 42) ** 2))
add((150, 100, 84), 0.42 * np.exp(-((X - 1720) / 520) ** 2 - ((Y - 705) / 85) ** 2))
add((120, 84, 96), 0.18 * np.exp(-((X - 1500) / 900) ** 2 - ((Y - 690) / 160) ** 2))
# moon halo (moon disc itself is vector, at 1690,175)
MX, MY = 1690, 175
rm = np.sqrt((X - MX) ** 2 + (Y - MY) ** 2)
add((150, 176, 232), 0.20 * np.exp(-(rm / 150) ** 2) + 0.085 * np.exp(-(rm / 430) ** 2))
add((200, 214, 250), 0.10 * np.exp(-(rm / 60) ** 2))

# ------------------------------------------------------------------ Milky Way
A = np.array([150.0, 760.0])
B = np.array([830.0, -80.0])
u = (B - A) / np.linalg.norm(B - A)
n = np.array([-u[1], u[0]])
S = (X - A[0]) * u[0] + (Y - A[1]) * u[1]
D = (X - A[0]) * n[0] + (Y - A[1]) * n[1]
N1 = fbm(7, 1, (4, 7))
N2 = fbm(7, 2, (6, 10))
N3 = fbm(5, 3, (3, 6))
N4 = fbm(6, 4, (5, 9))
sig_w = 300 + 50 * np.sin(S / 400)
sig = 142 + 30 * np.sin(S / 260 + 1.0) + 50 * (N3 - 0.5)
glow = np.exp(-0.5 * (D / sig_w) ** 2)
band = np.exp(-0.5 * ((D - 14 * np.sin(S / 380)) / sig) ** 2)
N5 = fbm(6, 5, (10, 18))
clouds = np.clip((N1 - 0.34) * 2.3, 0, 1) ** 1.3 + 0.45 * np.clip((N2 - 0.42) * 3, 0, 1) + 0.3 * np.clip((N5 - 0.5) * 3, 0, 1)
core = 1 + 1.05 * np.exp(-((S - 120) / 230) ** 2 - (D / 190) ** 2)
along = np.clip((S + 160) / 220, 0, 1) * np.clip((1300 - S) / 320, 0, 1)
bright = (0.36 * glow + band * (0.22 + 1.15 * clouds)) * core * along
# dust rift: wandering, broken, branching
d0 = 26 * np.sin(S / 170) + 80 * (N3 - 0.5)
lw = 15 + 34 * N4 ** 2
rag = 0.55 + 0.45 * fbm(5, 11, (14, 24))
lane = np.exp(-((D - d0) / lw) ** 2) * np.clip((N4 - 0.36) * 2.4, 0, 1) * np.clip((S + 40) / 160, 0, 1) * rag
d1 = d0 - 60 - 36 * (N2 - 0.5)
lane2 = 0.6 * np.exp(-((D - d1) / (16 + 20 * N1)) ** 2) * np.clip((N2 - 0.5) * 3, 0, 1) * np.clip((S - 200) / 200, 0, 1) * np.clip((800 - S) / 200, 0, 1) * rag
blot = np.clip((fbm(6, 9, (7, 12)) - 0.55) * 3, 0, 1) * band
bright *= (1 - 0.66 * np.clip(lane + lane2, 0, 1)) * (1 - 0.45 * blot)
# colour: cool edges -> pale centre -> warm core near the horizon
t_core = np.clip(np.exp(-((S - 100) / 220) ** 2) * (0.4 + band) , 0, 1)
col_edge = np.array([60, 74, 150], np.float32) / 255
col_mid = np.array([160, 164, 212], np.float32) / 255
col_core = np.array([222, 186, 152], np.float32) / 255
cmix = np.clip(band[..., None] * (0.4 + clouds[..., None]), 0, 1)
col = col_edge * (1 - cmix) + col_mid * cmix
col = col * (1 - t_core[..., None]) + col_core * t_core[..., None]
horizon_fade = np.clip((790 - Y) / 160, 0, 1)
img += col * (bright * 0.34 * horizon_fade)[..., None]
MW_DENS = np.clip(band * (0.3 + clouds) * (1 - 0.6 * np.clip(lane + lane2, 0, 1)), 0, 1)

# ------------------------------------------------------------------ star dust
stars = np.zeros((H, W, 3), np.float32)


def splat(px, py, b, rgb):
    x0 = np.floor(px).astype(int)
    y0 = np.floor(py).astype(int)
    fx = px - x0
    fy = py - y0
    for dx, dy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        xi = x0 + dx - OX
        yi = y0 + dy - OY
        ok = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
        for c in range(3):
            np.add.at(stars[:, :, c], (yi[ok], xi[ok]), (b * w * rgb[:, c])[ok])


def temps(k):
    t = rs.random(k)
    c = np.where(t[:, None] < 0.22, [[0.78, 0.85, 1.0]], np.where(t[:, None] < 0.85, [[1.0, 0.98, 0.95]], [[1.0, 0.86, 0.7]]))
    return c.astype(np.float32)


k = 9000
px = rs.uniform(OX, OX + W, k)
py = rs.uniform(OY, OY + H, k)
splat(px, py, (0.05 + 0.6 * rs.random(k) ** 7).astype(np.float32), temps(k))
k = 80000
ss = rs.uniform(-120, 1250, k)
dd = rs.normal(0, 1, k) * (120 + 70 * rs.random(k))
px = A[0] + u[0] * ss + n[0] * dd
py = A[1] + u[1] * ss + n[1] * dd
xi = np.clip((px - OX).astype(int), 0, W - 1)
yi = np.clip((py - OY).astype(int), 0, H - 1)
keep = rs.random(k) < (0.12 + 0.88 * MW_DENS[yi, xi])
px, py = px[keep], py[keep]
k = len(px)
splat(px, py, (0.035 + 0.4 * rs.random(k) ** 6).astype(np.float32), temps(k))
# tiny blur (bloom) for the star layer
kern = np.array([0.06, 0.24, 0.4, 0.24, 0.06], np.float32)
for ax in (0, 1):
    stars = sum(np.roll(stars, i - 2, axis=ax) * kern[i] for i in range(5))
ext = np.clip((760 - Y) / 220, 0, 1) ** 1.3 * (1 - 0.75 * np.exp(-(rm / 210) ** 2))
img += stars * 2.3 * ext[..., None]

img = np.clip(img, 0, 1)
img = img + (rs.random(img.shape).astype(np.float32) - 0.5) / 255
out = (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
Image.fromarray(out, 'RGB').save('public/desert_sky.png', optimize=True)
Image.fromarray(out, 'RGB').resize((1000, 580)).save('out/desert_sky_preview.jpg', quality=90)
print('ok', out.shape)
