/**
 * 第 30 轮（续 11）· 荷塘正俯视 36.0–45.5 s 的一帧（GPU）：ch2_concept/final30_top.py 的 frame_f7 / ref 逐段照搬（F7 的画法挂在世界里，m8 的 s, l, y）：
 *   水（潭的青光、泥和焦散、光柱落点、光斑下的藕、「玄奘」断面的光、立着的东西在水上的影）→ 茎（殿堂的茎，按折射）→ 水里的月光柱、浮游的点
 *   → 涟漪、扫过的一圈、碎光、潭的光 → 关系的光丝和光珠 → 荷钱 → 浮萍、落瓣、别的花（俯视）→ 浮叶（F7 的贴图：叶脉、波浪边、杯形法线、纹理、露珠；
 *   按序叠，带接触影）→ 叶脉的光 → 叶缘的星 → 立叶林、「玄奘」立叶 → 粉荷 → 水面的亮圈 → 莫贺延碛的花 → 翠鸟（chars.ts）、金点 → 萤火、散景、四角的雾；
 * 8 个子帧平均，F7 的收尾（泛光阈值 0.06、四档、暗角 0.33、S 曲线），字（贴图、引线）在显示空间叠上去；44.0–45.5 s 和空中那套（pondframe.ts）交叉淡化。
 * 数据 public/ch2final/top/（final30_top.py export）。子帧的中间结果可以按段取出来（dumpStage），和 final30_top.py stage 逐段比。
 */
import {GL, Prog, Target, VS_FULL, imageTexture, loadImage, program, target} from './glu';
import {Post} from './post';
import {FTarget, TexHdr, fetchBin, ftarget, loadBins} from './pondenv';
import {PondFrame} from './pondframe';
import {topView} from './chars';

export const TOP_T0 = 36.0, TOP_T1 = 45.5;
type V3 = [number, number, number];
interface Step {name: string; S: number; f: number}
interface TopData {
  tex: TexHdr[]; T0: number; T1: number; TX0: number; TX1: number; row_hz: number; row_i0: number; row_w: number; mb: {n: number; shutter: number};
  n_float: number; n_young: number; n_forest: number; sprite_w: number; dew_off: number[]; dew_max: number;
  hero: Step[]; b707: Step[]; F_STEPS: number[]; lot: number[]; lot_kpm: number; b707_c: number[]; b707_kpm: number;
  flowers: {c: number[]; Rm: number; kpm: number; name: string; S: number; f: number}[];
  stems: number[][]; shafts: number[][]; motes: number[][]; mote_u: number[]; ou: {col: number[]; secs: {pts: number[][]; hw: number}[]}[];
  net: number[][]; casters: number[][]; young: number[][]; duck: number[][]; petals: number[][]; goldm: number[][];
  rel: Record<string, {par: number; I: number; front: number; pruned: boolean; th: number[]; kind: string; rel: string; name: string; cen: number[]; rad: number}>;
  xz: {cen: number[]; rad: number; name: string};
  beats: {T_LAND: number; T_LOTUS: number[]; T_POD: number[]; T_FLIP: number[]; HOPS: Record<string, number>; T_BLOOM: number[]; T_HOP2: number;
          PRUNE: Record<string, number>; TRAVEL: number; FILL: number};
  consts: Record<string, any>;
  label: {LABEL: Record<string, number[]>; REL_AT: Record<string, number[]>; order: number[]; rel_order: number[]};
}
interface LabelData {sprites: Record<string, {box: number[]; w: number; h: number}>; GREYC: number[]; P: number[]; L: number[]; ents: Record<string, number[]>}
interface RelSt {go: number; fill: number; I: number; pruned: number}
interface Beats {t: number; lotus: number; pod: number; flip: number; xz: number; bloom: number; sweep: number; rel: Record<number, RelSt>}
const fl = (v: number) => { const s = Number(v).toPrecision(9); return /[.e]/.test(s) ? s : s + '.0'; };
const v3s = (a: number[]) => `vec3(${fl(a[0])}, ${fl(a[1])}, ${fl(a[2])})`;
const v2s = (a: number[]) => `vec2(${fl(a[0])}, ${fl(a[1])})`;
const sstep = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const clamp01 = (x: number) => Math.min(1, Math.max(0, x));
const dot3 = (a: number[], b: number[]) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cvR = (sig: number) => ((Math.round(sig * 8 + 1) | 1) - 1) / 2;

// ---------------------------------------------------------------- the shared GLSL (constants from top.json)
function common(D: TopData) {
  const C = D.consts, K = C.cols as Record<string, number[]>, c40 = C.C40;
  const col = (h: string) => v3s(K[h]);
  return `#version 300 es
precision highp float; precision highp int;
const float PI = 3.141592653589793;
const float K40 = ${fl(C.K40)}, KSS0 = ${fl(C.KSS0)}, SC = ${fl(C.SC)}, DEPTH = ${fl(C.DEPTH)}, NW = ${fl(C.NW)}, SIG = ${fl(C.SIG)}, CT = ${fl(C.CT)};
const float A_AMB = ${fl(C.A_AMB)}, A_KEY = ${fl(C.A_KEY)}, A_BEAM = ${fl(C.A_BEAM)}, LEAF_H = ${fl(C.LEAF_H)}, LEAF_R = ${fl(C.LEAF_R)};
const vec2 EX40 = ${v2s(C.EX40)}, EY40 = ${v2s(C.EY40)};
const vec3 LK = ${v3s(C.LK)}, LB = ${v3s(C.LB)}, HK = ${v3s(C.HK)}, HB = ${v3s(C.HB)}, LK3 = ${v3s(C.LK3)}, LB3 = ${v3s(C.LB3)};
const vec3 O40 = ${v3s(c40.O)}, F40 = ${v3s(c40.f)}, R40 = ${v3s(c40.r)}, U40 = ${v3s(c40.u)}; const float FOC40 = ${fl(c40.F)};
const vec3 HZ = ${v3s(C.HZ)}, WBC = ${v3s(C.WBC)}, FACE = ${v3s(C.FACE)}; const float FACE_KQ40 = ${fl(C.FACE_KQ40)};
const vec3 MOONC = ${col('#CFDDF2')}, BEAMC = ${col('#DCEBFF')}, C_2A2418 = ${col('#2A2418')}, C_DFF8FF = ${col('#DFF8FF')}, C_16302A = ${col('#16302A')};
const vec3 C_9FE3F0 = ${col('#9FE3F0')}, C_A8F0FF = ${col('#A8F0FF')}, C_7FD8E8 = ${col('#7FD8E8')}, C_466E77 = ${col('#466E77')}, C_5F917C = ${col('#5F917C')};
const vec3 C_9DB596 = ${col('#9DB596')}, C_9FE8C8 = ${col('#9FE8C8')}, C_E7B5C2 = ${col('#E7B5C2')}, ENTP = ${col(C.ENT.P)}, GREYV = ${col(C.GREY)};
uniform vec2 uRes; uniform vec3 uO, uF, uR, uU; uniform float uFoc, uT;
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
// precise arctangents (the GPU's are ~1e-5 rad off; pondair.ts)
float atanp(float z) {
  bool big = abs(z) > 1.0; if (big) z = 1.0 / z;
  float w = z / (1.0 + sqrt(1.0 + z * z)), v = w / (1.0 + sqrt(1.0 + w * w)), v2 = v * v;
  float a = 4.0 * v * (1.0 - v2 * (1.0 / 3.0 - v2 * (1.0 / 5.0 - v2 * (1.0 / 7.0 - v2 * (1.0 / 9.0 - v2 / 11.0)))));
  return big ? (z > 0.0 ? 1.5707963267948966 : -1.5707963267948966) - a : a;
}
float atan2p(float y, float x) {
  if (x > 0.0) return atanp(y / x);
  if (x < 0.0) return atanp(y / x) + (y >= 0.0 ? PI : -PI);
  return y > 0.0 ? 0.5 * PI : (y < 0.0 ? -0.5 * PI : 0.0);
}
// exact bilinear at texel coordinates (texel centres at integers), clamped or wrapped (final30_top.bil)
vec4 bilT(sampler2D t, vec2 uv, bool wrap) {
  ivec2 sz = textureSize(t, 0); vec2 f0 = floor(uv), fr = uv - f0; ivec2 a = ivec2(f0), b = a + 1;
  if (wrap) { a = ivec2(mod(vec2(a), vec2(sz))); b = ivec2(mod(vec2(b), vec2(sz))); } else { a = clamp(a, ivec2(0), sz - 1); b = clamp(b, ivec2(0), sz - 1); }
  return mix(mix(texelFetch(t, ivec2(a.x, a.y), 0), texelFetch(t, ivec2(b.x, a.y), 0), fr.x), mix(texelFetch(t, ivec2(a.x, b.y), 0), texelFetch(t, ivec2(b.x, b.y), 0), fr.x), fr.y);
}
vec2 to40(float s, float l) {                              // m8 (s, l) on the water -> F7's 40 s px
  vec3 d = vec3(s, l, 0.0) - O40; float z = dot(d, F40); z = abs(z) < 1e-6 ? 1e-6 : z;
  return vec2(960.0 + FOC40 * dot(d, R40) / z, 540.0 - FOC40 * dot(d, U40) / z);
}
float tile40(sampler2D t, float s, float l) { vec2 p = to40(s, l); float n = float(textureSize(t, 0).x); return bilT(t, vec2(p.x * n / 1920.0 - 0.5, p.y * n / 1080.0 - 0.5), true).r; }
float erf_(float x) {                                      // Abramowitz-Stegun 7.1.26 (final30_top.erf_)
  float sg = sign(x), a = abs(x), t = 1.0 / (1.0 + 0.3275911 * a);
  return sg * (1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * exp(-a * a));
}
vec2 pix(vec2 fc) { return vec2(floor(fc.x), uRes.y - 1.0 - floor(fc.y)); }      // image pixel (column, row from the top)
vec3 rayM(vec2 fc) {                                       // CamM.rays
  vec2 p = pix(fc); float dx = (p.x + 0.5 - uRes.x * 0.5) / uFoc, dy = -(p.y + 0.5 - uRes.y * 0.5) / uFoc;
  return normalize(uF + dx * uR + dy * uU);
}
float lam(vec3 X) { return uFoc / max(dot(X - uO, uF), 1e-6); }
float softDisc(float x, float y, float R, float sg) { return 0.5 * (1.0 + erf_((R - length(vec2(x, y))) / (sg * 1.4142))); }
`;
}
// instanced screen boxes (image px x0, x1, y0, y1) with three vec4s of data
const QUAD_VS = `#version 300 es
precision highp float;
layout(location = 0) in vec4 aBox; layout(location = 1) in vec4 aA; layout(location = 2) in vec4 aB; layout(location = 3) in vec4 aC;
uniform vec2 uRes; flat out vec4 vA; flat out vec4 vB; flat out vec4 vC;
void main() {
  int c = gl_VertexID % 6; vec2 k = vec2(c == 1 || c == 2 || c == 4 ? 1.0 : 0.0, c == 2 || c == 4 || c == 5 ? 1.0 : 0.0);
  vec2 p = vec2(mix(aBox.x, aBox.y, k.x), uRes.y - mix(aBox.z, aBox.w, k.y));
  gl_Position = vec4(p / uRes * 2.0 - 1.0, 0.0, 1.0); vA = aA; vB = aB; vC = aC;
}`;

