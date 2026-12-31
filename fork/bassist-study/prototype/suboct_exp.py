"""
EXPERIMENTS (study round): suboct.py (v6) with two optional stages that are OFF by default, so that
suboct_exp.suboct(x) == suboct.suboct(x). Not the block: a study of what would close the gap to a real bass.
  li_level  the lead's level in the attack and after it also comes from the lock-in of the guitar's own 1st partial
            (already computed for the harmonic levels, 8 ms smoothing): lv_lead = max(band, fast, li_level * 2|P2_1|)
  excite    a stroke-and-level-following exciter: a soft waveshaper on the bass, high-passed at ex_hz, laid back in
            at excite x (a fast follower over a slow one + a share of the level)

"Guitar to bass" effect -- offline prototype, version 5.
(suboct_v1.py .. suboct_v4.py are the earlier versions, kept only so that the
comparisons in measure.py and the A/B takes can be rendered.)
The block as the firmware and the app are to implement it is in BLOCK.md.

numpy/scipy only. Everything is causal and built from parts that are cheap on
a small DSP (complex one-pole filters, biquads, envelope followers). No FFT,
no lookahead.

What changed from v4, and why (numbers in METRICS.txt and LISTEN.md):
  * the lead voice BORROWS THE STRING'S OWN ENVELOPES. For a bass note at f/2
    made from a guitar note at f, the bass's even harmonics sit exactly where
    the guitar's partials 1, 2, 3.. are. Those are in the input, with their
    real attack and their real decay, each its own. So the level of bass
    harmonic 2k is the measured level of the guitar's partial k (a lock-in
    on a second decimated copy of the input, low-passed at 1.2 kHz); the odd
    harmonics take the geometric mean of their neighbours; the fundamental
    keeps the lead band's own envelope. The phases still come from
    cos(k phi/2): pitch-locked, made per note, nothing of the dry in the
    output. The voice lays a static tilt and pickup comb over it.
  * one note at a time by default (Poly 0): only the lead sounds, and it is
    chosen at once when a band starts to rise, then confirmed 30 ms later.
    The previous note is released in 30 ms with the harmonic levels it had;
    no other band has a voice at Poly 0.
  * a lead band that holds no note is not kept: the provisional lead must be
    near the loudest band, the decision weighs the lead from before the pluck,
    and a lead whose band has been muted for 12 ms is given up.
  * the phase lock to the dry is off. With no dry path since v4 it had no use,
    and it turned voices over in their onset: the lost and muddled notes.
  * Range defaults to 200 Hz: bass notes up to G2, 9 bands.
  * the separate pluck/accent generator is gone: the attack is the string's.

Signal flow (cost per stage in brackets; "bq" = real biquad, "c1p" = complex
one-pole = 4 mul + 2 add + 2 state words; D = decimation factor, default 8,
so everything marked @fs/D runs once every D input samples; K = bands):

  in -+-> Range low-pass, 4th order            [2 bq @fs]
      |   decimate by D, DC blocker, gate      [2 one-poles @fs/D]
      |   complex band-pass bank, K bands      [K * N c1p @fs/D]
      |   per band: magnitude A, c = cos(phi/2) by phase halving  [2 rsqrt]
      |   per band: sign coupling, onset detector,
      |             peak select, lead bookkeeping, envelope
      |   lead: which band is the bass note    [per pluck: K compares]
      |
      +-> low-pass 1.2 kHz, 4th order          [2 bq @fs]
          decimate by D  -> x2
          for the LEAD band only, with u = exp(-j phi):
             partial k = 1..6:  P_k = two one-poles of (x2 * u^k)   (lock-in)
             r_k = |P_k| / |P_1|, at most 4
          bass harmonics 1..12 of the lead:
             w_1 = 1;  w_2k = r_k;  w_(2k+1) = sqrt(r_k r_(k+1))
             u_lead = sum_j V_j w_j T_j(c),  T by T(j+1) = 2 c T(j) - T(j-1)
          V_j: the voice's static shape (tilt in Hz, pickup comb, fundamental)

   -> (Poly > 0 only) every other band: the static voice of v4, at (Poly)^2
   -> sum (Oct -1 level, Oct -2 level)
   -> Comp: gain from the sum of the band envelopes  [1 follower, 1 div, 2 sqrt @fs/D]
   -> linear-interpolating upsampler, reconstruction low-pass 2.6 kHz  [2 bq @fs]
   -> Tone low-pass [1 bq] -> Drive (off at 0: bypassed) [3 bq + cubic]
   -> voice EQ [2 bq] -> Amp curve [4 bq] -> Cab [4 bq] -> Level -> out (the bass alone)

Cost: `cost_model()` at the end of this file; per stage in BLOCK.md.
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
RANGE_MAX = 330.0    # highest value of the Range control: 17 bands (the unit's memory holds 18 at most)
RECON_HZ = 2600.0    # reconstruction low-pass after the upsampler
NH = 8               # harmonics per voice of a band that is not the lead
NL = 12              # harmonics of the lead voice (bass harmonics 1..12 = up to the guitar's 6th partial)
NP = 6               # partials of the guitar measured for the lead note
PARTIAL_HZ = 1200.0  # low-pass of the second decimated path, where those partials are read
LOCKIN_MS = 8.0      # each of the two one-poles after a partial's lock-in
FOLLOW_GAIN = 2.0    # fallback: brightness = this times (guitar in 250 Hz-1.2 kHz) / (lead band)
RATIO_MAX = 4.0      # a partial is taken as at most this times the guitar's fundamental
LEAD_SIGN = np.array([1, 1, -1, -1, 1, 1, -1, -1, 1, 1, -1, -1], float)
HARM_SIGN = np.array([1, 1, -1, -1, 1, 1, -1, -1], float)   # spreads the peaks of the waveform
ONSET_RATIO = 1.4    # a band is "in its onset" while its level is over this times its 40 ms average
STRONG_RATIO = 1.8   # ... and "newly plucked" over this (peak select)
FRESH_BONUS = 1.0    # weight of the gained level in the peak select during an onset
SOFT_RATIO = 1.15    # ... and "struck again" over this: a soft re-articulation
SOFT_B = 0.45        # brightness of a soft re-articulation
LEVEL_MIN_DB, LEVEL_MAX_DB = -40.0, 18.0     # range of the Level control
LOCK_WINDOW_MS = 30.0  # the phase lock may turn a voice over until this long after its onset (time constant)
LOCK_THR = 0.10        # ... which it does when the correlation is under minus this times the input level
LOCK_CORR_MS = 15.0    # time constant of the phase lock's correlator
COMP_ATTACK_MS = 1.0
SEL_HYST_DB = 3.0    # hysteresis of the peak select
# lead
LEAD_OPEN = True        # between a pluck and its decision the lowest rising band sounds too
EVENT_HOLD_MS = 200.0      # no second pluck within this
LEAD_DECIDE_MS = 30.0   # after a pluck (a band starting to rise), when the bands are sorted into plucked / still ringing
LEAD_BEFORE_MS = 80.0   # time constant of "the level before the pluck"
LEAD_GAIN = 1.3         # a band was plucked if its level is over this times its level before
LEAD_LINE_HZ = 140.0    # a single plucked note takes the lead from a lower ringing one only below this
LEAD_NEAR = 0.3         # a band can be the lead only if it is over this times the loudest band
LEAD_ALIVE = 0.10       # the lead is dropped when its band is under this times the loudest band
LEAD_PROV_NEAR = 0.7    # the provisional lead must be over this times the loudest band
LEAD_OLD = True         # the decision weighs the lead from BEFORE the pluck, not the provisional one
LEAD_LOST_MS = 12.0     # a lead whose band the peak select has muted this long is given up (0 = never)
VOICE_A_DB = [[-1.0, 0.9, -4.5, -14.0, -27.4, -22.6, -30.9, -32.7, -33.5, -28.3, -31.9, -33.3, -35.9, -34.9, -37.5, -38.8, -35.9, -37.5, -37.2, -37.2], [-1.5, 0.4, -5.1, -14.9, -24.6, -23.8, -30.0, -33.1, -34.3, -28.0, -31.3, -34.0, -37.1, -38.8, -38.7, -38.8, -37.5, -37.3, -37.5, -38.1], [-1.8, 0.0, -5.5, -17.0, -21.7, -22.9, -28.4, -31.9, -36.9, -29.5, -29.9, -34.3, -39.1, -42.8, -40.6, -39.0, -38.0, -38.9, -38.1, -43.6], [-4.4, -1.0, -8.7, -17.5, -19.8, -23.7, -29.1, -31.2, -42.0, -34.9, -35.5, -38.0, -44.5, -49.6, -47.5, -43.0, -44.5, -43.8, -43.0, -44.6]]
VOICE_A_AGES = (0.0, 0.03, 0.10, 0.30)   # s after the stroke
FAST_LEVEL = 0.8        # the attack's level comes from this times the input's fast level, once the lead is known (0 = off)
FAST_MS = 25.0          # ... for about this long, while the lead's band still fills
FAST_SMOOTH_MS = 10.0   # ... through a one-pole this fast
FAST_RISE = 1.3         # an input level over this times its own 40 ms average is a stroke too (0 = off)
FAST_CAP = 4.0          # ... and at most this times what the lead's own band holds
FAST_AGAIN_MS = 90.0    # ... not sooner than this after the last one
SHAPE_RESET_MS = 4.0    # ... and how fast the plucked shape opens again
SHAPE_AFTER_COMP = True   # the plucked shape (body) is laid on after the Comp's detector, which would undo it
HOLD_FROM = 0.0         # Sustain (SUSTAIN_MAP off): the hold starts above this setting
SUSTAIN_MAP = True      # the Sustain knob sets the plucked shape and the hold together (see sustain_setting)
LEAD_RISE_MS = 5.0      # one note at a time: how fast a band that takes the lead comes in
LEAD_RELEASE_MS = 30.0  # how fast a band that lost the lead is turned down
BASS_TRIM_DB = 0.0      # Level 0 dB: an input peaking at 0 dBFS gives an output under 0 dBFS with every voice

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
#   accent: how far the level itself overshoots at the pluck (x (1 + accent b^2))
#   lead_hz, lead_h1: for the LEAD note (see lead_shape): the corner of the static
#      tilt laid over the borrowed partial levels, and the level of the bass
#      fundamental against the guitar's fundamental
#   eq: two biquads (kind, Hz, Q, dB)
VOICES = {
    "sine": dict(env_hz=1.0, comb=None, sustain_k=0.0, bright_ms=100.0, bright_up_ms=2.0,
                 body_ms=100.0, body_floor=1.0, attack_ms=20.0, tone_hz=700.0, accent=0.0,
                 lead_hz=1.0, lead_h1=1.0, eq=[], trim_db=-BASS_TRIM_DB, only_h1=True),
    "upright": dict(env_hz=130.0, comb=None, sustain_k=0.72, bright_ms=160.0, bright_up_ms=2.0,
                    body_ms=450.0, body_floor=0.30, attack_ms=6.0, tone_hz=1100.0, accent=0.0,
                    lead_hz=300.0, lead_h1=1.3,
                    eq=[("peak", 110.0, 0.8, 3.0), ("highshelf", 900.0, 0.7, -4.0)], trim_db=-2.0),
    "finger": dict(env_hz=205.0, comb=0.16, sustain_k=0.80, bright_ms=260.0, bright_up_ms=2.0,
                   body_ms=100.0, body_floor=1.0, attack_ms=6.0, tone_hz=2400.0, accent=0.0,
                   lead_hz=1100.0, lead_h1=1.0,
                   eq=[("peak", 200.0, 0.8, 2.0), ("peak", 900.0, 0.9, 2.0)], trim_db=-11.0),
    "fretless": dict(env_hz=195.0, comb=0.20, sustain_k=0.85, bright_ms=700.0, bright_up_ms=60.0,
                     body_ms=100.0, body_floor=1.0, attack_ms=25.0, tone_hz=1400.0, accent=0.0,
                     lead_hz=600.0, lead_h1=1.0,
                     eq=[("peak", 450.0, 1.2, 3.0), ("highshelf", 1500.0, 0.7, -3.0)], trim_db=-9.0),
    "thump": dict(env_hz=130.0, comb=None, sustain_k=0.45, bright_ms=70.0, bright_up_ms=2.0,
                  body_ms=170.0, body_floor=0.12, attack_ms=4.0, tone_hz=800.0, accent=0.0,
                  lead_hz=220.0, lead_h1=1.3,
                  eq=[("peak", 90.0, 0.9, 3.0), ("highshelf", 600.0, 0.7, -6.0)], trim_db=1.0),
    "pick": dict(env_hz=420.0, comb=0.09, sustain_k=0.72, bright_ms=220.0, bright_up_ms=2.0,
                 body_ms=100.0, body_floor=1.0, attack_ms=3.0, tone_hz=2400.0, accent=0.0,
                 lead_hz=1000.0, lead_h1=1.0,
                 eq=[("peak", 140.0, 0.9, -2.0), ("peak", 1200.0, 0.9, 2.0)], trim_db=-2.0),
}
VOICE_LIST = ["upright", "finger", "fretless", "thump"]     # what the Voice control offers, in order
DEFAULT_VOICE = "upright"


def db(x):
    return 10.0 ** (x / 20.0)


def lead_shape(voice, f_note, tone=0.5):
    """Static shaping V_j of the lead voice's harmonics j = 1..NL of a bass
    note at f_note Hz: a tilt 1/(1 + (j f/lead_hz)^2), the pickup comb, and
    lead_h1 on the fundamental. The TIME course of each harmonic is not here:
    it is borrowed from the guitar's own partials (see suboct)."""
    v = VOICES[voice]
    j = np.arange(1, NL + 1)
    fc = v["lead_hz"] * 0.6 * (1.6 / 0.6) ** tone
    w = 1.0 / (1.0 + (j * f_note / fc) ** 2)
    if v["comb"] is not None:
        w = w * np.abs(np.sin(j * np.pi * v["comb"])) / abs(np.sin(np.pi * v["comb"]))
    w[0] = v["lead_h1"]
    return w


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


