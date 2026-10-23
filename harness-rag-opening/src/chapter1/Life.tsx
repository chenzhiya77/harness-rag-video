/**
 * Chapter 1 · 生命 — what makes the night desert feel alive (every piece is a pure function of t):
 *   风: gusts at the step changes → crest streamers, ground drift, camelthorn sway
 *   驼队: a far caravan walking west (→, into the wind) on the dune line, at real walking pace
 *   脚印: the horse + duck tracks from the opening, leading into the depth (S1)
 *   光里的沙: warm motes rising in the processing light
 *   语料: the rest of the corpus half-buried in the sand (S2), dust when pages break up
 *   影子: entity shadows on the sand that slide together as entities merge, the ripple when the hero forms
 * Screen space, drawn by the land (Land.tsx) with its ground projection (ground.ts).
 */
import React from 'react';
import {clamp, deg, easeOutCubic, fbm1, frac, lerp, mixColor, rng, smoothstep} from '../lib/math';
import {DuneSpec, ridgeY} from '../desert/Dunes';
import {DOCS, docById, HERO_E} from './data';
import {f1, seg} from './kit';
import {B, cam, docBurst, docXf, entityOf, focusDim, GDOCS, tokState} from './model';
import {TOKENS} from './data';
import {footAt, g2s, groundCol, GROUND_Y, kD, kP, LAND_L, sxOf, syOf, View, viewOf} from './ground';
import {BurstFX, DocFace} from './Docs';

const W = 1920;
const H = 1080;

// ---------------------------------------------------------------- wind (from the right → blows to the left)
/** [start, end, strength]: the wind picks up at each step change, strongest in the 切片 pull-out */
export const GUSTS: [number, number, number][] = [
  [12.5, 14.8, 0.55], // 解析 → 切片
  [15.0, 19.0, 1.0], // the pull-out over the corpus
  [20.5, 22.2, 0.45], // → 抽取
  [30.5, 32.0, 0.28], // → 归一
  [42.5, 44.0, 0.28], // → Wiki
  [57.9, 61.5, 0.7], // 收尾
];
export const gust = (t: number) => {
  let g = 0;
  for (const [a, b, amp] of GUSTS) {
    if (t <= a || t >= b) continue;
    const att = smoothstep(a, a + 0.45, t);
    const rel = 1 - smoothstep(a + 0.45 + (b - a - 0.45) * 0.3, b, t);
    g = Math.max(g, amp * att * rel);
  }
  return g * (0.82 + 0.18 * Math.sin(t * 7.3) * Math.sin(t * 3.1 + 1));
};
/** lean in degrees (+ = bent to the left, downwind) */
export const swayAt = (t: number, seed: number) => 1.1 * Math.sin(t * 1.3 + seed) + gust(t) * (7 + 2.5 * Math.sin(t * 6.1 + seed * 1.7));

// ---------------------------------------------------------------- 骆驼刺 (camelthorn), sways in the gusts
export const Camelthorn: React.FC<{x: number; y: number; s: number; seed: number; sway?: number; ink?: string; rim?: string}> = ({x, y, s, seed, sway = 0, ink = '#06051A', rim = '#7770CC'}) => {
  const r = rng(seed);
  const br: React.ReactNode[] = [];
  for (let b = 0; b < 17; b++) {
    const a = ((-78 + (156 * b) / 16 + (r() - 0.5) * 14) * Math.PI) / 180;
    const L = (38 + 56 * r()) * s * (1 - 0.35 * Math.abs(Math.sin(a)));
    const bend = (r() - 0.5) * 18 * s;
    const ex = x + Math.sin(a) * L;
    const ey = y - Math.cos(a) * L;
    const mx = x + Math.sin(a) * L * 0.5 + bend;
    const my = y - Math.cos(a) * L * 0.55;
    br.push(<path key={`b${b}`} d={`M ${f1(x)} ${f1(y)} Q ${f1(mx)} ${f1(my)} ${f1(ex)} ${f1(ey)}`} stroke={ink} strokeWidth={(1.9 * s).toFixed(2)} fill="none" strokeLinecap="round" />);
    for (let q = 1; q <= 4; q++) {
      const u = q / 5;
      const px = lerp(lerp(x, mx, u), lerp(mx, ex, u), u);
      const py = lerp(lerp(y, my, u), lerp(my, ey, u), u);
      const side = q % 2 ? 1 : -1;
      const ta = a + side * 0.9;
      const tl = (5 + 5 * r()) * s;
      br.push(<path key={`t${b}-${q}`} d={`M ${f1(px)} ${f1(py)} L ${f1(px + Math.sin(ta) * tl)} ${f1(py - Math.cos(ta) * tl)}`} stroke={ink} strokeWidth={(1.1 * s).toFixed(2)} strokeLinecap="round" />);
    }
    if (Math.sin(a) > 0.1) br.push(<path key={`l${b}`} d={`M ${f1(mx + 1)} ${f1(my)} Q ${f1((mx + ex) / 2 + 1.2)} ${f1((my + ey) / 2)} ${f1(ex + 0.8)} ${f1(ey)}`} stroke={rim} strokeWidth={(0.95 * s).toFixed(2)} fill="none" opacity={0.6} />);
  }
  return <g transform={sway ? `translate(${f1(x)} ${f1(y)}) skewX(${sway.toFixed(2)}) translate(${f1(-x)} ${f1(-y)})` : undefined}>{br}</g>;
};

