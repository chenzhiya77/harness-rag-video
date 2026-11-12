/**
 * 第 30 轮 · 水下的核对合成（开发用）：public/ch2final/under/hall.json 里的几个时刻（ch2_concept/final30_under.py export），
 * 960 × 540。帧 0..N−1 = G-buffer 的 t / kind / part，帧 N..2N−1 = id（编码见 under.ts SHOW_FS），和 Python 的 trace_v91 逐像素比；
 * 帧 2N..3N−1 = 着色（还没加雾，ACES + gamma），和 final30_under.py parts 的 parts_*_rad.png 比；帧 3N..4N−1 = 加了雾，和 parts_*_fog.png 比。
 */
import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {Under} from './under';
import {HallFull, UnderShade, loadUnderTextures} from './undershade_drv';

export const UNDER_W = 960, UNDER_H = 540, UNDER_N = 5, UNDER_FRAMES = 20;

export const Ch2Under: React.FC = () => {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const ref = useRef<HTMLCanvasElement>(null);
  const st = useRef<{U: Under; S: UnderShade} | null>(null);
  const [ready, setReady] = useState(false);
  const [h0] = useState(() => delayRender('under: load', {timeoutInMilliseconds: 120000}));
  useEffect(() => {
    (async () => {
      const D = (await fetch(staticFile('ch2final/under/hall.json')).then((r) => r.json())) as HallFull;
      const gl = ref.current!.getContext('webgl2', {antialias: false, alpha: false, preserveDrawingBuffer: true, powerPreference: 'high-performance'})!;
      if (!gl.getExtension('EXT_color_buffer_float')) throw new Error('EXT_color_buffer_float missing');
      if (!gl.getExtension('OES_texture_float_linear')) throw new Error('OES_texture_float_linear missing');
      const U = new Under(gl, D);
      const tex = await loadUnderTextures(gl, D, staticFile('ch2final/under/'));
      st.current = {U, S: new UnderShade(U, D, tex)};
      setReady(true);
      continueRender(h0);
    })().catch((e) => { console.error(e); throw e; });
  }, []);
  useLayoutEffect(() => {
    if (!ready || !st.current) return;
    const h = delayRender('under: frame', {timeoutInMilliseconds: 120000});
    const {U, S} = st.current, N = U.D.tests.length;
    const test = U.D.tests[frame % N];
    if (frame < 2 * N) {
      U.gbuffer(test.cam, width, height);
      U.showG(frame >= N ? 1 : 0, width, height);
    } else if (frame < 3 * N) {
      S.render(test.t, width, height);
      S.showHdr(width, height);
    } else {
      const c = S.render(test.t, width, height);
      S.fogPass(test.t, c, width, height, Math.round(560 * 0.75));
      S.showHdr(width, height, S.out!);
    }
    continueRender(h);
  }, [ready, frame]);
  return (
    <AbsoluteFill style={{background: '#000'}}>
      <canvas ref={ref} width={width} height={height} style={{position: 'absolute', width: '100%', height: '100%'}} />
    </AbsoluteFill>
  );
};
