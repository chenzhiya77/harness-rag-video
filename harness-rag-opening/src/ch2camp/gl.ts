/**
 * Ch2Camp 的 WebGL2 合成器：按线性光叠 camp27_export.py 转好的层，收尾和 ch2_concept/camp24.py 一样
 * （半分辨率的发光层 + 亮处 → 四档高斯泛光 → x / (1 + 0.2x) → gamma 2.2 → 暗角 → 颗粒）。
 *  - 层：颜色是预乘的线性光，8 位编码 y = (x / (1 + x))^(1 / 2.2)；alpha 单独一张；叠加光的层（烟、火星）没有 alpha
 *  - 视差：每层按自己的类型和深度从输出像素反推回关键帧的像素（广告牌 / 地面 / 斜面 / 崖沿下的崖面），见 model.ts
 *  - 第一章的夜空和远处的地（0–1.6 s）是显示空间的贴图，在最后一遍和营地的画面按营地的覆盖度混
 *  - 崖沿下的崖壁（0.5–1.6 s）是 camp27_wall.py 画的两张贴图，挂在崖沿线下面（wall.json 的 lip_xz；地面在崖沿外也按它切掉）
 *  - 动（第 27 轮续三）：火光、马灯的光是单拆的一份（cf / cl），乘闪动加回去；火苗、围巾换帧（只换外框里那块）；
 *    烟、烽燧、吹沙、崖沿流沙按流动的噪声调亮暗，烟再摆一摆；星按格子噪声闪；驼队整层平移；火星是一颗颗粒子。
 *    这些调制在关键帧时刻（tKey = 3.0 s）都正好是 1 / 0，所以 3.0 s 的画面就是 F0b
 *  - 问题逐字飞（question.ts）：在问题层的位置上，照 camp24.draw_question 的顺序画火屑 → 每个字（字形贴图）和它的尾迹 → 光线 → 光标；
 *    字形贴图开方存的 8 位，载入时解码成线性的半浮点贴图再做 mipmap；光点按 camp24 的 2 倍画布取样（每个像素 4 个点平均）
 *  - 第 4 步：小黄鸭的「呆萌」右眼推近时换成矢量画（照贴图：略高的椭圆、檐下更黑的一圈、左上一颗高光），盖在小黄鸭那层上，
 *    推到 30 倍也清楚；最后一遍把画面淡进预演开头的暗蓝（6.0 s 接得上）
 */
import {CX, F, H, HC, HOR, W} from './model';
import type {BlobDraw, GlyphDraw, QMeta, QuestionDraw} from './question';
import type {AMeta, AnswerDraw, SpriteDraw} from './answer';

type Box = [number, number, number, number];
export type FrameMeta = {c: string; a: string; box: Box};
export type LayerMeta = {
  name: string;
  kind: 'inf' | 'billboard' | 'ground' | 'tilt';
  depth_m: number | number[] | null;
  blend: 'over' | 'add';
  box: Box | null;
  ebox?: Box;
  c?: string;
  a?: string;
  e?: string;
  cf?: string;
  cfbox?: Box;
  ef?: string;
  efbox?: Box;
  cl?: string;
  clbox?: Box;
  el?: string;
  elbox?: Box;
  frames?: FrameMeta[];
};
export type Spark = {x: number; y: number; h: number; amp: number; col: [number, number, number]; ln: number; ang: number};
export type Glyph = {ch: string; x: number; y: number; s: number; t: number; size: number; heat: number; tilt: number; gold: number};
export type Motion = {sparks: Spark[]; dust: [number, number, number, number][]; glyphs: Glyph[]; arc_len: number; fire_energy: number[]};
export type Manifest = {W: number; H: number; pad: [number, number, number, number]; layers: LayerMeta[]; info: Record<string, unknown>; motion?: Motion};

export type Flow = {amp: number; scale: number; vx: number; vy: number; tf: number};
export type LayerDraw = {
  opacity: number;
  edge?: boolean;
  lip?: boolean;
  noAlpha?: boolean;
  kind?: 'lipwall';
  /** (firelight flicker - 1): adds this many times the firelight share; lampK the same for the lantern */
  fireK?: number;
  lampK?: number;
  /** multiplies colour and emissive (#02 / #07 brightness); egain only the emissive (the fire's glow with its flames) */
  gain?: number;
  egain?: number;
  /** 0 = the base texture, k >= 1 = frames[k - 1] inside its box */
  frame?: number;
  /** source shift in keyframe px (the caravan walking: left, and down the trough a little) */
  shiftX?: number;
  shiftY?: number;
  /** brightness 1 + amp (N(t) - N(tKey)), the noise pattern moving with (vx, vy) px/s */
  flow?: Flow;
  /** stars: 1 + amp (N(cell, t) - N(cell, tKey)) */
  twinkle?: number;
  /** smoke: x offset amp * height^1.5 * (sin(w t + k y) - sin(w tKey + k y)), height 0 at y1, 1 at y0 */
  sway?: {amp: number; y0: number; y1: number; k: number; w: number};
  /** no depth of field for this layer */
  noDof?: boolean;
};
type WallSpec = {x0: number; x1: number; b0: number; b1: number; file: string};
export type WallMeta = {lip_xz: [number, number][]; coarse: WallSpec; detail: WallSpec};
/** one spark streak at the keyframe camera (px): head x, y, angle, length; linear colour, amplitude */
export type SparkDraw = {x: number; y: number; ang: number; ln: number; r: number; g: number; b: number; amp: number};
export type FrameParams = {
  cam: {x: number; y: number; z: number};
  pan: [number, number];
  layers: Record<string, LayerDraw>;
  wall: number;
  finish: number;
  grain: number;
  seed: number;
  /** chapter time and the keyframe's time (the modulations are neutral there) */
  t: number;
  tKey: number;
  /** drawn in place of the static 'sparks' layer (at the fire's depth) */
  sparks?: SparkDraw[];
  sparkDepth?: number;
  /** chapter 1 sky + land under the camp (0–1.6 s): campSky = how much of the camp's own sky shows; land = the land's similarity transform */
  ch1?: {campSky: number; land: number; landXf: {s: number; tx: number; ty: number} | null};
  /** drawn in place of the static 'text' layer (question.ts) */
  question?: QuestionDraw;
  /** the duck's right eye as a vector, over the duck layer: centre / radii in keyframe px on the duck's billboard, lit colours (linear) */
  eye?: {c: [number, number]; r: [number, number]; depth: number; inner: [number, number, number]; rim: [number, number, number]; hi: [number, number, number]; opacity: number;
    /** the highlight's brightness (the lantern), the flare at the catch, the reflections (campfire, the words' arc + one glint per word: [position 0..1, brightness]) */
    hiGain: number; glint: number; fire: number; arc: number; glints: [number, number][]};
  /** the end of the push: the picture goes to this display colour (the previz's dark at 6.0 s) */
  fade?: {amount: number; col: [number, number, number]};
  /** 62.2–66.6 s: the answer (answer.ts), drawn in place of the text layer */
  answer?: AnswerDraw;
  /** depth of field: aper = blur px at 1 m⁻¹ of defocus, focus (m along the view), the duck's face curving away from the eye (curv m / m²) */
  dof?: {aper: number; focus: number; curv: number; focusPt: [number, number]};
};

const VS = `#version 300 es
in vec2 aPos;
void main() { gl_Position = vec4(aPos, 0.0, 1.0); }`;

const COMMON = `#version 300 es
precision highp float;
precision highp int;
const float F = ${F.toFixed(1)}, HOR = ${HOR.toFixed(1)}, CX = ${CX.toFixed(1)}, HC = ${HC.toFixed(3)}, W = ${W.toFixed(1)}, H = ${H.toFixed(1)};
vec3 dec(vec3 y) { vec3 v = pow(y, vec3(2.2)); return v / max(vec3(1.0) - v, vec3(1e-4)); }
uniform vec2 uLip[48];      // the rim (cliff lip) in the camp's world: (X, Z) pairs, X ascending (public/ch2camp/wall/wall.json)
uniform int uNLip;
float edgeZ(float X) {
  if (X <= uLip[0].x) return uLip[0].y;
  for (int i = 1; i < 48; i++) {
    if (i >= uNLip) break;
    if (X <= uLip[i].x) { float u = (X - uLip[i - 1].x) / (uLip[i].x - uLip[i - 1].x); return mix(uLip[i - 1].y, uLip[i].y, u); }
  }
  return uLip[uNLip - 1].y;
}
float h31(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yzx + 33.33); return fract((p.x + p.y) * p.z); }
float vn3(vec3 p) {
  vec3 i = floor(p), f = fract(p); vec3 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(h31(i), h31(i + vec3(1, 0, 0)), u.x), mix(h31(i + vec3(0, 1, 0)), h31(i + vec3(1, 1, 0)), u.x), u.y),
             mix(mix(h31(i + vec3(0, 0, 1)), h31(i + vec3(1, 0, 1)), u.x), mix(h31(i + vec3(0, 1, 1)), h31(i + vec3(1, 1, 1)), u.x), u.y), u.z);
}
float fbm3(vec3 p) { return 0.55 * vn3(p) + 0.3 * vn3(p * 2.03 + 7.1) + 0.15 * vn3(p * 4.1 + 3.7); }
`;

