/**
 * 第 30 轮（续）· 成片的星云段（先做 11.0–16.5 s 样片）：把关键帧的画法（ch2_concept/frames.py 的 F1 / F2）搬到 GPU。
 * 定义和标准答案在 ch2_concept/final30_nebula.py（look(t)、ref），这里每一步都照它，能逐像素比：
 *  1. 星系（core.render_galaxy）：89 万颗星、16 万团气、28 万团挡光的尘埃，按深度分 K 层（固定的对数边界），从远到近：
 *     层里的星按快门拉成光迹（streak_samples：尾 → 头 0.7 px 一个点，头重），双线性撒点；气按 σ 的半个八度分组，在降采样的格子上撒点、
 *     高斯模糊、双线性放大（soft_layer）；尘埃同样做成光学厚度 τ；out = out·e^−τ + E·e^−τ/2
 *     投影、分层、分组在 CPU 上算（和 numpy 一样的式子），GPU 只撒点、模糊、叠
 *  2. 曝光（平滑过的自动曝光表，乘在发光的权重上）→ 目标星团的辉光 → 星球和问题环（planet.render_planet，3 × 3 超采样）
 *     → 前景星、擦肩星（add_star_sprite）和它们闪的字 → 泛光（core.bloom）→ 收尾（core.finish：ACES、gamma、底色、暗角、颗粒）
 *  快门 180°（60 fps → 1/120 s），尾随；数据 public/ch2final/（final30_nebula.py export）
 * 第 30 轮（续 25）接到 19.5 s（F2 → F3）：参数照 look(t) 的表过渡；F3 的 #02 / #07、九颗星里的字纹（marks.png）、星球的拖尾
 * （星球 120 Hz 的位置线性插值，最近 0.28 s，五条线，撒点后模糊 1.5 px）、三团散景（3D 的近星，frames.bokeh）；环的 σ2 模糊（ring_strip2.png）
 * 第 30 轮（续 26）接到 24.4 s（final30_hit）：擦过 #07、命中（闪光、两圈波、字屑、往外迸的字、星团按相似度亮）、星球缩进 #02、
 * 拖尾留在原地变成 F4 的那条、#02 变重；切片卡这一层在 hitui.ts（收尾以后叠，浮点的显示图再拷到画布）
 * 第 30 轮（续 27）24.4–26.0 s 坠落、F5 的云海和天（fall.ts）。第 30 轮（续 28）6.0–11.0 s 侧看开场（final30_open）：问题的字照预演的
 * 路线飞、落到环上（Ch2Camp 的字：投影、光晕、内光、字身，96 px 的字形 3 × 3 超采样缩放）、「？」的点（关键帧的星）胀成星球、
 * 前景尘埃（小星点，按 σ 分组撒点模糊）、环 7.85–8.15 s 显出来、10.24 s 钻石环的星芒；数据 public/ch2final/open/
 */
import {
  GL, GRAIN_GLSL, Prog, Target, VS_FULL, bindTarget, clear, cvRadius, hexlin, imageTexture, program, sstep, target,
} from './glu';
import {HitData, HitRow, HitUI} from './hitui';
import {Fall, FallData} from './fall';

export interface NebRow {
  t: number;
  C: number[];
  r: number[];
  u: number[];
  f: number[];
  F: number;
  P: number[];
  Lb: number[];
  n: number[];
  e1: number[];
  e2: number[];
  lcol: number[];
  expo: number;
  kappa: number;
  gas_gain: number;
  soft: number;
  znear: number;
  gas_near: number[];
  star_near: number[];
  star_thin: number[];
  star_gain: number;
  beacon: number;
  halo_amp: number;
  fill_amp: number;
  ring_amp: number;
  band_amp: number;
  back: number;
  ring_blur: number;
  ring_phase: number;
  gop?: number;          // r30 续 28: final30_open.weights
  dust?: number;
  qop?: number;
  dot?: number;
  dgrow?: number;
  ring_in?: number;
  dia?: number;
  bgk?: number;
  fz?: number[];         // r30 续 27: a linear camera (F5's band): depth axis, size / brightness focal
  Fs?: number;
  band?: {S: number[]; Lr: number[]; Lu: number[]; Lf: number[]; fz: number[]; F: number; Fs: number};
  wb?: number;           // final30_fall.weights
  crash?: number;
  white?: number;
  head?: number;
  trail?: number;
  ring_blur2?: number;   // r30 续 25: F2 -> F3 (σ 3 -> σ 2 strip), the F3 elements' weight, the bokeh's fade
  f3?: number;
  bokeh?: number;
  // r30 续 26: final30_hit.weights
  S?: number;
  ign?: number;
  heavy?: number;
  fold?: number;
  flash?: number;
  lit?: number;
  graze?: number;
  s7?: number;
  w07?: number;
  hfade?: number;
  trail_m?: number;
  trail_a?: number;
  ps?: number;
  ring_a?: number;
  spark?: number;
  open?: number;
  lab07?: number;
  hl?: number[];
  ln?: number[];
  q?: number[];
  qA?: number;
  deep?: number;         // r33 s2deep: the weight of the deep-space particles appended to the galaxy (appendDeep) and of the glow; unset = 0
  s2g?: number[];        // r33 s2 (src/ch2r32/s2.ts): the 13 words as (x, y, z, size gu, alpha) -- replaces final30_open.glyph_states
  slot?: number[];       // r33 s2: the ring's per-character alpha over one repeat of the strip (17), with slotEdges
  tn?: number;           // r33 s2: the row's new time (the wake's motes are born and age on it)
  bow?: number;          // r33 s2fx: the bow shock's weight
  wk?: number;           // r33 s2fx: the wake's weight
  dnear?: number;        // r33 s2fx: the near dust's weight
  hd?: number[];         // r33 s2fx: the planet's heading (unit), the bow shock's axis
  rimb?: number;         // r34 s3fx: the backlight rim's weight (PLANET_FS_RIM; S3Fx.rim)
}

/** r33 第 4 步 (s2fx, ch2_concept/m33_s2.py export): the planet's wake (motes born on its limb: x y z, vx vy vz gu/s, born, life -- new
 *  time), a near layer of dust along the lens's path, and a thin bow shock ahead of it (paraboloid z = z0 − r²/2k round its heading) */
export interface S2Fx {
  wake: Float32Array;
  near: number[][];
  wake_amp: number;
  wake_col: number[];
  wake_tail?: number;    // s: each wake mote is drawn as the line it made over this long (head bright, tail fading)
  near_amp: number;
  near_col: number[];
  bow: {z0: number; k: number; wid: number; back: number; col: number[]};
}

/** r34 s3fx (ch2_concept/m34_s3.py export, src/ch2r32/s3.ts): S3 lit from behind (PLANET_FS_RIM) -- colour (times the row's lcol) × amp,
 *  the limb power, the halo just outside the limb (width × R, amp), the fill kept on the face; per row times rimb */
export interface S3Fx {
  rim: {col: number[]; amp: number; pow: number; wid: number; halo: number; fillk: number};
}

/** r33: a row between two exported rows (1/120 s apart). Every field is a number, a list of numbers or (band) an object of them:
 *  blended linearly; the unit vectors (lens basis, ring frame, light) renormalised. A field only one of the two has, or lists of
 *  different lengths, come from the nearer row. */
const UNIT_KEYS = ['r', 'u', 'f', 'n', 'e1', 'e2', 'Lb'];
function lerpVal(a: unknown, b: unknown, w: number): unknown {
  if (typeof a === 'number' && typeof b === 'number') return a + (b - a) * w;
  if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length ? a.map((x, i) => lerpVal(x, b[i], w)) : w < 0.5 ? a : b;
  if (a && b && typeof a === 'object' && typeof b === 'object') {
    const A = a as Record<string, unknown>, B = b as Record<string, unknown>, o: Record<string, unknown> = {};
    for (const k of new Set([...Object.keys(A), ...Object.keys(B)])) {
      if (k in A && k in B) o[k] = lerpVal(A[k], B[k], w);
      else if (k in (w < 0.5 ? A : B)) o[k] = (w < 0.5 ? A : B)[k];
    }
    return o;
  }
  return w < 0.5 ? a : b;
}
function lerpRow(a: NebRow, b: NebRow, w: number): NebRow {
  const o = lerpVal(a, b, w) as Record<string, unknown>;
  for (const k of UNIT_KEYS) {
    const v = o[k];
    if (Array.isArray(v) && v.length === 3) {
      const l = Math.hypot(v[0] as number, v[1] as number, v[2] as number);
      if (l > 0.5 && l < 1.5) o[k] = (v as number[]).map((x) => x / l);
    }
  }
  return o as unknown as NebRow;
}

export interface NebF3 {
  p02: number[];
  p07: number[];
  marks: number[][];
  mark: number[];
  wake_t: number;
  bokeh: {p: number[]; k: number; col: string}[];
}

/** public/ch2final/open/open.json (final30_open.export) */
export interface OpenData {
  w: number;
  sref: number;
  glyphs: {x: number; y: number; halo: number[]; inner: number[]; body: number[]}[];
  strip_u: number[];
  dust: number[][];
  dust_far?: number;     // r33 s2: the dust laid along the new path fades out with depth (half this .. this, gu); unset = as before
  nq: number;
  R: number;
  keys: Record<string, number>;
}

export interface NebData {
  t0: number;
  dt: number;
  rows: NebRow[];
  W: number;
  H: number;
  fps: number;
  shutter: number;
  R: number;
  T: number[];
  edges: number[];
  K: number;
  z0: number;
  z1: number;
  thin_tau?: number;
  fly: number[][];
  fly_fade: number[];
  fg: {d: number[]; a: number; col: string}[];
  glimpse: number[];
  ring_strip: number[];
  f3?: NebF3;
  keys: Record<string, number>;
}

const NL = 21;                                   // gas / dust levels: σ = 2^(li/2 − 1), li 0..19, and 400 (the clip) as 20
const SIG = (li: number) => (li === 20 ? 400 : Math.pow(2, li / 2 - 1));
const DOWN = (sig: number) => {
  let d = 1;
  while (sig / d > 3 && d < 256) d *= 2;
  return d;
};
const LOG2_MAX = Math.log2(400);
const BLOOM = [[1.3, 0.3], [4.0, 0.16], [12.0, 0.09], [36.0, 0.06], [100.0, 0.04]];

