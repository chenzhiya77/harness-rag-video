/**
 * 第 32 轮 · 两处「读」不再停着（用户：「Fix the S4 and S9 reads」，2026-11-25；Ch2Final / Ch2Animatic32 的 reads 开关）。时间都是旧章节时间。
 *  - S4 读切片（旧 20.9–24.35 s）：三条对词线一条条落下来（差点渴死 ↔ 四夜五日滴水未进 21.0 s → 哪儿 ↔ 莫贺延碛 21.8 s →
 *    唐僧 ↔ 玄奘 22.6 s），各自的高亮跟着落线亮起；镜头绕命中的星（#02）匀速转出 12°、推近 5 %（20.9–23.5 s），卡收起时（23.5–24.35 s）转回来——
 *    24.4 s（S5 开头）镜头和原来一样。改的是星云逐帧表（neb.json）里那几项（nebula.ts 的 rowOv）。
 *  - S9 读页（旧 53.9–56.6 s）：镜头往页上推近 8 %、绕页转 3°（53.9–56.0 s 匀速，56.0–56.6 s 回去，之后和原来一样）；马灯的光带从页顶扫到答案那几行，
 *    那几行亮起来；「莫贺延碛」四个字一个个从页上浮起，沿弧线飞进「西行」那个孔，到时一闪——金珠是这几个字凝成的
 *    （underfx3.ts 的页、dive.ts 的 floatGlyphs、underframe.ts 的 camOv）。
 */
import type {NebRow} from '../ch2final/nebula';
import type {CamU} from '../ch2final/under';

