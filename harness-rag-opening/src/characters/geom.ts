export type P = {x: number; y: number};
/** tapered limb segment polygon */
export const seg = (x1: number, y1: number, x2: number, y2: number, w1: number, w2: number) => {
  const a = Math.atan2(y2 - y1, x2 - x1);
  const nx = -Math.sin(a);
  const ny = Math.cos(a);
  const f = (n: number) => n.toFixed(1);
  return `M ${f(x1 + (nx * w1) / 2)} ${f(y1 + (ny * w1) / 2)} L ${f(x2 + (nx * w2) / 2)} ${f(y2 + (ny * w2) / 2)} L ${f(x2 - (nx * w2) / 2)} ${f(y2 - (ny * w2) / 2)} L ${f(x1 - (nx * w1) / 2)} ${f(y1 - (ny * w1) / 2)} Z`;
};
/** smooth ribbon (tail, scarf, mane lock) from a centerline + widths, closed path with quadratic smoothing */
export const ribbon = (pts: P[], widths: number[]) => {
  const n = pts.length;
  const L: P[] = [];
  const R: P[] = [];
  for (let i = 0; i < n; i++) {
    const a = pts[Math.max(0, i - 1)];
    const b = pts[Math.min(n - 1, i + 1)];
    const ang = Math.atan2(b.y - a.y, b.x - a.x);
    const nx = -Math.sin(ang);
    const ny = Math.cos(ang);
    const w = widths[Math.min(widths.length - 1, i)] / 2;
    L.push({x: pts[i].x + nx * w, y: pts[i].y + ny * w});
    R.push({x: pts[i].x - nx * w, y: pts[i].y - ny * w});
  }
  const side = (arr: P[]) => {
    let d = '';
    for (let i = 1; i < arr.length - 1; i++) {
      const m = {x: (arr[i].x + arr[i + 1].x) / 2, y: (arr[i].y + arr[i + 1].y) / 2};
      d += ` Q ${arr[i].x.toFixed(1)} ${arr[i].y.toFixed(1)} ${m.x.toFixed(1)} ${m.y.toFixed(1)}`;
    }
    const last = arr[arr.length - 1];
    d += ` L ${last.x.toFixed(1)} ${last.y.toFixed(1)}`;
    return d;
  };
  const Rr = [...R].reverse();
  return `M ${L[0].x.toFixed(1)} ${L[0].y.toFixed(1)}${side(L)} L ${Rr[0].x.toFixed(1)} ${Rr[0].y.toFixed(1)}${side(Rr)} Z`;
};
/** chain of points from origin with cumulative angles (deg) */
export const chain = (o: P, angles: number[], segLen: number) => {
  const pts: P[] = [o];
  let p = o;
  for (const a of angles) {
    const r = (a * Math.PI) / 180;
    p = {x: p.x + Math.cos(r) * segLen, y: p.y + Math.sin(r) * segLen};
    pts.push(p);
  }
  return pts;
};
