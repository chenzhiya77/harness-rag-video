import duckJson from '../../../public/mascot/duck.json';
import horseJson from '../../../public/mascot/horse.json';
import motionJson from '../../../public/mascot/motion.json';
import {DuckData, HorseData, MotionData} from './types';

export const HORSE = horseJson as unknown as HorseData;
export const DUCK = duckJson as unknown as DuckData;
export const MOTION = motionJson as MotionData;
