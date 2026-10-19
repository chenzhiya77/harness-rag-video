import React, {useMemo} from 'react';
import {Layer, useStory} from '../lib/story';
import {fbm1, rng} from '../lib/math';

/** ridge path helper */
const ridgePath = (x0: number, x1: number, f: (x: number) => number, bottom: number, step = 8) => {
  let d = `M ${x0} ${bottom} L ${x0} ${f(x0).toFixed(1)}`;
  for (let x = x0 + step; x <= x1; x += step) d += ` L ${x} ${f(x).toFixed(1)}`;
  d += ` L ${x1} ${bottom} Z`;
  return d;
};
const ridgeLine = (x0: number, x1: number, f: (x: number) => number, step = 8) => {
  let d = `M ${x0} ${f(x0).toFixed(1)}`;
  for (let x = x0 + step; x <= x1; x += step) d += ` L ${x} ${f(x).toFixed(1)}`;
  return d;
};

// ------------------------------------------------------------- far: mountains + book mesas + destination tower
const farRidge = (x: number) => 612 - 62 * Math.max(0, fbm1(x / 230, 21) + 0.25) - 18 * fbm1(x / 70, 22);
type Mesa = {x0: number; x1: number; top: number; seed: number};
const MESAS: Mesa[] = [
  {x0: 120, x1: 470, top: 528, seed: 1},
  {x0: 1080, x1: 1290, top: 560, seed: 2},
  {x0: 1640, x1: 2010, top: 512, seed: 3},
];
const MesaShape: React.FC<{m: Mesa}> = ({m}) => {
  const slabs = useMemo(() => {
    const r = rng(m.seed + 40);
    const out: {y: number; h: number; dx0: number; dx1: number; c: string}[] = [];
    let y = m.top;
    const cols = ['#8E6C9E', '#7F6194', '#9A759F', '#86679A', '#93709C'];
    let i = 0;
    while (y < 700) {
      const h = 14 + r() * 16;
      out.push({y, h, dx0: (r() - 0.5) * 22 - i * 4, dx1: (r() - 0.5) * 22 + i * 4, c: cols[i % cols.length]});
      y += h;
      i++;
    }
    return out;
  }, [m]);
  return (
    <g>
      {slabs.map((s, i) => (
        <g key={i}>
          <rect x={m.x0 + s.dx0} y={s.y} width={m.x1 - m.x0 + s.dx1 - s.dx0} height={s.h + 1} rx={3} fill={s.c} />
          <rect x={m.x1 + s.dx1 - 7} y={s.y + 1} width={6} height={s.h - 1} rx={2} fill="#FFC9A6" opacity={0.42} />
          <rect x={m.x0 + s.dx0} y={s.y} width={m.x1 - m.x0 + s.dx1 - s.dx0} height={1.4} fill="#FFD8B8" opacity={0.25} />
        </g>
      ))}
    </g>
  );
};

export const FarMountains: React.FC = () => {
  const {T} = useStory();
  const beacon = 0.75 + 0.25 * Math.sin(T * 2.4);
  const beamA = 196 + Math.sin(T * 0.45) * 16;
  const tx = 1820;
  const ty = 512;
  return (
    <Layer z={7} id="far" dof={1.6} mblur bounds={[-500, 2700, -350, 1100]}>
      <defs>
        <linearGradient id="farG" x1="0" y1="500" x2="0" y2="720" gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor="#8A6A9C" />
          <stop offset={0.6} stopColor="#AE7A97" />
          <stop offset={1} stopColor="#E3998E" />
        </linearGradient>
        <linearGradient id="hazeG" x1="0" y1="560" x2="0" y2="720" gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor="#FFB98C" stopOpacity={0} />
          <stop offset={1} stopColor="#FFC596" stopOpacity={0.75} />
        </linearGradient>
        <radialGradient id="beaconG">
          <stop offset={0} stopColor="#FFF4D6" stopOpacity={1} />
          <stop offset={0.35} stopColor="#FFD08A" stopOpacity={0.55} />
          <stop offset={1} stopColor="#FFB060" stopOpacity={0} />
        </radialGradient>
        <linearGradient id="beamG" x1="0" y1="0" x2="1" y2="0">
          <stop offset={0} stopColor="#FFE3B0" stopOpacity={0.5} />
          <stop offset={1} stopColor="#FFE3B0" stopOpacity={0} />
        </linearGradient>
      </defs>
      <path d={ridgePath(-500, 2700, farRidge, 1100)} fill="url(#farG)" />
      <path d={ridgeLine(-500, 2700, farRidge)} stroke="#FFCFAE" strokeWidth={1.4} fill="none" opacity={0.35} />
      {MESAS.map((m) => (
        <MesaShape key={m.seed} m={m} />
      ))}
      {/* destination: the library-lighthouse */}
      <g opacity={0.5}>
        <g transform={`translate(${tx} ${ty - 128}) rotate(${beamA})`}>
          <polygon points="0,0 1300,-46 1300,46" fill="url(#beamG)" />
        </g>
      </g>
      <g>
        <path d={`M ${tx - 15} ${ty} L ${tx - 10} ${ty - 104} L ${tx + 10} ${ty - 104} L ${tx + 15} ${ty} Z`} fill="#6E5288" />
        <rect x={tx - 13} y={ty - 112} width={26} height={9} rx={2} fill="#7B5D92" />
        <path d={`M ${tx - 11} ${ty - 112} Q ${tx} ${ty - 142} ${tx + 11} ${ty - 112} Z`} fill="#6E5288" />
        <rect x={tx + 9} y={ty - 104} width={4} height={104} fill="#FFC6A0" opacity={0.45} />
        {[0, 1, 2].map((i) => (
          <rect key={i} x={tx - 3} y={ty - 86 + i * 26} width={6} height={9} rx={2} fill="#FFD9A0" opacity={0.75} />
        ))}
        <circle cx={tx} cy={ty - 124} r={70 * beacon} fill="url(#beaconG)" />
        <circle cx={tx} cy={ty - 124} r={4.5} fill="#FFF6DE" />
      </g>
      <rect x={-500} y={560} width={3200} height={540} fill="url(#hazeG)" />
    </Layer>
  );
};

