/**
 * 第 30 轮（续 4）· 水下的细处（GPU）：照 ch2_concept/final30_under.py 的 lantern_at（ov9.lantern3d：hero8.lantern 的画烘成贴图、
 * 两层暖光高斯、hero8.bubble 的气泡）和 particles3d（ov9.particles 的着色：斑点处的月光 = 冠层 × 阴影 × 水的透射，加环境光；
 * 远的是高斯点、近的是 bokeh）。坐标照 numpy：像素下标，高斯在像素中心 +0.5、bokeh 不加。
 * 续 4 第二步：马灯的大小和光晕照关键帧（final30_under.lant_look：画高 Hl 的倍数，F8a → F8r → F8b）；鱼尾扫起的泥（silt_draw：F8r 的一圈和尾迹、
 * F8b 往左上飘的一团，每 1/120 s 一行的表）；断面孔里冒的气泡（bubbles_draw，hero8.bubble，渐隐连压暗一起淡）。
 */
import {GL, Prog, Target, VS_FULL, bindTarget, program, sstep} from './glu';
import {CamU} from './under';
import {HallFull} from './undershade_drv';

const QUAD_VS_HEAD = `#version 300 es
precision highp float;
precision highp int;
uniform vec2 uRes;
const vec2 Q[6] = vec2[6](vec2(0, 0), vec2(1, 0), vec2(1, 1), vec2(0, 0), vec2(1, 1), vec2(0, 1));
vec4 pix2clip(vec2 p) { return vec4(p.x / uRes.x * 2.0 - 1.0, 1.0 - p.y / uRes.y * 2.0, 0.0, 1.0); }   // image px (y down) -> clip
`;
const SPRITE_VS = QUAD_VS_HEAD + `
uniform vec4 uBox;            // x0, y0, x1, y1 in image px
out vec2 vUV;
void main() { vec2 q = Q[gl_VertexID]; vUV = q; gl_Position = pix2clip(mix(uBox.xy, uBox.zw, q)); }`;
/** the lantern sprite: dst * (1 - a la) + (col k + em amp) la   (paste_rgba + em, ov9.lantern3d) */
const LANT_FS = `#version 300 es
precision highp float;
uniform sampler2D uCA, uEM; uniform float uK, uAmp, uLa;
in vec2 vUV; out vec4 o;
void main() {
  vec4 ca = texture(uCA, vUV); vec3 em = texture(uEM, vUV).rgb;
  o = vec4((ca.rgb * uK + em * uAmp) * uLa, ca.a * uLa);
}`;
/** core.add_gauss / hero8.bubble / frames.bokeh evaluated per pixel (image index coords) */
const SHAPE_FS = `#version 300 es
precision highp float;
uniform vec2 uRes; uniform int uKind; uniform vec2 uC; uniform float uS, uAmp, uWarm, uLa, uRim; uniform vec3 uCol;
out vec4 o;
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
void main() {
  float xx = gl_FragCoord.x - 0.5, yy = uRes.y - gl_FragCoord.y - 0.5;
  if (uKind == 0) {                                   // add_gauss: exp(-((x + .5 - cx)^2 + (y + .5 - cy)^2) / 2 s^2) * amp
    float g = exp(-((xx + 0.5 - uC.x) * (xx + 0.5 - uC.x) + (yy + 0.5 - uC.y) * (yy + 0.5 - uC.y)) / (2.0 * uS * uS)) * uAmp;
    o = vec4(uCol * g * uLa, 0.0);
  } else if (uKind == 1) {                            // hero8.bubble (Rb = uS)
    float Rb = uS, d = length(vec2(xx + 0.5 - uC.x, yy + 0.5 - uC.y)) / Rb;
    float disk = clamp((1.0 - d) * Rb / 1.2 + 0.5, 0.0, 1.0);
    float rim = exp(-pow((d - 0.96) / 0.035, 2.0)) + 0.35 * ss(0.6, 1.0, d) * disk;
    vec3 MC = pow(vec3(207.0, 221.0, 242.0) / 255.0, vec3(2.2));
    float hx = uC.x - 0.42 * Rb, hy = uC.y - 0.45 * Rb;
    float hg = exp(-(pow((xx - hx) / (0.16 * Rb), 2.0) + pow((yy - hy) / (0.10 * Rb), 2.0)));
    vec3 add = MC * (rim * 0.10 * uAmp) + MC * (hg * 0.5 * uAmp);
    if (uWarm > 0.0) {
      float lower = exp(-pow((d - 0.85) / 0.10, 2.0)) * ss(-0.2, 0.7, (yy - uC.y) / Rb);
      add += pow(vec3(1.0, 199.0 / 255.0, 102.0 / 255.0), vec3(2.2)) * (lower * 0.12 * uWarm);
    }
    o = vec4(add * uLa, 0.15 * disk * uLa);           // premultiplied: dst * (1 - .15 disk) + add
  } else {                                            // frames.bokeh (r = uS), no half-pixel shift
    float d = length(vec2(xx - uC.x, yy - uC.y)), r = uS;
    float disc = clamp((r - d) / 2.0 + 0.5, 0.0, 1.0), edge = exp(-pow((d - r * 0.93) / (0.06 * r), 2.0));
    o = vec4((disc * (1.0 - uRim) + edge * uRim + disc * 0.25 * pow(d / r, 2.0)) * uCol * uAmp, 0.0);
  }
}`;

