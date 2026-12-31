"""
Real guitar for the measures and the tour: the GuitarSet tracks fetched by
fetch_real.py (steel-string acoustic, hexaphonic pickup, CC BY 4.0), with the
ground truth its annotations give (which note sounds on which string, when).

The recordings are downloaded data: they live outside the repository, in the
directory named by SUBOCT_REAL (default ~/Desktop/hxtra/local/suboct-real).
"""

import json
import os
import warnings
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

FS = 48000
DIR = os.environ.get("SUBOCT_REAL", os.path.expanduser("~/Desktop/hxtra/local/suboct-real"))


class Note:
    """Same fields as signals.Note, plus the end of the note."""

    def __init__(self, sid, t, f0, end):
        self.sid, self.t, self.f0, self.end, self.b, self.amp = sid, t, f0, end, 0.0, 1.0


def _read(name):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fs, d = wavfile.read(os.path.join(DIR, name))
    d = d.astype(np.float64) / (32768.0 if d.dtype == np.int16 else 1.0)
    if fs != FS:
        d = resample_poly(d, 160, 147, axis=0)          # 44.1 -> 48 kHz
    return d


def mix(track, t0=0.0, t1=None, peak=0.6):
    """The mono pickup mix, 48 kHz, peak-normalized over the excerpt."""
    x = _read(track + "_mix.wav")
    x = x[int(t0 * FS):int(t1 * FS) if t1 else None]
    return x * (peak / np.max(np.abs(x)))


def strings(track, which, t0=0.0, t1=None, peak=0.6):
    """Sum of some strings of the hexaphonic pickup (0 = low E .. 5 = high E):
    e.g. (0, 1) is everything played on the two low strings and nothing else,
    with the ringing those strings really had."""
    h = _read(track + "_hex_cln.wav")
    x = h[:, list(which)].sum(axis=1)
    x = x[int(t0 * FS):int(t1 * FS) if t1 else None]
    return x * (peak / np.max(np.abs(x)))


def notes(track, t0=0.0, t1=None, which=None):
    """Annotated notes (string 0 = low E), times relative to t0."""
    j = json.load(open(os.path.join(DIR, track + ".jams")))
    ann = [a for a in j["annotations"] if a["namespace"] == "note_midi"]
    out = []
    for a in ann:
        s = int(a["annotation_metadata"]["data_source"])
        if which is not None and s not in which:
            continue
        for d in a["data"]:
            t, dur, midi = d["time"], d["duration"], d["value"]
            if t + dur <= t0 or (t1 is not None and t >= t1):
                continue
            out.append(Note(s, t - t0, 440.0 * 2.0 ** ((midi - 69.0) / 12.0), t - t0 + dur))
    return sorted(out, key=lambda q: q.t)


def target(nts, t, mode, fmax=258.0, hold=0.12):
    """The note a bass player would be playing at time t: the lowest sounding
    one ("lowest") or the most recently plucked one ("latest"), among the
    notes under fmax (the Range). A note counts for `hold` seconds past its
    annotated end, which bridges the gap before the same string is struck again."""
    on = [q for q in nts if q.t <= t < q.end + hold and q.f0 <= fmax]
    if not on:
        return None
    return min(on, key=lambda q: q.f0) if mode == "lowest" else max(on, key=lambda q: q.t)


def mud(y, nts, mode="lowest", lo=60.0, hi=400.0, win=0.2, hop=0.05, fs=FS):
    """Muddiness of a bass voice (y = the bass alone).

    A bass plays one note at a time; what makes a low register muddy is energy
    BETWEEN the harmonics of that note, in the band where neighbouring
    partials fall inside one critical band of the ear (below about 400 Hz the
    critical band is about 100 Hz wide, so two components 10-60 Hz apart are
    heard as roughness or a blur, not as two pitches). So: in frames of
    `win` seconds, the energy in lo..hi Hz that is NOT within 3 % (at least
    4 Hz) of a harmonic of the target bass note (half the frequency of the
    guitar note returned by target()), relative to the energy that is.
    Returns (mud in dB over the take, share of frames where the mud is over
    -6 dB, the per-frame values and their times). Lower is cleaner; 0 dB
    means as much between the harmonics as on them."""
    n, h = int(win * fs), int(hop * fs)
    nfft = 1 << 15
    fr = np.fft.rfftfreq(nfft, 1.0 / fs)
    band = (fr >= lo) & (fr <= hi)
    w = np.hanning(n)
    e_on = e_off = 0.0
    per, tt = [], []
    for i in range(0, len(y) - n, h):
        tq = target(nts, (i + n / 2) / fs, mode)
        if tq is None:
            continue
        f1 = tq.f0 / 2.0
        sp = np.abs(np.fft.rfft(y[i:i + n] * w, nfft)) ** 2
        k = np.round(fr / f1)
        on = band & (k >= 1) & (np.abs(fr - k * f1) < np.maximum(4.0 + 0 * fr, 0.03 * fr) + 1.0 / win)
        a, b = sp[on].sum(), sp[band & ~on].sum()
        if a + b < 1e-9:
            continue
        e_on += a
        e_off += b
        per.append(10 * np.log10((b + 1e-12) / (a + 1e-12)))
        tt.append((i + n / 2) / fs)
    per = np.array(per)
    return 10 * np.log10((e_off + 1e-12) / (e_on + 1e-12)), float(np.mean(per > -6.0)), per, np.array(tt)