/** a few camelthorns rooted in the sand (seen in the 切片 pull-out, where the gust is strongest) */
const THORNS = (() => {
  const r = rng(929);
  const out: {X: number; D: number; s: number; seed: number}[] = [];
  const vEnd = viewOf(cam(18));
  const vS1 = viewOf({x: 960, y: 540, z: 1});
  let guard = 0;
  while (out.length < 7 && guard++ < 5000) {
    const D = 0.35 + r() * 1.9;
    const X = vEnd.cx + (r() * 2 - 1) * (900 / kD(vEnd, D));
    const p = g2s(vEnd, X, D);
    const p1 = g2s(vS1, X, D);
    if (p1.x > -80 && p1.x < W + 80 && p1.y < H + 60) continue; // not in the S1 frame
    if (X > 2450 && D > 0.4 && D < 1.75) continue; // keep the row's ground clear
    if (p.y > H - 20 || p.x < 60 || p.x > W - 60) continue;
    if (GDOCS.some((g) => {
      const q = g2s(vEnd, g.X, g.D);
      return Math.hypot(q.x - p.x, (q.y - p.y) * 1.8) < 150 * q.k * g.s + 50;
    })) continue;
    if (out.some((o) => Math.hypot(g2s(vEnd, o.X, o.D).x - p.x, g2s(vEnd, o.X, o.D).y - p.y) < 220)) continue;
    out.push({X, D, s: 0.85 + r() * 0.5, seed: 200 + out.length * 13});
  }
  return out;
})();
export const GroundThorns: React.FC<{v: View; t: number}> = ({v, t}) => (
  <g>
    {THORNS.map((c, i) => {
      const p = g2s(v, c.X, c.D);
      const s = p.k * c.s;
      if (s < 0.08 || p.y > H + 80 || p.x < -100 || p.x > W + 100 || p.y < v.hy) return null;
      return <Camelthorn key={i} x={p.x} y={p.y} s={s} seed={c.seed} sway={swayAt(t, i * 1.9)} />;
    })}
  </g>
);

