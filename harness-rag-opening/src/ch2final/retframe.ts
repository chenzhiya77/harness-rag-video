/**
 * 第 30 轮（续 7）· 回程 C 61.0–62.2 s 的一帧（成片）：照 ch2_concept/final30_ret.py（F10 = return24.build_stars 的画法按时间铺开，运动照预演 world28 / m28）。
 * 一个子帧：星云（return24.nebula 的颜色，图案按窗的放大倍数的平方根往外扩）→ 径向模糊（20 份，按推进速度）→ 近星的星线（预演的 2600 颗，
 * F10 的软线、星的光摊在线上）→ 圆窗（四周的暗、窗框、火光、火星往上飘、马灯）→ #02 / #07（金丝、预演的尾巴、F10 的星或琥珀小珠）→ 答案珠
 * （F9 / F10 的画法预先烘成 R = 88 px 的图，按面积缩到当时的大小）。发光层是半尺寸（F10 的 EM）。
 * 一帧 = 180° 快门里 8 个子帧的平均，再照 return24.finish 收尾（发光层 + 图里的亮处在半尺寸上泛光、x / (1 + 0.2x)、gamma、暗角、颗粒），
 * 62.05–62.13 s 淡进预演的暗（sRGB 7 / 6 / 26），62.2 s 交给 Ch2Camp。
 * 数据 public/ch2final/ret/（final30_ret.py export：5 张 fbm 图、珠的图、常数）。和 final30_ret.py ref 的同一时刻逐像素比（Python 那边颗粒另算）。
 * 约定同 glu.ts：图像第 0 行在上；数据贴图第 0 行 = numpy 第 0 行。
 * 续 21（回程 B ②）：59.3–60.6 s 出水以后的天（ch2_concept/final30_retb.py：F9 的天做成 3D——云底、井口、喉部、口里的星云、夜空和星；
 * 珠、金丝、两颗星同回程 C），数据 public/ch2final/ret/retb.json + f9t + bead0_c（final30_retb.py export）。
 */
import {GL, Prog, Target, VS_FULL, bindTarget, clear, cvRadius, program, sstep, target} from './glu';
import {qBasis, slerp, nrm} from './cloudframe';
import {Breach} from './breach';

export const RET_T0 = 60.6, RET_T1 = 62.2;                       // r30 续 23: from the cut (回程 B ③), return C proper from 61.0
export const RETB_T0 = 59.28, RETB_T1 = 60.60;                  // r30 续 21: the sky after the breach (final30_retb.py); 续 22: from 59.28 (out of the water)
type V3 = number[];
export interface RetB {
  shapes: Record<string, number[]>; tiles: string[]; tile_per: number[]; t0: number; row_i0: number; cam: number[][]; T0B: number; T1B: number;
  MU: number; CEIL: number; TH_Y: number; RT: number; HC: V3; BEAM: V3; P59: V3; R59: V3; U59: V3; MOON_D: V3; AMR: number; F9_RM: number; F9_RD: number;
  BU: V3; BV: V3; WALL_UB: number; WALL_UD: number; WALL_K: number; NEB_K: number; ang: Record<string, {k: number[]; a: number[]; p: number[]}>;
  stars: number[][]; STAR_SIG: number; STAR_A: V3[];
}
interface M28 {
  AXIS: number[]; YW: number; D0: number; RA: number; KR: number; TCL: number; F: V3; R: V3; U: V3; FPX: number;
  R_BN: number; B_LEAD: number; T_LEAD: number; R_SMALL: number; A02: number; A07: number; P02: V3; P07: V3; R02: number[]; R07: number[]; SNAP: number;
  T_DARK0: number; T_DARK: number; BPX_T: number[]; BPX: number[];
}
export interface RetC {
  shapes: Record<string, number[]>; tiles: number[][]; bead_n: number; bead_R: number;
  T0: number; T1: number; TF10: number; D10: number; EA10: number; EB10: number; LANT: number[]; STREAK_TAU: number;
  NEB_GAMMA: number; ZB_N: number; ZB_STEP: number; STREAK_SIG: number; STREAK_K: number; STREAK_LMIN: number;
  N_TAIL: number; DT_TAIL: number; Z_TAIL: number; MB_N: number; DARK: number[]; EXPO: number;
  FIRE: number[][]; sparks: number[][]; m28: M28; streak: number[][]; PAL: number[][];
}

