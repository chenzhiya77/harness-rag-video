/**
 * 第二章「一问到底」整章 animatic（0–68 s，第 29 轮）：按章节时间把两条合成拼起来，帧号 = 章节时间 × 30（和 Ch2Camp 一样）。
 *  - 0–6 s、62.2–68 s：2.5D 篝火段 Ch2Camp（它的帧号本来就是章节时间，直接挂）
 *  - 6–62.2 s：3D 白模预演 Ch2Previz（帧号 = (t − 6) × 30，用 <Sequence> 套）
 * 同一时刻只挂一条。两处接缝都在预演开头那片暗蓝里（sRGB 7 / 6 / 26，5.93–6.0 s、62.13–62.2 s 两边整帧同色）。
 * 这一层自己画：6–62.2 s 的字幕（关键帧上那几句，样式照 Ch2Camp），左上角一行时间码。Ch2Camp 里冻住的第一章静音。
 * 两条合成的新开关在这里打开：Ch2Camp 的 hang（①② 挂在珠上出瞳孔，63.8 / 64.2 s 再跳进句尾），Ch2Previz 的 silk（殿堂里的银丝，
 * 通往「莫贺延碛」的那根 52.8–53.1 s 闪一下）。
 * 临时声音：public/sfx_ch2.wav（npm run sfx:ch2 = scripts/events_ch2.ts 导出节拍 + scripts/sfx_ch2.py 合成）。
 */
