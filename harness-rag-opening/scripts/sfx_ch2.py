"""Chapter 2 (检索流程) scratch sound for the whole-chapter animatic (第 29 轮), frame-locked to out/events_ch2.json
(run `npm run sfx:ch2`). Continues the night-desert palette of the opening and chapter 1: the campfire chapter 1 ends on, a quiet pad
that goes from D minor (the question) through the three worlds to D major (the answer), the opening's music-box melody for the question
and the same melody in D major for the answer, and a sound for each beat of the camera and the story (ch2_design §4).
Under water (49.85 s on) everything is muffled until the bead breaks the surface (59.2 s); 19.9–20.0 s is silent before the hit.
Output: public/sfx_ch2.wav (48 kHz, stereo)."""
import json, wave
import numpy as np

ev = json.load(open('out/events_ch2.json', encoding='utf-8'))
C, S, P, H, RT = ev['camp'], ev['sky'], ev['pond'], ev['hall'], ev['ret']
K, K1, K8, KR = S['keys'], P['keys'], P['keys8'], RT['keys']
SR = 48000
DUR = float(ev['dur'])
N = int(DUR * SR)
L = np.zeros(N)
R = np.zeros(N)
rs = np.random.default_rng(29)


# --------------------------------------------------------------------- helpers (the family of sfx.py / sfx_ch1.py)
def tt(dur):
    return np.arange(int(dur * SR)) / SR


def add(sig, t, gain=1.0, pan=0.0):
    add_dyn(sig, t, gain, np.full(len(sig), float(pan)))


def add_dyn(sig, t, gain, pans):
    if np.isscalar(pans):
        pans = np.full(len(sig), float(pans))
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
    return f0 * (f1 / f0) ** (t / max(dur, 1e-6))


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


def curve(series, t):
    """a [[t, v], ...] series at times t (held at the ends)"""
    a = np.asarray(series, float)
    return np.interp(t, a[:, 0], a[:, 1])


def sstep(a, b, x):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def swell_in(dur, hi=(1200, 9000), power=3.0):
    """a reverse-cymbal swell: noise opening up and growing to the end (into the white)"""
    u = tt(dur) / dur
    y = moving_band(noise(dur), lambda v: 300 + 900 * v, lambda v: hi[0] + (hi[1] - hi[0]) * v)
    return y * u ** power


def bubble(f0=None, dur=0.06):
    f0 = f0 or rs.uniform(500, 1400)
    t = tt(dur)
    return np.sin(2 * np.pi * np.cumsum(f0 * (1 + 2.5 * t / dur)) / SR) * np.exp(-t / (dur * 0.3)) * np.minimum(1, t / 0.002)


def splash(dur=0.9, bright=1.0):
    t = tt(dur)
    body = band(noise(dur), 300, 6000 * bright) * np.minimum(1, t / 0.004) * np.exp(-t / 0.12)
    tail = band(noise(dur), 1500, 9000) * np.exp(-t / 0.35) * 0.35
    return body + tail + 0.6 * thud(180, 70, dur, 0.08)[:len(t)]


def T(name, k=K):
    return float(k[name])


TS = tt(DUR)

# --------------------------------------------------------------------- music bed: a quiet pad, D minor -> the three worlds -> D major
CHORDS = [  # (start, end, midi notes) -- the lowest note is a soft bass
    (0.0, 1.24, [38, 45, 50, 57]),  # D, open fifth (chapter 1 ends in D major; no third yet)
    (1.24, 6.0, [38, 50, 57, 65, 69, 76]),  # Dm(add9)      the question
    (6.0, 11.0, [38, 50, 53, 57, 60, 64]),  # Dm9           the nebula opens
    (11.0, 16.9, [34, 46, 53, 57, 62, 64]),  # Bbmaj7#11    the dive through the arms
    (16.9, 19.9, [31, 43, 50, 53, 57, 58]),  # Gm9           out to the cluster, the brake
    (20.0, 24.0, [41, 53, 60, 64, 67, 69]),  # Fmaj9         the hit, the card
    (24.0, 25.92, [33, 45, 52, 57, 62, 67]),  # A7sus4       heavy, the fall
    (26.25, 30.0, [31, 43, 50, 55, 57, 58]),  # Gm(add9)     in the cloud
    (30.0, 36.0, [36, 48, 55, 62, 64, 67]),  # C(add9)       out of the cloud, the dive
    (36.0, 40.0, [41, 53, 60, 64, 67, 69]),  # Fmaj9         the pond spreads
    (40.0, 44.0, [34, 46, 53, 57, 62, 72]),  # Bbmaj9
    (44.0, 46.6, [36, 48, 55, 62, 64, 67]),  # C(add9)       the turn, the spring
    (46.6, 47.7, [36, 48, 55, 60, 65, 67]),  # Csus4         the apex, held
    (47.7, 49.85, [36, 48, 55, 62, 64, 67]),  # C(add9)      the dive
    (49.85, 59.2, [38, 50, 57, 65, 69, 76]),  # Dm(add9)     the hall (muffled)
    (59.2, 61.0, [33, 45, 52, 57, 62, 64]),  # Asus4         the return
    (61.0, 62.2, [33, 45, 52, 57, 61, 64]),  # A
    (62.2, 66.6, [38, 50, 57, 62, 66, 69]),  # D             the answer
    (66.6, 68.0, [38, 50, 57, 62, 66, 69, 76]),  # D(add9)   the closing title
]
pad = np.zeros(N)
for ci, (a, b, notes) in enumerate(CHORDS):
    xa = 0.3 if ci == 0 else (0.08 if a == 20.0 else 0.6)  # (the first chord carries on from chapter 1's last one, D)
    t0 = max(0.0, a - (0 if ci == 0 or a == 20.0 else 0.6))
    t1 = min(DUR, b + (0.0 if b == 19.9 else 0.8))  # the music fades into the silence before the hit, no tail
    d = t1 - t0
    t = tt(d)
    e = np.clip(t / xa, 0, 1) ** 1.5 * np.clip((d - t) / 1.4, 0, 1) ** 1.2
    if a == 66.6:
        e *= 1 + 0.6 * np.clip(t / 0.8, 0, 1)  # bloom with the closing title (as chapter 1's title)
    if a == 20.0:
        e *= 1 + 0.8 * np.exp(-t / 0.9)  # the hit blooms it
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
add_dyn(pad, 0, 0.02, np.zeros(N))

