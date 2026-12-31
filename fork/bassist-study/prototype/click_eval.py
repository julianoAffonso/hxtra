"""python -I click_eval.py <key> [voice]: finds clicks. A click = a burst above 1.5 kHz (or 600 Hz: dark voices), shorter than 6 ms, 6 dB over
everything around it (40 ms each side, so the normal pulse of each cycle does not count)
and louder than -50 dB re the take's level. Prints how many, how loud, and what the block was doing (hand-over, band change, stroke)."""
import os, sys, warnings
warnings.simplefilter("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.signal import butter, sosfilt
FS = 48000; HP = {f: butter(6, f, "high", fs=FS, output="sos") for f in (1500, 600)}
def clicks(y, floor=-50.0, band=1500):
    r = np.sqrt(np.mean(y ** 2)); h = sosfilt(HP[band], y); n = len(h) // 48; e = 20 * np.log10(np.sqrt(np.mean(h[:n * 48].reshape(n, 48) ** 2, axis=1)) / r + 1e-9); out = []
    for i in range(45, n - 45):
        if e[i] < floor or e[i] < e[i - 3:i + 4].max(): continue
        around = np.r_[e[i - 43:i - 4], e[i + 5:i + 44]]
        if e[i] - np.sort(around)[-3] > 6: out.append((i / 1000, float(e[i])))
    return out
if __name__ == "__main__":
    import track as T, voices as V
    x = T.get(sys.argv[1])[0]; pre = T.pieces(x, 180.0)
    for v in V.VOICE:
        y = V.bass(x, v, pre=pre)
        for band, loud in ((1500, -35), (600, -25)):
            c = [l for _, l in clicks(y, -50.0 if band == 1500 else -40.0, band)]
            print(sys.argv[1], band, v, len(c), 0, sum(l > loud for l in c), round(max(c or [-99])), round(len(y) / FS), sep="|", flush=True)
