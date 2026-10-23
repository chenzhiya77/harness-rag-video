/**
 * Chapter 1 · 大地 — the moonlit desert outside 玉门关 that the whole pipeline happens on.
 *   沙 = 原文 (raw material) · 星 = 知识 · 地平线 = 处理边界
 * Far → near: haze ridges · 玉门关 + 五烽 (one landmark per pipeline step, lit as the HUD advances) ·
 * horizon haze · two bands of mid dunes · moonlit sand (perspective ripples, quartz glints) ·
 * processing light (scan / lantern) that reveals the data grid in the sand · contact & cast shadows · foreground.
 *
 * Ground model — the World camera's content plane is depth D = 1 (row cards stand on it at GROUND_Y).
 * A ground point (X, D) is drawn with   k = 1 / (D − 1 + 1/z)   (dolly-consistent with the camera zoom z)
 *   x = 960 + (X − cx)·k        y = hy + Hc·k,   Hc = (gy − hy)/z
 * so it agrees with the World transform at D = 1 and recedes to the horizon hy as D → ∞.
 * Moon: high on the right → right-facing slopes lit, shadows fall to the left and a little back.
 */
import React, {useMemo} from 'react';
import {clamp, easeInOutSine, easeOutCubic, lerp, mixColor, rng} from '../lib/math';
import {Crest, DuneSpec, makeCrests, ridgeY} from '../desert/Dunes';
import {DOCS, ROW, ROW_CARD} from './data';
import {f1, seg} from './kit';
import {B, cam, docXf, igniteAt, lampState, RELAY, rowState, STEP_AT, YUMEN_FLASH} from './model';
import {Camelthorn, Caravan, DustDefs, EntityShadows, GroundDocs, GroundDrift, GroundThorns, MainDust, MoteDefs, Motes, Ripple, Streamers, swayAt, Tracks} from './Life';
import {depthAt, footAt, groundCol, GROUND_Y, kD, kP, LAND_L, sxOf, syOf, View, viewOf} from './ground';

const W = 1920;
const H = 1080;
export {GROUND_Y};
export const landView = (t: number): View => viewOf(cam(t));

// ---------------------------------------------------------------- noise
const hash2 = (a: number, b: number) => {
  let h = (Math.imul(a | 0, 374761393) + Math.imul(b | 0, 668265263)) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  h ^= h >>> 16;
  return (h >>> 0) / 4294967296;
};
const vnoise2 = (x: number, y: number) => {
  const xi = Math.floor(x);
  const yi = Math.floor(y);
  const u = x - xi;
  const w = y - yi;
  const su = u * u * (3 - 2 * u);
  const sw = w * w * (3 - 2 * w);
  return lerp(lerp(hash2(xi, yi), hash2(xi + 1, yi), su), lerp(hash2(xi, yi + 1), hash2(xi + 1, yi + 1), su), sw);
};

const WARM = '#FFC27A';

// ---------------------------------------------------------------- dunes (port of the opening's DuneBody, drawn per parallax layer)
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
  const q = 1 - d / k.wr;
  return q <= 0 ? 0 : k.h * (0.35 * q + 0.65 * Math.pow(Math.sin((Math.PI / 2) * q), 1.8));
};
const ownerOf = (s: DuneSpec, x: number) => {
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
const duneGeo = (s: DuneSpec, x0: number, x1: number, step: number, deep = 70) => {
  const bottom = s.base + deep;
  let sil = `M ${x0} ${bottom} L ${x0} ${ridgeY(s, x0).toFixed(1)}`;
  for (let x = x0 + step; x <= x1; x += step) sil += ` L ${x} ${ridgeY(s, x).toFixed(1)}`;
  sil += ` L ${x1} ${bottom} Z`;
  const lit: string[] = [];
  const rims: string[] = [];
  const slips: string[] = [];
  s.crests.forEach((k, i) => {
    if (k.c < x0 - 200 || k.c > x1 + 200 || k.round) return;
    const yc = ridgeY(s, k.c);
    const Hs = s.base + 40 - yc;
    let xe = k.c;
    let d = `M ${k.c.toFixed(0)} ${yc.toFixed(1)}`;
    for (let x = k.c + step; x <= k.c + k.wr; x += step) {
      if (ownerOf(s, x) !== i) break;
      xe = x;
      d += ` L ${x.toFixed(0)} ${ridgeY(s, x).toFixed(1)}`;
    }
    const yb = s.base + 40;
    d += ` L ${(xe + 30).toFixed(0)} ${yb} L ${(k.c + k.wr * 0.16).toFixed(0)} ${yb}`;
    d += ` C ${(k.c + k.wr * 0.24).toFixed(0)} ${(yc + Hs * 0.68).toFixed(1)} ${(k.c - k.wl * 0.25).toFixed(0)} ${(yc + Hs * 0.3).toFixed(1)} ${k.c.toFixed(0)} ${yc.toFixed(1)} Z`;
    lit.push(d);
    let r = `M ${k.c.toFixed(0)} ${yc.toFixed(1)}`;
    for (let x = k.c + step; x <= Math.min(xe, k.c + k.wr * 0.55); x += step) r += ` L ${x.toFixed(0)} ${ridgeY(s, x).toFixed(1)}`;
    rims.push(r);
    slips.push(`M ${k.c.toFixed(0)} ${yc.toFixed(1)} C ${(k.c - k.wl * 0.25).toFixed(0)} ${(yc + Hs * 0.3).toFixed(1)} ${(k.c + k.wr * 0.24).toFixed(0)} ${(yc + Hs * 0.68).toFixed(1)} ${(k.c + k.wr * 0.16).toFixed(0)} ${yb}`);
  });
  return {sil, lit, rims, slips};
};
/** wind ripples on a near dune's face: wavy lines that follow the crest and flatten out toward its foot */
const faceRipples = (s: DuneSpec, x0: number, x1: number) => {
  const out: string[] = [];
  for (let j = 1; j <= 7; j++) {
    const f = Math.pow(j / 8, 1.2);
    let d = '';
    let pen = false;
    for (let x = x0; x <= x1; x += 24) {
      const on = Math.sin(x / (900 + 140 * j) + j * 2.1) + 0.6 * Math.sin(x / 330 + j) > -0.2;
      if (!on) {
        pen = false;
        continue;
      }
      const y = lerp(ridgeY(s, x), s.base + 320, f) + (6 + 3 * j) * Math.sin(x / (120 + 25 * j) + j * 1.3);
      d += `${pen ? 'L' : 'M'} ${x} ${y.toFixed(1)} `;
      pen = true;
    }
    out.push(d);
  }
  return out.join('');
};
type DLook = {top: string; litT: string; litB: string; rim: string; rimO: number; slip: string};
const DuneLayer: React.FC<{v: View; p: number; s: DuneSpec; x0: number; x1: number; look: DLook; id: string; hTop: number; step?: number; D?: number; deep?: number}> = ({v, p, s, x0, x1, look, id, hTop, step = 12, D, deep = 70}) => {
  const geo = useMemo(() => duneGeo(s, x0, x1, step, deep), [s, x0, x1, step, deep]);
  const rips = useMemo(() => (deep > 70 ? faceRipples(s, x0, x1) : null), [s, x0, x1, deep]);
  const k = D !== undefined ? kD(v, D) : kP(v, p);
  const by = syOf(v, k);
  const bot = D !== undefined ? '#18143F' : groundCol(1 / p);
  return (
    <g transform={`translate(${(960 - v.cx * k).toFixed(2)} ${(by - s.base * k).toFixed(2)}) scale(${k.toFixed(5)})`}>
      <defs>
        <linearGradient id={`${id}Sh`} x1="0" y1={s.base - hTop} x2="0" y2={s.base + 6} gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor={look.top} />
          <stop offset={1} stopColor={bot} />
        </linearGradient>
        <linearGradient id={`${id}Lit`} x1="0" y1="0" x2="0" y2="1">
          <stop offset={0} stopColor={look.litT} />
          <stop offset={0.5} stopColor={look.litB} stopOpacity={0.85} />
          <stop offset={1} stopColor={look.litB} stopOpacity={0} />
        </linearGradient>
        <linearGradient id={`${id}Sheen`} x1="0" y1="0" x2="1" y2="0">
          <stop offset={0} stopColor={look.rim} stopOpacity={0.07} />
          <stop offset={0.35} stopColor={look.rim} stopOpacity={0.02} />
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
        <path key={`s${i}`} d={d} stroke={look.slip} strokeWidth={(3.2 / k).toFixed(1)} fill="none" opacity={0.4} />
      ))}
      {geo.rims.map((d, i) => (
        <path key={`r${i}`} d={d} stroke={look.rim} strokeWidth={(1.25 / k).toFixed(2)} fill="none" opacity={look.rimO} strokeLinecap="round" />
      ))}
      {rips ? (
        <g>
          <path d={rips} stroke={look.slip} strokeWidth={(2.2 / k).toFixed(2)} fill="none" opacity={0.5} transform="translate(0 4)" />
          <path d={rips} stroke={look.rim} strokeWidth={(1.0 / k).toFixed(2)} fill="none" opacity={0.13} />
        </g>
      ) : null}
    </g>
  );
};