# --------------------------------------------------------------------- beds
# the campfire chapter 1 ends on (its last relay keeps crackling to 64 s): here from 0 s, closer as we rise (0–1.6 s), gone into the
# eye (5.2–5.93 s); heard again through the round window (61.75 s) and at the fire after the pupil (62.2 s on)
camp_lvl = np.zeros(N)
camp_lvl += (1.3 + 0.4 * sstep(0.2, 1.6, TS)) * (1 - sstep(5.2, 5.93, TS)) * (TS < 6.0)  # (0 s: chapter 1's crackle level at its end)
camp_lvl += 0.55 * sstep(61.75, 62.05, TS) * (1 - sstep(62.05, 62.13, TS)) * (TS >= 61.7) * (TS < 62.2)
camp_lvl += (TS >= 62.2) * sstep(62.2, 62.5, TS) * (1.3 - 0.25 * sstep(65.2, 66.6, TS))
fire = crackle(DUR, int(DUR * 30), 1.0)[:N] + 0.35 * band(noise(DUR), 120, 900) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.9 * TS))
add_dyn(fire * camp_lvl, 0, 0.045, np.full(N, 0.18))
# desert wind at the camp, in soft gusts from the right (the smoke blows left)
gust = 0.55 + 0.45 * np.clip(0.5 + 0.9 * np.sin(2 * np.pi * 0.13 * TS + 0.6) * np.sin(2 * np.pi * 0.071 * TS + 1.3), 0, 1)
desert = (TS < 6.0) * (1 - sstep(4.6, 5.9, TS)) + (TS >= 62.2) * sstep(62.3, 63.0, TS)
wind_c = band(noise(DUR), 140, 1100) * gust * desert
add_dyn(wind_c, 0, 0.018, 0.4 * np.sin(2 * np.pi * 0.05 * TS))
# the lantern (the horse's, 大模型): a warm hum + flame; chapter 1's lamp sound. At the camp, and under water while it is lit (50.6–58 s)
lamp_on = np.interp(TS, [r[0] for r in P['lant']], [r[1] for r in P['lant']], left=0, right=0)
lamp_lvl = 0.35 * ((TS < 6.0) * (1 - sstep(5.0, 5.93, TS)) + (TS >= 62.2) * sstep(62.3, 62.8, TS)) + 0.9 * lamp_on * (TS < 58.4)
pts = rs.random(int(DUR * 14) + 2)
flick = 0.7 + 0.3 * np.interp(TS, np.linspace(0, DUR, len(pts)), pts)
drone = np.sin(2 * np.pi * 98 * TS) + 0.7 * np.sin(2 * np.pi * 98.6 * TS) + 0.5 * np.sin(2 * np.pi * 147 * TS) + 0.18 * np.sin(2 * np.pi * 294.4 * TS)
flame = band(noise(DUR), 280, 1500)
add_dyn((0.28 * drone + 0.55 * flame * flick) * lamp_lvl * flick, 0, 0.03, np.where(TS < 30, -0.35, 0.1))
# space (6–26 s, 60.6–62.05 s): a low airy drone and a high shimmer that the camera's speed brightens
sky_lvl = sstep(6.0, 6.6, TS) * (1 - sstep(25.92, 26.0, TS)) + sstep(60.6, 60.8, TS) * (1 - sstep(61.75, 62.05, TS))
skyv = np.where(TS < 26, curve(S['camV'], TS) / 60.0, curve([[r[0], r[1]] for r in RT['v'] if r[0] >= 60.6], TS) / 60.0)
skyv = np.clip(skyv, 0, 1.5)
hum = np.sin(2 * np.pi * note(38) * TS) + 0.6 * np.sin(2 * np.pi * note(45) * 1.002 * TS) + 0.25 * np.sin(2 * np.pi * note(57) * 0.999 * TS)
shim = band(noise(DUR), 4000, 11000) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.23 * TS))
add_dyn((0.5 * hum * (0.7 + 0.3 * np.sin(2 * np.pi * 0.07 * TS)) + 0.9 * shim * (0.3 + skyv)) * sky_lvl, 0, 0.012, 0.25 * np.sin(2 * np.pi * 0.04 * TS))
# the camera's speed as wind (each world its own units: gu/s in the nebula, m/s on the earth)
v_sky = np.clip(curve(S['camV'], TS) / 55.0, 0, 1.6) * (TS >= 6.6) * (TS < 25.95)
v_air = np.clip(curve(P['camV'], TS) / 90.0, 0, 1.2) * (TS >= 26.25) * (TS < 40.0)
v_8 = np.clip(curve(P['camV8'], TS) / 10.0, 0, 1.2) * (TS >= 40.0) * (TS < 49.85)
v_ret = np.where(TS < 60.55, np.clip(np.log1p(curve(RT['v'], TS)) / np.log1p(450.0), 0, 1.2) * (TS >= 59.27),
                 np.clip(curve(RT['v'], TS) / 60.0, 0, 1.2) * (TS >= 60.75) * (TS < 62.0))
