import React, {useMemo} from 'react';
import {project, useStory} from '../lib/story';
import {rng} from '../lib/math';
import {FPS, W, H} from '../lib/timeline';

type Clump = {u: number; blades: {dx: number; h: number; w: number; bend: number; p: number}[]; glow: boolean};
const makeClumps = (us: number[], seed: number, hMin: number, hMax: number): Clump[] => {
  const r = rng(seed);
  return us.map((u) => ({
    u,
    glow: r() > 0.45,
    blades: Array.from({length: 7 + Math.floor(r() * 6)}, () => ({dx: (r() - 0.5) * 120, h: hMin + r() * (hMax - hMin), w: 5 + r() * 7, bend: (r() - 0.5) * 70, p: r() * 6.28})),
  }));
};

/** near foreground grass (z<1): projected per element so it can be huge without giant filtered layers */
export const NearPlants: React.FC<{z: number; us: number[]; seed: number; hMin: number; hMax: number; dof: number; baseV?: number; color?: string; id: string; rim?: string; rimO?: number; glow?: boolean}> = ({
  z,
  us,
  seed,
  hMin,
  hMax,
  dof,
  baseV = 1125,
  color = '#140D24',
  id,
  rim = '#F0A07A',
  rimO = 0.55,
  glow = true,
}) => {
  const {cam, T} = useStory();
  const clumps = useMemo(() => makeClumps(us, seed, hMin, hMax), [us, seed, hMin, hMax]);
  const pxPerFrame = Math.abs(cam.vx / (z - cam.z)) / FPS;
  const mb = Math.min(26, pxPerFrame * 0.22);
  const sx = Math.sqrt(dof * dof + mb * mb);
  return (
    <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
      <defs>
        <filter id={`fg-${id}`} filterUnits="userSpaceOnUse" x={-300} y={-300} width={W + 600} height={H + 600} colorInterpolationFilters="sRGB">
          <feGaussianBlur stdDeviation={`${sx.toFixed(2)} ${dof.toFixed(2)}`} />
        </filter>
        <radialGradient id={`glow-${id}`}>
          <stop offset={0} stopColor="#FFE3B0" stopOpacity={0.95} />
          <stop offset={1} stopColor="#FFB066" stopOpacity={0} />
        </radialGradient>
      </defs>
      <g filter={`url(#fg-${id})`}>
        {clumps.map((c, ci) => {
          const p = project(cam, z, c.u, baseV);
          if (p.x < -500 || p.x > W + 500) return null;
          return (
            <g key={ci} transform={`translate(${p.x.toFixed(1)} ${p.y.toFixed(1)}) scale(${p.k.toFixed(4)})`}>
              {c.blades.map((b, bi) => {
                const sway = Math.sin(T * 1.25 + b.p + ci) * 7 + Math.sin(T * 2.7 + b.p) * 2.5;
                const tipX = b.dx + b.bend + sway;
                return (
                  <g key={bi}>
                    <path d={`M ${b.dx - b.w} 0 Q ${b.dx - b.w * 0.3 + b.bend * 0.45} ${-b.h * 0.55} ${tipX} ${-b.h} Q ${b.dx + b.w * 0.5 + b.bend * 0.45} ${-b.h * 0.55} ${b.dx + b.w} 0 Z`} fill={color} />
                    <path d={`M ${b.dx + b.w * 0.4 + b.bend * 0.45} ${-b.h * 0.5} Q ${tipX * 0.7 + b.dx * 0.3} ${-b.h * 0.85} ${tipX} ${-b.h}`} stroke={rim} strokeWidth={1.6} fill="none" opacity={rimO} />
                    {glow && c.glow && bi % 3 === 0 ? <circle cx={tipX} cy={-b.h - 4} r={10} fill={`url(#glow-${id})`} /> : null}
                  </g>
                );
              })}
            </g>
          );
        })}
      </g>
    </svg>
  );
};

