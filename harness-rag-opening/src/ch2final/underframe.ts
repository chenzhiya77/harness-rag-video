/**
 * 第 30 轮 · 水下 49.85–57 s 的一帧（成片）：under.ts 的 G-buffer → undershade 的着色 → froxel 雾 → 马灯（underfx）→ 鱼（chars.ts，照 fish9.place：
 * 乘水的透射 exp(−SIG_T · d · 0.35) × 1.05、加鱼身中心那一像素的雾 × 0.8，摆尾）→ 浮游的斑点（underfx）→ 收尾（post.ts：泛光 0.30、× 1.05、暗角 0.30、颗粒 0.010）。
 * 续 4 第二步：马灯之后加鱼尾扫起的泥、断面孔里的气泡（underfx），都在鱼之前。第五步：运动模糊——一帧 = 180° 快门（1/120 s）里 8 个子帧的 hdr 平均，再泛光、收尾
 * （final30_under.ref / sub_times；逐帧的表 1920 Hz，子帧正好落在格点上）。第三步：马灯之前画页和它的光，马灯之后画银丝、金丝（underfx3）。
 * 和 ch2_concept/final30_under.py ref 的同一时刻逐像素比（Python 那边颗粒另算）。
 */
import {GL, Prog, Target, VS_FULL, bindTarget, loadImage, program, target} from './glu';
import {Chars, CharsData} from './chars';
import {CamU, Under} from './under';
import {HallFull, UnderShade, loadUnderTextures} from './undershade_drv';
import {Post} from './post';
import {UnderFx} from './underfx';
import {HallSilk, UnderFx3} from './underfx3';
import {HallSmall, UnderFx4} from './underfx4';
import {RetData, UnderFx5} from './underfx5';
import {Dive} from './dive';
import {Breach} from './breach';

