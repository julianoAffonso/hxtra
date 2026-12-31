"""
Synthesized guitar test signals (no recordings): additive plucked strings with
inharmonicity, frequency-dependent decay, a second polarisation (slow beating),
a pick noise burst and a short body thump. 6-string and 12-string.

Because the synthesis is additive, the exact frequency of every partial is
known; measure.py uses that to say which sub frequencies are "wanted".
"""

import numpy as np
from scipy.signal import butter, sosfilt

FS = 48000
OPEN = [82.41, 110.00, 146.83, 196.00, 246.94, 329.63]          # E2 A2 D3 G3 B3 E4
B_MAIN = [1.0e-4, 7e-5, 5e-5, 4e-5, 6e-5, 3e-5]                # inharmonicity per string
B_OCT = 2e-5                                                    # thin octave strings
DETUNE_12 = [3.0, -2.5, 2.0, -3.0, 1.5, -2.0]                   # cents, partner string
CHORDS = {                                                      # frets, None = not played
    "E": [0, 2, 2, 1, 0, 0],
    "A": [None, 0, 2, 2, 2, 0],
    "D": [None, None, 0, 2, 3, 2],
    "G": [3, 2, 0, 0, 0, 3],
}


def partial_freqs(f0, b, fmax=9000.0, kmax=80):
    k = np.arange(1, kmax + 1)
    f = k * f0 * np.sqrt(1.0 + b * k * k)
    m = f < fmax
    return k[m], f[m]


def pluck(f0, dur, amp=1.0, b=1e-4, pos=0.14, seed=0, fs=FS):
    """One plucked string. Returns the audio (len = dur*fs)."""
    rng = np.random.default_rng(seed)
    n = int(dur * fs)
    t = np.arange(n) / fs
    k, f = partial_freqs(f0, b)
    a = np.sin(k * np.pi * pos) / k / np.sqrt(1.0 + (f / 4000.0) ** 4)
    loss = 0.35 + 0.0012 * f + 2e-7 * f * f                      # 1/s
    y = np.zeros(n)
    for ki in range(len(k)):
        ph = rng.uniform(-0.15, 0.15)
        e = np.exp(-loss[ki] * t)
        y += a[ki] * e * np.sin(2 * np.pi * f[ki] * t + ph)
        # second polarisation: slightly detuned, slower decay, -12 dB
        y += 0.25 * a[ki] * np.exp(-0.7 * loss[ki] * t) * np.sin(
            2 * np.pi * f[ki] * (1 + 3e-5) * t + rng.uniform(0, 2 * np.pi))
    y /= np.max(np.abs(y)) + 1e-12
    # pick noise: 3 ms burst, 1.5-6 kHz
    nb = int(0.004 * fs)
    burst = rng.standard_normal(nb) * np.exp(-np.arange(nb) / (0.0012 * fs))
    burst = sosfilt(butter(2, [1500, 6000], btype="band", fs=fs, output="sos"), burst)
    y[:nb] += 0.35 * burst / (np.max(np.abs(burst)) + 1e-12)
    # body thump: damped 105 Hz resonance, about -18 dB
    nt = min(n, int(0.12 * fs))
    tt = t[:nt]
    y[:nt] += 0.12 * np.exp(-tt / 0.025) * np.sin(2 * np.pi * 105.0 * tt)
    y[: int(0.0005 * fs)] *= np.linspace(0, 1, int(0.0005 * fs))
    return amp * y


class Note:
    def __init__(self, sid, t, f0, amp=1.0, b=1e-4):
        self.sid, self.t, self.f0, self.amp, self.b = sid, t, f0, amp, b


def twelve(notes):
    """Turn 6-string notes into 12-string courses: octave strings on the four
    low courses (hit 4 ms earlier), unisons on the top two, slight detune."""
    out = []
    for nt in notes:
        s = nt.sid
        det = 2.0 ** (DETUNE_12[s] / 1200.0)
        if s <= 3:
            out.append(Note(s + 6, max(0.0, nt.t - 0.004), 2 * nt.f0 * det, 0.8 * nt.amp, B_OCT))
            out.append(Note(s, nt.t, nt.f0, nt.amp, nt.b))
        else:
            out.append(Note(s, nt.t, nt.f0, 0.8 * nt.amp, nt.b))
            out.append(Note(s + 6, nt.t + 0.003, nt.f0 * det, 0.8 * nt.amp, nt.b))
    return out


