/**
 * 第 30 轮（续 18）· 云海 ③ 云井化鸟 26.0–30.0 s（GPU）：ch2_concept/final30_well.py 照搬，逐像素对。
 * 每个子帧：云井（WALL：井里的空气 → 40 条云带，每条一圈柱面，F6a 的上沿、亮顶、月光、云底的青光 → 井口洒下的月光；轻轻模糊）
 *   → 月光柱（屏幕上的光束 + 世界里的尘）→ 两侧近处的井壁（F6a 的团块，按镜头往下掉往上流）→ 字迹的金带（背面）→ 翠鸟（chars.ts：成形、举翅）
 *   → 金带（正面）、尾巴掉下的字、火星 → 前景云絮。8 个子帧平均，F6a 的收尾；26.0–26.25 s 盖一层白闪。
 * 续 19（第 ④ 步）：29.6–30.0 s 近处的井壁、云絮跟着镜头往下甩（whipPx）；29.85 s 起藏刀的那团云（cloudframe.ts 的 CUT_FS，mode 0）从底下涌上来盖满。
 * 点、线、字的位置都由 CPU 按 Python 的式子算（float64）。数据 public/ch2final/well/（final30_well.py export）。
 */
import {GL, Prog, Target, VS_FULL, imageTexture, loadImage, program, target} from './glu';
import {Post} from './post';
import {TexHdr, loadBins} from './pondenv';
import {Chars, CharsData, topView} from './chars';
import {CamP} from './pondair';
import {ACC_FS, ADDW_FS, BLUR_FS, C, COPY_FS, CUT_C, CUT_FS, DUMP_FS, GAUSS_FS, GLYPH_FS, Inst, MEAN_FS, QUAD_VS, SPLAT_FS, SPLAT_VS, STROKE_FS, SplatI, V3, ZERO_FS,
  cross, cvR, dot, fl, lerp, nrm, proj, qBasis, roundHE, slerp, sstep, sub, v3s} from './cloudframe';

export const WELL_T0 = 26.0, WELL_T1 = 30.0;
export const WELL_STAGES = ['bands', 'wall', 'shaft', 'near', 'back', 'bird', 'front', 'wisps', 'all'];
export interface WellData {
  tex: TexHdr[]; T0: number; T1: number; mb: {n: number; shutter: number}; t0: number; hz: number; I_TC: number;
  cam: number[][]; bird: number[][]; TW: number[]; DB: number[]; CEIL: number; Y_CAM27: number; D_REF: number; KAPPA: number; PHI_C: number; F1080: number; PITCH0: number;
  X_TAB: number; bands: number[][]; order: number[]; AIR: number[][]; D_NW: number;
  motes: {p: number[][]; a: number[]; sg: number[]}; near: Record<string, number[][]>; wisps: number[][]; gly: number[][]; ch: number[];
  spark: {te: number[]; off: number[][]; amp: number[]; gold: number[]}; PK: number; env: Record<string, number | number[]>;
  D_CUT: number; CUT_W0: number; CUT_YF: number;
}
type Cam = CamP & {vfov: number};

