"""python -I invent_eval.py <key>: per stroke, is the bass on the lowest played note, on another note the guitar really has, or on a
pitch the guitar has not (a peak of the guitar below 230 Hz, within 15 dB of its strongest, 0.6 semitone away at most)?"""
import os, sys, warnings
warnings.simplefilter("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import track as T, chain as C, study_events as E
from div_eval import fast
from chain_eval import strongest
FS = 48000; key = sys.argv[1]; x, nts = T.get(key); part = [q for q in E.part_from_annotation(nts, len(x) / FS) if q[0] >= 0]
X, z, a, on = T.pieces(x, 180.0); s5, s35 = T.choose(a), T.choose(a, thr=0.35); fr = np.fft.rfftfreq(1 << 17, 1 / FS); m = (fr > 60) & (fr < 230)
P = lambda sel, **k: T.play(X, z, sel, a_ms=a, **k)[0]; pre = lambda: C.compress(C.crossover(X, 120.0), 0.6)
V = {"0 A->B plain": lambda: C.div(pre()), "1 heard": lambda: fast(pre()), "2 louder att180": lambda: P(s5, side="louder", att_fc=180.0), "3 + thr .35": lambda: P(s35, side="louder", att_fc=180.0),
     "4 one band": lambda: P(s5, side="one", att_fc=180.0), "5 one thr .35": lambda: P(s35, side="one", att_fc=180.0), "6 one .35 hold20": lambda: P(s35, side="one", att_fc=180.0, hold=20.0), "7 one .35 no attack": lambda: P(s35, side="one", hold=0.0)}
G = []
for t, f, _, te in part:
    s = x[int((t + .05) * FS):int(min(te, t + .25) * FS)]; F = np.abs(np.fft.rfft(s * np.hanning(len(s)), 1 << 17))[m]; g = fr[m]
    k = np.nonzero((F[1:-1] > F[:-2]) & (F[1:-1] >= F[2:]) & (F[1:-1] > F.max() * 10 ** (-15 / 20)))[0] + 1; G.append(g[k])
for tag, fn in V.items():
    y = C.up(fn(), 900.0); r = o = i = 0
    for (t, f, _, te), g in zip(part, G):
        p = strongest(y, t + .05, min(te, t + .25))
        if p is None: continue
        d = lambda q: min(abs(12 * np.log2(p / q)), abs(12 * np.log2(2 * p / q)))
        if d(2 * f) < .6 or d(f) < .6: r += 1
        elif len(g) and min(d(q) for q in g) < .6: o += 1
        else: i += 1
    print(f"{key}|{tag}|{r+o+i}|{r}|{o}|{i}", flush=True)
