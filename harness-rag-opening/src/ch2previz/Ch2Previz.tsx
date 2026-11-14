/**
 * 第二章 · 3D 粗模预演（6–62.2 s）：「？」胀成小行星 → 星系现身（F1）→ 扑进旋臂（F2）→ 刹车（F3）→ 命中（F4）→ 坠落（F5）
 * → 26.0 s 白闪入云 → 化鸟 → 收翅遮挡切镜 → 出云俯视匀加速 → 刹车回正 → 落叶慢推进 F7
 * → 转身 → 压弯回弹 → 顶点慢放 → 俯冲 → 入水（半水半天）→ 莲根殿堂 → 显影 → 读 → 牵丝
 * → 回程：上浮 → 破水（F9）→ 过荷塘 → 60.6 s 白里穿云 → 收星（F10）→ 62.2 s 出瞳孔（落进开头的暗蓝，接 Ch2Camp）。
 * 白模：只看镜头路径和节奏。数据：ch2_concept/previz_export.py -> public/ch2previz/（6–26 s 来自 m15，见 world1.ts；
 * 40–58 s 来自 m8，见 world8.ts；57–62.2 s 来自 m28，见 world28.ts）
 */
import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {AbsoluteFill, Img, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {FrameInfo, PrevizData, World, clamp, sstep} from './world';
import type {SkyData} from './world1';
import type {RetData} from './world28';

export const PREVIZ_T0 = 6.0;
export const PREVIZ_T1 = 62.2;
/** the 3D picture before the return (40–58 s's HUD and chart) */
const T_RET = 58.0;
/** the previz's dark (the space colour of 6.0 s): the return ends in it, Ch2Camp takes over at 62.2 s */
const DARK = '#07061A';
/** 6–26 s is the nebula section (world1.ts, galaxy units); 26.0 s is the cut hidden in the white flash */
const T_SKY = 26.0;
const SANS = '"Noto Sans SC", "Noto Sans CJK SC", sans-serif';
const SERIF = '"Noto Serif CJK SC", "Noto Serif SC", serif';
const MONO = '"Liberation Mono", monospace';

const PHASES_SKY = [
  {a: 6.0, b: 6.15, label: '黑 · 字从右往左飞', c: '#8C88C8'},
  {a: 6.15, b: 8.2, label: '推近 · 胀成小行星 · 绕成环', c: '#B9B2F0'},
  {a: 8.2, b: 9.73, label: '甩开 · 绕到身后 · 星系推进来', c: '#9FB4E8'},
  {a: 9.73, b: 10.24, label: '蚀', c: '#D6CCFF'},
  {a: 10.24, b: 11.0, label: '破开 · 亮核从右上露出', c: '#C9A8FF'},
  {a: 11.0, b: 13.0, label: '俯冲 · 最陡 45°', c: '#7FE3FF'},
  {a: 13.0, b: 16.11, label: '一路拉起 · 飞过 1 号臂 · 掠过支臂', c: '#5FC7E8'},
  {a: 16.11, b: 16.94, label: '0 号臂里到底 · 抬头', c: '#6FB8E8'},
  {a: 16.94, b: 19.1, label: '出旋臂 · 滑进空地', c: '#4FB3D8'},
  {a: 19.1, b: 19.5, label: '刹车', c: '#FFC46B'},
  {a: 19.5, b: 20.0, label: '甩出 · 扑向 #02', c: '#F2D59A'},
  {a: 20.0, b: 21.6, label: '命中 · 慢放 0.25×', c: '#FFE0A8'},
  {a: 21.6, b: 24.0, label: '停 · 读切片', c: '#FFB86B'},
  {a: 24.0, b: 24.4, label: '变重', c: '#FF9E7A'},
  {a: 24.4, b: 25.92, label: '坠落 · 下摇 22° → 25°', c: '#B9B2F0'},
  {a: 25.92, b: 26.0, label: '白闪 · 入云', c: '#EEF3FF'},
];
const BEATS_SKY = [
  {a: 6.0, b: 6.15, text: '黑里，字从右往左飞，「？」在最后'},
  {a: 6.15, b: 6.75, text: '「？」的点在 7 gu 外胀成小球'},
  {a: 6.75, b: 7.7, text: '镜头从它左后方推近：越近长得越快，它一路往左漂'},
  {a: 7.7, b: 8.2, text: '字从两侧飞回来绕成环；并肩（离 1.3 gu）'},
  {a: 8.2, b: 8.9, text: '星球加速下扑，镜头落到它身后、绕过它的尾巴往上抬'},
  {a: 8.9, b: 9.73, text: '星系从左下角推进来，滑向星球背后'},
  {a: 9.73, b: 10.24, text: '蚀：亮核被星球挡住，旋臂绕在轮廓外'},
  {a: 10.24, b: 11.0, text: '亮核从右上轮廓后露出（钻石环），星球往左下扑开'},
  {a: 11.0, b: 13.0, text: '跟着星球俯冲，盘面越扑越大，问题环侧转'},
  {a: 13.0, b: 13.6, text: '开始拉起，镜头跟着抬头、转向星团'},
  {a: 13.6, b: 14.25, text: '1 号臂从脚下 14 gu 扑过去'},
  {a: 14.25, b: 15.0, text: '支臂的星面从脚下扑上来、掠过去（4.5 gu）'},
  {a: 15.0, b: 16.07, text: '越压越低、沉进星层，前面 0 号臂的亮墙越来越近'},
  {a: 16.07, b: 16.94, text: '扎进 0 号臂、在里面到底，顺势抬头爬向星团'},
  {a: 16.94, b: 19.1, text: '冲出旋臂、抬起来滑进空地；星球在前面，星团越来越大'},
  {a: 19.1, b: 19.5, text: '镜头急刹：0.2 s 内速度减半，推焦锁住星团'},
  {a: 19.5, b: 19.9, text: '星球被甩出去，越飞越快扑向 #02；19.87 s 问题环擦过 #07'},
  {a: 19.9, b: 20.0, text: '静音 6 帧'},
  {a: 20.0, b: 20.7, text: '撞上 #02：慢放，问题环碎成字屑扎进星'},
  {a: 20.7, b: 21.6, text: '#02 裂开、切片卡展开，字屑拼回问题、对词连线'},
  {a: 21.6, b: 24.0, text: '停 2.4 s：读卡；镜头落到和星同高，回到平视'},
  {a: 24.0, b: 24.4, text: '卡片合回星里，星变重'},
  {a: 24.4, b: 25.7, text: '星往下掉，拽着镜头下摇；月下云海显出来，星河在上'},
  {a: 25.7, b: 26.0, text: '流星扎进云顶，云从里面亮起来 → 白闪'},
];
const PHASES = [
  ...PHASES_SKY,
  {a: 26.0, b: 29.6, label: '云中 · 化鸟 · 20 m/s', c: '#B9B2F0'},
  {a: 29.6, b: 30.2, label: '收翅提速 20 → 45 m/s · 遮挡', c: '#8A88B0'},
  {a: 30.2, b: 33.4, label: '匀加速下坠 45 → 90 m/s', c: '#7FE3FF'},
  {a: 33.4, b: 34.2, label: '刹车 + 回正', c: '#FFC46B'},
  {a: 34.2, b: 36.0, label: '跟鸟下扎 42 m/s → 落叶', c: '#FF9E7A'},
  {a: 36.0, b: 40.0, label: '慢推 20 → 14 m → F7', c: '#7CC9A0'},
  {a: 40.0, b: 43.6, label: '蔓延（续）· 慢推 14 → 11.7 m', c: '#5FAF8A'},
  {a: 43.6, b: 45.0, label: '转身 · 绕「玄奘」摆下来', c: '#9FB4E8'},
  {a: 45.0, b: 45.7, label: '压弯 · 回弹', c: '#FFC46B'},
  {a: 45.7, b: 46.75, label: '上升 · 镜头后撤抬头', c: '#FF9E7A'},
  {a: 46.75, b: 47.75, label: '顶点慢放 0.2× · 掠月', c: '#EEF3FF'},
  {a: 47.75, b: 48.2, label: '收半翅 · 压头', c: '#B9B2F0'},
  {a: 48.2, b: 49.5, label: '俯冲 · 28 → 10 mm', c: '#7FE3FF'},
  {a: 49.5, b: 50.0, label: '入水 · 半水半天（藏刀③）', c: '#4FD8FF'},
  {a: 50.0, b: 51.5, label: '入殿 · 沉到水下 3.2 m', c: '#3FA9B8'},
  {a: 51.5, b: 52.5, label: '下移 · 贴着茎降', c: '#6FC2A6'},
  {a: 52.5, b: 53.3, label: '显影', c: '#F2D59A'},
  {a: 53.3, b: 56.0, label: '读 · 马灯靠近', c: '#FFB86B'},
  {a: 56.0, b: 58.0, label: '牵丝 · 抬头', c: '#FFD27A'},
  {a: 58.0, b: 58.6, label: '珠出孔 · 抬头放慢等它', c: '#FFC46B'},
  {a: 58.6, b: 59.2, label: '上浮 · 抬到正上方', c: '#4FD8FF'},
  {a: 59.2, b: 59.5, label: '破水（藏刀③）· 过荷塘', c: '#9FE8FF'},
  {a: 59.5, b: 60.4, label: '升向云井口 · 越往上越快', c: '#9FB4E8'},
  {a: 60.4, b: 60.55, label: '进井口', c: '#B9A2F0'},
  {a: 60.55, b: 60.75, label: '白 · 穿云（藏刀②）', c: '#EEF3FF'},
  {a: 60.75, b: 61.0, label: '冲出云海', c: '#B9B2F0'},
  {a: 61.0, b: 61.7, label: '收星', c: '#FFD49A'},
  {a: 61.7, b: 62.05, label: '推进圆窗 · 珠先出去', c: '#FF9E5A'},
  {a: 62.05, b: 62.2, label: '进瞳孔（藏刀①）· 黑', c: '#8C88C8'},
];
const BEATS = [
  ...BEATS_SKY,
  {a: 26.0, b: 26.55, text: '流星从上方追进画面，比镜头快'},
  {a: 26.55, b: 27.6, text: '化鸟：字迹缠成翠鸟，张翅减速，停在上三分之一'},
  {a: 27.6, b: 29.6, text: '下扎：鸟和镜头同速下落（20 m/s），云往上流'},
  {a: 29.6, b: 29.95, text: '收翅：鸟往下沿掉，镜头下甩并提速到 45 m/s'},
  {a: 29.95, b: 30.35, text: '云遮挡里切镜头：135 mm 平视 → 28 mm 俯视'},
  {a: 30.35, b: 31.3, text: '出云：残云像光圈，从中心往外散'},
  {a: 31.3, b: 32.6, text: '匀加速下坠 45 → 90 m/s，鸟在左下肩头'},
  {a: 32.6, b: 33.4, text: '鸟提速离开肩头，斜着飞向潭心'},
  {a: 33.4, b: 34.2, text: '刹车：0.4 s 内速度减半；鸟继续扎，拉开到 20 m'},
  {a: 34.2, b: 35.3, text: '跟鸟一起下扎：鸟始终离镜头 20 m，约 6% 画宽'},
  {a: 35.3, b: 36.0, text: '一起减速：36.0 鸟张翅落叶，镜头停在 20 m'},
  {a: 36.0, b: 40.0, text: '慢推进 F7（20 m → 14 m）'},
  {a: 40.0, b: 43.6, text: '继续正俯视慢推（14 → 11.7 m），关系还亮着'},
  {a: 43.6, b: 45.0, text: '镜头绕「玄奘」摆下（半径约 10 m），鸟转身朝入水点'},
  {a: 45.0, b: 45.7, text: '茎被压弯，叶面压到离水 0.43 m；水面有了月亮倒影'},
  {a: 45.7, b: 46.75, text: '回弹抛出鸟（8.9 m/s），镜头后撤，月亮入画'},
  {a: 46.75, b: 47.75, text: '慢放 0.2×：鸟张翅扇一下，镜头横移不停，月亮从鸟身后滑过（47.3 三点一线）'},
  {a: 47.75, b: 48.2, text: '恢复正常速度，鸟收半翅压头，不转向'},
  {a: 48.2, b: 49.5, text: '俯冲：鸟顺着同一条弧越飞越快，镜头迎上去'},
  {a: 49.5, b: 49.85, text: '半水半天：水线横在画面中间，鸟扎进水里'},
  {a: 49.85, b: 50.3, text: '镜头过水面（藏刀③）；字迹在气泡里松开，缠成鱼'},
  {a: 50.3, b: 51.5, text: '头顶是斯涅尔窗和月光柱，鱼顺着茎往下游'},
  {a: 51.5, b: 52.5, text: '贴着茎降到离泥 0.66 m，断面由远及近、转到斜看'},
  {a: 52.5, b: 53.3, text: '鱼尾一扫，淤泥散开，目录按层点亮：中心 → 8 章 → 出处'},
  {a: 53.3, b: 56.0, text: '读：镜头跟着页往右转到 F8b 的构图，断面在左三分之一，马灯靠近'},
  {a: 56.0, b: 58.0, text: '牵丝：两根金丝朝斯涅尔窗里的 #02、#07 升上去'},
  {a: 58.0, b: 58.6, text: '答案珠裹在气泡里从「西行」孔冒出来，顺着金丝往上浮'},
  {a: 58.6, b: 59.2, text: '珠从下沿升进来，镜头跟着抬到正上方、钻到它下面'},
  {a: 59.2, b: 59.5, text: '珠先破水，「莫贺延碛」亮出来；镜头穿过水冠'},
  {a: 59.5, b: 60.4, text: '一路仰着往上冲：云底被池塘照亮，井口越长越大'},
  {a: 60.4, b: 60.75, text: '钻进井口，井壁往外流 → 白里切进星云'},
  {a: 60.75, b: 61.0, text: '从云海里冲出来，云絮往四周甩出画'},
  {a: 61.0, b: 61.7, text: '金丝收回 #02、#07：缩成琥珀小珠，挂到答案珠上'},
  {a: 61.7, b: 62.05, text: '珠先飞出圆窗；圆窗长满画面，火光、马灯滑出画边'},
  {a: 62.05, b: 62.21, text: '窗心的暗占满 → 预演开头的暗蓝，接 Ch2Camp'},
];
const KEYS = [
  {t: 11.0, id: 'F1', img: 'f1.jpg', win: [10.6, 11.6]},
  {t: 16.5, id: 'F2', img: 'f2.jpg', win: [16.1, 17.1]},
  {t: 19.5, id: 'F3', img: 'f3.jpg', win: [19.2, 19.95]},
  {t: 21.0, id: 'F4', img: 'f4.jpg', win: [20.7, 21.8], left: true},
  {t: 25.0, id: 'F5', img: 'f5.jpg', win: [24.7, 25.6]},
  {t: 27.0, id: 'F6a', img: 'f6a.jpg', win: [26.55, 27.75]},
  {t: 30.2, id: 'F6b', img: 'f6b.jpg', win: [30.2, 31.35]},
  {t: 33.4, id: 'F6c', img: 'f6c.jpg', win: [33.2, 34.25]},
  {t: 36.0, id: '落叶', img: '', win: [0, 0]},
  {t: 40.0, id: 'F7', img: 'f7.jpg', win: [39.0, 41.0]},
  {t: 47.3, id: 'F8m', img: 'f8m.svg', win: [46.8, 47.8]},
  {t: 49.5, id: 'F8w', img: 'f8w.svg', win: [49.1, 50.0]},
  {t: 51.0, id: 'F8a', img: 'f8a.svg', win: [50.5, 51.9]},
  {t: 52.9, id: 'F8r', img: 'f8r.svg', win: [52.5, 53.3]},
  {t: 54.0, id: 'F8b', img: 'f8b.svg', win: [53.4, 55.2]},
  {t: 59.2, id: 'F9', img: 'f9.jpg', win: [58.95, 59.55]},
  {t: 61.4, id: 'F10', img: 'f10.jpg', win: [61.1, 61.75]},
];
/** hidden cuts (藏刀): ② in the cloud (26.0 s into the cloud in a white flash, 30.0 s to the top-down view), ③ at the water surface;
 *  the return: ③ the lens through the crown (59.27), ② the white (60.6), ① the pupil (62.2) */
const CUTS = [26.0, 30.0, 49.85, 59.27, 60.6, 62.2];
/** 6 frames of silence before the impact (sound only) */
const SILENCE = 19.9;
const fmtT = (t: number) => `0:${t.toFixed(2).padStart(5, '0')}`;

function interp(xs: number[], ys: number[], x: number) {
  if (x <= xs[0]) return ys[0];
  for (let i = 1; i < xs.length; i++) if (x <= xs[i]) return ys[i - 1] + ((ys[i] - ys[i - 1]) * (x - xs[i - 1])) / (xs[i] - xs[i - 1]);
  return ys[ys.length - 1];
}

const Readout: React.FC<{label: string; value: string; unit: string; hi?: boolean}> = ({label, value, unit, hi}) => (
  <div style={{display: 'flex', alignItems: 'baseline', justifyContent: 'flex-end', gap: 10, height: 40}}>
    <span style={{fontFamily: SANS, fontSize: 19, color: '#9C9AC0'}}>{label}</span>
    <span style={{fontFamily: MONO, fontSize: 30, color: hi ? '#FFC46B' : '#F2F0FF', minWidth: 96, textAlign: 'right'}}>{value}</span>
    <span style={{fontFamily: SANS, fontSize: 17, color: '#9C9AC0', width: 44}}>{unit}</span>
  </div>
);

type ChartSpec = {x0: number; x1: number; y0: number; y1: number; grid: number[]; band: [number, number, string, string]; label: string; log?: boolean};
const CH_S: ChartSpec = {x0: PREVIZ_T0, x1: T_SKY, y0: 0.5, y1: 400, grid: [1, 10, 100], band: [0.5, 13, '#FFC46B', '星团空地 13 gu'], label: '离目标星团 gu，对数（白 = 镜头，黄 = 星球 → #02）', log: true};
const CH_A: ChartSpec = {x0: T_SKY, x1: 40.0, y0: 0, y1: 560, grid: [0, 200, 400], band: [360, 560, '#B9B2F0', '云层'], label: '高度 m（白 = 镜头，黄 = 翠鸟）'};
const CH_B: ChartSpec = {x0: 40.0, x1: T_RET, y0: -5, y1: 15, grid: [-4, 0, 4, 8, 12], band: [-5, 0, '#4FD8FF', '水下'], label: '高度 m（白 = 镜头，黄 = 翠鸟 / 鱼，0 = 水面）'};
const CH_R: ChartSpec = {x0: T_RET, x1: PREVIZ_T1, y0: 0.5, y1: 600, grid: [1, 10, 100], band: [0.5, 1, '#FFC46B', '窗口'], label: '离下一扇窗，对数（白；水下 / 地上 m，60.6 s 起星云 gu）', log: true};

const Chart: React.FC<{t: number; spec: ChartSpec; ts: number[]; cam: number[]; bird?: number[]}> = ({t, spec, ts, cam, bird}) => {
  const w = 520, h = 150, x0 = 46, y0 = 10, cw = w - x0 - 10, ch = h - 34;
  const X = (tt: number) => x0 + ((tt - spec.x0) / (spec.x1 - spec.x0)) * cw;
  const f = (m: number) => (spec.log ? Math.log10(Math.max(m, 1e-3)) : m);
  const Y = (m: number) => y0 + ch - ((f(m) - f(spec.y0)) / (f(spec.y1) - f(spec.y0))) * ch;
  const path = (ys: number[]) => ts.map((tt, k) => `${k ? 'L' : 'M'}${X(tt).toFixed(1)},${Y(ys[k]).toFixed(1)}`).join('');
  const hc = interp(ts, cam, t), hb = bird ? interp(ts, bird, t) : 0;
  const [ba, bb, bc, bl] = spec.band;
  const top = Y(Math.max(ba, bb));
  return (
    <svg width={w} height={h} style={{position: 'absolute', right: 46, bottom: 122, background: 'rgba(11,10,28,0.55)', borderRadius: 10}}>
      <rect x={x0} y={top} width={cw} height={Y(Math.min(ba, bb)) - top} fill={bc} opacity={0.10} />
      <text x={x0 + 6} y={bb > 0 ? top + 16 : Y(Math.min(ba, bb)) - 6} fontSize={12} fill={bc} fontFamily={SANS} opacity={0.8}>{bl}</text>
      {spec.grid.map((m) => (
        <g key={m}>
          <line x1={x0} x2={x0 + cw} y1={Y(m)} y2={Y(m)} stroke={m === 0 && spec.y0 < 0 ? '#4FD8FF' : '#2A2A55'} strokeOpacity={m === 0 && spec.y0 < 0 ? 0.6 : 1} strokeWidth={1} />
          <text x={x0 - 6} y={Y(m) + 4} fontSize={11} fill="#9C9AC0" textAnchor="end" fontFamily={MONO}>{m}</text>
        </g>
      ))}
      <path d={path(cam)} stroke="#F2F0FF" strokeWidth={2} fill="none" />
      {bird && <path d={path(bird)} stroke="#FFC46B" strokeWidth={1.6} strokeDasharray="5 3" fill="none" />}
      <line x1={X(t)} x2={X(t)} y1={y0} y2={y0 + ch} stroke="#FFFFFF" strokeOpacity={0.35} />
      <circle cx={X(t)} cy={Y(hc)} r={4.5} fill="#F2F0FF" />
      {bird && <circle cx={X(t)} cy={Y(hb)} r={3.5} fill="#FFC46B" />}
      <text x={x0} y={h - 8} fontSize={12} fill="#9C9AC0" fontFamily={SANS}>{spec.label}</text>
    </svg>
  );
};

const Timeline: React.FC<{t: number}> = ({t}) => {
  const L = 120, R = 1800, Yb = 1012;
  const X = (tt: number) => L + ((tt - PREVIZ_T0) / (PREVIZ_T1 - PREVIZ_T0)) * (R - L);
  // 52 s on one bar: keys closer than 46 px take turns going up a row
  const lift = KEYS.map(() => 0);
  KEYS.forEach((k, i) => {
    if (i && X(k.t) - X(KEYS[i - 1].t) < 46) lift[i] = lift[i - 1] ? 0 : 1;
  });
  return (
    <svg width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0}}>
      <rect x={L - 18} y={Yb - 62} width={R - L + 36} height={110} rx={12} fill="rgba(11,10,28,0.62)" />
      {PHASES.map((p) => (
        <g key={p.a}>
          <rect x={X(p.a)} y={Yb - 7} width={Math.max(X(p.b) - X(p.a) - 2, 1)} height={14} rx={3} fill={p.c} opacity={t >= p.a && t < p.b ? 0.85 : 0.3} />
        </g>
      ))}
      {KEYS.map((k, i) => (
        <g key={k.id}>
          <line x1={X(k.t)} x2={X(k.t)} y1={Yb - 16 - 18 * lift[i]} y2={Yb + 16} stroke="#FFFFFF" strokeOpacity={0.7} />
          <text x={X(k.t)} y={Yb - 22 - 18 * lift[i]} fontSize={17} fill="#F2F0FF" textAnchor="middle" fontFamily={SANS}>{k.id}</text>
          <text x={X(k.t)} y={Yb + 34} fontSize={14} fill="#9C9AC0" textAnchor="middle" fontFamily={MONO} opacity={lift[i] ? 0 : 1}>{k.t.toFixed(1)}</text>
        </g>
      ))}
      {CUTS.map((c) => (
        <line key={c} x1={X(c)} x2={X(c)} y1={Yb - 10} y2={Yb + 10} stroke="#FFFFFF" strokeWidth={3} strokeOpacity={0.9} />
      ))}
      <g>
        <line x1={X(SILENCE)} x2={X(SILENCE)} y1={Yb + 8} y2={Yb + 18} stroke="#FF7A6B" strokeWidth={3} />
        <text x={X(SILENCE) - 4} y={Yb + 34} fontSize={13} fill="#FF7A6B" textAnchor="end" fontFamily={SANS}>静音</text>
      </g>
      <circle cx={X(t)} cy={Yb} r={9} fill="#FFFFFF" />
      <circle cx={X(t)} cy={Yb} r={15} fill="none" stroke="#FFFFFF" strokeOpacity={0.4} strokeWidth={2} />
    </svg>
  );
};

