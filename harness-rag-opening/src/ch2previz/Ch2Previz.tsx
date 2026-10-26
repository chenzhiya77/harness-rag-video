/**
 * 第二章 · 3D 粗模预演（26–58 s）：化鸟 → 收翅遮挡切镜 → 出云俯视匀加速 → 刹车回正 → 落叶慢推进 F7
 * → 转身 → 压弯回弹 → 顶点慢放 → 俯冲 → 入水（半水半天）→ 莲根殿堂 → 显影 → 读 → 牵丝。
 * 白模：只看镜头路径和节奏。数据：ch2_concept/previz_export.py -> public/ch2previz/（40–58 s 来自 m8，见 world8.ts）
 */
import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {AbsoluteFill, Img, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {FrameInfo, PrevizData, World, clamp, sstep} from './world';

export const PREVIZ_T0 = 26.0;
export const PREVIZ_T1 = 58.0;
const SANS = '"Noto Sans SC", "Noto Sans CJK SC", sans-serif';
const MONO = '"Liberation Mono", monospace';

const PHASES = [
  {a: 26.0, b: 29.6, label: '云中 · 化鸟 · 20 m/s', c: '#B9B2F0'},
  {a: 29.6, b: 30.2, label: '收翅提速 20 → 45 m/s · 遮挡', c: '#8A88B0'},
  {a: 30.2, b: 33.4, label: '匀加速下坠 45 → 90 m/s', c: '#7FE3FF'},
  {a: 33.4, b: 34.2, label: '刹车 + 回正', c: '#FFC46B'},
  {a: 34.2, b: 36.0, label: '跟鸟下扎 42 m/s → 落叶', c: '#FF9E7A'},
  {a: 36.0, b: 40.0, label: '慢推 20 → 14 m → F7', c: '#7CC9A0'},
  {a: 40.0, b: 43.6, label: '蔓延（续）· 慢推 14 → 11.7 m', c: '#5FAF8A'},
  {a: 43.6, b: 45.0, label: '转身 · 绕「玄奘」摆下来', c: '#9FB4E8'},
  {a: 45.0, b: 45.7, label: '压弯 · 回弹', c: '#FFC46B'},
  {a: 45.7, b: 46.6, label: '上升 · 镜头后撤抬头', c: '#FF9E7A'},
  {a: 46.6, b: 47.7, label: '顶点慢放 0.2× · 掠月', c: '#EEF3FF'},
  {a: 47.7, b: 48.1, label: '收半翅 · 压头', c: '#B9B2F0'},
  {a: 48.1, b: 49.5, label: '俯冲 · 28 → 10 mm', c: '#7FE3FF'},
  {a: 49.5, b: 50.0, label: '入水 · 半水半天（藏刀③）', c: '#4FD8FF'},
  {a: 50.0, b: 51.5, label: '入殿 · 沉到水下 3.2 m', c: '#3FA9B8'},
  {a: 51.5, b: 52.5, label: '下移 · 贴着茎降', c: '#6FC2A6'},
  {a: 52.5, b: 53.3, label: '显影', c: '#F2D59A'},
  {a: 53.3, b: 56.0, label: '读 · 马灯靠近', c: '#FFB86B'},
  {a: 56.0, b: 58.0, label: '牵丝 · 抬头', c: '#FFD27A'},
];
const BEATS = [
  {a: 26.0, b: 26.55, text: '流星从上方追进画面，比镜头快'},
  {a: 26.55, b: 27.6, text: '化鸟：字迹缠成翠鸟，张翅减速，停在上三分之一'},
  {a: 27.6, b: 29.6, text: '下扎：鸟和镜头同速下落（20 m/s），云往上流'},
  {a: 29.6, b: 29.95, text: '收翅：鸟往下沿掉，镜头下甩并提速到 45 m/s'},
  {a: 29.95, b: 30.35, text: '云遮挡里切镜头：135 mm 平视 → 28 mm 俯视'},
  {a: 30.35, b: 31.3, text: '出云：残云像光圈，从中心往外散'},
  {a: 31.3, b: 32.6, text: '匀加速下坠 45 → 90 m/s，鸟在左下肩头'},
  {a: 32.6, b: 33.4, text: '鸟提速离开肩头，斜着飞向潭心'},
  {a: 33.4, b: 34.2, text: '刹车：0.4 s 内速度减半；鸟继续扎，拉开到 20 m'},
  {a: 34.2, b: 35.3, text: '跟鸟一起下扎：鸟始终离镜头 20 m，约 6% 画宽'},
  {a: 35.3, b: 36.0, text: '一起减速：36.0 鸟张翅落叶，镜头停在 20 m'},
  {a: 36.0, b: 40.0, text: '慢推进 F7（20 m → 14 m）'},
  {a: 40.0, b: 43.6, text: '继续正俯视慢推（14 → 11.7 m），关系还亮着'},
  {a: 43.6, b: 45.0, text: '镜头绕「玄奘」摆下（半径约 10 m），鸟转身朝入水点'},
  {a: 45.0, b: 45.7, text: '茎被压弯，叶面压到离水 0.43 m；水面有了月亮倒影'},
  {a: 45.7, b: 46.6, text: '回弹抛出鸟（8.9 m/s），镜头后撤，月亮入画'},
  {a: 46.6, b: 47.7, text: '慢放 0.2×：鸟张翅掠月，47.3 三点一线，镜头退到头'},
  {a: 47.7, b: 48.1, text: '恢复正常速度，鸟收半翅压头，不转向'},
  {a: 48.1, b: 49.5, text: '俯冲：鸟顺着同一条弧扑向入水点，镜头迎上去'},
  {a: 49.5, b: 49.85, text: '半水半天：水线横在画面中间，鸟扎进水里'},
  {a: 49.85, b: 50.3, text: '镜头过水面（藏刀③）；字迹在气泡里松开，缠成鱼'},
  {a: 50.3, b: 51.5, text: '头顶是斯涅尔窗和月光柱，鱼顺着茎往下游'},
  {a: 51.5, b: 52.5, text: '贴着茎降到离泥 0.66 m，断面由远及近、转到斜看'},
  {a: 52.5, b: 53.3, text: '鱼尾一扫，淤泥散开，目录按层点亮：中心 → 8 章 → 出处'},
  {a: 53.3, b: 56.0, text: '读：马灯靠近，断面占 39% 画高'},
  {a: 56.0, b: 58.01, text: '牵丝：两根金丝朝斯涅尔窗里的 #02、#07 升上去'},
];
const KEYS = [
  {t: 27.0, id: 'F6a', img: 'f6a.jpg', win: [26.55, 27.75]},
  {t: 30.2, id: 'F6b', img: 'f6b.jpg', win: [30.2, 31.35]},
  {t: 33.4, id: 'F6c', img: 'f6c.jpg', win: [33.2, 34.25]},
  {t: 36.0, id: '落叶', img: '', win: [0, 0]},
  {t: 40.0, id: 'F7', img: 'f7.jpg', win: [39.0, 41.0]},
  {t: 47.3, id: 'F8m', img: 'f8m.svg', win: [46.8, 47.8]},
  {t: 49.5, id: 'F8w', img: 'f8w.svg', win: [49.1, 50.0]},
  {t: 51.0, id: 'F8a', img: 'f8a.svg', win: [50.5, 51.9]},
  {t: 52.9, id: 'F8r', img: 'f8r.svg', win: [52.5, 53.3]},
  {t: 54.0, id: 'F8b', img: 'f8b.svg', win: [53.4, 55.2]},
];
/** hidden cuts (藏刀): ② in the cloud, ③ at the water surface */
const CUTS = [30.0, 49.85];
const fmtT = (t: number) => `0:${t.toFixed(2).padStart(5, '0')}`;

function interp(xs: number[], ys: number[], x: number) {
  if (x <= xs[0]) return ys[0];
  for (let i = 1; i < xs.length; i++) if (x <= xs[i]) return ys[i - 1] + ((ys[i] - ys[i - 1]) * (x - xs[i - 1])) / (xs[i] - xs[i - 1]);
  return ys[ys.length - 1];
}

const Readout: React.FC<{label: string; value: string; unit: string; hi?: boolean}> = ({label, value, unit, hi}) => (
  <div style={{display: 'flex', alignItems: 'baseline', justifyContent: 'flex-end', gap: 10, height: 40}}>
    <span style={{fontFamily: SANS, fontSize: 19, color: '#9C9AC0'}}>{label}</span>
    <span style={{fontFamily: MONO, fontSize: 30, color: hi ? '#FFC46B' : '#F2F0FF', minWidth: 96, textAlign: 'right'}}>{value}</span>
    <span style={{fontFamily: SANS, fontSize: 17, color: '#9C9AC0', width: 44}}>{unit}</span>
  </div>
);

type ChartSpec = {x0: number; x1: number; y0: number; y1: number; grid: number[]; band: [number, number, string, string]; label: string};
const CH_A: ChartSpec = {x0: PREVIZ_T0, x1: 40.0, y0: 0, y1: 560, grid: [0, 200, 400], band: [360, 560, '#B9B2F0', '云层'], label: '高度 m（白 = 镜头，黄 = 翠鸟）'};
const CH_B: ChartSpec = {x0: 40.0, x1: PREVIZ_T1, y0: -5, y1: 15, grid: [-4, 0, 4, 8, 12], band: [-5, 0, '#4FD8FF', '水下'], label: '高度 m（白 = 镜头，黄 = 翠鸟 / 鱼，0 = 水面）'};

const Chart: React.FC<{t: number; spec: ChartSpec; ts: number[]; cam: number[]; bird: number[]}> = ({t, spec, ts, cam, bird}) => {
  const w = 520, h = 150, x0 = 46, y0 = 10, cw = w - x0 - 10, ch = h - 34;
  const X = (tt: number) => x0 + ((tt - spec.x0) / (spec.x1 - spec.x0)) * cw;
  const Y = (m: number) => y0 + ch - ((m - spec.y0) / (spec.y1 - spec.y0)) * ch;
  const path = (ys: number[]) => ts.map((tt, k) => `${k ? 'L' : 'M'}${X(tt).toFixed(1)},${Y(ys[k]).toFixed(1)}`).join('');
  const hc = interp(ts, cam, t), hb = interp(ts, bird, t);
  const [ba, bb, bc, bl] = spec.band;
  const top = Y(Math.max(ba, bb));
  return (
    <svg width={w} height={h} style={{position: 'absolute', right: 46, bottom: 122, background: 'rgba(11,10,28,0.55)', borderRadius: 10}}>
      <rect x={x0} y={top} width={cw} height={Y(Math.min(ba, bb)) - top} fill={bc} opacity={0.10} />
      <text x={x0 + 6} y={bb > 0 ? top + 16 : Y(Math.min(ba, bb)) - 6} fontSize={12} fill={bc} fontFamily={SANS} opacity={0.8}>{bl}</text>
      {spec.grid.map((m) => (
        <g key={m}>
          <line x1={x0} x2={x0 + cw} y1={Y(m)} y2={Y(m)} stroke={m === 0 && spec.y0 < 0 ? '#4FD8FF' : '#2A2A55'} strokeOpacity={m === 0 && spec.y0 < 0 ? 0.6 : 1} strokeWidth={1} />
          <text x={x0 - 6} y={Y(m) + 4} fontSize={11} fill="#9C9AC0" textAnchor="end" fontFamily={MONO}>{m}</text>
        </g>
      ))}
      <path d={path(cam)} stroke="#F2F0FF" strokeWidth={2} fill="none" />
      <path d={path(bird)} stroke="#FFC46B" strokeWidth={1.6} strokeDasharray="5 3" fill="none" />
      <line x1={X(t)} x2={X(t)} y1={y0} y2={y0 + ch} stroke="#FFFFFF" strokeOpacity={0.35} />
      <circle cx={X(t)} cy={Y(hc)} r={4.5} fill="#F2F0FF" />
      <circle cx={X(t)} cy={Y(hb)} r={3.5} fill="#FFC46B" />
      <text x={x0} y={h - 8} fontSize={12} fill="#9C9AC0" fontFamily={SANS}>{spec.label}</text>
    </svg>
  );
};

const Timeline: React.FC<{t: number}> = ({t}) => {
  const L = 120, R = 1800, Yb = 1012;
  const X = (tt: number) => L + ((tt - PREVIZ_T0) / (PREVIZ_T1 - PREVIZ_T0)) * (R - L);
  return (
    <svg width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0}}>
      <rect x={L - 18} y={Yb - 44} width={R - L + 36} height={92} rx={12} fill="rgba(11,10,28,0.62)" />
      {PHASES.map((p) => (
        <g key={p.a}>
          <rect x={X(p.a)} y={Yb - 7} width={X(p.b) - X(p.a) - 2} height={14} rx={3} fill={p.c} opacity={t >= p.a && t < p.b ? 0.85 : 0.3} />
        </g>
      ))}
      {KEYS.map((k) => (
        <g key={k.id}>
          <line x1={X(k.t)} x2={X(k.t)} y1={Yb - 16} y2={Yb + 16} stroke="#FFFFFF" strokeOpacity={0.7} />
          <text x={X(k.t)} y={Yb - 22} fontSize={17} fill="#F2F0FF" textAnchor="middle" fontFamily={SANS}>{k.id}</text>
          <text x={X(k.t)} y={Yb + 34} fontSize={14} fill="#9C9AC0" textAnchor="middle" fontFamily={MONO}>{k.t.toFixed(1)}</text>
        </g>
      ))}
      {CUTS.map((c) => (
        <line key={c} x1={X(c)} x2={X(c)} y1={Yb - 10} y2={Yb + 10} stroke="#FFFFFF" strokeWidth={3} strokeOpacity={0.9} />
      ))}
      <circle cx={X(t)} cy={Yb} r={9} fill="#FFFFFF" />
      <circle cx={X(t)} cy={Yb} r={15} fill="none" stroke="#FFFFFF" strokeOpacity={0.4} strokeWidth={2} />
    </svg>
  );
};

