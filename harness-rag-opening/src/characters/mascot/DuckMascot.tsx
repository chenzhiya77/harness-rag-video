import React from 'react';
import {BEAT} from '../../lib/timeline';
import {clamp, lerp} from '../../lib/math';
import {DuckPose} from '../duckMotion';
import {
  apply,
  buildMesh,
  context2d,
  drawImage,
  drawMesh,
  Mat2,
  Mesh,
  multiply,
  path,
  rotation,
  scaling,
  Spine,
  tailMapper,
  transform,
  translation,
  useMascotCanvas,
} from './canvas';
import {DUCK, HORSE} from './data';
import {MascotAssets, Pt} from './types';

const MIN = [-1250, -1500];
const SIZE = [3550, 2500];
const SS = 1.5;
const K = SS / HORSE.pxu;
const WIDTH = Math.round(SIZE[0] * DUCK.kd * K);
const HEIGHT = Math.round(SIZE[1] * DUCK.kd * K);
const VIEW: Mat2 = [K, 0, 0, K, -MIN[0] * DUCK.kd * K, -MIN[1] * DUCK.kd * K];

const meshCache = new WeakMap<HTMLImageElement, Mesh>();
const tailMesh = (img: HTMLImageElement) => {
  if (!meshCache.has(img)) meshCache.set(img, buildMesh(img, [0, 0, img.naturalWidth, img.naturalHeight], 20));
  return meshCache.get(img)!;
};

const worldY = (v: number) => HORSE.ground + HORSE.pxu * (v - HORSE.groundV);

const bodyMatrix = (p: DuckPose, T: number) => {
  const sit = p.sit;
  const kx = DUCK.kd * p.sx * lerp(1, DUCK.sitSqueeze, sit);
  const ky = DUCK.kd * p.sy;
  const ax = lerp(DUCK.foot[0], DUCK.sit[0], sit);
  const ay = lerp(DUCK.foot[1], DUCK.sit[1], sit);
  const lean = p.rot + DUCK.leanHead * p.head;
  const hx = kx * (DUCK.sit[0] - ax);
  const hy = ky * (DUCK.sit[1] - ay);
  const x = HORSE.pxu * p.x;
  const y = worldY(p.y) - (T >= BEAT.mount ? HORSE.seatClear : 0);
  const m = multiply(
    translation(x, y),
    multiply(
      translation(hx, hy),
      multiply(rotation(lean), multiply(translation(-hx, -hy), multiply(scaling(kx, ky), translation(-ax, -ay)))),
    ),
  );
  return {m, kx, ky, lean, anchor: [x, y] as Pt};
};

const handCenter = (i: number, wing: number, spread: number): Pt => {
  const [sx, sy] = DUCK.shoulder[i];
  const r = DUCK.handR + DUCK.handSpread * spread;
  const th = ((DUCK.handA0 + (wing - 4) * DUCK.handGain) * Math.PI) / 180;
  return [i === 0 ? sx - r * Math.sin(th) : sx + r * Math.sin(th), sy + r * Math.cos(th)];
};

const bootOffsets = (name: string, p: DuckPose): [number, number, number, boolean] => {
  const near = name === 'boot_l';
  const side = near ? -1 : 1;
  if (p.legs === 'run') {
    const ph = p.legPhase * 2 * Math.PI + (near ? 0 : Math.PI);
    if (Math.sin(ph) >= 0) return [(16 * Math.cos(ph) + 2) * DUCK.u, 0, 0, true];
    return [(16 * Math.cos(ph) + 2) * DUCK.u, 13 * Math.sin(ph) * DUCK.u, side * 0.45 * (38 * -Math.sin(ph) - 12), true];
  }
  if (p.legs === 'tuck') return [6 * DUCK.u, -9 * DUCK.u, side * 12, false];
  if (p.legs === 'dangle') return [side * 10, 3 * DUCK.u, side * 14, false];
  if (p.legs === 'sit') return [0, 0, 0, false];
  return [0, 0, 0, true];
};

