/**
 * 第 30 轮 · 水下 49.85–57 s（成片）：ch2_concept/final30_under.py（uw9r.py 的画法、预演的布局）的 GPU 版。
 * 第一步 G-buffer：泥（y = 0）和水面背面（y = YS）整屏解析求交；每节藕一个包围盒（实例化），片元里照 uw9r.lotus_sdf 步进；
 * 茎 / 藕带 / 嫩叶的每段胶囊一个包围盒，解析求交（uw9.isect_capsule）。输出 RT0 = (t, kind, id, part)，gl_FragDepth = t / TFAR。
 * kind：1 泥、2 水面、3 藕、4 胶囊（和 Python 的 trace_v91 一样）。
 */
import {GL, Prog, VS_FULL, program} from './glu';

export type V3 = [number, number, number];
export interface HallData {
  YS: number; segs: number[][]; caps: number[][]; seg_w: number; cap_w: number;
  tests: {t: number; cam: {pos: V3; f: V3; r: V3; u: V3; F: number; W: number; H: number}}[];
}
export interface CamU {pos: V3; f: V3; r: V3; u: V3; F: number}
export const TFAR = 400.0;

const HEAD = `#version 300 es
precision highp float;
precision highp int;
uniform vec3 uCamPos, uCamF, uCamR, uCamU;
uniform float uFoc, uYS;
uniform vec2 uRes;
const float INF = 1e30, TFAR = ${TFAR.toFixed(1)};
vec3 rayDir(vec2 fc) {                       // pixel centre -> camera ray (uw9.cam_rays)
  float dx = (fc.x - uRes.x * 0.5) / uFoc, dy = (fc.y - uRes.y * 0.5) / uFoc;
  return normalize(uCamF + dx * uCamR + dy * uCamU);
}
`;

/** floor / water surface: full screen */
const PRE_FS = HEAD + `
layout(location = 0) out vec4 o0;
void main() {
  vec3 D = rayDir(gl_FragCoord.xy), O = uCamPos;
  float tf = D.y < -1e-6 ? -O.y / min(D.y, -1e-6) : INF;
  float tc = D.y > 1e-6 ? (uYS - O.y) / max(D.y, 1e-6) : INF;
  float T = min(tf, tc);
  o0 = vec4(T, tf < tc ? 1.0 : 2.0, -1.0, 0.0);
  gl_FragDepth = clamp(T / TFAR, 0.0, 1.0);
}`;

// unit cube, 36 vertices from gl_VertexID (corner v: x = bit 0, y = bit 1, z = bit 2)
const BOX_VS = HEAD + `
uniform sampler2D uData; uniform int uW, uKind;   // uW: texels per instance row
uniform mat4 uVP;
flat out int vId;
const int IDX[36] = int[36](0,1,3, 0,3,2, 4,5,7, 4,7,6, 0,1,5, 0,5,4, 2,3,7, 2,7,6, 0,2,6, 0,6,4, 1,3,7, 1,7,5);
vec4 fetch(int i, int k) { return texelFetch(uData, ivec2(k, i), 0); }
void main() {
  int i = gl_InstanceID; vId = i;
  vec3 lo, hi; bool cull = false;
  if (uKind == 3) {                          // 藕: lo (texel 4.w, 5.xy), hi (5.zw, 6.x), C (6.yzw)  -- see final30_under.cmd_export
    vec4 t4 = fetch(i, 4), t5 = fetch(i, 5), t6 = fetch(i, 6);
    lo = vec3(t4.z, t4.w, t5.x); hi = vec3(t5.y, t5.z, t5.w); vec3 C = t6.xyz;
    cull = length(C - uCamPos) > 60.0;
  } else {                                   // capsule: PA (0.xyz), PB (0.w, 1.xy), R (1.z)
    vec4 t0 = fetch(i, 0), t1 = fetch(i, 1);
    vec3 pa = t0.xyz, pb = vec3(t0.w, t1.x, t1.y); float r = t1.z;
    lo = min(pa, pb) - r; hi = max(pa, pb) + r;
    cull = min(pa.y, pb.y) > uYS || length(pa - uCamPos) > 60.0;
  }
  int v = IDX[gl_VertexID];
  vec3 c = vec3(float(v & 1), float((v >> 1) & 1), float((v >> 2) & 1));
  vec3 p = mix(lo, hi, c);
  gl_Position = cull ? vec4(2.0, 2.0, 2.0, 1.0) : uVP * vec4(p, 1.0);
}`;

