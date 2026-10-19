/**
 * Shared timing & placement for the desert "world extras" — the sand fox, the campfire camp
 * and the sand→data sweep at the curtain. Pure functions only (no React),
 * so scripts/events.ts can import them and the sound stays frame-locked to the picture.
 */
import {clamp, easeInOutCubic, fbm1, lerp, rng, smoothstep} from '../lib/math';
import {BEAT, curtainPassTime, curtainX} from '../lib/timeline';
import {CARD, LAST, STEPS} from '../stage/IngestionStage';
import {edgeX} from '../fx/Curtain';

/** brink of the action plane (where the sand falls away towards the dunes) */
export const sandTop = (x: number) => 772 + 3.5 * fbm1(x / 260, 71) + 1.2 * fbm1(x / 60, 72);

// ================================================================ 沙狐 — the sand fox (ground plane, z = 1)
export const FOX = {
  hide: {x: 1150, y: 803}, // crouched behind a hummock, right of the book tower
  brink: {x: 1606, y: 780},
  peek: 0.5, // ears rise just after the tumbleweed has bowled past
  up: 0.76, // head & shoulders up, watching the light come closer
  twitch: 0.98,
  glint: 1.1, // the lantern catches its eyes
  startle: 1.16, // jolt + hop, turning tail mid-air
  run: 1.34, // bounding away
  leap: 1.86, // last bound, over the brink
  gone: 2.08,
  hz: 4.4, // bounds per second
};
export type FoxPose = 'hidden' | 'peek' | 'hop' | 'run' | 'leap' | 'gone';
export type FoxState = {
  pose: FoxPose;
  x: number; // ground point
  y: number;
  air: number; // height above ground (px, up = positive)
  sink: number; // how far it is crouched down behind the hummock
  face: number; // -1 = facing left (towards the horse) … +1 = facing right
  ears: number; // 0 = pricked, 1 = flattened back
  gait: number; // bound phase (cycles) while running
  stretch: number; // 0 = sitting/standing, 1 = full gallop stretch
  clip: boolean; // gone over the brink: only the part above it is visible
};
const runPath = (u: number) => {
  const s = 0.3 * u * u + 0.7 * u;
  return {x: lerp(FOX.hide.x + 14, FOX.brink.x, s), y: lerp(FOX.hide.y, FOX.brink.y, u)};
};
export const foxState = (T: number): FoxState => {
  const base = {x: FOX.hide.x, y: FOX.hide.y, air: 0, sink: 60, face: -1, ears: 0, gait: 0, stretch: 0, clip: false};
  if (T < FOX.peek) return {...base, pose: 'hidden'};
  if (T < FOX.startle) {
    // 52 → 26 (ears, then eyes over the hummock) → 10 (head and shoulders)
    const a = smoothstep(FOX.peek, FOX.up, T);
    const b = smoothstep(FOX.up, FOX.up + 0.22, T);
    const sink = lerp(lerp(52, 26, a), 10, b);
    return {...base, pose: 'peek', sink};
  }
  if (T < FOX.run) {
    const v = (T - FOX.startle) / (FOX.run - FOX.startle);
    const air = 30 * Math.sin(Math.PI * v);
    // turn tail in the air: facing swings through edge-on
    const face = -Math.cos(Math.PI * smoothstep(0.15, 0.75, v));
    return {...base, pose: 'hop', x: FOX.hide.x + 14 * v, sink: lerp(10, 0, smoothstep(0, 0.4, v)), air, face, ears: smoothstep(0, 0.25, v), stretch: 0.25 * v};
  }
  if (T < FOX.leap) {
    const u = (T - FOX.run) / (FOX.leap - FOX.run);
    const p = runPath(u);
    const gait = (T - FOX.run) * FOX.hz + 0.5; // starts gathered on the ground
    const f = gait - Math.floor(gait);
    const air = Math.max(0, 9 * Math.cos(2 * Math.PI * f) + 1);
    return {...base, pose: 'run', x: p.x, y: p.y, air, sink: 0, face: 1, ears: 1, gait, stretch: smoothstep(0, 0.12, u)};
  }
  if (T < FOX.gone) {
    const v = (T - FOX.leap) / (FOX.gone - FOX.leap);
    // parabola through (0,0) (0.42,-30) (1,+26): rises over the brink, drops down the far side
    const yf = 168.3 * v * v - 142.3 * v;
    const x = FOX.brink.x + 78 * v;
    return {...base, pose: 'leap', x, y: FOX.brink.y, air: -yf, sink: 0, face: 1, ears: 1, gait: 0.08 + v * 0.5, stretch: 1, clip: v > 0.42};
  }
  return {...base, pose: 'gone'};
};
/** paw landings while bounding (story time + ground point), for prints, dust and sound */
export const foxLandings = () => {
  const out: {t: number; x: number; y: number}[] = [];
  for (let k = 0; ; k++) {
    const t = FOX.run + (k + 0.77) / FOX.hz; // front paws touch down at bound phase ≈ .27
    if (t >= FOX.leap) break;
    const p = runPath((t - FOX.run) / (FOX.leap - FOX.run));
    out.push({t, x: p.x + 16, y: p.y});
  }
  return out;
};

