import React, {useMemo} from 'react';
import {Layer, useStory} from '../lib/story';
import {clamp, easeOutCubic, fbm1, ring, rng, smoothstep} from '../lib/math';
import {BEAT} from '../lib/timeline';
import {recentFootfalls} from '../characters/mascotRig';
import {DUCK, DUCK_STEPS, runX} from '../characters/duckMotion';
import {TOWER} from '../world/Ground';
import {Fox} from './Fox';

/**
 * The action plane at night (z = 1): moonlit sand with wind ripples, quartz glints, camel-thorn,
 * a trail of hoof- and duck-prints that stays behind them, the night book tower half sunk in a
 * drift, relics of the old road (an open book, a way-post with a prayer cloth, a scroll, a cairn)
 * and a tumbleweed bowling past on the wind.
 */
const X0 = -600;
const X1 = 4600;
const MOONLIT = '#9FB2EA';
const INK = '#0A0F2A';
const topEdge = (x: number) => 772 + 3.5 * fbm1(x / 260, 71) + 1.2 * fbm1(x / 60, 72);

// ---------------------------------------------------------------- the night book tower
const NBOOKS = [
  {h: 70, w: 198, dx: -4, a: 0, c: '#4A2638', band: '#B79A6A'},
  {h: 58, w: 178, dx: 9, a: -1.3, c: '#1B3F52', band: '#BBA676'},
  {h: 66, w: 188, dx: -7, a: 1.0, c: '#6A5638', band: '#CDB88E'},
  {h: 52, w: 166, dx: 11, a: -0.7, c: '#22305E', band: '#B5A27A'},
  {h: 62, w: 180, dx: -9, a: 1.4, c: '#3E2A55', band: '#BEA47C'},
  {h: 56, w: 156, dx: 6, a: -1.0, c: '#23413F', band: '#BCA77E'},
  {h: 52, w: 142, dx: 1, a: 0.4, c: '#5A3333', band: '#C5AB80'},
];
const NightBook: React.FC<{b: (typeof NBOOKS)[number]; cx: number; cy: number; a: number}> = ({b, cx, cy, a}) => {
  const {w, h} = b;
  const side = 15;
  return (
    <g transform={`translate(${cx} ${cy}) rotate(${a})`}>
      <path d={`M ${w / 2 - 2} ${-h / 2 + 5} L ${w / 2 + side} ${-h / 2 + 10} L ${w / 2 + side} ${h / 2 - 3} L ${w / 2 - 2} ${h / 2 - 5} Z`} fill="#AEB8D6" />
      {[0.25, 0.45, 0.65, 0.85].map((f) => (
        <line key={f} x1={w / 2} y1={-h / 2 + 6 + (h - 12) * f} x2={w / 2 + side} y2={-h / 2 + 10 + (h - 14) * f} stroke="#7F8AB0" strokeWidth={0.8} />
      ))}
      <path d={`M ${w / 2 + side} ${-h / 2 + 10} L ${w / 2 + side} ${h / 2 - 3}`} stroke="#E4ECFF" strokeWidth={2} opacity={0.85} />
      <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={6} fill={b.c} />
      <rect x={-w / 2} y={h / 2 - 9} width={w} height={9} rx={4} fill="#000" opacity={0.3} />
      <rect x={-w / 2 + 4} y={-h / 2 + 1.5} width={w - 8} height={3} rx={1.5} fill="#DCE6FF" opacity={0.26} />
      <rect x={-w / 2 + 16} y={-h / 2} width={4} height={h} fill={b.band} opacity={0.6} />
      <rect x={-w / 2 + 24} y={-h / 2} width={2} height={h} fill={b.band} opacity={0.4} />
      <rect x={w / 2 - 22} y={-h / 2} width={4} height={h} fill={b.band} opacity={0.6} />
      <rect x={w / 2 - 28} y={-h / 2} width={2} height={h} fill={b.band} opacity={0.4} />
      <rect x={-w * 0.16} y={-h * 0.2} width={w * 0.32} height={h * 0.4} rx={3} fill="#000" opacity={0.22} />
      <rect x={-w * 0.16} y={-h * 0.2} width={w * 0.32} height={h * 0.4} rx={3} fill="none" stroke={b.band} strokeWidth={1.2} opacity={0.45} />
      {/* moon rim (upper right) + deep shade on the far side */}
      <rect x={w / 2 - 5} y={-h / 2 + 3} width={4} height={h - 8} rx={2} fill="#C6D4FF" opacity={0.45} />
      <rect x={-w / 2} y={-h / 2} width={w * 0.42} height={h} rx={6} fill="#050818" opacity={0.34} />
    </g>
  );
};
const NightBookTower: React.FC<{T: number}> = ({T}) => {
  let y = TOWER.base;
  const kick = T - (BEAT.drop + 0.04);
  return (
    <g>
      <ellipse cx={TOWER.x - 18} cy={TOWER.base + 3} rx={150} ry={11} fill="#04061A" opacity={0.55} />
      {NBOOKS.map((b, i) => {
        const cy = y - b.h / 2;
        y -= b.h;
        let a = b.a;
        if (i === NBOOKS.length - 1) a += ring(kick, 2.4, 4.2) * -4.5;
        if (i === NBOOKS.length - 2) a += ring(kick - 0.03, 2.4, 5) * -1.6;
        return <NightBook key={i} b={b} cx={TOWER.x + b.dx} cy={cy} a={a} />;
      })}
      {/* ribbon bookmark, streaming downwind */}
      <path d={`M ${TOWER.x + 70} ${TOWER.base - 190} q ${-4 + Math.sin(T * 2.3) * 5} 28 ${-14 + Math.sin(T * 2.3 + 1) * 7} 58`} stroke="#8E2E40" strokeWidth={6} fill="none" strokeLinecap="round" />
      {/* the drift that has half-buried the bottom book (windward side higher) */}
      <defs>
        <linearGradient id="driftMound" x1="0" y1="786" x2="0" y2="822" gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor="#4D5D97" />
          <stop offset={1} stopColor="#36457D" />
        </linearGradient>
      </defs>
      <path d="M 500 820 C 560 812 610 800 660 794 C 720 787 790 784 846 794 C 876 800 896 810 916 820 Z" fill="url(#driftMound)" />
      <path d="M 500 820 C 560 812 600 806 640 803 C 600 812 560 818 520 821 Z" fill="#26336A" opacity={0.6} />
      <path d="M 604 803 C 640 797 680 791 720 788 C 770 785 812 786 846 794 C 876 800 896 810 916 820" stroke={MOONLIT} strokeWidth={1.4} fill="none" opacity={0.55} />
      <path d="M 640 808 Q 720 800 820 802" stroke="#7E91C9" strokeWidth={1} fill="none" opacity={0.35} />
    </g>
  );
};

