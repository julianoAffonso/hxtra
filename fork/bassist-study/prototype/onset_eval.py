"""python -I onset_eval.py <key>: which way of hearing a stroke finds the played notes. Counts bass notes found (-15..+40 ms), all detections, and those with no note played near."""
import os, sys, warnings
warnings.simplefilter("ignore"); D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import numpy as np, chain as C, track as T, study_events as E
from scipy.signal import butter, sosfilt, lfilter
FS = 48000
def env(x, lo, hi, up, down):
    s = butter(2, [lo, hi], "band", fs=FS, output="sos") if hi else butter(2, lo, "high", fs=FS, output="sos"); h = np.abs(sosfilt(s, x)); h = h[:len(h) // 8 * 8].reshape(-1, 8).max(1); return C.follow(h, up, down)
def pick(e, ratio, slow, floor, rest=60.0):
    """A stroke: the envelope over `ratio` times its own `slow` ms mean (delayed 8 ms)."""
    p = np.exp(-1000 / (slow * 6000)); m = lfilter([1 - p], [1, -p], e); m = np.r_[np.zeros(48), m[:-48]]; on = (e > ratio * m) & (e > floor * np.maximum.accumulate(np.r_[1e-9, e])[1:]); out = []; last = -10 ** 9; armed = True
    for i in np.nonzero(on)[0]:
        if i - last > rest * 6: out.append(i / 6000); last = i
    return np.array(out)
if __name__ == "__main__":
    k = sys.argv[1]; x, nts = T.get(k); bass = np.array([q[0] for q in E.part_from_annotation(nts, len(x) / FS) if q[0] >= 0]); every = np.array([q.t for q in nts]); W = {}
    import voices as V
    d = {}; V.bass(x, "precision", dbg=d); W["now"] = np.nonzero(np.diff(d["ages"]) < 0)[0] / 6000
    for n, lo, hi in (("60-250", 60, 250), ("250-1500", 250, 1500), ("1500+", 1500, None), ("80-1000", 80, 1000)):
        e = env(x, lo, hi, 1.0, 25.0)
        for r in (1.6, 2.2, 3.0): W[f"{n} x{r}"] = pick(e, r, 60.0, 0.03)
    for n, s in W.items():
        if not len(s): s = np.array([-9.])
        dt = s[None] - bass[:, None]; hit = ((dt > -.015) & (dt < .04)).any(1).sum(); far = (np.min(np.abs(s[:, None] - every[None]), 1) > .05).sum(); f = [q[(q > -.015) & (q < .04)] for q in dt]; late = np.median([q[0] for q in f if len(q)] or [0])
        print("O", n, len(bass), hit, len(s), far, round(float(late) * 1000), sep="|")
