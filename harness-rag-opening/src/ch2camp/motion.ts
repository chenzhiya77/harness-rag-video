/**
 * Ch2Camp · 营地里自己会动的东西（第 27 轮续三）：火苗换帧、火光和马灯的光闪、围巾飘、火星，以及各层的流动、闪烁参数。
 * 约定：在关键帧时刻 T_KEY（3.0 s = F0b）每样东西都正好是关键帧的样子——火苗第 0 帧、闪动 1、火星在 F0b 画的位置，
 * 所以 3.0 s 的画面就是 F0b；其余时刻围着它动。
 * 第 4 步（3.2 s 接住）：小黄鸭换「呆萌」圆眼、马「惊讶」3.2–3.5 s（camp27_layers 渲的表情帧），马灯火苗跳一下（×1.6，0.25 s）。
 * 第 5 步（62.2–68 s 回答）：同一套动作以 F11（64.8 s）为准——那一刻火苗第 0 帧、闪动 1、火星在 F11（= F0b）画的位置；
 *   出字时小黄鸭说话（嘴半开 / 全开两帧换着），说完「眯眼笑」，马「开心」；马灯落回平稳；#02 / #07 先是 F11 的亮度（0.62 / 0.42），
 *   65.2 s 起再变亮
 */
import type {LayerDraw, Motion, SparkDraw} from './gl';
import {BACK0, CATCH, OUT0} from './model';
import {A_KEY, A_T} from './answer';

export const T_KEY = 3.0;
/** the keyframe of the segment t is in: F0b (3.0 s) for 0–6 s, F11 (64.8 s) for 62.2–68 s */
export const keyOf = (t: number) => (t < 30 ? T_KEY : A_KEY);
const FIRE_FPS = 30;          // 60 frames: a 2 s loop at the video rate (round 27 decision 2)
const SCARF_FPS = 14;         // 12 frames: a 0.86 s flutter
const mod = (a: number, n: number) => ((a % n) + n) % n;
const hash = (k: number) => {
  const s = Math.sin(k * 127.1 + 311.7) * 43758.5453;
  return s - Math.floor(s);
};

export const fireFrame = (t: number, n = 60) => mod(Math.round((t - keyOf(t)) * FIRE_FPS), n);
export const scarfFrame = (t: number, n = 12) => mod(Math.round((t - keyOf(t)) * SCARF_FPS), n);

/** the firelight on everything follows the flames' brightness in the current frame (x 0.7: 0.94-1.01, the dips up to 6 %, round 27 decision 2) */
export const fireFlicker = (t: number, energy: number[]) => {
  if (!energy.length) return 1;
  const e = energy[fireFrame(t, energy.length)] / energy[0];
  return 1 + 0.7 * (e - 1);
};
const sstep = (a: number, b: number, x: number) => {
  const u = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return u * u * (3 - 2 * u);
};
/** the lantern's flame jumping when the duck catches the question (round 27 decision 2: x1.6 for 0.25 s; the horse is startled) */
export const lampJump = (t: number) => sstep(CATCH, CATCH + 0.04, t) * (1 - sstep(CATCH + 0.13, CATCH + 0.27, t));
/** the lantern: a slow, small waver (+-3 %), and the jump at 3.2 s */
export const lampFlicker = (t: number) => {
  const f = (x: number) => Math.sin(5.3 * x + 0.7) * Math.sin(3.1 * x);
  if (t >= OUT0) return 1;                       // during the answer the lantern's flame has settled (§4)
  return 1 + 0.03 * (f(t) - f(T_KEY)) + 0.6 * lampJump(t);
};

/** F0b's 36 sparks, each on a loop: at T_KEY every spark is where (and as bright as) F0b drew it (camp24.sparks: y = fire - 200 - 400 h,
 *  x = fire + N(0, 30 + 110 h) - 30 h, brightness (1 - h)^1.2); later laps get a new sideways spread, tilt and length */
