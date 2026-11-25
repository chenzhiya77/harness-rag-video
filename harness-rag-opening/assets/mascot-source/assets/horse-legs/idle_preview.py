"""8 s standing idle preview: breath via neck/head, fore-aft weight shift, a front-hoof stomp and a hind shift.

The legs use a no-slack idle IK: at rest the front legs are dead straight (s=1.0). The body never moves
up/down or pitches, because a front leg is exactly 317+388=705 px and any sink would bend its knee; the body
only shifts fore/aft by +-18 px, which tilts the straight leg line without bending the knee. The near-fore
hoof (LF) stomps at 1.25-1.70 s (50 px up, 14 px forward in the air, 22 deg curl, 0.25 s up / 0.05 s hold /
0.15 s down); the right hind shifts at 4.6-5.2 s (38 px, 16 deg curl). Both land back on their own spot, so
the 8 s clip loops without a jump. The neck / mane / head use the horse-upper rig (head 120 ms, mane 30 ms/block,
forelock 140 ms behind); the tail is the 10-link chain with a 25 ms/link flick and a small landing ripple; the
eye blinks at 2.05 / 6.8 s.

Left: the whole horse on fixed ground with hoof contact ticks. Right: legs close-up, a full-clip contact
chart and the body / neck / tail-root traces. The horse is not wired into Remotion; this preview is the
idle motion reference.

Usage:
  python idle_preview.py                     # -> harness-rag-opening/out/horse-idle-preview.mp4
  python idle_preview.py --still 1.0 4.9     # stills -> harness-rag-opening/out/horse-idle-t1.png ...
  python idle_preview.py --jobs 2 --out my.mp4
"""
import argparse
import math
import os
import shutil
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True  # keep the frozen source snapshot free of __pycache__
import gait_preview as GP  # noqa: E402  (views, compositing, ground, layout, fonts)
import gait as GT  # noqa: E402  (planted / ik / above_ground, leg dimensions)
import gen as G  # noqa: E402
import haunch as HN  # noqa: E402
import preview as PV  # noqa: E402
import rig as R  # noqa: E402
import tail_preview as TP  # noqa: E402
import tailrig as TR  # noqa: E402

OUT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..', 'out'))  # the opening's out/, not the snapshot's piece cache
FPS, DUR = 30, 8.0
NF = int(round(DUR * FPS))
W, H = PV.W, PV.H
TAU = 2 * math.pi
INK, GRAY, ORANGE = GP.INK, GP.GRAY, GP.ORANGE

# rest sole centre x: front legs hang straight (root x), hind feet are the rig's rest targets
REST_X = {
    'LF': G.LEGS['LF']['root'][0],
    'RF': G.LEGS['RF']['root'][0],
    'LH': G.LEGS['LH']['foot'][0],
    'RH': G.LEGS['RH']['foot'][0],
}


def smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def ring(t, f, d):
    """0 before t = 0, then a decaying oscillation (the opening's head-toss shape)."""
    return 0.0 if t < 0 else math.exp(-d * t) * math.sin(TAU * f * t)


# ---------------------------------------------------------------- timeline
def glance(T):
    """Head-up glance: ramps in 3.6-4.1 s, returns 4.8-5.3 s."""
    return smooth(3.6, 4.1, T) - smooth(4.8, 5.3, T)


def weight(T):
    """Extra backward weight shift onto the left hind while the right hind is lifted."""
    return smooth(4.3, 4.8, T) - smooth(5.3, 6.1, T)


def body_pose(T):
    """(dx, 0, 0): the standing legs are straight, so the body only shifts fore/aft.
    Any vertical sink or pitch would bend the 705 px front leg at the knee; breathing lives in the neck/head."""
    sway = math.sin(TAU * T / 8.0)
    stomp = smooth(1.15, 1.35, T) - smooth(1.70, 2.10, T)
    recoil = 2.5 * ring(T - 1.70, 3.0, 8.0)  # horizontal jolt after the front hoof lands
    dx = 18.0 * sway - 10.0 * stomp - 14.0 * weight(T) + recoil
    return dx, 0.0, 0.0


