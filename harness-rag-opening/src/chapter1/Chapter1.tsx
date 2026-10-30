/**
 * Chapter 01 · 入库流程 — rough animatic (粗分镜) to check rhythm.
 * One example all the way through: 玄奘 / 唐僧 / 三藏法师 (and the other 三藏法师, 鸠摩罗什).
 * Layers: backdrop → world (camera) → finale → HUD → portal (from the opening's last frame) → lens finish.
 */
import React, {useMemo} from 'react';
import {AbsoluteFill, Audio, Img, getInputProps, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {frac, rng} from '../lib/math';
import {setTheme} from '../lib/theme';
import {DURATION_FRAMES, FPS} from '../lib/timeline';
import {StoryAt} from '../lib/story';
import {IngestionStage} from '../stage/IngestionStage';
import {f1, seg} from './kit';
import {B, cam, portal} from './model';
import {Docs, HeroChunks, Particles, Structure} from './Docs';
import {Flashes, Lamp, LampCone, RowCards, SimLines, Threads, Tokens} from './Extract';
import {Constellation, Provenance, Ribbons, WikiPage, pageFlyFade} from './Wiki';
import {Finale} from './Finale';
import {Hud} from './Hud';
import {CardMounds, Land, LandFore} from './Land';
import {Ch1Mute, useCh1Part} from './layers';

const W = 1920;
const H = 1080;
const SKIP: string[] = ((getInputProps() as {skip?: string[]}).skip ?? []) as string[];
const on = (k: string) => !SKIP.includes(k);

// ---------------------------------------------------------------- backdrop: night sky + the land (screen space, parallax on the camera)
const Backdrop: React.FC<{t: number; sky?: boolean; land?: boolean}> = ({t, sky = true, land = true}) => {
  const c = cam(t);
  const stars = useMemo(() => {
    const r = rng(5151);
    return Array.from({length: 190}, () => ({x: r(), y: r(), s: 0.5 + r() * 1.6, p: r() * 6.28, f: 0.6 + r() * 2, d: 0.3 + r() * 0.7}));
  }, []);
  const hy = Math.max(470, Math.min(760, 560 + (540 - c.y) * 0.3));
  return (
    <AbsoluteFill style={{background: sky ? 'radial-gradient(120% 90% at 50% 38%, #221B5A 0%, #14103A 48%, #0A0820 100%)' : undefined}}>
      <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0}}>
        <defs>
          <radialGradient id="c1Horizon">
            <stop offset={0} stopColor="#7A5CD6" stopOpacity={0.45} />
            <stop offset={1} stopColor="#7A5CD6" stopOpacity={0} />
          </radialGradient>
        </defs>
        {sky ? stars.map((s, i) => {
          const x = frac(s.x - (c.x - 960) * 0.00003 * s.d) * W;
          const y = s.y * (hy - 10);
          return <circle key={i} cx={f1(x)} cy={f1(y)} r={s.s} fill="#DCD8FF" opacity={(0.22 + 0.45 * Math.pow(0.5 + 0.5 * Math.sin(t * s.f + s.p), 2)).toFixed(3)} />;
        }) : null}
        {sky ? <ellipse cx={960} cy={f1(hy)} rx={1100} ry={120} fill="url(#c1Horizon)" /> : null}
        {land && on('land') ? <Land t={t} /> : null}
      </svg>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- the world (camera space)
const Defs: React.FC = () => (
  <defs>
    <linearGradient id="c1ScanG" x1={0} y1={0} x2={0} y2={1}>
      <stop offset={0} stopColor="#FFC46B" stopOpacity={0} />
      <stop offset={1} stopColor="#FFC46B" stopOpacity={0.38} />
    </linearGradient>
    <radialGradient id="c1LampGlass" cx={0} cy={13} r={13} fx={-2} fy={11} gradientUnits="userSpaceOnUse">
      <stop offset={0} stopColor="#FFF4C8" />
      <stop offset={0.45} stopColor="#FFC766" />
      <stop offset={1} stopColor="#D9782E" />
    </radialGradient>
    <radialGradient id="c1LampGlow">
      <stop offset={0} stopColor="#FFD58E" stopOpacity={0.62} />
      <stop offset={0.32} stopColor="#FFA650" stopOpacity={0.2} />
      <stop offset={1} stopColor="#FF8A3A" stopOpacity={0} />
    </radialGradient>
    <linearGradient id="c1Cone" x1={0} y1={0} x2={0} y2={1}>
      <stop offset={0} stopColor="#FFD58E" stopOpacity={0.5} />
      <stop offset={1} stopColor="#FFB86B" stopOpacity={0.06} />
    </linearGradient>
    <radialGradient id="c1Pool">
      <stop offset={0} stopColor="#FFC27A" stopOpacity={0.5} />
      <stop offset={1} stopColor="#FFC27A" stopOpacity={0} />
    </radialGradient>
    <radialGradient id="c1GoldGlow">
      <stop offset={0} stopColor="#FFD27A" stopOpacity={0.45} />
      <stop offset={1} stopColor="#FFD27A" stopOpacity={0} />
    </radialGradient>
  </defs>
);

const World: React.FC<{t: number}> = ({t}) => {
  const c = cam(t);
  return (
    <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0}}>
      <Defs />
      <g transform={`translate(960 540) scale(${c.z.toFixed(5)}) translate(${f1(-c.x)} ${f1(-c.y)})`}>
        <Constellation t={t} />
        <Docs t={t} />
        <Structure t={t} />
        <HeroChunks t={t} />
        <Particles t={t} />
        <RowCards t={t} />
        {on('land') ? <CardMounds t={t} /> : null}
        <LampCone t={t} />
        <Threads t={t} />
        <SimLines t={t} />
        <Flashes t={t} />
        <Tokens t={t} />
        <Lamp t={t} />
        <Ribbons t={t} />
        <WikiPage t={t} fade={pageFlyFade(-1, t)} />
        <Provenance t={t} />
      </g>
    </svg>
  );
};