// ---------------------------------------------------------------- relics of the old road
const BuriedBook: React.FC<{x: number; y: number; T: number}> = ({x, y, T}) => {
  const lift = Math.pow(Math.max(0, Math.sin(T * 2.1 + 0.6)), 2);
  const f = lift;
  return (
    <g transform={`translate(${x} ${y}) rotate(-7)`}>
      <ellipse cx={-10} cy={7} rx={62} ry={5} fill="#04061A" opacity={0.4} />
      <path d="M -46 2 L -40 -10 L 2 -6 L 44 -12 L 50 0 L 4 6 Z" fill="#33203C" />
      <path d="M -40 -9 Q -20 -16 0 -8 L 2 2 Q -20 -5 -42 1 Z" fill="#9EA8C8" />
      <path d="M 2 -8 Q 22 -17 42 -11 L 46 -1 Q 24 -6 2 2 Z" fill="#BBC4E2" />
      <path
        d={`M 2 -8 Q ${(14 - 12 * f).toFixed(1)} ${(-18 - 18 * f).toFixed(1)} ${(30 - 28 * f).toFixed(1)} ${(-13 - 26 * f).toFixed(1)} L ${(32 - 29 * f).toFixed(1)} ${(-4 - 24 * f).toFixed(1)} Q ${(16 - 12 * f).toFixed(1)} ${(-8 - 14 * f).toFixed(1)} 2 2 Z`}
        fill="#DDE4F6"
        opacity={0.95}
      />
      <path d="M -36 -6 L -8 -4 M -34 -2 L -10 -1 M 10 -6 L 36 -9 M 12 -2 L 38 -5" stroke="#7983A8" strokeWidth={0.8} opacity={0.7} />
      <path d="M -66 5 Q -20 -1 0 2 Q 30 -3 70 5 L 70 11 L -66 11 Z" fill="#36457D" />
      <path d="M -66 5 Q -20 -1 0 2 Q 30 -3 70 5" stroke={MOONLIT} strokeWidth={1} fill="none" opacity={0.45} />
    </g>
  );
};
const Waypost: React.FC<{x: number; y: number; T: number}> = ({x, y, T}) => {
  const w1 = Math.sin(T * 7.2) * 3 + fbm1(T * 2, 91) * 4;
  const w2 = Math.sin(T * 7.2 - 1.2) * 4 + fbm1(T * 2 + 1, 92) * 6;
  const bell = Math.sin(T * 3.1) * 8;
  return (
    <g transform={`translate(${x} ${y}) rotate(-5)`}>
      <ellipse cx={-18} cy={2} rx={30} ry={3} fill="#04061A" opacity={0.45} />
      <path d="M -3.4 2 L -2.6 -82 L 2.6 -82 L 3.6 2 Z" fill="#141A38" />
      <path d="M 1.2 -82 L 2.6 -82 L 3.6 2 L 2.2 2 Z" fill="#8FA3DC" opacity={0.55} />
      <path d="M -18 -64 L 20 -68 L 20 -61 L -18 -57 Z" fill="#161C3C" />
      <path d="M -18 -64 L 20 -68" stroke="#A9BBEE" strokeWidth={1} opacity={0.6} />
      <path d="M -12 -61 L 12 -63.5" stroke="#4A5482" strokeWidth={0.8} opacity={0.8} />
      <path
        d={`M 0 -80 Q -14 ${(-82 + w1 * 0.4).toFixed(1)} -26 ${(-78 + w1).toFixed(1)} Q -36 ${(-76 + w2).toFixed(1)} -48 ${(-74 + w2 * 1.3).toFixed(1)} L -46 ${(-68 + w2 * 1.2).toFixed(1)} Q -34 ${(-70 + w2 * 0.8).toFixed(1)} -24 ${(-72 + w1 * 0.8).toFixed(1)} Q -12 ${(-74 + w1 * 0.3).toFixed(1)} 0 -74 Z`}
        fill="#6E2A3C"
        opacity={0.92}
      />
      <g transform={`rotate(${bell.toFixed(1)} 16 -61)`}>
        <path d="M 16 -61 L 16 -55" stroke="#141A38" strokeWidth={0.8} />
        <path d="M 12.6 -48 Q 16 -58 19.4 -48 Z" fill="#A88E58" />
        <circle cx={16} cy={-47.4} r={1} fill="#D9C08A" />
      </g>
    </g>
  );
};
const Scroll: React.FC<{x: number; y: number}> = ({x, y}) => (
  <g transform={`translate(${x} ${y}) rotate(4)`}>
    <ellipse cx={-6} cy={5} rx={46} ry={4} fill="#04061A" opacity={0.4} />
    <path d="M -30 -2 L 28 -6 L 30 2 L -28 6 Z" fill="#A9B2D2" />
    <path d="M -20 0 L 18 -3 M -18 3 L 16 0" stroke="#6F79A0" strokeWidth={0.8} opacity={0.7} />
    <ellipse cx={-31} cy={1.5} rx={5} ry={7} fill="#5B4A3A" />
    <ellipse cx={-31} cy={1.5} rx={2} ry={3} fill="#2A2230" />
    <path d="M 26 -9 L 34 -10 L 36 4 L 28 5 Z" fill="#6A5640" />
    <path d="M 34 -10 L 36 4" stroke={MOONLIT} strokeWidth={1} opacity={0.55} />
    <path d="M -44 6 Q 0 0 44 5 L 44 10 L -44 10 Z" fill="#36457D" />
  </g>
);
const Cairn: React.FC<{x: number; y: number}> = ({x, y}) => {
  const stones = [
    {dx: 0, dy: -6, rx: 24, ry: 9},
    {dx: 3, dy: -19, rx: 18, ry: 7},
    {dx: -2, dy: -30, rx: 13, ry: 5.5},
    {dx: 1, dy: -39, rx: 8, ry: 4},
  ];
  return (
    <g transform={`translate(${x} ${y})`}>
      <ellipse cx={-16} cy={2} rx={34} ry={4} fill="#04061A" opacity={0.45} />
      {stones.map((s, i) => (
        <g key={i}>
          <ellipse cx={s.dx} cy={s.dy} rx={s.rx} ry={s.ry} fill="#1A2148" />
          <path d={`M ${s.dx - s.rx * 0.3} ${s.dy - s.ry} A ${s.rx} ${s.ry} 0 0 1 ${s.dx + s.rx} ${s.dy}`} stroke={MOONLIT} strokeWidth={1.3} fill="none" opacity={0.55} />
        </g>
      ))}
    </g>
  );
};

