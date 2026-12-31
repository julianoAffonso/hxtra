"""Pitch jitter 5-60 Hz (cents rms) of the 2nd bass harmonic in the sustained part (100-400 ms) of long events."""
import sys, os, json
import numpy as np
sys.path.insert(0, os.environ.get("SUBOCT_TOOLS", "."))
import study_lib as L
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
FS = 48000
T = ['chords_E','rock_A','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E','s6_rock117','s6_rock90','s6_ss107','s6_rock142']
sos = butter(2, [5, 60], btype="band", fs=FS, output="sos")
R = {k: [] for k in sys.argv[1:]}
for t in T:
    d = json.load(open("pairs/%s.json" % t))
    ys = {k: wavfile.read("pairs/%s_%s.wav" % (t, k))[1] / 32768.0 for k in R}
    for e in d["events"]:
        if e["dur"] < 0.5: continue
        f1 = L.midi_hz(e["midi"])
        for k, y in ys.items():
            tt, f, a = L.inst_freq(y, e["t"], f1, h=2, pre=0.0, post=0.42, smooth_ms=2.0)
            m = (tt >= 0.10) & (tt <= 0.40) & (a > 0.3 * a.max())
            if m.sum() < 0.8 * (0.30 * FS): continue
            c = 1200 * np.log2(np.maximum(f[m], 1) / np.median(f[m]))
            R[k].append(np.std(sosfilt(sos, c)[1000:]))
for k in R: print("%-8s pitch jitter 5-60 Hz of the 2nd harmonic, sustained part: median %.1f cents rms, p90 %.1f (n=%d)" % (k, np.median(R[k]), np.percentile(R[k], 90), len(R[k])))
