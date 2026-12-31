"""python -I track_eval.py <key>: the note choice of track.py against the one before, one line per version."""
import os, sys, warnings
warnings.simplefilter("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import chain as C, study_lib as L, track as T
from div_eval import score, fast
key = sys.argv[1]; x, nts = T.get(key); P = {}
def new(fc=180.0, ch={}, **k):
    if fc not in P: P[fc] = T.pieces(x, fc)
    X, z, a, on = P[fc]; return T.play(X, z, T.choose(a, **ch), a_ms=a, **k)[0]
V = {"0 before": lambda: fast(C.compress(C.crossover(x[:len(x) // 8 * 8], 120.0), 0.6)), "1 new": new, "2 louder side": lambda: new(side="louder"), "3 one band": lambda: new(side="one"),
     "4 louder hold20": lambda: new(side="louder", hold=20.0), "5 louder att180": lambda: new(side="louder", att_fc=180.0), "6 louder guard": lambda: new(side="louder", guard=True), "7 one guard": lambda: new(side="one", guard=True), "8 louder 160 .4": lambda: new(160.0, dict(thr=0.4), side="louder", hold=20.0)}
for tag, fn in V.items():
    o = score(x, nts, L.normalise(C.up(fn(), 900.0), -27.0))
    print("|".join(map(str, [key, tag, o["n"], o["right"], o["foreign"], o["frames"], o["good"], o["bad"]])), flush=True)
