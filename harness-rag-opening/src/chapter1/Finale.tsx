/**
 * S6 收尾 (screen part) — 把知识，安放到可以被找到的地方。
 *  星火: for every entity page a mote lifts off the sand and becomes the page in the night sky; sparks drift downwind
 *  沙脊 · 驼道: the near dune slides up into frame, the caravan walks the trail toward the cliff
 *  藏经洞: the 莫高窟 cliff (九层楼 in the middle) rises from behind the dunes, sand pouring off its rim;
 *         every page flies into a cave window and the windows light up, the hero page into the tower
 *  崖顶篝火: up on the rim, right of the tower, the camp where chapter 2 asks and answers (user · fire · duck, the horse
 *         with its lantern behind); when the pages are housed the last beacon's fire jumps over and lights it
 */
import React from 'react';
import {AbsoluteFill} from 'remotion';
import {clamp, easeInOutSine, easeOutCubic, frac, lerp, rng} from '../lib/math';
import {C, MONO, SERIF, eio, f1, seg} from './kit';
import {B, cam, LAST_RELAY} from './model';
import {CONST, CONST_TA, FLYERS, MOTE_LEAD, flyStart} from './Wiki';
import {WIKI_PAGE} from './data';
import {footAt, g2s, viewOf, w2s} from './ground';
import {CamelFig, Camelthorn, DriverFig, gust, swayAt} from './Life';
import {MARKS, markFlameAt} from './Land';
import {useCh1Part} from './layers';

const W = 1920;
const H = 1080;

// ---------------------------------------------------------------- 星火: page motes + ambient sparks
type PMote = {i: number; t0: number; ta: number; X: number; D: number; drift: number; wob: number};
const PAGE_MOTES: PMote[] = (() => {
  const r = rng(5353);
  const footY = WIKI_PAGE.y + WIKI_PAGE.h;
  return CONST.map((p, i) => {
    const ta = CONST_TA[i];
    const t0 = ta - MOTE_LEAD;
    const c = cam(t0);
    const v = viewOf(c);
    const tgt = w2s(c, p.x, p.y);
    const foot = w2s(c, 0, footY).y; // rise from the sand in front of the hero page's foot
    const sx = clamp(tgt.x + (r() - 0.5) * 360, 70, W - 70);
    const sy = lerp(Math.max(v.hy + 46, foot + 20), H - 24, 0.12 + 0.72 * r());
    const g = footAt(v, sx, sy);
    return {i, t0, ta, X: g.X, D: g.D, drift: 26 + 44 * r(), wob: r() * 6.28};
  });
})();
const moteAt = (m: PMote, t: number) => {
  const u = clamp((t - m.t0) / (m.ta - m.t0));
  const e = easeInOutSine(u);
  const c = cam(t);
  const o = g2s(viewOf(c), m.X, m.D);
  const p = w2s(c, CONST[m.i].x, CONST[m.i].y);
  return {
    x: lerp(o.x, p.x, e) - m.drift * Math.sin(Math.PI * u) * (0.7 + gust(t)),
    y: lerp(o.y, p.y, e) + 5 * Math.sin(u * 8 + m.wob) * (1 - u),
    o,
    u,
  };
};
const PageMotes: React.FC<{t: number}> = ({t}) => {
  const els: React.ReactNode[] = [];
  PAGE_MOTES.forEach((m, n) => {
    if (t < m.t0 || t > m.ta + 0.6) return;
    if (t <= m.ta) {
      const p = moteAt(m, t);
      const trail = [0.025, 0.05, 0.08].map((dt) => moteAt(m, Math.max(m.t0, t - dt)));
      const lift = 1 - seg(t, m.t0, m.t0 + 0.35); // the grain that lit up, on the sand
      els.push(
        <g key={n}>
          {lift > 0 ? <ellipse cx={f1(p.o.x)} cy={f1(p.o.y)} rx={f1(9 + 10 * (1 - lift))} ry={f1(3 + 3 * (1 - lift))} fill="url(#c1MoteGlowF)" opacity={(0.7 * lift).toFixed(3)} /> : null}
          <path d={`M ${f1(trail[2].x)} ${f1(trail[2].y)} L ${f1(trail[1].x)} ${f1(trail[1].y)} L ${f1(trail[0].x)} ${f1(trail[0].y)} L ${f1(p.x)} ${f1(p.y)}`} stroke="#FFD99A" strokeWidth={1.4} fill="none" strokeLinecap="round" opacity={(0.32 * seg(p.u, 0.02, 0.15)).toFixed(3)} />
          <circle cx={f1(p.x)} cy={f1(p.y)} r={9} fill="url(#c1MoteGlowF)" />
          <circle cx={f1(p.x)} cy={f1(p.y)} r={2.1} fill="#FFF4D6" />
        </g>,
      );
    } else {
      const a = seg(t, m.ta, m.ta + 0.6);
      const c = cam(t);
      const p = w2s(c, CONST[m.i].x, CONST[m.i].y);
      els.push(<circle key={n} cx={f1(p.x)} cy={f1(p.y)} r={f1(56 + 64 * easeOutCubic(a))} fill="none" stroke="#FFE2A6" strokeWidth={f1(1.6 * (1 - a) + 0.3)} opacity={(0.32 * (1 - a)).toFixed(3)} />);
    }
  });
  return <g>{els}</g>;
};
type AMote = {t0: number; life: number; X: number; D: number; rise: number; drift: number; s: number; wob: number};
const AMB: AMote[] = (() => {
  const r = rng(6161);
  return Array.from({length: 64}, () => {
    const t0 = lerp(57.9, 61.0, r());
    const life = 1.3 + r() * 1.2;
    const v = viewOf(cam(t0));
    const sx = lerp(40, W - 40, r());
    const sy = lerp(v.hy + 18, H - 10, Math.pow(r(), 1.5));
    const g = footAt(v, sx, sy);
    return {t0, life, X: g.X, D: g.D, rise: 90 + 150 * r(), drift: 50 + 110 * r(), s: 0.55 + 0.6 * r(), wob: r() * 6.28};
  });
})();
const AmbientMotes: React.FC<{t: number}> = ({t}) => {
  const v = viewOf(cam(t));
  return (
    <g>
      {AMB.map((m, n) => {
        const u = (t - m.t0) / m.life;
        if (u <= 0 || u >= 1) return null;
        const o = g2s(v, m.X, m.D);
        const k = clamp(o.k * 2, 0.3, 1);
        const x = o.x - m.drift * u * k * (0.6 + gust(t)) + 4 * Math.sin(u * 7 + m.wob);
        const y = o.y - m.rise * easeOutCubic(u) * k;
        const a = Math.sin(Math.PI * u) * 0.6 * m.s;
        return (
          <g key={n} opacity={a.toFixed(3)}>
            <circle cx={f1(x)} cy={f1(y)} r={f1(6 * m.s)} fill="url(#c1MoteGlowF)" />
            <circle cx={f1(x)} cy={f1(y)} r={f1(1.3 * m.s)} fill="#FFEFC8" />
          </g>
        );
      })}
    </g>
  );
};

