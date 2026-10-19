import React from 'react';
import {clamp, lerp, smoothstep} from '../lib/math';
import {FOX, foxLandings, foxState, sandTop} from './extras';
import {lanternState} from './lantern';

/**
 * 沙狐 — a sand fox crouched behind a hummock. It peeks over after the tumbleweed has passed,
 * watches the horse's lantern come closer (eye-shine), startles when the light catches its eyes,
 * turns tail mid-hop and bounds away over the brink of the plain. Drawn inside the ground layer.
 */
const FUR = '#A89EB9';
const FUR_FAR = '#7E7698';
const BACK = '#8B82A3';
const BELLY = '#D6D6E8';
const SOCK = '#353050';
const EAR_IN = '#4F4664';
const TIP = '#2B2742';
const RIM = '#E4ECFF';
const WARM = '#FFC27E';

const legPts = (x: number, y: number, a: number, len: number, hind: boolean) => {
  const r = (a * Math.PI) / 180;
  const up = len * 0.5;
  const r1 = hind ? r + 0.45 : r;
  const r2 = hind ? r - 0.55 : r * 0.55;
  const kx = x + Math.sin(r1) * up;
  const ky = y + Math.cos(r1) * up;
  const px = kx + Math.sin(r2) * (len - up);
  const py = ky + Math.cos(r2) * (len - up);
  return {kx, ky, px, py};
};
const Leg: React.FC<{x: number; y: number; a: number; len: number; hind?: boolean; c: string}> = ({x, y, a, len, hind = false, c}) => {
  const p = legPts(x, y, a, len, hind);
  const sx = lerp(p.kx, p.px, 0.62);
  const sy = lerp(p.ky, p.py, 0.62);
  return (
    <g>
      <path d={`M ${x.toFixed(1)} ${y.toFixed(1)} L ${p.kx.toFixed(1)} ${p.ky.toFixed(1)} L ${p.px.toFixed(1)} ${p.py.toFixed(1)}`} stroke={c} strokeWidth={hind ? 4.2 : 3.5} fill="none" strokeLinecap="round" strokeLinejoin="round" />
      <path d={`M ${sx.toFixed(1)} ${sy.toFixed(1)} L ${p.px.toFixed(1)} ${p.py.toFixed(1)}`} stroke={SOCK} strokeWidth={3.2} strokeLinecap="round" />
    </g>
  );
};

/** a bushy, tapering tail along a quadratic centre-line (returns the fur and the dark tip) */
const tailShape = (b: {x: number; y: number}, c: {x: number; y: number}, e: {x: number; y: number}, w0: number, w1: number) => {
  const N = 14;
  const L: string[] = [];
  const R: string[] = [];
  const tipL: string[] = [];
  const tipR: string[] = [];
  for (let i = 0; i <= N; i++) {
    const t = i / N;
    const a = 1 - t;
    const x = a * a * b.x + 2 * a * t * c.x + t * t * e.x;
    const y = a * a * b.y + 2 * a * t * c.y + t * t * e.y;
    const dx = 2 * a * (c.x - b.x) + 2 * t * (e.x - c.x);
    const dy = 2 * a * (c.y - b.y) + 2 * t * (e.y - c.y);
    const n = Math.hypot(dx, dy) || 1;
    const w = lerp(w0, w1, smoothstep(0, 0.55, t)) * (1 - 0.82 * smoothstep(0.72, 1, t)) * 0.5;
    const lx = x - (dy / n) * w;
    const ly = y + (dx / n) * w;
    const rx = x + (dy / n) * w;
    const ry = y - (dx / n) * w;
    L.push(`${lx.toFixed(1)} ${ly.toFixed(1)}`);
    R.push(`${rx.toFixed(1)} ${ry.toFixed(1)}`);
    if (t >= 0.7) {
      tipL.push(`${lx.toFixed(1)} ${ly.toFixed(1)}`);
      tipR.push(`${rx.toFixed(1)} ${ry.toFixed(1)}`);
    }
  }
  const fur = `M ${L.join(' L ')} L ${R.reverse().join(' L ')} Z`;
  const tip = `M ${tipL.join(' L ')} L ${tipR.reverse().join(' L ')} Z`;
  return {fur, tip, top: `M ${L.slice(2, 11).join(' L ')}`};
};

