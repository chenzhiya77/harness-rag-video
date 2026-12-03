/**
 * 第二章 · 第 32 轮的重排 animatic（0–73 s，60 fps）：画面还是现在的成片（Ch2Camp + Ch2Final），只是按新时间表走——
 * 每一帧先把新时间换成旧章节时间（timemap.ts），再问两条合成要那一刻的画面；篝火段自己的动作（火苗、火星、风）另走真实时间。
 * 用来先看节奏和文案，画面一镜都没重做。这一层自己画：
 *  - 四句字幕（方案甲：「……之下，是……」），各落在那一层「看」的那一拍；篝火段不上字幕
 *  - 左缘的深度计（提案画在右缘；切片卡和 Wiki 页都贴着右边，挪到左边）：切片 / 实体 / Wiki 三个点，进到哪一层那一格亮一下、带一行小字，回程从下往上逐格变金
 *  - 左上角一行时间码（新时间 · 镜头 · 旧时间 · 快慢）
 * 临时声音：public/sfx_ch2_r32.wav（scripts/sfx_ch2_r32.py：原来那份合成，事件按同一张表挪到新时间）。
 */
import React from 'react';
import {AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {Ch1Mute} from '../chapter1/layers';
import {Ch2Camp} from '../ch2camp/Ch2Camp';
import {Ch2Final, FINAL_T0, FINAL_T1} from '../ch2final/Ch2Final';
import {GAUGE, SHOTS, SUBS32, ambOf, gaugeDepth, holdOf, newOf, oldOf, rateAt} from './timemap';

const SANS = '"Noto Sans SC", "Noto Sans CJK SC", sans-serif';
const MONO = '"Liberation Mono", "Consolas", monospace';
const W = 1920, H = 1080;

const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const sstep = (a: number, b: number, x: number) => {
  const u = clamp((x - a) / (b - a));
  return u * u * (3 - 2 * u);
};
const win = (t: number, a: number, b: number, fi = 0.3, fo = 0.35) => sstep(a, a + fi, t) * (1 - sstep(b - fo, b, t));
const SHADOW = '0 2px 16px rgba(6,5,20,0.85), 0 0 4px rgba(6,5,20,0.9)';

/** one of the four lines: 46 px, no pill (pill = the keyframes' capsule, for comparison), over a soft band so it holds on bright frames */
const Sub: React.FC<{text: string; o: number; pill: boolean}> = ({text, o, pill}) =>
  o <= 0.002 ? null : (
    <AbsoluteFill style={{opacity: o}}>
      {pill ? null : <div style={{position: 'absolute', left: 0, right: 0, bottom: 0, height: 250, background: 'linear-gradient(to bottom, rgba(6,5,20,0) 0%, rgba(6,5,20,0.42) 70%, rgba(6,5,20,0.5) 100%)'}} />}
      <div style={{position: 'absolute', left: 0, right: 0, top: H - 150, display: 'flex', justifyContent: 'center'}}>
        <div
          style={{
            fontFamily: SANS, fontWeight: 500, fontSize: 46, lineHeight: '64px', letterSpacing: '0.06em', color: 'rgba(250,246,255,0.97)',
            ...(pill ? {background: 'rgba(10,8,28,0.59)', borderRadius: 40, padding: '8px 38px'} : {textShadow: SHADOW}),
          }}
        >
          {text}
        </div>
      </div>
    </AbsoluteFill>
  );

const GX = 64, GY = 540, GSTEP = 96;
const DIM = 'rgba(236,232,255,0.5)', LIT = '#F6F2FF', GOLD = '#FFCE6E';
/** the way back starts with S10 (the marker turns round and goes gold) */
const RETURN_T = SHOTS.find((s) => s.id === 'S10')?.a ?? 56.5;

/** the depth gauge: where in the three layers the question is. On the left edge (the proposal drew it on the right, but the slice's card
 *  and the wiki page both sit against the right edge) */
const Gauge: React.FC<{t: number}> = ({t}) => {
  const [a0, a1, b0, b1] = GAUGE.show;
  const o = sstep(a0, a1, t) * (1 - sstep(b0, b1, t));
  if (o <= 0.002) return null;
  const d = gaugeDepth(t);
  const my = GY + (d - 2) * GSTEP;
  const rising = t >= RETURN_T;
  return (
    <AbsoluteFill style={{opacity: o}}>
      <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0}}>
        <defs>
          <filter id="g32sh" x="-50%" y="-50%" width="200%" height="200%">
            <feDropShadow dx={0} dy={1} stdDeviation={5} floodColor="#06051A" floodOpacity={0.9} />
          </filter>
        </defs>
        <g filter="url(#g32sh)">
          <line x1={GX} y1={GY - GSTEP - 30} x2={GX} y2={GY + GSTEP + 30} stroke="rgba(236,232,255,0.38)" strokeWidth={2} />
          {GAUGE.layers.map((L, i) => {
            const y = GY + (i - 1) * GSTEP;
            const on = win(t, L.on[0], L.on[1]);
            const gold = sstep(L.gold, L.gold + 0.25, t);
            const near = clamp(1 - Math.abs(d - (i + 1)) / 0.5);            // the marker is at this layer
            const col = gold > 0.5 ? GOLD : on > 0.5 || near > 0.5 ? LIT : DIM;
            const r = 5 + 3 * Math.max(on, gold * (1 - sstep(L.gold + 0.25, L.gold + 0.9, t)));
            return (
              <g key={L.name}>
                <circle cx={GX} cy={y} r={r} fill={col} />
                <text x={GX + 22} y={y + (on > 0.02 ? -6 : 10)} textAnchor="start" fontFamily={SANS} fontSize={26 + 8 * on} fontWeight={on > 0.5 || gold > 0.5 ? 700 : 500} fill={col}>
                  {L.name}
                </text>
                {on > 0.02 ? (
                  <text x={GX + 22} y={y + 32} textAnchor="start" fontFamily={SANS} fontSize={30} fontWeight={400} fill={LIT} opacity={on}>
                    {L.hint}
                  </text>
                ) : null}
              </g>
            );
          })}
          {/* the marker: pointing down while the question sinks, up (gold) on the way back */}
          <path d={rising ? `M ${GX - 30} ${my + 9} l 8 -17 l 8 17 z` : `M ${GX - 30} ${my - 9} l 8 17 l 8 -17 z`} fill={rising ? GOLD : LIT} />
        </g>
      </svg>
    </AbsoluteFill>
  );
};