vel = np.maximum.reduce([v_sky, v_air, v_8, v_ret])
cs = np.concatenate([[0.0], np.cumsum(vel)])  # 50 ms moving average
vel = np.interp(np.arange(N), np.arange(N - 2400 + 1) + 1200, (cs[2400:] - cs[:-2400]) / 2400)
hop = 512
lo_s = 150 + 600 * vel[::hop]
hi_s = 900 + 6000 * vel[::hop]
spd = moving_band(noise(DUR), lambda u: float(np.interp(u, np.linspace(0, 1, len(lo_s)), lo_s)), lambda u: float(np.interp(u, np.linspace(0, 1, len(hi_s)), hi_s)))
add_dyn(spd * vel ** 1.3, 0, 0.09, 0.15 * np.sin(2 * np.pi * 0.09 * TS))
# in the cloud (26–30 s): its own wind; the night pond (36–49.5 s): water lapping, faint insects
cl = sstep(26.0, 26.3, TS) * (1 - sstep(29.9, 30.4, TS))
add_dyn(band(noise(DUR), 250, 2200) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.3 * TS)) * cl, 0, 0.03, -0.2)
pond = sstep(35.5, 36.6, TS) * (1 - sstep(49.4, 49.85, TS))
lap = band(noise(DUR), 90, 700) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.45 * TS) ** 2)
add_dyn(lap * pond, 0, 0.02, -0.3)
for k in range(int(14 * 4)):
    tc = 36.4 + rs.random() * 13.0
    s_ = (np.sin(2 * np.pi * (4300 + 400 * rs.random()) * tt(0.05)) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 55 * tt(0.05))))) * env(0.05, 0.003, 0.015)
    add(band(s_, 2500, 7000), tc, 0.004, rs.uniform(-0.9, 0.9))
# under water (49.85–59.2 s): a low rumble and bubbles (the whole mix is muffled there, below)
uw = sstep(49.8, 50.1, TS) * (1 - sstep(59.2, 59.3, TS))
add_dyn(band(noise(DUR), 35, 260) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.2 * TS)) * uw, 0, 0.07, 0.0)
for k in range(110):
    tc = 49.86 + 9.2 * rs.random() ** 1.6
    add(bubble(), tc, 0.02 * rs.uniform(0.3, 1.0), rs.uniform(-0.7, 0.7))

# --------------------------------------------------------------------- the camp, 0–6 s: rise over the lip, the question, into the eye
rise = np.array(C['rise'])
d = 1.7
y = moving_band(noise(d), lambda u: 160 + 300 * u, lambda u: 900 + 2800 * u)
lvl = np.interp(np.arange(len(y)) / SR, rise[:, 0], np.clip(rise[:, 1] / 6.0, 0, 1))
add_dyn(y * lvl, 0.0, 0.08, pan_ramp(len(y), 0.1, -0.1))
t = tt(1.2)  # sand pouring off the lip as we sink below it and rise over it
add(band(noise(1.2), 1400, 7500) * np.sin(np.pi * np.clip(t / 1.2, 0, 1)) ** 2 * (0.7 + 0.3 * np.sin(2 * np.pi * 11 * t)), C['lip'][0] - 0.35, 0.02, -0.4)
# the question: one note of the opening's music box per glyph (the 13 notes + the 「？」's glide), from the cursor over the user's head
MEL = [74, 77, 81, 84, 81, 77, 79, 81, 84, 86, 89, 86, 84]
Q = C['q']
for k, g in enumerate(Q):
    tq = g['emit']
    add(tick(3000 + 300 * rs.random(), 0.02), tq - 0.005, 0.012, g['pan'])  # the glyph pops out, like a spark
    if k < len(MEL):
        add(bell(note(MEL[k]), 1.0, 0.32), tq, 0.065, g['pan'] * 0.8)
    else:  # 「？」: a questioning glide up, as in the opening
        d = 0.5
        f = np.concatenate([sweep(note(81), note(86), 0.22), np.full(int((d - 0.22) * SR), note(86))])
        add(np.sin(2 * np.pi * np.cumsum(f) / SR)[:int(d * SR)] * env(d, 0.004, 0.18), tq, 0.09, g['pan'] * 0.8)
        add(bell(note(89), 1.0, 0.4), tq + 0.05, 0.05, g['pan'] * 0.8)
# 3.2 s: the duck catches it -- its eye lights up, the lantern's flame jumps
add(bell(note(98), 1.4, 0.5, 1.3), C['catch'], 0.03, C['eyePan'])
add(band(noise(0.15), 3000, 11000) * env(0.15, 0.002, 0.04), C['catch'], 0.02, C['eyePan'])
t = tt(0.6)
add(band(noise(0.6), 220, 2200) * np.minimum(1, t / 0.02) * np.exp(-t / 0.15), C['catch'] + 0.02, 0.05, -0.35)
# each word goes into the eye: its note again, soft and dull (as if from inside)
for k, g in enumerate(Q):
    if g['eye'] < 0:
        continue
    n = MEL[k] if k < len(MEL) else 86
    add(band(bell(note(n), 0.8, 0.25, 0.4), 200, 2500), g['eye'], 0.02, C['eyePan'])
