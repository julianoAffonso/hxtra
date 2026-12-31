"""
A plucked bass string as a yardstick -- a MODEL, not a recording.

Additive synthesis of an ideal stiff string, plucked at `pluck` (fraction of
the string length from the bridge) and read by a velocity pickup at `pickup`:

    a_k  ~  sin(k pi pluck) * sin(k pi pickup) / k * exp(-k / k_width)
    f_k  =  k f0 sqrt(1 + B k^2)
    decay rate of partial k (1/s) = s0 + s1 f_k + s2 f_k^2

then a 2nd-order low-pass (pickup + cable resonance, or the body for the
upright) and, for the finger and pick styles, a short broadband contact noise.
The three styles are the targets of the three voicings in suboct.py. The
numbers are textbook orders of magnitude (Fletcher & Rossing; Jansson), chosen
by hand; nothing here was fitted to a real instrument.
"""

import numpy as np
from scipy.signal import butter, sosfilt

FS = 48000

STYLES = {
    # P-bass, neck-side split coil, played with the fingers
    "finger": dict(pluck=0.16, pickup=0.16, k_width=14.0, B=1.2e-4,
                   s0=0.45, s1=2.2e-3, s2=1.6e-6, lp_hz=2800.0, lp_q=0.9,
                   noise=0.05, noise_ms=5.0, noise_band=(300.0, 1800.0), rise_ms=4.0),
    # J-bass, both pickups (the bridge one dominates the top), played with a pick
    "pick":   dict(pluck=0.10, pickup=0.09, k_width=30.0, B=1.0e-4,
                   s0=0.40, s1=1.4e-3, s2=0.9e-6, lp_hz=3800.0, lp_q=1.2,
                   noise=0.10, noise_ms=3.0, noise_band=(700.0, 3500.0), rise_ms=1.5),
    # fretless, fingers over the end of the fingerboard: soft start, long singing sustain
    "fretless": dict(pluck=0.22, pickup=0.20, k_width=10.0, B=1.0e-4,
                     s0=0.30, s1=1.6e-3, s2=1.4e-6, lp_hz=2200.0, lp_q=0.8,
                     noise=0.0, noise_ms=5.0, noise_band=(300.0, 1800.0), rise_ms=18.0),
    # flatwound strings with a foam mute: almost no highs, the note is gone in a quarter of a second
    "thump":  dict(pluck=0.18, pickup=0.16, k_width=6.0, B=1.5e-4,
                   s0=5.0, s1=2.5e-2, s2=1.0e-5, lp_hz=1200.0, lp_q=0.7,
                   noise=0.05, noise_ms=8.0, noise_band=(120.0, 600.0), rise_ms=3.0),
    # upright, pizzicato near the end of the fingerboard, no magnetic pickup
    "upright": dict(pluck=0.28, pickup=None, k_width=9.0, B=2.5e-4,
                    s0=1.6, s1=9.0e-3, s2=6.0e-6, lp_hz=1500.0, lp_q=0.7,
                    noise=0.04, noise_ms=8.0, noise_band=(150.0, 900.0), rise_ms=8.0),
}


def partials(f0, style, fmax=6000.0):
    st = STYLES[style]
    k = np.arange(1, 200)
    f = k * f0 * np.sqrt(1.0 + st["B"] * k * k)
    m = f < fmax
    k, f = k[m], f[m]
    a = np.sin(k * np.pi * st["pluck"]) / k * np.exp(-k / st["k_width"])
    if st["pickup"] is not None:
        a = a * np.sin(k * np.pi * st["pickup"])
    else:
        a = a / np.sqrt(k)                 # displacement-like radiation of the body
    loss = st["s0"] + st["s1"] * f + st["s2"] * f * f
    return k, f, a / np.max(np.abs(a)), loss


def note(f0, dur, style="finger", amp=1.0, seed=0, fs=FS):
    st = STYLES[style]
    rng = np.random.default_rng(seed)
    n = int(dur * fs)
    t = np.arange(n) / fs
    k, f, a, loss = partials(f0, style)
    y = np.zeros(n)
    for i in range(len(k)):
        y += a[i] * np.exp(-loss[i] * t) * np.sin(2 * np.pi * f[i] * t)
    nr = max(2, int(st["rise_ms"] * 1e-3 * fs))
    y[:nr] *= 0.5 - 0.5 * np.cos(np.pi * np.arange(nr) / nr)
    y = sosfilt(_lp2(st["lp_hz"], st["lp_q"], fs), y)
    y /= np.max(np.abs(y)) + 1e-12
    nb = int(4 * st["noise_ms"] * 1e-3 * fs)
    burst = rng.standard_normal(nb) * np.exp(-np.arange(nb) / (st["noise_ms"] * 1e-3 * fs))
    burst = sosfilt(butter(2, st["noise_band"], btype="band", fs=fs, output="sos"), burst)
    y[:nb] += st["noise"] * burst / (np.max(np.abs(burst)) + 1e-12)
    return amp * y


def _lp2(f0, q, fs):
    w = 2 * np.pi * f0 / fs
    al = np.sin(w) / (2 * q)
    b = np.array([(1 - np.cos(w)) / 2, 1 - np.cos(w), (1 - np.cos(w)) / 2])
    a = np.array([1 + al, -2 * np.cos(w), 1 - al])
    return np.array([[*(b / a[0]), 1.0, a[1] / a[0], a[2] / a[0]]])


def line(notes, total, style="finger", fs=FS):
    """The same notes as a guitar line (signals.Note list), one octave down,
    each note damped by the next one (a bass plays one note at a time)."""
    notes = sorted(notes, key=lambda q: q.t)
    y = np.zeros(int(total * fs))
    for i, nt in enumerate(notes):
        end = notes[i + 1].t if i + 1 < len(notes) else total
        dur = min(end - nt.t + 0.02, total - nt.t)
        seg = note(nt.f0 / 2.0, dur, style, nt.amp, seed=i, fs=fs)
        nf = int(0.02 * fs)
        seg[-nf:] *= np.linspace(1, 0, nf)
        i0 = int(nt.t * fs)
        y[i0:i0 + len(seg)] += seg[: len(y) - i0]
    return y
