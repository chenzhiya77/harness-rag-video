"""Procedural sound design, frame-locked to out/events.json (all times in real seconds).
THEME=desert -> public/sfx_desert.wav (night desert: wind & sand hiss, distant camel bells, hooves on sand,
D-minor-pentatonic music box that lifts to D major when the duck lands on the horse). Default -> public/sfx.wav."""
import json, os, wave
import numpy as np

DESERT = os.environ.get('THEME', 'dusk') == 'desert'

ev = json.load(open('out/events.json'))
SR = 48000
DUR = ev['duration'] + 0.6
N = int(DUR * SR)
L = np.zeros(N)
R = np.zeros(N)
rs = np.random.default_rng(7)
SPEED = np.array(ev['speed'])


def speed_at(t):
    i = int(np.clip(t * 100, 0, len(SPEED) - 1))
    return SPEED[i]


def add(sig, t, gain=1.0, pan=0.0):
    i = int(round(t * SR))
    if i >= N or len(sig) == 0:
        return
    if i < 0:
        sig = sig[-i:]
        i = 0
    n = min(len(sig), N - i)
    p = np.clip(pan, -1, 1)
    gl = np.cos((p + 1) * np.pi / 4) * 1.4142
    gr = np.sin((p + 1) * np.pi / 4) * 1.4142
    L[i:i + n] += sig[:n] * gain * gl
    R[i:i + n] += sig[:n] * gain * gr


def tt(dur):
    return np.arange(int(dur * SR)) / SR


def mix(*sigs):
    """sum signals of different lengths (zero-padded)"""
    n = max(len(x) for x in sigs)
    out = np.zeros(n)
    for x in sigs:
        out[:len(x)] += x
    return out


def env(dur, a=0.002, d=0.1, hold=0.0):
    t = tt(dur)
    e = np.minimum(1, t / max(a, 1e-5))
    return e * np.where(t < a + hold, 1.0, np.exp(-(t - a - hold) / d))


def osc(f, dur, kind='sine'):
    t = tt(dur)
    if np.ndim(f):
        f = np.asarray(f, dtype=float)
        f = f[:len(t)] if len(f) >= len(t) else np.concatenate([f, np.full(len(t) - len(f), f[-1] if len(f) else 440.0)])
    else:
        f = np.full(t.shape, float(f))
    ph = 2 * np.pi * np.cumsum(f) / SR
    if kind == 'sine':
        return np.sin(ph)
    if kind == 'tri':
        return 2 / np.pi * np.arcsin(np.sin(ph))
    if kind == 'saw':
        return 2 * ((ph / (2 * np.pi)) % 1) - 1
    raise ValueError(kind)


def sweep(f0, f1, dur):
    t = tt(dur)
    return f0 * (f1 / f0) ** (t / dur)


def band(x, lo, hi, soft=0.25):
    """smooth FFT band-pass (static)"""
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    m = 1 / (1 + np.exp(-(np.log(f + 1) - np.log(lo)) / soft)) * 1 / (1 + np.exp((np.log(f + 1) - np.log(hi)) / soft))
    return np.fft.irfft(X * m, n)


def moving_band(x, lo_fn, hi_fn, hop=512, win=2048):
    """time-varying band-pass via overlap-add STFT"""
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


def bell(f, dur=1.0, d=0.45, bright=1.0):
    t = tt(dur)
    s = np.sin(2 * np.pi * f * t) + 0.32 * bright * np.sin(2 * np.pi * f * 2.0 * t) * np.exp(-t / (d * 0.5)) + 0.12 * bright * np.sin(2 * np.pi * f * 4.2 * t) * np.exp(-t / (d * 0.25))
    return s * env(dur, 0.001, d)


def note(n):
    """midi -> Hz"""
    return 440 * 2 ** ((n - 69) / 12)


# --------------------------------------------------------------------- ambience
def horse_x(t):
    if t < 3.0:
        return -20 + 349 * t
    if t < 6.34:
        return 950
    return 950 + 1400 * (t - 6.34)


def horse_pan(t):
    return float(np.clip((horse_x(t) / 1920) * 2 - 1, -1, 1)) * 0.7


