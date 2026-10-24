import {DependencyList, useLayoutEffect, useRef, useState} from 'react';
import {continueRender, delayRender, staticFile} from 'remotion';
import {DUCK, HORSE} from './data';
import {Mat3, MascotAssets, Pt} from './types';

export type Mat2 = [number, number, number, number, number, number];
export const IDENTITY: Mat2 = [1, 0, 0, 1, 0, 0];

export const multiply = (m: Mat2, n: Mat2): Mat2 => [
  m[0] * n[0] + m[2] * n[1],
  m[1] * n[0] + m[3] * n[1],
  m[0] * n[2] + m[2] * n[3],
  m[1] * n[2] + m[3] * n[3],
  m[0] * n[4] + m[2] * n[5] + m[4],
  m[1] * n[4] + m[3] * n[5] + m[5],
];

export const translation = (x: number, y: number): Mat2 => [1, 0, 0, 1, x, y];
export const scaling = (x: number, y = x): Mat2 => [x, 0, 0, y, 0, 0];
export const rotation = (deg: number, cx = 0, cy = 0): Mat2 => {
  const a = (deg * Math.PI) / 180;
  const c = Math.cos(a);
  const s = Math.sin(a);
  return [c, s, -s, c, cx - c * cx + s * cy, cy - s * cx - c * cy];
};
export const fromMat3 = (m: Mat3): Mat2 => [m[0][0], m[1][0], m[0][1], m[1][1], m[0][2], m[1][2]];
export const apply = (m: Mat2, x: number, y: number): Pt => [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]];
export const transform = (ctx: CanvasRenderingContext2D, m: Mat2) => ctx.transform(...m);

const files = new Set<string>();
for (const p of Object.values(HORSE.pieces)) files.add(p.file);
for (const p of Object.values(DUCK.layers)) files.add(p.file);
for (const state of Object.values(DUCK.eyes)) for (const p of Object.values(state)) files.add(p.file);
[
  'horse_body.png',
  'horse_body_static.png',
  'horse_saddle.png',
  'horse_extension_allowed.png',
  'horse_seam.png',
  'horse_neck.png',
  'horse_neck_band.png',
  'horse_neck_extension.png',
  'horse_mane_visible.png',
  'horse_mane_shadow.png',
  'horse_head.png',
  'horse_head_eye.png',
  'horse_head_eye_surprised.png',
  'horse_head_eye_blink.png',
  'horse_head_eye_happy.png',
  'horse_head_hair.png',
].forEach((f) => files.add(f));

let pending: Promise<MascotAssets> | null = null;
const loadAssets = () => {
  if (!pending) {
    pending = Promise.all(
      [...files].map(
        (file) =>
          new Promise<[string, HTMLImageElement]>((resolve, reject) => {
            const img = new Image();
            img.onload = () => resolve([file, img]);
            img.onerror = () => reject(new Error(`Cannot load mascot asset ${file}`));
            img.src = staticFile(`mascot/${file}`);
          }),
      ),
    ).then((entries) => ({images: Object.fromEntries(entries)}));
  }
  return pending;
};

