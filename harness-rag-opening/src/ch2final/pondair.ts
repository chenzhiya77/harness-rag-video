/**
 * 第 30 轮（续 9）· 荷塘空中一段 43.6–49.5 s 的底子（GPU）：final30_pond.AirScene30.render 照搬（air9.AirScene 的光线求交，逐项一样）：
 *   G：每个像素的水面交点、波纹法线（6 级金字塔按足迹三线性 + 大波纹）、反射方向、菲涅耳
 *   倒影：立叶、茎的镜像（实例化方框、深度最近的赢），没打中的是天的反射（sky_full(R, 0, 0.30)）
 *   底：天（0.02° 格子的天：渐变、月晕、星云带、星、月亮、#02 / #07，四个格子双线性）+ 鸣沙山（pondenv.ts 的环境图）+ 远树 + 薄雾；
 *       水 = 倒影 × F + 透 × (1 − F) + 月光碎光（glitter）× 世界里的闪点（sparkle_ws）+ 薄雾
 *   浮叶：每片一个方框，远到近叠（抗锯齿按足迹）
 *   立叶、茎：每个物体两次绘制（颜色带深度测试；a > 0.5 的再写深度），远到近
 * 叠加（荷花、金色轨迹、翠鸟、萤火）和收尾在 pondframe.ts。数据 public/ch2final/pond/（final30_pond.py export）。
 */
import {GL, Prog, VS_FULL, program} from './glu';
import {FTarget, TexHdr, fetchBin, ftarget, loadBins, DuneEnvGPU} from './pondenv';

export type V3 = [number, number, number];
export interface PondData {
  tex: TexHdr[]; YS: number; T0: number; T1: number; row_hz: number; row_i0: number; row_w: number; mb: {n: number; shutter: number};
  floats: number[][]; stand: number[][]; xs: {R: number; rot: number; k: number}; segs: number[][];
  xstem: {P0: number[][]; r: number[]; seed: number}; flowers: number[][];
  trail: {TL: number; TENT: number; dt: number; n: number}; shed: {t: number[]; Q0: number[][]; off: number[][]; sz: number[]; a: number[]};
  ff: {xz: number[][]; y: number[]; a: number[]; ph: number[]; sp: number[]; jit: number[][]; X0: number[]};
  sky: {RES: number; NX: number; NY: number; SIG: number; NCX: number; NCY: number; n: number; s02: number[][]};
  glint: {S0: number; SEED: number}; wave_T: number; wave_big_T: number;
  consts: Record<string, any>; tests: number[];
}
export interface CamP {pos: V3; f: V3; r: V3; u: V3; F: number; W: number; H: number}

const fl = (v: number) => { const s = Number(v).toPrecision(9); return /[.e]/.test(s) ? s : s + '.0'; };
const v3 = (a: number[]) => `vec3(${fl(a[0])}, ${fl(a[1])}, ${fl(a[2])})`;
const TFAR = 1.0e4;

