import React, {useMemo} from 'react';
import {Img, staticFile} from 'remotion';
import {Layer, useStory} from '../lib/story';
import {clamp, easeInOutCubic, fbm1, rng, smoothstep} from '../lib/math';
import {BEAT} from '../lib/timeline';

/** 「大漠沙如雪，燕山月似钩」— a hook-shaped crescent, low over the destination */
export const MOON = {x: 1690, y: 175, r: 38};

/** baked sky (gradient, airglow, Milky Way, star dust) — scripts/desert_sky.py */
export const NightSkyPlate: React.FC = () => (
  <Layer z={Infinity} id="skyPlate" svg={false} bounds={[-40, 1960, -40, 1120]}>
    <Img src={staticFile('desert_sky.png')} style={{position: 'absolute', left: -40, top: -40, width: 2000, height: 1160}} />
  </Layer>
);

type Star = {x: number; y: number; s: number; p: number; f: number; c: string; spike: boolean};
const STAR_COLS = ['#F4F7FF', '#DDE8FF', '#FFF1DC', '#CFE0FF'];

// the knowledge graph hidden in the stars: nodes + edges that draw while the question is asked
const NODES = [
  {x: 150, y: 128}, {x: 262, y: 70}, {x: 372, y: 140}, {x: 330, y: 246}, {x: 480, y: 64}, {x: 552, y: 176}, {x: 208, y: 228},
];
const EDGES: [number, number][] = [[0, 1], [1, 2], [2, 3], [3, 6], [6, 0], [2, 4], [4, 5], [2, 5]];
const EDGE_T0 = 0.75;
const EDGE_STEP = 0.19;
const EDGE_DUR = 0.42;

const METEORS = [
  {t: 1.02, x: 1520, y: 34, ang: 158, len: 330, dur: 0.5, w: 2.2},
  {t: 3.58, x: 520, y: 52, ang: 150, len: 300, dur: 0.42, w: 1.8},
];

