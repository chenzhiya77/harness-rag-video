"""第 32 轮 · 贴背跟坠（m32='rider'）的临时声音：在 public/sfx_ch2_r32.wav 上只加 28.9–35.2 s（新时间）这一段，别处逐样本不变。

加的东西（按 ch2_concept/m32_rider.py 的鸟走）：
  - 风：带通噪声，响度跟鸟的速度（^1.6），速度越快越亮、越尖；快的时候带一点羽毛的颤（30–40 Hz 调制）；左右跟着鸟的滚转慢慢转
  - 穿过两层碎云：两声往外扫的 whoosh（新 29.8、30.47 s）
  - 张半翅刹车：一声闷的「噗」（低频 + 噪声），风同时掉下去（新约 31.75 s）
  - 落叶前风几乎没了，张翅时几下软的扇翅（新约 34.05–34.4 s），原来落叶那一声（34.5 s）不动
输出 public/sfx_ch2_r32_rider.wav（Ch2Animatic32 的 m32='rider' 时用它）。
"""
import os, json, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PUB = os.path.join(HERE, '..', 'public')
SR = 48000
W0, W1 = 28.9, 35.2                                                          # the window (new time) this script touches
rng = np.random.default_rng(3207)

WAV = os.environ.get('SFX_PUB', PUB)                     # r33: the wav chain can run in another folder
with wave.open(os.path.join(WAV, 'sfx_ch2_r32.wav')) as w:
    assert w.getframerate() == SR and w.getnchannels() == 2 and w.getsampwidth() == 2
    base = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, 2).astype(np.float64) / 32768.0
TM = json.load(open(os.path.join(HERE, '..', 'src', 'ch2r32', 'timemap.json'), encoding='utf-8'))['knots']
kn = np.array(TM, float)
new2old = lambda t: np.interp(t, kn[:, 0], kn[:, 1])
R = json.load(open(os.path.join(PUB, 'ch2final', 'cloud', 'm32_rider.json'), encoding='utf-8'))
bird = np.array(R['bird'], float); told = 30.0 + np.arange(len(bird)) / 60.0
Pb = bird[:, :3] * 0.39
spd_old = np.linalg.norm(np.gradient(Pb, 1 / 60.0, axis=0), axis=1)
up = bird[:, 6:9]; roll_old = np.degrees(np.unwrap(np.arctan2(up[:, 0], up[:, 2])))

n = int(round((W1 - W0) * SR)); tn = W0 + np.arange(n) / SR; to = new2old(tn)
spd = np.interp(to, told, spd_old); roll = np.interp(to, told, roll_old)
fade = np.clip((tn - W0) / 0.12, 0, 1) * np.clip((W1 - tn) / 0.25, 0, 1)


def band(x, lo, hi):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.clip((f - lo * 0.7) / (lo * 0.3), 0, 1) * np.clip((hi * 1.3 - f) / (hi * 0.3), 0, 1)
    return np.fft.irfft(X * g, len(x))


def norm(x): return x / (np.max(np.abs(x)) + 1e-12)


# 1. the wind of the dive: louder and brighter with speed, a feather flutter at speed, panned with the roll
v = np.clip(spd / 120.0, 0, 1.15)
lo_b = norm(band(rng.standard_normal(n), 120, 900)); hi_b = norm(band(rng.standard_normal(n), 900, 5200)); air = norm(band(rng.standard_normal(n), 3000, 9000))
flut = 1 + 0.35 * np.clip((v - 0.6) / 0.4, 0, 1) * np.sin(2 * np.pi * (30 + 10 * v) * tn + 2 * np.sin(2 * np.pi * 0.7 * tn))
wind = (lo_b * (0.55 + 0.25 * v) + hi_b * (0.15 + 0.85 * v ** 1.5) + air * 0.25 * v ** 3) * flut * (0.25 + 0.75 * v ** 1.3) * 0.45
pan = 0.35 * np.sin(np.radians(roll - 179.0) * 1.2)                          # the roll swings the wind across

