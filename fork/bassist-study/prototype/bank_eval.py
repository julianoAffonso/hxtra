"""python -I bank_eval.py <take>|ripple : how many band-passes chain.poly() needs, and how far apart.
Spacings tried: ours (8 Hz); Thuillier's (Aalto 2016: one-pole bands meeting 12 dB down, there for octave UP); the layout of
S. Schulteis' Terrarium Poly Octave (MIT), centres 480*2^(0.027n)-420, two poles, meeting 3 dB down; and wider ones.
"free" = without the step that makes neighbouring bands agree in sign (the Terrarium pedal has none)."""
import os, sys, warnings
warnings.simplefilter("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.signal import lfilter
import chain as C, study_events as E, study_lib as L
from study_pairs import load
from chain_eval import strongest
FS, FD = C.FS, C.FD
ped = lambda n: 480 * 2.0 ** (0.027 * n) - 420
PC = np.array([ped(n) for n in range(0, 14)])
PH = np.array([(ped(n + 1) - ped(n)) * (ped(n) - ped(n - 1)) / (ped(n + 1) - ped(n - 1)) for n in range(0, 14)])
grid = lambda lo, st: np.arange(lo, 200 + st / 2, st)

def bank(u, c, half, poles):
    half = np.broadcast_to(half, c.shape); z = np.empty((len(c), len(u)), complex)
    for k, f in enumerate(c):
        v = u.astype(complex)
        for ang in ((0.75, 1.25) if poles == 2 else (1.0,)):
            p = np.exp((2 * np.pi * half[k] * np.exp(1j * np.pi * ang) + 2j * np.pi * f) / FD)
            v = lfilter([1 - p * np.exp(-2j * np.pi * f / FD)], [1, -p], v)
        z[k] = 2 * v
    return c, z

def free(u):
    _, z = C.bank(u)
    h = np.sqrt(z / (np.abs(z) + 1e-12)); s = np.ones(z.shape)
    s[:, 1:] = np.where(np.real(h[:, 1:] * np.conj(h[:, :-1])) < 0, -1.0, 1.0)
    return np.sum(np.real(h * np.cumprod(s, axis=1)) * np.abs(z), axis=0)

V = {"ours 8/7": None, "pedal": (PC, PH, 2), "pedal free": (PC, PH, 2), "20/7 from 70": (grid(70, 20), 7, 2), "20/7 from 76": (grid(76, 20), 7, 2),
     "20/7 from 82": (grid(82, 20), 7, 2), "20/7 free": (grid(76, 20), 7, 2), "28/7 from 76": (grid(76, 28), 7, 2), "28/7 from 82": (grid(82, 28), 7, 2),
     "28/7 from 90": (grid(90, 28), 7, 2), "28/10 from 82": (grid(82, 28), 10, 2), "20/5 1pole": (grid(76, 20), 5, 1)}
orig, opoly = C.bank, C.poly

def use(tag):
    s = V[tag]
    C.bank = orig if s is None else (lambda u, **k: bank(u, *s))
    C.poly = free if tag.endswith("free") else opoly
    return len(C.bank(np.zeros(16))[0])

def ripple():
    """Level of the octave for a steady tone on every semitone, low E to G3 (crossover and compressor left out)."""
    t = np.arange(int(1.2 * FD)) / FD
    for tag in V:
        n = use(tag); lv = []
        for m in range(40, 56):
            f = 440 * 2 ** ((m - 69) / 12); y = C.poly(np.sin(2 * np.pi * f * t))[FD // 2:]
            w = np.hanning(len(y)); lv.append(20 * np.log10(2 * abs(np.sum(y * w * np.exp(-1j * np.pi * f * t[:len(y)]))) / w.sum() + 1e-9))
        print(f"{tag:14s} bands {n:2d}  spread {max(lv)-min(lv):4.1f} dB   " + " ".join(f"{v - max(lv):.0f}" for v in lv), flush=True)

def main(name):
    x, nts = load(name)
    part = E.part_from_annotation(nts, len(x) / FS) if nts else []
    for tag in V:
        nb = use(tag); y = L.normalise(C.chain(x, "poly"), -27.0)
        ok = bad = 0; r = []; lv = []
        for t, f, m, te in part:
            p = strongest(y, t + 0.05, min(te, t + 0.25))
            if p is None: continue
            d = lambda g: abs(12 * np.log2(p / g))
            snd = [q.f0 / 2 for q in nts if q.t - 0.02 <= t + 0.15 and q.end > t]
            if min(d(f), d(2 * f)) < 0.6: ok += 1
            elif not any(min(d(g), d(2 * g)) < 0.6 for g in snd): bad += 1
            r.append(E.half_rise(y, t, min(te, t + 0.4))); lv.append(L.level_db(y, t + 0.03, min(te, t + 0.2)))
        r = [q for q in r if q is not None and np.isfinite(q)]
        print(f"{name}|{tag}|{nb}|{len(lv)}|{ok}|{bad}|{np.median(r) if r else 0:.1f}|{np.std(lv) if lv else 0:.2f}", flush=True)
if __name__ == "__main__":
    ripple() if sys.argv[1] == "ripple" else main(sys.argv[1])
