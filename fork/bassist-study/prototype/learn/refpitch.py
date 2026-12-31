"""An offline reference for the lowest string sounding after each stroke, for recordings nobody annotated. OURS, not a person's, and it shares
no code with the block: long spectra of the whole stretch up to the next stroke, the lowest pitch whose own fundamental and at least one of its
2nd and 3rd harmonics stand out. An octave pair (12-string) is told from its octave by that fundamental. A stroke is kept only when the whole
stretch, its start and its end give the same pitch and nothing half-visible lies below it.
python -I refpitch.py --calibrate FOLDER...    how often it agrees with the annotation, on annotated takes"""
import os, sys, itertools
import numpy as np
from scipy.signal import find_peaks
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FS = 48000; N = 1 << 17; LO, HI = 70.0, 270.0

def onsets(x, rise=2.0, gap=0.1):
    """strokes: peaks of the spectral flux (80-5000 Hz, 43 ms windows every 10 ms) over its own local median"""
    w = np.hanning(2048); h = 480; fr = np.fft.rfftfreq(2048, 1 / FS); band = (fr > 80) & (fr < 5000)
    X = np.array([np.abs(np.fft.rfft(x[i:i + 2048] * w))[band] for i in range(0, len(x) - 2048, h)]); L = np.log1p(100 * X / (X.max() + 1e-12))
    flux = np.r_[0, np.maximum(L[1:] - L[:-1], 0).mean(axis=1)]
    base = np.array([np.median(flux[max(i - 50, 0):i + 50]) for i in range(len(flux))])
    p, _ = find_peaks(flux - rise * base, height=0.15 * np.percentile(flux, 98), distance=int(gap * 100))
    return (p * h + 1024) / FS

def pitch(s, floor=24.0, need=1, amb=8.0):
    """(f0, clear) of the lowest present pitch of the stretch s; clear = nothing nearly as visible lies lower. floor: the fundamental's least
    level, dB under the strongest peak of 60-1000 Hz; need: how many of harmonics 2 and 3 must be there."""
    S = np.abs(np.fft.rfft(s * np.hanning(len(s)), N)); fr = np.fft.rfftfreq(N, 1 / FS); top = S[(fr > 60) & (fr < 1000)].max(); db = 20 * np.log10(S / (top + 1e-12) + 1e-9)
    res = max(int(2.0 * N / len(s)), 3)                                     # the window's main lobe, in bins
    p, _ = find_peaks(db, height=-45, distance=res); p = p[(fr[p] > 60) & (fr[p] < 1800)]
    keep = [i for i in p if db[i] - np.median(db[max(i - 12 * res, 0):i + 12 * res]) > 15]           # stands out of its surroundings
    f = fr[keep]; lv = db[keep]
    def at(q):
        if not len(f): return -99.0
        c = np.abs(1200 * np.log2(f / q)) < 35
        return float(lv[c].max()) if c.any() else -99.0
    half = None
    for c in sorted({float(v) for v in f if LO <= v <= HI}):
        l1 = at(c); n = sum(at(h * c) > -40 for h in (2, 3))
        if l1 > -floor and n >= need: return c, half is None
        if l1 > -floor - amb and n >= need and half is None: half = c
    return None, False

def reference(x, floor=24.0, need=1, amb=8.0, rise=2.0):
    """[(t, t of the next stroke, f0 or None, why dropped)] for every stroke found"""
    on = onsets(x, rise); out = []
    for i, t in enumerate(on):
        te = on[i + 1] if i + 1 < len(on) else min(len(x) / FS, t + 1.5); end = min(te, t + 1.0); a = int((t + .02) * FS); b = int(end * FS)
        if (b - a) / FS < .2: out.append((t, te, None, "shorter than 0.2 s")); continue
        k = max(int(.6 * (b - a)), int(.18 * FS))
        full, clear = pitch(x[a:b], floor, need, amb); early, _ = pitch(x[a:a + k], floor + 4, need, amb); late, _ = pitch(x[b - k:b], floor + 4, need, amb)
        same = lambda p, q: p is not None and q is not None and abs(12 * np.log2(p / q)) < .6
        why = "no pitch stands out" if full is None else "something half-visible lies lower" if not clear else "start and end disagree" if not (same(full, early) and same(full, late)) else None
        out.append((t, te, None if why else full, why))
    return out

if __name__ == "__main__":
    from gs import takes, load, at_12
    data = [load(t) for t in takes(sys.argv[2:]) if t[2] == "comp"]
    for twelve in (False, True):
        for floor, need in itertools.product((18, 24, 30), (1, 2)):
            n = kept = ok = low = high = octv = 0
            for k, (x, nts, _) in enumerate(data):
                z = at_12(x, nts, seed=k) if twelve else x
                for t, te, f0, why in reference(z.astype(float), floor, need):
                    snd = [q.f0 for q in nts if q.t < min(te, t + .3) - .03 and q.end > t + .08 and q.f0 < 300]
                    if not snd: continue
                    n += 1
                    if f0 is None: continue
                    kept += 1; d = 12 * np.log2(f0 / min(snd)); ok += abs(d) < .6; octv += abs(d - 12) < .6; low += d < -.6; high += d > .6 and not abs(d - 12) < .6
            print(f"{'SIMULATED 12' if twelve else 'six-string  '} floor {floor} dB, {need} of harmonics 2-3: strokes {n}, kept {kept} ({100 * kept / n:.0f} %), agrees {100 * ok / kept:.1f} %, octave above {100 * octv / kept:.1f} %, lower {100 * low / kept:.1f} %, higher {100 * high / kept:.1f} %")
