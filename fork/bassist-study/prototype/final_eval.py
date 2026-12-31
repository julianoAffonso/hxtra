"""python -I final_eval.py <key>: the last round on the note choice, on the finished Precision voice. Per stroke, is the bass on the lowest played note, on another note the guitar really has, or on a
pitch the guitar has not (a peak of the guitar below 230 Hz, within 15 dB of its strongest, 0.6 semitone away at most)?"""
import os, sys, warnings
warnings.simplefilter("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import track as T, chain as C, study_events as E
from div_eval import fast
from chain_eval import strongest
FS = 48000; key = sys.argv[1]; x, nts = T.get(key); part = [q for q in E.part_from_annotation(nts, len(x) / FS) if q[0] >= 0]
import voices as VO
PRE = T.pieces(x, 180.0); fr = np.fft.rfftfreq(1 << 17, 1 / FS); m = (fr > 60) & (fr < 230)
B = lambda **k: (lambda: VO.bass(x, "precision", pre=PRE, **k))
V = {"now 20/12": B(), "hold 15/12": B(hold=15.0), "hold 15/6": B(hold=15.0, fade=6.0), "hold 10/8": B(hold=10.0, fade=8.0), "hold 25/12": B(hold=25.0), "thr .4": B(thr=0.4), "thr .6": B(thr=0.6),
     "wait 5": B(wait=5), "wait 18": B(wait=18), "keep 1": B(keep=1.0), "keep 1.8": B(keep=1.8), "15/6 wait 5 thr .4": B(hold=15.0, fade=6.0, wait=5, thr=0.4)}
G = []
for t, f, _, te in part:
    s = x[int((t + .05) * FS):int(min(te, t + .25) * FS)]; F = np.abs(np.fft.rfft(s * np.hanning(len(s)), 1 << 17))[m]; g = fr[m]
    k = np.nonzero((F[1:-1] > F[:-2]) & (F[1:-1] >= F[2:]) & (F[1:-1] > F.max() * 10 ** (-15 / 20)))[0] + 1; G.append(g[k])
for tag, fn in V.items():
    y = fn(); r = o = i = 0
    for (t, f, _, te), g in zip(part, G):
        p = strongest(y, t + .05, min(te, t + .25))
        if p is None: continue
        d = lambda q: min(abs(12 * np.log2(p / q)), abs(12 * np.log2(2 * p / q)))
        if d(2 * f) < .6 or d(f) < .6: r += 1
        elif len(g) and min(d(q) for q in g) < .6: o += 1
        else: i += 1
    print(f"{key}|{tag}|{r+o+i}|{r}|{o}|{i}", flush=True)
