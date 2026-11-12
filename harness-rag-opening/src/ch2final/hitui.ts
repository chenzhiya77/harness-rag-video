/**
 * 第 30 轮（续 26）· 星云 ② 的切片卡（final30_hit.ui_at 的 GPU 版，逐像素照它）：frames.f4 的版式拆成一个个元素（覆盖率遮罩 + 墨色），
 * 收尾以后叠在浮点的显示图上（和 F4 一样不带颗粒），F4 的顺序：暗底（alpha 叠）→ 光晕（累加、×0.35、滤色）→ 卡和字（alpha 叠）。
 * 每个元素的变换：卡从上沿往下展开（y 缩放，预演 HitCard），问题的字逐个落进位置，标签、相似度数字跟着星走，
 * 24.0–24.3 s 整个往 #02 缩、淡掉；线按弧长参数画出来。遮罩、参数都从 public/ch2final/hit/ui.png 读（R 覆盖率，G/B 参数 16 位），
 * 双线性用 texelFetch 自己插，和 numpy 一样。
 */
import {GL, Prog, Target, VS_FULL, bindTarget, clear, program, target} from './glu';

export interface HitEl {
  name: string;
  kind: string;          // 'over' | 'glow' | 'dark'
  ink: number[];         // RGBA 0–255
  grp: string;
  anchor: string;        // 'p02' | 'p07' | 'star:<k>'
  idx: number;
  param: boolean;
  Lpx: number;
  ax: number;
  ay: number;
  x0: number;
  y0: number;
  w: number;
  h: number;
}

export interface HitData {
  S4: number;
  spark_s0: number;
  waves: {ax: number; ay: number; col: string; amp: number; width: number; inner: number; D: number}[];
  wave_ang: number;
  p02: number[];
  p07: number[];
  p07z4: number;
  sim: {pos: number[][]; amp: number[]};
  sparks: {a: number; r: number; size: number; row0: number; w: number; h: number}[];
  shards: number[][];
  ui: {geo: {cx0: number; cy0: number; x02: number; y02: number; x07: number; y07: number}; els: HitEl[]; star4: Record<string, number[]>};
  keys: Record<string, number>;
}

/** the weights of one row that the card needs (final30_hit.weights) */
export interface HitRow {
  open: number;
  fold: number;
  lab07: number;
  lit: number;
  qA: number;
  hl: number[];
  ln: number[];
  q: number[];
}