/** the fox, facing right, origin = ground point under its middle */
const FoxBody: React.FC<{T: number; stretch: number; gait: number; ears: number; pose: string; shine: number; warm: number; sparkle: number}> = ({T, stretch, gait, ears, pose, shine, warm, sparkle}) => {
  const f = gait - Math.floor(gait);
  const running = pose === 'run' || pose === 'leap';
  // a bound flexes the whole spine: stretched out in flight, bunched up on the ground
  const s = running ? stretch * (0.42 + 0.58 * (0.5 + 0.5 * Math.cos(2 * Math.PI * f))) : stretch;
  const arch = running ? 3.5 * (1 - s) : 0;
  const sx = 15 + 6 * s;
  const hx = -18 - 6 * s;
  const yb = -28 + 5 * s;
  // legs
  let aF = 4;
  let aH = 8;
  if (running) {
    aF = 62 * Math.cos(2 * Math.PI * f);
    aH = -60 * Math.cos(2 * Math.PI * f) + 10;
  } else if (pose === 'hop') {
    aF = -36 * stretch * 4;
    aH = 34 * stretch * 4;
  }
  const lenF = 25 - 2 * s;
  const lenH = 27 - 2 * s;
  // head: up & alert when watching, stretched forward and low when running
  const hcx = sx + 11 + 7 * s;
  const hcy = yb - 17 + 9 * s + (pose === 'peek' ? Math.sin(T * 3.1) * 0.8 : 0) + (running ? 1.8 * Math.sin(2 * Math.PI * f + 0.8) : 0);
  const tilt = pose === 'peek' ? -6 + 5 * Math.sin(T * 2.3) : 6 * s;
  const e = ears;
  const twitch = pose === 'peek' ? Math.exp(-Math.pow((T - FOX.twitch) / 0.05, 2)) : 0;
  // tail: hangs in a low curve while it watches, streams out behind at the gallop
  const droop = running ? 0.12 + 0.1 * Math.sin(2 * Math.PI * f + 1.2) : pose === 'hop' ? lerp(0.75, 0.2, stretch * 4) : 0.78 + 0.06 * Math.sin(T * 2.2);
  const TL = 46;
  const tb = {x: hx - 1, y: yb - 5};
  const te = {x: tb.x - Math.cos(droop) * TL, y: tb.y + Math.sin(droop) * TL};
  const tc = {x: tb.x - Math.cos(droop - 0.55) * TL * 0.55, y: tb.y + Math.sin(droop - 0.55) * TL * 0.55};
  const tail = tailShape(tb, tc, te, 6, 12.5);
  const body = `M ${hx - 4} ${yb - 3} C ${hx - 2} ${yb - 12 - arch} ${hx + 12} ${yb - 12 - arch} 0 ${yb - 10.5 + 2 * s - arch} C ${sx - 9} ${yb - 9.5 - arch} ${sx + 1} ${yb - 12} ${sx + 7} ${yb - 8} C ${sx + 13} ${yb - 3} ${sx + 11} ${yb + 7} ${sx + 3} ${yb + 7.5} C ${sx - 7} ${yb + 6} ${hx + 14} ${yb + 5} ${hx + 3} ${yb + 6.5} C ${hx - 4} ${yb + 5} ${hx - 7} ${yb + 1} ${hx - 4} ${yb - 3} Z`;
  const backLine = `M ${hx - 3} ${yb - 6} C ${hx - 1} ${yb - 12 - arch} ${hx + 12} ${yb - 12 - arch} 0 ${yb - 10.5 + 2 * s - arch} C ${sx - 9} ${yb - 9.5 - arch} ${sx + 1} ${yb - 12} ${sx + 6} ${yb - 9}`;
  const neck = `M ${sx - 4} ${yb - 9} Q ${sx + 5} ${yb - 17} ${hcx - 6} ${hcy - 4} L ${hcx - 1} ${hcy + 5} Q ${sx + 10} ${yb - 1} ${sx + 9} ${yb + 3} Z`;
  // big pointed ears (pricked → flattened back)
  const eb = {x: -5 - 10 * e, y: -25 + 14 * e - 2 * twitch};
  const ef = {x: 3 - 12 * e, y: -26 + 15 * e};
  return (
    <g>
      {/* far legs */}
      <Leg x={sx - 5} y={yb + 4} a={-aF * 0.8 + (running ? 0 : 6)} len={lenF} c={FUR_FAR} />
      <Leg x={hx + 3} y={yb + 3} a={-aH * 0.75 + 16} len={lenH} hind c={FUR_FAR} />
      {/* tail (bushy, dark tip) */}
      <path d={tail.fur} fill={BACK} />
      <path d={tail.tip} fill={TIP} />
      <path d={tail.top} stroke={RIM} strokeWidth={1} fill="none" opacity={0.4} />
      {/* body */}
      <path d={body} fill={FUR} />
      <path d={`M ${hx + 5} ${yb + 5} C ${hx + 15} ${yb + 7} ${sx - 6} ${yb + 7} ${sx + 3} ${yb + 6.5}`} stroke={BELLY} strokeWidth={3} fill="none" opacity={0.5} strokeLinecap="round" />
      <path d={backLine} stroke={BACK} strokeWidth={4.5} fill="none" opacity={0.6} strokeLinecap="round" />
      <path d={backLine} stroke={RIM} strokeWidth={1.1} fill="none" opacity={0.6} transform="translate(0 -1.8)" />
      {/* haunch */}
      <ellipse cx={hx + 6} cy={yb + 1} rx={9.5} ry={8} fill={FUR} transform={`rotate(${(-aH * 0.35).toFixed(1)} ${hx + 6} ${yb + 1})`} />
      <path d={neck} fill={FUR} />
      {/* near legs */}
      <Leg x={sx - 1} y={yb + 4} a={aF} len={lenF} c={FUR} />
      <Leg x={hx + 7} y={yb + 4} a={aH} len={lenH} hind c={FUR} />
      {/* white chest ruff */}
      <path d={`M ${sx + 7} ${yb - 7} C ${sx + 12} ${yb - 2} ${sx + 11} ${yb + 5} ${sx + 5} ${yb + 7}`} stroke={BELLY} strokeWidth={3.2} fill="none" opacity={0.75} strokeLinecap="round" />
      {/* head */}
      <g transform={`translate(${hcx.toFixed(1)} ${hcy.toFixed(1)}) rotate(${tilt.toFixed(1)})`}>
        <path d={`M -5 -6 L ${eb.x.toFixed(1)} ${eb.y.toFixed(1)} L 1.5 -8 Z`} fill={BACK} />
        <path d={`M -3.4 -7 L ${(eb.x * 0.72 - 0.8).toFixed(1)} ${(eb.y * 0.74).toFixed(1)} L 0.4 -8 Z`} fill={EAR_IN} />
        <path d="M -7.5 2 C -8.5 -6 -2 -9.5 4 -8.4 C 8 -7.4 11 -4.2 17 -1.2 L 18.6 0.9 C 12.5 3.4 6 5.4 0 5.4 C -4.2 5.4 -7.5 4 -7.5 2 Z" fill={FUR} />
        <path d="M 1 3.8 C 6 4.6 11.5 3 17 1.2 L 15.8 3.3 C 10.5 5.8 5 6.8 1 5.8 Z" fill={BELLY} opacity={0.9} />
        <path d={`M 0.5 -8.2 L ${ef.x.toFixed(1)} ${ef.y.toFixed(1)} L 7 -6.4 Z`} fill={FUR} />
        <path d={`M 2 -7.6 L ${(ef.x * 0.8 + 1.6).toFixed(1)} ${(ef.y * 0.75).toFixed(1)} L 5.4 -6.8 Z`} fill={EAR_IN} />
        <path d={`M 0.5 -8.2 L ${ef.x.toFixed(1)} ${ef.y.toFixed(1)} L 7 -6.4`} stroke={RIM} strokeWidth={0.9} fill="none" opacity={0.55} />
        <path d="M -6.5 -3 C -4 -8.4 2 -9.8 7 -7.8" stroke={RIM} strokeWidth={1} fill="none" opacity={0.5} />
        <circle cx={18.4} cy={0.6} r={1.7} fill="#1A1729" />
        {/* eye (+ eye-shine when it looks into the lantern) */}
        <ellipse cx={6.4} cy={-2.6} rx={2} ry={1.3} fill="#16142A" transform="rotate(-14 6.4 -2.6)" />
        <path d="M 8.4 -2 L 12 0.6" stroke="#4A4260" strokeWidth={0.9} opacity={0.6} />
        {shine > 0.02 ? (
          <g>
            <circle cx={6.6} cy={-2.7} r={7 + 3 * shine} fill="url(#foxShine)" opacity={(0.85 * shine).toFixed(3)} />
            <circle cx={6.6} cy={-2.7} r={1.5} fill="#FFF7CF" opacity={clamp(shine * 1.3).toFixed(3)} />
            {sparkle > 0.05 ? (
              <g opacity={sparkle.toFixed(3)} stroke="#FFF6D2" strokeWidth={0.9} strokeLinecap="round">
                <path d={`M ${6.6 - 9 * sparkle} -2.7 L ${6.6 + 9 * sparkle} -2.7`} />
                <path d={`M 6.6 ${-2.7 - 7 * sparkle} L 6.6 ${-2.7 + 7 * sparkle}`} />
              </g>
            ) : null}
          </g>
        ) : null}
        {/* warm rim from the approaching lantern on the face */}
        {warm > 0.02 ? <path d="M 18 -1 C 12.5 -5 8.4 -7.8 3 -8.4" stroke={WARM} strokeWidth={1.2} fill="none" opacity={warm.toFixed(3)} /> : null}
      </g>
      {warm > 0.02 ? <path d={`M ${sx + 9} ${yb - 6} C ${sx + 13} ${yb - 2} ${sx + 12} ${yb + 4} ${sx + 6} ${yb + 7}`} stroke={WARM} strokeWidth={1.2} fill="none" opacity={(warm * 0.8).toFixed(3)} /> : null}
    </g>
  );
};

