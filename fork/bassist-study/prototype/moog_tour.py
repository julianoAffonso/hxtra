"""python -I moog_tour.py <file.m4a>: the Moog with its Body knob at 0, 5 and 10, alone and under the guitar, narrated."""
import os, sys, subprocess, tempfile
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import numpy as np
from scipy.io import wavfile
from scipy.signal import sosfilt, tf2sos
import track as T, voices as V
from tour import speak, cut
FS = 48000; src = open(D + "/chain_tour.py").read(); exec(src[src.index("_PRE ="):src.index("r = lambda")])
lev = lambda y, l: y * 10 ** ((l - lufs(y)) / 20)
items, tmp = [], tempfile.mkdtemp()
for n, k, g in (("Batida pop", "s6_ss107", None), ("Acordes lentos", "chords_E", None), ("Batida de rock com o violão", "s6_rock142", -25), ("Batida pop com o violão", "s6_ss107", -25), ("Acordes lentos com o violão", "chords_E", -25)):
    x = T.get("seen:" + k)[0]; x = x[:len(x) // 48 * 48]; pre = T.pieces(x, 180.0)
    for b, w in ((0.0, "corpo no zero"), (5.0, "no meio"), (10.0, "no máximo")): items.append(((n + ". Moog, " if b == 0 else "") + w + ".", (lev(cut(x, 0, 7.0), g) if g else 0) + lev(cut(V.bass(x, "moog", pre=pre, body=b), 0, 7.0), -23)))
g = min(1.0, 0.89 / max(np.abs(y).max() for _, y in items)); gap = np.zeros(FS // 4); seq = []
for say, y in items:
    v = speak(say, tmp); seq += [v, gap]; s = sum(map(len, seq)) / FS; print(f"{int(s//60)}:{int(s%60):02d}  {say}"); seq += [y * g, gap]
z = np.concatenate(seq); w = tmp + "/t.wav"; wavfile.write(w, FS, np.round(z * 32767).astype(np.int16))
subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "160000", w, sys.argv[1]], check=True); print("seconds", len(z) // FS, "gain", round(g, 2))