// ---------------------------------------------------------------- camel-thorn (骆驼刺)
type Thorn = {x: number; y: number; s: number; seed: number};
const ThornBush: React.FC<{b: Thorn}> = ({b}) => {
  const d = useMemo(() => {
    const r = rng(b.seed);
    let dark = '';
    let lit = '';
    const n = 14 + Math.floor(r() * 9);
    for (let i = 0; i < n; i++) {
      const a = Math.PI * (1.08 + 0.84 * (i / (n - 1))) + (r() - 0.5) * 0.25;
      const L = (9 + r() * 10) * b.s;
      const bx = (r() - 0.5) * 8 * b.s;
      const ex = bx + Math.cos(a) * L;
      const ey = Math.sin(a) * L * 0.9;
      dark += `M ${bx.toFixed(1)} 0 Q ${(bx + Math.cos(a) * L * 0.5 + (r() - 0.5) * 3).toFixed(1)} ${(ey * 0.55).toFixed(1)} ${ex.toFixed(1)} ${ey.toFixed(1)} `;
      if (r() > 0.4) {
        const sx = bx + Math.cos(a) * L * 0.6;
        const sy = ey * 0.6;
        dark += `M ${sx.toFixed(1)} ${sy.toFixed(1)} l ${(Math.cos(a + 0.7) * L * 0.32).toFixed(1)} ${(Math.sin(a + 0.7) * L * 0.32).toFixed(1)} `;
      }
      if (Math.cos(a) > 0.1 && r() > 0.3) lit += `M ${(bx + Math.cos(a) * L * 0.55).toFixed(1)} ${(ey * 0.55).toFixed(1)} L ${ex.toFixed(1)} ${ey.toFixed(1)} `;
    }
    return {dark, lit};
  }, [b]);
  return (
    <g transform={`translate(${b.x.toFixed(0)} ${b.y.toFixed(1)})`}>
      <ellipse cx={-7 * b.s} cy={1.5} rx={17 * b.s} ry={2.6 * b.s} fill="#04061A" opacity={0.45} />
      <path d={d.dark} stroke={INK} strokeWidth={1.5 * Math.sqrt(b.s)} fill="none" strokeLinecap="round" />
      <path d={d.lit} stroke="#A9BBEF" strokeWidth={0.9} fill="none" opacity={0.5} strokeLinecap="round" />
    </g>
  );
};

