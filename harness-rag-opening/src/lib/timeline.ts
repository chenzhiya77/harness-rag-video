/**
 * Single source of truth for timing.
 * Everything is authored in STORY seconds; a speed-ramp (slow-mo at the leap apex)
 * maps real (video) time -> story time, exactly like over-cranked film footage.
 */
import {clamp, hermite, lerp, smoothstep, frac} from './math';

export const FPS = 60;
export const W = 1920;
export const H = 1080;

// ---------------------------------------------------------------- beat sheet (story seconds)
export const BEAT = {
  fadeInEnd: 1.0,
  line1Start: 0.45,
  duckNotice: 1.55,
  duckCrouch: 2.05,
  drop: 2.35, // horse saddle is right below -> duck steps off, "？" lands
  hopEnd: 2.47,
  hangEnd: 2.7, // cartoon hang-time (flapping), then gravity wins
  land: 3.0,
  peelOut: 3.28,
  runStart: 3.42,
  runEnd: 4.18,
  takeoff: 4.26,
  mount: 4.9, // duck lands on the saddle; line 2 completes "旅程"
  gaitStart: 5.0,
  gaitEnd: 5.75,
  onward: 5.12,
  curtainStart: 5.45,
  camStop: 6.05,
  letterboxOpen: 6.3,
  end: 10.2,
};

// ---------------------------------------------------------------- speed ramp
export const SLOWMO = {apexStory: 4.766, halfWidth: 0.42, min: 0.3};
const K = 1 - SLOWMO.min;
const C_REAL = SLOWMO.apexStory + (K * SLOWMO.halfWidth) / 2;
export const realToStory = (t: number) => {
  const w = SLOWMO.halfWidth;
  const c = C_REAL;
  if (t <= c - w) return t;
  if (t >= c + w) return t - K * w;
  const u = (t - c) / w;
  return t - K * w * ((u + 1) / 2 + Math.sin(Math.PI * u) / (2 * Math.PI));
};
/** 1 = normal speed, SLOWMO.min at the apex */
export const timeSpeed = (tReal: number) => {
  const u = (tReal - C_REAL) / SLOWMO.halfWidth;
  if (Math.abs(u) >= 1) return 1;
  return 1 - (K * (1 + Math.cos(Math.PI * u))) / 2;
};
export const storyToReal = (s: number) => {
  let lo = s;
  let hi = s + K * SLOWMO.halfWidth + 0.01;
  for (let i = 0; i < 50; i++) {
    const m = (lo + hi) / 2;
    if (realToStory(m) < s) lo = m;
    else hi = m;
  }
  return (lo + hi) / 2;
};
export const DURATION_FRAMES = Math.ceil(storyToReal(BEAT.end) * FPS);

// ---------------------------------------------------------------- horse kinematics
export const GROUND_Y = 848; // hoof contact line (action plane)
export const DUCK_LANE_Y = 838; // duck runs on the far lane, slightly behind the horse
export const DUCK_PERCH = {x: 700, y: 395};
export const HORSE_WALK_V = 349;
export const HORSE_GALLOP_V = 1400;

export const horseSpeed = (T: number) =>
  lerp(HORSE_WALK_V, HORSE_GALLOP_V, smoothstep(BEAT.gaitStart, BEAT.gaitEnd, T));
/** 0 = walk, 1 = gallop */
export const gaitBlend = (T: number) => smoothstep(BEAT.gaitStart, BEAT.gaitStart + 0.55, T);
export const GAIT = {
  walk: {S: 140, beta: 0.62, lift: 34, offsets: {LH: 0, LF: 0.25, RH: 0.5, RF: 0.75}},
  gallop: {S: 150, beta: 0.32, lift: 58, offsets: {LH: 0, LF: 0.45, RH: 0.12, RF: 0.57}},
};
export const gaitParams = (T: number) => {
  const g = gaitBlend(T);
  const S = lerp(GAIT.walk.S, GAIT.gallop.S, g);
  const beta = lerp(GAIT.walk.beta, GAIT.gallop.beta, g);
  const v = horseSpeed(T);
  return {g, S, beta, v, f: (v * beta) / S, lift: lerp(GAIT.walk.lift, GAIT.gallop.lift, g)};
};

const DT = 1 / 600;
const N = Math.ceil((BEAT.end + 1) / DT) + 2;
const XH = new Float64Array(N);
const PHI = new Float64Array(N);
(() => {
  // x such that the saddle is exactly below the duck at the drop beat
  let x = DUCK_PERCH.x - HORSE_WALK_V * BEAT.drop;
  let phi = 0.18;
  for (let i = 0; i < N; i++) {
    XH[i] = x;
    PHI[i] = phi;
    const T = i * DT;
    const p = gaitParams(T);
    x += p.v * DT;
    phi += p.f * DT;
  }
})();
const sample = (arr: Float64Array, T: number) => {
  const f = clamp(T, 0, (N - 2) * DT) / DT;
  const i = Math.floor(f);
  return lerp(arr[i], arr[i + 1], f - i);
};
export const horseX = (T: number) => sample(XH, T);
export const horsePhase = (T: number) => sample(PHI, T);
/** story time at which phase reaches value (monotonic inverse) */
export const phaseToTime = (phi: number) => {
  let lo = 0;
  let hi = N - 2;
  while (hi - lo > 1) {
    const m = (lo + hi) >> 1;
    if (PHI[m] < phi) lo = m;
    else hi = m;
  }
  const a = PHI[lo];
  const b = PHI[hi];
  return (lo + (b === a ? 0 : (phi - a) / (b - a))) * DT;
};