# 4.2–5.93 s: the push into the eye, faster and faster; the black lands with a low swell
pr = np.array(C['push'])
d = C['black'] - C['push'][0][0] + 0.05
y = moving_band(noise(d), lambda u: 200 + 900 * u ** 2, lambda u: 1200 + 7000 * u ** 2)
lvl = np.interp(np.arange(len(y)) / SR + pr[0, 0], pr[:, 0], np.clip(pr[:, 1] / 5.0, 0, 1.2)) ** 1.5
add_dyn(y * lvl * (np.arange(len(y)) / SR < d - 0.05), pr[0, 0], 0.11, pan_ramp(len(y), 0.25, -0.05))
add(thud(70, 34, 1.6, 0.6), C['black'], 0.07, 0.0)

# --------------------------------------------------------------------- the nebula, 6–26 s
# 6.0–6.15 s the words fly on in the black; 6.15–6.75 s the 「？」's dot swells into the planet
d = 0.5
add_dyn(band(noise(d), 3500, 10000) * np.sin(np.pi * np.clip(tt(d) / d, 0, 1)), 6.0, 0.012, pan_ramp(int(d * SR), 0.5, -0.5))
d = T('T_FORM') - T('T_DOT') + 0.8
t = tt(d)
add((fm(sweep(55, 82, d)) + 0.3 * band(noise(d), 80, 600)) * np.sin(np.pi * np.clip(t / d, 0, 1)) ** 1.5, T('T_DOT'), 0.05, 0.1)
# 7.7–8.15 s the words fly back and wind into the ring round the planet: the question's melody, quick and faint
for k, n in enumerate(MEL + [86]):
    add(bell(note(n + 12), 0.6, 0.2, 0.6), 7.72 + 0.032 * k, 0.018, np.sin(k * 0.9) * 0.6)
# 8.2–9.73 s the planet speeds off and dives; the galaxy pushes in from the lower left
add_dyn(whoosh(1.6, lo=(200, 500), hi=(1200, 4200), peak=0.55), T('T_NEAR'), 0.06, pan_ramp(int(1.6 * SR), 0.1, -0.5))
d = 1.6
add(band(noise(d), 2500, 9000) * np.clip(tt(d) / 1.1, 0, 1) ** 2 * np.clip((d - tt(d)) / 0.4, 0, 1), T('T_GAL'), 0.02, -0.4)
# 9.73–10.24 s the eclipse (a hush), 10.24 s the diamond ring
add(bell(note(98), 2.0, 0.9, 1.4), T('T_ECL1'), 0.035, 0.35)
add(bell(note(105), 1.6, 0.6, 1.0), T('T_ECL1') + 0.03, 0.018, 0.35)
add(band(noise(1.2), 5000, 12000) * env(1.2, 0.01, 0.35), T('T_ECL1'), 0.02, 0.35)
# the arms: 13.88 s arm 1 below, 14.63 s the spur close under, 16.11 s the bottom in arm 0; ten fly-by stars 15.5–16.8 s
add_dyn(whoosh(0.9, lo=(150, 300), hi=(900, 2600), peak=0.45), T('T_X1') - 0.4, 0.06, pan_ramp(int(0.9 * SR), 0.0, 0.0))
add_dyn(whoosh(0.8, lo=(300, 700), hi=(2000, 7000), peak=0.45), T('T_X2') - 0.35, 0.07, pan_ramp(int(0.8 * SR), -0.2, 0.2))
add(crackle(0.6, 40, 1.0) * 0.6, T('T_X2') - 0.1, 0.03, 0.0)
for f in S['fly']:
    d = 0.32
    y = whoosh(d, lo=(900, 1800), hi=(4000, 11000), peak=0.5, sharp=5)
    add_dyn(y, f['t'] - d / 2, 0.05, pan_ramp(len(y), f['pan'] * 0.4, f['pan']))
    add(tick(2600 + 1200 * rs.random(), 0.02), f['t'] - 0.02, 0.015, f['pan'])
add(thud(90, 55, 1.2, 0.4), T('T_LOW'), 0.03, 0.0)
# 19.1 s the brake; 19.5 s the planet flung at #02; 19.865 s its ring grazes #07; 19.9–20.0 s silent (master gate below)
d = 0.45
add_dyn(whoosh(d, lo=(900, 200), hi=(5000, 900), peak=0.15, sharp=4), T('T_BRK0'), 0.07, pan_ramp(int(d * SR), 0.0, 0.0))
pl = {round(p['t'], 3): p for p in S['planet']}
add_dyn(whoosh(0.42, lo=(300, 900), hi=(1800, 6000), peak=0.8, sharp=6), T('T_F3'), 0.06, pan_ramp(int(0.42 * SR), 0.0, pl[19.865]['pan']))
add(bell(note(93), 1.4, 0.5, 1.2), T('T_GRAZE'), 0.03, pl[19.865]['pan'])
add_dyn(band(noise(0.5), 2500, 9000) * env(0.5, 0.005, 0.12), T('T_GRAZE'), 0.012, pan_ramp(int(0.5 * SR), pl[19.865]['pan'], pl[19.865]['pan'] + 0.4))
# 20.0 s the hit on #02, in 0.25x slow motion: a deep boom stretched and pitched down, the star cracking like glass
th = T('T_HIT')
d = 3.2
t = tt(d)
boom = fm(sweep(70, 26, d)) * env(d, 0.004, 1.1) + 0.6 * band(noise(d), 30, 300) * np.exp(-t / 0.5)
add(boom, th, 0.16, pl[20.0]['pan'] * 0.5)
add(band(noise(0.08), 200, 6000) * env(0.08, 0.001, 0.02), th, 0.06, pl[20.0]['pan'] * 0.5)
for j, n in enumerate([86, 93, 89, 98, 96, 101]):
    add(bell(note(n) * 0.5, 2.6, 1.3, 1.6), th + 0.05 + 0.11 * j, 0.022, -0.5 + 0.2 * j)