/** the constants and shared GLSL (sky, dune composite, trees, mist, water, leaves, stems) */
function common(D: PondData, dune: DuneEnvGPU) {
  const C = D.consts, K = C.cols as Record<string, number[]>, P = dune.D.params, DC = dune.D.cols;
  const col = (h: string) => v3(K[h]);
  return `#version 300 es
precision highp float; precision highp int;
const float PI = 3.141592653589793, YS = ${fl(D.YS)}, TFAR = ${fl(TFAR)};
const vec3 MOON_AIR = ${v3(C.MOON_AIR)}, MIST_C = ${v3(C.MIST_C)}, MOON_C = ${v3(C.MOON_C)}, LEAF_TOP = ${v3(C.LEAF_TOP)}, LEAF_UND = ${v3(C.LEAF_UND)};
const vec3 VEIN_N = ${v3(C.VEIN_N)}, STEM_C = ${v3(C.STEM_C)}, CYAN = ${v3(C.CYAN)}, GREEN = ${v3(C.GREEN)};
const float SHORE = ${fl(C.SHORE)}, SHORE_D = ${fl(C.SHORE_D)}, MIST_RHO = ${fl(C.MIST_RHO)}, MIST_H = ${fl(C.MIST_H)}, E_MOON = ${fl(C.E_MOON)}, F0W = ${fl(C.F0W)};
const float RES = ${fl(D.sky.RES)}, SIG_STAR = ${fl(D.sky.SIG)}; const int NX = ${D.sky.NX}, NY = ${D.sky.NY}, NCX = ${D.sky.NCX}, NCY = ${D.sky.NCY};
const vec3 S02A = ${v3(D.sky.s02[0])}, S02B = ${v3(D.sky.s02[1])};
const float PSI0 = ${fl(P.psi0)}, DPSI = ${fl(P.dpsi)}, DE = ${fl(P.de)}, K_RIM = ${fl(P.k_rim)}, K_FLAME = ${fl(P.k_flame)}, K_GLOW = ${fl(P.k_glow)}, K_SMOKE = ${fl(P.k_smoke)};
const float PSI_MOON = ${fl(dune.D.PSI_MOON)}, EL_M = ${fl(dune.D.EL_M)}, DPSIF = ${fl(dune.dpsiF)}; const int NP = ${dune.D.nP}, NE = ${dune.D.nE}, NF = ${dune.nF};
const vec3 RIM_C = ${v3(DC.RIM_C)}, FIRE_C = ${v3(DC.FIRE_C)}, FLAME_IN = ${v3(DC.FLAME_IN)}, FLAME_OUT = ${v3(DC.FLAME_OUT)}, SMOKE_C = ${v3(DC.SMOKE_C)};
const vec3 C_2B3966 = ${col('#2B3966')}, C_060A1C = ${col('#060A1C')}, C_A9BEEA = ${col('#A9BEEA')}, C_6E5AB8 = ${col('#6E5AB8')}, C_DCE6FF = ${col('#DCE6FF')};
const vec3 C_FFF4DC = ${col('#FFF4DC')}, C_FFC46B = ${col('#FFC46B')}, C_070C16 = ${col('#070C16')}, C_5A6F8F = ${col('#5A6F8F')}, C_0C2E31 = ${col('#0C2E31')};
const vec3 C_CFE6E0 = ${col('#CFE6E0')}, C_EAF2FF = ${col('#EAF2FF')}, C_9CC79A = ${col('#9CC79A')}, C_B8D86A = ${col('#B8D86A')}, C_DDEBFF = ${col('#DDEBFF')};
const vec3 C_A9C4B0 = ${col('#A9C4B0')}, C_C9DCCB = ${col('#C9DCCB')};
uniform sampler2D uNbf, uStars, uStarCell, uTrees, uTnoise, uEnv, uSkyF, uSmk, uCell, uDots;
uniform sampler2D uWA, uWB;                                // the wave pyramid's 6 levels side by side, the big swell
uniform vec3 uCamP, uCamF, uCamR, uCamU; uniform float uFoc; uniform vec2 uRes; uniform float uZR, uFpDeg, uH0;
uniform vec4 uFire;                                        // the campfire: psi, el, distance, horizontal distance
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 nz3(vec3 v) { return v / max(length(v), 1e-9); }
float HG(float c, float g) { return (1.0 - g * g) / (4.0 * PI * pow(1.0 + g * g - 2.0 * g * c, 1.5)); }
// cvRound (half to even) of x * 32: cv2.remap's 1/32 grid
float r32(float x) { float q = x * 32.0, r = floor(q + 0.5); if (r - q == 0.5 && mod(r, 2.0) == 1.0) r -= 1.0; return r; }
vec4 sampT(sampler2D t, vec2 xy, bool wrap) {
  ivec2 sz = textureSize(t, 0);
  vec2 q = vec2(r32(xy.x), r32(xy.y)); vec2 i0 = floor(q / 32.0); vec2 fr = (q - i0 * 32.0) / 32.0;
  ivec2 a = ivec2(i0), b = a + 1;
  if (wrap) { a = ivec2(mod(vec2(a), vec2(sz))); b = ivec2(mod(vec2(b), vec2(sz))); }
  else { a = clamp(a, ivec2(0), sz - 1); b = clamp(b, ivec2(0), sz - 1); }
  return mix(mix(texelFetch(t, ivec2(a.x, a.y), 0), texelFetch(t, ivec2(b.x, a.y), 0), fr.x),
             mix(texelFetch(t, ivec2(a.x, b.y), 0), texelFetch(t, ivec2(b.x, b.y), 0), fr.x), fr.y);
}
// precise arctangents (the GPU's are ~1e-5 rad off)
float atanp(float z) {                                     // atan(z), any z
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
float asinp(float y) { return atan2p(y, sqrt(max(1.0 - y * y, 0.0))); }
float angDeg(vec3 a, vec3 b) { return degrees(atan2p(length(cross(a, b)), dot(a, b))); }
vec3 rayDir(vec2 fc) {                                     // uw9.cam_rays (row 0 at the top)
  float dx = (floor(fc.x) + 0.5 - uRes.x * 0.5) / uFoc, dy = -((uRes.y - 1.0 - floor(fc.y)) + 0.5 - uRes.y * 0.5) / uFoc;
  return normalize(uCamF + dx * uCamR + dy * uCamU);
}
// ---------------------------------------------------------------- the sky: f8m.sky_window's formula at 0.02-degree lattice texels
float starSum(int ix, int iy) {
  float st = 0.0;
  int cx0 = int(floor(float(ix - 6) / 40.0)), cx1 = int(floor(float(ix + 6) / 40.0));
  int cy0 = max(int(floor(float(iy - 6) / 40.0)), 0), cy1 = min(int(floor(float(iy + 6) / 40.0)), NCY - 1);
  for (int cy = cy0; cy <= cy1; cy++) for (int cxx = cx0; cxx <= cx1; cxx++) {
    int cx = ((cxx % NCX) + NCX) % NCX;
    vec2 sc = texelFetch(uStarCell, ivec2(cx, cy), 0).rg; int s0 = int(sc.x), n = int(sc.y);
    for (int k = 0; k < 16; k++) {
      if (k >= n) break;
      vec4 S = texelFetch(uStars, ivec2(s0 + k, 0), 0);
      int sx = int(S.x), sy = int(S.y); int dxi = ix - sx;
      if (dxi > NX / 2) dxi -= NX; if (dxi < -NX / 2) dxi += NX;
      if (abs(dxi) > 6 || abs(iy - sy) > 6) continue;
      float xy = S.w, yi = floor(xy / 4096.0), xi = xy - 4096.0 * yi;
      float sa = (xi + 0.5) / 4096.0 * 360.0 - 180.0, se = (yi + 0.5) / 1024.0 * 90.0;
      float gx = (float(ix) + 0.5) * RES - 180.0 - sa; gx = mod(gx + 180.0, 360.0) - 180.0;
      float gy = (float(iy) + 0.5) * RES - se;
      st += 0.3248 * S.z * exp(-(gx * gx + gy * gy) / (2.0 * SIG_STAR * SIG_STAR));
    }
  }
  return st;
}
vec3 skyTexel(int ix, int iy) {
  float el = (float(iy) + 0.5) * RES, az = (float(ix) + 0.5) * RES - 180.0, E = radians(el), A = radians(az);
  vec3 d = vec3(cos(E) * sin(A), sin(E), cos(E) * cos(A));
  float ang = angDeg(d, MOON_AIR);
  vec3 c = mix(C_2B3966, C_060A1C, pow(E / (PI / 2.0), 0.55));
  c += C_A9BEEA * (0.30 * exp(-ang / 7.0) + 0.08 * exp(-ang / 28.0));
  float nb = sampT(uNbf, vec2((az + 180.0) / 360.0 * 4096.0 - 0.5, el / 90.0 * 1024.0 - 0.5), false).r;
  float bq = (el - 40.0 - 8.0 * sin(A * 1.5)) / 14.0, band = exp(-bq * bq);
  c += C_6E5AB8 * (0.05 * clamp(0.6 + 0.5 * nb, 0.0, 2.0) * band);
  c += C_DCE6FF * (starSum(ix, iy) * 0.9 * ss(0.0, 6.0, el));
  float md = ss(2.005, 1.895, ang);
  c = c * (1.0 - md) + C_FFF4DC * (22.0 * md * (0.85 + 0.15 * ss(2.0, 0.0, ang)));
  float a2 = angDeg(d, S02A), aq = a2 / (0.22 / uZR); c += C_FFC46B * (40.0 * exp(-aq * aq) + 1.2 * exp(-a2 / (1.2 / uZR)));
  a2 = angDeg(d, S02B); aq = a2 / (0.22 / uZR); c += C_FFC46B * (40.0 * exp(-aq * aq) + 1.2 * exp(-a2 / (1.2 / uZR)));
  return c;
}
vec3 skyAir(vec3 D) {
  float el = degrees(asinp(clamp(D.y, 0.0, 1.0))), az = degrees(atan2p(D.x, D.z));
  float u = (az + 180.0) / RES - 0.5, v = el / RES - 0.5, i0 = floor(u), fx = u - i0, j0 = floor(v), fy = v - j0;
  int ix0 = int(mod(i0, float(NX))), ix1 = int(mod(i0 + 1.0, float(NX))), iy0 = clamp(int(j0), 0, NY - 1), iy1 = clamp(int(j0) + 1, 0, NY - 1);
  return skyTexel(ix0, iy0) * ((1.0 - fx) * (1.0 - fy)) + skyTexel(ix1, iy0) * (fx * (1.0 - fy)) + skyTexel(ix0, iy1) * ((1.0 - fx) * fy) + skyTexel(ix1, iy1) * (fx * fy);
}
// ---------------------------------------------------------------- dune10.DuneEnv.composite
float skyline(float az) {
  float fi = clamp((az - PSI0) / DPSIF, 0.0, float(NF - 1)); int i = min(int(floor(fi)), NF - 2);
  return mix(texelFetch(uSkyF, ivec2(i, 0), 0).r, texelFetch(uSkyF, ivec2(i + 1, 0), 0).r, fi - float(i));
}
vec3 duneComp(vec3 c, float az, float el, float fp, out float al, out float dist) {
  float u = (az - PSI0) / DPSI, v = el / DE;
  float inside = (u > -1.0 && u < float(NP) && el > -1.0) ? 1.0 : 0.0;
  vec4 e = sampT(uEnv, vec2(u, clamp(v, 0.0, float(NE - 1))), false);
  float sk = skyline(az), w = max(fp, 1e-3);
  al = clamp((sk - el) / w + 0.5, 0.0, 1.0) * inside;
  float wq = (az - PSI_MOON) / 9.0, wr = max(0.10, fp), wa = 0.22 + 0.78 * exp(-wq * wq);
  float rim = K_RIM * wa * exp(-max(sk - el, 0.0) / wr) * (0.10 / wr) * al;
  vec3 o = c * (1.0 - al) + e.rgb * al + RIM_C * rim;
  float mx = (az - uFire.x) * PI / 180.0 * uFire.w * -1.0, my = (el - uFire.y) * PI / 180.0 * uFire.z;
  if (abs(mx) < 30.0 && my > -6.0 && my < 30.0) {
    float fpm = fp * PI / 180.0 * uFire.z;
    float sx = sqrt(0.11 * 0.11 + (0.5 * fpm) * (0.5 * fpm)), syc = my > 0.25 ? 0.42 : 0.20, sy = sqrt(syc * syc + (0.5 * fpm) * (0.5 * fpm));
    float I = exp(-(mx / sx) * (mx / sx) - ((my - 0.25) / sy) * ((my - 0.25) / sy)) * (0.11 * 0.3 / (sx * sy));
    float cqx = mx / (sx * 0.6), cqy = (my - 0.18) / (sy * 0.6), core = exp(-cqx * cqx - cqy * cqy) * (0.11 * 0.3 / (sx * sy));
    vec3 fcol = (FLAME_OUT * (18.0 * I) + FLAME_IN * (30.0 * core)) * K_FLAME;
    float rr = length(vec2(mx, my - 0.3));
    vec3 glow = FIRE_C * (K_GLOW * (0.060 * exp(-rr / 2.0) + 0.018 * exp(-rr / 8.0)));
    float yy = max(my, 0.0), cx = 0.05 * pow(yy, 1.45), sw = 0.18 + 0.16 * yy;
    float nzv = sampT(uSmk, vec2(mod(mx * 6.0 + 40.0, 256.0), mod(my * 7.0 + 60.0, 256.0)), false).r;
    float dq = (mx - cx - 0.25 * sw * nzv) / sw, dens = 0.55 * exp(-yy / 7.0) * (1.0 - exp(-yy / 0.4)) * exp(-dq * dq) * (0.75 + 0.35 * nzv);
    dens = clamp(dens, 0.0, 0.7) * (my > 0.0 ? 1.0 : 0.0);
    float dm = abs(az - PSI_MOON) + abs(el - EL_M);
    vec3 lum = vec3(0.2126, 0.7152, 0.0722); float bl = dot(o, lum);
    vec3 scol = (SMOKE_C / dot(SMOKE_C, lum)) * (bl * (1.0 + K_SMOKE * (0.35 + 1.2 * exp(-dm / 4.0)))) + FIRE_C * (0.05 * exp(-yy / 1.2));
    o = o * (1.0 - dens) + scol * dens;
    o = o + fcol + glow;
  }
  dist = e.a;
  return o;
}
// ---------------------------------------------------------------- air9.AirScene.sky_full: sky + dune + the far tree line + mist
float treeEl(float az) {
  float fi = (az + 180.0) / 360.0 * 8192.0 - 0.5; int i = clamp(int(floor(fi)), 0, 8190);
  vec2 a = texelFetch(uTrees, ivec2(i, 0), 0).rg, b = texelFetch(uTrees, ivec2(i + 1, 0), 0).rg;
  if (az <= texelFetch(uTrees, ivec2(0, 0), 0).r) return texelFetch(uTrees, ivec2(0, 0), 0).g;
  if (az >= texelFetch(uTrees, ivec2(8191, 0), 0).r) return texelFetch(uTrees, ivec2(8191, 0), 0).g;
  if (az < a.x) { b = a; a = texelFetch(uTrees, ivec2(i - 1, 0), 0).rg; }
  if (az > b.x) { a = b; b = texelFetch(uTrees, ivec2(i + 2, 0), 0).rg; }
  return a.y + (az - a.x) * (b.y - a.y) / (b.x - a.x);
}
vec3 skyFull(vec3 D, float h0, bool mist, float fp) {
  float y = clamp(D.y, -1.0, 1.0), el = degrees(asinp(y)), az = degrees(atan2p(D.x, D.z));
  vec3 c = skyAir(D);
  float dal, ddist; c = duneComp(c, az, el, fp, dal, ddist);
  float te = treeEl(az), tr = ss(te + 0.05, te - 0.05, el);
  float u = (az + 180.0) / 360.0 * 512.0 * 6.0, v = clamp(el, 0.0, 10.0) / 10.0 * 512.0;
  float tx = sampT(uTnoise, vec2(mod(u, 512.0), v), true).r;
  float crown = ss(te - 0.9, te, el) * (0.5 + 0.5 * pow(clamp(dot(D, MOON_AIR), 0.0, 1.0), 4.0));
  vec3 tc = C_070C16 * (0.55 + 0.12 * tx) + C_5A6F8F * (0.020 * crown * (0.6 + 0.4 * tx));
  c = c * (1.0 - tr) + tc * tr;
  if (mist) {
    float yy = max(y, 0.004);
    float dist = tr > 0.5 ? SHORE_D / max(cos(radians(el)), 0.2) : 1e4;
    if (tr <= 0.5 && dal > 0.5) dist = ddist;
    float tau = MIST_RHO * MIST_H / yy * exp(-h0 / MIST_H) * (1.0 - exp(-min(dist * yy / MIST_H, 60.0)));
    tau += 0.9 * exp(-max(el, 0.0) / 0.6) * ss(1.5, 0.0, el);
    float a = 1.0 - exp(-tau);
    vec3 Lm = MIST_C * (0.085 * (0.40 + 2.2 * HG(dot(D, MOON_AIR), 0.62)));
    c = c * (1.0 - a) + Lm * a;
  }
  return c;
}
// air9.mist_path: the mist over a finite segment (alpha in .a)
vec4 mistPath(vec3 D, float t, float h0) {
  float y = D.y, yy = abs(y) < 1e-4 ? 1e-4 : y;
  float tau = MIST_RHO * MIST_H / yy * exp(-h0 / MIST_H) * (1.0 - exp(-clamp(t * yy / MIST_H, -40.0, 40.0)));
  tau = clamp(tau, 0.0, 8.0);
  return vec4(MIST_C * (0.085 * (0.40 + 2.2 * HG(dot(D, MOON_AIR), 0.62))), 1.0 - exp(-tau));
}
// ---------------------------------------------------------------- the water
uniform float uWT, uWBT;
vec2 wlev(int L, float x, float z) {                       // sampT(level L, wrap) inside the atlas
  int n = 512 >> L, x0 = 1024 - (1024 >> L);
  vec2 xy = vec2(x / uWT * float(n) - 0.5, z / uWT * float(n) - 0.5);
  vec2 q = vec2(r32(xy.x), r32(xy.y)); vec2 i0 = floor(q / 32.0); vec2 fr = (q - i0 * 32.0) / 32.0;
  ivec2 a = ivec2(mod(i0, float(n))), b = ivec2(mod(i0 + 1.0, float(n)));
  vec2 c00 = texelFetch(uWA, ivec2(x0 + a.x, a.y), 0).rg, c10 = texelFetch(uWA, ivec2(x0 + b.x, a.y), 0).rg;
  vec2 c01 = texelFetch(uWA, ivec2(x0 + a.x, b.y), 0).rg, c11 = texelFetch(uWA, ivec2(x0 + b.x, b.y), 0).rg;
  return mix(mix(c00, c10, fr.x), mix(c01, c11, fr.x), fr.y);
}
vec2 waveAt(float x, float z, float fp) {
  float lev = clamp(log2(max(fp, 1e-6) / (uWT / 512.0)), 0.0, 4.999), l0 = floor(lev), fr = lev - l0;
  vec2 o = wlev(int(l0), x, z) * (1.0 - fr) + wlev(int(l0) + 1, x, z) * fr;
  return o + sampT(uWB, vec2(x / uWBT * 512.0 - 0.5, z / uWBT * 512.0 - 0.5), true).rg;
}
// ---------------------------------------------------------------- leaves and stems (air9)
// cupped leaf w = k r^2 / R along n: t (or -1), u, v
vec3 isectPara(vec3 O, vec3 D, vec3 c, vec3 n, vec3 e1, vec3 e2, float R, float k) {
  vec3 oc = O - c; float ou = dot(oc, e1), ov = dot(oc, e2), ow = dot(oc, n), du = dot(D, e1), dv = dot(D, e2), dw = dot(D, n), kk = k / R;
  float a = kk * (du * du + dv * dv), b = 2.0 * kk * (ou * du + ov * dv) - dw, cc = kk * (ou * ou + ov * ov) - ow;
  float disc = b * b - 4.0 * a * cc; bool ok = disc >= 0.0; float sq = sqrt(max(disc, 0.0));
  float q = -0.5 * (b + (b >= 0.0 ? sq : -sq)); q = abs(q) < 1e-12 ? 1e-12 : q;
  float a_ = abs(a) < 1e-12 ? 1e-12 : a;
  float t1 = abs(a) < 1e-9 ? -cc / (abs(b) < 1e-12 ? 1e-12 : b) : q / a_, t2 = cc / q;
  float lo = min(t1, t2), hi = max(t1, t2), best = -1.0;
  if (ok && lo > 1e-4 && length(vec2(ou + lo * du, ov + lo * dv)) / R < 1.12) best = lo;
  else if (ok && hi > 1e-4 && length(vec2(ou + hi * du, ov + hi * dv)) / R < 1.12) best = hi;
  float tt = best > 0.0 ? best : 0.0;
  return vec3(best, ou + tt * du, ov + tt * dv);
}
vec3 shadeStand(int kind, float r, float th, vec3 Nw, vec3 D, float glow) {
  float nv = 19.0;
  float q = abs(mod(th / (2.0 * PI) * nv, 1.0) - 0.5) * 2.0;
  float vq = (1.0 - q) * nv * r * 0.55, vein = exp(-vq * vq / 0.5) * ss(0.04, 0.15, r);
  float q2 = abs(mod(th / (2.0 * PI) * nv * 2.0 + 0.5, 1.0) - 0.5) * 2.0;
  float vq2 = (1.0 - q2) * nv * 2.0 * r * 0.42, vein2 = exp(-vq2 * vq2 / 0.5) * ss(0.40, 0.65, r) * 0.55;
  float vv = max(vein, vein2);
  bool top = dot(D, Nw) < 0.0;
  float NL = dot(Nw, MOON_AIR), back = pow(clamp((dot(D, MOON_AIR) - 0.82) / 0.18, 0.0, 1.0), 1.5);
  vec3 ct = LEAF_TOP * (0.55 + 0.45 * ss(0.0, 0.7, r)) * (0.05 + E_MOON * clamp(NL, 0.0, 1.0) * 0.9);
  ct = ct * (1.0 - 0.4 * vv) + C_9CC79A * (0.02 * ss(0.09, 0.03, r));
  vec3 cu = LEAF_UND * ((0.03 + E_MOON * clamp(-NL, 0.0, 1.0) * 0.6 + 0.02) * (1.0 - 0.25 * vv));
  cu += C_B8D86A * ((0.05 + 0.55 * back) * clamp(NL, 0.0, 1.0) * (1.0 - 0.75 * vv)) * 0.6;
  vec3 c = top ? ct : cu;
  float Re = 1.0 + 0.05 * sin(6.0 * th) + 0.03 * sin(11.0 * th + 1.0), rim = ss(0.90, 0.99, r / Re);
  c += C_DDEBFF * (rim * (0.02 + 0.45 * back));
  if (kind == 1) c += CYAN * ((0.95 * vv + 0.05 + 0.10 * rim) * glow);
  else if (kind == 2) c += GREEN * (0.25 * vv + 0.02);
  else c += VEIN_N * (0.045 * vv * (0.4 + 0.6 * (top ? 1.0 : 0.0)));
  return c;
}
vec3 shadeStem(float seed, int kind, vec3 sN, vec3 D, float along) {
  float NL = clamp(dot(sN, MOON_AIR), 0.0, 1.0), f1 = 1.0 - abs(dot(sN, -D)), fres = f1 * f1 * f1, back = clamp((dot(D, MOON_AIR) - 0.6) / 0.4, 0.0, 1.0);
  vec3 c = STEM_C * (0.04 + E_MOON * NL * 0.8) + C_A9C4B0 * ((0.03 + 0.35 * back) * fres);
  float h = sin(along * 173.0 + seed) * sin(along * 91.0 + sN.x * 7.0);
  c += C_C9DCCB * (0.10 * ss(0.92, 0.99, h) * fres);
  if (kind == 1) c += CYAN * (0.10 + 0.25 * fres);
  return c;
}
// closest approach of the ray (O, D) and the segment pa-pb: t, s, dist; Q out
vec3 raySeg(vec3 O, vec3 D, vec3 pa, vec3 pb, out vec3 Q) {
  vec3 ba = pb - pa, w0 = O - pa; float b = dot(D, ba), c = dot(ba, ba), d = dot(D, w0), e = dot(w0, ba);
  float den = c - b * b; den = abs(den) < 1e-12 ? 1e-12 : den;
  float s = clamp((e - b * d) / den, 0.0, 1.0), t = s * b - d;
  Q = pa + ba * s;
  return vec3(t, s, length(O + D * t - Q));
}
`;
}

