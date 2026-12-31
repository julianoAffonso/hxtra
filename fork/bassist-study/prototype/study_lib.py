"""
Study of the difference between a real bass and the guitar-to-bass block (tools for FINDINGS.md).

Offline analysis only (FFTs here are never part of the block). Run scripts with `python -I` from another
directory; the data lives outside the repository in SUBOCT_STUDY (default ~/Desktop/hxtra/local/suboct-study).

  f0_track(y)        pitch of a bass-only signal (36..130 Hz) every 10 ms, a harmonic comb on 80 ms frames
  segment(y)         the notes such a signal plays: (t_on, t_off, midi, peak dB)
  Library            single real bass notes by midi number and dynamic
  assemble(...)      a line of real notes at given times, one at a time, the old one damped
  comb_energy(...)   the share of a short frame that lies on the harmonics of a given note
  rise_to_pitch(...) time from the stroke until the frame IS that note
  partial_slope, band_ratio, level_db ...  decay of a partial, brightness, level
"""

import os
import warnings
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

FS = 48000
STUDY = os.environ.get("SUBOCT_STUDY", os.path.expanduser("~/Desktop/hxtra/local/suboct-study"))


def midi_hz(m):
    return 440.0 * 2.0 ** ((np.asarray(m, dtype=float) - 69.0) / 12.0)


def hz_midi(f):
    return 69.0 + 12.0 * np.log2(np.asarray(f, dtype=float) / 440.0)


def read(path):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fs, d = wavfile.read(path)
    if d.dtype == np.int16:
        d = d.astype(np.float64) / 32768.0
    elif d.dtype == np.int32:
        d = d.astype(np.float64) / 2147483648.0
    else:
        d = d.astype(np.float64)
    if d.ndim > 1:
        d = d.mean(axis=1)
    assert fs == FS, fs
    return d


_GRID = 36.0 * 2.0 ** (np.arange(0, int(96 * np.log2(130.0 / 36.0)) + 1) / 96.0)     # 1/8 semitone


def comb_scores(seg, nh=6, nfft=1 << 16, fs=FS, grid=_GRID):
    """Harmonic comb score for every f of the grid: the sum over harmonics 1..nh of the local peak of the magnitude
    spectrum (within about +-2 %), weighted 1/sqrt(h)."""
    sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), nfft))
    df = fs / nfft
    sc = np.zeros(len(grid))
    for h in range(1, nh + 1):
        f = grid * h
        k = (f / df).astype(int)
        w = np.maximum(2, (0.02 * f / df).astype(int))
        m = np.zeros(len(grid))
        for off in (-1.0, -0.5, 0.0, 0.5, 1.0):
            m = np.maximum(m, sp[np.clip((k + off * w).astype(int), 0, len(sp) - 1)])
        sc += m / np.sqrt(h)
    return sc


def refine(seg, f0, fs=FS, nh=5):
    """The comb grid is coarse and biased; place harmonics 1..nh precisely: f = mean of (peak_h / h) over the
    harmonics found within +-3 % of h * f0, weighted by their magnitude."""
    nfft = 1 << 17
    sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), nfft))
    fr = np.fft.rfftfreq(nfft, 1.0 / fs)
    num = den = 0.0
    for h in range(1, nh + 1):
        m = np.abs(fr - h * f0) < 0.03 * h * f0
        if not m.any():
            continue
        i = np.argmax(np.where(m, sp, 0))
        num += sp[i] * fr[i] / h
        den += sp[i]
    return num / den if den > 0 else f0


def f0_track(y, win=0.08, hop=0.01, fs=FS):
    """(times, f0, level dB, confidence) every hop s. The octave below wins when it has 72 % of the best score."""
    n, h = int(win * fs), int(hop * fs)
    t, f, lv, cf = [], [], [], []
    for i in range(0, max(1, len(y) - n), h):
        seg = y[i:i + n]
        rms = np.sqrt(np.mean(seg ** 2) + 1e-20)
        sc = comb_scores(seg)
        j = int(np.argmax(sc))
        if j - 96 >= 0 and sc[j - 96] >= 0.72 * sc[j]:
            j -= 96
        t.append((i + n / 2) / fs)
        f.append(refine(seg, _GRID[j], fs))
        lv.append(20 * np.log10(rms))
        cf.append(sc[j] / (sc.mean() + 1e-20))
    return np.array(t), np.array(f), np.array(lv), np.array(cf)