export const UNDER_T0 = 49.85, UNDER_T1 = 59.271;                  // r30 续 6: on to the breach (回程 A); 续 22: through it (the lens crosses at 59.273 s)
const ACC_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; uniform float uK; out vec4 o;
void main() { vec4 c = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0); o = (any(isnan(c)) || any(isinf(c)) ? vec4(0.0) : c) * uK; }`;   // one bad pixel would black out a box through the bloom
const FRO_W = 560;                                   // froxel grid width at 1920 (final30_under.ref: 560 * max(ss, 0.75))

export class UnderFrame {
  gl: GL; D: HallFull; U: Under; S: UnderShade; ch: Chars; post: Post; fx: UnderFx; fx3: UnderFx3; fx4: UnderFx4; fx5: UnderFx5; outT: Target; accT: Target; pAcc: Prog; vao: WebGLVertexArrayObject; bgT: Target; fishEnv: Record<string, number | number[]>;
  W: number; H: number; dive: Dive | null = null; birdEnv: Record<string, number | number[]> = {};
  breach: Breach | null = null;                                      // r30 续 22: the breach (fx5) and the crossing's wet lens
  /** r32 reads (S9, src/ch2r32/reads.ts): the lens pushed toward the page; the answer's glyphs flying into the 西行 hole. Unset = as exported */
  camOv: ((t: number, c: CamU) => CamU) | null = null;
  s9glyphs: ((t: number, c: CamU) => Parameters<Dive['floatGlyphs']>[2]) | null = null;
  setBreach(b: Breach | null) { this.breach = b; this.fx5.breach = b; }
  private constructor(gl: GL, W: number, H: number, D: HallFull, tex: Record<string, WebGLTexture>, CD: CharsData, ims: TexImageSource[], fishEnv: Record<string, number | number[]>, silt: Float32Array) {
    this.gl = gl; this.W = W; this.H = H; this.D = D;
    this.U = new Under(gl, D);
    this.S = new UnderShade(this.U, D, tex);
    const [wingA, wingB, wingC, fold, foldA, finMed, finPar, finAlpha, glyph] = ims;
    this.ch = new Chars(gl, CD, {wingA, wingB, wingC, fold, foldA, finMed, finPar, finAlpha, glyph});
    this.post = new Post(gl, W, H);
    this.outT = target(gl, W, H); this.bgT = target(gl, W, H); this.accT = target(gl, W, H);
    this.pAcc = program(gl, VS_FULL, ACC_FS, 'under accumulate'); this.vao = gl.createVertexArray()!;
    this.fx = new UnderFx(gl, D as any, tex, silt);
    this.fx3 = new UnderFx3(gl, D as HallSilk, tex);
    this.fx4 = new UnderFx4(gl, D as HallSmall, tex);
    this.fx5 = new UnderFx5(gl, (D as any).ret as RetData, this.fx, this.fx3);
    this.fishEnv = fishEnv;
  }
  static async load(gl: GL, W: number, H: number, file: (p: string) => string): Promise<UnderFrame> {
    const [D, CD, ...ims] = await Promise.all([
      fetch(file('ch2final/under/hall.json')).then((r) => r.json()),
      fetch(file('ch2final/chars.json')).then((r) => r.json()),
      ...['chars_wing_a', 'chars_wing_b', 'chars_wing_c', 'chars_fold', 'chars_fold_a', 'chars_fin_med', 'chars_fin_par', 'chars_fin_alpha', 'chars_glyph'].map((n) => loadImage(file('ch2final/' + n + '.png'))),
    ]);
    const cpu: Record<string, Float32Array> = {silt: new Float32Array(0)};
    const tex = await loadUnderTextures(gl, D as HallFull, file('ch2final/under/'), cpu);
    const fr = new UnderFrame(gl, W, H, D as HallFull, tex, CD as CharsData, ims, (CD as any).env.fish.paint, cpu.silt);
    fr.birdEnv = (CD as any).env.bird.F8m;                      // (r30 续 14: the bird under the surface)
    return fr;
  }
  /** final30_under.fish_in_view: every corner in front of the lens and the box (pad 6) not empty */
  private fishInView(c: {pos: number[]; f: number[]; r: number[]; u: number[]; F: number}, r: number[]) {
    const {W, H} = this, P = [r[27], r[28], r[29]], X = [r[30], r[31], r[32]], Y = [r[33], r[34], r[35]], Z = [r[36], r[37], r[38]], MU = r[39];
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    for (const lx of [-0.6, 0.6]) for (const ly of [-0.6, 0.6]) for (const lz of [-1.25, 1.0]) {
      const w = [0, 1, 2].map((i) => P[i] + (X[i] * lx + Y[i] * ly + Z[i] * lz) * MU), d = w.map((v, i) => v - c.pos[i]);
      const z = d[0] * c.f[0] + d[1] * c.f[1] + d[2] * c.f[2];
      if (z <= 0.05) return false;
      const sx = W / 2 + (c.F * (d[0] * c.r[0] + d[1] * c.r[1] + d[2] * c.r[2])) / z, sy = H / 2 - (c.F * (d[0] * c.u[0] + d[1] * c.u[1] + d[2] * c.u[2])) / z;
      x0 = Math.min(x0, sx); x1 = Math.max(x1, sx); y0 = Math.min(y0, sy); y1 = Math.max(y1, sy);
    }
    return Math.trunc(Math.min(W, x1 + 6 + 1)) > Math.trunc(Math.max(0, x0 - 6)) && Math.trunc(Math.min(H, y1 + 6 + 1)) > Math.trunc(Math.max(0, y0 - 6));
  }
  /** ov9.fog_at(tr, d) at full-res pixel (px, py): the in-scatter from the lens to distance d, read back from the froxel stack */
  private fogAt(d: number, px: number, py: number, nk = 24, tmax = 48): number[] {
    const gl = this.gl, S = this.S, {W, H} = this;
    const W2 = FRO_W, H2 = Math.round((FRO_W * H) / W);
    const e = (k: number) => tmax * Math.pow(k / nk, 1.7);
    d = Math.min(Math.max(d, 0), e(nk));
    let i = 0; while (i <= nk && e(i) < d) i++;
    const k = Math.min(Math.max(i - 1, 0), nk - 1), w = (d - e(k)) / Math.max(e(k + 1) - e(k), 1e-6);
    const res = (s: number, n: number) => { let x0 = Math.floor(s), f = s - x0; if (x0 < 0) { x0 = 0; f = 0; } if (x0 >= n - 1) { x0 = n - 1; f = 0; } return [x0, f, Math.min(x0 + 1, n - 1)]; };
    const [x0, fx, x1] = res(((px + 0.5) * W2) / W - 0.5, W2), [y0, fy, y1] = res(((py + 0.5) * H2) / H - 0.5, H2);
    const px4 = new Float32Array(4);
    gl.bindFramebuffer(gl.FRAMEBUFFER, S.ffb);
    const at = (kk: number, x: number, y: number) => { gl.readPixels(x, kk * H2 + (H2 - 1 - y), 1, 1, gl.RGBA, gl.FLOAT, px4); return [px4[0], px4[1], px4[2]]; };
    const out = [0, 0, 0];
    for (const [kk, ww] of [[k, 1 - w], [k + 1, w]] as [number, number][]) {
      const c00 = at(kk, x0, y0), c10 = at(kk, x1, y0), c01 = at(kk, x0, y1), c11 = at(kk, x1, y1);
      for (let c = 0; c < 3; c++) out[c] += ww * ((c00[c] * (1 - fx) + c10[c] * fx) * (1 - fy) + (c01[c] * (1 - fx) + c11[c] * fx) * fy);
    }
    return out;
  }
  /** the frame at chapter time t into the canvas: the mean of the sub-frames (dbg 'mb1': one), then bloom + finish */
  render(t: number, grain: boolean, seed: number, dbg = '') {
    const {gl, W, H} = this, n = dbg.includes('mb1') ? 1 : this.D.mb.n, sh = this.D.mb.shutter;
    const wet = this.breach && this.breach.wetOn(t) ? this.breach : null;
    if (n <= 1) {
      this.sub(t, dbg); this.post.finish(this.outT.tex, {strength: 0.30, expo: 1.05, vignette: 0.30, grain: grain ? 0.010 : 0, seed, top: [0, 0, 0], bot: [0, 0, 0], out: wet ? wet.dispT : undefined});
      if (wet) wet.wet(wet.dispT, t, null, grain ? 0.010 : 0, seed);
      return;
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.accT.fb); gl.viewport(0, 0, W, H); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    for (let k = 0; k < n; k++) {
      this.sub(t + ((2 * k - (n - 1)) / (2 * n)) * sh, dbg);
      bindTarget(gl, this.accT); gl.useProgram(this.pAcc.p); gl.bindVertexArray(this.vao);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.outT.tex); gl.uniform1i(this.pAcc.u('uSrc'), 0); gl.uniform1f(this.pAcc.u('uK'), 1 / n);
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.disable(gl.BLEND);
    }
    this.post.finish(this.accT.tex, {strength: 0.30, expo: 1.05, vignette: 0.30, grain: grain ? 0.010 : 0, seed, top: [0, 0, 0], bot: [0, 0, 0], out: wet ? wet.dispT : undefined});
    if (wet) wet.wet(wet.dispT, t, null, grain ? 0.010 : 0, seed);   // r30 续 22: the crossing (final30_breach.wet_lens)
  }
  /** one sub-frame's hdr into outT: hall + fog -> small things -> page -> lantern -> silk -> silt -> bubbles -> (the dive) -> fish -> (glyphs)
   *  -> marine snow -> (the water gain).  cam: final30_half's water pass */
  sub(t: number, dbg: string, cam?: CamU) {
    const {S, W, H} = this;
    const c = S.render(t, W, H, cam ?? (this.camOv ? this.camOv(t, S.cam(S.row(t), H)) : undefined));
    S.fogPass(t, c, W, H, FRO_W);
    const src: Target = {tex: S.out!, fb: S.ofb!, w: W, h: H};
    this.ch.blit(src, this.outT);
    const r = S.row(t), fs = r[40], H2 = Math.round((FRO_W * H) / W);
    if (!dbg.includes('nosmall')) {                     // F8a's small things: root hairs, eelgrass, snails, the mud's bubbles, the entry bubbles
      this.fx4.hairs(this.outT, c, this.U.g0!, S.fx!, FRO_W, H2); this.fx4.eelgrass(this.outT, c, t, r[66], this.U.g0!, S.fx!, FRO_W, H2);
      this.fx4.snails(this.outT, c, r[66], this.U.g0!, S.fx!, FRO_W, H2); this.fx4.bubbles2(this.outT, c, t, this.U.g0!);
    }
    if (!dbg.includes('nopage')) this.fx3.page(this.outT, c, t, [r[44], r[45], r[46]], this.U.g0!, S.fx!, FRO_W, H2);
    if (!dbg.includes('nolant')) this.fx.lantern(this.outT, c, [r[44], r[45], r[46]], r[43], [r[47], r[48], r[49], r[50], r[51]]);
    if (!dbg.includes('nosilk')) this.fx3.silks(this.outT, c, t, this.U.g0!);
    if (this.s9glyphs && this.dive) this.dive.floatGlyphs(this.outT, c, this.s9glyphs(t, c));
    const ri = Math.max(0, Math.min(this.fx.silt.length / (16 * this.D.silt_nb) - 1, (t - this.D.silt_t0) * this.D.silt_hz));   // r33: fractional row
    if (!dbg.includes('nosilt')) this.fx.siltPass(this.outT, c, ri, this.U.g0!, S.fx!, FRO_W, Math.round((FRO_W * H) / W), 24, 48, dbg.includes('siltfog0') ? 0 : 1);
    if (!dbg.includes('nobub')) this.fx.bubbles(this.outT, c, t);
    if (!dbg.includes('nobead')) this.fx5.draw(this.outT, c, t, r, this.U.g0!);       // the answer bead and its threads (58.0 s on)
    if (this.dive) this.dive.water(this.outT, c, this.U.g0!, t, this.ch, this.birdEnv, (items) => this.fx4.drawBubbles(this.outT, c, items as any, this.U.g0!));
    const form = r[r.length - 2];                                 // r30 续 14: the fish's formation front (-1: formed), the water gain
    if (fs > 0.01 && !dbg.includes('nofish') && this.fishInView(c, r)) {
      this.ch.blit(this.outT, this.bgT);
      const P = [r[27], r[28], r[29]], X = [r[30], r[31], r[32]], Y = [r[33], r[34], r[35]], Z = [r[36], r[37], r[38]];
      const R = [[X[0], Y[0], Z[0]], [X[1], Y[1], Z[1]], [X[2], Y[2], Z[2]]];
      const dv = [P[0] - c.pos[0], P[1] - c.pos[1], P[2] - c.pos[2]], dfish = Math.hypot(dv[0], dv[1], dv[2]);
      const z = dv[0] * c.f[0] + dv[1] * c.f[1] + dv[2] * c.f[2];
      const sx = W / 2 + (c.F * (dv[0] * c.r[0] + dv[1] * c.r[1] + dv[2] * c.r[2])) / z, sy = H / 2 - (c.F * (dv[0] * c.u[0] + dv[1] * c.u[1] + dv[2] * c.u[2])) / z;
      const fpx = Math.trunc(Math.min(Math.max(sx, 0), W - 1)), fpy = Math.trunc(Math.min(Math.max(sy, 0), H - 1));
      const fog = this.fogAt(dfish, fpx, fpy).map((v) => v * 0.8);
      const SIG = this.D.consts.SIG_T, tint = SIG.map((s) => Math.exp(-s * dfish * 0.35) * 1.05);
      const env = {...this.fishEnv, tint, fog};
      this.ch.drawFish(this.outT, c, {P: P as [number, number, number], R, MU: r[39]}, {swim: r[41], phase: r[42], form: form > -0.9 ? form : undefined}, env, [0, 1, 0], this.bgT, 3, 0, 1);
    }
    if (this.dive) this.dive.glyphs(this.outT, c, t, r);
    if (!dbg.includes('nosnow')) this.fx.snowPass(this.outT, c, t, this.U.g0!, r[66]);
    if (this.dive) this.dive.gain(this.outT, r[r.length - 1]);
  }
}
