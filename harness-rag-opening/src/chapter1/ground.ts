/**
 * Ground-plane projection shared by the land, the model and the overlays (pure — takes a camera, never imports it).
 * The World camera's content plane is depth D = 1 (row cards stand on it at GROUND_Y).
 * A ground point (X, D) is drawn with   k = 1 / (D − 1 + 1/z)   (dolly-consistent with the camera zoom z)
 *   x = 960 + (X − cx)·k        y = hy + Hc·k,   Hc = (gy − hy)/z
 * so it agrees with the World transform at D = 1 and recedes to the horizon hy as D → ∞.
 */
import {clamp, mixColor} from '../lib/math';
import {ROW_CARD} from './data';
import type {Cam} from './kit';

export const GROUND_Y = ROW_CARD.y + ROW_CARD.h / 2; // 1012 — the row cards stand on the sand
export const LAND_L = 1500; // world px per unit of depth

export type View = {cx: number; cy: number; z: number; hy: number; gy: number; Hc: number};
export const viewOf = (c: Cam): View => {
  const hy = clamp(560 + (540 - c.y) * 0.3, 470, 760);
  const gy = 540 + (GROUND_Y - c.y) * c.z;
  return {cx: c.x, cy: c.y, z: c.z, hy, gy, Hc: Math.max(20, gy - hy) / c.z};
};
export const kD = (v: View, D: number) => 1 / Math.max(0.02, D - 1 + 1 / v.z);
export const kP = (v: View, p: number) => kD(v, 1 / p);
export const sxOf = (v: View, X: number, k: number) => 960 + (X - v.cx) * k;
export const syOf = (v: View, k: number) => v.hy + v.Hc * k;
/** depth of the ground seen at screen row y (y > hy) */
export const depthAt = (v: View, y: number) => v.Hc / Math.max(0.01, y - v.hy) + 1 - 1 / v.z;
/** the ground point under screen (x, y) */
export const footAt = (v: View, x: number, y: number) => {
  const D = depthAt(v, y);
  const k = kD(v, D);
  return {D, k, X: v.cx + (x - 960) / k};
};
/** ground point → screen (k = scale of a world-sized object standing there) */
export const g2s = (v: View, X: number, D: number) => {
  const k = kD(v, D);
  return {x: sxOf(v, X, k), y: syOf(v, k), k};
};
/** ground ellipse half-height for a world radius R at depth D (foreshortening) */
export const gRy = (v: View, R: number, D: number) => {
  const k = kD(v, D);
  return (R / LAND_L) * v.Hc * k * k;
};
/** screen → World (D = 1 plane) coordinates */
export const s2w = (c: Cam, x: number, y: number) => ({x: c.x + (x - 960) / c.z, y: c.y + (y - 540) / c.z});
/** World (D = 1 plane) → screen */
export const w2s = (c: Cam, x: number, y: number) => ({x: 960 + (x - c.x) * c.z, y: 540 + (y - c.y) * c.z});

/** sand colour by depth (cooler / darker than the content) */
const GROUND_C: [number, string][] = [
  [0.45, '#100D30'],
  [0.85, '#151238'],
  [1.25, '#1A1641'],
  [1.9, '#1F1A4B'],
  [3.0, '#231E54'],
  [5.0, '#27215B'],
  [9.0, '#2B2462'],
  [22, '#302868'],
];
export const groundCol = (D: number) => {
  if (D <= GROUND_C[0][0]) return GROUND_C[0][1];
  for (let i = 0; i < GROUND_C.length - 1; i++) {
    const [d0, c0] = GROUND_C[i];
    const [d1, c1] = GROUND_C[i + 1];
    if (D <= d1) return mixColor(c0, c1, (Math.log(D) - Math.log(d0)) / (Math.log(d1) - Math.log(d0)));
  }
  return GROUND_C[GROUND_C.length - 1][1];
};
