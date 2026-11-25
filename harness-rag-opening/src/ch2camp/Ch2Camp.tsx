/**
 * 第二章 · 崖顶篝火的 2.5D 段（ch2_design §4：0–6 s 推上崖顶 → 提问 → 进瞳孔；62.2–68 s 回答 → 退回宽景）
 * 一条 68 s、30 fps 的合成，帧号 = 章节时间 × 30；只有 0–6 s 和 62.2–68 s 有画面，中间是 3D 段（Ch2Previz）。
 * 营地的层先是第 25 轮（续四）拆的 13 层，续三起是 ch2_concept/camp27_layers.py 拆的 20 层（→ camp27_export.py → public/ch2camp/），
 * 在 WebGL 里按线性光叠（gl.ts）；0–1.6 s 第一章末帧拆成几部分，按镜头模型（model.ts）各自放大、平移。
 * 第 27 轮：营地的层画布四周留了边（CAMP_PAD 400 / 64 / 700 / 800），崖沿下的崖壁是 camp27_wall.py 画的贴图；
 * 续三：会动的东西拆成单独的层（camp27_layers.py），动法在 motion.ts；问题逐字飞（question.ts，字形贴图 camp27_glyphs.py）。3.0 s 正好是 F0b。
 * 续四、续五：3.2–6.0 s 接住、推进右眼（矢量圆眼、失焦），5.93 s 起是预演开头的暗蓝。
 * 续六：62.2–68 s——从瞳孔的黑里退出来、急刹、回答（answer.ts：气泡在合成里模糊它后面的画面，流式出字），64.8 s 正好是 F11；
 *   65.2–66.6 s 沿 0–1.6 s 的路退回宽景，66.6 s 起是 Ch2Bookend 的收尾（字淡入），68 s 和它逐像素一样。
 */
