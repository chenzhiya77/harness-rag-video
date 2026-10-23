/**
 * S1 解析 + S2 切片 — documents, the hero page, its structure tree and the chunk stream.
 * All in world coordinates (the world <g> carries the camera).
 */
import React from 'react';
import {lerp} from '../lib/math';
import {C, MONO, SANS, SERIF, eio, f1, lerp2, seg, tw, win} from './kit';
import {BlockKind, DOCS, DocId, HERO_BLOCKS, HERO_CHUNKS, HERO_TO_ROW, ROW_CARD, TREE_DEPTH} from './data';
import {B, PARTICLES, Rect, SKIM_Y, WIDE, blockRect, blockSeen, docBurst, docXf, explodeU, heroChunk, heroScan, heroXf, pageRect, particleAt, sepU, treeRect} from './model';
import {RowCardContent} from './Extract';

export const KIND_C: Record<BlockKind, string> = {H1: C.gold, H2: C.goldL, P: C.lav, T: C.L, I: '#8FC2FF'};
const PAPER = '#ECE7F4';
const INK = '#2B2550';
const BAR = '#A49DC8';
const sizeOf = (id: DocId) => (id === 'pdf' ? {w: 300, h: 390} : DOCS.find((d) => d.id === id)!);

const Bars: React.FC<{x: number; y: number; ws: number[]; step?: number; h?: number; fill?: string; o?: number}> = ({x, y, ws, step = 13, h = 5, fill = BAR, o = 0.8}) => (
  <g opacity={o}>
    {ws.map((w, i) => (
      <rect key={i} x={x} y={y + i * step} width={Math.max(0, w)} height={h} rx={h / 2} fill={fill} />
    ))}
  </g>
);

