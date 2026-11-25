/**
 * 第 30 轮（续 14）· 入水（49.5 s 起）的特效（GPU）：ch2_concept/final30_dive.py 照搬（时间照预演，画法照 F8w）。
 * 空中那遍（PondFrame.sub 调 air）：涟漪、水下透上来的金光、水冠（薄水墙 + 30 根水柱 + 柱尖的珠）、水珠（抛物线，带金的另一层）、泡沫圈。
 * 水下那遍（UnderFrame.sub 调 water / glyphs / gain）：水面下的鸟（chars.ts，切在水面以下，乘水的透射）、空腔气泡（underfx4 的 bubble2）、
 *   水下那截金色轨迹、字迹云（金色宋体字的贴图、三层光晕、金尘）、水下半边提亮。
 * 点都由 CPU 算好位置（和 Python 一样的随机数表），GPU 画高斯点 / 椭圆点（max 或累加进一张草稿的某个通道）、模糊、按 Python 的式子合进 hdr。
 * 数据 public/ch2final/dive/（final30_dive.py export）。
 */
import {GL, Prog, Target, VS_FULL, imageTexture, loadImage, program, target} from './glu';
import {Chars} from './chars';
import {CamU} from './under';

type V3 = [number, number, number];
export interface DiveData {
  TENT: number; T_HIT: number; E: number[]; CS: number; WALL_T: number; G: number; GA: number[]; U1: number[]; U2: number[]; FORM: number[];
  TRAIL_END: number; TRAIL_FADE: number[]; GAIN: number; GAIN_OFF: number[]; GLYPHS: number; CELL: number; ntxt: number; YS: number; U: number;
  SIGT: number[]; MOON_AIR: number[]; cols: Record<string, number[]>;
  wall: {th: number[]; hw: number[]; spk: number[][]}; jets: number[][]; drops: number[][]; foam: number[][]; rings: number[][]; cav: number[][];
  dust: {n: number[][][]; sz: number[][]; amp: number[][]}; bird: {i0: number; hz: number; rows: number[][]}; trail: number[][];
  half: {RHO: number; AIR_MIN: number; UW_MAX: number; DROPS: number[][]; T_DROP: number; span: number[]};
}
const sstep = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const cvR = (sig: number) => ((Math.round(sig * 8 + 1) | 1) - 1) / 2;
const fl = (v: number) => { const s = Number(v).toPrecision(9); return /[.e]/.test(s) ? s : s + '.0'; };
const v3s = (a: number[]) => `vec3(${fl(a[0])}, ${fl(a[1])}, ${fl(a[2])})`;
function proj(c: CamU, W: number, H: number, p: number[]): [number, number, number] {
  const d = [p[0] - c.pos[0], p[1] - c.pos[1], p[2] - c.pos[2]], z = d[0] * c.f[0] + d[1] * c.f[1] + d[2] * c.f[2], zz = Math.abs(z) < 1e-6 ? 1e-6 : z;
  return [W / 2 + (c.F * (d[0] * c.r[0] + d[1] * c.r[1] + d[2] * c.r[2])) / zz, H / 2 - (c.F * (d[0] * c.u[0] + d[1] * c.u[1] + d[2] * c.u[2])) / zz, z];
}
const dist = (a: number[], b: number[]) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

