/**
 * 第 30 轮（续 4）第三步 · 页和丝（GPU）：照 ch2_concept/final30_under.py 的 page_draw（f9b.py 的页：从「西行」孔里滑出来展开、
 * 孔到页的光带、三道虚影、孔的光、马灯照到高亮句子的光锥、页本身按透视贴上去）和 silks_draw（银丝：F8r 的一闪、F8b 亮着；
 * 金丝：F8r 暗着直上 → F8b 经过页上的脚注再往上 → 56 s 起绷直、朝 #02 / #07 升上去）。
 * 线：相邻两个可见点之间一段反走样线（覆盖 clamp(w/2 + 0.5 − 距离)），整条取最大（MAX 混合），再加 3 px 模糊 × 0.25；
 * 多边形：每像素 4 × 4 个样点（奇偶规则）；模糊：cv2.GaussianBlur（核长 round(8σ + 1) | 1、reflect-101）；
 * 星芒：core.add_star_sprite（四层高斯 + 四根芒，窗口和 numpy 一样取整）。曲线（catmull、按弧长重采样、页上的脚注）每帧在 CPU 上算，算法逐行照 Python。
 */
import {GL, Prog, Target, VS_FULL, bindTarget, cvRadius, hexlin, program, sstep} from './glu';
import {CamU} from './under';
import {HallFull} from './undershade_drv';

type V = number[];
interface SilkGeo {silver: {P: V[]; hot: boolean}[]; silver_glint: number[]; silver_tail: number[]; N: number; T0: number; D: number; P: number;
  gold: {j: number; tag: string; p0: V; Pi: V[]; Piii: V[]}[]; gold_glint: [number[], number[]]; SILVER: V; GOLD: V}
interface PageGeo {W: number; H: number; PC3: V[]; top: V[]; fn: Record<string, [number, number]>; T: number[]; s0: V[]; hq: V[]; west: V; cone?: [number, number][]; route?: Record<string, [number, number][]>}   // cone, route: r31 (hero8.wiki_page_answer)
export type HallSilk = HallFull & {silk: SilkGeo; page: PageGeo};

