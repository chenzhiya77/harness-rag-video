/**
 * 第 30 轮 · 水下着色（GPU）：uw9r.py 的 shade_floor / shade_segs / shade_caps / shade_ceiling / light 逐行搬过来。
 * 读 under.ts 的 G-buffer（t, kind, id, part），输出 rad × exp(−SIG_T t)（雾另一遍加）。贴图都是 final30_under.py export_shade 出的半浮点，
 * 按 OpenCV remap 的双线性手动采样（坐标 1/32 取整；贴边 / 平铺）。采样器 15 个（D3D11 上限 16）。
 */
export const SHADE_FS = `#version 300 es
precision highp float;
precision highp int;
precision highp usampler2D;
out vec4 o;
uniform vec3 uCamPos, uCamF, uCamR, uCamU; uniform float uFoc; uniform vec2 uRes;
uniform sampler2D uG, uData, uT512, uT256, uWave, uSky, uCan, uLmH, uAO, uFaceAlb, uFaceEm, uLabC, uLabAE, uCanF;
uniform vec4 uFineO; uniform float uDeckW;                 // r30 续 6: the fine leaves round the breach (X0, Z0, res, on); F9's cloud base in the window
uniform usampler2D uCanK, uLmId;
uniform int uNseg;
// constants
uniform float uYS, uNEFF, uMoon, uAmb; uniform vec3 uSIGT, uMOONE, uMOONAIR, uLW, uAMBT, uAMBB;
uniform vec4 uSpot; uniform float uSpotR, uSpotG;
uniform vec3 uCanO; uniform vec3 uLmO; uniform vec2 uLmK; uniform vec3 uAoO; uniform float uTc, uTw;
// per frame
uniform vec3 uLampP, uLampC; uniform float uLampI, uLampFloor; uniform vec3 uLamp2P, uLamp2C; uniform float uLamp2I;
uniform float uXflow, uXstem, uLabelEm, uFaceAo, uShFill, uShRad, uStemRim;
uniform vec3 uFaceWs; uniform float uFaceEW[7];              // face weights: F8a / reveal / F8b; the reveal's 7 emission ramps
uniform vec4 uStand[96]; uniform vec4 uStandN[96]; uniform int uNstand, uStandX;  // (x, z, h, R), (n.xyz, rot); which one is 玄奘's
                                                                          // (r30 续 9: the pond's forest stands round the hall too, 72 leaves)
uniform int uDecRow, uNdec;                                                 // decal rows in uData: (x, z, R, rot), (kind, seed)

const float PI = 3.141592653589793, INF = 1e30;
float ss(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 L_(float r, float g, float b) { return pow(vec3(r, g, b) / 255.0, vec3(2.2)); }
// cv2.remap INTER_LINEAR (1/32 texel), BORDER_REPLICATE or BORDER_WRAP
vec4 samp(sampler2D t, vec2 xy, bool wrap) {
  ivec2 sz = textureSize(t, 0);
  vec2 q = floor(xy * 32.0 + 0.5); vec2 i0 = floor(q / 32.0); vec2 fr = (q - i0 * 32.0) / 32.0;
  ivec2 a = ivec2(i0), b = a + 1;
  if (wrap) { a = ivec2(mod(vec2(a), vec2(sz))); b = ivec2(mod(vec2(b), vec2(sz))); }
  else { a = clamp(a, ivec2(0), sz - 1); b = clamp(b, ivec2(0), sz - 1); }
  return mix(mix(texelFetch(t, ivec2(a.x, a.y), 0), texelFetch(t, ivec2(b.x, a.y), 0), fr.x),
             mix(texelFetch(t, ivec2(a.x, b.y), 0), texelFetch(t, ivec2(b.x, b.y), 0), fr.x), fr.y);
}
// tsamp(tex, x, z, T): period T metres over the tile
vec4 ts512(float x, float z, float T) { return samp(uT512, vec2(x / T * 512.0 - 0.5, z / T * 512.0 - 0.5), true); }
vec4 ts256(float x, float z, float T) { return samp(uT256, vec2(x / T * 256.0 - 0.5, z / T * 256.0 - 0.5), true); }
float n1_(float x, float z, float T) { return ts512(x, z, T).r; }
float n2_(float x, float z, float T) { return ts512(x, z, T).g; }
vec3 rayDir(vec2 fc) { float dx = (fc.x - uRes.x * 0.5) / uFoc, dy = (fc.y - uRes.y * 0.5) / uFoc; return normalize(uCamF + dx * uCamR + dy * uCamU); }
vec4 dat(int row, int k) { return texelFetch(uData, ivec2(k, row), 0); }

// ---------------------------------------------------------------- moonlight, shadows, lamps (uw9r.light)
float spotGain(float Qx, float Qz, float g) {
  float du = (uYS - uSpot.y) / uLW.y; float qx = uSpot.x + uLW.x * du, qz = uSpot.z + uLW.z * du;
  return 1.0 + g * exp(-((Qx - qx) * (Qx - qx) + (Qz - qz) * (Qz - qz)) / (uSpotR * uSpotR));
}
float canVis(float X, float Z) { return 1.0 - 0.97 * samp(uCan, vec2((X - uCanO.x) / uCanO.z - 0.5, (Z - uCanO.y) / uCanO.z - 0.5), false).r; }
float lmShadow(vec3 P, int oid, float rad) {       // LightMap.shadow, bilinear taps; oid < 0: no self-exclusion
  ivec2 sz = textureSize(uLmH, 0);
  float u = (P.x - uLmK.x * P.y - uLmO.x) / uLmO.z, v = (P.z - uLmK.y * P.y - uLmO.y) / uLmO.z, y = P.y;
  vec2 tap[5] = vec2[5](vec2(0.0), vec2(rad, 0.35 * rad), vec2(-rad, -0.35 * rad), vec2(0.35 * rad, -rad), vec2(-0.35 * rad, rad));
  float acc = 0.0;
  for (int k = 0; k < 5; k++) {
    float uu = u + tap[k].x, vv = v + tap[k].y; float u0 = floor(uu), v0 = floor(vv); float fu = uu - u0, fv = vv - v0;
    for (int c = 0; c < 4; c++) {
      int ax = c & 1, by = c >> 1;
      float w = (ax == 0 ? 1.0 - fu : fu) * (by == 0 ? 1.0 - fv : fv);
      ivec2 ij = clamp(ivec2(int(u0) + ax, int(v0) + by), ivec2(0), sz - 1);
      bool occ = texelFetch(uLmH, ij, 0).r > y + 0.03;
      if (oid >= 0) occ = occ && int(texelFetch(uLmId, ij, 0).r) != oid + 1;
      acc += occ ? w : 0.0;
    }
  }
  return 1.0 - acc / 5.0;
}
vec3 light(vec3 P, vec3 N, vec3 alb, int oid, float ao, float wrap, bool floorLamp) {
  float y = P.y;
  float ndl = clamp((dot(N, uLW) + wrap) / (1.0 + wrap), 0.0, 1.0);
  float du = max(uYS - y, 0.0) / uLW.y;
  vec3 Tl = exp(-uSIGT * du);
  float Qx = P.x + uLW.x * du, Qz = P.z + uLW.z * du;
  float vis = canVis(Qx, Qz) * spotGain(Qx, Qz, uSpotG);
  float c = samp(uT512, vec2(Qx / uTc * 512.0 - 0.5, Qz / uTc * 512.0 - 0.5), true).a;
  float caus = 0.42 + 0.58 * c * ss(0.0, 1.2, du);
  float sh = lmShadow(P, oid, uShRad);
  if (uShFill > 0.0) sh = uShFill + (1.0 - uShFill) * sh;
  vec3 Lm = uMOONE * uMoon * (ndl * vis * caus * sh) * Tl;
  vec3 a = (uAMBT * (0.55 + 0.45 * N.y) + uAMBB * (0.45 - 0.45 * N.y)) * uAmb * (0.45 + 0.55 * clamp(y / uYS, 0.0, 1.0));
  a *= ao;
  vec3 L = Lm + a;
  vec3 l = uLampP - P; float d2 = dot(l, l), d = sqrt(d2);
  float nl = clamp((dot(N, l) / max(d, 1e-6) + 0.15) / 1.15, 0.0, 1.0);
  float li = floorLamp ? uLampI * uLampFloor : uLampI;
  L += uLampC * (li * nl / (d2 + 0.08)) * exp(-uSIGT * d);
  if (uLamp2I > 0.0) {                                // F8r: the lit table of contents' own light (final30_under.face_light)
    l = uLamp2P - P; d2 = dot(l, l); d = sqrt(d2);
    nl = clamp((dot(N, l) / max(d, 1e-6) + 0.15) / 1.15, 0.0, 1.0);
    li = floorLamp ? uLamp2I * uLampFloor : uLamp2I;
    L += uLamp2C * (li * nl / (d2 + 0.08)) * exp(-uSIGT * d);
  }
  return alb * L;
}

// ---------------------------------------------------------------- floor (shade_floor)
vec3 shadeFloor(vec3 P, float t) {
  float x = P.x, z = P.z;
  float n1 = n1_(x, z, 11.0), n2 = n2_(x, z, 3.1), n3 = ts256(x + 0.3, z, 0.8).r;
  vec3 base = mix(L_(58., 52., 40.), L_(126., 111., 85.), clamp(0.42 + 0.15 * n1 + 0.08 * n2 + 0.04 * n3, 0.0, 1.0));
  float k = 2.0 * PI / 0.17;
  float ph = (x * 0.83 + z * 0.56) * k + 2.4 * n1 + 0.9 * n2;
  float fade = ss(15.0, 4.0, t) * clamp(0.5 + 0.45 * n1, 0.0, 1.0);
  float sn = sin(ph), cs = cos(ph);
  vec3 alb = base * (0.90 + 0.17 * (0.5 + 0.5 * sn) * fade);
  const float A = 0.0045;
  vec3 N = normalize(vec3(-A * k * cs * 0.83 * fade, 1.0, -A * k * cs * 0.56 * fade));
  for (int i = 0; i < 210; i++) {
    if (i >= uNdec) break;
    vec4 d = dat(uDecRow + i, 0); vec2 d2 = dat(uDecRow + i, 1).xy;
    if (length(vec2(d.x - uCamPos.x, d.y - uCamPos.z)) > 22.0) continue;
    float cr = cos(d.w), sr = sin(d.w);
    float lx = ((x - d.x) * cr + (z - d.y) * sr) / d.z, lz = (-(x - d.x) * sr + (z - d.y) * cr) / d.z;
    float rr = length(vec2(lx, lz)), th = atan(lz, lx);
    if (rr > 1.3) continue;
    float seed = d2.y;
    if (d2.x < 1.5) {                                   // fallen leaf
      float ph1 = seed * 1.7;
      float Re = 1.0 + 0.09 * sin(5.0 * th + ph1) + 0.05 * sin(11.0 * th + 2.0 * ph1) + 0.12 * n2_(lx * 0.6 + seed, lz * 0.6, 1.0) * 0.5;
      if (mod(seed, 3.0) < 0.5 && cos(th - ph1) > 0.55) Re *= 0.55;
      float a = ss(1.0, 0.95, rr / Re);
      float hole = ss(0.62, 0.95, n2_(lx * 0.9 + 5.0 * seed, lz * 0.9, 1.6)) * ss(0.2, 0.6, rr);
      a *= (1.0 - hole);
      float q = abs(mod(th / (2.0 * PI) * 17.0, 1.0) - 0.5) * 2.0;
      float vein = exp(-pow((1.0 - q) * 17.0 * rr * 0.9, 2.0) / 0.6) * ss(0.03, 0.12, rr);
      vec3 lc = mix(L_(58., 43., 25.), L_(94., 70., 38.), clamp(0.5 + 0.35 * n1_(lx + seed, lz, 2.0), 0.0, 1.0));
      lc = lc * (1.0 + 0.35 * vein) * (1.0 - 0.3 * ss(0.8, 1.0, rr / Re));
      float silt = clamp(0.35 + 0.4 * n2_(lx * 0.5, lz * 0.5 + seed, 1.2), 0.0, 0.85);
      lc = mix(lc, alb, silt);
      alb = mix(alb, lc, a);
    } else {                                            // old seed pod
      float a = ss(1.0, 0.93, rr);
      vec3 pc = L_(59., 41., 20.) * (0.8 + 0.3 * ss(0.9, 0.5, rr));
      float hl = 0.0;
      for (int k2 = 0; k2 < 9; k2++) {
        float hx = 0.0, hz = 0.0;
        if (k2 > 0) { float aa = float(k2) * 2.0 * PI / 8.0 + seed; hx = 0.55 * cos(aa); hz = 0.55 * sin(aa); }
        hl = max(hl, ss(0.17, 0.11, length(vec2(lx - hx, lz - hz))));
      }
      pc *= (1.0 - 0.8 * hl);
      float rim = exp(-pow((rr - 0.93) / 0.07, 2.0));
      pc *= (1.0 + 0.6 * rim);
      alb = mix(alb, pc, a);
      N = normalize(N + vec3(lx, 0.0, lz) * (rim * 0.8));
    }
  }
  float aom = samp(uAO, vec2((x - uAoO.x) / uAoO.z - 0.5, (z - uAoO.y) / uAoO.z - 0.5), false).r;
  float ao = 1.0 - 0.62 * clamp(aom, 0.0, 1.0);
  return light(P, N, alb, -1, ao, 0.0, true);
}

// ---------------------------------------------------------------- 藕 (shade_segs)
struct Seg { vec3 A, u; float r, L, Lf; vec3 K; float rk; vec3 u2; float L2, r2; vec3 C; };
Seg seg(int i) {
  vec4 a = dat(i, 0), b = dat(i, 1), c = dat(i, 2), d = dat(i, 3), e = dat(i, 4), g = dat(i, 6);
  Seg s; s.A = a.xyz; s.u = vec3(a.w, b.x, b.y); s.r = b.z; s.L = b.w; s.Lf = c.x; s.K = c.yzw; s.rk = d.x; s.u2 = d.yzw;
  s.L2 = e.x; s.r2 = e.y; s.C = g.xyz; return s;
}
float PROF(float x, float Lx) { return 0.44 + 0.56 * pow(clamp(sin(PI * clamp(x / Lx, 0.0, 1.0)), 0.0, 1.0), 0.72); }
float sdLotus(vec3 P, Seg g) {
  vec3 d0 = P - g.A; float s = dot(d0, g.u); vec3 q = d0 - s * g.u; float rho = length(q);
  float R = g.r * PROF(s + 0.05 * g.r, g.Lf);
  float db = max(max((rho - R) * 0.8, s - g.L), -s);
  vec3 dk_ = P - g.K; float sk = dot(dk_, g.u);
  float dk = (sqrt((sk / 0.56) * (sk / 0.56) + (dot(dk_, dk_) - sk * sk)) - g.rk) * 0.56;
  float s2 = dot(d0, g.u2); vec3 q2 = d0 - s2 * g.u2; float rho2 = length(q2);
  float R2 = g.r2 * PROF(s2 + 0.05 * g.r, g.L2 / 0.9);
  float ds = max(max((rho2 - R2) * 0.8, -s2), s2 - g.L2);
  return min(min(db, dk), ds);
}
vec3 shadeSeg(vec3 P, vec3 D, int i, int part) {
  Seg g = seg(i);
  const float e = 0.003;
  vec3 N = normalize(vec3(sdLotus(P + vec3(e, 0, 0), g) - sdLotus(P - vec3(e, 0, 0), g), sdLotus(P + vec3(0, e, 0), g) - sdLotus(P - vec3(0, e, 0), g),
                          sdLotus(P + vec3(0, 0, e), g) - sdLotus(P - vec3(0, 0, e), g)));
  if (part == 1) N = g.u;
  vec3 E1 = normalize(cross(vec3(0, 1, 0), g.u)), E2 = cross(g.u, E1);
  vec3 A2 = g.A + g.u * g.r; float sd = float(i + 3);
  vec3 d = P - A2; float sax = dot(d, g.u); float phi = atan(dot(d, E2), dot(d, E1)); float arc = phi * g.r;
  vec4 t1 = ts512(sax + sd * 3.1, arc + sd * 1.3, 0.62);
  float sp = t1.b;
  float n2 = n2_(sax * 1.3 + sd * 7.0, arc * 1.3, 1.7), n1 = n1_(sax * 0.6 + sd * 5.0, arc * 0.6, 3.0);
  vec3 SKIN = L_(205., 185., 143.), SKIN_D = L_(117., 85., 58.), MUD_ST = L_(70., 55., 38.), SILT = L_(142., 132., 108.);
  vec3 alb = SKIN * (0.90 + 0.09 * n2);
  alb = mix(alb, SKIN_D, clamp(0.75 * sp, 0.0, 0.8));
  float lng = 0.5 + 0.5 * sin(arc * 2.0 * PI / 0.05 + n2 * 0.6);
  alb *= (0.96 + 0.05 * lng);
  float st = ss(0.10, -0.55, N.y + 0.15 * n1) * 0.85 + ss(0.22, 0.02, P.y + 0.04 * n2) * 0.6;
  alb = mix(alb, MUD_ST, clamp(st, 0.0, 0.92));
  float sl = ss(0.30, 0.85, N.y + 0.18 * n1) * 0.8;
  alb = mix(alb, SILT * (0.9 + 0.12 * n2), sl);
  float sA = sax + g.r;
  float nb = exp(-pow((sA / g.r - 0.10) / 0.10, 2.0)) * (part == 0 ? 1.0 : 0.0);
  alb = mix(alb, SKIN_D * 0.55, clamp(nb * 0.8 + (part == 3 ? 0.55 : 0.0) + (part == 4 ? 0.25 : 0.0), 0.0, 0.9));
  float ring = exp(-pow((sA / g.r + 0.02) / 0.05, 2.0)) * (part != 1 ? 1.0 : 0.0);
  alb *= (1.0 - 0.45 * ring);
  vec3 em = vec3(0.0);
  if (part == 1) {                                    // the cut face: 玄奘's (F8a / the reveal / F8b by uFaceWs) or face_generic
    float rf = g.r * PROF(g.L + 0.05 * g.r, g.Lf);
    float fx = dot(P - g.C, E1) / rf, fy = dot(P - g.C, E2) / rf;
    if (i == 0) {
      float Nn = 1024.0, c = Nn / 2.0, Rt = Nn * 0.47;
      vec2 uv = vec2(c + fx * Rt - 0.5, c - fy * Rt - 0.5);
      vec3 aA = samp(uFaceAlb, uv, false).rgb, aB = samp(uFaceAlb, uv + vec2(0.0, 1024.0), false).rgb;
      vec3 eA = samp(uFaceEm, uv, false).rgb, eB = samp(uFaceEm, uv + vec2(0.0, 1024.0), false).rgb;
      alb = aA * uFaceWs.x + aB * uFaceWs.z; em = eA * uFaceWs.x + eB * uFaceWs.z;
      if (uFaceWs.y > 0.0) {                          // the reveal: albedo at rows 3072.., emission maps at 4096 + 1024 k
        vec3 eR = vec3(0.0);
        for (int k = 0; k < 7; k++) if (uFaceEW[k] > 0.0) eR += uFaceEW[k] * samp(uFaceAlb, uv + vec2(0.0, 4096.0 + 1024.0 * float(k)), false).rgb;
        alb += samp(uFaceAlb, uv + vec2(0.0, 3072.0), false).rgb * uFaceWs.y; em += eR * uFaceWs.y;
      }
    } else {
      float Nn = 512.0, c = Nn / 2.0, Rt = Nn * 0.47;
      vec2 uv = vec2(c + fx * Rt - 0.5, c - fy * Rt - 0.5);
      alb = samp(uFaceAlb, clamp(uv, vec2(0.0), vec2(511.0)) + vec2(0.0, 2048.0), false).rgb;
    }
  }
  vec4 lp = dat(i, 7);                                 // label: (enabled + 2 flipA + 4 flipB, phic, label index, kind x)
  int fl = int(lp.x + 0.5);
  if (part == 0 && (fl & 1) == 1) {
    float Ls = min(0.62, 0.42 * g.L), s0 = 0.14 * g.L + 0.05, wphi = 0.075 / g.r;
    float sp_ = dot(g.C - P, g.u);
    float dphi = mod(phi - lp.y + PI, 2.0 * PI) - PI;
    float a_ = (sp_ - s0) / Ls, b_ = (dphi + wphi) / (2.0 * wphi);
    if (a_ >= 0.0 && a_ <= 1.0 && b_ >= 0.0 && b_ <= 1.0) {
      float aa = (fl & 2) != 0 ? a_ : 1.0 - a_;
      float bb = (fl & 4) != 0 ? 1.0 - b_ : b_;
      vec2 uv = vec2(aa * 419.0, bb * 103.0 + lp.z * 104.0);
      vec2 ae = samp(uLabAE, uv, false).rg; vec3 lc = samp(uLabC, uv, false).rgb;
      float al = ae.r * (lp.w > 0.5 ? 0.97 : 0.62);
      alb = mix(alb, lc * 0.85, al);
      if (lp.w > 0.5) em += L_(127., 227., 255.) * (ae.g * uLabelEm);
    }
  }
  float ao = 0.30 + 0.70 * ss(-0.02, 0.20, P.y) * (0.75 + 0.25 * clamp(N.y + 0.6, 0.0, 1.0));
  if (part == 1) ao = max(ao, uFaceAo);
  return light(P, N, alb, i, ao, 0.0, false) + em;
}

// ---------------------------------------------------------------- stems etc. (shade_caps)
vec3 shadeCap(vec3 P, vec3 D, int j) {
  int row = uNseg + j;
  vec4 a0 = dat(row, 0), a1 = dat(row, 1), a2 = dat(row, 2);
  vec3 pa = a0.xyz, pb = vec3(a0.w, a1.x, a1.y); float r = a1.z, own = a1.w; int mat = int(a2.x + 0.5); float S0 = a2.y, S1 = a2.z;
  vec3 ab = pb - pa; float L2 = max(dot(ab, ab), 1e-9);
  float tau = clamp(dot(P - pa, ab) / L2, 0.0, 1.0);
  vec3 N = normalize(P - (pa + ab * tau));
  float s = S0 + tau * (S1 - S0);
  vec3 a = ab / sqrt(L2);
  vec3 ref = abs(a.y) > 0.9 ? vec3(1, 0, 0) : vec3(0, 1, 0);
  vec3 e1 = normalize(cross(a, ref)), e2 = cross(a, e1);
  float phi = atan(dot(N, e2), dot(N, e1));
  float arc = phi * r + own * 0.37;
  float pr = ts256(arc, s + own * 0.71, 0.32).g;
  float n2 = n2_(arc * 2.0 + own, s * 0.5, 2.0);
  vec3 alb = mix(L_(90., 85., 54.), L_(77., 123., 58.), ss(0.15, 1.4, s + 0.2 * n2)) * (0.92 + 0.08 * sin(phi * 22.0 + n2));
  alb *= (1.0 - 0.45 * pr);
  vec3 em = vec3(0.0);
  if (mat == 4) { float sp = 0.5 + 0.5 * sin(phi * 1.0 + s * 34.0); alb = mix(L_(110., 138., 62.), L_(163., 184., 101.), 0.35 + 0.5 * sp); }
  if (mat == 5) {
    alb = mix(L_(227., 216., 190.), L_(201., 169., 154.), ss(0.6, 1.3, s)) * (0.9 + 0.1 * n2);
    alb = mix(alb, L_(70., 55., 38.), clamp(ss(0.2, -0.6, N.y) * 0.8, 0.0, 1.0));
  }
  float rim = pow(max(1.0 - abs(dot(N, D)), 0.0), 2.2);          // a ray straight at the axis: |N.D| rounds past 1 -> NaN (r30 续 4)
  float back = clamp(0.35 + 0.65 * dot(D, uLW), 0.0, 1.0);
  vec3 tl = exp(-uSIGT * (max(uYS - P.y, 0.0) / uLW.y));
  if (mat <= 3) em += L_(169., 212., 122.) * (0.10 * rim * back) * tl * uStemRim;
  if (mat == 1) {
    float pulse = 0.0;
    for (int k = 0; k < 4; k++) pulse += exp(-pow((mod(s - uXflow - float(k) * 0.9, 3.6) - 1.8) / 0.22, 2.0));
    float core = pow(abs(dot(N, D)), 2.0);
    em += L_(127., 227., 255.) * ((0.05 + 0.20 * pulse) * (0.35 + 0.65 * core) * uXstem);
    alb = mix(alb, L_(94., 154., 138.), 0.35);
  }
  if (mat == 2) em += L_(139., 240., 160.) * 0.025;
  int oid = own >= 0.0 ? 1000 + int(own) : 5000 - int(own);
  return light(P, N, alb, oid, 1.0, 0.25, false) + em;
}

// ---------------------------------------------------------------- the water surface from below (shade_ceiling)
vec3 skyHalf(vec2 xy, int off, int h) {             // samp() clamped inside one of the two stacked skies
  ivec2 sz = textureSize(uSky, 0);
  vec2 q = floor(xy * 32.0 + 0.5); vec2 i0 = floor(q / 32.0); vec2 fr = (q - i0 * 32.0) / 32.0;
  ivec2 a = ivec2(i0), b = a + 1;
  a = clamp(a, ivec2(0), ivec2(sz.x - 1, h - 1)) + ivec2(0, off); b = clamp(b, ivec2(0), ivec2(sz.x - 1, h - 1)) + ivec2(0, off);
  return mix(mix(texelFetch(uSky, ivec2(a.x, a.y), 0).rgb, texelFetch(uSky, ivec2(b.x, a.y), 0).rgb, fr.x),
             mix(texelFetch(uSky, ivec2(a.x, b.y), 0).rgb, texelFetch(uSky, ivec2(b.x, b.y), 0).rgb, fr.x), fr.y);
}
vec3 skyLookup(vec3 d) {                              // the night sky (rows 0..h-1) and, from 58.0 s, F9's with the cloud base (rows h..2h-1)
  float y = clamp(d.y, 0.0, 1.0);
  float el = degrees(asin(y)), az = degrees(atan(d.x, d.z));
  ivec2 sz = textureSize(uSky, 0); int h = sz.y / 2;
  vec2 xy = vec2((az + 180.0) / 360.0 * float(sz.x) - 0.5, el / 90.0 * float(h) - 0.5);
  vec3 s0 = skyHalf(xy, 0, h);
  return uDeckW > 0.0 ? s0 * (1.0 - uDeckW) + skyHalf(xy, h, h) * uDeckW : s0;
}
vec3 shadeCeil(vec3 P, vec3 D) {
  float x = P.x, z = P.z;
  vec2 gs = samp(uWave, vec2(x / uTw * 512.0 - 0.5, z / uTw * 512.0 - 0.5), true).rg;
  vec3 nd = normalize(vec3(gs.x, -1.0, gs.y));
  float cosi = -dot(D, nd); float eta = uNEFF;
  float k = 1.0 - eta * eta * (1.0 - cosi * cosi);
  bool tir = k < 0.0; float ck = sqrt(max(k, 0.0));
  vec3 Ta = normalize(eta * D + (eta * cosi - ck) * nd);
  float F0 = pow((eta - 1.0) / (eta + 1.0), 2.0);
  float Fr = tir ? 1.0 : F0 + (1.0 - F0) * pow(max(1.0 - ck, 0.0), 5.0);
  vec3 sky = skyLookup(Ta);
  float sil = 0.0; vec3 silc = vec3(0.0); float win = tir ? 0.0 : 1.0;
  for (int i = 0; i < 96; i++) {
    if (i >= uNstand) break;
    vec4 l = uStand[i]; vec3 nL = uStandN[i].xyz; float rot = uStandN[i].w; bool isx = i == uStandX;
    float hh = l.z; float den = dot(Ta, nL);
    float tt = ((l.x - x) * nL.x + hh * nL.y + (l.y - z) * nL.z) / (abs(den) < 1e-4 ? 1e-4 : den);
    tt = tt > 0.0 ? tt : 1e9;
    vec3 dv = vec3(x + Ta.x * tt - l.x, Ta.y * tt - hh, z + Ta.z * tt - l.y);
    float rr = length(dv) / l.w;
    float ts_ = max(((l.x - x) * Ta.x + (l.y - z) * Ta.z) / max(Ta.x * Ta.x + Ta.z * Ta.z, 1e-6), 0.0);
    float hs = Ta.y * ts_; float ds_ = length(vec2(x + Ta.x * ts_ - l.x, z + Ta.z * ts_ - l.y));
    if (rr > 1.09 && (ds_ >= 0.05 || hs >= hh || win == 0.0)) continue;   // misses the leaf (Re >= 0.92) and its stem: no change
    vec3 e1 = normalize(cross(nL, vec3(0, 0, 1))), e2 = cross(nL, e1);
    float th = atan(dot(dv, e2), dot(dv, e1)) - rot;
    float Re = 1.0 + 0.05 * sin(6.0 * th) + 0.03 * sin(11.0 * th + 1.0);
    float a = ss(1.0, 0.97, rr / Re) * win;
    float q = abs(mod(th / (2.0 * PI) * 19.0, 1.0) - 0.5) * 2.0;
    float vein = exp(-pow((1.0 - q) * 19.0 * rr * 0.55, 2.0) / 0.5) * ss(0.04, 0.15, rr);
    float back = clamp((dot(Ta, uMOONAIR) - 0.80) / 0.2, 0.0, 1.0);
    vec3 c = L_(34., 51., 26.) * 0.05 + L_(184., 216., 106.) * (0.10 * back * (1.0 - 0.7 * vein));
    if (isx) c += L_(127., 227., 255.) * (0.9 * vein + 0.04);            // 玄奘's leaf ('x')
    c += L_(221., 235., 255.) * (ss(0.90, 0.99, rr / Re) * (0.25 + 1.2 * back));
    float sa = ss(0.05, 0.03, ds_) * (hs < hh ? 1.0 : 0.0) * win * (1.0 - a);
    a = max(a, sa);
    if (a > sil) silc = c;
    if (sa > 0.5) silc = L_(26., 36., 20.) * 0.2 + (isx ? L_(127., 227., 255.) * 0.3 : vec3(0.0));
    sil = max(sil, a);
  }
  vec3 air = sky * (1.0 - sil) + silc * sil;
  vec3 mirror = uAMBT * 0.55 * (0.8 + 0.4 * (gs.x * 4.0 + 0.5));
  vec3 outc = air * (1.0 - Fr) + mirror * Fr;
  // floating leaves' undersides (Canopy.near: nearest texel for leaf / r / angle, bilinear mask)
  vec2 uv = vec2((x - uCanO.x) / uCanO.z - 0.5, (z - uCanO.y) / uCanO.z - 0.5);
  float msk = samp(uCan, uv, false).g;
  vec4 cn; uint kd;
  vec2 uf = vec2((x - uFineO.x) / uFineO.z - 0.5, (z - uFineO.y) / uFineO.z - 0.5); ivec2 fz = textureSize(uCanF, 0);
  bool fine = uFineO.w > 0.5 && uf.x >= 0.0 && uf.x <= float(fz.x - 1) && uf.y >= 0.0 && uf.y <= float(fz.y - 1);
  if (fine) {                                         // (mask, kind, r, angle) at 2.5 mm (final30_under.near_fine)
    msk = samp(uCanF, uf, false).r;
    ivec2 ij = clamp(ivec2(roundEven(uf.x), roundEven(uf.y)), ivec2(0), fz - 1);
    vec4 f4 = texelFetch(uCanF, ij, 0); cn = vec4(0.0, f4.r, f4.b, f4.a); kd = uint(f4.g + 0.5);
  } else {
    ivec2 sz = textureSize(uCan, 0);
    ivec2 ij = clamp(ivec2(roundEven(uv.x), roundEven(uv.y)), ivec2(0), sz - 1);
    cn = texelFetch(uCan, ij, 0); kd = texelFetch(uCanK, ij, 0).r;
  }
  if (msk > 0.02) {
    float rr = clamp(cn.b, 0.0, 1.0), th = cn.a;
    float q = abs(mod(th / (2.0 * PI) * 21.0, 1.0) - 0.5) * 2.0;
    float vein = exp(-pow((1.0 - q) * 21.0 * rr * 0.5, 2.0) / 0.45) * ss(0.03, 0.12, rr) * (1.0 - 0.5 * rr);
    float sub = n2_(x * 1.5, z * 1.5, 1.5);
    float cell = 0.5 + 0.5 * sin(rr * 60.0 + sub * 2.0);
    vec3 lam = L_(62., 82., 38.) * (0.10 + 0.05 * cell) * (1.0 - 0.65 * vein);
    lam += L_(90., 42., 58.) * 0.03 * ss(0.6, 1.0, rr);
    lam *= (1.0 - 0.7 * ss(0.08, 0.0, rr));
    float rim = ss(0.93, 0.99, rr) * (1.0 - ss(0.99, 1.02, rr));
    lam += L_(207., 230., 224.) * 0.10 * rim * (0.3 + 1.2 * win);
    if (kd == 3u) lam += L_(127., 227., 255.) * (vein * 1.4 + 0.06);
    if (kd == 2u) lam += L_(139., 240., 160.) * (vein * 0.5 + 0.02);
    float a = clamp(msk, 0.0, 1.0);
    outc = outc * (1.0 - a) + lam * a;
  }
  return outc;
}

void main() {
  vec4 g = texelFetch(uG, ivec2(gl_FragCoord.xy), 0);
  float T = g.x; int kind = int(g.y + 0.5), id = int(g.z + 0.5), part = int(g.w + 0.5);
  vec3 D = rayDir(gl_FragCoord.xy), O = uCamPos;
  float Tc = T < INF * 0.5 ? T : 80.0;
  vec3 P = O + D * Tc;
  vec3 rad = vec3(0.0);
  if (kind == 1) rad = shadeFloor(P, Tc);
  else if (kind == 2) rad = shadeCeil(P, D);
  else if (kind == 3) rad = shadeSeg(P, D, id, part);
  else if (kind == 4) rad = shadeCap(P, D, id);
  o = vec4(rad * exp(-uSIGT * min(Tc, 200.0)), Tc);
}`;

