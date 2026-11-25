/**
 * 第 30 轮（续 16）· 云海 ① 出云俯冲 30.0–35.3 s（GPU）：ch2_concept/final30_cloud.py 照搬，逐像素对。
 * 每个子帧：地面（WORLD：照 frames6.march 走光线 → 沙 / 水 / 云底的倒影，烘好的地形双线性取）→ 叶子（每片一个方框，4 × 4 子样本和水面上的圆比，远到近盖）
 *   → 合成（叶色、低雾、空气透视）→ 塘里的光（点 → cv2 的高斯模糊 → 加）、萤火、营火、脚印、光柱体积、斜光、光尾（E）、
 *   残云的光圈（两层，变焦模糊）、翠鸟（chars.ts）和它身后的光晕。8 个子帧平均，F6b / F6c 的收尾（post.ts）。
 * 点的位置都由 CPU 按 Python 的式子算（float64），可见性在顶点着色器里查 G 缓冲（和 vis_test 一样）。
 * 数据 public/ch2final/cloud/（final30_cloud.py export）。dumpStage：子帧在某一段为止的 hdr（和 final30_cloud.py stage 逐段比）。
 * 续 19（第 ④ 步）：30.0–30.11 s 从藏刀的那团云里出来（CUT_FS mode 1：从灭点撕开；云井那边用同一个着色器的 mode 0）。
 */
import {GL, Prog, Target, VS_FULL, hexlin, imageTexture, loadImage, program, target} from './glu';
import {Post} from './post';
import {TexHdr, loadBins} from './pondenv';
import {Chars, CharsData, topView} from './chars';
import {CamP} from './pondair';

export const CLOUD_T0 = 30.0, CLOUD_T1 = 36.0;            // (35.3–36.0: F6c's look until step ② eases it into the top-down stretch)
export const CLOUD_STAGES = ['ground', 'world', 'life', 'fire', 'foot', 'beam', 'rays', 'trail', 'iris', 'bird', 'all'];
export type V3 = [number, number, number];
export interface CloudData {
  tex: TexHdr[]; T0: number; T1: number; TC: number; T_S: number; mb: {n: number; shutter: number}; t0: number; hz: number; row_i0: number;
  cam: number[][]; bird: number[][]; bk: {x0: number; z0: number; dH: number; dD: number}; tiles: Record<string, string[]>;
  lumps: {n: number; N: number; texel: number}; big: {n: number; N: number};
  HC: number[]; DB: number[]; DBV: number[]; A_G: number; L_KEY: number[]; CEIL: number; S_CL: number; RB_TOP: number; RB_BOT: number; HMAX: number;
  HOLE_PH: number[][]; HOLE_R0: number; RAY_T: number[][]; IRIS_PH: number[][]; IR_K: number[]; IR_Z0: number[]; IRIS_END: number;
  drops: number[][]; V_RIDE: number[]; LT_TAIL: number; NT_TRAIL: number; DTAU: number;
  leaves: {x: number[]; z: number[]; r: number[]; lum: number[]; q: number[]; nd: number[][]; ent: number[]; bud: number[]; dT: number[]; h: Record<string, number[]>};
  EASE: {spot: number; mist: number; sheen: number; beam: number; aura: number; graph: number; bg: number; water: number[]}; EASE_T: number[]; XF_T: number[]; BG: string[];
  edges: number[][]; HOP_A: number[]; ARM_AURA: number;
  ff: Record<'glow' | 'star', {p: number[][]; a: number[]}>; foot: number[][]; fire: number[]; fire_sp: number[][];
  sparks: number[][]; gtrail: number[][]; bird_env: Record<string, number | number[]>;
}
/** 第 32 轮 · 30 s 出云俯冲的运动块面（ch2_concept/m32_dive.py → public/ch2final/cloud/m32.json）：新的 cam / bird 行，
 *  鸟的「背对镜头」提前在拉起时放开（看得到压翅），往 F7 靠的时间后挪，穿过的几层碎云（光圈那一套，按镜头走过的距离放大），站立朝西和下蹲（top / pond 的 bird 行） */
export interface M32 {
  cam: number[][]; bird: number[][]; top_pose: number[]; ease_t: number[];
  stand: {t: number[]; ref_t: number; crouch: number[]; crouch_deg: number; crouch_dy: number};
  scud: {t: number; z0: number; zb: number}[];
  /** rider（贴背跟坠）only: an earlier crossfade into the top-down stretch, and the top rows' lens (cam0 13 + cam1 12 values) and flying bird (P 3, R 9, MU, spread) */
  xf_t?: number[];
  top?: {t0: number; hz: number; cam_t1: number; bird_t1: number; cam: number[][]; bird: number[][]};
}

// ---------------------------------------------------------------- small math (float64, as numpy)
export const sstep = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
export const lerp = (a: number, b: number, s: number) => a + (b - a) * s;
export const cvR = (sig: number) => ((Math.round(sig * 8 + 1) | 1) - 1) / 2;
export const fl = (v: number) => { const s = Number(Math.fround(v)).toPrecision(9); return /[.e]/.test(s) ? s : s + '.0'; };
export const v3s = (a: number[]) => `vec3(${fl(a[0])}, ${fl(a[1])}, ${fl(a[2])})`;
export const C = (h: string) => hexlin(h) as V3;
export const sub = (a: number[], b: number[]): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const dot = (a: number[], b: number[]) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const nrm = (a: number[]): V3 => { const l = Math.sqrt(dot(a, a)); return [a[0] / l, a[1] / l, a[2] / l]; };
export const cross = (a: number[], b: number[]): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const roundHE = (x: number) => { const r = Math.round(x); return Math.abs(x % 1) === 0.5 && r % 2 !== 0 ? r - 1 : r; };   // Python round()
export function qBasis(q: number[]): [V3, V3, V3] {
  const [x, y, z, w] = q;
  const m = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
    [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]];
  return [[m[0][0], m[1][0], m[2][0]], [m[0][1], m[1][1], m[2][1]], [-m[0][2], -m[1][2], -m[2][2]]];
}
export function slerp(q0: number[], q1: number[], a: number): number[] {
  let d = dot4(q0, q1); if (d < 0) { q1 = q1.map((v) => -v); d = -d; }
  if (d > 0.9995) { const q = q0.map((v, i) => v + a * (q1[i] - v)); const l = Math.sqrt(dot4(q, q)); return q.map((v) => v / l); }
  const th = Math.acos(d); return q0.map((v, i) => (Math.sin((1 - a) * th) * v + Math.sin(a * th) * q1[i]) / Math.sin(th));
}
export const dot4 = (a: number[], b: number[]) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3];
export interface CloudCam extends CamP {vfov: number}
export function proj(c: CamP, p: number[]): [number, number, number] {
  const d = sub(p, c.pos), z = dot(d, c.f), zz = Math.abs(z) < 1e-6 ? 1e-6 : z;
  return [c.W / 2 + (c.F * dot(d, c.r)) / zz, c.H / 2 - (c.F * dot(d, c.u)) / zz, z];
}

