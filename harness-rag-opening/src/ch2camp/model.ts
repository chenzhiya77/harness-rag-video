/**
 * 第二章 · 崖顶篝火的 2.5D 段（Ch2Camp）的镜头模型和时间轴（ch2_design §4 的 0–6 s、62.2–68 s；第 27 轮）
 *
 * 坐标：以 F0b（0:03）的镜头为原点，X 往右、Y 往上、Z 往前，单位米。镜头平视，视平线 y 470、焦距 1228 px、离地 1.6 m
 * （和 camp24.py / camp25_env.py、拆层的 ask_layers.json 同一个镜头模型）。镜头只平移（加一个整体的画面平移当小角度的转动），
 * 每层按自己的深度动：广告牌按 d / (d − Z) 缩放，地面逐行按深度，问题文字从用户头上 2.2 m 斜到小黄鸭眼睛 4.6 m。
 *
 * 0–1.6 s 升过崖沿（第 27 轮定的 A：先贴近崖壁，再升过崖沿，docs/img/r27_rise.jpg）：
 *   第一章末帧拆成几部分，都当广告牌摆进同一个世界——从 P0 看过去正好是第一章第 1919 帧（F0）；
 *   营地离 P0 约 210 m（营地小剪影的大小和营地分层对得上），崖壁在 Z = 2 m，P0 在崖沿上方约 26 m。
 *   镜头从 P0 推向崖壁、沉到崖沿下方（崖沿升过远处的地，第一章的远景在这里换成营地的层），再升过崖沿，接 F0b 的慢推。
 */
export const F = 1228;
export const HOR = 470;
export const CX = 960;
export const HC = 1.6;
export const W = 1920;
export const H = 1080;
export const FPS = 30;
/** 章节时间：2.5D 的两段 */
export const SEG_A: [number, number] = [0, 6];
export const SEG_B: [number, number] = [62.2, 68];
export const DURATION_S = 68;

export type Vec3 = {x: number; y: number; z: number};

// ---------------------------------------------------------------- monotone cubic (PCHIP, like scipy): no overshoot, flat where the keys turn
export const pchip = (ts: number[], ys: number[]) => {
  const n = ts.length;
  const h = ts.slice(1).map((t, i) => t - ts[i]);
  const d = h.map((hh, i) => (ys[i + 1] - ys[i]) / hh);
  const m = new Array<number>(n).fill(0);
  for (let k = 1; k < n - 1; k++) {
    if (d[k - 1] * d[k] <= 0) continue;
    const w1 = 2 * h[k] + h[k - 1];
    const w2 = h[k] + 2 * h[k - 1];
    m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k]);
  }
  const end = (h0: number, h1: number, d0: number, d1: number) => {
    let e = ((2 * h0 + h1) * d0 - h0 * d1) / (h0 + h1);
    if (Math.sign(e) !== Math.sign(d0)) e = 0;
    else if (Math.sign(d0) !== Math.sign(d1) && Math.abs(e) > Math.abs(3 * d0)) e = 3 * d0;
    return e;
  };
  if (n > 2) {
    m[0] = end(h[0], h[1], d[0], d[1]);
    m[n - 1] = end(h[n - 2], h[n - 3], d[n - 2], d[n - 3]);
  } else {
    m[0] = m[1] = d[0];
  }
  return (t: number) => {
    if (t <= ts[0]) return ys[0];
    if (t >= ts[n - 1]) return ys[n - 1];
    let k = 0;
    while (t > ts[k + 1]) k++;
    const u = (t - ts[k]) / h[k];
    const u2 = u * u;
    const u3 = u2 * u;
    return (2 * u3 - 3 * u2 + 1) * ys[k] + (u3 - 2 * u2 + u) * h[k] * m[k] + (-2 * u3 + 3 * u2) * ys[k + 1] + (u3 - u2) * h[k] * m[k + 1];
  };
};
export const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const sstep = (a: number, b: number, x: number) => {
  const u = clamp((x - a) / (b - a));
  return u * u * (3 - 2 * u);
};