add_dyn(moving_band(noise(2.0), lambda u: 4000 - 3000 * u, lambda u: 11000 - 7000 * u) * np.exp(-tt(2.0) / 0.7), th, 0.03, np.zeros(int(2.0 * SR)))
# 20.3–21.0 s the slice's card opens like a flower; 20.7 s the words pair up (the 唐僧 ↔ 玄奘 line faint)
d = 0.8
add(band(noise(d), 1200, 7000) * np.minimum(1, tt(d) / 0.05) * np.exp(-tt(d) / 0.2) * (1 + 0.5 * np.sin(2 * np.pi * 30 * tt(d))), T('T_OPEN0'), 0.03, 0.2)
for j, n in enumerate([74, 77, 81, 86]):
    add(bell(note(n), 1.6, 0.6, 1.0), T('T_OPEN0') + 0.12 * j, 0.03, 0.1 + 0.08 * j)
for j, pr_ in enumerate(S['pairs']):
    add(bell(note([81, 86, 74][j]), 1.8, 0.7, 0.8), pr_['t'] + 0.1 * j, 0.04 * pr_['s'], 0.2)
# 24.0 s the star grows heavy; 24.4–25.7 s it falls, dragging the camera's look down; 25.7 s it hits the cloud top -> the white
add(fm(sweep(58, 44, 1.2)) * env(1.2, 0.05, 0.5), T('T_HEAVY'), 0.06, 0.0)
d = T('T_CRASH') - T('T_DROP') + 0.2
add_dyn(moving_band(noise(d), lambda u: 900 - 600 * u, lambda u: 5000 - 3500 * u) * np.sin(np.pi * np.clip(tt(d) / d, 0, 1)) ** 0.8, T('T_DROP'), 0.06, pan_ramp(int(d * SR), 0.0, 0.0))
for k in range(9):
    add(tick(2600 - 150 * k, 0.02), T('T_DROP') + 0.12 * k, 0.01, 0.1 * np.sin(k))
add(thud(120, 50, 0.6, 0.2), T('T_CRASH'), 0.05, 0.0)


def into_white(t_peak, rise, pan=0.0, gain=0.08):
    """the cut hidden in a white: the sound swells into it and lets go (26.0 s and 60.6 s mirror each other)"""
    y = swell_in(rise)
    add(y, t_peak - rise, gain, pan)
    for j, n in enumerate([74, 81, 86, 90]):
        add(bell(note(n), 2.2, 0.9, 0.7), t_peak, 0.018, -0.3 + 0.2 * j)
    d = 0.9
    add(band(noise(d), 1500, 9000) * np.exp(-tt(d) / 0.25), t_peak, gain * 0.5, pan)


into_white(S['flash'][1], 0.33)

# --------------------------------------------------------------------- the cloud and the pond, 26–49.85 s
# 26.55 s the words coil into a kingfisher (the question's melody, high and quick); 27.6–29.6 s it flaps; 29.6 s it folds and dives
for k, n in enumerate(MEL[::-1]):
    add(bell(note(n + 12), 0.5, 0.18, 0.5), P['birdForm'] - 0.25 + 0.03 * k, 0.012, 0.3 * np.sin(k))
add_dyn(whoosh(0.6, lo=(300, 600), hi=(1500, 4000), peak=0.4), P['birdForm'], 0.035, pan_ramp(int(0.6 * SR), -0.2, 0.2))
fa, fb, ff = P['flaps']
tc = fa
while tc < fb:
    add(band(noise(0.16), 400, 2600) * env(0.16, 0.02, 0.05), tc, 0.012, -0.1)
    tc += 1 / ff
add_dyn(whoosh(0.55, lo=(500, 200), hi=(4000, 1500), peak=0.3, sharp=3), 29.6, 0.07, pan_ramp(int(0.55 * SR), 0.0, 0.0))
add(band(noise(0.5), 300, 3000) * np.sin(np.pi * np.clip(tt(0.5) / 0.5, 0, 1)) ** 2, T('TC', K1) - 0.1, 0.04, 0.0)  # the cloud puff over the cut
add_dyn(whoosh(0.5, lo=(400, 900), hi=(2500, 6000), peak=0.5), 32.6, 0.03, pan_ramp(int(0.5 * SR), -0.5, 0.0))  # the bird leaves the shoulder
add_dyn(whoosh(0.7, lo=(900, 250), hi=(6000, 1200), peak=0.2, sharp=4), T('T3', K1), 0.06, pan_ramp(int(0.7 * SR), 0.0, 0.0))  # the brake
# 36.0 s the kingfisher lands on 「唐僧」
tl = T('TL', K1)
add(tok(260, 0.3), tl, 0.05, 0.0)
add(band(noise(0.5), 600, 4000) * env(0.5, 0.005, 0.12), tl, 0.03, 0.0)
add(bell(note(74), 2.0, 0.9, 0.6), tl + 0.02, 0.03, 0.0)
add(bell(note(81), 2.0, 0.8, 0.5), tl + 0.05, 0.02, 0.0)
# 36–44 s the pond spreads (ch2_design §4; not animated in the white model yet, so these times are provisional):
# lotus open, golden pods light, the label turns 唐僧 -> 玄奘 (chapter 1's alias merge), one hop lights, 莫贺延碛 blooms,
# two hops faintly, 长安 / 唐太宗 light up and die (the choice)
for j, n in enumerate([74, 78, 81]):
    add(bell(note(n), 1.8, 0.7, 0.7), 36.4 + 0.09 * j, 0.025, -0.3 + 0.3 * j)
