/**
 * 第 30 轮（续 9）· 荷塘的核对合成（开发用），1920 × 1080。
 * 鸣沙山（pondenv.ts）：帧 9i + k 是 dune.json 第 i 个时刻——k = 0..7：环境图的第 (k >> 1) 个通道（r g b 距离）、第 (k & 1) 块（1920 列一块），
 * k = 8：天际线 sky_f 摊平。每个数存成 float32 的高 24 位（RGB），和 final30_pond.py dune_ref 的 DuneEnv 逐个比。
 * 底子（pondair.ts）：帧 45 + 3i + c 是第 i 个时刻的 AirScene30.render 的第 c 个通道，和 final30_pond.py base_ref 比。
 */
import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {DuneEnvGPU} from './pondenv';
import {PondAir} from './pondair';

export const POND_DBG_FRAMES = 60;

export const Ch2Pond: React.FC = () => {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const ref = useRef<HTMLCanvasElement>(null);
  const st = useRef<{dune: DuneEnvGPU; air: PondAir} | null>(null);
  const [ready, setReady] = useState(false);
  const [h0] = useState(() => delayRender('pond: load', {timeoutInMilliseconds: 180000}));
  useEffect(() => {
    (async () => {
      const gl = ref.current!.getContext('webgl2', {antialias: false, alpha: false, preserveDrawingBuffer: true, powerPreference: 'high-performance'})!;
      if (!gl.getExtension('EXT_color_buffer_float')) throw new Error('EXT_color_buffer_float missing');
      const dune = await DuneEnvGPU.load(gl, staticFile);
      st.current = {dune, air: await PondAir.load(gl, width, height, staticFile, dune)};
      setReady(true);
      continueRender(h0);
    })().catch((e) => { console.error(e); throw e; });
  }, []);
  useLayoutEffect(() => {
    if (!ready || !st.current) return;
    const h = delayRender('pond: frame', {timeoutInMilliseconds: 180000});
    const {dune, air} = st.current;
    if (frame >= 45) {
      const i = Math.floor((frame - 45) / 3), c = (frame - 45) % 3, t = air.D.tests[i];
      const t0 = performance.now(); air.render(t); air.gl.finish();
      console.log(`pond base ${t}: ${(performance.now() - t0).toFixed(0)} ms`);
      dune.dump(air.base, c, width, height, 2); air.gl.finish(); continueRender(h); return;
    }
    const i = Math.floor(frame / 9), k = frame % 9;
    const test = dune.D.tests[Math.min(i, dune.D.tests.length - 1)];
    const t0 = performance.now();
    dune.build(test.cam);
    dune.gl.finish();
    console.log(`pond dune build ${test.t}: ${(performance.now() - t0).toFixed(0)} ms, fire ${JSON.stringify(dune.fire)}`);
    if (k < 8) dune.dump(dune.env, k >> 1, width, height, 0, (k & 1) * 1920, 0);
    else dune.dump(dune.skyF, 0, width, height, 1);
    dune.gl.finish();
    continueRender(h);
  }, [ready, frame]);
  return (
    <AbsoluteFill style={{background: '#000'}}>
      <canvas ref={ref} width={width} height={height} style={{position: 'absolute', width: '100%', height: '100%'}} />
    </AbsoluteFill>
  );
};