// ---------------------------------------------------------------- tumbleweed (风滚草), bowled along by the wind
export const TUMBLE = {x0: 1500, v: -760, r: 30, y: 828, t1: 2.45};
const Tumbleweed: React.FC<{T: number}> = ({T}) => {
  const twigs = useMemo(() => {
    const r = rng(77);
    let d = '';
    for (let i = 0; i < 70; i++) {
      const a1 = r() * Math.PI * 2;
      const a2 = a1 + (0.6 + r() * 1.8) * (r() > 0.5 ? 1 : -1);
      const r1 = TUMBLE.r * (0.05 + 0.85 * r());
      const r2 = TUMBLE.r * (0.55 + 0.45 * r());
      const am = (a1 + a2) / 2;
      const rm = TUMBLE.r * (0.85 + 0.4 * r());
      d += `M ${(Math.cos(a1) * r1).toFixed(1)} ${(Math.sin(a1) * r1).toFixed(1)} Q ${(Math.cos(am) * rm).toFixed(1)} ${(Math.sin(am) * rm).toFixed(1)} ${(Math.cos(a2) * r2).toFixed(1)} ${(Math.sin(a2) * r2).toFixed(1)} `;
    }
    return d;
  }, []);
  if (T > TUMBLE.t1) return null;
  const x = TUMBLE.x0 + TUMBLE.v * T;
  const hop = Math.abs(Math.sin(Math.PI * (T * 1.45 + 0.15))) * (13 + 7 * Math.sin(T * 2.1));
  const cy = TUMBLE.y - TUMBLE.r - hop;
  const ang = ((x / TUMBLE.r) * 180) / Math.PI;
  const R = TUMBLE.r;
  return (
    <g>
      <ellipse cx={x - 12} cy={TUMBLE.y + 1} rx={R * (1.15 - hop / 70)} ry={4} fill="#04061A" opacity={(0.42 * (1 - hop / 40)).toFixed(3)} />
      <g transform={`translate(${x.toFixed(1)} ${cy.toFixed(1)}) rotate(${ang.toFixed(1)})`}>
        <circle r={R * 0.82} fill={INK} opacity={0.32} />
        <path d={twigs} stroke="#0C1233" strokeWidth={1.3} fill="none" strokeLinecap="round" />
      </g>
      <path d={`M ${(x - R * 0.25).toFixed(1)} ${(cy - R * 0.97).toFixed(1)} A ${R} ${R} 0 0 1 ${(x + R * 0.97).toFixed(1)} ${(cy + R * 0.2).toFixed(1)}`} stroke="#A7B9EE" strokeWidth={1.4} fill="none" opacity={0.5} strokeDasharray="5 4" strokeDashoffset={(x * 0.7).toFixed(1)} />
    </g>
  );
};

