import React from 'react';
import {Freeze} from 'remotion';
import {Chapter1} from '../chapter1/Chapter1';
import {Ch1Only, Ch1Part} from '../chapter1/layers';

/**
 * 开发用：只渲第一章末帧（第 1919 帧）的某几部分，透明底（FMT=png）。Ch2Camp 0–1.6 s 用到的第一章夜空、远处的地由它出：
 *   PROPS='{"parts":["bg","sky"]}' COMP=Ch1Parts FRAMES=0 SCALE=1 FMT=png GL=angle node scripts/stills.mjs out/r27/ch1_sky
 *   PROPS='{"parts":["land"]}'     …                                                         out/r27/ch1_land
 * 再拷成 public/ch2camp/ch1/sky.png、land.png（README）
 */
export const Ch1Parts: React.FC<{parts: Ch1Part[]}> = ({parts}) => (
  <Ch1Only.Provider value={new Set(parts)}>
    <Freeze frame={1919}>
      <Chapter1 />
    </Freeze>
  </Ch1Only.Provider>
);
