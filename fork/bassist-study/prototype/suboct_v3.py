"""
Polyphonic "guitar to bass" effect -- offline prototype, version 3.
(suboct_v1.py and suboct_v2.py are the earlier versions, kept only so that
the comparisons in measure.py and the A/B takes can be rendered.)

numpy/scipy only. Everything is causal and built from parts that are cheap on
a small DSP (complex one-pole filters, biquads, envelope followers). No FFT,
no lookahead, no division or table in the voice.

What changed from v2, and why (numbers in METRICS.txt and LISTEN.md):
  * one tracking mode. The Fast bank is gone; the bank is v2's Precise.
  * the voice. v2's brighter voicings read as distortion: a closed-form tail
    put a pulse train's worth of high harmonics under every note, Drive was
    on by default and acted on the sum, and all harmonics kept one fixed
    balance. v3 has no tail and no Drive by default. A note is NH harmonics
    whose levels follow a spectral envelope in Hz (the same for every note,
    as a pickup or a body gives), a pickup comb, and a decay PER PARTIAL:
    harmonic k falls with the time constant tau/(k-1) to its own floor.
    Voices are parameter sets of this one structure.
  * the arrangement. A chord shifted down an octave is a close-voiced chord
    at 40-125 Hz: mud on any instrument. One band is the LEAD (what a bass
    player would play); the others are turned down by the Poly control.
  * Mix + Level instead of Sub + Dry.

Signal flow (cost per stage in brackets; "bq" = real biquad, "c1p" = complex
one-pole = 4 mul + 2 add + 2 state words; D = decimation factor, default 8,
so everything marked @fs/D runs once every D input samples; K = bands):

  in --+---------------------------------------------- Mix (dry side) ----+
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
        -> per band: peak select, smoothed weight               |         |
           [per band: 2 mul, 3 compares, 1 one-pole]            |         |
        -> lead: after each pluck, which band is the bass note  |         |
           [per band: 1 one-pole, 2 compares; per pluck: K compares]      |
        -> per band: the voice = NH harmonics of the halved note|         |
              T1 = c, T(k+1) = 2 c T(k) - T(k-1)     (= cos(k phi/2))     |
              u = sum_k (wd_k + wb_k b^(k-1)) T_k                         |
           wd, wb: per band constants from the Voice and Tone.            |
           u is a polynomial in c, so it is continuous wherever c is, and |
           it is made per band before the sum.                            |
           [per band: 3 (NH - 1) mul-add + NH mul]              |         |
        -> per band: envelope = Attack + Sustain + body + lead/Poly gain  |
           [per band: 2 one-poles + 1 max/min, 4 mul, 3 state words]      |
        -> sum bands (Oct -1 level, Oct -2 level)               |         |
        -> Comp: gain from the sum of the band envelopes        |         |
           [1 follower, 1 div, 2 sqrt @fs/D]                    |         |
        -> linear-interpolating upsampler       [1 state]       |         |
        -> reconstruction low-pass, elliptic 2.6 kHz  [2 bq @fs]|         |
        -> Tone low-pass                        [1 bq @fs]      |         |
        -> + pluck transient  <---------------------------------+         |
        -> Drive (off at 0: bypassed)           [3 bq + cubic + DC block] |
        -> voice EQ (body)                      [2 bq]                    |
        -> Amp curve                            [4 bq]                    |
        -> Cab                                  [4 bq]                    |
        -> polarity, Mix (bass side) -------------------------------------+-> Level -> out

Cost: `cost_model()` at the end of this file.
"""

import numpy as np
from scipy.signal import lfilter, butter, sosfilt, ellip

FS = 48000

