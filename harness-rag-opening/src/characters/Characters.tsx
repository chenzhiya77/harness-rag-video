import React from 'react';
import {Layer, project, useStory} from '../lib/story';
import {curtainActive, edgeX} from '../fx/Curtain';
import {isDesert} from '../lib/theme';
import {LANTERN, lanternState} from '../desert/lantern';
import {clamp, lerp, rng, smoothstep} from '../lib/math';
import {BEAT, FPS, GROUND_Y, horseSpeed} from '../lib/timeline';
import {Duck, DuckDefs} from './Duck';
import {DUCK, DUCK_STEPS, duckPose, LEAP, runX, seatWorld} from './duckMotion';
import {Horse, HorseDefs} from './Horse';
import {bodyFrame, horseExpr, legPoses, recentFootfalls} from './horseRig';

// ---------------------------------------------------------------- dust puffs (deterministic particles)
type Puff = {t: number; x: number; y: number; n: number; s: number; vx: number; spread: number; up: number; seed: number; o?: number};

const puffEvents = (T: number): Puff[] => {
  const out: Puff[] = [];
  // horse hooves
  for (const f of recentFootfalls(T, 0.9)) {
    out.push({t: f.t, x: f.x, y: f.y + 2, n: Math.round(3 + 4 * f.g), s: 6 + 8 * f.g, vx: -50 - 260 * f.g, spread: 160 + 200 * f.g, up: 50 + 110 * f.g, seed: f.t * 977 + f.x, o: f.near ? 1 : 0.6});
  }
  // duck: the big landing
  out.push({t: BEAT.land, x: DUCK.hopX, y: DUCK.lane + 2, n: 18, s: 15, vx: 0, spread: 820, up: 150, seed: 11});
  // peel-out spray + crouch skid
  for (let t = BEAT.peelOut; t < BEAT.runStart + 0.04; t += 0.028) out.push({t, x: runX(t) - 12, y: DUCK.lane + 2, n: 4, s: 9, vx: -460, spread: 220, up: 150, seed: t * 131});
  for (let t = BEAT.runEnd; t < BEAT.takeoff; t += 0.03) out.push({t, x: runX(t) + 4, y: DUCK.lane + 2, n: 3, s: 7, vx: 120, spread: 160, up: 70, seed: t * 71});
  for (const st of DUCK_STEPS) out.push({t: st.t, x: st.x - 6, y: DUCK.lane + 2, n: 3, s: 6, vx: -150, spread: 120, up: 60, seed: st.t * 53});
  // take-off
  out.push({t: BEAT.takeoff, x: DUCK.toX, y: DUCK.lane + 2, n: 12, s: 12, vx: -200, spread: 520, up: 140, seed: 23});
  return out.filter((p) => T >= p.t && T - p.t < 1.4);
};

const Dust: React.FC<{T: number; front: boolean}> = ({T, front}) => {
  const {cam} = useStory();
  const wiping = curtainActive(T);
  const ev = puffEvents(T);
  const els: React.ReactNode[] = [];
  ev.forEach((p, k) => {
    const r = rng(Math.abs(p.seed) + 1);
    for (let i = 0; i < p.n; i++) {
      const isFront = r() > 0.55;
      const vx = p.vx + (r() - 0.5) * p.spread;
      const vy = -p.up * (0.3 + 0.7 * r());
      const life = 0.55 + 0.55 * r();
      const s0 = p.s * (0.5 + 0.6 * r());
      if (isFront !== front) continue;
      const tau = T - p.t;
      if (tau > life) continue;
      const kd = 4.2;
      const e = (1 - Math.exp(-kd * tau)) / kd;
      const x = p.x + vx * e;
      const y = p.y + vy * e + 30 * tau * tau;
      const rad = s0 * (1 + 2.4 * tau);
      let o = 0.5 * (p.o ?? 1) * Math.pow(1 - tau / life, 1.6) * smoothstep(0, 0.04, tau);
      if (wiping) {
        // dust belongs to the world: it is wiped away together with it by the curtain
        const sp = project(cam, 1, x, y);
        o *= clamp((sp.x - edgeX(sp.y, T) - rad * 0.5) / 70);
      }
      if (o < 0.004) continue;
      els.push(<circle key={`${k}-${i}`} cx={x.toFixed(1)} cy={y.toFixed(1)} r={rad.toFixed(1)} fill="url(#dustG)" opacity={o.toFixed(3)} />);
    }
  });
  return <g>{els}</g>;
};

