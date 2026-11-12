/**
 * 第 30 轮（续 16）· 云海 ① 出云俯冲（cloudframe.ts）的核对合成（开发用），1920 × 1080。
 * 帧 3i + c：时刻 t（props，默认 30.2 s）一个子帧画到第 i 段（CLOUD_STAGES：ground world life fire foot beam rays trail iris bird all；all 在 30.11 s 前带藏刀的云）
 * 为止的 hdr 的第 c 个通道，float32 的高 24 位存成 RGB；和 final30_cloud.py stage 的 npy 逐段比（out25/tune/r30/cloud/cmp_cloud_stage.py）。
 */
import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {CLOUD_STAGES, CloudFrame} from './cloudframe';

export const CLOUD_DBG_FRAMES = CLOUD_STAGES.length * 3;

export const Ch2Cloud: React.FC<{t?: number}> = ({t = 30.2}) => {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const ref = useRef<HTMLCanvasElement>(null);
  const st = useRef<CloudFrame | null>(null);
  const [ready, setReady] = useState(false);
  const [h0] = useState(() => delayRender('cloud: load', {timeoutInMilliseconds: 240000}));
  useEffect(() => {
    (async () => {
      const gl = ref.current!.getContext('webgl2', {antialias: false, alpha: false, preserveDrawingBuffer: true, powerPreference: 'high-performance'})!;
      if (!gl.getExtension('EXT_color_buffer_float')) throw new Error('EXT_color_buffer_float missing');
      st.current = await CloudFrame.load(gl, width, height, staticFile);
      st.current.debug = true;
      setReady(true);
      continueRender(h0);
    })().catch((e) => { console.error(e); throw e; });
  }, []);
  useLayoutEffect(() => {
    if (!ready || !st.current) return;
    const h = delayRender('cloud: frame', {timeoutInMilliseconds: 240000});
    const stage = CLOUD_STAGES[Math.floor(frame / 3)], c = frame % 3, t0 = performance.now();
    st.current.dumpStage(t, stage, c);
    const err = ref.current!.getContext('webgl2')!.getError();
    console.log(`cloud ${t} ${stage}.${c}: ${(performance.now() - t0).toFixed(0)} ms gl ${err}`);
    continueRender(h);
  }, [ready, frame]);
  return (
    <AbsoluteFill style={{background: '#000'}}>
      <canvas ref={ref} width={width} height={height} style={{position: 'absolute', width: '100%', height: '100%'}} />
    </AbsoluteFill>
  );
};