# The filter bank (v2's "Precise").
#   bpo      bands per octave
#   order    complex one-poles per band (Butterworth pole placement)
#   cross    band spacing: adjacent bands cross at  cross * (their -3 dB half width)
#   min_half / max_half  limits of the half band spacing in Hz (constant-Q in between)
BANK = dict(bpo=4, order=3, cross=0.80, min_half=0.0, max_half=8.0)
BANK_F_LO = 72.0     # lowest band centre (just under D2, for drop-D)
RANGE_MAX = 500.0    # highest value of the Range control
RECON_HZ = 2600.0    # reconstruction low-pass after the upsampler
NH = 8               # harmonics per voice
HARM_SIGN = np.array([1, 1, -1, -1, 1, 1, -1, -1], float)   # spreads the peaks of the waveform
ONSET_RATIO = 1.4    # a band is "in its onset" while its level is over this times its 40 ms average
STRONG_RATIO = 1.8   # ... and "newly plucked" over this (peak select)
FRESH_BONUS = 1.0    # weight of the gained level in the peak select during an onset
PLUCK_RATIO = 2.5    # the pluck detector fires when its level is over this times its 30 ms average
PLUCK_DETECT_HZ = 2000.0  # ... and listens above this
LOCK_WINDOW_MS = 30.0  # the phase lock may turn a voice over until this long after its onset (time constant)
LOCK_THR = 0.10        # ... which it does when the correlation is under minus this times the input level
LOCK_CORR_MS = 15.0    # time constant of the phase lock's correlator
COMP_ATTACK_MS = 1.0
SEL_HYST_DB = 3.0    # hysteresis of the peak select
# lead
LEAD_DECIDE_MS = 45.0   # after a pluck, when the bands are sorted into plucked / still ringing
LEAD_BEFORE_MS = 80.0   # time constant of "the level before the pluck"
LEAD_GAIN = 1.3         # a band was plucked if its level is over this times its level before
LEAD_LINE_HZ = 175.0    # a single plucked note takes the lead from a lower ringing one only below this
LEAD_NEAR = 0.3         # a band can be the lead only if it is over this times the loudest band
LEAD_ALIVE = 0.10       # the lead is dropped when its band is under this times the loudest band
LEAD_RELEASE_MS = 30.0  # how fast a band that lost the lead is turned down
BASS_TRIM_DB = 5.0      # level of the bass voice at Mix 50 %: set so that a line is as loud as in v2