// ---------------------------------------------------------------- shadows
const SH = () => (isDesert() ? '#04061A' : '#120A22');
const Shadows: React.FC<{T: number}> = ({T}) => {
  const fr = bodyFrame(T);
  const legs = legPoses(T);
  const p = duckPose(T);
  const els: React.ReactNode[] = [];
  els.push(<ellipse key="hb" cx={fr.x - 8} cy={GROUND_Y + 3} rx={168} ry={12} fill={SH()} opacity={0.36} />);
  legs.forEach((l) => {
    const o = (l.near ? 0.42 : 0.3) * (1 - clamp(l.lift / 45));
    els.push(<ellipse key={l.id} cx={l.fet.x + 8} cy={GROUND_Y + (l.near ? 2 : -2)} rx={17} ry={4.5} fill={SH()} opacity={o.toFixed(3)} />);
  });
  // duck: on the tower top / on the ground lane
  if (T < BEAT.drop + 0.2) {
    const h = DUCK.perch.y - p.y;
    els.push(<ellipse key="dt" cx={DUCK.perch.x + 4} cy={DUCK.perch.y + 1} rx={30 * (1 - clamp(h / 80) * 0.4)} ry={5} fill={SH()} opacity={0.42 * (1 - clamp((T - BEAT.drop) / 0.12))} />);
  }
  if (T > BEAT.drop && T < BEAT.mount) {
    const h = Math.max(0, DUCK.lane - p.y);
    const k = 1 - clamp(h / 520);
    els.push(<ellipse key="dg" cx={p.x + 2} cy={DUCK.lane + 3} rx={(14 + 22 * k) * (p.sx || 1)} ry={3 + 3 * k} fill={SH()} opacity={(0.1 + 0.36 * k).toFixed(3)} />);
  }
  return <g>{els}</g>;
};

// ---------------------------------------------------------------- cartoon FX
const SpeedLines: React.FC<{T: number}> = ({T}) => {
  const p = duckPose(T);
  if (T < 2.7 || T > BEAT.land) return null;
  const o = smoothstep(2.7, 2.8, T);
  return (
    <g opacity={o * 0.75}>
      {[-26, -10, 9, 27].map((dx, i) => {
        const len = 70 + 40 * Math.sin(i * 2.1 + T * 30);
        const top = p.y - 170 - len - i * 9;
        return <path key={i} d={`M ${p.x + dx} ${top.toFixed(1)} L ${p.x + dx} ${(top + len).toFixed(1)}`} stroke="#FFF1D6" strokeWidth={2.4 - i * 0.25} strokeLinecap="round" />;
      })}
    </g>
  );
};

const ImpactLines: React.FC<{T: number}> = ({T}) => {
  const tau = T - BEAT.land;
  if (tau < 0 || tau > 0.22) return null;
  const o = 1 - tau / 0.22;
  const r0 = 46 + 260 * tau;
  return (
    <g opacity={o}>
      {[-160, -140, -118, -62, -40, -20].map((a, i) => {
        const ra = (a * Math.PI) / 180;
        const x0 = DUCK.hopX + Math.cos(ra) * r0;
        const y0 = DUCK.lane - 40 + Math.sin(ra) * r0 * 0.7;
        const x1 = DUCK.hopX + Math.cos(ra) * (r0 + 26);
        const y1 = DUCK.lane - 40 + Math.sin(ra) * (r0 + 26) * 0.7;
        return <path key={i} d={`M ${x0.toFixed(1)} ${y0.toFixed(1)} L ${x1.toFixed(1)} ${y1.toFixed(1)}`} stroke="#FFF3DA" strokeWidth={3} strokeLinecap="round" />;
      })}
    </g>
  );
};