// ---------------------------------------------------------------- 1. the water seen from above (water_base, ou_layer, shadows_water) + the G-buffers
const WATER_FS = (C: string) => C + `
uniform sampler2D uN1, uN3, uSilt, uCau, uOuSec, uHeroAk, uHeroAb;
uniform vec4 uShaft[8]; uniform int uNShaft;
uniform vec3 uOuCol[8]; uniform ivec2 uOuRange[8]; uniform int uNOu;
uniform vec4 uCast[64]; uniform vec4 uCastK[64]; uniform int uNCast;
uniform vec3 uLot; uniform float uLotKpm, uLotS;
layout(location = 0) out vec4 o; layout(location = 1) out vec4 g0; layout(location = 2) out vec4 g1;
float lotA(sampler2D t, float x, float y) {                // card_sample on the lotus's shadow outline
  float u = (x * EX40.x + y * EX40.y) * uLotKpm + uLotS / 2.0 - 0.5, v = (x * EY40.x + y * EY40.y) * uLotKpm + uLotS / 2.0 - 0.5;
  float inside = (u > -1.0 && u < uLotS && v > -1.0 && v < uLotS) ? 1.0 : 0.0;
  return bilT(t, vec2(u, v), false).r * inside;
}
void main() {
  vec3 D = rayM(gl_FragCoord.xy);
  float tw = D.z < -1e-6 ? uO.z / max(-D.z, 1e-6) : 1e6;
  float s = uO.x + D.x * tw, l = uO.y + D.y * tw, dd = length(vec2(s, l));
  float n1 = tile40(uN1, s, l), n3 = tile40(uN3, s, l);
  float pool = ss(2.6 + 0.22, 2.6 - 0.22, dd) * (0.85 + 0.15 * exp(-(dd / 1.6) * (dd / 1.6)));
  float litp0 = exp(-(dd / 5.6) * (dd / 5.6));
  float glow = (0.08 + 0.92 * exp(-(dd / 3.4) * (dd / 3.4))) * (0.85 + 0.15 * tanh(1.5 * n1));
  float sin_i = length(D.xy), s2 = sin_i / NW, c2 = sqrt(1.0 - s2 * s2);
  float Tf = exp(-SIG * DEPTH / c2); vec3 Tf3 = exp(-vec3(0.40, 0.22, 0.19) * (DEPTH / c2));
  float hx = D.x / max(sin_i, 1e-9), hy = D.y / max(sin_i, 1e-9), run = DEPTH * s2 / c2;
  float Qs = s + hx * run, Ql = l + hy * run;                                    // where the refracted ray meets the floor
  float cau = bilT(uCau, vec2(Qs / CT * 512.0 - 0.5, Ql / CT * 512.0 - 0.5), true).r;
  float foot = 0.0;
  for (int j = 0; j < 8; j++) {
    if (j >= uNShaft) break;
    vec4 e = uShaft[j]; float sg = 1.6 * e.z;
    foot += exp(-((Qs - e.x) * (Qs - e.x) + (Ql - e.y) * (Ql - e.y)) / (2.0 * sg * sg)) * e.w / 0.18;
  }
  vec3 FLc = C_2A2418 * (0.020 + 0.08 * pool + 0.010 * tanh(n3) + (0.010 + 0.06 * pool + 0.05 * foot) * cau);
  // the 藕 under the spot: soft capsules on the floor (each within its box, as ou_layer), silt eating into them
  float FA = 0.0; vec3 FLo = vec3(0.0); float sg = 5.0 / (K40 * 0.8);
  for (int q = 0; q < 8; q++) {
    if (q >= uNOu) break;
    float a = 0.0;
    for (int k = 0; k < 4; k++) {
      if (k >= uOuRange[q].y) break;
      int row = uOuRange[q].x + k; float hw = texelFetch(uOuSec, ivec2(6, row), 0).r; vec4 bb = texelFetch(uOuSec, ivec2(7, row), 0);
      vec2 lo = bb.rg - hw - 4.0 * sg, hi = bb.ba + hw + 4.0 * sg;
      if (!(Qs > lo.x && Qs < hi.x && Ql > lo.y && Ql < hi.y)) continue;
      float dmin = 1e9;
      for (int j = 0; j < 5; j++) {
        vec2 p0 = texelFetch(uOuSec, ivec2(j, row), 0).rg, p1 = texelFetch(uOuSec, ivec2(j + 1, row), 0).rg, v = p1 - p0;
        float L2 = max(dot(v, v), 1e-12), tt = clamp(((Qs - p0.x) * v.x + (Ql - p0.y) * v.y) / L2, 0.0, 1.0);
        dmin = min(dmin, length(vec2(Qs - p0.x - v.x * tt, Ql - p0.y - v.y * tt)));
      }
      a = max(a, 0.5 * (1.0 + erf_((hw - dmin) / (sg * 1.4142))));
    }
    FLo = FLo * (1.0 - a) + uOuCol[q] * a; FA = max(FA, a);
  }
  FA *= ss(-0.4, 0.5, tile40(uSilt, s, l));
  vec3 hdr = HZ * (glow * (1.0 - Tf)) + (FLc * (1.0 - FA) + FLo * FA) * Tf3 * 1.1;
  hdr += WBC * (0.9 + 0.1 * tanh(n3));
  float sgf = 18.0 / (K40 * FACE_KQ40), sgf2 = 5.0 / (K40 * FACE_KQ40), r2 = (Qs - FACE.x) * (Qs - FACE.x) + (Ql - FACE.y) * (Ql - FACE.y);
  hdr += ENTP * (0.0035 * exp(-r2 / (2.0 * sgf * sgf))) + C_DFF8FF * (0.0045 * exp(-r2 / (2.0 * sgf2 * sgf2)));
  // shadows_water: 玄奘's leaf and the forest (soft discs along the key light and the beam), the lotus's own outline
  float SHK = 0.0, SHB = 0.0;
  for (int j = 0; j < 64; j++) {
    if (j >= uNCast) break;
    vec4 c = uCast[j], kk = uCastK[j];
    float q = c.z / LK3.z, x = s + LK3.x * q - c.x, y = l + LK3.y * q - c.y;
    if (abs(x) < c.w + 4.0 * kk.z && abs(y) < c.w + 4.0 * kk.z) SHK = max(SHK, kk.x * softDisc(x, y, c.w, kk.z));
    q = c.z / LB3.z; x = s + LB3.x * q - c.x; y = l + LB3.y * q - c.y;
    if (abs(x) < c.w + 4.0 * kk.w && abs(y) < c.w + 4.0 * kk.w) SHB = max(SHB, kk.y * softDisc(x, y, c.w, kk.w));
  }
  float q = uLot.z / LK3.z; SHK = max(SHK, 0.25 * lotA(uHeroAk, s + LK3.x * q - uLot.x, l + LK3.y * q - uLot.y));
  q = uLot.z / LB3.z; SHB = max(SHB, 0.55 * lotA(uHeroAb, s + LB3.x * q - uLot.x, l + LB3.y * q - uLot.y));
  o = vec4(hdr, 1.0); g0 = vec4(s, l, pool, n1); g1 = vec4(glow, litp0, SHK, SHB);
}`;

// ---------------------------------------------------------------- 2. the stems under the water (stems_under): per stem its 26 refracted points (x, y, trs)
const STEM_FS = (C: string) => C + `
uniform sampler2D uStemPts, uG1;
flat in vec4 vA; flat in vec4 vB; flat in vec4 vC; out vec4 o;
void main() {
  vec2 P = pix(gl_FragCoord.xy) + 0.5; int row = int(vA.x); float k = uRes.x / 1920.0;
  float dmin = 1e9, trp = 0.0;
  for (int j = 0; j < 25; j++) {
    vec4 a = texelFetch(uStemPts, ivec2(j, row), 0), b = texelFetch(uStemPts, ivec2(j + 1, row), 0);
    vec2 v = b.xy - a.xy; float L = max(length(v), 1e-3); vec2 u = v / L;
    float t = clamp(dot(P - a.xy, u) / L, 0.0, 1.0); float d = length(P - a.xy - u * t * L);
    if (d < dmin) { dmin = d; trp = a.z + (b.z - a.z) * t; }
  }
  float wpx = (2.2 + 1.6 * trp) * k;
  float al = clamp((wpx - dmin) / (1.2 * k) + 0.5, 0.0, 1.0) * (0.35 + 0.4 * trp);
  float glow = texelFetch(uG1, ivec2(gl_FragCoord.xy), 0).r, rq = (dmin - wpx * 0.65) / (0.87 * k);
  vec3 rimc = HZ * 2.6 * (0.3 + 0.7 * glow) * (exp(-rq * rq) * trp);
  o = vec4((C_16302A * (0.7 * trp) + rimc) * al, 0.7 * trp * al);   // over: sub (1 - 0.7 trp al) + (STC 0.7 trp + rimc) al
}`;

// ---------------------------------------------------------------- 3. Gaussian splats (core.add_gauss) and star spikes (core.add_star_sprite)
const SPLAT_FS = `#version 300 es
precision highp float;
uniform vec2 uRes; flat in vec4 vA; flat in vec4 vB; flat in vec4 vC; out vec4 o;
void main() {
  float x = floor(gl_FragCoord.x), y = uRes.y - 1.0 - floor(gl_FragCoord.y);
  float dx = x + 0.5 - vA.x, dy = y + 0.5 - vA.y;
  if (vC.x < 0.5) { o = vec4(vB.rgb * (exp(-(dx * dx + dy * dy) / (2.0 * vA.z * vA.z)) * vA.w), 0.0); return; }
  float acc = 0.0;                                           // 4 spikes from angle vC.y, length vC.z, amplitude vA.w
  for (int i = 0; i < 4; i++) {
    float a = vC.y + float(i) * (2.0 * 3.141592653589793 / 4.0), ux = cos(a), uy = sin(a);
    float along = dx * ux + dy * uy, perp = -dx * uy + dy * ux;
    if (along > 0.0) acc += exp(-along / (vC.z * 0.33)) * exp(-perp * perp / (2.0 * 0.9 * 0.9)) * vA.w;
  }
  o = vec4(vB.rgb * acc, 0.0);
}`;

// ---------------------------------------------------------------- 4. the ripples, the sweep, the glints (surface_fx) and the pool's light: one pass, blended (1, src a)
const SURF_FS = (C: string) => C + `
uniform sampler2D uG0, uG1, uGlb, uGlk; uniform float uDt, uRs; uniform vec2 uLkh;
out vec4 o;
void main() {
  ivec2 px = ivec2(gl_FragCoord.xy); vec4 g0 = texelFetch(uG0, px, 0), g1 = texelFetch(uG1, px, 0);
  float s = g0.x, l = g0.y, pool = g0.z, n1 = g0.w, litp0 = g1.y, SHB = g1.w, dd = length(vec2(s, l));
  float side = 0.45 + 0.55 * clamp(-(s * uLkh.x + l * uLkh.y) / max(dd, 1e-6), 0.0, 1.0);
  // the ripple train: ((dst + A1) M1 + A2) M2 ... = dst prod M + sum_k A_k prod_{j >= k} M_j
  float vk[4] = float[4](0.575, 0.775, 1.0, 1.25), ak[4] = float[4](0.7, 0.5, 0.32, 0.18);
  vec3 add = vec3(0.0); float M = 1.0;
  for (int k = 0; k < 4; k++) {
    if (uDt <= 0.0) break;
    float rr = vk[k] * uDt, a = ak[k] * ss(0.0, 0.4, uDt) * exp(-max(0.0, uDt - 4.0) / 1.5);
    float e1 = (dd - rr) / (2.6 / K40), e2 = (dd - rr - 5.0 / K40) / (3.4 / K40);
    float m = 1.0 - 0.18 * exp(-e2 * e2) * a;
    add = (add + MOONC * (exp(-e1 * e1) * a * 0.020 * side)) * m; M *= m;
  }
  if (uRs > 0.0) {
    float eb = (dd - uRs) / (16.7 / K40), ec = (dd - uRs) / (5.5 / K40);
    add += C_A8F0FF * (exp(-ec * ec) * 0.012 + exp(-eb * eb) * 0.004);
  }
  vec2 p40 = to40(s, l); float u = p40.x * 1024.0 / 1920.0 - 0.5, v = p40.y * 1024.0 / 1080.0 - 0.5;
  float glb = bilT(uGlb, vec2(u * 2.0 + 0.5, v * 2.0 + 0.5), true).r * pool * (0.6 + 0.4 * ss(-0.5, 1.0, n1));
  float glk = bilT(uGlk, vec2(u * 2.0 + 0.5, v * 2.0 + 0.5), true).r * (0.10 + 0.55 * ss(1080.0 * 1.05, -0.1 * 1080.0, p40.y)) * (0.3 + 0.7 * litp0);
  add += BEAMC * (glb * 1.4) + MOONC * (glk * 0.45);
  add += C_9FE3F0 * (0.011 * pool * (0.8 + 0.2 * tanh(n1)) * (1.0 - SHB));     // (frame_f7 adds this after the threads: both additive)
  o = vec4(add, M);
}`;

// ---------------------------------------------------------------- 5. threads on the water (thread()): integer pixel coordinates, as final30_top
const THREAD_FS = `#version 300 es
precision highp float;
uniform vec2 uRes; flat in vec4 vA; flat in vec4 vB; flat in vec4 vC; out vec4 o;
void main() {
  float k = uRes.x / 1920.0; vec2 P = vec2(floor(gl_FragCoord.x), uRes.y - 1.0 - floor(gl_FragCoord.y));
  vec2 A = vA.xy, B = vA.zw; float L = length(B - A); vec2 u = (B - A) / L;
  float t = clamp(dot(P - A, u) / L, 0.0, 1.0); float d = length(P - A - u * t * L);
  float w = vC.x, e1 = d / ((0.9 * w + 0.2) * k), e2 = d / (6.0 * w * k);
  float g = exp(-e1 * e1) + 0.12 * exp(-e2 * e2);
  o = vec4(vB.rgb * (g * vB.w * (vC.y + (vC.z - vC.y) * t * vC.w)), 0.0);
}`;

