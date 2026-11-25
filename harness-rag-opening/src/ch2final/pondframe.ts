/**
 * 第 30 轮（续 9）· 荷塘空中一段 43.6–49.5 s 的一帧（成片）：final30_pond.ref 照搬——
 * 每个子帧：pondair 的底子（天、鸣沙山、水、倒影、浮叶、立叶和茎）→ 荷花（lotus_side 的花瓣，3 × 3 子采样，玄奘那朵的金色莲蓬光、金点）
 * → 金色轨迹（m8 的鸟路径按屏幕弧长 0.5 px 一点，加掉下的字迹，两档模糊）→ 翠鸟（chars.ts，F8m 的光，覆盖率进 alpha）→ 萤火（世界里，加倒影）；
 * 8 个子帧平均（1/120 s 快门），泛光在鸟身上压住 92 %，× 1.05、暗角 0.30、颗粒。鸣沙山的环境图每帧按 t 时的镜头重建一次。
 * 遮挡都在 GPU 上查（深度图 T）。和 ch2_concept/final30_pond.py ref 的同一时刻逐像素比。
 */
import {GL, Prog, Target, VS_FULL, bindTarget, program, target} from './glu';
import {Chars, CharsData, topView} from './chars';
import {Post} from './post';
import {DuneEnvGPU, FTarget, ftarget, loadBins} from './pondenv';
import {CamP, PondAir, PondData, project} from './pondair';
import {Dive} from './dive';

export const POND_T0 = 43.6, POND_T1 = 49.5;
const TFAR = 1.0e4;
const hexlin = (h: string) => [0, 2, 4].map((i) => Math.pow(parseInt(h.slice(1 + i, 3 + i), 16) / 255, 2.2));
const GOLD = hexlin('#FFC46B'), FF = hexlin('#FFD27A');