import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {AbsoluteFill, Freeze, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {Chapter1} from '../chapter1/Chapter1';
import {FinaleTitle} from '../chapter1/Finale';
import {Ch1Only, Ch1Part} from '../chapter1/layers';
import {BOOKEND, Ch2Bookend, END_TITLE, EndGlow, useCh1Last} from '../dev/Ch2Bookend';
import {CampGL, FrameParams, LayerDraw, Motion} from './gl';
import {T_KEY, amberGain, fireFlicker, keyOf, lampFlicker, lampJump, motionParams, sparksAt} from './motion';
import {Question} from './question';
import {Answer} from './answer';
import {BACK0, BACK1, BLACK, CATCH, CH1_DEPTH, CX, DUCK_Z, EYE_PX, EYE_R_PX, F, H, HOR, KEY_B, OUT0, P0, PUSH, RISE, SEG_A, SEG_B, T_HOLD, W, camAt, ch1Xf, sstep, tauB} from './model';

const SANS = '"Noto Sans SC", "Noto Sans CJK SC", sans-serif';
const MONO = '"Liberation Mono", "Consolas", monospace';

type Xf = {s: number; tx: number; ty: number} | null;

/** one part of chapter 1's last frame, moved as a billboard */
const Ch1Layer: React.FC<{parts: Ch1Part[]; xf?: Xf; opacity?: number}> = ({parts, xf, opacity = 1}) => {
  const last = useCh1Last();
  if (xf === null || opacity <= 0.002) return null;
  const tr = xf ? `matrix(${xf.s.toFixed(6)}, 0, 0, ${xf.s.toFixed(6)}, ${xf.tx.toFixed(3)}, ${xf.ty.toFixed(3)})` : undefined;
  return (
    <AbsoluteFill style={{transformOrigin: '0 0', transform: tr, opacity: opacity < 0.999 ? opacity : undefined}}>
      <Ch1Only.Provider value={new Set(parts)}>
        <Freeze frame={last}>
          <Chapter1 />
        </Freeze>
      </Ch1Only.Provider>
    </AbsoluteFill>
  );
};

const PHASES = [
  {a: 0, b: T_HOLD, label: '定格第一章末帧（= F0）'},
  {a: T_HOLD, b: 0.62, label: '推近崖壁：窟窗往下沉，崖沿升过远处的沙山'},
  {a: 0.62, b: 1.6, label: '升过崖沿：崖壁沉下去，沙海露出来'},
  {a: 1.6, b: 3.2, label: '提问 · 过肩慢推（3.0 s = F0b）'},
  {a: 3.2, b: 4.2, label: '接住 · 小黄鸭换「呆萌」圆眼，马惊讶、马灯跳一下'},
  {a: 4.2, b: 6.0, label: '进瞳孔 · 顺着字的弧推进右眼，字一个个钻进去，5.93 s 起黑'},
  {a: 62.2, b: 63.0, label: '出瞳孔 · 答案珠跟着镜头从右眼里出来'},
  {a: 63.0, b: 64.45, label: '回答 · 珠压扁成胶囊，流式出字；急刹在过肩机位'},
  {a: 64.45, b: 65.2, label: '说完 · 小黄鸭眯眼笑，马开心（64.8 s = F11）'},
  {a: 65.2, b: 66.6, label: '退回宽景 · 气泡缩成一粒暖光往上浮，#02 / #07 变亮'},
  {a: 66.6, b: 68.01, label: '收尾字（68 s = Ch2Bookend 的末帧）'},
];

/** the 呆萌 right eye as a vector from 4.4–4.6 s on (at F0b's size it looks the same as the texture); its lit colours are the
 *  expression render's (camp27_layers duck_f01, linear): inside, the ring under the rim, the highlight (the lantern's flame) */
const EYE_INNER: [number, number, number] = [0.00448, 0.00248, 0.00171];
const EYE_RIM: [number, number, number] = [0.00016, 0.00009, 0.00004];
const EYE_HI: [number, number, number] = [0.718, 0.423, 0.317];
/** the previz's dark at 6.0 s (Ch2Previz frame 0: the space colour, sRGB 7, 6, 26); the 3D return comes out of the same dark at 62.2 s */
const PREVIZ_DARK: [number, number, number] = [7 / 255, 6 / 255, 26 / 255];
/** where the warm dot (the answer bubble, shrunk) ends: Ch2Bookend's ember seen from P0, at the camp's distance */
const EMBER_END = (() => {
  const D = DUCK_Z - P0.z;
  return {x: P0.x + (D * (BOOKEND.ember.x - CX)) / F, y: P0.y - (D * (BOOKEND.ember.y - HOR)) / F, z: P0.z + D};
})();

/** the keyframes' subtitle (camp24_notes); Ch2Animatic uses it for 6–62.2 s too */
export const Subtitle: React.FC<{text: string; o: number}> = ({text, o}) =>
  o <= 0.002 ? null : (
    <div style={{position: 'absolute', left: 0, right: 0, top: H - 104 - 37, display: 'flex', justifyContent: 'center', opacity: o}}>
      <div style={{fontFamily: SANS, fontWeight: 500, fontSize: 40, lineHeight: '58px', color: 'rgba(246,242,255,0.96)', background: 'rgba(10,8,28,0.59)', borderRadius: 37, padding: '8px 34px'}}>{text}</div>
    </div>
  );

/** the rise's time a frame is at: 0–6 s itself; 62.2–65.2 s over the camp (as at 3 s); 65.2–66.6 s the 0–1.6 s path backwards */
const riseTime = (t: number) => (t < 30 ? t : t < BACK0 ? 3.0 : tauB(t));

/** layer opacities and settings at time t, with each layer's own motion (motion.ts); flying = the question / the answer draw themselves
 *  (the static text layer only fades in for the 'static' check) */
const campLayers = (t: number, M?: Motion, flying = false, ta = t): Record<string, LayerDraw> => {
  const r = riseTime(t);
  const rising = r < 1.6;
  const fig = RISE.campFigures(r);
  // past the canvas pad (the near ground in a grazing view, ~2 % of a frame at most): stretch the edge pixels
  const near = {edge: r < T_KEY};
  const sea = RISE.campSea(r);
  const L: Record<string, LayerDraw> = {
    sky: {opacity: 1, noAlpha: true},
    stars: {opacity: 1},
    // #02 / #07: they come through faintly while we rise (0–1.6 s); on the way back they stay and brighten (they fade with the camp's sky)
    amber: {opacity: t < 30 ? RISE.amber(r) : 1, gain: amberGain(t)},
    sea: {opacity: sea},
    beacons: {opacity: sea},
    caravan: {opacity: sea},
    seawisps: {opacity: sea},
    ground: {opacity: r < 0.5 ? 0 : 1, lip: rising, ...near},
    groundwisps: {opacity: r < 0.5 ? 0 : 1, lip: rising, ...near},
    notch: {opacity: RISE.campNotch(r), ...near, kind: 'lipwall'},
    trickles: {opacity: RISE.campNotch(r), ...near},
    smoke: {opacity: fig},
    horse: {opacity: fig},
    duck: {opacity: fig},
    bedroll: {opacity: fig, ...near},
    fire: {opacity: fig},
    wood: {opacity: fig, ...near},
    sparks: {opacity: fig},
    text: {opacity: flying ? 1 : t < 30 ? RISE.campText(r) : 0},
    user: {opacity: fig, ...near},
  };
  const mp = motionParams(t, M, ta);
  for (const k of Object.keys(mp)) if (L[k]) L[k] = {...L[k], ...mp[k]};
  return L;
};

/** check: everything frozen at the keyframe's state (no flicker, frame 0, no flows), so a still can be compared with F0b at any time */
const staticLayers = (L: Record<string, LayerDraw>) => {
  const out: Record<string, LayerDraw> = {};
  for (const [k, v] of Object.entries(L)) out[k] = {...v, fireK: 0, lampK: 0, frame: 0, egain: 1, flow: undefined, twinkle: 0, sway: undefined, shiftX: 0, shiftY: 0};
  return out;
};

/** 66.6–68 s: chapter 1's last frame with the closing title fading in and the end's lights (a dissolve from the frame without the title
 *  over the full Ch2Bookend frame, so once the title is in this is exactly Ch2Bookend end=true) */
const BookendIn: React.FC<{t: number}> = ({t}) => {
  const last = useCh1Last();
  const title = sstep(BACK1, BACK1 + 0.6, t);
  // 九层楼的门暖一下 once the tower is home (the door is chapter 1's, it doesn't move from here on)
  const door = sstep(BACK1, BACK1 + 0.4, t);
  if (title >= 0.999) return <Ch2Bookend end />;
  return (
    <AbsoluteFill>
      <FinaleTitle.Provider value={END_TITLE}>
        <Freeze frame={last}>
          <Chapter1 />
        </Freeze>
      </FinaleTitle.Provider>
      <AbsoluteFill style={{opacity: 1 - title}}>
        <Ch1Only.Provider value={new Set<Ch1Part>(['bg', 'sky', 'land', 'world', 'fore', 'cliff', 'tower', 'camp', 'ridge', 'motes', 'hud', 'finish', 'audio'])}>
          <Freeze frame={last}>
            <Chapter1 />
          </Freeze>
        </Ch1Only.Provider>
      </AbsoluteFill>
      <EndGlow door={door} />
    </AbsoluteFill>
  );
};

/** the warm dot the answer bubble shrank into, on its way up to the closing shot's ember (Ch2Bookend's look) */
const EmberDot: React.FC<{x: number; y: number; o: number}> = ({x, y, o}) => (
  <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0, opacity: o < 0.999 ? o : undefined}}>
    <defs>
      <radialGradient id="emGlow">
        <stop offset={0} stopColor="#FFE2A8" stopOpacity={1} />
        <stop offset={0.45} stopColor="#FFB45A" stopOpacity={0.45} />
        <stop offset={1} stopColor="#FF9A40" stopOpacity={0} />
      </radialGradient>
      <radialGradient id="emHalo">
        <stop offset={0} stopColor="#FFC46B" stopOpacity={0.45} />
        <stop offset={1} stopColor="#FFA040" stopOpacity={0} />
      </radialGradient>
    </defs>
    <circle cx={x} cy={y} r={22} fill="url(#emHalo)" opacity={0.7} />
    <circle cx={x} cy={y} r={7} fill="url(#emGlow)" />
    <circle cx={x} cy={y} r={1.8} fill="#FFF6DE" />
  </svg>
);