def neck_pose(T):
    """(neck, head, mane blocks, forelock) in deg. Head and mane follow the neck with a lag."""
    base = 3.5 * math.sin(TAU * T / 4.0 + 0.7)
    g = glance(T)
    settle = 0.6 * ring(T - 5.2, 2.0, 6.0)
    land = 1.2 * ring(T - 1.78, 2.2, 6.0)  # 80 ms after the front hoof lands
    neck = base - 6.5 * g + settle + land
    head = (
        2.0 * math.sin(TAU * (T - 0.12) / 4.0 + 0.7)
        - 4.5 * glance(T - 0.12)
        + 0.5 * ring(T - 5.32, 2.0, 6.0)
        + 0.9 * ring(T - 1.90, 2.2, 6.0)
    )
    blocks = [
        0.5
        + 3.5 * math.sin(TAU * (T - 0.03 * i) / 4.0 + 1.1 - 0.75 * i)
        - 0.5 * glance(T - 0.03 * i)
        - 0.5 * ring(T - 1.78 - 0.03 * i, 2.2, 6.0)
        for i in range(6)
    ]
    hair = (
        2.5 * math.sin(TAU * (T - 0.14) / 4.0 + 0.6)
        - 0.4 * glance(T - 0.14)
        - 0.35 * ring(T - 1.92, 2.2, 6.0)
    )
    return neck, head, blocks, hair


def eye_at(T):
    return 'blink' if (2.05 <= T < 2.18) or (6.8 <= T < 6.98) else 'normal'


IDLE_TAIL = dict(
    lift=0.0, droop=0.0, bend=(120.0, 620.0), sway=8.0, amp=(7.2, 7.2), lag=0.75,
    freq=(0.5, 0.5), follow=0.025,
)


def tail_dev(T):
    """10-link deviations: a slow 0.5 Hz sway, one flick at 5.8 s and a small ripple after the front landing."""
    psi = TAU * 0.5 * T
    dev = TR.chain_dev(psi, [0.0] * TR.NSEG, TP.L, P=IDLE_TAIL)
    return [
        d
        + 16.0 * ring(T - 5.8 - 0.025 * i, 1.8, 4.0)
        + 2.5 * ring(T - 1.80 - 0.025 * i, 2.2, 7.0)
        for i, d in enumerate(dev)
    ]


# ---------------------------------------------------------------- legs
LIFTS = {
    'LF': dict(t0=1.25, t1=1.80, contact_t1=1.70, lift=50.0, fwd=14.0, curl=22.0, stomp=True),
    'RH': dict(t0=4.6, t1=5.2, lift=38.0, fwd=12.0, curl=16.0),
}
STOMP_UP, STOMP_HOLD, STOMP_DOWN = 0.25 / 0.55, 0.05 / 0.55, 0.15 / 0.55


def lift_u(T, spec):
    return (T - spec['t0']) / (spec['t1'] - spec['t0']) if spec['t0'] < T < spec['t1'] else None


def stomp_wave(u):
    """Rise 0.25 s, hold 0.05 s, drop 0.15 s, then stay down for the 0.10 s settle."""
    hold_end = STOMP_UP + STOMP_HOLD
    down_end = hold_end + STOMP_DOWN
    if u < STOMP_UP:
        return smooth(0.0, STOMP_UP, u)
    if u < hold_end:
        return 1.0
    if u < down_end:
        return 1.0 - smooth(hold_end, down_end, u)
    return 0.0


def idle_ik(root, target, L1, L2, bend):
    """Two-bone IK with no gait slack: s=1 at rest (straight front leg); up to 1.001 only to keep a
    horizontally shifted straight leg on its hoof. gait.ik() keeps 0.995 slack for gallop stretch, which
    folds the front knee even at rest."""
    d_v = np.asarray(target, float) - root
    d = math.hypot(*d_v)
    s = max(1.0, min(1.001, d / (L1 + L2)))
    A, B = L1 * s, L2 * s
    dc = min(d, A + B)
    a_t = GT.ang_of(d_v)
    alpha = math.degrees(math.acos(max(-1.0, min(1.0, (A * A + dc * dc - B * B) / (2 * A * dc)))))
    a_up = a_t + bend * alpha
    knee = root + A * np.array(GT.dirv(a_up))
    a_low = GT.ang_of(np.asarray(target, float) - knee)
    fet = knee + B * np.array(GT.dirv(a_low))
    return a_up, a_low, s, knee, fet


