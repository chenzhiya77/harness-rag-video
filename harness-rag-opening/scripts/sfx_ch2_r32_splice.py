"""第 32 轮第 10 步（S8 变速）：重排的临时声音换时间表以后整条重算，噪声的随机数会整条变（sfx_ch2 的 RNG 连锁）；
所以 41.0 s（新时间，S8 开头）之前照旧用改之前那条，之后用重算的这条，接缝处 30 ms 交叉淡化。
用法：python scripts/sfx_ch2_r32_splice.py <改之前的 sfx_ch2_r32.wav>   （改写 public/sfx_ch2_r32.wav）
"""
import sys, wave
import numpy as np

SR, T_SPLICE, XF = 48000, 41.0, 0.03


def read(p):
    with wave.open(p) as w:
        assert w.getframerate() == SR and w.getnchannels() == 2 and w.getsampwidth() == 2
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, 2).astype(np.float64)


old = read(sys.argv[1]); new = read('public/sfx_ch2_r32.wav')
i0 = int(round((T_SPLICE - XF / 2) * SR)); n = int(round(XF * SR))
w = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n)))[:, None]
out = new.copy()
out[:i0] = old[:i0]
out[i0:i0 + n] = old[i0:i0 + n] * (1 - w) + new[i0:i0 + n] * w
pcm = np.clip(np.round(out), -32768, 32767).astype(np.int16)
with wave.open('public/sfx_ch2_r32.wav', 'wb') as f:
    f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes(pcm.tobytes())
print('spliced at', T_SPLICE, 's; before it identical to the old file:', bool(np.array_equal(pcm[:i0], old[:i0].astype(np.int16))), '; length', len(pcm) / SR, 's')
