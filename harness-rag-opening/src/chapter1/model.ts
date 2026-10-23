/**
 * Chapter 1 — every moving thing is a pure function of chapter time t (seconds).
 * Objects keep their identity across scenes: page → structure blocks → chunk cards → tokens
 * (with provenance threads) → merged entities → the wiki page.
 */
import {clamp, easeOutCubic, lerp, rng} from '../lib/math';
import {CARD, STEPS} from '../stage/IngestionStage';
import {camAt, CamKey, eio, seg, tw} from './kit';
import {DocId, DOCS, ENTITIES, Entity, HERO_BLOCKS, HERO_CHUNKS, HERO_E, HERO_TO_ROW, RING, ROW, ROW_CARD, rowX, TOKENS, TREE_DEPTH, WIKI_RUNS, YUMEN_K} from './data';
import {g2s, GROUND_Y, kD, s2w, syOf, viewOf} from './ground';

export const FPS_CH = 30; // rough animatic: 30 fps keeps renders short (code is time-based)
export const B = {
  dur: 64,
  // S0 · push into the 文档 card
  zoomA: 0.45, zoomB: 2.0, xfA: 1.7, xfB: 2.2,
  // S1 · 解析
  fanA: 2.15, fanB: 3.2, focusA: 4.3, focusB: 5.3, scanA: 5.5, scanB: 7.5, explA: 7.9, explB: 10.3, s1End: 13.0,
  // S2 · 切片
  cutA: 13.2, cutB: 14.1, sepA: 13.8, sepB: 14.8, pullA: 15.0, pullB: 18.0, rowA: 18.0, rowB: 20.2, s2End: 21.0,
  // S3 · 抽取
  lampA: 21.4, lampB: 26.4, tiltA: 25.6, tiltB: 29.0, s3End: 31.0,
  // S4 · 归一 (12 s: same name → aliases → everything else)
  hiA: 32.2, sameA: 34.0, sameB: 35.8, aliasA: 36.0, aliasB: 37.8, bgA: 38.0, bgB: 41.0, s4End: 43.0,
  // S5 · Wiki
  ringA: 43.0, ringB: 45.4, lamp2A: 45.3, lamp2B: 46.3, typeA: 46.6, typeB: 53.0, chipsA: 53.0, srcA: 54.4, provA: 55.5, s5End: 58.0,
  // S6 · 收尾
  outA: 58.0, outB: 60.6, caveA: 60.3, caveB: 62.0, titleA: 61.0,
};
/** step boundaries (HUD rail + beacon relay): the fire leaves the previous beacon at at−0.2 and lights the next at at+0.45 */
export const STEP_AT = [2.2, B.s1End, B.s2End, B.s3End, B.s4End];
export const RELAY = {lead: 0.2, arrive: 0.45};
export const igniteAt = (step: number) => STEP_AT[step] + RELAY.arrive;
/** 最后一跳: once the last pages are housed (≈62.4 s), the last beacon (⑥ Wiki) hands its fire to the campfire on the
 *  cliff top (Finale `CliffCamp`) — 入库完成，可以提问了. Same flight time as the other relays (lead + arrive). */
export const LAST_RELAY = {a: 62.4, b: 62.4 + RELAY.lead + RELAY.arrive};
/** the provenance moment ends here */
export const PROV_END = B.s5End - 0.6;

// ---------------------------------------------------------------- S0: the portal into the 文档 card (screen space)
const STAGE_K = 1.035; // IngestionStage push at the end of the opening
const STAGE_O = {x: 960, y: 626.4};
const stageToScreen = (x: number, y: number) => ({x: STAGE_O.x + (x - STAGE_O.x) * STAGE_K, y: STAGE_O.y + (y - STAGE_O.y) * STAGE_K});
const ICON = (() => {
  const left = STEPS[0].x - CARD.w / 2 + (CARD.w - 92) / 2;
  const top = CARD.y - CARD.h / 2 + 30;
  const k = 92 / 64;
  const a = stageToScreen(left + 18 * k, top + 10 * k);
  const b = stageToScreen(left + 48 * k, top + 52 * k);
  return {x0: a.x, y0: a.y, x1: b.x, y1: b.y, cx: (a.x + b.x) / 2, cy: (a.y + b.y) / 2};
})();
export const PORTAL_Z = 520 / (ICON.y1 - ICON.y0);
/** screen = C + (p − P)·Z */
export const portal = (t: number) => {
  const u = seg(t, B.zoomA, B.zoomB);
  const e = eio(u);
  const Z = Math.exp(Math.log(PORTAL_Z) * e);
  const pan = eio(clamp(u * 1.15));
  return {Z, cx: lerp(ICON.cx, 960, pan), cy: lerp(ICON.cy, 540, pan), px: ICON.cx, py: ICON.cy};
};
export const portalIcon = (t: number) => {
  const p = portal(t);
  return {cx: p.cx, cy: p.cy, h: (ICON.y1 - ICON.y0) * p.Z};
};

