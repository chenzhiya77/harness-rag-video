/**
 * Ch2 previz · 57–62.2 s（回程，第 28 轮）：上浮 → 破水 → 过荷塘 → 穿云 → 收星 → 出瞳孔.
 * Data: ch2_concept/previz_export.py ret (m28.py) -> public/ch2previz/ret.json; scene.json / sky.json are not touched.
 *  - 57.0–60.6 s goes through World / Seg8World (world.ts / world8.ts) as before; new here: the camera rows (57.0–58.0 re-shaped so the
 *    camera no longer comes to rest at 58.0), the answer bead in its bubble, the gold threads from the bead, the crown's drops and the
 *    ring the breach throws on the surface, the cloud base with the well's mouth (also in the Snell window), the throat and its wisps;
 *    the 26–40 s iris clouds are tinted by the mouth's light.
 *  - 60.6–62.2 s goes through SkyWorld's scene (world1.ts, gu): out of F5's cloud sea along #02's fall line, near stars streaking past,
 *    #02 / #07 reeled in by the threads with amber tails, the duck's round eye seen from inside (the warm window: out-of-focus firelight,
 *    sparks, the lantern) with the dark of the head around it.
 *  - the wet lens at the crossing (59.25–59.33), the white (60.55–60.75) and the previz's dark (62.05–62.2) are overlays in Ch2Previz.tsx.
 * White model: only motion and timing; light and colour go with F9 / F10.
 */
import * as THREE from 'three';
import type {FrameInfo, World} from './world';
import type {SkyWorld} from './world1';