const HEAD = `#version 300 es
precision highp float;
precision highp int;
`;
/** one silk segment per instance, everything decided in the vertex shader (ov9.silk's visibility: z, frame margin, depth at the point) */
const SEG_VS = HEAD + `
uniform sampler2D uPts, uG; uniform vec3 uCamPos, uCamF, uCamR, uCamU; uniform float uFoc, uSigM, uHw; uniform vec2 uRes; uniform int uMode2D;
out vec4 vSeg; out float vB;
const vec2 Q[6] = vec2[6](vec2(0, 0), vec2(1, 0), vec2(1, 1), vec2(0, 0), vec2(1, 1), vec2(0, 1));
bool proj(vec3 P, out vec2 s, out float d) {
  vec3 dv = P - uCamPos; float z = dot(dv, uCamF); d = length(dv);
  float zz = abs(z) < 1e-6 ? 1e-6 : z;
  s = vec2(uRes.x * 0.5 + uFoc * dot(dv, uCamR) / zz, uRes.y * 0.5 - uFoc * dot(dv, uCamU) / zz);
  bool ok = z > 0.1 && s.x >= -50.0 && s.x < uRes.x + 50.0 && s.y >= -50.0 && s.y < uRes.y + 50.0;
  ivec2 pi = ivec2(clamp(roundEven(s.x), 0.0, uRes.x - 1.0), clamp(roundEven(s.y), 0.0, uRes.y - 1.0));
  float Tc = texelFetch(uG, ivec2(pi.x, int(uRes.y) - 1 - pi.y), 0).x; Tc = Tc < 1e29 ? Tc : 80.0;
  return ok && Tc > d - 0.08;
}
void main() {
  int j = gl_InstanceID;
  vec4 A = texelFetch(uPts, ivec2(j, 0), 0), B = texelFetch(uPts, ivec2(j + 1, 0), 0);
  vec2 a, b; float da, db; bool okA, okB;
  if (uMode2D == 1) { a = A.xy; b = B.xy; okA = A.z > 0.1; okB = B.z > 0.1; da = 0.0; }   // points already on the screen (seen through the window)
  else { okA = proj(A.xyz, a, da); okB = proj(B.xyz, b, db); }
  if (!(okA && okB)) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); vSeg = vec4(0.0); vB = 0.0; return; }
  vB = uMode2D == 1 ? A.w : exp(-uSigM * da * 0.8) * A.w; vSeg = vec4(a, b);
  vec2 lo = floor(min(a, b) - uHw - 2.0), hi = ceil(max(a, b) + uHw + 2.0);
  vec2 p = mix(lo, hi, Q[gl_VertexID]);
  gl_Position = vec4(p.x / uRes.x * 2.0 - 1.0, 1.0 - p.y / uRes.y * 2.0, 0.0, 1.0);
}`;
const SEG_FS = HEAD + `
uniform vec2 uRes; uniform float uHw;
in vec4 vSeg; in float vB; out vec4 o;
void main() {
  vec2 c = vec2(gl_FragCoord.x, uRes.y - gl_FragCoord.y);          // pixel centre (x + 0.5, y + 0.5)
  vec2 a = vSeg.xy, d = vSeg.zw - vSeg.xy; float L2 = dot(d, d);
  float t = clamp(dot(c - a, d) / max(L2, 1e-12), 0.0, 1.0);
  float cov = clamp(uHw + 0.5 - length(c - (a + t * d)), 0.0, 1.0) * vB;
  o = vec4(cov, 0.0, 0.0, 0.0);
}`;
/** cv2.GaussianBlur along one axis (reflect-101), the weights normalised as getGaussianKernel does */
const BLUR_FS = HEAD + `
uniform sampler2D uSrc; uniform ivec2 uDir; uniform int uR; uniform float uSig;
out vec4 o;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy), n = textureSize(uSrc, 0);
  float s = 0.0, ws = 0.0;
  for (int k = -uR; k <= uR; k++) {
    float w = exp(-float(k * k) / (2.0 * uSig * uSig)); ws += w;
    ivec2 q = p + uDir * k;
    if (q.x < 0) q.x = -q.x; if (q.y < 0) q.y = -q.y;
    if (q.x >= n.x) q.x = 2 * n.x - 2 - q.x; if (q.y >= n.y) q.y = 2 * n.y - 2 - q.y;
    s += w * texelFetch(uSrc, clamp(q, ivec2(0), n - 1), 0).r;
  }
  o = vec4(s / ws, 0.0, 0.0, 0.0);
}`;
/** 4 x 4 supersampled polygon (even-odd) or closed outline of a width */
const POLY_FS = HEAD + `
uniform vec2 uP[8]; uniform int uN, uMode; uniform float uWidth; uniform vec2 uRes;
out vec4 o;
float segd(vec2 s, vec2 a, vec2 b) { vec2 d = b - a; float t = clamp(dot(s - a, d) / max(dot(d, d), 1e-12), 0.0, 1.0); return length(s - (a + t * d)); }
void main() {
  vec2 px = vec2(gl_FragCoord.x - 0.5, uRes.y - gl_FragCoord.y - 0.5);
  float cnt = 0.0;
  for (int iy = 0; iy < 4; iy++) for (int ix = 0; ix < 4; ix++) {
    vec2 s = px + vec2((float(ix) + 0.5) / 4.0, (float(iy) + 0.5) / 4.0);
    bool ins = false; float dm = 1e9;
    for (int i = 0; i < 8; i++) {
      if (i >= uN) break;
      vec2 a = uP[i], b = uP[i + 1 < uN ? i + 1 : 0];
      if (uMode == 0) { if ((a.y > s.y) != (b.y > s.y) && s.x < (b.x - a.x) * (s.y - a.y) / (b.y - a.y) + a.x) ins = !ins; }
      else dm = min(dm, segd(s, a, b));
    }
    if (uMode == 0 ? ins : dm <= uWidth * 0.5) cnt += 1.0;
  }
  o = vec4(cnt / 16.0, 0.0, 0.0, 0.0);
}`;
/** additive composites of the blurred masks: 0 silk (col (m 0.5 + blur 0.25)), 1 ribbon, 2 ghost, 3 cone */
const COMP_FS = HEAD + `
uniform sampler2D uM, uB, uNZ; uniform int uKind; uniform vec3 uCol; uniform float uK, uWestX, uQ0X; uniform vec2 uRes;
out vec4 o;
float nzAt(vec2 img) {                                // cv2.resize(tile, (W, H)) INTER_LINEAR, channel 3 = the ribbon's streaks
  ivec2 sz = textureSize(uNZ, 0);
  vec2 s = (img + 0.5) * vec2(sz) / uRes - 0.5; vec2 a = floor(s), f = s - a;
  ivec2 p0 = clamp(ivec2(a), ivec2(0), sz - 1), p1 = clamp(ivec2(a) + 1, ivec2(0), sz - 1);
  return mix(mix(texelFetch(uNZ, p0, 0).b, texelFetch(uNZ, ivec2(p1.x, p0.y), 0).b, f.x), mix(texelFetch(uNZ, ivec2(p0.x, p1.y), 0).b, texelFetch(uNZ, p1, 0).b, f.x), f.y);
}
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  float m = texelFetch(uM, p, 0).r, b = texelFetch(uB, p, 0).r;
  vec3 c;
  if (uKind == 0) c = uCol * (m * 0.5 + b * 0.25);
  else if (uKind == 1) {
    float xx = gl_FragCoord.x - 0.5, yy = uRes.y - gl_FragCoord.y - 0.5;
    float gx = clamp((xx - uWestX) / max(uQ0X - uWestX, 1.0), 0.0, 1.0), st = clamp(0.6 + 0.6 * nzAt(vec2(xx, yy)), 0.0, 1.5);
    c = uCol * (b * (1.0 - 0.65 * gx) * st * uK);
  } else if (uKind == 2) c = uCol * ((m * 0.12 + b * 0.03) * uK);
  else c = uCol * (b * uK);
  o = vec4(c, 0.0);
}`;
/** core.add_star_sprite: white core, core x 2.5, halo, halo x 3 (each in add_gauss's own window), 4 spikes in the window of 304 px */
const STAR_VS = HEAD + `
uniform vec4 uBox; uniform vec2 uRes; uniform int uTest; uniform vec3 uTP;
uniform sampler2D uG; uniform vec3 uCamPos, uCamF, uCamR, uCamU; uniform float uFoc;
const vec2 Q[6] = vec2[6](vec2(0, 0), vec2(1, 0), vec2(1, 1), vec2(0, 0), vec2(1, 1), vec2(0, 1));
void main() {
  if (uTest == 1) {                               // a glint: only where its silk point is visible (ov9.silk's test)
    vec3 dv = uTP - uCamPos; float z = dot(dv, uCamF), d = length(dv), zz = abs(z) < 1e-6 ? 1e-6 : z;
    vec2 s = vec2(uRes.x * 0.5 + uFoc * dot(dv, uCamR) / zz, uRes.y * 0.5 - uFoc * dot(dv, uCamU) / zz);
    ivec2 pi = ivec2(clamp(roundEven(s.x), 0.0, uRes.x - 1.0), clamp(roundEven(s.y), 0.0, uRes.y - 1.0));
    float Tc = texelFetch(uG, ivec2(pi.x, int(uRes.y) - 1 - pi.y), 0).x; Tc = Tc < 1e29 ? Tc : 80.0;
    if (!(z > 0.1 && s.x >= -50.0 && s.x < uRes.x + 50.0 && s.y >= -50.0 && s.y < uRes.y + 50.0 && Tc > d - 0.08)) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
  }
  vec2 p = mix(uBox.xy, uBox.zw, Q[gl_VertexID]); gl_Position = vec4(p.x / uRes.x * 2.0 - 1.0, 1.0 - p.y / uRes.y * 2.0, 0.0, 1.0);
}`;
const STAR_FS = HEAD + `
uniform vec2 uRes, uC; uniform vec3 uCol; uniform float uAmp, uCore, uHalo, uSpk, uSpkL; uniform int uMode;
out vec4 o;
float g(float xx, float yy, float sig) {          // add_gauss's window: r = int(4 sig + 2), [int(c - r), int(c + r + 1))
  float r = float(int(sig * 4.0 + 2.0));
  float x0 = max(0.0, float(int(uC.x - r))), x1 = min(uRes.x, float(int(uC.x + r + 1.0))), y0 = max(0.0, float(int(uC.y - r))), y1 = min(uRes.y, float(int(uC.y + r + 1.0)));
  if (xx < x0 || xx >= x1 || yy < y0 || yy >= y1) return 0.0;
  return exp(-((xx + 0.5 - uC.x) * (xx + 0.5 - uC.x) + (yy + 0.5 - uC.y) * (yy + 0.5 - uC.y)) / (2.0 * sig * sig));
}
void main() {
  float xx = gl_FragCoord.x - 0.5, yy = uRes.y - gl_FragCoord.y - 0.5;
  if (uMode == 1) { o = vec4(uCol * (g(xx, yy, uHalo) * uAmp), 0.0); return; }          // a plain add_gauss (sigma uHalo)
  vec3 c = vec3(1.0) * (g(xx, yy, uCore) * uAmp * 6.0) + uCol * (g(xx, yy, uCore * 2.5) * uAmp * 1.5 + g(xx, yy, uHalo) * uAmp * 0.12 + g(xx, yy, uHalo * 3.0) * uAmp * 0.02);
  if (uSpk > 0.0) {
    float R = float(int(max(uSpkL, 300.0) + 4.0));
    float x0 = max(0.0, float(int(uC.x - R))), x1 = min(uRes.x, float(int(uC.x + R + 1.0))), y0 = max(0.0, float(int(uC.y - R))), y1 = min(uRes.y, float(int(uC.y + R + 1.0)));
    if (xx >= x0 && xx < x1 && yy >= y0 && yy < y1) {
      float dx = xx + 0.5 - uC.x, dy = yy + 0.5 - uC.y, acc = 0.0;
      for (int i = 0; i < 4; i++) {
        float a = float(i) * (2.0 * 3.141592653589793 / 4.0), ux = cos(a), uy = sin(a);
        float along = dx * ux + dy * uy, perp = -dx * uy + dy * ux;
        if (along > 0.0) acc += exp(-along / (uSpkL * 0.33)) * exp(-perp * perp / (2.0 * 0.9 * 0.9)) * uSpk;
      }
      c += uCol * acc;
    }
  }
  o = vec4(c, 0.0);
}`;
/** the page: perspective (screen pixel centre -> page texel, bilinear, zero outside), depth tested at its centre, water + fog at its distance */
const PAGE_FS = HEAD + `
uniform sampler2D uCA, uEM, uG, uFrox; uniform mat3 uMi; uniform vec2 uRes; uniform float uD, uFade; uniform vec3 uTm;
uniform ivec2 uG2; uniform int uNk; uniform float uTmax;
uniform vec4 uSweep, uBlock;   // r32 reads (S9): the lantern's band (y, half, amp, block lit) and the answer block (y0, y1, x0, x1) in page px
out vec4 o;
float edge(int k) { return uTmax * pow(float(k) / float(uNk), 1.7); }
vec3 slice(int k, vec2 s) {
  vec2 a = floor(s); vec2 f = s - a;
  ivec2 p0 = clamp(ivec2(a), ivec2(0), uG2 - 1), p1 = clamp(ivec2(a) + 1, ivec2(0), uG2 - 1);
  int b = k * uG2.y;
  vec3 c00 = texelFetch(uFrox, ivec2(p0.x, b + uG2.y - 1 - p0.y), 0).rgb, c10 = texelFetch(uFrox, ivec2(p1.x, b + uG2.y - 1 - p0.y), 0).rgb;
  vec3 c01 = texelFetch(uFrox, ivec2(p0.x, b + uG2.y - 1 - p1.y), 0).rgb, c11 = texelFetch(uFrox, ivec2(p1.x, b + uG2.y - 1 - p1.y), 0).rgb;
  return mix(mix(c00, c10, f.x), mix(c01, c11, f.x), f.y);
}
vec4 bil0(sampler2D t, vec2 uv) {
  ivec2 sz = textureSize(t, 0); vec2 a = floor(uv), f = uv - a; ivec2 i0 = ivec2(a);
  vec4 s = vec4(0.0);
  for (int k = 0; k < 4; k++) {
    ivec2 q = i0 + ivec2(k & 1, k >> 1);
    float w = ((k & 1) == 1 ? f.x : 1.0 - f.x) * ((k >> 1) == 1 ? f.y : 1.0 - f.y);
    if (q.x >= 0 && q.x < sz.x && q.y >= 0 && q.y < sz.y) s += texelFetch(t, q, 0) * w;
  }
  return s;
}
void main() {
  float xx = gl_FragCoord.x - 0.5, yy = uRes.y - gl_FragCoord.y - 0.5;
  vec3 q = uMi * vec3(xx + 0.5, yy + 0.5, 1.0);
  vec2 uv = vec2(q.x / q.z - 0.5, q.y / q.z - 0.5);
  vec4 ca = bil0(uCA, uv); vec3 em = bil0(uEM, uv).rgb;
  float Tc = texelFetch(uG, ivec2(gl_FragCoord.xy), 0).x; Tc = Tc < 1e29 ? Tc : 80.0;
  float vis = Tc > uD - 0.05 ? uFade : 0.0;
  float d = clamp(uD, 0.0, edge(uNk)); int i = uNk + 1;
  for (int j = 0; j <= 64; j++) { if (j > uNk) break; if (edge(j) >= d) { i = j; break; } }
  int k = clamp(i - 1, 0, uNk - 1); float w = (d - edge(k)) / max(edge(k + 1) - edge(k), 1e-6);
  vec2 s = vec2((xx + 0.5) * float(uG2.x) / uRes.x - 0.5, (yy + 0.5) * float(uG2.y) / uRes.y - 0.5);
  vec3 fog = slice(k, s) * (1.0 - w) + slice(k + 1, s) * w;
  if (uSweep.z > 0.0 || uSweep.w > 0.0) {         // (off: the exported sum, untouched)
    float band = uSweep.z * exp(-pow((uv.y - uSweep.x) / uSweep.y, 2.0));
    float blk = uSweep.w * smoothstep(uBlock.x - 12.0, uBlock.x + 12.0, uv.y) * (1.0 - smoothstep(uBlock.y - 12.0, uBlock.y + 12.0, uv.y))
              * smoothstep(uBlock.z - 20.0, uBlock.z + 20.0, uv.x) * (1.0 - smoothstep(uBlock.w - 20.0, uBlock.w + 20.0, uv.x));
    vec3 base = (ca.rgb * uTm + fog * ca.a * 0.6) * (1.0 + 0.9 * band + 0.55 * blk) + vec3(1.0, 0.82, 0.55) * ca.a * (0.10 * band + 0.06 * blk);
    o = vec4(base * vis + em * (1.0 + 1.2 * blk) * vis, ca.a * vis);
  } else o = vec4((ca.rgb * uTm + fog * ca.a * 0.6) * vis + em * vis, ca.a * vis);
}`;