// ---------------------------------------------------------------- world camera
export const CAM_KEYS: CamKey[] = [
  {t: 0, x: 960, y: 540, z: 1},
  {t: 13.0, x: 960, y: 540, z: 1},
  {t: 14.4, x: 1250, y: 552, z: 1},
  {t: 15.0, x: 1250, y: 552, z: 1},
  {t: 18.0, x: 1650, y: 660, z: 0.45},
  {t: 20.2, x: 3610, y: 640, z: 1},
  {t: 25.6, x: 3610, y: 640, z: 1},
  {t: 29.0, x: 3610, y: 430, z: 1},
  {t: 34.0, x: 3610, y: 430, z: 1},
  {t: 35.2, x: 3480, y: 450, z: 1.06},
  {t: 37.8, x: 3480, y: 450, z: 1.06},
  {t: 39.0, x: 3610, y: 445, z: 0.96},
  {t: 43.0, x: 3610, y: 445, z: 0.96},
  {t: 45.4, x: 3330, y: 490, z: 1},
  {t: 58.0, x: 3345, y: 492, z: 1.025},
  {t: 60.6, x: 3740, y: 495, z: 0.16},
  {t: 64.0, x: 3740, y: 505, z: 0.145},
];
export const cam = (t: number) => camAt(CAM_KEYS, t);

// ---------------------------------------------------------------- S1: documents
export type Xf = {x: number; y: number; s: number; rot: number; o: number; dim?: number};
const HERO_FAN = {x: 960, y: 535, s: 1.2};
const HERO_FOCUS = {x: 640, y: 590, s: 1.45};
export const heroXf = (t: number): Xf => {
  if (t < B.xfA) return {x: 960, y: 540, s: 1.33, rot: 0, o: 0};
  const pi = portalIcon(Math.min(t, B.zoomB));
  const s0 = pi.h / DOCS[0].h;
  const a = easeOutCubic(seg(t, B.xfB, B.fanB));
  const f = eio(seg(t, B.focusA, B.focusB));
  let x = lerp(pi.cx, HERO_FAN.x, a);
  let y = lerp(pi.cy, HERO_FAN.y, a);
  let s = lerp(s0, HERO_FAN.s, a);
  x = lerp(x, HERO_FOCUS.x, f);
  y = lerp(y, HERO_FOCUS.y, f);
  s = lerp(s, HERO_FOCUS.s, f);
  return {x, y, s, rot: 0, o: seg(t, B.xfA, B.xfB)};
};
/** S2 burst (scan → tree → split into chunks) start time for every non-hero document */
export const docBurst = (i: number) => 15.45 + 0.17 * (i - 1);
export const docXf = (i: number, t: number): Xf => {
  if (i === 0) return heroXf(t);
  const d = DOCS[i];
  const t0 = B.fanA + 0.07 * i;
  const a = easeOutCubic(seg(t, t0, t0 + 1.0));
  const recede = eio(seg(t, B.focusA, B.focusB));
  const back = eio(seg(t, B.pullA, B.pullA + 0.6));
  const tb = docBurst(i);
  const gone = seg(t, tb + 1.15, tb + 1.6);
  const s = lerp(0.3, 1, a) * lerp(1, 0.94, recede);
  // background pages stay opaque: they dim + soften (never see-through) while the hero page is read
  const dim = recede * (1 - 0.85 * back);
  return {x: lerp(960, d.x, a), y: lerp(540, d.y, a), s, rot: d.rot * a, o: clamp(a * (1 - gone)), dim};
};
/**
 * the rest of the corpus: documents half-buried in the sand all the way to the horizon.
 * Placed on the ground plane (X, D) outside the S1 frame, so the S2 pull-back reveals them;
 * each one is scanned, splits into chunks (dust kicks up) and its husk sinks back into the sand.
 */
