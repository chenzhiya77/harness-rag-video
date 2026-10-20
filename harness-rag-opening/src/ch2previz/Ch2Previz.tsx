/**
 * 第二章 · 3D 粗模预演（26–40 s）：化鸟 → 收翅遮挡切镜 → 出云俯视匀加速 → 刹车回正 → 落叶慢推进 F7。
 * 白模：只看镜头路径和节奏。数据：ch2_concept/previz_export.py -> public/ch2previz/
 */
import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {AbsoluteFill, Img, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {PrevizData, World, clamp, sstep} from './world';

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
  {a: 36.0, b: 40.01, text: '慢推进 F7（20 m → 14 m）'},
];
const KEYS = [
  {t: 27.0, id: 'F6a', img: 'f6a.jpg', win: [26.55, 27.75]},
  {t: 30.2, id: 'F6b', img: 'f6b.jpg', win: [30.2, 31.35]},
  {t: 33.4, id: 'F6c', img: 'f6c.jpg', win: [33.2, 34.25]},
  {t: 36.0, id: '落叶', img: '', win: [0, 0]},
  {t: 40.0, id: 'F7', img: 'f7.jpg', win: [39.0, 40.01]},
];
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

const Chart: React.FC<{D: PrevizData; t: number}> = ({D, t}) => {
  const w = 520, h = 150, x0 = 46, y0 = 10, cw = w - x0 - 10, ch = h - 34;
  const X = (tt: number) => x0 + ((tt - PREVIZ_T0) / (PREVIZ_T1 - PREVIZ_T0)) * cw;
  const Y = (m: number) => y0 + ch - (m / 560) * ch;
  const path = (ys: number[]) => D.model.t.map((tt, k) => `${k ? 'L' : 'M'}${X(tt).toFixed(1)},${Y(ys[k]).toFixed(1)}`).join('');
  const hc = interp(D.model.t, D.model.cam_h, t), hb = interp(D.model.t, D.model.bird_h, t);
  return (
    <svg width={w} height={h} style={{position: 'absolute', right: 46, bottom: 122, background: 'rgba(11,10,28,0.55)', borderRadius: 10}}>
      <rect x={x0} y={Y(560)} width={cw} height={Y(360) - Y(560)} fill="#B9B2F0" opacity={0.10} />
      <text x={x0 + 6} y={Y(560) + 16} fontSize={12} fill="#B9B2F0" fontFamily={SANS} opacity={0.8}>云层</text>
      {[0, 200, 400].map((m) => (
        <g key={m}>
          <line x1={x0} x2={x0 + cw} y1={Y(m)} y2={Y(m)} stroke="#2A2A55" strokeWidth={1} />
          <text x={x0 - 6} y={Y(m) + 4} fontSize={11} fill="#9C9AC0" textAnchor="end" fontFamily={MONO}>{m}</text>
        </g>
      ))}
      <path d={path(D.model.cam_h)} stroke="#F2F0FF" strokeWidth={2} fill="none" />
      <path d={path(D.model.bird_h)} stroke="#FFC46B" strokeWidth={1.6} strokeDasharray="5 3" fill="none" />
      <line x1={X(t)} x2={X(t)} y1={y0} y2={y0 + ch} stroke="#FFFFFF" strokeOpacity={0.35} />
      <circle cx={X(t)} cy={Y(hc)} r={4.5} fill="#F2F0FF" />
      <circle cx={X(t)} cy={Y(hb)} r={3.5} fill="#FFC46B" />
      <text x={x0} y={h - 8} fontSize={12} fill="#9C9AC0" fontFamily={SANS}>高度 m（白 = 镜头，黄 = 翠鸟）</text>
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
          <text x={X(k.t)} y={Yb - 22} fontSize={17} fill="#F2F0FF" textAnchor={k.t >= 40 ? 'end' : 'middle'} fontFamily={SANS}>{k.id}</text>
          <text x={X(k.t)} y={Yb + 34} fontSize={14} fill="#9C9AC0" textAnchor={k.t >= 40 ? 'end' : 'middle'} fontFamily={MONO}>{k.t.toFixed(1)}</text>
        </g>
      ))}
      <line x1={X(30.0)} x2={X(30.0)} y1={Yb - 10} y2={Yb + 10} stroke="#FFFFFF" strokeWidth={3} strokeOpacity={0.9} />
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
  const [info, setInfo] = useState<{alt: number; pitch: number; lens: number; birdDist: number} | null>(null);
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
  const v = D ? interp(D.model.t, D.model.cam_v, t) : 0;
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
            <div style={{fontFamily: SANS, fontSize: 18, color: '#B9B2F0', marginTop: 6}}>26–40 s · 白模，只看镜头路径和节奏</div>
          </div>
          <div style={{position: 'absolute', right: 46, top: 34, width: 420, padding: '14px 22px 10px', background: 'rgba(11,10,28,0.55)', borderRadius: 12, textAlign: 'right'}}>
            <div style={{fontFamily: MONO, fontSize: 46, color: '#FFFFFF', letterSpacing: '0.02em'}}>{fmtT(t)}</div>
            <div style={{fontFamily: SANS, fontSize: 21, color: phase.c, marginTop: 2, marginBottom: 8}}>{phase.label}</div>
            <Readout label="镜头高度" value={info.alt.toFixed(0)} unit="m" />
            <Readout label="下落速度" value={v.toFixed(0)} unit="m/s" hi={(t > 29.6 && t < 30.0) || (t > 33.4 && t < 33.9) || (t > 35.3 && t < 36.0)} />
            <Readout label="俯仰" value={`${info.pitch < 0 ? '−' : ''}${Math.abs(info.pitch).toFixed(0)}°`} unit="" />
            <Readout label="焦段" value={`${info.lens}`} unit="mm" hi={t >= 29.95 && t < 30.6} />
            <Readout label="鸟离镜头" value={t < 26.5 ? '—' : info.birdDist.toFixed(0)} unit="m" hi={t >= 34.2 && t < 36.0} />
          </div>
          {beat && (
            <div style={{position: 'absolute', left: 0, right: 0, bottom: 150, textAlign: 'center'}}>
              <span style={{fontFamily: SANS, fontSize: 30, color: '#FFFFFF', background: 'rgba(11,10,28,0.62)', padding: '10px 26px', borderRadius: 14, opacity: clamp((t - beat.a) / 0.12) * clamp((beat.b - t) / 0.12 + 0.0001)}}>{beat.text}</span>
            </div>
          )}
          {key && (
            <div style={{position: 'absolute', right: 46, top: 372, opacity: keyA}}>
              <Img src={staticFile(`ch2previz/${key.img}`)} style={{width: 464, height: 261, display: 'block', borderRadius: 8, border: '2px solid rgba(255,255,255,0.65)'}} />
              <div style={{position: 'absolute', left: 10, top: 8, fontFamily: SANS, fontSize: 18, color: '#FFFFFF', background: 'rgba(11,10,28,0.7)', padding: '3px 10px', borderRadius: 6}}>
                概念图 · {key.id} {key.t.toFixed(1)} s
              </div>
            </div>
          )}
          <Chart D={D} t={t} />
          <Timeline t={t} />
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};
