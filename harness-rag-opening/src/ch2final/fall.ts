/**
 * 第 30 轮（续 27）· 星云 ③ 24.4–26.0 s 的云海和天（final30_fall 的 GPU 版，逐像素照它）：
 *  - CLOUD_FS：clouds.render_clouds（高度场上的光线步进 170 步、PCG 抖动、月光的软阴影 14 步、天光、银边、流星的点光、雾），
 *    高度场是 public/ch2final/fall/hf.bin.gz 的半浮点（h、gx、gz），双线性照 cv2.remap 的约定（像素中心在整数）自己插、环绕
 *  - FALLC_FS：3D 的星系 ×(1 − wb) + （F5 的天：地平线上下的渐变、月晕、星河 × 地平线以上的遮罩）× wb，盖上云海（α · wb，云 ×0.5 × 增益），
 *    再加薄雾（mist.png，跟着地平线走）、地平线的雾带、月牙（× wb）
 * 流星的尾巴、头、字、撞进云顶的光在 nebula.ts（用那边的撒点、模糊、星、遮罩）。
 */
import {GL, Prog, Target, VS_FULL, bindTarget, hexlin, imageTexture, program, target} from './glu';

export interface FallData {
  hf: {N: number; L: number; sc: number; x0: number; y0: number; z0: number; hmin: number; hmax: number};
  moon: number[];
  hy25: number;
  band_expo: number;
  band_look: {kappa: number; soft: number; znear: number; gas_near: number[]; star_near: number[]; star_thin: number[]; gas_gain: number};
  y_cloud: number;
  p02: number[];
  v_fall: number;
  t_jolt: number;
  trail_t: number;
  gly: {kf: number; ox: number; oy: number; size: number; te: number; drift: number[]; row0: number; w: number; h: number}[];
  gly_life: number;
  white: string;
  cloud_gain: number;
  keys: Record<string, number>;
}

