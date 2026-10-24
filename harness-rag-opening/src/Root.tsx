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

export const RemotionRoot: React.FC = () => (
  <>
    {/* 黄昏 · 书山旷野 */}
    <Composition id="Opening" component={Opening} durationInFrames={DURATION_FRAMES} fps={FPS} width={W} height={H} />
    {/* 夜 · 大漠旷野 */}
    <Composition id="OpeningDesert" component={DesertOpening} durationInFrames={DURATION_FRAMES} fps={FPS} width={W} height={H} />
    {/* 第一章 · 入库流程（粗分镜） */}
    <Composition id="Chapter1" component={Chapter1} durationInFrames={Math.round(CH1.dur * FPS_CH)} fps={FPS_CH} width={W} height={H} />
    {/* 第二章 · 3D 粗模预演 26–40 s（白模：镜头路径 + 节奏） */}
    <Composition id="Ch2Previz" component={Ch2Previz} durationInFrames={Math.round((PREVIZ_T1 - PREVIZ_T0) * 30)} fps={30} width={W} height={H} defaultProps={{hud: true}} />
    {/* 开发用：单独渲染片头的马（透明 PNG），给第二章篝火概念帧取素材 */}
    <Composition id="MascotPose" component={MascotPose} durationInFrames={1} fps={30} width={W} height={H} defaultProps={{T: 3.183}} />
    {/* 开发用：第二章首尾宽景（定格第一章第 1919 帧，渲第 0 帧即可；时长和第一章一样，Freeze 才不会被夹到第 0 帧；end=true 是 68 s 收尾版） */}
    <Composition id="Ch2Bookend" component={Ch2Bookend} durationInFrames={Math.round(CH1.dur * FPS_CH)} fps={FPS_CH} width={W} height={H} defaultProps={{end: false}} />
  </>
);
