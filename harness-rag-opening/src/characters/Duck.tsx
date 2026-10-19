import React from 'react';
import {chain, ribbon} from './geom';
import {DuckEye, DuckPose} from './duckMotion';
import {clamp, lerp} from '../lib/math';

/**
 * Golden duckling placeholder rig. Each <g> below maps 1:1 to a cut-out part of the
 * deer-flow-mascot duck (body / head / beak / eyes[*] / wings / legs / scarf / tuft / tail)
 * — swap the path for an <Img> at the same pivot and every animation keeps working.
 */
const C = {
  ink: '#2A1C2C',
  beak: '#FF9838',
  beakLo: '#E9741F',
  beakHi: '#FFC27E',
  leg: '#F0832B',
  foot: '#FF9A3C',
  footLo: '#D7671F',
  rim: '#FFF6D2',
  scarf: '#22B3A6',
  scarfLo: '#137269',
  scarfHi: '#7FE6D8',
  cheek: '#FF8B7A',
};

export const DuckDefs: React.FC = () => (
  <defs>
    <radialGradient id="dBody" cx={12} cy={-74} r={74} fx={24} fy={-84} gradientUnits="userSpaceOnUse">
      <stop offset={0} stopColor="#FFF2A8" />
      <stop offset={0.42} stopColor="#FFD24E" />
      <stop offset={1} stopColor="#E58F2A" />
    </radialGradient>
    <radialGradient id="dHead" cx={24} cy={-118} r={42} fx={30} fy={-124} gradientUnits="userSpaceOnUse">
      <stop offset={0} stopColor="#FFF5BC" />
      <stop offset={0.5} stopColor="#FFD858" />
      <stop offset={1} stopColor="#EC9F34" />
    </radialGradient>
    <linearGradient id="dWing" x1={0} y1={-16} x2={-10} y2={16} gradientUnits="userSpaceOnUse">
      <stop offset={0} stopColor="#FFE58A" />
      <stop offset={1} stopColor="#EFA436" />
    </linearGradient>
    <linearGradient id="dWingFar" x1={0} y1={-16} x2={-10} y2={16} gradientUnits="userSpaceOnUse">
      <stop offset={0} stopColor="#E7A73E" />
      <stop offset={1} stopColor="#B9702A" />
    </linearGradient>
  </defs>
);

const WING = 'M 4 -2 C -6 -15 -30 -17 -48 -9 C -57 -5 -59 4 -53 8 C -47 12 -41 10 -37 12 C -31 15 -23 14 -19 14 C -10 14 -2 10 4 -2 Z';
const PRIMARIES = [
  'M -44 -8 C -58 -14 -70 -12 -78 -6 C -70 -2 -58 -1 -46 0 Z',
  'M -44 -2 C -58 -4 -70 0 -76 6 C -66 8 -56 6 -46 4 Z',
  'M -42 4 C -54 6 -64 12 -68 18 C -58 18 -50 14 -42 9 Z',
];

const Wing: React.FC<{x: number; y: number; a: number; spread: number; far?: boolean; flap: number}> = ({x, y, a, spread, far, flap}) => {
  const sc = 1 + 0.32 * spread;
  const fill = far ? 'url(#dWingFar)' : 'url(#dWing)';
  const one = (ang: number, op: number, key: string) => (
    <g key={key} transform={`translate(${x} ${y}) rotate(${ang.toFixed(2)}) scale(${(sc * (far ? 0.92 : 1)).toFixed(3)} ${far ? 0.92 : 1})`} opacity={op}>
      {spread > 0.02
        ? PRIMARIES.map((d, i) => <path key={i} d={d} fill={far ? '#C27A2C' : '#F6B648'} opacity={clamp(spread * 1.4 - i * 0.12)} />)
        : null}
      <path d={WING} fill={fill} />
      {!far ? (
        <>
          <path d="M -20 1 C -30 3 -40 4 -49 2" stroke="#E2922F" strokeWidth={1.5} fill="none" opacity={0.75} strokeLinecap="round" />
          <path d="M -16 7 C -24 9 -32 10 -40 9" stroke="#E2922F" strokeWidth={1.3} fill="none" opacity={0.6} strokeLinecap="round" />
          <path d="M 2 -4 C -8 -14 -28 -16 -44 -10" stroke={C.rim} strokeWidth={2.2} fill="none" opacity={0.8} strokeLinecap="round" />
        </>
      ) : null}
    </g>
  );
  if (flap > 0.05) {
    return (
      <g>
        {one(a - 22, 0.22 * flap, 'g1')}
        {one(a + 22, 0.22 * flap, 'g2')}
        {one(a, 1, 'm')}
      </g>
    );
  }
  return one(a, 1, 'm');
};

