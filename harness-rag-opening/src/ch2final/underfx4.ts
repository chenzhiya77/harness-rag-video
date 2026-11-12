/**
 * 第 30 轮（续 4）第四步 · F8a 的小东西（GPU）：照 ch2_concept/final30_under.py 的 hairs_draw（藕节上的须根：细线、节处测深、覆盖取最大、
 * 每个像素取最近一节的距离算水和雾）、eel_draw（苦草：每片 4 × 4 超采样的带子，从下往上暗 → 透光，由远到近）、snails_draw（田螺：128 px 的画
 * 按面积缩到 0.06 F / d）、bubbles2_draw（泥里冒的气泡串、入水的气泡，hero8.bubble）。雾都是那个距离上的 fog_at（froxel 切片）。
 */
import {GL, Prog, Target, VS_FULL, bindTarget, program, sstep} from './glu';
import {CamU} from './under';
import {HallFull} from './undershade_drv';

type V = number[];
interface Eel {b: V; h: number; w: number; lean: V; ph: number; L: V}
export type HallSmall = HallFull & {
  small: {hair_n: number; hair_dmax: number; hair_col: V; eel: Eel[]; eel_dark: V; eel_green: V; snails: {p: V; L: V}[]; snail_px: number;
    vents: V[]; mudb: number[][]; entry: number[][]; u2uw: {A: number[][]; b: V}; U: number; nmotes: number};
};

const HEAD = `#version 300 es
precision highp float;
precision highp int;
`;
const FOG_GLSL = `
uniform sampler2D uFrox; uniform ivec2 uG2; uniform int uNk; uniform float uTmax;
float edge(int k) { return uTmax * pow(float(k) / float(uNk), 1.7); }
vec3 slice(int k, vec2 s) {
  vec2 a = floor(s); vec2 f = s - a;
  ivec2 p0 = clamp(ivec2(a), ivec2(0), uG2 - 1), p1 = clamp(ivec2(a) + 1, ivec2(0), uG2 - 1);
  int b = k * uG2.y;
  vec3 c00 = texelFetch(uFrox, ivec2(p0.x, b + uG2.y - 1 - p0.y), 0).rgb, c10 = texelFetch(uFrox, ivec2(p1.x, b + uG2.y - 1 - p0.y), 0).rgb;
  vec3 c01 = texelFetch(uFrox, ivec2(p0.x, b + uG2.y - 1 - p1.y), 0).rgb, c11 = texelFetch(uFrox, ivec2(p1.x, b + uG2.y - 1 - p1.y), 0).rgb;
  return mix(mix(c00, c10, f.x), mix(c01, c11, f.x), f.y);
}
vec3 fogAt(float D, float xx, float yy, vec2 res) {       // ov9.fog_at(tr, D) at pixel (xx, yy)
  float d = clamp(D, 0.0, edge(uNk)); int i = uNk + 1;
  for (int j = 0; j <= 64; j++) { if (j > uNk) break; if (edge(j) >= d) { i = j; break; } }
  int k = clamp(i - 1, 0, uNk - 1); float w = (d - edge(k)) / max(edge(k + 1) - edge(k), 1e-6);
  vec2 s = vec2((xx + 0.5) * float(uG2.x) / res.x - 0.5, (yy + 0.5) * float(uG2.y) / res.y - 0.5);
  return slice(k, s) * (1.0 - w) + slice(k + 1, s) * w;
}`;
const CAM_GLSL = `
uniform vec3 uCamPos, uCamF, uCamR, uCamU; uniform float uFoc; uniform vec2 uRes;
vec3 proj(vec3 P) {                                         // (sx, sy, z)
  vec3 dv = P - uCamPos; float z = dot(dv, uCamF), zz = abs(z) < 1e-6 ? 1e-6 : z;
  return vec3(uRes.x * 0.5 + uFoc * dot(dv, uCamR) / zz, uRes.y * 0.5 - uFoc * dot(dv, uCamU) / zz, z);
}
vec4 clip(vec2 p) { return vec4(p.x / uRes.x * 2.0 - 1.0, 1.0 - p.y / uRes.y * 2.0, 0.0, 1.0); }
const vec2 Q[6] = vec2[6](vec2(0, 0), vec2(1, 0), vec2(1, 1), vec2(0, 0), vec2(1, 1), vec2(0, 1));`;