// ------------------------------------------------------------- mid-far hills with tiny trees and a lantern path
const mfRidge = (x: number) => 688 - 40 * fbm1(x / 360, 31) - 16 * fbm1(x / 110, 32);
export const MidFarHills: React.FC = () => {
  const {T} = useStory();
  const trees = useMemo(() => {
    const r = rng(77);
    const out: {x: number; s: number; type: number}[] = [];
    for (let x = -350; x < 2900; x += 30 + r() * 70) out.push({x, s: 0.6 + r() * 0.8, type: r() > 0.5 ? 1 : 0});
    return out;
  }, []);
  const lanterns = useMemo(() => {
    const out: {x: number; y: number; p: number}[] = [];
    for (let i = 0; i < 12; i++) {
      const x = 760 + i * 120 + Math.sin(i * 1.7) * 30;
      out.push({x, y: mfRidge(x) + 26 + Math.sin(i * 2.1) * 10 + i * 0.5, p: i * 1.3});
    }
    return out;
  }, []);
  return (
    <Layer z={3.8} id="midfar" dof={1.1} mblur bounds={[-500, 3000, 400, 1150]}>
      <defs>
        <linearGradient id="mfG" x1="0" y1="630" x2="0" y2="800" gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor="#62487D" />
          <stop offset={1} stopColor="#3F2F63" />
        </linearGradient>
        <radialGradient id="lanternG">
          <stop offset={0} stopColor="#FFE7B8" stopOpacity={1} />
          <stop offset={1} stopColor="#FFB86B" stopOpacity={0} />
        </radialGradient>
      </defs>
      <path d={ridgePath(-500, 3000, mfRidge, 1150)} fill="url(#mfG)" />
      {trees.map((t, i) => {
        const y = mfRidge(t.x) + 3;
        const h = 18 * t.s;
        return t.type ? (
          <g key={i}>
            <rect x={t.x - 1} y={y - h * 0.5} width={2} height={h * 0.5} fill="#3D2C5C" />
            <circle cx={t.x} cy={y - h * 0.75} r={h * 0.42} fill="#4A3768" />
            <path d={`M ${t.x + h * 0.15} ${y - h * 1.12} A ${h * 0.42} ${h * 0.42} 0 0 1 ${t.x + h * 0.42} ${y - h * 0.7}`} stroke="#F6A986" strokeWidth={1.4} fill="none" opacity={0.6} />
          </g>
        ) : (
          <g key={i}>
            <path d={`M ${t.x} ${y - h * 1.3} L ${t.x + h * 0.33} ${y} L ${t.x - h * 0.33} ${y} Z`} fill="#46345F" />
            <path d={`M ${t.x} ${y - h * 1.3} L ${t.x + h * 0.33} ${y}`} stroke="#F6A986" strokeWidth={1.2} opacity={0.55} />
          </g>
        );
      })}
      <path d={ridgeLine(-500, 3000, mfRidge)} stroke="#FFB48C" strokeWidth={1.6} fill="none" opacity={0.5} />
      <path d={`M 700 790 C 900 760 980 740 1100 735 S 1400 718 1560 712 S 1900 700 2100 702`} stroke="#F2A58A" strokeWidth={2} fill="none" opacity={0.28} strokeDasharray="10 7" />
      {lanterns.map((l, i) => {
        const o = 0.7 + 0.3 * Math.sin(T * 3 + l.p);
        return (
          <g key={i} opacity={o}>
            <circle cx={l.x} cy={l.y} r={11} fill="url(#lanternG)" />
            <circle cx={l.x} cy={l.y} r={1.8} fill="#FFF3D6" />
          </g>
        );
      })}
    </Layer>
  );
};