def idle_leg_pose(key, B):
    Dm = GT.DIMS[key]
    hip = (B @ np.array([Dm['root'][0], Dm['root'][1], 1.0]))[:2]
    F, roll = GT.planted(hip, REST_X[key], Dm)
    a_up, a_low, s, knee, fet = idle_ik(hip, F, Dm['L1'], Dm['L2'], Dm['bend'])
    return dict(a_up=a_up, a_low=a_low, a_hoof=roll, s=s, hip=hip, knee=knee, fet=fet, stance=True, roll=roll)


def lift_pose(key, B, u, spec):
    """Lift in place, probe forward in the air, land back on the same spot (loop-safe)."""
    Dm = GT.DIMS[key]
    hip = (B @ np.array([Dm['root'][0], Dm['root'][1], 1.0]))[:2]
    F, _ = GT.planted(hip, REST_X[key], Dm)
    if spec.get('stomp'):
        h = stomp_wave(u)
        tgt = np.array([F[0] + spec['fwd'] * h, F[1] - spec['lift'] * h])
    else:
        h = math.sin(math.pi * u ** 0.8)
        tgt = np.array([F[0] + spec['fwd'] * math.sin(math.pi * u), F[1] - spec['lift'] * h])
    ang = 0.0
    for _ in range(3):
        a_up, a_low, s, knee, fet = idle_ik(hip, tgt, Dm['L1'], Dm['L2'], Dm['bend'])
        ang = spec['curl'] * (h if spec.get('stomp') else math.sin(math.pi * min(1.0, u * 1.15)))
        t2 = GT.above_ground(tgt, ang, Dm)
        if abs(t2[1] - tgt[1]) < 0.25:
            break
        tgt = t2
    return dict(a_up=a_up, a_low=a_low, a_hoof=ang, s=s, hip=hip, knee=knee, fet=fet,
                stance=bool(spec.get('stomp') and h <= 1e-9), roll=0.0)


def frame_state(T):
    dx = body_pose(T)[0]
    B = R.T3(dx, 0.0)
    legs = {key: idle_leg_pose(key, B) for key in GT.DIMS}
    for key, spec in LIFTS.items():
        u = lift_u(T, spec)
        if u is not None:
            legs[key] = lift_pose(key, B, u, spec)
    haunch = HN.angle(legs, 0.0)
    mp = HN.maps(haunch)
    neck, head, blocks, hair = neck_pose(T)
    tail = tail_dev(T)
    return dict(
        p=dict(dx=dx, dy=0.0, pitch=0.0, neck=neck, head=head, tail=tail[0]),
        B=B,
        legs=legs,
        haunch=haunch,
        scroll=0.0,
        spine=TR.chain_spine(tail, TP.L, G.TAIL_AXIS, G.SPINE_N),
        fr=R.render(neck, head, blocks, hair, front=HN.front(haunch, mp), eye=eye_at(T)),
        seam=HN.seam(haunch, mp),
    )


# ---------------------------------------------------------------- compositing
def contact_ticks(layer, view, st):
    """Small notches below the ground line under every planted hoof; the lifted hoof loses its notch."""
    yg = int(round(view.y(G.GROUND))) + 2
    for key, q in st['legs'].items():
        if not q['stance']:
            continue
        Dm = GT.DIMS[key]
        toe = q['fet'] + GT.rot(Dm['toe'], q['a_hoof'])
        heel = q['fet'] + GT.rot(Dm['heel'], q['a_hoof'])
        x = int(round(view.x((toe[0] + heel[0]) / 2)))
        cv2.line(layer, (x, yg), (x, yg + 7), (150, 142, 134), 1, cv2.LINE_AA)


def ground_state(st):
    """Ground copy without the contact shadow of a lifted hoof (it should not sit on the ground)."""
    gst = dict(st)
    gst['legs'] = {k: q for k, q in st['legs'].items() if q['stance']}
    return gst


