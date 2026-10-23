// Chapter 1 animatic: export every audible beat (seconds) → out/events_ch1.json, consumed by scripts/sfx_ch1.py.
import fs from 'node:fs';
import {B, cam, CAM_KEYS, blockSeen, docBurst, GDOCS, gdocScreen, PARTICLES, tokEmerge, mergeWindow, entityTimes, RUN_TIMES, rowShown, lampState, heroXf, STEP_AT, RELAY, igniteAt, YUMEN_FLASH, LAST_RELAY} from '../src/chapter1/model';
import {HERO_BLOCKS, HERO_CHUNKS, HERO_TO_ROW, TOKENS, ENTITIES, WIKI_RUNS, WIKI_RELATED, rowX, RING, tokType, DOCS, entityOf} from '../src/chapter1/data';
import {CONST, CONST_TA, FLYERS, MOTE_LEAD, flyStart} from '../src/chapter1/Wiki';
import {MARKS, landView} from '../src/chapter1/Land';
import {CARAVAN_WIN, RIPPLE_AT, gust} from '../src/chapter1/Life';
import {kP} from '../src/chapter1/ground';
import {WINDOWS, ASSIGN, CAMP} from '../src/chapter1/Finale';

const clamp1 = (v: number) => Math.max(-1, Math.min(1, v));
const pan = (sx: number) => clamp1((sx / 1920) * 2 - 1);
const wpan = (x: number, t: number) => {
  const c = cam(t);
  return pan(960 + (x - c.x) * c.z);
};
const r3 = (v: number) => Math.round(v * 1000) / 1000;
const markPan = (i: number, t: number) => {
  const v = landView(t);
  const m = MARKS[Math.min(i, MARKS.length - 1)];
  return pan(960 + (m.X - v.cx) * kP(v, m.p));
};

// camera moves: consecutive keys that actually move (screen-space magnitude)
const moves = CAM_KEYS.slice(1)
  .map((k, i) => {
    const p = CAM_KEYS[i];
    const mag = Math.hypot((k.x - p.x) * k.z, (k.y - p.y) * k.z) + Math.abs(Math.log(k.z / p.z)) * 900;
    return {a: p.t, b: k.t, mag: r3(mag), dir: Math.sign(k.x - p.x)};
  })
  .filter((m) => m.mag > 20 && m.b - m.a < 6);

const lampPath: number[][] = [];
for (let t = 20.6; t <= 55.3; t += 0.05) {
  const L = lampState(t);
  lampPath.push([r3(t), r3(wpan(L.x, t)), r3(L.o)]);
}

const ev = {
  B,
  steps: [2.2, B.s1End, B.s2End, B.s3End, B.s4End].map((t, i) => ({t, pan: pan(640 + 128 * (i + 1))})),
  moves,
  fan: DOCS.slice(1).map((d, i) => ({t: r3(B.fanA + 0.07 * (i + 1)), pan: pan(d.x)})),
  blocks: HERO_BLOCKS.map((b, i) => ({t: r3(blockSeen(i)), kind: b.kind, pan: pan(heroXf(blockSeen(i)).x)})),
  explode: HERO_BLOCKS.map((_, i) => r3(B.explA + 0.13 * i)),
  blades: HERO_CHUNKS.map((_, j) => r3(B.cutA + 0.15 * j)),
  bursts: DOCS.slice(1).map((d, i) => ({t: r3(docBurst(i + 1)), pan: r3(wpan(d.x, docBurst(i + 1)))})),
  gdocs: GDOCS.map((g) => ({t: r3(g.tb), pan: r3(pan(gdocScreen(g, g.tb).x)), k: r3(gdocScreen(g, g.tb).k)})),
  particles: PARTICLES.map((p) => [r3(p.ts), r3(p.dur)]),
  rowLand: Array.from({length: 8}, (_, i) => {
    const t = HERO_TO_ROW.includes(i) ? B.rowB - 0.15 : 19.0 + 0.12 * i + 0.22;
    return {t: r3(t), pan: r3(wpan(rowX(i), t)), hero: HERO_TO_ROW.includes(i)};
  }),
  lampPath,
  tokens: TOKENS.map((tk, k) => ({t: r3(tokEmerge(k)), type: tokType(k), pan: r3(wpan(tk.home[0], tokEmerge(k))), ent: entityOf(k)})),
  merges: TOKENS.map((_, k) => ({k, a: r3(mergeWindow(k)[0]), b: r3(mergeWindow(k)[1]), ent: entityOf(k)})),
  entities: ENTITIES.map((E, ei) => {
    const T = entityTimes(ei);
    return {ei, gold: r3(T.gold), alias: r3(T.alias), mode: E.mode, type: E.type, n: E.members.length + (E.aliases ?? []).length, pan: r3(wpan(E.pos[0], T.gold))};
  }),
  ring: RING.map((_, g) => ({a: r3(B.ringA + 0.12 * g), b: r3(B.ringB - 0.3 + 0.12 * g)})),
  runs: WIKI_RUNS.map((r, i) => ({a: r3(RUN_TIMES[i][0]), b: r3(RUN_TIMES[i][1]), n: r.t ? [...r.t].length : 0, fn: r.fn ?? null, src: r.src ?? null})),
  chips: WIKI_RELATED.map((_, i) => r3(B.chipsA + 0.1 * i)),
  flyers: FLYERS.map((_, f) => ({t: r3(flyStart(f) + 0.8), pan: r3(pan(WINDOWS[ASSIGN[f]].x))})),
  rowShownCheck: r3(rowShown(0, 19.6)),
  // 烽燧 relay: the fire leaves beacon i and lights beacon i+1 (screen pan of each end)
  relays: STEP_AT.map((s, i) => ({a: r3(s - RELAY.lead), b: r3(igniteAt(i)), p0: r3(markPan(i, s - RELAY.lead)), p1: r3(markPan(i + 1, igniteAt(i)))})),
  // 最后一跳: ⑥ hands its fire to the campfire on the cliff top
  lastRelay: {a: r3(LAST_RELAY.a), b: r3(LAST_RELAY.b), p0: r3(markPan(MARKS.length - 1, LAST_RELAY.a)), p1: r3(pan(CAMP.x))},
  gustPath: Array.from({length: Math.ceil(B.dur / 0.05) + 1}, (_, j) => [r3(j * 0.05), r3(gust(j * 0.05))]),
  caravan: [...CARAVAN_WIN, [59.45, 60.3, 64.2, 65]],
  yumen: YUMEN_FLASH.map((tf) => ({t: r3(tf), pan: r3(markPan(0, tf))})),
  ripple: r3(RIPPLE_AT),
  motes: CONST.map((p, i) => ({a: r3(CONST_TA[i] - MOTE_LEAD), b: r3(CONST_TA[i]), pan: r3(wpan(p.x, CONST_TA[i]))})),
  cliff: r3(B.caveA - 0.3),
  ridge: 59.45,
};
fs.mkdirSync('out', {recursive: true});
fs.writeFileSync('out/events_ch1.json', JSON.stringify(ev));
console.log('ch1 events: moves', moves.map((m) => `${m.a}-${m.b}:${m.mag.toFixed(0)}`).join(' '), '| tokens', ev.tokens.length, '| entities', ev.entities.length, '| runs', ev.runs.length, '| gdocs', ev.gdocs.length, '| relays', ev.relays.map((r) => `${r.a}->${r.b} ${r.p0}/${r.p1}`).join(' '), '| particles', ev.particles.length);
