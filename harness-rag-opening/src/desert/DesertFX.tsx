import React, {useMemo} from 'react';
import {useStory} from '../lib/story';
import {rng} from '../lib/math';
import {H, W} from '../lib/timeline';

/**
 * Ground-hugging blowing sand (saltation streaks) racing downwind (to the left) at several depths.
 * Each streak breathes in and out; positions wrap around the view so the field never runs out.
 */
export const SandDrift: React.FC<{id: string; seed: number; count: number; zMin: number; zMax: number; vMin: number; vMax: number; color: string; o: number; blur?: number}> = ({
  id,
  seed,
  count,
  zMin,
  zMax,
  vMin,
  vMax,
  color,
  o,
  blur = 1.6,
}) => {
  const {cam, T} = useStory();
  const streaks = useMemo(() => {
    const r = rng(seed);
    return Array.from({length: count}, () => ({z: zMin + r() * (zMax - zMin), u: r(), v: vMin + r() * (vMax - vMin), L: 90 + r() * 230, sp: 240 + r() * 460, f: 0.22 + r() * 0.42, p: r(), th: 0.8 + r() * 1.9}));
  }, [seed, count, zMin, zMax, vMin, vMax]);
  const span = W + 900;
  return (
    <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
      <defs>
        <linearGradient id={`sd-${id}`} x1="0" y1="0" x2="1" y2="0">
          <stop offset={0} stopColor={color} stopOpacity={0} />
          <stop offset={0.3} stopColor={color} stopOpacity={1} />
          <stop offset={1} stopColor={color} stopOpacity={0} />
        </linearGradient>
        <filter id={`sdb-${id}`} filterUnits="userSpaceOnUse" x={-50} y={vMin - 200} width={W + 100} height={vMax - vMin + 400}>
          <feGaussianBlur stdDeviation={`${blur} ${(blur * 0.35).toFixed(2)}`} />
        </filter>
      </defs>
      <g filter={`url(#sdb-${id})`}>
        {streaks.map((s, i) => {
          const d = s.z - cam.z;
          const k = s.z / d;
          const life = (T * s.f + s.p) % 1;
          const a = Math.sin(Math.PI * life);
          if (a < 0.03) return null;
          const wx = s.u * span - s.sp * T;
          const sx0 = W / 2 + (wx - W / 2) * k - cam.x / d;
          const sx = (((sx0 % span) + span) % span) - 450;
          const sy = H / 2 + (s.v - H / 2) * k - cam.y / d;
          const L = s.L * k;
          const th = s.th * k;
          return (
            <path
              key={i}
              d={`M ${sx.toFixed(1)} ${sy.toFixed(1)} Q ${(sx + L * 0.5).toFixed(1)} ${(sy - th).toFixed(1)} ${(sx + L).toFixed(1)} ${(sy + 0.3).toFixed(1)} Q ${(sx + L * 0.5).toFixed(1)} ${(sy + th * 0.5).toFixed(1)} ${sx.toFixed(1)} ${sy.toFixed(1)} Z`}
              fill={`url(#sd-${id})`}
              opacity={(a * o).toFixed(3)}
            />
          );
        })}
      </g>
    </svg>
  );
};