// ---------------------------------------------------------------- where chapter 1's last frame sits in the camp's world
/** the fire in F0b: (1150, 936) on the ground, depth 4.22 m */
const FIRE_Z = 4.216;
const FIRE_X = ((1150 - CX) * FIRE_Z) / F;
/** chapter 1's camp: the fire at x 1092, the rim under it at y 625.6 (Finale.tsx rimY) */
const CH1_FIRE_X = 1092;
const CH1_RIM_Y = 625.6;
/** how far the camp is from P0: the camp layers' figures match chapter 1's little silhouettes at about this distance
 *  (duck 1.68 m ↔ 8 px, horse 2.9 m ↔ 20 px, user 1.41 m ↔ 8.5 px → 258 / 178 / 204 m) */
const CAMP_DIST = 210;
/** the cliff face of chapter 1 as one billboard: Z = 2 m (the rim straight ahead of F0b is at 2.54 m, under the user 1.5 m) */
export const CLIFF_Z = 2.0;
export const P0: Vec3 = (() => {
  const z = FIRE_Z - CAMP_DIST;
  const x = FIRE_X - ((CH1_FIRE_X - CX) * CAMP_DIST) / F;
  const y = -HC + ((CH1_RIM_Y - HOR) * (CLIFF_Z - z)) / F;
  return {x, y, z};
})();
/** chapter 1 parts: depth from P0 (m); 'screen' = stays on the screen */
export const CH1_DEPTH = {
  land: 600,
  cliff: CLIFF_Z - P0.z,
  ridge: 50,
};
/** metres per chapter-1 pixel on the cliff face */
export const CH1_M_PER_PX = CH1_DEPTH.cliff / F;

/** a chapter-1 billboard (depth D from P0) seen from camera c: CSS matrix(s, 0, 0, s, tx, ty) with transform-origin 0 0; null = behind the camera */
export const ch1Xf = (D: number, c: Vec3, pan: [number, number] = [0, 0]) => {
  const zr = P0.z + D - c.z;
  if (zr < 0.5) return null;
  const s = D / zr;
  return {s, tx: CX * (1 - s) + (F * (P0.x - c.x)) / zr + pan[0], ty: HOR * (1 - s) + (F * (c.y - P0.y)) / zr + pan[1]};
};

// ---------------------------------------------------------------- the camera
/** 0–3.2 s: from P0 in to the cliff (below the rim), up over the rim, then the slow push through F0b (3.0 s) */
const RISE_KEYS = {
  t: [0, 0.15, 0.4, 0.62, 0.85, 1.05, 1.3, 1.6, 3.0, 3.2],
  x: [P0.x, P0.x, -4.0, -1.4, -0.6, -0.25, -0.06, 0, 0, 0],
  y: [P0.y, P0.y, -2.3, -3.3, -2.6, -1.2, -0.35, 0, 0, 0],
  z: [P0.z, P0.z, -32, -10, -4.2, -2.0, -0.75, -0.22, 0, 0.031],
};
/** z is eased in log(Z_REF − z): the approach slows down in proportion to how near the camp is (a fly-in, not a linear slide) */
const Z_REF = 6;
const riseX = pchip(RISE_KEYS.t, RISE_KEYS.x);
const riseY = pchip(RISE_KEYS.t, RISE_KEYS.y);
const riseLD = pchip(RISE_KEYS.t, RISE_KEYS.z.map((z) => Math.log(Z_REF - z)));
export const T_HOLD = RISE_KEYS.t[1];

export type CamState = {c: Vec3; pan: [number, number]};

// ---------------------------------------------------------------- 3.2–6.0 s: the push into the duck's right eye (round 27 step 4)
/** the 呆萌 right eye in F0b (camp24 EYE_DAIMENG: top-left 873.56, 608.8, 34.05 × 36.6 px) on the duck's billboard (foot y 882 → 4.769 m) */
export const DUCK_Z = (F * HC) / (882 - HOR);
export const EYE_PX: [number, number] = [873.56 + 34.05 / 2, 608.8 + 36.6 / 2];
export const EYE_R_PX: [number, number] = [34.05 / 2, 36.6 / 2];
/** the eye's centre in the camp's world (m, from F0b's camera) */
export const EYE_W: Vec3 = {x: ((EYE_PX[0] - CX) * DUCK_Z) / F, y: (-(EYE_PX[1] - HOR) * DUCK_Z) / F, z: DUCK_Z};
export const CATCH = 3.2;
export const PUSH = 4.2;
/** the pupil's black fills the frame */
export const BLACK = 5.93;
const C32: Vec3 = {x: 0, y: 0, z: 0.031};
const O32 = {x: C32.x - EYE_W.x, y: C32.y - EYE_W.y};
const D32 = Math.hypot(O32.x, O32.y, EYE_W.z - C32.z);
/** the slow push's rate (log distance per s) carries on to 4.2 s; then it speeds up all the way, r0 + (r1 − r0) u^P,
 *  so that the eye nearly fills the frame at 5.7 s (0.20 m), fills it edge to edge at 5.85 s (0.09 m) and the black of the pupil
 *  has it all at 5.93 s (0.06 m); on into the black after that */
