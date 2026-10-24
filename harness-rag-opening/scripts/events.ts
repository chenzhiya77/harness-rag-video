// Export every audible beat (in REAL seconds) so the sound design is frame-locked to the animation.
import fs from 'node:fs';
import {BEAT, curtainPassTime, storyToReal, timeSpeed, DURATION_FRAMES, FPS} from '../src/lib/timeline';
import {recentFootfalls} from '../src/characters/mascotRig';
import {DUCK_STEPS, LEAP} from '../src/characters/duckMotion';
import {STEPS, CARD, LAST, beaconIgniteT} from '../src/stage/IngestionStage';
import {CAMP, FOX, foxLandings, foxState, sweepMotes, SWEEP} from '../src/desert/extras';
import {edgeX} from '../src/fx/Curtain';
import {computeStory, layerXform} from '../src/lib/story';

const R = (t: number) => storyToReal(t);
const hooves = recentFootfalls(7.5, 7.5).map((f) => ({t: R(f.t), near: f.near, g: f.g}));
const duckSteps = DUCK_STEPS.map((s) => R(s.t));
const L1 = [0.45, 0.58, 0.71, 0.9, 0.96, 1.02, 1.08, 1.14, 1.2, 1.26, 1.42, 1.5, 1.58];
const L2 = [3.02, 3.17, 3.32, 3.47, 3.62, 3.77, 3.95, 4.1, 4.27, 4.47, 4.66];
const cards = STEPS.map((s) => R(curtainPassTime(s.x - CARD.w / 2) + 0.08));
// 夜 · 大漠: the 烽燧 behind each card catches fire when the flow line reaches it (story time → real)
const beacons = STEPS.map((s, i) => ({t: R(beaconIgniteT(i, curtainPassTime(STEPS[0].x) + 0.25, curtainPassTime(STEPS[LAST].x) + 0.35)), pan: Math.max(-1, Math.min(1, (s.x / 1920) * 2 - 1))}));
const speed = Array.from({length: Math.ceil((DURATION_FRAMES / FPS) * 100)}, (_, i) => timeSpeed(i / 100));
// ---- desert world extras: fox, camp, sand → data sweep (desert theme only)
const pan = (x: number) => Math.max(-1, Math.min(1, (x / 1920) * 2 - 1));
const camAt = (T: number) => computeStory(Math.round(R(T) * FPS), FPS).cam;
const screenX = (u: number, z: number, T: number) => {
  const {k, tx} = layerXform(camAt(T), z);
  return 960 + (u - 960) * k + tx;
};
const wipeT = (u: number, z: number, y: number) => {
  for (let T = BEAT.curtainStart; T < BEAT.curtainStart + 3; T += 0.002) if (edgeX(y, T) > screenX(u, z, T)) return T;
  return BEAT.curtainStart + 3;
};
const foxPan = (T: number) => pan(screenX(foxState(T).x, 1, T));
const campTrack = Array.from({length: 66}, (_, i) => {
  const T = i * 0.1;
  return {t: R(T), pan: pan(screenX(CAMP.fireX, 3.6, T))};
});
const motes = sweepMotes();
const desert = {
  fox: {
    peek: R(FOX.peek),
    up: R(FOX.up),
    glint: R(FOX.glint),
    startle: R(FOX.startle),
    hopLand: R(FOX.run),
    leap: R(FOX.leap),
    gone: R(FOX.gone),
    pan: foxPan(FOX.startle),
    lands: foxLandings().map((l) => ({t: R(l.t), pan: foxPan(l.t)})),
    leapPan: foxPan(FOX.leap),
  },
  camp: {track: campTrack, wipe: R(wipeT(CAMP.fireX, 3.6, CAMP.fireY))},
  sweep: {
    t0: R(SWEEP.t0),
    pages: motes.filter((m) => m.kind === 'page').map((m) => ({ts: R(m.ts), ta: R(m.ta), x0: edgeX(m.y0, m.ts), flip: m.flip})),
    sand: motes.filter((m) => m.kind === 'sand').map((m) => ({ts: R(m.ts), ta: R(m.ta + SWEEP.snap), lands: m.lands, x0: edgeX(m.y0, m.ts), tx: m.tx, hue: m.hue})),
  },
};
const ev = {
  duration: DURATION_FRAMES / FPS,
  hooves,
  duckSteps,
  glyphs1: L1.map(R),
  glyphs2: L2.map(R),
  q: R(BEAT.drop),
  notice: R(BEAT.duckNotice),
  hop: R(BEAT.drop),
  hang: [R(BEAT.hopEnd), R(2.66)],
  drop: [R(2.66), R(BEAT.land)],
  land: R(BEAT.land),
  peel: [R(BEAT.peelOut), R(BEAT.runStart)],
  takeoff: R(BEAT.takeoff),
  apex: R(LEAP.apexT),
  mount: R(BEAT.mount),
  onward: R(BEAT.onward),
  curtain: [R(BEAT.curtainStart), R(BEAT.camStop + 0.4)],
  letterbox: R(BEAT.letterboxOpen),
  cards,
  beacons,
  // first data packet reaches the last card (Wiki): packets leave card 1 at curtain pass + 0.5 s, 300 px/s
  packetDock: R(curtainPassTime(STEPS[0].x) + 0.5) + (STEPS[STEPS.length - 1].x - STEPS[0].x) / 300,
  speed,
  desert,
};
fs.mkdirSync('out', {recursive: true});
fs.writeFileSync('out/events.json', JSON.stringify(ev));
console.log('desert: fox startle', desert.fox.startle.toFixed(2), 'lands', desert.fox.lands.length, 'camp wipe', desert.camp.wipe.toFixed(2), 'sand lands', desert.sweep.sand.filter((m) => m.lands).length);
console.log('hooves', hooves.length, 'steps', duckSteps.length, 'mount', ev.mount.toFixed(3), 'apex', ev.apex.toFixed(3), 'cards', cards.map((c) => c.toFixed(2)).join(','), 'beacons', beacons.map((b) => b.t.toFixed(2)).join(','));