/** distinct looks per format (local coords, centred) */
export const DocFace: React.FC<{id: DocId; w: number; h: number}> = ({id, w, h}) => {
  const L = -w / 2;
  const T = -h / 2;
  switch (id) {
    case 'web':
      return (
        <g>
          <rect x={L} y={T} width={w} height={h} rx={8} fill={PAPER} />
          <path d={`M ${L} ${T + 26} L ${L} ${T + 8} Q ${L} ${T} ${L + 8} ${T} L ${L + w - 8} ${T} Q ${L + w} ${T} ${L + w} ${T + 8} L ${L + w} ${T + 26} Z`} fill="#D5CFE8" />
          {['#E5534B', '#F2B33D', '#3FA66B'].map((c, i) => (
            <circle key={i} cx={L + 16 + i * 14} cy={T + 13} r={4} fill={c} />
          ))}
          <rect x={L + 64} y={T + 6} width={210} height={14} rx={7} fill="#F7F5FC" />
          <text x={L + 74} y={T + 17} fontSize={9.5} fill="#6E67A0" fontFamily={MONO}>baike / 西游记</text>
          <rect x={L + 16} y={T + 40} width={118} height={92} rx={4} fill="#4C8DF6" opacity={0.2} />
          <path d={`M ${L + 22} ${T + 126} L ${L + 52} ${T + 86} L ${L + 72} ${T + 106} L ${L + 94} ${T + 78} L ${L + 128} ${T + 126} Z`} fill="#4C8DF6" opacity={0.42} />
          <circle cx={L + 110} cy={T + 58} r={8} fill="#F2B33D" opacity={0.7} />
          <text x={L + 150} y={T + 62} fontSize={21} fontWeight={700} fill={INK} fontFamily={SERIF}>西游记</text>
          <Bars x={L + 150} y={T + 78} ws={[186, 168, 180, 120]} />
          <Bars x={L + 16} y={T + 150} ws={[w - 32, w - 52, w - 40, w - 70, w - 36, w - 110, w - 60, w - 140]} />
        </g>
      );
    case 'scan':
      return (
        <g>
          <rect x={L} y={T} width={w} height={h} rx={4} fill="#D9C9A2" />
          <circle cx={L + 60} cy={T + h - 70} r={38} fill="#A88A55" opacity={0.14} />
          <circle cx={L + w - 50} cy={T + 60} r={22} fill="#A88A55" opacity={0.12} />
          <rect x={L + 10} y={T + 10} width={w - 20} height={h - 20} fill="none" stroke="#8C7444" strokeWidth={1.2} opacity={0.6} />
          {[...'三藏法师传'].map((ch, i) => (
            <text key={i} x={L + w - 32} y={T + 46 + i * 27} fontSize={20} fontFamily={SERIF} fontWeight={700} fill="#4A3418" textAnchor="middle">{ch}</text>
          ))}
          {Array.from({length: 8}, (_, i) => (
            <line key={i} x1={L + w - 66 - i * 24} x2={L + w - 66 - i * 24} y1={T + 26} y2={T + h - 34 - (i % 3) * 34} stroke="#6B5530" strokeWidth={8} strokeDasharray="8 4" opacity={0.5} />
          ))}
          <rect x={L + 22} y={T + h - 52} width={24} height={24} fill="#B8452F" opacity={0.75} />
        </g>
      );
    case 'ppt':
      return (
        <g>
          <rect x={L} y={T} width={w} height={h} rx={6} fill="#FBF8FF" />
          <path d={`M ${L} ${T + 46} L ${L} ${T + 6} Q ${L} ${T} ${L + 6} ${T} L ${L + w - 6} ${T} Q ${L + w} ${T} ${L + w} ${T + 6} L ${L + w} ${T + 46} Z`} fill="#E9814A" />
          <text x={L + 18} y={T + 31} fontSize={19} fontWeight={700} fill="#fff" fontFamily={SANS}>丝路讲座 · 译经</text>
          {[0, 1, 2].map((i) => (
            <g key={i}>
              <circle cx={L + 24} cy={T + 74 + i * 32} r={4} fill="#E9814A" />
              <rect x={L + 36} y={T + 71 + i * 32} width={[150, 128, 160][i]} height={6} rx={3} fill={BAR} />
            </g>
          ))}
          <rect x={L + 222} y={T + 60} width={118} height={124} rx={4} fill="#E9814A" opacity={0.14} />
          <polyline points={`${L + 232},${T + 164} ${L + 262},${T + 132} ${L + 290},${T + 146} ${L + 330},${T + 92}`} fill="none" stroke="#E9814A" strokeWidth={2.4} strokeDasharray="5 3" />
          <text x={L + w - 12} y={T + h - 10} fontSize={10} textAnchor="end" fill="#9A93C0" fontFamily={MONO}>07</text>
        </g>
      );
    case 'xls': {
      const cw = [28, 96, 72, 56, 88];
      const xs = cw.map((_, i) => L + cw.slice(0, i).reduce((a, b) => a + b, 0));
      const rows = [
        ['', '姓名', '生卒', '朝代', '代表作'],
        ['2', '法显', '337—422', '东晋', '《佛国记》'],
        ['3', '玄奘', '602—664', '唐', '《心经》'],
        ['4', '义净', '635—713', '唐', '《寄归传》'],
        ['5', '实叉难陀', '652—710', '唐', '《华严经》'],
        ['6', '', '', '', ''],
        ['7', '', '', '', ''],
      ];
      return (
        <g>
          <rect x={L} y={T} width={w} height={h} rx={5} fill="#FBFFFC" />
          <rect x={L} y={T} width={w} height={26} rx={5} fill="#3FA66B" />
          {['A', 'B', 'C', 'D'].map((c, i) => (
            <text key={c} x={xs[i + 1] + cw[i + 1] / 2} y={T + 18} fontSize={11} fill="#fff" textAnchor="middle" fontFamily={MONO}>{c}</text>
          ))}
          <rect x={L} y={T + 26 + 29} width={w} height={29} fill="#3FA66B" opacity={0.12} />
          {rows.map((r, ri) => (
            <g key={ri}>
              <line x1={L} x2={L + w} y1={T + 26 + (ri + 1) * 29} y2={T + 26 + (ri + 1) * 29} stroke="#BFD8C8" strokeWidth={1} />
              {r.map((v, ci) => (v ? <text key={ci} x={xs[ci] + (ci ? 8 : cw[0] / 2)} y={T + 26 + ri * 29 + 19} fontSize={ci ? 11 : 10} fill={ri === 0 ? '#3FA66B' : ci ? INK : '#9AB8A6'} fontWeight={ri === 0 ? 700 : 400} textAnchor={ci ? 'start' : 'middle'} fontFamily={ci === 2 ? MONO : SANS}>{v}</text> : null))}
            </g>
          ))}
          {xs.slice(1).map((x, i) => (
            <line key={i} x1={x} x2={x} y1={T + 26} y2={T + h} stroke="#BFD8C8" strokeWidth={1} />
          ))}
        </g>
      );
    }
    case 'doc':
      return (
        <g>
          <rect x={L} y={T} width={w} height={h} rx={6} fill={PAPER} />
          <rect x={L} y={T} width={w} height={8} fill="#3D7BE0" />
          <text x={L + 22} y={T + 46} fontSize={20} fontWeight={700} fill={INK} fontFamily={SERIF}>取经读书笔记</text>
          <Bars x={L + 22} y={T + 64} ws={[200, 230, 180]} />
          <text x={L + 22} y={T + 122} fontSize={13} fontWeight={700} fill="#3D7BE0" fontFamily={SANS}>· 高昌</text>
          <rect x={L + 20} y={T + 132} width={150} height={10} fill="#FFE27A" opacity={0.7} />
          <Bars x={L + 22} y={T + 134} ws={[240, 220, 236, 160]} />
          <text x={L + 22} y={T + 210} fontSize={13} fontWeight={700} fill="#3D7BE0" fontFamily={SANS}>· 莫贺延碛</text>
          <Bars x={L + 22} y={T + 222} ws={[236, 210, 228, 190, 120]} />
          <path d={`M ${L + w - 30} ${T + 136} q 12 18 -2 34 q -10 12 4 24`} fill="none" stroke="#E5534B" strokeWidth={2} opacity={0.7} />
        </g>
      );
    default:
      // generic pdf page (corpus filler)
      return (
        <g>
          <rect x={L} y={T} width={w} height={h} rx={6} fill={PAPER} />
          <rect x={L + 22} y={T + 28} width={w * 0.5} height={15} rx={3} fill={INK} opacity={0.75} />
          <Bars x={L + 22} y={T + 62} ws={[w - 44, w - 64, w - 50, w - 92]} />
          <rect x={L + 22} y={T + 126} width={w - 44} height={h * 0.22} rx={3} fill="#E5534B" opacity={0.14} />
          <Bars x={L + 22} y={T + 140 + h * 0.22} ws={[w - 44, w - 58, w - 46, w - 120, w - 70]} />
        </g>
      );
  }
};

