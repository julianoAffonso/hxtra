"""
Polyphonic "guitar to bass" effect -- offline prototype, version 2.
(Version 1, the plain sub-octave, is kept as suboct_v1.py for comparison.)

numpy/scipy only. Everything is causal and built from parts that are cheap on
a small DSP (complex one-pole filters, biquads, envelope followers, one
rational waveshaper per band, one polynomial nonlinearity). No FFT, no
lookahead.

What changed from v1, and why (numbers in METRICS.txt and LISTEN.md):
  * v1 emitted ONE sinusoid per band at half the band's frequency: a sum of
    sines at 36-125 Hz, a sub by construction. v2 emits, per band and BEFORE
    the sum, a harmonic series of the half-frequency note (the bass timbre),
    brightest at the pluck and darker as the note rings. Three voicings.
  * a pluck transient taken from the dry onset.
  * tracking: the phase lock may turn a voice over only in its onset (v1 did
    it in the middle of notes: a drop-out); a silent band takes the sign of
    its sounding neighbour (v1: half of the hand-overs between bands turned
    the voice over); 3 dB of hysteresis in the peak select (v1: 1 dB).
  * a reconstruction filter after the upsampler (the harmonics reach 2.6 kHz;
    linear interpolation alone would image them), a comp that reads the sum
    of the band envelopes instead of rectifying the audio.

Signal flow (cost per stage in brackets; "bq" = real biquad, "c1p" = complex
one-pole = 4 mul + 2 add + 2 state words; D = decimation factor, default 8,
so everything marked @fs/D runs once every D input samples; K = bands):

  in --+--------------------------------------------- dry level ----------+
       |                                                                  |
       +-> pluck band-pass; detector: one-pole  [1 bq + 1 one-pole +      |
       |   high-pass 2 kHz + peak follower       1 follower @fs]          |
       |   one-shot on its rising edge,         [1 follower, 2 one-poles, |
       |   decaying gain                         2 compares @fs/D]        |
       |   gain * band-passed dry ------------------------------+         |
       |                                                        |         |
       +-> Range low-pass, 4th order            [2 bq @fs]      |         |
           (also the anti-alias filter for the decimator)       |         |
        -> decimate by D, DC blocker            [1 one-pole @fs/D]        |
        -> input gate detector (Threshold)      [1 follower @fs/D]        |
        -> complex band-pass bank, K bands      [K * N c1p @fs/D]         |
           each band gives I/Q directly                         |         |
        -> per band: magnitude A, octave-down by phase halving  |         |
              c = cos(phi/2) = s * sqrt((1 + I/A) / 2)          |         |
           s flips each time the phase wraps (I < 0 and Q changes sign)   |
           [per band: 2 rsqrt, 1 sign bit;  +1 rsqrt, +1 bit for Oct -2]  |
        -> per band: sign coupling with the neighbour band      |         |
           [per band: 1 mul, 1 one-pole, 3 compares]            |         |
        -> per band: phase lock to the dry (sign choice, in the onset)    |
           [per band: 1 mul, 2 one-poles, 3 compares, 2 states + 1 bit]   |
        -> per band: onset detector -> brightness b, body envelope        |
           [per band: 3 one-poles, 2 compares]                  |         |
        -> per band: peak select / Lowest-note mask, smoothed weight      |
           [per band: 2 mul, 3 compares, 1 one-pole]            |         |
        -> per band: the voicing = harmonics of the halved note |         |
              T2 = 2c^2 - 1, T3 = c (2 T2 - 1), T4 = 2 T2^2 - 1           |
              (= cos of 2, 3, 4 times phi/2; T2 is also I/A)              |
              tail = sum_k>=1 (+-a)^k cos(k phi/2)                        |
                   = (a c -+ a^2) / (1 -+ 2 a c + a^2)     closed form    |
              u = h1 c + h2 T2 + h3 T3 + h4 T4 + g * tail                 |
           h1..h4, g and a move from a dark to a bright set with b.       |
           u is a function of c alone, so it is continuous wherever c is  |
           (phase wraps, the sign flips at c = 0), and it is made per     |
           band before the sum: the notes of a chord do not intermodulate.|
           [per band: 14 mul, 8 add, 6 mul-add, 1 div]          |         |
        -> per band: envelope = Attack softening + Sustain + body         |
           [per band: 1 one-pole + 1 max/min, 3 mul, 2 state words]       |
        -> sum bands (Oct -1 level, Oct -2 level)               |         |
        -> Comp: gain from the sum of the band envelopes        |         |
           [1 follower, 1 div, 2 sqrt @fs/D]                    |         |
        -> linear-interpolating upsampler       [1 state]       |         |
        -> reconstruction low-pass, elliptic 2.6 kHz  [2 bq @fs]|         |
        -> Tone low-pass                        [1 bq @fs]      |         |
        -> + pluck transient  <---------------------------------+         |
        -> Preamp voice + Drive                 [3 bq + cubic + DC block] |
        -> voicing EQ                           [2 bq]                    |
        -> Amp curve                            [4 bq]                    |
        -> Cab                                  [4 bq]                    |
        -> polarity, sub level -------------------------------------------+-> out

Where the harmonics are made: at fs/D (6 kHz), inside the per-band loop. The
explicit ones (up to the 4th) stay under 500 Hz at Range 250 (1 kHz at Range
500). The tail falls as exp(-f / f_tail) with f_tail <= 700 Hz, so what lies
above the 3 kHz Nyquist of the decimated rate, and folds back, starts at
-37 dB of the tail gain and only while the note is at its brightest (measured
in measure.py, "aliasing and images"). Making them after the upsampler
instead would run the per-band waveshaper at fs, 8 times the cost, to gain
content above 2.6 kHz that a bass cabinet does not pass.

Alternatives that were measured and left out (LISTEN.md, "Tried"):
  a wider bank that halves the guitar's own partials up to 1 kHz; harmonics
  from a nonlinearity on the sum (v1); a second "fresh" voice per band; a
  last-note priority; turning down bands that look like a partial of a lower
  note.

Cost: `cost_model()` at the end of this file counts all of the above per mode
and voicing and turns it into an estimate of the unit's DSP load.
"""