// ---------------------------------------------------------------- shaders
const HEAD = (D: CloudData) => `#version 300 es
precision highp float; precision highp int; precision highp sampler2D;
const float PI = 3.141592653589793;
uniform vec2 uRes; uniform vec3 uCamPos, uCamF, uCamR, uCamU; uniform float uFoc;
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
float tanhp(float x) { float e = exp(-2.0 * abs(x)); float r = (1.0 - e) / (1.0 + e); return x < 0.0 ? -r : r; }
float powp(float x, float y) { return x <= 0.0 ? 0.0 : pow(x, y); }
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
vec2 pix() { return vec2(floor(gl_FragCoord.x), uRes.y - 1.0 - floor(gl_FragCoord.y)); }
vec3 rayAt(vec2 s) { float dx = (s.x - uRes.x * 0.5) / uFoc, dy = -(s.y - uRes.y * 0.5) / uFoc; vec3 d = uCamF + dx * uCamR + dy * uCamU; return d / sqrt(dot(d, d)); }
// wrap bilinear in a stack of N x N tiles (remap_wrap's convention: texel centres at integers)
float bilwS(sampler2D T, int N, int layer, float u, float v) {
  float x0 = floor(u), y0 = floor(v), fx = u - x0, fy = v - y0;
  int ix = ((int(x0) % N) + N) % N, iy = ((int(y0) % N) + N) % N, ix1 = (ix + 1) % N, iy1 = (iy + 1) % N, o = layer * N;
  float a = texelFetch(T, ivec2(ix, o + iy), 0).r, b = texelFetch(T, ivec2(ix1, o + iy), 0).r;
  float c = texelFetch(T, ivec2(ix, o + iy1), 0).r, d = texelFetch(T, ivec2(ix1, o + iy1), 0).r;
  return (a * (1.0 - fx) + b * fx) * (1.0 - fy) + (c * (1.0 - fx) + d * fx) * fy;
}
uniform sampler2D uT256, uT128;
${Object.entries(D.tiles).map(([N, names]) => names.map((n, i) => `const int L_${n.toUpperCase()} = ${i};`).join(' ')).join('\n')}
float t256(int l, float u, float v) { return bilwS(uT256, 256, l, u, v); }
float t128(int l, float u, float v) { return bilwS(uT128, 128, l, u, v); }
`;
const BAKE = (D: CloudData) => `
uniform sampler2D uHBS, uD; uniform ivec2 uNH, uND;
const float BX0 = ${fl(D.bk.x0)}, BZ0 = ${fl(D.bk.z0)}, BDH = ${fl(D.bk.dH)}, BDD = ${fl(D.bk.dD)};
vec3 gH(float x, float z) {
  float gx = clamp((x - BX0) / BDH, 0.0, float(uNH.x - 1)), gz = clamp((z - BZ0) / BDH, 0.0, float(uNH.y - 1));
  float x0 = floor(gx), z0 = floor(gz), fx = gx - x0, fz = gz - z0; int ix = int(x0), iz = int(z0), ix1 = min(ix + 1, uNH.x - 1), iz1 = min(iz + 1, uNH.y - 1);
  vec3 a = texelFetch(uHBS, ivec2(ix, iz), 0).rgb, b = texelFetch(uHBS, ivec2(ix1, iz), 0).rgb, c = texelFetch(uHBS, ivec2(ix, iz1), 0).rgb, d = texelFetch(uHBS, ivec2(ix1, iz1), 0).rgb;
  return (a * (1.0 - fx) + b * fx) * (1.0 - fz) + (c * (1.0 - fx) + d * fx) * fz;
}
float hB(float x, float z) {
  float gx = clamp((x - BX0) / BDH, 0.0, float(uNH.x - 1)), gz = clamp((z - BZ0) / BDH, 0.0, float(uNH.y - 1));
  float x0 = floor(gx), z0 = floor(gz), fx = gx - x0, fz = gz - z0; int ix = int(x0), iz = int(z0), ix1 = min(ix + 1, uNH.x - 1), iz1 = min(iz + 1, uNH.y - 1);
  float a = texelFetch(uHBS, ivec2(ix, iz), 0).r, b = texelFetch(uHBS, ivec2(ix1, iz), 0).r, c = texelFetch(uHBS, ivec2(ix, iz1), 0).r, d = texelFetch(uHBS, ivec2(ix1, iz1), 0).r;
  return (a * (1.0 - fx) + b * fx) * (1.0 - fz) + (c * (1.0 - fx) + d * fx) * fz;
}
float surfB(float x, float z) { return max(hB(x, z), 0.0); }
float gD(float x, float z) {
  float gx = clamp((x - BX0) / BDD, 0.0, float(uND.x - 1)), gz = clamp((z - BZ0) / BDD, 0.0, float(uND.y - 1));
  float x0 = floor(gx), z0 = floor(gz), fx = gx - x0, fz = gz - z0; int ix = int(x0), iz = int(z0), ix1 = min(ix + 1, uND.x - 1), iz1 = min(iz + 1, uND.y - 1);
  float a = texelFetch(uD, ivec2(ix, iz), 0).r, b = texelFetch(uD, ivec2(ix1, iz), 0).r, c = texelFetch(uD, ivec2(ix, iz1), 0).r, d = texelFetch(uD, ivec2(ix1, iz1), 0).r;
  return (a * (1.0 - fx) + b * fx) * (1.0 - fz) + (c * (1.0 - fx) + d * fx) * fz;
}
`;
// 1. the world: march, land, water (the cloud base's reflection), -> gcol, G0 (t, water, Px, Pz), G1 (Py, dy, spot_soft, dsd)
const WORLD_FS = (D: CloudData) => HEAD(D) + BAKE(D) + `
uniform sampler2D uLumps, uBig; uniform float uSpK, uSheen; uniform vec3 uWLift;
const float HMAX = ${fl(D.HMAX)}, TMAX = 14000.0, CEIL = ${fl(D.CEIL)}, S_CL = ${fl(D.S_CL)}, RB_TOP = ${fl(D.RB_TOP)}, RB_BOT = ${fl(D.RB_BOT)}, AG = ${fl(D.A_G)};
const vec3 HC = ${v3s(D.HC)}, DB = ${v3s(D.DB)}, LK = ${v3s(D.L_KEY)};
const float TEXEL = ${fl(D.lumps.texel)}, HOLE_R0 = ${fl(D.HOLE_R0)};
const vec3 SAND = ${v3s(C('#D6C3A2'))}, CB8 = ${v3s(C('#B8C8F2'))}, C3A = ${v3s(C('#3A4A86'))}, CDC = ${v3s(C('#DCE6FF'))}, CC9 = ${v3s(C('#C9D6FF'))};
const vec3 C04 = ${v3s(C('#041A17'))}, CCF = ${v3s(C('#CFE6E6'))}, C9F = ${v3s(C('#9FB7E8'))}, C8F = ${v3s(C('#8FA6D6'))};
const vec3 CD11 = ${v3s(C('#11162E'))}, CD3D = ${v3s(C('#3D4A7E'))}, CDA3 = ${v3s(C('#A3B2E4'))}, CDDC = ${v3s(C('#DCE6FF'))}, CD9A = ${v3s(C('#9AAAE0'))};
const vec3 CDE3 = ${v3s(C('#E3EBFF'))}, CD22 = ${v3s(C('#22307A'))}, CD58 = ${v3s(C('#5868B0'))};
layout(location = 0) out vec4 oC; layout(location = 1) out vec4 oG0; layout(location = 2) out vec4 oG1;
float tl128(int l, float x, float z, float per) { return t128(l, x / per * 128.0, z / per * 128.0); }
float tl256(int l, float x, float z, float per) { return t256(l, x / per * 256.0, z / per * 256.0); }
float mipS(sampler2D T, int N, int n, float u, float v, float lod) {
  lod = clamp(lod, 0.0, float(n) - 1.001); float l0 = floor(lod), f = lod - l0; int k = int(l0);
  return (1.0 - f) * bilwS(T, N, k, u, v) + f * bilwS(T, N, k + 1, u, v);
}
vec3 cloudView(float Xc, float Zc, float tc, float dyc) {
  float X = Xc / S_CL, Z = Zc / S_CL;
  float fpc = tc / uFoc / pow(max(abs(dyc), 0.05), 0.75) / S_CL;
  float lod = log2(max(fpc / TEXEL, 1.0)) + 1.0, u = X / TEXEL, v = Z / TEXEL;
  float b = mipS(uLumps, ${D.lumps.N}, ${D.lumps.n}, u, v, lod);
  float e = max(fpc / TEXEL, 1.0) * 1.5;
  float bx = mipS(uLumps, ${D.lumps.N}, ${D.lumps.n}, u + e, v, lod) - mipS(uLumps, ${D.lumps.N}, ${D.lumps.n}, u - e, v, lod);
  float bz = mipS(uLumps, ${D.lumps.N}, ${D.lumps.n}, u, v + e, lod) - mipS(uLumps, ${D.lumps.N}, ${D.lumps.n}, u, v - e, lod);
  float gx = bx / (2.0 * e * TEXEL), gz = bz / (2.0 * e * TEXEL);
  float bt = ${fl(120.0 / 512)}, lodb = log2(max(fpc / bt, 1.0));
  float g = mipS(uBig, ${D.big.N}, ${D.big.n}, X / bt, Z / bt, lodb);
  float thick = 0.30 * clamp(b, 0.0, 1.3) + 0.65 * ss(-1.6, 1.8, g) + 0.08;
  float trans = exp(-2.4 * thick);
  float side = clamp(0.6 + 0.8 * (-gx * 0.8 + gz * 0.5), 0.2, 1.5);
  float tq = trans / 0.55;
  vec3 col = CD11 * 0.5 + CD3D * clamp(tq, 0.0, 1.0) * 0.30 + CDA3 * powp(clamp(tq, 0.0, 1.6), 2.2) * 0.55;
  col = col * side;
  float hx = X - ${fl(D.HC[0] / D.S_CL)}, hz = Z - ${fl(D.HC[2] / D.S_CL)};
  float rr = sqrt(hx * hx + hz * hz), th = atan2p(hz, hx);
  float rh = 1.0;
  ${D.HOLE_PH.map(([k, a, ph]) => `rh = rh + ${fl(a)} * sin(${fl(k)} * th + ${fl(ph)});`).join(' ')}
  rh = rh * HOLE_R0;
  float rim = rr >= rh ? 1.0 : 0.0;
  float rimg = exp(-max(rr - rh, 0.0) / 3.5) * rim;
  col = col + CDDC * 1.6 * (rimg * rimg) + CD9A * (0.30 * exp(-max(rr - rh, 0.0) / 12.0) * rim);
  float farside = clamp(-hz / max(rr, 1e-3), -1.0, 1.0);
  float edgen = t256(L_E1, X * 1.6, Z * 1.6), edgen2 = t256(L_E2, X * 3.0, Z * 3.0);
  float sd = rh - rr + 1.4 * tanhp(edgen) + 0.5 * tanhp(edgen2);
  float eb = ss(-0.8, 1.2, sd);
  float wbw = 1.6 + 8.5 * ss(-0.3, 0.9, farside);
  float wband = exp(-max(sd, 0.0) / wbw) * ss(-0.4, 0.4, sd + 0.4);
  float wtx = t256(L_E3, X * 2.5, Z * 2.5), fs = ss(-0.2, 0.9, farside);
  vec3 wallc = CDE3 * ((0.7 + 0.9 * fs) * (0.7 + 0.3 * tanhp(wtx))) * 1.3;
  vec3 skyc = CD22 * 0.55 + CD58 * (0.12 * exp(-max(sd, 0.0) / 6.0) * (0.4 + 0.6 * fs));
  vec3 hole_c = skyc * (1.0 - wband) + wallc * wband;
  return col * (1.0 - eb) + hole_c * eb;
}
void main() {
  vec2 p = pix(); vec3 d = rayAt(p + 0.5), o = uCamPos;
  float dy = d.y, sl = sqrt(d.x * d.x + d.z * d.z);
  float t = o.y > HMAX ? (o.y - HMAX) / max(-dy, 1e-6) : 0.0;
  bool alive = (dy < 0.03) && (t < TMAX); bool hit = false;
  float den = max(-dy, 0.0) + 0.80 * sl, ytop = max(o.y, HMAX) + 50.0;
  for (int it = 0; it < 300; it++) {
    if (!alive) break;
    vec3 q = o + d * t; float g = q.y - surfB(q.x, q.z), tol = 0.03 + t * 0.0006; bool done = g < tol;
    if (done) hit = true;
    float st = max(g * 0.85 / den, 0.04 + t * 0.0015);
    float tn = done ? t + min(g, 0.0) / max(den, 1e-3) : t + st;
    bool out_ = (tn > TMAX) || (q.y > ytop);
    t = tn; if (done || out_) alive = false;
  }
  vec3 P = o + d * t;
  bool water = gD(P.x, P.z) < 0.0;
  if (water) { t = o.y / max(-dy, 1e-6); P = o + d * t; }
  float Px = P.x, Pz = P.z, dsd = gD(Px, Pz), fp = t / uFoc;
  float land = water ? 0.0 : 1.0;
  // land
  float e = clamp(fp * 0.9, 1.2, 18.0);
  float h0 = surfB(Px, Pz), hx1 = surfB(Px + e, Pz), hx0 = surfB(Px - e, Pz), hz1 = surfB(Px, Pz + e), hz0 = surfB(Px, Pz - e);
  vec3 n = vec3(-(hx1 - hx0) / (2.0 * e), 1.0, -(hz1 - hz0) / (2.0 * e)); n = n / sqrt(dot(n, n));
  float lap = (hx1 + hx0 + hz1 + hz0) * 0.25 - h0;
  float crest = ss(0.03, 0.14, -lap / e) * ss(5.0, 0.8, fp) * land;
  const float KX = ${fl(3 / Math.hypot(3, 11))}, KZ = ${fl(11 / Math.hypot(3, 11))};
  float swp = (KX * Px + KZ * Pz) / 1.5 + 2.0 * tl256(L_RW, Px, Pz, 40.0);
  float rip_amp = 0.25 * ss(0.35, 0.06, fp) * (dsd > 3.0 ? 1.0 : 0.0) * land;
  float rr_ = cos(${fl(2 * Math.PI)} * (swp - floor(swp))) * rip_amp;
  n = n + vec3(rr_ * KX, 0.0, rr_ * KZ); n = n / sqrt(dot(n, n));
  float ndl = dot(n, LK), key = powp(clamp((ndl + 0.08) / 1.08, 0.0, 1.0), 1.25);
  vec3 hbs = gH(Px, Pz); float sh = hbs.z;
  float amb = 0.55 + 0.45 * n.y;
  float v1 = tl128(L_AL1, Px, Pz, 700.0), v2 = tl128(L_AL2, Px, Pz, 110.0) * ss(3.0, 0.6, fp), v3 = tl128(L_AL3, Px, Pz, 240.0);
  vec3 alb = SAND * (0.86 + 0.07 * tanhp(v1) + 0.06 * tanhp(v2) + 0.06 * tanhp(1.4 * v3));
  float wet = ss(6.0, 0.4, dsd) * land;
  alb = alb * (1.0 - 0.55 * wet);
  vec3 rel = P - HC; float aL = dot(rel, DB); vec3 perp = rel - aL * DB; float rho = sqrt(dot(perp, perp));
  float qL = rho / (RB_TOP + (RB_BOT - RB_TOP) * clamp(aL / AG, 0.0, 1.2)); qL = qL / uSpK;
  float spot = ss(1.25, 0.6, qL) * (aL > 0.0 ? 1.0 : 0.0), spot_soft = ss(3.2, 0.5, qL) * (aL > 0.0 ? 1.0 : 0.0);
  float lambB = clamp(dot(n, -DB), 0.0, 1.0);
  vec3 col;
  if (!water) {
    col = alb * (CB8 * (0.17 * key * sh) + C3A * (0.08 * amb));
    col = col + alb * CDC * (0.9 * spot * lambB);
    col = col + CC9 * (0.035 * crest * (0.25 + 0.75 * sh) * (0.3 + key)) * alb;
  } else {
    float sg = max(-dy, 1e-4), srf = CEIL / sg;
    float rip = tl256(L_WRIP, Px, Pz, 23.0) * ss(2.0, 0.2, fp);
    float Xr = Px + d.x * srf + rip * 2.2, Zr = Pz + d.z * srf + rip * 1.6;
    vec3 rcol = cloudView(Xr, Zr, t + srf, -dy);
    float om = 1.0 - clamp(sg, 0.0, 1.0), fres = 0.02 + 0.98 * (om * om * om * om * om);
    float shore_dark = ss(-14.0, -1.0, dsd);
    col = C04 * 0.30 + rcol * CCF * (fres * (0.9 + 0.25 * rip) * (1.0 - 0.35 * shore_dark));
    col = col + C9F * (0.02 * spot);
    float f1p = tl256(L_LF1, Px, Pz, 140.0), f2p = tl256(L_LF2, Px, Pz, 90.0);
    float cc = clamp(1.0 - abs(f2p) / 0.22, 0.0, 1.0);
    float openw = 1.0 - ss(-0.35, 0.65, f1p) * (1.0 - 0.9 * (cc * cc));
    float glw = tl256(L_WGL, Px, Pz, 12.0);
    col = col + C8F * (uSheen * powp(openw, 2.5) * (0.65 + 0.35 * tanhp(1.2 * glw)) * (1.0 + 1.5 * spot_soft) * ss(-0.5, -4.0, dsd));
    col = col + uWLift;
  }
  oC = vec4(col, 0.0); oG0 = vec4(t, water ? 1.0 : 0.0, Px, Pz); oG1 = vec4(P.y, dy, spot_soft, dsd);
}`;
// 1b. leaves: instanced boxes far -> near; A (LX, LZ, R, -), B (lum, lit, ndx, ndz), C (kpx, big, -, -)
export const QUAD_VS = `#version 300 es
precision highp float;
layout(location = 0) in vec4 aBox; layout(location = 1) in vec4 aA; layout(location = 2) in vec4 aB; layout(location = 3) in vec4 aC;
uniform vec2 uRes; uniform sampler2D uG; uniform int uTest;
flat out vec4 vA; flat out vec4 vB; flat out vec4 vC;
void main() {
  if (uTest == 1) {                                        // vis_test at the integer pixel (aC.x, aC.y): t > aC.z (inside flag aC.w)
    float tq = texelFetch(uG, ivec2(int(aC.x), int(uRes.y) - 1 - int(aC.y)), 0).x;
    if (!(aC.w > 0.5 && tq > aC.z)) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
  }
  int c = gl_VertexID % 6; vec2 k = vec2(c == 1 || c == 2 || c == 4 ? 1.0 : 0.0, c == 2 || c == 4 || c == 5 ? 1.0 : 0.0);
  vec2 p = vec2(mix(aBox.x, aBox.y, k.x), uRes.y - mix(aBox.z, aBox.w, k.y));
  gl_Position = vec4(p / uRes * 2.0 - 1.0, 0.0, 1.0); vA = aA; vB = aB; vC = aC;
}`;
const LEAF_FS = (D: CloudData) => HEAD(D) + `
flat in vec4 vA; flat in vec4 vB; flat in vec4 vC;
layout(location = 0) out vec4 o0; layout(location = 1) out vec4 o1;
void main() {
  vec2 p = pix(); float cnt = 0.0, ci = 0.0, ce = 0.0;
  for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) {
    float sx = p.x + (float(i) + 0.5) / 4.0, sy = p.y + (float(j) + 0.5) / 4.0;
    float dx = (sx - uRes.x * 0.5) / uFoc, dy = -(sy - uRes.y * 0.5) / uFoc;
    float Dx = uCamF.x + dx * uCamR.x + dy * uCamU.x, Dy = uCamF.y + dx * uCamR.y + dy * uCamU.y, Dz = uCamF.z + dx * uCamR.z + dy * uCamU.z;
    float tt = uCamPos.y / max(-Dy, 1e-6);
    float X = uCamPos.x + Dx * tt - vA.x, Z = uCamPos.z + Dz * tt - vA.y;
    float rr = sqrt(X * X + Z * Z), Rl = vA.z;
    bool ins = (rr < Rl) && (Dy < 0.0), inn = false;
    if (vC.y > 0.5) { bool notch = (X * vB.z + Z * vB.w) > rr * ${fl(Math.cos((9 * Math.PI) / 180))}; ins = ins && !notch; inn = (rr < Rl * 0.62) && ins; }
    bool edg = ins && ((Rl - rr) * vC.x < 0.5);
    cnt += ins ? 1.0 : 0.0; ci += inn ? 1.0 : 0.0; ce += edg ? 1.0 : 0.0;
  }
  float cov = cnt / 16.0;
  o0 = vec4(cov, cov * vB.x, cov * vB.y, cov); o1 = vec4(ci / 16.0, ce / 16.0, 0.0, cov);
}`;
// 1c. leaf colour, low mist, aerial perspective -> hdr; G2 (fa, leafcov, the aura's source)
const COMBINE_FS = (D: CloudData) => HEAD(D) + BAKE(D) + `
uniform sampler2D uGC, uG0, uG1, uLA, uLB; uniform float uMist;
const vec3 L24 = ${v3s(C('#24493F'))}, L8C = ${v3s(C('#8CC4A6'))}, L9F = ${v3s(C('#9FB0D8'))}, LA9 = ${v3s(C('#A9D6C2'))}, MA9 = ${v3s(C('#A9DCEB'))};
const vec3 FLO = ${v3s(C('#2E3866').map((v) => Math.fround(v) * Math.fround(0.20)))}, FHZ = ${v3s(C('#7F8EC8').map((v) => Math.fround(v) * Math.fround(0.17)))};
layout(location = 0) out vec4 oC; layout(location = 1) out vec4 oG2;
void main() {
  ivec2 q = ivec2(gl_FragCoord.xy);
  vec3 g = texelFetch(uGC, q, 0).rgb; vec4 G0 = texelFetch(uG0, q, 0), G1 = texelFetch(uG1, q, 0), A = texelFetch(uLA, q, 0), B = texelFetch(uLB, q, 0);
  float water = G0.y, t = G0.x, Px = G0.z, Pz = G0.w, Py = G1.x, dy = G1.y, spot_soft = G1.z, dsd = G1.w;
  float cv = clamp(A.r, 0.0, 1.0) * water;
  float lum = A.g / max(A.r, 1e-4), lit = A.b / max(A.r, 1e-4);
  vec3 leafc = L24 * (0.045 + 0.05 * lum) + L8C * (0.30 * lit) + L9F * 0.006;
  leafc = leafc * (1.0 - 0.25 * B.r) + LA9 * ((0.040 + 0.20 * lit) * B.g);
  g = g * (1.0 - cv) + leafc * cv;
  float mist_d = ss(40.0, -10.0, dsd);
  float mn = 0.55 + 0.45 * tanhp(t128(L_MN, Px / 170.0 * 128.0, Pz / 170.0 * 128.0) * 1.3);
  float path = min(6.0 / max(-dy, 0.03), 80.0);
  float mist = mist_d * mn * path;
  g = g + MA9 * (uMist * mist * (1.0 + 3.0 * spot_soft));
  float ym = max((uCamPos.y + Py) * 0.5, 0.0), dens = 0.25 + 1.4 * exp(-ym / 70.0);
  float fa = 1.0 - exp(-t * dens / 2600.0);
  float s = ss(-0.30, 0.0, dy); vec3 fog = FLO * (1.0 - s) + FHZ * s;
  g = g * (1.0 - fa) + fog * fa;
  float wB = gH(Px, Pz).y;
  float wpx = water * (${fl(D.ARM_AURA)} + ${fl(1 - D.ARM_AURA)} * wB);
  oC = vec4(g, 0.0); oG2 = vec4(fa, cv, wpx * (0.5 + cv), 0.0);
}`;
// splats (core.splat): instanced points, 4 pixels each; aP (x, y, test ix, test iy), aW (weight rgb, mode: 0 plain, 1 vis + att, 2 att only), aT (t threshold, inside)
export const SPLAT_VS = `#version 300 es
precision highp float;
layout(location = 0) in vec4 aP; layout(location = 1) in vec4 aW; layout(location = 2) in vec4 aT;
uniform vec2 uRes; uniform sampler2D uG0, uG2; out vec3 vW;
void main() {
  gl_PointSize = 1.0; vec3 w = aW.xyz;
  if (aW.w > 0.5) {
    ivec2 q = ivec2(int(aP.z), int(uRes.y) - 1 - int(aP.w));
    if (aW.w < 1.5 || aW.w > 2.5) {                            // 1 / 3: the vis test (3: no attenuation)
      float tq = texelFetch(uG0, q, 0).x;
      if (!(aT.y > 0.5 && tq > aT.x)) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); vW = vec3(0.0); return; }
    }
    if (aW.w < 2.5) w = w * (1.0 - texelFetch(uG2, q, 0).x);   // att = 1 - fa at the leaf
  }
  int k = gl_VertexID;
  float x = aP.x - 0.5, y = aP.y - 0.5, x0 = floor(x), y0 = floor(y), fx = x - x0, fy = y - y0;
  float ox = float(k & 1), oy = float(k >> 1);
  float wt = (ox > 0.5 ? fx : 1.0 - fx) * (oy > 0.5 ? fy : 1.0 - fy);
  float xi = x0 + ox, yi = y0 + oy;
  if (xi < 0.0 || xi >= uRes.x || yi < 0.0 || yi >= uRes.y) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); vW = vec3(0.0); return; }
  gl_Position = vec4((xi + 0.5) / uRes.x * 2.0 - 1.0, 1.0 - (yi + 0.5) / uRes.y * 2.0, 0.0, 1.0);
  vW = w * wt;
}`;
export const SPLAT_FS = `#version 300 es
precision highp float;
in vec3 vW; out vec4 o;
void main() { o = vec4(vW, 0.0); }`;
// core.add_gauss in its own window: box (x0, x1, y0, y1), A (cx, cy, 2 sig^2, amp), B (col)
export const GAUSS_FS = `#version 300 es
precision highp float;
uniform vec2 uRes; flat in vec4 vA; flat in vec4 vB; flat in vec4 vC; out vec4 o;
void main() {
  float x = floor(gl_FragCoord.x), y = uRes.y - 1.0 - floor(gl_FragCoord.y), dx = x + 0.5 - vA.x, dy = y + 0.5 - vA.y;
  float g = exp(-(dx * dx + dy * dy) / vA.z) * vA.w;
  o = vec4(g * vB.xyz, 0.0);
}`;
// a soft polyline segment (final30_cloud.stroke): coverage = clip(w / 2 + 0.5 - distance, 0, 1), MAX blended; A (ax, ay, bx, by), B (w, L2)
export const STROKE_FS = `#version 300 es
precision highp float;
uniform vec2 uRes; flat in vec4 vA; flat in vec4 vB; flat in vec4 vC; out vec4 o;
void main() {
  float cx = floor(gl_FragCoord.x) + 0.5, cy = uRes.y - 1.0 - floor(gl_FragCoord.y) + 0.5;
  float dx = vA.z - vA.x, dy = vA.w - vA.y;
  float tt = clamp(((cx - vA.x) * dx + (cy - vA.y) * dy) / vB.y, 0.0, 1.0);
  float ex = cx - (vA.x + tt * dx), ey = cy - (vA.y + tt * dy);
  o = vec4(clamp(vB.x * 0.5 + 0.5 - sqrt(ex * ex + ey * ey), 0.0, 1.0), 0.0, 0.0, 0.0);
}`;
// final30_dive.put_glyph (atlas cell j, exact bilinear in the cell): A (cx, cy, size, rot deg), B (cell j, amp)
export const GLYPH_FS = `#version 300 es
precision highp float;
uniform sampler2D uAtlas; uniform vec2 uRes; flat in vec4 vA; flat in vec4 vB; flat in vec4 vC; out vec4 o;
float at(int x, int y) { return texelFetch(uAtlas, ivec2(x, y), 0).r; }
void main() {
  float x = floor(gl_FragCoord.x), y = uRes.y - 1.0 - floor(gl_FragCoord.y), dx = x + 0.5 - vA.x, dy = y + 0.5 - vA.y;
  float c = cos(radians(vA.w)), s = sin(radians(vA.w)), Cc = 64.0;
  float u = (dx * c + dy * s) / vA.z * Cc + Cc / 2.0 - 0.5, v = (-dx * s + dy * c) / vA.z * Cc + Cc / 2.0 - 0.5;
  if (!(u > -1.0 && u < Cc && v > -1.0 && v < Cc)) { o = vec4(0.0); return; }
  float uf = floor(u), vf = floor(v), fu = u - uf, fv = v - vf; int o_ = 64 * int(vB.x);
  int ia = int(clamp(uf, 0.0, Cc - 1.0)), ib = int(clamp(uf + 1.0, 0.0, Cc - 1.0)), ja = int(clamp(vf, 0.0, Cc - 1.0)), jb = int(clamp(vf + 1.0, 0.0, Cc - 1.0));
  float sm = (at(o_ + ia, ja) * (1.0 - fu) + at(o_ + ib, ja) * fu) * (1.0 - fv) + (at(o_ + ia, jb) * (1.0 - fu) + at(o_ + ib, jb) * fu) * fv;
  o = vec4(sm * vB.y, 0.0, 0.0, 0.0);
}`;
export const BLUR_FS = `#version 300 es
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
// dst += src (rgb) * w * col (uMono: src.r * col)
export const ADDW_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform float uW; uniform vec3 uCol; uniform int uCh; out vec4 o;
void main() { vec4 s = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0); o = vec4((uCh < 0 ? s.rgb : vec3(s[uCh]) * uCol) * uW, 0.0); }`;
export const COPY_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform float uA; out vec4 o;
void main() { vec4 s = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0); o = vec4(s.rgb, uA < 0.0 ? s.a : uA); }`;
// r32 m32: a premultiplied layer scaled by uW (the scud layers fade in) for the over blend
const FADE_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform float uW; out vec4 o;
void main() { vec4 s = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0); o = vec4(s.rgb * uW, clamp(s.a, 0.0, 1.0) * uW); }`;
export const ZERO_FS = `#version 300 es
precision highp float;
out vec4 o;
void main() { o = vec4(0.0); }`;
export const MEAN_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; out vec4 o;
void main() { vec3 c = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).rgb; o = vec4((c.r + c.g + c.b) / 3.0 / 20.0, 0.0, 0.0, 1.0); }`;
// footprints: hdr * (1 - clip(dark 1.4, 0, 0.55)) + lite #C9D6FF 0.05 (into a copy)
const FOOT_FS = `#version 300 es
precision highp float;
uniform sampler2D uHdr, uDark, uLite; uniform vec3 uCol; out vec4 o;
void main() { ivec2 q = ivec2(gl_FragCoord.xy); vec3 h = texelFetch(uHdr, q, 0).rgb; float d = texelFetch(uDark, q, 0).r, l = texelFetch(uLite, q, 0).r;
  o = vec4(h * (1.0 - clamp(d * 1.4, 0.0, 0.55)) + l * uCol * 0.05, 0.0); }`;
// 4. the shaft's volume (frames7.beam_volume7): added
const BEAM_FS = (D: CloudData) => HEAD(D) + `
uniform sampler2D uG0; uniform float uSat, uAmp; uniform vec3 uE1, uE2; out vec4 o;
const vec3 HC = ${v3s(D.HC)}, DB = ${v3s(D.DB)}; const float RB_TOP = ${fl(D.RB_TOP)}, RB_BOT = ${fl(D.RB_BOT)}, AG = ${fl(D.A_G)};
float u32h(uint x) { x ^= x >> 16u; x *= 0x7feb352du; x ^= x >> 15u; x *= 0x846ca68bu; x ^= x >> 16u; return float(x >> 8u) / 16777216.0; }
void main() {
  vec2 p = pix(); vec3 d = rayAt(p + 0.5), O = uCamPos, rel0 = O - HC;
  float tend = texelFetch(uG0, ivec2(gl_FragCoord.xy), 0).x, Rmax = ${fl(D.RB_TOP * 1.15)};
  vec3 dd = d - dot(d, DB) * DB, oo = rel0 - dot(rel0, DB) * DB;
  float qa = dot(dd, dd), qb = 2.0 * dot(dd, oo), qc = dot(oo, oo) - Rmax * Rmax;
  float disc = qb * qb - 4.0 * qa * qc;
  if (!(disc > 0.0)) { o = vec4(0.0); return; }
  float sq = sqrt(max(disc, 0.0));
  float t1 = max((-qb - sq) / (2.0 * max(qa, 1e-6)), 0.3), t2 = min((-qb + sq) / (2.0 * max(qa, 1e-6)), tend);
  if (!(t2 > t1)) { o = vec4(0.0); return; }
  float span = t2 - t1, jit = u32h(uint(int(p.y) * 2048 + int(p.x)));
  float Ib = 0.0, Ic = 0.0;
  for (int k = 0; k < 56; k++) {
    float tt = t1 + span * ((float(k) + jit) / 56.0);
    vec3 Pp = O + d * tt, rel = Pp - HC; float a = dot(rel, DB); vec3 perp = rel - a * DB; float rho = sqrt(dot(perp, perp));
    float q = rho / (RB_TOP + (RB_BOT - RB_TOP) * clamp(a / AG, 0.0, 1.2));
    float uu = dot(perp, uE1) / 2.0, vv = dot(perp, uE2) / 2.0;
    float streak = t256(L_BEAM, uu * 2.6 + 50.0, vv * 2.6 + 50.0);
    float col_ = ss(1.0, 0.7, q) * (0.15 + 0.85 * powp(ss(-0.3, 1.5, streak), 1.6));
    float cor_ = exp(-(rho / 4.5) * (rho / 4.5)) * (0.6 + 0.4 * ss(-0.5, 1.0, streak));
    float fall = (a > 0.0 ? 1.0 : 0.0) * (a < AG ? 1.0 : 0.0) * (0.55 + 0.45 * exp(-max(a, 0.0) / 400.0)) * (1.0 - 0.6 * ss(0.80, 1.0, a / AG));
    Ib += col_ * fall * (span / 56.0); Ic += cor_ * fall * (span / 56.0);
  }
  Ic = uSat * (1.0 - exp(-Ic / uSat));
  float tot = Ib * 1.5e-5 + Ic * 3.4e-3;
  o = vec4(${v3s(C('#C9D8FF'))} * (tot * uAmp), 0.0);
}`;
// 5. god rays -> I (single channel, before its blur)
const RAYS_FS = (D: CloudData) => HEAD(D) + `
uniform sampler2D uTab; uniform vec2 uVP; uniform float uDir, uAmp, uK; out vec4 o;
float rsz(int l, vec2 im) {                                    // cv2.resize(tile 256, (W, H)) INTER_LINEAR
  float sx = (im.x + 0.5) * (256.0 / uRes.x) - 0.5, sy = (im.y + 0.5) * (256.0 / uRes.y) - 0.5;
  float x0 = floor(sx), y0 = floor(sy), fx = sx - x0, fy = sy - y0; int ix = int(x0), iy = int(y0);
  if (ix < 0) { ix = 0; fx = 0.0; } if (ix >= 255) { ix = 255; fx = 0.0; } if (iy < 0) { iy = 0; fy = 0.0; } if (iy >= 255) { iy = 255; fy = 0.0; }
  int ix1 = min(ix + 1, 255), iy1 = min(iy + 1, 255), o_ = l * 256;
  float a = texelFetch(uT256, ivec2(ix, o_ + iy), 0).r, b = texelFetch(uT256, ivec2(ix1, o_ + iy), 0).r, c = texelFetch(uT256, ivec2(ix, o_ + iy1), 0).r, d = texelFetch(uT256, ivec2(ix1, o_ + iy1), 0).r;
  return (a * (1.0 - fx) + b * fx) * (1.0 - fy) + (c * (1.0 - fx) + d * fx) * fy;
}
void main() {
  vec2 p = pix(); float dx = p.x - uVP.x, dy = p.y - uVP.y;
  float r = sqrt(dx * dx + dy * dy) + 1e-3, th = atan2p(dy, dx) * ${fl(180 / Math.PI)};
  float dth = mod(th - uDir + 180.0, 360.0) - 180.0;
  float sector = exp(-0.5 * (dth / 15.0) * (dth / 15.0));
  float noise = 0.0;
  ${D.RAY_T.map(([res, w, N], i) => `{ float u = mod((th + 180.0) / ${fl(res)}, ${fl(N)}); float f0 = floor(u), f = u - f0; int i0 = int(f0); f = f * f * (3.0 - 2.0 * f);
    noise += ${fl(w)} * (texelFetch(uTab, ivec2(i0 % ${N}, ${i}), 0).r * (1.0 - f) + texelFetch(uTab, ivec2((i0 + 1) % ${N}, ${i}), 0).r * f); }`).join('\n  ')}
  float streak = ss(0.50, 0.80, noise);
  float brk = 0.65 + 0.35 * clamp(0.5 + rsz(L_BRK, p), 0.0, 1.0);
  float radial = ss(40.0 * uK, 220.0 * uK, r) * exp(-r / (650.0 * uK));
  o = vec4(sector * streak * radial * brk * (0.085 * uAmp), 0.0, 0.0, 0.0);
}`;
// the trail's soft stroke x its texture (cv2.resize of tile 93) x 0.5 (1 - wc): from the blurred mask
const TRAILTEX_FS = (D: CloudData) => HEAD(D) + `
uniform sampler2D uM; uniform float uMul; out vec4 o;
float rsz(int l, vec2 im) {
  float sx = (im.x + 0.5) * (256.0 / uRes.x) - 0.5, sy = (im.y + 0.5) * (256.0 / uRes.y) - 0.5;
  float x0 = floor(sx), y0 = floor(sy), fx = sx - x0, fy = sy - y0; int ix = int(x0), iy = int(y0);
  if (ix < 0) { ix = 0; fx = 0.0; } if (ix >= 255) { ix = 255; fx = 0.0; } if (iy < 0) { iy = 0; fy = 0.0; } if (iy >= 255) { iy = 255; fy = 0.0; }
  int ix1 = min(ix + 1, 255), iy1 = min(iy + 1, 255), o_ = l * 256;
  float a = texelFetch(uT256, ivec2(ix, o_ + iy), 0).r, b = texelFetch(uT256, ivec2(ix1, o_ + iy), 0).r, c = texelFetch(uT256, ivec2(ix, o_ + iy1), 0).r, d = texelFetch(uT256, ivec2(ix1, o_ + iy1), 0).r;
  return (a * (1.0 - fx) + b * fx) * (1.0 - fy) + (c * (1.0 - fx) + d * fx) * fy;
}
void main() { float m = texelFetch(uM, ivec2(gl_FragCoord.xy), 0).r; o = vec4(m * clamp(0.55 + 0.5 * rsz(L_TRAIL, pix()), 0.0, 1.0) * uMul, 0.0, 0.0, 0.0); }`;
// 6. the iris (cloud_iris8 at R0 0.72, seen at zoom uZ about the vanishing point): the body (uMode 0) / the corner wisps (1) -> premultiplied rgba
const IRIS_FS = (D: CloudData) => HEAD(D) + `
uniform vec2 uVP; uniform float uZ, uK; uniform int uMode; out vec4 o;
float scr(int l, float x, float y, float per) { return t256(l, x / (per * uK) * 64.0, y / (per * uK) * 64.0); }
void main() {
  vec2 p = pix(); float x = uVP.x + (p.x - uVP.x) / uZ, y = uVP.y + (p.y - uVP.y) / uZ;
  float nx = (x - uVP.x) / (uRes.x * 0.5), ny = (y - uVP.y) / (uRes.y * 0.5);
  float re = sqrt((nx * ${fl(D.IR_K[0])}) * (nx * ${fl(D.IR_K[0])}) + (ny * ${fl(D.IR_K[1])}) * (ny * ${fl(D.IR_K[1])})) / ${fl(Math.SQRT2)};
  if (uMode == 0) {
    float th = atan2p(ny, nx), Rth = 1.0;
    ${D.IRIS_PH.map(([k, a, ph]) => `Rth = Rth + ${fl(a)} * sin(${fl(k)} * th + ${fl(ph)});`).join(' ')}
    Rth = Rth * 0.72;
    float n_big = scr(L_IR_BIG, x, y, 900.0), n_mid = scr(L_IR_MID, x, y, 380.0), n_fin = scr(L_IR_FIN, x, y, 160.0);
    float sdist = re - Rth + 0.14 * tanhp(1.3 * n_big) + 0.040 * tanhp(n_mid) + 0.008 * tanhp(n_fin);
    float a = ss(-0.02, 0.20, sdist);
    float veil = ss(-0.16, -0.01, sdist) * (1.0 - a) * clamp(0.4 + 0.6 * tanhp(n_mid * 1.4), 0.0, 1.0) * 0.08;
    a = clamp(a + veil, 0.0, 1.0);
    float shade = clamp(0.50 + 0.40 * tanhp(1.6 * n_mid) + 0.07 * tanhp(n_fin) + 0.18 * tanhp(n_big), 0.0, 1.0);
    float depth = ss(0.0, 0.35, sdist);
    vec3 lit = ${v3s(C('#B9C6EA').map((v) => Math.fround(v) * Math.fround(0.22)))}, mid = ${v3s(C('#58649A').map((v) => Math.fround(v) * Math.fround(0.075)))}, dk = ${v3s(C('#232B55').map((v) => Math.fround(v) * Math.fround(0.03)))};
    vec3 col = dk * ((1.0 - shade) * (1.0 - shade)) + mid * (2.0 * shade * (1.0 - shade)) * 2.0 + lit * powp(shade, 2.2);
    col = col * (1.0 - 0.55 * depth);
    float rim = exp(-abs(sdist - 0.01) / 0.03);
    col = col + ${v3s(C('#DCE6FF'))} * (0.11 * rim * (0.4 + 0.6 * shade)) + ${v3s(C('#7FE3FF'))} * (0.05 * rim);
    o = vec4(col * a, a);
  } else {
    float n_nr = scr(L_IR_NR, x, y, 1300.0), n_mid = scr(L_IR_MID, x, y, 380.0);
    float an = ss(0.80, 1.05, re + 0.12 * tanhp(n_nr * 1.5)) * clamp(0.3 + 0.7 * tanhp(1.2 * n_nr + 0.4), 0.0, 1.0) * 0.75;
    vec3 cn = ${v3s(C('#9AA8D8').map((v) => Math.fround(v) * Math.fround(0.10)))} * clamp(0.5 + 0.5 * tanhp(n_mid), 0.0, 1.0) + ${v3s(C('#1E2550').map((v) => Math.fround(v) * Math.fround(0.02)))};
    o = vec4(cn * an, an);
  }
}`;
// zoom blur (16 taps, bilinear, BORDER_REFLECT) of the iris layer; out = (rgb, clip(a)) for the over blend
const ZOOM_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform vec2 uRes, uVP; uniform float uZB; out vec4 o;
int refl(int i, int n) { if (i < 0) i = -i - 1; if (i >= n) i = 2 * n - 1 - i; return clamp(i, 0, n - 1); }
vec4 at(int x, int y) { return texelFetch(uSrc, ivec2(x, int(uRes.y) - 1 - y), 0); }
void main() {
  float x = floor(gl_FragCoord.x), y = uRes.y - 1.0 - floor(gl_FragCoord.y); int W = int(uRes.x), H = int(uRes.y);
  vec4 acc = vec4(0.0);
  for (int k = 0; k < 16; k++) {
    float s = 1.0 + uZB * float(k) / 15.0;
    float u = uVP.x + (x + 0.5 - uVP.x) / s - 0.5, v = uVP.y + (y + 0.5 - uVP.y) / s - 0.5;
    float x0 = floor(u), y0 = floor(v), fx = u - x0, fy = v - y0; int ix = int(x0), iy = int(y0);
    int ix0 = refl(ix, W), ix1 = refl(ix + 1, W), iy0 = refl(iy, H), iy1 = refl(iy + 1, H);
    acc += (at(ix0, iy0) * (1.0 - fx) + at(ix1, iy0) * fx) * (1.0 - fy) + (at(ix0, iy1) * (1.0 - fx) + at(ix1, iy1) * fx) * fy;
  }
  acc = acc / 16.0;
  o = vec4(acc.rgb, clamp(acc.a, 0.0, 1.0));
}`;
// al = 1 - (1 - alA)(1 - alB) (.r); hdr += E 0.55 al
const ALC_FS = `#version 300 es
precision highp float;
uniform sampler2D uA, uB; out vec4 o;
void main() { ivec2 q = ivec2(gl_FragCoord.xy); float a = texelFetch(uA, q, 0).a, b = texelFetch(uB, q, 0).a; o = vec4(1.0 - (1.0 - a) * (1.0 - b), 0.0, 0.0, 0.0); }`;
const EAL_FS = `#version 300 es
precision highp float;
uniform sampler2D uE, uAl; out vec4 o;
void main() { ivec2 q = ivec2(gl_FragCoord.xy); o = vec4(texelFetch(uE, q, 0).rgb * (0.55 * texelFetch(uAl, q, 0).r), 0.0); }`;
// the bird's halos under it: out.rgb + (halo1 #7FE3FF 0.12 + halo2 #5FD3E8 0.05) (1 - cov)
const HALO_FS = `#version 300 es
precision highp float;
uniform sampler2D uOut, uH1, uH2; out vec4 o;
void main() { ivec2 q = ivec2(gl_FragCoord.xy); vec4 b = texelFetch(uOut, q, 0);
  vec3 h = texelFetch(uH1, q, 0).r * ${v3s(C('#7FE3FF').map((v) => Math.fround(v) * Math.fround(0.12)))} + texelFetch(uH2, q, 0).r * ${v3s(C('#5FD3E8').map((v) => Math.fround(v) * Math.fround(0.05)))};
  o = vec4(b.rgb + h * (1.0 - b.a), 0.0); }`;