export const Badge: React.FC<{w: number; h: number; color: string; text: string}> = ({w, h, color, text}) => (
  <g transform={`translate(${-w / 2 - 10} ${-h / 2 - 12})`}>
    <rect x={0} y={0} width={52} height={24} rx={6} fill={color} />
    <text x={26} y={16.5} fontSize={13} fontWeight={700} fill="#fff" textAnchor="middle" fontFamily={MONO}>{text}</text>
  </g>
);

/** scan → structure overlay → (fades as its chunks stream away) */
export const BurstFX: React.FC<{w: number; h: number; tb: number; t: number}> = ({w, h, tb, t}) => {
  if (t < tb) return null;
  const sc = seg(t, tb, tb + 0.45);
  const st = seg(t, tb + 0.4, tb + 0.75);
  const L = -w / 2;
  const T = -h / 2;
  const kinds = [C.gold, C.goldL, C.lav, C.L, C.goldL, '#8FC2FF', C.lav];
  const depth = [0, 1, 2, 2, 1, 2, 2];
  return (
    <g>
      {sc > 0 && sc < 1 ? (
        <g>
          <rect x={L} y={T + sc * h - 34} width={w} height={34} fill="url(#c1ScanG)" />
          <line x1={L - 6} x2={L + w + 6} y1={T + sc * h} y2={T + sc * h} stroke={C.gold} strokeWidth={3} />
        </g>
      ) : null}
      {st > 0 ? (
        <g opacity={st}>
          <rect x={L} y={T} width={w} height={h} rx={6} fill="#1D1752" opacity={0.93} />
          {kinds.map((kc, i) => (
            <rect key={i} x={L + w * 0.1 + depth[i] * w * 0.07} y={T + h * 0.09 + i * h * 0.125} width={w * 0.8 - depth[i] * w * 0.07} height={h * 0.085} rx={4} fill={kc} fillOpacity={0.12} stroke={kc} strokeWidth={2.2} />
          ))}
        </g>
      ) : null}
    </g>
  );
};

