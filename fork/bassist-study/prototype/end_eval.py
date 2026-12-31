"""python -I end_eval.py <key> [voices file]: changes of note over 120 ms after a stroke, once the present note has been held 60 ms or more.
One line each: time, ms since the stroke, how long the note was held, step, was that note played there (-30..+200 ms), level re the note's own peak,
growth of the new band over 100 ms, new band against the old one (dB), and does the old note still ring by the annotation. Last: the level's climbs within held notes."""
import os, sys, types, warnings
warnings.simplefilter("ignore"); D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import numpy as np, track as T
V = types.ModuleType("v"); V.__file__ = D + "/voices.py"; f = sys.argv[2] if len(sys.argv) > 2 else V.__file__; exec(compile(open(f).read().split("if __name__")[0], f, "exec"), V.__dict__)
x, nts = T.get(sys.argv[1]); pre = T.pieces(x, 180.0); d = {}; V.bass(x, "jazz", pre=pre, dbg=d); w = 12 * np.log2(d["f0"][::6] / 55); A = d["A"][::6]; g = d["ages"][::6] * 1000; dB = 20 * np.log10(pre[2] + 1e-5); C_ = 12 * np.log2(T.CENTRES / 55); st = lambda f: 12 * np.log2(f / 55)
j = np.nonzero(np.abs(np.diff(w)) > .55)[0]; last = 0; climbs = 0
k = np.r_[0, j + 1, np.nonzero(np.diff(g) < 0)[0] + 1, len(w)]; k = np.unique(k)
for a, b in zip(k[:-1], k[1:]):
    if b - a > 300 and A[a:b].max() > .08 * A.max(): u = 20 * np.log10(A[a + 120:b] + 1e-6); climbs += np.maximum(u - np.minimum.accumulate(u), 0).max() > 2
print("C", int(climbs), sep="|")
for i in j:
    held = i - last; a = last; last = i
    if held < 60 or g[i] < 120 or i + 6 >= len(w) or A[i] < .03 * A.max(): continue
    p, q = w[i - 1], w[i + 3]; b, c = int(np.argmin(abs(C_ - p))), int(np.argmin(abs(C_ - q))); t = i / 1000
    print("E", sys.argv[1], round(t, 2), round(g[i]), held, round(p, 1), round(q - p, 1), int(any(-.03 < t - n.t < .2 and abs(st(n.f0) - q) < .7 for n in nts)), round(20 * np.log10(A[i] / A[a:i].max() + 1e-6)), round(dB[c, i] - dB[c, max(0, i - 100)], 1), round(dB[c, i] - dB[b, i], 1), int(any(n.t < t < n.end and abs(st(n.f0) - p) < .7 for n in nts)), sep="|")
