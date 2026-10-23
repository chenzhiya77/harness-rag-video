import React, {useMemo} from 'react';
import {AbsoluteFill} from 'remotion';
import {clamp, easeInOutCubic, easeOutBack, easeOutCubic, lerp, rng, smoothstep} from '../lib/math';
import {curtainPassTime, H, W} from '../lib/timeline';
import {useStory} from '../lib/story';
import {isDesert} from '../lib/theme';
import {IconChunk, IconDocs, IconExtract, IconMerge, IconParse, IconWiki} from './Icons';

/**
 * Chapter 01 — 入库流程 (the ingestion pipeline), revealed behind the curtain.
 * Each element appears exactly when the curtain edge passes over it.
 */
export const CARD = {w: 244, h: 226, y: 664};
/** 文档 → 解析 → 切片 → 抽取 → 归一 → Wiki (three acts: 文档→切片 · 切片→实体 · 实体→Wiki) */
export const STEPS = [
  {x: 250, zh: '文档', en: 'LOAD', Icon: IconDocs},
  {x: 534, zh: '解析', en: 'PARSE', Icon: IconParse},
  {x: 818, zh: '切片', en: 'CHUNK', Icon: IconChunk},
  {x: 1102, zh: '抽取', en: 'EXTRACT', Icon: IconExtract},
  {x: 1386, zh: '归一', en: 'MERGE', Icon: IconMerge},
  {x: 1670, zh: 'Wiki', en: 'WIKI', Icon: IconWiki},
];
export const LAST = STEPS.length - 1;
const FLOW_Y = CARD.y;
const PACKET_V = 300;
const PACKET_EVERY = 0.34;

const reveal = (x: number, T: number, delay = 0.08, dur = 0.55) => clamp((T - curtainPassTime(x) - delay) / dur);

const Grid: React.FC<{T: number}> = ({T}) => {
  const hy = 560;
  const vx = 960;
  const lines: React.ReactNode[] = [];
  for (let i = -16; i <= 16; i++) {
    const xb = vx + i * 150;
    lines.push(<line key={`v${i}`} x1={vx + i * 12} y1={hy} x2={xb} y2={H + 40} stroke="#5D57B8" strokeWidth={1} opacity={0.3} />);
  }
  const scroll = (T * 0.35) % 1;
  for (let j = 0; j < 14; j++) {
    const d = (j + 1 - scroll) / 14;
    const y = hy + (H + 40 - hy) * Math.pow(d, 2.2);
    lines.push(<line key={`h${j}`} x1={0} y1={y} x2={W} y2={y} stroke="#5D57B8" strokeWidth={1} opacity={0.08 + 0.32 * d} />);
  }
  return (
    <g>
      <defs>
        <linearGradient id="floorFade" x1={0} y1={hy} x2={0} y2={H} gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor="#14103A" stopOpacity={1} />
          <stop offset={0.35} stopColor="#14103A" stopOpacity={0} />
        </linearGradient>
      </defs>
      {lines}
      <rect x={0} y={hy} width={W} height={H - hy} fill="url(#floorFade)" />
    </g>
  );
};

const Stars: React.FC<{T: number}> = ({T}) => {
  const stars = useMemo(() => {
    const r = rng(4242);
    return Array.from({length: 120}, () => ({x: r() * W, y: r() * 560, s: 0.6 + r() * 1.6, p: r() * 6.28, f: 0.6 + r() * 2}));
  }, []);
  return (
    <g>
      {stars.map((s, i) => (
        <circle key={i} cx={s.x} cy={s.y} r={s.s} fill="#DCD8FF" opacity={0.25 + 0.45 * Math.pow(0.5 + 0.5 * Math.sin(T * s.f + s.p), 2)} />
      ))}
    </g>
  );
};