for j, n in enumerate([86, 93]):
    add(bell(note(n), 2.2, 1.0, 1.2), 36.9 + 0.03 * j, 0.03, 0.15)
d = 0.6
add(band(noise(d), 1800, 8000) * (tt(d) / d) ** 2.5, 37.0, 0.025, 0.0)
add(thud(200, 110, 0.4, 0.08), 37.6 - 0.02, 0.045, 0.0)
for j, (n, g) in enumerate(((86, 0.04), (81, 0.03), (88, 0.025))):
    add(bell(note(n), 2.0, 0.9, 1.2), 37.6 + 0.03 + 0.01 * j, g, 0.0)
for j in range(3):
    add(tok(240 + 30 * j, 0.25), 38.3 + 0.12 * j, 0.03, -0.5 + 0.5 * j)
    add(bell(note([81, 84, 86][j]), 1.4, 0.5, 0.8), 38.3 + 0.12 * j, 0.022, -0.5 + 0.5 * j)
add(bell(note(89), 2.4, 1.0, 1.1), 38.9, 0.03, 0.35)
add(band(noise(1.2), 4000, 11000) * env(1.2, 0.02, 0.35), 38.9, 0.015, 0.35)
add(bell(note(91), 1.4, 0.5, 0.5), 39.2, 0.012, 0.6)        # two hops (伊吾): r30 续 11 39.5 -> 39.2
for j, n in enumerate([84, 81]):
    add(band(bell(note(n), 0.5, 0.12, 0.6), 200, 3000), 39.4 + 0.16 * j, 0.03, -0.6 + 0.3 * j)   # pruned: r30 续 11 40.6 -> 39.4 (F7 = 40.0 s shows them pruned)
# 43.6–45 s the camera swings down round 「玄奘」 as the bird turns; 45–45.7 s the stem bends and springs back
add_dyn(whoosh(1.4, lo=(150, 350), hi=(800, 2200), peak=0.5), T('TS0', K8), 0.035, pan_ramp(int(1.4 * SR), 0.4, -0.2))
d = T('TL', K8) - T('TP0', K8)
t = tt(d)
creak = fm(140 * (1 + 0.6 * t / d) * (1 + 0.03 * np.sin(2 * np.pi * 23 * t))) * (t / d) ** 1.5
add(band(creak + 0.4 * band(noise(d), 300, 1200) * (t / d) ** 2, 100, 2500), T('TP0', K8), 0.035, 0.0)
tw = tt(0.5)
add(np.sin(2 * np.pi * np.cumsum(sweep(220, 520, 0.5) * (1 + 0.15 * np.sin(2 * np.pi * 17 * tw))) / SR) * env(0.5, 0.003, 0.14), T('TL', K8), 0.05, 0.0)
add_dyn(whoosh(0.9, lo=(300, 1000), hi=(1500, 6000), peak=0.35), T('TL', K8), 0.05, pan_ramp(int(0.9 * SR), 0.0, 0.0))
# 46.6–47.7 s the apex in 0.2x slow motion: time stretches (the opening's apex), the bird crosses the moon
t0, t1 = T('SM1', K8), T('SM2', K8)
d = t1 - t0 + 0.6
t = tt(d)
add((np.sin(2 * np.pi * 73.42 * t) + 0.6 * np.sin(2 * np.pi * 110.0 * t) + 0.3 * np.sin(2 * np.pi * 146.8 * t)) * np.sin(np.pi * np.clip(t / d, 0, 1)) ** 1.5, t0 - 0.2, 0.06, 0.0)
add(moving_band(noise(d), lambda u: 2000 + 3000 * u, lambda u: 9000 + 4000 * u) * np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2, t0 - 0.2, 0.025, 0.0)
for j, n in enumerate([81, 84, 86, 89]):
    add(bell(note(n), 1.6, 0.7, 1.3), T('tA', K8) - 0.02 + 0.07 * j, 0.03, -0.3 + 0.2 * j)
add(band(noise(0.2), 400, 2600) * env(0.2, 0.02, 0.06), T('SM2', K8), 0.02, 0.0)  # half-fold
add_dyn(whoosh(1.4, lo=(200, 700), hi=(1200, 5000), peak=0.75, sharp=5), T('SM3', K8), 0.06, pan_ramp(int(1.4 * SR), 0.0, 0.0))
# 49.5 s the bird goes into the water; 49.85 s the camera goes through the surface (a gulp) -- muffled from here
add(splash(0.9, 1.0), K8['TENT'] + 0.08, 0.06, -0.1)
t = tt(0.5)
add(fm(sweep(320, 90, 0.5)) * env(0.5, 0.005, 0.12) + 0.4 * band(noise(0.5), 200, 2000) * np.exp(-t / 0.06), K8['TCUT'], 0.06, 0.0)
c0, c1, c2 = P['coil']
for k in range(14):  # the glyphs loosen in the bubbles and coil into the fish
    add(bell(note(MEL[k % len(MEL)] + 12), 0.6, 0.2, 0.5), c0 + (c2 - c0) * k / 14, 0.012, 0.4 * np.sin(k))