/** r28 · 59.25–59.33 s: the lens comes up through the crown -- water on the lens for a few frames (the bead stays clear in the middle) */
const DROPS = Array.from({length: 74}, (_, k) => {
  const h = (s: number) => {
    const x = Math.sin(k * 127.1 + s * 311.7) * 43758.5453;
    return x - Math.floor(x);
  };
  const a = h(1) * Math.PI * 2, r = 150 + 900 * Math.sqrt(h(2));
  return {x: 960 + Math.cos(a) * r * 1.25, y: 540 + Math.sin(a) * r * 0.8, r: 8 + 46 * h(3) ** 2, o: 0.5 + 0.5 * h(4)};
});
const WetLens: React.FC<{a: number}> = ({a}) => (
  <svg width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0, opacity: a}}>
    <defs>
      <radialGradient id="wl-wash" cx="50%" cy="50%" r="70%">
        <stop offset="0%" stopColor="#DDF4FF" stopOpacity={0} />
        <stop offset="14%" stopColor="#DDF4FF" stopOpacity={0.15} />
        <stop offset="60%" stopColor="#CFEBFA" stopOpacity={0.62} />
        <stop offset="100%" stopColor="#B4DCF0" stopOpacity={0.8} />
      </radialGradient>
      <radialGradient id="wl-drop" cx="38%" cy="34%" r="70%">
        <stop offset="0%" stopColor="#FFFFFF" stopOpacity={0.95} />
        <stop offset="35%" stopColor="#E6F7FF" stopOpacity={0.25} />
        <stop offset="80%" stopColor="#BFE6F8" stopOpacity={0.35} />
        <stop offset="100%" stopColor="#FFFFFF" stopOpacity={0.85} />
      </radialGradient>
    </defs>
    <rect x={0} y={0} width={1920} height={1080} fill="url(#wl-wash)" />
    {DROPS.map((d, k) => (
      <circle key={k} cx={d.x} cy={d.y} r={d.r} fill="url(#wl-drop)" opacity={d.o} />
    ))}
  </svg>
);