/** hairs: one segment per instance (hair = id / 6); (coverage 0.85 fade, -, -, node distance) into a target blended MAX (rgb) / MIN (alpha) */
const HAIR_VS = HEAD + CAM_GLSL + `
uniform sampler2D uHair, uG; uniform float uSc, uDmax;
out vec4 vSeg; out vec3 vK;                               // segment; (cov factor, node distance, depth-test radius)
void main() {
  int h = gl_InstanceID / 6, j = gl_InstanceID - h * 6;
  vec4 node = texelFetch(uHair, ivec2(7, h), 0);
  float d = length(node.xyz - uCamPos);
  vec3 k = proj(node.xyz), a = proj(texelFetch(uHair, ivec2(j, h), 0).xyz), b = proj(texelFetch(uHair, ivec2(j + 1, h), 0).xyz);
  if (d > uDmax || k.z < 0.3 || !(k.x > -200.0 && k.x < uRes.x + 200.0 && k.y > -200.0 && k.y < uRes.y + 200.0) || a.z < 0.05 || b.z < 0.05) {
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0); vSeg = vec4(0.0); vK = vec3(0.0); return;
  }
  float hw = max(1.0, float(int(1.1 * uSc * 6.0 / max(d, 1.0)))) * 0.5;
  float fade = 1.0 - smoothstep(10.0, uDmax, d);
  vSeg = vec4(a.xy, b.xy); vK = vec3(0.85 * fade, d, node.w * 1.5);
  vec2 lo = floor(min(a.xy, b.xy) - hw - 2.0), hi = ceil(max(a.xy, b.xy) + hw + 2.0);
  gl_Position = clip(mix(lo, hi, Q[gl_VertexID]));
}`;
const HAIR_FS = HEAD + `
uniform sampler2D uG; uniform vec2 uRes; uniform float uSc;
in vec4 vSeg; in vec3 vK; out vec4 o;
void main() {
  vec2 c = vec2(gl_FragCoord.x, uRes.y - gl_FragCoord.y);
  float hw = max(1.0, float(int(1.1 * uSc * 6.0 / max(vK.y, 1.0)))) * 0.5;
  vec2 a = vSeg.xy, d = vSeg.zw - vSeg.xy; float t = clamp(dot(c - a, d) / max(dot(d, d), 1e-12), 0.0, 1.0);
  float cov = clamp(hw + 0.5 - length(c - (a + t * d)), 0.0, 1.0) * vK.x;
  float Tc = texelFetch(uG, ivec2(gl_FragCoord.xy), 0).x; Tc = Tc < 1e29 ? Tc : 80.0;
  if (!(cov > 0.0) || !(Tc > vK.y - vK.z)) discard;
  o = vec4(cov, 0.0, 0.0, vK.y);
}`;
const HAIRC_FS = HEAD + FOG_GLSL + `
uniform sampler2D uM; uniform vec3 uCol, uSIGT; uniform vec2 uRes;
out vec4 o;
void main() {
  vec4 m = texelFetch(uM, ivec2(gl_FragCoord.xy), 0);
  if (!(m.r > 0.0)) discard;
  float xx = gl_FragCoord.x - 0.5, yy = uRes.y - gl_FragCoord.y - 0.5;
  o = vec4((uCol * exp(-uSIGT * m.a) + fogAt(m.a, xx, yy, uRes)) * m.r, m.r);
}`;
/** an eelgrass blade: 4 x 4 supersampled ribbon (48-point polygon, even-odd), lit dark -> backlit top down the screen, over */
const EEL_FS = HEAD + FOG_GLSL + `
uniform vec2 uP[48]; uniform int uN; uniform vec2 uRes; uniform float uTopY, uBotY, uDmid; uniform vec3 uDark, uGreen, uTm;
uniform sampler2D uG;
out vec4 o;
void main() {
  vec2 px = vec2(gl_FragCoord.x - 0.5, uRes.y - gl_FragCoord.y - 0.5);
  float cnt = 0.0;
  for (int iy = 0; iy < 4; iy++) for (int ix = 0; ix < 4; ix++) {
    vec2 s = px + vec2((float(ix) + 0.5) / 4.0, (float(iy) + 0.5) / 4.0);
    bool ins = false;
    for (int i = 0; i < 48; i++) {
      if (i >= uN) break;
      vec2 a = uP[i], b = uP[i + 1 < uN ? i + 1 : 0];
      if ((a.y > s.y) != (b.y > s.y) && s.x < (b.x - a.x) * (s.y - a.y) / (b.y - a.y) + a.x) ins = !ins;
    }
    if (ins) cnt += 1.0;
  }
  float Tc = texelFetch(uG, ivec2(gl_FragCoord.xy), 0).x; Tc = Tc < 1e29 ? Tc : 80.0;
  float a = cnt / 16.0 * (Tc > uDmid - 0.3 ? 1.0 : 0.0) * 0.96;
  float tt = clamp((px.y - uBotY) / min(-1.0, uTopY - uBotY), 0.0, 1.0);
  vec3 col = uDark * (0.6 + 0.4 * tt) + uGreen * pow(tt, 1.8);
  o = vec4((col * uTm + fogAt(uDmid, px.x, px.y, uRes)) * a, a);
}`;
/** a snail: the 128 px sprite averaged down to m x m (final30_under.area_resize), depth tested, lit, over */
const SNAIL_FS = HEAD + FOG_GLSL + `
uniform sampler2D uS, uG; uniform int uIdx, uM; uniform vec2 uO, uRes; uniform float uD; uniform vec3 uLitT;
out vec4 o;
float wov(int i, int j, float s) { float a = float(i) * s, b = float(i + 1) * s; return max(0.0, min(b, float(j + 1)) - max(a, float(j))); }
void main() {
  float xx = gl_FragCoord.x - 0.5, yy = uRes.y - gl_FragCoord.y - 0.5;
  int ci = int(xx - uO.x + 0.5), ri = int(yy - uO.y + 0.5);
  int S = textureSize(uS, 0).x; float s = float(S) / float(uM);
  vec4 acc = vec4(0.0); float wr = 0.0, wc = 0.0;
  int r0 = int(floor(float(ri) * s)), r1 = min(S, int(ceil(float(ri + 1) * s))), c0 = int(floor(float(ci) * s)), c1 = min(S, int(ceil(float(ci + 1) * s)));
  for (int r = r0; r < r1; r++) { float w1 = wov(ri, r, s); wr += w1; }
  for (int c = c0; c < c1; c++) { float w2 = wov(ci, c, s); wc += w2; }
  for (int r = r0; r < r1; r++) {
    float w1 = wov(ri, r, s);
    for (int c = c0; c < c1; c++) acc += w1 * wov(ci, c, s) * texelFetch(uS, ivec2(c, uIdx * S + r), 0);
  }
  acc /= wr * wc;
  float Tc = texelFetch(uG, ivec2(gl_FragCoord.xy), 0).x; Tc = Tc < 1e29 ? Tc : 80.0;
  float vis = Tc > uD - 0.1 ? 1.0 : 0.0, a = acc.a * vis;
  o = vec4(acc.rgb * uLitT * vis + fogAt(uD, xx, yy, uRes) * a, a);
}`;
/** hero8.bubble with a fade (bubble2), drawn only where its centre is in front of the scene (ov9.bubble_trail's test) */
const BUB_VS = HEAD + CAM_GLSL + `
uniform vec4 uBox; uniform vec3 uP; uniform sampler2D uG;
void main() {
  vec3 s = proj(uP); float d = length(uP - uCamPos);
  ivec2 pi = ivec2(int(clamp(s.x, 0.0, uRes.x - 1.0)), int(clamp(s.y, 0.0, uRes.y - 1.0)));
  float Tc = texelFetch(uG, ivec2(pi.x, int(uRes.y) - 1 - pi.y), 0).x; Tc = Tc < 1e29 ? Tc : 80.0;
  if (Tc < d) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
  gl_Position = clip(mix(uBox.xy, uBox.zw, Q[gl_VertexID]));
}`;
const BUB_FS = HEAD + `
uniform vec2 uRes, uC; uniform float uRb, uAmp, uFade;
out vec4 o;
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
void main() {
  float xx = gl_FragCoord.x - 0.5, yy = uRes.y - gl_FragCoord.y - 0.5, Rb = uRb;
  float d = length(vec2(xx + 0.5 - uC.x, yy + 0.5 - uC.y)) / Rb;
  float disk = clamp((1.0 - d) * Rb / 1.2 + 0.5, 0.0, 1.0);
  float rim = exp(-pow((d - 0.96) / 0.035, 2.0)) + 0.35 * ss(0.6, 1.0, d) * disk;
  float hx = uC.x - 0.42 * Rb, hy = uC.y - 0.45 * Rb;
  float hg = exp(-(pow((xx - hx) / (0.16 * Rb), 2.0) + pow((yy - hy) / (0.10 * Rb), 2.0)));
  vec3 MC = pow(vec3(207.0, 221.0, 242.0) / 255.0, vec3(2.2));
  o = vec4(MC * ((rim * 0.10 * uAmp + hg * 0.5 * uAmp) * uFade), 0.15 * disk * uFade);
}`;