# --------------------------------------------------------------------- the hall, 50–58 s (all muffled)
add_dyn(whoosh(1.2, lo=(100, 250), hi=(600, 1500), peak=0.5), 51.5, 0.03, pan_ramp(int(1.2 * SR), 0.0, 0.0))  # down along the stem
add_dyn(whoosh(0.8, lo=(200, 120), hi=(1800, 600), peak=0.25), H['silt'], 0.05, pan_ramp(int(0.8 * SR), -0.3, 0.2))  # the tail sweeps the silt
add(band(noise(1.0), 60, 400) * env(1.0, 0.05, 0.3), H['silt'] + 0.05, 0.05, 0.0)
add(bell(note(74), 2.2, 1.0, 0.8), H['centre'], 0.05, 0.0)  # the centre lights
for j in range(8):  # the 8 chapters, 西行 (the 3rd) first and brightest
    n = [81, 84, 86, 89, 86, 84, 81, 79][j]
    add(bell(note(n), 1.2, 0.45, 0.8), H['chapters'] + 0.04 * j, 0.05 if j == 2 else 0.025, -0.4 + 0.11 * j)
d = H['silk'][1] - H['silk'][0] + 0.25  # the silver silk to 莫贺延碛 flashes off to the right
y = np.sin(2 * np.pi * np.cumsum(sweep(1800, 4200, d)) / SR) * np.sin(np.pi * np.clip(tt(d) / d, 0, 1)) + 0.5 * band(noise(d), 3000, 9000) * np.exp(-tt(d) / 0.1)
add_dyn(y, H['silk'][0], 0.03, pan_ramp(len(y), 0.2, 1.0))
add(band(noise(0.6), 4000, 11000) * env(0.6, 0.05, 0.2), H['rim'], 0.02, 0.0)  # the sources' rim
d = 0.9  # 「西行」 slides out and opens into a page
add(band(noise(d), 700, 5000) * np.sin(np.pi * np.clip(tt(d) / d, 0, 1)) ** 2 * (1 + 0.4 * np.sin(2 * np.pi * 26 * tt(d))), 53.4, 0.03, 0.1)
g0, g1 = H['gold']  # the two gold threads tighten towards #02 / #07
for j, (f0, f1) in enumerate(((note(57), note(69)), (note(62), note(74)))):
    d = g1 - g0 + 0.6
    t = tt(d)
    s_ = np.sin(2 * np.pi * np.cumsum(sweep(f0, f1, g1 - g0).tolist() + [f1] * (int(d * SR) - int((g1 - g0) * SR))) / SR)
    add(band(s_ * (0.3 + 0.7 * np.clip(t / (g1 - g0), 0, 1)) * np.clip((d - t) / 0.4, 0, 1), 100, 3000), g0 + 0.2 * j, 0.025, -0.3 + 0.6 * j)

# --------------------------------------------------------------------- the return, 58–62.2 s
tb = float(KR['TBR'])
add(bubble(500, 0.12), float(KR['T58']), 0.05, 0.0)  # the bead comes out of 「西行」's source hole
for k in range(28):  # rising, faster and faster, through the water
    u = (k / 28) ** 0.7
    add(bubble(600 + 900 * u, 0.05), float(KR['T58']) + (tb - float(KR['T58'])) * u, 0.02, rs.uniform(-0.4, 0.4))
d = tb - float(KR['T58'])
add(band(fm(sweep(110, 330, d)) * (tt(d) / d) ** 1.5, 60, 1200), float(KR['T58']), 0.04, 0.0)
add(splash(1.2, 1.4), tb, 0.08, 0.0)  # it breaks the surface (the muffle opens, below)
for j, n in enumerate([86, 90, 93]):  # 「莫贺延碛」 lights up on it: the duck has thought of it (a hint of D major)
    add(bell(note(n), 2.4, 1.0, 1.1), tb + 0.05 + 0.04 * j, 0.03, -0.1 + 0.1 * j)
cr0, cr1 = RT['crown']  # the lens through the crown: wet, then drops
add(band(noise(cr1 - cr0 + 0.3), 800, 8000) * env(cr1 - cr0 + 0.3, 0.004, 0.08), cr0, 0.04, 0.0)
for k in range(16):
    add(tick(2000 + 3000 * rs.random(), 0.02), cr0 + 0.4 * rs.random(), 0.012, rs.uniform(-0.8, 0.8))
w0, wp, w1 = RT['white']
into_white(wp, wp - 59.5, 0.0, 0.07)  # up to the cloud well and into the white (60.6 s, the mirror of 26.0 s)
d = 0.8
add_dyn(whoosh(d, lo=(600, 250), hi=(6000, 1800), peak=0.15, sharp=3), w1, 0.06, pan_ramp(int(d * SR), 0.0, 0.0))  # out of the cloud sea
for (a_, b_, n, p_) in ((KR['R02a'], KR['R02b'], 93, -0.5), (KR['R07a'], KR['R07b'], 98, 0.15)):  # the gold silk reels #02, #07 in
    d = float(b_) - float(a_)
    add(band(fm(sweep(700, 2400, d)) * (tt(d) / d) ** 2, 400, 6000), float(a_), 0.02, p_)
    add(bell(note(n), 1.8, 0.7, 1.1), float(b_), 0.035, p_ * 0.5)
dk0, dk1 = RT['dark']
add(band(noise(0.3), 200, 2000) * np.sin(np.pi * np.clip(tt(0.3) / 0.3, 0, 1)), dk0 - 0.15, 0.02, 0.0)  # into the pupil

