"""第 33 轮第 4 步 · S2 问题成星（Ch2Animatic32 的 s2）的临时声音：在 sfx_ch2_r32_s8.wav 上只加新时间 6.45–11.2 s 这一段，别处逐样本不变。
时间都从 public/ch2final/s2/s2.json 来（m33_s2.py：点火、起飞、字被超过 / 落位、蚀），声像按画面上的位置：

  - 点火（T_IGN）：问号的点「叮」地一亮；起飞（6.66–6.80 s，镜头被甩开、震一下）：一记很低的闷响 + 往上冲的风
  - 字从镜头边掠过（每个字离镜头最近的那一刻）：一声很短的「嗖」，越近越响，声像在它出画的那一边
  - 字落进环里（T_HOME，13 个）：问题的旋律（sfx_ch2.py 的 MEL），一个字一个音，声像跟着环上那一格
  - 贴身高速：低的一层「隆隆」跟着镜头的抖（8.5–9.3 s 停），高的一层风跟着镜头速度
  - 星系从左下进画（约 8.7 s）：一道慢慢起来的高频的亮；蚀（T_ECL0–T_ECL1）：底下的风压低；钻石环（T_ECL1）：两声高的钟（原来在旧 10.24 s，挪到新的蚀）
原来那份合成里 S2 的旋律、星系的亮、钻石环的钟由 sfx_ch2_r32.py 在 S2=1 时置零（随机数照抽，不连带别处）。
用法（在 harness-rag-opening/ 下）：python scripts/sfx_ch2_r32_build.py（新的 S2 是默认）；单跑这一道：python scripts/sfx_ch2_r32_s2.py
（SFX_PUB=某个目录：读写那里的 wav，不动 public/）
"""
import os, json, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PUB = os.path.join(HERE, '..', 'public')
WAV = os.environ.get('SFX_PUB', PUB)
SR = 48000
W0, W1 = 6.45, 11.2
rng = np.random.default_rng(3311)

with wave.open(os.path.join(WAV, 'sfx_ch2_r32_s8.wav')) as w:
    assert w.getframerate() == SR and w.getnchannels() == 2 and w.getsampwidth() == 2
    base = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, 2).astype(np.float64) / 32768.0
J = json.load(open(os.path.join(PUB, 'ch2final', 's2', 's2.json'), encoding='utf-8'))
K = J['keys']; ROWS = J['rows']; T0, HZ = J['t0'], J['hz']
MEL = [74, 77, 81, 84, 81, 77, 79, 81, 84, 86, 89, 86, 84]                 # scripts/sfx_ch2.py: the question's melody

n = int(round((W1 - W0) * SR)); tn = W0 + np.arange(n) / SR
fade = np.clip((tn - W0) / 0.05, 0, 1) * np.clip((W1 - tn) / 0.2, 0, 1)
note = lambda m: 440.0 * 2 ** ((m - 69) / 12)
sstep = lambda a, b, x: (lambda u: u * u * (3 - 2 * u))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))


def band(x, lo, hi):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.clip((f - lo * 0.7) / (lo * 0.3), 0, 1) * np.clip((hi * 1.3 - f) / (hi * 0.3), 0, 1)
    return np.fft.irfft(X * g, len(x))


def norm(x): return x / (np.max(np.abs(x)) + 1e-12)
def tt(d): return np.arange(int(d * SR)) / SR


L = np.zeros(n); Rr = np.zeros(n)


def place(sig, t, gain, p=0.0):
    i = int(round((t - W0) * SR)); j = min(n, i + len(sig))
    if j <= i or i < 0: return
    L[i:j] += sig[:j - i] * gain * (1 - p); Rr[i:j] += sig[:j - i] * gain * (1 + p)


def bell(f, dur, d, bright=1.0):
    t = tt(dur)
    s = np.sin(2 * np.pi * f * t) + 0.32 * bright * np.sin(2 * np.pi * f * 2.0 * t) * np.exp(-t / (d * 0.5)) + 0.12 * bright * np.sin(2 * np.pi * f * 4.2 * t) * np.exp(-t / (d * 0.25))
    return s * np.minimum(1, t / 0.001) * np.exp(-t / d)


def whoosh(dur, f0, f1, peak=0.4, sharp=4.0, seg=8):
    m = int(dur * SR); uu = np.arange(m) / m; y = np.zeros(m)
    for k in range(seg):
        fc = f0 + (f1 - f0) * (k + 0.5) / seg
        wk = np.clip(1 - np.abs(np.arange(m) - (k + 0.5) * m / seg) / (m / seg), 0, 1)
        y += norm(band(rng.standard_normal(m), fc * 0.5, fc * 2.2)) * wk
    return y * np.where(uu < peak, np.sin(np.pi / 2 * uu / peak) ** 2, np.exp(-(uu - peak) / (1 - peak) * sharp))


def row(t):
    return ROWS[int(min(max(round((t - T0) * HZ), 0), len(ROWS) - 1))]


def screen(r, X):
    d = np.asarray(X) - np.asarray(r['C']); z = d @ np.asarray(r['f'])
    return 960 + r['F'] * (d @ np.asarray(r['r'])) / z, 540 - r['F'] * (d @ np.asarray(r['u'])) / z, z


pan_of = lambda x: float(np.clip((x - 960) / 960, -1, 1)) * 0.7

