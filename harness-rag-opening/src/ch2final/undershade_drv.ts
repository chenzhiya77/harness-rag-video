/**
 * 第 30 轮 · 水下着色的驱动：读 final30_under.py export_shade 的半浮点贴图（.bin.gz，浏览器里 DecompressionStream 解）、
 * 把藕 / 胶囊 / 贴花和每帧的签条参数打进一张数据贴图，按每 1/120 s 一行的表设镜头和设置，画 undershade.ts 的着色。
 */
import {GL, Prog, VS_FULL, program} from './glu';
import {CamU, HallData, Under, V3} from './under';
import {FOG_FS, FROX_FS, SHADE_FS} from './undershade';

export interface TexHead {name: string; w: number; h: number; c: number; dtype: 'f16' | 'f32' | 'u16'}
export interface HallFull extends HallData {
  tex: TexHead[]; rows: number[][]; canopy: {X0: number; Z0: number; res: number}; lm: {X0: number; Z0: number; res: number; kx: number; kz: number};
  ao: {X0: number; Z0: number; res: number}; periods: {caus: number; wave: number}; decals: number[][]; stand: number[][]; labels: string[]; seg_label: number[];
  consts: {YS: number; NEFF: number; SIG_T: V3; SIG_S: V3; MOON_E: V3; MOON_AIR: V3; LW: V3; AMB_TOP: V3; AMB_BOT: V3; moon: number; amb: number; spot: number[];
    fog_amb: number; shaft: number; hg_w: number; causL_T: number; FLC: V3; SILT: V3; WARM: V3};
  lant_h: number; silt_nb: number; bubbles: number[][]; bub_life: number; face: {u: V3; E1: V3};
  rows_hz: number; rows_t0: number; silt_hz: number; silt_t0: number; mb: {n: number; shutter: number};
}
async function fetchBin(url: string): Promise<ArrayBuffer> {
  const r = await fetch(url);
  const ds = r.body!.pipeThrough(new DecompressionStream('gzip'));
  return await new Response(ds).arrayBuffer();
}
/** textures that get mipmaps later (underfx.ts): their format must be colour-renderable */
const MIPMAPPED = new Set(['lant_em']);
export async function loadUnderTextures(gl: GL, D: HallFull, base: string, cpu?: Record<string, Float32Array>): Promise<Record<string, WebGLTexture>> {
  const bufs = await Promise.all(D.tex.map((h) => fetchBin(base + h.name + '.bin.gz')));
  if (cpu) D.tex.forEach((h, k) => { if (h.name in cpu) cpu[h.name] = new Float32Array(bufs[k].slice(0)); });     // f32 tables the CPU reads too
  const rh = D.tex.find((h) => h.name === 'rows');                 // the per-frame table (960 Hz), rows.bin.gz
  if (rh) { const f = new Float32Array(bufs[D.tex.indexOf(rh)].slice(0)); D.rows = Array.from({length: rh.h}, (_, i) => Array.from(f.subarray(i * rh.w, (i + 1) * rh.w))); }
  const out: Record<string, WebGLTexture> = {};
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
  D.tex.forEach((h, k) => {
    if (h.name === 'rows') return;                     // the per-frame table is read on the CPU only (taller than a texture may be)
    const t = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, t);
    if (h.dtype === 'u16') gl.texImage2D(gl.TEXTURE_2D, 0, gl.R16UI, h.w, h.h, 0, gl.RED_INTEGER, gl.UNSIGNED_SHORT, new Uint16Array(bufs[k]));
    else if (h.dtype === 'f32') {
      const fmt = [gl.R32F, gl.RG32F, gl.RGB32F, gl.RGBA32F][h.c - 1], ext = [gl.RED, gl.RG, gl.RGB, gl.RGBA][h.c - 1];
      gl.texImage2D(gl.TEXTURE_2D, 0, fmt, h.w, h.h, 0, ext, gl.FLOAT, new Float32Array(bufs[k]));
    }
    else if (h.c === 3 && MIPMAPPED.has(h.name)) {        // RGB16F is not colour-renderable: generateMipmap fails on it -> pad to RGBA16F
      const src = new Uint16Array(bufs[k]), n = h.w * h.h, dst = new Uint16Array(4 * n);
      for (let i = 0; i < n; i++) { dst[4 * i] = src[3 * i]; dst[4 * i + 1] = src[3 * i + 1]; dst[4 * i + 2] = src[3 * i + 2]; dst[4 * i + 3] = 0x3c00; }
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, h.w, h.h, 0, gl.RGBA, gl.HALF_FLOAT, dst);
    } else {
      const fmt = [gl.R16F, gl.RG16F, gl.RGB16F, gl.RGBA16F][h.c - 1], ext = [gl.RED, gl.RG, gl.RGB, gl.RGBA][h.c - 1];
      gl.texImage2D(gl.TEXTURE_2D, 0, fmt, h.w, h.h, 0, ext, gl.HALF_FLOAT, new Uint16Array(bufs[k]));
    }
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    out[h.name] = t;
  });
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4);
  return out;
}