// ---------------------------------------------------------------- 驼队: a far caravan walking west on the near dune line
const INK = '#0B0924';
const RIM = '#8E88E0';
/** the opening's camel (local units: feet at 0, hump tops at −48, facing right) */
export const CamelFig: React.FC<{phase: number; pack: boolean}> = ({phase, pack}) => {
  const legs = [
    {lx: -14, o: 0},
    {lx: -10, o: 0.5},
    {lx: 13, o: 0.25},
    {lx: 17, o: 0.75},
  ];
  const bob = Math.sin(phase * Math.PI * 4) * 0.8;
  return (
    <g>
      {legs.map((l, i) => {
        const ang = 0.38 * Math.sin(2 * Math.PI * (phase + l.o));
        return <path key={i} d={`M ${l.lx} -27 L ${(l.lx + Math.sin(ang) * 27).toFixed(1)} ${(-27 + Math.cos(ang) * 27).toFixed(1)}`} stroke={INK} strokeWidth={3.4} strokeLinecap="round" />;
      })}
      <g transform={`translate(0 ${bob.toFixed(2)})`}>
        <ellipse cx={1} cy={-32} rx={22} ry={8.5} fill={INK} />
        <ellipse cx={-7} cy={-41} rx={7.5} ry={7} fill={INK} />
        <ellipse cx={8} cy={-41} rx={7} ry={6.5} fill={INK} />
        {pack ? <rect x={-14} y={-51} width={28} height={10} rx={3} fill={INK} /> : null}
        <path d="M 17 -35 Q 26 -40 29 -54" stroke={INK} strokeWidth={6.5} fill="none" strokeLinecap="round" />
        <ellipse cx={33} cy={-55} rx={7} ry={3.6} transform="rotate(14 33 -55)" fill={INK} />
        <path d="M -21 -33 L -24 -22" stroke={INK} strokeWidth={1.6} />
        <path d={pack ? 'M -13 -51 L 13 -51' : 'M -12 -47 Q -7 -50 -1 -46 M 3 -46 Q 8 -49 14 -45'} stroke={RIM} strokeWidth={1.4} fill="none" opacity={0.6} />
        <path d="M 27 -50 Q 31 -58 38 -56" stroke={RIM} strokeWidth={1.2} fill="none" opacity={0.5} />
      </g>
    </g>
  );
};
/** the driver walking ahead, leaning into the wind, rope in the trailing hand */
export const DriverFig: React.FC<{phase: number}> = ({phase}) => {
  const st = Math.sin(phase * Math.PI * 2) * 4;
  return (
    <g transform="skewX(-6)">
      <path d={`M -2 -20 L ${-4 + st} 0`} stroke={INK} strokeWidth={3} strokeLinecap="round" />
      <path d={`M 2 -20 L ${4 - st} 0`} stroke={INK} strokeWidth={3} strokeLinecap="round" />
      <path d="M -4 -33 L 4 -33 L 7 -15 L -7 -15 Z" fill={INK} />
      <circle cx={1} cy={-37} r={3.8} fill={INK} />
      <path d="M -5 -39 Q 1 -45 7 -39 Z" fill={INK} />
      <path d="M 6 -30 L 13 -1" stroke={INK} strokeWidth={1.4} strokeLinecap="round" />
      <path d="M 3 -36 Q 5 -40 1 -42" stroke={RIM} strokeWidth={1} fill="none" opacity={0.55} />
    </g>
  );
};
export const CARAVAN = {X0: 3135, V: 23, gap: 62, lead: 52, s: 40 / 48, n: 6};
/** [fade-in a, b, fade-out c, d]: 衔接 / 文档扇开, then the 切片 pull-out */
export const CARAVAN_WIN: [number, number, number, number][] = [
  [1.9, 2.7, 6.6, 7.6],
  [14.4, 15.2, 19.4, 20.4],
];
export const caravanO = (t: number) => Math.max(...CARAVAN_WIN.map(([a, b, c, d]) => seg(t, a, b) * (1 - seg(t, c, d))));
export const Caravan: React.FC<{v: View; t: number; s: DuneSpec; p: number}> = ({v, t, s, p}) => {
  const o = caravanO(t);
  if (o <= 0.004) return null;
  const k = kP(v, p);
  const by = syOf(v, k);
  const S = CARAVAN.s;
  const lead = CARAVAN.X0 + CARAVAN.V * t;
  const xs = [lead, ...Array.from({length: CARAVAN.n}, (_, i) => lead - CARAVAN.lead - CARAVAN.gap * i)];
  const foot = (X: number) => ridgeY(s, X) + 1.5;
  const ropes: string[] = [];
  xs.forEach((X, i) => {
    if (i === 0) return;
    const head = {x: X + 33 * S, y: foot(X) - 55 * S};
    const prev = i === 1 ? {x: xs[0] - 5 * S, y: foot(xs[0]) - 26 * S} : {x: xs[i - 1] - 21 * S, y: foot(xs[i - 1]) - 31 * S};
    ropes.push(`M ${f1(head.x)} ${f1(head.y)} Q ${f1((head.x + prev.x) / 2)} ${f1(Math.max(head.y, prev.y) + 6 * S)} ${f1(prev.x)} ${f1(prev.y)}`);
  });
  return (
    <g opacity={o.toFixed(3)} transform={`translate(${(960 - v.cx * k).toFixed(2)} ${by.toFixed(2)}) scale(${k.toFixed(5)})`}>
      <path d={ropes.join(' ')} stroke={INK} strokeWidth={(0.8 / k).toFixed(2)} fill="none" opacity={0.8} />
      {xs.map((X, i) => {
        const sx = 960 + (X - v.cx) * k;
        if (sx < -60 || sx > W + 60) return null;
        const a = deg(Math.atan2(ridgeY(s, X + 10) - ridgeY(s, X - 10), 20)) * 0.6;
        const phase = frac(X / 36 + i * 0.13);
        return (
          <g key={i} transform={`translate(${f1(X)} ${f1(foot(X))}) rotate(${a.toFixed(2)}) scale(${S.toFixed(4)})`}>
            {i === 0 ? <DriverFig phase={phase} /> : <CamelFig phase={phase} pack={i % 2 === 0} />}
          </g>
        );
      })}
    </g>
  );
};

