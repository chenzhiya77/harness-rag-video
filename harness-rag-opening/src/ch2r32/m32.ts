/**
 * 第 32 轮 · m32（30 s 出云俯冲的运动块面）：
 *  - standOverride：S7 站在叶上一直朝西（起跳方向 285°），原来 44.0–44.9 s 的原地掉头 151° 换成下蹲蓄力。
 *    改的是正俯视（pondtop）和空中（pondair）两张逐帧表里鸟的那几列：取 45.0 s（起跳前、已经朝西）的姿态，
 *    站立时放平（俯仰 0），44.0–44.6 s 低头下蹲（−10°、往下 0.18），44.6–45.0 s 弹回 45.0 s 的姿态接上原来的压弯回弹。45.0 s 以后不动。
 *  - topRiderOverride（贴背跟坠，m32='rider'）：正俯视那套从旧 34.2 s 起就要画（交叉淡化提前），镜头两套列（cam0 0–12、cam1 13–24）
 *    照 m32_rider.json 的 top.cam 走到 39.0 s（落叶特写往上拉开到原来的镜头），36.0 s 之前鸟的列（31–44）照 top.bird（飞着、张翅落叶）。
 */
import type {M32} from '../ch2final/cloudframe';

const s5 = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * t * (10 - 15 * t + 6 * t * t); };

/** rowAt: the table's own row at a time (before any override); P / R: the bird's position / rotation columns (R = X0 U0 F0 X1 U1 F1 X2 U2 F2) */
export function standOverride(rowAt: (t: number) => number[], P: number, R: number, S: M32['stand']): (t: number, r: number[]) => number[] {
  const ref = rowAt(S.ref_t);
  const X = [ref[R], ref[R + 3], ref[R + 6]], U = [ref[R + 1], ref[R + 4], ref[R + 7]], F = [ref[R + 2], ref[R + 5], ref[R + 8]];
  const p0 = Math.asin(Math.max(-1, Math.min(1, F[1])));            // the launch pose's pitch (about 6.8 deg)
  const [c0, c1, c2] = S.crouch, cd = (S.crouch_deg * Math.PI) / 180;
  return (t, r) => {
    if (t < S.t[0] - 1e-9 || t >= S.t[1]) return r;
    let pitch = 0, dy = 0;
    if (t >= c0) {
      if (t < c1) { const a = s5(c0, c1, t); pitch = cd * a; dy = S.crouch_dy * a; }
      else { const b = s5(c1, c2, t); pitch = cd + (p0 - cd) * b; dy = S.crouch_dy * (1 - b); }
    }
    const ang = pitch - p0, ca = Math.cos(ang), sa = Math.sin(ang);
    const Fn = [0, 1, 2].map((i) => F[i] * ca + U[i] * sa), Un = [0, 1, 2].map((i) => U[i] * ca - F[i] * sa);
    const o = r.slice();
    for (let i = 0; i < 3; i++) { o[R + 3 * i] = X[i]; o[R + 3 * i + 1] = Un[i]; o[R + 3 * i + 2] = Fn[i]; }
    o[P] = ref[P]; o[P + 1] = ref[P + 1] + dy; o[P + 2] = ref[P + 2];
    return o;
  };
}

/** linear lookup in 60 Hz rows starting at t0 (clamped) */
const lookup = (rows: number[][], t0: number, hz: number, t: number) => {
  const f = Math.min(Math.max((t - t0) * hz, 0), rows.length - 1), i = Math.min(Math.floor(f), rows.length - 2), w = f - i;
  return rows[i].map((v, k) => v * (1 - w) + rows[i + 1][k] * w);
};

/** the top-down table under the rider lens: the stand (as above) from 36.0 on, the flying bird before, the lens from t0 to cam_t1 */
export function topRiderOverride(stand: (t: number, r: number[]) => number[], T: NonNullable<M32['top']>): (t: number, r: number[]) => number[] {
  return (t, r) => {
    let o = r;
    if (t < T.bird_t1 - 1e-9) {
      const b = lookup(T.bird, T.t0, T.hz, t); o = o.slice();
      for (let k = 0; k < 14; k++) o[31 + k] = b[k];                     // P 31–33, R 34–42, MU 43, spread 44
    } else o = stand(t, o);
    if (t >= T.t0 - 1e-9 && t <= T.cam_t1 + 1e-9) {
      const c = lookup(T.cam, T.t0, T.hz, t); if (o === r) o = o.slice();
      for (let k = 0; k < 25; k++) o[k] = c[k];                          // cam0 O f r u F (0–12), cam1 pos f r u (13–24)
    }
    return o;
  };
}
