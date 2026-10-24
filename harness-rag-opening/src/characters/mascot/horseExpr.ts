/**
 * Horse eye timing, ported from the retired vector horse (characters/horseRig.ts):
 * two blinks while the duck reads, wide eyes at the mount, then a happy ride.
 * Story seconds, same windows as the old expr.
 */
import {BEAT} from '../../lib/timeline';

export type HorseEye = 'normal' | 'surprised' | 'blink' | 'happy';

const BLINKS = [1.2, 3.55, 7.3];
const BLINK = 0.13;

const EYE_FILE: Record<HorseEye, string> = {
  normal: 'horse_head_eye.png',
  surprised: 'horse_head_eye_surprised.png',
  blink: 'horse_head_eye_blink.png',
  happy: 'horse_head_eye_happy.png',
};

export const horseEye = (T: number): HorseEye => {
  // Blink wins over happy so the 7.3 s blink is not overridden; the old vector expr lost it to happy.
  if (BLINKS.some((b) => T > b && T < b + BLINK)) return 'blink';
  if (T > BEAT.mount + 0.02 && T < BEAT.mount + 0.2) return 'surprised';
  if (T >= BEAT.mount + 0.2) return 'happy';
  return 'normal';
};

export const horseEyeFile = (T: number) => EYE_FILE[horseEye(T)];