const fmtT = (t: number) => {
  const m = Math.floor(t / 60);
  return `${m}:${(t - 60 * m).toFixed(2).padStart(5, '0')}`;
};

const Timecode: React.FC<{t: number; tOld: number}> = ({t, tOld}) => {
  const shot = SHOTS.find((s) => t >= s.a - 1e-9 && t < s.b) ?? SHOTS[SHOTS.length - 1];
  return (
    <div style={{position: 'absolute', left: 28, top: 22, padding: '5px 14px 6px', background: 'rgba(11,10,28,0.5)', borderRadius: 8, display: 'flex', alignItems: 'baseline', gap: 12}}>
      <span style={{fontFamily: MONO, fontSize: 24, color: '#ECE8FF'}}>{fmtT(t)}</span>
      <span style={{fontFamily: SANS, fontSize: 19, fontWeight: 700, color: '#FFC878'}}>{shot.id}</span>
      <span style={{fontFamily: SANS, fontSize: 19, color: '#C9C2F4'}}>{shot.name}</span>
      <span style={{fontFamily: SANS, fontSize: 15, color: '#8E88B8'}}>{`旧 ${tOld.toFixed(2)} s · ×${rateAt(t).toFixed(2)}`}</span>
    </div>
  );
};

/** r32 第 11 步（s8）：画面在新时间里的「震」——叶子弹回时轻轻一下，入水（停 3 帧那一刻）重重一下；同时放大一点（盖住挪出来的边） */
const S8_REL = newOf(45.556), S8_HIT = newOf(49.488);
function s8Jolt(t: number): {dx: number; dy: number; s: number} {
  let dx = 0, dy = 0, s = 1;
  const a = t - S8_REL;
  if (a >= 0 && a < 0.8) { const e = Math.exp(-a / 0.08); dy += 6 * e * Math.sin(2 * Math.PI * 14 * a); s += 0.012 * Math.exp(-a / 0.15); }
  const b = t - S8_HIT;
  if (b >= 0 && b < 1.5) { const e = Math.exp(-b / 0.11); dy += 14 * e * Math.cos(2 * Math.PI * 12 * b); dx += 8 * e * Math.sin(2 * Math.PI * 9 * b); s += 0.03 * Math.exp(-b / 0.25); }
  return {dx, dy, s};
}

