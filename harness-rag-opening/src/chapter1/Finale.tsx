/**
 * S6 收尾 (screen part) — every page becomes a point of light and settles into a window
 * of the cave-library cliff (藏经洞): 把知识，安放到可以被找到的地方。
 */
import React from 'react';
import {AbsoluteFill} from 'remotion';
import {lerp, rng} from '../lib/math';
import {C, MONO, SERIF, eio, f1, seg} from './kit';
import {B, cam} from './model';
import {CONST, FLYERS, flyStart} from './Wiki';
import {WIKI_PAGE} from './data';

export const WINDOWS = (() => {
  const r = rng(808);
  const rows = [
    {y: 716, n: 9, x0: 380, x1: 1540},
    {y: 826, n: 11, x0: 280, x1: 1640},
    {y: 940, n: 10, x0: 210, x1: 1710},
  ];
  const out: {x: number; y: number; w: number; h: number}[] = [];
  rows.forEach((row, ri) => {
    for (let i = 0; i < row.n; i++) {
      const w = 34 + r() * 18 + (ri === 1 ? 4 : 0);
      out.push({x: lerp(row.x0, row.x1, i / (row.n - 1)) + (r() - 0.5) * 34, y: row.y + (r() - 0.5) * 14, w, h: w * 1.3 + r() * 8});
    }
  });
  return out;
})();
const CLIFF = (() => {
  const r = rng(99);
  const pts: string[] = [];
  for (let i = 0; i <= 48; i++) {
    const x = (i / 48) * 1920;
    const edge = Math.min(1, Math.min(x, 1920 - x) / 260);
    const y = 640 - 30 * edge + 16 * Math.sin(x * 0.0042 + 1) + 9 * Math.sin(x * 0.013) + (r() - 0.5) * 10 + (1 - edge) * 40;
    pts.push(`${f1(x)} ${f1(y)}`);
  }
  return `M 0 1080 L ${pts.join(' L ')} L 1920 1080 Z`;
})();
const arch = (x: number, y: number, w: number, h: number) => {
  const r = w / 2;
  return `M ${f1(x - r)} ${f1(y + h / 2)} L ${f1(x - r)} ${f1(y - h / 2 + r)} A ${f1(r)} ${f1(r)} 0 0 1 ${f1(x + r)} ${f1(y - h / 2 + r)} L ${f1(x + r)} ${f1(y + h / 2)} Z`;
};
/** flyer f → window: pair by horizontal order so the paths stay calm */
export const ASSIGN = (() => {
  const xs = FLYERS.map((i) => (i < 0 ? WIKI_PAGE.x + WIKI_PAGE.w / 2 : CONST[i].x));
  const fo = FLYERS.map((_, f) => f).sort((a, b) => xs[a] - xs[b]);
  const wo = WINDOWS.map((_, w) => w).sort((a, b) => WINDOWS[a].x - WINDOWS[b].x);
  const out: number[] = [];
  fo.forEach((f, k) => (out[f] = wo[k]));
  return out;
})();