import numpy as np
from scipy.signal import lfilter, butter, sosfilt, ellip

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
RECON_HZ = 2600.0    # reconstruction low-pass after the upsampler
ONSET_RATIO = 1.4    # a band is "in its onset" while its level is over this times its 40 ms average
STRONG_RATIO = 1.8   # ... and "newly plucked" over this (peak select)
FRESH_BONUS = 1.0    # weight of the gained level in the peak select during an onset
PLUCK_RATIO = 2.5     # ... and fires when its level is over this times its own 30 ms average
PLUCK_DETECT_HZ = 2000.0  # the pluck detector listens above this
LOCK_WINDOW_MS = 30.0  # the phase lock may turn a voice over until this long after its onset (time constant)
LOCK_THR = 0.10        # ... which it does when the correlation is under minus this times the input level
LOCK_CORR_MS = 15.0    # time constant of the phase lock's correlator (v1: 100 ms)
COMP_ATTACK_MS = 1.0 # the detector has no ripple, so it can be this fast (v1: 4 ms)
SEL_HYST_DB = 3.0    # hysteresis of the peak select

# Voicings. Harmonic k of the halved note has the weight
#     w_k = h[k] (k = 1..4, 0 above)  +  g * (+-a)^k,   a = exp(-f_note / f_tail)
# where every number moves from its "dark" to its "bright" value with the
# brightness b (1 at the pluck, falling with tau = bright_ms). `alt` makes the
# tail's signs alternate (+ - + -), which puts its pulse half a period away
# from the pulse of the explicit harmonics (lower crest factor).
#   body_ms / body_floor: the level itself falls after the pluck to
#       body_floor of the tracked level with tau = body_ms (1.0 = follows the guitar)
#   pluck_db / pluck_ms / pluck_hz: level, decay and band of the dry onset
#   eq: two biquads (kind, Hz, Q, dB)
VOICINGS = {
    "sine": dict(   # v1's voice: the fundamental alone
        h_dark=[1, 0, 0, 0], h_bright=[1, 0, 0, 0], g_dark=0.0, g_bright=0.0,
        f_dark=100.0, f_bright=100.0, alt=False, bright_ms=100.0,
        body_ms=100.0, body_floor=1.0, attack_ms=20.0, tone_hz=700.0,
        pluck_db=None, pluck_ms=8.0, pluck_hz=(500.0, 2000.0), eq=[], trim_db=0.0),
    "finger": dict(  # A: P-bass with the fingers. Round; strong 2nd and 3rd, little above 1.5 kHz
        h_dark=[1.0, 0.80, -0.60, -0.30], h_bright=[1.0, 0.95, -0.90, -0.60],
        g_dark=0.10, g_bright=0.38, f_dark=260.0, f_bright=520.0, alt=True, bright_ms=140.0,
        body_ms=100.0, body_floor=1.0, attack_ms=5.0, tone_hz=1800.0,
        pluck_db=-2.0, pluck_ms=7.0, pluck_hz=(350.0, 1400.0),
        eq=[("peak", 220.0, 0.8, 2.5), ("peak", 800.0, 1.0, 1.5)], trim_db=0.0),
    "pick": dict(    # B: J-bass with a pick. Brighter, growl; harmonics to 2.5 kHz
        h_dark=[1.0, 0.90, -0.80, -0.55], h_bright=[1.0, 1.00, -1.10, -1.00],
        g_dark=0.50, g_bright=1.10, f_dark=330.0, f_bright=700.0, alt=True, bright_ms=220.0,
        body_ms=100.0, body_floor=1.0, attack_ms=3.0, tone_hz=2600.0,
        pluck_db=3.0, pluck_ms=5.0, pluck_hz=(700.0, 2600.0),
        eq=[("peak", 140.0, 0.9, -2.0), ("peak", 1200.0, 0.9, 2.5)], trim_db=0.0),
    "upright": dict(  # C: upright, pizzicato. Dark, mostly fundamental and 2nd, the note dies quickly
        h_dark=[1.0, 0.50, -0.22, -0.08], h_bright=[1.0, 0.70, -0.40, -0.20],
        g_dark=0.04, g_bright=0.22, f_dark=170.0, f_bright=380.0, alt=True, bright_ms=70.0,
        body_ms=450.0, body_floor=0.30, attack_ms=10.0, tone_hz=1100.0,
        pluck_db=-10.0, pluck_ms=12.0, pluck_hz=(200.0, 800.0),
        eq=[("peak", 110.0, 0.8, 3.0), ("highshelf", 900.0, 0.7, -4.0)], trim_db=1.0),
}
DEFAULT_VOICING = "finger"
DEFAULT_SUB_DB = -2.0     # see LISTEN.md, "Level": set by the loudness in 100 Hz-2 kHz
SUB_DB_MAX = 12.0         # top of the Sub control


