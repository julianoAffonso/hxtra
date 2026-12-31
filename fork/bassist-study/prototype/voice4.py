"""Round 4: a strictly monophonic, onset-driven bass voice (offline prototype, numpy only).
The timbre is voice A's (the 20-harmonic table of a real electric bass, VOICE_A_DB); what is new is the playing:
one oscillator bank, one pitch at a time, restarted at every stroke, the old note ducked in a few ms.
    render(notes, total)  notes = [(t_on, f0_hz, level)]  (a note ends where the next begins, or when it has decayed)
"""
import numpy as np
from suboct_exp import VOICE_A_DB, VOICE_A_AGES
FS = 48000
_SIGN = np.array([1, 1, -1, -1] * 5, dtype=float)
_TB = np.array(VOICE_A_DB)

def weights(age):
    """the 20 harmonic weights (linear, with A's sign pattern) at `age` seconds after the stroke (array ok)"""
    a = np.clip(np.atleast_1d(age), 0, VOICE_A_AGES[-1])
    out = np.empty((len(a), 20))
    for j in range(20):
        out[:, j] = np.interp(a, VOICE_A_AGES, _TB[:, j])
    return 10 ** (out / 20.0) * _SIGN

def note(f0, n, attack_ms=3.0, tau=0.45, fs=FS, kick=0.0):
    """one note of n samples from its stroke: phase-locked harmonics, table brightness by age, attack ramp, body decay"""
    t = np.arange(n) / fs
    hop = int(0.01 * fs)
    knots = np.arange(0, n + hop, hop) / fs
    W = weights(knots)                                       # (k, 20)
    ph = 2 * np.pi * f0 * t
    y = np.zeros(n)
    for j in range(20):
        if f0 * (j + 1) > 0.45 * fs:
            break
        y += np.interp(t, knots, W[:, j]) * np.cos((j + 1) * ph)
    na = max(1, int(attack_ms * 1e-3 * fs))
    env = np.exp(-t / tau)
    env[:na] *= 0.5 * (1 - np.cos(np.pi * np.arange(na) / na))
    return y * env

def render(notes, total, duck_ms=8.0, tau=0.45, attack_ms=3.0, fs=FS, max_len=2.0, overlap=True):
    """notes sorted by time: (t_on, f0, level). The old note is faded out over duck_ms from the next note's start."""
    y = np.zeros(int(total * fs))
    nd = int(duck_ms * 1e-3 * fs)
    for i, (t, f0, lv) in enumerate(notes):
        a = int(t * fs)
        end = int(notes[i + 1][0] * fs) + (nd if overlap else 0) if i + 1 < len(notes) else a + int(max_len * fs)
        end = min(end, len(y), a + int(max_len * fs))
        n = end - a
        if n <= 0:
            continue
        s = note(f0, n, attack_ms, tau, fs) * lv
        if i + 1 < len(notes) and n > nd:
            s[-nd:] *= 0.5 * (1 + np.cos(np.pi * np.arange(nd) / nd))
        y[a:end] += s
    return y


def note2(f_start, n, f_rev=None, rev_at=None, glide_ms=20.0, attack_ms=4.0, decay_db_s=8.0, fs=FS):
    """one note with an optional single retune (a log-frequency glide over glide_ms starting at rev_at seconds)"""
    t = np.arange(n) / fs
    f = np.full(n, float(f_start))
    if f_rev is not None and rev_at is not None:
        g = np.clip((t - rev_at) / (glide_ms * 1e-3), 0, 1); g = 0.5 - 0.5 * np.cos(np.pi * g)
        f = f_start * (f_rev / f_start) ** g
    ph = 2 * np.pi * np.cumsum(f) / fs
    hop = int(0.01 * fs); knots = np.arange(0, n + hop, hop) / fs
    W = weights(knots)
    y = np.zeros(n)
    for j in range(20):
        if f.max() * (j + 1) > 0.45 * fs:
            break
        y += np.interp(t, knots, W[:, j]) * np.cos((j + 1) * ph)
    na = max(1, int(attack_ms * 1e-3 * fs))
    env = 10 ** (-decay_db_s * t / 20.0)
    env[:na] *= 0.5 * (1 - np.cos(np.pi * np.arange(na) / na))
    return y * env


def render2(notes, total, guitar=None, duck_ms=8.0, mute_db=-30.0, max_len=3.0, decay_db_s=8.0, attack_ms=4.0, fs=FS, hz=lambda m: 440 * 2.0 ** ((m - 12 - 69) / 12)):
    """notes from transcribe2. Held until the next note starts (the old one fades in the last duck_ms) or until the guitar's
    own 70-450 Hz level is mute_db under what it was at the stroke. Level per stroke is note['level_db'] (already compressed)."""
    from scipy.signal import butter, sosfilt
    y = np.zeros(int(total * fs)); nd = int(duck_ms * 1e-3 * fs)
    env = None
    if guitar is not None:
        gb = sosfilt(butter(2, [70, 450], btype="band", fs=fs, output="sos"), guitar)
        k = int(0.02 * fs); env = np.sqrt(np.convolve(gb ** 2, np.ones(k) / k, mode="same")) + 1e-9
    for i, nt in enumerate(notes):
        a = int(nt["t_start"] * fs)
        end = int(notes[i + 1]["t_start"] * fs) if i + 1 < len(notes) else a + int(max_len * fs)
        end = min(end, len(y), a + int(max_len * fs))
        if env is not None:
            s0 = int(nt["t_stroke"] * fs); ref = env[s0:a + int(0.04 * fs)].max()
            lo = a + int(0.10 * fs)
            if lo < end:
                below = np.nonzero(env[lo:end] < ref * 10 ** (mute_db / 20.0))[0]
                if len(below):
                    end = min(end, lo + int(below[0]) + int(0.03 * fs))
        n = end - a
        if n <= 0:
            continue
        f0 = hz(nt["midi_early"]); fr = hz(nt["midi_rev"]) if nt["midi_rev"] is not None else None
        s = note2(f0, n, fr, (nt["t_rev"] - nt["t_start"]) if nt["t_rev"] is not None else None, decay_db_s=decay_db_s, attack_ms=attack_ms, fs=fs)
        s *= 10 ** (nt["level_db"] / 20.0)
        if n > nd:
            s[-nd:] *= 0.5 * (1 + np.cos(np.pi * np.arange(nd) / nd))
        y[a:end] += s
    return y