/** loose pages from the world drift up through the stage (visual continuity) */
const Pages: React.FC<{T: number}> = ({T}) => {
  const pages = useMemo(() => {
    const r = rng(9090);
    return Array.from({length: 16}, () => ({x: r() * W, y0: 300 + r() * 800, s: 0.6 + r() * 0.9, v: 14 + r() * 26, p: r() * 6.28, o: 0.08 + r() * 0.14}));
  }, []);
  return (
    <g>
      {pages.map((pg, i) => {
        const y = pg.y0 - pg.v * T;
        const x = pg.x + Math.sin(T * 0.6 + pg.p) * 24;
        const a = Math.sin(T * 0.8 + pg.p) * 25;
        return (
          <g key={i} transform={`translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${a.toFixed(1)}) scale(${pg.s.toFixed(2)})`} opacity={pg.o}>
            <rect x={-10} y={-13} width={20} height={26} rx={2} fill="#E9DDFF" />
            <path d="M -6 -6 L 6 -6 M -6 -1 L 6 -1 M -6 4 L 3 4" stroke="#7D6CC9" strokeWidth={1.2} />
          </g>
        );
      })}
    </g>
  );
};

/** data packets travelling the pipeline: page -> parsed -> chunks -> entities -> merged entity -> wiki */
const Packets: React.FC<{T: number; lineOn: number}> = ({T, lineOn}) => {
  const t0 = curtainPassTime(STEPS[0].x) + 0.5;
  const els: React.ReactNode[] = [];
  const x0 = STEPS[0].x;
  const x1 = STEPS[LAST].x;
  for (let k = 0; k < 40; k++) {
    const ts = t0 + k * PACKET_EVERY;
    const age = T - ts;
    if (age < 0) break;
    const x = x0 + PACKET_V * age;
    if (x > x1 + 4) continue;
    // a packet may only travel where the line has already been drawn
    if (x > lerp(x0, x1, lineOn) + 2) continue;
    const y = FLOW_Y + Math.sin(age * 5 + k) * 2;
    const fade = smoothstep(x0, x0 + 40, x) * (1 - smoothstep(x1 - 30, x1, x));
    const tr = `translate(${x.toFixed(1)} ${y.toFixed(1)})`;
    if (x < STEPS[2].x) {
      const parsed = x > STEPS[1].x;
      els.push(
        <g key={k} transform={tr} opacity={fade}>
          <rect x={-8} y={-10} width={16} height={20} rx={3} fill={parsed ? '#FFE0A6' : '#FFC46B'} />
          {parsed ? <path d="M -4 -4 L 4 -4 M -4 0 L 4 0 M -4 4 L 2 4" stroke="#8A5A1E" strokeWidth={1.4} strokeLinecap="round" /> : null}
        </g>,
      );
    } else if (x < STEPS[3].x) {
      // chunks: the page splits into slices
      const s = smoothstep(STEPS[2].x, STEPS[2].x + 50, x);
      els.push(
        <g key={k} transform={tr} opacity={fade}>
          {[-1, 0, 1].map((j) => (
            <rect key={j} x={-8} y={-2.5 + j * lerp(5.5, 8, s)} width={16} height={5} rx={1.5} fill="#FFD48A" />
          ))}
        </g>,
      );
    } else if (x < STEPS[4].x) {
      // entities: each slice gives off little cyan stars
      const s = smoothstep(STEPS[3].x, STEPS[3].x + 60, x);
      els.push(
        <g key={k} transform={tr} opacity={fade}>
          {[-1, 0, 1].map((j) => (
            <rect key={j} x={-8 - 6 * s} y={-2.5 + j * 8} width={16 - 4 * s} height={5} rx={1.5} fill="#FFD48A" opacity={1 - 0.55 * s} />
          ))}
          {[-1, 0, 1].map((j) => (
            <circle key={`e${j}`} cx={lerp(0, 10, s)} cy={j * lerp(4, 9, s) - 6 * s} r={2.6} fill="#9FE7DC" opacity={s} />
          ))}
        </g>,
      );
    } else {
      // merge: the stars that name the same thing fold into one gold star
      const s = smoothstep(STEPS[4].x, STEPS[4].x + 70, x);
      els.push(
        <g key={k} transform={tr} opacity={fade}>
          {[-1, 1].map((j) => (
            <circle key={j} cx={0} cy={j * 9 * (1 - s)} r={2.6} fill="#9FE7DC" opacity={1 - s} />
          ))}
          <circle cx={0} cy={0} r={lerp(2.6, 4.4, s)} fill={s > 0.5 ? '#FFC46B' : '#9FE7DC'} />
          <circle cx={0} cy={0} r={13} fill="#FFC46B" opacity={0.16 * s} />
        </g>,
      );
    }
  }
  return <g>{els}</g>;
};