# Voices: parameter sets of ONE structure. Harmonic k (1..NH) of the bass note
# f has the weight
#     w_k = E(k f) * comb_k * (s^(k-1) + (1 - s^(k-1)) * b^(k-1))
#   E(f) = 1 / (1 + (f / env_hz)^2)     spectral envelope, the same for every note
#   comb_k = |sin(k pi comb)| / |sin(pi comb)|     pickup at `comb` of the string (None: no pickup)
#   s = sustain_k: what is left of each harmonic once the pluck is over
#   b: brightness, 1 at the pluck, falling with bright_ms; harmonic k follows
#      b^(k-1), i.e. it decays (k-1) times as fast: a decay per partial
#   bright_up_ms: how fast b rises at an onset (slow = the harmonics bloom)
#   body_ms / body_floor: the level itself falls after the pluck to body_floor
#      of the tracked level (1.0 = follows the guitar)
#   pluck_db / pluck_ms / pluck_hz: level, decay, band of the dry onset (None: no pluck)
#   eq: two biquads (kind, Hz, Q, dB)
VOICES = {
    "sine": dict(env_hz=1.0, comb=None, sustain_k=0.0, bright_ms=100.0, bright_up_ms=2.0,
                 body_ms=100.0, body_floor=1.0, attack_ms=20.0, tone_hz=700.0,
                 pluck_db=None, pluck_ms=8.0, pluck_hz=(500.0, 2000.0), eq=[], trim_db=-BASS_TRIM_DB, only_h1=True),
    "upright": dict(env_hz=130.0, comb=None, sustain_k=0.72, bright_ms=160.0, bright_up_ms=2.0,
                    body_ms=450.0, body_floor=0.30, attack_ms=10.0, tone_hz=1100.0,
                    pluck_db=-10.0, pluck_ms=12.0, pluck_hz=(200.0, 800.0),
                    eq=[("peak", 110.0, 0.8, 3.0), ("highshelf", 900.0, 0.7, -4.0)], trim_db=1.0),
    "finger": dict(env_hz=205.0, comb=0.16, sustain_k=0.80, bright_ms=260.0, bright_up_ms=2.0,
                   body_ms=100.0, body_floor=1.0, attack_ms=6.0, tone_hz=1600.0,
                   pluck_db=-6.0, pluck_ms=7.0, pluck_hz=(350.0, 1400.0),
                   eq=[("peak", 200.0, 0.8, 2.0), ("highshelf", 1500.0, 0.7, -3.0)], trim_db=-3.5),
    "fretless": dict(env_hz=195.0, comb=0.20, sustain_k=0.85, bright_ms=700.0, bright_up_ms=60.0,
                     body_ms=100.0, body_floor=1.0, attack_ms=25.0, tone_hz=1400.0,
                     pluck_db=None, pluck_ms=7.0, pluck_hz=(350.0, 1400.0),
                     eq=[("peak", 450.0, 1.2, 3.0), ("highshelf", 1500.0, 0.7, -3.0)], trim_db=-2.0),
    "thump": dict(env_hz=130.0, comb=None, sustain_k=0.45, bright_ms=70.0, bright_up_ms=2.0,
                  body_ms=170.0, body_floor=0.12, attack_ms=4.0, tone_hz=800.0,
                  pluck_db=-8.0, pluck_ms=10.0, pluck_hz=(150.0, 600.0),
                  eq=[("peak", 90.0, 0.9, 3.0), ("highshelf", 600.0, 0.7, -6.0)], trim_db=3.0),
    "pick": dict(env_hz=420.0, comb=0.09, sustain_k=0.72, bright_ms=220.0, bright_up_ms=2.0,
                 body_ms=100.0, body_floor=1.0, attack_ms=3.0, tone_hz=2400.0,
                 pluck_db=0.0, pluck_ms=5.0, pluck_hz=(700.0, 2600.0),
                 eq=[("peak", 140.0, 0.9, -2.0), ("peak", 1200.0, 0.9, 2.0)], trim_db=-2.0),
}
VOICE_LIST = ["upright", "finger", "fretless", "thump"]     # what the Voice control offers, in order
DEFAULT_VOICE = "upright"


def db(x):
    return 10.0 ** (x / 20.0)


def harmonic_weights(voice, f_note, tone=0.5):
    """(wd, wb): floor and pluck part of the weight of harmonics 1..NH of a
    note at f_note Hz; the weight at brightness b is wd_k + wb_k b^(k-1).
    Tone 0..1 moves the envelope corner from 0.6 to 1.6 times the voice's."""
    v = VOICES[voice]
    k = np.arange(1, NH + 1)
    f_note = np.atleast_1d(np.asarray(f_note, float))
    if v.get("only_h1"):
        w = np.zeros((NH, len(f_note)))
        w[0] = 1.0
        return w, np.zeros_like(w)
    fc = v["env_hz"] * 0.6 * (1.6 / 0.6) ** tone
    env = 1.0 / (1.0 + (k[:, None] * f_note[None, :] / fc) ** 2)
    env = env / env[0]
    if v["comb"] is not None:
        env = env * (np.abs(np.sin(k * np.pi * v["comb"])) / abs(np.sin(np.pi * v["comb"])))[:, None]
    s = v["sustain_k"] ** (k - 1.0)
    return env * s[:, None], env * (1.0 - s)[:, None]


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
def design_bank(fs_d, range_hz, cfg=None):
    """Return (centres, half_bw, poles[K, N], gains[K]) for the active bands."""
    cfg = cfg or BANK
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