/** far ranges: plain silhouettes sampled in screen space */
const FarRidge: React.FC<{v: View; p: number; s: DuneSpec; grad: string; rim: string; rimO: number}> = ({v, p, s, grad, rim, rimO}) => {
  const k = kP(v, p);
  const by = syOf(v, k);
  let d = `M -10 ${f1(by + 6)}`;
  let r = '';
  for (let x = -10; x <= W + 10; x += 6) {
    const y = by - (s.base - ridgeY(s, v.cx + (x - 960) / k)) * k;
    d += ` L ${x} ${f1(y)}`;
    r += `${r ? ' L' : 'M'} ${x} ${f1(y)}`;
  }
  d += ` L ${W + 10} ${f1(by + 6)} Z`;
  return (
    <g>
      <path d={d} fill={`url(#${grad})`} />
      <path d={r} stroke={rim} strokeWidth={1} fill="none" opacity={rimO} />
    </g>
  );
};

const FAR1: DuneSpec = {crests: makeCrests(501, -70000, 80000, 700, 1750, 3000, 7200), base: 0, seed: 21, grain: 30};
const FAR2: DuneSpec = {crests: makeCrests(502, -50000, 60000, 520, 1350, 2300, 5400), base: 0, seed: 22, grain: 22};
/** drop some crests so the dune bands have flat stretches (not a regular swell) */
const thin = (cs: Crest[], seed: number, keep: number) => {
  const r = rng(seed);
  return cs.filter(() => r() < keep);
};
const MID1: DuneSpec = {crests: thin(makeCrests(611, -10000, 16000, 180, 360, 1700, 3400), 61, 0.7), base: 0, seed: 11, grain: 6};
const MID2: DuneSpec = {crests: thin(makeCrests(733, -6500, 12500, 150, 300, 1300, 2600), 73, 0.68), base: 0, seed: 12, grain: 5};
const P_FAR1 = 0.022;
const P_FAR2 = 0.032;
const P_MID1 = 0.2;
const P_MID2 = 0.36;
/**
 * 收尾 only: near dunes in front of the content plane (D < 0). As the camera pulls far back over the desert
 * they roll in from the bottom of the frame and settle in front of the horizon (the cliff rises in front of them).
 */
const NEAR: {D: number; s: DuneSpec; id: string; look: DLook; str: boolean}[] = [
  {D: -0.15, s: {crests: thin(makeCrests(841, -7000, 15000, 130, 240, 1600, 3300), 84, 0.8), base: 0, seed: 31, grain: 5}, id: 'c1n0', str: true, look: {top: '#1B1747', litT: '#312B74', litB: '#221D55', rim: '#8A83DA', rimO: 0.3, slip: '#100D30'}},
  {D: -0.8, s: {crests: thin(makeCrests(842, -7000, 15000, 120, 220, 1500, 3000), 85, 0.78), base: 0, seed: 32, grain: 5}, id: 'c1n1', str: true, look: {top: '#18143F', litT: '#2C2669', litB: '#1E1A4E', rim: '#8A83DA', rimO: 0.3, slip: '#0D0B2A'}},
  {D: -1.8, s: {crests: thin(makeCrests(843, -7000, 15000, 110, 200, 1400, 2800), 86, 0.8), base: 0, seed: 33, grain: 4}, id: 'c1n2', str: false, look: {top: '#151238', litT: '#28225F', litB: '#1B1747', rim: '#8A83DA', rimO: 0.28, slip: '#0B0924'}},
];
const NearDunes: React.FC<{v: View; t: number}> = ({v, t}) => {
  if (t < 57.5) return null;
  return (
    <g>
      {NEAR.map((n) => {
        const k = kD(v, n.D);
        if (syOf(v, k) - 260 * k > H + 20) return null; // not in frame yet
        return (
          <g key={n.id}>
            <DuneLayer v={v} p={1 / n.D} D={n.D} s={n.s} x0={-7000} x1={15000} id={n.id} hTop={260} step={16} deep={4000} look={n.look} />
            {n.str ? <Streamers v={v} t={t} s={n.s} p={1 / n.D} scale={1.7} id={`${n.id}Str`} color="#B3ACF0" /> : null}
          </g>
        );
      })}
    </g>
  );
};

// ---------------------------------------------------------------- 玉门关 + 五烽: one landmark per pipeline step
type Mark = {kind: 'pass' | 'beacon'; X: number; p: number; at: number; hill: number};
/** world X chosen from the wanted screen x in S1 (camera 960, z 1): X = 960 + (sx − 960)/p */
const mk = (kind: Mark['kind'], sx1: number, p: number, at: number, hill: number): Mark => ({kind, X: 960 + (sx1 - 960) / p, p, at, hill});
export const MARKS: Mark[] = [
  mk('pass', 272, 0.04, -99, 60), // ① 文档 — the pass, lit from the start
  mk('beacon', 400, 0.05, igniteAt(0), 300), // ② 解析 — the first beacon outside the pass, lit when the relayed fire arrives
  mk('beacon', 900, 0.06, igniteAt(1), 300), // ③ 切片 (in the gap between the hero page and the tree at the end of S1)
  mk('beacon', 1549, 0.075, igniteAt(2), 260), // ④ 抽取
  mk('beacon', 1778, 0.09, igniteAt(3), 210), // ⑤ 归一
  mk('beacon', 2051, 0.11, igniteAt(4), 160), // ⑥ Wiki
];
const TOWER = {bw: 250, tw: 160, h: 470};