/** tc: 左上角的时间码；subs: 四句字幕；pill: 字幕带底条（对比用）；gauge: 深度计；grain: 两条合成的颗粒；audio: 临时声音；
 *  ans32: 回答用新版式（S11，Ch2Camp 的 ans32），关掉是原来的胶囊；m32: 30 s 下坠的贴背跟坠（S6，Ch2Final 的 m32，定稿，默认开），
 *  关掉（false）是原来的出云俯冲和原地掉头；开着时临时声音用 sfx_ch2_r32_rider.wav；
 *  reads: S4 读切片、S9 读页不再停着（src/ch2r32/reads.ts；用户「Keep both」，默认开）；三样都开着（默认）时声音用 sfx_ch2_r32_final.wav（scripts/sfx_ch2_r32_build.py）；
 *  s8: S8 掠月的力量（第 11 步，Ch2Final 的 s8 = 50 / 70 mm 两档推拉变焦；0 关；用户挑了 50 mm，默认开），开着时画面带起跳、入水的震，声音用 sfx_ch2_r32_s8.wav；
 *  s2: 第 33 轮 · S2 问题成星「问号点火，收字成环」，镜头「跟着它飞」（src/ch2r32/s2.ts）；s2deep: 第 3 步的深空层；s2fx: 第 4 步的尾流、近处的尘、
 *  弓形光（后两样要 s2 开着）。用户「做收尾」后三样默认开；sfx_ch2_r32_final.wav 也按新的 S2 出（scripts/sfx_ch2_r32_build.py，S2=1 是默认；
 *  要和关掉 s2 的画面对照，用 S2=0 SFX_PUB=某个目录 另出一份）；
 *  s3fx: 第 34 轮 · S3 穿旋臂的逆光（src/ch2r32/s3.ts；镜头是原来的：贴身镜头、近处的尘、共鸣用户看了都不要）；
 *  m81: 第 35 轮 · 星系换成 M81 的可见光版（src/ch2r32/m81.ts，ch2_concept/m35_gal.py：v5 命中区域、v7 中距离的臂化成星、
 *  v8 核球立起来和内盘加厚、v9 镜头下面的地面星和成串的粉结）。用户「做这一轮的收尾」（11-28）后 s3fx、m81 默认开 */
export const Ch2Animatic32: React.FC<{tc?: boolean; subs?: boolean; pill?: boolean; gauge?: boolean; grain?: boolean; audio?: boolean; ans32?: boolean; m32?: boolean | string; s8?: number; reads?: boolean; s2?: boolean; s2deep?: boolean; s2fx?: boolean; s3fx?: boolean; m81?: boolean}> = ({
  tc = true,
  subs = true,
  pill = false,
  gauge = true,
  grain = true,
  audio = true,
  ans32 = true,
  m32 = 'rider',
  s8 = 50,
  reads = true,
  s2 = true,
  s2deep = true,
  s2fx = true,
  s3fx = true,
  m81 = true,
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const tOld = oldOf(t);
  const camp = tOld < FINAL_T0 - 1e-9 || tOld >= FINAL_T1 - 1e-9;
  const sub = subs ? SUBS32.find((s) => t >= s.a && t < s.b) : undefined;
  const J = s8 ? s8Jolt(t) : null;
  const jolt = J && (J.dx !== 0 || J.dy !== 0 || J.s !== 1) ? {transform: `translate(${J.dx.toFixed(2)}px, ${J.dy.toFixed(2)}px) scale(${J.s.toFixed(5)})`} : undefined;
  return (
    <AbsoluteFill style={{background: '#000'}}>
      {camp ? (
        <Ch1Mute.Provider value>
          <Ch2Camp hud={false} grain={grain} subs={false} hang clock={{t: tOld, amb: ambOf(t), hold: ans32 ? holdOf(t) : undefined, real: newOf}} ans32={ans32} />
        </Ch1Mute.Provider>
      ) : (
        <AbsoluteFill style={jolt}>
          <Ch2Final grain={grain} time={tOld} m32={m32} s8={s8} reads={reads} s2={s2} s2deep={s2deep} s2fx={s2fx} s3fx={s3fx} m81={m81} />
        </AbsoluteFill>
      )}
      {sub ? <Sub text={sub.text} o={win(t, sub.a, sub.b, 0.3, 0.3)} pill={pill} /> : null}
      {gauge ? <Gauge t={t} /> : null}
      {tc ? <Timecode t={t} tOld={tOld} /> : null}
      {audio ? <Audio src={staticFile(s8 && reads && m32 ? 'sfx_ch2_r32_final.wav' : s8 ? 'sfx_ch2_r32_s8.wav' : m32 ? 'sfx_ch2_r32_rider.wav' : 'sfx_ch2_r32.wav')} /> : null}
    </AbsoluteFill>
  );
};
