import React from 'react';
import {chain, ribbon, seg} from './geom';
import {bodyFrame, HorseExpr, legPoses, LegPose, SEGL} from './horseRig';
import {lerp} from '../lib/math';

const C = {
  coatHi: '#FBF6F0',
  coat: '#F1E9E2',
  coatLo: '#D9CDD3',
  far: '#B9ACBF',
  farLo: '#A396AC',
  hoof: '#4A4260',
  hoofFar: '#373049',
  mane: '#F5B95C',
  maneLo: '#DC8A3C',
  maneHi: '#FFE2A6',
  rim: '#FFE1B4',
  muzzle: '#E7C9CB',
  pad: '#1E6670',
  padLo: '#14484F',
  gold: '#FFC46B',
  seat: '#5B3B30',
};

export const HorseDefs: React.FC = () => (
  <defs>
    <linearGradient id="hBody" x1="0" y1="-280" x2="0" y2="-148" gradientUnits="userSpaceOnUse">
      <stop offset={0} stopColor={C.coatHi} />
      <stop offset={0.55} stopColor={C.coat} />
      <stop offset={1} stopColor={C.coatLo} />
    </linearGradient>
    <linearGradient id="hNeck" x1="100" y1="-380" x2="170" y2="-200" gradientUnits="userSpaceOnUse">
      <stop offset={0} stopColor={C.coatHi} />
      <stop offset={1} stopColor={C.coatLo} />
    </linearGradient>
    <linearGradient id="hMane" x1="0" y1="-380" x2="0" y2="-240" gradientUnits="userSpaceOnUse">
      <stop offset={0} stopColor={C.maneHi} />
      <stop offset={0.45} stopColor={C.mane} />
      <stop offset={1} stopColor={C.maneLo} />
    </linearGradient>
    <linearGradient id="hTail" x1="-160" y1="-250" x2="-250" y2="-120" gradientUnits="userSpaceOnUse">
      <stop offset={0} stopColor={C.maneHi} />
      <stop offset={0.4} stopColor={C.mane} />
      <stop offset={1} stopColor={C.maneLo} />
    </linearGradient>
  </defs>
);

const Leg: React.FC<{l: LegPose}> = ({l}) => {
  const near = l.near;
  const upper = near ? C.coatLo : C.far;
  const lower = near ? '#E4DADB' : C.farLo;
  const wTop = (l.front ? 34 : 46) * (near ? 1 : 0.92);
  const wKnee = (l.front ? 18 : 19) * (near ? 1 : 0.92);
  const wFet = 13 * (near ? 1 : 0.92);
  const hr = (l.hoofAng * Math.PI) / 180;
  const hx = l.fet.x + Math.cos(hr) * (SEGL.hoof + 2);
  const hy = l.fet.y + Math.sin(hr) * (SEGL.hoof + 2);
  return (
    <g>
      <path d={seg(l.hip.x, l.hip.y, l.knee.x, l.knee.y, wTop, wKnee)} fill={upper} />
      <circle cx={l.knee.x} cy={l.knee.y} r={wKnee / 2} fill={upper} />
      <path d={seg(l.knee.x, l.knee.y, l.fet.x, l.fet.y, wKnee * 0.82, wFet)} fill={lower} />
      <circle cx={l.fet.x} cy={l.fet.y} r={wFet / 2 + 1} fill={lower} />
      {/* feathering above the hoof */}
      <path d={seg(l.fet.x, l.fet.y, l.fet.x + Math.cos(hr) * 7, l.fet.y + Math.sin(hr) * 7, wFet + 5, wFet + 7)} fill={near ? '#F7F1EA' : '#C8BCCB'} />
      <path d={seg(l.fet.x + Math.cos(hr) * 6, l.fet.y + Math.sin(hr) * 6, hx, hy, wFet + 4, wFet + 9)} fill={near ? C.hoof : C.hoofFar} />
      {near ? <path d={seg(l.knee.x, l.knee.y, l.fet.x, l.fet.y, 2.5, 2)} fill={C.rim} opacity={0.55} transform={`translate(${l.front ? 5 : 4} 0)`} /> : null}
    </g>
  );
};

