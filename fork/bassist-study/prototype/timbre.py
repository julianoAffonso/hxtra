"""
Timbre yardsticks: harmonic levels, spectral centroid over time, attack time,
crest factor. Used by measure.py to compare v1, v2 and the bass model
(bassref.py). Offline analysis only.
"""

import numpy as np
from scipy.signal import butter, sosfiltfilt

FS = 48000


def harmonics(y, f1, t0, t1, kmax=24, fs=FS):
    """Level (dB) of harmonics 1..kmax of f1 in y[t0:t1] (Hann window, peak
    within +-3 % or +-4 Hz of k*f1, so stretched partials are found)."""
    seg = y[int(t0 * fs):int(t1 * fs)]
    nfft = 1 << 18
    sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), nfft)) * 2 / np.hanning(len(seg)).sum()
    fr = np.fft.rfftfreq(nfft, 1.0 / fs)
    out = []
    for k in range(1, kmax + 1):
        tol = max(4.0, 0.03 * k * f1)
        m = np.abs(fr - k * f1) < tol
        out.append(20 * np.log10(sp[m].max() + 1e-12))
    return np.array(out)


def centroid(y, t0, t1, lo=30.0, hi=5000.0, fs=FS):
    """Spectral centroid (Hz, amplitude-weighted) of y[t0:t1] within lo..hi."""
    seg = y[int(t0 * fs):int(t1 * fs)]
    sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 1 << 16))
    fr = np.fft.rfftfreq(1 << 16, 1.0 / fs)
    m = (fr >= lo) & (fr <= hi)
    return float((fr[m] * sp[m]).sum() / (sp[m].sum() + 1e-20))


def band_db(y, lo, hi, fs=FS):
    """RMS (dB) of y within lo..hi Hz (zero-phase 4th-order Butterworth)."""
    yb = sosfiltfilt(butter(4, [lo, hi], btype="band", fs=fs, output="sos"), y)
    return 10 * np.log10(np.mean(yb ** 2) + 1e-20)


def share_above(y, f_split, t0, t1, fs=FS):
    """Energy above f_split relative to the whole of y[t0:t1], dB."""
    seg = y[int(t0 * fs):int(t1 * fs)]
    sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 1 << 16)) ** 2
    fr = np.fft.rfftfreq(1 << 16, 1.0 / fs)
    return 10 * np.log10(sp[fr > f_split].sum() / (sp[fr > 20].sum() + 1e-30) + 1e-12)


def attack_ms(y, t_on, fs=FS, span=0.15):
    """Time from the onset until the envelope (peak of |y| over 4 ms, causal)
    first reaches 10 % and 90 % of its maximum within `span` seconds."""
    a = np.abs(y[int(t_on * fs):int((t_on + span) * fs)])
    n = int(0.004 * fs)
    env = np.array([a[max(0, i - n):i + 1].max() for i in range(0, len(a), 12)])
    pk = env.max() + 1e-12
    t = np.arange(len(env)) * 12 / fs * 1e3
    return float(t[np.argmax(env >= 0.1 * pk)]), float(t[np.argmax(env >= 0.9 * pk)])


def crest_db(y, t0, t1, fs=FS):
    seg = y[int(t0 * fs):int(t1 * fs)]
    return 20 * np.log10(np.max(np.abs(seg)) / (np.sqrt(np.mean(seg ** 2)) + 1e-12))


BANDS = ((20, 60), (60, 120), (120, 250), (250, 500), (500, 1000), (1000, 2500))


def band_energies(y, fs=FS):
    """Long-term energy in BANDS, dB re the energy in 20 Hz-8 kHz."""
    ref = band_db(y, 20, 8000, fs)
    return np.array([band_db(y, lo, hi, fs) - ref for lo, hi in BANDS])


def find_f0(seg, lo, hi, fs=FS):
    """Fundamental in lo..hi Hz by harmonic sum (5 harmonics), 0.1 Hz steps."""
    sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 1 << 18))
    df = fs / (1 << 18)
    best, bf = 0.0, lo
    for f in np.arange(lo, hi, 0.1):
        s = sum(sp[int(round(k * f / df))] for k in range(1, 6))
        if s > best:
            best, bf = s, f
    return bf


def partial_decay(y, f1, t0, dur, kmax=8, fs=FS):
    """The life of each partial of a note: for k = 1..kmax, its level 40-120 ms
    after t0 (dB re the strongest) and its decay in dB per second, a straight
    line fitted to its level (80 ms Hann frames every 20 ms) from there to
    t0 + dur. NaN where the partial starts more than 45 dB under the strongest.
    A string shows decays that grow with k (a triangle in a spectrogram); a
    fixed spectrum switched on and off shows the same decay for every k."""
    hop, win = int(0.02 * fs), int(0.08 * fs)
    w = np.hanning(win)
    tt = np.arange(win) / fs
    ts = np.arange(int((t0 + 0.04) * fs), int((t0 + dur) * fs) - win, hop)
    lv = np.array([[20 * np.log10(abs(np.dot(y[a:a + win] * w, np.exp(-2j * np.pi * k * f1 * tt))) * 2 / w.sum() + 1e-9)
                    for k in range(1, kmax + 1)] for a in ts])
    t = (ts - ts[0]) / fs
    first = lv[:4].mean(axis=0)
    rate = np.array([np.polyfit(t, lv[:, k], 1)[0] if first[k] > first.max() - 45 else np.nan for k in range(kmax)])
    return first - first.max(), rate
