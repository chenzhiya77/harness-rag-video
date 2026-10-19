/**
 * Duck performance: one pure function of story time -> pose.
 * Beats: perch & read -> notice the horse -> crouch -> hop (？) -> cartoon hang-time
 * -> vertical drop (misses: the horse never stops) -> squash, double-take -> peel-out
 * -> chase -> crouch -> ballistic hero leap (slow-mo apex) -> lands on the saddle (旅程) -> rides.
 */
import {clamp, easeOutCubic, easeOutQuad, hermite, lerp, ring, smoothstep} from '../lib/math';
import {BEAT} from '../lib/timeline';
import {bodyFrame} from './horseRig';

export const DUCK = {perch: {x: 700, y: 395}, hopX: 712, lane: 866, toX: 1100, apexY: 548};
/** seat surface in horse-local coordinates */
export const SEAT = {x: 2, y: -277};
export const seatWorld = (T: number) => bodyFrame(T).apply(SEAT.x, SEAT.y);

// ---------------------------------------------------------------- drop (vertical)
const HOP_T = BEAT.drop; // 2.35
const HANG_T = BEAT.hopEnd; // 2.47
const DROP_T = 2.66;
const LAND_T = BEAT.land; // 3.0
const HOP_RISE = 42;
const HANG_DY = 22;
const Y_HANG0 = DUCK.perch.y - HOP_RISE; // 371
const V_HANG = (2 * HANG_DY) / (DROP_T - HANG_T);
const Y_DROP0 = Y_HANG0 + HANG_DY;
const A_DROP = (DUCK.lane - Y_DROP0 - V_HANG * (LAND_T - DROP_T)) / Math.pow(LAND_T - DROP_T, 2);

// ---------------------------------------------------------------- chase (x only)
const TO_T = BEAT.takeoff; // 4.26
const MOUNT_T = BEAT.mount; // 4.9
const VX_LEAP = 775;
const RUN_KEYS = [
  {t: LAND_T, v: DUCK.hopX, d: 0},
  {t: BEAT.peelOut, v: DUCK.hopX, d: 0},
  {t: BEAT.runStart, v: DUCK.hopX + 10, d: 260},
  {t: TO_T, v: DUCK.toX, d: VX_LEAP},
];
export const runX = (T: number) => hermite(RUN_KEYS, T);
const runV = (T: number) => (runX(T + 0.002) - runX(T - 0.002)) / 0.004;

// leg cycle phase (cycles), integrated so feet never skate
const STRIDE = 64;
const PH_DT = 1 / 600;
const PH_T0 = BEAT.peelOut;
const PH_N = Math.ceil((TO_T + 0.1 - PH_T0) / PH_DT) + 2;
const PH = new Float64Array(PH_N);
(() => {
  let p = 0;
  for (let i = 0; i < PH_N; i++) {
    PH[i] = p;
    const T = PH_T0 + i * PH_DT;
    const peel = T < BEAT.runStart ? 13 : 0; // wheel-spin in place
    p += Math.max(peel, runV(T) / STRIDE) * PH_DT;
  }
})();
export const runPhase = (T: number) => {
  const f = clamp((T - PH_T0) / PH_DT, 0, PH_N - 2);
  const i = Math.floor(f);
  return PH[i] + (PH[i + 1] - PH[i]) * (f - i);
};
/** every foot contact during the chase (for dust + sfx) */
export const DUCK_STEPS: {t: number; x: number}[] = (() => {
  const out: {t: number; x: number}[] = [];
  let prev = 0;
  for (let i = 1; i < PH_N; i++) {
    const T = PH_T0 + i * PH_DT;
    if (T > BEAT.runEnd) break;
    const k = Math.floor(PH[i] * 2);
    if (k !== prev) {
      out.push({t: T, x: runX(T)});
      prev = k;
    }
  }
  return out;
})();