const Hill: React.FC<{w: number; h: number}> = ({w, h}) => (
  <g>
    <path d={`M ${-w} 30 C ${-w * 0.62} 20 ${-w * 0.42} ${-h} ${-w * 0.16} ${-h} L ${w * 0.18} ${-h * 1.02} C ${w * 0.44} ${-h} ${w * 0.66} 18 ${w} 30 Z`} fill="url(#c1HillG)" />
    <path d={`M ${w * 0.18} ${-h * 1.02} C ${w * 0.44} ${-h} ${w * 0.66} 18 ${w} 30`} stroke="#7F78D2" strokeWidth={26} fill="none" opacity={0.28} />
  </g>
);

const Beacon: React.FC<{m: Mark; i: number; t: number; k: number}> = ({m, i, t, k}) => {
  const y0 = -m.hill;
  const {bw, tw, h} = TOWER;
  const lit = seg(t, m.at, m.at + 0.45);
  const flare = t >= m.at ? Math.exp(-(t - m.at) * 1.7) * clamp((t - m.at) / 0.12) : 0;
  const grow = easeOutCubic(seg(t, m.at, m.at + 4));
  const f = 0.88 + 0.12 * Math.sin(t * 11.3 + i * 2.1) * Math.sin(t * 6.7 + i);
  const top = y0 - h;
  // smoke drifts left (wind from the right), lit warm from below
  const Hs = 3400 * grow;
  let smoke = '';
  if (lit > 0.01 && Hs > 50) {
    const L: string[] = [];
    const R: string[] = [];
    for (let q = 0; q <= 12; q++) {
      const u = q / 12;
      const cx = -1700 * Math.pow(u, 1.7) + 160 * Math.sin(u * 6 + t * 0.7 + i) * u;
      const wv = 110 + 1250 * Math.pow(u, 1.15);
      const y = top - 60 - Hs * u;
      L.push(`${(cx - wv / 2).toFixed(0)} ${y.toFixed(0)}`);
      R.push(`${(cx + wv / 2).toFixed(0)} ${y.toFixed(0)}`);
    }
    smoke = `M ${L.join(' L ')} L ${R.reverse().join(' L ')} Z`;
  }
  return (
    <g>
      <Hill w={1150} h={m.hill} />
      {/* rammed-earth tower: dark left, moonlit right */}
      <path d={`M ${-bw / 2} ${y0 + 8} L ${-tw / 2} ${top} L ${tw / 2} ${top} L ${bw / 2} ${y0 + 8} Z`} fill="#130F38" />
      <path d={`M ${bw * 0.06} ${y0 + 8} L ${tw * 0.06} ${top} L ${tw / 2} ${top} L ${bw / 2} ${y0 + 8} Z`} fill="#3A3786" />
      <path d={`M ${-tw / 2 - 14} ${top} L ${tw / 2 + 14} ${top} L ${tw / 2 + 14} ${top - 46} L ${tw / 4} ${top - 46} L ${tw / 4} ${top - 80} L ${-tw / 4} ${top - 80} L ${-tw / 4} ${top - 46} L ${-tw / 2 - 14} ${top - 46} Z`} fill="#16123E" />
      {lit > 0.004 ? (
        <g opacity={lit.toFixed(3)}>
          {smoke ? (
            <g>
              <defs>
                <filter id={`c1Smk${i}`} x="-50%" y="-20%" width="200%" height="140%">
                  <feGaussianBlur stdDeviation={(2.6 / k).toFixed(1)} />
                </filter>
              </defs>
              <path d={smoke} fill="url(#c1SmokeG)" opacity={0.8} filter={`url(#c1Smk${i})`} />
            </g>
          ) : null}
          {flare > 0.01 ? <circle cx={0} cy={top - 70} r={(2400 + 1800 * flare).toFixed(0)} fill="url(#c1FireG)" opacity={(0.55 * flare).toFixed(3)} /> : null}
          <circle cx={0} cy={top - 70} r={1100} fill="url(#c1FireG)" opacity={(0.34 * f).toFixed(3)} />
          <circle cx={0} cy={top - 70} r={330} fill="url(#c1FireG)" opacity={(0.8 * f).toFixed(3)} />
          <path d={`M -70 ${top - 40} C -80 ${top - 120} -20 ${top - 170} 0 ${top - 250 * f} C 18 ${top - 170} 82 ${top - 120} 70 ${top - 40} Z`} fill="#FFB25A" />
          <path d={`M -34 ${top - 44} C -38 ${top - 100} -8 ${top - 130} 0 ${top - 175 * f} C 10 ${top - 130} 40 ${top - 100} 34 ${top - 44} Z`} fill="#FFF1C8" />
          {/* firelight on the tower's face */}
          <path d={`M ${-tw / 2} ${top} L ${tw / 2} ${top} L ${tw / 2 + 10} ${top + 120} L ${-tw / 2 - 10} ${top + 120} Z`} fill="#FFB466" opacity={0.25 * f} />
        </g>
      ) : null}
    </g>
  );
};

