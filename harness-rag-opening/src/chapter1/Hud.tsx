/**
 * Screen-space overlays: pipeline rail (where are we), step caption, metric chip, legend, subtitles.
 */
import React from 'react';
import {AbsoluteFill} from 'remotion';
import {lerp} from '../lib/math';
import {C, MONO, SANS, SERIF, eio, f1, seg, starPath, tw, win} from './kit';
import {B, STEP_AT} from './model';

const NODES = ['文档', '解析', '切片', '抽取', '归一', 'Wiki'];
const NX = (i: number) => 640 + 128 * i;
const RAIL_Y = 80;
const ACTS = [
  {a: 0, b: 2, label: '① 文档 → 切片'},
  {a: 3, b: 4, label: '② 切片 → 实体'},
  {a: 5, b: 5, label: '③ 实体 → Wiki'},
];
const SCENES = [
  {at: STEP_AT[0], step: 1, en: 'STEP 02 · PARSE', zh: '解析', d: '认出标题、段落、表格、图片，还原文档结构'},
  {at: B.s1End, step: 2, en: 'STEP 03 · CHUNK', zh: '切片', d: '沿着结构的边界切开，每片带着标题路径'},
  {at: B.s2End, step: 3, en: 'STEP 04 · EXTRACT', zh: '抽取', d: '大模型逐片阅读，找出人物、地点、作品'},
  {at: B.s3End, step: 4, en: 'STEP 05 · MERGE', zh: '归一', d: '同一个东西的不同叫法，合并成一个实体'},
  {at: B.s4End, step: 5, en: 'STEP 06 · WIKI', zh: 'Wiki', d: '汇总实体关联的切片，写成可追溯的一页'},
];
export const SUBS: {a: number; b: number; text: string}[] = [
  {a: 10.2, b: 12.9, text: '不管原来长什么样，出来都是同一种结构'},
  {a: 14.4, b: 16.6, text: '每个切片都记得自己在文档里的位置'},
  {a: 18.8, b: 20.9, text: '结构的边界，就是切片的边界'},
  {a: 28.6, b: 30.9, text: '一个切片 → 多个实体；每条线，都记着出处'},
  {a: 31.4, b: 33.8, text: '不同切片里，同一个实体有不同的叫法'},
  {a: B.aliasB + 0.5, b: B.aliasB + 3.3, text: '合并成一个实体，它连着所有提到它的切片'},
  {a: B.ringA + 0.4, b: B.ringA + 2.9, text: '把这个实体关联的所有切片拿出来'},
  {a: B.typeA + 0.4, b: B.typeB - 0.2, text: '大模型读完这些切片，写成一页 Wiki'},
  {a: B.provA + 0.1, b: B.s5End - 0.1, text: '每一句都有出处，可以追溯到原文切片'},
];
/** placeholder corpus numbers (示意) */
const METRICS: {a: number; b: number; label: string; from: number; to: number; ca: number; cb: number}[] = [
  {a: 2.4, b: B.s1End, label: '文档', from: 0, to: 120, ca: 2.6, cb: 12.0},
  {a: B.s1End, b: B.s2End, label: '切片', from: 0, to: 3460, ca: 15.2, cb: 20.0},
  {a: B.s2End, b: B.s3End, label: '实体提及', from: 0, to: 9812, ca: 21.6, cb: 29.0},
  {a: B.s3End, b: B.s4End, label: '实体（合并后）', from: 9812, to: 2145, ca: B.sameA, cb: B.bgB + 0.5},
  {a: B.s4End, b: B.s5End + 0.4, label: 'Wiki 页', from: 0, to: 2145, ca: B.typeA - 0.1, cb: B.s5End - 1},
];
const fmt = (v: number) => Math.round(v).toLocaleString('en-US');

const stepAt = (t: number) => {
  let s = 0;
  for (const sc of SCENES) if (t >= sc.at) s = sc.step;
  return t >= B.outA ? 6 : s;
};

