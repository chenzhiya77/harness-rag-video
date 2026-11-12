/**
 * 第 30 轮（续 9）· 荷塘的鸣沙山：dune10.DuneEnv 照搬到 GPU，每帧按镜头的位置重建一张环境图（方位 psi × 仰角 el，0.04° × 0.02°，
 * −66…80°、0…21°；3651 × 1051），和 Python 逐项一样：
 * 地形查表：预演的网格不均匀，np.interp 照原样做（每 0.25 m 一格记下它落在哪个区间，再在区间里线性插值）。
 *   A. 天际线 sky_f（psi 细 4 倍，14601 列）：每列沿 4500 个半径（3–1800 m，等比）取地形的仰角，求最大
 *   B. 每列按 64 个半径一块求最大（找交点用）
 *   C. 每个 (el, psi) 的交点距离 R：第一个仰角 ≥ el 的半径，在它和前一个之间按仰角插值（= searchsorted(running max)）；没有就 −1
 *   D. 月光的软阴影：粗 3 倍的格子上朝月亮走 140 步，求最大仰角
 *   E. 着色：法线、月光（D 双线性放大）、天光、篝火光、沙纹理（fbm 的 cv2.resize）、内侧山脊的银边、天际线以上填最上一格
 * 合成（每个像素）在 pondair.ts 里（DUNE_GLSL）。输入是 final30_pond.py export_dune 导出的（x6 地形、网格的反查表、噪声块）。
 */
import {GL, Prog, VS_FULL, program} from './glu';

export interface TexHdr {name: string; w: number; h: number; c: number; dtype: string}
export interface DuneData {
  tex: TexHdr[]; params: Record<string, number>; nP: number; nE: number; n6: number;
  tab: {x: {x0: number; n: number; d: number}; z: {x0: number; n: number; d: number}};
  nz_mean: number; nz_std: number; FIRE: number[]; UP: number; PSI_MOON: number; EL_M: number;
  m8: {FSH: number; FSL: number; RSH: number; RSL: number; UW_LEAF: number[]; f: number[]; lft: number[]; DEPTH: number};
  cols: Record<string, number[]>; tests: {t: number; cam: number[]}[];
}
export async function fetchBin(url: string): Promise<ArrayBuffer> {
  const r = await fetch(url);
  if (!r.ok) throw new Error('cannot load ' + url);
  const ds = r.body!.pipeThrough(new DecompressionStream('gzip'));
  return await new Response(ds).arrayBuffer();
}
/** f32 / f16 raw textures (row 0 = numpy row 0), nearest filtering */
export async function loadBins(gl: GL, hdrs: TexHdr[], base: string, cpu?: Record<string, Float32Array>): Promise<Record<string, WebGLTexture>> {
  const bufs = await Promise.all(hdrs.map((h) => fetchBin(base + h.name + '.bin.gz')));
  const out: Record<string, WebGLTexture> = {};
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
  hdrs.forEach((h, k) => {
    if (cpu && h.name in cpu) cpu[h.name] = new Float32Array(bufs[k].slice(0));
    const t = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, t);
    if (h.dtype === 'f32') {
      const fmt = [gl.R32F, gl.RG32F, gl.RGB32F, gl.RGBA32F][h.c - 1], ext = [gl.RED, gl.RG, gl.RGB, gl.RGBA][h.c - 1];
      gl.texImage2D(gl.TEXTURE_2D, 0, fmt, h.w, h.h, 0, ext, gl.FLOAT, new Float32Array(bufs[k]));
    } else {
      const fmt = [gl.R16F, gl.RG16F, gl.RGB16F, gl.RGBA16F][h.c - 1], ext = [gl.RED, gl.RG, gl.RGB, gl.RGBA][h.c - 1];
      gl.texImage2D(gl.TEXTURE_2D, 0, fmt, h.w, h.h, 0, ext, gl.HALF_FLOAT, new Uint16Array(bufs[k]));
    }
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    out[h.name] = t;
  });
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4);
  return out;
}
export interface FTarget {tex: WebGLTexture; fb: WebGLFramebuffer; w: number; h: number}
/** float render target, nearest filtering (internal: R32F / RGBA32F) */
export function ftarget(gl: GL, w: number, h: number, fmt: number): FTarget {
  const tex = gl.createTexture()!;
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.texStorage2D(gl.TEXTURE_2D, 1, fmt, w, h);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  const fb = gl.createFramebuffer()!;
  gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
  const st = gl.checkFramebufferStatus(gl.FRAMEBUFFER);
  if (st !== gl.FRAMEBUFFER_COMPLETE) throw new Error(`pond target ${w}x${h} incomplete: ${st}`);
  return {tex, fb, w, h};
}

