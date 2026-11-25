/**
 * Ch2Camp · 回答（第 27 轮第 5 步，62.2–66.6 s）：照 ch2_concept/camp24.py 的 draw_bubble（F11 · 1:04.8）。
 *  - 62.25–63.0 s 答案珠跟着镜头从右眼里出来（越出越大，在画面里往右上走），落到火堆上方；珠上已经亮着「莫贺延碛」（59.2 s 破水时出的）
 *  - 63.0–63.25 s 珠压扁成暖色半透明的胶囊，围着「莫贺延碛」往两边长（往右长得多）
 *  - 63.25–64.45 s 流式出完整句（像大模型出字：一个字约 0.035 s，句读多停约 0.06 s），刚出的字白热、慢慢变凉；出处珠 ①② 在各自分句写完时落下；
 *    光标「·」跟着最新的字走，写完在句尾呼吸
 *  - 64.8 s 每样都和 F11 一样（字都凉了，光标、珠、气泡都在原处）
 *  - 65.2–65.75 s 气泡连字缩成火堆上空的一粒暖光，之后这粒光往上升，66.6 s 落到收尾宽景里它的位置（Ch2Bookend 的 ember）
 * 气泡挂在火的深度（4.22 m）；镜头退得快，离得近时气泡在屏幕上的大小封顶在 F11 的 1.25 倍，看着像气泡慢慢长到原来的大小
 */
import {CX, F, HOR, camAt, sstep} from './model';
import type {BlobDraw, GlyphDraw} from './question';

export type AItem = {
  kind: 'glyph' | 'bead' | 'cursor'; ch?: string; x: number; y: number; size?: number; gold?: number; line: number;
  rect?: [number, number, number, number]; origin?: [number, number]; erect?: [number, number, number, number]; eorigin?: [number, number]; rr?: number;
};
export type AMeta = {
  S: number; atlas: [number, number]; eatlas: [number, number]; batlas: [number, number]; shadow: number; bubble: [number, number, number, number]; items: AItem[];
  /** r32 layout (camp32_answer.py): the board's corner radius, the bead's radius when it lands, the sentence's glyph size */
  radius?: number; pearl?: {r: number}; body?: number; big?: number; npre?: number;
};
/** a premultiplied sprite (the beads): atlas rect, the sprite-local frame px of its centre, where it sits on screen and its scale */
export type SpriteDraw = {rect: [number, number, number, number]; anchor: [number, number]; cx: number; cy: number; m: number; opacity: number};
/** the capsule on its plane (keyframe px at that depth): centre, half width, half height (= its radius) */
export type BubbleDraw = {c: [number, number]; hw: number; hh: number; depth: number; opacity: number; /** its own scale (the edges, blur, glow go with it) */ scale: number;
  /** r32: the corner radius (omitted: the capsule, whose radius is hh); how much it darkens what is behind it and its warm wash
   *  (omitted: the capsule's 0.30 and 0.20 / 0.08) */ r?: number; dim?: number; wash?: [number, number]};
export type AnswerDraw = {bubble: BubbleDraw | null; glyphs: GlyphDraw[]; beads: SpriteDraw[]; img: BlobDraw[]; em: BlobDraw[]};

const Lc = (r: number, g: number, b: number): [number, number, number] => [Math.pow(r / 255, 2.2), Math.pow(g / 255, 2.2), Math.pow(b / 255, 2.2)];
const hex = (h: string) => Lc(parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16));
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const easeOutCubic = (u: number) => 1 - Math.pow(1 - clamp(u), 3);

export const A_KEY = 64.8;
/** where the bubble hangs: the fire's depth (F0b: the fire is 4.22 m away) */
export const BUBBLE_Z = 4.216;
export const A_T = {out: 62.25, land: 63.0, flat: 63.25, done: 64.45, shrink: 65.2, dot: 65.75, end: 66.6};
/** the glyphs already on the bead (「莫贺延碛」) */
const N_PRE = 4;
/** the bubble shrinks to here (keyframe px on its plane): just above the fire */
const EMBER: [number, number] = [1150, 300];
/** r29 `hang`: ①② come out of the eye hanging on the bead, as the return (Ch2Previz, F10) takes them through the window -- there
 *  ① #02 sits at 160°, ② #07 at 100°, 1.27 R from the bead's centre, radius 0.23 R. The camera turned round in the black, so here
 *  left and right swap (like the lantern's highlight): ① 20°, ② 80°. ① rides the capsule's right end as it stretches, ② stays over
 *  「延碛」; each hops into its place when its clause is written (same time and place as before, so 64.8 s is still F11) */