/** a silt puff (final30_under.silt_draw = reveal25.puffs): rotated, stretched gaussian, alpha broken by two screen-space fbm tiles
 *  (cv2.resize to the frame), depth tested, colour = SILT * light * transmission (uCol0) + fog_at(d) * 0.9; premultiplied over */
const SILT_FS = `#version 300 es
precision highp float;
precision highp int;
uniform vec2 uRes; uniform vec2 uC; uniform float uRp, uSt, uCa, uSa, uA, uAmt, uD, uFogK; uniform vec4 uNz; uniform vec3 uCol0;
uniform sampler2D uNZ, uG, uFrox; uniform ivec2 uG2; uniform int uNk; uniform float uTmax;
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
vec2 nzAt(vec2 img) {                               // cv2.resize(tile, (W, H)) INTER_LINEAR: half-pixel centres, edge clamp
  ivec2 sz = textureSize(uNZ, 0);
  vec2 s = (img + 0.5) * vec2(sz) / uRes - 0.5;
  vec2 a = floor(s), f = s - a;
  ivec2 p0 = clamp(ivec2(a), ivec2(0), sz - 1), p1 = clamp(ivec2(a) + 1, ivec2(0), sz - 1);
  return mix(mix(texelFetch(uNZ, p0, 0).rg, texelFetch(uNZ, ivec2(p1.x, p0.y), 0).rg, f.x),
             mix(texelFetch(uNZ, ivec2(p0.x, p1.y), 0).rg, texelFetch(uNZ, p1, 0).rg, f.x), f.y);
}
void main() {
  float xx = gl_FragCoord.x - 0.5, yy = uRes.y - gl_FragCoord.y - 0.5;
  float dx = xx - uC.x, dy = yy - uC.y;
  float s_ = (dx * uCa + dy * uSa) / (uRp * uSt), t_ = (-dx * uSa + dy * uCa) / uRp;
  float mm = uA * exp(-(s_ * s_ + t_ * t_));
  vec2 nz = nzAt(vec2(xx, yy));
  float al = clamp(mm * clamp(uNz.x + uNz.y * nz.x + uNz.z * nz.y, 0.0, uNz.w), 0.0, 1.0) * uAmt;
  float Tc = texelFetch(uG, ivec2(gl_FragCoord.xy), 0).x; Tc = Tc < 1e29 ? Tc : 80.0;
  if (!(Tc > uD - 0.05)) al = 0.0;
  float d = clamp(uD, 0.0, edge(uNk)); int i = uNk + 1;
  for (int j = 0; j <= 64; j++) { if (j > uNk) break; if (edge(j) >= d) { i = j; break; } }
  int k = clamp(i - 1, 0, uNk - 1); float w = (d - edge(k)) / max(edge(k + 1) - edge(k), 1e-6);
  vec2 s = vec2((xx + 0.5) * float(uG2.x) / uRes.x - 0.5, (yy + 0.5) * float(uG2.y) / uRes.y - 0.5);
  vec3 fog = slice(k, s) * (1.0 - w) + slice(k + 1, s) * w;
  o = vec4((uCol0 + fog * (0.9 * uFogK)) * al, al);
}`;

