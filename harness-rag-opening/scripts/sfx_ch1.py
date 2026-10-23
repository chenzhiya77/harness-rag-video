"""Chapter 1 (入库流程) scratch sound design for the animatic, frame-locked to out/events_ch1.json
(run `npm run sfx:ch1`). Continues the night-desert palette of the opening: a slow D-minor pad that lifts to
D major for the finale, music-box chimes for every extracted entity (tokens that will later merge share a pitch),
gold bell dings when entities merge, soft whooshes on camera moves, typing ticks while the wiki page is written.
The land answers too: the beacon fire relayed from step to step, wind in the gusts, camel bells while the caravan
passes, the 玉门关 chime, the ripple swell across the sand, motes rising into the sky constellation, the ridge and
the 莫高窟 cliff rising out of the dunes, window glints in the cave. Output: public/sfx_ch1.wav."""
import json, wave
import numpy as np

ev = json.load(open('out/events_ch1.json'))
B = ev['B']
SR = 48000
DUR = float(B['dur'])
N = int(DUR * SR)
L = np.zeros(N)
R = np.zeros(N)
rs = np.random.default_rng(11)


# --------------------------------------------------------------------- helpers (same family as sfx.py)
def tt(dur):
    return np.arange(int(dur * SR)) / SR


def add(sig, t, gain=1.0, pan=0.0):
    add_dyn(sig, t, gain, np.full(len(sig), float(pan)))


def add_dyn(sig, t, gain, pans):
    i = int(round(t * SR))
    if i >= N or len(sig) == 0:
        return
    if i < 0:
        sig, pans, i = sig[-i:], pans[-i:], 0
    n = min(len(sig), N - i)
    p = np.clip(pans[:n], -1, 1)
    L[i:i + n] += sig[:n] * gain * np.cos((p + 1) * np.pi / 4) * 1.4142
    R[i:i + n] += sig[:n] * gain * np.sin((p + 1) * np.pi / 4) * 1.4142


def env(dur, a=0.002, d=0.1, hold=0.0):
    t = tt(dur)
    e = np.minimum(1, t / max(a, 1e-5))
    return e * np.where(t < a + hold, 1.0, np.exp(-(t - a - hold) / d))


def sweep(f0, f1, dur):
    t = tt(dur)
    return f0 * (f1 / f0) ** (t / dur)


def fm(freqs):
    return np.sin(2 * np.pi * np.cumsum(freqs) / SR)


def band(x, lo, hi, soft=0.25):
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    m = 1 / (1 + np.exp(-(np.log(f + 1) - np.log(lo)) / soft)) * 1 / (1 + np.exp((np.log(f + 1) - np.log(hi)) / soft))
    return np.fft.irfft(X * m, n)


def moving_band(x, lo_fn, hi_fn, hop=512, win=2048):
    n = len(x)
    out = np.zeros(n + win)
    w = np.hanning(win)
    f = np.fft.rfftfreq(win, 1 / SR)
    for s in range(0, n, hop):
        seg = np.zeros(win)
        chunk = x[s:s + win]
        seg[:len(chunk)] = chunk
        u = s / max(1, n)
        lo, hi = lo_fn(u), hi_fn(u)
        m = 1 / (1 + np.exp(-(np.log(f + 1) - np.log(lo)) / 0.2)) * 1 / (1 + np.exp((np.log(f + 1) - np.log(hi)) / 0.2))
        out[s:s + win] += np.fft.irfft(np.fft.rfft(seg * w) * m, win) * w
    return out[:n] / 1.5


def noise(dur):
    return rs.standard_normal(int(dur * SR))


def note(n):
    return 440 * 2 ** ((n - 69) / 12)


def bell(f, dur=1.0, d=0.45, bright=1.0):
    t = tt(dur)
    s = np.sin(2 * np.pi * f * t) + 0.32 * bright * np.sin(2 * np.pi * f * 2.0 * t) * np.exp(-t / (d * 0.5)) + 0.12 * bright * np.sin(2 * np.pi * f * 4.2 * t) * np.exp(-t / (d * 0.25))
    return s * env(dur, 0.001, d)


def musicbox(n, dur=1.4, d=0.55):
    f = note(n)
    t = tt(dur)
    s = np.sin(2 * np.pi * f * t) + 0.45 * np.sin(2 * np.pi * f * 3.01 * t) * np.exp(-t / 0.12) + 0.2 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t / 0.05)
    return s * env(dur, 0.0015, d)