// ---------------------------------------------------------------- tracks
const HoofPrint: React.FC<{x: number; y: number; g: number; o: number}> = ({x, y, g, o}) => {
  const rx = 9.5 + 2.5 * g;
  return (
    <g opacity={o.toFixed(3)}>
      <ellipse cx={x} cy={y + 3} rx={rx} ry={3.2} fill="#121A42" opacity={0.62} />
      <path d={`M ${x - rx + 1} ${y + 1.8} Q ${x} ${y - 0.6} ${x + rx - 1} ${y + 1.8}`} stroke="#94A7DE" strokeWidth={1} fill="none" opacity={0.38} />
      <path d={`M ${x - rx} ${y + 5.2} Q ${x} ${y + 7.4} ${x + rx} ${y + 5.2}`} stroke="#53639C" strokeWidth={1.2} fill="none" opacity={0.55} />
      {g > 0.4 ? <path d={`M ${x - rx - 4} ${y + 4} q -10 -2 -22 1`} stroke="#4D5D96" strokeWidth={2} fill="none" opacity={0.45 * g} strokeLinecap="round" /> : null}
    </g>
  );
};
const DuckPrint: React.FC<{x: number; y: number; o: number}> = ({x, y, o}) => (
  <g opacity={o.toFixed(3)}>
    <path d={`M ${x - 2} ${y} L ${x + 5} ${y - 2.4} M ${x - 2} ${y} L ${x + 6} ${y} M ${x - 2} ${y} L ${x + 5} ${y + 2.4}`} stroke="#131B44" strokeWidth={1.6} strokeLinecap="round" opacity={0.7} />
    <path d={`M ${x + 5} ${y - 2.4} Q ${x + 6.6} ${y - 1} ${x + 6} ${y}`} stroke="#8FA2DA" strokeWidth={0.8} fill="none" opacity={0.4} />
  </g>
);

