import React, {useMemo} from 'react';
import {clamp, fbm1, rng} from '../lib/math';
import {layerXform, useStory} from '../lib/story';
import {W} from '../lib/timeline';
import {CAMP, fireFlicker} from './extras';
import {MID, ridgeY} from './Dunes';

/**
 * 篝火营地 — the caravan's night stop, tucked behind the nearer dune: a nomad tent glowing from
 * within, a couched camel, a figure by the fire, sparks and a thread of smoke leaning downwind.
 * Lives in the mid-far dune layer (z = 3.6); <CampRim> adds the firelight on the nearer crest.
 */
const SIL = '#0D1331';
const FIRE_RIM = '#FFB066';

const Flame: React.FC<{T: number; f: number}> = ({T, f}) => {
  const tongues = [
    {dx: -3.2, h: 11, w: 3.4, sp: 9.1, c: '#FF7A32'},
    {dx: 2.8, h: 12.5, w: 3.6, sp: 11.3, c: '#FF8A3A'},
    {dx: 0, h: 16, w: 4.4, sp: 13.7, c: '#FFB24E'},
    {dx: -0.6, h: 10, w: 2.6, sp: 17.9, c: '#FFE6A8'},
  ];
  return (
    <g>
      {tongues.map((t, i) => {
        const h = t.h * (0.72 + 0.4 * (0.5 + 0.5 * Math.sin(T * t.sp + i * 2.1)) * f);
        const lean = -2.2 - 1.6 * Math.sin(T * (t.sp * 0.6) + i);
        return <path key={i} d={`M ${t.dx - t.w} 0 C ${t.dx - t.w} ${(-h * 0.45).toFixed(1)} ${(t.dx + lean * 0.4).toFixed(1)} ${(-h * 0.7).toFixed(1)} ${(t.dx + lean).toFixed(1)} ${(-h).toFixed(1)} C ${(t.dx + lean * 0.3 + t.w * 0.4).toFixed(1)} ${(-h * 0.62).toFixed(1)} ${t.dx + t.w} ${(-h * 0.38).toFixed(1)} ${t.dx + t.w} 0 Z`} fill={t.c} opacity={i === 3 ? 0.95 : 0.9} />;
      })}
    </g>
  );
};

