/**
 * 第二章成片 6–62.2 s（第 30 轮起）：照关键帧的画法在 GPU 上渲，运动用预演那一份；60 fps，帧号 = (t − 6) × 60。
 * 第 30 轮（续）只做了样片 11.0–16.5 s（F1 → F2，星云段的俯冲穿旋臂）：nebula.ts，数据 public/ch2final/（ch2_concept/final30_nebula.py export）。
 *   第 30 轮（续 25）接到 19.5 s（F2 → F3：出 0 号臂、滑行、刹车；F3 的 #02 / #07、字纹、拖尾、散景）。
 *   第 30 轮（续 26）接到 24.4 s（擦过 #07、命中、切片卡、读、收回、变重；F4 的画法），数据 public/ch2final/hit/，卡那一层 hitui.ts。
 *   第 30 轮（续 27）接到 26.0 s（坠落、F5 的云海和天、撞进云顶、白闪），数据 public/ch2final/fall/，云海和天 fall.ts。
 *   第 30 轮（续 28）从 6.0 s 起（侧看开场：字飞成环、点胀成星球、尘埃、蚀和钻石环），数据 public/ch2final/open/。
 * 第 30 轮（续 3）水下 49.85–57 s 块面：underframe.ts（under.ts 的 G-buffer、undershade 的着色和雾、chars.ts 的鱼、post.ts 的收尾），
 * 数据 public/ch2final/under/（ch2_concept/final30_under.py export + export_shade）。
 * 第 30 轮（续 7）回程 C 61.0–62.2 s：retframe.ts（F10 的画法按时间铺开），数据 public/ch2final/ret/（ch2_concept/final30_ret.py export）。
 * 第 30 轮（续 9）荷塘空中 43.6–49.5 s：pondframe.ts（pondair 的底子 + 荷花、金色轨迹、翠鸟、萤火；pondenv 每帧重建鸣沙山），
 *   数据 public/ch2final/pond/（ch2_concept/final30_pond.py export + export_dune）。dbg 'mb1'：只渲一个子帧（和 Python 的 --sub 1 比）。
 * 第 30 轮（续 11）荷塘正俯视 36.0–45.5 s：pondtop.ts（F7 的画法挂在世界里，44.0–45.5 s 和 pondframe 交叉淡化），数据 public/ch2final/top/（final30_top.py export）。
 * 第 30 轮（续 14）半水半天 49.19–49.95 s：halfframe.ts（空中、水下两遍按圆顶镜头的水线拼，圆顶上的水珠）；入水的特效 dive.ts（空中那遍的水花，
 *   水下那遍的鸟、气泡、轨迹、字迹云、鱼头先成形、提亮，到 50.6 s），数据 public/ch2final/dive/（final30_dive.py export）。
 * 第 30 轮（续 16）云海 ① 出云俯冲 30.0–36.0 s：cloudframe.ts（F6b / F6c 的画法沿预演的镜头：烘好的地形、叶子、星图、光柱、光圈、斜光、3D 的鸟和光尾），
 *   数据 public/ch2final/cloud/（final30_cloud.py export）。第 30 轮（续 17）33.4–35.3 s F6c 的样子往 F7 靠，35.3–36.0 s 交叉淡化进正俯视那段（pondtop.render 的 under）。
 * 第 30 轮（续 18）云海 ③ 云井化鸟 26.0–30.0 s：wellframe.ts（F6a 的云带挂在围着光柱的柱面上、月光柱、两侧近处的井壁、字迹的金带缠成鸟、
 *   翠鸟从嘴往尾成形和刹车举翅、尾巴掉字和火星、前景云絮，26.0–26.25 s 白闪退掉），数据 public/ch2final/well/（final30_well.py export）。
 * 别的时间是暗底加一行字。props：grain（颗粒，默认开；和 Python 标准答案逐像素比时关掉）；dbg（水下逐层查错：'nosilt nobub nofish nosnow nolant' 里的几项不画）。
 */
