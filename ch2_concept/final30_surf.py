#!/usr/bin/env python3
"""
第 30 轮（续 9）· 荷塘的水面：一份布局贯穿 36–62.2 s（空中 final30_pond、水下 / 回程 A final30_under 都用它）。
用户定的四处（「All as recommended」，2026-11-05）：
  1. 粉荷在 r25（叶心外 1.7 m、−60°，F8m / F8w 的位置），花茎从玄奘那节藕出来（水下跟着斜过去）
  2. 玄奘立叶：鸟站着时平，45.7–46.6 s 弹走后回到 F8a / F8m / F8w 的斜度（这一条在 final30_pond.xz_at，渲染时用）
  3. 立叶林：空着的浮叶 30 % 立起来（0.35–1.4 m），避开镜头的路（空中、水下）、鸟的弧线、入水点、玄奘的叶边、关系网、花苞
  4. 俯冲时镜头贴着飞过的 6 片浮叶挪开（空中、水下都少这 6 片）
续 11：莫贺延碛开的花（F7，38.9 s 开）是世界里的一朵花，空中、水下都有（它的茎伸到泥里）。
位置照预演：scene.json 的 967 片浮叶、55 个花苞；殿堂先定下来的照殿堂：浮叶的转角（rot）、玄奘立叶的大小（×1.12）和它的茎。
python final30_surf.py   -> 打印数目
"""
import os, sys, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import final30_under as FU
from uw9r import YS, nz
from uw9 import make_stem
import m8

SCN = FU.SCN; U_ = FU.U_; LV = SCN['leaves']
I_XZ = int(np.argmin(LV['dT']))                      # 「玄奘」: the previz's target leaf (dT 0)
STEM_B = np.array([-1.12, 0.40, 7.48])               # 玄奘's stalk leaves its 藕 node here (m8.STEM_BASE; the hall's node top)
LOTUS = np.array([0.052, YS + 0.78, 8.743])          # uw9r.LOTUS_R25 (F8m / F8w): 1.7 m out of 玄奘's leaf centre, bearing -60 deg
XZ_RK = 1.12                                         # 玄奘's standing leaf is drawn 1.12 x its pad (pond9, the hall)
FOREST_P, FOREST_H, FOREST_TILT = 0.30, (0.35, 1.4), 0.18     # share of free pads that stand (pond9 11 %; the previz pads are sparser:
                                                               # 0.30 puts F8m's ~50 standing leaves in its view), how high (m), how tilted
FLOWER_P, FLOWER_LANE = 0.25, 4.0                              # a stalk by a quarter of the previz buds (F8m shows ~5); none within 4 m of the air lens path
KEEP_LANE, KEEP_ARC, KEEP_E, KEEP_XZ, KEEP_NET = 3.0, 1.5, 2.5, 1.5, 0.6   # m: lens path 43.6–49.85, bird's arc, entry, 玄奘's rim, relations
KEEP_UW = 0.5                                        # m beyond FU.CLEAR_R: standing leaves' stems off the underwater lens path 49.85–59.2 (the hall keeps 1.7 m)
T_AIR0 = 43.6
CLEAR_PAD, CLEAR_H = 0.5, 1.0                        # m: no floating pad within 0.5 m of the lens path while the lens is under 1 m above the water
                                                     # (the dive skims the pads; F8w keeps open water round its lens)


def lane():
    """the air lens path the pads / standing leaves are cleared along: v7's (r31: the lens drifts sideways at the apex now, by up
    to ~0.5 m; clearing along the new path would keep one more standing leaf and change the hall's layout)"""
    return FU.sl2uw(m8.cam_pos(np.arange(T_AIR0, 49.85, 1 / 30.0), drift=False))
def lane_uw():
    return np.array([FU.cam_at(t).pos for t in np.arange(49.85, FU.T_END + 1e-9, 1 / 60.0)])
def bird_arc():
    ts = np.arange(m8.TL, m8.TENT, 0.01); return FU.sl2uw(np.asarray(m8.bird_pos(ts)).reshape(len(ts), -1)[:, :3])
def seg_dist(px, pz, A, B):
    """horizontal distance from (px, pz) to the segments A -> B ((x, z) rows)"""
    ab = B - A; t = np.clip(((px - A[:, 0]) * ab[:, 0] + (pz - A[:, 1]) * ab[:, 1]) / np.maximum((ab ** 2).sum(1), 1e-9), 0, 1)
    return float(np.hypot(px - (A[:, 0] + t * ab[:, 0]), pz - (A[:, 1] + t * ab[:, 1])).min())