// ---------------------------------------------------------------- shaders
const SPLAT_VS = `#version 300 es
layout(location = 0) in vec2 aPos;   // image coordinates in the target's pixels (x right, y down)
layout(location = 1) in vec3 aW;
uniform vec2 uSize;
out vec2 vPos;
out vec3 vW;
void main() {
  vPos = vec2(aPos.x, uSize.y - aPos.y);
  gl_Position = vec4(vPos / uSize * 2.0 - 1.0, 0.0, 1.0);
  gl_PointSize = 3.0;
  vW = aW;
}`;
const SPLAT_FS = `#version 300 es
precision highp float;
in vec2 vPos;
in vec3 vW;
out vec4 o;
void main() {           // bilinear splat = the tent at the pixel centres (core.splat)
  vec2 w = max(vec2(1.0) - abs(gl_FragCoord.xy - vPos), vec2(0.0));
  o = vec4(vW * (w.x * w.y), 0.0);
}`;
const BLUR_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc;
uniform ivec2 uDir;
uniform int uR;
uniform float uSig;
uniform int uRefl;      // 0: zero outside (soft_layer: BORDER_CONSTANT), 1: reflect-101 (bloom: GaussianBlur's default)
out vec4 o;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy), n = textureSize(uSrc, 0);
  vec4 s = vec4(0.0);
  float ws = 0.0;
  for (int k = -uR; k <= uR; k++) {
    float w = exp(-float(k * k) / (2.0 * uSig * uSig));
    ws += w;
    ivec2 q = p + uDir * k;
    if (uRefl == 1) {
      if (q.x < 0) q.x = -q.x;
      if (q.y < 0) q.y = -q.y;
      if (q.x >= n.x) q.x = 2 * n.x - 2 - q.x;
      if (q.y >= n.y) q.y = 2 * n.y - 2 - q.y;
      s += w * texelFetch(uSrc, clamp(q, ivec2(0), n - 1), 0);
    } else if (q.x >= 0 && q.y >= 0 && q.x < n.x && q.y < n.y) {
      s += w * texelFetch(uSrc, q, 0);
    }
  }
  o = s / ws;
}`;
const UPADD_FS = `#version 300 es
precision highp float;
uniform sampler2D uLow;
uniform vec2 uLowSize;
uniform float uD;
uniform float uH;
uniform int uDust;
out vec4 o;
void main() {           // cv2.resize INTER_LINEAR up by d, top-left aligned (soft_layer's crop)
  float xr = gl_FragCoord.x, yr = uH - gl_FragCoord.y;
  vec4 v = texture(uLow, vec2(xr / (uD * uLowSize.x), 1.0 - yr / (uD * uLowSize.y)));
  o = uDust == 1 ? vec4(0.0, 0.0, 0.0, v.r) : vec4(v.rgb, 0.0);
}`;
const COMP_FS = `#version 300 es
precision highp float;
uniform sampler2D uOut;
uniform sampler2D uE;
uniform vec3 uK;        // r35 m81: the dust's optical depth per channel (kappa_rgb); (1, 1, 1) = as before
out vec4 o;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  vec4 e = texelFetch(uE, p, 0);
  vec3 att = exp(-e.a * uK);
  o = vec4(texelFetch(uOut, p, 0).rgb * att + e.rgb * sqrt(att), 1.0);
}`;
const GAUSS_FS = `#version 300 es
precision highp float;
uniform vec2 uC;
uniform float uSig;
uniform vec3 uCol;
uniform float uH;
out vec4 o;
void main() {
  vec2 d = vec2(gl_FragCoord.x, uH - gl_FragCoord.y) - uC;
  o = vec4(uCol * exp(-dot(d, d) / (2.0 * uSig * uSig)), 0.0);
}`;
const STAR_FS = `#version 300 es
precision highp float;
uniform vec2 uC;
uniform vec3 uCol;
uniform vec3 uAnaCol;
uniform float uAmp, uCore, uHalo, uSpikes, uSpikeLen, uAna, uAnaLen, uAngle, uH;
uniform int uNspk;
out vec4 o;
float g(vec2 d, float s) { return exp(-dot(d, d) / (2.0 * s * s)); }
void main() {           // core.add_star_sprite
  vec2 d = vec2(gl_FragCoord.x, uH - gl_FragCoord.y) - uC;
  vec3 c = vec3(uAmp * 6.0 * g(d, uCore)) + uCol * (uAmp * 1.5 * g(d, uCore * 2.5) + uAmp * 0.12 * g(d, uHalo) + uAmp * 0.02 * g(d, uHalo * 3.0));
  if (uSpikes > 0.0) {
    float acc = 0.0;
    for (int i = 0; i < 6; i++) {
      if (i >= uNspk) break;
      float a = uAngle + float(i) * (6.283185307179586 / float(uNspk));
      vec2 ud = vec2(cos(a), sin(a));
      float along = dot(d, ud), perp = -d.x * ud.y + d.y * ud.x;
      if (along > 0.0) acc += exp(-along / (uSpikeLen * 0.33)) * exp(-perp * perp / (2.0 * 0.81)) * uSpikes;
    }
    c += acc * uCol;
  }
  if (uAna > 0.0) c += exp(-abs(d.x) / (uAnaLen * 0.35)) * exp(-d.y * d.y / (2.0 * 1.69)) * uAna * (0.5 * uCol + 0.5 * uAnaCol);
  o = vec4(c, 0.0);
}`;
const MASK_FS = `#version 300 es
precision highp float;
uniform sampler2D uMask;
uniform ivec2 uOrg;     // the mask's top-left pixel in the image (int(x), int(y))
uniform int uRow0;      // first row of this mask in the atlas
uniform ivec2 uMsz;
uniform vec3 uCol;
uniform float uH;
out vec4 o;
void main() {
  ivec2 p = ivec2(int(gl_FragCoord.x), int(uH - gl_FragCoord.y)) - uOrg;
  if (p.x < 0 || p.y < 0 || p.x >= uMsz.x || p.y >= uMsz.y) discard;
  o = vec4(uCol * texelFetch(uMask, ivec2(p.x, uRow0 + p.y), 0).r, 0.0);
}`;
const PLANET_FS = `#version 300 es
precision highp float;
uniform vec3 uC, uR, uU, uF, uP, uLb, uLcol, uRim, uFill, uN, uE1, uE2;
uniform float uFoc, uW, uH, uRp, uHalo, uHaloAmp, uFillAmp, uRin, uRout, uPhase, uAmp, uBandAmp, uBack, uBlur, uBlur2, uRingA;
uniform sampler2D uStrip;
uniform sampler2D uStrip2;  // F3's glyphs blurred σ 2 (r30 续 25)
uniform vec2 uStripSize;  // (Wt, Ht)
out vec4 o;
const vec3 ALB0 = vec3(${hexlin('#B9B1E6').join(', ')}), ALB1 = vec3(${hexlin('#ECE6FF').join(', ')});
const vec3 SHEEN = vec3(${hexlin('#9FC2FF').join(', ')}), GLY = vec3(${hexlin('#FFF2D8').join(', ')}), BAND = vec3(${hexlin('#CFC6FF').join(', ')});
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 shade(vec2 s) {     // planet.render_planet for one ray (premultiplied colour, alpha)
  vec3 d = normalize(uF + ((s.x - uW * 0.5) / uFoc) * uR - ((s.y - uH * 0.5) / uFoc) * uU);
  vec3 oc = uC - uP;
  float b = dot(d, oc), c = dot(oc, oc) - uRp * uRp, disc = b * b - c;
  bool hit = disc > 0.0;
  float t = hit ? -b - sqrt(max(disc, 0.0)) : 1e30;
  vec3 N = (uC + d * (hit ? t : 0.0) - uP) / uRp;
  vec3 col = vec3(0.0);
  if (hit) {
    float x = N.x, y = N.y, z = N.z;
    float w1 = sin(3.1 * x + 1.7 * sin(2.3 * y + 0.5) + 1.3 * sin(4.1 * z + 1.1));
    float w2 = sin(7.3 * y + 2.1 * sin(5.1 * x + 0.2) + 0.9 * sin(6.7 * z));
    float w3 = sin(13.0 * z + 3.0 * w1 + 2.0 * sin(11.0 * x));
    float bands = 0.5 + 0.5 * sin(4.2 * (y + 0.28 * w1 + 0.12 * w2) + 0.25 * w3);
    float veil = 0.5 + 0.5 * sin(2.0 * x + 1.5 * w2 + 0.8 * z);
    vec3 alb = (ALB0 * (1.0 - bands) + ALB1 * bands) * (0.8 + 0.2 * veil);
    float ndl = dot(N, uLb), ndv = clamp(dot(N, -d), 0.0, 1.0);
    float diff = pow(clamp(ndl, 0.0, 1.0), 0.85), wrap = pow(clamp((ndl + 0.3) / 1.3, 0.0, 1.0), 2.0), rim = pow(1.0 - ndv, 3.2);
    float fill = clamp(dot(N, uFill), 0.0, 1.0);
    float sheen = exp(-pow((ndv - 0.5) / 0.2, 2.0)) * (0.4 + 0.6 * veil);
    col = alb * (diff * uLcol * 1.6 + fill * uFillAmp + 0.012);
    col += rim * uRim * (0.03 + 1.5 * pow(wrap, 1.5));
    col += sheen * SHEEN * 0.05 * (0.3 + wrap);
  }
  float A = hit ? 1.0 : 0.0;
  vec3 Cpm = col * A;
  float q = sqrt(max(dot(oc, oc) - b * b, 0.0));
  vec3 cp = uC + d * (-b);
  float side = pow(clamp(dot(normalize(cp - uP), uLb) * 0.5 + 0.5, 0.0, 1.0), 3.0);
  float g = q >= uRp ? exp(-(q - uRp) / (0.07 * uRp)) * 0.7 + exp(-(q - uRp) / (uHalo * uRp)) * 0.3 : 0.0;
  g *= (1.0 - ss(uRp * (1.0 + 2.0 * uHalo), uRp * (1.0 + 3.8 * uHalo), q)) * (0.15 + 0.85 * side) * uHaloAmp;
  Cpm += g * uRim;
  float den = dot(d, uN);
  float tr = dot(uP - uC, uN) / (abs(den) < 1e-6 ? 1e-6 : den);
  vec3 v = uC + d * tr - uP;
  float rho = length(v);
  if (tr > 0.0 && rho >= uRin && rho <= uRout && tr < t) {
    float phi = atan(dot(v, uE2), dot(v, uE1));
    float u = fract(phi / 6.283185307179586 + uPhase) * uStripSize.x;
    float vv = (rho - uRin) / (uRout - uRin) * (uStripSize.y - 1.0);
    vec2 suv = vec2((u + 0.5) / uStripSize.x, (vv + 0.5) / uStripSize.y);
    vec3 tx = texture(uStrip, suv).rgb;
    float fb = dot(v / max(rho, 1e-6), uE1);
    float fac = (uBack + (1.0 - uBack) * ss(-0.3, 0.3, fb)) * uRingA;
    float gsm = mix(mix(tx.r, tx.b, uBlur), texture(uStrip2, suv).r, uBlur2) * fac, bsm = tx.g * fac;
    vec3 em = gsm * GLY * uAmp + bsm * BAND * uBandAmp;
    float ar = clamp(gsm * 0.55 + bsm * 0.2, 0.0, 1.0);
    Cpm = em + Cpm * (1.0 - ar);
    A = 1.0 - (1.0 - ar) * (1.0 - A);
  }
  return vec4(Cpm, A);
}
void main() {
  vec2 px = vec2(gl_FragCoord.x - 0.5, uH - gl_FragCoord.y - 0.5);   // pixel index (column, row)
  vec4 acc = vec4(0.0);
  for (int j = 0; j < 3; j++)
    for (int i = 0; i < 3; i++) acc += shade(px + (vec2(float(i), float(j)) + 0.5) / 3.0);
  o = acc / 9.0;          // INTER_AREA down by ss; composited as hdr·(1 − A) + Cpm
}`;
/** r33 s2: the planet shader with the ring's characters lit one by one (uSlot over uSlotEdge, one repeat of the strip). A separate
 *  program, used only while a row carries slot alphas, so the original compiles exactly as before (s2 off: the same pixels) */
const PLANET_FS_SLOT = PLANET_FS.replace('uniform sampler2D uStrip;', 'uniform float uSlot[17];\nuniform float uSlotEdge[18];\nuniform sampler2D uStrip;').replace(
  'bsm = tx.g * fac;',
  'bsm = tx.g * fac;\n    { float ur = fract(u / uStripSize.x * 3.0), sa = 0.0;\n      for (int k = 0; k < 17; k++) if (ur >= uSlotEdge[k] && ur < uSlotEdge[k + 1]) sa = uSlot[k];\n      gsm *= sa; }',
);
/** r34 s3fx: the planet lit from behind -- chased from behind, the lens sees its night side, the light (the cluster ahead) behind it.
 *  Light scattered forward at the limb: a thin rim just inside it (pow(1 − n·v, uBkP)) and a narrow halo just outside (exp(−(q − R) /
 *  (uBkW R)) · uBkH), both stronger the more nearly the light is straight behind (d·L) and only where the limb is in the light (N·L);
 *  the fill on the face is turned down (uFillK). A separate program, used only while a row carries rimb, so the original compiles as
 *  before (s3fx off: the same pixels) */
function swap(src: string, a: string, b: string): string {
  if (src.split(a).length !== 2) throw new Error(`PLANET_FS_RIM: '${a.slice(0, 40)}' is not in PLANET_FS exactly once`);
  return src.replace(a, b);
}
const PLANET_FS_RIM = swap(swap(swap(swap(PLANET_FS,
  'uniform sampler2D uStrip;', 'uniform vec3 uBk;\nuniform float uBkP, uBkW, uBkH, uFillK;\nuniform sampler2D uStrip;'),
  'col = alb * (diff * uLcol * 1.6 + fill * uFillAmp + 0.012);', 'col = alb * (diff * uLcol * 1.6 + fill * uFillAmp * uFillK + 0.012);'),
  'col += sheen * SHEEN * 0.05 * (0.3 + wrap);',
  'col += sheen * SHEEN * 0.05 * (0.3 + wrap);\n    { float fw = clamp(dot(d, uLb), 0.0, 1.0);\n      col += uBk * pow(clamp(1.0 - ndv, 0.0, 1.0), uBkP) * (0.3 + 0.7 * fw * fw) * ss(-0.3, 0.35, dot(N, uLb)); }'),
  'Cpm += g * uRim;',
  'Cpm += g * uRim;\n  if (q >= uRp) { vec3 nc = (cp - uP) / max(length(cp - uP), 1e-6); float fw = clamp(dot(d, uLb), 0.0, 1.0);\n    Cpm += uBk * (uBkH * exp(-(q - uRp) / (uBkW * uRp)) * (0.3 + 0.7 * fw * fw) * ss(-0.3, 0.35, dot(nc, uLb))); }');
/** r33 s2fx: the bow shock -- a thin glowing sheet on the paraboloid z = z0 − r²/(2k) round the planet's heading (z along it from the
 *  centre), brightest at the apex (exp(−(z0 − z)/back)) and gone behind the centre plane. The sheet is a gaussian of half-width wid
 *  in the (approximate) distance F/|∇F|, integrated along the ray exactly per segment (erf), so a grazing look is bright and nothing aliases;
 *  the planet hides what is behind it. */
const BOW_FS = `#version 300 es
precision highp float;
uniform vec3 uC, uR, uU, uF, uP, uA, uCol;
uniform float uFoc, uW, uH, uRad, uZ0, uK, uWid, uBack;
out vec4 o;
float erfa(float x) {
  float s = sign(x), a = abs(x), t = 1.0 / (1.0 + 0.3275911 * a);
  return s * (1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * exp(-a * a));
}
float dist(vec3 X) {
  vec3 q = X - uP; float z = dot(q, uA); vec3 rv = q - z * uA;
  return (z + dot(rv, rv) / (2.0 * uK) - uZ0) / length(uA + rv / uK);
}
float bright(vec3 X) {
  float z = dot(X - uP, uA);
  return exp(-max(uZ0 - z, 0.0) / uBack) * smoothstep(-0.2 * uRad, 0.5 * uRad, z);
}
void main() {
  vec2 s = vec2(gl_FragCoord.x - 0.5, uH - gl_FragCoord.y - 0.5);
  vec3 d = normalize(uF + ((s.x - uW * 0.5) / uFoc) * uR - ((s.y - uH * 0.5) / uFoc) * uU);
  vec3 oc = uC - uP;
  float b = dot(oc, d), B = uZ0 + 2.5 * uRad, h = b * b - (dot(oc, oc) - B * B);
  if (h <= 0.0) { o = vec4(0.0); return; }
  h = sqrt(h);
  float s0 = max(-b - h, 0.0), s1 = -b + h;
  float hp = b * b - (dot(oc, oc) - uRad * uRad);
  if (hp > 0.0) { float sp = -b - sqrt(hp); if (sp > 0.0) s1 = min(s1, sp); }
  if (s1 <= s0) { o = vec4(0.0); return; }
  const int N = 72;
  float ds = (s1 - s0) / float(N), acc = 0.0;
  vec3 X = uC + d * s0;
  float d0 = dist(X), w0 = bright(X);
  for (int i = 1; i <= N; i++) {
    X = uC + d * (s0 + ds * float(i));
    float d1 = dist(X), w1 = bright(X), dd = d1 - d0;
    float seg = abs(dd) > 1e-4 * uWid ? 0.8862269 * uWid * (erfa(d1 / uWid) - erfa(d0 / uWid)) / dd * ds : exp(-(d0 * d0) / (uWid * uWid)) * ds;
    acc += abs(seg) * 0.5 * (w0 + w1);
    d0 = d1; w0 = w1;
  }
  o = vec4(uCol * (acc / uWid), 0.0);
}`;
/** r33 s2deep: the off-frame galaxy's light leaking in -- amp · exp(−(θ / σ)²), θ the angle between the pixel's ray and the core */
const GLOW_FS = `#version 300 es
precision highp float;
uniform vec3 uR, uU, uF, uDir, uCol;
uniform float uFoc, uW, uH, uSig, uAmp;
out vec4 o;
void main() {
  vec2 s = vec2(gl_FragCoord.x - 0.5, uH - gl_FragCoord.y - 0.5);
  vec3 d = normalize(uF + ((s.x - uW * 0.5) / uFoc) * uR - ((s.y - uH * 0.5) / uFoc) * uU);
  float c = clamp(dot(d, uDir), -1.0, 1.0);
  float th = acos(c) / uSig;
  o = vec4(uCol * (uAmp * exp(-th * th)), 0.0);
}`;
const GLYPH_FS = `#version 300 es
precision highp float;
uniform sampler2D uA, uS;   // the glyph atlas (R coverage, G halo, B inner glow) and the shadow (R)
uniform vec2 uOrg;
uniform float uWp, uCx, uCy, uScale, uAlpha, uH;
uniform vec3 uHalo, uInner, uBody;
uniform int uMode;          // 0: shadow (×), 1: halo + inner glow (+), 2: the body (alpha over) -- camp24.put_glyph
out vec4 o;
vec4 tap(int i, int j) {
  int w = int(uWp);
  if (i < 0 || j < 0 || i >= w || j >= w) return vec4(0.0);
  ivec2 q = ivec2(uOrg) + ivec2(i, j);
  return vec4(texelFetch(uA, q, 0).rgb, texelFetch(uS, q, 0).r);
}
void main() {
  float col = gl_FragCoord.x - 0.5, row = uH - gl_FragCoord.y - 0.5;
  vec4 acc = vec4(0.0);
  for (int j = 0; j < 3; j++)
    for (int i = 0; i < 3; i++) {
      float u = (col + (float(i) + 0.5) / 3.0 - uCx) * uScale + uWp * 0.5 - 0.5, v = (row + (float(j) + 0.5) / 3.0 - uCy) * uScale + uWp * 0.5 - 0.5;
      float fi = floor(u), fj = floor(v), fu = u - fi, fv = v - fj;
      int i0 = int(fi), j0 = int(fj);
      acc += (1.0 - fu) * (1.0 - fv) * tap(i0, j0) + fu * (1.0 - fv) * tap(i0 + 1, j0) + (1.0 - fu) * fv * tap(i0, j0 + 1) + fu * fv * tap(i0 + 1, j0 + 1);
    }
  acc /= 9.0;
  if (uMode == 0) o = vec4(0.0, 0.0, 0.0, clamp(acc.a * 0.42 * uAlpha, 0.0, 1.0));
  else if (uMode == 1) o = vec4(acc.g * uAlpha * uHalo + acc.b * uAlpha * uInner, 0.0);
  else { float a = acc.r * uAlpha; o = vec4(uBody * a, a); }
}`;
const WAVE_FS = `#version 300 es
precision highp float;
uniform vec2 uC;
uniform float uAx, uAy, uCos, uSin, uWidth, uInner, uH;
uniform vec3 uCol;      // colour · amp
out vec4 o;
void main() {           // frames.ring_wave (pixel indices)
  vec2 d = vec2(gl_FragCoord.x - 0.5, uH - gl_FragCoord.y - 0.5) - uC;
  float u = (d.x * uCos + d.y * uSin) / uAx, v = (-d.x * uSin + d.y * uCos) / uAy;
  float mn = min(uAx, uAy), dd = (sqrt(u * u + v * v) - 1.0) * mn, e = dd / uWidth;
  float m = exp(-e * e) + (dd < 0.0 ? uInner * exp(dd / (0.12 * mn)) : 0.0) + (dd > 0.0 ? 0.15 * exp(-dd / 6.0) : 0.0);
  o = vec4(m * uCol, 0.0);
}`;
const BOKEH_FS = `#version 300 es
precision highp float;
uniform vec2 uC;
uniform float uR, uRim, uH;
uniform vec3 uCol;      // colour · amp
out vec4 o;
void main() {           // frames.bokeh: distances from the pixel index (no half-pixel offset)
  vec2 d = vec2(gl_FragCoord.x - 0.5, uH - gl_FragCoord.y - 0.5) - uC;
  float dd = length(d), e = (dd - uR * 0.93) / (0.06 * uR), q = dd / uR;
  float disc = clamp((uR - dd) / 2.0 + 0.5, 0.0, 1.0);
  o = vec4((disc * (1.0 - uRim) + exp(-e * e) * uRim + disc * 0.25 * q * q) * uCol, 0.0);
}`;
const AREA_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc;
uniform int uAxis;      // 0: x, 1: y  (cv2.resize INTER_AREA, one axis at a time)
uniform float uScale;   // src / dst along that axis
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
const ADDW_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc;
uniform float uW;
uniform vec2 uSize;     // output size: bilinear up (cv2 INTER_LINEAR), or 1:1
out vec4 o;
void main() { o = uW * texture(uSrc, gl_FragCoord.xy / uSize); }`;
const FINISH_FS = `#version 300 es
precision highp float;
uniform sampler2D uHdr;
uniform sampler2D uAcc;
uniform vec3 uTop, uBot, uWhiteC;
uniform float uH, uW, uGrain, uSeed, uVig, uBloomK, uWhite;
out vec4 o;
vec3 aces(vec3 x) { return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0); }
${GRAIN_GLSL}
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  vec3 hdr = texelFetch(uHdr, p, 0).rgb + uBloomK * texelFetch(uAcc, p, 0).rgb;      // core.bloom: hdr + strength · acc
  vec3 disp = pow(aces(hdr), vec3(1.0 / 2.2));
  float row = uH - gl_FragCoord.y - 0.5, col = gl_FragCoord.x - 0.5;     // numpy's mgrid indices
  float tt = row / (uH - 1.0);
  vec3 bg = uTop * (1.0 - tt) + uBot * tt;
  disp = 1.0 - (1.0 - disp) * (1.0 - bg);
  float rr = pow((col - uW * 0.5) / (uW * 0.5), 2.0) * 0.6 + pow((row - uH * 0.5) / (uH * 0.5), 2.0) * 0.4;
  disp *= 1.0 - uVig * pow(clamp(rr, 0.0, 1.5), 1.3);
  if (uGrain > 0.0) {   // N(0, grain) per pixel, the same on all three channels (its own noise, not numpy's; r30 续 30: uint hash, glu.GRAIN_GLSL)
    float z = grainZ(gl_FragCoord.xy, uSeed, 0u);
    disp += z * uGrain * (0.6 + 0.4 * disp);
  }
  disp = clamp(disp, 0.0, 1.0);
  o = vec4(disp * (1.0 - uWhite) + uWhiteC * uWhite, 1.0);     // r30 续 27: the white (display space)
}`;

