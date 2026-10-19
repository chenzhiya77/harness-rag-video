import React from 'react';
import {Layer, useStory} from '../lib/story';
import {clamp, easeOutBack, easeOutCubic, lerp, mixColor, smoothstep} from '../lib/math';
import {BEAT} from '../lib/timeline';

/**
 * Token-streaming title. Every glyph is keyed to the story clock so the text and the
 * characters can never drift apart:  "？" lands with the drop, "旅程" completes on the mount.
 */
type G = {ch: string; t: number; d: number; gold?: boolean; space?: boolean};
const L1: G[] = [
  {ch: '什', t: 0.45, d: 0.26},
  {ch: '么', t: 0.58, d: 0.26},
  {ch: '是', t: 0.71, d: 0.26},
  {ch: ' ', t: 0.82, d: 0.05, space: true},
  ...'Harness'.split('').map((ch, i) => ({ch, t: 0.9 + i * 0.06, d: 0.22, gold: true})),
  {ch: ' ', t: 1.33, d: 0.05, space: true},
  ...'RAG'.split('').map((ch, i) => ({ch, t: 1.42 + i * 0.08, d: 0.24, gold: true})),
  {ch: ' ', t: 1.7, d: 0.05, space: true},
  {ch: '？', t: BEAT.drop, d: 0.3},
];
const L2_TIMES = [3.02, 3.17, 3.32, 3.47, 3.62, 3.77, 3.95, 4.1, 4.27, 4.47, 4.66];
// the last glyph's reveal ends exactly on the mount beat
const L2: G[] = '这是一场关于知识的旅程'.split('').map((ch, i) => ({ch, t: L2_TIMES[i], d: i === 10 ? BEAT.mount - L2_TIMES[10] : 0.3}));
// "知识的旅程" warms to gold after the mount
const L2_WARM_FROM = 6;

const IVORY = '#FFF5E6';
const GOLD = '#FFC870';
const HOT = '#FFFFFF';

const Glyph: React.FC<{g: G; T: number; idx: number; glint: number; warm: number; size: number; bead: React.ReactNode}> = ({g, T, idx, glint, warm, size, bead}) => {
  const u = clamp((T - g.t) / g.d);
  const vis = T >= g.t;
  const e = easeOutCubic(u);
  const heat = vis ? Math.exp(-3.2 * Math.max(0, T - g.t)) : 0;
  const isQ = g.ch === '？';
  const pop = isQ ? easeOutBack(u, 2.6) : e;
  const base = g.gold ? GOLD : mixColor(IVORY, GOLD, warm);
  const gl = Math.exp(-Math.pow((idx - glint) / 0.9, 2));
  const color = mixColor(mixColor(base, HOT, Math.min(1, heat * 0.9)), '#FFFBEF', gl * 0.85);
  const blur = (1 - e) * 9;
  const glow = 0.18 + heat * 0.65 + gl * 0.5 + (g.gold ? 0.18 : 0) + warm * 0.25;
  const style: React.CSSProperties = {
    display: 'inline-block',
    position: 'relative',
    width: g.space ? size * 0.3 : undefined,
    color,
    opacity: vis ? clamp(u * 1.6) : 0,
    transform: isQ
      ? `translateY(${((1 - pop) * 0.2 * size).toFixed(2)}px) scale(${lerp(0.3, 1, pop).toFixed(3)}) rotate(${lerp(-16, 0, e).toFixed(2)}deg)`
      : `translateY(${((1 - e) * 0.22 * size).toFixed(2)}px) scale(${lerp(0.9, 1, e).toFixed(3)})`,
    transformOrigin: '50% 70%',
    filter: blur > 0.05 ? `blur(${blur.toFixed(2)}px)` : undefined,
    textShadow: `0 0 ${(size * 0.32).toFixed(1)}px rgba(255,196,110,${clamp(glow * 0.6).toFixed(3)}), 0 0 ${(size * 0.08).toFixed(1)}px rgba(255,236,200,${clamp(glow * 0.5).toFixed(3)}), 0 ${(size * 0.04).toFixed(1)}px ${(size * 0.18).toFixed(1)}px rgba(24,10,40,0.42)`,
  };
  return (
    <span style={style}>
      {g.space ? '\u00A0' : g.ch}
      {isQ && vis ? <QRing T={T - g.t} size={size} /> : null}
      {bead}
    </span>
  );
};