const SEG_FS = HEAD + `
uniform sampler2D uData;
flat in int vId;
layout(location = 0) out vec4 o0;
vec4 fetch(int i, int k) { return texelFetch(uData, ivec2(k, i), 0); }
struct Seg { vec3 A, u; float r, L, Lf; vec3 K; float rk; vec3 u2; float L2, r2; vec3 lo, hi; };
Seg seg(int i) {
  vec4 a = fetch(i, 0), b = fetch(i, 1), c = fetch(i, 2), d = fetch(i, 3), e = fetch(i, 4), f = fetch(i, 5), g = fetch(i, 6);
  Seg s; s.A = a.xyz; s.u = vec3(a.w, b.x, b.y); s.r = b.z; s.L = b.w; s.Lf = c.x; s.K = c.yzw; s.rk = d.x; s.u2 = d.yzw;
  s.L2 = e.x; s.r2 = e.y; s.lo = vec3(e.z, e.w, f.x); s.hi = vec3(f.y, f.z, f.w);
  // NB the export packs lo/hi after r2: A3 u3 r L Lf K3 rk u2_3 L2 r2 lo3 hi3 C3 = 25 floats -> 7 texels
  return s;
}
float PROF(float x, float Lx) { return 0.44 + 0.56 * pow(clamp(sin(3.141592653589793 * clamp(x / Lx, 0.0, 1.0)), 0.0, 1.0), 0.72); }
float sdLotus(vec3 P, Seg g, out int part) {
  vec3 d0 = P - g.A; float s = dot(d0, g.u); vec3 q = d0 - s * g.u; float rho = length(q);
  float R = g.r * PROF(s + 0.05 * g.r, g.Lf);
  float db = (rho - R) * 0.8; float dface = s - g.L;
  db = max(db, dface); db = max(db, -s);
  vec3 dk_ = P - g.K; float sk = dot(dk_, g.u);
  float dk = (sqrt((sk / 0.56) * (sk / 0.56) + (dot(dk_, dk_) - sk * sk)) - g.rk) * 0.56;
  float s2 = dot(d0, g.u2); vec3 q2 = d0 - s2 * g.u2; float rho2 = length(q2);
  float R2 = g.r2 * PROF(s2 + 0.05 * g.r, g.L2 / 0.9);
  float ds = max(max((rho2 - R2) * 0.8, -s2), s2 - g.L2);
  float d = min(min(db, dk), ds);
  part = 0;
  if (db <= dk && db <= ds && abs(db - dface) < 1e-6) part = 1;
  else if (dk < db && dk <= ds) part = 3;
  else if (ds < db && ds < dk) part = 4;
  return d;
}
void main() {
  Seg g = seg(vId);
  vec3 D = rayDir(gl_FragCoord.xy), O = uCamPos;
  vec3 inv = 1.0 / mix(D, vec3(1e-9), lessThan(abs(D), vec3(1e-9)));
  vec3 t0 = (g.lo - O) * inv, t1 = (g.hi - O) * inv;
  vec3 tmn = min(t0, t1), tmx = max(t0, t1);
  float tn = max(max(max(tmn.x, tmn.y), tmn.z), 0.0), tf = min(min(tmx.x, tmx.y), tmx.z);
  if (!(tf > tn)) discard;
  float t = tn; bool hit = false; int part = 0;
  for (int it = 0; it < 60; it++) {
    float d = sdLotus(O + t * D, g, part);
    if (d < 0.0012) { hit = true; break; }
    t += max(d, 0.0015);
    if (t > tf) break;
  }
  if (!hit) discard;
  o0 = vec4(t, 3.0, float(vId), float(part));
  gl_FragDepth = clamp(t / TFAR, 0.0, 1.0);
}`;