def describe_bank(range_hz=250.0, decim=8, fs=FS, cfg=None):
    c, h, zp, _ = design_bank(fs / decim, range_hz, cfg)
    n = zp.shape[1]
    return dict(bands=len(c), order=n, centres=c, half_bw=h,
                c1p_per_input_sample=len(c) * n / decim,
                state_words=len(c) * (2 * n + 16))


def _bank(xd, zp, gains):
    k, n = zp.shape
    out = np.empty((k, len(xd)), dtype=np.complex128)
    for i in range(k):
        y = xd.astype(np.complex128)
        for j in range(n):
            y = lfilter([1.0], [1.0, -zp[i, j]], y)
        out[i] = y * (2.0 * gains[i])     # x2: analytic signal of a real sine
    return out


def mix_gains(mix):
    """Mix 0..1 -> (dry gain, bass gain). Each side is at full level over its
    half of the travel and fades over the other: 0 = guitar only, 0.5 = both at
    full level (v2's default balance), 1 = bass only at the level it has at 0.5."""
    return min(1.0, 2.0 * (1.0 - mix)), min(1.0, 2.0 * mix)


# --------------------------------------------------------------------------
# The effect
# --------------------------------------------------------------------------
def suboct(
    x, fs=FS, *,
    voice=DEFAULT_VOICE,    # one of VOICE_LIST ("sine" = one sinusoid per band, for the measures)
    tone=0.5,               # 0 dark .. 1 brighter: the corner of the voice's spectral envelope
    range_hz=250.0,         # crossover: only content below this feeds the bass voice
    poly=0.5,               # 0 = only the lead note sounds .. 1 = every note at full level
    oct1_db=0.0,            # Octave -1 level (None = off)
    oct2_db=None,           # Octave -2 level (None = off); a plain sine
    comp=0.5,               # one-knob compressor amount 0..1
    attack_ms=None,         # attack softening time (None = the voice's own)
    pluck=0.5,              # pluck transient 0..1 (0 = off, 0.5 = the voice's own level, 1 = +6 dB)
    drive=0.0,              # saturation 0..1; 0 = off (bypassed, clean)
    sustain=0.5,            # sustain amount 0..1
    threshold_db=-50.0,     # silent while the (bass-range) input is below this
    invert=False,           # polarity of the bass voice against the guitar
    mix=0.5,                # 0 = guitar only, 0.5 = both, 1 = bass only
    level_db=0.0,           # output level
    # stage switches
    tone_on=True, comp_on=True, attack_on=True, pluck_on=True,
    sustain_on=True, amp_on=True, cab_on=True, gate_on=True, eq_on=True,
    # implementation knobs
    lead=True,              # False: no lead, every band at full level (v2)
    peak_select=True,       # only bands that are local spectral maxima sound
    phase_lock=True,        # keep the voice in phase with the dry at shared frequencies
    sign_couple=True,       # a silent band takes the sign of its sounding neighbour
    lock_at_onset=True,     # the phase lock may turn a voice over only in its onset
    bank=None,              # another bank than BANK, for the measures
    decim=8,                # bank runs at fs/decim
    bright_force=None,      # for the measures: pin the brightness (0..1)
    return_taps=False,
):
    x = np.asarray(x, dtype=np.float64)
    fs_d = fs / decim
    taps = {}
    vc = VOICES[voice]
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
    centres, h, zp, gains = design_bank(fs_d, range_hz, bank)
    k = len(centres)
    z = _bank(xd, zp, gains)
    i_, q_ = z.real, z.imag
    amp = np.sqrt(i_ * i_ + q_ * q_) + 1e-12   # = amplitude of a sine in the band

    # ---- octave down by phase halving --------------------------------------
    qpos = q_ >= 0
    ev = np.zeros((k, nd), dtype=bool)
    ev[:, 1:] = (i_[:, 1:] < 0) & (qpos[:, 1:] != qpos[:, :-1])
    c1abs = np.sqrt(np.maximum(0.0, 0.5 * (1.0 + i_ / amp)))
    g1 = db(oct1_db) if oct1_db is not None else 0.0
    g2 = db(oct2_db) if oct2_db is not None else 0.0

    # ---- voice constants (per band) ----------------------------------------
    wd, wb = harmonic_weights(voice, centres / 2.0, tone)       # [NH, k]
    wd = wd * HARM_SIGN[:, None]
    wb = wb * HARM_SIGN[:, None]
    plain_sine = bool(vc.get("only_h1"))
    c_bup = 1.0 - np.exp(-1.0 / (vc["bright_up_ms"] * 1e-3 * fs_d))
    c_bdn = 1.0 - np.exp(-1.0 / (vc["bright_ms"] * 1e-3 * fs_d))
    c_yup = 1.0 - np.exp(-1.0 / (0.002 * fs_d))
    c_body = 1.0 - np.exp(-1.0 / (vc["body_ms"] * 1e-3 * fs_d))
    body_floor = vc["body_floor"]
    c_slow = 1.0 - np.exp(-1.0 / (0.040 * fs_d))                # onset detector's slow follower

    # ---- gate detector (Threshold) -----------------------------------------
    thr = db(threshold_db)
    g_rel = np.exp(-1.0 / (0.030 * fs_d))

    # ---- pluck detector: the dry above 2 kHz (one-pole high-pass), where a
    # ringing string has little left and a new pluck stands out; a one-shot
    # on its rising edge. The pluck that is heard is the dry in the voice's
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
    # lead
    use_lead = bool(lead) and poly < 1.0
    g_other = float(poly) ** 2                        # Poly 0.35 = -18 dB, 0.5 = -12 dB, 1 = 0 dB
    n_dec = int(LEAD_DECIDE_MS * 1e-3 * fs_d)
    c_before = 1.0 - np.exp(-1.0 / (LEAD_BEFORE_MS * 1e-3 * fs_d))
    c_role = 1.0 - np.exp(-1.0 / (LEAD_RELEASE_MS * 1e-3 * fs_d))
    before = np.zeros(k)
    snap = np.zeros(k)
    t_dec = -1
    lead_k = -1
    open_all = False                                  # between a pluck and its decision
    role = np.ones(k)
    lead_t = np.full(nd, -1)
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
        body += np.where(onset, c_yup * (1.0 - body), -c_body * body)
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
        if not gopen:
            wt[:] = 0.0
        w += np.where(wt > w, cw_up, cw_dn) * (wt - w)
        # ---- lead: which band is the bass note ---------------------------------
        if use_lead:
            # a note between two bands is 3.5 dB down in each: its strength is
            # the band plus half of its stronger neighbour (flat within 1 dB)
            pad[1:-1] = ai
            st = ai + 0.5 * np.maximum(pad[:-2], pad[2:])
            top = st.max()
            if pev[n]:
                if t_dec < n:
                    snap = before.copy()          # the levels before this pluck
                t_dec = n + n_dec
                open_all = True                   # until the decision every rising band sounds
            if n == t_dec:
                open_all = False
                fresh = sel & (ai > LEAD_GAIN * snap + thr * 0.25) & (st > LEAD_NEAR * top)
                idx = np.nonzero(fresh)[0]
                alive = lead_k >= 0 and st[lead_k] > 0.25 * top
                if len(idx) == 1:
                    # one note plucked: a bass line. It takes the lead, unless it
                    # is a high note over a lower lead that still sounds
                    j = int(idx[0])
                    if not alive or centres[j] <= LEAD_LINE_HZ or j <= lead_k:
                        lead_k = j
                elif len(idx) >= 2:
                    # a chord: its lowest note, or the lead if that is lower and still sounds
                    j = int(idx[0])
                    lead_k = min(j, lead_k) if alive else j
            before += c_before * (ai - before)
            # the lead follows its note to the neighbour band, and is given up
            # when its band has died away
            if lead_k >= 0 and not sel[lead_k]:
                if lead_k + 1 < k and sel[lead_k + 1] and ai[lead_k + 1] > 0.5 * ai[lead_k]:
                    lead_k += 1
                elif lead_k > 0 and sel[lead_k - 1] and ai[lead_k - 1] > 0.5 * ai[lead_k]:
                    lead_k -= 1
            if lead_k < 0 or st[lead_k] < LEAD_ALIVE * top:
                cand = sel & (st > LEAD_NEAR * top)
                lead_k = int(np.argmax(cand)) if cand.any() else -1     # the lowest sounding band
            tgt = np.full(k, g_other)
            if lead_k >= 0:
                tgt[lead_k] = 1.0
                if lead_k + 1 < k:
                    tgt[lead_k + 1] = 1.0
            if open_all:
                # until the decision, the lowest rising band sounds too: it is
                # the new lead in every case but one (a lower lead that stays)
                on = np.nonzero(onset & sel)[0]
                if len(on):
                    tgt[on[0]] = 1.0
                    if on[0] + 1 < k:
                        tgt[on[0] + 1] = 1.0
            role += np.where(tgt > role, cw_up, c_role) * (tgt - role)
            lead_t[n] = lead_k
        # ---- the voice: harmonics of the halved note ---------------------------
        if plain_sine:
            unit = g1 * c1
        else:
            tp, tk = 1.0, c1
            unit = (wd[0] + wb[0]) * c1
            pw = 1.0
            two_c = 2.0 * c1
            for kk in range(1, NH):
                tp, tk = tk, two_c * tk - tp
                pw = pw * bright
                unit = unit + (wd[kk] + wb[kk] * pw) * tk
            unit = g1 * unit
        if g2 != 0.0:
            sh = qpt[n] ^ s1neg                       # sign of sin(phi/2)
            s2neg ^= (c1 < 0) & (sh != sh_prev) & ~skip
            sh_prev = sh
            c2 = np.sqrt(np.maximum(0.0, 0.5 * (1.0 + c1)))
            unit = unit + g2 * np.where(s2neg, -c2, c2)
        if phase_lock:
            # Keep each halved band in phase (within +-90 deg) with whatever the
            # dry signal has at the same frequency, so dry and bass never cancel
            # at random: correlate, and flip when clearly negative ...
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
        ew = env * w * role * (body_floor + (1.0 - body_floor) * body)
        out_env[:, n] = ew
        bright_t[:, n] = bright
        lev_d[n] = ew.sum()
        sub_d[n] = np.dot(ew, unit)
    taps["bank_env"] = out_env
    taps["bright"] = bright_t
    taps["centres"] = centres
    taps["lead"] = lead_t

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
        taps["comp_gain_db"] = 20 * np.log10(gain * makeup)

    # ---- back to fs: linear interpolation (one decimated sample of delay) --
    n_out = len(x)
    t_d = (np.arange(nd) + 1) * decim
    sub = np.interp(np.arange(n_out), t_d, sub_d, left=0.0)
    # reconstruction: 4th-order elliptic low-pass (2 biquads)
    if not plain_sine:
        sub = sosfilt(ellip(4, 0.3, 50.0, RECON_HZ, fs=fs, output="sos"), sub)
    taps["sub_raw"] = sub.copy()

    # ---- Tone low-pass (follows the Tone control) --------------------------
    if tone_on:
        sub = _chain(sub, [_bq("lp", vc["tone_hz"] * 0.6 * (1.6 / 0.6) ** tone, fs, 0.7071)])

    # ---- Pluck: the dry onset, band-passed, under a short decaying gain ----
    if pluck_on and pluck > 0 and vc["pluck_db"] is not None:
        pgu = np.interp(np.arange(n_out), t_d, pg, left=0.0)
        click = db(vc["pluck_db"] + 12.0 * (pluck - 0.5)) * pgu * xp
        taps["pluck"] = click
        sub = sub + click

    # ---- Drive: off at 0 (bypassed) -----------------------------------------
    if drive > 0:
        g = db(4.0 + 26.0 * drive)
        u = _chain(sub, [_bq("lowshelf", 120.0, fs, 0.7071, -6.0)])   # tighten lows into the clipper
        u = np.clip(g * u + 0.08, -1.0, 1.0)                         # small bias = even harmonics
        u = 1.5 * u - 0.5 * u ** 3                                   # cubic soft clip
        rdc = np.exp(-2 * np.pi * 20.0 / fs)
        u = lfilter([1.0, -1.0], [1.0, -rdc], u)                     # DC block
        u = _chain(u, [_bq("lowshelf", 120.0, fs, 0.7071, +6.0),
                       _bq("lp", 3000.0, fs, 0.6)])
        sub = u / (1.5 * g ** 0.35)                              # rough loudness compensation

    # ---- voice EQ ----------------------------------------------------------
    if eq_on and vc["eq"]:
        sub = _chain(sub, [_bq(kind, f0, fs, q, gdb) for kind, f0, q, gdb in vc["eq"]])

    # ---- Amp curve ---------------------------------------------------------
    if amp_on:
        sub = _chain(sub, AMP_CURVE(fs))

    # ---- Cab ---------------------------------------------------------------
    if cab_on:
        sub = _chain(sub, CAB(fs))

    sub *= db(BASS_TRIM_DB + vc["trim_db"]) * (-1.0 if invert else 1.0)
    taps["sub"] = sub                       # the bass voice at full level (Mix 50..100 %)
    g_dry, g_wet = mix_gains(mix)
    y = db(level_db) * (g_wet * sub + g_dry * x)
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