const Pass: React.FC<{m: Mark; t: number}> = ({m, t}) => {
  // 小方盘城: a square rammed-earth fort with a gate; warm light inside from the start
  const y0 = -m.hill;
  const w = 860;
  const h = 700;
  const f = 0.9 + 0.1 * Math.sin(t * 9.1) * Math.sin(t * 5.3 + 1);
  const fl = yumenFlash(t);
  // battlements: merlons rise above the wall top, sky shows through the gaps (~4 px at landmark scale)
  const M = 110;
  const top = y0 - h;
  const nM = 9;
  const mw = 110;
  const gw = (2 * w - 18 - nM * mw) / (nM - 1); // last merlon ends on the corner
  let crest = `M ${-w} ${top + 2}`;
  for (let j = 0; j < nM; j++) {
    const x = -w + j * (mw + gw);
    crest += ` L ${f1(x)} ${top + 2} L ${f1(x)} ${top - M} L ${f1(x + mw)} ${top - M} L ${f1(x + mw)} ${top + 2}`;
  }
  crest += ' Z';
  return (
    <g>
      <Hill w={1700} h={m.hill + 40} />
      {/* right side face (moonlit), front face, battlements */}
      <path d={`M ${w} ${y0 + 10} L ${w + 230} ${y0 - 50} L ${w + 210} ${top - 40} L ${w - 18} ${top} Z`} fill="#3B3888" />
      <path d={`M ${-w} ${y0 + 10} L ${-w + 26} ${top} L ${w - 18} ${top} L ${w} ${y0 + 10} Z`} fill="#17133F" />
      <path d={crest} fill="#17133F" />
      <path d={`M ${w - 18} ${top} L ${w - 18} ${top - M} L ${w + 210} ${top - M - 40} L ${w + 210} ${top - 40} Z`} fill="#4A479A" />
      {/* the gate, glowing */}
      <circle cx={-120} cy={y0 - 160} r={900} fill="url(#c1FireG)" opacity={(0.3 * f).toFixed(3)} />
      <path d={`M -230 ${y0 + 6} L -230 ${y0 - 250} A 110 110 0 0 1 -10 ${y0 - 250} L -10 ${y0 + 6} Z`} fill="#FFC27A" opacity={0.9} />
      <path d={`M -190 ${y0 + 6} L -190 ${y0 - 240} A 70 70 0 0 1 -50 ${y0 - 240} L -50 ${y0 + 6} Z`} fill="#FFF0C8" opacity={0.85 * f} />
      <circle cx={-120} cy={y0 - 170} r={260} fill="url(#c1FireG)" opacity={(0.7 * f).toFixed(3)} />
      {/* 玉门关 answers: when its name is read out of PDF #02, and when footnote ③ leads back to 「一、出玉门关」 */}
      {fl > 0.01 ? <circle cx={-120} cy={y0 - 200} r={f1(1000 + 2000 * fl)} fill="url(#c1FireG)" opacity={(0.6 * Math.min(1, fl)).toFixed(3)} /> : null}
      {YUMEN_FLASH.map((tf, j) => {
        const a = t - tf;
        if (a < 0 || a > 1.5) return null;
        return <circle key={j} cx={-120} cy={y0 - 200} r={f1(900 + 2300 * easeOutCubic(a / 1.5) * 1.5)} fill="none" stroke="#FFD27A" strokeWidth={60} opacity={(0.85 * (1 - a / 1.5) ** 2).toFixed(3)} />;
      })}
    </g>
  );
};
const yumenFlash = (t: number) => YUMEN_FLASH.reduce((s, tf) => s + (t >= tf ? Math.exp(-1.6 * (t - tf)) * clamp((t - tf) / 0.12) : 0), 0);

const Landmarks: React.FC<{v: View; t: number}> = ({v, t}) => (
  <g>
    {MARKS.map((m, i) => {
      const k = kP(v, m.p);
      const x = sxOf(v, m.X, k);
      if (x < -260 || x > W + 260) return null;
      return (
        <g key={i} transform={`translate(${f1(x)} ${f1(syOf(v, k))}) scale(${k.toFixed(5)})`}>
          {m.kind === 'pass' ? <Pass m={m} t={t} /> : <Beacon m={m} i={i} t={t} k={k} />}
        </g>
      );
    })}
  </g>
);

/** 烽火传信: at each step change the fire runs along the skyline from the lit landmark to the next beacon */
const flameY = (m: Mark) => (m.kind === 'pass' ? -m.hill - 860 : -m.hill - TOWER.h - 90);
/** screen position of landmark i's flame at time t (Finale's last relay leaves ⑥ from here) */
export const markFlameAt = (t: number, i: number) => {
  const v = landView(t);
  const m = MARKS[i];
  const k = kP(v, m.p);
  return {x: sxOf(v, m.X, k), y: syOf(v, k) + flameY(m) * k};
};
const RelayFire: React.FC<{v: View; t: number}> = ({v, t}) => {
  const els: React.ReactNode[] = [];
  STEP_AT.forEach((at, i) => {
    const t0 = at - RELAY.lead;
    const t1 = at + RELAY.arrive;
    if (t < t0 || t > t1 + 0.4) return;
    const pt = (m: Mark) => {
      const k = kP(v, m.p);
      return {x: sxOf(v, m.X, k), y: syOf(v, k) + flameY(m) * k};
    };
    const A = pt(MARKS[i]);
    const Z = pt(MARKS[i + 1]);
    if (Math.max(A.x, Z.x) < -50 || Math.min(A.x, Z.x) > W + 50) return;
    const dist = Math.hypot(Z.x - A.x, Z.y - A.y);
    const ctl = {x: (A.x + Z.x) / 2, y: Math.min(A.y, Z.y) - (26 + 0.12 * dist)};
    const P = (u: number) => ({x: (1 - u) * (1 - u) * A.x + 2 * (1 - u) * u * ctl.x + u * u * Z.x, y: (1 - u) * (1 - u) * A.y + 2 * (1 - u) * u * ctl.y + u * u * Z.y});
    const u = easeInOutSine(seg(t, t0, t1));
    const fade = 1 - seg(t, t1, t1 + 0.4);
    const head = P(u);
    const trail: React.ReactNode[] = [];
    const N = 16;
    for (let q = 0; q < N; q++) {
      const a = Math.max(0, u - 0.34 * (1 - q / N));
      const b = Math.max(0, u - 0.34 * (1 - (q + 1) / N));
      if (b <= a) continue;
      const pa = P(a);
      const pb = P(b);
      trail.push(<line key={q} x1={f1(pa.x)} y1={f1(pa.y)} x2={f1(pb.x)} y2={f1(pb.y)} stroke="#FFC77A" strokeWidth={(0.6 + 2.2 * (q / N)).toFixed(2)} strokeLinecap="round" opacity={(0.75 * (q / N) * fade).toFixed(3)} />);
    }
    els.push(
      <g key={i}>
        {trail}
        <circle cx={f1(head.x)} cy={f1(head.y)} r={18} fill="url(#c1FireG)" opacity={(0.95 * fade).toFixed(3)} />
        <circle cx={f1(head.x)} cy={f1(head.y)} r={2.6} fill="#FFF1C8" opacity={fade.toFixed(3)} />
      </g>,
    );
  });
  return <g>{els}</g>;
};