const LAYER_FS = `${COMMON}
uniform sampler2D uC;
uniform sampler2D uA;
uniform sampler2D uCF;
uniform sampler2D uCL;
uniform sampler2D uFr;
uniform sampler2D uFrA;
uniform int uHasA, uKind, uEdge, uLipCut, uNoAlpha, uHasCF, uHasCL, uHasFr;
uniform vec4 uBox;          // layer box in source px (x0, y0, x1, y1)
uniform vec4 uCFBox, uCLBox, uFrBox;
uniform vec2 uOrigin;       // canvas px of keyframe px (0, 0): the pad
uniform vec2 uCanvas;       // canvas size, full-res px
uniform float uOut;         // output px -> frame px (1 full res, 2 half res)
uniform float uSrc;         // canvas px -> source px (1 colour / alpha, 0.5 emissive)
uniform vec2 uFrameSize;    // output buffer size
uniform float uDepth;
uniform vec4 uTilt;         // x0, d0, x1, d1
uniform vec3 uCam;          // camera, metres from the keyframe camera (X right, Y up, Z forward)
uniform vec2 uPan;          // whole-picture shift, px
uniform float uOpacity, uFireK, uLampK, uGain, uShiftX, uShiftY, uTwinkle, uT, uTKey;
uniform vec4 uFlow;         // amp, scale (px), vx, vy (px/s)
uniform float uFlowTF;      // the pattern's own change (1/s)
uniform vec4 uSway;         // amp (px), y0 (top), y1 (bottom), k (1/px)
uniform float uSwayW;       // rad/s
// depth of field (round 27 step 4): blur radius (px) = uDofAper * |1/z - 1/uFocus|; the duck's face falls away from the eye (uFocusPt,
// keyframe px on its billboard) by uCurv * r^2 m, so the rest of the duck goes soft first
uniform float uDofAper, uFocus, uCurv;
uniform vec2 uFocusPt;
out vec4 o;
vec2 bb(vec2 p, float d) {
  float k = d - uCam.z;
  return vec2(CX + ((p.x - CX) * k + F * uCam.x) / d, HOR + ((p.y - HOR) * k - F * uCam.y) / d);
}
vec4 boxed(sampler2D t, vec4 bx, vec2 cs, float lod) {
  vec2 uv = (cs - bx.xy) / (bx.zw - bx.xy);
  if (uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0) return vec4(0.0);
  return textureLod(t, uv, lod);
}
// the layer at output point p (frame px): premultiplied colour + alpha, 0 where the layer isn't
vec4 samp(vec2 p, float lod) {
  vec2 s = p;
  if (uKind == 1) {
    if (uDepth - uCam.z < 0.05) return vec4(0.0);
    s = bb(p, uDepth);
  } else if (uKind == 2) {
    float h = HC + uCam.y, dy = p.y - HOR;
    if (h <= 0.0 || dy <= 0.0) return vec4(0.0);
    float zr = F * h / dy, Zw = zr + uCam.z, Xw = uCam.x + (p.x - CX) * zr / F;
    if (Zw <= 0.05) return vec4(0.0);
    if (uLipCut == 1 && Zw < edgeZ(Xw)) return vec4(0.0);          // past the rim it is the drop (the wall is drawn there)
    s = vec2(CX + F * Xw / Zw, HOR + F * HC / Zw);
  } else if (uKind == 3) {
    for (int i = 0; i < 6; i++) {
      float d = uTilt.y + (uTilt.w - uTilt.y) * clamp((uTilt.x - s.x) / (uTilt.x - uTilt.z), 0.0, 1.0);
      s = bb(p, d);
    }
  } else if (uKind == 4) {
    // F0b's notch: under the lip it is the cliff face, hanging at the lip's depth column by column (like the wall); above it, the glow
    // over the edge lies on the ground. LIP is F0b's lip line (camp25_env.LIP), the same line the wall and the ground's cut follow
    vec2 sw = p;
    for (int i = 0; i < 8; i++) {
      float lp = 930.0 + 0.00034 * sw.x * sw.x + 3.0 * sin(sw.x / 37.0);
      sw = bb(p, F * HC / max(lp - HOR, 1.0));
    }
    if (sw.y >= 930.0 + 0.00034 * sw.x * sw.x + 3.0 * sin(sw.x / 37.0)) s = sw;
    else {
      float h = HC + uCam.y, dy = p.y - HOR;
      if (h <= 0.0 || dy <= 0.0) return vec4(0.0);
      float zr = F * h / dy, Zw = zr + uCam.z, Xw = uCam.x + (p.x - CX) * zr / F;
      if (Zw <= 0.05) return vec4(0.0);
      s = vec2(CX + F * Xw / Zw, HOR + F * HC / Zw);
    }
  }
  s.x += uShiftX;
  s.y += uShiftY;
  if (uSway.x != 0.0) {
    float hgt = clamp((uSway.z - s.y) / (uSway.z - uSway.y), 0.0, 1.0);
    s.x += uSway.x * pow(hgt, 1.5) * (sin(uSwayW * uT + uSway.w * s.y) - sin(uSwayW * uTKey + uSway.w * s.y));
  }
  vec2 c = s + uOrigin;
  if (uEdge == 1) c = clamp(c, vec2(0.5), uCanvas - 0.5);
  else if (c.x < 0.0 || c.y < 0.0 || c.x > uCanvas.x || c.y > uCanvas.y) return vec4(0.0);
  vec2 cs = c * uSrc;
  vec3 C; float A;
  bool inFr = false;
  vec3 lit = vec3(1.0);
  if (uHasFr == 1) {
    vec2 uf = (cs - uFrBox.xy) / (uFrBox.zw - uFrBox.xy);
    inFr = uf.x >= 0.0 && uf.y >= 0.0 && uf.x <= 1.0 && uf.y <= 1.0;
    if (inFr) { C = dec(textureLod(uFr, uf, lod).rgb); A = textureLod(uFrA, uf, lod).r; }
  }
  vec2 uv = (cs - uBox.xy) / (uBox.zw - uBox.xy);
  bool inBox = !(uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0);
  if (!inFr) {
    if (!inBox) return vec4(0.0);
    C = dec(textureLod(uC, uv, lod).rgb);
    A = uHasA == 1 ? textureLod(uA, uv, lod).r : 0.0;
  } else if ((uHasCF == 1 || uHasCL == 1) && inBox) {
    // a frame (the scarf, the 3.2 s expressions) has no light shares of its own: the same light on a different surface, so scale the
    // frame 0 shares by how much brighter / darker the frame's surface is (the 呆萌 eye is black: no lantern light on it)
    lit = clamp(C / max(dec(textureLod(uC, uv, lod).rgb), vec3(1e-4)), 0.0, 4.0);
  }
  if (uHasCF == 1) C += uFireK * dec(boxed(uCF, uCFBox, cs, lod).rgb) * lit;
  if (uHasCL == 1) C += uLampK * dec(boxed(uCL, uCLBox, cs, lod).rgb) * lit;
  float m = uGain;
  if (uFlow.x != 0.0) {
    vec3 a = vec3((s.x + uFlow.z * uT) / uFlow.y, (s.y + uFlow.w * uT) / uFlow.y, uT * uFlowTF);
    vec3 b = vec3((s.x + uFlow.z * uTKey) / uFlow.y, (s.y + uFlow.w * uTKey) / uFlow.y, uTKey * uFlowTF);
    m *= max(0.0, 1.0 + uFlow.x * (fbm3(a) - fbm3(b)) * 2.0);
  }
  if (uTwinkle != 0.0) {
    vec2 cell = s / 9.0;
    m *= max(0.0, 1.0 + uTwinkle * 2.0 * (vn3(vec3(cell, uT * 0.9)) - vn3(vec3(cell, uTKey * 0.9))));
  }
  return vec4(max(C, 0.0) * m, uNoAlpha == 1 ? 0.0 : A) * uOpacity;
}
// blur radius at p (frame px): billboards at their depth (the duck's face curving away from the eye), the ground row by row, the sky at infinity
float cocAt(vec2 p) {
  if (uDofAper <= 0.0 || uKind > 2) return 0.0;
  float inv = 0.0;
  if (uKind == 1) {
    float z = uDepth - uCam.z;
    if (z < 0.05) return 0.0;
    if (uCurv > 0.0) { float rm = length(bb(p, uDepth) - uFocusPt) * uDepth / F; z += uCurv * rm * rm; }
    inv = 1.0 / z;
  } else if (uKind == 2) {
    float h = HC + uCam.y, dy = p.y - HOR;
    if (h <= 0.0 || dy <= 0.0) return 0.0;
    inv = dy / (F * h);
  }
  return uDofAper * abs(inv - 1.0 / uFocus);
}
void main() {
  vec2 q = vec2(gl_FragCoord.x, uFrameSize.y - gl_FragCoord.y);
  vec2 p = q * uOut - uPan;
  float rc = cocAt(p);
  if (rc < 0.5) { o = samp(p, 0.0); return; }
  // 16 taps on a golden-angle disc, turned per pixel; the taps read a mip level as coarse as their spacing
  float sp = uKind == 1 ? (uDepth - uCam.z) / uDepth : 1.0;
  float lod = log2(max(1.0, rc * sp * uSrc * 0.5));
  float rot = 6.2831853 * h31(vec3(gl_FragCoord.xy, 3.7));
  vec4 acc = vec4(0.0);
  for (int i = 0; i < 16; i++) {
    float rr = sqrt((float(i) + 0.5) / 16.0) * rc, th = float(i) * 2.3999632 + rot;
    acc += samp(p + rr * vec2(cos(th), sin(th)), lod);
  }
  o = acc / 16.0;
}`;