# The bass voice alone (Mix 100 %).
SOLO = dict(mix=1.0)
# The bare shifter: one sine per band, every band at full level, nothing after the bank.
BARE = dict(voice="sine", lead=False, tone_on=False, comp_on=False, attack_on=False, pluck_on=False,
            sustain_on=False, amp_on=False, cab_on=False, eq_on=False, mix=1.0, drive=0.0)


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


def cost_model(voice=DEFAULT_VOICE, range_hz=250.0, decim=8, oct2=False, drive_on=False,
               amp_on=True, cab_on=True, fs=FS):
    """Operation count per INPUT sample and an estimate of the unit's DSP load.

    Calibration, from the loads measured on the unit (tools/model_loads.csv,
    docs/research/features/real-costs.md): Simple EQ mono (3 biquads) 1.31 %,
    10 Band Graphic mono (10 biquads) 1.92 %. Two points give 0.087 % per
    biquad = 8.2 cycles of the 9375 a sample has, and 1.05 % for the block
    itself. Everything that is not a biquad is counted in instructions by hand
    and has never been run on the unit: read the result as +-50 % on that part.

    Every voice of VOICE_LIST costs the same: the Voice control only selects
    constants (per band 2 NH weights, 5 time constants, 2 biquads, a trim).
    """
    c, h, zp, _ = design_bank(fs / decim, range_hz)
    k, n = zp.shape
    C = CYC
    synth = not VOICES[voice].get("only_h1")
    per_band = dict(
        bank=n * C["c1p"],
        halving=2 * C["rsqrt"] + 11 * C["op"],            # A, 1/A, I/A, sqrt, sign, wrap test
        sign_couple=1 * C["op"] + C["onepole"] + 3 * C["op"],
        phase_lock=1 * C["op"] + 2 * C["onepole"] + 3 * C["op"],
        onset_bright_body=3 * C["onepole"] + 2 * C["op"] + 4 * C["op"],
        peak_select=2 * C["op"] + 3 * C["op"] + C["onepole"] + 2 * C["op"],
        lead=2 * C["onepole"] + 4 * C["op"],
        voice=(3 * (NH - 1) + NH) * C["op"] if synth else 1 * C["op"],
        envelope=C["onepole"] + 2 * C["op"] + 4 * C["op"] + 2 * C["op"],
        oct2=(C["rsqrt"] + 6 * C["op"]) if oct2 else 0,
    )
    band_total = sum(per_band.values())
    decimated = dict(
        bands=k * band_total,
        dc_gate=C["onepole"] + 1 * C["op"] + 4 * C["op"],
        comp=3 * C["op"] + C["div"] + 2 * C["rsqrt"] + 2 * C["op"],
        pluck_env=3 * C["onepole"] + 3 * C["op"],
        lead_logic=12 * C["op"],
    )
    full_rate = dict(
        range_lp=2 * C["bq"],
        pluck=1 * C["bq"] + C["onepole"] + 3 * C["op"] + 2 * C["op"],
        upsample=3 * C["op"],
        recon=2 * C["bq"] if synth else 0,
        tone=1 * C["bq"],
        drive=(3 * C["bq"] + 8 * C["op"] + 3 * C["op"]) if drive_on else 0,
        voice_eq=2 * C["bq"] if synth else 0,
        amp=4 * C["bq"] if amp_on else 0,
        cab=4 * C["bq"] if cab_on else 0,
        mix=5 * C["op"],
    )
    cyc = sum(decimated.values()) / decim + sum(full_rate.values())
    nbq = round(sum(full_rate[q] for q in ("range_lp", "recon", "tone", "voice_eq", "amp", "cab")) / C["bq"]) + 1 + (3 if drive_on else 0)
    return dict(bands=k, order=n, per_band=per_band, per_band_total=band_total,
                c1p_per_sample=k * n / decim,
                rsqrt_div_per_sample=k * (2 + (1 if oct2 else 0)) / decim + 3 / decim,
                biquads_per_sample=nbq,
                cycles_decimated=sum(decimated.values()) / decim,
                cycles_full_rate=sum(full_rate.values()),
                cycles=cyc, pct=BLOCK_OVERHEAD_PCT + 100.0 * cyc / CYCLES_PER_SAMPLE,
                state_words=k * (2 * n + 16) + 70)