/**
 * 20.3–24.3 s: the chunk card under #02, the question re-formed above it and the match lines (F4's layout, kept relative to
 * #02 on screen: at 21.0 s #02 sits at (760, 540) as in F4); the #07 label from the graze on.  Part of the film, not the HUD.
 */
const HitCard: React.FC<{t: number; S: SkyData; p02: [number, number] | null; p07: [number, number] | null}> = ({t, S, p02, p07}) => {
  const K = S.keys;
  const fold = 1 - sstep(K.T_HEAVY, K.T_HEAVY + 0.3, t);
  const open = sstep(K.T_OPEN0 + 0.2, K.T_OPEN1, t) * fold;
  const lab07 = sstep(K.T_GRAZE, K.T_GRAZE + 0.25, t) * fold;
  if (!p02 || (open < 0.005 && lab07 < 0.005)) return null;
  const dx = p02[0] - 760, dy = p02[1] - 540;
  const body = Array.from(S.chunk.body), q = Array.from(S.question);
  const fb = 32, fq = 38, pad = 36;
  const cx0 = 905 + dx, cy0 = 600 + dy, bw = body.length * fb, cw = bw + 2 * pad, chh = 172;
  const bx0 = cx0 + pad, by = cy0 + 54, qx0 = bx0 + (bw - q.length * fq) / 2, qy = cy0 - 96;
  // fold back into the star: everything shrinks toward #02
  const k = 0.25 + 0.75 * fold;
  const tr = `translate(${p02[0]} ${p02[1]}) scale(${k}) translate(${-p02[0]} ${-p02[1]})`;
  return (
    <svg width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0}}>
      <g transform={tr} opacity={fold}>
        {p07 && (
          <text x={p07[0] - 16} y={p07[1] + 30} fontSize={21} fill="#FFD6A0" textAnchor="end" fontFamily={SANS} opacity={lab07}>{S.p07_label}</text>
        )}
        <g opacity={open}>
          <line x1={p02[0] + 18} y1={p02[1] + 10} x2={cx0} y2={cy0 + 40} stroke="#FFD6A0" strokeOpacity={0.6} strokeWidth={1.5} />
          <g transform={`translate(${cx0} ${cy0}) scale(1 ${0.06 + 0.94 * open}) translate(${-cx0} ${-cy0})`}>
            <rect x={cx0} y={cy0} width={cw} height={chh} rx={18} fill="rgba(18,15,44,0.8)" stroke="#FFCC8C" strokeOpacity={0.8} strokeWidth={2} />
            {S.chunk.pairs.map(([, , b0, b1, s], i) => (
              <rect key={i} x={bx0 + b0 * fb - 3} y={by - 24} width={(b1 - b0) * fb + 6} height={48} rx={8} fill="#FFBE6A" opacity={(0.27 * s) * sstep(20.85 + 0.06 * i, 21.05 + 0.06 * i, t)} />
            ))}
            <text x={bx0} y={by + 11} fontSize={fb} fill="#FAF4FF" fontFamily={SERIF} fontWeight={500}>{S.chunk.body}</text>
            <line x1={bx0} x2={cx0 + cw - pad} y1={cy0 + 104} y2={cy0 + 104} stroke="#FFFFFF" strokeOpacity={0.16} />
            <text x={bx0} y={cy0 + 143} fontSize={21} fill="#D6D0F0" fontFamily={SANS}>{S.chunk.src}</text>
            <text x={cx0 + cw - pad} y={cy0 + 143} fontSize={21} fill="#FFCC8C" textAnchor="end" fontFamily={SANS} fontWeight={500}>{S.chunk.sim}</text>
          </g>
        </g>
        {/* the question, re-formed from the shards one character at a time */}
        {q.map((ch, i) => {
          const a = sstep(K.T_REF0 + 0.018 * i, K.T_REF0 + 0.12 + 0.018 * i, t);
          return (
            <text key={i} x={qx0 + (i + 0.5) * fq} y={qy + 13 - 18 * (1 - a)} fontSize={fq} fill="#FFF2D8" textAnchor="middle" fontFamily={SERIF} fontWeight={700} opacity={a * fold}>{ch}</text>
          );
        })}
        {S.chunk.pairs.map(([q0, q1, b0, b1, s], i) => {
          const u = sstep(20.8 + 0.06 * i, 21.0 + 0.06 * i, t);
          const xq = qx0 + ((q0 + q1) / 2) * fq, xb = bx0 + ((b0 + b1) / 2) * fb;
          const d = `M${xq},${qy + 28} C${xq},${qy + 62} ${xb},${by - 60} ${xb},${by - 26}`;
          return (
            <g key={i} opacity={(s < 0.9 ? 0.6 : 1) * open}>
              <line x1={qx0 + q0 * fq} x2={qx0 + q0 * fq + (q1 - q0) * fq * u} y1={qy + 26} y2={qy + 26} stroke="#FFCC8C" strokeWidth={2.5} />
              <path d={d} stroke="#FFCC8C" strokeWidth={s < 0.9 ? 2 : 3} fill="none" strokeDasharray={s < 0.9 ? '6 6' : `${220 * u} 400`} opacity={s < 0.9 ? u : 1} />
              <circle cx={xb} cy={by - 26} r={3.5} fill="#FFD6A0" opacity={u} />
            </g>
          );
        })}
      </g>
    </svg>
  );
};