def horse_dist(t):
    """hooves fade as the riders bolt off-screen"""
    return float(np.clip(1 - (horse_x(t) - 1750) / 700, 0.08, 1))

if not DESERT:
    # warm dusk pad (A major add9), fades out as the curtain falls
    pad_d = 7.2
    t = tt(pad_d)
    pad = np.zeros_like(t)
    for k, m in enumerate([45, 52, 57, 61, 64, 71]):
        f = note(m)
        pad += (np.sin(2 * np.pi * f * t + k) + 0.25 * osc(f * 2.001, pad_d, 'tri')) * (0.6 + 0.4 * np.sin(2 * np.pi * (0.07 + k * 0.013) * t + k))
    pad = band(pad, 80, 2400)
    pad *= np.minimum(1, t / 1.2) * np.clip((pad_d - t) / 1.4, 0, 1)
    add(pad / 6, 0.0, 0.11)
    # dusk air + crickets
    wind = band(noise(7.0), 150, 900) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.17 * tt(7.0)))
    wind *= np.minimum(1, tt(7.0) / 1.0) * np.clip((7.0 - tt(7.0)) / 1.2, 0, 1)
    add(wind, 0.0, 0.035, -0.2)
    for i in range(26):
        tc = 0.4 + i * 0.23 + rs.random() * 0.1
        if tc > 6.0:
            break
        ch = osc(4300 + rs.random() * 300, 0.05) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 60 * tt(0.05)))) * env(0.05, 0.003, 0.02)
        add(ch, tc, 0.012, rs.uniform(-0.8, 0.8))
else:
    # night drone: open fifths on D with a minor 7th + 9th (Dm add9), slow breathing
    pad_d = 7.2
    t = tt(pad_d)
    pad = np.zeros_like(t)
    for k, m in enumerate([38, 45, 50, 57, 60, 64]):
        f = note(m) * (1 + 0.0015 * np.sin(2 * np.pi * 0.21 * t + k))
        pad += (np.sin(2 * np.pi * np.cumsum(f) / SR + k) + 0.2 * osc(note(m) * 2.002, pad_d, 'tri')) * (0.55 + 0.45 * np.sin(2 * np.pi * (0.06 + k * 0.011) * t + k))
    pad = band(pad, 60, 1800)
    pad *= np.minimum(1, t / 1.6) * np.clip((pad_d - t) / 1.4, 0, 1)
    add(pad / 6, 0.0, 0.12)
    # desert wind in gusts (two decorrelated channels for width) + sand hiss riding the gusts
    wd_ = 7.4
    tw_ = tt(wd_)
    gust = 0.55 + 0.45 * np.clip(0.5 + 0.9 * np.sin(2 * np.pi * 0.13 * tw_ + 0.6) * np.sin(2 * np.pi * 0.071 * tw_ + 1.3), 0, 1)
    fade = np.minimum(1, tw_ / 1.2) * np.clip((wd_ - tw_) / 1.3, 0, 1)
    for side, pan in ((0, -0.55), (1, 0.55)):
        w_ = moving_band(noise(wd_), lambda u: 90 + 60 * np.sin(2 * np.pi * (u * 3.1 + side)), lambda u: 600 + 500 * np.sin(2 * np.pi * (u * 2.3 + side * 0.4)) ** 2)
        add(w_ * gust * fade, 0.0, 0.07, pan)
        hiss = band(noise(wd_), 2500, 9000) * (gust - 0.55) ** 1.5 * 2.2 * fade
        add(hiss, 0.0, 0.03, pan * 0.8)
    # a few sparse night crickets, far away
    for i in range(9):
        tc = 0.6 + i * 0.62 + rs.random() * 0.25
        if tc > 5.8:
            break
        ch = osc(4700 + rs.random() * 200, 0.04) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 55 * tt(0.04)))) * env(0.04, 0.003, 0.015)
        add(band(ch, 2000, 7000), tc, 0.006, rs.uniform(-0.9, -0.3))
    # 驼铃: the caravan's camel bells, distant and slow (pan follows the caravan across the frame)
    def camel_bell(f0, dur=2.6):
        t_ = tt(dur)
        partials = [(1.0, 1.0, 1.4), (2.32, 0.45, 0.7), (3.86, 0.28, 0.4), (5.21, 0.16, 0.22)]
        s_ = sum(a_ * np.sin(2 * np.pi * f0 * r_ * t_ + r_) * np.exp(-t_ / d_) for r_, a_, d_ in partials)
        s_ *= 1 + 0.12 * np.sin(2 * np.pi * 5.2 * t_)  # gentle beating of a dented bell
        return band(s_ * np.minimum(1, t_ / 0.002), 180, 2600)
    bells = [camel_bell(392.0), camel_bell(523.3), camel_bell(466.2)]
    tb = 0.35
    k = 0
    while tb < 6.2:
        cam_shift = min(1.0, max(0.0, (tb - 3.0) / 3.3))
        pan = 0.0 - 0.55 * cam_shift
        add(bells[k % 3], tb, 0.05 * (0.75 + 0.5 * rs.random()), pan)
        if rs.random() > 0.65:
            add(bells[(k + 1) % 3], tb + 0.11 + 0.05 * rs.random(), 0.03, pan + 0.05)
        tb += 0.62 + 0.4 * rs.random()
        k += 1
    # shooting stars: a faint high shimmer gliding down
    for tm, pan in ((1.02, 0.55), (3.58, -0.45)):
        md = 0.55
        sh = sum(np.sin(2 * np.pi * np.cumsum(sweep(f0, f0 * 0.62, md)) / SR) for f0 in (5200, 6900, 8300))
        add(sh * np.sin(np.pi * np.clip(tt(md) / md, 0, 1)) ** 2, tm, 0.008, pan)

