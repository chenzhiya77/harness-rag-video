/**
 * 第 34 轮：S3 穿旋臂的逆光（Ch2Final / Ch2Animatic32 的 s3fx 开关，默认关）。镜头是原来的。
 *  - 数据 public/ch2final/s3/s3.json（ch2_concept/m34_s3.py export）：旧 11.0083 s 起每 1/120 s 一行，和 neb.json 同一格——
 *    逆光的权重 rimb；fx.rim 是画法的参数（nebula.ts 的 S3Fx、PLANET_FS_RIM）。
 *  - 在建星云之前把 rimb 换进 neb.json 的行（换的是数据本身：row() 两行之间的插值也跟着走）。表两头的行权重是 0：F1、F3 和后面原来的行接得上。
 *  - 用户看了以后不要的：第 1 步的贴身镜头（A）、第 2 步的近处的尘（尾流、弓形光在原来的镜头上也不成立），
 *    留在 ch2_concept/out25/tune/r32/s3/kept_A/；第 3 步的共鸣（问题环打出的波、琥珀色的亮路、擦肩星的字），留在 kept_res/。
 */
import type {NebData, S3Fx} from '../ch2final/nebula';

export interface S3Row {t: number; rimb: number}
export interface S3Data {t0: number; dt: number; i0: number; n: number; rows: S3Row[]; fx: S3Fx}

/** neb.json with S3's rim weight swapped into its rows (a new rows array; the table has to sit on neb.json's own 1/120 s grid) */
export function s3Rows(D: NebData, S: S3Data): NebData {
  const stale = () => new Error('ch2final/s3/s3.json does not match ch2final/neb.json: re-run `python ch2_concept/m34_s3.py export`');
  if (Math.abs(D.t0 - S.t0) > 1e-9 || Math.abs(D.dt - S.dt) > 1e-12 || S.rows.length !== S.n) throw stale();
  const rows = D.rows.slice();
  S.rows.forEach((s, j) => {
    const k = S.i0 + j, r = rows[k];
    if (!r || Math.abs(r.t - s.t) > 1e-6) throw stale();
    rows[k] = {...r, rimb: s.rimb};
  });
  return {...D, rows};
}