// ---------------------------------------------------------------- 脚印: the horse + the duck walked out here (S1 foreground → depth)
const TRACK_X = (D: number) => 1215 + 300 * (D - 0.87) + 38 * Math.sin(2.3 * D);
type Print = {X: number; D: number; duck: boolean; i: number};
const PRINTS: Print[] = (() => {
  const r = rng(616);
  const out: Print[] = [];
  let i = 0;
  for (let D = 0.6; D <= 2.72; D += 0.052, i++) out.push({X: TRACK_X(D) + (i % 2 ? 15 : -15) + (r() - 0.5) * 4, D: D + (r() - 0.5) * 0.006, duck: false, i});
  i = 0;
  for (let D = 0.63; D <= 2.6; D += 0.019, i++) out.push({X: TRACK_X(D) + 62 + (i % 2 ? 6 : -6) + (r() - 0.5) * 2, D, duck: true, i});
  return out;
})();
export const Tracks: React.FC<{v: View}> = ({v}) => {
  const els: React.ReactNode[] = [];
  PRINTS.forEach((p, n) => {
    const q = g2s(v, p.X, p.D);
    if (q.y > H + 12 || q.y < v.hy + 3 || q.x < -30 || q.x > W + 30) return;
    const f = (v.Hc * q.k) / LAND_L; // how much a ground length in depth is squashed vs. across
    const sw = Math.max(0.6, Math.sqrt(q.k));
    if (!p.duck) {
      const rx = 9 * q.k;
      if (rx < 1.6) return;
      const ry = Math.max(0.7, rx * f * 1.35);
      const o = clamp((rx - 1.6) / 3);
      els.push(
        <g key={n} opacity={o.toFixed(3)}>
          <ellipse cx={f1(q.x)} cy={f1(q.y)} rx={f1(rx)} ry={f1(ry)} fill="#06051A" opacity={0.55} />
          <path d={`M ${f1(q.x - rx * 0.92)} ${f1(q.y - ry * 0.15)} Q ${f1(q.x)} ${f1(q.y - ry * 1.55)} ${f1(q.x + rx * 0.92)} ${f1(q.y - ry * 0.15)}`} stroke="#9A93E4" strokeWidth={(0.9 * sw).toFixed(2)} fill="none" opacity={0.42} />
          <path d={`M ${f1(q.x - rx)} ${f1(q.y + ry * 0.55)} Q ${f1(q.x)} ${f1(q.y + ry * 1.45)} ${f1(q.x + rx)} ${f1(q.y + ry * 0.55)}`} stroke="#0A0826" strokeWidth={(1.1 * sw).toFixed(2)} fill="none" opacity={0.5} />
        </g>,
      );
    } else {
      const R = 11 * q.k;
      if (R < 2.2) return;
      const L = Math.max(1.4, R * f * 1.9);
      const o = clamp((R - 2.2) / 3);
      const hx = q.x;
      const hy = q.y + L * 0.35;
      const toes = [
        [hx - 0.85 * R, q.y - L],
        [hx, q.y - L * 1.18],
        [hx + 0.85 * R, q.y - L],
      ];
      els.push(
        <g key={n} opacity={o.toFixed(3)}>
          <path d={toes.map(([x, y]) => `M ${f1(hx)} ${f1(hy)} L ${f1(x)} ${f1(y)}`).join(' ')} stroke="#06051A" strokeWidth={(1.3 * sw).toFixed(2)} strokeLinecap="round" opacity={0.6} />
          <path d={`M ${f1(toes[0][0])} ${f1(toes[0][1] - 0.6)} Q ${f1(hx)} ${f1(toes[1][1] - 1.2)} ${f1(toes[2][0])} ${f1(toes[2][1] - 0.6)}`} stroke="#9A93E4" strokeWidth={(0.7 * sw).toFixed(2)} fill="none" opacity={0.36} />
        </g>,
      );
    }
  });
  return <g>{els}</g>;
};

