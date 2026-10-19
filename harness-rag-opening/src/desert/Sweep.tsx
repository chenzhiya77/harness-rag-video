import React from 'react';
import {useStory} from '../lib/story';
import {clamp, lerp, mixColor, rng, smoothstep} from '../lib/math';
import {H} from '../lib/timeline';
import {edgeX} from '../fx/Curtain';
import {CARD, LAST, STEPS} from '../stage/IngestionStage';
import {Mote, motePos, stageToScreen, SWEEP, sweepMotes} from './extras';

/**
 * 沙 → 数据 — as the curtain is drawn, the wind tears moonlit sand and loose book pages off its hem.
 * They swirl across the opening stage and settle into chapter one: the pages fly into the 「文档」
 * card, the sand pours onto the flow line and rides it as glints of data.
 * <SandSweep> is a top overlay (screen coords); <SweepOnLine> lives inside the stage svg.
 */
const SAND = '#C9D5F7';
const AMBER = '#FFC46B';
const TEAL = '#9FE7DC';
const PAPER = '#DCE2F4';
const PAPER_BACK = '#9EA9CF';
const WARM_PAPER = '#FFE3B0';
const FLOW_Y = CARD.y;
const RIDE_V = 300; // same speed as the stage's packets

const PAGE_FULL = 'M -10 -13 L 6 -13 L 10 -9 L 10 13 L -10 13 Z';
const PAGE_TORN = 'M -10 -13 L 10 -13 L 10 1 L 6 4 L 3 0.5 L -1 5 L -5 1.5 L -10 4 Z';
const PAGE_LINES_FULL = 'M -6 -7 L 5 -7 M -6 -2.5 L 6 -2.5 M -6 2 L 6 2 M -6 6.5 L 2 6.5';
const PAGE_LINES_TORN = 'M -6 -7 L 6 -7 M -6 -3 L 5 -3';

const tint = (m: Mote) => (m.hue > 0.5 ? TEAL : AMBER);

type Puff = {ts: number; y0: number; life: number; r0: number; r1: number; dx: number; o: number};
let PUFFS: Puff[] | null = null;
const puffs = () => {
  if (PUFFS) return PUFFS;
  const r = rng(7311);
  PUFFS = Array.from({length: 18}, (_, i) => ({ts: SWEEP.t0 + 0.04 + (i / 17) * 1.2 + (r() - 0.5) * 0.05, y0: 640 + r() * 320, life: 0.9 + r() * 0.5, r0: 26 + r() * 20, r1: 90 + r() * 60, dx: 30 + r() * 70, o: 0.09 + r() * 0.07}));
  return PUFFS;
};