const Card: React.FC<{i: number; T: number}> = ({i, T}) => {
  const st = STEPS[i];
  const u = reveal(st.x - CARD.w / 2, T);
  if (u <= 0) return null;
  const e = easeOutBack(u, 1.4);
  const left = st.x - CARD.w / 2;
  const top = CARD.y - CARD.h / 2;
  const arrive = T - curtainPassTime(STEPS[0].x) - 0.5 - (st.x - STEPS[0].x) / PACKET_V;
  // pulse each time a packet docks at this station
  const ph = arrive > 0 ? (arrive % PACKET_EVERY) / PACKET_EVERY : 1;
  const pulse = arrive > 0 ? Math.exp(-ph * 6) : 0;
  const flash = Math.exp(-6 * Math.max(0, T - curtainPassTime(left) - 0.08));
  const Icon = st.Icon;
  return (
    <div
      style={{
        position: 'absolute',
        left,
        top,
        width: CARD.w,
        height: CARD.h,
        borderRadius: 26,
        opacity: clamp(u * 2),
        transform: `translateY(${((1 - e) * 46).toFixed(2)}px) scale(${lerp(0.9, 1, e).toFixed(4)})`,
        background: 'linear-gradient(160deg, rgba(255,255,255,0.13), rgba(255,255,255,0.035) 55%, rgba(120,110,255,0.06))',
        border: `1.5px solid rgba(255,236,210,${(0.2 + 0.35 * flash + 0.25 * pulse).toFixed(3)})`,
        boxShadow: `0 24px 60px rgba(4,2,20,0.55), inset 0 1px 0 rgba(255,255,255,0.22), 0 0 ${(30 + 40 * pulse).toFixed(1)}px rgba(255,190,100,${(0.06 + 0.35 * flash + 0.18 * pulse).toFixed(3)})`,
        backdropFilter: 'blur(14px)',
        overflow: 'hidden',
      }}
    >
      <div style={{position: 'absolute', left: 22, top: 18, fontFamily: '"Liberation Mono", monospace', fontSize: 17, letterSpacing: '0.12em', color: '#FFC46B', opacity: 0.9}}>{`0${i + 1}`}</div>
      <svg width={92} height={92} viewBox="0 0 64 64" style={{position: 'absolute', left: (CARD.w - 92) / 2, top: 30}}>
        <Icon t={T} pulse={i === LAST ? pulse : 0} />
      </svg>
      <div style={{position: 'absolute', left: 0, right: 0, top: 134, textAlign: 'center', fontFamily: '"Noto Sans CJK SC", sans-serif', fontWeight: 700, fontSize: 34, color: '#FFF5E6', letterSpacing: '0.06em'}}>
        {st.zh}
      </div>
      <div style={{position: 'absolute', left: 0, right: 0, top: 184, textAlign: 'center', fontFamily: '"Liberation Mono", monospace', fontSize: 15, color: '#ABA5E6', letterSpacing: '0.32em'}}>{st.en}</div>
      {/* sheen sweep on reveal */}
      <div
        style={{
          position: 'absolute',
          top: -40,
          bottom: -40,
          width: 70,
          left: lerp(-120, CARD.w + 60, easeInOutCubic(clamp(u * 1.3))),
          transform: 'rotate(18deg)',
          background: 'linear-gradient(90deg, rgba(255,255,255,0), rgba(255,244,220,0.28), rgba(255,255,255,0))',
        }}
      />
    </div>
  );
};