// the targets are addressed in texel rows (no flip): fragment (x, y) = texel (x, y) = numpy [y, x]
const HEAD = `#version 300 es
precision highp float; precision highp int;
uniform sampler2D uH6, uTabX, uTabZ, uGx, uGz, uRr, uPsi, uEl;
uniform vec3 uC;                 // the lens in m8's local frame (s, l, y)
uniform vec4 uM8;                // FSH, FSL, RSH, RSL (sl -> previz world)
uniform vec3 uTx, uTz;           // inverse tables: x0, step, n
uniform float uN6, uELM;
out vec4 o;
float tabv(sampler2D T, sampler2D G, vec3 p, float x) {   // (np.interp(x, grid, index) + 0.5) * 6 - 0.5: the cell table gives the interval
  int ng = textureSize(G, 0).x;
  if (x <= texelFetch(G, ivec2(0, 0), 0).r) return 2.5;
  if (x >= texelFetch(G, ivec2(ng - 1, 0), 0).r) return (float(ng - 1) + 0.5) * 6.0 - 0.5;
  int c = clamp(int(floor((x - p.x) / p.y)), 0, int(p.z) - 1);
  int i = int(texelFetch(T, ivec2(c, 0), 0).r);
  for (int k = 0; k < 3; k++) if (i < ng - 2 && texelFetch(G, ivec2(i + 1, 0), 0).r <= x) i++;
  float g0 = texelFetch(G, ivec2(i, 0), 0).r, g1 = texelFetch(G, ivec2(i + 1, 0), 0).r;
  return (float(i) + (x - g0) / (g1 - g0) + 0.5) * 6.0 - 0.5;
}
float terr(float s, float l) {                         // dune10.Terrain.sl
  float x = s * uM8.x + l * uM8.z, z = s * uM8.y + l * uM8.w;
  float fx = clamp(tabv(uTabX, uGx, uTx, x), 0.0, uN6 - 1.001), fz = clamp(tabv(uTabZ, uGz, uTz, z), 0.0, uN6 - 1.001);
  int j = int(fx), i = int(fz); float a = fx - float(j), b = fz - float(i);
  float h00 = texelFetch(uH6, ivec2(j, i), 0).r, h01 = texelFetch(uH6, ivec2(j + 1, i), 0).r;
  float h10 = texelFetch(uH6, ivec2(j, i + 1), 0).r, h11 = texelFetch(uH6, ivec2(j + 1, i + 1), 0).r;
  return (h00 * (1.0 - a) + h01 * a) * (1.0 - b) + (h10 * (1.0 - a) + h11 * a) * b;
}
float rad_(int k) { return texelFetch(uRr, ivec2(k, 0), 0).r; }
// atan(y / x) in degrees for x > 0, to ~1e-7 (the GPU's atan is ~1e-5 rad off: the skyline came out 5e-4 deg low).
// Two half-angle steps (|v| <= tan 11.25 deg), then the series to v^11.
float atand(float y, float x) {
  float z = y / x; bool big = abs(z) > 1.0; if (big) z = 1.0 / z;
  float w = z / (1.0 + sqrt(1.0 + z * z)), v = w / (1.0 + sqrt(1.0 + w * w)), v2 = v * v;
  float a = 4.0 * v * (1.0 - v2 * (1.0 / 3.0 - v2 * (1.0 / 5.0 - v2 * (1.0 / 7.0 - v2 * (1.0 / 9.0 - v2 / 11.0)))));
  if (big) a = (z > 0.0 ? 1.5707963267948966 : -1.5707963267948966) - a;
  return a * 57.29577951308232;
}
float elev(float ca, float sa, float r) { return atand(terr(uC.x + ca * r, uC.y + sa * r) - uC.z, r); }
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
`;
const SKYF_FS = HEAD + `
uniform float uPsiF0, uDpsiF;
void main() {
  float psi = uPsiF0 + floor(gl_FragCoord.x) * uDpsiF, a = radians(-(psi + 10.0)), ca = cos(a), sa = sin(a);
  float mx = -1e30;
  for (int k = 0; k < 4500; k++) mx = max(mx, elev(ca, sa, rad_(k)));
  o = vec4(mx, 0.0, 0.0, 1.0);
}`;
const BM_FS = HEAD + `
void main() {
  int j = int(gl_FragCoord.x), b = int(gl_FragCoord.y);
  float a = radians(-(texelFetch(uPsi, ivec2(j, 0), 0).r + 10.0)), ca = cos(a), sa = sin(a);
  float mx = -1e30;
  for (int q = 0; q < 64; q++) { int k = b * 64 + q; if (k >= 4500) break; mx = max(mx, elev(ca, sa, rad_(k))); }
  o = vec4(mx, 0.0, 0.0, 1.0);
}`;
const R_FS = HEAD + `
uniform sampler2D uBM;
void main() {
  int j = int(gl_FragCoord.x), kq = int(gl_FragCoord.y);
  float el = texelFetch(uEl, ivec2(kq, 0), 0).r;
  int b = -1;
  for (int q = 0; q < 71; q++) if (texelFetch(uBM, ivec2(j, q), 0).r >= el) { b = q; break; }
  float R = -1.0;
  if (b >= 0) {
    float a = radians(-(texelFetch(uPsi, ivec2(j, 0), 0).r + 10.0)), ca = cos(a), sa = sin(a);
    int k = -1; float e1 = 0.0;
    for (int q = 0; q < 64; q++) { int kk = b * 64 + q; if (kk >= 4500) break; float e = elev(ca, sa, rad_(kk)); if (e >= el) { k = kk; e1 = e; break; } }
    if (k > 0) {
      float e0 = elev(ca, sa, rad_(k - 1)), r0 = rad_(k - 1), r1 = rad_(k);
      float t = clamp((el - e0) / max(e1 - e0, 1e-6), 0.0, 1.0); R = r0 + t * (r1 - r0);
    }
  }
  o = vec4(R, 0.0, 0.0, 1.0);
}`;
const SH_FS = HEAD + `
uniform sampler2D uR, uTsh;
void main() {
  int j = 3 * int(gl_FragCoord.x), kq = 3 * int(gl_FragCoord.y);
  float R = texelFetch(uR, ivec2(j, kq), 0).r, rr = R > 0.0 ? R : 50.0, el = texelFetch(uEl, ivec2(kq, 0), 0).r;
  float a = radians(-(texelFetch(uPsi, ivec2(j, 0), 0).r + 10.0));
  float hs = uC.x + cos(a) * rr, hl = uC.y + sin(a) * rr, hy = uC.z + rr * tan(radians(el)), ce = cos(radians(uELM));
  float clr = -90.0;
  for (int q = 0; q < 140; q++) { float t = texelFetch(uTsh, ivec2(q, 0), 0).r; clr = max(clr, atand(terr(hs + t * ce, hl) - hy, t)); }
  o = vec4(ss(0.5, -0.5, clr - uELM), 0.0, 0.0, 1.0);
}`;
const SHADE_FS = HEAD + `
uniform sampler2D uR, uBM, uShf, uNzT, uSt64, uSkyF;
uniform int uNP, uNE;
uniform vec2 uNzStat; uniform vec3 uFire; uniform vec4 uK;   // k_amb, k_moon, k_fire, k_dir
uniform vec3 uK2;                                             // k_pool, k_crest, dk
uniform vec3 uSandAmb, uSandMoon, uFireC, uRimC; uniform float uPsiF0, uDpsiF, uPsiMoon; uniform int uNF;
// cv2.resize INTER_LINEAR, one axis: source index pair and weight for destination index d (n -> m)
vec3 lin1(int d, int n, int m) {
  float s = (float(d) + 0.5) * (float(n) / float(m)) - 0.5, x0 = floor(s), f = s - x0;
  if (x0 < 0.0) { x0 = 0.0; f = 0.0; }
  if (x0 >= float(n - 1)) { x0 = float(n - 1); f = 0.0; }
  return vec3(x0, min(x0 + 1.0, float(n - 1)), f);
}
float rsz(sampler2D T, int y, int x, int nh, int nw, int mh, int mw) {
  vec3 ax = lin1(x, nw, mw), ay = lin1(y, nh, mh);
  float a = texelFetch(T, ivec2(int(ax.x), int(ay.x)), 0).r, b = texelFetch(T, ivec2(int(ax.y), int(ay.x)), 0).r;
  float c = texelFetch(T, ivec2(int(ax.x), int(ay.y)), 0).r, d = texelFetch(T, ivec2(int(ax.y), int(ay.y)), 0).r;
  return (a * (1.0 - ax.z) + b * ax.z) * (1.0 - ay.z) + (c * (1.0 - ax.z) + d * ax.z) * ay.z;
}
float Rat(int j, int k) { return texelFetch(uR, ivec2(j, k), 0).r; }
void main() {
  int j = int(gl_FragCoord.x), kq = int(gl_FragCoord.y);
  float psi = texelFetch(uPsi, ivec2(j, 0), 0).r, a = radians(-(psi + 10.0)), ca = cos(a), sa = sin(a);
  // the column's skyline (max over the blocks) and the elevation at the first radius: the ok rows are e0 < el <= maxe
  float maxe = -1e30; for (int q = 0; q < 71; q++) maxe = max(maxe, texelFetch(uBM, ivec2(j, q), 0).r);
  float e0 = elev(ca, sa, rad_(0));
  int cand = -1;
  for (int q = min(uNE - 1, int(floor(maxe / 0.02)) + 2); q >= 0; q--) if (texelFetch(uEl, ivec2(q, 0), 0).r <= maxe) { cand = q; break; }
  int top = (cand >= 0 && texelFetch(uEl, ivec2(cand, 0), 0).r > e0) ? cand : 0;
  int kr = kq > top ? top : kq;                       // above the skyline: the topmost sand texel's colour (no dark fringe)
  float el = texelFetch(uEl, ivec2(kr, 0), 0).r, R = Rat(j, kr); bool ok = R > 0.0; float rr = ok ? R : 50.0;
  float hs = uC.x + ca * rr, hl = uC.y + sa * rr, hy = uC.z + rr * tan(radians(el));
  float d = 0.9;
  float gs = (terr(hs + d, hl) - terr(hs - d, hl)) / (2.0 * d), gL = (terr(hs, hl + d) - terr(hs, hl - d)) / (2.0 * d);
  vec3 n = normalize(vec3(-gs, -gL, 1.0));
  float ndl = dot(n, vec3(cos(radians(uELM)), 0.0, sin(radians(uELM))));
  float shf = rsz(uShf, kr, j, (uNE + 2) / 3, (uNP + 2) / 3, uNE, uNP);
  float amb = (0.50 + 0.50 * n.z) * clamp(1.0 + uK.w * n.x, 0.5, 1.5);
  vec3 dF = vec3(uFire.x - hs, uFire.y - hl, uFire.z - 0.25 - hy); float dd = length(dF);
  float fl = clamp(dot(n, dF) / max(dd, 1e-3), 0.0, 1.0) * (0.6 / (1.0 + (dd / 1.4) * (dd / 1.4)) + uK2.x / (1.0 + (dd / 4.5) * (dd / 4.5))) + 0.4 / (1.0 + (dd / 0.7) * (dd / 0.7));
  float nzv = rsz(uNzT, kr, j, 512, 512, uNE, uNP);
  float tex = 1.0 + 0.10 * (nzv - uNzStat.x) / (uNzStat.y + 1e-6);
  tex *= 1.0 + 0.07 * rsz(uSt64, kr, j, 64, uNP, uNE, uNP);
  float fi = (psi - uPsiF0) / uDpsiF; fi = clamp(fi, 0.0, float(uNF - 1)); int i0 = min(int(floor(fi)), uNF - 2);
  float skc = mix(texelFetch(uSkyF, ivec2(i0, 0), 0).r, texelFetch(uSkyF, ivec2(i0 + 1, 0), 0).r, fi - float(i0));
  float hgt = clamp(el / max(skc, 0.5), 0.0, 1.0);
  tex *= 0.72 + 0.38 * pow(hgt, 1.3);
  float rip = 0.93 + 0.07 * sin(hy / 0.55 * 2.0 * 3.141592653589793 + 3.0 * nzv);
  float lit = pow(clamp(ndl, 0.0, 1.0), 0.9) * rip * shf;
  vec3 col = uSandAmb * uK.x * (amb * tex) + uSandMoon * uK.y * lit + uFireC * uK.z * fl;
  // internal crests: the nearest jump above (rim = max over q >= kr of jump(q) dk^(q - kr))
  float rim = 0.0, w = 1.0;
  for (int q = kr; q < min(uNE - 1, kr + 48); q++) {
    float Ra = Rat(j, q), Rb = Rat(j, q + 1);
    if (Ra > 0.0 && Rb > 0.0 && Rb > Ra * 1.20 && Ra > 60.0) { rim = w; break; }
    w *= uK2.z;
  }
  float wq = (psi - uPsiMoon) / 10.0, wa = 0.25 + 0.75 * exp(-wq * wq);
  col += uRimC * uK2.y * (rim * wa * ss(60.0, 110.0, ok ? R : 0.0));
  float dist = ok ? R / cos(radians(el)) : 1e4;
  o = vec4(col, dist);
}`;
// debug: a float channel as its top 24 bits in RGB (decode: (r << 24 | g << 16 | b << 8) as float32)
const DUMP_FS = `#version 300 es
precision highp float; precision highp int;
uniform sampler2D uSrc; uniform int uCh, uX0, uY0, uRowW, uMode, uH; out vec4 o;
void main() {
  int x = int(gl_FragCoord.x), y = uH - 1 - int(gl_FragCoord.y);
  ivec2 sz = textureSize(uSrc, 0); ivec2 q;
  if (uMode == 0) q = ivec2(uX0 + x, uY0 + y);
  else if (uMode == 2) q = ivec2(x, sz.y - 1 - y);                 // an image target (row 0 at the top = the last texel row)
  else { int i = y * uRowW + x; q = ivec2(i % sz.x, i / sz.x); }
  if (q.x >= sz.x || q.y >= sz.y) { o = vec4(0.0, 0.0, 0.0, 1.0); return; }
  float v = texelFetch(uSrc, q, 0)[uCh]; uint u = floatBitsToUint(v);
  o = vec4(float((u >> 24) & 255u), float((u >> 16) & 255u), float((u >> 8) & 255u), 255.0) / 255.0;
}`;