/** marine snow: one quad per speck, everything decided in the vertex shader (ov9.particles via final30_under.particles3d) */
const SNOW_VS = QUAD_VS_HEAD + `
uniform sampler2D uSnow, uG, uCan, uLmH;
uniform vec3 uCamPos, uCamF, uCamR, uCamU; uniform float uFoc, uT; uniform vec3 uDrift; uniform float uCL;
uniform float uYS, uMoon, uAmb; uniform vec3 uSIGT, uMOONE, uLW, uAMBT; uniform vec3 uCanO, uLmO; uniform vec2 uLmK;
out vec3 vCol; out vec4 vP;      // colour * amp; (cx, cy, size param, kind 0 gauss / 2 bokeh)
vec4 samp(sampler2D t, vec2 xy) {
  ivec2 sz = textureSize(t, 0);
  vec2 q = floor(xy * 32.0 + 0.5); vec2 i0 = floor(q / 32.0); vec2 fr = (q - i0 * 32.0) / 32.0;
  ivec2 a = clamp(ivec2(i0), ivec2(0), sz - 1), b = clamp(ivec2(i0) + 1, ivec2(0), sz - 1);
  return mix(mix(texelFetch(t, ivec2(a.x, a.y), 0), texelFetch(t, ivec2(b.x, a.y), 0), fr.x), mix(texelFetch(t, ivec2(a.x, b.y), 0), texelFetch(t, ivec2(b.x, b.y), 0), fr.x), fr.y);
}
float lmShadow(vec3 P) {          // LightMap.shadow(P, None): bilinear taps, rad 1.1
  ivec2 sz = textureSize(uLmH, 0);
  float u = (P.x - uLmK.x * P.y - uLmO.x) / uLmO.z, v = (P.z - uLmK.y * P.y - uLmO.y) / uLmO.z;
  const float rad = 1.1;
  vec2 tap[5] = vec2[5](vec2(0.0), vec2(rad, 0.35 * rad), vec2(-rad, -0.35 * rad), vec2(0.35 * rad, -rad), vec2(-0.35 * rad, rad));
  float acc = 0.0;
  for (int k = 0; k < 5; k++) {
    float uu = u + tap[k].x, vv = v + tap[k].y; float u0 = floor(uu), v0 = floor(vv); float fu = uu - u0, fv = vv - v0;
    for (int c = 0; c < 4; c++) {
      int ax = c & 1, by = c >> 1; float w = (ax == 0 ? 1.0 - fu : fu) * (by == 0 ? 1.0 - fv : fv);
      ivec2 ij = clamp(ivec2(int(u0) + ax, int(v0) + by), ivec2(0), sz - 1);
      acc += texelFetch(uLmH, ij, 0).r > P.y + 0.03 ? w : 0.0;
    }
  }
  return 1.0 - acc / 5.0;
}
void main() {
  int i = gl_InstanceID;
  vec4 a = texelFetch(uSnow, ivec2(0, i), 0), b = texelFetch(uSnow, ivec2(1, i), 0);
  float dt = uT - 49.85;
  bool mote = b.w > 0.5;                              // F8b's silt motes (final30_under.motes_at): with the cloud
  vec3 P = mote ? a.xyz + uDrift : a.xyz + vec3(0.03 * sin(0.5 * dt + b.x), -0.012 * dt + 0.02 * sin(0.7 * dt + b.y), 0.03 * sin(0.45 * dt + b.z));
  vec3 dv = P - uCamPos; float z = dot(dv, uCamF), d = length(dv);
  float sx = uRes.x * 0.5 + uFoc * dot(dv, uCamR) / z, sy = uRes.y * 0.5 - uFoc * dot(dv, uCamU) / z;
  bool ok = (!mote || uCL > 0.002) && z > 0.3 && d < 11.0 && sx > -20.0 && sx < uRes.x + 20.0 && sy > -20.0 && sy < uRes.y + 20.0 && P.y > 0.02 && P.y < uYS - 0.05;
  if (ok) {
    ivec2 pc = ivec2(int(clamp(sx, 0.0, uRes.x - 1.0)), int(clamp(sy, 0.0, uRes.y - 1.0)));
    float Tc = texelFetch(uG, ivec2(pc.x, int(uRes.y) - 1 - pc.y), 0).x;
    Tc = Tc < 1e29 ? Tc : 80.0;
    ok = Tc >= d;
  }
  if (!ok) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); vCol = vec3(0.0); vP = vec4(0.0); return; }
  float du = max(uYS - P.y, 0.0) / uLW.y;
  float vis = 1.0 - 0.97 * samp(uCan, vec2((P.x + uLW.x * du - uCanO.x) / uCanO.z - 0.5, (P.z + uLW.z * du - uCanO.y) / uCanO.z - 0.5)).r;
  float sh = lmShadow(P);
  vec3 L = uMOONE * uMoon * (vis * sh) * exp(-uSIGT * du);
  vec3 bb = (L * 0.35 + uAMBT * uAmb * 0.6) * exp(-uSIGT * d) * (0.4 + 0.6 * a.w) * (mote ? uCL : 1.0);
  float bm = (bb.x + bb.y + bb.z) / 3.0;
  float size = 0.004 * uFoc / d, sc = uRes.x / 1920.0, R;
  if (size > 2.2 * sc) {             // frames.bokeh(sx, sy, size * 1.6, #CFE8E0 * mean(b) * 4, amp .10, rim .45)
    float r = size * 1.6; R = float(int(r + 4.0));
    vCol = pow(vec3(207.0, 232.0, 224.0) / 255.0, vec3(2.2)) * bm * 4.0 * 0.10; vP = vec4(sx, sy, r, 2.0);
  } else {                           // add_gauss(sx, sy, max(.55 sc, .6 size), #E8F2EA, mean(b) * 6 * (1 + 2.5 v))
    float sg = max(0.55 * sc, size * 0.6); R = float(int(sg * 4.0 + 2.0));
    vCol = pow(vec3(232.0, 242.0, 234.0) / 255.0, vec3(2.2)) * bm * 6.0 * (1.0 + 2.5 * vis * sh); vP = vec4(sx, sy, sg, 0.0);
  }
  vec2 q = Q[gl_VertexID];
  gl_Position = pix2clip(vec2(sx, sy) + (q * 2.0 - 1.0) * (R + 1.0));
}`;
const SNOW_FS = `#version 300 es
precision highp float;
uniform vec2 uRes;
in vec3 vCol; in vec4 vP; out vec4 o;
void main() {
  float xx = gl_FragCoord.x - 0.5, yy = uRes.y - gl_FragCoord.y - 0.5;
  if (vP.w < 1.0) {
    float s = vP.z; float g = exp(-((xx + 0.5 - vP.x) * (xx + 0.5 - vP.x) + (yy + 0.5 - vP.y) * (yy + 0.5 - vP.y)) / (2.0 * s * s));
    if (abs(xx - vP.x) > float(int(s * 4.0 + 2.0)) + 1.0 || abs(yy - vP.y) > float(int(s * 4.0 + 2.0)) + 1.0) g = 0.0;
    o = vec4(vCol * g, 0.0);
  } else {
    float d = length(vec2(xx - vP.x, yy - vP.y)), r = vP.z;
    float disc = clamp((r - d) / 2.0 + 0.5, 0.0, 1.0), edge = exp(-pow((d - r * 0.93) / (0.06 * r), 2.0));
    o = vec4((disc * 0.55 + edge * 0.45 + disc * 0.25 * pow(d / r, 2.0)) * vCol, 0.0);
  }
}`;

