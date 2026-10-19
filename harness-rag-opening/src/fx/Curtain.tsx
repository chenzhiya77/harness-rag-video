import React from 'react';
import {clamp, rng, smoothstep} from '../lib/math';
import {BEAT, curtainX, H} from '../lib/timeline';

/** the curtain edge: leads at the horse's tail height, lags top & bottom, ripples like cloth */
export const edgeX = (y: number, T: number) => {
  const c = curtainX(T);
  const bow = -84 * Math.pow((y - 640) / 600, 2);
  const w = 9 * Math.sin(y / 68 + T * 7.5) + 5 * Math.sin(y / 29 - T * 12) + 3 * Math.sin(y / 13 + T * 19);
  return c + bow + w;
};
const YS = Array.from({length: 49}, (_, i) => -40 + i * 25);

export const curtainActive = (T: number) => T >= BEAT.curtainStart;
export const curtainGone = (T: number) => Math.min(...YS.map((y) => edgeX(y, T))) > 2000;

/** clip-path that keeps the world on the right of the edge */
export const curtainClip = (T: number) => {
  if (!curtainActive(T)) return undefined;
  const pts = YS.map((y) => `${edgeX(y, T).toFixed(1)}px ${y}px`);
  return `polygon(${pts.join(', ')}, 2600px ${YS[YS.length - 1]}px, 2600px ${YS[0]}px)`;
};

const pathAt = (T: number, dx: number, amp = 0) =>
  YS.map((y, i) => `${i ? 'L' : 'M'} ${(edgeX(y, T) + dx + amp * Math.sin(y / 45 + T * 6 + dx)).toFixed(1)} ${y}`).join(' ');

/** cloth folds on the world side of the edge (drawn inside the clipped world) */
export const CurtainFolds: React.FC<{T: number}> = ({T}) => {
  if (!curtainActive(T)) return null;
  const folds = [
    {dx: 6, w: 14, c: '#08051A', o: 0.55},
    {dx: 24, w: 18, c: '#FFE2B0', o: 0.1},
    {dx: 48, w: 26, c: '#08051A', o: 0.28},
    {dx: 82, w: 30, c: '#FFE2B0', o: 0.07},
    {dx: 124, w: 46, c: '#08051A', o: 0.16},
  ];
  return (
    <svg width={2600} height={H} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
      <defs>
        <filter id="foldBlur" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="7 2" />
        </filter>
      </defs>
      <g filter="url(#foldBlur)">
        {folds.map((f, i) => (
          <path key={i} d={pathAt(T, f.dx, 4 + i * 2)} stroke={f.c} strokeWidth={f.w} fill="none" opacity={f.o} />
        ))}
      </g>
    </svg>
  );
};

/** golden hem + shed sparkles (on top of everything in the world) */
export const CurtainHem: React.FC<{T: number}> = ({T}) => {
  if (!curtainActive(T) || curtainGone(T)) return null;
  const sparks: React.ReactNode[] = [];
  const r = rng(99);
  for (let i = 0; i < 90; i++) {
    const ts = BEAT.curtainStart + r() * 1.7;
    const y0 = -20 + r() * (H + 40);
    const life = 0.5 + r() * 0.7;
    const drift = 20 + r() * 50;
    const sz = 1.4 + r() * 2.6;
    const age = T - ts;
    if (age < 0 || age > life) continue;
    const x = edgeX(y0, ts) - drift * age - 4;
    const y = y0 + 70 * age * age + 10 * age;
    const o = Math.sin((Math.PI * age) / life) * 0.9;
    sparks.push(<circle key={i} cx={x.toFixed(1)} cy={y.toFixed(1)} r={sz.toFixed(2)} fill="#FFE8B6" opacity={o.toFixed(3)} />);
  }
  const o = smoothstep(BEAT.curtainStart, BEAT.curtainStart + 0.1, T);
  return (
    <svg width={2600} height={H} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
      <defs>
        <filter id="hemGlow" x="-50%" y="-10%" width="200%" height="120%">
          <feGaussianBlur stdDeviation="6" />
        </filter>
      </defs>
      <g opacity={o}>
        <path d={pathAt(T, 0)} stroke="#FFB860" strokeWidth={16} fill="none" opacity={0.35} filter="url(#hemGlow)" />
        <path d={pathAt(T, 0)} stroke="#FFE7B8" strokeWidth={2.6} fill="none" opacity={0.95} />
        <path d={pathAt(T, 4)} stroke="#FFC46B" strokeWidth={1.4} fill="none" opacity={0.6} strokeDasharray="2 9" />
      </g>
      {sparks}
    </svg>
  );
};

/** shadow the curtain casts onto the stage (drawn above the stage, below the world) */
export const CurtainShadow: React.FC<{T: number}> = ({T}) => {
  if (!curtainActive(T) || curtainGone(T)) return null;
  const d = YS.map((y, i) => `${i ? 'L' : 'M'} ${(edgeX(y, T) - 70).toFixed(1)} ${y}`).join(' ');
  return (
    <svg width={2600} height={H} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
      <defs>
        <filter id="shadowBlur" x="-50%" y="-10%" width="200%" height="120%">
          <feGaussianBlur stdDeviation="34 4" />
        </filter>
      </defs>
      <path d={d} stroke="#04020F" strokeWidth={130} fill="none" opacity={0.6 * clamp((T - BEAT.curtainStart) / 0.1)} filter="url(#shadowBlur)" />
    </svg>
  );
};
