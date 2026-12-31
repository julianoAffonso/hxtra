"""
How a note falls after its attack: the bass, the guitar it is made from, and
real basses.

    python -I decay.py            # v5 against v6, the stages one by one, and the references

For every stroke of the bass note (annotation, three low strings) the level is
followed from its peak (sought in the first 180 ms) to the next stroke. Level =
RMS envelope under 250 Hz (bass) or under 400 Hz (guitar: its fundamentals and
2nd partials), 25 ms smoothing.
  L100 .. L800   level 100, 200, 400, 800 ms after the peak, dB re the peak, median
                 over the strokes that last that long (n in brackets)
  t-10, t-20     ms to fall 10 / 20 dB, median, a stroke that does not get there
                 before the next one counts as "later" (">" when that is the median)
  tail           150 ms after the last low guitar note has ended (annotation), the bass
                 against its level at that end, dB (what still sounds with no string under it)
"""

import os
import sys
import numpy as np
from scipy.signal import butter, sosfiltfilt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

FS = 48000
AT = (0.1, 0.2, 0.4, 0.8)


def env_db(y, hi):
    """Level in dB at 1 kHz: band 30 Hz..hi, power smoothed over about 25 ms."""
    b = sosfiltfilt(butter(2, (30, hi), btype="band", fs=FS, output="sos"), y)
    p = sosfiltfilt(butter(2, 18, fs=FS, output="sos"), b * b)[::48]
    return 10 * np.log10(np.maximum(p, 1e-12))


def falls(e, spans):
    """Per span (t0, t1): levels at AT after the peak, times to -10 and -20 dB, the peak."""
    rows = []
    for t0, t1 in spans:
        a, b = int(t0 * 1000), min(int(t1 * 1000), len(e))
        if b - a < 120:
            continue
        pk = a + int(np.argmax(e[a:min(a + 180, b)]))
        r = e[pk:b] - e[pk]
        if e[pk] < e.max() - 25:
            continue
        lv = [r[int(t * 1000)] if len(r) > t * 1000 else np.nan for t in AT]
        ts = [float(np.argmax(r < -d)) if (r < -d).any() else np.inf for d in (10, 20)]
        rows.append(lv + ts + [e[pk], len(r)])
    return np.array(rows)


def line(tag, r, extra=""):
    if not len(r):
        return f"   {tag:30s} (no strokes)"
    s = []
    for j in range(4):
        c = r[:, j][~np.isnan(r[:, j])]
        s.append(f"{np.median(c):+6.1f} ({len(c):2d})" if len(c) >= 3 else "      -    ")
    t = []
    for j in (4, 5):
        m = np.median(r[:, j])
        t.append(f"{m:5.0f}" if np.isfinite(m) else f">{np.median(r[:, 7]):4.0f}")
    return f"   {tag:30s} {'  '.join(s)}   {t[0]}  {t[1]}   {extra}"


def spans_of(nts, total):
    import measure as ms
    ts = ms._strokes(nts, total)
    return list(zip(ts, ts[1:] + [total]))


def tail(e, nts, total):
    """150 ms after the end of the last sounding low note, against the level at that end."""
    out = []
    low = [q for q in nts if q.f0 < 258]
    for q in low:
        t = q.end
        if t + 0.2 < total and not any(o.t < t + 0.2 and o.end > t + 0.005 for o in low if o is not q):
            out.append(e[int(t * 1000) + 150] - e[int(t * 1000)])
    return (np.median(out), len(out)) if out else (np.nan, 0)


def take(key):
    import render
    import real
    tr, w, t0, t1 = render.REAL[key]
    return render.src(key), real.notes(tr, t0, t1, w)


def table(fx, keys, p=print):
    p(f"   {'':30s}  {'L100':11s}  {'L200':11s}  {'L400':11s}  {'L800':11s}  t-10   t-20   tail")
    for key in keys:
        x, nts = take(key)
        total = len(x) / FS
        sp = spans_of(nts, total)
        p(f" {key}")
        for tag, f, hi in [("guitar", None, 400)] + [(t, f, 250) for t, f in fx]:
            e = env_db(x if f is None else f(x), hi)
            tl, n = tail(e, nts, total)
            p(line(tag, falls(e, sp), f"{tl:+6.1f} ({n})"))


def references(p=print):
    import real
    p(f"   {'':30s}  {'L100':11s}  {'L200':11s}  {'L400':11s}  {'L800':11s}  t-10   t-20")
    for name, f in (("REAL upright, E string", "Bass.pizz.mf.sulE.E1B1.wav"), ("REAL upright, E string, C2-B2", "Bass.pizz.mf.sulE.C2B2.wav"),
                    ("REAL upright, A string", "Bass.pizz.mf.sulA.A1B1.wav")):
        y = real.bass(f)
        p(line(name, falls(env_db(y, 250), real.note_spans(y))))
    y = real.bass("pbass_riff.wav")
    e = env_db(y, 250)
    # strokes of the riff: rises of 6 dB in 30 ms of the level over 700 Hz, 120 ms apart
    from scipy.signal import butter as bt, sosfiltfilt as ff
    h = ff(bt(2, 700, btype="high", fs=FS, output="sos"), y)
    q = 10 * np.log10(np.maximum(ff(bt(2, 60, fs=FS, output="sos"), h * h)[::48], 1e-10))
    on, last = [], -1000
    for n in range(30, len(q)):
        if q[n] - q[n - 30] > 6 and q[n] > q.max() - 25 and n - last > 120:
            on.append(max(0, n - 20) / 1000)
            last = n
    p(line("REAL electric bass, a riff", falls(e, list(zip(on, on[1:] + [len(y) / FS])))))


KEYS = ("chords_E", "low_strings_Eb", "low_strings_E", "rock_A", "bossa_Eb", "comp_Bb")

if __name__ == "__main__":
    import suboct_v5 as v5
    print(__doc__)
    references()
    V = lambda **k: (lambda x: v5.suboct(x, **k))
    table([("v5", V()), ("v5, Sustain off", V(sustain=0.0)), ("v5, Comp off", V(comp=0.0)),
           ("v5, both off", V(sustain=0.0, comp=0.0))], KEYS)
