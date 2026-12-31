"""python -I chain_tour.py <wav dir> <out dir>: the narrated comparison for the owner (macOS say/afconvert; Brazilian Portuguese)."""
import os, subprocess, sys, tempfile
import numpy as np
from scipy.io import wavfile
from scipy.signal import sosfilt, tf2sos
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tour import speak, cut
from study_pairs import load
FS, P, OUT = 48000, sys.argv[1], sys.argv[2]
_PRE = tf2sos([1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585])
_RLB = tf2sos([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621])

def lufs(y):
    z = sosfilt(_RLB, sosfilt(_PRE, y))
    n, h = int(0.4 * FS), int(0.1 * FS)
    p = np.array([np.mean(z[i:i + n] ** 2) for i in range(0, max(1, len(z) - n), h)])
    l = -0.691 + 10 * np.log10(p + 1e-12)
    k = l > -70
    if not k.any():
        return -70.0
    rel = -0.691 + 10 * np.log10(np.mean(p[k])) - 10
    k = l > max(-70, rel)
    return -0.691 + 10 * np.log10(np.mean(p[k]))

r = lambda take, tag: wavfile.read(f"{P}/{take}_{tag}.wav")[1] / 32768.0
lev = lambda y, t: y * 10 ** ((t - lufs(y)) / 20)
G = [("Acordes lentos", "chords_E", 0, 6.0), ("Batida de rock", "s6_rock142", 0, 5.0), ("Doze cordas", "s12_padayon", 1, 6.0), ("Caso difícil: a sexta corda solta vibra junto com o Lá", "rock_A", 0, 3.5)]
S = [("today", "Imitação da sua cadeia."), ("A", "Versão A."), ("B", "Versão B.")]
tmp, items = tempfile.mkdtemp(), []
for name, take, a, b in G:
    x = load(take)[0]
    items.append((name + ". Violão.", lev(cut(x, a, a + 3.0), -23)))
    for tag, say in S:
        items.append((say, lev(cut(r(take, tag), a, b), -23)))
for name, take, a, b in G[1:3]:
    x = cut(load(take)[0], a, b)
    for tag, say in S[1:]:
        items.append((name + " com o violão junto. " + say, lev(x, -25) + lev(cut(r(take, tag), a, b), -25)))
g = min(1.0, 0.89 / max(np.abs(y).max() for _, y in items)); gap = np.zeros(int(0.25 * FS)); seq, idx = [], []
for say, y in items:
    v = speak(say, tmp); seq += [v, gap]; t = sum(map(len, seq)) / FS; idx.append(f"{int(t//60)}:{t%60:04.1f}  {say}"); seq += [y * g, gap]
z = np.concatenate(seq); os.makedirs(OUT, exist_ok=True); w = f"{tmp}/t.wav"; wavfile.write(w, FS, np.round(z * 32767).astype(np.int16))
subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "160000", w, f"{OUT}/cadeia-num-bloco.m4a"], check=True)
open(f"{OUT}/indice.txt", "w").write("\n".join(idx) + "\n"); print("\n".join(idx)); print("seconds", round(len(z) / FS), "peak", round(float(np.abs(z).max()), 2))
