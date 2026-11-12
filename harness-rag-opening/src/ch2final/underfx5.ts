/**
 * 第 30 轮（续 6）· 回程 A（57.0–59.2 s）的珠和金丝（GPU）：照 ch2_concept/final30_under.py 的 bead_draw（return24.draw_bead：金色玻璃珠，
 * 左上来光、高光、暖边，两层辉光；水下裹着气泡）和 threads_draw（金丝从珠沿 #02 / #07 的方向到水面——水下的一段按银丝那样画、测深；
 * 出了水面隔着窗看，每个点按平静水面的折射算到屏幕上（return24.fwd），画成屏幕上的线；窗里那颗星画 F9 的星芒）。
 */
import {GL, Prog, Target, VS_FULL, bindTarget, hexlin, program, sstep} from './glu';
import {CamU} from './under';
import {UnderFx} from './underfx';
import {UnderFx3} from './underfx3';
import {Breach} from './breach';

type V = number[];
export interface RetData {stars: {dw: V; da: V}[]; thread_air: number; f9_thread: number; YS: number; NEFF: number}

const BEAD_FS = `#version 300 es
precision highp float;
uniform vec2 uRes, uC; uniform float uR;
out vec4 o;
vec3 L_(float r, float g, float b) { return pow(vec3(r, g, b) / 255.0, vec3(2.2)); }
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
void main() {
  float xx = gl_FragCoord.x - 0.5, yy = uRes.y - gl_FragCoord.y - 0.5;
  float ox = (xx + 0.5 - uC.x) / uR, oy = (uC.y - yy - 0.5) / uR, d = sqrt(ox * ox + oy * oy);
  float cov = clamp((uR - d * uR) + 0.5, 0.0, 1.0);
  vec3 body = L_(120., 52., 12.) * (0.85 + 0.35 * (1.0 - d * d)) + L_(255., 176., 80.) * (1.25 * exp(-d * d / 0.30));
  float rimw = ss(0.80, 0.985, d) * (1.0 - ss(0.985, 1.0, d));
  body += L_(255., 214., 150.) * (0.9 * rimw);
  float sp = exp(-((ox + 0.36) * (ox + 0.36) + (oy - 0.42) * (oy - 0.42)) / (2.0 * 0.10 * 0.10));
  body += L_(255., 250., 236.) * (2.6 * sp);
  float ang = atan(oy, ox);
  float cr = clamp(cos(ang + 3.141592653589793 / 4.0), 0.0, 1.0);
  body += L_(255., 196., 110.) * (0.55 * exp(-pow((d - 0.70) / 0.12, 2.0)) * cr * cr);
  o = vec4(body * cov, cov);
}`;

