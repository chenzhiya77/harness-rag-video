/**
 * 第 30 轮 · 翠鸟和鱼（成片）：ch2_concept/final30_chars.py 的 GPU 版，同一套公式。
 * 每个像素 NS × NS 条光线：鸟身 / 鱼身是 SDF（球步进），翅膀、鳍是贴图平面（鱼的背鳍、臀鳍、尾鳍在弯过的正中面上，牛顿法求交），
 * 从前到后叠：L = Σ T a c + T_clear · 背景 + (T_all − T_clear) · 模糊背景（光透过羽毛是散开的）。
 * 只画角色的屏幕框（剪裁），读场景的 HDR（背景、模糊背景、背光图），写回：replace（测试）或 delta（运动模糊的子帧累加）。
 * 贴图是 8 位 PNG，按 OpenCV remap 的双线性（坐标按 1/32 取整、贴边）手动采样，和 Python 标准答案逐像素对得上。
 */
import {GL, Prog, Target, VS_FULL, bindTarget, imageTexture, program} from './glu';

export type V3 = [number, number, number];
export interface CharsData {
  bird: {
    PK: number; PZ0: number;
    loft: {z0: number; z1: number; n: number; yc: number[]; h: number[]; w: number[]};
    Z_LO: number; Z_HI: number;
    beak: {zb: number; zt: number; hb: number; yb: number; yt: number; wb: number};
    tail: {z0: number; z1: number; yc: number; hh0: number; hh1: number; w0: number; w1: number; r: number};
    bound: {c: V3; r: number}; root: V3; step: number;
    wing: {u0: number; u1: number; w0: number; w1: number; res: number; wrist: [number, number]; ub0: number; ub1: number; size: [number, number]};
    fold: {u0: number; u1: number; v0: number; v1: number; res: number; size: [number, number]};
  };
  fish: {
    FL: number; FZ_NOSE: number;
    table: {z0: number; z1: number; n: number; yc: number[]; h: number[]; w: number[]};
    FZ_LO: number; FZ_HI: number; bound: {c: V3; r: number};
    tex: {x0: number; x1: number; y0: number; y1: number; res: number; size: [number, number]};
    glyph: {px: number; cell: number; n: number; xs: number[]; ys: number[]; hs: number[]; br: number[]; text: string};
    paired: {O: V3; A1: V3; A2: V3; b: [number, number]; a1: [number, number]; a2: [number, number]; bb: [number, number, number, number]}[];
  };
}
export interface CamP {pos: V3; f: V3; r: V3; u: V3; F: number}
export interface PoseP {P: V3; R: number[][]; MU: number}   // R[i][j]: columns = local x (side), y (back), z (forward)
export interface BirdRig {spread: number; flap?: number; tv?: number; clip?: [number, number]; form?: number}   // tv: F7's top-view markings (r30 续 12); clip: (y0, +1 keep above / -1 below) (续 14)
/** final30_chars.top_view: how straight down the camera looks on the bird's back (smoothstep 0.80 .. 0.95 of the cosine) */
export function topView(cam: CamP, P: V3, R: number[][]) {
  const d = [P[0] - cam.pos[0], P[1] - cam.pos[1], P[2] - cam.pos[2]], n = Math.hypot(d[0], d[1], d[2]);
  const c = -(d[0] * R[0][1] + d[1] * R[1][1] + d[2] * R[2][1]) / n, t = Math.min(1, Math.max(0, (c - 0.80) / 0.15));
  return t * t * (3 - 2 * t);
}
export interface FishRig {bend_x?: number; bend_y?: number; swim?: number; phase?: number; mouth?: number; form?: number}   // form: the formation front (r30 续 14)
export type BirdEnv = Record<string, number | number[]>;
export type FishEnv = Record<string, number | number[]>;
export interface Images {
  wingA: TexImageSource; wingB: TexImageSource; wingC: TexImageSource; fold: TexImageSource; foldA: TexImageSource;
  finMed: TexImageSource; finPar: TexImageSource; finAlpha: TexImageSource; glyph: TexImageSource;
}