// ---------------------------------------------------------------- 光里的沙: warm motes rising in a pool of processing light
export type Ell = {cx: number; cy: number; rx: number; ry: number};
export const Motes: React.FC<{e: Ell; I: number; k: number; t: number; seed: number; n?: number; rise?: number}> = ({e, I, k, t, seed, n = 9, rise = 1}) => {
  if (I <= 0.01) return null;
  const r = rng(seed);
  const g = gust(t);
  const els: React.ReactNode[] = [];
  for (let j = 0; j < n; j++) {
    const ax = (r() * 2 - 1) * 0.78;
    const ay = (r() * 2 - 1) * 0.6;
    const P = 2.1 + 1.6 * r();
    const ph0 = r();
    const hgt = (50 + 80 * r()) * k * rise;
    const sz = 0.9 + 0.9 * r();
    const sp = r() * 6.28;
    const cyc = Math.floor(t / P + ph0);
    const u = frac(t / P + ph0);
    // each cycle starts somewhere else in the pool
    const jx = (frac(Math.sin((cyc + 1) * 12.9898 + j * 78.233) * 43758.5453) - 0.5) * 0.5;
    const x = e.cx + e.rx * clamp(ax + jx, -0.9, 0.9) - u * P * (8 + 46 * g) * Math.max(0.5, k) + 3 * Math.sin(t * 1.9 + sp) * k;
    const y = e.cy + e.ry * ay - hgt * easeOutCubic(u);
    const o = I * Math.pow(Math.sin(Math.PI * u), 1.4);
    if (o < 0.01) continue;
    const rr = sz * Math.max(0.7, Math.sqrt(k));
    els.push(
      <g key={j}>
        <circle cx={f1(x)} cy={f1(y)} r={f1(rr * 4.5)} fill="url(#c1MoteG)" opacity={(0.55 * o).toFixed(3)} />
        <circle cx={f1(x)} cy={f1(y)} r={rr.toFixed(2)} fill="#FFE9C2" opacity={(0.9 * o).toFixed(3)} />
      </g>,
    );
  }
  return <g>{els}</g>;
};
export const MoteDefs: React.FC = () => (
  <radialGradient id="c1MoteG">
    <stop offset={0} stopColor="#FFD9A0" stopOpacity={0.7} />
    <stop offset={1} stopColor="#FFC27A" stopOpacity={0} />
  </radialGradient>
);