def whoosh(dur, lo=(250, 900), hi=(1100, 5200), peak=0.5, sharp=3.2):
    y = moving_band(noise(dur), lambda u: lo[0] + (lo[1] - lo[0]) * u, lambda u: hi[0] + (hi[1] - hi[0]) * u)
    u = tt(dur) / dur
    shape = np.where(u < peak, np.sin(np.pi / 2 * u / peak) ** 2, np.exp(-(u - peak) / (1 - peak) * sharp))
    return y * shape


def thud(f0=140, f1=48, dur=0.6, d=0.22):
    t = tt(dur)
    s = fm(sweep(f0, f1, dur)) * env(dur, 0.003, d)
    return s + 0.35 * band(noise(dur), 60, 400) * np.exp(-t / 0.05)


def tok(f=190, dur=0.3):
    t = tt(dur)
    s = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.05) + 0.5 * np.sin(2 * np.pi * f * 2.7 * t) * np.exp(-t / 0.02)
    return s + 0.3 * band(noise(dur), 800, 5000) * np.exp(-t / 0.006)


GB = band(noise(0.6), 1800, 9000)
GRAINS = [GB[i * 700:(i + 1) * 700] * np.exp(-np.arange(700) / SR / 0.0035) for i in range(30)]


def crackle(dur=0.45, n=26, power=1.6):
    out = np.zeros(int(dur * SR) + 800)
    for _ in range(n):
        i = int(rs.random() ** power * (len(out) - 800))
        out[i:i + 700] += GRAINS[int(rs.random() * len(GRAINS))] * (0.4 + 0.6 * rs.random())
    return out


def tick(f=2200, dur=0.02):
    t = tt(dur)
    return (np.sin(2 * np.pi * f * t) * 0.6 + band(noise(dur), 2000, 8000) * 0.5) * np.exp(-t / 0.0035)


def pan_ramp(n, p0, p1):
    return np.linspace(p0, p1, n)


# --------------------------------------------------------------------- music bed: slow pad, D minor → D major
CHORDS = [  # (start, end, midi notes) — lowest note is the soft bass
    (0.0, 13.0, [38, 50, 57, 65, 69, 76]),  # Dm(add9)      解析
    (13.0, 21.0, [34, 46, 53, 62, 69, 74]),  # Bbmaj7        切片
    (21.0, 31.0, [41, 53, 60, 64, 67, 69]),  # Fmaj9         抽取
    (31.0, 38.2, [36, 48, 55, 62, 64, 67]),  # C(add9)       归一
    (38.2, 41.0, [43, 55, 58, 62, 69]),  # Gm(add9)      background merges
    (41.0, 46.0, [38, 50, 57, 62, 65, 69]),  # Dm
    (46.0, 53.5, [34, 46, 53, 57, 62, 72]),  # Bbmaj9        Wiki
    (53.5, 57.6, [36, 48, 57, 60, 64, 69]),  # Am/C
    (57.6, 59.6, [33, 45, 52, 57, 62, 64]),  # Asus4         motes rise
    (59.6, 60.9, [33, 45, 52, 57, 61, 64]),  # A             ridge + cliff rise
    (60.9, 66.0, [38, 50, 57, 62, 66, 69, 76]),  # D(add9)       收尾
]
pad = np.zeros(N)
for ci, (a, b, notes) in enumerate(CHORDS):
    xa = 1.4 if ci == 0 else 0.7
    t0 = max(0.0, a - (0 if ci == 0 else 0.7))
    t1 = min(DUR, b + 0.9)
    d = t1 - t0
    t = tt(d)
    e = np.clip(t / xa, 0, 1) ** 1.5 * np.clip((d - t) / 1.6, 0, 1) ** 1.2
    if ci == len(CHORDS) - 1:
        e *= 1 + 0.6 * np.clip((t - (B['titleA'] - t0)) / 0.8, 0, 1)  # bloom with the title
    s = np.zeros(len(t))
    for j, n in enumerate(notes):
        f = note(n)
        if j == 0:
            s += 1.1 * np.sin(2 * np.pi * f * t)
            continue
        ph = rs.random() * 6.28
        lfo = 1 + 0.18 * np.sin(2 * np.pi * (0.13 + 0.05 * j) * t + ph)
        for det, g in ((-0.0016, 0.5), (0.0, 1.0), (0.0019, 0.5)):
            ff = f * (1 + det)
            s += g * lfo * (np.sin(2 * np.pi * ff * t + ph) + 0.22 * np.sin(2 * np.pi * 2 * ff * t) + 0.06 * np.sin(2 * np.pi * 3 * ff * t)) / 2
    i0 = int(t0 * SR)
    pad[i0:i0 + len(s)] += (s * e)[:N - i0]