// ---------------------------------------------------------------- 藏经洞: the 莫高窟 cliff
const CL = {x0: 260, x1: 1660, base: 960};
const cliffTop = (x: number) => 628 + 14 * Math.sin(x * 0.0051 + 0.7) + 7 * Math.sin(x * 0.019 + 2) + 3 * Math.sin(x * 0.07);
const TOWER = {x: 985, base: 930, top: 606};
const CLIFF_D = (() => {
  const pts: string[] = [];
  for (let x = CL.x0; x <= CL.x1; x += 20) pts.push(`L ${f1(x)} ${f1(cliffTop(x))}`);
  const a = cliffTop(CL.x0);
  const b = cliffTop(CL.x1);
  return `M 140 ${CL.base} L 150 905 Q 214 ${f1(a + 44)} ${CL.x0} ${f1(a)} ${pts.join(' ')} Q ${CL.x1 + 70} ${f1(b + 46)} 1790 905 L 1800 ${CL.base} Z`;
})();
/** sand banked against both ends of the face (talus) */
const TALUS = [
  `M 100 ${CL.base} L 132 914 Q 190 ${f1(cliffTop(CL.x0) + 92)} 268 ${f1(cliffTop(268) + 104)} Q 330 ${f1(cliffTop(330) + 128)} 372 ${f1(cliffTop(372) + 176)} Q 420 ${f1(cliffTop(420) + 240)} 500 ${CL.base} Z`,
  `M 1840 ${CL.base} L 1808 914 Q 1744 ${f1(cliffTop(CL.x1) + 90)} 1656 ${f1(cliffTop(1656) + 100)} Q 1590 ${f1(cliffTop(1590) + 124)} 1548 ${f1(cliffTop(1548) + 172)} Q 1500 ${f1(cliffTop(1500) + 236)} 1420 ${CL.base} Z`,
];
const GULLIES = (() => {
  const r = rng(717);
  const out: string[] = [];
  for (let i = 0; i < 26; i++) {
    const x = lerp(CL.x0 + 30, CL.x1 - 30, (i + r() * 0.8) / 26);
    if (Math.abs(x - TOWER.x) < 70) continue;
    const y0 = cliffTop(x) + 2;
    const L = 40 + r() * 130;
    out.push(`M ${f1(x)} ${f1(y0)} Q ${f1(x + (r() - 0.5) * 10)} ${f1(y0 + L * 0.5)} ${f1(x + (r() - 0.5) * 8)} ${f1(y0 + L)}`);
  }
  return out.join(' ');
})();
const STRATA = [662, 712, 784, 852].map((y, i) => {
  const pts: string[] = [];
  for (let x = CL.x0 + 10; x <= CL.x1 - 10; x += 40) pts.push(`${f1(x)} ${f1(y + 3 * Math.sin(x * 0.011 + i * 1.7) + 2 * Math.sin(x * 0.037 + i))}`);
  return `M ${pts.join(' L ')}`;
});
type Win = {x: number; y: number; w: number; h: number; row: number};
const ROWS = [
  {y: 686, n: 9, x0: 420, x1: 1520},
  {y: 754, n: 10, x0: 330, x1: 1600},
  {y: 822, n: 10, x0: 300, x1: 1640},
];
/** [0] = the 九层楼 door (the hero page), then 29 cave windows */
export const WINDOWS: Win[] = (() => {
  const r = rng(808);
  const out: Win[] = [{x: TOWER.x, y: 772, w: 16, h: 22, row: -1}];
  ROWS.forEach((row, ri) => {
    // n windows spread over the face on both sides of the tower (never in front of it)
    const segs = [
      [row.x0, TOWER.x - 96],
      [TOWER.x + 96, row.x1],
    ];
    const len = segs.map(([a, b]) => b - a);
    const nL = Math.round((row.n * len[0]) / (len[0] + len[1]));
    [nL, row.n - nL].forEach((n, si) => {
      const [a, b] = segs[si];
      for (let i = 0; i < n; i++) {
        const x = lerp(a, b, (i + 0.5) / n) + (r() - 0.5) * Math.min(36, ((b - a) / n) * 0.4);
        const w = 18 + r() * 6;
        out.push({x, y: ROWS[ri].y + (r() - 0.5) * 8, w, h: w * 1.3 + r() * 3, row: ri});
      }
    });
  });
  return out;
})();
/** small dark caves between the big ones (the honeycomb) */
export const MINOR = (() => {
  const r = rng(909);
  const out: {x: number; y: number; w: number; h: number}[] = [];
  let guard = 0;
  while (out.length < 46 && guard++ < 4000) {
    const x = lerp(CL.x0 + 40, CL.x1 - 40, r());
    const y = lerp(664, 860, r());
    if (y < cliffTop(x) + 16) continue;
    if (Math.abs(x - TOWER.x) < 80) continue;
    if (x < 470 && y > 760 + (x - 300) * 0.3) continue;
    if (x > 1450 && y > 760 + (1630 - x) * 0.3) continue;
    if (WINDOWS.some((w) => Math.abs(w.x - x) < 30 && Math.abs(w.y - y) < 30)) continue;
    if (out.some((o) => Math.abs(o.x - x) < 22 && Math.abs(o.y - y) < 20)) continue;
    const w = 7 + r() * 6;
    out.push({x, y, w, h: w * 1.25 + r() * 2});
  }
  return out;
})();
const arch = (x: number, y: number, w: number, h: number) => {
  const r = w / 2;
  return `M ${f1(x - r)} ${f1(y + h / 2)} L ${f1(x - r)} ${f1(y - h / 2 + r)} A ${f1(r)} ${f1(r)} 0 0 1 ${f1(x + r)} ${f1(y - h / 2 + r)} L ${f1(x + r)} ${f1(y + h / 2)} Z`;
};
/** 栈道: the plank walkways along each row + a few stairs between them */
const WALKS = (() => {
  const out: string[] = [];
  ROWS.forEach((row, ri) => {
    const ws = WINDOWS.filter((w) => w.row === ri);
    const y = row.y + 17;
    const left = ws.filter((w) => w.x < TOWER.x).map((w) => w.x);
    const right = ws.filter((w) => w.x > TOWER.x).map((w) => w.x);
    if (left.length) out.push(`M ${f1(Math.min(...left) - 26)} ${f1(y)} L ${TOWER.x - 44} ${f1(y)}`);
    if (right.length) out.push(`M ${TOWER.x + 44} ${f1(y)} L ${f1(Math.max(...right) + 26)} ${f1(y)}`);
  });
  [[560, 0], [1290, 0], [430, 1], [1450, 1], [760, 1]].forEach(([x, ri]) => {
    const y0 = ROWS[ri].y + 17;
    const y1 = ROWS[ri + 1].y + 17;
    out.push(`M ${x} ${f1(y0)} L ${x + 34} ${f1(y1)}`);
  });
  return out.join(' ');
})();
const POSTS = (() => {
  const out: string[] = [];
  ROWS.forEach((row) => {
    const y = row.y + 17;
    for (let x = row.x0 - 10; x <= row.x1 + 10; x += 46) {
      if (Math.abs(x - TOWER.x) < 50) continue;
      out.push(`M ${x} ${f1(y)} L ${x - 3} ${f1(y + 9)}`);
    }
  });
  return out.join(' ');
})();
/** 九层楼 — tiers from the base up; each: body (w, y0 → y1) + an eave with upturned tips */
const TIERS = [
  {w: 80, y0: 930, y1: 872},
  {w: 74, y0: 872, y1: 828},
  {w: 68, y0: 828, y1: 790},
  {w: 62, y0: 790, y1: 756},
  {w: 56, y0: 756, y1: 726},
  {w: 50, y0: 726, y1: 700},
  {w: 44, y0: 700, y1: 676},
];
const eave = (cx: number, y: number, w: number) => {
  const hw = w / 2 + 12;
  return `M ${f1(cx - hw - 4)} ${f1(y - 5)} Q ${f1(cx - hw + 6)} ${f1(y - 1)} ${f1(cx - w * 0.3)} ${f1(y - 7)} L ${f1(cx + w * 0.3)} ${f1(y - 7)} Q ${f1(cx + hw - 6)} ${f1(y - 1)} ${f1(cx + hw + 4)} ${f1(y - 5)} L ${f1(cx + hw - 2)} ${f1(y + 1)} L ${f1(cx - hw + 2)} ${f1(y + 1)} Z`;
};
const Tower: React.FC<{lit: number}> = ({lit}) => {
  const cx = TOWER.x;
  const roofY = TIERS[TIERS.length - 1].y1;
  return (
    <g>
      {TIERS.map((tr, i) => (
        <g key={i}>
          <rect x={f1(cx - tr.w / 2)} y={f1(tr.y1)} width={tr.w} height={f1(tr.y0 - tr.y1)} fill="#191449" />
          <rect x={f1(cx + tr.w / 2 - tr.w * 0.28)} y={f1(tr.y1)} width={f1(tr.w * 0.28)} height={f1(tr.y0 - tr.y1)} fill="#2A2366" opacity={0.55} />
          {[-1, 0, 1].map((j) => {
            const dw = Math.max(5, tr.w * 0.1);
            const dh = Math.min(14, (tr.y0 - tr.y1) * 0.42);
            const x = cx + j * tr.w * 0.27;
            const y = tr.y1 + (tr.y0 - tr.y1) * 0.58;
            const l = clamp(lit * 3 - (TIERS.length - 1 - i) * 0.12 - Math.abs(j) * 0.2);
            return (
              <g key={j}>
                <rect x={f1(x - dw / 2)} y={f1(y - dh / 2)} width={f1(dw)} height={f1(dh)} fill="#07051A" />
                {l > 0 ? <rect x={f1(x - dw / 2 + 1)} y={f1(y - dh / 2 + 1)} width={f1(dw - 2)} height={f1(dh - 2)} fill="url(#c1WinFill)" opacity={l.toFixed(3)} /> : null}
              </g>
            );
          })}
        </g>
      ))}
      {TIERS.map((tr, i) => (
        <g key={`e${i}`}>
          <path d={eave(cx, tr.y1, tr.w)} fill="#0D0A29" />
          <path d={`M ${f1(cx + tr.w * 0.3)} ${f1(tr.y1 - 7)} Q ${f1(cx + tr.w / 2 + 6)} ${f1(tr.y1 - 1)} ${f1(cx + tr.w / 2 + 16)} ${f1(tr.y1 - 5)}`} stroke="#7A71D6" strokeWidth={1.1} fill="none" opacity={0.75} />
        </g>
      ))}
      <path d={`M ${f1(cx - 30)} ${f1(roofY - 2)} Q ${f1(cx - 12)} ${f1(roofY - 8)} ${cx} ${f1(roofY - 24)} Q ${f1(cx + 12)} ${f1(roofY - 8)} ${f1(cx + 30)} ${f1(roofY - 2)} Z`} fill="#0D0A29" />
      <path d={`M ${cx} ${f1(roofY - 24)} Q ${f1(cx + 12)} ${f1(roofY - 8)} ${f1(cx + 30)} ${f1(roofY - 2)}`} stroke="#7A71D6" strokeWidth={1.1} fill="none" opacity={0.8} />
      <path d={`M ${cx} ${f1(roofY - 24)} L ${cx} ${f1(roofY - 34)}`} stroke="#0D0A29" strokeWidth={2.2} />
      {lit > 0 ? <ellipse cx={cx} cy={790} rx={90} ry={150} fill="url(#c1WinGlow)" opacity={(0.55 * lit).toFixed(3)} /> : null}
    </g>
  );
};
/** chapter 2 opens and closes on this frame: its bookend can swap the closing title (undefined = chapter 1's, null = none) */
export type FinaleTitleText = {main: string; sub: string} | null | undefined;
export const FinaleTitle = React.createContext<FinaleTitleText>(undefined);
const CH1_TITLE = {main: '把知识，安放到可以被找到的地方。', sub: 'CHAPTER 01 · 入库流程'};
/** sand pouring off the rim while the cliff rises */
const CASCADES = [330, 455, 610, 740, 870, 1110, 1240, 1390, 1530, 1610].map((x, i) => ({x, w: 5 + ((i * 37) % 9), L: 50 + ((i * 53) % 70), d: ((i * 29) % 11) - 5}));