const v3s = (h: string) => hexlin(h).join(', ');
const CLOUD_FS = `#version 300 es
precision highp float;
precision highp int;
uniform highp sampler2D uHF;
uniform vec3 uC, uR, uU, uF, uLm, uPl;
uniform float uFoc, uW, uH, uL, uHmin, uHmax, uIl, uSub;
uniform int uN;
uniform float uSd[14];
out vec4 o;
uint pcg(uint v) { uint st = v * 747796405u + 2891336453u; uint wd = ((st >> ((st >> 28u) + 4u)) ^ st) * 277803737u; return (wd >> 22u) ^ wd; }
vec3 tx(int i, int j) { return texelFetch(uHF, ivec2(i, j), 0).rgb; }
vec3 samp(float x, float z) {             // clouds.sample: cv2.remap (pixel centres at integers), wrap; exact float bilinear
  float N = float(uN), mx = fract(x / uL) * N, mz = fract(z / uL) * N;
  float fi = floor(mx), fj = floor(mz), fu = mx - fi, fv = mz - fj;
  int i0 = int(fi) % uN, j0 = int(fj) % uN, i1 = (i0 + 1) % uN, j1 = (j0 + 1) % uN;
  return (1.0 - fu) * (1.0 - fv) * tx(i0, j0) + fu * (1.0 - fv) * tx(i1, j0) + (1.0 - fu) * fv * tx(i0, j1) + fu * fv * tx(i1, j1);
}
float hh(float x, float z) { return samp(x, z).r; }
const vec3 C_SH = vec3(${v3s('#262257')}), C_MID = vec3(${v3s('#5A55A8')}), C_LIT = vec3(${v3s('#C9C3F2')}), C_FOG = vec3(${v3s('#4B4590')});
const vec3 C_PL = vec3(${v3s('#FFB45C')});
void main() {
  float px = floor(gl_FragCoord.x), py = uH - 1.0 - floor(gl_FragCoord.y);     // column, row
  vec3 d = normalize(uF + ((px + 0.5) - uW * 0.5) / uFoc * uR - ((py + 0.5) - uH * 0.5) / uFoc * uU);
  if (!(d.y < -1e-4)) { o = vec4(0.0); return; }
  float ndy = -min(d.y, -1e-4);
  float t0 = max((uC.y - uHmax) / ndy, 0.0), t1 = min((uC.y - uHmin) / ndy, 420.0);
  float jit = float(pcg(uint(px) + pcg(uint(py))) >> 8u) / 16777216.0;
  float tp = t0, dp = (uC.y + d.y * tp) - hh(uC.x + d.x * tp, uC.z + d.z * tp);
  bool hit = false;
  float th = 0.0;
  for (int k = 1; k <= 170; k++) {
    float kk = float(k) - jit * (k < 170 ? 1.0 : 0.0);
    float f = pow(clamp(kk, 0.0, 170.0) / 170.0, 1.6);
    float t = t0 + (t1 - t0) * f;
    float df = (uC.y + d.y * t) - hh(uC.x + d.x * t, uC.z + d.z * t);
    if (df < 0.0) { th = tp + (t - tp) * dp / max(dp - df, 1e-6); hit = true; break; }
    tp = t;
    dp = df;
  }
  float tq = hit ? th : 0.0;
  float X = uC.x + d.x * tq, Z = uC.z + d.z * tq;
  vec3 s = samp(X, Z);
  float Y = s.r;
  vec3 Nn = normalize(vec3(-s.g, 1.0, -s.b));
  float ndl = dot(Nn, uLm);
  float shad = 1.0;
  vec2 lxz = uLm.xz / length(uLm.xz);
  float tanel = uLm.y / length(uLm.xz);
  for (int j = 0; j < 14; j++) {
    float sd = uSd[j];
    float occ = (hh(X + lxz.x * sd, Z + lxz.y * sd) - (Y + 0.05 + sd * tanel)) / (0.3 * sd + 0.12);
    shad = min(shad, clamp(1.0 - occ, 0.0, 1.0));
  }
  shad = pow(shad, 1.5);
  float ndv = clamp(-dot(Nn, d), 0.0, 1.0);
  float hn = clamp((Y - uHmin) / (uHmax - uHmin), 0.0, 1.0);
  float ao = 0.25 + 0.75 * pow(hn, 0.8);
  float skyw = clamp(0.5 + 0.5 * Nn.y, 0.0, 1.0) * ao;
  float dif = pow(clamp((ndl + 0.15) / 1.15, 0.0, 1.0), 1.3) * (0.25 + 0.75 * shad);
  float wrp = clamp((ndl + 0.6) / 1.6, 0.0, 1.0) * (0.5 + 0.5 * shad);
  vec3 c = C_SH * (1.0 - skyw) * 0.22 + C_MID * skyw * 0.17 + C_LIT * (dif * 0.95 + wrp * 0.06);
  float fwd = clamp(dot(d, uLm), 0.0, 1.0);
  float rim = pow(1.0 - ndv, 3.0) * pow(fwd, 6.0) * (0.3 + 0.7 * shad);
  c += C_LIT * rim * 0.9;
  vec3 Lv = uPl - vec3(X, Y, Z);
  float dist = length(Lv);
  float nd = max(clamp(dot(Nn, Lv) / dist * 0.7 + 0.3, 0.0, 1.0), uSub);   // in the cloud the light glows through
  c += C_PL * (uIl * nd / (dist * dist + 0.36));
  float f6 = pow(fwd, 6.0);
  vec3 fogc = C_FOG * 0.42 * (1.0 - f6) + (0.5 * C_LIT + 0.5 * C_FOG) * 0.8 * f6;
  float fg = 1.0 - exp(-tq / 110.0);
  c = c * (1.0 - fg) + fogc * fg;
  o = vec4(hit ? c : fogc, 1.0);
}`;