/** r32 (S11): how far the camera drifts back while the answer is held (m; with the brake's tail the board at 4.2 m shrinks by about 3 %, 1 % a second) */
const HOLD_DRIFT = 0.1;
/** r32 (S11): the user nods once the answer is out: the silhouette dips 8 px and comes back (0.5 s of the 2.8 s hold) */
const nodded = (L: Record<string, LayerDraw>, hold: number | undefined): Record<string, LayerDraw> => {
  if (hold === undefined || hold <= 0.24 || hold >= 0.42) return L;
  const u = (hold - 0.24) / 0.18;
  return {...L, user: {...L.user, shiftY: -8 * Math.sin(Math.PI * u) ** 2}};      // (a layer's shift is a sampling offset: negative = down)
};

/** r32 (S11): the two amber stars over the fire are the sources. When a bead drops into the sentence its star answers: a pulse and a
 *  small tag (① #02 / ② #07) beside it, until the camera pulls back. The stars are at infinity: they only move with the pan */
const SourceTags: React.FC<{t: number; stars: [number, number][]; at: number[]; pan: [number, number]; real: (T: number) => number}> = ({t, stars, at, pan, real}) => (
  <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0}}>
    <defs>
      <radialGradient id="srcGlow">
        <stop offset={0} stopColor="#FFE2A8" stopOpacity={0.95} />
        <stop offset={0.4} stopColor="#FFB45A" stopOpacity={0.4} />
        <stop offset={1} stopColor="#FF9A40" stopOpacity={0} />
      </radialGradient>
    </defs>
    {stars.map(([sx, sy], i) => {
      const a = at[i];
      if (t < a) return null;
      const dr = real(t) - real(a);            // real seconds since the bead dropped in
      const o = sstep(0, 0.25, dr) * (1 - sstep(BACK0, BACK0 + 0.3, t));
      if (o <= 0.002) return null;
      const pulse = Math.exp(-dr / 0.3);
      const x = sx + pan[0], y = sy + pan[1];
      return (
        <g key={i} opacity={o}>
          <circle cx={x} cy={y} r={16 + 26 * pulse} fill="url(#srcGlow)" opacity={0.55 + 0.45 * pulse} />
          <text x={x} y={y - 24} textAnchor="middle" fontFamily={SANS} fontSize={30} fontWeight={500} fill="#FFCF8A" style={{textShadow: '0 1px 8px rgba(6,5,20,0.9)'}}>
            {`${'①②'[i]} #0${[2, 7][i]}`}
          </text>
        </g>
      );
    })}
  </svg>
);

