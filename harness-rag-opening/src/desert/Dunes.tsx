import React, {useMemo} from 'react';
import {Layer, useStory} from '../lib/story';
import {clamp, fbm1, rng} from '../lib/math';

// ============================================================ dune generator
// Wind blows from the right: the long windward slope (lit by the moon, upper right) is on the
// right of every crest, the short steep slip face (in shadow) on the left — the classic "swoosh".
export type Crest = {c: number; h: number; wl: number; wr: number; round?: boolean};

export const makeCrests = (seed: number, x0: number, x1: number, hMin: number, hMax: number, wMin: number, wMax: number, extra: Crest[] = []) => {
  const r = rng(seed);
  const out: Crest[] = [];
  let x = x0;
  while (x < x1) {
    const w = wMin + r() * (wMax - wMin);
    const h = hMin + r() * (hMax - hMin);
    out.push({c: x + w * 0.3, h, wl: w * (0.24 + 0.1 * r()), wr: w * (0.85 + 0.35 * r())});
    x += w * (0.62 + 0.3 * r());
  }
  // keep injected crests (e.g. the caravan's whaleback) and drop the generated ones they replace
  const kept = out.filter((k) => !extra.some((e) => Math.abs(e.c - k.c) < (e.wl + e.wr) * 0.45));
  return [...kept, ...extra].sort((a, b) => a.c - b.c);
};

const prof = (k: Crest, x: number) => {
  const d = x - k.c;
  if (k.round) {
    const u = 1 - (d / (d < 0 ? k.wl : k.wr)) ** 2;
    return u <= 0 ? 0 : k.h * u * u;
  }
  if (d <= 0) {
    const u = 1 + d / k.wl;
    return u <= 0 ? 0 : k.h * Math.pow(u, 1.6);
  }
  const v = 1 - d / k.wr;
  // windward back: gently convex, rounding over into the brink (no tent-like straight flanks)
  return v <= 0 ? 0 : k.h * (0.35 * v + 0.65 * Math.pow(Math.sin((Math.PI / 2) * v), 1.8));
};

export type DuneSpec = {crests: Crest[]; base: number; seed: number; grain: number};
export const ridgeY = (s: DuneSpec, x: number) => {
  let m = 0;
  for (const k of s.crests) {
    if (x < k.c - k.wl || x > k.c + k.wr) continue;
    const p = prof(k, x);
    if (p > m) m = p;
  }
  return s.base - m - s.grain * fbm1(x / 70, s.seed);
};
/** which crest owns the ridge at x */
const owner = (s: DuneSpec, x: number) => {
  let m = 0;
  let o = -1;
  s.crests.forEach((k, i) => {
    if (x < k.c - k.wl || x > k.c + k.wr) return;
    const p = prof(k, x);
    if (p > m) {
      m = p;
      o = i;
    }
  });
  return o;
};

type Look = {shTop: string; shBot: string; litTop: string; litBot: string; rim: string; rimO: number; slip: string};