// ---------------------------------------------------------------- the curves (final30_under.catmull_n / resample, numpy's arithmetic)
const linspace = (a: number, b: number, n: number, endpoint = true) => {
  const div = endpoint ? n - 1 : n, step = (b - a) / div, y = new Array<number>(n);
  for (let i = 0; i < n; i++) y[i] = i * step + a;
  if (endpoint && n > 1) y[n - 1] = b;
  return y;
};
function catmull(P: V[], n: number): V[] {
  const E = [P[0].map((v, k) => 2 * v - P[1][k]), ...P, P[P.length - 1].map((v, k) => 2 * v - P[P.length - 2][k])];
  const segs = E.length - 3, out: V[] = [];
  for (let i = 0; i < segs; i++) {
    const [p0, p1, p2, p3] = [E[i], E[i + 1], E[i + 2], E[i + 3]];
    for (const t of linspace(0, 1, Math.max(2, Math.floor(n / segs)), i === segs - 1))
      out.push([0, 1, 2].map((k) => 0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t ** 2 + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t ** 3)));
  }
  return out;
}
function resample(P: V[], n: number): [V[], number] {
  const L = [0];
  for (let i = 1; i < P.length; i++) { const dx = P[i][0] - P[i - 1][0], dy = P[i][1] - P[i - 1][1], dz = P[i][2] - P[i - 1][2]; L.push(L[i - 1] + Math.sqrt(dx * dx + dy * dy + dz * dz)); }
  const s = linspace(0, L[L.length - 1], n), out: V[] = [];
  let j = 0;
  for (const x of s) {
    while (j < L.length - 2 && L[j + 1] <= x) j++;                  // np.interp: xp[j] <= x < xp[j + 1]
    if (x >= L[L.length - 1]) { out.push(P[P.length - 1].slice()); continue; }
    out.push([0, 1, 2].map((k) => { const sl = (P[j + 1][k] - P[j][k]) / (L[j + 1] - L[j]); return sl * (x - L[j]) + P[j][k]; }));
  }
  return [out, L[L.length - 1]];
}
const roundHE = (x: number) => { const r = Math.round(x); return Math.abs(x % 1) === 0.5 && r % 2 !== 0 ? r - 1 : r; };   // Python round()