def env_db(y, ms=5.0, fs=FS):
    h = int(ms * 1e-3 * fs)
    n = 2 * h
    pad = np.concatenate([y, np.zeros(n)])
    e = np.array([np.sqrt(np.mean(pad[i:i + n] ** 2)) for i in range(0, len(y), h)])
    return 20 * np.log10(e + 1e-9)


def segment(y, fs=FS, floor_db=-40.0):
    """The notes a bass-only signal plays: [(t_on, t_off, midi, peak_db)]. Pitch frames (80 ms, centred) give the
    rounded midi; a run of equal midi is a note (a single odd frame is bridged); a rise of 6 dB in 40 ms of the
    envelope inside a run splits it (the same note plucked again). t_on is moved 30 ms earlier than the frame
    centre of the first frame (the frame needs ~40 ms of the note) and then refined to the envelope's rise."""
    t, f, lv, cf = f0_track(y, fs=fs)
    midi = np.round(hz_midi(f)).astype(int)
    on = lv > lv.max() + floor_db
    # bridge single odd frames
    for i in range(1, len(midi) - 1):
        if midi[i] != midi[i - 1] and midi[i - 1] == midi[i + 1] and on[i - 1] and on[i + 1]:
            midi[i] = midi[i - 1]
            on[i] = True
    e = env_db(sosfilt(butter(2, 250, fs=fs, output="sos"), y), 5.0, fs)          # 200 steps/s
    runs, i, N = [], 0, len(t)
    while i < N:
        if not on[i]:
            i += 1
            continue
        j = i
        while j + 1 < N and on[j + 1] and midi[j + 1] == midi[i]:
            j += 1
        if j - i >= 3:
            runs.append([t[i] - 0.03, t[j] + 0.03, int(midi[i])])
        i = j + 1
    out = []
    for a, b, m in runs:
        k0, k1 = max(0, int(a * 200)), min(int(b * 200), len(e) - 1)
        cuts, last = [a], a
        for k in range(k0 + 8, k1):
            if e[k] - e[k - 8] > 6.0 and k / 200.0 - last > 0.15:
                cuts.append(k / 200.0 - 0.04)
                last = k / 200.0
        cuts.append(b)
        for u, v in zip(cuts[:-1], cuts[1:]):
            # refine the onset: the envelope's first step 6 dB over the quiet before it, searched in [u-0.06, u+0.05]
            ks = range(max(1, int((u - 0.06) * 200)), min(len(e) - 1, int((u + 0.05) * 200)))
            ons = [k for k in ks if e[k] - e[max(0, k - 6)] > 6.0]
            uu = max(0.0, ons[0] / 200.0 - 0.01 if ons else u)
            if v <= uu:
                continue
            out.append((max(0.0, uu), v, m, float(np.max(e[min(int(uu * 200), len(e) - 1):max(int(v * 200) + 2, int(uu * 200) + 2)]))))
    return out


