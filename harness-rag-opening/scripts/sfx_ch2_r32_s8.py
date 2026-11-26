"""第 32 轮第 11 步 · S8 掠月的力量（Ch2Animatic32 的 s8）的临时声音：在 public/sfx_ch2_r32_rider.wav 上只加 41.3–45.3 s（新时间）这一段，
别处逐样本不变。时间按第 11 步的时间表（src/ch2r32/timemap.json）从旧时间换过来：

  - 起跳（叶子回弹，旧 45.556 s）：叶子弹回的一声闷「嘣」、翅膀往下猛扇的「呼」、甩起来的水珠（十几下很短的高频「嗒」）、往上冲的 whoosh
  - 俯冲：一道越来越尖、越来越响的风（加速），碰水前 0.12 s 压低（底下的声音也压 8 dB），碰水那一刻断掉
  - 入水（旧 49.488 s，停 3 帧的那一下）：一声脆的「啪」、低沉的「轰」、往下沉的次低频，水花的「哗」（0.6 s 落完）
输出 public/sfx_ch2_r32_s8.wav（Ch2Animatic32 的 s8 开着时用它）。
用法（在 harness-rag-opening/ 下，要先有 public/sfx_ch2_r32_rider.wav）：python scripts/sfx_ch2_r32_s8.py
"""
import os, json, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PUB = os.path.join(HERE, '..', 'public')
SR = 48000
W0, W1 = 41.3, 45.3
rng = np.random.default_rng(3211)

WAV = os.environ.get('SFX_PUB', PUB)                     # r33: the wav chain can run in another folder
with wave.open(os.path.join(WAV, 'sfx_ch2_r32_rider.wav')) as w:
    assert w.getframerate() == SR and w.getnchannels() == 2 and w.getsampwidth() == 2
    base = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, 2).astype(np.float64) / 32768.0
kn = np.array(json.load(open(os.path.join(HERE, '..', 'src', 'ch2r32', 'timemap.json'), encoding='utf-8'))['knots'], float)
old2new = lambda T: float(np.interp(T, kn[:, 1], kn[:, 0]))
T_REL, T_HIT = old2new(45.556), old2new(49.488)

n = int(round((W1 - W0) * SR)); tn = W0 + np.arange(n) / SR
fade = np.clip((tn - W0) / 0.05, 0, 1) * np.clip((W1 - tn) / 0.2, 0, 1)


def band(x, lo, hi):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.clip((f - lo * 0.7) / (lo * 0.3), 0, 1) * np.clip((hi * 1.3 - f) / (hi * 0.3), 0, 1)
    return np.fft.irfft(X * g, len(x))


def norm(x): return x / (np.max(np.abs(x)) + 1e-12)


L = np.zeros(n); Rr = np.zeros(n)


def place(sig, t, gain, p=0.0):
    i = int(round((t - W0) * SR)); j = min(n, i + len(sig))
    if j <= i or i < 0: return
    L[i:j] += sig[:j - i] * gain * (1 - p); Rr[i:j] += sig[:j - i] * gain * (1 + p)


def env_t(dur): m = int(dur * SR); return np.arange(m) / SR


# 1. the release: the leaf snaps back, the wings beat down, the water flicks off, the rush up
u = env_t(0.35)
place(np.sin(2 * np.pi * (115 - 55 * u / 0.35) * u) * np.exp(-u / 0.055) + 0.7 * norm(band(rng.standard_normal(len(u)), 150, 1400)) * np.exp(-u / 0.025), T_REL, 0.40)
u = env_t(0.16)
place(norm(band(rng.standard_normal(len(u)), 280, 2600)) * np.sin(np.pi * np.clip(u / 0.16, 0, 1)) ** 2, T_REL + 0.03, 0.26)
for k in range(14):
    u = env_t(0.012); tk = T_REL + 0.02 + 0.40 * rng.random() ** 1.6
    place(norm(band(rng.standard_normal(len(u)), 3500, 9500)) * np.exp(-u / 0.003), tk, 0.10 * (1 - 0.5 * (tk - T_REL) / 0.42), 0.6 * (rng.random() - 0.5))