export class UnderFx3 {
  /** r32 reads (S9): the lantern sweeps the page (src/ch2r32/reads.ts s9Sweep); unset = as exported */
  s9: ((t: number) => [number, number, number, number]) | null = null;
  gl: GL; D: HallSilk; tex: Record<string, WebGLTexture>;
  pSegs: Prog; pBlur: Prog; pPoly: Prog; pComp: Prog; pStar: Prog; pPage: Prog; vao: WebGLVertexArrayObject;
  M: {tex: WebGLTexture; fb: WebGLFramebuffer}[] = []; W = 0; H = 0; pts: WebGLTexture;
  constructor(gl: GL, D: HallSilk, tex: Record<string, WebGLTexture>) {
    this.gl = gl; this.D = D; this.tex = tex;
    this.pSegs = program(gl, SEG_VS, SEG_FS, 'under silk'); this.pBlur = program(gl, VS_FULL, BLUR_FS, 'under mask blur');
    this.pPoly = program(gl, VS_FULL, POLY_FS, 'under poly'); this.pComp = program(gl, VS_FULL, COMP_FS, 'under comp');
    this.pStar = program(gl, STAR_VS, STAR_FS, 'under star'); this.pPage = program(gl, VS_FULL, PAGE_FS, 'under page');
    this.vao = gl.createVertexArray()!;
    this.pts = gl.createTexture()!; gl.bindTexture(gl.TEXTURE_2D, this.pts);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, D.silk.N, 1);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  }
  /** four full-frame R32F masks: 0 the drawn mask, 1 blur scratch, 2 / 3 blurred results */
  private ensure(W: number, H: number) {
    if (this.W === W && this.H === H) return;
    const gl = this.gl; this.W = W; this.H = H; this.M = [];
    for (let i = 0; i < 4; i++) {
      const tex = gl.createTexture()!; gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.texStorage2D(gl.TEXTURE_2D, 1, gl.R32F, W, H);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
      const fb = gl.createFramebuffer()!; gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
      this.M.push({tex, fb});
    }
  }
  private useM(i: number) { const gl = this.gl; gl.bindFramebuffer(gl.FRAMEBUFFER, this.M[i].fb); gl.viewport(0, 0, this.W, this.H); }
  private clearM(i: number) { const gl = this.gl; this.useM(i); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); }
  private full(p: Prog) { const gl = this.gl; gl.useProgram(p.p); gl.bindVertexArray(this.vao); return p; }
  /** mask 0 -> blurred into dst (2 or 3) */
  private blur(dst: number, sig: number) {
    const gl = this.gl, R = cvRadius(sig);
    for (const [src, to, dir] of [[0, 1, [1, 0]], [1, dst, [0, 1]]] as [number, number, number[]][]) {
      this.useM(to); const p = this.full(this.pBlur);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.M[src].tex); gl.uniform1i(p.u('uSrc'), 0);
      gl.uniform2i(p.u('uDir'), dir[0], dir[1]); gl.uniform1i(p.u('uR'), R); gl.uniform1f(p.u('uSig'), sig);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
  }
  private poly(P: V[], mode: number, width = 0) {
    const gl = this.gl; this.clearM(0);
    const xs = P.map((q) => q[0]), ys = P.map((q) => q[1]), pad = mode === 0 ? 1 : width + 1;
    const x0 = Math.max(0, Math.floor(Math.min(...xs) - pad)), x1 = Math.min(this.W, Math.ceil(Math.max(...xs) + pad));
    const y0 = Math.max(0, Math.floor(Math.min(...ys) - pad)), y1 = Math.min(this.H, Math.ceil(Math.max(...ys) + pad));
    if (x0 >= x1 || y0 >= y1) return;
    const p = this.full(this.pPoly);
    gl.uniform2fv(p.u('uP'), P.flatMap((q) => [q[0], q[1]]).concat(Array(16).fill(0)).slice(0, 16)); gl.uniform1i(p.u('uN'), P.length);
    gl.uniform1i(p.u('uMode'), mode); gl.uniform1f(p.u('uWidth'), width); gl.uniform2f(p.u('uRes'), this.W, this.H);
    gl.enable(gl.SCISSOR_TEST); gl.scissor(x0, this.H - y1, x1 - x0, y1 - y0); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.disable(gl.SCISSOR_TEST);
  }
  private comp(out: Target, kind: number, col: V, k: number, mi: number, bi: number, westX = 0, q0X = 0) {
    const gl = this.gl; bindTarget(gl, out); const p = this.full(this.pComp);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.M[mi].tex); gl.uniform1i(p.u('uM'), 0);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, this.M[bi].tex); gl.uniform1i(p.u('uB'), 1);
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, this.tex.silt_nz); gl.uniform1i(p.u('uNZ'), 2);
    gl.uniform1i(p.u('uKind'), kind); gl.uniform3fv(p.u('uCol'), col); gl.uniform1f(p.u('uK'), k); gl.uniform1f(p.u('uWestX'), westX); gl.uniform1f(p.u('uQ0X'), q0X);
    gl.uniform2f(p.u('uRes'), out.w, out.h);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.disable(gl.BLEND);
  }
  /** core.add_star_sprite at screen (cx, cy) (mode 1: a plain add_gauss of sigma halo); test: draw only if that silk point is visible */
  star(out: Target, cx: number, cy: number, col: V, amp: number, core: number, halo: number, spikes: number, spikeLen: number,
    test: {c: CamU; g0: WebGLTexture; P: V} | null = null, mode = 0) {
    if (amp <= 0) return;
    const gl = this.gl, {w: W, h: H} = out;
    const R = (mode === 1 ? Math.trunc(halo * 4 + 2) : Math.max(Math.trunc(Math.max(spikeLen, 300) + 4), Math.trunc(halo * 3 * 4 + 2))) + 2;
    const x0 = Math.max(0, Math.floor(cx - R)), x1 = Math.min(W, Math.ceil(cx + R + 1)), y0 = Math.max(0, Math.floor(cy - R)), y1 = Math.min(H, Math.ceil(cy + R + 1));
    if (x0 >= x1 || y0 >= y1) return;
    bindTarget(gl, out); gl.useProgram(this.pStar.p); gl.bindVertexArray(this.vao); const p = this.pStar;
    gl.uniform4f(p.u('uBox'), x0, y0, x1, y1); gl.uniform2f(p.u('uRes'), W, H); gl.uniform2f(p.u('uC'), cx, cy); gl.uniform3fv(p.u('uCol'), col);
    gl.uniform1f(p.u('uAmp'), amp); gl.uniform1f(p.u('uCore'), core); gl.uniform1f(p.u('uHalo'), halo); gl.uniform1f(p.u('uSpk'), spikes); gl.uniform1f(p.u('uSpkL'), spikeLen);
    gl.uniform1i(p.u('uMode'), mode); gl.uniform1i(p.u('uTest'), test ? 1 : 0);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.pts); gl.uniform1i(p.u('uG'), 0);     // a float texture on the unit even when unused
    if (test) {
      gl.uniform3fv(p.u('uTP'), test.P); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, test.g0); gl.uniform1i(p.u('uG'), 0);
      gl.uniform3fv(p.u('uCamPos'), test.c.pos); gl.uniform3fv(p.u('uCamF'), test.c.f); gl.uniform3fv(p.u('uCamR'), test.c.r); gl.uniform3fv(p.u('uCamU'), test.c.u); gl.uniform1f(p.u('uFoc'), test.c.F);
    }
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.drawArrays(gl.TRIANGLES, 0, 6); gl.disable(gl.BLEND);
  }
  private P2(c: CamU, P: V, W: number, H: number) {
    const d = [P[0] - c.pos[0], P[1] - c.pos[1], P[2] - c.pos[2]];
    let z = d[0] * c.f[0] + d[1] * c.f[1] + d[2] * c.f[2]; if (Math.abs(z) < 1e-6) z = 1e-6;
    return [W / 2 + (c.F * (d[0] * c.r[0] + d[1] * c.r[1] + d[2] * c.r[2])) / z, H / 2 - (c.F * (d[0] * c.u[0] + d[1] * c.u[1] + d[2] * c.u[2])) / z];
  }
  /** final30_under.page_quad */
  pageQuad(t: number): [V[], number, number] {
    const G = this.D.page, u = this.D.face.u, [T0, T1, F0, F1] = G.T, e = sstep(T0, T1, t);
    const Q = G.s0.map((s, k) => [0, 1, 2].map((i) => s[i] * (1 - e) + G.PC3[k][i] * e + u[i] * (0.10 * Math.sin(Math.PI * e))));
    return [Q, e, sstep(T0, T0 + 0.1, t) * (1 - sstep(F0, F1, t))];
  }
  /** final30_under.quad_h: page px -> screen */
  private quadH(q: V[], PW: number, PH: number) {
    const [[x0, y0], [x1, y1], [x2, y2], [x3, y3]] = q;
    const dx1 = x1 - x2, dx2 = x3 - x2, dx3 = x0 - x1 + x2 - x3, dy1 = y1 - y2, dy2 = y3 - y2, dy3 = y0 - y1 + y2 - y3;
    const den = dx1 * dy2 - dx2 * dy1, g = (dx3 * dy2 - dx2 * dy3) / den, h = (dx1 * dy3 - dx3 * dy1) / den;
    return [[(x1 - x0 + g * x1) / PW, (x3 - x0 + h * x3) / PH, x0], [(y1 - y0 + g * y1) / PW, (y3 - y0 + h * y3) / PH, y0], [g / PW, h / PH, 1.0]];
  }
  /** the page and its light (before the lantern) */
  page(out: Target, c: CamU, t: number, lantP: V, g0: WebGLTexture, frox: WebGLTexture, W2: number, H2: number, nk = 24, tmax = 48) {
    const [Q, , fade] = this.pageQuad(t);
    if (fade <= 0.002) return;
    const gl = this.gl, {w: W, h: H} = out, k = W / 1920, G = this.D.page, K = this.D.consts;
    this.ensure(W, H);
    const quad = Q.map((p) => this.P2(c, p, W, H)), west = this.P2(c, G.west, W, H), hq = G.hq.map((p) => this.P2(c, p, W, H));
    const fr = sstep(53.4, 53.8, t) * fade;
    if (fr > 0.002) {
      this.poly([hq[0], hq[1], quad[0], quad[3], hq[2], hq[3]], 0); this.blur(2, 12 * k + 1);
      this.comp(out, 1, K.WARM, 0.22 * fr, 2, 2, west[0], quad[0][0]);
      for (const tt of [0.30, 0.55, 0.78]) {
        const qd = hq.map((h, i) => [h[0] * (1 - tt) + quad[i][0] * tt, h[1] * (1 - tt) + quad[i][1] * tt]);
        this.poly(qd, 1, Math.max(1.0, 1.2 * k)); this.blur(2, 0.8 * k + 0.3);
        this.poly(qd, 0); this.blur(3, 1.5 * k + 0.5);
        this.comp(out, 2, hexlin('#F2E2C2'), (0.4 + 0.6 * tt) * fr, 2, 3);
      }
    }
    const fw = sstep(53.3, 53.6, t) * (1 - sstep(56.3, 56.8, t));
    if (fw > 0.002) {
      this.star(out, west[0], west[1], hexlin('#FFD9A0'), 0.7 * fw, 3.0 * k + 0.5, 34 * k, 0.15, 50 * k);
      this.star(out, west[0], west[1], K.WARM, 0.05 * fw, 0, 90 * k, 0, 0, null, 1);
    }
    const Hp = this.quadH(quad, G.W, G.H);
    const fc = sstep(53.7, 54.0, t) * fade;
    if (fc > 0.002) {
      const lc = this.P2(c, lantP, W, H), hp = (x: number, y: number) => { const v = [0, 1, 2].map((i) => Hp[i][0] * x + Hp[i][1] * y + Hp[i][2]); return [v[0] / v[2], v[1] / v[2]]; };
      const sw = this.s9 ? this.s9(t) : null, c0 = G.cone ?? [[40, 340], [720, 400]];
      const [ca, cb] = sw && sw[2] > 0.02 ? [[40, sw[0] - 45], [760, sw[0] + 55]] : c0, hA = hp(ca[0], ca[1]), hB = hp(cb[0], cb[1]);   // r31: the answer page's lines (hall.json page.cone); r32 reads: it sweeps down first
      this.poly([[lc[0] - 20 * k, lc[1] + 20 * k], [lc[0] + 30 * k, lc[1] - 10 * k], [hB[0], hB[1] - 40 * k], [hB[0], hB[1] + 60 * k], [hA[0], hA[1] + 60 * k]], 0);
      this.blur(2, 22 * k + 1); this.comp(out, 3, hexlin('#FFD58E'), 0.045 * fc * (sw ? 1 + 1.2 * sw[3] + 1.5 * sw[2] : 1), 2, 2);
    }
    // the page
    const xs = quad.map((q) => q[0]), ys = quad.map((q) => q[1]);
    const x0 = Math.max(0, Math.floor(Math.min(...xs) - 2)), x1 = Math.min(W, Math.ceil(Math.max(...xs) + 2)), y0 = Math.max(0, Math.floor(Math.min(...ys) - 2)), y1 = Math.min(H, Math.ceil(Math.max(...ys) + 2));
    if (x0 >= x1 || y0 >= y1) return;
    const a = Hp, det = a[0][0] * (a[1][1] * a[2][2] - a[1][2] * a[2][1]) - a[0][1] * (a[1][0] * a[2][2] - a[1][2] * a[2][0]) + a[0][2] * (a[1][0] * a[2][1] - a[1][1] * a[2][0]);
    const Mi = [[(a[1][1] * a[2][2] - a[1][2] * a[2][1]) / det, (a[0][2] * a[2][1] - a[0][1] * a[2][2]) / det, (a[0][1] * a[1][2] - a[0][2] * a[1][1]) / det],
      [(a[1][2] * a[2][0] - a[1][0] * a[2][2]) / det, (a[0][0] * a[2][2] - a[0][2] * a[2][0]) / det, (a[0][2] * a[1][0] - a[0][0] * a[1][2]) / det],
      [(a[1][0] * a[2][1] - a[1][1] * a[2][0]) / det, (a[0][1] * a[2][0] - a[0][0] * a[2][1]) / det, (a[0][0] * a[1][1] - a[0][1] * a[1][0]) / det]];
    const cen = [0, 1, 2].map((i) => (Q[0][i] + Q[1][i] + Q[2][i] + Q[3][i]) / 4), dpage = Math.hypot(cen[0] - c.pos[0], cen[1] - c.pos[1], cen[2] - c.pos[2]);
    bindTarget(gl, out); const p = this.full(this.pPage);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.tex.page_ca); gl.uniform1i(p.u('uCA'), 0);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, this.tex.page_em); gl.uniform1i(p.u('uEM'), 1);
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, g0); gl.uniform1i(p.u('uG'), 2);
    gl.activeTexture(gl.TEXTURE3); gl.bindTexture(gl.TEXTURE_2D, frox); gl.uniform1i(p.u('uFrox'), 3);
    gl.uniformMatrix3fv(p.u('uMi'), false, [Mi[0][0], Mi[1][0], Mi[2][0], Mi[0][1], Mi[1][1], Mi[2][1], Mi[0][2], Mi[1][2], Mi[2][2]]);
    gl.uniform2f(p.u('uRes'), W, H); gl.uniform1f(p.u('uD'), dpage); gl.uniform1f(p.u('uFade'), fade); gl.uniform3fv(p.u('uTm'), K.SIG_T.map((s) => Math.exp(-s * dpage)));
    gl.uniform2i(p.u('uG2'), W2, H2); gl.uniform1i(p.u('uNk'), nk); gl.uniform1f(p.u('uTmax'), tmax);
    const swp = this.s9 ? this.s9(t) : [0, 1, 0, 0], B9 = [300, 505, 45, 830];
    gl.uniform4f(p.u('uSweep'), swp[0], swp[1], swp[2], swp[3]); gl.uniform4f(p.u('uBlock'), B9[0], B9[1], B9[2], B9[3]);
    gl.enable(gl.SCISSOR_TEST); gl.scissor(x0, H - y1, x1 - x0, y1 - y0);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.disable(gl.BLEND); gl.disable(gl.SCISSOR_TEST);
  }
  /** one silk: points (N x 3) with brightness b (x col), line width w; returns the screen points (for the sprites) */
  /** final30_under.silk2d_draw: screen points (x, y, lens z), one brightness, no depth test */
  silk2d(out: Target, S: V[], b: number, col: V, w: number) { this.silk(out, null, null, S, Array(S.length).fill(b), col, w, true); }
  silk(out: Target, c: CamU | null, g0: WebGLTexture | null, P: V[], b: number[], col: V, w: number, two = false) {
    const gl = this.gl, {w: W, h: H} = out, N = P.length, sc = W / 1920, K = this.D.consts;
    const buf = new Float32Array(4 * N); P.forEach((q, i) => buf.set([q[0], q[1], q[2], b[i]], 4 * i));
    gl.bindTexture(gl.TEXTURE_2D, this.pts); gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, N, 1, gl.RGBA, gl.FLOAT, buf);
    this.clearM(0);
    const p = this.pSegs; gl.useProgram(p.p); gl.bindVertexArray(this.vao);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.pts); gl.uniform1i(p.u('uPts'), 0);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, g0 ?? this.pts); gl.uniform1i(p.u('uG'), 1); gl.uniform1i(p.u('uMode2D'), two ? 1 : 0);
    if (c) { gl.uniform3fv(p.u('uCamPos'), c.pos); gl.uniform3fv(p.u('uCamF'), c.f); gl.uniform3fv(p.u('uCamR'), c.r); gl.uniform3fv(p.u('uCamU'), c.u); gl.uniform1f(p.u('uFoc'), c.F); } gl.uniform1f(p.u('uSigM'), (K.SIG_T[0] + K.SIG_T[1] + K.SIG_T[2]) / 3); gl.uniform1f(p.u('uHw'), (w * sc) / 2);
    gl.uniform2f(p.u('uRes'), W, H);
    gl.enable(gl.BLEND); gl.blendEquation(gl.MAX); gl.blendFunc(gl.ONE, gl.ONE);
    gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, N - 1);
    gl.blendEquation(gl.FUNC_ADD); gl.disable(gl.BLEND);
    this.blur(2, 3 * sc + 0.5);
    this.comp(out, 0, col, 1, 0, 2);
  }
  /** the silver silk then the gold, with their glints and stars (final30_under.silks_draw) */
  silks(out: Target, c: CamU, t: number, g0: WebGLTexture) {
    const D = this.D, S = D.silk, N = S.N, {w: W, h: H} = out, k = W / 1920, K = D.consts;
    this.ensure(W, H);
    const s = linspace(0, 1, N), att = (P: V) => Math.exp(-((K.SIG_T[0] + K.SIG_T[1] + K.SIG_T[2]) / 3) * Math.hypot(P[0] - c.pos[0], P[1] - c.pos[1], P[2] - c.pos[2]) * 0.8);
    const SV = S.SILVER, GD = S.GOLD, mul = (v: V, m: number) => v.map((x) => x * m);
    // silver_look
    const a2 = sstep(52.95, 53.5, t), key = (v0: number, v1: number) => { const w = sstep(51.0, 52.9, t); return t <= 51.0 ? v0 : t >= 52.9 ? v1 : v0 * (1 - w) + v1 * w; };
    const head = Math.pow(Math.min(Math.max((t - S.T0) / S.D, 0), 1), S.P), flash = t >= S.T0 ? 1 - sstep(S.T0 + S.D, S.T0 + S.D + 0.15, t) : 0;
    for (const sv of S.silver) {
      let b: number[], w: number;
      if (!sv.hot) { b = Array(N).fill(key(0.126, 0.096)); w = key(0.9, 0.8); }
      else {
        const amp = key(0.32, 0.24) + 1.02 * a2; w = 0.9 + 0.1 * a2;
        b = s.map((x) => { const d = x - head; return amp + flash * 1.4 * (1.8 * Math.exp(-((d / 0.06) ** 2)) + (d < 0 ? 0.5 * Math.exp(-(((d + 0.10) / 0.10) ** 2)) : 0)); });
      }
      this.silk(out, c, g0, sv.P, b, SV, w);
      if (!sv.hot) continue;
      if (a2 > 0.002) for (const gs of S.silver_glint) {
        const P = sv.P[roundHE(gs * (N - 1))];
        const q = this.P2(c, P, W, H); this.star(out, q[0], q[1], mul(SV, 1.4), 0.27 * att(P) * a2, 0.8 * k + 0.3, 5 * k, 0.15, 14 * k, {c, g0, P});
      }
      if (flash > 0.002) {
        let q = this.P2(c, sv.P[roundHE(head * (N - 1))], W, H);
        this.star(out, q[0], q[1], SV, 0.55 * flash, 1.6 * k + 0.4, 16 * k, 0.35, 40 * k);
        for (const dl of S.silver_tail) {
          if (head - dl < 0) continue;
          q = this.P2(c, sv.P[roundHE((head - dl) * (N - 1))], W, H); this.star(out, q[0], q[1], SV, 0.20 * flash, 0.8 * k + 0.3, 5 * k, 0.15, 12 * k);
        }
      }
    }
    // gold_curves
    const G = D.page, [Q, e, fade] = this.pageQuad(t), rim = Math.min(Math.max((t - 52.9) / 0.4, 0), 1), e3 = sstep(56.0, 56.6, t), u = D.face.u;
    for (const g of S.gold) {
      const pg3 = (x: number, y: number) => { const aa = x / G.W, bb = y / G.H; return [0, 1, 2].map((i) => Q[0][i] * (1 - aa) * (1 - bb) + Q[1][i] * aa * (1 - bb) + Q[2][i] * aa * bb + Q[3][i] * (1 - aa) * bb); };
      const rt = G.route?.[g.tag];                        // r31: plugs into the footnote tag, then round the page's margin (off the text)
      const j = g.j, p0 = g.p0, [px, py] = rt ? rt[0] : G.fn[g.tag];
      const fp = pg3(px, py);
      const pm = [0, 1, 2].map((i) => (p0[i] + fp[i]) / 2 + (i === 1 ? -0.06 : 0) + u[i] * 0.12), top = G.top[j];
      const rise1 = [0, 1, 2].map((i) => fp[i] + (top[i] - fp[i]) * 0.35 + [0.04 * j, 0.05, 0][i]), rise2 = [0, 1, 2].map((i) => fp[i] + (top[i] - fp[i]) * 0.7);
      const A = catmull([p0, pm, fp], N), B = catmull(rt ? [fp, ...rt.slice(1).map(([x, y]) => pg3(x, y)), top] : [fp, rise1, rise2, top], N);
      const [Pii, Ltot] = resample(A.concat(B.slice(1)), N);
      let LA = 0; for (let i = 1; i < A.length; i++) LA += Math.hypot(A[i][0] - A[i - 1][0], A[i][1] - A[i - 1][1], A[i][2] - A[i - 1][2]);
      const sA = LA / Ltot;
      const P = g.Pi.map((q, i) => [0, 1, 2].map((x) => (q[x] * (1 - e) + Pii[i][x] * e) * (1 - e3) + g.Piii[i][x] * e3));
      const hand = 1 - sstep(58.0, 58.2, t);              // r30 续 6: the bead's threads take over (final30_under.gold_curves)
      const b = s.map((x) => (((key(0.22, 0.10) + 0.6 * rim) * (1 - e) + (x < sA ? 1.08 : 1.2 * (j === 2 ? 1.0 : 0.8)) * e) * (1 - e3) + 1.2 * e3) * hand);
      const w = (0.9 * (1 - e) + 1.0 * e) * (1 - e3) + 1.0 * e3;
      this.silk(out, c, g0, P, b, GD, w);
      const ge = e * (1 - e3);
      if (ge > 0.002) {
        for (const gs of S.gold_glint[0]) {
          const Pp = P[roundHE(gs * sA * (N - 1))];
          const q = this.P2(c, Pp, W, H); this.star(out, q[0], q[1], mul(GD, 1.2), 0.27 * att(Pp) * ge, 0.8 * k + 0.3, 5 * k, 0.15, 14 * k, {c, g0, P: Pp});
        }
        for (const gs of S.gold_glint[1]) {
          const Pp = P[roundHE((sA + gs * (1 - sA)) * (N - 1))];
          const q = this.P2(c, Pp, W, H); this.star(out, q[0], q[1], mul(GD, 1.2), 0.30 * (j === 2 ? 1.0 : 0.8) * att(Pp) * ge, 0.8 * k + 0.3, 5 * k, 0.15, 14 * k, {c, g0, P: Pp});
        }
      }
      const gs = e * (1 - sstep(56.8, 57.2, t));
      if (gs > 0.002) { const q = this.P2(c, p0, W, H); this.star(out, q[0], q[1], GD, 0.45 * gs, 1.6 * k + 0.4, 11 * k, 0.2, 18 * k); }
      const gf = e * fade;
      if (gf > 0.002) { const q = this.P2(c, fp, W, H); this.star(out, q[0] + 10 * k, q[1], GD, 0.5 * gf, 1.3 * k + 0.4, 10 * k, 0.3, 24 * k); }
    }
  }
}