const HANG_DEG = [20, 80];
const HANG_R = 0.23;
const HANG_GAP = 0.04;
const HOP_ARC = 18;
/** r32: the board behind the answer -- darker and less washed than the capsule (0.30; 0.20 / 0.08) */
const BOARD_DIM = 0.62;
/** r32: the beat on the answer word before the sentence (in the stream's own units: a glyph is 0.05) */
const V32_BEAT = 0.55;
/** r32: the bead lands, and the board opens, inside the frame: its top stays this far (screen px) under the frame's top while the
 *  camera is still close and low */
const TOP_MARGIN = 28;
const BOARD_WASH: [number, number] = [0.095, 0.04];

export class Answer {
  meta: AMeta;
  /** when each item comes out (s; the bead's own glyphs are there from the start) */
  tOut: number[];
  bead: {c: [number, number]; r: number};
  /** per item: which source bead it is (0 = ①, 1 = ②), −1 for the rest */
  beadNo: number[];
  /** r32 layout: a rounded board instead of the capsule; the answer word rides the bead at gPre of its size and grows as the board opens */
  v32: boolean;
  gPre: number;
  /** the sentence's glyph size (the cursor is sized by it) */
  B: number;

  constructor(meta: AMeta) {
    this.meta = meta;
    this.v32 = meta.radius !== undefined;
    this.B = meta.body ?? 39;
    let nb = 0;
    this.beadNo = meta.items.map((it) => (it.kind === 'bead' ? nb++ : -1));
    const [, y0, , y1] = meta.bubble;
    const hh = (y1 - y0) / 2;
    // the bead: a circle as tall as the capsule, around the gold 「莫贺延碛」
    const pre = meta.items.filter((it) => it.kind === 'glyph').slice(0, N_PRE);
    const gx0 = Math.min(...pre.map((g) => g.x - (g.size ?? 39) / 2)), gx1 = Math.max(...pre.map((g) => g.x + (g.size ?? 39) / 2));
    this.bead = this.v32 ? {c: [(gx0 + gx1) / 2, pre[0].y], r: meta.pearl?.r ?? hh} : {c: [(gx0 + gx1) / 2, (y0 + y1) / 2], r: hh};
    this.gPre = this.v32 ? (2 * this.bead.r * 0.8) / (gx1 - gx0) : 1;
    // the stream's rhythm: ~0.05 s a glyph, a pause after a full stop / comma, a bead or the cursor take a beat of their own
    const raw: number[] = [];
    let t = 0, n = 0;
    meta.items.forEach((it) => {
      if (n < N_PRE && it.kind === 'glyph') {
        raw.push(-1);
        n++;
        return;
      }
      raw.push(t);
      t += it.kind === 'glyph' ? (it.ch === '。' || it.ch === '，' ? 0.14 : 0.05) : 0.08;
      // r32: the answer word (and its full stop) stands alone for a beat before the sentence streams
      if (this.v32 && it.line === 0) t += V32_BEAT;
    });
    const span = Math.max(...raw);
    this.tOut = raw.map((r) => (r < 0 ? -1e9 : A_T.flat + (r / span) * (A_T.done - 0.1 - A_T.flat)));
  }

