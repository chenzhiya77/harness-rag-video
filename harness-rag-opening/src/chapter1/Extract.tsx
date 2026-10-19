/**
 * S3 抽取 + S4 归一 — chunk cards on the ground, the lantern (= the LLM) reading them,
 * entity tokens rising on provenance threads, then merging into canonical (gold) entities.
 */
import React from 'react';
import {mixColor} from '../lib/math';
import {C, MONO, SANS, eio, f1, seg, starPath, tw, win} from './kit';
import {ENTITIES, EType, HERO_E, KUMA_E, ROW, ROW_CARD, TOKENS, WRONG_K, docById, tokName, tokType} from './data';
import {B, ROW_TXT, entityOf, entityPos, entityTimes, focusDim, lampLit, lampState, mergeWindow, rowState, spanLocal, spanWorld, tokEmerge, tokState} from './model';

const TC = (ty: EType) => C[ty];
export const tokIndex = (c: number, e: number) => TOKENS.findIndex((k) => k.c === c && k.e === e);

// ---------------------------------------------------------------- chunk cards
export const RowCardBG: React.FC<{glow?: number; gold?: number}> = ({glow = 0, gold = 0}) => {
  const L = -ROW_CARD.w / 2;
  const T = -ROW_CARD.h / 2;
  return (
    <g>
      <rect x={L + 5} y={T + 9} width={ROW_CARD.w} height={ROW_CARD.h} rx={12} fill="#05031A" opacity={0.4} />
      <rect x={L} y={T} width={ROW_CARD.w} height={ROW_CARD.h} rx={12} fill="#211946" fillOpacity={0.96} stroke={C.gold} strokeOpacity={0.7 + 0.3 * gold} strokeWidth={1.5 + 1.5 * gold} />
      {glow > 0 ? <rect x={L} y={T} width={ROW_CARD.w} height={ROW_CARD.h} rx={12} fill="#FFC46B" opacity={(0.14 * glow).toFixed(3)} /> : null}
    </g>
  );
};

export const RowCardContent: React.FC<{i: number; t: number; lineHl?: number}> = ({i, t, lineHl = 0}) => {
  const ch = ROW[i];
  const d = docById(ch.doc);
  const L = -ROW_CARD.w / 2;
  const T = -ROW_CARD.h / 2;
  const base = (li: number) => T + ROW_TXT.y0 + li * ROW_TXT.lh;
  const spans = ch.ents.map((en, e) => {
    const k = tokIndex(i, e);
    return {en, l: spanLocal(i, e), hl: seg(t, tokEmerge(k) - 0.35, tokEmerge(k) - 0.08)};
  });
  return (
    <g>
      <rect x={L + 12} y={T + 14} width={44} height={22} rx={5} fill={d.color} />
      <text x={L + 34} y={T + 29.5} fontSize={12.5} fontWeight={700} fill="#fff" textAnchor="middle" fontFamily={MONO}>{d.badge}</text>
      <text x={L + 64} y={T + 31} fontSize={16} fontWeight={700} fill={C.gold} fontFamily={MONO}>{ch.id}</text>
      <text x={L + 14} y={T + 56} fontSize={12.5} fill={C.mute} fontFamily={SANS}>{ch.path}</text>
      <line x1={L + 12} x2={-L - 12} y1={T + 67} y2={T + 67} stroke={C.line} strokeWidth={1} />
      {lineHl > 0
        ? ch.lines.map((ln, li) => <rect key={`h${li}`} x={L + ROW_TXT.x - 3} y={base(li) - 18} width={tw(ln, ROW_TXT.fs) + 6} height={24} rx={4} fill={C.gold} opacity={(0.24 * lineHl).toFixed(3)} />)
        : null}
      {spans.map(({en, l, hl}, e) =>
        hl > 0 ? (
          <g key={`s${e}`}>
            <rect x={f1(l.x - 2)} y={f1(l.y)} width={f1(l.w + 4)} height={l.h} rx={4} fill={TC(en.type)} opacity={(0.26 * hl).toFixed(3)} />
            <line x1={f1(l.x - 1)} x2={f1(l.x + l.w + 1)} y1={f1(l.y + l.h)} y2={f1(l.y + l.h)} stroke={TC(en.type)} strokeWidth={2} opacity={hl.toFixed(3)} />
          </g>
        ) : null,
      )}
      {ch.lines.map((ln, li) => (
        <text key={li} x={L + ROW_TXT.x} y={base(li)} fontSize={ROW_TXT.fs} fill={C.cream} fontFamily={SANS}>{ln}</text>
      ))}
      {spans.map(({en, l, hl}, e) =>
        hl > 0 ? (
          <text key={`o${e}`} x={f1(l.x)} y={base(en.line)} fontSize={ROW_TXT.fs} fill={mixColor('#FFFFFF', TC(en.type), 0.55)} fontWeight={700} opacity={hl.toFixed(3)} fontFamily={SANS}>{en.name}</text>
        ) : null,
      )}
    </g>
  );
};

