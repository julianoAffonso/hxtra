"""python -I pitch_eval.py <key> [voices file]: cents between the bass's note and the string it follows (nearest partial of the guitar, 60-230 Hz), 80-250 ms after each bass note."""
import os, sys, types, warnings
warnings.simplefilter("ignore"); D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import numpy as np, track as T, study_events as E
V = types.ModuleType("v"); V.__file__ = D + "/voices.py"; f = sys.argv[2] if len(sys.argv) > 2 else V.__file__; exec(compile(open(f).read().split("if __name__")[0], f, "exec"), V.__dict__)
x, nts = T.get(sys.argv[1]); d = {}; V.bass(x, "precision", pre=T.pieces(x, 180.0), dbg=d); w = d["f0"]
for t, f1, _, te in E.part_from_annotation(nts, len(x) / 48000):
    if t < 0 or te - t < .2: continue
    s = x[int((t + .08) * 48000):int((t + .25) * 48000)]
    if len(s) < 8000: continue
    F = np.abs(np.fft.rfft(s * np.hanning(len(s)), 1 << 18)); fr = np.fft.rfftfreq(1 << 18, 1 / 48000); m = (fr > 60) & (fr < 230); F, g = F[m], fr[m]
    q = np.nonzero((F[1:-1] > F[:-2]) & (F[1:-1] >= F[2:]) & (F[1:-1] > F.max() * 10 ** -.6))[0] + 1
    if not len(q): continue
    c = 1200 * np.log2(w[int((t + .2) * 6000)] / g[q]); print("C", round(float(c[np.argmin(np.abs(c))]), 1), sep="|")
