import React from 'react';
import {AbsoluteFill, Freeze, useVideoConfig} from 'remotion';
import {Chapter1} from '../chapter1/Chapter1';
import {CAMP, FinaleTitle} from '../chapter1/Finale';
import {FPS_CH} from '../chapter1/model';

/**
 * 开发用：第二章的首尾宽景（ch2_design §4），定格第一章第 1919 帧（63.97 s）。
 *  end=false → 0 s 首帧，和第一章末帧逐像素一样（星还没透出来）
 *  end=true  → 68 s 收尾：标题换成第二章收尾字（同字体、同位置）；九层楼的门暖一下；篝火上空 #02、#07 两颗琥珀星变亮；
 *              回答气泡缩成的那粒暖光停在篝火上空
 * 星的位置和篝火关键帧（ch2_concept/camp24.py 的 STAR2 / STAR7）一样：推上崖顶时星空基本不动。
 */
export const BOOKEND = {
  star2: {x: 1078, y: 132},
  star7: {x: 1300, y: 90},
  door: {x: 985, y: 905.6, w: 8, h: 14},
  ember: {x: CAMP.x, y: CAMP.y - 40},
};
export const END_TITLE = {main: '问题沉下去，答案浮上来。', sub: 'CHAPTER 02 · 检索流程'};

/** 第一章末帧（第 1919 帧，63.97 s）在当前合成帧率下的帧号：Chapter1 按 frame / fps 算时间，30 fps 的合成（本合成、Ch2Camp、
 *  Ch2Animatic）是 1919，和以前一样；60 fps 的整章 Chapter2（第 30 轮）是 3838，不然定格到的是第一章 32 s 那一刻 */
export const useCh1Last = () => Math.round((1919 / FPS_CH) * useVideoConfig().fps);

const AmberStar: React.FC<{x: number; y: number; k: number}> = ({x, y, k}) => (
  <g>
    <circle cx={x} cy={y} r={30} fill="url(#b2Halo)" opacity={0.5 * k} />
    <circle cx={x} cy={y} r={9} fill="url(#b2Glow)" opacity={0.9 * k} />
    <path d={`M ${x - 11} ${y} L ${x + 11} ${y} M ${x} ${y - 11} L ${x} ${y + 11}`} stroke="#FFD08A" strokeWidth={0.8} strokeLinecap="round" opacity={0.55 * k} />
    <circle cx={x} cy={y} r={1.9} fill="#FFF4DA" opacity={Math.min(1, 1.1 * k)} />
  </g>
);

/** the end's lights; stars / door / ember (0..1, default 1) let Ch2Camp bring them in (66 s on); at 1 this is exactly the bookend */
export const EndGlow: React.FC<{stars?: number; door?: number; ember?: number}> = ({stars = 1, door: doorK = 1, ember: emberK = 1}) => {
  const {star2, star7, door, ember} = BOOKEND;
  return (
    <svg width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0}}>
      <defs>
        <radialGradient id="b2Glow">
          <stop offset={0} stopColor="#FFE2A8" stopOpacity={1} />
          <stop offset={0.45} stopColor="#FFB45A" stopOpacity={0.45} />
          <stop offset={1} stopColor="#FF9A40" stopOpacity={0} />
        </radialGradient>
        <radialGradient id="b2Halo">
          <stop offset={0} stopColor="#FFC46B" stopOpacity={0.45} />
          <stop offset={1} stopColor="#FFA040" stopOpacity={0} />
        </radialGradient>
        <linearGradient id="b2Door" x1={0} y1={0} x2={0} y2={1}>
          <stop offset={0} stopColor="#FFF1CC" />
          <stop offset={1} stopColor="#FFB456" />
        </linearGradient>
      </defs>
      <AmberStar x={star2.x} y={star2.y} k={1 * stars} />
      <AmberStar x={star7.x} y={star7.y} k={0.78 * stars} />
      {/* 九层楼的门：第一章「玄奘」那一页落进的就是这扇门 */}
      <g opacity={doorK < 1 ? doorK : undefined}>
        <ellipse cx={door.x} cy={door.y + 2} rx={34} ry={22} fill="url(#b2Halo)" opacity={0.9} />
        <rect x={door.x - door.w / 2 + 1} y={door.y - door.h / 2 + 1} width={door.w - 2} height={door.h - 2} rx={1} fill="url(#b2Door)" />
        <circle cx={door.x} cy={door.y} r={14} fill="url(#b2Glow)" opacity={0.55} />
      </g>
      {/* 回答气泡缩成的一粒暖光 */}
      <g opacity={emberK < 1 ? emberK : undefined}>
        <circle cx={ember.x} cy={ember.y} r={22} fill="url(#b2Halo)" opacity={0.7} />
        <circle cx={ember.x} cy={ember.y} r={7} fill="url(#b2Glow)" />
        <circle cx={ember.x} cy={ember.y} r={1.8} fill="#FFF6DE" />
      </g>
    </svg>
  );
};

export const Ch2Bookend: React.FC<{end?: boolean}> = ({end = false}) => {
  const last = useCh1Last();
  return (
    <AbsoluteFill>
      <FinaleTitle.Provider value={end ? END_TITLE : undefined}>
        <Freeze frame={last}>
          <Chapter1 />
        </Freeze>
      </FinaleTitle.Provider>
      {end ? <EndGlow /> : null}
    </AbsoluteFill>
  );
};
