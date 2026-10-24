import React, {useMemo} from 'react';
import {AbsoluteFill} from 'remotion';
import {HorseMascot} from '../characters/mascot/HorseMascot';
import {HORSE, MOTION} from '../characters/mascot/data';
import {MotionFrame} from '../characters/mascot/types';
import {canvasOffsetX} from '../characters/mascotRig';

/**
 * 开发用：把片头的马单独渲成透明 PNG（FMT=png），给第二章篝火概念帧取素材（ch2_concept/camp24.py）。
 * T 选马的动作帧（片头故事时间）；stand=true 时四条腿都换成各自走路时最竖直的那一帧（站着歇脚）；eyeT 只管眼神。
 * 画布左上角挪到 (40, 40)，原尺寸（1 画布像素 = 1/pxu 片头像素）。
 */
const ORIGIN = [-1000, -450];
const LEGS = ['LF', 'RF', 'LH', 'RH'] as const;
const standPose = (): MotionFrame => {
  const F = MOTION.frames;
  const pick = (k: (typeof LEGS)[number]) => {
    let best = Infinity;
    let bi = 0;
    F.forEach((f, i) => {
      const q = f.legs[k];
      if (f.g > 0.05 || !q.stance) return;
      const d = Math.abs(q.fet[0] - q.hip[0]);
      if (d < best) {
        best = d;
        bi = i;
      }
    });
    return bi;
  };
  const base = F[pick('LF')];
  const legs = {} as MotionFrame['legs'];
  for (const k of LEGS) {
    const q = F[pick(k)].legs[k];
    const h = base.legs[k].hip;
    const dx = h[0] - q.hip[0];
    const dy = h[1] - q.hip[1];
    legs[k] = {...q, hip: h, knee: [q.knee[0] + dx, q.knee[1] + dy], fet: [q.fet[0] + dx, q.fet[1] + dy]};
  }
  return {...base, legs};
};
export const MascotPose: React.FC<{T: number; eyeT?: number; stand?: boolean}> = ({T, eyeT, stand = true}) => {
  const pose = useMemo(() => (stand ? standPose() : undefined), [stand]);
  const left = (ORIGIN[0] + canvasOffsetX(T)) / HORSE.pxu;
  const top = HORSE.groundV + (ORIGIN[1] - HORSE.ground) / HORSE.pxu;
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', left: 40 - left, top: 40 - top}}>
        <HorseMascot T={T} eyeT={eyeT ?? T} pose={pose} />
      </div>
    </AbsoluteFill>
  );
};