export const NightSky: React.FC = () => {
  const {T} = useStory();
  const stars = useMemo<Star[]>(() => {
    const r = rng(2024);
    const out: Star[] = [];
    for (let i = 0; i < 150; i++) {
      const y = -30 + Math.pow(r(), 1.35) * 660;
      const x = -30 + r() * 1980;
      const dm = Math.hypot(x - MOON.x, y - MOON.y);
      if (dm < 120 + r() * 60) continue;
      out.push({x, y, s: 0.6 + Math.pow(r(), 3) * 1.9, p: r() * 6.28, f: 0.6 + r() * 2.2, c: STAR_COLS[Math.floor(r() * 4)], spike: false});
    }
    // a handful of bright stars with diffraction spikes
    [[118, 300], [640, 34], [1090, 108], [1325, 198], [1880, 330], [905, 560], [60, 520]].forEach(([x, y], i) =>
      out.push({x, y, s: 2.1 + (i % 3) * 0.35, p: i * 1.7, f: 0.9 + (i % 4) * 0.3, c: STAR_COLS[i % 4], spike: true}),
    );
    return out;
  }, []);
  const gold = smoothstep(BEAT.mount, BEAT.mount + 0.5, T);
  return (
    <Layer z={Infinity} id="skyFx" bounds={[-40, 1960, -40, 1120]}>
      <defs>
        <radialGradient id="moonGlow">
          <stop offset={0} stopColor="#E6EEFF" stopOpacity={0.5} />
          <stop offset={0.35} stopColor="#B8CCF5" stopOpacity={0.16} />
          <stop offset={1} stopColor="#9FB6EE" stopOpacity={0} />
        </radialGradient>
        <radialGradient id="moonLit" cx={MOON.x + 12} cy={MOON.y + 10} r={MOON.r * 1.3} gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor="#FFFDF4" />
          <stop offset={0.7} stopColor="#F1EEDD" />
          <stop offset={1} stopColor="#D9DAD0" />
        </radialGradient>
        <mask id="moonMask" maskUnits="userSpaceOnUse" x={MOON.x - 60} y={MOON.y - 60} width={120} height={120}>
          <rect x={MOON.x - 60} y={MOON.y - 60} width={120} height={120} fill="black" />
          <circle cx={MOON.x} cy={MOON.y} r={MOON.r} fill="white" />
          <circle cx={MOON.x - 15} cy={MOON.y - 13} r={MOON.r * 0.93} fill="black" />
        </mask>
        <radialGradient id="starGlow">
          <stop offset={0} stopColor="#FFFFFF" stopOpacity={0.9} />
          <stop offset={1} stopColor="#CFE0FF" stopOpacity={0} />
        </radialGradient>
        {METEORS.map((m, i) => (
          <linearGradient key={i} id={`met${i}`} x1="0" y1="0" x2="1" y2="0">
            <stop offset={0} stopColor="#CFE0FF" stopOpacity={0} />
            <stop offset={0.8} stopColor="#E8F0FF" stopOpacity={0.55} />
            <stop offset={1} stopColor="#FFFFFF" stopOpacity={1} />
          </linearGradient>
        ))}
      </defs>
      {/* twinkling stars */}
      {stars.map((s, i) => {
        const tw = 0.6 + 0.4 * Math.sin(T * s.f * 2.2 + s.p) * Math.sin(T * s.f * 0.7 + s.p * 2);
        const ext = clamp((690 - s.y) / 160);
        const o = clamp(tw) * ext;
        if (o < 0.02) return null;
        return s.spike ? (
          <g key={i} opacity={o}>
            <circle cx={s.x} cy={s.y} r={s.s * 4.2} fill="url(#starGlow)" opacity={0.5} />
            <path d={`M ${s.x - s.s * 6} ${s.y} L ${s.x + s.s * 6} ${s.y} M ${s.x} ${s.y - s.s * 6} L ${s.x} ${s.y + s.s * 6}`} stroke={s.c} strokeWidth={0.7} opacity={0.75} />
            <circle cx={s.x} cy={s.y} r={s.s * 0.75} fill="#FFFFFF" />
          </g>
        ) : (
          <circle key={i} cx={s.x} cy={s.y} r={s.s * 0.62} fill={s.c} opacity={o * 0.9} />
        );
      })}
      {/* the constellation: a knowledge graph quietly drawing itself */}
      <g>
        {EDGES.map(([a, b], i) => {
          const k = easeInOutCubic(clamp((T - EDGE_T0 - i * EDGE_STEP) / EDGE_DUR));
          if (k <= 0) return null;
          const A = NODES[a];
          const B = NODES[b];
          const x2 = A.x + (B.x - A.x) * k;
          const y2 = A.y + (B.y - A.y) * k;
          const col = gold > 0 ? '#FFD9A0' : '#BCD0FF';
          return <line key={i} x1={A.x} y1={A.y} x2={x2.toFixed(1)} y2={y2.toFixed(1)} stroke={col} strokeWidth={1.1} opacity={0.34 + 0.2 * gold} strokeLinecap="round" />;
        })}
        {NODES.map((n, i) => {
          const lit = smoothstep(EDGE_T0 + i * 0.2 - 0.1, EDGE_T0 + i * 0.2 + 0.25, T);
          const pulse = gold * Math.max(0, Math.sin(Math.PI * clamp((T - BEAT.mount - i * 0.05) / 0.6)));
          const tw = 0.85 + 0.15 * Math.sin(T * 2.4 + i * 1.3);
          return (
            <g key={i}>
              <circle cx={n.x} cy={n.y} r={7 + 6 * pulse} fill="url(#starGlow)" opacity={(0.25 + 0.35 * lit + 0.4 * pulse) * tw} />
              <circle cx={n.x} cy={n.y} r={1.5 + 0.9 * lit} fill={pulse > 0.05 ? '#FFE7B8' : '#F4F8FF'} opacity={(0.6 + 0.4 * lit) * tw} />
            </g>
          );
        })}
      </g>
      {/* meteors */}
      {METEORS.map((m, i) => {
        const u = (T - m.t) / m.dur;
        if (u < 0 || u > 1) return null;
        const a = (m.ang * Math.PI) / 180;
        const travel = 420 * easeInOutCubic(u);
        const hx = m.x + Math.cos(a) * travel;
        const hy = m.y + Math.sin(a) * travel;
        const o = Math.sin(Math.PI * u);
        const len = m.len * (0.4 + 0.6 * Math.sin(Math.PI * Math.min(1, u * 1.4)));
        return (
          <g key={i} opacity={o}>
            <g transform={`translate(${hx.toFixed(1)} ${hy.toFixed(1)}) rotate(${m.ang})`}>
              <path d={`M ${-len} 0 L 0 ${-m.w / 2} L 0 ${m.w / 2} Z`} fill={`url(#met${i})`} />
            </g>
            <circle cx={hx} cy={hy} r={m.w * 1.6} fill="#FFFFFF" />
            <circle cx={hx} cy={hy} r={m.w * 6} fill="url(#starGlow)" opacity={0.6} />
          </g>
        );
      })}
      {/* the crescent */}
      <circle cx={MOON.x} cy={MOON.y} r={190} fill="url(#moonGlow)" />
      <circle cx={MOON.x} cy={MOON.y} r={MOON.r} fill="#2B3A66" opacity={0.55} />
      <g mask="url(#moonMask)">
        <circle cx={MOON.x} cy={MOON.y} r={MOON.r} fill="url(#moonLit)" />
        <ellipse cx={MOON.x + 22} cy={MOON.y + 14} rx={8} ry={6} fill="#C9CBC4" opacity={0.45} />
        <ellipse cx={MOON.x + 8} cy={MOON.y + 29} rx={6} ry={4} fill="#C9CBC4" opacity={0.4} />
      </g>
    </Layer>
  );
};

