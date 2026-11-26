"""第 32 轮收尾 · 声音的最后一道：在 public/sfx_ch2_r32_s8.wav（底 + S6 贴背 + S8 加力量）上加三样，再整条做响度 → public/sfx_ch2_r32_final.wav
（Ch2Animatic32 默认用它）。时间都按 src/ch2r32/timemap.json 从旧章节时间换成新时间。

  - S9 读页（reads）：马灯的光带扫过页面是一道很轻的擦弦；答案那几行亮起来时一个空的五度（A–D–A，大小调都不冲）慢慢起来；
    「莫贺延碛」每浮起一个字一声细的高音（声像从页那边往孔那边走），每到孔里一下远处的磬（不协和的泛音，过一道低通——还在水下）
  - 两处真的静（−40 dB，提案 §5.4）：S8 过月亮的顶点（新 42.58–42.88 s），S10 破水前（旧 59.2 s 前 0.3 s）；破水那一下照旧在静之后炸开
  - 响度：整条 −16 LUFS（ffmpeg 的 ebur128 量），真峰值压在 −1.5 dBTP 以下（只压峰，不动别处）；打印最响、最静的 1 s 差多少（目标 ≥ 18 dB）
用法（在 harness-rag-opening/ 下）：python scripts/sfx_ch2_r32_build.py 一条龙；或者单跑这一道：python scripts/sfx_ch2_r32_final.py
"""
import os, json, wave, subprocess, re
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PUB = os.path.join(HERE, '..', 'public')
SR = 48000
rng = np.random.default_rng(3241)
WAV = os.environ.get('SFX_PUB', PUB)                     # r33: the wav chain can run in another folder; S2=1 adds the S2 layer
with wave.open(os.path.join(WAV, 'sfx_ch2_r32_s2.wav' if os.environ.get('S2', '1') != '0' else 'sfx_ch2_r32_s8.wav')) as w:
    assert w.getframerate() == SR and w.getnchannels() == 2 and w.getsampwidth() == 2
    mix = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, 2).astype(np.float64) / 32768.0
n = len(mix); TN = np.arange(n) / SR
kn = np.array(json.load(open(os.path.join(HERE, '..', 'src', 'ch2r32', 'timemap.json'), encoding='utf-8'))['knots'], float)
new_of = lambda T: float(np.interp(T, kn[:, 1], kn[:, 0]))


def band(x, lo, hi):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.clip((f - lo * 0.7) / (lo * 0.3), 0, 1) * np.clip((hi * 1.3 - f) / (hi * 0.3), 0, 1)
    return np.fft.irfft(X * g, len(x))


def lowpass(x, hi):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); return np.fft.irfft(X * np.clip((hi * 1.4 - f) / (hi * 0.4), 0, 1), len(x))


def norm(x): return x / (np.max(np.abs(x)) + 1e-12)


note = lambda m: 440.0 * 2 ** ((m - 69) / 12)
sstep = lambda a, b, x: (lambda u: u * u * (3 - 2 * u))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
tt = lambda d: np.arange(int(d * SR)) / SR
lay = np.zeros((n, 2))


def add(sig, t, gain, pan=0.0):
    i = int(round(t * SR)); j = min(n, i + len(sig))
    if j <= i or i < 0: return
    lay[i:j, 0] += sig[:j - i] * gain * (1 - pan); lay[i:j, 1] += sig[:j - i] * gain * (1 + pan)


# ---------------------------------------------------------------- S9 the read (src/ch2r32/reads.ts: sweep 53.95-54.75, lit 54.6-55.0, glyphs from 55.0 every 0.12, lift 0.15 + fly 0.9)
a, b = new_of(53.95), new_of(54.75); d = b - a + 0.5; u = tt(d)
f0 = note(69) * 2 ** (2 * np.clip(u / (b - a), 0, 1) / 12)                     # A4 rising two semitones over the sweep
ph = 2 * np.pi * np.cumsum(f0) / SR
bow = sum(np.sin(k * ph) / k for k in range(1, 7)) * 0.6 + 0.5 * norm(band(rng.standard_normal(len(u)), 900, 3200))
envb = np.minimum(1, u / 0.15) * np.clip((d - u) / 0.45, 0, 1)
add(lowpass(bow * envb, 3200), a, 0.045, 0.25)
a2 = new_of(54.6); d2 = 2.2; u2 = tt(d2)
fifth = sum(np.sin(2 * np.pi * note(m) * u2 + k) for k, m in enumerate((57, 62, 69))) / 3
add(lowpass(fifth * np.minimum(1, u2 / 0.45) * np.exp(-np.maximum(0, u2 - 0.6) / 0.9), 2400), a2, 0.05, 0.1)
for k in range(4):
    t_lift, t_arr = new_of(55.0 + 0.12 * k), new_of(55.0 + 0.12 * k + 1.05)
    us = tt(0.5); sh = np.sin(2 * np.pi * note(93 + [0, 2, 5, 7][k]) * us) * np.exp(-us / 0.18) + 0.35 * norm(band(rng.standard_normal(len(us)), 4000, 9000)) * np.exp(-us / 0.08)
    add(lowpass(sh, 6000), t_lift, 0.022, 0.35 - 0.05 * k)
    df = t_arr - t_lift; uf = tt(df); fly = norm(band(rng.standard_normal(len(uf)), 1200, 4200)) * np.sin(np.pi * np.clip(uf / df, 0, 1)) ** 1.5
    pans = 0.35 - 0.7 * np.clip(uf / df, 0, 1)
    i = int(round(t_lift * SR)); j = min(n, i + len(uf))
    lay[i:j, 0] += (lowpass(fly, 4000) * 0.012 * (1 - pans))[:j - i]; lay[i:j, 1] += (lowpass(fly, 4000) * 0.012 * (1 + pans))[:j - i]
    uq = tt(2.4); fq = note(62)                                                   # 磬: inharmonic partials, far away (low-passed: still under water)
    qing = sum(amp * np.sin(2 * np.pi * fq * r * uq) * np.exp(-uq / dec) for r, amp, dec in ((1.0, 1.0, 1.1), (2.76, 0.55, 0.6), (5.40, 0.3, 0.35), (8.93, 0.15, 0.2)))
    add(lowpass(qing * np.minimum(1, uq / 0.004), 2500), t_arr, 0.045 if k < 3 else 0.075, -0.35)