export const Hud: React.FC<{t: number}> = ({t}) => {
  const hudO = seg(t, 1.9, 2.6) * (1 - seg(t, B.outA + 0.3, B.outA + 1.2));
  // smooth progress along the rail
  const prog = SCENES.reduce((p, sc) => p + eio(seg(t, sc.at - 0.2, sc.at + 0.5)), 0) + eio(seg(t, B.outA - 0.2, B.outA + 0.5)) * 0;
  const step = stepAt(t);
  const actOf = (i: number) => ACTS.findIndex((a) => i >= a.a && i <= a.b);
  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <svg width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0}}>
        <defs>
          <linearGradient id="c1SubBand" x1={0} y1={0} x2={0} y2={1}>
            <stop offset={0} stopColor="#05040C" stopOpacity={0} />
            <stop offset={1} stopColor="#05040C" stopOpacity={0.62} />
          </linearGradient>
          <linearGradient id="c1TopBand" x1={0} y1={0} x2={0} y2={1}>
            <stop offset={0} stopColor="#05040C" stopOpacity={0.55} />
            <stop offset={1} stopColor="#05040C" stopOpacity={0} />
          </linearGradient>
        </defs>
        {hudO > 0.004 ? (
          <g opacity={hudO.toFixed(3)}>
            <rect x={0} y={0} width={1920} height={150} fill="url(#c1TopBand)" />
            <text x={64} y={86} fontSize={15} letterSpacing="0.3em" fill={C.gold} fontFamily={MONO}>CHAPTER 01</text>
            <text x={64 + tw('CHAPTER 01', 15, 400, MONO) + 15 * 0.3 * 10 + 14} y={87} fontSize={17} fill={C.cream} fontFamily={SANS} letterSpacing="0.12em">入库流程</text>
            {/* acts */}
            {ACTS.map((a, i) => {
              const on = actOf(Math.min(step, 5)) === i && step < 6;
              const x0 = NX(a.a) - 30;
              const x1 = NX(a.b) + 30;
              return (
                <g key={i} opacity={on ? 1 : 0.55}>
                  <path d={`M ${x0} 52 L ${x0} 47 L ${x1} 47 L ${x1} 52`} fill="none" stroke={on ? C.gold : C.line} strokeWidth={1.2} />
                  <text x={(x0 + x1) / 2} y={38} fontSize={13} fill={on ? C.goldL : C.dim} textAnchor="middle" fontFamily={SANS}>{a.label}</text>
                </g>
              );
            })}
            {/* rail */}
            <line x1={NX(0)} x2={NX(5)} y1={RAIL_Y} y2={RAIL_Y} stroke={C.line} strokeWidth={2} />
            <line x1={NX(0)} x2={f1(lerp(NX(0), NX(5), Math.min(prog, 5) / 5))} y1={RAIL_Y} y2={RAIL_Y} stroke={C.gold} strokeWidth={2.5} />
            {NODES.map((n, i) => {
              const done = i < step;
              const act = i === step;
              const pulse = act ? 0.5 + 0.5 * Math.sin(t * 4) : 0;
              return (
                <g key={i}>
                  {act ? <circle cx={NX(i)} cy={RAIL_Y} r={f1(13 + 4 * pulse)} fill="none" stroke={C.gold} strokeWidth={1.2} opacity={0.6 - 0.3 * pulse} /> : null}
                  <circle cx={NX(i)} cy={RAIL_Y} r={act ? 8 : 6} fill={done || act ? C.gold : '#14103A'} stroke={done || act ? C.gold : C.line} strokeWidth={1.6} />
                  <text x={NX(i)} y={RAIL_Y + 30} fontSize={15} fill={act ? C.cream : done ? C.goldL : C.dim} fontWeight={act ? 700 : 400} textAnchor="middle" fontFamily={SANS} opacity={done && !act ? 0.8 : 1}>{n}</text>
                </g>
              );
            })}
            {/* metric chip (示意) */}
            {METRICS.map((m, i) => {
              const o = win(t, m.a, m.b, 0.4, 0.4);
              if (o <= 0.004) return null;
              const v = lerp(m.from, m.to, eio(seg(t, m.ca, m.cb)));
              return (
                <g key={i} opacity={o.toFixed(3)}>
                  <text x={1856} y={62} fontSize={14} fill={C.dim} textAnchor="end" fontFamily={SANS}>{m.label}<tspan fill={C.line} fontSize={12}>（示意）</tspan></text>
                  <text x={1856} y={96} fontSize={30} fontWeight={700} fill={C.cream} textAnchor="end" fontFamily={MONO}>{fmt(v)}</text>
                </g>
              );
            })}
            {/* legend while entities are on screen */}
            {(() => {
              const o = win(t, 22.4, B.s4End, 0.5, 0.6);
              if (o <= 0.004) return null;
              const items: [string, string][] = [['人物', C.P], ['地点', C.L], ['作品', C.W]];
              const gold = seg(t, B.sameB - 0.2, B.sameB + 0.4);
              const all = gold > 0 ? [...items, ['已合并实体', C.canon] as [string, string]] : items;
              let x = 1856;
              const els = all
                .slice()
                .reverse()
                .map(([label, col], i) => {
                  const w = tw(label, 14) + 26;
                  x -= w;
                  const xx = x;
                  x -= 14;
                  return (
                    <g key={label} opacity={label === '已合并实体' ? gold : 1}>
                      <path d={starPath(xx + 7, 134, 6.5)} fill={col} />
                      <text x={xx + 20} y={139} fontSize={14} fill={C.lav} fontFamily={SANS}>{label}</text>
                    </g>
                  );
                });
              return <g opacity={o.toFixed(3)}>{els}</g>;
            })()}
          </g>
        ) : null}
        {/* step caption (first seconds of every step) */}
        {SCENES.map((sc, i) => {
          const o = win(t, sc.at + 0.2, sc.at + 4.0, 0.45, 0.6);
          if (o <= 0.004) return null;
          const dx = (1 - eio(seg(t, sc.at + 0.2, sc.at + 0.8))) * -18;
          return (
            <g key={i} opacity={o.toFixed(3)} transform={`translate(${f1(dx)} 0)`}>
              <text x={64} y={186} fontSize={15} letterSpacing="0.3em" fill={C.gold} fontFamily={MONO}>{sc.en}</text>
              <text x={62} y={240} fontSize={46} fontWeight={700} fill={C.cream} fontFamily={SERIF}>{sc.zh}</text>
              <text x={64} y={278} fontSize={20} fill={C.lav} fontFamily={SANS}>{sc.d}</text>
            </g>
          );
        })}
        {/* subtitles */}
        {SUBS.map((s, i) => {
          const o = win(t, s.a, s.b, 0.25, 0.35);
          if (o <= 0.004) return null;
          const w = tw(s.text, 30, 500) + 72;
          return (
            <g key={i} opacity={o.toFixed(3)}>
              <rect x={0} y={860} width={1920} height={220} fill="url(#c1SubBand)" />
              <rect x={f1(960 - w / 2)} y={968} width={f1(w)} height={60} rx={30} fill="#0A0820" opacity={0.55} />
              <text x={960} y={1009} fontSize={30} fontWeight={500} fill={C.cream} textAnchor="middle" fontFamily={SANS}>{s.text}</text>
            </g>
          );
        })}
      </svg>
    </AbsoluteFill>
  );
};
