"""Round 4: a causal transcriber for the monophonic voice (offline prototype). 
onsets(x)           stroke times from band-wise positive level jumps (against the recent maximum of each band)
pitch(x, t0, rule)  the guitar note (midi) that is NEW at the stroke, from the window after it against the window before it
"""
import numpy as np
FS = 48000
EDGES = np.array([80, 160, 320, 640, 1280, 2560, 5000.0])
STAY = 1.08
NOTES = np.arange(40, 65)                       # guitar E2 .. E4 (the bass sounds an octave below)

def onsets(x, thr_db=9.0, refr_ms=60.0, win=512, hop=48, margin_db=1.5, fs=FS):
    w = np.hanning(win); nb = len(EDGES) - 1
    fr = np.arange(0, len(x) - win, hop); k = (EDGES / fs * win).astype(int)
    L = np.empty((len(fr), nb))
    for i, a in enumerate(fr):
        S = np.abs(np.fft.rfft(x[a:a + win] * w)) ** 2
        for b in range(nb):
            L[i, b] = 10 * np.log10(S[k[b]:k[b + 1] + 1].sum() + 1e-12)
    n40, n6 = int(0.040 * fs / hop), int(0.006 * fs / hop)
    flux = np.zeros(len(fr))
    floor = L.max() - 70
    for i in range(n40 + 1, len(fr)):
        ref = L[i - n40:i - n6].max(axis=0)
        up = np.maximum(0.0, L[i] - np.maximum(ref, floor) - margin_db)
        flux[i] = up.sum()
    out = []; last = -1e9; armed = True
    for i in range(len(fr)):
        t = (fr[i] + win / 2) / fs
        if flux[i] > thr_db and t - last > refr_ms * 1e-3:
            # the peak of the flux inside the next 12 ms: the stroke is where it starts to rise
            out.append(t - 0.5 * win / fs * 0.5); last = t
    return np.array(out), flux, fr / fs