// ---------------------------------------------------------------- 崖顶篝火: the campfire on the cliff top
/** the rim as drawn (CLIFF_D samples cliffTop every 20 px) */
const rimY = (x: number) => {
  const u = (x - CL.x0) / 20;
  const i = Math.floor(u);
  return lerp(cliffTop(CL.x0 + i * 20), cliffTop(CL.x0 + (i + 1) * 20), u - i);
};
/** right of 九层楼, in a dip of the rim between the tower's glow and the first window (~9 px per metre) */
/** over-the-shoulder layout (Ch2 §6.5, round 24): the user's back at the rim right of the fire, the duck left of it facing out,
 *  the horse side-on behind the duck with its head to the right (toward the fire) — same left / right as the Ch2 campfire frames */
export const CAMP = {x: 1092, y: rimY(1092) + 0.9, user: 1101, duck: 1085, horse: 1075};
const SIL = '#0B0926';
const FIRE_RIM = '#FFB066';
const DUCK_LIT = '#E9A54C';
const HAT = '#140E22';
const campFlicker = (t: number) => 0.86 + 0.14 * Math.sin(t * 10.7 + 0.6) * Math.sin(t * 6.1 + 2.3);
const CAMP_SPARKS = (() => {
  const r = rng(64);
  return Array.from({length: 8}, () => ({p: r(), sp: 0.6 + r() * 0.5, dx: (r() - 0.5) * 3, h: 14 + r() * 18}));
})();
const CAMP_TONGUES = [
  {dx: -1.3, h: 4.6, w: 1.5, sp: 9.1, c: '#FF7A32'},
  {dx: 1.2, h: 5.2, w: 1.6, sp: 11.3, c: '#FF8A3A'},
  {dx: 0, h: 6.8, w: 1.9, sp: 13.7, c: '#FFB24E'},
  {dx: -0.2, h: 4.2, w: 1.1, sp: 17.9, c: '#FFE6A8'},
];
const CliffCamp: React.FC<{t: number}> = ({t}) => {
  const ign = LAST_RELAY.b;
  const g = easeOutCubic(seg(t, ign, ign + 0.5));
  const flare = t >= ign ? Math.exp(-(t - ign) * 3) * clamp((t - ign) / 0.08) : 0;
  const f = campFlicker(t);
  const lit = g * f;
  const {x: fx, y: fy} = CAMP;
  const base = (x: number, back = 0) => `translate(${f1(x)} ${f1(rimY(x) + 0.9 - back)})`;
  const lan = 0.8 + 0.2 * Math.sin(t * 7.3 + 1.1) * Math.sin(t * 4.1);
  // firelight along the rim
  const rim: string[] = [];
  for (let x = fx - 40; x <= fx + 40; x += 4) rim.push(`${f1(x)} ${f1(rimY(x))}`);
  // smoke thread, leaning downwind (left) like the beacons' smoke
  const smoke: {x: number; y: number; u: number}[] = [];
  for (let i = 0; i <= 10; i++) {
    const u = i / 10;
    smoke.push({x: fx - 0.5 - 26 * u * u - 2.5 * Math.sin(t * 0.9 + u * 5) * u, y: fy - 7 - 44 * u + 5 * u * u, u});
  }
  return (
    <g>
      <defs>
        <radialGradient id="c1CampGlow">
          <stop offset={0} stopColor="#FFC774" stopOpacity={0.62} />
          <stop offset={0.35} stopColor="#FF9A48" stopOpacity={0.24} />
          <stop offset={1} stopColor="#FF7A30" stopOpacity={0} />
        </radialGradient>
        <radialGradient id="c1CampCore">
          <stop offset={0} stopColor="#FFF3C8" stopOpacity={0.95} />
          <stop offset={0.4} stopColor="#FFB45A" stopOpacity={0.5} />
          <stop offset={1} stopColor="#FF8A3A" stopOpacity={0} />
        </radialGradient>
        <linearGradient id="c1CampRim" x1={fx - 40} y1={0} x2={fx + 40} y2={0} gradientUnits="userSpaceOnUse">
          <stop offset={0} stopColor={FIRE_RIM} stopOpacity={0} />
          <stop offset={0.5} stopColor="#FFC27A" stopOpacity={1} />
          <stop offset={1} stopColor={FIRE_RIM} stopOpacity={0} />
        </linearGradient>
      </defs>
      {lit > 0.004 ? <ellipse cx={fx} cy={f1(fy - 6)} rx={70} ry={32} fill="url(#c1CampGlow)" opacity={lit.toFixed(3)} /> : null}
      {flare > 0.01 ? <circle cx={fx} cy={f1(fy - 4)} r={f1(30 + 40 * flare)} fill="url(#c1CampCore)" opacity={(0.6 * flare).toFixed(3)} /> : null}
      {lit > 0.004 ? (
        <g opacity={g.toFixed(3)}>
          <path d={smoke.map((p, i) => `${i ? 'L' : 'M'} ${f1(p.x)} ${f1(p.y)}`).join(' ')} stroke="#A9B5DA" strokeWidth={1.6} fill="none" strokeLinecap="round" opacity={0.1} />
          {smoke.slice(1).map((p, i) => (
            <circle key={i} cx={f1(p.x + 1.5 * Math.sin(t * 1.3 + i))} cy={f1(p.y)} r={f1(1.2 + 4 * p.u)} fill="#AEB9DC" opacity={(0.14 * (1 - p.u) * (1 - p.u) + 0.025).toFixed(3)} />
          ))}
        </g>
      ) : null}
      {/* the horse, side-on behind the duck (blocky, head to the right, toward the fire), its lantern hung at the front of the saddle */}
      <g transform={base(CAMP.horse, 1.6)}>
        <g transform="scale(-1 1)">
        <path d="M -5.6 -6.4 L -5.6 0 M -4 -6.4 L -4.1 0 M 3.8 -6.4 L 3.8 0 M 5.4 -6.4 L 5.5 0" stroke={SIL} strokeWidth={1.2} />
        <rect x={-6.6} y={-12} width={13.4} height={5.9} rx={0.6} fill={SIL} />
        <path d="M -6.6 -11.6 L -8.4 -16.4 L -5.4 -17.2 L -3.8 -11.6 Z" fill={SIL} />
        <path d="M -5.6 -18.6 L -12.2 -16.9 L -12.6 -14.7 L -7.8 -14 Z" fill={SIL} />
        <path d="M -6.4 -18.4 L -6.6 -19.8 L -5.6 -19.9 L -5.5 -18.6 Z" fill={SIL} />
        <path d="M 6.8 -11.7 L 8.3 -11.2 L 8.5 -6.9 L 7.3 -6.7 Z" fill={SIL} />
        {lit > 0.004 ? (
          <g stroke={FIRE_RIM} strokeWidth={0.75} fill="none" strokeLinecap="round" opacity={(0.5 * lit).toFixed(3)}>
            <path d="M -12.5 -14.8 L -7.8 -14.1 L -6.6 -11.6 L -6.6 -6.4" />
            <path d="M -5.6 -6 L -5.6 -0.4" />
          </g>
        ) : null}
        </g>
        <circle cx={1.2} cy={-8.8} r={4} fill="url(#c1CampCore)" opacity={(0.4 * lan).toFixed(3)} />
        <rect x={0.5} y={-9.9} width={1.4} height={2.1} rx={0.4} fill="#FFE2A0" opacity={(0.85 * lan).toFixed(3)} />
      </g>
      {/* the duck, sitting across the fire and facing out (lit from the fire on its right), cowboy hat on */}
      <g transform={base(CAMP.duck, 0.8)}>
        <rect x={-2.2} y={-5} width={4.4} height={5} rx={0.5} fill={SIL} />
        {lit > 0.004 ? (
          <g opacity={lit.toFixed(3)}>
            <rect x={-2.2} y={-5} width={4.4} height={5} rx={0.5} fill={DUCK_LIT} opacity={0.6} />
            <rect x={-0.9} y={-3.2} width={1.8} height={0.7} rx={0.3} fill="#FF8A3A" opacity={0.8} />
            <path d="M 2.2 -4.6 L 2.2 -0.3" stroke="#FFD27A" strokeWidth={0.6} opacity={0.7} />
          </g>
        ) : null}
        <path d="M -3.5 -5.1 Q 0 -4.3 3.5 -5.1 L 3.1 -5.8 Q 0 -5.2 -3.1 -5.8 Z" fill={HAT} />
        <path d="M -1.6 -5.6 L -1.4 -7.3 Q 0 -7.9 1.4 -7.3 L 1.6 -5.6 Z" fill={HAT} />
        {lit > 0.004 ? <path d="M 3.4 -5.15 Q 1.8 -4.75 0 -4.65" stroke={FIRE_RIM} strokeWidth={0.5} fill="none" opacity={(0.6 * lit).toFixed(3)} /> : null}
      </g>
      {/* the user, seen from behind: sitting on the rim right of the fire (hooded box head, square shoulders; rim light on the left) */}
      <g transform={`${base(CAMP.user)} scale(-1 1)`}>
        <path d="M -3 0 L -2.8 -4.4 Q -2.7 -5.3 -1.8 -5.4 L 1.8 -5.4 Q 2.7 -5.3 2.8 -4.4 L 3 0 Z" fill={SIL} />
        <rect x={-1.6} y={-8.5} width={3.2} height={3.4} rx={1} fill={SIL} />
        {lit > 0.004 ? (
          <g stroke={FIRE_RIM} strokeWidth={0.7} fill="none" opacity={(0.75 * lit).toFixed(3)}>
            <path d="M 1.8 -5.4 Q 2.7 -5.3 2.8 -4.4 L 3 0" />
            <path d="M 0.5 -8.5 Q 1.6 -8.5 1.6 -7.4 L 1.6 -5.6" />
          </g>
        ) : null}
      </g>
      {/* the fire */}
      <g transform={base(fx)}>
        <path d="M -3 0.3 L 3 -0.7 M -2.6 -0.8 L 3 0.4" stroke="#2A1A1C" strokeWidth={1.1} strokeLinecap="round" />
        {lit > 0.004
          ? CAMP_TONGUES.map((k, i) => {
              const h = 1.25 * k.h * g * (0.72 + 0.4 * (0.5 + 0.5 * Math.sin(t * k.sp + i * 2.1)) * f);
              const lean = -0.9 - 0.7 * Math.sin(t * (k.sp * 0.6) + i);
              return <path key={i} d={`M ${f1(k.dx - k.w)} 0 C ${f1(k.dx - k.w)} ${f1(-h * 0.45)} ${f1(k.dx + lean * 0.4)} ${f1(-h * 0.7)} ${f1(k.dx + lean)} ${f1(-h)} C ${f1(k.dx + lean * 0.3 + k.w * 0.4)} ${f1(-h * 0.62)} ${f1(k.dx + k.w)} ${f1(-h * 0.38)} ${f1(k.dx + k.w)} 0 Z`} fill={k.c} opacity={0.92} />;
            })
          : null}
      </g>
      {lit > 0.004 ? <circle cx={fx} cy={f1(fy - 4)} r={18} fill="url(#c1CampCore)" opacity={(0.8 * lit).toFixed(3)} /> : null}
      {lit > 0.004 ? <path d={`M ${rim.join(' L ')}`} stroke="url(#c1CampRim)" strokeWidth={1.3} fill="none" opacity={(0.7 * lit).toFixed(3)} /> : null}
      {lit > 0.004
        ? CAMP_SPARKS.map((s, i) => {
            const ph = frac(t * s.sp + s.p);
            const o = Math.sin(Math.PI * ph) * (1 - ph * 0.5) * g;
            return <circle key={i} cx={f1(fx + s.dx - 10 * ph * ph)} cy={f1(fy - 4 - s.h * ph)} r={(0.75 - 0.3 * ph).toFixed(2)} fill="#FFC86E" opacity={clamp(o * 0.9).toFixed(3)} />;
          })
        : null}
    </g>
  );
};
/** the last relay: ⑥'s fire flies forward off the skyline and drops onto the cliff-top camp */
const LastRelay: React.FC<{t: number}> = ({t}) => {
  const {a, b} = LAST_RELAY;
  if (t < a || t > b + 0.3) return null;
  const A = markFlameAt(t, MARKS.length - 1);
  const Z = {x: CAMP.x, y: CAMP.y - 4};
  const dist = Math.hypot(Z.x - A.x, Z.y - A.y);
  // a high arc: clear of ④ / ⑤ on the skyline, then a steep drop onto the camp
  const ctl = {x: (A.x + Z.x) / 2 - 20, y: Math.min(A.y, Z.y) - (26 + 0.45 * dist)};
  const P = (u: number) => ({x: (1 - u) * (1 - u) * A.x + 2 * (1 - u) * u * ctl.x + u * u * Z.x, y: (1 - u) * (1 - u) * A.y + 2 * (1 - u) * u * ctl.y + u * u * Z.y});
  const u = easeInOutSine(seg(t, a, b));
  const fade = 1 - seg(t, b, b + 0.3);
  const head = P(u);
  const trail: React.ReactNode[] = [];
  const N = 16;
  for (let q = 0; q < N; q++) {
    const qa = Math.max(0, u - 0.34 * (1 - q / N));
    const qb = Math.max(0, u - 0.34 * (1 - (q + 1) / N));
    if (qb <= qa) continue;
    const pa = P(qa);
    const pb = P(qb);
    trail.push(<line key={q} x1={f1(pa.x)} y1={f1(pa.y)} x2={f1(pb.x)} y2={f1(pb.y)} stroke="#FFC77A" strokeWidth={(0.6 + 2.2 * (q / N)).toFixed(2)} strokeLinecap="round" opacity={(0.75 * (q / N) * fade).toFixed(3)} />);
  }
  // it comes nearer, so the head grows a little on the way
  return (
    <g>
      {trail}
      <circle cx={f1(head.x)} cy={f1(head.y)} r={f1(lerp(18, 26, u))} fill="url(#c1RelayG)" opacity={(0.95 * fade).toFixed(3)} />
      <circle cx={f1(head.x)} cy={f1(head.y)} r={f1(lerp(2.6, 3.4, u))} fill="#FFF1C8" opacity={fade.toFixed(3)} />
    </g>
  );
};

