export const clamp = (v: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const invLerp = (a: number, b: number, v: number) => (b === a ? 0 : clamp((v - a) / (b - a)));
export const remap = (v: number, a: number, b: number, c: number, d: number) => lerp(c, d, invLerp(a, b, v));
export const smoothstep = (a: number, b: number, v: number) => {
  const t = invLerp(a, b, v);
  return t * t * (3 - 2 * t);
};
export const smoother = (a: number, b: number, v: number) => {
  const t = invLerp(a, b, v);
  return t * t * t * (t * (t * 6 - 15) + 10);
};
export const easeOutCubic = (t: number) => 1 - Math.pow(1 - clamp(t), 3);
export const easeInCubic = (t: number) => Math.pow(clamp(t), 3);
export const easeInQuad = (t: number) => clamp(t) * clamp(t);
export const easeOutQuad = (t: number) => 1 - (1 - clamp(t)) * (1 - clamp(t));
export const easeOutQuint = (t: number) => 1 - Math.pow(1 - clamp(t), 5);
export const easeInOutCubic = (t: number) => {
  t = clamp(t);
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
};
export const easeInOutSine = (t: number) => -(Math.cos(Math.PI * clamp(t)) - 1) / 2;
export const easeOutBack = (t: number, s = 1.70158) => {
  const u = clamp(t) - 1;
  return u * u * ((s + 1) * u + s) + 1;
};
/** impulse response of a damped spring: starts at 0, rings and dies */
export const ring = (t: number, freq: number, decay: number) =>
  t <= 0 ? 0 : Math.exp(-decay * t) * Math.sin(2 * Math.PI * freq * t);
/** damped settle from 1 -> 0 with overshoot */
export const settle = (t: number, freq: number, decay: number) =>
  t <= 0 ? 1 : Math.exp(-decay * t) * Math.cos(2 * Math.PI * freq * t);
export const frac = (x: number) => x - Math.floor(x);
export const rad = (d: number) => (d * Math.PI) / 180;
export const deg = (r: number) => (r * 180) / Math.PI;

export type HKey = {t: number; v: number; d?: number};
/** cubic Hermite spline with explicit (or Catmull-Rom) tangents; holds before first key, extrapolates linearly after last */
export const hermite = (keys: HKey[], t: number): number => {
  const first = keys[0];
  const last = keys[keys.length - 1];
  if (t <= first.t) return first.v;
  if (t >= last.t) return last.v + (last.d ?? 0) * (t - last.t);
  let i = 0;
  while (i < keys.length - 2 && t > keys[i + 1].t) i++;
  const k0 = keys[i];
  const k1 = keys[i + 1];
  const h = k1.t - k0.t;
  const s = (t - k0.t) / h;
  const d0 = k0.d ?? (i > 0 ? (k1.v - keys[i - 1].v) / (k1.t - keys[i - 1].t) : (k1.v - k0.v) / h);
  const d1 = k1.d ?? (i + 2 < keys.length ? (keys[i + 2].v - k0.v) / (keys[i + 2].t - k0.t) : (k1.v - k0.v) / h);
  const s2 = s * s;
  const s3 = s2 * s;
  return (2 * s3 - 3 * s2 + 1) * k0.v + (s3 - 2 * s2 + s) * h * d0 + (-2 * s3 + 3 * s2) * k1.v + (s3 - s2) * h * d1;
};

/** cheap deterministic hash noise (value noise, smooth) for 1D */
const hash = (n: number) => {
  const s = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
  return s - Math.floor(s);
};
export const noise1 = (x: number, seed = 0) => {
  const i = Math.floor(x);
  const f = x - i;
  const u = f * f * (3 - 2 * f);
  return lerp(hash(i + seed * 17.13), hash(i + 1 + seed * 17.13), u) * 2 - 1;
};
export const fbm1 = (x: number, seed = 0, oct = 3) => {
  let a = 0.5;
  let sum = 0;
  let norm = 0;
  let fx = x;
  for (let o = 0; o < oct; o++) {
    sum += a * noise1(fx, seed + o * 3.7);
    norm += a;
    a *= 0.5;
    fx *= 2.03;
  }
  return sum / norm;
};
/** seeded PRNG */
export const rng = (seed: number) => {
  let s = Math.floor(seed * 9973) % 2147483647;
  if (s <= 0) s += 2147483646;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
};
export const mixColor = (a: string, b: string, t: number) => {
  const parse = (c: string) => {
    if (c[0] === '#') {
      const p = parseInt(c.slice(1), 16);
      return [(p >> 16) & 255, (p >> 8) & 255, p & 255];
    }
    const m = c.match(/[\d.]+/g) ?? ['0', '0', '0'];
    return [Number(m[0]), Number(m[1]), Number(m[2])];
  };
  const A = parse(a);
  const B = parse(b);
  const h = (i: number) => Math.round(lerp(A[i], B[i], clamp(t))).toString(16).padStart(2, '0');
  return `#${h(0)}${h(1)}${h(2)}`;
};