// instanced boxes (image px x0, x1, y0, y1) + three vec4s
const QUAD_VS = `#version 300 es
precision highp float;
layout(location = 0) in vec4 aBox; layout(location = 1) in vec4 aA; layout(location = 2) in vec4 aB; layout(location = 3) in vec4 aC;
uniform vec2 uRes; uniform sampler2D uG; uniform int uTest;
flat out vec4 vA; flat out vec4 vB; flat out vec4 vC;
void main() {
  if (uTest == 1 && aC.w > 0.0) {                           // the trail: hidden where the scene at its centre is nearer (final30_dive.trail_under)
    ivec2 q = ivec2(int(aA.x), int(aA.y));
    float Tc = texelFetch(uG, ivec2(q.x, int(uRes.y) - 1 - q.y), 0).x; Tc = Tc < 1e29 ? Tc : 80.0;
    if (Tc < aC.z) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
  }
  int c = gl_VertexID % 6; vec2 k = vec2(c == 1 || c == 2 || c == 4 ? 1.0 : 0.0, c == 2 || c == 4 || c == 5 ? 1.0 : 0.0);
  vec2 p = vec2(mix(aBox.x, aBox.y, k.x), uRes.y - mix(aBox.z, aBox.w, k.y));
  gl_Position = vec4(p / uRes * 2.0 - 1.0, 0.0, 1.0); vA = aA; vB = aB; vC = aC;
}`;
// f9w.splat (vB.w 0) / splat_e (vB.w 1): vA = (cx, cy, sig | sx, amp), vB = (sy, ang, -, kind); written to every channel (colorMask picks)
const SPLAT_FS = `#version 300 es
precision highp float;
uniform vec2 uRes; flat in vec4 vA; flat in vec4 vB; flat in vec4 vC; out vec4 o;
void main() {
  float x = floor(gl_FragCoord.x), y = uRes.y - 1.0 - floor(gl_FragCoord.y), dx = x + 0.5 - vA.x, dy = y + 0.5 - vA.y, g;
  if (vB.w < 0.5) g = exp(-(dx * dx + dy * dy) / (2.0 * vA.z * vA.z)) * vA.w;
  else { float c = cos(vB.y), s = sin(vB.y), a = dx * c + dy * s, b = -dx * s + dy * c; g = exp(-a * a / (2.0 * vA.z * vA.z) - b * b / (2.0 * vB.x * vB.x)) * vA.w; }
  o = vec4(g);
}`;
// final30_dive.put_glyph: atlas cell j, exact bilinear in the cell; vA = (cx, cy, size, rot deg), vB = (cell j, amp, -, -)
const GLYPH_FS = `#version 300 es
precision highp float;
uniform sampler2D uAtlas; uniform vec2 uRes; flat in vec4 vA; flat in vec4 vB; flat in vec4 vC; out vec4 o;
float at(int x, int y) { return texelFetch(uAtlas, ivec2(x, y), 0).r; }
void main() {
  float x = floor(gl_FragCoord.x), y = uRes.y - 1.0 - floor(gl_FragCoord.y), dx = x + 0.5 - vA.x, dy = y + 0.5 - vA.y;
  float c = cos(radians(vA.w)), s = sin(radians(vA.w)), C = float(CELL);
  float u = (dx * c + dy * s) / vA.z * C + C / 2.0 - 0.5, v = (-dx * s + dy * c) / vA.z * C + C / 2.0 - 0.5;
  if (!(u > -1.0 && u < C && v > -1.0 && v < C)) { o = vec4(0.0); return; }
  float uf = floor(u), vf = floor(v), fu = u - uf, fv = v - vf; int o_ = CELL * int(vB.x);
  int ia = int(clamp(uf, 0.0, C - 1.0)), ib = int(clamp(uf + 1.0, 0.0, C - 1.0)), ja = int(clamp(vf, 0.0, C - 1.0)), jb = int(clamp(vf + 1.0, 0.0, C - 1.0));
  float sm = (at(o_ + ia, ja) * (1.0 - fu) + at(o_ + ib, ja) * fu) * (1.0 - fv) + (at(o_ + ia, jb) * (1.0 - fu) + at(o_ + ib, jb) * fu) * fv;
  o = vec4(sm * vB.y);
}`;
const HEADC = (D: DiveData) => `#version 300 es
precision highp float; precision highp int;
const float PI = 3.141592653589793, TFAR = 1.0e4;
const vec3 GOLD = ${v3s(D.cols.GOLD)}, MOONC = ${v3s(D.cols.MOON_C)}, WATERC = ${v3s(D.cols.WATERC)}, FOAMC = ${v3s(D.cols.FOAMC)};
uniform vec2 uRes; uniform vec3 uCamPos, uCamF, uCamR, uCamU; uniform float uFoc;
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
vec3 ray() { vec2 p = pix(); return normalize(uCamF + ((p.x + 0.5 - uRes.x * 0.5) / uFoc) * uCamR - ((p.y + 0.5 - uRes.y * 0.5) / uFoc) * uCamU); }
`;
// final30_dive.ripples: rings on the water round E, bright on the far side and towards the moon, broken into glints; the air's depth map
const RIPPLE_FS = (D: DiveData) => HEADC(D) + `
uniform sampler2D uDepth; uniform vec3 uE, uToC, uMz; uniform vec2 uRing[4]; uniform int uNR; uniform float uYS; out vec4 o;
float hash01(float a) { uint x = uint(int(mod(a, 900.0))); x ^= x >> 16u; x *= 0x7feb352du; x ^= x >> 15u; x *= 0x846ca68bu; x ^= x >> 16u; return float(x) / 4294967296.0; }
void main() {
  vec3 D = ray(); if (!(D.y < -1e-6)) { o = vec4(0.0); return; }
  float tq = (uYS - uCamPos.y) / D.y, T = texelFetch(uDepth, ivec2(gl_FragCoord.xy), 0).r * TFAR;
  if (!(T > tq - 0.04)) { o = vec4(0.0); return; }
  vec3 X = uCamPos + D * tq; float dx = X.x - uE.x, dz = X.z - uE.z, dE = length(vec2(dx, dz));
  float ux = dx / max(dE, 1e-6), uz = dz / max(dE, 1e-6);
  float far = clamp(-(ux * uToC.x + uz * uToC.z), 0.0, 1.0), moon = clamp(ux * uMz.x + uz * uMz.z, 0.0, 1.0);
  float n = hash01(floor((atan2p(dz, dx) + PI) / (2.0 * PI) * 900.0));
  float b = (0.22 + 0.78 * pow(far, 1.5)) * (0.6 + 0.6 * moon) * (0.5 + 1.1 * n * n * n);
  float w = 1.1 / max(uFoc / max(tq, 1e-3), 1e-3), lay = 0.0;
  for (int i = 0; i < 4; i++) { if (i >= uNR) break; float e = (dE - uRing[i].x) / w; lay += exp(-e * e) * uRing[i].y; }
  o = vec4(MOONC * (lay * b * 0.55), 0.0);
}`;
const GOLDU_FS = (D: DiveData) => HEADC(D) + `
uniform vec3 uGE; out vec4 o;                               // (Ex, Ey, amp); k from uRes
void main() {
  vec2 p = pix(); float k = uRes.x / 1920.0, ex = (p.x - uGE.x) / (70.0 * k), ey = (p.y - uGE.y - 2.0 * k) / (9.0 * k);
  o = vec4(GOLD * (exp(-ex * ex - ey * ey) * (p.y > uGE.y - 2.0 * k ? 1.0 : 0.0) * uGE.z), 0.0);
}`;
// over-blends into the hdr (src (rgb, a): dst' = src + dst (1 - a)); additive layers (a 0)
const COMP_FS = (D: DiveData) => HEADC(D) + `
uniform sampler2D uA, uAB, uB, uBB, uC, uCB1, uCB2, uCB3; uniform int uMode; uniform float uK;
out vec4 o;
void main() {
  ivec2 q = ivec2(gl_FragCoord.xy); vec4 A = texelFetch(uA, q, 0);
  if (uMode == 0) { float al = A.r; o = vec4(WATERC * al + MOONC * (A.g * 0.75 + texelFetch(uAB, q, 0).g * 0.30), al); return; }     // the crown
  if (uMode == 1) { vec4 B = texelFetch(uB, q, 0); o = vec4(MOONC * (B.r * 0.9) + GOLD * (B.g * 0.9 + texelFetch(uBB, q, 0).g * 0.5), 0.0); return; }   // the drops
  if (uMode == 2) { float fm = A.b; o = vec4(FOAMC * (fm * 0.10), 0.45 * fm); return; }                                           // the foam
  vec4 Cc = texelFetch(uC, q, 0), b1 = texelFetch(uCB1, q, 0), b2 = texelFetch(uCB2, q, 0);
  if (uMode == 3) { o = vec4(GOLD * (Cc.r * 0.95 + b1.r * 0.55 + b2.r * 0.22) + GOLD * ((Cc.g + texelFetch(uCB3, q, 0).g * 0.5) * 0.9), 0.0); return; }   // glyphs, dust
  o = vec4(GOLD * ((Cc.b + b1.b * 0.6 + b2.b * 0.25) * uK), 0.0);                                                                // the trail (fade)
}`;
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
const COPY_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; out vec4 o;
void main() { o = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0); }`;
const MEAN_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; out vec4 o;
void main() { vec3 c = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).rgb; o = vec4((c.r + c.g + c.b) / 3.0 / 20.0, 0.0, 0.0, 1.0); }`;
const ZERO_FS = `#version 300 es
precision highp float;
out vec4 o;
void main() { o = vec4(0.0); }`;
type Inst = number[];
/** r32 第 11 步 (s8f.json, ch2_concept/m32_s8.py): the splash scaled up (heights, speeds, radii) and the flash at the contact; unset = as exported */
export interface S8Boost {wall: number; jets: number; drops_v: number; drops_h: number; drop_r: number; ring: number; crown_r: number; tau_max: number; amp?: number}
export interface S8Flash {t0: number; core: number; core_tau: number; halo: number; halo_tau: number}