const Feathers: React.FC<{T: number}> = ({T}) => {
  const t0 = 2.56;
  if (T < t0 || T > 4.6) return null;
  return (
    <g>
      {[0, 1].map((i) => {
        const tau = T - t0 - i * 0.05;
        if (tau < 0) return null;
        const x = DUCK.hopX - 16 + i * 30 + 26 * Math.sin(2.2 * tau + i * 2) + (i ? 14 : -10) * tau;
        const y = 352 + i * 10 + 38 * tau + 6 * Math.sin(4.4 * tau + i);
        const a = 40 * Math.sin(2.2 * tau + i * 2 + 0.6) + (i ? 20 : -30);
        const o = smoothstep(0, 0.06, tau) * (1 - smoothstep(1.2, 1.8, tau));
        return (
          <g key={i} transform={`translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${a.toFixed(1)})`} opacity={o}>
            <path d="M -9 0 C -4 -5 6 -5 10 0 C 6 4 -4 4 -9 0 Z" fill="#FFD558" />
            <path d="M -11 0 L 10 0" stroke="#E9A33A" strokeWidth={1} />
          </g>
        );
      })}
    </g>
  );
};

/** golden hero trail + sparkles while the clock slows down */
const LeapTrail: React.FC<{T: number; speed: number}> = ({T, speed}) => {
  if (T < BEAT.takeoff + 0.08 || T > BEAT.mount + 0.8) return null;
  const tau = Math.min(T, BEAT.mount) - BEAT.takeoff;
  const pts: string[] = [];
  const t0 = Math.max(0.05, tau - 0.32);
  for (let i = 0; i <= 14; i++) {
    const tt = lerp(t0, tau, i / 14);
    const x = DUCK.toX + 775 * tt + LEAP.cx * tt * tt - 6;
    const y = DUCK.lane + LEAP.vy0 * tt + 0.5 * LEAP.g * tt * tt - 52;
    pts.push(`${x.toFixed(1)},${y.toFixed(1)}`);
  }
  const slow = clamp((1 - speed) / 0.7);
  const fade = 1 - smoothstep(BEAT.mount, BEAT.mount + 0.35, T);
  const sparks: React.ReactNode[] = [];
  const r = rng(77);
  for (let i = 0; i < 26; i++) {
    const ts = 0.08 + r() * 0.56;
    const life = 0.35 + r() * 0.4;
    const age = T - (BEAT.takeoff + ts);
    const ox = (r() - 0.5) * 40;
    const oy = (r() - 0.5) * 40;
    const sz = 2 + r() * 3.5;
    if (age < 0 || age > life) continue;
    const x = DUCK.toX + 775 * ts + LEAP.cx * ts * ts + ox - 10;
    const y = DUCK.lane + LEAP.vy0 * ts + 0.5 * LEAP.g * ts * ts - 50 + oy + 40 * age;
    const o = Math.sin((Math.PI * age) / life);
    sparks.push(
      <path
        key={i}
        transform={`translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${(sz / 4).toFixed(2)})`}
        d="M 0 -4 L 1 -1 L 4 0 L 1 1 L 0 4 L -1 1 L -4 0 L -1 -1 Z"
        fill="#FFF0B8"
        opacity={(o * (0.5 + 0.5 * slow)).toFixed(3)}
      />,
    );
  }
  return (
    <g>
      <polyline points={pts.join(' ')} fill="none" stroke="#FFD27A" strokeWidth={26} strokeLinecap="round" strokeLinejoin="round" opacity={0.1 * slow * fade} />
      <polyline points={pts.join(' ')} fill="none" stroke="#FFF2C8" strokeWidth={6} strokeLinecap="round" strokeLinejoin="round" opacity={0.35 * slow * fade} />
      {sparks}
    </g>
  );
};