export const RowCards: React.FC<{t: number}> = ({t}) => {
  if (t < 18.9 || t > B.outA + 1.2) return null;
  return (
    <g>
      {ROW.map((_, i) => {
        const st = rowState(i, t);
        const o = st.o * st.dim;
        if (o <= 0.004) return null;
        const lit = t < B.ringA ? win(t, lampLit(i) - 0.35, lampLit(i) + 0.9, 0.25, 0.5) : 0;
        const prov = i === 3 ? seg(t, B.provA + 0.2, B.provA + 0.7) * (1 - seg(t, 60.4, 61)) : 0;
        return (
          <g key={i} transform={`translate(${f1(st.x)} ${f1(st.y)}) scale(${st.s.toFixed(4)})`} opacity={o.toFixed(3)}>
            <RowCardBG glow={lit} gold={prov} />
            <RowCardContent i={i} t={t} lineHl={prov} />
          </g>
        );
      })}
    </g>
  );
};

// ---------------------------------------------------------------- the lantern = the LLM
export const LampCone: React.FC<{t: number}> = ({t}) => {
  const s = lampState(t);
  if (s.mode !== 'scan' || s.cone <= 0.004) return null;
  const y0 = s.y + 40;
  const y1 = ROW_CARD.y - ROW_CARD.h / 2 + 4;
  return (
    <g opacity={(s.cone * 0.85).toFixed(3)}>
      <path d={`M ${f1(s.x - 15)} ${f1(y0)} L ${f1(s.x + 15)} ${f1(y0)} L ${f1(s.x + 140)} ${f1(y1)} L ${f1(s.x - 140)} ${f1(y1)} Z`} fill="url(#c1Cone)" />
      <ellipse cx={f1(s.x)} cy={f1(y1)} rx={150} ry={18} fill="url(#c1Pool)" />
    </g>
  );
};

export const Lamp: React.FC<{t: number}> = ({t}) => {
  const s = lampState(t);
  if (s.o <= 0.004) return null;
  const k = 2.6;
  const f = 0.93 + 0.07 * Math.sin(t * 13.7) * Math.sin(t * 7.3 + 1);
  const lw = tw('大模型', 15, 500) + tw(' · LLM', 13, 400, MONO) + 28;
  return (
    <g opacity={s.o.toFixed(3)}>
      <circle cx={f1(s.x)} cy={f1(s.y)} r={210} fill="url(#c1LampGlow)" opacity={(0.42 * f).toFixed(3)} />
      <circle cx={f1(s.x)} cy={f1(s.y)} r={74} fill="url(#c1LampGlow)" opacity={(0.9 * f).toFixed(3)} />
      <g transform={`translate(${f1(s.x)} ${f1(s.y - 14 * k)}) scale(${k})`}>
        <path d="M -10 -6 Q 0 -24 10 -6" stroke="#8C84C4" strokeWidth={1.4} fill="none" />
        <ellipse cx={0} cy={14} rx={10} ry={12.5} fill="url(#c1LampGlass)" />
        <path d={`M 0 ${f1(5 - 3 * f)} C 3.4 9 3.2 15 0 17.5 C -3.2 15 -3.4 9 0 ${f1(5 - 3 * f)} Z`} fill="#FFF8E2" opacity={0.95} />
        <path d="M -9.5 5 L -9.5 23 M 9.5 5 L 9.5 23 M -4.5 2 L -4.5 26 M 4.5 2 L 4.5 26" stroke="#2B2638" strokeWidth={1.2} opacity={0.85} />
        <path d="M -9 3 L 9 3 L 6 -4 L -6 -4 Z" fill="#3B3448" stroke="#8C84C4" strokeWidth={0.5} />
        <rect x={-3} y={-8} width={6} height={4} rx={1.2} fill="#4A4258" />
        <rect x={-11} y={24} width={22} height={6} rx={2.2} fill="#3B3448" stroke="#8C84C4" strokeWidth={0.5} />
        <rect x={-11} y={24} width={22} height={1.7} fill="#FFC58A" opacity={0.7} />
        <path d="M 6 -4 L 9 3" stroke="#FFD49A" strokeWidth={1} opacity={0.6} />
      </g>
      <g transform={`translate(${f1(s.x - lw / 2)} ${f1(s.y - 38 * k - 34)})`}>
        <rect x={0} y={0} width={f1(lw)} height={28} rx={14} fill="#1D1752" fillOpacity={0.92} stroke={C.gold} strokeOpacity={0.6} strokeWidth={1.2} />
        <text x={14} y={19} fontSize={15} fontWeight={500} fill={C.goldL} fontFamily={SANS}>
          大模型<tspan fontSize={13} fontFamily={MONO} fill={C.gold}> · LLM</tspan>
        </text>
      </g>
    </g>
  );
};