/** a background page that dims into the night + softens (stays opaque: no see-through pages) */
export const DimFilter: React.FC<{id: string; dim: number; blur?: number}> = ({id, dim, blur = 1.6}) => (
  <defs>
    <filter id={id} x="-8%" y="-8%" width="116%" height="124%" colorInterpolationFilters="sRGB">
      <feGaussianBlur stdDeviation={(blur * dim).toFixed(2)} />
      <feComponentTransfer>
        <feFuncR type="linear" slope={lerp(1, 0.3, dim).toFixed(3)} intercept={(0.012 * dim).toFixed(4)} />
        <feFuncG type="linear" slope={lerp(1, 0.31, dim).toFixed(3)} intercept={(0.01 * dim).toFixed(4)} />
        <feFuncB type="linear" slope={lerp(1, 0.42, dim).toFixed(3)} intercept={(0.035 * dim).toFixed(4)} />
      </feComponentTransfer>
    </filter>
  </defs>
);

const MainDoc: React.FC<{i: number; t: number}> = ({i, t}) => {
  const d = DOCS[i];
  const xf = docXf(i, t);
  if (xf.o <= 0.004) return null;
  const dim = xf.dim ?? 0;
  const fid = `c1Dim${i}`;
  return (
    <g transform={`translate(${f1(xf.x)} ${f1(xf.y)}) rotate(${xf.rot.toFixed(2)}) scale(${xf.s.toFixed(4)})`} opacity={xf.o.toFixed(3)}>
      {dim > 0.01 ? <DimFilter id={fid} dim={dim} /> : null}
      <g filter={dim > 0.01 ? `url(#${fid})` : undefined}>
        <rect x={-d.w / 2 + 7} y={-d.h / 2 + 11} width={d.w} height={d.h} rx={8} fill="#05031A" opacity={0.45} />
        <DocFace id={d.id} w={d.w} h={d.h} />
        <BurstFX w={d.w} h={d.h} tb={docBurst(i)} t={t} />
        <Badge w={d.w} h={d.h} color={d.color} text={d.badge} />
        <text x={0} y={d.h / 2 + 32} textAnchor="middle" fontSize={18} fill={C.lav} fontFamily={SANS}>{d.name}</text>
      </g>
    </g>
  );
};

// ---------------------------------------------------------------- the hero page (玄奘西行.pdf), real content per block
const tx = (x: number, y: number, s: string, fs = 11, fw = 400, fill = '#3B3566', fam = SANS, anchor: 'start' | 'middle' | 'end' = 'start') => (
  <text x={x} y={y} fontSize={fs} fontWeight={fw} fill={fill} fontFamily={fam} textAnchor={anchor}>{s}</text>
);
const HeroBlock: React.FC<{b: number; o: number}> = ({b, o}) => {
  if (o <= 0.003) return null;
  let body: React.ReactNode = null;
  if (b === 0) body = tx(16, 51, '玄奘西行', 25, 700, INK, SERIF);
  if (b === 1) body = <>{tx(16, 76, '玄奘（602—664），唐代高僧，俗姓陈，')}{tx(16, 91, '名祎。贞观初年从长安出发，西行求法，')}{tx(16, 106, '历时十七年，行程五万里。')}</>;
  if (b === 2) body = tx(16, 138, '一、出玉门关', 14, 700, '#3A2F7A');
  if (b === 3) body = <>{tx(16, 161, '出玉门关后，玄奘独行穿越莫贺延碛，')}{tx(16, 176, '四夜五日滴水未进，几近昏绝。')}</>;
  if (b === 4) {
    const cols = ['长安', '凉州', '瓜州', '玉门关', '高昌'];
    const cw = 268 / 5;
    body = (
      <g>
        {tx(16, 199, '行程表', 8.5, 400, '#6E67A0')}
        <rect x={16} y={203} width={268} height={40} fill="#F6F3FB" stroke="#B9B0D8" strokeWidth={0.8} />
        <rect x={16} y={203} width={268} height={20} fill="#3FA66B" opacity={0.16} />
        <line x1={16} x2={284} y1={223} y2={223} stroke="#B9B0D8" strokeWidth={0.8} />
        {cols.map((c, i) => (
          <g key={i}>
            {i > 0 ? <line x1={16 + i * cw} x2={16 + i * cw} y1={203} y2={243} stroke="#B9B0D8" strokeWidth={0.8} /> : null}
            {tx(16 + (i + 0.5) * cw, 217, c, 10, 500, INK, SANS, 'middle')}
            {tx(16 + (i + 0.5) * cw, 237, ['627', '627', '628', '628', '628'][i], 9, 400, '#6E67A0', MONO, 'middle')}
          </g>
        ))}
      </g>
    );
  }
  if (b === 5) body = tx(16, 268, '二、归国译经', 14, 700, '#3A2F7A');
  if (b === 6) {
    const pts = [[36, 324], [88, 313], [132, 319], [176, 301], [224, 307], [268, 293]];
    body = (
      <g>
        <rect x={16} y={278} width={268} height={62} rx={3} fill="#E4DEF0" stroke="#B9B0D8" strokeWidth={0.8} />
        <path d="M 30 334 L 54 306 L 68 320 L 86 300 L 110 334 Z" fill="#B9AEDD" opacity={0.7} />
        <path d="M 150 334 L 176 310 L 196 326 L 220 302 L 252 334 Z" fill="#B9AEDD" opacity={0.55} />
        <polyline points={pts.map((p) => p.join(',')).join(' ')} fill="none" stroke="#E5534B" strokeWidth={1.6} strokeDasharray="4 2" />
        {pts.map(([x, y], i) => (
          <circle key={i} cx={x} cy={y} r={2.4} fill="#E5534B" />
        ))}
        {tx(278, 336, '西行路线示意图', 8, 400, '#6E67A0', SANS, 'end')}
      </g>
    );
  }
  if (b === 7) body = <>{tx(16, 357, '贞观十九年，玄奘回到长安，译经 75 部、')}{tx(16, 372, '1335 卷，并口述《大唐西域记》。')}</>;
  return <g opacity={o}>{body}</g>;
};