pad = band(pad, 40, 2600)
add_dyn(pad, 0, 0.022, np.zeros(N))
air = band(noise(DUR), 2500, 9000) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.07 * tt(DUR)))
add(air * np.clip(tt(DUR) / 2, 0, 1), 0, 0.0035, 0.2)

# --------------------------------------------------------------------- HUD rail: a tiny bell whenever a step lights
for s in ev['steps']:
    add(bell(note(93), 0.8, 0.2, 0.6), s['t'], 0.03, s['pan'])
    add(bell(note(81), 0.8, 0.3, 0.4), s['t'] + 0.012, 0.02, s['pan'])

# --------------------------------------------------------------------- S0 · into the 文档 card
d = B['zoomB'] - B['zoomA'] + 0.25
add(whoosh(d, lo=(160, 700), hi=(700, 6000), peak=0.85, sharp=6), B['zoomA'], 0.16, 0.0)
add(thud(110, 55, 1.2, 0.5), B['zoomB'] - 0.05, 0.10, 0.0)
add(bell(note(74), 1.6, 0.7, 0.5), B['zoomB'], 0.03, 0.0)

# --------------------------------------------------------------------- S1 · 解析: fan, scan, structure
for f in ev['fan']:
    t = tt(0.24)
    paper = band(noise(0.24), 1200, 7000) * np.minimum(1, t / 0.012) * np.exp(-t / 0.075) * (1 + 0.6 * np.sin(2 * np.pi * 38 * t))
    add(paper, f['t'], 0.05, f['pan'] * 0.8)
d = B['focusB'] - B['focusA'] + 0.4
add(whoosh(d, lo=(150, 300), hi=(600, 1800), peak=0.55), B['focusA'], 0.05, -0.2)
sa, sb = B['scanA'], B['scanB']
d = sb - sa + 0.5
t = tt(d)
hum = (np.sin(2 * np.pi * 110 * t) + 0.5 * np.sin(2 * np.pi * 220.7 * t) + 0.2 * np.sin(2 * np.pi * 330 * t)) * (1 + 0.3 * np.sin(2 * np.pi * 6 * t))
envs = np.clip(t / 0.25, 0, 1) * np.clip((d - t) / 0.45, 0, 1)
swp = moving_band(noise(d), lambda u: 700 + 2600 * u, lambda u: 1500 + 6500 * u)
add((0.45 * hum + 1.3 * swp) * envs, sa - 0.1, 0.045, -0.3)
PITCH = {'H1': 81, 'H2': 79, 'P': 74, 'T': 76, 'I': 72}
for b in ev['blocks']:
    add(musicbox(PITCH[b['kind']], 0.9, 0.3), b['t'], 0.045, b['pan'])
    add(tick(2600), b['t'], 0.05, b['pan'])
for i, t0 in enumerate(ev['explode']):
    dd = 0.28
    s = fm(sweep(260 + 30 * i, 700 + 70 * i, dd)) * env(dd, 0.006, 0.08) + 0.4 * band(noise(dd), 2000, 8000) * env(dd, 0.01, 0.05)
    add(s, t0 + 0.12, 0.035, -0.45 + 0.08 * i)

# --------------------------------------------------------------------- S2 · 切片: blades, scatter, row
for j, t0 in enumerate(ev['blades']):
    dd = 0.55
    t = tt(dd)
    n_ = band(noise(dd), 3500, 12000) * np.minimum(1, t / 0.004) * np.exp(-t / 0.07)
    m_ = (np.sin(2 * np.pi * 2310 * t) + 0.6 * np.sin(2 * np.pi * 3170 * t) + 0.4 * np.sin(2 * np.pi * 4420 * t)) * np.exp(-t / 0.2) * np.minimum(1, t / 0.002)
    add_dyn(n_ + 0.22 * m_, t0 + 0.02, 0.06, np.clip(np.linspace(-0.1, 1.6, len(t)), -0.1, 0.75))