const QUAD_VS = `#version 300 es
precision highp float;
layout(location = 0) in vec4 aBox;                        // x0, x1, y0, y1 (image rows from the top)
uniform vec2 uRes;
void main() {
  int c = gl_VertexID % 6; vec2 k = vec2(c == 1 || c == 2 || c == 4 ? 1.0 : 0.0, c == 2 || c == 4 || c == 5 ? 1.0 : 0.0);
  vec2 p = vec2(mix(aBox.x, aBox.y, k.x), uRes.y - mix(aBox.z, aBox.w, k.y));
  gl_Position = vec4(p / uRes * 2.0 - 1.0, 0.0, 1.0);
}`;
// G-buffer: (R.xyz, F) and (tw or -1, P.x, P.z, fpz)
const G_FS = (C: string) => C + `
layout(location = 0) out vec4 o0; layout(location = 1) out vec4 o1;
void main() {
  vec3 D = rayDir(gl_FragCoord.xy); float h0 = uH0;
  bool down = D.y < -1e-5; float tw = down ? h0 / max(-D.y, 1e-5) : 1e30;
  float horiz = tw * sqrt(max(1.0 - D.y * D.y, 0.0));
  if (!(down && horiz < SHORE)) { o0 = vec4(0.0); o1 = vec4(-1.0, 0.0, 0.0, 0.0); return; }
  vec3 P = uCamP + D * tw; float fpz = tw / uFoc / max(-D.y, 1e-3);
  vec2 g = waveAt(P.x, P.z, fpz);
  vec3 n = nz3(vec3(-g.x, 1.0, -g.y));
  float cosi = clamp(-dot(D, n), 1e-3, 1.0);
  vec3 R = D + 2.0 * cosi * n; R.y = max(R.y, 0.003); R = nz3(R);
  float c5 = 1.0 - cosi; o0 = vec4(R, F0W + (1.0 - F0W) * c5 * c5 * c5 * c5 * c5); o1 = vec4(tw, P.x, P.z, fpz);
}`;
// mirrored leaves / stems: the nearest hit's colour (depth = t / TFAR)
const REFL_FS = (C: string) => C + `
uniform sampler2D uG0, uG1;
uniform int uType, uKind; uniform vec3 uPa, uPb, uN, uE1, uE2; uniform vec4 uP;   // leaf: c = uPa, (R, k, -, -); stem: (r, s0, len, seed)
out vec4 o;
void main() {
  ivec2 px = ivec2(gl_FragCoord.xy);
  vec4 g1 = texelFetch(uG1, px, 0); if (g1.x < 0.0) discard;
  vec3 Rr = texelFetch(uG0, px, 0).xyz, O = vec3(g1.y, YS, g1.z), M = vec3(1.0, -1.0, 1.0), Dm = Rr * M, sh = vec3(0.0, 2.0 * YS, 0.0);
  // the hit point O: air9 reflects from Pw = o + D tw (P.y = YS exactly up to rounding): use the exact one
  vec3 D = rayDir(gl_FragCoord.xy); O = uCamP + D * g1.x;
  if (uType == 0) {
    float R = uP.x, k = uP.y;
    vec3 h = isectPara(O, Dm, uPa * M + sh, uN * M, uE1 * M, uE2 * M, R, k);
    if (h.x < 0.0) discard;
    float r = length(h.yz) / R, th = atan2p(h.z, h.y), Re = 1.0 + 0.05 * sin(6.0 * th) + 0.03 * sin(11.0 * th + 1.0);
    if (!(r < Re)) discard;
    float kk = k / R; vec3 Nl = nz3(-2.0 * kk * h.y * uE1 - 2.0 * kk * h.z * uE2 + uN);
    o = vec4(shadeStand(uKind, r, th, Nl, Rr, 0.6), 1.0); gl_FragDepth = h.x / TFAR;
  } else {
    vec3 Q; vec3 h = raySeg(O, Dm, uPa * M + sh, uPb * M + sh, Q);
    if (!(h.z < uP.x && h.x > 0.0)) discard;
    vec3 Qr = Q * M + sh, Ph = (O + Dm * h.x) * M + sh;
    o = vec4(shadeStem(uP.w, uKind, nz3(Ph - Qr), Rr, uP.y + h.y * uP.z), 1.0); gl_FragDepth = h.x / TFAR;
  }
}`;
// sky / water: the base colour (the glints: sparkle_ws)
const BASE_FS = (C: string, S0: number, SEED: number) => C + `
uniform sampler2D uG0, uG1, uRefl; uniform vec3 uLat, uFwd;
layout(location = 0) out vec4 o;
uint pcg(uint v) { v = v * 747796405u + 2891336453u; uint w = ((v >> ((v >> 28u) + 4u)) ^ v) * 277803737u; return (w >> 22u) ^ w; }
float u01(uint h) { return float(h >> 8u) / 16777216.0; }
float sparkle(vec3 P, float fpx, float fpz) {
  float fg = sqrt(fpx * fpz), lam = log2(sqrt(140.0) * fg / ${fl(S0)}), L0 = floor(lam), f = lam - L0, out_ = 0.0;
  float norm = 0.35 / (1.0 / 1.2 + 0.2) / (2.0 * PI * 1.6 * 0.5);
  for (int li = 0; li < 2; li++) {
    float Lk = L0 + float(li), wk = li == 0 ? 1.0 - f : f, s = ${fl(S0)} * exp2(Lk);
    float cx = floor(P.x / s), cz = floor(P.z / s);
    uint hl = pcg(uint(int(Lk) + 64) ^ ${SEED}u); float amp = wk * norm * s * s / (fpx * fpz);
    for (int dx = -1; dx <= 1; dx++) for (int dz = -1; dz <= 1; dz++) {
      uint h1 = pcg(uint(int(cx) + dx) ^ pcg(uint(int(cz) + dz) ^ hl)), h2 = pcg(h1), h3 = pcg(h2);
      float ddx = P.x - (cx + float(dx) + u01(h1)) * s, ddz = P.z - (cz + float(dz) + u01(h2)) * s;
      float v = pow(1.0 - u01(h3), -1.0 / 2.2) - 1.0 + 0.2;
      float dl = (ddx * uLat.x + ddz * uLat.z) / (1.6 * fpx), df = (ddx * uFwd.x + ddz * uFwd.z) / (0.5 * fpz);
      out_ += amp * v * exp(-0.5 * (dl * dl + df * df));
    }
  }
  return out_;
}
float glitter(vec3 D) {
  vec3 V = -D, Hh = nz3(MOON_AIR + V); float sxl = -Hh.x / Hh.y, szl = -Hh.z / Hh.y, sig = 0.085;
  float p = exp(-(sxl * sxl + szl * szl) / (2.0 * sig * sig)), cv = clamp(V.y, 0.02, 1.0);
  float h5 = 1.0 - clamp(dot(Hh, V), 0.0, 1.0), Fh = F0W + (1.0 - F0W) * h5 * h5 * h5 * h5 * h5;
  return Fh * p / (4.0 * cv) * 0.0042 * 22.0 / (2.0 * PI * sig * sig);
}
void main() {
  ivec2 px = ivec2(gl_FragCoord.xy); vec3 D = rayDir(gl_FragCoord.xy);
  vec4 g1 = texelFetch(uG1, px, 0);
  if (g1.x < 0.0) { o = vec4(skyFull(D, uH0, true, uFpDeg), 1.0); return; }
  vec4 g0 = texelFetch(uG0, px, 0); vec4 rf = texelFetch(uRefl, px, 0);
  float tw = g1.x; vec3 P = uCamP + D * tw;
  vec3 refl = rf.a > 0.5 ? rf.rgb : skyFull(g0.xyz, 0.0, true, 0.30);
  vec3 wc = refl * g0.w + C_0C2E31 * 0.05 * (1.0 - g0.w);
  float G = glitter(D), sp = sparkle(P, tw / uFoc, g1.w), horiz = tw * sqrt(max(1.0 - D.y * D.y, 0.0)), far = ss(2.0, 14.0, horiz);
  wc += MOON_C * (G * (0.25 + 2.6 * sp * (1.0 - 0.55 * far) + 0.4 * far));
  vec4 m = mistPath(D, tw, uH0);
  o = vec4(wc * (1.0 - m.a) + m.rgb * m.a, 1.0);
}`;
// floating leaves (instanced boxes, far to near): (cc a, a) over the water, blended ONE, ONE_MINUS_SRC_ALPHA
const FLOAT_VS = `#version 300 es
precision highp float;
layout(location = 0) in vec4 aBox; layout(location = 1) in vec4 aL; layout(location = 2) in float aKind;
uniform vec2 uRes; flat out vec4 vL; flat out int vKind;
void main() {
  int c = gl_VertexID % 6; vec2 k = vec2(c == 1 || c == 2 || c == 4 ? 1.0 : 0.0, c == 2 || c == 4 || c == 5 ? 1.0 : 0.0);
  vec2 p = vec2(mix(aBox.x, aBox.y, k.x), uRes.y - mix(aBox.z, aBox.w, k.y));
  gl_Position = vec4(p / uRes * 2.0 - 1.0, 0.0, 1.0); vL = aL; vKind = int(aKind + 0.5);
}`;
const FLOAT_FS = (C: string) => C + `
uniform sampler2D uG0, uG1; uniform vec3 uLat, uFwd;
flat in vec4 vL; flat in int vKind; out vec4 o;
vec3 shadeFloat(int kind, float r, float th, vec3 P, vec3 D, vec3 Rr, float near) {
  float nv = 21.0, q = abs(mod(th / (2.0 * PI) * nv, 1.0) - 0.5) * 2.0;
  float vq = (1.0 - q) * nv * r * 0.5, vein = exp(-vq * vq / 0.45) * ss(0.03, 0.12, r) * (1.0 - 0.4 * r);
  float cell = sampT(uCell, vec2(P.x * 2.0 / 1.0 * 256.0 - 0.5, P.z * 2.0 / 1.0 * 256.0 - 0.5), true).r;
  vec3 base = LEAF_TOP * ((0.75 + 0.12 * cell) * (0.05 + E_MOON * 0.26 * (0.8 + 0.2 * r))) * (1.0 - 0.35 * vein);
  vec3 sheen = skyFull(Rr, 0.0, false, uFpDeg) * 0.14;
  float rim = ss(0.90, 0.985, r) * (1.0 - ss(0.985, 1.02, r)), back = pow(clamp(dot(D, MOON_AIR), 0.0, 1.0), 6.0);
  vec3 Hh = nz3(MOON_AIR - D); float sxl = -Hh.x / Hh.y, szl = -Hh.z / Hh.y, msh = exp(-(sxl * sxl + szl * szl) / (2.0 * 0.22 * 0.22)) * 0.10;
  vec3 c = base + sheen + MOON_C * msh + C_CFE6E0 * ((0.07 + 0.45 * back) * rim);
  vec3 vc = kind == 1 ? CYAN * 1.1 : (kind == 2 ? GREEN * 0.30 : VEIN_N * 0.10);
  c += vc * (vein * (0.6 + 0.4 * near)) + vc * (kind != 0 ? 0.10 : 0.03);
  float dw = sampT(uDots, vec2((r * cos(th) * 0.5 + 0.5) * 511.0, (r * sin(th) * 0.5 + 0.5) * 511.0), true).r;
  c += C_EAF2FF * (0.35 * dw * dw * near * ss(0.15, 0.3, r));
  return c;
}
void main() {
  ivec2 px = ivec2(gl_FragCoord.xy); vec4 g1 = texelFetch(uG1, px, 0); if (g1.x < 0.0) discard;
  vec3 D = rayDir(gl_FragCoord.xy); float tw = g1.x; vec3 P = uCamP + D * tw;
  float dx = P.x - vL.x, dz = P.z - vL.y, rr = length(vec2(dx, dz)), th = atan2p(dz, dx) - vL.w, R = vL.z;
  float Re = R * (1.0 + 0.035 * sin(7.0 * th) + 0.02 * sin(13.0 * th + 1.3) + 0.012 * sin(23.0 * th));
  float fpx = tw / uFoc, fpz = fpx / max(-D.y, 1e-3);
  float ux = abs((dx * uLat.x + dz * uLat.z) / max(rr, 1e-6)), uz = abs((dx * uFwd.x + dz * uFwd.z) / max(rr, 1e-6));
  float fp = sqrt((fpx * ux) * (fpx * ux) + (fpz * uz) * (fpz * uz)) + 1e-6;
  float a = clamp((Re - rr) / fp + 0.5, 0.0, 1.0);
  if (!(a > 0.002)) discard;
  float rn = clamp(rr / Re, 0.0, 1.05), near = ss(9.0, 2.5, tw);
  vec3 cc = shadeFloat(vKind, rn, th, P, D, texelFetch(uG0, px, 0).xyz, near);
  vec4 m = mistPath(D, tw, uH0); cc = cc * (1.0 - m.a) + m.rgb * m.a;
  o = vec4(cc * a, a);
}`;
// standing leaves / stems: pass 0 colour (depth-tested), pass 1 depth where a > 0.5
const STAND_FS = (C: string) => C + `
uniform int uType, uKind, uPass; uniform vec3 uPa, uPb, uN, uE1, uE2; uniform vec4 uP;
out vec4 o;
void main() {
  vec3 D = rayDir(gl_FragCoord.xy), O = uCamP; float a, t; vec3 cc;
  if (uType == 0) {
    float R = uP.x, k = uP.y;
    vec3 h = isectPara(O, D, uPa, uN, uE1, uE2, R, k);
    if (h.x < 0.0) discard;
    float r = length(h.yz) / R, th = atan2p(h.z, h.y), Re = 1.0 + 0.05 * sin(6.0 * th) + 0.03 * sin(11.0 * th + 1.0), kk = k / R;
    vec3 Nl = nz3(-2.0 * kk * h.y * uE1 - 2.0 * kk * h.z * uE2 + uN);
    float cosv = abs(dot(D, Nl)), fp = h.x / uFoc / max(cosv, 0.12) / R;
    a = clamp((Re - r) / fp + 0.5, 0.0, 1.0); t = h.x;
    if (!(a > 0.002) || (uPass == 1 && !(a > 0.5))) discard;
    if (uPass == 0) cc = shadeStand(uKind, r, th, Nl, D, 1.0);
  } else {
    vec3 Q; vec3 h = raySeg(O, D, uPa, uPb, Q);
    float fpx = max(h.x, 1e-3) / uFoc, r = uP.x; t = h.x;
    a = clamp((r - h.z) / fpx + 0.5, 0.0, 1.0) * (h.x > 0.0 ? 1.0 : 0.0);
    if (!(a > 0.002) || (uPass == 1 && !(a > 0.5))) discard;
    if (uPass == 0) {
      vec3 Pn = O + D * t, off = Pn - Q; off = off - D * dot(off, D);
      float dd = length(off); vec3 side = off / max(dd, 1e-9); float zz = sqrt(clamp(1.0 - (dd / r) * (dd / r), 0.0, 1.0));
      cc = shadeStem(uP.w, uKind, nz3(side * (dd / r) - D * zz), D, uP.y + h.y * uP.z);
    }
  }
  gl_FragDepth = t / TFAR;
  if (uPass == 1) { o = vec4(0.0); return; }
  vec4 m = mistPath(D, t, uH0); cc = cc * (1.0 - m.a) + m.rgb * m.a;
  o = vec4(cc * a, a);
}`;
const DEPTH0_FS = `#version 300 es
precision highp float;
uniform sampler2D uG1; out vec4 o;
void main() { float tw = texelFetch(uG1, ivec2(gl_FragCoord.xy), 0).x; gl_FragDepth = tw < 0.0 ? 1.0 : tw / ${fl(TFAR)}; o = vec4(0.0); }`;

