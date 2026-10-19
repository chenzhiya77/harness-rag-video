import React, {useMemo} from 'react';
import {Layer, useStory} from '../lib/story';
import {fbm1, ring, rng} from '../lib/math';
import {BEAT} from '../lib/timeline';

export const TOWER = {x: 700, base: 811};
const BOOKS = [
  {h: 70, w: 198, dx: -4, a: 0, c: '#7A2E3A', band: '#E2B062'},
  {h: 58, w: 178, dx: 9, a: -1.3, c: '#1F5E63', band: '#E6BE74'},
  {h: 66, w: 188, dx: -7, a: 1.0, c: '#A8722C', band: '#F3D08C'},
  {h: 52, w: 166, dx: 11, a: -0.7, c: '#273B6A', band: '#DDB46C'},
  {h: 62, w: 180, dx: -9, a: 1.4, c: '#5B2E5E', band: '#E8B870'},
  {h: 56, w: 156, dx: 6, a: -1.0, c: '#2E5A3E', band: '#E6C07A'},
  {h: 52, w: 142, dx: 1, a: 0.4, c: '#8E3F2A', band: '#F0C27C'},
];

const Book: React.FC<{b: (typeof BOOKS)[number]; cx: number; cy: number; a: number}> = ({b, cx, cy, a}) => {
  const {w, h} = b;
  const side = 15;
  return (
    <g transform={`translate(${cx} ${cy}) rotate(${a})`}>
      {/* page block on the sun side */}
      <path d={`M ${w / 2 - 2} ${-h / 2 + 5} L ${w / 2 + side} ${-h / 2 + 10} L ${w / 2 + side} ${h / 2 - 3} L ${w / 2 - 2} ${h / 2 - 5} Z`} fill="#EBD9BF" />
      {[0.25, 0.45, 0.65, 0.85].map((f) => (
        <line key={f} x1={w / 2} y1={-h / 2 + 6 + (h - 12) * f} x2={w / 2 + side} y2={-h / 2 + 10 + (h - 14) * f} stroke="#C9B08E" strokeWidth={0.8} />
      ))}
      <path d={`M ${w / 2 + side} ${-h / 2 + 10} L ${w / 2 + side} ${h / 2 - 3}`} stroke="#FFE3BC" strokeWidth={2} opacity={0.9} />
      {/* spine */}
      <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={6} fill={b.c} />
      <rect x={-w / 2} y={h / 2 - 9} width={w} height={9} rx={4} fill="#000" opacity={0.22} />
      <rect x={-w / 2 + 4} y={-h / 2 + 2} width={w - 8} height={3} rx={1.5} fill="#fff" opacity={0.16} />
      <rect x={-w / 2 + 16} y={-h / 2} width={4} height={h} fill={b.band} opacity={0.85} />
      <rect x={-w / 2 + 24} y={-h / 2} width={2} height={h} fill={b.band} opacity={0.6} />
      <rect x={w / 2 - 22} y={-h / 2} width={4} height={h} fill={b.band} opacity={0.85} />
      <rect x={w / 2 - 28} y={-h / 2} width={2} height={h} fill={b.band} opacity={0.6} />
      <rect x={-w * 0.16} y={-h * 0.2} width={w * 0.32} height={h * 0.4} rx={3} fill="#000" opacity={0.18} />
      <rect x={-w * 0.16} y={-h * 0.2} width={w * 0.32} height={h * 0.4} rx={3} fill="none" stroke={b.band} strokeWidth={1.2} opacity={0.65} />
      {/* warm rim on the sun side + cool shade on the far side */}
      <rect x={w / 2 - 5} y={-h / 2 + 3} width={4} height={h - 8} rx={2} fill="#FFCDA0" opacity={0.55} />
      <rect x={-w / 2} y={-h / 2} width={w * 0.35} height={h} rx={6} fill="#1B1236" opacity={0.25} />
    </g>
  );
};

export const BookTower: React.FC = () => {
  const {T} = useStory();
  let y = TOWER.base;
  const kick = T - (BEAT.drop + 0.04);
  return (
    <g>
      {/* contact shadow */}
      <ellipse cx={TOWER.x + 10} cy={TOWER.base + 2} rx={130} ry={10} fill="#140C24" opacity={0.55} />
      {BOOKS.map((b, i) => {
        const cy = y - b.h / 2;
        y -= b.h;
        let a = b.a;
        if (i === BOOKS.length - 1) a += ring(kick, 2.4, 4.2) * -4.5;
        if (i === BOOKS.length - 2) a += ring(kick - 0.03, 2.4, 5) * -1.6;
        return <Book key={i} b={b} cx={TOWER.x + b.dx} cy={cy} a={a} />;
      })}
      {/* ribbon bookmark */}
      <path
        d={`M ${TOWER.x + 70} ${TOWER.base - 190} q ${6 + Math.sin(T * 1.7) * 4} 30 ${2 + Math.sin(T * 1.7 + 1) * 6} 62`}
        stroke="#C9354A"
        strokeWidth={6}
        fill="none"
        strokeLinecap="round"
      />
    </g>
  );
};