import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {loadImage} from './glu';
import {Nebula, NebData, OpenData} from './nebula';
import {HitData} from './hitui';
import {FallData} from './fall';
import {UNDER_T0, UNDER_T1, UnderFrame} from './underframe';
import {RET_T0, RET_T1, RETB_T0, RETB_T1, RetFrame} from './retframe';
import {Breach} from './breach';
import {POND_T0, POND_T1, PondFrame} from './pondframe';
import {TOP_T0, TOP_T1, TopFrame} from './pondtop';
import {Dive} from './dive';
import {HalfFrame} from './halfframe';
import {CLOUD_T0, CLOUD_T1, CloudFrame} from './cloudframe';
import {WELL_T0, WELL_T1, WellFrame} from './wellframe';
import {standOverride, topRiderOverride} from '../ch2r32/m32';
import {s4RowOverride, s9CamOverride, s9Glyphs, s9Sweep} from '../ch2r32/reads';
import {s2RowOverride, type S2Data} from '../ch2r32/s2';
import {s3Rows, type S3Data} from '../ch2r32/s3';
import {m81Rows, type M81Data} from '../ch2r32/m81';

export const FINAL_T0 = 6.0;
export const FINAL_T1 = 62.2;
export const FINAL_FPS = 60;
const SANS = '"Noto Sans SC", "Noto Sans CJK SC", sans-serif';

/** time（第 32 轮）：直接给章节时间（重排的 animatic 用，Ch2Animatic32）；不传就是 帧号 = (t − 6) × 60，和原来逐像素一样
 *  m32（第 32 轮 · 30 s 出云俯冲的运动块面）：出云俯冲换成 m32.json 的镜头和鸟、几层碎云，S7 站着朝西、起跳前下蹲；不传和原来逐像素一样
 *  s3fx（第 34 轮 · S3 穿旋臂的逆光，src/ch2r32/s3.ts；镜头是原来的）：不传和原来逐像素一样
 *  m81（第 35 轮 · 星系换成 M81 的可见光版，src/ch2r32/m81.ts）：不传和原来逐像素一样 */