def whoosh(dur, f0, f1, peak=0.4, sharp=4.0, seg=8):
    m = int(dur * SR); uu = np.arange(m) / m; y = np.zeros(m)
    for k in range(seg):
        fc = f0 + (f1 - f0) * (k + 0.5) / seg
        wk = np.clip(1 - np.abs(np.arange(m) - (k + 0.5) * m / seg) / (m / seg), 0, 1)
        y += norm(band(rng.standard_normal(m), fc * 0.5, fc * 2.2)) * wk
    return y * np.where(uu < peak, np.sin(np.pi / 2 * uu / peak) ** 2, np.exp(-(uu - peak) / (1 - peak) * sharp))


place(whoosh(0.55, 500, 2600, peak=0.25, sharp=4.5), T_REL + 0.03, 0.22)
# 2. the dive: wind that builds (brighter and louder as it speeds up) and is cut at the contact; the bed dips just before it
d0 = T_HIT - 0.95; m = int((T_HIT - d0) * SR); uu = np.arange(m) / m
rise = np.zeros(m); seg = 10
for k in range(seg):
    fc = 450 * (9.0 ** ((k + 0.5) / seg))
    wk = np.clip(1 - np.abs(np.arange(m) - (k + 0.5) * m / seg) / (m / seg), 0, 1)
    rise += norm(band(rng.standard_normal(m), fc * 0.5, fc * 2.0)) * wk
place(rise * (uu ** 2.2) * (1 - np.clip((uu - 0.985) / 0.015, 0, 1)), d0, 0.34)
duck = 1 - 0.6 * np.clip((tn - (T_HIT - 0.12)) / 0.10, 0, 1) * (tn < T_HIT)          # -8 dB just before the hit
# 3. the hit: a crack, a boom, a sub drop, the splash (with the drops falling back)
u = env_t(0.012); place(norm(rng.standard_normal(len(u))) * np.exp(-u / 0.0025), T_HIT, 0.55)
u = env_t(0.9); place(np.sin(2 * np.pi * (72 - 38 * np.clip(u / 0.6, 0, 1)) * u) * np.exp(-u / 0.19), T_HIT, 0.62)
u = env_t(1.2); place(np.sin(2 * np.pi * 41 * u) * np.exp(-u / 0.42) * np.clip(u / 0.02, 0, 1), T_HIT, 0.30)
u = env_t(0.9)
spl = norm(band(rng.standard_normal(len(u)), 380, 7500)) * np.clip(u / 0.008, 0, 1) * (np.exp(-u / 0.30) + 0.35 * np.exp(-((u - 0.30) / 0.12) ** 2))
place(spl, T_HIT, 0.34)

lay = np.stack([L, Rr], -1) * fade[:, None]
out = base.copy(); i0 = int(round(W0 * SR))
out[i0:i0 + n] = out[i0:i0 + n] * duck[:, None] + lay
peak = np.max(np.abs(out[i0:i0 + n]))
if peak > 0.98:
    seg_ = out[i0:i0 + n]; out[i0:i0 + n] = np.tanh(seg_ / peak * 1.2) / np.tanh(1.2) * 0.98
pcm = np.clip(np.round(out * 32768), -32768, 32767).astype(np.int16)
p_out = os.path.join(WAV, 'sfx_ch2_r32_s8.wav')
with wave.open(p_out, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
same = np.array_equal(np.round(base[:i0] * 32768).astype(np.int16), pcm[:i0]) and np.array_equal(np.round(base[i0 + n:] * 32768).astype(np.int16), pcm[i0 + n:])
rms = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)
print('wrote', p_out, f'(release {T_REL:.3f} s, hit {T_HIT:.3f} s); outside {W0}-{W1} s unchanged:', same)
for a, b, lab in ((T_REL - 0.02, T_REL + 0.25, 'release'), (T_HIT - 0.5, T_HIT - 0.12, 'dive'), (T_HIT - 0.1, T_HIT, 'before hit'), (T_HIT, T_HIT + 0.3, 'hit')):
    ia, ib = int(a * SR), int(b * SR)
    print(f'{lab:11s} {a:.2f}-{b:.2f}s  before {rms(base[ia:ib]):6.1f} dB  after {rms(out[ia:ib]):6.1f} dB')