const clamp01 = (x: number) => Math.min(1, Math.max(0, x));
export const ss = (a: number, b: number, x: number) => { const t = clamp01((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const s5 = (x: number) => { const t = clamp01(x); return t * t * t * (10 - 15 * t + 6 * t * t); };
/** 0 -> 1 with a trapezoid speed (ramps a at each end, steady in between): a lens that keeps moving through a read */
const trap = (x: number, a = 0.15) => { const u = clamp01(x), v = 1 / (1 - a); return u < a ? (v * u * u) / (2 * a) : u > 1 - a ? 1 - (v * (1 - u) * (1 - u)) / (2 * a) : v * (a / 2 + u - a); };
/** out (steady) over [t0, t1], back (eased) over [t1, t2]: 0 outside */
const outBack = (t: number, t0: number, t1: number, t2: number) => (t <= t0 || t >= t2 ? 0 : t < t1 ? trap((t - t0) / (t1 - t0)) : 1 - s5((t - t1) / (t2 - t1)));

// ---------------------------------------------------------------- S4
const S4_T = [20.9, 23.5, 24.35], S4_PHI = (12 * Math.PI) / 180, S4_PUSH = 0.05;
const S4_LN = [21.0, 21.8, 22.6], S4_DLN = 0.35, S4_HL = 0.25, S4_DHL = 0.2;
const rotY = (v: number[], a: number) => [v[0] * Math.cos(a) + v[2] * Math.sin(a), v[1], -v[0] * Math.sin(a) + v[2] * Math.cos(a)];

/** the nebula row at t with the staggered matches and the arc round the hit star p02 (identity outside 20.6–24.4 s) */
export function s4RowOverride(p02: number[]): (t: number, r: NebRow) => NebRow {
  return (t, r) => {
    if (t < 20.6 || t > 24.4) return r;
    const o = {...r} as NebRow & {ln: number[]; hl: number[]};
    o.ln = S4_LN.map((a) => ss(a, a + S4_DLN, t));
    o.hl = S4_LN.map((a) => ss(a + S4_HL, a + S4_HL + S4_DHL, t));
    const w = outBack(t, S4_T[0], S4_T[1], S4_T[2]);
    if (w > 1e-6) {
      const a = S4_PHI * w, d = [r.C[0] - p02[0], r.C[1] - p02[1], r.C[2] - p02[2]], dr = rotY(d, a), k = 1 - S4_PUSH * w;
      o.C = [p02[0] + dr[0] * k, p02[1] + dr[1] * k, p02[2] + dr[2] * k];
      o.f = rotY(r.f, a); o.r = rotY(r.r, a); o.u = rotY(r.u, a);
    }
    return o;
  };
}

// ---------------------------------------------------------------- S9
export const S9_SWEEP = {t0: 53.95, dur: 0.8, y0: 60, y1: 400, half: 55, lit: [54.6, 55.0], block: [300, 505, 45, 830]};
export const S9_GLYPHS = {t0: 55.0, step: 0.12, lift: 0.15, fly: 0.9, cells: [11, 12, 13, 14], x: [190, 243, 297, 350], y: 397, cellPx: 54};
const S9_CAM = [53.9, 56.0, 56.6], S9_PUSH = 0.08, S9_PHI = (3 * Math.PI) / 180;

/** the page's sweep at t: [band centre y (page px), half width, band amp, answer-block lit] */
export function s9Sweep(t: number): [number, number, number, number] {
  const S = S9_SWEEP, y = S.y0 + (S.y1 - S.y0) * s5((t - S.t0) / S.dur);
  return [y, S.half, 0.55 * ss(S.t0 - 0.05, S.t0 + 0.1, t) * (1 - ss(S.t0 + S.dur, S.t0 + S.dur + 0.3, t)), 0.9 * ss(S.lit[0], S.lit[1], t)];
}

/** the lens pushed toward the page centre (identity outside 53.9–56.6 s) */
export function s9CamOverride(pageCentre: number[]): (t: number, c: CamU) => CamU {
  return (t, c) => {
    const w = outBack(t, S9_CAM[0], S9_CAM[1], S9_CAM[2]);
    if (w <= 0) return c;
    const a = S9_PHI * w, k = S9_PUSH * w, d = rotY([c.pos[0] - pageCentre[0], c.pos[1] - pageCentre[1], c.pos[2] - pageCentre[2]], a);
    const R = (v: number[]) => rotY(v, a) as [number, number, number];
    return {...c, pos: [pageCentre[0] + d[0] * (1 - k), pageCentre[1] + d[1] * (1 - k), pageCentre[2] + d[2] * (1 - k)], f: R(c.f), r: R(c.r), u: R(c.u)};
  };
}

/** the floating glyphs at t: world point, world cell size (m), alpha, atlas cell, rotation (deg); and the hole's flashes */
export function s9Glyphs(t: number, Q: number[][], PW: number, PH: number, west: number[], camPos: number[]) {
  const G = S9_GLYPHS, items: {p: number[]; size: number; a: number; cell: number; rot: number}[] = [], flashes: {p: number[]; amp: number}[] = [], dust: {p: number[]; a: number}[] = [];
  const ex = [0, 1, 2].map((i) => (Q[1][i] - Q[0][i]) / PW), ey = [0, 1, 2].map((i) => (Q[3][i] - Q[0][i]) / PH);
  let n = [ex[1] * ey[2] - ex[2] * ey[1], ex[2] * ey[0] - ex[0] * ey[2], ex[0] * ey[1] - ex[1] * ey[0]];
  const ln = Math.hypot(n[0], n[1], n[2]); n = n.map((v) => v / ln);
  const cen = [0, 1, 2].map((i) => (Q[0][i] + Q[2][i]) / 2);
  if ((camPos[0] - cen[0]) * n[0] + (camPos[1] - cen[1]) * n[1] + (camPos[2] - cen[2]) * n[2] < 0) n = n.map((v) => -v);
  const pxm = Math.hypot(ex[0], ex[1], ex[2]), cell = G.cellPx * pxm * (64 / 50);       // the atlas cell is 64 px for a 50 px glyph
  G.cells.forEach((c, k) => {
    const s0 = G.t0 + G.step * k, a = t - s0;
    if (a <= 0) return;
    const Pp = [0, 1, 2].map((i) => Q[0][i] + ex[i] * G.x[k] + ey[i] * G.y), lift = [0, 1, 2].map((i) => Pp[i] + n[i] * 0.04);
    const tArr = G.lift + G.fly;
    if (a < G.lift) {
      const e = s5(a / G.lift);
      items.push({p: [0, 1, 2].map((i) => Pp[i] + (lift[i] - Pp[i]) * e), size: cell * (1 + 0.15 * e), a: 0.35 + 0.25 * e, cell: c, rot: 0});   // (the glyph cloud's range: brighter clips to white)
    } else if (a < tArr) {
      const b = (a - G.lift) / G.fly, e = b * b * (3 - 2 * b);
      const mid = [0, 1, 2].map((i) => (lift[i] + west[i]) / 2 + n[i] * 0.12 + (i === 1 ? 0.3 : 0));
      const bez = (u: number) => [0, 1, 2].map((i) => (1 - u) * (1 - u) * lift[i] + 2 * (1 - u) * u * mid[i] + u * u * west[i]);
      items.push({p: bez(e), size: cell * (1.15 - 0.8 * e), a: 0.6 + 0.25 * e, cell: c, rot: 25 * Math.sin(3 * b + k) * e});
      for (let j = 1; j <= 4; j++) { const u = Math.max(0, e - 0.035 * j); dust.push({p: bez(u), a: 0.35 * (1 - j / 5)}); }
    } else if (a < tArr + 0.6) flashes.push({p: west, amp: 1.1 * Math.exp(-(a - tArr) / 0.18)});
  });
  return {items, flashes, dust};
}