const WHEAD = `#version 300 es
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
float bilwS(sampler2D T, int N, int layer, float u, float v) {
  float x0 = floor(u), y0 = floor(v), fx = u - x0, fy = v - y0;
  int ix = ((int(x0) % N) + N) % N, iy = ((int(y0) % N) + N) % N, ix1 = (ix + 1) % N, iy1 = (iy + 1) % N, o = layer * N;
  float a = texelFetch(T, ivec2(ix, o + iy), 0).r, b = texelFetch(T, ivec2(ix1, o + iy), 0).r;
  float c = texelFetch(T, ivec2(ix, o + iy1), 0).r, d = texelFetch(T, ivec2(ix1, o + iy1), 0).r;
  return (a * (1.0 - fx) + b * fx) * (1.0 - fy) + (c * (1.0 - fx) + d * fx) * fy;
}
// final30_well.yf_el: F6a's row fraction for a ray at elevation el (the 27.0 s camera, pitch -5)
uniform float uF1080, uPitch0;
float yfEl(float el) { float F = uF1080 * uRes.y / 1080.0; return (uRes.y * 0.5 - F * tan(el - uPitch0) - 0.5) / (uRes.y - 1.0); }
// F6a's moon shaft frame: along (0 top .. 1 bottom), perp (px)
uniform vec4 uShaft;                                   // p0.x, p0.y, p1.x, p1.y
void shaftFrame(vec2 p, out float along, out float perp) {
  vec2 d = uShaft.zw - uShaft.xy; float L = sqrt(dot(d, d)); d = d / L; vec2 n = vec2(-d.y, d.x);
  float rx = p.x - uShaft.x, ry = p.y - uShaft.y; along = (rx * d.x + ry * d.y) / L; perp = rx * n.x + ry * n.y;
}
`;
// 1. the wall: air -> the bands (far first) -> the moon pouring down (before F6a's soft blur)
const WALL_FS = (D: WellData) => WHEAD + `
uniform sampler2D uProf, uTB, uBP;                     // profiles (u, 16001 x 40), band tiles, per-band params (4 x NB)
uniform int uNB; uniform float uK, uStop;
const vec3 TW = ${v3s(D.TW)}, DB = ${v3s(D.DB)};
const float Y_CAM27 = ${fl(D.Y_CAM27)}, D_REF = ${fl(D.D_REF)}, PHI_C = ${fl(D.PHI_C)}, KAPPA = ${fl(D.KAPPA)}, X_TAB = ${fl(D.X_TAB)};
const vec3 A0 = ${v3s(D.AIR[0].slice(1))}, A1 = ${v3s(D.AIR[1].slice(1))}, A2 = ${v3s(D.AIR[2].slice(1))};
out vec4 o;
vec3 airCol(float yf) { yf = clamp(yf, 0.0, 1.0); return yf < 0.5 ? A0 + (A1 - A0) * ((yf - 0.0) / 0.5) : A1 + (A2 - A1) * ((yf - 0.5) / 0.5); }
void main() {
  vec2 p = pix(); vec3 d = rayAt(p + 0.5), o3 = uCamPos;
  float yfe = yfEl(atan2p(clamp(d.y, -1.0, 1.0), sqrt(max(1.0 - d.y * d.y, 0.0))));
  vec3 air = airCol(yfe);
  float along, perp; shaftFrame(p, along, perp);
  float wB = (95.0 + 70.0 * clamp(along, 0.0, 1.0)) * uK;
  float prof_w = exp(-(perp / (wB * 3.2)) * (perp / (wB * 3.2)));
  vec3 hdr = air;
  vec2 a0 = o3.xz - (TW.xz + DB.xz * (o3.y / DB.y)), a1 = d.xz - DB.xz * (d.y / DB.y);
  float A = dot(a1, a1), B = 2.0 * dot(a0, a1), za = dot(d, uCamF);
  for (int q = 0; q < 64; q++) {
    if (q >= uNB) break;
    vec4 b0 = texelFetch(uBP, ivec2(0, q), 0), b1 = texelFetch(uBP, ivec2(1, q), 0), b2 = texelFetch(uBP, ivec2(2, q), 0), b3 = texelFetch(uBP, ivec2(3, q), 0);
    float Yb = b0.x, R = b0.y, L = b0.z; int tl = int(b0.w); int row = int(b3.z);
    float Cc = dot(a0, a0) - R * R, s = (-B + sqrt(max(B * B - 4.0 * A * Cc, 0.0))) / (2.0 * A);
    vec2 rel = a0 + a1 * s; float Qy = o3.y + d.y * s;
    float phi = atan2p(rel.y, rel.x), dphi = mod(phi - PHI_C + PI, 2.0 * PI) - PI;
    float xpx = dphi * R / KAPPA;
    float gx = clamp(xpx + X_TAB, 0.0, 2.0 * X_TAB - 1.001), g0 = floor(gx), fx = gx - g0; int i0 = int(g0);
    float e = texelFetch(uProf, ivec2(i0, row), 0).r * (1.0 - fx) + texelFetch(uProf, ivec2(i0 + 1, row), 0).r * fx;
    float ytop = Yb + e, zdep = s * za, dpx = (ytop - Qy) * uFoc / zdep;
    float ins_top = ss(-3.0 * uK, 3.0 * uK, dpx), inside = ins_top * ss(ytop - L, ytop - 0.6 * L, Qy);
    float nb = bilwS(uTB, 256, tl, xpx * b3.x, (Y_CAM27 - Qy) * b3.y);
    float lam = (60.0 + 35.0 * tanhp(nb)) * b1.x;
    float topfade = exp(-max(dpx, 0.0) / lam), rimv = exp(-max(dpx, 0.0) / (6.0 * uK + 1.0));
    float yw = yfEl(atan2p(Qy - Y_CAM27, D_REF));
    float moon = (1.0 - 0.55 * clamp(yw, -0.5, 1.4)) * (1.0 + 1.4 * prof_w);
    float cyan = ss(0.45, 1.05, yw) * (1.0 - topfade);
    vec3 lit = ${v3s(C('#DCD6FA'))} * (b1.y * (moon * (0.20 + 0.80 * topfade)));
    vec3 body = ${v3s(C('#2E2A66'))} * (b1.z * (1.0 + 0.25 * tanhp(nb))) + ${v3s(C('#3FC6DA'))} * (b1.w * cyan);
    vec3 col = body + lit + ${v3s(C('#EEF2FF'))} * (b2.x * rimv * moon);
    col = col * b2.y + air * b2.z;
    float halo = exp(-max(-dpx, 0.0) / (14.0 * uK + 1.0)) * (1.0 - ins_top);
    hdr = hdr * (1.0 - inside) + col * inside + ${v3s(C('#C9D4F6'))} * (b2.w * halo * moon);
  }
  if (uStop < 0.5) hdr = hdr + ${v3s(C('#B8B2EA'))} * (0.07 * (1.0 - ss(0.0, 0.5, yfe)) * (0.6 + 0.4 * prof_w));
  o = vec4(hdr, 0.0);
}`;
// 2. the shaft (added)
const SHAFT_FS = WHEAD + `
uniform sampler2D uTM; uniform float uK; out vec4 o;
void main() {
  vec2 p = pix(); float along, perp; shaftFrame(p, along, perp);
  float wB = (95.0 + 70.0 * clamp(along, 0.0, 1.0)) * uK;
  float prof_w = exp(-(perp / (wB * 3.2)) * (perp / (wB * 3.2))), prof = exp(-(perp / wB) * (perp / wB));
  float u = perp / (40.0 * uK) * 6.0, v = along * 3.0;
  float stk = bilwS(uTM, 256, 0, u + 30.0, v + 30.0);
  float Ib = prof * (0.30 + 0.70 * powp(ss(-0.6, 1.4, stk), 1.3)) * (1.0 - 0.45 * clamp(along, 0.0, 1.0));
  o = vec4(${v3s(C('#C9D8FF'))} * (0.17 * Ib) + ${v3s(C('#9FB0E8'))} * (0.03 * prof_w), 0.0);
}`;
// 3. the near walls: lump heights (MAX), then shading -> F6a's layer (premultiplied)
const LUMP_FS = `#version 300 es
precision highp float;
uniform vec2 uRes; flat in vec4 vA; flat in vec4 vB; flat in vec4 vC; out vec4 o;
void main() {
  float x = floor(gl_FragCoord.x), y = uRes.y - 1.0 - floor(gl_FragCoord.y);           // pixel indices (F6a: mgrid, no +0.5)
  float dx = (x - vA.x) / vA.z, dy = (y - vA.y) / vA.w, d2 = dx * dx + dy * dy;
  o = vec4(d2 < 1.0 ? vA.w * sqrt(clamp(1.0 - d2, 0.0, 1.0)) : -1000.0, 0.0, 0.0, 0.0);
}`;
const NEAR1_FS = `#version 300 es
precision highp float;
uniform sampler2D uH; uniform float uK; out vec4 o;
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
void main() { float h = texelFetch(uH, ivec2(gl_FragCoord.xy), 0).r; o = vec4(h < -100.0 ? 0.0 : h, ss(0.0, 30.0 * uK, h), 0.0, 0.0); }`;
const NEAR2_FS = `#version 300 es
precision highp float;
uniform sampler2D uHB, uA; uniform vec2 uRes; uniform vec3 uLb; out vec4 o;
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
float at(int x, int y) { return texelFetch(uHB, ivec2(x, int(uRes.y) - 1 - y), 0).r; }   // image coords
void main() {
  int W = int(uRes.x), H = int(uRes.y); int x = int(gl_FragCoord.x), y = H - 1 - int(gl_FragCoord.y);
  float gx = x == 0 ? at(1, y) - at(0, y) : (x == W - 1 ? at(W - 1, y) - at(W - 2, y) : (at(x + 1, y) - at(x - 1, y)) / 2.0);
  float gy = y == 0 ? at(x, 1) - at(x, 0) : (y == H - 1 ? at(x, H - 1) - at(x, H - 2) : (at(x, y + 1) - at(x, y - 1)) / 2.0);
  vec3 nn = vec3(-gx, -gy, 1.0); nn = nn / sqrt(dot(nn, nn));
  float r = clamp(dot(nn, uLb), 0.0, 1.0), rim = r * r * r, an = texelFetch(uA, ivec2(gl_FragCoord.xy), 0).g;
  float yf = float(y) / float(H - 1);
  vec3 cn = ${v3s(C('#16143A').map((v) => Math.fround(v) * Math.fround(0.016)))} + ${v3s(C('#C4BEEE'))} * (0.14 * rim) + ${v3s(C('#3FC6DA'))} * (0.05 * rim * ss(0.5, 1.0, yf));
  o = vec4(cn * an, an);
}`;
// over-composite a premultiplied layer: (rgb, clip(a))
const OVER_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; out vec4 o;
void main() { vec4 s = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0); o = vec4(s.rgb, clamp(s.a, 0.0, 1.0)); }`;
// the ribbon's soft stroke x its texture (cv2.resize of tile 95)
const RTEX_FS = `#version 300 es
precision highp float;
uniform sampler2D uM, uTM; uniform vec2 uRes; out vec4 o;
float rsz(vec2 im) {
  float sx = (im.x + 0.5) * (256.0 / uRes.x) - 0.5, sy = (im.y + 0.5) * (256.0 / uRes.y) - 0.5;
  float x0 = floor(sx), y0 = floor(sy), fx = sx - x0, fy = sy - y0; int ix = int(x0), iy = int(y0);
  if (ix < 0) { ix = 0; fx = 0.0; } if (ix >= 255) { ix = 255; fx = 0.0; } if (iy < 0) { iy = 0; fy = 0.0; } if (iy >= 255) { iy = 255; fy = 0.0; }
  int ix1 = min(ix + 1, 255), iy1 = min(iy + 1, 255), o_ = 256;
  float a = texelFetch(uTM, ivec2(ix, o_ + iy), 0).r, b = texelFetch(uTM, ivec2(ix1, o_ + iy), 0).r, c = texelFetch(uTM, ivec2(ix, o_ + iy1), 0).r, d = texelFetch(uTM, ivec2(ix1, o_ + iy1), 0).r;
  return (a * (1.0 - fx) + b * fx) * (1.0 - fy) + (c * (1.0 - fx) + d * fx) * fy;
}
void main() {
  vec2 im = vec2(floor(gl_FragCoord.x), uRes.y - 1.0 - floor(gl_FragCoord.y));
  float m = texelFetch(uM, ivec2(gl_FragCoord.xy), 0).r;
  o = vec4(m * clamp(0.5 + 0.6 * rsz(im), 0.0, 1.0), 0.0, 0.0, 0.0);
}`;
// the bird's glow under it: out.rgb + glow #7FE3FF 0.10 (1 - cov)
const BGLOW_FS = `#version 300 es
precision highp float;
uniform sampler2D uOut, uG; out vec4 o;
void main() { ivec2 q = ivec2(gl_FragCoord.xy); vec4 b = texelFetch(uOut, q, 0);
  o = vec4(b.rgb + texelFetch(uG, q, 0).r * ${v3s(C('#7FE3FF').map((v) => Math.fround(v) * Math.fround(0.10)))} * (1.0 - b.a), 0.0); }`;
const COVR_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; out vec4 o;
void main() { o = vec4(texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).a, 0.0, 0.0, 0.0); }`;
// a wisp: frames2.cloud_puff in its box (tiles resized to the box like cv2.resize), F6a's colours -> premultiplied
const WISP_FS = `#version 300 es
precision highp float;
uniform sampler2D uTW; uniform vec2 uRes; uniform vec4 uBox;           // x0, y0, w, h (the puff's box)
uniform vec4 uP; uniform vec3 uQ; uniform ivec2 uL;                    // cx, cy, rx, ry; a_, cyf, flat; layers n1, n2
out vec4 o;
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
float rsz(int layer, float bx, float by) {
  float w = uBox.z, h = uBox.w;
  float sx = (bx + 0.5) * (256.0 / w) - 0.5, sy = (by + 0.5) * (256.0 / h) - 0.5;
  float x0 = floor(sx), y0 = floor(sy), fx = sx - x0, fy = sy - y0; int ix = int(x0), iy = int(y0);
  if (ix < 0) { ix = 0; fx = 0.0; } if (ix >= 255) { ix = 255; fx = 0.0; } if (iy < 0) { iy = 0; fy = 0.0; } if (iy >= 255) { iy = 255; fy = 0.0; }
  int ix1 = min(ix + 1, 255), iy1 = min(iy + 1, 255), o_ = layer * 256;
  float a = texelFetch(uTW, ivec2(ix, o_ + iy), 0).r, b = texelFetch(uTW, ivec2(ix1, o_ + iy), 0).r, c = texelFetch(uTW, ivec2(ix, o_ + iy1), 0).r, d = texelFetch(uTW, ivec2(ix1, o_ + iy1), 0).r;
  return (a * (1.0 - fx) + b * fx) * (1.0 - fy) + (c * (1.0 - fx) + d * fx) * fy;
}
void main() {
  float x = floor(gl_FragCoord.x), y = uRes.y - 1.0 - floor(gl_FragCoord.y);
  float bx = x - uBox.x, by = y - uBox.y;
  if (bx < 0.0 || by < 0.0 || bx >= uBox.z || by >= uBox.w) { o = vec4(0.0); return; }
  float u = (bx + uBox.x - uP.x) / uP.z, v = (by + uBox.y - uP.y) / uP.w;
  float n1 = rsz(uL.x, bx, by), n2 = rsz(uL.y, bx, by);
  float vv = v * (1.0 + uQ.z * (v > 0.0 ? 1.0 : 0.0));
  float dens = 1.0 - (u * u + vv * vv) + 0.35 * n1 + 0.12 * n2;
  float a = ss(0.0, 0.55, dens), top = ss(0.6, -0.9, v + 0.25 * n1);
  vec3 cc = ${v3s(C('#2A3266').map((v) => Math.fround(v) * Math.fround(0.05)))} * (1.0 - top) + ${v3s(C('#AEBBE6').map((v) => Math.fround(v) * Math.fround(0.13)))} * top + ${v3s(C('#3FC6DA'))} * (0.05 * uQ.y) * (1.0 - top);
  o = vec4(cc * a * uQ.x, a * uQ.x);
}`;
// the white flash (display): d (1 - w) + #EEF3FF w
const FLASH_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform float uW; out vec4 o;
void main() { vec3 d = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).rgb; o = vec4(d * (1.0 - uW) + vec3(238.0, 243.0, 255.0) / 255.0 * uW, 1.0); }`;

export class WellFrame {
  gl: GL; D: WellData; W: number; H: number; ch: Chars; post: Post; atlas: WebGLTexture; tx: Record<string, WebGLTexture>;
  P: Record<string, Prog> = {}; vao: WebGLVertexArrayObject; qvao: WebGLVertexArrayObject; qbuf: WebGLBuffer; svao: WebGLVertexArrayObject; sbuf: WebGLBuffer;
  T: Record<string, Target> = {}; bp: WebGLTexture; hdr!: Target; disp: Target;
  private constructor(gl: GL, W: number, H: number, D: WellData, tx: Record<string, WebGLTexture>, ch: Chars, atlas: TexImageSource) {
    this.gl = gl; this.W = W; this.H = H; this.D = D; this.tx = tx; this.ch = ch;
    gl.getExtension('EXT_color_buffer_float'); gl.getExtension('EXT_float_blend'); gl.getExtension('OES_texture_float_linear');
    this.atlas = imageTexture(gl, atlas);
    gl.bindTexture(gl.TEXTURE_2D, this.atlas); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    this.post = new Post(gl, W, H);
    const P = (n: string, vs: string, fs: string) => { this.P[n] = program(gl, vs, fs, 'well ' + n); };
    P('wall', VS_FULL, WALL_FS(D)); P('shaft', VS_FULL, SHAFT_FS); P('lump', QUAD_VS, LUMP_FS); P('near1', VS_FULL, NEAR1_FS); P('near2', VS_FULL, NEAR2_FS);
    P('over', VS_FULL, OVER_FS); P('rtex', VS_FULL, RTEX_FS); P('bglow', VS_FULL, BGLOW_FS); P('covr', VS_FULL, COVR_FS); P('wisp', VS_FULL, WISP_FS); P('flash', VS_FULL, FLASH_FS); P('cut', VS_FULL, CUT_FS);
    P('splat', SPLAT_VS, SPLAT_FS); P('gauss', QUAD_VS, GAUSS_FS); P('stroke', QUAD_VS, STROKE_FS); P('glyph', QUAD_VS, GLYPH_FS);
    P('blur', VS_FULL, BLUR_FS); P('addw', VS_FULL, ADDW_FS); P('copy', VS_FULL, COPY_FS); P('zero', VS_FULL, ZERO_FS); P('mean', VS_FULL, MEAN_FS);
    P('acc', VS_FULL, ACC_FS); P('dump', VS_FULL, DUMP_FS);
    this.vao = gl.createVertexArray()!;
    this.qvao = gl.createVertexArray()!; this.qbuf = gl.createBuffer()!;
    gl.bindVertexArray(this.qvao); gl.bindBuffer(gl.ARRAY_BUFFER, this.qbuf);
    for (let i = 0; i < 4; i++) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 4, gl.FLOAT, false, 64, 16 * i); gl.vertexAttribDivisor(i, 1); }
    this.svao = gl.createVertexArray()!; this.sbuf = gl.createBuffer()!;
    gl.bindVertexArray(this.svao); gl.bindBuffer(gl.ARRAY_BUFFER, this.sbuf);
    for (let i = 0; i < 3; i++) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 4, gl.FLOAT, false, 48, 16 * i); gl.vertexAttribDivisor(i, 1); }
    gl.bindVertexArray(null);
    for (const k of ['h1', 'h2', 'b1', 'b2', 's1', 's2', 's3', 'L1', 'L2', 'hn', 'na', 'bs', 'rm', 'bo', 'acc', 'G0']) this.T[k] = target(gl, W, H);
    this.disp = target(gl, W, H);
    this.bp = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, this.bp); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, 4, D.bands.length);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    this.hdr = this.T.h1;
  }
  static async load(gl: GL, W: number, H: number, file: (p: string) => string, ch?: Chars): Promise<WellFrame> {
    const D = (await fetch(file('ch2final/well/well.json')).then((r) => r.json())) as WellData;
    const [tx, atlas] = await Promise.all([loadBins(gl, D.tex, file('ch2final/well/')), loadImage(file('ch2final/dive/glyphs.png'))]);
    if (!ch) {
      const [CD, ...ims] = await Promise.all([fetch(file('ch2final/chars.json')).then((r) => r.json()),
        ...['chars_wing_a', 'chars_wing_b', 'chars_wing_c', 'chars_fold', 'chars_fold_a', 'chars_fin_med', 'chars_fin_par', 'chars_fin_alpha', 'chars_glyph'].map((n) => loadImage(file('ch2final/' + n + '.png')))]);
      const [wingA, wingB, wingC, fold, foldA, finMed, finPar, finAlpha, glyph] = ims as TexImageSource[];
      ch = new Chars(gl, CD as CharsData, {wingA, wingB, wingC, fold, foldA, finMed, finPar, finAlpha, glyph});
    }
    return new WellFrame(gl, W, H, D, tx, ch, atlas);
  }
  // ---------------------------------------------------------------- the previz rows (before the cut), float64 like final30_well
  private row(t: number): [number, number, number] {
    const D = this.D, f = (t - D.t0) * D.hz; let i0 = Math.floor(f);
    i0 = Math.min(Math.max(i0, 0), D.I_TC - 2); const w = Math.min(Math.max(f - i0, 0), 1);
    return [i0, i0 + 1, w];
  }
  camAt(t: number): Cam {
    const [i0, i1, w] = this.row(t), r0 = this.D.cam[i0], r1 = this.D.cam[i1];
    const pos: V3 = [r0[0] * (1 - w) + r1[0] * w, r0[1] * (1 - w) + r1[1] * w, r0[2] * (1 - w) + r1[2] * w];
    const [r, u, f] = qBasis(slerp(r0.slice(3, 7), r1.slice(3, 7), w));
    const vfov = r0[7], F = this.H / 2 / Math.tan(((vfov * Math.PI) / 180) / 2);
    return {pos, r: nrm(r), u: nrm(u), f: nrm(f), F, W: this.W, H: this.H, vfov};
  }
  birdAt(t: number) {
    const [i0, i1, w] = this.row(t), b0 = this.D.bird[i0], b1 = this.D.bird[i1], b = b0.map((v, i) => v * (1 - w) + b1[i] * w);
    return {P: [b[0], b[1], b[2]] as V3, fw: nrm(b.slice(3, 6)), up: nrm(b.slice(6, 9)), spread: b[9], scale: b[10]};
  }
  beamAt(y: number): V3 { const D = this.D; return [D.TW[0] + D.DB[0] * (y / D.DB[1]), D.TW[1] + D.DB[1] * (y / D.DB[1]), D.TW[2] + D.DB[2] * (y / D.DB[1])]; }
  shaftLine(c: Cam): [number[], number[]] {
    const a = proj(c, this.beamAt(c.pos[1] + 100.0)), b = proj(c, this.beamAt(c.pos[1] - 300.0));
    const at = (yy: number) => { const s = (yy - a[1]) / (b[1] - a[1]); return [a[0] + s * (b[0] - a[0]), yy]; };
    return [at(-0.08 * c.H), at(1.10 * c.H)];
  }
  /** final30_well.far_root for one ray (float64) */
  private farRoot(o: number[], d: number[], R: number) {
    const D = this.D, a0 = [o[0] - (D.TW[0] + D.DB[0] * (o[1] / D.DB[1])), o[2] - (D.TW[2] + D.DB[2] * (o[1] / D.DB[1]))];
    const a1 = [d[0] - D.DB[0] * (d[1] / D.DB[1]), d[2] - D.DB[2] * (d[1] / D.DB[1])];
    const A = a1[0] * a1[0] + a1[1] * a1[1], B = 2 * (a0[0] * a1[0] + a0[1] * a1[1]), Cc = a0[0] * a0[0] + a0[1] * a0[1] - R * R;
    return (-B + Math.sqrt(Math.max(B * B - 4 * A * Cc, 0))) / (2 * A);
  }
  private yfEl(el: number) { const F = (this.D.F1080 * this.H) / 1080; return (this.H / 2 - F * Math.tan(el - this.D.PITCH0) - 0.5) / (this.H - 1); }
  scrollPx(c: Cam, d: number) { return ((this.D.Y_CAM27 - c.pos[1]) * c.F) / d; }
  /** r30 续 19: 29.6–30.0 s the previz pitches down (-5 -> -28 deg): the screen layers whip up by F tan(d) (final30_well.whip_px) */
  whipPx(c: Cam) { const d = Math.max(this.D.PITCH0 - Math.asin(Math.max(-1, Math.min(1, c.f[1]))) - 2e-6, 0.0); return c.F * Math.tan(d); }
  // ---------------------------------------------------------------- GL helpers
  private to(t: Target | null) { const gl = this.gl; gl.bindFramebuffer(gl.FRAMEBUFFER, t ? t.fb : null); gl.viewport(0, 0, this.W, this.H); }
  private full() { const gl = this.gl; gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3); }
  private bind(p: Prog, list: [string, WebGLTexture][]) { const gl = this.gl; list.forEach(([n, t], k) => { gl.activeTexture(gl.TEXTURE0 + k); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(p.u(n), k); }); }
  private camU(p: Prog, c: CamP) {
    const gl = this.gl; gl.uniform2f(p.u('uRes'), this.W, this.H); gl.uniform3fv(p.u('uCamPos'), c.pos); gl.uniform3fv(p.u('uCamF'), c.f);
    gl.uniform3fv(p.u('uCamR'), c.r); gl.uniform3fv(p.u('uCamU'), c.u); gl.uniform1f(p.u('uFoc'), c.F);
    gl.uniform1f(p.u('uF1080'), this.D.F1080); gl.uniform1f(p.u('uPitch0'), this.D.PITCH0);
  }
  private shaftU(p: Prog, c: Cam) { const [p0, p1] = this.shaftLine(c); this.gl.uniform4f(p.u('uShaft'), p0[0], p0[1], p1[0], p1[1]); }
  private blend(m: 'none' | 'add' | 'over' | 'max') {
    const gl = this.gl;
    if (m === 'none') { gl.disable(gl.BLEND); return; }
    gl.enable(gl.BLEND);
    if (m === 'max') { gl.blendEquation(gl.MAX); gl.blendFunc(gl.ONE, gl.ONE); return; }
    gl.blendEquation(gl.FUNC_ADD);
    if (m === 'add') gl.blendFunc(gl.ONE, gl.ONE); else gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  }
  private zero(t: Target, v = 0) { const gl = this.gl; this.to(t); this.blend('none'); gl.clearColor(v, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); }
  private copy(src: Target, dst: Target, a = -1) { this.to(dst); this.blend('none'); const p = this.P.copy; this.gl.useProgram(p.p); this.bind(p, [['uSrc', src.tex]]); this.gl.uniform1f(p.u('uA'), a); this.full(); }
  /** cv2.GaussianBlur(src, (sx, sy)) -> dst (tmp b1) */
  private blur(src: Target, dst: Target, sx: number, sy = sx) {
    const gl = this.gl, p = this.P.blur; this.blend('none'); gl.useProgram(p.p);
    this.to(this.T.b1); this.bind(p, [['uSrc', src.tex]]); gl.uniform2i(p.u('uDir'), 1, 0); gl.uniform1i(p.u('uR'), cvR(sx)); gl.uniform1f(p.u('uSig'), sx); this.full();
    this.to(dst); this.bind(p, [['uSrc', this.T.b1.tex]]); gl.uniform2i(p.u('uDir'), 0, 1); gl.uniform1i(p.u('uR'), cvR(sy)); gl.uniform1f(p.u('uSig'), sy); this.full();
  }
  private addw(src: Target, dst: Target, w: number, col?: number[], ch = 0) {
    const gl = this.gl, p = this.P.addw; this.to(dst); this.blend('add'); gl.useProgram(p.p); this.bind(p, [['uSrc', src.tex]]);
    gl.uniform1f(p.u('uW'), w); gl.uniform3fv(p.u('uCol'), col ?? [1, 1, 1]); gl.uniform1i(p.u('uCh'), col ? ch : -1); this.full(); this.blend('none');
  }
  private blurAdd(src: Target, sig: number, w: number, dst: Target, col?: number[]) { this.blur(src, this.T.b2, sig); this.addw(this.T.b2, dst, w, col); }
  private over(src: Target, dst: Target) { const gl = this.gl, p = this.P.over; this.to(dst); this.blend('over'); gl.useProgram(p.p); this.bind(p, [['uSrc', src.tex]]); this.full(); this.blend('none'); }
  private quads(p: Prog, dst: Target, items: Inst[], mode: 'add' | 'over' | 'max', extra?: (p: Prog) => void) {
    if (!items.length) return;
    const gl = this.gl; this.to(dst); gl.useProgram(p.p); gl.uniform2f(p.u('uRes'), this.W, this.H); gl.uniform1i(p.u('uTest'), 0);
    this.bind(p, [['uG', this.T.G0.tex]]); if (extra) extra(p);
    this.blend(mode);
    gl.bindVertexArray(this.qvao); gl.bindBuffer(gl.ARRAY_BUFFER, this.qbuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(items.flat()), gl.STREAM_DRAW);
    gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, items.length);
    gl.blendEquation(gl.FUNC_ADD); this.blend('none');
  }
  private splats(dst: Target, items: SplatI[]) {
    if (!items.length) return;
    const gl = this.gl, p = this.P.splat; this.to(dst); gl.useProgram(p.p); gl.uniform2f(p.u('uRes'), this.W, this.H);
    this.bind(p, [['uG0', this.T.G0.tex], ['uG2', this.T.G0.tex]]); this.blend('add');
    gl.bindVertexArray(this.svao); gl.bindBuffer(gl.ARRAY_BUFFER, this.sbuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(items.flat()), gl.STREAM_DRAW);
    gl.drawArraysInstanced(gl.POINTS, 0, 4, items.length); this.blend('none');
  }
  private gauss(out: Inst[], cx: number, cy: number, sig: number, col: number[], amp: number) {
    const r = Math.trunc(sig * 4 + 2), x0 = Math.max(0, Math.trunc(cx - r)), x1 = Math.min(this.W, Math.trunc(cx + r + 1));
    const y0 = Math.max(0, Math.trunc(cy - r)), y1 = Math.min(this.H, Math.trunc(cy + r + 1));
    if (x0 >= x1 || y0 >= y1) return;
    out.push([x0, x1, y0, y1, cx, cy, Math.fround(2 * sig * sig), amp, col[0], col[1], col[2], 0, 0, 0, 0, 0]);
  }
  /** final30_dive.put_glyph's window */
  private glyph(out: Inst[], cell: number, cx: number, cy: number, size: number, rot: number, amp: number) {
    const R = Math.trunc(size * 0.75 + 2), x0 = Math.max(0, Math.trunc(cx - R)), x1 = Math.min(this.W, Math.trunc(cx + R + 1));
    const y0 = Math.max(0, Math.trunc(cy - R)), y1 = Math.min(this.H, Math.trunc(cy + R + 1));
    if (x0 >= x1 || y0 >= y1) return;
    out.push([x0, x1, y0, y1, cx, cy, size, rot, cell, amp, 0, 0, 0, 0, 0, 0]);
  }
  // ---------------------------------------------------------------- 1. the wall
  private wall(c: Cam, stopBands: boolean) {
    const gl = this.gl, D = this.D, k = this.W / 1920, F = Math.fround;
    // per-band params in F6a's order: (Y, R, L, tile), (lamK, 0.24 nk, 0.036 + 0.022 (1 - nk), 0.11 nk), (0.08 nk, nk, (1 - nk) 0.9, 0.035 nk), (perU, perV, row, -)
    const dh = nrm([c.f[0], 0, c.f[2]]), data = new Float32Array(16 * D.order.length);
    D.order.forEach((j, q) => {
      const [Y, R, jit, L, tl] = D.bands[j];
      const s = this.farRoot(c.pos, dh, R), t_ = Math.min(1, Math.max(0, this.yfEl(Math.atan2(Y - c.pos[1], s))));
      const nk = Math.min(1.0, Math.max(0.3, 0.40 + 0.55 * t_ + jit)), per = (240 + 60 * tl) * D.KAPPA;
      data.set([Y, R, L, tl, k * (1.3 - 0.5 * t_), 0.24 * nk, 0.036 + 0.022 * (1 - nk), 0.11 * nk, 0.08 * nk, nk, (1 - nk) * 0.9, 0.035 * nk,
        (D.KAPPA / per) * 64.0, (1.0 / per) * 64.0 * 1.6, j, 0], 16 * q);
    });
    gl.bindTexture(gl.TEXTURE_2D, this.bp); gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, 4, D.order.length, gl.RGBA, gl.FLOAT, data);
    this.to(stopBands ? this.T.h1 : this.T.s1); this.blend('none');
    const p = this.P.wall; gl.useProgram(p.p); this.camU(p, c); this.shaftU(p, c);
    this.bind(p, [['uProf', this.tx.prof], ['uTB', this.tx.tband], ['uBP', this.bp]]);
    gl.uniform1i(p.u('uNB'), D.order.length); gl.uniform1f(p.u('uK'), k); gl.uniform1f(p.u('uStop'), stopBands ? 1 : 0);
    this.full();
    if (!stopBands) this.blur(this.T.s1, this.T.h1, 0.9 * k + 0.3);
    this.hdr = this.T.h1; void F;
  }
  // ---------------------------------------------------------------- 2. the shaft, its motes
  private shaft(c: Cam) {
    const gl = this.gl, D = this.D, k = this.W / 1920, p = this.P.shaft;
    this.to(this.hdr); this.blend('add'); gl.useProgram(p.p); this.camU(p, c); this.shaftU(p, c); this.bind(p, [['uTM', this.tx.tmisc]]);
    gl.uniform1f(p.u('uK'), k); this.full(); this.blend('none');
    const G: Inst[] = [], col = C('#DCE6FF');
    D.motes.p.forEach((P, i) => {
      const q = proj(c, P);
      if (q[2] > 1 && q[0] > -20 && q[0] < c.W + 20 && q[1] > -20 && q[1] < c.H + 20) this.gauss(G, q[0], q[1], D.motes.sg[i] * k + 0.3, col, D.motes.a[i]);
    });
    this.quads(this.P.gauss, this.hdr, G, 'add');
  }
  // ---------------------------------------------------------------- 3. the near walls
  private nearWalls(c: Cam) {
    const gl = this.gl, D = this.D, k = this.W / 1920, W = this.W, H = this.H, off = this.scrollPx(c, D.D_NW) + this.whipPx(c);
    for (const side of [-1, 1]) {
      const L: Inst[] = [];
      for (const [cx0, cy0, rx0, ry0] of D.near[String(side)]) {
        const cx = cx0 * k, cy = cy0 * k - off, rx = rx0 * k, ry = ry0 * k;
        const xa = Math.trunc(Math.max(0, cx - rx)), xb = Math.trunc(Math.min(W, cx + rx)), ya = Math.trunc(Math.max(0, cy - ry)), yb = Math.trunc(Math.min(H, cy + ry));
        if (xa >= xb || ya >= yb) continue;
        L.push([xa, xb, ya, yb, Math.fround(cx), Math.fround(cy), Math.fround(rx), Math.fround(ry), 0, 0, 0, 0, 0, 0, 0, 0]);
      }
      this.zero(this.T.hn, -1000); this.quads(this.P.lump, this.T.hn, L, 'max');
      let p = this.P.near1; this.to(this.T.na); this.blend('none'); gl.useProgram(p.p); this.bind(p, [['uH', this.T.hn.tex]]); gl.uniform1f(p.u('uK'), k); this.full();
      this.blur(this.T.na, this.T.s2, 3 * k + 1);
      const Lb = nrm([-side * 0.8, -0.3, 0.5]);
      p = this.P.near2; this.to(this.T.s3); gl.useProgram(p.p); this.bind(p, [['uHB', this.T.s2.tex], ['uA', this.T.na.tex]]);
      gl.uniform2f(p.u('uRes'), W, H); gl.uniform3fv(p.u('uLb'), Lb); this.full();
      this.blur(this.T.s3, this.T.s1, 9 * k + 1, 30 * k + 1);
      this.over(this.T.s1, this.hdr);
    }
  }
  // ---------------------------------------------------------------- 4. the ribbon and its glyphs; the shed glyphs
  private birdScreen(c: Cam, t: number) {
    const b = this.birdAt(t), q = proj(c, b.P), q2 = proj(c, [b.P[0] + b.fw[0], b.P[1] + b.fw[1], b.P[2] + b.fw[2]]);
    const ang = Math.atan2(q2[1] - q[1], q2[0] - q[0]), S = (this.D.PK * c.F) / Math.sqrt(dot(sub(b.P, c.pos), sub(b.P, c.pos)));
    return {B: [q[0], q[1]], ang, S};
  }
  private ribbonPath(c: Cam, t: number) {
    const W = this.W, H = this.H, k = W / 1920, {B, ang, S} = this.birdScreen(c, t), u = sstep(26.25, 27.05, t);
    const ax = [Math.cos(ang), Math.sin(ang)], ay = [-ax[1], ax[0]], C0 = [B[0] + ax[0] * 0.02 * S, B[1] + ax[1] * 0.02 * S];
    const th0 = -0.35 * Math.PI, th1 = 2.9 * Math.PI, n = 900, loop: number[][] = [], fr: boolean[] = [];
    for (let i = 0; i < n; i++) {
      const th = i === n - 1 ? th1 : th0 + i * ((th1 - th0) / (n - 1)), f_ = (th - th0) / (th1 - th0);
      const ra = S * (0.78 - 0.62 * f_ ** 0.85) * (1.0 - 0.85 * u ** 1.5), rb = ra * 0.40;
      loop.push([C0[0] + ra * Math.cos(th) * ax[0] + rb * Math.sin(th) * ay[0], C0[1] + ra * Math.cos(th) * ax[1] + rb * Math.sin(th) * ay[1]]);
      fr.push(Math.sin(th) > 0.0);
    }
    const s0 = loop[0], [p0, p1] = this.shaftLine(c);
    const onShaft = (yy: number) => { const s_ = (yy - p0[1]) / (p1[1] - p0[1]); return [p0[0] + s_ * (p1[0] - p0[0]), yy]; };
    const a0 = onShaft(-0.12 * H), a1 = onShaft(-0.03 * H);
    const inc = catmull([a0, a1, [0.5 * (a1[0] + s0[0]) + 30 * k, 0.5 * (a1[1] + s0[1])], s0], 300);
    const P = [...inc, ...loop], front = [...inc.map(() => true), ...fr];
    const m = P.length, tt = P.map((_, i) => (i === m - 1 ? 1 : i * (1 / (m - 1))));
    return {P, front, tt};
  }
  private ribbon(c: Cam, t: number, frontPass: boolean, G1: Inst[], G2: Inst[]) {
    const am = sstep(26.05, 26.25, t) * (1.0 - sstep(26.95, 27.15, t));
    if (am <= 0) return;
    const D = this.D, W = this.W, H = this.H, k = W / 1920, {P, front, tt} = this.ribbonPath(c, t);
    const sel = front.map((f) => (frontPass ? f : !f)), amp = (frontPass ? 1.0 : 0.75) * am, segs: Inst[] = [];
    for (let i = 0; i < P.length - 1; i++) {
      if (!(sel[i] && sel[i + 1])) continue;
      const a = P[i], b = P[i + 1], wv = (30 * (1 - tt[i]) ** 0.8 + 5) * k, w = Math.max(1.0, roundHE(wv));
      const x0 = Math.max(0, Math.trunc(Math.min(a[0], b[0]) - w)), x1 = Math.min(W, Math.trunc(Math.max(a[0], b[0]) + w) + 2);
      const y0 = Math.max(0, Math.trunc(Math.min(a[1], b[1]) - w)), y1 = Math.min(H, Math.trunc(Math.max(a[1], b[1]) + w) + 2);
      if (x0 >= x1 || y0 >= y1) continue;
      const dx = Math.fround(b[0] - a[0]), dy = Math.fround(b[1] - a[1]), L2 = Math.max(dx * dx + dy * dy, 1e-12);
      segs.push([x0, x1, y0, y1, a[0], a[1], b[0], b[1], w, L2, 0, 0, 0, 0, 0, 0]);
    }
    this.zero(this.T.s1); this.quads(this.P.stroke, this.T.s1, segs, 'max');
    this.blur(this.T.s1, this.T.s2, 4 * k + 0.5);
    const gl = this.gl, p = this.P.rtex; this.to(this.T.s3); this.blend('none'); gl.useProgram(p.p); this.bind(p, [['uM', this.T.s2.tex], ['uTM', this.tx.tmisc]]);
    gl.uniform2f(p.u('uRes'), W, H); this.full();
    this.addw(this.T.s3, this.hdr, Math.fround(amp), C('#FFC46B').map((v) => Math.fround(v) * Math.fround(0.12)));
    this.blurAdd(this.T.s3, 24 * k, Math.fround(amp), this.hdr, C('#FF9A3C').map((v) => Math.fround(v) * Math.fround(0.07)));
    const pts: SplatI[] = [], cc = C('#FFD49A');
    P.forEach((q, i) => { if (sel[i]) { const w = 0.50 * (0.30 + 0.70 * tt[i]); pts.push([q[0], q[1], 0, 0, cc[0] * w, cc[1] * w, cc[2] * w, 0, 0, 0, 0, 0]); } });
    this.zero(this.T.s1); this.splats(this.T.s1, pts);
    this.blurAdd(this.T.s1, 1.1 * k + 0.5, Math.fround(1.5 * amp), this.hdr); this.blurAdd(this.T.s1, 7 * k, Math.fround(1.6 * amp), this.hdr); this.blurAdd(this.T.s1, 30 * k, Math.fround(1.1 * amp), this.hdr);
    for (const [f, jx, jy, rot, cell] of D.gly) {
      const i = Math.min(P.length - 2, Math.trunc(f * (P.length - 1)));
      if (!sel[i]) continue;
      const x = P[i][0] + jx * (1 - f) * 14 * k, y = P[i][1] + jy * (1 - f) * 14 * k, dx = P[i + 1][0] - P[i][0], dy = P[i + 1][1] - P[i][1];
      const size = Math.trunc((36 * (1 - f) ** 1.1 + 9) * k) + 3, ang = (-Math.atan2(dy, dx) * 180) / Math.PI + 90 + rot;
      this.glyph(G1, cell, x, y, (size * 64) / 50, -ang, (0.60 * (1 - 0.5 * f) + 0.1) * am);
      this.glyph(G2, cell, x, y, (size * 64) / 50, -ang, 0.22 * am);
    }
  }
  private shedGlyphs(c: Cam, t: number, G1: Inst[], G2: Inst[]) {
    if (!(t >= 27.1 && t < 29.75)) return;
    const D = this.D;
    for (let kk = 0; kk < 28; kk++) {
      const te = 27.1 + (kk / 28) * 2.6, age = t - te;
      if (age < 0 || age > 0.7) continue;
      const b = this.birdAt(te), Q = [b.P[0] - b.fw[0] * 1.4 + Math.sin(kk * 3.1) * age * 2.0, b.P[1] - b.fw[1] * 1.4 + age * 1.5, b.P[2] - b.fw[2] * 1.4 + Math.cos(kk * 1.7) * age * 2.0];
      const q = proj(c, Q); if (q[2] < 1) continue;
      const size = (0.45 * c.F) / q[2], op = 0.8 * (1 - age / 0.7), cell = D.ch[kk % D.ch.length], rot = ((kk * 37) % 50) - 25;
      this.glyph(G1, cell, q[0], q[1], (size * 64) / 50, rot, 0.60 * op); this.glyph(G2, cell, q[0], q[1], (size * 64) / 50, rot, 0.22 * op);
    }
  }
  private glyphComp(G1: Inst[], G2: Inst[]) {
    const k = this.W / 1920, ex = (p: Prog) => this.bind(p, [['uG', this.T.G0.tex], ['uAtlas', this.atlas]]);
    this.zero(this.T.L1); this.quads(this.P.glyph, this.T.L1, G1, 'add', ex);
    this.zero(this.T.L2); this.quads(this.P.glyph, this.T.L2, G2, 'add', ex);
    this.blurAdd(this.T.L1, 0.9 * k, 1, this.hdr, C('#FFE2B0')); this.blurAdd(this.T.L2, 5 * k + 1, 1, this.hdr, C('#FF9A3C'));
  }
  // ---------------------------------------------------------------- 5. the bird, its sparks
  private bird(c: Cam, t: number) {
    const gl = this.gl, k = this.W / 1920, b = this.birdAt(t), fm = -0.2 + (1.25 - -0.2) * sstep(26.45, 27.2, t);
    if (fm < -0.15) return;
    const F_ = nrm(b.fw), Uo = sub(b.up, F_.map((v) => v * dot(b.up, F_))), U_ = nrm(Uo), X_ = cross(U_, F_);
    const R = [[X_[0], U_[0], F_[0]], [X_[1], U_[1], F_[1]], [X_[2], U_[2], F_[2]]];
    const flap = 1.75 * sstep(26.55, 26.85, t) * (1.0 - sstep(27.3, 27.7, t)) + (t > 27.6 && t < 29.6 ? 0.10 * Math.sin(t * 19) : 0.0);
    this.blur(this.hdr, this.T.bs, 4 * k);
    this.blur(this.hdr, this.T.s2, 6 * k); this.to(this.T.rm); const pm = this.P.mean; gl.useProgram(pm.p); this.bind(pm, [['uSrc', this.T.s2.tex]]); this.full();
    this.copy(this.hdr, this.T.bo, 0);
    const env = this.D.env, kc = env.key_cam as number[], light = nrm([0, 1, 2].map((i) => kc[0] * c.r[i] + kc[1] * c.u[i] - kc[2] * c.f[i]));
    this.ch.covA = true;
    this.ch.drawBird(this.T.bo, c, {P: b.P, R, MU: 1.0}, {spread: b.spread, flap, tv: topView(c, b.P, R), form: fm < 1.2 ? fm : undefined}, env, light as V3, this.hdr, this.T.bs, this.T.rm, 4);
    this.ch.covA = false;
    const pr = this.P.covr; this.to(this.T.s1); this.blend('none'); gl.useProgram(pr.p); this.bind(pr, [['uSrc', this.T.bo.tex]]); this.full();
    this.blur(this.T.s1, this.T.s2, 16 * k);
    const dst = this.hdr === this.T.h1 ? this.T.h2 : this.T.h1, pg = this.P.bglow;
    this.to(dst); gl.useProgram(pg.p); this.bind(pg, [['uOut', this.T.bo.tex], ['uG', this.T.s2.tex]]); this.full();
    this.hdr = dst;
  }
  private sparks(c: Cam, t: number) {
    const D = this.D, k = this.W / 1920, S = D.spark, G: Inst[] = [], PK = 77.0 / D.F1080;
    S.te.forEach((te, i) => {
      if (!(te <= t && te > t - 0.6)) return;
      const b = this.birdAt(te), x_ = cross(b.up, b.fw);
      const Q = [0, 1, 2].map((j) => b.P[j] - b.fw[j] * 1.6 + (x_[j] * S.off[i][0] + b.up[j] * -S.off[i][1]) * PK);
      const q = proj(c, Q); if (q[2] < 1) return;
      this.gauss(G, q[0], q[1], 0.6 * k + 0.3, C(S.gold[i] ? '#FFD49A' : '#9FEFFF'), S.amp[i] * (1 - (t - te) / 0.6));
    });
    this.quads(this.P.gauss, this.hdr, G, 'add');
  }
  // ---------------------------------------------------------------- 6. the wisps
  private wisps(c: Cam) {
    const gl = this.gl, D = this.D, W = this.W, H = this.H, k = W / 1920, n = D.wisps.length, wh = this.whipPx(c);
    D.wisps.forEach(([cx, cy, rx, ry, a_, dw], i) => {
      const y = cy * H - this.scrollPx(c, dw) - wh;
      if (y < -0.6 * H || y > 1.6 * H) return;
      const CX = cx * W, RX = rx * k, RY = ry * k;
      const x0 = Math.trunc(CX - RX * 1.4), x1 = Math.trunc(CX + RX * 1.4), y0 = Math.trunc(y - RY * 1.6), y1 = Math.trunc(y + RY * 1.3);
      const w = x1 - x0, h = y1 - y0, xa = Math.max(0, x0), ya = Math.max(0, y0), xb = Math.min(W, x0 + w), yb = Math.min(H, y0 + h);
      if (xa >= xb || ya >= yb) return;
      const p = this.P.wisp; this.to(this.T.s1); this.blend('none'); gl.useProgram(p.p); this.bind(p, [['uTW', this.tx.twisp]]);
      gl.uniform2f(p.u('uRes'), W, H); gl.uniform4f(p.u('uBox'), x0, y0, w, h); gl.uniform4f(p.u('uP'), CX, y, RX, RY);
      gl.uniform3f(p.u('uQ'), a_, Math.min(Math.max(y / H, 0.0), 1.2), 0.1); gl.uniform2i(p.u('uL'), i, n + i); this.full();
      this.blur(this.T.s1, this.T.s2, 8 * k + 1, 60 * k + 1);
      this.over(this.T.s2, this.hdr);
    });
  }
  // ---------------------------------------------------------------- 7. r30 续 19: the bank of cloud that hides the cut (CUT_FS mode 0)
  private cut(c: Cam) {
    const gl = this.gl, D = this.D, p = this.P.cut, W = this.W, H = this.H, k = W / 1920;
    this.to(this.hdr); this.blend('over'); gl.useProgram(p.p); this.bind(p, [['uTC', this.tx.tcut]]); gl.uniform3i(p.u('uTL'), 0, 1, 2);
    gl.uniform2f(p.u('uRes'), W, H); gl.uniform2f(p.u('uVP'), 0, 0); gl.uniform2f(p.u('uC'), CUT_C[0] * W, CUT_C[1] * H);
    gl.uniform1f(p.u('uK'), k); gl.uniform1f(p.u('uS'), this.scrollPx(c, D.D_CUT) + this.whipPx(c)); gl.uniform1f(p.u('uYF'), D.CUT_YF * k);
    gl.uniform1f(p.u('uZ'), 1); gl.uniform1f(p.u('uRh'), 0); gl.uniform1i(p.u('uMode'), 0);
    this.full(); this.blend('none');
  }
  // ---------------------------------------------------------------- a sub-frame, a frame
  sub(t: number, stop = '') {
    const tt = Math.max(t, this.D.T0), c = this.camAt(tt);
    this.wall(c, stop === 'bands');
    if (stop === 'bands' || stop === 'wall') return c;
    this.shaft(c); if (stop === 'shaft') return c;
    this.nearWalls(c); if (stop === 'near') return c;
    let G1: Inst[] = [], G2: Inst[] = [];
    this.ribbon(c, tt, false, G1, G2); this.glyphComp(G1, G2); if (stop === 'back') return c;
    this.bird(c, tt); if (stop === 'bird') return c;
    G1 = []; G2 = [];
    this.ribbon(c, tt, true, G1, G2); this.shedGlyphs(c, tt, G1, G2); this.glyphComp(G1, G2);
    this.sparks(c, tt); if (stop === 'front') return c;
    this.wisps(c); if (stop === 'wisps') return c;
    if (tt >= this.D.CUT_W0) this.cut(c);
    return c;
  }
  render(t: number, grain: boolean, seed: number, nsub = 0, out?: Target) {
    const gl = this.gl, n = nsub || this.D.mb.n, sh = this.D.mb.shutter, acc = this.T.acc;
    this.zero(acc);
    for (let kk = 0; kk < n; kk++) {
      const ts = n > 1 ? t + ((2 * kk - (n - 1)) * sh) / (2 * n) : t;
      this.sub(ts);
      const p = this.P.acc; this.to(acc); this.blend('add'); gl.useProgram(p.p); this.bind(p, [['uSrc', this.hdr.tex]]); gl.uniform1f(p.u('uW'), 1 / n); this.full(); this.blend('none');
    }
    const w = t >= 26.0 ? 1.0 - sstep(26.0, 26.25, t) : 0.0, hexs = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
    const fin = {strength: 0.8, expo: 1, vignette: 0.32 - 0.02 * sstep(29.9, 29.97, t), grain: grain ? 0.012 : 0, seed, top: hexs('#07061A'), bot: hexs('#0A1418')};
    if (w <= 0) { this.post.finish(acc.tex, {...fin, out}); return; }
    this.post.finish(acc.tex, {...fin, out: this.disp});
    const p = this.P.flash; this.to(out ?? null); this.blend('none'); gl.useProgram(p.p); this.bind(p, [['uSrc', this.disp.tex]]); gl.uniform1f(p.u('uW'), w); this.full(); gl.finish();
  }
  dumpStage(t: number, stage: string, ch: number) {
    const gl = this.gl;
    this.sub(t, stage === 'all' ? '' : stage);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, this.W, this.H); this.blend('none');
    const p = this.P.dump; gl.useProgram(p.p); this.bind(p, [['uSrc', this.hdr.tex]]); gl.uniform1i(p.u('uCh'), ch); this.full(); gl.finish();
  }
}
/** scipy_free.catmull (as final30_well uses it): Catmull-Rom through P with end tangents mirrored, n // segs points per segment */
function catmull(Pin: number[][], n = 200): number[][] {
  const P = [[2 * Pin[0][0] - Pin[1][0], 2 * Pin[0][1] - Pin[1][1]], ...Pin, [2 * Pin[Pin.length - 1][0] - Pin[Pin.length - 2][0], 2 * Pin[Pin.length - 1][1] - Pin[Pin.length - 2][1]]];
  const segs = P.length - 3, out: number[][] = [];
  for (let i = 0; i < segs; i++) {
    const [p0, p1, p2, p3] = [P[i], P[i + 1], P[i + 2], P[i + 3]], m = Math.max(2, Math.trunc(n / segs)), last = i === segs - 1;
    for (let j = 0; j < m; j++) {
      const t = last ? (j === m - 1 ? 1 : j * (1 / (m - 1))) : j * (1 / m);
      out.push([0, 1].map((c) => 0.5 * (2 * p1[c] + (-p0[c] + p2[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t * t + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t * t * t)));
    }
  }
  return out;
}