export type GDoc = {X: number; D: number; s: number; rot: number; kind: DocId; tb: number};
const GDOC_H = 360; // nominal world height of a ground document (before s)
export const GDOCS: GDoc[] = (() => {
  const r = rng(771);
  const kinds: DocId[] = ['pdf', 'web', 'scan', 'ppt', 'xls', 'doc'];
  const out: GDoc[] = [];
  const vEnd = viewOf(camAt(CAM_KEYS, B.pullB));
  const vS1 = [viewOf({x: 960, y: 540, z: 1}), viewOf({x: 1250, y: 552, z: 1})];
  const placed: {x: number; y: number; r: number}[] = [];
  let guard = 0;
  while (out.length < 40 && guard++ < 20000) {
    const near = out.length < 11;
    const D = near ? -0.4 + r() * 1.25 : 0.95 + Math.pow(r(), 1.5) * 8.5;
    const half = 960 / kD(vEnd, D);
    const X = vEnd.cx + (r() * 2 - 1) * half * 0.94;
    const s = (near ? 0.62 : 0.55) + r() * 0.3;
    const Hw = GDOC_H * s;
    // never inside the S1 / early-S2 frame (incl. the page's height above its foot)
    const inS1 = vS1.some((v) => {
      const p = g2s(v, X, D);
      return p.y - Hw * p.k < 1090 && p.y > v.hy - 4 && Math.abs(p.x - 960) < 960 + 170 * p.k + 40;
    });
    if (inS1) continue;
    if (X > 2450 && D > 0.45 && D < 1.7) continue; // keep the row's ground clear
    const p = g2s(vEnd, X, D);
    if (p.y > 1150 || p.y - Hw * p.k > 1000) continue;
    const rad = 0.42 * Hw * p.k + 8;
    if (placed.some((q) => Math.hypot(q.x - p.x, (q.y - p.y) * 1.6) < (q.r + rad) * 0.95)) continue;
    placed.push({x: p.x, y: p.y, r: rad});
    out.push({X, D, s, rot: (r() - 0.5) * 34, kind: kinds[Math.floor(r() * 6)], tb: 15.5 + r() * 1.45});
  }
  return out;
})();
export const GDOC_NOMINAL_H = GDOC_H;
/** a ground document's screen anchor (its foot) and scale at time t */
export const gdocScreen = (g: GDoc, t: number) => g2s(viewOf(cam(t)), g.X, g.D);

/** the scan line on the hero page (0..1 down the page) */
export const heroScan = (t: number) => seg(t, B.scanA, B.scanB);
/** when the scan line reaches block b */
export const blockSeen = (b: number) => B.scanA + ((HERO_BLOCKS[b].box[1] + 4) / DOCS[0].h) * (B.scanB - B.scanA);

// ---------------------------------------------------------------- structure tree (world) & hero chunks
export type Rect = {x: number; y: number; w: number; h: number};
export const treeRect = (b: number): Rect => {
  const d = TREE_DEPTH[b];
  return {x: 1010 + d * 44, y: 318 + b * 64, w: 680 - d * 44, h: 50};
};
export const pageRect = (b: number, t: number): Rect => {
  const h = heroXf(t);
  const [bx, by, bw, bh] = HERO_BLOCKS[b].box;
  return {x: h.x + (bx - DOCS[0].w / 2) * h.s, y: h.y + (by - DOCS[0].h / 2) * h.s, w: bw * h.s, h: bh * h.s};
};
const lerpRect = (a: Rect, b: Rect, u: number): Rect => ({x: lerp(a.x, b.x, u), y: lerp(a.y, b.y, u), w: lerp(a.w, b.w, u), h: lerp(a.h, b.h, u)});
export const explodeU = (b: number, t: number) => eio(seg(t, B.explA + 0.13 * b, B.explA + 0.13 * b + 1.3));
export const blockRect = (b: number, t: number): Rect => {
  const u = explodeU(b, t);
  const r = lerpRect(pageRect(b, t), treeRect(b), u);
  return {...r, y: r.y - 46 * Math.sin(Math.PI * u)};
};
export const WIDE = {x: 1175, w: 560, h: 78};
export const wideRect = (j: number): Rect => ({x: WIDE.x, y: 300 + j * 104 - WIDE.h / 2, w: WIDE.w, h: WIDE.h});
export const sepU = (j: number, t: number) => eio(seg(t, B.sepA + 0.08 * j, B.sepB + 0.08 * j));
export const rowRect = (i: number): Rect => ({x: rowX(i) - ROW_CARD.w / 2, y: ROW_CARD.y - ROW_CARD.h / 2, w: ROW_CARD.w, h: ROW_CARD.h});
/** hero chunk j: tree leaf → wide chunk card → (row card | joins the stream) */
export const heroChunk = (j: number, t: number): {r: Rect; wide: number; row: number; o: number} => {
  const b = HERO_CHUNKS[j].b;
  const s = sepU(j, t);
  const base = lerpRect(treeRect(b), wideRect(j), s);
  const target = HERO_TO_ROW[j];
  if (target >= 0) {
    const u = eio(seg(t, B.rowA + 0.1 * j, B.rowB));
    const r = lerpRect(base, rowRect(target), u);
    return {r: {...r, y: r.y - 120 * Math.sin(Math.PI * u)}, wide: 1 - seg(u, 0.12, 0.45), row: seg(u, 0.55, 0.9), o: 1};
  }
  const u = eio(seg(t, 16.9 + 0.2 * j, 18.6 + 0.2 * j));
  const r = base;
  return {r: {x: r.x + 1500 * u, y: r.y + 420 * u * u, w: r.w * (1 - 0.6 * u), h: r.h * (1 - 0.6 * u)}, wide: 1, row: 0, o: 1 - seg(u, 0.55, 1)};
};