/** sparks: one instanced quad per streak (7 small blobs along it, as camp24.sparks draws them); the emissive pass gets the round glow */
const SPARK_VS = `#version 300 es
precision highp float;
const float F = ${F.toFixed(1)}, HOR = ${HOR.toFixed(1)}, CX = ${CX.toFixed(1)};
in vec2 aPos;
in vec4 aP;                 // head x, y (keyframe px), angle, length
in vec4 aC;                 // linear r, g, b, amplitude
uniform vec3 uCam;
uniform vec2 uPan;
uniform float uDepth, uOut;
uniform vec2 uFrameSize;
out vec2 vFrame;
flat out vec4 vP;
flat out vec4 vC;
flat out float vK;
void main() {
  float d = uDepth, zr = d - uCam.z, k = d / zr;
  vec2 head = vec2(CX + (aP.x - CX) * k - F * uCam.x / zr, HOR + (aP.y - HOR) * k + F * uCam.y / zr) + uPan;
  float R = (aP.w + 14.0) * k + 3.0;
  vec2 mid = head - vec2(cos(aP.z), sin(aP.z)) * aP.w * k * 0.5;
  vec2 fr = mid + aPos * R;
  vFrame = fr; vP = vec4(head, aP.z, aP.w * k); vC = aC; vK = k;
  gl_Position = vec4(fr.x / uOut / uFrameSize.x * 2.0 - 1.0, 1.0 - fr.y / uOut / uFrameSize.y * 2.0, 0.0, 1.0);
}`;
const SPARK_FS = `#version 300 es
precision highp float;
in vec2 vFrame;
flat in vec4 vP;
flat in vec4 vC;
flat in float vK;
uniform int uEm;
uniform float uOpacity;
out vec4 o;
void main() {
  vec2 dir = vec2(cos(vP.z), sin(vP.z));
  float acc = 0.0;
  if (uEm == 0) {
    float sg = 0.85 * vK;
    for (int i = 0; i < 7; i++) {
      float u = float(i) / 6.0;
      vec2 c = vP.xy - dir * vP.w * u;
      vec2 d = vFrame - c;
      acc += exp(-dot(d, d) / (2.0 * sg * sg)) * (1.0 - 0.8 * u) * 1.4;
    }
  } else {
    float sg = 4.0 * vK;
    vec2 d = vFrame - vP.xy;
    acc = exp(-dot(d, d) / (2.0 * sg * sg)) * 0.22;
  }
  o = vec4(vC.rgb * vC.a * acc * uOpacity, 0.0);
}`;

/** question glyphs (camp27_glyphs.py): a quad per glyph, the sprite scaled / turned about the glyph's centre */
const GLYPH_VS = `#version 300 es
precision highp float;
in vec2 aPos;
uniform vec4 uRect;         // atlas rect (texels)
uniform float uS;           // texels per frame px (2 the masks, 0.5 the emissive mask)
uniform vec2 uAnchor;       // the glyph's centre in sprite-local frame px
uniform vec2 uCen;          // where the centre is on screen (frame px)
uniform float uM, uRot;     // scale; turn (rad, counter-clockwise on screen, like PIL's rotate)
uniform float uOut;
uniform vec2 uFrameSize;
out vec2 vLocal;
void main() {
  vec2 loc = (aPos * 0.5 + 0.5) * uRect.zw / uS;
  vec2 d = (loc - uAnchor) * uM;
  float c = cos(uRot), s = sin(uRot);
  vec2 fr = uCen + vec2(d.x * c + d.y * s, -d.x * s + d.y * c);
  vLocal = loc;
  gl_Position = vec4(fr.x / uOut / uFrameSize.x * 2.0 - 1.0, 1.0 - fr.y / uOut / uFrameSize.y * 2.0, 0.0, 1.0);
}`;
const GLYPH_FS = `#version 300 es
precision highp float;
in vec2 vLocal;
uniform sampler2D uMask;    // decoded: halo g1 (1 - a), inner g2 (1 - a), a, shadow sh (1 - a)  |  emissive: g1
uniform vec4 uRect;
uniform float uS;
uniform vec2 uAtlas;
uniform vec3 uHalo, uInner, uCol;
uniform float uShadow, uOpacity;
uniform int uEm, uSprite;
out vec4 o;
void main() {
  vec4 m = texture(uMask, (uRect.xy + vLocal * uS) / uAtlas);
  if (uSprite == 1) o = m * uOpacity;                      // a premultiplied sprite (the answer's source beads)
  else if (uEm == 0) o = vec4(uHalo * m.r + uInner * m.g + uCol * m.b, m.b + uShadow * m.a) * uOpacity;
  else o = vec4(uHalo * (0.7 * m.r * uOpacity), 0.0);
}`;
/** gaussian dots (camp24.blob): img = summed at the 2x canvas's 4 sample points of each pixel and averaged; em = at the half-res pixel */
const BLOB_VS = `#version 300 es
precision highp float;
in vec2 aPos;
in vec4 aP;                 // x, y (frame px), sigma (px), amplitude
in vec3 aC;                 // linear colour
uniform float uOut;
uniform vec2 uFrameSize;
flat out vec4 vP;
flat out vec3 vC;
void main() {
  float R = aP.z * 4.0 + 2.0 * uOut;
  vec2 fr = aP.xy + aPos * R;
  vP = aP; vC = aC;
  gl_Position = vec4(fr.x / uOut / uFrameSize.x * 2.0 - 1.0, 1.0 - fr.y / uOut / uFrameSize.y * 2.0, 0.0, 1.0);
}`;
const BLOB_FS = `#version 300 es
precision highp float;
flat in vec4 vP;
flat in vec3 vC;
uniform float uOut, uOpacity;
uniform vec2 uFrameSize;
uniform int uEm;
out vec4 o;
void main() {
  vec2 q = vec2(gl_FragCoord.x, uFrameSize.y - gl_FragCoord.y) * uOut;
  float g = 0.0;
  if (uEm == 0) {
    float k = 1.0 / (2.0 * vP.z * vP.z);
    for (int i = 0; i < 4; i++) {
      vec2 d = q + vec2(i == 0 || i == 2 ? -0.25 : 0.25, i < 2 ? -0.25 : 0.25) - vP.xy;
      g += exp(-dot(d, d) * k);
    }
    g *= 0.25;
  } else {
    float sg = max(0.7, vP.z);
    vec2 d = q - vP.xy;
    g = exp(-dot(d, d) / (2.0 * sg * sg));
  }
  o = vec4(vC * (vP.w * g * uOpacity), 0.0);
}`;
/** the duck's 呆萌 right eye (duck_eye_daimeng_1.png): an ellipse, a darker ring under the rim, one round highlight up and left.
 *  The highlight is the lantern's flame (it flickers with the lantern and flares when the duck catches the question: the eye lights up);
 *  the campfire (low right) and the words coming in (a faint arc up right, a glint for each word on its way) show in the dark of the eye */
const EYE_FS = `${COMMON}
uniform vec3 uCam;
uniform vec2 uPan;
uniform vec2 uFrameSize;
uniform float uOut;
uniform float uDepth, uOpacity;
uniform vec2 uC, uR;
uniform vec3 uIn, uRim, uHi;
uniform float uHiGain, uGlint, uFire, uArc;
uniform vec4 uGl[8];
uniform int uNGl, uEm;
out vec4 o;
vec2 arcPt(float v) {
  vec2 a = vec2(0.70, -0.40), b = vec2(0.42, -0.56), c = vec2(0.10, -0.12);
  float w = 1.0 - v;
  return w * w * a + 2.0 * w * v * b + v * v * c;
}
float segD(vec2 p, vec2 a, vec2 b) { vec2 ab = b - a; float h = clamp(dot(p - a, ab) / dot(ab, ab), 0.0, 1.0); return length(p - a - ab * h); }
void main() {
  vec2 q = vec2(gl_FragCoord.x, uFrameSize.y - gl_FragCoord.y) * uOut;
  vec2 p = q - uPan;
  float k = uDepth - uCam.z;
  if (k < 0.01) discard;
  vec2 s = vec2(CX + ((p.x - CX) * k + F * uCam.x) / uDepth, HOR + ((p.y - HOR) * k - F * uCam.y) / uDepth);
  vec2 u = (s - uC) / uR;
  float r = length(u);
  // the glint: a sparkle on the highlight, sized in screen px (a core about the highlight's size + a faint halo; the bloom does the rest)
  float pxu = uR.x * uDepth / k;                        // screen px per eye unit
  vec2 hu = u - vec2(-0.244, -0.482);
  float dpx = length(hu * vec2(uR.x, uR.y) / uR.x) * pxu, rh = 0.1925 * pxu;
  float gc = exp(-dpx * dpx / (2.0 * 0.81 * rh * rh));
  vec3 glint = uGlint * (0.75 * gc + 0.006 * exp(-dpx * dpx / (2.0 * 6.25 * rh * rh))) * vec3(1.0, 0.86, 0.62);
  if (uEm == 1) { o = vec4(uGlint * 0.25 * gc * vec3(1.0, 0.86, 0.62), 0.0); return; }
  float cov = clamp((1.0 - r) / (fwidth(r) * 0.8 + 1e-7) + 0.5, 0.0, 1.0) * uOpacity;
  if (cov <= 0.0 && uGlint <= 0.0) discard;
  vec3 col = mix(uIn, uRim, smoothstep(0.78, 0.87, r));
  float inside = 1.0 - smoothstep(0.74, 0.86, r);
  vec2 f = (u - vec2(0.40, 0.44)) / vec2(0.30, 0.16);
  col += uFire * exp(-dot(f, f)) * vec3(1.0, 0.42, 0.12) * inside;
  float dl = 1e3;
  for (int i = 0; i < 16; i++) dl = min(dl, segD(u, arcPt(float(i) / 16.0), arcPt(float(i + 1) / 16.0)));
  col += uArc * exp(-dl * dl / (2.0 * 0.016 * 0.016)) * vec3(0.85, 0.55, 0.28) * inside;
  for (int i = 0; i < 8; i++) {
    if (i >= uNGl) break;
    vec2 g = u - arcPt(uGl[i].x);
    col += uGl[i].y * exp(-dot(g, g) / (2.0 * 0.02 * 0.02)) * vec3(1.0, 0.8, 0.55) * inside;
  }
  float hr = length(hu / vec2(0.1925, 0.1793));
  float hc = clamp((1.0 - hr) / (fwidth(hr) * 0.8 + 1e-7) + 0.5, 0.0, 1.0);
  col = mix(col, uHi * uHiGain, hc);
  o = vec4(col * cov + glint, cov);
}`;

/** the answer bubble (camp24.draw_bubble) as a signed distance to the capsule: inside, the scene behind it blurred (σ 7 px, linear
 *  light), 30 % darker, a warm wash (lighter at the top), the inner edge light (the mask eroded 3 px, blurred 9 px: for a straight edge
 *  Φ((−3 − d) / 9)), a 2 px outline; outside, the outer glow (the mask blurred 22 px: Φ(−d / 22)); the emissive pass gets its rim */