/** warm: render this time first, then the frame (regression check that 40–58 s puts the shared scene back for t < 40);
 *  flash: false leaves out the 26.0 s white flash (regression check of the 3D layer against the 26–58 s baseline);
 *  silk (r29, the animatic turns it on): the silver silk in the hall, the one to 「莫贺延碛」 flashing at 52.8–53.1 s (world8.ts) */
export const Ch2Previz: React.FC<{hud?: boolean; warm?: number; flash?: boolean; silk?: boolean}> = ({hud = true, warm, flash = true, silk = false}) => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const t = PREVIZ_T0 + frame / fps;
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const worldRef = useRef<World | null>(null);
  const [ready, setReady] = useState(false);
  const [info, setInfo] = useState<FrameInfo | null>(null);
  const [loadHandle] = useState(() => delayRender('ch2 previz: load scene'));
  useEffect(() => {
    let dead = false;
    (async () => {
      const [D, hb, wb, SD, gb, cb, RD] = await Promise.all([
        fetch(staticFile('ch2previz/scene.json')).then((r) => r.json()),
        fetch(staticFile('ch2previz/terrain_h.bin')).then((r) => r.arrayBuffer()),
        fetch(staticFile('ch2previz/terrain_wet.bin')).then((r) => r.arrayBuffer()),
        fetch(staticFile('ch2previz/sky.json')).then((r) => r.json()),
        fetch(staticFile('ch2previz/galaxy.bin')).then((r) => r.arrayBuffer()),
        fetch(staticFile('ch2previz/cloud_h.bin')).then((r) => r.arrayBuffer()),
        fetch(staticFile('ch2previz/ret.json')).then((r) => r.json()),
      ]);
      if (dead) return;
      worldRef.current = new World(canvasRef.current!, D as PrevizData, new Float32Array(hb), new Uint8Array(wb), width, height,
        {D: SD as SkyData, galaxy: gb, cloud: new Float32Array(cb)}, RD as RetData);
      setReady(true);
      continueRender(loadHandle);
    })();
    return () => {
      dead = true;
    };
  }, []);
  useLayoutEffect(() => {
    if (!ready || !worldRef.current) return;
    const h = delayRender('ch2 previz: frame');
    if (worldRef.current.s8) worldRef.current.s8.silk = silk;
    if (warm !== undefined) worldRef.current.render(warm);
    setInfo(worldRef.current.render(t));
    continueRender(h);
  }, [ready, t]);

  const D = worldRef.current?.D;
  const SD = worldRef.current?.s1?.D;
  const phase = PHASES.find((p) => t >= p.a && t < p.b) ?? PHASES[PHASES.length - 1];
  const beat = BEATS.find((b) => t >= b.a && t < b.b);
  const RD = worldRef.current?.ret?.D;
  const RH = RD?.hud;
  const M8 = t >= 40 && D?.model8 ? D.model8 : null;
  // (57.0–58.0 s: the camera is the return's re-shaped one -- its speed comes from ret.json)
  const v = D ? (RH && t >= RH.t[0] ? interp(RH.t, RH.v, t) : M8 ? interp(M8.t, M8.cam_v, t) : interp(D.model.t, D.model.cam_v, t)) : 0;
  const share = M8 ? interp(M8.t, M8.share, t) : null;
  const m1 = (x: number) => (Math.abs(x) < 20 ? Math.abs(x).toFixed(1) : Math.abs(x).toFixed(0));
  const cut = sstep(29.9, 29.97, t) * (1 - sstep(30.03, 30.11, t));
  // 26.0 s: the falling star hits the cloud top -> white flash; the cut into the cloud well is hidden in it
  const white = flash ? sstep(25.92, 26.0, t) * (1 - sstep(26.0, 26.25, t)) : 0;
  // the return (r28): the crown over the lens as it comes up through the surface; the white of the cloud (the cut into the nebula
  // at 60.6, mirroring 26.0); the pupil -- the window's dark centre settles into the previz's dark, held from 62.13 s for Ch2Camp
  const crown = sstep(59.245, 59.265, t) * (1 - sstep(59.29, 59.33, t));
  const white2 = flash ? sstep(60.55, 60.6, t) * (1 - sstep(60.6, 60.75, t)) : 0;
  const dark = sstep(62.05, 62.13, t);
  const ri = info?.ret;
  const key = KEYS.find((k) => k.img && t >= k.win[0] && t < k.win[1]);
  const keyA = key ? Math.min(sstep(key.win[0], key.win[0] + 0.15, t), 1 - sstep(key.win[1] - 0.15, key.win[1], t)) : 0;
  const sky = t < T_SKY ? info?.sky : undefined;
  // 6–26 s distance chart: camera -> cluster (white), planet -> cluster, then #02 (yellow)
  const skyChart = React.useMemo(() => {
    if (!SD) return null;
    const ts = SD.model.t, n = ts.length, T = SD.T;
    const yel = ts.map((tt, k) => {
      const i = Math.min(SD.planet.length - 1, Math.round((tt - SD.t0) * SD.fps_samples));
      const p = tt < SD.keys.T_HIT ? SD.planet[i] : [SD.p02[0], SD.m02y[i], SD.p02[2]];
      return Math.max(0.5, Math.hypot(p[0] - T[0], p[1] - T[1], p[2] - T[2]));
    });
    return {ts, cam: SD.model.cam_dT.slice(0, n), yel};
  }, [SD]);
  return (
    <AbsoluteFill style={{background: '#000'}}>
      <canvas ref={canvasRef} width={width} height={height} style={{position: 'absolute', width: '100%', height: '100%'}} />
      {/* the cloud puff that hides the cut */}
      <AbsoluteFill style={{opacity: cut, background: 'radial-gradient(ellipse at 45% 55%, #E9E7F7 0%, #C9C6E4 45%, #9F9CC8 100%)'}} />
      {SD && sky && <HitCard t={t} S={SD} p02={sky.p02} p07={sky.p07} />}
      {white > 0 && <AbsoluteFill style={{opacity: white, background: 'radial-gradient(ellipse at 45% 70%, #FFFFFF 0%, #F4F1FF 55%, #DCD8F4 100%)'}} />}
      {crown > 0 && <WetLens a={crown} />}
      {white2 > 0 && <AbsoluteFill style={{opacity: white2, background: 'radial-gradient(ellipse at 50% 50%, #FFFFFF 0%, #F6F2FF 50%, #DCD6F4 100%)'}} />}
      {dark > 0 && <AbsoluteFill style={{opacity: dark, background: DARK}} />}
      {hud && D && info && (
        <AbsoluteFill>
          <div style={{position: 'absolute', left: 46, top: 34, padding: '14px 22px', background: 'rgba(11,10,28,0.55)', borderRadius: 12}}>
            <div style={{fontFamily: SANS, fontWeight: 700, fontSize: 30, color: '#F2F0FF', letterSpacing: '0.04em'}}>第二章 · 3D 粗模预演</div>
            <div style={{fontFamily: SANS, fontSize: 18, color: '#B9B2F0', marginTop: 6}}>6–62.2 s · 白模，只看镜头路径和节奏</div>
          </div>
          {ri && t >= T_RET ? (
          <div style={{position: 'absolute', right: 46, top: 34, width: 420, padding: '14px 22px 10px', background: 'rgba(11,10,28,0.55)', borderRadius: 12, textAlign: 'right'}}>
            <div style={{fontFamily: MONO, fontSize: 46, color: '#FFFFFF', letterSpacing: '0.02em'}}>{fmtT(t)}</div>
            <div style={{fontFamily: SANS, fontSize: 21, color: phase.c, marginTop: 2, marginBottom: 8}}>{phase.label}</div>
            <Readout label={ri.next === 'surface' ? '离水面' : ri.next === 'mouth' ? '离云井口' : '离圆窗'} value={m1(ri.d)} unit={ri.unit} hi={t >= 60.4 && t < 60.6} />
            <Readout label="镜头速度" value={ri.v.toFixed(ri.v < 20 ? 1 : 0)} unit={`${ri.unit}/s`} hi={t >= 59.6 && t < 60.2} />
            <Readout label="俯仰" value={`${info.pitch < -0.5 ? '−' : ''}${Math.abs(info.pitch).toFixed(0)}°`} unit="" hi={t >= 58.5 && t < 59.2} />
            <Readout label="焦段" value={`${info.lens}`} unit="mm" />
            <Readout label="珠半径" value={ri.beadPx.toFixed(0)} unit="px" hi={t >= 61.75 && t < 62.13} />
            <Readout label="下一扇窗占画高" value={ri.win.toFixed(0)} unit="%" hi={(t >= 59.0 && t < 59.25) || (t >= 61.3 && t < 61.5)} />
          </div>
          ) : sky ? (
          <div style={{position: 'absolute', right: 46, top: 34, width: 420, padding: '14px 22px 10px', background: 'rgba(11,10,28,0.55)', borderRadius: 12, textAlign: 'right'}}>
            <div style={{fontFamily: MONO, fontSize: 46, color: '#FFFFFF', letterSpacing: '0.02em'}}>{fmtT(t)}</div>
            <div style={{fontFamily: SANS, fontSize: 21, color: phase.c, marginTop: 2, marginBottom: 8}}>{phase.label}</div>
            <Readout label="镜头离星团" value={m1(sky.camDT)} unit="gu" hi={t >= 19.1 && t < 19.5} />
            <Readout label="镜头速度" value={sky.camV.toFixed(sky.camV < 20 ? 1 : 0)} unit="gu/s" hi={t >= 19.1 && t < 19.5} />
            <Readout label="俯仰" value={`${info.pitch < -0.5 ? '−' : ''}${Math.abs(info.pitch).toFixed(0)}°`} unit="" hi={t >= 24.4 && t < 25.9} />
            <Readout label="焦段" value={`${info.lens}`} unit="mm" hi={t >= 18.6 && t < 19.5} />
            <Readout label={t < 20.0 ? '星球离镜头' : '#02 离镜头'} value={t < 20.0 ? (sky.planetD == null ? '—' : m1(sky.planetD)) : sky.meteorD == null ? '—' : m1(sky.meteorD)} unit="gu" hi={t >= 19.3 && t < 20.1} />
            <Readout label="星球占画宽" value={sky.share == null || t >= 20.0 ? '—' : sky.share.toFixed(sky.share < 10 ? 1 : 0)} unit="%" />
            <Readout label="月亮" value={sky.moonIn ? '画内' : '—'} unit="" />
          </div>
          ) : (
          <div style={{position: 'absolute', right: 46, top: 34, width: 420, padding: '14px 22px 10px', background: 'rgba(11,10,28,0.55)', borderRadius: 12, textAlign: 'right'}}>
            <div style={{fontFamily: MONO, fontSize: 46, color: '#FFFFFF', letterSpacing: '0.02em'}}>{fmtT(t)}</div>
            <div style={{fontFamily: SANS, fontSize: 21, color: phase.c, marginTop: 2, marginBottom: 8}}>{phase.label}</div>
            <Readout label={info.alt < 0 ? '镜头水深' : '镜头高度'} value={m1(info.alt)} unit="m" hi={t >= 49.5 && t < 50.0} />
            {M8 ? (
              <Readout label="镜头速度" value={v.toFixed(1)} unit="m/s" hi={t >= 44.4 && t < 45.0} />
            ) : (
              <Readout label="下落速度" value={v.toFixed(0)} unit="m/s" hi={(t > 29.6 && t < 30.0) || (t > 33.4 && t < 33.9) || (t > 35.3 && t < 36.0)} />
            )}
            <Readout label="俯仰" value={`${info.pitch < 0 ? '−' : ''}${Math.abs(info.pitch).toFixed(0)}°`} unit="" hi={t >= 46.75 && t < 47.75} />
            <Readout label="焦段" value={`${info.lens}`} unit="mm" hi={(t >= 29.95 && t < 30.6) || (t >= 48.5 && t < 49.5)} />
            <Readout label={t >= 49.85 ? '鱼离镜头' : '鸟离镜头'} value={t < 26.5 ? '—' : m1(info.birdDist)} unit="m" hi={(t >= 34.2 && t < 36.0) || (t >= 49.3 && t < 49.7)} />
            <Readout label={t >= 49.85 ? '鱼占画宽' : '鸟占画宽'} value={share === null ? '—' : share.toFixed(0)} unit="%" />
            <Readout label="月亮" value={M8 ? info.moon ?? '—' : '—'} unit="" />
          </div>
          )}
          {beat && (
            <div style={{position: 'absolute', left: 0, right: 0, bottom: 150, textAlign: 'center'}}>
              <span style={{fontFamily: SANS, fontSize: 30, color: '#FFFFFF', background: 'rgba(11,10,28,0.62)', padding: '10px 26px', borderRadius: 14, opacity: clamp((t - beat.a) / 0.12) * clamp((beat.b - t) / 0.12 + 0.0001)}}>{beat.text}</span>
            </div>
          )}
          {key && (
            <div style={{position: 'absolute', ...('left' in key && key.left ? {left: 46} : {right: 46}), top: 452, opacity: keyA}}>
              <Img src={staticFile(`ch2previz/${key.img}`)} style={{width: 464, height: 261, display: 'block', borderRadius: 8, border: '2px solid rgba(255,255,255,0.65)'}} />
              <div style={{position: 'absolute', left: 10, top: 8, fontFamily: SANS, fontSize: 18, color: '#FFFFFF', background: 'rgba(11,10,28,0.7)', padding: '3px 10px', borderRadius: 6}}>
                概念图 · {key.id} {key.t.toFixed(1)} s
              </div>
            </div>
          )}
          {sky && skyChart ? (
            <Chart t={t} spec={CH_S} ts={skyChart.ts} cam={skyChart.cam} bird={skyChart.yel} />
          ) : RH && t >= T_RET ? (
            <Chart t={t} spec={CH_R} ts={RH.t.slice(10)} cam={RH.d.slice(10).map((d) => Math.max(0.5, d))} />
          ) : M8 ? (
            <Chart t={t} spec={CH_B} ts={M8.t} cam={M8.cam_h} bird={M8.bird_h} />
          ) : (
            <Chart t={t} spec={CH_A} ts={D.model.t} cam={D.model.cam_h} bird={D.model.bird_h} />
          )}
          {info.split != null && (
            <svg width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0}}>
              <line x1={0} x2={34} y1={info.split * 1080} y2={info.split * 1080} stroke="#4FD8FF" strokeWidth={3} />
              <line x1={1886} x2={1920} y1={info.split * 1080} y2={info.split * 1080} stroke="#4FD8FF" strokeWidth={3} />
              <text x={42} y={info.split * 1080 + 6} fontSize={17} fill="#4FD8FF" fontFamily={SANS}>水线 {(info.split * 100).toFixed(0)}%</text>
            </svg>
          )}
          <Timeline t={t} />
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};