/** body bob (px, +down) / pitch (deg, +nose down) / neck (deg) as function of gait */
export const horseBody = (T: number) => {
  const phi = horsePhase(T);
  const g = gaitBlend(T);
  const bobW = 2.6 * Math.cos(4 * Math.PI * phi);
  const pitchW = 1.0 * Math.sin(4 * Math.PI * phi);
  const neckW = 3.2 * Math.sin(4 * Math.PI * phi + 0.7);
  const bobG = -11 * Math.cos(2 * Math.PI * (phi - 0.95));
  const pitchG = -4.6 * Math.sin(2 * Math.PI * (phi + 0.03));
  const neckG = 6.5 * Math.sin(2 * Math.PI * (phi + 0.12));
  return {
    phi,
    g,
    bob: lerp(bobW, bobG, g),
    pitch: lerp(pitchW, pitchG, g),
    neck: lerp(neckW, neckG, g),
  };
};

// ---------------------------------------------------------------- camera
/** riders' desired screen x during the camera "rush & brake" */
const RUSH_S = () => [
  {t: 4.9, v: horseX(4.9) - 532.35, d: 0},
  {t: 5.55, v: 660, d: 0},
  {t: BEAT.camStop, v: 950, d: HORSE_GALLOP_V},
];
let rushKeys: ReturnType<typeof RUSH_S> | null = null;
export const camX = (T: number) => {
  if (T <= 3.0) return 0;
  if (T <= 4.9) return hermite([{t: 3.0, v: 0, d: 0}, {t: 3.75, v: 131, d: HORSE_WALK_V}, {t: 4.9, v: 532.35, d: HORSE_WALK_V}], T);
  if (!rushKeys) rushKeys = RUSH_S();
  const tt = Math.min(T, BEAT.camStop);
  return horseX(tt) - hermite(rushKeys, tt);
};
export const camVelX = (T: number) => (camX(T + 0.004) - camX(T - 0.004)) / 0.008;
/** dolly: camera z (positive = pushed in) */
export const camZ = (T: number, tReal: number) => {
  const push = lerp(-0.035, 0.016, smoothstep(0, 2.5, T));
  const pull = lerp(0, -0.05, smoothstep(5.0, 6.1, T));
  const slowPush = 0.032 * ((1 - timeSpeed(tReal)) / K);
  const stageSettle = lerp(0, 0.05, smoothstep(5.6, 7.4, T));
  return push + pull + slowPush + stageSettle;
};
export const camY = (T: number) => {
  const fall = 24 * smoothstep(2.62, 3.05, T) * (1 - smoothstep(3.25, 3.95, T));
  const leap = -14 * Math.sin(Math.PI * clamp((T - 4.26) / 0.7));
  return fall + leap;
};
export const camRoll = (T: number) => {
  // bank slightly into the rush
  const v = camVelX(T);
  return -0.00045 * Math.max(0, v - HORSE_WALK_V) * (T > 4.9 ? 1 : 0);
};
const SHAKES = [
  {t: BEAT.land, amp: 7, decay: 11},
  {t: BEAT.mount, amp: 4.5, decay: 9},
  {t: 5.62, amp: 2.0, decay: 6},
];
export const camShake = (T: number) => {
  let x = 0;
  let y = 0;
  for (const s of SHAKES) {
    const dt = T - s.t;
    if (dt < 0 || dt > 0.8) continue;
    const e = s.amp * Math.exp(-s.decay * dt);
    x += e * Math.sin(dt * 2 * Math.PI * 13.0 + s.t);
    y += e * Math.sin(dt * 2 * Math.PI * 17.0 + s.t * 3.1);
  }
  return {x, y};
};

// ---------------------------------------------------------------- curtain (拉开序幕)
export const RIDER_TAIL_OFFSET = 232; // tail tip behind the horse anchor
export const curtainX = (T: number) => {
  if (T < BEAT.curtainStart) return -400;
  if (T <= BEAT.camStop) return hermite([{t: BEAT.curtainStart, v: -110, d: 760}, {t: BEAT.camStop, v: 700, d: HORSE_GALLOP_V}], T);
  return 700 + HORSE_GALLOP_V * (T - BEAT.camStop);
};
/** story time when the curtain edge passes screen x */
export const curtainPassTime = (x: number) => {
  let lo = BEAT.curtainStart;
  let hi = BEAT.curtainStart + 3;
  for (let i = 0; i < 40; i++) {
    const m = (lo + hi) / 2;
    if (curtainX(m) < x) lo = m;
    else hi = m;
  }
  return (lo + hi) / 2;
};
export {frac};