class Library:
    """Single real bass notes: notes[(midi, dyn)] = samples starting a little before the attack."""

    FILES = [("Bass.pizz.%s.sulE.E1B1.wav", 28), ("Bass.pizz.%s.sulA.A1B1.wav", 33),
             ("Bass.pizz.%s.sulE.C2B2.wav", 36), ("Bass.pizz.%s.sulD.D2B2.wav", 38)]

    def __init__(self, folder=STUDY + "/data/iowa-db"):
        self.notes = {}
        for tmpl, m0 in self.FILES:
            for dyn in ("pp", "mf", "ff"):
                p = os.path.join(folder, tmpl % dyn)
                if not os.path.exists(p):
                    continue
                y = read(p)
                for k, (a, b) in enumerate(self._spans(y)):
                    seg = y[a:b].copy()
                    if len(seg) < 12000:
                        continue
                    s = seg[1200:1200 + 28800]
                    f = refine(s, _GRID[int(np.argmax(comb_scores(s, nh=5)))])
                    m = int(round(hz_midi(f)))
                    if not (28 <= m <= 52):
                        continue
                    if (m, dyn) not in self.notes or len(seg) > len(self.notes[(m, dyn)]):
                        self.notes[(m, dyn)] = seg

    @staticmethod
    def _spans(y):
        h = 240
        e = np.array([np.sqrt(np.mean(y[i:i + h] ** 2)) for i in range(0, len(y) - h, h)])
        idx = []
        for i in range(60, len(e)):
            if e[i] > 5 * max(e[i - 60:i].min(), 1e-6) and e[i] > e.max() * 10 ** (-34 / 20) and e[i] > 2.5 * e[i - 4] and (not idx or i - idx[-1] > 160):
                idx.append(i)
        spans = []
        for q, i in enumerate(idx):
            a = max(0, (i - 4) * h)
            pk = np.abs(y[i * h:(i + 6) * h]).max()
            while a < i * h and np.abs(y[a]) < 0.03 * pk:
                a += 1
            a = max(0, a - 48)
            b = (idx[q + 1] - 4) * h if q + 1 < len(idx) else len(y)
            spans.append((a, b))
        return spans

    def get(self, midi, dyn):
        for d in (dyn, "mf", "ff", "pp"):
            if (midi, d) in self.notes:
                return self.notes[(midi, d)]
        for k in (12, -12, 24):                      # an octave away, resampled
            for d in (dyn, "mf"):
                s = self.notes.get((midi + k, d))
                if s is not None:
                    f = 2.0 ** (-k / 12.0)
                    return np.interp(np.arange(int(len(s) * f)) / f, np.arange(len(s)), s)
        return None


def assemble(lib, notes, total, dyns=None, gains_db=None, damp_ms=35.0, fs=FS):
    """notes = [(t_on, t_off, midi)] in order. Each real note starts at t_on and is damped (fade of damp_ms, ending
    at the end) where the next note starts, or at t_off for the last one. One note at a time."""
    y = np.zeros(int(total * fs))
    for i, nt in enumerate(notes):
        a, b, m = nt[0], nt[1], nt[2]
        end = notes[i + 1][0] + 0.005 if i + 1 < len(notes) else b
        end = min(max(end, a + 0.06), total)
        seg = lib.get(m, dyns[i] if dyns else "mf")
        if seg is None:
            continue
        n = int((end - a) * fs)
        s = seg[:n].copy()
        nf = min(int(damp_ms * 1e-3 * fs), len(s))
        s[-nf:] *= np.linspace(1, 0, nf) ** 2
        g = 10 ** ((gains_db[i] if gains_db is not None else 0.0) / 20)
        i0 = int(a * fs)
        j = min(len(y), i0 + len(s))
        y[i0:j] += s[:j - i0] * g
    return y


def comb_energy(y, t, f1, nh=6, width=0.035, win=0.05, fs=FS, lo=25.0, hi=450.0):
    """Share (0..1) of the energy in lo..hi Hz of the 50 ms frame centred at t that lies on the harmonics of f1."""
    n = int(win * fs)
    i = int(t * fs) - n // 2
    if i < 0 or i + n > len(y):
        return np.nan
    nfft = 1 << 15
    sp = np.abs(np.fft.rfft(y[i:i + n] * np.hanning(n), nfft)) ** 2
    fr = np.fft.rfftfreq(nfft, 1.0 / fs)
    band = (fr >= lo) & (fr <= hi)
    tot = sp[band].sum()
    if tot <= 1e-14:
        return np.nan
    on = np.zeros(len(fr), bool)
    for h in range(1, nh + 1):
        c = h * f1
        on |= np.abs(fr - c) < max(2.5 + 1.0 / win, width * c)
    return float(sp[band & on].sum() / tot)


def note_env(y, t, f1, nh=4, fs=FS, pre=0.06, post=0.45, rel=0.10, ms=10.0):
    """Envelope (linear RMS, 10 ms) of the first nh harmonics of f1 (band-passes of +-10 %), from t-pre to t+post:
    (time relative to t, envelope). The band-pass rings for about 2/(pi*bandwidth) s, the same for every signal."""
    from scipy.signal import butter, sosfilt
    a = max(0, int((t - pre - 0.15) * fs))
    b = min(len(y), int((t + post) * fs))
    seg = y[a:b]
    acc = np.zeros(len(seg))
    for h in range(1, nh + 1):
        c = h * f1
        sos = butter(2, [c * (1 - rel), c * (1 + rel)], btype="band", fs=fs, output="sos")
        acc += sosfilt(sos, seg) ** 2
    n = int(ms * 1e-3 * fs)
    k = np.ones(n) / n
    e = np.sqrt(np.convolve(acc, k, mode="same"))
    tt = (np.arange(len(seg)) + a) / fs - t
    m = (tt >= -pre) & (tt <= post)
    return tt[m], e[m]