def render(notes, total, fs=FS, ring=2.5):
    """Mix notes. A new note on a string damps the previous one on that string."""
    y = np.zeros(int(total * fs))
    by_string = {}
    for nt in notes:
        by_string.setdefault(nt.sid, []).append(nt)
    seed = 1
    for sid, lst in by_string.items():
        lst.sort(key=lambda q: q.t)
        for i, nt in enumerate(lst):
            end = lst[i + 1].t if i + 1 < len(lst) else total
            dur = min(end - nt.t + 0.015, ring, total - nt.t)
            if dur <= 0.02:
                continue
            seg = pluck(nt.f0, dur, nt.amp, nt.b, seed=seed, fs=fs)
            seed += 1
            nf = int(0.015 * fs)
            seg[-nf:] *= np.linspace(1, 0, nf)
            i0 = int(nt.t * fs)
            y[i0:i0 + len(seg)] += seg[: len(y) - i0]
    return y


def all_partials(notes, fmax=1200.0):
    fs_ = []
    for nt in notes:
        _, f = partial_freqs(nt.f0, nt.b, fmax=fmax)
        fs_.extend(f)
        fs_.extend(f * (1 + 3e-5))
    return np.array(fs_)


def fret(s, fr):
    return OPEN[s] * 2.0 ** (fr / 12.0)


def chord_notes(name, t, spread=0.012, up=False, amp=0.6, strings=None, rng=None):
    frets = CHORDS[name]
    idx = [s for s in range(6) if frets[s] is not None and (strings is None or s in strings)]
    order = idx[::-1] if up else idx
    notes = []
    for j, s in enumerate(order):
        a = amp * (rng.uniform(0.8, 1.0) if rng is not None else 1.0)
        notes.append(Note(s, t + j * spread, fret(s, frets[s]), a, B_MAIN[s]))
    return notes


# --------------------------------------------------------------------------
# The test material. Each returns (notes, total_seconds).
# --------------------------------------------------------------------------
def single_notes():
    seq = [(0, 0), (0, 3), (1, 0), (1, 3), (1, 7), (2, 5)]       # E2 G2 A2 C3 E3 G3
    notes = [Note(s, 0.1 + 1.4 * i, fret(s, fr), 0.8, B_MAIN[s]) for i, (s, fr) in enumerate(seq)]
    return notes, 0.1 + 1.4 * len(seq) + 0.6


def bass_line():
    step = 60.0 / 104.0 / 2.0                                    # 8th notes at 104 bpm
    seq = [(0, 0), (0, 0), (0, 3), (1, 0), (1, 2), (1, 0), (0, 3), (0, 0),
           (1, 0), (1, 0), (1, 3), (1, 5), (1, 7), (1, 5), (1, 2), (0, 3),
           (0, 0), (0, 0), (0, 3), (1, 0), (1, 2), (1, 3), (1, 2), (1, 0)]
    notes = [Note(s, 0.1 + step * i, fret(s, fr), 0.8, B_MAIN[s]) for i, (s, fr) in enumerate(seq)]
    last = Note(0, 0.1 + step * len(seq), fret(0, 0), 0.8, B_MAIN[0])
    return notes + [last], 0.1 + step * len(seq) + 1.8


def open_chords():
    notes = []
    for i, c in enumerate(["E", "A", "D", "G"]):
        notes += chord_notes(c, 0.1 + 2.2 * i)
    return notes, 0.1 + 2.2 * 4 + 0.5


def fast_strum():
    rng = np.random.default_rng(7)
    step = 60.0 / 100.0 / 4.0                                    # 16ths at 100 bpm
    notes = []
    for i in range(32):
        c = ["E", "A", "D", "G"][i // 8]
        up = i % 2 == 1
        strings = [2, 3, 4, 5] if up else None
        notes += chord_notes(c, 0.1 + step * i, spread=0.004, up=up,
                             amp=0.45 if up else 0.6, strings=strings, rng=rng)
    return notes, 0.1 + step * 32 + 1.5


MATERIAL = {
    "single_notes": single_notes,
    "bass_line": bass_line,
    "open_chords": open_chords,
    "fast_strum": fast_strum,
}


def make(name, twelve_string=False, fs=FS):
    notes, total = MATERIAL[name]()
    if twelve_string:
        notes = twelve(notes)
    y = render(notes, total, fs)
    return y, notes