# --------------------------------------------------------------------------
# Sustain: one knob for how long the bass note rings after its attack
# --------------------------------------------------------------------------
SUSTAIN_BODY = ((0.0, 0.27, 0.60), (0.5, 0.56, 1.0), (1.0, 1.0, 1.0))   # (setting, x the voice's body ms, x its floor)
SUSTAIN_HOLD_FROM = 0.5     # above the middle the hold (the level kept as the guitar decays) comes in


def sustain_setting(sustain, body_ms, body_floor):
    """(body ms, body floor, hold 0..0.5) for a Sustain setting 0..1. 0.5 (the default) is 'medium',
    1.0 is what v5 did at its default (the voice's own shape, the 2.3 s hold, +13 dB at most), 0 is 'short'.
    The voice's shape is scaled, so a voice without one (floor 1) keeps none."""
    k = float(np.clip(sustain, 0.0, 1.0))
    (a0, m0, f0), (a1, m1, f1), (a2, m2, f2) = SUSTAIN_BODY
    if k <= a1:
        u = (k - a0) / (a1 - a0); m, f = m0 + u * (m1 - m0), f0 + u * (f1 - f0)
    else:
        u = (k - a1) / (a2 - a1); m, f = m1 + u * (m2 - m1), f1 + u * (f2 - f1)
    hold = max(0.0, (k - SUSTAIN_HOLD_FROM) / (1.0 - SUSTAIN_HOLD_FROM)) * 0.5
    return body_ms * m, (body_floor if body_floor >= 1.0 else body_floor * f), hold