# --------------------------------------------------------------------- the camp again, 62.2–68 s: out of the eye, the answer, back to the wide shot
aw = np.array(C['away'])
d = C['brake'] - C['out'] + 0.4
y = moving_band(noise(d), lambda u: 900 - 600 * u, lambda u: 7000 - 5000 * u)
lvl = np.clip(np.interp(np.arange(len(y)) / SR + C['out'], aw[:, 0], np.log1p(aw[:, 1]) / np.log1p(20.0)), 0, 1)
add_dyn(y * lvl * np.clip((d - np.arange(len(y)) / SR) / 0.3, 0, 1), C['out'], 0.07, pan_ramp(len(y), -0.05, 0.2))
add_dyn(whoosh(0.6, lo=(500, 150), hi=(3000, 800), peak=0.15, sharp=4), C['brake'], 0.05, pan_ramp(int(0.6 * SR), 0.2, 0.2))  # the brake
A = C['A']
d = A['flat'] - A['land'] + 0.3  # the bead flattens into the bubble: a glassy stretch
t = tt(d)
add(np.sin(2 * np.pi * np.cumsum(sweep(note(74), note(81), d)) / SR) * np.sin(np.pi * np.clip(t / d, 0, 1)) + 0.3 * band(noise(d), 3000, 9000) * np.exp(-t / 0.1), A['land'], 0.025, 0.35)
# the answer, streamed: the question's 13 notes in D major on every other glyph (the stream is faster than one note a glyph), the 「？」's
# glide resolved to the tonic at the cursor; ①② ring the same two amber bells that hung them on the bead at 61.2 / 61.6 s
MAJ = [74, 78, 81, 85, 81, 78, 79, 81, 85, 86, 90, 86, 85]
st = [a for a in C['answer'] if a['t'] > 0 and a['k'] != 'cursor']
for k, a in enumerate(st[::2][:len(MAJ)]):
    add(bell(note(MAJ[k]), 1.0, 0.32), a['t'], 0.06, a['pan'] * 0.8)
cur = [a for a in C['answer'] if a['k'] == 'cursor'][0]
add(bell(note(86), 1.8, 0.7, 0.8), cur['t'], 0.06, cur['pan'] * 0.8)
add(bell(note(74), 2.2, 0.9, 0.5), cur['t'] + 0.02, 0.035, cur['pan'] * 0.8)
beads = [a for a in C['answer'] if a['k'] == 'bead']
for a, n in zip(beads, (93, 98)):
    add(bell(note(n), 1.6, 0.6, 1.1), a['t'] + 0.3, 0.035, a['pan'] * 0.8)
add(bell(note(98), 0.9, 0.25, 1.0), A['done'] + 0.05, 0.012, 0.2)  # done: the duck's eyes smile
# 65.2–66.6 s back along the rise to the wide shot; the bubble shrinks into a warm dot and floats up; #02 / #07 brighten
br = np.array(C['backRate'])
d = C['back'][1] - C['back'][0] + 0.3
y = moving_band(noise(d), lambda u: 300 - 150 * u, lambda u: 3000 - 1800 * u)
lvl = np.clip(np.interp(np.arange(len(y)) / SR + C['back'][0], br[:, 0], br[:, 1] / 8.0), 0, 1)
add_dyn(y * lvl, C['back'][0], 0.07, pan_ramp(len(y), 0.0, 0.0))
for j in range(6):
    add(bell(note(98 - 3 * j), 0.6, 0.2, 0.6), A['shrink'] + 0.08 * j, 0.012, 0.2)
for j, n in enumerate((93, 98)):
    add(bell(note(n), 2.0, 0.9, 1.0), 65.95 + 0.25 * j, 0.022, [0.12, 0.35][j])
# 66.6 s the closing title in chapter 1's title's place, with chapter 1's title sound; the door of the nine-storey tower warms
ta = C['back'][1]
add(thud(92, 62, 1.6, 0.7), ta, 0.09, 0.0)
for j, (n, g) in enumerate(((62, 0.04), (69, 0.035), (74, 0.035), (78, 0.03), (81, 0.025))):
    add(bell(note(n), 2.6, 1.3, 0.8), ta + 0.03 * j, g, -0.3 + 0.15 * j)
d = 1.0
add(band(noise(d), 80, 500) * np.sin(np.pi * np.clip(tt(d) / d, 0, 1)) ** 2, ta, 0.03, 0.0)

# --------------------------------------------------------------------- master: reverb, the muffle under water, the silence before the hit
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
# under water: the whole mix through a low-pass (closes in 0.1 s at 49.85 s, opens in 0.15 s at 59.2 s when the bead breaks the surface)
muf = sstep(K8['TCUT'], K8['TCUT'] + 0.1, TS) * (1 - sstep(tb, tb + 0.15, TS))
lp = np.stack([band(mix[:, 0], 20, 750), band(mix[:, 1], 20, 750)], 1) * 1.6
mix = mix * (1 - muf)[:, None] + lp * muf[:, None]
# 19.9–20.0 s: silent (everything, the pad and the reverb's tails too), the hit lands on the way back in
gate = 1 - sstep(T('T_SIL') - 0.006, T('T_SIL'), TS) * (1 - sstep(T('T_HIT'), T('T_HIT') + 0.003, TS))
mix *= gate[:, None]
fade = (np.clip(TS / 0.25, 0, 1) * np.clip((DUR - TS) / 0.9, 0, 1))[:, None]
mix *= fade
rms = np.sqrt(np.mean(mix ** 2))
TARGET = float(__import__('os').environ.get('RMS', '0.08'))
mix = mix * (TARGET / rms)
mix = np.tanh(mix / 0.95) * 0.95
pcm = (np.clip(mix, -1, 1) * 32767).astype('<i2')
with wave.open('public/sfx_ch2.wav', 'wb') as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print('sfx_ch2 ok', DUR, 's  rms in', round(float(rms), 4), 'peak out', round(float(np.max(np.abs(mix))), 3))
