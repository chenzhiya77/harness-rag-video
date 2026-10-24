import {HORSE} from '../characters/mascot/data';
import {bodyFrame} from '../characters/mascotRig';
import {clamp, fbm1, lerp} from '../lib/math';

/**
 * 马灯 — the hurricane lantern hanging from the front of the saddle.
 * A damped pendulum driven by the real acceleration of its pivot on the horse rig
 * (gait bob, pitch, walk→gallop surge, the jolt when the duck lands on the back).
 * Simulated once in story time (so the slow-mo also slows the swing) and cached.
 */
export const LANTERN = {
  pivot: {x: HORSE.seat[0] + 48 * HORSE.pxu, y: HORSE.seat[1] + 15 * HORSE.pxu},
  L: 30,
  g: 2450,
  damp: 2.1,
};
const DT = 1 / 480;
const T_MAX = 11.5;
const H = 1 / 40; // finite-difference span for the pivot acceleration (smooths the sampled path)
let TH: Float32Array | null = null;

const pivotAt = (T: number) => bodyFrame(Math.max(0, T)).apply(LANTERN.pivot.x, LANTERN.pivot.y);

const build = () => {
  const n = Math.ceil(T_MAX / DT) + 2;
  const th = new Float32Array(n);
  let theta = 0.05;
  let omega = 0;
  for (let i = 0; i < n; i++) {
    const T = i * DT;
    const a = pivotAt(T - H);
    const b = pivotAt(T);
    const c = pivotAt(T + H);
    const ax = (c.x - 2 * b.x + a.x) / (H * H);
    const ay = (c.y - 2 * b.y + a.y) / (H * H);
    // y-down: L θ'' = -a_x cos θ - (g - a_y) sin θ
    const alpha = (-ax * Math.cos(theta) - (LANTERN.g - ay) * Math.sin(theta)) / LANTERN.L - LANTERN.damp * omega;
    omega += alpha * DT;
    theta += omega * DT;
    theta = clamp(theta, -1.2, 1.2);
    th[i] = theta;
  }
  TH = th;
};

export const lanternTheta = (T: number) => {
  if (!TH) build();
  const f = clamp(T, 0, T_MAX) / DT;
  const i = Math.min(TH!.length - 2, Math.floor(f));
  return lerp(TH![i], TH![i + 1], f - i);
};

/** world-space lantern state: pivot, swing angle, lamp centre, flame flicker */
export const lanternState = (T: number) => {
  const p = pivotAt(T);
  const th = lanternTheta(T);
  const L = LANTERN.L;
  const flick = 0.82 + 0.12 * fbm1(T * 9, 3) + 0.06 * Math.sin(T * 31);
  return {px: p.x, py: p.y, th, x: p.x + Math.sin(th) * (L + 14), y: p.y + Math.cos(th) * (L + 14), flick};
};