add(thud(150, 90, 0.4, 0.12), B['sepA'] + 0.1, 0.05, 0.1)
for b in ev['bursts']:
    add(crackle(0.5, 30), b['t'] + 0.05, 0.06, b['pan'])
    add(whoosh(0.6, lo=(500, 1200), hi=(3000, 9000), peak=0.25), b['t'], 0.03, b['pan'])
for g in ev['gdocs']:  # the half-buried corpus: each page splits (crackle + dust puff), its husk sinks back
    gg = min(1.0, max(0.25, g['k'] / 1.2)) * (0.45 if abs(g['pan']) >= 0.999 else 1.0)
    p = g['pan'] * 0.85
    add(crackle(0.3, 9), g['t'], 0.03 * gg, p)
    t = tt(0.5)
    add(band(noise(0.5), 300, 2600) * np.minimum(1, t / 0.03) * np.exp(-t / 0.14), g['t'] + 0.02, 0.022 * gg, p)
    t = tt(0.7)
    add(band(noise(0.7), 180, 1100) * np.sin(np.pi * np.clip(t / 0.7, 0, 1)) ** 2, g['t'] + 1.15, 0.012 * gg, p)
P = np.array(ev['particles'])
grid = np.arange(0, DUR, 1 / 100)
dens = np.array([np.sum((P[:, 0] <= g) & (g < P[:, 0] + P[:, 1])) for g in grid], dtype=float)
dens /= max(1.0, dens.max())
shim = band(noise(DUR), 5500, 14000) * np.interp(tt(DUR), grid, dens)
add(shim, 0, 0.012, 0.15)
PENT_HI = [86, 89, 91, 93, 96, 98]
for p in sorted(ev['particles'])[::5]:
    add(bell(note(PENT_HI[int(rs.random() * len(PENT_HI))]), 0.5, 0.12, 0.3), p[0] + p[1] * (0.85 + 0.1 * rs.random()), 0.006 + 0.006 * rs.random(), rs.uniform(-0.5, 0.8))
for r in ev['rowLand']:
    add(tok(170 if r['hero'] else 205, 0.3), r['t'], 0.06 if r['hero'] else 0.045, r['pan'])

# --------------------------------------------------------------------- camera moves: soft whooshes
for m in ev['moves']:
    d = m['b'] - m['a'] + 0.5
    g = min(0.13, 0.012 * np.sqrt(m['mag']))
    sig = whoosh(d, lo=(180, 500), hi=(900, 3800), peak=0.5)
    p0 = 0.35 * m['dir']
    add_dyn(sig, m['a'], g, pan_ramp(len(sig), p0, -p0))

# --------------------------------------------------------------------- the lantern (大模型): warm hum + flame, follows the lamp
LP = np.array(ev['lampPath'])
la, lb = LP[0, 0], LP[-1, 0]
d = lb - la
t = tt(d)
tl = la + t
lo_ = np.interp(tl, LP[:, 0], LP[:, 2])
lpn = np.interp(tl, LP[:, 0], LP[:, 1])
pts = rs.random(int(d * 14) + 2)
flick = 0.7 + 0.3 * np.interp(t, np.linspace(0, d, len(pts)), pts)
drone = np.sin(2 * np.pi * 98 * t) + 0.7 * np.sin(2 * np.pi * 98.6 * t) + 0.5 * np.sin(2 * np.pi * 147 * t) + 0.18 * np.sin(2 * np.pi * 294.4 * t)
flame = band(noise(d), 280, 1500)
crk = np.zeros(len(t) + 800)
for _ in range(int(d * 3.5)):
    i = int(rs.random() * len(t))
    crk[i:i + 700] += GRAINS[int(rs.random() * len(GRAINS))] * rs.random()
quiet = np.where(tl > B['ringA'], 0.55, 1.0)
lamp_sig = (0.28 * drone + 0.55 * flame * flick + 0.35 * crk[:len(t)]) * lo_ * flick * quiet
add_dyn(lamp_sig, la, 0.036, lpn)

