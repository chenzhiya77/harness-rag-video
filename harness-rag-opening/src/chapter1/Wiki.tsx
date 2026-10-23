/**
 * S5 Wiki + S6 收尾 (world part) — the ring of linked chunks, the lantern writing the page,
 * footnotes that lead back to the source chunk, then the page joins a constellation of pages.
 */
import React from 'react';
import {clamp, easeOutCubic, frac, lerp, rng} from '../lib/math';
import {C, MONO, SANS, SERIF, eio, f1, seg, tw, win} from './kit';
import {DocId, ENTITIES, EType, FOOTNOTE_SRC, MORE_PAGES, PROV_FN, PROV_RUN, RING, ROW, WIKI_PAGE, WIKI_RELATED, WIKI_RUNS, docById} from './data';
import {B, PROV_END, RUN_TIMES, WIKI_CHARS, WIKI_TXT, cam, lampState, rowState, typed} from './model';
import {groundCol, viewOf, w2s} from './ground';

// ---------------------------------------------------------------- summary layout (CJK wrap + footnote superscripts)
type Seg = {x: number; line: number; n0: number; chars: string[]; xs: number[]; run: number};
type Foot = {fn: number; x: number; line: number; n: number; w: number};
type Layout = {segs: Seg[]; feet: Foot[]; lines: number};
let LAYOUT: Layout | null = null;
export const wikiLayout = (): Layout => {
  if (LAYOUT) return LAYOUT;
  const segs: Seg[] = [];
  const feet: Foot[] = [];
  const NO_START = '，。；、）》”：';
  let x = 0;
  let line = 0;
  let n = 0;
  let cur: Seg | null = null;
  WIKI_RUNS.forEach((r, ri) => {
    if (r.t) {
      for (const ch of [...r.t]) {
        const w = tw(ch, WIKI_TXT.fs);
        if (x + w > WIKI_TXT.maxW && !NO_START.includes(ch)) {
          line++;
          x = 0;
          cur = null;
        }
        if (!cur || cur.run !== ri) {
          cur = {x, line, n0: n, chars: [], xs: [], run: ri};
          segs.push(cur);
        }
        cur.chars.push(ch);
        cur.xs.push(x);
        x += w;
        n++;
      }
    }
    if (r.fn) {
      const w = tw(String(r.fn), 13, 700, MONO) + 10;
      if (x + w > WIKI_TXT.maxW + 12) {
        line++;
        x = 0;
      }
      feet.push({fn: r.fn, x, line, n, w});
      x += w + 2;
      cur = null;
    }
  });
  LAYOUT = {segs, feet, lines: line + 1};
  return LAYOUT;
};
const baseY = (line: number) => WIKI_TXT.y0 + line * WIKI_TXT.lh;
const tAt = (n: number) => B.typeA + (n / WIKI_CHARS) * (B.typeB - B.typeA);

/** where the typing cursor is (world) */
export const cursorWorld = (t: number) => {
  const L = wikiLayout();
  const n = typed(t);
  let x = 0;
  let line = 0;
  for (const s of L.segs) {
    if (s.n0 >= n) break;
    const k = Math.min(n - s.n0, s.chars.length);
    x = s.xs[k - 1] + tw(s.chars[k - 1], WIKI_TXT.fs);
    line = s.line;
  }
  for (const f of L.feet) if (f.n <= n && f.n > 0 && (f.line > line || (f.line === line && f.x >= x - 1))) {
    if (tAt(f.n) + 0.15 <= t) {
      x = f.x + f.w;
      line = f.line;
    }
  }
  return {x: WIKI_TXT.x + x, y: baseY(line) - 7, line};
};

const typeOf = (name: string): EType => ENTITIES.find((e) => e.name === name)?.type ?? 'L';