/** thin moonlit cirrus drifting past the crescent (soft, patchy — brighter where the moon lights it) */
export const NightWisps: React.FC = () => {
  const {T} = useStory();
  const wisps = [
    {x: 1590, y: 226, rx: 300, ry: 15, o: 0.34, v: 7, seed: 1},
    {x: 1930, y: 150, rx: 240, ry: 11, o: 0.2, v: 10, seed: 2},
    {x: 1160, y: 104, rx: 360, ry: 13, o: 0.12, v: 6, seed: 3},
    {x: 430, y: 346, rx: 440, ry: 16, o: 0.08, v: 8, seed: 4},
  ];
  const parts = useMemo(
    () =>
      wisps.map((w) => {
        const r = rng(w.seed * 31);
        return Array.from({length: 6}, () => ({dx: (r() - 0.5) * w.rx * 1.2, dy: (r() - 0.5) * w.ry * 1.4, sx: 0.3 + r() * 0.5, sy: 0.5 + r() * 0.7, o: 0.5 + r() * 0.5}));
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [],
  );
  return (
    <Layer z={16} id="wisps" dof={3.2} bounds={[-600, 2900, -100, 600]}>
      <defs>
        <radialGradient id="wispR">
          <stop offset={0} stopColor="#C9D8FA" stopOpacity={1} />
          <stop offset={0.55} stopColor="#9FB2E4" stopOpacity={0.55} />
          <stop offset={1} stopColor="#6F82B8" stopOpacity={0} />
        </radialGradient>
      </defs>
      {wisps.map((w, i) => {
        const x = w.x - T * w.v + fbm1(T * 0.2, i) * 8;
        return (
          <g key={i} opacity={w.o}>
            {parts[i].map((p, j) => (
              <ellipse key={j} cx={(x + p.dx).toFixed(1)} cy={(w.y + p.dy).toFixed(1)} rx={(w.rx * p.sx).toFixed(1)} ry={(w.ry * p.sy).toFixed(1)} fill="url(#wispR)" opacity={p.o} />
            ))}
          </g>
        );
      })}
    </Layer>
  );
};