const DuneBody: React.FC<{s: DuneSpec; x0: number; x1: number; bottom: number; look: Look; id: string; step?: number}> = ({s, x0, x1, bottom, look, id, step = 8}) => {
  const geo = useMemo(() => {
    let sil = `M ${x0} ${bottom} L ${x0} ${ridgeY(s, x0).toFixed(1)}`;
    for (let x = x0 + step; x <= x1; x += step) sil += ` L ${x} ${ridgeY(s, x).toFixed(1)}`;
    sil += ` L ${x1} ${bottom} Z`;
    const lit: string[] = [];
    const rims: string[] = [];
    const slips: string[] = [];
    s.crests.forEach((k, i) => {
      if (k.c < x0 - 200 || k.c > x1 + 200) return;
      const yc = ridgeY(s, k.c);
      const Hs = s.base + 40 - yc;
      if (k.round) {
        // whaleback: a soft moonlit cap
        let d = `M ${k.c - k.wl * 0.7} ${ridgeY(s, k.c - k.wl * 0.7).toFixed(1)}`;
        for (let x = k.c - k.wl * 0.7; x <= k.c + k.wr * 0.8; x += step) d += ` L ${x.toFixed(0)} ${ridgeY(s, x).toFixed(1)}`;
        rims.push(d);
        return;
      }
      // lit windward face: ridge from the crest to where another dune takes over, closed by an S-shaped spine
      let xe = k.c;
      let d = `M ${k.c} ${yc.toFixed(1)}`;
      for (let x = k.c + step; x <= k.c + k.wr; x += step) {
        if (owner(s, x) !== i) break;
        xe = x;
        d += ` L ${x} ${ridgeY(s, x).toFixed(1)}`;
      }
      const yb = s.base + 40;
      d += ` L ${xe + 30} ${yb} L ${(k.c + k.wr * 0.16).toFixed(0)} ${yb}`;
      d += ` C ${(k.c + k.wr * 0.24).toFixed(0)} ${(yc + Hs * 0.68).toFixed(1)} ${(k.c - k.wl * 0.25).toFixed(0)} ${(yc + Hs * 0.3).toFixed(1)} ${k.c} ${yc.toFixed(1)} Z`;
      lit.push(d);
      // crisp moonlit brink
      let r = `M ${k.c} ${yc.toFixed(1)}`;
      for (let x = k.c + step; x <= Math.min(xe, k.c + k.wr * 0.55); x += step) r += ` L ${x} ${ridgeY(s, x).toFixed(1)}`;
      rims.push(r);
      // dark slip-face core
      slips.push(`M ${k.c} ${yc.toFixed(1)} C ${(k.c - k.wl * 0.25).toFixed(0)} ${(yc + Hs * 0.3).toFixed(1)} ${(k.c + k.wr * 0.24).toFixed(0)} ${(yc + Hs * 0.68).toFixed(1)} ${(k.c + k.wr * 0.16).toFixed(0)} ${yb}`);
    });
    return {sil, lit, rims, slips};
  }, [s, x0, x1, bottom, step]);
  const top = s.base - 160;
  return (
    <g>
      <defs>
        <linearGradient id={`${id}Sh`} x1="0" y1={top} x2="0" y2={s.base + 60} gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor={look.shTop} />
          <stop offset={1} stopColor={look.shBot} />
        </linearGradient>
        <linearGradient id={`${id}Lit`} x1="0" y1="0" x2="0" y2="1">
          <stop offset={0} stopColor={look.litTop} />
          <stop offset={0.45} stopColor={look.litBot} stopOpacity={0.92} />
          <stop offset={1} stopColor={look.litBot} stopOpacity={0} />
        </linearGradient>
        <linearGradient id={`${id}Sheen`} x1="0" y1="0" x2="1" y2="0">
          <stop offset={0} stopColor={look.rim} stopOpacity={0.22} />
          <stop offset={0.35} stopColor={look.rim} stopOpacity={0.06} />
          <stop offset={1} stopColor={look.rim} stopOpacity={0} />
        </linearGradient>
      </defs>
      <path d={geo.sil} fill={`url(#${id}Sh)`} />
      {geo.lit.map((d, i) => (
        <path key={i} d={d} fill={`url(#${id}Lit)`} />
      ))}
      {geo.lit.map((d, i) => (
        <path key={`h${i}`} d={d} fill={`url(#${id}Sheen)`} />
      ))}
      {geo.slips.map((d, i) => (
        <path key={`s${i}`} d={d} stroke={look.slip} strokeWidth={10} fill="none" opacity={0.35} />
      ))}
      {geo.rims.map((d, i) => (
        <path key={`r${i}`} d={d} stroke={look.rim} strokeWidth={1.6} fill="none" opacity={look.rimO} strokeLinecap="round" />
      ))}
    </g>
  );
};