// ---------------------------------------------------------------- 风: drift hugging the ground, streamers off the crests
const DRIFT = Array.from({length: 54}, (_, i) => {
  const r = rng(400 + i * 7);
  return {D: 0.5 + Math.pow(r(), 1.7) * 6, ph: r(), h: 2 + r() * 16, L: 80 + r() * 260, sp: 0.75 + r() * 0.7, o: 0.45 + r() * 0.55, dash: 6 + r() * 14};
});
export const GroundDrift: React.FC<{v: View; t: number}> = ({v, t}) => {
  const g = gust(t);
  if (g < 0.02) return null;
  const vMin = viewOf({x: v.cx, y: v.cy, z: 0.45});
  return (
    <g>
      {DRIFT.map((d, i) => {
        const k = kD(v, d.D);
        const y0 = syOf(v, k);
        if (y0 > H + 10 || y0 < v.hy + 3) return null;
        const span = 2600 / kD(vMin, d.D);
        const X = v.cx - span / 2 + (((d.ph * span - t * d.sp * 760 - (v.cx - span / 2)) % span) + span) % span;
        const x = sxOf(v, X, k);
        const len = d.L * k * (0.6 + 0.6 * g);
        if (x + len < -20 || x > W + 20) return null;
        const y = y0 - d.h * k;
        const near = clamp((y0 - v.hy) / 60);
        return (
          <path key={i} d={`M ${f1(x)} ${f1(y)} Q ${f1(x + len * 0.5)} ${f1(y - 2.5 * k)} ${f1(x + len)} ${f1(y + 0.8 * k)}`} stroke="#B9B2F2" strokeWidth={(0.7 + 0.9 * Math.sqrt(k)).toFixed(2)} strokeDasharray={`${f1(d.dash * Math.sqrt(k))} ${f1(d.dash * 0.7 * Math.sqrt(k))}`} strokeDashoffset={f1(t * 90 * k)} fill="none" strokeLinecap="round" opacity={(g * d.o * 0.34 * near).toFixed(3)} />
        );
      })}
    </g>
  );
};
/** sand blown off the dune crests, leftward (port of the opening's spindrift), drawn in the dune layer's frame */
export const Streamers: React.FC<{v: View; t: number; s: DuneSpec; p: number; scale: number; id: string; color: string}> = ({v, t, s, p, scale, id, color}) => {
  const g = gust(t);
  if (g < 0.02) return null;
  const k = kP(v, p);
  const by = syOf(v, k);
  const X0 = v.cx - 1100 / k;
  const X1 = v.cx + 1300 / k;
  const els: React.ReactNode[] = [];
  s.crests.forEach((c, i) => {
    if (c.round || c.c < X0 || c.c > X1) return;
    const yc = ridgeY(s, c.c);
    for (let j = 0; j < 3; j++) {
      const n = fbm1(t * 0.9 + i * 3.1 + j * 1.7, 7 + j);
      const L = (50 + 80 * (0.5 + n) + j * 26) * scale * (0.55 + 0.6 * g);
      const o = clamp(0.1 + 0.28 * (0.5 + n)) * (1 - j * 0.25) * Math.min(1, g * 1.5);
      const lift = (5 + j * 4) * scale;
      els.push(
        <path
          key={`${i}-${j}`}
          d={`M ${f1(c.c + 2)} ${f1(yc)} Q ${f1(c.c - L * 0.45)} ${f1(yc - lift * 1.6)} ${f1(c.c - L)} ${f1(yc - lift + 6 * scale)} Q ${f1(c.c - L * 0.5)} ${f1(yc - lift * 0.4)} ${f1(c.c + 2)} ${f1(yc + 2.5 * scale)} Z`}
          fill={`url(#${id})`}
          opacity={o.toFixed(3)}
        />,
      );
      for (let q = 0; q < 3; q++) {
        const ph = frac(t * (1.1 + 0.3 * j) + q / 3 + i * 0.37);
        const gx = c.c - ph * L;
        const gy = yc - lift * Math.sin(Math.PI * ph) * 1.1 + 2;
        els.push(<circle key={`${i}-${j}-${q}`} cx={f1(gx)} cy={f1(gy)} r={((1.3 * scale) / Math.max(1, scale)).toFixed(2)} fill={color} opacity={(o * 1.6 * Math.sin(Math.PI * ph)).toFixed(3)} />);
      }
    }
  });
  return (
    <g transform={`translate(${(960 - v.cx * k).toFixed(2)} ${by.toFixed(2)}) scale(${k.toFixed(5)})`}>
      <defs>
        <linearGradient id={id} x1="1" y1="0" x2="0" y2="0">
          <stop offset={0} stopColor={color} stopOpacity={0.9} />
          <stop offset={1} stopColor={color} stopOpacity={0} />
        </linearGradient>
      </defs>
      {els}
    </g>
  );
};