const R0 = (0.155 * (EYE_W.z - C32.z)) / D32 / D32;
const P_ACC = 1.25;
const D_BLACK = 0.06;
const R1 = R0 + ((Math.log(D32 / D_BLACK) - R0 * (BLACK - CATCH)) * (P_ACC + 1)) / (BLACK - PUSH);
const logDist = (t: number) => {
  let R = R0 * (Math.min(t, BLACK) - CATCH);
  if (t > PUSH) R += ((R1 - R0) * (BLACK - PUSH) * Math.pow(Math.min(1, (t - PUSH) / (BLACK - PUSH)), P_ACC + 1)) / (P_ACC + 1);
  if (t > BLACK) R += R1 * (t - BLACK);
  return Math.log(D32) - R;
};
/** distance from the camera to the eye */
export const eyeDist = (t: number) => (t <= CATCH ? D32 : Math.exp(logDist(t)));
const pushAt = (t: number): CamState => {
  const d = eyeDist(t);
  // sideways the camera closes on the eye faster than it nears it (offset ∝ d²), so the eye drifts to the middle of the picture
  // (to the eye line, y 470) as it grows; 3.2–5.2 s it first rises a little and veers left, like the words' arc
  const b = sstep(CATCH, 3.8, t);
  const k = 1 - b * (1 - (d / D32) ** 2);
  const u = sstep(CATCH, 5.2, t);
  const rise = 0.07 * 4 * u * (1 - u);
  const ox = O32.x * k - 0.03 * 4 * u * (1 - u);
  const oy = O32.y * k + rise;
  const dz = Math.sqrt(Math.max(1e-8, d * d - ox * ox - oy * oy));
  // the last half second the picture also tilts down a little (a pan of the whole picture), so the eye ends in the middle (y 540)
  return {c: {x: EYE_W.x + ox, y: EYE_W.y + oy, z: EYE_W.z - dz}, pan: [0, 70 * sstep(5.45, 5.85, t)]};
};

// ---------------------------------------------------------------- 62.2–68 s: out of the eye, the answer, back to the wide shot (step 5)
/** out of the pupil's black at 62.2 s; F11 at 64.8 s; back along the 0–1.6 s path 65.2–66.6 s; F12 (Ch2Bookend's end) from 66.6 s */
export const OUT0 = 62.2;
export const KEY_B = 64.8;
export const BACK0 = 65.2;
export const BACK1 = 66.6;
/** the way out (round 27 decision 4: the push run backwards, a hard brake in front of the fire — the speed halves every 0.3 s — and
 *  a stop on the over-the-shoulder pose): from 0.045 m off the eye the speed ramps to 6 m/s by 62.5 s, cruises, then brakes and lands
 *  on F11's pose (F0b's camera) at 64.8 s */
