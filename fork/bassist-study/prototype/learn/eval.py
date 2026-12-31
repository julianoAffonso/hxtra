"""python -I eval.py FOLDER... --players 04 [--kind comp|solo] [--held] FILE.c[:-DX=1,-DY=2] ...
Each file (with its switches) against block/reference.c on the players' takes, on the same strokes. Player 05 only with --held: once, for the
version already chosen. The bracket after a difference is the 95 % range when the recordings are drawn again with replacement."""
import argparse, os, sys
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from gs import *

def job(a):
    take, sos, twelve = a; x, nts, part = load(take); out = []; ref = None
    if twelve: x = at_12(x, nts, seed=sum(map(ord, take[0])) + len(take[0]))
    for so in sos:
        y, d = run(so, x); ref = strokes_of(d) if ref is None else ref
        out.append(measures(x, nts, part, y, d, ref))
    return out

def table(R, name, base=None):
    rows = [q for t in R for q in t["rows"]]; mv = [q for q in rows if q["moves"]]; s = lambda k, i: sum(t[k][i] for t in R)
    inv, tot = s("invented", 0), s("invented", 1)
    line = (f"{name:28s} right {sum(q['right'] for q in rows)}/{len(rows)} | moves {len(mv)}: ms med {np.median([q['lat'] for q in mv]):.0f} p90 {np.percentile([q['lat'] for q in mv], 90):.0f}, never {sum(not q['heard'] for q in mv)}"
            f" | wrong {np.mean([q['wrong'] for q in rows]):.1f} ms | HIGHER FIRST {s('start', 1)}/{s('start', 0)}, lower {s('start', 2)} | late {s('late', 0)}, NO NOTE PLAYED {s('late', 1)}"
            f" | invented {inv}/{tot} | bursts {s('clicks', 0)}/{s('clicks', 1)}")
    print(line)
    if base is None: return
    g = np.random.default_rng(1); n = len(R); B_ = [[q for q in t["rows"]] for t in base]; A_ = [t["rows"] for t in R]
    def diff(idx, f): return f([q for i in idx for q in A_[i]]) - f([q for i in idx for q in B_[i]])
    share = lambda rs: 100 * np.mean([q["right"] for q in rs]); lat = lambda rs: np.mean([q["lat"] for q in rs if q["moves"]]) if any(q["moves"] for q in rs) else 0.0
    per = lambda k, i: (lambda idx: sum(R[j][k][i] - base[j][k][i] for j in idx))
    draws = [g.integers(0, n, n) for _ in range(1000)]; rng = lambda v: "[%+.1f, %+.1f]" % tuple(np.percentile(v, (2.5, 97.5)))
    a, b = [q for t in A_ for q in t], [q for t in B_ for q in t]
    print(f"{'':28s} against the base: right +{sum(p['right'] and not q['right'] for p, q in zip(a, b))} -{sum(q['right'] and not p['right'] for p, q in zip(a, b))}, {diff(range(n), share):+.1f} points {rng([diff(i, share) for i in draws])}"
          f" | mean move {diff(range(n), lat):+.1f} ms {rng([diff(i, lat) for i in draws])} | higher first {per('start', 1)(range(n)):+d} {rng([per('start', 1)(i) for i in draws])} | late without a note {per('late', 1)(range(n)):+d} {rng([per('late', 1)(i) for i in draws])}")

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("folders"); a.add_argument("files", nargs="+"); a.add_argument("--data", action="append", default=[]); a.add_argument("--players", default="04"); a.add_argument("--kind", default="comp"); a.add_argument("--held", action="store_true"); a.add_argument("--twelve", action="store_true", help="SIMULATED 12-string"); a.add_argument("--electric", action="store_true", help="folders hold DI wav + MIDI; players T1, T2, T3")
    a.add_argument("--base", default="", help="FILE.c[:-DX=1] to compare against instead of block/reference.c"); o = a.parse_intermixed_args(); players = o.players.split(",")
    assert o.held or not {"05", "T3"} & set(players), "players 05 and T3 are held out: --held, once, for the version already chosen"
    ts = electric([o.folders] + o.data, players) if o.electric else takes([o.folders] + o.data, players, None if o.kind == "both" else o.kind); assert ts, "no takes"
    bp, _, bf = (o.base or BLOCK + "reference.c").partition(":"); sos = [build(bp, [q for q in bf.split(",") if q])]; names = [os.path.basename(bp) + (" " + bf if bf else "")]
    for f in o.files:
        path, _, fl = f.partition(":"); sos.append(build(path, [q for q in fl.split(",") if q])); names.append(os.path.basename(path) + (" " + fl if fl else ""))
    with Pool(4) as p: R = p.map(job, [(t, sos, o.twelve) for t in ts], chunksize=1)
    print(f"{len(ts)} takes, players {o.players}, {'electric' if o.electric else o.kind}{', SIMULATED 12-string' if o.twelve else ''}")
    base = [r[0] for r in R]; table(base, names[0])
    for i, n in enumerate(names[1:], 1): table([r[i] for r in R], n, base)
