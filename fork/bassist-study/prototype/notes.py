"""
Per-note tracking of a monophonic line: for every played note, how late the
bass voice arrives, how steady its level is, where its pitch sits and how much
of the output is some other note. This is the measure for "the notes got lost".

Offline analysis only (FFT/Hilbert); the effect itself uses none.
"""

import numpy as np
from scipy.signal import butter, sosfiltfilt, hilbert

import signals as sg

FS = 48000


def _proj(y, f, win=0.050, hop=0.005, fs=FS):
    """Short-time amplitude of the component at f (Hann, `win` seconds)."""
    n = int(win * fs)
    h = int(hop * fs)
    w = np.hanning(n)
    t = np.arange(n) / fs
    k = w * np.exp(-2j * np.pi * f * t)
    idx = np.arange(0, len(y) - n, h)
    a = np.array([abs(np.dot(y[i:i + n], k)) for i in idx]) * 2.0 / w.sum()
    return (idx + n / 2) / fs, a


def note_table(y, notes, fs=FS, lo=30.0, hi=140.0, tol=5.0):
    """notes: list of sg.Note of a monophonic line (sorted by time).
    Returns one dict per note:
      late_ms    time from the onset until the f0/2 component reaches half of
                 its median level inside the note (50 ms window, so about
                 25 ms of this is the window itself; compare, do not read as
                 latency)
      level_db   median level of the f0/2 component, 60 ms after the onset to
                 the next onset
      dip_db     lowest level in that span relative to the median
      cents      energy-weighted median pitch error of the output within +-3
                 semitones of f0/2 (Hilbert instantaneous frequency) against
                 f0/2;  cents_p95 = 95th percentile of |error| (wobble)
      other_db   energy in `lo`..`hi` Hz that is not within `tol` Hz of f0/2, f0 or
                 3 f0/2 (the halved partials 1 to 3), relative to the energy that is.
                 Counts the bass of a note that is still ringing as "other":
                 it says whether the line reads as ONE bass note at a time.
      junk_db    the same, but half of any partial of any note that is still
                 sounding (signals.render lets a note ring until the next
                 one on its string) counts as wanted: what is left is in
                 nobody's pitch. A polyphonic effect should keep this low.
    """
    notes = sorted(notes, key=lambda q: q.t)
    rows = []
    for i, nt in enumerate(notes):
        t0 = nt.t
        t1 = notes[i + 1].t if i + 1 < len(notes) else nt.t + 0.6
        if hasattr(nt, "end"):                      # real notes carry their own end
            t1 = min(t1, max(nt.end, nt.t + 0.12))
        f = nt.f0 * np.sqrt(1 + nt.b) / 2
        a, e = int(max(0, t0 - 0.03) * fs), int(min(len(y) / fs, t1 + 0.03) * fs)
        tt, lv = _proj(y[a:e], f)
        tt = tt + a / fs
        inside = (tt >= t0 + 0.06) & (tt <= t1)
        if t1 - t0 < 0.13 or not inside.any():      # too short to say anything
            continue
        med = np.median(lv[inside]) + 1e-12
        after = tt >= t0
        hit = np.argmax(lv[after] >= 0.5 * med)
        late = (tt[after][hit] - t0) * 1e3 if (lv[after] >= 0.5 * med).any() else np.nan
        dip = 20 * np.log10(lv[inside].min() / med + 1e-12)
        a2, e2 = int((t0 + 0.06) * fs), int(t1 * fs)
        p0, p1 = max(0, a2 - int(0.2 * fs)), min(len(y), e2 + int(0.2 * fs))
        sos = butter(2, [f / 1.19, f * 1.19], btype="band", fs=fs, output="sos")
        an = hilbert(sosfiltfilt(sos, y[p0:p1]))[a2 - p0:e2 - p0 + 1]
        inst = np.diff(np.unwrap(np.angle(an))) * fs / (2 * np.pi)
        w = np.abs(an[:-1]) ** 2
        c = 1200 * np.log2(np.maximum(inst, 1.0) / f)
        order = np.argsort(c)
        cw = np.cumsum(w[order]) / w.sum()
        cmed = c[order][np.searchsorted(cw, 0.5)]
        ca = np.abs(c)
        o2 = np.argsort(ca)
        c95 = ca[o2][np.searchsorted(np.cumsum(w[o2]) / w.sum(), 0.95)]
        seg = y[a2:e2] * np.hanning(e2 - a2)
        sp = np.abs(np.fft.rfft(seg, 1 << 18)) ** 2
        fr = np.fft.rfftfreq(1 << 18, 1.0 / fs)
        band = (fr > lo) & (fr < hi)
        want = (np.abs(fr - f) < tol) | (np.abs(fr - 2 * f) < tol) | (np.abs(fr - 3 * f) < tol)
        other = 10 * np.log10(sp[band & ~want].sum() / (sp[band & want].sum() + 1e-30) + 1e-12)
        wall = want.copy()
        for j, o in enumerate(notes[:i]):
            nxt = [q.t for q in notes[j + 1:] if q.sid == o.sid]
            o_end = o.end if hasattr(o, "end") else (min(nxt) if nxt else o.t + 2.5)
            if o_end > t0 + 0.06:      # still ringing
                for kk in (1, 2, 3):
                    fo = kk * o.f0 * np.sqrt(1 + o.b * kk * kk) / 2
                    wall |= np.abs(fr - fo) < tol
        junk = 10 * np.log10(sp[band & ~wall].sum() / (sp[band & wall].sum() + 1e-30) + 1e-12)
        rows.append(dict(t=t0, f=f, late_ms=late, level_db=20 * np.log10(med), dip_db=dip,
                         cents=cmed, cents_p95=c95, other_db=other, junk_db=junk))
    return rows


def summary(rows):
    g = lambda k: np.array([r[k] for r in rows])
    lv = g("level_db")
    return dict(late_ms_mean=np.nanmean(g("late_ms")), late_ms_max=np.nanmax(g("late_ms")),
                level_spread_db=lv.max() - lv.min(), level_std_db=lv.std(),
                worst_dip_db=g("dip_db").min(), cents_p95_max=g("cents_p95").max(),
                cents_abs_med_max=np.abs(g("cents")).max(),
                other_db_mean=g("other_db").mean(), other_db_worst=g("other_db").max(),
                junk_db_mean=g("junk_db").mean(), junk_db_worst=g("junk_db").max(),
                # a note is "lost" if it drops out, or more of the low band is in
                # nobody's pitch than 1/4 of what is in somebody's
                lost=int(np.sum((g("junk_db") > -6) | (g("dip_db") < -9))),
                not_alone=int(np.sum(g("other_db") > 0)))


def print_table(rows, p=print):
    p("   t(s)   f0/2   late_ms  level_dB  dip_dB  cents  |c|p95  other_dB  junk_dB")
    for r in rows:
        p(f"  {r['t']:5.2f} {r['f']:6.1f}  {r['late_ms']:6.0f}  {r['level_db']:7.1f}  {r['dip_db']:6.1f}"
          f"  {r['cents']:+6.0f}  {r['cents_p95']:5.0f}  {r['other_db']:+7.1f}  {r['junk_db']:+7.1f}")