const ss = (a: number, b: number, x: number) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};
const add = (a: V3, b: V3): V3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const sub = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const mul = (a: V3, k: number): V3 => [a[0] * k, a[1] * k, a[2] * k];
const dot = (a: V3, b: V3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const mv = (M: number[][], v: number[]): V3 => [0, 1, 2].map((i) => M[i][0] * v[0] + M[i][1] * v[1] + M[i][2] * v[2]) as V3;

/** final30_chars.rig_params + wing_frames（鸟的两只翅膀：平面的根、展向、弦向、上表面法线，弯折、收弦、淡出） */
export function birdRig(spread: number, flap: number, root: V3) {
  const s = Math.min(1, Math.max(0, spread));
  const rp = {
    beta: 0.72 * ss(1.0, 0.35, s) * (1 - 0.3 * ss(0.35, 0.0, s)),
    chord: 1.0 - 0.5 * ss(0.75, 0.25, s),
    droop: 0.6 * ss(0.3, 0.0, s),
    fade: ss(0.08, 0.24, s),
  };
  const out = [];
  for (const side of [1, -1]) {
    const b = side * (1 - s) * 1.42, c = side * (-0.12 + 0.32 * s + flap), a = -side * rp.droop;
    const Ry = [[Math.cos(b), 0, Math.sin(b)], [0, 1, 0], [-Math.sin(b), 0, Math.cos(b)]];
    const Rz = [[Math.cos(c), -Math.sin(c), 0], [Math.sin(c), Math.cos(c), 0], [0, 0, 1]];
    const Rx = [[1, 0, 0], [0, Math.cos(a), -Math.sin(a)], [0, Math.sin(a), Math.cos(a)]];
    const mm = (A: number[][], B: number[][]) => A.map((r) => [0, 1, 2].map((j) => r[0] * B[0][j] + r[1] * B[1][j] + r[2] * B[2][j]));
    const R = mm(mm(Ry, Rz), Rx);
    out.push({side, root: [side * root[0], root[1], root[2]] as V3, eu: mv(R, [side, 0, 0]), ew: mv(R, [0, 0, 1]), nu: mv(R, [0, 1, 0]), ...rp});
  }
  return out;
}

const COMMON = `#version 300 es
precision highp float;
precision highp int;
out vec4 o;
uniform vec2 uRes;            // W, H (image rows from the top)
uniform int uNS;
uniform vec3 uCamPos, uCamF, uCamR, uCamU;
uniform float uFoc;
uniform vec3 uP, uRX, uRY, uRZ;  // pose: world = P + MU * (x RX + y RY + z RZ)
uniform float uMU;
uniform sampler2D uBg, uBs, uRm;
uniform int uMode;            // 0 replace (composite), 1 delta * uWeight (additive)
uniform int uCovA;            // mode 0: 1 = the coverage (1 - clear transmittance, sub-sample mean) in alpha, 0 = alpha 1
uniform float uWeight;
const float INF = 1e30;
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 lin(vec3 c) { return pow(c, vec3(2.2)); }
// OpenCV remap, INTER_LINEAR + BORDER_REPLICATE on an 8-bit image: xy in pixel-centre coords, rounded to 1/32
vec4 samp(sampler2D t, vec2 xy) {
  ivec2 sz = textureSize(t, 0);
  vec2 q = floor(xy * 32.0 + 0.5);
  vec2 i0 = floor(q / 32.0); vec2 fr = (q - i0 * 32.0) / 32.0;
  ivec2 a = clamp(ivec2(i0), ivec2(0), sz - 1), b = clamp(ivec2(i0) + 1, ivec2(0), sz - 1);
  vec4 c00 = texelFetch(t, ivec2(a.x, a.y), 0), c10 = texelFetch(t, ivec2(b.x, a.y), 0);
  vec4 c01 = texelFetch(t, ivec2(a.x, b.y), 0), c11 = texelFetch(t, ivec2(b.x, b.y), 0);
  return mix(mix(c00, c10, fr.x), mix(c01, c11, fr.x), fr.y);
}
// same, the texels linearised first (sRGB-stored colour, Python interpolates the linear values)
vec4 sampLin(sampler2D t, vec2 xy) {
  ivec2 sz = textureSize(t, 0);
  vec2 q = floor(xy * 32.0 + 0.5);
  vec2 i0 = floor(q / 32.0); vec2 fr = (q - i0 * 32.0) / 32.0;
  ivec2 a = clamp(ivec2(i0), ivec2(0), sz - 1), b = clamp(ivec2(i0) + 1, ivec2(0), sz - 1);
  vec4 c00 = texelFetch(t, ivec2(a.x, a.y), 0), c10 = texelFetch(t, ivec2(b.x, a.y), 0);
  vec4 c01 = texelFetch(t, ivec2(a.x, b.y), 0), c11 = texelFetch(t, ivec2(b.x, b.y), 0);
  c00.rgb = lin(c00.rgb); c10.rgb = lin(c10.rgb); c01.rgb = lin(c01.rgb); c11.rgb = lin(c11.rgb);
  return mix(mix(c00, c10, fr.x), mix(c01, c11, fr.x), fr.y);
}
// a 1 x n RGBA32F table, linear between entries (np.interp on a uniform grid)
vec4 tab(sampler2D t, float z, float z0, float z1, int n) {
  float fi = (z - z0) / (z1 - z0) * float(n - 1);
  int i = int(floor(fi)); i = clamp(i, 0, n - 2); float f = clamp(fi - float(i), 0.0, 1.0);
  return mix(texelFetch(t, ivec2(i, 0), 0), texelFetch(t, ivec2(i + 1, 0), 0), f);
}
vec3 camRay(vec2 sxy) {
  float dx = (sxy.x - uRes.x * 0.5) / uFoc, dy = -(sxy.y - uRes.y * 0.5) / uFoc;
  return normalize(uCamF + dx * uCamR + dy * uCamU);
}
vec3 toLocal(vec3 v) { return vec3(dot(v, uRX), dot(v, uRY), dot(v, uRZ)); }
vec3 toWorld(vec3 v) { return v.x * uRX + v.y * uRY + v.z * uRZ; }
// front-to-back composite of up to 8 layers (t, a, colour, tau)
struct Lay { float t; float a; vec3 c; vec3 tau; };
vec3 compositeLayers(Lay L[8], int n, vec3 Bg, vec3 Bs, out float tclr) {
  for (int i = 1; i < 8; i++) {           // insertion sort by t
    if (i >= n) break;
    Lay k = L[i]; int j = i - 1;
    while (j >= 0 && L[j].t > k.t) { L[j + 1] = L[j]; j--; }
    L[j + 1] = k;
  }
  vec3 acc = vec3(0.0), Tall = vec3(1.0); float Tc = 1.0;
  for (int i = 0; i < 8; i++) {
    if (i >= n) break;
    if (L[i].t >= INF * 0.5) continue;
    float a = L[i].a;
    acc += Tall * a * L[i].c;
    Tall *= (1.0 - a + a * L[i].tau); Tc *= (1.0 - a);
  }
  tclr = Tc;
  return acc + Tc * Bg + max(Tall - vec3(Tc), vec3(0.0)) * Bs;
}
`;

const BIRD_FS = COMMON + `
uniform sampler2D uLoft, uWA, uWB, uWC, uFold, uFoldA;
uniform float uLz0, uLz1, uZLO, uZHI, uPK, uPZ0; uniform int uLn;
uniform float uBzb, uBzt, uBhb, uByb, uByt, uBwb;
uniform float uTz0, uTz1, uTyc, uThh0, uThh1, uTw0, uTw1, uTr;
uniform vec3 uBoundC; uniform float uBoundR, uStep;
uniform float uWU0, uWU1, uWW0, uWW1, uWRES, uUB0, uUB1; uniform vec2 uW0;
uniform float uFU0, uFV1, uFRES;
// rig (2 wings)
uniform vec3 uRoot[2], uEu[2], uEw[2], uNu[2]; uniform float uBeta, uChord, uFade;
// env
uniform vec3 uSky, uGnd, uKey, uLight, uGlowBelly, uGlowBack, uWingUp, uWingDn;
uniform float uAmbSky, uHemi, uAmbGnd, uKeyAmp, uGlow, uRimBg, uRimKey, uDetail, uWingGlow, uEdgeBg, uTau, uGlowNdv, uPillow;
uniform float uTV;                                         // r30 续 12: F7's kingfisher from above (final30_chars.top_marks), 0 .. 1
uniform vec2 uClip;                                        // r30 续 14: (y0, side): keep the world above (+1) / below (-1) y0; side 0 = off
uniform float uFormB;                                      // r30 续 18: the bird forms beak first (front 0 beak .. 1 tail); < -0.9: formed
float formMaskB(float X, float Y) {
  float nzz = 0.5 + 0.25 * sin(37.0 * X + 11.0 * Y) + 0.25 * sin(23.0 * X - 41.0 * Y + 1.7);
  return ss(uFormB + 0.18, uFormB - 0.18, X + 0.16 * (nzz - 0.5));
}
// patches (z0, y0, x0) + (PK rU, PK rV, rx) + angle cos/sin + soft
uniform vec3 uPc[6], uPr[6]; uniform vec2 uPa[6];
const vec3 cy_d = vec3(0.004560, 0.127530, 0.267358), cy_m = vec3(0.024223, 0.404541, 0.680020), cy_l = vec3(0.215764, 0.774227, 1.0), azure = vec3(0.487765, 0.940601, 1.0);
const vec3 am_d = vec3(0.592438, 0.116576, 0.009696), am_m = vec3(1.0, 0.442323, 0.073828), am_l = vec3(1.0, 0.751895, 0.388910);
const vec3 cream = vec3(1.0, 0.899384, 0.766744), ink = vec3(0.003697, 0.002932, 0.010398);

vec3 loftAt(float z) { return tab(uLoft, clamp(z, uZLO, uZHI), uLz0, uLz1, uLn).xyz; }  // yc, h, w (clamped z)
float sdLoft(vec3 p) {
  float zc = clamp(p.z, uZLO, uZHI); vec3 s = tab(uLoft, zc, uLz0, uLz1, uLn).xyz;
  float yc = s.x, h = max(s.y, 0.03), w = max(s.z, 0.03);
  float qx = p.x / w, qy = (p.y - yc) / h;
  float k0 = sqrt(qx * qx + qy * qy), k1 = sqrt((qx / w) * (qx / w) + (qy / h) * (qy / h));
  float d = k0 * (k0 - 1.0) / max(k1, 1e-9); float dz = abs(p.z - zc);
  return dz > 0.0 ? sqrt(max(d, 0.0) * max(d, 0.0) + dz * dz) : d;
}
float sdBeak(vec3 p) {
  float s = clamp((p.z - uBzb) / (uBzt - uBzb), 0.0, 1.0);
  float e = sqrt((p.x / uBwb) * (p.x / uBwb) + pow((p.y - (uByb + (uByt - uByb) * s)) / uBhb, 2.0));
  return max((e - (1.0 - s)) * 0.11, max(uBzb - p.z, p.z - uBzt));
}
float sdTail(vec3 p) {
  float zc = (uTz0 + uTz1) * 0.5, hl = (uTz1 - uTz0) * 0.5;
  float f = clamp((uTz1 - p.z) / (2.0 * hl), 0.0, 1.0);
  float bx = uTw0 + (uTw1 - uTw0) * f, hh = uThh0 + (uThh1 - uThh0) * f;
  vec3 q = vec3(abs(p.x) - (bx - uTr), abs(p.y - uTyc) - max(hh - uTr, 0.005), abs(p.z - zc) - (hl - uTr));
  return length(max(q, 0.0)) + min(max(q.x, max(q.y, q.z)), 0.0) - uTr;
}
float smin(float a, float b, float k) { float h = clamp(0.5 + 0.5 * (b - a) / k, 0.0, 1.0); return b * (1.0 - h) + a * h - k * h * (1.0 - h); }
float sdBird(vec3 p) { return smin(smin(sdLoft(p), sdTail(p), 0.12), sdBeak(p), 0.06); }

float ell2(vec3 Pm, int i) {
  vec3 c = uPc[i], r = uPr[i]; vec2 cs = uPa[i];
  float dz = Pm.z - c.x, dy = Pm.y - c.y;
  float a = (dz * cs.x + dy * cs.y) / r.x, b = (-dz * cs.y + dy * cs.x) / r.y, e = (Pm.x - c.z) / r.z;
  float soft = i == 5 ? 0.12 : 0.15;
  return ss(1.0 + soft, 1.0 - soft, sqrt(a * a + b * b + e * e));
}
float chordAt(float u, float chord) { return 1.0 - (1.0 - chord) * (0.35 + 0.65 * ss(0.4, 1.7, u)); }
vec2 unbend(float uu, float ww) {
  float hu = uu, hw = ww;
  if (uBeta > 1e-6) {
    float pu = uu - uW0.x, pw = ww - uW0.y, L = uUB1 - uUB0;
    for (int k = 0; k < 6; k++) {
      float t = clamp((hu - uUB0) / L, 0.0, 1.0); float th = uBeta * t * t * (3.0 - 2.0 * t); float dth = uBeta * 6.0 * t * (1.0 - t) / L;
      float c = cos(th), s = sin(th);
      float f = uW0.x + c * pu - s * pw - hu; float df = -dth * (s * pu + c * pw) - 1.0;
      hu = hu - f / df;
    }
    float t = clamp((hu - uUB0) / L, 0.0, 1.0); float th = uBeta * t * t * (3.0 - 2.0 * t);
    hw = uW0.y + sin(th) * pu + cos(th) * pw;
  }
  if (uChord < 1.0) hw = uW0.y + (hw - uW0.y) / chordAt(hu, uChord);
  return vec2(hu, hw);
}

vec3 shadeBody(vec3 Pb, vec3 Nl, vec3 Dw, float Rm) {
  vec3 Nw = normalize(toWorld(Nl)); vec3 Vw = -Dw;
  float det = uDetail;
  if (uPillow > 0.0) Nw = normalize(Nw + uPillow * Vw);
  float x = Pb.x, y = Pb.y, z = Pb.z; vec3 Pm = vec3(abs(x), y, z);
  float U = (z - uPZ0) / uPK, V = y / uPK;
  float split = 0.016 - 0.034 * clamp((U - 0.16) / 0.52, 0.0, 1.0) + 0.022 * ss(0.20, 0.30, U) * ss(0.64, 0.50, U);
  float back = ss(-0.010, 0.012, V - split);
  float vb = clamp((split - V) / 0.09, 0.0, 1.0);
  vec3 belly = mix(mix(am_l, am_m, ss(0.0, 0.5, vb)), am_d, ss(0.5, 1.0, vb)) * 0.85 + am_m * 0.15;
  belly = mix(am_m * 0.85 + am_d * 0.15, belly, det);
  float crown = ss(0.50, 0.56, U) * ss(0.088, 0.108, V);
  float bars = 0.5 + 0.5 * sin(U * 420.0 + V * 60.0 + 6.0 * sin(x * 7.0));
  vec3 backc = mix(cy_m, cy_d * (0.72 + 0.28 * bars) + cy_l * (0.20 * bars), crown);
  vec3 lf = loftAt(z); float yc = lf.x, h = max(lf.y, 0.03), w = max(lf.z, 0.03);
  float stripe = ss(0.42, 0.14, abs(x) / w) * ss(0.35, 0.75, (y - yc) / h) * ss(0.15, 0.22, U) * ss(0.56, 0.48, U);
  backc = mix(backc, azure, stripe);
  vec3 alb = mix(belly, backc, back);
  float tailm = ss(0.215, 0.185, U);
  alb = mix(alb, cy_d * 0.9 + cy_m * 0.1 * ss(0.03, 0.05, V), tailm);
  float foldA = 1.0 - uFade;
  if (foldA > 0.0) {
    vec2 fxy = vec2((U - uFU0) * uFRES, (uFV1 - V) * uFRES);
    vec3 fc = sampLin(uFold, fxy).rgb; float fa = samp(uFoldA, fxy).r;
    alb = mix(alb, fc, fa * ss(0.30, 0.60, abs(Nl.x)) * foldA);
  }
  vec3 pcol[5]; pcol[0] = cream; pcol[1] = cy_d * 1.2; pcol[2] = am_m; pcol[3] = am_l; pcol[4] = cream;
  for (int i = 0; i < 5; i++) alb = mix(alb, pcol[i], ell2(Pm, i));
  float eye = ell2(Pm, 5);
  float beak = ss(0.004, 0.0, sdBeak(Pb));
  float sb = clamp((z - uBzb) / (uBzt - uBzb), 0.0, 1.0); float cl = uByb + (uByt - uByb) * sb;
  float ridge = ss(0.05, 0.0, abs(x)) * (y > cl ? 1.0 : 0.0);
  vec3 beakc = ink + vec3(0.089194, 0.086901, 0.111299) * (0.45 * ridge * det) + am_d * (0.25 * det * ss(uPZ0 + uPK * 0.76, uPZ0 + uPK * 0.72, z) * (y < cl - 0.03 ? 1.0 : 0.0));
  alb = mix(alb, ink, eye);
  alb = mix(alb, beakc, beak);
  float stTop = 0.0;
  if (uTV > 0.0) {                                         // amber flanks from the shoulders forward, a narrow bright azure stripe, orange cheeks
    float sx = abs(x) / w, up = (y - yc) / h, keep = (1.0 - max(eye, beak)) * uTV;
    float flank = ss(0.74, 0.90, sx) * ss(-0.35, 0.00, up) * ss(0.30, 0.38, U) * ss(0.64, 0.58, U);
    float st = ss(0.20, 0.07, sx) * ss(0.30, 0.70, up) * ss(0.22, 0.30, U) * ss(0.62, 0.56, U);
    float ch = ss(0.45, 0.70, sx) * ss(-0.20, 0.15, up) * ss(0.95, 0.65, up) * ss(1.0, 0.55, abs(U - 0.622) / 0.035);
    alb = mix(alb, am_m, flank * keep); alb = mix(alb, azure, st * keep); alb = mix(alb, am_m, ch * keep);
    stTop = st * keep;
  }
  float glowB = 1.0 - max(eye, beak);
  back = max(back, tailm);
  float ndv = clamp(dot(Nw, Vw), 0.0, 1.0);
  vec3 emis = mix(uGlowBelly, uGlowBack, back) * (glowB * ((1.0 - uGlowNdv) + uGlowNdv * ndv) * uGlow) + azure * (0.40 * stTop);
  vec3 amb = uSky * (uAmbSky * ((1.0 - uHemi) + uHemi * (0.55 + 0.45 * Nw.y))) + uGnd * (uAmbGnd * clamp(-Nw.y, 0.0, 1.0));
  float lam = clamp(dot(Nw, uLight), 0.0, 1.0);
  vec3 dif = uKey * (uKeyAmp * lam);
  vec3 rimb = uKey * (uRimBg * Rm * pow(1.0 - ndv, 6.0));
  vec3 col = alb * (amb + dif) + emis + rimb * ((0.35 + 0.65 * (1.0 - beak)) * (1.0 - 0.5 * tailm));
  if (uRimKey > 0.0) col += vec3(0.796917, 0.891262, 1.0) * (uRimKey * pow(ss(0.25, 0.9, 1.0 - ndv), 1.5) * lam);
  if (det > 0.0) { vec3 hv = normalize(uLight + Vw); float spec = pow(clamp(dot(Nw, hv), 0.0, 1.0), 60.0); col += vec3(det * 4.0 * eye * spec); }
  return col;
}

Lay wingLayer(int k, vec3 Ol, vec3 Dl, vec3 Dw, float Rm) {
  Lay L; L.t = INF; L.a = 0.0; L.c = vec3(0.0); L.tau = vec3(0.0);
  vec3 nn = uNu[k], root = uRoot[k];
  float den = dot(Dl, nn); float tw = dot(root - Ol, nn) / (abs(den) < 1e-9 ? 1e-9 : den);
  vec3 q = Ol + tw * Dl - root; float uu = dot(q, uEu[k]), ww = dot(q, uEw[k]);
  vec2 h = unbend(uu, ww);
  bool ok = tw > 0.0 && h.x > uWU0 && h.x < uWU1 && h.y > uWW0 && h.y < uWW1;
  if (!ok) return L;
  vec2 txy = vec2((h.x - uWU0) * uWRES, (uWW1 - h.y) * uWRES);
  vec3 s1 = samp(uWA, txy).rgb, s2 = samp(uWB, txy).rgb; float marg = samp(uWC, txy).r;
  float aw = clamp(s1.r, 0.0, 1.0) * uFade; float Ly = s1.g * 8.0, sh = s1.b, dist = s2.r * 0.25, covs = s2.g, spots = s2.b;
  vec3 nuw = toWorld(nn); bool up = dot(Dw, nuw) < 0.0; vec3 nf = up ? nuw : -nuw;
  vec3 albw = (up ? uWingUp : uWingDn) * (1.0 - 0.25 * sh);
  albw = mix(albw, cy_m * 0.9 + cy_l * 0.1, covs * 0.6);
  if (uDetail > 0.0) {
    vec3 dl = vec3(0.032876, 0.487765, 0.751895) * covs + vec3(0.001963, 0.065754, 0.157281) * (1.0 - covs);
    dl = mix(dl, cy_l, marg); dl *= (1.0 - 0.25 * sh);
    dl = mix(dl, vec3(0.592438, 0.932277, 1.0), spots * 0.55);
    albw = mix(albw, up ? dl : dl * 0.55 + cy_d * 0.2, uDetail);
  }
  vec3 ambw = uSky * (uAmbSky * ((1.0 - uHemi) + uHemi * (0.55 + 0.45 * nf.y))) + uGnd * (uAmbGnd * clamp(-nf.y, 0.0, 1.0));
  float lam = clamp(dot(nf, uLight), 0.0, 1.0);
  float edge = exp(-dist / 0.022);
  vec3 colw = albw * (ambw + uKey * (uKeyAmp * lam)) + cy_m * ((0.045 + 0.03 * covs) * uWingGlow) + uKey * (uEdgeBg * Rm * edge);
  if (uRimKey > 0.0) colw += vec3(0.796917, 0.891262, 1.0) * (uRimKey * 0.8 * edge * lam);
  vec3 tau = (0.035 * exp(-0.9 * max(Ly - 1.0, 0.0)) * (1.0 - 0.6 * sh) + 0.06 * edge) * vec3(0.55, 0.9, 1.0) * uTau;
  if (aw > 0.002) { L.t = tw; L.a = aw; L.c = colw; L.tau = tau; }
  return L;
}

void main() {
  vec2 px = vec2(floor(gl_FragCoord.x), uRes.y - 1.0 - floor(gl_FragCoord.y));
  ivec2 ip = ivec2(px);
  vec3 Bg = texelFetch(uBg, ivec2(ip.x, int(uRes.y) - 1 - ip.y), 0).rgb;
  vec3 Bs = texelFetch(uBs, ivec2(ip.x, int(uRes.y) - 1 - ip.y), 0).rgb;
  float Rm = texelFetch(uRm, ivec2(ip.x, int(uRes.y) - 1 - ip.y), 0).r;
  vec3 Ol = toLocal(uCamPos - uP) / uMU;
  vec3 acc = vec3(0.0); float covAcc = 0.0;
  for (int gy = 0; gy < 8; gy++) {
    if (gy >= uNS) break;
    for (int gx = 0; gx < 8; gx++) {
      if (gx >= uNS) break;
      vec3 Dw = camRay(px + (vec2(float(gx), float(gy)) + 0.5) / float(uNS));
      vec3 Dl = toLocal(Dw);
      Lay L[8]; int n = 0;
      // body: sphere trace inside the bounding sphere
      vec3 oc = Ol - uBoundC; float bq = dot(Dl, oc); float disc = bq * bq - (dot(oc, oc) - uBoundR * uBoundR);
      float thit = INF;
      if (disc > 0.0) {
        float sq = sqrt(disc); float tq = max(-bq - sq, 0.0), tx = -bq + sq;
        for (int it = 0; it < 220; it++) {
          float d = sdBird(Ol + tq * Dl);
          tq += uStep * d;
          if (d < 1.5e-3) { thit = tq; break; }
          if (tq > tx) break;
        }
      }
      Lay body; body.t = INF; body.a = 0.0; body.c = vec3(0.0); body.tau = vec3(0.0);
      if (thit < INF * 0.5) {
        vec3 Pb = Ol + thit * Dl; const float e = 2e-3;
        vec3 Nl = vec3(sdBird(Pb + vec3(e, 0, 0)) - sdBird(Pb - vec3(e, 0, 0)), sdBird(Pb + vec3(0, e, 0)) - sdBird(Pb - vec3(0, e, 0)), sdBird(Pb + vec3(0, 0, e)) - sdBird(Pb - vec3(0, 0, e)));
        Nl = Nl / (length(Nl) + 1e-12);
        body.t = thit; body.a = 1.0; body.c = shadeBody(Pb, Nl, Dw, Rm);
      }
      L[n++] = body;
      if (uFade > 0.0) { L[n++] = wingLayer(0, Ol, Dl, Dw, Rm); L[n++] = wingLayer(1, Ol, Dl, Dw, Rm); }
      if (uClip.y != 0.0) for (int q = 0; q < 8; q++) {
        if (q >= n) break;
        float tl = L[q].t < INF * 0.5 ? L[q].t : 0.0, yw = uP.y + uMU * toWorld(Ol + tl * Dl).y;
        L[q].a *= (yw - uClip.x) * uClip.y > 0.0 ? 1.0 : 0.0;
      }
      if (uFormB > -0.9) for (int q = 0; q < 8; q++) {
        if (q >= n) break;
        float tl = L[q].t < INF * 0.5 ? L[q].t : 0.0; vec3 Q = Ol + tl * Dl;
        float f_ = formMaskB(1.0 - (Q.z - uPZ0) / uPK, -Q.y / uPK);
        if (q == 0) L[q].c += vec3(1.0, 0.459080, 0.0600316) * (0.55 * 4.0 * f_ * (1.0 - f_));
        L[q].a *= f_;
      }
      float tc; acc += compositeLayers(L, n, Bg, Bs, tc); covAcc += 1.0 - tc;
    }
  }
  vec3 c = acc / float(uNS * uNS);
  o = uMode == 0 ? vec4(c, uCovA == 1 ? covAcc / float(uNS * uNS) : 1.0) : vec4((c - Bg) * uWeight, 0.0);   // r30 续 9: the coverage in alpha (the pond holds the bloom back on the bird)
}
`;

const FISH_FS = COMMON + `
uniform sampler2D uTab, uMed, uPar, uFinA, uGlyph;
uniform float uTz0, uTz1, uFZLO, uFZHI, uFL, uFZN; uniform int uTn;
uniform vec3 uBoundC; uniform float uBoundR, uStep;
uniform float uFX0, uFX1, uFY0, uFY1, uFXRES;
uniform float uGxs[14], uGys[14], uGhs[14], uGbr[14]; uniform float uGpx, uGcell;
uniform float uBendX, uBendY, uSwim, uPhase, uMouth;
uniform vec3 uPO[4], uPA1[4], uPA2[4]; uniform vec2 uPb[4], uPa1[4], uPa2[4]; uniform vec4 uPbb[4];
uniform float uAmbTop, uAmbBot, uKeyAmp, uRim, uGold, uFinLit; uniform vec3 uLight, uRimCol, uTint, uFog;

vec3 warp(vec3 p) {
  float t = clamp((uFZN - p.z) / uFL, 0.0, 1.2); float f = uFL * 0.12 * t * t;
  float xc = uBendX * f + uSwim * uFL * 0.06 * pow(t, 1.6) * sin(6.283185307179586 * (0.9 * t) - uPhase);
  float yc = -uBendY * f;
  return vec3(p.x - xc, p.y - yc, p.z);
}
float sdStraight(vec3 q) {
  float zc = clamp(q.z, uFZLO, uFZHI); vec3 s = tab(uTab, zc, uTz0, uTz1, uTn).xyz;
  float yc = s.x, h = max(s.y, 0.012), w = max(s.z, 0.008);
  float qx = q.x / w, qy = (q.y - yc) / h;
  float k0 = sqrt(qx * qx + qy * qy), k1 = sqrt((qx / w) * (qx / w) + (qy / h) * (qy / h));
  float d = k0 * (k0 - 1.0) / max(k1, 1e-9); float dz = abs(q.z - zc);
  return dz > 0.0 ? sqrt(max(d, 0.0) * max(d, 0.0) + dz * dz) : d;
}
float sdFish(vec3 p) { return sdStraight(warp(p)); }
vec3 srgb(float r, float g, float b) { return vec3(r, g, b) / 255.0; }
float ellF(float X, float Y, float cx, float cy, float rx, float ry) { float d = length(vec2((X - cx) / rx, (Y - cy) / ry)); return clamp((1.0 - d) / 0.25, 0.0, 1.0); }
vec3 glyphs(float X, float Y, float side) {
  vec3 o3 = vec3(0.0);
  float k0f = clamp(roundEven((X - uGxs[0]) / (uGxs[1] - uGxs[0])), 0.0, 13.0); int k0 = int(k0f);
  for (int dk = -1; dk <= 1; dk++) {
    int k = clamp(k0 + dk, 0, 13);
    float u = (X - uGxs[k]) / uGhs[k] * side, v = (Y - uGys[k]) / uGhs[k];
    float inside = (abs(u) < 0.62 && abs(v) < 0.62) ? 1.0 : 0.0;
    float ch = side > 0.0 ? float(k) : float(13 - k);
    float px = ch * uGcell + (0.5 + u * uGpx / uGcell) * uGcell, py = (0.5 + v * uGpx / uGcell) * uGcell;
    vec3 g = samp(uGlyph, vec2(px - 0.5, py - 0.5)).rgb * (inside * uGbr[k]);
    o3 = max(o3, g);
  }
  return o3;
}
// fish9's colours at side-view coords -> (linear albedo, glyph, glow, eye)
vec3 fishAlbedo(float X, float Y, float side, out float gl, out float glow) {
  float split = 0.012 + 0.02 * clamp(X, 0.0, 1.0);
  float tb = clamp((Y - split) / 0.05 + 0.5, 0.0, 1.0);
  float tback = clamp(-Y / 0.12, 0.0, 1.0);
  vec3 back = srgb(47., 192., 232.) * (1.0 - pow(tback, 0.8)) + srgb(10., 79., 134.) * pow(tback, 0.8);
  float bl = clamp((Y - 0.03) / 0.08, 0.0, 1.0);
  vec3 belly = srgb(232., 112., 30.) * (1.0 - bl) + srgb(255., 178., 90.) * bl;
  vec3 col = back * (1.0 - tb) + belly * tb;
  float sheen = 0.5 + 0.5 * sin(X * 46.0 + Y * 18.0);
  col += srgb(154., 244., 255.) * (0.10 * sheen * (1.0 - tb) * clamp(1.0 - tback * 1.2, 0.0, 1.0));
  float sx = X * 70.0, sy = Y * 70.0 + 0.5 * sin(X * 35.0);
  float cell = length(vec2(fract(sx) - 0.5, fract(sy)));
  float scl = clamp(1.0 - abs(cell - 0.48) / 0.08, 0.0, 1.0) * clamp((X - 0.18) / 0.06, 0.0, 1.0) * clamp((0.84 - X) / 0.05, 0.0, 1.0);
  col *= (1.0 - 0.10 * scl);
  float m = ellF(X, Y, 0.125, 0.012, 0.050, 0.030); col = col * (1.0 - m) + srgb(240., 138., 44.) * m;
  m = ellF(X, Y, 0.07, 0.042, 0.055, 0.022) * clamp((Y - 0.018) / 0.02, 0.0, 1.0); col = col * (1.0 - m) + srgb(244., 241., 230.) * m;
  m = ellF(X, Y, 0.178, -0.022, 0.011, 0.014); col = col * (1.0 - m) + srgb(234., 246., 244.) * m;
  float crown = clamp((-Y - 0.01) / 0.03, 0.0, 1.0) * clamp((0.2 - X) / 0.05, 0.0, 1.0);
  col = col * (1.0 - 0.5 * crown) + srgb(30., 143., 203.) * (0.5 * crown);
  float gill = clamp(1.0 - abs(length(vec2((X - 0.10) / 1.0, (Y - 0.005) / 1.35)) - 0.088) / 0.004, 0.0, 1.0) * (X > 0.12 ? 1.0 : 0.0) * (abs(Y) < 0.08 ? 1.0 : 0.0);
  col *= (1.0 - 0.35 * gill);
  vec2 a_ = vec2(0.0, 0.004), b_ = vec2(0.045, 0.012 + uMouth); vec2 P = vec2(X, Y);
  float tt = clamp(dot(P - a_, b_ - a_) / dot(b_ - a_, b_ - a_), 0.0, 1.0);
  float dm = length(P - (a_ + tt * (b_ - a_))); float mth = ss(0.0032, 0.0018, dm) * 0.86;
  col = col * (1.0 - mth) + srgb(60., 30., 20.) * mth;
  float er = 0.021; float de = length(vec2(X - 0.072, Y + 0.018));
  float ring = ss(er * 1.25 + 0.0015, er * 1.25 - 0.0015, de), pup = ss(er + 0.0012, er - 0.0012, de);
  col = col * (1.0 - ring) + srgb(236., 200., 120.) * ring;
  col = col * (1.0 - pup) + srgb(12., 14., 20.) * pup;
  float hl = ss(1.05, 0.9, length(vec2((X - (0.072 - 0.30 * er)) / (0.25 * er), (Y - (-0.018 - 0.40 * er)) / (0.25 * er))));
  col = col * (1.0 - hl) + srgb(240., 250., 255.) * hl;
  vec3 g = glyphs(X, Y, side);
  float body = ss(0.86, 0.80, X); float inkm = g.g * body;
  col = col * (1.0 - 0.55 * inkm) + srgb(122., 74., 16.) * (0.55 * inkm);
  gl = g.r * body; glow = g.b * body;
  return pow(clamp(col, 0.0, 1.0), vec3(2.2));
}

uniform float uForm;                                       // r30 续 14: the formation front (nose 0 .. tail 1); < -0.9: formed
float formMask(float X, float Y) {
  float nzz = 0.5 + 0.25 * sin(37.0 * X + 11.0 * Y) + 0.25 * sin(23.0 * X - 41.0 * Y + 1.7);
  return ss(uForm + 0.18, uForm - 0.18, X + 0.16 * (nzz - 0.5));
}
void main() {
  vec2 px = vec2(floor(gl_FragCoord.x), uRes.y - 1.0 - floor(gl_FragCoord.y));
  ivec2 ip = ivec2(px);
  vec3 Bg = texelFetch(uBg, ivec2(ip.x, int(uRes.y) - 1 - ip.y), 0).rgb;
  vec3 Ol = toLocal(uCamPos - uP) / uMU;
  vec3 acc = vec3(0.0);
  vec3 gold = vec3(1.0, 0.459080, 0.060032);
  bool forming = uForm > -0.9;
  for (int gy = 0; gy < 8; gy++) {
    if (gy >= uNS) break;
    for (int gx = 0; gx < 8; gx++) {
      if (gx >= uNS) break;
      vec3 Dw = camRay(px + (vec2(float(gx), float(gy)) + 0.5) / float(uNS));
      vec3 Dl = toLocal(Dw);
      Lay L[8]; int n = 0;
      vec3 oc = Ol - uBoundC; float bq = dot(Dl, oc); float disc = bq * bq - (dot(oc, oc) - uBoundR * uBoundR);
      float thit = INF;
      if (disc > 0.0) {
        float sq = sqrt(disc); float tq = max(-bq - sq, 0.0), tx = -bq + sq;
        for (int it = 0; it < 260; it++) {
          float d = sdFish(Ol + tq * Dl);
          tq += uStep * d;
          if (d < 1.0e-3) { thit = tq; break; }
          if (tq > tx) break;
        }
      }
      Lay body; body.t = INF; body.a = 0.0; body.c = vec3(0.0); body.tau = vec3(0.0);
      if (thit < INF * 0.5) {
        vec3 Pb = Ol + thit * Dl; const float e = 1.5e-3;
        vec3 Nl = vec3(sdFish(Pb + vec3(e, 0, 0)) - sdFish(Pb - vec3(e, 0, 0)), sdFish(Pb + vec3(0, e, 0)) - sdFish(Pb - vec3(0, e, 0)), sdFish(Pb + vec3(0, 0, e)) - sdFish(Pb - vec3(0, 0, e)));
        Nl = Nl / (length(Nl) + 1e-12);
        vec3 Nw = normalize(toWorld(Nl)); vec3 Vw = -Dw;
        vec3 Q = warp(Pb);
        float X = (uFZN - Q.z) / uFL, Y = -Q.y / uFL, side = Q.x >= 0.0 ? 1.0 : -1.0;
        float g1, g2; vec3 alb = fishAlbedo(X, Y, side, g1, g2);
        float ndv = clamp(dot(Nw, Vw), 0.0, 1.0); float up = clamp(Nl.y, -1.0, 1.0);
        float amb = uAmbBot + (uAmbTop - uAmbBot) * ss(-0.6, 0.5, up);
        float lam = clamp(dot(Nw, uLight), 0.0, 1.0);
        vec3 col = alb * (amb + uKeyAmp * lam);
        col += uRimCol * (uRim * ss(0.55, 0.95, 1.0 - ndv) * ss(0.1, 0.6, up));
        col += gold * ((g1 * 0.75 + g2 * 0.9) * uGold);
        col = col * uTint + uFog;
        body.t = thit; body.a = 1.0;
        if (forming) { float f_ = formMask(X, Y); col += gold * (0.55 * 4.0 * f_ * (1.0 - f_) * uGold); body.a = 0.12 + 0.88 * f_; }
        body.c = col;
      }
      L[n++] = body;
      // median fins: the bent median surface, Newton on t from the plane x = 0
      {
        float den = abs(Dl.x) < 1e-9 ? 1e-9 : Dl.x; float t = -Ol.x / den;
        for (int k = 0; k < 6; k++) {
          float f = warp(Ol + t * Dl).x, f2 = warp(Ol + (t + 1e-4) * Dl).x;
          float df = (f2 - f) / 1e-4; t = t - f / (abs(df) < 1e-9 ? 1e-9 : df);
        }
        vec3 Qm = warp(Ol + t * Dl); float Xm = (uFZN - Qm.z) / uFL, Ym = -Qm.y / uFL;
        vec2 fxy = vec2((Xm - uFX0) * uFXRES - 0.5, (Ym - uFY0) * uFXRES - 0.5);
        vec3 c = samp(uMed, fxy).rgb; float a = samp(uFinA, fxy).r;
        vec3 oc2 = Ol - uBoundC; float bq2 = dot(Dl, oc2); float disc2 = bq2 * bq2 - (dot(oc2, oc2) - uBoundR * uBoundR);
        float sq2 = sqrt(max(disc2, 0.0));
        bool inb = disc2 > 0.0 && t >= -bq2 - sq2 && t <= -bq2 + sq2;           // converged, inside the bounds
        bool ok = t > 0.0 && Xm > uFX0 && Xm < uFX1 && Ym > uFY0 && Ym < uFY1 && abs(Qm.x) < 1e-4 && inb;
        a = ok ? a : 0.0;
        if (forming) a *= 0.12 + 0.88 * formMask(Xm, Ym);
        Lay fl; fl.t = a > 0.003 ? t : INF; fl.a = a; fl.c = pow(c, vec3(2.2)) * (uFinLit * 0.92) * uTint + uFog; fl.tau = vec3(0.0);
        L[n++] = fl;
      }
      for (int k = 0; k < 4; k++) {
        vec3 nn = cross(uPA1[k], uPA2[k]); float dn = dot(Dl, nn);
        float tp = dot(uPO[k] - Ol, nn) / (abs(dn) < 1e-9 ? 1e-9 : dn);
        vec3 q = Ol + tp * Dl - uPO[k]; float al1 = dot(q, uPA1[k]) / uFL, al2 = dot(q, uPA2[k]) / uFL;
        vec2 XY = uPb[k] + al1 * uPa1[k] + al2 * uPa2[k];
        vec2 fxy = (XY - vec2(uFX0, uFY0)) * uFXRES - 0.5;
        vec3 c = samp(uPar, fxy).rgb; float a = samp(uFinA, fxy).g;
        vec4 bb = uPbb[k];
        bool ok = tp > 0.0 && al2 > -0.002 && XY.x > bb.x && XY.x < bb.z && XY.y > bb.y && XY.y < bb.w;
        a = ok ? a : 0.0;
        if (forming) a *= 0.12 + 0.88 * formMask(XY.x, XY.y);
        Lay fl; fl.t = a > 0.003 ? tp : INF; fl.a = a; fl.c = pow(c, vec3(2.2)) * (uFinLit * 0.95) * uTint + uFog; fl.tau = vec3(0.0);
        L[n++] = fl;
      }
      float tc; acc += compositeLayers(L, n, Bg, Bg, tc);
    }
  }
  vec3 c = acc / float(uNS * uNS);
  o = uMode == 0 ? vec4(c, 1.0) : vec4((c - Bg) * uWeight, 0.0);
}
`;

const COPY_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; out vec4 o;
void main() { o = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0); }`;

function tableTex(gl: GL, cols: number[][]): WebGLTexture {
  const n = cols[0].length, data = new Float32Array(n * 4);
  for (let i = 0; i < n; i++) for (let c = 0; c < 4; c++) data[i * 4 + c] = c < cols.length ? cols[c][i] : 0;
  const t = gl.createTexture()!;
  gl.bindTexture(gl.TEXTURE_2D, t);
  gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, n, 1);
  gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, n, 1, gl.RGBA, gl.FLOAT, data);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  return t;
}

export class Chars {
  gl: GL; D: CharsData;
  bird: Prog; fish: Prog; copy: Prog;
  covA = false;                                    // r30 续 9: drawBird / drawFish write the coverage into alpha (mode 0)
  tex: Record<string, WebGLTexture> = {};
  zero: WebGLTexture;
  vao: WebGLVertexArrayObject;
  constructor(gl: GL, D: CharsData, im: Images) {
    this.gl = gl; this.D = D;
    gl.getExtension('EXT_color_buffer_float'); gl.getExtension('OES_texture_float_linear'); gl.getExtension('EXT_float_blend');
    this.bird = program(gl, VS_FULL, BIRD_FS, 'chars bird');
    this.fish = program(gl, VS_FULL, FISH_FS, 'chars fish');
    this.copy = program(gl, VS_FULL, COPY_FS, 'chars copy');
    this.vao = gl.createVertexArray()!;
    for (const [k, v] of Object.entries(im)) {
      const t = imageTexture(gl, v as TexImageSource);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
      this.tex[k] = t;
    }
    const B = D.bird.loft, F = D.fish.table;
    this.tex.loft = tableTex(gl, [B.yc, B.h, B.w]);
    this.tex.ftab = tableTex(gl, [F.yc, F.h, F.w]);
    this.zero = tableTex(gl, [[0], [0], [0]]);
  }
  private unit(p: Prog, name: string, unit: number, tex: WebGLTexture) {
    const gl = this.gl;
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.uniform1i(p.u(name), unit);
  }
  /** copy src -> dst (same size) */
  blit(src: Target, dst: Target) {
    const gl = this.gl;
    bindTarget(gl, dst);
    gl.useProgram(this.copy.p);
    this.unit(this.copy, 'uSrc', 0, src.tex);
    gl.bindVertexArray(this.vao);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  private common(p: Prog, W: number, H: number, cam: CamP, pose: PoseP, NS: number, bg: Target, bs: Target | null, rm: Target | null, mode: number, weight: number) {
    const gl = this.gl;
    gl.uniform2f(p.u('uRes'), W, H);
    gl.uniform1i(p.u('uNS'), NS);
    gl.uniform3fv(p.u('uCamPos'), cam.pos); gl.uniform3fv(p.u('uCamF'), cam.f); gl.uniform3fv(p.u('uCamR'), cam.r); gl.uniform3fv(p.u('uCamU'), cam.u);
    gl.uniform1f(p.u('uFoc'), cam.F);
    gl.uniform3fv(p.u('uP'), pose.P);
    const R = pose.R;
    gl.uniform3f(p.u('uRX'), R[0][0], R[1][0], R[2][0]); gl.uniform3f(p.u('uRY'), R[0][1], R[1][1], R[2][1]); gl.uniform3f(p.u('uRZ'), R[0][2], R[1][2], R[2][2]);
    gl.uniform1f(p.u('uMU'), pose.MU);
    this.unit(p, 'uBg', 0, bg.tex);
    this.unit(p, 'uBs', 1, (bs ?? bg).tex);
    this.unit(p, 'uRm', 2, rm ? rm.tex : this.zero);
    gl.uniform1i(p.u('uMode'), mode); gl.uniform1f(p.u('uWeight'), weight); gl.uniform1i(p.u('uCovA'), this.covA ? 1 : 0);
  }
  /** screen box of the character (local corners projected), clipped; null if behind the camera */
  box(cam: CamP, pose: PoseP, corners: V3[], W: number, H: number, pad: number): [number, number, number, number] | null {
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    for (const c of corners) {
      const wv = add(pose.P, mul(mv(pose.R, c), pose.MU));
      const d = sub(wv, cam.pos); const z = dot(d, cam.f);
      if (z < 1e-4) return [0, W, 0, H];
      const sx = W / 2 + (cam.F * dot(d, cam.r)) / z, sy = H / 2 - (cam.F * dot(d, cam.u)) / z;
      x0 = Math.min(x0, sx); x1 = Math.max(x1, sx); y0 = Math.min(y0, sy); y1 = Math.max(y1, sy);
    }
    const X0 = Math.max(0, Math.floor(x0 - pad)), X1 = Math.min(W, Math.floor(x1 + pad + 1));
    const Y0 = Math.max(0, Math.floor(y0 - pad)), Y1 = Math.min(H, Math.floor(y1 + pad + 1));
    if (X0 >= X1 || Y0 >= Y1) return null;
    return [X0, X1, Y0, Y1];
  }
  private scissor(win: [number, number, number, number], H: number) {
    const gl = this.gl;
    gl.enable(gl.SCISSOR_TEST);
    gl.scissor(win[0], H - win[3], win[1] - win[0], win[3] - win[2]);
  }
  /** the kingfisher into `out` (bound size W x H): replace (mode 0) reads bg, writes the composite inside its box */
  drawBird(out: Target, cam: CamP, pose: PoseP, rig: BirdRig, env: BirdEnv, light: V3, bg: Target, bs: Target | null, rm: Target | null,
           NS = 4, mode = 0, weight = 1, win?: [number, number, number, number]) {
    const gl = this.gl, p = this.bird, B = this.D.bird, W = out.w, H = out.h;
    const corners: V3[] = [];
    for (const x of [-2.8, 2.8]) for (const y of [-1.6, 1.6]) for (const z of [-2.7, 2.6]) corners.push([x, y, z]);
    const box = win ?? this.box(cam, pose, corners, W, H, 8);
    if (!box) return null;
    bindTarget(gl, out);
    gl.useProgram(p.p);
    this.common(p, W, H, cam, pose, NS, bg, bs, rm, mode, weight);
    this.unit(p, 'uLoft', 3, this.tex.loft);
    this.unit(p, 'uWA', 4, this.tex.wingA); this.unit(p, 'uWB', 5, this.tex.wingB); this.unit(p, 'uWC', 6, this.tex.wingC);
    this.unit(p, 'uFold', 7, this.tex.fold); this.unit(p, 'uFoldA', 8, this.tex.foldA);
    const f1 = (n: string, v: number) => gl.uniform1f(p.u(n), v);
    f1('uLz0', B.loft.z0); f1('uLz1', B.loft.z1); gl.uniform1i(p.u('uLn'), B.loft.n); f1('uZLO', B.Z_LO); f1('uZHI', B.Z_HI); f1('uPK', B.PK); f1('uPZ0', B.PZ0);
    f1('uBzb', B.beak.zb); f1('uBzt', B.beak.zt); f1('uBhb', B.beak.hb); f1('uByb', B.beak.yb); f1('uByt', B.beak.yt); f1('uBwb', B.beak.wb);
    f1('uTz0', B.tail.z0); f1('uTz1', B.tail.z1); f1('uTyc', B.tail.yc); f1('uThh0', B.tail.hh0); f1('uThh1', B.tail.hh1); f1('uTw0', B.tail.w0); f1('uTw1', B.tail.w1); f1('uTr', B.tail.r);
    gl.uniform3fv(p.u('uBoundC'), B.bound.c); f1('uBoundR', B.bound.r); f1('uStep', B.step);
    f1('uWU0', B.wing.u0); f1('uWU1', B.wing.u1); f1('uWW0', B.wing.w0); f1('uWW1', B.wing.w1); f1('uWRES', B.wing.res); f1('uUB0', B.wing.ub0); f1('uUB1', B.wing.ub1);
    gl.uniform2fv(p.u('uW0'), B.wing.wrist);
    f1('uFU0', B.fold.u0); f1('uFV1', B.fold.v1); f1('uFRES', B.fold.res);
    const wf = birdRig(rig.spread, rig.flap ?? 0, B.root);
    gl.uniform3fv(p.u('uRoot'), [...wf[0].root, ...wf[1].root]); gl.uniform3fv(p.u('uEu'), [...wf[0].eu, ...wf[1].eu]);
    gl.uniform3fv(p.u('uEw'), [...wf[0].ew, ...wf[1].ew]); gl.uniform3fv(p.u('uNu'), [...wf[0].nu, ...wf[1].nu]);
    f1('uBeta', wf[0].beta); f1('uChord', wf[0].chord); f1('uFade', wf[0].fade);
    const v3 = (n: string, v: number | number[]) => gl.uniform3fv(p.u(n), v as number[]);
    v3('uSky', env.sky); v3('uGnd', env.gnd); v3('uKey', env.key); v3('uLight', light); v3('uGlowBelly', env.glow_belly); v3('uGlowBack', env.glow_back);
    v3('uWingUp', env.wing_up); v3('uWingDn', env.wing_dn);
    for (const [u, k] of [['uAmbSky', 'amb_sky'], ['uHemi', 'hemi'], ['uAmbGnd', 'amb_gnd'], ['uKeyAmp', 'key_amp'], ['uGlow', 'glow'], ['uRimBg', 'rim_bg'],
      ['uRimKey', 'rim_key'], ['uDetail', 'detail'], ['uWingGlow', 'wing_glow'], ['uEdgeBg', 'edge_bg'], ['uTau', 'tau']] as [string, string][]) f1(u, env[k] as number);
    f1('uGlowNdv', (env.glow_ndv as number) ?? 0.4); f1('uPillow', (env.pillow as number) ?? 0); f1('uTV', rig.tv ?? 0);
    gl.uniform2f(p.u('uClip'), rig.clip ? rig.clip[0] : 0, rig.clip ? rig.clip[1] : 0); gl.uniform1f(p.u('uFormB'), rig.form ?? -1);
    // head markings (final30_chars.albedo_v2 / ell2): throat, moustache, cheek, lore, neck, eye
    const P = [[0.640, -0.012, 0.052, 0.024, -14, 0.6], [0.604, 0.026, 0.090, 0.012, -4, 0.3], [0.588, 0.060, 0.072, 0.022, -6, 0.3],
      [0.672, 0.070, 0.016, 0.012, 0, 0.3], [0.508, 0.058, 0.017, 0.026, 10, 0.3], [0.636, 0.084, 0.018, 0.018, 0, 0.25]];
    const pc: number[] = [], pr: number[] = [], pa: number[] = [];
    for (const [uc, vc, ru, rv, ang, rx] of P) {
      const z0 = B.PZ0 + B.PK * uc, y0 = B.PK * vc;
      const s = this.loftAt(z0); const x0 = s.w * Math.sqrt(Math.min(1, Math.max(0, 1 - ((y0 - s.yc) / s.h) ** 2)));
      pc.push(z0, y0, x0); pr.push(B.PK * ru, B.PK * rv, rx);
      pa.push(Math.cos((ang * Math.PI) / 180), Math.sin((ang * Math.PI) / 180));
    }
    gl.uniform3fv(p.u('uPc'), pc); gl.uniform3fv(p.u('uPr'), pr); gl.uniform2fv(p.u('uPa'), pa);
    this.scissor(box, H);
    if (mode === 1) { gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); }
    gl.bindVertexArray(this.vao);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.disable(gl.BLEND); gl.disable(gl.SCISSOR_TEST);
    return box;
  }
  loftAt(z: number) {
    const L = this.D.bird.loft, B = this.D.bird;
    const zc = Math.min(B.Z_HI, Math.max(B.Z_LO, z));
    const fi = ((zc - L.z0) / (L.z1 - L.z0)) * (L.n - 1); const i = Math.max(0, Math.min(L.n - 2, Math.floor(fi))); const f = fi - i;
    const g = (a: number[]) => a[i] * (1 - f) + a[i + 1] * f;
    return {yc: g(L.yc), h: Math.max(g(L.h), 0.03), w: Math.max(g(L.w), 0.03)};
  }
  /** the fish (same conventions as drawBird) */
  drawFish(out: Target, cam: CamP, pose: PoseP, rig: FishRig, env: FishEnv, light: V3, bg: Target, NS = 4, mode = 0, weight = 1, win?: [number, number, number, number]) {
    const gl = this.gl, p = this.fish, F = this.D.fish, W = out.w, H = out.h;
    const corners: V3[] = [];
    for (const x of [-0.6, 0.6]) for (const y of [-0.6, 0.6]) for (const z of [-1.25, 1.0]) corners.push([x, y, z]);
    const box = win ?? this.box(cam, pose, corners, W, H, 6);
    if (!box) return null;
    bindTarget(gl, out);
    gl.useProgram(p.p);
    this.common(p, W, H, cam, pose, NS, bg, null, null, mode, weight);
    this.unit(p, 'uTab', 3, this.tex.ftab);
    this.unit(p, 'uMed', 4, this.tex.finMed); this.unit(p, 'uPar', 5, this.tex.finPar); this.unit(p, 'uFinA', 6, this.tex.finAlpha); this.unit(p, 'uGlyph', 7, this.tex.glyph);
    const f1 = (n: string, v: number) => gl.uniform1f(p.u(n), v);
    f1('uTz0', F.table.z0); f1('uTz1', F.table.z1); gl.uniform1i(p.u('uTn'), F.table.n); f1('uFZLO', F.FZ_LO); f1('uFZHI', F.FZ_HI); f1('uFL', F.FL); f1('uFZN', F.FZ_NOSE);
    gl.uniform3fv(p.u('uBoundC'), F.bound.c); f1('uBoundR', F.bound.r);
    const bx = rig.bend_x ?? 0, by = rig.bend_y ?? 0, sw = rig.swim ?? 0;
    const lip = 1.0 + 0.6 * Math.abs(bx) + 0.6 * Math.abs(by) + 0.3 * sw;
    f1('uStep', 0.7 / lip);
    f1('uFX0', F.tex.x0); f1('uFX1', F.tex.x1); f1('uFY0', F.tex.y0); f1('uFY1', F.tex.y1); f1('uFXRES', F.tex.res);
    gl.uniform1fv(p.u('uGxs'), F.glyph.xs); gl.uniform1fv(p.u('uGys'), F.glyph.ys); gl.uniform1fv(p.u('uGhs'), F.glyph.hs); gl.uniform1fv(p.u('uGbr'), F.glyph.br);
    f1('uGpx', F.glyph.px); f1('uGcell', F.glyph.cell);
    f1('uBendX', bx); f1('uBendY', by); f1('uSwim', sw); f1('uPhase', rig.phase ?? 0); f1('uMouth', rig.mouth ?? 0);
    // paired fins ride on the bent body (final30_chars.fish_layers)
    const warp = (q: V3): V3 => {
      const t = Math.min(1.2, Math.max(0, (F.FZ_NOSE - q[2]) / F.FL)); const f = F.FL * 0.12 * t * t;
      const xc = bx * f + sw * F.FL * 0.06 * Math.pow(t, 1.6) * Math.sin(2 * Math.PI * 0.9 * t - (rig.phase ?? 0));
      return [q[0] - xc, q[1] + by * f, q[2]];
    };
    const O: number[] = [], A1: number[] = [], A2: number[] = [], b: number[] = [], a1: number[] = [], a2: number[] = [], bb: number[] = [];
    for (const fr of F.paired) {
      const o0 = fr.O; const wv = warp(o0);
      O.push(o0[0] + (o0[0] - wv[0]), o0[1] + (o0[1] - wv[1]), o0[2]);
      A1.push(...fr.A1); A2.push(...fr.A2); b.push(...fr.b); a1.push(...fr.a1); a2.push(...fr.a2); bb.push(...fr.bb);
    }
    gl.uniform3fv(p.u('uPO'), O); gl.uniform3fv(p.u('uPA1'), A1); gl.uniform3fv(p.u('uPA2'), A2);
    gl.uniform2fv(p.u('uPb'), b); gl.uniform2fv(p.u('uPa1'), a1); gl.uniform2fv(p.u('uPa2'), a2); gl.uniform4fv(p.u('uPbb'), bb);
    f1('uAmbTop', env.amb_top as number); f1('uAmbBot', env.amb_bot as number); f1('uKeyAmp', env.key_amp as number); f1('uRim', env.rim as number);
    f1('uGold', env.gold as number); f1('uFinLit', env.fin_lit as number); f1('uForm', rig.form ?? -1);
    gl.uniform3fv(p.u('uLight'), light); gl.uniform3fv(p.u('uRimCol'), env.rim_col as number[]); gl.uniform3fv(p.u('uTint'), env.tint as number[]); gl.uniform3fv(p.u('uFog'), env.fog as number[]);
    this.scissor(box, H);
    if (mode === 1) { gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); }
    gl.bindVertexArray(this.vao);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.disable(gl.BLEND); gl.disable(gl.SCISSOR_TEST);
    return box;
  }
}