// ---------------------------------------------------------------- S0: push into the 文档 card of the opening's last frame
const Portal: React.FC<{t: number}> = ({t}) => {
  const o = 1 - seg(t, B.xfA, B.xfB);
  if (o <= 0) return null;
  const p = portal(t);
  return (
    <AbsoluteFill style={{opacity: o}}>
      <AbsoluteFill style={{transformOrigin: '0 0', transform: `translate(${p.cx.toFixed(2)}px, ${p.cy.toFixed(2)}px) scale(${p.Z.toFixed(5)}) translate(${(-p.px).toFixed(2)}px, ${(-p.py).toFixed(2)}px)`}}>
        <StoryAt frame={DURATION_FRAMES - 1 + t * FPS}>
          <IngestionStage />
        </StoryAt>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- lens finish (same as the opening's night look, no fade-up)
const Finish: React.FC<{frame: number; grainIdx: number}> = ({frame, grainIdx}) => {
  const r = rng(frame * 7 + 3);
  const gx = Math.floor(r() * 256);
  const gy = Math.floor(r() * 256);
  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <AbsoluteFill style={{background: 'radial-gradient(ellipse 75% 70% at 50% 46%, rgba(0,0,0,0) 56%, rgba(2,4,20,0.58) 100%)'}} />
      <AbsoluteFill style={{overflow: 'hidden'}}>
        {[0, 1, 2].flatMap((ix) =>
          [0, 1, 2].map((iy) => <Img key={`${ix}${iy}`} src={staticFile(`grain${grainIdx % 4}.png`)} style={{position: 'absolute', left: ix * 960 - gx, top: iy * 540 - gy, width: 960, height: 540}} />),
        )}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const Chapter1: React.FC = () => {
  setTheme('desert');
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const show = useCh1Part();
  const mute = React.useContext(Ch1Mute);
  return (
    <AbsoluteFill style={{background: show('bg') ? '#0A0820' : undefined, overflow: 'hidden'}}>
      {t >= B.xfA - 0.05 && (show('sky') || show('land')) ? <Backdrop t={t} sky={show('sky')} land={show('land')} /> : null}
      {t >= B.xfA - 0.05 && show('world') ? <World t={t} /> : null}
      {t >= B.xfA - 0.05 && on('land') && show('fore') ? <LandFore t={t} /> : null}
      {on('finale') ? <Finale t={t} /> : null}
      {on('hud') && show('hud') ? <Hud t={t} /> : null}
      {show('world') ? <Portal t={t} /> : null}
      {on('finish') && show('finish') ? <Finish frame={frame} grainIdx={Math.round(t * 30)} /> : null}
      {on('audio') && show('audio') && !mute ? <Audio src={staticFile('sfx_ch1.wav')} /> : null}
    </AbsoluteFill>
  );
};
