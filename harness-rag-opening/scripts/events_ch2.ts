// Chapter 2 animatic (第 29 轮): every audible beat (chapter seconds) → out/events_ch2.json, consumed by scripts/sfx_ch2.py.
// 0–6 s / 62.2–68 s come from the 2.5D camp (src/ch2camp: the camera model, the question's and the answer's own timing, read from
// public/ch2camp/ask/*.json); 6–62.2 s from the previz data (public/ch2previz: sky.json 6–26 s, scene.json 26–58 s, ret.json 57–62.2 s)
// plus the few beats the previz scene code fixes itself (the 26.0 / 60.6 s whites, the hall's lighting, the silver silk).
import fs from 'node:fs';
import {Question} from '../src/ch2camp/question';
import {A_T, Answer} from '../src/ch2camp/answer';
import {BACK0, BACK1, BLACK, CATCH, DUCK_Z, EYE_PX, KEY_B, OUT0, PUSH, T_HOLD, camAt, eyeDist} from '../src/ch2camp/model';
// the silver silk's flash in the hall: world8.ts SILK_T0 / SILK_D (world8 needs three, which only the bundle resolves)
const SILK_T0 = 52.8, SILK_D = 0.3;

const r3 = (v: number) => Math.round(v * 1000) / 1000;
const clamp1 = (v: number) => Math.max(-1, Math.min(1, v));
const panX = (x: number) => r3(clamp1((x / 1920) * 2 - 1));
const json = (p: string) => JSON.parse(fs.readFileSync(p, 'utf8'));

// ---------------------------------------------------------------- the camp (0–6 s, 62.2–68 s)
const ASK = 'public/ch2camp/ask/';
const camp = json(ASK + 'camp.json');
const Q = new Question(camp.info.arc, json(ASK + 'q/question.json'), camp.motion.dust, camp.motion.arc_len);
const intoEye = (i: number) => {
  for (let t = 3.0; t < 6.2; t += 0.001) if (Q.glyphS(i, t).s >= Q.Ltot) return r3(t);
  return -1;
};
// (r32: ANS_DIR=a32 EVENTS_OUT=out/events_ch2_r32.json for the answer's new layout -- the stream's beats follow it)
const am = json(ASK + (process.env.ANS_DIR ?? 'a') + '/answer.json');
const A = new Answer(am);
/** the camera's motion as a rate the ear can follow: speed over the distance to what it looks at (1/s) */
const rate = (t0: number, t1: number, look: (t: number) => number, step = 0.01) => {
  const out: number[][] = [];
  for (let t = t0; t <= t1 + 1e-9; t += step) {
    const a = camAt(t - step / 2).c, b = camAt(t + step / 2).c;
    out.push([r3(t), r3(Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z) / step / Math.max(0.05, look(t)))]);
  }
  return out;
};
const toDuck = (t: number) => DUCK_Z - camAt(t).c.z;
// the push into the eye: how fast the eye's distance shrinks, in e-folds per second
const push: number[][] = [];
for (let t = PUSH; t <= BLACK + 1e-9; t += 0.01) push.push([r3(t), r3((Math.log(eyeDist(t - 0.005)) - Math.log(eyeDist(t + 0.005))) / 0.01)]);
// the way out: where the camera's speed starts to fall (the brake in front of the fire)
let brake = OUT0;
{
  let vmax = 0;
  for (let t = OUT0 + 0.05; t < KEY_B; t += 0.005) {
    const a = camAt(t - 0.0025).c, b = camAt(t + 0.0025).c;
    const v = Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z) / 0.005;
    if (v > vmax) vmax = v;
    else if (v < 0.97 * vmax) {
      brake = r3(t);
      break;
    }
  }
}
const items = am.items as {kind: string; ch?: string; x: number}[];
const ev = {
  dur: 68,
  camp: {
    hold: T_HOLD,
    // 0–1.6 s: down to the cliff lip and up over it (round 27): the lip is lowest 0.62 s, the camera clears it 0.98 s
    lip: [0.62, 0.98],
    titleOut: [0.15, 0.45],
    rise: rate(0, 1.6, toDuck),
    // every glyph pops out of the same cursor over the user's head (the arc's start), then flies left into the eye
    q: Q.glyphs.map((g, i) => ({ch: g.ch, emit: r3(g.tEmit), eye: intoEye(i), pan: panX(Q.ctrl[0][0])})),
    eyePan: panX(EYE_PX[0]),
    catch: CATCH,
    push,
    black: BLACK,
    out: OUT0,
    brake,
    away: rate(OUT0, KEY_B, toDuck),
    key: KEY_B,
    back: [BACK0, BACK1],
    backRate: rate(BACK0, BACK1, toDuck),
    A: A_T,
    answer: items.map((it, i) => ({k: it.kind, ch: it.ch ?? '', t: r3(A.tOut[i]), pan: panX(it.x)})),
  },
};