const Tracks: React.FC<{T: number; xMin: number; xMax: number}> = ({T, xMin, xMax}) => {
  const els: React.ReactNode[] = [];
  // horse: every footfall so far stays in the sand
  for (const f of recentFootfalls(T, T + 1)) {
    if (f.x < xMin || f.x > xMax) continue;
    els.push(<HoofPrint key={`h${f.t.toFixed(4)}${f.near ? 'n' : 'f'}`} x={f.x} y={f.y} g={f.g} o={smoothstep(0, 0.05, T - f.t) * (f.near ? 1 : 0.8)} />);
  }
  // duck: the landing crater, the peel-out trench, the run, the take-off scuff
  if (T >= BEAT.land) {
    const k = easeOutCubic(clamp((T - BEAT.land) / 0.12));
    const cx = DUCK.hopX;
    const cy = DUCK.lane + 2;
    els.push(
      <g key="crater" opacity={k}>
        <ellipse cx={cx} cy={cy + 1} rx={38} ry={7.5} fill="#131B44" opacity={0.6} />
        <path d={`M ${cx - 36} ${cy - 1} Q ${cx} ${cy - 9} ${cx + 36} ${cy - 1}`} stroke="#9AADE4" strokeWidth={1.4} fill="none" opacity={0.42} />
        <path d={`M ${cx - 40} ${cy + 5} Q ${cx} ${cy + 13} ${cx + 40} ${cy + 5}`} stroke="#56679F" strokeWidth={2.4} fill="none" opacity={0.6} />
        {[-52, -46, 47, 55, -30, 34].map((dx, i) => (
          <ellipse key={i} cx={cx + dx} cy={cy + 3 + (i % 3)} rx={3 + (i % 2)} ry={1.2} fill="#5A6BA3" opacity={0.5} />
        ))}
      </g>,
    );
  }
  if (T >= BEAT.peelOut + 0.03) {
    const x0 = runX(BEAT.peelOut) - 34;
    const x1 = runX(Math.min(T, BEAT.runStart + 0.05)) + 4;
    els.push(<path key="trench" d={`M ${x0} ${DUCK.lane + 4} Q ${(x0 + x1) / 2} ${DUCK.lane + 7} ${x1} ${DUCK.lane + 3}`} stroke="#131B44" strokeWidth={4} fill="none" opacity={0.42} strokeLinecap="round" />);
  }
  DUCK_STEPS.forEach((s, i) => {
    if (s.t > T || s.t < BEAT.runStart || s.x < xMin || s.x > xMax) return;
    els.push(<DuckPrint key={`d${i}`} x={s.x} y={DUCK.lane + 3 + (i % 2 ? 2.2 : -1.6)} o={smoothstep(0, 0.04, T - s.t)} />);
  });
  if (T >= BEAT.runEnd) {
    const x0 = runX(BEAT.runEnd);
    const x1 = runX(Math.min(T, BEAT.takeoff));
    els.push(<path key="skid" d={`M ${x0} ${DUCK.lane + 4} L ${x1 + 6} ${DUCK.lane + 4}`} stroke="#131B44" strokeWidth={3} fill="none" opacity={0.45} strokeLinecap="round" />);
  }
  if (T >= BEAT.takeoff) {
    const o = smoothstep(BEAT.takeoff, BEAT.takeoff + 0.05, T);
    els.push(
      <g key="to" opacity={o}>
        <ellipse cx={DUCK.toX + 2} cy={DUCK.lane + 4} rx={16} ry={4} fill="#131B44" opacity={0.55} />
        <path d={`M ${DUCK.toX - 14} ${DUCK.lane + 1.5} Q ${DUCK.toX + 2} ${DUCK.lane - 3} ${DUCK.toX + 18} ${DUCK.lane + 1.5}`} stroke="#9AADE4" strokeWidth={1} fill="none" opacity={0.4} />
      </g>,
    );
  }
  return <g>{els}</g>;
};

