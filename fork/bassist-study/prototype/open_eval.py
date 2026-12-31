"""python -I open_eval.py <key> [voices file]: how far the brightness opens again after having fallen, in the first 150 ms of each stroke (a wah).
Brightness = the harmonics between 250 and 1500 Hz against those below, from the block's own gains. Per bass; also the strokes where the note changes, on their own."""
import os, sys, types, warnings
warnings.simplefilter("ignore"); D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import numpy as np, track as T
V = types.ModuleType("v"); V.__file__ = D + "/voices.py"; f = sys.argv[2] if len(sys.argv) > 2 else V.__file__; exec(compile(open(f).read().split("if __name__")[0], f, "exec"), V.__dict__)
x = T.get(sys.argv[1])[0]; pre = T.pieces(x, 180.0)
for v in V.VOICE:
    d = {}; V.bass(x, v, pre=pre, dbg=d); G = np.array(d["gains"]); F = np.arange(1, len(G) + 1)[:, None] * d["f0"] / 2; tone = 1 / (1 + (F / V.VOICE[v]["tone"]) ** 2)
    p = 10 ** (G / 10) * tone; soft = 1 / (1 + np.exp(-(F - 250) / 25)); c = 10 * np.log10((p * soft).sum(0) / (p * (1 - soft)).sum(0) + 1e-9)
    ages, A = d["ages"], d["A"]
    for i in np.nonzero(np.diff(ages) < 0)[0] + 1:
        q = c[i + 12:i + 900]
        if len(q) < 800 or A[i:i + 900].mean() < .1 * A.max(): continue
        print("O", v, int(d["jump"][i:i + 900].any()), round(float((q - np.minimum.accumulate(q)).max()), 2), sep="|")
