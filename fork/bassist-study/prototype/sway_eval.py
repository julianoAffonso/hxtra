"""python -I sway_eval.py <key> [voices file]: what sways inside a held note (no change of note for 250 ms or more): its pitch, its colour, its level.
Prints per voice: stretches, share of time the pitch is over 15 and 30 cents off the stretch's median, the colour's and the level's sway
between 0.7 and 12 Hz (dB rms), and the count of note stays shorter than 120 ms per second."""
import os, sys, types, warnings
warnings.simplefilter("ignore"); D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import numpy as np, track as T
from scipy.signal import butter, sosfilt, sosfiltfilt
from stress import LOW, MID
V = types.ModuleType("v"); V.__file__ = D + "/voices.py"; f = sys.argv[2] if len(sys.argv) > 2 else V.__file__; exec(compile(open(f).read().split("if __name__")[0], f, "exec"), V.__dict__)
x = T.get(sys.argv[1])[0]; pre = T.pieces(x, 180.0); BP = butter(2, [0.7, 12], "band", fs=1000, output="sos")
env = lambda s, y: 10 * np.log10(np.convolve(sosfilt(s, y) ** 2, np.ones(1440) / 1440, "same")[::48] + 1e-9)
for v in ("jazz", "hofner") + (("moog",) if "moog" in V.VOICE else ()):
    d = {}; y = V.bass(x, v, pre=pre, dbg=d); w = 12 * np.log2(d["f0"][::6] / 55); A = d["A"][::6]; j = np.r_[0, np.nonzero(np.abs(np.diff(w)) > .8)[0] + 1, len(w)]; lo, mi = env(LOW, y), env(MID, y); n = min(len(w), len(lo)); on = A[:n] > .08 * A.max()
    c = sosfiltfilt(BP, mi - lo); l = sosfiltfilt(BP, np.maximum(lo, lo.max() - 40)); o15 = o30 = tot = st = 0; cs, ls = [], []; short = 0
    for a, b in zip(j[:-1], j[1:]):
        b = min(b, n); live = on[a:b].mean() > .8 if b > a else False
        if live and b - a < 120: short += 1
        if not live or b - a < 250: continue
        q = np.abs(w[a:b] - np.median(w[a:b])); o15 += (q > .15).sum(); o30 += (q > .3).sum(); tot += b - a; st += 1; cs.append(c[a + 60:b - 30]); ls.append(l[a + 60:b - 30])
    print("S", v, st, tot, o15, o30, round(sum((q ** 2).sum() for q in cs), 1), round(sum((q ** 2).sum() for q in ls), 1), sum(map(len, cs)), short, round(n / 1000), sep="|")
