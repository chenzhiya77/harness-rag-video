/**
 * 第 32 轮 · 新时间表（约 73 s）。成片现在的画面都是按旧章节时间（0–68 s）算的；这里给出「新时间 → 旧时间」的映射，
 * 重排的 animatic（Ch2Animatic32）用它去问 Ch2Camp / Ch2Final 要画面。节点在 timemap.json（scripts/sfx_ch2_r32.py 也读它），
 * 中间走单调三次（PCHIP，和 ch2camp/model.ts 的镜头同一个插值）：每段的快慢连着变，不会倒着走。
 * 每一镜重做以后，它自己的模型直接按新时间写，这张表里对应的那一段就退掉。
 */
import {pchip} from '../ch2camp/model';
import MAP from './timemap.json';

export const NEW_S: number = MAP.dur;
export const NEW_FPS = 60;
const KN = MAP.knots as number[][];
const kNew = KN.map((k) => k[0]);
const kOld = KN.map((k) => k[1]);
const f = pchip(kNew, kOld);

/** old chapter time (0–68 s) shown at new time t (0–73 s) */
export const oldOf = (t: number) => f(t);
/** how fast the old clock runs at new time t (old s per new s) */
export const rateAt = (t: number, h = 1e-3) => (f(Math.min(NEW_S, t + h)) - f(Math.max(0, t - h))) / (Math.min(NEW_S, t + h) - Math.max(0, t - h));
/** new time at which old time T shows (the map is monotone: bisection) */
export const newOf = (T: number) => {
  let lo = 0, hi = NEW_S;
  for (let i = 0; i < 60; i++) {
    const mid = (lo + hi) / 2;
    if (f(mid) < T) lo = mid;
    else hi = mid;
  }
  return (lo + hi) / 2;
};

/** the camp's own motion (flames, sparks, drifting sand and smoke) runs on the real clock, in phase with its keyframe:
 *  F0b (old 3.0 s) for the question, F11 (old 64.8 s) for the answer — so a held answer is not a slow-motion fire */
const N_F0B = newOf(3.0);
const N_F11 = newOf(64.8);
export const ambOf = (t: number) => (oldOf(t) < 30 ? 3.0 + (t - N_F0B) : 64.8 + (t - N_F11));

/** S11: 0 → 1 through the answer's hold (the sentence is out at old 64.45 s, the bubble shrinks from old 65.2 s); undefined before the answer */
const N_DONE = newOf(64.45);
const N_SHRINK = newOf(65.2);
export const holdOf = (t: number) => (oldOf(t) < 62.2 ? undefined : Math.min(1, Math.max(0, (t - N_DONE) / (N_SHRINK - N_DONE))));

export type Shot = {id: string; a: number; b: number; name: string};
export const SHOTS = MAP.shots as Shot[];
export const SUBS32 = MAP.subs as {a: number; b: number; text: string}[];
export const GAUGE = MAP.gauge as {
  show: number[];
  depth: number[][];
  layers: {name: string; hint: string; on: number[]; gold: number}[];
};
const gDepth = pchip(GAUGE.depth.map((k) => k[0]), GAUGE.depth.map((k) => k[1]));
/** where the marker sits on the gauge: 1 = 切片, 2 = 实体, 3 = Wiki */
export const gaugeDepth = (t: number) => gDepth(t);
