export type Mat3 = number[][];
export type Pt = [number, number];
export type Rect = {x: number; y: number; w: number; h: number};

export type LegFrame = {
  up: number;
  low: number;
  hoof: number;
  stretch: number;
  hip: Pt;
  knee: Pt;
  fet: Pt;
  stance: boolean;
  lift: number;
};

export type MotionFrame = {
  body: Mat3;
  neck: number;
  head: number;
  blocks: number[];
  hair: number;
  haunch: number;
  pitch: number;
  bob: number;
  g: number;
  tail: number[];
  legs: Record<'LF' | 'RF' | 'LH' | 'RH', LegFrame>;
};

export type MotionData = {
  dt: number;
  duration: number;
  frames: MotionFrame[];
  footfalls: {t: number; leg: string; x: number; y: number; near: boolean; g: number}[];
};

export type HorseData = {
  pxu: number;
  ground: number;
  groundV: number;
  seat: Pt;
  seatClear: number;
  timeShift: number;
  frame: {x: number; y: number; rs: number; w: number; h: number};
  pieces: Record<string, {file: string; pivot: Pt; size: [number, number]}>;
  legs: Record<string, {near: boolean; front: boolean; root: Pt}>;
  tail: {axis: number; spineN: number; length: number; pivot: Pt; nseg: number};
  haunch: {pivot: Pt; roi: [number, number, number, number]; crease: [number, number][]; top: Pt; band: Pt};
  neck: {
    w: number;
    h: number;
    offset: Pt;
    pivot: Pt;
    headPivot: Pt;
    pivotFrame: Pt;
    headPivotFrame: Pt;
    bend: Pt;
    blocks: {outer: Pt[]; inner: Pt[]; pivot: Pt}[];
    colors: {ink: [number, number, number]; fill: [number, number, number]};
    shadow: {x: number; y: number; blur: number; alpha: number};
  };
  head: {w: number; h: number; offset: Pt; hairXY: Pt; hairPivot: Pt; earClip: Pt};
};

export type DuckData = {
  canvas: {w: number; h: number};
  layers: Record<string, {file: string; rect: Rect}>;
  eyes: Record<string, Record<string, {file: string; rect: Rect}>>;
  eyeMap: Record<string, string>;
  foot: Pt;
  sit: Pt;
  splitX: number;
  splitPad: number;
  sitSqueeze: number;
  u: number;
  kd: number;
  leanHead: number;
  eyeShift: [number, number, number];
  beakShift: [number, number, number];
  beakOpen: number;
  shoulder: [Pt, Pt];
  handR: number;
  handSpread: number;
  handA0: number;
  handGain: number;
  boxX: Pt;
  boxBottom: number;
  bootTuck: number;
  shaft: Record<string, [Pt, number]>;
  upperBeak: Pt[];
  lowerBeak: Pt[];
  tail: {pivot: Pt; axis: number; target: Pt; ts: number; length: number; links: number; cap: Pt};
};

export type MascotAssets = {
  images: Record<string, HTMLImageElement>;
};