const SHOW_HDR_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; out vec4 o;
void main() {
  vec3 x = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).rgb;
  vec3 a = clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
  o = vec4(pow(a, vec3(1.0 / 2.2)), 1.0);
}`;

type V = number[];
const crs = (a: V, b: V): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot3 = (a: V, b: V) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

export class UnderShade {
  gl: GL; U: Under; D: HallFull; tex: Record<string, WebGLTexture>;
  shade: Prog; show: Prog; frox: Prog; fog: Prog;
  fx: WebGLTexture | null = null; ffb: WebGLFramebuffer | null = null; fxKey = ''; out: WebGLTexture | null = null; ofb: WebGLFramebuffer | null = null;
  data: WebGLTexture; nseg: number; ncap: number; decRow: number;
  hdr: WebGLTexture | null = null; hfb: WebGLFramebuffer | null = null; W = 0; H = 0;
  constructor(U: Under, D: HallFull, tex: Record<string, WebGLTexture>) {
    const gl = U.gl; this.gl = gl; this.U = U; this.D = D; this.tex = tex;
    this.shade = program(gl, VS_FULL, SHADE_FS, 'under shade');
    this.show = program(gl, VS_FULL, SHOW_HDR_FS, 'under show hdr');
    this.frox = program(gl, VS_FULL, FROX_FS, 'under froxels');
    this.fog = program(gl, VS_FULL, FOG_FS, 'under fog');
    this.nseg = D.segs.length; this.ncap = D.caps.length; this.decRow = this.nseg + this.ncap;
    const rows = this.nseg + this.ncap + D.decals.length, data = new Float32Array(8 * 4 * rows);
    D.segs.forEach((r, i) => r.forEach((v, k) => (data[i * 32 + k] = v)));
    D.caps.forEach((r, j) => r.forEach((v, k) => (data[(this.nseg + j) * 32 + k] = v)));
    D.decals.forEach((r, j) => r.forEach((v, k) => (data[(this.decRow + j) * 32 + k] = v)));
    this.data = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, this.data);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, 8, rows);
    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, 8, rows, gl.RGBA, gl.FLOAT, data);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  }
  private ensure(W: number, H: number) {
    if (this.W === W && this.H === H) return;
    const gl = this.gl; this.W = W; this.H = H;
    this.hdr = gl.createTexture()!; gl.bindTexture(gl.TEXTURE_2D, this.hdr);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, W, H);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    this.hfb = gl.createFramebuffer()!; gl.bindFramebuffer(gl.FRAMEBUFFER, this.hfb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.hdr, 0);
  }
  /** the per-frame table row nearest t (120 Hz) */
  row(t: number) { const R = this.D.rows; const i = Math.max(0, Math.min(R.length - 1, Math.round((t - this.D.rows_t0) * this.D.rows_hz))); return R[i]; }
  /** the row's camera for a frame H pixels tall (the table is for 1920 x 1080) */
  cam(r: number[], H: number): CamU { return {pos: [r[1], r[2], r[3]], f: [r[4], r[5], r[6]], r: [r[7], r[8], r[9]], u: [r[10], r[11], r[12]], F: (r[13] * H) / 1080}; }
  /** labels shown this frame and which way they read (uw9r.shade_segs), into column 7 of the 藕 rows */
  private labels(c: CamU) {
    const gl = this.gl, D = this.D, n = this.nseg, buf = new Float32Array(4 * n);
    const proj = (q: V) => { const d = [q[0] - c.pos[0], q[1] - c.pos[1], q[2] - c.pos[2]]; const z = dot3(d, c.f); return [(c.F * dot3(d, c.r)) / z, -(c.F * dot3(d, c.u)) / z]; };
    for (let i = 0; i < n; i++) {
      const s = D.segs[i], A = [s[0], s[1], s[2]], u = [s[3], s[4], s[5]], r = s[6], L = s[7], C = [s[24], s[25], s[26]];
      const li = D.seg_label[i];
      if (li < 0 || Math.hypot(C[0] - c.pos[0], C[1] - c.pos[1], C[2] - c.pos[2]) > 16) continue;
      let e1 = crs([0, 1, 0], u); const l1 = Math.hypot(e1[0], e1[1], e1[2]); e1 = [e1[0] / l1, e1[1] / l1, e1[2] / l1]; const e2 = crs(u, e1);
      let vc = [c.pos[0] - C[0], c.pos[1] - C[1], c.pos[2] - C[2]]; const vu = dot3(vc, u);
      vc = [vc[0] - vu * u[0], vc[1] - vu * u[1], vc[2] - vu * u[2]];
      let phic = Math.atan2(dot3(vc, e2), dot3(vc, e1));
      phic = phic + 0.55 * (Math.PI / 2 - phic) * 0.6;
      const Ls = Math.min(0.62, 0.42 * L), s0 = 0.14 * L + 0.05, wphi = 0.075 / r;
      const A2 = [A[0] + u[0] * r, A[1] + u[1] * r, A[2] + u[2] * r];
      const ca = dot3([C[0] - A2[0], C[1] - A2[1], C[2] - A2[2]], u);
      const wpt = (sv: number, ph: number) => proj([0, 1, 2].map((k) => A2[k] + u[k] * (ca - sv) + r * (Math.cos(ph) * e1[k] + Math.sin(ph) * e2[k])));
      const pa0 = wpt(s0, phic), pa1 = wpt(s0 + Ls, phic), pb0 = wpt(s0 + Ls / 2, phic - wphi), pb1 = wpt(s0 + Ls / 2, phic + wphi);
      const flags = 1 + (pa1[0] > pa0[0] ? 2 : 0) + (pb1[1] < pb0[1] ? 4 : 0);
      buf.set([flags, phic, li, i === 0 ? 1 : 0], i * 4);
    }
    gl.bindTexture(gl.TEXTURE_2D, this.data);
    gl.texSubImage2D(gl.TEXTURE_2D, 0, 7, 0, 1, n, gl.RGBA, gl.FLOAT, buf);
  }
  /** G-buffer + shading (no fog) for chapter time t into this.hdr; returns the camera */
  render(t: number, W: number, H: number, cam?: CamU): CamU {      // cam: final30_half's water pass (its lens)
    const gl = this.gl, D = this.D, K = D.consts, r = this.row(t), c = cam ?? this.cam(r, H);
    this.U.gbuffer(c, W, H);
    this.ensure(W, H); this.labels(c);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.hfb); gl.viewport(0, 0, W, H);
    const p = this.shade; gl.useProgram(p.p);
    const T = this.tex; let unit = 0;
    const bind = (name: string, tex: WebGLTexture) => { gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, tex); gl.uniform1i(p.u(name), unit++); };
    bind('uG', this.U.g0!); bind('uData', this.data); bind('uT512', T.tex512); bind('uT256', T.tex256); bind('uWave', T.wave); bind('uSky', T.sky);
    bind('uCan', T.canopy); bind('uCanK', T.canopy_k); bind('uLmH', T.lm_h); bind('uLmId', T.lm_id); bind('uAO', T.ao);
    bind('uFaceAlb', T.face_alb); bind('uFaceEm', T.face_em); bind('uLabC', T.labels_c); bind('uLabAE', T.labels_ae); bind('uCanF', T.canopy_f);
    const f1 = (n: string, v: number) => gl.uniform1f(p.u(n), v), v3 = (n: string, v: number[]) => gl.uniform3fv(p.u(n), v);
    v3('uCamPos', c.pos); v3('uCamF', c.f); v3('uCamR', c.r); v3('uCamU', c.u); f1('uFoc', c.F); gl.uniform2f(p.u('uRes'), W, H);
    gl.uniform1i(p.u('uNseg'), this.nseg); gl.uniform1i(p.u('uDecRow'), this.decRow); gl.uniform1i(p.u('uNdec'), D.decals.length);
    f1('uYS', K.YS); f1('uNEFF', K.NEFF); f1('uMoon', r[66]); f1('uAmb', K.amb);
    v3('uSIGT', K.SIG_T); v3('uMOONE', K.MOON_E); v3('uMOONAIR', K.MOON_AIR); v3('uLW', K.LW); v3('uAMBT', K.AMB_TOP); v3('uAMBB', K.AMB_BOT);
    gl.uniform4f(p.u('uSpot'), K.spot[0], K.spot[1], K.spot[2], 0); f1('uSpotR', K.spot[3]); f1('uSpotG', K.spot[4]);
    v3('uCanO', [D.canopy.X0, D.canopy.Z0, D.canopy.res]); v3('uLmO', [D.lm.X0, D.lm.Z0, D.lm.res]); gl.uniform2f(p.u('uLmK'), D.lm.kx, D.lm.kz);
    v3('uAoO', [D.ao.X0, D.ao.Z0, D.ao.res]); f1('uTc', D.periods.caus); f1('uTw', D.periods.wave);
    // row: t pos3 f3 r3 u3 F | lamp3 li | xflow xstem label_em face_ao lamp_floor lamp_fog sh_fill sh_rad face_w | fish...
    v3('uLampP', [r[14], r[15], r[16]]); v3('uLampC', [1.0, Math.pow(201 / 255, 2.2), Math.pow(138 / 255, 2.2)]); f1('uLampI', r[17]);
    f1('uXflow', r[18]); f1('uXstem', r[19]); f1('uLabelEm', r[20]); f1('uFaceAo', r[21]); f1('uLampFloor', r[22]);
    f1('uShFill', r[24]); f1('uShRad', r[25]); f1('uStemRim', 0.5);
    // r30 续 4: | ... lant3 ls1 ls2 la1 la2 lamp_amp | fl3 fli | face wA wR wB | face_em_w 7
    v3('uLamp2P', [r[52], r[53], r[54]]); v3('uLamp2C', K.FLC); f1('uLamp2I', r[55]);
    gl.uniform3f(p.u('uFaceWs'), r[56], r[57], r[58]); gl.uniform1fv(p.u('uFaceEW'), r.slice(59, 66));
    // r30 续 6: | moon | bead3 rb shell | deck_w fine
    const fo = (D as any).canopy_f; gl.uniform4f(p.u('uFineO'), fo.X0, fo.Z0, fo.res, r[72]); f1('uDeckW', r[71]);
    const st = D.stand.slice(0, 96); gl.uniform1i(p.u('uNstand'), st.length); gl.uniform1i(p.u('uStandX'), st.findIndex((s) => s[4] === 3));
    if (D.stand.length > 96) throw new Error('undershade: ' + D.stand.length + ' standing leaves, the shader holds 96');
    gl.uniform4fv(p.u('uStand'), st.flatMap((s) => [s[0], s[1], s[2], s[3]]).concat(Array(384).fill(0)).slice(0, 384));
    gl.uniform4fv(p.u('uStandN'), st.flatMap((s) => [s[5], s[6], s[7], s[8]]).concat(Array(384).fill(0)).slice(0, 384));
    gl.bindVertexArray(this.U.vao); gl.drawArrays(gl.TRIANGLES, 0, 3);
    return c;
  }
  /** froxel in-scatter and its application: this.out = hdr + fog (uw9r.froxels / apply_froxels); froW = 560 at 1920 wide */
  fogPass(t: number, c: CamU, W: number, H: number, froW: number, nk = 24, tmax = 48) {
    const gl = this.gl, D = this.D, K = D.consts, r = this.row(t);
    const W2 = froW, H2 = Math.round((froW * H) / W), F2 = (c.F * H2) / H, key = W2 + 'x' + H2 + 'x' + nk;
    if (this.fxKey !== key) {
      this.fxKey = key;
      this.fx = gl.createTexture()!; gl.bindTexture(gl.TEXTURE_2D, this.fx);
      gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, W2, H2 * (nk + 1));
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
      this.ffb = gl.createFramebuffer()!; gl.bindFramebuffer(gl.FRAMEBUFFER, this.ffb);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.fx, 0);
    }
    if (!this.out) {
      this.out = gl.createTexture()!; gl.bindTexture(gl.TEXTURE_2D, this.out);
      gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, W, H);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
      this.ofb = gl.createFramebuffer()!; gl.bindFramebuffer(gl.FRAMEBUFFER, this.ofb);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.out, 0);
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.ffb); gl.viewport(0, 0, W2, H2 * (nk + 1));
    let p = this.frox; gl.useProgram(p.p); let unit = 0;
    const bind = (pp: Prog, name: string, tex: WebGLTexture) => { gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, tex); gl.uniform1i(pp.u(name), unit++); };
    const T = this.tex;
    bind(p, 'uJit', T['jit' + froW]); bind(p, 'uCausL', T.causL); bind(p, 'uCan', T.canopy); bind(p, 'uLmH', T.lm_h); bind(p, 'uLmId', T.lm_id);
    const f1 = (n: string, v: number) => gl.uniform1f(p.u(n), v), v3 = (n: string, v: number[]) => gl.uniform3fv(p.u(n), v);
    v3('uCamPos', c.pos); v3('uCamF', c.f); v3('uCamR', c.r); v3('uCamU', c.u); f1('uF2', F2); gl.uniform2i(p.u('uG2'), W2, H2);
    gl.uniform1i(p.u('uNk'), nk); f1('uTmax', tmax);
    f1('uYS', K.YS); f1('uMoon', r[66]); f1('uShaft', K.shaft); f1('uFogAmb', K.fog_amb); f1('uHgW', K.hg_w); f1('uCausLT', K.causL_T);
    v3('uSIGT', K.SIG_T); v3('uSIGS', K.SIG_S); v3('uMOONE', K.MOON_E); v3('uLW', K.LW); v3('uAMBT', K.AMB_TOP); v3('uAMBB', K.AMB_BOT);
    gl.uniform4f(p.u('uSpot'), K.spot[0], K.spot[1], K.spot[2], 0); f1('uSpotR', K.spot[3]); f1('uSpotGF', K.spot[5]);
    v3('uCanO', [D.canopy.X0, D.canopy.Z0, D.canopy.res]); v3('uLmO', [D.lm.X0, D.lm.Z0, D.lm.res]); gl.uniform2f(p.u('uLmK'), D.lm.kx, D.lm.kz);
    v3('uLampP', [r[14], r[15], r[16]]); v3('uLampC', [1.0, Math.pow(201 / 255, 2.2), Math.pow(138 / 255, 2.2)]); f1('uLampI', r[17]); f1('uLampFog', r[23]);
    v3('uLamp2P', [r[52], r[53], r[54]]); v3('uLamp2C', K.FLC); f1('uLamp2I', r[55]);
    gl.bindVertexArray(this.U.vao); gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.ofb); gl.viewport(0, 0, W, H);
    p = this.fog; gl.useProgram(p.p); unit = 0;
    bind(p, 'uHdr', this.hdr!); bind(p, 'uFrox', this.fx!);
    gl.uniform2i(p.u('uG2'), W2, H2); gl.uniform1i(p.u('uNk'), nk); gl.uniform1f(p.u('uTmax'), tmax); gl.uniform2f(p.u('uRes'), W, H);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  showHdr(W: number, H: number, src?: WebGLTexture) {
    const gl = this.gl;
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, W, H);
    gl.useProgram(this.show.p);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, src ?? this.hdr); gl.uniform1i(this.show.u('uSrc'), 0);
    gl.bindVertexArray(this.U.vao); gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.finish();
  }
}