export const Ch2Final: React.FC<{grain?: boolean; dbg?: string; time?: number; m32?: boolean | string; s8?: number; reads?: boolean; s2?: boolean; s2deep?: boolean; s2fx?: boolean; s3fx?: boolean; m81?: boolean}> = ({grain = true, dbg = '', time, m32 = false, s8 = 0, reads = false, s2 = false, s2deep = false, s2fx = false, s3fx = false, m81 = false}) => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const t = time ?? FINAL_T0 + frame / fps;
  // the grain's seed: the chapter frame as before; on a re-timed clock the composition's own frame (so slow stretches don't hold the grain)
  const seed60 = time === undefined ? Math.round(t * 60) : frame;
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const nebRef = useRef<Nebula | null>(null);
  const underRef = useRef<UnderFrame | null>(null);
  const retRef = useRef<RetFrame | null>(null);
  const pondRef = useRef<PondFrame | null>(null);
  const topRef = useRef<TopFrame | null>(null);
  const halfRef = useRef<HalfFrame | null>(null);
  const cloudRef = useRef<CloudFrame | null>(null);
  const wellRef = useRef<WellFrame | null>(null);
  const [ready, setReady] = useState(false);
  const [loadHandle] = useState(() => delayRender('ch2 final: load', {timeoutInMilliseconds: 120000}));
  useEffect(() => {
    let dead = false;
    (async () => {
      const [D, gb, strip, glimpse, strip2, marks, HD, sparks, ui, FD, hf, mist, glyphs, OD, oglyphs, oshadow] = await Promise.all([
        fetch(staticFile('ch2final/neb.json')).then((r) => r.json()),
        fetch(staticFile(m81 ? 'ch2final/m81/galaxy.bin' : 'ch2final/galaxy.bin')).then((r) => r.arrayBuffer()),   // r35 (m81): the new galaxy
        loadImage(staticFile('ch2final/ring_strip.png')),
        loadImage(staticFile('ch2final/glimpse.png')),
        loadImage(staticFile('ch2final/ring_strip2.png')),
        loadImage(staticFile('ch2final/marks.png')),
        fetch(staticFile('ch2final/hit/hit.json')).then((r) => r.json()),
        loadImage(staticFile('ch2final/hit/sparks.png')),
        loadImage(staticFile('ch2final/hit/ui.png')),
        fetch(staticFile('ch2final/fall/fall.json')).then((r) => r.json()),
        fetch(staticFile('ch2final/fall/hf.bin.gz')).then((r) => new Response(r.body!.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()),
        loadImage(staticFile('ch2final/fall/mist.png')),
        loadImage(staticFile('ch2final/fall/glyphs.png')),
        fetch(staticFile('ch2final/open/open.json')).then((r) => r.json()),
        loadImage(staticFile('ch2final/open/glyphs.png')),
        loadImage(staticFile('ch2final/open/shadow.png')),
      ]);
      if (dead) return;
      // r34 (s3fx): S3's backlight rim weight swapped into neb.json's rows before the nebula is built (ch2_concept/m34_s3.py)
      const S3 = s3fx ? ((await fetch(staticFile('ch2final/s3/s3.json')).then((r) => r.json())) as S3Data) : null;
      const ND0 = S3 ? s3Rows(D as NebData, S3) : (D as NebData);
      // r35 (m81): the new galaxy's exposure, gas gain 1 (rows); F5's band exposure and gas gain; the dust per channel, the glows' fade
      const M81 = m81 ? ((await fetch(staticFile('ch2final/m81/m81.json')).then((r) => r.json())) as M81Data) : null;
      const ND = M81 ? m81Rows(ND0, M81) : ND0;
      const FD0 = FD as FallData;
      const FDm: FallData = M81 ? {...FD0, band_expo: M81.band_expo, band_look: {...FD0.band_look, gas_gain: M81.band_gas_gain}} : FD0;
      if (dead) return;
      const gl = canvasRef.current!.getContext('webgl2', {antialias: false, alpha: false, preserveDrawingBuffer: true, powerPreference: 'high-performance'})!;
      nebRef.current = new Nebula(gl, ND, gb, strip, glimpse, strip2, marks, {D: HD as HitData, sparks, ui}, {D: FDm, hf, mist, glyphs},
        {D: OD as OpenData, glyphs: oglyphs, shadow: oshadow});
      if (S3) nebRef.current.s3fx = S3.fx;                           // r34 (s3fx): S3's backlight rim
      if (M81) {                                                      // r35 (m81)
        nebRef.current.kRGB = M81.kappa_rgb;
        nebRef.current.gasRes = M81.gas_res;
        if (M81.lod) nebRef.current.lod = M81.lod;                    // r35 v4: near the lens the film's own stars (galaxy.bin 'GAG4')
      }
      underRef.current = await UnderFrame.load(gl, width, height, staticFile);
      retRef.current = await RetFrame.load(gl, width, height, staticFile);
      const br = await Breach.load(gl, width, height, staticFile);      // r30 续 22: the breach and the crossing, shared
      underRef.current.setBreach(br); retRef.current.breach = br;
      pondRef.current = await PondFrame.load(gl, width, height, staticFile);
      topRef.current = await TopFrame.load(gl, width, height, staticFile, pondRef.current);
      const dive = await Dive.load(gl, width, height, staticFile);
      pondRef.current.dive = dive; underRef.current.dive = dive;
      halfRef.current = new HalfFrame(pondRef.current, underRef.current, dive);
      cloudRef.current = await CloudFrame.load(gl, width, height, staticFile, pondRef.current.ch, m32 ? {m32} : undefined);
      const M = cloudRef.current.m32;
      if (M) {                                                          // r32 m32: the stand facing the launch, the crouch before the press
        const top = topRef.current, air = pondRef.current.air;
        const stand = standOverride((tt) => top.row(tt), 31, 34, M.stand);
        top.birdOv = M.top ? topRiderOverride(stand, M.top) : stand;    // rider: the top-down stretch also takes the lens and the flying bird
        if (M.top) top.riderGlow = {env: cloudRef.current.D.bird_env, t: [35.55, 36.35]};   // and the bird keeps its glow until it lands
        air.birdOv = standOverride((tt) => air.row(tt), 19, 22, M.stand);
      }
      if (s8) {                                                         // r32 第 11 步 (s8 = 50 | 70 mm): S8 with force (ch2_concept/m32_s8.py)
        const S8 = await fetch(staticFile('ch2final/pond/s8f.json')).then((r) => r.json());
        const buf = await fetch(staticFile('ch2final/pond/' + S8.variants[String(s8)])).then((r) => new Response(r.body!.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
        const air = pondRef.current.air, top = topRef.current, prev = top.birdOv;
        air.rows = new Float32Array(buf);                               // the pose, the wings, the lens and its aim, 45.0–49.5 s
        pondRef.current.s8 = S8; dive.boost = S8.boost; dive.flash = S8.flash;
        top.birdOv = (tt: number, r: number[]) => {                     // the top-down stretch crossfades into the air until 45.5 s: same bird in both
          const o = prev ? prev(tt, r) : r;
          if (tt < 45.0 - 1e-9 || tt > 45.5 + 1e-6) return o;
          const a = air.row(tt), q = o.slice();
          for (let i = 0; i < 12; i++) q[31 + i] = a[19 + i];          // P 31–33, R 34–42 <- the air's P 19–21, R 22–30
          q[44] = a[32];                                                // spread
          return q;
        };
      }
      if (reads) {                                                      // r32 reads (src/ch2r32/reads.ts): S4's card and S9's page no longer sit still
        const neb = nebRef.current!, hd = (neb as unknown as {ui: {D: {p02: number[]}} | null}).ui;
        if (hd) neb.rowOv = s4RowOverride(hd.D.p02);
        const und = underRef.current!, fx3 = und.fx3, PG = fx3.D.page;
        fx3.s9 = s9Sweep;
        und.camOv = s9CamOverride([0, 1, 2].map((i) => (PG.PC3[0][i] + PG.PC3[1][i] + PG.PC3[2][i] + PG.PC3[3][i]) / 4));
        und.s9glyphs = (tt, c) => s9Glyphs(tt, fx3.pageQuad(tt)[0], PG.W, PG.H, PG.west, c.pos);
      }
      if (s2) {                                                         // r33 第 2 步 (s2): S2 问题成星 as the ignite / chase / gather block-in (ch2_concept/m33_s2.py)
        const S2 = (await fetch(staticFile('ch2final/s2/s2.json')).then((r) => r.json())) as S2Data;
        const neb = nebRef.current!, prev = neb.rowOv, ov = s2RowOverride(S2);
        neb.rowOv = prev ? (tt, r) => prev(tt, ov(tt, r)) : ov;
        neb.slotEdges = S2.edges;
        if (neb.open) neb.open = {...neb.open, dust: S2.dust, dust_far: S2.dust_far};   // the dust where the lens now flies (only the opening draws it)
        if (s2fx && S2.fx && S2.wake && S2.dust_near)                  // r33 第 4 步 (s2fx): the wake, the near dust, the bow shock
          neb.s2fx = {...S2.fx, wake: Float32Array.from(S2.wake), near: S2.dust_near};
        if (s2deep) {                                                   // r33 第 3 步 (s2deep): the deep-space layers (ch2_concept/m33_s2_deep.py)
          neb.appendDeep(await fetch(staticFile('ch2final/s2/deep.bin')).then((r) => r.arrayBuffer()));
          if (S2.glow) neb.glow = S2.glow;
        }
      }
      wellRef.current = await WellFrame.load(gl, width, height, staticFile, pondRef.current.ch);
      setReady(true);
      continueRender(loadHandle);
    })().catch((e) => {
      console.error(e);
      throw e;
    });
    return () => {
      dead = true;
    };
  }, []);
  const neb = nebRef.current;
  const inNeb = neb ? t >= (neb.D.keys.T0 ?? neb.D.keys.T_F1) - 1e-6 && (neb.D.keys.T_E ? t < neb.D.keys.T_E - 1e-6 : t <= (neb.D.keys.T_DROP ?? neb.D.keys.T_F2) + 1e-6) : false;   // r30 续 27: to 26.0 s (26.0 is the well's)
  const half = halfRef.current, inHalf = half ? t > half.T0 - 0.002 && t < half.T1 + 0.002 : false;   // (frames 2592–2636: some sub-frame shows both)
  const inUnder = !inHalf && t >= UNDER_T0 - 1e-6 && t <= UNDER_T1 + 1e-6;
  const inRet = (t >= RET_T0 - 1e-6 && t <= RET_T1 + 1e-6) || (t >= RETB_T0 - 1e-6 && t < RETB_T1 - 1e-6);   // r30 续 21: + 回程 B ② (the sky after the breach)
  const inTop = t >= TOP_T0 - 1e-6 && t < TOP_T1 - 1e-6;
  const inPond = !inTop && !inHalf && t >= POND_T0 - 1e-6 && t <= POND_T1 + 1e-6;
  const inCloud = t >= CLOUD_T0 - 1e-6 && t < CLOUD_T1 - 1e-6;
  const inWell = t >= WELL_T0 - 1e-6 && t < WELL_T1 - 1e-6;
  const cloudXF = cloudRef.current && inCloud ? cloudRef.current.xfW(t) : 0;    // r30 续 17: 35.3–36.0 s into the top-down stretch
  useLayoutEffect(() => {
    if (!ready || !neb) return;
    const h = delayRender('ch2 final: frame', {timeoutInMilliseconds: 120000});
    if (inNeb) {
      neb.render(t, grain, frame);
    } else if (inUnder && underRef.current) {
      underRef.current.render(t, grain, frame, dbg);
    } else if (inRet && retRef.current) {
      retRef.current.render(t, grain, frame);
    } else if (inHalf && halfRef.current) {
      halfRef.current.render(t, grain, seed60, dbg.includes('mb1') ? 1 : 0);
    } else if (inWell && wellRef.current) {
      wellRef.current.render(t, grain, seed60, dbg.includes('mb1') ? 1 : 0);
    } else if (inCloud && cloudRef.current && cloudXF > 0 && topRef.current) {
      const cl = cloudRef.current, nsub = dbg.includes('mb1') ? 1 : 0, seed = seed60;
      topRef.current.render(t, grain, seed, nsub, {draw: (out) => cl.render(t, grain, seed, nsub, out), w: cloudXF});
    } else if (inCloud && cloudRef.current) {
      cloudRef.current.render(t, grain, seed60, dbg.includes('mb1') ? 1 : 0);
    } else if (inTop && topRef.current) {
      topRef.current.render(t, grain, seed60, dbg.includes('mb1') ? 1 : 0);
    } else if (inPond && pondRef.current) {
      pondRef.current.render(t, grain, seed60, dbg.includes('mb1') ? 1 : 0);
    } else {
      const gl = neb.gl;
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.viewport(0, 0, width, height);
      gl.clearColor(7 / 255, 6 / 255, 26 / 255, 1);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.finish();
    }
    continueRender(h);
  }, [ready, t, grain, dbg]);
  return (
    <AbsoluteFill style={{background: '#07061A'}}>
      <canvas ref={canvasRef} width={width} height={height} style={{position: 'absolute', width: '100%', height: '100%'}} />
      {ready && !inNeb && !inUnder && !inRet && !inPond && !inTop && !inHalf && !inCloud && !inWell && (
        <AbsoluteFill style={{alignItems: 'center', justifyContent: 'center'}}>
          <div style={{fontFamily: SANS, fontSize: 34, color: 'rgba(230,226,255,0.7)'}}>{`${t.toFixed(2)} s · 成片还没做到这里`}</div>
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};