# --------------------------------------------------------------------- horse hooves
for h in ev['hooves']:
    tm, g, near = h['t'], h['g'], h['near']
    sp = speed_at(tm)
    pitch = 0.75 + 0.25 * sp
    click = band(noise(0.03), 1800, 6000) * env(0.03, 0.0004, 0.005)
    clop = osc(sweep(560 * pitch, 380 * pitch, 0.07), 0.07, 'sine') * env(0.07, 0.0008, 0.022 / max(sp, 0.35))
    thump = osc(sweep(120 * pitch, 70 * pitch, 0.14), 0.14) * env(0.14, 0.001, 0.05)
    if DESERT:
        # hooves sinking into sand: soft crunch + muffled thump, barely any clop
        crunch = band(noise(0.07), 600, 3800) * env(0.07, 0.002, 0.022) * (0.7 + 0.3 * np.abs(np.sin(2 * np.pi * 180 * tt(0.07))))
        thump = osc(sweep(95 * pitch, 52 * pitch, 0.16), 0.16) * env(0.16, 0.002, 0.055)
        s = mix(0.55 * crunch, clop * 0.18, thump * (0.55 + 0.9 * g))
    else:
        s = mix(0.5 * click, clop * 0.7, thump * (0.4 + 0.9 * g))
    if g > 0.2:
        grit = band(noise(0.09), 300, 2200) * env(0.09, 0.002, 0.03)
        add(grit, tm + 0.004, (0.16 if DESERT else 0.09) * g * horse_dist(tm), horse_pan(tm))
    if DESERT and near and h.get('t', 0) and rs.random() > 0.35:
        # tack + lantern handle jingling with the gait
        add(bell(2900 + 500 * rs.random(), 0.25, 0.05, bright=0.6), tm + 0.012, 0.01 * horse_dist(tm), horse_pan(tm))
    if not near:
        s = band(s, 60, 2500)
    add(s, tm, (0.34 if near else 0.2) * (1 - 0.3 * g) * horse_dist(tm), horse_pan(tm))

# --------------------------------------------------------------------- the streaming text: a music box
mel1 = [74, 77, 81, 84, 81, 77, 79, 81, 84, 86, 89, 86, 84] if DESERT else [69, 73, 76, 78, 76, 73, 76, 78, 81, 83, 85, 83, 81]
for tm, m in zip(ev['glyphs1'], mel1):
    add(bell(note(m), 1.0, 0.32), tm, 0.065, 0.35)
mel2 = [81, 84, 81, 77, 74, 77, 81, 84, 86, 84, 81] if DESERT else [76, 78, 76, 73, 71, 73, 76, 78, 81, 80, 78]
for tm, m in zip(ev['glyphs2'], mel2):
    add(bell(note(m), 1.0, 0.36), tm, 0.06, 0.3)