// ---------------------------------------------------------------- 沙脊 · 驼道: the near dune, the trail, the caravan
const RIDGE_Y = (x: number) => 900 + 0.000052 * (x - 1000) ** 2 + 6 * Math.sin(x / 140 + 1);
const RIDGE_D = (() => {
  const pts: string[] = [];
  for (let x = -20; x <= W + 20; x += 20) pts.push(`L ${f1(x)} ${f1(RIDGE_Y(x))}`);
  return `M -20 ${H + 300} ${pts.join(' ')} L ${W + 20} ${H + 300} Z`;
})();
const RIDGE_LINE = (() => {
  const pts: string[] = [];
  for (let x = -20; x <= W + 20; x += 20) pts.push(`${f1(x)} ${f1(RIDGE_Y(x))}`);
  return `M ${pts.join(' L ')}`;
})();
const RIPPLES = [0, 1, 2, 3, 4, 5].map((i) => {
  const dy = 22 + i * 26 + i * i * 3;
  const pts: string[] = [];
  const xa = 40 + ((i * 337) % 500);
  const xb = xa + 520 + ((i * 211) % 600);
  for (let x = xa; x <= xb; x += 24) pts.push(`${f1(x)} ${f1(RIDGE_Y(x) + dy + 4 * Math.sin(x * 0.02 + i))}`);
  return `M ${pts.join(' L ')}`;
});
const P0 = {x: 590, y: 1095};
const P1 = {x: 760, y: 960};
const P2 = {x: 985, y: RIDGE_Y(985) + 3};
const bez = (u: number) => ({
  x: (1 - u) * (1 - u) * P0.x + 2 * (1 - u) * u * P1.x + u * u * P2.x,
  y: (1 - u) * (1 - u) * P0.y + 2 * (1 - u) * u * P1.y + u * u * P2.y,
});
const PATH_LUT = (() => {
  const N = 240;
  const pts = [{...bez(0), s: 0}];
  for (let i = 1; i <= N; i++) {
    const p = bez(i / N);
    const q = pts[i - 1];
    pts.push({...p, s: q.s + Math.hypot(p.x - q.x, p.y - q.y)});
  }
  return pts;
})();
const PATH_L = PATH_LUT[PATH_LUT.length - 1].s;
const pathAt = (s: number) => {
  const ss = clamp(s, 0, PATH_L);
  let i = 1;
  while (i < PATH_LUT.length - 1 && PATH_LUT[i].s < ss) i++;
  const a = PATH_LUT[i - 1];
  const b = PATH_LUT[i];
  const f = (ss - a.s) / Math.max(1e-6, b.s - a.s);
  const n = {x: -(b.y - a.y), y: b.x - a.x};
  const nl = Math.hypot(n.x, n.y) || 1;
  return {x: lerp(a.x, b.x, f), y: lerp(a.y, b.y, f), nx: n.x / nl, ny: n.y / nl, u: ss / PATH_L};
};
const pathW = (u: number) => lerp(64, 12, Math.pow(u, 0.8));
const TRAIL = (() => {
  const L: string[] = [];
  const R: string[] = [];
  for (let i = 0; i <= 60; i++) {
    const p = pathAt((i / 60) * PATH_L);
    const w = pathW(p.u) / 2;
    L.push(`${f1(p.x + p.nx * w)} ${f1(p.y + p.ny * w)}`);
    R.unshift(`${f1(p.x - p.nx * w)} ${f1(p.y - p.ny * w)}`);
  }
  return `M ${L.join(' L ')} L ${R.join(' L ')} Z`;
})();
const PRINTS = (() => {
  const out: {x: number; y: number; rx: number}[] = [];
  let s = 0;
  let i = 0;
  while (s < PATH_L - 6) {
    const p = pathAt(s);
    const w = pathW(p.u);
    for (const side of [-1, 1]) {
      const off = side * w * 0.2 + (i % 2 ? 1 : -1) * w * 0.05;
      out.push({x: p.x + p.nx * off, y: p.y + p.ny * off, rx: 0.5 + w * 0.045});
    }
    s += 4 + w * 0.17;
    i++;
  }
  return out;
})();
const CAR = {lead: 0.62, v: 15, t0: 59.2, gapD: 56, gap: 74, n: 6};
const Caravan: React.FC<{t: number}> = ({t}) => {
  const sc = (u: number) => lerp(0.7, 0.42, u);
  const items: {x: number; y: number; s: number; i: number; arc: number}[] = [];
  let arc = CAR.lead * PATH_L + CAR.v * (t - CAR.t0);
  for (let i = 0; i <= CAR.n; i++) {
    const p = pathAt(arc);
    items.push({x: p.x, y: p.y, s: sc(p.u), i, arc});
    arc -= (i === 0 ? CAR.gapD : CAR.gap) * sc(p.u);
  }
  const ropes: string[] = [];
  items.forEach((m, i) => {
    if (i === 0) return;
    const q = items[i - 1];
    const head = {x: m.x + 33 * m.s, y: m.y - 55 * m.s};
    const prev = i === 1 ? {x: q.x - 5 * q.s, y: q.y - 26 * q.s} : {x: q.x - 21 * q.s, y: q.y - 31 * q.s};
    ropes.push(`M ${f1(head.x)} ${f1(head.y)} Q ${f1((head.x + prev.x) / 2)} ${f1(Math.max(head.y, prev.y) + 5 * m.s)} ${f1(prev.x)} ${f1(prev.y)}`);
  });
  return (
    <g>
      {items.map((m) => (
        <ellipse key={`s${m.i}`} cx={f1(m.x - 10 * m.s)} cy={f1(m.y + 1)} rx={f1((m.i === 0 ? 12 : 30) * m.s)} ry={f1(3.2 * m.s)} fill="#06051A" opacity={0.5} />
      ))}
      <path d={ropes.join(' ')} stroke="#0B0924" strokeWidth={0.9} fill="none" opacity={0.85} />
      {items
        .slice()
        .reverse()
        .map((m) => {
          const phase = frac(m.arc / (36 * m.s) + m.i * 0.13);
          return (
            <g key={m.i} transform={`translate(${f1(m.x)} ${f1(m.y)}) scale(${m.s.toFixed(4)})`}>
              {m.i === 0 ? <DriverFig phase={phase} /> : <CamelFig phase={phase} pack={m.i % 2 === 0} />}
            </g>
          );
        })}
    </g>
  );
};