/** froxel in-scatter (uw9r.froxels), stacked: slice k (0..nk) of a W2 x H2 grid lives in GL rows k*H2 .. k*H2+H2-1; each fragment
 *  marches slices 0..k-1 (3 jittered samples each) and writes the accumulated S */
export const FROX_FS = `#version 300 es
precision highp float;
precision highp int;
precision highp usampler2D;
out vec4 o;
uniform vec3 uCamPos, uCamF, uCamR, uCamU; uniform float uF2; uniform ivec2 uG2; uniform int uNk; uniform float uTmax;
uniform sampler2D uJit, uCausL, uCan, uLmH; uniform usampler2D uLmId;
uniform float uYS, uMoon, uShaft, uFogAmb, uHgW, uCausLT; uniform vec3 uSIGT, uSIGS, uMOONE, uLW, uAMBT, uAMBB;
uniform vec4 uSpot; uniform float uSpotR, uSpotGF;
uniform vec3 uCanO, uLmO; uniform vec2 uLmK;
uniform vec3 uLampP, uLampC; uniform float uLampI, uLampFog; uniform vec3 uLamp2P, uLamp2C; uniform float uLamp2I;
const float PI = 3.141592653589793;
vec4 samp(sampler2D t, vec2 xy, bool wrap) {
  ivec2 sz = textureSize(t, 0);
  vec2 q = floor(xy * 32.0 + 0.5); vec2 i0 = floor(q / 32.0); vec2 fr = (q - i0 * 32.0) / 32.0;
  ivec2 a = ivec2(i0), b = a + 1;
  if (wrap) { a = ivec2(mod(vec2(a), vec2(sz))); b = ivec2(mod(vec2(b), vec2(sz))); }
  else { a = clamp(a, ivec2(0), sz - 1); b = clamp(b, ivec2(0), sz - 1); }
  return mix(mix(texelFetch(t, ivec2(a.x, a.y), 0), texelFetch(t, ivec2(b.x, a.y), 0), fr.x),
             mix(texelFetch(t, ivec2(a.x, b.y), 0), texelFetch(t, ivec2(b.x, b.y), 0), fr.x), fr.y);
}
float edge(int k) { return uTmax * pow(float(k) / float(uNk), 1.7); }
float HG(float c, float g) { return (1.0 - g * g) / (4.0 * PI * pow(1.0 + g * g - 2.0 * g * c, 1.5)); }
float shadowN(vec3 P) {
  ivec2 sz = textureSize(uLmH, 0);
  float u = (P.x - uLmK.x * P.y - uLmO.x) / uLmO.z, v = (P.z - uLmK.y * P.y - uLmO.y) / uLmO.z;
  const float rad = 1.6;
  vec2 tap[5] = vec2[5](vec2(0.0), vec2(rad, 0.35 * rad), vec2(-rad, -0.35 * rad), vec2(0.35 * rad, -rad), vec2(-0.35 * rad, rad));
  float acc = 0.0;
  for (int k = 0; k < 5; k++) {
    ivec2 ij = clamp(ivec2(roundEven(u + tap[k].x), roundEven(v + tap[k].y)), ivec2(0), sz - 1);
    acc += texelFetch(uLmH, ij, 0).r > P.y + 0.03 ? 1.0 : 0.0;
  }
  return 1.0 - acc / 5.0;
}
void main() {
  int gx = int(gl_FragCoord.x), gy = int(gl_FragCoord.y);
  int k = gy / uG2.y, r = gy - k * uG2.y; int fy = uG2.y - 1 - r, fx = gx;
  float dx = (float(fx) + 0.5 - float(uG2.x) * 0.5) / uF2, dy = -(float(fy) + 0.5 - float(uG2.y) * 0.5) / uF2;
  vec3 D = normalize(uCamF + dx * uCamR + dy * uCamU), O = uCamPos;
  float jit = texelFetch(uJit, ivec2(fx, fy), 0).r;
  float ph = uHgW * HG(dot(D, uLW), 0.5) + (1.0 - uHgW) / (4.0 * PI);
  float dq = (uYS - uSpot.y) / uLW.y; float qx0 = uSpot.x + uLW.x * dq, qz0 = uSpot.z + uLW.z * dq;
  vec3 S = vec3(0.0);
  for (int kk = 0; kk < 64; kk++) {
    if (kk >= k) break;
    float t0 = edge(kk), t1 = edge(kk + 1), dt = (t1 - t0) / 3.0;
    for (int j = 0; j < 3; j++) {
      float tt = t0 + (float(j) + jit) * dt;
      vec3 X = O + D * tt; float y = X.y;
      float inside = (y > 0.0 && y < uYS) ? 1.0 : 0.0;
      float du = max(uYS - y, 0.0) / uLW.y;
      vec3 Tl = exp(-uSIGT * du);
      float Qx = X.x + uLW.x * du, Qz = X.z + uLW.z * du;
      float vis = (1.0 - 0.97 * samp(uCan, vec2((Qx - uCanO.x) / uCanO.z - 0.5, (Qz - uCanO.y) / uCanO.z - 0.5), false).r)
                  * (1.0 + uSpotGF * exp(-((Qx - qx0) * (Qx - qx0) + (Qz - qz0) * (Qz - qz0)) / (uSpotR * uSpotR)));
      float cl = samp(uCausL, vec2(Qx * 0.7 / uCausLT * 512.0 - 0.5, Qz * 0.7 / uCausLT * 512.0 - 0.5), true).r;
      float sh = shadowN(X);
      vec3 Tv = exp(-uSIGT * tt);
      vec3 L = uMOONE * uMoon * uShaft * (vis * (0.55 + 0.45 * cl) * sh * ph) * Tl;
      L += (uAMBB + (uAMBT - uAMBB) * clamp(y / uYS, 0.0, 1.0)) * uFogAmb * 0.25;
      vec3 dd = X - uLampP; float d2 = dot(dd, dd);
      L += uLampC * (uLampI / (4.0 * PI * (d2 + 0.03))) * exp(-uSIGT * sqrt(d2)) * uLampFog;
      if (uLamp2I > 0.0) { dd = X - uLamp2P; d2 = dot(dd, dd); L += uLamp2C * (uLamp2I / (4.0 * PI * (d2 + 0.03))) * exp(-uSIGT * sqrt(d2)) * uLampFog; }
      S += Tv * uSIGS * L * (dt * inside);
    }
  }
  o = vec4(S, 1.0);
}`;