type Row = number[];
export interface RetData {
  t0: number; t1: number; fps_samples: number;
  keys: Record<string, number>;
  phases: [number, number, string][];
  earth: {
    t0: number; cam: Row[]; bead: Row[]; hole: number[]; breach: number[]; mu: number;
    deck: {hc: number[]; beam: number[]; ceil: number; r_hole: number; r_out: number};
    wisps: Row[];
  };
  neb: {
    t0: number; cam: Row[]; bead: Row[]; s02: Row[]; s07: Row[]; r_small: number;
    window: {c: number[]; r: number[]; u: number[]; ea: number; eb: number};
    puffs: Row[]; streak: Row[]; p02: number[]; p07: number[];
  };
  hud: {t: number[]; d: number[]; v: number[]; pitch: number[]; bead_px: number[]; win: number[]; alt: number[]};
}
export interface RetInfo {
  /** the next window: 'surface' | 'mouth' | 'eye' */
  next: string; d: number; unit: string; v: number; beadPx: number; win: number;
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
const SERIF = '"Noto Serif CJK SC", "Noto Serif SC", "Songti SC", serif';
/** value noise + fbm (the deck, the mouth, the throat) */
const NOISE = /* glsl */ `
  float h21(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float n2(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }
  float fbm(vec2 p) { float a = 0.5, s = 0.0; for (int k = 0; k < 5; k++) { s += a * n2(p); p = p * 2.03 + vec2(1.7, 9.2); a *= 0.5; } return s; }`;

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
function puffTex(size = 128, seed = 28) {
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const g = c.getContext('2d')!;
  let s = seed;
  const r_ = () => (s = (s * 16807) % 2147483647) / 2147483647;
  g.globalCompositeOperation = 'lighter';
  for (let i = 0; i < 22; i++) {
    const a = r_() * Math.PI * 2, rr = Math.sqrt(r_()) * size * 0.22;
    const x = size / 2 + Math.cos(a) * rr, y = size / 2 + Math.sin(a) * rr * 0.8, r = size * (0.1 + r_() * 0.16);
    const gr = g.createRadialGradient(x, y, 0, x, y, r);
    gr.addColorStop(0, 'rgba(255,255,255,0.22)');
    gr.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = gr;
    g.beginPath();
    g.arc(x, y, r, 0, Math.PI * 2);
    g.fill();
  }
  return new THREE.CanvasTexture(c);
}
/** 「莫贺延碛」 on the bead (lit at the breach) */
function beadTextTex() {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 160;
  const g = c.getContext('2d')!;
  g.font = `700 104px ${SERIF}`;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.lineJoin = 'round';
  g.lineWidth = 14;
  g.strokeStyle = 'rgba(96,44,6,0.85)';
  g.strokeText('莫贺延碛', 256, 84);
  g.shadowColor = 'rgba(255,190,90,0.9)';
  g.shadowBlur = 14;
  g.fillStyle = '#FFF6E2';
  g.fillText('莫贺延碛', 256, 84);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/** the answer bead: a lit gold sphere (F9 / F10: light from the upper left, a highlight, a warm rim), its glow, the bubble shell
 *  (under water), 「莫贺延碛」; one per space; drawn on top of everything (it is the anchor of every frame) */
class Bead {
  group = new THREE.Group();
  core: THREE.Mesh;
  coreMat: THREE.ShaderMaterial;
  glow: THREE.Sprite;
  shell: THREE.Mesh;
  shellMat: THREE.ShaderMaterial;
  text: THREE.Sprite;
  constructor(dotTex: THREE.Texture) {
    this.coreMat = new THREE.ShaderMaterial({
      uniforms: {uA: {value: 1}},
      vertexShader: /* glsl */ `
        varying vec3 vN; varying vec3 vV;
        void main() {
          vec4 mv = modelViewMatrix * vec4(position, 1.0);
          vN = normalize(normalMatrix * normal); vV = normalize(-mv.xyz);
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: /* glsl */ `
        uniform float uA; varying vec3 vN; varying vec3 vV;
        void main() {
          vec3 n = normalize(vN), v = normalize(vV), l = normalize(vec3(-0.45, 0.55, 0.7));
          float ndl = clamp(dot(n, l), 0.0, 1.0), fr = pow(1.0 - clamp(dot(n, v), 0.0, 1.0), 2.0);
          vec3 c = mix(vec3(0.78, 0.40, 0.08), vec3(1.0, 0.80, 0.42), ndl);
          c += vec3(1.0, 0.97, 0.88) * pow(clamp(dot(reflect(-l, n), v), 0.0, 1.0), 28.0) * 0.9;
          c += vec3(1.0, 0.70, 0.30) * 0.35 * fr;
          gl_FragColor = vec4(min(c, vec3(1.0)), uA);   // display values
        }`,
      transparent: true, depthTest: false, depthWrite: false, fog: false,
    });
    this.core = new THREE.Mesh(new THREE.SphereGeometry(1, 40, 24), this.coreMat);
    this.glow = new THREE.Sprite(new THREE.SpriteMaterial({map: dotTex, color: lin('#FFB45C'), transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false, fog: false}));
    this.shellMat = new THREE.ShaderMaterial({
      uniforms: {uA: {value: 1}, uC: {value: lin('#CFF6FF')}},
      vertexShader: /* glsl */ `
        varying float vF;
        void main() {
          vec4 mv = modelViewMatrix * vec4(position, 1.0);
          vec3 n = normalize(normalMatrix * normal);
          vF = pow(1.0 - abs(dot(n, normalize(-mv.xyz))), 2.2);
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: /* glsl */ `
        uniform float uA; uniform vec3 uC; varying float vF;
        void main() { gl_FragColor = vec4(uC * (0.08 + 0.9 * vF) * uA, 1.0); }`,
      transparent: true, depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
    });
    this.shell = new THREE.Mesh(new THREE.SphereGeometry(1, 40, 24), this.shellMat);
    this.text = new THREE.Sprite(new THREE.SpriteMaterial({map: beadTextTex(), transparent: true, depthWrite: false, depthTest: false, fog: false}));
    this.glow.renderOrder = 30;
    this.core.renderOrder = 31;
    this.shell.renderOrder = 32;
    this.text.renderOrder = 33;
    for (const o of [this.glow, this.core, this.shell, this.text]) o.frustumCulled = false;
    this.group.add(this.glow, this.core, this.shell, this.text);
    this.group.visible = false;
  }
  /** r: radius; shell 0..1 (under water); text 0..1; burst 0..1 (the shell tearing) */
  set(p: THREE.Vector3, r: number, shell: number, text: number, burst = 0) {
    this.group.visible = r > 1e-5;
    this.group.position.copy(p);
    this.core.scale.setScalar(r);
    this.glow.scale.setScalar(r * 5.0);
    this.shell.visible = shell > 0.003;
    this.shell.scale.setScalar(r * (1.35 + 0.9 * burst));
    this.shellMat.uniforms.uA.value = shell;
    this.text.visible = text > 0.003;
    this.text.scale.set(r * 1.55, r * 1.55 * (160 / 512), 1);
    (this.text.material as THREE.SpriteMaterial).opacity = text;
  }
}
/** a gold thread: a thin additive cylinder between two points */
class Thread {
  mesh: THREE.Mesh;
  constructor(mat: THREE.Material) {
    this.mesh = new THREE.Mesh(new THREE.CylinderGeometry(1, 1, 1, 6, 1, true), mat);
    this.mesh.visible = false;
    this.mesh.frustumCulled = false;
  }
  set(a: THREE.Vector3, b: THREE.Vector3, radius: number) {
    const d = b.clone().sub(a), len = d.length();
    this.mesh.visible = len > 1e-6;
    if (!this.mesh.visible) return;
    this.mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize());
    this.mesh.position.copy(a).add(b).multiplyScalar(0.5);
    this.mesh.scale.set(radius, len, radius);
  }
}

const N_DROPS = 90;
const N_TAIL = 26;

export class ReturnWorld {
  w: World;
  s1: SkyWorld;
  D: RetData;
  tCut: number;
  K: Record<string, number>;
  // ---- earth (World's scene, u)
  eBead: Bead;
  eThreads: Thread[] = [];
  starW: THREE.Vector3[];
  starA: THREE.Vector3[];
  drops: THREE.Sprite[] = [];
  deck: THREE.Mesh;
  deckMat: THREE.ShaderMaterial;
  portal: THREE.Mesh;
  portalTop: THREE.Mesh;
  portalMat: THREE.ShaderMaterial;
  throat: THREE.Mesh;
  throatMat: THREE.ShaderMaterial;
  wisps: THREE.Sprite[] = [];
  earthObjs: THREE.Object3D[] = [];
  // ---- nebula (SkyWorld's scene, gu)
  nBead: Bead;
  nThreads: THREE.Line[] = [];
  stars: THREE.Sprite[] = [];
  smalls: THREE.Mesh[] = [];
  tails: THREE.Sprite[][] = [[], []];
  streaks: THREE.LineSegments;
  streakMat: THREE.ShaderMaterial;
  win: THREE.Mesh;
  winMat: THREE.ShaderMaterial;
  halo: THREE.Mesh;
  puffs: THREE.Sprite[] = [];
  skyObjs: THREE.Object3D[] = [];

  constructor(w: World, s1: SkyWorld, D: RetData) {
    this.w = w;
    this.s1 = s1;
    this.D = D;
    this.K = D.keys;
    this.tCut = D.neb.t0;
    const dot = w.dotTex;
    const S = w.scene, E = D.earth;

    // ================================================================ earth
    this.eBead = new Bead(dot);
    S.add(this.eBead.group);
    this.earthObjs.push(this.eBead.group);
    // #02 / #07 as seen from under water (seg8.stars) and refracted out into the sky (as world8's dome)
    const S8 = w.D.seg8!;
    this.starW = S8.stars.map((s) => v3(s).normalize());
    this.starA = this.starW.map((d) => {
      const h = Math.hypot(d.x, d.z), e = Math.acos(clamp(S8.neff * h, -1, 1));
      return new THREE.Vector3((d.x / h) * Math.cos(e), Math.sin(e), (d.z / h) * Math.cos(e));
    });
    const thMat = new THREE.MeshBasicMaterial({color: lin('#FFD27A'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false});
    for (let k = 0; k < 4; k++) {
      const th = new Thread(thMat);
      this.eThreads.push(th);
      S.add(th.mesh);
      this.earthObjs.push(th.mesh);
    }
    // the crown: drops thrown up and out of a ring round the breach; the lens rises through them (59.27 s)
    for (let k = 0; k < N_DROPS; k++) {
      const s = new THREE.Sprite(new THREE.SpriteMaterial({map: dot, color: lin(k % 4 ? '#DDF6FF' : '#FFFFFF'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false}));
      s.renderOrder = 14;
      s.frustumCulled = false;
      this.drops.push(s);
      S.add(s);
      this.earthObjs.push(s);
    }
    // the cloud base around the well's mouth, seen from below: billowy, lit cyan by the pond under it, the mouth's light on its rim
    const dk = E.deck, HC = v3(dk.hc);
    this.deckMat = new THREE.ShaderMaterial({
      uniforms: {uHC: {value: HC}, uRH: {value: dk.r_hole}, uRO: {value: dk.r_out}, uA: {value: 0},
        uDeckC: {value: lin('#5E628F')}, uDeckD: {value: lin('#2A2C48')}, uDeckG: {value: lin('#3A98A4')}, uRim: {value: lin('#B49AF0')}},
      vertexShader: /* glsl */ `
        varying vec3 vW;
        void main() { vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: /* glsl */ `
        uniform vec3 uHC, uDeckC, uDeckD, uDeckG, uRim; uniform float uRH, uRO, uA;
        varying vec3 vW;
        ${NOISE}
        void main() {
          vec2 q = vW.xz - uHC.xz; float rr = length(q);
          float f = fbm(vW.xz / 120.0), g = fbm(vW.xz / 34.0 + 4.0);
          float edge = uRO * (0.62 + 0.38 * f);                       // a ragged outer edge
          float a = (1.0 - smoothstep(edge * 0.8, edge, rr)) * smoothstep(uRH * (0.92 + 0.1 * g), uRH * (1.04 + 0.1 * g), rr);
          float lump = smoothstep(0.25, 0.85, 0.55 * f + 0.45 * g);   // billows: lit lumps, dark creases
          float gl = exp(-pow(length(vW.xz) / (uRO * 0.5), 2.0));    // the pond's light from below (T_W is the origin)
          vec3 c = mix(uDeckD, uDeckC, lump) + uDeckG * (0.25 + 0.6 * lump) * gl;
          c += uRim * 0.55 * exp(-pow((rr - uRH) / (uRH * 0.14), 2.0)) * (0.6 + 0.4 * g);
          gl_FragColor = vec4(c, a * uA * (0.82 + 0.18 * lump));
          #include <colorspace_fragment>
        }`,
      transparent: true, depthWrite: false, side: THREE.DoubleSide, fog: false,
    });
    this.deck = new THREE.Mesh(new THREE.RingGeometry(dk.r_hole * 0.85, dk.r_out, 128, 6).rotateX(-Math.PI / 2), this.deckMat);
    this.deck.position.set(HC.x, dk.ceil, HC.z);
    this.deck.renderOrder = 12;
    this.deck.frustumCulled = false;
    // the mouth's inside: the next world's colour (星云染成紫色) -- nebula-like, with a few stars
    const beam = v3(dk.beam).normalize();
    this.portalMat = new THREE.ShaderMaterial({
      uniforms: {uA: {value: 0}, uT: {value: 0}},
      vertexShader: /* glsl */ `varying vec2 vP; void main() { vP = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
      fragmentShader: /* glsl */ `
        uniform float uA, uT; varying vec2 vP;
        ${NOISE}
        void main() {
          float r = length(vP), f = fbm(vP * 3.0 + vec2(0.0, uT * 0.05)), g = fbm(vP * 7.0 + 3.0);
          vec3 c = mix(vec3(0.20, 0.08, 0.36), vec3(0.55, 0.30, 0.86), smoothstep(0.3, 0.9, f));
          c += vec3(0.86, 0.45, 0.80) * 0.35 * smoothstep(0.62, 0.95, g);
          c *= 0.75 + 0.45 * (1.0 - r * r);
          vec2 cell = floor(vP * 22.0); float st = step(0.985, h21(cell)) * (1.0 - smoothstep(0.0, 0.18, length(fract(vP * 22.0) - 0.5)));
          c += vec3(1.0, 0.92, 0.85) * st * 0.9;
          gl_FragColor = vec4(min(c, vec3(1.0)) * uA, 1.0);   // display values
        }`,
      depthWrite: false, side: THREE.DoubleSide, fog: false,
    });
    // (one just above the mouth, filling it as seen from below; one at the top of the throat, for the last few frames inside it)
    this.portal = new THREE.Mesh(new THREE.CircleGeometry(1, 64), this.portalMat);
    this.portal.scale.setScalar(dk.r_hole * 1.04);
    this.portal.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), new THREE.Vector3(0, -1, 0));
    this.portal.position.set(HC.x, dk.ceil + 5, HC.z);
    this.portal.renderOrder = 11;
    this.portal.frustumCulled = false;
    this.portalTop = new THREE.Mesh(new THREE.CircleGeometry(1, 64), this.portalMat);
    this.portalTop.scale.setScalar(dk.r_hole * 1.1);
    this.portalTop.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), beam.clone().negate());
    this.portalTop.position.copy(HC).addScaledVector(beam, 170 / 0.39);
    this.portalTop.frustumCulled = false;
    // the throat: the well's lower walls, cloud streaked by our speed once we are in it
    this.throatMat = new THREE.ShaderMaterial({
      uniforms: {uA: {value: 0}, uT: {value: 0}},
      vertexShader: /* glsl */ `varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
      fragmentShader: /* glsl */ `
        uniform float uA, uT; varying vec2 vUv;
        ${NOISE}
        void main() {
          float f = fbm(vec2(vUv.x * 40.0, vUv.y * 1.6 - uT));          // stretched along the axis: speed
          vec3 c = mix(vec3(0.48, 0.44, 0.66), vec3(0.88, 0.82, 0.98), smoothstep(0.25, 0.85, f));
          float a = 0.9 * uA * smoothstep(0.0, 0.12, vUv.y) * (1.0 - smoothstep(0.8, 1.0, vUv.y)) * (0.55 + 0.45 * f);
          gl_FragColor = vec4(c, a);   // display values
        }`,
      transparent: true, depthWrite: false, side: THREE.BackSide, fog: false,
    });
    const TH = 170 / 0.39;
    this.throat = new THREE.Mesh(new THREE.CylinderGeometry(dk.r_hole, dk.r_hole * 1.05, TH, 96, 1, true), this.throatMat);
    this.throat.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), beam);
    this.throat.position.copy(HC).addScaledVector(beam, TH / 2);
    this.throat.renderOrder = 10;
    this.throat.frustumCulled = false;
    S.add(this.deck, this.portal, this.portalTop, this.throat);
    this.earthObjs.push(this.deck, this.portal, this.portalTop, this.throat);
    const puff = puffTex();
    for (const r of E.wisps) {
      const s = new THREE.Sprite(new THREE.SpriteMaterial({map: puff, color: lin('#D2CCEE'), transparent: true, depthWrite: false, fog: false}));
      s.position.set(r[0], r[1], r[2]);
      s.scale.setScalar(r[3] * 2.2);
      s.userData.a = r[4];
      s.renderOrder = 13;
      this.wisps.push(s);
      S.add(s);
      this.earthObjs.push(s);
    }

    // ================================================================ nebula (SkyWorld's scene, gu)
    const Sn = s1.scene, N = D.neb;
    this.nBead = new Bead(dot);
    Sn.add(this.nBead.group);
    this.skyObjs.push(this.nBead.group);
    for (let k = 0; k < 2; k++) {
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(6), 3));
      const l = new THREE.Line(g, new THREE.LineBasicMaterial({color: lin('#FFD27A'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false, fog: false}));
      l.frustumCulled = false;
      l.renderOrder = 29;
      this.nThreads.push(l);
      Sn.add(l);
      this.skyObjs.push(l);
    }
    const starT = radialTex(128, [[0, 'rgba(255,255,255,1)'], [0.12, 'rgba(255,255,255,0.8)'], [0.35, 'rgba(255,255,255,0.18)'], [1, 'rgba(255,255,255,0)']]);
    for (let k = 0; k < 2; k++) {
      const s = new THREE.Sprite(new THREE.SpriteMaterial({map: starT, color: lin('#FFD49A'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false, fog: false}));
      s.renderOrder = 36;
      this.stars.push(s);
      const m = new THREE.Mesh(new THREE.SphereGeometry(1, 20, 12), new THREE.MeshBasicMaterial({color: lin('#FFB45C'), depthTest: false, depthWrite: false, fog: false, transparent: true}));
      m.renderOrder = 37;
      this.smalls.push(m);
      for (let j = 0; j < N_TAIL; j++) {
        const tl = new THREE.Sprite(new THREE.SpriteMaterial({map: dot, color: lin(j < 4 ? '#FFD49A' : '#FF9E45'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false, fog: false}));
        tl.renderOrder = 35;
        this.tails[k].push(tl);
        Sn.add(tl);
        this.skyObjs.push(tl);
      }
      Sn.add(s, m);
      this.skyObjs.push(s, m);
    }
    // near stars streaking past along our motion (星拉成放射线): each a segment from the star to where it was a moment ago
    const ns = N.streak.length, sp = new Float32Array(ns * 6), se = new Float32Array(ns * 2), sb = new Float32Array(ns * 2), sc = new Float32Array(ns * 6);
    const pal = [lin('#EEEAFF'), lin('#B9C8FF'), lin('#E1C2FF'), lin('#FFDCB8')];
    N.streak.forEach((r, k) => {
      for (let e = 0; e < 2; e++) {
        sp.set([r[0], r[1], r[2]], (k * 2 + e) * 3);
        se[k * 2 + e] = e;
        sb[k * 2 + e] = r[3];
        const c = pal[r[4]];
        sc.set([c.r, c.g, c.b], (k * 2 + e) * 3);
      }
    });
    const sg = new THREE.BufferGeometry();
    sg.setAttribute('position', new THREE.BufferAttribute(sp, 3));
    sg.setAttribute('aEnd', new THREE.BufferAttribute(se, 1));
    sg.setAttribute('aB', new THREE.BufferAttribute(sb, 1));
    sg.setAttribute('color', new THREE.BufferAttribute(sc, 3));
    this.streakMat = new THREE.ShaderMaterial({
      uniforms: {uVel: {value: new THREE.Vector3()}, uTau: {value: 0.06}, uA: {value: 0}},
      vertexShader: /* glsl */ `
        attribute float aEnd; attribute float aB;
        uniform vec3 uVel; uniform float uTau;
        varying vec3 vC; varying float vI;
        void main() {
          vec3 p = position + uVel * uTau * aEnd;            // the trail end: where it was relative to us a moment ago
          vec4 mv = modelViewMatrix * vec4(p, 1.0);
          float d = length((modelViewMatrix * vec4(position, 1.0)).xyz);
          vI = aB * (1.0 - 0.85 * aEnd) * clamp(1.6 / (0.6 + d * d * 0.08), 0.0, 1.0) * step(0.02, -mv.z);
          vC = color;
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: /* glsl */ `
        uniform float uA; varying vec3 vC; varying float vI;
        void main() { gl_FragColor = vec4(vC * vI * uA, 1.0); }`,
      vertexColors: true, transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending, fog: false,
    });
    this.streaks = new THREE.LineSegments(sg, this.streakMat);
    this.streaks.frustumCulled = false;
    this.streaks.renderOrder = 2;
    Sn.add(this.streaks);
    this.skyObjs.push(this.streaks);
    // the duck's 「呆萌」 round eye seen from inside: a warm window (out of focus: only firelight gets through -- the fire low, sparks
    // drifting up, the lantern's flame upper right where the sprite's highlight is, mirrored), its black rim, and the dark of the
    // head around it (the nebula thins out toward the eye)
    const W_ = N.window, wr = v3(W_.r).normalize(), wu = v3(W_.u).normalize(), wn = new THREE.Vector3().crossVectors(wr, wu);
    const basis = new THREE.Matrix4().makeBasis(wr, wu, wn);
    this.winMat = new THREE.ShaderMaterial({
      uniforms: {uA: {value: 1}, uT: {value: 0}},
      vertexShader: /* glsl */ `varying vec2 vP; void main() { vP = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
      fragmentShader: /* glsl */ `
        uniform float uA, uT; varying vec2 vP;
        float disc(vec2 p, vec2 c, float r, float s) { return clamp((r - length(p - c)) / s + 0.5, 0.0, 1.0); }
        float rim(vec2 p, vec2 c, float r) { float d = length(p - c); return exp(-pow((d - r * 0.9) / (r * 0.1), 2.0)) * step(d, r); }
        float hh(float k) { return fract(sin(k * 91.7) * 43758.5453); }
        void main() {
          float re = length(vP);
          if (re > 1.12) discard;
          float fl = 1.0 + 0.05 * sin(uT * 17.0) + 0.04 * sin(uT * 29.0 + 1.3);       // the fire flickers
          vec3 base = vec3(34.0, 16.0, 13.0) / 255.0;
          float yb = clamp((-vP.y + 0.35) / 1.4, 0.0, 1.0);
          vec3 c = base + vec3(1.0, 0.46, 0.16) * 0.36 * yb * yb * fl;
          c += vec3(1.0, 0.63, 0.27) * 0.22 * fl * exp(-(vP.x * vP.x / 0.2 + (vP.y + 1.0) * (vP.y + 1.0) / 0.1));
          // out-of-focus fire: big overlapping discs, low
          c += vec3(1.0, 0.59, 0.23) * 0.10 * fl * (disc(vP, vec2(-0.3, -0.7), 0.3, 0.05) + disc(vP, vec2(0.1, -0.8), 0.36, 0.05) +
               disc(vP, vec2(0.42, -0.62), 0.24, 0.05) + disc(vP, vec2(-0.02, -0.52), 0.26, 0.05) + disc(vP, vec2(-0.55, -0.5), 0.2, 0.05));
          c += vec3(1.0, 0.70, 0.35) * 0.05 * (rim(vP, vec2(-0.3, -0.7), 0.3) + rim(vP, vec2(0.1, -0.8), 0.36));
          // sparks: small discs drifting up out of the fire
          for (int k = 0; k < 12; k++) {
            float fk = float(k), life = fract(uT * (0.35 + 0.25 * hh(fk)) + hh(fk + 7.0));
            vec2 sp = vec2(-0.6 + 1.2 * hh(fk + 3.0) + 0.06 * sin(uT * 3.0 + fk), -0.75 + 1.25 * life);
            c += vec3(1.0, 0.77, 0.43) * (0.12 + 0.18 * hh(fk + 5.0)) * (1.0 - life) * disc(vP, sp, 0.03 + 0.03 * hh(fk + 9.0), 0.012);
          }
          // the lantern flame, far and out of focus: a warm-white disc where the sprite's highlight sits (mirrored)
          c += vec3(1.0, 0.93, 0.81) * 1.05 * disc(vP, vec2(0.24, 0.5), 0.2, 0.03) + vec3(1.0, 0.86, 0.66) * 0.08 * rim(vP, vec2(0.24, 0.5), 0.2);
          c *= 0.72 + 0.28 * (1.0 - pow(clamp(re, 0.0, 1.0), 4.0));
          float inside = clamp((1.0 - re) * 60.0 + 0.5, 0.0, 1.0);
          vec3 col = mix(vec3(0.008, 0.004, 0.012), c, inside);
          gl_FragColor = vec4(min(col, vec3(1.0)) * uA, 1.0);   // display values
        }`,
      transparent: true, depthWrite: false, depthTest: false, side: THREE.DoubleSide, fog: false,
    });
    this.win = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.winMat);
    this.win.quaternion.setFromRotationMatrix(basis);
    this.win.scale.set(W_.ea, W_.eb, 1);
    this.win.position.copy(v3(W_.c));
    this.win.renderOrder = 21;
    this.win.frustumCulled = false;
    const haloMat = new THREE.ShaderMaterial({
      uniforms: {uA: {value: 1}},
      vertexShader: /* glsl */ `varying vec2 vP; void main() { vP = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
      fragmentShader: /* glsl */ `
        uniform float uA; varying vec2 vP;
        void main() {
          float re = length(vP) * 4.0;   // the plane is 4x the window
          float a = 1.0 - smoothstep(1.05, 3.2, re);
          gl_FragColor = vec4(0.005, 0.004, 0.012, clamp(a * 1.05, 0.0, 1.0) * uA);
        }`,
      transparent: true, depthWrite: false, depthTest: false, side: THREE.DoubleSide, fog: false,
    });
    this.halo = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), haloMat);
    this.halo.quaternion.setFromRotationMatrix(basis);
    this.halo.scale.set(W_.ea * 4, W_.eb * 4, 1);
    this.halo.position.copy(v3(W_.c)).addScaledVector(wn, -0.01);
    this.halo.renderOrder = 20;
    this.halo.frustumCulled = false;
    Sn.add(this.halo, this.win);
    this.skyObjs.push(this.halo, this.win);
    const puffN = puffTex(128, 7);
    for (const r of N.puffs) {
      const s = new THREE.Sprite(new THREE.SpriteMaterial({map: puffN, color: lin('#C9C1EC'), transparent: true, depthWrite: false, fog: false}));
      s.position.set(r[0], r[1], r[2]);
      s.scale.setScalar(r[3] * 2.4);
      s.userData.a = r[4];
      s.renderOrder = 15;
      this.puffs.push(s);
      Sn.add(s);
      this.skyObjs.push(s);
    }
    this.hideAll();
  }

  hideAll() {
    for (const o of this.earthObjs) o.visible = false;
    for (const o of this.skyObjs) o.visible = false;
  }

  /** every frame, before World draws: the return's objects only exist from 58.0 s (earth) / 60.6 s (nebula); its switches off */
  prep(t: number) {
    this.hideAll();
    const s8 = this.w.s8!, su = s8.surfMat.uniforms;
    s8.threadsOff = false;
    su.uDeck.value = 0;
    su.uBreach.value.w = 0;
    this.w.cloudMat.uniforms.uTint.value.set(1, 1, 1);
    void t;
  }

  /** 57.0 < t < 60.6: the camera row (world u, as scene.json's) */
  camRow(t: number): Row | null {
    const E = this.D.earth;
    if (t <= E.t0 || t >= this.tCut) return null;
    const i = clamp(Math.round((t - E.t0) * this.D.fps_samples), 0, E.cam.length - 1);
    return E.cam[i];
  }
  private eRow(t: number) {
    const E = this.D.earth;
    return clamp(Math.round((t - E.t0) * this.D.fps_samples), 0, E.cam.length - 1);
  }

  /** 58.0 <= t < 60.6, right before Seg8World draws: the bead, threads, crown, cloud base; the near plane; the pass (by the lens' side) */
  earthPost(t: number): 'air' | 'water' | undefined {
    const K = this.K, E = this.D.earth;
    if (t < K.T58 || t >= this.tCut) return undefined;
    const w = this.w, C = w.camera, s8 = w.s8!, su = s8.surfMat.uniforms, mu = E.mu;
    const i = this.eRow(t), b = E.bead[i], bp = new THREE.Vector3(b[0], b[1], b[2]);
    const air = C.position.y > 0;
    C.near = 0.3;
    C.updateProjectionMatrix();
    // ---- the bead: in its bubble until the breach (59.2), which tears the shell; 「莫贺延碛」 lights up
    const burst = sstep(K.TBR, K.TBR + 0.08, t);
    this.eBead.set(bp, b[3], 1 - burst, sstep(K.TBR, K.TBR + 0.15, t), burst);
    // ---- threads: from the bead along #02 / #07's directions -- under water up to the surface, then out into the sky
    s8.threadsOff = true;
    const far = 260;
    this.starW.forEach((dw, k) => {
      const da = this.starA[k], up = this.eThreads[k * 2], out = this.eThreads[k * 2 + 1];
      if (bp.y < 0) {
        const s = bp.clone().addScaledVector(dw, -bp.y / dw.y);
        up.set(bp, s, 0.006 / mu);
        out.set(s, s.clone().addScaledVector(da, far), (0.006 / mu) * (air ? 6 : 1));
      } else {
        up.mesh.visible = false;
        out.set(bp, bp.clone().addScaledVector(da, far), (0.006 / mu) * 6);
      }
    });
    // ---- the breach: a ring running out on the surface (seen from below, in the window), the crown's drops (seen once we are out)
    const tb = t - K.TBR, br = v3(E.breach);
    if (tb > -0.02 && tb < 0.45) su.uBreach.value.set(br.x, br.z, Math.max(0, tb), 1);
    const g = 9.81 / mu;
    this.drops.forEach((s, k) => {
      const a = (k / N_DROPS) * Math.PI * 2 + 0.3 * rnd(k, 1), r0 = (0.14 + 0.1 * rnd(k, 2)) / mu;
      const vu = (1.8 + 3.2 * rnd(k, 3)) / mu, vo = (0.6 + 1.6 * rnd(k, 4)) / mu, t0 = 0.012 * rnd(k, 5);
      const x = tb - t0;
      s.visible = x > 0 && x < 0.42;
      if (!s.visible) return;
      const ca = Math.cos(a), sa = Math.sin(a), rr = r0 + vo * x;
      s.position.set(br.x + ca * rr, vu * x - 0.5 * g * x * x, br.z + sa * rr);
      s.scale.setScalar((0.018 + 0.03 * rnd(k, 6)) / mu);
      (s.material as THREE.SpriteMaterial).opacity = 0.85 * (1 - sstep(0.25, 0.42, x));
    });
    // ---- the cloud base, the mouth, the throat, wisps (seen from 58.0 on; the window shows them too)
    this.deck.visible = this.portal.visible = this.portalTop.visible = true;
    this.deckMat.uniforms.uA.value = 1;
    this.portalMat.uniforms.uA.value = 1;
    this.portalMat.uniforms.uT.value = t;
    const dk = E.deck;
    su.uDeck.value = 1;
    su.uHC.value.set(dk.hc[0], dk.hc[1], dk.hc[2]);
    su.uRH.value = dk.r_hole;
    su.uRO.value = dk.r_out;
    const th = sstep(60.25, 60.45, t);
    this.throat.visible = th > 0.003;
    this.throatMat.uniforms.uA.value = th;
    this.throatMat.uniforms.uT.value = t * 6;
    const wa = sstep(60.3, 60.42, t);
    this.wisps.forEach((s) => {
      s.visible = wa > 0.003;
      (s.material as THREE.SpriteMaterial).opacity = wa * (s.userData.a as number);
    });
    // ---- 26–40 s's iris clouds (under the cloud base, round the dive's line) catch the mouth's light: lavender, a little thinner
    if (air) {
      w.cloudMat.uniforms.uTint.value.set(0.92, 0.78, 1.1);
      w.cloudMat.uniforms.uKindA.value.z = 0.7;
    }
    return air ? 'air' : 'water';
  }

  private nRow(t: number) {
    const N = this.D.neb;
    return clamp(Math.round((t - N.t0) * this.D.fps_samples), 0, N.cam.length - 1);
  }

  /** 60.6 <= t <= 62.2: SkyWorld's scene, set up for the return */
  skyFrame(t: number): FrameInfo {
    const s1 = this.s1, N = this.D.neb, K = this.K, Cm = s1.camera, S = s1.scene;
    const i = this.nRow(t), c = N.cam[i];
    Cm.position.set(c[0], c[1], c[2]);
    Cm.quaternion.set(c[3], c[4], c[5], c[6]).normalize();
    Cm.fov = c[7];
    Cm.near = 0.01;
    Cm.far = 6000;
    Cm.updateProjectionMatrix();
    Cm.updateMatrixWorld();
    const pr = s1.renderer.getPixelRatio();
    // ---- the galaxy as at the hit (F3 / F4's exposure), the cluster lit; everything of 6–26 s's own story off
    const fade = sstep(this.tCut, this.tCut + 0.12, t);
    s1.starMat.uniforms.uFade.value = fade;
    s1.starMat.uniforms.uPx.value = pr * (s1.H / 1080);
    s1.starMat.uniforms.uExp.value = 120;
    s1.starMat.uniforms.uMaxPx.value = 6;
    s1.gasMat.uniforms.uFade.value = fade;
    s1.gasMat.uniforms.uViewH.value = s1.H * pr;
    s1.gasMat.uniforms.uMaxPx.value = 90 * pr;
    s1.gasMat.uniforms.uExp.value = 0.006;
    s1.goldMat.uniforms.uFade.value = fade;
    s1.goldMat.uniforms.uViewH.value = s1.H * pr;
    s1.goldMat.uniforms.uMaxPx.value = 340 * pr;
    s1.goldMat.uniforms.uExp.value = 0.004;
    s1.clusterMat.opacity = 0.9;
    s1.clusterMat.size = 16 * pr * (s1.H / 1080);
    s1.dustMat.opacity = 0;
    for (const o of [s1.planet, s1.planetHalo, s1.ring, s1.dot, s1.qmark, s1.diamond, s1.wave07, s1.s02, s1.flash, s1.petals, s1.sky, s1.moon, s1.moonGlow, s1.crash]) o.visible = false;
    for (const g of [...s1.glyphs, ...s1.shards, ...s1.flyText, ...s1.trail, ...s1.trailG, ...s1.waves]) g.visible = false;
    (s1.s07.material as THREE.SpriteMaterial).opacity = 0;
    for (const f of s1.fly) (f.material as THREE.SpriteMaterial).opacity = 0;
    s1.cloudMat.opacity = 1;
    s1.cloudMat.transparent = false;
    s1.clouds.forEach((m) => (m.visible = true));
    s1.moonLight.intensity = 0.9;
    s1.moonLight.position.copy(Cm.position).add(new THREE.Vector3(0, 100, 0));
    s1.moonLight.target.position.copy(Cm.position);
    s1.moonLight.target.updateMatrixWorld();
    s1.hemi.intensity = 0.5;
    // ---- out of the cloud sea: wisps flung out past the frame
    const pa = 1 - sstep(60.95, 61.15, t);
    this.puffs.forEach((s) => {
      s.visible = pa > 0.003;
      (s.material as THREE.SpriteMaterial).opacity = pa * (s.userData.a as number);
    });
    // ---- near stars streaking past (their trails point back to where we fly to: 放射线)
    const i0 = this.nRow(t - 1 / 60), i1 = this.nRow(t + 1 / 60), dtv = Math.max(1e-3, (i1 - i0) / this.D.fps_samples);
    this.streakMat.uniforms.uVel.value.set((N.cam[i1][0] - N.cam[i0][0]) / dtv, (N.cam[i1][1] - N.cam[i0][1]) / dtv, (N.cam[i1][2] - N.cam[i0][2]) / dtv);
    this.streakMat.uniforms.uA.value = sstep(this.tCut + 0.02, this.tCut + 0.15, t) * (1 - sstep(61.85, 62.05, t));
    this.streaks.visible = true;
    // ---- the bead; #02 / #07 reeled in by the threads, shrinking to amber beads that hang on it
    const b = N.bead[i], bp = new THREE.Vector3(b[0], b[1], b[2]);
    const gone = sstep(62.08, 62.12, t);
    this.nBead.set(bp, b[3], 0, 1 - gone);
    this.nBead.group.visible = gone < 0.999;
    const cur = [N.s02[i], N.s07[i]], a0 = [K.R02a, K.R07a];
    cur.forEach((r, k) => {
      const p = new THREE.Vector3(r[0], r[1], r[2]), u = r[3];
      const st = this.stars[k], sm = this.smalls[k];
      const dist = p.distanceTo(Cm.position);
      st.visible = u < 0.999 && gone < 0.999;
      st.position.copy(p);
      st.scale.setScalar(Math.max(0.05, 0.75 * (1 - u)) + dist * 0.02 * (1 - u));
      (st.material as THREE.SpriteMaterial).opacity = 0.95;
      sm.visible = u > 0.6 && gone < 0.999;
      sm.position.copy(p);
      sm.scale.setScalar(N.r_small * (0.4 + 0.6 * sstep(0.6, 1.0, u)));
      const ln = this.nThreads[k], pos = ln.geometry.getAttribute('position') as THREE.BufferAttribute;
      pos.setXYZ(0, bp.x, bp.y, bp.z);
      pos.setXYZ(1, p.x, p.y, p.z);
      pos.needsUpdate = true;
      ln.visible = gone < 0.999;
      // the amber tail: where it was over the last ~0.3 s while reeled, thinning out
      const tail = this.tails[k];
      tail.forEach((tl, j) => {
        const tj = t - j * 0.012, ij = this.nRow(tj), rj = (k ? N.s07 : N.s02)[ij];
        tl.visible = t > a0[k] && tj > a0[k] && rj[3] < 0.999 && gone < 0.999;
        if (!tl.visible) return;
        const f = 1 - j / tail.length;
        tl.position.set(rj[0], rj[1], rj[2]);
        tl.scale.setScalar((0.11 * f + 0.015) * (0.6 + 0.4 * (1 - rj[3])));
        (tl.material as THREE.SpriteMaterial).opacity = 0.7 * f * f;
      });
    });
    // ---- the eye window and the dark around it
    this.win.visible = this.halo.visible = true;
    this.winMat.uniforms.uT.value = t;
    s1.renderer.render(S, Cm);
    s1.renderer.getContext().finish();
    const H = this.D.hud, hi = clamp(Math.round((t - H.t[0]) * 10), 0, H.t.length - 1);
    const fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(Cm.quaternion);
    return {alt: 0, pitch: (Math.asin(clamp(fwd.y, -1, 1)) * 180) / Math.PI, lens: Math.round(c[8]), birdDist: 0, ret: this.info(t, hi)};
  }

  info(t: number, hi?: number): RetInfo {
    const H = this.D.hud, k = hi ?? clamp(Math.round((t - H.t[0]) * 10), 0, H.t.length - 1);
    const neb = t >= this.tCut, under = !neb && H.alt[k] < 0;
    return {next: neb ? 'eye' : under ? 'surface' : 'mouth', d: H.d[k], unit: neb ? 'gu' : 'm', v: H.v[k], beadPx: H.bead_px[k], win: H.win[k]};
  }
}