// ---------------------------------------------------------------- ribbons: chunk → lantern → cursor
const q = (a: {x: number; y: number}, c: {x: number; y: number}, b: {x: number; y: number}, u: number) => ({
  x: (1 - u) * (1 - u) * a.x + 2 * (1 - u) * u * c.x + u * u * b.x,
  y: (1 - u) * (1 - u) * a.y + 2 * (1 - u) * u * c.y + u * u * b.y,
});
export const Ribbons: React.FC<{t: number}> = ({t}) => {
  if (t < B.typeA - 0.3 || t > B.typeB + 0.6) return null;
  const L = lampState(t);
  const cur = cursorWorld(t);
  const els: React.ReactNode[] = [];
  WIKI_RUNS.forEach((r, ri) => {
    if (r.src === undefined || !r.t) return;
    const [a, b] = RUN_TIMES[ri];
    const o = win(t, a - 0.12, b + 0.25, 0.15, 0.25);
    if (o <= 0.004) return;
    r.src.forEach((src, si) => {
      const st = rowState(RING[src].row, t);
      const p0 = {x: st.x + 105 * st.s, y: st.y - 30 * st.s};
      const p1 = {x: L.x, y: L.y};
      const p2 = cur;
      const c1 = {x: (p0.x + p1.x) / 2, y: Math.min(p0.y, p1.y) - 70};
      const c2 = {x: (p1.x + p2.x) / 2, y: Math.min(p1.y, p2.y) - 50};
      const d = `M ${f1(p0.x)} ${f1(p0.y)} Q ${f1(c1.x)} ${f1(c1.y)} ${f1(p1.x)} ${f1(p1.y)} Q ${f1(c2.x)} ${f1(c2.y)} ${f1(p2.x)} ${f1(p2.y)}`;
      const hw = 105 * st.s + 6;
      const hh = 112 * st.s + 6;
      els.push(
        <g key={`${ri}-${si}`} opacity={o.toFixed(3)}>
          <rect x={f1(st.x - hw)} y={f1(st.y - hh)} width={f1(2 * hw)} height={f1(2 * hh)} rx={12} fill="none" stroke={C.gold} strokeWidth={2.5} />
          <path d={d} fill="none" stroke={C.gold} strokeWidth={8} opacity={0.15} />
          <path d={d} fill="none" stroke={C.goldL} strokeWidth={1.8} opacity={0.9} />
          {[0, 1, 2].map((i) => {
            const u = frac(t * 0.9 + i / 3 + si * 0.17);
            const p = u < 0.5 ? q(p0, c1, p1, u * 2) : q(p1, c2, p2, (u - 0.5) * 2);
            return <circle key={i} cx={f1(p.x)} cy={f1(p.y)} r={4} fill="#FFF2D0" />;
          })}
        </g>,
      );
    });
  });
  return <g>{els}</g>;
};

// ---------------------------------------------------------------- the wiki page
const DocChip: React.FC<{id: DocId; x: number; y: number}> = ({id, x, y}) => {
  const d = docById(id);
  return (
    <g transform={`translate(${x} ${y})`}>
      <rect x={0} y={0} width={44} height={22} rx={5} fill={d.color} />
      <text x={22} y={15.5} fontSize={12} fontWeight={700} fill="#fff" textAnchor="middle" fontFamily={MONO}>{d.badge}</text>
    </g>
  );
};