/**
 * 夜 · 大漠 only — a 烽燧 on the horizon behind every card (the same towers that mark progress in chapter one).
 * Each one catches fire when the flow line reaches its card: 玉门关外, the relay of beacons lights up station by station.
 */
const BEACON = {bw: 250, tw: 160, h: 470, s: 0.081};
const invEaseInOutCubic = (f: number) => (f < 0.5 ? Math.cbrt(f / 4) : 1 - Math.cbrt(2 * (1 - f)) / 2);
export const beaconIgniteT = (i: number, lineStart: number, lineEnd: number) => {
  const f = (STEPS[i].x - STEPS[0].x) / (STEPS[LAST].x - STEPS[0].x);
  return lineStart + (lineEnd - lineStart) * invEaseInOutCubic(clamp(f));
};
const StageBeacon: React.FC<{i: number; T: number; at: number}> = ({i, T, at}) => {
  const {bw, tw, h, s} = BEACON;
  const lit = clamp((T - at) / 0.35);
  const flare = T >= at ? Math.exp(-(T - at) * 1.9) * clamp((T - at) / 0.1) : 0;
  const grow = easeOutCubic(clamp((T - at) / 4));
  const f = 0.88 + 0.12 * Math.sin(T * 11.3 + i * 2.1) * Math.sin(T * 6.7 + i);
  const top = -h;
  const Hs = 3000 * grow;
  let smoke = '';
  if (lit > 0.01 && Hs > 50) {
    const L: string[] = [];
    const R: string[] = [];
    for (let q = 0; q <= 12; q++) {
      const u = q / 12;
      const cx = -1500 * Math.pow(u, 1.7) + 160 * Math.sin(u * 6 + T * 0.7 + i) * u;
      const wv = 110 + 1100 * Math.pow(u, 1.15);
      const y = top - 60 - Hs * u;
      L.push(`${cx - wv / 2} ${y}`.replace(/(\.\d)\d+/g, '$1'));
      R.push(`${cx + wv / 2} ${y}`.replace(/(\.\d)\d+/g, '$1'));
    }
    smoke = `M ${L.join(' L ')} L ${R.reverse().join(' L ')} Z`;
  }
  return (
    <g transform={`translate(${STEPS[i].x} 560) scale(${s})`}>
      <ellipse cx={0} cy={6} rx={520} ry={34} fill="#0C0A26" opacity={0.8} />
      <path d={`M ${-bw / 2} 8 L ${-tw / 2} ${top} L ${tw / 2} ${top} L ${bw / 2} 8 Z`} fill="#130F38" />
      <path d={`M ${bw * 0.06} 8 L ${tw * 0.06} ${top} L ${tw / 2} ${top} L ${bw / 2} 8 Z`} fill="#3A3786" />
      <path d={`M ${-tw / 2 - 14} ${top} L ${tw / 2 + 14} ${top} L ${tw / 2 + 14} ${top - 46} L ${tw / 4} ${top - 46} L ${tw / 4} ${top - 80} L ${-tw / 4} ${top - 80} L ${-tw / 4} ${top - 46} L ${-tw / 2 - 14} ${top - 46} Z`} fill="#16123E" />
      {lit > 0.004 ? (
        <g opacity={lit.toFixed(3)}>
          {smoke ? <path d={smoke} fill="url(#stSmokeG)" opacity={0.55} filter="url(#stSmkBlur)" /> : null}
          {flare > 0.01 ? <circle cx={0} cy={top - 70} r={(2200 + 1800 * flare).toFixed(0)} fill="url(#stFireG)" opacity={(0.6 * flare).toFixed(3)} /> : null}
          <circle cx={0} cy={top - 70} r={1100} fill="url(#stFireG)" opacity={(0.34 * f).toFixed(3)} />
          <circle cx={0} cy={top - 70} r={330} fill="url(#stFireG)" opacity={(0.8 * f).toFixed(3)} />
          <path d={`M -70 ${top - 40} C -80 ${top - 120} -20 ${top - 170} 0 ${(top - 250 * f).toFixed(1)} C 18 ${top - 170} 82 ${top - 120} 70 ${top - 40} Z`} fill="#FFB25A" />
          <path d={`M -34 ${top - 44} C -38 ${top - 100} -8 ${top - 130} 0 ${(top - 175 * f).toFixed(1)} C 10 ${top - 130} 40 ${top - 100} 34 ${top - 44} Z`} fill="#FFF1C8" />
          <path d={`M ${-tw / 2} ${top} L ${tw / 2} ${top} L ${tw / 2 + 10} ${top + 120} L ${-tw / 2 - 10} ${top + 120} Z`} fill="#FFB466" opacity={(0.25 * f).toFixed(3)} />
        </g>
      ) : null}
    </g>
  );
};
const StageBeacons: React.FC<{T: number; lineStart: number; lineEnd: number}> = ({T, lineStart, lineEnd}) => (
  <g>
    <defs>
      <radialGradient id="stFireG">
        <stop offset={0} stopColor="#FFE9B0" stopOpacity={1} />
        <stop offset={0.25} stopColor="#FFB45C" stopOpacity={0.55} />
        <stop offset={0.6} stopColor="#FF8A3A" stopOpacity={0.14} />
        <stop offset={1} stopColor="#FF7A30" stopOpacity={0} />
      </radialGradient>
      <linearGradient id="stSmokeG" x1={0} y1={1} x2={0} y2={0}>
        <stop offset={0} stopColor="#E0A07A" stopOpacity={0.3} />
        <stop offset={0.3} stopColor="#9C8FC2" stopOpacity={0.12} />
        <stop offset={1} stopColor="#8A86C4" stopOpacity={0} />
      </linearGradient>
      <filter id="stSmkBlur" x="-50%" y="-20%" width="200%" height="140%">
        <feGaussianBlur stdDeviation={30} />
      </filter>
    </defs>
    {STEPS.map((_, i) => (
      <StageBeacon key={i} i={i} T={T} at={beaconIgniteT(i, lineStart, lineEnd)} />
    ))}
  </g>
);