// ================================================================ the campfire camp (mid-far dunes, z = 3.6)
/** on the whaleback's flank, just behind the nearer dune's crest — the caravan's night stop */
export const CAMP = {x: 1452, y: 713, fireX: 1482, fireY: 716};
export const fireFlicker = (T: number) => 0.78 + 0.14 * fbm1(T * 7.3, 401) + 0.08 * Math.sin(T * 23 + 1.3 * Math.sin(T * 5));

// ================================================================ 沙 → 数据: the curtain sweep
/**
 * The hem tears moonlit sand and loose pages off the world. Pages are drawn back into the 「文档」
 * card. Sand whips up in the curtain's wake, settles into a drifting band at the height of the
 * flow line — and as the line draws itself through that band, every grain it touches snaps onto
 * it, lights up amber/teal and rides on as data.
 */
export const SWEEP = {t0: 5.58, t1: 6.86, sand: 260, pages: 16, p0: 5.6, p1: 6.22, snap: 0.09, lastLand: 6.62};
const ICON_Y = CARD.y - CARD.h / 2 + 76; // centre of each card's icon
const LINE_START = curtainPassTime(STEPS[0].x) + 0.25;
const LINE_END = curtainPassTime(STEPS[LAST].x) + 0.35;
/** where the stage's flow line has been drawn to (stage coords) */
export const lineHead = (T: number) => lerp(STEPS[0].x, STEPS[LAST].x, easeInOutCubic(clamp((T - LINE_START) / (LINE_END - LINE_START))));
/** story time when the line head reaches stage x */
export const lineTime = (x: number) => {
  const f = clamp((x - STEPS[0].x) / (STEPS[LAST].x - STEPS[0].x));
  let lo = 0;
  let hi = 1;
  for (let i = 0; i < 32; i++) {
    const m = (lo + hi) / 2;
    if (easeInOutCubic(m) < f) lo = m;
    else hi = m;
  }
  return LINE_START + ((lo + hi) / 2) * (LINE_END - LINE_START);
};
/** the stage's slow push-in (same as IngestionStage) */
export const stageScale = (T: number) => lerp(1.0, 1.035, easeInOutCubic(clamp((T - 5.5) / 4.7)));
export const stageToScreen = (x: number, y: number, T: number) => {
  const s = stageScale(T);
  return {x: 960 + (x - 960) * s, y: 626.4 + (y - 626.4) * s};
};
export type Mote = {
  kind: 'sand' | 'page';
  ts: number; // torn off the curtain edge
  tf: number; // end of the whip-off flight (sand)
  ta: number; // lands (sand: snaps onto the flow line / dissolves; page: docks into the LOAD card)
  lands: boolean;
  y0: number;
  dx0: number;
  tx: number; // landing point, stage coords
  ty: number;
  fy: number; // height of the drifting band it settles into (sand)
  c1: [number, number]; // bezier control offsets
  c2: [number, number];
  swirl: number;
  sph: number;
  size: number;
  hue: number; // 0 = amber, 1 = teal
  glow: boolean;
  spin: number;
  flip: number;
  rot0: number;
  run: number; // how long it rides the line after landing
};
let MOTES: Mote[] | null = null;
export const sweepMotes = (): Mote[] => {
  if (MOTES) return MOTES;
  const r = rng(6061);
  const out: Mote[] = [];
  for (let i = 0; i < SWEEP.pages; i++) {
    const ts = SWEEP.p0 + (i / (SWEEP.pages - 1)) * (SWEEP.p1 - SWEEP.p0) + (r() - 0.5) * 0.03;
    const life = 0.78 + r() * 0.3;
    const k = r();
    out.push({
      kind: 'page',
      ts,
      tf: ts,
      ta: ts + life,
      lands: true,
      y0: 470 + r() * 360,
      dx0: 4 + r() * 22,
      tx: STEPS[0].x + (r() - 0.5) * 26,
      ty: ICON_Y + (r() - 0.5) * 16,
      // one family of arcs: lifted off the hem, then drawn down into the card from above-right
      c1: [60 + 70 * k, -(110 + 90 * k)],
      c2: [110 + 120 * k, -(150 + 110 * k)],
      swirl: 10 + r() * 14,
      sph: r(),
      size: 0.75 + r() * 0.5,
      hue: 0,
      glow: true,
      spin: (r() > 0.5 ? 1 : -1) * (0.6 + r() * 0.9),
      flip: 1.6 + r() * 2.2,
      rot0: (r() - 0.5) * 80,
      fy: 0,
      run: 0,
    });
  }
  for (let i = 0; i < SWEEP.sand; i++) {
    const ts = SWEEP.t0 + Math.pow(r(), 0.95) * (SWEEP.t1 - SWEEP.t0);
    const y0 = r() < 0.62 ? 700 + r() * 230 : 440 + r() * 260; // mostly sand off the ground, some higher
    const ex = edgeX(y0, ts);
    const tf = ts + 0.32 + r() * 0.3;
    const k = r();
    // dragged a little way along in the curtain's wake, then left hanging behind it
    let tx = ex + 40 + 130 * r();
    const lands = ts < SWEEP.lastLand && tx < STEPS[LAST].x - 8;
    tx = Math.max(STEPS[0].x + r() * 26, Math.min(tx, STEPS[LAST].x + 60));
    const ta = lands ? Math.max(tf + 0.04, lineTime(tx)) : tf + 0.4 + r() * 0.4;
    out.push({
      kind: 'sand',
      ts,
      tf,
      ta,
      lands,
      y0,
      dx0: 2 + r() * 26,
      tx,
      ty: CARD.y,
      // the drifting band converges on the line's height
      fy: CARD.y + (y0 - CARD.y) * (0.16 + r() * 0.24) + (r() - 0.5) * 34,
      c1: [40 + 70 * k, -(40 + 110 * k)],
      c2: [10 + 40 * k, -(20 + 50 * k)],
      swirl: 2 + r() * 4,
      sph: r(),
      size: 0.8 + r() * 1.0,
      hue: r() < 0.35 ? 1 : 0,
      glow: r() < 0.3,
      spin: 0,
      flip: 0,
      rot0: 0,
      run: 0.3 + r() * 0.5,
    });
  }
  MOTES = out;
  return out;
};
const bez = (a: number, b: number, c: number, d: number, e: number) => {
  const q = 1 - e;
  return q * q * q * a + 3 * q * q * e * b + 3 * q * e * e * c + e * e * e * d;
};
export type MotePhase = 'fly' | 'float' | 'snap';
/** where a mote is at story time T (screen coords), or null if not airborne */
export const motePos = (m: Mote, T: number): {x: number; y: number; u: number; phase: MotePhase; warm: number} | null => {
  if (T < m.ts) return null;
  const p0x = edgeX(m.y0, m.ts) + m.dx0;
  const p0y = m.y0;
  if (m.kind === 'page') {
    const u = (T - m.ts) / (m.ta - m.ts);
    if (u > 1) return null;
    const L = stageToScreen(m.tx, m.ty, m.ta);
    // fast whip off the cloth, a hang in the wind, then drawn into the card
    const e = 0.45 * u + 0.55 * (u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2);
    const x = bez(p0x, p0x + m.c1[0], L.x + m.c2[0], L.x, e);
    const y = bez(p0y, Math.max(420, p0y + m.c1[1]), Math.max(420, L.y + m.c2[1]), L.y, e);
    const w = m.swirl * Math.sin(2 * Math.PI * (1.1 * u + m.sph)) * Math.sin(Math.PI * u);
    return {x: x + w * 0.6, y: y + w * 0.8, u, phase: 'fly', warm: smoothstep(0.45, 1, u)};
  }
  // sand: whip-off flight → drifting in the band → snapped onto the line (or dissolving)
  const F = stageToScreen(m.tx, m.fy, m.tf);
  const drift = (t: number) => {
    const a = t - m.tf;
    return {x: F.x + 14 * a + m.swirl * Math.sin(2.1 * a + m.sph * 6.28), y: F.y + m.swirl * 0.8 * Math.sin(2.7 * a + m.sph * 9.1) + 6 * a};
  };
  if (T < m.tf) {
    const u = (T - m.ts) / (m.tf - m.ts);
    const e = 1 - Math.pow(1 - u, 2.2); // fast off the hem, easing into the hang
    const x = bez(p0x, p0x + m.c1[0], F.x + m.c2[0], F.x, e);
    const y = bez(p0y, Math.max(400, p0y + m.c1[1]), Math.max(400, F.y + m.c2[1]), F.y, e);
    return {x, y, u: 0.5 * u, phase: 'fly', warm: 0};
  }
  if (T < m.ta) {
    const d = drift(T);
    return {x: d.x, y: d.y, u: 0.5 + 0.5 * clamp((T - m.tf) / Math.max(0.01, m.ta - m.tf)), phase: 'float', warm: 0};
  }
  if (!m.lands || T > m.ta + SWEEP.snap) return null;
  const v = (T - m.ta) / SWEEP.snap;
  const d = drift(m.ta);
  const L = stageToScreen(m.tx, m.ty, T);
  const e = v * v * (3 - 2 * v);
  return {x: lerp(d.x, L.x, e), y: lerp(d.y, L.y, e), u: 1, phase: 'snap', warm: e};
};
export {curtainX, BEAT};