const bootMatrix = (name: string, p: DuckPose, T: number, body: Mat2, kx: number, ky: number) => {
  const [[ax, ay], hw] = DUCK.shaft[name];
  const [dx, dy, tilt, grounded] = bootOffsets(name, p);
  let [px, py] = apply(body, ax, ay);
  px += kx * dx;
  py += ky * dy;
  let m = multiply(translation(px, py), multiply(rotation(tilt), multiply(scaling(kx, ky), translation(-ax, -ay))));
  if (grounded) {
    const r = DUCK.layers[name].rect;
    const low = Math.max(apply(m, r.x, r.y + r.h)[1], apply(m, r.x + r.w, r.y + r.h)[1]);
    const ground = T < BEAT.drop ? worldY(DUCK_PERCH_Y) : T >= BEAT.land && T < BEAT.takeoff ? worldY(866) : null;
    let up = ground === null ? 0 : Math.max(0, low - ground);
    const e0 = clamp(ax + dx - hw, DUCK.boxX[0], DUCK.boxX[1]);
    const e1 = clamp(ax + dx + hw, DUCK.boxX[0], DUCK.boxX[1]);
    const edge = Math.min(apply(body, e0, DUCK.boxBottom)[1], apply(body, e1, DUCK.boxBottom)[1]) - ky * DUCK.bootTuck;
    up = Math.max(up, py - edge);
    m = multiply(translation(0, -up), m);
  }
  return m;
};

const DUCK_PERCH_Y = 395;

const contour = (points: Pt[], x: number) => {
  let lo = 0;
  let hi = points.length - 1;
  if (x <= points[0][0]) return points[0][1];
  if (x >= points[hi][0]) return points[hi][1];
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (points[mid][0] <= x) lo = mid;
    else hi = mid;
  }
  const t = (x - points[lo][0]) / (points[hi][0] - points[lo][0]);
  return lerp(points[lo][1], points[hi][1], t);
};