  /** eye: the 呆萌 right eye's centre (keyframe px) on the duck's plane at eyeDepth; hang (r29): ①② come out on the bead (HANG_DEG) */
  at(t: number, cam: {x: number; y: number; z: number}, pan: [number, number], eye: [number, number], eyeDepth: number, hang = false): AnswerDraw {
    const out: AnswerDraw = {bubble: null, glyphs: [], beads: [], img: [], em: []};
    if (t < A_T.out) return out;
    // (PIL fills a rounded rectangle up to and including its end coordinate: in F11 the capsule reaches a quarter px further right / down)
    const [bx0, by0, bx1, by1] = [this.meta.bubble[0], this.meta.bubble[1], this.meta.bubble[2] + 0.25, this.meta.bubble[3] + 0.25];
    const hh = (by1 - by0) / 2;
    const S0 = this.bead.c;
    // ---- where the bubble is: a keyframe point q (laid out in F11's capsule) goes to A + (q - S0) s on a plane at `depth`
    let A: [number, number] = [S0[0], S0[1]], s = 1, depth = BUBBLE_Z;
    let cB: [number, number] = [(bx0 + bx1) / 2, (by0 + by1) / 2], hw = (bx1 - bx0) / 2;
    // r32: the bead's own radius, the board's half height and corner radius as it opens (the capsule: all three are hh)
    const v32 = this.v32, R = v32 ? this.bead.r : hh, B = this.B;
    let hhN = hh, rad = v32 ? this.meta.radius! : hh;
    if (t < A_T.land) {
      // out of the eye (its centre, the duck's depth) to above the fire: it stays between the camera and the eye at first (the camera
      // backs off slowly to begin with), then goes out to the fire's depth; on screen it starts ~18 px across and grows to its landed size
      const u = sstep(A_T.out, A_T.land, t);
      depth = Math.max(eyeDepth + (BUBBLE_Z - eyeDepth) * u, cam.z + 0.6 * (eyeDepth - cam.z));
      // on screen it goes from the eye to where its landing place shows now (so it stays in view while the camera, still low and close,
      // backs off); that screen point, put on the bead's plane at `depth`, is its keyframe position
      const toScr = (x: number, y: number, dd: number, cm: {x: number; y: number; z: number}, pn: [number, number]) => {
        const zr = Math.max(0.02, dd - cm.z);
        return [CX + (x - CX) * (dd / zr) - (F * cm.x) / zr + pn[0], HOR + (y - HOR) * (dd / zr) + (F * cm.y) / zr + pn[1]];
      };
      // (the landing place is behind the camera at first: aim at where it will show when the bead lands)
      const landCam = camAt(A_T.land);
      const e0 = toScr(eye[0], eye[1], eyeDepth, cam, pan), e1 = toScr(S0[0], S0[1], BUBBLE_Z, landCam.c, landCam.pan);
      if (v32) e1[1] = Math.max(e1[1], TOP_MARGIN + R * Math.min(BUBBLE_Z / Math.max(0.05, BUBBLE_Z - landCam.c.z), 1.25));
      const sx = e0[0] + (e1[0] - e0[0]) * u, sy = e0[1] + (e1[1] - e0[1]) * u;
      const zr = Math.max(0.02, depth - cam.z);
      A = [CX + ((sx - pan[0] - CX) * zr + F * cam.x) / depth, HOR + ((sy - pan[1] - HOR) * zr - F * cam.y) / depth];
      const kNow = depth / Math.max(0.02, depth - cam.z);
      const rLand = R * Math.min(BUBBLE_Z / Math.max(0.05, BUBBLE_Z - cam.z), 1.25);
      s = (18 + (rLand - 18) * u) / (R * kNow);
      cB = S0;
      hw = R;
      hhN = R;
      rad = R;
    } else if (t < A_T.flat) {
      // the bead flattens into the capsule around 「莫贺延碛」 (its ends go out to F11's)
      const u = sstep(A_T.land, A_T.flat, t);
      const l = S0[0] - R + (bx0 - (S0[0] - R)) * u, r = S0[0] + R + (bx1 - (S0[0] + R)) * u;
      if (v32) {
        // r32: it opens into the board on all four sides, the corners easing from the bead's round to the board's 70 px
        const tp = S0[1] - R + (by0 - (S0[1] - R)) * u, bt = S0[1] + R + (by1 - (S0[1] + R)) * u;
        cB = [(l + r) / 2, (tp + bt) / 2];
        hhN = (bt - tp) / 2;
        rad = R + (this.meta.radius! - R) * u;
      } else cB = [(l + r) / 2, S0[1]];
      hw = (r - l) / 2;
    }
    const k = depth / Math.max(0.02, depth - cam.z);
    if (t >= A_T.land) s = Math.min(1, 1.25 / k);
    if (v32 && t >= A_T.land && t < A_T.shrink) {
      const zr0 = Math.max(0.02, depth - cam.z);
      const top = HOR + (A[1] + (cB[1] - hhN - S0[1]) * s - HOR) * k + (F * cam.y) / zr0 + pan[1];
      if (top < TOP_MARGIN) A = [A[0], A[1] + (TOP_MARGIN - top) / k];
    }
    if (t > A_T.shrink) {
      const u = sstep(A_T.shrink, A_T.dot, t);
      A = [S0[0] + (EMBER[0] - S0[0]) * u, S0[1] + (EMBER[1] - S0[1]) * u];
      s *= 1 - u;
    }
    const map = (x: number, y: number) => {
      const qx = A[0] + (x - S0[0]) * s, qy = A[1] + (y - S0[1]) * s;
      const zr = Math.max(0.02, depth - cam.z);
      return {x: CX + (qx - CX) * (depth / zr) - (F * cam.x) / zr + pan[0], y: HOR + (qy - HOR) * (depth / zr) + (F * cam.y) / zr + pan[1]};
    };
    if (s > 0.004) {
      const cc = [A[0] + (cB[0] - S0[0]) * s, A[1] + (cB[1] - S0[1]) * s] as [number, number];
      // r32: the board is a darker glass than the capsule (the gold answer word has to stand on it), opening up as the bead becomes the board
      const uB = v32 ? sstep(A_T.land, A_T.flat, t) : 0;
      out.bubble = v32
        ? {c: cc, hw: hw * s, hh: hhN * s, r: rad * s, dim: 0.3 + (BOARD_DIM - 0.3) * uB, wash: [0.2 + (BOARD_WASH[0] - 0.2) * uB, 0.08 + (BOARD_WASH[1] - 0.08) * uB], depth, opacity: 1, scale: s}
        : {c: cc, hw: hw * s, hh: hh * s, depth, opacity: 1, scale: s};
    }
    const zs = k * s;
    const textFade = 1 - sstep(A_T.shrink, A_T.shrink + 0.3, t);
    const glyphCol = (heat: number, gold: number) => {
      const halo = Lc(255, 196, 110).map((c) => c * 0.6 * (0.34 + 0.65 * heat + 0.25 * gold) * 1.5) as [number, number, number];
      const inner = Lc(255, 236, 200).map((c) => c * 1.4 * 0.5 * (0.18 + 0.65 * heat)) as [number, number, number];
      const base = hex('#FFF5E6').map((c, j) => c * (1 - gold) + hex('#FFC870')[j] * gold);
      const hw_ = Math.min(1, heat * 0.9);
      const col = base.map((c) => (c * (1 - hw_) + hw_) * (1.2 + 0.9 * heat)) as [number, number, number];
      return {halo, inner, col};
    };
    const items = this.meta.items;
    let lastOut = -1;
    items.forEach((it, i) => {
      if (t >= this.tOut[i] && it.kind !== 'cursor') lastOut = i;
    });
    if (s > 0.004 && textFade > 0.002) {
      items.forEach((it, i) => {
        const age = t - this.tOut[i];
        if (it.kind === 'glyph') {
          if (age < 0) return;
          const pre = this.tOut[i] < 0;
          const u = pre ? 1 : clamp(age / 0.18);
          const e = easeOutCubic(u);
          // heat: white when it comes out, then cooling; all cool by F11 (the keyframe's glyphs have heat 0)
          const heat = pre ? 0 : Math.exp(-3.2 * Math.max(0, age)) * (1 - sstep(A_T.done, A_KEY, t));
          // r32: the answer word rides the bead small (gPre) and grows to its own size while the bead opens into the board
          const gp = v32 && pre ? this.gPre + (1 - this.gPre) * sstep(A_T.land, A_T.flat, t) : 1;
          const p = v32 && pre ? map(S0[0] + (it.x - S0[0]) * gp, S0[1] + (it.y - S0[1]) * gp) : map(it.x, it.y + (1 - e) * 0.22 * (it.size ?? 39));
          const c = glyphCol(heat, it.gold ?? 0);
          out.glyphs.push({
            rect: it.rect!, erect: it.erect!, anchor: [it.x - it.origin![0], it.y - it.origin![1]], eanchor: [it.x - it.eorigin![0], it.y - it.eorigin![1]],
            cx: p.x, cy: p.y, m: zs * (0.9 + 0.1 * e) * gp, rot: 0, halo: c.halo, inner: c.inner, col: c.col, opacity: clamp(u * 1.6) * textFade,
          });
        } else if (it.kind === 'bead') {
          if (age < 0 && !hang) return;
          const rr = it.rr ?? 12.09;
          const bounce = age > 0.18 ? Math.sin(Math.PI * clamp((age - 0.18) / 0.17)) * 3 : 0;
          let p: {x: number; y: number}, o: number, k = 1;
          if (!hang) {
            // the source bead drops into its place at the end of its clause, with a small bounce
            const u = clamp(age / 0.35);
            const drop = -(1 - easeOutCubic(u)) * 26 + bounce;
            p = map(it.x, it.y + drop);
            o = clamp(u * 3) * textFade;
          } else {
            // r29: it has been hanging on the bead since it came out of the eye; on the capsule ① rides the right end, ② stays over 「延碛」;
            // it shrinks from the return's size (0.23 of the bead) to F11's while the bead flattens, then hops into its place
            const u2 = sstep(A_T.land, A_T.flat, t);
            const no = this.beadNo[i], th = (HANG_DEG[no] * Math.PI) / 180;
            let rB: number, hx: number, hy: number;
            if (!v32) {
              rB = hh * HANG_R * (1 - u2) + rr * u2;
              const d = hh + rB + HANG_GAP * hh;
              const ox = no === 0 ? cB[0] + hw - hh : S0[0], oy = no === 0 ? cB[1] : S0[1];
              hx = ox + d * Math.cos(th);
              hy = oy - d * Math.sin(th);
            } else {
              // r32: ① rides the board's top-right corner as it opens; ② stays over the answer word and ends up on the top edge
              rB = R * HANG_R * (1 - u2) + rr * u2;
              if (no === 0) {
                const d = rad + rB + HANG_GAP * R;
                hx = cB[0] + hw - rad + d * Math.cos(th);
                hy = cB[1] - hhN + rad - d * Math.sin(th);
              } else {
                const d = R + rB + HANG_GAP * R;
                const yp = S0[1] - d * Math.sin(th), yb = cB[1] - hhN - rB - HANG_GAP * R;
                hx = S0[0] + d * Math.cos(th);
                hy = yp + (yb - yp) * u2;
              }
            }
            const u = clamp(age / 0.35);
            if (age < 0) {
              p = map(hx, hy);
              k = rB / rr;
            } else if (u < 1) {
              const e = easeOutCubic(u);
              p = map(hx + (it.x - hx) * e, hy + (it.y - hy) * e - Math.sin(Math.PI * u) * HOP_ARC + bounce);
            } else p = map(it.x, it.y + bounce);
            o = textFade;
          }
          out.beads.push({rect: it.rect!, anchor: [it.x - it.origin![0], it.y - it.origin![1]], cx: p.x, cy: p.y, m: zs * k, opacity: o});
          const a1 = Lc(255, 170, 70), a2 = Lc(255, 160, 60);
          out.em.push({x: p.x, y: p.y, sg: rr * 1.6 * zs * k, r: a1[0], g: a1[1], b: a1[2], amp: 0.5 * o});
          out.em.push({x: p.x, y: p.y, sg: rr * 4.0 * zs * k, r: a2[0], g: a2[1], b: a2[2], amp: 0.1 * o});
        } else if (it.kind === 'cursor') {
          if (t < A_T.flat - 0.05) return;
          // while writing: just right of the newest item; then its F11 place, breathing (1 at F11)
          let x = it.x, y = it.y;
          const done = t >= this.tOut[i];
          if (!done && lastOut >= 0) {
            const L = items[lastOut];
            x = L.x + (L.kind === 'glyph' ? (L.size ?? 39) * 0.5 + B * 0.24 : B * 0.6);
            y = L.y + (L.kind === 'glyph' ? B * 0.08 : 0);
          }
          const breathe = done ? 1 + 0.35 * Math.sin(2 * Math.PI * 1.2 * (t - A_KEY)) * sstep(this.tOut[i], this.tOut[i] + 0.3, t) : 1;
          const o = sstep(A_T.flat - 0.05, A_T.flat + 0.05, t) * textFade * breathe;
          const p = map(x, y);
          const w = Lc(255, 255, 255), c1 = Lc(255, 226, 168), c2 = Lc(255, 190, 110);
          out.img.push({x: p.x, y: p.y, sg: B * 0.07 * zs, r: w[0], g: w[1], b: w[2], amp: 3.0 * o});
          out.img.push({x: p.x, y: p.y, sg: B * 0.16 * zs, r: c1[0], g: c1[1], b: c1[2], amp: 0.9 * o});
          out.em.push({x: p.x, y: p.y, sg: B * 0.5 * zs, r: c2[0], g: c2[1], b: c2[2], amp: 0.35 * o});
        }
      });
    }
    return out;
  }

  /** the warm dot the bubble became (65.6–66.6 s): it rises to where the closing wide shot has it (Ch2Bookend's ember); screen px + opacity.
   *  Drawn over everything (the camp's sky gives way to chapter 1's while we pull back, and chapter 1's parts lie over the camp) */
  emberAt(t: number, cam: {x: number; y: number; z: number}, pan: [number, number], end: {x: number; y: number; z: number}): {x: number; y: number; o: number} | null {
    if (t < A_T.dot - 0.15 || t >= A_T.end) return null;
    const u = sstep(A_T.dot - 0.15, A_T.end, t);
    const start = {x: ((EMBER[0] - CX) * BUBBLE_Z) / F, y: (-(EMBER[1] - HOR) * BUBBLE_Z) / F, z: BUBBLE_Z};
    const w = {x: start.x + (end.x - start.x) * u, y: start.y + (end.y - start.y) * u, z: start.z + (end.z - start.z) * u};
    const zr = w.z - cam.z;
    if (zr < 0.05) return null;
    return {x: CX + (F * (w.x - cam.x)) / zr + pan[0], y: HOR - (F * (w.y - cam.y)) / zr + pan[1], o: sstep(A_T.dot - 0.15, A_T.dot + 0.05, t)};
  }
}
