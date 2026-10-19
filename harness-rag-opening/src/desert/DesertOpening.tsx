import React from 'react';
import {AbsoluteFill, Audio, getInputProps, staticFile} from 'remotion';
import {StoryProvider, useStory} from '../lib/story';
import {setTheme} from '../lib/theme';
import {NightSky, NightSkyPlate, NightWisps} from './NightSky';
import {FarDunesA, FarDunesB, FarDunesC, MidDunes, MidFarDunes} from './Dunes';
import {SandGround} from './SandGround';
import {SandDrift} from './DesertFX';
import {Camp, CampRim} from './Camp';
import {SandSweep, SweepOnLine} from './Sweep';
import {FogBand} from '../world/Terrain';
import {Bokeh, Motes, NearPlants} from '../world/Foreground';
import {StreamingTitle} from '../title/StreamingTitle';
import {Characters} from '../characters/Characters';
import {IngestionStage} from '../stage/IngestionStage';
import {curtainActive, curtainClip, curtainGone, CurtainFolds, CurtainHem, CurtainShadow} from '../fx/Curtain';
import {Finishing} from '../fx/Finishing';
import {BEAT, horseX} from '../lib/timeline';

/**
 * 夜 · 大漠旷野 — the same performance (duck, horse, title, curtain, stage) staged on a moonlit desert:
 * hook moon + Milky Way, rolling dune ranges, the cave-library cliff with its beacon smoke far ahead,
 * a caravan on the skyline, and the horse carrying its own warm light (马灯).
 */
const NEAR_A = [-120, 330, 1850, 2300, 2750, 3250, 3700, 4200, 4700, 5150];
const NEAR_B = [60, 2400, 3300, 4300, 5300, 6300, 7200];

const SKIP: string[] = ((getInputProps() as {skip?: string[]}).skip ?? []) as string[];
const on = (k: string) => !SKIP.includes(k);

const Scene: React.FC = () => {
  const {T, cam} = useStory();
  const clip = curtainClip(T);
  const gone = curtainActive(T) && curtainGone(T);
  const shake: React.CSSProperties = {
    transform: `translate(${cam.sx.toFixed(2)}px, ${cam.sy.toFixed(2)}px) rotate(${cam.roll.toFixed(4)}deg)`,
    transformOrigin: '50% 50%',
  };
  const ridersVisible = horseX(T) - cam.x < 2500;
  return (
    <AbsoluteFill style={{background: '#03050F', overflow: 'hidden'}}>
      {T >= BEAT.curtainStart - 0.02 ? <IngestionStage extra={on('sweep') ? <SweepOnLine /> : null} /> : null}
      <CurtainShadow T={T} />
      {!gone ? (
        <AbsoluteFill style={{clipPath: clip}}>
          <AbsoluteFill style={shake}>
            {on('sky') ? <NightSkyPlate /> : null}
            {on('sky') ? <NightSky /> : null}
            {on('clouds') ? <NightWisps /> : null}
            {on('far') ? <FarDunesC /> : null}
            {on('far') ? <FarDunesA /> : null}
            {on('far') ? <FarDunesB /> : null}
            {on('fog') ? <FogBand z={5} y={722} id="fogFar" color="#7F93C8" o={0.12} seed={31} dof={10} /> : null}
            {on('midfar') ? <MidFarDunes extra={on('camp') ? <Camp /> : null} /> : null}
            {on('title') ? <StreamingTitle /> : null}
            {on('mid') ? <MidDunes extra={on('camp') ? <CampRim /> : null} /> : null}
            {on('fog') ? <FogBand z={1.5} y={800} id="fogNear" color="#5E6FA6" o={0.1} seed={57} dof={8} /> : null}
            {on('ground') ? <SandGround /> : null}
            {on('drift') ? <SandDrift id="driftBack" seed={41} count={46} zMin={1} zMax={1.35} vMin={800} vMax={880} color="#B8C7F0" o={0.2} /> : null}
          </AbsoluteFill>
          <CurtainFolds T={T} />
        </AbsoluteFill>
      ) : null}
      {ridersVisible ? (
        <AbsoluteFill style={shake}>
          {on('chars') ? <Characters /> : null}
        </AbsoluteFill>
      ) : null}
      {!gone ? (
        <AbsoluteFill style={{clipPath: clip}}>
          <AbsoluteFill style={shake}>
            {on('drift') ? <SandDrift id="driftFront" seed={42} count={18} zMin={0.82} zMax={0.95} vMin={878} vMax={950} color="#C6D3F6" o={0.16} blur={2.4} /> : null}
            {on('fg') ? <Motes count={60} zMin={0.7} zMax={3} seed={5} warmP={0.12} coolC="#D3DEFF" o={0.6} /> : null}
            {on('fg') ? <NearPlants z={0.62} us={NEAR_A} seed={21} hMin={70} hMax={170} dof={2.6} baseV={1010} id="nearA" color="#060A1C" rim="#8EA4DA" rimO={0.4} glow={false} /> : null}
            {on('fg') ? <NearPlants z={0.38} us={NEAR_B} seed={22} hMin={130} hMax={280} dof={7} baseV={1080} color="#04071A" id="nearB" rim="#7F93CC" rimO={0.3} glow={false} /> : null}
            {on('fg') ? <Bokeh seed={3} count={10} z={0.3} c0="#DCE6FF" c1="#9FB4EE" gain={0.7} /> : null}
          </AbsoluteFill>
        </AbsoluteFill>
      ) : null}
      <CurtainHem T={T} />
      {on('sweep') ? <SandSweep /> : null}
      {on('finish') ? <Finishing light="lantern" /> : null}
    </AbsoluteFill>
  );
};

export const DesertOpening: React.FC = () => {
  setTheme('desert');
  return (
    <StoryProvider>
      <Scene />
      {on('audio') ? <Audio src={staticFile('sfx_desert.wav')} /> : null}
    </StoryProvider>
  );
};
