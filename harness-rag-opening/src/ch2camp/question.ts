/**
 * Ch2Camp · 问题逐字飞（第 27 轮续三）：照 ch2_concept/camp24.py 的 draw_question —— 字从用户头上的光标逐个冒出来，
 * 顺着同一条弧（用户头上 → 越过火堆 → 小黄鸭右眼）飞过去，像火星一样热、慢慢变凉。字形贴图是 camp27_glyphs.py 出的（F0b 里的大小、倾角）。
 *
 * 3.0 s（T_KEY）每个字的位置、大小、倾角、热度，火屑、尾迹、光线、光标都和 F0b 一样。其余时刻：
 *  - 字流：弧上的速度 v(s) = κ · size(s)。字近大远小，近处飞得快，透视一致；F0b 的字距也是 size 的比例（逗号前后紧一点），
 *    所以每个字都从光标（弧的起点）顺着字流出来，字距一路不变形；冒出的节奏由 F0b 的字距定（约 0.1 s 一个字，逗号快一点）
 *  - 热度：F0b 是 exp(−0.42 × 晚出几个字)。热度按时间凉 exp(−λ (t − t_hot))，t_hot,i = 3.0 − 0.42 (13 − i) / λ；
 *    κ 取得让平均冒出间隔正好是 0.42 / λ，于是每个字冒出后白热约 0.4 s（走到离光标约 220 px），再慢慢变凉
 *  - 火屑跟字流漂，从光标出来；光线跟着最前面的「唐」往前长；光标在每个字冒出时一闪
 *  - 第 4 步：3.2 s 小黄鸭接住，字流慢下来（约一半），字一个个进右眼，「？」5.85 s 最后进去；弧的最后一段字离开文字斜面，
 *    落到眼睛本身（小黄鸭那层的深度、圆眼的中心），一边缩小一边钻进瞳孔；镜头推过去时，跑到镜头后面的字和光点不画
 */
import {CATCH, CX, DUCK_Z, EYE_PX, F, HOR} from './model';
import {T_KEY} from './motion';

export type QGlyph = {
  ch: string; x: number; y: number; s: number; t: number; size: number; heat: number; tilt: number; gold: number;
  /** atlas rect (S-res texels), the mask's top-left in frame px; the emissive mask's rect (half-res texels) and top-left (frame px) */
  rect: [number, number, number, number]; origin: [number, number]; erect: [number, number, number, number]; eorigin: [number, number];
};
export type QMeta = {S: number; atlas: [number, number]; eatlas: [number, number]; shadow: number; glyphs: QGlyph[]};
/** a gaussian dot (screen px): img = in the colour pass (supersampled like camp24's 2x canvas), em = in the half-res emissive pass */
export type BlobDraw = {x: number; y: number; sg: number; r: number; g: number; b: number; amp: number};
export type GlyphDraw = {
  rect: [number, number, number, number]; erect: [number, number, number, number];
  /** sprite-local frame px of the glyph centre (from the mask's / the emissive mask's top-left) */
  anchor: [number, number]; eanchor: [number, number];
  cx: number; cy: number; m: number; rot: number;
  halo: [number, number, number]; inner: [number, number, number]; col: [number, number, number]; opacity: number;
};
export type QuestionDraw = {dust: BlobDraw[]; glyphs: {g: GlyphDraw; trail: BlobDraw[]}[]; thread: BlobDraw[]; threadEm: BlobDraw[]; cursor: BlobDraw[]; cursorEm: BlobDraw[]};

const Lc = (r: number, g: number, b: number): [number, number, number] => [Math.pow(r / 255, 2.2), Math.pow(g / 255, 2.2), Math.pow(b / 255, 2.2)];
const hex = (h: string) => Lc(parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16));
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const sstep = (a: number, b: number, x: number) => {
  const u = clamp((x - a) / (b - a));
  return u * u * (3 - 2 * u);
};
const easeOutCubic = (u: number) => 1 - Math.pow(1 - clamp(u), 3);