/** noHold (check): no frozen chapter-1 frame at the start, the split layers from frame 0 (identity there, should equal F0);
 *  still='static' (check): the camp's own motion off; hang (r29, the animatic turns it on): ①② come out of the eye hanging on the
 *  bead, as the return takes them through the window, and hop into the sentence from there (answer.ts);
 *  clock (r32, the re-timed animatic Ch2Animatic32): t = the chapter time to show instead of frame / fps, amb = the clock the camp's
 *  own motion runs on (flames, sparks, drifting sand and smoke stay real-time while the story is held or slowed). Without it
 *  both are frame / fps, as before. hold = 0 → 1 through the answer's hold (r32, S11): the camera keeps drifting back a little instead of
 *  locking, and the user nods; real = the real clock a chapter time falls on (the source tags fade and pulse in real seconds);
 *  ans32 (r32, S11): the answer in its new layout -- the answer word first (84 px), then the sentence (50 px) on a rounded board
 *  (public/ch2camp/ask/a32, ch2_concept/camp32_answer.py); without it the capsule of F11 (a/), pixel for pixel as before */
export const Ch2Camp: React.FC<{hud?: boolean; grain?: boolean; subs?: boolean; noHold?: boolean; still?: 'static' | ''; hang?: boolean; clock?: {t: number; amb: number; hold?: number; real?: (T: number) => number}; ans32?: boolean}> = ({
  hud = true,
  grain = true,
  subs = true,
  noHold = false,
  still = '',
  hang = false,
  clock,
  ans32 = false,
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = clock ? clock.t : frame / fps;
  const ta = clock ? clock.amb : t;
  const ch1Last = useCh1Last();     // r30: chapter 1's last frame at this composition's rate (1919 at 30 fps, 3838 in the 60 fps Chapter2)
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const glRef = useRef<CampGL | null>(null);
  const qRef = useRef<Question | null>(null);
  const aRef = useRef<Answer | null>(null);
  const [ready, setReady] = useState(false);
  const [loadHandle] = useState(() => delayRender('ch2camp: load layers'));
  useEffect(() => {
    let dead = false;
    (async () => {
      const g = new CampGL(canvasRef.current!);
      await g.load('ch2camp/ask', (p) => staticFile(p), {sky: staticFile('ch2camp/ch1/sky.png'), land: staticFile('ch2camp/ch1/land.png')}, 'ch2camp/wall');
      const qm = await g.loadQuestion('ch2camp/ask/q', (p) => staticFile(p));
      const am = await g.loadAnswer(ans32 ? 'ch2camp/ask/a32' : 'ch2camp/ask/a', (p) => staticFile(p));
      if (dead) return;
      const M = g.man.motion;
      const arc = (g.man.info as {arc?: [number, number][]}).arc;
      if (M && arc) qRef.current = new Question(arc, qm, M.dust, M.arc_len);
      aRef.current = new Answer(am);
      glRef.current = g;
      setReady(true);
      continueRender(loadHandle);
    })().catch((e) => {
      console.error(e);
      throw e;
    });
    return () => {
      dead = true;
    };
  }, []);

  const inA = t < SEG_A[1];
  const inB = t >= SEG_B[0];
  const hold = inA && t < T_HOLD - 1e-6 && !noHold;
  const bookend = inB && t >= BACK1;
  const glOn = (inA && !hold) || (inB && !bookend);
  const cam0 = camAt(inA ? Math.min(t, SEG_A[1]) : t);
  // r32 (S11): after the hard brake the camera does not come to a dead stop on the answer -- it keeps a little of its way and drifts
  // back (the same direction as the way out of the eye and the pull-back to come); the pull-back takes it from there
  const aHold = inB ? clock?.hold : undefined;
  const drift = aHold !== undefined ? HOLD_DRIFT * aHold * (1 - sstep(BACK0, BACK0 + 0.3, t)) : 0;
  const c = drift ? {...cam0.c, z: cam0.c.z - drift} : cam0.c;
  const pan = cam0.pan;
  const r = riseTime(t);
  const ch1On = (inA && !hold && t < 1.0) || (inB && !bookend && r < 1.0);
  useLayoutEffect(() => {
    if (!ready || !glRef.current || !glOn) return;
    const h = delayRender('ch2camp: frame');
    const M = glRef.current.man.motion;
    const fire = (glRef.current.man.info as {fire?: [number, number]}).fire ?? [1150, 936];
    const flying = still !== 'static' && (inA ? !!qRef.current : !!aRef.current);
    const P: FrameParams = {
      cam: c,
      pan,
      t: ta,
      tKey: keyOf(ta),
      sparks: M && still !== 'static' ? sparksAt(ta, M, fire) : undefined,
      sparkDepth: 4.216,
      question: flying && inA ? qRef.current!.at(t, c, pan) : undefined,
      answer: flying && inB ? aRef.current!.at(t, c, pan, EYE_PX, DUCK_Z, hang) : undefined,
      layers: still === 'static' ? staticLayers(campLayers(t, M)) : nodded(campLayers(t, M, flying, ta), aHold),
      wall: RISE.wall(r),
      finish: RISE.campFinish(r),
      grain: grain ? 1 : 0,
      seed: frame * 0.618 + 1.3,
      ch1: ch1On ? {campSky: RISE.campSky(r), land: RISE.ch1Land(r), landXf: ch1Xf(CH1_DEPTH.land, c, pan)} : undefined,
      // the right eye from the catch on: the flare when it lights up, the vector eye from 4.4 s with what it reflects; on the way out
      // (62.2 s) it is the vector eye again until it is small
      eye: (inA && t >= CATCH) || (inB && t < 63.0) ? {c: EYE_PX, r: EYE_R_PX, depth: DUCK_Z, inner: EYE_INNER, rim: EYE_RIM, hi: EYE_HI,
        opacity: inA ? sstep(4.4, 4.6, t) : 1 - sstep(62.75, 62.95, t),
        hiGain: lampFlicker(t), glint: still === 'static' || inB ? 0 : 1.6 * lampJump(t), fire: 0.05 * fireFlicker(ta, M?.fire_energy ?? []),
        arc: inA && qRef.current ? 0.02 * qRef.current.wordsOut(t) : 0, glints: inA && qRef.current ? qRef.current.eyeGlints(t) : []} : undefined,
      // depth of field: in from 4.2 s, focused on the eye, the duck's face falling away from it (a 1.2 cm aperture); out again 62.5–63.1 s
      dof: still !== 'static' && ((inA && t > PUSH) || (inB && t < 63.1))
        ? {aper: 0.5 * 1228 * 0.012 * (inA ? sstep(PUSH, 5.2, t) : 1 - sstep(62.5, 63.1, t)), focus: DUCK_Z - c.z, curv: 4, focusPt: EYE_PX} : undefined,
      fade: {amount: inA ? sstep(BLACK - 0.07, BLACK, t) : 1 - sstep(OUT0, OUT0 + 0.08, t), col: PREVIZ_DARK},
    };
    glRef.current.render(P);
    continueRender(h);
  }, [ready, t, ta]);

  const cliffXf = ch1Xf(CH1_DEPTH.cliff, c, pan);
  const phase = PHASES.find((p) => t >= p.a && t < p.b);
  // the end's lights over the camp while we pull back (the stars at infinity don't move), and the door once the tower is home
  const endStars = inB && !bookend ? sstep(65.9, 66.5, t) : 0;
  const ember = inB && !bookend && aRef.current ? aRef.current.emberAt(t, c, pan, EMBER_END) : null;
  return (
    <AbsoluteFill style={{background: '#000'}}>
      <canvas ref={canvasRef} width={W} height={H} style={{position: 'absolute', width: '100%', height: '100%', visibility: glOn ? 'visible' : 'hidden'}} />
      {hold ? (
        <Freeze frame={ch1Last}>
          <Chapter1 />
        </Freeze>
      ) : null}
      {ch1On ? (
        <>
          <Ch1Layer parts={['cliff', 'motes']} xf={cliffXf} opacity={RISE.ch1Cliff(r)} />
          <Ch1Layer parts={['tower']} xf={cliffXf} opacity={RISE.ch1Tower(r)} />
          <Ch1Layer parts={['camp']} xf={cliffXf} opacity={RISE.ch1Camp(r)} />
          <Ch1Layer parts={['ridge']} xf={ch1Xf(CH1_DEPTH.ridge, c, pan)} />
          {inA ? <Ch1Layer parts={['title']} opacity={RISE.ch1Title(r)} /> : null}
          <Ch1Layer parts={['finish']} opacity={RISE.ch1Finish(r)} />
        </>
      ) : null}
      {endStars > 0.002 ? <EndGlow stars={endStars} door={0} ember={0} /> : null}
      {ans32 && inB && !bookend && ready && glRef.current && aRef.current ? (
        <SourceTags
          t={t}
          stars={[(glRef.current.man.info as {star2: [number, number]}).star2, (glRef.current.man.info as {star7: [number, number]}).star7]}
          at={aRef.current.meta.items.map((it, i) => (it.kind === 'bead' ? aRef.current!.tOut[i] + 0.3 : -1)).filter((v) => v >= 0)}
          pan={pan}
          real={clock?.real ?? ((T: number) => T)}
        />
      ) : null}
      {ember && ember.o > 0.002 ? <EmberDot x={ember.x} y={ember.y} o={ember.o} /> : null}
      {bookend ? <BookendIn t={t} /> : null}
      {!inA && !inB ? (
        <AbsoluteFill style={{alignItems: 'center', justifyContent: 'center', fontFamily: SANS, fontSize: 30, color: '#6E6A90'}}>6–62.2 s：3D 段（Ch2Previz / 回程）</AbsoluteFill>
      ) : null}
      {subs && inA ? <Subtitle text="问题飞进它的眼睛，检索开始" o={Math.min(1, Math.max(0, (t - 1.6) / 0.3)) * (1 - sstep(5.75, 5.9, t))} /> : null}
      {subs && inB ? <Subtitle text="答案带着出处，回到篝火边" o={sstep(62.45, 62.75, t) * (1 - sstep(66.3, 66.6, t))} /> : null}
      {hud ? (
        <div style={{position: 'absolute', left: 40, top: 30, padding: '10px 18px', background: 'rgba(11,10,28,0.55)', borderRadius: 10, fontFamily: SANS, color: '#F2F0FF'}}>
          <div style={{fontSize: 24, fontWeight: 700}}>第二章 · 崖顶篝火 2.5D（Ch2Camp）</div>
          <div style={{fontSize: 17, color: '#B9B2F0', marginTop: 4}}>
            {inB ? `第 27 轮 · 第 5 步：回答、退回宽景（${KEY_B.toFixed(1)} s = F11）` : '第 27 轮 · 第 4 步：接住、推进右眼、进瞳孔（3.0 s = F0b）'}
          </div>
          <div style={{fontSize: 22, marginTop: 8, fontFamily: MONO}}>{t.toFixed(2)} s　<span style={{fontFamily: SANS}}>{phase?.label ?? ''}</span></div>
          <div style={{fontSize: 15, marginTop: 4, color: '#9E99C8', fontFamily: MONO}}>
            cam X {c.x.toFixed(2)}  Y {c.y.toFixed(2)}  Z {c.z.toFixed(2)} m
          </div>
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
