import React from 'react';
import {AbsoluteFill, Audio, getInputProps, staticFile} from 'remotion';
import {StoryProvider, useStory} from './lib/story';
import {Sky, Clouds} from './world/Sky';
import {FarMountains, FogBand, MidFarHills, MidHills} from './world/Terrain';
import {Ground} from './world/Ground';
import {Bokeh, Motes, NearPlants, PageFlock} from './world/Foreground';
import {StreamingTitle} from './title/StreamingTitle';
import {Characters} from './characters/Characters';
import {IngestionStage} from './stage/IngestionStage';
import {curtainActive, curtainClip, curtainGone, CurtainFolds, CurtainHem, CurtainShadow} from './fx/Curtain';
import {Finishing} from './fx/Finishing';
import {BEAT, horseX} from './lib/timeline';
import {setTheme} from './lib/theme';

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
    <AbsoluteFill style={{background: '#05040C', overflow: 'hidden'}}>
      {T >= BEAT.curtainStart - 0.02 ? <IngestionStage /> : null}
      <CurtainShadow T={T} />
      {!gone ? (
        <AbsoluteFill style={{clipPath: clip}}>
          <AbsoluteFill style={shake}>
            {on('sky') ? <Sky /> : null}
            {on('clouds') ? <Clouds /> : null}
            {on('far') ? <FarMountains /> : null}
            {on('flock') ? <PageFlock /> : null}
            {on('midfar') ? <MidFarHills /> : null}
            {on('fog') ? <FogBand z={3.4} y={738} id="fogFar" color="#F0A992" o={0.2} seed={31} dof={10} /> : null}
            {on('title') ? <StreamingTitle /> : null}
            {on('mid') ? <MidHills /> : null}
            {on('fog') ? <FogBand z={1.5} y={790} id="fogNear" color="#B9809A" o={0.14} seed={57} dof={8} /> : null}
            {on('ground') ? <Ground /> : null}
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
            {on('fg') ? <Motes count={70} zMin={0.7} zMax={3} seed={5} /> : null}
            {on('fg') ? <NearPlants z={0.62} us={NEAR_A} seed={21} hMin={90} hMax={200} dof={2.6} baseV={1010} id="nearA" /> : null}
            {on('fg') ? <NearPlants z={0.38} us={NEAR_B} seed={22} hMin={150} hMax={320} dof={7} baseV={1080} color="#0E0919" id="nearB" /> : null}
            {on('fg') ? <Bokeh seed={3} count={14} z={0.3} /> : null}
          </AbsoluteFill>
        </AbsoluteFill>
      ) : null}
      <CurtainHem T={T} />
      {on('finish') ? <Finishing /> : null}
    </AbsoluteFill>
  );
};

export const Opening: React.FC = () => {
  setTheme('dusk');
  return (
    <StoryProvider>
      <Scene />
      {/* frame-locked procedural sound design (scripts/sfx.py, cues from scripts/events.ts) */}
      {on('audio') ? <Audio src={staticFile('sfx.wav')} /> : null}
    </StoryProvider>
  );
};