# The controls of the block as it stands: (name, range, default, what it does).
CONTROLS = [
    ("Voice", " / ".join(VOICE_LIST), DEFAULT_VOICE, "which bass: a parameter set, no cost"),
    ("Tone", "0-10", "5", "dark to brighter-but-clean: corner of the voice's spectral envelope and low-pass, x0.6 to x1.6"),
    ("Mix", "0-100 %", "50 %", "0 guitar only, 50 both at full level, 100 bass only"),
    ("Level", "-inf..+12 dB", "0 dB", "output level of the block"),
    ("Poly", "0-10", "5", "how much of the notes other than the lead: 0 one bass note, 10 every note (v2); level = (Poly/10)^2"),
    ("Range", "80-500 Hz", "250 Hz", "only the guitar below this feeds the bass"),
    ("Octave -1", "-inf..+6 dB", "0 dB", "level of the bass voice proper"),
    ("Octave -2", "-inf..+6 dB", "off", "a plain sine two octaves down"),
    ("Comp", "0-10", "5", "one-knob compressor"),
    ("Attack", "0-50 ms", "by voice (4-25 ms)", "softens the start of each note"),
    ("Pluck", "0-10", "5", "the string transient, taken from the guitar's own onset; 0 off"),
    ("Sustain", "0-10", "5", "holds the note as the guitar decays"),
    ("Drive", "0-10", "0 = off", "saturation after the sum; off by default, bypassed at 0"),
    ("Threshold", "-70..-30 dB", "-50 dB", "the bass is silent below this input level"),
    ("Amp", "off / on", "on", "bass amp curve"),
    ("Cab", "off / on", "on", "bass cabinet"),
    ("Polarity", "normal / inverted", "normal", "of the bass against the guitar; matters only between Mix 1 and 99 %"),
]