const COVR_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; out vec4 o;
void main() { o = vec4(texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).a, 0.0, 0.0, 0.0); }`;
// r30 续 19 (step ④): final30_cloud.cut_cover -- the bank of cloud that hides the cut. uMode 0 (wellframe): the bank below the front uYF
// (layer px; the layer has moved up uS px), streaked up the frame; 1 (the descent): the cover with a hole about uVP opening (radius uRh in the
// iris's metric, its texture zoomed uZ). Tiles ir_big / ir_mid / ir_nr at layers uTL of uTC. -> premultiplied rgba (the over blend)
export const CUT_C = [0.50, 0.52], CUT_OPEN = [30.03, 30.11], M32_CUT = [30.0, 30.09];
export const cutRhoH = (t: number) => lerp(-0.45, 1.6, sstep(CUT_OPEN[0], CUT_OPEN[1], t));
export const cutZoom = (t: number, TC: number) => 1.0 / (1.0 - 0.8 * Math.min(Math.max((t - TC) / 0.11, 0.0), 1.0));
export const CUT_FS = `#version 300 es
precision highp float; precision highp int; precision highp sampler2D;
uniform sampler2D uTC; uniform ivec3 uTL; uniform vec2 uRes, uVP, uC; uniform float uK, uS, uYF, uZ, uRh; uniform int uMode; out vec4 o;
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
float tanhp(float x) { float e = exp(-2.0 * abs(x)); float r = (1.0 - e) / (1.0 + e); return x < 0.0 ? -r : r; }
float bilw(int layer, float u, float v) {
  float x0 = floor(u), y0 = floor(v), fx = u - x0, fy = v - y0;
  int ix = ((int(x0) % 256) + 256) % 256, iy = ((int(y0) % 256) + 256) % 256, ix1 = (ix + 1) % 256, iy1 = (iy + 1) % 256, o_ = layer * 256;
  float a = texelFetch(uTC, ivec2(ix, o_ + iy), 0).r, b = texelFetch(uTC, ivec2(ix1, o_ + iy), 0).r;
  float c = texelFetch(uTC, ivec2(ix, o_ + iy1), 0).r, d = texelFetch(uTC, ivec2(ix1, o_ + iy1), 0).r;
  return (a * (1.0 - fx) + b * fx) * (1.0 - fy) + (c * (1.0 - fx) + d * fx) * fy;
}
void main() {
  float px = floor(gl_FragCoord.x) + 0.5, py = uRes.y - 1.0 - floor(gl_FragCoord.y) + 0.5, fx, fy, sv, e0;
  if (uMode == 0) { fx = px; fy = py + uS; sv = 2.0; e0 = (fy - uYF) / uRes.y; }
  else {
    fx = uVP.x + (px - uVP.x) / uZ; fy = uVP.y + (py - uVP.y) / uZ; sv = 1.0;
    float nx = (px - uVP.x) / (uRes.x * 0.5), ny = (py - uVP.y) / (uRes.y * 0.5);
    e0 = sqrt((nx * 0.85) * (nx * 0.85) + (ny * 1.05) * (ny * 1.05)) / 1.4142135623730951 - uRh;
  }
  float nb = tanhp(1.3 * bilw(uTL.x, fx / (500.0 * uK) * 64.0, fy / (500.0 * uK * sv) * 64.0));
  float nm = tanhp(bilw(uTL.y, fx / (200.0 * uK) * 64.0, fy / (200.0 * uK * sv) * 64.0));
  float e = e0 + 0.12 * nb + 0.035 * nm;
  float a = ss(-0.03, 0.16, e);
  float veil = 0.40 * ss(-0.30, -0.03, e) * (1.0 - a) * clamp(0.2 + 0.9 * tanhp(1.3 * bilw(uTL.z, fx / (400.0 * uK) * 64.0, fy / (400.0 * uK * sv) * 64.0)), 0.0, 1.0);
  float al = clamp(a + veil, 0.0, 1.0);
  float rx = (px - uC.x) / (uRes.x * 0.5), ry = (py - uC.y) / (uRes.y * 0.5), g = exp(-(rx * rx + ry * ry) / 0.9);
  vec3 base = ${v3s(C('#5A6298').map((v) => Math.fround(v) * Math.fround(0.24)))} * (1.0 - g) + ${v3s(C('#C6CCEE').map((v) => Math.fround(v) * Math.fround(0.14)))} * g;
  float tex = clamp(0.5 + 0.5 * tanhp(1.2 * bilw(uTL.y, fx / (380.0 * uK) * 64.0, fy / (380.0 * uK * sv) * 64.0)), 0.0, 1.0);
  float at = 0.36 * (1.0 - ss(0.15, 0.6, e));
  vec3 col = base * ((1.0 - 0.5 * at + at * tex) * (1.0 + 0.35 * ss(0.12, 0.0, e)));
  o = vec4(col * al, al);
}`;
export const ACC_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform float uW; out vec4 o;
void main() { o = vec4(texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).rgb * uW, 0.0); }`;
export const DUMP_FS = `#version 300 es
precision highp float; precision highp int;
uniform sampler2D uSrc; uniform int uCh; out vec4 o;
void main() {
  float v = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0)[uCh]; uint u = floatBitsToUint(v);
  o = vec4(float((u >> 24) & 255u), float((u >> 16) & 255u), float((u >> 8) & 255u), 255.0) / 255.0;
}`;