/** apply_froxels: bilinear in screen (cv2.resize: half-pixel centres, edge clamp), tent weights in depth; adds to the hdr */
export const FOG_FS = `#version 300 es
precision highp float;
precision highp int;
out vec4 o;
uniform sampler2D uHdr, uFrox; uniform ivec2 uG2; uniform int uNk; uniform float uTmax; uniform vec2 uRes;
float edge(int k) { return uTmax * pow(float(k) / float(uNk), 1.7); }
vec3 slice(int k, vec2 s) {
  vec2 a = floor(s); vec2 f = s - a;
  ivec2 p0 = clamp(ivec2(a), ivec2(0), uG2 - 1), p1 = clamp(ivec2(a) + 1, ivec2(0), uG2 - 1);
  int b = k * uG2.y;
  vec3 c00 = texelFetch(uFrox, ivec2(p0.x, b + uG2.y - 1 - p0.y), 0).rgb, c10 = texelFetch(uFrox, ivec2(p1.x, b + uG2.y - 1 - p0.y), 0).rgb;
  vec3 c01 = texelFetch(uFrox, ivec2(p0.x, b + uG2.y - 1 - p1.y), 0).rgb, c11 = texelFetch(uFrox, ivec2(p1.x, b + uG2.y - 1 - p1.y), 0).rgb;
  return mix(mix(c00, c10, f.x), mix(c01, c11, f.x), f.y);
}
void main() {
  vec4 h = texelFetch(uHdr, ivec2(gl_FragCoord.xy), 0);
  float t = clamp(h.a, 0.0, edge(uNk));
  vec2 img = vec2(gl_FragCoord.x, uRes.y - gl_FragCoord.y);
  vec2 s = vec2(img.x * float(uG2.x) / uRes.x - 0.5, img.y * float(uG2.y) / uRes.y - 0.5);
  vec3 acc = vec3(0.0);
  for (int k = 0; k <= 64; k++) {
    if (k > uNk) break;
    float ek = edge(k), lo = k > 0 ? edge(k - 1) : ek - 1.0, hi = k + 1 <= uNk ? edge(k + 1) : edge(uNk) + 1.0;
    float wk = t <= ek ? (t - lo) / max(ek - lo, 1e-6) : (hi - t) / max(hi - ek, 1e-6);
    wk = clamp(wk, 0.0, 1.0);
    if (k == 0 && t <= ek) wk = 1.0;
    if (wk > 0.0) acc += slice(k, s) * wk;
  }
  o = vec4(h.rgb + acc, 1.0);
}`;
