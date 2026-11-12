/**
 * 第 30 轮（续 11）· 荷塘正俯视（pondtop.ts）的核对合成（开发用），1920 × 1080。
 * 帧 3i + c：时刻 t（props，默认 40.0 s）一个子帧画到第 i 段（TOP_STAGES：water stems under pool young little floats emis stars raised lotus ring b707 bird all）
 * 为止的 hdr 的第 c 个通道，float32 的高 24 位存成 RGB；和 ch2_concept/out25/tune/r30/bf/top_stages.py 的 npy 逐段比。
 */
import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {TOP_STAGES, TopFrame} from './pondtop';

export const TOP_DBG_FRAMES = TOP_STAGES.length * 3;

export const Ch2Top: React.FC<{t?: number}> = ({t = 40.0}) => {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const ref = useRef<HTMLCanvasElement>(null);
  const st = useRef<TopFrame | null>(null);
  const [ready, setReady] = useState(false);
  const [h0] = useState(() => delayRender('top: load', {timeoutInMilliseconds: 240000}));
  useEffect(() => {
    (async () => {
      const gl = ref.current!.getContext('webgl2', {antialias: false, alpha: false, preserveDrawingBuffer: true, powerPreference: 'high-performance'})!;
      if (!gl.getExtension('EXT_color_buffer_float')) throw new Error('EXT_color_buffer_float missing');
      st.current = await TopFrame.load(gl, width, height, staticFile);
      st.current.debug = true;
      setReady(true);
      continueRender(h0);
    })().catch((e) => { console.error(e); throw e; });
  }, []);
  useLayoutEffect(() => {
    if (!ready || !st.current) return;
    const h = delayRender('top: frame', {timeoutInMilliseconds: 240000});
    const stage = TOP_STAGES[Math.floor(frame / 3)], c = frame % 3, t0 = performance.now();
    st.current.dumpStage(t, stage, c);
    console.log(`top ${t} ${stage}.${c}: ${(performance.now() - t0).toFixed(0)} ms${st.current.dbg}`);
    continueRender(h);
  }, [ready, frame]);
  return (
    <AbsoluteFill style={{background: '#000'}}>
      <canvas ref={ref} width={width} height={height} style={{position: 'absolute', width: '100%', height: '100%'}} />
    </AbsoluteFill>
  );
};