/** the horse — a procedural, IK-driven rig. Every part maps 1:1 onto a cut-out sprite (see README). */
export const Horse: React.FC<{T: number; expr: HorseExpr}> = ({T, expr}) => {
  const fr = bodyFrame(T);
  const legs = legPoses(T);
  const g = fr.g;
  const tf = `translate(${fr.x.toFixed(2)} ${(848 + fr.bob).toFixed(2)}) rotate(${fr.pitch.toFixed(3)} 0 -215)`;
  // tail chain
  const tailBase = lerp(108, 166, g);
  const amp = lerp(5, 9, g);
  const w = Math.PI * 2 * lerp(1.1, 2.6, g);
  const tailAngles: number[] = [];
  let acc = tailBase + Math.sin(T * w) * 4;
  for (let i = 0; i < 10; i++) {
    acc += amp * 0.55 * Math.sin(T * w - i * 0.75) + (i < 3 ? -2 : 1.2);
    tailAngles.push(acc);
  }
  const tailPts = chain({x: -156, y: -246}, tailAngles, 14);
  const tailW = [20, 26, 30, 32, 31, 28, 24, 19, 13, 7, 2];
  // mane locks along the crest
  const crest = (t: number) => {
    const p0 = {x: 186, y: -370};
    const c1 = {x: 160, y: -354};
    const c2 = {x: 122, y: -312};
    const p3 = {x: 94, y: -262};
    const it = 1 - t;
    return {
      x: it * it * it * p0.x + 3 * it * it * t * c1.x + 3 * it * t * t * c2.x + t * t * t * p3.x,
      y: it * it * it * p0.y + 3 * it * it * t * c1.y + 3 * it * t * t * c2.y + t * t * t * p3.y,
    };
  };
  const locks = Array.from({length: 7}, (_, i) => {
    const t = i / 6;
    const o = crest(t);
    const base = lerp(150, 178, g) + i * 2;
    const fl = Math.sin(T * w * 0.9 - i * 0.9) * lerp(6, 12, g);
    const len = 13 + (i % 2) * 3;
    const pts = chain(o, [base + fl - 18, base + fl, base + fl + 10, base + fl + 16], len * (0.9 + 0.25 * Math.sin(i * 2.3)));
    return ribbon(pts, [22, 20, 14, 7, 1]);
  });
  const forelock = ribbon(chain({x: 194, y: -372}, [10 + Math.sin(T * w) * 6, 40 + Math.sin(T * w - 0.8) * 8, 60], 11), [12, 10, 5, 1]);
  const earA = expr.ear;
  const eyeX = 228;
  const eyeY = -346;
  return (
    <g>
      {/* far legs (behind body) */}
      {legs.filter((l) => !l.near).map((l) => <Leg key={l.id} l={l} />)}
      <g transform={tf}>
        {/* tail */}
        <path d={ribbon(tailPts, tailW)} fill="url(#hTail)" />
        <path d={ribbon(tailPts.slice(2), [6, 8, 8, 7, 6, 5, 3, 1])} fill={C.maneHi} opacity={0.5} transform="translate(3 -3)" />
        {/* barrel */}
        <path
          d="M 128 -262 C 152 -246 160 -206 142 -178 C 130 -158 102 -150 72 -150 C 22 -147 -40 -147 -84 -153 C -120 -158 -148 -172 -162 -198 C -174 -222 -168 -252 -144 -266 C -120 -280 -82 -277 -52 -267 C -22 -259 20 -257 50 -263 C 80 -270 106 -273 128 -262 Z"
          fill="url(#hBody)"
        />
        {/* dapples */}
        {[
          [-120, -232, 9],
          [-98, -246, 7],
          [-132, -205, 6],
          [-80, -222, 6],
          [-104, -214, 5],
        ].map(([x, y, r], i) => (
          <ellipse key={i} cx={x} cy={y} rx={r} ry={r * 0.8} fill="#E3D8DD" opacity={0.7} />
        ))}
        <path d="M -150 -258 C -120 -279 -82 -277 -52 -267 C -22 -259 20 -257 50 -263 C 80 -270 106 -273 128 -262 C 150 -247 158 -210 145 -184" stroke={C.rim} strokeWidth={4} fill="none" strokeLinecap="round" opacity={0.85} />
        {/* saddle pad + seat */}
        <path d="M -48 -263 C -20 -256 30 -256 64 -265 L 68 -212 C 30 -204 -20 -204 -52 -213 Z" fill={C.pad} />
        <path d="M -52 -213 C -20 -204 30 -204 68 -212" stroke={C.gold} strokeWidth={3.2} fill="none" />
        <path d="M -48 -263 C -20 -256 30 -256 64 -265" stroke="#3FA3A8" strokeWidth={2} fill="none" opacity={0.7} />
        <circle cx={10} cy={-235} r={6} fill={C.gold} />
        <path d="M -32 -262 C -36 -282 -24 -286 -16 -273 C 0 -267 20 -267 34 -273 C 41 -284 52 -281 49 -264 Z" fill={C.seat} />
        <path d="M -16 -273 C 0 -268 20 -268 34 -273" stroke="#8A5C48" strokeWidth={2} fill="none" />
      </g>
      {/* near legs */}
      {legs.filter((l) => l.near).map((l) => <Leg key={l.id} l={l} />)}
      <g transform={tf}>
        {/* haunch & shoulder volumes hide the limb roots */}
        <path d="M -164 -205 C -168 -240 -140 -262 -108 -258 C -78 -254 -62 -226 -70 -196 C -76 -170 -100 -158 -124 -160 C -146 -164 -160 -182 -164 -205 Z" fill="url(#hBody)" />
        <path d="M -150 -246 C -134 -260 -108 -262 -88 -250" stroke={C.rim} strokeWidth={2.5} fill="none" opacity={0.6} />
        <path d="M 70 -228 C 76 -252 100 -258 118 -246 C 136 -232 136 -196 120 -180 C 104 -166 82 -172 74 -190 C 68 -202 68 -216 70 -228 Z" fill="url(#hBody)" />
        {/* neck + head */}
        <g transform={`rotate(${(fr.neck + expr.toss).toFixed(2)} 112 -236)`}>
          <path d="M 88 -262 C 106 -300 140 -348 178 -373 L 207 -352 C 189 -320 169 -270 153 -214 C 141 -196 118 -190 102 -202 Z" fill="url(#hNeck)" />
          <path d="M 153 -214 C 169 -270 189 -320 207 -352" stroke={C.rim} strokeWidth={3} fill="none" opacity={0.7} />
          {locks.map((d, i) => (
            <path key={i} d={d} fill="url(#hMane)" />
          ))}
          <g transform={`rotate(${(expr.toss * 0.6).toFixed(2)} 192 -352)`}>
            {/* far ear */}
            <g transform={`rotate(${earA * 0.8} 204 -376)`}>
              <path d="M 198 -374 C 194 -394 200 -410 208 -418 C 215 -404 216 -388 212 -374 Z" fill="#C9BDCB" />
            </g>
            <path
              d="M 178 -374 C 200 -392 236 -380 254 -356 C 268 -338 286 -322 288 -306 C 290 -292 278 -283 262 -284 C 246 -285 234 -291 222 -298 C 204 -308 186 -322 176 -340 C 170 -352 170 -366 178 -374 Z"
              fill="url(#hNeck)"
            />
            <ellipse cx={212} cy={-322} rx={22} ry={15} fill="#D9CDD4" opacity={0.55} />
            <ellipse cx={270} cy={-299} rx={21} ry={16} fill={C.muzzle} />
            <path d="M 276 -313 q 7 2 6 9" stroke="#9B7B86" strokeWidth={2.6} fill="none" strokeLinecap="round" />
            <path d="M 264 -290 q 9 1 15 -4" stroke="#A98A95" strokeWidth={1.8} fill="none" strokeLinecap="round" />
            <ellipse cx={240} cy={-322} rx={9} ry={5} fill="#F2A0A8" opacity={0.35} />
            <path d="M 196 -386 C 222 -388 248 -370 262 -344 C 274 -326 286 -318 288 -306" stroke={C.rim} strokeWidth={3} fill="none" strokeLinecap="round" opacity={0.85} />
            <HorseEye kind={expr.eye} x={eyeX} y={eyeY} />
            {/* near ear */}
            <g transform={`rotate(${earA} 190 -371)`}>
              <path d="M 182 -371 C 176 -392 183 -410 192 -419 C 201 -406 203 -388 198 -371 Z" fill={C.coat} />
              <path d="M 186 -375 C 183 -390 187 -402 192 -409 C 196 -400 197 -388 195 -376 Z" fill="#E8BCC3" />
            </g>
            <path d={forelock} fill="url(#hMane)" />
          </g>
        </g>
      </g>
    </g>
  );
};