def crowd(y, lo=30.0, hi=140.0, win=0.2, hop=0.05, fs=FS):
    """Low-register crowding: the mean number of spectral peaks within 12 dB
    of the strongest in lo..hi Hz (1 = one note down there, 3 = a chord)."""
    n, h = int(win * fs), int(hop * fs)
    nfft = 1 << 15
    fr = np.fft.rfftfreq(nfft, 1.0 / fs)
    m = (fr >= lo) & (fr <= hi)
    w = np.hanning(n)
    cnt = []
    for i in range(0, len(y) - n, h):
        sp = np.abs(np.fft.rfft(y[i:i + n] * w, nfft))[m]
        if sp.max() < 1e-4 * n:
            continue
        pk = (sp[1:-1] > sp[:-2]) & (sp[1:-1] >= sp[2:]) & (sp[1:-1] > sp.max() * 10 ** (-12 / 20))
        cnt.append(pk.sum())
    return float(np.mean(cnt)) if cnt else 0.0


def blur(y, lo=60.0, hi=400.0, win=0.2, hop=0.05, fmin=36.0, fmax=130.0, fs=FS):
    """Muddiness without ground truth: how far the bass voice is from ONE
    clear note. In each frame the fundamental f1 (fmin..fmax) whose harmonic
    series holds the most of the lo..hi Hz energy is found; blur = the energy
    outside that series relative to the energy on it. A single clean note
    gives -25 dB or less, two notes a fifth apart about -3 dB, a triad 0 dB or
    more. Returns (blur in dB over the take, share of frames over -6 dB)."""
    n, h = int(win * fs), int(hop * fs)
    nfft = 1 << 15
    fr = np.fft.rfftfreq(nfft, 1.0 / fs)
    band = (fr >= lo) & (fr <= hi)
    w = np.hanning(n)
    cands = fmin * 2.0 ** (np.arange(0, int(12 * 4 * np.log2(fmax / fmin)) + 1) / 48.0)   # eighth-tones
    masks = []
    for f1 in cands:
        k = np.round(fr / f1)
        masks.append(band & (k >= 1) & (np.abs(fr - k * f1) < np.maximum(4.0, 0.03 * fr) + 1.0 / win))
    e_on = e_off = 0.0
    per = []
    for i in range(0, len(y) - n, h):
        sp = np.abs(np.fft.rfft(y[i:i + n] * w, nfft)) ** 2
        tot = sp[band].sum()
        if tot < 1e-7 * n:
            continue
        on = max(sp[m].sum() for m in masks)
        e_on += on
        e_off += tot - on
        per.append(10 * np.log10((tot - on + 1e-12) / (on + 1e-12)))
    per = np.array(per)
    return 10 * np.log10((e_off + 1e-12) / (e_on + 1e-12)), float(np.mean(per > -6.0)) if len(per) else 0.0


BASS_DIR = os.environ.get("SUBOCT_REAL_BASS", os.path.expanduser("~/Desktop/hxtra/local/suboct-real-bass"))


def bass(name, peak=0.6):
    """A real bass recording fetched by `fetch_real.py bass` (mono 48 kHz wav)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fs, d = wavfile.read(os.path.join(BASS_DIR, name))
    assert fs == FS
    d = d.astype(np.float64)
    return d * (peak / np.max(np.abs(d)))


def note_spans(y, gap=0.25, thr_db=-30.0, fs=FS):
    """(start, end) in seconds of the notes of a recording of separate notes."""
    e = np.array([np.sqrt(np.mean(y[i:i + 480] ** 2)) for i in range(0, len(y) - 480, 480)])
    on = e > e.max() * 10 ** (thr_db / 20)
    out, i = [], 0
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and (on[j] or on[j:j + int(gap * 100)].any()):
                j += 1
            if j - i > 40:
                out.append((i * 0.01, j * 0.01))
            i = j
        else:
            i += 1
    return out
