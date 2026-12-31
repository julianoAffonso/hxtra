"""
Polyphonic sub-octave ("guitar to bass") effect -- offline prototype, VERSION 1.
Kept unchanged for comparison with suboct.py (version 2).

numpy/scipy only. Everything is causal and built from parts that are cheap on
a small DSP (complex one-pole filters, biquads, envelope followers, one
polynomial nonlinearity). No FFT, no lookahead.

Signal flow (cost per stage in brackets; "bq" = real biquad, "c1p" = complex
one-pole = 4 mul + 2 add + 2 state words; D = decimation factor, default 8,
so everything marked @fs/D runs once every D input samples):

  in --+--------------------------------------------- dry level ----------+
       |                                                                  |
       +-> Range low-pass, 4th order            [2 bq @fs]                |
           (also the anti-alias filter for the decimator)                 |
        -> decimate by D, DC blocker            [1 one-pole @fs/D]        |
        -> input gate detector (Threshold)      [1 follower @fs/D]        |
        -> complex band-pass bank, K bands      [K * N c1p @fs/D]         |
           each band gives I/Q directly                                   |
        -> per band: magnitude A, octave-down by phase halving            |
              cos(phi/2) = s * sqrt((1 + I/A) / 2)                        |
           s flips each time the phase wraps (I < 0 and Q changes sign)   |
           [per band: 2 rsqrt, 1 sign bit;  +1 rsqrt, +1 bit for Oct -2]  |
        -> per band: phase lock to the dry (sign choice)                  |
           [per band: 1 mul, 1 one-pole, 1 compare, 1 state + 1 bit]      |
        -> per band: peak select / Lowest-note mask, smoothed weight      |
           [per band: 2 compares, 1 one-pole]                             |
        -> per band: envelope shaping = Attack softening + Sustain        |
           [per band: 1 one-pole + 1 max/min, 2 state words]              |
        -> sum bands (Oct -1 level, Oct -2 level)                         |
        -> Comp (detector and gain at fs/D)     [1 follower, 1 div, 2 sqrt]
        -> linear-interpolating upsampler       [1 state]                 |
        -> Tone low-pass                        [1 bq @fs]                |
        -> Preamp voice + Drive                 [3 bq + cubic + DC block] |
        -> Amp curve                            [4 bq]                    |
        -> Cab                                  [4 bq]                    |
        -> polarity, sub level -------------------------------------------+-> out

Bank sizes with the default Range (250 Hz) / maximum Range (500 Hz):
  see MODES and `describe_bank()`.
"""

import numpy as np
from scipy.signal import lfilter, butter, sosfilt

FS = 48000

# Tracking modes. Both are polyphonic; they differ only in the filter bank.
#   bpo      bands per octave
#   order    complex one-poles per band (Butterworth pole placement)
#   cross    band spacing: adjacent bands cross at  cross * (their -3 dB half width)
#   min_half / max_half  limits of the half band spacing in Hz (constant-Q in between)
MODES = {
    "fast":    dict(bpo=3, order=2, cross=0.75, min_half=0.0, max_half=14.0),
    "precise": dict(bpo=4, order=3, cross=0.80, min_half=0.0, max_half=8.0),
}
BANK_F_LO = 72.0     # lowest band centre (just under D2, for drop-D)
RANGE_MAX = 500.0    # highest value of the Range control


def db(x):
    return 10.0 ** (x / 20.0)


# --------------------------------------------------------------------------
# Biquads (RBJ cookbook)
# --------------------------------------------------------------------------
def _bq(kind, f0, fs, q=0.7071, gain_db=0.0):
    a_ = 10.0 ** (gain_db / 40.0)
    w = 2 * np.pi * f0 / fs
    cw, sw = np.cos(w), np.sin(w)
    al = sw / (2 * q)
    if kind == "lp":
        b = [(1 - cw) / 2, 1 - cw, (1 - cw) / 2]
        a = [1 + al, -2 * cw, 1 - al]
    elif kind == "hp":
        b = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2]
        a = [1 + al, -2 * cw, 1 - al]
    elif kind == "peak":
        b = [1 + al * a_, -2 * cw, 1 - al * a_]
        a = [1 + al / a_, -2 * cw, 1 - al / a_]
    elif kind == "lowshelf":
        s = 2 * np.sqrt(a_) * al
        b = [a_ * ((a_ + 1) - (a_ - 1) * cw + s), 2 * a_ * ((a_ - 1) - (a_ + 1) * cw),
             a_ * ((a_ + 1) - (a_ - 1) * cw - s)]
        a = [(a_ + 1) + (a_ - 1) * cw + s, -2 * ((a_ - 1) + (a_ + 1) * cw),
             (a_ + 1) + (a_ - 1) * cw - s]
    elif kind == "highshelf":
        s = 2 * np.sqrt(a_) * al
        b = [a_ * ((a_ + 1) + (a_ - 1) * cw + s), -2 * a_ * ((a_ - 1) + (a_ + 1) * cw),
             a_ * ((a_ + 1) + (a_ - 1) * cw - s)]
        a = [(a_ + 1) - (a_ - 1) * cw + s, 2 * ((a_ - 1) - (a_ + 1) * cw),
             (a_ + 1) - (a_ - 1) * cw - s]
    else:
        raise ValueError(kind)
    b = np.array(b) / a[0]
    a = np.array(a) / a[0]
    return b, a


