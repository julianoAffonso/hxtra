"""python -I stress.py <key> [module]: everything at once for the four basses on one take: right / invented notes, bursts above 600 Hz and
1.5 kHz by moment of the note, and definition (dB of 250-1500 Hz against 35-250 Hz, whole take and first 80 ms of the strokes).
python -I stress.py real: the same bursts and definition for recorded basses, the yardstick."""
import os, sys, glob, warnings, importlib.util
warnings.simplefilter("ignore"); D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, resample_poly
from click_eval import clicks
FS = 48000; LOW = butter(4, [35, 250], "band", fs=FS, output="sos"); MID = butter(4, [250, 1500], "band", fs=FS, output="sos")
def definition(y, on):
    l, m = sosfilt(LOW, y), sosfilt(MID, y); d = lambda a, b: 10 * np.log10((np.mean(b ** 2) + 1e-12) / (np.mean(a ** 2) + 1e-12)); w = np.zeros(len(y), bool)
    for t in on: w[int(t * FS):int((t + 0.08) * FS)] = True
    return d(l, m), d(l[w], m[w]) if w.any() else 0.0
def real():
    R = os.path.expanduser("~/Desktop/hxtra/local/")
    for f in [R + "suboct-real-bass/pbass_riff.wav", R + "suboct-study/data/light-stone/bass48.wav"] + sorted(glob.glob(R + "suboct-real-bass/*.wav"))[:3]:
        fs, y = wavfile.read(f); y = y.astype(float); y = y.mean(1) if y.ndim > 1 else y; y = resample_poly(y, 480, fs // 100) if fs != FS else y; y = y[:FS * 60] / np.abs(y).max()
        e = np.sqrt(np.convolve(y ** 2, np.ones(480) / 480, "same"))[::480]; on = [i / 100 for i in range(6, len(e)) if e[i] > 2 * e[i - 5] and e[i] > .1 * e.max()]
        c, h = [l for _, l in clicks(y, -40., 600)], [l for _, l in clicks(y, -50., 1500)]; a, b = definition(y, on)
        print(f"{os.path.basename(f):28s} {len(y)/FS:3.0f} s  600 Hz loud {sum(l>-25 for l in c)} max {max(c or [-99]):.0f}  1.5k loud {sum(l>-35 for l in h)} max {max(h or [-99]):.0f}  definition {a:.1f} attack {b:.1f}")
def main(key, path):
    import track as T, study_events as E
    from chain_eval import strongest
    sp = importlib.util.spec_from_file_location("vv", path); V = importlib.util.module_from_spec(sp); src = open(path).read().split("if __name__")[0]; V.__file__ = D + "/voices.py"; exec(compile(src, path, "exec"), V.__dict__)
    x, nts = T.get(key); part = [q for q in E.part_from_annotation(nts, len(x) / FS) if q[0] >= 0]; pre = T.pieces(x, 180.0, half=float(os.environ.get('HALF', 14))); fr = np.fft.rfftfreq(1 << 17, 1 / FS); m = (fr > 60) & (fr < 230); G = []
    for t, f, _, te in part:
        s = x[int((t + .05) * FS):int(min(te, t + .25) * FS)]; F = np.abs(np.fft.rfft(s * np.hanning(len(s)), 1 << 17))[m]; k = np.nonzero((F[1:-1] > F[:-2]) & (F[1:-1] >= F[2:]) & (F[1:-1] > F.max() * 10 ** -.75))[0] + 1; G.append(fr[m][k])
    for v in V.VOICE:
        d = {}; y = V.bass(x, v, pre=pre, dbg=d); r = i = n = 0
        for (t, f, _, te), g in zip(part, G):
            p = strongest(y, t + .05, min(te, t + .25))
            if p is None: continue
            q = lambda z: min(abs(12 * np.log2(p / z)), abs(12 * np.log2(2 * p / z))); n += 1
            if q(2 * f) < .6 or q(f) < .6: r += 1
            elif not (len(g) and min(q(z) for z in g) < .6): i += 1
        b = [0, 0, 0]; mx = -99
        for t, l in clicks(y, -40., 600):
            a = d["ages"][min(len(d["ages"]) - 1, int((t - .001) * 6000))]; mx = max(mx, l); b[0 if a < .012 else 1 if a < .06 else 2] += l > -25
        h = [l for _, l in clicks(y, -50., 1500)]; a1, a2 = definition(y, [q[0] for q in part])
        print(key, v, n, r, i, *b, round(mx), sum(l > -35 for l in h), round(max(h or [-99])), round(a1, 2), round(a2, 2), sep="|", flush=True)
if __name__ == "__main__": real() if sys.argv[1] == "real" else main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else D + "/voices.py")