const Foot: React.FC<{x: number; y: number; a: number; far?: boolean}> = ({x, y, a, far}) => (
  <g transform={`translate(${x.toFixed(2)} ${y.toFixed(2)}) rotate(${a.toFixed(1)})`}>
    <path d="M -3 -2.5 C 4 -4.5 14 -3.5 19.5 0.5 C 21 2.5 19.5 4.8 16 4.8 L -2 4.2 C -5.5 3.4 -5.6 -1.2 -3 -2.5 Z" fill={far ? '#D9762A' : C.foot} stroke={far ? '#B85A1C' : C.footLo} strokeWidth={1.1} />
    <path d="M 8 1 L 14 3.6 M 6 1.6 L 10 4.4" stroke={far ? '#B85A1C' : C.footLo} strokeWidth={1} strokeLinecap="round" />
  </g>
);

const legGeom = (p: DuckPose, far: boolean) => {
  const hip = far ? {x: 8, y: -24} : {x: -2, y: -22};
  const ph = p.legPhase * 2 * Math.PI + (far ? Math.PI : 0);
  switch (p.legs) {
    case 'run': {
      const stance = Math.sin(ph) >= 0;
      const ax = hip.x + 16 * Math.cos(ph);
      const ay = stance ? -3 : -3 - 13 * -Math.sin(ph);
      const fa = stance ? 0 : 38 * -Math.sin(ph) - 12;
      return {hip, ax, ay, fa};
    }
    case 'tuck':
      return {hip, ax: hip.x + 6, ay: -12, fa: 38};
    case 'dangle': {
      const sw = Math.sin(ph * 0.6 + (far ? 1 : 0)) * 3;
      return {hip, ax: hip.x - 1 + sw, ay: 2, fa: 62 + sw * 3};
    }
    case 'crouch':
      return {hip: {x: hip.x, y: hip.y + 6}, ax: hip.x - 2, ay: -3, fa: 0};
    case 'sit':
      return {hip, ax: hip.x + 18 + (far ? 6 : 0), ay: -14 - (far ? 2 : 0), fa: -24};
    default:
      return {hip, ax: hip.x - 2, ay: -3, fa: 0};
  }
};

const Leg: React.FC<{p: DuckPose; far?: boolean}> = ({p, far}) => {
  const g = legGeom(p, !!far);
  const op = 1 - 0.45 * p.spin;
  return (
    <g opacity={op}>
      <path d={`M ${g.hip.x} ${g.hip.y} L ${g.ax.toFixed(2)} ${g.ay.toFixed(2)}`} stroke={far ? '#C9671F' : C.leg} strokeWidth={5.5} strokeLinecap="round" />
      <Foot x={g.ax} y={g.ay} a={g.fa} far={far} />
    </g>
  );
};

const Eye: React.FC<{kind: DuckEye; lx: number; ly: number}> = ({kind, lx, ly}) => {
  const x = 30;
  const y = -110;
  const px = lx * 1.6;
  const py = ly * 1.8;
  switch (kind) {
    case 'blink':
      return <path d={`M ${x - 6.5} ${y + 1} Q ${x} ${y + 6} ${x + 6.5} ${y + 1}`} stroke={C.ink} strokeWidth={2.8} fill="none" strokeLinecap="round" />;
    case 'happy':
      return <path d={`M ${x - 7} ${y + 3} Q ${x} ${y - 8} ${x + 7} ${y + 3}`} stroke={C.ink} strokeWidth={3.2} fill="none" strokeLinecap="round" />;
    case 'squeeze':
      return (
        <path d={`M ${x - 6} ${y - 6} L ${x + 4} ${y} L ${x - 6} ${y + 6}`} stroke={C.ink} strokeWidth={3} fill="none" strokeLinecap="round" strokeLinejoin="round" />
      );
    case 'shock':
      return (
        <g>
          <ellipse cx={x} cy={y} rx={8.6} ry={10.4} fill="#FFFDF6" stroke={C.ink} strokeWidth={1.7} />
          <circle cx={x + lx * 3.6} cy={y + ly * 4.6} r={2.9} fill={C.ink} />
        </g>
      );
    case 'determined':
      return (
        <g>
          <ellipse cx={x + px} cy={y + py + 1} rx={6} ry={7.4} fill={C.ink} />
          <circle cx={x + px + 2.2} cy={y + py - 1.4} r={2.1} fill="#fff" />
          <path d={`M ${x - 10} ${y - 13} L ${x + 10} ${y - 5} L ${x + 10} ${y - 16} L ${x - 10} ${y - 16} Z`} fill="url(#dHead)" />
          <path d={`M ${x - 9} ${y - 11} L ${x + 8.5} ${y - 4.5}`} stroke={C.ink} strokeWidth={2.8} strokeLinecap="round" />
        </g>
      );
    case 'sparkle':
      return (
        <g>
          <ellipse cx={x + px * 0.6} cy={y + py * 0.6} rx={7.6} ry={9.6} fill={C.ink} />
          <circle cx={x + 2.6 + px * 0.6} cy={y - 3.4 + py * 0.6} r={3.3} fill="#fff" />
          <circle cx={x - 2.6 + px * 0.6} cy={y + 4 + py * 0.6} r={1.6} fill="#fff" />
          <path d={`M ${x + 6} ${y - 12} l 1.3 3.2 l 3.2 1.3 l -3.2 1.3 l -1.3 3.2 l -1.3 -3.2 l -3.2 -1.3 l 3.2 -1.3 Z`} fill="#FFF7C8" />
        </g>
      );
    default:
      return (
        <g>
          <ellipse cx={x + px} cy={y + py} rx={6.2} ry={8} fill={C.ink} />
          <circle cx={x + px + 2.3} cy={y + py - 2.8} r={2.5} fill="#fff" />
          <circle cx={x + px - 1.8} cy={y + py + 3} r={1.1} fill="#fff" opacity={0.8} />
        </g>
      );
  }
};

