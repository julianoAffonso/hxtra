"""python -I harm_eval.py <key>: choosing the note with the help of its 2nd and 3rd partials (a struck string has them; body rumble and a
string that only hums along have few). Scores the choice alone, every 20 Hz band against the annotated lowest note."""
import os, sys, warnings
warnings.simplefilter("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.signal import butter, lfilter, sosfilt
import track as T, chain as C, study_events as E
from bank_eval import bank
FS, FD = C.FS, C.FD
def levels(x, half=7.0):
    x = x[:len(x) // 48 * 48]
    u = sosfilt(butter(4, 1500, fs=FS, output="sos"), sosfilt(butter(2, 55, "high", fs=FS, output="sos"), x))[::8]; p = np.exp(-1 / (0.004 * FD))
    return [lfilter([1 - p], [1, -p], np.abs(bank(u, m * T.CENTRES, h, 2)[1]), axis=1)[:, ::T.HOP] for m, h in ((1, half), (2, 2 * half), (3, 3 * half))]
def salience(A, g=0.5, tilt=0.0, eps=0.02):
    """A1 * (share of partials)^g, and a tilt in favour of low notes (dB an octave)."""
    a, b, c = A; h = b + c; r = h / (h.max(axis=0) + 1e-9)
    return a * (r + eps) ** g * ((T.CENTRES / 110.0) ** (-tilt / 6.02))[:, None]
if __name__ == "__main__":
    key = sys.argv[1]; x, nts = T.get(key); part = [q for q in E.part_from_annotation(nts, len(x) / FS) if q[0] >= 0]
    A = levels(x); V = {"crossover180": T.pieces(x, 180.0)[2]}
    for g in (0, .25, .5, 1.0):
        for tl in (0, 6, 12): V[f"g{g} tilt{tl}"] = salience(A, g, tl)
    for tag, a in V.items():
        for thr in (.35, .5, .7):
            sel = T.choose(a, thr=thr); ok = n = low = oct_ = 0
            for t, f, m, te in part:
                i, j = int((t + .05) * 1000), int(min(te, t + .25) * 1000)
                if j - i < 20 or j > a.shape[1]: continue
                c = np.median(T.CENTRES[sel[i:j]]); n += 1; ok += abs(c - 2 * f) <= 14; low += c < 2 * f - 14
            print(f"{key}|{tag} thr{thr}|{n}|{ok}|{low}", flush=True)