const CAP_FS = HEAD + `
uniform sampler2D uData;
flat in int vId;
layout(location = 0) out vec4 o0;
void main() {
  vec4 a = texelFetch(uData, ivec2(0, vId), 0), b = texelFetch(uData, ivec2(1, vId), 0);
  vec3 pa = a.xyz, pb = vec3(a.w, b.x, b.y); float r = b.z;
  vec3 D = rayDir(gl_FragCoord.xy), O = uCamPos;
  vec3 ba = pb - pa, oa = O - pa;
  float baba = dot(ba, ba), bard = dot(D, ba), baoa = dot(oa, ba), rdoa = dot(D, oa), oaoa = dot(oa, oa);
  float A = baba - bard * bard, B = baba * rdoa - baoa * bard, Cc = baba * oaoa - baoa * baoa - r * r * baba;
  float h = B * B - A * Cc;
  if (h < 0.0) discard;
  float sq = sqrt(h); float a_ = abs(A) < 1e-12 ? 1e-12 : A;
  float tb = (-B - sq) / a_; float y = baoa + tb * bard;
  float t = INF;
  if (y > 0.0 && y < baba && tb > 0.0) t = tb;
  else {
    vec3 oc = y <= 0.0 ? oa : O - pb;
    float b2 = dot(D, oc), c2 = dot(oc, oc) - r * r, h2 = b2 * b2 - c2;
    float tc = h2 > 0.0 ? -b2 - sqrt(max(h2, 0.0)) : INF;
    t = tc > 0.0 ? tc : INF;
  }
  if (t >= INF * 0.5) discard;
  o0 = vec4(t, 4.0, float(vId), 0.0);
  gl_FragDepth = clamp(t / TFAR, 0.0, 1.0);
}`;

/** debug: 8-bit encoding of the G-buffer: R = kind * 50 + part * 10, G B = t * 2000 (16 bit); mode 1: R G = id, B = kind * 50 */
const SHOW_FS = `#version 300 es
precision highp float;
uniform sampler2D uG; uniform int uMode; out vec4 o;
void main() {
  vec4 g = texelFetch(uG, ivec2(gl_FragCoord.xy), 0);
  if (uMode == 0) {
    float q = clamp(floor(g.x * 2000.0 + 0.5), 0.0, 65535.0);
    o = vec4((g.y * 50.0 + g.w * 10.0) / 255.0, floor(q / 256.0) / 255.0, mod(q, 256.0) / 255.0, 1.0);
  } else {
    float id = max(g.z, 0.0);
    o = vec4(mod(id, 256.0) / 255.0, floor(id / 256.0) / 255.0, g.y * 50.0 / 255.0, 1.0);
  }
}`;

function dataTex(gl: GL, rows: number[][], w: number): {tex: WebGLTexture; tw: number} {
  const tw = Math.ceil(w / 4), n = rows.length, data = new Float32Array(tw * 4 * n);
  rows.forEach((r, i) => r.forEach((v, k) => (data[i * tw * 4 + k] = v)));
  const tex = gl.createTexture()!;
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, tw, n);
  gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, tw, n, gl.RGBA, gl.FLOAT, data);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  return {tex, tw};
}