const HeroDoc: React.FC<{t: number}> = ({t}) => {
  const h = heroXf(t);
  const d = DOCS[0];
  const o = h.o * (1 - seg(t, B.explB, B.explB + 0.8)); // the emptied page leaves (no see-through husk)
  if (o <= 0.004) return null;
  const sc = heroScan(t);
  const scanO = t > B.scanA && t < B.scanB + 0.3 ? 1 - seg(t, B.scanB, B.scanB + 0.3) : 0;
  return (
    <g transform={`translate(${f1(h.x - (d.w / 2) * h.s)} ${f1(h.y - (d.h / 2) * h.s)}) scale(${h.s.toFixed(4)})`} opacity={o.toFixed(3)}>
      <rect x={6} y={10} width={d.w} height={d.h} rx={6} fill="#05031A" opacity={0.45} />
      <rect x={0} y={0} width={d.w} height={d.h} rx={6} fill={PAPER} />
      {HERO_BLOCKS.map((_, b) => (
        <HeroBlock key={b} b={b} o={1 - seg(explodeU(b, t), 0, 0.3)} />
      ))}
      {HERO_BLOCKS.map((bk, b) => {
        const u = explodeU(b, t);
        return u > 0 ? <rect key={`s${b}`} x={bk.box[0]} y={bk.box[1]} width={bk.box[2]} height={bk.box[3]} rx={3} fill="none" stroke="#B4ACD6" strokeDasharray="3 3" strokeWidth={0.8} opacity={seg(u, 0.2, 0.6) * 0.8} /> : null;
      })}
      {scanO > 0 ? (
        <g opacity={scanO}>
          <rect x={-8} y={sc * d.h - 40} width={d.w + 16} height={40} fill="url(#c1ScanG)" />
          <line x1={-12} x2={d.w + 12} y1={sc * d.h} y2={sc * d.h} stroke={C.gold} strokeWidth={2} />
        </g>
      ) : null}
      <g transform="translate(-10 -12)">
        <rect x={0} y={0} width={42} height={19} rx={5} fill={d.color} />
        <text x={21} y={13.5} fontSize={10.5} fontWeight={700} fill="#fff" textAnchor="middle" fontFamily={MONO}>{d.badge}</text>
      </g>
      <text x={d.w / 2} y={d.h + 24} textAnchor="middle" fontSize={12.5} fill={C.lav} fontFamily={SANS}>{d.name}</text>
    </g>
  );
};

export const Docs: React.FC<{t: number}> = ({t}) => {
  if (t < B.xfA || t > 18.6) return null;
  return (
    <g>
      {DOCS.map((_, i) => (i ? <MainDoc key={i} i={i} t={t} /> : null))}
      <HeroDoc t={t} />
    </g>
  );
};

