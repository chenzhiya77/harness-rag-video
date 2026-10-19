import React, {createContext, useContext} from 'react';
import {useCurrentFrame, useVideoConfig} from 'remotion';
import {camRoll, camShake, camVelX, camX, camY, camZ, FPS, H, realToStory, timeSpeed, W} from './timeline';
import {fbm1} from './math';

export type Cam = {x: number; y: number; z: number; roll: number; sx: number; sy: number; vx: number};
export type Story = {frame: number; tReal: number; T: number; speed: number; cam: Cam};

const Ctx = createContext<Story | null>(null);
export const useStory = () => {
  const s = useContext(Ctx);
  if (!s) throw new Error('StoryProvider missing');
  return s;
};

export const computeStory = (frame: number, fps: number): Story => {
  const tReal = frame / fps;
  const T = realToStory(tReal);
  // hand-held operator drift (very low frequency) + impact shakes
  const hx = fbm1(T * 0.35, 1) * 7;
  const hy = fbm1(T * 0.3, 2) * 4.5;
  const hr = fbm1(T * 0.22, 3) * 0.2;
  const sh = camShake(T);
  return {
    frame,
    tReal,
    T,
    speed: timeSpeed(tReal),
    cam: {x: camX(T) + hx, y: camY(T) + hy, z: camZ(T, tReal), roll: camRoll(T) + hr, sx: sh.x, sy: sh.y, vx: camVelX(T)},
  };
};

export const StoryProvider: React.FC<{children: React.ReactNode}> = ({children}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  return <Ctx.Provider value={computeStory(frame, fps)}>{children}</Ctx.Provider>;
};

/** render a subtree as if it were at another frame of the opening (e.g. the chapter-1 portal) */
export const StoryAt: React.FC<{frame: number; children: React.ReactNode}> = ({frame, children}) => (
  <Ctx.Provider value={computeStory(frame, FPS)}>{children}</Ctx.Provider>
);

/** multiplane projection: layer-local (screen px at rest camera) -> screen */
export const layerXform = (cam: Cam, z: number) => {
  if (!isFinite(z)) return {k: 1, tx: 0, ty: -cam.y * 0.03};
  const d = z - cam.z;
  return {k: z / d, tx: -cam.x / d, ty: -cam.y / d};
};
export const project = (cam: Cam, z: number, u: number, v: number) => {
  const {k, tx, ty} = layerXform(cam, z);
  return {x: W / 2 + (u - W / 2) * k + tx, y: H / 2 + (v - H / 2) * k + ty, k};
};

type LayerProps = {
  z: number;
  id: string;
  dof?: number; // depth-of-field blur (px)
  mblur?: boolean; // camera motion blur (horizontal)
  bounds?: [number, number, number, number];
  svg?: boolean;
  style?: React.CSSProperties;
  children: React.ReactNode;
};

/** One plane of the multiplane camera. Content is authored in layer-local coords. */
export const Layer: React.FC<LayerProps> = ({z, id, dof = 0, mblur = false, bounds = [-400, 2320, -300, 1400], svg = true, style, children}) => {
  const {cam} = useStory();
  const {k, tx, ty} = layerXform(cam, z);
  const d = isFinite(z) ? z - cam.z : 1e9;
  const pxPerFrame = Math.abs(cam.vx / d) / FPS;
  const mb = mblur ? Math.min(12, pxPerFrame * 0.22) : 0;
  const sx = Math.sqrt(dof * dof + mb * mb);
  const sy = dof;
  const [x0, x1, y0, y1] = bounds;
  const fid = `mb-${id}`;
  const blurOn = sx > 0.15 || sy > 0.15;
  // filter region = only the part of this plane the lens can currently see (+ kernel margin)
  const m = 3 * Math.max(sx, sy) + 24;
  const kk = Math.max(k, 1e-3);
  const vx0 = W / 2 + (-W / 2 - tx) / kk - m;
  const vx1 = W / 2 + (W / 2 - tx) / kk + m;
  const vy0 = H / 2 + (-H / 2 - ty) / kk - m;
  const vy1 = H / 2 + (H / 2 - ty) / kk + m;
  const fx0 = Math.max(x0 - m, vx0);
  const fx1 = Math.min(x1 + m, vx1);
  const fy0 = Math.max(y0 - m, vy0);
  const fy1 = Math.min(y1 + m, vy1);
  const filter = blurOn ? `url(#${fid})` : undefined;
  return (
    <div
      style={{
        position: 'absolute',
        left: 0,
        top: 0,
        width: W,
        height: H,
        transformOrigin: `${W / 2}px ${H / 2}px`,
        transform: `translate(${tx.toFixed(2)}px, ${ty.toFixed(2)}px) scale(${k.toFixed(5)})`,
        filter,
        ...style,
      }}
    >
      {blurOn ? (
        <svg width={0} height={0} style={{position: 'absolute'}}>
          <defs>
            <filter id={fid} filterUnits="userSpaceOnUse" x={fx0.toFixed(0)} y={fy0.toFixed(0)} width={Math.max(1, fx1 - fx0).toFixed(0)} height={Math.max(1, fy1 - fy0).toFixed(0)} colorInterpolationFilters="sRGB">
              <feGaussianBlur stdDeviation={`${sx.toFixed(2)} ${sy.toFixed(2)}`} />
            </filter>
          </defs>
        </svg>
      ) : null}
      {svg ? (
        <svg style={{position: 'absolute', left: x0, top: y0, overflow: 'visible'}} width={x1 - x0} height={y1 - y0} viewBox={`${x0} ${y0} ${x1 - x0} ${y1 - y0}`}>
          {children}
        </svg>
      ) : (
        children
      )}
    </div>
  );
};
