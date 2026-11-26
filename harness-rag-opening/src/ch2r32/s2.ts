/**
 * 第 33 轮 · 第 2 步：S2 问题成星「问号点火，收字成环」的运动块面（Ch2Final / Ch2Animatic32 的 s2 开关，默认关）。
 *  - 数据 public/ch2final/s2/s2.json（ch2_concept/m33_s2.py export）：新时间 6.5–11.0 s 每 1/120 s 一行——镜头（C r u f F）、星球 P、
 *    环的框（n e1 e2）、光 Lb、环的字条相位、开场那几样权重（星球大小 ps、「？」qop、点 dot / dgrow、字 gop、尘埃 dust、环的底纹 ring_in、
 *    钻石环 dia、底色 bgk）、13 个字的 (x y z 大小 透明度)、环上每一格字的亮度（slot）；edges 是字条一遍里每个字的边界；dust 是沿新路线的尘埃。
 *  - 星云画面按旧时间问行（nebula.ts row()）。这一段已经退出时间表：把旧时间换回新时间（newOf），在表里两行之间插值，换掉运动和权重；
 *    画法参数（曝光、星系、光的颜色……）照原来的行。旧 11.0 s = 新 11.0 s（时间表的节点）起回到原来的行：F1 的位置、朝向、速度在表里接上了。
 */
import type {NebRow} from '../ch2final/nebula';
import {newOf} from './timemap';

export interface S2Row {
  t: number; C: number[]; r: number[]; u: number[]; f: number[]; F: number; P: number[]; Lb: number[]; n: number[]; e1: number[]; e2: number[];
  ring_phase: number; ps: number; qop: number; dot: number; dgrow: number; gop: number; dust: number; ring_in: number; dia: number; bgk: number;
  g: number[]; slot: number[]; deep?: number;
  bow?: number; wk?: number; dnear?: number; hd?: number[];      // r33 第 4 步 (s2fx)
}
export interface S2Data {
  t0: number; hz: number; t1: number; rows: S2Row[]; edges: number[]; dust: number[][]; dust_far: number; keys: Record<string, unknown>;
  glow?: {amp: number; sig: number; col: number[]};   // r33 s2deep (ch2_concept/m33_s2_deep.py export)
  fx?: {wake_amp: number; wake_col: number[]; near_amp: number; near_col: number[]; bow: {z0: number; k: number; wid: number; back: number; col: number[]}};
  wake?: number[]; dust_near?: number[][];          // r33 第 4 步 (s2fx): the wake's motes (8 numbers each), the near dust
}

const FIELDS = ['C', 'r', 'u', 'f', 'F', 'P', 'Lb', 'n', 'e1', 'e2', 'ring_phase', 'ps', 'qop', 'dot', 'dgrow', 'gop', 'dust', 'ring_in', 'dia', 'bgk', 'g', 'slot', 'deep', 'bow', 'wk', 'dnear', 'hd'] as const;
const UNIT = new Set<string>(['r', 'u', 'f', 'n', 'e1', 'e2', 'Lb', 'hd']);

/** the table at new time tn, between its two rows (unit vectors renormalised) */
export function s2At(D: S2Data, tn: number): S2Row {
  const n = D.rows.length, x = Math.min(n - 1, Math.max(0, (tn - D.t0) * D.hz)), i0 = Math.floor(x), w = x - i0;
  const a = D.rows[i0], b = D.rows[Math.min(n - 1, i0 + 1)];
  if (w < 1e-6) return a;
  const o: Record<string, unknown> = {t: tn};
  for (const k of FIELDS) {
    const p = a[k], q = b[k];
    if (p === undefined || q === undefined) continue;
    if (typeof p === 'number') o[k] = p + ((q as number) - p) * w;
    else {
      const v = (p as number[]).map((y, j) => y + ((q as number[])[j] - y) * w);
      if (UNIT.has(k)) { const l = Math.hypot(v[0], v[1], v[2]); o[k] = v.map((y) => y / l); }
      else o[k] = v;
    }
  }
  return o as unknown as S2Row;
}

/** the nebula row at OLD time t: inside S2 the motion and the opening's weights come from the table */
export function s2RowOverride(D: S2Data): (t: number, r: NebRow) => NebRow {
  return (t, r) => {
    if (t >= D.t1 - 1e-9) return r;
    const tn = newOf(t);
    if (tn < D.t0) return r;
    const s = s2At(D, tn);
    return {
      ...r, C: s.C, r: s.r, u: s.u, f: s.f, F: s.F, P: s.P, Lb: s.Lb, n: s.n, e1: s.e1, e2: s.e2, ring_phase: s.ring_phase,
      ps: s.ps, qop: s.qop, dot: s.dot, dgrow: s.dgrow, gop: s.gop, dust: s.dust, ring_in: s.ring_in, dia: s.dia, bgk: s.bgk, s2g: s.g, slot: s.slot, deep: s.deep ?? 0,
      tn, bow: s.bow ?? 0, wk: s.wk ?? 0, dnear: s.dnear ?? 0, hd: s.hd,
    };
  };
}