def _chain(x, biquads):
    for b, a in biquads:
        x = lfilter(b, a, x)
    return x


# --------------------------------------------------------------------------
# Filter bank
# --------------------------------------------------------------------------
def design_bank(tracking, fs_d, range_hz):
    """Return (centres, half_bw, poles[K, N], gains[K]) for the active bands."""
    cfg = MODES[tracking] if isinstance(tracking, str) else tracking
    n = cfg["order"]
    step = 2.0 ** (1.0 / (2 * cfg["bpo"])) - 1.0
    centres, halfs = [], []
    f = BANK_F_LO
    while f <= RANGE_MAX * 1.02:
        half = min(cfg["max_half"], max(cfg["min_half"], f * step))
        centres.append(f)
        halfs.append(half)
        f += 2 * half
    centres = np.array(centres)
    halfs = np.array(halfs)
    keep = centres <= range_hz * 1.03          # Range also switches bands off
    centres, halfs = centres[keep], halfs[keep]
    h = halfs / cfg["cross"]                   # -3 dB half width of each band
    # Butterworth low-pass prototype shifted up to the band centre: N complex
    # one-poles, so the band output is analytic (I + jQ) with no Hilbert stage.
    ang = np.pi / 2 + np.pi * (2 * np.arange(n) + 1) / (2 * n)
    p = 2 * np.pi * h[:, None] * np.exp(1j * ang)[None, :] + 2j * np.pi * centres[:, None]
    zp = np.exp(p / fs_d)
    z0 = np.exp(2j * np.pi * centres / fs_d)
    gains = np.abs(np.prod(1 - zp / z0[:, None], axis=1))   # unity gain at centre
    return centres, h, zp, gains


def describe_bank(tracking, range_hz=250.0, decim=8, fs=FS):
    c, h, zp, _ = design_bank(tracking, fs / decim, range_hz)
    n = zp.shape[1]
    return dict(bands=len(c), order=n, centres=c, half_bw=h,
                c1p_per_input_sample=len(c) * n / decim,
                state_words=len(c) * (2 * n + 6))


def _bank(xd, zp, gains):
    k, n = zp.shape
    out = np.empty((k, len(xd)), dtype=np.complex128)
    for i in range(k):
        y = xd.astype(np.complex128)
        for j in range(n):
            y = lfilter([1.0], [1.0, -zp[i, j]], y)
        out[i] = y * (2.0 * gains[i])     # x2: analytic signal of a real sine
    return out


