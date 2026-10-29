/**
 * Ch2 previz world (three.js, imperative).  Data comes from ch2_concept/previz_export.py -> public/ch2previz/.
 * World units u (1 u = 0.39 m), y up.  Camera / bird poses are sampled at 60 Hz in Python so the keyframes match
 * the concept frames exactly (F6b 30.2 s, F6c 33.4 s).
 * v6: from 40 s on (when scene.json carries seg8) the frame is handed to Seg8World (world8.ts).
 */
import * as THREE from 'three';
import {Seg8World} from './world8';
import {SkyWorld} from './world1';
import type {SkyData, SkyInfo} from './world1';
import {ReturnWorld} from './world28';
import type {RetData, RetInfo} from './world28';

type Row = number[];
/** v6 · 40–58 s rows from m8 (u; leaf [x, y, z, θ], lant [x, y, z, on] at 60 Hz from seg8.t0) */
export interface Seg8 {
  t0: number; leaf: Row[]; lant: Row[];
  moon: number[]; moon_uw: number[]; moon_d: number; snell: number; neff: number; depth: number;
  stem_base: number[]; face: number[]; face_n: number[]; face_r: number; root_len: number;
  stems: Row[]; roots: Row[]; shafts: Row[]; threads: Row[]; stars: Row[];
  bird_l: number; fish_l: number; sw: number[]; lw: number[]; leaf_ax?: number[];
}
export interface FrameInfo {
  alt: number; pitch: number; lens: number; birdDist: number;
  /** 画里的月亮在哪：画内 / 倒影 / 窗里 / 无 */
  moon?: string;
  uw?: boolean;
  /** waterline across the frame (fraction from the top) while the lens straddles the surface */
  split?: number | null;
  /** v8 · 6–26 s (world1.ts): screen positions and readouts of the nebula section */
  sky?: SkyInfo;
  /** r28 · 57–62.2 s (world28.ts): the next window, the bead */
  ret?: RetInfo;
}
export interface PrevizData {
  m_per_u: number; t0: number; t1: number; fps_samples: number;
  keys: {TC: number; T1: number; T3: number; TB: number; TL: number; TE: number};
  T_W: number[]; DB: number[]; ceil: number; L_KEY: number[]; fire: number[];
  grid: {N: number; x: number[]; z: number[]};
  cam: Row[]; bird: Row[];
  model: {t: number[]; cam_h: number[]; cam_v: number[]; bird_h: number[]};
  leaves: {x: number[]; z: number[]; r: number[]; ent: number[]; bud: number[]; dT: number[]};
  /** v5: 「玄奘」 standing leaf (u): leaf height above the water, radius, stalk radius, pond floor under it */
  stand?: {h: number; r: number; stem: number; base: number};
  edges: number[][]; clouds: Row[];
  keys8?: Record<string, number>;
  seg8?: Seg8;
  model8?: {t: number[]; cam_h: number[]; cam_v: number[]; bird_h: number[]; dist: number[]; share: number[]};
}

