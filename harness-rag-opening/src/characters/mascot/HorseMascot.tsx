import React from 'react';
import {canvasOffsetX, sampleMotion} from '../mascotRig';
import {
  buildMesh,
  context2d,
  drawImage,
  drawMesh,
  fromMat3,
  makeCanvas,
  Mat2,
  Mesh,
  multiply,
  path,
  rgb,
  rotation,
  scaling,
  Spine,
  tailMapper,
  transform,
  translation,
  useMascotCanvas,
} from './canvas';
import {HORSE} from './data';
import {horseEyeFile} from './horseExpr';
import {MascotAssets, MotionFrame, Pt} from './types';

const ORIGIN: Pt = [-1000, -450];
const SIZE: Pt = [4000, 3250];
const SS = 1.5;
const K = SS / HORSE.pxu;
const WIDTH = Math.round(SIZE[0] * K);
const HEIGHT = Math.round(SIZE[1] * K);
const VIEW: Mat2 = [K, 0, 0, K, -ORIGIN[0] * K, -ORIGIN[1] * K];
const FRAME = multiply(translation(HORSE.frame.x, HORSE.frame.y), scaling(1 / HORSE.frame.rs));

const meshCache = new WeakMap<HTMLImageElement, Record<string, Mesh>>();
const getMesh = (img: HTMLImageElement, key: string, region: [number, number, number, number], step: number) => {
  let entries = meshCache.get(img);
  if (!entries) {
    entries = {};
    meshCache.set(img, entries);
  }
  if (!entries[key]) entries[key] = buildMesh(img, region, step);
  return entries[key];
};

const blit = (ctx: CanvasRenderingContext2D, source: HTMLCanvasElement) => {
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.drawImage(source, 0, 0);
  ctx.restore();
};

const drawLeg = (ctx: CanvasRenderingContext2D, assets: MascotAssets, key: string, frame: MotionFrame) => {
  const q = frame.legs[key as keyof MotionFrame['legs']];
  const pre = key.toLowerCase();
  const parts = [
    {name: `${pre}_upper`, target: q.hip, angle: q.up, stretch: q.stretch},
    {name: `${pre}_lower`, target: q.knee, angle: q.low, stretch: q.stretch},
    {name: `${pre}_hoof`, target: q.fet, angle: q.hoof, stretch: 1},
  ];
  for (const part of parts) {
    const meta = HORSE.pieces[part.name];
    const m = multiply(
      translation(part.target[0], part.target[1]),
      multiply(rotation(part.angle), multiply(scaling(1, part.stretch), translation(-meta.pivot[0], -meta.pivot[1]))),
    );
    drawImage(ctx, assets.images[meta.file], m);
  }
};

const haunchMap = (theta: number) => {
  const h = HORSE.haunch;
  const f = HORSE.frame;
  return (x: number, y: number): Pt => {
    const X = f.x + x / f.rs;
    const Y = f.y + y / f.rs;
    let i = 0;
    while (i < h.crease.length - 2 && Y > h.crease[i + 1][0]) i++;
    const a = h.crease[i];
    const b = h.crease[i + 1];
    const t = Math.max(0, Math.min(1, (Y - a[0]) / (b[0] - a[0])));
    const crease = a[1] + (b[1] - a[1]) * t;
    const smooth = (lo: number, hi: number, v: number) => {
      const u = Math.max(0, Math.min(1, (v - lo) / (hi - lo)));
      return u * u * (3 - 2 * u);
    };
    const w = smooth(h.top[0], h.top[1], Y) * (1 - smooth(h.band[0], h.band[1], X - crease));
    const r = (theta * w * Math.PI) / 180;
    const c = Math.cos(r);
    const s = Math.sin(r);
    const dx = X - h.pivot[0];
    const dy = Y - h.pivot[1];
    const qx = h.pivot[0] + c * dx - s * dy;
    const qy = h.pivot[1] + s * dx + c * dy;
    return [(qx - f.x) * f.rs, (qy - f.y) * f.rs];
  };
};

const neckMap = (deg: number) => {
  const n = HORSE.neck;
  const f = HORSE.frame;
  const ax = n.headPivot[0] - n.pivot[0];
  const ay = n.headPivot[1] - n.pivot[1];
  return (u: number, v: number): Pt => {
    const fx = n.offset[0] + u;
    const fy = n.offset[1] + v;
    const X = f.x + fx / f.rs;
    const Y = f.y + fy / f.rs;
    const qx = X - n.pivot[0];
    const qy = Y - n.pivot[1];
    const along = (qx * ax + qy * ay) / (ax * ax + ay * ay);
    const t = Math.max(0, Math.min(1, (along - n.bend[0]) / (n.bend[1] - n.bend[0])));
    const w = t * t * (3 - 2 * t);
    const r = (deg * w * Math.PI) / 180;
    const c = Math.cos(r);
    const s = Math.sin(r);
    const dx = n.pivot[0] + c * qx - s * qy;
    const dy = n.pivot[1] + s * qx + c * qy;
    return [(dx - f.x) * f.rs, (dy - f.y) * f.rs];
  };
};