const Hummock: React.FC<{x: number; y: number}> = ({x, y}) => (
  <g>
    <path d={`M ${x - 64} ${y + 6} C ${x - 42} ${y - 9} ${x - 22} ${y - 22} ${x + 2} ${y - 23} C ${x + 28} ${y - 23} ${x + 46} ${y - 8} ${x + 66} ${y + 6} Z`} fill="url(#foxMound)" />
    <path d={`M ${x - 6} ${y - 22.6} C ${x + 22} ${y - 23} ${x + 42} ${y - 10} ${x + 58} ${y + 2}`} stroke="#A9BBEE" strokeWidth={1.2} fill="none" opacity={0.42} />
    <path d={`M ${x - 64} ${y + 6} C ${x - 20} ${y + 9} ${x + 30} ${y + 9} ${x + 66} ${y + 6}`} stroke="#141B45" strokeWidth={2} fill="none" opacity={0.45} />
    {/* a tuft of camel-thorn on the crest */}
    <path d={`M ${x - 18} ${y - 18} Q ${x - 22} ${y - 30} ${x - 30} ${y - 36} M ${x - 14} ${y - 19} Q ${x - 13} ${y - 33} ${x - 9} ${y - 40} M ${x - 10} ${y - 19} Q ${x - 4} ${y - 29} ${x + 4} ${y - 33} M ${x - 16} ${y - 19} Q ${x - 18} ${y - 27} ${x - 24} ${y - 28}`} stroke="#0B1030" strokeWidth={1.8} fill="none" strokeLinecap="round" />
  </g>
);