# 2. two layers of broken cloud rushing past
def whoosh(dur, f0, f1, peak=0.45, sharp=4.0):
    m = int(dur * SR); u = np.arange(m) / m
    y = np.zeros(m); seg = 6
    for k in range(seg):                                                       # a crude moving band: crossfaded fixed bands
        a, b = int(k * m / seg), int((k + 1) * m / seg)
        fc = f0 + (f1 - f0) * (k + 0.5) / seg
        yk = norm(band(rng.standard_normal(m), fc * 0.5, fc * 2.2))
        wk = np.clip(1 - np.abs(np.arange(m) - (a + b) / 2) / (m / seg), 0, 1)
        y += yk * wk
    shape = np.where(u < peak, np.sin(np.pi / 2 * u / peak) ** 2, np.exp(-(u - peak) / (1 - peak) * sharp))
    return y * shape


def place(dst_l, dst_r, sig, t, gain, p):
    i = int(round((t - W0) * SR)); j = min(n, i + len(sig))
    if j <= i or i < 0: return
    dst_l[i:j] += sig[:j - i] * gain * (1 - p) / 2 * 2; dst_r[i:j] += sig[:j - i] * gain * (1 + p) / 2 * 2


L = wind * (1 - pan) / 2 * 2; Rr = wind * (1 + pan) / 2 * 2
for t_new, p in ((29.80, -0.3), (30.47, 0.3)):
    place(L, Rr, whoosh(0.55, 600, 3200, peak=0.4, sharp=5.0), t_new - 0.25, 0.30, p)
# 3. the air brake: the wings snap open -- a soft low "whomp" and a burst of air
t_brk = 29.0 + (33.15 - 30.1) * (3.0 / 3.3)
mb = int(0.5 * SR); ub = np.arange(mb) / SR
whomp = np.sin(2 * np.pi * (95 - 40 * ub / 0.5) * ub) * np.exp(-ub / 0.09) + 0.6 * norm(band(rng.standard_normal(mb), 200, 1800)) * np.exp(-ub / 0.06)
place(L, Rr, whomp, t_brk, 0.35, 0.0)
# 4. the flare: a few soft wingbeats just before the landing (the original landing at 34.5 s stays)
for k, t_new in enumerate((34.05, 34.19, 34.31)):
    mf = int(0.16 * SR); uf = np.arange(mf) / SR
    fwp = norm(band(rng.standard_normal(mf), 250, 2400)) * np.sin(np.pi * np.clip(uf / 0.16, 0, 1)) ** 2
    place(L, Rr, fwp, t_new, 0.18 * (1 - 0.2 * k), 0.1 * (-1) ** k)

lay = np.stack([L, Rr], -1) * fade[:, None]
out = base.copy(); i0 = int(round(W0 * SR))
out[i0:i0 + n] += lay
peak = np.max(np.abs(out[i0:i0 + n]))
if peak > 0.98:                                                                 # soft-limit only inside the window
    seg = out[i0:i0 + n]; out[i0:i0 + n] = np.tanh(seg / peak * 1.2) / np.tanh(1.2) * 0.98
pcm = np.clip(np.round(out * 32768), -32768, 32767).astype(np.int16)
p_out = os.path.join(WAV, 'sfx_ch2_r32_rider.wav')
with wave.open(p_out, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
same = np.array_equal(np.round(base[:i0] * 32768).astype(np.int16), pcm[:i0]) and np.array_equal(np.round(base[i0 + n:] * 32768).astype(np.int16), pcm[i0 + n:])
rms = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)
print('wrote', p_out, 'outside the window unchanged:', same)
for a, b, lab in ((29.0, 29.6, 'exit'), (30.8, 31.6, 'dive'), (31.7, 32.1, 'brake'), (33.6, 34.0, 'before landing')):
    ia, ib = int(a * SR), int(b * SR)
    print(f'{lab:15s} {a:.1f}-{b:.1f}s  before {rms(base[ia:ib]):6.1f} dB  after {rms(out[ia:ib]):6.1f} dB')