const neckSource = (assets: MascotAssets, frame: MotionFrame) => {
  const source = makeCanvas(HORSE.neck.w, HORSE.neck.h);
  const ctx = context2d(source);
  ctx.drawImage(assets.images['horse_neck.png'], 0, 0);
  const shadows = makeCanvas(source.width, source.height);
  const sctx = context2d(shadows);
  sctx.fillStyle = rgb(HORSE.neck.colors.ink, 0.3);
  sctx.shadowColor = 'rgba(48,32,22,0.32)';
  sctx.shadowBlur = HORSE.neck.shadow.blur;
  sctx.shadowOffsetX = HORSE.neck.shadow.x;
  sctx.shadowOffsetY = HORSE.neck.shadow.y;
  for (let i = 0; i < HORSE.neck.blocks.length; i++) {
    const b = HORSE.neck.blocks[i];
    sctx.save();
    transform(sctx, rotation(frame.blocks[i], b.pivot[0], b.pivot[1]));
    path(sctx, b.outer);
    sctx.fill();
    sctx.restore();
  }
  sctx.globalCompositeOperation = 'destination-in';
  sctx.drawImage(assets.images['horse_mane_shadow.png'], 0, 0);
  ctx.drawImage(shadows, 0, 0);

  const blocks = makeCanvas(source.width, source.height);
  const bctx = context2d(blocks);
  for (let i = 0; i < HORSE.neck.blocks.length; i++) {
    const b = HORSE.neck.blocks[i];
    bctx.save();
    transform(bctx, rotation(frame.blocks[i], b.pivot[0], b.pivot[1]));
    path(bctx, b.outer);
    bctx.fillStyle = rgb(HORSE.neck.colors.ink);
    bctx.fill();
    path(bctx, b.inner);
    bctx.fillStyle = rgb(HORSE.neck.colors.fill);
    bctx.fill();
    bctx.restore();
  }
  bctx.globalCompositeOperation = 'destination-in';
  bctx.drawImage(assets.images['horse_mane_visible.png'], 0, 0);
  ctx.drawImage(blocks, 0, 0);
  ctx.drawImage(assets.images['horse_neck_band.png'], 0, 0);
  return source;
};