export const Fox: React.FC<{T: number}> = ({T}) => {
  const st = foxState(T);
  const lands = foxLandings();
  const H = FOX.hide;
  // eye-shine: brightens as the lamp comes closer, flares when the light catches it, dies as it turns away
  const lamp = lanternState(T);
  const dist = Math.hypot(lamp.x - H.x, lamp.y - (H.y - 40));
  const near = clamp(1 - (dist - 650) / 600);
  const facing = clamp(-st.face);
  const flare = Math.exp(-Math.pow((T - FOX.glint) / 0.055, 2));
  const shine = st.pose === 'peek' || st.pose === 'hop' ? clamp((0.35 + 0.45 * near) * lamp.flick * smoothstep(FOX.peek + 0.12, FOX.up, T) * facing + 0.9 * flare * facing) : 0;
  const warm = st.pose === 'peek' || st.pose === 'hop' ? 0.12 + 0.3 * near * facing : 0;
  const surprised = T >= FOX.startle && T < FOX.startle + 0.26 ? (T - FOX.startle) / 0.26 : -1;
  // clip once it has gone over the brink
  let clipD = '';
  if (st.clip) {
    clipD = `M ${st.x - 160} 560`;
    for (let x = st.x - 160; x <= st.x + 160; x += 10) clipD += ` L ${x} ${(sandTop(x) + 0.5).toFixed(1)}`;
    clipD += ` L ${st.x + 160} 560 Z`;
  }
  const yG = st.y - st.air + (st.pose === 'peek' || st.pose === 'hop' ? st.sink : 0);
  const sc = 1.12 * lerp(1, 0.92, clamp((H.y - st.y) / (H.y - FOX.brink.y)));
  return (
    <g>
      <defs>
        <radialGradient id="foxShine">
          <stop offset={0} stopColor="#FFF0B0" stopOpacity={0.95} />
          <stop offset={0.3} stopColor="#FFD878" stopOpacity={0.35} />
          <stop offset={1} stopColor="#FFC060" stopOpacity={0} />
        </radialGradient>
        <radialGradient id="foxDust">
          <stop offset={0} stopColor="#B5C4EE" stopOpacity={0.7} />
          <stop offset={1} stopColor="#B5C4EE" stopOpacity={0} />
        </radialGradient>
        <linearGradient id="foxMound" x1="1" y1="0" x2="0.15" y2="1">
          <stop offset={0} stopColor="#4D5F9C" />
          <stop offset={0.45} stopColor="#3B4A84" />
          <stop offset={1} stopColor="#34437C" />
        </linearGradient>
        {st.clip ? (
          <clipPath id="foxBrink">
            <path d={clipD} />
          </clipPath>
        ) : null}
        {/* while it crouches behind the hummock nothing shows below its own ground line */}
        <clipPath id="foxHide">
          <rect x={H.x - 220} y={480} width={440} height={H.y + 2 - 480} />
        </clipPath>
      </defs>
      {/* paw prints + kicked-up sand */}
      {lands.map((l, i) =>
        T > l.t ? (
          <g key={i}>
            <ellipse cx={l.x - 4} cy={l.y + 1} rx={2.2} ry={1} fill="#141B45" opacity={0.6} />
            <ellipse cx={l.x + 4} cy={l.y + 0.6} rx={2.2} ry={1} fill="#141B45" opacity={0.6} />
            {T - l.t < 0.5 ? (
              <ellipse cx={l.x - 6 - 30 * (T - l.t)} cy={l.y - 3 - 6 * (T - l.t)} rx={7 + 34 * (T - l.t)} ry={3 + 9 * (T - l.t)} fill="url(#foxDust)" opacity={(0.55 * (1 - (T - l.t) / 0.5)).toFixed(3)} />
            ) : null}
          </g>
        ) : null,
      )}
      {st.pose !== 'hidden' && st.pose !== 'gone' && st.pose !== 'peek' && !st.clip ? (
        <ellipse cx={st.x} cy={st.y + 1.5} rx={(28 * (1 - st.air / 70)).toFixed(1)} ry={3.6} fill="#070B22" opacity={(0.42 * (1 - st.air / 45)).toFixed(3)} />
      ) : null}
      {st.pose !== 'hidden' && st.pose !== 'gone' ? (
        <g clipPath={st.clip ? 'url(#foxBrink)' : st.pose === 'peek' || st.pose === 'hop' ? 'url(#foxHide)' : undefined}>
          <g transform={`translate(${st.x.toFixed(1)} ${yG.toFixed(1)}) scale(${(st.face * sc).toFixed(3)} ${sc.toFixed(3)})`}>
            <FoxBody T={T} stretch={st.stretch} gait={st.gait} ears={st.ears} pose={st.pose} shine={shine} warm={warm} sparkle={flare * facing} />
          </g>
        </g>
      ) : null}
      {surprised >= 0 ? (
        <g transform={`translate(${(st.x - 26).toFixed(1)} ${(yG - 70).toFixed(1)}) scale(${(0.6 + 0.6 * Math.sin(Math.PI * Math.min(1, surprised * 1.6))).toFixed(3)})`} opacity={(1 - surprised * surprised).toFixed(3)} stroke="#E9EFFF" strokeWidth={2} strokeLinecap="round">
          <path d="M -9 -2 L -15 -8" />
          <path d="M 0 -5 L 0 -13" />
          <path d="M 9 -2 L 15 -8" />
        </g>
      ) : null}
      <Hummock x={H.x + 4} y={H.y + 3} />
    </g>
  );
};
