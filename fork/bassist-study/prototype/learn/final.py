"""python -I final.py FOLDER... [--electric]: block/level.c (LV 3) against block/reference.c at the recordings' own level and at -12 and -24 dB,
by the rule in CHAIN.md ("The final test on P3"). Silent: the bass under -50 dBFS 60-250 ms after a stroke."""
import os, sys, argparse, multiprocessing
import numpy as np
from scipy.io import wavfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); os.chdir(os.path.dirname(HERE))
from gs import takes, electric, load, build, run, strokes_of, measures, FS
from corners import noise, mono
GAINS = (0, -12, -24)

def job(a):
    k, t = a; x, nts, part = load(t); x = x.astype(float) * np.abs(mono(t[3])).max() / 0.6; out = {}; ref = None
    for g in GAINS:
        z = np.ascontiguousarray(np.clip(x * 10 ** (g / 20) + noise(len(x), "hiss", -80, k), -1, 1), np.float32)
        for name, so in SO:
            y, d = run(so, z); ref = strokes_of(d) if ref is None else ref; R = measures(z, nts, part, y, d, ref)
            lv = [np.sqrt(np.mean(y[int((s + .06) * FS):int(min(te, s + .25) * FS)] ** 2)) if min(te, s + .25) - s > .08 else None for s, _, _, te in part]
            loud = {p[0]: v is None or v >= 10 ** (-50 / 20) for p, v in zip(part, lv)}
            out[g, name] = dict(silent=R["level"]["silent"], right=sum(r["right"] and loud[r["t"]] for r in R["rows"]), invented=R["invented"][0], missed=R["level"]["missed"],
                                higher=R["start"][1], late=R["late"][1], b600=R["clicks"][0], b1500=R["clicks"][1], strokes=len(R["level"]["out"]), rows=len(R["rows"]),
                                lat=[r["lat"] for r in R["rows"] if r["moves"] and loud[r["t"]]], out=y)
            out[g, name]["y_sum"] = float(np.abs(out[g, name].pop("out")).sum())
        out[g, "same"] = bool(np.array_equal(run(SO[0][1], z)[0], run(SO[1][1], z)[0]))
    return t[0], out

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("folders", nargs="+"); ap.add_argument("--electric", action="store_true"); a = ap.parse_args()
    ts = electric(a.folders, ["T3"]) if a.electric else [t for t in takes(a.folders) if t[2] == "comp"]; assert ts, "no takes"
    SO = [("today", build("block/reference.c")), ("level", build("block/level.c", ["-DLV=3"]))]
    with multiprocessing.get_context("fork").Pool(4) as p: R = p.map(job, list(enumerate(ts)), chunksize=1)
    print(f"{len(R)} recordings; peak of each, dBFS: " + " ".join("%.1f" % (20 * np.log10(np.abs(mono(t[3])).max())) for t in ts))
    keys = ("silent", "right", "invented", "missed", "higher", "late", "b600", "b1500"); tot = lambda g, n, f: sum(r[1][g, n][f] for r in R)
    for g in GAINS:
        print(f"\ngain {g:+d} dB: {tot(g, 'today', 'strokes')} strokes, {tot(g, 'today', 'rows')} with a right-note row; output identical in {sum(r[1][g, 'same'] for r in R)}/{len(R)} recordings")
        for n, _ in SO:
            lat = [v for r in R for v in r[1][g, n]["lat"]]; print(f"  {n:6s} " + "  ".join(f"{f} {tot(g, n, f)}" for f in keys) + (f"  move median {np.median(lat):.0f} ms" if lat else ""))
    rng = np.random.default_rng(1); draws = [rng.integers(0, len(R), len(R)) for _ in range(10000)]
    for g in GAINS:
        for f in ("silent", "right"):
            d = np.array([r[1][g, "level"][f] - r[1][g, "today"][f] for r in R]); lo, hi = np.percentile([d[i].sum() for i in draws], (2.5, 97.5))
            print(f"gain {g:+d} {f}: level minus today {d.sum():+d} [{lo:+.0f}, {hi:+.0f}]")
    worse = [f for f in keys if ((tot(0, "today", f) - tot(0, "level", f)) if f == "right" else (tot(0, "level", f) - tot(0, "today", f))) > 1]
    d = np.array([r[1][-24, "level"]["silent"] - r[1][-24, "today"]["silent"] for r in R]); hi = np.percentile([d[i].sum() for i in draws], 97.5)
    print(f"\nVERDICT: worse at the present level by more than one: {worse or 'nothing'}; silent at -24 fewer with the range below zero: {bool(d.sum() < 0 and hi < 0)}; {'PASS' if not worse and d.sum() < 0 and hi < 0 else 'FAIL'}")
