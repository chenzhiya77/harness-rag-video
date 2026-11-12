/**
 * 第 30 轮 · 成片的收尾（共用）：core.bloom（五档 σ 1.3 / 4 / 12 / 36 / 100，INTER_AREA 降采样、reflect-101 模糊、双线性放大）+
 * core.finish（ACES、gamma、底色 screen、暗角、颗粒）。和 nebula.ts 里的同一套（那边是 F1 / F2 的参数写死的），这里参数可调：
 * 水下 = finish(bloom(hdr, 0.30) × 1.05, 底色黑、暗角 0.30、颗粒 0.010)。荷塘（续 9）：泛光加的那份乘 (1 − 0.92 att)（att = 鸟的覆盖率模糊）。
 * 正俯视（续 11，F7 的收尾 final30_top.post_f7）：泛光的档位和权重可换、阈值（先减 thresh 再泛光）、收尾后的 S 曲线（np.interp）、画到目标里（交叉淡化用）。
 */
import {GL, Prog, Target, VS_FULL, bindTarget, clear, cvRadius, program, target} from './glu';

const BLOOM = [[1.3, 0.3], [4.0, 0.16], [12.0, 0.09], [36.0, 0.06], [100.0, 0.04]];
const BLUR_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform ivec2 uDir; uniform int uR; uniform float uSig;
out vec4 o;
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
const AREA_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform int uAxis; uniform float uScale;
out vec4 o;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy), n = textureSize(uSrc, 0);
  float i = float(uAxis == 0 ? p.x : p.y), a = i * uScale, b = (i + 1.0) * uScale;
  vec4 s = vec4(0.0);
  for (int j = int(floor(a)); j < int(ceil(b)); j++) {
    float w = min(float(j) + 1.0, b) - max(float(j), a);
    ivec2 q = uAxis == 0 ? ivec2(j, p.y) : ivec2(p.x, j);
    s += w * texelFetch(uSrc, clamp(q, ivec2(0), n - 1), 0);
  }
  o = s / uScale;
}`;
const THR_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform float uThr; out vec4 o;
void main() { o = max(texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0) - uThr, 0.0); }`;
const ADDW_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform float uW; uniform vec2 uSize;
out vec4 o;
void main() { o = uW * texture(uSrc, gl_FragCoord.xy / uSize); }`;
const FINISH_FS = `#version 300 es
precision highp float;
uniform sampler2D uHdr, uAcc, uAtt;
uniform vec3 uTop, uBot; uniform float uH, uW, uGrain, uSeed, uStrength, uExpo, uVig; uniform int uAttOn, uSCOn; uniform float uSx[6], uSy[6];
out vec4 o;
vec3 aces(vec3 x) { return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0); }
float scurve(float x) {                                   // np.interp(x, uSx, uSy)
  if (x <= uSx[0]) return uSy[0];
  for (int i = 0; i < 5; i++) if (x <= uSx[i + 1]) return uSy[i] + (x - uSx[i]) * (uSy[i + 1] - uSy[i]) / (uSx[i + 1] - uSx[i]);
  return uSy[5];
}
float h21(vec2 p) { p = fract(p * vec2(443.897, 441.423)); p += dot(p, p.yx + 19.19); return fract((p.x + p.y) * p.x); }
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  float hold = uAttOn == 1 ? 1.0 - 0.92 * texelFetch(uAtt, p, 0).r : 1.0;     // the pond: the bloom held back on the bird (final30_pond.ref)
  vec3 hdr = (texelFetch(uHdr, p, 0).rgb + uStrength * texelFetch(uAcc, p, 0).rgb * hold) * uExpo;
  vec3 disp = pow(aces(hdr), vec3(1.0 / 2.2));
  float row = uH - gl_FragCoord.y - 0.5, col = gl_FragCoord.x - 0.5;
  float tt = row / (uH - 1.0);
  vec3 bg = uTop * (1.0 - tt) + uBot * tt;
  disp = 1.0 - (1.0 - disp) * (1.0 - bg);
  float rr = pow((col - uW * 0.5) / (uW * 0.5), 2.0) * 0.6 + pow((row - uH * 0.5) / (uH * 0.5), 2.0) * 0.4;
  disp *= 1.0 - uVig * pow(clamp(rr, 0.0, 1.5), 1.3);
  if (uGrain > 0.0) {
    float u1 = max(h21(gl_FragCoord.xy + uSeed * 17.31), 1e-6), u2 = h21(gl_FragCoord.yx * 1.37 + uSeed * 9.13);
    disp += sqrt(-2.0 * log(u1)) * cos(6.283185307 * u2) * uGrain * (0.6 + 0.4 * disp);
  }
  disp = clamp(disp, 0.0, 1.0);
  if (uSCOn == 1) disp = vec3(scurve(disp.r), scurve(disp.g), scurve(disp.b));
  o = vec4(disp, 1.0);
}`;

export interface FinishOpt {
  strength: number; expo: number; vignette: number; grain: number; seed: number; top: number[]; bot: number[]; att?: WebGLTexture;
  sigmas?: number[]; weights?: number[]; thresh?: number; scurve?: [number[], number[]]; out?: Target;
}

export class Post {
  gl: GL; W: number; H: number;
  pBlur: Prog; pArea: Prog; pAddW: Prog; pFinish: Prog; pThr: Prog; vao: WebGLVertexArrayObject;
  acc: Target; full2: Target; full3: Target; thr: Target | null = null; T: Map<number, [Target, Target, Target]> = new Map();
  constructor(gl: GL, W: number, H: number) {
    this.gl = gl; this.W = W; this.H = H;
    this.pBlur = program(gl, VS_FULL, BLUR_FS, 'post blur'); this.pArea = program(gl, VS_FULL, AREA_FS, 'post area');
    this.pAddW = program(gl, VS_FULL, ADDW_FS, 'post addw'); this.pFinish = program(gl, VS_FULL, FINISH_FS, 'post finish');
    this.pThr = program(gl, VS_FULL, THR_FS, 'post threshold');
    this.vao = gl.createVertexArray()!;
    this.acc = target(gl, W, H); this.full2 = target(gl, W, H); this.full3 = target(gl, W, H);
    for (const [s] of BLOOM) this.levels(s);
  }
  /** the downsampling factor for sigma s (and its targets, made once) */
  private levels(s: number) {
    let d = 1; while (s / d > 4 && d < 64) d *= 2;
    if (d > 1 && !this.T.has(d)) {
      const gl = this.gl, w = Math.max(1, Math.floor(this.W / d)), h = Math.max(1, Math.floor(this.H / d));
      this.T.set(d, [target(gl, w, this.H), target(gl, w, h), target(gl, w, h)]);
    }
    return d;
  }
  private use(p: Prog) { this.gl.useProgram(p.p); this.gl.bindVertexArray(this.vao); return p; }
  private tex(unit: number, t: WebGLTexture, loc: WebGLUniformLocation | null) {
    const gl = this.gl; gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(loc, unit);
  }
  private draw() { this.gl.drawArrays(this.gl.TRIANGLES, 0, 3); }
  /** core.bloom's acc = Σ w · blur(max(src − thresh, 0) at 1/d) */
  bloom(src: WebGLTexture, sigmas?: number[], weights?: number[], thresh = 0) {
    const gl = this.gl, {W, H} = this;
    if (thresh > 0) {
      this.thr ??= target(gl, W, H);
      bindTarget(gl, this.thr); const p = this.use(this.pThr); this.tex(0, src, p.u('uSrc')); gl.uniform1f(p.u('uThr'), thresh); gl.disable(gl.BLEND); this.draw();
      src = this.thr.tex;
    }
    clear(gl, this.acc);
    const lv = sigmas ? sigmas.map((s, i) => [s, weights![i]]) : BLOOM;
    for (const [s, w] of lv) {
      const d = this.levels(s);
      let small: WebGLTexture = src, A: Target, B: Target;
      if (d > 1) {
        const [X, S1, S2] = this.T.get(d)!;
        bindTarget(gl, X); let p = this.use(this.pArea); this.tex(0, src, p.u('uSrc')); gl.uniform1i(p.u('uAxis'), 0); gl.uniform1f(p.u('uScale'), W / X.w); this.draw();
        bindTarget(gl, S1); p = this.use(this.pArea); this.tex(0, X.tex, p.u('uSrc')); gl.uniform1i(p.u('uAxis'), 1); gl.uniform1f(p.u('uScale'), H / S1.h); this.draw();
        small = S1.tex; A = S2; B = S1;
      } else { A = this.full2; B = this.full3; }
      const sg = s / d, R = cvRadius(sg);
      bindTarget(gl, A); let p = this.use(this.pBlur); this.tex(0, small, p.u('uSrc'));
      gl.uniform2i(p.u('uDir'), 1, 0); gl.uniform1i(p.u('uR'), R); gl.uniform1f(p.u('uSig'), sg); this.draw();
      bindTarget(gl, B); p = this.use(this.pBlur); this.tex(0, A.tex, p.u('uSrc'));
      gl.uniform2i(p.u('uDir'), 0, 1); gl.uniform1i(p.u('uR'), R); gl.uniform1f(p.u('uSig'), sg); this.draw();
      bindTarget(gl, this.acc); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
      p = this.use(this.pAddW); this.tex(0, B.tex, p.u('uSrc')); gl.uniform1f(p.u('uW'), w); gl.uniform2f(p.u('uSize'), W, H); this.draw();
      gl.disable(gl.BLEND);
    }
  }
  /** finish(bloom(hdr, strength) * expo, ...) into the canvas (or o.out) */
  finish(hdr: WebGLTexture, o: FinishOpt) {
    const gl = this.gl, {W, H} = this;
    this.bloom(hdr, o.sigmas, o.weights, o.thresh ?? 0);
    bindTarget(gl, o.out ?? null, W, H);
    const p = this.use(this.pFinish);
    this.tex(0, hdr, p.u('uHdr')); this.tex(1, this.acc.tex, p.u('uAcc'));
    gl.uniform3fv(p.u('uTop'), o.top); gl.uniform3fv(p.u('uBot'), o.bot);
    gl.uniform1f(p.u('uH'), H); gl.uniform1f(p.u('uW'), W); gl.uniform1f(p.u('uGrain'), o.grain); gl.uniform1f(p.u('uSeed'), o.seed % 997);
    gl.uniform1f(p.u('uStrength'), o.strength); gl.uniform1f(p.u('uExpo'), o.expo); gl.uniform1f(p.u('uVig'), o.vignette);
    gl.uniform1i(p.u('uAttOn'), o.att ? 1 : 0); this.tex(2, o.att ?? this.acc.tex, p.u('uAtt'));
    gl.uniform1i(p.u('uSCOn'), o.scurve ? 1 : 0);
    if (o.scurve) { gl.uniform1fv(p.u('uSx'), o.scurve[0]); gl.uniform1fv(p.u('uSy'), o.scurve[1]); }
    this.draw();
    gl.finish();
  }
}