export class UnderFx {
  gl: GL; D: HallFull; tex: Record<string, WebGLTexture>;
  pLant: Prog; pShape: Prog; pSnow: Prog; pSilt: Prog; vao: WebGLVertexArrayObject; snow: WebGLTexture; nSnow: number; silt: Float32Array;
  constructor(gl: GL, D: HallFull & {snow: number[][]; lant_hl: number}, tex: Record<string, WebGLTexture>, silt: Float32Array) {
    this.gl = gl; this.D = D; this.tex = tex; this.silt = silt;
    this.pLant = program(gl, SPRITE_VS, LANT_FS, 'under lantern');
    this.pShape = program(gl, VS_FULL, SHAPE_FS, 'under shape');
    this.pSnow = program(gl, SNOW_VS, SNOW_FS, 'under snow');
    this.pSilt = program(gl, VS_FULL, SILT_FS, 'under silt');
    this.vao = gl.createVertexArray()!;
    for (const k of ['lant_ca', 'lant_em']) {           // the sprite is minified a lot: mipmaps
      gl.bindTexture(gl.TEXTURE_2D, tex[k]);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    }
    const S = D.snow; this.nSnow = S.length;
    const data = new Float32Array(8 * S.length);
    S.forEach((r, i) => data.set([r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7] ?? 0], i * 8));
    this.snow = gl.createTexture()!; gl.bindTexture(gl.TEXTURE_2D, this.snow);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, 2, S.length);
    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, 2, S.length, gl.RGBA, gl.FLOAT, data);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  }
  private project(c: CamU, P: number[], W: number, H: number) {
    const d = [P[0] - c.pos[0], P[1] - c.pos[1], P[2] - c.pos[2]];
    const z = d[0] * c.f[0] + d[1] * c.f[1] + d[2] * c.f[2];
    return [W / 2 + (c.F * (d[0] * c.r[0] + d[1] * c.r[1] + d[2] * c.r[2])) / z, H / 2 - (c.F * (d[0] * c.u[0] + d[1] * c.u[1] + d[2] * c.u[2])) / z, z, Math.hypot(d[0], d[1], d[2])];
  }
  shape(out: Target, kind: number, cx: number, cy: number, s: number, amp: number, col: number[], la: number, warm = 0, premult = false) {
    const gl = this.gl, p = this.pShape; gl.useProgram(p.p);
    gl.uniform2f(p.u('uRes'), out.w, out.h); gl.uniform1i(p.u('uKind'), kind); gl.uniform2f(p.u('uC'), cx, cy);
    gl.uniform1f(p.u('uS'), s); gl.uniform1f(p.u('uAmp'), amp); gl.uniform1f(p.u('uWarm'), warm); gl.uniform1f(p.u('uLa'), la); gl.uniform1f(p.u('uRim'), 0.45);
    gl.uniform3fv(p.u('uCol'), col);
    const R = kind === 0 ? Math.trunc(s * 4 + 2) + 1 : s + 6;           // scissor to the shape's window (add_gauss: r = int(4 sig + 2))
    gl.enable(gl.SCISSOR_TEST);
    const x0 = Math.max(0, Math.floor(cx - R)), x1 = Math.min(out.w, Math.ceil(cx + R + 1)), y0 = Math.max(0, Math.floor(cy - R)), y1 = Math.min(out.h, Math.ceil(cy + R + 1));
    if (x0 < x1 && y0 < y1) {
      gl.scissor(x0, out.h - y1, x1 - x0, y1 - y0);
      gl.enable(gl.BLEND); premult ? gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA) : gl.blendFunc(gl.ONE, gl.ONE);
      gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    gl.disable(gl.SCISSOR_TEST); gl.disable(gl.BLEND);
  }
  /** ov9.lantern3d at the previz lantern, lant_h tall, its glow from the keyframes (lk = s1, s2 in Hl, a1, a2, sprite amp), faded by la */
  lantern(out: Target, c: CamU, lp: number[], la: number, lk: number[]) {
    if (la <= 0.01) return;
    const gl = this.gl, {w: W, h: H} = out;
    const [sx, sy, z, d] = this.project(c, lp, W, H);
    if (z <= 0.05) return;
    const Hl = (this.D.lant_h * c.F) / d, S2 = 2.2 * Hl, amp = lk[4];
    const tm = this.D.consts.SIG_T.reduce((s, v) => s + Math.exp(-v * d), 0) / 3;
    bindTarget(gl, out);
    const p = this.pLant; gl.useProgram(p.p);
    gl.uniform2f(p.u('uRes'), W, H); gl.uniform4f(p.u('uBox'), sx - S2 / 2, sy - S2 / 2, sx + S2 / 2, sy + S2 / 2);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.tex.lant_ca); gl.uniform1i(p.u('uCA'), 0);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, this.tex.lant_em); gl.uniform1i(p.u('uEM'), 1);
    gl.uniform1f(p.u('uK'), 0.6 + 0.4 * tm); gl.uniform1f(p.u('uAmp'), amp); gl.uniform1f(p.u('uLa'), la);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.bindVertexArray(this.vao); gl.drawArrays(gl.TRIANGLES, 0, 6);
    gl.disable(gl.BLEND);
    const WARM = [1.0, Math.pow(201 / 255, 2.2), Math.pow(138 / 255, 2.2)];
    this.shape(out, 0, sx, sy, lk[0] * Hl, lk[2], WARM, la);
    this.shape(out, 0, sx, sy, lk[1] * Hl, lk[3], WARM, la);
    this.shape(out, 1, sx, sy + Hl * 0.06, Hl * 1.25 * 0.62, 0.9, [0, 0, 0], la, 0.6, true);
  }
  /** the silt puffs at table row fi (final30_under.silt_draw), over out. r33: fi is fractional -- the puffs are blended between
   *  the two 1/120 s rows around it (the screen angle the short way round); within 1e-3 of a row it is that row as before */
  siltPass(out: Target, c: CamU, fi: number, g0: WebGLTexture, frox: WebGLTexture, W2: number, H2: number, nk = 24, tmax = 48, fogK = 1) {
    const gl = this.gl, D = this.D, K = D.consts, nb = D.silt_nb, {w: W, h: H} = out, p = this.pSilt;
    const nr = this.silt.length / (16 * nb), k = Math.round(fi), on = Math.abs(fi - k) < 1e-3;
    const i = on ? k : Math.floor(fi), j = on ? k : Math.min(nr - 1, i + 1), w = on ? 0 : fi - i, qw = new Float32Array(16);
    bindTarget(gl, out); gl.useProgram(p.p);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.tex.silt_nz); gl.uniform1i(p.u('uNZ'), 0);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, g0); gl.uniform1i(p.u('uG'), 1);
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, frox); gl.uniform1i(p.u('uFrox'), 2);
    gl.uniform2f(p.u('uRes'), W, H); gl.uniform2i(p.u('uG2'), W2, H2); gl.uniform1i(p.u('uNk'), nk); gl.uniform1f(p.u('uTmax'), tmax); gl.uniform1f(p.u('uFogK'), fogK);
    gl.enable(gl.SCISSOR_TEST); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.bindVertexArray(this.vao);
    let n = 0;
    for (let b = 0; b < nb; b++) {
      let q = this.silt.subarray((i * nb + b) * 16, (i * nb + b + 1) * 16);
      if (w > 0) {
        const q1 = this.silt.subarray((j * nb + b) * 16, (j * nb + b + 1) * 16);
        for (let m = 0; m < 16; m++) qw[m] = q[m] + (q1[m] - q[m]) * w;
        qw[6] = q[6] + ((((q1[6] - q[6]) % 360) + 540) % 360 - 180) * w;      // the screen angle (deg) the short way
        q = qw;
      }
      // p3 R a st ang amt | n0 k1 k2 nmax | Lm3 -
      const R = q[3], a = q[4], st = q[5], ang = q[6], amt = q[7];
      if (a * amt <= 1e-4) continue;
      const [sx, sy, z, d] = this.project(c, [q[0], q[1], q[2]], W, H);
      if (z <= 0.05) continue;
      const rp = (R * c.F) / d, ext = 3.2 * rp * Math.max(st, 1);
      const x0 = Math.trunc(Math.max(0, sx - ext)), x1 = Math.trunc(Math.min(W, sx + ext)), y0 = Math.trunc(Math.max(0, sy - ext)), y1 = Math.trunc(Math.min(H, sy + ext));
      if (x0 >= x1 || y0 >= y1) continue;
      gl.scissor(x0, H - y1, x1 - x0, y1 - y0);
      gl.uniform2f(p.u('uC'), sx, sy); gl.uniform1f(p.u('uRp'), rp); gl.uniform1f(p.u('uSt'), st);
      gl.uniform1f(p.u('uCa'), Math.cos((ang * Math.PI) / 180)); gl.uniform1f(p.u('uSa'), Math.sin((ang * Math.PI) / 180));
      gl.uniform1f(p.u('uA'), a); gl.uniform1f(p.u('uAmt'), amt); gl.uniform1f(p.u('uD'), d); gl.uniform4f(p.u('uNz'), q[8], q[9], q[10], q[11]);
      gl.uniform3fv(p.u('uCol0'), [0, 1, 2].map((k) => K.SILT[k] * q[12 + k] * Math.exp(-K.SIG_T[k] * d)));
      gl.drawArrays(gl.TRIANGLES, 0, 3); n++;
    }
    gl.disable(gl.SCISSOR_TEST); gl.disable(gl.BLEND);
    return n;
  }
  /** bubbles out of the opened holes (final30_under.bubbles_draw): positions from the table, hero8.bubble, the fade on the darkening too */
  bubbles(out: Target, c: CamU, t: number) {
    const D = this.D, {w: W, h: H} = out, sc = W / 1920, u = D.face.u, E1 = D.face.E1, life = D.bub_life;
    let n = 0;
    for (const b of D.bubbles) {
      const [px, py, pz, tb, v, r, ph, off, du] = b, age = t - tb;
      if (age < 0 || age > life) continue;
      const side = off + 0.006 * Math.sin(9.0 * age + ph);
      const P = [px + u[0] * du + E1[0] * side, py + u[1] * du + v * age + E1[1] * side, pz + u[2] * du + E1[2] * side];
      if (P[1] > D.consts.YS - 0.02) continue;
      const [sx, sy, z, d] = this.project(c, P, W, H);
      if (z <= 0.05) continue;
      const x = Math.min(Math.max((age - (life - 0.5)) / 0.5, 0), 1), fade = 1 - x * x * (3 - 2 * x);
      this.shape(out, 1, sx, sy, Math.max(1.2 * sc, (r * Math.min(1, age / 0.08) * c.F) / d), 0.6, [0, 0, 0], fade, 0, true);
      n++;
    }
    return n;
  }
  /** marine snow into out (additive) */
  snowPass(out: Target, c: CamU, t: number, g0: WebGLTexture, moon: number) {
    const gl = this.gl, D = this.D, K = D.consts, p = this.pSnow;
    bindTarget(gl, out); gl.useProgram(p.p);
    let unit = 0;
    const bind = (name: string, tex: WebGLTexture) => { gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, tex); gl.uniform1i(p.u(name), unit++); };
    bind('uSnow', this.snow); bind('uG', g0); bind('uCan', this.tex.canopy); bind('uLmH', this.tex.lm_h);
    gl.uniform2f(p.u('uRes'), out.w, out.h);
    gl.uniform3fv(p.u('uCamPos'), c.pos); gl.uniform3fv(p.u('uCamF'), c.f); gl.uniform3fv(p.u('uCamR'), c.r); gl.uniform3fv(p.u('uCamU'), c.u);
    gl.uniform1f(p.u('uFoc'), c.F); gl.uniform1f(p.u('uT'), t);
    const E1 = (D as any).face.E1 as number[];
    gl.uniform3fv(p.u('uDrift'), [0, 1, 2].map((k) => (-E1[k] * 0.06 + (k === 1 ? 0.05 : 0)) * (t - 54.0)));
    gl.uniform1f(p.u('uCL'), sstep(53.0, 53.6, t) * (1 - sstep(55.5, 56.5, t)));
    gl.uniform1f(p.u('uYS'), K.YS); gl.uniform1f(p.u('uMoon'), moon); gl.uniform1f(p.u('uAmb'), K.amb);
    gl.uniform3fv(p.u('uSIGT'), K.SIG_T); gl.uniform3fv(p.u('uMOONE'), K.MOON_E); gl.uniform3fv(p.u('uLW'), K.LW); gl.uniform3fv(p.u('uAMBT'), K.AMB_TOP);
    gl.uniform3fv(p.u('uCanO'), [D.canopy.X0, D.canopy.Z0, D.canopy.res]); gl.uniform3fv(p.u('uLmO'), [D.lm.X0, D.lm.Z0, D.lm.res]); gl.uniform2f(p.u('uLmK'), D.lm.kx, D.lm.kz);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
    gl.bindVertexArray(this.vao); gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, this.nSnow);
    gl.disable(gl.BLEND);
  }
}