const FALLC_FS = `#version 300 es
precision highp float;
uniform sampler2D uG3, uBand, uCloud, uMist;
uniform float uWb, uHy, uHy25, uMx, uMy, uGain, uH, uW;
uniform int uHasG3, uHasBand;
out vec4 o;
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
const vec3 C3A = vec3(${v3s('#3A3478')}), C120 = vec3(${v3s('#120F33')}), CC9 = vec3(${v3s('#C9C3F2')}), C5A = vec3(${v3s('#5A55A8')});
const vec3 C4B = vec3(${v3s('#4B4590')}), CF4 = vec3(${v3s('#F4F0FF')});
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  float yy = uH - gl_FragCoord.y - 0.5, xx = gl_FragCoord.x - 0.5;       // numpy's row / column indices
  float tsky = clamp((uHy - yy) / max(uHy, 1.0), 0.0, 1.0), q = 1.0 - tsky;
  vec3 sky = C3A * 0.55 * q * q * q + C120 * 0.25;
  float dm = length(vec2(xx - uMx, yy - uMy));
  sky += CC9 * (0.20 * exp(-dm / 160.0) + 0.05 * exp(-dm / 520.0));
  if (uHasBand == 1) sky += texelFetch(uBand, p, 0).rgb * ss(uHy + 2.0, uHy - 46.0, yy);
  vec3 g3 = uHasG3 == 1 ? texelFetch(uG3, p, 0).rgb * (1.0 - uWb) : vec3(0.0);
  vec4 cl = texelFetch(uCloud, p, 0);
  vec3 hdr = (g3 + sky * uWb) * (1.0 - cl.a * uWb) + cl.rgb * (cl.a * 0.5 * uWb * uGain);
  // the mist (tied to the horizon), the haze, the crescent
  float ry = yy - (uHy - uHy25), r0 = floor(ry), fr = ry - r0;
  int H1 = int(uH) - 1, a0 = clamp(int(r0), 0, H1), a1 = clamp(int(r0) + 1, 0, H1);
  float mist = texelFetch(uMist, ivec2(p.x, a0), 0).r * (1.0 - fr) + texelFetch(uMist, ivec2(p.x, a1), 0).r * fr;
  float env = ss(uHy - 4.0, uHy + 60.0, yy) * exp(-max(yy - uHy, 0.0) / 420.0);
  vec3 add = mist * env * (C5A * 0.10 + CC9 * 0.03);
  float haze = exp(-abs(yy - uHy) / 24.0) * 0.5 + exp(-max(yy - uHy, 0.0) / 110.0) * (yy > uHy ? 0.18 : 0.0);
  add += haze * (C4B * 0.35 + CC9 * 0.12 * exp(-abs(xx - uMx) / 500.0));
  float R = 30.0, d1 = length(vec2(xx - uMx, yy - uMy)), d2 = length(vec2(xx - (uMx + 0.42 * R), yy - (uMy - 0.18 * R)));
  float disk = clamp(R - d1 + 0.5, 0.0, 1.0), cut = clamp(d2 - R * 0.96 + 0.5, 0.0, 1.0);
  add += disk * cut * CF4 * 2.2 + disk * (1.0 - cut) * C5A * 0.06;
  o = vec4(hdr + add * uWb, 1.0);
}`;

export class Fall {
  gl: GL;
  D: FallData;
  W: number;
  H: number;
  hfT: WebGLTexture;
  mistT: WebGLTexture;
  glyT: WebGLTexture;
  pCloud: Prog;
  pComp: Prog;
  cloudT: Target;
  bandT: Target;
  outT: Target;
  tmpT: Target;
  vao: WebGLVertexArrayObject;
  sd: Float32Array;