// ---------------------------------------------------------------- the renderer
export class Nebula {
  gl: GL;
  D: NebData;
  W: number;
  H: number;
  stars: Float32Array;
  gas: Float32Array;
  dust: Float32Array;
  ns: number;
  ng: number;
  nd: number;
  /** r33 s2deep: the galaxy's own counts; particles past them were appended (appendDeep) and are drawn only with the row's deep weight */
  nsBase = 0;
  ngBase = 0;
  ndBase = 0;
  /** r33 s2deep: the off-frame galaxy's light leaking in (a wide lobe round the core's direction, HDR after exposure), times the row's deep */
  glow: {amp: number; sig: number; col: number[]} | null = null;
  pGlow: Prog | null = null;
  /** r33 s2fx: the wake, the near dust, the bow shock (only with S2 on; drawn with the opening's dust and after the planet) */
  s2fx: S2Fx | null = null;
  /** r34 s3fx: S3's backlight rim (only with S3 effects on; rows carry rimb) */
  s3fx: S3Fx | null = null;
  /** r35 m81 (ch2_concept/m35_gal.py, public/ch2final/m81/): the dust dims each channel by its own factor (browner), and each glow of the
   *  galaxy fades within a few of its own widths of the lens -- from gasRes[1]·k to gasRes[0]·k widths, k per glow (galaxy.bin 'GAG3');
   *  defaults = as before */
  kRGB: [number, number, number] = [1, 1, 1];
  gasRes: [number, number] | null = null;
  gasK: Float32Array | null = null;
  /** r35 v4 m81 (galaxy.bin 'GAG4', m81.json lod): far and mid range = the M81 light, near the lens = the film's own stars. Per star a
   *  mid-range gain (full inside lod.star[0] of depth, none beyond lod.star[1]) and a kind -- 0 plain, 1 an M81 star (fades out from
   *  lod.fade[1] to lod.fade[0]), 2 a near-only star (full inside lod.near[0], gone at lod.near[1]); per glow a floor reached inside
   *  lod.gas[0] (none beyond lod.gas[1]), r35 v5: a negative floor = a near-only glow (full inside lod.gas[0], gone beyond lod.gas[1]:
   *  the film's own target glow). F5's band (the linear camera) is drawn without it, near-only stars and glows skipped. Unset = as before */
  starG: Float32Array | null = null;
  starKind: Uint8Array | null = null;
  gasF: Float32Array | null = null;
  /** r35 v7 m81 (galaxy.bin 'GAG6', lod.mid / gate / T): the arms 60-125 gu from the lens resolve into stars while the lens is far from the
   *  target -- per star an extra gain term gB - 1 (window lod.mid), per glow a second floor (window lod.mid), both times a gate by the lens's
   *  distance to lod.T (none within gate[0], full from gate[1] to gate[2], none beyond gate[3]); the star gain is then
   *  1 + (g - 1)·nr·(1 - gate) + (gB - 1)·nr2·gate (m35_gal.py / concept.render_e). Not on F5's band.
   *  r35 v9: star kind 3 = the floor (the film's own stars beyond M81's edge): gate·(1 - smooth(mid))·smooth(near), nothing without B */
  starG2: Float32Array | null = null;
  gasF2: Float32Array | null = null;
  lod: {star: number[]; fade: number[]; near: number[]; gas: number[]; mid?: number[]; gate?: number[]; T?: number[]} | null = null;
  pBow: Prog | null = null;
  pPlanetRim: Prog | null = null;         // r34 s3fx (PLANET_FS_RIM), compiled on first use
  pSplat: Prog;
  pBlur: Prog;
  pUp: Prog;
  pComp: Prog;
  pGauss: Prog;
  pStar: Prog;
  pMask: Prog;
  pPlanet: Prog;
  pPlanetSlot: Prog | null = null;        // r33 s2 (PLANET_FS_SLOT), compiled on first use
  pArea: Prog;
  pAddW: Prog;
  pFinish: Prog;
  pBokeh: Prog;
  pWave: Prog;
  pGlyph: Prog;
  E: Target;
  O: [Target, Target];
  low: Map<number, [Target, Target]> = new Map();
  bloomT: Map<number, [Target, Target, Target]> = new Map();   // per d: x-resampled, small, blurred
  full2: Target;   // full-size scratch (bloom at d = 1)
  acc: Target;
  vao: WebGLVertexArrayObject;
  vbo: WebGLBuffer;
  vaoFull: WebGLVertexArrayObject;
  strip: WebGLTexture;
  strip2: WebGLTexture | null = null;
  glimpse: WebGLTexture;
  marks: WebGLTexture | null = null;
  hit: HitData | null = null;            // r30 续 26
  sparksT: WebGLTexture | null = null;
  ui: HitUI | null = null;
  fall: Fall | null = null;              // r30 续 27
  open: OpenData | null = null;          // r30 续 28
  openA: WebGLTexture | null = null;
  openS: WebGLTexture | null = null;
  buf = new Float32Array(1 << 22);
  // per-star scratch (visible ones)
  sx = new Float32Array(0);
  sy = new Float32Array(0);
  ax = new Float32Array(0);
  ay = new Float32Array(0);
  wr = new Float32Array(0);
  wg = new Float32Array(0);
  wb = new Float32Array(0);
  sk = new Int32Array(0);
  sn = new Int32Array(0);
  stats = {samples: 0, gas: 0, dust: 0, passes: 0, cpuMs: 0, gpuMs: 0};