/** sand streaming off the brinks (wind from the right) */
const Spindrift: React.FC<{s: DuneSpec; x0: number; x1: number; T: number; color: string; gid: string; scale?: number; every?: number}> = ({s, x0, x1, T, color, gid, scale = 1, every = 1}) => {
  const els: React.ReactNode[] = [];
  s.crests.forEach((k, i) => {
    if (k.round || i % every !== 0 || k.c < x0 || k.c > x1) return;
    const yc = ridgeY(s, k.c);
    for (let j = 0; j < 3; j++) {
      const n = fbm1(T * 0.9 + i * 3.1 + j * 1.7, 7 + j);
      const L = (50 + 80 * (0.5 + n) + j * 26) * scale;
      const o = clamp(0.1 + 0.28 * (0.5 + n)) * (1 - j * 0.25);
      const lift = (5 + j * 4) * scale;
      els.push(
        <path
          key={`${i}-${j}`}
          d={`M ${k.c + 2} ${yc.toFixed(1)} Q ${(k.c - L * 0.45).toFixed(1)} ${(yc - lift * 1.6).toFixed(1)} ${(k.c - L).toFixed(1)} ${(yc - lift + 6 * scale).toFixed(1)} Q ${(k.c - L * 0.5).toFixed(1)} ${(yc - lift * 0.4).toFixed(1)} ${k.c + 2} ${(yc + 2.5 * scale).toFixed(1)} Z`}
          fill={`url(#${gid})`}
          opacity={o.toFixed(3)}
        />,
      );
      // grains riding the gust
      for (let q = 0; q < 3; q++) {
        const ph = (T * (1.1 + 0.3 * j) + q / 3 + i * 0.37) % 1;
        const gx = k.c - ph * L;
        const gy = yc - lift * Math.sin(Math.PI * ph) * 1.1 + 2;
        els.push(<circle key={`${i}-${j}-${q}`} cx={gx.toFixed(1)} cy={gy.toFixed(1)} r={(1.1 * scale).toFixed(2)} fill={color} opacity={(o * 1.6 * Math.sin(Math.PI * ph)).toFixed(3)} />);
      }
    }
  });
  return (
    <g>
      <defs>
        <linearGradient id={gid} x1="1" y1="0" x2="0" y2="0">
          <stop offset={0} stopColor={color} stopOpacity={0.9} />
          <stop offset={1} stopColor={color} stopOpacity={0} />
        </linearGradient>
      </defs>
      {els}
    </g>
  );
};

// ============================================================ the layers
const FAR_C: DuneSpec = {crests: makeCrests(77, -900, 2900, 46, 118, 380, 900), base: 668, seed: 5, grain: 2};
const FAR_A: DuneSpec = {crests: makeCrests(101, -800, 3100, 30, 82, 260, 560), base: 688, seed: 1, grain: 2.5};
const FAR_B: DuneSpec = {crests: makeCrests(202, -800, 3500, 40, 96, 320, 720), base: 724, seed: 2, grain: 2};
export const MIDFAR: DuneSpec = {
  crests: makeCrests(303, -800, 3900, 60, 140, 420, 880, [{c: 1180, h: 128, wl: 420, wr: 640, round: true}]),
  base: 774,
  seed: 3,
  grain: 1.5,
};
export const MID: DuneSpec = {crests: makeCrests(404, -800, 4700, 55, 135, 520, 1050), base: 820, seed: 4, grain: 1.5};

/** the farthest range: tall, hazy dunes rolling away to the horizon (绵绵起伏) */
export const FarDunesC: React.FC = () => (
  <Layer z={30} id="farC" dof={2.4} bounds={[-900, 2900, 420, 900]}>
    <defs>
      <linearGradient id="farCHaze" x1="0" y1="560" x2="0" y2="700" gradientUnits="userSpaceOnUse">
        <stop offset={0} stopColor="#3F5590" stopOpacity={0} />
        <stop offset={1} stopColor="#41578F" stopOpacity={0.75} />
      </linearGradient>
    </defs>
    <DuneBody s={FAR_C} x0={-900} x1={2900} bottom={900} id="fc" step={12} look={{shTop: '#3A4C84', shBot: '#34467A', litTop: '#6378B2', litBot: '#475C94', rim: '#B3C4F2', rimO: 0.3, slip: '#30427A'}} />
    <rect x={-900} y={540} width={3800} height={360} fill="url(#farCHaze)" />
  </Layer>
);

export const FarDunesA: React.FC = () => (
  <Layer z={12} id="farA" dof={2} bounds={[-700, 3000, 450, 1000]}>
    <defs>
      <linearGradient id="farAHaze" x1="0" y1="610" x2="0" y2="740" gradientUnits="userSpaceOnUse">
        <stop offset={0} stopColor="#3A5088" stopOpacity={0} />
        <stop offset={1} stopColor="#3C5288" stopOpacity={0.7} />
      </linearGradient>
    </defs>
    <DuneBody s={FAR_A} x0={-700} x1={3000} bottom={1000} id="fa" step={10} look={{shTop: '#33467C', shBot: '#2C3D6E', litTop: '#566BA6', litBot: '#3D5188', rim: '#9DB1E6', rimO: 0.35, slip: '#26386A'}} />
    <rect x={-700} y={600} width={3700} height={400} fill="url(#farAHaze)" />
  </Layer>
);