export const IngestionStage: React.FC<{extra?: React.ReactNode}> = ({extra}) => {
  const {T} = useStory();
  const push = easeInOutCubic(clamp((T - 5.5) / 4.7));
  const scale = lerp(1.0, 1.035, push);
  const lineStart = curtainPassTime(STEPS[0].x) + 0.25;
  const lineEnd = curtainPassTime(STEPS[LAST].x) + 0.35;
  const lineOn = easeInOutCubic(clamp((T - lineStart) / (lineEnd - lineStart)));
  const title = (x: number, d = 0) => easeOutCubic(reveal(x, T, 0.1 + d, 0.7));
  const capOn = easeOutCubic(clamp((T - 7.0) / 0.6));
  const x0 = STEPS[0].x;
  const x1 = STEPS[LAST].x;
  return (
    <AbsoluteFill style={{background: 'radial-gradient(120% 90% at 50% 38%, #221B5A 0%, #14103A 48%, #0A0820 100%)', overflow: 'hidden'}}>
      <AbsoluteFill style={{transform: `scale(${scale.toFixed(4)})`, transformOrigin: '50% 58%'}}>
        <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0}}>
          <defs>
            <linearGradient id="flowG" x1={x0} y1={0} x2={x1} y2={0} gradientUnits="userSpaceOnUse">
              <stop offset={0} stopColor="#FFC46B" stopOpacity={0.2} />
              <stop offset={0.5} stopColor="#FFC46B" stopOpacity={0.85} />
              <stop offset={1} stopColor="#9FE7DC" stopOpacity={0.85} />
            </linearGradient>
            <radialGradient id="horizonG">
              <stop offset={0} stopColor="#7A5CD6" stopOpacity={0.45} />
              <stop offset={1} stopColor="#7A5CD6" stopOpacity={0} />
            </radialGradient>
            <radialGradient id="poolG">
              <stop offset={0} stopColor="#3A2C8E" stopOpacity={0.55} />
              <stop offset={1} stopColor="#3A2C8E" stopOpacity={0} />
            </radialGradient>
            <radialGradient id="floorGlow">
              <stop offset={0} stopColor="#FFB86B" stopOpacity={0.28} />
              <stop offset={1} stopColor="#FFB86B" stopOpacity={0} />
            </radialGradient>
          </defs>
          <Stars T={T} />
          <ellipse cx={960} cy={560} rx={1100} ry={120} fill="url(#horizonG)" />
          <Grid T={T} />
          <line x1={0} y1={560} x2={W} y2={560} stroke="#9C8CFF" strokeWidth={1.2} opacity={0.35} />
          {isDesert() ? <StageBeacons T={T} lineStart={lineStart} lineEnd={lineEnd} /> : null}
          <ellipse cx={960} cy={CARD.y} rx={980} ry={210} fill="url(#poolG)" />
          <Pages T={T} />
          {STEPS.map((s, i) => (
            <ellipse key={i} cx={s.x} cy={CARD.y + 150} rx={150} ry={32} fill="url(#floorGlow)" opacity={reveal(s.x, T)} />
          ))}
          {/* flow path */}
          <path d={`M ${x0} ${FLOW_Y} L ${lerp(x0, x1, lineOn).toFixed(1)} ${FLOW_Y}`} stroke="url(#flowG)" strokeWidth={3} strokeLinecap="round" fill="none" />
          <path d={`M ${x0} ${FLOW_Y} L ${lerp(x0, x1, lineOn).toFixed(1)} ${FLOW_Y}`} stroke="#FFC46B" strokeWidth={14} strokeLinecap="round" fill="none" opacity={0.12} />
          <Packets T={T} lineOn={lineOn} />
          {extra}
        </svg>
        {STEPS.map((_, i) => (
          <Card key={i} i={i} T={T} />
        ))}
        {/* chapter heading */}
        <div style={{position: 'absolute', left: 176, top: 190, fontFamily: '"Liberation Mono", monospace', fontSize: 22, letterSpacing: '0.42em', color: '#FFC46B', opacity: title(176), transform: `translateX(${((1 - title(176)) * -30).toFixed(1)}px)`}}>
          CHAPTER 01
        </div>
        <div style={{position: 'absolute', left: 172, top: 228, fontFamily: '"Noto Serif CJK SC", serif', fontWeight: 700, fontSize: 104, lineHeight: 1.1, color: '#FFF5E6', letterSpacing: '0.04em', opacity: title(260, 0.05), transform: `translateY(${((1 - title(260, 0.05)) * 26).toFixed(1)}px)`, textShadow: '0 0 40px rgba(255,190,110,0.25)'}}>
          入库流程
        </div>
        <div style={{position: 'absolute', left: 180, top: 360, fontFamily: '"Noto Sans CJK SC", sans-serif', fontWeight: 300, fontSize: 30, color: '#C9C4F2', letterSpacing: '0.1em', opacity: title(420, 0.12), transform: `translateY(${((1 - title(420, 0.12)) * 18).toFixed(1)}px)`}}>
          把知识，安放到可以被找到的地方
        </div>
        <div style={{position: 'absolute', left: 176, top: 436, width: lerp(0, 220, title(500, 0.2)), height: 2, background: 'linear-gradient(90deg, #FFC46B, rgba(255,196,107,0))'}} />
        {/* pipeline caption, revealed once the frame opens to 16:9 */}
        <div style={{position: 'absolute', left: 0, right: 0, top: 880, textAlign: 'center', fontFamily: '"Liberation Mono", monospace', fontSize: 19, letterSpacing: '0.3em', color: '#8F89CC', opacity: capOn * 0.9, transform: `translateY(${((1 - capOn) * 12).toFixed(1)}px)`}}>
          LOAD → PARSE → CHUNK → EXTRACT → MERGE → WIKI
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