// ---------------------------------------------------------------- moonlit sand: perspective ripples + glints
const RIP = {dD: 0.055, slant: 0.09, lam: 190};
type Rip = {light: string; dark: string; w: number; o: number; D: number};
type Glint = {x: number; y: number; r: number; ph: number; f: number; D: number};
type Patch = {cx: number; cy: number; rx: number; ry: number; dark: boolean; o: number; D: number};
const sandField = (v: View) => {
  const rips: Rip[] = [];
  const glints: Glint[] = [];
  const patches: Patch[] = [];
  const kMin = Math.sqrt(3.2 / (v.Hc * RIP.dD));
  const Dfar = Math.min(1 / kMin + 1 - 1 / v.z, 30);
  const Dnear = depthAt(v, H + 14);
  if (!(Dfar > Dnear)) return {rips, glints, patches};
  const j0 = Math.floor((Dnear - RIP.slant * 6) / RIP.dD);
  const j1 = Math.ceil((Dfar + RIP.slant * 6) / RIP.dD);
  for (let j = j0; j <= j1; j++) {
    const ph = hash2(j, 17) * 6.28;
    const jit = (hash2(j, 5) - 0.5) * 0.35 * RIP.dD;
    const lam = RIP.lam * (0.7 + 0.6 * hash2(j, 9));
    let light = '';
    let dark = '';
    let pen = false;
    let sSum = 0;
    let n = 0;
    // walk across the screen; X from the row's mid depth
    const Dm = j * RIP.dD;
    if (Dm < Dnear - 0.3 || Dm > Dfar + 0.6) continue;
    const km = kD(v, Math.max(Dm, Dnear));
    const X0 = v.cx - 1000 / km;
    const X1 = v.cx + 1000 / km;
    const stepX = 11 / km;
    for (let X = Math.floor(X0 / stepX) * stepX; X <= X1; X += stepX) {
      const D0 = Dm + (RIP.slant * X) / LAND_L + jit;
      const D = D0 + 0.26 * RIP.dD * Math.sin(X / lam + ph + 0.9 * Math.sin(X / (lam * 3.1))) + 0.08 * RIP.dD * Math.sin(X / 41 + ph * 2);
      if (D < Dnear - 0.12 || D > Dfar) {
        pen = false;
        continue;
      }
      const k = kD(v, D);
      const sp = v.Hc * k * k * RIP.dD;
      const vis = vnoise2(X / 420 + j * 0.37, j * 0.23 + 0.5) > 0.45 && vnoise2(X / 2600 + 3.3, D * 0.6) > 0.3;
      if (!vis || sp < 3.2) {
        pen = false;
        continue;
      }
      const x = sxOf(v, X, k);
      const y = syOf(v, k);
      light += `${pen ? 'L' : 'M'} ${f1(x)} ${f1(y)} `;
      dark += `${pen ? 'L' : 'M'} ${f1(x)} ${f1(y + 0.9 + 0.09 * sp)} `;
      pen = true;
      sSum += sp;
      n++;
      if (hash2(Math.floor(X / 37), j) > 0.993) glints.push({x, y: y - 0.5, r: 0.45 + 0.8 * Math.sqrt(k), ph: hash2(j, Math.floor(X)) * 6.28, f: 0.7 + 2 * hash2(Math.floor(X), j), D});
    }
    if (!n) continue;
    const sp = sSum / n;
    const fade = clamp((sp - 3.2) / 24);
    rips.push({light, dark, w: clamp(0.45 + 0.05 * sp, 0.5, 1.9), o: 0.1 + 0.26 * fade, D: Dm});
  }
  // broad, low-frequency mottling (lighter / darker drifts) so the plain is not a flat card
  const cellX = 1100;
  const cellD = 0.42;
  for (let a = Math.floor(Dnear / cellD); a * cellD < Math.min(14, Dfar * 2.2); a++) {
    const Dc = (a + 0.5) * cellD;
    const k = kD(v, Dc);
    const xr = 1100 / k;
    for (let b = Math.floor((v.cx - xr) / cellX); b * cellX < v.cx + xr; b++) {
      const h = hash2(a * 31 + 7, b);
      if (h < 0.3) continue;
      const X = (b + hash2(b, a)) * cellX;
      const D = Dc + (hash2(a, b * 3) - 0.5) * cellD;
      const kk = kD(v, D);
      const R = 380 + 700 * hash2(b * 5, a);
      patches.push({cx: sxOf(v, X, kk), cy: syOf(v, kk), rx: R * kk, ry: (R / LAND_L) * v.Hc * kk * kk * 0.55, dark: h > 0.66, o: 0.5 + 0.5 * hash2(a, b), D});
    }
  }
  return {rips, glints, patches};
};

// ---------------------------------------------------------------- processing light → data grid
type Pool = {X: number; D: number; R: number; I: number; kind: 'scan' | 'lamp'};
const HOVER = 100; // px between a floating page and its ground footprint (S1, z = 1)
const pools = (v: View, t: number): Pool[] => {
  const out: Pool[] = [];
  // S1 解析: the scan light spills out of the hero page onto the sand below it
  const sI = seg(t, B.scanA - 0.25, B.scanA + 0.6) * (1 - seg(t, B.scanB + 0.5, B.scanB + 2.2));
  if (sI > 0.003) {
    const h = docXf(0, t);
    const sx = 960 + (h.x - v.cx) * v.z;
    const bot = 540 + (h.y + (DOCS[0].h / 2) * h.s - v.cy) * v.z;
    const ft = footAt(v, sx, bot + HOVER * v.z);
    const u = seg(t, B.scanA, B.scanB);
    out.push({X: ft.X, D: ft.D - 0.1, R: 300 + 60 * u, I: sI * (0.7 + 0.3 * u), kind: 'scan'});
  }
  // S3 抽取: the lantern (LLM) lights the sand in front of the cards it reads
  const L = lampState(t);
  if (L.mode === 'scan' && L.cone > 0.003) out.push({X: L.x, D: 0.985, R: 440, I: L.cone, kind: 'lamp'});
  return out;
};
const poolEllipse = (v: View, p: Pool) => {
  const k = kD(v, p.D);
  return {cx: sxOf(v, p.X, k), cy: syOf(v, k), rx: p.R * k, ry: (p.R / LAND_L) * v.Hc * k * k * 1.15};
};
const GRID = 150;
const gridLines = (v: View, ps: Pool[]) => {
  const out: string[] = [];
  const Dmin = depthAt(v, H + 20);
  ps.forEach((p) => {
    const r = p.R * 1.15;
    const dR = r / LAND_L;
    const Da = Math.max(Dmin, p.D - dR);
    const Db = p.D + dR * 1.4;
    for (let n = Math.ceil((p.X - r) / GRID); n * GRID <= p.X + r; n++) {
      const X = n * GRID;
      const ka = kD(v, Da);
      const kb = kD(v, Db);
      out.push(`M ${f1(sxOf(v, X, ka))} ${f1(syOf(v, ka))} L ${f1(sxOf(v, X, kb))} ${f1(syOf(v, kb))}`);
    }
    const gd = GRID / LAND_L;
    for (let m = Math.ceil(Da / gd); m * gd <= Db; m++) {
      const k = kD(v, m * gd);
      const y = syOf(v, k);
      out.push(`M ${f1(sxOf(v, p.X - r, k))} ${f1(y)} L ${f1(sxOf(v, p.X + r, k))} ${f1(y)}`);
    }
  });
  return out.join(' ');
};

