"""python -I poly_tour.py <file.m4a>: LTD 12 imitation, one note and every note side by side, then the four polyphonic basses, narrated."""
import os, sys, subprocess, tempfile
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import numpy as np
from scipy.io import wavfile
from scipy.signal import sosfilt, tf2sos
import chain as C, track as T, voices as V, polybass as B
from click_eval import clicks
from tour import speak, cut
FS = 48000; src = open(D + "/chain_tour.py").read(); exec(src[src.index("_PRE ="):src.index("r = lambda")])
lev = lambda y, l: y * 10 ** ((l - lufs(y)) / 20); tmp, items = tempfile.mkdtemp(), []
N = [("precision", "Precision."), ("jazz", "Jazz Bass."), ("hofner", "Rófner."), ("acoustic", "Acústico.")]
G = [("Acordes lentos", "chords_E"), ("Batida pop", "s6_ss107"), ("Batida de rock", "s6_rock142")]
X = {k: T.get("seen:" + k)[0] for _, k in G}; X = {k: x[:len(x) // 48 * 48] for k, x in X.items()}; pre = {k: B.prepare(x) for k, x in X.items()}
mix = lambda k, y: lev(cut(X[k], 0, 5.0), -25) + lev(cut(y, 0, 5.0), -25)
for n, k in G:
    three = [("Imitação do LTD 12.", C.chain(X[k], "poly", harm=0, tone_hz=2000)), ("Uma nota, Jazz Bass.", V.bass(X[k], "jazz")), ("Polifônico, Jazz Bass.", B.poly(X[k], "jazz", pre[k]))]
    for i, (say, y) in enumerate(three): items.append(((n + ". " if i == 0 else "") + say, lev(cut(y, 0, 5.0), -23)))
    for i, (say, y) in enumerate(three[1:]): items.append((("Com o violão. " if i == 0 else "") + say, mix(k, y)))
for n, k in G[:2]:
    for i, (t, say) in enumerate(N): items.append(((n + ", polifônico com o violão. " if i == 0 else "") + say, mix(k, B.poly(X[k], t, pre[k]))))
for q, y in items:
    c = [(round(t, 2), round(l)) for t, l in clicks(y, -40., 600) if l > -25]
    if c: print("  loud bursts", q, c)
g = min(1.0, 0.89 / max(np.abs(y).max() for _, y in items)); gap = np.zeros(FS // 4); seq = []
for say, y in items:
    v = speak(say, tmp); seq += [v, gap]; s = sum(map(len, seq)) / FS; print(f"{int(s//60)}:{int(s%60):02d}  {say}"); seq += [y * g, gap]
z = np.concatenate(seq); w = tmp + "/t.wav"; wavfile.write(w, FS, np.round(z * 32767).astype(np.int16))
subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "160000", w, sys.argv[1]], check=True); print("seconds", len(z) // FS, "peak", round(float(np.abs(z).max()), 2), "gain", round(g, 2))
