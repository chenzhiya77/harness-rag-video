/**
 * 第 30 轮（续 22）· 回程 B ① 59.2–59.33 s（GPU）：照 ch2_concept/final30_breach.py 逐像素搬。
 *  - burst：破水（水下那套里，围着珠）：撕开的泡壳、壳的膜、被拉起来的水面、水冠的扇边、26 根水柱和水珠（先画成一张遮罩、0.6 px 模糊）、
 *    珠外的金环、一团软的闪光。一遍遮罩 → 模糊 → 一遍合成（dst · (1 − 0.18 膜) + 加上去的光）
 *  - wet：穿过水面的湿镜头（显示空间，收尾之后）：一遍水（从四周往中间盖、再从中间往外退；深青、几道旋和细亮的纹，中间透着珠的金光），一遍镜头上的水珠
 *    （每颗是一个倒过来的小像）。水下那套和回程那套都用它，换镜头那两帧一样
 * 数据 public/ch2final/breach.json（final30_breach.py export）。
 */
import {GL, Prog, Target, VS_FULL, bindTarget, clear, cvRadius, program, sstep, target} from './glu';

export interface BreachData {
  TBR: number; TEAR: number[][]; SCAL: number[][]; JETS: number[][]; XDROPS: number[][]; CROWN: number[]; WASH_N: number[][]; WASH_N2: number[][]; DROPS: number[][];
}
const HEAD = `#version 300 es
precision highp float;
precision highp int;
uniform vec2 uRes;
out vec4 o;
const float PI = 3.141592653589793;
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 L_(float r, float g, float b) { return pow(vec3(r, g, b) / 255.0, vec3(2.2)); }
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
`;
// the crown's mask: the scalloped sheet, the jets, the droplets (max), in the burst's box
const LAY_FS = HEAD + `
uniform vec2 uC; uniform float uK, uKGJ, uRBmK, uK3, uRBp, uK4, uRBpK, uJA, uDA;
uniform vec3 uScal[17];
uniform vec4 uJ[26]; uniform vec4 uJ2[26]; uniform vec4 uX[60]; uniform int uNX;
void main() {
  float X = gl_FragCoord.x, Y = uRes.y - gl_FragCoord.y, ox = X - uC.x, oy = uC.y - Y;
  float d = sqrt(ox * ox + oy * oy), a = atan2p(oy, ox);
  float sn = 0.0; for (int i = 0; i < 17; i++) sn = sn + uScal[i].y * sin(uScal[i].x * a + uScal[i].z);
  float scal = (7.0 + 5.0 * sn) * uKGJ;
  float sheet = ss(0.0, 1.0, (d - uRBmK) / uK3) * (1.0 - ss(0.0, 1.0, (d - (uRBp + scal - uK3)) / uK4));
  sheet = sheet * (0.24 + 0.26 * ss(0.0, 1.0, (d - uRBpK) / max(scal - uK, 1e-3))) * uJA;
  float lay = sheet;
  for (int j = 0; j < 26; j++) {
    vec4 J = uJ[j], J2 = uJ2[j];                                 // (cos, sin, Lj, wb k), (r0, 1.1 k, 0.62 ja, -)
    if (J.z > 0.05) {
      float s_ = (ox * J.x + oy * J.y) - J2.x, e_ = -ox * J.y + oy * J.x;
      float inside = (s_ >= 0.0 && s_ <= J.z) ? 1.0 : 0.0;
      float w_ = J.w * powp(clamp(1.0 - s_ / J.z, 0.0, 1.0), 0.9) + J2.y;
      lay = max(lay, clamp(w_ / 2.0 + 0.5 - abs(e_), 0.0, 1.0) * inside * J2.z);
    }
  }
  for (int j = 0; j < 26; j++) {                                  // the droplet off each tip: (rd cos, rd sin, sz k / 2, da)
    vec4 Dd = uX[j]; if (Dd.w <= 0.0) continue;
    float dx = ox - Dd.x, dy = oy - Dd.y;
    lay = max(lay, clamp(Dd.z + 0.5 - sqrt(dx * dx + dy * dy), 0.0, 1.0) * Dd.w);
  }
  for (int j = 26; j < 60; j++) {                                 // a few more farther out
    if (j >= uNX) break;
    vec4 Dd = uX[j]; float dx = ox - Dd.x, dy = oy - Dd.y;
    lay = max(lay, clamp(Dd.z + 0.5 - sqrt(dx * dx + dy * dy), 0.0, 1.0) * Dd.w);
  }
  o = vec4(lay, 0.0, 0.0, 0.0);
}`;
const BLUR_FS = HEAD + `
uniform sampler2D uSrc; uniform ivec2 uDir; uniform int uR; uniform float uSig;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy), n = textureSize(uSrc, 0); vec4 s = vec4(0.0); float ws = 0.0;
  for (int k = -uR; k <= uR; k++) {
    float w = exp(-float(k * k) / (2.0 * uSig * uSig)); ws += w; ivec2 q = p + uDir * k;
    if (q.x < 0) q.x = -q.x; if (q.y < 0) q.y = -q.y; if (q.x >= n.x) q.x = 2 * n.x - 2 - q.x; if (q.y >= n.y) q.y = 2 * n.y - 2 - q.y;
    s += w * texelFetch(uSrc, clamp(q, ivec2(0), n - 1), 0);
  }
  o = s / ws;
}`;
// the rest of the burst, composited: dst * (1 - 0.18 film) + light (blend ONE, SRC_ALPHA)
const COMP_FS = HEAD + `
uniform sampler2D uLay; uniform vec2 uC; uniform float uB[24];
uniform vec3 uTear[8];
float tear(float a) { float s = 0.0; for (int i = 0; i < 8; i++) s = s + uTear[i].y * sin(uTear[i].x * a + uTear[i].z); return s; }
void main() {
  float X = gl_FragCoord.x, Y = uRes.y - gl_FragCoord.y, ox = X - uC.x, oy = uC.y - Y;
  float d = sqrt(ox * ox + oy * oy), a = atan2p(oy, ox);
  // uB: 0 RB-1.5k, 1 2.4k, 2 RB-10k, 3 8k, 4 1-b, 5 keep a, 6 keep b, 7 RB-6k, 8 10k, 9 2k, 10 4k, 11 RB-k, 12 k, 13 RB+12k, 14 5k,
  //     15 RB+26k, 16 9k, 17 RB+2k, 18 38k, 19 R+9k, 20 3k, 21 14k, 22 fk, 23 0.6 fk2 ... (1.8R in uB2)
  float tr = tear(a);
  float keep = ss(uB[5], uB[6], tr);
  float ragged = uB[7] - uB[8] * clamp(-tear(a + 0.3), 0.0, 1.0);
  float q0 = (d - uB[0]) / uB[1], q1 = (d - uB[2]) / uB[3];
  float shell = (exp(-(q0 * q0)) * 1.3 + 0.35 * exp(-(q1 * q1))) * (0.25 + 0.75 * keep) * uB[4];
  float film = ss(0.0, 1.0, (d - (ragged - uB[9])) / uB[10]) * (1.0 - ss(0.0, 1.0, (d - uB[11]) / uB[9])) * keep * uB[4];
  float irid = 0.5 + 0.5 * sin(3.0 * a + 0.15 * d / uB[12]);
  vec3 colr = L_(200., 235., 255.) * (1.0 - irid) + L_(255., 214., 236.) * irid;
  float m0 = (d - uB[13]) / uB[14], m1 = (d - uB[15]) / uB[16];
  float men = (exp(-(m0 * m0)) * 0.10 + exp(-(m1 * m1)) * 0.04) * uB[4];
  float lay = texelFetch(uLay, ivec2(gl_FragCoord.xy), 0).r;
  float wm = 1.0 - ss(0.0, 1.0, (d - uB[17]) / uB[18]);
  float f0 = (d - uB[19]) / uB[20], f1 = (d - uB[19]) / uB[21];
  float fl = (exp(-(f0 * f0)) * 0.35 + exp(-(f1 * f1)) * 0.08) * uB[22];
  float gq = d / uG.x, gl = exp(-(gq * gq)) * uB[23];
  vec3 add = (shell * 0.30 + film * 0.06) * colr + men * L_(170., 220., 235.) + lay * (L_(220., 242., 252.) * 0.90) + (lay * wm) * (L_(255., 196., 110.) * 0.45)
           + fl * L_(255., 200., 110.) + gl * L_(255., 226., 180.);
  o = vec4(add, 1.0 - 0.18 * film);
}`.replace('uniform vec3 uTear[8];', 'uniform vec3 uTear[8]; uniform vec2 uG;');
// the wet lens: the water sheet over the display image
const WASH_FS = HEAD + `
uniform sampler2D uSrc; uniform float uRc; uniform vec4 uWN[6]; uniform vec4 uWN2[5]; uniform float uGrain, uSeed;
float h21(vec2 p) { p = fract(p * vec2(443.897, 441.423)); p += dot(p, p.yx + 19.19); return fract((p.x + p.y) * p.x); }   // (post.ts's grain)
void main() {
  vec3 disp = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).rgb;
  float X = gl_FragCoord.x, Y = uRes.y - gl_FragCoord.y;
  float nx = (X - uRes.x * 0.5) / (uRes.x * 0.5), ny = (Y - uRes.y * 0.5) / (uRes.y * 0.5);
  float rho = sqrt(nx * nx + ny * ny) / 1.4142135623730951, a = atan2p(ny, nx);
  float n1 = 0.0; for (int i = 0; i < 6; i++) n1 = n1 + uWN[i].y * sin(uWN[i].x * a + uWN[i].z + uWN[i].w * rho);
  float al = ss(0.0, 1.0, (rho + 0.08 * n1 - (uRc - 0.06)) / 0.16);
  float n2 = 0.0; for (int i = 0; i < 5; i++) n2 = n2 + uWN2[i].y * sin(uWN2[i].x * a + uWN2[i].z + uWN2[i].w * rho);
  float m = clamp(0.5 + 0.45 * n2, 0.0, 1.0);
  vec3 col = vec3(22.0, 52.0, 66.0) / 255.0 * (1.0 - m) + vec3(58.0, 104.0, 122.0) / 255.0 * m;
  float brk = 0.5 + 0.5 * sin(3.0 * a + 2.0 * n1 + 5.0 * rho);
  float rid = sin(7.0 * a + 5.0 * n2 + 11.0 * rho) / (0.06 + 0.08 * brk), ridge = exp(-(rid * rid)) * (0.4 + 0.6 * ss(0.15, 0.6, rho)) * brk * brk;
  col = col + vec3(150.0, 205.0, 225.0) / 255.0 * (0.22 * ridge);
  float rp = sqrt((X - uRes.x * 0.5) * (X - uRes.x * 0.5) + (Y - uRes.y * 0.5) * (Y - uRes.y * 0.5)) / (uRes.y * 0.5);
  float gq = rp / 0.40, g = exp(-(gq * gq)), hq = rp / 0.85, halo = exp(-(hq * hq)) * 0.12 * (1.0 - g);
  col = col * (1.0 - 0.8 * g) + vec3(255.0, 214.0, 150.0) / 255.0 * (0.8 * g) + vec3(255.0, 200.0, 140.0) / 255.0 * halo;
  vec3 outc = disp * (1.0 - al) + col * al;
  if (uGrain > 0.0) {
    float u1 = max(h21(gl_FragCoord.xy + uSeed * 17.31 + 7.0), 1e-6), u2 = h21(gl_FragCoord.yx * 1.37 + uSeed * 9.13 + 3.0);
    outc += sqrt(-2.0 * log(u1)) * cos(6.283185307 * u2) * uGrain * (0.5 + 0.5 * outc) * al;
  }
  o = vec4(outc, 1.0);
}`;
// ... and the drops on the lens, each an upside-down little image of what is behind it (sampled from the washed image)
const DROPS_FS = HEAD + `
uniform sampler2D uSrc; uniform vec4 uD[74]; uniform float uDW, uKs;
vec3 bil(float x, float y) {
  ivec2 n = textureSize(uSrc, 0);
  x = clamp(x, 0.0, float(n.x - 1)); y = clamp(y, 0.0, float(n.y - 1));
  float x0 = floor(x), y0 = floor(y), fx = x - x0, fy = y - y0; int ix = int(x0), iy = int(y0), ix1 = min(ix + 1, n.x - 1), iy1 = min(iy + 1, n.y - 1);
  // (image rows: row 0 at the top; the texture's row 0 at the bottom)
  vec3 a = texelFetch(uSrc, ivec2(ix, n.y - 1 - iy), 0).rgb, b = texelFetch(uSrc, ivec2(ix1, n.y - 1 - iy), 0).rgb;
  vec3 c = texelFetch(uSrc, ivec2(ix, n.y - 1 - iy1), 0).rgb, d = texelFetch(uSrc, ivec2(ix1, n.y - 1 - iy1), 0).rgb;
  return (a * (1.0 - fx) + b * fx) * (1.0 - fy) + (c * (1.0 - fx) + d * fx) * fy;
}
void main() {
  vec3 outc = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).rgb;
  float X = gl_FragCoord.x, Y = uRes.y - gl_FragCoord.y;
  if (uDW > 0.0) for (int k = 0; k < 74; k++) {
    float cx = uD[k].x * uKs, cy = uD[k].y * uKs, r = uD[k].z * uKs;
    float qx = (X - cx) / r, qy = (Y - cy) / r, q = sqrt(qx * qx + qy * qy);
    float aa = clamp((1.0 - q) * r + 0.5, 0.0, 1.0) * (uD[k].w * uDW);
    if (aa <= 0.0) continue;
    vec3 sm = bil(cx - qx * (r * 0.55) - 0.5, cy - qy * (r * 0.55) - 0.5);
    float h0 = qx + 0.35, h1 = qy + 0.35, rq = (q - 0.92) / 0.05;
    vec3 c_ = sm * (0.82 + 0.18 * (1.0 - q * q)) + 0.30 * exp(-(h0 * h0 + h1 * h1) / 0.035) + 0.12 * exp(-(rq * rq));
    outc = outc * (1.0 - aa) + c_ * aa;
  }
  o = vec4(clamp(outc, 0.0, 1.0), 1.0);
}`;