def hdist(C, P):
    """horizontal distance between the point rows C and P"""
    P = np.atleast_2d(P); return float(np.hypot(C[:, 0][:, None] - P[None, :, 0], C[:, 2][:, None] - P[None, :, 2]).min())


def world_pond(seed=7):
    """the pond's surface: leaves (every previz pad but the cleared; 'stand' = h for the standing ones), stand (standing leaves, 玄奘 last),
    stems (standing leaves', flowers' (mat 3, the hero first, 'hero'), 玄奘's (the hall's, kind 'x')), flowers (tops, the hero first)"""
    rng = np.random.default_rng(seed + 500)
    n = len(LV['x'])
    P = FU.u2uw(np.stack([np.array(LV['x'], float), np.zeros(n), np.array(LV['z'], float)], -1))
    R = np.array(LV['r'], float) * U_; ent = np.array(LV['ent']); bud = np.array(LV['bud'])
    CP = lane(); CU = lane_uw(); BA = bird_arc(); E = FU.sl2uw(np.asarray(m8.E, float))[0]
    EA = np.array([[P[i, 0], P[i, 2]] for i, j, h in SCN['edges']]); EB = np.array([[P[j, 0], P[j, 2]] for i, j, h in SCN['edges']])
    XZ = P[I_XZ]
    HW = FU.world_from_previz(surf=False)            # the hall came first: its pads' turn (rot) and 玄奘's stalk stay as they were there
    rot_hall = {l['idx']: l['rot'] for l in HW['leaves']}
    xst_hall = [s for s in HW['stems'] if s.get('name') == '玄奘'][0]
    TS_ = np.arange(48.0, 49.86, 1 / 120.0); CD = FU.sl2uw(m8.cam_pos(TS_, drift=False));   # (r31: v7's path, as lane())
    CD = CD[(CD[:, 1] - YS > 0) & (CD[:, 1] - YS < CLEAR_H)]
    cleared = []
    leaves, stand, stems, flowers = [], [], [], []
    for i in range(n):
        u_, h_, tx, tz, rot = rng.random(), rng.uniform(*FOREST_H), rng.normal(0, FOREST_TILT), rng.normal(0, FOREST_TILT), rng.uniform(0, 6.283)   # drawn for every pad
        rot = rot_hall.get(i, rot)
        if R[i] < 0.05 and i != I_XZ: continue          # (one previz pad is hidden with r = 0)
        if i != I_XZ and len(CD) and (np.hypot(CD[:, 0] - P[i, 0], CD[:, 2] - P[i, 2]) - R[i]).min() < CLEAR_PAD:
            cleared.append(i); continue
        l = dict(x=float(P[i, 0]), z=float(P[i, 2]), R=float(R[i]), rot=float(rot), kind='n', name=None, seg=-1, idx=i)
        leaves.append(l)
        if i == I_XZ: l.update(kind='x', name='玄奘'); continue
        if u_ >= FOREST_P or ent[i] or bud[i]: continue
        x, z, r = l['x'], l['z'], l['R'] * 0.92
        if np.hypot(CP[:, 0] - x, CP[:, 2] - z).min() < KEEP_LANE + r: continue
        if np.hypot(CU[:, 0] - x, CU[:, 2] - z).min() < FU.CLEAR_R + KEEP_UW: continue
        if np.linalg.norm(BA - np.array([x, YS + h_, z]), axis=1).min() < KEEP_ARC + r: continue
        if math.hypot(E[0] - x, E[2] - z) < KEEP_E + r: continue
        if math.hypot(XZ[0] - x, XZ[2] - z) < R[I_XZ] + KEEP_XZ + r: continue
        if seg_dist(x, z, EA, EB) < KEEP_NET + r: continue
        l['stand'] = h_
        stand.append(dict(x=x, z=z, h=h_, R=r, kind='n', name=None, leaf=len(leaves) - 1, n=nz(np.array([tx, 1.0, tz])), rot=l['rot'], idx=i))
        stems.append(make_stem(np.array([x + rng.normal(0, 0.15), -0.05, z + rng.normal(0, 0.15)]), np.array([x, YS + h_, z]), rng,
                               r=rng.uniform(0.032, 0.05) / 1.125, kind='n', leaf=len(leaves) - 1, name=None, n=10, bend=0.22))
    ixz = [k for k, l in enumerate(leaves) if l['name'] == '玄奘'][0]
    xs = dict(x=float(XZ[0]), z=float(XZ[2]), h=m8.LEAF_H, R=float(R[I_XZ]) * XZ_RK, kind='x', name='玄奘', leaf=ixz, n=np.array([0, 1.0, 0]),
              rot=leaves[ixz]['rot'], idx=I_XZ)
    stand.append(xs)
    leaves[ixz]['stand'] = m8.LEAF_H
    # flowers: 玄奘's pink lotus (hero, from its 藕 node) and a pale one by a quarter of the previz buds
    lt = LOTUS
    fl = [(STEM_B + np.array([rng.normal(0, 0.05), 0, rng.normal(0, 0.05)]), lt)]
    for i in range(n):
        if not bud[i] or R[i] < 0.05: continue
        u_, a = rng.random(), rng.uniform(0, 6.283); top = np.array([P[i, 0] + math.cos(a) * (R[i] + 0.15), YS + rng.uniform(0.4, 0.9), P[i, 2] + math.sin(a) * (R[i] + 0.15)])
        if u_ >= FLOWER_P or np.linalg.norm(lt[[0, 2]] - top[[0, 2]]) < 0.8: continue
        fl.append((np.array([top[0] + rng.normal(0, 0.2), -0.05, top[2] + rng.normal(0, 0.2)]), top))
    for k, (b, top) in enumerate(fl):
        st = make_stem(b, top, rng, r=0.030, kind='n', leaf=-1, name=None, n=10, bend=0.25); st['mat'] = 3
        if k == 0: st['hero'] = True
        elif hdist(CP, st['P']) < FLOWER_LANE or hdist(CU, st['P']) < FU.CLEAR_R: continue
        stems.append(st); flowers.append(top)
    fkind = ['hero'] + ['n'] * (len(flowers) - 1)
    # r30 续 11 (user: all as recommended): 莫贺延碛's bloom (F7, opens at 38.9 s) is a flower of the world from then on -- the air stretch
    # sees it at 44.0–45.1 s and on; its stalk goes down to the mud (the hall).  F7's place: on its pad, 0.45 R out from 玄奘, 6 px down the
    # 40 s frame, 0.3 m up (so that its 40 s projection is F7's).  Its own generator: nothing above moves.
    c40 = FU.cam_at(40.0); h40 = float(c40.pos[1] - YS)
    uS = np.array([c40.u[0], c40.u[2]]); ey = -np.array([uS @ m8._f, -(uS @ m8._lft)]); ey /= np.linalg.norm(ey)
    s7, l7 = m8.world2sl(np.array([LV['x'][707] * U_]), np.array([LV['z'][707] * U_])); c7 = np.array([s7[0], l7[0]])
    g = c7 + c7 / np.linalg.norm(c7) * 0.45 * LV['r'][707] * U_ + ey * 6.0 / (c40.F / h40)
    top7 = FU.sl2uw(np.array([[g[0] * (h40 - 0.3) / h40, g[1] * (h40 - 0.3) / h40, 0.3]]))[0]
    r7 = np.random.default_rng(707)
    st7 = make_stem(np.array([top7[0] + r7.normal(0, 0.2), -0.05, top7[2] + r7.normal(0, 0.2)]), top7, r7, r=0.030, kind='n', leaf=-1, name=None, n=10, bend=0.25)
    st7['mat'] = 3; st7['mhyq'] = True
    stems.append(st7); flowers.append(top7); fkind.append('mhyq')
    xstem = dict(xst_hall, P=xst_hall['P'].copy(), r=xst_hall['r'].copy(), leaf=ixz)
    stems.append(xstem)
    W = dict(leaves=leaves, stand=stand, stems=stems, flowers=flowers, fkind=fkind, xs=xs, xstem=xstem, xstem0=xstem['P'].copy())
    W['float'] = [l for l in leaves if 'stand' not in l]
    W['info'] = dict(n_float=len(W['float']), n_stand=len(stand) - 1, n_flowers=len(flowers), lotus=lt.tolist(), cleared=cleared)
    return W

_SURF = {}
def surface():
    """world_pond(), computed once (the layout itself: per-time changes -- 玄奘's bend -- go on a copy)"""
    if 'W' not in _SURF: _SURF['W'] = world_pond()
    return _SURF['W']


if __name__ == '__main__':
    W = surface(); print(W['info'])