def compose(T):
    st = frame_state(T)
    img = np.empty((H, W, 3), np.float32)
    img[:] = PV.BG
    left = img[:, :GP.LEFT_W]
    GP.ground(left, GP.VL, ground_state(st))
    contact_ticks(left, GP.VL, st)
    Lh = GP.render_view(GP.VL, st)
    left[:] = Lh[..., :3] + left * (1 - Lh[..., 3:4])

    card = np.ones((GP.CH, GP.CW, 3), np.float32)
    zb = card[GP.ZTOP:GP.ZTOP + GP.ZH]
    GP.ground(zb, GP.VZ, ground_state(st))
    Z = GP.render_view(GP.VZ, st, tail=False) * GP._fade
    zb[:] = Z[..., :3] + zb * (1 - Z[..., 3:4])
    sub = img[GP.CARD[1]:GP.CARD[3], GP.CARD[0]:GP.CARD[2]]
    img[GP.CARD[1]:GP.CARD[3], GP.CARD[0]:GP.CARD[2]] = card * PV.card_mask + sub * (1 - PV.card_mask)

    out = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))
    d = ImageDraw.Draw(out)
    d.rounded_rectangle(GP.CARD, 22, outline=(224, 218, 209), width=2)
    d.text((56, 30), '站立待机 · StandIdle', font=PV.f_title, fill=INK)
    chips(d, T)
    d.text((58, 180), '整马（前腿直立；地面固定，躯干只前后移动）', font=PV.f_cap, fill=GRAY)
    d.text((58, H - 48), '8 s 循环 · 前腿直立 · 颈/头呼吸 ±3.5° · 前左轻跺 50 px · 右后换脚 38 px', font=PV.f_cap, fill=GRAY)
    d.text((GP.CARD[0] + 22, GP.CARD[1] + 16), '腿部放大（锁地检查）', font=PV.f_cap, fill=GRAY)
    contact_chart(d, T)
    traces(d, T)
    d.rectangle((0, H - 6, W, H), fill=(232, 227, 219))
    d.rectangle((0, H - 6, int(W * T / DUR), H), fill=(214, 170, 130))
    return out


CHIPS = [('跺脚', 1.25, 1.80), ('抬头', 3.6, 5.3), ('重心', 4.3, 6.1), ('换脚', 4.6, 5.2), ('甩尾', 5.8, 6.6)]


def chips(d, T):
    x = 58
    for j, (name, a, b) in enumerate(CHIPS):
        on = a <= T < b
        tw = d.textlength(name, font=PV.f_chip)
        box = (x, 112, x + tw + 32, 156)
        if on:
            d.rounded_rectangle(box, 22, fill=ORANGE)
        else:
            d.rounded_rectangle(box, 22, outline=(214, 207, 198), width=2)
        d.text((x + 16, 114), name, font=PV.f_chip, fill=(255, 255, 255) if on else GRAY)
        x = box[2] + 12
        if j < len(CHIPS) - 1:
            d.text((x, 114), '→', font=PV.f_chip, fill=(190, 183, 175))
            x += 40


def chart_x(t):
    return GP.CHART_X0 + (t / DUR) * (GP.CHART_X1 - GP.CHART_X0)


CH_ROW_H, CH_ROW_GAP = 30, 16


def contact_chart(d, T):
    cx, cy = GP.CARD[0], GP.CARD[1]
    y0 = cy + GP.CHART_Y
    d.text((cx + 22, y0 - 46), '四蹄着地（前左 1.25–1.70、右后 4.6–5.2 s 抬起，均落回原位）', font=PV.f_cap, fill=GRAY)
    for r, (key, label) in enumerate(GP.ROWS):
        y = y0 + r * (CH_ROW_H + CH_ROW_GAP)
        d.text((cx + 30, y + 1), label, font=PV.f_cap, fill=GRAY)
        d.rounded_rectangle((cx + GP.CHART_X0, y, cx + GP.CHART_X1, y + CH_ROW_H), 8, fill=(244, 240, 234))
        spec = LIFTS.get(key)
        lift_end = None if spec is None else spec.get('contact_t1', spec['t1'])
        spans = [(0.0, DUR)] if spec is None else [(0.0, spec['t0']), (lift_end, DUR)]
        for a, b in spans:
            d.rounded_rectangle((cx + chart_x(a), y, cx + chart_x(b), y + CH_ROW_H), 8, fill=GP.BAR[key])
        if spec is not None:
            d.rounded_rectangle((cx + chart_x(spec['t0']), y, cx + chart_x(lift_end), y + CH_ROW_H), 8,
                                outline=ORANGE, width=2)
    xp = cx + chart_x(T)
    y1 = y0 + 4 * CH_ROW_H + 3 * CH_ROW_GAP
    d.line((xp, y0 - 8, xp, y1 + 8), fill=INK, width=2)
    d.line((cx + GP.CHART_X1, y0 - 8, cx + GP.CHART_X1, y1 + 8), fill=INK, width=2)