const prnd = (k: number, s: number) => { const x = Math.sin(k * 127.1 + s * 311.7) * 43758.5453; return x - Math.floor(x); };
const nz = (v: V) => { const l = Math.hypot(v[0], v[1], v[2]); return [v[0] / l, v[1] / l, v[2] / l]; };
const cross = (a: V, b: V) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

export class UnderFx4 {
  gl: GL; D: HallSmall; tex: Record<string, WebGLTexture>;
  pHair: Prog; pHairC: Prog; pEel: Prog; pSnail: Prog; pBub: Prog; vao: WebGLVertexArrayObject; hair: WebGLTexture; nHair: number;
  M: {tex: WebGLTexture; fb: WebGLFramebuffer} | null = null; W = 0; H = 0;
  constructor(gl: GL, D: HallSmall, tex: Record<string, WebGLTexture>) {
    this.gl = gl; this.D = D; this.tex = tex;
    this.pHair = program(gl, HAIR_VS, HAIR_FS, 'under hairs'); this.pHairC = program(gl, VS_FULL, HAIRC_FS, 'under hairs comp');
    this.pEel = program(gl, VS_FULL, EEL_FS, 'under eelgrass'); this.pSnail = program(gl, VS_FULL, SNAIL_FS, 'under snail');
    this.pBub = program(gl, BUB_VS, BUB_FS, 'under bubble2');
    this.vao = gl.createVertexArray()!;
    this.hair = tex.hairs; this.nHair = D.tex.find((h) => h.name === 'hairs')!.h;
  }
  private ensure(W: number, H: number) {
    if (this.M && this.W === W && this.H === H) return;
    const gl = this.gl; this.W = W; this.H = H;
    const tex = gl.createTexture()!; gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, W, H);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    const fb = gl.createFramebuffer()!; gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    this.M = {tex, fb};
  }
  private cam(p: Prog, c: CamU, W: number, H: number) {
    const gl = this.gl;
    gl.uniform3fv(p.u('uCamPos'), c.pos); gl.uniform3fv(p.u('uCamF'), c.f); gl.uniform3fv(p.u('uCamR'), c.r); gl.uniform3fv(p.u('uCamU'), c.u);
    gl.uniform1f(p.u('uFoc'), c.F); gl.uniform2f(p.u('uRes'), W, H);
  }
  private fog(p: Prog, frox: WebGLTexture, unit: number, W2: number, H2: number) {
    const gl = this.gl;
    gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, frox); gl.uniform1i(p.u('uFrox'), unit);
    gl.uniform2i(p.u('uG2'), W2, H2); gl.uniform1i(p.u('uNk'), 24); gl.uniform1f(p.u('uTmax'), 48);
  }
  private P3(c: CamU, P: V, W: number, H: number) {
    const d = [P[0] - c.pos[0], P[1] - c.pos[1], P[2] - c.pos[2]];
    const z0 = d[0] * c.f[0] + d[1] * c.f[1] + d[2] * c.f[2], z = Math.abs(z0) < 1e-6 ? 1e-6 : z0;
    return [W / 2 + (c.F * (d[0] * c.r[0] + d[1] * c.r[1] + d[2] * c.r[2])) / z, H / 2 - (c.F * (d[0] * c.u[0] + d[1] * c.u[1] + d[2] * c.u[2])) / z, z0];
  }
  /** root hairs (final30_under.hairs_draw) */
  hairs(out: Target, c: CamU, g0: WebGLTexture, frox: WebGLTexture, W2: number, H2: number) {
    const gl = this.gl, {w: W, h: H} = out, D = this.D, K = D.consts; this.ensure(W, H);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.M!.fb); gl.viewport(0, 0, W, H); gl.clearColor(0, 0, 0, 1e9); gl.clear(gl.COLOR_BUFFER_BIT); gl.clearColor(0, 0, 0, 0);
    let p = this.pHair; gl.useProgram(p.p); gl.bindVertexArray(this.vao); this.cam(p, c, W, H);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.hair); gl.uniform1i(p.u('uHair'), 0);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, g0); gl.uniform1i(p.u('uG'), 1);
    gl.uniform1f(p.u('uSc'), W / 1920); gl.uniform1f(p.u('uDmax'), D.small.hair_dmax);
    gl.enable(gl.BLEND); gl.blendEquationSeparate(gl.MAX, gl.MIN); gl.blendFunc(gl.ONE, gl.ONE);
    gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, this.nHair * 6);
    gl.blendEquation(gl.FUNC_ADD); gl.disable(gl.BLEND);
    bindTarget(gl, out); p = this.pHairC; gl.useProgram(p.p);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.M!.tex); gl.uniform1i(p.u('uM'), 0);
    this.fog(p, frox, 1, W2, H2);
    gl.uniform3fv(p.u('uCol'), D.small.hair_col.map((v, i) => v * K.AMB_TOP[i] * K.amb * 1.5)); gl.uniform3fv(p.u('uSIGT'), K.SIG_T); gl.uniform2f(p.u('uRes'), W, H);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.disable(gl.BLEND);
  }
  /** final30_under.eel_pts */
  private eelPts(bl: Eel, t: number) {
    const ph = bl.ph + 0.9 * (t - 49.85), out: V[] = [];
    for (let i = 0; i < 24; i++) {
      const s = i === 23 ? 1 : i * (1 / 23), sw = [Math.sin(s * 3 + ph) * 0.12, 0, Math.cos(s * 2.5 + ph) * 0.10];
      out.push([0, 1, 2].map((k) => bl.b[k] + (k === 1 ? s * bl.h : 0) + bl.lean[k] * (s * s) * bl.h * 0.6 + sw[k] * s * bl.h * 0.5));
    }
    return out;
  }
  /** eelgrass (final30_under.eel_draw), back to front */
  eelgrass(out: Target, c: CamU, t: number, moon: number, g0: WebGLTexture, frox: WebGLTexture, W2: number, H2: number) {
    const gl = this.gl, {w: W, h: H} = out, D = this.D, K = D.consts;
    const bls = D.small.eel.map((bl) => { const P = this.eelPts(bl, t); return {bl, P, dmid: Math.hypot(P[12][0] - c.pos[0], P[12][1] - c.pos[1], P[12][2] - c.pos[2])}; });
    bls.sort((a, b) => b.dmid - a.dmid);
    const p = this.pEel; gl.useProgram(p.p); gl.bindVertexArray(this.vao); bindTarget(gl, out);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, g0); gl.uniform1i(p.u('uG'), 0); this.fog(p, frox, 1, W2, H2);
    gl.uniform2f(p.u('uRes'), W, H);
    for (const {bl, P, dmid} of bls) {
      const S = P.map((q) => this.P3(c, q, W, H));
      if (S.some((q) => q[2] < 0.2)) continue;
      const tg = P.map((q, i) => i === 0 ? P[1].map((v, k) => v - P[0][k]) : i === 23 ? P[23].map((v, k) => v - P[22][k]) : P[i + 1].map((v, k) => (v - P[i - 1][k]) / 2));
      const e1: V[] = [], e2: V[] = [];
      P.forEach((q, i) => {
        const side = nz(cross(tg[i], nz([q[0] - c.pos[0], q[1] - c.pos[1], q[2] - c.pos[2]]))), s = i === 23 ? 1 : i * (1 / 23), wv = bl.w * (1 - 0.75 * s * s);
        e1.push(this.P3(c, q.map((v, k) => v + side[k] * wv), W, H)); e2.push(this.P3(c, q.map((v, k) => v - side[k] * wv), W, H));
      });
      const poly = e1.concat(e2.reverse());
      const xs = poly.map((q) => q[0]), ys = poly.map((q) => q[1]);
      const x0 = Math.max(0, Math.floor(Math.min(...xs) - 1)), x1 = Math.min(W, Math.ceil(Math.max(...xs) + 1)), y0 = Math.max(0, Math.floor(Math.min(...ys) - 1)), y1 = Math.min(H, Math.ceil(Math.max(...ys) + 1));
      if (x0 >= x1 || y0 >= y1) continue;
      const sy = S.map((q) => q[1]);
      gl.uniform2fv(p.u('uP'), poly.flatMap((q) => [q[0], q[1]])); gl.uniform1i(p.u('uN'), poly.length);
      gl.uniform1f(p.u('uTopY'), Math.min(...sy)); gl.uniform1f(p.u('uBotY'), Math.max(...sy)); gl.uniform1f(p.u('uDmid'), dmid);
      gl.uniform3fv(p.u('uDark'), D.small.eel_dark.map((v, i) => v * K.AMB_TOP[i] * K.amb * 1.6));
      gl.uniform3fv(p.u('uGreen'), D.small.eel_green.map((v, i) => v * (0.03 + 0.10 * bl.L[i] * moon)));
      gl.uniform3fv(p.u('uTm'), K.SIG_T.map((s) => Math.exp(-s * dmid)));
      gl.enable(gl.SCISSOR_TEST); gl.scissor(x0, H - y1, x1 - x0, y1 - y0);
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.disable(gl.BLEND); gl.disable(gl.SCISSOR_TEST);
    }
  }
  /** snails (final30_under.snails_draw) */
  snails(out: Target, c: CamU, moon: number, g0: WebGLTexture, frox: WebGLTexture, W2: number, H2: number) {
    const gl = this.gl, {w: W, h: H} = out, D = this.D, K = D.consts;
    const p = this.pSnail; gl.useProgram(p.p); gl.bindVertexArray(this.vao); bindTarget(gl, out);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.tex.snails); gl.uniform1i(p.u('uS'), 0);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, g0); gl.uniform1i(p.u('uG'), 1); this.fog(p, frox, 2, W2, H2);
    gl.uniform2f(p.u('uRes'), W, H);
    D.small.snails.forEach((sn, i) => {
      const P = sn.p, d = Math.hypot(P[0] - c.pos[0], P[1] - c.pos[1], P[2] - c.pos[2]), [sx, sy, z] = this.P3(c, P, W, H);
      if (z < 0.3) return;
      const px = Math.max(6, (0.06 * c.F) / d), m = Math.trunc(px), x0 = Math.trunc(sx - px / 2), y0 = Math.trunc(sy - px * 0.8);
      const xa = Math.max(0, x0), ya = Math.max(0, y0), xb = Math.min(W, x0 + m), yb = Math.min(H, y0 + m);
      if (xa >= xb || ya >= yb) return;
      gl.uniform1i(p.u('uIdx'), i); gl.uniform1i(p.u('uM'), m); gl.uniform2f(p.u('uO'), x0, y0); gl.uniform1f(p.u('uD'), d);
      gl.uniform3fv(p.u('uLitT'), [0, 1, 2].map((k) => (sn.L[k] * moon * 0.35 + K.AMB_TOP[k] * K.amb * 1.4) * Math.exp(-K.SIG_T[k] * d)));
      gl.enable(gl.SCISSOR_TEST); gl.scissor(xa, H - yb, xb - xa, yb - ya);
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.disable(gl.BLEND); gl.disable(gl.SCISSOR_TEST);
    });
  }
  /** the mud's bubble streams and the entry bubbles (final30_under.bubbles2_draw) */
  bubbles2(out: Target, c: CamU, t: number, g0: WebGLTexture) {
    const gl = this.gl, {w: W, h: H} = out, D = this.D, S = D.small, K = D.consts, sc = W / 1920;
    const items: [V, number, number, number, number][] = [];
    for (const [v, tb, sx_, ph] of S.mudb) {
      const age = t - tb;
      if (age < 0) continue;
      const hh = 1.3 * Math.pow(age / 2.2, 1.3);
      if (hh > 1.3) continue;
      const base = S.vents[v], k = hh / 1.3;
      items.push([[base[0] + 0.02 * Math.sin(ph + 5 * age) + sx_, base[1] + hh, base[2] + 0.02 * Math.cos(ph + 4 * age)], 0.014 * (0.5 + 0.5 * k), 1.6, 1 - sstep(1.0, 1.3, hh), 0.7]);
    }
    const A = S.u2uw.A, b = S.u2uw.b, u2uw = (q: V) => [0, 1, 2].map((i) => A[i][0] * q[0] + A[i][1] * q[1] + A[i][2] * q[2] + b[i]);
    S.entry.forEach(([ts, life, srcx, srcy, srcz], k) => {
      const age = t - ts;
      if (age < 0 || age > life) return;
      const y = Math.min(srcy - 0.15 + (1.4 + 1.6 * prnd(k, 3)) * age, -0.03);
      if (!(y < -0.04)) return;
      items.push([u2uw([srcx + (prnd(k, 4) - 0.5) * 0.6 + 0.08 * Math.sin(age * 12 + k), y, srcz + (prnd(k, 5) - 0.5) * 0.6]), (0.06 + 0.1 * prnd(k, 6)) * 0.5 * S.U * 0.35, 0.8, 0.75 * (1 - age / life), 0.7]);
    });
    this.drawBubbles(out, c, items, g0);
  }
  /** bubble2 items (centre, radius m, amp, fade, min radius px), depth tested at the centre (r30 续 14: the dive's cavity bubbles too) */
  drawBubbles(out: Target, c: CamU, items: [V, number, number, number, number][], g0: WebGLTexture) {
    const gl = this.gl, {w: W, h: H} = out, K = this.D.consts, sc = W / 1920;
    const p = this.pBub; gl.useProgram(p.p); gl.bindVertexArray(this.vao); bindTarget(gl, out); this.cam(p, c, W, H);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, g0); gl.uniform1i(p.u('uG'), 0);
    for (const [P, r, amp, fade, rmin] of items) {
      const [sx, sy, z] = this.P3(c, P, W, H), d = Math.hypot(P[0] - c.pos[0], P[1] - c.pos[1], P[2] - c.pos[2]);
      if (z < 0.2 || fade <= 0.002) continue;
      const Rb = Math.max(rmin * sc, (r * c.F) / d), tm = (Math.exp(-K.SIG_T[0] * d) + Math.exp(-K.SIG_T[1] * d) + Math.exp(-K.SIG_T[2] * d)) / 3;
      const x0 = Math.max(0, Math.trunc(sx - Rb - 4)), x1 = Math.min(W, Math.trunc(sx + Rb + 5)), y0 = Math.max(0, Math.trunc(sy - Rb - 4)), y1 = Math.min(H, Math.trunc(sy + Rb + 5));
      if (x0 >= x1 || y0 >= y1) continue;
      gl.uniform4f(p.u('uBox'), x0, y0, x1, y1); gl.uniform3fv(p.u('uP'), P); gl.uniform2f(p.u('uC'), sx, sy);
      gl.uniform1f(p.u('uRb'), Rb); gl.uniform1f(p.u('uAmp'), amp * tm); gl.uniform1f(p.u('uFade'), fade);
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.drawArrays(gl.TRIANGLES, 0, 6); gl.disable(gl.BLEND);
    }
  }
}