export class UnderFx5 {
  gl: GL; R: RetData; fx: UnderFx; fx3: UnderFx3; pBead: Prog; vao: WebGLVertexArrayObject; breach: Breach | null = null;   // r30 续 22
  constructor(gl: GL, R: RetData, fx: UnderFx, fx3: UnderFx3) {
    this.gl = gl; this.R = R; this.fx = fx; this.fx3 = fx3;
    this.pBead = program(gl, VS_FULL, BEAD_FS, 'under bead'); this.vao = gl.createVertexArray()!;
  }
  private proj(c: CamU, P: V, W: number, H: number) {
    const d = [P[0] - c.pos[0], P[1] - c.pos[1], P[2] - c.pos[2]];
    const z0 = d[0] * c.f[0] + d[1] * c.f[1] + d[2] * c.f[2], z = Math.abs(z0) < 1e-6 ? 1e-6 : z0;
    return [W / 2 + (c.F * (d[0] * c.r[0] + d[1] * c.r[1] + d[2] * c.r[2])) / z, H / 2 - (c.F * (d[0] * c.u[0] + d[1] * c.u[1] + d[2] * c.u[2])) / z, z0];
  }
  /** final30_under.refr_px: a point above the water seen from under it through a flat surface */
  private refr(c: CamU, X: V, W: number, H: number) {
    const C = c.pos, YS = this.R.YS, n = this.R.NEFF, hc = YS - C[1], t = Math.max(X[1] - YS, 1e-9);
    const h = [X[0] - C[0], X[2] - C[2]], rho = Math.hypot(h[0], h[1]);
    let Q: V;
    if (rho < 1e-9) Q = [C[0], YS, C[2]];
    else {
      let lo = 0, hi = rho;
      for (let i = 0; i < 48; i++) {
        const s = (lo + hi) / 2, g = n * Math.sin(Math.atan2(s, hc)) - Math.sin(Math.atan2(rho - s, t));
        if (g > 0) hi = s; else lo = s;
      }
      const s = (lo + hi) / 2; Q = [C[0] + (h[0] / rho) * s, YS, C[2] + (h[1] / rho) * s];
    }
    return this.proj(c, Q, W, H);
  }
  /** the bead and its threads (row r: bead at r[67..69], radius r[70], shell r[73]) */
  draw(out: Target, c: CamU, t: number, r: number[], g0: WebGLTexture) {
    const rb = r[70];
    if (!(t >= 58.0) || rb < 1e-4) return;
    const gl = this.gl, {w: W, h: H} = out, k = W / 1920, P = [r[67], r[68], r[69]], R = this.R, YS = R.YS;
    // threads (final30_under.threads_draw): under water as silk, through the window as a screen curve; the star there
    const kb = R.f9_thread * sstep(58.0, 58.2, t), GOLD = hexlin('#FFC46B');
    for (const {dw, da} of R.stars) {
      let S: V = P, uw: V[] | null = null;
      if (P[1] < YS) {
        const tt = (YS - P[1]) / dw[1]; S = [P[0] + dw[0] * tt, P[1] + dw[1] * tt, P[2] + dw[2] * tt];
        uw = []; for (let i = 0; i < 60; i++) { const a = i === 59 ? 1 : i * (1 / 59); uw.push([0, 1, 2].map((q) => a * (S[q] - P[q]) + P[q])); }
      }
      if (uw) this.fx3.silk(out, c, g0, uw, Array(uw.length).fill(kb), GOLD, 1.2);
      const air: V[] = [];
      for (let i = 0; i < 120; i++) {
        const s = i === 119 ? 1 : i * (1 / 119), L = R.thread_air * s * s;
        air.push(this.refr(c, [S[0] + da[0] * L, S[1] + da[1] * L + 1e-6, S[2] + da[2] * L], W, H));
      }
      this.fx3.silk2d(out, air, kb, GOLD, 1.2);
      const q = this.proj(c, [c.pos[0] + dw[0] * 1000, c.pos[1] + dw[1] * 1000, c.pos[2] + dw[2] * 1000], W, H);
      if (q[2] > 0) this.fx3.star(out, q[0], q[1], hexlin('#FFC468'), 1.0, 1.4, 7.0, 0.15, 44 * k);
    }
    // the bead (final30_under.bead_draw); r30 续 22: above the surface, seen through it (centre and rim refracted); the breach round it
    let cx: number, cy: number, Rp: number;
    if (P[1] > YS) {
      const q0 = this.refr(c, P, W, H), q1 = this.refr(c, [P[0] + c.r[0] * rb, P[1] + c.r[1] * rb, P[2] + c.r[2] * rb], W, H);
      if (q0[2] <= 0.05) return;
      cx = q0[0]; cy = q0[1]; Rp = Math.hypot(q1[0] - q0[0], q1[1] - q0[1]);
    } else {
      const q = this.proj(c, P, W, H);
      if (q[2] <= 0.05) return;
      cx = q[0]; cy = q[1]; Rp = (rb * c.F) / Math.hypot(P[0] - c.pos[0], P[1] - c.pos[1], P[2] - c.pos[2]);
    }
    if (this.breach) this.breach.burst(out, cx, cy, Rp, t);
    const x0 = Math.max(0, Math.floor(cx - Rp - 4)), x1 = Math.min(W, Math.ceil(cx + Rp + 4)), y0 = Math.max(0, Math.floor(cy - Rp - 4)), y1 = Math.min(H, Math.ceil(cy + Rp + 4));
    if (x0 < x1 && y0 < y1) {
      bindTarget(gl, out); const p = this.pBead; gl.useProgram(p.p); gl.bindVertexArray(this.vao);
      gl.uniform2f(p.u('uRes'), W, H); gl.uniform2f(p.u('uC'), cx, cy); gl.uniform1f(p.u('uR'), Rp);
      gl.enable(gl.SCISSOR_TEST); gl.scissor(x0, H - y1, x1 - x0, y1 - y0);
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.disable(gl.BLEND); gl.disable(gl.SCISSOR_TEST);
    }
    const L_ = (a: number, b: number, cc: number) => [a, b, cc].map((v) => Math.pow(v / 255, 2.2));
    this.fx.shape(out, 0, cx, cy, 0.75 * Rp, 0.70, L_(255, 176, 84), 1);
    this.fx.shape(out, 0, cx, cy, 1.5 * Rp, 0.12, L_(255, 150, 60), 1);
    const shell = r[73];
    if (shell > 0.002) this.fx.shape(out, 1, cx, cy, 1.35 * Rp, 0.9, [0, 0, 0], shell, 0, true);
  }
}