// ---------------------------------------------------------------- the previz (6–62.2 s)
const PV = 'public/ch2previz/';
const sky = json(PV + 'sky.json');
const scene = json(PV + 'scene.json');
const ret = json(PV + 'ret.json');
/** pan of a world point seen from a previz camera row [x, y, z, qx, qy, qz, qw, vfov, ...] (±1 at the frame's edges) */
const panFrom = (cam: number[], p: number[]) => {
  const [x, y, z, qx, qy, qz, qw] = cam;
  const n = Math.hypot(qx, qy, qz, qw);
  const q = [-qx / n, -qy / n, -qz / n, qw / n];
  const v = [p[0] - x, p[1] - y, p[2] - z];
  // rotate v by q (camera space)
  const [a, b, c, w] = q;
  const tx = 2 * (b * v[2] - c * v[1]), ty = 2 * (c * v[0] - a * v[2]), tz = 2 * (a * v[1] - b * v[0]);
  const cx = v[0] + w * tx + (b * tz - c * ty), cz = v[2] + w * tz + (a * ty - b * tx), cy = v[1] + w * ty + (c * tx - a * tz);
  const hf = Math.atan(Math.tan(((cam[7] * Math.PI) / 180) / 2) * (16 / 9));
  return {pan: r3(clamp1(Math.atan2(cx, -cz) / hf)), up: r3(Math.atan2(cy, Math.hypot(cx, cz)))};
};
const skyRow = (t: number) => sky.cam[Math.max(0, Math.min(sky.cam.length - 1, Math.round((t - sky.t0) * sky.fps_samples)))];
const series = (ts: number[], vs: number[]) => ts.map((t, i) => [r3(t), r3(vs[i])]);
const lant = scene.seg8.lant as number[][];
const lantOn: number[][] = [];
for (let k = 0; k < lant.length; k += 6) lantOn.push([r3(scene.seg8.t0 + k / scene.fps_samples), r3(lant[k][3])]);
Object.assign(ev, {
  sky: {
    keys: sky.keys,
    // ten choreographed fly-by stars (world1.ts): when each passes, and from which side
    fly: (sky.fly as number[][]).map((f) => ({t: f[0], ...panFrom(skyRow(f[0]), [f[1], f[2], f[3]])})),
    // the planet flung away at the brake, its graze on #07, the hit on #02 (pans from the camera)
    planet: [19.5, 19.7, 19.865, 20.0].map((t) => ({t, ...panFrom(skyRow(t), sky.planet[Math.round((t - sky.t0) * sky.fps_samples)])})),
    camV: series(sky.model.t, sky.model.cam_v),
    // the hit card's three word pairs (Ch2Previz HitCard: T_REF0 + 0.018 i; the 唐僧 ↔ 玄奘 one faint)
    pairs: (sky.chunk.pairs as number[][]).map((p, i) => ({t: r3(sky.keys.T_REF0 + 0.018 * i), s: p[4]})),
    flash: [sky.keys.T_FL0, sky.keys.T_FLP, sky.keys.T_FL1],
  },
  pond: {
    keys: scene.keys,
    keys8: scene.keys8,
    camV: series(scene.model.t, scene.model.cam_v),
    camV8: series(scene.model8.t, scene.model8.cam_v),
    // world.ts: the bird forms 26.55 s, flaps 27.6–29.6 s (sin 19 t); the cloud puff that hides the 30.0 s cut
    birdForm: 26.55,
    flaps: [27.6, 29.6, 19 / (2 * Math.PI)],
    // world8.ts: the bird hits the water 49.5–49.6 s, its glyphs loosen 49.55–49.9 s and coil into the fish 49.9–50.25 s
    coil: [49.55, 49.9, 50.25],
    lant: lantOn,
  },
  hall: {
    // world8.ts: silt off the face 52.42 s, the table of contents lights up (centre 52.55, 8 chapters 52.7, sources' rim 52.9 s),
    // the gold threads tighten 56.0–57.2 s; the silver silk's flash (SILK_T0, SILK_D)
    silt: 52.42, centre: 52.55, chapters: 52.7, rim: 52.9, gold: [56.0, 57.2], silk: [SILK_T0, r3(SILK_T0 + SILK_D)],
  },
  ret: {
    keys: ret.keys,
    v: series(ret.hud.t, ret.hud.v),
    d: series(ret.hud.t, ret.hud.d),
    // Ch2Previz.tsx: the crown over the lens 59.245–59.33 s, the white 60.55–60.75 s, into the previz's dark 62.05–62.13 s
    crown: [59.245, 59.33], white: [60.55, 60.6, 60.75], dark: [62.05, 62.13],
  },
});
fs.mkdirSync('out', {recursive: true});
fs.writeFileSync(process.env.EVENTS_OUT ?? 'out/events_ch2.json', JSON.stringify(ev));
const E = ev as typeof ev & {sky: {fly: {t: number; pan: number}[]}};
console.log('ch2 events: question', ev.camp.q.length, 'glyphs', ev.camp.q[0].emit, '→', ev.camp.q[ev.camp.q.length - 1].emit, '| into the eye', ev.camp.q[0].eye, '→', ev.camp.q[ev.camp.q.length - 1].eye,
  '| answer', ev.camp.answer.length, 'items | brake', ev.camp.brake, '| fly-bys', E.sky.fly.map((f) => `${f.t}:${f.pan}`).join(' '));