export const WikiPage: React.FC<{t: number; fade?: number}> = ({t, fade = 1}) => {
  const a = seg(t, B.lamp2A + 0.3, B.lamp2A + 1.1);
  if (a <= 0 || fade <= 0.004) return null;
  const P = WIKI_PAGE;
  const e = eio(a);
  const L = wikiLayout();
  const n = typed(t);
  const X = P.x + 40;
  const titleO = seg(t, B.typeA - 0.7, B.typeA - 0.2);
  const metaO = seg(t, B.typeA - 0.4, B.typeA);
  const lastBase = baseY(L.lines - 1);
  const relY = lastBase + 58;
  // related chips
  let cx = X;
  let cy = relY + 16;
  const chips = WIKI_RELATED.map((name, i) => {
    const w = tw(name, 16) + 30;
    if (cx + w > P.x + P.w - 40) {
      cx = X;
      cy += 42;
    }
    const c = {name, x: cx, y: cy, w, o: seg(t, B.chipsA + 0.1 * i, B.chipsA + 0.1 * i + 0.3)};
    cx += w + 10;
    return c;
  });
  const srcY = cy + 32 + 54;
  const typing = t > B.typeA - 0.4 && t < B.typeB + 0.9;
  const blink = t < B.typeB ? 1 : frac(t * 2.2) < 0.6 ? 1 : 0;
  const cur = cursorWorld(t);
  const prov = seg(t, B.provA, B.provA + 0.4) * (1 - seg(t, PROV_END, B.s5End));
  return (
    <g>
    <PageFoot o={e * fade} land={e} />
    <g opacity={(e * fade).toFixed(3)} transform={`translate(0 ${f1((1 - e) * 30)})`}>
      <rect x={P.x} y={P.y} width={P.w} height={P.h} rx={18} fill="#17123F" stroke={C.gold} strokeOpacity={0.55} strokeWidth={1.5} />
      <rect x={P.x + 18} y={P.y} width={P.w - 36} height={5} rx={2.5} fill={C.gold} opacity={0.8} />
      <text x={X} y={P.y + 44} fontSize={14} letterSpacing="0.3em" fill={C.gold} fontFamily={MONO}>WIKI · 实体页</text>
      <text x={P.x + P.w - 40} y={P.y + 44} fontSize={13} fill={C.dim} textAnchor="end" fontFamily={SANS}>自动生成 · 每句可追溯</text>
      <g opacity={titleO.toFixed(3)} transform={`translate(0 ${f1((1 - titleO) * 12)})`}>
        <text x={X} y={228} fontSize={58} fontWeight={700} fill={C.cream} fontFamily={SERIF}>玄奘</text>
      </g>
      <g opacity={metaO.toFixed(3)}>
        <rect x={X} y={252} width={54} height={26} rx={13} fill={C.P} fillOpacity={0.16} stroke={C.P} strokeWidth={1.2} />
        <text x={X + 27} y={270} fontSize={14} fill={C.P} textAnchor="middle" fontFamily={SANS}>人物</text>
        <text x={X + 68} y={271} fontSize={17} fill={C.lav} fontFamily={SANS}>别名：唐僧 · 三藏法师</text>
      </g>
      <line x1={X} x2={P.x + P.w - 40} y1={298} y2={298} stroke={C.line} strokeWidth={1} opacity={metaO} />
      <text x={X} y={332} fontSize={16} fill={C.gold} fontFamily={SANS} opacity={metaO}>摘要</text>
      {/* provenance highlight of the sentence behind footnote 3 */}
      {prov > 0
        ? L.segs.filter((s) => s.run === PROV_RUN).map((s, i) => {
            const x0 = WIKI_TXT.x + s.x;
            const x1 = WIKI_TXT.x + s.xs[s.xs.length - 1] + tw(s.chars[s.chars.length - 1], WIKI_TXT.fs);
            const y = baseY(s.line);
            return (
              <g key={`pv${i}`} opacity={prov.toFixed(3)}>
                <rect x={f1(x0 - 2)} y={y - 21} width={f1(x1 - x0 + 4)} height={28} rx={4} fill={C.gold} opacity={0.16} />
                <line x1={f1(x0)} x2={f1(x1)} y1={y + 6} y2={y + 6} stroke={C.gold} strokeWidth={2} />
              </g>
            );
          })
        : null}
      {L.segs.map((s, i) => {
        const k = clamp(n - s.n0, 0, s.chars.length);
        if (k <= 0) return null;
        return <text key={i} x={f1(WIKI_TXT.x + s.x)} y={baseY(s.line)} fontSize={WIKI_TXT.fs} fill={C.cream} fontFamily={SANS}>{s.chars.slice(0, k).join('')}</text>;
      })}
      {L.feet.map((f, i) => {
        const o = seg(t, tAt(f.n), tAt(f.n) + 0.15);
        if (o <= 0) return null;
        const x = WIKI_TXT.x + f.x + 2;
        const y = baseY(f.line);
        const hot = f.fn === PROV_FN ? prov : 0;
        return (
          <g key={`f${i}`} opacity={o.toFixed(3)}>
            {hot > 0 ? <circle cx={f1(x + (f.w - 4) / 2)} cy={y - 15} r={f1(13 + 3 * Math.sin(t * 7))} fill="none" stroke={C.gold} strokeWidth={2} opacity={hot} /> : null}
            <rect x={f1(x)} y={y - 23} width={f1(f.w - 4)} height={16} rx={4} fill={C.gold} opacity={0.2 + 0.5 * hot} />
            <text x={f1(x + (f.w - 4) / 2)} y={y - 10.5} fontSize={12.5} fontWeight={700} fill={C.gold} textAnchor="middle" fontFamily={MONO}>{f.fn}</text>
          </g>
        );
      })}
      {typing && blink ? <rect x={f1(cur.x + 2)} y={f1(cur.y - 15)} width={2.5} height={24} fill={C.gold} /> : null}
      <text x={X} y={relY} fontSize={16} fill={C.gold} fontFamily={SANS} opacity={seg(t, B.chipsA - 0.2, B.chipsA + 0.1)}>相关实体</text>
      {chips.map((c, i) =>
        c.o > 0 ? (
          <g key={`c${i}`} opacity={c.o.toFixed(3)} transform={`translate(${f1(c.x)} ${f1(c.y + (1 - c.o) * 8)})`}>
            <rect x={0} y={0} width={f1(c.w)} height={32} rx={16} fill={C[typeOf(c.name)]} fillOpacity={0.14} stroke={C[typeOf(c.name)]} strokeWidth={1.2} />
            <text x={15} y={21.5} fontSize={16} fill={C.cream} fontFamily={SANS}>{c.name}</text>
          </g>
        ) : null,
      )}
      <g opacity={seg(t, B.srcA, B.srcA + 0.4).toFixed(3)}>
        <text x={X} y={srcY} fontSize={16} fill={C.gold} fontFamily={SANS}>来源</text>
        <text x={X + 48} y={srcY} fontSize={17} fill={C.cream} fontFamily={SANS}>{`${RING.length} 个切片 · ${new Set(RING.map((g) => ROW[g.row].doc)).size} 份文档`}</text>
        {(['pdf', 'web', 'scan', 'doc', 'xls', 'ppt'] as DocId[]).map((id, i) => (
          <DocChip key={id} id={id} x={X + 222 + i * 50} y={srcY - 17} />
        ))}
        <text x={X} y={P.y + P.h - 30} fontSize={13} fill={C.dim} fontFamily={SANS}>由入库流程自动生成，点任一脚注即可回到原文切片</text>
      </g>
    </g>
    <PageMound o={e * fade} />
    </g>
  );
};

