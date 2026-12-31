"""
The owner's own bass chain as one block (offline prototype, 2026-12-24).

On the unit he makes the bass with three blocks on the lower path: a crossover at 120 Hz, a compressor (Kinky Comp) and
Poly Pitch at -12. No stage there decides "which note is the bass": the crossover lets the lowest string through and
turns the rest down, and the pitch stage moves whatever is left. This file does the same in one place, and adds the
harmonics a bass has and a low-passed guitar has not.

  in -> low cut -> crossover (Range) -> decimate by 8 -> compressor -> octave down -> voice -> tone -> level

Two octave stages are compared:
  poly()  a bank of narrow complex band-passes, each band's phase halved (every note goes down)
  div()   a divider in the OC-2 manner: the crossover's output changes sign once per cycle (one note at a time)

numpy/scipy only, causal, no look-ahead. Not a block yet; nothing here ran on a unit.
"""
import numpy as np
from scipy.signal import butter, lfilter, sosfilt

FS, D = 48000, 8
FD = FS // D


def crossover(x, fc, order=4):
    """Low side of a crossover (two cascaded Butterworths, 24 dB an octave at order 4), then decimated."""
    s = butter(order // 2, fc, fs=FS, output="sos")
    y = sosfilt(s, sosfilt(s, x))
    y = sosfilt(butter(4, 1500, fs=FS, output="sos"), y)          # what the decimator needs
    y = sosfilt(butter(2, 55, "high", fs=FS, output="sos"), y)    # handling noise under the low E
    return y[::D]


def follow(a, att_ms, rel_ms):
    ka, kr = np.exp(-1000 / (att_ms * FD)), np.exp(-1000 / (rel_ms * FD))
    out, e = np.empty_like(a), 0.0
    for i, v in enumerate(a):
        e = v + (ka if v > e else kr) * (e - v)
        out[i] = e
    return out


def compress(u, amount=0.6, ref=0.12, rel_ms=250.0, gate=0.004):
    """Levels the notes the crossover turned down unevenly (a C is 6 dB under a low E at 120 Hz)."""
    e = follow(np.abs(u), 2.0, rel_ms)
    g = (np.maximum(e, 1e-5) / ref) ** (-amount)
    g *= np.clip(e / gate, 0, 1) ** 2                             # silence stays silent
    return u * g


def bank(u, lo=72.0, hi=200.0, step=8.0, half=7.0):
    """Complex band-passes (two one-poles each): analytic output, unity gain at the centre.
    17 bands. Half width 7 Hz keeps G2 and B2 apart (19 dB; 0 dB at 12 Hz) and answers in 26 ms instead of 16."""
    c = np.arange(lo, hi + 1, step)
    out = np.empty((len(c), len(u)), complex)
    for k, f in enumerate(c):
        z = u.astype(complex)
        for ang in (0.75, 1.25):
            p = np.exp((2 * np.pi * half * np.exp(1j * np.pi * ang) + 2j * np.pi * f) / FD)
            z = lfilter([1 - p * np.exp(-2j * np.pi * f / FD)], [1, -p], z)
        out[k] = 2 * z
    return c, out


def poly(u, **kw):
    """Octave down of every note: each band's phase halved, the sign kept continuous and agreed with its louder neighbour."""
    _, z = bank(u, **kw)
    a = np.abs(z) + 1e-12
    h = np.sqrt(z / a)                                            # principal root: jumps sign once a cycle
    k, n = z.shape
    flip = np.ones((k, n))
    flip[:, 1:] = np.where(np.real(h[:, 1:] * np.conj(h[:, :-1])) < 0, -1.0, 1.0)
    h = h * np.cumprod(flip, axis=1)
    # neighbours that hold the same partial must not cancel: the weaker one takes the sign of the stronger
    s, w, sm = np.ones(k), np.ones(k), np.exp(-1 / (0.004 * FD))
    y = np.empty(n)
    step = 6                                                      # signs looked at once a millisecond
    for i in range(0, n, step):
        j = min(n, i + step)
        for q in np.argsort(-a[:, i])[:]:
            nb = [r for r in (q - 1, q + 1) if 0 <= r < k and a[r, i] > a[q, i]]
            if nb:
                r = max(nb, key=lambda r: a[r, i])
                if np.real(h[q, i] * np.conj(h[r, i])) * w[q] * w[r] < 0:
                    w[q] = -w[q]
        seg = np.real(h[:, i:j]) * a[:, i:j]
        for t in range(j - i):
            s = w + sm * (s - w)
            y[i + t] = s @ seg[:, t]
    return y


def div(u, hyst=0.35):
    """The crossover's output with its sign changed once a cycle. The sign turns at the zero crossing, so nothing clicks."""
    e = follow(np.abs(u), 0.5, 40.0)
    y, sg, armed = np.empty_like(u), 1.0, True
    prev = 0.0
    for i, v in enumerate(u):
        if v < -hyst * e[i]:
            armed = True
        if armed and prev <= 0 < v:
            sg, armed = -sg, False
        y[i] = sg * v
        prev = v
    return y


def voice(y, harm=0.5):
    """Harmonics from the bass note itself: a level-independent curve (so soft notes keep their timbre)."""
    if harm <= 0:
        return y
    e = follow(np.abs(y), 1.0, 60.0) + 1e-4
    v = np.clip(y / e, -1.2, 1.2)
    t2, t3, t4, t5 = 2 * v**2 - 1, 4 * v**3 - 3 * v, 8 * v**4 - 8 * v**2 + 1, 16 * v**5 - 20 * v**3 + 5 * v
    w = v + harm * (0.9 * t2 + 0.7 * t3 + 0.35 * t4 + 0.2 * t5)
    return lfilter([1, -1], [1, -np.exp(-2 * np.pi * 25 / FD)], w * e)


def up(y, tone_hz):
    n = len(y) * D
    z = np.interp(np.arange(n) / D, np.arange(len(y)), y)
    z = sosfilt(butter(4, 2200, fs=FS, output="sos"), z)
    return sosfilt(butter(2, tone_hz, fs=FS, output="sos"), z)


def chain(x, mode="poly", fc=120.0, comp=0.6, harm=None, tone_hz=900.0):
    if harm is None:
        harm = 0.7 if mode == "poly" else 0.0                     # the divider makes its own harmonics
    n = len(x) // D * D
    u = compress(crossover(x[:n], fc), comp) if comp > 0 else crossover(x[:n], fc)
    y = {"poly": poly, "div": div}[mode](u)
    return up(voice(y, harm), tone_hz)