export const sparksAt = (t: number, M: Motion, fire: [number, number]): SparkDraw[] => {
  const [fx, fy] = fire;
  const out: SparkDraw[] = [];
  M.sparks.forEach((s, k) => {
    const T = 1.6 + 0.8 * hash(k);
    const lap = (t - keyOf(t)) / T + s.h;
    const c = Math.floor(lap);
    const h = lap - c;
    if (h <= 0 || h >= 1) return;
    const A = s.amp / Math.pow(1 - s.h, 1.2);
    let xi = (s.x - fx + 30 * s.h) / (30 + 110 * s.h), ang = s.ang, ln = s.ln;
    if (c !== 0) {
      const u1 = Math.max(1e-6, hash(k * 7 + c * 13.1)), u2 = hash(k * 11 + c * 5.3);
      xi = Math.sqrt(-2 * Math.log(u1)) * Math.cos(2 * Math.PI * u2);
      ang = -Math.PI / 2 + 0.35 * (hash(k * 3 + c * 2.7) * 2 - 1) * 1.4;
      ln = 4 + 8 * hash(k * 5 + c * 9.9);
    }
    const fade = Math.min(1, h / 0.012);
    out.push({x: fx + xi * (30 + 110 * h) - 30 * h, y: fy - 200 - 400 * h, ang, ln, r: s.col[0], g: s.col[1], b: s.col[2], amp: A * Math.pow(1 - h, 1.2) * fade});
  });
  return out;
};

/** the duck's expression frames: 0 F0b's eyes, 1 呆萌 (caught), 2 / 3 呆萌 talking (beak half / wide open), 4 眯眼笑 (F11) */
export const duckFrame = (t: number) => {
  if (t < CATCH) return 0;
  if (t < OUT0) return 1;
  if (t >= A_T.done) return 4;
  if (t < A_T.flat) return 1;
  // talking while the words come out: closed, half, open, half … (~12 fps)
  return [1, 2, 3, 3, 2, 1][Math.floor((t - A_T.flat) * 12) % 6];
};
/** the horse: 1 惊讶 3.2–3.5 s; 2 开心 once the answer is out */
export const horseFrame = (t: number) => (t >= CATCH && t < CATCH + 0.3 ? 1 : t >= A_T.done ? 2 : 0);
/** #02 / #07: F0b's brightness, F11's (0.62 / 0.42 of it) during the answer, then brighter as we pull back (65.2–66.4 s) */
export const amberGain = (t: number) => (t < OUT0 ? 1 : (0.62 / 0.42) * (1 + 0.8 * Math.min(1, Math.max(0, (t - BACK0) / 1.2))));

/** each layer's motion at time t (merged into Ch2Camp's opacities); ta (r32): the clock the flames and the scarf run on
 *  (the story's own beats -- expressions, the lantern's jump, the caravan's walk -- stay on t) */
export const motionParams = (t: number, M: Motion | undefined, ta = t): Record<string, Partial<LayerDraw>> => {
  const energy = M?.fire_energy ?? [];
  const fK = fireFlicker(ta, energy) - 1;
  const lK = lampFlicker(t) - 1;
  const fFrame = fireFrame(ta, energy.length || 60);
  const fire = {fireK: fK, lampK: lK};
  return {
    sky: {fireK: fK},
    stars: {twinkle: 0.25},
    beacons: {flow: {amp: 0.35, scale: 7, vx: 6, vy: 18, tf: 0.6}},
    // ~1 px/s: F0b 3.0 s at x 1352, F11 64.8 s at 1290 (and 0.63 px higher, following the trough it walks along)
    caravan: {shiftX: ((t - T_KEY) * 62) / (A_KEY - T_KEY), shiftY: ((t - T_KEY) * 0.634) / (A_KEY - T_KEY)},
    seawisps: {flow: {amp: 0.6, scale: 10, vx: 40, vy: 4, tf: 0.8}},
    ground: fire,
    groundwisps: {flow: {amp: 0.6, scale: 10, vx: 45, vy: 3, tf: 0.8}},
    trickles: {kind: 'lipwall', flow: {amp: 0.5, scale: 6, vx: 10, vy: -30, tf: 1.0}},
    smoke: {flow: {amp: 0.35, scale: 28, vx: 25, vy: 100, tf: 0.3}, sway: {amp: 6, y0: 80, y1: 740, k: 0.02, w: 0.9}},   // puffs rise ~0.4 m/s at 4.8 m (§ round 27 decision 2)
    horse: {...fire, frame: horseFrame(t)},
    duck: {...fire, frame: duckFrame(t)},
    bedroll: fire,
    fire: {frame: fFrame, egain: energy.length ? energy[fFrame] / energy[0] : 1},
    wood: fire,
    user: {...fire, frame: scarfFrame(ta)},
  };
};