// ---------------------------------------------------------------- provenance threads (span → token / entity)
export const Threads: React.FC<{t: number}> = ({t}) => {
  if (t < B.lampA || t > B.outA + 1.2) return null;
  const straight = seg(t, B.ringA, B.ringB);
  return (
    <g fill="none">
      {TOKENS.map((tk, k) => {
        if (t < tokEmerge(k)) return null;
        const st = tokState(k, t);
        const ei = entityOf(k);
        const heroGrp = ei === HERO_E && k !== WRONG_K;
        let o = st.o * focusDim(k, t) * 0.55;
        if (!heroGrp) o *= 1 - seg(t, B.ringA, B.ringA + 0.8);
        else o *= 1 + 0.5 * straight;
        if (o <= 0.004) return null;
        const sp = spanWorld(tk.c, tk.e, t);
        const sy = sp.y + 11 * sp.s * straight;
        const gold = heroGrp ? seg(t, B.sameB, B.sameB + 0.6) : 0;
        const col = gold > 0 ? mixColor(TC(tokType(k)), C.gold, gold) : TC(tokType(k));
        const x1 = st.x;
        const y1 = st.y + 16 * (1 - straight);
        const dy = Math.max(60, (sy - y1) * 0.5) * (1 - straight);
        return <path key={k} d={`M ${f1(sp.x)} ${f1(sy)} C ${f1(sp.x)} ${f1(sy - dy)} ${f1(x1)} ${f1(y1 + dy)} ${f1(x1)} ${f1(y1)}`} stroke={col} strokeWidth={heroGrp ? 1.6 + 0.6 * straight : 1.6} opacity={Math.min(1, o).toFixed(3)} />;
      })}
    </g>
  );
};

// ---------------------------------------------------------------- normalisation helpers: similarity, context, flashes
const HERO_GROUP = [...ENTITIES[HERO_E].members.slice(1), ...(ENTITIES[HERO_E].aliases ?? [])];

const CtxTag: React.FC<{x: number; y: number; text: string; col: string; o: number}> = ({x, y, text, col, o}) => {
  if (o <= 0.004) return null;
  const w = tw(text, 14) + 24;
  return (
    <g transform={`translate(${f1(x - w / 2)} ${f1(y - 12)})`} opacity={o.toFixed(3)}>
      <rect x={0} y={0} width={f1(w)} height={24} rx={12} fill="#120E33" fillOpacity={0.94} stroke={col} strokeWidth={1.2} />
      <text x={12} y={16.5} fontSize={14} fill={col} fontFamily={SANS}>{text}</text>
    </g>
  );
};