// ---------------------------------------------------------------- leap (ballistic)
export const LEAP = (() => {
  const D = MOUNT_T - TO_T;
  const end = seatWorld(MOUNT_T);
  const h1 = DUCK.lane - DUCK.apexY;
  const h2 = end.y - DUCK.apexY;
  const tUp = (D * Math.sqrt(h1)) / (Math.sqrt(h1) + Math.sqrt(h2));
  const g = (2 * h1) / (tUp * tUp);
  const vy0 = -g * tUp;
  const cx = (end.x - DUCK.toX - VX_LEAP * D) / (D * D);
  return {D, end, tUp, g, vy0, cx, apexT: TO_T + tUp, frontAt: 0.37};
})();
const leapPos = (tau: number) => ({
  x: DUCK.toX + VX_LEAP * tau + LEAP.cx * tau * tau,
  y: DUCK.lane + LEAP.vy0 * tau + 0.5 * LEAP.g * tau * tau,
  vx: VX_LEAP + 2 * LEAP.cx * tau,
  vy: LEAP.vy0 + LEAP.g * tau,
});

// ---------------------------------------------------------------- riding (secondary motion spring)
const RD_DT = 1 / 600;
const RD_N = Math.ceil((BEAT.end + 0.5 - MOUNT_T) / RD_DT) + 3;
const OX = new Float64Array(RD_N);
const OY = new Float64Array(RD_N);
const AX = new Float64Array(RD_N);
(() => {
  const w = 2 * Math.PI * 5.0;
  const k = w * w;
  const c = 2 * 0.36 * w;
  const P = (i: number) => seatWorld(MOUNT_T + i * RD_DT);
  const lp = leapPos(LEAP.D);
  const v0 = {x: (P(1).x - P(0).x) / RD_DT, y: (P(1).y - P(0).y) / RD_DT};
  let ox = 0;
  let oy = 0;
  let vx = lp.vx - v0.x;
  let vy = (lp.vy - v0.y) * 0.8;
  let p0 = P(-1);
  let p1 = P(0);
  for (let i = 0; i < RD_N; i++) {
    const p2 = P(i + 1);
    const ax = (p2.x - 2 * p1.x + p0.x) / (RD_DT * RD_DT);
    const ay = (p2.y - 2 * p1.y + p0.y) / (RD_DT * RD_DT);
    OX[i] = ox;
    OY[i] = oy;
    AX[i] = ax;
    vx += (-k * ox - c * vx - ax) * RD_DT;
    vy += (-k * oy - c * vy - ay) * RD_DT;
    ox += vx * RD_DT;
    oy += vy * RD_DT;
    p0 = p1;
    p1 = p2;
  }
})();
const rideSample = (arr: Float64Array, T: number) => {
  const f = clamp((T - MOUNT_T) / RD_DT, 0, RD_N - 2);
  const i = Math.floor(f);
  return arr[i] + (arr[i + 1] - arr[i]) * (f - i);
};
/** smoothed forward acceleration of the horse (for inertia lean) */
const rideAccel = (T: number) => {
  let s = 0;
  for (let j = -8; j <= 8; j++) s += rideSample(AX, T + j * 0.02);
  return s / 17;
};

// ---------------------------------------------------------------- pose
export type DuckEye = 'open' | 'blink' | 'happy' | 'shock' | 'determined' | 'squeeze' | 'sparkle';
export type LegMode = 'stand' | 'crouch' | 'tuck' | 'run' | 'dangle' | 'sit';
export type DuckPose = {
  x: number;
  y: number;
  rot: number; // body lean, deg (+ = pitch forward)
  sx: number;
  sy: number;
  head: number; // head tilt, deg (+ = nod down/forward)
  wingN: number; // deg, + = raise
  wingF: number;
  spread: number; // 0 folded .. 1 fully open
  flap: number; // 0..1 wing motion-blur ghosts
  legs: LegMode;
  legPhase: number;
  spin: number; // 0..1 wheel-blur (peel-out / hang-time)
  eye: DuckEye;
  lx: number;
  ly: number;
  beak: number; // 0..1 open
  front: boolean; // drawn in front of the horse
  vx: number; // world velocity (for scarf wind)
  vy: number;
  sit: number; // 0..1 sitting (riding)
  stars: number; // dizzy stars 0..1
  sweat: number;
};

const base = (): DuckPose => ({
  x: DUCK.perch.x,
  y: DUCK.perch.y,
  rot: 0,
  sx: 1,
  sy: 1,
  head: 0,
  wingN: 4,
  wingF: 6,
  spread: 0,
  flap: 0,
  legs: 'stand',
  legPhase: 0,
  spin: 0,
  eye: 'open',
  lx: 0.8,
  ly: 0,
  beak: 0,
  front: true,
  vx: 0,
  vy: 0,
  sit: 0,
  stars: 0,
  sweat: 0,
});

