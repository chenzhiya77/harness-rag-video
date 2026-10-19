/**
 * Chapter 1 (入库流程) — shared look + tiny helpers.
 * Visual grammar: left→right = pipeline order; ground → sky = text → knowledge;
 * threads = provenance (never cut). Colours carry on from the opening:
 * chunks amber, entities cyan-family by type, merged/canonical entities gold.
 */
import {clamp, easeInOutCubic, lerp} from '../lib/math';

export const C = {
  gold: '#FFC46B',
  goldL: '#FFE0A6',
  cream: '#FFF5E6',
  lav: '#C9C4F2',
  dim: '#8F89CC',
  mute: '#ABA5E6',
  line: '#5D57B8',
  ink: '#0B0926',
  P: '#7FE3FF', // 人物
  L: '#8BF0C2', // 地点
  W: '#CDB0FF', // 作品
  canon: '#FFD27A',
  no: '#FF8E8E',
};
export const SANS = '"Noto Sans SC", "Noto Sans CJK SC", sans-serif';
export const SERIF = '"Noto Serif CJK SC", "Noto Serif SC", serif';
export const MONO = '"Liberation Mono", monospace';

export const seg = (t: number, a: number, b: number) => clamp((t - a) / (b - a));
/** 0 → 1 → 0 window with fade in/out */
export const win = (t: number, a: number, b: number, fi = 0.4, fo = 0.4) => Math.max(0, Math.min(seg(t, a, a + fi), 1 - seg(t, b - fo, b)));
export const eio = easeInOutCubic;
export const lerp2 = (a: {x: number; y: number}, b: {x: number; y: number}, u: number) => ({x: lerp(a.x, b.x, u), y: lerp(a.y, b.y, u)});
export const f1 = (v: number) => v.toFixed(1);

// ---------------------------------------------------------------- text measurement (canvas in the renderer, estimate elsewhere)
let ctx: CanvasRenderingContext2D | null = null;
const cache = new Map<string, number>();
const approx = (s: string) => {
  let w = 0;
  for (const ch of s) w += /[\u0000-\u00ff]/.test(ch) ? (ch === ' ' ? 0.3 : 0.56) : 1;
  return w;
};
export const tw = (s: string, fs: number, weight = 400, family = SANS) => {
  const key = `${weight}|${family}|${s}`;
  let w = cache.get(key);
  if (w === undefined) {
    if (typeof document !== 'undefined') {
      if (!ctx) ctx = document.createElement('canvas').getContext('2d');
      ctx!.font = `${weight} 100px ${family}`;
      w = ctx!.measureText(s).width / 100;
    } else w = approx(s);
    cache.set(key, w);
  }
  return w * fs;
};

/** a 4-point sparkle star (entity glyph) */
export const starPath = (x: number, y: number, r: number) => {
  const k = r * 0.32;
  return `M ${f1(x)} ${f1(y - r)} L ${f1(x + k)} ${f1(y - k)} L ${f1(x + r)} ${f1(y)} L ${f1(x + k)} ${f1(y + k)} L ${f1(x)} ${f1(y + r)} L ${f1(x - k)} ${f1(y + k)} L ${f1(x - r)} ${f1(y)} L ${f1(x - k)} ${f1(y - k)} Z`;
};

export type Cam = {x: number; y: number; z: number};
export type CamKey = {t: number; x: number; y: number; z: number};
/** eased piecewise camera; zoom interpolated in log space */
export const camAt = (keys: CamKey[], t: number): Cam => {
  if (t <= keys[0].t) return keys[0];
  for (let i = 0; i < keys.length - 1; i++) {
    const a = keys[i];
    const b = keys[i + 1];
    if (t <= b.t) {
      const u = eio((t - a.t) / (b.t - a.t));
      return {x: lerp(a.x, b.x, u), y: lerp(a.y, b.y, u), z: Math.exp(lerp(Math.log(a.z), Math.log(b.z), u))};
    }
  }
  return keys[keys.length - 1];
};