// ---------------------------------------------------------------- shaders
const HEAD = `#version 300 es
precision highp float;
precision highp int;
uniform vec2 uRes;
out vec4 o;
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 L_(float r, float g, float b) { return pow(vec3(r, g, b) / 255.0, vec3(2.2)); }
// image coords (column, row; row 0 at the top) of this fragment, and a texel of a render target by image coords
ivec2 pix() { return ivec2(int(gl_FragCoord.x), int(uRes.y) - 1 - int(gl_FragCoord.y)); }
vec4 timg(sampler2D t, ivec2 p) { ivec2 n = textureSize(t, 0); return texelFetch(t, ivec2(p.x, n.y - 1 - p.y), 0); }
// cvRound (half to even) of x * 32: cv2.remap's 1/32 grid
float r32(float x) { float q = x * 32.0, r = floor(q + 0.5); if (r - q == 0.5 && mod(r, 2.0) == 1.0) r -= 1.0; return r; }
`;
// data tiles: cv2.remap INTER_LINEAR + BORDER_WRAP (return24.tile_sampler: u = (x / period * N) % N)
const TILE = `
float tsamp(sampler2D t, float N, float P, vec2 xy) {
  vec2 uv = vec2(mod(xy.x / P * N, N), mod(xy.y / P * N, N));
  vec2 q = vec2(r32(uv.x), r32(uv.y)); vec2 i0 = floor(q / 32.0); vec2 fr = (q - i0 * 32.0) / 32.0;
  ivec2 n = textureSize(t, 0);
  ivec2 a = ivec2(mod(i0, vec2(n))), b = ivec2(mod(i0 + 1.0, vec2(n)));
  return mix(mix(texelFetch(t, ivec2(a.x, a.y), 0).r, texelFetch(t, ivec2(b.x, a.y), 0).r, fr.x),
             mix(texelFetch(t, ivec2(a.x, b.y), 0).r, texelFetch(t, ivec2(b.x, b.y), 0).r, fr.x), fr.y);
}
`;
const NEB_FS = HEAD + TILE + `
uniform sampler2D uT0, uT1, uT2, uT3; uniform vec2 uC; uniform float uK, uWisp; uniform vec4 uWl;   // uWl: the wisps' (lo, hi, r0, r1)
void main() {
  float X = gl_FragCoord.x, Y = uRes.y - gl_FragCoord.y;              // (xx + 0.5, yy + 0.5)
  vec2 S = vec2(uC.x + (X - uC.x) / uK, uC.y + (Y - uC.y) / uK);
  float g1 = tsamp(uT0, 1024.0, 1700.0, S), g2 = tsamp(uT1, 1024.0, 620.0, S), g3 = tsamp(uT2, 512.0, 900.0, S);
  float dens = max(0.45 + 0.42 * g1 + 0.18 * g2, 0.0);
  float dust = ss(0.35, 1.2, g3) * 0.75;
  vec3 col = L_(16., 10., 40.) + L_(120., 70., 205.) * (0.16 * pow(dens, 1.6)) + L_(215., 95., 185.) * (0.10 * pow(max(dens - 0.75, 0.0), 1.5))
           + L_(70., 95., 215.) * (0.05 * max(0.55 - dens, 0.0));
  col = col * (1.0 - dust);
  float r = sqrt((X - uC.x) * (X - uC.x) + (Y - uC.y) * (Y - uC.y));
  float wm = ss(uWl.x, uWl.y, tsamp(uT3, 512.0, 700.0, S)) * ss(uWl.z, uWl.w, r) * uWisp;
  col = col * (1.0 - 0.7 * wm) + L_(205., 182., 238.) * (0.24 * wm);
  o = vec4(col, 1.0);
}`;
// return24.zoom_blur: the mean of N copies, copy i read at c + (p - c) / (1 - step i) (cv2.warpAffine's inverse map), BORDER_REFLECT
const ZOOM_FS = HEAD + `
uniform sampler2D uSrc; uniform vec2 uC; uniform float uSc[32]; uniform int uN;
int refl(int i, int n) { if (i < 0) i = -i - 1; if (i >= n) i = 2 * n - 1 - i; return clamp(i, 0, n - 1); }
vec4 sampR(vec2 xy) {
  ivec2 n = textureSize(uSrc, 0);
  vec2 q = vec2(r32(xy.x), r32(xy.y)); vec2 i0 = floor(q / 32.0); vec2 fr = (q - i0 * 32.0) / 32.0;
  int x0 = refl(int(i0.x), n.x), x1 = refl(int(i0.x) + 1, n.x), y0 = refl(int(i0.y), n.y), y1 = refl(int(i0.y) + 1, n.y);
  return mix(mix(timg(uSrc, ivec2(x0, y0)), timg(uSrc, ivec2(x1, y0)), fr.x), mix(timg(uSrc, ivec2(x0, y1)), timg(uSrc, ivec2(x1, y1)), fr.x), fr.y);
}
void main() {
  vec2 p = vec2(pix());
  vec4 acc = vec4(0.0);
  for (int i = 0; i < 32; i++) { if (i >= uN) break; acc += sampR(uC + (p - uC) / uSc[i]); }
  o = vec4((acc / float(uN)).rgb, 1.0);
}`;
// instanced boxes (image px): box, two parameter vec4s, a colour
const INST_VS = `#version 300 es
precision highp float;
layout(location = 0) in vec4 aBox; layout(location = 1) in vec4 aP; layout(location = 2) in vec4 aQ; layout(location = 3) in vec4 aCol;
layout(location = 4) in float aV;                 // per-vertex (divisor 0): keeps instanced draws valid where one is required
uniform vec2 uRes;
flat out vec4 vP; flat out vec4 vQ; flat out vec4 vCol;
void main() {
  vec2 c = vec2((gl_VertexID & 1) == 1 ? aBox.z : aBox.x, (gl_VertexID & 2) == 2 ? aBox.w : aBox.y);
  gl_Position = vec4(c.x / uRes.x * 2.0 - 1.0, 1.0 - c.y / uRes.y * 2.0, aV * 0.0, 1.0);
  vP = aP; vQ = aQ; vCol = aCol;
}`;
const INST_HEAD = HEAD + `flat in vec4 vP; flat in vec4 vQ; flat in vec4 vCol;
`;
// final30_ret.streaks_draw: a soft line, a -> b, (1 - 0.85 tt) A
const STREAK_FS = INST_HEAD + `
void main() {
  float X = gl_FragCoord.x, Y = uRes.y - gl_FragCoord.y;
  float dx = vP.z - vP.x, dy = vP.w - vP.y, L2 = dx * dx + dy * dy;
  float tt = clamp(((X - vP.x) * dx + (Y - vP.y) * dy) / max(L2, 1e-9), 0.0, 1.0);
  float ex = X - (vP.x + tt * dx), ey = Y - (vP.y + tt * dy);
  float val = exp(-(ex * ex + ey * ey) / (2.0 * vQ.y * vQ.y)) * (1.0 - 0.85 * tt) * vQ.x;
  o = vec4(vCol.rgb * val, 0.0);
}`;
// core.add_gauss / return24.blob: exp(-d^2 / 2 sig^2) * col
const GAUSS_FS = INST_HEAD + `
void main() {
  float X = gl_FragCoord.x, Y = uRes.y - gl_FragCoord.y;
  float g = exp(-((X - vP.x) * (X - vP.x) + (Y - vP.y) * (Y - vP.y)) / (2.0 * vP.z * vP.z));
  o = vec4(vCol.rgb * g, 0.0);
}`;
// final30_ret.line_mask: clip(hw + 0.5 - dist, 0, 1) * amp into channel R (thread) or G (tail), MAX blended
const MASK_FS = INST_HEAD + `
void main() {
  float X = gl_FragCoord.x, Y = uRes.y - gl_FragCoord.y;
  float dx = vP.z - vP.x, dy = vP.w - vP.y, L2 = dx * dx + dy * dy;
  float tt = clamp(((X - vP.x) * dx + (Y - vP.y) * dy) / max(L2, 1e-9), 0.0, 1.0);
  float d = length(vec2(X - (vP.x + tt * dx), Y - (vP.y + tt * dy)));
  float cov = clamp(vQ.x + 0.5 - d, 0.0, 1.0) * vQ.y;
  o = vQ.z < 0.5 ? vec4(cov, 0.0, 0.0, 0.0) : vec4(0.0, cov, 0.0, 0.0);
}`;
// final30_ret.window_draw (full size): out = inside * cov, a = dark * (1 - cov); blended dst * a + out
const WIN_COMMON = `
uniform vec2 uC; uniform float uEA, uEB;
void geo(float X, float Y, out float ex, out float ey, out float re) { ex = (X - uC.x) / uEA; ey = (Y - uC.y) / uEB; re = sqrt(ex * ex + ey * ey); }
float covAt(float re) { return clamp((1.0 - re) * min(uEA, uEB) / 2.4 + 0.5, 0.0, 1.0); }
`;
const WIN_FS = HEAD + TILE + WIN_COMMON + `
uniform sampler2D uT4; uniform float uSK, uFk; uniform vec3 uLant; uniform vec4 uFire[7]; uniform vec4 uSp[16]; uniform int uNsp;
vec3 disc(float X, float Y, float bx, float by, float rr, vec3 col, float a, float soft, float ring) {
  float d = sqrt((X - bx) * (X - bx) + (Y - by) * (Y - by));
  float m = clamp((rr - d) / soft + 0.5, 0.0, 1.0);
  float q = (d - rr * 0.90) / (rr * 0.10);
  float rim = exp(-(q * q)) * m;
  return col * (a * (m + ring * rim));
}
void main() {
  float X = gl_FragCoord.x, Y = uRes.y - gl_FragCoord.y, ex, ey, re;
  geo(X, Y, ex, ey, re);
  float dark = (1.0 - 0.95 * exp(-max(re - 1.07, 0.0) / 0.24)) * (1.0 - 0.97 * ss(1.10, 1.06, re));
  float cov = covAt(re);
  vec3 inside = vec3(0.0);
  if (cov > 0.0) {
    float fl = tsamp(uT4, 256.0, 600.0, vec2(uC.x + (X - uC.x) / uSK, uC.y + (Y - uC.y) / uSK));
    float yb = ss(-0.35, 1.05, ey), y2 = ss(0.45, 1.0, ey);
    inside = L_(34., 16., 13.) + L_(255., 118., 40.) * (0.36 * (yb * yb) * uFk) + L_(255., 168., 76.) * (0.16 * (y2 * y2) * uFk);
    inside = inside + L_(255., 160., 70.) * (0.22 * uFk * exp(-(ex * ex / 0.20 + (ey - 1.0) * (ey - 1.0) / 0.10)));
    inside = inside * (0.90 + 0.10 * fl);
    for (int k = 0; k < 7; k++) inside += disc(X, Y, uFire[k].x, uFire[k].y, uFire[k].z, L_(255., 150., 58.), uFire[k].w, 3.5 * uSK, 0.15);
    for (int k = 0; k < 16; k++) { if (k >= uNsp) break; inside += disc(X, Y, uSp[k].x, uSp[k].y, uSp[k].z, L_(255., 196., 110.), uSp[k].w, 1.4 * uSK, 0.6); }
    inside += disc(X, Y, uLant.x, uLant.y, uLant.z, L_(255., 238., 206.), 1.05, 2.2 * uSK, 0.25);
    float rc = clamp(re, 0.0, 1.0);
    inside = inside * (0.72 + 0.28 * (1.0 - rc * rc * rc * rc));
  }
  o = vec4(inside * cov, dark * (1.0 - cov));
}`;
// the window's share of the emission layer: half(cov * 0.035 * yb) * L(255, 150, 70)
const WINEM_FS = HEAD + WIN_COMMON + `
void main() {
  ivec2 p = pix(); float s = 0.0;
  for (int k = 0; k < 4; k++) {
    float X = float(2 * p.x + (k & 1)) + 0.5, Y = float(2 * p.y + (k >> 1)) + 0.5, ex, ey, re;
    geo(X, Y, ex, ey, re);
    s += covAt(re) * 0.035 * ss(-0.35, 1.05, ey);
  }
  o = vec4(L_(255., 150., 70.) * (s * 0.25), 0.0);
}`;
// return24.amber_bead: a dark edge, the bead (premultiplied), blended dst * a + out
const AMBER_FS = HEAD + `
uniform vec4 uB;   // x, y, rr, vis
void main() {
  float X = gl_FragCoord.x, Y = uRes.y - gl_FragCoord.y, x = uB.x, y = uB.y, rr = uB.z;
  float d2 = sqrt((X - x) * (X - x) + (Y - y) * (Y - y));
  float cov0 = clamp(rr - d2 + 0.5, 0.0, 1.0), edge = (clamp(rr + 1.6 - d2 + 0.5, 0.0, 1.0) - cov0) * uB.w, cov = cov0 * uB.w;
  float sh = clamp(sqrt((X - x + rr * 0.35) * (X - x + rr * 0.35) + (Y - y + rr * 0.4) * (Y - y + rr * 0.4)) / rr, 0.0, 1.0);
  vec3 col = L_(255., 214., 140.) * (2.6 - 1.4 * sh) * L_(255., 170., 70.);
  o = vec4(col * cov, (1.0 - 0.6 * edge) * (1.0 - cov));
}`;
// cv2.GaussianBlur (reflect-101): R channel at sigma uSig.x (radius uRad.x), G at uSig.y (uRad.y)
const BLUR2_FS = HEAD + `
uniform sampler2D uSrc; uniform ivec2 uDir; uniform vec2 uSig; uniform ivec2 uRad;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy), n = textureSize(uSrc, 0); int R = max(uRad.x, uRad.y);
  float sr = 0.0, sg = 0.0, wr = 0.0, wg = 0.0;
  for (int k = -R; k <= R; k++) {
    ivec2 q = p + uDir * k;
    if (q.x < 0) q.x = -q.x; if (q.y < 0) q.y = -q.y;
    if (q.x >= n.x) q.x = 2 * n.x - 2 - q.x; if (q.y >= n.y) q.y = 2 * n.y - 2 - q.y;
    vec4 v = texelFetch(uSrc, clamp(q, ivec2(0), n - 1), 0); float kk = float(k * k);
    if (abs(k) <= uRad.x) { float w = exp(-kk / (2.0 * uSig.x * uSig.x)); sr += w * v.r; wr += w; }
    if (abs(k) <= uRad.y) { float w = exp(-kk / (2.0 * uSig.y * uSig.y)); sg += w * v.g; wg += w; }
  }
  o = vec4(sr / wr, sg / wg, 0.0, 0.0);
}`;
const BLUR_FS = HEAD + `
uniform sampler2D uSrc; uniform ivec2 uDir; uniform int uR; uniform float uSig;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy), n = textureSize(uSrc, 0);
  vec4 s = vec4(0.0); float ws = 0.0;
  for (int k = -uR; k <= uR; k++) {
    float w = exp(-float(k * k) / (2.0 * uSig * uSig)); ws += w;
    ivec2 q = p + uDir * k;
    if (q.x < 0) q.x = -q.x; if (q.y < 0) q.y = -q.y;
    if (q.x >= n.x) q.x = 2 * n.x - 2 - q.x; if (q.y >= n.y) q.y = 2 * n.y - 2 - q.y;
    s += w * texelFetch(uSrc, clamp(q, ivec2(0), n - 1), 0);
  }
  o = s / ws;
}`;
// the threads and tails into the image: tailB * L(255,176,80) * 0.42 + thr * GOLD_T + thrB * L(255,170,70) * 0.9
const COMB_FS = HEAD + `
uniform sampler2D uMask, uBl; uniform vec3 uGold;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy); vec4 m = texelFetch(uMask, p, 0), b = texelFetch(uBl, p, 0);
  o = vec4(L_(255., 176., 80.) * (b.g * 0.42) + uGold * m.r + L_(255., 170., 70.) * (b.r * 0.9), 0.0);
}`;
// ... and into the emission layer: half(tailB) * L(255,170,70) * 0.35 + half(thr) * L(255,180,80) * 0.5
const COMBEM_FS = HEAD + `
uniform sampler2D uMask, uBl;
void main() {
  ivec2 p = pix(); float tb = 0.0, th = 0.0;
  for (int k = 0; k < 4; k++) { ivec2 q = ivec2(2 * p.x + (k & 1), 2 * p.y + (k >> 1)); tb += timg(uBl, q).g; th += timg(uMask, q).r; }
  o = vec4(L_(255., 170., 70.) * (tb * 0.25 * 0.35) + L_(255., 180., 80.) * (th * 0.25 * 0.5), 0.0);
}`;
// the bead: final30_ret.area_resize of the R = 88 sprite to m px, placed at (x0, y0)
const AREA = `
uniform sampler2D uBc, uBa, uBe, uBc0; uniform ivec2 uO; uniform int uM, uNs; uniform float uVis, uTxt;   // uBc0, uTxt: r30 续 21 (the name lights up)
void areaW(int i, out int p0, out int p1, out float a, out float b, out float s) {
  s = float(uNs) / float(uM); a = float(i) * s; b = float(i + 1) * s; p0 = int(floor(a)); p1 = min(uNs, int(ceil(b)));
}
// (c.rgb, a) or e.rgb at output pixel (row i, col j)
vec4 beadAt(int i, int j, bool em) {
  int r0, r1, c0, c1; float ra, rb, ca, cb, s;
  areaW(i, r0, r1, ra, rb, s); areaW(j, c0, c1, ca, cb, s);
  float wsr = 0.0; for (int p = r0; p < r1; p++) wsr += max(0.0, min(rb, float(p) + 1.0) - max(ra, float(p)));
  float wsc = 0.0; for (int q = c0; q < c1; q++) wsc += max(0.0, min(cb, float(q) + 1.0) - max(ca, float(q)));
  vec4 acc = vec4(0.0);
  for (int p = r0; p < r1; p++) {
    float wr = max(0.0, min(rb, float(p) + 1.0) - max(ra, float(p))) / wsr;
    vec4 row = vec4(0.0);
    for (int q = c0; q < c1; q++) {
      float wc = max(0.0, min(cb, float(q) + 1.0) - max(ca, float(q))) / wsc;
      vec3 cc = texelFetch(uBc, ivec2(q, p), 0).rgb;
      if (!em && uTxt < 1.0) { vec3 c0 = texelFetch(uBc0, ivec2(q, p), 0).rgb; cc = c0 * (1.0 - uTxt) + cc * uTxt; }
      row += wc * (em ? vec4(texelFetch(uBe, ivec2(q, p), 0).rgb * (uTxt < 1.0 ? uTxt : 1.0), 0.0) : vec4(cc, texelFetch(uBa, ivec2(q, p), 0).r));
    }
    acc += wr * row;
  }
  return acc * uVis;
}
`;
const BEAD_FS = HEAD + AREA + `
void main() { ivec2 p = pix(); o = beadAt(p.y - uO.y, p.x - uO.x, false); }`;
const BEADEM_FS = HEAD + AREA + `
uniform ivec4 uBox;   // xa, ya, xb, yb (full size)
void main() {
  ivec2 p = pix(); vec3 s = vec3(0.0);
  for (int k = 0; k < 4; k++) {
    ivec2 q = ivec2(2 * p.x + (k & 1), 2 * p.y + (k >> 1));
    if (q.x >= uBox.x && q.x < uBox.z && q.y >= uBox.y && q.y < uBox.w) s += beadAt(q.y - uO.y, q.x - uO.x, true).rgb;
  }
  o = vec4(s * 0.25, 0.0);
}`;
const ACC_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform float uK; out vec4 o;
void main() { vec4 c = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0); o = (any(isnan(c)) || any(isinf(c)) ? vec4(0.0) : c) * uK; }`;
// return24.finish, step 1 (half size): src = em + max(half(img) - 0.9, 0) * 0.4
const SRC_FS = HEAD + `
uniform sampler2D uImg, uEm;
void main() {
  ivec2 p = pix(); vec3 s = vec3(0.0);
  for (int k = 0; k < 4; k++) s += timg(uImg, ivec2(2 * p.x + (k & 1), 2 * p.y + (k >> 1))).rgb;
  o = vec4(timg(uEm, p).rgb + max(s * 0.25 - 0.9, 0.0) * 0.4, 0.0);
}`;
const ADDW_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform float uW; out vec4 o;
void main() { o = uW * texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0); }`;
// return24.finish, step 2: img + resize(bl + em * 0.6) (cv2 INTER_LINEAR x2), x / (1 + 0.2x), gamma, vignette, grain; the fade
const FINAL_FS = HEAD + `
uniform sampler2D uImg, uEm, uBl; uniform float uGrain, uSeed, uFade; uniform vec3 uDark;
float h21(vec2 p) { p = fract(p * vec2(443.897, 441.423)); p += dot(p, p.yx + 19.19); return fract((p.x + p.y) * p.x); }
vec3 half6(ivec2 q) { return timg(uBl, q).rgb + timg(uEm, q).rgb * 0.6; }
void tap(float f, int n, out int a, out int b, out float w) { float s0 = floor(f); w = f - s0; a = int(s0); b = a + 1;
  if (a < 0) { a = 0; b = 0; w = 0.0; } if (a >= n - 1) { a = n - 1; b = n - 1; w = 0.0; } }
void main() {
  ivec2 p = pix(); ivec2 n2 = textureSize(uBl, 0);
  int x0, x1, y0, y1; float wx, wy;
  tap((float(p.x) + 0.5) * 0.5 - 0.5, n2.x, x0, x1, wx); tap((float(p.y) + 0.5) * 0.5 - 0.5, n2.y, y0, y1, wy);
  vec3 r0 = half6(ivec2(x0, y0)) * (1.0 - wx) + half6(ivec2(x1, y0)) * wx, r1 = half6(ivec2(x0, y1)) * (1.0 - wx) + half6(ivec2(x1, y1)) * wx;
  vec3 img = timg(uImg, p).rgb + (r0 * (1.0 - wy) + r1 * wy);
  vec3 x = max(img, 0.0); x = x / (1.0 + 0.2 * x);
  vec3 disp = pow(clamp(x, 0.0, 1.0), vec3(1.0 / 2.2));
  float cx = (float(p.x) - uRes.x * 0.5) / (uRes.x * 0.5), cy = (float(p.y) - uRes.y * 0.5) / (uRes.y * 0.5);
  float rr = cx * cx * 0.55 + cy * cy * 0.45;
  disp = disp * (1.0 - 0.22 * pow(clamp(rr, 0.0, 1.6), 1.4));
  if (uGrain > 0.0) {
    float u1 = max(h21(gl_FragCoord.xy + uSeed * 17.31), 1e-6), u2 = h21(gl_FragCoord.yx * 1.37 + uSeed * 9.13);
    disp += sqrt(-2.0 * log(u1)) * cos(6.283185307 * u2) * uGrain * (0.5 + 0.5 * disp);
  }
  disp = disp * (1.0 - uFade) + uDark * uFade;
  o = vec4(clamp(disp, 0.0, 1.0), 1.0);
}`;

