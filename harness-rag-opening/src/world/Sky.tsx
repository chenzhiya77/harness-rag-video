import React, {useMemo} from 'react';
import {Layer, useStory} from '../lib/story';
import {rng, fbm1} from '../lib/math';

const SKY_STOPS: [number, string][] = [
  [-200, '#090720'],
  [80, '#13103A'],
  [280, '#272061'],
  [430, '#45317A'],
  [545, '#7A467F'],
  [615, '#B6607A'],
  [668, '#E5886D'],
  [705, '#FBB57C'],
  [738, '#FFDDA2'],
  [900, '#FFE8B8'],
];
export const SUN = {x: 1490, y: 706, r: 44};

export const Sky: React.FC = () => {
  const {T} = useStory();
  const stars = useMemo(() => {
    const r = rng(11);
    return Array.from({length: 110}, () => {
      const y = -150 + Math.pow(r(), 1.6) * 520;
      return {x: -150 + r() * 2220, y, s: 0.5 + r() * 1.5, p: r() * 6.28, f: 0.5 + r() * 1.8};
    });
  }, []);
  const rays = useMemo(() => {
    const r = rng(5);
    return Array.from({length: 11}, (_, i) => ({a: 188 + i * 15.5 + (r() - 0.5) * 8, w: 1.6 + r() * 3.6, o: 0.05 + r() * 0.07, p: r() * 6.28}));
  }, []);
  return (
    <Layer z={Infinity} id="sky" bounds={[-200, 2120, -200, 1280]}>
      <defs>
        <linearGradient id="skyG" x1="0" y1="-200" x2="0" y2="900" gradientUnits="userSpaceOnUse">
          {SKY_STOPS.map(([y, c]) => (
            <stop key={y} offset={(y + 200) / 1100} stopColor={c} />
          ))}
        </linearGradient>
        <radialGradient id="sunHalo" cx={SUN.x} cy={SUN.y} r={760} gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor="#FFC98E" stopOpacity={0.55} />
          <stop offset={0.25} stopColor="#FF9E6E" stopOpacity={0.22} />
          <stop offset={1} stopColor="#FF7A6E" stopOpacity={0} />
        </radialGradient>
        <radialGradient id="sunCore" cx={SUN.x} cy={SUN.y} r={150} gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor="#FFF7E4" stopOpacity={1} />
          <stop offset={0.3} stopColor="#FFE9BE" stopOpacity={0.85} />
          <stop offset={1} stopColor="#FFC98E" stopOpacity={0} />
        </radialGradient>
        <linearGradient id="rayG" x1="0" y1="0" x2="1" y2="0">
          <stop offset={0} stopColor="#FFE2B5" stopOpacity={1} />
          <stop offset={1} stopColor="#FFE2B5" stopOpacity={0} />
        </linearGradient>
      </defs>
      <rect x={-200} y={-200} width={2320} height={1480} fill="url(#skyG)" />
      {/* stars, fading toward the glow */}
      {stars.map((s, i) => {
        const tw = 0.55 + 0.45 * Math.sin(T * s.f * 2 + s.p);
        const fade = Math.max(0, 1 - (s.y + 150) / 560);
        return <circle key={i} cx={s.x} cy={s.y} r={s.s} fill="#FFF3E0" opacity={tw * fade * 0.9} />;
      })}
      {/* crepuscular rays */}
      <g>
        {rays.map((r, i) => {
          const a = r.a + Math.sin(T * 0.25 + r.p) * 1.2;
          const o = r.o * (0.75 + 0.25 * Math.sin(T * 0.6 + r.p));
          return (
            <g key={i} transform={`translate(${SUN.x} ${SUN.y}) rotate(${a})`} opacity={o}>
              <polygon points={`0,0 1700,${-r.w * 15} 1700,${r.w * 15}`} fill="url(#rayG)" />
            </g>
          );
        })}
      </g>
      <circle cx={SUN.x} cy={SUN.y} r={760} fill="url(#sunHalo)" />
      <circle cx={SUN.x} cy={SUN.y} r={150} fill="url(#sunCore)" />
      <circle cx={SUN.x} cy={SUN.y} r={SUN.r} fill="#FFF8EA" opacity={0.96} />
      <circle cx={SUN.x} cy={SUN.y} r={SUN.r * 0.82 + Math.sin(T * 2.3) * 0.8} fill="#FFFDF6" />
    </Layer>
  );
};

type Bank = {cx: number; cy: number; w: number; h: number; seed: number; top: string; lit: string; o: number};
const BANKS: Bank[] = [
  {cx: 520, cy: 175, w: 980, h: 70, seed: 3, top: '#2A2260', lit: '#7D4F86', o: 0.75},
  {cx: 1580, cy: 250, w: 900, h: 60, seed: 4, top: '#30276A', lit: '#94578A', o: 0.6},
  {cx: 300, cy: 545, w: 1100, h: 60, seed: 5, top: '#6E447E', lit: '#F0997C', o: 0.85},
  {cx: 1900, cy: 585, w: 1300, h: 70, seed: 6, top: '#8C4E7E', lit: '#FFC08A', o: 0.9},
  {cx: 1120, cy: 470, w: 700, h: 40, seed: 7, top: '#523873', lit: '#C9748A', o: 0.55},
];

const CloudBank: React.FC<{b: Bank; drift: number}> = ({b, drift}) => {
  const puffs = useMemo(() => {
    const r = rng(b.seed);
    return Array.from({length: 18}, () => {
      const x = b.cx + (r() - 0.5) * b.w;
      const edge = 1 - Math.pow(Math.abs(x - b.cx) / (b.w / 2), 2);
      return {x, y: b.cy + (r() - 0.5) * b.h * 0.35 - edge * b.h * 0.25, rx: 60 + r() * 130 * (0.4 + edge), ry: 9 + r() * 22 * (0.4 + edge)};
    });
  }, [b]);
  const gid = `cg${b.seed}`;
  return (
    <g transform={`translate(${drift} 0)`} opacity={b.o}>
      <defs>
        <linearGradient id={gid} x1="0" y1={b.cy - b.h * 0.6} x2="0" y2={b.cy + b.h * 0.35} gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor={b.top} />
          <stop offset={0.72} stopColor={b.top} />
          <stop offset={1} stopColor={b.lit} />
        </linearGradient>
      </defs>
      {puffs.map((p, i) => (
        <ellipse key={i} cx={p.x} cy={p.y} rx={p.rx} ry={p.ry} fill={`url(#${gid})`} />
      ))}
      {puffs.map((p, i) => (
        <ellipse key={`l${i}`} cx={p.x + 6} cy={p.y + p.ry * 0.55} rx={p.rx * 0.8} ry={2.2} fill={b.lit} opacity={0.55} />
      ))}
    </g>
  );
};

export const Clouds: React.FC = () => {
  const {T} = useStory();
  return (
    <Layer z={14} id="clouds" dof={1.2} bounds={[-600, 2900, -100, 800]}>
      {BANKS.map((b) => (
        <CloudBank key={b.seed} b={b} drift={-T * 9 + fbm1(T * 0.1, b.seed) * 6} />
      ))}
    </Layer>
  );
};