# "？" — a questioning glide up
QA, QB, QC = (81, 86, 89) if DESERT else (76, 83, 88)
q = osc(sweep(note(QA), note(QB), 0.22), 0.5) * env(0.5, 0.004, 0.18)
add(q, ev['q'], 0.09, 0.45)
add(bell(note(QC), 1.0, 0.4), ev['q'] + 0.05, 0.05, 0.45)

# --------------------------------------------------------------------- duck foley
add(osc(sweep(900, 1900, 0.09), 0.09, 'tri') * env(0.09, 0.003, 0.04), ev['notice'] + 0.06, 0.07, -0.25)
# hop: boing
bt = tt(0.32)
boing = np.sin(2 * np.pi * np.cumsum(sweep(200, 520, 0.32) * (1 + 0.18 * np.sin(2 * np.pi * 16 * bt))) / SR) * env(0.32, 0.003, 0.12)
add(boing, ev['hop'], 0.16, -0.25)
# hang-time: frantic flapping
hd = ev['hang'][1] - ev['hang'][0] + 0.06
flap = band(noise(hd), 500, 3500) * np.abs(np.sin(2 * np.pi * 13 * tt(hd))) ** 2 * env(hd, 0.01, 1.0)
add(flap, ev['hang'][0], 0.3, -0.25)
# the drop: slide whistle
dd = ev['drop'][1] - ev['drop'][0] + 0.02
dt_ = tt(dd)
wh = np.sin(2 * np.pi * np.cumsum(sweep(1500, 280, dd) * (1 + 0.012 * np.sin(2 * np.pi * 7 * dt_))) / SR) * np.minimum(1, dt_ / 0.03) * np.clip((dd - dt_) / 0.02, 0, 1)
add(wh, ev['drop'][0], 0.11, -0.25)
# landing: thud + bonk + dizzy twinkles
add(osc(sweep(95, 42, 0.3), 0.3) * env(0.3, 0.001, 0.09), ev['land'], 0.75, -0.25)
add(band(noise(0.12), 60, 900) * env(0.12, 0.001, 0.03), ev['land'], 0.35, -0.25)
add(osc(720, 0.05) * env(0.05, 0.0005, 0.018), ev['land'] + 0.003, 0.05 if DESERT else 0.12, -0.25)
if DESERT:
    # sand poof + grains pattering back down
    add(band(noise(0.35), 250, 2400) * env(0.35, 0.004, 0.11), ev['land'] + 0.01, 0.22, -0.25)
    for k in range(14):
        add(band(noise(0.02), 2500, 8000) * env(0.02, 0.0005, 0.006), ev['land'] + 0.08 + rs.random() * 0.5, 0.025, rs.uniform(-0.45, -0.05))
for k, m in enumerate([88, 85, 92]):
    add(bell(note(m), 0.5, 0.12), ev['land'] + 0.04 + k * 0.06, 0.035, -0.3 + k * 0.1)
# peel-out: rev + skid
pd = ev['peel'][1] - ev['peel'][0] + 0.12
rev = osc(sweep(260, 1300, pd), pd, 'saw') * env(pd, 0.01, 0.6)
add(band(rev, 200, 3000), ev['peel'][0], 0.07, -0.2)
add(band(noise(pd), 900, 5000) * env(pd, 0.01, 0.15), ev['peel'][0], 0.1, -0.2)
for st in ev['duckSteps']:
    if DESERT:
        pat = mix(band(noise(0.035), 900, 4200) * env(0.035, 0.001, 0.01), 0.4 * osc(sweep(1300, 800, 0.03), 0.03, 'tri') * env(0.03, 0.0005, 0.008))
        add(pat, st, 0.07, -0.1)
    else:
        pat = osc(sweep(1500, 900, 0.03), 0.03, 'tri') * env(0.03, 0.0005, 0.01)
        add(pat, st, 0.06, -0.1)