// ---------------------------------------------------------------- r30 续 21: the sky after the breach (final30_retb.sky), one pass
const SKY_FS = HEAD + `
uniform sampler2D uT9;                                   // 7 tiles of 512 x 512 stacked: big, big_gx, big_gy, det, gas, gas2, fine
uniform vec3 uCamF, uCamR, uCamU, uP5, uPH, uP59H, uR9, uU9, uB, uMoon, uBU, uBV;
uniform float uFoc, uCH, uMU, uTHY, uHCY, uRT2, uRM, uRD, uAMR, uCA, uSA, uUB, uUD, uMU06, uMU12, uWK, uNK; uniform int uBelow;
uniform vec3 uAng[34]; uniform ivec3 uAngO; uniform ivec3 uAngN;      // (k, a / norm, phase): nh, nc, ne
const float PI = 3.141592653589793;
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
float powp(float x, float y) { return x <= 0.0 ? 0.0 : pow(x, y); }
float bil(int layer, float u, float v) {
  float x0 = floor(u), y0 = floor(v), fx = u - x0, fy = v - y0;
  int ix = ((int(x0) % 512) + 512) % 512, iy = ((int(y0) % 512) + 512) % 512, ix1 = (ix + 1) % 512, iy1 = (iy + 1) % 512, o_ = layer * 512;
  float a = texelFetch(uT9, ivec2(ix, o_ + iy), 0).r, b = texelFetch(uT9, ivec2(ix1, o_ + iy), 0).r;
  float c = texelFetch(uT9, ivec2(ix, o_ + iy1), 0).r, d = texelFetch(uT9, ivec2(ix1, o_ + iy1), 0).r;
  return (a * (1.0 - fx) + b * fx) * (1.0 - fy) + (c * (1.0 - fx) + d * fx) * fy;
}
float ts(int layer, float per, float x, float y) { return bil(layer, x / per * 512.0, y / per * 512.0); }
float ang(int which, float a) {
  int o_ = uAngO[which], n = uAngN[which]; float s = 0.0;
  for (int i = 0; i < 34; i++) { if (i >= n) break; vec3 c = uAng[o_ + i]; s = s + c.y * sin(c.x * a + c.z); }
  return s;
}
void main() {
  float X = gl_FragCoord.x, Y = uRes.y - gl_FragCoord.y;              // (x + 0.5, y + 0.5)
  float dx = (X - uRes.x * 0.5) / uFoc, dy = -(Y - uRes.y * 0.5) / uFoc;
  vec3 d = uCamF + dx * uCamR + dy * uCamU; d = d / sqrt(dot(d, d));
  float dyc = d.y;
  float za = atan2p(sqrt(max(1.0 - dyc * dyc, 0.0)), dyc), zad = za * float(180.0 / PI);
  float azF = atan2p(dot(d, uU9), dot(d, uR9));
  float nm0 = cos(azF - uAMR) * 0.5 + 0.5, nearm = nm0 * nm0 * nm0;
  float cm = clamp(dot(d, uMoon), -1.0, 1.0), gam = atan2p(sqrt(max(1.0 - cm * cm, 0.0)), cm) * float(180.0 / PI);
  vec3 clear = L_(30., 38., 82.) * (0.8 + 0.6 * ss(72.0, 90.0, zad)) + L_(210., 210., 228.) * (0.22 * exp(-gam / 8.0) + 0.05 * exp(-gam / 26.0))
             + L_(120., 150., 205.) * (0.10 * ss(78.0, 88.5, zad) * (0.6 + 0.4 * nearm));
  bool hit = dyc > 1e-5 && uBelow == 1;
  float sd = hit ? uCH / max(dyc, 1e-5) : 0.0;
  vec3 rel = uP5 + d * sd;
  float Px = dot(rel, uR9) * uMU, Py = dot(rel, uU9) * uMU;
  vec3 vH = uPH + d * sd;
  float al = dot(vH, uB); vec3 perp = vH - al * uB;
  float dm = sqrt(dot(perp, perp)) * uMU;
  float am_ = atan2p(dot(vH, uU9), dot(vH, uR9));
  float rim_r = uRM * (1.0 + 0.035 * ang(0, am_));
  float out_r = uRD * (0.80 + 0.26 * clamp(0.5 + 0.5 * ang(1, am_), 0.0, 1.0) + 0.07 * ang(2, am_));
  float bx = Px * 0.8, by = Py * 0.8;
  float bv = ts(0, 320.0, bx, by), bgx = ts(1, 320.0, bx, by), bgy = ts(2, 320.0, bx, by), dv = ts(3, 140.0, bx, by), fn = ts(6, 36.0, Px, Py);
  float near = ss(300.0, 60.0, sd * uMU);
  float v = clamp(0.5 + 0.34 * bv + 0.10 * near * fn, 0.0, 1.0);
  float billow = 1.0 - clamp(abs(dv + 0.5 * near * fn), 0.0, 1.5) / 1.5;
  float side = clamp((bgx * uCA + bgy * uSA) * 25.0, -1.0, 1.0);
  float thr = -0.25 + 1.25 * ss(out_r - 85.0, out_r + 10.0, dm);
  float pq = sqrt(Px * Px + Py * Py) / 170.0, pond = exp(-(pq * pq));
  float moonside = ss(out_r - 90.0, out_r, dm);
  float cov = ss(thr - 0.10, thr + 0.10, v), ge = (v - thr) / 0.12, gapedge = exp(-(ge * ge));
  float bright = (0.35 + 0.30 * v + 0.12 * side * v) * (1.0 - 0.30 * gapedge) * (0.82 + 0.25 * billow) * (1.0 - 0.45 * ss(out_r - 150.0, out_r, dm));
  float rq = (dm - rim_r) / 22.0;
  vec3 cloud = L_(92., 100., 148.) * bright + L_(205., 212., 232.) * (0.06 * nearm * moonside * (0.5 + 0.5 * billow))
             + L_(58., 150., 160.) * (0.20 * pond * (0.6 + 0.4 * v)) + L_(190., 140., 240.) * (0.10 * exp(-(rq * rq)) * (0.7 + 0.3 * billow));
  float din = 1.0 - ss(out_r, out_r + 40.0, dm);
  float v2 = clamp(0.5 + 0.34 * ts(0, 320.0, Px * 1.7 + 410.0, Py * 1.7 - 230.0), 0.0, 1.0);
  float thr2 = 0.72 + 0.45 * ss(out_r, 2.0 * out_r, dm);
  cov = (cov * din + ss(thr2 - 0.07, thr2 + 0.07, v2) * (1.0 - din) * 0.70) * (hit ? 1.0 : 0.0);
  float ew = max(1.5, 1.2 * sd * uMU / uFoc);
  float mw = uBelow == 1 ? (hit ? ss(0.0, 1.0, (rim_r + ew - dm) / (2.0 * ew)) : 0.0) : 1.0;
  // the throat
  vec3 O = uBelow == 1 ? uP5 + d * sd : uP5;
  vec3 OH = O + uP59H;
  vec3 wp = OH - dot(OH, uB) * uB, dp = d - dot(d, uB) * uB;
  float qa = dot(dp, dp), qb = 2.0 * dot(wp, dp), qc = dot(wp, wp) - uRT2;
  float s2 = (-qb + sqrt(max(qb * qb - 4.0 * qa * qc, 0.0))) / (2.0 * max(qa, 1e-9));
  vec3 Q = OH + d * s2;
  float hy = Q.y + uHCY;
  bool wall = hy < uTHY;
  float fw = clamp(1.0 - hy / uTHY, 0.0, 1.0);
  float phi = atan2p(dot(Q, uBV), dot(Q, uBU)), hq = dot(Q, uB);
  float wv = ts(0, 320.0, phi * uUB, hq * uMU06), wd = ts(3, 140.0, phi * uUD, hq * uMU12);
  float wbill = 1.0 - clamp(abs(wd), 0.0, 1.5) / 1.5;
  vec3 wall_col = L_(200., 140., 240.) * ((0.36 - 0.26 * fw) * (0.70 + 0.45 * wbill) * (0.85 + 0.3 * clamp(0.5 + 0.34 * wv, 0.0, 1.0)) * uWK);
  float tz = tan(min(za, float(89.0 * PI / 180.0))), cxm = 100.0 * tz * cos(azF), cym = 100.0 * tz * sin(azF);
  float g1 = ts(4, 260.0, cxm * 3.0, cym * 3.0), g2 = ts(5, 110.0, cxm * 3.0, cym * 3.0), gq = max(g2 - 0.3, 0.0);
  vec3 neb = (L_(34., 20., 84.) + L_(150., 90., 225.) * (0.20 * powp(max(g1 + 0.2, 0.0), 1.5)) + L_(225., 110., 190.) * (0.10 * gq * gq)) * uNK;
  vec3 thc = wall ? wall_col : neb;
  vec3 col = clear * (1.0 - cov) + cloud * cov;
  col = col * (1.0 - mw) + thc * mw;
  float vis = (1.0 - cov) * (1.0 - mw) + mw * (wall ? 0.0 : 1.0);
  o = vec4(col, vis);
}`;
// img = sky + stars * vis (final30_retb.frame_hdr)
const COMBSKY_FS = HEAD + `
uniform sampler2D uSky, uStar;
void main() { ivec2 q = ivec2(gl_FragCoord.xy); vec4 s = texelFetch(uSky, q, 0); o = vec4(s.rgb + texelFetch(uStar, q, 0).rgb * s.a, 1.0); }`;

