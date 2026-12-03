/**
 * 第 35 轮：星系换成 M81 的可见光版（Ch2Final / Ch2Animatic32 的 m81 开关，默认关）。镜头、星球、问题环、擦肩星、#02 / #07 都是原来的。
 *  - 数据 public/ch2final/m81/（ch2_concept/m35_gal.py export）：galaxy.bin（'GAG3'：每个柔光多一个淡出的倍数 k）和 m81.json——
 *    和 neb.json 同一格（旧时间，1/120 s）的曝光（这个星系重算的自动曝光表），尘每个通道的光学厚度 kappa_rgb、柔光的淡出 gas_res，
 *    F5 那条带的曝光和 gas_gain。
 *  - 在建星云之前把曝光换进 neb.json 的行，柔光不再加亮（gas_gain 一律 1：原来的星系穿臂时 1 → 3，新的星系的光本来就在柔光里）；
 *    建好以后把 kappa_rgb、gas_res 交给 Nebula（nebula.ts 的 kRGB、gasRes）。
 *  - 星系的做法在 ch2_concept/out25/tune/r32/s3/gal/gal7.py（不入库）：用户给的 M81 照片（NASA/JPL-Caltech/ESA/Harvard-Smithsonian CfA
 *    的合成图）定布局，颜色是眼睛看到的。
 *  - 第 35 轮 v4（11-27）：远处和中间是 M81 的光，镜头近处换回原来片子自己的星。galaxy.bin 'GAG4'（每颗星多中间距离的倍数和种类，
 *    每个柔光多一个下限），m81.json 的 lod 是四个按深度的窗口，建好以后交给 Nebula（nebula.ts 的 lod）。F5 那条带照旧。
 *  - 第 35 轮 v5（11-27）：命中区域近看靠原来片子自己的星团光——空泡壳上的亮星和壳的柔光近了淡掉，原来片子的 1800 个星团柔光排在
 *    柔光最后、下限 −1（只在近处亮），星团周围的盘光近处压淡。数据都在 galaxy.bin 里，这边不用改。
 *  - 第 35 轮 v7（11-28）：镜头离星团还远的时候（新时间 12.0–13.85 s），离镜头 60–125 gu 的臂化成星——每颗星多一项 B 的亮度、
 *    每个柔光多一个 B 的下限（galaxy.bin 'GAG6'），m81.json 的 lod 多 mid（窗口）、gate（按镜头离星团的距离开关）、T（星团的位置）。
 *    F1 和 15.2 s 以后和 v5 一样。
 *  - 第 35 轮 v8（11-28）：核球立起来、内盘加厚——只改 galaxy.bin 里粒子的位置和柔光的大小（m35_gal.stand_core），这边不用改。
 *  - 第 35 轮 v9（11-28）：镜头下面的地面星（galaxy.bin 星的种类 3，nebula.ts 里只在 B 开着时画）、粉结成串（只改数据）。
 */
import type {NebData} from '../ch2final/nebula';

export interface M81Data {
  t0: number;
  dt: number;
  n: number;
  expo: number[];
  gas_gain: number;
  kappa_rgb: [number, number, number];
  gas_res: [number, number];
  band_expo: number;
  band_gas_gain: number;
  /** r35 v4: depth windows (gu) -- star: M81 stars' mid-range gain, fade: M81 stars fade out, near: the near layer, gas: the glows' floors;
   *  r35 v7: mid = B's window, gate = B on by the lens's distance to T (none within [0], full [1]-[2], none beyond [3]), T = the target */
  lod?: {star: number[]; fade: number[]; near: number[]; gas: number[]; mid?: number[]; gate?: number[]; T?: number[]};
}

/** neb.json with the new galaxy's exposure and gas gain swapped into its rows (a new rows array; the table sits on neb.json's own grid) */
export function m81Rows(D: NebData, M: M81Data): NebData {
  const stale = () => new Error('ch2final/m81/m81.json does not match ch2final/neb.json: re-run `python ch2_concept/m35_gal.py export`');
  if (Math.abs(D.t0 - M.t0) > 1e-9 || Math.abs(D.dt - M.dt) > 1e-12 || M.expo.length !== M.n || D.rows.length !== M.n) throw stale();
  return {...D, rows: D.rows.map((r, k) => ({...r, expo: M.expo[k], gas_gain: M.gas_gain}))};
}