def db(x):
    return 10.0 ** (x / 20.0)


def harmonic_weights(voicing, f_note, b=0.0, kmax=None):
    """Weights w_k of the harmonics of a note at f_note Hz (the halved note)
    for brightness b in 0..1. For the documentation and the measures."""
    v = VOICINGS[voicing]
    if kmax is None:
        kmax = int(3000.0 / f_note)
    k = np.arange(1, kmax + 1)
    lerp = lambda d, br: d + b * (br - d)
    a = lerp(np.exp(-f_note / v["f_dark"]), np.exp(-f_note / v["f_bright"]))
    g = lerp(v["g_dark"], v["g_bright"])
    w = g * a ** k * (np.where(k % 2 == 1, 1.0, -1.0) if v["alt"] else 1.0)
    h = lerp(np.array(v["h_dark"], float), np.array(v["h_bright"], float))
    w[:4] += h[:len(w[:4])]
    return k, w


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
    elif kind == "bp":                      # constant 0 dB peak gain
        b = [al, 0.0, -al]
        a = [1 + al, -2 * cw, 1 - al]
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
    voicing=DEFAULT_VOICING,  # "finger" | "pick" | "upright" | "sine"
    range_hz=250.0,         # crossover: only content below this feeds the bass voice
    oct1_db=0.0,            # Octave -1 level (None = off)
    oct2_db=None,           # Octave -2 level (None = off); a plain sine
    tone_hz=None,           # low-pass on the bass voice (None = the voicing's own)
    comp=0.5,               # one-knob compressor amount 0..1
    attack_ms=None,         # attack softening time (None = the voicing's own)
    pluck=0.5,              # pluck transient 0..1 (0.5 = the voicing's own level, 1 = +6 dB)
    drive=0.15,             # preamp drive 0..1
    sustain=0.5,            # sustain amount 0..1
    threshold_db=-50.0,     # silent while the (bass-range) input is below this
    lowest_note=False,      # only the lowest sounding band gets the voice
    invert=False,           # polarity of the bass voice
    sub_db=DEFAULT_SUB_DB,
    dry_db=0.0,             # None = no dry
    # stage switches
    tone_on=True, comp_on=True, attack_on=True, pluck_on=True, preamp_on=True,
    sustain_on=True, amp_on=True, cab_on=True, gate_on=True, eq_on=True,
    # implementation knobs
    sign_couple=True,       # a silent band takes the sign of its sounding neighbour
    lock_at_onset=True,     # the phase lock may turn a voice over only in its onset
    peak_select=True,       # only bands that are local spectral maxima sound
    phase_lock=True,        # keep the voice in phase with the dry at shared frequencies
    decim=8,                # bank runs at fs/decim
    bright_force=None,      # for the measures: pin the brightness (0..1)
    return_taps=False,
):
    x = np.asarray(x, dtype=np.float64)
    fs_d = fs / decim
    taps = {}
    vc = VOICINGS[voicing]
    if tone_hz is None:
        tone_hz = vc["tone_hz"]
    if attack_ms is None:
        attack_ms = vc["attack_ms"]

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

    # ---- voicing constants (per band) --------------------------------------
    f_note = centres / 2.0
    a_dk = np.exp(-f_note / vc["f_dark"])
    da = np.exp(-f_note / vc["f_bright"]) - a_dk
    hd = np.array(vc["h_dark"], float)
    dh = np.array(vc["h_bright"], float) - hd
    gd, dg = vc["g_dark"], vc["g_bright"] - vc["g_dark"]
    sgn = -1.0 if vc["alt"] else 1.0
    plain_sine = voicing == "sine"
    c_bup = 1.0 - np.exp(-1.0 / (0.002 * fs_d))                 # brightness: 2 ms up
    c_bdn = 1.0 - np.exp(-1.0 / (vc["bright_ms"] * 1e-3 * fs_d))
    c_body = 1.0 - np.exp(-1.0 / (vc["body_ms"] * 1e-3 * fs_d))
    body_floor = vc["body_floor"]
    c_slow = 1.0 - np.exp(-1.0 / (0.040 * fs_d))                # onset detector's slow follower

    # ---- gate detector (Threshold) -----------------------------------------
    thr = db(threshold_db)

    # ---- pluck detector: the dry above 2 kHz (one-pole high-pass), where a
    # ringing string has little left and a new pluck stands out; a one-shot
    # on its rising edge. The pluck that is heard is the dry in the voicing's
    # own band.
    lo, hi = vc["pluck_hz"]
    fc = np.sqrt(lo * hi)
    xp = _chain(x, [_bq("bp", fc, fs, fc / (hi - lo))])
    rh = np.exp(-2 * np.pi * PLUCK_DETECT_HZ / fs)
    xh = lfilter([(1 + rh) / 2, -(1 + rh) / 2], [1.0, -rh], x)
    pk = _peak_follow(np.abs(xh), np.exp(-1.0 / (0.008 * fs)))[::decim][:nd]
    c_ps = 1.0 - np.exp(-1.0 / (0.030 * fs_d))
    dec = np.exp(-1.0 / (vc["pluck_ms"] * 1e-3 * fs_d))
    ps, pe, was, sm, last_ev = 0.0, 0.0, False, 0.0, -10 ** 9
    n_hold = int(0.040 * fs_d)            # no second pluck within 40 ms
    pg = np.empty(nd)                     # the pluck's gain
    pev = np.zeros(nd, dtype=bool)        # pluck events
    for n in range(nd):
        hit = pk[n] > PLUCK_RATIO * ps + thr * 0.05
        ps += c_ps * (pk[n] - ps)
        pev[n] = hit and not was and n - last_ev > n_hold
        if pev[n]:
            last_ev = n
        pe = 1.0 if pev[n] else pe * dec
        was = hit
        sm += 0.5 * (pe - sm)                               # 0.3 ms smoothing: no step
        pg[n] = sm
    taps["pluck_events"] = np.nonzero(pev)[0] * decim / fs
    g_rel = np.exp(-1.0 / (0.030 * fs_d))
    # ---- attack softening: one-pole smoothing of each band envelope --------
    if attack_on and attack_ms > 0:
        ca = 1.0 - np.exp(-1.0 / (attack_ms * 1e-3 * fs_d))
        e1 = lfilter([ca], [1.0, -(1.0 - ca)], amp, axis=1)
    else:
        e1 = amp
    # ---- per-sample band logic ---------------------------------------------
    if sustain_on and sustain > 0:
        s_rel = np.exp(-1.0 / ((0.3 + 4.0 * sustain) * fs_d))
        s_cap = db(6.0 + 14.0 * sustain)
    else:
        s_rel, s_cap = 0.0, 1.0
    cw_up = 1.0 - np.exp(-1.0 / (0.0015 * fs_d))      # band weight: 1.5 ms up,
    cw_dn = 1.0 - np.exp(-1.0 / (0.008 * fs_d))       # 8 ms down
    hyst = db(SEL_HYST_DB)
    low_rel = db(-26.0)
    env = np.zeros(k)
    w = np.zeros(k)
    slow = np.zeros(k)
    bright = np.zeros(k)
    body = np.zeros(k)
    sel = np.ones(k, dtype=bool)
    pad = np.zeros(k + 2)
    s1neg = np.zeros(k, dtype=bool)       # sign bit of cos(phi/2)
    s2neg = np.zeros(k, dtype=bool)       # sign bit of cos(phi/4)
    sh_prev = np.zeros(k, dtype=bool)
    pending = np.zeros(k, dtype=bool)     # phase lock: skip the next toggle
    corr = np.zeros(k)
    xc = np.zeros(k - 1)                  # correlation of neighbouring bands' cos(phi/2)
    c_xc = 1.0 - np.exp(-1.0 / (0.010 * fs_d))
    cc = 1.0 - np.exp(-1.0 / (LOCK_CORR_MS * 1e-3 * fs_d))
    lockwin = np.zeros(k)                 # 1 in a band's onset, then falling
    r_lw = np.exp(-1.0 / (LOCK_WINDOW_MS * 1e-3 * fs_d))
    lockable = centres >= 2.0 * BANK_F_LO * 0.97   # halved output lands in the dry's range
    xref = x[::decim][:nd]                # unfiltered dry, for the phase lock
    genv, gopen = 0.0, False
    flips = []                            # (time, band) of the phase-lock flips, for the measures
    taps["lock_flips"] = flips
    axd = np.abs(xd)
    out_env = np.empty((k, nd))
    bright_t = np.empty((k, nd))
    sub_d = np.empty(nd)
    lev_d = np.empty(nd)
    ampt = np.ascontiguousarray(amp.T)
    e1t = np.ascontiguousarray(e1.T)
    evt = np.ascontiguousarray(ev.T)
    c1t = np.ascontiguousarray(c1abs.T)
    qpt = np.ascontiguousarray(qpos.T)
    for n in range(nd):
        a = e1t[n]
        ai = ampt[n]
        # gate with hysteresis (6 dB)
        v = axd[n]
        genv = v if v > genv else genv * g_rel
        if gate_on:
            gopen = genv > (thr * 0.5 if gopen else thr)
        else:
            gopen = True
        # sign bits. A pending phase-lock flip is done by NOT toggling at the
        # next wrap (the output is at a zero there, so there is no step).
        evn = evt[n]
        skip = evn & pending
        if skip.any():
            flips.append((n * decim / fs, int(np.argmax(skip))))
        s1neg ^= evn & ~pending
        pending &= ~evn
        c1 = np.where(s1neg, -c1t[n], c1t[n])
        if sign_couple:
            # A note that sits between two bands is handed from one to the other
            # by the peak select. Each band has its own sign bit, so half of
            # those hand-overs would turn the voice over (a drop-out). A silent
            # band next to a sounding one therefore takes the sign that agrees
            # with it: correlate the two cos(phi/2), flip the silent one if < 0.
            xc += c_xc * (c1[:-1] * c1[1:] - xc)
            quiet = w < 0.05
            loud = w > 0.5
            fl = np.zeros(k, dtype=bool)
            fl[:-1] = quiet[:-1] & loud[1:] & (xc < -0.02)        # follow the band above
            fl[1:] |= quiet[1:] & loud[:-1] & (xc < -0.02) & ~fl[1:]   # ... or the one below
            if fl.any():
                s1neg ^= fl
                c1 = np.where(fl, -c1, c1)
                xc[fl[:-1]] *= -1.0
                xc[fl[1:]] *= -1.0
        # ---- onset detector: the band level against its own 40 ms average ----
        rise = ai - slow
        onset = rise > (ONSET_RATIO - 1.0) * slow + thr * 0.25
        strong = rise > (STRONG_RATIO - 1.0) * slow + thr * 0.25
        slow += c_slow * (ai - slow)
        bright += np.where(onset, c_bup * (1.0 - bright), -c_bdn * bright)
        body += np.where(onset, c_bup * (1.0 - body), -c_body * body)
        if bright_force is not None:
            bright[:] = bright_force
        # ---- peak select: only local maxima sound. While a band is in its
        # onset, what is compared is the level it has gained, so a newly plucked
        # note wins over the leak of a ringing neighbour.
        if peak_select:
            lvl = np.where(strong, ai + FRESH_BONUS * rise, ai)
            ah = np.where(sel, lvl * hyst, lvl)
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
        # ---- the voicing: harmonics of the halved note ------------------------
        if plain_sine:
            unit = g1 * c1
        else:
            t2 = 2.0 * c1 * c1 - 1.0
            t3 = c1 * (2.0 * t2 - 1.0)
            t4 = 2.0 * t2 * t2 - 1.0
            aa = a_dk + da * bright
            ac = aa * c1
            tail = (ac - sgn * aa * aa) / (1.0 - 2.0 * sgn * ac + aa * aa)
            unit = g1 * ((hd[0] + dh[0] * bright) * c1 + (hd[1] + dh[1] * bright) * t2
                         + (hd[2] + dh[2] * bright) * t3 + (hd[3] + dh[3] * bright) * t4
                         + (gd + dg * bright) * tail)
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
            want = lockable & (corr < -LOCK_THR * genv)
            # ... but only in an onset (the band's own, or a pluck heard in the
            # dry): a voice turned over in the middle of a note is a drop-out
            lockwin = np.where(onset | pev[n], 1.0, lockwin * r_lw)
            pending |= (want & (lockwin > 0.2)) if lock_at_onset else want
        if s_rel > 0.0:
            env = np.minimum(np.maximum(a, env * s_rel), a * s_cap)
        else:
            env = a
        ew = env * w * (body_floor + (1.0 - body_floor) * body)
        out_env[:, n] = ew
        bright_t[:, n] = bright
        lev_d[n] = ew.sum()
        sub_d[n] = np.dot(ew, unit)
    taps["bank_env"] = out_env
    taps["bright"] = bright_t
    taps["centres"] = centres

    # ---- one-knob compressor (at the decimated rate) -----------------------
    # The detector is the sum of the band envelopes: no ripple, no rectifier.
    if comp_on and comp > 0:
        c_thr = db(-10.0 - 26.0 * comp)
        makeup = db((10.0 + 26.0 * comp) * 0.30)
        att = 1.0 - np.exp(-1.0 / (COMP_ATTACK_MS * 1e-3 * fs_d))
        rel = np.exp(-1.0 / (0.150 * fs_d))
        e = 0.0
        g = np.empty(nd)
        for n in range(nd):
            v = lev_d[n]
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
    # reconstruction: 4th-order elliptic low-pass (2 biquads)
    if not plain_sine:
        sub = sosfilt(ellip(4, 0.3, 50.0, RECON_HZ, fs=fs, output="sos"), sub)
    taps["sub_raw"] = sub.copy()

    # ---- Tone --------------------------------------------------------------
    if tone_on:
        sub = _chain(sub, [_bq("lp", tone_hz, fs, 0.7071)])

    # ---- Pluck: the dry onset, band-passed, under a short decaying gain ----
    if pluck_on and pluck > 0 and vc["pluck_db"] is not None:
        pgu = np.interp(np.arange(n_out), t_d, pg, left=0.0)
        click = db(vc["pluck_db"] + 12.0 * (pluck - 0.5)) * pgu * xp
        taps["pluck"] = click
        sub = sub + click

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

    # ---- voicing EQ --------------------------------------------------------
    if eq_on and vc["eq"]:
        sub = _chain(sub, [_bq(kind, f0, fs, q, gdb) for kind, f0, q, gdb in vc["eq"]])

    # ---- Amp curve ---------------------------------------------------------
    if amp_on:
        sub = _chain(sub, AMP_CURVE(fs))

    # ---- Cab ---------------------------------------------------------------
    if cab_on:
        sub = _chain(sub, CAB(fs))

    sub *= db(sub_db + vc["trim_db"]) * (-1.0 if invert else 1.0)
    taps["sub"] = sub
    y = sub.copy()
    if dry_db is not None:
        y += db(dry_db) * x
    if return_taps:
        return y, taps
    return y


