/**
 * 第 30 轮（续 18）· 云海 ③ 云井化鸟（wellframe.ts）的核对合成（开发用），1920 × 1080。
 * 帧 3i + c：时刻 t（props，默认 27.0 s）一个子帧画到第 i 段（WELL_STAGES：bands wall shaft near back bird front wisps all；all 在 29.85 s 起带藏刀的云）
 * 为止的 hdr 的第 c 个通道，float32 的高 24 位存成 RGB；和 final30_well 逐段的 npy 比（out25/tune/r30/well/）。
 */
import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {WELL_STAGES, WellFrame} from './wellframe';

export const WELL_DBG_FRAMES = WELL_STAGES.length * 3;

export const Ch2Well: React.FC<{t?: number}> = ({t = 27.0}) => {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const ref = useRef<HTMLCanvasElement>(null);
  const st = useRef<WellFrame | null>(null);
  const [ready, setReady] = useState(false);
  const [h0] = useState(() => delayRender('well: load', {timeoutInMilliseconds: 240000}));
  useEffect(() => {
    (async () => {
      const gl = ref.current!.getContext('webgl2', {antialias: false, alpha: false, preserveDrawingBuffer: true, powerPreference: 'high-performance'})!;
      if (!gl.getExtension('EXT_color_buffer_float')) throw new Error('EXT_color_buffer_float missing');
      st.current = await WellFrame.load(gl, width, height, staticFile);
      setReady(true);
      continueRender(h0);
    })().catch((e) => { console.error(e); throw e; });
  }, []);
  useLayoutEffect(() => {
    if (!ready || !st.current) return;
    const h = delayRender('well: frame', {timeoutInMilliseconds: 240000});
    const stage = WELL_STAGES[Math.floor(frame / 3)], c = frame % 3, t0 = performance.now();
    st.current.dumpStage(t, stage, c);
    const err = ref.current!.getContext('webgl2')!.getError();
    console.log(`well ${t} ${stage}.${c}: ${(performance.now() - t0).toFixed(0)} ms gl ${err}`);
    continueRender(h);
  }, [ready, frame]);
  return (
    <AbsoluteFill style={{background: '#000'}}>
      <canvas ref={ref} width={width} height={height} style={{position: 'absolute', width: '100%', height: '100%'}} />
    </AbsoluteFill>
  );
};