# take-off: boing + whoosh up
add(boing, ev['takeoff'], 0.13, 0.0)
wd = 0.5
add(moving_band(noise(wd), lambda u: 300 + 1500 * u, lambda u: 900 + 5000 * u) * env(wd, 0.06, 0.18), ev['takeoff'], 0.25, 0.0)

# --------------------------------------------------------------------- slow-motion: time stretches
sm0 = ev['apex'] - 0.55
smd = 1.25
st_ = tt(smd)
SW = (73.42, 110.0, 146.8) if DESERT else (55, 82.4, 110.2)
swell = (np.sin(2 * np.pi * SW[0] * st_) + 0.6 * np.sin(2 * np.pi * SW[1] * st_) + 0.3 * np.sin(2 * np.pi * SW[2] * st_))
shape = np.sin(np.pi * np.clip(st_ / smd, 0, 1)) ** 1.5
add(swell * shape, sm0, 0.12)
air = moving_band(noise(smd), lambda u: 2000 + 3000 * u, lambda u: 9000 + 4000 * u) * (np.clip(st_ / 0.55, 0, 1) ** 2) * np.exp(-np.maximum(0, st_ - 0.55) / 0.12)
add(air, sm0, 0.07)
for k, m in enumerate([81, 84, 86, 89] if DESERT else [81, 85, 88, 93]):
    add(bell(note(m), 1.4, 0.6, bright=1.3), ev['apex'] - 0.02 + k * 0.07, 0.05, -0.3 + k * 0.2)

# --------------------------------------------------------------------- the mount: text completes
add(osc(sweep(130, 60, 0.2), 0.2) * env(0.2, 0.001, 0.06), ev['mount'], 0.4)
for k, m in enumerate([50, 57, 62, 66, 69, 78] if DESERT else [57, 61, 64, 69, 76]):
    add(bell(note(m), 2.2, 1.1, bright=0.8), ev['mount'] + k * 0.012, 0.075 if DESERT else 0.085)
for k in range(9):
    add(osc(3200 + rs.random() * 3500, 0.12) * env(0.12, 0.002, 0.04), ev['mount'] + 0.02 + rs.random() * 0.35, 0.02, rs.uniform(-0.6, 0.6))
# "onward!" quack-quack
for k in range(2):
    qd = 0.13
    qk = osc(sweep(560, 430, qd), qd, 'saw') * env(qd, 0.004, 0.06, hold=0.03)
    qk = band(qk, 700, 1600, soft=0.15) + 0.4 * band(qk, 2000, 3200, soft=0.15)
    add(qk, ev['onward'] + 0.08 + k * 0.17, 0.32, 0.05)

# --------------------------------------------------------------------- the curtain
c0, c1 = ev['curtain']
cd = (c1 - c0) + 0.5
ct = tt(cd)
sw = moving_band(noise(cd), lambda u: 180 + 1600 * np.sin(np.pi * min(u * 1.3, 1)), lambda u: 900 + 6000 * np.sin(np.pi * min(u * 1.2, 1)))
sw *= np.sin(np.pi * np.clip(ct / cd, 0, 1)) ** 0.8 * (0.8 + 0.2 * np.sin(2 * np.pi * 24 * ct))
n_ = len(sw)
half = n_ // 2
add(sw[:half], c0, 0.15, -0.6)
add(sw[half:], c0 + half / SR, 0.15, 0.6)
# cards: glass tinks rising
for k, (tm, m) in enumerate(zip(ev['cards'], [81, 83, 85, 88, 90, 93])):
    add(bell(note(m), 1.2, 0.5, bright=1.4), tm, 0.06, -0.7 + k * 0.28)
# letterbox opens: sub whomp
wd = 1.2
add(osc(sweep(52, 38, wd), wd) * env(wd, 0.18, 0.4), ev['letterbox'], 0.22)

# stage bed: cool, airy D-major-7 pad
sd = DUR - 6.2
st2 = tt(sd)
pad2 = np.zeros_like(st2)
for k, m in enumerate([50, 57, 61, 66, 69, 73]):
    pad2 += np.sin(2 * np.pi * note(m) * st2 + k * 0.7) * (0.6 + 0.4 * np.sin(2 * np.pi * (0.11 + 0.02 * k) * st2))