// ---------------------------------------------------------------- the chunk stream (S2 pull-back)
export type Particle = {x0: number; y0: number; x3: number; y3: number; ts: number; dur: number; s: number};
/** chunks dive to the sand and skim along it into the row */
export const SKIM_Y = GROUND_Y - 24;
export const PARTICLES: Particle[] = (() => {
  const r = rng(4321);
  const out: Particle[] = [];
  const src = [
    ...DOCS.slice(1).map((d, i) => ({at: (_: number) => ({x: d.x + (r() - 0.5) * d.w * 0.7, y: d.y + (r() - 0.5) * d.h * 0.7}), tb: docBurst(i + 1), n: 16})),
    ...GDOCS.map((g) => ({
      // start where the half-buried page is on screen at that moment (→ World plane)
      at: (ts: number) => {
        const c = cam(ts);
        const p = g2s(viewOf(c), g.X, g.D);
        const h = GDOC_H * g.s * p.k;
        return s2w(c, p.x + (r() - 0.5) * h * 0.55, p.y - h * (0.3 + 0.35 * r()));
      },
      tb: g.tb,
      n: 7,
    })),
  ];
  for (const d of src) {
    for (let j = 0; j < d.n; j++) {
      const slot = Math.floor(r() * 8);
      const ts = d.tb + 0.6 + (j / d.n) * 0.9 + r() * 0.1;
      const p0 = d.at(ts);
      out.push({
        x0: p0.x,
        y0: p0.y,
        x3: rowX(slot) + (r() - 0.5) * 150,
        y3: ROW_CARD.y + (r() - 0.5) * 170,
        ts,
        dur: 2.0 + r() * 0.7,
        s: 0.8 + r() * 0.5,
      });
    }
  }
  return out;
})();
export const particleAt = (p: Particle, t: number) => {
  const u = seg(t, p.ts, p.ts + p.dur);
  if (u <= 0 || u >= 1) return null;
  const e = eio(u);
  const c1 = {x: p.x0 + 120, y: Math.max(p.y0, SKIM_Y + 6)};
  const c2 = {x: p.x3 - 1100, y: SKIM_Y + 4};
  const m = 1 - e;
  const x = m * m * m * p.x0 + 3 * m * m * e * c1.x + 3 * m * e * e * c2.x + e * e * e * p.x3;
  const y = m * m * m * p.y0 + 3 * m * m * e * c1.y + 3 * m * e * e * c2.y + e * e * e * p.y3;
  const skim = clamp((y - (SKIM_Y - 70)) / 60) * (1 - seg(u, 0.88, 1));
  return {x, y, o: Math.min(1, u * 6) * (1 - seg(u, 0.85, 1)), u, skim};
};