const UI_FS = `#version 300 es
precision highp float;
uniform sampler2D uAtlas;
uniform ivec4 uRect;      // atlas x, y, w, h
uniform vec2 uOrg;        // the element's top-left on screen (x0, y0)
uniform vec2 uP02, uD;
uniform float uK, uSy, uCy0, uRise, uH, uOp, uProg, uLpx;
uniform vec4 uInk;        // 0..1
uniform int uParam, uGlow;
out vec4 o;
float cov(ivec2 q) {
  if (q.x < 0 || q.y < 0 || q.x >= uRect.z || q.y >= uRect.w) return 0.0;
  return texelFetch(uAtlas, uRect.xy + q, 0).r;
}
float par(ivec2 q) {
  if (q.x < 0 || q.y < 0 || q.x >= uRect.z || q.y >= uRect.w) return 0.0;
  vec4 t = texelFetch(uAtlas, uRect.xy + q, 0);
  return (floor(t.g * 255.0 + 0.5) * 256.0 + floor(t.b * 255.0 + 0.5)) / 65535.0;
}
void main() {
  vec2 p = vec2(gl_FragCoord.x, uH - gl_FragCoord.y);           // pixel centre, image coordinates
  vec2 l = (p - uP02) / uK + uP02 - uD;
  vec2 s = vec2(l.x, uCy0 + (l.y - uRise - uCy0) / uSy);
  vec2 uv = s - uOrg - 0.5;
  ivec2 i0 = ivec2(floor(uv));
  vec2 f = uv - vec2(i0);
  float c = (1.0 - f.x) * (1.0 - f.y) * cov(i0) + f.x * (1.0 - f.y) * cov(i0 + ivec2(1, 0)) + (1.0 - f.x) * f.y * cov(i0 + ivec2(0, 1))
          + f.x * f.y * cov(i0 + ivec2(1, 1));
  if (uParam == 1 && uProg < 1.0) {
    float pr = (1.0 - f.x) * (1.0 - f.y) * par(i0) + f.x * (1.0 - f.y) * par(i0 + ivec2(1, 0)) + (1.0 - f.x) * f.y * par(i0 + ivec2(0, 1))
             + f.x * f.y * par(i0 + ivec2(1, 1));
    c *= clamp((uProg - pr) * uLpx + 0.5, 0.0, 1.0);
  }
  c *= uOp;
  if (uGlow == 1) {
    o = vec4(uInk.rgb * c, 0.0);
  } else {
    float a = c * uInk.a;
    o = vec4(uInk.rgb * a, a);
  }
}`;
const SCREEN_FS = `#version 300 es
precision highp float;
uniform sampler2D uG;
out vec4 o;
void main() { o = vec4(clamp(texelFetch(uG, ivec2(gl_FragCoord.xy), 0).rgb * 0.35, 0.0, 1.0), 0.0); }`;
const COPY_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc;
out vec4 o;
void main() { o = vec4(texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).rgb, 1.0); }`;

export class HitUI {
  gl: GL;
  D: HitData;
  W: number;
  H: number;
  atlas: WebGLTexture;
  pUI: Prog;
  pScreen: Prog;
  pCopy: Prog;
  disp: Target;
  glow: Target;
  vao: WebGLVertexArrayObject;

  constructor(gl: GL, D: HitData, atlas: TexImageSource, W: number, H: number) {
    this.gl = gl;
    this.D = D;
    this.W = W;
    this.H = H;
    const tex = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, atlas);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    this.atlas = tex;
    this.pUI = program(gl, VS_FULL, UI_FS, 'hit ui');
    this.pScreen = program(gl, VS_FULL, SCREEN_FS, 'hit screen');
    this.pCopy = program(gl, VS_FULL, COPY_FS, 'hit copy');
    this.disp = target(gl, W, H);
    this.glow = target(gl, W, H);
    this.vao = gl.createVertexArray()!;
  }

  /** is any of the card's layer on at this row (final30_nebula.render_ref's test) */
  active(r: Partial<HitRow>) {
    return (r.qA ?? 0) > 0 || (r.open ?? 0) > 0 || (r.lab07 ?? 0) > 0 || (r.lit ?? 0) > 0;
  }

  private full(p: Prog) {
    this.gl.useProgram(p.p);
    this.gl.bindVertexArray(this.vao);
    return p;
  }

  /** final30_hit.el_state */
  private state(e: HitEl, r: HitRow, proj: (P: number[]) => number[]) {
    const g = e.grp, i = e.idx, f = r.fold;
    const base: Record<string, () => number> = {
      qA: () => r.qA, card: () => r.open, open: () => r.open, hl: () => r.open * r.hl[i], q: () => r.q[i] * f, ln: () => r.open * r.ln[i],
      lab07: () => r.lab07, lit: () => r.lit, hole: () => r.open * (1 - r.hl[i]),
    };
    const op = base[g]() * f;
    const prog = g === 'ln' && e.param ? r.ln[i] : 1.0;
    const G = this.D.ui.geo;
    const [x02, y02] = proj(this.D.p02);
    const k = 0.25 + 0.75 * f;
    let d: number[];
    if (e.anchor === 'p02') d = [x02 - G.x02, y02 - G.y02];
    else if (e.anchor === 'p07') {
      const [x, y] = proj(this.D.p07);
      d = [x - G.x07, y - G.y07];
    } else {
      const si = e.anchor.split(':')[1], [x, y] = proj(this.D.sim.pos[Number(si)]), s4 = this.D.ui.star4[si];
      d = [x - s4[0], y - s4[1]];
    }
    const sy = g === 'card' || g === 'hl' || g === 'hole' ? 0.06 + 0.94 * r.open : 1.0;
    const rise = g === 'q' ? -18.0 * (1 - r.q[i]) : 0.0;
    return {op, prog, p02: [x02, y02], k, d, sy, rise};
  }

  /** the finished frame is in this.disp (float, 0..1): composite the card's layer over it, then copy to the canvas */
  draw(r: HitRow, proj: (P: number[]) => number[]) {
    const gl = this.gl, {W, H} = this, cy0 = this.D.ui.geo.cy0;
    let glowOn = false, glowDirty = false;
    const flushGlow = () => {
      if (!glowDirty) return;
      bindTarget(gl, this.disp);
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_COLOR);       // screen: 1 − (1 − disp)(1 − g)
      const p = this.full(this.pScreen);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, this.glow.tex);
      gl.uniform1i(p.u('uG'), 0);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.disable(gl.BLEND);
      glowDirty = false;
    };
    for (const e of this.D.ui.els) {
      const st = this.state(e, r, proj);
      if (st.op < 1e-4) continue;
      const isGlow = e.kind === 'glow';
      if (isGlow && !glowOn) {
        clear(gl, this.glow);
        glowOn = true;
      }
      if (!isGlow) flushGlow();
      // the transformed box (as Python: corners forward, floor − 1 .. ceil + 1)
      const fx = (X: number) => st.p02[0] + st.k * (X + st.d[0] - st.p02[0]);
      const fy = (Y: number) => st.p02[1] + st.k * (cy0 + (Y - cy0) * st.sy + st.rise + st.d[1] - st.p02[1]);
      const xs = [fx(e.x0), fx(e.x0 + e.w)], ys = [fy(e.y0), fy(e.y0 + e.h)];
      const X0 = Math.max(0, Math.floor(Math.min(...xs)) - 1), X1 = Math.min(W, Math.ceil(Math.max(...xs)) + 1);
      const Y0 = Math.max(0, Math.floor(Math.min(...ys)) - 1), Y1 = Math.min(H, Math.ceil(Math.max(...ys)) + 1);
      if (X0 >= X1 || Y0 >= Y1) continue;
      bindTarget(gl, isGlow ? this.glow : this.disp);
      gl.enable(gl.SCISSOR_TEST);
      gl.scissor(X0, H - Y1, X1 - X0, Y1 - Y0);
      gl.enable(gl.BLEND);
      if (isGlow) gl.blendFunc(gl.ONE, gl.ONE);
      else gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      const p = this.full(this.pUI);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, this.atlas);
      gl.uniform1i(p.u('uAtlas'), 0);
      gl.uniform4i(p.u('uRect'), e.ax, e.ay, e.w, e.h);
      gl.uniform2f(p.u('uOrg'), e.x0, e.y0);
      gl.uniform2f(p.u('uP02'), st.p02[0], st.p02[1]);
      gl.uniform2f(p.u('uD'), st.d[0], st.d[1]);
      gl.uniform1f(p.u('uK'), st.k);
      gl.uniform1f(p.u('uSy'), st.sy);
      gl.uniform1f(p.u('uCy0'), cy0);
      gl.uniform1f(p.u('uRise'), st.rise);
      gl.uniform1f(p.u('uH'), H);
      gl.uniform1f(p.u('uOp'), st.op);
      gl.uniform1f(p.u('uProg'), st.prog);
      gl.uniform1f(p.u('uLpx'), e.Lpx);
      gl.uniform4f(p.u('uInk'), e.ink[0] / 255, e.ink[1] / 255, e.ink[2] / 255, e.ink[3] / 255);
      gl.uniform1i(p.u('uParam'), e.param ? 1 : 0);
      gl.uniform1i(p.u('uGlow'), isGlow ? 1 : 0);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.disable(gl.BLEND);
      gl.disable(gl.SCISSOR_TEST);
      if (isGlow) glowDirty = true;
    }
    flushGlow();
    bindTarget(gl, null, W, H);
    const p = this.full(this.pCopy);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, this.disp.tex);
    gl.uniform1i(p.u('uSrc'), 0);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
}
