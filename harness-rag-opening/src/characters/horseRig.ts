import {clamp, easeInOutSine, frac, lerp, ring, smoothstep} from '../lib/math';
import {BEAT, GAIT, GROUND_Y, gaitParams, horseBody, horseX, phaseToTime, horsePhase} from '../lib/timeline';

export const HIP = {front: {x: 96, y: -196}, hind: {x: -112, y: -200}};
export const SEGL = {a: 96, b: 86, hoof: 20};
export const NEUTRAL = {front: 10, hind: -4};
export const FAR = {dx: -9, dy: -2, ground: -4};
export const PIVOT = {x: 0, y: -215};
export const SADDLE = {x: 6, y: -271};

export type LegId = 'LF' | 'RF' | 'LH' | 'RH';
export const LEGS: {id: LegId; front: boolean; near: boolean}[] = [
  {id: 'RH', front: false, near: false},
  {id: 'RF', front: true, near: false},
  {id: 'LH', front: false, near: true},
  {id: 'LF', front: true, near: true},
];

export const bodyFrame = (T: number) => {
  const b = horseBody(T);
  const x = horseX(T);
  // reaction when the duck lands on the back: back dips, then rebounds
  const dip = 7 * ring(T - BEAT.mount, 2.6, 6);
  const bob = b.bob + dip;
  const pr = (b.pitch * Math.PI) / 180;
  const c = Math.cos(pr);
  const s = Math.sin(pr);
  const apply = (lx: number, ly: number) => {
    const dx = lx - PIVOT.x;
    const dy = ly - PIVOT.y;
    return {x: x + PIVOT.x + dx * c - dy * s, y: GROUND_Y + bob + PIVOT.y + dx * s + dy * c};
  };
  return {...b, x, bob, apply};
};

export const saddleWorld = (T: number) => bodyFrame(T).apply(SADDLE.x, SADDLE.y);

const ik = (hx: number, hy: number, tx: number, ty: number, a: number, b: number, bend: number) => {
  const dx = tx - hx;
  const dy = ty - hy;
  const d = Math.hypot(dx, dy);
  const stretch = clamp(d / ((a + b) * 0.995), 1, 1.09);
  const A = a * stretch;
  const B = b * stretch;
  const dc = clamp(d, Math.abs(A - B) + 1, (A + B) * 0.999);
  const th = Math.atan2(dy, dx);
  const alpha = Math.acos(clamp((A * A + dc * dc - B * B) / (2 * A * dc), -1, 1));
  const ang = th + bend * alpha;
  const kx = hx + A * Math.cos(ang);
  const ky = hy + A * Math.sin(ang);
  const la = Math.atan2(ty - ky, tx - kx);
  return {kx, ky, ex: kx + B * Math.cos(la), ey: ky + B * Math.sin(la), lowerAng: la};
};

export type LegPose = {id: LegId; front: boolean; near: boolean; hip: {x: number; y: number}; knee: {x: number; y: number}; fet: {x: number; y: number}; hoofAng: number; lift: number; stance: boolean};

export const legPoses = (T: number): LegPose[] => {
  const gp = gaitParams(T);
  const fr = bodyFrame(T);
  return LEGS.map((leg) => {
    const off = lerp(GAIT.walk.offsets[leg.id], GAIT.gallop.offsets[leg.id], gp.g);
    const p = frac(fr.phi + off);
    const base = leg.front ? HIP.front : HIP.hind;
    const hl = {x: base.x + (leg.near ? 0 : FAR.dx), y: base.y + (leg.near ? 0 : FAR.dy)};
    const hip = fr.apply(hl.x, hl.y);
    const n = leg.front ? NEUTRAL.front : NEUTRAL.hind;
    let rel: number;
    let lift = 0;
    let u = -1;
    if (p < gp.beta) {
      rel = gp.S / 2 - gp.S * (p / gp.beta);
    } else {
      u = (p - gp.beta) / (1 - gp.beta);
      rel = -gp.S / 2 + gp.S * easeInOutSine(u);
      lift = gp.lift * Math.sin(Math.PI * Math.pow(u, 0.8));
    }
    const groundY = GROUND_Y + (leg.near ? 0 : FAR.ground);
    const tx = fr.x + hl.x + n + rel;
    const ty = groundY - SEGL.hoof - lift;
    const r = ik(hip.x, hip.y, tx, ty, SEGL.a, SEGL.b, leg.front ? -1 : 1);
    const curl = leg.front ? 78 : 48;
    const hoofAng = u < 0 ? 84 : (r.lowerAng * 180) / Math.PI + curl * Math.sin(Math.PI * Math.min(1, u * 1.15));
    return {id: leg.id, front: leg.front, near: leg.near, hip, knee: {x: r.kx, y: r.ky}, fet: {x: r.ex, y: r.ey}, hoofAng, lift, stance: u < 0};
  });
};

/** recent touchdowns of every leg (for hoof dust + sound sync) */
export const recentFootfalls = (T: number, window = 0.7) => {
  const out: {t: number; x: number; y: number; near: boolean; g: number}[] = [];
  const phiNow = horsePhase(T);
  const phiThen = horsePhase(Math.max(0, T - window));
  for (const leg of LEGS) {
    // touchdown when frac(phi + off) == 0 -> phi = k - off (offset varies slowly; use offset at T)
    const off = lerp(GAIT.walk.offsets[leg.id], GAIT.gallop.offsets[leg.id], gaitParams(T).g);
    for (let k = Math.ceil(phiThen + off); k <= Math.floor(phiNow + off); k++) {
      const t = phaseToTime(k - off);
      if (t < 0 || t > T) continue;
      const gp = gaitParams(t);
      const base = leg.front ? HIP.front : HIP.hind;
      const n = leg.front ? NEUTRAL.front : NEUTRAL.hind;
      out.push({t, x: horseX(t) + base.x + (leg.near ? 0 : FAR.dx) + n + gp.S / 2, y: GROUND_Y + (leg.near ? 0 : FAR.ground), near: leg.near, g: gp.g});
    }
  }
  return out;
};

export type HorseExpr = {eye: 'open' | 'blink' | 'happy' | 'wide'; ear: number; toss: number};
export const horseExpr = (T: number): HorseExpr => {
  const blinkAt = [1.2, 3.55, 7.3];
  let eye: HorseExpr['eye'] = 'open';
  for (const b of blinkAt) if (T > b && T < b + 0.13) eye = 'blink';
  if (T > BEAT.mount + 0.02 && T < BEAT.mount + 0.2) eye = 'wide';
  if (T >= BEAT.mount + 0.2) eye = 'happy';
  const perk = smoothstep(BEAT.mount, BEAT.mount + 0.12, T);
  const twitch = Math.sin(T * 1.3) * 3 + (T > 2.0 && T < 2.4 ? ring(T - 2.0, 4, 6) * 10 : 0);
  return {
    eye,
    ear: lerp(twitch, -16, perk) - 10 * smoothstep(5.2, 5.6, T),
    toss: -9 * ring(T - (BEAT.mount + 0.05), 1.8, 4),
  };
};