/** the page stands on the sand like a stele: contact shadow + moon shadow behind, drifted sand in front */
const FOOT_Y = WIKI_PAGE.y + WIKI_PAGE.h;
const SAND = groundCol(1.37); // the ground that is seen at the page's foot in the S5 framing
const PageFoot: React.FC<{o: number; land: number}> = ({o, land}) => {
  if (o <= 0.004) return null;
  const P = WIKI_PAGE;
  const a = seg(land, 0.55, 1); // grows as the page settles
  return (
    <g opacity={(o * a).toFixed(3)}>
      <defs>
        <radialGradient id="c1PageShG">
          <stop offset={0} stopColor="#03020C" stopOpacity={0.85} />
          <stop offset={0.6} stopColor="#03020C" stopOpacity={0.4} />
          <stop offset={1} stopColor="#03020C" stopOpacity={0} />
        </radialGradient>
      </defs>
      <path d={`M ${P.x} ${FOOT_Y} L ${P.x - 150} ${FOOT_Y - 30} L ${P.x + P.w - 170} ${FOOT_Y - 30} L ${P.x + P.w} ${FOOT_Y} Z`} fill="#05040F" opacity={0.42} />
      <ellipse cx={P.x + P.w * 0.46} cy={FOOT_Y + 3} rx={P.w * 0.62} ry={18} fill="url(#c1PageShG)" opacity={0.9} />
    </g>
  );
};
const PageMound: React.FC<{o: number}> = ({o}) => {
  if (o <= 0.004) return null;
  const P = WIKI_PAGE;
  const y = FOOT_Y;
  const xa = P.x - 46;
  const xb = P.x + P.w + 52;
  const pk = P.x + P.w * 0.36;
  const top = `M ${xa} ${y + 5} C ${xa + 40} ${y + 1} ${pk - 150} ${y - 13} ${pk} ${y - 14} C ${pk + 170} ${y - 15} ${P.x + P.w * 0.8} ${y - 6} ${xb} ${y + 5}`;
  const lit = `M ${pk} ${y - 14} C ${pk + 170} ${y - 15} ${P.x + P.w * 0.8} ${y - 6} ${P.x + P.w + 20} ${y + 1}`;
  return (
    <g opacity={o.toFixed(3)}>
      <defs>
        <linearGradient id="c1PageMoundG" x1={0} y1={0} x2={0} y2={1}>
          <stop offset={0} stopColor="#2A2566" />
          <stop offset={0.6} stopColor={SAND} />
          <stop offset={1} stopColor={SAND} stopOpacity={0} />
        </linearGradient>
      </defs>
      <path d={`${top} L ${xb} ${y + 22} L ${xa} ${y + 22} Z`} fill="url(#c1PageMoundG)" />
      <path d={lit} stroke="#8E88E0" strokeWidth={1.3} fill="none" opacity={0.5} strokeLinecap="round" />
    </g>
  );
};