// ------------------------------------------------------------- fog bands
export const FogBand: React.FC<{z: number; y: number; id: string; color: string; o: number; seed: number; dof?: number}> = ({z, y, id, color, o, seed, dof = 9}) => {
  const {T} = useStory();
  const blobs = useMemo(() => {
    const r = rng(seed);
    return Array.from({length: 16}, () => ({x: -600 + r() * 4600, rx: 260 + r() * 420, ry: 16 + r() * 26, dy: (r() - 0.5) * 20, p: r() * 6}));
  }, [seed]);
  return (
    <Layer z={z} id={id} dof={dof} bounds={[-900, 4600, y - 200, y + 200]}>
      {blobs.map((b, i) => (
        <ellipse key={i} cx={b.x - T * 14 + Math.sin(T * 0.4 + b.p) * 10} cy={y + b.dy} rx={b.rx} ry={b.ry} fill={color} opacity={o * (0.7 + 0.3 * Math.sin(T * 0.5 + b.p))} />
      ))}
    </Layer>
  );
};

// ------------------------------------------------------------- mid hills with trees and fallen giant books
const midRidge = (x: number) => 742 - 52 * fbm1(x / 520, 41) - 20 * fbm1(x / 150, 42);
type Tree = {x: number; s: number; seed: number};
const RoundTree: React.FC<{t: Tree; sway: number}> = ({t, sway}) => {
  const y = midRidge(t.x) + 6;
  const blobs = useMemo(() => {
    const r = rng(t.seed);
    return Array.from({length: 5}, () => ({dx: (r() - 0.5) * 46 * t.s, dy: -r() * 30 * t.s, r: (16 + r() * 14) * t.s}));
  }, [t]);
  const h = 58 * t.s;
  return (
    <g transform={`rotate(${sway} ${t.x} ${y})`}>
      <path d={`M ${t.x - 3 * t.s} ${y} L ${t.x - 2} ${y - h} L ${t.x + 2} ${y - h} L ${t.x + 3 * t.s} ${y} Z`} fill="#2A2046" />
      {blobs.map((b, i) => (
        <circle key={i} cx={t.x + b.dx} cy={y - h + b.dy} r={b.r} fill="#33285A" />
      ))}
      {blobs.map((b, i) => (
        <path key={`r${i}`} d={`M ${t.x + b.dx + b.r * 0.2} ${y - h + b.dy - b.r * 0.98} A ${b.r} ${b.r} 0 0 1 ${t.x + b.dx + b.r * 0.98} ${y - h + b.dy + b.r * 0.2}`} stroke="#EE9C78" strokeWidth={2.2} fill="none" opacity={0.55} />
      ))}
    </g>
  );
};
export const MidHills: React.FC = () => {
  const {T} = useStory();
  const trees = useMemo<Tree[]>(() => {
    const r = rng(91);
    const out: Tree[] = [];
    for (let x = -300; x < 3400; x += 140 + r() * 260) out.push({x, s: 0.6 + r() * 0.7, seed: Math.floor(r() * 1000)});
    return out;
  }, []);
  return (
    <Layer z={1.9} id="mid" dof={0.6} mblur bounds={[-500, 3500, 450, 1200]}>
      <defs>
        <linearGradient id="midG" x1="0" y1="680" x2="0" y2="830" gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor="#3D2F61" />
          <stop offset={1} stopColor="#271E45" />
        </linearGradient>
      </defs>
      <path d={ridgePath(-500, 3500, midRidge, 1200)} fill="url(#midG)" />
      <path d={ridgeLine(-500, 3500, midRidge)} stroke="#F2A07C" strokeWidth={2} fill="none" opacity={0.5} />
      {/* fallen giant books — the land is made of knowledge */}
      {[
        {x: 1240, a: -14, w: 74, h: 98, c: '#5B3A62'},
        {x: 2380, a: 8, w: 120, h: 34, c: '#3E4E72'},
        {x: 380, a: 18, w: 58, h: 80, c: '#6A3D48'},
      ].map((b, i) => {
        const y = midRidge(b.x) + 10;
        return (
          <g key={i} transform={`rotate(${b.a} ${b.x} ${y})`}>
            <rect x={b.x - b.w / 2} y={y - b.h} width={b.w} height={b.h} rx={4} fill={b.c} />
            <rect x={b.x + b.w / 2 - 8} y={y - b.h + 3} width={7} height={b.h - 6} fill="#D9C4B0" opacity={0.6} />
            <rect x={b.x - b.w / 2 + 6} y={y - b.h} width={3} height={b.h} fill="#E8B77A" opacity={0.5} />
            <rect x={b.x - b.w / 2} y={y - b.h} width={b.w} height={2} fill="#FFC9A0" opacity={0.5} />
          </g>
        );
      })}
      {trees.map((t, i) => (
        <RoundTree key={i} t={t} sway={Math.sin(T * 0.9 + i) * 0.8} />
      ))}
    </Layer>
  );
};
