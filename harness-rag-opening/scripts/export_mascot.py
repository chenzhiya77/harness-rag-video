"""Export static mascot pieces and sampled rig parameters for the Remotion canvas renderer.

No composited character frames are written. Run from the opening project:
  python scripts/export_mascot.py
Source defaults to the frozen snapshot in assets/mascot-source; set DUCK_MASCOT
to a duck-mascot checkout to export from the live source tree instead.
"""
import json
import math
import os
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
LOCAL_SOURCE = ROOT / "assets" / "mascot-source"
SOURCE = Path(
    os.environ.get(
        "DUCK_MASCOT",
        LOCAL_SOURCE if LOCAL_SOURCE.exists() else ROOT.parent.parent / "duck-mascot",
    )
)
MOTION = SOURCE / "assets" / "final-duck" / "motion"
OUT = ROOT / "public" / "mascot"
sys.dont_write_bytecode = True  # keep the frozen source snapshot free of __pycache__
sys.path.insert(0, str(MOTION))

import keyframes as KF  # noqa: E402
import parts as HP  # noqa: E402

D, GP, PV, GT, G, HN, TR, TP, R = (
    KF.D,
    KF.GP,
    KF.PV,
    KF.GT,
    KF.G,
    KF.HN,
    KF.TR,
    KF.TP,
    KF.R,
)


def f(v):
    return float(v)


def point(p):
    return [f(p[0]), f(p[1])]


def matrix(m):
    return [[f(v) for v in row] for row in m]


def save_rgba(name, rgba):
    Image.fromarray(np.asarray(rgba, np.uint8), "RGBA").save(OUT / name)


def save_pm(name, pm):
    a = np.clip(pm, 0, 1)
    alpha = a[..., 3:4]
    rgb = np.where(alpha > 1e-6, a[..., :3] / np.maximum(alpha, 1e-6), 0)
    save_rgba(name, np.round(np.concatenate([rgb, alpha], 2) * 255).astype(np.uint8))


def save_mask(name, mask):
    a = np.round(np.clip(mask, 0, 1) * 255).astype(np.uint8)
    rgba = np.zeros((*a.shape, 4), np.uint8)
    rgba[..., :3] = 255
    rgba[..., 3] = a
    save_rgba(name, rgba)


def copy_piece(src, name):
    shutil.copyfile(src, OUT / name)


def dumps(data):
    return json.dumps(data, separators=(",", ":"), default=lambda v: v.item())


def nc_points(points):
    return [list(R.to_nc(x, y)) for x, y in points]