export const useMascotCanvas = (
  draw: (canvas: HTMLCanvasElement, assets: MascotAssets) => void,
  deps: DependencyList,
) => {
  const ref = useRef<HTMLCanvasElement>(null);
  const [assets, setAssets] = useState<MascotAssets | null>(null);
  const [handle] = useState(() => delayRender('Load and draw mascot artwork'));
  const done = useRef(false);
  useLayoutEffect(() => {
    let live = true;
    loadAssets().then((a) => {
      if (live) setAssets(a);
    });
    return () => {
      live = false;
    };
  }, []);
  useLayoutEffect(() => {
    if (!assets || !ref.current) return;
    draw(ref.current, assets);
    if (!done.current) {
      done.current = true;
      continueRender(handle);
    }
    // The caller supplies the story-time dependencies.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [assets, ...deps]);
  return ref;
};

export const makeCanvas = (w: number, h: number) => {
  const canvas = document.createElement('canvas');
  canvas.width = Math.max(1, Math.round(w));
  canvas.height = Math.max(1, Math.round(h));
  return canvas;
};

export const context2d = (canvas: HTMLCanvasElement) => {
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('Canvas 2D is unavailable');
  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = 'high';
  return ctx;
};

export const drawImage = (ctx: CanvasRenderingContext2D, img: HTMLImageElement | HTMLCanvasElement, m: Mat2) => {
  ctx.save();
  transform(ctx, m);
  ctx.drawImage(img, 0, 0);
  ctx.restore();
};

export type Mesh = {triangles: [Pt, Pt, Pt][]};

export const buildMesh = (img: HTMLImageElement, region: [number, number, number, number], step: number): Mesh => {
  const source = makeCanvas(img.naturalWidth, img.naturalHeight);
  const sctx = context2d(source);
  sctx.drawImage(img, 0, 0);
  const alpha = sctx.getImageData(0, 0, source.width, source.height).data;
  const triangles: [Pt, Pt, Pt][] = [];
  const visible = (x: number, y: number) => {
    const xx = Math.max(0, Math.min(source.width - 1, Math.round(x)));
    const yy = Math.max(0, Math.min(source.height - 1, Math.round(y)));
    return alpha[(yy * source.width + xx) * 4 + 3] > 2;
  };
  for (let y = region[1]; y < region[3]; y += step) {
    const y1 = Math.min(region[3], y + step);
    for (let x = region[0]; x < region[2]; x += step) {
      const x1 = Math.min(region[2], x + step);
      const a: Pt = [x, y];
      const b: Pt = [x1, y];
      const c: Pt = [x1, y1];
      const d: Pt = [x, y1];
      if (visible(x, y) || visible(x1, y) || visible(x1, y1) || visible(x, y1) || visible((x + x1) / 2, (y + y1) / 2)) {
        triangles.push([a, b, c], [a, c, d]);
      }
    }
  }
  return {triangles};
};

const expandTriangle = (points: [Pt, Pt, Pt]): [Pt, Pt, Pt] => {
  const cx = (points[0][0] + points[1][0] + points[2][0]) / 3;
  const cy = (points[0][1] + points[1][1] + points[2][1]) / 3;
  return points.map(([x, y]) => {
    const d = Math.hypot(x - cx, y - cy) || 1;
    return [x + ((x - cx) / d) * 0.55, y + ((y - cy) / d) * 0.55] as Pt;
  }) as [Pt, Pt, Pt];
};

const drawTriangle = (
  ctx: CanvasRenderingContext2D,
  img: CanvasImageSource,
  source: [Pt, Pt, Pt],
  target: [Pt, Pt, Pt],
) => {
  const d = expandTriangle(target);
  const [[sx0, sy0], [sx1, sy1], [sx2, sy2]] = source;
  const [[dx0, dy0], [dx1, dy1], [dx2, dy2]] = d;
  const den = sx0 * (sy1 - sy2) + sx1 * (sy2 - sy0) + sx2 * (sy0 - sy1);
  if (Math.abs(den) < 1e-8) return;
  const a = (dx0 * (sy1 - sy2) + dx1 * (sy2 - sy0) + dx2 * (sy0 - sy1)) / den;
  const c = (dx0 * (sx2 - sx1) + dx1 * (sx0 - sx2) + dx2 * (sx1 - sx0)) / den;
  const e = (dx0 * (sx1 * sy2 - sx2 * sy1) + dx1 * (sx2 * sy0 - sx0 * sy2) + dx2 * (sx0 * sy1 - sx1 * sy0)) / den;
  const b = (dy0 * (sy1 - sy2) + dy1 * (sy2 - sy0) + dy2 * (sy0 - sy1)) / den;
  const dd = (dy0 * (sx2 - sx1) + dy1 * (sx0 - sx2) + dy2 * (sx1 - sx0)) / den;
  const f = (dy0 * (sx1 * sy2 - sx2 * sy1) + dy1 * (sx2 * sy0 - sx0 * sy2) + dy2 * (sx0 * sy1 - sx1 * sy0)) / den;
  ctx.save();
  ctx.beginPath();
  ctx.moveTo(dx0, dy0);
  ctx.lineTo(dx1, dy1);
  ctx.lineTo(dx2, dy2);
  ctx.closePath();
  ctx.clip();
  ctx.transform(a, b, c, dd, e, f);
  ctx.drawImage(img, 0, 0);
  ctx.restore();
};

export const drawMesh = (
  ctx: CanvasRenderingContext2D,
  img: CanvasImageSource,
  mesh: Mesh,
  map: (x: number, y: number) => Pt,
) => {
  for (const source of mesh.triangles) {
    drawTriangle(ctx, img, source, source.map(([x, y]) => map(x, y)) as [Pt, Pt, Pt]);
  }
};

const dir = (theta: number): Pt => [-Math.sin(theta), Math.cos(theta)];
const normal = (theta: number): Pt => [-Math.cos(theta), -Math.sin(theta)];

export class Spine {
  private readonly s: number[];
  private readonly th: number[];
  private readonly c0: Pt;
  private readonly c1: Pt;
  private readonly pieces: {sa: number; sb: number; tha: number; k: number; c: Pt; center: Pt | null}[];

  constructor(dev: number[], length: number, axisDeg: number, private readonly nOff: number) {
    this.s = dev.map((_, i) => ((i + 0.5) * length) / dev.length);
    this.th = dev.map((v) => ((axisDeg + v) * Math.PI) / 180);
    const d0 = dir(this.th[0]);
    const m0 = normal(this.th[0]);
    this.c0 = [this.s[0] * d0[0] + nOff * m0[0], this.s[0] * d0[1] + nOff * m0[1]];
    let c: Pt = [...this.c0];
    this.pieces = [];
    for (let j = 0; j < this.s.length - 1; j++) {
      const ds = this.s[j + 1] - this.s[j];
      const k = (this.th[j + 1] - this.th[j]) / ds;
      let center: Pt | null = null;
      if (Math.abs(k) > 1e-8) {
        const m = normal(this.th[j]);
        center = [c[0] + m[0] / k, c[1] + m[1] / k];
      }
      this.pieces.push({sa: this.s[j], sb: this.s[j + 1], tha: this.th[j], k, c: [...c], center});
      if (center) {
        const m1 = normal(this.th[j + 1]);
        c = [center[0] - m1[0] / k, center[1] - m1[1] / k];
      } else {
        const d = dir(this.th[j]);
        c = [c[0] + ds * d[0], c[1] + ds * d[1]];
      }
    }
    this.c1 = c;
  }

  private theta(s: number) {
    if (s <= this.s[0]) return this.th[0];
    if (s >= this.s[this.s.length - 1]) return this.th[this.th.length - 1];
    for (let i = 0; i < this.s.length - 1; i++) {
      if (s <= this.s[i + 1]) {
        const t = (s - this.s[i]) / (this.s[i + 1] - this.s[i]);
        return this.th[i] + (this.th[i + 1] - this.th[i]) * t;
      }
    }
    return this.th[this.th.length - 1];
  }

  forward(s: number, n: number): Pt {
    const th = this.theta(s);
    let c: Pt;
    if (s <= this.s[0]) {
      const d = dir(this.th[0]);
      c = [this.c0[0] + (s - this.s[0]) * d[0], this.c0[1] + (s - this.s[0]) * d[1]];
    } else if (s > this.s[this.s.length - 1]) {
      const d = dir(this.th[this.th.length - 1]);
      c = [this.c1[0] + (s - this.s[this.s.length - 1]) * d[0], this.c1[1] + (s - this.s[this.s.length - 1]) * d[1]];
    } else {
      const p = this.pieces.find((q) => s > q.sa && s <= q.sb)!;
      if (p.center) {
        c = [p.center[0] + Math.cos(th) / p.k, p.center[1] + Math.sin(th) / p.k];
      } else {
        const d = dir(p.tha);
        c = [p.c[0] + (s - p.sa) * d[0], p.c[1] + (s - p.sa) * d[1]];
      }
    }
    const nn = n - this.nOff;
    return [c[0] - nn * Math.cos(th), c[1] - nn * Math.sin(th)];
  }
}

export const tailMapper = (
  sourcePivot: Pt,
  axisDeg: number,
  spine: Spine,
  target: Pt,
  scale = 1,
) => {
  const a = (axisDeg * Math.PI) / 180;
  const rd = dir(a);
  const rm = normal(a);
  return (x: number, y: number): Pt => {
    const u = x - sourcePivot[0];
    const v = y - sourcePivot[1];
    const s = u * rd[0] + v * rd[1];
    const n = u * rm[0] + v * rm[1];
    const q = spine.forward(s, n);
    return [(target[0] + q[0]) * scale, (target[1] + q[1]) * scale];
  };
};

export const smoothstep = (a: number, b: number, x: number) => {
  const t = Math.max(0, Math.min(1, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

export const path = (ctx: CanvasRenderingContext2D, points: Pt[]) => {
  ctx.beginPath();
  points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
  ctx.closePath();
};

export const rgb = (c: [number, number, number], alpha = 1) => `rgba(${c[0]},${c[1]},${c[2]},${alpha})`;