export class DuneEnvGPU {
  gl: GL; D: DuneData; tx: Record<string, WebGLTexture>;
  pSky: Prog; pBM: Prog; pR: Prog; pSh: Prog; pShade: Prog; pDump: Prog; vao: WebGLVertexArrayObject;
  skyF: FTarget; bm: FTarget; R: FTarget; sh: FTarget; env: FTarget;
  nF: number; psiF0: number; dpsiF: number;
  fire = {psi: 0, el: 0, d: 0, dh: 0};
  constructor(gl: GL, D: DuneData, tx: Record<string, WebGLTexture>) {
    this.gl = gl; this.D = D; this.tx = tx;
    gl.getExtension('EXT_color_buffer_float'); gl.getExtension('OES_texture_float_linear'); gl.getExtension('EXT_float_blend');
    this.pSky = program(gl, VS_FULL, SKYF_FS, 'dune skyline'); this.pBM = program(gl, VS_FULL, BM_FS, 'dune blocks');
    this.pR = program(gl, VS_FULL, R_FS, 'dune ranges'); this.pSh = program(gl, VS_FULL, SH_FS, 'dune shadows');
    this.pShade = program(gl, VS_FULL, SHADE_FS, 'dune shade'); this.pDump = program(gl, VS_FULL, DUMP_FS, 'dune dump');
    this.vao = gl.createVertexArray()!;
    const P = D.params;
    this.psiF0 = P.psi0; this.dpsiF = P.dpsi / 4; this.nF = Math.floor((P.psi1 + 1e-9 - P.psi0) / this.dpsiF) + 1;
    this.skyF = ftarget(gl, this.nF, 1, gl.R32F);
    this.bm = ftarget(gl, D.nP, 71, gl.R32F);
    this.R = ftarget(gl, D.nP, D.nE, gl.R32F);
    this.sh = ftarget(gl, Math.ceil(D.nP / 3), Math.ceil(D.nE / 3), gl.R32F);
    this.env = ftarget(gl, D.nP, D.nE, gl.RGBA32F);
  }
  static async load(gl: GL, file: (p: string) => string): Promise<DuneEnvGPU> {
    const D = (await fetch(file('ch2final/pond/dune.json')).then((r) => r.json())) as DuneData;
    const tx = await loadBins(gl, D.tex, file('ch2final/pond/'));
    return new DuneEnvGPU(gl, D, tx);
  }
  /** m8.uw2sl */
  uw2sl(p: number[]) {
    const M = this.D.m8, v = [p[0] - M.UW_LEAF[0], p[2] - M.UW_LEAF[1]];
    return [v[0] * M.f[0] + v[1] * M.f[1], -(v[0] * M.lft[0] + v[1] * M.lft[1]), p[1] - M.DEPTH];
  }
  private common(p: Prog, c: number[]) {
    const gl = this.gl, D = this.D, T = this.tx;
    gl.useProgram(p.p);
    const unit = (n: string, k: number, t: WebGLTexture) => { gl.activeTexture(gl.TEXTURE0 + k); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(p.u(n), k); };
    unit('uH6', 0, T.dune_h6); unit('uTabX', 1, T.dune_tabx); unit('uTabZ', 2, T.dune_tabz); unit('uRr', 3, T.dune_r); unit('uPsi', 4, T.dune_psi); unit('uEl', 5, T.dune_el);
    unit('uGx', 12, T.dune_gx); unit('uGz', 13, T.dune_gz);
    gl.uniform3f(p.u('uC'), c[0], c[1], c[2]);
    gl.uniform4f(p.u('uM8'), D.m8.FSH, D.m8.FSL, D.m8.RSH, D.m8.RSL);
    gl.uniform3f(p.u('uTx'), D.tab.x.x0, D.tab.x.d, D.tab.x.n); gl.uniform3f(p.u('uTz'), D.tab.z.x0, D.tab.z.d, D.tab.z.n);
    gl.uniform1f(p.u('uN6'), D.n6); gl.uniform1f(p.u('uELM'), D.EL_M);
    return unit;
  }
  /** the whole target, in strips (each draw short enough for the GPU watchdog) */
  private draw(t: FTarget, rows = 0, cols = 0) {
    const gl = this.gl;
    gl.bindFramebuffer(gl.FRAMEBUFFER, t.fb); gl.viewport(0, 0, t.w, t.h);
    gl.bindVertexArray(this.vao);
    const sr = rows || t.h, sc = cols || t.w;
    gl.enable(gl.SCISSOR_TEST);
    for (let y = 0; y < t.h; y += sr) for (let x = 0; x < t.w; x += sc) {
      gl.scissor(x, y, Math.min(sc, t.w - x), Math.min(sr, t.h - y)); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.flush();
    }
    gl.disable(gl.SCISSOR_TEST);
  }
  /** rebuild for the lens at camUw (uw9 metres) */
  build(camUw: number[]) {
    const gl = this.gl, D = this.D, P = D.params, c = this.uw2sl(camUw);
    gl.disable(gl.BLEND);
    let u = this.common(this.pSky, c);
    gl.uniform1f(this.pSky.u('uPsiF0'), this.psiF0); gl.uniform1f(this.pSky.u('uDpsiF'), this.dpsiF);
    this.draw(this.skyF, 0, 2048);
    this.common(this.pBM, c); this.draw(this.bm, 8);
    u = this.common(this.pR, c); u('uBM', 6, this.bm.tex); this.draw(this.R, 64);
    u = this.common(this.pSh, c); u('uR', 6, this.R.tex); u('uTsh', 7, this.tx.dune_tsh); this.draw(this.sh, 64);
    const p = this.pShade; u = this.common(p, c);
    u('uR', 6, this.R.tex); u('uBM', 7, this.bm.tex); u('uShf', 8, this.sh.tex); u('uNzT', 9, this.tx.dune_nzt); u('uSt64', 10, this.tx.dune_st64); u('uSkyF', 11, this.skyF.tex);
    gl.uniform1i(p.u('uNP'), D.nP); gl.uniform1i(p.u('uNE'), D.nE); gl.uniform1i(p.u('uNF'), this.nF);
    gl.uniform2f(p.u('uNzStat'), D.nz_mean, D.nz_std); gl.uniform3f(p.u('uFire'), D.FIRE[0], D.FIRE[1], D.FIRE[2]);
    gl.uniform4f(p.u('uK'), P.k_amb, P.k_moon, P.k_fire, P.k_dir); gl.uniform3f(p.u('uK2'), P.k_pool, P.k_crest, Math.exp(-P.de / 0.07));
    gl.uniform3fv(p.u('uSandAmb'), D.cols.SAND_AMB); gl.uniform3fv(p.u('uSandMoon'), D.cols.SAND_MOON); gl.uniform3fv(p.u('uFireC'), D.cols.FIRE_C); gl.uniform3fv(p.u('uRimC'), D.cols.RIM_C);
    gl.uniform1f(p.u('uPsiF0'), this.psiF0); gl.uniform1f(p.u('uDpsiF'), this.dpsiF); gl.uniform1f(p.u('uPsiMoon'), D.PSI_MOON);
    this.draw(this.env, 128);
    // the campfire: direction, distance (dune10: v = F - c in (s, l, y))
    const v = [D.FIRE[0] - c[0], D.FIRE[1] - c[1], D.FIRE[2] - c[2]], dh = Math.hypot(v[0], v[1]);
    this.fire = {psi: (-Math.atan2(v[1], v[0]) * 180) / Math.PI - 10.0, el: (Math.atan2(v[2], dh) * 180) / Math.PI, d: Math.hypot(v[0], v[1], v[2]), dh};
  }
  /** debug: write a float texture's channel into the bound canvas as 24-bit codes (mode 0: a W x H window at (x0, y0); 1: flattened) */
  dump(src: FTarget, ch: number, W: number, H: number, mode: number, x0 = 0, y0 = 0) {
    const gl = this.gl, p = this.pDump;
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, W, H); gl.disable(gl.BLEND);
    gl.useProgram(p.p); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, src.tex); gl.uniform1i(p.u('uSrc'), 0);
    gl.uniform1i(p.u('uCh'), ch); gl.uniform1i(p.u('uX0'), x0); gl.uniform1i(p.u('uY0'), y0); gl.uniform1i(p.u('uRowW'), W); gl.uniform1i(p.u('uMode'), mode); gl.uniform1i(p.u('uH'), H);
    gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
}