// ---------------------------------------------------------------- structure tree
const PARENT = TREE_DEPTH.map((d, b) => {
  for (let p = b - 1; p >= 0; p--) if (TREE_DEPTH[p] === d - 1) return p;
  return -1;
});
const LEAF_J = HERO_BLOCKS.map((_, b) => HERO_CHUNKS.findIndex((c) => c.b === b));

/** a block: dashed scan box on the page (u=0) → structure node card (u=1) */
const NodeCard: React.FC<{b: number; r: Rect; u: number; seen: number; o: number; tagFrom?: {x: number; y: number}}> = ({b, r, u, seen, o, tagFrom}) => {
  if (o <= 0.003) return null;
  const bk = HERO_BLOCKS[b];
  const kc = KIND_C[bk.kind];
  const cardU = seg(u, 0.25, 0.8);
  const tagW = tw(bk.label, 13.5) + 18;
  const post = {x: r.x + 10, y: r.y + r.h / 2 - 11};
  const tag = tagFrom ? lerp2(tagFrom, post, eio(seg(u, 0.05, 0.75))) : post;
  const fs = bk.kind === 'H1' ? 21 : bk.kind === 'H2' ? 18 : 16;
  return (
    <g opacity={o.toFixed(3)}>
      <rect x={f1(r.x)} y={f1(r.y)} width={f1(r.w)} height={f1(r.h)} rx={lerp(2, 8, cardU)} fill="#1D1752" fillOpacity={0.95 * cardU} stroke={kc} strokeWidth={1.6} strokeOpacity={lerp(0.95, 0.75, cardU) * seen} strokeDasharray={u < 0.5 ? '6 4' : undefined} />
      {cardU > 0.01 ? (
        <text x={f1(r.x + tagW + 22)} y={f1(r.y + r.h / 2 + fs * 0.36)} fontSize={fs} fontWeight={bk.kind[0] === 'H' ? 700 : 400} fill={C.cream} opacity={seg(u, 0.55, 0.95)} fontFamily={bk.kind === 'H1' ? SERIF : SANS}>
          {bk.tree}
        </text>
      ) : null}
      <g transform={`translate(${f1(tag.x)} ${f1(tag.y)})`} opacity={seen}>
        <rect x={0} y={0} width={tagW} height={22} rx={11} fill={kc} fillOpacity={0.2} stroke={kc} strokeWidth={1.2} />
        <text x={tagW / 2} y={15.5} fontSize={13.5} fill={kc} textAnchor="middle" fontFamily={SANS}>{bk.label}</text>
      </g>
    </g>
  );
};

export const Structure: React.FC<{t: number}> = ({t}) => {
  if (t < B.scanA || t > B.sepB + 1) return null;
  const hx = heroXf(t);
  const pageRight = hx.x + (DOCS[0].w / 2) * hx.s;
  const connO = 1 - seg(t, B.cutA, B.cutA + 0.4);
  return (
    <g>
      {connO > 0
        ? HERO_BLOCKS.map((_, b) => {
            const p = PARENT[b];
            if (p < 0) return null;
            const o = seg(Math.min(explodeU(b, t), explodeU(p, t)), 0.85, 1) * connO;
            if (o <= 0) return null;
            const rp = treeRect(p);
            const rc = treeRect(b);
            const x0 = rp.x + 22;
            const y1 = rc.y + rc.h / 2;
            return <path key={b} d={`M ${x0} ${rp.y + rp.h} L ${x0} ${y1} L ${rc.x} ${y1}`} fill="none" stroke={C.mute} strokeWidth={1.6} opacity={0.7 * o} />;
          })
        : null}
      {HERO_BLOCKS.map((bk, b) => {
        const seen = seg(t, blockSeen(b), blockSeen(b) + 0.25);
        if (seen <= 0) return null;
        if (LEAF_J[b] >= 0 && t >= B.sepA) return null;
        const head = bk.kind === 'H1' || bk.kind === 'H2';
        const o = head ? 1 - seg(t, B.sepA, B.sepA + 0.6) : 1;
        const pr = pageRect(b, t);
        return <NodeCard key={b} b={b} r={blockRect(b, t)} u={explodeU(b, t)} seen={seen} o={o} tagFrom={{x: pageRight + 10, y: pr.y}} />;
      })}
      {HERO_CHUNKS.map((c, j) => {
        const a = B.cutA + 0.15 * j;
        const g = seg(t, a, a + 0.28);
        const o = 1 - seg(t, B.sepA + 0.25, B.sepA + 0.65);
        if (g <= 0 || o <= 0) return null;
        const y = treeRect(c.b).y - 7;
        const x1 = lerp(975, 1725, eio(g));
        return (
          <g key={`bl${j}`} opacity={o}>
            <line x1={975} x2={x1} y1={y} y2={y} stroke={C.gold} strokeWidth={10} opacity={0.18} strokeLinecap="round" />
            <line x1={975} x2={x1} y1={y} y2={y} stroke={C.goldL} strokeWidth={2.2} strokeLinecap="round" />
            {g < 1 ? <circle cx={x1} cy={y} r={5} fill="#FFF6DD" /> : null}
          </g>
        );
      })}
    </g>
  );
};