export type Inst = number[];                                       // 16 floats: box + 3 vec4s
export type SplatI = number[];                                     // 12 floats: aP, aW, aT
export class CloudFrame {
  gl: GL; D: CloudData; W: number; H: number; ch: Chars; post: Post; atlas: WebGLTexture; tx: Record<string, WebGLTexture>;
  P: Record<string, Prog> = {}; vao: WebGLVertexArrayObject; qvao: WebGLVertexArrayObject; qbuf: WebGLBuffer; svao: WebGLVertexArrayObject; sbuf: WebGLBuffer;
  T: Record<string, Target> = {}; mrt3: WebGLFramebuffer; mrtL: WebGLFramebuffer; mrtC: WebGLFramebuffer;
  hdr!: Target; debug = false; dbg = '';
  cam30: CloudCam;
  m32: M32 | null = null;
  private constructor(gl: GL, W: number, H: number, D: CloudData, tx: Record<string, WebGLTexture>, ch: Chars, atlas: TexImageSource) {
    this.gl = gl; this.W = W; this.H = H; this.D = D; this.tx = tx; this.ch = ch;
    gl.getExtension('EXT_color_buffer_float'); gl.getExtension('EXT_float_blend');
    this.atlas = imageTexture(gl, atlas);
    gl.bindTexture(gl.TEXTURE_2D, this.atlas); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    this.post = new Post(gl, W, H);
    const P = (n: string, vs: string, fs: string) => { this.P[n] = program(gl, vs, fs, 'cloud ' + n); };
    P('world', VS_FULL, WORLD_FS(D)); P('leaf', QUAD_VS, LEAF_FS(D)); P('combine', VS_FULL, COMBINE_FS(D));
    P('splat', SPLAT_VS, SPLAT_FS); P('gauss', QUAD_VS, GAUSS_FS); P('stroke', QUAD_VS, STROKE_FS); P('glyph', QUAD_VS, GLYPH_FS);
    P('blur', VS_FULL, BLUR_FS); P('addw', VS_FULL, ADDW_FS); P('copy', VS_FULL, COPY_FS); P('zero', VS_FULL, ZERO_FS); P('mean', VS_FULL, MEAN_FS);
    P('foot', VS_FULL, FOOT_FS); P('beam', VS_FULL, BEAM_FS(D)); P('rays', VS_FULL, RAYS_FS(D)); P('trailtex', VS_FULL, TRAILTEX_FS(D));
    P('iris', VS_FULL, IRIS_FS(D)); P('zoom', VS_FULL, ZOOM_FS); P('alc', VS_FULL, ALC_FS); P('eal', VS_FULL, EAL_FS); P('halo', VS_FULL, HALO_FS);
    P('covr', VS_FULL, COVR_FS); P('acc', VS_FULL, ACC_FS); P('dump', VS_FULL, DUMP_FS); P('cut', VS_FULL, CUT_FS); P('fade', VS_FULL, FADE_FS);
    this.vao = gl.createVertexArray()!;
    this.qvao = gl.createVertexArray()!; this.qbuf = gl.createBuffer()!;
    gl.bindVertexArray(this.qvao); gl.bindBuffer(gl.ARRAY_BUFFER, this.qbuf);
    for (let i = 0; i < 4; i++) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 4, gl.FLOAT, false, 64, 16 * i); gl.vertexAttribDivisor(i, 1); }
    this.svao = gl.createVertexArray()!; this.sbuf = gl.createBuffer()!;
    gl.bindVertexArray(this.svao); gl.bindBuffer(gl.ARRAY_BUFFER, this.sbuf);
    for (let i = 0; i < 3; i++) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 4, gl.FLOAT, false, 48, 16 * i); gl.vertexAttribDivisor(i, 1); }
    gl.bindVertexArray(null);
    for (const k of ['gc', 'G0', 'G1', 'G2', 'LA', 'LB', 'h1', 'h2', 'E', 's1', 's2', 's3', 'b1', 'b2', 'IA', 'IB', 'al', 'bs', 'rm', 'bo', 'acc']) this.T[k] = target(gl, W, H);
    this.mrt3 = this.mrt(['gc', 'G0', 'G1']); this.mrtL = this.mrt(['LA', 'LB']); this.mrtC = this.mrt(['h1', 'G2']);
    this.hdr = this.T.h1;
    this.cam30 = this.camAt(30.2);
  }
  static async load(gl: GL, W: number, H: number, file: (p: string) => string, ch?: Chars, opts?: {m32?: boolean | string}): Promise<CloudFrame> {
    const D = (await fetch(file('ch2final/cloud/cloud.json')).then((r) => r.json())) as CloudData;
    let m32: M32 | null = null;
    if (opts?.m32) {                                       // r32 block-in: the new rows replace the previz ones before anything reads them (cam30); a name picks a variant (m32_<name>.json)
      const fn = `ch2final/cloud/m32_${typeof opts.m32 === 'string' ? opts.m32 : 'rider'}.json`;   // 定稿的是 rider（贴背跟坠）
      m32 = (await fetch(file(fn)).then((r) => r.json())) as M32;
      D.cam = m32.cam; D.bird = m32.bird; D.EASE_T = m32.ease_t;
      if (m32.xf_t) D.XF_T = m32.xf_t;
    }
    const [tx, atlas] = await Promise.all([loadBins(gl, D.tex, file('ch2final/cloud/')), loadImage(file('ch2final/dive/glyphs.png'))]);
    if (!ch) {
      const [CD, ...ims] = await Promise.all([fetch(file('ch2final/chars.json')).then((r) => r.json()),
        ...['chars_wing_a', 'chars_wing_b', 'chars_wing_c', 'chars_fold', 'chars_fold_a', 'chars_fin_med', 'chars_fin_par', 'chars_fin_alpha', 'chars_glyph'].map((n) => loadImage(file('ch2final/' + n + '.png')))]);
      const [wingA, wingB, wingC, fold, foldA, finMed, finPar, finAlpha, glyph] = ims as TexImageSource[];
      ch = new Chars(gl, CD as CharsData, {wingA, wingB, wingC, fold, foldA, finMed, finPar, finAlpha, glyph});
    }
    const fr = new CloudFrame(gl, W, H, D, tx, ch, atlas);
    fr.m32 = m32;
    return fr;
  }
  private mrt(names: string[]) {
    const gl = this.gl, fb = gl.createFramebuffer()!;
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    names.forEach((n, i) => gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0 + i, gl.TEXTURE_2D, this.T[n].tex, 0));
    gl.drawBuffers(names.map((_, i) => gl.COLOR_ATTACHMENT0 + i));
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw new Error('cloud mrt incomplete');
    return fb;
  }
  // ---------------------------------------------------------------- the previz rows (float64, as final30_cloud.py)
  private row(t: number): [number, number, number] {
    const D = this.D, f = (Math.max(t, D.TC) - D.t0) * D.hz; let i0 = Math.floor(f); const w = f - i0;
    i0 = Math.max(i0, D.row_i0); const n = D.cam.length + D.row_i0, i1 = Math.min(i0 + 1, n - 1);
    return [i0 - D.row_i0, i1 - D.row_i0, w];
  }
  camAt(t: number): CloudCam {
    const [i0, i1, w] = this.row(t), r0 = this.D.cam[i0], r1 = this.D.cam[i1];
    const pos: V3 = [r0[0] * (1 - w) + r1[0] * w, r0[1] * (1 - w) + r1[1] * w, r0[2] * (1 - w) + r1[2] * w];
    const [r, u, f] = qBasis(slerp(r0.slice(3, 7), r1.slice(3, 7), w));
    const vfov = r0[7], F = this.H / 2 / Math.tan(((vfov * Math.PI) / 180) / 2);
    return {pos, r: nrm(r), u: nrm(u), f: nrm(f), F, W: this.W, H: this.H, vfov};
  }
  birdAt(t: number): {P: V3; fw: V3; up: V3; spread: number; scale: number} {
    const [i0, i1, w] = this.row(t), b0 = this.D.bird[i0], b1 = this.D.bird[i1], b = b0.map((v, i) => v * (1 - w) + b1[i] * w);
    return {P: [b[0], b[1], b[2]], fw: nrm(b.slice(3, 6)), up: nrm(b.slice(6, 9)), spread: b[9], scale: b[10]};
  }
  tailAt(t: number): V3 {
    const D = this.D;
    if (t < D.TC) { const b = this.birdAt(D.TC); return [0, 1, 2].map((i) => b.P[i] - b.fw[i] * D.LT_TAIL + D.V_RIDE[i] * (t - D.TC)) as V3; }
    const b = this.birdAt(t); return [0, 1, 2].map((i) => b.P[i] - b.fw[i] * D.LT_TAIL) as V3;
  }
  /** step ②: 33.4–35.3 s F6c's look eases toward F7's */
  ease(t: number) { return sstep(this.D.EASE_T[0], this.D.EASE_T[1], t); }
  spotScale(t: number) { return lerp(1.0, this.D.EASE.spot, this.ease(t)); }
  leafLit(t: number) { const k = this.spotScale(t); return this.D.leaves.q.map((q) => sstep(1.15, 0.55, q / k)); }
  xfW(t: number) { return sstep(this.D.XF_T[0], this.D.XF_T[1], t); }
  camTravel(t: number) { const c = this.camAt(t); return dot(sub(c.pos, this.cam30.pos), this.cam30.f); }
  birdScreen(c: CloudCam, t: number) {
    const b = this.birdAt(t), q = proj(c, b.P), dist = Math.sqrt(dot(sub(b.P, c.pos), sub(b.P, c.pos)));
    const S = (3.1 * c.F) / dist / 0.945, tq = proj(c, [0, 0, 0]);
    let dv = [tq[0] - q[0], tq[1] - q[1]]; const l = Math.max(Math.hypot(dv[0], dv[1]), 1e-6); dv = [dv[0] / l, dv[1] / l];
    return {bc: [q[0], q[1]], S, dv, dist};
  }
  vpoint(c: CloudCam): [number, number] { const q = proj(c, [c.pos[0] + this.D.DBV[0] * 1e5, c.pos[1] + this.D.DBV[1] * 1e5, c.pos[2] + this.D.DBV[2] * 1e5]); return [q[0], q[1]]; }
  // ---------------------------------------------------------------- GL helpers
  private to(t: Target | null) { const gl = this.gl; gl.bindFramebuffer(gl.FRAMEBUFFER, t ? t.fb : null); gl.viewport(0, 0, this.W, this.H); }
  private full() { const gl = this.gl; gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3); }
  private bind(p: Prog, list: [string, WebGLTexture][]) { const gl = this.gl; list.forEach(([n, t], k) => { gl.activeTexture(gl.TEXTURE0 + k); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(p.u(n), k); }); }
  private camU(p: Prog, c: CamP) {
    const gl = this.gl; gl.uniform2f(p.u('uRes'), this.W, this.H); gl.uniform3fv(p.u('uCamPos'), c.pos); gl.uniform3fv(p.u('uCamF'), c.f);
    gl.uniform3fv(p.u('uCamR'), c.r); gl.uniform3fv(p.u('uCamU'), c.u); gl.uniform1f(p.u('uFoc'), c.F);
  }
  private blend(m: 'none' | 'add' | 'over' | 'max') {
    const gl = this.gl;
    if (m === 'none') { gl.disable(gl.BLEND); return; }
    gl.enable(gl.BLEND);
    if (m === 'max') { gl.blendEquation(gl.MAX); gl.blendFunc(gl.ONE, gl.ONE); return; }
    gl.blendEquation(gl.FUNC_ADD);
    if (m === 'add') gl.blendFunc(gl.ONE, gl.ONE); else gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  }
  private zero(t: Target) { this.to(t); this.blend('none'); const p = this.P.zero; this.gl.useProgram(p.p); this.full(); }
  private copy(src: Target, dst: Target, a = -1) { this.to(dst); this.blend('none'); const p = this.P.copy; this.gl.useProgram(p.p); this.bind(p, [['uSrc', src.tex]]); this.gl.uniform1f(p.u('uA'), a); this.full(); }
  /** cv2.GaussianBlur(src, sig) -> dst (tmp b1) */
  private blur(src: Target, dst: Target, sig: number) {
    const gl = this.gl, p = this.P.blur, R = cvR(sig); this.blend('none');
    gl.useProgram(p.p); gl.uniform1i(p.u('uR'), R); gl.uniform1f(p.u('uSig'), sig);
    this.to(this.T.b1); this.bind(p, [['uSrc', src.tex]]); gl.uniform2i(p.u('uDir'), 1, 0); this.full();
    this.to(dst); this.bind(p, [['uSrc', this.T.b1.tex]]); gl.uniform2i(p.u('uDir'), 0, 1); this.full();
  }
  /** dst += src w (col: one channel of src (ch, default .r) x col) */
  private addw(src: Target, dst: Target, w: number, col?: number[], ch = 0) {
    const gl = this.gl, p = this.P.addw; this.to(dst); this.blend('add'); gl.useProgram(p.p); this.bind(p, [['uSrc', src.tex]]);
    gl.uniform1f(p.u('uW'), w); gl.uniform3fv(p.u('uCol'), col ?? [1, 1, 1]); gl.uniform1i(p.u('uCh'), col ? ch : -1); this.full(); this.blend('none');
  }
  private blurAdd(src: Target, sig: number, w: number, dst: Target, col?: number[], ch = 0) { this.blur(src, this.T.b2, sig); this.addw(this.T.b2, dst, w, col, ch); }
  private quads(p: Prog, dst: Target, items: Inst[], mode: 'add' | 'over' | 'max', extra?: (p: Prog) => void, test = false) {
    if (!items.length) return;
    const gl = this.gl; this.to(dst); gl.useProgram(p.p); gl.uniform2f(p.u('uRes'), this.W, this.H); gl.uniform1i(p.u('uTest'), test ? 1 : 0);
    this.bind(p, [['uG', this.T.G0.tex]]); if (extra) extra(p);
    this.blend(mode);
    gl.bindVertexArray(this.qvao); gl.bindBuffer(gl.ARRAY_BUFFER, this.qbuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(items.flat()), gl.STREAM_DRAW);
    gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, items.length);
    gl.blendEquation(gl.FUNC_ADD); this.blend('none');
  }
  private splats(dst: Target, items: SplatI[]) {
    if (!items.length) return;
    const gl = this.gl, p = this.P.splat; this.to(dst); gl.useProgram(p.p); gl.uniform2f(p.u('uRes'), this.W, this.H);
    this.bind(p, [['uG0', this.T.G0.tex], ['uG2', this.T.G2.tex]]); this.blend('add');
    gl.bindVertexArray(this.svao); gl.bindBuffer(gl.ARRAY_BUFFER, this.sbuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(items.flat()), gl.STREAM_DRAW);
    gl.drawArraysInstanced(gl.POINTS, 0, 4, items.length); this.blend('none');
  }
  /** core.add_gauss's window (Python int() = truncation) */
  private gauss(out: Inst[], cx: number, cy: number, sig: number, col: number[], amp: number, test?: number[]) {
    const r = Math.trunc(sig * 4 + 2), x0 = Math.max(0, Math.trunc(cx - r)), x1 = Math.min(this.W, Math.trunc(cx + r + 1));
    const y0 = Math.max(0, Math.trunc(cy - r)), y1 = Math.min(this.H, Math.trunc(cy + r + 1));
    if (x0 >= x1 || y0 >= y1) return;
    out.push([x0, x1, y0, y1, cx, cy, Math.fround(2 * sig * sig), amp, col[0], col[1], col[2], 0, ...(test ?? [0, 0, 0, 0])]);
  }
  /** vis_test's pixel and threshold: (ix, iy, t threshold, inside) */
  private visq(px: number, py: number, dist: number, tol: number): number[] {
    const inside = px >= 0 && px < this.W - 1 && py >= 0 && py < this.H - 1 ? 1 : 0;
    const ix = Math.min(this.W - 1, Math.max(0, Math.trunc(px))), iy = Math.min(this.H - 1, Math.max(0, Math.trunc(py)));
    return [ix, iy, dist * (1 - tol), inside];
  }
  // ---------------------------------------------------------------- 1. the world
  private world(c: CloudCam, stopGround: boolean, t: number) {
    const gl = this.gl, D = this.D, e = this.ease(t), F = Math.fround;
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.mrt3); gl.viewport(0, 0, this.W, this.H); this.blend('none');
    let p = this.P.world; gl.useProgram(p.p); this.camU(p, c);
    this.bind(p, [['uHBS', this.tx.hbs], ['uD', this.tx.d], ['uT256', this.tx.t256], ['uT128', this.tx.t128], ['uLumps', this.tx.lumps], ['uBig', this.tx.big]]);
    const th = D.tex.find((h) => h.name === 'hbs')!, td = D.tex.find((h) => h.name === 'd')!;
    gl.uniform2i(p.u('uNH'), th.w, th.h); gl.uniform2i(p.u('uND'), td.w, td.h);
    gl.uniform1f(p.u('uSpK'), this.spotScale(t)); gl.uniform1f(p.u('uSheen'), 0.020 * (1 - D.EASE.sheen * e));
    gl.uniform3fv(p.u('uWLift'), D.EASE.water.map((w) => F(F(w) * F(e))));
    this.full();
    if (stopGround) { this.copy(this.T.gc, this.T.h1); this.hdr = this.T.h1; return; }
    // leaves
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.mrtL); gl.viewport(0, 0, this.W, this.H); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    const items = this.leafList(c, this.leafLit(t));
    if (items.length) {
      p = this.P.leaf; gl.useProgram(p.p); this.camU(p, c); gl.uniform1i(p.u('uTest'), 0); this.bind(p, [['uG', this.T.G0.tex]]);
      this.blend('over'); gl.bindVertexArray(this.qvao); gl.bindBuffer(gl.ARRAY_BUFFER, this.qbuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(items.flat()), gl.STREAM_DRAW);
      gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, items.length); this.blend('none');
    }
    // combine
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.mrtC); gl.viewport(0, 0, this.W, this.H);
    p = this.P.combine; gl.useProgram(p.p); this.camU(p, c);
    this.bind(p, [['uHBS', this.tx.hbs], ['uD', this.tx.d], ['uT256', this.tx.t256], ['uT128', this.tx.t128], ['uGC', this.T.gc.tex], ['uG0', this.T.G0.tex],
      ['uG1', this.T.G1.tex], ['uLA', this.T.LA.tex], ['uLB', this.T.LB.tex]]);
    gl.uniform2i(p.u('uNH'), th.w, th.h); gl.uniform2i(p.u('uND'), td.w, td.h); gl.uniform1f(p.u('uMist'), 0.0025 * (1 - D.EASE.mist * e));
    this.full();
    this.hdr = this.T.h1;
  }
  /** final30_cloud.leaf_list: (box, A, B, C) far -> near */
  private leafList(c: CloudCam, lit: number[]): Inst[] {
    const L = this.D.leaves, n = L.x.length, rows: {i: number; pz: number}[] = [];
    const px: number[] = [], py: number[] = [], pz: number[] = [], rpx: number[] = [];
    for (let i = 0; i < n; i++) {
      const q = proj(c, [L.x[i], 0, L.z[i]]); px.push(q[0]); py.push(q[1]); pz.push(q[2]); rpx.push((L.r[i] * c.F) / Math.max(q[2], 1e-3));
      if (q[2] > 1 && L.r[i] > 0 && q[0] > -rpx[i] - 4 && q[0] < c.W + rpx[i] + 4 && q[1] > -rpx[i] - 4 && q[1] < c.H + rpx[i] + 4) rows.push({i, pz: q[2]});
    }
    rows.sort((a, b) => b.pz - a.pz || a.i - b.i);
    const out: Inst[] = [];
    for (const {i} of rows) {
      let xmn = 1e30, xmx = -1e30, ymn = 1e30, ymx = -1e30, bad = false;
      for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
        const q = proj(c, [L.x[i] + sx * L.r[i], 0, L.z[i] + sz * L.r[i]]);
        if (q[2] <= 0.5) bad = true;
        xmn = Math.min(xmn, q[0]); xmx = Math.max(xmx, q[0]); ymn = Math.min(ymn, q[1]); ymx = Math.max(ymx, q[1]);
      }
      if (bad) continue;
      const x0 = Math.max(0, Math.floor(xmn - 2)), x1 = Math.min(c.W, Math.ceil(xmx + 2)), y0 = Math.max(0, Math.floor(ymn - 2)), y1 = Math.min(c.H, Math.ceil(ymx + 2));
      if (x0 >= x1 || y0 >= y1) continue;
      const kpx = Math.fround(Math.fround(c.F) / Math.fround(pz[i]));
      out.push([x0, x1, y0, y1, L.x[i], L.z[i], L.r[i], rpx[i], L.lum[i], lit[i], L.nd[i][0], L.nd[i][1], kpx, rpx[i] > 2.5 ? 1 : 0, 0, 0]);
    }
    return out;
  }
  // ---------------------------------------------------------------- 2. pond life
  private pondLife(c: CloudCam, t: number) {
    const D = this.D, L = D.leaves, n = L.x.length, W = this.W, H = this.H, k = W / 1920;
    const sL = sstep(30.6, 32.6, t), sG = sstep(31.4, 33.0, t) * (1 - D.EASE.graph * this.ease(t)), LIT = this.leafLit(t);
    const dew: SplatI[] = [], nodes: SplatI[] = [], buds: SplatI[] = [];
    const cDew = [C('#9FEFFF'), C('#FFD9A0'), C('#E6EEFF')], cGold = C('#FFD27A'), cCy = C('#7FE3FF'), cPale = C('#C9F6FF'), cBud = C('#FF9CC2');
    for (let i = 0; i < n; i++) {
      const P = [L.x[i], 0, L.z[i]], q = proj(c, P), dist = Math.sqrt(dot(sub(P, c.pos), sub(P, c.pos))), rpx = (L.r[i] * c.F) / Math.max(q[2], 1e-3);
      const live = q[2] > 1 && L.r[i] > 0;
      const vq = this.visq(q[0], q[1], dist, 0.05);
      const h1 = L.h['1'][i], h2 = L.h['2'][i], h3 = L.h['3'][i], lit = LIT[i];
      const jx = (L.h['11'][i] - 0.5) * rpx * 1.2, jy = (L.h['12'][i] - 0.5) * rpx * 1.2;
      if (live && h1 < 0.10 + 0.30 * lit) {
        const I = (h2 ** 3 * 0.9 + 0.05) * (1 + 2.5 * lit) * lerp(0.7, 1.0, sL), cc = h3 < 0.18 ? cDew[0] : h3 > 0.95 ? cDew[1] : cDew[2];
        dew.push([q[0] + jx, q[1] + jy, vq[0], vq[1], cc[0] * I, cc[1] * I, cc[2] * I, 1, vq[2], vq[3], 0, 0]);
      }
      const isT = L.dT[i] < 0.5;
      if ((live && L.ent[i]) || isT) {
        const near = Math.min(1, Math.max(0, 1 - L.dT[i] / 260));
        const I = isT ? 3.0 : (0.30 + 0.70 * L.h['5'][i]) * (0.35 + 0.65 * near) * (1 + 1.6 * lit);
        const cc = L.h['6'][i] < 0.06 ? cGold : L.h['7'][i] < 0.4 ? cCy : cPale;
        nodes.push([q[0], q[1], vq[0], vq[1], cc[0] * I, cc[1] * I, cc[2] * I, isT ? 0 : 1, vq[2], vq[3], 0, 0]);
      }
      if (live && L.bud[i]) {
        const I = 0.5 + 0.5 * h2;
        buds.push([q[0] + jx * 0.5, q[1] - rpx * 0.25, vq[0], vq[1], cBud[0] * I, cBud[1] * I, cBud[2] * I, 1, vq[2], vq[3], 0, 0]);
      }
    }
    const s1 = this.T.s1, s2 = this.T.s2;
    this.zero(s1); this.splats(s1, dew); this.blurAdd(s1, 0.5 * Math.max(k, 0.5) + 0.2, 1, this.hdr);
    this.zero(s1); this.splats(s1, nodes);
    const g = [[0.6 * k + 0.4, 1.1], [5 * k + 1, 1.2], [22 * k + 2, 1.6]], s = [[0.7 * k + 0.45, 1.6], [4.0 * k + 1.0, 0.9], [16 * k + 2, 0.5]];
    for (let j = 0; j < 3; j++) this.blurAdd(s1, lerp(g[j][0], s[j][0], sL), Math.fround(lerp(g[j][1], s[j][1], sL)), this.hdr);
    if (sG > 0) {
      const pts = this.graphPoints(c, sG); this.zero(s2); this.splats(s2, pts);
      this.blurAdd(s2, 0.5 * k + 0.3, 1.2, this.hdr); this.blurAdd(s2, 3 * k + 0.5, 0.5, this.hdr);
    }
    this.zero(s1); this.splats(s1, buds);
    this.blurAdd(s1, 0.8 * k + 0.4, Math.fround(lerp(0.9, 1.6, sL)), this.hdr); this.blurAdd(s1, 4 * k + 1, 0.5, this.hdr);
    // fireflies
    const G: Inst[] = [];
    for (const [star, wgt] of [['glow', 1 - sL], ['star', sL]] as ['glow' | 'star', number][]) {
      if (wgt <= 0) continue;
      const F = D.ff[star];
      F.p.forEach((P, i) => {
        const q = proj(c, P); if (!(q[2] > 1)) return;
        const fd = Math.sqrt(dot(sub(P, c.pos), sub(P, c.pos))), vq = this.visq(q[0], q[1], fd, 0.0);
        if (!vq[3]) return;
        const sg = Math.min(3.0, Math.max(0.35, (0.25 * c.F) / fd)), a = F.a[i] * wgt;
        this.gauss(G, q[0], q[1], sg, C('#FFD27A'), a, vq); this.gauss(G, q[0], q[1], sg * 5 + 1, C('#FFB45C'), a * 0.04, vq);
      });
    }
    this.quads(this.P.gauss, this.hdr, G, 'add', undefined, true);
    // the pool's aura (G2.z = wpx (0.5 + leafcov))
    this.blurAdd(this.T.G2, lerp(14, 30, sL) * k + 2, Math.fround(lerp(0.05, 0.016, sL) * (1 - D.EASE.aura * this.ease(t))), this.hdr, C('#5FD3E8'), 2);
  }
  private graphPoints(c: CloudCam, sG: number): SplatI[] {
    const D = this.D, L = D.leaves, W = this.W, H = this.H, col = C('#7FE3FF'), out: SplatI[] = [];
    for (const [i, j, hop] of D.edges) {
      const a0 = proj(c, [L.x[i], 0, L.z[i]]), b0 = proj(c, [L.x[j], 0, L.z[j]]);
      if (a0[2] <= 1 || b0[2] <= 1 || hop > 5) continue;
      const a = D.HOP_A[hop] * Math.exp((-0.5 * (L.dT[i] + L.dT[j])) / 160.0) * sG;
      const cs = clipSeg([a0[0], a0[1]], [b0[0], b0[1]], W, H); if (!cs) continue;
      const [q0, q1] = cs, Ln = Math.hypot(q1[0] - q0[0], q1[1] - q0[1]), m = Math.max(2, Math.trunc(Ln / 0.6));
      for (let k = 0; k < m; k++) {
        const tt = k === m - 1 ? 1 : k * (1 / (m - 1));
        out.push([q0[0] * (1 - tt) + q1[0] * tt, q0[1] * (1 - tt) + q1[1] * tt, 0, 0, col[0] * a * 0.6, col[1] * a * 0.6, col[2] * a * 0.6, 0, 0, 0, 0, 0]);
      }
    }
    return out;
  }
  // ---------------------------------------------------------------- 3. the campfire, footprints
  private campfire(c: CloudCam) {
    const D = this.D, q = proj(c, D.fire), k = this.W / 1920;
    if (q[2] < 1 || !(q[0] >= 0 && q[0] < this.W && q[1] >= 0 && q[1] < this.H)) return;
    const d = Math.sqrt(dot(sub(D.fire, c.pos), sub(D.fire, c.pos))), s = Math.max(0.5, (1.6 * c.F) / d), G: Inst[] = [];
    this.gauss(G, q[0], q[1], s * 0.5 + 0.35, C('#FFE2A8'), 1.1); this.gauss(G, q[0], q[1], s * 2.0 + 0.8, C('#FF9A3C'), 0.10);
    this.gauss(G, q[0], q[1] + s, s * 8 + 2, C('#FF7A2A'), 0.012);
    for (const [nx, uy, a] of D.fire_sp) this.gauss(G, q[0] + nx * s * 0.8, q[1] - uy * s, 0.3 + 0.15 * k, C('#FFC46B'), a);
    this.quads(this.P.gauss, this.hdr, G, 'add');
  }
  private footprints(c: CloudCam) {
    const D = this.D, W = this.W, H = this.H, qs = D.foot.map((P) => proj(c, P)), fpx = qs.map((q) => ((0.13 / 0.39) * c.F) / Math.max(q[2], 1));
    const on = qs.map((q, i) => (q[2] > 1 && q[0] >= 0 && q[0] < W - 1 && q[1] >= 0 && q[1] < H - 1 ? fpx[i] : NaN)).filter((v) => !isNaN(v)).sort((a, b) => a - b);
    const med = on.length ? (on.length % 2 ? on[(on.length - 1) / 2] : 0.5 * (on[on.length / 2 - 1] + on[on.length / 2])) : NaN;
    const sig = on.length ? med * 0.7 + 0.35 : 0.5;
    const dark: SplatI[] = [], lite: SplatI[] = [];
    D.foot.forEach((P, i) => {
      const q = qs[i]; if (!(q[2] > 1)) return;
      const dist = Math.sqrt(dot(sub(P, c.pos), sub(P, c.pos))), vq = this.visq(q[0], q[1], dist, 0.02);
      dark.push([q[0], q[1], vq[0], vq[1], 1, 0, 0, 3, vq[2], vq[3], 0, 0]);
      lite.push([q[0] + 0.5 * fpx[i], q[1] - 0.5 * fpx[i], vq[0], vq[1], 1, 0, 0, 3, vq[2], vq[3], 0, 0]);
    });
    if (!dark.length) return;
    this.zero(this.T.s1); this.splats(this.T.s1, dark); this.blur(this.T.s1, this.T.s2, sig);
    this.zero(this.T.s1); this.splats(this.T.s1, lite); this.blur(this.T.s1, this.T.s3, sig);
    const gl = this.gl, p = this.P.foot, dst = this.hdr === this.T.h1 ? this.T.h2 : this.T.h1; this.to(dst); this.blend('none'); gl.useProgram(p.p);
    this.bind(p, [['uHdr', this.hdr.tex], ['uDark', this.T.s2.tex], ['uLite', this.T.s3.tex]]); gl.uniform3fv(p.u('uCol'), C('#C9D6FF')); this.full();
    this.hdr = dst;                                               // (T.h1 stays the combine pass's target)
  }
  // ---------------------------------------------------------------- 4. the shaft, 5. god rays
  private beam(c: CloudCam, sat: number, amp: number) {
    const gl = this.gl, p = this.P.beam, Db = this.D.DB;
    let e1 = cross(Db, [0, 1, 0]); e1 = nrm(e1); const e2 = cross(Db, e1);
    this.to(this.hdr); this.blend('add'); gl.useProgram(p.p); this.camU(p, c); this.bind(p, [['uG0', this.T.G0.tex], ['uT256', this.tx.t256], ['uT128', this.tx.t128]]);
    gl.uniform1f(p.u('uSat'), sat); gl.uniform1f(p.u('uAmp'), amp); gl.uniform3fv(p.u('uE1'), e1); gl.uniform3fv(p.u('uE2'), e2); this.full(); this.blend('none');
  }
  private rays(c: CloudCam, vp: [number, number], dirDeg: number, amp: number) {
    const gl = this.gl, p = this.P.rays, k = this.W / 1920; this.to(this.T.s1); this.blend('none'); gl.useProgram(p.p); this.camU(p, c);
    this.bind(p, [['uTab', this.tx.raytab], ['uT256', this.tx.t256], ['uT128', this.tx.t128]]);
    gl.uniform2f(p.u('uVP'), vp[0], vp[1]); gl.uniform1f(p.u('uDir'), dirDeg); gl.uniform1f(p.u('uAmp'), amp); gl.uniform1f(p.u('uK'), k); this.full();
    this.blurAdd(this.T.s1, 1.2 * k + 0.4, 1, this.hdr, C('#D2DCFF'));
  }
  // ---------------------------------------------------------------- the trail (E), the iris, the bird
  private trailPath(c: CloudCam, t: number): number[][] {
    const D = this.D, out: number[][] = [];
    for (let j = 0; j < D.NT_TRAIL; j++) {
      const q = proj(c, this.tailAt(t - j * D.DTAU)); if (q[2] < 0.5) break;
      out.push([q[0], q[1]]);
      if (!(q[0] >= -0.1 * c.W && q[0] <= 1.1 * c.W && q[1] >= -0.1 * c.H && q[1] <= 1.1 * c.H)) break;
    }
    return out;
  }
  private trail(c: CloudCam, t: number) {
    const D = this.D, W = this.W, H = this.H, k = W / 1920, E = this.T.E, bsr = this.birdScreen(c, t), S = bsr.S, wc = sstep(D.T_S, 33.4, t);
    this.zero(E);
    const P0 = this.trailPath(c, t);
    if (P0.length >= 2) {
      const P = resample(P0, 300), n = P.length, tt = P.map((_, i) => (i === n - 1 ? 1 : i * (1 / (n - 1)))), trail_w = 150 * k;
      if (wc < 1) {
        const segs: Inst[] = [];
        for (let i = 0; i < n - 1; i++) {
          const a = P[i], b = P[i + 1], wv = 0.04 * S + trail_w * tt[i] ** 1.3, w = Math.max(1.0, roundHE(wv));
          const x0 = Math.max(0, Math.trunc(Math.min(a[0], b[0]) - w)), x1 = Math.min(W, Math.trunc(Math.max(a[0], b[0]) + w) + 2);
          const y0 = Math.max(0, Math.trunc(Math.min(a[1], b[1]) - w)), y1 = Math.min(H, Math.trunc(Math.max(a[1], b[1]) + w) + 2);
          if (x0 >= x1 || y0 >= y1) continue;
          const dx = Math.fround(b[0] - a[0]), dy = Math.fround(b[1] - a[1]), L2 = Math.max(dx * dx + dy * dy, 1e-12);
          segs.push([x0, x1, y0, y1, a[0], a[1], b[0], b[1], w, L2, 0, 0, 0, 0, 0, 0]);
        }
        this.zero(this.T.s1); this.quads(this.P.stroke, this.T.s1, segs, 'max');
        this.blur(this.T.s1, this.T.s2, 6 * k + 0.5);
        const gl = this.gl, p = this.P.trailtex; this.to(this.T.s3); this.blend('none'); gl.useProgram(p.p); this.camU(p, c);
        this.bind(p, [['uM', this.T.s2.tex], ['uT256', this.tx.t256], ['uT128', this.tx.t128]]); gl.uniform1f(p.u('uMul'), Math.fround(0.5 * (1 - wc))); this.full();
        this.addw(this.T.s3, E, 1, C('#C9D6FF').map((v) => Math.fround(v) * Math.fround(0.09)));
        this.blurAdd(this.T.s3, 22 * k, 1, E, C('#9FB4F0').map((v) => Math.fround(v) * Math.fround(0.05)));
      }
      const nr = gradient2(P).map(([gx, gy]) => { const l = Math.hypot(-gy, gx) + 1e-6; return [-gy / l, gx / l]; });
      for (const [colr, ampB, ampC, off_] of [['#7FE3FF', 0.50, 0.55, -1], ['#FFC46B', 0.40, 0.42, 1]] as [string, number, number, number][]) {
        const cc = C(colr), pts: SplatI[] = [];
        for (let i = 0; i < n; i++) {
          const offB = 0.03 * S + 0.42 * trail_w * tt[i], offC = 0.05 * S * (0.4 + tt[i]), o_ = off_ * lerp(offB, offC, wc);
          const wB = ampB * (1 - tt[i]) ** 1.1 * (0.35 + 0.65 * sstep(0.0, 0.05, tt[i])), wC = ampC * (1 - tt[i]) ** 1.4, w = lerp(wB, wC, wc);
          pts.push([P[i][0] + nr[i][0] * o_, P[i][1] + nr[i][1] * o_, 0, 0, cc[0] * w, cc[1] * w, cc[2] * w, 0, 0, 0, 0, 0]);
        }
        this.zero(this.T.s1); this.splats(this.T.s1, pts);
        for (const [[sb, wb], [sc, wcc]] of [[[1.3 * k + 0.5, 1.6], [0.9 * k + 0.4, 1.5]], [[7 * k, 2.0], [5 * k, 1.5]], [[26 * k, 1.4], [18 * k, 1.0]]] as number[][][])
          this.blurAdd(this.T.s1, lerp(sb, sc, wc), Math.fround(lerp(wb, wcc, wc)), E);
      }
      if (wc < 1) {                                          // the glyphs along the first 60 %
        const Pg = P.slice(0, Math.trunc(n * 0.6)), scg = (k * S) / 380 * 2.2, G: Inst[] = [];
        for (const [kf, jx, jy, sz, rot, cell] of D.gtrail) {
          const kk = Math.trunc(Pg.length * kf), x = Pg[kk][0] + jx * scg, y = Pg[kk][1] + jy * scg;
          const size = ((sz * scg + 3) * 64) / 50, fade = 1 - kk / Pg.length / 0.45, amp = (0.3 * fade + 0.05) * (1 - wc);
          const R = Math.trunc(size * 0.75 + 2), x0 = Math.max(0, Math.trunc(x - R)), x1 = Math.min(W, Math.trunc(x + R + 1)), y0 = Math.max(0, Math.trunc(y - R)), y1 = Math.min(H, Math.trunc(y + R + 1));
          if (x0 >= x1 || y0 >= y1) continue;
          G.push([x0, x1, y0, y1, x, y, size, -rot, cell, amp, 0, 0, 0, 0, 0, 0]);
        }
        this.zero(this.T.s1); this.quads(this.P.glyph, this.T.s1, G, 'add', (p) => this.bind(p, [['uG', this.T.G0.tex], ['uAtlas', this.atlas]]));
        this.blurAdd(this.T.s1, 0.6, 1, E, C('#FFD49A'));
      }
    }
    // sparks behind the bird
    const pv = [-bsr.dv[1], bsr.dv[0]], nsp = 18 + (10 * S) / 200, G: Inst[] = [];
    D.sparks.forEach(([nr_, uu, sg, gold, a], kk) => {
      const w = Math.min(1, Math.max(0, nsp - kk)); if (w <= 0) return;
      const px = bsr.bc[0] + pv[0] * nr_ * S - bsr.dv[0] * uu * S, py = bsr.bc[1] + pv[1] * nr_ * S - bsr.dv[1] * uu * S;
      this.gauss(G, px, py, sg * k + 0.3, C(gold ? '#FFD49A' : '#9FEFFF'), a * w);
    });
    this.quads(this.P.gauss, E, G, 'add');
    this.addw(E, this.hdr, 1);
  }
  private iris(c: CloudCam, t: number, vp: [number, number]) {
    const gl = this.gl, D = this.D, k = this.W / 1920, s = this.camTravel(t), zA = D.IR_Z0[0] / Math.max(D.IR_Z0[0] - s, 1e-3), zB = D.IR_Z0[1] / Math.max(D.IR_Z0[1] - s, 1e-3);
    const layer = (mode: number, z: number, zb: number, dst: Target) => {
      const p = this.P.iris; this.to(this.T.s1); this.blend('none'); gl.useProgram(p.p); this.camU(p, c); this.bind(p, [['uT256', this.tx.t256], ['uT128', this.tx.t128]]);
      gl.uniform2f(p.u('uVP'), vp[0], vp[1]); gl.uniform1f(p.u('uZ'), z); gl.uniform1f(p.u('uK'), k); gl.uniform1i(p.u('uMode'), mode); this.full();
      const pz = this.P.zoom; this.to(dst); gl.useProgram(pz.p); this.bind(pz, [['uSrc', this.T.s1.tex]]);
      gl.uniform2f(pz.u('uRes'), this.W, this.H); gl.uniform2f(pz.u('uVP'), vp[0], vp[1]); gl.uniform1f(pz.u('uZB'), zb); this.full();
      this.to(this.hdr); this.blend('over'); const pc = this.P.copy; gl.useProgram(pc.p); this.bind(pc, [['uSrc', dst.tex]]); gl.uniform1f(pc.u('uA'), -1); this.full(); this.blend('none');
    };
    layer(0, zA, 0.06, this.T.IA); layer(1, zB, 2.5 * 0.06, this.T.IB);
    const pa = this.P.alc; this.to(this.T.al); gl.useProgram(pa.p); this.bind(pa, [['uA', this.T.IA.tex], ['uB', this.T.IB.tex]]); this.full();
    // droplets / flecks
    const W = this.W, H = this.H, pts: SplatI[] = [], cc = C('#DCE6FF');
    for (const [ang, rf, ext, amp] of D.drops) {
      const r0 = 0.72 * rf * zA, px = vp[0] + r0 * Math.SQRT2 * Math.cos(ang) * (W / 2), py = vp[1] + r0 * Math.SQRT2 * Math.sin(ang) * (H / 2);
      const qx = px + (px - vp[0]) * ext, qy = py + (py - vp[1]) * ext;
      const stx = (qx - px) / 39, sty = (qy - py) / 39;                    // np.linspace(p, q, 40)
      for (let i = 0; i < 40; i++) {
        const t2 = i === 39 ? 1 : i * (1 / 39), w = t2 * (1 - t2) * 4 * amp;
        pts.push([i === 39 ? qx : px + i * stx, i === 39 ? qy : py + i * sty, 0, 0, cc[0] * w, cc[1] * w, cc[2] * w, 0, 0, 0, 0, 0]);
      }
    }
    this.zero(this.T.s1); this.splats(this.T.s1, pts); this.blurAdd(this.T.s1, 0.7 * k + 0.3, 1, this.hdr);
    const pe = this.P.eal; this.to(this.hdr); this.blend('add'); gl.useProgram(pe.p); this.bind(pe, [['uE', this.T.E.tex], ['uAl', this.T.al.tex]]); this.full(); this.blend('none');
  }
  private bird(c: CloudCam, t: number) {
    const gl = this.gl, k = this.W / 1920, b = this.birdAt(t);
    if (b.scale < 0.01) return;
    // final30_cloud.top_pose: the back to the lens, the heading kept (until the landing; m32: until the pull-out, so the banked turn shows)
    const tp = this.m32 ? this.m32.top_pose : [35.4, 35.9];
    const w = 1 - sstep(tp[0], tp[1], t), V = nrm(sub(b.P, c.pos)), fv = dot(b.fw, V);
    const f2 = nrm([b.fw[0] - fv * V[0], b.fw[1] - fv * V[1], b.fw[2] - fv * V[2]]);
    const fw = nrm([0, 1, 2].map((i) => b.fw[i] * (1 - w) + f2[i] * w)), up0 = nrm([0, 1, 2].map((i) => b.up[i] * (1 - w) - V[i] * w));
    const F_ = nrm(fw), Uo = sub(up0, F_.map((v) => v * dot(up0, F_))), U_ = nrm(Uo), X_ = cross(U_, F_);
    const R = [[X_[0], U_[0], F_[0]], [X_[1], U_[1], F_[1]], [X_[2], U_[2], F_[2]]];
    this.blur(this.hdr, this.T.bs, 4 * k);
    this.blur(this.hdr, this.T.s2, 6 * k); this.to(this.T.rm); const pm = this.P.mean; gl.useProgram(pm.p); this.bind(pm, [['uSrc', this.T.s2.tex]]); this.full();
    this.copy(this.hdr, this.T.bo, 0);
    const env = this.D.bird_env, kc = env.key_cam as number[], light = nrm([0, 1, 2].map((i) => kc[0] * c.r[i] + kc[1] * c.u[i] - kc[2] * c.f[i]));
    this.ch.covA = true;
    this.ch.drawBird(this.T.bo, c, {P: b.P, R, MU: b.scale}, {spread: b.spread, tv: topView(c, b.P, R)}, env, light as V3, this.hdr, this.T.bs, this.T.rm, 4);
    this.ch.covA = false;
    const S = this.birdScreen(c, t).S;
    const pr = this.P.covr; this.to(this.T.s1); this.blend('none'); gl.useProgram(pr.p); this.bind(pr, [['uSrc', this.T.bo.tex]]); this.full();
    this.blur(this.T.s1, this.T.s2, 0.06 * S + 1); this.blur(this.T.s1, this.T.s3, 0.22 * S + 2);
    const ph = this.P.halo, dst = this.hdr === this.T.h1 ? this.T.h2 : this.T.h1;
    this.to(dst); gl.useProgram(ph.p); this.bind(ph, [['uOut', this.T.bo.tex], ['uH1', this.T.s2.tex], ['uH2', this.T.s3.tex]]); this.full();
    this.hdr = dst;
  }
  /** r30 续 19: 30.0–30.11 s out of the bank of cloud that hid the cut (final30_cloud.cut_cover, mode 1) */
  private cut(t: number, vp: [number, number]) {
    const gl = this.gl, p = this.P.cut, L = this.D.tiles['256'], W = this.W, H = this.H;
    this.to(this.hdr); this.blend('over'); gl.useProgram(p.p); this.bind(p, [['uTC', this.tx.t256]]);
    gl.uniform3i(p.u('uTL'), L.indexOf('ir_big'), L.indexOf('ir_mid'), L.indexOf('ir_nr'));
    gl.uniform2f(p.u('uRes'), W, H); gl.uniform2f(p.u('uVP'), vp[0], vp[1]); gl.uniform2f(p.u('uC'), CUT_C[0] * W, CUT_C[1] * H);
    gl.uniform1f(p.u('uK'), W / 1920); gl.uniform1f(p.u('uS'), 0); gl.uniform1f(p.u('uYF'), 0);
    // m32: the hole opens from the first frame and the bank streams outward faster (no still frames in the cut)
    const rh = this.m32 ? lerp(-0.45, 1.6, sstep(M32_CUT[0], M32_CUT[1], t)) : cutRhoH(t);
    const zz = this.m32 ? 1.0 / (1.0 - 0.85 * Math.min(Math.max((t - this.D.TC + 0.02) / 0.10, 0.0), 1.0)) : cutZoom(t, this.D.TC);
    gl.uniform1f(p.u('uZ'), zz); gl.uniform1f(p.u('uRh'), rh); gl.uniform1i(p.u('uMode'), 1);
    this.full(); this.blend('none');
  }
  /** r32 m32: one more layer of the cloud we fall through (the iris's two layers, zoomed by the distance travelled since it faded in) */
  private scud(c: CloudCam, t: number, vp: [number, number], L: {t: number; z0: number; zb: number}) {
    const a = sstep(L.t - 0.34, L.t - 0.12, t); if (a <= 0) return;
    const s = this.camTravel(t) - this.camTravel(L.t - 0.34);
    const zA = L.z0 / Math.max(L.z0 - s, 1e-3), zB = L.zb / Math.max(L.zb - s, 1e-3);
    if (zA > 14 && zB > 14) return;
    const gl = this.gl, k = this.W / 1920;
    const layer = (mode: number, z: number, zb: number, dst: Target) => {
      if (z > 14) return;
      const p = this.P.iris; this.to(this.T.s1); this.blend('none'); gl.useProgram(p.p); this.camU(p, c); this.bind(p, [['uT256', this.tx.t256], ['uT128', this.tx.t128]]);
      gl.uniform2f(p.u('uVP'), vp[0], vp[1]); gl.uniform1f(p.u('uZ'), z); gl.uniform1f(p.u('uK'), k); gl.uniform1i(p.u('uMode'), mode); this.full();
      const pz = this.P.zoom; this.to(dst); gl.useProgram(pz.p); this.bind(pz, [['uSrc', this.T.s1.tex]]);
      gl.uniform2f(pz.u('uRes'), this.W, this.H); gl.uniform2f(pz.u('uVP'), vp[0], vp[1]); gl.uniform1f(pz.u('uZB'), zb); this.full();
      this.to(this.hdr); this.blend('over'); const pf = this.P.fade; gl.useProgram(pf.p); this.bind(pf, [['uSrc', dst.tex]]); gl.uniform1f(pf.u('uW'), a); this.full(); this.blend('none');
    };
    layer(0, zA, 0.06 + 0.10 * Math.min(1, (zA - 1) / 3), this.T.IA); layer(1, zB, 2.5 * 0.06, this.T.IB);
  }
  // ---------------------------------------------------------------- a sub-frame, a frame
  sub(t: number, stop = '') {
    const tt = Math.max(t, this.D.TC), c = this.camAt(tt), k = this.W / 1920;
    this.hdr = this.T.h1;
    this.world(c, stop === 'ground', tt);
    if (stop === 'ground' || stop === 'world') return c;
    this.pondLife(c, tt); if (stop === 'life') return c;
    this.campfire(c); if (stop === 'fire') return c;
    this.footprints(c); if (stop === 'foot') return c;
    this.beam(c, lerp(25.0, 35.0, sstep(30.6, 32.6, tt)), 1.0 - this.D.EASE.beam * this.ease(tt)); if (stop === 'beam') return c;
    const vp = this.vpoint(c), bs = this.birdScreen(c, tt), ra = 1 - sstep(30.4, 31.2, tt);
    if (ra > 0) this.rays(c, vp, (Math.atan2(bs.bc[1] - vp[1], bs.bc[0] - vp[0]) * 180) / Math.PI, ra);
    if (stop === 'rays') return c;
    this.trail(c, tt); if (stop === 'trail') return c;
    if (tt < this.D.IRIS_END) this.iris(c, tt, vp);
    if (this.m32) for (const L of this.m32.scud) this.scud(c, tt, vp, L);
    if (stop === 'iris') return c;
    this.bird(c, tt); if (stop === 'bird') return c;
    if (tt < (this.m32 ? M32_CUT[1] : CUT_OPEN[1])) this.cut(tt, vp);
    void k; return c;
  }
  render(t: number, grain: boolean, seed: number, nsub = 0, out?: Target) {
    const gl = this.gl, n = nsub || this.D.mb.n, sh = this.D.mb.shutter, acc = this.T.acc;
    this.zero(acc);
    for (let kk = 0; kk < n; kk++) {
      const ts = n > 1 ? t + ((2 * kk - (n - 1)) * sh) / (2 * n) : t;
      this.sub(ts);
      const p = this.P.acc; this.to(acc); this.blend('add'); gl.useProgram(p.p); this.bind(p, [['uSrc', this.hdr.tex]]); gl.uniform1f(p.u('uW'), 1 / n); this.full(); this.blend('none');
    }
    const kb = 1 - this.D.EASE.bg * this.ease(t), bgk = (h: string) => [1, 3, 5].map((i) => roundHE(parseInt(h.slice(i, i + 2), 16) * kb) / 255);   // final30_cloud._bgk
    this.post.finish(acc.tex, {strength: 0.8, expo: 1, vignette: 0.3, grain: grain ? 0.012 : 0, seed, top: bgk(this.D.BG[0]), bot: bgk(this.D.BG[1]), out});
  }
  dumpStage(t: number, stage: string, ch: number) {
    const gl = this.gl;
    this.sub(t, stage === 'all' ? '' : stage);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, this.W, this.H); this.blend('none');
    const p = this.P.dump; gl.useProgram(p.p); this.bind(p, [['uSrc', this.hdr.tex]]); gl.uniform1i(p.u('uCh'), ch); this.full(); gl.finish();
  }
}
export function clipSeg(p0: number[], p1: number[], W: number, H: number, m = 2.0): [number[], number[]] | null {
  const [x0, y0] = p0, dx = p1[0] - x0, dy = p1[1] - y0; let u0 = 0, u1 = 1;
  for (const [p, q] of [[-dx, x0 + m], [dx, W + m - x0], [-dy, y0 + m], [dy, H + m - y0]]) {
    if (p === 0) { if (q < 0) return null; } else { const r = q / p; if (p < 0) u0 = Math.max(u0, r); else u1 = Math.min(u1, r); }
  }
  if (u0 > u1) return null;
  return [[x0 + u0 * dx, y0 + u0 * dy], [x0 + u1 * dx, y0 + u1 * dy]];
}
/** final30_cloud.resample: n points evenly by arc length (np.interp) */
export function resample(P: number[][], n: number): number[][] {
  const s = [0]; for (let i = 1; i < P.length; i++) s.push(s[i - 1] + Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]));
  const L = s[s.length - 1]; if (L < 1e-6) return Array.from({length: n}, () => [P[0][0], P[0][1]]);
  const out: number[][] = []; let j = 0;
  for (let i = 0; i < n; i++) {
    const u = i === n - 1 ? L : i * (L / (n - 1));
    while (j < s.length - 2 && s[j + 1] < u) j++;
    const ds = s[j + 1] - s[j], f = ds > 0 ? (u - s[j]) / ds : 0;
    out.push(u >= L ? [P[P.length - 1][0], P[P.length - 1][1]] : [P[j][0] + (P[j + 1][0] - P[j][0]) * f, P[j][1] + (P[j + 1][1] - P[j][1]) * f]);
  }
  return out;
}
/** np.gradient along axis 0 */
export function gradient2(P: number[][]): number[][] {
  const n = P.length; return P.map((_, i) => i === 0 ? [P[1][0] - P[0][0], P[1][1] - P[0][1]] : i === n - 1 ? [P[n - 1][0] - P[n - 2][0], P[n - 1][1] - P[n - 2][1]] :
    [(P[i + 1][0] - P[i - 1][0]) / 2, (P[i + 1][1] - P[i - 1][1]) / 2]);
}
