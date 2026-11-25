import React from 'react';
import {Composition} from 'remotion';
import {Opening} from './Opening';
import {DesertOpening} from './desert/DesertOpening';
import {Chapter1} from './chapter1/Chapter1';
import {B as CH1, FPS_CH} from './chapter1/model';
import {DURATION_FRAMES, FPS, H, W} from './lib/timeline';
import {Ch2Previz, PREVIZ_T0, PREVIZ_T1} from './ch2previz/Ch2Previz';
import {MascotPose} from './dev/MascotPose';
import {Ch2Bookend} from './dev/Ch2Bookend';
import {Ch1Parts} from './dev/Ch1Parts';
import {Ch2Camp} from './ch2camp/Ch2Camp';
import {DURATION_S as CAMP_DUR, FPS as CAMP_FPS} from './ch2camp/model';
import {ANIMATIC_FPS, ANIMATIC_S, Ch2Animatic} from './ch2animatic/Ch2Animatic';
import {Ch2Final, FINAL_FPS, FINAL_T0, FINAL_T1} from './ch2final/Ch2Final';
import {Chapter2, CHAPTER2_FPS, CHAPTER2_S} from './ch2final/Chapter2';
import {Ch2Animatic32} from './ch2r32/Ch2Animatic32';
import {NEW_FPS, NEW_S} from './ch2r32/timemap';
import {Ch2Chars, CHARS_H, CHARS_N, CHARS_W, TURN_FPS, TURN_S} from './ch2final/Ch2Chars';
import {Ch2Under, UNDER_FRAMES, UNDER_H, UNDER_W} from './ch2final/Ch2Under';
import {Ch2Pond, POND_DBG_FRAMES} from './ch2final/Ch2Pond';
import {Ch2Top, TOP_DBG_FRAMES} from './ch2final/Ch2Top';
import {Ch2Cloud, CLOUD_DBG_FRAMES} from './ch2final/Ch2Cloud';
import {Ch2Well, WELL_DBG_FRAMES} from './ch2final/Ch2Well';

