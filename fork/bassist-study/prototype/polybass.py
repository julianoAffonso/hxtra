"""The four basses, every note of the chord at once: the owner's LTD 12 path (crossover, compressor, octave down of all that is left) with a
bass's harmonics on each note.   python -I polybass.py <key>   measures it on one take against `chain.py`'s imitation of his path and `voices.py`.

Nothing here chooses a note. Narrow bands (8 Hz apart) follow the guitar's own phase; each is halved and carries harmonics 1..10 of its own, so
two notes never meet in one curve and make a third (as they do in a distortion). Harmonics 3 and up come only from bands that stand over their
neighbours: one voice per string. A band lags or leads by where the note lies in it; that is taken off, or the harmonics of two bands on one
string would cancel."""
import os, sys, warnings
warnings.simplefilter("ignore"); D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import numpy as np
import chain as C, voices as V
FS, FD = C.FS, C.FD; HALF = 7.0

def lag(f, c, half=HALF):
    """Phase of a chain.bank() band centred on c for a tone at f."""
    h = np.ones(np.shape(f), complex); w = np.exp(-2j * np.pi * (f - c) / FD)
    for ang in (0.75, 1.25):
        p = np.exp(2 * np.pi * half * np.exp(1j * np.pi * ang) / FD); h = h * (1 - p) / (1 - p * w)
    return np.angle(h)

def signs(ph, a, step=6):
    """+1 or -1 per band: a halved phase may be half a turn off; the weaker neighbour takes the side of the stronger."""
    k, n = a.shape; w = np.ones(k); out = np.empty((k, n)); e = np.exp(1j * ph[:, ::step]); A = a[:, ::step]; order = np.argsort(-A, axis=0)
    for m in range(e.shape[1]):
        for q in order[:, m]:
            nb = [r for r in (q - 1, q + 1) if 0 <= r < k and A[r, m] > A[q, m]]
            if nb:
                r = max(nb, key=lambda r: A[r, m])
                if (e[q, m] * np.conj(e[r, m])).real * w[q] * w[r] < 0: w[q] = -w[q]
        out[:, m * step:(m + 1) * step] = w[:, None]
    return out

def prepare(x, fc=120.0, comp=0.6):
    x = x[:len(x) // 48 * 48]; raw = C.crossover(x, fc); u = C.compress(raw, comp); c, z = C.bank(u, half=HALF); a = np.abs(z); n = z.shape[1]
    f = np.array([np.angle(V.smooth(V.prod(q), 15.0)) * FD / (2 * np.pi) for q in z]); f = np.clip(f, c[:, None] - 12, c[:, None] + 12)
    ph = np.unwrap(np.angle(z), axis=1) - lag(f, c[:, None]); ph /= 2
    s = np.array([V.smooth(q, 4.0) for q in signs(ph, a)])
    nb = np.maximum(np.r_[np.zeros((1, n)), a[:-1]], np.r_[a[1:], np.zeros((1, n))]); peak = np.array([V.smooth(q, 5.0) for q in np.clip(2.0 * (a / (nb + 1e-9)) - 1.0, 0, 1)])
    q = C.follow(np.abs(u), 1.0, 25.0); sl = C.follow(q, 25.0, 60.0); ages = np.empty(n); age = 10 ** 6
    for i in range(n):
        if q[i] > 1.6 * sl[i] and q[i] > 0.01 and age > 0.08 * FD: age = 0
        age += 1; ages[i] = age / FD
    return dict(c=c, a=a, f=f, ph=ph, s=s, peak=peak, ages=ages)

def poly(x, voice, pre=None):
    d = pre or prepare(x); v = V.VOICE[voice]; r = 0.4 + 0.4 * (np.clip((d["f"] / 2 - 41.0) / 41.0, 0, 1) - 0.4); snap = V.smooth(np.exp(-d["ages"] / 0.120), 3.0, 2)
    T_, D_ = zip(*v["fall"]); fall = V.smooth(np.interp(d["ages"], T_, D_), 3.0, 2); out = np.zeros(d["a"].shape[1])
    for h, (lo, hi) in enumerate(zip(v["lo"], v["hi"]), 1):
        g = lo + (hi - lo) * r + (0.0 if h < 3 else 1.44 * (h - 6) + 0.7 * v["clear"] + 0.4 * (v["bright"] + 0.7 * (h - 2)) * snap)
        w = d["a"] * (d["s"] if h % 2 else 1.0) * (d["peak"] if h > 2 else 1.0)
        out += np.sum(w * 10 ** (g / 20) * np.cos(h * d["ph"] + V.DISPERSE[h - 1]), axis=0)
    return C.up(out * v["body"] * 10 ** (fall / 20), v["tone"])

def heard(y, t0, t1, lo=36.0, hi=100.0, under=20.0):
    """Notes in the lows: the peaks within `under` dB of the strongest."""
    s = y[int(t0 * FS):int(t1 * FS)]; F = 20 * np.log10(np.abs(np.fft.rfft(s * np.hanning(len(s)), 1 << 17)) + 1e-9); f = np.fft.rfftfreq(1 << 17, 1 / FS); m = (f > lo) & (f < hi); F, f = F[m], f[m]
    k = np.nonzero((F[1:-1] > F[:-2]) & (F[1:-1] >= F[2:]) & (F[1:-1] > F.max() - under))[0] + 1; return f[k], F[k]

if __name__ == "__main__":
    import track as T, study_events as E
    from chain_eval import strongest
    from click_eval import clicks
    key = sys.argv[1]; x, nts = T.get(key); x = x[:len(x) // 48 * 48]; part = [q for q in E.part_from_annotation(nts, len(x) / FS) if q[0] >= 0]; pre = prepare(x)
    W = {"LTD 12 copy": lambda: C.chain(x, "poly", harm=0, tone_hz=2000), "one note": lambda: V.bass(x, "precision"), **{v: (lambda v=v: poly(x, v, pre)) for v in V.VOICE}}
    for tag, fn in W.items():
        y = fn(); n = right = none = want = got = peaks = ghost = 0; rise = []
        for t, f, _, te in part:
            e = min(te, t + .35); p = strongest(y, t + .05, min(te, t + .25))
            if p is None: continue
            now = [q.f0 for q in nts if q.t < t + .1 and q.end > t + .2]; near = lambda a, b: abs(12 * np.log2(a / b)) < .6; n += 1
            ok = near(p, f) or near(p, 2 * f); right += ok; none += not ok and not any(near(p, g / 2) or near(p, g) for g in now)
            rise.append(E.half_rise(y, t, min(te, t + .4)))
            if e - t < .3: continue
            k, lv = heard(y, t + .05, e); low = sorted({round(g, 1) for g in now if g < 175})
            want += len(low); got += sum(any(near(q, g / 2) for q in k) for g in low); peaks += len(k); ghost += sum(not any(near(q, g / 2) or near(q, g) for g in now) for q in k)
        c = [l for _, l in clicks(y, -40., 600)]; h = [l for _, l in clicks(y, -50., 1500)]; rise = [q for q in rise if q is not None and np.isfinite(q)]
        print("P", key, tag, n, right, none, want, got, peaks, ghost, round(np.median(rise)) if rise else 0, sum(l > -25 for l in c), sum(l > -35 for l in h), sep="|", flush=True)
