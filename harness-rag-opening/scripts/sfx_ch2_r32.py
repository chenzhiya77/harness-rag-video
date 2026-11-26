"""第 32 轮 · 重排 animatic（Ch2Animatic32，约 73 s）的临时声音。

还是 scripts/sfx_ch2.py 那份合成、同一份 out/events_ch2.json（旧章节时间 0–68 s），按 src/ch2r32/timemap.json 挪到新时间：
  - 每个事件的起点 = 新时间（add / add_dyn 里换算）；声音本身的长短、音高不动
  - 铺底（火、风、马灯、太空、水下……）的包络按「新时间 → 旧时间」取值；振荡器、慢抖动走真实时间，所以音高不跟着快慢变
  - 和弦的起止、水下的闷、撞前的静音都跟着表走
做法是读 sfx_ch2.py 的源码、改掉下面列的几处再执行（每处改之前都核对在不在），原来的脚本和 public/sfx_ch2.wav 都不动。
逐镜重做以后声音要重写（docs/ch2_r32_proposal.md §5.4），这份只给重排的 animatic 用。

用法（在 harness-rag-opening/ 下，要先有 out/events_ch2.json：npx tsx scripts/events_ch2.ts）：
    PYTHONUTF8=1 python scripts/sfx_ch2_r32.py        → public/sfx_ch2_r32.wav
"""
import json
import re
import numpy as np

MAP = json.load(open('src/ch2r32/timemap.json', encoding='utf-8'))
KN = np.array(MAP['knots'], float)
NEW_DUR = float(MAP['dur'])


def pchip_fn(ts, ys):
    """monotone cubic through (ts, ys), the same as src/ch2camp/model.ts pchip (scipy's PchipInterpolator)"""
    ts, ys = np.asarray(ts, float), np.asarray(ys, float)
    n = len(ts)
    h = np.diff(ts)
    d = np.diff(ys) / h
    m = np.zeros(n)
    for k in range(1, n - 1):
        if d[k - 1] * d[k] <= 0:
            continue
        w1, w2 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]
        m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])

    def end(h0, h1, d0, d1):
        e = ((2 * h0 + h1) * d0 - h0 * d1) / (h0 + h1)
        if np.sign(e) != np.sign(d0):
            e = 0.0
        elif np.sign(d0) != np.sign(d1) and abs(e) > abs(3 * d0):
            e = 3 * d0
        return e

    m[0] = end(h[0], h[1], d[0], d[1])
    m[-1] = end(h[-1], h[-2], d[-1], d[-2])

    def f(t):
        t = np.clip(np.asarray(t, float), ts[0], ts[-1])
        k = np.clip(np.searchsorted(ts, t, side='right') - 1, 0, n - 2)
        u = (t - ts[k]) / h[k]
        u2, u3 = u * u, u * u * u
        return (2 * u3 - 3 * u2 + 1) * ys[k] + (u3 - 2 * u2 + u) * h[k] * m[k] + (-2 * u3 + 3 * u2) * ys[k + 1] + (u3 - u2) * h[k] * m[k + 1]

    return f


_old_of = pchip_fn(KN[:, 0], KN[:, 1])
_grid = np.linspace(0.0, NEW_DUR, int(NEW_DUR * 1000) + 1)
_old_grid = _old_of(_grid)
assert np.all(np.diff(_old_grid) > 0), 'the time map must be strictly increasing'


def W_INV(t_new):
    """old chapter time at new time t"""
    return _old_of(t_new)


def W_FWD(t_old):
    """new time at which old chapter time t sounds"""
    return np.interp(t_old, _old_grid, _grid)


src = open('scripts/sfx_ch2.py', encoding='utf-8').read()
# the events: with the answer's new layout if they were exported (ANS_DIR=a32 EVENTS_OUT=out/events_ch2_r32.json npx tsx scripts/events_ch2.ts)
import os
EVENTS = 'out/events_ch2_r32.json' if os.path.exists('out/events_ch2_r32.json') else 'out/events_ch2.json'


def sub1(old, new, count=1):
    global src
    assert src.count(old) == count, (src.count(old), old)
    src = src.replace(old, new)