# --------------------------------------------------------------------- S3 · 抽取: one music-box note per extracted entity
ENT_NOTE = {0: 74, 1: 69, 2: 77, 3: 79, 4: 72, 5: 81, 6: 84, 7: 65, 8: 67, 9: 86}
for k in ev['tokens']:
    n = ENT_NOTE.get(k['ent'], 74)
    add(musicbox(n, 1.6, 0.6), k['t'], 0.06, k['pan'] * 0.85)
    add(tick(3200), k['t'] - 0.01, 0.02, k['pan'] * 0.85)

# --------------------------------------------------------------------- S4 · 归一: same / alias / impostor / background merges
add(bell(note(74), 1.6, 0.6, 0.4), B['hiA'], 0.03, -0.1)
add(bell(note(81), 1.6, 0.6, 0.4), B['hiA'] + 0.08, 0.02, -0.1)
d = B['sameB'] - B['sameA']
t = tt(d)
riser = band(noise(d), 1500, 7000) * (t / d) ** 2.2 + 0.3 * fm(sweep(520, 1040, d)) * (t / d) ** 1.5
add(riser, B['sameA'], 0.03, -0.15)
for E in ev['entities']:
    p = E['pan'] * 0.8
    if E['mode'] == 'hero':
        add(thud(180, 90, 0.5, 0.1), E['gold'] - 0.02, 0.06, p)
        for n, g in ((74, 0.05), (81, 0.035), (86, 0.03)):
            add(bell(note(n), 2.4, 1.0, 1.3), E['gold'], g, p)
        add(band(noise(1.8), 5000, 12000) * env(1.8, 0.02, 0.5), E['gold'], 0.02, p)
        d = B['aliasB'] - B['aliasA']
        t = tt(d)
        add(band(noise(d), 1800, 8000) * (t / d) ** 2.5, B['aliasA'], 0.025, p)
        add(thud(200, 110, 0.4, 0.08), E['alias'] - 0.02, 0.045, p)
        for n, g in ((86, 0.04), (81, 0.03), (88, 0.025)):
            add(bell(note(n), 2.0, 0.9, 1.2), E['alias'] + 0.03, g, p)
    else:
        n = ENT_NOTE.get(E['ei'], 74)
        add(tok(240, 0.25), E['gold'] - 0.02, 0.03, p)
        add(bell(note(n), 1.6, 0.7, 1.0), E['gold'], 0.035, p)
        add(bell(note(n + 7), 1.6, 0.6, 0.8), E['gold'] + 0.01, 0.02, p)

# --------------------------------------------------------------------- S5 · Wiki: ring, lamp → page, typing, chips, provenance
d = B['ringB'] - B['ringA'] + 0.6
sig = whoosh(d, lo=(220, 600), hi=(1200, 4200), peak=0.45)
add_dyn(sig, B['ringA'], 0.05, 0.5 * np.sin(np.linspace(0, 2 * np.pi, len(sig))))
for g, r in enumerate(ev['ring']):
    add(tok([180, 200, 225, 240, 270, 300][g % 6], 0.3), r['b'], 0.04, -0.55 + 0.12 * g)
d = B['lamp2B'] - B['lamp2A'] + 0.5
add_dyn(whoosh(d, lo=(250, 600), hi=(1500, 5000), peak=0.5), B['lamp2A'], 0.045, pan_ramp(int(d * SR), -0.3, 0.3))
t = tt(0.7)
add(band(noise(0.7), 300, 2200) * np.sin(np.pi * np.clip(t / 0.7, 0, 1)) ** 2, B['lamp2B'] - 0.1, 0.03, 0.3)
ci = 0
for r in ev['runs']:
    if r['n'] > 0:
        if r['src'] is not None:
            sw = whoosh(0.6, lo=(500, 1200), hi=(2500, 7000), peak=0.6)
            add_dyn(sw, r['a'] - 0.12, 0.022, pan_ramp(len(sw), -0.45, 0.4))
        for c in range(r['n']):
            tc = r['a'] + (c + 0.5) / r['n'] * (r['b'] - r['a'])
            add(tick(1800 + 900 * rs.random(), 0.018), tc, 0.02 * (0.6 + 0.7 * rs.random()), 0.22 + 0.4 * ((ci % 26) / 26))
            ci += 1
    if r['fn'] is not None:
        add(musicbox(86 + (2 if r['fn'] % 2 else 0), 0.9, 0.3), r['b'] + 0.02, 0.03, 0.5)