export const Finale: React.FC<{t: number}> = ({t}) => {
  if (t < B.caveA - 0.3) return null;
  const c = cam(t);
  const app = eio(seg(t, B.caveA - 0.2, B.caveA + 0.7));
  const titleO = eio(seg(t, B.titleA, B.titleA + 0.9));
  const lit: number[] = WINDOWS.map(() => 0);
  const flyers = FLYERS.map((i, f) => {
    const w = WINDOWS[ASSIGN[f]];
    const s = flyStart(f);
    const u = eio(seg(t, s, s + 0.8));
    lit[ASSIGN[f]] = seg(t, s + 0.75, s + 1.0);
    if (u <= 0 || u >= 1) return null;
    const P = i < 0 ? {x: WIKI_PAGE.x + WIKI_PAGE.w / 2, y: WIKI_PAGE.y + WIKI_PAGE.h / 2} : CONST[i];
    const p0 = {x: 960 + (P.x - c.x) * c.z, y: 540 + (P.y - c.y) * c.z};
    const ctl = {x: lerp(p0.x, w.x, 0.5), y: Math.min(p0.y, w.y) - 140};
    const at = (v: number) => ({x: (1 - v) * (1 - v) * p0.x + 2 * (1 - v) * v * ctl.x + v * v * w.x, y: (1 - v) * (1 - v) * p0.y + 2 * (1 - v) * v * ctl.y + v * v * w.y});
    const p = at(u);
    const q = at(Math.max(0, u - 0.1));
    return (
      <g key={f}>
        <line x1={f1(q.x)} y1={f1(q.y)} x2={f1(p.x)} y2={f1(p.y)} stroke={C.goldL} strokeWidth={2.2} strokeLinecap="round" opacity={0.55} />
        <circle cx={f1(p.x)} cy={f1(p.y)} r={18} fill="url(#c1FlyGlow)" />
        <circle cx={f1(p.x)} cy={f1(p.y)} r={3.6} fill="#FFF6DE" />
      </g>
    );
  });
  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <svg width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0}}>
        <defs>
          <linearGradient id="c1Cliff" x1={0} y1={0} x2={0} y2={1}>
            <stop offset={0} stopColor="#2A2160" />
            <stop offset={0.35} stopColor="#1A1446" />
            <stop offset={1} stopColor="#0B0922" />
          </linearGradient>
          <radialGradient id="c1WinGlow">
            <stop offset={0} stopColor="#FFC46B" stopOpacity={0.55} />
            <stop offset={1} stopColor="#FFC46B" stopOpacity={0} />
          </radialGradient>
          <linearGradient id="c1WinFill" x1={0} y1={0} x2={0} y2={1}>
            <stop offset={0} stopColor="#FFE6B0" />
            <stop offset={1} stopColor="#E8913A" />
          </linearGradient>
          <radialGradient id="c1FlyGlow">
            <stop offset={0} stopColor="#FFE0A6" stopOpacity={0.9} />
            <stop offset={1} stopColor="#FFC46B" stopOpacity={0} />
          </radialGradient>
        </defs>
        <g opacity={app.toFixed(3)} transform={`translate(0 ${f1((1 - app) * 60)})`}>
          <ellipse cx={960} cy={650} rx={1100} ry={130} fill="url(#c1WinGlow)" opacity={0.35} />
          <path d={CLIFF} fill="url(#c1Cliff)" />
          <path d={CLIFF} fill="none" stroke="#5A4FB0" strokeWidth={2} opacity={0.6} />
          {[0, 1, 2].map((ri) => (
            <path key={ri} d={`M 120 ${[752, 862, 978][ri]} Q 960 ${[742, 870, 968][ri]} 1800 ${[756, 860, 982][ri]}`} fill="none" stroke="#3A3180" strokeWidth={2} opacity={0.7} />
          ))}
          {WINDOWS.map((w, i) => (
            <g key={i}>
              <path d={arch(w.x, w.y, w.w, w.h)} fill="#08061A" stroke="#4A3F9A" strokeWidth={1.2} />
              {lit[i] > 0 ? (
                <g opacity={lit[i].toFixed(3)}>
                  <circle cx={f1(w.x)} cy={f1(w.y)} r={f1(w.w * 1.7)} fill="url(#c1WinGlow)" />
                  <path d={arch(w.x, w.y, w.w - 6, w.h - 6)} fill="url(#c1WinFill)" opacity={0.92} />
                </g>
              ) : null}
            </g>
          ))}
        </g>
        {flyers}
        {titleO > 0.004 ? (
          <g opacity={titleO.toFixed(3)} transform={`translate(0 ${f1((1 - titleO) * 16)})`}>
            <text x={960} y={318} fontSize={58} fontWeight={700} fill={C.cream} textAnchor="middle" letterSpacing="0.06em" fontFamily={SERIF}>把知识，安放到可以被找到的地方。</text>
            <text x={960} y={382} fontSize={18} fill={C.gold} textAnchor="middle" letterSpacing="0.42em" fontFamily={MONO}>CHAPTER 01 · 入库流程</text>
          </g>
        ) : null}
      </svg>
    </AbsoluteFill>
  );
};