# --------------------------------------------------------------------------
# The effect
# --------------------------------------------------------------------------
def suboct(
    x, fs=FS, *,
    voice=DEFAULT_VOICE,    # one of VOICE_LIST ("sine" = one sinusoid per band, for the measures)
    tone=0.5,               # 0 dark .. 1 brighter: the corner of the voice's spectral envelope
    range_hz=200.0,         # crossover: only content below this feeds the bass voice
    poly=0.0,               # 0 = one bass note at a time (the lead) .. 1 = every note at full level
    oct1_db=0.0,            # Octave -1 level (None = off)
    oct2_db=None,           # Octave -2 level (None = off); a plain sine
    comp=0.5,               # one-knob compressor amount 0..1
    attack_ms=None,         # attack softening time (None = the voice's own)
    pluck=0.5,              # the attack of each note 0..1 (0 = none, 0.5 = the voice's own, 1 = twice)
    drive=0.0,              # saturation 0..1; 0 = off (bypassed, clean)
    sustain=0.5,            # sustain amount 0..1
    body=None,              # for the measures: (ms, floor) of the plucked shape, instead of the voice's
    threshold_db=-50.0,     # silent while the (bass-range) input is below this
    level_db=0.0,           # output level, LEVEL_MIN_DB..LEVEL_MAX_DB
    # stage switches
    tone_on=True, comp_on=True, attack_on=True, pluck_on=True,
    sustain_on=True, amp_on=True, cab_on=True, gate_on=True, eq_on=True,
    # implementation knobs
    borrow=True,            # the lead's harmonics take their levels from the guitar's own partials;
                            # "follower" = the cheap fallback: one brightness follower for all of them
    ratio_floor=0.35,       # a partial's level is taken against at least this times the lead band's
    release_slot=True,      # Poly 0: the note that loses the lead rings out with its own last levels, and
                            # no other band has a voice; False: those bands use the static voice (v5 as first rendered)
    lead=True,              # False: no lead, every band at full level (v2)
    peak_select=True,       # only bands that are local spectral maxima sound
    phase_lock=False,       # keep the voice in phase with the dry at shared frequencies: only of use with a dry
                            # path, gone since v4; it turned voices over again and again in the onset
    sign_couple=True,       # a silent band takes the sign of its sounding neighbour
    lock_at_onset=True,     # the phase lock may turn a voice over only in its onset
    bank=None,              # another bank than BANK, for the measures
    decim=8,                # bank runs at fs/decim
    bright_force=None,      # for the measures: pin the brightness (0..1)
    return_taps=False,
    li_level=0.0,           # EXPERIMENT: see the header
    li_cap=3.0,             # ... never more than this times the lead band's own level
    excite=0.0,             # EXPERIMENT: amount of the exciter
    ex_hz=700.0,
    ex_follow=0.25,
    voice_a=0.0,            # EXPERIMENT A: a synthesised voice of 20 harmonics from VOICE_A_DB (real electric bass), level from the stroke
    t_rel_ms=0.0,           # T: the note that lost the lead is turned down in this many ms (0 = LEAD_RELEASE_MS)
    t_dip=0.0,              # T: at each stroke the output dips by this share (0..1) for t_dip_ms, smoothly, then comes back
    t_dip_ms=12.0,
    t_age=False,            # T: the brightness table restarts also when the lead changes without a stroke seen (a hammer-on, a missed stroke)
    t_kick=0.0,             # T: harmonics 3..12 of voice A are stronger at the start of each stroke by this factor, falling with 25 ms (all of them harmonic, in phase with the note)
    t_short=0.0,            # T: in fast strokes (< 250 ms apart) the note falls by 8.7 dB over t_short x the last spacing
    sparse=0.0,             # S: a stroke under 300 ms after the last one, weaker than sparse x the strongest of the last 500 ms, does not start a note
    voice_a_hz=None,        # ... its own tilt corner (None = the table as it is)
    atk=0.0,                # EXPERIMENT B: a clean linear band of the guitar's own pick transient, gated for atk_ms after each stroke
    atk_lo=700.0, atk_hi=2500.0, atk_ms=22.0,
    chord_sticky=True,      # EXPERIMENT: False = at a chord the lowest FRESH note leads, even if a lower old one still sounds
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

    # ---- second decimated path: the guitar up to PARTIAL_HZ, where the lead
    # note's partials are read (4th-order low-pass, 2 biquads)
    x2d = sosfilt(butter(4, PARTIAL_HZ, fs=fs, output="sos"), x)[::decim][:nd]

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
    k_pluck = 2.0 * pluck if pluck_on else 0.0      # Pluck scales what the onset adds
    wd = wd * HARM_SIGN[:, None]
    wb = wb * HARM_SIGN[:, None] * k_pluck
    acc = vc["accent"] * k_pluck
    plain_sine = bool(vc.get("only_h1"))
    lead_v = np.stack([lead_shape(voice, f, tone) for f in centres / 2.0], axis=1) * LEAD_SIGN[:, None]   # [NL, k]
    c_bup = 1.0 - np.exp(-1.0 / (vc["bright_up_ms"] * 1e-3 * fs_d))
    c_bdn = 1.0 - np.exp(-1.0 / (vc["bright_ms"] * 1e-3 * fs_d))
    c_yup = 1.0 - np.exp(-1.0 / (0.002 * fs_d))
    if body is not None:
        vc = dict(vc, body_ms=body[0], body_floor=body[1])
    if SUSTAIN_MAP and body is None and sustain_on:
        bm, bf, hold_s = sustain_setting(sustain, vc["body_ms"], vc["body_floor"])
        vc = dict(vc, body_ms=bm, body_floor=bf)
    else:
        hold_s = None
    body_arg, body = body, None
    c_body = 1.0 - np.exp(-1.0 / (vc["body_ms"] * 1e-3 * fs_d))
    body_floor = vc["body_floor"]
    c_slow = 1.0 - np.exp(-1.0 / (0.040 * fs_d))                # onset detector's slow follower

    # ---- gate detector (Threshold) -----------------------------------------
    thr = db(threshold_db)
    g_rel = np.exp(-1.0 / (0.030 * fs_d))

    # ---- attack softening: one-pole smoothing of each band envelope --------
    if attack_on and attack_ms > 0:
        ca = 1.0 - np.exp(-1.0 / (attack_ms * 1e-3 * fs_d))
        e1 = lfilter([ca], [1.0, -(1.0 - ca)], amp, axis=1)
    else:
        e1 = amp
    # ---- per-sample band logic ---------------------------------------------
    if hold_s is not None and hold_s > 0:
        s_rel = np.exp(-1.0 / ((0.3 + 4.0 * hold_s) * fs_d))
        s_cap = db(6.0 + 14.0 * hold_s)
    elif hold_s is None and sustain_on and sustain > 0:
        s_rel = np.exp(-1.0 / ((0.3 + 4.0 * sustain) * fs_d)) if sustain > HOLD_FROM else 0.0
        s_cap = db(6.0 + 14.0 * sustain)
    else:
        s_rel, s_cap = 0.0, 1.0
    cw_up = 1.0 - np.exp(-1.0 / (0.0015 * fs_d))      # band weight: 1.5 ms up,
    cw_dn = 1.0 - np.exp(-1.0 / (0.008 * fs_d))       # 8 ms down
    hyst = db(SEL_HYST_DB)
    # lead
    use_lead = bool(lead) and (poly < 1.0 or borrow)
    use_borrow = bool(borrow) and use_lead and not plain_sine
    c_li = 1.0 - np.exp(-1.0 / (LOCKIN_MS * 1e-3 * fs_d))
    li1 = np.zeros(NP, dtype=np.complex128)           # lock-in, first one-pole
    li2 = np.zeros(NP, dtype=np.complex128)           # ... second
    lk_prev = -9
    mono = bool(release_slot) and use_borrow and poly == 0.0
    c_lead_up = 1.0 - np.exp(-1.0 / (LEAD_RISE_MS * 1e-3 * fs_d)) if mono else cw_up
    ew = np.zeros(k)
    cur_k, rel_k = -1, -1                             # the lead band of the last sample; the one being released
    cur_w = np.zeros(NL)                              # their harmonic weights
    rel_w = np.zeros(NL)
    fo1 = fo2 = 0.0
    ratios_t = np.zeros((NP, nd))
    g_other = float(poly) ** 2                        # Poly 0.35 = -18 dB, 0.5 = -12 dB, 1 = 0 dB
    n_dec = int(LEAD_DECIDE_MS * 1e-3 * fs_d)
    c_before = 1.0 - np.exp(-1.0 / (LEAD_BEFORE_MS * 1e-3 * fs_d))
    c_role = 1.0 - np.exp(-1.0 / ((t_rel_ms or LEAD_RELEASE_MS) * 1e-3 * fs_d))
    before = np.zeros(k)
    snap = np.zeros(k)
    t_dec = -1
    lead_k = old_k = prov_k = -1
    n_lost, muted = int(LEAD_LOST_MS * 1e-3 * fs_d), 0
    open_all = False                                  # between a pluck and its decision
    role = np.zeros(k) if release_slot and borrow is not False and lead and poly == 0.0 else np.ones(k)
    lead_t = np.full(nd, -1)
    was_hit, last_ev = False, -10 ** 9
    n_hold = int(EVENT_HOLD_MS * 1e-3 * fs_d)
    events = []
    taps["pluck_events"] = events
    env = np.zeros(k)
    fast = fsm = gslow = 0.0
    last_in = -10 ** 9
    last_on = -10 ** 9
    on_prev = False
    fs1 = nb = 0.0
    n_again, n_open = int(FAST_AGAIN_MS * 1e-3 * fs_d), int(0.017 * fs_d)
    c_bres = 1.0 - np.exp(-1.0 / (SHAPE_RESET_MS * 1e-3 * fs_d))
    r_fast = np.exp(-1.0 / (FAST_MS * 1e-3 * fs_d))
    c_fast = 1.0 - np.exp(-1.0 / (FAST_SMOOTH_MS * 1e-3 * fs_d))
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
    stroke_n = []
    stroke_info = []
    tg, dip_n, last_str, sp_prev, last_lead_n = 1.0, -1, -10**9, 10**9, -10**9
    pk_recent, last_p_n, skip_n, skipped = 0.0, -10**9, -10**9, []
    c_tg_dn = 1.0 - np.exp(-1.0 / (0.002 * fs_d)); c_tg_up = 1.0 - np.exp(-1.0 / (0.004 * fs_d))
    r_pk = np.exp(-1.0 / (0.5 * fs_d)); n_run = int(0.3 * fs_d); n_lag = int(0.06 * fs_d); n_fastsp = int(0.25 * fs_d); n_dip = int(t_dip_ms * 1e-3 * fs_d)
    age_t = np.zeros(nd)
    if voice_a:
        _tb = np.asarray(VOICE_A_DB, dtype=float)
        _ag = np.asarray(VOICE_A_AGES) * fs_d
        _sg = np.array([1, 1, -1, -1] * 5, dtype=float)
        def _wa(age):
            a = min(max(age, 0), _ag[-1])
            i = min(int(np.searchsorted(_ag, a, side="right")) - 1, len(_ag) - 2)
            f = (a - _ag[i]) / (_ag[i + 1] - _ag[i])
            d = _tb[i] + (_tb[i + 1] - _tb[i]) * f
            return 10 ** (d / 20.0) * _sg
    lock_lv = 0.0
    for n in range(nd):
        lock_lv = 0.0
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
        # every note the voice plays has an onset of its own band: a clear
        # rise is a new note (b -> 1), a small one a string struck again while
        # it rings (b -> SOFT_B: re-articulated, softly)
        soft = rise > (SOFT_RATIO - 1.0) * slow + thr * 0.25
        tgt_b = np.where(onset, 1.0, np.where(soft, SOFT_B, 0.0))
        bright += np.where(tgt_b > bright, c_bup * (tgt_b - bright), -c_bdn * bright)
        body += np.where(tgt_b > body, c_yup * (tgt_b - body), -c_body * body)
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
            # a pluck = a sounding band that starts to rise strongly (40 ms hold-off)
            prov = strong & sel & (st > LEAD_PROV_NEAR * top)
            hit = bool(prov.any())
            pluck_now = hit and not was_hit and n - last_ev > n_hold
            pk_recent *= r_pk
            if sparse and pluck_now:
                if n - last_p_n < n_run and genv < sparse * pk_recent:
                    pluck_now = False
                    skip_n = n
                    skipped.append(n)
                last_p_n = n
                pk_recent = max(pk_recent, genv)
            was_hit = hit
            if pluck_now:
                last_ev = n
                fast = 1.0
                sp_prev, last_str = max(n - last_str, n_lag), n
                dip_n = n + n_dip
                stroke_n.append(n)
                stroke_info.append((n, 'p', genv / (gslow + 1e-9), genv, top))
                events.append(n * decim / fs)
                if t_dec < n:
                    snap = before.copy()          # the levels before this pluck
                t_dec = n + n_dec
                open_all = True
                # provisional lead, at once: the lowest band that is rising
                # strongly (a line: the note; a down-stroke: its lowest string)
                old_k = lead_k
                j = int(np.argmax(prov))
                alive = lead_k >= 0 and st[lead_k] > 0.25 * top and not strong[lead_k]
                if not alive or centres[j] <= LEAD_LINE_HZ or j <= lead_k:
                    lead_k = j
            if n == t_dec:
                open_all = False
                if LEAD_OLD:
                    prov_k, lead_k = lead_k, old_k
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
                    lead_k = min(j, lead_k) if (alive and chord_sticky) else j
                elif LEAD_OLD and not alive:
                    lead_k = prov_k
            before += c_before * (ai - before)
            # the lead follows its note to the neighbour band, and is given up
            # when its band has died away
            if lead_k >= 0 and not sel[lead_k]:
                if lead_k + 1 < k and sel[lead_k + 1] and ai[lead_k + 1] > 0.5 * ai[lead_k]:
                    lead_k += 1
                elif lead_k > 0 and sel[lead_k - 1] and ai[lead_k - 1] > 0.5 * ai[lead_k]:
                    lead_k -= 1
            muted = 0 if lead_k < 0 or sel[lead_k] else muted + 1
            if lead_k < 0 or st[lead_k] < LEAD_ALIVE * top or (n_lost and muted > n_lost):
                cand = sel & (st > LEAD_NEAR * top)
                lead_k = int(np.argmax(cand)) if cand.any() else -1     # the lowest sounding band
            tgt = np.full(k, g_other)
            if lead_k >= 0:
                tgt[lead_k] = 1.0
                if lead_k + 1 < k and not mono:
                    tgt[lead_k + 1] = 1.0
            if not mono and open_all and LEAD_OPEN:
                # until the decision, the lowest rising band sounds too: it is
                # the new lead in every case but one (a lower lead that stays)
                on = np.nonzero(onset & sel)[0]
                if len(on):
                    tgt[on[0]] = 1.0
                    if on[0] + 1 < k:
                        tgt[on[0] + 1] = 1.0
            role += np.where(tgt > role, c_lead_up, c_role) * (tgt - role)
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
            if mono:
                # one note at a time: only the lead and the note it replaced have
                # a voice. The latter keeps the levels it had, so that its 30 ms
                # release has no step in it.
                unit = np.zeros(k)
                if lead_k != cur_k:
                    # (one slot: of two quick changes the louder note keeps it)
                    if cur_k >= 0 and (rel_k < 0 or ew[cur_k] >= ew[rel_k]):
                        rel_k, rel_w = cur_k, cur_w
                    if rel_k == lead_k:
                        rel_k = -1
                    cur_k = lead_k
                    if t_age and n - max(last_in, last_ev) > n_lag:
                        last_lead_n = n
                if rel_k >= 0:
                    cl = c1[rel_k]
                    tp, tk = 1.0, cl
                    ul = rel_w[0] * cl
                    for jj in range(1, len(rel_w)):
                        tp, tk = tk, 2.0 * cl * tk - tp
                        ul = ul + rel_w[jj] * tk
                    unit[rel_k] = g1 * ul
            if use_borrow and lead_k >= 0:
                # ---- the lead: levels of its harmonics from the guitar itself ----
                if abs(lead_k - lk_prev) > 1:         # another note: the lock-ins start over
                    li1[:] = 0.0
                    li2[:] = 0.0
                lk_prev = lead_k
                if borrow == "follower":
                    # fallback: how bright the guitar is right now (its 250 Hz-1.2 kHz
                    # against the lead band) sets one roll-off for all harmonics
                    fo1 += c_li * (abs(x2d[n] - xd[n]) - fo1)
                    fo2 += c_li * (fo1 - fo2)
                    rho = min(1.0, FOLLOW_GAIN * fo2 / (ai[lead_k] + 1e-9))
                    li2[:] = 0.5 * rho ** (2.0 * np.arange(NP))        # partial k+1 at rho^(2k)
                    zc = 1.0 + 0j
                else:
                    zc = z[lead_k, n]
                u = np.conj(zc) / (ai[lead_k] if borrow != "follower" else 1.0)   # exp(-j phi) of the lead band
                uk = u
                for kk in range(NP if borrow != "follower" else 0):   # partial kk+1 of the guitar note
                    li1[kk] += c_li * (x2d[n] * uk - li1[kk])
                    li2[kk] += c_li * (li1[kk] - li2[kk])
                    uk = uk * u
                gp = np.abs(li2)
                lock_lv = 2.0 * gp[0]
                # against the guitar's fundamental; just after a reset the six
                # lock-ins are all equally small, hence the floor from the band
                rr_ = np.minimum(gp / (max(gp[0], ratio_floor * ai[lead_k]) + 1e-9), RATIO_MAX)
                rr_[0] = 1.0
                ratios_t[:, n] = rr_
                wl = np.empty(NL)
                wl[0] = 1.0                           # the bass fundamental: its own envelope
                wl[1::2] = rr_                        # bass harmonics 2, 4, .. 12 = guitar partials 1 .. 6
                wl[2::2] = np.sqrt(rr_[:-1] * rr_[1:])   # 3, 5, .. 11: between their neighbours
                cur_w = lead_v[:, lead_k] * wl
                cl = c1[lead_k]
                tp, tk = 1.0, cl
                ul = cur_w[0] * cl
                if voice_a:
                    _age = n - max(last_in, last_ev, last_lead_n if t_age else 0, 0)
                    age_t[n] = _age
                    cur_w = _wa(_age) * voice_a
                    if t_kick:
                        cur_w = cur_w.copy()
                        cur_w[2:12] *= 1.0 + t_kick * np.exp(-_age / (0.025 * fs_d))
                    tp, tk = 1.0, cl
                    ul = cur_w[0] * cl
                for jj in range(1, len(cur_w)):
                    tp, tk = tk, 2.0 * cl * tk - tp
                    ul = ul + cur_w[jj] * tk
                unit[lead_k] = g1 * ul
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
            # ... but only in the band's onset: a voice turned over in the
            # middle of a note is a drop-out
            lockwin = np.where(onset, 1.0, lockwin * r_lw)
            pending |= (want & (lockwin > 0.2)) if lock_at_onset else want
        if s_rel > 0.0:
            env = np.minimum(np.maximum(a, env * s_rel), a * s_cap)
        else:
            env = a
        lv = env
        if FAST_RISE:
            if genv > FAST_RISE * gslow + thr * 0.25 and n - max(last_in, last_ev) > n_again and gopen and not (sparse and n - skip_n < n_again):
                last_in = n
                fast = 1.0
                sp_prev, last_str = max(n - last_str, n_lag), n
                dip_n = n + n_dip
                stroke_n.append(n)
                stroke_info.append((n, 'f', genv / (gslow + 1e-9), genv, 0.0))
            gslow += c_slow * (genv - gslow)
        if FAST_LEVEL and lead_k >= 0:
            # one clock for the note that sounds: the shape opens with the stroke and starts to
            # fall right after it, not when the band has filled
            if onset[lead_k] and not on_prev and n - max(last_in, last_ev) > n_again:
                last_on = n                       # a new note without a stroke seen (a hammer-on)
            on_prev = bool(onset[lead_k])
            if fast > 0.5 or n - last_on < n_open:
                nb += c_bres * (1.0 - nb)
            else:
                nb -= c_body * nb
            body[:] = nb
        if FAST_LEVEL and lead_k >= 0:
            # the band's phase is right long before its level is: until the band has
            # filled, the level is the input's own
            fast *= r_fast
            fs1 += c_fast * (fast * min(genv * FAST_LEVEL, FAST_CAP * ai[lead_k]) - fs1)
            fsm += c_fast * (fs1 - fsm)
            if fsm > env[lead_k]:
                lv = env.copy()
                lv[lead_k] = fsm
            if li_level and lock_lv > 0.0:
                cand = min(li_level * lock_lv, li_cap * ai[lead_k])
                if cand > lv[lead_k]:
                    if lv is env:
                        lv = env.copy()
                    lv[lead_k] = cand
        shape = body_floor + (1.0 - body_floor) * body
        ew = lv * w * role * (1.0 + acc * bright * bright)
        lev_d[n] = ew.sum() if SHAPE_AFTER_COMP else np.dot(ew, shape)
        ew = ew * shape
        out_env[:, n] = ew
        bright_t[:, n] = bright
        if t_dip or t_short:
            tgt_g = 1.0 - t_dip if n < dip_n else 1.0
            tg += (c_tg_dn if tgt_g < tg else c_tg_up) * (tgt_g - tg)
            gate = tg
            if t_short and sp_prev < n_fastsp:
                gate *= max(0.35, np.exp(-(n - last_str) / (t_short * sp_prev + 1e-9)))
            sub_d[n] = np.dot(ew, unit) * gate
        else:
            sub_d[n] = np.dot(ew, unit)
    taps["strokes"] = stroke_info
    taps["skipped"] = skipped
    taps["age"] = age_t
    taps["bank_env"] = out_env
    taps["bright"] = bright_t
    taps["centres"] = centres
    taps["lead"] = lead_t
    taps["ratios"] = ratios_t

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

    # ---- EXPERIMENT B: the guitar's own pick transient, linear -------------------
    if atk > 0 and stroke_n:
        g = np.zeros(len(x))
        tt = np.arange(int(0.12 * fs)) / fs
        env_k = (1.0 - np.exp(-tt / 0.001)) * np.exp(-tt / (atk_ms * 1e-3 / 3.0))
        for sn in stroke_n:
            i0 = sn * decim
            m = min(len(env_k), len(g) - i0)
            if m > 0:
                g[i0:i0 + m] = np.maximum(g[i0:i0 + m], env_k[:m])
        bp = sosfilt(butter(2, [atk_lo, atk_hi], btype="band", fs=fs, output="sos"), x)
        sub = sub + atk * bp * g
        taps["atk"] = atk * bp * g
    # ---- EXPERIMENT: exciter ---------------------------------------------------
    if excite > 0:
        a_f = 1.0 - np.exp(-1.0 / (0.004 * fs))
        a_s = 1.0 - np.exp(-1.0 / (0.120 * fs))
        ef = lfilter([a_f], [1.0, -(1.0 - a_f)], np.abs(sub))
        es = lfilter([a_s], [1.0, -(1.0 - a_s)], np.abs(sub))
        trans = np.maximum(ef - es, 0.0)
        drive_amt = (trans + ex_follow * es)                 # a fast rise over the slow level, plus a share of the level
        u = sub / (es + 1e-3)
        shaped = np.tanh(2.5 * u) + 0.3 * u * u              # odd and even harmonics of whatever is sounding
        shaped = shaped - lfilter([a_s], [1.0, -(1.0 - a_s)], shaped)   # no DC
        hp = butter(4, ex_hz, btype="high", fs=fs, output="sos")
        hi = sosfilt(hp, shaped) * drive_amt
        sub = sub + excite * hi
        taps["excite_hi"] = hi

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

    y = sub * db(BASS_TRIM_DB + vc["trim_db"] + level_db)
    taps["sub"] = y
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


# Kept so that code written for v3 (where the block also had the guitar) still reads.
SOLO = dict()
# The bare shifter: one sine per band, every band at full level, nothing after the bank.
BARE = dict(voice="sine", lead=False, tone_on=False, comp_on=False, attack_on=False, pluck_on=False,
            sustain_on=False, amp_on=False, cab_on=False, eq_on=False, drive=0.0)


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


def cost_model(voice=DEFAULT_VOICE, range_hz=200.0, decim=8, oct2=False, drive_on=False,
               amp_on=True, cab_on=True, poly_on=False, fs=FS):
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
        onset_bright_body=3 * C["onepole"] + 4 * C["op"] + 6 * C["op"],
        peak_select=2 * C["op"] + 3 * C["op"] + C["onepole"] + 2 * C["op"],
        lead=2 * C["onepole"] + 4 * C["op"],
        # the static voice of a band that is not the lead: only needed when Poly > 0
        voice=((3 * (NH - 1) + NH) * C["op"] if poly_on else 0) if synth else 1 * C["op"],
        envelope=C["onepole"] + 2 * C["op"] + 6 * C["op"] + 2 * C["op"],
        oct2=(C["rsqrt"] + 6 * C["op"]) if oct2 else 0,
    )
    band_total = sum(per_band.values())
    decimated = dict(
        bands=k * band_total,
        dc_gate=C["onepole"] + 1 * C["op"] + 4 * C["op"],
        comp=3 * C["op"] + C["div"] + 2 * C["rsqrt"] + 2 * C["op"],
        lead_logic=12 * C["op"],
        # v6: the attack's level from the input's fast level (stroke trigger, decaying fast level, two one-poles,
        # cap against the lead band, max with the band's own level) and the shape's one clock
        fast_attack=(3 * C["onepole"] + 18 * C["op"]) if FAST_LEVEL else 0,
        # the lead voice, once (not per band):
        #   exp(-j k phi), k = 1..NP: NP-1 complex multiplies
        #   lock-in: x * that (2 mul), two complex one-poles (4 real one-poles), per partial
        #   magnitude of each (2 mul, 1 add, rsqrt, 1 mul), ratios (1 div, NP-1 mul, NP-1 min)
        #   odd harmonics: NP-1 times sqrt(a b) (1 mul, rsqrt, 1 mul)
        #   NL harmonics: 2 (NL-1) for the recurrence, NL mul by the shape, NL mul-add
        lead_lockin=((NP - 1) * 6 + NP * (2 + 4 * C["onepole"])) * C["op"] if synth else 0,
        lead_levels=(NP * (4 * C["op"] + C["rsqrt"]) + C["div"] + 2 * (NP - 1) * C["op"]
                     + (NP - 1) * (2 * C["op"] + C["rsqrt"])) if synth else 0,
        lead_harmonics=(2 * (NL - 1) + 2 * NL) * C["op"] if synth else 0,
        # Poly 0: the note that lost the lead rings out with the levels it had
        release_voice=(2 * (NL - 1) + 2 * NL) * C["op"] if synth and not poly_on else 0,
    )
    full_rate = dict(
        range_lp=2 * C["bq"],
        partial_lp=2 * C["bq"] if synth else 0,        # the second decimated path
        upsample=3 * C["op"],
        recon=2 * C["bq"] if synth else 0,
        tone=1 * C["bq"],
        drive=(3 * C["bq"] + 8 * C["op"] + 3 * C["op"]) if drive_on else 0,
        voice_eq=2 * C["bq"] if synth else 0,
        amp=4 * C["bq"] if amp_on else 0,
        cab=4 * C["bq"] if cab_on else 0,
        level=1 * C["op"],
    )
    cyc = sum(decimated.values()) / decim + sum(full_rate.values())
    nbq = round(sum(full_rate[q] for q in ("range_lp", "partial_lp", "recon", "tone", "voice_eq", "amp", "cab")) / C["bq"]) + (3 if drive_on else 0)
    return dict(bands=k, order=n, per_band=per_band, per_band_total=band_total,
                c1p_per_sample=k * n / decim,
                rsqrt_div_per_sample=k * (2 + (1 if oct2 else 0)) / decim + 3 / decim,
                biquads_per_sample=nbq,
                cycles_decimated=sum(decimated.values()) / decim,
                cycles_full_rate=sum(full_rate.values()),
                cycles=cyc, pct=BLOCK_OVERHEAD_PCT + 100.0 * cyc / CYCLES_PER_SAMPLE,
                state_words=k * (2 * n + 15 + (NH if poly_on else 0)) + 4 * NP + NL + (0 if poly_on else 2 * NL) + 20 + 60 + 15 + 145 + 8)   # + 8: the fast level, its two one-poles, the stroke clock


