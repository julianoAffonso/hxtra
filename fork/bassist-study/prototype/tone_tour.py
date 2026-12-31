"""python -I tone_tour.py <file.m4a> <before.py> <fuller.py>: Precision and Jazz Bass before, now and fuller still, at one loudness, narrated."""
import os, sys, subprocess, tempfile, types
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import numpy as np
from scipy.io import wavfile
from scipy.signal import sosfilt, tf2sos
import track as T, voices as V
from tour import speak, cut
FS = 48000; src = open(D + "/chain_tour.py").read(); exec(src[src.index("_PRE ="):src.index("r = lambda")])
lev = lambda y, l: y * 10 ** ((l - lufs(y)) / 20)
def load(p):
    O = types.ModuleType("o"); O.__file__ = D + "/voices.py"; exec(compile(open(p).read().split("if __name__")[0], "o", "exec"), O.__dict__); return O
W = (("antes", load(sys.argv[2])), ("com corpo", V), ("mais corpo", load(sys.argv[3]))); items, tmp = [], tempfile.mkdtemp()
for n, k, g in (("Batida pop", "s6_ss107", -99), ("Batida de rock com o violão", "s6_rock142", -25), ("Acordes lentos com o violão", "chords_E", -25)):
    x = T.get("seen:" + k)[0]; x = x[:len(x) // 48 * 48]; pre = T.pieces(x, 180.0)
    for v, q in (("precision", "Precision"), ("jazz", "Jazz Bass")):
        for i, (w, M) in enumerate(W): items.append(((f"{n}. {q}, " if i == 0 else "") + w + ".", (lev(cut(x, 0, 6.0), g) if g > -90 else 0) + lev(cut(M.bass(x, v, pre=pre), 0, 6.0), -23)))
g = min(1.0, 0.89 / max(np.abs(y).max() for _, y in items)); gap = np.zeros(FS // 4); seq = []
for say, y in items:
    v = speak(say, tmp); seq += [v, gap]; s = sum(map(len, seq)) / FS; print(f"{int(s//60)}:{int(s%60):02d}  {say}"); seq += [y * g, gap]
z = np.concatenate(seq); w = tmp + "/t.wav"; wavfile.write(w, FS, np.round(z * 32767).astype(np.int16))
subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "160000", w, sys.argv[1]], check=True); print("seconds", len(z) // FS, "gain", round(g, 2))