const BUBBLE_FS = `${COMMON}
uniform sampler2D uScene;
uniform sampler2D uBlur;
uniform vec3 uCam;
uniform vec2 uPan;
uniform vec2 uFrameSize;
uniform float uOut, uDepth, uHW, uHH, uR, uK, uKW, uOpacity;   // uK: screen px per keyframe px on the plane; uKW: the edges' / glow's scale; uR: the corner radius (= uHH: the capsule)
uniform vec2 uBC;
uniform vec3 uTint, uEdgeC, uRingC, uGlowC, uEmC;
uniform float uDim;       // how much the scene behind is darkened (the capsule: 0.30)
uniform vec2 uWash;       // the warm wash: at the top, how much less at the bottom (the capsule: 0.20, 0.08)
uniform int uEm;
out vec4 o;
float erfa(float x) {
  float sg = sign(x); x = abs(x);
  float t = 1.0 / (1.0 + 0.3275911 * x);
  return sg * (1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * exp(-x * x));
}
float Phi(float x) { return 0.5 * (1.0 + erfa(x * 0.70710678)); }
void main() {
  vec2 q = vec2(gl_FragCoord.x, uFrameSize.y - gl_FragCoord.y) * uOut;
  vec2 p = q - uPan;
  float kk = uDepth - uCam.z;
  vec2 s = vec2(CX + ((p.x - CX) * kk + F * uCam.x) / uDepth, HOR + ((p.y - HOR) * kk - F * uCam.y) / uDepth);
  vec2 l = s - uBC;
  vec2 qq = abs(l) - vec2(max(uHW - uR, 0.0), max(uHH - uR, 0.0));
  float d = (length(max(qq, 0.0)) + min(max(qq.x, qq.y), 0.0) - uR) * uK;   // screen px, < 0 inside
  float m = clamp(0.5 - d, 0.0, 1.0);
  float ring = clamp(d / uKW + 2.5, 0.0, 1.0) * m;
  if (uEm == 1) { o = vec4((ring * 0.3 + m * 0.05) * uEmC * uOpacity, 0.0); return; }
  ivec2 ic = ivec2(gl_FragCoord.xy);
  vec4 sc = texelFetch(uScene, ic, 0);
  vec3 col = mix(sc.rgb, texelFetch(uBlur, ic, 0).rgb, m);
  float v = clamp((l.y + uHH) / (2.0 * uHH), 0.0, 1.0);
  col = col * (1.0 - m * uDim) + uTint * (uWash.x - uWash.y * v) * m;
  col += clamp(m - Phi((-d - 3.0 * uKW) / (9.0 * uKW)), 0.0, 1.0) * 0.18 * uEdgeC;
  col += ring * 0.6 * uRingC;
  col += clamp(Phi(-d / (22.0 * uKW)) - m, 0.0, 1.0) * 0.10 * uGlowC;
  o = vec4(mix(sc.rgb, col, uOpacity), sc.a);
}`;

/** the glyph atlases are stored sqrt-encoded (8 bit); decoded once into linear half floats (then mipmapped) */
const DECODE_FS = `#version 300 es
precision highp float;
uniform sampler2D uA;
uniform sampler2D uB;
uniform int uMode;
out vec4 o;
void main() {
  ivec2 i = ivec2(gl_FragCoord.xy);
  vec4 a = texelFetch(uA, i, 0);
  if (uMode == 0) { float s = texelFetch(uB, i, 0).r; o = vec4(a.r * a.r, a.g * a.g, a.b, s * s); }
  else if (uMode == 2) { float al = texelFetch(uB, i, 0).r; o = vec4(a.rgb * a.rgb, al); }   // premultiplied colour (sqrt) + alpha
  else o = vec4(a.r * a.r, 0.0, 0.0, 0.0);
}`;

/** the cliff face below the rim (camp27_wall.py): a vertical wall hanging from the rim line; the ray meets it where its ground track
 *  crosses the rim (bisection), the texel is (X, metres below the rim); two textures, coarse for far and a detailed one near the camp */
const WALL_FS = `${COMMON}
uniform vec3 uCam;
uniform vec2 uPan;
uniform float uOpacity;
uniform float uOut;         // output px -> frame px (1 full res, 2 half res: the emissive pass, where the wall only occludes)
uniform vec2 uFrameSize;
uniform sampler2D uWallC;
uniform sampler2D uWallD;
uniform vec4 uCoarse;       // x0, x1, b0, b1 (m)
uniform vec4 uDetail;
out vec4 o;
void main() {
  vec2 q = vec2(gl_FragCoord.x, uFrameSize.y - gl_FragCoord.y) * uOut;
  vec2 p = q - uPan;
  float rx = (p.x - CX) / F, ry = (p.y - HOR) / F;
  float lo = 0.0, hi = 800.0;
  if (edgeZ(uCam.x) - uCam.z <= 0.0) discard;
  for (int i = 0; i < 34; i++) {
    float mid = 0.5 * (lo + hi);
    if (edgeZ(uCam.x + rx * mid) - (uCam.z + mid) > 0.0) lo = mid; else hi = mid;
  }
  if (hi > 799.0) discard;
  float lam = 0.5 * (lo + hi);
  float X = uCam.x + rx * lam, Y = uCam.y - ry * lam;
  float b = -HC - Y;                          // metres below the rim
  float px = lam / F;                         // metres per pixel here
  float cov = clamp(b / px + 0.5, 0.0, 1.0);
  if (cov <= 0.0) discard;
  vec2 uc = vec2((X - uCoarse.x) / (uCoarse.y - uCoarse.x), (b - uCoarse.z) / (uCoarse.w - uCoarse.z));
  vec3 col = dec(texture(uWallC, uc).rgb);
  vec2 ud = vec2((X - uDetail.x) / (uDetail.y - uDetail.x), (b - uDetail.z) / (uDetail.w - uDetail.z));
  float inD = smoothstep(0.0, 0.05, ud.x) * smoothstep(0.0, 0.05, 1.0 - ud.x) * step(0.0, ud.y) * smoothstep(0.0, 0.08, 1.0 - ud.y);
  if (inD > 0.0) col = mix(col, dec(texture(uWallD, ud).rgb), inD);
  o = vec4(col, 1.0) * cov * uOpacity;
}`;

/** bloom source at half res: em + (box-averaged linear frame - 0.85)+ * 0.5 */
const DOWN_FS = `${COMMON}
uniform sampler2D uLin;
uniform sampler2D uEm;
out vec4 o;
void main() {
  ivec2 i = ivec2(gl_FragCoord.xy);
  vec3 a = texelFetch(uLin, i * 2, 0).rgb + texelFetch(uLin, i * 2 + ivec2(1, 0), 0).rgb + texelFetch(uLin, i * 2 + ivec2(0, 1), 0).rgb + texelFetch(uLin, i * 2 + ivec2(1, 1), 0).rgb;
  o = vec4(texelFetch(uEm, i, 0).rgb + max(a * 0.25 - 0.85, 0.0) * 0.5, 1.0);
}`;

/** separable gaussian, OpenCV's kernel (radius 4 sigma for float images) and border (reflect 101) */
const BLUR_FS = `${COMMON}
uniform sampler2D uSrc;
uniform ivec2 uDir;
uniform int uR;
uniform float uSigma;
out vec4 o;
int refl(int i, int n) { if (i < 0) i = -i; if (i >= n) i = 2 * (n - 1) - i; return i; }
void main() {
  ivec2 sz = textureSize(uSrc, 0);
  ivec2 c = ivec2(gl_FragCoord.xy);
  vec3 acc = vec3(0.0);
  float ws = 0.0;
  for (int k = -400; k <= 400; k++) {
    if (k < -uR) continue;
    if (k > uR) break;
    float w = exp(-float(k * k) / (2.0 * uSigma * uSigma));
    ivec2 j = c + uDir * k;
    j = ivec2(refl(j.x, sz.x), refl(j.y, sz.y));
    acc += texelFetch(uSrc, j, 0).rgb * w;
    ws += w;
  }
  o = vec4(acc / ws, 1.0);
}`;

const FINAL_FS = `${COMMON}
uniform sampler2D uLin;
uniform sampler2D uEm;
uniform sampler2D uB0;
uniform sampler2D uB1;
uniform sampler2D uB2;
uniform sampler2D uB3;
uniform sampler2D uSky1;
uniform sampler2D uLand1;
uniform float uFinish, uGrain, uSeed;
uniform int uCh1;
uniform float uCampSky, uLandOp;
uniform vec3 uLandXf;       // s, tx, ty: land px = (screen - t) / s
uniform float uFade;
uniform vec3 uFadeCol;
out vec4 o;
float hash(vec2 p) { vec3 p3 = fract(vec3(p.xyx) * 0.1031); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.x + p3.y) * p3.z); }
float gauss(vec2 p) {
  float u1 = max(hash(p + uSeed * 1.37), 1e-7), u2 = hash(p * 1.73 + uSeed * 7.11 + 19.19);
  return sqrt(-2.0 * log(u1)) * cos(6.2831853 * u2);
}
void main() {
  vec4 L = texelFetch(uLin, ivec2(gl_FragCoord.xy), 0);
  vec2 uvH = gl_FragCoord.xy / vec2(W, H);
  vec3 bl = 0.45 * texture(uB0, uvH).rgb + 0.30 * texture(uB1, uvH).rgb + 0.20 * texture(uB2, uvH).rgb + 0.12 * texture(uB3, uvH).rgb;
  vec3 em = texture(uEm, uvH).rgb;
  vec3 x = max(L.rgb + bl + em * 0.6, 0.0);
  x = x / (1.0 + 0.2 * x);
  vec3 d = pow(clamp(x, 0.0, 1.0), vec3(1.0 / 2.2));
  float X = gl_FragCoord.x - 0.5, Y = (H - 1.0) - (gl_FragCoord.y - 0.5);
  float rr = pow((X - W * 0.5) / (W * 0.5), 2.0) * 0.55 + pow((Y - H * 0.5) / (H * 0.5), 2.0) * 0.45;
  d *= 1.0 - 0.30 * uFinish * pow(clamp(rr, 0.0, 1.6), 1.4);
  d = clamp(d + gauss(gl_FragCoord.xy) * 0.010 * uGrain * uFinish * (0.5 + 0.5 * d), 0.0, 1.0);
  if (uCh1 == 1) {
    vec2 q = vec2(gl_FragCoord.x, H - gl_FragCoord.y);
    vec3 back = texture(uSky1, q / vec2(W, H)).rgb;
    if (uLandOp > 0.0) {
      vec2 lp = (q - uLandXf.yz) / uLandXf.x;
      if (lp.x >= 0.0 && lp.y >= 0.0 && lp.x <= W && lp.y <= H) {
        vec4 l = texture(uLand1, lp / vec2(W, H));
        back = mix(back, l.rgb, l.a * uLandOp);
      }
    }
    d = mix(back, d, clamp(max(uCampSky, L.a), 0.0, 1.0));
  }
  d = mix(d, uFadeCol, uFade);
  o = vec4(d, 1.0);
}`;

