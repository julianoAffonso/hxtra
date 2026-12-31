"""python -I mute_tour.py <file.m4a> <before.py>: strums with every other stroke damped, the bass before and now, narrated."""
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
O = load(sys.argv[2]); items, tmp = [], tempfile.mkdtemp()
import mute_eval as E
for n, k, damped in (("Batida pop abafada", "s6_ss107", True), ("Batida de rock abafada", "s6_rock142", True), ("Batida de rock normal", "s6_rock142", False)):
    x = T.get("seen:" + k)[0]; x = x[:len(x) // 48 * 48]
    if damped: x = E.damp(x, E.strokes(V, x), 25.0)
    pre = T.pieces(x, 180.0); items.append((n + ". Só o violão.", lev(cut(x, 0, 5.0), -23))) if damped else None
    for v, q in (("jazz", "Jazz Bass"), ("acoustic", "Acústico")):
        a, b = (cut(M.bass(x, v, pre=pre), 0, 7.0) for M in (O, V)); f = 10 ** ((-23 - lufs(a)) / 20)      # one gain for both: the difference must stay audible
        for w, y in (("antes", a), ("agora", b)): items.append((("" if damped or v != "jazz" or w != "antes" else n + ". ") + f"{q}, {w}.", (lev(cut(x, 0, 7.0), -29) if damped else 0) + y * f))
g = min(1.0, 0.89 / max(np.abs(y).max() for _, y in items)); gap = np.zeros(FS // 4); seq = []
for say, y in items:
    v = speak(say, tmp); seq += [v, gap]; s = sum(map(len, seq)) / FS; print(f"{int(s//60)}:{int(s%60):02d}  {say}"); seq += [y * g, gap]
z = np.concatenate(seq); w = tmp + "/t.wav"; wavfile.write(w, FS, np.round(z * 32767).astype(np.int16))
subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "160000", w, sys.argv[1]], check=True); print("seconds", len(z) // FS, "gain", round(g, 2))