// ---------------------------------------------------------------- the ground
export const SandGround: React.FC = () => {
  const {T, cam} = useStory();
  const data = useMemo(() => {
    const r = rng(909);
    let top = `M ${X0} 1500 L ${X0} ${topEdge(X0).toFixed(1)}`;
    let brink = `M ${X0} ${topEdge(X0).toFixed(1)}`;
    for (let x = X0 + 20; x <= X1; x += 20) {
      top += ` L ${x} ${topEdge(x).toFixed(1)}`;
      brink += ` L ${x} ${topEdge(x).toFixed(1)}`;
    }
    top += ` L ${X1} 1500 Z`;
    // wind ripples: short wavy runs, perspective-spaced, jittered (sand, not ruled paper)
    const ripples: {light: string; dark: string; w: number; o: number}[] = [];
    const N = 30;
    for (let i = 0; i < N; i++) {
      const t = i / (N - 1);
      const y0 = 786 + 250 * Math.pow(t, 1.45) + (r() - 0.5) * 4 * t;
      const amp = 0.9 + 3.4 * t;
      const lam = 34 + 120 * t;
      const ph = i * 1.93;
      let light = '';
      let dark = '';
      let pen = false;
      let run = 0;
      let gap = 0;
      const step = 14 + 10 * t;
      const maxRun = 260 + 300 * t;
      for (let x = X0; x <= X1; x += step) {
        const n = fbm1(x / (160 + 220 * t) + i * 7.1, 80 + i);
        let vis = n > 0.12;
        if (gap > 0) {
          vis = false;
          gap -= step;
        }
        const y = y0 + amp * Math.sin(x / lam + ph + 0.8 * Math.sin(x / (lam * 3.7))) + (2 + 4 * t) * fbm1(x / 260, 90 + i);
        if (vis) {
          light += `${pen ? 'L' : 'M'} ${x.toFixed(0)} ${y.toFixed(1)} `;
          dark += `${pen ? 'L' : 'M'} ${x.toFixed(0)} ${(y + 1.1 + 1.8 * t).toFixed(1)} `;
          pen = true;
          run += step;
          if (run > maxRun) {
            gap = 60 + 120 * t;
            run = 0;
            pen = false;
          }
        } else {
          pen = false;
          run = 0;
        }
      }
      ripples.push({light, dark, w: 0.8 + 1.5 * t, o: 0.2 + 0.24 * (1 - Math.abs(t - 0.4))});
    }
    // broad low-frequency mottling so the plain isn't a flat card
    const patches = Array.from({length: 22}, () => ({x: X0 + r() * (X1 - X0), y: 800 + r() * 140, rx: 160 + r() * 360, ry: 10 + r() * 22, dark: r() > 0.45}));
    const pebbles = Array.from({length: 110}, () => ({x: X0 + r() * (X1 - X0), y: 790 + Math.pow(r(), 0.8) * 150, rx: 1.1 + r() * 2.8}));
    const glints = Array.from({length: 150}, () => ({x: X0 + r() * (X1 - X0), y: 780 + Math.pow(r(), 1.2) * 170, p: r() * 6.28, f: 0.6 + r() * 1.6}));
    const thorns: Thorn[] = [];
    for (let x = X0; x < X1; x += 140 + r() * 320) {
      if (Math.abs(x - TOWER.x) < 170) continue;
      thorns.push({x, y: 784 + r() * 22, s: 0.7 + r() * 0.6, seed: Math.floor(r() * 1e6)});
    }
    for (let x = X0 + 80; x < X1; x += 260 + r() * 420) thorns.push({x, y: 908 + r() * 30, s: 1.2 + r() * 0.7, seed: Math.floor(r() * 1e6)});
    thorns.sort((a, b) => a.y - b.y);
    return {top, brink, ripples, pebbles, glints, thorns, patches};
  }, []);
  const xMin = cam.x - 400;
  const xMax = cam.x + 2400;
  const far = data.thorns.filter((t) => t.y < 830);
  const near = data.thorns.filter((t) => t.y >= 830);
  return (
    <Layer z={1} id="sand" mblur bounds={[X0, X1, 330, 1500]}>
      <defs>
        <linearGradient id="sandG" x1="0" y1="770" x2="0" y2="1100" gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor="#34437B" />
          <stop offset={0.18} stopColor="#3A4982" />
          <stop offset={0.32} stopColor="#37467E" />
          <stop offset={0.42} stopColor="#2A376B" />
          <stop offset={0.6} stopColor="#1B2450" />
          <stop offset={1} stopColor="#0A0F27" />
        </linearGradient>
      </defs>
      <path d={data.top} fill="url(#sandG)" />
      {data.patches.map((p, i) => (
        <ellipse key={`p${i}`} cx={p.x} cy={p.y} rx={p.rx} ry={p.ry} fill={p.dark ? '#141B45' : '#7184C0'} opacity={p.dark ? 0.16 : 0.07} />
      ))}
      {data.ripples.map((rp, i) => (
        <g key={i}>
          <path d={rp.dark} stroke="#1E2853" strokeWidth={rp.w * 1.3} fill="none" opacity={rp.o * 1.4} />
          <path d={rp.light} stroke="#7E91C9" strokeWidth={rp.w} fill="none" opacity={rp.o} />
        </g>
      ))}
      <path d={data.brink} stroke={MOONLIT} strokeWidth={1.2} fill="none" opacity={0.32} />
      {data.pebbles.map((p, i) =>
        p.x < xMin || p.x > xMax ? null : (
          <g key={i}>
            <ellipse cx={p.x} cy={p.y} rx={p.rx} ry={p.rx * 0.55} fill="#121940" opacity={0.75} />
            <ellipse cx={p.x + p.rx * 0.3} cy={p.y - p.rx * 0.2} rx={p.rx * 0.5} ry={p.rx * 0.22} fill="#A6B7EA" opacity={0.45} />
          </g>
        ),
      )}
      {/* quartz glints: 「大漠沙如雪」 */}
      {data.glints.map((g, i) => {
        if (g.x < xMin || g.x > xMax) return null;
        const tw = Math.pow(Math.max(0, Math.sin(T * g.f * 2.4 + g.p + (g.x - cam.x) * 0.004)), 8);
        if (tw < 0.05) return null;
        return <circle key={i} cx={g.x} cy={g.y} r={0.9 + 0.8 * tw} fill="#E8F0FF" opacity={(0.85 * tw).toFixed(3)} />;
      })}
      {far.map((t, i) => (t.x < xMin || t.x > xMax ? null : <ThornBush key={`f${i}`} b={t} />))}
      <Fox T={T} />
      <BuriedBook x={1330} y={812} T={T} />
      <Waypost x={1990} y={808} T={T} />
      <Scroll x={2640} y={814} />
      <Cairn x={3180} y={812} />
      <NightBookTower T={T} />
      <Tracks T={T} xMin={xMin} xMax={xMax} />
      <Tumbleweed T={T} />
      {near.map((t, i) => (t.x < xMin || t.x > xMax ? null : <ThornBush key={`n${i}`} b={t} />))}
    </Layer>
  );
};