const QRing: React.FC<{T: number; size: number}> = ({T, size}) => {
  if (T > 0.6) return null;
  const k = easeOutCubic(T / 0.6);
  const d = size * lerp(0.4, 2.6, k);
  return (
    <span
      style={{
        position: 'absolute',
        left: '50%',
        top: '52%',
        width: d,
        height: d,
        marginLeft: -d / 2,
        marginTop: -d / 2,
        borderRadius: '50%',
        border: `${lerp(4, 0.5, k).toFixed(2)}px solid rgba(255,214,140,${(0.85 * (1 - k)).toFixed(3)})`,
        boxShadow: `0 0 24px rgba(255,190,100,${(0.5 * (1 - k)).toFixed(3)})`,
      }}
    />
  );
};

/** the streaming cursor: a light bead that rides the newest glyph and "thinks" in pauses */
const Bead: React.FC<{left: string; T: number; size: number; thinking: number; o: number}> = ({left, T, size, thinking, o}) => {
  const pulse = 1 + thinking * 0.35 * Math.sin(2 * Math.PI * 2.4 * T);
  const s = size * 0.16 * pulse;
  return (
    <span
      style={{
        position: 'absolute',
        left,
        top: '58%',
        width: s,
        height: s,
        marginLeft: size * 0.06,
        marginTop: -s / 2,
        borderRadius: '50%',
        background: 'radial-gradient(circle, #FFFFFF 0%, #FFE2A8 45%, rgba(255,190,100,0) 72%)',
        boxShadow: `0 0 ${(size * 0.5).toFixed(1)}px ${(size * 0.12).toFixed(1)}px rgba(255,190,110,${(0.55 * o).toFixed(3)})`,
        opacity: o,
      }}
    />
  );
};

const beadFor = (line: G[], T: number) => {
  let k = -1;
  for (let i = 0; i < line.length; i++) if (T >= line[i].t) k = i;
  return k;
};

const Line: React.FC<{glyphs: G[]; T: number; size: number; x: number; top: number; weight: number; spacing: number; glint: number; warmAt?: (i: number) => number; bead: {on: boolean; thinking: number; o: number}}> = ({
  glyphs,
  T,
  size,
  x,
  top,
  weight,
  spacing,
  glint,
  warmAt,
  bead,
}) => {
  const k = beadFor(glyphs, T);
  return (
    <div style={{position: 'absolute', left: x, top, whiteSpace: 'nowrap', fontFamily: '"Noto Serif CJK SC", serif', fontWeight: weight, fontSize: size, lineHeight: 1, letterSpacing: `${spacing}em`}}>
      {glyphs.map((g, i) => {
        const u = clamp((T - g.t) / g.d);
        const b = bead.on && i === k ? <Bead left={`${(easeOutCubic(u) * 100).toFixed(2)}%`} T={T} size={size} thinking={bead.thinking} o={bead.o} /> : null;
        return <Glyph key={i} g={g} T={T} idx={i} glint={glint} warm={warmAt ? warmAt(i) : 0} size={size} bead={b} />;
      })}
    </div>
  );
};

export const StreamingTitle: React.FC = () => {
  const {T} = useStory();
  // glint sweeps across "Harness RAG" after it has streamed in, and across line 2 after the mount
  const glint1 = lerp(3, 16, smoothstep(1.85, 2.3, T)) + (T < 1.85 ? -10 : 0);
  const glint2 = lerp(-2, 13, smoothstep(BEAT.mount + 0.02, BEAT.mount + 0.6, T)) + (T < BEAT.mount ? -10 : 0);
  const onL1 = T < L2[0].t;
  const thinking1 = smoothstep(1.86, 1.95, T) * (1 - smoothstep(BEAT.drop - 0.05, BEAT.drop, T));
  const done = smoothstep(BEAT.mount + 0.25, BEAT.mount + 0.6, T);
  const warmAt = (i: number) => (i >= L2_WARM_FROM ? smoothstep(BEAT.mount - 0.05 + (i - 6) * 0.04, BEAT.mount + 0.3 + (i - 6) * 0.04, T) : 0);
  return (
    <Layer z={2.6} id="title" svg={false}>
      <Line glyphs={L1} T={T} size={72} x={862} top={318 - 72 * 0.88} weight={700} spacing={0.02} glint={glint1} bead={{on: onL1, thinking: thinking1, o: smoothstep(0.3, 0.45, T)}} />
      <Line glyphs={L2} T={T} size={44} x={866} top={386 - 44 * 0.88} weight={600} spacing={0.12} glint={glint2} warmAt={warmAt} bead={{on: !onL1, thinking: 0, o: 1 - done}} />
    </Layer>
  );
};
