"""第 32 轮 · 临时声音一条龙：从头重算整条，不再拼接（以前为了逐样本保住改动之前的部分，用 sfx_ch2_r32_splice.py 拼过）。
  1. sfx_ch2_r32.py        底：第二章的程序化合成按新时间表挪（reads 开着时三声对词铃跟着对词线落）     -> public/sfx_ch2_r32.wav
  2. sfx_ch2_r32_rider.py  S6 贴背跟坠：风、穿云、刹车、扇翅                                       -> public/sfx_ch2_r32_rider.wav
  3. sfx_ch2_r32_s8.py     S8 加力量：起跳、俯冲的风、碰水                                          -> public/sfx_ch2_r32_s8.wav
  4. sfx_ch2_r32_final.py  S9 读页的声音、两处真的静、整条 −16 LUFS                                -> public/sfx_ch2_r32_final.wav（Ch2Animatic32 默认）
用法（在 harness-rag-opening/ 下，要先有 out/events_ch2.json 或 out/events_ch2_r32.json）：python scripts/sfx_ch2_r32_build.py
"""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
env = dict(os.environ, PYTHONUTF8='1')
for s in ('sfx_ch2_r32.py', 'sfx_ch2_r32_rider.py', 'sfx_ch2_r32_s8.py', 'sfx_ch2_r32_final.py'):
    print('==', s, flush=True)
    r = subprocess.run([sys.executable, os.path.join('scripts', s)], cwd=os.path.join(HERE, '..'), env=env)
    if r.returncode: sys.exit(r.returncode)