export const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const sstep = (a: number, b: number, x: number) => {
  const t = clamp((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};
const lin = (hex: string) => new THREE.Color(hex);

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

function puffTex(size = 256, seed = 7) {
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const g = c.getContext('2d')!;
  let s = seed;
  const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647;
  g.globalCompositeOperation = 'lighter';
  for (let i = 0; i < 34; i++) {
    const a = rnd() * Math.PI * 2;
    const rr = Math.sqrt(rnd()) * size * 0.24;
    const x = size / 2 + Math.cos(a) * rr;
    const y = size / 2 + Math.sin(a) * rr * 0.75;
    const r = size * (0.09 + rnd() * 0.15);
    const gr = g.createRadialGradient(x, y, 0, x, y, r);
    gr.addColorStop(0, 'rgba(255,255,255,0.20)');
    gr.addColorStop(0.6, 'rgba(255,255,255,0.08)');
    gr.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = gr;
    g.beginPath();
    g.arc(x, y, r, 0, Math.PI * 2);
    g.fill();
  }
  // window the puff so no sprite edge ever shows
  g.globalCompositeOperation = 'destination-in';
  const w = g.createRadialGradient(size / 2, size / 2, size * 0.18, size / 2, size / 2, size / 2);
  w.addColorStop(0, 'rgba(0,0,0,1)');
  w.addColorStop(1, 'rgba(0,0,0,0)');
  g.fillStyle = w;
  g.fillRect(0, 0, size, size);
  return new THREE.CanvasTexture(c);
}

function bankTex(w = 256, h = 128, seed = 11) {
  // a cloud bank: billowy lit top, soft flat underside, feathered ends (used by the well-wall layers)
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const g = c.getContext('2d')!;
  let s = seed;
  const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647;
  g.globalCompositeOperation = 'lighter';
  const base = h * 0.7;
  for (let i = 0; i < 26; i++) {
    const x = w * (0.12 + 0.76 * rnd());
    const r = h * (0.16 + 0.22 * rnd()) * (1 - 0.5 * Math.abs(x / w - 0.5) * 2);
    const y = base - r * (0.35 + 0.4 * rnd());
    const gr = g.createRadialGradient(x, y, 0, x, y, r);
    gr.addColorStop(0, 'rgba(255,255,255,0.55)');
    gr.addColorStop(0.7, 'rgba(255,255,255,0.35)');
    gr.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = gr;
    g.beginPath();
    g.arc(x, y, r, 0, Math.PI * 2);
    g.fill();
  }
  const gb = g.createLinearGradient(0, base - h * 0.15, 0, h * 0.95);
  gb.addColorStop(0, 'rgba(255,255,255,0.5)');
  gb.addColorStop(0.6, 'rgba(255,255,255,0.3)');
  gb.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = gb;
  g.fillRect(w * 0.1, base - h * 0.15, w * 0.8, h * 0.8);
  g.globalCompositeOperation = 'destination-in';
  const ge = g.createLinearGradient(0, 0, w, 0);
  ge.addColorStop(0, 'rgba(0,0,0,0)');
  ge.addColorStop(0.18, 'rgba(0,0,0,1)');
  ge.addColorStop(0.82, 'rgba(0,0,0,1)');
  ge.addColorStop(1, 'rgba(0,0,0,0)');
  g.fillStyle = ge;
  g.fillRect(0, 0, w, h);
  return new THREE.CanvasTexture(c);
}

function leafTex(size = 128) {
  // lotus leaf: darker centre, radial ribs, lighter rim (multiplied by the instance colour)
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const g = c.getContext('2d')!;
  const R = size / 2;
  const gr = g.createRadialGradient(R, R, 0, R, R, R);
  gr.addColorStop(0, 'rgb(150,150,150)');
  gr.addColorStop(0.72, 'rgb(185,185,185)');
  gr.addColorStop(0.9, 'rgb(235,235,235)');
  gr.addColorStop(1, 'rgb(110,110,110)');
  g.fillStyle = gr;
  g.fillRect(0, 0, size, size);
  g.strokeStyle = 'rgba(255,255,255,0.5)';
  g.lineWidth = size / 80;
  for (let k = 0; k < 16; k++) {
    const a = (k / 16) * Math.PI * 2;
    g.beginPath();
    g.moveTo(R + Math.cos(a) * R * 0.08, R + Math.sin(a) * R * 0.08);
    g.lineTo(R + Math.cos(a) * R * 0.9, R + Math.sin(a) * R * 0.9);
    g.stroke();
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function wingGeo(side: number) {
  // flat wing in the xz plane, root at the origin, tip along +x*side, leading edge +z
  const pts = [
    [0, 0.42], [0.9, 0.38], [1.7, 0.18], [2.35, -0.12], [2.2, -0.42], [1.4, -0.62], [0.6, -0.72], [0, -0.55],
  ];
  const shape = new THREE.Shape();
  pts.forEach(([x, z], i) => (i ? shape.lineTo(x * side, z) : shape.moveTo(x * side, z)));
  const geo = new THREE.ShapeGeometry(shape);
  geo.rotateX(Math.PI / 2); // shape (x, y) -> world (x, 0, y)
  return geo;
}

export class World {
  renderer: THREE.WebGLRenderer;
  scene = new THREE.Scene();
  camera: THREE.PerspectiveCamera;
  D: PrevizData;
  fog = new THREE.FogExp2(0x000000, 0.001);
  bird = new THREE.Group();
  wings: THREE.Group[] = [];
  birdGlow: THREE.Sprite;
  meteor: THREE.Sprite;
  trail: THREE.Line;
  glyphs: THREE.Sprite[] = [];
  edges: THREE.LineSegments;
  edgeMat: THREE.LineBasicMaterial;
  cloudMesh: THREE.Mesh;
  cloudGeo: THREE.InstancedBufferGeometry;
  cloudMat: THREE.ShaderMaterial;
  cloudSrc: {p: THREE.Vector3; sx: number; sy: number; c: THREE.Color; a: number; k: number}[] = [];
  entMat: THREE.PointsMaterial;
  beamMats: THREE.MeshBasicMaterial[] = [];
  // handles the v6 segment (world8.ts) restyles or hides
  W: number;
  H: number;
  key: THREE.DirectionalLight;
  hemi: THREE.HemisphereLight;
  terrain: THREE.Mesh;
  terrainGeo: THREE.BufferGeometry;
  water0: THREE.Mesh;
  pondGlow: THREE.Mesh;
  leafMesh: THREE.InstancedMesh;
  entPts: THREE.Points;
  fireObjs: THREE.Object3D[] = [];
  beams: THREE.Mesh[] = [];
  xzLeaf: THREE.Mesh | null = null;
  xzLeafPos0 = new THREE.Vector3();
  xzStalk: THREE.Mesh | null = null;
  xzEnt = -1;
  xzEntPos0 = new THREE.Vector3();
  dotTex: THREE.Texture;
  s8: Seg8World | null = null;
  s1: SkyWorld | null = null;
  ret: ReturnWorld | null = null;

  constructor(canvas: HTMLCanvasElement, D: PrevizData, heights: Float32Array, wet: Uint8Array, W: number, H: number,
              sky?: {D: SkyData; galaxy: ArrayBuffer; cloud: Float32Array}, ret?: RetData) {
    this.D = D;
    this.W = W;
    this.H = H;
    const r = new THREE.WebGLRenderer({canvas, antialias: true, preserveDrawingBuffer: true, powerPreference: 'high-performance'});
    r.setPixelRatio(window.devicePixelRatio || 1);
    r.setSize(W, H, false);
    r.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer = r;
    this.camera = new THREE.PerspectiveCamera(40, W / H, 1, 30000);
    const S = this.scene;
    S.fog = this.fog;

    // ---- light: low key from the clear band (same vector as the concept renders) + moonlit sky fill
    const key = new THREE.DirectionalLight(lin('#C9D2FF'), 1.05);
    key.position.set(D.L_KEY[0] * 1000, D.L_KEY[1] * 1000, D.L_KEY[2] * 1000);
    S.add(key);
    const hemi = new THREE.HemisphereLight(lin('#6E74B8'), lin('#17182A'), 0.6);
    S.add(hemi);
    this.key = key;
    this.hemi = hemi;

    // ---- terrain
    const N = D.grid.N;
    const pos = new Float32Array(N * N * 3);
    const col = new Float32Array(N * N * 3);
    const sand = lin('#A7A3BC'), wetc = lin('#59607A'), bed = lin('#22303A');
    const c = new THREE.Color();
    for (let i = 0; i < N; i++)
      for (let j = 0; j < N; j++) {
        const k = i * N + j;
        const h = heights[k];
        pos[k * 3] = D.grid.x[j];
        pos[k * 3 + 1] = h;
        pos[k * 3 + 2] = D.grid.z[i];
        c.copy(sand).lerp(wetc, wet[k] / 255);
        if (h < 0) c.copy(bed);
        col[k * 3] = c.r;
        col[k * 3 + 1] = c.g;
        col[k * 3 + 2] = c.b;
      }
    const idx = new Uint32Array((N - 1) * (N - 1) * 6);
    let q = 0;
    for (let i = 0; i < N - 1; i++)
      for (let j = 0; j < N - 1; j++) {
        const a = i * N + j, b = a + 1, d = a + N, e = d + 1;
        idx[q++] = a; idx[q++] = d; idx[q++] = b;
        idx[q++] = b; idx[q++] = d; idx[q++] = e;
      }
    const tg = new THREE.BufferGeometry();
    tg.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    tg.setAttribute('color', new THREE.BufferAttribute(col, 3));
    tg.setIndex(new THREE.BufferAttribute(idx, 1));
    tg.computeVertexNormals();
    this.terrainGeo = tg;
    this.terrain = new THREE.Mesh(tg, new THREE.MeshLambertMaterial({vertexColors: true}));
    S.add(this.terrain);

    // ---- water + the 潭's glow
    const water = new THREE.Mesh(new THREE.PlaneGeometry(9000, 9000).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({color: lin('#081F28')}));
    S.add(water);
    this.water0 = water;
    const glowTex = radialTex(256, [[0, 'rgba(255,255,255,1)'], [0.35, 'rgba(255,255,255,0.45)'], [1, 'rgba(255,255,255,0)']]);
    const glow = new THREE.Mesh(
      new THREE.CircleGeometry(190, 64).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({map: glowTex, color: lin('#2AA9BE'), transparent: true, opacity: 0.3, blending: THREE.AdditiveBlending, depthWrite: false}),
    );
    glow.position.set(D.T_W[0], 0.12, D.T_W[2]);
    S.add(glow);
    this.pondGlow = glow;

    // ---- leaves (flat discs; 「玄奘」 stands on a stalk), entity sparks, relation lines
    const L = D.leaves;
    const nL = L.x.length;
    const ST = D.stand;
    const leafMesh = new THREE.InstancedMesh(
      new THREE.CircleGeometry(1, 20).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({color: 0xffffff, map: leafTex(), polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4}),
      nL,
    );
    const m4 = new THREE.Matrix4();
    for (let i = 0; i < nL; i++) {
      const tgt = L.dT[i] < 0.5;
      const rr = tgt && ST ? 1e-4 : L.r[i]; // the standing 「玄奘」 is drawn separately below
      m4.makeScale(rr, 1, rr).setPosition(L.x[i], 0.1, L.z[i]);
      leafMesh.setMatrixAt(i, m4);
      leafMesh.setColorAt(i, lin(tgt ? '#FFD27A' : L.ent[i] ? '#357A63' : L.bud[i] ? '#285446' : '#1D3D33'));
    }
    S.add(leafMesh);
    this.leafMesh = leafMesh;
    if (ST) {
      // 1.05 m above the water: a shallow funnel (rim 0.1 R above the centre) on a stalk that goes down to the −4.6 m floor
      const lg0 = new THREE.CircleGeometry(1, 40).rotateX(-Math.PI / 2);
      const lp0 = lg0.getAttribute('position') as THREE.BufferAttribute;
      for (let k = 0; k < lp0.count; k++) lp0.setY(k, 0.1 * (lp0.getX(k) ** 2 + lp0.getZ(k) ** 2));
      lg0.computeVertexNormals();
      const leaf = new THREE.Mesh(lg0, new THREE.MeshBasicMaterial({color: lin('#FFD27A'), map: leafTex(), side: THREE.DoubleSide}));
      leaf.scale.setScalar(ST.r);
      leaf.position.set(D.T_W[0], ST.h, D.T_W[2]);
      const stalk = new THREE.Mesh(
        new THREE.CylinderGeometry(ST.stem, ST.stem * 1.15, ST.h - ST.base, 10),
        new THREE.MeshLambertMaterial({color: lin('#3E6B47'), emissive: lin('#0E2216')}),
      );
      stalk.position.set(D.T_W[0], (ST.h + ST.base) / 2, D.T_W[2]);
      S.add(leaf, stalk);
      this.xzLeaf = leaf;
      this.xzLeafPos0.copy(leaf.position);
      this.xzStalk = stalk;
    }
    const dotTex = radialTex(64, [[0, 'rgba(255,255,255,1)'], [0.3, 'rgba(255,255,255,0.6)'], [1, 'rgba(255,255,255,0)']]);
    this.dotTex = dotTex;
    const ep: number[] = [];
    for (let i = 0; i < nL; i++)
      if (L.ent[i]) {
        if (L.dT[i] < 0.5 && ST) {
          this.xzEnt = ep.length / 3;
          this.xzEntPos0.set(L.x[i], ST.h + 0.6, L.z[i]);
        }
        ep.push(L.x[i], (L.dT[i] < 0.5 && ST ? ST.h : 0) + 0.6, L.z[i]);
      }
    const eg = new THREE.BufferGeometry();
    eg.setAttribute('position', new THREE.Float32BufferAttribute(ep, 3));
    this.entMat = new THREE.PointsMaterial({size: 2.6, map: dotTex, color: lin('#8BEBFF'), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false});
    this.entPts = new THREE.Points(eg, this.entMat);
    S.add(this.entPts);
    const lp: number[] = [], lc: number[] = [];
    const A = [0.9, 0.6, 0.4, 0.26, 0.16, 0.1];
    const cy = lin('#7FE3FF');
    for (const [i, j, hop] of D.edges) {
      lp.push(L.x[i], 0.5, L.z[i], L.x[j], 0.5, L.z[j]);
      for (let k = 0; k < 2; k++) lc.push(cy.r * A[hop], cy.g * A[hop], cy.b * A[hop]);
    }
    const lg = new THREE.BufferGeometry();
    lg.setAttribute('position', new THREE.Float32BufferAttribute(lp, 3));
    lg.setAttribute('color', new THREE.Float32BufferAttribute(lc, 3));
    this.edgeMat = new THREE.LineBasicMaterial({vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, opacity: 0});
    this.edges = new THREE.LineSegments(lg, this.edgeMat);
    S.add(this.edges);

    // ---- campfire on the 鸣沙山 crest
    const F = D.fire;
    const fireCore = new THREE.Sprite(new THREE.SpriteMaterial({map: dotTex, color: lin('#FFE2A8'), blending: THREE.AdditiveBlending, depthWrite: false}));
    fireCore.scale.setScalar(2.2);
    fireCore.position.set(F[0], F[1] + 1.2, F[2]);
    const fireGlow = new THREE.Sprite(new THREE.SpriteMaterial({map: dotTex, color: lin('#FF8A33'), opacity: 0.45, blending: THREE.AdditiveBlending, depthWrite: false}));
    fireGlow.scale.setScalar(10);
    fireGlow.position.copy(fireCore.position);
    S.add(fireCore, fireGlow);
    this.fireObjs.push(fireCore, fireGlow);
    const fl = new THREE.PointLight(lin('#FF9A3C'), 2500, 120, 2);
    fl.position.set(F[0], F[1] + 4, F[2]);
    S.add(fl);

    // ---- moon beam down the cloud well onto the target leaf
    const up = new THREE.Vector3(-D.DB[0], -D.DB[1], -D.DB[2]).normalize();
    const BL = 2700;
    for (const [rb, rt, op] of [[16, 60, 0.05], [7, 26, 0.07]] as const) {
      const m = new THREE.MeshBasicMaterial({color: lin('#A9BCFF'), transparent: true, opacity: op, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide});
      const cyl = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, BL, 40, 1, true), m);
      cyl.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), up);
      cyl.position.set(D.T_W[0], D.T_W[1], D.T_W[2]).addScaledVector(up, BL / 2);
      this.beamMats.push(m);
      this.beams.push(cyl);
      S.add(cyl);
    }

    // ---- kingfisher proxy: head +z, back +y
    const blue = new THREE.MeshLambertMaterial({color: lin('#1E8FDA'), emissive: lin('#0B3B66')});
    const blue2 = new THREE.MeshLambertMaterial({color: lin('#35C6F0'), emissive: lin('#0E4E70'), side: THREE.DoubleSide});
    const orange = new THREE.MeshLambertMaterial({color: lin('#F0913A'), emissive: lin('#5A2A08')});
    const dark = new THREE.MeshLambertMaterial({color: lin('#1B1B22')});
    const body = new THREE.Mesh(new THREE.SphereGeometry(1, 18, 12), blue);
    body.scale.set(0.5, 0.42, 1.05);
    const belly = new THREE.Mesh(new THREE.SphereGeometry(1, 16, 10), orange);
    belly.scale.set(0.42, 0.3, 0.85);
    belly.position.set(0, -0.16, 0.05);
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.46, 16, 12), blue);
    head.position.set(0, 0.08, 1.1);
    const beak = new THREE.Mesh(new THREE.ConeGeometry(0.15, 1.05, 10).rotateX(Math.PI / 2), dark);
    beak.position.set(0, 0.04, 1.95);
    const tail = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.06, 0.95), blue);
    tail.position.set(0, 0.02, -1.35);
    this.bird.add(body, belly, head, beak, tail);
    for (const side of [1, -1]) {
      const g = new THREE.Group();
      g.position.set(side * 0.32, 0.16, 0.25);
      g.add(new THREE.Mesh(wingGeo(side), blue2));
      g.userData.side = side;
      this.wings.push(g);
      this.bird.add(g);
    }
    S.add(this.bird);
    this.birdGlow = new THREE.Sprite(new THREE.SpriteMaterial({map: dotTex, color: lin('#4FD8FF'), opacity: 0.4, blending: THREE.AdditiveBlending, depthWrite: false}));
    S.add(this.birdGlow);
    this.meteor = new THREE.Sprite(new THREE.SpriteMaterial({map: dotTex, color: lin('#FFD27A'), blending: THREE.AdditiveBlending, depthWrite: false}));
    S.add(this.meteor);
    for (let i = 0; i < 28; i++) {
      const s = new THREE.Sprite(new THREE.SpriteMaterial({map: dotTex, color: lin('#FFCF7A'), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true}));
      this.glyphs.push(s);
      S.add(s);
    }
    const tgeo = new THREE.BufferGeometry();
    tgeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(40 * 3), 3));
    tgeo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(40 * 3), 3));
    this.trail = new THREE.Line(tgeo, new THREE.LineBasicMaterial({vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false}));
    this.trail.frustumCulled = false;
    S.add(this.trail);

    // ---- clouds: instanced camera-facing puffs, sorted back to front every frame
    const puff = puffTex();
    const nC = D.clouds.length;
    for (const row of D.clouds) {
      const cc = new THREE.Color().setRGB(row[5], row[6], row[7], THREE.SRGBColorSpace);
      this.cloudSrc.push({p: new THREE.Vector3(row[0], row[1], row[2]), sx: row[3], sy: row[4], c: cc, a: row[8], k: row[9]});
    }
    const cg = new THREE.InstancedBufferGeometry();
    cg.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3));
    cg.setIndex([0, 1, 2, 0, 2, 3]);
    cg.setAttribute('iPos', new THREE.InstancedBufferAttribute(new Float32Array(nC * 3), 3));
    cg.setAttribute('iSize', new THREE.InstancedBufferAttribute(new Float32Array(nC * 2), 2));
    cg.setAttribute('iCol', new THREE.InstancedBufferAttribute(new Float32Array(nC * 4), 4));
    cg.setAttribute('iKind', new THREE.InstancedBufferAttribute(new Float32Array(nC), 1));
    cg.instanceCount = nC;
    this.cloudGeo = cg;
    this.cloudMat = new THREE.ShaderMaterial({
      uniforms: {
        uTex: {value: puff},
        uBank: {value: bankTex()},
        uFogColor: {value: new THREE.Color()},
        uFogDensity: {value: 0},
        uKindA: {value: new THREE.Vector3(1, 1, 1)},
        uStreak: {value: 1},
        uTint: {value: new THREE.Vector3(1, 1, 1)}, // r28: the return tints the iris clouds by the well mouth's light (1 = as before)
      },
      vertexShader: /* glsl */ `
        attribute vec3 iPos; attribute vec2 iSize; attribute vec4 iCol; attribute float iKind;
        uniform vec3 uKindA; uniform float uFogDensity; uniform float uStreak;
        varying vec2 vUv; varying vec4 vCol; varying float vFog; varying float vKind;
        void main() {
          vKind = iKind;
          vec4 mv = viewMatrix * vec4(iPos, 1.0);
          vec2 sz = iSize;
          if (iKind > 0.5 && iKind < 1.5) sz.y *= uStreak;
          mv.xy += position.xy * sz;
          gl_Position = projectionMatrix * mv;
          vUv = position.xy * 0.5 + 0.5;
          float d = length(mv.xyz);
          vFog = 1.0 - exp(-uFogDensity * uFogDensity * d * d);
          float ka = iKind < 0.5 ? uKindA.x : (iKind < 1.5 ? uKindA.y : uKindA.z);
          float nearFade = smoothstep(1.5, 9.0, -mv.z);
          vCol = vec4(iCol.rgb, iCol.a * ka * nearFade);
        }`,
      fragmentShader: /* glsl */ `
        uniform sampler2D uTex; uniform sampler2D uBank; uniform vec3 uFogColor; uniform vec3 uTint;
        varying vec2 vUv; varying vec4 vCol; varying float vFog; varying float vKind;
        void main() {
          bool bank = vKind < 0.5;
          float a = (bank ? texture2D(uBank, vUv).a : texture2D(uTex, vUv).a) * vCol.a;
          if (a < 0.004) discard;
          vec3 col = vCol.rgb * (bank ? mix(0.5, 1.22, smoothstep(0.2, 0.95, vUv.y)) : 1.0) * uTint;
          gl_FragColor = vec4(mix(col, uFogColor, vFog), a);
          #include <colorspace_fragment>
        }`,
      transparent: true,
      depthWrite: false,
    });
    this.cloudMesh = new THREE.Mesh(cg, this.cloudMat);
    this.cloudMesh.frustumCulled = false;
    this.cloudMesh.renderOrder = 10;
    S.add(this.cloudMesh);

    // ---- v6: 40–58 s (F7 → 入水 → 莲根殿堂) builds on top of everything above
    if (D.seg8) this.s8 = new Seg8World(this);
    // ---- v8: 6–26 s (星云段) is its own scene and camera (galaxy units), drawn with the same renderer
    if (sky) this.s1 = new SkyWorld(r, sky.D, sky.galaxy, sky.cloud, W, H);
    // ---- r28: 57–62.2 s (回程) adds to both scenes; everything it adds is hidden before 58.0 s
    if (ret && this.s1 && this.s8) this.ret = new ReturnWorld(this, this.s1, ret);
  }

  sample(t: number) {
    const D = this.D;
    const i = clamp(Math.round((t - D.t0) * D.fps_samples), 0, D.cam.length - 1);
    return {cam: D.cam[i], bird: D.bird[i], i};
  }

  render(t: number): FrameInfo {
    if (this.ret) {
      this.ret.prep(t);
      if (t >= this.ret.tCut) return this.ret.skyFrame(t);
    }
    if (this.s1 && t < this.s1.t1) return this.s1.frame(t);
    const D = this.D;
    const smp = this.sample(t);
    const {bird, i} = smp;
    const cam = this.ret?.camRow(t) ?? smp.cam; // r28: 57.0–58.0 re-shaped, then the return's own camera
    const K = D.keys;
    const inCloud = t < K.TC;
    // ---- camera
    const C = this.camera;
    C.position.set(cam[0], cam[1], cam[2]);
    C.quaternion.set(cam[3], cam[4], cam[5], cam[6]).normalize();
    C.fov = cam[7];
    const birdP = new THREE.Vector3(bird[0], bird[1], bird[2]);
    const dB = C.position.distanceTo(birdP);
    C.near = inCloud ? 1.0 : clamp(Math.min(cam[1] * 0.05, dB * 0.5), 0.3, 12);
    C.far = 30000;
    C.updateProjectionMatrix();
    C.updateMatrixWorld();

    // ---- atmosphere: inside the well (lavender, moonlit, thick) -> night air below the cloud base
    const S = this.scene;
    const air = inCloud ? lin('#7C79A6') : lin('#0C1026');
    S.background = air;
    this.fog.color.copy(inCloud ? lin('#8784B2') : lin('#0C1026'));
    this.fog.density = inCloud ? 0.0014 : 0.00022;
    this.cloudMat.uniforms.uFogColor.value.copy(this.fog.color);
    this.cloudMat.uniforms.uFogDensity.value = this.fog.density;
    this.cloudMat.uniforms.uKindA.value.set(inCloud ? 1 : 0, inCloud ? 1 : 0, 1);
    this.cloudMat.uniforms.uStreak.value = 0.55 + 0.45 * sstep(29.6, 30.0, t); // streak length follows the fall speed (20 -> 45 m/s)
    for (const m of this.beamMats) m.opacity = (m === this.beamMats[0] ? 0.05 : 0.07) * (inCloud ? 1.6 : 0.35);
    this.edgeMat.opacity = sstep(31.4, 33.0, t);
    this.entMat.opacity = 0.35 + 0.65 * sstep(30.6, 32.6, t);

    // ---- bird
    const f = new THREE.Vector3(bird[3], bird[4], bird[5]);
    const d = new THREE.Vector3(bird[6], bird[7], bird[8]);
    const rgt = new THREE.Vector3().crossVectors(d, f).normalize();
    const m = new THREE.Matrix4().makeBasis(rgt, d, f);
    this.bird.position.copy(birdP);
    this.bird.quaternion.setFromRotationMatrix(m);
    const spread = bird[9], scale = bird[10];
    this.bird.scale.setScalar(Math.max(scale, 1e-3));
    this.bird.visible = scale > 0.01;
    for (const g of this.wings) {
      const side = g.userData.side as number;
      const flap = inCloud && t > 27.6 && t < 29.6 ? 0.10 * Math.sin(t * 19) : 0;
      g.rotation.set(0, side * (1.0 - spread) * 1.42, side * (-0.12 + 0.32 * spread + flap));
    }
    this.birdGlow.position.copy(birdP);
    this.birdGlow.scale.setScalar(7.5 * scale);
    (this.birdGlow.material as THREE.SpriteMaterial).opacity = 0.42 * scale;
    // meteor head (the slice falling in) before the bird has formed
    const met = 1 - sstep(26.42, 26.62, t);
    this.meteor.visible = met > 0.01;
    this.meteor.position.copy(birdP);
    this.meteor.scale.setScalar(3.2 * met + 0.01);
    // glyphs coil into the bird (26.3–27.0), then a few keep peeling off the tail and are left behind
    this.glyphs.forEach((s, k) => {
      const mat = s.material as THREE.SpriteMaterial;
      if (t < 27.1) {
        const u = sstep(26.25, 27.05, t);
        const ang = k * 2.399 + u * 7.0;
        const rad = (1 - u) * (5.0 + (k % 5)) + 0.4;
        s.position.set(birdP.x + Math.cos(ang) * rad, birdP.y + Math.sin(ang * 0.7) * rad * 0.6 + (1 - u) * 2.0, birdP.z + Math.sin(ang) * rad);
        mat.opacity = sstep(26.2, 26.35, t) * (1 - sstep(26.95, 27.1, t)) * 0.9;
        s.scale.setScalar(0.55);
      } else if (t < 29.75) {
        const te = 27.1 + (k / this.glyphs.length) * 2.6; // emission time
        const age = t - te;
        if (age < 0 || age > 0.7) { mat.opacity = 0; return; }
        const src = this.sample(te).bird;
        s.position.set(src[0] - src[3] * 1.4 + Math.sin(k * 3.1) * age * 2.0, src[1] - src[4] * 1.4 + age * 1.5, src[2] - src[5] * 1.4 + Math.cos(k * 1.7) * age * 2.0);
        mat.opacity = 0.8 * (1 - age / 0.7);
        s.scale.setScalar(0.45);
      } else mat.opacity = 0;
    });
    // trail: the bird's last ~0.45 s
    const tp = this.trail.geometry.getAttribute('position') as THREE.BufferAttribute;
    const tc = this.trail.geometry.getAttribute('color') as THREE.BufferAttribute;
    const gold = lin('#FFC46B'), cyan = lin('#4FD8FF');
    for (let k = 0; k < 40; k++) {
      const j = clamp(i - Math.round(k * 0.4), 0, D.bird.length - 1);
      const crossesCut = (D.t0 + j / D.fps_samples < K.TC) !== inCloud;
      const b = D.bird[crossesCut ? i : j];
      tp.setXYZ(k, b[0], b[1], b[2]);
      const a = (1 - k / 39) * (t < 26.62 ? 1.0 : inCloud ? 0 : 0.55) * (t > K.TL ? 0 : 1);
      const cc = t < 26.62 ? gold : cyan;
      tc.setXYZ(k, cc.r * a, cc.g * a, cc.b * a);
    }
    tp.needsUpdate = true;
    tc.needsUpdate = true;

    // ---- clouds: sort back to front for this camera
    const cp = C.position;
    const fw = new THREE.Vector3(0, 0, -1).applyQuaternion(C.quaternion);
    const order = this.cloudSrc
      .map((s, k) => ({k, z: (s.p.x - cp.x) * fw.x + (s.p.y - cp.y) * fw.y + (s.p.z - cp.z) * fw.z}))
      .sort((a, b) => b.z - a.z);
    const P = this.cloudGeo.getAttribute('iPos') as THREE.InstancedBufferAttribute;
    const Z = this.cloudGeo.getAttribute('iSize') as THREE.InstancedBufferAttribute;
    const Co = this.cloudGeo.getAttribute('iCol') as THREE.InstancedBufferAttribute;
    const Ki = this.cloudGeo.getAttribute('iKind') as THREE.InstancedBufferAttribute;
    order.forEach(({k}, n) => {
      const s = this.cloudSrc[k];
      P.setXYZ(n, s.p.x, s.p.y, s.p.z);
      Z.setXY(n, s.sx, s.sy);
      Co.setXYZW(n, s.c.r, s.c.g, s.c.b, s.a);
      Ki.setX(n, s.k);
    });
    P.needsUpdate = Z.needsUpdate = Co.needsUpdate = Ki.needsUpdate = true;

    if (this.s8) {
      if (t >= this.s8.t0) {
        const pass = this.ret?.earthPost(t);
        const fi = this.s8.frame(t, i, cam, dB * D.m_per_u, pass);
        if (this.ret && t > D.t1 - 1) fi.ret = this.ret.info(t);
        return fi;
      }
      this.s8.reset();
    }
    this.renderer.render(S, C);
    const gl = this.renderer.getContext();
    gl.finish();
    return {alt: cam[1] * D.m_per_u, pitch: (Math.atan2(fw.y, Math.hypot(fw.x, fw.z)) * 180) / Math.PI, lens: cam[8], birdDist: dB * D.m_per_u};
  }
}
