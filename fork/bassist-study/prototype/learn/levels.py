"""python -I levels.py FOLDER... --players 04 [--gains -24,-18,-12,-6,0,6,12] [--noise -80] FILE.c[:-DX=1] ...
The block by input level: every take at each gain (dB around the recordings' own, peak -4.4 dBFS) over a noise floor that stays. "missed": annotated
strokes the block's stroke finder did not see; "silent": strokes where the bass stays under -50 dBFS; "right" counts only strokes heard."""
import argparse, os, sys
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from gs import *

def job(a):
    take, sos, gains, noise = a; x, nts, part = load(take); out = []
    for g in gains:
        z = at_level(x, part, gain=g, noise=noise, seed=sum(map(ord, take[0]))); row = []; ref = None
        for so in sos:
            y, d = run(so, z); ref = strokes_of(d) if ref is None else ref
            row.append(measures(z, nts, part, y, d, ref))
        out.append(row)
    return out

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("folders"); a.add_argument("files", nargs="+"); a.add_argument("--data", action="append", default=[]); a.add_argument("--players", default="04"); a.add_argument("--kind", default="comp")
    a.add_argument("--gains", default="-24,-18,-12,-6,0,6,12"); a.add_argument("--noise", type=float, default=NOISE)
    o = a.parse_intermixed_args(); assert "05" not in o.players, "player 05 has had its one run"
    ts = takes([o.folders] + o.data, o.players.split(","), o.kind); gains = [float(v) for v in o.gains.split(",")]
    sos = []; names = []
    for f in o.files:
        path, _, fl = f.partition(":"); sos.append(build(path, [q for q in fl.split(",") if q])); names.append(os.path.basename(path) + (" " + fl if fl else ""))
    with Pool(4) as p: R = p.map(job, [(t, sos, gains, o.noise) for t in ts], chunksize=1)
    print(f"{len(ts)} takes, players {o.players}, {o.kind}, noise {o.noise:g} dBFS")
    for k, n in enumerate(names):
        print(n)
        for i, g in enumerate(gains):
            T_ = [r[i][k] for r in R]; rows = [q for t in T_ for q in t["rows"]]; mv = [q for q in rows if q["moves"]]; s = lambda key, j: sum(t[key][j] for t in T_); L = [t["level"] for t in T_]
            print(f"  {g:+4.0f} dB | right {sum(q['right'] for q in rows)}/{len(rows)} | missed strokes {sum(v['missed'] for v in L)}/{sum(v['n'] for v in L)}, silent {sum(v['silent'] for v in L)} | out {np.median([q for v in L for q in v['out']]):.0f} dB"
                  f" | move med {np.median([q['lat'] for q in mv]):.0f} mean {np.mean([q['lat'] for q in mv]):.0f} ms, never {sum(not q['heard'] for q in mv)}/{len(mv)} | higher first {s('start', 1)}/{s('start', 0)} | late no note {s('late', 1)} | invented {s('invented', 0)}/{s('invented', 1)}")