// ---------------------------------------------------------------- the extraction row
export const RING_C = {x: 2950, y: 470, r: 290, s: 0.62};
export const ringIndexOfRow = (i: number) => RING.findIndex((g) => g.row === i);
/** ring flight of RING[g]: 8 cards, staggered */
export const ringA = (g: number) => B.ringA + 0.1 * g;
export const ringB = (g: number) => B.ringB - 0.4 + 0.1 * g;
export const rowShown = (i: number, t: number) => {
  if (HERO_TO_ROW.includes(i)) return t >= B.rowB ? 1 : 0;
  return easeOutCubic(seg(t, 19.0 + 0.12 * i, 19.5 + 0.12 * i));
};
export const rowState = (i: number, t: number) => {
  let x = rowX(i);
  let y = ROW_CARD.y;
  let s = 1;
  let o = rowShown(i, t);
  const g = ringIndexOfRow(i);
  if (g >= 0) {
    const u = eio(seg(t, ringA(g), ringB(g)));
    const a = (RING[g].ang * Math.PI) / 180;
    x = lerp(x, RING_C.x + RING_C.r * Math.cos(a), u);
    y = lerp(y, RING_C.y + RING_C.r * Math.sin(a), u) - 60 * Math.sin(Math.PI * u);
    s = lerp(1, RING_C.s, u);
    if (g === 3) s *= 1 + 0.3 * eio(seg(t, B.provA + 0.2, B.provA + 0.8)) * (1 - seg(t, PROV_END, B.s5End));
  } else {
    o *= lerp(1, 0.22, seg(t, B.ringA, B.ringA + 0.8));
  }
  o *= 1 - seg(t, B.outA + 0.1, B.outA + 1.0);
  const dim = lerp(1, 0.78, seg(t, B.s3End, B.s3End + 1)) * lerp(1, 1 / 0.78, seg(t, B.ringA, B.ringB));
  return {x, y, s, o, dim};
};
/** text layout inside a row card (local, relative to card centre) */
export const ROW_TXT = {fs: 17, x: 14, y0: 88, lh: 29};
export const spanLocal = (c: number, e: number) => {
  const en = ROW[c].ents[e];
  const line = ROW[c].lines[en.line];
  const x0 = ROW_TXT.x + tw(line.slice(0, en.at), ROW_TXT.fs);
  const w = tw(en.name, ROW_TXT.fs);
  const yb = ROW_TXT.y0 + en.line * ROW_TXT.lh;
  return {x: x0 - ROW_CARD.w / 2, y: yb - ROW_TXT.fs + 1 - ROW_CARD.h / 2, w, h: ROW_TXT.fs + 6};
};
export const spanWorld = (c: number, e: number, t: number) => {
  const st = rowState(c, t);
  const l = spanLocal(c, e);
  return {x: st.x + (l.x + l.w / 2) * st.s, y: st.y + l.y * st.s, s: st.s};
};

// ---------------------------------------------------------------- 马灯 = the LLM
export const LAMP = {x0: 2560, x1: 4660};
export const lampLit = (c: number) => B.lampA + ((rowX(c) - 30 - LAMP.x0) / (LAMP.x1 - LAMP.x0)) * (B.lampB - B.lampA);
export const lampState = (t: number) => {
  if (t < B.ringA) {
    const u = seg(t, B.lampA, B.lampB);
    const o = seg(t, B.lampA - 0.6, B.lampA) * (1 - seg(t, B.lampB, B.lampB + 0.5));
    return {x: lerp(LAMP.x0, LAMP.x1, u), y: 655 + 7 * Math.sin(t * 5.1), o, cone: o, mode: 'scan' as const};
  }
  const u = eio(seg(t, B.lamp2A, B.lamp2B));
  const o = seg(t, B.lamp2A, B.lamp2A + 0.4) * (1 - seg(t, B.provA - 1.3, B.provA - 0.7));
  return {x: lerp(2760, 3362, u), y: lerp(170, 452, u) + 5 * Math.sin(t * 4.3), o, cone: 0, mode: 'write' as const};
};