def export_horse():
    man = G.load_manifest()
    pieces = {}
    for key, m in man.items():
        name = f"horse_{key}.png"
        copy_piece(Path(G.OUT) / m["file"], name)
        pieces[key] = {"file": name, "pivot": m["pivot"], "size": m["size"]}

    body_static = R.body_f.copy()
    body_static[HN.FY0 : HN.FY1, HN.FX0 : HN.FX1] = 0
    save_pm("horse_body.png", R.body_f)
    save_pm("horse_body_static.png", body_static)
    save_pm("horse_saddle.png", R.saddle_f)
    save_mask("horse_extension_allowed.png", R.ext_allowed)
    save_mask("horse_seam.png", HN.SEAM_F)

    neck = R.neck_full.copy()
    window = neck[R.WY0 : R.WY1, R.WX0 : R.WX1]
    R.shadow(window, R.base_w)
    R.paint(window, R.base_w, R.INK)
    R.paint(window, R.base_in_w, R.BASEF)
    save_pm("horse_neck.png", neck)
    save_pm("horse_neck_band.png", R.band_nc)
    save_mask("horse_neck_extension.png", R.ext_mask)
    visible = np.zeros((R.NCH, R.NCW), np.float32)
    shadow = np.zeros_like(visible)
    visible[R.WY0 : R.WY1, R.WX0 : R.WX1] = R.Vf
    shadow[R.WY0 : R.WY1, R.WX0 : R.WX1] = R.Vs
    save_mask("horse_mane_visible.png", visible)
    save_mask("horse_mane_shadow.png", shadow)

    save_pm("horse_head.png", R.head_base)
    save_pm("horse_head_eye.png", R.eye_l)
    for state in ("surprised", "blink", "happy"):
        save_pm(f"horse_head_eye_{state}.png", R.EYES[state])
    hair, hair_xy = R.parts["hair"]
    save_pm("horse_head_hair.png", hair)

    meta = {
        "pxu": KF.PXU,
        "ground": G.GROUND,
        "groundV": KF.GROUND_V,
        "seat": list(KF.SEAT_C),
        "seatClear": KF.SEAT_CLEAR,
        "timeShift": KF.T_SHIFT,
        "frame": {
            "x": R.FX0,
            "y": R.FY0,
            "rs": R.RS,
            "w": R.FW,
            "h": R.FH,
        },
        "pieces": pieces,
        "legs": {
            key: {
                "near": bool(leg["near"]),
                "front": leg["kind"] == "front",
                "root": list(leg["root"]),
            }
            for key, leg in G.LEGS.items()
        },
        "tail": {
            "axis": G.TAIL_AXIS,
            "spineN": G.SPINE_N,
            "length": TP.L,
            "pivot": list(HP.TAIL_PIVOT),
            "nseg": TR.NSEG,
        },
        "haunch": {
            "pivot": point(HN.PIVOT),
            "roi": [HN.FX0, HN.FY0, HN.FX1, HN.FY1],
            "crease": HN.CREASE.tolist(),
            "top": list(HN.TOP),
            "band": list(HN.BAND),
        },
        "neck": {
            "w": R.NCW,
            "h": R.NCH,
            "offset": list(R.NCOFF),
            "pivot": list(R.NECK_PIVOT),
            "headPivot": list(R.HEAD_PIVOT),
            "pivotFrame": list(R.c2f(*R.NECK_PIVOT)),
            "headPivotFrame": list(R.c2f(*R.HEAD_PIVOT)),
            "bend": [R.BEND_S0, R.BEND_S1],
            "blocks": [
                {
                    "outer": nc_points(o),
                    "inner": nc_points(i),
                    "pivot": list(R.to_nc(*p)),
                }
                for o, i, p in zip(R.BL_OUT, R.BL_IN, R.PIVOTS)
            ],
            "colors": {
                "ink": [int(round(v * 255)) for v in R.INK],
                "fill": [int(round(v * 255)) for v in R.FILL],
            },
            "shadow": {"x": R.SHX, "y": R.SHY, "blur": 1.3 * R.F, "alpha": 0.36},
        },
        "head": {
            "w": R.HW,
            "h": R.HH,
            "offset": [R.M_hl[0, 2], R.M_hl[1, 2]],
            "hairXY": list(hair_xy),
            "hairPivot": list(R.HAIR_PIVOT),
            "earClip": list(R.EAR_CLIP),
        },
    }
    (OUT / "horse.json").write_text(dumps(meta), encoding="utf-8")


def export_duck():
    layers = {}
    for layer in D.MAN["layers"]:
        name = layer["name"]
        filename = f"duck_{name}.png"
        save_rgba(filename, D.piece_rgba(name))
        layers[name] = {"file": filename, "rect": layer["rect"]}
    eyes = {}
    for state, pair in D.MAN["eyeStates"].items():
        eyes[state] = {}
        for i in (0, 1):
            key = f"eye_{i}"
            filename = f"duck_eye_{state}_{i}.png"
            save_rgba(filename, D.load(pair[key]["file"]))
            eyes[state][key] = {"file": filename, "rect": pair[key]["rect"]}
    meta = {
        "canvas": D.MAN["canvas"],
        "layers": layers,
        "eyes": eyes,
        "eyeMap": D.EYE_MAP,
        "foot": list(D.FOOT),
        "sit": list(D.SIT),
        "splitX": D.SPLIT_X,
        "splitPad": D.SPLIT_PAD,
        "sitSqueeze": D.SIT_SQUEEZE,
        "u": D.U,
        "kd": KF.KD,
        "leanHead": D.LEAN_HEAD,
        "eyeShift": list(D.EYE_SHIFT),
        "beakShift": list(D.BEAK_SHIFT),
        "beakOpen": D.BEAK_OPEN,
        "shoulder": [list(p) for p in D.SHOULDER],
        "handR": D.HAND_R,
        "handSpread": D.HAND_SPREAD,
        "handA0": D.HAND_A0,
        "handGain": D.HAND_GAIN,
        "boxX": list(D.BOX_X),
        "boxBottom": D.BOX_BOTTOM,
        "bootTuck": D.BOOT_TUCK,
        "shaft": {key: [list(value[0]), value[1]] for key, value in D.SHAFT.items()},
        "upperBeak": [[x, D.UP_B[x]] for x in sorted(D.UP_B)],
        "lowerBeak": [[x, D.LO_T[x]] for x in sorted(D.LO_T)],
        "tail": {
            "pivot": list(D.TAIL_PIVOT),
            "axis": D.TAIL_AXIS,
            "target": list(D.TAIL_TARGET),
            "ts": D.TS,
            "length": D.TAIL.length,
            "links": D.TAIL_LINKS,
            "cap": list(D.TAIL_CAP),
        },
    }
    (OUT / "duck.json").write_text(dumps(meta), encoding="utf-8")