/** eyeT: story time for the eye only (defaults to T); pose: a fixed motion frame instead of sampleMotion(T). Both only for stills */
const renderHorse = (canvas: HTMLCanvasElement, assets: MascotAssets, T: number, eyeT = T, pose?: MotionFrame) => {
  const frame = pose ?? sampleMotion(T);
  const body = fromMat3(frame.body);
  const ctx = context2d(canvas);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.setTransform(...VIEW);

  const tail = HORSE.pieces.tail;
  const tailMesh = getMesh(assets.images[tail.file], 'tail', [0, 0, tail.size[0], tail.size[1]], 22);
  const spine = new Spine(frame.tail, HORSE.tail.length, HORSE.tail.axis, HORSE.tail.spineN);
  ctx.save();
  transform(ctx, body);
  drawMesh(ctx, assets.images[tail.file], tailMesh, tailMapper(tail.pivot, HORSE.tail.axis, spine, HORSE.tail.pivot));
  ctx.restore();

  drawLeg(ctx, assets, 'RH', frame);
  drawLeg(ctx, assets, 'RF', frame);

  const layer = makeCanvas(WIDTH, HEIGHT);
  const lctx = context2d(layer);
  lctx.setTransform(...VIEW);
  drawLeg(lctx, assets, 'LH', frame);
  blit(ctx, layer);

  const neck = neckSource(assets, frame);
  const neckMesh = getMesh(assets.images['horse_neck.png'], 'neck', [0, 0, HORSE.neck.w, HORSE.neck.h], 24);
  const neckLayer = makeCanvas(WIDTH, HEIGHT);
  const nctx = context2d(neckLayer);
  nctx.setTransform(...multiply(multiply(VIEW, body), FRAME));
  drawMesh(nctx, neck, neckMesh, neckMap(frame.neck));
  const extension = makeCanvas(WIDTH, HEIGHT);
  const ectx = context2d(extension);
  ectx.setTransform(...multiply(multiply(VIEW, body), FRAME));
  drawMesh(ectx, assets.images['horse_neck_extension.png'], neckMesh, neckMap(frame.neck));
  const removal = makeCanvas(WIDTH, HEIGHT);
  const rctx = context2d(removal);
  rctx.drawImage(extension, 0, 0);
  rctx.globalCompositeOperation = 'destination-out';
  drawImage(rctx, assets.images['horse_extension_allowed.png'], multiply(multiply(VIEW, body), FRAME));
  nctx.save();
  nctx.setTransform(1, 0, 0, 1, 0, 0);
  nctx.globalCompositeOperation = 'destination-out';
  nctx.drawImage(removal, 0, 0);
  nctx.restore();

  const bust = makeCanvas(WIDTH, HEIGHT);
  const bctx = context2d(bust);
  bctx.drawImage(neckLayer, 0, 0);
  bctx.setTransform(...VIEW);
  const headM = multiply(
    body,
    multiply(
      FRAME,
      multiply(
        rotation(frame.neck, HORSE.neck.pivotFrame[0], HORSE.neck.pivotFrame[1]),
        multiply(
          rotation(frame.head, HORSE.neck.headPivotFrame[0], HORSE.neck.headPivotFrame[1]),
          translation(HORSE.head.offset[0], HORSE.head.offset[1]),
        ),
      ),
    ),
  );
  drawImage(bctx, assets.images['horse_head.png'], headM);
  bctx.save();
  transform(bctx, headM);
  bctx.beginPath();
  bctx.rect(-10000, -10000, 20000, 20000);
  bctx.rect(0, 0, HORSE.head.earClip[0], HORSE.head.earClip[1]);
  bctx.clip('evenodd');
  transform(
    bctx,
    multiply(rotation(frame.hair, HORSE.head.hairPivot[0], HORSE.head.hairPivot[1]), translation(HORSE.head.hairXY[0], HORSE.head.hairXY[1])),
  );
  bctx.drawImage(assets.images['horse_head_hair.png'], 0, 0);
  bctx.restore();
  drawImage(bctx, assets.images[horseEyeFile(eyeT)], headM);

  const frontM = multiply(body, FRAME);
  drawImage(bctx, assets.images['horse_body_static.png'], frontM);
  const bodyMesh = getMesh(assets.images['horse_body.png'], 'haunch', HORSE.haunch.roi, 20);
  bctx.save();
  transform(bctx, frontM);
  drawMesh(bctx, assets.images['horse_body.png'], bodyMesh, haunchMap(frame.haunch));
  bctx.restore();
  drawImage(bctx, assets.images['horse_saddle.png'], frontM);

  const seamLayer = makeCanvas(WIDTH, HEIGHT);
  const sctx = context2d(seamLayer);
  sctx.setTransform(...multiply(multiply(VIEW, body), FRAME));
  const [rx0, ry0, rx1, ry1] = HORSE.haunch.roi;
  const seamMesh = getMesh(assets.images['horse_seam.png'], 'seam', [0, 0, rx1 - rx0, ry1 - ry0], 18);
  const hm = haunchMap(frame.haunch);
  drawMesh(sctx, assets.images['horse_seam.png'], seamMesh, (x, y) => hm(x + rx0, y + ry0));
  const seamMask = makeCanvas(WIDTH, HEIGHT);
  const mctx = context2d(seamMask);
  mctx.drawImage(layer, 0, 0);
  mctx.globalCompositeOperation = 'destination-in';
  mctx.drawImage(seamLayer, 0, 0);
  bctx.save();
  bctx.setTransform(1, 0, 0, 1, 0, 0);
  bctx.globalCompositeOperation = 'destination-out';
  bctx.drawImage(seamMask, 0, 0);
  bctx.restore();
  blit(ctx, bust);
  drawLeg(ctx, assets, 'LF', frame);
};

export const HorseMascot: React.FC<{T: number; eyeT?: number; pose?: MotionFrame}> = ({T, eyeT = T, pose}) => {
  const ref = useMascotCanvas((canvas, assets) => renderHorse(canvas, assets, T, eyeT, pose), [T, eyeT, pose]);
  const left = (ORIGIN[0] + canvasOffsetX(T)) / HORSE.pxu;
  const top = HORSE.groundV + (ORIGIN[1] - HORSE.ground) / HORSE.pxu;
  return (
    <canvas
      ref={ref}
      width={WIDTH}
      height={HEIGHT}
      style={{
        position: 'absolute',
        left,
        top,
        width: SIZE[0] / HORSE.pxu,
        height: SIZE[1] / HORSE.pxu,
        transformOrigin: '0 0',
      }}
    />
  );
};