# ---------------------------------------------------------------- two true silences (-40 dB): the apex over the moon, the breath before the breach
duck = np.ones(n); FLOOR = 0.01
for a_, b_, r1, r2 in ((42.58, 42.88, 0.04, 0.12), (new_of(59.2) - 0.30, new_of(59.2) - 0.015, 0.05, 0.015)):
    w_ = sstep(a_ - r1, a_, TN) - sstep(b_, b_ + r2, TN); duck *= 1 - (1 - FLOOR) * w_
out = (mix + lay) * duck[:, None]


# ---------------------------------------------------------------- loudness: -16 LUFS integrated, true peak <= -1.5 dBTP
def write(x, p):
    pcm = np.clip(np.round(x * 32768), -32768, 32767).astype(np.int16)
    with wave.open(p, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


def measure(p):
    r = subprocess.run(['ffmpeg', '-nostats', '-hide_banner', '-i', p, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    I = float(re.findall(r'I:\s+(-?[0-9.]+) LUFS', r)[-1]); TP = float(re.findall(r'Peak:\s+(-?[0-9.]+) dBFS', r)[-1]); LRA = float(re.findall(r'LRA:\s+(-?[0-9.]+) LU', r)[-1])
    return I, TP, LRA


p_out = os.path.join(WAV, 'sfx_ch2_r32_final.wav'); tmp = os.path.join(WAV, '_sfx_tmp.wav')
write(out / max(1.0, np.max(np.abs(out)) / 0.98), tmp); I0, TP0, _ = measure(tmp)
x = out / max(1.0, np.max(np.abs(out)) / 0.98) * 10 ** ((-16.0 - I0) / 20)
for _ in range(4):
    lim = 10 ** (-1.8 / 20)                                                       # soft-knee peak limiter on the samples (the true peak lands ~0.3 dB above)
    over = np.abs(x) > lim * 0.85
    if over.any():
        k_ = lim * 0.85; y_ = np.abs(x[over]); x[over] = np.sign(x[over]) * (k_ + (lim - k_) * np.tanh((y_ - k_) / (lim - k_)))
    write(x, tmp); I1, TP1, LRA1 = measure(tmp)
    if abs(I1 + 16.0) < 0.15 and TP1 <= -1.5: break
    x = x * 10 ** ((-16.0 - I1) / 20)
os.replace(tmp, p_out)
I1, TP1, LRA1 = measure(p_out)
# the loudest / quietest second (RMS of 1 s windows every 0.1 s, the fades at the ends left out)
xm = x.mean(1); win = SR; hop = SR // 10
rms = np.array([np.sqrt(np.mean(xm[i:i + win] ** 2)) for i in range(int(0.5 * SR), n - win - SR, hop)])
db = 20 * np.log10(rms + 1e-9); il, iq = int(np.argmax(db)), int(np.argmin(db))
print(f'wrote {p_out}: {I1:.1f} LUFS, true peak {TP1:.1f} dBTP, LRA {LRA1:.1f} LU')
print(f'  loudest 1 s at {0.5 + il * 0.1:.1f} s ({db[il]:.1f} dBFS), quietest at {0.5 + iq * 0.1:.1f} s ({db[iq]:.1f} dBFS): {db[il] - db[iq]:.1f} dB apart (target >= 18)')
print(f'  silences: apex 42.58-42.88 s, before the breach {new_of(59.2) - 0.30:.2f}-{new_of(59.2) - 0.015:.2f} s; S9 sweep {a:.2f}-{b:.2f} s, pearl {new_of(56.05):.2f}-{new_of(56.41):.2f} s')