const sst = (a: number, b: number, x: number) => sstep(a, b, x);
export class Breach {
  gl: GL; D: BreachData; W: number; H: number; P: Record<string, Prog> = {}; vao: WebGLVertexArrayObject;
  layT: Target; tmpT: Target; blT: Target; washT: Target; dispT: Target;
  constructor(gl: GL, W: number, H: number, D: BreachData) {
    this.gl = gl; this.W = W; this.H = H; this.D = D;
    this.P.lay = program(gl, VS_FULL, LAY_FS, 'breach lay'); this.P.blur = program(gl, VS_FULL, BLUR_FS, 'breach blur');
    this.P.comp = program(gl, VS_FULL, COMP_FS, 'breach comp'); this.P.wash = program(gl, VS_FULL, WASH_FS, 'breach wash'); this.P.drops = program(gl, VS_FULL, DROPS_FS, 'breach drops');
    this.vao = gl.createVertexArray()!;
    this.layT = target(gl, W, H); this.tmpT = target(gl, W, H); this.blT = target(gl, W, H); this.washT = target(gl, W, H); this.dispT = target(gl, W, H);
  }
  static async load(gl: GL, W: number, H: number, file: (p: string) => string): Promise<Breach | null> {
    const r = await fetch(file('ch2final/breach.json'));
    return r.ok ? new Breach(gl, W, H, (await r.json()) as BreachData) : null;
  }
  private full() { const gl = this.gl; gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3); }
  private use(name: string, t: Target | null) {
    const gl = this.gl, p = this.P[name]; bindTarget(gl, t, this.W, this.H); gl.useProgram(p.p); gl.uniform2f(p.u('uRes'), this.W, this.H); return p;
  }
  /** final30_breach.burst_t */
  burstT(t: number) {
    const tau = t - this.D.TBR;
    return {b: sst(this.D.TBR, this.D.TBR + 0.08, t), gj: sst(0.0, 0.03, tau), ja: 1 - sst(0.035, 0.07, tau), da: sst(0.004, 0.02, tau) * (1 - sst(0.06, 0.09, tau)),
      fk: sst(0.0, 0.012, tau) * (1 - sst(0.02, 0.06, tau)), fk2: sst(0.005, 0.02, tau) * (1 - sst(0.03, 0.065, tau))};
  }
  /** final30_breach.burst_draw into out (hdr), round (cx, cy), bead radius R px */
  burst(out: Target, cx: number, cy: number, R: number, t: number) {
    const gl = this.gl, D = this.D, tau = t - D.TBR, {W, H} = this;
    if (tau <= 0 || tau > 0.1) return;
    const k = R / 88.0, ks = W / 1920.0, {b, gj, ja, da, fk, fk2} = this.burstT(t), RB = R * (1.35 + 0.9 * b), ext = RB + 260 * k;
    const x0 = Math.max(0, Math.floor(cx - ext)), x1 = Math.min(W, Math.ceil(cx + ext)), y0 = Math.max(0, Math.floor(cy - ext)), y1 = Math.min(H, Math.ceil(cy + ext));
    if (x0 >= x1 || y0 >= y1) return;
    // 1. the mask (zero outside the box), 2. its blur over the whole frame (final30_breach: cv2.GaussianBlur of the full array)
    clear(gl, this.layT);
    let p = this.use('lay', this.layT);
    gl.uniform2f(p.u('uC'), cx, cy); gl.uniform1f(p.u('uK'), k); gl.uniform1f(p.u('uKGJ'), k * gj); gl.uniform1f(p.u('uRBmK'), RB - k); gl.uniform1f(p.u('uK3'), 3 * k);
    gl.uniform1f(p.u('uRBp'), RB); gl.uniform1f(p.u('uK4'), 4 * k); gl.uniform1f(p.u('uRBpK'), RB + k); gl.uniform1f(p.u('uJA'), ja); gl.uniform1f(p.u('uDA'), da);
    gl.uniform3fv(p.u('uScal'), D.SCAL.flat());
    const fL = gj * (1 + 2 * sst(0.03, 0.08, tau)), J = new Float32Array(26 * 4), J2 = new Float32Array(26 * 4), X = new Float32Array(60 * 4);
    D.JETS.forEach(([a0, l0, wb, sz], j) => {
      const ca = Math.cos(a0), sa = Math.sin(a0), Lj = l0 * k * fL, r0 = RB + 3 * k;
      J.set([ca, sa, Lj, wb * k], j * 4); J2.set([r0, 1.1 * k, 0.62 * ja, 0], j * 4);
      const rd = r0 + Lj + sz * k * 0.9 + 1.5 * k + 260 * k * Math.max(tau - 0.03, 0);
      X.set([rd * ca, rd * sa, (sz * k) / 2, Lj > 0.05 ? da : 0], j * 4);
    });
    D.XDROPS.forEach(([j, rr, dda, sz2], i) => {
      const a0 = D.JETS[j][0] + dda, ca = Math.cos(a0), sa = Math.sin(a0), Lj = D.JETS[j][1] * k * fL;
      const rd = RB + 3 * k + Lj + rr * k * (0.3 + 0.7 * gj) + 320 * k * Math.max(tau - 0.02, 0);
      X.set([rd * ca, rd * sa, (sz2 * k) / 2, 0.85 * da], (26 + i) * 4);
    });
    gl.uniform4fv(p.u('uJ'), J); gl.uniform4fv(p.u('uJ2'), J2); gl.uniform4fv(p.u('uX'), X); gl.uniform1i(p.u('uNX'), 26 + D.XDROPS.length);
    gl.enable(gl.SCISSOR_TEST); gl.scissor(x0, H - y1, x1 - x0, y1 - y0); this.full(); gl.disable(gl.SCISSOR_TEST);
    const sg = 0.6 * ks, Rr = cvRadius(sg);
    p = this.use('blur', this.tmpT); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.layT.tex); gl.uniform1i(p.u('uSrc'), 0);
    gl.uniform2i(p.u('uDir'), 1, 0); gl.uniform1i(p.u('uR'), Rr); gl.uniform1f(p.u('uSig'), sg); this.full();
    p = this.use('blur', this.blT); gl.bindTexture(gl.TEXTURE_2D, this.tmpT.tex); gl.uniform2i(p.u('uDir'), 0, 1); this.full();
    // 3. the composite into out (in the box)
    p = this.use('comp', out); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.blT.tex); gl.uniform1i(p.u('uLay'), 0);
    gl.uniform2f(p.u('uC'), cx, cy); gl.uniform3fv(p.u('uTear'), D.TEAR.flat()); gl.uniform2f(p.u('uG'), 1.8 * R, 0);
    gl.uniform1fv(p.u('uB'), new Float32Array([RB - 1.5 * k, 2.4 * k, RB - 10 * k, 8 * k, 1 - b, -0.35 + 0.9 * b, 0.05 + 0.9 * b, RB - 6 * k, 10 * k, 2 * k, 4 * k, RB - k, k,
      RB + 12 * k, 5 * k, RB + 26 * k, 9 * k, RB + 2 * k, 38 * k, R + 9 * k, 3 * k, 14 * k, fk, 0.6 * fk2]));
    gl.enable(gl.BLEND); gl.blendEquation(gl.FUNC_ADD); gl.blendFuncSeparate(gl.ONE, gl.SRC_ALPHA, gl.ZERO, gl.ONE);
    gl.enable(gl.SCISSOR_TEST); gl.scissor(x0, H - y1, x1 - x0, y1 - y0); this.full(); gl.disable(gl.SCISSOR_TEST); gl.disable(gl.BLEND);
  }
  /** final30_breach.crown / drops_w / wet_on */
  crown(t: number) { const C = this.D.CROWN; return sst(C[0], C[1], t) * (1 - sst(C[2], C[3], t)); }
  dropsW(t: number) { return sst(59.25, 59.27, t) * (1 - sst(59.31, 59.40, t)); }
  wetOn(t: number) { return this.crown(t) > 0 || this.dropsW(t) > 0; }
  /** final30_breach.wet_lens: src (the frame's display image, float) -> dst (null: the canvas) */
  wet(src: Target, t: number, dst: Target | null, grain = 0, seed = 0) {
    const gl = this.gl, cr = this.crown(t);
    let p = this.use('wash', this.washT); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, src.tex); gl.uniform1i(p.u('uSrc'), 0);
    gl.uniform1f(p.u('uRc'), 1.15 * (1 - cr) - 0.12); gl.uniform4fv(p.u('uWN'), this.D.WASH_N.flat()); gl.uniform4fv(p.u('uWN2'), this.D.WASH_N2.flat()); gl.uniform1f(p.u('uGrain'), grain); gl.uniform1f(p.u('uSeed'), seed % 997); this.full();
    p = this.use('drops', dst); gl.bindTexture(gl.TEXTURE_2D, this.washT.tex); gl.uniform1i(p.u('uSrc'), 0);
    gl.uniform4fv(p.u('uD'), this.D.DROPS.flat()); gl.uniform1f(p.u('uDW'), this.dropsW(t)); gl.uniform1f(p.u('uKs'), this.W / 1920); this.full();
  }
}