def dip(t):
    tau = t - 4.9
    return 0 if tau <= 0 else 7 * math.exp(-6 * tau) * math.sin(2 * math.pi * 2.6 * tau)


def export_motion():
    dt = 1 / 120
    count = math.ceil(10.25 / dt) + 1
    frames = []
    previous = {}
    footfalls = []
    for i in range(count):
        t = i * dt
        tp = t - KF.T_SHIFT
        p = PV.params(tp)
        body = KF.body(p, dip(t))
        legs = GT.poses(KF.GAIT, tp + KF.PRE, p["g"], body)
        dxh = KF.wx(KF.horse_x(t) + 2) - KF.SEAT_C[0]
        out_legs = {}
        for key, q in legs.items():
            gait_state = KF.GAIT.state(key, tp + KF.PRE, p["g"])
            out_legs[key] = {
                "up": f(q["a_up"]),
                "low": f(q["a_low"]),
                "hoof": f(q["a_hoof"]),
                "stretch": f(q["s"]),
                "hip": point(q["hip"]),
                "knee": point(q["knee"]),
                "fet": point(q["fet"]),
                "stance": bool(q["stance"]),
                "lift": f(gait_state.get("lift", 0) / KF.PXU),
            }
            if i > 0 and q["stance"] and not previous.get(key, False):
                footfalls.append(
                    {
                        "t": t,
                        "leg": key,
                        "x": f((q["fet"][0] + dxh) / KF.PXU),
                        "y": KF.GROUND_V,
                        "near": bool(G.LEGS[key]["near"]),
                        "g": f(p["g"]),
                    }
                )
            previous[key] = bool(q["stance"])
        frames.append(
            {
                "body": matrix(body),
                "neck": f(p["neck"]),
                "head": f(p["head"]),
                "blocks": [f(v) for v in p["blocks"]],
                "hair": f(p["hair"]),
                "haunch": f(HN.angle(legs, p["pitch"])),
                "pitch": f(p["pitch"]),
                "bob": f(p["bob"] / GP.NECK_BOB + dip(t)),
                "g": f(p["g"]),
                "tail": [f(v) for v in TP.tail_dev(tp)],
                "legs": out_legs,
            }
        )
    data = {
        "dt": dt,
        "duration": (count - 1) * dt,
        "frames": frames,
        "footfalls": footfalls,
    }
    (OUT / "motion.json").write_text(dumps(data), encoding="utf-8")


def main():
    if not MOTION.exists():
        raise SystemExit(f"mascot source not found: {SOURCE} (set DUCK_MASCOT to a duck-mascot checkout)")
    print(f"source: {SOURCE}")
    OUT.mkdir(parents=True, exist_ok=True)
    export_horse()
    export_duck()
    export_motion()
    files = list(OUT.iterdir())
    print(f"exported {len(files)} files to {OUT}")
    for name in ("horse.json", "duck.json", "motion.json"):
        print(f"{name}: {(OUT / name).stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