export class Under {
  gl: GL; D: HallData;
  pre: Prog; seg: Prog; cap: Prog; show: Prog;
  segT: {tex: WebGLTexture; tw: number}; capT: {tex: WebGLTexture; tw: number};
  W = 0; H = 0; fb: WebGLFramebuffer | null = null; g0: WebGLTexture | null = null; depth: WebGLRenderbuffer | null = null;
  vao: WebGLVertexArrayObject;
  constructor(gl: GL, D: HallData) {
    this.gl = gl; this.D = D;
    gl.getExtension('EXT_color_buffer_float'); gl.getExtension('OES_texture_float_linear');
    this.pre = program(gl, VS_FULL, PRE_FS, 'under pre');
    this.seg = program(gl, BOX_VS, SEG_FS, 'under seg');
    this.cap = program(gl, BOX_VS, CAP_FS, 'under cap');
    this.show = program(gl, VS_FULL, SHOW_FS, 'under show');
    this.segT = dataTex(gl, D.segs, D.seg_w); this.capT = dataTex(gl, D.caps, D.cap_w);
    this.vao = gl.createVertexArray()!;
  }
  private ensure(W: number, H: number) {
    if (this.W === W && this.H === H) return;
    const gl = this.gl;
    this.W = W; this.H = H;
    this.g0 = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, this.g0);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, W, H);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    this.depth = gl.createRenderbuffer()!;
    gl.bindRenderbuffer(gl.RENDERBUFFER, this.depth);
    gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT32F, W, H);
    this.fb = gl.createFramebuffer()!;
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.g0, 0);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, this.depth);
    const st = gl.checkFramebufferStatus(gl.FRAMEBUFFER);
    if (st !== gl.FRAMEBUFFER_COMPLETE) throw new Error('under gbuffer incomplete ' + st);
  }
  /** view-projection for the boxes (any near / far: the depth written is t / TFAR, the clip z only has to keep them on screen) */
  private vp(c: CamU, W: number, H: number): Float32Array {
    const n = 0.01, f = 500, sx = (2 * c.F) / W, sy = (2 * c.F) / H;
    // camera space: x = r, y = u, z = -f ; column-major mat4
    const R = c.r, U = c.u, Fw = c.f, P = c.pos;
    const view = [R[0], U[0], -Fw[0], 0, R[1], U[1], -Fw[1], 0, R[2], U[2], -Fw[2], 0,
      -(R[0] * P[0] + R[1] * P[1] + R[2] * P[2]), -(U[0] * P[0] + U[1] * P[1] + U[2] * P[2]), Fw[0] * P[0] + Fw[1] * P[1] + Fw[2] * P[2], 1];
    const proj = [sx, 0, 0, 0, 0, sy, 0, 0, 0, 0, -(f + n) / (f - n), -1, 0, 0, (-2 * f * n) / (f - n), 0];
    const m = new Float32Array(16);
    for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) {
      let s = 0;
      for (let k = 0; k < 4; k++) s += proj[k * 4 + j] * view[i * 4 + k];
      m[i * 4 + j] = s;
    }
    return m;
  }
  private camU(p: Prog, c: CamU, W: number, H: number) {
    const gl = this.gl;
    gl.uniform3fv(p.u('uCamPos'), c.pos); gl.uniform3fv(p.u('uCamF'), c.f); gl.uniform3fv(p.u('uCamR'), c.r); gl.uniform3fv(p.u('uCamU'), c.u);
    gl.uniform1f(p.u('uFoc'), c.F); gl.uniform1f(p.u('uYS'), this.D.YS); gl.uniform2f(p.u('uRes'), W, H);
  }
  gbuffer(c: CamU, W: number, H: number) {
    const gl = this.gl;
    this.ensure(W, H);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.fb);
    gl.viewport(0, 0, W, H);
    gl.clearColor(0, 0, 0, 0); gl.clearDepth(1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LESS); gl.depthMask(true);
    gl.bindVertexArray(this.vao);
    gl.useProgram(this.pre.p); this.camU(this.pre, c, W, H);
    gl.depthFunc(gl.ALWAYS);                 // the far water surface (t >= TFAR) must still land
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.depthFunc(gl.LESS);
    const vp = this.vp(c, W, H);
    // no face culling: both faces give the same ray hit (equal depth, the second fails LESS); inside a box only the back shows
    for (const [p, T, n, kind] of [[this.seg, this.segT, this.D.segs.length, 3], [this.cap, this.capT, this.D.caps.length, 4]] as [Prog, {tex: WebGLTexture; tw: number}, number, number][]) {
      gl.useProgram(p.p); this.camU(p, c, W, H);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, T.tex); gl.uniform1i(p.u('uData'), 0);
      gl.uniform1i(p.u('uW'), T.tw); gl.uniform1i(p.u('uKind'), kind);
      gl.uniformMatrix4fv(p.u('uVP'), false, vp);
      gl.drawArraysInstanced(gl.TRIANGLES, 0, 36, n);
    }
    gl.disable(gl.DEPTH_TEST);
  }
  /** debug view of the G-buffer into the default framebuffer */
  showG(mode: number, W: number, H: number) {
    const gl = this.gl;
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, W, H);
    gl.useProgram(this.show.p);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.g0); gl.uniform1i(this.show.u('uG'), 0);
    gl.uniform1i(this.show.u('uMode'), mode);
    gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.finish();
  }
}
