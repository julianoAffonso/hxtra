"""python -I start_eval.py <key> [voices file]: the first 200 ms of every stroke. Which note does it settle on, and how long was another one heard before
it, higher or lower, within 12 dB of the note's own peak? Also how long until the settled note itself is heard."""
import os, sys, types, warnings
warnings.simplefilter("ignore"); D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import numpy as np, track as T
V = types.ModuleType("v"); V.__file__ = D + "/voices.py"; f = sys.argv[2] if len(sys.argv) > 2 else V.__file__; exec(compile(open(f).read().split("if __name__")[0], f, "exec"), V.__dict__)
d = {}; V.bass(T.get(sys.argv[1])[0], "jazz", dbg=d); w = 12 * np.log2(d["f0"] / 55); A = d["A"] * d.get("gain", 1.0 - 0.7 * V.smooth(d["jump"], 0.75, 2)); on = np.nonzero(np.diff(d["ages"]) < 0)[0] + 1
hi = lo = many = manylo = n = 0; wait = []; same = []; W = []
for i in on:
    e = i + 1200
    if e > len(w) or ((on > i) & (on < e - 200)).any(): continue
    end = np.median(w[i + 960:e]); pk = A[i:e].max()
    if pk < .05 * d["A"].max(): continue
    loud = A[i:e] > .25 * pk; ok = np.abs(w[i:e] - end) < .8; h = (loud & (w[i:e] > end + .8)).sum() / 6; l = (loud & (w[i:e] < end - .8)).sum() / 6
    n += 1; hi += h; lo += l; many += h > 15; manylo += l > 15; t = np.argmax(loud & ok) / 6; (wait if np.abs(w[max(0, i - 6)] - end) > .8 else same).append(t)
    if h > 15: W.append((round(i / 6000, 2), round(h)))
print("B", n, round(hi), round(lo), many, manylo, ",".join(f"{q:.0f}" for q in wait), ",".join(f"{q:.0f}" for q in same), sep="|")
if os.environ.get("WHERE"): print(W)
