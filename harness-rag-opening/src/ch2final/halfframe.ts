/**
 * 第 30 轮（续 14）· 荷塘 ④ 半水半天（49.19–49.95 s）的一帧（GPU）：ch2_concept/final30_half.py 照搬。
 * 预演的圆顶镜头（半径 0.48 m）：水线的仰角 = asin(−离水高度 / 0.48) − 俯仰。每个子帧：空中那遍（PondFrame.sub，镜头不低于水面 AIR_MIN，带水花）、
 * 水下那遍（UnderFrame.sub，镜头不高于 UW_MAX，带入水的鸟、气泡、轨迹、字迹云、提亮），在 HDR 里按水线拼（F8w 的软边、暗带、亮线），
 * 圆顶上的水珠（49.55 s 起出现、往下滑，没进水线就没了）；8 个子帧平均，鸟身上压泛光，收尾照两段（泛光 0.30、× 1.05、暗角 0.30）。
 */
import {GL, Prog, Target, VS_FULL, program, target} from './glu';
import {PondFrame} from './pondframe';
import {UnderFrame} from './underframe';
import {Dive} from './dive';
import {CamU} from './under';

const fl = (v: number) => { const s = Number(v).toPrecision(9); return /[.e]/.test(s) ? s : s + '.0'; };
const sstep = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
// the waterline (final30_half.composite): uRow = the row (from the top), the water below; uMode 0 air only, 1 water only, 2 both
const COMP_FS = (M: number[]) => `#version 300 es
precision highp float;
uniform sampler2D uA, uU; uniform vec2 uRes; uniform float uRow; uniform int uMode; out vec4 o;
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
void main() {
  ivec2 q = ivec2(gl_FragCoord.xy); float y = uRes.y - 1.0 - floor(gl_FragCoord.y), k = uRes.x / 1920.0;
  vec4 A = texelFetch(uA, q, 0);
  if (uMode == 0) { o = A; return; }
  vec3 U = texelFetch(uU, q, 0).rgb;
  if (uMode == 1) { o = vec4(U, 0.0); return; }
  float m = ss(uRow - 0.8 * k, uRow + 0.8 * k, y);
  vec3 h = A.rgb * (1.0 - m) + U * m; float dy = y - uRow, e1 = (dy - 7.0 * k) / (5.0 * k), e2 = dy / (1.0 * k), e3 = (dy + 3.0 * k) / (4.0 * k);
  h *= 1.0 - 0.42 * exp(-e1 * e1) * (dy > 0.0 ? 1.0 : 0.0);
  h += vec3(${fl(M[0])}, ${fl(M[1])}, ${fl(M[2])}) * (exp(-e2 * e2) * 0.10 + exp(-e3 * e3) * 0.012);
  o = vec4(h, A.a * (y < uRow ? 1.0 : 0.0));
}`;
// the drops on the dome (final30_half.drops): a tiny inverted lens each, read from the composite before the drops (exact bilinear, reflected)
const DROP_FS = (M: number[], C: number[]) => `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform vec2 uRes; uniform vec4 uD[9]; uniform vec4 uBox[9]; uniform int uN; uniform float uRow; out vec4 o;
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
int refl(int i, int n) { if (i < 0) i = -i - 1; if (i >= n) i = 2 * n - 1 - i; return i; }
vec4 at(ivec2 p) { return texelFetch(uSrc, ivec2(p.x, int(uRes.y) - 1 - p.y), 0); }
vec4 bil(float u, float v) {
  int W = int(uRes.x), H = int(uRes.y); float x0 = floor(u), y0 = floor(v), fx = u - x0, fy = v - y0;
  int xa = refl(int(x0), W), xb = refl(int(x0) + 1, W), ya = refl(int(y0), H), yb = refl(int(y0) + 1, H);
  return (at(ivec2(xa, ya)) * (1.0 - fx) + at(ivec2(xb, ya)) * fx) * (1.0 - fy) + (at(ivec2(xa, yb)) * (1.0 - fx) + at(ivec2(xb, yb)) * fx) * fy;
}
void main() {
  float x = floor(gl_FragCoord.x), y = uRes.y - 1.0 - floor(gl_FragCoord.y), k = uRes.x / 1920.0;
  vec4 base = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0); vec3 out_ = base.rgb;
  for (int j = 0; j < 9; j++) {
    if (j >= uN) break;
    vec4 b = uBox[j]; if (!(x >= b.x && x < b.y && y >= b.z && y < b.w)) continue;
    float cx = uD[j].x, cy = uD[j].y, R = uD[j].z, gx = x + 0.5 - cx, gy = (y + 0.5 - cy) / 1.12, rho = length(vec2(gx, gy)) / R;
    float disk = clamp((1.0 - rho) * R + 0.5, 0.0, 1.0) * ss(uRow - 1.0 * k, uRow - 5.0 * k, y + 0.5);
    vec3 inv = bil(cx - gx * 2.6 - 0.5, cy - gy * 1.12 * 2.6 - 0.5).rgb * (0.55 + 0.45 * clamp(1.0 - rho * rho * rho, 0.0, 1.0));
    float e = (rho - 0.93) / 0.07, rimd = exp(-e * e);
    vec3 c = base.rgb * (1.0 - disk) + inv * disk;
    c *= 1.0 - 0.55 * rimd * disk;
    float hx = gx / R - 0.35, hy = gy / R + 0.40;
    c += vec3(${fl(C[0])}, ${fl(C[1])}, ${fl(C[2])}) * (exp(-(hx * hx + hy * hy) / 0.012) * 0.35 * disk);
    float el = (rho - 0.70) / 0.12; c += vec3(${fl(M[0])}, ${fl(M[1])}, ${fl(M[2])}) * (exp(-el * el) * ss(0.1, 0.8, gy / R) * 0.03 * disk);
    out_ = c;
  }
  o = vec4(out_, base.a);
}`;
const ACC_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform float uK; out vec4 o;
void main() { vec4 c = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0); o = (any(isnan(c)) || any(isinf(c)) ? vec4(0.0) : c) * uK; }`;
const ATT_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; out vec4 o;
void main() { o = vec4(texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).a, 0.0, 0.0, 1.0); }`;
const COPY_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; out vec4 o;
void main() { o = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0); }`;

export class HalfFrame {
  gl: GL; pond: PondFrame; under: UnderFrame; dive: Dive; W: number; H: number; P: Record<string, Prog> = {}; vao: WebGLVertexArrayObject;
  comp: Target; base: Target; acc: Target; T0: number; T1: number;
  constructor(pond: PondFrame, under: UnderFrame, dive: Dive) {
    const gl = pond.gl; this.gl = gl; this.pond = pond; this.under = under; this.dive = dive; this.W = pond.W; this.H = pond.H;
    const M = dive.D.cols.MENISC, C = dive.D.cols.MOON_C;
    this.P.comp = program(gl, VS_FULL, COMP_FS(M), 'half waterline'); this.P.drop = program(gl, VS_FULL, DROP_FS(M, C), 'half drops');
    this.P.acc = program(gl, VS_FULL, ACC_FS, 'half accumulate'); this.P.att = program(gl, VS_FULL, ATT_FS, 'half coverage'); this.P.copy = program(gl, VS_FULL, COPY_FS, 'half copy');
    this.vao = gl.createVertexArray()!;
    this.comp = target(gl, this.W, this.H); this.base = target(gl, this.W, this.H); this.acc = target(gl, this.W, this.H);
    [this.T0, this.T1] = dive.D.half.span;
  }
  /** final30_half.waterline: the row (from the top; the water below it), +inf all air, -inf all water */
  waterline(c: CamU) {
    const h = this.dive.D.half, y = c.pos[1] - this.dive.D.YS;
    if (Math.abs(y) >= h.RHO) return y > 0 ? Infinity : -Infinity;
    const dE = Math.asin(-y / h.RHO) - Math.asin(Math.min(1, Math.max(-1, c.f[1])));
    if (dE >= 1.5) return -Infinity;
    if (dE <= -1.5) return Infinity;
    return this.H / 2 - Math.tan(dE) * c.F;
  }
  private passes(c: CamU) {
    const h = this.dive.D.half, YS = this.dive.D.YS;
    return [{...c, pos: [c.pos[0], Math.max(c.pos[1], YS + h.AIR_MIN), c.pos[2]], W: this.W, H: this.H}, {...c, pos: [c.pos[0], Math.min(c.pos[1], YS + h.UW_MAX), c.pos[2]]}] as [any, CamU];
  }
  private full(p: Prog, dst: Target | null, tex: [string, WebGLTexture][], blend = false) {
    const gl = this.gl;
    if (dst) { gl.bindFramebuffer(gl.FRAMEBUFFER, dst.fb); gl.viewport(0, 0, dst.w, dst.h); }
    gl.useProgram(p.p); tex.forEach(([n, t], k) => { gl.activeTexture(gl.TEXTURE0 + k); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(p.u(n), k); });
    gl.uniform2f(p.u('uRes'), this.W, this.H);
    if (blend) { gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); } else gl.disable(gl.BLEND);
    gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.disable(gl.BLEND);
  }
  /** one sub-frame into this.comp: (hdr, the bird's coverage in alpha) */
  sub(t: number) {
    const gl = this.gl, {W, H} = this, k = W / 1920, S = this.under.S, c = S.cam(S.row(t), H), row = this.waterline(c), [ca, cu] = this.passes(c);
    if (row > 0) this.pond.sub(t, ca);
    if (row < H) this.under.sub(t, '', cu);
    const mode = row >= H ? 0 : row <= 0 ? 1 : 2, p = this.P.comp;
    gl.useProgram(p.p); gl.uniform1f(p.u('uRow'), Number.isFinite(row) ? row : 0); gl.uniform1i(p.u('uMode'), mode);
    this.full(p, this.comp, [['uA', this.pond.hdr.tex], ['uU', this.under.outT.tex]]);
    if (mode === 2) {                                                // the drops on the dome
      const h = this.dive.D.half, ds: number[] = [], bx: number[] = [];
      h.DROPS.forEach(([cx, cy, R0], j) => {
        const a = t - (h.T_DROP + 0.012 * j); if (a <= 0) return;
        const x = cx * k, y = (cy + 25 * a + 60 * a * a) * k, R = R0 * k * sstep(0.0, 0.03, a);
        if (R < 0.5 || y - R * 1.15 > row) return;
        let x0 = Math.trunc(x - R - 3), x1 = Math.trunc(x + R + 4), y0 = Math.trunc(y - R * 1.15 - 3), y1 = Math.trunc(y + R * 1.15 + 4);
        x0 = Math.max(0, x0); y0 = Math.max(0, y0); x1 = Math.min(W, x1); y1 = Math.min(H, y1);
        if (x0 >= x1 || y0 >= y1) return;
        ds.push(x, y, R, 0); bx.push(x0, x1, y0, y1);
      });
      if (ds.length) {
        this.full(this.P.copy, this.base, [['uSrc', this.comp.tex]]);
        const q = this.P.drop; gl.useProgram(q.p); gl.uniform4fv(q.u('uD'), ds.concat(Array(36).fill(0)).slice(0, 36)); gl.uniform4fv(q.u('uBox'), bx.concat(Array(36).fill(0)).slice(0, 36));
        gl.uniform1i(q.u('uN'), ds.length / 4); gl.uniform1f(q.u('uRow'), row);
        this.full(q, this.comp, [['uSrc', this.base.tex]]);
      }
    }
  }
  /** the frame at t into the canvas: the sub-frames' mean, the bloom held back on the bird, finish (final30_half.ref) */
  render(t: number, grain: boolean, seed: number, nsub = 0) {
    const gl = this.gl, P = this.pond, n = nsub || P.D.mb.n, sh = P.D.mb.shutter, k = this.W / 1920, S = this.under.S;
    const [ca] = this.passes(S.cam(S.row(t), this.H)); P.air.dune.build(ca.pos);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.acc.fb); gl.viewport(0, 0, this.W, this.H); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    for (let i = 0; i < n; i++) {
      this.sub(n <= 1 ? t : t + ((2 * i - (n - 1)) / (2 * n)) * sh);
      const p = this.P.acc; gl.useProgram(p.p); gl.uniform1f(p.u('uK'), 1 / n); this.full(p, this.acc, [['uSrc', this.comp.tex]], true);
    }
    this.full(this.P.att, P.t3, [['uSrc', this.acc.tex]]);
    (P as any).blur(P.t3.tex, P.t1, P.att, 1.0 * k + 0.3);
    P.post.finish(this.acc.tex, {strength: 0.30, expo: 1.05, vignette: 0.30, grain: grain ? 0.010 : 0, seed, top: [0, 0, 0], bot: [0, 0, 0], att: P.att.tex});
  }
}