# The controls of the block as it stands: (name, range, default, what it does).
CONTROLS = [
    ("Voice", " / ".join(VOICE_LIST), DEFAULT_VOICE, "which bass; a parameter set, no cost"),
    ("Tone", "0-10", "5", "dark to bright: the tilt laid over the string's own partials, and the low-pass, x0.6 to x1.6"),
    ("Level", "%+.0f..%+.0f dB, 0.5 dB steps" % (LEVEL_MIN_DB, LEVEL_MAX_DB), "0 dB", "output level"),
    ("Poly", "0-10", "0", "0 one bass note at a time (the lead); up to 10 = every other note too, at (Poly/10)^2"),
    ("Range", "80-330 Hz", "200 Hz", "only the guitar below this feeds the bass (200 Hz = bass notes up to G2)"),
    ("Octave -1", "-inf..+6 dB", "0 dB", "level of the bass voice proper"),
    ("Octave -2", "-inf..+6 dB", "off", "a plain sine two octaves down"),
    ("Comp", "0-10", "5", "one-knob compressor"),
    ("Attack", "0-50 ms", "by voice (4-25 ms)", "softens the start of each note"),
    ("Sustain", "0-10", "5", "holds the note as the guitar decays"),
    ("Drive", "0-10", "0 = off", "saturation after the sum; off by default, bypassed at 0"),
    ("Threshold", "-70..-30 dB", "-50 dB", "the bass is silent below this input level"),
    ("Amp", "off / on", "on", "bass amp curve"),
    ("Cab", "off / on", "on", "bass cabinet"),
]