  constructor(gl: GL, D: NebData, galaxy: ArrayBuffer, strip: TexImageSource, glimpse: TexImageSource, strip2?: TexImageSource, marks?: TexImageSource,
    hit?: {D: HitData; sparks: TexImageSource; ui: TexImageSource}, fall?: {D: FallData; hf: ArrayBuffer; mist: TexImageSource; glyphs: TexImageSource},
    open?: {D: OpenData; glyphs: TexImageSource; shadow: TexImageSource}) {
    this.gl = gl;
    this.D = D;
    this.W = D.W;
    this.H = D.H;
    if (!gl.getExtension('EXT_color_buffer_float')) throw new Error('EXT_color_buffer_float missing');
    if (!gl.getExtension('OES_texture_float_linear')) throw new Error('OES_texture_float_linear missing');
    gl.getExtension('EXT_float_blend');
    const hd = new Uint32Array(galaxy, 0, 4);
    [this.ns, this.ng, this.nd] = [hd[1], hd[2], hd[3]];
    let off = 16;
    const v7 = hd[0] === 0x36474147;            // r35 v7 'GAG6' (m81): as 'GAG4' + B's star gain term (9 floats) and glow floor (10 floats)
    const v4 = hd[0] === 0x34474147 || v7;      // r35 v4 'GAG4' (m81): + per star gain and kind (8 floats), + per glow floor (9 floats)
    if (v4) {
      const sf = v7 ? 9 : 8;
      const s8 = new Float32Array(galaxy, off, this.ns * sf);
      this.stars = new Float32Array(this.ns * 6);
      this.starG = new Float32Array(this.ns);
      this.starKind = new Uint8Array(this.ns);
      if (v7) this.starG2 = new Float32Array(this.ns);
      for (let i = 0; i < this.ns; i++) {
        for (let j = 0; j < 6; j++) this.stars[i * 6 + j] = s8[i * sf + j];
        this.starG[i] = s8[i * sf + 6];
        this.starKind[i] = s8[i * sf + 7];
        if (v7) this.starG2![i] = s8[i * sf + 8];
      }
      off += this.ns * sf * 4;
    } else {
      this.stars = new Float32Array(galaxy, off, this.ns * 6);
      off += this.ns * 24;
    }
    if (hd[0] === 0x33474147 || v4) {          // r35 'GAG3' (m81): each glow also carries its fade factor k (8 floats), kept apart
      const nf = v7 ? 10 : v4 ? 9 : 8;
      const g8 = new Float32Array(galaxy, off, this.ng * nf);
      this.gas = new Float32Array(this.ng * 7);
      this.gasK = new Float32Array(this.ng);
      if (v4) this.gasF = new Float32Array(this.ng);
      if (v7) this.gasF2 = new Float32Array(this.ng);
      for (let i = 0; i < this.ng; i++) {
        for (let j = 0; j < 7; j++) this.gas[i * 7 + j] = g8[i * nf + j];
        this.gasK[i] = g8[i * nf + 7];
        if (v4) this.gasF![i] = g8[i * nf + 8];
        if (v7) this.gasF2![i] = g8[i * nf + 9];
      }
      off += this.ng * nf * 4;
    } else {
      this.gas = new Float32Array(galaxy, off, this.ng * 7);
      off += this.ng * 28;
    }
    this.dust = new Float32Array(galaxy, off, this.nd * 5);
    const ns = this.ns;
    this.sx = new Float32Array(ns);
    this.sy = new Float32Array(ns);
    this.ax = new Float32Array(ns);
    this.ay = new Float32Array(ns);
    this.wr = new Float32Array(ns);
    this.wg = new Float32Array(ns);
    this.wb = new Float32Array(ns);
    this.sk = new Int32Array(ns);
    this.sn = new Int32Array(ns);
    this.nsBase = this.ns;
    this.ngBase = this.ng;
    this.ndBase = this.nd;

    this.pSplat = program(gl, SPLAT_VS, SPLAT_FS, 'splat');
    this.pBlur = program(gl, VS_FULL, BLUR_FS, 'blur');
    this.pUp = program(gl, VS_FULL, UPADD_FS, 'upadd');
    this.pComp = program(gl, VS_FULL, COMP_FS, 'comp');
    this.pGauss = program(gl, VS_FULL, GAUSS_FS, 'gauss');
    this.pStar = program(gl, VS_FULL, STAR_FS, 'star');
    this.pMask = program(gl, VS_FULL, MASK_FS, 'mask');
    this.pPlanet = program(gl, VS_FULL, PLANET_FS, 'planet');
    this.pArea = program(gl, VS_FULL, AREA_FS, 'area');
    this.pAddW = program(gl, VS_FULL, ADDW_FS, 'addw');
    this.pFinish = program(gl, VS_FULL, FINISH_FS, 'finish');
    this.pBokeh = program(gl, VS_FULL, BOKEH_FS, 'bokeh');
    this.pWave = program(gl, VS_FULL, WAVE_FS, 'wave');
    this.pGlyph = program(gl, VS_FULL, GLYPH_FS, 'glyph');
    const {W, H} = this;
    this.E = target(gl, W, H);
    this.O = [target(gl, W, H), target(gl, W, H)];
    this.full2 = target(gl, W, H);
    this.acc = target(gl, W, H);
    for (let d = 1; d <= 256; d *= 2) {
      const w = Math.ceil(W / d), h = Math.ceil(H / d);
      this.low.set(d, [target(gl, w, h), target(gl, w, h)]);
    }
    for (const [s] of BLOOM) {
      let d = 1;
      while (s / d > 4 && d < 64) d *= 2;
      if (d > 1 && !this.bloomT.has(d)) {
        const w = Math.floor(W / d), h = Math.floor(H / d);
        this.bloomT.set(d, [target(gl, w, H), target(gl, w, h), target(gl, w, h)]);
      }
    }
    this.vbo = gl.createBuffer()!;
    this.vao = gl.createVertexArray()!;
    gl.bindVertexArray(this.vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.vbo);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 20, 0);
    gl.enableVertexAttribArray(1);
    gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 20, 8);
    this.vaoFull = gl.createVertexArray()!;
    gl.bindVertexArray(null);
    this.strip = imageTexture(gl, strip, true);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.REPEAT);
    this.glimpse = imageTexture(gl, glimpse);
    if (strip2) {
      this.strip2 = imageTexture(gl, strip2, true);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.REPEAT);
    }
    if (marks) this.marks = imageTexture(gl, marks);
    if (hit) {
      this.hit = hit.D;
      this.sparksT = imageTexture(gl, hit.sparks);
      this.ui = new HitUI(gl, hit.D, hit.ui, this.W, this.H);
    }
    if (fall) this.fall = new Fall(gl, fall.D, fall.hf, fall.mist, fall.glyphs, this.W, this.H);
    if (open) {
      this.open = open.D;
      this.openA = imageTexture(gl, open.glyphs);
      this.openS = imageTexture(gl, open.shadow);
    }
  }

  /** r33 s2deep (ch2_concept/m33_s2_deep.py -> public/ch2final/s2/deep.bin, galaxy.bin's layout): the stream, the far stars, the small
   *  far galaxies, the far band and its lane, appended after the galaxy's own particles -- the same brush, times the row's deep weight */
  appendDeep(buf: ArrayBuffer) {
    const hd = new Uint32Array(buf, 0, 4), [ns2, ng2, nd2] = [hd[1], hd[2], hd[3]];
    let off = 16;
    const s2 = new Float32Array(buf, off, ns2 * 6);
    off += ns2 * 24;
    const g2 = new Float32Array(buf, off, ng2 * 7);
    off += ng2 * 28;
    const d2 = new Float32Array(buf, off, nd2 * 5);
    const cat = (a: Float32Array, b: Float32Array) => { const o = new Float32Array(a.length + b.length); o.set(a); o.set(b, a.length); return o; };
    this.stars = cat(this.stars.subarray(0, this.nsBase * 6), s2);
    this.gas = cat(this.gas.subarray(0, this.ngBase * 7), g2);
    this.dust = cat(this.dust.subarray(0, this.ndBase * 5), d2);
    this.ns = this.nsBase + ns2;
    this.ng = this.ngBase + ng2;
    this.nd = this.ndBase + nd2;
    const ns = this.ns;
    this.sx = new Float32Array(ns); this.sy = new Float32Array(ns); this.ax = new Float32Array(ns); this.ay = new Float32Array(ns);
    this.wr = new Float32Array(ns); this.wg = new Float32Array(ns); this.wb = new Float32Array(ns);
    this.sk = new Int32Array(ns); this.sn = new Int32Array(ns);
  }

  /** r32 reads (src/ch2r32/reads.ts): rewrites a row (S4's staggered matches, the arc round #02); unset = the rows as exported */
  rowOv: ((t: number, r: NebRow) => NebRow) | null = null;
  /** r33 s2 (src/ch2r32/s2.ts): the strip's character edges over one repeat, for the rows' per-character ring alpha (slot) */
  slotEdges: number[] | null = null;
  row(t: number): NebRow {
    const D = this.D, n = D.rows.length;
    // r33: between the two rows around t, not the nearest one. Under the r32 time map (x0.76-1.79 here) a 60 fps frame spans
    // 1.5-3.6 rows of 1/120 s, so the nearest row stepped 1 / 2 / 3 rows unevenly (x0.89: every 4th-5th frame half a step).
    // On a row (the 60 fps chapter: within 1e-3 of one) it is that row, so Chapter2 / Ch2Final render as before.
    const f = Math.min(n - 1, Math.max(0, (t - D.t0) / D.dt)), k = Math.round(f);
    let r: NebRow;
    if (Math.abs(f - k) < 1e-3) r = D.rows[k];
    else {
      const i0 = Math.floor(f);
      r = lerpRow(D.rows[i0], D.rows[Math.min(n - 1, i0 + 1)], f - i0);
    }
    return this.rowOv ? this.rowOv(t, r) : r;
  }

  private full(p: Prog) {
    const gl = this.gl;
    gl.useProgram(p.p);
    gl.bindVertexArray(this.vaoFull);
    return p;
  }

  private tex(unit: number, t: WebGLTexture, loc: WebGLUniformLocation | null) {
    const gl = this.gl;
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.uniform1i(loc, unit);
  }

  private draw() {
    this.gl.drawArrays(this.gl.TRIANGLES, 0, 3);
    this.stats.passes++;
  }

  private ensure(n: number) {
    if (this.buf.length < n) {
      let m = this.buf.length;
      while (m < n) m *= 2;
      this.buf = new Float32Array(m);
    }
  }

  /** one blurred, upsampled group (soft_layer) from buf[a .. b) (5 floats per point, already in the low grid) into E */
  private softGroup(a: number, b: number, li: number, dust: boolean) {
    const gl = this.gl, sig = SIG(li), d = DOWN(sig), [L0, L1] = this.low.get(d)!;
    clear(gl, L0);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    gl.useProgram(this.pSplat.p);
    gl.uniform2f(this.pSplat.u('uSize'), L0.w, L0.h);
    gl.bindVertexArray(this.vao);
    gl.drawArrays(gl.POINTS, a, b - a);
    gl.disable(gl.BLEND);
    const s = sig / d;
    let src = L0;
    if (s >= 0.3) {
      const R = cvRadius(s);
      for (const [dx, dy, dst] of [[1, 0, L1], [0, 1, L0]] as [number, number, Target][]) {
        bindTarget(gl, dst);
        const p = this.full(this.pBlur);
        this.tex(0, src.tex, p.u('uSrc'));
        gl.uniform2i(p.u('uDir'), dx, dy);
        gl.uniform1i(p.u('uR'), R);
        gl.uniform1f(p.u('uSig'), s);
        gl.uniform1i(p.u('uRefl'), 0);
        this.draw();
        src = dst;
      }
    }
    bindTarget(gl, this.E);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    const p = this.full(this.pUp);
    this.tex(0, src.tex, p.u('uLow'));
    gl.uniform2f(p.u('uLowSize'), src.w, src.h);
    gl.uniform1f(p.u('uD'), d);
    gl.uniform1f(p.u('uH'), this.H);
    gl.uniform1i(p.u('uDust'), dust ? 1 : 0);
    this.draw();
    gl.disable(gl.BLEND);
  }

  /** the exposed galaxy (render_galaxy × exposure) into O[result] */
  private galaxy(t: number, r1: NebRow, r0: NebRow): number {
    const gl = this.gl, {W, H} = this, D = this.D, K = D.K;
    const t0 = performance.now();
    const F = r1.F, F0 = r0.F, W2 = W / 2, H2 = H / 2;
    const [cx, cy, cz] = r1.C, [rx, ry, rz] = r1.r, [ux, uy, uz] = r1.u, [fx, fy, fz] = r1.f;
    const [qx, qy, qz] = r0.C, [r0x, r0y, r0z] = r0.r, [u0x, u0y, u0z] = r0.u, [f0x, f0y, f0z] = r0.f;
    // r30 续 27: a linear camera (F5's band, final30_fall.LinCam): screen = (r, u)·d / f·d with F; depth along fz; sizes / brightness with Fs
    const lin = !!r1.fz, Fs = lin ? (r1.Fs as number) : F;
    const [zx, zy, zw] = lin ? (r1.fz as number[]) : r1.f, [z0x, z0y, z0w] = lin ? (r0.fz as number[]) : r0.f;
    const zn = r1.znear, soft2 = r1.soft * r1.soft, [sn0, sn1] = r1.star_near, [zt, pmin] = r1.star_thin, ex = r1.expo;
    const lz0 = Math.log(D.z0), dl = (Math.log(D.z1) - lz0) / K;
    const thinDz = (Math.hypot(r1.C[0] - r0.C[0], r1.C[1] - r0.C[1], r1.C[2] - r0.C[2]) / D.shutter) * (D.thin_tau ?? 0.15);
    const slice = (z: number) => {
      const k = Math.floor((Math.log(z) - lz0) / dl);
      return k < 0 ? 0 : k > K - 1 ? K - 1 : k;
    };
    const smooth = (a: number, b: number, x: number) => {
      const s = Math.min(1, Math.max(0, (x - a) / (b - a)));
      return s * s * (3 - 2 * s);
    };
    // ---- stars: visible ones, their streak (tail at t − shutter, head at t) and slice
    const S = this.stars;
    const cnt = new Int32Array(K + 1);
    let nv = 0;
    const kw = r1.star_gain * Fs * Fs * ex;
    const xw = r1.deep ?? 0, nsL = xw > 0 ? this.ns : this.nsBase, ngL = xw > 0 ? this.ng : this.ngBase, ndL = xw > 0 ? this.nd : this.ndBase;   // r33 s2deep
    // r35 v4 m81: the stars' LOD by depth (concept.render_e's lod / lod_fade / near_win); F5's band: near-only stars skipped, no LOD
    const sKind = this.lod && this.starKind ? this.starKind : null, sG = this.starG, nsB = this.nsBase;
    const [ls0, ls1] = this.lod?.star ?? [0, 1], [lf0, lf1] = this.lod?.fade ?? [0, 1], [ln0, ln1] = this.lod?.near ?? [0, 1];
    // r35 v7 m81: B's weight at this camera by the lens's distance to the target (concept.render_e's lod_gate_win); off on F5's band
    const lgt = this.lod?.gate, lT = this.lod?.T, [lm0, lm1] = this.lod?.mid ?? [0, 1];
    let ga = 0;
    if (this.lod?.mid && lgt && lT && !lin) {
      const dT = Math.hypot(cx - lT[0], cy - lT[1], cz - lT[2]);
      ga = smooth(lgt[0], lgt[1], dT) * (lgt.length >= 4 ? 1 - smooth(lgt[2], lgt[3], dT) : 1);
    }
    const sG2 = ga > 0 ? this.starG2 : null;
    for (let i = 0; i < nsL; i++) {
      const o = i * 6;
      const px = S[o] - cx, py = S[o + 1] - cy, pz = S[o + 2] - cz;
      const z = px * zx + py * zy + pz * zw;
      if (!(z > zn)) continue;
      let lw = 1;
      if (sKind && i < nsB) {
        const kd = sKind[i];
        if (lin) {
          if (kd >= 2) continue;
        } else if (kd === 2) {
          lw = 1 - smooth(ln0, ln1, z);
          if (!(lw > 0)) continue;
        } else if (kd === 3) {                  // r35 v9: the floor (the film's own outer stars): only with B's gate, inside B's window,
          lw = ga > 0 ? ga * (1 - smooth(lm0, lm1, z)) * smooth(ln0, ln1, z) : 0;    // handing over to the near layer
          if (!(lw > 0)) continue;
        } else {
          const g = sG![i];
          if (sG2) {                            // r35 v7: blended with B's mid-range gain (window lod.mid) by the gate
            const g2 = sG2[i];
            lw = 1 + (g - 1) * (1 - smooth(ls0, ls1, z)) * (1 - ga) + (g2 !== 0 ? g2 * ga * (1 - smooth(lm0, lm1, z)) : 0);
          } else if (g !== 1) lw = 1 + (g - 1) * (1 - smooth(ls0, ls1, z));
          if (kd === 1) {
            lw *= smooth(lf0, lf1, z);
            if (!(lw > 0)) continue;
          }
        }
      }
      const den = lin ? px * fx + py * fy + pz * fz : z;
      if (lin && !(den > 1e-3)) continue;
      const bx = W2 + (F * (px * rx + py * ry + pz * rz)) / den, by = H2 - (F * (px * ux + py * uy + pz * uz)) / den;
      const headIn = bx > -60 && bx < W + 60 && by > -60 && by < H + 60;
      // thinned by a hash (kept while z > zt·sqrt(hash), always when hash < pmin), each star fading over thinDz centred on its
      // threshold instead of switching off (final30_nebula.THIN_TAU)
      const hs = ((i * 2654435761) % 1000003) / 1000003;
      const zth = hs < pmin ? 0 : zt * Math.sqrt(hs);
      const mth = i >= this.nsBase ? 1 : zth <= 0 ? 1 : smooth(zth - thinDz / 2, zth + thinDz / 2, z);
      if (!(mth > 0)) continue;
      const pa = S[o] - qx, pb = S[o + 1] - qy, pc = S[o + 2] - qz;
      const az = pa * z0x + pb * z0y + pc * z0w;
      if (!(az > zn)) continue;
      const aden = lin ? pa * f0x + pb * f0y + pc * f0z : az;
      if (lin && !(aden > 1e-3)) continue;
      const axx = W2 + (F0 * (pa * r0x + pb * r0y + pc * r0z)) / aden, ayy = H2 - (F0 * (pa * u0x + pb * u0y + pc * u0z)) / aden;
      // kept while either end of its streak is within the margin (final30_nebula.render_galaxy_e)
      if (!headIn && !(axx > -60 && axx < W + 60 && ayy > -60 && ayy < H + 60)) continue;
      const w = (kw / (z * z + soft2)) * smooth(sn0, sn1, z) * mth * (i >= this.nsBase ? xw : 1) * lw;
      const k = slice(z);
      const L = Math.hypot(bx - axx, by - ayy);
      let n = Math.ceil(L / 0.7);
      n = n < 1 ? 1 : n > 600 ? 600 : n;
      this.sx[nv] = bx;
      this.sy[nv] = by;
      this.ax[nv] = axx;
      this.ay[nv] = ayy;
      this.wr[nv] = w * S[o + 3];
      this.wg[nv] = w * S[o + 4];
      this.wb[nv] = w * S[o + 5];
      this.sk[nv] = k;
      this.sn[nv] = n;
      cnt[k + 1] += n;
      nv++;
    }
    for (let k = 0; k < K; k++) cnt[k + 1] += cnt[k];
    const nsamp = cnt[K];
    // ---- gas and dust: visible ones, grouped by (slice, level), already in their level's low grid
    const G = this.gas, Dd = this.dust;
    const gkey = new Int32Array(this.ng), dkey = new Int32Array(this.nd);
    const gcnt = new Int32Array(K * NL + 1), dcnt = new Int32Array(K * NL + 1);
    const gg = r1.gas_gain * Fs * Fs * ex, [gn0, gn1] = r1.gas_near, kap = r1.kappa * Fs * Fs;
    const levelOf = (sg: number) => {
      const lev = Math.round(Math.log2(Math.max(sg, 0.5)) * 2) / 2;
      if (lev >= LOG2_MAX) return 20;
      return lev < -1 ? 0 : Math.round((lev + 1) * 2);
    };
    let ngv = 0, ndv = 0;
    const gNearBand = lin && this.lod ? this.gasF : null;       // r35 v5 m81: F5's band skips the near-only glows (negative floor)
    for (let i = 0; i < ngL; i++) {
      const o = i * 7;
      const px = G[o] - cx, py = G[o + 1] - cy, pz = G[o + 2] - cz;
      const z = px * zx + py * zy + pz * zw;
      gkey[i] = -1;
      if (!(z > zn)) continue;
      if (gNearBand && i < this.ngBase && gNearBand[i] < 0) continue;
      const den = lin ? px * fx + py * fy + pz * fz : z;
      if (lin && !(den > 1e-3)) continue;
      const gs = (G[o + 6] * Fs) / Math.max(z, 1e-3);
      const gx = W2 + (F * (px * rx + py * ry + pz * rz)) / den, gy = H2 - (F * (px * ux + py * uy + pz * uz)) / den;
      if (!(gx > -3 * gs - 20 && gx < W + 3 * gs + 20 && gy > -3 * gs - 20 && gy < H + 3 * gs + 20)) continue;
      const key = slice(z) * NL + levelOf(gs);
      gkey[i] = key;
      gcnt[key + 1]++;
      ngv++;
    }
    for (let i = 0; i < ndL; i++) {
      const o = i * 5;
      const px = Dd[o] - cx, py = Dd[o + 1] - cy, pz = Dd[o + 2] - cz;
      const z = px * zx + py * zy + pz * zw;
      dkey[i] = -1;
      if (!(z > zn)) continue;
      const den = lin ? px * fx + py * fy + pz * fz : z;
      if (lin && !(den > 1e-3)) continue;
      const ds = (Dd[o + 4] * Fs) / Math.max(z, 1e-3);
      const dx = W2 + (F * (px * rx + py * ry + pz * rz)) / den, dy = H2 - (F * (px * ux + py * uy + pz * uz)) / den;
      if (!(dx > -3 * ds - 20 && dx < W + 3 * ds + 20 && dy > -3 * ds - 20 && dy < H + 3 * ds + 20)) continue;
      const key = slice(z) * NL + levelOf(ds);
      dkey[i] = key;
      dcnt[key + 1]++;
      ndv++;
    }
    for (let k = 0; k < K * NL; k++) {
      gcnt[k + 1] += gcnt[k];
      dcnt[k + 1] += dcnt[k];
    }
    const gBase = nsamp, dBase = nsamp + ngv;
    this.ensure((nsamp + ngv + ndv) * 5);
    const B = this.buf;
    // stars -> samples (streak_samples: t = (j + 0.5) / n, profile (0.35 + 0.65 t) / 0.675, weight / n)
    const pos = cnt.slice(0, K);
    for (let v = 0; v < nv; v++) {
      const n = this.sn[v], k = this.sk[v];
      let o = pos[k] * 5;
      pos[k] += n;
      const x0 = this.ax[v], y0 = this.ay[v], dxs = this.sx[v] - x0, dys = this.sy[v] - y0;
      const r = this.wr[v], g = this.wg[v], b = this.wb[v];
      for (let j = 0; j < n; j++) {
        const tt = (j + 0.5) / n, pr = (0.35 + 0.65 * tt) / 0.675 / n;
        B[o] = x0 + tt * dxs;
        B[o + 1] = y0 + tt * dys;
        B[o + 2] = r * pr;
        B[o + 3] = g * pr;
        B[o + 4] = b * pr;
        o += 5;
      }
    }
    const gpos = gcnt.slice(0, K * NL), dpos = dcnt.slice(0, K * NL);
    const gres = this.gasRes && this.gasK ? this.gasRes : null, gk = this.gasK;
    const gfl = this.lod && !lin ? this.gasF : null, [lg0, lg1] = this.lod?.gas ?? [0, 1];    // r35 v4 m81: the glows' floors near the lens
    const gf2 = ga > 0 ? this.gasF2 : null;     // r35 v7 m81: B's glow floors (only while the gate is on)
    for (let i = 0; i < ngL; i++) {
      const key = gkey[i];
      if (key < 0) continue;
      const o = i * 7, li = key % NL, d = DOWN(SIG(li));
      const px = G[o] - cx, py = G[o + 1] - cy, pz = G[o + 2] - cz;
      const z = px * zx + py * zy + pz * zw, den = lin ? px * fx + py * fy + pz * fz : z;
      let w = ((gg / (z * z)) * smooth(gn0, gn1, z) / (d * d)) * (i >= this.ngBase ? xw : 1);
      if (gfl && i < this.ngBase) {
        const f = gfl[i];
        if (f !== 1) {
          const s = smooth(lg0, lg1, z);
          w *= f >= 0 ? f + (1 - f) * s : 1 - s;     // r35 v5: a negative floor = a near-only glow (the film's own target glow)
        }
      }
      if (gf2 && i < this.ngBase) {             // r35 v7: B's floor for the arms 60-125 gu from the lens, by the gate
        const f2r = gf2[i];
        if (f2r !== 1) {
          const f2 = 1 - ga * (1 - f2r);
          w *= f2 + (1 - f2) * smooth(lm0, lm1, z);
        }
      }
      if (gres && i < this.ngBase) {            // r35 m81: an unresolved glow seen from a few of its widths gives way to the stars
        const s = G[o + 6] * gk![i];
        w *= smooth(gres[0] * s, gres[1] * s, z);
      }
      let p = (gBase + gpos[key]++) * 5;
      B[p++] = (W2 + (F * (px * rx + py * ry + pz * rz)) / den) / d;
      B[p++] = (H2 - (F * (px * ux + py * uy + pz * uz)) / den) / d;
      B[p++] = w * G[o + 3];
      B[p++] = w * G[o + 4];
      B[p] = w * G[o + 5];
    }
    for (let i = 0; i < ndL; i++) {
      const key = dkey[i];
      if (key < 0) continue;
      const o = i * 5, li = key % NL, d = DOWN(SIG(li));
      const px = Dd[o] - cx, py = Dd[o + 1] - cy, pz = Dd[o + 2] - cz;
      const z = px * zx + py * zy + pz * zw, den = lin ? px * fx + py * fy + pz * fz : z;
      let p = (dBase + dpos[key]++) * 5;
      B[p++] = (W2 + (F * (px * rx + py * ry + pz * rz)) / den) / d;
      B[p++] = (H2 - (F * (px * ux + py * uy + pz * uz)) / den) / d;
      B[p++] = (((Dd[o + 3] * kap) / (z * z)) * smooth(gn0, gn1, z) / (d * d)) * (i >= this.ndBase ? xw : 1);
      B[p++] = 0;
      B[p] = 0;
    }
    this.stats.samples = nsamp;
    this.stats.gas = ngv;
    this.stats.dust = ndv;
    this.stats.cpuMs = performance.now() - t0;
    gl.bindBuffer(gl.ARRAY_BUFFER, this.vbo);
    gl.bufferData(gl.ARRAY_BUFFER, B.subarray(0, (nsamp + ngv + ndv) * 5), gl.STREAM_DRAW);
    // ---- slices, far to near
    let cur = 0;
    clear(gl, this.O[0]);
    for (let k = K - 1; k >= 0; k--) {
      const s0 = cnt[k], s1 = cnt[k + 1];
      let any = s1 > s0;
      for (let li = 0; li < NL && !any; li++) any = gcnt[k * NL + li + 1] > gcnt[k * NL + li] || dcnt[k * NL + li + 1] > dcnt[k * NL + li];
      if (!any) continue;
      clear(gl, this.E);
      if (s1 > s0) {
        bindTarget(gl, this.E);
        gl.enable(gl.BLEND);
        gl.blendFunc(gl.ONE, gl.ONE);
        gl.useProgram(this.pSplat.p);
        gl.uniform2f(this.pSplat.u('uSize'), W, H);
        gl.bindVertexArray(this.vao);
        gl.drawArrays(gl.POINTS, s0, s1 - s0);
        gl.disable(gl.BLEND);
      }
      for (let li = 0; li < NL; li++) {
        const a = gcnt[k * NL + li], b = gcnt[k * NL + li + 1];
        if (b > a) this.softGroup(gBase + a, gBase + b, li, false);
        const c = dcnt[k * NL + li], e = dcnt[k * NL + li + 1];
        if (e > c) this.softGroup(dBase + c, dBase + e, li, true);
      }
      bindTarget(gl, this.O[1 - cur]);
      const p = this.full(this.pComp);
      this.tex(0, this.O[cur].tex, p.u('uOut'));
      this.tex(1, this.E.tex, p.u('uE'));
      gl.uniform3f(p.u('uK'), this.kRGB[0], this.kRGB[1], this.kRGB[2]);
      this.draw();
      cur = 1 - cur;
    }
    return cur;
  }

  private rect(x0: number, y0: number, x1: number, y1: number) {
    const gl = this.gl;
    gl.enable(gl.SCISSOR_TEST);
    gl.scissor(x0, this.H - y1, Math.max(0, x1 - x0), Math.max(0, y1 - y0));
  }

  private gauss(cxp: number, cyp: number, sig: number, col: number[], amp: number) {
    const gl = this.gl, r = Math.trunc(sig * 4 + 2);
    const x0 = Math.max(0, Math.trunc(cxp - r)), x1 = Math.min(this.W, Math.trunc(cxp + r + 1));
    const y0 = Math.max(0, Math.trunc(cyp - r)), y1 = Math.min(this.H, Math.trunc(cyp + r + 1));
    if (x0 >= x1 || y0 >= y1) return;
    this.rect(x0, y0, x1, y1);
    const p = this.full(this.pGauss);
    gl.uniform2f(p.u('uC'), cxp, cyp);
    gl.uniform1f(p.u('uSig'), sig);
    gl.uniform3f(p.u('uCol'), col[0] * amp, col[1] * amp, col[2] * amp);
    gl.uniform1f(p.u('uH'), this.H);
    this.draw();
    gl.disable(gl.SCISSOR_TEST);
  }

  private star(cxp: number, cyp: number, col: number[], o: {amp: number; core: number; halo: number; spikes: number; spikeLen: number; ana: number; anaLen: number; angle: number; nspk?: number}) {
    const gl = this.gl;
    const R = Math.max(Math.trunc(o.halo * 3 * 4 + 2), Math.trunc(Math.max(o.spikeLen, o.anaLen) + 4));
    const x0 = Math.max(0, Math.trunc(cxp - R)), x1 = Math.min(this.W, Math.trunc(cxp + R + 1));
    const y0 = Math.max(0, Math.trunc(cyp - R)), y1 = Math.min(this.H, Math.trunc(cyp + R + 1));
    if (x0 >= x1 || y0 >= y1) return;
    this.rect(x0, y0, x1, y1);
    const p = this.full(this.pStar);
    gl.uniform2f(p.u('uC'), cxp, cyp);
    gl.uniform3f(p.u('uCol'), col[0], col[1], col[2]);
    gl.uniform3fv(p.u('uAnaCol'), hexlin('#AFC0FF'));
    gl.uniform1f(p.u('uAmp'), o.amp);
    gl.uniform1f(p.u('uCore'), o.core);
    gl.uniform1f(p.u('uHalo'), o.halo);
    gl.uniform1f(p.u('uSpikes'), o.spikes);
    gl.uniform1f(p.u('uSpikeLen'), Math.max(o.spikeLen, 1e-3));
    gl.uniform1f(p.u('uAna'), o.ana);
    gl.uniform1f(p.u('uAnaLen'), Math.max(o.anaLen, 1e-3));
    gl.uniform1f(p.u('uAngle'), o.angle);
    gl.uniform1i(p.u('uNspk'), o.nspk ?? 4);
    gl.uniform1f(p.u('uH'), this.H);
    this.draw();
    gl.disable(gl.SCISSOR_TEST);
  }

  private project(r: NebRow, P: number[]): [number, number, number] {
    const d = [P[0] - r.C[0], P[1] - r.C[1], P[2] - r.C[2]];
    const z = d[0] * r.f[0] + d[1] * r.f[1] + d[2] * r.f[2];
    const zz = Math.abs(z) < 1e-6 ? 1e-6 : z;
    return [this.W / 2 + (r.F * (d[0] * r.r[0] + d[1] * r.r[1] + d[2] * r.r[2])) / zz, this.H / 2 - (r.F * (d[0] * r.u[0] + d[1] * r.u[1] + d[2] * r.u[2])) / zz, z];
  }

  private planet(r: NebRow) {
    const gl = this.gl, D = this.D, ps = r.ps ?? 1, halo = 0.3;
    if (ps <= 0.015) return;                   // r30 续 26: merged into #02
    const Rp = D.R * ps;
    const [px, py, pz] = this.project(r, r.P);
    const dist = Math.hypot(r.P[0] - r.C[0], r.P[1] - r.C[1], r.P[2] - r.C[2]);
    const rpx = r.F * Math.tan(Math.asin(Math.min(0.999, Rp / dist)));
    let ext = rpx * (1 + 4 * halo) * 1.05;
    const rout = 1.68 * Rp, rin = 1.36 * Rp;
    ext = Math.max(ext, ((r.F * rout) / Math.max(pz - rout, 0.05)) * 1.1);
    const x0 = Math.trunc(Math.max(0, px - ext - 4)), x1 = Math.trunc(Math.min(this.W, px + ext + 4));
    const y0 = Math.trunc(Math.max(0, py - ext - 4)), y1 = Math.trunc(Math.min(this.H, py + ext + 4));
    if (x0 >= x1 || y0 >= y1) return;
    this.rect(x0, y0, x1, y1);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);         // hdr·(1 − A) + Cpm
    const slotOn = !!(r.slot && this.slotEdges);
    const RM = this.s3fx?.rim, rb = RM && !slotOn ? r.rimb ?? 0 : 0, rimOn = rb > 1e-4;   // r34 s3fx: lit from behind
    const p = this.full(slotOn ? (this.pPlanetSlot ??= program(gl, VS_FULL, PLANET_FS_SLOT, 'planet slot'))
      : rimOn ? (this.pPlanetRim ??= program(gl, VS_FULL, PLANET_FS_RIM, 'planet rim')) : this.pPlanet);
    const v3 = (n: string, v: number[]) => gl.uniform3f(p.u(n), v[0], v[1], v[2]);
    const nrm = (v: number[]) => {
      const l = Math.hypot(v[0], v[1], v[2]);
      return v.map((x) => x / l);
    };
    v3('uC', r.C);
    v3('uR', r.r);
    v3('uU', r.u);
    v3('uF', r.f);
    v3('uP', r.P);
    v3('uLb', nrm(r.Lb));
    v3('uLcol', r.lcol);
    v3('uRim', hexlin('#ECE6FF'));
    v3('uFill', nrm([0, 1, 2].map((i) => r.r[i] * -0.6 + r.u[i] * 0.4 - r.f[i] * 0.7)));
    v3('uN', r.n);
    v3('uE1', r.e1);
    v3('uE2', r.e2);
    gl.uniform1f(p.u('uFoc'), r.F);
    gl.uniform1f(p.u('uW'), this.W);
    gl.uniform1f(p.u('uH'), this.H);
    gl.uniform1f(p.u('uRp'), Rp);
    gl.uniform1f(p.u('uHalo'), halo);
    gl.uniform1f(p.u('uHaloAmp'), r.halo_amp);
    gl.uniform1f(p.u('uFillAmp'), r.fill_amp);
    gl.uniform1f(p.u('uRin'), rin);
    gl.uniform1f(p.u('uRout'), rout);
    gl.uniform1f(p.u('uPhase'), r.ring_phase);
    gl.uniform1f(p.u('uAmp'), r.ring_amp);
    gl.uniform1f(p.u('uBandAmp'), r.band_amp);
    gl.uniform1f(p.u('uBack'), r.back);
    gl.uniform1f(p.u('uBlur'), r.ring_blur);
    gl.uniform1f(p.u('uBlur2'), this.strip2 ? r.ring_blur2 ?? 0 : 0);
    gl.uniform1f(p.u('uRingA'), (r.ring_a ?? 1) * (r.ring_in ?? 1));
    if (slotOn) {                                          // r33 s2: one character per word as it lands
      gl.uniform1fv(p.u('uSlot'), new Float32Array(r.slot!));
      gl.uniform1fv(p.u('uSlotEdge'), new Float32Array(this.slotEdges!));
    }
    if (rimOn) {                                           // r34 s3fx: the rim and halo of light from behind, the fill turned down
      const k = RM!.amp * rb, lc = r.lcol;                // in the light's own colour
      gl.uniform3f(p.u('uBk'), RM!.col[0] * lc[0] * k, RM!.col[1] * lc[1] * k, RM!.col[2] * lc[2] * k);
      gl.uniform1f(p.u('uBkP'), RM!.pow);
      gl.uniform1f(p.u('uBkW'), RM!.wid);
      gl.uniform1f(p.u('uBkH'), RM!.halo);
      gl.uniform1f(p.u('uFillK'), 1 - (1 - RM!.fillk) * Math.min(1, rb));
    }
    this.tex(0, this.strip, p.u('uStrip'));
    this.tex(1, this.strip2 ?? this.strip, p.u('uStrip2'));
    gl.uniform2f(p.u('uStripSize'), D.ring_strip[1], D.ring_strip[0]);
    this.draw();
    gl.disable(gl.BLEND);
    gl.disable(gl.SCISSOR_TEST);
  }

  private sprites(t: number, r: NebRow) {
    const gl = this.gl, D = this.D;
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    const fa = 1 - (r.f3 ?? 0);                 // r30 续 25: F1's foreground stars fade out by F3 (final30_nebula.sprites_at)
    for (const st of D.fg) {
      const [x, y, z] = this.project(r, [r.C[0] + st.d[0] * 1e4, r.C[1] + st.d[1] * 1e4, r.C[2] + st.d[2] * 1e4]);
      if (z <= 0 || fa <= 1e-4) continue;
      const a = st.a;
      this.star(x, y, hexlin(st.col), {amp: a * 0.35 * fa, core: 1.4, halo: 5, spikes: 0.22 * a * fa, spikeLen: 14 + 34 * a, ana: 0, anaLen: 300, angle: (12 * Math.PI) / 180});
    }
    const fade = sstep(D.fly_fade[0], D.fly_fade[1], t);
    const [gw, gh] = D.glimpse;
    D.fly.forEach((fl, k) => {
      const tk = fl[0], nr = Math.exp(-((t - tk) ** 2) / (2 * 0.12 * 0.12)) * fade;
      if (nr < 1e-3) return;
      const [x, y, z] = this.project(r, fl.slice(1));
      if (z <= 0.05) return;
      const col = hexlin(k % 3 === 2 ? '#FFF2D8' : '#DCE2FF');
      this.star(x, y, col, {amp: 1.6 * nr, core: 2.7, halo: 16, spikes: 0.5 * nr, spikeLen: 150 * nr, ana: 0.25 * nr, anaLen: 520 * nr, angle: (8 * Math.PI) / 180});
      if (Math.abs(t - tk) < 0.05) {
        const ox = Math.trunc(x - 150), oy = Math.trunc(y + 18);
        const x0 = Math.max(0, ox), x1 = Math.min(this.W, ox + gw), y0 = Math.max(0, oy), y1 = Math.min(this.H, oy + gh);
        if (x0 < x1 && y0 < y1) {
          this.rect(x0, y0, x1, y1);
          const p = this.full(this.pMask);
          this.tex(0, this.glimpse, p.u('uMask'));
          gl.uniform2i(p.u('uOrg'), ox, oy);
          gl.uniform1i(p.u('uRow0'), k * gh);
          gl.uniform2i(p.u('uMsz'), gw, gh);
          const c = hexlin('#E6EBFF');
          gl.uniform3f(p.u('uCol'), c[0] * 0.12, c[1] * 0.12, c[2] * 0.12);
          gl.uniform1f(p.u('uH'), this.H);
          this.draw();
          gl.disable(gl.SCISSOR_TEST);
        }
      }
    });
    gl.disable(gl.BLEND);
  }

  /** r30 续 25 (final30_nebula.cluster_at): F3's #02 / #07 and the glyph marks in the 9 nearest cluster stars, × the F2 → F3 weight */
  private cluster(r: NebRow) {
    const gl = this.gl, F3 = this.D.f3, w = r.f3 ?? 0;
    if (!F3 || w <= 1e-4) return;
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    // final30_hit.star02_07: F3's #02 (gone at the hit) and #07 (F3's -> F4's after the graze, a 0.2 s flash on it)
    const a02 = w * (1 - (r.ign ?? 0));
    let [x, y, z] = this.project(r, F3.p02);
    if (z > 0.05 && a02 > 1e-4) this.star(x, y, hexlin('#FFE0A8'), {amp: 0.9 * a02, core: 2.0, halo: 9.0, spikes: 0.25 * a02, spikeLen: 40.0, ana: 0, anaLen: 0, angle: (10 * Math.PI) / 180});
    [x, y, z] = this.project(r, F3.p07);
    const s7 = r.s7 ?? 0, g7 = r.graze ?? 0;
    if (z > 0.05) {
      this.star(x, y, hexlin('#FFE6C0'), {amp: (0.7 + 0.4 * s7 + 1.2 * g7) * w, core: 1.9 + 0.1 * s7, halo: 8.0 + 2.0 * s7, spikes: (0.2 + 0.1 * s7 + 0.3 * g7) * w,
        spikeLen: 34.0 + 16.0 * s7, ana: 0, anaLen: 0, angle: (10 * Math.PI) / 180});
    }
    const wm = w * (r.hfade ?? 1);             // the glyph marks fade at the hit
    if (this.marks && wm > 1e-4) {
      const [mw, mh] = F3.mark, c = hexlin('#FFE0A8');
      F3.marks.forEach((P, i) => {
        const [x, y, z] = this.project(r, P);
        if (z <= 0.05) return;
        const ox = Math.trunc(x + 7), oy = Math.trunc(y - 5);
        const x0 = Math.max(0, ox), x1 = Math.min(this.W, ox + mw), y0 = Math.max(0, oy), y1 = Math.min(this.H, oy + mh);
        if (x0 >= x1 || y0 >= y1) return;
        this.rect(x0, y0, x1, y1);
        const p = this.full(this.pMask);
        this.tex(0, this.marks!, p.u('uMask'));
        gl.uniform2i(p.u('uOrg'), ox, oy);
        gl.uniform1i(p.u('uRow0'), i * mh);
        gl.uniform2i(p.u('uMsz'), mw, mh);
        gl.uniform3f(p.u('uCol'), c[0] * 0.14 * wm, c[1] * 0.14 * wm, c[2] * 0.14 * wm);
        gl.uniform1f(p.u('uH'), this.H);
        this.draw();
        gl.disable(gl.SCISSOR_TEST);
      });
    }
    gl.disable(gl.BLEND);
  }

  /** the planet's position at any time (linear between the 120 Hz rows; final30_nebula.planet_path) */
  private planetAt(tq: number): number[] {
    const D = this.D, j = (tq - D.t0) / D.dt;
    const k = Math.min(D.rows.length - 2, Math.max(0, Math.floor(j))), f = j - k;
    const a = D.rows[k].P, b = D.rows[k + 1].P;
    return [a[0] * (1 - f) + b[0] * f, a[1] * (1 - f) + b[1] * f, a[2] * (1 - f) + b[2] * f];
  }

  /** F3's wake (final30_nebula.wake_at): 5 lines along the planet's own path, splatted, blurred 1.5 px (reflect-101), added to hdr */
  private wake(t: number, r: NebRow, hdr: Target) {
    const gl = this.gl, F3 = this.D.f3, w = (r.f3 ?? 0) * (r.trail_a ?? 1), {W, H} = this;
    if (!F3 || w <= 1e-4) return;
    const col = hexlin('#CFC6FF'), N = 200, B = this.buf;
    // r30 续 26: after the hit the wake stays where the planet went in and becomes F4's trail (side lines go, the centre reaches back 0.55 s)
    const m = r.trail_m ?? 0, te = Math.min(t, this.D.keys.T_HIT ?? 1e9), WT = F3.wake_t;
    let n = 0;
    for (let k = 0; k < 5; k++) {
      const ox = (k - 2) * 3.5;
      const dur = k === 2 ? WT + (0.55 - WT) * m : (WT * (260 - 25 * Math.abs(k - 2))) / 260;
      const amp = k === 2 ? 0.06 + (0.05 - 0.06) * m : 0.06 * 0.45 * (1 - m);
      if (amp <= 0) continue;
      const pts: number[][] = [];
      let ok = true;
      for (let j = 0; j < N; j++) {
        const xs = j === N - 1 ? 1 : j * (1 / (N - 1));
        const q = this.project(r, this.planetAt(te - xs * dur));
        if (!(q[2] > 0.05)) ok = false;
        pts.push([q[0], q[1], amp * Math.pow(1 - xs, 1.5) * w]);
      }
      if (!ok) continue;
      for (const [x, y, a] of pts) {
        const o = n * 5;
        B[o] = x + ox;
        B[o + 1] = y + ox * 0.3;
        B[o + 2] = col[0] * a;
        B[o + 3] = col[1] * a;
        B[o + 4] = col[2] * a;
        n++;
      }
    }
    if (!n) return;
    gl.bindBuffer(gl.ARRAY_BUFFER, this.vbo);
    gl.bufferData(gl.ARRAY_BUFFER, B.subarray(0, n * 5), gl.STREAM_DRAW);
    clear(gl, this.E);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    gl.useProgram(this.pSplat.p);
    gl.uniform2f(this.pSplat.u('uSize'), W, H);
    gl.bindVertexArray(this.vao);
    gl.drawArrays(gl.POINTS, 0, n);
    gl.disable(gl.BLEND);
    const R = cvRadius(1.5);
    for (const [dx, dy, src, dst] of [[1, 0, this.E, this.full2], [0, 1, this.full2, this.E]] as [number, number, Target, Target][]) {
      bindTarget(gl, dst);
      const p = this.full(this.pBlur);
      this.tex(0, src.tex, p.u('uSrc'));
      gl.uniform2i(p.u('uDir'), dx, dy);
      gl.uniform1i(p.u('uR'), R);
      gl.uniform1f(p.u('uSig'), 1.5);
      gl.uniform1i(p.u('uRefl'), 1);
      this.draw();
    }
    bindTarget(gl, hdr);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    const p = this.full(this.pAddW);
    this.tex(0, this.E.tex, p.u('uSrc'));
    gl.uniform1f(p.u('uW'), 1);
    gl.uniform2f(p.u('uSize'), W, H);
    this.draw();
    gl.disable(gl.BLEND);
  }

  /** F3's three bokeh (final30_nebula.bokeh_at): near stars, radius K |1/z − 1/z_cluster|, frames.bokeh's disc and rim */
  private bokeh(r: NebRow) {
    const gl = this.gl, F3 = this.D.f3, a = r.bokeh ?? 0, {W, H} = this;
    if (!F3 || a <= 1e-4) return;
    const T = this.D.T, zf = (T[0] - r.C[0]) * r.f[0] + (T[1] - r.C[1]) * r.f[1] + (T[2] - r.C[2]) * r.f[2];
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    for (const bk of F3.bokeh) {
      const [x, y, z] = this.project(r, bk.p);
      if (!(z > 0.05)) continue;
      const rad = bk.k * Math.abs(1 / z - 1 / zf), R = Math.trunc(rad + 4);
      const x0 = Math.max(0, Math.trunc(x - R)), x1 = Math.min(W, Math.trunc(x + R)), y0 = Math.max(0, Math.trunc(y - R)), y1 = Math.min(H, Math.trunc(y + R));
      if (x0 >= x1 || y0 >= y1) continue;
      this.rect(x0, y0, x1, y1);
      const p = this.full(this.pBokeh);
      const c = hexlin(bk.col);
      gl.uniform2f(p.u('uC'), x, y);
      gl.uniform1f(p.u('uR'), rad);
      gl.uniform1f(p.u('uRim'), 0.35);
      gl.uniform1f(p.u('uH'), H);
      gl.uniform3f(p.u('uCol'), c[0] * 0.018 * a, c[1] * 0.018 * a, c[2] * 0.018 * a);
      this.draw();
      gl.disable(gl.SCISSOR_TEST);
    }
    gl.disable(gl.BLEND);
  }

  /** core.bloom's acc (Σ w · blurred) into this.acc */
  private bloom(src: Target) {
    const gl = this.gl, {W, H} = this;
    clear(gl, this.acc);
    for (const [s, w] of BLOOM) {
      let d = 1;
      while (s / d > 4 && d < 64) d *= 2;
      let small = src;
      let A: Target, B: Target;
      if (d > 1) {
        const [X, S1, S2] = this.bloomT.get(d)!;
        bindTarget(gl, X);                     // INTER_AREA: x, then y
        let p = this.full(this.pArea);
        this.tex(0, src.tex, p.u('uSrc'));
        gl.uniform1i(p.u('uAxis'), 0);
        gl.uniform1f(p.u('uScale'), W / X.w);
        this.draw();
        bindTarget(gl, S1);
        p = this.full(this.pArea);
        this.tex(0, X.tex, p.u('uSrc'));
        gl.uniform1i(p.u('uAxis'), 1);
        gl.uniform1f(p.u('uScale'), H / S1.h);
        this.draw();
        small = S1;
        A = S2;
        B = S1;
      } else {
        A = this.full2;
        B = this.E;                            // free here
      }
      const sg = s / d, R = cvRadius(sg);
      // x into A, y into B
      bindTarget(gl, A);
      let p = this.full(this.pBlur);
      this.tex(0, small.tex, p.u('uSrc'));
      gl.uniform2i(p.u('uDir'), 1, 0);
      gl.uniform1i(p.u('uR'), R);
      gl.uniform1f(p.u('uSig'), sg);
      gl.uniform1i(p.u('uRefl'), 1);
      this.draw();
      bindTarget(gl, B);
      p = this.full(this.pBlur);
      this.tex(0, A.tex, p.u('uSrc'));
      gl.uniform2i(p.u('uDir'), 0, 1);
      this.draw();
      bindTarget(gl, this.acc);
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.ONE, gl.ONE);
      p = this.full(this.pAddW);
      this.tex(0, B.tex, p.u('uSrc'));
      gl.uniform1f(p.u('uW'), w);
      gl.uniform2f(p.u('uSize'), W, H);
      this.draw();
      gl.disable(gl.BLEND);
    }
  }

  /** r30 续 28 (final30_open.glyph_states / glyphs_at): the 13 glyphs (and '？'), far to near, those behind or in front of the planet */
  private openGlyphs(t: number, r: NebRow, zP: number, behind: boolean) {
    const gl = this.gl, O = this.open!, K = O.keys, D = this.D;
    const items: [number, number[], number, number][] = [];
    const gop = r.gop ?? 0, qop = r.qop ?? 0;
    const ss = (a: number, b: number, x: number) => sstep(a, b, x);
    if (r.s2g) {                                   // r33 s2: the words overtaken, flung back and reeled into their slots (ch2_concept/m33_s2.word)
      const g = r.s2g;
      for (let k = 0; k * 5 + 4 < g.length; k++) if (g[k * 5 + 4] > 1e-4) items.push([k, [g[k * 5], g[k * 5 + 1], g[k * 5 + 2]], g[k * 5 + 3], g[k * 5 + 4]]);
    } else if (gop > 1e-4 && t <= K.T_NEAR + 0.05) {
      const P = r.P, Pn = this.row(Math.min(t + 0.05, K.T_F1)).P;
      const nrm = (v: number[]) => { const l = Math.hypot(v[0], v[1], v[2]); return v.map((x) => x / l); };
      const cross = (a: number[], b: number[]) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
      const hdir = nrm([Pn[0] - P[0], Pn[1] - P[1], Pn[2] - P[2]]), sdr = nrm(cross(hdir, [0, 1, 0])), upr = cross(sdr, hdir);
      const NQ = O.nq, rr = (1.36 + (1.68 - 1.36) * 0.5) * O.R;
      for (let k = 0; k < NQ; k++) {
        const j = NQ - 1 - k;
        const a1 = 0.1 * Math.sin(1.3 * k) + 0.01 * Math.cos(t * 1.3 + 2 * k), a2 = 0.12 * Math.cos(0.9 * k) + 0.012 * Math.sin(t * 1.7 + k);
        const st = [0, 1, 2].map((i) => P[i] + hdir[i] * (0.75 + 0.42 * j) + upr[i] * a1 + sdr[i] * a2);
        const phi = 2 * Math.PI * (O.strip_u[k] - r.ring_phase);
        const tg = [0, 1, 2].map((i) => P[i] + (Math.cos(phi) * r.e1[i] + Math.sin(phi) * r.e2[i]) * rr);
        const mid = [0, 1, 2].map((i) => 0.5 * (st[i] + tg[i]) + upr[i] * ((k % 2 ? 1 : -1) * 0.55) - hdir[i] * 0.35);
        const u = ss(K.T_FORM + 0.25 + 0.04 * k, K.T_NEAR - 0.45 + 0.03 * k, t);
        const pa = [0, 1, 2].map((i) => st[i] + (mid[i] - st[i]) * u), pb = [0, 1, 2].map((i) => mid[i] + (tg[i] - mid[i]) * u);
        items.push([k, [0, 1, 2].map((i) => pa[i] + (pb[i] - pa[i]) * u), 0.17 - 0.08 * u, gop]);
      }
    }
    if (qop > 1e-4) items.push([O.nq, [0, 1, 2].map((i) => r.P[i] + r.u[i] * 0.075), 0.22, qop]);
    const drawn: [number, number, number, number, number, number][] = [];
    for (const [gi, P, sz, op] of items) {
      const [x, y, z] = this.project(r, P);
      if (z <= 0.05 || (z > zP) !== behind) continue;
      drawn.push([z, gi, x, y, (r.F * sz * 0.72) / z, op]);
    }
    drawn.sort((a, b) => b[0] - a[0] || a[1] - b[1]);
    const w = O.w;
    for (const [, gi, cx, cy, fpx, op] of drawn) {
      const sc = O.sref / fpx, half = w / 2 / sc;
      const X0 = Math.max(0, Math.floor(cx - half)), X1 = Math.min(this.W, Math.ceil(cx + half)), Y0 = Math.max(0, Math.floor(cy - half)), Y1 = Math.min(this.H, Math.ceil(cy + half));
      if (X0 >= X1 || Y0 >= Y1) continue;
      const g = O.glyphs[gi];
      for (let mode = 0; mode < 3; mode++) {
        this.rect(X0, Y0, X1, Y1);
        gl.enable(gl.BLEND);
        if (mode === 0) gl.blendFunc(gl.ZERO, gl.ONE_MINUS_SRC_ALPHA);
        else if (mode === 1) gl.blendFunc(gl.ONE, gl.ONE);
        else gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        const p = this.full(this.pGlyph);
        this.tex(0, this.openA!, p.u('uA'));
        this.tex(1, this.openS!, p.u('uS'));
        gl.uniform2f(p.u('uOrg'), g.x, g.y);
        gl.uniform1f(p.u('uWp'), w);
        gl.uniform1f(p.u('uCx'), cx);
        gl.uniform1f(p.u('uCy'), cy);
        gl.uniform1f(p.u('uScale'), sc);
        gl.uniform1f(p.u('uAlpha'), op);
        gl.uniform1f(p.u('uH'), this.H);
        gl.uniform3f(p.u('uHalo'), g.halo[0], g.halo[1], g.halo[2]);
        gl.uniform3f(p.u('uInner'), g.inner[0], g.inner[1], g.inner[2]);
        gl.uniform3f(p.u('uBody'), g.body[0], g.body[1], g.body[2]);
        gl.uniform1i(p.u('uMode'), mode);
        this.draw();
        gl.disable(gl.BLEND);
        gl.disable(gl.SCISSOR_TEST);
      }
    }
  }

  /** r30 续 28 (final30_open.dust_at): the previz's dust as tiny soft points (σ by distance, half octaves), streaked; into hdr */
  private openDust(r1: NebRow, r0: NebRow, zmin: number, zmax: number, hdr: Target) {
    const gl = this.gl, O = this.open!, amp = r1.dust ?? 0, {W, H} = this, far = O.dust_far ?? 0;
    if (amp < 1e-4) return;
    const col = hexlin('#9FA8FF');
    const groups = new Map<number, number[]>();     // li -> flat (x, y, w) samples
    for (const P of O.dust) {
      const [x1, y1, z1] = this.project(r1, P), [x0, y0, z0] = this.project(r0, P);
      if (!(z1 > 0.05 && z0 > 0.05 && z1 >= zmin && z1 < zmax && x1 > -40 && x1 < W + 40 && y1 > -40 && y1 < H + 40)) continue;
      const sig = Math.min(5.0, Math.max(0.6, ((0.0175 * r1.F) / z1) * 0.3));
      const lev = Math.round(Math.log2(sig) * 2) / 2, li = Math.round(2 * lev + 2);
      const n = Math.min(300, Math.max(1, Math.ceil(Math.hypot(x1 - x0, y1 - y0) / 0.7)));
      let g = groups.get(li);
      if (!g) groups.set(li, (g = []));
      for (let j = 0; j < n; j++) {
        const tt = (j + 0.5) / n;
        g.push(x0 + tt * (x1 - x0), y0 + tt * (y1 - y0), (far > 0 ? amp * (1 - sstep(0.5 * far, far, z1)) : amp) / n);
      }
    }
    if (!groups.size) return;
    let total = 0;
    for (const g of groups.values()) total += g.length / 3;
    this.ensure(total * 5);
    const B = this.buf, ranges: [number, number, number][] = [];
    let o = 0;
    for (const [li, g] of [...groups.entries()].sort((a, b) => a[0] - b[0])) {
      const d = DOWN(SIG(li)), a = o;
      for (let k = 0; k < g.length; k += 3) {
        const p = o * 5, wv = g[k + 2] / (d * d);
        B[p] = g[k] / d;
        B[p + 1] = g[k + 1] / d;
        B[p + 2] = col[0] * wv;
        B[p + 3] = col[1] * wv;
        B[p + 4] = col[2] * wv;
        o++;
      }
      ranges.push([a, o, li]);
    }
    gl.bindBuffer(gl.ARRAY_BUFFER, this.vbo);
    gl.bufferData(gl.ARRAY_BUFFER, B.subarray(0, o * 5), gl.STREAM_DRAW);
    clear(gl, this.E);
    for (const [a, b, li] of ranges) this.softGroup(a, b, li, false);
    bindTarget(gl, hdr);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    const p = this.full(this.pAddW);
    this.tex(0, this.E.tex, p.u('uSrc'));
    gl.uniform1f(p.u('uW'), 1);
    gl.uniform2f(p.u('uSize'), W, H);
    this.draw();
    gl.disable(gl.BLEND);
  }

  /** r33 s2fx: the near dust (static, along the lens's path) and the wake (motes born on the planet's limb, moving, fading with age),
   *  drawn like openDust: a streak from where each was at t − shutter to where it is at t, the same soft brush */
  private s2Motes(r1: NebRow, r0: NebRow, zmin: number, zmax: number, hdr: Target) {
    const gl = this.gl, X = this.s2fx!, {W, H} = this;
    const an = (r1.dnear ?? 0) * X.near_amp, aw = (r1.wk ?? 0) * X.wake_amp, t1 = r1.tn, t0 = r0.tn ?? r1.tn;
    if (an < 1e-4 && (aw < 1e-4 || t1 === undefined)) return;
    const groups = new Map<number, number[]>();      // li -> flat (x, y, r, g, b) samples
    const put = (P1: number[], P0: number[], w0: number, col: number[], near: boolean, trail = false) => {
      // trail: the wake mote's own path over wake_tail, seen from the lens now (a line in the world, head bright); else a shutter streak
      const [x1, y1, z1] = this.project(r1, P1), [x0, y0, z0] = this.project(trail ? r1 : r0, P0);
      if (!(z1 > 0.05 && z0 > 0.05 && z1 >= zmin && z1 < zmax && x1 > -40 && x1 < W + 40 && y1 > -40 && y1 < H + 40)) return;
      // the near dust comes in out of nothing (no clump at the vanishing point) and is gone just before the lens; the wake is seen round
      // the planet, not at the lens (that close, a streak is a long straight scratch across the frame)
      const w = near ? w0 * (1 - sstep(1.3, 2.8, z1)) * sstep(0.35, 0.8, z1) : trail ? w0 * sstep(0.35, 0.75, z1) : w0;
      if (w < 1e-5) return;
      // the wake's trails are thin filaments (1 px), the near dust at most 2 px: the energy stays in a line you can see
      const sig = trail ? 1.0 : Math.min(near ? 2.0 : 5.0, Math.max(0.6, ((0.0175 * r1.F) / z1) * 0.3));
      const li = Math.round(2 * (Math.round(Math.log2(sig) * 2) / 2) + 2);
      const n = Math.min(300, Math.max(1, Math.ceil(Math.hypot(x1 - x0, y1 - y0) / 0.7)));
      let g = groups.get(li);
      if (!g) groups.set(li, (g = []));
      for (let j = 0; j < n; j++) {
        const tt = (j + 0.5) / n, k = trail ? 3 * tt * tt : 1;      // the trail tapers: 3 tt² (mean 1), the head bright
        g.push(x0 + tt * (x1 - x0), y0 + tt * (y1 - y0), (col[0] * w * k) / n, (col[1] * w * k) / n, (col[2] * w * k) / n);
      }
    };
    if (an >= 1e-4) for (const P of X.near) put(P, P, an, X.near_col, true);
    if (aw >= 1e-4 && t1 !== undefined) {
      const A = X.wake;
      for (let i = 0; i < A.length; i += 8) {
        const tb = A[i + 6], life = A[i + 7], a1 = t1 - tb;
        if (a1 < 0 || a1 > life) continue;
        const a0 = Math.max(0, Math.min((t0 as number) - tb, a1 - (X.wake_tail ?? 0))), u = a1 / life;
        const w = aw * sstep(0, 0.12, u) * (1 - u) * (1 - u);
        if (w < 1e-5) continue;
        put([A[i] + A[i + 3] * a1, A[i + 1] + A[i + 4] * a1, A[i + 2] + A[i + 5] * a1], [A[i] + A[i + 3] * a0, A[i + 1] + A[i + 4] * a0, A[i + 2] + A[i + 5] * a0], w, X.wake_col, false, (X.wake_tail ?? 0) > 0);
      }
    }
    if (!groups.size) return;
    let total = 0;
    for (const g of groups.values()) total += g.length / 5;
    this.ensure(total * 5);
    const B = this.buf, ranges: [number, number, number][] = [];
    let o = 0;
    for (const [li, g] of [...groups.entries()].sort((a, b) => a[0] - b[0])) {
      const d = DOWN(SIG(li)), a = o;
      for (let k = 0; k < g.length; k += 5) {
        const p = o * 5, s = 1 / (d * d);
        B[p] = g[k] / d;
        B[p + 1] = g[k + 1] / d;
        B[p + 2] = g[k + 2] * s;
        B[p + 3] = g[k + 3] * s;
        B[p + 4] = g[k + 4] * s;
        o++;
      }
      ranges.push([a, o, li]);
    }
    gl.bindBuffer(gl.ARRAY_BUFFER, this.vbo);
    gl.bufferData(gl.ARRAY_BUFFER, B.subarray(0, o * 5), gl.STREAM_DRAW);
    clear(gl, this.E);
    for (const [a, b, li] of ranges) this.softGroup(a, b, li, false);
    bindTarget(gl, hdr);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    const p = this.full(this.pAddW);
    this.tex(0, this.E.tex, p.u('uSrc'));
    gl.uniform1f(p.u('uW'), 1);
    gl.uniform2f(p.u('uSize'), W, H);
    this.draw();
    gl.disable(gl.BLEND);
  }

  /** r33 s2fx: the bow shock (BOW_FS), additive on the finished planet */
  private s2Bow(r: NebRow, hdr: Target) {
    const w = r.bow ?? 0, X = this.s2fx!, B = X.bow, a = r.hd;
    if (w < 1e-4 || !a) return;
    const gl = this.gl, ps = r.ps ?? 1, p = this.full(this.pBow ??= program(gl, VS_FULL, BOW_FS, 'bow'));
    bindTarget(gl, hdr);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    gl.uniform3f(p.u('uC'), r.C[0], r.C[1], r.C[2]);
    gl.uniform3f(p.u('uR'), r.r[0], r.r[1], r.r[2]);
    gl.uniform3f(p.u('uU'), r.u[0], r.u[1], r.u[2]);
    gl.uniform3f(p.u('uF'), r.f[0], r.f[1], r.f[2]);
    gl.uniform3f(p.u('uP'), r.P[0], r.P[1], r.P[2]);
    gl.uniform3f(p.u('uA'), a[0], a[1], a[2]);
    gl.uniform3f(p.u('uCol'), B.col[0] * w, B.col[1] * w, B.col[2] * w);
    gl.uniform1f(p.u('uFoc'), r.F);
    gl.uniform1f(p.u('uW'), this.W);
    gl.uniform1f(p.u('uH'), this.H);
    gl.uniform1f(p.u('uRad'), this.D.R * ps);
    gl.uniform1f(p.u('uZ0'), B.z0 * ps);
    gl.uniform1f(p.u('uK'), B.k * ps);
    gl.uniform1f(p.u('uWid'), B.wid * ps);
    gl.uniform1f(p.u('uBack'), B.back * ps);
    this.draw();
    gl.disable(gl.BLEND);
  }

  /** r30 续 28 (final30_open.dot_at / diamond_at): the '？' dot (a keyframe star), the diamond-ring flare at the limb */
  private openStars(r: NebRow) {
    const gl = this.gl, O = this.open!, deg = Math.PI / 180;
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    const a = r.dot ?? 0;
    if (a > 1e-4) {
      const [x, y, z] = this.project(r, r.P);
      if (z > 0.05) this.star(x, y, hexlin('#FFF2D8'), {amp: 0.8 * a, core: 1.6, halo: 8.0 + 20.0 * (r.dgrow ?? 0), spikes: 0.3 * a, spikeLen: 40.0, ana: 0, anaLen: 0, angle: 10 * deg});
    }
    const b = r.dia ?? 0;
    if (b > 1e-4) {
      const nrm = (v: number[]) => { const l = Math.hypot(v[0], v[1], v[2]); return v.map((x) => x / l); };
      const P = r.P, toC = nrm([-P[0], -P[1], -P[2]]), vv = nrm([P[0] - r.C[0], P[1] - r.C[1], P[2] - r.C[2]]);
      const dd = toC[0] * vv[0] + toC[1] * vv[1] + toC[2] * vv[2], limb = nrm([0, 1, 2].map((i) => toC[i] - dd * vv[i]));
      const [x, y, z] = this.project(r, [0, 1, 2].map((i) => P[i] + limb[i] * O.R * 1.02));
      if (z > 0.05) this.star(x, y, hexlin('#FFF4DE'), {amp: 1.4 * b, core: 2.2, halo: 14.0, spikes: 0.6 * b, spikeLen: 110.0, ana: 0.25 * b, anaLen: 300.0, angle: 8 * deg});
    }
    gl.disable(gl.BLEND);
  }

  /** frames.ring_wave */
  private wave(cx: number, cy: number, ax: number, ay: number, ang: number, col: number[], amp: number, width: number, inner: number) {
    const gl = this.gl, R = Math.trunc(Math.max(ax, ay) + 30);
    const x0 = Math.max(0, Math.trunc(cx - R)), x1 = Math.min(this.W, Math.trunc(cx + R)), y0 = Math.max(0, Math.trunc(cy - R)), y1 = Math.min(this.H, Math.trunc(cy + R));
    if (x0 >= x1 || y0 >= y1) return;
    this.rect(x0, y0, x1, y1);
    const p = this.full(this.pWave);
    gl.uniform2f(p.u('uC'), cx, cy);
    gl.uniform1f(p.u('uAx'), ax);
    gl.uniform1f(p.u('uAy'), ay);
    gl.uniform1f(p.u('uCos'), Math.cos(ang));
    gl.uniform1f(p.u('uSin'), Math.sin(ang));
    gl.uniform1f(p.u('uWidth'), width);
    gl.uniform1f(p.u('uInner'), inner);
    gl.uniform1f(p.u('uH'), this.H);
    gl.uniform3f(p.u('uCol'), col[0] * amp, col[1] * amp, col[2] * amp);
    this.draw();
    gl.disable(gl.SCISSOR_TEST);
  }

  /** r30 续 26 (final30_hit.hdr_at): F4's sim-lit cluster stars, #07's wave, the flash, the shock waves, the shards, the sparks, the heavy head */
  private hitHdr(r: NebRow) {
    const gl = this.gl, Hd = this.hit;
    if (!Hd) return;
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    const deg = Math.PI / 180, lit = r.lit ?? 0;
    if (lit > 1e-4) {
      const c = hexlin('#FFD08A');
      Hd.sim.pos.forEach((P, k) => {
        if (!(Hd.sim.amp[k] > 0)) return;
        const [x, y, z] = this.project(r, P);
        if (z > 0.05) this.star(x, y, c, {amp: Hd.sim.amp[k] * lit, core: 1.6, halo: 7.0, spikes: 0, spikeLen: 0, ana: 0, anaLen: 0, angle: 0});
      });
    }
    const a07 = 0.18 * (r.s7 ?? 0) + 0.4 * (r.graze ?? 0);
    if (a07 > 1e-4) {
      const [x, y, z] = this.project(r, Hd.p07);
      if (z > 0.05) {
        const sc = ((0.3 + 0.7 * (r.w07 ?? 0)) * Hd.p07z4) / z;
        this.wave(x, y, 34.0 * sc, 24.0 * sc, 0.2, hexlin('#FFD08A'), a07, 1.5, 0.2);
      }
    }
    const [x02, y02] = this.project(r, Hd.p02);
    const hv = r.heavy ?? 0, fl = (r.flash ?? 0) * (1 - hv);
    if (fl > 1e-4) {
      this.star(x02, y02, hexlin('#FFE0A8'), {amp: 5.0 * fl, core: 3.6, halo: 40.0, spikes: 1.4 * fl, spikeLen: 260.0, ana: 0.35 * fl, anaLen: 600.0, angle: 10 * deg, nspk: 6});
      this.gauss(x02, y02, 120.0, hexlin('#FFBE6A'), 0.12 * fl);
    }
    if (hv > 1e-4 && r.t < Hd.keys.T_DROP - 1e-6) this.star(x02, y02, hexlin('#FFD49A'), {amp: 3.0 * hv, core: 3.1, halo: 26.0, spikes: 0.6 * hv, spikeLen: 120.0, ana: 0.2 * hv, anaLen: 380.0, angle: -20 * deg});
    const s = r.S ?? -1;
    if (s > 0) {
      for (const wv of Hd.waves) {
        const x = s / wv.D;
        if (!(x > 0.002 && x < 1)) continue;
        const x4 = Hd.S4 / wv.D, g = Math.sqrt(x / x4);
        this.wave(x02, y02, wv.ax * g, wv.ay * g, Hd.wave_ang, hexlin(wv.col), (wv.amp * (1 - x)) / (1 - x4), wv.width, wv.inner);
      }
      const c = hexlin('#FFE0A8');
      Hd.shards.forEach((P0, k) => {
        const xk = s / 0.18 - (k % 7) * 0.04;
        if (xk > 1.05) return;
        const u = Math.min(1, Math.max(0, xk)), op = 0.95 * (1 - sstep(0.75, 1.0, u));
        if (op < 1e-4) return;
        const P = [0, 1, 2].map((i) => P0[i] + (Hd.p02[i] - P0[i]) * u * u);
        const [x, y, z] = this.project(r, P);
        if (z > 0.05) this.gauss(x, y, 1.0 + 0.8 * (1 - u), c, 0.6 * op);
      });
    }
    const sp = r.spark ?? 0;
    if (sp > 1e-4 && s > Hd.spark_s0 && this.sparksT) {
      const rho = Math.pow((s - Hd.spark_s0) / (Hd.S4 - Hd.spark_s0), 0.6), c = hexlin('#FFE6B8');
      for (const k of Hd.sparks) {
        const R = k.r * rho, fade = Math.pow(Math.max(0, 1 - (R - 60) / (250 - 60)), 1.2);
        const ox = Math.trunc(x02 + R * Math.cos(k.a) - k.size), oy = Math.trunc(y02 + R * Math.sin(k.a) * 0.7 - k.size);
        const X0 = Math.max(0, ox), X1 = Math.min(this.W, ox + k.w), Y0 = Math.max(0, oy), Y1 = Math.min(this.H, oy + k.h);
        if (X0 >= X1 || Y0 >= Y1) continue;
        this.rect(X0, Y0, X1, Y1);
        const p = this.full(this.pMask);
        this.tex(0, this.sparksT, p.u('uMask'));
        gl.uniform2i(p.u('uOrg'), ox, oy);
        gl.uniform1i(p.u('uRow0'), k.row0);
        gl.uniform2i(p.u('uMsz'), k.w, k.h);
        const a = 0.55 * (0.25 + 0.75 * fade) * sp;
        gl.uniform3f(p.u('uCol'), c[0] * a, c[1] * a, c[2] * a);
        gl.uniform1f(p.u('uH'), this.H);
        this.draw();
        gl.disable(gl.SCISSOR_TEST);
      }
    }
    gl.disable(gl.BLEND);
  }

  /** a full-size separable Gaussian of src (reflect-101, cv2.GaussianBlur) into dst, via full2 */
  private blurFull(src: Target, dst: Target, sig: number) {
    const gl = this.gl, R = cvRadius(sig);
    for (const [dx, dy, a, b] of [[1, 0, src, this.full2], [0, 1, this.full2, dst]] as [number, number, Target, Target][]) {
      bindTarget(gl, b);
      const p = this.full(this.pBlur);
      this.tex(0, a.tex, p.u('uSrc'));
      gl.uniform2i(p.u('uDir'), dx, dy);
      gl.uniform1i(p.u('uR'), R);
      gl.uniform1f(p.u('uSig'), sig);
      gl.uniform1i(p.u('uRefl'), 1);
      this.draw();
    }
  }

  /** dst += w · src (1:1) */
  private addTo(dst: Target, src: Target, w: number) {
    const gl = this.gl;
    bindTarget(gl, dst);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    const p = this.full(this.pAddW);
    this.tex(0, src.tex, p.u('uSrc'));
    gl.uniform1f(p.u('uW'), w);
    gl.uniform2f(p.u('uSize'), this.W, this.H);
    this.draw();
    gl.disable(gl.BLEND);
  }

  /** r30 续 27 (final30_fall.meteor_at): F5's trail along the fall, the head and its glow, the glyphs, the crash; into hdr */
  private fallMeteor(t: number, r: NebRow, hdr: Target) {
    const gl = this.gl, Fl = this.fall!, FD = Fl.D, {W, H} = this, deg = Math.PI / 180;
    const span = Math.min(FD.trail_t, t - FD.keys.T_DROP), tr = r.trail ?? 0;
    if (span > 0.01 && tr > 1e-4) {
      const N = 900, B = this.buf, o1 = hexlin('#FFB45C'), o2 = hexlin('#FFF2D8');
      let ok = true, n = 0;
      for (let j = 0; j < N; j++) {
        const tt = j === N - 1 ? 1 : j * (1 / (N - 1));
        const P = Fl.meteor(t - tt * span);
        P[1] = Math.max(P[1], FD.y_cloud);
        const [x, y, z] = this.project(r, P);
        if (!(z > 0.05)) ok = false;
        const a = Math.pow(1 - tt, 1.4) * 0.5, b = Math.pow(1 - tt, 6) * 0.7, o = n * 5;
        B[o] = x;
        B[o + 1] = y;
        for (let c = 0; c < 3; c++) B[o + 2 + c] = (o1[c] * a + o2[c] * b) * 0.45 * tr;
        n++;
      }
      if (ok) {
        gl.bindBuffer(gl.ARRAY_BUFFER, this.vbo);
        gl.bufferData(gl.ARRAY_BUFFER, B.subarray(0, n * 5), gl.STREAM_DRAW);
        clear(gl, this.E);
        gl.enable(gl.BLEND);
        gl.blendFunc(gl.ONE, gl.ONE);
        gl.useProgram(this.pSplat.p);
        gl.uniform2f(this.pSplat.u('uSize'), W, H);
        gl.bindVertexArray(this.vao);
        gl.drawArrays(gl.POINTS, 0, n);
        gl.disable(gl.BLEND);
        for (const [sg, w] of [[1.7, 0.7], [5, 1.6], [18, 2.2], [60, 2.0]]) {
          this.blurFull(this.E, Fl.tmpT, sg);
          this.addTo(hdr, Fl.tmpT, w);
        }
      }
    }
    bindTarget(gl, hdr);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    const [hx, hy, hz] = this.project(r, Fl.meteor(t));
    const hv = (r.heavy ?? 0) * (r.head ?? 1);
    if (hv > 1e-4 && hz > 0.05) {
      this.star(hx, hy, hexlin('#FFD49A'), {amp: 3.0 * hv, core: 3.1, halo: 26.0, spikes: 0.6 * hv, spikeLen: 120.0, ana: 0.2 * hv, anaLen: 380.0, angle: -20 * deg});
      this.gauss(hx, hy + 60, 160.0, hexlin('#FFB45C'), 0.05 * (r.wb ?? 0) * (r.head ?? 1));
    }
    const gc = hexlin('#FFD49A'), ss = (a: number, b: number, x: number) => sstep(a, b, x);
    for (const g of FD.gly) {
      const age = t - g.te;
      if (age < 0 || age > FD.gly_life) continue;
      const P0 = Fl.meteor(g.te), P = [P0[0] + g.drift[0] * age, Math.max(P0[1] + g.drift[1] * age, FD.y_cloud), P0[2] + g.drift[2] * age];
      const [x, y, z] = this.project(r, P);
      if (!(z > 0.05)) continue;
      const spread = ss(0.0, 0.3, age), fade = 1 - g.kf / 0.45;
      const a = (0.3 * fade + 0.05) * (1 - age / FD.gly_life) * ss(0.0, 0.08, age);
      const ox = Math.trunc(x + g.ox * spread - g.size), oy = Math.trunc(y + g.oy * spread - g.size);
      const X0 = Math.max(0, ox), X1 = Math.min(W, ox + g.w), Y0 = Math.max(0, oy), Y1 = Math.min(H, oy + g.h);
      if (X0 >= X1 || Y0 >= Y1) continue;
      this.rect(X0, Y0, X1, Y1);
      const p = this.full(this.pMask);
      this.tex(0, Fl.glyT, p.u('uMask'));
      gl.uniform2i(p.u('uOrg'), ox, oy);
      gl.uniform1i(p.u('uRow0'), g.row0);
      gl.uniform2i(p.u('uMsz'), g.w, g.h);
      gl.uniform3f(p.u('uCol'), gc[0] * a, gc[1] * a, gc[2] * a);
      gl.uniform1f(p.u('uH'), H);
      this.draw();
      gl.disable(gl.SCISSOR_TEST);
    }
    const cr = r.crash ?? 0;
    if (cr > 1e-4) {
      const [x, y, z] = this.project(r, [FD.p02[0], FD.y_cloud + 1.5, FD.p02[2]]);
      if (z > 0.05) this.gauss(x, y, 40.0 + 160.0 * cr, hexlin('#FFE6C8'), 0.6 * cr);
    }
    gl.disable(gl.BLEND);
  }

  /** r30 续 27 (final30_nebula.render_fall), 24.4–26.0 s */
  private renderFall(t: number, grain: boolean, frameSeed: number) {
    const gl = this.gl, {W, H} = this, Fl = this.fall!, FD = Fl.D;
    const r1 = this.row(t), r0 = this.row(t - this.D.shutter), wb = r1.wb ?? 0;
    const bandRow = (r: NebRow): NebRow => {
      const b = r.band!, L = FD.band_look;
      return {...r, C: b.S, r: b.Lr, u: b.Lu, f: b.Lf, fz: b.fz, F: b.F, Fs: b.Fs, kappa: L.kappa, gas_gain: L.gas_gain, soft: L.soft, znear: L.znear,
        gas_near: L.gas_near, star_near: L.star_near, star_thin: L.star_thin, star_gain: 1.0, expo: FD.band_expo};
    };
    if (wb > 0) {
      const cb = this.galaxy(t, bandRow(r1), bandRow(r0));
      this.addCopy(this.O[cb], Fl.bandT);
    }
    let g3: Target | null = null;
    if (wb < 1) {
      const cur = this.galaxy(t, r1, r0);
      g3 = this.O[cur];
      bindTarget(gl, g3);
      this.cluster(r1);
      bindTarget(gl, g3);
      this.sprites(t, r1);
      bindTarget(gl, g3);
      this.hitHdr(r1);
    }
    if (wb > 0) Fl.clouds(r1, t, r1.crash ?? 0);
    const pitch = Math.asin(Math.max(-1, Math.min(1, r1.f[1]))), hy = H / 2 - r1.F * Math.tan(-pitch);
    const [mx, my] = this.project(r1, [r1.C[0] + FD.moon[0] * 1e4, r1.C[1] + FD.moon[1] * 1e4, r1.C[2] + FD.moon[2] * 1e4]);
    Fl.composite(g3, wb > 0, wb, hy, mx, my, FD.cloud_gain);
    const hdr = Fl.outT;
    this.fallMeteor(t, r1, hdr);
    this.bloom(hdr);
    bindTarget(gl, null, W, H);
    const p = this.full(this.pFinish);
    this.tex(0, hdr.tex, p.u('uHdr'));
    this.tex(1, this.acc.tex, p.u('uAcc'));
    const top = [7, 6, 26].map((v) => v / 255), bot = [18, 15, 51].map((v) => v / 255);
    gl.uniform3f(p.u('uTop'), top[0], top[1], top[2]);
    gl.uniform3f(p.u('uBot'), bot[0], bot[1], bot[2]);
    gl.uniform1f(p.u('uH'), H);
    gl.uniform1f(p.u('uW'), W);
    gl.uniform1f(p.u('uGrain'), grain ? 0.012 : 0);
    gl.uniform1f(p.u('uSeed'), frameSeed % 997);
    gl.uniform1f(p.u('uVig'), 0.35 - 0.03 * wb);
    gl.uniform1f(p.u('uBloomK'), 1.0 - 0.1 * wb);
    gl.uniform1f(p.u('uWhite'), r1.white ?? 0);
    const wc = FD.white.replace('#', ''), wcol = [0, 2, 4].map((i) => parseInt(wc.slice(i, i + 2), 16) / 255);
    gl.uniform3f(p.u('uWhiteC'), wcol[0], wcol[1], wcol[2]);
    this.draw();
    gl.finish();
  }

  /** dst = src (1:1) */
  private addCopy(src: Target, dst: Target) {
    clear(this.gl, dst);
    this.addTo(dst, src, 1.0);
  }

  /** the frame at t (11.0–26.0 s) into the canvas */
  render(t: number, grain: boolean, frameSeed: number) {
    if (this.fall && t >= this.fall.D.keys.T_DROP - 1e-6) {
      this.renderFall(t, grain, frameSeed);
      return;
    }
    const gl = this.gl, {W, H} = this;
    this.stats.passes = 0;
    const g0 = performance.now();
    const r1 = this.row(t), r0 = this.row(t - this.D.shutter);
    const cur = this.galaxy(t, r1, r0);
    const hdr = this.O[cur];
    const dw = r1.deep ?? 0;
    if (this.glow && dw > 1e-4) {                                 // r33 s2deep: the galaxy's light leaking in from off-frame
      const G = this.glow, p = this.full(this.pGlow ??= program(gl, VS_FULL, GLOW_FS, 'glow'));
      bindTarget(gl, hdr);
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.ONE, gl.ONE);
      const l = Math.hypot(r1.C[0], r1.C[1], r1.C[2]);
      gl.uniform3f(p.u('uR'), r1.r[0], r1.r[1], r1.r[2]);
      gl.uniform3f(p.u('uU'), r1.u[0], r1.u[1], r1.u[2]);
      gl.uniform3f(p.u('uF'), r1.f[0], r1.f[1], r1.f[2]);
      gl.uniform3f(p.u('uDir'), -r1.C[0] / l, -r1.C[1] / l, -r1.C[2] / l);
      gl.uniform3f(p.u('uCol'), G.col[0], G.col[1], G.col[2]);
      gl.uniform1f(p.u('uFoc'), r1.F);
      gl.uniform1f(p.u('uW'), W);
      gl.uniform1f(p.u('uH'), H);
      gl.uniform1f(p.u('uSig'), G.sig);
      gl.uniform1f(p.u('uAmp'), G.amp * dw);
      this.draw();
      gl.disable(gl.BLEND);
    }
    const opening = !!this.open && t < this.D.keys.T_F1 - 1e-9;    // r30 续 28
    const zP = (r1.P[0] - r1.C[0]) * r1.f[0] + (r1.P[1] - r1.C[1]) * r1.f[1] + (r1.P[2] - r1.C[2]) * r1.f[2];
    if (opening) {
      this.openDust(r1, r0, zP, 1e9, hdr);
      if (this.s2fx) this.s2Motes(r1, r0, zP, 1e9, hdr);     // r33 s2fx: wake / near dust behind the planet
      bindTarget(gl, hdr);
      this.openGlyphs(t, r1, zP, true);
    }
    bindTarget(gl, hdr);
    if (r1.beacon > 1e-4) {                    // the cluster's glow, before the planet (frames.py F2)
      const [tx, ty, tz] = this.project(r1, this.D.T);
      if (tz > 0) {
        gl.enable(gl.BLEND);
        gl.blendFunc(gl.ONE, gl.ONE);
        this.gauss(tx, ty, 60, hexlin('#FFBE6A'), 0.10 * r1.beacon);
        this.gauss(tx, ty, 16, hexlin('#FFE0A8'), 0.25 * r1.beacon);
        gl.disable(gl.BLEND);
      }
    }
    this.cluster(r1);                         // r30 续 25: F3's #02 / #07 and glyph marks before the planet, wake and bokeh after
    bindTarget(gl, hdr);
    this.planet(r1);
    if (opening) {
      if (this.s2fx) this.s2Bow(r1, hdr);                     // r33 s2fx: the bow shock, on the finished planet
      bindTarget(gl, hdr);
      this.openGlyphs(t, r1, zP, false);
      this.openDust(r1, r0, 0.0, zP, hdr);
      if (this.s2fx) this.s2Motes(r1, r0, 0.0, zP, hdr);     // r33 s2fx: wake / near dust in front of it
      bindTarget(gl, hdr);
      this.openStars(r1);
    }
    this.wake(t, r1, hdr);
    bindTarget(gl, hdr);
    this.bokeh(r1);
    this.sprites(t, r1);
    bindTarget(gl, hdr);
    this.hitHdr(r1);                          // r30 续 26
    this.bloom(hdr);
    const ui = this.ui && this.ui.active(r1 as unknown as HitRow) ? this.ui : null;
    if (ui) bindTarget(gl, ui.disp);          // the card goes on the finished image: finish into a float target first
    else bindTarget(gl, null, W, H);
    const p = this.full(this.pFinish);
    this.tex(0, hdr.tex, p.u('uHdr'));
    this.tex(1, this.acc.tex, p.u('uAcc'));
    const bgk = r1.bgk ?? 1;                  // r30 续 28: 6.0–6.3 s from Ch2Camp's flat #07061A
    const top = [7, 6, 26].map((v) => v / 255), bot = [18, 15, 51].map((v, i) => (top[i] * 255 * (1 - bgk) + v * bgk) / 255);   // '#07061A' -> '#120F33' (hexs, not linear)
    gl.uniform3f(p.u('uTop'), top[0], top[1], top[2]);
    gl.uniform3f(p.u('uBot'), bot[0], bot[1], bot[2]);
    gl.uniform1f(p.u('uH'), H);
    gl.uniform1f(p.u('uW'), W);
    gl.uniform1f(p.u('uGrain'), grain ? 0.012 : 0);
    gl.uniform1f(p.u('uSeed'), frameSeed % 997);
    gl.uniform1f(p.u('uVig'), 0.35 * bgk);
    gl.uniform1f(p.u('uBloomK'), 1.0);
    gl.uniform1f(p.u('uWhite'), 0.0);
    gl.uniform3f(p.u('uWhiteC'), 1, 1, 1);
    this.draw();
    if (ui) ui.draw(r1 as unknown as HitRow, (P) => this.project(r1, P));
    gl.finish();
    this.stats.gpuMs = performance.now() - g0 - this.stats.cpuMs;
  }
}