export class Dive {
  boost: S8Boost | null = null;
  flash: S8Flash | null = null;
  gl: GL; D: DiveData; W: number; H: number; atlas: WebGLTexture; P: Record<string, Prog> = {}; vao: WebGLVertexArrayObject; ivao: WebGLVertexArrayObject; ibuf: WebGLBuffer;
  A!: Target; B!: Target; C!: Target; t1!: Target; b1!: Target; b2!: Target; b3!: Target; tmp!: Target; bs!: Target; rm!: Target;
  private constructor(gl: GL, W: number, H: number, D: DiveData, atlas: TexImageSource) {
    this.gl = gl; this.W = W; this.H = H; this.D = D; this.atlas = imageTexture(gl, atlas);
    gl.bindTexture(gl.TEXTURE_2D, this.atlas); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    const P = (n: string, vs: string, fs: string) => { this.P[n] = program(gl, vs, fs, 'dive ' + n); };
    P('splat', QUAD_VS, SPLAT_FS); P('glyph', QUAD_VS, GLYPH_FS.replace(/CELL/g, String(D.CELL))); P('ripple', VS_FULL, RIPPLE_FS(D)); P('goldu', VS_FULL, GOLDU_FS(D));
    P('comp', VS_FULL, COMP_FS(D)); P('blur', VS_FULL, BLUR_FS); P('copy', VS_FULL, COPY_FS); P('mean', VS_FULL, MEAN_FS); P('zero', VS_FULL, ZERO_FS);
    this.vao = gl.createVertexArray()!; this.ivao = gl.createVertexArray()!; this.ibuf = gl.createBuffer()!;
    gl.bindVertexArray(this.ivao); gl.bindBuffer(gl.ARRAY_BUFFER, this.ibuf);
    for (let i = 0; i < 4; i++) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 4, gl.FLOAT, false, 64, 16 * i); gl.vertexAttribDivisor(i, 1); }
    gl.bindVertexArray(null);
    for (const k of ['A', 'B', 'C', 't1', 'b1', 'b2', 'b3', 'tmp', 'bs', 'rm'] as const) (this as any)[k] = target(gl, W, H);
  }
  static async load(gl: GL, W: number, H: number, file: (p: string) => string): Promise<Dive> {
    const [D, im] = await Promise.all([fetch(file('ch2final/dive/dive.json')).then((r) => r.json()), loadImage(file('ch2final/dive/glyphs.png'))]);
    return new Dive(gl, W, H, D as DiveData, im);
  }
  // ---------------------------------------------------------------- GL helpers
  private to(t: Target) { const gl = this.gl; gl.bindFramebuffer(gl.FRAMEBUFFER, t.fb); gl.viewport(0, 0, t.w, t.h); }
  private full() { const gl = this.gl; gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3); }
  private bind(p: Prog, list: [string, WebGLTexture][]) { const gl = this.gl; list.forEach(([n, t], k) => { gl.activeTexture(gl.TEXTURE0 + k); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(p.u(n), k); }); }
  private cam(p: Prog, c: CamU) {
    const gl = this.gl; gl.uniform2f(p.u('uRes'), this.W, this.H); gl.uniform3fv(p.u('uCamPos'), c.pos); gl.uniform3fv(p.u('uCamF'), c.f);
    gl.uniform3fv(p.u('uCamR'), c.r); gl.uniform3fv(p.u('uCamU'), c.u); gl.uniform1f(p.u('uFoc'), c.F);
  }
  private clear(t: Target) { const gl = this.gl; this.to(t); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); }
  private blend(mode: 'over' | 'add' | 'max' | 'none') {
    const gl = this.gl;
    if (mode === 'none') { gl.disable(gl.BLEND); gl.blendEquation(gl.FUNC_ADD); return; }
    gl.enable(gl.BLEND); gl.blendEquation(mode === 'max' ? gl.MAX : gl.FUNC_ADD);
    if (mode === 'over') gl.blendFuncSeparate(gl.ONE, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE);
    else if (mode === 'add') gl.blendFuncSeparate(gl.ONE, gl.ONE, gl.ZERO, gl.ONE);
    else gl.blendFunc(gl.ONE, gl.ONE);
  }
  /** instanced splats into one channel (0 r, 1 g, 2 b) of dst, added or max'ed */
  private splats(dst: Target, I: Inst[], ch: number, mode: 'add' | 'max', prog = 'splat', g0?: WebGLTexture) {
    if (!I.length) return;
    const gl = this.gl, p = this.P[prog]; this.to(dst); gl.useProgram(p.p); gl.uniform2f(p.u('uRes'), this.W, this.H);
    if (prog === 'glyph') this.bind(p, [['uAtlas', this.atlas]]);
    gl.uniform1i(p.u('uTest'), g0 ? 1 : 0);
    if (g0) { gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, g0); gl.uniform1i(p.u('uG'), 1); }
    gl.colorMask(ch === 0, ch === 1, ch === 2, false); this.blend(mode);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.ibuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(I.flat()), gl.STREAM_DRAW);
    gl.bindVertexArray(this.ivao); gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, I.length); gl.bindVertexArray(null);
    gl.colorMask(true, true, true, true); this.blend('none');
  }
  /** f9w.splat's box: r = int(3.2 sig + 2) */
  private sp(out: Inst[], x: number, y: number, sig: number, amp: number) {
    const r = Math.trunc(sig * 3.2 + 2), x0 = Math.max(0, Math.trunc(x - r)), x1 = Math.min(this.W, Math.trunc(x + r + 1)), y0 = Math.max(0, Math.trunc(y - r)), y1 = Math.min(this.H, Math.trunc(y + r + 1));
    if (x0 < x1 && y0 < y1) out.push([x0, x1, y0, y1, x, y, sig, amp, 0, 0, 0, 0, 0, 0, 0, 0]);
  }
  private spE(out: Inst[], x: number, y: number, sx: number, sy: number, ang: number, amp: number) {
    const r = Math.trunc(Math.max(sx, sy) * 3.2 + 2), x0 = Math.max(0, Math.trunc(x - r)), x1 = Math.min(this.W, Math.trunc(x + r + 1)), y0 = Math.max(0, Math.trunc(y - r)), y1 = Math.min(this.H, Math.trunc(y + r + 1));
    if (x0 < x1 && y0 < y1) out.push([x0, x1, y0, y1, x, y, sx, amp, sy, ang, 0, 1, 0, 0, 0, 0]);
  }
  blur(src: WebGLTexture, dst: Target, sig: number) {
    const gl = this.gl, p = this.P.blur, R = cvR(sig); this.blend('none');
    for (const [s, d, dir] of [[src, this.t1, [1, 0]], [this.t1.tex, dst, [0, 1]]] as [WebGLTexture, Target, number[]][]) {
      this.to(d); gl.useProgram(p.p); this.bind(p, [['uSrc', s]]); gl.uniform2i(p.u('uDir'), dir[0], dir[1]); gl.uniform1i(p.u('uR'), R); gl.uniform1f(p.u('uSig'), sig); this.full();
    }
  }
  private comp(dst: Target, c: CamU, mode: number, bl: 'over' | 'add', k = 1) {
    const gl = this.gl, p = this.P.comp; this.to(dst); gl.useProgram(p.p); this.cam(p, c);
    this.bind(p, [['uA', this.A.tex], ['uAB', this.b1.tex], ['uB', this.B.tex], ['uBB', this.b2.tex], ['uC', this.C.tex], ['uCB1', this.b1.tex], ['uCB2', this.b2.tex], ['uCB3', this.b3.tex]]);
    gl.uniform1i(p.u('uMode'), mode); gl.uniform1f(p.u('uK'), k); this.blend(bl); this.full(); this.blend('none');
  }
  // ---------------------------------------------------------------- the air pass (final30_dive.air_extras), after the bird
  air(dst: Target, c: CamU, depth: WebGLTexture, t: number) {
    const D = this.D, tau = t - D.T_HIT, {W, H} = this, k = W / 1920, gl = this.gl, Bo = this.boost;
    if (tau < 0 || tau > (Bo ? Bo.tau_max : 1.2)) return;
    const E = D.E, Y = [0, 1, 0], ppm = c.F / dist(E, c.pos), P2 = (p: number[]) => proj(c, W, H, p);
    const kA = Bo ? Bo.amp ?? 1 : 1, kW = Bo ? Bo.wall : 1, kJ = Bo ? Bo.jets : 1, kV = Bo ? Bo.drops_v : 1, kH = Bo ? Bo.drops_h : 1, kR = Bo ? Bo.drop_r : 1, kG = Bo ? Bo.ring : 1, kC = Bo ? Bo.crown_r : 1;
    // ripples
    const rr = D.rings.filter(([b]) => tau > b).map(([b, a]) => [(0.06 + 0.55 * (tau - b)) * kG, a * Math.exp(-(tau - b) / 0.45) * sstep(0.0, 0.03, tau - b)]);
    if (rr.length) {
      const toC = [c.pos[0] - E[0], 0, c.pos[2] - E[2]], ln = Math.hypot(toC[0], toC[2]); toC[0] /= ln; toC[2] /= ln;
      const mz = [D.MOON_AIR[0], 0, D.MOON_AIR[2]], lm = Math.hypot(mz[0], mz[2]); mz[0] /= lm; mz[2] /= lm;
      const p = this.P.ripple; this.to(dst); gl.useProgram(p.p); this.cam(p, c); this.bind(p, [['uDepth', depth]]);
      gl.uniform3fv(p.u('uE'), E); gl.uniform3fv(p.u('uToC'), toC); gl.uniform3fv(p.u('uMz'), mz); gl.uniform1f(p.u('uYS'), D.YS);
      gl.uniform2fv(p.u('uRing'), rr.flat().concat(Array(8).fill(0)).slice(0, 8)); gl.uniform1i(p.u('uNR'), rr.length); this.blend('add'); this.full(); this.blend('none');
    }
    // the gold under the surface
    const ga = 0.05 * Math.exp(-tau / 0.35);
    if (ga >= 0.002) {
      const [ex, ey] = P2(E), p = this.P.goldu; this.to(dst); gl.useProgram(p.p); this.cam(p, c); gl.uniform3f(p.u('uGE'), ex, ey, ga); this.blend('add'); this.full(); this.blend('none');
    }
    // the crown: the thin wall, the columns, the beads
    this.clear(this.A); const AL: Inst[] = [], EM: Inst[] = [];
    const wenv = Math.sin(Math.PI * Math.min(Math.max(tau / (D.WALL_T * Math.sqrt(kW)), 0), 1));      // (a taller wall takes longer: t ~ sqrt(h))
    if (wenv > 0.01) {
      D.wall.th.forEach((t_, i) => {
        const o = [Math.cos(t_), 0, Math.sin(t_)], rb = 0.058 * D.CS * kC * (1 + 1.2 * tau), h_ = D.wall.hw[i] * kW * wenv;
        let last: number[] = [0, 0];
        for (let j = 0; j < 8; j++) {
          const s_ = j / 7, q = P2([E[0] + o[0] * rb + o[0] * 0.012 * s_, E[1] + h_ * s_, E[2] + o[2] * rb + o[2] * 0.012 * s_]);
          this.sp(AL, q[0], q[1], Math.max(0.8 * k, 0.008 * ppm), 0.16 * (1 - 0.6 * s_) * wenv);
          if (D.wall.spk[i][j]) this.sp(EM, q[0], q[1], 0.5 * k, (0.05 + 0.10 * s_) * wenv);
          last = q;
        }
        this.sp(EM, last[0], last[1], 0.5 * k, 0.25 * wenv);
      });
    }
    for (const [th_, h0, rc0, lean0, wid0, rb0, rb1] of D.jets) {
      const h = h0 * kJ, rc = rc0 * kC, lean = lean0 * Math.sqrt(kJ), wid = wid0 * Math.sqrt(kJ);
      const v = Math.sqrt(2 * D.G * h), Hj = v * tau - 0.5 * D.G * tau * tau;
      if (Hj <= 0.002) continue;
      const o = [Math.cos(th_), 0, Math.sin(th_)], B = [E[0] + o[0] * rc * (1 + 0.8 * tau), E[1], E[2] + o[2] * rc * (1 + 0.8 * tau)], qh = Hj / h;
      let tip: number[] = B;
      for (let jj = 0; jj < 26; jj++) {
        const t = jj / 25, lv = lean * qh * (t + 0.6 * t * t), hv = Hj * (t - 0.18 * t * t);
        const Pp = [B[0] + o[0] * lv, B[1] + hv, B[2] + o[2] * lv], q = P2(Pp);
        const wpx = Math.max(0.5 * k, wid * 0.55 * (1 - 0.8 * t) * ppm);
        this.sp(AL, q[0], q[1], wpx * 0.45, 0.22 * (1 - 0.5 * t)); this.sp(EM, q[0], q[1], 0.45 * k, (0.025 + 0.10 * t * t) * kA);
        tip = Pp;
      }
      if (tau < v / D.G) [rb0, rb1].forEach((r_, b_) => {
        const dq = P2([tip[0] + o[0] * (0.008 + 0.012 * b_), tip[1] + (0.012 + 0.02 * b_) * r_, tip[2] + o[2] * (0.008 + 0.012 * b_)]);
        this.sp(EM, dq[0], dq[1], Math.max(0.5 * k, 0.0022 * ppm * (1 - 0.4 * b_)), 0.9 - 0.4 * b_);
      });
    }
    this.splats(this.A, AL, 0, 'max'); this.splats(this.A, EM, 1, 'add');
    this.blur(this.A.tex, this.b1, 2.0 * k); this.comp(dst, c, 0, 'over');
    // the drops
    this.clear(this.B); const DL: Inst[] = [], DG: Inst[] = [];
    for (const [th_, vh0, vv0, t0, rr0, amp, gold] of D.drops) {
      const a = tau - t0; if (a <= 0) continue;
      const vh = vh0 * kH, vv = vv0 * kV, rr_ = rr0 * kR;
      const y = 0.08 + vv * a - 0.5 * D.G * a * a; if (y <= 0) continue;
      const o = [Math.cos(th_), 0, Math.sin(th_)], p = [E[0] + o[0] * (0.06 * kC + vh * a), E[1] + y, E[2] + o[2] * (0.06 * kC + vh * a)], v3 = [o[0] * vh, vv - D.G * a, o[2] * vh];
      const q = P2(p), q2 = P2([p[0] + v3[0] * 0.01, p[1] + v3[1] * 0.01, p[2] + v3[2] * 0.01]);
      if (q[2] < 0.2) continue;
      const ang = Math.atan2(q2[1] - q[1], q2[0] - q[0]), rpx = Math.max(0.45 * k, rr_ * ppm);
      this.spE(gold > 0.5 ? DG : DL, q[0], q[1], rpx * 1.5, rpx, ang, amp * kA);
    }
    const Fl = this.flash;                                         // r32 第 11 步: the hit -- a white core and a gold bloom at the entry point
    if (Fl) {
      const q = P2([E[0], E[1] + 0.05, E[2]]), fc = Fl.core * Math.exp(-tau / Fl.core_tau), fh = Fl.halo * Math.exp(-tau / Fl.halo_tau);
      if (q[2] > 0.2) {
        if (fc > 0.01) this.sp(DL, q[0], q[1], Math.max(2.5 * k, 0.03 * ppm), fc);
        if (fh > 0.01) this.sp(DG, q[0], q[1], Math.max(14 * k, 0.16 * ppm), fh);
      }
    }
    this.splats(this.B, DL, 0, 'add'); this.splats(this.B, DG, 1, 'add');
    this.blur(this.B.tex, this.b2, 3 * k); this.comp(dst, c, 1, 'add');
    // the foam
    const f_ = sstep(0.0, 0.03, tau) * Math.exp(-tau / 0.5);
    if (f_ >= 0.01) {
      this.clear(this.A); const FM: Inst[] = [];
      for (const [t_, rr_, sz, amp] of D.foam) {
        const q = P2([E[0] + Math.cos(t_) * rr_ * kG * (1 + 1.5 * tau), E[1] + 0.003, E[2] + Math.sin(t_) * rr_ * kG * (1 + 1.5 * tau)]);
        this.sp(FM, q[0], q[1], Math.max(0.7 * k, 0.006 * ppm) * sz, amp * f_);
      }
      this.splats(this.A, FM, 2, 'max'); this.comp(dst, c, 2, 'over');
    }
  }
  /** r32 第 11 步: the water flung off 玄奘's leaf as it snaps back (s8f.json drops: t0, position, velocity, radius m, amp, gold),
   *  each a small moonlit (or gold) point on a parabola, drawn like the entry's drops; gone when it falls back into the pond */
  leafDrops(dst: Target, c: CamU, t: number, S: {drops: number[][]; G: number; YS: number}) {
    const {W, H} = this, k = W / 1920, DL: Inst[] = [], DG: Inst[] = [];
    for (const [t0, x, y, z, vx, vy, vz, rad, amp, gold] of S.drops) {
      const a = t - t0; if (a <= 0 || a > 1.4) continue;
      const p = [x + vx * a, y + vy * a - 0.5 * S.G * a * a, z + vz * a]; if (p[1] < S.YS) continue;
      const v3 = [vx, vy - S.G * a, vz], q = proj(c, W, H, p), q2 = proj(c, W, H, [p[0] + v3[0] * 0.01, p[1] + v3[1] * 0.01, p[2] + v3[2] * 0.01]);
      if (q[2] < 0.2) continue;
      const ang = Math.atan2(q2[1] - q[1], q2[0] - q[0]), rpx = Math.max(0.8 * k, (rad * c.F) / dist(p, c.pos));
      this.spE(gold > 0.5 ? DG : DL, q[0], q[1], rpx * 1.5, rpx, ang, amp * 1.4 * (1 - sstep(0.9, 1.4, a)));
    }
    if (!DL.length && !DG.length) return;
    this.clear(this.B); this.splats(this.B, DL, 0, 'add'); this.splats(this.B, DG, 1, 'add');
    this.blur(this.B.tex, this.b2, 3 * k); this.comp(dst, c, 1, 'add');
  }
  /** r32 reads (S9): the answer's glyphs lifting off the page into the 西行 hole (src/ch2r32/reads.ts s9Glyphs: world point, cell size m,
   *  alpha, atlas cell, rotation), their gold dust and the hole's flash as each arrives -- drawn as the glyph cloud (gold, three glows) */
  floatGlyphs(dst: Target, c: CamU, G: {items: {p: number[]; size: number; a: number; cell: number; rot: number}[]; flashes: {p: number[]; amp: number}[]; dust: {p: number[]; a: number}[]}) {
    if (!G.items.length && !G.flashes.length) return;
    const {W, H} = this, k = W / 1920, GI: Inst[] = [], DU: Inst[] = [];
    for (const g of G.items) {
      const q = proj(c, W, H, g.p), d = dist(g.p, c.pos);
      if (q[2] < 0.05) continue;
      const size = (g.size * c.F) / d, R = Math.trunc(size * 0.75 + 2);
      const x0 = Math.max(0, Math.trunc(q[0] - R)), x1 = Math.min(W, Math.trunc(q[0] + R + 1)), y0 = Math.max(0, Math.trunc(q[1] - R)), y1 = Math.min(H, Math.trunc(q[1] + R + 1));
      if (x0 < x1 && y0 < y1) GI.push([x0, x1, y0, y1, q[0], q[1], size, g.rot, g.cell, g.a, 0, 0, 0, 0, 0, 0]);
    }
    for (const u of G.dust) { const q = proj(c, W, H, u.p); if (q[2] > 0.05) this.sp(DU, q[0], q[1], 1.6 * k, 0.6 * u.a); }
    for (const f of G.flashes) {
      const q = proj(c, W, H, f.p);
      if (q[2] > 0.05) { this.sp(DU, q[0], q[1], 3.5 * k, 1.6 * f.amp); this.sp(DU, q[0], q[1], 14 * k, 0.35 * f.amp); }
    }
    this.clear(this.C); this.splats(this.C, GI, 0, 'add', 'glyph'); this.splats(this.C, DU, 1, 'add');
    this.blur(this.C.tex, this.b1, 1.6 * k); this.blur(this.C.tex, this.b2, 7 * k); this.blur(this.C.tex, this.b3, 2.5 * k);
    this.comp(dst, c, 3, 'add');
  }
  // ---------------------------------------------------------------- the water pass (final30_dive.water_extras), before the fish
  /** the bird under the surface: (P, R rows, MU, spread) at t from the export, or null */
  birdUnder(t: number) {
    const B = this.D.bird, f = t * B.hz - B.i0, i0 = Math.floor(f), w = f - i0;
    if (i0 < 0 || i0 + 1 >= B.rows.length) return null;
    return B.rows[i0].map((v, j) => v * (1 - w) + B.rows[i0 + 1][j] * w);
  }
  water(dst: Target, c: CamU, g0: WebGLTexture, t: number, ch: Chars, birdEnv: Record<string, number | number[]>, bubbles: (items: [number[], number, number, number, number][]) => void) {
    const D = this.D, {W, H} = this, k = W / 1920, gl = this.gl;
    if (t < D.TENT - 0.02 || t > D.TRAIL_FADE[1]) return;
    if (t < 49.82) {                                          // the bird under the surface (the previz shrinks it 49.6–49.8 s)
      const b = this.birdUnder(t);
      if (b && b[12] >= 1e-3 * D.U && b[1] <= D.YS + 0.25) {
        const P: V3 = [b[0], b[1], b[2]], R = [[b[3], b[4], b[5]], [b[6], b[7], b[8]], [b[9], b[10], b[11]]];
        this.blur(dst.tex, this.bs, 4 * k); this.blur(dst.tex, this.b1, 6 * k);
        this.to(this.rm); let p = this.P.mean; gl.useProgram(p.p); this.bind(p, [['uSrc', this.b1.tex]]); this.full();
        this.to(this.tmp); p = this.P.copy; gl.useProgram(p.p); this.bind(p, [['uSrc', dst.tex]]); this.full();
        ch.drawBird(this.tmp, c as any, {P, R, MU: b[12]}, {spread: b[13], clip: [D.YS, -1]}, birdEnv, [0, 1, 0], dst, this.bs, this.rm, 4);
        const d = dist(P, c.pos), tm = D.SIGT.map((s) => Math.exp(-s * d * 0.35));
        this.to(dst); p = this.P.copy; gl.useProgram(p.p); this.bind(p, [['uSrc', this.tmp.tex]]);
        gl.enable(gl.BLEND); gl.blendFunc(gl.CONSTANT_COLOR, gl.ONE_MINUS_CONSTANT_COLOR); gl.blendColor(tm[0], tm[1], tm[2], 0); this.full(); this.blend('none');
      }
    }
    // the cavity bubbles: they rise and pop at the surface
    const items: [number[], number, number, number, number][] = [];
    for (const [t0, dx, dep, dz, vr, r] of D.cav) {
      const a = t - D.TENT - t0; if (a <= 0) continue;
      const y = D.YS - dep + vr * a; if (y > D.YS - 0.3 * r) continue;
      items.push([[D.E[0] + dx, y, D.E[2] + dz], r, 0.9, sstep(0.0, 0.03, a), 1.2]);
    }
    if (items.length) bubbles(items);
    // the trail's last stretch under the surface
    const fade = 1 - sstep(D.TRAIL_FADE[0], D.TRAIL_FADE[1], t), te = Math.min(t, D.TRAIL_END);
    if (fade > 0 && te > D.TENT + 0.004) {
      const n = Math.min(D.trail.length, Math.floor((te - D.TENT) / 0.0005 + 1e-9) + 1), pts: number[][] = [];
      for (let i = 0; i < n; i++) { const q = proj(c, W, H, D.trail[i]); if (q[2] > 0.2) pts.push([q[0], q[1], dist(D.trail[i], c.pos)]); }
      if (pts.length >= 2) {
        const L = [0]; for (let i = 1; i < pts.length; i++) L.push(L[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
        const DS = 0.5 * k, AMP = (0.27 * DS) / (1.14 * k), SIGM = (D.SIGT[0] + D.SIGT[1] + D.SIGT[2]) / 3, TI: Inst[] = [];
        const interp = (u: number, col: number) => { let j = 0; while (j < L.length - 2 && L[j + 1] <= u) j++; const w = (u - L[j]) / Math.max(L[j + 1] - L[j], 1e-12); return pts[j][col] + (pts[j + 1][col] - pts[j][col]) * Math.min(Math.max(w, 0), 1); };
        for (let u = 0; u < L[L.length - 1]; u += DS) {
          const x = interp(u, 0), y = interp(u, 1), d = interp(u, 2);
          if (!(-20 < x && x < W + 20 && -20 < y && y < H + 20)) continue;
          const sig = 1.5 * k, r = Math.trunc(sig * 3.2 + 2), x0 = Math.max(0, Math.trunc(x - r)), x1 = Math.min(W, Math.trunc(x + r + 1)), y0 = Math.max(0, Math.trunc(y - r)), y1 = Math.min(H, Math.trunc(y + r + 1));
          const on = 0 <= x && x < W && 0 <= y && y < H ? 1 : 0;
          if (x0 < x1 && y0 < y1) TI.push([x0, x1, y0, y1, x, y, sig, AMP * Math.exp(-SIGM * d * 0.35), 0, 0, 0, 0, 0, 0, d - 0.05, on]);
        }
        this.clear(this.C); this.splats(this.C, TI, 2, 'add', 'splat', g0);
        this.blur(this.C.tex, this.b1, 3 * k); this.blur(this.C.tex, this.b2, 12 * k); this.comp(dst, c, 4, 'add', fade);
      }
    }
  }
  /** the glyph cloud (after the fish): r = the under rows' row (fish P r[27..29], X r[30..32], Y r[33..35], Z r[36..38]) */
  glyphs(dst: Target, c: CamU, t: number, r: number[]) {
    const D = this.D, {W, H} = this, k = W / 1920;
    const gA = sstep(D.GA[0], D.GA[1], t) * (1 - sstep(D.GA[2], D.GA[3], t));
    if (gA <= 0.001) return;
    const P = [r[27], r[28], r[29]], bd = [r[33], r[34], r[35]], bf = [r[36], r[37], r[38]];
    const cr = [bd[1] * bf[2] - bd[2] * bf[1], bd[2] * bf[0] - bd[0] * bf[2], bd[0] * bf[1] - bd[1] * bf[0]], lb = Math.hypot(cr[0], cr[1], cr[2]), br = cr.map((v) => v / lb);
    const u1 = sstep(D.U1[0], D.U1[1], t), u2 = sstep(D.U2[0], D.U2[1], t), a = 0.85 * gA, SIGM = (D.SIGT[0] + D.SIGT[1] + D.SIGT[2]) / 3;
    const GI: Inst[] = [], DU: Inst[] = [];
    for (let kk = 0; kk < D.GLYPHS; kk++) {
      const ang = kk * 2.399 + t * 7.0, rad = (0.25 + 1.1 * u1) * (1 - 0.85 * u2), along = (kk / 27 - 0.5) * (1.8 - 0.9 * u2);
      const p = [0, 1, 2].map((i) => P[i] + (bf[i] * along + br[i] * Math.cos(ang) * rad + bd[i] * Math.sin(ang) * rad) * D.U);
      const d = dist(p, c.pos), q = proj(c, W, H, p);
      if (q[2] < 0.2) continue;
      const att = Math.exp(-SIGM * d * 0.35), size = (0.078 * c.F) / d, rot = ((kk * 37) % 40 - 20) + 25 * Math.sin(1.3 * t + kk);
      const R = Math.trunc(size * 0.75 + 2), x0 = Math.max(0, Math.trunc(q[0] - R)), x1 = Math.min(W, Math.trunc(q[0] + R + 1)), y0 = Math.max(0, Math.trunc(q[1] - R)), y1 = Math.min(H, Math.trunc(q[1] + R + 1));
      if (x0 < x1 && y0 < y1) GI.push([x0, x1, y0, y1, q[0], q[1], size, rot, kk % D.ntxt, a * att, 0, 0, 0, 0, 0, 0]);
      for (let j = 0; j < 6; j++) this.sp(DU, q[0] + D.dust.n[kk][j][0] * size * 0.6, q[1] + D.dust.n[kk][j][1] * size * 0.6, D.dust.sz[kk][j] * k, D.dust.amp[kk][j] * a * att * 0.5);
    }
    this.clear(this.C); this.splats(this.C, GI, 0, 'add', 'glyph'); this.splats(this.C, DU, 1, 'add');
    this.blur(this.C.tex, this.b1, 1.6 * k); this.blur(this.C.tex, this.b2, 7 * k); this.blur(this.C.tex, this.b3, 2.5 * k);
    this.comp(dst, c, 3, 'add');
  }
  /** the water half x g (final30_dive.water_gain) */
  gain(dst: Target, g: number) {
    if (g === 1) return;
    const gl = this.gl, p = this.P.zero; this.to(dst); gl.useProgram(p.p);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ZERO, gl.CONSTANT_COLOR); gl.blendColor(g, g, g, 1); this.full(); this.blend('none');
  }
}
