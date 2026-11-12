/**
 * 第 30 轮（续）· 成片用的一点 WebGL2 工具：编译着色器、浮点渲染目标、整屏三角形、纹理。
 * 约定：所有目标按「图像的行」理解——第 0 行在上（和 numpy 一样），在 GL 里是窗口坐标 y = 高 − 行 − 0.5。
 */
export type GL = WebGL2RenderingContext;

/** 整屏三角形，不用顶点缓冲（gl_VertexID 0, 1, 2） */
export const VS_FULL = `#version 300 es
void main() {
  vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
  gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}`;

export interface Prog {
  p: WebGLProgram;
  u: (name: string) => WebGLUniformLocation | null;
}

export function program(gl: GL, vs: string, fs: string, label: string): Prog {
  const sh = (type: number, src: string) => {
    const s = gl.createShader(type)!;
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(`${label}: ${gl.getShaderInfoLog(s)}`);
    return s;
  };
  const p = gl.createProgram()!;
  gl.attachShader(p, sh(gl.VERTEX_SHADER, vs));
  gl.attachShader(p, sh(gl.FRAGMENT_SHADER, fs));
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(`${label}: ${gl.getProgramInfoLog(p)}`);
  const cache = new Map<string, WebGLUniformLocation | null>();
  return {
    p,
    u: (name) => {
      if (!cache.has(name)) cache.set(name, gl.getUniformLocation(p, name));
      return cache.get(name)!;
    },
  };
}

export interface Target {
  tex: WebGLTexture;
  fb: WebGLFramebuffer;
  w: number;
  h: number;
}

/** RGBA32F 目标（线性过滤、贴边） */
export function target(gl: GL, w: number, h: number): Target {
  const tex = gl.createTexture()!;
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, w, h);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  const fb = gl.createFramebuffer()!;
  gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
  const st = gl.checkFramebufferStatus(gl.FRAMEBUFFER);
  if (st !== gl.FRAMEBUFFER_COMPLETE) throw new Error(`float target ${w}x${h} incomplete: ${st}`);
  return {tex, fb, w, h};
}

export function bindTarget(gl: GL, t: Target | null, w?: number, h?: number) {
  gl.bindFramebuffer(gl.FRAMEBUFFER, t ? t.fb : null);
  gl.viewport(0, 0, t ? t.w : w!, t ? t.h : h!);
}

export function clear(gl: GL, t: Target) {
  bindTarget(gl, t);
  gl.clearColor(0, 0, 0, 0);
  gl.clear(gl.COLOR_BUFFER_BIT);
}

/** 8 位图片当数据用：不做色彩管理、不预乘，第一行（图的上沿）在 t = 0 */
export function imageTexture(gl: GL, img: TexImageSource, repeatS = false): WebGLTexture {
  const tex = gl.createTexture()!;
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, img);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, repeatS ? gl.REPEAT : gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  return tex;
}

export function loadImage(src: string): Promise<HTMLImageElement> {
  return new Promise((res, rej) => {
    const im = new Image();
    im.onload = () => res(im);
    im.onerror = () => rej(new Error('cannot load ' + src));
    im.src = src;
  });
}

export const sstep = (a: number, b: number, x: number) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

/** '#RRGGBB' -> 线性（(x / 255) ^ 2.2，和 core.hexlin 一样） */
export const hexlin = (h: string): [number, number, number] => {
  const v = h.replace('#', '');
  return [0, 2, 4].map((i) => Math.pow(parseInt(v.slice(i, i + 2), 16) / 255, 2.2)) as [number, number, number];
};

/** OpenCV GaussianBlur 对浮点图的核半径：ksize = round(8σ + 1) | 1 */
export const cvRadius = (sig: number) => ((Math.round(sig * 8 + 1) | 1) - 1) / 2;

/** 成片的颗粒（第 30 轮续 30）：grainZ(像素, seed, salt) 是每个像素、每帧一个 N(0, 1)——Box–Muller 取两个 24 位的均匀数，哈希是整数的 PCG
 *  （Jarzynski & Olano 2020；和 fall.ts、pondair.ts 的 pcg 同一个，改名 gpcg 免得同一个着色器里重定义）。以前每个着色器各抄一份
 *  h21 = fract(p · 443.897)，p = 像素 + seed · 17.31 到 2 万上下，float32 里小数位全没了，每帧的颗粒是几种值排成的网格纹。
 *  salt 把叠在一起的两层分开：整帧的收尾用 0u，湿镜头在上面再加的一层用 1u */
export const GRAIN_GLSL = `
uint gpcg(uint v) { v = v * 747796405u + 2891336453u; uint w = ((v >> ((v >> 28u) + 4u)) ^ v) * 277803737u; return (w >> 22u) ^ w; }
float grainZ(vec2 fc, float seed, uint salt) {
  uint h = gpcg(uint(fc.x) + gpcg(uint(fc.y) + gpcg(uint(seed) * 2u + salt))), h2 = gpcg(h);
  float u1 = (float(h >> 8u) + 1.0) * (1.0 / 16777216.0), u2 = float(h2 >> 8u) * (1.0 / 16777216.0);
  return sqrt(-2.0 * log(u1)) * cos(6.283185307 * u2);
}
`;