export const SandSweep: React.FC = () => {
  const {T} = useStory();
  if (T < SWEEP.t0 - 0.02 || T > 8.4) return null;
  const motes = sweepMotes();
  const dust: React.ReactNode[] = [];
  const streaks: React.ReactNode[] = [];
  const glows: React.ReactNode[] = [];
  const pages: React.ReactNode[] = [];
  const flashes: React.ReactNode[] = [];
  // sand kicked up into the air by the hem
  puffs().forEach((pf, i) => {
    const a = T - pf.ts;
    if (a < 0 || a > pf.life) return;
    const v = a / pf.life;
    const x = edgeX(pf.y0, pf.ts) + pf.dx * (0.4 + v);
    const y = pf.y0 - 50 * v;
    dust.push(<ellipse key={i} cx={x.toFixed(1)} cy={y.toFixed(1)} rx={lerp(pf.r0, pf.r1, Math.sqrt(v)).toFixed(1)} ry={(lerp(pf.r0, pf.r1, Math.sqrt(v)) * 0.6).toFixed(1)} fill="url(#sweepDust)" opacity={(pf.o * Math.sin(Math.PI * Math.min(1, v * 1.3)) * (1 - v)).toFixed(3)} />);
  });
  motes.forEach((m, i) => {
    const p = motePos(m, T);
    if (m.kind === 'sand') {
      if (p) {
        if (p.phase === 'float') {
          const k = clamp((T - m.tf) / Math.max(0.01, m.ta - m.tf));
          const tw = 0.62 + 0.3 * Math.sin(T * 11 + m.sph * 6.28);
          const o = tw * (m.lands ? 1 : 1 - smoothstep(0.4, 1, k));
          streaks.push(<circle key={i} cx={p.x.toFixed(1)} cy={p.y.toFixed(1)} r={(0.55 + 0.55 * m.size).toFixed(2)} fill={SAND} opacity={o.toFixed(3)} />);
          if (m.glow) glows.push(<circle key={i} cx={p.x.toFixed(1)} cy={p.y.toFixed(1)} r={(3 + 2 * m.size).toFixed(1)} fill={SAND} opacity={(0.35 * o).toFixed(3)} />);
        } else {
          const q = motePos(m, T - 0.022) ?? p;
          let dx = p.x - q.x;
          let dy = p.y - q.y;
          const len = Math.hypot(dx, dy);
          const maxL = p.phase === 'snap' ? 9 : 13;
          if (len > maxL) {
            dx *= maxL / len;
            dy *= maxL / len;
          }
          const c = mixColor(SAND, tint(m), p.warm);
          const o = p.phase === 'snap' ? 1 : smoothstep(0, 0.1, p.u * 2) * 0.62;
          streaks.push(<line key={i} x1={(p.x - dx).toFixed(1)} y1={(p.y - dy).toFixed(1)} x2={p.x.toFixed(1)} y2={p.y.toFixed(1)} stroke={c} strokeWidth={(m.size * (p.phase === 'snap' ? 1.6 : 1.0)).toFixed(2)} strokeLinecap="round" opacity={o.toFixed(3)} />);
          if (m.glow || p.phase === 'snap') glows.push(<circle key={i} cx={p.x.toFixed(1)} cy={p.y.toFixed(1)} r={(3.2 + 2.4 * m.size).toFixed(1)} fill={c} opacity={(o * (p.phase === 'snap' ? 0.6 : 0.4)).toFixed(3)} />);
        }
      }
      // the grain ignites as it hits the line
      const a = T - m.ta - SWEEP.snap;
      if (m.lands && a >= 0 && a < 0.22) {
        const L = stageToScreen(m.tx, m.ty, T);
        const v = a / 0.22;
        const c = tint(m);
        flashes.push(
          <g key={`f${i}`}>
            <circle cx={L.x.toFixed(1)} cy={L.y.toFixed(1)} r={(4 + 7 * v).toFixed(1)} fill={c} opacity={(0.45 * (1 - v)).toFixed(3)} />
            <circle cx={L.x.toFixed(1)} cy={L.y.toFixed(1)} r={1.6} fill="#FFF6DE" opacity={(1 - v).toFixed(3)} />
          </g>,
        );
      }
      return;
    }
    // ---- pages
    if (p) {
      const age = T - m.ts;
      const warm = p.warm;
      const shrink = lerp(1, 0.38, smoothstep(0.62, 1, p.u));
      const s = m.size * shrink;
      const fl = Math.cos(2 * Math.PI * m.flip * age + m.sph * 6.28);
      const sx = Math.sign(fl || 1) * Math.max(0.14, Math.abs(fl));
      const back = fl < 0;
      const rot = m.rot0 + m.spin * 300 * age;
      const o = smoothstep(0, 0.06, p.u) * (1 - 0.55 * smoothstep(0.85, 1, p.u));
      const fill = back ? mixColor(PAPER_BACK, '#D9A66A', warm) : mixColor(PAPER, WARM_PAPER, warm);
      const torn = i % 3 === 1;
      pages.push(
        <g key={i} transform={`translate(${p.x.toFixed(1)} ${p.y.toFixed(1)}) rotate(${rot.toFixed(1)}) scale(${(s * sx).toFixed(3)} ${s.toFixed(3)})`} opacity={o.toFixed(3)}>
          <path d={torn ? PAGE_TORN : PAGE_FULL} fill={fill} />
          {!back ? <path d={torn ? PAGE_LINES_TORN : PAGE_LINES_FULL} stroke={mixColor('#7D86B8', '#B07A3A', warm)} strokeWidth={1.3} strokeLinecap="round" /> : null}
          {!back && !torn ? <path d="M 6 -13 L 6 -9 L 10 -9" fill="none" stroke={mixColor('#AEB8DA', '#D9A66A', warm)} strokeWidth={1} /> : null}
        </g>,
      );
      glows.push(<circle key={`pg${i}`} cx={p.x.toFixed(1)} cy={p.y.toFixed(1)} r={(16 * s).toFixed(1)} fill={mixColor('#AFC0EE', AMBER, warm)} opacity={(o * (0.14 + 0.3 * warm)).toFixed(3)} />);
    }
    // docking flash in the 「文档」 card
    const a = T - m.ta;
    if (a >= 0 && a < 0.36) {
      const L = stageToScreen(m.tx, m.ty, T);
      const v = a / 0.36;
      flashes.push(
        <g key={`fl${i}`}>
          <circle cx={L.x.toFixed(1)} cy={L.y.toFixed(1)} r={(5 + 30 * Math.sqrt(v)).toFixed(1)} fill="none" stroke="#FFE2A8" strokeWidth={(2.2 * (1 - v) + 0.4).toFixed(2)} opacity={(0.75 * (1 - v)).toFixed(3)} />
          <circle cx={L.x.toFixed(1)} cy={L.y.toFixed(1)} r={(10 + 8 * v).toFixed(1)} fill="#FFD48A" opacity={(0.5 * Math.pow(1 - v, 2)).toFixed(3)} />
        </g>,
      );
    }
  });
  return (
    <svg width={1920} height={H} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible', pointerEvents: 'none'}}>
      <defs>
        <filter id="sweepGlow" x="-10%" y="-10%" width="120%" height="120%">
          <feGaussianBlur stdDeviation="5" />
        </filter>
        <radialGradient id="sweepDust">
          <stop offset={0} stopColor="#A9B8E6" stopOpacity={1} />
          <stop offset={0.6} stopColor="#A9B8E6" stopOpacity={0.45} />
          <stop offset={1} stopColor="#A9B8E6" stopOpacity={0} />
        </radialGradient>
      </defs>
      {dust}
      <g filter="url(#sweepGlow)">{glows}</g>
      {streaks}
      {pages}
      {flashes}
    </svg>
  );
};