/** road, verges and the book tower (action plane, z = 1) */
export const Ground: React.FC = () => {
  const data = useMemo(() => {
    const r = rng(303);
    const tufts: {x: number; y: number; h: number; s: number; far: boolean}[] = [];
    for (let x = -500; x < 4500; x += 10 + r() * 26) tufts.push({x, y: 776 + fbm1(x / 90, 5) * 5, h: 8 + r() * 14, s: r(), far: true});
    for (let x = -500; x < 4500; x += 12 + r() * 30) tufts.push({x, y: 884 + fbm1(x / 70, 6) * 4, h: 10 + r() * 20, s: r(), far: false});
    const pebbles = Array.from({length: 140}, () => ({x: -500 + r() * 5000, y: 818 + r() * 62, rx: 1.5 + r() * 4.5, o: 0.4 + r() * 0.5}));
    const flowers = Array.from({length: 70}, () => ({x: -500 + r() * 5000, y: 778 + r() * 30, c: r() > 0.6 ? '#FFC27A' : r() > 0.5 ? '#F3A7C0' : '#9FE3D8', r: 1.4 + r() * 1.6}));
    return {tufts, pebbles, flowers};
  }, []);
  return (
    <Layer z={1} id="ground" mblur bounds={[-600, 4600, 330, 1500]}>
      <defs>
        <linearGradient id="vergeG" x1="0" y1="770" x2="0" y2="818" gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor="#463463" />
          <stop offset={1} stopColor="#33264C" />
        </linearGradient>
        <linearGradient id="roadG" x1="0" y1="814" x2="0" y2="886" gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor="#7A5266" />
          <stop offset={0.5} stopColor="#674559" />
          <stop offset={1} stopColor="#4F344A" />
        </linearGradient>
        <linearGradient id="bankG" x1="0" y1="880" x2="0" y2="1100" gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor="#2B2042" />
          <stop offset={1} stopColor="#140E24" />
        </linearGradient>
      </defs>
      <rect x={-600} y={772} width={5200} height={60} fill="url(#vergeG)" />
      <rect x={-600} y={814} width={5200} height={74} fill="url(#roadG)" />
      {/* ruts */}
      <path d={`M -600 834 ${Array.from({length: 60}, (_, i) => `L ${-600 + i * 90} ${834 + fbm1(i * 0.7, 9) * 3}`).join(' ')}`} stroke="#3E2A3E" strokeWidth={3} fill="none" opacity={0.35} />
      <path d={`M -600 866 ${Array.from({length: 60}, (_, i) => `L ${-600 + i * 90} ${866 + fbm1(i * 0.6, 10) * 3}`).join(' ')}`} stroke="#3E2A3E" strokeWidth={4} fill="none" opacity={0.35} />
      <path d={`M -600 846 ${Array.from({length: 60}, (_, i) => `L ${-600 + i * 90} ${846 + fbm1(i * 0.5, 11) * 3}`).join(' ')}`} stroke="#B07E72" strokeWidth={2} fill="none" opacity={0.18} />
      {data.pebbles.map((p, i) => (
        <g key={i} opacity={p.o}>
          <ellipse cx={p.x} cy={p.y} rx={p.rx} ry={p.rx * 0.55} fill="#3F2B40" />
          <ellipse cx={p.x + p.rx * 0.25} cy={p.y - p.rx * 0.18} rx={p.rx * 0.55} ry={p.rx * 0.25} fill="#C99788" opacity={0.6} />
        </g>
      ))}
      <rect x={-600} y={882} width={5200} height={620} fill="url(#bankG)" />
      {data.flowers.map((f, i) => (
        <circle key={i} cx={f.x} cy={f.y} r={f.r} fill={f.c} opacity={0.85} />
      ))}
      {data.tufts.map((t, i) => (
        <g key={i}>
          <path
            d={`M ${t.x - 5} ${t.y + 4} Q ${t.x - 3} ${t.y - t.h * 0.5} ${t.x - 6 - t.s * 4} ${t.y - t.h} Q ${t.x} ${t.y - t.h * 0.4} ${t.x + 1} ${t.y + 4} M ${t.x} ${t.y + 4} Q ${t.x + 2} ${t.y - t.h * 0.6} ${t.x + 5 + t.s * 3} ${t.y - t.h * 0.9} Q ${t.x + 4} ${t.y - t.h * 0.3} ${t.x + 6} ${t.y + 4}`}
            fill={t.far ? '#3A2B55' : '#21182F'}
          />
          <path d={`M ${t.x - 3} ${t.y - t.h * 0.5} Q ${t.x - 4} ${t.y - t.h * 0.8} ${t.x - 6 - t.s * 4} ${t.y - t.h}`} stroke="#F2A27C" strokeWidth={1} fill="none" opacity={t.far ? 0.5 : 0.35} />
        </g>
      ))}
      <BookTower />
    </Layer>
  );
};