/** footnote ③ → its source chunk (PDF #02) */
export const Provenance: React.FC<{t: number}> = ({t}) => {
  const u = seg(t, B.provA, B.provA + 0.7);
  const o = 1 - seg(t, PROV_END, B.s5End);
  if (u <= 0 || o <= 0) return null;
  const L = wikiLayout();
  const f = L.feet.find((ft) => ft.fn === PROV_FN)!;
  const p0 = {x: WIKI_TXT.x + f.x + f.w / 2, y: baseY(f.line) + 2};
  const st = rowState(RING[FOOTNOTE_SRC[PROV_FN]].row, t);
  const p1 = {x: st.x + 105 * st.s + 4, y: st.y};
  const d = `M ${f1(p0.x)} ${f1(p0.y)} C ${f1(p0.x)} ${f1(p0.y + 300)} ${f1(p1.x + 360)} ${f1(p1.y + 170)} ${f1(p1.x)} ${f1(p1.y)}`;
  const lab = seg(t, B.provA + 0.6, B.provA + 1.0);
  const text = `原文：${docById(ROW[RING[FOOTNOTE_SRC[PROV_FN]].row].doc).name} › 一、出玉门关`;
  const lw = tw(text, 15) + 26;
  return (
    <g opacity={o.toFixed(3)}>
      <path d={d} fill="none" stroke={C.gold} strokeWidth={8} opacity={0.14} pathLength={1} strokeDasharray="1 1" strokeDashoffset={f1(1 - eio(u))} />
      <path d={d} fill="none" stroke={C.goldL} strokeWidth={2} pathLength={1} strokeDasharray="1 1" strokeDashoffset={(1 - eio(u)).toFixed(4)} />
      {lab > 0 ? (
        <g opacity={lab.toFixed(3)} transform={`translate(${f1(st.x - lw / 2)} ${f1(st.y + 112 * st.s + 16)})`}>
          <rect x={0} y={0} width={f1(lw)} height={28} rx={14} fill="#1D1752" stroke={C.gold} strokeWidth={1.2} />
          <text x={13} y={19} fontSize={15} fill={C.goldL} fontFamily={SANS}>{text}</text>
        </g>
      ) : null}
    </g>
  );
};

// ---------------------------------------------------------------- S6: constellation of entity pages
/** the hero page's centre (it stands on the sand); the other pages hang in the night sky above the land */
export const HERO_C = {x: WIKI_PAGE.x + WIKI_PAGE.w / 2, y: WIKI_PAGE.y + WIKI_PAGE.h / 2};
export const CARD = {w: 520, h: 620};
const W = 1920;
export const CONST = (() => {
  const r = rng(2024);
  const out: {x: number; y: number; name: string; d: number}[] = [];
  let guard = 0;
  while (out.length < MORE_PAGES.length && guard++ < 200000) {
    const x = HERO_C.x + (r() * 2 - 1) * 5100;
    const y = lerp(-2150, 330, r());
    if (Math.abs(x - HERO_C.x) < 820 && y > -440) continue; // keep clear of the hero page
    if (out.some((o) => Math.abs(o.x - x) < CARD.w + 90 && Math.abs(o.y - y) < CARD.h + 80)) continue; // never overlap
    if (out.some((o) => Math.hypot(o.x - x, (o.y - y) * 1.1) < 800)) continue; // even spread
    out.push({x, y, name: MORE_PAGES[out.length], d: Math.hypot(x - HERO_C.x, (y - HERO_C.y) * 1.6)});
  }
  return out;
})();
/**
 * when each page lights up: shortly after the pull-back brings it fully into frame (and above the horizon),
 * so the sky fills from the centre outwards. A mote rises from the sand ~1 s earlier and becomes the page.
 */