/** grains that have settled on the flow line ride it as glints of data (stage coords) */
export const SweepOnLine: React.FC = () => {
  const {T} = useStory();
  if (T < SWEEP.t0 + 0.4 || T > 9.5) return null;
  const x1 = STEPS[LAST].x;
  const els: React.ReactNode[] = [];
  sweepMotes().forEach((m, i) => {
    if (m.kind !== 'sand' || !m.lands) return;
    const a = T - m.ta - SWEEP.snap;
    if (a < 0 || a > Math.max(m.run, 0.3)) return;
    const c = tint(m);
    if (a < 0.3) {
      // landing splash
      const v = a / 0.3;
      els.push(<circle key={`s${i}`} cx={m.tx.toFixed(1)} cy={FLOW_Y} r={(2 + 11 * Math.sqrt(v)).toFixed(1)} fill="none" stroke={c} strokeWidth={1.2} opacity={(0.55 * (1 - v)).toFixed(3)} />);
    }
    if (a > m.run) return;
    const x = m.tx + RIDE_V * a;
    const o = smoothstep(0, 0.05, a) * (1 - smoothstep(m.run * 0.55, m.run, a)) * (1 - smoothstep(x1 - 30, x1, x));
    if (o < 0.02) return;
    const y = FLOW_Y + Math.sin(a * 9 + m.sph * 6.28) * 1.2;
    els.push(
      <g key={`g${i}`} opacity={o.toFixed(3)}>
        <circle cx={x.toFixed(1)} cy={y.toFixed(1)} r={(4 + 2 * m.size).toFixed(1)} fill={c} opacity={0.2} />
        <circle cx={x.toFixed(1)} cy={y.toFixed(1)} r={clamp(1.1 + 0.9 * m.size, 1, 3).toFixed(2)} fill={c} />
      </g>,
    );
  });
  return <g>{els}</g>;
};
