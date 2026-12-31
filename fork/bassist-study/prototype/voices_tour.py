"""python -I voices_tour.py <file.m4a> [older voices.py]: some takes before and now, then the four basses, alone and under the guitar, narrated."""
import os, sys, subprocess, tempfile
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import numpy as np
from scipy.io import wavfile
from scipy.signal import sosfilt, tf2sos
import types, track as T, voices as V
from click_eval import clicks
from tour import speak, cut
FS = 48000; src = open(D + "/chain_tour.py").read(); exec(src[src.index("_PRE ="):src.index("r = lambda")])
lev = lambda y, l: y * 10 ** ((l - lufs(y)) / 20)
N = [("precision", "Precision."), ("jazz", "Jazz Bass."), ("hofner", "Rófner."), ("acoustic", "Acústico."), ("moog", "Moog.")]
G = [("Batida de rock", "s6_rock142", 0, 5.0), ("Batida pop", "s6_ss107", 0, 5.0), ("Acordes lentos", "chords_E", 0, 5.0)]
items, R, tmp = [], {}, tempfile.mkdtemp()
if len(sys.argv) > 2:
    O = types.ModuleType("older"); O.__file__ = D + "/voices.py"; exec(compile(open(sys.argv[2]).read().split("if __name__")[0], "older", "exec"), O.__dict__)
    for n, k, v, q in (("Batida de rock", "s6_rock142", "jazz", "Jazz Bass"), ("Batida de rock", "s6_rock142", "hofner", "Rófner"), ("Rock em Lá", "rock_A", "precision", "Precision"), ("Acordes lentos", "chords_E", "jazz", "Jazz Bass")):
        x = T.get("seen:" + k)[0]
        for w, M in (("de antes", O), ("novo", V)): items.append((f"{n}. {q} {w}.", lev(cut(x[:len(x) // 48 * 48], 0, 9.0), -27) + lev(cut(M.bass(x, v), 0, 9.0), -23)))
for n, k, a, b in G:
    x = T.get("seen:" + k)[0]; pre = T.pieces(x, 180.0)
    for t, say in N: R[k, t] = V.bass(x, t, pre=pre)
    if k != "s6_ss107":
        for i, (t, say) in enumerate(N): items.append(((n + ". " if i == 0 else "") + say, lev(cut(R[k, t], a, b), -23)))
for n, k, a, b in G:
    x = T.get("seen:" + k)[0][:len(R[k, "jazz"])]
    for i, (t, say) in enumerate(N): items.append(((n + " com o violão junto. " if i == 0 else "") + say, lev(cut(x, a, b), -25) + lev(cut(R[k, t], a, b), -25)))
for q, y in items: print('  loud bursts', q, [(round(t, 2), round(l)) for t, l in clicks(y, -40., 600) if l > -25])
g = min(1.0, 0.89 / max(np.abs(y).max() for _, y in items)); gap = np.zeros(FS // 4); seq = []
for say, y in items:
    v = speak(say, tmp); seq += [v, gap]; s = sum(map(len, seq)) / FS; print(f"{int(s//60)}:{int(s%60):02d}  {say}"); seq += [y * g, gap]
z = np.concatenate(seq); w = tmp + "/t.wav"; wavfile.write(w, FS, np.round(z * 32767).astype(np.int16))
subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "160000", w, sys.argv[1]], check=True); print("seconds", len(z) // FS, "peak", round(float(np.abs(z).max()), 2), "gain", round(g, 2))