export const RemotionRoot: React.FC = () => (
  <>
    {/* 黄昏 · 书山旷野 */}
    <Composition id="Opening" component={Opening} durationInFrames={DURATION_FRAMES} fps={FPS} width={W} height={H} />
    {/* 夜 · 大漠旷野 */}
    <Composition id="OpeningDesert" component={DesertOpening} durationInFrames={DURATION_FRAMES} fps={FPS} width={W} height={H} />
    {/* 第一章 · 入库流程（粗分镜） */}
    <Composition id="Chapter1" component={Chapter1} durationInFrames={Math.round(CH1.dur * FPS_CH)} fps={FPS_CH} width={W} height={H} />
    {/* 第一章 · 交付用 60 fps（和开场同帧率，拼片不用转帧）：代码全按时间算，换 fps 即可 */}
    <Composition id="Chapter1x60" component={Chapter1} durationInFrames={Math.round(CH1.dur * 60)} fps={60} width={W} height={H} />
    {/* 第二章 · 3D 粗模预演 26–40 s（白模：镜头路径 + 节奏） */}
    <Composition id="Ch2Previz" component={Ch2Previz} durationInFrames={Math.round((PREVIZ_T1 - PREVIZ_T0) * 30)} fps={30} width={W} height={H} defaultProps={{hud: true}} />
    {/* 第二章 · 崖顶篝火 2.5D（0–6 s、62.2–68 s；帧号 = 章节时间 × 30，中间是 3D 段） */}
    <Composition id="Ch2Camp" component={Ch2Camp} durationInFrames={CAMP_DUR * CAMP_FPS} fps={CAMP_FPS} width={W} height={H} defaultProps={{hud: true, grain: true, subs: true}} />
    {/* 第二章 · 整章 animatic 0–68 s（0–6 s、62.2–68 s 是 Ch2Camp，6–62.2 s 是 Ch2Previz；帧号 = 章节时间 × 30） */}
    <Composition id="Ch2Animatic" component={Ch2Animatic} durationInFrames={ANIMATIC_S * ANIMATIC_FPS} fps={ANIMATIC_FPS} width={W} height={H} defaultProps={{tc: true, subs: true, hud: false, grain: true, hang: true, silk: true, audio: true}} />
    {/* 第二章 · 成片 6–62.2 s（60 fps，帧号 = (t − 6) × 60；第 30 轮做完） */}
    <Composition id="Ch2Final" component={Ch2Final} durationInFrames={Math.round((FINAL_T1 - FINAL_T0) * FINAL_FPS)} fps={FINAL_FPS} width={W} height={H} defaultProps={{grain: true}} />
    {/* 第二章 · 整章成片 0–68 s（60 fps，帧号 = 章节时间 × 60；0–6 s、62.2–68 s 是 Ch2Camp，6–62.2 s 是 Ch2Final；字幕、临时声音照 animatic） */}
    <Composition id="Chapter2" component={Chapter2} durationInFrames={CHAPTER2_S * CHAPTER2_FPS} fps={CHAPTER2_FPS} width={W} height={H} defaultProps={{subs: true, grain: true, audio: true}} />
    {/* 第二章 · 第 32 轮的重排 animatic 0–73 s（60 fps）：现在的成片按新时间表走（src/ch2r32/timemap.json），新字幕、深度计、时间码、重排的临时声音 */}
    <Composition id="Ch2Animatic32" component={Ch2Animatic32} durationInFrames={Math.round(NEW_S * NEW_FPS)} fps={NEW_FPS} width={W} height={H} defaultProps={{tc: true, subs: true, pill: false, gauge: true, grain: true, audio: true}} />
    {/* 开发用：第 30 轮翠鸟和鱼的核对镜头（一帧一个，和 Python 标准答案逐像素比） */}
    <Composition id="Ch2Chars" component={Ch2Chars} durationInFrames={CHARS_N} fps={30} width={CHARS_W} height={CHARS_H} defaultProps={{turn: false}} />
    <Composition id="Ch2CharsTurn" component={Ch2Chars} durationInFrames={TURN_S * TURN_FPS} fps={TURN_FPS} width={CHARS_W} height={CHARS_H} defaultProps={{turn: true}} />
    {/* 开发用：第 30 轮水下 GPU 的核对（G-buffer 和 Python 的 trace 逐像素比） */}
    <Composition id="Ch2Under" component={Ch2Under} durationInFrames={UNDER_FRAMES} fps={30} width={UNDER_W} height={UNDER_H} />
    {/* 开发用：第 30 轮（续 9）荷塘 GPU 的核对（鸣沙山的环境图和 Python 的 DuneEnv 逐个数比） */}
    <Composition id="Ch2Pond" component={Ch2Pond} durationInFrames={POND_DBG_FRAMES} fps={30} width={W} height={H} />
    <Composition id="Ch2Top" component={Ch2Top} durationInFrames={TOP_DBG_FRAMES} fps={30} width={W} height={H} defaultProps={{t: 40.0}} />
    <Composition id="Ch2Cloud" component={Ch2Cloud} durationInFrames={CLOUD_DBG_FRAMES} fps={30} width={W} height={H} defaultProps={{t: 30.2}} />
    <Composition id="Ch2Well" component={Ch2Well} durationInFrames={WELL_DBG_FRAMES} fps={30} width={W} height={H} defaultProps={{t: 27.0}} />
    {/* 开发用：单独渲染片头的马（透明 PNG），给第二章篝火概念帧取素材 */}
    <Composition id="MascotPose" component={MascotPose} durationInFrames={1} fps={30} width={W} height={H} defaultProps={{T: 3.183}} />
    {/* 开发用：只渲第一章末帧的某几部分（透明底），Ch2Camp 0–1.6 s 的第一章夜空、远处的地 */}
    <Composition id="Ch1Parts" component={Ch1Parts} durationInFrames={Math.round(CH1.dur * FPS_CH)} fps={FPS_CH} width={W} height={H} defaultProps={{parts: ['bg', 'sky'] as ('bg' | 'sky')[]}} />
    {/* 开发用：第二章首尾宽景（定格第一章第 1919 帧，渲第 0 帧即可；时长和第一章一样，Freeze 才不会被夹到第 0 帧；end=true 是 68 s 收尾版） */}
    <Composition id="Ch2Bookend" component={Ch2Bookend} durationInFrames={Math.round(CH1.dur * FPS_CH)} fps={FPS_CH} width={W} height={H} defaultProps={{end: false}} />
  </>
);