const MountPop: React.FC<{T: number}> = ({T}) => {
  const tau = T - BEAT.mount;
  if (tau < 0 || tau > 0.5) return null;
  const s = seatWorld(T);
  const r = 20 + 170 * (1 - Math.pow(1 - tau / 0.5, 3));
  return (
    <g>
      <ellipse cx={s.x} cy={s.y - 40} rx={r} ry={r * 0.62} fill="none" stroke="#FFE3A0" strokeWidth={3.5 * (1 - tau / 0.5)} opacity={0.8 * (1 - tau / 0.5)} />
      {[0, 1, 2, 3, 4, 5, 6].map((i) => {
        const a = (-Math.PI * (0.12 + (0.76 * i) / 6));
        const d = 30 + 120 * Math.sqrt(tau / 0.5);
        const x = s.x + Math.cos(a) * d;
        const y = s.y - 40 + Math.sin(a) * d * 0.8 + 60 * tau * tau;
        return <circle key={i} cx={x.toFixed(1)} cy={y.toFixed(1)} r={3.2 * (1 - tau / 0.5) + 0.5} fill="#FFF3C4" />;
      })}
    </g>
  );
};


// ---------------------------------------------------------------- 马灯 (desert night): lamp, ground pool, bloom
const LanternDefs: React.FC = () => (
  <defs>
    <radialGradient id="lampGlass" cx={0} cy={13} r={13} fx={-2} fy={11} gradientUnits="userSpaceOnUse">
      <stop offset={0} stopColor="#FFF4C8" />
      <stop offset={0.45} stopColor="#FFC766" />
      <stop offset={1} stopColor="#D9782E" />
    </radialGradient>
    <radialGradient id="lampGlow">
      <stop offset={0} stopColor="#FFD58E" stopOpacity={0.62} />
      <stop offset={0.32} stopColor="#FFA650" stopOpacity={0.2} />
      <stop offset={1} stopColor="#FF8A3A" stopOpacity={0} />
    </radialGradient>
    <radialGradient id="lampPool">
      <stop offset={0} stopColor="#FFC27A" stopOpacity={0.55} />
      <stop offset={0.5} stopColor="#E89A5A" stopOpacity={0.2} />
      <stop offset={1} stopColor="#C77A4A" stopOpacity={0} />
    </radialGradient>
    <filter id="nightGrade" x="-15%" y="-15%" width="130%" height="130%" colorInterpolationFilters="sRGB">
      <feColorMatrix in="SourceGraphic" type="matrix" values="0.86 0.04 0.02 0 0  0.02 0.88 0.04 0 0.008  0.03 0.06 1.0 0 0.03  0 0 0 1 0" result="graded" />
      <feOffset in="SourceAlpha" dx={-3.5} dy={3} result="shifted" />
      <feComposite in="SourceAlpha" in2="shifted" operator="out" result="edge" />
      <feGaussianBlur in="edge" stdDeviation={0.9} result="edgeSoft" />
      <feFlood floodColor="#D3E2FF" floodOpacity={0.85} />
      <feComposite in2="edgeSoft" operator="in" result="rim" />
      <feMerge>
        <feMergeNode in="graded" />
        <feMergeNode in="rim" />
      </feMerge>
    </filter>
  </defs>
);

const HorseLantern: React.FC<{T: number}> = ({T}) => {
  const s = lanternState(T);
  const L = LANTERN.L;
  const f = s.flick;
  const a = (-s.th * 180) / Math.PI;
  return (
    <g transform={`translate(${s.px.toFixed(2)} ${s.py.toFixed(2)}) rotate(${a.toFixed(2)})`}>
      <path d={`M 0 -2 L 0 ${L - 7}`} stroke="#171827" strokeWidth={1.7} />
      <path d={`M -10 ${L + 6} Q 0 ${L - 12} 10 ${L + 6}`} stroke="#2A2B40" strokeWidth={1.5} fill="none" />
      <g transform={`translate(0 ${L})`}>
        <ellipse cx={0} cy={14} rx={10} ry={12.5} fill="url(#lampGlass)" />
        <path d={`M 0 ${(5 - 3 * f).toFixed(2)} C 3.4 9 3.2 15 0 17.5 C -3.2 15 -3.4 9 0 ${(5 - 3 * f).toFixed(2)} Z`} fill="#FFF8E2" opacity={0.95} />
        <path d="M -9.5 5 L -9.5 23 M 9.5 5 L 9.5 23 M -4.5 2 L -4.5 26 M 4.5 2 L 4.5 26" stroke="#2B2638" strokeWidth={1.2} opacity={0.85} />
        <path d="M -9 3 L 9 3 L 6 -4 L -6 -4 Z" fill="#3B3448" />
        <rect x={-3} y={-8} width={6} height={4} rx={1.2} fill="#4A4258" />
        <rect x={-11} y={24} width={22} height={6} rx={2.2} fill="#3B3448" />
        <rect x={-11} y={24} width={22} height={1.7} fill="#FFC58A" opacity={0.7} />
        <path d="M 6 -4 L 9 3" stroke="#FFD49A" strokeWidth={1} opacity={0.6} />
      </g>
    </g>
  );
};