/** scarf tails: hang under gravity, stream against the relative wind, flutter */
const scarfTail = (p: DuckPose, T: number, far: boolean) => {
  const wx = -p.vx;
  const wy = -p.vy;
  const sp = Math.hypot(wx, wy);
  let aw = (Math.atan2(wy, wx) * 180) / Math.PI;
  if (aw < 45) aw += 360;
  const t = clamp(sp / 650);
  const baseA = lerp(100, aw, t) + (far ? -8 : 6);
  const amp = lerp(4, 16, t);
  const fr = lerp(1.2, 7.5, t);
  const ang: number[] = [];
  for (let i = 0; i < 7; i++) ang.push(baseA + amp * Math.sin(2 * Math.PI * fr * T - i * 0.95 + (far ? 1.7 : 0)) * (0.35 + i * 0.12) + (1 - t) * i * 3);
  const pts = chain({x: -12, y: -82}, ang, far ? 8.2 : 9);
  return ribbon(pts, [9, 9, 8.5, 8, 7, 5.5, 3.5, 1]);
};

export const Duck: React.FC<{p: DuckPose; T: number}> = ({p, T}) => {
  const sitDrop = 12 * p.sit;
  const tf = `translate(${p.x.toFixed(2)} ${p.y.toFixed(2)}) rotate(${p.rot.toFixed(2)} 0 -34) scale(${p.sx.toFixed(4)} ${p.sy.toFixed(4)})`;
  const tuftA = clamp(-p.vx / 90, -16, 4) + 4 * Math.sin(T * 9) * clamp(Math.abs(p.vx) / 600) + clamp(p.vy / 160, -10, 12);
  const tailA = 6 * Math.sin(T * 5.2) + (p.legs === 'run' ? 10 * Math.sin(2 * Math.PI * p.legPhase * 2) : 0);
  return (
    <g transform={tf}>
      {/* far leg + far wing + far scarf tail (behind the body) */}
      {p.legs !== 'sit' ? <Leg p={p} far /> : null}
      <g transform={`translate(0 ${sitDrop})`}>
        <path d={scarfTail(p, T, true)} fill={C.scarfLo} />
        <Wing x={4} y={-70} a={p.wingF} spread={p.spread} far flap={p.flap} />
        {/* tail tuft */}
        <g transform={`translate(-46 -62) rotate(${tailA.toFixed(1)})`}>
          <path d="M 2 2 C -8 -2 -17 -12 -19 -26 C -10 -22 -2 -16 6 -8 Z" fill="#F2AE3C" />
          <path d="M 4 0 C -4 -6 -10 -14 -13 -22" stroke={C.rim} strokeWidth={1.6} fill="none" opacity={0.7} />
        </g>
        {/* body */}
        <path d="M 38 -60 C 44 -34 26 -13 -2 -13 C -30 -13 -50 -28 -52 -50 C -54 -70 -36 -88 -12 -90 C 10 -92 34 -82 38 -60 Z" fill="url(#dBody)" />
        <ellipse cx={8} cy={-34} rx={25} ry={12} fill="#FFF4B8" opacity={0.5} />
        <path d="M 26 -84 C 38 -74 44 -54 36 -34" stroke={C.rim} strokeWidth={3} fill="none" opacity={0.8} strokeLinecap="round" />
        <path d="M -48 -40 C -40 -22 -22 -14 -2 -14" stroke="#B8661F" strokeWidth={4} fill="none" opacity={0.25} strokeLinecap="round" />
      </g>
      {/* spin blur (peel-out / hang-time) */}
      {p.spin > 0.02 ? (
        <g opacity={p.spin}>
          <ellipse cx={4} cy={-12} rx={21} ry={11} fill={C.foot} opacity={0.28} />
          <path d="M -14 -6 A 20 10 0 0 0 22 -6" stroke={C.footLo} strokeWidth={2} fill="none" opacity={0.6} strokeLinecap="round" />
          <path d="M -10 -17 A 16 7 0 0 1 18 -18" stroke={C.footLo} strokeWidth={1.6} fill="none" opacity={0.45} strokeLinecap="round" />
        </g>
      ) : null}
      {p.legs !== 'sit' ? <Leg p={p} /> : null}
      <g transform={`translate(0 ${sitDrop})`}>
        {p.legs === 'sit' ? (
          <>
            <Foot x={14} y={-14} a={-26} far />
            <Foot x={22} y={-12} a={-20} />
          </>
        ) : null}
        {/* head */}
        <g transform={`rotate(${p.head.toFixed(2)} 10 -80)`}>
          <circle cx={16} cy={-104} r={31} fill="url(#dHead)" />
          <path d="M 30 -131 C 44 -124 50 -110 46 -94" stroke={C.rim} strokeWidth={3} fill="none" opacity={0.85} strokeLinecap="round" />
          {/* tuft */}
          <g transform={`rotate(${tuftA.toFixed(1)} 14 -133)`}>
            <path d="M 12 -133 C 6 -146 12 -157 21 -154 C 15 -150 14 -142 17 -134 Z" fill="url(#dHead)" />
            <path d="M 7 -131 C -1 -140 1 -151 9 -151 C 5 -146 6 -139 11 -132 Z" fill="#F7BE45" />
            <path d="M 18 -134 C 20 -146 28 -151 34 -146 C 28 -144 24 -140 22 -133 Z" fill="url(#dHead)" />
          </g>
          <ellipse cx={34} cy={-93} rx={7.5} ry={4.2} fill={C.cheek} opacity={0.55} />
          {/* beak: lower jaw hinges open */}
          {p.beak > 0.02 ? <ellipse cx={53} cy={-96} rx={9} ry={1 + 4.5 * p.beak} fill="#7A2730" /> : null}
          <g transform={`rotate(${(p.beak * 24).toFixed(1)} 42 -97)`}>
            <path d="M 42 -98 C 52 -96 62 -96 67 -94 C 62 -89 52 -88 42 -91 Z" fill={C.beakLo} />
          </g>
          <path d="M 41 -107 C 52 -112 66 -109 71 -101 C 66 -96 53 -95 41 -97 Z" fill={C.beak} />
          <path d="M 46 -107 C 55 -109 63 -107 67 -103" stroke={C.beakHi} strokeWidth={1.6} fill="none" strokeLinecap="round" />
          <circle cx={52} cy={-104} r={1.1} fill="#C2601C" />
          <Eye kind={p.eye} lx={p.lx} ly={p.ly} />
          {p.sweat > 0.02 ? (
            <path d="M -8 -128 C -12 -120 -14 -114 -10 -111 C -6 -109 -3 -113 -4 -118 Z" fill="#CDEFFF" stroke="#6FB8E2" strokeWidth={1.2} opacity={p.sweat} transform={`translate(${(-6 * p.sweat).toFixed(1)} ${(-4 * p.sweat).toFixed(1)})`} />
          ) : null}
        </g>
        {/* scarf collar + near tail */}
        <path d={scarfTail(p, T, false)} fill={C.scarf} />
        <path d="M -12 -84 C 2 -74 26 -72 42 -81" stroke={C.scarf} strokeWidth={10} fill="none" strokeLinecap="round" />
        <path d="M -9 -88 C 4 -79 25 -77 40 -86" stroke={C.scarfHi} strokeWidth={2.2} fill="none" strokeLinecap="round" opacity={0.85} />
        <circle cx={-12} cy={-82} r={6.2} fill={C.scarfLo} />
        <Wing x={-6} y={-62} a={p.wingN} spread={p.spread} flap={p.flap} />
        {p.stars > 0.02 ? <DizzyStars T={T} o={p.stars} /> : null}
      </g>
    </g>
  );
};

const DizzyStars: React.FC<{T: number; o: number}> = ({T, o}) => (
  <g opacity={o}>
    {[0, 1, 2].map((i) => {
      const a = T * 13 + (i * Math.PI * 2) / 3;
      const x = 14 + 32 * Math.cos(a);
      const y = -146 + 8 * Math.sin(a);
      const s = 0.8 + 0.25 * Math.sin(a);
      return (
        <path
          key={i}
          transform={`translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${s.toFixed(2)})`}
          d="M 0 -7 L 2 -2.2 L 7 -2.2 L 3 1 L 4.4 6 L 0 3 L -4.4 6 L -3 1 L -7 -2.2 L -2 -2.2 Z"
          fill="#FFE37A"
          stroke="#E3A52F"
          strokeWidth={0.8}
        />
      );
    })}
  </g>
);
