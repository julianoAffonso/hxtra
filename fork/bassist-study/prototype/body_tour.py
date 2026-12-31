"""python -I body_tour.py <out dir>: degrees of body for the guided divider (the owner's choice); checks, then the narrated audio."""
import os, sys, subprocess, tempfile, warnings
warnings.simplefilter("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, tf2sos
import chain as C
from div_eval import fast
from study_pairs import load
from div_eval import score
import study_lib as L
from tour import speak, cut
FS, OUT = 48000, sys.argv[1]
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "chain_tour.py")).read()
exec(src[src.index("_PRE ="):src.index("r = lambda")])                    # lufs() only; importing the file would run it
pre = lambda x, k=0.6: C.compress(C.crossover(x[:len(x) // 8 * 8], 120.0), k)
def warm(y, drive):
    """Soft saturation with a little bias (compressed level in, so soft and loud notes get the same); the bias' DC is filtered out."""
    v = np.tanh(drive * y / 0.12 + 0.25) - np.tanh(0.25)
    return sosfilt(butter(1, 25, "high", fs=C.FD, output="sos"), v) * 0.12 / drive
W = {"E1": lambda x: C.up(fast(pre(x), even=0.4), 900.0), "E2": lambda x: C.up(fast(pre(x, 0.75), even=0.7), 900.0),
     "E3": lambda x: C.up(warm(fast(pre(x, 0.75), even=0.6), 1.5), 1300.0)}
# steady tone: delay to half level, and harmonics of the bass note
t = np.arange(FS) / FS
for tag, fn in W.items():
    d = []
    for f in (82.4, 110.0, 146.8):
        x = np.where(t > 0.2, 0.2 * np.sin(2 * np.pi * f * (t - 0.2)), 0.0); y = fn(x); n = int(FS / f * 2)
        e = np.sqrt(np.convolve(y ** 2, np.ones(n) / n)[:len(y)]); d.append((np.argmax(e > 0.5 * e[-8000]) / FS - 0.2) * 1000)
    x = 0.2 * np.sin(2 * np.pi * 110 * t); y = fn(x)[FS // 2:]; w = np.hanning(len(y)); T = np.arange(len(y)) / FS
    h = [abs(np.sum(y * w * np.exp(-2j * np.pi * 55 * k * T))) for k in range(1, 8)]
    print(tag, "delay ms", [round(v) for v in d], "harmonics dB", [round(20 * np.log10(v / h[0] + 1e-6)) for v in h])
tot = {}
for take in ('bossa_E', 'chords_E', 's6_rock142', 's6_rock90', 's6_ss107', 'low_strings_E', 'rock_A'):
    x, nts = load(take)
    for tag, fn in W.items():
        o = score(x, nts, L.normalise(fn(x), -27.0)); q = tot.setdefault(tag, [0, 0]); q[0] += o['right']; q[1] += o['n']
print('right', {k: f'{v[0]}/{v[1]}' for k, v in tot.items()})
G = [("Batida de rock", "s6_rock142", 0, 5.0), ("Bossa nova", "bossa_E", 0, 6.0), ("Acordes lentos", "chords_E", 0, 6.0), ("Outro rock", "s6_rock90", 0, 5.0)]
S = [("E1", "Encorpada."), ("E2", "Mais encorpada."), ("E3", "Encorpada com calor.")]
lev = lambda y, l: y * 10 ** ((l - lufs(y)) / 20); hp = butter(4, 3000, "high", fs=FS, output="sos")
R = {}
for _, take, a, b in G:
    x = load(take)[0]
    for tag, fn in W.items():
        y = fn(x); R[take, tag] = y; q = np.abs(sosfilt(hp, y)); print(take, tag, "above 3 kHz, peak against level dB", round(20 * np.log10(q.max() / np.sqrt(np.mean(y ** 2)))))
tmp, items = tempfile.mkdtemp(), []
for name, take, a, b in G:
    x = load(take)[0]; items.append((name + ". Violão.", lev(cut(x, a, a + 3.0), -23)))
    items += [(say, lev(cut(R[take, tag], a, b), -23)) for tag, say in S]
for name, take, a, b in (G[0], G[1]):
    x = cut(load(take)[0][:len(R[take, "E1"])], a, b)
    items += [(name + " com o violão junto. " + say, lev(x, -25) + lev(cut(R[take, tag], a, b), -25)) for tag, say in S]
g = min(1.0, 0.89 / max(np.abs(y).max() for _, y in items)); gap = np.zeros(FS // 4); seq, idx = [], []
for say, y in items:
    v = speak(say, tmp); seq += [v, gap]; s = sum(map(len, seq)) / FS; idx.append(f"{int(s//60)}:{int(s%60):02d}  {say}"); seq += [y * g, gap]
z = np.concatenate(seq); os.makedirs(OUT, exist_ok=True); w = f"{tmp}/t.wav"; wavfile.write(w, FS, np.round(z * 32767).astype(np.int16))
subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "160000", w, f"{OUT}/encorpada.m4a"], check=True)
print("\n".join(idx)); print("seconds", len(z) // FS, "peak", round(float(np.abs(z).max()), 2), "gain", round(g, 2))