/** floating dust / pollen motes at many depths, lit by the low sun */
export const Motes: React.FC<{count: number; zMin: number; zMax: number; seed: number; vMin?: number; vMax?: number; warmP?: number; warmC?: string; coolC?: string; o?: number}> = ({
  count,
  zMin,
  zMax,
  seed,
  vMin = 150,
  vMax = 900,
  warmP = 0.75,
  warmC = '#FFD9A6',
  coolC = '#BFEFFF',
  o = 0.75,
}) => {
  const {cam, T} = useStory();
  const motes = useMemo(() => {
    const r = rng(seed);
    return Array.from({length: count}, () => {
      const z = zMin + r() * (zMax - zMin);
      return {z, u: -300 + r() * (2500 + 1900 / z), v: vMin + r() * (vMax - vMin), s: 1 + r() * 2.2, p: r() * 6.28, f: 0.3 + r() * 0.8, warm: r() > 1 - warmP};
    });
  }, [count, zMin, zMax, seed, vMin, vMax, warmP]);
  return (
    <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
      {motes.map((m, i) => {
        const u = m.u - T * 22 + Math.sin(T * m.f + m.p) * 18;
        const v = m.v - T * 6 + Math.cos(T * m.f * 0.8 + m.p) * 12;
        const p = project(cam, m.z, u, v);
        if (p.x < -40 || p.x > W + 40 || p.y < -40 || p.y > H + 40) return null;
        const size = (m.s * p.k) / Math.sqrt(m.z);
        const tw = 0.45 + 0.55 * Math.pow(Math.max(0, Math.sin(T * (1 + m.f) + m.p)), 2);
        const blur = Math.abs(1 / m.z - 1) * 2.2;
        const r = size + blur * 1.6;
        return <circle key={i} cx={p.x} cy={p.y} r={r} fill={m.warm ? warmC : coolC} opacity={(tw * o * size) / r} />;
      })}
    </svg>
  );
};

/** big bokeh orbs very close to the lens */
export const Bokeh: React.FC<{seed: number; count: number; z: number; c0?: string; c1?: string; gain?: number}> = ({seed, count, z, c0 = '#FFD7A0', c1 = '#FFC489', gain = 1}) => {
  const {cam, T} = useStory();
  const orbs = useMemo(() => {
    const r = rng(seed);
    return Array.from({length: count}, () => ({u: -200 + r() * 7000, v: 120 + r() * 860, r: 26 + r() * 50, p: r() * 6.28, o: 0.05 + r() * 0.1}));
  }, [seed, count]);
  return (
    <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
      <defs>
        <radialGradient id="bokehG">
          <stop offset={0} stopColor={c0} stopOpacity={0.9} />
          <stop offset={0.75} stopColor={c1} stopOpacity={0.6} />
          <stop offset={1} stopColor={c1} stopOpacity={0} />
        </radialGradient>
      </defs>
      {orbs.map((o, i) => {
        const p = project(cam, z, o.u - T * 30, o.v + Math.sin(T * 0.5 + o.p) * 20);
        if (p.x < -200 || p.x > W + 200) return null;
        return <circle key={i} cx={p.x} cy={p.y} r={o.r * p.k} fill="url(#bokehG)" opacity={gain * o.o * (0.7 + 0.3 * Math.sin(T + o.p))} />;
      })}
    </svg>
  );
};

/** flock of loose pages gliding like birds across the far sky */
export const PageFlock: React.FC = () => {
  const {cam, T} = useStory();
  const pages = useMemo(() => {
    const r = rng(808);
    return Array.from({length: 7}, (_, i) => ({u0: -300 + i * 160 + r() * 120, v: 150 + r() * 110 + (i % 2) * 300 * (r() > 0.6 ? 1 : 0), sp: 26 + r() * 30, f: 2.2 + r() * 1.4, p: r() * 6.28, s: 0.7 + r() * 0.5, z: 5 + r() * 2}));
  }, []);
  return (
    <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
      {pages.map((pg, i) => {
        const u = pg.u0 + T * pg.sp;
        const v = pg.v + Math.sin(T * 0.9 + pg.p) * 10;
        const p = project(cam, pg.z, u, v);
        const flap = Math.sin(T * pg.f * Math.PI * 2 + pg.p);
        const s = pg.s * p.k;
        return (
          <g key={i} transform={`translate(${p.x} ${p.y}) scale(${s}) rotate(${-8 + flap * 4})`} opacity={0.82}>
            <path d={`M 0 0 L -12 ${-8 * flap} L -11 ${-8 * flap + 6} L 0 6 Z`} fill="#EAD7BD" />
            <path d={`M 0 0 L 12 ${-8 * flap} L 11 ${-8 * flap + 6} L 0 6 Z`} fill="#D6BE9E" />
            <path d="M 0 0 L 0 6" stroke="#B89A78" strokeWidth={0.8} />
          </g>
        );
      })}
    </svg>
  );
};