// ---------------------------------------------------------------- 6. the leaves: F7's sprite (sprite_eval), colour (leaf_colour), dew (dew_apply), emission
const LEAF_GLSL = `
uniform sampler2D uSpr, uDew, uAtlas, uG0, uG1;
float sp(int row, int j) { return texelFetch(uSpr, ivec2(j, row), 0).r; }
struct Sp { float alpha, rn, th, veins, navel, tex; vec3 N; };
Sp spriteEval(int row, float dx, float dy, float sig) {
  Sp o; float R = sp(row, 0), S = sp(row, 1), ta = sp(row, 3), tilt = sp(row, 4);
  float ca = cos(ta), sa = sin(ta), u = dx * ca + dy * sa, v = (-dx * sa + dy * ca) / (1.0 - tilt);
  float r = length(vec2(u, v)), th = atan2p(dy, dx), wv = 0.018;
  float edge = R * (1.0 + wv * sin(5.0 * th + sp(row, 5)) + 0.6 * wv * sin(9.0 * th + sp(row, 6)) + 0.4 * wv * sin(17.0 * th + sp(row, 7)) + 0.25 * wv * sin(31.0 * th + sp(row, 8)));
  float s_ = max(sig, 1e-3);
  o.alpha = clamp((edge - r) / (3.2 / s_) + 0.5, 0.0, 1.0); o.rn = clamp(r / edge, 0.0, 1.2); o.th = th;
  float nv = sp(row, 9), vph = sp(row, 10), thv = th - sp(row, 11) * o.rn * o.rn;
  float k_ = (thv - vph) * nv / (2.0 * PI), dperp = abs(k_ - round(k_)) * (2.0 * PI / nv) * r;
  float vw = (0.55 * SC + 0.3) * (1.25 - 0.7 * o.rn);
  float v1 = ss((vw + 1.0) / s_, (vw - 0.8) / s_, dperp) * ss(0.05, 0.09, o.rn);
  float k2 = (thv - vph) * nv / PI + 0.5, d2 = abs(k2 - round(k2)) * (PI / nv) * r;
  float v2 = ss((vw * 0.7 + 0.9) / s_, (vw * 0.7 - 0.8) / s_, d2) * ss(0.58, 0.72, o.rn) * 0.7;
  o.veins = max(v1, v2) * ss(1.0, 0.93, o.rn); o.navel = ss(0.075, 0.04, o.rn);
  float dh = 2.0 * sp(row, 12) * o.rn + 8.0 * sp(row, 13) * pow(o.rn, 7.0);
  float nx = -dh * 0.9 * cos(th), ny = -dh * 0.9 * sin(th), nn = sqrt(nx * nx + ny * ny + 1.0); o.N = vec3(nx / nn, ny / nn, 1.0 / nn);
  int tile = int(sp(row, 26)); ivec2 T = ivec2((tile % 16) * 128, (tile / 16) * 128);
  vec2 tc = vec2((dx + S / 2.0) * 128.0 / S - 0.5, (dy + S / 2.0) * 128.0 / S - 0.5);
  vec2 f0 = floor(tc), fr = tc - f0; ivec2 a = clamp(ivec2(f0), ivec2(0), ivec2(127)), b = clamp(ivec2(f0) + 1, ivec2(0), ivec2(127));
  o.tex = mix(mix(texelFetch(uAtlas, T + ivec2(a.x, a.y), 0).r, texelFetch(uAtlas, T + ivec2(b.x, a.y), 0).r, fr.x),
              mix(texelFetch(uAtlas, T + ivec2(a.x, b.y), 0).r, texelFetch(uAtlas, T + ivec2(b.x, b.y), 0).r, fr.x), fr.y);
  return o;
}
vec3 leafColour(int row, Sp p, float spot, float shk, float shb, float litp) {
  float rn = p.rn, th = p.th; vec3 base = vec3(sp(row, 14), sp(row, 15), sp(row, 16));
  float wb = 0.35 * pow(clamp(1.0 - rn, 0.0, 1.0), 1.5); vec3 alb = base * (1.0 - wb) + C_466E77 * wb;
  alb *= 0.88 + 0.12 * tanh(p.tex);
  alb = alb * (1.0 - 0.45 * p.veins) + C_5F917C * (0.45 * p.veins);
  alb = alb * (1.0 - p.navel) + C_9DB596 * p.navel;
  alb *= 1.0 - 0.3 * ss(0.93, 1.0, rn);
  float lk = clamp(dot(p.N, LK), 0.0, 1.0), lb = clamp(dot(p.N, LB), 0.0, 1.0), hk = clamp(dot(p.N, HK), 0.0, 1.0), hb = clamp(dot(p.N, HB), 0.0, 1.0);
  float kk = (1.0 - shk) * litp, kb = 1.0 - shb;
  vec3 col = alb * (MOONC * (A_AMB * litp + A_KEY * lk * kk) + BEAMC * (A_BEAM * spot * lb * kb));
  col += MOONC * ((pow(hk, 30.0) * 0.30 + pow(hk, 5.0) * 0.035) * (0.55 + 0.45 * (1.0 - rn)) * 0.05 * kk);
  float rim = ss(0.90, 0.985, rn) * clamp(-(cos(th) * LK.x + sin(th) * LK.y), 0.0, 1.0);
  col += MOONC * (rim * 0.035 * kk);
  float rlit = ss(0.88, 0.99, rn) * pow(clamp((cos(th) * LK.x + sin(th) * LK.y) / length(LK.xy), 0.0, 1.0), 1.5);
  col += MOONC * (rlit * 0.07 * kk);
  col += MOONC * (p.veins * (0.02 + 0.07 * lk) * kk);
  col += MOONC * ((pow(hb, 260.0) * 0.16) * spot * kb);
  return col;
}
vec3 dewApply(vec3 col, int d0, int dn, float dx, float dy, float lit) {
  for (int q = 0; q < 32; q++) {
    if (q >= dn) break;
    float bx = texelFetch(uDew, ivec2(0, d0 + q), 0).r, by = texelFetch(uDew, ivec2(1, d0 + q), 0).r, br = texelFetch(uDew, ivec2(2, d0 + q), 0).r;
    float ex = dx - bx, ey = dy - by;
    if (!(abs(ex) < 2.0 * br + 5.0 && abs(ey) < 2.0 * br + 5.0)) continue;
    float d = length(vec2(ex, ey)), disk = clamp((br - d) / 0.8 + 0.5, 0.0, 1.0);
    float dsh = length(vec2(ex - 0.45 * br, ey - 0.55 * br)), shadow = clamp((br - dsh) / 0.8 + 0.5, 0.0, 1.0) * (1.0 - disk);
    float rim = ss(0.45 * br, br, d) * disk;
    col = col * (1.0 - 0.35 * shadow - 0.45 * rim); col = col + col * (0.6 * disk * (1.0 - rim));
    float hs = max(0.35, 0.2 * br);
    float g = exp(-((ex + 0.36 * br) * (ex + 0.36 * br) + (ey + 0.42 * br) * (ey + 0.42 * br)) / (2.0 * hs * hs)); col += MOONC * (g * 0.9 * lit);
    float g2 = exp(-((ex - 0.3 * br) * (ex - 0.3 * br) + (ey - 0.36 * br) * (ey - 0.36 * br)) / (2.0 * (0.35 * br) * (0.35 * br))) * disk; col += C_9FE8C8 * (g2 * 0.05 * lit);
  }
  return col;
}
// the REL children's state (go, fill, I, pruned), colour, front; the sweep; 玄奘's light
uniform vec4 uRel[8]; uniform vec3 uRelCol[8]; uniform float uFront[8]; uniform float uRs, uXzG;
float sweepAt(float dd) {
  if (uRs <= 0.0) return 0.0;
  float eb = (dd - uRs) / (16.7 / K40); return exp(-eb * eb) + (dd < uRs ? exp(-(uRs - dd) / (90.0 / K40)) : 0.0) * 0.22;
}
vec3 emitXZ(Sp p) {                                        // 玄奘: pulses from its navel
  float vm = p.veins * p.alpha, rr2 = clamp(p.rn, 0.0, 1.0), pulse = pow(0.5 + 0.5 * cos(2.0 * PI * (rr2 * 2.6 - 0.15 - 1.2 * (uT - 40.0))), 6.0);
  return ENTP * ((vm * (0.55 + 0.45 * (1.0 - rr2)) * (1.0 + 1.3 * pulse) * 1.25 + p.navel * p.alpha * 2.5 + p.alpha * (1.0 - rr2) * (1.0 - rr2) * 0.05) * uXzG);
}
vec3 emission(int row, int slot, Sp p, float dx, float dy, float swp) {      // (slot from an attribute: never a constant index)
  float vm = p.veins * p.alpha, kind = sp(row, 18), R = sp(row, 0); vec3 em = vec3(0.0);
  if (kind > 4.5) {
    em += emitXZ(p);
  } else if (kind > 0.5 && kind < 1.5 && slot >= 0 && uRel[slot].y > 0.0) {   // a lit neighbour fills from where its thread arrives
    vec4 st = uRel[slot]; vec3 ec = uRelCol[slot]; float k = sp(row, 2);
    vec2 c = vec2(sp(row, 19), sp(row, 20)), cp = vec2(sp(row, 23), sp(row, 24)) - c;
    float de = length(vec2(dx - dot(cp, EX40) * k, dy - dot(cp, EY40) * k)), F = uFront[slot] * st.y * 2.0 * R;
    float reach = ss(F, F - 45.0 * SC, de);
    float pulse = pow(0.5 + 0.5 * cos(2.0 * PI * (de / (0.55 * R) - 0.35 - 1.2 * (uT - 40.0))), 6.0);
    float flow = reach * (0.45 + 0.55 * exp(-de / (1.3 * R))) * (1.0 + 1.2 * pulse * (1.0 - st.w));
    em += ec * (vm * flow * st.z * 1.3);
    float nav_on = ss(F - 10.0 * SC, F - 60.0 * SC, R);
    em += ec * (p.navel * p.alpha * 2.2 * st.z * nav_on + p.alpha * reach * 0.03 * st.z);
    em += GREYV * (((vm * 0.06 + p.navel * p.alpha * 0.3) * p.alpha + ss(0.90, 0.99, p.rn) * p.alpha * 0.10) * st.w);
    em += ec * (ss(0.90, 0.99, p.rn) * p.alpha * 0.10 * st.z * min(1.0, st.y * 3.0));
  } else if (kind > 0.5 && kind < 2.5) {                     // an entity (or a REL child not reached yet)
    em += C_7FD8E8 * (p.navel * p.alpha * 0.35);
  } else {
    em += C_A8F0FF * ((vm * 0.06 + p.alpha * 0.004 + p.navel * p.alpha * 0.20) * swp);
  }
  return em;
}
`;
// floating pads and young pads on the water: uMode 0 colour (contact shadow + composite in one blend), 1 emission, 2 cover
const FLOAT_FS = (C: string) => C + LEAF_GLSL + `
uniform int uMode;
flat in vec4 vA; flat in vec4 vB; flat in vec4 vC; out vec4 o;
void main() {
  int row = int(vA.x), slot = int(vA.y), d0 = int(vA.z), dn = int(vA.w); bool young = sp(row, 18) > 2.5;
  ivec2 px = ivec2(gl_FragCoord.xy); vec4 g0 = texelFetch(uG0, px, 0), g1 = texelFetch(uG1, px, 0);
  float s = g0.x, l = g0.y, k = sp(row, 2), Rm = sp(row, 0) / k; vec2 c = vec2(sp(row, 19), sp(row, 20));
  float ox = s - c.x, oy = l - c.y, dx = (ox * EX40.x + oy * EX40.y) * k, dy = (ox * EY40.x + oy * EY40.y) * k;
  float sig = lam(vec3(s, l, 0.0)) / K40;
  Sp p = spriteEval(row, dx, dy, sig);
  if (young) p.veins *= 0.35;
  if (uMode == 2) { o = vec4(p.alpha); return; }
  if (uMode == 1) { o = vec4(emission(row, slot, p, dx, dy, sweepAt(length(vec2(s, l)))), p.alpha); return; }
  float litp = 0.62 + 0.38 * g1.y;
  vec3 col = leafColour(row, p, g0.z, g1.z, g1.w, litp);
  float keep;
  if (young) {
    col = col * sp(row, 22) * vec3(0.95, 1.05, 0.92);
    keep = (1.0 - 0.35 * softDisc(ox, oy, Rm, (2.0 * SC + 0.5) / KSS0)) * (1.0 - p.alpha);
  } else {
    vec2 lkd = LK.xy / length(LK.xy), off = -(lkd.x * EX40 + lkd.y * EY40) * 6.0 / K40;
    keep = (1.0 - 0.30 * softDisc(ox - off.x, oy - off.y, Rm, (4.0 * SC + 0.5) / KSS0)) * (1.0 - p.alpha);
    col = dewApply(col, d0, dn, dx, dy, sp(row, 17));
  }
  o = vec4(col * p.alpha, 1.0 - keep);
}`;
// raised leaves (the forest, 玄奘's): the ray onto the leaf's plane; uMode 0 colour (+ 玄奘's light), 2 cover
const RAISED_FS = (C: string) => C + LEAF_GLSL + `
uniform int uMode; uniform vec3 uXc, uXn;
flat in vec4 vA; flat in vec4 vB; flat in vec4 vC; out vec4 o;
void main() {
  int row = int(vA.x), d0 = int(vA.z), dn = int(vA.w); bool isx = sp(row, 18) > 4.5;
  vec3 c3 = isx ? uXc : vec3(sp(row, 19), sp(row, 20), sp(row, 21)), n3 = isx ? uXn : vec3(sp(row, 22), sp(row, 23), sp(row, 24));
  float Rm = isx ? sp(row, 22) : sp(row, 25);
  vec3 D = rayM(gl_FragCoord.xy); float den = dot(D, n3), t_ = dot(c3 - uO, n3) / (abs(den) < 1e-9 ? 1e-9 : den);
  vec3 X = uO + D * t_; float ok = t_ > 0.0 ? 1.0 : 0.0;
  vec3 ex = vec3(EX40, 0.0), ey = vec3(EY40, 0.0);
  vec3 e1 = normalize(ex - n3 * dot(n3, ex)), e2 = normalize(ey - n3 * dot(n3, ey));
  float scl = sp(row, 0) / Rm, dx = dot(X - c3, e1) * scl, dy = dot(X - c3, e2) * scl;
  Sp p = spriteEval(row, dx, dy, lam(X) / (scl / SC)); p.alpha *= ok;
  if (uMode == 2) { o = vec4(p.alpha); return; }
  ivec2 px = ivec2(gl_FragCoord.xy); vec4 g0 = texelFetch(uG0, px, 0), g1 = texelFetch(uG1, px, 0);
  // 玄奘's: spot x 1.15, full light, dew lit 1, its top rim, its veins' light; the forest's: as the pads
  vec3 col = leafColour(row, p, isx ? g0.z * 1.15 : g0.z, 0.0, 0.0, isx ? 1.0 : 0.62 + 0.38 * g1.y);
  col = dewApply(col, d0, dn, dx, dy, isx ? 1.0 : sp(row, 17));
  vec3 em = vec3(0.0);
  if (isx) {
    float rtop = ss(0.92, 1.0, p.rn) * pow(clamp((cos(p.th) * LK.x + sin(p.th) * LK.y) / length(LK.xy), 0.0, 1.0), 2.0);
    col += MOONC * (rtop * 0.16);
    em = emitXZ(p) * p.alpha;
  }
  o = vec4(col * p.alpha + em, p.alpha);                     // over: hdr (1 - a) + col a (+ em a)
}`;
// fallen petals: soft ellipses (over)
const PETAL_FS = (C: string) => C + `
uniform sampler2D uG0;
flat in vec4 vA; flat in vec4 vB; flat in vec4 vC; out vec4 o;
void main() {
  vec4 g0 = texelFetch(uG0, ivec2(gl_FragCoord.xy), 0); float k = uRes.x / 1920.0;
  float ox = g0.x - vA.x, oy = g0.y - vA.y, ang = vA.z, Lm = vA.w;
  float px_ = ox * EX40.x + oy * EX40.y, py_ = ox * EY40.x + oy * EY40.y;
  float u = px_ * cos(ang) + py_ * sin(ang), v = -px_ * sin(ang) + py_ * cos(ang);
  float e = length(vec2(u / Lm, v / (0.42 * Lm)));
  float m = clamp((1.0 - e) * Lm * lam(vec3(g0.x, g0.y, 0.0)) / (0.6 * k + 0.3) * 0.5 + 0.5, 0.0, 1.0);
  o = vec4(C_E7B5C2 * (m * 0.75 * (0.035 + 0.09 * vB.x)), 0.75 * m);
}`;
// horizontal flower cards (lotus_bloom2 textures, two steps blended): uKind 0 the hero, 1 the other flowers, 2 莫贺延碛's (+ its shadow), 3 cover
const CARD_FS = (C: string) => C + `
uniform sampler2D uCa0, uE00, uE10, uCa1, uE01, uE11, uSh0, uSh1, uG0;
uniform vec3 uC3; uniform float uKpm, uS, uW, uPod, uLp; uniform int uKind;
out vec4 o;
vec2 cardUV(float x, float y) { return vec2((x * EX40.x + y * EX40.y) * uKpm + uS / 2.0 - 0.5, (x * EY40.x + y * EY40.y) * uKpm + uS / 2.0 - 0.5); }
float inside(vec2 uv) { return (uv.x > -1.0 && uv.x < uS && uv.y > -1.0 && uv.y < uS) ? 1.0 : 0.0; }
void main() {
  vec3 D = rayM(gl_FragCoord.xy); float t_ = (uC3.z - uO.z) / (abs(D.z) < 1e-9 ? 1e-9 : D.z), ok = t_ > 0.0 ? 1.0 : 0.0;
  vec3 X = uO + D * t_; vec2 uv = cardUV(X.x - uC3.x, X.y - uC3.y); float inn = inside(uv) * ok;
  vec4 ca = mix(bilT(uCa0, uv, false), bilT(uCa1, uv, false), uW) * inn;
  if (uKind == 3) { o = vec4(ca.a); return; }
  vec3 e0 = mix(bilT(uE00, uv, false).rgb, bilT(uE01, uv, false).rgb, uW), e1 = mix(bilT(uE10, uv, false).rgb, bilT(uE11, uv, false).rgb, uW);
  vec3 e = (e0 + (e1 - e0) * uPod) * inn;
  if (uKind == 0) { o = vec4(ca.rgb * 0.66 + e * 1.2, ca.a); return; }
  if (uKind == 1) { o = vec4(ca.rgb * (0.18 + 0.30 * uLp) + e * (0.15 + 0.35 * uLp), ca.a); return; }
  vec4 g0 = texelFetch(uG0, ivec2(gl_FragCoord.xy), 0); vec2 off = EY40 * 14.0 / K40;     // its short shadow, 14 px down the 40 s frame
  vec2 us = cardUV(g0.x - uC3.x - off.x, g0.y - uC3.y - off.y);
  float shd = mix(bilT(uSh0, us, false).r, bilT(uSh1, us, false).r, uW) * inside(us);
  o = vec4(ca.rgb * 0.5 + e * 0.9, 1.0 - (1.0 - 0.5 * shd) * (1.0 - ca.a));
}`;
const RING_FS = (C: string) => C + `
uniform sampler2D uCov, uCovB; out vec4 o;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy); float c = texelFetch(uCov, p, 0).r, b = texelFetch(uCovB, p, 0).r;
  o = vec4((WBC * 0.45 + MOONC * 0.0015) * (clamp((b - c) * 1.6, 0.0, 1.0) * (1.0 - c)), 0.0);
}`;
const MIST_FS = (C: string) => C + `
uniform sampler2D uG0, uMist; out vec4 o;
void main() {
  vec4 g0 = texelFetch(uG0, ivec2(gl_FragCoord.xy), 0); vec2 P = pix(gl_FragCoord.xy); float k = uRes.x / 1920.0;
  float ddp = length(vec2(P.x + 0.5 - uRes.x / 2.0, P.y + 0.5 - uRes.y / 2.0));
  float m = ss(0.0, 1.4, tile40(uMist, g0.x, g0.y)) * ss(380.0 * k, 900.0 * k, ddp);
  o = vec4(0.0, 0.0, 0.0, 1.0 - 0.40 * m);
}`;
const BOKEH_FS = `#version 300 es
precision highp float;
uniform vec2 uRes; flat in vec4 vA; flat in vec4 vB; flat in vec4 vC; out vec4 o;
void main() {
  float x = floor(gl_FragCoord.x), y = uRes.y - 1.0 - floor(gl_FragCoord.y), r = vA.z;
  float d = length(vec2(x - vA.x, y - vA.y)), disc = clamp((r - d) / 2.0 + 0.5, 0.0, 1.0), e = (d - r * 0.93) / (0.06 * r), rim = 0.45;
  o = vec4(vB.rgb * ((disc * (1.0 - rim) + exp(-e * e) * rim + disc * 0.25 * (d / r) * (d / r)) * vA.w), 0.0);
}`;
const HALO_FS = `#version 300 es
precision highp float;
uniform sampler2D uCov, uCovB; uniform vec3 uCol; out vec4 o;
void main() { ivec2 p = ivec2(gl_FragCoord.xy); float h = clamp(texelFetch(uCovB, p, 0).r - texelFetch(uCov, p, 0).a * 0.9, 0.0, 1.0); o = vec4(uCol * (h * 0.06), 0.0); }`;
const ALPHA_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; out vec4 o;
void main() { o = vec4(texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).a, 0.0, 0.0, 1.0); }`;
const COPY_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform int uAlpha0; out vec4 o;
void main() { vec4 c = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0); o = uAlpha0 == 1 ? vec4(c.rgb, 0.0) : c; }`;
const ADD_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform float uK; out vec4 o;
void main() { vec4 c = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0); o = (any(isnan(c)) || any(isinf(c)) ? vec4(0.0) : c) * uK; }`;
const MEAN_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; out vec4 o;
void main() { vec3 c = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).rgb; o = vec4((c.r + c.g + c.b) / 3.0 / 20.0, 0.0, 0.0, 1.0); }`;
const BLUR_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform ivec2 uDir; uniform int uR; uniform float uSig; out vec4 o;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy), n = textureSize(uSrc, 0); vec4 s = vec4(0.0); float ws = 0.0;
  for (int k = -uR; k <= uR; k++) {
    float w = exp(-float(k * k) / (2.0 * uSig * uSig)); ws += w; ivec2 q = p + uDir * k;
    if (q.x < 0) q.x = -q.x; if (q.y < 0) q.y = -q.y; if (q.x >= n.x) q.x = 2 * n.x - 2 - q.x; if (q.y >= n.y) q.y = 2 * n.y - 2 - q.y;
    s += w * texelFetch(uSrc, clamp(q, ivec2(0), n - 1), 0);
  }
  o = s / ws;
}`;
// image-target dump: channel ch as float32's top 24 bits (pondenv's DUMP_FS, mode 2)
const DUMP_FS = `#version 300 es
precision highp float; precision highp int;
uniform sampler2D uSrc; uniform int uCh; out vec4 o;
void main() {
  float v = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0)[uCh]; uint u = floatBitsToUint(v);
  o = vec4(float((u >> 24) & 255u), float((u >> 16) & 255u), float((u >> 8) & 255u), 255.0) / 255.0;
}`;
// the words (labels_layer): sprites (straight 8-bit RGBA, premultiplied per texel, exact bilinear on a zero border), lines and dots; over, alpha too
const LSPR_FS = `#version 300 es
precision highp float;
uniform sampler2D uTex; uniform vec2 uRes; uniform vec4 uP; uniform float uA;          // centre x, y (px), scale; opacity
out vec4 o;
vec4 tx(ivec2 q, ivec2 sz) { if (q.x < 0 || q.y < 0 || q.x >= sz.x || q.y >= sz.y) return vec4(0.0); vec4 c = texelFetch(uTex, q, 0); return vec4(c.rgb * c.a, c.a); }
void main() {
  ivec2 sz = textureSize(uTex, 0); float x = floor(gl_FragCoord.x), y = uRes.y - 1.0 - floor(gl_FragCoord.y);
  float u = (x + 0.5 - uP.x) / uP.z + float(sz.x) / 2.0 - 0.5, v = (y + 0.5 - uP.y) / uP.z + float(sz.y) / 2.0 - 0.5;
  vec2 f0 = floor(vec2(u, v)), fr = vec2(u, v) - f0; ivec2 a = ivec2(f0);
  vec4 c = mix(mix(tx(a, sz), tx(a + ivec2(1, 0), sz), fr.x), mix(tx(a + ivec2(0, 1), sz), tx(a + ivec2(1, 1), sz), fr.x), fr.y);
  float inside = (u > -1.0 && u < float(sz.x) && v > -1.0 && v < float(sz.y)) ? 1.0 : 0.0;
  o = c * inside * uA;
}`;
const LLINE_FS = `#version 300 es
precision highp float;
uniform vec2 uRes; uniform vec4 uL; uniform vec3 uCol; uniform float uA, uW, uDot; out vec4 o;
void main() {
  vec2 P = vec2(floor(gl_FragCoord.x), uRes.y - 1.0 - floor(gl_FragCoord.y)) + 0.5; float al;
  if (uDot > 0.0) al = clamp(uDot + 0.5 - length(P - uL.xy), 0.0, 1.0) * uA;
  else { vec2 v = uL.zw - uL.xy; float L2 = max(dot(v, v), 1e-9), t = clamp(dot(P - uL.xy, v) / L2, 0.0, 1.0); al = clamp(uW / 2.0 + 0.5 - length(P - uL.xy - v * t), 0.0, 1.0) * uA; }
  o = vec4(uCol * al, al);
}`;
// the picture: the words' glow (screen 0.45), the words over; crossfaded with the air stretch
const LCOMB_FS = `#version 300 es
precision highp float;
uniform sampler2D uDisp, uL, uLB, uAir; uniform float uF; out vec4 o;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy); vec3 top = vec3(0.0), air = vec3(0.0);
  if (uF > 0.0) {
    vec3 d = texelFetch(uDisp, p, 0).rgb; vec4 L = texelFetch(uL, p, 0); vec3 g = texelFetch(uLB, p, 0).rgb;
    vec3 pic = 1.0 - (1.0 - d) * (1.0 - clamp(g * 0.45, 0.0, 1.0)); top = pic * (1.0 - L.a) + L.rgb;
  }
  if (uF < 1.0) air = texelFetch(uAir, p, 0).rgb;
  o = vec4(top * uF + air * (1.0 - uF), 1.0);
}`;

// ---------------------------------------------------------------- the camera (CamM) on the CPU
interface CamM8 {O: V3; f: V3; r: V3; u: V3; F: number; W: number; H: number}
function proj(c: CamM8, q: number[]): [number, number, number] {
  const d = [q[0] - c.O[0], q[1] - c.O[1], q[2] - c.O[2]], z = dot3(d, c.f), zz = Math.abs(z) < 1e-6 ? 1e-6 : z;
  return [c.W / 2 + (c.F * dot3(d, c.r)) / zz, c.H / 2 - (c.F * dot3(d, c.u)) / zz, z];
}
const kpxAt = (c: CamM8, q: number[]) => c.F / Math.max(dot3([q[0] - c.O[0], q[1] - c.O[1], q[2] - c.O[2]], c.f), 1e-6);
/** final30_top.box_of: the screen box of a horizontal disc (centre cs, cl, radius Rm, height h) */
function boxOf(c: CamM8, cs: number, cl: number, Rm: number, h = 0.0): [number, number, number, number] | null {
  let x0 = 1e30, x1 = -1e30, y0 = 1e30, y1 = -1e30;
  for (const a of [-1, 1]) for (const b of [-1, 1]) {
    const [x, y, z] = proj(c, [cs + a * Rm, cl + b * Rm, h]);
    if (z < 0.05) return null;
    x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
  }
  const a = Math.trunc(Math.max(0, x0 - 2)), b = Math.trunc(Math.min(c.W, x1 + 3)), e = Math.trunc(Math.max(0, y0 - 2)), f = Math.trunc(Math.min(c.H, y1 + 3));
  return a >= b || e >= f ? null : [a, b, e, f];
}
/** final30_top.seen: an m8 point under the water -> (screen x, y, metres of water on the view ray, radial shrink) */
function seen(c: CamM8, p: number[]): [number, number, number, number] {
  const HC = c.O[2], dvx = p[0] - c.O[0], dvy = p[1] - c.O[1], rq = Math.hypot(dvx, dvy), d = Math.max(-p[2], 0), NW = 1.333;
  let rx = (rq * HC) / (HC + d / NW);
  for (let i = 0; i < 6; i++) {
    const s2 = rx / Math.hypot(rx, HC) / NW, c2 = Math.sqrt(1 - s2 * s2);
    rx = rx - (rx + (d * s2) / c2 - rq) / (1 + (d * HC * HC) / (Math.pow(rx * rx + HC * HC, 1.5) * NW * c2 * c2 * c2));
  }
  const s2 = rx / Math.hypot(rx, HC) / NW, kq = rq > 1e-9 ? rx / Math.max(rq, 1e-9) : 1.0;
  const [x, y] = proj(c, [c.O[0] + dvx * kq, c.O[1] + dvy * kq, 0]);
  return [x, y, d / Math.sqrt(1 - s2 * s2), kq];
}
type Inst = number[];                                         // box (4), A (4), B (4), C (4)
type Blend = 'over' | 'overA' | 'add' | 'mulA' | 'max' | 'none';
export const TOP_STAGES = ['water', 'stems', 'under', 'pool', 'young', 'little', 'floats', 'emis', 'stars', 'raised', 'lotus', 'ring', 'b707', 'bird', 'all'];

/** r32 rider: smootherstep, and a per-field blend of two bird envs (w = weight of b; a field only one has falls back to 0 / the other's) */
const s5top = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * t * (10 - 15 * t + 6 * t * t); };
function lerpEnv(a: Record<string, unknown>, b: Record<string, unknown>, w: number): Record<string, number | number[]> {
  const out: Record<string, number | number[]> = {};
  for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) {
    const x = a[k], y = b[k];
    if (Array.isArray(x) && Array.isArray(y)) out[k] = (x as number[]).map((v, i) => v * (1 - w) + (y as number[])[i] * w);
    else if (typeof x === 'number' || typeof y === 'number') out[k] = (typeof x === 'number' ? x : 0) * (1 - w) + (typeof y === 'number' ? y : 0) * w;
    else if (x != null) out[k] = x as number;
  }
  return out;
}

export class TopFrame {
  gl: GL; D: TopData; LD: LabelData; tx: Record<string, WebGLTexture>; ltx: Record<string, WebGLTexture>; rows: Float32Array; spr: Float32Array; W: number; H: number;
  air: PondFrame; post: Post; P: Record<string, Prog> = {}; vao: WebGLVertexArrayObject; ivao: WebGLVertexArrayObject; ibuf: WebGLBuffer;
  hdr: FTarget; g0: FTarget; g1: FTarget; wfb: WebGLFramebuffer; cov: FTarget; emis: FTarget; disp: Target; lay: Target; layB: Target; airD: Target;
  stemPts: WebGLTexture; ouSec: WebGLTexture; motesLt: number[]; relKeys: number[]; dbg = ''; debug = false;
  private constructor(gl: GL, W: number, H: number, D: TopData, LD: LabelData, tx: Record<string, WebGLTexture>, ltx: Record<string, WebGLTexture>, cpu: Record<string, Float32Array>, air: PondFrame) {
    this.gl = gl; this.W = W; this.H = H; this.D = D; this.LD = LD; this.tx = tx; this.ltx = ltx; this.rows = cpu.rows; this.spr = cpu.sprites; this.air = air; this.post = air.post;
    if (D.dew_max > 32) throw new Error('top: more than 32 dew beads on a leaf');
    const C = common(D), P = (n: string, vs: string, fs: string) => { this.P[n] = program(gl, vs, fs, 'top ' + n); };
    P('water', VS_FULL, WATER_FS(C)); P('stem', QUAD_VS, STEM_FS(C)); P('splat', QUAD_VS, SPLAT_FS); P('surf', VS_FULL, SURF_FS(C)); P('thread', QUAD_VS, THREAD_FS);
    P('float', QUAD_VS, FLOAT_FS(C)); P('raised', QUAD_VS, RAISED_FS(C)); P('petal', QUAD_VS, PETAL_FS(C)); P('card', VS_FULL, CARD_FS(C)); P('ring', VS_FULL, RING_FS(C));
    P('mist', VS_FULL, MIST_FS(C)); P('bokeh', QUAD_VS, BOKEH_FS); P('halo', VS_FULL, HALO_FS); P('alpha', VS_FULL, ALPHA_FS); P('copy', VS_FULL, COPY_FS);
    P('add', VS_FULL, ADD_FS); P('mean', VS_FULL, MEAN_FS); P('blur', VS_FULL, BLUR_FS); P('dump', VS_FULL, DUMP_FS);
    P('lspr', VS_FULL, LSPR_FS); P('lline', VS_FULL, LLINE_FS); P('lcomb', VS_FULL, LCOMB_FS);
    this.vao = gl.createVertexArray()!;
    this.ivao = gl.createVertexArray()!; this.ibuf = gl.createBuffer()!;
    gl.bindVertexArray(this.ivao); gl.bindBuffer(gl.ARRAY_BUFFER, this.ibuf);
    for (let i = 0; i < 4; i++) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 4, gl.FLOAT, false, 64, 16 * i); gl.vertexAttribDivisor(i, 1); }
    gl.bindVertexArray(null);
    this.hdr = ftarget(gl, W, H, gl.RGBA32F); this.g0 = ftarget(gl, W, H, gl.RGBA32F); this.g1 = ftarget(gl, W, H, gl.RGBA32F);
    this.wfb = gl.createFramebuffer()!; gl.bindFramebuffer(gl.FRAMEBUFFER, this.wfb);
    [this.hdr, this.g0, this.g1].forEach((t, i) => gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0 + i, gl.TEXTURE_2D, t.tex, 0));
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw new Error('top: water MRT incomplete');
    this.cov = ftarget(gl, W, H, gl.RGBA32F); this.emis = ftarget(gl, W, H, gl.RGBA32F);
    this.disp = target(gl, W, H); this.lay = target(gl, W, H); this.layB = target(gl, W, H); this.airD = target(gl, W, H);
    const nearest = () => { gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST); };
    this.stemPts = gl.createTexture()!; gl.bindTexture(gl.TEXTURE_2D, this.stemPts); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, 26, Math.max(1, D.stems.length)); nearest();
    // the 藕's sections: 6 axis points (rg), column 6 = half width, column 7 = the points' min (rg) / max (ba)
    const secs = D.ou.flatMap((o) => o.secs), od = new Float32Array(8 * 4 * Math.max(1, secs.length));
    secs.forEach((sc, r) => {
      sc.pts.forEach((p, j) => { od[(r * 8 + j) * 4] = p[0]; od[(r * 8 + j) * 4 + 1] = p[1]; });
      od[(r * 8 + 6) * 4] = sc.hw;
      od.set([Math.min(...sc.pts.map((p) => p[0])), Math.min(...sc.pts.map((p) => p[1])), Math.max(...sc.pts.map((p) => p[0])), Math.max(...sc.pts.map((p) => p[1]))], (r * 8 + 7) * 4);
    });
    this.ouSec = gl.createTexture()!; gl.bindTexture(gl.TEXTURE_2D, this.ouSec); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, 8, Math.max(1, secs.length), 0, gl.RGBA, gl.FLOAT, od); nearest();
    // the motes: how much shaft light each sits in (motes_under: static)
    this.motesLt = D.motes.map((m) => {
      let lt = 0;
      for (const r of D.shafts) {
        const v = [r[3] - r[0], r[4] - r[1], r[5] - r[2]], t_ = clamp01(dot3([m[0] - r[0], m[1] - r[1], m[2] - r[2]], v) / dot3(v, v));
        const dq = Math.hypot(m[0] - (r[0] + t_ * v[0]), m[1] - (r[1] + t_ * v[1]), m[2] - (r[2] + t_ * v[2]));
        lt += Math.exp(-((dq / (0.9 * r[6] + 0.15)) ** 2));
      }
      return lt + 0.6 * Math.exp(-((Math.hypot(m[0], m[1]) / 2.7) ** 2)) + 0.08;
    });
    this.relKeys = Object.keys(D.rel).map(Number);
  }
  static async load(gl: GL, W: number, H: number, file: (p: string) => string, air?: PondFrame): Promise<TopFrame> {
    gl.getExtension('EXT_color_buffer_float'); gl.getExtension('EXT_float_blend');
    const [D, LD] = (await Promise.all([fetch(file('ch2final/top/top.json')).then((r) => r.json()), fetch(file('ch2final/top/labels.json')).then((r) => r.json())])) as [TopData, LabelData];
    const cpu: Record<string, Float32Array> = {sprites: new Float32Array(0)};          // the rows (45 x 18257) are too tall for a texture: CPU only
    const [tx, rows] = await Promise.all([loadBins(gl, D.tex.filter((h) => h.name !== 'rows'), file('ch2final/top/'), cpu), fetchBin(file('ch2final/top/rows.bin.gz'))]);
    cpu.rows = new Float32Array(rows);
    const ltx: Record<string, WebGLTexture> = {};
    await Promise.all(Object.keys(LD.sprites).map(async (n) => { ltx[n] = imageTexture(gl, await loadImage(file('ch2final/top/' + n + '.png'))); }));
    return new TopFrame(gl, W, H, D, LD, tx, ltx, cpu, air ?? (await PondFrame.load(gl, W, H, file)));
  }
  /** r32 m32: rewrites the bird's columns (P 31–33, R 34–42) while it stands on the leaf; unset = the rows as exported */
  birdOv: ((t: number, r: number[]) => number[]) | null = null;
  /** r32 rider: the bird keeps the cloud stretch's glow (env = cloud.json bird_env) until t[0], loses it by t[1]; unset = F7's bird */
  riderGlow: {env: Record<string, number | number[]>; t: [number, number]} | null = null;
  row(t: number) {
    const D = this.D, n = this.rows.length / D.row_w, i = Math.min(Math.max(Math.round(t * D.row_hz) - D.row_i0, 0), n - 1);
    const r = Array.from(this.rows.subarray(i * D.row_w, (i + 1) * D.row_w));
    return this.birdOv ? this.birdOv(t, r) : r;
  }
  cam(r: number[]): CamM8 { return {O: [r[0], r[1], r[2]], f: [r[3], r[4], r[5]], r: [r[6], r[7], r[8]], u: [r[9], r[10], r[11]], F: r[12] * (this.H / 1080), W: this.W, H: this.H}; }
  startOf(c: number) { const B = this.D.beats; return B.HOPS[String(c)] ?? (c === 296 ? B.T_HOP2 : B.PRUNE[String(c)] ?? 0); }
  /** final30_top.beats */
  beats(t: number): Beats {
    const B = this.D.beats, rel: Record<number, RelSt> = {};
    for (const c of this.relKeys) {
      const r = this.D.rel[String(c)], ts = this.startOf(c);
      const go = clamp01((t - ts) / B.TRAVEL), fill = clamp01((t - ts - B.TRAVEL) / B.FILL);
      if (r.pruned) { const arr = ts + B.TRAVEL, up = sstep(arr - 0.05, arr + 0.08, t), die = sstep(arr + 0.10, arr + 0.32, t); rel[c] = {go, fill, I: r.I * (1 + 2.0 * up * (1 - die)), pruned: die}; }
      else rel[c] = {go, fill, I: r.I, pruned: 0};
    }
    return {t, lotus: 0.3 + 0.7 * sstep(B.T_LOTUS[0], B.T_LOTUS[1], t), pod: 0.55 * sstep(B.T_POD[0], B.T_POD[1], t), flip: sstep(B.T_FLIP[0], B.T_FLIP[1], t),
            xz: sstep(B.T_FLIP[0], B.T_FLIP[0] + 0.5, t), bloom: 0.85 * sstep(B.T_BLOOM[0], B.T_BLOOM[1], t), sweep: Math.max(0, 1.8 * (t - B.T_LAND)), rel};
  }
  relCol(c: number, st: RelSt) {
    const K = this.D.consts.cols as Record<string, number[]>, ec = K[this.D.consts.ENT[this.D.rel[String(c)].kind]], g = K[this.D.consts.GREY];
    return [0, 1, 2].map((i) => ec[i] * (1 - st.pruned) + (ec[i] * 0.35 + g[i] * 0.65) * 0.8 * st.pruned);
  }
  private sv(j: number, k: number) { return this.spr[j * this.D.sprite_w + k]; }
  // ---------------------------------------------------------------- GL helpers
  private use(n: string, c: CamM8, t: number) {
    const gl = this.gl, p = this.P[n]; gl.useProgram(p.p);
    gl.uniform2f(p.u('uRes'), this.W, this.H); gl.uniform3fv(p.u('uO'), c.O); gl.uniform3fv(p.u('uF'), c.f); gl.uniform3fv(p.u('uR'), c.r); gl.uniform3fv(p.u('uU'), c.u);
    gl.uniform1f(p.u('uFoc'), c.F); gl.uniform1f(p.u('uT'), t);
    return p;
  }
  private bind(p: Prog, list: [string, WebGLTexture][]) {
    const gl = this.gl; list.forEach(([n, t], k) => { gl.activeTexture(gl.TEXTURE0 + k); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(p.u(n), k); });
  }
  private to(t: FTarget | Target) { const gl = this.gl; gl.bindFramebuffer(gl.FRAMEBUFFER, t.fb); gl.viewport(0, 0, t.w, t.h); }
  private full() { const gl = this.gl; gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3); }
  private inst(I: Inst[]) {
    if (!I.length) return;
    const gl = this.gl; gl.bindBuffer(gl.ARRAY_BUFFER, this.ibuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(I.flat()), gl.STREAM_DRAW);
    gl.bindVertexArray(this.ivao); gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, I.length); gl.bindVertexArray(null);
  }
  private blend(mode: Blend) {
    const gl = this.gl;
    if (mode === 'none') { gl.disable(gl.BLEND); gl.blendEquation(gl.FUNC_ADD); return; }
    gl.enable(gl.BLEND); gl.blendEquation(mode === 'max' ? gl.MAX : gl.FUNC_ADD);
    if (mode === 'over') gl.blendFuncSeparate(gl.ONE, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE);
    else if (mode === 'overA') gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    else if (mode === 'add') gl.blendFuncSeparate(gl.ONE, gl.ONE, gl.ZERO, gl.ONE);
    else if (mode === 'mulA') gl.blendFuncSeparate(gl.ONE, gl.SRC_ALPHA, gl.ZERO, gl.ONE);
    else gl.blendFunc(gl.ONE, gl.ONE);
  }
  /** cv2.GaussianBlur (reflect-101) of src into dst, via air.t1 */
  private blur(src: WebGLTexture, dst: Target | FTarget, sig: number) {
    const gl = this.gl, p = this.P.blur, R = cvR(sig), tmp = this.air.t1;
    this.blend('none');
    for (const [s, d, dir] of [[src, tmp, [1, 0]], [tmp.tex, dst, [0, 1]]] as [WebGLTexture, Target | FTarget, number[]][]) {
      this.to(d); gl.useProgram(p.p); this.bind(p, [['uSrc', s]]);
      gl.uniform2i(p.u('uDir'), dir[0], dir[1]); gl.uniform1i(p.u('uR'), R); gl.uniform1f(p.u('uSig'), sig); this.full();
    }
  }
  private copy(src: WebGLTexture, dst: Target | FTarget, alpha0: boolean) {
    const gl = this.gl, p = this.P.copy; this.blend('none'); this.to(dst); gl.useProgram(p.p); this.bind(p, [['uSrc', src]]); gl.uniform1i(p.u('uAlpha0'), alpha0 ? 1 : 0); this.full();
  }
  /** core.add_gauss: box [trunc(c - r), trunc(c + r + 1)), r = trunc(4 sig + 2) */
  private splat(out: Inst[], cx: number, cy: number, sig: number, col: number[], amp: number) {
    const R = Math.trunc(sig * 4 + 2), x0 = Math.max(0, Math.trunc(cx - R)), x1 = Math.min(this.W, Math.trunc(cx + R + 1));
    const y0 = Math.max(0, Math.trunc(cy - R)), y1 = Math.min(this.H, Math.trunc(cy + R + 1));
    if (x0 >= x1 || y0 >= y1) return;
    out.push([x0, x1, y0, y1, cx, cy, sig, amp, col[0], col[1], col[2], 0, 0, 0, 0, 0]);
  }
  /** core.add_star_sprite (no anamorph: its box is still max(spike_len, 300) + 4) */
  private star(out: Inst[], cx: number, cy: number, col: number[], amp: number, core: number, halo: number, spikes: number, len: number, angle: number) {
    this.splat(out, cx, cy, core, [1, 1, 1], amp * 6.0); this.splat(out, cx, cy, core * 2.5, col, amp * 1.5);
    this.splat(out, cx, cy, halo, col, amp * 0.12); this.splat(out, cx, cy, halo * 3.0, col, amp * 0.02);
    const R = Math.trunc(Math.max(len, 300) + 4), x0 = Math.max(0, Math.trunc(cx - R)), x1 = Math.min(this.W, Math.trunc(cx + R + 1));
    const y0 = Math.max(0, Math.trunc(cy - R)), y1 = Math.min(this.H, Math.trunc(cy + R + 1));
    if (spikes > 0 && x0 < x1 && y0 < y1) out.push([x0, x1, y0, y1, cx, cy, 0, spikes, col[0], col[1], col[2], 0, 1, angle, len, 0]);
  }
  private splats(I: Inst[], c: CamM8, t: number) { this.to(this.hdr); this.use('splat', c, t); this.blend('add'); this.inst(I); this.blend('none'); }
  private leafUniforms(p: Prog, S: Beats) {
    const gl = this.gl, rel = this.relKeys.map((c) => S.rel[c]);
    this.bind(p, [['uSpr', this.tx.sprites], ['uDew', this.tx.dew], ['uAtlas', this.tx.atlas], ['uG0', this.g0.tex], ['uG1', this.g1.tex]]);
    const pad = (a: number[], n: number) => a.concat(Array(Math.max(0, n - a.length)).fill(0)).slice(0, n);
    gl.uniform4fv(p.u('uRel'), pad(rel.flatMap((s) => [s.go, s.fill, s.I, s.pruned]), 32));
    gl.uniform3fv(p.u('uRelCol'), pad(this.relKeys.flatMap((c, i) => this.relCol(c, rel[i])), 24));
    gl.uniform1fv(p.u('uFront'), pad(this.relKeys.map((c) => this.D.rel[String(c)].front), 8));
    gl.uniform1f(p.u('uRs'), S.sweep); gl.uniform1f(p.u('uXzG'), S.xz);
  }
  /** final30_top.bloom_at: the two of the 21 steps round f, and the weight */
  private stepOf(list: Step[], f: number) {
    const FS = this.D.F_STEPS; let idx = 0; while (idx < FS.length && FS[idx] < f) idx++;
    const j = Math.min(Math.max(idx - 1, 0), FS.length - 2), w = (f - FS[j]) / (FS[j + 1] - FS[j]);
    const find = (v: number) => { const q = list.find((s) => Math.abs(s.f - v) < 1e-6); if (!q) throw new Error('top: no card step ' + v); return q; };
    const a = find(FS[j]), b = find(FS[j + 1]);
    return {n0: a.name, n1: b.name, w, S: a.S};
  }
  private card(c: CamM8, t: number, kind: number, st: {n0: string; n1: string; w: number; S: number}, c3: number[], kpm: number, pod: number, lp: number,
               dst: FTarget, mode: Blend, box?: [number, number, number, number]) {
    const gl = this.gl, T = this.tx, p = this.use('card', c, t);
    this.bind(p, [['uCa0', T[st.n0 + '_ca']], ['uE00', T[st.n0 + '_e0']], ['uE10', T[st.n0 + '_e1']], ['uCa1', T[st.n1 + '_ca']], ['uE01', T[st.n1 + '_e0']], ['uE11', T[st.n1 + '_e1']],
      ['uSh0', T[st.n0 + '_sh'] ?? T[st.n0 + '_ca']], ['uSh1', T[st.n1 + '_sh'] ?? T[st.n1 + '_ca']], ['uG0', this.g0.tex]]);
    gl.uniform3fv(p.u('uC3'), c3); gl.uniform1f(p.u('uKpm'), kpm); gl.uniform1f(p.u('uS'), st.S); gl.uniform1f(p.u('uW'), st.w); gl.uniform1f(p.u('uPod'), pod);
    gl.uniform1f(p.u('uLp'), lp); gl.uniform1i(p.u('uKind'), kind);
    this.to(dst); this.blend(mode);
    if (box) { gl.enable(gl.SCISSOR_TEST); gl.scissor(box[0], this.H - box[3], box[1] - box[0], box[3] - box[2]); }
    this.full(); gl.disable(gl.SCISSOR_TEST); this.blend('none');
  }
  // ---------------------------------------------------------------- one sub-frame (frame_f7) into this.hdr; stop: after that stage
  /** (dev, debug on) GL errors after each stage into dbg: getError waits for the GPU, so it is off in the film */
  private chk(tag: string) { if (!this.debug) return; const e = this.gl.getError(); if (e) this.dbg += ` ${tag}:${e}`; }
  sub(t: number, stop = '') {
    this.dbg = ''; this.chk('in');
    const gl = this.gl, D = this.D, {W, H} = this, k = W / 1920, r = this.row(t), c = this.cam(r), S = this.beats(t), C = D.consts, K = C.cols as Record<string, number[]>;
    gl.disable(gl.DEPTH_TEST); gl.disable(gl.SCISSOR_TEST);
    const hs = this.stepOf(D.hero, S.lotus);
    // 1. the water + the G-buffers
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.wfb); gl.viewport(0, 0, W, H); gl.drawBuffers([gl.COLOR_ATTACHMENT0, gl.COLOR_ATTACHMENT1, gl.COLOR_ATTACHMENT2]);
    let p = this.use('water', c, t); this.blend('none');
    this.bind(p, [['uN1', this.tx.n1], ['uN3', this.tx.n3], ['uSilt', this.tx.silt], ['uCau', this.tx.cau], ['uOuSec', this.ouSec], ['uHeroAk', this.tx.hero_ak], ['uHeroAb', this.tx.hero_ab]]);
    const pad = (a: number[], n: number) => a.concat(Array(Math.max(0, n - a.length)).fill(0)).slice(0, n);
    gl.uniform4fv(p.u('uShaft'), pad(D.shafts.flatMap((s) => [s[3], s[4], s[6], s[8]]), 32)); gl.uniform1i(p.u('uNShaft'), D.shafts.length);
    let off = 0; const rng: number[] = [];
    D.ou.forEach((o) => { rng.push(off, o.secs.length); off += o.secs.length; });
    gl.uniform3fv(p.u('uOuCol'), pad(D.ou.flatMap((o) => o.col), 24)); gl.uniform2iv(p.u('uOuRange'), new Int32Array(pad(rng, 16))); gl.uniform1i(p.u('uNOu'), D.ou.length);
    gl.uniform4fv(p.u('uCast'), pad(D.casters.flatMap((q) => [q[0], q[1], q[2], q[3]]), 256));
    gl.uniform4fv(p.u('uCastK'), pad(D.casters.flatMap((q) => [q[4], q[5], q[6], q[7]]), 256)); gl.uniform1i(p.u('uNCast'), D.casters.length);
    gl.uniform3fv(p.u('uLot'), D.lot); gl.uniform1f(p.u('uLotKpm'), D.lot_kpm); gl.uniform1f(p.u('uLotS'), hs.S);
    this.full();
    gl.drawBuffers([gl.COLOR_ATTACHMENT0]);
    this.chk('water');
    if (stop === 'water') return;
    // 2. the stems: their refracted points (CPU), blended in order
    const pts = new Float32Array(26 * 4 * Math.max(1, D.stems.length)), SI: Inst[] = [];
    D.stems.forEach((st, j) => {
      let x0 = 1e30, x1 = -1e30, y0 = 1e30, y1 = -1e30, any = false;
      for (let q = 0; q < 26; q++) {
        const [x, y, path] = seen(c, [st[3 * q], st[3 * q + 1], st[3 * q + 2]]);
        pts[(j * 26 + q) * 4] = x; pts[(j * 26 + q) * 4 + 1] = y; pts[(j * 26 + q) * 4 + 2] = Math.exp(-C.SIG * path);
        x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
        if (x > -40 * k && x < W + 40 * k && y > -40 * k && y < H + 40 * k) any = true;
      }
      if (!any) return;
      const a = Math.trunc(Math.max(0, x0 - 10 * k)), b = Math.trunc(Math.min(W, x1 + 10 * k)), e = Math.trunc(Math.max(0, y0 - 10 * k)), f = Math.trunc(Math.min(H, y1 + 10 * k));
      if (a < b && e < f) SI.push([a, b, e, f, j, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
    });
    gl.bindTexture(gl.TEXTURE_2D, this.stemPts); gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, 26, Math.max(1, D.stems.length), gl.RGBA, gl.FLOAT, pts);
    this.to(this.hdr); p = this.use('stem', c, t); this.bind(p, [['uStemPts', this.stemPts], ['uG1', this.g1.tex]]); this.blend('over'); this.inst(SI); this.blend('none');
    this.chk('stems');
    if (stop === 'stems') return;
    // 3. the moon shafts and the motes in the water
    const SP: Inst[] = [];
    D.shafts.forEach((rw) => {
      for (let q = 0; q < 70; q++) {
        const u = q / 69, pt = [rw[0] + (rw[3] - rw[0]) * u, rw[1] + (rw[4] - rw[1]) * u, rw[2] + (rw[5] - rw[2]) * u];
        const [x, y, pl, kq] = seen(c, pt);
        if (!(-80 * k < x && x < W + 80 * k && -80 * k < y && y < H + 80 * k)) continue;
        this.splat(SP, x, y, 0.35 * rw[6] * kpxAt(c, [pt[0], pt[1], 0]) * kq, K['#BFD6FF'], 0.024 * rw[7] * Math.exp(-C.SIG * pl));
      }
    });
    D.motes.forEach((m, j) => {
      const [x, y, pl] = seen(c, m), lt = this.motesLt[j];
      if (0 <= x && x < W && 0 <= y && y < H && lt > 0.12) this.splat(SP, x, y, (0.6 + 0.5 * D.mote_u[j]) * k + 0.2, K['#D8F2FF'], 0.55 * Math.min(lt, 1.5) * Math.exp(-C.SIG * pl));
    });
    this.splats(SP, c, t);
    this.chk('under');
    if (stop === 'under') return;
    // 4. the ripples, the sweep, the glints, the pool's light: (dst + A) M
    p = this.use('surf', c, t); this.bind(p, [['uG0', this.g0.tex], ['uG1', this.g1.tex], ['uGlb', this.tx.glb], ['uGlk', this.tx.glk]]);
    const ln = Math.hypot(C.LK3[0], C.LK3[1]);
    gl.uniform1f(p.u('uDt'), Math.max(0, t - D.beats.T_LAND)); gl.uniform1f(p.u('uRs'), S.sweep); gl.uniform2f(p.u('uLkh'), C.LK3[0] / ln, C.LK3[1] / ln);
    this.to(this.hdr); this.blend('mulA'); this.full(); this.blend('none');
    this.chk('surface');
    if (stop === 'surface') return;
    // 5. the threads (the rest of the net; the lit ones) and their beads
    const TI: Inst[] = [], BI: Inst[] = [];
    const thr = (a: number[], b: number[], col: number[], amp: number, w: number, fd: number[], upto: number) => {
      const [ax, ay, az] = proj(c, [a[0], a[1], 0]); let [bx, by, bz] = proj(c, [b[0], b[1], 0]);
      if (!(az > 0.05 && bz > 0.05)) return;
      if (upto < 1) { bx = ax + (bx - ax) * upto; by = ay + (by - ay) * upto; }
      if (Math.hypot(bx - ax, by - ay) < 2) return;
      const x0 = Math.trunc(Math.max(0, Math.min(ax, bx) - 30 * k)), x1 = Math.trunc(Math.min(W, Math.max(ax, bx) + 30 * k));
      const y0 = Math.trunc(Math.max(0, Math.min(ay, by) - 30 * k)), y1 = Math.trunc(Math.min(H, Math.max(ay, by) + 30 * k));
      if (x0 < x1 && y0 < y1) TI.push([x0, x1, y0, y1, ax, ay, bx, by, col[0], col[1], col[2], amp, w, fd[0], fd[1], upto]);
    };
    for (const n of D.net) thr([n[0], n[1]], [n[2], n[3]], K['#7FD8E8'], 0.035, 0.8, [0.55, 1.0], 1.0);
    for (const ci of this.relKeys) {
      const rr = D.rel[String(ci)], st = S.rel[ci]; if (st.go <= 0) continue;
      const col = this.relCol(ci, st);
      thr([rr.th[0], rr.th[1]], [rr.th[2], rr.th[3]], col, (0.50 * (1 - st.pruned) + 0.16 * st.pruned) * st.I, 0.9, [1.0, 0.45], st.go);
      if (st.pruned < 1) {
        const [ax, ay] = proj(c, [rr.th[0], rr.th[1], 0]), [bx, by] = proj(c, [rr.th[2], rr.th[3], 0]);
        for (let q = 0; q < 3; q++) {
          const tb = (((0.22 + 0.26 * q + 0.4 * (t - 40.0)) % 1.0) + 1.0) % 1.0;
          if (tb > st.go) continue;
          const f_ = sstep(0.0, 0.08, tb) * sstep(1.0, 0.9, tb) * (1 - st.pruned), qx = ax + (bx - ax) * tb, qy = ay + (by - ay) * tb;
          this.splat(BI, qx, qy, (1.6 + 0.27) * k, col, 0.9 * st.I * (1.1 - 0.6 * tb) * f_); this.splat(BI, qx, qy, 7 * k, col, 0.05 * st.I * f_);
        }
      }
    }
    this.to(this.hdr); this.use('thread', c, t); this.blend('add'); this.inst(TI); this.splats(BI, c, t);
    this.chk('threads');
    if (stop === 'threads' || stop === 'pool') return;
    // 6. young pads; then duckweed, petals, the other flowers; then the floating pads (colour, emission, cover)
    this.blend('none'); gl.clearColor(0, 0, 0, 0); this.to(this.cov); gl.clear(gl.COLOR_BUFFER_BIT); this.to(this.emis); gl.clear(gl.COLOR_BUFFER_BIT);
    const pads = (j0: number, j1: number) => {
      const out: Inst[] = [];
      for (let j = j0; j < j1; j++) {
        const bb = boxOf(c, this.sv(j, 19), this.sv(j, 20), (this.sv(j, 0) / this.sv(j, 2)) * 1.25 + 0.06); if (!bb) continue;
        const slot = this.sv(j, 18) === 1 ? this.relKeys.indexOf(this.sv(j, 22)) : -1;
        out.push([...bb, j, slot, D.dew_off[j], D.dew_off[j + 1] - D.dew_off[j], 0, 0, 0, 0, 0, 0, 0, 0]);
      }
      return out;
    };
    const drawPads = (I: Inst[], emis: boolean) => {
      for (const [dst, mode, bl] of [[this.hdr, 0, 'over'], [this.emis, 1, 'over'], [this.cov, 2, 'max']] as [FTarget, number, Blend][]) {
        if (mode === 1 && !emis) continue;
        this.to(dst); p = this.use('float', c, t); this.leafUniforms(p, S); gl.uniform1i(p.u('uMode'), mode); this.blend(bl); this.inst(I);
      }
      this.blend('none');
    };
    drawPads(pads(D.n_float, D.n_float + D.n_young), false);
    this.chk('young');
    if (stop === 'young') return;
    const DI: Inst[] = [];
    for (const [qs, ql, rr] of D.duck) {
      const [x, y, z] = proj(c, [qs, ql, 0]); if (z <= 0.05) continue;
      this.splat(DI, x, y, rr * kpxAt(c, [qs, ql, 0]), K['#5E8F3A'], 0.10 * (0.62 + 0.38 * Math.exp(-((Math.hypot(qs, ql) / 5.6) ** 2))));
    }
    this.splats(DI, c, t);
    const PI_: Inst[] = [];
    for (const [qs, ql, ang, Lm] of D.petals) {
      const bb = boxOf(c, qs, ql, Lm * 1.6); if (!bb) continue;
      PI_.push([...bb, qs, ql, ang, Lm, 0.62 + 0.38 * Math.exp(-((Math.hypot(qs, ql) / 5.6) ** 2)), 0, 0, 0, 0, 0, 0, 0]);
    }
    this.to(this.hdr); p = this.use('petal', c, t); this.bind(p, [['uG0', this.g0.tex]]); this.blend('over'); this.inst(PI_); this.blend('none');
    for (const f of D.flowers) {
      if (Math.hypot(f.c[0] - c.O[0], f.c[1] - c.O[1]) > 30) continue;
      const bb = boxOf(c, f.c[0], f.c[1], f.Rm * 1.4 + 0.05, f.c[2]); if (!bb) continue;
      this.card(c, t, 1, {n0: f.name, n1: f.name, w: 0, S: f.S}, f.c, f.kpm, 0, 0.62 + 0.38 * Math.exp(-((Math.hypot(f.c[0], f.c[1]) / 5.6) ** 2)), this.hdr, 'over', bb);
    }
    this.chk('little');
    if (stop === 'little') return;
    drawPads(pads(0, D.n_float), true);
    this.chk('floats');
    if (stop === 'floats') return;
    this.to(this.hdr); p = this.use('add', c, t); this.bind(p, [['uSrc', this.emis.tex]]); gl.uniform1f(p.u('uK'), 1); this.blend('add'); this.full(); this.blend('none');
    this.chk('emis');
    if (stop === 'emis') return;
    // 7. the rim stars
    const RS: Inst[] = [];
    for (const ci of this.relKeys) {
      const rr = D.rel[String(ci)], st = S.rel[ci]; if (st.go < 1) continue;
      const [x, y, z] = proj(c, [rr.th[2], rr.th[3], 0]); if (z <= 0.05) continue;
      const ec = this.relCol(ci, st), I = st.I, arr = t - (this.startOf(ci) + D.beats.TRAVEL), flash = 1 + 1.5 * Math.exp(-Math.max(arr, 0) / 0.15);
      this.star(RS, x, y, ec, (0.9 * I * (1 - st.pruned) + 0.10 * st.pruned) * flash, 1.57 * k, 12 * k, 0.3 * I * (1 - st.pruned), 46 * k * (0.5 + I), Math.PI / 4);
      this.splat(RS, x, y, 12 * k, ec, 0.06 * I * (1 - st.pruned));
    }
    this.splats(RS, c, t);
    this.chk('stars');
    if (stop === 'stars') return;
    // 8. the raised leaves: the forest (lowest first), then 玄奘's (its bend from the row)
    const RI: Inst[] = [], n0 = D.n_float + D.n_young, nX = n0 + D.n_forest;
    for (let j = n0; j <= nX; j++) {
      const isx = j === nX, cs = isx ? r[25] : this.sv(j, 19), cl = isx ? r[26] : this.sv(j, 20), cy = isx ? r[27] : this.sv(j, 21);
      if (!isx && Math.hypot(cs - c.O[0], cl - c.O[1]) > 30) continue;
      const bb = boxOf(c, cs, cl, (isx ? this.sv(j, 22) : this.sv(j, 25)) * 1.35 + 0.1, cy); if (!bb) continue;
      RI.push([...bb, j, -1, D.dew_off[j], D.dew_off[j + 1] - D.dew_off[j], 0, 0, 0, 0, 0, 0, 0, 0]);
    }
    for (const [dst, mode, bl] of [[this.hdr, 0, 'over'], [this.cov, 2, 'max']] as [FTarget, number, Blend][]) {
      this.to(dst); p = this.use('raised', c, t); this.leafUniforms(p, S);
      gl.uniform3f(p.u('uXc'), r[25], r[26], r[27]); gl.uniform3f(p.u('uXn'), r[28], r[29], r[30]); gl.uniform1i(p.u('uMode'), mode); this.blend(bl); this.inst(RI);
    }
    this.blend('none');
    this.chk('raised');
    if (stop === 'raised') return;
    // 9. the pink lotus (its cover), its glows
    this.card(c, t, 0, hs, D.lot, D.lot_kpm, S.pod, 0, this.hdr, 'over');
    this.card(c, t, 3, hs, D.lot, D.lot_kpm, 0, 0, this.cov, 'max');
    const [lx, ly] = proj(c, D.lot), RBp = ((75.0 * kpxAt(c, D.lot)) / D.lot_kpm) * C.SC, GI: Inst[] = [];
    this.splat(GI, lx, ly, 0.75 * RBp, K['#FFB3CF'], 0.035 * (0.4 + 0.6 * S.lotus)); this.splat(GI, lx, ly, 0.22 * RBp, K['#FFC860'], (0.20 * S.pod) / 0.55);
    this.splats(GI, c, t);
    this.chk('lotus');
    if (stop === 'lotus') return;
    // 10. the meniscus ring round everything on the water
    this.blur(this.cov.tex, this.air.t2, 3.0 * k);
    this.to(this.hdr); p = this.use('ring', c, t); this.bind(p, [['uCov', this.cov.tex], ['uCovB', this.air.t2.tex]]); this.blend('add'); this.full(); this.blend('none');
    this.chk('ring');
    if (stop === 'ring') return;
    // 11. 莫贺延碛's bloom (opening) and its glows
    if (S.bloom > 0.01) {
      this.card(c, t, 2, this.stepOf(D.b707, (S.bloom / 0.85) * 0.85), D.b707_c, D.b707_kpm, 0, 0, this.hdr, 'over');
      const [bx, by] = proj(c, D.b707_c), kp = kpxAt(c, D.b707_c) / C.K40, g = S.bloom / 0.85, BG: Inst[] = [];
      this.splat(BG, bx, by, 30 * kp * k, K['#FFB3CF'], 0.06 * g); this.splat(BG, bx, by, 5 * kp * k, K['#FFD27A'], 0.12 * g);
      this.splats(BG, c, t);
    }
    this.chk('b707');
    if (stop === 'b707') return;
    // 12. the kingfisher (chars.ts: F8m's light from the key light's direction), its golden halo, the motes of its text settling
    const A = this.air;
    this.copy(this.hdr.tex, A.bg, false);
    this.blur(this.hdr.tex, A.bs, 4 * k); this.blur(this.hdr.tex, A.t2, 6 * k);
    this.to(A.rm); p = this.P.mean; gl.useProgram(p.p); this.bind(p, [['uSrc', A.t2.tex]]); this.full();
    this.copy(this.hdr.tex, A.t2, true);
    const cu = {pos: [r[13], r[14], r[15]] as V3, f: [r[16], r[17], r[18]] as V3, r: [r[19], r[20], r[21]] as V3, u: [r[22], r[23], r[24]] as V3, F: c.F};
    A.ch.covA = true;
    const bP: V3 = [r[31], r[32], r[33]], bR = [[r[34], r[35], r[36]], [r[37], r[38], r[39]], [r[40], r[41], r[42]]];
    // r32 rider: the bird arrives with the cloud stretch's glow (its env, a key light that rides with the lens, a cyan halo) and loses it as it lands
    const rg = this.riderGlow, wg = rg ? 1 - s5top(rg.t[0], rg.t[1], t) : 0;
    let benv = A.birdEnv, blight = C.LK_UW as V3;
    if (rg && wg > 0) {
      benv = lerpEnv(A.birdEnv, rg.env, wg);
      const kc = rg.env.key_cam as number[], lc = [0, 1, 2].map((i) => kc[0] * cu.r[i] + kc[1] * cu.u[i] - kc[2] * cu.f[i]);
      const lw = (C.LK_UW as number[]).map((v, i) => v * (1 - wg) + lc[i] * wg), ln = Math.hypot(lw[0], lw[1], lw[2]) || 1;
      blight = [lw[0] / ln, lw[1] / ln, lw[2] / ln];
    }
    A.ch.drawBird(A.t2, cu, {P: bP, R: bR, MU: r[43]}, {spread: r[44], tv: topView(cu, bP, bR)}, benv, blight, A.bg, A.bs, A.rm, 4);
    A.ch.covA = false;
    this.copy(A.t2.tex, this.hdr, false);
    this.to(this.cov); p = this.P.alpha; gl.useProgram(p.p); this.bind(p, [['uSrc', A.t2.tex]]); this.full();
    this.blur(this.cov.tex, A.rm, 6 * k + 0.67);
    this.to(this.hdr); p = this.P.halo; gl.useProgram(p.p); this.bind(p, [['uCov', A.t2.tex], ['uCovB', A.rm.tex]]);
    gl.uniform3fv(p.u('uCol'), wg > 0 ? (K['#FFC46B'] as number[]).map((v) => v * (1 - wg)) : K['#FFC46B']); this.blend('add'); this.full();
    if (wg > 0) { gl.uniform3fv(p.u('uCol'), (K['#7FE3FF'] as number[]).map((v) => v * 2.2 * wg)); this.full(); }
    this.blend('none');
    const GM: Inst[] = [];
    for (const [a_, r0, sz, amp, u] of D.goldm) {
      const [x, y, z] = proj(c, [Math.cos(a_) * r0 * C.LEAF_R, Math.sin(a_) * r0 * C.LEAF_R, C.LEAF_H]); if (z <= 0.05) continue;
      this.splat(GM, x, y, ((sz * C.SC + 0.3) / C.SC) * k, K['#FFC46B'], amp); if (u < 0.3) this.splat(GM, x, y, 6 * k, K['#FFC46B'], 0.04);
    }
    this.splats(GM, c, t);
    this.chk('bird');
    if (stop === 'bird') return;
    // 13. the fireflies (the air stretch's, one world), the near bokeh, the mist in the corners
    const FF: Inst[] = [], f = (A.D as any).ff, F3 = C.F3 as number[], L3 = C.L3 as number[], UWL = C.UWL as number[];
    for (let j = 0; j < f.y.length; j++) {
      const sp_ = f.sp[j], ph = f.ph[j];
      const pw = [f.X0[0] + f.xz[j][0] + 0.25 * Math.sin(sp_ * t + ph), f.y[j] + 0.08 * Math.sin(1.3 * sp_ * t + 2 * ph), f.X0[1] + f.xz[j][1] + 0.25 * Math.cos(0.8 * sp_ * t + ph)];
      const dv = [pw[0] - UWL[0], pw[1] - UWL[1], pw[2] - UWL[2]], q = [dot3(dv, F3), -dot3(dv, L3), pw[1] - C.DEPTH];
      if (Math.hypot(q[0], q[1]) < 2.07) continue;
      const [x, y, z] = proj(c, q); if (z <= 0.5 || !(0 <= x && x < W && 0 <= y && y < H)) continue;
      this.splat(FF, x, y, 1.4 * k, K['#F6EC9A'], 1.4); this.splat(FF, x, y, 10 * k, K['#E2D46A'], 0.06);
    }
    this.splats(FF, c, t);
    const BK: Inst[] = [];
    for (const [x, y, rr, a] of [[150, 120, 52, 0.020], [1800, 960, 70, 0.016], [1660, 120, 36, 0.020], [300, 1010, 44, 0.018]]) {
      const R = Math.trunc(rr * k + 4), x0 = Math.max(0, Math.trunc(x * k - R)), x1 = Math.min(W, Math.trunc(x * k + R)), y0 = Math.max(0, Math.trunc(y * k - R)), y1 = Math.min(H, Math.trunc(y * k + R));
      if (x0 < x1 && y0 < y1) BK.push([x0, x1, y0, y1, x * k, y * k, rr * k, a, ...K['#D8FFB0'], 0, 0, 0, 0, 0]);
    }
    this.to(this.hdr); this.use('bokeh', c, t); this.blend('add'); this.inst(BK);
    p = this.use('mist', c, t); this.bind(p, [['uG0', this.g0.tex], ['uMist', this.tx.mist]]); this.blend('mulA'); this.full();
    this.blend('none');  this.chk('end');
  }
  // ---------------------------------------------------------------- the words (labels_layer) into this.lay, premultiplied
  private words(t: number, c: CamM8, S: Beats) {
    const gl = this.gl, D = this.D, LD = this.LD, k = this.W / 1920, ps = this.P.lspr, pl = this.P.lline;
    this.to(this.lay); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); this.blend('overA');
    const spr = (name: string, x: number, y: number, a: number, s = k) => {
      if (a <= 0.004) return;
      gl.useProgram(ps.p); this.bind(ps, [['uTex', this.ltx[name]]]); gl.uniform2f(ps.u('uRes'), this.W, this.H); gl.uniform4f(ps.u('uP'), x, y, s, 0); gl.uniform1f(ps.u('uA'), a); this.full();
    };
    const line = (x0: number, y0: number, x1: number, y1: number, rgb: number[], a: number, dotR = 0) => {
      gl.useProgram(pl.p); gl.uniform2f(pl.u('uRes'), this.W, this.H); gl.uniform4f(pl.u('uL'), x0, y0, x1, y1); gl.uniform3f(pl.u('uCol'), rgb[0] / 255, rgb[1] / 255, rgb[2] / 255);
      gl.uniform1f(pl.u('uA'), a); gl.uniform1f(pl.u('uW'), 1.3); gl.uniform1f(pl.u('uDot'), dotR); this.full();
    };
    const pc = (cen: number[], rad: number): [number, number, number] => { const [x, y] = proj(c, [cen[0], cen[1], 0]); return [x, y, kpxAt(c, [cen[0], cen[1], 0]) * rad]; };
    const leader = (box: number[], cx: number, cy: number, R: number, rgb: number[], a: number) => {
      const bx = (box[0] + box[2]) / 2, by = (box[1] + box[3]) / 2, dx = bx - cx, dy = by - cy, dn = Math.hypot(dx, dy);
      const ex = cx + (dx / dn) * (R * 0.92), ey = cy + (dy / dn) * (R * 0.92), hw = (box[2] - box[0]) / 2, hh = (box[3] - box[1]) / 2;
      const tt = Math.min(hw / Math.max(Math.abs(dx), 1e-3), hh / Math.max(Math.abs(dy), 1e-3)), sx = bx - dx * tt, sy = by - dy * tt;
      if (Math.hypot(sx - ex, sy - ey) > 6 && Math.hypot(bx - cx, by - cy) > R) line(sx, sy, ex, ey, rgb, (a * 150) / 255);
      line(ex, ey, ex, ey, rgb, (a * 220) / 255, 3.2);
    };
    const a0of = (i: number) => clamp01((t - (this.startOf(i) + D.beats.TRAVEL)) / 0.25);
    for (const i of D.label.order) {
      const st = S.rel[i]; if (!st || st.go < 1) continue;
      const off = D.label.LABEL[String(i)], rr = D.rel[String(i)], [x, y, R] = pc(rr.cen, rr.rad), ec = LD.ents[String(i)], a0 = a0of(i), name = 'pill_' + i;
      const lx = x + off[0] * k, ly = y + off[1] * k; let a: number, rgb: number[];
      if (rr.pruned) {
        const f_ = st.pruned; a = (1.0 - 0.45 * f_) * a0;
        spr(name, lx, ly, a * (1 - f_)); spr(name + '_g', lx, ly, a * f_);
        rgb = [0, 1, 2].map((q) => ec[q] * (1 - f_) + LD.GREYC[q] * f_);
      } else { a = (i === 296 ? 0.62 : 1.0) * a0; rgb = ec; spr(name, lx, ly, a); }
      const bx = LD.sprites[name].box, bw = bx[2] - bx[0], bh = bx[3] - bx[1];
      leader([lx - (bw * k) / 2, ly - (bh * k) / 2, lx + (bw * k) / 2, ly + (bh * k) / 2], x, y, R, rgb, a);
    }
    const [cx_, cy_, xr] = pc(D.xz.cen, D.xz.rad), FO = D.consts.FLIP_OFF, ax = cx_ + FO[0] * k, ay = cy_ + FO[1] * k, aIn = sstep(36.15, 36.45, t), TF = D.beats.T_FLIP;
    if (aIn > 0.01) {
      if (t < TF[0]) spr('pill_ts', ax, ay, aIn);
      else if (t < TF[1]) { const u = (t - TF[0]) / (TF[1] - TF[0]); if (u < 0.5) spr('pill_ts', ax, ay - 10 * k * u, 1 - u, k * (1 - 0.6 * u)); else spr('pill_xz', ax, ay, u, k * (0.7 + 0.3 * u)); }
      else {
        spr('flip', ax, ay - 20 * k, 1.0);
        const box = LD.sprites.flip.box, bx0 = ax + (box[0] - 160) * k, bym = ay + ((box[1] + box[3]) / 2 - 80) * k, ang = Math.atan2(bym - cy_, bx0 - cx_);
        line(bx0, bym, cx_ + Math.cos(ang) * xr * 0.95, cy_ + Math.sin(ang) * xr * 0.95, LD.P, 130 / 255);
      }
    }
    for (const i of D.label.rel_order) {
      const st = S.rel[i]; if (!st || st.go < 1) continue;
      const rr = D.rel[String(i)], ra = D.label.REL_AT[String(i)], [axp, ayp] = proj(c, [rr.th[0], rr.th[1], 0]), [bxp, byp] = proj(c, [rr.th[2], rr.th[3], 0]);
      const L_ = Math.hypot(bxp - axp, byp - ayp), nx = -(byp - ayp) / L_, ny = (bxp - axp) / L_;
      const x = axp + (bxp - axp) * ra[0] + nx * ra[1] * k, y = ayp + (byp - ayp) * ra[0] + ny * ra[1] * k, a0 = a0of(i);
      if (rr.pruned) { const f_ = st.pruned; spr('word_' + i, x, y, 0.9 * a0 * (1 - f_)); spr('word_' + i + '_g', x, y, 0.6 * a0 * f_); }
      else spr('word_' + i, x, y, (i === 296 ? 0.6 : 0.95) * a0);
    }
    const st = S.rel[526];
    if (st && st.go >= 1) {
      const rr = D.rel['526'], [x, y, R] = pc(rr.cen, rr.rad), a0 = a0of(526), f_ = st.pruned;
      spr('word_526', x - 4 * k, y + R + 20 * k, 0.9 * a0 * (1 - f_)); spr('word_526_g', x - 4 * k, y + R + 20 * k, 0.6 * a0 * f_);
    }
    this.blend('none');
  }
  /** the frame at t into the canvas: the sub-frames' mean, F7's post, the words; 44.0–45.5 s crossfaded with the air stretch (rendered first) */
  /** under: r30 续 17, the cloud sea's crossfade into this stretch (35.3–36.0 s): it draws its display into the target, w = this stretch's weight */
  render(t: number, grain: boolean, seed: number, nsub = 0, under?: {draw: (out: Target) => void; w: number}) {
    const gl = this.gl, D = this.D, n = nsub || D.mb.n, sh = D.mb.shutter, w7 = under ? under.w : 1 - sstep(D.TX0, D.TX1, t), k = this.W / 1920;
    if (w7 < 1) { if (under) under.draw(this.airD); else this.air.render(t, grain, seed, nsub, this.airD); }
    if (w7 > 0) {
      const acc = this.air.acc;
      this.blend('none'); this.to(acc); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
      for (let i = 0; i < n; i++) {
        this.sub(n <= 1 ? t : t + ((2 * i - (n - 1)) / (2 * n)) * sh);
        this.to(acc); const p = this.P.add; gl.useProgram(p.p); this.bind(p, [['uSrc', this.hdr.tex]]); gl.uniform1f(p.u('uK'), 1 / n); this.blend('add'); this.full(); this.blend('none');
      }
      this.post.finish(acc.tex, {strength: 0.6, expo: 1.0, vignette: 0.33, grain: grain ? 0.012 : 0, seed, top: [0, 0, 0], bot: [0, 0, 0],
        sigmas: [1.3, 4.0, 12.0, 30.0].map((s) => (s / 1.5) * k), weights: [0.3, 0.16, 0.08, 0.03], thresh: 0.06,
        scurve: [[0.0, 0.03, 0.06, 0.30, 0.60, 1.0], [0.0, 0.015, 0.055, 0.31, 0.63, 1.0]], out: this.disp});
      this.words(t, this.cam(this.row(t)), this.beats(t));
      this.blur(this.lay.tex, this.layB, 7 * k);
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, this.W, this.H); this.blend('none');
    const p = this.P.lcomb; gl.useProgram(p.p); this.bind(p, [['uDisp', this.disp.tex], ['uL', this.lay.tex], ['uLB', this.layB.tex], ['uAir', this.airD.tex]]);
    gl.uniform1f(p.u('uF'), w7); this.full(); gl.finish();
  }
  /** (dev) one sub-frame up to a stage ('all': the whole sub-frame), then channel ch of its hdr into the canvas as float32's top 24 bits */
  dumpStage(t: number, stage: string, ch: number) {
    const gl = this.gl;
    this.sub(t, stage === 'all' ? '' : stage);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, this.W, this.H); this.blend('none');
    const p = this.P.dump; gl.useProgram(p.p); this.bind(p, [['uSrc', this.hdr.tex]]); gl.uniform1i(p.u('uCh'), ch); this.full(); gl.finish();
  }
}