CHIP_N = [74, 77, 79, 81, 84, 86, 89]
for i, tc in enumerate(ev['chips']):
    dd = 0.18
    s = fm(note(CHIP_N[i % 7]) * (1 + 0.15 * np.clip(tt(dd) / 0.03, 0, 1))) * env(dd, 0.002, 0.06)
    add(s, tc + 0.05, 0.04, 0.2 + 0.12 * (i % 4))
for j, f in enumerate([300, 340, 380, 450]):
    add(tok(f, 0.2), B['srcA'] + 0.05 + 0.06 * j, 0.03, 0.3 + 0.08 * j)
d = 0.9
sw = whoosh(d, lo=(400, 900), hi=(2000, 6500), peak=0.7)
add_dyn(sw + 0.25 * fm(sweep(500, 1000, d)) * np.sin(np.pi * np.clip(tt(d) / d, 0, 1)), B['provA'], 0.035, pan_ramp(len(sw), 0.45, -0.6))
add(bell(note(86), 1.8, 0.8, 1.0), B['provA'] + 0.62, 0.04, -0.55)
add(bell(note(93), 1.8, 0.7, 0.8), B['provA'] + 0.66, 0.025, -0.55)

# --------------------------------------------------------------------- S6 · 收尾: constellation, cave, title
MO = sorted(ev['motes'], key=lambda m: m['b'])
D_HI = [86, 88, 90, 93, 95, 98]
for i, m in enumerate(MO):  # a grain lifts off the sand … and lands as a star of the constellation
    add(tick(2400 + 900 * rs.random(), 0.02), m['a'], 0.007, m['pan'] * 0.35)
    add(bell(note(D_HI[(i * 2) % 6]), 1.1, 0.32, 0.5), m['b'], 0.008 + 0.005 * rs.random(), m['pan'] * 0.85)
ma, mb = min(m['a'] for m in MO), max(m['b'] for m in MO)
d = mb - ma + 0.6
t = tt(d)
lift = moving_band(noise(d), lambda u: 1800 + 2500 * u, lambda u: 5000 + 7000 * u) * np.sin(np.pi * np.clip(t / d, 0, 1)) ** 1.5
add_dyn(lift, ma, 0.012, 0.4 * np.sin(np.linspace(0, 3 * np.pi, len(lift))))
lk = mb + 0.15  # the constellation's links draw in
d = 0.9
add(fm(sweep(1175, 2349, d)) * np.sin(np.pi * np.clip(tt(d) / d, 0, 1)) ** 2, lk, 0.006, 0.0)
add(bell(note(93), 1.8, 0.7, 0.6), lk + 0.6, 0.014, 0.25)
add(bell(note(98), 1.8, 0.6, 0.5), lk + 0.64, 0.009, -0.25)
d = B['caveB'] - B['caveA'] + 1.6
t = tt(d)
cave = (np.sin(2 * np.pi * note(38) * t) + 0.5 * np.sin(2 * np.pi * note(45) * t)) * np.clip(t / 0.8, 0, 1) * np.clip((d - t) / 0.6, 0, 1)
add(cave, B['caveA'], 0.05, 0.0)
D_PENT = [74, 76, 78, 81, 83, 86, 88, 90, 93, 95]
for f, fl in enumerate(ev['flyers']):
    n = D_PENT[(f * 3) % len(D_PENT)]
    add(musicbox(n, 1.0, 0.35), fl['t'], 0.016, fl['pan'])
ta = B['titleA']
add(thud(92, 62, 1.6, 0.7), ta, 0.09, 0.0)
for j, (n, g) in enumerate(((62, 0.04), (69, 0.035), (74, 0.035), (78, 0.03), (81, 0.025))):
    add(bell(note(n), 2.6, 1.3, 0.8), ta + 0.03 * j, g, -0.3 + 0.15 * j)

# --------------------------------------------------------------------- the land: wind, relayed beacon fire, camel bells, 玉门关, ripple, ridge, cliff
GP = np.array(ev['gustPath'])
TS = tt(DUR)
gst = np.interp(TS, GP[:, 0], GP[:, 1])
gpan = np.zeros(N)  # each gust blows across from the right to the left (downwind = left)
on, ga = False, 0.0
for tg, vg in GP:
    if vg > 0.03 and not on:
        on, ga = True, tg
    elif on and vg <= 0.03:
        on = False
        i0, i1 = int(ga * SR), min(N, int(tg * SR))
        gpan[i0:i1] = np.linspace(0.55, -0.55, i1 - i0)
