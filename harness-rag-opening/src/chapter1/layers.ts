import React from 'react';

/**
 * 第二章 Ch2Camp 用（ch2_design §4 的 0–1.6 s、65.2–66.6 s）：只画第一章的某几部分，好让每部分按自己的深度动。
 * 不传（undefined）时第一章照旧，逐像素不变。
 *  bg      根节点的底色          sky    夜空渐变、星、地平线的光    land   远处的地（沙丘、烽燧、沙地）
 *  world   镜头空间里的内容      fore   近景（LandFore）            cliff  崖壁、窟窗（不含九层楼、营地小剪影）
 *  tower   九层楼                camp   崖顶营地小剪影              ridge  前景沙脊、驼道、驼队
 *  motes   星火、飞向窟窗的页、最后一跳                             title  第一章标题
 *  hud     进度条                finish 暗角 + 颗粒                 audio  音轨
 */
export type Ch1Part = 'bg' | 'sky' | 'land' | 'world' | 'fore' | 'cliff' | 'tower' | 'camp' | 'ridge' | 'motes' | 'title' | 'hud' | 'finish' | 'audio';
export const Ch1Only = React.createContext<ReadonlySet<Ch1Part> | undefined>(undefined);
/** 第二章整章 animatic 用（第 29 轮）：Ch2Camp 里冻住的第一章不出声（animatic 有自己的音轨）。默认 false，第一章照旧 */
export const Ch1Mute = React.createContext(false);
export const useCh1Part = () => {
  const only = React.useContext(Ch1Only);
  return (k: Ch1Part) => !only || only.has(k);
};