/** warm: render this time first, then the frame (regression check that 40–58 s puts the shared scene back for t < 40) */
export const Ch2Previz: React.FC<{hud?: boolean; warm?: number}> = ({hud = true, warm}) => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const t = PREVIZ_T0 + frame / fps;
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const worldRef = useRef<World | null>(null);
  const [ready, setReady] = useState(false);
  const [info, setInfo] = useState<FrameInfo | null>(null);
  const [loadHandle] = useState(() => delayRender('ch2 previz: load scene'));
  useEffect(() => {
    let dead = false;
    (async () => {
      const [D, hb, wb] = await Promise.all([
        fetch(staticFile('ch2previz/scene.json')).then((r) => r.json()),
        fetch(staticFile('ch2previz/terrain_h.bin')).then((r) => r.arrayBuffer()),
        fetch(staticFile('ch2previz/terrain_wet.bin')).then((r) => r.arrayBuffer()),
      ]);
      if (dead) return;
      worldRef.current = new World(canvasRef.current!, D as PrevizData, new Float32Array(hb), new Uint8Array(wb), width, height);
      setReady(true);
      continueRender(loadHandle);
    })();
    return () => {
      dead = true;
    };
  }, []);
  useLayoutEffect(() => {
    if (!ready || !worldRef.current) return;
    const h = delayRender('ch2 previz: frame');
    if (warm !== undefined) worldRef.current.render(warm);
    setInfo(worldRef.current.render(t));
    continueRender(h);
  }, [ready, t]);

  const D = worldRef.current?.D;
  const phase = PHASES.find((p) => t >= p.a && t < p.b) ?? PHASES[PHASES.length - 1];
  const beat = BEATS.find((b) => t >= b.a && t < b.b);
  const M8 = t >= 40 && D?.model8 ? D.model8 : null;
  const v = D ? (M8 ? interp(M8.t, M8.cam_v, t) : interp(D.model.t, D.model.cam_v, t)) : 0;
  const share = M8 ? interp(M8.t, M8.share, t) : null;
  const m1 = (x: number) => (Math.abs(x) < 20 ? Math.abs(x).toFixed(1) : Math.abs(x).toFixed(0));
  const cut = sstep(29.9, 29.97, t) * (1 - sstep(30.03, 30.11, t));
  const key = KEYS.find((k) => k.img && t >= k.win[0] && t < k.win[1]);
  const keyA = key ? Math.min(sstep(key.win[0], key.win[0] + 0.15, t), 1 - sstep(key.win[1] - 0.15, key.win[1], t)) : 0;
  return (
    <AbsoluteFill style={{background: '#000'}}>
      <canvas ref={canvasRef} width={width} height={height} style={{position: 'absolute', width: '100%', height: '100%'}} />
      {/* the cloud puff that hides the cut */}
      <AbsoluteFill style={{opacity: cut, background: 'radial-gradient(ellipse at 45% 55%, #E9E7F7 0%, #C9C6E4 45%, #9F9CC8 100%)'}} />
      {hud && D && info && (
        <AbsoluteFill>
          <div style={{position: 'absolute', left: 46, top: 34, padding: '14px 22px', background: 'rgba(11,10,28,0.55)', borderRadius: 12}}>
            <div style={{fontFamily: SANS, fontWeight: 700, fontSize: 30, color: '#F2F0FF', letterSpacing: '0.04em'}}>第二章 · 3D 粗模预演</div>
            <div style={{fontFamily: SANS, fontSize: 18, color: '#B9B2F0', marginTop: 6}}>26–58 s · 白模，只看镜头路径和节奏</div>
          </div>
          <div style={{position: 'absolute', right: 46, top: 34, width: 420, padding: '14px 22px 10px', background: 'rgba(11,10,28,0.55)', borderRadius: 12, textAlign: 'right'}}>
            <div style={{fontFamily: MONO, fontSize: 46, color: '#FFFFFF', letterSpacing: '0.02em'}}>{fmtT(t)}</div>
            <div style={{fontFamily: SANS, fontSize: 21, color: phase.c, marginTop: 2, marginBottom: 8}}>{phase.label}</div>
            <Readout label={info.alt < 0 ? '镜头水深' : '镜头高度'} value={m1(info.alt)} unit="m" hi={t >= 49.5 && t < 50.0} />
            {M8 ? (
              <Readout label="镜头速度" value={v.toFixed(1)} unit="m/s" hi={t >= 44.4 && t < 45.0} />
            ) : (
              <Readout label="下落速度" value={v.toFixed(0)} unit="m/s" hi={(t > 29.6 && t < 30.0) || (t > 33.4 && t < 33.9) || (t > 35.3 && t < 36.0)} />
            )}
            <Readout label="俯仰" value={`${info.pitch < 0 ? '−' : ''}${Math.abs(info.pitch).toFixed(0)}°`} unit="" hi={t >= 46.6 && t < 47.7} />
            <Readout label="焦段" value={`${info.lens}`} unit="mm" hi={(t >= 29.95 && t < 30.6) || (t >= 48.5 && t < 49.5)} />
            <Readout label={t >= 49.85 ? '鱼离镜头' : '鸟离镜头'} value={t < 26.5 ? '—' : m1(info.birdDist)} unit="m" hi={(t >= 34.2 && t < 36.0) || (t >= 49.3 && t < 49.7)} />
            <Readout label={t >= 49.85 ? '鱼占画宽' : '鸟占画宽'} value={share === null ? '—' : share.toFixed(0)} unit="%" />
            <Readout label="月亮" value={M8 ? info.moon ?? '—' : '—'} unit="" />
          </div>
          {beat && (
            <div style={{position: 'absolute', left: 0, right: 0, bottom: 150, textAlign: 'center'}}>
              <span style={{fontFamily: SANS, fontSize: 30, color: '#FFFFFF', background: 'rgba(11,10,28,0.62)', padding: '10px 26px', borderRadius: 14, opacity: clamp((t - beat.a) / 0.12) * clamp((beat.b - t) / 0.12 + 0.0001)}}>{beat.text}</span>
            </div>
          )}
          {key && (
            <div style={{position: 'absolute', right: 46, top: 452, opacity: keyA}}>
              <Img src={staticFile(`ch2previz/${key.img}`)} style={{width: 464, height: 261, display: 'block', borderRadius: 8, border: '2px solid rgba(255,255,255,0.65)'}} />
              <div style={{position: 'absolute', left: 10, top: 8, fontFamily: SANS, fontSize: 18, color: '#FFFFFF', background: 'rgba(11,10,28,0.7)', padding: '3px 10px', borderRadius: 6}}>
                概念图 · {key.id} {key.t.toFixed(1)} s
              </div>
            </div>
          )}
          {M8 ? <Chart t={t} spec={CH_B} ts={M8.t} cam={M8.cam_h} bird={M8.bird_h} /> : <Chart t={t} spec={CH_A} ts={D.model.t} cam={D.model.cam_h} bird={D.model.bird_h} />}
          {info.split != null && (
            <svg width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0}}>
              <line x1={0} x2={34} y1={info.split * 1080} y2={info.split * 1080} stroke="#4FD8FF" strokeWidth={3} />
              <line x1={1886} x2={1920} y1={info.split * 1080} y2={info.split * 1080} stroke="#4FD8FF" strokeWidth={3} />
              <text x={42} y={info.split * 1080 + 6} fontSize={17} fill="#4FD8FF" fontFamily={SANS}>水线 {(info.split * 100).toFixed(0)}%</text>
            </svg>
          )}
          <Timeline t={t} />
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};