import React from 'react';
import {AbsoluteFill, Audio, Sequence, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {Ch1Mute} from '../chapter1/layers';
import {Ch2Camp, Subtitle} from '../ch2camp/Ch2Camp';
import {Ch2Previz, PREVIZ_T0, PREVIZ_T1} from '../ch2previz/Ch2Previz';

export const ANIMATIC_S = 68;
export const ANIMATIC_FPS = 30;
const SANS = '"Noto Sans SC", "Noto Sans CJK SC", sans-serif';
const MONO = '"Liberation Mono", "Consolas", monospace';

const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const sstep = (a: number, b: number, x: number) => {
  const u = clamp((x - a) / (b - a));
  return u * u * (3 - 2 * u);
};

/** 6–62.2 s 的字幕：关键帧上配过的那几句（*_notes.py / frames*.py 的 subtitle()），第 29 轮定的时间；0–6 s、62.2–68 s 的两句在 Ch2Camp 里 */
export const SUBS: {a: number; b: number; text: string; key: string}[] = [
  {a: 15.2, b: 17.6, text: '每颗星，都是一个切片', key: 'F2'},
  {a: 17.8, b: 19.85, text: '意思相近的切片，聚成星团', key: 'F3'},
  {a: 21.0, b: 23.8, text: '字不一样，意思一样', key: 'F4'},
  {a: 24.2, b: 25.85, text: '被命中的切片，开始下坠', key: 'F5'},
  {a: 26.7, b: 29.5, text: '切片化作翠鸟，扑向它提到的实体', key: 'F6a–F6c'},
  {a: 37.0, b: 40.6, text: '顺着关系找相关的实体，而且有取舍', key: 'F7'},
  {a: 47.0, b: 51.3, text: '顺着实体，找到它的那页 Wiki', key: 'F8m / F8w / F8a'},
  {a: 52.6, b: 55.8, text: '找到这一页，读整理好的知识', key: 'F8r / F8b'},
  {a: 58.3, b: 60.5, text: '答案浮上来，金丝连着出处', key: 'F9'},
];
const SUB_FADE = 0.25;

/** 时间码上的段落名（ch2_design §4 的段落，起点） */
const SEGS: [number, string][] = [
  [0, '首帧（= 第一章末帧）'], [0.15, '推上崖顶'], [1.6, '提问'], [3.2, '接住'], [4.2, '进瞳孔'],
  [6.0, '黑'], [6.15, '推近 · 成形'], [8.2, '甩开 · 绕到身后'], [9.73, '蚀'], [10.24, '破开'], [11.0, '俯冲'], [13.0, '一路拉起'],
  [16.1, '在 0 号臂里到底'], [16.9, '出旋臂 · 滑进空地'], [19.1, '刹车'], [19.5, '甩出'], [19.9, '静音'], [20.0, '撞上 #02（慢放）'],
  [20.3, '开花'], [20.7, '拼回、对词'], [21.6, '停 · 读卡'], [24.0, '变重'], [24.4, '坠落'], [25.92, '白闪 · 入云'],
  [26.25, '云中化鸟'], [29.6, '收翅'], [30.0, '出云俯冲'], [33.4, '刹车、落叶'], [36.0, '蔓延'], [44.0, '转身'], [45.0, '压弯 · 回弹'],
  [45.7, '上升'], [46.75, '顶点慢放 · 掠月'], [47.75, '收半翅'], [48.2, '俯冲'], [49.5, '入水'], [50.0, '入殿'], [51.5, '下移'],
  [52.5, '显影'], [53.3, '读'], [56.0, '牵丝'], [58.0, '珠出孔'], [58.5, '上浮'], [59.2, '破水 · 过荷塘'], [59.5, '升向云井口'],
  [60.4, '进井口'], [60.55, '白 · 穿云'], [60.75, '冲出云海'], [61.0, '收星'], [61.7, '推进圆窗'], [62.05, '进瞳孔'], [62.13, '黑'],
  [62.2, '出瞳孔'], [63.0, '回答'], [64.45, '说完'], [65.2, '退回宽景'], [66.6, '收尾字'],
];
/** 关键帧（§8）：时间码在它前后 0.25 s 里标出来 */
const KEYS: [number, string][] = [
  [0, 'F0'], [3, 'F0b'], [11, 'F1'], [16.5, 'F2'], [19.5, 'F3'], [21, 'F4'], [25, 'F5'], [27, 'F6a'], [30, 'F6b'], [33, 'F6c'], [40, 'F7'],
  [47.3, 'F8m'], [49.5, 'F8w'], [51, 'F8a'], [52.9, 'F8r'], [54, 'F8b'], [59.2, 'F9'], [61.4, 'F10'], [64.8, 'F11'], [68 - 1 / 30, 'F12'],
];

const fmtT = (t: number) => {
  const m = Math.floor(t / 60);
  return `${m}:${(t - 60 * m).toFixed(2).padStart(5, '0')}`;
};

const Timecode: React.FC<{t: number}> = ({t}) => {
  let seg = SEGS[0][1];
  for (const [a, l] of SEGS) if (t >= a - 1e-6) seg = l;
  const key = KEYS.find(([k]) => Math.abs(t - k) <= 0.25 + 1e-6);
  const src = t >= PREVIZ_T0 && t < PREVIZ_T1 ? '3D 白模' : '2.5D';
  return (
    <div style={{position: 'absolute', left: 28, top: 22, padding: '5px 14px 6px', background: 'rgba(11,10,28,0.5)', borderRadius: 8, display: 'flex', alignItems: 'baseline', gap: 12}}>
      <span style={{fontFamily: MONO, fontSize: 24, color: '#ECE8FF'}}>{fmtT(t)}</span>
      {key ? <span style={{fontFamily: SANS, fontSize: 19, fontWeight: 700, color: '#FFC878'}}>{key[1]}</span> : null}
      <span style={{fontFamily: SANS, fontSize: 19, color: '#C9C2F4'}}>{seg}</span>
      <span style={{fontFamily: SANS, fontSize: 15, color: '#8E88B8'}}>{src}</span>
    </div>
  );
};

/** tc: 左上角的时间码；subs: 字幕（Ch2Camp 的两句 + 6–62.2 s 的九句）；hud: 两条合成自己的开发 HUD；grain: Ch2Camp 的颗粒；
 *  hang / silk: Ch2Camp / Ch2Previz 的新开关（关掉就是两条合成原来的样子）；audio: 临时声音 */
export const Ch2Animatic: React.FC<{tc?: boolean; subs?: boolean; hud?: boolean; grain?: boolean; hang?: boolean; silk?: boolean; audio?: boolean}> = ({
  tc = true,
  subs = true,
  hud = false,
  grain = true,
  hang = true,
  silk = true,
  audio = true,
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const f0 = Math.round(PREVIZ_T0 * fps);
  const f1 = Math.round(PREVIZ_T1 * fps);
  const camp = frame < f0 || frame >= f1;
  const sub = subs ? SUBS.find((s) => t >= s.a && t < s.b) : undefined;
  return (
    <AbsoluteFill style={{background: '#000'}}>
      {camp ? (
        <Ch1Mute.Provider value>
          <Ch2Camp hud={hud} grain={grain} subs={subs} hang={hang} />
        </Ch1Mute.Provider>
      ) : null}
      <Sequence from={f0} durationInFrames={f1 - f0} name="Ch2Previz 6–62.2 s">
        <Ch2Previz hud={hud} silk={silk} />
      </Sequence>
      {sub ? <Subtitle text={sub.text} o={sstep(sub.a, sub.a + SUB_FADE, t) * (1 - sstep(sub.b - SUB_FADE, sub.b, t))} /> : null}
      {tc ? <Timecode t={t} /> : null}
      {audio ? <Audio src={staticFile('sfx_ch2.wav')} /> : null}
    </AbsoluteFill>
  );
};
