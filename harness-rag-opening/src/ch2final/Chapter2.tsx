/**
 * 第二章「一问到底」整章成片 0–68 s（第 30 轮最后一步）：60 fps，帧号 = 章节时间 × 60（第一章交付版 Chapter1x60 一样的帧率）。
 *  - 0–6 s、62.2–68 s：2.5D 篝火段 Ch2Camp（代码按时间算，60 fps 直接挂；hang 打开，和 animatic 一样）
 *  - 6–62.2 s：成片 Ch2Final（帧号 = (t − 6) × 60，用 <Sequence> 套）
 * 同一时刻只挂一条。两处接缝都在那片暗蓝里（#07061A：Ch2Camp 5.93–6.0 s、Ch2Final 62.13–62.2 s 两边整帧同色；
 * Ch2Final 6.0–6.3 s 从这片平的暗蓝过渡到关键帧的底）。
 * 字幕照 animatic（Ch2Camp 里的两句 + 6–62.2 s 的九句，Ch2Animatic.SUBS），声音照 animatic 的临时声音 sfx_ch2.wav（可关）。
 * Ch2Camp 里冻住的第一章静音。没有时间码、开发 HUD。
 */
import React from 'react';
import {AbsoluteFill, Audio, Sequence, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {Ch1Mute} from '../chapter1/layers';
import {Ch2Camp, Subtitle} from '../ch2camp/Ch2Camp';
import {SUBS} from '../ch2animatic/Ch2Animatic';
import {Ch2Final, FINAL_T0, FINAL_T1} from './Ch2Final';

export const CHAPTER2_S = 68;
export const CHAPTER2_FPS = 60;
const SUB_FADE = 0.25;

const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const sstep = (a: number, b: number, x: number) => {
  const u = clamp((x - a) / (b - a));
  return u * u * (3 - 2 * u);
};

/** subs: 字幕；grain: 颗粒（两条合成都传）；audio: 临时声音 */
export const Chapter2: React.FC<{subs?: boolean; grain?: boolean; audio?: boolean}> = ({subs = true, grain = true, audio = true}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const f0 = Math.round(FINAL_T0 * fps);
  const f1 = Math.round(FINAL_T1 * fps);
  const camp = frame < f0 || frame >= f1;
  const sub = subs ? SUBS.find((s) => t >= s.a && t < s.b) : undefined;
  return (
    <AbsoluteFill style={{background: '#000'}}>
      {camp ? (
        <Ch1Mute.Provider value>
          <Ch2Camp hud={false} grain={grain} subs={subs} hang />
        </Ch1Mute.Provider>
      ) : null}
      <Sequence from={f0} durationInFrames={f1 - f0} name="Ch2Final 6–62.2 s">
        <Ch2Final grain={grain} />
      </Sequence>
      {sub ? <Subtitle text={sub.text} o={sstep(sub.a, sub.a + SUB_FADE, t) * (1 - sstep(sub.b - SUB_FADE, sub.b, t))} /> : null}
      {audio ? <Audio src={staticFile('sfx_ch2.wav')} /> : null}
    </AbsoluteFill>
  );
};