type Tex = {tex: WebGLTexture; w: number; h: number};
type GLFrame = FrameMeta & {tc?: Tex; ta?: Tex};
type GLLayer = Omit<LayerMeta, 'frames'> & {tc?: Tex; ta?: Tex; te?: Tex; tcf?: Tex; tef?: Tex; tcl?: Tex; tel?: Tex; frames?: GLFrame[]};
type Target = {fb: WebGLFramebuffer; tex: WebGLTexture; w: number; h: number};
type Prog = {p: WebGLProgram; u: Record<string, WebGLUniformLocation | null>};

const loadBitmap = async (url: string) => {
  const blob = await (await fetch(url)).blob();
  return createImageBitmap(blob, {colorSpaceConversion: 'none', premultiplyAlpha: 'none'});
};

export class CampGL {
  gl: WebGL2RenderingContext;
  progs: Record<string, Prog> = {};
  layers: GLLayer[] = [];
  man!: Manifest;
  lin!: Target;
  em!: Target;
  bsrc!: Target;
  btmp!: Target;
  bl: Target[] = [];
  sky1: Tex | null = null;
  land1: Tex | null = null;
  black!: Tex;
  wall: WallMeta | null = null;
  wallC: Tex | null = null;
  wallD: Tex | null = null;
  lip: Float32Array = new Float32Array([-60, 2, 60, 2]);
  quad!: WebGLBuffer;
  corner!: WebGLBuffer;
  inst!: WebGLBuffer;
  qmeta: QMeta | null = null;
  qMask: Tex | null = null;
  qEm: Tex | null = null;
  ameta: AMeta | null = null;
  aMask: Tex | null = null;
  aEm: Tex | null = null;
  aBead: Tex | null = null;
  sceneT!: Target;
  blurA!: Target;
  blurB!: Target;

