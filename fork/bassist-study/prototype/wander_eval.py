"""python -I wander_eval.py <key> [voices file]: the pitch's detours in the 150 ms after a stroke: semitones travelled beyond the straight way. F = the first note after quiet, W = the others."""
import os, sys, types, warnings
warnings.simplefilter("ignore"); D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import numpy as np, track as T
V = types.ModuleType("v"); V.__file__ = D + "/voices.py"; f = sys.argv[2] if len(sys.argv) > 2 else V.__file__; exec(compile(open(f).read().split("if __name__")[0], f, "exec"), V.__dict__)
x = T.get(sys.argv[1])[0]; d = {}; V.bass(x, "precision", pre=T.pieces(x, 180.0), dbg=d); g = d["ages"]; A = d["A"]; pk = A.max(); w = 12 * np.log2(np.maximum(np.diff(d["ph"], prepend=0) * 6000 / np.pi, 20))
for i in np.nonzero(np.diff(g) < 0)[0] + 1:
    q = w[i + 30:i + 900:12]
    if len(q) > 60: print("F" if A[max(0, i - 60):max(1, i)].mean() < .05 * pk else "W", round(float(np.abs(np.diff(q)).sum() - abs(q[-1] - q[0])), 1), sep="|")