def t50(y, t, f1, fs=FS):
    """ms from the stroke to the point where the note's own harmonics (1-3) have risen half-way (in amplitude) from
    what they were just before the stroke to the peak in the next 250 ms. nan if the peak is not 6 dB over the
    start (the note was already sounding, e.g. a repeat that the old ring hides)."""
    tt, e = note_env(y, t, f1, fs=fs)
    s0 = e[(tt >= -0.03) & (tt <= 0.0)].min() if ((tt >= -0.03) & (tt <= 0.0)).any() else e[0]
    m = (tt >= 0.0) & (tt <= 0.25)
    pk = e[m].max()
    if pk < 2.0 * s0 or pk < 1e-5:
        return np.nan
    k = np.argmax((e >= s0 + 0.5 * (pk - s0)) & (tt >= -0.02))
    return float(tt[k] * 1000)


def rise_to_pitch(y, t0, f1, t_end, step=0.004, fs=FS, thr=0.5):
    """Seconds from t0 until the 50 ms frame ENDING there (a) holds `thr` of its energy (25-450 Hz) on the harmonics of
    f1, for the next 20 ms too, and (b) is within 12 dB of the note's loudest frame in the first 300 ms. A frame is
    50 ms wide: the value is biased the same way for every signal, so compare signals with it; it is not a stopwatch."""
    ts = np.arange(t0, min(t_end, t0 + 0.5), step)           # ts = the END of the 50 ms frame: only what has already sounded
    s = np.array([comb_energy(y, t - 0.025, f1, fs=fs) for t in ts])
    lv = np.array([level_db(y, t - 0.05, t, fs=fs) for t in ts])
    ok = (ts - t0 <= 0.3)
    top = np.nanmax(lv[ok]) if ok.any() else 0
    good = (s > thr) & (lv > top - 12)
    for k in range(len(ts)):
        if good[k] and np.all(good[k:k + 5]):
            return float(ts[k] - t0)
    return np.nan


def partial_levels(y, f1, t0, t1, nh=8, fs=FS):
    seg = y[int(t0 * fs):int(t1 * fs)]
    nfft = 1 << 17
    w = np.hanning(len(seg))
    sp = np.abs(np.fft.rfft(seg * w, nfft)) * 2 / w.sum()
    fr = np.fft.rfftfreq(nfft, 1.0 / fs)
    out = []
    for h in range(1, nh + 1):
        m = np.abs(fr - h * f1) < max(3.0, 0.03 * h * f1)
        out.append(20 * np.log10(sp[m].max() + 1e-12))
    return np.array(out)


def partial_slope(y, f1, t0, t1, h, fs=FS, win=0.08, hop=0.02):
    """dB/s of partial h over [t0, t1] (line fitted to 80 ms frames); nan if under 4 frames or under -75 dBFS."""
    ts, ls = [], []
    t = t0
    while t + win <= t1:
        ts.append(t)
        ls.append(partial_levels(y, f1, t, t + win, nh=h, fs=fs)[-1])
        t += hop
    if len(ts) < 4 or max(ls) < -75:
        return np.nan
    return float(np.polyfit(ts, ls, 1)[0])


def band_ratio(y, t0, t1, lo, hi, ref_lo=25.0, ref_hi=450.0, fs=FS):
    seg = y[int(t0 * fs):int(t1 * fs)]
    if len(seg) < 64:
        return np.nan
    sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 1 << 16)) ** 2
    fr = np.fft.rfftfreq(1 << 16, 1.0 / fs)
    a = sp[(fr >= lo) & (fr < hi)].sum()
    b = sp[(fr >= ref_lo) & (fr < ref_hi)].sum()
    return float(10 * np.log10((a + 1e-14) / (b + 1e-14)))


def level_db(y, t0, t1, lo=25.0, hi=450.0, fs=FS):
    seg = y[max(0, int(t0 * fs)):int(t1 * fs)]
    if len(seg) < 16:
        return np.nan
    b = sosfilt(butter(2, [lo, hi], btype="band", fs=fs, output="sos"), seg)
    return float(10 * np.log10(np.mean(b ** 2) + 1e-14))