def AMP_CURVE(fs=FS):
    return [_bq("hp", 35.0, fs, 0.7071), _bq("lowshelf", 90.0, fs, 0.7071, +3.0),
            _bq("peak", 500.0, fs, 0.7, -3.0), _bq("peak", 2000.0, fs, 0.8, +3.0)]


def CAB(fs=FS):
    return [_bq("hp", 60.0, fs, 1.0), _bq("peak", 2300.0, fs, 1.5, +3.0),
            _bq("lp", 3800.0, fs, 0.54), _bq("lp", 3800.0, fs, 1.31)]


def _peak_follow(a, rel):
    out = np.empty(len(a))
    e = 0.0
    for i in range(len(a)):
        v = a[i]
        e = v if v > e else e * rel
        out[i] = e
    return out


# Convenience: the bare shifter (v1's voice: one sine per voice), nothing after the bank.
BARE = dict(voicing="sine", tone_on=False, comp_on=False, attack_on=False, pluck_on=False,
            preamp_on=False, sustain_on=False, amp_on=False, cab_on=False, eq_on=False,
            dry_db=None, sub_db=0.0)


# --------------------------------------------------------------------------
# Cost model
# --------------------------------------------------------------------------
# Machine cycles per operation, for a hand-written SHARC kernel. A multiply, an
# add, a multiply-add and a compare/select are one instruction each.
CYC = dict(
    c1p=6,        # complex one-pole: 4 mul + 2 add
    bq=8.2,       # one biquad per sample, loop overhead included: this one is
                  # MEASURED on the unit (see cost_model)
    rsqrt=10,     # RSQRTS seed + 2 Newton steps
    div=10,       # RECIPS seed + 2 Newton steps
    onepole=2,
    op=1,
)
CYCLES_PER_SAMPLE = 450e6 / 48000.0     # the unit's 450 MHz core (docs/research/KIT_EP_DMA.md)
BLOCK_OVERHEAD_PCT = 1.05               # a block that does nothing (see cost_model)