// ------------------------------------------------------------ destination: the cave-library cliff + beacon tower
const CAVES = [
  {x: 1662, y: 640, on: 1}, {x: 1690, y: 636, on: 0.6}, {x: 1745, y: 634, on: 1}, {x: 1800, y: 640, on: 0.4}, {x: 1836, y: 636, on: 1},
  {x: 1676, y: 664, on: 0.8}, {x: 1716, y: 662, on: 0}, {x: 1768, y: 660, on: 1}, {x: 1818, y: 666, on: 0.7}, {x: 1862, y: 668, on: 1},
  {x: 1700, y: 690, on: 1}, {x: 1790, y: 688, on: 0.5},
];
const BEACON = {x: 1722, y: 598};

const Destination: React.FC<{T: number}> = ({T}) => {
  const flame = 0.8 + 0.2 * fbm1(T * 6, 41);
  const smoke = useMemo(() => Array.from({length: 22}, (_, i) => i / 21), []);
  const pts = smoke.map((u) => {
    const y = BEACON.y - 56 - u * 250;
    const sway = (3 + 16 * u * u) * Math.sin(u * 5.2 - T * 0.9) + 6 * u * u * fbm1(T * 0.4 + u * 2, 43);
    return {x: BEACON.x + sway, y, w: 2.2 + 9 * u};
  });
  const left = pts.map((p) => `${(p.x - p.w).toFixed(1)} ${p.y.toFixed(1)}`);
  const right = pts.map((p) => `${(p.x + p.w).toFixed(1)} ${p.y.toFixed(1)}`).reverse();
  return (
    <g>
      <defs>
        <linearGradient id="smokeG" x1="0" y1={BEACON.y - 56} x2="0" y2={BEACON.y - 306} gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor="#A9B6DA" stopOpacity={0.42} />
          <stop offset={0.6} stopColor="#8C9CCB" stopOpacity={0.18} />
          <stop offset={1} stopColor="#8C9CCB" stopOpacity={0} />
        </linearGradient>
        <radialGradient id="fireG">
          <stop offset={0} stopColor="#FFE9B0" stopOpacity={0.95} />
          <stop offset={0.35} stopColor="#FFA548" stopOpacity={0.45} />
          <stop offset={1} stopColor="#FF7A30" stopOpacity={0} />
        </radialGradient>
        <linearGradient id="caveG" x1="0" y1="0" x2="0" y2="1">
          <stop offset={0} stopColor="#FFE2A0" />
          <stop offset={1} stopColor="#E4842E" />
        </linearGradient>
      </defs>
      {/* 孤烟直: the straight lone smoke of the beacon */}
      <path d={`M ${left.join(' L ')} L ${right.join(' L ')} Z`} fill="url(#smokeG)" />
      {/* cliff */}
      <path d="M 1606 740 L 1622 664 L 1634 626 L 1652 606 L 1700 600 L 1760 604 L 1806 597 L 1850 606 L 1884 624 L 1906 662 L 1926 740 Z" fill="#1B2550" />
      <path d="M 1850 606 L 1884 624 L 1906 662 L 1926 740 L 1896 740 L 1880 668 L 1862 630 Z" fill="#33467E" opacity={0.8} />
      <path d="M 1652 606 L 1700 600 L 1760 604 L 1806 597 L 1850 606" stroke="#A4B6EA" strokeWidth={1.6} fill="none" opacity={0.55} />
      {[648, 676, 702].map((y, i) => (
        <path key={i} d={`M ${1628 - i * 4} ${y} Q 1760 ${y - 4} ${1898 + i * 4} ${y + 2}`} stroke="#283565" strokeWidth={1.4} fill="none" opacity={0.8} />
      ))}
      {/* the library caves */}
      {CAVES.map((c, i) => {
        const f = c.on * (0.72 + 0.28 * fbm1(T * 3 + i * 7.7, 50 + i));
        return (
          <g key={i}>
            <path d={`M ${c.x - 4} ${c.y + 6} L ${c.x - 4} ${c.y - 1} Q ${c.x} ${c.y - 7} ${c.x + 4} ${c.y - 1} L ${c.x + 4} ${c.y + 6} Z`} fill={c.on > 0 ? 'url(#caveG)' : '#0E1430'} opacity={c.on > 0 ? 0.35 + 0.65 * f : 1} />
            {c.on > 0 ? <circle cx={c.x} cy={c.y + 1} r={13} fill="url(#fireG)" opacity={0.3 * f} /> : null}
          </g>
        );
      })}
      {/* beacon tower (烽燧) */}
      <path d={`M ${BEACON.x - 16} ${BEACON.y + 4} L ${BEACON.x - 11} ${BEACON.y - 52} L ${BEACON.x + 11} ${BEACON.y - 52} L ${BEACON.x + 16} ${BEACON.y + 4} Z`} fill="#18214A" />
      <path d={`M ${BEACON.x + 5} ${BEACON.y - 52} L ${BEACON.x + 11} ${BEACON.y - 52} L ${BEACON.x + 16} ${BEACON.y + 4} L ${BEACON.x + 9} ${BEACON.y + 4} Z`} fill="#3A4D86" opacity={0.85} />
      {[-9, -3, 3, 9].map((dx, i) => (
        <rect key={i} x={BEACON.x + dx - 2} y={BEACON.y - 57} width={4} height={6} fill="#18214A" />
      ))}
      <circle cx={BEACON.x} cy={BEACON.y - 60} r={46 * flame} fill="url(#fireG)" />
      <path d={`M ${BEACON.x - 6} ${BEACON.y - 54} Q ${BEACON.x - 4} ${BEACON.y - 64 - 6 * flame} ${BEACON.x} ${BEACON.y - 70 - 8 * flame} Q ${BEACON.x + 5} ${BEACON.y - 62} ${BEACON.x + 6} ${BEACON.y - 54} Z`} fill="#FFD27A" />
      <path d={`M ${BEACON.x - 3} ${BEACON.y - 54} Q ${BEACON.x - 1} ${BEACON.y - 60 - 3 * flame} ${BEACON.x + 1} ${BEACON.y - 63 - 4 * flame} Q ${BEACON.x + 3} ${BEACON.y - 58} ${BEACON.x + 3} ${BEACON.y - 54} Z`} fill="#FFF6DA" />
    </g>
  );
};