// r30 续 23: d (1 - w) + #EEF3FF w, clipped (final30_ret.finish_c)
const WHITE_FS = HEAD + `
uniform sampler2D uSrc; uniform float uW;
void main() { vec3 d = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).rgb; o = vec4(clamp(d * (1.0 - uW) + vec3(238.0, 243.0, 255.0) / 255.0 * uW, 0.0, 1.0), 1.0); }`;

// ---------------------------------------------------------------- helpers
async function fetchBin(url: string): Promise<ArrayBuffer> {
  const r = await fetch(url);
  const ds = r.body!.pipeThrough(new DecompressionStream('gzip'));
  return await new Response(ds).arrayBuffer();
}
/** Python's round(): half to even */
const rhe = (x: number) => { const f = Math.floor(x), d = x - f; return d > 0.5 ? f + 1 : d < 0.5 ? f : f % 2 === 0 ? f : f + 1; };
const lin = (r: number, g: number, b: number) => [r, g, b].map((v) => Math.pow(v / 255, 2.2));
const dot = (a: V3, b: V3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
interface Cam {pos: V3; f: V3; r: V3; u: V3; F: number; W: number; H: number}
const INST = 16;                                   // floats per instance: box 4, P 4, Q 4, colour 4

export class RetFrame {
  gl: GL; C: RetC; W: number; H: number; M: M28;
  tiles: WebGLTexture[] = []; bc!: WebGLTexture; ba!: WebGLTexture; be!: WebGLTexture;
  B: RetB | null = null; t9: WebGLTexture | null = null; bc0!: WebGLTexture; skyT!: Target; starT!: Target;     // r30 续 21: the sky after the breach
  dispT!: Target;                                                    // r30 续 23: the display image under the white
  breach: Breach | null = null;                                      // r30 续 22: the crossing's wet lens
  P: Record<string, Prog> = {}; vao: WebGLVertexArrayObject; ivao: WebGLVertexArrayObject; ibuf: WebGLBuffer;
  nebT: Target; imgT: Target; emT: Target; maskT: Target; mtmp: Target; mblT: Target; accI: Target; accE: Target; srcT: Target; h1: Target; h2: Target; blT: Target;
  private constructor(gl: GL, W: number, H: number, C: RetC, bufs: Record<string, ArrayBuffer>, B: RetB | null) {
    this.gl = gl; this.W = W; this.H = H; this.C = C; this.M = C.m28; this.B = B;
    gl.getExtension('EXT_color_buffer_float'); gl.getExtension('EXT_float_blend'); gl.getExtension('OES_texture_float_linear');   // glu.target is LINEAR-filtered: incomplete (reads black) without it
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    const tex = (w: number, h: number, c: number, data: Float32Array) => {
      const t = gl.createTexture()!;
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texImage2D(gl.TEXTURE_2D, 0, [gl.R32F, gl.RG32F, gl.RGB32F, gl.RGBA32F][c - 1], w, h, 0, [gl.RED, gl.RG, gl.RGB, gl.RGBA][c - 1], gl.FLOAT, data);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
      return t;
    };
    for (let i = 0; i < 5; i++) { const [h, w] = C.shapes['tile' + i]; this.tiles.push(tex(w, h, 1, new Float32Array(bufs['tile' + i]))); }
    const n = C.bead_n;
    this.bc = tex(n, n, 3, new Float32Array(bufs.bead_c)); this.ba = tex(n, n, 1, new Float32Array(bufs.bead_a)); this.be = tex(n, n, 3, new Float32Array(bufs.bead_e));
    this.bc0 = this.bc;
    if (B) {
      const [th, tw] = B.shapes.f9t; this.t9 = tex(tw, th, 1, new Float32Array(bufs.f9t));
      this.bc0 = tex(n, n, 3, new Float32Array(bufs.bead0_c));
    }
    const mk = (name: string, vs: string, fs: string) => { this.P[name] = program(gl, vs, fs, 'ret ' + name); };
    mk('neb', VS_FULL, NEB_FS); mk('zoom', VS_FULL, ZOOM_FS); mk('streak', INST_VS, STREAK_FS); mk('gauss', INST_VS, GAUSS_FS); mk('mask', INST_VS, MASK_FS);
    mk('win', VS_FULL, WIN_FS); mk('winem', VS_FULL, WINEM_FS); mk('amber', VS_FULL, AMBER_FS); mk('blur2', VS_FULL, BLUR2_FS); mk('blur', VS_FULL, BLUR_FS);
    mk('comb', VS_FULL, COMB_FS); mk('combem', VS_FULL, COMBEM_FS); mk('bead', VS_FULL, BEAD_FS); mk('beadem', VS_FULL, BEADEM_FS);
    mk('acc', VS_FULL, ACC_FS); mk('src', VS_FULL, SRC_FS); mk('addw', VS_FULL, ADDW_FS); mk('final', VS_FULL, FINAL_FS);
    if (B) { mk('sky', VS_FULL, SKY_FS); mk('combsky', VS_FULL, COMBSKY_FS); }
    this.vao = gl.createVertexArray()!;
    this.ivao = gl.createVertexArray()!; this.ibuf = gl.createBuffer()!;
    gl.bindVertexArray(this.ivao); gl.bindBuffer(gl.ARRAY_BUFFER, this.ibuf);
    for (let a = 0; a < 4; a++) { gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 4, gl.FLOAT, false, INST * 4, a * 16); gl.vertexAttribDivisor(a, 1); }
    const vb = gl.createBuffer()!; gl.bindBuffer(gl.ARRAY_BUFFER, vb); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 1, 2, 3]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(4); gl.vertexAttribPointer(4, 1, gl.FLOAT, false, 4, 0); gl.vertexAttribDivisor(4, 0);
    gl.bindVertexArray(null);
    const W2 = W >> 1, H2 = H >> 1;
    this.nebT = target(gl, W, H); this.imgT = target(gl, W, H); this.emT = target(gl, W2, H2);
    this.maskT = target(gl, W, H); this.mtmp = target(gl, W, H); this.mblT = target(gl, W, H);
    this.accI = target(gl, W, H); this.accE = target(gl, W2, H2);
    this.srcT = target(gl, W2, H2); this.h1 = target(gl, W2, H2); this.h2 = target(gl, W2, H2); this.blT = target(gl, W2, H2);
    if (B) { this.skyT = target(gl, W, H); this.starT = target(gl, W, H); }
    this.dispT = target(gl, W, H); mk('white', VS_FULL, WHITE_FS);
  }
  static async load(gl: GL, W: number, H: number, file: (p: string) => string): Promise<RetFrame> {
    const C = (await fetch(file('ch2final/ret/ret.json')).then((r) => r.json())) as RetC;
    const names = ['tile0', 'tile1', 'tile2', 'tile3', 'tile4', 'bead_c', 'bead_a', 'bead_e'];
    const arr = await Promise.all(names.map((nm) => fetchBin(file('ch2final/ret/' + nm + '.bin.gz'))));
    const bufs: Record<string, ArrayBuffer> = {}; names.forEach((nm, i) => (bufs[nm] = arr[i]));
    let B: RetB | null = null;                       // r30 续 21 (final30_retb.py export)
    const rb = await fetch(file('ch2final/ret/retb.json'));
    if (rb.ok) {
      B = (await rb.json()) as RetB;
      const [f9t, bead0] = await Promise.all([fetchBin(file('ch2final/ret/f9t.bin.gz')), fetchBin(file('ch2final/ret/bead0_c.bin.gz'))]);
      bufs.f9t = f9t; bufs.bead0_c = bead0;
    }
    return new RetFrame(gl, W, H, C, bufs, B);
  }

  // ---------------------------------------------------------------- m28's nebula leg (closed forms) and final30_ret's time functions
  private D(t: number) { const M = this.M, x = Math.max(t - M.TCL, 0); return M.D0 * Math.exp(-(M.RA * x + 0.5 * M.KR * x * x)); }
  private camPos(t: number): V3 { const M = this.M; return [M.AXIS[0], M.YW - this.D(t), M.AXIS[1]]; }
  private cam(t: number): Cam { const M = this.M; return {pos: this.camPos(t), f: M.F, r: M.R, u: M.U, F: (M.FPX * this.H) / 1080, W: this.W, H: this.H}; }
  private beadPx(t: number) {
    const M = this.M;
    if (t < M.T_LEAD) return 88.0;
    const T = M.BPX_T, Y = M.BPX.map(Math.log);
    if (t >= T[T.length - 1]) return Math.exp(Y[Y.length - 1]);
    let i = 0; while (i < T.length - 2 && t >= T[i + 1]) i++;
    return Math.exp(Y[i] + ((t - T[i]) / (T[i + 1] - T[i])) * (Y[i + 1] - Y[i]));
  }
  private beadPos(t: number): V3 { const M = this.M, b = (M.B_LEAD * 88.0) / this.beadPx(t), c = this.camPos(t); return [0, 1, 2].map((i) => c[i] + b * M.F[i]); }
  private star(t: number, which: number): [V3, number] {
    const M = this.M, P = which === 2 ? M.P02 : M.P07, [a0, a1] = which === 2 ? M.R02 : M.R07, ang = which === 2 ? M.A02 : M.A07;
    const u = Math.min(1, Math.max(0, (t - a0) / (a1 - a0))), g = u * u * (3 - 2 * u);
    if (t < a0) return [P, u];
    const c0 = this.camPos(a0), ct = this.camPos(t), bp = this.beadPos(t), rr = M.R_BN + M.R_SMALL * 1.1;
    const att = [0, 1, 2].map((i) => bp[i] + rr * (Math.cos(ang) * M.R[i] + Math.sin(ang) * M.U[i]));
    const rel = [0, 1, 2].map((i) => (P[i] - c0[i]) * (1 - g) + (att[i] - ct[i]) * g);
    const taut = sstep(a0, a0 + M.SNAP, t);
    return [[0, 1, 2].map((i) => (1 - taut) * P[i] + taut * (ct[i] + rel[i])), u];
  }
  private px(c: Cam, P: V3): number[] {
    const d = [P[0] - c.pos[0], P[1] - c.pos[1], P[2] - c.pos[2]], z = dot(d, c.f);
    return [c.W / 2 + (c.F * dot(d, c.r)) / z, c.H / 2 - (c.F * dot(d, c.u)) / z, z];
  }
  private scale(t: number) { return this.C.D10 / this.D(t); }
  private rate(t: number) { const M = this.M; return M.RA + M.KR * (Math.max(t, M.TCL) - M.TCL); }

  // ---------------------------------------------------------------- drawing helpers
  private use(name: string, tgt: Target) {
    const gl = this.gl, p = this.P[name];
    bindTarget(gl, tgt); gl.useProgram(p.p); gl.uniform2f(p.u('uRes'), tgt.w, tgt.h);
    return p;
  }
  private tex(p: Prog, unit: number, name: string, t: WebGLTexture) {
    const gl = this.gl; gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(p.u(name), unit);
  }
  private full() { const gl = this.gl; gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3); }
  private inst(data: number[]) {
    const gl = this.gl, n = data.length / INST;
    if (n <= 0) return;
    gl.bindVertexArray(this.ivao); gl.bindBuffer(gl.ARRAY_BUFFER, this.ibuf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.DYNAMIC_DRAW);
    gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, n);
    gl.bindVertexArray(null);
  }
  private blend(mode: 'add' | 'max' | 'over' | 'mul' | null) {
    const gl = this.gl;
    if (!mode) { gl.disable(gl.BLEND); return; }
    gl.enable(gl.BLEND);
    if (mode === 'add') { gl.blendEquation(gl.FUNC_ADD); gl.blendFunc(gl.ONE, gl.ONE); }
    else if (mode === 'max') { gl.blendEquation(gl.MAX); gl.blendFunc(gl.ONE, gl.ONE); }
    else if (mode === 'over') { gl.blendEquation(gl.FUNC_ADD); gl.blendFuncSeparate(gl.ONE, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE); }
    else { gl.blendEquation(gl.FUNC_ADD); gl.blendFuncSeparate(gl.ONE, gl.SRC_ALPHA, gl.ZERO, gl.ONE); }   // dst * src.a + src
  }
  /** core.add_gauss (full size; r = int(4 sig + 2)) or return24.blob into the half-size layer (sig / 2, >= 0.35; r = int(4 s + 3)) */
  private gauss(out: number[], tw: number, th: number, x: number, y: number, sig: number, col: number[], amp: number, half: boolean) {
    let cx = x, cy = y, s = sig, r: number;
    if (half) { cx = x / 2; cy = y / 2; s = Math.max(0.35, sig / 2); r = Math.trunc(s * 4 + 3); } else r = Math.trunc(sig * 4 + 2);
    const x0 = Math.max(0, Math.trunc(cx - r)), x1 = Math.min(tw, Math.trunc(cx + r + 1)), y0 = Math.max(0, Math.trunc(cy - r)), y1 = Math.min(th, Math.trunc(cy + r + 1));
    if (x0 >= x1 || y0 >= y1) return;
    out.push(x0, y0, x1, y1, cx, cy, s, 0, 0, 0, 0, 0, col[0] * amp, col[1] * amp, col[2] * amp, 0);
  }
  /** final30_ret.line_mask's segments (channel 0: thread, 1: tail) */
  private seg(out: number[], ax: number, ay: number, bx: number, by: number, hw: number, amp: number, ch: number) {
    const {W, H} = this;
    const x0 = Math.max(0, Math.floor(Math.min(ax, bx) - hw - 2)), x1 = Math.min(W, Math.ceil(Math.max(ax, bx) + hw + 2));
    const y0 = Math.max(0, Math.floor(Math.min(ay, by) - hw - 2)), y1 = Math.min(H, Math.ceil(Math.max(ay, by) + hw + 2));
    if (x0 >= x1 || y0 >= y1) return;
    out.push(x0, y0, x1, y1, ax, ay, bx, by, hw, amp, ch, 0, 0, 0, 0, 0);
  }
  private starF10(G: number[], x: number, y: number, col: number[], amp: number, spikes: number, ang: number, core: number, halo: number) {
    const {W, H} = this;
    this.gauss(G, W, H, x, y, core, col, amp * 6.0, false); this.gauss(G, W, H, x, y, halo, col, amp * 0.5, false);
    if (spikes > 0) for (let k = 0; k < 4; k++) {
      const a = ((ang + 90 * k) * Math.PI) / 180;
      for (let i = 1; i < 40; i++) { const t_ = i / 40; this.gauss(G, W, H, x + Math.cos(a) * spikes * t_, y - Math.sin(a) * spikes * t_, 0.9, col, amp * 1.6 * (1 - t_) ** 2, false); }
    }
  }

  // ---------------------------------------------------------------- one sub-frame: imgT, emT
  private sub(t: number) {
    if (this.B && t < this.B.T1B) { this.subEarth(Math.max(t, this.B.T0B - 0.05)); return; }
    const gl = this.gl, C = this.C, M = this.M, {W, H} = this, k = W / 1920, CX = 960 * k, CY = 540 * k, W2 = W >> 1, H2 = H >> 1;
    const s = this.scale(t), c = this.cam(t);
    // 1. the nebula, 2. its radial blur
    let p = this.use('neb', this.nebT);
    for (let i = 0; i < 4; i++) this.tex(p, i, 'uT' + i, this.tiles[i]);
    gl.uniform2f(p.u('uC'), CX, CY); gl.uniform1f(p.u('uK'), Math.pow(s, C.NEB_GAMMA)); gl.uniform1f(p.u('uWisp'), 1 - sstep(61.45, 61.75, t));
    {
      const u = sstep(M.TCL, 61.0, t);                               // r30 续 23: final30_ret.wisp_par
      if (t >= 61.0) gl.uniform4f(p.u('uWl'), -0.1, 0.9, 640.0, 1060.0); else gl.uniform4f(p.u('uWl'), -0.9 + 0.8 * u, 0.1 + 0.8 * u, -200.0 + 840.0 * u, 200.0 + 860.0 * u);
    }
    this.blend(null); this.full();
    const step = (C.ZB_STEP * this.rate(t)) / this.rate(C.TF10), sc = new Float32Array(32);
    for (let i = 0; i < C.ZB_N; i++) sc[i] = 1 - step * i;
    p = this.use('zoom', this.imgT); this.tex(p, 0, 'uSrc', this.nebT.tex);
    gl.uniform2f(p.u('uC'), CX, CY); gl.uniform1fv(p.u('uSc'), sc); gl.uniform1i(p.u('uN'), C.ZB_N); this.full();
    clear(gl, this.emT);
    // 3. near stars streaking past
    const fade = (t < 61.0 ? sstep(M.TCL + 0.02, M.TCL + 0.15, t) : 1.0) * (1 - sstep(61.85, 62.05, t));   // r30 续 23: on after the cut
    if (fade > 0) {
      const c0 = this.camPos(Math.max(t - C.STREAK_TAU, M.TCL)), vel = [0, 1, 2].map((i) => c.pos[i] - c0[i]);
      const sg = C.STREAK_SIG * k, pad = 3.5 * sg + 1, S: number[] = [];
      for (const st of C.streak) {
        const a3 = [st[0] - c.pos[0], st[1] - c.pos[1], st[2] - c.pos[2]], za = dot(a3, c.f);
        if (za <= 0.02) continue;
        const e3 = [a3[0] + vel[0], a3[1] + vel[1], a3[2] + vel[2]], ze = dot(e3, c.f);
        if (ze <= 0.02) continue;
        const d = Math.hypot(a3[0], a3[1], a3[2]);
        const I = st[3] * Math.min(Math.max(1.6 / (0.6 + d * d * 0.08), 0.0), 1.0);
        const ax = W / 2 + (c.F * dot(a3, c.r)) / za, ay = H / 2 - (c.F * dot(a3, c.u)) / za, bx = W / 2 + (c.F * dot(e3, c.r)) / ze, by = H / 2 - (c.F * dot(e3, c.u)) / ze;
        if (Math.max(ax, bx) < -pad || Math.min(ax, bx) > W + pad || Math.max(ay, by) < -pad || Math.min(ay, by) > H + pad) continue;
        const x0 = Math.max(0, Math.floor(Math.min(ax, bx) - pad)), x1 = Math.min(W, Math.ceil(Math.max(ax, bx) + pad));
        const y0 = Math.max(0, Math.floor(Math.min(ay, by) - pad)), y1 = Math.min(H, Math.ceil(Math.max(ay, by) + pad));
        if (x0 >= x1 || y0 >= y1) continue;
        const L = Math.hypot(bx - ax, by - ay), A = (I * C.STREAK_K * fade * k) / Math.max(L, C.STREAK_LMIN * k), col = C.PAL[st[4]];
        S.push(x0, y0, x1, y1, ax, ay, bx, by, A, sg, 0, 0, col[0], col[1], col[2], 0);
      }
      p = this.use('streak', this.imgT); this.blend('add'); this.inst(S);
    }
    // 4. the eye window
    const EA = C.EA10 * s * k, EB = C.EB10 * s * k, fk = 1.0 + 0.05 * Math.sin(t * 17.0) + 0.04 * Math.sin(t * 29.0 + 1.3);
    const lx = CX + C.LANT[0] * EA, ly = CY + C.LANT[1] * EB, LR = 0.2 * EA;
    const fire = new Float32Array(28), sp = new Float32Array(64);
    C.FIRE.forEach(([bx, by, rr, a], i) => fire.set([CX + bx * EA, CY + by * EB, rr * EA, a * 1.1 * fk], i * 4));
    C.sparks.forEach(([bx, by, rr, a, v, i], j) => {
      const x = bx + 0.06 * (Math.sin(3.0 * t + i) - Math.sin(3.0 * C.TF10 + i)), y = by - v * (t - C.TF10);
      sp.set([CX + x * EA, CY + y * EB, rr * s * k, a], j * 4);
    });
    p = this.use('win', this.imgT); this.tex(p, 0, 'uT4', this.tiles[4]);
    gl.uniform2f(p.u('uC'), CX, CY); gl.uniform1f(p.u('uEA'), EA); gl.uniform1f(p.u('uEB'), EB); gl.uniform1f(p.u('uSK'), s * k); gl.uniform1f(p.u('uFk'), fk);
    gl.uniform3f(p.u('uLant'), lx, ly, LR); gl.uniform4fv(p.u('uFire'), fire); gl.uniform4fv(p.u('uSp'), sp); gl.uniform1i(p.u('uNsp'), C.sparks.length);
    this.blend('mul'); this.full();
    p = this.use('winem', this.emT); gl.uniform2f(p.u('uC'), CX, CY); gl.uniform1f(p.u('uEA'), EA); gl.uniform1f(p.u('uEB'), EB); this.blend('add'); this.full();
    let G: number[] = [], E: number[] = [];
    this.gauss(E, W2, H2, lx, ly, LR * 0.55, lin(255, 220, 170), 0.55, true);
    this.gauss(G, W, H, lx, ly, 6.0 * s * k, lin(255, 250, 232), 1.6, false);
    p = this.use('gauss', this.imgT); this.blend('add'); this.inst(G);
    p = this.use('gauss', this.emT); this.inst(E);
    // 5. #02 / #07: masks (thread, tail), then each star's bead or star, then the blurred masks into the image and the emission
    const vis = 1 - sstep(62.08, 62.12, t), Rb = this.beadPx(t) * k;
    if (vis > 0) {
      clear(gl, this.maskT);
      const MK: number[] = [];
      for (const which of [2, 7]) {
        const [a0] = which === 2 ? M.R02 : M.R07, [P, u] = this.star(t, which), [x, y, z] = this.px(c, P);
        if (z <= 0.02) continue;
        {                                                 // the thread (r30 续 23: before the reeling too)
          const vx = x - CX, vy = y - CY, L = Math.hypot(vx, vy);
          if (L > Rb) this.seg(MK, CX + (vx / L) * Rb * 0.92, CY + (vy / L) * Rb * 0.92, x, y, 1.0 * k, vis, 0);
        }
        // the previz's tail: past places while reeled, seen from here (runs of consecutive samples)
        let run: number[][] = [];
        const flush = () => {
          for (let i = 0; i + 1 < run.length; i++) {
            const [ax, ay, j] = run[i], [bx, by] = run[i + 1];
            this.seg(MK, ax, ay, bx, by, ((11 - (9 * j) / C.N_TAIL) * k) / 2, 0.8 * (1 - j / C.N_TAIL) ** 1.8 * vis, 1);
          }
          run = [];
        };
        for (let j = 0; j < C.N_TAIL; j++) {
          const tq = t - j * C.DT_TAIL, [Pq, uq] = this.star(tq, which);
          let ok = tq > a0 && uq < 0.999;
          if (ok) { const [xq, yq, zq] = this.px(c, Pq); ok = zq > C.Z_TAIL; if (ok) run.push([xq, yq, j]); }
          if (!ok) flush();
        }
        flush();
        if (u >= 1.0) {                                   // hanging on the bead: return24.amber_bead
          const rr = (M.R_SMALL * c.F) / z;
          const x0 = Math.max(0, Math.floor(x - rr - 3)), x1 = Math.min(W, Math.ceil(x + rr + 3)), y0 = Math.max(0, Math.floor(y - rr - 3)), y1 = Math.min(H, Math.ceil(y + rr + 3));
          if (x0 < x1 && y0 < y1) {
            p = this.use('amber', this.imgT); gl.uniform4f(p.u('uB'), x, y, rr, vis);
            gl.enable(gl.SCISSOR_TEST); gl.scissor(x0, H - y1, x1 - x0, y1 - y0); this.blend('mul'); this.full(); gl.disable(gl.SCISSOR_TEST);
            G = []; E = [];
            this.gauss(G, W, H, x - rr * 0.35, y - rr * 0.38, rr * 0.18, lin(255, 250, 235), 2.0 * vis, false);
            this.gauss(E, W2, H2, x, y, rr * 1.6, lin(255, 170, 70), 0.5 * vis, true); this.gauss(E, W2, H2, x, y, rr * 4.0, lin(255, 160, 60), 0.1 * vis, true);
            p = this.use('gauss', this.imgT); this.blend('add'); this.inst(G); p = this.use('gauss', this.emT); this.inst(E);
          }
        } else {                                          // still reeled: F10's star (return24.star_sprite) and its glow
          const sz = 1.0 - 0.6 * u; G = []; E = [];
          this.starF10(G, x, y, lin(255, 190, 96), 0.85 * vis, 30 * k * sz, 8, 1.6 * k, 6.0 * k * sz);
          this.gauss(E, W2, H2, x, y, 10 * k * sz, lin(255, 170, 70), 0.6 * vis, true);
          p = this.use('gauss', this.imgT); this.blend('add'); this.inst(G); p = this.use('gauss', this.emT); this.inst(E);
        }
      }
      p = this.use('mask', this.maskT); this.blend('max'); this.inst(MK); this.blend(null);
      const sgT = 3.0 * k, sgL = 3.2 * k;
      p = this.use('blur2', this.mtmp); this.tex(p, 0, 'uSrc', this.maskT.tex);
      gl.uniform2i(p.u('uDir'), 1, 0); gl.uniform2f(p.u('uSig'), sgT, sgL); gl.uniform2i(p.u('uRad'), cvRadius(sgT), cvRadius(sgL)); this.full();
      p = this.use('blur2', this.mblT); this.tex(p, 0, 'uSrc', this.mtmp.tex);
      gl.uniform2i(p.u('uDir'), 0, 1); gl.uniform2f(p.u('uSig'), sgT, sgL); gl.uniform2i(p.u('uRad'), cvRadius(sgT), cvRadius(sgL)); this.full();
      const gold = lin(255, 196, 96).map((v) => v * 1.9);
      p = this.use('comb', this.imgT); this.tex(p, 0, 'uMask', this.maskT.tex); this.tex(p, 1, 'uBl', this.mblT.tex); gl.uniform3fv(p.u('uGold'), gold);
      this.blend('add'); this.full();
      p = this.use('combem', this.emT); this.tex(p, 0, 'uMask', this.maskT.tex); this.tex(p, 1, 'uBl', this.mblT.tex); this.full();
      // 6. the answer bead (area-resized sprite) and its glow
      this.drawBead(Rb, vis, 1.0);
    }
    this.blend(null);
  }
  /** the answer bead at the centre: the R = 88 sprite area-resized to R px (final30_ret.bead_draw); txt < 1: its name still lighting up
   *  (final30_retb.bead_draw2: the sprites without / with it mixed) */
  private drawBead(R: number, vis: number, txt: number) {
    const gl = this.gl, C = this.C, {W, H} = this, k = W / 1920, CX = 960 * k, CY = 540 * k, W2 = W >> 1, H2 = H >> 1;
    const n = C.bead_n, m = Math.max(2, rhe((n * R) / C.bead_R));
    const x0 = rhe(CX - m / 2), y0 = rhe(CY - m / 2), xa = Math.max(0, x0), ya = Math.max(0, y0), xb = Math.min(W, x0 + m), yb = Math.min(H, y0 + m);
    if (xa < xb && ya < yb) {
      let p = this.use('bead', this.imgT);
      this.tex(p, 0, 'uBc', this.bc); this.tex(p, 1, 'uBa', this.ba); this.tex(p, 2, 'uBe', this.be); this.tex(p, 3, 'uBc0', this.bc0);
      gl.uniform2i(p.u('uO'), x0, y0); gl.uniform1i(p.u('uM'), m); gl.uniform1i(p.u('uNs'), n); gl.uniform1f(p.u('uVis'), vis); gl.uniform1f(p.u('uTxt'), txt);
      gl.enable(gl.SCISSOR_TEST); gl.scissor(xa, H - yb, xb - xa, yb - ya); this.blend('over'); this.full();
      p = this.use('beadem', this.emT);
      this.tex(p, 0, 'uBc', this.bc); this.tex(p, 1, 'uBa', this.ba); this.tex(p, 2, 'uBe', this.be); this.tex(p, 3, 'uBc0', this.bc0);
      gl.uniform2i(p.u('uO'), x0, y0); gl.uniform1i(p.u('uM'), m); gl.uniform1i(p.u('uNs'), n); gl.uniform1f(p.u('uVis'), vis); gl.uniform1f(p.u('uTxt'), txt);
      gl.uniform4i(p.u('uBox'), xa, ya, xb, yb);
      const ha = xa >> 1, hb = Math.min(W2, (xb + 1) >> 1), va = ya >> 1, vb = Math.min(H2, (yb + 1) >> 1);
      gl.scissor(ha, H2 - vb, hb - ha, vb - va); this.blend('add'); this.full(); gl.disable(gl.SCISSOR_TEST);
    }
    const E: number[] = [];
    this.gauss(E, W2, H2, CX, CY, 0.75 * R, lin(255, 176, 84), 0.7 * vis, true); this.gauss(E, W2, H2, CX, CY, 1.5 * R, lin(255, 150, 60), 0.12 * vis, true);
    this.use('gauss', this.emT); this.blend('add'); this.inst(E); this.blend(null);
  }

  // ---------------------------------------------------------------- r30 续 21: the earth leg (final30_retb): the previz's rows, the sky, the stars, the threads
  private camE(t: number): Cam {
    const B = this.B!, f = (t - B.t0) * 60.0, n = B.row_i0 + B.cam.length;
    let i0 = Math.floor(f); i0 = Math.min(Math.max(i0, 0), n - 2); const w = Math.min(Math.max(f - i0, 0), 1);
    const a = B.cam[i0 - B.row_i0], b = B.cam[i0 + 1 - B.row_i0];
    const pos = [0, 1, 2].map((i) => a[i] * (1 - w) + b[i] * w);
    const [r, u, ff] = qBasis(slerp(a.slice(3, 7), b.slice(3, 7), w));
    return {pos, r: nrm(r), u: nrm(u), f: nrm(ff), F: this.H / 2 / Math.tan((a[7] * Math.PI) / 180 / 2), W: this.W, H: this.H};
  }
  private subEarth(t: number) {
    const gl = this.gl, B = this.B!, {W, H} = this, k = W / 1920, CX = 960 * k, CY = 540 * k, W2 = W >> 1, H2 = H >> 1;
    const c = this.camE(t), sub3 = (a: number[], b: number[]) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
    // 1. the sky (rgb, star visibility in a)
    let p = this.use('sky', this.skyT); this.tex(p, 0, 'uT9', this.t9!);
    gl.uniform3fv(p.u('uCamF'), c.f); gl.uniform3fv(p.u('uCamR'), c.r); gl.uniform3fv(p.u('uCamU'), c.u); gl.uniform1f(p.u('uFoc'), c.F);
    gl.uniform3fv(p.u('uP5'), sub3(c.pos, B.P59)); gl.uniform3fv(p.u('uPH'), sub3(c.pos, B.HC)); gl.uniform3fv(p.u('uP59H'), sub3(B.P59, B.HC));
    gl.uniform3fv(p.u('uR9'), B.R59); gl.uniform3fv(p.u('uU9'), B.U59); gl.uniform3fv(p.u('uB'), B.BEAM); gl.uniform3fv(p.u('uMoon'), B.MOON_D);
    gl.uniform3fv(p.u('uBU'), B.BU); gl.uniform3fv(p.u('uBV'), B.BV);
    gl.uniform1f(p.u('uCH'), B.CEIL - c.pos[1]); gl.uniform1f(p.u('uMU'), B.MU); gl.uniform1f(p.u('uTHY'), B.TH_Y); gl.uniform1f(p.u('uHCY'), B.HC[1] - B.CEIL);
    gl.uniform1f(p.u('uRT2'), B.RT * B.RT); gl.uniform1f(p.u('uRM'), B.F9_RM); gl.uniform1f(p.u('uRD'), B.F9_RD); gl.uniform1f(p.u('uAMR'), B.AMR);
    gl.uniform1f(p.u('uCA'), Math.cos(B.AMR)); gl.uniform1f(p.u('uSA'), Math.sin(B.AMR)); gl.uniform1f(p.u('uUB'), B.WALL_UB); gl.uniform1f(p.u('uUD'), B.WALL_UD);
    gl.uniform1f(p.u('uMU06'), B.MU * 0.6); gl.uniform1f(p.u('uMU12'), B.MU * 1.2); gl.uniform1f(p.u('uWK'), B.WALL_K); gl.uniform1f(p.u('uNK'), B.NEB_K);
    gl.uniform1i(p.u('uBelow'), c.pos[1] < B.CEIL ? 1 : 0);
    const ang = new Float32Array(34 * 3), ao = [0, 0, 0], an = [0, 0, 0]; let o_ = 0;
    ['nh', 'nc', 'ne'].forEach((nm, j) => { const A = B.ang[nm]; ao[j] = o_; an[j] = A.k.length; A.k.forEach((kk, i) => ang.set([kk, A.a[i], A.p[i]], (o_ + i) * 3)); o_ += A.k.length; });
    gl.uniform3fv(p.u('uAng'), ang); gl.uniform3i(p.u('uAngO'), ao[0], ao[1], ao[2]); gl.uniform3i(p.u('uAngN'), an[0], an[1], an[2]);
    this.blend(null); this.full();
    // 2. the stars (final30_retb.stars: add_gauss at the directions in front), 3. img = sky + stars * vis
    clear(gl, this.starT);
    let G: number[] = [], E: number[] = [];
    for (const st of B.stars) {
      const D = [st[0], st[1], st[2]], z = dot(D, c.f);
      if (!(z > 0.05)) continue;
      const x = W / 2 + (c.F * dot(D, c.r)) / z, y = H / 2 - (c.F * dot(D, c.u)) / z;
      if (!(x > -8 && x < W + 8 && y > -8 && y < H + 8)) continue;
      this.gauss(G, W, H, x, y, B.STAR_SIG * k, [st[4], st[5], st[6]], st[3], false);
    }
    p = this.use('gauss', this.starT); this.blend('add'); this.inst(G); this.blend(null);
    p = this.use('combsky', this.imgT); this.tex(p, 0, 'uSky', this.skyT.tex); this.tex(p, 1, 'uStar', this.starT.tex); this.full();
    clear(gl, this.emT);
    // 4. the threads to #02 / #07 and the two stars (as final30_retb.threads_draw)
    const Rb = 88.0 * k, MK: number[] = []; G = []; E = [];
    clear(gl, this.maskT);
    for (const D of B.STAR_A) {
      const z = dot(D, c.f);
      if (z <= 0.02) continue;
      const x = W / 2 + (c.F * dot(D, c.r)) / z, y = H / 2 - (c.F * dot(D, c.u)) / z, vx = x - CX, vy = y - CY, L = Math.hypot(vx, vy);
      if (L > Rb) this.seg(MK, CX + (vx / L) * Rb * 0.92, CY + (vy / L) * Rb * 0.92, x, y, 1.0 * k, 1.0, 0);
      if (x > -40 && x < W + 40 && y > -40 && y < H + 40) {
        this.starF10(G, x, y, lin(255, 190, 96), 0.85, 30 * k, 8, 1.6 * k, 6.0 * k);
        this.gauss(E, W2, H2, x, y, 10 * k, lin(255, 170, 70), 0.6, true);
      }
    }
    p = this.use('gauss', this.imgT); this.blend('add'); this.inst(G); p = this.use('gauss', this.emT); this.inst(E);
    p = this.use('mask', this.maskT); this.blend('max'); this.inst(MK); this.blend(null);
    const sgT = 3.0 * k, sgL = 3.2 * k;
    p = this.use('blur2', this.mtmp); this.tex(p, 0, 'uSrc', this.maskT.tex);
    gl.uniform2i(p.u('uDir'), 1, 0); gl.uniform2f(p.u('uSig'), sgT, sgL); gl.uniform2i(p.u('uRad'), cvRadius(sgT), cvRadius(sgL)); this.full();
    p = this.use('blur2', this.mblT); this.tex(p, 0, 'uSrc', this.mtmp.tex);
    gl.uniform2i(p.u('uDir'), 0, 1); gl.uniform2f(p.u('uSig'), sgT, sgL); gl.uniform2i(p.u('uRad'), cvRadius(sgT), cvRadius(sgL)); this.full();
    p = this.use('comb', this.imgT); this.tex(p, 0, 'uMask', this.maskT.tex); this.tex(p, 1, 'uBl', this.mblT.tex); gl.uniform3fv(p.u('uGold'), lin(255, 196, 96).map((v) => v * 1.9));
    this.blend('add'); this.full();
    p = this.use('combem', this.emT); this.tex(p, 0, 'uMask', this.maskT.tex); this.tex(p, 1, 'uBl', this.mblT.tex); this.full();
    this.blend(null);
    // 5. the bead, its name lighting up 59.2–59.35 s (the previz)
    this.drawBead(Rb, 1.0, sstep(59.2, 59.35, t));
  }

  /** the frame at chapter time t into the canvas */
  render(t: number, grain: boolean, seed: number) {
    const gl = this.gl, C = this.C, {W, H} = this, n = C.MB_N;
    clear(gl, this.accI); clear(gl, this.accE);
    for (let kk = 0; kk < n; kk++) {
      this.sub(t + (2 * kk - (n - 1)) / (n * 240.0));
      for (const [src, dst] of [[this.imgT, this.accI], [this.emT, this.accE]] as [Target, Target][]) {
        const p = this.use('acc', dst); this.tex(p, 0, 'uSrc', src.tex); gl.uniform1f(p.u('uK'), 1 / n);
        this.blend('add'); this.full();
      }
    }
    this.blend(null);
    // return24.finish: the half-size bloom source, four blurs, then the image
    let p = this.use('src', this.srcT); this.tex(p, 0, 'uImg', this.accI.tex); this.tex(p, 1, 'uEm', this.accE.tex); this.full();
    clear(gl, this.blT);
    for (const [sg0, wt] of [[2.0, 0.45], [6.0, 0.3], [18.0, 0.2], [50.0, 0.12]]) {
      const sg = (sg0 * W) / 1920, R = cvRadius(sg);
      p = this.use('blur', this.h1); this.tex(p, 0, 'uSrc', this.srcT.tex); gl.uniform2i(p.u('uDir'), 1, 0); gl.uniform1i(p.u('uR'), R); gl.uniform1f(p.u('uSig'), sg); this.full();
      p = this.use('blur', this.h2); this.tex(p, 0, 'uSrc', this.h1.tex); gl.uniform2i(p.u('uDir'), 0, 1); gl.uniform1i(p.u('uR'), R); gl.uniform1f(p.u('uSig'), sg); this.full();
      p = this.use('addw', this.blT); this.tex(p, 0, 'uSrc', this.h2.tex); gl.uniform1f(p.u('uW'), wt); this.blend('add'); this.full(); this.blend(null);
    }
    const wet = this.breach && this.breach.wetOn(t) ? this.breach : null;
    const ww = sstep(60.55, 60.6, t) * (1 - sstep(60.6, 60.75, t));      // r30 续 23: the white round the cloud cut (final30_ret.white)
    if (wet) bindTarget(gl, wet.dispT); else if (ww > 0) bindTarget(gl, this.dispT); else bindTarget(gl, null, W, H);
    const pf = this.P.final; gl.useProgram(pf.p); gl.uniform2f(pf.u('uRes'), W, H);
    this.tex(pf, 0, 'uImg', this.accI.tex); this.tex(pf, 1, 'uEm', this.accE.tex); this.tex(pf, 2, 'uBl', this.blT.tex);
    gl.uniform1f(pf.u('uGrain'), grain ? 0.01 : 0); gl.uniform1f(pf.u('uSeed'), seed % 997);
    gl.uniform1f(pf.u('uFade'), sstep(this.M.T_DARK0, this.M.T_DARK, t)); gl.uniform3fv(pf.u('uDark'), C.DARK);
    this.full();
    if (wet) wet.wet(wet.dispT, t, null, grain ? 0.010 : 0, seed);   // r30 续 22: the crossing (final30_breach.wet_lens)
    else if (ww > 0) {
      const pw = this.P.white; bindTarget(gl, null, W, H); gl.useProgram(pw.p); gl.uniform2f(pw.u('uRes'), W, H); this.tex(pw, 0, 'uSrc', this.dispT.tex);
      gl.uniform1f(pw.u('uW'), ww); this.full();
    }
    gl.finish();
  }
}