const blinkAt = (T: number, times: number[]) => times.some((b) => T > b && T < b + 0.11);

export const duckPose = (T: number): DuckPose => {
  const p = base();
  // ------------------------------------------------ A. perched, reading the stream
  if (T < BEAT.duckCrouch) {
    const br = Math.sin(2 * Math.PI * 0.75 * T);
    p.sy = 1 + 0.014 * br;
    p.sx = 1 - 0.01 * br;
    const reading = smoothstep(0.35, 0.6, T) * (1 - smoothstep(BEAT.duckNotice - 0.05, BEAT.duckNotice + 0.08, T));
    // eyes follow the streaming text cursor to the right, head bobs gently with it
    p.lx = lerp(0.35, 1, smoothstep(0.45, 1.5, T));
    p.ly = -0.1;
    p.head = -3 + 1.6 * Math.sin(2 * Math.PI * 1.7 * T) * reading;
    if (blinkAt(T, [0.95, 1.42])) p.eye = 'blink';
    if (T >= BEAT.duckNotice) {
      const u = T - BEAT.duckNotice;
      // notices the horse passing below: look down-left, head dips, tiny excited hop
      const look = smoothstep(0, 0.1, u);
      p.lx = lerp(p.lx, -0.35, look);
      p.ly = lerp(p.ly, 0.95, look);
      p.head = lerp(p.head, 13, smoothstep(0, 0.14, u)) + 4 * ring(u - 0.02, 3.2, 6);
      p.eye = u < 0.09 ? 'shock' : u < 0.27 ? 'sparkle' : 'determined';
      const hop = u > 0.08 && u < 0.26 ? Math.sin((Math.PI * (u - 0.08)) / 0.18) : 0;
      p.y -= 11 * hop;
      p.sy *= 1 + 0.06 * hop;
      p.wingN += 26 * hop;
      p.wingF += 22 * hop;
      p.legs = hop > 0 ? 'tuck' : 'stand';
    }
    return p;
  }
  // ------------------------------------------------ B. crouch (anticipation + butt wiggle)
  if (T < HOP_T) {
    const u = (T - BEAT.duckCrouch) / (HOP_T - BEAT.duckCrouch);
    const e = easeOutCubic(u);
    p.sy = 1 - 0.16 * e;
    p.sx = 1 + 0.09 * e;
    p.rot = 9 * e + 3.2 * Math.sin(2 * Math.PI * 7 * T) * smoothstep(0.15, 0.4, u) * (1 - smoothstep(0.75, 0.95, u));
    p.head = 12 - 4 * e;
    p.wingN = 4 + 14 * e;
    p.wingF = 6 + 12 * e;
    p.eye = 'determined';
    p.lx = 0.25;
    p.ly = 1;
    p.legs = 'crouch';
    return p;
  }
  // ------------------------------------------------ C. hop off the tower
  if (T < HANG_T) {
    const u = (T - HOP_T) / (HANG_T - HOP_T);
    p.x = lerp(DUCK.perch.x, DUCK.hopX, easeOutCubic(u));
    p.y = DUCK.perch.y - HOP_RISE * easeOutQuad(u);
    p.sy = lerp(1.2, 1.0, u);
    p.sx = 1 / Math.pow(p.sy, 0.6);
    p.rot = lerp(9, -5, u);
    p.wingN = lerp(18, 72, easeOutCubic(u));
    p.wingF = lerp(16, 66, easeOutCubic(u));
    p.spread = u;
    p.eye = 'happy';
    p.legs = 'tuck';
    p.vx = 130;
    p.vy = -200 * (1 - u);
    return p;
  }
  // ------------------------------------------------ D. cartoon hang-time: flap like mad, realise, look at camera
  if (T < DROP_T) {
    const u = (T - HANG_T) / (DROP_T - HANG_T);
    p.x = DUCK.hopX;
    p.y = Y_HANG0 + HANG_DY * u * u;
    const fl = Math.sin(2 * Math.PI * 13 * (T - HANG_T));
    p.wingN = 58 + 44 * fl;
    p.wingF = 52 + 40 * Math.sin(2 * Math.PI * 13 * (T - HANG_T) - 0.5);
    p.spread = 1;
    p.flap = 1;
    p.rot = -3 + 3 * Math.sin(2 * Math.PI * 6 * T);
    p.legs = 'run';
    p.legPhase = (T - HANG_T) * 14;
    p.spin = 1;
    p.eye = 'shock';
    p.lx = u < 0.5 ? 0.1 : 0;
    p.ly = u < 0.5 ? 1 : 0;
    p.head = u < 0.5 ? 10 : 0;
    p.beak = 0.45;
    p.sweat = smoothstep(0.45, 0.6, u);
    p.vy = V_HANG * u;
    return p;
  }
  // ------------------------------------------------ E. the drop (vertical, behind the horse)
  if (T < LAND_T) {
    const tau = T - DROP_T;
    p.x = DUCK.hopX;
    p.y = Y_DROP0 + V_HANG * tau + A_DROP * tau * tau;
    const vy = V_HANG + 2 * A_DROP * tau;
    p.sy = 1 + Math.min(0.3, vy / 7000);
    p.sx = 1 / Math.sqrt(p.sy);
    p.wingN = lerp(70, 118, smoothstep(0, 0.09, tau)) + 6 * Math.sin(2 * Math.PI * 9 * tau);
    p.wingF = lerp(64, 112, smoothstep(0, 0.1, tau)) + 6 * Math.sin(2 * Math.PI * 9 * tau + 1);
    p.spread = 1;
    p.legs = 'dangle';
    p.eye = LAND_T - T < 0.07 ? 'squeeze' : 'shock';
    p.lx = 0;
    p.ly = -0.9;
    p.head = -8;
    p.beak = 0.85;
    p.sweat = 1 - smoothstep(0, 0.12, tau);
    p.vy = vy;
    return p;
  }
  // ------------------------------------------------ F. landing: squash, dizzy, double-take
  if (T < BEAT.peelOut) {
    const tau = T - LAND_T;
    const s = 0.44 * Math.exp(-10 * tau) * Math.cos(2 * Math.PI * 3.6 * tau);
    p.x = DUCK.hopX;
    p.y = DUCK.lane;
    p.sy = 1 - s;
    p.sx = 1 + 0.62 * s;
    p.wingN = lerp(118, 6, smoothstep(0, 0.07, tau)) + 16 * ring(tau - 0.05, 4, 9);
    p.wingF = lerp(112, 8, smoothstep(0, 0.08, tau)) + 14 * ring(tau - 0.06, 4, 9);
    p.spread = 1 - smoothstep(0, 0.1, tau);
    p.legs = tau < 0.2 ? 'crouch' : 'stand';
    p.stars = smoothstep(0.0, 0.03, tau) * (1 - smoothstep(0.16, 0.22, tau));
    p.eye = tau < 0.1 ? 'squeeze' : tau < 0.19 ? 'shock' : 'determined';
    p.lx = tau < 0.1 ? 0 : 1;
    p.ly = 0;
    // double-take: snap the head toward the departing horse
    p.head = tau > 0.1 && tau < 0.26 ? -10 * Math.sin((2 * Math.PI * (tau - 0.1)) / 0.08) * Math.exp(-14 * (tau - 0.1)) : 0;
    p.rot = 10 * smoothstep(0.18, 0.28, tau);
    p.beak = tau > 0.1 && tau < 0.18 ? 0.5 : 0;
    return p;
  }
  // ------------------------------------------------ G/H/I. peel-out, chase, crouch
  if (T < TO_T) {
    const x = runX(T);
    const v = runV(T);
    const ph = runPhase(T);
    p.x = x;
    p.y = DUCK.lane;
    p.vx = v;
    p.legPhase = ph;
    p.eye = 'determined';
    p.lx = 1;
    p.ly = -0.1;
    if (T < BEAT.runStart) {
      // wheel-spin in place, dust spraying back
      p.legs = 'run';
      p.spin = 1;
      p.rot = 20;
      p.sy = 0.95;
      p.sx = 1.04;
      p.wingN = 24;
      p.wingF = 20;
      p.y -= 2 * Math.abs(Math.sin(2 * Math.PI * ph));
    } else if (T < BEAT.runEnd) {
      p.legs = 'run';
      p.spin = clamp(1 - (T - BEAT.runStart) / 0.12) * 0.8;
      const sp = clamp(v / VX_LEAP);
      p.rot = 12 + 8 * sp;
      p.y -= 6 * Math.abs(Math.sin(2 * Math.PI * ph));
      p.sy = 1 + 0.04 * Math.cos(4 * Math.PI * ph);
      p.sx = 1 - 0.03 * Math.cos(4 * Math.PI * ph);
      p.wingN = 22 + 22 * Math.sin(2 * Math.PI * ph);
      p.wingF = 20 - 20 * Math.sin(2 * Math.PI * ph);
      p.head = -2 + 3 * Math.sin(4 * Math.PI * ph);
    } else {
      const u = (T - BEAT.runEnd) / (TO_T - BEAT.runEnd);
      p.legs = 'crouch';
      p.sy = 1 - 0.22 * easeOutQuad(u);
      p.sx = 1 + 0.12 * u;
      p.rot = lerp(20, 24, u);
      p.wingN = lerp(22, -8, u);
      p.wingF = lerp(20, -6, u);
      p.eye = u > 0.6 ? 'sparkle' : 'determined';
      p.ly = -0.5;
    }
    return p;
  }
  // ------------------------------------------------ J. the hero leap (slow-mo apex)
  if (T < MOUNT_T) {
    const tau = T - TO_T;
    const q = leapPos(tau);
    p.x = q.x;
    p.y = q.y;
    p.vx = q.vx;
    p.vy = q.vy;
    const st = Math.exp(-7 * tau);
    p.sy = 1 + 0.24 * st;
    p.sx = 1 / Math.pow(p.sy, 0.7);
    p.rot = clamp((Math.atan2(q.vy, q.vx) * 180) / Math.PI * 0.42, -24, 10);
    // downstroke at takeoff, then a wide glide with two slow-mo flaps at the apex
    const up = smoothstep(0, 0.16, tau);
    const glide = 64 + 16 * Math.sin(2 * Math.PI * 3.4 * (tau - 0.3)) * smoothstep(0.26, 0.36, tau);
    p.wingN = lerp(-8, glide, up);
    p.wingF = lerp(-6, glide - 6, up);
    p.spread = smoothstep(0.04, 0.2, tau);
    p.flap = 0.3 * up;
    p.legs = tau < 0.5 ? 'tuck' : 'dangle';
    p.eye = tau < 0.12 ? 'determined' : tau < 0.55 ? 'sparkle' : 'happy';
    p.lx = 1;
    p.ly = tau < 0.4 ? -0.4 : 0.6;
    p.head = tau < 0.4 ? -8 : 6;
    p.beak = 0.4 * smoothstep(0.3, 0.38, tau) * (1 - smoothstep(0.5, 0.58, tau));
    return p;
  }
  // ------------------------------------------------ K. riding (spring + inertia + "onward!")
  const s = seatWorld(T);
  const ox = rideSample(OX, T);
  const oy = rideSample(OY, T);
  const ax = rideAccel(T);
  const tau = T - MOUNT_T;
  p.front = true;
  p.legs = 'sit';
  p.sit = smoothstep(0, 0.08, tau);
  p.x = s.x + ox;
  p.y = s.y + Math.min(0, oy);
  const squash = clamp(oy / 30, -0.25, 0.3);
  p.sy = 1 - squash;
  p.sx = 1 + squash * 0.6;
  p.rot = -0.0042 * ax + 0.5 * ox + bodyFrame(T).pitch;
  p.vx = 349 + (1400 - 349) * smoothstep(BEAT.gaitStart, BEAT.gaitEnd, T);
  p.vy = 0;
  // wings: land, then the near wing points forward "出发！"
  const on = smoothstep(BEAT.onward, BEAT.onward + 0.12, T) * (1 - smoothstep(BEAT.gaitEnd - 0.1, BEAT.gaitEnd + 0.1, T));
  const flutter = 6 * Math.sin(2 * Math.PI * 4.2 * T);
  p.wingN = lerp(lerp(60, 14, smoothstep(0, 0.14, tau)), 148 + 6 * Math.sin(2 * Math.PI * 2.4 * T), on) + flutter * (1 - on);
  p.wingF = lerp(54, 18, smoothstep(0, 0.14, tau)) + 10 * on + flutter;
  p.spread = lerp(1 - smoothstep(0, 0.16, tau), 0.85, on);
  p.eye = tau < 0.12 ? 'squeeze' : on > 0.3 ? 'determined' : 'happy';
  p.lx = 1;
  p.ly = 0;
  p.head = -4 * on + 4 * ring(tau, 3, 7);
  p.beak = on > 0.3 ? 0.55 + 0.25 * Math.sin(2 * Math.PI * 5 * T) : 0;
  return p;
};