# the clock: the new duration; TS = the old time each new sample shows (envelopes), TR = the real time (oscillators)
sub1("ev = json.load(open('out/events_ch2.json', encoding='utf-8'))", "ev = json.load(open(EVENTS, encoding='utf-8'))")
# r32 reads (Ch2Animatic32 reads, default on; src/ch2r32/reads.ts): the three word pairs land 0.8 s apart, so do their bells
# (each bell sounds at t + 0.1 j: 21.35 / 22.15 / 22.95 s, as each highlight lands); READS=0 keeps the old 20.7 s
READS = os.environ.get('READS', '1') != '0'
# r33 第 4 步: S2=1 (Ch2Animatic32 s2) -- the old S2's melody of words winding into the ring (old 7.72 s), the galaxy's shimmer (T_GAL) and the
# diamond-ring bells (T_ECL1) are silenced here (their gain x 0, the noise still drawn, so nothing else moves); sfx_ch2_r32_s2.py puts them
# back on the new S2's beats. SFX_PUB: the folder the wav goes to (default public/)
S2K = 0.0 if os.environ.get('S2', '1') != '0' else 1.0           # default on since the round-33 close (Ch2Animatic32 s2 default on)
SFX_PUB = os.environ.get('SFX_PUB', 'public')
sub1("ev = json.load(open(EVENTS, encoding='utf-8'))", "ev = json.load(open(EVENTS, encoding='utf-8'))\nif READS: ev['sky']['pairs'] = [dict(p_, t=t_) for p_, t_ in zip(ev['sky']['pairs'], (21.35, 22.05, 22.75))]")
sub1("DUR = float(ev['dur'])", "DUR = float(NEW_DUR)")
sub1("TS = tt(DUR)", "TR = tt(DUR)\nTS = W_INV(TR)")
# every event starts at its new time
sub1("def add_dyn(sig, t, gain, pans):\n", "def add_dyn(sig, t, gain, pans):\n    t = float(W_FWD(t))\n")
# oscillators and slow wobbles: real time
src, n_osc = re.subn(r"np\.sin\(2 \* np\.pi \* ([0-9.]+) \* TS", r"np.sin(2 * np.pi * \1 * TR", src)
assert n_osc == 15, n_osc
sub1("hum = np.sin(2 * np.pi * note(38) * TS) + 0.6 * np.sin(2 * np.pi * note(45) * 1.002 * TS) + 0.25 * np.sin(2 * np.pi * note(57) * 0.999 * TS)",
     "hum = np.sin(2 * np.pi * note(38) * TR) + 0.6 * np.sin(2 * np.pi * note(45) * 1.002 * TR) + 0.25 * np.sin(2 * np.pi * note(57) * 0.999 * TR)")
sub1("flick = 0.7 + 0.3 * np.interp(TS, np.linspace(0, DUR, len(pts)), pts)", "flick = 0.7 + 0.3 * np.interp(TR, np.linspace(0, DUR, len(pts)), pts)")
# the chords: start / end on the new clock (the conditions on particular chords keep reading the old times)
sub1("for ci, (a, b, notes) in enumerate(CHORDS):\n", "for ci, (a0, b0, notes) in enumerate(CHORDS):\n    a, b = float(W_FWD(a0)), float(W_FWD(b0))\n")
sub1("a == 20.0", "a0 == 20.0", 3)
sub1("b == 19.9", "b0 == 19.9")
sub1("a == 66.6", "a0 == 66.6")
# the swell into a white ends on the white in the new time too
sub1("    add(y, t_peak - rise, gain, pan)\n", "    add(y, float(W_INV(float(W_FWD(t_peak)) - rise)), gain, pan)\n")
# master
sub1("fade = (np.clip(TS / 0.25, 0, 1) * np.clip((DUR - TS) / 0.9, 0, 1))[:, None]", "fade = (np.clip(TR / 0.25, 0, 1) * np.clip((DUR - TR) / 0.9, 0, 1))[:, None]")
sub1("with wave.open('public/sfx_ch2.wav', 'wb') as w:", "with wave.open(os.path.join(SFX_PUB, 'sfx_ch2_r32.wav'), 'wb') as w:")
sub1("    add(bell(note(n + 12), 0.6, 0.2, 0.6), 7.72 + 0.032 * k, 0.018, np.sin(k * 0.9) * 0.6)", "    add(bell(note(n + 12), 0.6, 0.2, 0.6), 7.72 + 0.032 * k, 0.018 * S2K, np.sin(k * 0.9) * 0.6)")
sub1("T('T_GAL'), 0.02, -0.4)", "T('T_GAL'), 0.02 * S2K, -0.4)")
sub1("add(bell(note(98), 2.0, 0.9, 1.4), T('T_ECL1'), 0.035, 0.35)", "add(bell(note(98), 2.0, 0.9, 1.4), T('T_ECL1'), 0.035 * S2K, 0.35)")
sub1("add(bell(note(105), 1.6, 0.6, 1.0), T('T_ECL1') + 0.03, 0.018, 0.35)", "add(bell(note(105), 1.6, 0.6, 1.0), T('T_ECL1') + 0.03, 0.018 * S2K, 0.35)")
sub1("add(band(noise(1.2), 5000, 12000) * env(1.2, 0.01, 0.35), T('T_ECL1'), 0.02, 0.35)", "add(band(noise(1.2), 5000, 12000) * env(1.2, 0.01, 0.35), T('T_ECL1'), 0.02 * S2K, 0.35)")
sub1("print('sfx_ch2 ok', DUR,", "print('sfx_ch2_r32 ok', DUR,")

print('events:', EVENTS)
exec(compile(src, 'scripts/sfx_ch2.py (re-timed)', 'exec'), {'NEW_DUR': NEW_DUR, 'W_INV': W_INV, 'W_FWD': W_FWD, 'EVENTS': EVENTS, 'READS': READS, 'S2K': S2K, 'SFX_PUB': SFX_PUB, 'os': os, '__name__': '__main__'})