wind = band(noise(DUR), 140, 1100) * (0.08 + gst) + 0.5 * band(noise(DUR), 1700, 4200, soft=0.12) * gst ** 2
add_dyn(wind, 0, 0.03, gpan)

def camel_bell(f, dur=1.5):
    t = tt(dur)
    s = np.zeros(len(t))
    for r_, a_, d_ in ((1.0, 1.0, 0.5), (2.43, 0.42, 0.22), (3.88, 0.22, 0.12), (5.6, 0.1, 0.07)):
        s += a_ * np.sin(2 * np.pi * f * r_ * t + rs.random() * 6.28) * np.exp(-t / d_)
    s *= np.minimum(1, t / 0.0015) * (1 + 0.05 * np.sin(2 * np.pi * 5.2 * t))
    return s + 0.25 * band(noise(dur), 1500, 6000) * np.exp(-t / 0.004)

CAMEL_N = [57, 64, 69, 62]
for wi, (a, b, c, d) in enumerate(ev['caravan']):
    fin = wi == len(ev['caravan']) - 1
    tc = a + 0.15 * rs.random()
    k = 0
    while tc < min(d, DUR):
        o = min(1.0, max(0.0, (tc - a) / (b - a))) * (1 - min(1.0, max(0.0, (tc - c) / (d - c))))
        pn = (-0.3 + 0.3 * (tc - a) / (d - a)) if fin else 0.5
        n = CAMEL_N[(k + int(rs.random() * 2)) % len(CAMEL_N)]
        add(camel_bell(note(n) * (1 + 0.004 * rs.standard_normal())), tc, (0.024 if fin else 0.016) * o * (0.6 + 0.4 * rs.random()), pn)
        tc += 0.5 + 0.55 * rs.random()
        k += 1

for r in ev['relays']:  # the fire is carried to the next beacon … and it catches
    d = r['b'] - r['a'] + 0.3
    sw = whoosh(d, lo=(300, 900), hi=(1500, 6000), peak=0.75, sharp=6)
    fl = band(noise(d), 250, 1400) * np.sin(np.pi * np.clip(tt(d) / d, 0, 1))
    sig = sw + 0.5 * fl + 0.5 * crackle(d, int(d * 34))[:len(sw)]
    add_dyn(sig, r['a'], 0.03, pan_ramp(len(sig), r['p0'], r['p1']))
    add(thud(96, 46, 1.0, 0.32), r['b'], 0.05, r['p1'])
    add(crackle(1.0, 44, 2.4), r['b'], 0.05, r['p1'])
    t = tt(1.6)
    add(band(noise(1.6), 200, 1800) * np.minimum(1, t / 0.04) * np.exp(-t / 0.45), r['b'], 0.03, r['p1'])

for y in ev['yumen']:  # 玉门关 answers
    add(bell(note(81), 2.4, 1.0, 0.7), y['t'], 0.022, y['pan'])
    add(bell(note(88), 2.4, 0.9, 0.6), y['t'] + 0.05, 0.016, y['pan'])
    add(bell(note(69), 2.4, 1.2, 0.4), y['t'] + 0.02, 0.014, y['pan'])

tr = ev['ripple']  # the ring of sand ripples spreading from the first merge
d = 2.6
t = tt(d)
swell = (np.sin(2 * np.pi * 55 * t) + 0.45 * np.sin(2 * np.pi * 110.4 * t)) * np.minimum(1, t / 0.25) * np.exp(-t / 0.9)
ring_hiss = moving_band(noise(d), lambda u: 300 + 900 * u, lambda u: 1200 + 3500 * u) * np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2
add(swell, tr, 0.05, 0.0)
add_dyn(ring_hiss, tr + 0.1, 0.014, 0.6 * np.sin(np.linspace(0, 2 * np.pi, len(ring_hiss))))
add(bell(note(50), 3.0, 1.4, 0.3), tr + 0.04, 0.025, 0.0)