  constructor(gl: GL, D: FallData, hf: ArrayBuffer, mist: TexImageSource, glyphs: TexImageSource, W: number, H: number) {
    this.gl = gl;
    this.D = D;
    this.W = W;
    this.H = H;
    const N = D.hf.N;
    this.hfT = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, this.hfT);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 2);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB16F, N, N, 0, gl.RGB, gl.HALF_FLOAT, new Uint16Array(hf));
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    this.mistT = imageTexture(gl, mist);
    this.glyT = imageTexture(gl, glyphs);
    this.pCloud = program(gl, VS_FULL, CLOUD_FS, 'fall clouds');
    this.pComp = program(gl, VS_FULL, FALLC_FS, 'fall composite');
    this.cloudT = target(gl, W, H);
    this.bandT = target(gl, W, H);
    this.outT = target(gl, W, H);
    this.tmpT = target(gl, W, H);
    this.vao = gl.createVertexArray()!;
    this.sd = new Float32Array(Array.from({length: 14}, (_, j) => 0.25 * Math.pow(1.45, j + 1)));
  }

  /** m15.meteor: #02 straight down from 24.4 s (the jolt over T_JOLT, then V_FALL) */
  meteor(t: number): number[] {
    const D = this.D, x = Math.max(t - D.keys.T_DROP, 0), J = D.t_jolt;
    const ramp = x < J ? x ** 3 / (J * J) - x ** 4 / (2 * J ** 3) : J / 2 + (x - J);
    return [D.p02[0], D.p02[1] - D.v_fall * ramp, D.p02[2]];
  }

  toHf(P: number[]) {
    const h = this.D.hf;
    return [(P[0] - h.x0) / h.sc, (P[1] - h.y0) / h.sc, (P[2] - h.z0) / h.sc];
  }

  /** final30_fall.light_at: on the meteor; in the cloud just under the top, brighter as the cloud lights up */
  light(t: number, crash: number): [number[], number] {
    const P = this.meteor(t);
    P[1] = Math.max(P[1], this.D.y_cloud - 0.8);
    return [this.toHf(P), 2.2 * (1 + 8 * crash)];
  }

  /** the cloud sea from the camera (world gu) into cloudT */
  clouds(cam: {C: number[]; r: number[]; u: number[]; f: number[]; F: number}, t: number, crash: number) {
    const gl = this.gl, h = this.D.hf, [Pl, Il] = this.light(t, crash), Ch = this.toHf(cam.C);
    bindTarget(gl, this.cloudT);
    gl.useProgram(this.pCloud.p);
    gl.bindVertexArray(this.vao);
    const u = (n: string) => this.pCloud.u(n);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, this.hfT);
    gl.uniform1i(u('uHF'), 0);
    gl.uniform3f(u('uC'), Ch[0], Ch[1], Ch[2]);
    gl.uniform3f(u('uR'), cam.r[0], cam.r[1], cam.r[2]);
    gl.uniform3f(u('uU'), cam.u[0], cam.u[1], cam.u[2]);
    gl.uniform3f(u('uF'), cam.f[0], cam.f[1], cam.f[2]);
    gl.uniform3f(u('uLm'), this.D.moon[0], this.D.moon[1], this.D.moon[2]);
    gl.uniform3f(u('uPl'), Pl[0], Pl[1], Pl[2]);
    gl.uniform1f(u('uFoc'), cam.F);
    gl.uniform1f(u('uW'), this.W);
    gl.uniform1f(u('uH'), this.H);
    gl.uniform1f(u('uL'), h.L);
    gl.uniform1f(u('uHmin'), h.hmin);
    gl.uniform1f(u('uHmax'), h.hmax);
    gl.uniform1f(u('uIl'), Il);
    const ks = this.D.keys, x = Math.min(1, Math.max(0, (t - (ks.T_CRASH - 0.05)) / 0.1));
    gl.uniform1f(u('uSub'), x * x * (3 - 2 * x));
    gl.uniform1i(u('uN'), h.N);
    gl.uniform1fv(u('uSd'), this.sd);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  /** 3D galaxy × (1 − wb) + F5's sky × wb under the cloud sea, + mist / haze / moon; into outT */
  composite(g3: Target | null, band: boolean, wb: number, hy: number, mx: number, my: number, gain: number) {
    const gl = this.gl;
    bindTarget(gl, this.outT);
    gl.useProgram(this.pComp.p);
    gl.bindVertexArray(this.vao);
    const u = (n: string) => this.pComp.u(n);
    const bind = (unit: number, tex: WebGLTexture, name: string) => {
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.uniform1i(u(name), unit);
    };
    bind(0, (g3 ?? this.tmpT).tex, 'uG3');
    bind(1, this.bandT.tex, 'uBand');
    bind(2, this.cloudT.tex, 'uCloud');
    bind(3, this.mistT, 'uMist');
    gl.uniform1i(u('uHasG3'), g3 ? 1 : 0);
    gl.uniform1i(u('uHasBand'), band ? 1 : 0);
    gl.uniform1f(u('uWb'), wb);
    gl.uniform1f(u('uHy'), hy);
    gl.uniform1f(u('uHy25'), this.D.hy25);
    gl.uniform1f(u('uMx'), mx);
    gl.uniform1f(u('uMy'), my);
    gl.uniform1f(u('uGain'), gain);
    gl.uniform1f(u('uH'), this.H);
    gl.uniform1f(u('uW'), this.W);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
}
