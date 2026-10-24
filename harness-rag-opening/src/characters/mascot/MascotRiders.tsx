import React from 'react';
import {duckPose} from '../duckMotion';
import {DuckMascot} from './DuckMascot';
import {HorseMascot} from './HorseMascot';

export const MascotRiders: React.FC<{T: number}> = ({T}) => {
  const p = duckPose(T);
  const split = T >= 4.83;
  const front = T >= 2.35;
  return (
    <foreignObject x={-1000} y={0} width={6500} height={1300} style={{overflow: 'visible'}}>
      <div style={{position: 'absolute', left: 1000, top: 0, width: 1, height: 1, overflow: 'visible'}}>
        {!front || split ? <DuckMascot p={p} T={T} part={split ? 'far' : 'all'} /> : null}
        <HorseMascot T={T} />
        {front && !split ? <DuckMascot p={p} T={T} /> : null}
        {split ? <DuckMascot p={p} T={T} part="near" /> : null}
      </div>
    </foreignObject>
  );
};