const SPLAT_VS = `#version 300 es
precision highp float;
layout(location = 0) in vec4 aBox; layout(location = 1) in vec4 aG; layout(location = 2) in vec4 aC; layout(location = 3) in vec4 aT1; layout(location = 4) in vec4 aT2;
uniform vec2 uRes; flat out vec4 vG; flat out vec4 vC; flat out vec4 vT1; flat out vec4 vT2;
void main() {
  int c = gl_VertexID % 6; vec2 k = vec2(c == 1 || c == 2 || c == 4 ? 1.0 : 0.0, c == 2 || c == 4 || c == 5 ? 1.0 : 0.0);
  vec2 p = vec2(mix(aBox.x, aBox.y, k.x), uRes.y - mix(aBox.z, aBox.w, k.y));
  gl_Position = vec4(p / uRes * 2.0 - 1.0, 0.0, 1.0); vG = aG; vC = aC; vT1 = aT1; vT2 = aT2;
}`;
// core.add_gauss / final30_pond.splat: exp(-((x + .5 - cx)^2 + (y + .5 - cy)^2) / 2s^2) * amp * colour, inside the box; up to two visibility
// tests on the depth map (T at pixel (x, y) >= threshold; x < 0: none)
const SPLAT_FS = `#version 300 es
precision highp float;
uniform sampler2D uDepth; uniform vec2 uRes;
flat in vec4 vG; flat in vec4 vC; flat in vec4 vT1; flat in vec4 vT2; out vec4 o;
bool pass(vec4 T) {
  if (T.x < 0.0) return true;
  float d = texelFetch(uDepth, ivec2(int(T.x), int(uRes.y) - 1 - int(T.y)), 0).r * ${TFAR.toFixed(1)};
  return d >= T.z;
}
void main() {
  if (!pass(vT1) || !pass(vT2)) discard;
  float x = floor(gl_FragCoord.x), y = uRes.y - 1.0 - floor(gl_FragCoord.y);
  float dx = x + 0.5 - vG.x, dy = y + 0.5 - vG.y;
  o = vec4(vC.rgb * (exp(-(dx * dx + dy * dy) / (2.0 * vG.z * vG.z)) * vG.w), 0.0);
}`;
// air9.lotus_side at the flower's exact place: 3 x 3 sub-samples of each pixel (= lotus_side at 3x + INTER_AREA + paste_sprite);
// out 0: (premultiplied colour * mul * vis, alpha * vis), out 1: the pod glow (hero)
const LOTUS_FS = (hx: Record<string, number[]>) => {
  const v = (h: string) => `vec3(${hx[h].map((x) => x.toPrecision(9)).join(', ')})`;
  return `#version 300 es
precision highp float;
uniform sampler2D uDepth; uniform vec2 uRes; uniform vec3 uA;          // anchor x, y, S = 3 Hpx
uniform float uGlow, uPale, uMul, uDist, uW; uniform int uBud;
layout(location = 0) out vec4 o; layout(location = 1) out vec4 og;
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 OUT; float AL;
void petal(float X3, float Y3, float S, float phi, float L, float w, bool inner, float shade, float bend, float gold_in, float dx, vec3 pink, vec3 deep) {
  float ph = radians(phi); vec2 d = vec2(sin(ph), -cos(ph)), p = vec2(cos(ph), sin(ph));
  float X = X3 - dx * S, Y = Y3;
  float sl = (X * d.x + Y * d.y) / (L * S), tl0 = (X * p.x + Y * p.y) / S;
  float sgn = phi != 0.0 ? sign(phi) : 1.0;
  tl0 -= bend * pow(clamp(sl, 0.0, 1.0), 2.0) * sgn * (abs(phi) > 1.0 ? 1.0 : 0.0);
  float sc = clamp(sl, 0.0, 1.0), hw = w * pow(sin(3.141592653589793 * pow(sc, 1.6)), 0.7) * (sl > 0.0 && sl < 1.0 ? 1.0 : 0.0);
  float edge = (hw - abs(tl0)) * S / 3.0;
  float a = clamp(edge * 1.2 + 0.5, 0.0, 1.0) * ss(0.0, 0.04, hw / w);
  float tl = tl0 / max(hw, 1e-4);
  vec3 white = ${v('#FFF3F4')}, gold = ${v('#FFC46B')};
  float tcol = ss(0.30, 0.92, sl); vec3 c = white * (1.0 - tcol) + pink * tcol;
  float tip = ss(0.78, 1.0, sl) * 0.75; c = c * (1.0 - tip) + deep * tip;
  float marg = ss(0.6, 1.0, abs(tl)) * ss(0.25, 0.7, sl); c = c * (1.0 - 0.45 * marg) + deep * (0.45 * marg);
  c *= 0.90 + 0.10 * (0.5 + 0.5 * cos(tl * 11.0 * 3.141592653589793));
  float mid = exp(-(tl / 0.18) * (tl / 0.18)) * ss(0.1, 0.5, sl) * (1.0 - ss(0.75, 1.0, sl));
  if (inner) { float gin = gold_in * exp(-sl * 2.2) * (1.0 - 0.5 * abs(tl)); c = c * (0.62 + 0.18 * mid) + gold * gin * 1.6; }
  else c *= 0.70 + 0.22 * (1.0 - tl * tl) + 0.15 * mid;
  c *= shade;
  OUT = OUT * (1.0 - a) + c * a; AL = AL + a * (1.0 - AL);
}
void flower(float X3, float Y3, float S, out vec3 col, out float al, out float gl) {
  vec3 white = ${v('#FFF3F4')}, pink = ${v('#F4A0C2')}, deep = ${v('#D84A84')}, gold = ${v('#FFC46B')};
  if (uPale > 0.0) { pink = pink * (1.0 - uPale) + white * uPale; deep = deep * (1.0 - uPale) + ${v('#F2A7C6')} * uPale; }
  OUT = vec3(0.0); AL = 0.0; gl = 0.0;
  if (uBud == 1) {
    petal(X3, Y3, S, -9.0, 0.92, 0.17, false, 0.80, -0.02, 0.0, 0.0, pink, deep); petal(X3, Y3, S, 9.0, 0.92, 0.17, false, 0.80, -0.02, 0.0, 0.0, pink, deep);
    petal(X3, Y3, S, 0.0, 0.98, 0.20, false, 1.0, -0.02, 0.0, 0.0, pink, deep);
  } else {
    float gi = 0.65 * uGlow;
    petal(X3, Y3, S, -42.0, 0.86, 0.15, true, 0.95, 0.06, gi, 0.0, pink, deep); petal(X3, Y3, S, 42.0, 0.86, 0.15, true, 0.95, 0.06, gi, 0.0, pink, deep);
    petal(X3, Y3, S, -22.0, 0.92, 0.16, true, 0.95, 0.06, gi, 0.0, pink, deep); petal(X3, Y3, S, 22.0, 0.92, 0.16, true, 0.95, 0.06, gi, 0.0, pink, deep);
    petal(X3, Y3, S, 0.0, 0.95, 0.165, true, 0.95, 0.06, gi, 0.0, pink, deep);
    float qx = X3 / (0.30 * S), qy = (Y3 + 0.50 * S) / (0.20 * S); gl = exp(-(qx * qx + qy * qy) * 1.4);
    OUT += gold * (gl * 0.9 * uGlow);
    petal(X3, Y3, S, -58.0, 0.80, 0.15, false, 0.78, 0.10, 0.0, -0.02, pink, deep); petal(X3, Y3, S, 58.0, 0.80, 0.15, false, 0.78, 0.10, 0.0, 0.02, pink, deep);
    petal(X3, Y3, S, -38.0, 0.86, 0.165, false, 0.88, 0.10, 0.0, -0.01, pink, deep); petal(X3, Y3, S, 38.0, 0.86, 0.165, false, 0.88, 0.10, 0.0, 0.01, pink, deep);
    petal(X3, Y3, S, -17.0, 0.86, 0.175, false, 0.98, 0.10, 0.0, 0.0, pink, deep); petal(X3, Y3, S, 17.0, 0.86, 0.175, false, 0.98, 0.10, 0.0, 0.0, pink, deep);
  }
  float rx = X3 / (0.07 * S), ry = (Y3 - 0.015 * S) / (0.045 * S), rec = pow(clamp(1.0 - (rx * rx + ry * ry), 0.0, 1.0), 0.5);
  OUT = OUT * (1.0 - rec * 0.9) + ${v('#4F6E33')} * 0.30 * rec * 0.9; AL = max(AL, rec * 0.9);
  col = OUT * AL; al = AL;
}
void main() {
  float x = floor(gl_FragCoord.x), y = uRes.y - 1.0 - floor(gl_FragCoord.y);
  vec3 c = vec3(0.0); float a = 0.0, g = 0.0;
  for (int ky = 0; ky < 3; ky++) for (int kx = 0; kx < 3; kx++) {
    vec3 c1; float a1, g1;
    flower(3.0 * (x + (float(kx) + 0.5) / 3.0 - uA.x) - 0.5, 3.0 * (y + (float(ky) + 0.5) / 3.0 - uA.y) - 0.5, uA.z, c1, a1, g1);
    c += c1; a += a1; g += g1;
  }
  c /= 9.0; a /= 9.0; g /= 9.0;
  float T = texelFetch(uDepth, ivec2(gl_FragCoord.xy), 0).r * ${TFAR.toFixed(1)};
  float vis = T > uDist ? 1.0 : 0.0;
  o = vec4(c * uMul * vis * uW, a * vis * uW); og = vec4(g, 0.0, 0.0, 0.0);
}`;
};
// r30 续 12: 玄奘's lotus still seen from above = the top-down stretch's card (final30_top.hero_card_air): the uw ray onto the flower's plane,
// to m8 (s, l), the card's texture (exact bilinear, clamped), hidden behind nearer things by the depth map; weight uW
const HCARD_FS = `#version 300 es
precision highp float;
uniform sampler2D uCa, uE0, uE1, uDepth; uniform vec2 uRes; uniform vec3 uPos, uF, uR, uU, uTop, uC3, uUWL, uF3, uL3; uniform vec2 uEX, uEY;
uniform float uFoc, uKpm, uS, uW, uPod; out vec4 o;
vec4 bil(sampler2D t, vec2 uv) {
  ivec2 sz = textureSize(t, 0); vec2 f0 = floor(uv), fr = uv - f0; ivec2 a = clamp(ivec2(f0), ivec2(0), sz - 1), b = clamp(ivec2(f0) + 1, ivec2(0), sz - 1);
  return mix(mix(texelFetch(t, ivec2(a.x, a.y), 0), texelFetch(t, ivec2(b.x, a.y), 0), fr.x), mix(texelFetch(t, ivec2(a.x, b.y), 0), texelFetch(t, ivec2(b.x, b.y), 0), fr.x), fr.y);
}
void main() {
  vec2 p = vec2(floor(gl_FragCoord.x), uRes.y - 1.0 - floor(gl_FragCoord.y));
  vec3 D = normalize(uF + ((p.x + 0.5 - uRes.x * 0.5) / uFoc) * uR - ((p.y + 0.5 - uRes.y * 0.5) / uFoc) * uU);
  float tq = (uTop.y - uPos.y) / (abs(D.y) < 1e-9 ? 1e-9 : D.y);
  vec3 v = uPos + D * tq - uUWL; float s = dot(v, uF3) - uC3.x, l = -dot(v, uL3) - uC3.y;
  vec2 uv = vec2((s * uEX.x + l * uEX.y) * uKpm + uS / 2.0 - 0.5, (s * uEY.x + l * uEY.y) * uKpm + uS / 2.0 - 0.5);
  float inn = (uv.x > -1.0 && uv.x < uS && uv.y > -1.0 && uv.y < uS) ? 1.0 : 0.0;
  float T = texelFetch(uDepth, ivec2(gl_FragCoord.xy), 0).r * ${TFAR.toFixed(1)};
  float vis = (tq > 0.0 && T > tq - 0.08) ? uW : 0.0;
  vec4 ca = bil(uCa, uv) * inn; vec3 e0 = bil(uE0, uv).rgb, e = (e0 + (bil(uE1, uv).rgb - e0) * uPod) * inn;
  o = vec4((ca.rgb * 0.66 + e * 1.2) * vis, ca.a * vis);
}`;
// cv2.GaussianBlur, one axis: reflect-101 (uCons 0) or zeros outside (uCons 1, BORDER_CONSTANT)
const BLUR_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform ivec2 uDir; uniform int uR, uCons; uniform float uSig; out vec4 o;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy), n = textureSize(uSrc, 0); vec4 s = vec4(0.0); float ws = 0.0;
  for (int k = -uR; k <= uR; k++) {
    float w = exp(-float(k * k) / (2.0 * uSig * uSig)); ws += w;
    ivec2 q = p + uDir * k;
    if (uCons == 1) { if (q.x < 0 || q.y < 0 || q.x >= n.x || q.y >= n.y) continue; }
    else { if (q.x < 0) q.x = -q.x; if (q.y < 0) q.y = -q.y; if (q.x >= n.x) q.x = 2 * n.x - 2 - q.x; if (q.y >= n.y) q.y = 2 * n.y - 2 - q.y; }
    s += w * texelFetch(uSrc, clamp(q, ivec2(0), n - 1), 0);
  }
  o = s / ws;
}`;
// hdr += GOLD * (a * (k0 A + k1 B + k2 C)): the trail's two blurs, the pod glow
const ADD3_FS = `#version 300 es
precision highp float;
uniform sampler2D uA, uB, uC; uniform vec3 uK, uCol; out vec4 o;
void main() { ivec2 p = ivec2(gl_FragCoord.xy); o = vec4(uCol * (uK.x * texelFetch(uA, p, 0).r + uK.y * texelFetch(uB, p, 0).r + uK.z * texelFetch(uC, p, 0).r), 0.0); }`;
const MEAN_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; out vec4 o;
void main() { vec3 c = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).rgb; o = vec4((c.r + c.g + c.b) / 3.0 / 20.0, 0.0, 0.0, 1.0); }`;
const COPY_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform int uAlpha0; out vec4 o;
void main() { vec4 c = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0); o = uAlpha0 == 1 ? vec4(c.rgb, 0.0) : c; }`;
const ACC_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform float uK; out vec4 o;
void main() { vec4 c = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0); o = (any(isnan(c)) || any(isinf(c)) ? vec4(0.0) : c) * uK; }`;
const ATT_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; out vec4 o;
void main() { o = vec4(texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).a, 0.0, 0.0, 1.0); }`;

const cvR = (sig: number) => ((Math.round(sig * 8 + 1) | 1) - 1) / 2;
type Splat = number[];                                 // box 4, (cx, cy, sig, amp), (r, g, b, 0), test 1 (x, y, thr, 0), test 2
function gauss(out: Splat[], W: number, H: number, cx: number, cy: number, sig: number, col: number[], amp: number, r: number, t1 = [-1, 0, 0, 0], t2 = [-1, 0, 0, 0]) {
  const x0 = Math.max(0, Math.trunc(cx - r)), x1 = Math.min(W, Math.trunc(cx + r + 1)), y0 = Math.max(0, Math.trunc(cy - r)), y1 = Math.min(H, Math.trunc(cy + r + 1));
  if (x0 >= x1 || y0 >= y1) return;
  out.push([x0, x1, y0, y1, cx, cy, sig, amp, col[0], col[1], col[2], 0, ...t1, ...t2]);
}
const addGauss = (out: Splat[], W: number, H: number, cx: number, cy: number, sig: number, col: number[], amp: number, t1?: number[], t2?: number[]) =>
  gauss(out, W, H, cx, cy, sig, col, amp, Math.trunc(sig * 4 + 2), t1, t2);
/** np.interp on an increasing (not strictly) grid */
function interp(x: number, xp: Float64Array, fp: Float64Array) {
  const n = xp.length;
  if (x <= xp[0]) return fp[0];
  if (x >= xp[n - 1]) return fp[n - 1];
  let lo = 0, hi = n - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (xp[m] <= x) lo = m; else hi = m; }
  return fp[lo] + ((x - xp[lo]) * (fp[lo + 1] - fp[lo])) / (xp[lo + 1] - xp[lo]);
}

export class PondFrame {
  gl: GL; air: PondAir; D: PondData; ch: Chars; post: Post; birdEnv: Record<string, number | number[]>; W: number; H: number;
  pSplat: Prog; pLotus: Prog; pBlur: Prog; pAdd3: Prog; pMean: Prog; pCopy: Prog; pAcc: Prog; pAtt: Prog; pHCard: Prog; vao: WebGLVertexArrayObject; svao: WebGLVertexArrayObject; sbuf: WebGLBuffer;
  hdr!: Target; bg!: Target; bs!: Target; rm!: Target; t1!: Target; t2!: Target; t3!: Target; acc!: Target; att!: Target; tl: FTarget; lfb: WebGLFramebuffer; gT!: Target;
  motes: number[][];
  top: {tx: Record<string, WebGLTexture>; J: any; step: {name: string; S: number}} | null = null;     // the top-down stretch's open lotus card
  /** r32 第 11 步 (s8f.json): the leaf's drops on the snap, and the splash from the contact (49.488 s, the 3-frame hold) instead of 49.5 s */
  s8: {drops: number[][]; G: number; YS: number; flash: {t0: number}} | null = null;
  dive: Dive | null = null;                                     // r30 续 14: the splash (the half-water's air pass)
  private constructor(gl: GL, W: number, H: number, air: PondAir, CD: CharsData, ims: TexImageSource[]) {
    this.gl = gl; this.W = W; this.H = H; this.air = air; this.D = air.D;
    const [wingA, wingB, wingC, fold, foldA, finMed, finPar, finAlpha, glyph] = ims;
    this.ch = new Chars(gl, CD, {wingA, wingB, wingC, fold, foldA, finMed, finPar, finAlpha, glyph});
    this.birdEnv = (CD as any).env.bird.F8m;
    this.post = new Post(gl, W, H);
    this.pSplat = program(gl, SPLAT_VS, SPLAT_FS, 'pond splat'); this.pLotus = program(gl, VS_FULL, LOTUS_FS(this.D.consts.cols), 'pond lotus');
    this.pBlur = program(gl, VS_FULL, BLUR_FS, 'pond blur'); this.pAdd3 = program(gl, VS_FULL, ADD3_FS, 'pond add');
    this.pMean = program(gl, VS_FULL, MEAN_FS, 'pond mean'); this.pCopy = program(gl, VS_FULL, COPY_FS, 'pond copy');
    this.pAcc = program(gl, VS_FULL, ACC_FS, 'pond accumulate'); this.pAtt = program(gl, VS_FULL, ATT_FS, 'pond coverage');
    this.pHCard = program(gl, VS_FULL, HCARD_FS, 'pond top lotus card');
    this.vao = gl.createVertexArray()!;
    this.svao = gl.createVertexArray()!; this.sbuf = gl.createBuffer()!;
    gl.bindVertexArray(this.svao); gl.bindBuffer(gl.ARRAY_BUFFER, this.sbuf);
    for (let i = 0; i < 5; i++) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 4, gl.FLOAT, false, 80, 16 * i); gl.vertexAttribDivisor(i, 1); }
    gl.bindVertexArray(null);
    for (const k of ['hdr', 'bg', 'bs', 'rm', 't1', 't2', 't3', 'acc', 'att', 'gT'] as const) (this as any)[k] = target(gl, W, H);
    this.tl = ftarget(gl, W, H, gl.RGBA32F);
    this.lfb = gl.createFramebuffer()!;                           // the lotus: colour into hdr, the pod glow into gT
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.lfb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.hdr.tex, 0);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT1, gl.TEXTURE_2D, this.gT.tex, 0);
    // the hero's 16 gold motes (final30_pond.draw_flowers: rng(47), in its order)
    this.motes = (this.D as any).motes ?? [];
  }
  static async load(gl: GL, W: number, H: number, file: (p: string) => string, dune?: DuneEnvGPU): Promise<PondFrame> {
    const {loadImage} = await import('./glu');
    const [air, CD, ...ims] = await Promise.all([
      PondAir.load(gl, W, H, file, dune),
      fetch(file('ch2final/chars.json')).then((r) => r.json()),
      ...['chars_wing_a', 'chars_wing_b', 'chars_wing_c', 'chars_fold', 'chars_fold_a', 'chars_fin_med', 'chars_fin_par', 'chars_fin_alpha', 'chars_glyph'].map((n) => loadImage(file('ch2final/' + n + '.png'))),
    ]);
    const fr = new PondFrame(gl, W, H, air as PondAir, CD as CharsData, ims as TexImageSource[]);
    // r30 续 12: the top-down stretch's open lotus (final30_top export: f 1.0; pod 0.55) for the steep views
    const J = await fetch(file('ch2final/top/top.json')).then((r) => r.json()), step = J.hero.find((q: any) => Math.abs(q.f - 1.0) < 1e-6);
    const tx = await loadBins(gl, J.tex.filter((h: any) => [step.name + '_ca', step.name + '_e0', step.name + '_e1'].includes(h.name)), file('ch2final/top/'));
    fr.top = {tx, J: {consts: J.consts, lot: J.lot, lot_kpm: J.lot_kpm}, step};
    return fr;
  }
  /** final30_pond.lotus_top_w: how much of 玄奘's lotus is the top view (elevation of the view ray to it, 40 .. 60 deg) */
  topW(c: CamP, top: number[]) {
    const d = [top[0] - c.pos[0], top[1] - c.pos[1], top[2] - c.pos[2]], el = (Math.asin(Math.min(1, Math.max(-1, -d[1] / Math.hypot(d[0], d[1], d[2])))) * 180) / Math.PI;
    const t = Math.min(1, Math.max(0, (el - 40.0) / 20.0)); return t * t * (3 - 2 * t);
  }
  /** final30_top.hero_card_air: the card (weight w) over the hdr, then its two glows */
  private heroCard(c: CamP, top: number[], w: number) {
    const gl = this.gl, T = this.top!, C = T.J.consts, p = this.pHCard, {W, H} = this;
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.hdr.fb); gl.viewport(0, 0, W, H); gl.useProgram(p.p);
    const tex: [string, WebGLTexture][] = [['uCa', T.tx[T.step.name + '_ca']], ['uE0', T.tx[T.step.name + '_e0']], ['uE1', T.tx[T.step.name + '_e1']], ['uDepth', this.air.depth]];
    tex.forEach(([n, t], k) => { gl.activeTexture(gl.TEXTURE0 + k); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(p.u(n), k); });
    gl.uniform2f(p.u('uRes'), W, H); gl.uniform3fv(p.u('uPos'), c.pos); gl.uniform3fv(p.u('uF'), c.f); gl.uniform3fv(p.u('uR'), c.r); gl.uniform3fv(p.u('uU'), c.u);
    gl.uniform1f(p.u('uFoc'), c.F); gl.uniform3fv(p.u('uTop'), top); gl.uniform3fv(p.u('uC3'), T.J.lot); gl.uniform3fv(p.u('uUWL'), C.UWL); gl.uniform3fv(p.u('uF3'), C.F3);
    gl.uniform3fv(p.u('uL3'), C.L3); gl.uniform2fv(p.u('uEX'), C.EX40); gl.uniform2fv(p.u('uEY'), C.EY40);
    gl.uniform1f(p.u('uKpm'), T.J.lot_kpm); gl.uniform1f(p.u('uS'), T.step.S); gl.uniform1f(p.u('uW'), w); gl.uniform1f(p.u('uPod'), 0.55);
    gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.ONE, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE);
    gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.disable(gl.BLEND);
    const [sx, sy] = project(c, top), lam = c.F / Math.max((top[0] - c.pos[0]) * c.f[0] + (top[1] - c.pos[1]) * c.f[1] + (top[2] - c.pos[2]) * c.f[2], 1e-6);
    const RBp = ((75.0 * lam) / T.J.lot_kpm) * C.SC, S: Splat[] = [];
    addGauss(S, W, H, sx, sy, 0.75 * RBp, hexlin('#FFB3CF'), 0.035 * w); addGauss(S, W, H, sx, sy, 0.22 * RBp, hexlin('#FFC860'), 0.20 * w);
    this.splats(this.hdr, S);
  }
  private full(p: Prog, dst: Target | FTarget | null, tex: [string, WebGLTexture][], blend = false) {
    const gl = this.gl;
    if (dst) { gl.bindFramebuffer(gl.FRAMEBUFFER, dst.fb); gl.viewport(0, 0, dst.w, dst.h); }
    gl.useProgram(p.p); tex.forEach(([n, t], k) => { gl.activeTexture(gl.TEXTURE0 + k); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(p.u(n), k); });
    if (blend) { gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); } else gl.disable(gl.BLEND);
    gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.disable(gl.BLEND);
  }
  private blur(src: WebGLTexture, tmp: Target, dst: Target, sig: number, cons = false) {
    const gl = this.gl, R = cvR(sig);
    for (const [s, d, dir] of [[src, tmp, [1, 0]], [tmp.tex, dst, [0, 1]]] as [WebGLTexture, Target, number[]][]) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, d.fb); gl.viewport(0, 0, d.w, d.h); gl.useProgram(this.pBlur.p);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, s); gl.uniform1i(this.pBlur.u('uSrc'), 0);
      gl.uniform2i(this.pBlur.u('uDir'), dir[0], dir[1]); gl.uniform1i(this.pBlur.u('uR'), R); gl.uniform1f(this.pBlur.u('uSig'), sig); gl.uniform1i(this.pBlur.u('uCons'), cons ? 1 : 0);
      gl.disable(gl.BLEND); gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
  }
  private splats(dst: Target | FTarget, S: Splat[]) {
    if (!S.length) return;
    const gl = this.gl, p = this.pSplat;
    gl.bindFramebuffer(gl.FRAMEBUFFER, dst.fb); gl.viewport(0, 0, dst.w, dst.h); gl.useProgram(p.p);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.air.depth); gl.uniform1i(p.u('uDepth'), 0); gl.uniform2f(p.u('uRes'), dst.w, dst.h);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.sbuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(S.flat()), gl.STREAM_DRAW);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
    gl.bindVertexArray(this.svao); gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, S.length);
    gl.disable(gl.BLEND); gl.bindVertexArray(null);
  }
  /** final30_pond.draw_flowers */
  private flowers(c: CamP, k: number) {
    const gl = this.gl, D = this.D, {W, H} = this, p = this.pLotus, F = D.flowers;
    const order = F.map((f, i) => [Math.hypot(f[0] - c.pos[0], f[1] - c.pos[1], f[2] - c.pos[2]), i]).sort((a, b) => b[0] - a[0] || a[1] - b[1]).map((a) => a[1]);
    for (const i of order) {
      const top = F[i], [sx, sy, z] = project(c, top);
      if (z < 0.5 || !(-80 * k < sx && sx < W + 80 * k) || !(0 < sy && sy < H + 40 * k)) continue;
      const d = Math.hypot(top[0] - c.pos[0], top[1] - c.pos[1], top[2] - c.pos[2]), hero = i === 0, Hpx = ((hero ? 0.88 : 0.40) * c.F) / d;
      if (Hpx < 3.5 * k) continue;
      const x0 = Math.max(0, Math.floor(sx - 0.95 * Hpx) - 1), x1 = Math.min(W, Math.ceil(sx + 0.95 * Hpx) + 2), y0 = Math.max(0, Math.floor(sy - 1.34 * Hpx) - 1), y1 = Math.min(H, Math.ceil(sy + 0.22 * Hpx) + 2);
      if (x0 >= x1 || y0 >= y1) continue;
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.lfb); gl.viewport(0, 0, W, H);
      if (hero) { gl.drawBuffers([gl.NONE, gl.COLOR_ATTACHMENT1]); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); }
      gl.drawBuffers([gl.COLOR_ATTACHMENT0, hero ? gl.COLOR_ATTACHMENT1 : gl.NONE]);
      gl.useProgram(p.p); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.air.depth); gl.uniform1i(p.u('uDepth'), 0);
      gl.uniform2f(p.u('uRes'), W, H); gl.uniform3f(p.u('uA'), sx, sy, 3 * Hpx);
      const mh = (D as any).fkind?.[i] === 'mhyq';                    // 莫贺延碛's bloom: pink, open
      gl.uniform1f(p.u('uGlow'), hero ? 1.0 : 0.35); gl.uniform1f(p.u('uPale'), hero || mh ? 0.0 : 0.55); gl.uniform1f(p.u('uMul'), hero ? 0.5 : 0.13);
      gl.uniform1f(p.u('uDist'), d - 0.08); gl.uniform1i(p.u('uBud'), !hero && !mh && i % 3 === 1 ? 1 : 0);
      const wt = hero && this.top ? this.topW(c, top) : 0, ws = 1 - wt; gl.uniform1f(p.u('uW'), ws);
      gl.enable(gl.SCISSOR_TEST); gl.scissor(x0, H - y1, x1 - x0, y1 - y0);
      gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.ONE, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE);   // (the glow target: cleared, drawn once -> = g)
      gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.disable(gl.BLEND); gl.disable(gl.SCISSOR_TEST); gl.drawBuffers([gl.COLOR_ATTACHMENT0, gl.NONE]);
      if (hero) {                                   // paste_sprite's add (the pod glow, blurred with zeros outside), then the gold splats, before nearer flowers
        this.blur(this.gT.tex, this.t1, this.t2, Math.max(1.0, 0.08 * Hpx), true);
        gl.useProgram(this.pAdd3.p); gl.uniform3f(this.pAdd3.u('uK'), 0.30 * ws, 0.0, 0.0); gl.uniform3fv(this.pAdd3.u('uCol'), GOLD);
        this.full(this.pAdd3, this.hdr, [['uA', this.t2.tex], ['uB', this.t2.tex], ['uC', this.t2.tex]], true);
        const hx = sx, hy = sy - 0.5 * Hpx, S: Splat[] = [];
        addGauss(S, W, H, hx, hy, 0.6 * Hpx, GOLD, 0.05 * ws); addGauss(S, W, H, hx, hy, 1.4 * Hpx, GOLD, 0.008 * ws);
        for (const [n1, n2, u] of this.motes) addGauss(S, W, H, hx + 0.35 * Hpx * n1, hy - Math.abs(0.9 * Hpx * n2) - 0.2 * Hpx, 0.6 * k, GOLD, u * ws);
        this.splats(this.hdr, S);
        if (wt > 0) this.heroCard(c, top, wt);
      }
    }
  }
  /** final30_pond.draw_trail: returns the resampled screen points (x, y) for the fireflies, or null */
  private trail(c: CamP, t: number, k: number): number[][] | null {
    const D = this.D, Tr = D.trail, {W, H} = this, P3 = (this.air as any).trailP as Float32Array;
    if (t <= Tr.TL + 1e-3) return null;
    const K = Math.min(Tr.n, Math.ceil((Math.min(t, Tr.TENT) + 1e-9 - Tr.TL) / Tr.dt));
    const PX: number[] = [], PY: number[] = [], TT: number[] = [], DP: number[] = [];
    for (let i = 0; i < K; i++) {
      const q = [P3[3 * i], P3[3 * i + 1], P3[3 * i + 2]], [x, y, z] = project(c, q);
      if (!(z > 0.2)) continue;
      PX.push(x); PY.push(y); TT.push(Tr.TL + i * Tr.dt); DP.push(Math.hypot(q[0] - c.pos[0], q[1] - c.pos[1], q[2] - c.pos[2]));
    }
    const n = PX.length; if (n < 2) return null;
    const L = new Float64Array(n); for (let i = 1; i < n; i++) L[i] = L[i - 1] + Math.hypot(PX[i] - PX[i - 1], PY[i] - PY[i - 1]);
    const DS = 0.5 * k, nu = Math.ceil(L[n - 1] / DS); if (nu < 2) return null;
    const fx = Float64Array.from(PX), fy = Float64Array.from(PY), ff = Float64Array.from(TT.map((v) => (v - Tr.TL) / Math.max(t - Tr.TL, 1e-3))), fd = Float64Array.from(DP);
    const S: Splat[] = [], RS: number[][] = [], AMP = (0.27 * DS) / (1.14 * k);
    for (let j = 0; j < nu; j++) {
      const u = j * DS, x = interp(u, L, fx), y = interp(u, L, fy), f = interp(u, L, ff), d = interp(u, L, fd);
      RS.push([x, y]);
      if (!(-20 < x && x < W + 20 && -20 < y && y < H + 20)) continue;
      const inside = 0 <= x && x < W && 0 <= y && y < H, sig = (0.6 + 0.9 * f) * k;
      gauss(S, W, H, x, y, sig, [1, 0, 0], (AMP * (0.45 + 0.55 * f) * (0.55 + 0.75 * f)) / (0.6 + 0.9 * f), Math.trunc(sig * 3.2 + 2), inside ? [Math.trunc(x), Math.trunc(y), d - 0.05, 0] : [-1, 0, 0, 0]);
    }
    const sh = D.shed;
    for (let i = 0; i < sh.t.length; i++) {
      if (!(sh.t[i] < t)) continue;
      const age = (t - sh.t[i]) / Math.max(t - Tr.TL, 1e-3), o = sh.off[i], Q0 = sh.Q0[i], g = 0.02 + 0.10 * age;
      const Q = [Q0[0] + o[0] * g, Q0[1] + o[1] * g - 0.15 * age, Q0[2] + o[2] * g], [x, y, z] = project(c, Q), d = Math.hypot(Q[0] - c.pos[0], Q[1] - c.pos[1], Q[2] - c.pos[2]);
      if (z < 0.2 || !(0 <= x && x < W && 0 <= y && y < H)) continue;
      const sig = sh.sz[i] * k;
      gauss(S, W, H, x, y, sig, [1, 0, 0], sh.a[i] * (0.25 + 0.75 * (1 - age)) * 0.9, Math.trunc(sig * 3.2 + 2), [Math.trunc(x), Math.trunc(y), d - 0.05, 0]);
    }
    const gl = this.gl;
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.tl.fb); gl.viewport(0, 0, W, H); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    this.splats(this.tl, S);
    this.blur(this.tl.tex, this.t1, this.t2, 3 * k); this.blur(this.tl.tex, this.t1, this.t3, 12 * k);
    gl.useProgram(this.pAdd3.p); gl.uniform3f(this.pAdd3.u('uK'), 1.0, 0.6, 0.25); gl.uniform3fv(this.pAdd3.u('uCol'), GOLD);
    this.full(this.pAdd3, this.hdr, [['uA', this.tl.tex], ['uB', this.t2.tex], ['uC', this.t3.tex]], true);
    const S2: Splat[] = [], x0 = fx[0], y0 = fy[0], core = 1.0 * k + 0.3, halo = 8 * k, amp = 0.08;   // core.add_star_sprite (no spikes)
    addGauss(S2, W, H, x0, y0, core, [1, 1, 1], amp * 6.0); addGauss(S2, W, H, x0, y0, core * 2.5, GOLD, amp * 1.5);
    addGauss(S2, W, H, x0, y0, halo, GOLD, amp * 0.12); addGauss(S2, W, H, x0, y0, halo * 3.0, GOLD, amp * 0.02);
    this.splats(this.hdr, S2);
    return RS;
  }
  /** final30_pond.draw_fireflies */
  private fireflies(c: CamP, t: number, k: number, RS: number[][] | null, bs: number[]) {
    const D = this.D, f = D.ff, {W, H} = this, YS = D.YS, S: Splat[] = [];
    for (let j = 0; j < f.y.length; j++) {
      const sp = f.sp[j], ph = f.ph[j];
      const p = [f.X0[0] + f.xz[j][0] + 0.25 * Math.sin(sp * t + ph), f.y[j] + 0.08 * Math.sin(1.3 * sp * t + 2 * ph), f.X0[1] + f.xz[j][1] + 0.25 * Math.cos(0.8 * sp * t + ph)];
      const [sx, sy, z] = project(c, p), d = Math.hypot(p[0] - c.pos[0], p[1] - c.pos[1], p[2] - c.pos[2]), a = f.a[j];
      if (z < 1.0 || d > 26 || !(2 <= sx && sx < W - 2 && 2 <= sy && sy < H - 2)) continue;
      if (RS) { let m = 1e30; for (const q of RS) m = Math.min(m, Math.hypot(q[0] - sx, q[1] - sy)); if (m < 40 * k) continue; }
      if (Math.hypot(sx - bs[0], sy - bs[1]) < 120 * k) continue;
      const T1 = [Math.trunc(sx), Math.trunc(sy), d - 0.05, 0];
      addGauss(S, W, H, sx, sy, Math.max(0.55 * k, (0.010 * c.F) / d), FF, a * 2.0, T1);
      addGauss(S, W, H, sx, sy, 6 * k, FF, a * 0.02, T1);
      const q = [p[0], 2 * YS - p[1], p[2]], [rx, ry, zr] = project(c, q);
      if (zr < 0.5 || !(0 <= rx && rx < W && 0 <= ry && ry < H)) continue;
      const dq = [q[0] - c.pos[0], q[1] - c.pos[1], q[2] - c.pos[2]], ln = Math.hypot(dq[0], dq[1], dq[2]), tw = (c.pos[1] - YS) / Math.max(1e-6, -dq[1] / ln);
      const T2 = [Math.trunc(rx), Math.trunc(ry), tw - 0.1, 0];
      for (let q_ = 0; q_ < 5; q_++) { const tq = -1 + 0.5 * q_; addGauss(S, W, H, rx + f.jit[j][q_] * 0.5 * k, ry + tq * 3 * k, 0.8 * k, FF, a * 0.16 * (1 - 0.5 * Math.abs(tq)), T1, T2); }
    }
    this.splats(this.hdr, S);
  }
  /** one sub-frame's hdr (rgb) and the bird's coverage (a) into this.hdr */
  sub(t: number, cam?: CamP) {
    const gl = this.gl, k = this.W / 1920, c = this.air.render(t, false, cam), r = this.air.row(t);
    gl.useProgram(this.pCopy.p); gl.uniform1i(this.pCopy.u('uAlpha0'), 1);          // hdr = the base, alpha 0 (the bird writes its coverage there)
    this.full(this.pCopy, this.hdr, [['uSrc', this.air.base.tex]]);
    this.blur(this.air.base.tex, this.t1, this.bs, 4 * k);                          // bs, rm from the base (hdr0)
    this.blur(this.air.base.tex, this.t1, this.t2, 6 * k); this.full(this.pMean, this.rm, [['uSrc', this.t2.tex]]);
    this.flowers(c, k);
    const RS = this.trail(c, t, k);
    const R = [[r[22], r[23], r[24]], [r[25], r[26], r[27]], [r[28], r[29], r[30]]], P: [number, number, number] = [r[19], r[20], r[21]];
    gl.useProgram(this.pCopy.p); gl.uniform1i(this.pCopy.u('uAlpha0'), 0); this.full(this.pCopy, this.bg, [['uSrc', this.hdr.tex]]);
    this.ch.covA = true;
    if (P[1] > this.D.YS - 0.35)                                  // (r30 续 14: cut at the water as it dives in; under it, the water pass draws it)
      this.ch.drawBird(this.hdr, c, {P, R, MU: r[31]}, {spread: r[32], flap: r[33] ?? 0, tv: topView(c, P, R), clip: t > 49.4 ? [this.D.YS, 1] : undefined}, this.birdEnv, this.D.consts.MOON_AIR, this.bg, this.bs, this.rm, 4);
    this.ch.covA = false;
    if (this.s8 && this.dive && t > 45.55 && t < 47.0) this.dive.leafDrops(this.hdr, c, t, this.s8);
    if (this.dive && t >= (this.s8 ? this.s8.flash.t0 : 49.5)) this.dive.air(this.hdr, c, this.air.depth, t);
    const [bx, by] = project(c, P);
    this.fireflies(c, t, k, RS, [bx, by]);
  }
  /** the frame at t into the canvas (or out): the sub-frames' mean, the bloom held back on the bird, finish */
  render(t: number, grain: boolean, seed: number, nsub = 0, out?: Target) {
    const gl = this.gl, n = nsub || this.D.mb.n, sh = this.D.mb.shutter;
    this.air.dune.build(this.air.cam(this.air.row(t)).pos);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.acc.fb); gl.viewport(0, 0, this.W, this.H); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    for (let i = 0; i < n; i++) {
      this.sub(n <= 1 ? t : t + ((2 * i - (n - 1)) / (2 * n)) * sh);
      gl.useProgram(this.pAcc.p); gl.uniform1f(this.pAcc.u('uK'), 1 / n);
      this.full(this.pAcc, this.acc, [['uSrc', this.hdr.tex]], true);
    }
    this.full(this.pAtt, this.t3, [['uSrc', this.acc.tex]]);
    this.blur(this.t3.tex, this.t1, this.att, 1.0 * (this.W / 1920) + 0.3);
    this.post.finish(this.acc.tex, {strength: 0.30, expo: 1.05, vignette: 0.30, grain: grain ? 0.010 : 0, seed, top: [0, 0, 0], bot: [0, 0, 0], att: this.att.tex, out});
  }
}
