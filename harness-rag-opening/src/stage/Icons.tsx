import React from 'react';

/** line icons for the ingestion pipeline (64x64 artboards) */
const S = {stroke: '#FFF3DF', strokeWidth: 2.6, fill: 'none', strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const};
const GOLD = '#FFC46B';
const CYAN = '#9FE7DC';
export type IconProps = {t: number; pulse?: number};

export const IconDocs: React.FC<IconProps> = ({t}) => (
  <g>
    <path d="M 18 14 L 38 14 L 48 24 L 48 52 L 18 52 Z" {...S} opacity={0.45} transform={`translate(${(-6 - 2 * t).toFixed(2)} ${(4 + 2 * t).toFixed(2)})`} />
    <path d="M 18 10 L 38 10 L 48 20 L 48 52 L 18 52 Z" {...S} />
    <path d="M 38 10 L 38 20 L 48 20" {...S} />
    <path d="M 24 30 L 42 30 M 24 37 L 42 37 M 24 44 L 35 44" {...S} stroke={GOLD} />
  </g>
);

export const IconParse: React.FC<IconProps> = ({t}) => {
  const y = 18 + 28 * (0.5 + 0.5 * Math.sin(t * 3.2));
  return (
    <g>
      <path d="M 16 10 L 48 10 L 48 54 L 16 54 Z" {...S} />
      <path d="M 22 20 L 30 20 M 22 28 L 42 28 M 22 36 L 38 36 M 22 44 L 42 44" {...S} opacity={0.75} />
      <path d={`M 10 ${y.toFixed(1)} L 54 ${y.toFixed(1)}`} stroke={GOLD} strokeWidth={2.6} strokeLinecap="round" />
      <path d="M 10 6 L 6 6 L 6 14 M 54 6 L 58 6 L 58 14 M 10 58 L 6 58 L 6 50 M 54 58 L 58 58 L 58 50" {...S} stroke={GOLD} />
    </g>
  );
};

export const IconChunk: React.FC<IconProps> = ({t}) => {
  const g = 2 + 2.5 * (0.5 + 0.5 * Math.sin(t * 2.6));
  return (
    <g>
      <rect x={14} y={10} width={36} height={12} rx={3} {...S} transform={`translate(0 ${-g})`} />
      <rect x={14} y={26} width={36} height={12} rx={3} {...S} stroke={GOLD} />
      <rect x={14} y={42} width={36} height={12} rx={3} {...S} transform={`translate(0 ${g})`} />
      <path d="M 6 24 L 10 24 M 54 24 L 58 24 M 6 40 L 10 40 M 54 40 L 58 40" {...S} strokeDasharray="2 3" opacity={0.7} />
    </g>
  );
};

/** 抽取: an entity lights up in the text and lifts off as a star, still tied to its line */
export const IconExtract: React.FC<IconProps> = ({t}) => {
  const y = 14 + 2.2 * Math.sin(t * 2.4);
  const x = 49 + 1.2 * Math.cos(t * 1.9);
  return (
    <g>
      <path d="M 10 18 L 38 18 L 38 56 L 10 56 Z" {...S} />
      <path d="M 16 27 L 32 27 M 16 43 L 32 43 M 16 50 L 27 50" {...S} opacity={0.7} />
      <path d="M 16 35 L 27 35" stroke={CYAN} strokeWidth={4.4} strokeLinecap="round" />
      <path d={`M 27 35 Q ${(x - 10).toFixed(1)} ${(y + 16).toFixed(1)} ${x.toFixed(1)} ${(y + 4.5).toFixed(1)}`} stroke={CYAN} strokeWidth={1.5} strokeDasharray="2 2.6" fill="none" opacity={0.85} />
      <circle cx={x} cy={y} r={8.5} fill={CYAN} opacity={0.18} />
      <path d={`M ${x} ${y - 5} L ${x + 1.6} ${y - 1.6} L ${x + 5} ${y} L ${x + 1.6} ${y + 1.6} L ${x} ${y + 5} L ${x - 1.6} ${y + 1.6} L ${x - 5} ${y} L ${x - 1.6} ${y - 1.6} Z`} fill={CYAN} />
    </g>
  );
};

/** 归一: three differently-named stars drift together and fold into one gold star */
export const IconMerge: React.FC<IconProps> = ({t}) => {
  const m = 0.5 + 0.5 * Math.sin(t * 1.7);
  const r = 19 - 10 * m;
  return (
    <g>
      <circle cx={32} cy={32} r={24} {...S} strokeDasharray="3 4.5" opacity={0.4} />
      {[-90, 30, 150].map((a, i) => {
        const ar = (a * Math.PI) / 180;
        const x = 32 + r * Math.cos(ar);
        const y = 32 + r * Math.sin(ar);
        return (
          <g key={i}>
            <path d={`M ${x.toFixed(1)} ${y.toFixed(1)} L ${(32 + (r - 6) * Math.cos(ar)).toFixed(1)} ${(32 + (r - 6) * Math.sin(ar)).toFixed(1)}`} stroke={CYAN} strokeWidth={1.4} opacity={0.6 * (1 - m)} />
            <circle cx={x} cy={y} r={3.6} fill={CYAN} opacity={1 - 0.6 * m} />
          </g>
        );
      })}
      <circle cx={32} cy={32} r={6 + 5 * m} fill={GOLD} opacity={0.2} />
      <circle cx={32} cy={32} r={3 + 2.6 * m} fill={GOLD} />
    </g>
  );
};

/** Wiki: an entity page — gold title star, summary lines, footnote markers */
export const IconWiki: React.FC<IconProps> = ({t, pulse = 0}) => (
  <g>
    <path d="M 14 9 L 50 9 L 50 55 L 14 55 Z" {...S} />
    <circle cx={21.5} cy={19} r={3.6} fill={GOLD} />
    <circle cx={21.5} cy={19} r={6.5 + 0.8 * Math.sin(t * 3)} fill={GOLD} opacity={0.18} />
    <path d="M 28 19 L 43 19" stroke={GOLD} strokeWidth={3.2} strokeLinecap="round" />
    <path d="M 20 30 L 44 30 M 20 37 L 40 37 M 20 44 L 34 44" {...S} opacity={0.75} />
    <rect x={41.5} y={34.5} width={5} height={5} rx={1.4} fill={GOLD} opacity={0.9} />
    <rect x={36.5} y={41.5} width={5} height={5} rx={1.4} fill={GOLD} opacity={0.9} />
    <circle cx={44} cy={48} r={8 + 3 * pulse} fill={GOLD} opacity={0.08 + 0.4 * pulse} />
  </g>
);