pad2 = band(pad2, 90, 3000)
pad2 *= np.minimum(1, st2 / 1.5) * np.clip((sd - st2) / 0.6, 0, 1)
add(pad2 / 6, 6.2, 0.24)
# data packets docking at INDEX (soft ticks)
t_first = ev['packetDock']
k = 0
while True:
    tm = t_first + k * 0.34
    if tm > DUR - 0.5:
        break
    add(osc(1800, 0.03, 'tri') * env(0.03, 0.0005, 0.008), tm, 0.025, 0.55)
    k += 1

# --------------------------------------------------------------------- desert world extras (own RNG: nothing above changes)
if DESERT:
    rx = np.random.default_rng(11)
    dz = ev['desert']

    def xnoise(dur):
        return rx.standard_normal(int(dur * SR))

    def scr_pan(x):
        return float(np.clip((x / 1920) * 2 - 1, -1, 1))

    def add_moving(sig, t0, gain, pan_fn, win=0.2):
        """add with a pan that follows pan_fn(real time): 50%-overlapped Hann slices"""
        w = int(win * SR)
        h = w // 2
        hw = np.hanning(w + 1)[:-1]
        for s0 in range(-h, len(sig), h):
            a, b = max(0, s0), min(len(sig), s0 + w)
            if b <= a:
                continue
            seg = sig[a:b] * hw[a - s0:b - s0]
            add(seg, t0 + a / SR, gain, pan_fn(t0 + (s0 + h) / SR))

    # ---- 篝火: a small campfire far away (pans with the camp as the camera travels)
    track = dz['camp']['track']
    camp_pan = lambda t: float(np.interp(t, [p_['t'] for p_ in track], [p_['pan'] for p_ in track]))
    cw = dz['camp']['wipe']
    cdur = cw + 0.3
    tc_ = tt(cdur)
    roar_f = band(xnoise(cdur), 160, 800) * (0.65 + 0.35 * np.sin(2 * np.pi * 0.7 * tc_)) * np.minimum(1, tc_ / 0.8) * np.clip((cw - tc_) / 0.3, 0, 1)
    add_moving(roar_f, 0.0, 0.04, camp_pan)
    tcr = 0.25
    while tcr < cw - 0.05:
        if rx.random() < 0.8:
            cd_ = 0.006 + 0.01 * rx.random()
            cr = band(xnoise(cd_ + 0.01), 1400, 7000) * env(cd_ + 0.01, 0.0002, cd_ * 0.4)
            add(cr, tcr, 0.045 * (0.4 + 0.6 * rx.random()), camp_pan(tcr))
        else:
            pd_ = 0.03
            pop = band(xnoise(pd_), 500, 2600) * env(pd_, 0.0005, 0.007)
            add(pop, tcr, 0.055, camp_pan(tcr))
        tcr += rx.exponential(0.085)

    # ---- 沙狐: the sand fox
    fz = dz['fox']
    add(band(xnoise(0.45), 1200, 6000) * env(0.45, 0.1, 0.12), fz['peek'], 0.016, fz['pan'])
    add(bell(note(98), 0.5, 0.12, bright=1.2), fz['glint'] - 0.01, 0.012, fz['pan'])
    for k, (fa, fb) in enumerate(((1350, 1800), (1550, 1200))):
        yd = 0.075
        yp = osc(sweep(fa, fb, yd), yd, 'tri') * env(yd, 0.004, 0.025, hold=0.015)
        yp = band(yp, 900, 5200) + 0.25 * band(xnoise(yd), 2500, 6500) * env(yd, 0.002, 0.02)
        add(yp, fz['startle'] + 0.02 + k * 0.1, 0.045, fz['pan'])
    for p_ in [{'t': fz['hopLand'], 'pan': fz['pan']}] + fz['lands']:
        add(band(xnoise(0.05), 500, 3600) * env(0.05, 0.001, 0.014), p_['t'], 0.07, p_['pan'])
        add(band(xnoise(0.05), 500, 3600) * env(0.05, 0.001, 0.012), p_['t'] + 0.045, 0.045, p_['pan'])
    add(band(xnoise(0.08), 400, 3200) * env(0.08, 0.001, 0.02), fz['leap'], 0.06, fz['leapPan'])
    trd = 0.6
    trickle = band(xnoise(trd), 2500, 8000) * env(trd, 0.03, 0.2) * (0.5 + 0.5 * np.abs(np.sin(2 * np.pi * 23 * tt(trd))))
    add(trickle, fz['gone'] - 0.05, 0.02, fz['leapPan'] + 0.05)

    # ---- 沙 → 数据: sand torn off the hem, pages fluttering home, grains ticking onto the line
    sw_ = dz['sweep']
    for m in sw_['sand']:
        gd = 0.02 + 0.03 * rx.random()
        add(band(xnoise(gd), 2500, 9500) * env(gd, 0.001, gd * 0.35), m['ts'], 0.02, scr_pan(m['x0']) * 0.9)
    for m in sw_['pages']:
        fd = m['ta'] - m['ts']
        tf_ = tt(fd)
        ph0 = rx.random() * 6.28
        flut = band(xnoise(fd), 900, 5200) * np.abs(np.sin(2 * np.pi * m['flip'] * tf_ + ph0)) ** 3 * np.sin(np.pi * np.clip(tf_ / fd, 0, 1))
        x0_ = m['x0']
        add_moving(flut, m['ts'], 0.03, lambda t, ts=m['ts'], fd=fd, x0_=x0_: scr_pan(x0_ + (300 - x0_) * np.clip((t - ts) / fd, 0, 1)))
        add(band(xnoise(0.06), 1500, 6000) * env(0.06, 0.004, 0.02), m['ta'], 0.02, scr_pan(300))
    pent = [note(n_) for n_ in (86, 88, 90, 93, 95, 98)]
    for m in sw_['sand']:
        if not m['lands']:
            continue
        f_ = pent[int(rx.random() * len(pent))]
        tk = np.sin(2 * np.pi * f_ * tt(0.09)) * env(0.09, 0.0008, 0.028)
        add(tk, m['ta'], 0.011, scr_pan(m['tx']) * 0.85)

    # ---- 烽燧: the beacon behind each card catches fire as the flow line reaches it (far away: soft whump + crackle)
    for k, b_ in enumerate(ev.get('beacons', [])):
        bp = b_['pan'] * 0.8
        wd_ = 0.7
        add(osc(sweep(88, 44, wd_), wd_) * env(wd_, 0.004, 0.22), b_['t'], 0.05, bp)
        fd_ = 1.4
        tf_ = tt(fd_)
        add(band(xnoise(fd_), 220, 1600) * np.minimum(1, tf_ / 0.05) * np.exp(-tf_ / 0.4), b_['t'], 0.03, bp)
        tcr = b_['t'] + 0.02
        while tcr < b_['t'] + 0.9:
            cd_ = 0.006 + 0.01 * rx.random()
            add(band(xnoise(cd_ + 0.01), 1400, 7000) * env(cd_ + 0.01, 0.0002, cd_ * 0.4), tcr, 0.035 * (0.4 + 0.6 * rx.random()) * (1 - (tcr - b_['t']) / 0.9), bp)
            tcr += rx.exponential(0.05)

# --------------------------------------------------------------------- glue: small room reverb + master
ir_d = 1.1
irt = tt(ir_d)
ir = rs.standard_normal(len(irt)) * np.exp(-irt / (0.42 if DESERT else 0.28))
ir = band(ir, 200, 6000)
ir /= np.sqrt(np.sum(ir ** 2))
def conv(x):
    n = len(x) + len(ir)
    nf = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, nf) * np.fft.rfft(ir, nf), nf)[:len(x)]
Lw = L + 0.22 * conv(L)
Rw = R + 0.22 * conv(R[::-1])[::-1] * 0 + 0.22 * conv(R)
mix = np.stack([Lw, Rw], 1)
fade_out = np.clip((DUR - 0.25 - np.arange(N) / SR) / 0.5, 0, 1)
mix *= fade_out[:, None]
peak = np.max(np.abs(mix))
mix = np.tanh(mix / peak * 1.25) / np.tanh(1.25) * 0.89
pcm = (mix * 32767).astype('<i2')
with wave.open('public/sfx_desert.wav' if DESERT else 'public/sfx.wav', 'wb') as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print('sfx ok', DUR, 'peak', peak)