  constructor(canvas: HTMLCanvasElement) {
    const gl = canvas.getContext('webgl2', {alpha: false, antialias: false, premultipliedAlpha: true, preserveDrawingBuffer: true, powerPreference: 'high-performance'});
    if (!gl) throw new Error('Ch2Camp: no WebGL2');
    if (!gl.getExtension('EXT_color_buffer_float')) throw new Error('Ch2Camp: no EXT_color_buffer_float');
    this.gl = gl;
    this.quad = gl.createBuffer()!;
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    this.corner = gl.createBuffer()!;
    gl.bindBuffer(gl.ARRAY_BUFFER, this.corner);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, -1, 1, 1, -1, 1, 1]), gl.STATIC_DRAW);
    this.inst = gl.createBuffer()!;
    for (const [k, fs] of Object.entries({layer: LAYER_FS, wall: WALL_FS, down: DOWN_FS, blur: BLUR_FS, final: FINAL_FS})) this.progs[k] = this.program(VS, fs);
    this.progs.spark = this.program(SPARK_VS, SPARK_FS, ['aPos', 'aP', 'aC']);
    this.progs.glyph = this.program(GLYPH_VS, GLYPH_FS);
    this.progs.blob = this.program(BLOB_VS, BLOB_FS, ['aPos', 'aP', 'aC']);
    this.progs.decode = this.program(VS, DECODE_FS);
    this.progs.eye = this.program(VS, EYE_FS);
    this.progs.bubble = this.program(VS, BUBBLE_FS);
    this.lin = this.target(W, H);
    this.em = this.target(W / 2, H / 2);
    this.bsrc = this.target(W / 2, H / 2);
    this.btmp = this.target(W / 2, H / 2);
    this.bl = [0, 1, 2, 3].map(() => this.target(W / 2, H / 2));
    this.sceneT = this.target(W, H);
    this.blurA = this.target(W, H);
    this.blurB = this.target(W, H);
    this.black = this.texFromData(1, 1, new Uint8Array([0, 0, 0, 255]));
  }

  private program(vs: string, fs: string, attribs: string[] = ['aPos']): Prog {
    const gl = this.gl;
    const mk = (type: number, src: string) => {
      const s = gl.createShader(type)!;
      gl.shaderSource(s, src);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error('Ch2Camp shader: ' + gl.getShaderInfoLog(s));
      return s;
    };
    const p = gl.createProgram()!;
    gl.attachShader(p, mk(gl.VERTEX_SHADER, vs));
    gl.attachShader(p, mk(gl.FRAGMENT_SHADER, fs));
    attribs.forEach((a, i) => gl.bindAttribLocation(p, i, a));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error('Ch2Camp link: ' + gl.getProgramInfoLog(p));
    const u: Record<string, WebGLUniformLocation | null> = {};
    const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS) as number;
    for (let i = 0; i < n; i++) {
      const info = gl.getActiveUniform(p, i)!;
      const name = info.name.replace(/\[0\]$/, '');
      u[name] = gl.getUniformLocation(p, info.name);
    }
    return {p, u};
  }

  private target(w: number, h: number): Target {
    const gl = this.gl;
    const tex = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA16F, w, h);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    const fb = gl.createFramebuffer()!;
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw new Error('Ch2Camp: float framebuffer incomplete');
    return {fb, tex, w, h};
  }

  private texFromData(w: number, h: number, data: Uint8Array): Tex {
    const gl = this.gl;
    const tex = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, data);
    this.texParams();
    return {tex, w, h};
  }

  private texParams() {
    const gl = this.gl;
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  }

  private texFromBitmap(bmp: ImageBitmap, kind: 'rgb' | 'r' | 'rgba'): Tex {
    const gl = this.gl;
    const tex = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    if (kind === 'r') gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, gl.RED, gl.UNSIGNED_BYTE, bmp);
    else if (kind === 'rgb') gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB8, gl.RGB, gl.UNSIGNED_BYTE, bmp);
    else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, bmp);
    this.texParams();
    return {tex, w: bmp.width, h: bmp.height};
  }

  private mipmap(t: Tex) {
    const gl = this.gl;
    gl.bindTexture(gl.TEXTURE_2D, t.tex);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
  }

  async load(dir: string, url: (p: string) => string, ch1?: {sky: string; land: string}, wallDir?: string) {
    this.man = (await (await fetch(url(`${dir}/camp.json`))).json()) as Manifest;
    const jobs: Promise<void>[] = [];
    const tex = (file: string, kind: 'rgb' | 'r' | 'rgba', set: (t: Tex) => void) => jobs.push(loadBitmap(url(`${dir}/${file}`)).then((b) => set(this.texFromBitmap(b, kind))));
    this.layers = this.man.layers.map((L) => ({...L, frames: L.frames?.map((f) => ({...f}))}));
    for (const L of this.layers) {
      if (L.c) tex(L.c, 'rgb', (t) => (L.tc = t));
      if (L.a) tex(L.a, 'r', (t) => (L.ta = t));
      if (L.e) tex(L.e, 'rgb', (t) => (L.te = t));
      if (L.cf) tex(L.cf, 'rgb', (t) => (L.tcf = t));
      if (L.ef) tex(L.ef, 'rgb', (t) => (L.tef = t));
      if (L.cl) tex(L.cl, 'rgb', (t) => (L.tcl = t));
      if (L.el) tex(L.el, 'rgb', (t) => (L.tel = t));
      for (const fr of L.frames ?? []) {
        tex(fr.c, 'rgb', (t) => (fr.tc = t));
        tex(fr.a, 'r', (t) => (fr.ta = t));
      }
    }
    if (ch1) {
      jobs.push(loadBitmap(ch1.sky).then((b) => void (this.sky1 = this.texFromBitmap(b, 'rgba'))));
      jobs.push(loadBitmap(ch1.land).then((b) => void (this.land1 = this.texFromBitmap(b, 'rgba'))));
    }
    if (wallDir) {
      const wm = (await (await fetch(url(`${wallDir}/wall.json`))).json()) as WallMeta;
      this.wall = wm;
      this.lip = new Float32Array(wm.lip_xz.flat());
      jobs.push(loadBitmap(url(`${wallDir}/${wm.coarse.file}`)).then((b) => void (this.wallC = this.texFromBitmap(b, 'rgb'))));
      jobs.push(loadBitmap(url(`${wallDir}/${wm.detail.file}`)).then((b) => void (this.wallD = this.texFromBitmap(b, 'rgb'))));
    }
    await Promise.all(jobs);
    // the layer textures get mipmaps for the depth-of-field taps (the normal path still reads level 0, as before)
    for (const L of this.layers) {
      for (const t of [L.tc, L.ta, L.te, L.tcf, L.tef, L.tcl, L.tel]) if (t) this.mipmap(t);
      for (const fr of L.frames ?? []) for (const t of [fr.tc, fr.ta]) if (t) this.mipmap(t);
    }
    if (this.wallC) this.mipmap(this.wallC);
    if (this.wallD) this.mipmap(this.wallD);
  }

  /** the question's glyph atlases (camp27_glyphs.py): sqrt-encoded 8 bit -> linear RGBA16F with 3 mip levels */
  async loadQuestion(dir: string, url: (p: string) => string) {
    const meta = (await (await fetch(url(`${dir}/question.json`))).json()) as QMeta;
    const [m, sh, e] = await Promise.all(['glyphs_m.png', 'glyphs_s.png', 'glyphs_e.png'].map((f) => loadBitmap(url(`${dir}/${f}`))));
    const tm = this.texFromBitmap(m, 'rgb'), ts = this.texFromBitmap(sh, 'r'), te = this.texFromBitmap(e, 'r');
    this.qMask = this.decode(tm, ts, 0);
    this.qEm = this.decode(te, null, 1);
    for (const t of [tm, ts, te]) this.gl.deleteTexture(t.tex);
    this.qmeta = meta;
    return meta;
  }

  /** the answer's atlases (camp27_answer.py): glyph masks like the question's, the beads as premultiplied colour + alpha */
  async loadAnswer(dir: string, url: (p: string) => string) {
    const meta = (await (await fetch(url(`${dir}/answer.json`))).json()) as AMeta;
    const [m, sh, e, bc, ba] = await Promise.all(['glyphs_m.png', 'glyphs_s.png', 'glyphs_e.png', 'beads_c.png', 'beads_a.png'].map((f) => loadBitmap(url(`${dir}/${f}`))));
    const tm = this.texFromBitmap(m, 'rgb'), ts = this.texFromBitmap(sh, 'r'), te = this.texFromBitmap(e, 'r');
    const tbc = this.texFromBitmap(bc, 'rgb'), tba = this.texFromBitmap(ba, 'r');
    this.aMask = this.decode(tm, ts, 0);
    this.aEm = this.decode(te, null, 1);
    this.aBead = this.decode(tbc, tba, 2);
    for (const t of [tm, ts, te, tbc, tba]) this.gl.deleteTexture(t.tex);
    this.ameta = meta;
    return meta;
  }

  private decode(a: Tex, b: Tex | null, mode: number): Tex {
    const gl = this.gl;
    const tex = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texStorage2D(gl.TEXTURE_2D, 3, gl.RGBA16F, a.w, a.h);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAX_LEVEL, 2);
    const fb = gl.createFramebuffer()!;
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    gl.viewport(0, 0, a.w, a.h);
    gl.disable(gl.BLEND);
    const pr = this.progs.decode;
    gl.useProgram(pr.p);
    this.bindTex(0, a.tex, 'uA', pr);
    this.bindTex(1, (b ?? this.black).tex, 'uB', pr);
    gl.uniform1i(pr.u.uMode, mode);
    this.draw();
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.deleteFramebuffer(fb);
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.generateMipmap(gl.TEXTURE_2D);
    return {tex, w: a.w, h: a.h};
  }

  private setLip(prog: Prog) {
    this.gl.uniform2fv(prog.u.uLip, this.lip);
    this.gl.uniform1i(prog.u.uNLip, this.lip.length / 2);
  }

  private bindTex(unit: number, t: WebGLTexture | null, name: string, prog: Prog) {
    const gl = this.gl;
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.uniform1i(prog.u[name], unit);
  }

  private draw() {
    const gl = this.gl;
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.vertexAttribDivisor(0, 0);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  private drawLayer(L: GLLayer, d: LayerDraw, P: FrameParams, tgt: Target, emissive: boolean) {
    const gl = this.gl;
    const pr = this.progs.layer;
    const pad = this.man.pad;
    const tc = emissive ? L.te : L.tc;
    const box = emissive ? L.ebox : L.box;
    if (!tc || !box) return;
    const fr = !emissive && d.frame && L.frames ? L.frames[d.frame - 1] : undefined;
    this.bindTex(0, tc.tex, 'uC', pr);
    this.bindTex(1, !emissive && L.ta ? L.ta.tex : this.black.tex, 'uA', pr);
    gl.uniform1i(pr.u.uHasA, !emissive && L.ta ? 1 : 0);
    const cf = emissive ? L.tef : L.tcf, cfb = emissive ? L.efbox : L.cfbox;
    const cl = emissive ? L.tel : L.tcl, clb = emissive ? L.elbox : L.clbox;
    const useCF = !!(cf && cfb && d.fireK), useCL = !!(cl && clb && d.lampK);
    this.bindTex(2, useCF ? cf!.tex : this.black.tex, 'uCF', pr);
    this.bindTex(3, useCL ? cl!.tex : this.black.tex, 'uCL', pr);
    gl.uniform1i(pr.u.uHasCF, useCF ? 1 : 0);
    gl.uniform1i(pr.u.uHasCL, useCL ? 1 : 0);
    if (useCF) gl.uniform4f(pr.u.uCFBox, cfb![0], cfb![1], cfb![2], cfb![3]);
    if (useCL) gl.uniform4f(pr.u.uCLBox, clb![0], clb![1], clb![2], clb![3]);
    gl.uniform1f(pr.u.uFireK, d.fireK ?? 0);
    gl.uniform1f(pr.u.uLampK, d.lampK ?? 0);
    const useFr = !!(fr && fr.tc && fr.ta);
    this.bindTex(4, useFr ? fr!.tc!.tex : this.black.tex, 'uFr', pr);
    this.bindTex(5, useFr ? fr!.ta!.tex : this.black.tex, 'uFrA', pr);
    gl.uniform1i(pr.u.uHasFr, useFr ? 1 : 0);
    if (useFr) gl.uniform4f(pr.u.uFrBox, fr!.box[0], fr!.box[1], fr!.box[2], fr!.box[3]);
    const kind = d.kind === 'lipwall' ? 4 : L.kind === 'billboard' ? 1 : L.kind === 'ground' ? 2 : L.kind === 'tilt' ? 3 : 0;
    gl.uniform1i(pr.u.uKind, kind);
    gl.uniform1i(pr.u.uEdge, d.edge ? 1 : 0);
    gl.uniform1i(pr.u.uLipCut, d.lip ? 1 : 0);
    gl.uniform1i(pr.u.uNoAlpha, d.noAlpha ? 1 : 0);
    gl.uniform4f(pr.u.uBox, box[0], box[1], box[2], box[3]);
    gl.uniform2f(pr.u.uOrigin, pad[0], pad[1]);
    gl.uniform2f(pr.u.uCanvas, this.man.W + pad[0] + pad[2], this.man.H + pad[1] + pad[3]);
    gl.uniform1f(pr.u.uOut, emissive ? 2 : 1);
    gl.uniform1f(pr.u.uSrc, emissive ? 0.5 : 1);
    gl.uniform2f(pr.u.uFrameSize, tgt.w, tgt.h);
    gl.uniform1f(pr.u.uDepth, typeof L.depth_m === 'number' ? L.depth_m : 1);
    const tl = Array.isArray(L.depth_m) ? L.depth_m : [0, 1, 1, 1];
    gl.uniform4f(pr.u.uTilt, tl[0], tl[1], tl[2], tl[3]);
    gl.uniform3f(pr.u.uCam, P.cam.x, P.cam.y, P.cam.z);
    gl.uniform2f(pr.u.uPan, P.pan[0], P.pan[1]);
    gl.uniform1f(pr.u.uOpacity, d.opacity);
    gl.uniform1f(pr.u.uGain, (d.gain ?? 1) * (emissive ? d.egain ?? 1 : 1));
    gl.uniform1f(pr.u.uShiftX, d.shiftX ?? 0);
    gl.uniform1f(pr.u.uShiftY, d.shiftY ?? 0);
    gl.uniform1f(pr.u.uT, P.t);
    gl.uniform1f(pr.u.uTKey, P.tKey);
    const f = d.flow;
    gl.uniform4f(pr.u.uFlow, f ? f.amp : 0, f ? f.scale : 1, f ? f.vx : 0, f ? f.vy : 0);
    gl.uniform1f(pr.u.uFlowTF, f ? f.tf : 0);
    gl.uniform1f(pr.u.uTwinkle, d.twinkle ?? 0);
    const sw = d.sway;
    gl.uniform4f(pr.u.uSway, sw ? sw.amp : 0, sw ? sw.y0 : 0, sw ? sw.y1 : 1, sw ? sw.k : 0);
    gl.uniform1f(pr.u.uSwayW, sw ? sw.w : 0);
    const df = P.dof;
    gl.uniform1f(pr.u.uDofAper, df && !d.noDof ? df.aper : 0);
    gl.uniform1f(pr.u.uFocus, df ? Math.max(0.01, df.focus) : 1);
    gl.uniform1f(pr.u.uCurv, df && L.name === 'duck' ? df.curv : 0);
    gl.uniform2f(pr.u.uFocusPt, df ? df.focusPt[0] : 0, df ? df.focusPt[1] : 0);
    this.draw();
  }

  private drawSparks(P: FrameParams, tgt: Target, emissive: boolean) {
    const gl = this.gl;
    const sp = P.sparks;
    if (!sp || !sp.length) return;
    const ps = this.progs.spark;
    gl.useProgram(ps.p);
    const data = new Float32Array(sp.length * 8);
    sp.forEach((s, i) => data.set([s.x, s.y, s.ang, s.ln, s.r, s.g, s.b, s.amp], i * 8));
    gl.bindBuffer(gl.ARRAY_BUFFER, this.corner);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.vertexAttribDivisor(0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.inst);
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.DYNAMIC_DRAW);
    gl.enableVertexAttribArray(1);
    gl.vertexAttribPointer(1, 4, gl.FLOAT, false, 32, 0);
    gl.vertexAttribDivisor(1, 1);
    gl.enableVertexAttribArray(2);
    gl.vertexAttribPointer(2, 4, gl.FLOAT, false, 32, 16);
    gl.vertexAttribDivisor(2, 1);
    gl.uniform3f(ps.u.uCam, P.cam.x, P.cam.y, P.cam.z);
    gl.uniform2f(ps.u.uPan, P.pan[0], P.pan[1]);
    gl.uniform1f(ps.u.uDepth, P.sparkDepth ?? 4.216);
    gl.uniform1f(ps.u.uOut, emissive ? 2 : 1);
    gl.uniform2f(ps.u.uFrameSize, tgt.w, tgt.h);
    gl.uniform1i(ps.u.uEm, emissive ? 1 : 0);
    gl.uniform1f(ps.u.uOpacity, P.layers.sparks?.opacity ?? 1);
    gl.blendFunc(gl.ONE, gl.ONE);
    gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, sp.length);
    gl.vertexAttribDivisor(1, 0);
    gl.vertexAttribDivisor(2, 0);
    gl.disableVertexAttribArray(1);
    gl.disableVertexAttribArray(2);
    if (!emissive) gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.useProgram(this.progs.layer.p);
  }

  private drawGlyph(g: GlyphDraw, tgt: Target, emissive: boolean, op: number, answer = false) {
    const gl = this.gl;
    const meta = answer ? this.ameta! : this.qmeta!;
    const pg = this.progs.glyph;
    gl.useProgram(pg.p);
    const rect = emissive ? g.erect : g.rect;
    const atlas = emissive ? meta.eatlas : meta.atlas;
    this.bindTex(0, (emissive ? (answer ? this.aEm! : this.qEm!) : answer ? this.aMask! : this.qMask!).tex, 'uMask', pg);
    gl.uniform1i(pg.u.uSprite, 0);
    gl.uniform4f(pg.u.uRect, rect[0], rect[1], rect[2], rect[3]);
    gl.uniform1f(pg.u.uS, emissive ? 0.5 : meta.S);
    const an = emissive ? g.eanchor : g.anchor;
    gl.uniform2f(pg.u.uAnchor, an[0], an[1]);
    gl.uniform2f(pg.u.uCen, g.cx, g.cy);
    gl.uniform1f(pg.u.uM, g.m);
    gl.uniform1f(pg.u.uRot, g.rot);
    gl.uniform1f(pg.u.uOut, emissive ? 2 : 1);
    gl.uniform2f(pg.u.uFrameSize, tgt.w, tgt.h);
    gl.uniform2f(pg.u.uAtlas, atlas[0], atlas[1]);
    gl.uniform3f(pg.u.uHalo, g.halo[0], g.halo[1], g.halo[2]);
    gl.uniform3f(pg.u.uInner, g.inner[0], g.inner[1], g.inner[2]);
    gl.uniform3f(pg.u.uCol, g.col[0], g.col[1], g.col[2]);
    gl.uniform1f(pg.u.uShadow, meta.shadow);
    gl.uniform1f(pg.u.uOpacity, g.opacity * op);
    gl.uniform1i(pg.u.uEm, emissive ? 1 : 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.corner);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.vertexAttribDivisor(0, 0);
    gl.drawArrays(gl.TRIANGLES, 0, 6);
  }

  private drawBlobs(bs: BlobDraw[], tgt: Target, emissive: boolean, op: number) {
    if (!bs.length) return;
    const gl = this.gl;
    const pb = this.progs.blob;
    gl.useProgram(pb.p);
    const data = new Float32Array(bs.length * 7);
    bs.forEach((b, i) => data.set([b.x, b.y, b.sg, b.amp, b.r, b.g, b.b], i * 7));
    gl.bindBuffer(gl.ARRAY_BUFFER, this.corner);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.vertexAttribDivisor(0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.inst);
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.DYNAMIC_DRAW);
    gl.enableVertexAttribArray(1);
    gl.vertexAttribPointer(1, 4, gl.FLOAT, false, 28, 0);
    gl.vertexAttribDivisor(1, 1);
    gl.enableVertexAttribArray(2);
    gl.vertexAttribPointer(2, 3, gl.FLOAT, false, 28, 16);
    gl.vertexAttribDivisor(2, 1);
    gl.uniform1f(pb.u.uOut, emissive ? 2 : 1);
    gl.uniform2f(pb.u.uFrameSize, tgt.w, tgt.h);
    gl.uniform1i(pb.u.uEm, emissive ? 1 : 0);
    gl.uniform1f(pb.u.uOpacity, op);
    gl.blendFunc(gl.ONE, gl.ONE);
    gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, bs.length);
    gl.vertexAttribDivisor(1, 0);
    gl.vertexAttribDivisor(2, 0);
    gl.disableVertexAttribArray(1);
    gl.disableVertexAttribArray(2);
    if (!emissive) gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  }

  private drawEye(P: FrameParams, tgt: Target, emissive: boolean) {
    const e = P.eye;
    if (!e || (e.opacity <= 0.001 && e.glint <= 0.001) || (emissive && e.glint <= 0.001)) return;
    const gl = this.gl;
    const pe = this.progs.eye;
    gl.useProgram(pe.p);
    gl.uniform3f(pe.u.uCam, P.cam.x, P.cam.y, P.cam.z);
    gl.uniform2f(pe.u.uPan, P.pan[0], P.pan[1]);
    gl.uniform2f(pe.u.uFrameSize, tgt.w, tgt.h);
    gl.uniform1f(pe.u.uOut, emissive ? 2 : 1);
    gl.uniform1i(pe.u.uEm, emissive ? 1 : 0);
    gl.uniform1f(pe.u.uDepth, e.depth);
    gl.uniform1f(pe.u.uOpacity, e.opacity);
    gl.uniform2f(pe.u.uC, e.c[0], e.c[1]);
    gl.uniform2f(pe.u.uR, e.r[0], e.r[1]);
    gl.uniform3f(pe.u.uIn, e.inner[0], e.inner[1], e.inner[2]);
    gl.uniform3f(pe.u.uRim, e.rim[0], e.rim[1], e.rim[2]);
    gl.uniform3f(pe.u.uHi, e.hi[0], e.hi[1], e.hi[2]);
    gl.uniform1f(pe.u.uHiGain, e.hiGain);
    gl.uniform1f(pe.u.uGlint, e.glint);
    gl.uniform1f(pe.u.uFire, e.fire);
    gl.uniform1f(pe.u.uArc, e.arc);
    const g = new Float32Array(32);
    e.glints.slice(0, 8).forEach(([v, b], i) => g.set([v, b, 0, 0], i * 4));
    gl.uniform4fv(pe.u.uGl, g);
    gl.uniform1i(pe.u.uNGl, Math.min(8, e.glints.length));
    this.draw();
    gl.useProgram(this.progs.layer.p);
  }

  private drawSprite(sp: SpriteDraw, tgt: Target, op: number) {
    const gl = this.gl;
    const meta = this.ameta!;
    const pg = this.progs.glyph;
    gl.useProgram(pg.p);
    this.bindTex(0, this.aBead!.tex, 'uMask', pg);
    gl.uniform1i(pg.u.uSprite, 1);
    gl.uniform1i(pg.u.uEm, 0);
    gl.uniform4f(pg.u.uRect, sp.rect[0], sp.rect[1], sp.rect[2], sp.rect[3]);
    gl.uniform1f(pg.u.uS, meta.S);
    gl.uniform2f(pg.u.uAnchor, sp.anchor[0], sp.anchor[1]);
    gl.uniform2f(pg.u.uCen, sp.cx, sp.cy);
    gl.uniform1f(pg.u.uM, sp.m);
    gl.uniform1f(pg.u.uRot, 0);
    gl.uniform1f(pg.u.uOut, 1);
    gl.uniform2f(pg.u.uFrameSize, tgt.w, tgt.h);
    gl.uniform2f(pg.u.uAtlas, meta.batlas[0], meta.batlas[1]);
    gl.uniform1f(pg.u.uOpacity, sp.opacity * op);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.corner);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.vertexAttribDivisor(0, 0);
    gl.drawArrays(gl.TRIANGLES, 0, 6);
  }

  /** the bubble: the scene so far is copied and blurred (σ 7 px on screen) around it, then the capsule is drawn over it */
  private drawBubble(A: AnswerDraw, P: FrameParams, tgt: Target, emissive: boolean, op: number) {
    const b = A.bubble;
    if (!b) return;
    const gl = this.gl;
    const zr = Math.max(0.02, b.depth - P.cam.z), k = b.depth / zr;
    // the capsule's screen box (+ the outer glow / blur reach)
    const cx = CX + (b.c[0] - CX) * k - (F * P.cam.x) / zr + P.pan[0], cy = HOR + (b.c[1] - HOR) * k + (F * P.cam.y) / zr + P.pan[1];
    const kw = k * b.scale;
    const sg = Math.max(0.3, 7 * kw), reach = 80 * kw + 4 * sg;
    const x0 = Math.max(0, Math.floor((cx - b.hw * k - reach) / (emissive ? 2 : 1))), x1 = Math.min(tgt.w, Math.ceil((cx + b.hw * k + reach) / (emissive ? 2 : 1)));
    const yT0 = Math.max(0, Math.floor((cy - b.hh * k - reach) / (emissive ? 2 : 1))), yT1 = Math.min(tgt.h, Math.ceil((cy + b.hh * k + reach) / (emissive ? 2 : 1)));
    if (x1 <= x0 || yT1 <= yT0) return;
    const Lc = (r: number, g: number, bb: number) => [Math.pow(r / 255, 2.2), Math.pow(g / 255, 2.2), Math.pow(bb / 255, 2.2)];
    const pb = this.progs.bubble;
    const set = () => {
      gl.useProgram(pb.p);
      gl.uniform3f(pb.u.uCam, P.cam.x, P.cam.y, P.cam.z);
      gl.uniform2f(pb.u.uPan, P.pan[0], P.pan[1]);
      gl.uniform2f(pb.u.uFrameSize, tgt.w, tgt.h);
      gl.uniform1f(pb.u.uOut, emissive ? 2 : 1);
      gl.uniform1f(pb.u.uDepth, b.depth);
      gl.uniform2f(pb.u.uBC, b.c[0], b.c[1]);
      gl.uniform1f(pb.u.uHW, b.hw);
      gl.uniform1f(pb.u.uHH, b.hh);
      gl.uniform1f(pb.u.uR, b.r ?? b.hh);       // r32: the answer board has its own corner radius; the capsule's is its half height
      gl.uniform1f(pb.u.uDim, b.dim ?? 0.3);
      gl.uniform2f(pb.u.uWash, b.wash ? b.wash[0] : 0.2, b.wash ? b.wash[1] : 0.08);
      gl.uniform1f(pb.u.uK, k);
      gl.uniform1f(pb.u.uKW, kw);
      gl.uniform1f(pb.u.uOpacity, b.opacity * op);
      gl.uniform3fv(pb.u.uTint, Lc(255, 176, 96));
      gl.uniform3fv(pb.u.uEdgeC, Lc(255, 200, 130));
      gl.uniform3fv(pb.u.uRingC, Lc(255, 222, 168));
      gl.uniform3fv(pb.u.uGlowC, Lc(255, 170, 90));
      gl.uniform3fv(pb.u.uEmC, Lc(255, 180, 100));
      gl.uniform1i(pb.u.uEm, emissive ? 1 : 0);
    };
    gl.enable(gl.SCISSOR_TEST);
    gl.scissor(x0, tgt.h - yT1, x1 - x0, yT1 - yT0);
    if (emissive) {
      set();
      this.draw();
    } else {
      // copy the scene, blur it in two passes (OpenCV's kernel, as camp24 did on the layers behind the bubble)
      gl.disable(gl.BLEND);
      gl.bindFramebuffer(gl.READ_FRAMEBUFFER, tgt.fb);
      gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, this.sceneT.fb);
      gl.blitFramebuffer(x0, tgt.h - yT1, x1, tgt.h - yT0, x0, tgt.h - yT1, x1, tgt.h - yT0, gl.COLOR_BUFFER_BIT, gl.NEAREST);
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.blurA.fb);
      const pbl = this.progs.blur;
      gl.useProgram(pbl.p);
      gl.uniform1i(pbl.u.uR, Math.round(sg * 4));
      gl.uniform1f(pbl.u.uSigma, sg);
      this.bindTex(0, this.sceneT.tex, 'uSrc', pbl);
      gl.uniform2i(pbl.u.uDir, 1, 0);
      this.draw();
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.blurB.fb);
      this.bindTex(0, this.blurA.tex, 'uSrc', pbl);
      gl.uniform2i(pbl.u.uDir, 0, 1);
      this.draw();
      gl.bindFramebuffer(gl.FRAMEBUFFER, tgt.fb);
      set();
      this.bindTex(0, this.sceneT.tex, 'uScene', pb);
      this.bindTex(1, this.blurB.tex, 'uBlur', pb);
      this.draw();
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    }
    gl.disable(gl.SCISSOR_TEST);
  }

  /** the answer, in the text layer's place: camp24.draw_bubble's order (bubble -> glyphs, cursor -> the source beads) */
  private drawAnswer(A: AnswerDraw, P: FrameParams, tgt: Target, emissive: boolean, op: number) {
    if (!this.ameta || !this.aMask || !this.aEm || !this.aBead) return;
    this.drawBubble(A, P, tgt, emissive, op);
    if (!emissive) {
      for (const g of A.glyphs) this.drawGlyph(g, tgt, false, op, true);
      this.drawBlobs(A.img, tgt, false, op);
      for (const sp of A.beads) this.drawSprite(sp, tgt, op);
    } else {
      for (const g of A.glyphs) this.drawGlyph(g, tgt, true, op, true);
      this.drawBlobs(A.em, tgt, true, op);
    }
    this.gl.useProgram(this.progs.layer.p);
  }

  /** the question, in the text layer's place: camp24.draw_question's order (dust -> each glyph and its trail -> thread -> cursor) */
  private drawQuestion(Q: QuestionDraw, tgt: Target, emissive: boolean, op: number) {
    if (!this.qmeta || !this.qMask || !this.qEm) return;
    if (!emissive) {
      this.drawBlobs(Q.dust, tgt, false, op);
      for (const {g, trail} of Q.glyphs) {
        this.drawGlyph(g, tgt, false, op);
        this.drawBlobs(trail, tgt, false, op);
      }
      this.drawBlobs(Q.thread, tgt, false, op);
      this.drawBlobs(Q.cursor, tgt, false, op);
    } else {
      for (const {g} of Q.glyphs) this.drawGlyph(g, tgt, true, op);
      this.drawBlobs(Q.threadEm, tgt, true, op);
      this.drawBlobs(Q.cursorEm, tgt, true, op);
    }
    this.gl.useProgram(this.progs.layer.p);
  }

  render(P: FrameParams) {
    const gl = this.gl;
    // ---- 1. layers -> linear frame (premultiplied over) + emissive (additive, half res)
    for (const [tgt, emissive] of [[this.lin, false], [this.em, true]] as [Target, boolean][]) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, tgt.fb);
      gl.viewport(0, 0, tgt.w, tgt.h);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.enable(gl.BLEND);
      if (emissive) gl.blendFunc(gl.ONE, gl.ONE);
      else gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      const pr = this.progs.layer;
      gl.useProgram(pr.p);
      this.setLip(pr);
      for (const L of this.layers) {
        const d = P.layers[L.name];
        if (L.name === 'sparks' && P.sparks) {
          if (d && d.opacity > 0.001) this.drawSparks(P, tgt, emissive);
          continue;
        }
        if (L.name === 'text' && P.question) {
          if (d && d.opacity > 0.001) this.drawQuestion(P.question, tgt, emissive, d.opacity);
          continue;
        }
        if (L.name === 'text' && P.answer) {
          if (d && d.opacity > 0.001) this.drawAnswer(P.answer, P, tgt, emissive, d.opacity);
          continue;
        }
        if (!d || d.opacity <= 0.001) continue;
        this.drawLayer(L, d, P, tgt, emissive);
        if (L.name === 'duck') this.drawEye(P, tgt, emissive);
      }
      if (P.wall > 0.001 && this.wall && this.wallC && this.wallD) {
        // the wall is in front of every camp layer: in the emissive pass it only takes away (dst *= 1 - coverage)
        if (emissive) gl.blendFunc(gl.ZERO, gl.ONE_MINUS_SRC_ALPHA);
        const pw = this.progs.wall;
        gl.useProgram(pw.p);
        this.setLip(pw);
        gl.uniform1f(pw.u.uOut, emissive ? 2 : 1);
        gl.uniform2f(pw.u.uFrameSize, tgt.w, tgt.h);
        gl.uniform3f(pw.u.uCam, P.cam.x, P.cam.y, P.cam.z);
        gl.uniform2f(pw.u.uPan, P.pan[0], P.pan[1]);
        gl.uniform1f(pw.u.uOpacity, P.wall);
        this.bindTex(0, this.wallC.tex, 'uWallC', pw);
        this.bindTex(1, this.wallD.tex, 'uWallD', pw);
        const c = this.wall.coarse, dd = this.wall.detail;
        gl.uniform4f(pw.u.uCoarse, c.x0, c.x1, c.b0, c.b1);
        gl.uniform4f(pw.u.uDetail, dd.x0, dd.x1, dd.b0, dd.b1);
        this.draw();
      }
    }
    gl.disable(gl.BLEND);
    // ---- 2. bloom: source at half res, four gaussians
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.bsrc.fb);
    gl.viewport(0, 0, this.bsrc.w, this.bsrc.h);
    const pd = this.progs.down;
    gl.useProgram(pd.p);
    this.bindTex(0, this.lin.tex, 'uLin', pd);
    this.bindTex(1, this.em.tex, 'uEm', pd);
    this.draw();
    const pb = this.progs.blur;
    gl.useProgram(pb.p);
    [2.0, 6.0, 18.0, 50.0].forEach((sg, k) => {
      const r = Math.round(sg * 4);
      gl.uniform1i(pb.u.uR, r);
      gl.uniform1f(pb.u.uSigma, sg);
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.btmp.fb);
      this.bindTex(0, this.bsrc.tex, 'uSrc', pb);
      gl.uniform2i(pb.u.uDir, 1, 0);
      this.draw();
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.bl[k].fb);
      this.bindTex(0, this.btmp.tex, 'uSrc', pb);
      gl.uniform2i(pb.u.uDir, 0, 1);
      this.draw();
    });
    // ---- 3. tone, vignette, grain (+ chapter 1's sky and land under the camp during the rise)
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, W, H);
    const pf = this.progs.final;
    gl.useProgram(pf.p);
    this.bindTex(0, this.lin.tex, 'uLin', pf);
    this.bindTex(1, this.em.tex, 'uEm', pf);
    this.bl.forEach((b, k) => this.bindTex(2 + k, b.tex, `uB${k}`, pf));
    this.bindTex(6, this.sky1?.tex ?? this.black.tex, 'uSky1', pf);
    this.bindTex(7, this.land1?.tex ?? this.black.tex, 'uLand1', pf);
    gl.uniform1f(pf.u.uFinish, P.finish);
    gl.uniform1f(pf.u.uGrain, P.grain);
    gl.uniform1f(pf.u.uSeed, P.seed);
    const c1 = P.ch1;
    gl.uniform1i(pf.u.uCh1, c1 && this.sky1 ? 1 : 0);
    gl.uniform1f(pf.u.uCampSky, c1 ? c1.campSky : 1);
    gl.uniform1f(pf.u.uLandOp, c1 && c1.landXf ? c1.land : 0);
    const lx = c1?.landXf ?? {s: 1, tx: 0, ty: 0};
    gl.uniform3f(pf.u.uLandXf, lx.s, lx.tx, lx.ty);
    const fd = P.fade ?? {amount: 0, col: [0, 0, 0]};
    gl.uniform1f(pf.u.uFade, fd.amount);
    gl.uniform3f(pf.u.uFadeCol, fd.col[0], fd.col[1], fd.col[2]);
    this.draw();
    gl.finish();
  }
}