const V_OUT = 6.0;
const HALF = 0.3;
/** F11's pose is F0b's camera (the origin) */
const O_F11 = {x: -EYE_W.x, y: -EYE_W.y};
const D_F11 = Math.hypot(O_F11.x, O_F11.y, EYE_W.z);
const TAU_OUT = HALF / Math.LN2;
const D_OUT0 = 0.045;
const outDist = (() => {
  const ramp = (t: number) => {
    // ∫ V sstep(62.2, 62.5) from 62.2 to t
    const u = clamp((t - OUT0) / 0.3);
    return V_OUT * 0.3 * (u * u * u - (u * u * u * u) / 2);
  };
  const dist = (t: number, tb: number) => {
    if (t <= tb) return ramp(Math.min(t, OUT0 + 0.3)) + V_OUT * Math.max(0, t - OUT0 - 0.3);
    return ramp(OUT0 + 0.3) + V_OUT * (tb - OUT0 - 0.3) + V_OUT * TAU_OUT * (1 - Math.pow(2, -(t - tb) / HALF));
  };
  let lo = OUT0 + 0.3, hi = KEY_B;
  for (let i = 0; i < 60; i++) {
    const mid = (lo + hi) / 2;
    if (D_OUT0 + dist(KEY_B, mid) < D_F11) lo = mid;
    else hi = mid;
  }
  const tb = (lo + hi) / 2;
  return (t: number) => (t >= KEY_B ? D_F11 : D_OUT0 + dist(Math.max(OUT0, t), tb));
})();
const outAt = (t: number): CamState => {
  const d = outDist(t);
  const k = (d / D_F11) ** 2;
  const ox = O_F11.x * k, oy = O_F11.y * k;
  const dz = Math.sqrt(Math.max(1e-8, d * d - ox * ox - oy * oy));
  return {c: {x: EYE_W.x + ox, y: EYE_W.y + oy, z: EYE_W.z - dz}, pan: [0, 70 * (1 - sstep(0.3, 1.2, d))]};
};
/** 65.2–66.6 s: the 0–1.6 s path run backwards (from F11's pose instead of the 1.6 s one); tauB = the rise's time it is at */
// (a last key just past 66.6 s on P0 again, like the rise's hold at 0–0.15 s: the camera comes to rest there instead of arriving at speed)
const BACK_TAU = [1.6, 1.3, 1.05, 0.85, 0.62, 0.4, 0.15, 0.15];
const BACK_T = BACK_TAU.map((tau, i) => (i === BACK_TAU.length - 1 ? BACK1 + 0.15 : BACK0 + ((1.6 - tau) * (BACK1 - BACK0)) / (1.6 - 0.15)));
const backKey = (tau: number, i: number, keys: number[]) => (i === 0 ? 0 : keys[RISE_KEYS.t.indexOf(tau)]);
const backX = pchip(BACK_T, BACK_TAU.map((tau, i) => backKey(tau, i, RISE_KEYS.x)));
const backY = pchip(BACK_T, BACK_TAU.map((tau, i) => backKey(tau, i, RISE_KEYS.y)));
const backLD = pchip(BACK_T, BACK_TAU.map((tau, i) => Math.log(Z_REF - backKey(tau, i, RISE_KEYS.z))));
export const tauB = (t: number) => 1.6 - ((clamp(t, BACK0, BACK1) - BACK0) * (1.6 - 0.15)) / (BACK1 - BACK0);

export const camAt = (t: number): CamState => {
  if (t <= 3.2) return {c: {x: riseX(t), y: riseY(t), z: Z_REF - Math.exp(riseLD(t))}, pan: [0, 0]};
  if (t < OUT0) return pushAt(t);
  if (t < KEY_B) return outAt(t);
  if (t < BACK0) return {c: {x: 0, y: 0, z: 0}, pan: [0, 0]};
  if (t < BACK1) return {c: {x: backX(t), y: backY(t), z: Z_REF - Math.exp(backLD(t))}, pan: [0, 0]};
  return {c: {...P0}, pan: [0, 0]};
};

// ---------------------------------------------------------------- 0–1.6 s: who is on screen when
export const RISE = {
  /** chapter 1 parts (DOM) */
  ch1Title: (t: number) => 1 - sstep(0.15, 0.45, t),
  ch1Cliff: (t: number) => 1 - sstep(0.5, 0.58, t),
  ch1Tower: (t: number) => 1 - sstep(0.72, 0.82, t),
  ch1Camp: (t: number) => 1 - sstep(0.42, 0.52, t),
  ch1Finish: (t: number) => 1 - sstep(0.45, 0.9, t),
  /** chapter 1 sky + far land, drawn in the camp canvas under the camp's sky */
  ch1Land: (t: number) => (t < 0.5 ? 1 : 0),
  /** the camp's layers */
  campSky: (t: number) => sstep(0.35, 0.75, t),
  campFigures: (t: number) => sstep(0.42, 0.52, t),
  campSea: (t: number) => (t < 0.5 ? 0 : 1),
  campNotch: (t: number) => sstep(1.3, 1.55, t),
  campText: (t: number) => sstep(1.6, 2.0, t),
  /** #02 / #07 (the two amber stars over the fire) aren't in chapter 1's frame: they come through faintly while we rise (§4) */
  amber: (t: number) => sstep(0.6, 1.5, t),
  wall: (t: number) => sstep(0.48, 0.56, t) * (1 - sstep(1.35, 1.6, t)),
  campFinish: (t: number) => sstep(0.45, 0.9, t),
};