// ---------------------------------------------------------------- hero chunks: tree leaf → wide chunk card → row card (or the stream)
const WideContent: React.FC<{j: number; r: Rect; o: number; t: number}> = ({j, r, o, t}) => {
  if (o <= 0.003) return null;
  const k = r.w / WIDE.w;
  const c = HERO_CHUNKS[j];
  const pulse = win(t, 14.5, 15.8, 0.25, 0.5);
  return (
    <g transform={`translate(${f1(r.x)} ${f1(r.y)}) scale(${k.toFixed(4)})`} opacity={o.toFixed(3)}>
      <text x={14} y={28} fontSize={15} fill={C.gold} fontFamily={MONO} fontWeight={700}>{c.id}</text>
      {pulse > 0 ? <rect x={58} y={12} width={tw(c.path, 14) + 14} height={22} rx={5} fill={C.gold} opacity={0.2 * pulse} /> : null}
      <text x={65} y={28} fontSize={14} fill={C.goldL} fontFamily={SANS}>{c.path}</text>
      <text x={14} y={58} fontSize={17} fill={C.cream} fontFamily={SANS}>{HERO_BLOCKS[c.b].tree}</text>
    </g>
  );
};

export const HeroChunks: React.FC<{t: number}> = ({t}) => {
  if (t < B.sepA || t >= B.rowB) return null;
  return (
    <g>
      {HERO_CHUNKS.map((c, j) => {
        const hc = heroChunk(j, t);
        if (hc.o <= 0.003) return null;
        const s = sepU(j, t);
        const r = hc.r;
        const target = HERO_TO_ROW[j];
        const k = r.w / ROW_CARD.w;
        return (
          <g key={j} opacity={hc.o.toFixed(3)}>
            {s < 1 ? <NodeCard b={c.b} r={r} u={1} seen={1} o={1 - s} /> : null}
            {s > 0 ? <rect x={f1(r.x)} y={f1(r.y)} width={f1(r.w)} height={f1(r.h)} rx={10} fill="#211946" fillOpacity={0.96} stroke={C.gold} strokeOpacity={0.7} strokeWidth={1.5} opacity={s} /> : null}
            <WideContent j={j} r={r} o={s * hc.wide} t={t} />
            {target >= 0 && hc.row > 0 ? (
              <g transform={`translate(${f1(r.x + r.w / 2)} ${f1(r.y + (ROW_CARD.h / 2) * k)}) scale(${k.toFixed(4)})`} opacity={hc.row.toFixed(3)}>
                <RowCardContent i={target} t={t} />
              </g>
            ) : null}
          </g>
        );
      })}
    </g>
  );
};

export const Particles: React.FC<{t: number}> = ({t}) => {
  if (t < 15.5 || t > 21.6) return null;
  return (
    <g>
      {PARTICLES.map((p, i) => {
        const a = particleAt(p, t);
        if (!a) return null;
        const w = 30 * p.s;
        const h = 20 * p.s;
        return (
          <g key={i}>
            {a.skim > 0.02 ? (
              // skimming the sand: a low streak of kicked-up grains behind it
              <path d={`M ${f1(a.x - w * 2.4)} ${f1(SKIM_Y + 22)} L ${f1(a.x + w * 0.3)} ${f1(SKIM_Y + 21)}`} stroke="#FFD9A0" strokeWidth={2.2} strokeLinecap="round" opacity={(0.22 * a.skim * a.o).toFixed(3)} />
            ) : null}
            <rect x={f1(a.x - w / 2)} y={f1(a.y - h / 2)} width={f1(w)} height={f1(h)} rx={3} fill={C.gold} opacity={(0.85 * a.o).toFixed(3)} />
          </g>
        );
      })}
    </g>
  );
};