// ---------------------------------------------------------------- shadows on the sand
const DocShadows: React.FC<{v: View; t: number}> = ({v, t}) => {
  if (t < B.xfA || t > 16.6) return null;
  const out: React.ReactNode[] = [];
  DOCS.forEach((d, i) => {
    const xf = docXf(i, t);
    if (xf.o <= 0.01) return;
    const sx = 960 + (xf.x - v.cx) * v.z;
    const ws = d.w * xf.s * v.z;
    const bot = 540 + (xf.y + (d.h / 2) * xf.s - v.cy) * v.z;
    if (bot < v.hy + 170) return; // pages high in the sky: footprint too far away to read
    const yf = bot + HOVER * xf.s * v.z * 0.7;
    if (yf > H + 40) return;
    const ft = footAt(v, sx, yf);
    const rx = ws * 0.5 * clamp(ft.k / v.z, 0.55, 1.05);
    const ry = Math.max(5, (rx / LAND_L) * v.Hc * ft.k * 0.9);
    const o = 0.8 * Math.pow(xf.o, 0.55);
    out.push(<ellipse key={i} cx={f1(sx - ws * 0.15)} cy={f1(yf - ry * 0.4)} rx={f1(rx)} ry={f1(ry)} fill="url(#c1ShadowG)" opacity={o.toFixed(3)} />);
  });
  return <g>{out}</g>;
};
const cardLift = (i: number, t: number) => {
  const st = rowState(i, t);
  const grounded = clamp(1 - Math.abs(st.y - ROW_CARD.y) / 26) * clamp(1 - Math.abs(st.s - 1) * 8);
  return {st, g: grounded, o: st.o * st.dim};
};
const CardShadows: React.FC<{v: View; t: number}> = ({v, t}) => {
  if (t < 18.9 || t > B.outA + 1.2) return null;
  return (
    <g>
      {ROW.map((_, i) => {
        const {st, g, o} = cardLift(i, t);
        if (o * g <= 0.01) return null;
        const sx = 960 + (st.x - v.cx) * v.z;
        const w = ROW_CARD.w * v.z;
        // contact shadow + the card's moon shadow falling left/back
        return (
          <g key={i} opacity={(o * g).toFixed(3)}>
            <ellipse cx={f1(sx - w * 0.06)} cy={f1(v.gy - 3 * v.z)} rx={f1(w * 0.62)} ry={f1(13 * v.z)} fill="url(#c1ShadowG)" opacity={0.9} />
            <path d={`M ${f1(sx - w / 2)} ${f1(v.gy)} L ${f1(sx - w / 2 - 34 * v.z)} ${f1(v.gy - 16 * v.z)} L ${f1(sx + w / 2 - 40 * v.z)} ${f1(v.gy - 16 * v.z)} L ${f1(sx + w / 2)} ${f1(v.gy)} Z`} fill="#05040F" opacity={0.35} />
          </g>
        );
      })}
    </g>
  );
};

/** sand drifted against the foot of each standing card (drawn in the World, in front of the cards) */
export const CardMounds: React.FC<{t: number}> = ({t}) => {
  if (t < 18.9 || t > B.outA + 1.2) return null;
  const L = lampState(t);
  const v = landView(t);
  const base = groundCol(1);
  return (
    <g>
      {ROW.map((_, i) => {
        const {st, g, o} = cardLift(i, t);
        if (o * g <= 0.01) return null;
        const x = st.x;
        const w = ROW_CARD.w / 2;
        const y = GROUND_Y;
        const r = rng(91 + i * 7);
        const a = 8 + 5 * r();
        const b = 7 + 5 * r();
        const warm = L.mode === 'scan' ? L.cone * Math.exp(-(((x - L.x) / 300) ** 2)) : 0;
        const pk = -w * 0.45 + w * 0.9 * r(); // where the drift is highest
        const xa = x - w - 30 - 20 * r();
        const xb = x + w + 30 + 24 * r();
        const top = `M ${f1(xa)} ${y + 4} C ${f1(xa + 30)} ${f1(y + 1)} ${f1(x + pk - w * 0.55)} ${f1(y - a)} ${f1(x + pk)} ${f1(y - a)} C ${f1(x + pk + w * 0.5)} ${f1(y - a)} ${f1(x + w * 0.7)} ${f1(y - b * 0.55)} ${f1(xb)} ${y + 4}`;
        const lit = `M ${f1(x + pk)} ${f1(y - a)} C ${f1(x + pk + w * 0.5)} ${f1(y - a)} ${f1(x + w * 0.7)} ${f1(y - b * 0.55)} ${f1(x + w + 14)} ${f1(y)}`;
        const gid = `c1Mound${i}`;
        return (
          <g key={i} opacity={(o * g).toFixed(3)}>
            <defs>
              <linearGradient id={gid} x1={0} y1={0} x2={0} y2={1}>
                <stop offset={0} stopColor={mixColor(mixColor(base, '#2E2970', 0.75), '#6A4A40', warm * 0.7)} />
                <stop offset={0.6} stopColor={mixColor(base, '#3A2A36', warm * 0.5)} />
                <stop offset={1} stopColor={base} stopOpacity={0} />
              </linearGradient>
            </defs>
            <path d={`${top} L ${f1(xb)} ${y + 16} L ${f1(xa)} ${y + 16} Z`} fill={`url(#${gid})`} />
            <path d={lit} stroke={warm > 0.05 ? mixColor('#8E88E0', '#FFD08A', warm) : '#8E88E0'} strokeWidth={1.2} fill="none" opacity={(0.45 + 0.4 * warm).toFixed(3)} strokeLinecap="round" />
          </g>
        );
      })}
    </g>
  );
};

