"""python -I wah_eval.py <key> [voices file] | real: how much the colour and the pitch of a note move after the stroke (a wah).
Colour = dB of 250-1500 Hz against 35-250 Hz in 20 ms windows, against the same note at 180-220 ms. `first` = strokes after 400 ms of quiet or the take's first."""
import os, sys, warnings, types
warnings.simplefilter("ignore"); D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import numpy as np
from scipy.signal import sosfilt
from stress import LOW, MID, FS
AT = [10, 20, 30, 45, 60, 90, 130]
def colour(y, on):
    p = lambda b: np.convolve(sosfilt(b, y) ** 2, np.ones(960) / 960, "same") + 1e-10
    c = 10 * np.log10(p(MID) / p(LOW)); return np.array([[c[int((t + a / 1000) * FS)] - np.mean(c[int((t + .18) * FS):int((t + .22) * FS)]) for a in AT] for t in on if (t + .25) * FS < len(y)]).reshape(-1, len(AT))
if __name__ == "__main__":
    if sys.argv[1] == "real":
        from scipy.io import wavfile
        R = os.path.expanduser("~/Desktop/hxtra/local/")
        for f in ("suboct-real-bass/pbass_riff.wav", "suboct-study/data/light-stone/bass48.wav", "suboct-real-bass/Bass.pizz.mf.sulE.E1B1.wav", "suboct-real-bass/Bass.pizz.mf.sulA.A1B1.wav"):
            fs, y = wavfile.read(R + f); y = y.astype(float); y = y.mean(1) if y.ndim > 1 else y
            if fs != FS: from scipy.signal import resample_poly; y = resample_poly(y, 480, fs // 100)
            y = y[:60 * FS] / np.abs(y).max(); e = np.sqrt(np.convolve(y ** 2, np.ones(480) / 480, "same"))[::480]; on = []
            for i in range(6, len(e)):
                if e[i] > 2 * e[i - 5] and e[i] > .1 * e.max() and (not on or i / 100 - on[-1] > .25): on.append(i / 100)
            c = colour(y, on); print(os.path.basename(f), len(c), "strokes, colour at", AT, "ms:", np.round(np.median(c, 0), 1), "travel", round(float(np.median(np.ptp(c, axis=1))), 1))
    else:
        import track as T
        V = types.ModuleType("v"); V.__file__ = D + "/voices.py"; f = sys.argv[2] if len(sys.argv) > 2 else V.__file__; exec(compile(open(f).read().split("if __name__")[0], f, "exec"), V.__dict__)
        x = T.get(sys.argv[1])[0]; pre = T.pieces(x, 180.0, half=float(os.environ.get('HALF', 14)))
        for v in V.VOICE:
            d = {}; y = V.bass(x, v, pre=pre, dbg=d); g = d["ages"]; s = np.nonzero(np.diff(g) < 0)[0] + 1; s = np.r_[s] if len(s) else s
            A = d["A"]; pk = A.max(); q = np.array([A[max(0, i - 60):max(1, i)].mean() < .05 * pk for i in s], bool); w = np.diff(d["ph"], prepend=0) * 6000 / np.pi
            ok = [k for k, i in enumerate(s) if i + 1500 < len(g) and (k + 1 == len(s) or s[k + 1] - i > 1400)]
            if not ok: continue
            c = colour(y, [s[k] / 6000 for k in ok])
            for k, row in zip(ok[:len(c)], c):
                i = s[k]; end = np.median(w[i + 900:i + 1200]); print(v, int(q[k]), *np.round(row, 1), round(float(np.ptp(row)), 1), *[round(12 * np.log2(max(w[i + int(a * 6)], 20) / end), 1) for a in AT[:5]], sep="|")
