/**
 * 第 30 轮 · 翠鸟和鱼的核对合成：一帧一个镜头（public/ch2final/chars_shots.json，ch2_concept/final30_chars.py shots 出的），
 * 和 Python 标准答案（out30/chars/shots/shot_XX.png）逐像素比。背景是同一条渐变，显示只做 ACES + gamma（不加泛光、暗角、颗粒）。
 */
import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {GL, VS_FULL, bindTarget, hexlin, loadImage, program, target, Target} from './glu';
import {Chars, CharsData, V3} from './chars';

interface Shot {
  kind: 'bird' | 'fish'; name: string; W: number; H: number; NS: number;
  bg: {top: string; bot: string; amp: number};
  cam: {pos: V3; f: V3; r: V3; u: V3; F: number};
  pose: {P: V3; R: number[][]; MU: number};
  rig: Record<string, number>; env: Record<string, number | number[]>; light: V3; win: [number, number, number, number];
}
export const CHARS_W = 960, CHARS_H = 540, CHARS_N = 21;
export const TURN_FPS = 60, TURN_S = 12;
type V = [number, number, number];
const nrm3 = (v: V): V => { const l = Math.hypot(v[0], v[1], v[2]); return [v[0] / l, v[1] / l, v[2] / l]; };
const cross3 = (a: V, b: V): V => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
/** core.Cam(pos, target, up, vfov) */
function lookCam(pos: V, tgt: V, vfov: number, H: number) {
  const f = nrm3([tgt[0] - pos[0], tgt[1] - pos[1], tgt[2] - pos[2]]); const r = nrm3(cross3(f, [0, 1, 0])); const u = cross3(r, f);
  return {pos, f, r, u, F: H / 2 / Math.tan((vfov * Math.PI) / 360)};
}
/** the turntable: 0-6 s the kingfisher (orbit, wings 1 -> 0 -> 1 twice), 6-12 s the fish (orbit, swimming) */
function turnShot(t: number, D: any, W: number, H: number): Shot {
  const I = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
  if (t < 6) {
    const az = (2 * Math.PI * t) / 6 + 0.6, el = (18 + 14 * Math.sin((2 * Math.PI * t) / 6)) * Math.PI / 180, d = 26, tg: V = [0, 0, -0.1];
    const cam = lookCam([tg[0] + d * Math.cos(el) * Math.sin(az), tg[1] + d * Math.sin(el), tg[2] + d * Math.cos(el) * Math.cos(az)], tg, 12, H);
    const env = D.env.bird.paint; const [x, y, z] = env.key_cam as number[];
    const light = nrm3([x * cam.r[0] + y * cam.u[0] - z * cam.f[0], x * cam.r[1] + y * cam.u[1] - z * cam.f[1], x * cam.r[2] + y * cam.u[2] - z * cam.f[2]]);
    const spread = 0.5 + 0.5 * Math.cos((2 * Math.PI * t) / 3);
    return {kind: 'bird', name: 'turn', W, H, NS: 3, bg: {top: '#26304F', bot: '#0E1224', amp: 0.55}, cam, pose: {P: [0, 0, 0], R: I, MU: 1}, rig: {spread, flap: 0}, env, light, win: null as any};
  }
  const tt = t - 6;
  const az = (2 * Math.PI * tt) / 6 + 1.2, el = (12 + 18 * Math.sin((2 * Math.PI * tt) / 6)) * Math.PI / 180, d = 11, tg: V = [0, 0, -0.1];
  const cam = lookCam([tg[0] + d * Math.cos(el) * Math.sin(az), tg[1] + d * Math.sin(el), tg[2] + d * Math.cos(el) * Math.cos(az)], tg, 12, H);
  const env = D.env.fish.paint;
  return {kind: 'fish', name: 'turn', W, H, NS: 3, bg: {top: '#1B4E5C', bot: '#0B2530', amp: 0.5}, cam, pose: {P: [0, 0, 0], R: I, MU: 1},
    rig: {swim: 0.8, phase: 2 * Math.PI * 1.6 * tt}, env, light: [0, 1, 0], win: null as any};
}