// ---------------------------------------------------------------- the land (screen space, behind the World)
export const Land: React.FC<{t: number}> = ({t}) => {
  const v = landView(t);
  const {hy} = v;
  const field = sandField(v);
  const Dsplit = 1 / P_MID2;
  const ps = pools(v, t);
  const grid = ps.length ? gridLines(v, ps) : '';
  // ground base gradient (by depth)
  const offs = [0, 0.012, 0.03, 0.06, 0.1, 0.16, 0.24, 0.36, 0.52, 0.72, 1];
  const stops = offs.map((o) => groundCol(o === 0 ? 40 : depthAt(v, hy + o * (H - hy))));
  const tw = (g: Glint) => 0.18 + 0.82 * Math.pow(Math.max(0, Math.sin(t * g.f + g.ph)), 10);
  const ripFar = field.rips.filter((r) => r.D > Dsplit);
  const ripNear = field.rips.filter((r) => r.D <= Dsplit);
  return (
    <g>
      <defs>
        <clipPath id="c1GdClip" clipPathUnits="userSpaceOnUse">
          <rect x={-6000} y={-6000} width={12000} height={6000} />
        </clipPath>
        <MoteDefs />
        <DustDefs />
        <linearGradient id="c1GroundG" x1={0} y1={f1(hy)} x2={0} y2={H} gradientUnits="userSpaceOnUse">
          {offs.map((o, i) => (
            <stop key={i} offset={o} stopColor={stops[i]} />
          ))}
        </linearGradient>
        <radialGradient id="c1Far1G" cx={960} cy={f1(hy)} r={1250} gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor="#3A2F82" />
          <stop offset={0.55} stopColor="#2A2368" />
          <stop offset={1} stopColor="#1C1850" />
        </radialGradient>
        <radialGradient id="c1Far2G" cx={960} cy={f1(hy)} r={1250} gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor="#2F2672" />
          <stop offset={0.55} stopColor="#221C5A" />
          <stop offset={1} stopColor="#181447" />
        </radialGradient>
        <linearGradient id="c1HillG" x1={0} y1={0} x2={0} y2={1}>
          <stop offset={0} stopColor="#1D1850" />
          <stop offset={1} stopColor="#221C58" />
        </linearGradient>
        <linearGradient id="c1HazeG" x1={0} y1={0} x2={0} y2={1}>
          <stop offset={0} stopColor="#6E5DC8" stopOpacity={0} />
          <stop offset={0.42} stopColor="#6E5DC8" stopOpacity={0.2} />
          <stop offset={1} stopColor="#6E5DC8" stopOpacity={0} />
        </linearGradient>
        <radialGradient id="c1GroundGlow">
          <stop offset={0} stopColor="#7A5CD6" stopOpacity={0.2} />
          <stop offset={1} stopColor="#7A5CD6" stopOpacity={0} />
        </radialGradient>
        <radialGradient id="c1FireG">
          <stop offset={0} stopColor="#FFE9B0" stopOpacity={1} />
          <stop offset={0.25} stopColor="#FFB45C" stopOpacity={0.55} />
          <stop offset={0.6} stopColor="#FF8A3A" stopOpacity={0.14} />
          <stop offset={1} stopColor="#FF7A30" stopOpacity={0} />
        </radialGradient>
        <linearGradient id="c1SmokeG" x1={0} y1={1} x2={0} y2={0}>
          <stop offset={0} stopColor="#E0A07A" stopOpacity={0.3} />
          <stop offset={0.3} stopColor="#9C8FC2" stopOpacity={0.12} />
          <stop offset={1} stopColor="#8A86C4" stopOpacity={0} />
        </linearGradient>
        <radialGradient id="c1ShadowG">
          <stop offset={0} stopColor="#03020C" stopOpacity={0.85} />
          <stop offset={0.55} stopColor="#03020C" stopOpacity={0.45} />
          <stop offset={1} stopColor="#03020C" stopOpacity={0} />
        </radialGradient>
        <radialGradient id="c1PoolG">
          <stop offset={0} stopColor={WARM} stopOpacity={0.3} />
          <stop offset={0.5} stopColor={WARM} stopOpacity={0.13} />
          <stop offset={1} stopColor={WARM} stopOpacity={0} />
        </radialGradient>
        <radialGradient id="c1PoolMaskG">
          <stop offset={0} stopColor="#fff" stopOpacity={1} />
          <stop offset={0.5} stopColor="#fff" stopOpacity={0.55} />
          <stop offset={1} stopColor="#fff" stopOpacity={0} />
        </radialGradient>
        <mask id="c1LitMask" maskUnits="userSpaceOnUse" x={0} y={0} width={W} height={H}>
          <rect x={0} y={0} width={W} height={H} fill="#000" />
          {ps.map((p, i) => {
            const e = poolEllipse(v, p);
            return <ellipse key={i} cx={f1(e.cx)} cy={f1(e.cy)} rx={f1(e.rx)} ry={f1(e.ry)} fill="url(#c1PoolMaskG)" opacity={p.I.toFixed(3)} />;
          })}
        </mask>
        <g id="c1RipFar">
          {ripFar.map((r, i) => (
            <path key={i} d={r.light} strokeWidth={r.w.toFixed(2)} strokeOpacity={r.o.toFixed(3)} fill="none" />
          ))}
        </g>
        <g id="c1RipNear">
          {ripNear.map((r, i) => (
            <path key={i} d={r.light} strokeWidth={r.w.toFixed(2)} strokeOpacity={r.o.toFixed(3)} fill="none" />
          ))}
        </g>
        <radialGradient id="c1PatchL">
          <stop offset={0} stopColor="#6A63BE" stopOpacity={0.1} />
          <stop offset={1} stopColor="#6A63BE" stopOpacity={0} />
        </radialGradient>
        <radialGradient id="c1PatchD">
          <stop offset={0} stopColor="#07061A" stopOpacity={0.22} />
          <stop offset={1} stopColor="#07061A" stopOpacity={0} />
        </radialGradient>
      </defs>
      {/* ground + far ranges */}
      <rect x={0} y={f1(hy)} width={W} height={f1(H - hy)} fill="url(#c1GroundG)" />
      <ellipse cx={960} cy={f1(hy + 4)} rx={1200} ry={80} fill="url(#c1GroundGlow)" />
      <FarRidge v={v} p={P_FAR1} s={FAR1} grad="c1Far1G" rim="#A99EF0" rimO={0.16} />
      <FarRidge v={v} p={P_FAR2} s={FAR2} grad="c1Far2G" rim="#A99EF0" rimO={0.2} />
      <Landmarks v={v} t={t} />
      <rect x={0} y={f1(hy - 34)} width={W} height={86} fill="url(#c1HazeG)" />
      <RelayFire v={v} t={t} />
      {/* mid dunes, sand ripples, the buried corpus (interleaved by depth) */}
      <GroundDocs v={v} t={t} dMin={1 / P_MID1} dMax={99} />
      <DuneLayer v={v} p={P_MID1} s={MID1} x0={-10000} x1={16000} id="c1m1" hTop={380} look={{top: '#211C52', litT: '#37317C', litB: '#2A2463', rim: '#8079CF', rimO: 0.28, slip: '#16123E'}} />
      <Streamers v={v} t={t} s={MID1} p={P_MID1} scale={2.1} id="c1StrG1" color="#A9A2EA" />
      {field.patches.filter((p) => p.D > Dsplit).map((p, i) => (
        <ellipse key={i} cx={f1(p.cx)} cy={f1(p.cy)} rx={f1(p.rx)} ry={f1(p.ry)} fill={p.dark ? 'url(#c1PatchD)' : 'url(#c1PatchL)'} opacity={p.o.toFixed(3)} />
      ))}
      <g>
        {ripFar.map((r, i) => (
          <path key={i} d={r.dark} stroke="#0A0826" strokeWidth={(r.w * 1.3).toFixed(2)} fill="none" opacity={(r.o * 1.25).toFixed(3)} />
        ))}
      </g>
      <use href="#c1RipFar" stroke="#7C76C6" />
      <GroundDocs v={v} t={t} dMin={Dsplit} dMax={1 / P_MID1} />
      <DuneLayer v={v} p={P_MID2} s={MID2} x0={-6500} x1={12500} id="c1m2" hTop={320} look={{top: '#1C1849', litT: '#342E79', litB: '#25205A', rim: '#8A83DA', rimO: 0.32, slip: '#110E33'}} />
      <Streamers v={v} t={t} s={MID2} p={P_MID2} scale={1.9} id="c1StrG2" color="#B3ACF0" />
      <Caravan v={v} t={t} s={MID2} p={P_MID2} />
      {field.patches.filter((p) => p.D <= Dsplit).map((p, i) => (
        <ellipse key={i} cx={f1(p.cx)} cy={f1(p.cy)} rx={f1(p.rx)} ry={f1(p.ry)} fill={p.dark ? 'url(#c1PatchD)' : 'url(#c1PatchL)'} opacity={p.o.toFixed(3)} />
      ))}
      <g>
        {ripNear.map((r, i) => (
          <path key={i} d={r.dark} stroke="#0A0826" strokeWidth={(r.w * 1.3).toFixed(2)} fill="none" opacity={(r.o * 1.25).toFixed(3)} />
        ))}
      </g>
      <use href="#c1RipNear" stroke="#7C76C6" />
      <Tracks v={v} />
      <GroundThorns v={v} t={t} />
      <GroundDocs v={v} t={t} dMin={-99} dMax={Dsplit} />
      {field.glints.map((g, i) => (
        <circle key={i} cx={f1(g.x)} cy={f1(g.y)} r={g.r.toFixed(2)} fill="#DCD8FF" opacity={(tw(g) * 0.6).toFixed(3)} />
      ))}
      {/* processing light: warm pool, warm-lit ripples, the data grid surfacing */}
      {ps.map((p, i) => {
        const e = poolEllipse(v, p);
        return <ellipse key={i} cx={f1(e.cx)} cy={f1(e.cy)} rx={f1(e.rx * 1.08)} ry={f1(e.ry * 1.08)} fill="url(#c1PoolG)" opacity={p.I.toFixed(3)} />;
      })}
      {ps.length ? (
        <g mask="url(#c1LitMask)">
          <use href="#c1RipNear" stroke="#FFD9A0" opacity={0.9} />
          <use href="#c1RipFar" stroke="#FFD9A0" opacity={0.9} />
          <path d={grid} stroke="#FFD49A" strokeWidth={1.1} fill="none" opacity={0.55} />
          {field.glints.map((g, i) => (
            <circle key={i} cx={f1(g.x)} cy={f1(g.y)} r={(g.r * 1.3).toFixed(2)} fill="#FFF0CC" opacity={(0.4 + 0.6 * tw(g)).toFixed(3)} />
          ))}
        </g>
      ) : null}
      {ps.map((p, i) => (p.kind === 'scan' ? <Motes key={`m${i}`} e={poolEllipse(v, p)} I={p.I} k={kD(v, p.D)} t={t} seed={71} /> : null))}
      <DocShadows v={v} t={t} />
      <MainDust v={v} t={t} />
      <CardShadows v={v} t={t} />
      <EntityShadows v={v} t={t} />
      <Ripple v={v} t={t} />
      <NearDunes v={v} t={t} />
      <GroundDrift v={v} t={t} />
    </g>
  );
};