// ---------------------------------------------------------------- tokens
export const tokEmerge = (k: number) => lampLit(TOKENS[k].c) + 0.12 + 0.17 * TOKENS[k].e;
const R0 = {x: RING_C.x, y: RING_C.y};
/** [start, end] of the move that takes token k into its entity */
export const mergeWindow = (k: number): [number, number] => {
  const ei = entityOf(k);
  const E = ENTITIES[ei];
  if (E.mode === 'hero') {
    const m = E.members.indexOf(k);
    if (m >= 0) return [B.sameA + 0.12 * m, B.sameB];
    return [B.aliasA + 0.15 * (E.aliases ?? []).indexOf(k), B.aliasB];
  }
  const a = B.bgA + 0.3 * (E.bg ?? 0);
  return [a, a + 1.25];
};
export const entityOf = (k: number) => ENTITIES.findIndex((e) => e.members.includes(k) || (e.aliases ?? []).includes(k));
/** time the entity becomes canonical (gold) and when its alias line appears */
export const entityTimes = (ei: number) => {
  const E = ENTITIES[ei];
  if (E.mode === 'hero') return {gold: B.sameB, alias: B.aliasB};
  const end = mergeWindow(E.members[0])[1];
  return {gold: end, alias: end};
};
/** the far 玉门关 answers when its name is read out of PDF #02, and again when footnote ③ leads back there */
export const YUMEN_FLASH = [lampLitTok(YUMEN_K), B.provA + 0.65];
function lampLitTok(k: number) {
  return lampLit(TOKENS[k].c) + 0.12 + 0.17 * TOKENS[k].e;
}
export const entityPos = (ei: number, t: number) => {
  const E = ENTITIES[ei];
  const p = {x: E.pos[0], y: E.pos[1]};
  const u = eio(seg(t, B.ringA, B.ringB));
  if (ei === HERO_E) return {x: lerp(p.x, R0.x, u), y: lerp(p.y, R0.y, u)};
  // everybody else makes room for the hero's ring
  return {x: p.x + (p.x - R0.x) * 0.32 * u, y: p.y + (p.y - R0.y) * 0.25 * u};
};
export type TokState = {x: number; y: number; o: number; show: boolean; lead: boolean; merged: boolean; hl: number};
export const tokState = (k: number, t: number): TokState => {
  const tok = TOKENS[k];
  const ei = entityOf(k);
  const E = ENTITIES[ei];
  const lead = E.members[0] === k;
  const tE = tokEmerge(k);
  const hl = seg(t, tE - 0.35, tE - 0.08);
  if (t < tE) {
    const sp = spanWorld(tok.c, tok.e, t);
    return {x: sp.x, y: sp.y, o: 0, show: false, lead, merged: false, hl};
  }
  const sp = spanWorld(tok.c, tok.e, Math.min(t, B.ringA));
  const rise = easeOutCubic(seg(t, tE, tE + 0.85));
  const home = {x: tok.home[0], y: tok.home[1]};
  let x = lerp(sp.x, home.x, rise);
  let y = lerp(sp.y, home.y, rise) - 30 * Math.sin(Math.PI * rise);
  const [m0, m1] = mergeWindow(k);
  const target = entityPos(ei, t);
  let merged = false;
  if (t >= m0) {
    const u = eio(seg(t, m0, m1));
    const dx = target.x - home.x;
    const dy = target.y - home.y;
    const L = Math.hypot(dx, dy) || 1;
    const bow = (k % 2 ? 1 : -1) * Math.min(80, L * 0.18) * Math.sin(Math.PI * u);
    x = lerp(home.x, target.x, u) + (-dy / L) * bow;
    y = lerp(home.y, target.y, u) + (dx / L) * bow;
    merged = u >= 1;
  }
  if (merged) {
    x = target.x;
    y = target.y;
  }
  const show = !merged || lead;
  let o = seg(t, tE, tE + 0.2);
  if (ei !== HERO_E) o *= lerp(1, 0.12, seg(t, B.ringA, B.ringA + 0.9));
  o *= 1 - seg(t, B.outA, B.outA + 1.1);
  return {x, y, o, show, lead, merged, hl};
};
/** dimming of everything but the hero group while it is introduced */
export const focusDim = (k: number, t: number) => {
  const ei = entityOf(k);
  const inHero = ei === HERO_E;
  const d = seg(t, B.hiA, B.hiA + 0.6) * (1 - seg(t, B.aliasB - 0.2, B.aliasB + 0.3));
  return inHero ? 1 : lerp(1, 0.38, d);
};

// ---------------------------------------------------------------- wiki typing schedule
export const WIKI_TXT = {x: WIKI_PAGE_X(), y0: 360, lh: 35, fs: 21, maxW: 562};
function WIKI_PAGE_X() {
  return 3420 + 40;
}
export const WIKI_CHARS = WIKI_RUNS.reduce((n, r) => n + (r.t ? [...r.t].length : 0), 0);
export const typed = (t: number) => Math.floor(WIKI_CHARS * seg(t, B.typeA, B.typeB) + 1e-6);
/** for each run: [tStart, tEnd] of its typing */
export const RUN_TIMES = (() => {
  let n = 0;
  return WIKI_RUNS.map((r) => {
    const len = r.t ? [...r.t].length : 0;
    const a = B.typeA + (n / WIKI_CHARS) * (B.typeB - B.typeA);
    n += len;
    const b = B.typeA + (n / WIKI_CHARS) * (B.typeB - B.typeA);
    return [a, b] as [number, number];
  });
})();

export const heroEntity = (): Entity => ENTITIES[HERO_E];