interface Obj {type: 0 | 1; d: number; kind: number; pa: V3; pb: V3; n: V3; e1: V3; e2: V3; P: [number, number, number, number]; lo: V3; hi: V3}
const sub3 = (a: number[], b: number[]): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot3 = (a: number[], b: number[]) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const crs = (a: number[], b: number[]): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const nrm = (a: number[]): V3 => { const l = Math.max(Math.hypot(a[0], a[1], a[2]), 1e-9); return [a[0] / l, a[1] / l, a[2] / l]; };
/** air9.leaf_frame */
function leafFrame(n0: number[], rot: number): [V3, V3, V3] {
  const n = nrm(n0), e1 = nrm(crs(n, [0, 0, 1])), e2 = crs(n, e1), c = Math.cos(rot), s = Math.sin(rot);
  return [n, [c * e1[0] + s * e2[0], c * e1[1] + s * e2[1], c * e1[2] + s * e2[2]], [-s * e1[0] + c * e2[0], -s * e1[1] + c * e2[1], -s * e1[2] + c * e2[2]]];
}
/** core.Cam.project (float32 like numpy) */
export function project(c: CamP, p: number[]): [number, number, number] {
  const F = Math.fround, d = [F(F(p[0]) - F(c.pos[0])), F(F(p[1]) - F(c.pos[1])), F(F(p[2]) - F(c.pos[2]))];
  const dt = (v: number[]) => F(F(F(d[0] * F(v[0])) + F(d[1] * F(v[1]))) + F(d[2] * F(v[2])));
  const z = dt(c.f), x = dt(c.r), y = dt(c.u), zz = Math.abs(z) < 1e-6 ? 1e-6 : z;
  return [c.W / 2 + (c.F * x) / zz, c.H / 2 - (c.F * y) / zz, z];
}
/** uw9.proj_bbox: [x0, x1, y0, y1] or null */
export function projBox(c: CamP, lo: number[], hi: number[], pad: number): [number, number, number, number] | null {
  let x0 = 1e30, x1 = -1e30, y0 = 1e30, y1 = -1e30, behind = 0;
  for (const x of [lo[0], hi[0]]) for (const y of [lo[1], hi[1]]) for (const z of [lo[2], hi[2]]) {
    const [sx, sy, sz] = project(c, [x, y, z]);
    if (sz < 0.05) behind++;
    x0 = Math.min(x0, sx); x1 = Math.max(x1, sx); y0 = Math.min(y0, sy); y1 = Math.max(y1, sy);
  }
  if (behind === 8) return null;
  if (behind > 0) return [0, c.W, 0, c.H];
  const a = Math.trunc(Math.max(0, x0 - pad)), b = Math.trunc(Math.min(c.W, x1 + pad + 1)), e = Math.trunc(Math.max(0, y0 - pad)), f = Math.trunc(Math.min(c.H, y1 + pad + 1));
  return a >= b || e >= f ? null : [a, b, e, f];
}

