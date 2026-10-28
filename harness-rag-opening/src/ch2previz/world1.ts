/**
 * Ch2 previz v8 · 6–26 s（星云段）：侧看——「？」的点胀成小行星、镜头推近并肩、问题绕成环 → 甩开、绕到身后抬高，星系从左下推进来、
 * 蚀、亮核从右上露出（F1）→ 一整个俯冲：飞过 1 号臂、掠过支臂、在 0 号臂里到底（F2）
 * → 空地里刹车（F3）→ 擦过 #07、撞上 #02、开花（F4）→ 停 → 变重坠落，星河在上、月下云海在下（F5）→ 26.0 s 白闪入云.
 * Galaxy units gu (core.py's frame).  Data: ch2_concept/previz_export.py sky (m15.py) -> public/ch2previz/sky.json + galaxy.bin
 * + cloud_h.bin.  Its own scene and camera; World (world.ts) hands t < 26 s over to it and draws 26–58 s exactly as before.
 * The chunk card, the re-formed question and the match lines are HTML on top (Ch2Previz.tsx), placed from SkyInfo.
 */
import * as THREE from 'three';
import type {FrameInfo} from './world';

export interface SkyData {
  units: string; t0: number; t1: number; fps_samples: number;
  keys: Record<string, number>;
  R: number; ring: number[]; T: number[]; core: number[]; p02: number[]; p07: number[]; g07: number[]; hit: number[]; p0: number[];
  moon: number[]; moon_d: number; cloud: {N: number; size: number; x0: number; z0: number; y0: number; scale: number}; y_cloud: number;
  cam: number[][]; planet: number[][]; m02y: number[]; tau: number[];
  model: {t: number[]; cam_dT: number[]; cam_v: number[]; pitch: number[]; planet_d: number[]; share: number[]};
  fly: number[][]; dust: number[][];
  question: string; ring_text: string;
  chunk: {id: string; body: string; src: string; sim: string; pairs: number[][]};
  p07_label: string;
}
export interface SkyInfo {
  /** screen positions in composition pixels (1920 x 1080), null when behind the camera */
  p02: [number, number] | null;
  p07: [number, number] | null;
  planet: [number, number] | null;
  camDT: number; camV: number; planetD: number | null; share: number | null; meteorD: number | null;
  moonIn: boolean;
}