const mouth = (ctx: CanvasRenderingContext2D, p: DuckPose, m: Mat2) => {
  const dy = DUCK.beakOpen * p.beak;
  if (dy < 1) return;
  const x0 = Math.max(DUCK.upperBeak[0][0], DUCK.lowerBeak[0][0]) + 14;
  const x1 = Math.min(DUCK.upperBeak[DUCK.upperBeak.length - 1][0], DUCK.lowerBeak[DUCK.lowerBeak.length - 1][0]) - 14;
  const top: Pt[] = [];
  const bottom: Pt[] = [];
  for (let x = x0; x <= x1; x += 4) {
    top.push([x, contour(DUCK.upperBeak, x) - 10]);
    bottom.unshift([x, contour(DUCK.lowerBeak, x) + dy + 10]);
  }
  const y0 = Math.min(...top.map((q) => q[1]));
  const y1 = Math.max(...bottom.map((q) => q[1]));
  ctx.save();
  transform(ctx, m);
  path(ctx, [...top, ...bottom]);
  const gradient = ctx.createLinearGradient(0, y0, 0, y1);
  gradient.addColorStop(0, '#341014');
  gradient.addColorStop(1, '#682228');
  ctx.fillStyle = gradient;
  ctx.fill();
  ctx.clip();
  const cx = (x0 + x1) / 2;
  const cy = contour(DUCK.lowerBeak, cx) + dy + 10;
  const th = Math.min(0.62 * dy + 8, 46);
  ctx.fillStyle = '#ba4c50';
  ctx.beginPath();
  ctx.ellipse(cx, cy - th * 0.1, (x1 - x0) * 0.3, th, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = 'rgba(222,128,124,0.75)';
  ctx.beginPath();
  ctx.ellipse(cx - (x1 - x0) * 0.075, cy - th * 0.62, (x1 - x0) * 0.15, th * 0.2, -0.2, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
};

const tailDeviation = (p: DuckPose, T: number, lean: number) => {
  const wx = -p.vx;
  const wy = -p.vy;
  let aw = (Math.atan2(wy, wx) * 180) / Math.PI;
  if (aw < 45) aw += 360;
  const t = clamp(Math.hypot(wx, wy) / 650);
  const amp = lerp(4, 16, t);
  const freq = lerp(1.2, 7.5, t);
  const out = [];
  for (let i = 0; i < DUCK.tail.links; i++) {
    const world = DUCK.tail.axis + t * (aw - 100) - 3 * t * i + amp * Math.sin(2 * Math.PI * freq * T - 0.95 * i) * (0.35 + 0.12 * i);
    out.push(clamp(world, DUCK.tail.cap[0], DUCK.tail.cap[1]) - lean - DUCK.tail.axis);
  }
  return out;
};

type Part = 'all' | 'far' | 'near';

const renderDuck = (canvas: HTMLCanvasElement, assets: MascotAssets, p: DuckPose, T: number, part: Part) => {
  const ctx = context2d(canvas);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const body = bodyMatrix(p, T);
  const view = multiply(VIEW, translation(-body.anchor[0], -body.anchor[1]));
  ctx.setTransform(...view);
  const M = body.m;
  const lx = p.lx;
  const ly = p.ly;
  const faceEye = translation(DUCK.eyeShift[0] * lx, DUCK.eyeShift[1] * ly + DUCK.eyeShift[2] * p.head);
  const faceBeak = translation(DUCK.beakShift[0] * lx, DUCK.beakShift[1] * ly + DUCK.beakShift[2] * p.head);
  const eye = p.eye === 'determined' && p.ly >= 0.5 ? 'xiakan' : p.eye;
  const state = DUCK.eyeMap[eye] || eye;

  const piece = (name: string, m: Mat2, rect = DUCK.layers[name].rect, file = DUCK.layers[name].file) => {
    const img = assets.images[file];
    drawImage(ctx, img, multiply(m, multiply(translation(rect.x, rect.y), scaling(rect.w / img.naturalWidth, rect.h / img.naturalHeight))));
  };
  const include = (group: string) => part === 'all' || group === 'split' || group === part;

  for (const [name, layer] of Object.entries(DUCK.layers)) {
    if (name === 'boot_l' || name === 'boot_r') {
      const group = name === 'boot_l' ? 'near' : 'far';
      if (include(group)) piece(name, bootMatrix(name, p, T, M, body.kx, body.ky));
    } else if (name === 'hand_0' || name === 'hand_1') {
      const i = Number(name.slice(-1));
      const group = i === 0 ? 'near' : 'far';
      if (!include(group)) continue;
      const c = handCenter(i, i === 0 ? p.wingF : p.wingN, p.spread);
      const c0 = handCenter(i, 4, 0);
      piece(name, multiply(M, translation(c[0] - c0[0], c[1] - c0[1])));
    } else if (name.startsWith('eye_')) {
      const i = name.slice(-1);
      const e = DUCK.eyes[state][`eye_${i}`];
      let m = multiply(M, faceEye);
      if (eye === 'blink') {
        const cx = e.rect.x + e.rect.w / 2;
        const cy = e.rect.y + e.rect.h / 2;
        m = multiply(m, multiply(translation(cx, cy), multiply(scaling(1, 0.12), translation(-cx, -cy))));
      }
      piece(name, m, e.rect, e.file);
    } else if (name === 'beak_lower') {
      mouth(ctx, p, multiply(M, faceBeak));
      piece(name, multiply(M, multiply(faceBeak, translation(0, DUCK.beakOpen * p.beak))));
    } else if (name === 'beak_upper') {
      piece(name, multiply(M, faceBeak));
    } else if (name === 'bandana_tail') {
      const spine = new Spine(tailDeviation(p, T, body.lean), DUCK.tail.length, DUCK.tail.axis, 0);
      const mapper = tailMapper(DUCK.tail.pivot, DUCK.tail.axis, spine, DUCK.tail.target, DUCK.tail.ts);
      ctx.save();
      transform(ctx, M);
      drawMesh(ctx, assets.images[layer.file], tailMesh(assets.images[layer.file]), mapper);
      ctx.restore();
    } else {
      piece(name, M);
    }
  }

  if (part !== 'all') {
    const vm = multiply(view, M);
    const sig = Math.sqrt(Math.abs(vm[0] * vm[3] - vm[1] * vm[2]));
    const center = part === 'far' ? DUCK.splitX - DUCK.splitPad : DUCK.splitX + DUCK.splitPad;
    ctx.save();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalCompositeOperation = 'destination-in';
    transform(ctx, vm);
    const gradient = ctx.createLinearGradient(center - 0.5 / sig, 0, center + 0.5 / sig, 0);
    gradient.addColorStop(0, part === 'far' ? 'rgba(255,255,255,0)' : 'rgba(255,255,255,1)');
    gradient.addColorStop(1, part === 'far' ? 'rgba(255,255,255,1)' : 'rgba(255,255,255,0)');
    ctx.fillStyle = gradient;
    ctx.fillRect(-5000, -5000, 10000, 10000);
    ctx.restore();
  }
};

export const DuckMascot: React.FC<{p: DuckPose; T: number; part?: Part}> = ({p, T, part = 'all'}) => {
  const ref = useMascotCanvas((canvas, assets) => renderDuck(canvas, assets, p, T, part), [p, T, part]);
  const clear = T >= BEAT.mount ? HORSE.seatClear / HORSE.pxu : 0;
  const left = p.x + (MIN[0] * DUCK.kd) / HORSE.pxu;
  const top = p.y - clear + (MIN[1] * DUCK.kd) / HORSE.pxu;
  return (
    <canvas
      ref={ref}
      width={WIDTH}
      height={HEIGHT}
      style={{
        position: 'absolute',
        left,
        top,
        width: (SIZE[0] * DUCK.kd) / HORSE.pxu,
        height: (SIZE[1] * DUCK.kd) / HORSE.pxu,
        transformOrigin: '0 0',
      }}
    />
  );
};