export const FarDunesB: React.FC = () => {
  const {T} = useStory();
  return (
    <Layer z={6.5} id="farB" dof={1.3} mblur bounds={[-700, 3400, 250, 1050]}>
      <Destination T={T} />
      <DuneBody s={FAR_B} x0={-700} x1={3400} bottom={1050} id="fb" step={10} look={{shTop: '#25355F', shBot: '#1E2B52', litTop: '#4E62A0', litBot: '#34477C', rim: '#A6B9EC', rimO: 0.42, slip: '#18244A'}} />
    </Layer>
  );
};

// ------------------------------------------------------------ the caravan (驼队) walking the whaleback skyline
const Camel: React.FC<{x: number; y: number; a: number; phase: number; pack: boolean; s: number}> = ({x, y, a, phase, pack, s}) => {
  const legs = [
    {lx: -14, o: 0},
    {lx: -10, o: 0.5},
    {lx: 13, o: 0.25},
    {lx: 17, o: 0.75},
  ];
  const bob = Math.sin(phase * Math.PI * 4) * 0.8;
  return (
    <g transform={`translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${a.toFixed(2)}) scale(${s})`}>
      {legs.map((l, i) => {
        const ang = 0.38 * Math.sin(2 * Math.PI * (phase + l.o));
        return <path key={i} d={`M ${l.lx} -27 L ${(l.lx + Math.sin(ang) * 27).toFixed(1)} ${(-27 + Math.cos(ang) * 27).toFixed(1)}`} stroke="#0C1230" strokeWidth={3.4} strokeLinecap="round" />;
      })}
      <g transform={`translate(0 ${bob.toFixed(2)})`}>
        <ellipse cx={1} cy={-32} rx={22} ry={8.5} fill="#0C1230" />
        <ellipse cx={-7} cy={-41} rx={7.5} ry={7} fill="#0C1230" />
        <ellipse cx={8} cy={-41} rx={7} ry={6.5} fill="#0C1230" />
        {pack ? <rect x={-13} y={-50} width={26} height={9} rx={3} fill="#0C1230" /> : null}
        <path d="M 17 -35 Q 26 -40 29 -54" stroke="#0C1230" strokeWidth={6.5} fill="none" strokeLinecap="round" />
        <ellipse cx={33} cy={-55} rx={7} ry={3.6} transform="rotate(14 33 -55)" fill="#0C1230" />
        <path d="M -21 -33 L -24 -22" stroke="#0C1230" strokeWidth={1.6} />
        <path d="M -12 -47 Q -7 -50 -1 -46 M 3 -46 Q 8 -49 14 -45" stroke="#9AAEE6" strokeWidth={1} fill="none" opacity={0.55} />
      </g>
    </g>
  );
};
const Walker: React.FC<{x: number; y: number; phase: number; lamp?: boolean; T: number; s: number}> = ({x, y, phase, lamp, T, s}) => {
  const st = Math.sin(phase * Math.PI * 2) * 3;
  const f = 0.75 + 0.25 * fbm1(T * 5 + x, 61);
  return (
    <g transform={`translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${s})`}>
      <path d={`M -3 -30 L 3 -30 L ${6 + st * 0.3} 0 L ${-6 + st * 0.3} 0 Z`} fill="#0C1230" />
      <circle cx={0} cy={-34} r={3.6} fill="#0C1230" />
      <path d="M -4 -36 Q 0 -40 4 -36" stroke="#0C1230" strokeWidth={2.4} fill="none" />
      <path d={`M 5 -28 L ${13} ${-2}`} stroke="#0C1230" strokeWidth={1.3} />
      {lamp ? (
        <g>
          <path d="M 4 -26 L 16 -38" stroke="#0C1230" strokeWidth={1.3} />
          <circle cx={16} cy={-34} r={16} fill="url(#caravanFire)" opacity={0.55 * f} />
          <rect x={14.2} y={-36} width={3.6} height={4.6} rx={1} fill="#FFD890" opacity={f} />
        </g>
      ) : null}
    </g>
  );
};
export const CARAVAN = {x0: 1010, v: 26, gap: 50};
const Caravan: React.FC<{T: number}> = ({T}) => {
  const lead = CARAVAN.x0 + CARAVAN.v * T;
  const members = [
    {kind: 'walker', lamp: true},
    {kind: 'camel', pack: false},
    {kind: 'camel', pack: true},
    {kind: 'camel', pack: true},
    {kind: 'camel', pack: false},
    {kind: 'walker', lamp: false},
  ];
  let x = lead;
  return (
    <g>
      {members.map((m, i) => {
        if (i > 0) x -= m.kind === 'camel' || members[i - 1].kind === 'camel' ? CARAVAN.gap : 30;
        const y = ridgeY(MIDFAR, x) + 1.5;
        const a = (Math.atan2(ridgeY(MIDFAR, x + 10) - ridgeY(MIDFAR, x - 10), 20) * 180) / Math.PI;
        const phase = (x / 52) % 1;
        return m.kind === 'camel' ? (
          <Camel key={i} x={x} y={y} a={a} phase={phase} pack={!!m.pack} s={0.62} />
        ) : (
          <Walker key={i} x={x} y={y} phase={phase} lamp={!!m.lamp} T={T} s={0.62} />
        );
      })}
    </g>
  );
};