// ---------------------------------------------------------------- 语料: the corpus half-buried in the sand (S2)
/** kicked-up sand: a few soft clouds that bloom and drift downwind */
const Puff: React.FC<{x: number; y: number; k: number; age: number; dur: number; size: number; seed: number; t: number}> = ({x, y, k, age, dur, size, seed, t}) => {
  if (age <= 0 || age >= dur) return null;
  const r = rng(seed);
  const u = age / dur;
  const g = gust(t);
  const els: React.ReactNode[] = [];
  for (let j = 0; j < 4; j++) {
    const ox = (r() - 0.5) * size * 0.9;
    const R = size * (0.35 + 0.25 * r()) * (0.4 + 1.1 * easeOutCubic(u));
    const cx = x + (ox - age * (40 + 160 * g) * (0.6 + 0.6 * r())) * k;
    const cy = y - (size * 0.18 + age * 14) * k * (0.6 + 0.8 * r());
    els.push(<ellipse key={j} cx={f1(cx)} cy={f1(cy)} rx={f1(R * k * 1.25)} ry={f1(R * k * 0.4)} fill="url(#c1DustG)" opacity={(0.3 * Math.pow(1 - u, 1.6) * Math.min(1, age * 8)).toFixed(3)} />);
  }
  return <g>{els}</g>;
};
export const DustDefs: React.FC = () => (
  <radialGradient id="c1DustG">
    <stop offset={0} stopColor="#8F88C6" stopOpacity={0.5} />
    <stop offset={0.6} stopColor="#746DB0" stopOpacity={0.18} />
    <stop offset={1} stopColor="#6A63A8" stopOpacity={0} />
  </radialGradient>
);
const GD_T0 = 12.8;
const GD_T1 = 19.6;
export const GroundDocs: React.FC<{v: View; t: number; dMin: number; dMax: number}> = ({v, t, dMin, dMax}) => {
  if (t < GD_T0 || t > GD_T1) return null;
  const items = GDOCS.map((g, i) => ({g, i})).filter(({g}) => g.D >= dMin && g.D < dMax).sort((a, b) => b.g.D - a.g.D);
  return (
    <g>
      {items.map(({g, i}) => {
        const sink = easeOutCubic(seg(t, g.tb + 1.15, g.tb + 1.85));
        const p = g2s(v, g.X, g.D);
        const d = docById(g.kind);
        const sc = p.k * g.s;
        const hPx = d.h * sc;
        const wPx = d.w * sc;
        if (p.x < -wPx - 60 || p.x > W + wPx + 60 || p.y < v.hy - 2 || p.y - hPx > H + 20 || p.y > H + hPx) return null;
        const f = (v.Hc * p.k) / LAND_L;
        const haze = clamp((g.D - 1) / 7);
        const night = mixColor('#0C0A28', '#2A2364', haze);
        const nightO = lerp(0.56, 0.8, haze);
        const cy = -d.h / 2 + 0.3 * d.h + 0.75 * d.h * sink;
        const puffA = t - (g.tb + 0.6);
        const puffB = t - (g.tb + 1.2);
        const tiny = hPx < 16;
        const mound = `M ${f1(-d.w * 0.66)} 2 C ${f1(-d.w * 0.4)} ${f1(-d.h * 0.035)} ${f1(-d.w * 0.15)} ${f1(-d.h * 0.06)} ${f1(d.w * 0.05)} ${f1(-d.h * 0.055)} C ${f1(d.w * 0.3)} ${f1(-d.h * 0.05)} ${f1(d.w * 0.5)} ${f1(-d.h * 0.02)} ${f1(d.w * 0.7)} 2 Z`;
        return (
          <g key={i}>
            {sink < 1 ? (
              <g transform={`translate(${f1(p.x)} ${f1(p.y)}) scale(${sc.toFixed(5)})`}>
                {/* moon shadow on the sand, falling left and back */}
                <ellipse cx={f1(-d.w * 0.55)} cy={f1(-d.w * f * 0.25)} rx={f1(d.w * 0.75 * (1 - sink))} ry={f1(Math.max(2 / sc, d.w * f * 0.32))} fill="url(#c1ShadowG)" opacity={0.75} />
                <g clipPath="url(#c1GdClip)">
                  <g transform={`translate(0 ${f1(cy)}) rotate(${g.rot.toFixed(1)})`}>
                    {tiny ? (
                      <rect x={-d.w / 2} y={-d.h / 2} width={d.w} height={d.h} fill={mixColor('#CFC9E6', night, nightO)} />
                    ) : (
                      <g>
                        <DocFace id={g.kind} w={d.w} h={d.h} />
                        <rect x={-d.w / 2} y={-d.h / 2} width={d.w} height={d.h} rx={8} fill={night} opacity={nightO.toFixed(3)} />
                        {/* moonlit right edge */}
                        <rect x={d.w / 2 - 5} y={-d.h / 2} width={5} height={d.h} fill="#9A94E8" opacity={0.25} />
                      </g>
                    )}
                    <BurstFX w={d.w} h={d.h} tb={g.tb} t={t} />
                  </g>
                </g>
                <path d={mound} fill={groundCol(g.D)} />
                <path d={`M ${f1(d.w * 0.05)} ${f1(-d.h * 0.055)} C ${f1(d.w * 0.3)} ${f1(-d.h * 0.05)} ${f1(d.w * 0.5)} ${f1(-d.h * 0.02)} ${f1(d.w * 0.7)} 2`} stroke="#8079CF" strokeWidth={(1.1 / sc).toFixed(2)} fill="none" opacity={0.45} />
              </g>
            ) : null}
            <Puff x={p.x} y={p.y} k={p.k} age={puffA} dur={1.9} size={d.w * g.s * 0.9} seed={i * 11 + 3} t={t} />
            <Puff x={p.x} y={p.y} k={p.k} age={puffB} dur={1.4} size={d.w * g.s * 0.6} seed={i * 11 + 7} t={t} />
          </g>
        );
      })}
    </g>
  );
};
/** dust where the five floating pages' shadows were, when they break up */
const MAIN_DUST = DOCS.map((d, i) => {
  if (i === 0) return null;
  const t0 = docBurst(i) + 0.6;
  const c = cam(t0);
  const v = viewOf(c);
  const xf = docXf(i, t0);
  const sx = 960 + (xf.x - v.cx) * v.z;
  const bot = 540 + (xf.y + (d.h / 2) * xf.s - v.cy) * v.z;
  const yf = Math.min(H - 6, bot + 100 * xf.s * v.z * 0.7);
  if (yf <= v.hy + 20) return null;
  const ft = footAt(v, sx, yf);
  return {X: ft.X, D: ft.D, t0, size: d.w * 0.5};
});
export const MainDust: React.FC<{v: View; t: number}> = ({v, t}) => {
  if (t < 15.9 || t > 19.5) return null;
  return (
    <g>
      {MAIN_DUST.map((m, i) => {
        if (!m) return null;
        const p = g2s(v, m.X, m.D);
        return <Puff key={i} x={p.x} y={p.y} k={p.k} age={t - m.t0} dur={2.0} size={m.size} seed={900 + i * 5} t={t} />;
      })}
    </g>
  );
};