/** heat decay (1/s) */
export const Q_LAMBDA = 4.0;
/** the 「？」 goes into the eye then (ch2_design §4: 4.2–6.0 s, the words go in one by one, the 「？」 last) */
export const Q_LAST_IN = 5.85;
/** the catch slows the stream over SLOW s */
const SLOW = 0.4;
/** the text plane: depth 2.2 m at x 1604 (over the user's head) → 4.6 m at x 875 (the duck's eye); the same as the text layer's 'tilt' */
const TILT = [1604, 2.2, 875, 4.6];
const tiltDepth = (x: number) => TILT[1] + (TILT[3] - TILT[1]) * clamp((TILT[0] - x) / (TILT[0] - TILT[2]));

export class Question {
  ctrl: [number, number][];
  ts: Float64Array;
  px: Float64Array;
  py: Float64Array;
  seg: Float64Array;
  gx: Float64Array;
  gy: Float64Array;
  Ltot: number;
  /** Φ(s) = ∫ ds / size(s) on a 0.5 px grid from S0 */
  phi: Float64Array;
  kappa: number;
  /** the stream's speed after the catch, as a share of the speed at 3.0 s */
  gCatch: number;
  glyphs: (QGlyph & {phi0: number; tHot: number; tEmit: number})[];
  dust: {phi0: number; n: number; sg: number; amp: number; s0: number; k: number}[];

  static readonly S0 = -600;
  static readonly DS = 0.5;