def normalise(y, rms_db=-21.0):
    return y * 10 ** (rms_db / 20) / np.sqrt(np.mean(y ** 2) + 1e-20)


class ElectricLibrary:
    """FreePats Yamaha RBX single notes (CC0): kind 'finger' or 'pick'. One sample per pitch E1..D#2 (pick also E2); a
    pitch outside is made by resampling the nearest one (the decay then changes with it: it is only for the few
    notes a semitone or two over the set)."""

    NAMES = ["E", "F", "Fs", "G", "Gs", "A", "As", "B", "C", "Cs", "D", "Ds", "E2"]

    def __init__(self, kind="finger", folder=STUDY + "/data/freepats-bass/wav48"):
        self.notes = {}
        for k, n in enumerate(self.NAMES):
            p = os.path.join(folder, "%s_%s.wav" % (kind, n))
            if not os.path.exists(p):
                continue
            y = read(p)
            pk = np.abs(y[:24000]).max()
            a = int(np.argmax(np.abs(y) > 0.04 * pk))
            self.notes[28 + k] = y[max(0, a - 48):].copy()

    def get(self, midi, dyn=None):
        if midi in self.notes:
            return self.notes[midi]
        m0 = min(self.notes, key=lambda q: abs(q - midi))
        f = 2.0 ** ((m0 - midi) / 12.0)                 # longer if lower
        s = self.notes[m0]
        return np.interp(np.arange(int(len(s) * f)) / f, np.arange(len(s)), s)


def inst_freq(y, t, f1, h=2, fs=FS, rel=0.12, pre=0.03, post=0.45, smooth_ms=6.0):
    """Instantaneous frequency (Hz, divided by h so it is the note's fundamental) of the band around harmonic h of f1
    (+-12 %), from the analytic signal, smoothed 6 ms, from t-pre to t+post: (time rel. to t, f, band amplitude)."""
    from scipy.signal import butter, sosfilt, hilbert
    a = max(0, int((t - pre - 0.2) * fs))
    b = min(len(y), int((t + post + 0.05) * fs))
    seg = y[a:b]
    c = h * f1
    sos = butter(2, [c * (1 - rel), c * (1 + rel)], btype="band", fs=fs, output="sos")
    z = hilbert(sosfilt(sos, seg))
    ph = np.unwrap(np.angle(z))
    n = int(smooth_ms * 1e-3 * fs)
    dph = np.gradient(ph) * fs / (2 * np.pi)
    f = np.convolve(dph, np.ones(n) / n, mode="same") / h
    amp = np.abs(z)
    tt = (np.arange(len(seg)) + a) / fs - t
    m = (tt >= -pre) & (tt <= post)
    return tt[m], f[m], amp[m]


def pitch_start(y, t, f1, h=2, fs=FS):
    """(settled cents re f1, ms until within 30 cents of its own settled pitch and staying there 25 ms, worst deviation
    in cents from the settled pitch in the first 80 ms after that moment's... i.e. wobble before settling).
    Settled pitch = median instantaneous frequency in 150-300 ms after the stroke, where the band holds energy.
    Frames where the band amplitude is under 25 % of its peak are ignored (nothing to measure)."""
    tt, f, amp = inst_freq(y, t, f1, h, fs)
    m = (tt >= 0.15) & (tt <= 0.30)
    if not m.any() or amp[m].max() < 1e-5:
        return np.nan, np.nan, np.nan
    fs_ = np.median(f[m])
    cents = 1200 * np.log2(np.maximum(f, 1.0) / fs_)
    valid = amp > 0.25 * amp[(tt >= 0) & (tt <= 0.3)].max()
    ok = valid & (np.abs(cents) < 30)
    step = int(0.025 * fs)
    k_ok = None
    for k in range(len(tt) - step):
        if tt[k] >= 0 and ok[k:k + step].all():
            k_ok = k
            break
    ms = float(tt[k_ok] * 1000) if k_ok is not None else np.nan
    pre = valid & (tt >= 0) & (tt < (tt[k_ok] if k_ok is not None else 0.3))
    worst = float(np.max(np.abs(cents[pre]))) if pre.any() else 0.0
    return float(1200 * np.log2(fs_ / f1)), ms, worst
