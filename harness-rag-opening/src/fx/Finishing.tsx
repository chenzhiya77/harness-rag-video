import React from 'react';
import {AbsoluteFill, Img, staticFile} from 'remotion';
import {clamp, easeInOutCubic, easeOutCubic, rng, smoothstep} from '../lib/math';
import {BEAT, H, W} from '../lib/timeline';
import {project, useStory} from '../lib/story';
import {SUN} from '../world/Sky';
import {lanternState} from '../desert/lantern';
import {edgeX} from './Curtain';

export const LETTERBOX = (H - W / 2.39) / 2;

/**
 * lens + film finishing: anamorphic flare, vignette, 2.39:1 bars that open to 16:9, grain, fade-up.
 * light='sun' → streak on the setting sun (dusk); light='lantern' → streak riding on the 马灯 (night).
 */
export const Finishing: React.FC<{light?: 'sun' | 'lantern'}> = ({light = 'sun'}) => {
  const {T, tReal, frame, cam} = useStory();
  const fadeUp = 1 - easeOutCubic(clamp(tReal / 0.75));
  const bars = 1 - easeInOutCubic(clamp((T - BEAT.letterboxOpen) / 0.85));
  const barH = LETTERBOX * bars;
  // the anamorphic streak dies once the curtain has wiped the sun
  const sunY = SUN.y - cam.y * 0.03;
  const sunWiped = T > BEAT.curtainStart && edgeX(sunY, T) > SUN.x - 60;
  let flare = (sunWiped ? 0 : 1) * (0.55 + 0.1 * Math.sin(T * 2.3)) * smoothstep(0.2, 1.2, T);
  let fx = SUN.x;
  let fy = sunY;
  const night = light === 'lantern';
  if (night) {
    // follow the lamp through the same shake/roll transform as the riders' plane
    const s = lanternState(T);
    const p = project(cam, 1, s.x, s.y);
    const a = (cam.roll * Math.PI) / 180;
    const dx = p.x - W / 2;
    const dy = p.y - H / 2;
    fx = W / 2 + cam.sx + dx * Math.cos(a) - dy * Math.sin(a);
    fy = H / 2 + cam.sy + dx * Math.sin(a) + dy * Math.cos(a);
    const onScreen = clamp((W + 60 - fx) / 160) * clamp((fx + 60) / 160);
    flare = onScreen * (0.36 + 0.5 * (s.flick - 0.82)) * smoothstep(0.15, 1.0, T);
  }
  const r = rng(frame * 7 + 3);
  const gx = Math.floor(r() * 256);
  const gy = Math.floor(r() * 256);
  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      {flare > 0.01 && !night ? (
        <AbsoluteFill>
          <div style={{position: 'absolute', left: SUN.x - 900, top: sunY - 3, width: 1800, height: 6, borderRadius: 3, background: 'linear-gradient(90deg, rgba(120,170,255,0), rgba(150,190,255,0.35) 35%, rgba(255,236,200,0.9) 50%, rgba(150,190,255,0.35) 65%, rgba(120,170,255,0))', filter: 'blur(2px)', opacity: flare}} />
          <div style={{position: 'absolute', left: SUN.x - 500, top: sunY - 18, width: 1000, height: 36, borderRadius: 18, background: 'radial-gradient(ellipse at 50% 50%, rgba(255,214,160,0.35), rgba(255,214,160,0) 70%)', opacity: flare}} />
          <div style={{position: 'absolute', left: W - SUN.x * 0.62 - 40, top: H - sunY * 0.7 - 40, width: 80, height: 80, borderRadius: 40, background: 'radial-gradient(circle, rgba(170,200,255,0.16), rgba(170,200,255,0) 70%)', opacity: flare}} />
        </AbsoluteFill>
      ) : null}
      {flare > 0.01 && night ? (
        <AbsoluteFill>
          <div style={{position: 'absolute', left: fx - 700, top: fy - 2, width: 1400, height: 4, borderRadius: 2, background: 'linear-gradient(90deg, rgba(110,150,255,0), rgba(130,170,255,0.32) 32%, rgba(255,226,170,0.95) 50%, rgba(130,170,255,0.32) 68%, rgba(110,150,255,0))', filter: 'blur(1.6px)', opacity: flare}} />
          <div style={{position: 'absolute', left: fx - 340, top: fy - 14, width: 680, height: 28, borderRadius: 14, background: 'radial-gradient(ellipse at 50% 50%, rgba(255,200,130,0.3), rgba(255,200,130,0) 70%)', opacity: flare}} />
          <div style={{position: 'absolute', left: W - fx * 0.7 + W * 0.15 - 30, top: H - fy * 0.8 + 20, width: 60, height: 60, borderRadius: 30, background: 'radial-gradient(circle, rgba(150,180,255,0.14), rgba(150,180,255,0) 70%)', opacity: flare}} />
        </AbsoluteFill>
      ) : null}
      <AbsoluteFill style={{background: night ? 'radial-gradient(ellipse 75% 70% at 50% 46%, rgba(0,0,0,0) 56%, rgba(2,4,20,0.58) 100%)' : 'radial-gradient(ellipse 75% 70% at 50% 48%, rgba(0,0,0,0) 58%, rgba(8,4,26,0.5) 100%)'}} />
      <AbsoluteFill style={{overflow: 'hidden'}}>
        {[0, 1, 2].flatMap((ix) =>
          [0, 1, 2].map((iy) => (
            <Img key={`${ix}${iy}`} src={staticFile(`grain${frame % 4}.png`)} style={{position: 'absolute', left: ix * 960 - gx, top: iy * 540 - gy, width: 960, height: 540}} />
          )),
        )}
      </AbsoluteFill>
      {barH > 0.5 ? (
        <>
          <div style={{position: 'absolute', left: 0, top: 0, width: W, height: barH, background: '#05040C'}} />
          <div style={{position: 'absolute', left: 0, bottom: 0, width: W, height: barH, background: '#05040C'}} />
        </>
      ) : null}
      {fadeUp > 0.002 ? <AbsoluteFill style={{background: '#05040C', opacity: fadeUp}} /> : null}
    </AbsoluteFill>
  );
};
