/**
 * Ch2 previz v7 · 40–58 s: F7 → 转身 → 压弯回弹 → 顶点（一弧掠月）→ 俯冲 → 入水（半水半天）→ 莲根殿堂 → 显影 → 读 → 牵丝.
 * Driven by the m8 rows that previz_export.py appends to scene.json (seg8 / keys8 / model8).  The custom shaders
 * work in display space with sketch8's palette (the composition strip in ch2_F8_layout.svg), so stills can be
 * checked against it.  26–40 s is untouched: reset() puts every shared object back before World draws t < 40.
 */
import * as THREE from 'three';
import type {FrameInfo, World} from './world';

const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const sstep = (a: number, b: number, x: number) => {
  const t = clamp((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};
const lin = (hex: string) => new THREE.Color(hex);
/** display-space colour (custom shaders write straight to the canvas, like sketch8's arrays) */
const dv = (hex: string) => {
  const n = parseInt(hex.slice(1), 16);
  return new THREE.Vector3(((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255);
};
const v3 = (a: number[], o = 0) => new THREE.Vector3(a[o], a[o + 1], a[o + 2]);
const rnd = (k: number, s: number) => {
  const x = Math.sin(k * 127.1 + s * 311.7) * 43758.5453;
  return x - Math.floor(x);
};
/** flat disc in y = 0 facing up: rings r0 .. r1 spaced geometrically, so the cells stay small next to its centre (v7: the
 *  air-pass water follows the camera on this; the old single 9000 u quad, seen from just above the surface, lost every
 *  pad to depth-interpolation error on some frames — 49.13 / 49.23 s in the v6 video, more often on the v7 approach) */
function polarDisc(r0: number, r1: number, nr: number, na: number) {
  const pos = [0, 0, 0], idx: number[] = [], q = Math.pow(r1 / r0, 1 / (nr - 1));
  for (let i = 0; i < nr; i++)
    for (let j = 0; j < na; j++) {
      const r = r0 * Math.pow(q, i), a = (j / na) * 2 * Math.PI;
      pos.push(r * Math.cos(a), 0, r * Math.sin(a));
    }
  for (let j = 0; j < na; j++) idx.push(0, 1 + ((j + 1) % na), 1 + j);
  for (let i = 0; i < nr - 1; i++)
    for (let j = 0; j < na; j++) {
      const a = 1 + i * na + j, b = 1 + i * na + ((j + 1) % na), c = a + na, d = b + na;
      idx.push(a, b, c, b, d, c);
    }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  return g;
}

const RHO = 0.48; // dome-port radius (m): the waterline crosses the lens while |camera y| < RHO
const AIR_MIN = 0.12; // u: lowest air-pass camera (the pads float 0.1 u above the water)
const UW_MAX = -0.08; // u: highest water-pass camera
const FOG_UW = 0.045; // FogExp2 density under water (1/e at ~8 m, sketch8 fades objects with exp(-d / 8 m))

/** r29 · the silver silk (page links) from 「玄奘」's 藕, as F8r draws it (reveal25.py): [leaf (F7's names), the one that flashes].
 *  707 莫贺延碛, 296 伊吾, 311 瓜州; 57 玉门关 has had no stem or 藕 in the hall since r25 moved it off the entry point */
const SILK_LINKS: [number, boolean][] = [[707, true], [296, false], [311, false]];
/** the flash runs from 玄奘's end to 莫贺延碛's in 52.8–53.1 s, eased in so that it is a fifth of the way at 52.9 s (F8r) */
const SILK_T0 = 52.8, SILK_D = 0.3, SILK_P = Math.log(0.2) / Math.log(1 / 3);
/** brightness: every link dim all along (§6.4 丝一直都在); the one to 莫贺延碛 lit from the flash on (F8b) */
const SILK_DIM = 0.1, SILK_LIT = 0.45;
const SILK_VS = /* glsl */ `
  varying float vS; varying vec3 vW;
  void main() {
    vS = uv.x;
    vec4 w = modelMatrix * vec4(position, 1.0);
    vW = w.xyz;
    gl_Position = projectionMatrix * viewMatrix * w;
  }`;
const SILK_FS = /* glsl */ `
  uniform vec3 uCol; uniform float uBase, uHead, uFlash, uMu;
  varying float vS; varying vec3 vW;
  void main() {
    float d = vS - uHead;
    float glow = uBase + uFlash * (1.8 * exp(-d * d / 0.0009) + (d < 0.0 ? 0.5 * exp(d / 0.12) : 0.0));
    gl_FragColor = vec4(uCol * glow * exp(-length(vW - cameraPosition) * uMu / 8.0), 1.0);
  }`;

const VERT = /* glsl */ `
  varying vec3 vW;
  void main() {
  #ifdef USE_INSTANCING
    vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0);
  #else
    vec4 w = modelMatrix * vec4(position, 1.0);
  #endif
    vW = w.xyz;
    gl_Position = projectionMatrix * viewMatrix * w;
  }`;
// the water body seen from inside (sketch8: darker looking down) — what everything under water fades into
const BODY = /* glsl */ `
  uniform vec3 uWat, uWatD; uniform float uMu;
  vec3 waterBody(vec3 D) { return mix(uWatD, uWat, clamp(D.y * 0.5 + 0.5, 0.0, 1.0)); }
  float angd(vec3 a, vec3 b) { return degrees(acos(clamp(dot(a, b), -1.0, 1.0))); }`;

export class Seg8World {
  w: World;
  t0: number;
  off: number; // global sample index of seg8 row 0
  mu: number;
  lw: THREE.Vector3;
  lax: THREE.Vector3; // v7: 「玄奘」 leaf tilt axis (perpendicular to the launch direction)
  moon: THREE.Vector3;
  moonUW: THREE.Vector3;
  moonRefl: THREE.Vector3;
  active = false;
  dome: THREE.Mesh;
  domeMat: THREE.ShaderMaterial;
  water8: THREE.Mesh;
  waterMat: THREE.ShaderMaterial;
  uw = new THREE.Group();
  floorMat: THREE.ShaderMaterial;
  surfMat: THREE.ShaderMaterial;
  silMat: THREE.ShaderMaterial;
  faceMat: THREE.ShaderMaterial;
  shaftMat: THREE.ShaderMaterial;
  xzSil: THREE.Mesh;
  stem: THREE.Mesh;
  trail: THREE.Mesh;
  fish = new THREE.Group();
  bubbles: THREE.Sprite[] = [];
  silt: THREE.Sprite[] = [];
  lantSprites: THREE.Sprite[] = [];
  lantern = new THREE.Group();
  lantLight: THREE.PointLight;
  threads: THREE.Mesh[] = [];
  /** r28: the return (world28.ts) draws its own threads from the answer bead from 58.0 s on */
  threadsOff = false;
  /** r29: the silver silk (SILK_LINKS), set by Ch2Previz `silk` (the animatic turns it on). Built on first use, so with it off the
   *  scene -- its object ids, and with them the draw order -- is exactly as before */
  silk = false;
  silkObjs: {group: THREE.Group; mats: THREE.ShaderMaterial[]; curves: THREE.CatmullRomCurve3[]; hot: boolean[]; head: THREE.Sprite} | null = null;
  airOnly: THREE.Object3D[] = [];
  padM0: Float32Array; // the pads' instance matrices as 26–40 s draws them
  padLayer: Uint8Array; // per pad: layer that keeps the draw order (a later pad stays above every earlier pad it overlaps)
  padLayered = false;
  lightAir: {key: THREE.Color; keyI: number; sky: THREE.Color; ground: THREE.Color; hemiI: number};
  gold = lin('#FFC46B');

  constructor(w: World) {
    this.w = w;
    const D = w.D, S8 = D.seg8!, ST = D.stand!;
    const S = w.scene, mu = D.m_per_u;
    this.t0 = S8.t0;
    this.off = D.cam.length - S8.leaf.length;
    this.mu = mu;
    this.lw = v3(S8.lw).normalize();
    this.lax = v3(S8.leaf_ax ?? S8.lw).normalize();
    const sw = v3(S8.sw).normalize();
    this.moon = v3(S8.moon).normalize();
    this.moonUW = v3(S8.moon_uw).normalize();
    this.moonRefl = new THREE.Vector3(this.moon.x, -this.moon.y, this.moon.z);
    const TW = v3(D.T_W);
    const WAT = dv('#0E3644'), WATD = dv('#08202B');
    // #02 / #07: directions seen from under water (export), and the same two stars in the open sky (refracted back out)
    const starUW = S8.stars.map((s) => v3(s).normalize());
    const starAir = starUW.map((d) => {
      const h = Math.hypot(d.x, d.z), e = Math.acos(clamp(S8.neff * h, -1, 1)); // cos(el_air) = n cos(el_uw)
      return new THREE.Vector3((d.x / h) * Math.cos(e), Math.sin(e), (d.z / h) * Math.cos(e));
    });
    this.lightAir = {key: w.key.color.clone(), keyI: w.key.intensity, sky: w.hemi.color.clone(), ground: w.hemi.groundColor.clone(), hemiI: w.hemi.intensity};

    // ---- sky / water dome (follows the camera, always behind everything)
    this.domeMat = new THREE.ShaderMaterial({
      uniforms: {
        uMode: {value: 0}, uMoon: {value: this.moon}, uMoonD: {value: S8.moon_d}, uStarA: {value: 0},
        uStar0: {value: starAir[0]}, uStar1: {value: starAir[1]},
        uSkyH: {value: dv('#2A3868')}, uSkyT: {value: dv('#050817')}, uGlow: {value: dv('#9FB4E8')}, uMoonC: {value: dv('#EEF3FF')},
        uGold: {value: dv('#FFD27A')}, uWat: {value: WAT}, uWatD: {value: WATD}, uMu: {value: mu},
      },
      vertexShader: /* glsl */ `
        varying vec3 vDir;
        void main() {
          vDir = position;
          vec4 p = projectionMatrix * viewMatrix * vec4(cameraPosition + position * 50.0, 1.0);
          p.z = p.w * 0.99999;
          gl_Position = p;
        }`,
      fragmentShader: /* glsl */ `
        uniform float uMode, uMoonD, uStarA; uniform vec3 uMoon, uStar0, uStar1, uSkyH, uSkyT, uGlow, uMoonC, uGold;
        ${BODY}
        varying vec3 vDir;
        void main() {
          vec3 D = normalize(vDir);
          vec3 col;
          if (uMode < 0.5) {
            float el = degrees(asin(clamp(D.y, -1.0, 1.0)));
            col = mix(uSkyH, uSkyT, pow(clamp(el / 60.0, 0.0, 1.0), 0.6));
            float m = angd(D, uMoon);
            col += uGlow * 0.32 * (exp(-m / 6.0) + 0.25 * exp(-m / 25.0)) * step(-1.0, el);
            float s0 = angd(D, uStar0), s1 = angd(D, uStar1);
            col += uGold * uStarA * (exp(-s0 / 0.3) + exp(-s1 / 0.3) + 0.3 * (exp(-s0 / 1.8) + exp(-s1 / 1.8)));
            col = mix(col, uMoonC, 1.0 - smoothstep(uMoonD * 0.5 - 0.05, uMoonD * 0.5 + 0.05, m));
          } else col = waterBody(D);
          gl_FragColor = vec4(min(col, vec3(1.0)), 1.0);
        }`,
      side: THREE.BackSide,
      depthTest: false,
      depthWrite: false,
    });
    this.dome = new THREE.Mesh(new THREE.SphereGeometry(1, 64, 32), this.domeMat);
    this.dome.frustumCulled = false;
    this.dome.renderOrder = -10;
    this.dome.visible = false;
    S.add(this.dome);

    // ---- the pond from above: near / far colour, moon glitter column + reflection (sketch8)
    this.waterMat = new THREE.ShaderMaterial({
      uniforms: {
        uMoon: {value: this.moon}, uMix: {value: 0}, uElM: {value: (Math.asin(this.moon.y) * 180) / Math.PI},
        uC0: {value: dv('#081F28')}, uCN: {value: dv('#0A2630')}, uCF: {value: dv('#123A48')}, uMoonC: {value: dv('#EEF3FF')}, uMu: {value: mu},
      },
      vertexShader: VERT,
      fragmentShader: /* glsl */ `
        uniform vec3 uMoon, uC0, uCN, uCF, uMoonC; uniform float uMix, uElM, uMu;
        varying vec3 vW;
        void main() {
          vec3 R = vW - cameraPosition; float L = max(length(R), 1e-6); vec3 D = R / L;
          float el = degrees(asin(clamp(D.y, -1.0, 1.0)));
          vec3 wc = mix(uCN, uCF, clamp(log(1.0 + L * uMu) / log(81.0), 0.0, 1.0));
          float refl = degrees(acos(clamp(dot(vec3(D.x, -D.y, D.z), uMoon), -1.0, 1.0)));
          vec2 hm = normalize(uMoon.xz), hd = D.xz / max(length(D.xz), 1e-6);
          float q = degrees(acos(clamp(dot(hm, hd), -1.0, 1.0))) / 2.2;
          float g = exp(-q * q) * clamp(1.3 - abs(el + uElM) / 18.0, 0.0, 1.0) * 0.55 + 0.9 * exp(-refl / 2.0);
          gl_FragColor = vec4(min(mix(uC0, wc + uMoonC * g * 0.6, uMix), vec3(1.0)), 1.0);
        }`,
    });
    this.water8 = new THREE.Mesh(polarDisc(0.05, 9000, 90, 128), this.waterMat); // follows the camera (frame)
    this.water8.visible = false;
    S.add(this.water8);

    // ================================================================ under water (water pass only)
    // mud floor = the terrain mesh again, with sketch8's ripples, the moon-shaft pools and the lantern's warm pool
    const fg = new THREE.BufferGeometry();
    fg.setAttribute('position', w.terrainGeo.getAttribute('position'));
    fg.setIndex(w.terrainGeo.getIndex());
    const floorY = ST.base;
    const pools = S8.shafts.map((r) => {
      const top = v3(r, 0), end = v3(r, 3), L = end.clone().sub(top).normalize(); // light travels top -> end
      const p = end.clone().addScaledVector(L, (end.y - floorY) / Math.max(-L.y, 1e-3));
      return new THREE.Vector4(p.x, p.z, r[6], r[7]);
    });
    this.floorMat = new THREE.ShaderMaterial({
      uniforms: {
        uMud: {value: dv('#5B4C42')}, uWat: {value: WAT}, uWatD: {value: WATD}, uMu: {value: mu},
        uTW: {value: TW}, uSw: {value: sw}, uLw: {value: this.lw}, uSh: {value: pools}, uShC: {value: dv('#AAC3F0')},
        uLant: {value: new THREE.Vector4()}, uLantC: {value: dv('#FFB86B')},
      },
      vertexShader: VERT,
      fragmentShader: /* glsl */ `
        uniform vec3 uMud, uTW, uSw, uLw, uShC, uLantC; uniform vec4 uSh[4]; uniform vec4 uLant;
        ${BODY}
        varying vec3 vW;
        void main() {
          vec3 R = vW - cameraPosition; float L = max(length(R), 1e-6); vec3 D = R / L;
          vec3 P = (vW - uTW) * uMu; float ms = dot(P, uSw), ml = dot(P, uLw);
          vec3 col = uMud * (0.86 + 0.14 * (0.5 + 0.5 * sin(ms * 7.0 + 1.3 * sin(ml * 1.7))));
          for (int k = 0; k < 4; k++) {
            vec2 d = (vW.xz - uSh[k].xy) / (uSh[k].z * 1.4);
            col += uShC * uSh[k].w * 1.6 * exp(-dot(d, d));
          }
          col += uLantC * uLant.w * 0.5 * exp(-length(vW - uLant.xyz) * uMu / 1.3);
          gl_FragColor = vec4(min(mix(waterBody(D), col, exp(-L * uMu / 6.5)), vec3(1.0)), 1.0);
        }`,
    });
    this.uw.add(new THREE.Mesh(fg, this.floorMat));

    // the surface from below: Snell window (sky squeezed by n = 1.2, moon, #02 / #07, rim) inside 56.4°, total reflection outside
    this.surfMat = new THREE.ShaderMaterial({
      uniforms: {
        uMoonUW: {value: this.moonUW}, uStar0: {value: starUW[0]}, uStar1: {value: starUW[1]}, uStarA: {value: 1},
        uSnell: {value: S8.snell}, uNeff: {value: S8.neff}, uMoonD: {value: S8.moon_d},
        uSkyH: {value: dv('#2A3868')}, uSkyT: {value: dv('#050817')}, uGlow: {value: dv('#9FB4E8')}, uRim: {value: dv('#5C7AB0')},
        uTir: {value: dv('#103E4C')}, uMoonC: {value: dv('#EEF3FF')}, uGold: {value: dv('#FFD27A')},
        uWat: {value: WAT}, uWatD: {value: WATD}, uMu: {value: mu},
        // r28: the cloud base and its well mouth over the pond, seen through the window (world28.ts turns it on from 58.0 s)
        uDeck: {value: 0}, uHC: {value: new THREE.Vector3()}, uRH: {value: 1}, uRO: {value: 2}, uDeckC: {value: dv('#5E6390')},
        uDeckG: {value: dv('#3C8C98')}, uMouthC: {value: dv('#8A55D0')},
        // r28: the ring the answer bead throws when it breaks the surface (x, z, seconds since the breach, on)
        uBreach: {value: new THREE.Vector4()},
      },
      vertexShader: VERT,
      fragmentShader: /* glsl */ `
        uniform vec3 uMoonUW, uStar0, uStar1, uSkyH, uSkyT, uGlow, uRim, uTir, uMoonC, uGold;
        uniform float uStarA, uSnell, uNeff, uMoonD;
        uniform float uDeck, uRH, uRO; uniform vec3 uHC, uDeckC, uDeckG, uMouthC; uniform vec4 uBreach;
        ${BODY}
        varying vec3 vW;
        void main() {
          vec3 R = vW - cameraPosition; float L = max(length(R), 1e-6); vec3 D = R / L;
          float th = degrees(acos(clamp(D.y, -1.0, 1.0)));
          float win = 1.0 - smoothstep(uSnell - 0.3, uSnell + 0.3, th);
          float m = angd(D, uMoonUW);
          vec3 surf = uTir;
          if (win > 0.0) {
            float elA = 90.0 - degrees(asin(clamp(uNeff * sin(radians(th)), 0.0, 1.0)));
            vec3 sky = mix(uSkyH, uSkyT, pow(clamp(elA / 60.0, 0.0, 1.0), 0.6)) * 1.5;
            sky += uGlow * (0.55 * exp(-m / 7.0) + 0.18 * exp(-m / 22.0));
            float s0 = angd(D, uStar0), s1 = angd(D, uStar1);
            sky += uGold * uStarA * (exp(-s0 / 0.5) + exp(-s1 / 0.5) + 0.3 * (exp(-s0 / 2.5) + exp(-s1 / 2.5)));
            if (uDeck > 0.0) {
              // refract out (n = uNeff), carry the ray from this point of the surface up to the cloud base
              float sa = clamp(uNeff * sin(radians(th)), 0.0, 0.9999);
              vec2 hz = D.xz / max(length(D.xz), 1e-6);
              vec3 A = vec3(hz.x * sa, sqrt(1.0 - sa * sa), hz.y * sa);
              vec3 P = vec3(vW.x, 0.0, vW.z) + A * ((uHC.y - 0.0) / max(A.y, 1e-3));
              float rr = length(P.xz - uHC.xz);
              float deck = (1.0 - smoothstep(uRO * 0.8, uRO, rr)) * smoothstep(uRH * 0.97, uRH * 1.03, rr);
              float gl = exp(-pow(length(P.xz) / (uRO * 0.55), 2.0));
              vec3 dc = uDeckC * (0.55 + 0.45 * gl) + uDeckG * 0.6 * gl;
              float mouth = 1.0 - smoothstep(uRH * 0.97, uRH * 1.03, rr);
              vec3 mc = uMouthC * (0.7 + 0.5 * (1.0 - rr / uRH));
              sky = mix(sky, dc, deck * uDeck);
              sky = mix(sky, mc, mouth * uDeck);
            }
            float q = (uSnell - th) / 2.2;
            sky += uRim * 0.9 * exp(-q * q);
            surf = mix(uTir, sky, win);
          }
          if (uBreach.w > 0.0) {
            float rb = length(vW.xz - uBreach.xy), R = (0.25 + 3.2 * uBreach.z) / uMu, wd = (0.08 + 0.6 * uBreach.z) / uMu;
            float ring = exp(-pow((rb - R) / wd, 2.0)) * (1.0 - smoothstep(0.1, 0.45, uBreach.z));
            float core = exp(-pow(rb / (0.3 / uMu), 2.0)) * (1.0 - smoothstep(0.0, 0.2, uBreach.z));
            surf += vec3(0.85, 0.95, 1.0) * (0.65 * ring + 0.45 * core);
          }
          vec3 col = mix(waterBody(D), surf, exp(-L * uMu / 9.0));
          col = mix(col, uMoonC, win * (1.0 - smoothstep(uMoonD * 0.42 - 0.06, uMoonD * 0.42 + 0.06, m)));
          gl_FragColor = vec4(min(col, vec3(1.0)), 1.0);
        }`,
      side: THREE.DoubleSide,
    });
    this.uw.add(new THREE.Mesh(new THREE.PlaneGeometry(6000, 6000).rotateX(Math.PI / 2), this.surfMat));

    // pads seen from below: dark discs just under the surface; 「玄奘」 stands 1.05 m up, so it shows refracted in the window
    this.silMat = new THREE.ShaderMaterial({
      uniforms: {uSil: {value: dv('#061416')}, uWat: {value: WAT}, uWatD: {value: WATD}, uMu: {value: mu}},
      vertexShader: VERT,
      fragmentShader: /* glsl */ `
        uniform vec3 uSil;
        ${BODY}
        varying vec3 vW;
        void main() {
          vec3 R = vW - cameraPosition; float L = max(length(R), 1e-6);
          gl_FragColor = vec4(mix(waterBody(R / L), uSil, exp(-L * uMu / 9.0)), 1.0);
        }`,
      side: THREE.DoubleSide,
      polygonOffset: true,
      polygonOffsetFactor: -2,
      polygonOffsetUnits: -4,
    });
    const Lv = D.leaves, nL = Lv.x.length;
    const disc = new THREE.CircleGeometry(1, 24).rotateX(Math.PI / 2);
    const sil = new THREE.InstancedMesh(disc, this.silMat, nL);
    const m4 = new THREE.Matrix4();
    for (let i = 0; i < nL; i++) {
      const rr = Lv.dT[i] < 0.5 ? 1e-4 : Lv.r[i];
      m4.makeScale(rr, 1, rr).setPosition(Lv.x[i], -0.03, Lv.z[i]);
      sil.setMatrixAt(i, m4);
    }
    this.uw.add(sil);
    this.xzSil = new THREE.Mesh(disc, this.silMat);
    this.uw.add(this.xzSil);

    // the hall's pillars (other stems) and the other 藕 lying on the mud
    const up = new THREE.Vector3(0, 1, 0), q = new THREE.Quaternion(), pa = new THREE.Vector3(), pb = new THREE.Vector3();
    const place = (A: THREE.Vector3, B: THREE.Vector3, r: number) => {
      const d = B.clone().sub(A), len = d.length();
      q.setFromUnitVectors(up, d.normalize());
      return new THREE.Matrix4().compose(A.clone().add(B).multiplyScalar(0.5), q, new THREE.Vector3(r, len, r));
    };
    const stems = new THREE.InstancedMesh(
      new THREE.CylinderGeometry(1, 1, 1, 7, 1, true),
      new THREE.MeshLambertMaterial({color: lin('#1A3E3A'), emissive: lin('#081816')}),
      S8.stems.length,
    );
    S8.stems.forEach((r, k) => stems.setMatrixAt(k, place(pa.set(r[0], r[1], r[2]), pb.set(r[3], r[4], r[5]), 0.035 / mu)));
    const roots = new THREE.InstancedMesh(
      new THREE.CylinderGeometry(1, 1, 1, 14, 1, false),
      new THREE.MeshLambertMaterial({color: lin('#7A6652'), emissive: lin('#1E1710')}),
      S8.roots.length,
    );
    S8.roots.forEach((r, k) => roots.setMatrixAt(k, place(pa.set(r[0], r[1], r[2]), pb.set(r[3], r[4], r[5]), r[6])));
    this.uw.add(stems, roots);

    // 「玄奘」's 藕 + its cut face (= the table of contents: centre, 8 chapter holes, gold rim for the sources)
    const FACE = v3(S8.face), FN = v3(S8.face_n).normalize(), FR = S8.face_r;
    const root = new THREE.Mesh(
      new THREE.CylinderGeometry(FR, FR, S8.root_len, 36, 1, false),
      new THREE.MeshLambertMaterial({color: lin('#8C7660'), emissive: lin('#241B12')}),
    );
    root.quaternion.setFromUnitVectors(up, FN.clone().negate());
    root.position.copy(FACE).addScaledVector(FN, -S8.root_len / 2);
    this.faceMat = new THREE.ShaderMaterial({
      uniforms: {
        uR: {value: FR}, uLB: {value: 0}, uLC: {value: 0}, uLH: {value: 0}, uLR: {value: 0},
        uDark: {value: dv('#6E5A46')}, uLight: {value: dv('#F2D59A')}, uGold: {value: dv('#FFD27A')},
        uLant: {value: new THREE.Vector4()}, uLantC: {value: dv('#FFB86B')}, uWat: {value: WAT}, uWatD: {value: WATD}, uMu: {value: mu},
      },
      vertexShader: /* glsl */ `
        varying vec2 vP; varying vec3 vW;
        void main() {
          vP = position.xy;
          vec4 w = modelMatrix * vec4(position, 1.0);
          vW = w.xyz;
          gl_Position = projectionMatrix * viewMatrix * w;
        }`,
      fragmentShader: /* glsl */ `
        uniform float uR, uLB, uLC, uLH, uLR; uniform vec3 uDark, uLight, uGold, uLantC; uniform vec4 uLant;
        ${BODY}
        varying vec2 vP; varying vec3 vW;
        void main() {
          float r = length(vP) / uR;
          vec3 col = mix(uDark, uLight, uLB);
          float seg = 6.2831853 / 8.0;
          float k = floor(atan(vP.y, vP.x) / seg + 0.5);
          vec2 hc = 0.62 * uR * vec2(cos(k * seg), sin(k * seg));
          float hole = 1.0 - smoothstep(0.105, 0.125, length(vP - hc) / uR);
          float x2 = 1.0 - step(0.5, abs(mod(k + 8.0, 8.0) - 2.0));       // hole #3 = 西行
          vec3 hcol = mix(vec3(1.0, 0.839, 0.549), vec3(1.0, 0.925, 0.667), x2);
          col = mix(col, hcol, hole * mix((60.0 + 195.0 * uLH) / 255.0, (90.0 + 165.0 * uLH) / 255.0, x2));
          col = mix(col, vec3(1.0, 0.886, 0.627), (1.0 - smoothstep(0.2, 0.22, r)) * (70.0 + 185.0 * uLC) / 255.0);
          col = mix(col, uGold, smoothstep(0.9, 0.93, r) * (90.0 + 160.0 * uLR) / 255.0);
          col += uLantC * uLant.w * 0.35 * exp(-length(vW - uLant.xyz) * uMu / 1.5);
          vec3 R = vW - cameraPosition; float L = max(length(R), 1e-6);
          gl_FragColor = vec4(min(mix(waterBody(R / L), col, exp(-L * uMu / 8.0)), vec3(1.0)), 1.0);
        }`,
      polygonOffset: true,
      polygonOffsetFactor: -1,
      polygonOffsetUnits: -2,
    });
    const face = new THREE.Mesh(new THREE.CircleGeometry(FR, 72), this.faceMat);
    face.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), FN);
    face.position.copy(FACE).addScaledVector(FN, 0.012);
    this.uw.add(root, face);

    // moon shafts through the leaf gaps: soft quads that turn about their own axis to face the camera
    const nS = S8.shafts.length;
    const sp = new Float32Array(nS * 12), sT = new Float32Array(nS * 12), sE = new Float32Array(nS * 12);
    const sUV = new Float32Array(nS * 8), sWA = new Float32Array(nS * 8), sIdx: number[] = [];
    S8.shafts.forEach((r, k) => {
      const uv = [[-1, 0], [1, 0], [1, 1], [-1, 1]];
      uv.forEach(([x, y], j) => {
        const n = k * 4 + j;
        for (let c = 0; c < 3; c++) {
          sT[n * 3 + c] = r[c];
          sE[n * 3 + c] = r[3 + c];
          sp[n * 3 + c] = y ? r[3 + c] : r[c];
        }
        sUV[n * 2] = x;
        sUV[n * 2 + 1] = y;
        sWA[n * 2] = r[6];
        sWA[n * 2 + 1] = r[7];
      });
      sIdx.push(k * 4, k * 4 + 1, k * 4 + 2, k * 4, k * 4 + 2, k * 4 + 3);
    });
    const sg = new THREE.BufferGeometry();
    sg.setAttribute('position', new THREE.BufferAttribute(sp, 3));
    sg.setAttribute('aTop', new THREE.BufferAttribute(sT, 3));
    sg.setAttribute('aEnd', new THREE.BufferAttribute(sE, 3));
    sg.setAttribute('aUV', new THREE.BufferAttribute(sUV, 2));
    sg.setAttribute('aWA', new THREE.BufferAttribute(sWA, 2));
    sg.setIndex(sIdx);
    this.shaftMat = new THREE.ShaderMaterial({
      uniforms: {uC: {value: dv('#AAC3F0')}, uK: {value: 1.15}, uMu: {value: mu}},
      vertexShader: /* glsl */ `
        attribute vec3 aTop, aEnd; attribute vec2 aUV, aWA;
        varying vec2 vUV; varying float vA; varying float vL;
        void main() {
          vec3 P = mix(aTop, aEnd, aUV.y);
          vec3 side = normalize(cross(normalize(aEnd - aTop), cameraPosition - P));
          P += side * aWA.x * aUV.x;
          vUV = aUV; vA = aWA.y;
          vec4 mv = viewMatrix * vec4(P, 1.0);
          vL = length(mv.xyz);
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: /* glsl */ `
        uniform vec3 uC; uniform float uK, uMu;
        varying vec2 vUV; varying float vA; varying float vL;
        void main() {
          float a = vA * uK * pow(1.0 - abs(vUV.x), 1.5) * smoothstep(0.0, 0.1, vUV.y) * (1.0 - smoothstep(0.88, 1.0, vUV.y));
          gl_FragColor = vec4(uC * a * exp(-vL * uMu / 11.0), 1.0);
        }`,
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      side: THREE.DoubleSide,
    });
    const shafts = new THREE.Mesh(sg, this.shaftMat);
    shafts.frustumCulled = false;
    shafts.renderOrder = 5;
    this.uw.add(shafts);

    // 马灯 (the LLM): warm sprite + glow + a point light that only exists under water
    for (const [c, s, o] of [['#FFE2A8', 0.42, 1], ['#FFB86B', 2.4, 0.5]] as const) {
      const sp2 = new THREE.Sprite(new THREE.SpriteMaterial({map: w.dotTex, color: lin(c), opacity: o, blending: THREE.AdditiveBlending, depthWrite: false, fog: false}));
      sp2.scale.setScalar(s);
      sp2.userData.o = o;
      this.lantSprites.push(sp2);
      this.lantern.add(sp2);
    }
    this.lantLight = new THREE.PointLight(lin('#FFB86B'), 0, 16, 2);
    this.lantern.add(this.lantLight);
    this.uw.add(this.lantern);

    // silt kicked off the face by the fish's tail (52.45–53.4), bubbles from the entry, 牵丝 threads
    for (let k = 0; k < 18; k++) {
      const s = new THREE.Sprite(new THREE.SpriteMaterial({map: w.dotTex, color: lin('#6B5A4A'), transparent: true, depthWrite: false}));
      s.visible = false;
      this.silt.push(s);
      this.uw.add(s);
    }
    for (let k = 0; k < 40; k++) {
      const s = new THREE.Sprite(new THREE.SpriteMaterial({map: w.dotTex, color: lin('#CFF6FF'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false}));
      s.visible = false;
      this.bubbles.push(s);
      this.uw.add(s);
    }
    const thMat = new THREE.MeshBasicMaterial({color: lin('#FFD27A'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false});
    for (let k = 0; k < S8.threads.length; k++) {
      const m = new THREE.Mesh(new THREE.CylinderGeometry(1, 1, 1, 6, 1, true), thMat);
      m.visible = false;
      this.threads.push(m);
      this.uw.add(m);
    }
    this.uw.visible = false;
    S.add(this.uw);

    // ---- 「玄奘」's stem (rebuilt every frame: bends with the leaf), the gold trail, the fish
    this.stem = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshLambertMaterial({color: lin('#3F8E80'), emissive: lin('#0E2A26')}));
    this.stem.visible = false;
    this.trail = new THREE.Mesh(
      new THREE.BufferGeometry(),
      new THREE.MeshBasicMaterial({vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false}),
    );
    this.trail.visible = false;
    this.trail.frustumCulled = false;
    S.add(this.stem, this.trail);
    const fBlue = new THREE.MeshLambertMaterial({color: lin('#47B8E0'), emissive: lin('#123F52')});
    const fBelly = new THREE.MeshLambertMaterial({color: lin('#F0913A'), emissive: lin('#4A2208')});
    const fGold = new THREE.MeshLambertMaterial({color: lin('#FFD27A'), emissive: lin('#6A4A10'), side: THREE.DoubleSide});
    const body = new THREE.Mesh(new THREE.SphereGeometry(1, 18, 12), fBlue);
    body.scale.set(0.2, 0.3, 0.72);
    body.position.z = 0.15;
    const belly = new THREE.Mesh(new THREE.SphereGeometry(1, 14, 10), fBelly);
    belly.scale.set(0.15, 0.16, 0.5);
    belly.position.set(0, -0.13, 0.22);
    const fin = (pts: number[][], mat: THREE.Material) => {
      const sh = new THREE.Shape();
      pts.forEach(([z, y], j) => (j ? sh.lineTo(z, y) : sh.moveTo(z, y)));
      return new THREE.Mesh(new THREE.ShapeGeometry(sh).rotateY(-Math.PI / 2), mat); // shape x -> local z
    };
    const tail = fin([[-0.5, 0], [-1.1, 0.34], [-0.96, 0], [-1.1, -0.34]], fGold);
    const dorsal = fin([[0.25, 0.25], [-0.12, 0.44], [-0.3, 0.24]], fBlue);
    this.fish.add(body, belly, tail, dorsal);
    this.fish.visible = false;
    S.add(this.fish);

    this.airOnly = [this.water8, w.pondGlow, w.leafMesh, w.entPts, w.edges, ...w.fireObjs, ...w.beams, w.cloudMesh, w.xzLeaf, w.birdGlow].filter(Boolean) as THREE.Object3D[];
    this.padM0 = (w.leafMesh.instanceMatrix.array as Float32Array).slice();
    // coplanar pads draw later-on-top (depthFunc LessEqual), so layer them in that order: layer(j) = 1 + max layer of the
    // earlier pads j overlaps. 967 pads need 8 layers; layering by index % 8 flipped 233 of the 509 overlaps at 43.6 s
    const L = w.D.leaves, nP = L.x.length;
    this.padLayer = new Uint8Array(nP);
    const rP = (i: number) => (L.dT[i] < 0.5 && ST ? 1e-4 : L.r[i]);
    for (let j = 0; j < nP; j++) {
      let lay = 0;
      for (let i = 0; i < j; i++) {
        if (Math.hypot(L.x[i] - L.x[j], L.z[i] - L.z[j]) < rP(i) + rP(j)) lay = Math.max(lay, this.padLayer[i] + 1);
      }
      this.padLayer[j] = Math.min(lay, 7);
    }
  }

  /** t < 40: put every shared object back the way 26–40 s draws it */
  reset() {
    if (!this.active) return;
    this.active = false;
    const w = this.w;
    for (const o of this.airOnly) o.visible = true;
    this.water8.visible = false;
    w.water0.visible = true;
    w.terrain.visible = true;
    (w.pondGlow.material as THREE.MeshBasicMaterial).opacity = 0.3;
    this.layerPads(false);
    this.uw.visible = this.dome.visible = this.stem.visible = this.trail.visible = this.fish.visible = false;
    w.xzStalk.visible = true;
    w.xzLeaf.position.copy(w.xzLeafPos0);
    w.xzLeaf.quaternion.identity();
    if (w.xzEnt >= 0) {
      const pa = w.entPts.geometry.getAttribute('position') as THREE.BufferAttribute;
      pa.setXYZ(w.xzEnt, w.xzEntPos0.x, w.xzEntPos0.y, w.xzEntPos0.z);
      pa.needsUpdate = true;
    }
    this.setLights(false);
    w.renderer.setScissorTest(false);
  }

  /** once the camera tilts (43.6 s) the pads, all at y = 0.1 u, z-fight where they overlap: lift them onto 8 layers 0.0025 u
   *  apart in draw order (padLayer, so nothing pops at 43.6 s; all still under the glow at 0.12 u) */
  layerPads(on: boolean) {
    if (on === this.padLayered) return;
    this.padLayered = on;
    const im = this.w.leafMesh.instanceMatrix, arr = im.array as Float32Array;
    arr.set(this.padM0);
    if (on) for (let k = 0; k < arr.length / 16; k++) arr[k * 16 + 13] += this.padLayer[k] * 0.0025;
    im.needsUpdate = true;
  }

  setLights(uw: boolean) {
    const w = this.w, A = this.lightAir;
    if (uw) {
      w.key.color.copy(lin('#A9D6DC'));
      w.key.intensity = 0.8;
      w.hemi.color.copy(lin('#3E8C92'));
      w.hemi.groundColor.copy(lin('#141210'));
      w.hemi.intensity = 0.6;
    } else {
      w.key.color.copy(A.key);
      w.key.intensity = A.keyI;
      w.hemi.color.copy(A.sky);
      w.hemi.groundColor.copy(A.ground);
      w.hemi.intensity = A.hemiI;
    }
  }

  setMode(uw: boolean) {
    const w = this.w;
    for (const o of this.airOnly) o.visible = !uw;
    w.terrain.visible = !uw;
    this.uw.visible = uw;
    this.domeMat.uniforms.uMode.value = uw ? 1 : 0;
    this.setLights(uw);
    if (uw) {
      w.scene.background = lin('#0B2B38');
      w.fog.color.copy(lin('#0B2B38'));
      w.fog.density = FOG_UW;
    } else {
      w.scene.background = lin('#0C1026');
      w.fog.color.copy(lin('#0C1026'));
      w.fog.density = 0.00022;
    }
  }

  row8(i: number) {
    return clamp(i - this.off, 0, this.w.D.seg8!.leaf.length - 1);
  }

  /** the silk, laid as F8r lays it: from the top of 「玄奘」's 藕 (0.62 of the way to its middle, turned 0.9 rad up towards the other 藕)
   *  to the side of the linked 藕 (turned 0.55 rad up), sagging upwards in between (0.1 m for the one that flashes, 0.55 m for the rest) */
  buildSilk() {
    const w = this.w, D = w.D, S8 = D.seg8!, L = D.leaves, mu = this.mu, Y = new THREE.Vector3(0, 1, 0);
    const FACE = v3(S8.face), AX = v3(S8.face_n).normalize().negate();
    const skin = (c: THREE.Vector3, ax: THREE.Vector3, r: number, toward: THREE.Vector3, along: number, up: number) => {
      const p = c.clone().addScaledVector(ax, along);
      const side = toward.clone().sub(p);
      side.addScaledVector(ax, -side.dot(ax));
      side.y = 0;
      side.normalize();
      return p.addScaledVector(side, Math.cos(up) * r).addScaledVector(Y, Math.sin(up) * r);
    };
    const group = new THREE.Group(), mats: THREE.ShaderMaterial[] = [], curves: THREE.CatmullRomCurve3[] = [], hot: boolean[] = [];
    for (const [leaf, flash] of SILK_LINKS) {
      // the 藕 the export laid under this leaf's stem
      const st = S8.stems.find((s) => Math.hypot(s[0] - L.x[leaf], s[2] - L.z[leaf]) < 0.05);
      if (!st) continue;
      let root: number[] | null = null, best = 1.0;
      for (const r of S8.roots) {
        const dd = Math.hypot((r[0] + r[3]) / 2 - st[3], (r[2] + r[5]) / 2 - st[5]);
        if (dd < best) {
          best = dd;
          root = r;
        }
      }
      if (!root) continue;
      const Q0 = v3(root, 0), Q1 = v3(root, 3), C2 = Q0.clone().add(Q1).multiplyScalar(0.5), ax2 = Q1.clone().sub(Q0), L2 = ax2.length();
      ax2.normalize();
      const a = skin(FACE, AX, S8.face_r, C2, (0.62 * S8.root_len) / 2, 0.9);
      const b = skin(C2, ax2, root[6], FACE, clamp(FACE.clone().sub(C2).dot(ax2), -0.25 * L2, 0.25 * L2), 0.55);
      const m = a.clone().add(b).multiplyScalar(0.5).addScaledVector(Y, (flash ? 0.1 : 0.55) / mu);
      const pts = [a, a.clone().lerp(m, 0.45).addScaledVector(Y, (flash ? 0.1 : 0.22) / mu), m, b.clone().lerp(m, 0.5).addScaledVector(Y, 0.05 / mu), b];
      const curve = new THREE.CatmullRomCurve3(pts, false, 'catmullrom', 0.5);
      const mat = new THREE.ShaderMaterial({
        uniforms: {uCol: {value: dv('#DDEBFF')}, uBase: {value: SILK_DIM}, uHead: {value: -1}, uFlash: {value: 0}, uMu: {value: mu}},
        vertexShader: SILK_VS,
        fragmentShader: SILK_FS,
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
      });
      group.add(new THREE.Mesh(new THREE.TubeGeometry(curve, 200, 0.003 / mu, 6, false), mat));
      mats.push(mat);
      curves.push(curve);
      hot.push(flash);
    }
    const head = new THREE.Sprite(new THREE.SpriteMaterial({map: w.dotTex, color: lin('#DDEBFF'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false}));
    head.visible = false;
    group.add(head);
    this.uw.add(group);
    return {group, mats, curves, hot, head};
  }

  updateSilk(t: number) {
    if (!this.silk) {
      if (this.silkObjs) this.silkObjs.group.visible = false;
      return;
    }
    if (!this.silkObjs) this.silkObjs = this.buildSilk();
    const {group, mats, curves, hot, head} = this.silkObjs;
    group.visible = true;
    const s = Math.pow(clamp((t - SILK_T0) / SILK_D), SILK_P);
    const flash = t >= SILK_T0 ? 1 - sstep(SILK_T0 + SILK_D, SILK_T0 + SILK_D + 0.15, t) : 0;
    mats.forEach((m, k) => {
      m.uniforms.uBase.value = hot[k] ? SILK_DIM + (SILK_LIT - SILK_DIM) * sstep(52.85, 53.3, t) : SILK_DIM;
      m.uniforms.uHead.value = hot[k] ? s : -1;
      m.uniforms.uFlash.value = hot[k] ? flash : 0;
    });
    const k0 = hot.indexOf(true);
    head.visible = k0 >= 0 && flash > 0.002;
    if (head.visible) {
      head.position.copy(curves[k0].getPointAt(s));
      head.scale.setScalar(0.1);
      (head.material as THREE.SpriteMaterial).opacity = 0.9 * flash;
    }
  }

  updateStem(L8: number[]) {
    const D = this.w.D, S8 = D.seg8!, ST = D.stand!, TW = D.T_W, sb = S8.stem_base;
    const sx = TW[0], sz = TW[2];
    const pts = [
      new THREE.Vector3(sb[0], sb[1], sb[2]),
      new THREE.Vector3(sx + (sb[0] - sx) * 0.5, sb[1] * 0.5, sz + (sb[2] - sz) * 0.5),
      new THREE.Vector3(sx, 0, sz),
      new THREE.Vector3(sx + 0.4 * (L8[0] - sx), 0.55 * L8[1], sz + 0.4 * (L8[2] - sz)),
      new THREE.Vector3(L8[0], L8[1], L8[2]),
    ];
    this.stem.geometry.dispose();
    this.stem.geometry = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts, false, 'centripetal'), 48, ST.stem, 8, false);
    this.stem.visible = true;
  }

  updateTrail(t: number, i: number) {
    const D = this.w.D, K8 = D.keys8!, fps = D.fps_samples;
    const iTL = Math.round((K8.TL - D.t0) * fps), iE = Math.min(i, Math.round((49.75 - D.t0) * fps));
    const fade = 1 - sstep(50.0, 50.6, t);
    this.trail.visible = false;
    if (iE - iTL < 3 || fade <= 0) return;
    const step = Math.max(1, Math.ceil((iE - iTL) / 160));
    const pts: THREE.Vector3[] = [];
    for (let j = iTL; j <= iE; j = j < iE && j + step > iE ? iE : j + step) {
      const b = D.bird[j], p = new THREE.Vector3(b[0], b[1], b[2]);
      if (!pts.length || p.distanceTo(pts[pts.length - 1]) > 1e-3) pts.push(p);
      if (j === iE) break;
    }
    if (pts.length < 2) return;
    const seg = Math.min(320, pts.length * 3), rad = 6;
    const g = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts, false, 'centripetal'), seg, 0.03 / this.mu, rad, false);
    const n = g.getAttribute('position').count, cols = new Float32Array(n * 3), gc = this.gold;
    for (let s = 0; s <= seg; s++) {
      const a = (0.25 + 0.75 * (s / seg)) * fade;
      for (let r = 0; r <= rad; r++) {
        const v = (s * (rad + 1) + r) * 3;
        cols[v] = gc.r * a;
        cols[v + 1] = gc.g * a;
        cols[v + 2] = gc.b * a;
      }
    }
    g.setAttribute('color', new THREE.BufferAttribute(cols, 3));
    this.trail.geometry.dispose();
    this.trail.geometry = g;
    this.trail.visible = true;
  }

  /** where 「玄奘」 (above the water) shows on the surface seen from the camera below: Snell bisection, n = NEFF */
  placeSil(L8: number[], camPos: THREE.Vector3) {
    const S8 = this.w.D.seg8!, ST = this.w.D.stand!;
    const a = Math.max(-camPos.y, 1e-3), b = Math.max(L8[1], 1e-3);
    const dx = L8[0] - camPos.x, dz = L8[2] - camPos.z, Dh = Math.hypot(dx, dz);
    let lo = 0, hi = Dh;
    for (let k = 0; k < 40; k++) {
      const x = (lo + hi) / 2;
      const f = (S8.neff * x) / Math.hypot(x, a) - (Dh - x) / Math.hypot(Dh - x, b);
      if (f > 0) hi = x;
      else lo = x;
    }
    const x = (lo + hi) / 2, ux = Dh > 1e-6 ? dx / Dh : 0, uz = Dh > 1e-6 ? dz / Dh : 0;
    const Lw = Math.hypot(x, a), La = Math.hypot(Dh - x, b);
    const r = (ST.r * Lw) / (Lw + S8.neff * La);
    this.xzSil.position.set(camPos.x + ux * x, -0.035, camPos.z + uz * x);
    this.xzSil.scale.set(r, 1, r);
  }

  moonState(yLine: number, air: boolean, water: boolean) {
    const C = this.w.camera, qi = C.quaternion.clone().invert(), tv = Math.tan((C.fov * Math.PI) / 360);
    const ndc = (d: THREE.Vector3) => {
      const v = d.clone().applyQuaternion(qi);
      return v.z < -1e-6 ? [v.x / -v.z / (tv * C.aspect), v.y / -v.z / tv] : null;
    };
    const inF = (p: number[] | null, m: number): p is number[] => !!p && Math.abs(p[0]) < 1 + m && Math.abs(p[1]) < 1 + m;
    const out: string[] = [];
    const pm = ndc(this.moon), pr = ndc(this.moonRefl), pu = ndc(this.moonUW);
    if (air && inF(pm, 0.03) && pm[1] > yLine) out.push('画内');
    if (air && inF(pr, 0) && pr[1] > yLine) out.push('倒影');
    if (water && inF(pu, 0.03) && pu[1] < yLine) out.push('窗里');
    return out.length ? out.join(' + ') : '—';
  }

  /** pass: r28 -- looking straight up through the surface the dome port's level waterline does not apply; the return picks the pass
   *  by which side of the surface the lens is on (the crossing itself is covered by the crown, an overlay in Ch2Previz.tsx) */
  frame(t: number, i: number, cam: number[], birdDist: number, pass?: 'air' | 'water'): FrameInfo {
    const w = this.w, D = w.D, S8 = D.seg8!, C = w.camera, mu = this.mu;
    this.active = true;
    const k8 = this.row8(i), L8 = S8.leaf[k8], bird = D.bird[i];
    // ---- pond from above, sky
    w.water0.visible = false;
    this.water8.position.set(C.position.x, 0, C.position.z);
    this.dome.visible = true;
    this.waterMat.uniforms.uMix.value = sstep(43.6, 45.0, t);
    this.layerPads(t >= 43.6);
    // the 潭's cyan glow belongs to the top-down 蔓延 look; sketch8's pond (F8 strip) has none
    (w.pondGlow.material as THREE.MeshBasicMaterial).opacity = 0.3 * (1 - sstep(43.6, 45.0, t));
    // ...and so is the cloud-well beam (el 75°, az −172°): it does not fit the 15° moon the camera turns to (World resets it every frame)
    for (const m of w.beamMats) m.opacity *= 1 - sstep(43.6, 45.0, t);
    this.domeMat.uniforms.uStarA.value = sstep(44.0, 45.5, t);
    // the relation lines and entity sparks belong to 蔓延; they go once the bird turns to its launch line
    w.edgeMat.opacity = 1 - sstep(44.0, 45.5, t);
    w.entMat.opacity = 1 - sstep(44.0, 45.5, t);
    // ---- 「玄奘」: bends back and springs forward (m8), the stem follows; its spark rides along
    w.xzLeaf.position.set(L8[0], L8[1], L8[2]);
    w.xzLeaf.quaternion.setFromAxisAngle(this.lax, L8[3]);
    w.xzStalk.visible = false;
    this.updateStem(L8);
    if (w.xzEnt >= 0) {
      const pa = w.entPts.geometry.getAttribute('position') as THREE.BufferAttribute;
      pa.setXYZ(w.xzEnt, L8[0], L8[1] + 0.6, L8[2]);
      pa.needsUpdate = true;
    }
    // ---- bird -> fish
    const bs = bird[10], fs = bird[11] ?? 0;
    (w.birdGlow.material as THREE.SpriteMaterial).opacity = 0.42 * bs * (1 - 0.85 * sstep(44.5, 45.7, t));
    this.fish.visible = fs > 0.01;
    this.fish.position.copy(w.bird.position);
    this.fish.quaternion.copy(w.bird.quaternion);
    this.fish.scale.setScalar(Math.max(fs, 1e-3));
    this.updateTrail(t, i);
    const P = w.bird.position;
    const bf = new THREE.Vector3(bird[3], bird[4], bird[5]), bd = new THREE.Vector3(bird[6], bird[7], bird[8]);
    const br = new THREE.Vector3().crossVectors(bd, bf).normalize();
    // glyphs loosen in the bubbles (49.55–49.9), then coil into the fish (49.9–50.25)
    const gA = sstep(49.55, 49.65, t) * (1 - sstep(50.15, 50.32, t));
    const u1 = sstep(49.55, 49.9, t), u2 = sstep(49.9, 50.25, t);
    w.glyphs.forEach((s, k) => {
      const mat = s.material as THREE.SpriteMaterial;
      if (gA <= 0.001) {
        mat.opacity = 0;
        return;
      }
      const ang = k * 2.399 + t * 7.0, rad = (0.25 + 1.1 * u1) * (1 - 0.85 * u2), along = (k / 27 - 0.5) * (1.8 - 0.9 * u2);
      s.position.copy(P).addScaledVector(bf, along).addScaledVector(br, Math.cos(ang) * rad).addScaledVector(bd, Math.sin(ang) * rad);
      mat.opacity = 0.85 * gA;
      s.scale.setScalar(0.2);
    });
    // bubbles from the entry, rising and popping at the surface
    const tE = D.keys8!.TENT;
    this.bubbles.forEach((s, k) => {
      const ts = tE - 0.02 + (k / this.bubbles.length) * 0.55 + rnd(k, 1) * 0.05, life = 0.6 + 0.5 * rnd(k, 2), age = t - ts;
      if (age < 0 || age > life) {
        s.visible = false;
        return;
      }
      const src = D.bird[Math.min(D.bird.length - 1, Math.max(0, Math.round((ts - D.t0) * D.fps_samples)))];
      const y = Math.min(src[1] - 0.15 + (1.4 + 1.6 * rnd(k, 3)) * age, -0.03);
      s.position.set(src[0] + (rnd(k, 4) - 0.5) * 0.6 + 0.08 * Math.sin(age * 12 + k), y, src[2] + (rnd(k, 5) - 0.5) * 0.6);
      s.scale.setScalar(0.06 + 0.1 * rnd(k, 6));
      (s.material as THREE.SpriteMaterial).opacity = 0.75 * (1 - age / life);
      s.visible = y < -0.04;
    });
    // ---- under water: lantern, face lighting up in layers, silt, threads
    const La = S8.lant[k8];
    this.lantern.position.set(La[0], La[1], La[2]);
    this.lantSprites.forEach((s) => {
      s.visible = La[3] > 0.01;
      (s.material as THREE.SpriteMaterial).opacity = (s.userData.o as number) * La[3];
    });
    this.lantLight.intensity = 22 * La[3];
    this.floorMat.uniforms.uLant.value.set(La[0], La[1], La[2], La[3]);
    this.faceMat.uniforms.uLant.value.set(La[0], La[1], La[2], La[3]);
    const fu = this.faceMat.uniforms;
    fu.uLB.value = clamp((t - 52.55) / 0.5);
    fu.uLC.value = clamp((t - 52.55) / 0.3);
    fu.uLH.value = clamp((t - 52.7) / 0.35);
    fu.uLR.value = clamp((t - 52.9) / 0.4);
    const FACE = v3(S8.face), FN = v3(S8.face_n).normalize(), FR = S8.face_r;
    const e1 = new THREE.Vector3().crossVectors(FN, new THREE.Vector3(0, 1, 0)).normalize(), e2 = new THREE.Vector3().crossVectors(FN, e1);
    const sA = sstep(52.42, 52.6, t) * (1 - sstep(53.0, 53.45, t)), su = clamp((t - 52.42) / 1.0);
    this.silt.forEach((s, k) => {
      s.visible = sA > 0.001;
      if (!s.visible) return;
      const a = k * 2.399, rr = (0.3 + 1.6 * su) * (0.6 + 0.4 * rnd(k, 7)) * FR;
      s.position.copy(FACE).addScaledVector(FN, (0.15 + 0.9 * su) * FR).addScaledVector(e1, Math.cos(a) * rr).addScaledVector(e2, Math.sin(a) * rr * 0.7);
      s.position.y += 0.25 * su;
      s.scale.setScalar((0.5 + 1.2 * su) * FR);
      (s.material as THREE.SpriteMaterial).opacity = 0.55 * sA;
    });
    const gT = clamp((t - 56.0) / 1.2), upv = new THREE.Vector3(0, 1, 0);
    S8.threads.forEach((th, k) => {
      const m = this.threads[k];
      m.visible = gT > 0 && !this.threadsOff;
      if (!m.visible) return;
      const A = v3(th, 0), B = A.clone().lerp(v3(th, 3), 0.25 + 0.75 * gT), d = B.clone().sub(A), len = d.length();
      m.quaternion.setFromUnitVectors(upv, d.normalize());
      m.position.copy(A).add(B).multiplyScalar(0.5);
      m.scale.set(0.006 / mu, len, 0.006 / mu);
    });
    this.updateSilk(t);

    // ---- passes: air / water / over-under (dome port: the waterline crosses the lens while |y| < RHO)
    const y0 = C.position.y, ym = y0 * mu;
    const fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(C.quaternion);
    const pitch = Math.asin(clamp(fwd.y, -1, 1));
    const tv = Math.tan((C.fov * Math.PI) / 360);
    let yLine = ym >= 0 ? -2 : 2; // NDC y of the waterline; water is below it
    if (pass) yLine = pass === 'air' ? -2 : 2;
    else if (Math.abs(ym) < RHO) {
      const dE = Math.asin(-ym / RHO) - pitch;
      yLine = dE >= 1.5 ? 2 : dE <= -1.5 ? -2 : Math.tan(dE) / tv;
    }
    const airPart = yLine < 1, waterPart = yLine > -1;
    const r = w.renderer, W = w.W, H = w.H;
    const yb = Math.round(clamp((yLine + 1) / 2) * H); // rows (from the bottom) that are water
    if (airPart) {
      this.setMode(false);
      C.position.y = Math.max(y0, AIR_MIN);
      C.far = 30000;
      C.updateProjectionMatrix();
      C.updateMatrixWorld();
      r.setScissorTest(waterPart);
      if (waterPart) r.setScissor(0, yb, W, H - yb);
      r.render(w.scene, C);
    }
    if (waterPart) {
      this.setMode(true);
      C.position.y = Math.min(y0, UW_MAX);
      C.far = 1500;
      C.updateProjectionMatrix();
      C.updateMatrixWorld();
      this.placeSil(L8, C.position);
      r.setScissorTest(airPart);
      if (airPart) r.setScissor(0, 0, W, yb);
      r.render(w.scene, C);
    }
    r.setScissorTest(false);
    C.position.y = y0;
    C.far = 30000;
    C.updateProjectionMatrix();
    C.updateMatrixWorld();
    r.getContext().finish();
    return {
      alt: ym,
      pitch: (pitch * 180) / Math.PI,
      lens: cam[8],
      birdDist,
      moon: this.moonState(yLine, airPart, waterPart),
      uw: !airPart,
      split: airPart && waterPart ? 1 - (yLine + 1) / 2 : null,
    };
  }
}