/** flyer f → window: the hero page into the tower, the rest paired by horizontal order so the paths stay calm */
export const ASSIGN = (() => {
  const xs = FLYERS.map((i) => (i < 0 ? WIKI_PAGE.x + WIKI_PAGE.w / 2 : CONST[i].x));
  const fo = FLYERS.map((_, f) => f)
    .filter((f) => FLYERS[f] >= 0)
    .sort((a, b) => xs[a] - xs[b]);
  const wo = WINDOWS.map((_, w) => w)
    .filter((w) => w > 0)
    .sort((a, b) => WINDOWS[a].x - WINDOWS[b].x);
  const out: number[] = [];
  out[FLYERS.indexOf(-1)] = 0;
  fo.forEach((f, k) => (out[f] = wo[k]));
  return out;
})();

export const Finale: React.FC<{t: number}> = ({t}) => {
  const titleCtx = React.useContext(FinaleTitle);
  const title = titleCtx === undefined ? CH1_TITLE : titleCtx;
  const show = useCh1Part();
  if (t < B.outA - 0.2) return null;
  const c = cam(t);
  const rise = easeOutCubic(seg(t, B.caveA - 0.3, B.caveA + 1.1));
  const cliffDY = (1 - rise) * 300;
  const cliffO = seg(t, B.caveA - 0.3, B.caveA + 0.1);
  const pour = cliffO * (1 - seg(t, B.caveA + 0.4, B.caveA + 1.5));
  const ridgeDY = (1 - easeOutCubic(seg(t, 59.45, 60.3))) * 300;
  const showRidge = t >= 59.4;
  const titleO = eio(seg(t, B.titleA, B.titleA + 0.9));
  const lit: number[] = WINDOWS.map(() => 0);
  const flyers = FLYERS.map((i, f) => {
    const w = WINDOWS[ASSIGN[f]];
    const s = flyStart(f);
    const u = eio(seg(t, s, s + 0.8));
    lit[ASSIGN[f]] = seg(t, s + 0.75, s + 1.0);
    if (u <= 0 || u >= 1) return null;
    const P = i < 0 ? {x: WIKI_PAGE.x + WIKI_PAGE.w / 2, y: WIKI_PAGE.y + WIKI_PAGE.h / 2} : CONST[i];
    const p0 = w2s(c, P.x, P.y);
    const wy = w.y + cliffDY;
    const ctl = {x: lerp(p0.x, w.x, 0.5), y: Math.max(40, Math.min(p0.y, wy) - 70)};
    const at = (v: number) => ({x: (1 - v) * (1 - v) * p0.x + 2 * (1 - v) * v * ctl.x + v * v * w.x, y: (1 - v) * (1 - v) * p0.y + 2 * (1 - v) * v * ctl.y + v * v * wy});
    const p = at(u);
    const q = at(Math.max(0, u - 0.1));
    return (
      <g key={f}>
        <line x1={f1(q.x)} y1={f1(q.y)} x2={f1(p.x)} y2={f1(p.y)} stroke={C.goldL} strokeWidth={2.2} strokeLinecap="round" opacity={0.55} />
        <circle cx={f1(p.x)} cy={f1(p.y)} r={18} fill="url(#c1FlyGlow)" />
        <circle cx={f1(p.x)} cy={f1(p.y)} r={3.6} fill="#FFF6DE" />
      </g>
    );
  });
  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0}}>
        <defs>
          <linearGradient id="c1Cliff" x1={0} y1={0} x2={0} y2={1}>
            <stop offset={0} stopColor="#2C2568" />
            <stop offset={0.3} stopColor="#1D1750" />
            <stop offset={1} stopColor="#0E0B2C" />
          </linearGradient>
          <linearGradient id="c1CliffMoon" x1={0} y1={0} x2={1} y2={0}>
            <stop offset={0} stopColor="#4C44A8" stopOpacity={0} />
            <stop offset={0.55} stopColor="#4C44A8" stopOpacity={0.05} />
            <stop offset={1} stopColor="#5A52B8" stopOpacity={0.26} />
          </linearGradient>
          <linearGradient id="c1Talus" x1={0} y1={0} x2={0} y2={1}>
            <stop offset={0} stopColor="#262058" />
            <stop offset={1} stopColor="#141136" />
          </linearGradient>
          <linearGradient id="c1RidgeG" x1={0} y1={0} x2={0} y2={1}>
            <stop offset={0} stopColor="#1E1A4C" />
            <stop offset={0.4} stopColor="#141136" />
            <stop offset={1} stopColor="#0B0924" />
          </linearGradient>
          <linearGradient id="c1PourG" x1={0} y1={0} x2={0} y2={1}>
            <stop offset={0} stopColor="#5A52A8" stopOpacity={0.7} />
            <stop offset={1} stopColor="#5A52A8" stopOpacity={0} />
          </linearGradient>
          <radialGradient id="c1PourDust">
            <stop offset={0} stopColor="#4A4394" stopOpacity={0.5} />
            <stop offset={1} stopColor="#4A4394" stopOpacity={0} />
          </radialGradient>
          <radialGradient id="c1WinGlow">
            <stop offset={0} stopColor="#FFC46B" stopOpacity={0.55} />
            <stop offset={1} stopColor="#FFC46B" stopOpacity={0} />
          </radialGradient>
          <linearGradient id="c1WinFill" x1={0} y1={0} x2={0} y2={1}>
            <stop offset={0} stopColor="#FFE6B0" />
            <stop offset={1} stopColor="#E8913A" />
          </linearGradient>
          <radialGradient id="c1FlyGlow">
            <stop offset={0} stopColor="#FFE0A6" stopOpacity={0.9} />
            <stop offset={1} stopColor="#FFC46B" stopOpacity={0} />
          </radialGradient>
          <radialGradient id="c1RelayG">
            <stop offset={0} stopColor="#FFE9B0" stopOpacity={1} />
            <stop offset={0.25} stopColor="#FFB45C" stopOpacity={0.55} />
            <stop offset={0.6} stopColor="#FF8A3A" stopOpacity={0.14} />
            <stop offset={1} stopColor="#FF7A30" stopOpacity={0} />
          </radialGradient>
          <radialGradient id="c1MoteGlowF">
            <stop offset={0} stopColor="#FFDCA0" stopOpacity={0.75} />
            <stop offset={1} stopColor="#FFC46B" stopOpacity={0} />
          </radialGradient>
        </defs>
        {show('motes') ? <AmbientMotes t={t} /> : null}
        {cliffO > 0.002 && (show('cliff') || show('tower') || show('camp')) ? (
          <g opacity={cliffO.toFixed(3)} transform={`translate(0 ${f1(cliffDY)})`}>
            {show('cliff') ? (
            <>
            <ellipse cx={960} cy={760} rx={1000} ry={170} fill="url(#c1WinGlow)" opacity={(0.22 * rise).toFixed(3)} />
            <path d={CLIFF_D} fill="url(#c1Cliff)" />
            <path d={CLIFF_D} fill="url(#c1CliffMoon)" />
            <path d={STRATA.join(' ')} stroke="#3A3282" strokeWidth={1.3} fill="none" opacity={0.45} />
            <path d={GULLIES} stroke="#0C0A26" strokeWidth={2.4} fill="none" opacity={0.55} strokeLinecap="round" />
            {MINOR.map((m, i) => (
              <path key={i} d={arch(m.x, m.y, m.w, m.h)} fill="#0A0820" opacity={0.85} />
            ))}
            <path d={WALKS} stroke="#5148A6" strokeWidth={2} fill="none" opacity={0.75} strokeLinecap="round" />
            <path d={POSTS} stroke="#3A3282" strokeWidth={1.2} fill="none" opacity={0.7} />
            {WINDOWS.map((w, i) => {
              if (i === 0) return null;
              const l = lit[i];
              return (
                <g key={i}>
                  <path d={arch(w.x, w.y, w.w, w.h)} fill="#07051A" stroke="#4A3F9A" strokeWidth={1} />
                  {l > 0 ? (
                    <g opacity={l.toFixed(3)}>
                      <circle cx={f1(w.x)} cy={f1(w.y)} r={f1(w.w * 2.1)} fill="url(#c1WinGlow)" />
                      <path d={arch(w.x, w.y, w.w - 5, w.h - 5)} fill="url(#c1WinFill)" opacity={0.95} />
                    </g>
                  ) : null}
                </g>
              );
            })}
            </>
            ) : null}
            {show('tower') ? <Tower lit={lit[0]} /> : null}
            {show('cliff') ? (
            <>
            <path d={TALUS[0]} fill="url(#c1Talus)" />
            <path d={TALUS[1]} fill="url(#c1Talus)" />
            {TALUS.map((d, i) => (
              <path key={`tr${i}`} d={d.replace(/^M \d+ \d+ L /, 'M ').replace(/ L \d+ \d+ Z$/, '').replace(/ Z$/, '')} stroke="#6A62C4" strokeWidth={1.2} fill="none" opacity={i ? 0.5 : 0.3} />
            ))}
            <path d={CLIFF_D.replace(/^M [^L]+L 150 905 /, 'M 150 905 ').replace(/ L 1800 \d+ Z$/, '')} fill="none" stroke="#7068CC" strokeWidth={1.6} opacity={0.65} />
            </>
            ) : null}
            {show('camp') ? <CliffCamp t={t} /> : null}
            {show('cliff') && pour > 0.004
              ? CASCADES.map((k, i) => {
                  const y0 = cliffTop(k.x);
                  const len = k.L * (0.6 + 0.4 * Math.sin(t * 3 + i));
                  return (
                    <g key={i} opacity={pour.toFixed(3)}>
                      <path d={`M ${f1(k.x - k.w / 2)} ${f1(y0)} L ${f1(k.x + k.w / 2)} ${f1(y0)} L ${f1(k.x + k.w * 0.8 + k.d)} ${f1(y0 + len)} L ${f1(k.x - k.w * 0.8 + k.d)} ${f1(y0 + len)} Z`} fill="url(#c1PourG)" />
                      <ellipse cx={f1(k.x - 16 * gust(t))} cy={f1(y0 - 4)} rx={f1(26 + k.w * 2)} ry={9} fill="url(#c1PourDust)" />
                    </g>
                  );
                })
              : null}
          </g>
        ) : null}
        {showRidge && show('ridge') ? (
          <g transform={`translate(0 ${f1(ridgeDY)})`}>
            <path d={RIDGE_D} fill="url(#c1RidgeG)" />
            <path d={RIPPLES.join(' ')} stroke="#262056" strokeWidth={1.4} fill="none" opacity={0.6} />
            <path d={TRAIL} fill="#28225E" opacity={0.75} />
            {PRINTS.map((p, i) => (
              <ellipse key={i} cx={f1(p.x)} cy={f1(p.y)} rx={f1(p.rx)} ry={f1(p.rx * 0.5)} fill="#121034" opacity={0.75} />
            ))}
            <path d={RIDGE_LINE} stroke="#5249A8" strokeWidth={1.6} fill="none" opacity={0.75} />
            <Caravan t={t} />
            <Camelthorn x={232} y={RIDGE_Y(232) + 6} s={0.62} seed={41} sway={swayAt(t, 1.4)} />
            <Camelthorn x={1668} y={RIDGE_Y(1668) + 8} s={0.5} seed={43} sway={swayAt(t, 2.7)} />
          </g>
        ) : null}
        {show('motes') ? (
          <>
            <PageMotes t={t} />
            {flyers}
            <LastRelay t={t} />
          </>
        ) : null}
        {titleO > 0.004 && title && show('title') ? (
          <g opacity={titleO.toFixed(3)} transform={`translate(0 ${f1((1 - titleO) * 16)})`}>
            <text x={960} y={318} fontSize={58} fontWeight={700} fill={C.cream} textAnchor="middle" letterSpacing="0.06em" fontFamily={SERIF}>{title.main}</text>
            <text x={960} y={382} fontSize={18} fill={C.gold} textAnchor="middle" letterSpacing="0.42em" fontFamily={MONO}>{title.sub}</text>
          </g>
        ) : null}
      </svg>
    </AbsoluteFill>
  );
};