# --------------------------------------------------------------------------
# The effect
# --------------------------------------------------------------------------
def suboct(
    x, fs=FS, *,
    tracking="fast",        # "fast" | "precise"
    range_hz=250.0,         # crossover: only content below this feeds the sub
    oct1_db=0.0,            # Octave -1 level (None = off)
    oct2_db=None,           # Octave -2 level (None = off)
    tone_hz=700.0,          # low-pass on the sub
    comp=0.5,               # one-knob compressor amount 0..1
    attack_ms=20.0,         # attack softening time
    drive=0.25,             # preamp drive 0..1
    sustain=0.5,            # sustain amount 0..1
    threshold_db=-50.0,     # sub is silent while the (bass-range) input is below this
    lowest_note=False,      # only the lowest sounding band gets the sub
    invert=False,           # polarity of the sub
    sub_db=-4.0,
    dry_db=0.0,             # None = no dry
    # stage switches
    tone_on=True, comp_on=True, attack_on=True, preamp_on=True, sustain_on=True,
    amp_on=True, cab_on=True, gate_on=True,
    # implementation knobs
    peak_select=True,       # only bands that are local spectral maxima sound
    phase_lock=True,        # keep the sub in phase with the dry at shared frequencies
    decim=8,                # bank runs at fs/decim
    return_taps=False,
):
    x = np.asarray(x, dtype=np.float64)
    fs_d = fs / decim
    taps = {}

    # ---- Range crossover (4th-order low-pass) + decimation -----------------
    sos = butter(4, range_hz, fs=fs, output="sos")
    xl = sosfilt(sos, x)
    xd = xl[::decim]
    # DC / rumble blocker, one-pole high-pass at 30 Hz
    r = np.exp(-2 * np.pi * 30.0 / fs_d)
    xd = lfilter([1.0, -1.0], [1.0, -r], xd)
    nd = len(xd)

    # ---- filter bank -> I/Q per band ---------------------------------------
    centres, h, zp, gains = design_bank(tracking, fs_d, range_hz)
    k = len(centres)
    z = _bank(xd, zp, gains)
    i_, q_ = z.real, z.imag
    amp = np.sqrt(i_ * i_ + q_ * q_) + 1e-12   # = amplitude of a sine in the band

    # ---- octave down by phase halving --------------------------------------
    # cos(phi/2) = s1 * sqrt((1 + cos phi)/2); s1 toggles when phi wraps at pi.
    # The sign bits are updated in the per-sample loop below.
    qpos = q_ >= 0
    ev = np.zeros((k, nd), dtype=bool)
    ev[:, 1:] = (i_[:, 1:] < 0) & (qpos[:, 1:] != qpos[:, :-1])
    c1abs = np.sqrt(np.maximum(0.0, 0.5 * (1.0 + i_ / amp)))
    g1 = db(oct1_db) if oct1_db is not None else 0.0
    g2 = db(oct2_db) if oct2_db is not None else 0.0

    # ---- gate detector (Threshold) -----------------------------------------
    thr = db(threshold_db)
    g_rel = np.exp(-1.0 / (0.030 * fs_d))
    # ---- attack softening: one-pole smoothing of each band envelope --------
    if attack_on and attack_ms > 0:
        ca = 1.0 - np.exp(-1.0 / (attack_ms * 1e-3 * fs_d))
        e1 = lfilter([ca], [1.0, -(1.0 - ca)], amp, axis=1)
    else:
        e1 = amp
    # ---- per-sample band logic (peak select, lowest note, sustain, gate) ---
    if sustain_on and sustain > 0:
        s_rel = np.exp(-1.0 / ((0.3 + 4.0 * sustain) * fs_d))
        s_cap = db(6.0 + 14.0 * sustain)
    else:
        s_rel, s_cap = 0.0, 1.0
    cw_up = 1.0 - np.exp(-1.0 / (0.0015 * fs_d))      # band weight: 1.5 ms up,
    cw_dn = 1.0 - np.exp(-1.0 / (0.008 * fs_d))       # 8 ms down
    hyst = db(1.0)
    low_rel = db(-26.0)
    env = np.zeros(k)
    w = np.zeros(k)
    sel = np.ones(k, dtype=bool)
    pad = np.zeros(k + 2)
    s1neg = np.zeros(k, dtype=bool)       # sign bit of cos(phi/2)
    s2neg = np.zeros(k, dtype=bool)       # sign bit of cos(phi/4)
    sh_prev = np.zeros(k, dtype=bool)
    pending = np.zeros(k, dtype=bool)     # phase lock: skip the next toggle
    corr = np.zeros(k)
    cc = 1.0 - np.exp(-1.0 / (0.100 * fs_d))
    lockable = centres >= 2.0 * BANK_F_LO * 0.97   # halved output lands in the dry's range
    xref = x[::decim][:nd]                # unfiltered dry, for the phase lock
    genv, gopen = 0.0, False
    axd = np.abs(xd)
    out_env = np.empty((k, nd))
    sub_d = np.empty(nd)
    e1t = np.ascontiguousarray(e1.T)
    evt = np.ascontiguousarray(ev.T)
    c1t = np.ascontiguousarray(c1abs.T)
    qpt = np.ascontiguousarray(qpos.T)
    for n in range(nd):
        a = e1t[n]
        # gate with hysteresis (6 dB)
        v = axd[n]
        genv = v if v > genv else genv * g_rel
        if gate_on:
            if gopen:
                gopen = genv > thr * 0.5
            else:
                gopen = genv > thr
        else:
            gopen = True
        # sign bits. A pending phase-lock flip is done by NOT toggling at the
        # next wrap (the output is at a zero there, so there is no step).
        evn = evt[n]
        skip = evn & pending
        s1neg ^= evn & ~pending
        pending &= ~evn
        c1 = np.where(s1neg, -c1t[n], c1t[n])
        unit = g1 * c1
        if g2 != 0.0:
            sh = qpt[n] ^ s1neg                       # sign of sin(phi/2)
            s2neg ^= (c1 < 0) & (sh != sh_prev) & ~skip
            sh_prev = sh
            c2 = np.sqrt(np.maximum(0.0, 0.5 * (1.0 + c1)))
            unit = unit + g2 * np.where(s2neg, -c2, c2)
        if phase_lock:
            # Keep each halved band in phase (within +-90 deg) with whatever the
            # dry signal has at the same frequency, so dry and sub never cancel
            # at random: correlate, and flip when clearly negative.
            corr[skip] *= -1.0
            corr += cc * (c1 * xref[n] - corr)
            pending |= lockable & (corr < -0.10 * genv)
        if peak_select:
            ah = np.where(sel, a * hyst, a)             # 1 dB hysteresis for the holder
            pad[1:-1] = ah
            sel = (ah >= pad[:-2]) & (ah > pad[2:])
        wt = sel.astype(np.float64)
        if lowest_note:
            cand = sel & (a > a.max() * low_rel)
            if cand.any():
                k0 = int(np.argmax(cand))
                wt[:k0] = 0.0
                wt[k0 + 2:] = 0.0
            else:
                wt[:] = 0.0
        if not gopen:
            wt[:] = 0.0
        w += np.where(wt > w, cw_up, cw_dn) * (wt - w)
        if s_rel > 0.0:
            env = np.minimum(np.maximum(a, env * s_rel), a * s_cap)
        else:
            env = a
        ew = env * w
        out_env[:, n] = ew
        sub_d[n] = np.dot(ew, unit)
    taps["bank_env"] = out_env
    taps["centres"] = centres

    # ---- one-knob compressor (at the decimated rate) -----------------------
    if comp_on and comp > 0:
        c_thr = db(-10.0 - 26.0 * comp)
        makeup = db((10.0 + 26.0 * comp) * 0.30)
        att = 1.0 - np.exp(-1.0 / (0.004 * fs_d))
        rel = np.exp(-1.0 / (0.150 * fs_d))
        e = 0.0
        g = np.empty(nd)
        asub = np.abs(sub_d)
        for n in range(nd):
            v = asub[n]
            e = e + att * (v - e) if v > e else e * rel
            g[n] = e
        # 4:1 above threshold: gain = (thr/env)^0.75 = sqrt(r) * sqrt(sqrt(r))
        ratio = c_thr / np.maximum(g, c_thr)
        gain = np.sqrt(ratio) * np.sqrt(np.sqrt(ratio))
        sub_d = sub_d * gain * makeup

    # ---- back to fs: linear interpolation (one decimated sample of delay) --
    n_out = len(x)
    t_d = (np.arange(nd) + 1) * decim
    sub = np.interp(np.arange(n_out), t_d, sub_d, left=0.0)
    taps["sub_raw"] = sub.copy()

    # ---- Tone --------------------------------------------------------------
    if tone_on:
        sub = _chain(sub, [_bq("lp", tone_hz, fs, 0.7071)])

    # ---- Preamp voice + Drive ----------------------------------------------
    if preamp_on:
        g = db(4.0 + 26.0 * drive)
        u = _chain(sub, [_bq("lowshelf", 120.0, fs, 0.7071, -6.0)])   # tighten lows into the clipper
        u = np.clip(g * u + 0.08, -1.0, 1.0)                         # small bias = even harmonics
        u = 1.5 * u - 0.5 * u ** 3                                   # cubic soft clip
        rdc = np.exp(-2 * np.pi * 20.0 / fs)
        u = lfilter([1.0, -1.0], [1.0, -rdc], u)                     # DC block
        u = _chain(u, [_bq("lowshelf", 120.0, fs, 0.7071, +6.0),
                       _bq("lp", 3000.0, fs, 0.6)])
        sub = u / (1.5 * g ** 0.35)                              # rough loudness compensation

    # ---- Amp curve ---------------------------------------------------------
    if amp_on:
        sub = _chain(sub, [_bq("hp", 35.0, fs, 0.7071),
                           _bq("lowshelf", 90.0, fs, 0.7071, +3.0),
                           _bq("peak", 500.0, fs, 0.7, -5.0),
                           _bq("peak", 2000.0, fs, 0.8, +3.0)])

    # ---- Cab ---------------------------------------------------------------
    if cab_on:
        sub = _chain(sub, [_bq("hp", 60.0, fs, 1.0),
                           _bq("peak", 2300.0, fs, 1.5, +3.0),
                           _bq("lp", 3800.0, fs, 0.54),
                           _bq("lp", 3800.0, fs, 1.31)])

    sub *= db(sub_db) * (-1.0 if invert else 1.0)
    taps["sub"] = sub
    y = sub.copy()
    if dry_db is not None:
        y += db(dry_db) * x
    if return_taps:
        return y, taps
    return y


# Convenience: the bare shifter, nothing after the bank.
BARE = dict(tone_on=False, comp_on=False, attack_on=False, preamp_on=False,
            sustain_on=False, amp_on=False, cab_on=False, dry_db=None, sub_db=0.0)