const GRAD_FS = `#version 300 es
precision highp float;
uniform vec2 uRes; uniform vec3 uTop, uBot; uniform float uAmp; out vec4 o;
void main() { float row = uRes.y - 1.0 - floor(gl_FragCoord.y); float t = row / (uRes.y - 1.0); o = vec4((uTop * (1.0 - t) + uBot * t) * uAmp, 1.0); }`;
const SHOW_FS = `#version 300 es
precision highp float;
uniform sampler2D uSrc; out vec4 o;
void main() {
  vec3 x = texelFetch(uSrc, ivec2(gl_FragCoord.xy), 0).rgb;
  vec3 a = clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
  o = vec4(pow(a, vec3(1.0 / 2.2)), 1.0);
}`;

export const Ch2Chars: React.FC<{turn?: boolean}> = ({turn = false}) => {
  const frame = useCurrentFrame();
  const {width, height, fps} = useVideoConfig();
  const ref = useRef<HTMLCanvasElement>(null);
  const st = useRef<{gl: GL; ch: Chars; D: any; shots: Shot[]; bg: Target; out: Target; grad: ReturnType<typeof program>; show: ReturnType<typeof program>; vao: WebGLVertexArrayObject} | null>(null);
  const [ready, setReady] = useState(false);
  const [h0] = useState(() => delayRender('chars: load', {timeoutInMilliseconds: 120000}));
  useEffect(() => {
    (async () => {
      const f = (n: string) => staticFile('ch2final/' + n);
      const [D, shots, ...ims] = await Promise.all([
        fetch(f('chars.json')).then((r) => r.json()),
        fetch(f('chars_shots.json')).then((r) => r.json()),
        ...['chars_wing_a', 'chars_wing_b', 'chars_wing_c', 'chars_fold', 'chars_fold_a', 'chars_fin_med', 'chars_fin_par', 'chars_fin_alpha', 'chars_glyph'].map((n) => loadImage(f(n + '.png'))),
      ]);
      const gl = ref.current!.getContext('webgl2', {antialias: false, alpha: false, preserveDrawingBuffer: true, powerPreference: 'high-performance'})!;
      if (!gl.getExtension('EXT_color_buffer_float')) throw new Error('EXT_color_buffer_float missing');
      if (!gl.getExtension('OES_texture_float_linear')) throw new Error('OES_texture_float_linear missing');
      gl.getExtension('EXT_float_blend');
      const [wingA, wingB, wingC, fold, foldA, finMed, finPar, finAlpha, glyph] = ims;
      const ch = new Chars(gl, D as CharsData, {wingA, wingB, wingC, fold, foldA, finMed, finPar, finAlpha, glyph});
      st.current = {gl, ch, D, shots: shots as Shot[], bg: target(gl, width, height), out: target(gl, width, height),
        grad: program(gl, VS_FULL, GRAD_FS, 'grad'), show: program(gl, VS_FULL, SHOW_FS, 'show'), vao: gl.createVertexArray()!};
      setReady(true);
      continueRender(h0);
    })().catch((e) => { console.error(e); throw e; });
  }, []);
  useLayoutEffect(() => {
    if (!ready || !st.current) return;
    const h = delayRender('chars: frame', {timeoutInMilliseconds: 120000});
    const {gl, ch, D, shots, bg, out, grad, show, vao} = st.current;
    const S = turn ? turnShot(frame / fps, D, width, height) : shots[Math.min(frame, shots.length - 1)];
    bindTarget(gl, bg);
    gl.useProgram(grad.p);
    gl.uniform2f(grad.u('uRes'), width, height);
    gl.uniform3fv(grad.u('uTop'), hexlin(S.bg.top)); gl.uniform3fv(grad.u('uBot'), hexlin(S.bg.bot)); gl.uniform1f(grad.u('uAmp'), S.bg.amp);
    gl.bindVertexArray(vao); gl.drawArrays(gl.TRIANGLES, 0, 3);
    ch.blit(bg, out);
    const win = S.win ?? undefined;
    if (S.kind === 'bird') ch.drawBird(out, S.cam, S.pose, {spread: S.rig.spread, flap: S.rig.flap}, S.env, S.light, bg, null, null, S.NS, 0, 1, win);
    else ch.drawFish(out, S.cam, S.pose, S.rig, S.env, S.light, bg, S.NS, 0, 1, win);
    bindTarget(gl, null, width, height);
    gl.useProgram(show.p);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, out.tex); gl.uniform1i(show.u('uSrc'), 0);
    gl.bindVertexArray(vao); gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.finish();
    continueRender(h);
  }, [ready, frame]);
  return (
    <AbsoluteFill style={{background: '#000'}}>
      <canvas ref={ref} width={width} height={height} style={{position: 'absolute', width: '100%', height: '100%'}} />
    </AbsoluteFill>
  );
};