def cost_model(tracking="fast", voicing=DEFAULT_VOICING, range_hz=250.0, decim=8,
               oct2=False, amp_on=True, cab_on=True, fs=FS):
    """Operation count per INPUT sample and an estimate of the unit's DSP load.

    Calibration, from the loads measured on the unit (tools/model_loads.csv,
    docs/research/features/real-costs.md): Simple EQ mono (3 biquads) 1.31 %,
    10 Band Graphic mono (10 biquads) 1.92 %. Two points give 0.087 % per
    biquad = 8.2 cycles of the 9375 a sample has, and 1.05 % for the block
    itself. Everything that is not a biquad is counted in instructions by hand
    and has never been run on the unit: read the result as +-50 % on that part.
    """
    c, h, zp, _ = design_bank(tracking, fs / decim, range_hz)
    k, n = zp.shape
    C = CYC
    synth = voicing != "sine"
    per_band = dict(
        bank=n * C["c1p"],
        halving=2 * C["rsqrt"] + 11 * C["op"],            # A, 1/A, I/A, sqrt, sign, wrap test
        sign_couple=1 * C["op"] + C["onepole"] + 3 * C["op"],
        phase_lock=1 * C["op"] + 2 * C["onepole"] + 3 * C["op"],
        onset_bright_body=3 * C["onepole"] + 2 * C["op"] + 4 * C["op"],
        peak_select=2 * C["op"] + 3 * C["op"] + C["onepole"] + 2 * C["op"],
        voicing=(14 + 8 + 6) * C["op"] + C["div"] if synth else 1 * C["op"],
        envelope=C["onepole"] + 2 * C["op"] + 3 * C["op"] + 2 * C["op"],
        oct2=(C["rsqrt"] + 6 * C["op"]) if oct2 else 0,
    )
    band_total = sum(per_band.values())
    decimated = dict(
        bands=k * band_total,
        dc_gate=C["onepole"] + 1 * C["op"] + 4 * C["op"],
        comp=3 * C["op"] + C["div"] + 2 * C["rsqrt"] + 2 * C["op"],
        pluck_env=3 * C["onepole"] + 3 * C["op"],
    )
    full_rate = dict(
        range_lp=2 * C["bq"],
        pluck=1 * C["bq"] + C["onepole"] + 3 * C["op"] + 2 * C["op"],
        upsample=3 * C["op"],
        recon=2 * C["bq"] if synth else 0,
        tone=1 * C["bq"],
        preamp=3 * C["bq"] + 8 * C["op"] + 3 * C["op"],
        voicing_eq=2 * C["bq"] if synth else 0,
        amp=4 * C["bq"] if amp_on else 0,
        cab=4 * C["bq"] if cab_on else 0,
        mix=4 * C["op"],
    )
    cyc = sum(decimated.values()) / decim + sum(full_rate.values())
    biquads = sum(v for kk, v in full_rate.items()) / C["bq"]
    return dict(bands=k, order=n, per_band=per_band, per_band_total=band_total,
                c1p_per_sample=k * n / decim,
                rsqrt_div_per_sample=k * ((3 if synth else 2) + (1 if oct2 else 0)) / decim + 3 / decim,
                biquads_per_sample=round(sum(full_rate[q] for q in ("range_lp", "recon", "tone", "voicing_eq", "amp", "cab")) / C["bq"]) + 4,
                cycles_decimated=sum(decimated.values()) / decim,
                cycles_full_rate=sum(full_rate.values()),
                cycles=cyc, pct_work=100.0 * cyc / CYCLES_PER_SAMPLE,
                pct=BLOCK_OVERHEAD_PCT + 100.0 * cyc / CYCLES_PER_SAMPLE,
                state_words=k * (2 * n + 14) + 60)