# 1. the dot ignites, the planet launches (the lens is flung back and jolted at ~6.68 s)
T_IGN, T_LAUNCH = K['T_IGN'], K['T_LAUNCH']
place(bell(note(98), 0.9, 0.35, 0.6), T_IGN, 0.016, 0.0)
u = tt(1.1); place(np.sin(2 * np.pi * (52 - 22 * np.clip(u / 0.5, 0, 1)) * u) * np.exp(-u / 0.22) * np.minimum(1, u / 0.01), 6.665, 0.34)
place(whoosh(0.42, 300, 2600, peak=0.55, sharp=5.0), T_IGN + 0.02, 0.14, -0.1)

# 2. each word past the lens (at its nearest, while on screen): a short 'fft', louder the nearer, panned to its side
for k in range(13):
    best = None
    for i, r in enumerate(ROWS):
        if not (6.75 <= r['t'] <= 8.1): continue
        x, y, z = screen(r, r['g'][5 * k:5 * k + 3])
        if z > 0.05 and -300 < x < 2220 and -300 < y < 1380 and r['g'][5 * k + 4] > 0.05 and (best is None or z < best[0]): best = (z, r['t'], x)
    if best is None: continue
    z, t_k, x = best
    place(whoosh(0.20, 1400, 5200, peak=0.5, sharp=5.0), t_k - 0.10, 0.05 * min(1.0, 0.55 / z), pan_of(x))

# 3. the words land in the ring: the question's melody, one note a word, panned with its slot
homes = sorted((th, k) for k, th in enumerate(K['T_HOME']))
for j, (th, k) in enumerate(homes):
    r = row(th); x, _, _ = screen(r, r['g'][5 * k:5 * k + 3])
    place(bell(note(MEL[j] + 12), 0.7, 0.22, 0.7), th, 0.020, pan_of(x))

# 4. the speed: a low rumble with the lens's shake (gone 8.5-9.3 s), a high rush with the lens's speed (hushed for the eclipse)
v = np.array([np.linalg.norm(np.asarray(ROWS[min(i + 1, len(ROWS) - 1)]['C']) - np.asarray(ROWS[i]['C'])) * HZ for i in range(len(ROWS))])
vt = np.interp(tn, [r['t'] for r in ROWS], v)
rum = norm(band(rng.standard_normal(n), 35, 160)) * (0.6 + 0.4 * np.sin(2 * np.pi * 9.7 * tn))
place(rum * sstep(6.70, 6.95, tn) * (1 - sstep(8.5, 9.3, tn)) * np.clip(vt / 14.0, 0, 1.2), W0, 0.10)
rush = norm(band(rng.standard_normal(n), 900, 6500))
T_E0, T_E1 = K['T_ECL0'], K['T_ECL1']
hush = 1 - 0.75 * (sstep(T_E0 - 0.15, T_E0 + 0.05, tn) - sstep(T_E1, T_E1 + 0.25, tn))
place(rush * np.clip(vt / 22.0, 0, 1) ** 1.5 * sstep(6.66, 6.9, tn) * hush * (1 - sstep(10.6, 11.15, tn)), W0, 0.045)

# 5. the galaxy comes in from the lower left (~8.7 s): a slow bright swell; 6. the diamond ring (moved from old 10.24 s to the new contact)
d = 1.4; u = tt(d)
place(norm(band(rng.standard_normal(len(u)), 3000, 10000)) * np.clip(u / 1.0, 0, 1) ** 2 * np.clip((d - u) / 0.35, 0, 1), 8.65, 0.022, -0.45)
place(bell(note(98), 2.0, 0.9, 1.4), T_E1, 0.035, 0.35)
place(bell(note(105), 1.6, 0.6, 1.0), T_E1 + 0.03, 0.018, 0.35)
u = tt(1.2); place(norm(band(rng.standard_normal(len(u)), 5000, 12000)) * np.minimum(1, u / 0.01) * np.exp(-u / 0.35), T_E1, 0.02, 0.35)

lay = np.stack([L, Rr], -1) * fade[:, None]
out = base.copy(); i0 = int(round(W0 * SR))
duck = 1 - 0.35 * (sstep(T_E0 - 0.15, T_E0 + 0.05, tn) - sstep(T_E1, T_E1 + 0.25, tn))      # the bed dips for the eclipse too
out[i0:i0 + n] = out[i0:i0 + n] * duck[:, None] + lay
peak = np.max(np.abs(out[i0:i0 + n]))
if peak > 0.98:
    seg_ = out[i0:i0 + n]; out[i0:i0 + n] = np.tanh(seg_ / peak * 1.2) / np.tanh(1.2) * 0.98
pcm = np.clip(np.round(out * 32768), -32768, 32767).astype(np.int16)
p_out = os.path.join(WAV, 'sfx_ch2_r32_s2.wav')
with wave.open(p_out, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
same = np.array_equal(np.round(base[:i0] * 32768).astype(np.int16), pcm[:i0]) and np.array_equal(np.round(base[i0 + n:] * 32768).astype(np.int16), pcm[i0 + n:])
rms = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)
print('wrote', p_out, f'(ignite {T_IGN}, homes {homes[0][0]:.3f}-{homes[-1][0]:.3f}, eclipse {T_E0:.3f}-{T_E1:.3f}); outside {W0}-{W1} s unchanged:', same)
for a, b, lab in ((6.6, 6.95, 'launch'), (6.95, 7.5, 'passes'), (7.34, 8.1, 'landings'), (8.6, 9.6, 'galaxy in'), (T_E0, T_E1, 'eclipse'), (T_E1, T_E1 + 0.4, 'diamond')):
    ia, ib = int(a * SR), int(b * SR)
    print(f'{lab:10s} {a:.2f}-{b:.2f}s  before {rms(base[ia:ib]):6.1f} dB  after {rms(out[ia:ib]):6.1f} dB')
