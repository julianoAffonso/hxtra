"""python -I chain_eval.py <take> <outdir>: the owner's chain as one block (chain.py) against v6, on one take. Prints one line per version."""
import os, sys, warnings
warnings.simplefilter("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.io import wavfile
import chain as C, study_events as E, study_lib as L
from study_pairs import load
from suboct import suboct
FS = 48000

def strongest(y, t0, t1):
    s = y[int(t0 * FS):int(t1 * FS)]
    if len(s) < 3000: return None
    F = np.abs(np.fft.rfft(s * np.hanning(len(s)), 1 << 18)); f = np.fft.rfftfreq(1 << 18, 1 / FS)
    m = (f > 34) & (f < 135)
    return f[m][np.argmax(F[m])]

def main(name, out):
    os.makedirs(out, exist_ok=True)
    x, nts = load(name)
    vs = {"v6": lambda: suboct(x), "today": lambda: C.chain(x, "poly", harm=0, tone_hz=2000), "A": lambda: C.chain(x, "poly"), "B": lambda: C.chain(x, "div")}
    part = E.part_from_annotation(nts, len(x) / FS) if nts else []
    for tag, fn in vs.items():
        y = fn(); y = L.normalise(y, -27.0); wavfile.write(f"{out}/{name}_{tag}.wav", FS, np.round(np.clip(y, -1, 1) * 32767).astype(np.int16))
        k = {"right": 0, "chord": 0, "foreign": 0}; r = []; lv = []
        for t, f, m, te in part:
            p = strongest(y, t + 0.05, min(te, t + 0.25))
            if p is None: continue
            d = lambda g: abs(12 * np.log2(p / g))
            sounding = [q.f0 / 2 for q in nts if q.t - 0.02 <= t + 0.15 and q.end > t]
            k["right" if min(d(f), d(2 * f)) < 0.6 else "chord" if any(min(d(g), d(2 * g)) < 0.6 for g in sounding) else "foreign"] += 1
            r.append(E.half_rise(y, t, min(te, t + 0.4))); lv.append(L.level_db(y, t + 0.03, min(te, t + 0.2)))
        r = [q for q in r if q is not None and np.isfinite(q)]
        n = max(1, sum(k.values()))
        hi = L.band_ratio(y, 0.5, len(y) / FS - 0.5, 200, 700)
        print(f"{name:12s} {tag:6s} n {n:3d} right {100*k['right']//n:3d}% chord {100*k['chord']//n:3d}% foreign {100*k['foreign']//n:3d}%  rise {np.median(r) if r else 0:4.0f} ms  200-700Hz {hi:6.1f} dB  level spread {np.std(lv) if lv else 0:4.1f}", flush=True)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