export const SimLines: React.FC<{t: number}> = ({t}) => {
  if (t < B.hiA || t > B.rejB + 1) return null;
  const lead = tokState(ENTITIES[HERO_E].members[0], t);
  const els: React.ReactNode[] = [];
  HERO_GROUP.forEach((k, idx) => {
    const [m0] = mergeWindow(k);
    const a = B.hiA + 0.35 + 0.12 * idx;
    const o = seg(t, a, a + 0.4) * (1 - seg(t, m0 - 0.05, m0 + 0.25));
    if (o <= 0.004) return;
    const st = tokState(k, t);
    const same = tokName(k) === ENTITIES[HERO_E].name;
    const col = same ? C.P : C.lav;
    const mx = (st.x + lead.x) / 2;
    const my = (st.y + lead.y) / 2;
    els.push(
      <g key={k} opacity={o.toFixed(3)}>
        <line x1={f1(lead.x)} y1={f1(lead.y)} x2={f1(st.x)} y2={f1(st.y)} stroke={col} strokeWidth={1.6} strokeDasharray="7 6" />
        <circle cx={f1(mx)} cy={f1(my)} r={12} fill="#1D1752" stroke={col} strokeWidth={1.3} />
        <text x={f1(mx)} y={f1(my + 5)} fontSize={15} fontWeight={700} fill={col} textAnchor="middle" fontFamily={MONO}>{same ? '=' : '?'}</text>
      </g>,
    );
  });
  // the impostor: a different 三藏法师 (姚秦 · 鸠摩罗什)
  const wr = tokState(WRONG_K, t);
  const hp = entityPos(HERO_E, t);
  const oL = seg(t, B.rejA, B.rejA + 0.3) * (1 - seg(t, B.rejHit + 0.25, B.rejHit + 0.55));
  const red = seg(t, B.rejHit - 0.05, B.rejHit + 0.1);
  if (oL > 0.004) {
    const col = mixColor(C.lav, C.no, red);
    els.push(<line key="wr" x1={f1(hp.x)} y1={f1(hp.y)} x2={f1(wr.x)} y2={f1(wr.y)} stroke={col} strokeWidth={1.8} strokeDasharray="7 6" opacity={oL.toFixed(3)} />);
    if (red < 1) {
      const mx = (wr.x + hp.x) / 2;
      const my = (wr.y + hp.y) / 2;
      els.push(
        <g key="wq" opacity={(oL * (1 - red)).toFixed(3)}>
          <circle cx={f1(mx)} cy={f1(my)} r={12} fill="#1D1752" stroke={C.lav} strokeWidth={1.3} />
          <text x={f1(mx)} y={f1(my + 5)} fontSize={15} fontWeight={700} fill={C.lav} textAnchor="middle" fontFamily={MONO}>?</text>
        </g>,
      );
    }
  }
  const oNe = seg(t, B.rejHit - 0.05, B.rejHit + 0.15) * (1 - seg(t, B.rejB + 0.1, B.rejB + 0.5));
  if (oNe > 0.004) {
    const pop = 1 + 0.35 * (1 - eio(seg(t, B.rejHit - 0.05, B.rejHit + 0.3)));
    els.push(
      <g key="ne" transform={`translate(3405 452) scale(${pop.toFixed(3)})`} opacity={oNe.toFixed(3)}>
        <circle r={21} fill="#2A0F2A" stroke={C.no} strokeWidth={2} />
        <text y={9} fontSize={28} fontWeight={700} fill={C.no} textAnchor="middle" fontFamily={SANS}>≠</text>
      </g>,
    );
  }
  // context tags
  const heroCtx = seg(t, B.aliasA - 0.9, B.aliasA - 0.5) * (1 - seg(t, B.rejB + 0.3, B.rejB + 0.7));
  els.push(<CtxTag key="ch" x={hp.x} y={hp.y - 60} text="上下文：唐 · 西行求法" col={C.goldL} o={heroCtx} />);
  const k5 = tokState(5, t);
  els.push(<CtxTag key="c5" x={k5.x} y={k5.y - 36} text="上下文：唐" col={C.goldL} o={seg(t, B.aliasA - 0.9, B.aliasA - 0.5) * (1 - seg(t, B.aliasA + 0.6, B.aliasA + 1.0)) * k5.o} />);
  els.push(<CtxTag key="cw" x={wr.x} y={wr.y - 36} text="上下文：姚秦 · 鸠摩罗什译" col={red > 0.5 ? C.no : C.lav} o={seg(t, B.rejA + 0.2, B.rejA + 0.6) * (1 - seg(t, B.rejB + 0.1, B.rejB + 0.5))} />);
  return <g>{els}</g>;
};

export const Flashes: React.FC<{t: number}> = ({t}) => {
  if (t < B.sameA || t > B.bgB + 1.5) return null;
  const els: React.ReactNode[] = [];
  TOKENS.forEach((_, k) => {
    const ei = entityOf(k);
    const E = ENTITIES[ei];
    if (E.members[0] === k) return;
    const m1 = mergeWindow(k)[1];
    const u = seg(t, m1, m1 + 0.55);
    if (u <= 0 || u >= 1) return;
    const p = entityPos(ei, t);
    els.push(<circle key={`m${k}`} cx={f1(p.x)} cy={f1(p.y)} r={f1(18 + 52 * eio(u))} fill="none" stroke={TC(E.type)} strokeWidth={2} opacity={(0.8 * (1 - u)).toFixed(3)} />);
  });
  ENTITIES.forEach((_, ei) => {
    const g = entityTimes(ei).gold;
    const u = seg(t, g, g + 0.7);
    if (u <= 0 || u >= 1) return;
    const p = entityPos(ei, t);
    els.push(<circle key={`g${ei}`} cx={f1(p.x)} cy={f1(p.y)} r={f1(26 + 90 * eio(u))} fill="none" stroke={C.canon} strokeWidth={f1(3.5 * (1 - u) + 0.5)} opacity={(0.9 * (1 - u)).toFixed(3)} />);
  });
  return <g>{els}</g>;
};