TS = np.linspace(0.0, DUR, NF + 1)
BODY_TRACE = np.array([body_pose(t)[0] for t in TS])
NECK_TRACE = np.array([neck_pose(t)[0] for t in TS])
TAIL_TRACE = np.array([tail_dev(t)[0] for t in TS])
TRACE_COL = dict(body=ORANGE, neck=(78, 112, 132), tail=(146, 104, 64))


def traces(d, T):
    cx, cy = GP.CARD[0], GP.CARD[1]
    x0, x1 = cx + 150, cx + GP.CHART_X1 - 64
    rows = [
        ('body', '身体 x px', BODY_TRACE, (-34.0, 22.0)),
        ('neck', '脖子 °', NECK_TRACE, (-6.0, 5.0)),
        ('tail', '尾根 °', TAIL_TRACE, (-14.0, 20.0)),
    ]
    d.text((cx + 22, cy + 850), '跟随延迟：头 +120 ms · 鬃毛 +30 ms/块 · 尾梢甩尾 +25 ms/节', font=PV.f_cap, fill=GRAY)
    # both hoof-lift windows on the trace axis, so the overlap with the body shift is visible
    bands = [
        (x0 + (spec['t0'] / DUR) * (x1 - x0), x0 + (spec.get('contact_t1', spec['t1']) / DUR) * (x1 - x0))
        for spec in LIFTS.values()
    ]
    for i, (key, label, arr, (lo, hi)) in enumerate(rows):
        yc = cy + 890 + i * 38
        d.text((cx + 22, yc - 10), label, font=PV.f_cap, fill=GRAY)
        for gx0, gx1 in bands:
            d.rectangle((gx0, yc - 16, gx1, yc + 16), fill=(250, 242, 232))
        d.line((x0, yc + 14 - (0 - lo) / (hi - lo) * 28, x1, yc + 14 - (0 - lo) / (hi - lo) * 28),
               fill=(224, 218, 209), width=1)
        pts = [(x0 + (t / DUR) * (x1 - x0), yc + 14 - (v - lo) / (hi - lo) * 28) for t, v in zip(TS, arr)]
        d.line(pts, fill=TRACE_COL[key], width=2, joint='curve')
        v = float(np.interp(T, TS, arr))
        px = x0 + (T / DUR) * (x1 - x0)
        py = yc + 14 - (v - lo) / (hi - lo) * 28
        d.line((px, yc - 14, px, yc + 14), fill=(198, 190, 180), width=1)
        d.ellipse((px - 4, py - 4, px + 4, py + 4), fill=TRACE_COL[key])
        d.text((x1 + 8, yc - 10), f'{v:+.1f}', font=PV.f_cap, fill=TRACE_COL[key])


def frame_bytes(i):
    return np.asarray(compose(i / FPS)).tobytes()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--still', type=float, nargs='+', metavar='T', help='render stills at these times (s) instead of the video')
    ap.add_argument('--jobs', type=int, default=2, help='worker processes (default 2)')
    ap.add_argument('--out', help='output .mp4 (default out/horse-idle-preview.mp4)')
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    if a.still:
        for t in a.still:
            p = os.path.join(OUT, f'horse-idle-t{t:g}.png')
            compose(t).save(p)
            print(p)
        return
    out = a.out or os.path.join(OUT, 'horse-idle-preview.mp4')
    ff = shutil.which('ffmpeg')
    if ff:
        enc = subprocess.Popen([ff, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                                '-framerate', str(FPS), '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18',
                                '-preset', 'slow', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
        write = enc.stdin.write
    else:
        print('ffmpeg not found: using OpenCV mp4v (lower quality)', file=sys.stderr)
        vw = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*'mp4v'), FPS, (W, H))

        def write(buf):
            vw.write(cv2.cvtColor(np.frombuffer(buf, np.uint8).reshape(H, W, 3), cv2.COLOR_RGB2BGR))

    from multiprocessing import Pool
    with Pool(max(1, a.jobs)) as pool:
        for n, buf in enumerate(pool.imap(frame_bytes, range(NF))):
            write(buf)
            if n % 30 == 0:
                print(f'{n}/{NF}', flush=True)
    if ff:
        enc.stdin.close()
        if enc.wait():
            sys.exit('ffmpeg failed')
    else:
        vw.release()
    print(out)


if __name__ == '__main__':
    main()