def _spec(x, a, b, nfft=16384, fs=FS):
    a = max(a, 0); seg = x[a:b]
    if len(seg) < 64:
        return np.zeros(nfft // 2 + 1)
    return np.abs(np.fft.rfft(seg * np.hanning(len(seg)), nfft))

def _score(S, f0, nh=6, tol=0.012, nfft=16384, fs=FS):
    sc = 0.0
    for h in range(1, nh + 1):
        lo, hi = int(f0 * h * (1 - tol) / fs * nfft), int(f0 * h * (1 + tol) / fs * nfft) + 1
        sc += S[lo:hi + 1].max() / np.sqrt(h)
    return sc

_LP = {}
def _nccf(xl, a, b, f, fs=FS):
    """normalised autocorrelation of xl[a:b] at the period of f and at twice it (fractional lags by interpolation)"""
    seg = xl[a:b]; out = 0.0
    for m in (1, 2):
        lag = m * fs / f; i = int(lag); fr = lag - i
        if len(seg) - i - 1 < 200:
            continue
        u = seg[:len(seg) - i - 1]; v = (1 - fr) * seg[i:len(seg) - 1] + fr * seg[i + 1:len(seg)]
        out += float(np.dot(u, v) / (np.sqrt(np.dot(u, u) * np.dot(v, v)) + 1e-12))
    return out


def pitch(x, t0, rule="flux", L=0.035, last=None, fs=FS, return_scores=False, skip=0.0):
    t0 = t0 + skip
    a, b = int((t0 - 0.002) * fs), int((t0 - 0.002 + L) * fs)
    SA = _spec(x, a, b); SB = _spec(x, int((t0 - 0.003 - L) * fs), int((t0 - 0.003) * fs))
    SB = SB * (SA.max() / (SA.max() + 1e-12))
    if rule.startswith("loud"):
        F = SA
    elif rule == "flux":
        F = np.maximum(0.0, SA - SB)
    elif rule == "soft":                      # what is new counts fully, what only rings counts a quarter
        F = np.maximum(SA - 0.5 * SB, 0.25 * SA)
    elif rule.startswith("soft2"):
        F = np.maximum(SA - 1.0 * SB, 0.35 * SA)
    else:
        F = np.maximum(SA - 0.5 * SB, 0.25 * SA)
    f = 440 * 2.0 ** ((NOTES - 69) / 12)
    sc = np.array([_score(F, ff) for ff in f])
    if rule.endswith("_ac"):
        from scipy.signal import butter, sosfilt
        a0, b0 = int((t0 - 0.002) * fs), int((t0 - 0.002 + L) * fs); w0 = max(0, a0 - 4000)
        xl = np.zeros(len(x)); xl[w0:b0] = sosfilt(butter(2, [70, 450], btype="band", fs=fs, output="sos"), x[w0:b0])
        ac = np.array([_nccf(xl, a0, b0, ff) for ff in f])
        sc = (sc / sc.max()) ** 1.0 * np.maximum(ac, 0.0) ** 1.0
    if return_scores:
        return sc
    j = int(np.argmax(sc))
    if rule.endswith("_stay") and last is not None:       # not clearly a new note: stay on the last one
        jl = int(np.argmin(np.abs(NOTES - last)))
        if sc[j] < STAY * sc[jl]:
            j = jl
    if rule in ("root", "flux_hold", "soft_hold"):
        # the lowest note whose score is close to the best (an octave error goes up, a chord's root goes down)
        near = np.nonzero(sc >= 0.9 * sc.max())[0]
        j = int(near[0])
        if rule == "flux_hold" and last is not None:
            jl = int(np.argmin(np.abs(NOTES - last)))
            if sc[j] < 1.25 * sc[jl] and sc.max() < 3 * np.median(sc):        # not sure: stay
                j = jl
    return int(NOTES[j])


def transcribe(x, rule="soft2", L=0.035, thr_db=5.0, skip=0.0, refr_ms=60.0, max_guitar_midi=54, fs=FS):
    """x = the guitar, mono. Returns notes [(t_start, f0_bass_hz, level, t_stroke, guitar_midi)] sorted by time.
    A note starts L after its stroke (that is when its pitch is known); a stroke whose note is above max_guitar_midi
    (a high-string stroke: no bass note) starts nothing and leaves the old note as it is."""
    o, _, _ = onsets(x, thr_db=thr_db, refr_ms=refr_ms)
    out = []
    last = None
    for i, t0 in enumerate(o):
        Lw = L if i + 1 >= len(o) else min(L, max(0.02, o[i + 1] - t0 - skip - 0.005))
        m = pitch(x, t0, rule, L=Lw, last=last, skip=skip)
        a, b = int((t0 + skip) * fs), int((t0 + skip + Lw) * fs)
        seg = x[a:b]
        lev = float(np.sqrt(np.mean(seg ** 2)) + 1e-9) if len(seg) else 1e-9
        if m > max_guitar_midi:
            continue
        last = m
        out.append((t0 + skip + Lw, 440 * 2.0 ** ((m - 12 - 69) / 12), lev, t0, m))
    ref = max([n[2] for n in out] + [1e-9])
    return [(n[0], n[1], (n[2] / ref) ** 0.7, n[3], n[4]) for n in out]


def _peaks(x, a, L, delta=0.004, nfft=16384, fs=FS):
    """spectral peaks of x[a:a+L] with sub-bin frequency from the phase advance against the same window delta later"""
    n = int(L * fs); d = int(delta * fs); w = np.hanning(n)
    seg1, seg2 = x[a:a + n], x[a + d:a + d + n]
    if len(seg2) < n or len(seg1) < n:
        return np.zeros(0), np.zeros(0), np.zeros(0), np.zeros(nfft // 2 + 1)
    X1 = np.fft.rfft(seg1 * w, nfft); X2 = np.fft.rfft(seg2 * w, nfft)
    m = np.abs(X1); k0, k1 = int(70 / fs * nfft), int(1500 / fs * nfft)
    mm = m[k0:k1]
    pk = np.nonzero((mm[1:-1] > mm[:-2]) & (mm[1:-1] >= mm[2:]) & (mm[1:-1] > 0.04 * m.max()))[0] + 1 + k0
    fb = pk * fs / nfft
    dphi = np.angle(X2[pk] * np.conj(X1[pk])) - 2 * np.pi * fb * d / fs
    dphi = (dphi + np.pi) % (2 * np.pi) - np.pi
    f = fb + dphi * fs / (2 * np.pi * d)
    return f, m[pk], pk, m


def pitch_pk(x, t0, L=0.035, skip=0.0, last=None, root_r=None, stay=0.0, nov_floor=0.35, tol_c=40.0, hexp=0.5, pen=0.5, nh=8, fs=FS, return_scores=False):
    """note decision from sub-bin partial frequencies (phase advance) and what is new in the window"""
    a = int((t0 + skip - 0.002) * fs)
    f, mg, pk, M = _peaks(x, a, L)
    ab = max(0, a - int(L * fs) - int(0.001 * fs))
    _, _, _, MB = _peaks(x, ab, L)
    sc = np.zeros(len(NOTES))
    if len(f) == 0:
        return int(last or 52) if not return_scores else sc
    nov = np.maximum(1.0 - MB[pk] / (mg + 1e-12), nov_floor)
    ref = mg.max(); floor = 0.10 * ref
    fr = 440 * 2.0 ** ((NOTES - 69) / 12)
    for j, f0 in enumerate(fr):
        s = 0.0
        for h in range(1, nh + 1):
            cents = 1200 * np.abs(np.log2(np.maximum(f, 1.0) / (h * f0)))
            ok = cents < 2.5 * tol_c
            wh = h ** hexp if h <= 6 else 6 ** hexp
            if ok.any():
                s += wh * float(np.max(mg[ok] * nov[ok] * np.exp(-(cents[ok] / tol_c) ** 2)) / ref)
            elif h <= 5 and M[int(h * f0 * 0.97 / fs * 16384):int(h * f0 * 1.03 / fs * 16384) + 1].max() < floor:
                s -= pen * wh
        sc[j] = s
    if return_scores:
        return sc
    j = int(np.argmax(sc))
    if root_r:
        j = int(np.nonzero(sc >= sc[j] - (1 - root_r) * abs(sc[j]))[0][0])      # the lowest note nearly as good: a chord's root
    if stay and last is not None:
        jl = int(np.argmin(np.abs(NOTES - last)))
        if j != jl and sc[j] < sc[jl] + stay * abs(sc[jl]):     # not clearly a new note: stay
            j = jl
    return int(NOTES[j])


def transcribe2(x, L1=0.035, L2=0.080, skip=0.015, root_r=0.75, stay=0.25, revise_ratio=1.2, thr_db=5.0, refr_ms=60.0,
                max_guitar_midi=54, compress=0.25, clip_db=3.0, fs=FS):
    """Staged decision. Early pitch from a window L1 (the note starts skip+L1 after the stroke detection), one revision from
    the window L2 (at skip+L2) only when its score for another note is revise_ratio times its score for the early note.
    A stroke whose note is above max_guitar_midi re-attacks the note that sounds. Level per stroke strongly compressed.
    Returns a list of dicts."""
    o, _, _ = onsets(x, thr_db=thr_db, refr_ms=refr_ms)
    out = []; last = None; lv_hist = []
    for i, t0 in enumerate(o):
        nxt = o[i + 1] if i + 1 < len(o) else t0 + 9
        l1 = min(L1, max(0.02, nxt - t0 - skip - 0.005))
        m1 = pitch_pk(x, t0, L=l1, skip=skip, last=last, hexp=0.0, root_r=root_r, stay=stay)
        seg = x[int((t0 + skip) * fs):int((t0 + skip + l1) * fs)]
        lev = 20 * np.log10(float(np.sqrt(np.mean(seg ** 2))) + 1e-9) if len(seg) else -90.0
        ref = np.mean(lv_hist[-8:]) if lv_hist else lev
        lv_hist.append(lev)
        ldb = float(np.clip(compress * (lev - ref), -clip_db, clip_db))
        reattack = False
        if m1 > max_guitar_midi:
            if last is None:
                continue
            m1 = last; reattack = True
        rec = dict(t_start=t0 + skip + l1, midi=m1, t_stroke=t0, level_db=ldb, reattack=reattack, t_rev=None, midi_rev=None, midi_early=m1)
        l2 = min(L2, nxt - t0 - skip - 0.005)
        if not reattack and l2 >= 0.055:
            sc2 = pitch_pk(x, t0, L=l2, skip=skip, hexp=0.0, return_scores=True)
            j2 = int(np.argmax(sc2)); j1 = int(np.argmin(np.abs(NOTES - m1)))
            if root_r:
                j2 = int(np.nonzero(sc2 >= sc2[j2] - (1 - root_r) * abs(sc2[j2]))[0][0])
            if j2 != j1 and sc2[j2] > revise_ratio * max(sc2[j1], 1e-6):
                rec["t_rev"] = t0 + skip + l2; rec["midi_rev"] = int(NOTES[j2]); rec["midi"] = int(NOTES[j2])
        last = rec["midi"]
        out.append(rec)
    return out