// ---------------------------------------------------------------- tokens / entities
const ALIAS_LABEL: Record<number, string> = {0: '别名：唐僧 · 三藏法师', 1: '别名：三藏法师', 3: '别名：沙河'};
const mergedCount = (ei: number, t: number) => {
  const E = ENTITIES[ei];
  return [...E.members, ...(E.aliases ?? [])].filter((k) => (k === E.members[0] ? t >= tokEmerge(k) : t >= mergeWindow(k)[1])).length;
};

const TokenPill: React.FC<{x: number; y: number; name: string; type: EType; gold: number; scale: number; o: number; count: number; alias?: string; aliasO: number}> = ({x, y, name, type, gold, scale, o, count, alias, aliasO}) => {
  const fs = 18;
  const bold = gold > 0.5;
  const w = tw(name, fs, bold ? 700 : 500) + 48;
  const base = TC(type);
  const col = gold > 0 ? mixColor(base, C.canon, gold) : base;
  return (
    <g transform={`translate(${f1(x)} ${f1(y)}) scale(${scale.toFixed(3)})`} opacity={o.toFixed(3)}>
      {gold > 0 ? <circle r={56} fill="url(#c1GoldGlow)" opacity={(0.8 * gold).toFixed(3)} /> : null}
      <rect x={f1(-w / 2)} y={-17} width={f1(w)} height={34} rx={17} fill="#120E33" fillOpacity={0.9} />
      <rect x={f1(-w / 2)} y={-17} width={f1(w)} height={34} rx={17} fill={col} fillOpacity={0.16 + 0.1 * gold} stroke={col} strokeWidth={1.5} />
      <path d={starPath(-w / 2 + 19, 0, 8 + 3 * gold)} fill={col} />
      <text x={f1(-w / 2 + 33)} y={6.5} fontSize={fs} fontWeight={bold ? 700 : 500} fill={bold ? C.goldL : C.cream} fontFamily={SANS}>{name}</text>
      {count > 1 ? (
        <g transform={`translate(${f1(w / 2 - 4)} -16)`}>
          <circle r={12} fill={C.gold} />
          <text y={4.5} textAnchor="middle" fontSize={12} fontWeight={700} fill={C.ink} fontFamily={MONO}>{`×${count}`}</text>
        </g>
      ) : null}
      {alias && aliasO > 0 ? (
        <text y={44} textAnchor="middle" fontSize={15} fill={C.lav} opacity={aliasO.toFixed(3)} fontFamily={SANS}>{alias}</text>
      ) : null}
    </g>
  );
};

export const Tokens: React.FC<{t: number}> = ({t}) => {
  if (t < B.lampA || t > B.outA + 1.2) return null;
  const order = TOKENS.map((_, k) => k).sort((a, b) => Number(entityOf(a) === HERO_E) - Number(entityOf(b) === HERO_E));
  return (
    <g>
      {order.map((k) => {
        const st = tokState(k, t);
        if (!st.show || st.o <= 0.004) return null;
        const ei = entityOf(k);
        let gold = 0;
        let scale = 1;
        let count = 0;
        let aliasO = 0;
        if (st.lead) {
          const et = entityTimes(ei);
          gold = seg(t, et.gold, et.gold + 0.35);
          scale = 1 + (ei === HERO_E ? 0.25 : ei === KUMA_E ? 0.1 : 0) * eio(gold);
          count = mergedCount(ei, t);
          aliasO = ALIAS_LABEL[ei] ? seg(t, et.alias, et.alias + 0.4) : 0;
        }
        const o = st.o * focusDim(k, t);
        return <TokenPill key={k} x={st.x} y={st.y} name={tokName(k)} type={tokType(k)} gold={gold} scale={scale} o={o} count={count} alias={ALIAS_LABEL[ei]} aliasO={aliasO} />;
      })}
    </g>
  );
};