export const CONST_TA: number[] = (() => {
  const r = rng(4242);
  return CONST.map((p) => {
    let found = B.outB;
    for (let t = B.outA; t <= B.outB; t += 0.02) {
      const c = cam(t);
      const a = w2s(c, p.x - CARD.w / 2, p.y - CARD.h / 2);
      const b = w2s(c, p.x + CARD.w / 2, p.y + CARD.h / 2);
      if (a.x > 24 && b.x < W - 24 && a.y > 24 && b.y < viewOf(c).hy - 10) {
        found = t;
        break;
      }
    }
    return clamp(found + 0.15 + 0.35 * r(), B.outA + 0.6, B.outA + 2.2);
  });
})();
export const MOTE_LEAD = 1.05;
/** links: hero ↔ its related pages (first 7) + each page ↔ its 2 nearest */
export const LINKS = (() => {
  const set = new Set<string>();
  const out: [number, number][] = [];
  const add = (a: number, b: number) => {
    const k = a < b ? `${a}|${b}` : `${b}|${a}`;
    if (!set.has(k)) {
      set.add(k);
      out.push([a, b]);
    }
  };
  for (let i = 0; i < WIKI_RELATED.length && i < CONST.length; i++) add(-1, i);
  CONST.forEach((p, i) => {
    const near = CONST.map((q2, j) => ({j, d: j === i ? 1e12 : Math.hypot(q2.x - p.x, q2.y - p.y)})).sort((a, b) => a.d - b.d);
    add(i, near[0].j);
    add(i, near[1].j);
  });
  return out;
})();
const posOf = (i: number) => (i < 0 ? HERO_C : CONST[i]);
/** the hero page + the 29 nearest pages fly into the cave windows (in this order) */
export const FLYERS: number[] = [-1, ...CONST.map((_, i) => i).sort((a, b) => CONST[a].d - CONST[b].d).slice(0, 29)];
export const flyStart = (f: number) => B.caveA + 0.045 * f;
export const pageFlyFade = (i: number, t: number) => {
  const f = FLYERS.indexOf(i);
  if (f < 0) return 1 - seg(t, B.caveA + 0.5, B.caveA + 1.1);
  return 1 - seg(t, flyStart(f), flyStart(f) + 0.25);
};

export const Constellation: React.FC<{t: number}> = ({t}) => {
  if (t < B.outA + 0.1) return null;
  const taOf = (i: number) => (i < 0 ? B.outA : CONST_TA[i]);
  const glow = seg(t, B.outA, B.outA + 1.2) * pageFlyFade(-1, t);
  return (
    <g>
      {glow > 0 ? <circle cx={HERO_C.x} cy={HERO_C.y} r={1300} fill="url(#c1GoldGlow)" opacity={(0.55 * glow).toFixed(3)} /> : null}
      {LINKS.map(([a, b], i) => {
        const pa = posOf(a);
        const pb = posOf(b);
        const t0 = Math.max(taOf(a), taOf(b)) + 0.15;
        const u = eio(seg(t, t0, t0 + 0.6));
        const o = u * Math.min(pageFlyFade(a, t), pageFlyFade(b, t));
        if (o <= 0.004) return null;
        return <line key={i} x1={f1(pa.x)} y1={f1(pa.y)} x2={f1(lerp(pa.x, pb.x, u))} y2={f1(lerp(pa.y, pb.y, u))} stroke={C.gold} strokeWidth={7} opacity={(0.45 * o).toFixed(3)} />;
      })}
      {CONST.map((p, i) => {
        const a = seg(t, CONST_TA[i], CONST_TA[i] + 0.45);
        const o = a * pageFlyFade(i, t);
        if (o <= 0.004) return null;
        const fs = Math.min(100, 430 / [...p.name].length);
        const sc = lerp(0.82, 1, easeOutCubic(a));
        return (
          <g key={i} transform={`translate(${f1(p.x)} ${f1(p.y)}) scale(${sc.toFixed(4)})`} opacity={o.toFixed(3)}>
            {a < 1 ? <circle cx={0} cy={0} r={560} fill="url(#c1GoldGlow)" opacity={(1.6 * Math.sin(Math.PI * a)).toFixed(3)} /> : null}
            <rect x={-260} y={-310} width={520} height={620} rx={26} fill="#17123F" stroke={C.gold} strokeOpacity={0.5} strokeWidth={6} />
            <rect x={-240} y={-310} width={480} height={14} rx={7} fill={C.gold} opacity={0.75} />
            <text x={-210} y={-160} fontSize={f1(fs)} fontWeight={700} fill={C.cream} fontFamily={SERIF}>{p.name}</text>
            {[0, 1, 2, 3, 4].map((j) => (
              <rect key={j} x={-210} y={-90 + j * 52} width={[420, 380, 410, 300, 360][j]} height={18} rx={9} fill={C.line} opacity={0.8} />
            ))}
          </g>
        );
      })}
    </g>
  );
};