const LampPool: React.FC<{T: number}> = ({T}) => {
  const s = lanternState(T);
  return <ellipse cx={(s.x + 6).toFixed(1)} cy={GROUND_Y + 12} rx={250} ry={34} fill="url(#lampPool)" opacity={(0.75 * s.flick).toFixed(3)} />;
};

const LampBloom: React.FC<{T: number}> = ({T}) => {
  const s = lanternState(T);
  return (
    <g>
      <circle cx={s.x.toFixed(1)} cy={s.y.toFixed(1)} r={380} fill="url(#lampGlow)" opacity={(0.3 * s.flick).toFixed(3)} />
      <circle cx={s.x.toFixed(1)} cy={s.y.toFixed(1)} r={120} fill="url(#lampGlow)" opacity={(0.75 * s.flick).toFixed(3)} />
    </g>
  );
};

// ---------------------------------------------------------------- the action plane
export const Characters: React.FC = () => {
  const {T, speed, cam} = useStory();
  const p = duckPose(T);
  const expr = horseExpr(T);
  // riders' own on-screen motion blur (after the camera stops they bolt off-screen)
  const screenV = Math.abs(horseSpeed(T) - cam.vx) * (T > BEAT.mount ? 1 : 0.4);
  const blur = Math.min(9, (screenV / FPS) * 0.32);
  const riders = (
    <>
      {!p.front ? <Duck p={p} T={T} /> : null}
      <Horse T={T} expr={expr} />
      {p.front ? <Duck p={p} T={T} /> : null}
    </>
  );
  const aura = clamp((1 - speed) / 0.7);
  const desert = isDesert();
  const graded = desert ? <g filter="url(#nightGrade)">{riders}</g> : riders;
  const lamp = desert ? <HorseLantern T={T} /> : null;
  return (
    <Layer z={1} id="chars" bounds={[-600, 4600, 120, 1250]}>
      <HorseDefs />
      <DuckDefs />
      {desert ? <LanternDefs /> : null}
      <defs>
        <radialGradient id="dustG">
          <stop offset={0} stopColor={desert ? '#CDD6F2' : '#F4DDB8'} stopOpacity={0.95} />
          <stop offset={0.6} stopColor={desert ? '#8E99C2' : '#D9B79A'} stopOpacity={0.55} />
          <stop offset={1} stopColor={desert ? '#58628C' : '#B99384'} stopOpacity={0} />
        </radialGradient>
        <radialGradient id="auraG">
          <stop offset={0} stopColor="#FFE3A0" stopOpacity={0.55} />
          <stop offset={1} stopColor="#FFB457" stopOpacity={0} />
        </radialGradient>
        <filter id="riderBlur" filterUnits="userSpaceOnUse" x={(cam.x - 200).toFixed(0)} y={100} width={2400} height={1000}>
          <feGaussianBlur stdDeviation={`${blur.toFixed(2)} 0`} />
        </filter>
      </defs>
      {desert ? <LampPool T={T} /> : null}
      <Shadows T={T} />
      <Dust T={T} front={false} />
      <SpeedLines T={T} />
      <Feathers T={T} />
      <LeapTrail T={T} speed={speed} />
      {aura > 0.02 ? <ellipse cx={p.x} cy={p.y - 70} rx={150} ry={120} fill="url(#auraG)" opacity={aura * 0.8} /> : null}
      {blur > 0.4 ? (
        <g filter="url(#riderBlur)">
          {graded}
          {lamp}
        </g>
      ) : (
        <>
          {graded}
          {lamp}
        </>
      )}
      {desert ? <LampBloom T={T} /> : null}
      <ImpactLines T={T} />
      <MountPop T={T} />
      <Dust T={T} front />
    </Layer>
  );
};