const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const sstep = (a: number, b: number, x: number) => {
  const t = clamp((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};
const lin = (hex: string) => new THREE.Color(hex);
const v3 = (a: number[], o = 0) => new THREE.Vector3(a[o], a[o + 1], a[o + 2]);
const rnd = (k: number, s: number) => {
  const x = Math.sin(k * 127.1 + s * 311.7) * 43758.5453;
  return x - Math.floor(x);
};
/** piecewise-linear in log space (exposures) */
function logInterp(keys: [number, number][], t: number) {
  if (t <= keys[0][0]) return keys[0][1];
  for (let i = 1; i < keys.length; i++)
    if (t <= keys[i][0]) {
      const u = sstep(keys[i - 1][0], keys[i][0], t);
      return Math.exp(Math.log(keys[i - 1][1]) * (1 - u) + Math.log(keys[i][1]) * u);
    }
  return keys[keys.length - 1][1];
}
const SERIF = '"Noto Serif CJK SC", "Noto Serif SC", "Songti SC", serif';
const SANS = '"Noto Sans SC", "Noto Sans CJK SC", sans-serif';

function radialTex(size: number, stops: [number, string][]) {
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const g = c.getContext('2d')!;
  const gr = g.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  for (const [o, col] of stops) gr.addColorStop(o, col);
  g.fillStyle = gr;
  g.fillRect(0, 0, size, size);
  return new THREE.CanvasTexture(c);
}
/** a star with four soft spikes (the concept frames' add_star_sprite) */
function starTex(size = 256, spikes = 0.5) {
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const g = c.getContext('2d')!;
  const h = size / 2;
  const gr = g.createRadialGradient(h, h, 0, h, h, h);
  gr.addColorStop(0, 'rgba(255,255,255,1)');
  gr.addColorStop(0.06, 'rgba(255,255,255,0.85)');
  gr.addColorStop(0.2, 'rgba(255,255,255,0.18)');
  gr.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = gr;
  g.fillRect(0, 0, size, size);
  g.globalCompositeOperation = 'lighter';
  for (const a of [0.17, 0.17 + Math.PI / 2]) {
    g.save();
    g.translate(h, h);
    g.rotate(a);
    const sg = g.createLinearGradient(-h, 0, h, 0);
    sg.addColorStop(0, 'rgba(255,255,255,0)');
    sg.addColorStop(0.5, `rgba(255,255,255,${spikes})`);
    sg.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = sg;
    g.fillRect(-h, -size * 0.006, size, size * 0.012);
    g.restore();
  }
  return new THREE.CanvasTexture(c);
}
function ringWaveTex(size = 256) {
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const g = c.getContext('2d')!;
  const h = size / 2;
  const gr = g.createRadialGradient(h, h, h * 0.55, h, h, h);
  gr.addColorStop(0, 'rgba(255,255,255,0)');
  gr.addColorStop(0.78, 'rgba(255,255,255,0.12)');
  gr.addColorStop(0.9, 'rgba(255,255,255,1)');
  gr.addColorStop(0.96, 'rgba(255,255,255,0.25)');
  gr.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = gr;
  g.fillRect(0, 0, size, size);
  return new THREE.CanvasTexture(c);
}
function glyphTex(ch: string, px = 128, font = SERIF, blur = 0) {
  const c = document.createElement('canvas');
  c.width = c.height = px;
  const g = c.getContext('2d')!;
  if (blur) g.filter = `blur(${blur}px)`;
  g.fillStyle = '#ffffff';
  g.font = `700 ${Math.round(px * 0.72)}px ${font}`;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.fillText(ch, px / 2, px / 2 + px * 0.04);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
/** three lines of unreadable slice text, smeared sideways (擦肩的星只闪 2–3 帧看不清的字) */
function glimpseTex(seed: number) {
  const W_ = 512, H_ = 160, pool = '出玉门关后玄奘独行穿越莫贺延碛四夜五日滴水未进沙河八百余里三藏法师长安西域经卷';
  const c = document.createElement('canvas');
  c.width = W_;
  c.height = H_;
  const g = c.getContext('2d')!;
  g.filter = 'blur(2.2px)';
  g.fillStyle = '#ffffff';
  g.font = `400 34px ${SANS}`;
  g.textBaseline = 'middle';
  for (let l = 0; l < 3; l++) {
    let s = '';
    const n = 9 + Math.floor(rnd(seed, l) * 4);
    for (let k = 0; k < n; k++) s += pool[Math.floor(rnd(seed * 7 + l, k) * pool.length)];
    g.fillText(s, 8, 28 + l * 50);
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
/** the question ring's text strip (planet.make_text_strip): the question three times, rules top and bottom */
function ringTex(text: string) {
  const W_ = 4096, H_ = 160, reps = 3;
  const c = document.createElement('canvas');
  c.width = W_;
  c.height = H_;
  const g = c.getContext('2d')!;
  g.fillStyle = '#000';
  g.fillRect(0, 0, W_, H_);
  const chars = Array.from(text), adv = W_ / reps / chars.length;
  g.font = `700 ${Math.round(adv * 0.86)}px ${SERIF}`;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.fillStyle = '#fff';
  for (let k = 0; k < reps; k++) chars.forEach((ch, i) => g.fillText(ch, (k * chars.length + i + 0.5) * adv, H_ / 2 + 4));
  g.fillStyle = 'rgba(255,255,255,0.55)';
  g.fillRect(0, 6, W_, 4);
  g.fillRect(0, H_ - 10, W_, 4);
  for (let x = 0; x < W_; x += 26) {
    g.fillRect(x, 16, 3, 3);
    g.fillRect(x, H_ - 19, 3, 3);
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = THREE.RepeatWrapping;
  t.anisotropy = 8;
  return t;
}
function petalTex() {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 256;
  const g = c.getContext('2d')!;
  const gr = g.createLinearGradient(0, 256, 0, 0);
  gr.addColorStop(0, 'rgba(255,240,210,1)');
  gr.addColorStop(0.6, 'rgba(255,200,120,0.55)');
  gr.addColorStop(1, 'rgba(255,170,90,0)');
  g.fillStyle = gr;
  g.beginPath();
  g.moveTo(64, 256);
  g.bezierCurveTo(4, 180, 22, 40, 64, 0);
  g.bezierCurveTo(106, 40, 124, 180, 64, 256);
  g.fill();
  return new THREE.CanvasTexture(c);
}
function crescentTex() {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const g = c.getContext('2d')!;
  g.fillStyle = '#F4F0FF';
  g.beginPath();
  g.arc(128, 128, 110, 0, Math.PI * 2);
  g.fill();
  g.globalCompositeOperation = 'destination-out';
  g.beginPath();
  g.arc(128 + 0.42 * 110, 128 - 0.18 * 110, 0.96 * 110, 0, Math.PI * 2);
  g.fill();
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

const STAR_VERT = /* glsl */ `
  attribute float lum;
  uniform float uExp; uniform float uPx; uniform float uFade; uniform float uMaxPx; uniform float uNear;
  varying vec3 vCol; varying float vI;
  void main() {
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    float d2 = dot(mv.xyz, mv.xyz);
    float phi = lum * uExp / (d2 + 0.01);                  // flux from the star at the lens
    float s = clamp(1.7 + 2.4 * log(1.0 + phi * 3.0), 1.7, uMaxPx);
    gl_PointSize = s * uPx;
    vI = min(phi * 3.2 / (s * s), 3.0) * uFade * smoothstep(uNear, uNear * 3.0, sqrt(d2)) * step(0.02, -mv.z);
    vCol = color;
    gl_Position = projectionMatrix * mv;
  }`;
const STAR_FRAG = /* glsl */ `
  varying vec3 vCol; varying float vI;
  void main() {
    float r = length(gl_PointCoord - 0.5) * 2.0;
    float g = exp(-r * r * 3.2) * (1.0 - smoothstep(0.8, 1.0, r));
    if (g * vI < 0.002) discard;
    gl_FragColor = vec4(vCol * vI * g, 1.0);
  }`;
const GAS_VERT = /* glsl */ `
  attribute float lum; attribute float gsz;
  uniform float uExp; uniform float uViewH; uniform float uFade; uniform float uMaxPx;
  varying vec3 vCol; varying float vI;
  void main() {
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    float d = length(mv.xyz);
    float s = gsz * projectionMatrix[1][1] * uViewH * 0.5 / max(d, 0.05) * 2.4;   // ~ +-1.2 sigma
    gl_PointSize = min(s, uMaxPx);                         // clamped blobs keep their surface brightness
    vI = lum * uExp / (gsz * gsz) * uFade * smoothstep(4.0, 20.0, d) * step(0.05, -mv.z);
    vCol = color;
    gl_Position = projectionMatrix * mv;
  }`;
const GAS_FRAG = /* glsl */ `
  varying vec3 vCol; varying float vI;
  void main() {
    float r = length(gl_PointCoord - 0.5) * 2.0;
    float g = exp(-r * r * 2.6) * (1.0 - smoothstep(0.85, 1.0, r));
    if (g * vI < 0.001) discard;
    gl_FragColor = vec4(vCol * vI * g, 1.0);
  }`;
const SKY_VERT = /* glsl */ `
  varying vec3 vD;
  void main() { vD = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;
const SKY_FRAG = /* glsl */ `
  uniform vec3 uMoon; uniform float uA;
  varying vec3 vD;
  void main() {
    float y = vD.y;
    vec3 top = vec3(0.027, 0.024, 0.10), hor = vec3(0.23, 0.20, 0.47);
    vec3 c = mix(hor, top, smoothstep(-0.02, 0.45, y));
    float m = max(dot(vD, normalize(uMoon)), 0.0);
    c += vec3(0.79, 0.76, 0.95) * (0.20 * pow(m, 60.0) + 0.06 * pow(m, 8.0));
    gl_FragColor = vec4(c * uA, 1.0);
  }`;

export class SkyWorld {
  D: SkyData;
  t0: number;
  t1: number;
  renderer: THREE.WebGLRenderer;
  scene = new THREE.Scene();
  camera: THREE.PerspectiveCamera;
  W: number;
  H: number;
  starMat: THREE.ShaderMaterial;
  clusterMat: THREE.PointsMaterial;
  gasMat: THREE.ShaderMaterial;
  goldMat: THREE.ShaderMaterial;
  planet: THREE.Mesh;
  planetHalo: THREE.Sprite;
  key: THREE.DirectionalLight;
  fill: THREE.DirectionalLight;
  ring: THREE.Mesh;
  ringMat: THREE.MeshBasicMaterial;
  ringRef: THREE.Vector3;
  dot: THREE.Sprite;
  diamond: THREE.Sprite;
  glyphs: THREE.Sprite[] = [];
  qmark: THREE.Sprite;
  shards: THREE.Sprite[] = [];
  s02: THREE.Sprite;
  s07: THREE.Sprite;
  flash: THREE.Sprite;
  waves: THREE.Mesh[] = [];
  wave07: THREE.Sprite;
  petals = new THREE.Group();
  fly: THREE.Sprite[] = [];
  flyText: THREE.Sprite[] = [];
  dustMat: THREE.PointsMaterial;
  cloudMat: THREE.MeshLambertMaterial;
  clouds: THREE.Mesh[] = [];
  moonLight: THREE.DirectionalLight;
  hemi: THREE.HemisphereLight;
  sky: THREE.Mesh;
  skyMat: THREE.ShaderMaterial;
  moon: THREE.Sprite;
  moonGlow: THREE.Sprite;
  trail: THREE.Sprite[] = [];
  trailG: THREE.Sprite[] = [];
  crash: THREE.Sprite;
  slots: number;

  constructor(renderer: THREE.WebGLRenderer, D: SkyData, galaxy: ArrayBuffer, cloudH: Float32Array, W: number, H: number) {
    this.D = D;
    this.t0 = D.t0;
    this.t1 = D.t1;
    this.renderer = renderer;
    this.W = W;
    this.H = H;
    this.camera = new THREE.PerspectiveCamera(52, W / H, 0.01, 6000);
    const S = this.scene;
    S.background = lin('#07061A');

    // ---- galaxy (core.build_galaxy, seed 11): stars and gas as additive points
    const hv = new DataView(galaxy, 0, 12);
    const ns = hv.getUint32(4, true), ng = hv.getUint32(8, true);
    let off = 12;
    const take = (n: number, bytes: number) => {
      const b = galaxy.slice(off, off + n * bytes);
      off += n * bytes;
      return b;
    };
    const sp = new Float32Array(take(ns * 3, 4)), scol = new Uint8Array(take(ns * 3, 1)), slum = new Float32Array(take(ns, 4));
    const gp = new Float32Array(take(ng * 3, 4)), gcol = new Uint8Array(take(ng * 3, 1)), glum = new Float32Array(take(ng, 4)), gsz = new Float32Array(take(ng, 4));
    const sg = new THREE.BufferGeometry();
    sg.setAttribute('position', new THREE.BufferAttribute(sp, 3));
    sg.setAttribute('color', new THREE.BufferAttribute(scol, 3, true));
    sg.setAttribute('lum', new THREE.BufferAttribute(slum, 1));
    this.starMat = new THREE.ShaderMaterial({
      uniforms: {uExp: {value: 1}, uPx: {value: 1}, uFade: {value: 1}, uMaxPx: {value: 9}, uNear: {value: 0.12}},
      vertexShader: STAR_VERT, fragmentShader: STAR_FRAG, vertexColors: true,
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    });
    const stars = new THREE.Points(sg, this.starMat);
    stars.frustumCulled = false;
    S.add(stars);
    // the target cluster's 64 gold stars (the last 64 of the sample) again on top: the 「亮灯村落」 of F3, lit by similarity at F4
    const n64 = 64, cg64 = new THREE.BufferGeometry();
    cg64.setAttribute('position', new THREE.BufferAttribute(sp.slice((ns - n64) * 3), 3));
    this.clusterMat = new THREE.PointsMaterial({size: 8, sizeAttenuation: false, map: starTex(64, 0.35), color: lin('#FFD08A'), transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending});
    const cl64 = new THREE.Points(cg64, this.clusterMat);
    cl64.frustumCulled = false;
    S.add(cl64);
    // gas: the arms' HII clumps / glow, and (the last 1800 blobs) the target cluster's gold haze, each with its own exposure
    const gasPoints = (a: number, b: number) => {
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(gp.slice(a * 3, b * 3), 3));
      g.setAttribute('color', new THREE.BufferAttribute(gcol.slice(a * 3, b * 3), 3, true));
      g.setAttribute('lum', new THREE.BufferAttribute(glum.slice(a, b), 1));
      g.setAttribute('gsz', new THREE.BufferAttribute(gsz.slice(a, b), 1));
      const m = new THREE.ShaderMaterial({
        uniforms: {uExp: {value: 1}, uViewH: {value: H}, uFade: {value: 1}, uMaxPx: {value: 220}},
        vertexShader: GAS_VERT, fragmentShader: GAS_FRAG, vertexColors: true,
        transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      });
      const pts = new THREE.Points(g, m);
      pts.frustumCulled = false;
      pts.renderOrder = -1;
      S.add(pts);
      return m;
    };
    this.gasMat = gasPoints(0, ng - 1800);
    this.goldMat = gasPoints(ng - 1800, ng);

    // ---- foreground dust along the camera path (parallax)
    const dg = new THREE.BufferGeometry();
    dg.setAttribute('position', new THREE.Float32BufferAttribute(D.dust.flat(), 3));
    const dotTex = radialTex(64, [[0, 'rgba(255,255,255,1)'], [0.35, 'rgba(255,255,255,0.5)'], [1, 'rgba(255,255,255,0)']]);
    this.dustMat = new THREE.PointsMaterial({size: 0.035, map: dotTex, color: lin('#9FA8FF'), transparent: true, opacity: 0.5, depthWrite: false, blending: THREE.AdditiveBlending});
    const dust = new THREE.Points(dg, this.dustMat);
    dust.frustumCulled = false;
    S.add(dust);

    // ---- the planet (the question): moonstone sphere, key light from where it flies, a thin halo; the question ring
    this.key = new THREE.DirectionalLight(lin('#FFE9D0'), 3.0);
    S.add(this.key, this.key.target);
    this.hemi = new THREE.HemisphereLight(lin('#6E6AA8'), lin('#141228'), 0.35);
    S.add(this.hemi);
    // a dim cool fill from the lens side keeps the unlit hemisphere lavender, not black (render_planet's fill + 0.012)
    this.fill = new THREE.DirectionalLight(lin('#8C86C8'), 0.32);
    S.add(this.fill, this.fill.target);
    this.planet = new THREE.Mesh(new THREE.SphereGeometry(D.R, 64, 40), new THREE.MeshLambertMaterial({color: lin('#C9C1F0'), emissive: lin('#1E1B3C')}));
    S.add(this.planet);
    this.planetHalo = new THREE.Sprite(new THREE.SpriteMaterial({map: radialTex(128, [[0, 'rgba(255,255,255,0)'], [0.42, 'rgba(255,255,255,0)'], [0.47, 'rgba(255,255,255,0.55)'], [0.62, 'rgba(255,255,255,0.12)'], [1, 'rgba(255,255,255,0)']]),
      color: lin('#ECE6FF'), transparent: true, opacity: 0.45, blending: THREE.AdditiveBlending, depthWrite: false}));
    S.add(this.planetHalo);
    const [ri, ro] = D.ring, seg = 192, rp: number[] = [], ruv: number[] = [], rix: number[] = [];
    for (let k = 0; k <= seg; k++) {
      const a = (k / seg) * Math.PI * 2;
      rp.push(Math.cos(a) * ri, Math.sin(a) * ri, 0, Math.cos(a) * ro, Math.sin(a) * ro, 0);
      ruv.push(k / seg, 1, k / seg, 0); // glyph tops toward the planet (planet.py: the strip's top row at r_in)
      if (k < seg) rix.push(2 * k, 2 * k + 1, 2 * k + 2, 2 * k + 1, 2 * k + 3, 2 * k + 2);
    }
    const rgeo = new THREE.BufferGeometry();
    rgeo.setAttribute('position', new THREE.Float32BufferAttribute(rp, 3));
    rgeo.setAttribute('uv', new THREE.Float32BufferAttribute(ruv, 2));
    rgeo.setIndex(rix);
    this.ringMat = new THREE.MeshBasicMaterial({map: ringTex(D.ring_text), color: lin('#FFE9C4'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide});
    this.ring = new THREE.Mesh(rgeo, this.ringMat);
    S.add(this.ring);
    // the text starts at the side facing the F1 camera (planet.ring_frame's e1), kept fixed in the world as the ring turns
    const c11 = this.camAt(D.keys.T_F1), p11 = this.planetAt(D.keys.T_F1);
    this.ringRef = c11.pos.clone().sub(p11);
    this.slots = Array.from(D.ring_text).length * 3;

    // ---- 6.0–8.2: the question's characters fly right to left in the dark, strung ahead of the 「？」 along its line of flight
    // (「唐」, first into the eye, the farthest ahead); the 「？」 dot swells into the planet, the rest fly back from both sides and wind round it
    const qs = Array.from(D.question);
    for (let k = 0; k < qs.length - 1; k++) {
      const s = new THREE.Sprite(new THREE.SpriteMaterial({map: glyphTex(qs[k]), color: lin('#FFE7BF'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false}));
      this.glyphs.push(s);
      S.add(s);
    }
    this.qmark = new THREE.Sprite(new THREE.SpriteMaterial({map: glyphTex('？'), color: lin('#FFE7BF'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false}));
    this.qmark.scale.setScalar(0.22);
    S.add(this.qmark);
    this.dot = new THREE.Sprite(new THREE.SpriteMaterial({map: dotTex, color: lin('#FFF2D8'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false}));
    S.add(this.dot);
    // the 「钻石环」 beat: a small flare where the galaxy core first shows past the planet's limb (the real light is the keyframes')
    this.diamond = new THREE.Sprite(new THREE.SpriteMaterial({map: starTex(256, 0.55), color: lin('#FFF4DE'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false}));
    S.add(this.diamond);
    for (let k = 0; k < 26; k++) {
      const s = new THREE.Sprite(new THREE.SpriteMaterial({map: glyphTex(qs[k % (qs.length - 1)], 96), color: lin('#FFE0A8'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false}));
      this.shards.push(s);
      S.add(s);
    }

    // ---- #02 / #07, the impact flash and shockwaves, #02's petals
    const st = starTex(256, 0.55);
    this.s02 = new THREE.Sprite(new THREE.SpriteMaterial({map: st, color: lin('#FFE0A8'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false}));
    this.s07 = new THREE.Sprite(new THREE.SpriteMaterial({map: st, color: lin('#FFE6C0'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false}));
    this.flash = new THREE.Sprite(new THREE.SpriteMaterial({map: starTex(512, 0.9), color: lin('#FFE0A8'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false}));
    S.add(this.s02, this.s07, this.flash);
    const wt = ringWaveTex();
    for (const c of ['#FFD9A0', '#FFE6C0']) {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(2, 2).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({map: wt, color: lin(c), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide}));
      this.waves.push(m);
      S.add(m);
    }
    this.wave07 = new THREE.Sprite(new THREE.SpriteMaterial({map: wt, color: lin('#FFD08A'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false}));
    S.add(this.wave07);
    const pt = petalTex();
    for (let k = 0; k < 6; k++) {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1).translate(0, 0.5, 0), new THREE.MeshBasicMaterial({map: pt, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide}));
      m.rotation.z = (k / 6) * Math.PI * 2 + 0.3;
      this.petals.add(m);
    }
    S.add(this.petals);

    // ---- 14–17 s: ten choreographed fly-by stars, each flashing 2–3 frames of unreadable text (one at arm 1, two in the branch, the rest in arm 0)
    D.fly.forEach((f, k) => {
      const s = new THREE.Sprite(new THREE.SpriteMaterial({map: st, color: lin(k % 3 === 2 ? '#FFF2D8' : '#DCE2FF'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false}));
      s.position.set(f[1], f[2], f[3]);
      this.fly.push(s);
      const g = new THREE.Sprite(new THREE.SpriteMaterial({map: glimpseTex(k + 3), color: lin('#E6EBFF'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false}));
      this.flyText.push(g);
      S.add(s, g);
    });

    // ---- 24.4–26 s: the moonlit cloud sea below the disk (F5's heightfield), the sky and the moon, the falling star
    const C = D.cloud, N = C.N, tx = C.size / N, cg = new THREE.BufferGeometry(), cp: number[] = [], cn: number[] = [], ci: number[] = [];
    const hAt = (i: number, j: number) => cloudH[((i % N + N) % N) * N + ((j % N + N) % N)] * C.scale;
    for (let i = 0; i <= N; i++)
      for (let j = 0; j <= N; j++) {
        cp.push(j * tx, hAt(i, j), i * tx);
        const nx = -(hAt(i, j + 1) - hAt(i, j - 1)) / (2 * tx), nz = -(hAt(i + 1, j) - hAt(i - 1, j)) / (2 * tx), l = Math.hypot(nx, 1, nz);
        cn.push(nx / l, 1 / l, nz / l);
      }
    for (let i = 0; i < N; i++)
      for (let j = 0; j < N; j++) {
        const a = i * (N + 1) + j, b = a + 1, c = a + N + 1, d = c + 1;
        ci.push(a, c, b, b, c, d);
      }
    cg.setAttribute('position', new THREE.Float32BufferAttribute(cp, 3));
    cg.setAttribute('normal', new THREE.Float32BufferAttribute(cn, 3));
    cg.setIndex(ci);
    this.cloudMat = new THREE.MeshLambertMaterial({color: lin('#9C96D6'), emissive: lin('#1C1940'), transparent: true, opacity: 0});
    for (let a = -1; a <= 1; a++)
      for (let b = -1; b <= 1; b++) {
        const m = new THREE.Mesh(cg, this.cloudMat);
        m.position.set(C.x0 + a * C.size, C.y0, C.z0 + b * C.size);
        m.renderOrder = -3;
        this.clouds.push(m);
        S.add(m);
      }
    S.fog = new THREE.Fog(lin('#3A3478'), 260, 1500);
    this.moonLight = new THREE.DirectionalLight(lin('#C9C3F2'), 0);
    S.add(this.moonLight, this.moonLight.target);
    this.skyMat = new THREE.ShaderMaterial({uniforms: {uMoon: {value: v3(D.moon)}, uA: {value: 0}}, vertexShader: SKY_VERT, fragmentShader: SKY_FRAG, side: THREE.BackSide, depthWrite: false, fog: false});
    this.sky = new THREE.Mesh(new THREE.SphereGeometry(3000, 48, 24), this.skyMat);
    this.sky.renderOrder = -10;
    this.sky.frustumCulled = false;
    S.add(this.sky);
    this.moon = new THREE.Sprite(new THREE.SpriteMaterial({map: crescentTex(), transparent: true, depthWrite: false, fog: false}));
    this.moonGlow = new THREE.Sprite(new THREE.SpriteMaterial({map: dotTex, color: lin('#C9C3F2'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false}));
    S.add(this.moonGlow, this.moon);
    for (let k = 0; k < 28; k++) {
      const s = new THREE.Sprite(new THREE.SpriteMaterial({map: dotTex, color: lin(k < 6 ? '#FFF2D8' : '#FFB45C'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false}));
      this.trail.push(s);
      S.add(s);
    }
    const slice = Array.from('出玉门关玄奘独行莫贺延碛四夜五日滴水未进');
    for (let k = 0; k < 12; k++) {
      const s = new THREE.Sprite(new THREE.SpriteMaterial({map: glyphTex(slice[k % slice.length], 96), color: lin('#FFD49A'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false}));
      this.trailG.push(s);
      S.add(s);
    }
    this.crash = new THREE.Sprite(new THREE.SpriteMaterial({map: dotTex, color: lin('#FFE6C8'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false}));
    S.add(this.crash);
  }

  idx(t: number) {
    return clamp(Math.round((t - this.D.t0) * this.D.fps_samples), 0, this.D.cam.length - 1);
  }
  camAt(t: number) {
    const c = this.D.cam[this.idx(t)];
    const q = new THREE.Quaternion(c[3], c[4], c[5], c[6]).normalize();
    return {
      pos: new THREE.Vector3(c[0], c[1], c[2]), q, vf: c[7], mm: c[8],
      r: new THREE.Vector3(1, 0, 0).applyQuaternion(q), u: new THREE.Vector3(0, 1, 0).applyQuaternion(q), f: new THREE.Vector3(0, 0, -1).applyQuaternion(q),
    };
  }
  planetAt(t: number) {
    return v3(this.D.planet[this.idx(t)]);
  }
  tauAt(t: number) {
    return this.D.tau[this.idx(t)];
  }
  /** composition-pixel position of a world point (null when behind the camera) */
  screen(p: THREE.Vector3): [number, number] | null {
    const v = p.clone().project(this.camera);
    if (v.z > 1 || v.z < -1) return null;
    return [((v.x + 1) / 2) * this.W, ((1 - v.y) / 2) * this.H];
  }
  /** a point on the question ring (angle slot k of the text strip) at time t */
  ringPoint(t: number, slot: number, rFrac = 0.5) {
    const n = v3(this.D.planet[this.idx(t)], 4).normalize();
    const e1 = this.ringRef.clone().addScaledVector(n, -this.ringRef.dot(n)).normalize(), e2 = new THREE.Vector3().crossVectors(n, e1);
    const a = -this.ringPhase(t) * Math.PI * 2 + ((slot + 0.5) / this.slots) * Math.PI * 2;
    const r = this.D.ring[0] + (this.D.ring[1] - this.D.ring[0]) * rFrac;
    return this.planetAt(t).addScaledVector(e1, Math.cos(a) * r).addScaledVector(e2, Math.sin(a) * r);
  }
  ringPhase(t: number) {
    return 1 / 6 - 0.012 * (t - this.D.keys.T_F1); // the text drifts slowly round the planet
  }

  frame(t: number): FrameInfo {
    const D = this.D, K = D.keys, S = this.scene, Cm = this.camera;
    const c = this.camAt(t);
    Cm.position.copy(c.pos);
    Cm.quaternion.copy(c.q);
    Cm.fov = c.vf;
    const pr = this.renderer.getPixelRatio();
    Cm.near = 0.01;
    Cm.far = 6000;
    Cm.updateProjectionMatrix();
    Cm.updateMatrixWorld();
    const P = this.planetAt(t), pRow = D.planet[this.idx(t)], ps = pRow[3];
    const T_ = v3(D.T), P02 = v3(D.p02), P07 = v3(D.p07), tau = this.tauAt(t), tauHit = this.tauAt(K.T_HIT);

    // ---- galaxy: lit from the start but off-frame -- the camera circling behind the planet swings it in from the lower left (T_GAL);
    // exposure follows the distance like the concept frames' per-frame normalisation
    const fade = sstep(D.t0, D.t0 + 0.3, t); // out of the pupil's black with the dust
    const dT = c.pos.distanceTo(T_);
    this.starMat.uniforms.uFade.value = fade;
    this.starMat.uniforms.uPx.value = pr * (this.H / 1080);
    // by the swoop's height: 14 gu over arm 1, 4.5 gu over the branch's sheet, inside arm 0 at the bottom (T_LOW)
    this.starMat.uniforms.uExp.value = logInterp([[D.t0, 300], [K.T_F1, 300], [12.4, 220], [13.3, 150], [K.T_X1, 130], [K.T_X2, 95], [15.4, 70], [K.T_X3, 26], [K.T_F2, 30], [K.T_OUT, 45], [18.6, 90], [K.T_F3, 140], [K.T_DROP, 140], [K.T_F5, 40], [D.t1, 40]], t);
    this.starMat.uniforms.uMaxPx.value = logInterp([[D.t0, 6], [K.T_F1, 6], [K.T_F2, 5], [K.T_F3, 6], [D.t1, 6]], t);
    this.gasMat.uniforms.uFade.value = fade;
    this.gasMat.uniforms.uViewH.value = this.H * pr;
    this.gasMat.uniforms.uMaxPx.value = 90 * pr;
    this.gasMat.uniforms.uExp.value = logInterp([[D.t0, 0.03], [K.T_F1, 0.03], [13.0, 0.012], [K.T_X1, 0.008], [K.T_X3, 0.005], [K.T_F2, 0.006], [K.T_F3, 0.005], [D.t1, 0.004]], t);
    this.goldMat.uniforms.uFade.value = fade;
    this.goldMat.uniforms.uViewH.value = this.H * pr;
    this.goldMat.uniforms.uMaxPx.value = 340 * pr;
    // cluster: the line points at it -- it shows ahead from the branch on (F2 has it); after the hit the stars light up by similarity (F4), dim when it turns heavy
    const lit = sstep(K.T_HIT + 0.1, K.T_OPEN1, t) * (1 - sstep(K.T_HEAVY, K.T_DROP, t));
    this.goldMat.uniforms.uExp.value = logInterp([[D.t0, 0.02], [K.T_F1, 0.02], [13.6, 0.01], [K.T_F2, 0.005], [K.T_F3, 0.003], [D.t1, 0.003]], t) *
      (1 + 0.6 * lit) * (1 - 0.85 * sstep(K.T_DROP, K.T_F5, t));
    this.clusterMat.opacity = sstep(K.T_X2, K.T_F2, t) * (0.8 + 0.2 * lit) * (1 - sstep(K.T_DROP, K.T_F5, t));
    this.clusterMat.size = (16 + 10 * lit) * pr * (this.H / 1080);
    this.dustMat.opacity = 0.45 * sstep(D.t0, D.t0 + 0.3, t) * (1 - sstep(K.T_F3 - 0.3, K.T_F3, t)); // from 6.0: the forward motion reads in the dark

    // ---- the planet, its halo and ring
    const vis = ps > 0.015 && t < K.T_HIT + 0.3;
    this.planet.visible = vis;
    this.planet.position.copy(P);
    this.planet.scale.setScalar(Math.max(ps, 1e-3));
    const aimAt = t < 12.6 ? v3(D.core) : t < K.T_F3 ? T_ : P02;
    const lk = aimAt.clone().sub(P).normalize();
    this.key.position.copy(P).addScaledVector(lk, 10);
    this.key.target.position.copy(P);
    this.key.target.updateMatrixWorld();
    this.fill.position.copy(P).addScaledVector(c.pos.clone().sub(P).normalize(), 10).addScaledVector(c.u, 4).addScaledVector(c.r, -4);
    this.fill.target.position.copy(P);
    this.fill.target.updateMatrixWorld();
    this.planetHalo.visible = vis;
    this.planetHalo.position.copy(P);
    this.planetHalo.scale.setScalar(D.R * ps * 2.9);
    const ringA = sstep(K.T_NEAR - 0.35, K.T_NEAR - 0.05, t) * (1 - sstep(K.T_HIT, K.T_HIT + 0.05, t));
    this.ring.visible = ringA > 0.003;
    if (this.ring.visible) {
      const n = v3(pRow, 4).normalize();
      const e1 = this.ringRef.clone().addScaledVector(n, -this.ringRef.dot(n)).normalize(), e2 = new THREE.Vector3().crossVectors(n, e1);
      const m = new THREE.Matrix4().makeBasis(e1, e2, n);
      this.ring.quaternion.setFromRotationMatrix(m);
      this.ring.rotateZ(-this.ringPhase(t) * Math.PI * 2); // planet.py: u = phi / 2pi + phase
      this.ring.position.copy(P);
      this.ring.scale.setScalar(Math.max(ps, 1e-3));
      this.ringMat.opacity = ringA * 0.95;
    }
    // ---- 6.0–8.2: the camera pushes in from the planet's left-rear: the 「？」 dot lights up and swells ~7 gu off, the characters
    // (strung ahead along its line of flight) fly back from both sides and wind into the ring by the time the camera is beside it
    this.dot.visible = t < K.T_FORM + 0.3;
    this.dot.position.copy(P);
    this.qmark.position.copy(P).addScaledVector(c.u, 0.075);
    this.dot.scale.setScalar(0.02 + 0.05 * sstep(D.t0, K.T_DOT, t) * (1 - sstep(K.T_DOT, K.T_FORM, t)));
    (this.dot.material as THREE.SpriteMaterial).opacity = sstep(D.t0 + 0.05, D.t0 + 0.45, t) * (1 - 0.7 * sstep(K.T_DOT + 0.4, K.T_FORM, t));
    (this.qmark.material as THREE.SpriteMaterial).opacity = 0.9 * sstep(D.t0, D.t0 + 0.2, t) * (1 - sstep(K.T_DOT, K.T_DOT + 0.4, t));
    this.qmark.visible = t < K.T_DOT + 0.45;
    const hd = this.planetAt(Math.min(t + 0.05, K.T_F1)).sub(P);
    const hdir = hd.lengthSq() > 1e-12 ? hd.normalize() : new THREE.Vector3(0, 0, 1); // the planet's line of flight
    const sdr = new THREE.Vector3().crossVectors(hdir, new THREE.Vector3(0, 1, 0)).normalize(), upr = new THREE.Vector3().crossVectors(sdr, hdir);
    const nq = this.glyphs.length;
    this.glyphs.forEach((g, k) => {
      const mat = g.material as THREE.SpriteMaterial;
      if (t > K.T_NEAR + 0.05) {
        g.visible = false;
        return;
      }
      g.visible = true;
      // strung ahead along the line of flight (they drift with it), a little wander; they come back on alternate sides of it
      const j = nq - 1 - k;
      const st = P.clone().addScaledVector(hdir, 0.75 + 0.42 * j)
        .addScaledVector(upr, 0.1 * Math.sin(1.3 * k) + 0.01 * Math.cos(t * 1.3 + 2 * k)).addScaledVector(sdr, 0.12 * Math.cos(0.9 * k) + 0.012 * Math.sin(t * 1.7 + k));
      const tgt = this.ringPoint(t, k, 0.5);
      const mid = st.clone().lerp(tgt, 0.5).addScaledVector(upr, (k % 2 ? 1 : -1) * 0.55).addScaledVector(hdir, -0.35);
      const u = sstep(K.T_FORM + 0.25 + 0.04 * k, K.T_NEAR - 0.45 + 0.03 * k, t);
      const a = st.clone().lerp(mid, u), b = mid.clone().lerp(tgt, u);
      g.position.copy(a.lerp(b, u));
      g.scale.setScalar(0.17 - 0.08 * u);
      mat.opacity = 0.9 * sstep(D.t0, D.t0 + 0.3, t) * (1 - sstep(K.T_NEAR - 0.25, K.T_NEAR - 0.05, t));
    });
    // ---- T_ECL1: the core comes out past the planet's upper-right limb -- the 「钻石环」 beat, marked with a small flare
    const xd = (t - K.T_ECL1) / 0.32;
    this.diamond.visible = xd > -0.15 && xd < 1;
    if (this.diamond.visible) {
      const toC = v3(D.core).sub(P).normalize(), vv = P.clone().sub(c.pos).normalize();
      const limb = toC.clone().addScaledVector(vv, -toC.dot(vv)).normalize();
      const ad = sstep(-0.15, 0.05, xd) * (1 - sstep(0.15, 1, xd));
      this.diamond.position.copy(P).addScaledVector(limb, D.R * ps * 1.02);
      this.diamond.scale.setScalar(0.05 + 0.2 * ad);
      (this.diamond.material as THREE.SpriteMaterial).opacity = 0.95 * ad;
    }
    // ---- 20.0: the ring shatters into glyph shards that pierce #02 (story time, inside the 0.25x slow-mo)
    this.shards.forEach((g, k) => {
      const mat = g.material as THREE.SpriteMaterial;
      const x = (tau - tauHit) / 0.18 - (k % 7) * 0.04;
      if (t < K.T_HIT || x > 1.05) {
        g.visible = false;
        return;
      }
      g.visible = true;
      const from = this.ringPoint(K.T_HIT, (k * 37) % this.slots, 0.5 + 0.3 * rnd(k, 2));
      const u = clamp(x);
      g.position.copy(from).lerp(P02, u * u);
      g.scale.setScalar(0.11 * (1 - 0.6 * u));
      mat.opacity = 0.95 * (1 - sstep(0.75, 1.0, u));
    });

    // ---- #02 / #07: #07 lights up when the ring brushes it (T_GRAZE, 4 frames before the hit), #02 flashes, rings out, opens like a flower
    const graze = Math.exp(-Math.max(0, t - K.T_GRAZE) / 0.35) * sstep(K.T_GRAZE - 0.08, K.T_GRAZE, t);
    this.s07.position.copy(P07);
    this.s07.scale.setScalar(0.55 + 0.9 * graze);
    (this.s07.material as THREE.SpriteMaterial).opacity = Math.min(1, 0.55 + 1.2 * graze) * sstep(10.5, 13.0, t);
    this.wave07.visible = t > K.T_GRAZE && t < K.T_GRAZE + 0.7;
    this.wave07.position.copy(P07);
    this.wave07.scale.setScalar(0.3 + 2.4 * sstep(K.T_GRAZE, K.T_GRAZE + 0.7, t));
    (this.wave07.material as THREE.SpriteMaterial).opacity = 0.7 * (1 - sstep(K.T_GRAZE, K.T_GRAZE + 0.7, t));
    const m02 = new THREE.Vector3(P02.x, D.m02y[this.idx(t)], P02.z);
    const hitX = Math.max(0, tau - tauHit);
    const flash = t >= K.T_HIT ? Math.exp(-hitX / 0.3) : 0;   // F4 (21.0 s) still shows it
    const heavy = sstep(K.T_HEAVY, K.T_DROP, t);
    this.s02.position.copy(m02);
    const s02a = t < K.T_HIT ? 0.6 : t < K.T_HEAVY ? 0.95 : 1.0;
    this.s02.scale.setScalar(0.65 + 2.2 * flash + 0.6 * sstep(K.T_OPEN0, K.T_OPEN1, t) * (1 - heavy) + 0.9 * heavy);
    (this.s02.material as THREE.SpriteMaterial).opacity = s02a * sstep(10.5, 13.0, t);
    const flare = sstep(K.T_HEAVY, K.T_DROP, t) * (1 - sstep(K.T_CRASH, K.T_CRASH + 0.08, t));
    this.flash.visible = flash > 0.01 || flare > 0.01;
    this.flash.position.copy(t >= K.T_HEAVY ? m02 : P02);
    this.flash.scale.setScalar(Math.max(4.5 + 9 * flash, 5.5 * flare));
    (this.flash.material as THREE.SpriteMaterial).opacity = Math.max(Math.min(1, flash * 1.3), 0.75 * flare);
    this.waves.forEach((w, k) => {
      const x = (tau - tauHit) / (0.32 + 0.18 * k);
      w.visible = t >= K.T_HIT && x < 1;
      w.position.copy(P02);
      w.scale.setScalar(0.4 + (6.5 - 2.5 * k) * Math.sqrt(clamp(x)));
      (w.material as THREE.MeshBasicMaterial).opacity = 0.8 * (1 - clamp(x)) * (k ? 0.6 : 1);
    });
    const open = sstep(K.T_OPEN0, K.T_OPEN1, t) * (1 - sstep(K.T_HEAVY, K.T_HEAVY + 0.3, t));
    this.petals.visible = open > 0.01;
    this.petals.position.copy(m02);
    this.petals.quaternion.copy(c.q);
    this.petals.children.forEach((m, k) => {
      const mm = m as THREE.Mesh;
      mm.scale.set(0.38 * open, (0.5 + 0.35 * rnd(k, 5)) * open, 1);
      mm.rotation.z = (k / 6) * Math.PI * 2 + 0.3 + (1 - open) * 0.8;
      (mm.material as THREE.MeshBasicMaterial).opacity = 0.8 * open;
    });

    // ---- fly-bys
    this.fly.forEach((s, k) => {
      const tk = D.fly[k][0], dtk = t - tk;
      const near = Math.exp(-(dtk * dtk) / (2 * 0.12 * 0.12));
      s.scale.setScalar(0.05 + 0.05 * near);
      (s.material as THREE.SpriteMaterial).opacity = 0.9 * sstep(K.T_X3 - 1.3, K.T_X3 - 0.7, t) * (t < K.T_F3 ? 1 : 0);
      const g = this.flyText[k];
      g.visible = Math.abs(dtk) < 0.05;
      g.position.copy(s.position).addScaledVector(c.r, 0.07).addScaledVector(c.u, -0.035);
      g.scale.set(0.16, 0.05, 1);
      (g.material as THREE.SpriteMaterial).opacity = 0.35;
    });

    // ---- 24.4–26: cloud sea, sky and moon fade in under the tilt; the star falls, enters the cloud top (T_CRASH), lights it up
    const sea = sstep(K.T_DROP, K.T_F5, t);
    this.cloudMat.opacity = sea;
    this.clouds.forEach((m) => (m.visible = sea > 0.002));
    this.cloudMat.transparent = sea < 0.999;
    this.skyMat.uniforms.uA.value = sea;
    this.sky.position.copy(c.pos);
    this.sky.visible = sea > 0.002;
    const md = v3(D.moon).normalize();
    this.moonLight.intensity = 1.25 * sea;
    this.moonLight.position.copy(c.pos).addScaledVector(md, 100);
    this.moonLight.target.position.copy(c.pos);
    this.moonLight.target.updateMatrixWorld();
    this.hemi.intensity = 0.35 + 0.25 * sea;
    const mr = 1500, ms = 2 * mr * Math.tan(((D.moon_d / 2) * Math.PI) / 180);
    this.moon.visible = this.moonGlow.visible = sea > 0.002;
    this.moon.position.copy(c.pos).addScaledVector(md, mr);
    this.moon.scale.setScalar(ms);
    (this.moon.material as THREE.SpriteMaterial).opacity = sea;
    this.moonGlow.position.copy(this.moon.position);
    this.moonGlow.scale.setScalar(ms * 7);
    (this.moonGlow.material as THREE.SpriteMaterial).opacity = 0.35 * sea;
    const inCloud = t >= K.T_CRASH;
    // the tail: the last ~0.3 s of the fall, warm and thinning out (F5's meteor trail)
    const falling = t > K.T_DROP;
    this.trail.forEach((s, k) => {
      const tk = Math.max(K.T_DROP, t - k * 0.011);
      const y = Math.max(D.m02y[this.idx(tk)], D.y_cloud);
      s.visible = falling && tk > K.T_DROP;
      s.position.set(P02.x, y, P02.z);
      s.scale.setScalar(0.9 * (1 - k / 28) + 0.15);
      (s.material as THREE.SpriteMaterial).opacity = (1 - k / 28) * 0.55 * (inCloud ? 1 - sstep(K.T_CRASH, K.T_CRASH + 0.15, t) : 1);
    });
    this.trailG.forEach((g, k) => {
      const te = K.T_DROP + 0.08 + k * 0.11, age = t - te;
      const mat = g.material as THREE.SpriteMaterial;
      if (age < 0 || age > 0.9) {
        g.visible = false;
        return;
      }
      g.visible = true;
      const y = Math.max(D.m02y[this.idx(te)], D.y_cloud);
      g.position.set(P02.x + 0.9 * Math.sin(k * 2.3) * age, y + 0.6 * age, P02.z + 0.9 * Math.cos(k * 1.7) * age);
      g.scale.setScalar(0.5);
      mat.opacity = 0.75 * (1 - age / 0.9);
    });
    this.s02.visible = !inCloud;
    const glow = sstep(K.T_CRASH, K.T_FL0 + 0.04, t);
    this.crash.visible = glow > 0.001;
    this.crash.position.set(P02.x, D.y_cloud + 1.5, P02.z);
    this.crash.scale.setScalar(8 + 40 * glow);
    (this.crash.material as THREE.SpriteMaterial).opacity = Math.min(1, 1.6 * glow);

    this.renderer.render(S, Cm);
    this.renderer.getContext().finish();

    const M = D.model, mi = clamp(Math.round((t - D.t0) * 10), 0, M.t.length - 1);
    const pitch = (Math.asin(clamp(c.f.y, -1, 1)) * 180) / Math.PI;
    const sky: SkyInfo = {
      p02: this.screen(m02), p07: this.screen(P07), planet: vis ? this.screen(P) : null,
      camDT: dT, camV: M.cam_v[mi], planetD: vis ? c.pos.distanceTo(P) : null, share: vis ? M.share[mi] : null,
      meteorD: t >= K.T_HIT ? c.pos.distanceTo(m02) : null, moonIn: sea > 0.5,
    };
    return {alt: 0, pitch, lens: Math.round(c.mm), birdDist: 0, sky};
  }
}