export const MidFarDunes: React.FC<{extra?: React.ReactNode}> = ({extra}) => {
  const {T} = useStory();
  return (
    <Layer z={3.6} id="midfarD" dof={1.0} mblur bounds={[-700, 3800, 380, 1100]}>
      <defs>
        <radialGradient id="caravanFire">
          <stop offset={0} stopColor="#FFE9B0" stopOpacity={0.95} />
          <stop offset={0.35} stopColor="#FFA548" stopOpacity={0.45} />
          <stop offset={1} stopColor="#FF7A30" stopOpacity={0} />
        </radialGradient>
      </defs>
      <DuneBody s={MIDFAR} x0={-700} x1={3800} bottom={1100} id="mf" look={{shTop: '#1B2651', shBot: '#141C40', litTop: '#4A5E98', litBot: '#2D3C6E', rim: '#B3C4F2', rimO: 0.5, slip: '#111838'}} />
      {extra}
      <Caravan T={T} />
      <Spindrift s={MIDFAR} x0={-700} x1={3800} T={T} color="#AFC0EE" gid="driftMF" scale={0.8} every={2} />
    </Layer>
  );
};

// ------------------------------------------------------------ mid dunes: 胡杨, a ruined wall, shrubs
type Poplar = {x: number; s: number; seed: number; alive: boolean; lean: number};
type Seg = {d: string; w: number; rim: string | null};
/** 胡杨: a gnarled desert poplar — 千年不死, 死后千年不倒 */
const PoplarTree: React.FC<{t: Poplar; y: number; sway: number}> = ({t, y, sway}) => {
  const g = useMemo(() => {
    const r = rng(t.seed);
    const s = t.s;
    const segs: Seg[] = [];
    const tips: {x: number; y: number}[] = [];
    const H0 = 70 * s;
    const topX = t.lean * 18 * s;
    // trunk: flared roots, a twist, splitting into limbs
    const trunk = `M ${(-17 * s).toFixed(1)} 4 C ${(-9 * s).toFixed(1)} ${(-6 * s).toFixed(1)} ${(-12 * s).toFixed(1)} ${(-H0 * 0.45).toFixed(1)} ${(topX - 9 * s).toFixed(1)} ${(-H0).toFixed(1)} L ${(topX + 8 * s).toFixed(1)} ${(-H0).toFixed(1)} C ${(8 * s + topX * 0.5).toFixed(1)} ${(-H0 * 0.55).toFixed(1)} ${(6 * s).toFixed(1)} ${(-10 * s).toFixed(1)} ${(19 * s).toFixed(1)} 4 Z`;
    const grow = (x: number, yy: number, ang: number, len: number, w: number, depth: number) => {
      const ex = x + Math.cos(ang) * len;
      const ey = yy + Math.sin(ang) * len;
      const bend = (r() - 0.5) * len * 0.45;
      const cx = (x + ex) / 2 - Math.sin(ang) * bend;
      const cy = (yy + ey) / 2 + Math.cos(ang) * bend;
      const d = `M ${x.toFixed(1)} ${yy.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${ex.toFixed(1)} ${ey.toFixed(1)}`;
      // moonlit edge on the right-facing side of the thicker limbs
      const rim = w > 3.2 * s ? `M ${(x + w * 0.35).toFixed(1)} ${yy.toFixed(1)} Q ${(cx + w * 0.35).toFixed(1)} ${cy.toFixed(1)} ${(ex + w * 0.3).toFixed(1)} ${ey.toFixed(1)}` : null;
      segs.push({d, w, rim});
      if (depth === 0) {
        tips.push({x: ex, y: ey});
        return;
      }
      const n = depth >= 2 ? 2 + (r() > 0.6 ? 1 : 0) : 2;
      for (let i = 0; i < n; i++) {
        const spread = 0.55 + 0.25 * r();
        const a2 = ang + spread * (i - (n - 1) / 2) + (r() - 0.5) * 0.35;
        grow(ex, ey, a2, len * (0.6 + 0.18 * r()), w * 0.6, depth - 1);
      }
    };
    const limbs = 2 + (r() > 0.5 ? 1 : 0);
    for (let i = 0; i < limbs; i++) {
      const a0 = -Math.PI / 2 + (i - (limbs - 1) / 2) * 0.78 + t.lean * 0.3 + (r() - 0.5) * 0.25;
      grow(topX + (i - (limbs - 1) / 2) * 5 * s, -H0 + 2, a0, (34 + r() * 16) * s, 9 * s, 3);
    }
    // crown clumps (alive) — lumpy masses gathered at the twig tips
    const clumps: {x: number; y: number; r: number}[] = [];
    const specks: {x: number; y: number}[] = [];
    if (t.alive) {
      tips.forEach((p) => {
        const m = 4 + Math.floor(r() * 4);
        for (let j = 0; j < m; j++) {
          const a = r() * Math.PI * 2;
          const rr = r() * 11 * s;
          clumps.push({x: p.x + Math.cos(a) * rr, y: p.y + Math.sin(a) * rr * 0.7, r: (5 + r() * 6) * s});
        }
        if (r() > 0.4) specks.push({x: p.x + 7 * s, y: p.y - 7 * s});
      });
    }
    return {trunk, segs, tips, clumps, specks, H0};
  }, [t]);
  return (
    <g transform={`translate(${t.x} ${y}) rotate(${sway} 0 0)`}>
      <path d={g.trunk} fill="#0A0F26" />
      {g.segs.map((b, i) => (
        <path key={i} d={b.d} stroke="#0A0F26" strokeWidth={b.w} fill="none" strokeLinecap="round" />
      ))}
      {g.clumps.map((c, i) => (
        <circle key={`c${i}`} cx={c.x.toFixed(1)} cy={c.y.toFixed(1)} r={c.r.toFixed(1)} fill="#0B1128" />
      ))}
      {g.segs.map((b, i) => (b.rim ? <path key={`r${i}`} d={b.rim} stroke="#8EA4DE" strokeWidth={1.1} fill="none" opacity={0.4} strokeLinecap="round" /> : null))}
      {g.specks.map((p, i) => (
        <circle key={`s${i}`} cx={p.x.toFixed(1)} cy={p.y.toFixed(1)} r={1.6 * t.s} fill="#8EA4DE" opacity={0.35} />
      ))}
      <path d={`M ${(9 * t.s).toFixed(1)} 0 C ${(6 * t.s).toFixed(1)} ${(-g.H0 * 0.3).toFixed(1)} ${(8 * t.s).toFixed(1)} ${(-g.H0 * 0.6).toFixed(1)} ${(t.lean * 18 * t.s + 6 * t.s).toFixed(1)} ${(-g.H0).toFixed(1)}`} stroke="#8EA4DE" strokeWidth={1.5} fill="none" opacity={0.45} />
    </g>
  );
};
const POPLARS: Poplar[] = [
  {x: 330, s: 1.0, seed: 7, alive: false, lean: 0.4},
  {x: 2050, s: 1.2, seed: 11, alive: true, lean: -0.3},
  {x: 2600, s: 1.1, seed: 13, alive: false, lean: 0.6},
];
const Ruin: React.FC<{x: number; y: number}> = ({x, y}) => (
  <g transform={`translate(${x} ${y})`}>
    <path d="M -96 10 L -94 -46 L -80 -58 L -62 -52 L -48 -70 L -20 -66 L -4 -80 L 22 -74 L 40 -62 L 62 -66 L 80 -48 L 96 -40 L 98 10 Z" fill="#10173A" />
    <path d="M 62 -66 L 80 -48 L 96 -40 L 98 10 L 84 10 L 82 -40 Z" fill="#33467E" opacity={0.75} />
    <path d="M -94 -46 L -80 -58 L -62 -52 L -48 -70 L -20 -66 L -4 -80 L 22 -74 L 40 -62 L 62 -66 L 80 -48 L 96 -40" stroke="#9FB2E8" strokeWidth={1.4} fill="none" opacity={0.5} />
    <path d="M -22 10 L -22 -30 Q -8 -48 6 -30 L 6 10 Z" fill="#070B1E" />
    {[-70, -40, 30, 60].map((dx, i) => (
      <path key={i} d={`M ${dx - 14} ${-28 + i * 3} L ${dx + 14} ${-28 + i * 3}`} stroke="#1D2650" strokeWidth={1.2} opacity={0.9} />
    ))}
  </g>
);