// ---------------------------------------------------------------- foreground (scene-scoped, in front of the World)
const Slips: React.FC<{x: number; y: number; s: number; rot: number}> = ({x, y, s, rot}) => {
  // a bundle of 木简, splayed open and half-buried in the sand; one slip has slid out
  const SL = [
    {a: -21, L: 118},
    {a: -12, L: 142},
    {a: -4, L: 150},
    {a: 5, L: 136},
    {a: 15, L: 124},
  ];
  return (
    <g transform={`translate(${f1(x)} ${f1(y)}) rotate(${rot}) scale(${s})`}>
      <g transform="translate(64 6) rotate(-78)">
        <rect x={-6} y={-120} width={12} height={120} rx={1.5} fill="#2A2340" />
        <rect x={3} y={-120} width={3} height={120} fill="#7C70A6" opacity={0.5} />
      </g>
      {SL.map((q, i) => (
        <g key={i} transform={`rotate(${q.a})`}>
          <rect x={-6.5} y={-q.L} width={13} height={q.L + 34} rx={1.6} fill={i % 2 ? '#2E2644' : '#29223E'} />
          <rect x={3.2} y={-q.L} width={3.2} height={q.L + 34} fill="#7E72A8" opacity={0.55} />
          {[0, 1, 2, 3, 4].map((m) => (
            <rect key={m} x={-3} y={-q.L + 14 + m * 21} width={6} height={7 + ((m + i) % 3) * 2.5} rx={1} fill="#0E0A1E" opacity={0.7} />
          ))}
        </g>
      ))}
      <path d="M -46 -54 Q 0 -44 46 -56" stroke="#140F26" strokeWidth={3.4} fill="none" />
      <path d="M -46 -55 Q 0 -45 46 -57" stroke="#9688B4" strokeWidth={0.9} fill="none" opacity={0.5} />
    </g>
  );
};
const Lip: React.FC<{d: string; rim: string}> = ({d, rim}) => (
  <g>
    <path d={d} fill="url(#c1LipG)" />
    <path d={rim} stroke="#6A63C2" strokeWidth={1.6} fill="none" opacity={0.42} strokeLinecap="round" />
  </g>
);
const FORE = [
  {
    // S1 · 解析
    a: 1.9, b: 2.7, c: 13.1, d: 13.9, ref: {x: 960, y: 540},
    el: (t: number) => (
      <g>
        <Camelthorn x={118} y={958} s={1.15} seed={7} sway={swayAt(t, 0.3)} />
        <Lip d="M -30 1090 L -30 962 C 40 944 120 938 205 950 C 290 962 370 996 470 1090 Z" rim="M 120 940 C 210 948 300 966 380 1006" />
        <Slips x={1745} y={1012} s={0.95} rot={-14} />
        <Lip d="M 1500 1090 C 1580 1030 1660 1000 1760 994 C 1830 990 1890 994 1950 1002 L 1950 1090 Z" rim="M 1640 1012 C 1700 998 1760 993 1830 993" />
        <Camelthorn x={1890} y={1000} s={0.75} seed={19} sway={swayAt(t, 2.1)} />
      </g>
    ),
  },
  {
    // S3 · 抽取
    a: 19.6, b: 20.4, c: 27.2, d: 28.4, ref: {x: 3610, y: 640},
    el: (t: number) => (
      <g>
        <Slips x={92} y={1030} s={0.9} rot={12} />
        <Lip d="M -30 1090 L -30 1004 C 40 990 110 986 190 996 C 260 1006 320 1030 390 1090 Z" rim="M 90 988 C 170 990 240 1004 300 1030" />
        <Lip d="M 1540 1090 C 1620 1040 1700 1012 1790 1004 C 1850 999 1900 1000 1950 1006 L 1950 1090 Z" rim="M 1680 1020 C 1740 1008 1800 1002 1870 1001" />
        <Camelthorn x={1800} y={1008} s={1.05} seed={31} sway={swayAt(t, 4.2)} />
      </g>
    ),
  },
];
export const LandFore: React.FC<{t: number}> = ({t}) => {
  const c = cam(t);
  const v = landView(t);
  const lampPools = pools(v, t).filter((p) => p.kind === 'lamp');
  return (
    <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0}}>
      <defs>
        <linearGradient id="c1LipG" x1={0} y1={0} x2={0} y2={1}>
          <stop offset={0} stopColor="#0D0C22" />
          <stop offset={1} stopColor="#070612" />
        </linearGradient>
        <MoteDefs />
        <filter id="c1FgBlur" x="-5%" y="-5%" width="110%" height="110%">
          <feGaussianBlur stdDeviation={1.3} />
        </filter>
      </defs>
      {FORE.map((f, i) => {
        const o = seg(t, f.a, f.b) * (1 - seg(t, f.c, f.d));
        if (o <= 0.004) return null;
        const dx = -(c.x - f.ref.x) * 1.35;
        const dy = -(c.y - f.ref.y) * 1.35;
        return (
          <g key={i} opacity={o.toFixed(3)} transform={`translate(${f1(dx)} ${f1(dy)})`} filter="url(#c1FgBlur)">
            {f.el(t)}
          </g>
        );
      })}
      {/* warm sand rising in the lantern's light, in front of the cards it reads */}
      {lampPools.map((p, i) => (
        <Motes key={i} e={poolEllipse(v, p)} I={p.I} k={kD(v, p.D)} t={t} seed={93} n={10} rise={1.3} />
      ))}
    </svg>
  );
};