  constructor(arc: [number, number][], meta: QMeta, dust: [number, number, number, number][], arcLen: number) {
    this.ctrl = arc;
    const n = 2001;
    this.ts = new Float64Array(n);
    this.px = new Float64Array(n);
    this.py = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      const t = i / (n - 1);
      this.ts[i] = t;
      const [x, y] = this.cubic(t);
      this.px[i] = x;
      this.py[i] = y;
    }
    this.seg = new Float64Array(n);
    for (let i = 1; i < n; i++) this.seg[i] = this.seg[i - 1] + Math.hypot(this.px[i] - this.px[i - 1], this.py[i] - this.py[i - 1]);
    this.Ltot = this.seg[n - 1];
    if (Math.abs(this.Ltot - arcLen) > 1e-3) console.warn('Ch2Camp question: arc length', this.Ltot, 'vs', arcLen);
    this.gx = new Float64Array(n);
    this.gy = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      const a = Math.max(0, i - 1), b = Math.min(n - 1, i + 1);
      const h = i === 0 || i === n - 1 ? 1 : 2;
      this.gx[i] = (this.px[b] - this.px[a]) / h;
      this.gy[i] = (this.py[b] - this.py[a]) / h;
    }
    // Φ over [S0, Ltot + 300]
    const m = Math.ceil((this.Ltot + 300 - Question.S0) / Question.DS) + 1;
    this.phi = new Float64Array(m);
    for (let i = 1; i < m; i++) {
      const s = Question.S0 + (i - 0.5) * Question.DS;
      this.phi[i] = this.phi[i - 1] + Question.DS / this.size(s);
    }
    const G = meta.glyphs;
    const nG = G.length;
    // κ: the glyphs come out of the cursor on average 0.42 / λ s apart (F0b's heat steps)
    this.kappa = (this.Phi(G[0].s) - this.Phi(G[nG - 1].s)) / ((0.42 * (nG - 1)) / Q_LAMBDA);
    const phiC = this.Phi(0);
    this.glyphs = G.map((g, i) => {
      const phi0 = this.Phi(g.s);
      return {...g, phi0, tHot: T_KEY - (0.42 * (nG - 1 - i)) / Q_LAMBDA, tEmit: T_KEY - (phi0 - phiC) / this.kappa};
    });
    this.dust = dust.map(([u, nn, sg, amp], k) => ({phi0: this.Phi(u * this.Ltot), s0: u * this.Ltot, n: nn, sg, amp, k}));
    // the catch: after 3.2 s the stream runs at gCatch of its speed, so that the 「？」 reaches the end of the arc at Q_LAST_IN
    const need = (this.Phi(this.Ltot) - this.glyphs[nG - 1].phi0) / this.kappa;
    this.gCatch = (need - (CATCH - T_KEY) - SLOW / 2) / (Q_LAST_IN - CATCH - SLOW / 2);
  }

  /** the stream's clock: seconds of flow at the 3.0 s speed since 3.0 s */
  flowT(t: number) {
    if (t <= CATCH) return t - T_KEY;
    const a = Math.min(t, CATCH + SLOW) - CATCH, u = a / SLOW;
    // speed g = gCatch + (1 − gCatch)(1 − smoothstep): its integral in closed form
    return CATCH - T_KEY + this.gCatch * (t - CATCH) + (1 - this.gCatch) * (a - SLOW * (u * u * u - (u * u * u * u) / 2));
  }
  /** the end of the arc: the last ENTER px leave the text plane for the eye (its centre, the duck's depth); they shrink into the pupil */
  static readonly ENTER = 45;
  toward(x: number, y: number, s: number, t: number): {x: number; y: number; d: number; e: number} {
    // (only after the catch: at 3.0 s everything stays where F0b has it, the dust and the thread run to the end of the arc there)
    const e = sstep(CATCH, 4.2, t) * sstep(this.Ltot - Question.ENTER, this.Ltot, s);
    const d0 = tiltDepth(x);
    return {x: x + (EYE_PX[0] - x) * e, y: y + (EYE_PX[1] - y) * e, d: d0 + (DUCK_Z - d0) * sstep(0.6 * this.Ltot, this.Ltot, s), e};
  }
  /** the words still on their way in, as glints on the arc reflected in the eye: [position 0..1 (near the rim → the middle), brightness] */
  eyeGlints(t: number): [number, number][] {
    const out: [number, number][] = [];
    const s0 = 560;
    this.glyphs.forEach((g, i) => {
      const {s, tau} = this.glyphS(i, t);
      if (tau < 0 || s <= s0 || s >= this.Ltot) return;
      const v = (s - s0) / (this.Ltot - s0);
      const heat = Math.min(1, Math.exp(-Q_LAMBDA * (t - g.tHot)));
      out.push([v, 0.22 * (0.5 + 0.5 * heat) * sstep(0, 0.12, v) * (1 - sstep(0.85, 1, v))]);
    });
    return out.slice(-8);
  }
  /** the share of the words not yet in the eye */
  wordsOut(t: number) {
    let n = 0;
    this.glyphs.forEach((_, i) => {
      if (this.glyphS(i, t).s < this.Ltot) n++;
    });
    return n / this.glyphs.length;
  }

  cubic(t: number): [number, number] {
    const [[x0, y0], [x1, y1], [x2, y2], [x3, y3]] = this.ctrl;
    const u = 1 - t;
    return [u ** 3 * x0 + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t ** 3 * x3, u ** 3 * y0 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t ** 3 * y3];
  }
  /** camp24.size_at */
  size(s: number) {
    return 64 - 33 * Math.pow(clamp(s / this.Ltot), 0.9);
  }
  Phi(s: number) {
    const f = (s - Question.S0) / Question.DS;
    const i = Math.max(0, Math.min(this.phi.length - 2, Math.floor(f)));
    return this.phi[i] + (this.phi[i + 1] - this.phi[i]) * (f - i);
  }
  PhiInv(p: number) {
    let lo = 0, hi = this.phi.length - 1;
    if (p <= this.phi[0]) return Question.S0;
    if (p >= this.phi[hi]) return Question.S0 + hi * Question.DS;
    while (hi - lo > 1) {
      const mid = (lo + hi) >> 1;
      if (this.phi[mid] <= p) lo = mid;
      else hi = mid;
    }
    return Question.S0 + (lo + (p - this.phi[lo]) / (this.phi[hi] - this.phi[lo])) * Question.DS;
  }
  /** np.interp(s, seg, ts) */
  tAt(s: number) {
    if (s <= 0) return 0;
    if (s >= this.Ltot) return 1;
    let lo = 0, hi = this.seg.length - 1;
    while (hi - lo > 1) {
      const mid = (lo + hi) >> 1;
      if (this.seg[mid] <= s) lo = mid;
      else hi = mid;
    }
    return this.ts[lo] + ((this.ts[hi] - this.ts[lo]) * (s - this.seg[lo])) / (this.seg[hi] - this.seg[lo]);
  }
  grad(t: number): [number, number] {
    const j = Math.min(2000, Math.max(0, Math.floor(t * 2000)));
    return [this.gx[j], this.gy[j]];
  }
  /** camp24: the glyph leans with the direction of flight */
  tiltAt(t: number) {
    const [gx, gy] = this.grad(t);
    const ang = (Math.atan2(-gy, -gx) * 180) / Math.PI;
    return Math.abs(ang) < 90 ? -ang * 0.22 : 0;
  }

  /** where glyph i is on the arc at time t (arc length px; < 0 = still in the cursor) and how long since it came out (s) */
  glyphS(i: number, t: number): {s: number; tau: number} {
    const g = this.glyphs[i];
    return {s: this.PhiInv(g.phi0 + this.kappa * this.flowT(t)), tau: t - g.tEmit};
  }

  at(t: number, cam: {x: number; y: number; z: number}, pan: [number, number]): QuestionDraw {
    // keyframe px + depth -> screen; near = how far in front of the camera (fades out the last 12 cm, nothing behind)
    const projD = (x: number, y: number, d: number) => {
      const zr = Math.max(0.01, d - cam.z), k = d / zr;
      return {x: CX + (x - CX) * k - (F * cam.x) / zr + pan[0], y: HOR + (y - HOR) * k + (F * cam.y) / zr + pan[1], k, near: clamp((d - cam.z - 0.03) / 0.12)};
    };
    // (ks = the size factor for light dots: they follow the push only up to 8x, else they balloon into a smear in the pupil;
    //  fin = how far a dot has gone into the eye: the dust and the thread fade there)
    const proj = (x: number, y: number, s: number) => {
      const w = this.toward(x, y, s, t);
      const q = projD(w.x, w.y, w.d);
      return {...q, ks: Math.min(q.k, 8), fin: 1 - 0.85 * w.e};
    };
    const flow = this.kappa * this.flowT(t);
    const out: QuestionDraw = {dust: [], glyphs: [], thread: [], threadEm: [], cursor: [], cursorEm: []};
    // the leading glyph ('唐'): the thread and the dust don't run ahead of it by much
    const lead = this.glyphS(0, t);
    const sLead = lead.tau < 0 ? -1e9 : lead.s;
    // ---- ember dust along the arc, drifting with the stream
    const cDust = Lc(255, 190, 110);
    for (const d of this.dust) {
      const s = this.PhiInv(d.phi0 + flow);
      if (s < 0 || s >= this.Ltot + 30) continue;                 // new dust comes out of the cursor (its glow hides the pop)
      const gate = clamp((sLead + 80 - s) / 30) * clamp((this.Ltot + 30 - s) / 30);
      if (gate <= 0) continue;
      const tt = this.tAt(s);
      const [x, y] = this.cubic(tt);
      const [gx, gy] = this.grad(tt);
      const nn = Math.hypot(gx, gy);
      const n = (d.n * this.size(s)) / this.size(d.s0);
      const tw = 1 + 0.5 * (Math.sin(7.3 * t + d.k * 2.39) - Math.sin(7.3 * T_KEY + d.k * 2.39));
      const p = proj(x + (-gy / nn) * n, y + (gx / nn) * n, s);
      if (p.near <= 0) continue;
      out.dust.push({x: p.x, y: p.y, sg: d.sg * p.ks, r: cDust[0], g: cDust[1], b: cDust[2], amp: d.amp * gate * Math.max(0, tw) * p.near * p.fin});
    }
    // ---- the glyphs, each with its trail
    const cTrail = Lc(255, 200, 120);
    this.glyphs.forEach((g, i) => {
      const {s, tau} = this.glyphS(i, t);
      if (tau < 0 || s >= this.Ltot) return;
      const heat = Math.min(1, Math.exp(-Q_LAMBDA * (t - g.tHot)));
      const tt = this.tAt(Math.max(0, s));
      let [x, y] = this.cubic(tt);
      const [gx, gy] = this.grad(tt);
      const nn = Math.hypot(gx, gy);
      const sz = this.size(s);
      if (g.ch === '，') {
        x -= (gx / nn) * 0.3 * sz;
        y -= (gy / nn) * 0.3 * sz;
      }
      const tilt = this.tiltAt(tt);
      const enter = clamp((this.Ltot - s) / Question.ENTER);           // 1 until the last 45 px, then shrinking into the pupil
      const pop = 0.7 + 0.3 * easeOutCubic(tau / 0.22);
      const p = proj(x, y, s);
      if (p.near <= 0) return;
      const opacity = sstep(0, 0.07, tau) * Math.min(1, 3 * enter) * p.near;
      const halo = Lc(255, 196, 110).map((c) => c * 0.6 * (0.34 + 0.65 * heat + 0.25 * g.gold) * 1.5) as [number, number, number];
      const inner = Lc(255, 236, 200).map((c) => c * 1.4 * 0.5 * (0.18 + 0.65 * heat)) as [number, number, number];
      const base = hex('#FFF5E6').map((c, j) => c * (1 - g.gold) + hex('#FFC870')[j] * g.gold);
      const hw = Math.min(1, heat * 0.9);
      const col = base.map((c) => (c * (1 - hw) + hw) * (1.2 + 0.9 * heat)) as [number, number, number];
      const gd: GlyphDraw = {
        rect: g.rect, erect: g.erect,
        anchor: [g.x - g.origin[0], g.y - g.origin[1]], eanchor: [g.x - g.eorigin[0], g.y - g.eorigin[1]],
        cx: p.x, cy: p.y, m: (sz / g.size) * pop * Math.pow(enter, 0.7) * p.k, rot: ((tilt - g.tilt) * Math.PI) / 180,
        halo, inner, col, opacity,
      };
      const trail: BlobDraw[] = [];
      for (let q = 0; q < 9; q++) {
        const t2 = Math.max(0, tt - 0.0042 * (q + 1));
        const [ex, ey] = this.cubic(t2);
        const pq = proj(ex, ey + sz * 0.34 * Math.pow(enter, 0.7), s);
        trail.push({x: pq.x, y: pq.y, sg: 0.9 * pq.ks, r: cTrail[0], g: cTrail[1], b: cTrail[2], amp: 0.22 * (1 - (q + 1) / 10) * (0.5 + heat) * opacity});
      }
      out.glyphs.push({g: gd, trail});
    });
    // ---- the light thread the words ride on: grows with the leading glyph
    const cT = Lc(255, 214, 150), cTe = Lc(255, 190, 110);
    for (let k = 0; k < 520; k++) {
      const tt = (0.985 * k) / 519;
      const s = this.seg[Math.round(tt * 2000)];
      const gate = clamp((sLead + 70 - s) / 20);
      if (gate <= 0) continue;
      const [x, y] = this.cubic(tt);
      const p = proj(x, y, s);
      if (p.near <= 0) continue;
      out.thread.push({x: p.x, y: p.y, sg: 0.9 * p.ks, r: cT[0], g: cT[1], b: cT[2], amp: (0.1 * Math.pow(1 - tt, 0.7) + 0.02) * gate * p.near * p.fin});
      out.threadEm.push({x: p.x, y: p.y, sg: 3.0 * p.ks, r: cTe[0], g: cTe[1], b: cTe[2], amp: (0.012 * (1 - tt) + 0.003) * gate * p.near * p.fin});
    }
    // ---- the cursor bead over the user's head: lights up just before the first glyph, flashes as each one comes out
    const first = this.glyphs[0].tEmit;
    let flash = 0;
    for (const g of this.glyphs) flash += Math.exp(-Math.pow((t - g.tEmit - 0.03) / 0.05, 2));
    const on = sstep(first - 0.2, first - 0.05, t);
    const breathe = t > T_KEY ? 1 + 0.25 * Math.sin(2 * Math.PI * 1.1 * (t - T_KEY)) * sstep(T_KEY, T_KEY + 0.3, t) : 1;
    const [bx, by] = this.cubic(0);
    const p = proj(bx, by, 0);
    const bk = on * (1 + 0.6 * flash) * breathe * p.near;
    if (bk > 0.001) {
      const w = Lc(255, 255, 255), c1 = hex('#FFE2A8'), c2 = Lc(255, 196, 110);
      out.cursor.push({x: p.x, y: p.y, sg: 2.2 * p.k, r: w[0], g: w[1], b: w[2], amp: 1.6 * bk});
      out.cursor.push({x: p.x, y: p.y, sg: 4.5 * p.k, r: c1[0], g: c1[1], b: c1[2], amp: 0.55 * bk});
      out.cursorEm.push({x: p.x, y: p.y, sg: 9.0 * p.k, r: c1[0], g: c1[1], b: c1[2], amp: 0.5 * bk});
      out.cursorEm.push({x: p.x, y: p.y, sg: 26.0 * p.k, r: c2[0], g: c2[1], b: c2[2], amp: 0.08 * bk});
    }
    return out;
  }
}