// ---------------------------------------------------------------- 影子: entity shadows on the sand (S3 → S5) + the ripple when 玄奘 forms
const SH_A = B.lampA;
const SH_B = B.outA + 1.2;
/** where token k's shadow lies on the sand (moon high on the right: a little left and back) */
const shadowGround = (x: number, y: number) => {
  const h = Math.max(0, GROUND_Y - y);
  return {X: x - 0.22 * h, D: 1 + h / 260};
};
export const EntityShadows: React.FC<{v: View; t: number}> = ({v, t}) => {
  if (t < SH_A || t > SH_B) return null;
  const els: React.ReactNode[] = [];
  TOKENS.forEach((_, k) => {
    const st = tokState(k, t);
    if (!st.show || st.o <= 0.01) return;
    const ei = entityOf(k);
    const g = shadowGround(st.x, st.y);
    const p = g2s(v, g.X, g.D);
    if (p.y < v.hy + 2 || p.y > H + 20 || p.x < -150 || p.x > W + 150) return;
    const rx = (st.lead && ei === HERO_E ? 105 : 72) * p.k;
    const ry = Math.max(3, rx * Math.max(0.12, (v.Hc * p.k) / LAND_L) * 1.7);
    els.push(<ellipse key={k} cx={f1(p.x)} cy={f1(p.y)} rx={f1(rx)} ry={f1(ry)} fill="url(#c1ShadowG)" opacity={(0.72 * st.o * focusDim(k, t)).toFixed(3)} />);
  });
  return <g>{els}</g>;
};
/** sameB: the canonical 玄奘 entity lights up gold → a ring runs out across the sand under it */
export const RIPPLE_AT = B.sameB;
export const Ripple: React.FC<{v: View; t: number}> = ({v, t}) => {
  if (t < RIPPLE_AT || t > RIPPLE_AT + 2.4) return null;
  const hero = TOKENS.findIndex((_, k) => entityOf(k) === HERO_E && tokState(k, t).lead);
  if (hero < 0) return null;
  const st = tokState(hero, t);
  const g = shadowGround(st.x, st.y);
  const p = g2s(v, g.X, g.D);
  const f = Math.max(0.12, (v.Hc * p.k) / LAND_L);
  return (
    <g>
      {[0, 1, 2].map((j) => {
        const u = seg(t, RIPPLE_AT + 0.18 * j, RIPPLE_AT + 0.18 * j + 1.7);
        if (u <= 0 || u >= 1) return null;
        const R = lerp(30, 650, easeOutCubic(u)) * p.k;
        const o = (1 - u) * (1 - u) * (j === 0 ? 0.75 : 0.45);
        return <ellipse key={j} cx={f1(p.x)} cy={f1(p.y)} rx={f1(R)} ry={f1(R * f)} fill="none" stroke="#FFD27A" strokeWidth={(2.2 - 0.5 * j).toFixed(2)} opacity={o.toFixed(3)} />;
      })}
    </g>
  );
};