const HorseEye: React.FC<{kind: HorseExpr['eye']; x: number; y: number}> = ({kind, x, y}) => {
  const ink = '#2B1E2E';
  const lashes = (
    <g stroke={ink} strokeWidth={2.2} strokeLinecap="round" fill="none">
      <path d={`M ${x - 7} ${y - 8} l -6 -5`} />
      <path d={`M ${x - 3} ${y - 10} l -3 -7`} />
      <path d={`M ${x + 2} ${y - 11} l 0 -7`} />
    </g>
  );
  if (kind === 'blink' || kind === 'happy') {
    const d = kind === 'blink' ? `M ${x - 9} ${y} Q ${x} ${y + 7} ${x + 9} ${y - 1}` : `M ${x - 9} ${y + 2} Q ${x} ${y - 9} ${x + 9} ${y + 1}`;
    return (
      <g>
        <path d={d} stroke={ink} strokeWidth={3} fill="none" strokeLinecap="round" />
        {lashes}
      </g>
    );
  }
  if (kind === 'wide') {
    return (
      <g>
        <ellipse cx={x} cy={y} rx={10.5} ry={12.5} fill="#FFFDF8" stroke={ink} strokeWidth={1.6} />
        <circle cx={x + 1.5} cy={y} r={6.2} fill={ink} />
        <circle cx={x + 3.5} cy={y - 2.5} r={2.2} fill="#fff" />
        {lashes}
      </g>
    );
  }
  return (
    <g>
      <ellipse cx={x} cy={y} rx={8.5} ry={10.5} fill={ink} />
      <circle cx={x + 2.6} cy={y - 3.6} r={3} fill="#fff" />
      <circle cx={x - 2.4} cy={y + 3.8} r={1.4} fill="#fff" opacity={0.85} />
      <path d={`M ${x - 9} ${y - 7} Q ${x} ${y - 14} ${x + 9} ${y - 7}`} stroke={ink} strokeWidth={2} fill="none" strokeLinecap="round" />
      {lashes}
    </g>
  );
};