d = 1.4  # the front ridge + caravan rise in from below; the near dunes roll in
add_dyn(whoosh(d, lo=(110, 380), hi=(700, 2600), peak=0.45, sharp=3.5), ev['ridge'] - 0.1, 0.06, pan_ramp(int(d * SR), -0.35, 0.2))
add(band(noise(1.0), 400, 3200) * env(1.0, 0.06, 0.3), ev['ridge'] + 0.35, 0.018, -0.2)

tc = ev['cliff']  # the 莫高窟 cliff rises out of the sand, sand pouring off its ledges
d = 2.4
t = tt(d)
rum = band(noise(d), 28, 170) * 2.2 + 0.6 * np.sin(2 * np.pi * 41 * t) + 0.3 * np.sin(2 * np.pi * 61.7 * t)
add(rum * np.minimum(1, t / 0.18) * np.exp(-t / 0.75), tc, 0.11, 0.0)
d = 2.8
t = tt(d)
pour = band(noise(d), 1400, 7500) * (0.75 + 0.25 * np.sin(2 * np.pi * 11 * t)) * np.minimum(1, t / 0.3) * np.clip((d - t) / 1.6, 0, 1)
add_dyn(pour + 0.6 * crackle(d, 140, 1.3)[:len(pour)], tc + 0.15, 0.018, 0.5 * np.sin(np.linspace(0.3, 2.2, len(pour))))

# --------------------------------------------------------------------- 最后一跳: ⑥'s fire drops onto the cliff-top campfire
# Own random stream and its own bus (Lc / Rc), so every other sound — and the master gain — stays exactly as before.
L0, R0, rs0 = L, R, rs
L, R, rs = np.zeros(N), np.zeros(N), np.random.default_rng(64)
r = ev['lastRelay']
d = r['b'] - r['a'] + 0.3
sw = whoosh(d, lo=(300, 900), hi=(1500, 6000), peak=0.75, sharp=6)
fl = band(noise(d), 250, 1400) * np.sin(np.pi * np.clip(tt(d) / d, 0, 1))
add_dyn(sw + 0.5 * fl + 0.5 * crackle(d, int(d * 34))[:len(sw)], r['a'], 0.03, pan_ramp(len(sw), r['p0'], r['p1']))
add(thud(130, 62, 0.6, 0.16), r['b'], 0.028, r['p1'])  # a small fire: a soft catch, not a beacon's boom
t = tt(0.9)
add(band(noise(0.9), 300, 2400) * np.minimum(1, t / 0.03) * np.exp(-t / 0.25), r['b'], 0.03, r['p1'])
dc = DUR - r['b']  # then it keeps crackling to the end (chapter 2 opens on the same fire)
add(crackle(dc, int(dc * 30), 1.0)[:int(dc * SR)] * np.minimum(1, tt(dc) / 0.15), r['b'] + 0.05, 0.045, r['p1'])
Lc, Rc = L, R
L, R, rs = L0, R0, rs0

ir_d = 1.6
irt = tt(ir_d)
ir = rs.standard_normal(len(irt)) * np.exp(-irt / 0.45)
ir = band(ir, 200, 6000)
ir /= np.sqrt(np.sum(ir ** 2))


def conv(x):
    n = len(x) + len(ir)
    nf = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, nf) * np.fft.rfft(ir, nf), nf)[:len(x)]


mix = np.stack([L + 0.28 * conv(L), R + 0.28 * conv(R)], 1)
ts = np.arange(N) / SR
fade = (np.clip(ts / 0.25, 0, 1) * np.clip((DUR - ts) / 0.9, 0, 1))[:, None]
mix *= fade
rms = np.sqrt(np.mean(mix ** 2))  # level set without the last relay, so the rest of the track is unchanged
mix = mix + np.stack([Lc + 0.28 * conv(Lc), Rc + 0.28 * conv(Rc)], 1) * fade
TARGET = float(__import__('os').environ.get('RMS', '0.08'))
mix = mix * (TARGET / rms)
mix = np.tanh(mix / 0.95) * 0.95
pcm = (np.clip(mix, -1, 1) * 32767).astype('<i2')
with wave.open('public/sfx_ch1.wav', 'wb') as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print('sfx_ch1 ok', DUR, 's  rms in', round(float(rms), 4), 'peak out', round(float(np.max(np.abs(mix))), 3))