export class PondAir {
  gl: GL; D: PondData; dune: DuneEnvGPU; tx: Record<string, WebGLTexture>; rows: Float32Array; W: number; H: number;
  pG: Prog; pRefl: Prog; pBase: Prog; pFloat: Prog; pStand: Prog; pDepth0: Prog;
  g0: FTarget; g1: FTarget; gfb: WebGLFramebuffer; refl: FTarget; reflDepth: WebGLTexture; base: FTarget; depth: WebGLTexture; bfb: WebGLFramebuffer;
  vao: WebGLVertexArrayObject; fvao: WebGLVertexArrayObject; fbuf: WebGLBuffer; qvao: WebGLVertexArrayObject; qbuf: WebGLBuffer;
  statics: Obj[];
  private constructor(gl: GL, W: number, H: number, D: PondData, tx: Record<string, WebGLTexture>, rows: Float32Array, dune: DuneEnvGPU) {
    this.gl = gl; this.W = W; this.H = H; this.D = D; this.tx = tx; this.rows = rows; this.dune = dune;
    const C = common(D, dune);
    this.pG = program(gl, VS_FULL, G_FS(C), 'pond G');
    this.pRefl = program(gl, QUAD_VS, REFL_FS(C), 'pond reflections');
    this.pBase = program(gl, VS_FULL, BASE_FS(C, D.glint.S0, D.glint.SEED), 'pond base');
    this.pFloat = program(gl, FLOAT_VS, FLOAT_FS(C), 'pond floating leaves');
    this.pStand = program(gl, QUAD_VS, STAND_FS(C), 'pond standing');
    this.pDepth0 = program(gl, VS_FULL, DEPTH0_FS, 'pond depth init');
    this.vao = gl.createVertexArray()!;
    this.g0 = ftarget(gl, W, H, gl.RGBA32F); this.g1 = ftarget(gl, W, H, gl.RGBA32F);
    this.gfb = gl.createFramebuffer()!; gl.bindFramebuffer(gl.FRAMEBUFFER, this.gfb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.g0.tex, 0);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT1, gl.TEXTURE_2D, this.g1.tex, 0);
    const dtex = () => { const t = gl.createTexture()!; gl.bindTexture(gl.TEXTURE_2D, t); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT32F, W, H);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST); return t; };
    this.refl = ftarget(gl, W, H, gl.RGBA32F); this.reflDepth = dtex();
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.refl.fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, this.reflDepth, 0);
    this.base = ftarget(gl, W, H, gl.RGBA32F); this.depth = dtex();
    this.bfb = gl.createFramebuffer()!; gl.bindFramebuffer(gl.FRAMEBUFFER, this.bfb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.base.tex, 0);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, this.depth, 0);
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw new Error('pond base framebuffer incomplete');
    // floating leaves: one instance = box (4), leaf (4), kind (1)
    this.fvao = gl.createVertexArray()!; this.fbuf = gl.createBuffer()!;
    gl.bindVertexArray(this.fvao); gl.bindBuffer(gl.ARRAY_BUFFER, this.fbuf);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 36, 0); gl.vertexAttribDivisor(0, 1);
    gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 4, gl.FLOAT, false, 36, 16); gl.vertexAttribDivisor(1, 1);
    gl.enableVertexAttribArray(2); gl.vertexAttribPointer(2, 1, gl.FLOAT, false, 36, 32); gl.vertexAttribDivisor(2, 1);
    // one box (standing objects, reflections): attribute 0 per instance, one instance
    this.qvao = gl.createVertexArray()!; this.qbuf = gl.createBuffer()!;
    gl.bindVertexArray(this.qvao); gl.bindBuffer(gl.ARRAY_BUFFER, this.qbuf);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 16, 0); gl.vertexAttribDivisor(0, 1);
    gl.bindVertexArray(null);
    // the static objects (air9.objects without 玄奘's leaf and stalk): leaves first, then the stem segments, in the world's order
    this.statics = [];
    for (const s of D.stand) {
      const [x, z, h, R, kind, nx, ny, nzz, rot, k] = s; const [n, e1, e2] = leafFrame([nx, ny, nzz], rot), c: V3 = [x, D.YS + h, z];
      this.statics.push({type: 0, d: 0, kind, pa: c, pb: c, n, e1, e2, P: [R, k, 0, 0], lo: [c[0] - R * 1.15, c[1] - R * 1.15, c[2] - R * 1.15], hi: [c[0] + R * 1.15, c[1] + R * 1.15, c[2] + R * 1.15]});
    }
    for (const g of D.segs) {
      const pa: V3 = [g[0], g[1], g[2]], pb: V3 = [g[3], g[4], g[5]], r = g[6];
      this.statics.push({type: 1, d: 0, kind: g[10], pa, pb, n: [0, 1, 0], e1: [1, 0, 0], e2: [0, 0, 1], P: [r, g[7], g[8], g[9]],
        lo: [Math.min(pa[0], pb[0]) - r, Math.min(pa[1], pb[1]) - r, Math.min(pa[2], pb[2]) - r], hi: [Math.max(pa[0], pb[0]) + r, Math.max(pa[1], pb[1]) + r, Math.max(pa[2], pb[2]) + r]});
    }
  }
  static async load(gl: GL, W: number, H: number, file: (p: string) => string, dune?: DuneEnvGPU): Promise<PondAir> {
    const D = (await fetch(file('ch2final/pond/pond.json')).then((r) => r.json())) as PondData;
    const cpu: Record<string, Float32Array> = {rows: new Float32Array(0), trail: new Float32Array(0)};
    const tx = await loadBins(gl, D.tex, file('ch2final/pond/'), cpu);
    const dn = dune ?? (await DuneEnvGPU.load(gl, file));
    const A = new PondAir(gl, W, H, D, tx, cpu.rows, dn); (A as any).trailP = cpu.trail;
    return A;
  }
  /** r32 m32: rewrites the bird's columns (P 19–21, R 22–30) before the leap; unset = the rows as exported */
  birdOv: ((t: number, r: number[]) => number[]) | null = null;
  /** the per-sub-frame row (1920 Hz: the sub-frames land on it) */
  row(t: number) {
    const D = this.D, i = Math.min(Math.max(Math.round(t * D.row_hz) - D.row_i0, 0), this.rows.length / D.row_w - 1);
    const r = Array.from(this.rows.subarray(i * D.row_w, (i + 1) * D.row_w));
    return this.birdOv ? this.birdOv(t, r) : r;
  }
  cam(r: number[]): CamP {
    const s = this.H / 1080;
    return {pos: [r[0], r[1], r[2]], f: [r[3], r[4], r[5]], r: [r[6], r[7], r[8]], u: [r[9], r[10], r[11]], F: r[12] * s, W: this.W, H: this.H};
  }
  /** 玄奘's leaf and stalk at this row (final30_pond.set_time + air9.objects), as objects */
  private xzObjs(r: number[]): Obj[] {
    const D = this.D, c: V3 = [r[13], r[14], r[15]], n = [r[16], r[17], r[18]], out: Obj[] = [];
    const [n_, e1, e2] = leafFrame(n, D.xs.rot), R = D.xs.R;
    out.push({type: 0, d: 0, kind: 1, pa: c, pb: c, n: n_, e1, e2, P: [R, D.xs.k, 0, 0], lo: [c[0] - R * 1.15, c[1] - R * 1.15, c[2] - R * 1.15], hi: [c[0] + R * 1.15, c[1] + R * 1.15, c[2] + R * 1.15]});
    const P0 = D.xstem.P0, top0 = P0[P0.length - 1], m = P0.length;
    const P = P0.map((p, j) => { const s = j / (m - 1), w = s * s * (3 - 2 * s); return [p[0] + (c[0] - top0[0]) * w, p[1] + (c[1] - top0[1]) * w, p[2] + (c[2] - top0[2]) * w]; });
    const segs: Obj[] = [];
    if (Math.max(...P.map((p) => p[1])) > D.YS) {
      let acc = 0;
      for (let j = 0; j < m - 1; j++) {
        let pa = P[j].slice() as V3; const pb = P[j + 1].slice() as V3;
        if (pb[1] <= D.YS && pa[1] <= D.YS) continue;
        if (pa[1] < D.YS) { const f = (D.YS - pa[1]) / (pb[1] - pa[1]); pa = [pa[0] + (pb[0] - pa[0]) * f, pa[1] + (pb[1] - pa[1]) * f, pa[2] + (pb[2] - pa[2]) * f]; }
        const ln = Math.hypot(pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2]), rr = D.xstem.r[j] * 0.95;
        segs.push({type: 1, d: 0, kind: 1, pa, pb, n: [0, 1, 0], e1: [1, 0, 0], e2: [0, 0, 1], P: [rr, acc, ln, D.xstem.seed],
          lo: [Math.min(pa[0], pb[0]) - rr, Math.min(pa[1], pb[1]) - rr, Math.min(pa[2], pb[2]) - rr], hi: [Math.max(pa[0], pb[0]) + rr, Math.max(pa[1], pb[1]) + rr, Math.max(pa[2], pb[2]) + rr]});
        acc += ln;
      }
    }
    return [out[0], ...segs];
  }
  /** air9.objects order: the forest's leaves, 玄奘's leaf, the stems' segments, 玄奘's stalk; then far to near (stable) */
  objects(c: CamP, r: number[]): Obj[] {
    const nl = this.D.stand.length, x = this.xzObjs(r);
    const objs = [...this.statics.slice(0, nl), x[0], ...this.statics.slice(nl), ...x.slice(1)];
    for (const o of objs) {
      const m = o.type === 0 ? o.pa : [(o.pa[0] + o.pb[0]) / 2, (o.pa[1] + o.pb[1]) / 2, (o.pa[2] + o.pb[2]) / 2];
      o.d = Math.hypot(m[0] - c.pos[0], m[1] - c.pos[1], m[2] - c.pos[2]);
    }
    return objs.map((o, i) => [o, i] as [Obj, number]).sort((a, b) => b[0].d - a[0].d || a[1] - b[1]).map((a) => a[0]);
  }
  private bindCommon(p: Prog, c: CamP) {
    const gl = this.gl, T = this.tx, dn = this.dune;
    gl.useProgram(p.p);
    const units: [string, WebGLTexture][] = [['uNbf', T.nbf], ['uStars', T.stars], ['uStarCell', T.star_cell], ['uTrees', T.trees], ['uTnoise', T.tnoise],
      ['uEnv', dn.env.tex], ['uSkyF', dn.skyF.tex], ['uSmk', dn.tx.dune_smk], ['uCell', T.cell], ['uDots', T.dots],
      ['uWA', T.wave_atlas], ['uWB', T.wave_big]];
    units.forEach(([n, t], k) => { gl.activeTexture(gl.TEXTURE0 + k); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(p.u(n), k); });
    gl.uniform3fv(p.u('uCamP'), c.pos); gl.uniform3fv(p.u('uCamF'), c.f); gl.uniform3fv(p.u('uCamR'), c.r); gl.uniform3fv(p.u('uCamU'), c.u);
    gl.uniform1f(p.u('uFoc'), c.F); gl.uniform2f(p.u('uRes'), c.W, c.H);
    gl.uniform1f(p.u('uZR'), 1 / (c.H / 2 / c.F)); gl.uniform1f(p.u('uFpDeg'), (180 / Math.PI) * (1 / c.F)); gl.uniform1f(p.u('uH0'), c.pos[1] - this.D.YS);
    gl.uniform4f(p.u('uFire'), dn.fire.psi, dn.fire.el, dn.fire.d, dn.fire.dh);
    gl.uniform1f(p.u('uWT'), this.D.wave_T); gl.uniform1f(p.u('uWBT'), this.D.wave_big_T);
    return units.length;
  }
  private latFwd(p: Prog, c: CamP) {
    const lat = nrm([c.r[0], 0, c.r[2]]), fwd = nrm([c.f[0], 0, c.f[2]]);
    this.gl.uniform3fv(p.u('uLat'), lat); this.gl.uniform3fv(p.u('uFwd'), fwd);
  }
  private setObj(p: Prog, o: Obj, mirror: boolean) {
    const gl = this.gl;
    gl.uniform1i(p.u('uType'), o.type); gl.uniform1i(p.u('uKind'), o.kind);
    gl.uniform3fv(p.u('uPa'), o.pa); gl.uniform3fv(p.u('uPb'), o.pb); gl.uniform3fv(p.u('uN'), o.n); gl.uniform3fv(p.u('uE1'), o.e1); gl.uniform3fv(p.u('uE2'), o.e2);
    gl.uniform4fv(p.u('uP'), o.P);
  }
  private box(b: [number, number, number, number]) {
    const gl = this.gl; gl.bindBuffer(gl.ARRAY_BUFFER, this.qbuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(b), gl.STREAM_DRAW);
    gl.bindVertexArray(this.qvao); gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, 1);
  }
  /** AirScene30.render at t into this.base (hdr) and this.depth (T / TFAR): returns the camera */
  render(t: number, rebuildDune = true, cam?: CamP): CamP {          // cam: final30_half's air pass (its lens)
    const gl = this.gl, D = this.D, {W, H} = this, r = this.row(t), c = cam ?? this.cam(r);
    if (rebuildDune) this.dune.build(c.pos);
    gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST); gl.disable(gl.SCISSOR_TEST);
    // G
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.gfb); gl.viewport(0, 0, W, H); gl.drawBuffers([gl.COLOR_ATTACHMENT0, gl.COLOR_ATTACHMENT1]);
    this.bindCommon(this.pG, c); gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.drawBuffers([gl.COLOR_ATTACHMENT0]);
    const objs = this.objects(c, r);
    // reflections: mirrored objects, nearest t
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.refl.fb); gl.viewport(0, 0, W, H);
    gl.clearColor(0, 0, 0, 0); gl.clearDepth(1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LESS); gl.depthMask(true);
    let p = this.pRefl, nu = this.bindCommon(p, c);
    gl.activeTexture(gl.TEXTURE0 + nu); gl.bindTexture(gl.TEXTURE_2D, this.g0.tex); gl.uniform1i(p.u('uG0'), nu);
    gl.activeTexture(gl.TEXTURE0 + nu + 1); gl.bindTexture(gl.TEXTURE_2D, this.g1.tex); gl.uniform1i(p.u('uG1'), nu + 1);
    const ys2 = 2 * D.YS;
    for (const o of objs) {
      let lo: number[], hi: number[];
      if (o.type === 0) { const R = o.P[0], cm = [o.pa[0], -o.pa[1] + ys2, o.pa[2]]; lo = cm.map((v) => v - R * 1.15); hi = cm.map((v) => v + R * 1.15); }
      else { const pa = [o.pa[0], -o.pa[1] + ys2, o.pa[2]], pb = [o.pb[0], -o.pb[1] + ys2, o.pb[2]], rr = o.P[0];
        lo = [0, 1, 2].map((i) => Math.min(pa[i], pb[i]) - rr); hi = [0, 1, 2].map((i) => Math.max(pa[i], pb[i]) + rr); }
      const b = projBox(c, lo, hi, 10); if (!b) continue;
      this.setObj(p, o, true); this.box(b);
    }
    gl.disable(gl.DEPTH_TEST);
    // base: sky / water
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.bfb); gl.viewport(0, 0, W, H);
    p = this.pBase; nu = this.bindCommon(p, c); this.latFwd(p, c);
    [[this.g0.tex, 'uG0'], [this.g1.tex, 'uG1'], [this.refl.tex, 'uRefl']].forEach(([tx, n], k) => { gl.activeTexture(gl.TEXTURE0 + nu + k); gl.bindTexture(gl.TEXTURE_2D, tx as WebGLTexture); gl.uniform1i(p.u(n as string), nu + k); });
    gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3);
    // the depth buffer = T (water: tw; sky: far)
    gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.ALWAYS); gl.depthMask(true); gl.colorMask(false, false, false, false);
    gl.useProgram(this.pDepth0.p); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.g1.tex); gl.uniform1i(this.pDepth0.u('uG1'), 0);
    gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.colorMask(true, true, true, true); gl.disable(gl.DEPTH_TEST);
    // floating leaves, far to near (horizontal distance)
    const fls = D.floats.map((l, i) => [l, Math.hypot(l[0] - c.pos[0], l[1] - c.pos[2]), i] as [number[], number, number]).sort((a, b) => b[1] - a[1] || a[2] - b[2]);
    const inst: number[] = [];
    for (const [l] of fls) {
      const R = l[2], cc = [l[0], D.YS, l[1]];
      const b = projBox(c, [cc[0] - R * 1.1, cc[1] - 0.01, cc[2] - R * 1.1], [cc[0] + R * 1.1, cc[1] + 0.01, cc[2] + R * 1.1], 3); if (!b) continue;
      inst.push(...b, l[0], l[1], l[2], l[3], l[4]);
    }
    if (inst.length) {
      p = this.pFloat; nu = this.bindCommon(p, c); this.latFwd(p, c);
      [[this.g0.tex, 'uG0'], [this.g1.tex, 'uG1']].forEach(([tx, n], k) => { gl.activeTexture(gl.TEXTURE0 + nu + k); gl.bindTexture(gl.TEXTURE_2D, tx as WebGLTexture); gl.uniform1i(p.u(n as string), nu + k); });
      gl.bindBuffer(gl.ARRAY_BUFFER, this.fbuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(inst), gl.STREAM_DRAW);
      gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.ONE, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE);
      gl.bindVertexArray(this.fvao); gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, inst.length / 9);
    }
    // standing leaves and stems, far to near: colour (depth-tested), then depth where a > 0.5
    p = this.pStand; this.bindCommon(p, c);
    gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LESS);
    for (const o of objs) {
      const b = projBox(c, o.lo, o.hi, 3); if (!b) continue;
      this.setObj(p, o, false);
      gl.uniform1i(p.u('uPass'), 0); gl.depthMask(false); gl.colorMask(true, true, true, true); gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.ONE, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE);
      this.box(b);
      gl.uniform1i(p.u('uPass'), 1); gl.depthMask(true); gl.colorMask(false, false, false, false); gl.disable(gl.BLEND);
      this.box(b);
    }
    gl.colorMask(true, true, true, true); gl.depthMask(true); gl.disable(gl.DEPTH_TEST); gl.disable(gl.BLEND);
    gl.bindVertexArray(null);
    return c;
  }
}
