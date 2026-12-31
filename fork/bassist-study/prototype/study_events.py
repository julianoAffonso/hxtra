"""
Matched pairs for the study: the bass part of a guitar take (events), the same part played by REAL single notes
(Library, Iowa double bass) and by the block (v6), and per-event measures on both.

An event = (t stroke, f1 bass Hz, midi, t next stroke or end of the note, kind tags). For the annotated
GuitarSet takes the part is: at each annotated onset of a note under RANGE Hz that is the LOWEST note sounding
then, the bass plays that note one octave down, until the next event (a bass plays one note at a time). For
unannotated takes (12-string) the part is the notes the block itself plays (segment()), which says nothing
about whether the block is right.
"""

import sys
import numpy as np
import study_lib as L

FS = L.FS
RANGE = 200.0


def part_from_annotation(nts, total, fmax=RANGE, hold=0.12):
    """[(t, f1_bass, midi, t_end)] from real.Note objects."""
    cand = sorted([q for q in nts if q.f0 <= fmax], key=lambda q: q.t)
    ev = []
    for q in cand:
        lower = [r for r in nts if r is not q and r.t <= q.t < r.end + hold and r.f0 < q.f0 - 0.5]
        if lower:
            continue
        if ev and q.t - ev[-1][0] < 0.04:               # two strings of one strum: keep the lower one
            if q.f0 / 2 < ev[-1][1]:
                ev[-1] = [q.t, q.f0 / 2, 0, 0]
            continue
        ev.append([q.t, q.f0 / 2, 0, 0])
    out = []
    for i, (t, f, _, _) in enumerate(ev):
        te = ev[i + 1][0] if i + 1 < len(ev) else min(total, t + 1.5)
        m = int(round(L.hz_midi(f)))
        if 28 <= m <= 47:
            out.append((t, f, m, te))
    return out


def part_from_output(y):
    out = []
    for a, b, m, pk in L.segment(y):
        if 28 <= m <= 47 and b - a > 0.08:
            out.append((a, L.midi_hz(m), m, b))
    # make strictly sequential
    res = []
    for e in out:
        if res and e[0] < res[-1][3]:
            res[-1] = (res[-1][0], res[-1][1], res[-1][2], e[0])
        res.append(e)
    return [e for e in res if e[3] - e[0] > 0.06]


def stroke_db(x, t, fs=FS):
    """Level of the guitar's 60-300 Hz in the 60 ms after the stroke (dB)."""
    return L.level_db(x, t, t + 0.06, 60.0, 300.0, fs)


def real_line(lib, x, part, total):
    """Real notes for the part; the dynamic layer from the stroke's level against the loudest stroke."""
    lv = np.array([stroke_db(x, t) for t, _, _, _ in part])
    top = np.nanmax(lv)
    dyns = ["ff" if v > top - 4 else ("mf" if v > top - 10 else "pp") for v in lv]
    notes = [(t, te, m) for t, f, m, te in part]
    return L.assemble(lib, notes, total, dyns=dyns), dyns


def kinds(part, i, dyn):
    t, f, m, te = part[i]
    k = []
    dur = te - t
    k.append("fast" if dur < 0.2 else ("mid" if dur < 0.5 else "long"))
    if i > 0:
        pm = part[i - 1][2]
        k.append("repeat" if pm == m else ("step" if abs(pm - m) <= 2 else "leap"))
    else:
        k.append("first")
    k.append("low" if m <= 31 else ("midreg" if m <= 38 else "high"))
    k.append("hard" if dyn == "ff" else ("soft" if dyn == "pp" else "medium"))
    return k


def half_rise(y, t0, t1, fs=FS):
    """ms from t0 until the 5 ms-RMS envelope of y (under 250 Hz) reaches half (-6 dB) of its peak in [t0, t1]."""
    seg = y[int((t0 - 0.02) * fs):int(t1 * fs)]
    if len(seg) < 400:
        return np.nan
    from scipy.signal import butter, sosfilt
    b = sosfilt(butter(2, 250, fs=fs, output="sos"), seg)
    n = 240
    e = np.array([np.sqrt(np.mean(b[i:i + n] ** 2)) for i in range(0, len(b) - n, 48)])
    if len(e) < 5 or e.max() < 1e-6:
        return np.nan
    pk = e[:int(0.25 * fs / 48)].max()
    k = int(np.argmax(e >= 0.5 * pk))
    return (k * 48 + n / 2) / fs * 1000 - 20.0


def measures(y, ev, i, part, fs=FS):
    t, f1, m, te = ev
    dur = te - t
    r = {}
    r["rise"] = L.rise_to_pitch(y, t, f1, te) * 1000
    r["half"] = L.t50(y, t, f1)
    r["hi_first30"] = L.band_ratio(y, t, t + 0.03, 300, 3000, 25, 450)
    r["hi_30_80"] = L.band_ratio(y, t + 0.03, t + 0.08, 300, 3000, 25, 450)
    r["hi2_first30"] = L.band_ratio(y, t, t + 0.03, 700, 3000, 25, 450)
    r["hi2_100_200"] = L.band_ratio(y, t + 0.1, min(t + 0.2, te), 700, 3000, 25, 450) if dur > 0.22 else np.nan
    if dur > 0.2:
        c, ms, w = L.pitch_start(y, t, f1)
        r["pitch_cents"], r["settle_ms"], r["wobble_cents"] = c, ms, w
    if i > 0 and abs(part[i - 1][2] - m) in (3, 4, 6, 8, 9, 10, 11) and part[i - 1][3] > t - 0.05:
        fo = part[i - 1][1]
        base = L.level_db(y, t - 0.05, t - 0.01, fo * 0.88, fo * 1.12 * 4)
        r["old_drop"] = [L.level_db(y, t + d, t + d + 0.03, fo * 0.88, fo * 1.12 * 3) - base for d in (0.0, 0.04, 0.08, 0.15)]
    r["hi_100_200"] = L.band_ratio(y, t + 0.1, min(t + 0.2, te), 300, 3000, 25, 450) if dur > 0.22 else np.nan
    r["hi_300_500"] = L.band_ratio(y, t + 0.3, min(t + 0.5, te), 300, 3000, 25, 450) if dur > 0.52 else np.nan
    if dur > 0.45:
        t1 = min(te - 0.02, t + 1.0)
        r["slopes"] = [L.partial_slope(y, f1, t + 0.08, t1, h) for h in range(1, 7)]
    # on the pitch: comb share 100-140 ms after the stroke, and the share on the PREVIOUS note's harmonics
    if dur > 0.16:
        r["comb_150"] = L.comb_energy(y, t + 0.15, f1)
    if i > 0 and part[i - 1][2] != m:
        r["old_150"] = L.comb_energy(y, t + 0.15, part[i - 1][1])
        r["old_80"] = L.comb_energy(y, t + 0.08, part[i - 1][1])
    r["peak"] = L.level_db(y, t, t + 0.15)
    r["fall100"] = L.level_db(y, t + 0.1, t + 0.15) - r["peak"] if dur > 0.2 else np.nan
    return r
