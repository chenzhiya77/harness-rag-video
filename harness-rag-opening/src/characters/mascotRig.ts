import {clamp, lerp} from '../lib/math';
import {horseX} from '../lib/timeline';
import {HORSE, MOTION} from './mascot/data';
import {LegFrame, Mat3, MotionFrame, Pt} from './mascot/types';

export type LegId = 'LF' | 'RF' | 'LH' | 'RH';
export type LegPose = {
  id: LegId;
  front: boolean;
  near: boolean;
  hip: {x: number; y: number};
  knee: {x: number; y: number};
  fet: {x: number; y: number};
  hoofAng: number;
  lift: number;
  stance: boolean;
};

const LEG_ORDER: LegId[] = ['RH', 'RF', 'LH', 'LF'];

const lerpPoint = (a: Pt, b: Pt, t: number): Pt => [lerp(a[0], b[0], t), lerp(a[1], b[1], t)];
const lerpMatrix = (a: Mat3, b: Mat3, t: number) => a.map((row, i) => row.map((v, j) => lerp(v, b[i][j], t)));

const lerpLeg = (a: LegFrame, b: LegFrame, t: number): LegFrame => ({
  up: lerp(a.up, b.up, t),
  low: lerp(a.low, b.low, t),
  hoof: lerp(a.hoof, b.hoof, t),
  stretch: lerp(a.stretch, b.stretch, t),
  hip: lerpPoint(a.hip, b.hip, t),
  knee: lerpPoint(a.knee, b.knee, t),
  fet: lerpPoint(a.fet, b.fet, t),
  stance: t < 0.5 ? a.stance : b.stance,
  lift: lerp(a.lift, b.lift, t),
});

export const sampleMotion = (T: number): MotionFrame => {
  const f = clamp(T / MOTION.dt, 0, MOTION.frames.length - 1.000001);
  const i = Math.floor(f);
  const t = f - i;
  const a = MOTION.frames[i];
  const b = MOTION.frames[Math.min(i + 1, MOTION.frames.length - 1)];
  const legs = {} as MotionFrame['legs'];
  for (const key of LEG_ORDER) legs[key] = lerpLeg(a.legs[key], b.legs[key], t);
  return {
    body: lerpMatrix(a.body, b.body, t),
    neck: lerp(a.neck, b.neck, t),
    head: lerp(a.head, b.head, t),
    blocks: a.blocks.map((v, j) => lerp(v, b.blocks[j], t)),
    hair: lerp(a.hair, b.hair, t),
    haunch: lerp(a.haunch, b.haunch, t),
    pitch: lerp(a.pitch, b.pitch, t),
    bob: lerp(a.bob, b.bob, t),
    g: lerp(a.g, b.g, t),
    tail: a.tail.map((v, j) => lerp(v, b.tail[j], t)),
    legs,
  };
};

export const canvasOffsetX = (T: number) => HORSE.pxu * (horseX(T) + 2) - HORSE.seat[0];

export const canvasToWorld = (T: number, x: number, y: number) => ({
  x: (x + canvasOffsetX(T)) / HORSE.pxu,
  y: HORSE.groundV + (y - HORSE.ground) / HORSE.pxu,
});

export const applyBody = (T: number, x: number, y: number, frame = sampleMotion(T)) => {
  const m = frame.body;
  return canvasToWorld(T, m[0][0] * x + m[0][1] * y + m[0][2], m[1][0] * x + m[1][1] * y + m[1][2]);
};

export const seatWorld = (T: number) => applyBody(T, HORSE.seat[0], HORSE.seat[1]);

export const bodyFrame = (T: number) => {
  const frame = sampleMotion(T);
  return {
    x: horseX(T),
    bob: frame.bob,
    pitch: frame.pitch,
    g: frame.g,
    apply: (canvasX: number, canvasY: number) => applyBody(T, canvasX, canvasY, frame),
  };
};

export const legPoses = (T: number): LegPose[] => {
  const frame = sampleMotion(T);
  return LEG_ORDER.map((id) => {
    const leg = frame.legs[id];
    const meta = HORSE.legs[id];
    return {
      id,
      front: meta.front,
      near: meta.near,
      hip: canvasToWorld(T, leg.hip[0], leg.hip[1]),
      knee: canvasToWorld(T, leg.knee[0], leg.knee[1]),
      fet: canvasToWorld(T, leg.fet[0], leg.fet[1]),
      hoofAng: leg.hoof,
      lift: leg.lift,
      stance: leg.stance,
    };
  });
};

export const recentFootfalls = (T: number, window = 0.7) =>
  MOTION.footfalls.filter((f) => f.t <= T && f.t >= Math.max(0, T - window));