export const MidDunes: React.FC<{extra?: React.ReactNode}> = ({extra}) => {
  const {T} = useStory();
  const shrubs = useMemo(() => {
    const r = rng(515);
    const out: {x: number; s: number}[] = [];
    for (let x = -600; x < 4600; x += 90 + r() * 260) out.push({x, s: 0.6 + r() * 0.8});
    return out;
  }, []);
  return (
    <Layer z={1.9} id="midD" dof={0.5} mblur bounds={[-700, 4700, 450, 1200]}>
      <DuneBody s={MID} x0={-700} x1={4700} bottom={1200} id="md" look={{shTop: '#141C40', shBot: '#0E1432', litTop: '#4C609B', litBot: '#283766', rim: '#BDCDF6', rimO: 0.55, slip: '#0B1029'}} />
      {extra}
      <Ruin x={2460} y={ridgeY(MID, 2460) + 8} />
      {POPLARS.map((p, i) => (
        <PoplarTree key={i} t={p} y={ridgeY(MID, p.x) + 6} sway={Math.sin(T * 0.8 + i) * 0.6} />
      ))}
      {shrubs.map((b, i) => {
        const y = ridgeY(MID, b.x) + 3;
        return (
          <g key={i} transform={`translate(${b.x.toFixed(0)} ${y.toFixed(1)}) scale(${b.s.toFixed(2)})`}>
            <path d="M -12 0 Q -10 -10 -16 -18 M -6 0 Q -6 -14 -4 -22 M 0 0 Q 2 -12 8 -20 M 6 0 Q 9 -8 15 -12 M -2 0 Q -4 -9 -10 -12" stroke="#0A0F26" strokeWidth={2.2} fill="none" strokeLinecap="round" />
          </g>
        );
      })}
      <Spindrift s={MID} x0={-700} x1={4700} T={T} color="#C3D1F6" gid="driftMD" scale={1.1} />
    </Layer>
  );
};