export const Camp: React.FC = () => {
  const {T} = useStory();
  const f = fireFlicker(T);
  const sparks = useMemo(() => {
    const r = rng(812);
    return Array.from({length: 14}, () => ({p: r(), sp: 0.55 + r() * 0.6, dx: (r() - 0.5) * 6, wob: 2 + r() * 5, h: 34 + r() * 40}));
  }, []);
  const {x, y, fireX: fx, fireY: fy} = CAMP;
  // smoke thread: rises, then bends downwind (to the left), thinning out into soft puffs
  const smokePts: {x: number; y: number; u: number}[] = [];
  for (let i = 0; i <= 12; i++) {
    const u = i / 12;
    smokePts.push({x: fx - 1 - 70 * u * u - 6 * Math.sin(T * 0.9 + u * 5) * u, y: fy - 14 - 92 * u + 10 * u * u, u});
  }
  const smoke = smokePts.map((p, i) => `${i ? 'L' : 'M'} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' ');
  return (
    <g>
      <defs>
        <radialGradient id="campGlow">
          <stop offset={0} stopColor="#FFC774" stopOpacity={0.62} />
          <stop offset={0.35} stopColor="#FF9A48" stopOpacity={0.24} />
          <stop offset={1} stopColor="#FF7A30" stopOpacity={0} />
        </radialGradient>
        <radialGradient id="campCore">
          <stop offset={0} stopColor="#FFF3C8" stopOpacity={0.95} />
          <stop offset={0.4} stopColor="#FFB45A" stopOpacity={0.5} />
          <stop offset={1} stopColor="#FF8A3A" stopOpacity={0} />
        </radialGradient>
        <linearGradient id="tentLit" x1="1" y1="0" x2="0" y2="0">
          <stop offset={0} stopColor="#C77C46" stopOpacity={0.95} />
          <stop offset={0.55} stopColor="#7A4A45" stopOpacity={0.95} />
          <stop offset={1} stopColor="#2A2340" stopOpacity={1} />
        </linearGradient>
        <linearGradient id="smokeG" x1="0" y1="1" x2="0" y2="0">
          <stop offset={0} stopColor="#A9B5DA" stopOpacity={0.3} />
          <stop offset={1} stopColor="#A9B5DA" stopOpacity={0} />
        </linearGradient>
      </defs>
      {/* firelight washing the dune flank */}
      <ellipse cx={fx} cy={fy - 4} rx={150} ry={64} fill="url(#campGlow)" opacity={(0.75 * f).toFixed(3)} />
      {/* smoke */}
      <path d={smoke} stroke="url(#smokeG)" strokeWidth={3} fill="none" strokeLinecap="round" opacity={0.45} />
      {smokePts.slice(1).map((p, i) => (
        <circle key={i} cx={(p.x + 3 * Math.sin(T * 1.3 + i)).toFixed(1)} cy={p.y.toFixed(1)} r={(2.5 + 9 * p.u).toFixed(1)} fill="#AEB9DC" opacity={(0.13 * (1 - p.u) * (1 - p.u) + 0.02).toFixed(3)} />
      ))}
      {/* couched camel, left of the tent */}
      <g transform={`translate(${x - 44} ${y})`}>
        <path d="M -22 0 C -24 -9 -16 -15 -8 -15 C -4 -21 4 -21 7 -15 C 12 -15 17 -11 18 -5 L 20 0 Z" fill={SIL} />
        <path d="M 16 -6 Q 24 -12 26 -21 L 31 -21 Q 33 -18 29 -17 Q 26 -9 21 -2 Z" fill={SIL} />
        <path d="M -8 -15 C -4 -21 4 -21 7 -15 C 12 -15 17 -11 18 -5" stroke={FIRE_RIM} strokeWidth={1.1} fill="none" opacity={(0.55 * f).toFixed(3)} />
        <path d="M 26 -21 L 31 -21 Q 33 -18 29 -17" stroke={FIRE_RIM} strokeWidth={0.9} fill="none" opacity={(0.5 * f).toFixed(3)} />
      </g>
      {/* nomad tent: dark wool roof, the front lit by the fire, a warm doorway */}
      <g transform={`translate(${x} ${y})`}>
        <path d="M -30 0 L -24 -17 Q -12 -27 -2 -29 L 4 -29 Q 15 -25 24 -16 L 30 0 Z" fill="#141A3A" />
        <path d="M 4 -29 Q 15 -25 24 -16 L 30 0 L 8 0 Z" fill="url(#tentLit)" opacity={(0.7 + 0.3 * f).toFixed(3)} />
        <path d="M 9 0 L 13 -15 L 18 0 Z" fill="#FFC778" opacity={(0.75 * f).toFixed(3)} />
        <path d="M 9 0 L 13 -15 L 18 0" stroke="#3A2A34" strokeWidth={1} fill="none" />
        <path d="M -24 -17 Q -12 -27 -2 -29 L 4 -29 Q 15 -25 24 -16" stroke="#9FB2E8" strokeWidth={1.1} fill="none" opacity={0.45} />
        <path d="M -2 -29 L -2 -33 M 4 -29 L 4 -32" stroke={SIL} strokeWidth={1.4} />
        <path d="M -30 0 L -38 3 M 30 0 L 37 3" stroke="#2A3260" strokeWidth={0.8} opacity={0.8} />
      </g>
      {/* the fire + a figure warming its hands */}
      <circle cx={fx} cy={fy - 6} r={34} fill="url(#campCore)" opacity={(0.55 * f).toFixed(3)} />
      <g transform={`translate(${fx + 13} ${fy}) rotate(${(Math.sin(T * 1.7) * 2).toFixed(2)} 0 0)`}>
        <path d="M -5 0 C -6 -6 -4 -10 -1 -11 C 2 -10 4 -6 4 0 Z" fill={SIL} />
        <circle cx={-0.6} cy={-13.2} r={2.6} fill={SIL} />
        <path d="M -3.4 -14.6 Q -0.6 -17.6 2.2 -14.6" stroke={SIL} strokeWidth={1.6} fill="none" />
        <path d="M -5 -1 C -6 -6 -4 -10 -1 -11 M -3 -13.6 A 2.6 2.6 0 0 0 -2.4 -11" stroke={FIRE_RIM} strokeWidth={1} fill="none" opacity={(0.7 * f).toFixed(3)} />
        <path d="M -3 -7 L -8 -5.5" stroke={SIL} strokeWidth={1.6} strokeLinecap="round" />
      </g>
      <g transform={`translate(${fx} ${fy})`}>
        <path d="M -6 0.5 L 6 -1.5 M -5 -1.6 L 6 1" stroke="#2A1A1C" strokeWidth={2} strokeLinecap="round" />
        <Flame T={T} f={f} />
      </g>
      {/* sparks drifting downwind */}
      {sparks.map((s, i) => {
        const ph = (T * s.sp + s.p) % 1;
        const sx = fx + s.dx - 26 * ph * ph + Math.sin(T * 3 + i) * s.wob * ph;
        const sy = fy - 8 - s.h * ph;
        const o = Math.sin(Math.PI * ph) * (1 - ph * 0.5);
        return <circle key={i} cx={sx.toFixed(1)} cy={sy.toFixed(1)} r={(1.1 - 0.5 * ph).toFixed(2)} fill="#FFC86E" opacity={clamp(o * 0.9).toFixed(3)} />;
      })}
    </g>
  );
};

/** firelight catching the brink of the nearer dune (drawn in the mid dune layer, z = 1.9) */
export const CampRim: React.FC = () => {
  const {T, cam} = useStory();
  const a = layerXform(cam, 3.6);
  const b = layerXform(cam, 1.9);
  const sx = W / 2 + (CAMP.fireX - W / 2) * a.k + a.tx;
  const u = W / 2 + (sx - b.tx - W / 2) / b.k;
  const f = fireFlicker(T);
  let d = '';
  for (let x = u - 120; x <= u + 120; x += 6) d += `${d ? 'L' : 'M'} ${x.toFixed(1)} ${ridgeY(MID, x).toFixed(1)} `;
  const yc = ridgeY(MID, u);
  return (
    <g>
      <defs>
        <linearGradient id="campRimG" x1={u - 120} y1="0" x2={u + 120} y2="0" gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor={FIRE_RIM} stopOpacity={0} />
          <stop offset={0.5} stopColor="#FFC27A" stopOpacity={1} />
          <stop offset={1} stopColor={FIRE_RIM} stopOpacity={0} />
        </linearGradient>
        <radialGradient id="campRimWash">
          <stop offset={0} stopColor="#FFB060" stopOpacity={0.3} />
          <stop offset={1} stopColor="#FFB060" stopOpacity={0} />
        </radialGradient>
      </defs>
      <ellipse cx={u} cy={yc + 4} rx={110} ry={14} fill="url(#campRimWash)" opacity={(0.8 * f).toFixed(3)} />
      <path d={d} stroke="url(#campRimG)" strokeWidth={1.8} fill="none" opacity={(0.6 * f * clamp(1 - Math.abs(fbm1(T * 0.2, 9)) * 0.3)).toFixed(3)} />
    </g>
  );
};
