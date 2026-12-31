# The guitar-to-bass block (prototype v6): what the firmware and the app implement

Source of truth for behaviour: `suboct.py` (the function `suboct`, the tables
`VOICES` and `CONTROLS`, and `cost_model()`). This file restates it for the
implementation: I/O, controls, the signal flow with the cost of each stage,
what must be in the kernel and what is a stock member after it, memory, and
every knob's conversion to the coefficient the kernel uses.

Status: v5 was heard by the owner: a considerable improvement, but the note
rang on too long after its attack and the bass came late. v6 (this file)
answers both and has not been heard yet: the attack's level comes from the
input's own fast level (section 5, "The attack and the shape"), and Sustain
now sets how long the note rings, the plucked shape and the hold together
(section 8): short, medium (default), long (what v5 did). The tracker, Level
and the bass-only output are as accepted in v3/v4.

## 1. What it is

- Mono in, mono out. **The output is the bass alone**: no dry path, no Mix,
  no Polarity. The block is meant for one side of a split.
- **Bypass, to decide:** a bypassed block passes its input, so on a split it
  would send the guitar down the bass path. It needs a block kind that mutes
  when off, or the documentation must say to bypass the path, not the block.
- **What it is for:** single-note lines and slow chords. On fast strumming
  it gives one chord tone, the root about two thirds of the time (section 9).
- Latency, one measure for every version: milliseconds from the stroke to
  half of the note's own peak. On real strokes (median over seven GuitarSet
  takes; the stroke is found from the guitar's own low end): v4 50, v5 55,
  v6 40. On a single plucked note from silence (82 / 110 / 147 / 185 Hz):
  v4 47 / 39 / 48 / 66, v5 58 / 48 / 102 / 48, v6 47 / 47 / 48 / 40. The bank
  alone gives 41-51 ms by this measure: it is nearly all of v4's figure, and
  a wider bank that is faster loses notes (rejected). The older "32 ms" of
  v4 was read against the steady level of a sine, which favours a voice that
  decays; it is not used any more. Nothing is delayed on purpose.
- If the two sides of the split are merged again, guitar and bass add as
  powers (within 0.7 dB in 60-400 Hz on five real takes, either polarity;
  the worst 0.2 s loses 2.3 dB).

## 2. Limits of the unit that shape it

| Limit | Consequence here |
|---|---|
| 16 samples per call at 48 kHz, decimation by 8 | two decimated samples per call; "@fs/8" runs twice per call |
| 32-bit float, denormals flush to zero | no special handling in the one-poles |
| 907 data words per instance | 17 bands at most; **Range stops at 330 Hz** (section 7) |
| about 650 instructions, 60 data words of kernel | EQ, amp, cab, Level and all knob conversions are outside the kernel |
| no division per harmonic per sample | the static shapes are tables refreshed at control rate; the lead's 5 level ratios take ONE division (a reciprocal, then multiplies) per decimated sample, and can be refreshed once per call instead |
| rsqrt seed unmeasured | counted as seed + 2 Newton steps (10 instructions): 2 per band, and 11 for the lead, per decimated sample |
| 1.16-1.5 cycles per instruction measured | costs are given at 1.0 and as that range |
| knob labels of 8 characters, about 15 knobs | section 3: 14 knobs |

Bands by Range (centres 72, 85, 100.4, then every 16 Hz):

| Range | 120 | 160 | 200 (default) | 250 | 280 | 300 | 330 (top) |
|---|---|---|---|---|---|---|---|
| bands | 4 | 7 | 9 | 12 | 14 | 16 | 17 |

## 3. Controls

| Label | Type | Range | Default | What it does |
|---|---|---|---|---|
| Voice | list | Upright / Finger / Fretless / Thump | Upright | which bass: a set of constants (section 5), no cost |
| Tone | float | 0-10 | 5 | dark to bright: the tilt laid over the string's own partials, and the low-pass |
| Level | float | -40..+18 dB, 0.5 dB steps | 0 dB | output level (section 6) |
| Poly | float | 0-10 | 0 | 0 = one bass note at a time; above, the other notes too, at (Poly/10)^2 |
| Range | float | 80-330 Hz | 200 Hz | only the guitar below this feeds the bass (200 Hz: bass notes up to G2) |
| Oct -1 | float | -60..+6 dB | 0 dB | level of the bass voice proper |
| Oct -2 | float | -60..+6 dB, off at the bottom | off | a plain sine two octaves down |
| Comp | float | 0-10 | 5 | one-knob compressor |
| Attack | float | 0-50 ms | by voice | softens the start of each note |
| Sustain | float | 0-10 | 5 | how long the note rings after its attack: 0 short, 5 medium, 10 long (= v5); the plucked shape and the hold together (section 8) |
| Drive | float | 0-10 | 0 = off | saturation after the sum; bypassed at 0 |
| Thresh | float | -70..-30 dB | -50 dB | the bass is silent below this input level |
| Amp | on/off | | on | bass amp curve |
| Cab | on/off | | on | bass cabinet |

Removed since v4: Pluck (the attack is now the string's own). "Attack by
voice": selecting a Voice sets Attack to that voice's value (6 / 6 / 25 /
4 ms; the Upright's was 10 in v5); the knob then edits it.

## 4. Signal flow, cost per stage, and where each stage lives

Instructions per INPUT sample at the default (Range 200 Hz: 9 bands; Poly
0), at 1.0 cycle per instruction except biquads, which are measured on the
unit (8.2 cycles each, from Simple EQ 1.31 % and 10 Band Graphic 1.92 %;
1.05 % for a block that does nothing; 93.75 cycles = 1 %).

**(1) In the kernel** (needs the input, or sits between decimated stages):

| Stage | Rate | Per unit | Per input sample |
|---|---|---|---|
| Range low-pass, 4th order (2 biquads); also the anti-alias filter | fs | 16.4 | 16.4 |
| Second path: low-pass 1.2 kHz, 4th order (2 biquads, fixed), for the lead's partials | fs | 16.4 | 16.4 |
| Decimate both by 8; DC blocker (one-pole high-pass 30 Hz) and gate detector on the first | fs/8 | 7 | 0.9 |
| Bank: 9 bands x 3 complex one-poles (4 mul + 2 add each) | fs/8 | 18 per band | 20.3 |
| Magnitude and halving: A = sqrt(I^2+Q^2), c = s sqrt((1 + I/A)/2), sign bit toggled at each phase wrap (2 rsqrt) | fs/8 | 31 per band | 34.9 |
| Sign coupling with the neighbour band | fs/8 | 6 per band | 6.8 |
| Onset detector, brightness and body envelopes | fs/8 | 16 per band | 18 |
| **The attack (v6):** fast level of the input with its stroke trigger, two one-poles, cap at the lead band, max with the band's own level, one clock for the shape | fs/8 | 3 one-poles + 18 | 3 |
| Peak select with 3 dB hysteresis, smoothed weight | fs/8 | 9 per band | 10.1 |
| Lead bookkeeping: level before the pluck, role gain | fs/8 | 8 per band | 9 |
| Envelope: Attack, Sustain, body, role, sum | fs/8 | 12 per band | 13.5 |
| Lead decision (per pluck, spread over calls) | fs/8 | 12 | 1.5 |
| **Lead voice, once:** u^k for k = 2..6 (5 complex multiplies), 6 lock-ins (x2 times u^k, two complex one-poles each) | fs/8 | 90 | 11.3 |
| ... magnitudes of the 6 (rsqrt each), ratios to the first (1 reciprocal), 5 geometric means (rsqrt each) | fs/8 | 164 | 20.5 |
| ... 12 harmonics by T(j+1) = 2cT(j) - T(j-1), each times its shape and its level | fs/8 | 46 | 5.8 |
| Release voice (Poly 0 only): the note that lost the lead, 12 harmonics with the 12 levels it had | fs/8 | 46 | 5.8 (0 at Poly > 0) |
| Static voice of every other band, ONLY when Poly > 0: 8 harmonics | fs/8 | 29 per band | 0 (32.6 at Poly > 0) |
| Comp: gain from the sum of the band envelopes (1 div, 2 rsqrt) | fs/8 | 35 | 4.4 |
| Linear-interpolating upsampler | fs | 3 | 3 |
| Reconstruction low-pass, elliptic 4th order at 2.6 kHz (2 biquads, fixed) | fs | 16.4 | 16.4 |
| Tone low-pass (1 biquad) | fs | 8.2 | 8.2 |
| Drive, only when on: 3 biquads, gain, bias, clip, cubic, DC block | fs | 35.6 | 0 (35.6 on) |
| **Kernel total** | | | **223** |

**(2) Stock members after the kernel:**

| Stage | Per input sample |
|---|---|
| Voice EQ: 2 biquads, by Voice | 16.4 |
| Amp curve: 4 biquads, fixed (HP 35 Hz Q 0.707; low shelf 90 Hz +3 dB; peak 500 Hz Q 0.7 -3 dB; peak 2 kHz Q 0.8 +3 dB) | 32.8 |
| Cab: 4 biquads, fixed (HP 60 Hz Q 1; peak 2.3 kHz Q 1.5 +3 dB; LP 3.8 kHz Q 0.54; LP 3.8 kHz Q 1.31) | 32.8 |
| Level (with the voice's trim) | 1 |
| **Total** | **83** |

| Setting | bands | instructions | at 1.0 | with 1.16-1.5 | memory (words) |
|---|---|---|---|---|---|
| **default: Range 200, one note** | 9 | 306 | **4.3 %** | **4.6-5.2 %** | 497 |
| Range 200, Poly > 0 | 9 | 333 | 4.6 % | 4.9-5.6 % | 545 |
| Range 250, one note | 12 | 343 | 4.7 % | 5.1-5.8 % | 560 |
| Range 250, Poly > 0 | 12 | 381 | 5.1 % | 5.5-6.4 % | 632 |
| Range 330, Poly > 0: the most | 17 | 462 | 6.0 % | 6.5-7.7 % | 777 |
| default + Drive | 9 | 342 | 4.7 % | 5.0-5.6 % | 497 |
| default + Oct -2 | 9 | 324 | 4.5 % | 4.8-5.5 % | 497 |
| default, Amp and Cab off | 9 | 240 | 3.6 % | 3.9-4.5 % | 497 |

The lead voice costs 43 instructions per sample (with the release voice) plus
the second path's two biquads: 0.64 % at 1.0. Its levels (the 164-instruction
row) change slowly: computed once per call instead of twice, it is 33.

The cheaper fallback that was measured: one brightness follower (the
guitar's 250 Hz-1.2 kHz against the lead band) setting one roll-off for all
harmonics: 1 biquad, a follower and a division, 0.17 % with the 12
harmonics. It does not give a decay per partial (section 5) and was not
kept.

**Cut list**, if room is needed: Oct -2 (0.2 % when on, and a sign bit and
an rsqrt per band); Drive (0.4 % when on, 3 biquads of kernel); Poly (the
static voice: 0.35 % at 9 bands, 0.66 % at 17, and 8 words a band); each
band 0.14 % at 1.0 (0.17-0.22 % with the measured factor); the lead's
partials 6 -> 4 (bass harmonics to 8): about 0.15 %; Amp + Cab 0.7 %.

## 5. The voice

### The lead (the one note that sounds at Poly 0)

With `c = cos(phi/2)` and `u = exp(-j phi)` of the lead band (u = conj(z)/A),
and `x2` the second decimated path:

    partial k = 1..6 of the guitar note:
        P1_k += g (x2 * u^k - P1_k);   P2_k += g (P1_k - P2_k)      g = coef(8 ms)
        r_k = min(|P2_k| / max(|P2_1|, 0.35 A), 4);   r_1 = 1       A = level of the lead band
    levels of the bass harmonics j = 1..12:
        w_1 = 1;   w_(2k) = r_k;   w_(2k+1) = sqrt(r_k * r_(k+1))
    T_1 = c;  T_(j+1) = 2 c T_j - T_(j-1)
    u_lead = sum over j of sign_j * V_j * w_j * T_j
    out = u_lead * env * weight * role * (floor + (1 - floor) * body)

- When the lead moves to a band that is not a neighbour (another note), P1
  and P2 are cleared: the new note's harmonics rise with its own partials.
- The note that lost the lead keeps sounding for its 30 ms release with the 12
  weights `sign_j V_j w_j` it had at that moment (the release voice: one slot;
  of two quick changes the louder note keeps it). At Poly 0 no other band has
  a voice. Without this, every lead change was a step in the waveform.
- The floor 0.35 A in r_k matters only just after the lock-ins are cleared,
  when all six are equally small and their ratios mean nothing.
- `sign_j` = + + - - + + - - + + - - (spreads the peaks of the waveform).
- `V_j`, the static shape, 12 numbers for the lead band, recomputed when
  the lead band, Voice or Tone changes (12 divisions, at control rate):
  `V_1 = h1`; for j >= 2, `V_j = 1/(1 + (j f/fl)^2)` times the comb
  `|sin(j pi q)| / |sin(pi q)|` when the voice has a pickup position q;
  `f` = lead band centre / 2; `fl` = the voice's `lead_hz` times the Tone
  factor.
- The bass's fundamental follows the lead band's own envelope; every higher
  harmonic follows the guitar partial it sits on. Nothing of the input
  reaches the output except as these 6 slowly varying levels.

### The attack and the shape (v6)

- **The attack's level.** The lead band fills slowly (its phase is right long
  before its level is), which is most of the bank's 41-51 ms. Once the lead is
  known, the lead's level is `max(band level, fs)`, with `fs` the input's fast
  level (the gate's detector) times `FAST_LEVEL` 0.8, held in a `fast` that
  decays over 25 ms, smoothed by two one-poles of 10 ms, and never above
  `FAST_CAP` 4 times the lead band's own level. A stroke is an input level over
  1.3 times its own 40 ms average, 90 ms after the last one. The cap and the
  10 ms keep the fast level from sounding the old note's band when the stroke
  is a note over Range (steps in the output per take: 3 / 1 / 2 / 0 / 1 / 0 / 1;
  with cap 12 and 3 ms they were 4-12).
- **One clock for the shape.** The plucked shape (`body`, section 8) opens with
  the stroke (4 ms) and starts to fall right after it, not when the band has
  filled; with no stroke seen (a hammer-on) it opens at the band's onset.
- **The shape after the Comp.** The Comp's detector sums the band levels
  WITHOUT the shape and its gain is applied, then the shape: the 4:1 Comp no
  longer undoes the fall of a line.
- **Cost:** 3 instructions per input sample (0.03 %), 8 state words.

### Every other band (Poly > 0 only): the static voice of v4

    u = sum over k = 1..8 of sign_k * E_k * (S_k + (1 - S_k) * b^(k-1)) * T_k

`E_k = 1/(1 + (k f/fe)^2)` (divided by its value at k = 1, times the comb),
`S_k = s^(k-1)`, `b` the band's brightness: toward 1 while the band's level
is over 1.4 times its own 40 ms average, toward 0.45 while over 1.15 times,
otherwise decaying. One table of 8 per band.

### Constants by voice

| | Upright | Finger | Fretless | Thump |
|---|---|---|---|---|
| lead: tilt corner fl (Hz), fundamental h1 | 300, 1.3 | 1100, 1.0 | 600, 1.0 | 220, 1.3 |
| pickup position q | none | 0.16 | 0.20 | none |
| body decay (ms), floor, at Sustain 10 (at 5: x0.56) | 450, 0.30 | none (floor 1) | none | 170, 0.12 |
| Attack (ms) | 6 | 6 | 25 | 4 |
| Tone low-pass at Tone 5 (Hz) | 1100 | 2400 | 1400 | 800 |
| EQ biquad 1 | peak 110 Hz Q 0.8 +3 dB | peak 200 Hz Q 0.8 +2 dB | peak 450 Hz Q 1.2 +3 dB | peak 90 Hz Q 0.9 +3 dB |
| EQ biquad 2 | high shelf 900 Hz -4 dB | peak 900 Hz Q 0.9 +2 dB | high shelf 1.5 kHz -3 dB | high shelf 600 Hz -6 dB |
| trim (dB) | -2 | -11 | -9 | +1 |
| static voice (Poly): fe (Hz), floor s | 130, 0.72 | 205, 0.80 | 195, 0.85 | 130, 0.45 |
| static voice: brightness decay / rise (ms) | 160 / 2 | 260 / 2 | 700 / 60 | 70 / 2 |

Only the Upright has been compared with a real instrument of its kind
(section 9).

## 6. Level

- Range -40..+18 dB in 0.5 dB steps, linear in dB, default 0 dB. A gain
  after everything (a stock member), with the voice's trim.
- At 0 dB, on seven real guitar takes, the bass against the guitar at the
  block's input (median): -0.8 dB in 100 Hz-2 kHz, +3.8 dB full band, peak
  -1.8 dB (highest +1.3).
- Headroom: the block computes in float and nothing inside clips while
  Drive is off. With the input peaking at 0 dBFS the output peaks at -1.8 to
  -3.3 dBFS at Level 0, by voice. **From Level +1.8 dB a full-scale input can
  go over full scale.**
- An input 24 dB quieter gives an output 13 to 20 dB quieter.

## 7. Memory per instance

| What | Words |
|---|---|
| per band: bank state 6, phase/sign 2, sign coupling 1, onset/brightness/body 3, peak select 2, lead 3, envelope 2, Oct -2 2 | 21 |
| per band, only if Poly is kept: static table E_k | 8 |
| lead voice: lock-ins 6 x 4, shape V_j 12, voice constants 20 | 56 |
| kernel biquads: Range 2, second path 2, reconstruction 2, Tone 1, Drive 3 (state and coefficients) | about 75 |
| Poly 0: weights of the lead and of the released note, 2 x 12 | 24 |
| comp, gate, DC, upsampler, lead logic | about 15 |
| knobs and their converted values | about 145 |

Default (9 bands, Poly 0): about 497. Range 330 with Poly: about 777 of 907.

## 8. Knob to coefficient, closed forms

`fd` = 6000 Hz (the decimated rate). `lin(x)` = 10^(x/20). For a time
constant tau in ms, the one-pole coefficient is
`coef(tau) = 1 - lin(-8.686 / (tau * 6))` (that is 1 - exp(-1/(tau fd/1000))).

| Knob | Kernel value | Conversion |
|---|---|---|
| Range f | 2 biquads; which bands run | w = 2 pi f/48000; sw = w - w^3/6; cw = 1 - w^2/2 + w^4/24; for Q = 0.5412 and 1.3066: al = sw/(2Q), a0 = 1 + al, b0 = b2 = (1 - cw)/(2 a0), b1 = (1 - cw)/a0, a1 = -2 cw/a0, a2 = (1 - al)/a0. Band k runs if centre_k <= 1.03 f |
| Tone t (0-10) | m; Tone biquad; shapes | m = 0.6 * (8/3)^(t/10); Tone low-pass at tone_hz * m, Q 0.7071, same formulas with sw = w - w^3/6 + w^5/120, cw = 1 - w^2/2 + w^4/24 - w^6/720 (w up to 0.5); fl = lead_hz * m and fe = env_hz * m, shapes as in section 5 |
| Voice | constants of section 5 | 4-way select |
| Poly p (0-10) | g_other | (p/10)^2; 0 = the static voice is not computed |
| Oct -1, Oct -2 (dB) | g1, g2 | lin(dB); bottom of the range = 0 |
| Comp c (0-10) | thr, makeup | thr = lin(-10 - 2.6 c); makeup = lin(0.3 * (10 + 2.6 c)); gain = r^0.75 with r = thr/max(env, thr), done as sqrt(r) * sqrt(sqrt(r)); attack coef(1), release factor 1 - coef(150); c = 0 bypasses |
| Attack a (ms) | ca | coef(a); a = 0 gives 1 |
| Sustain s (0-10) | body ms, body floor, hold h | k = s/10. The voice's shape is scaled: body ms x m, floor x f, (m, f) = (0.27, 0.60) at k = 0, (0.56, 1) at 0.5, (1, 1) at 1, straight lines between; a floor of 1 stays 1. Hold h = 0.5 max(0, 2k - 1): release factor 1 - coef(300 + 4000 h), cap lin(6 + 14 h); none at k <= 0.5. Upright: 0.5 = 252 ms, floor 0.3; 1.0 = 450 ms, 0.3, hold 2.3 s up to +13 dB (v5's default) |
| Drive d (0-10) | g, out | g = lin(4 + 2.6 d); out = 1/(1.5 g^0.35); d = 0 bypasses the stage |
| Thresh (dB) | thr | lin(dB); opens at thr, closes at thr/2 |
| Level (dB) | gain | lin(dB + trim of the voice), outside the kernel |

Fixed, in the kernel: the second path's low-pass (Butterworth 4th order at
1200 Hz: two biquads, Q 0.5412 and 1.3066, constants); the lock-in
coefficient coef(8); the ratio ceiling 4.

Fixed time constants (ms, at fd): gate release 30; onset average 40; band
weight 1.5 up / 8 down; role 5 up (1.5 at Poly > 0) / 30 down (this is the release of the
previous note); level before the pluck 80; sign-coupling correlator 10; the lead is taken at once at a
pluck and confirmed 30 ms later; no second pluck within 200 ms.

Fixed thresholds: new note 1.4, struck again 1.15, strongly rising 1.8
(times the 40 ms average); peak-select hysteresis 3 dB; a band can lead if
its strength (itself plus half its stronger neighbour) is over 0.3 of the
strongest; plucked if over 1.3 times its level before; a single plucked
note takes the lead from a lower one that still sounds only under 140 Hz;
the lead is given up under 0.1 of the strongest.

Three rules keep the lead off a band that holds no note (a pick stroke
splashes into the lowest bands for a few ms; a lead there is a silent or
late bass note): the provisional lead must be over 0.7 of the strongest
band; the decision 30 ms later weighs the lead from BEFORE the pluck, not
the provisional one; and a lead whose band the peak select has muted for
12 ms is given up for the lowest sounding band over 0.3 of the strongest.

**No phase lock.** Versions 1 to 4 kept each voice in phase with the dry
guitar by turning its sign over in the onset. With no dry path it has no
use, and it turned the same voice over up to eight times in 60 ms.

The bank's poles and gains are constants: 3 complex one-poles per band,
Butterworth, half width 10 Hz at -3 dB, centres as in section 2, unity gain
at the centre times 2. `design_bank()` in `suboct.py` gives them.

## 9. What is measured, and what is not right yet

(METRICS.txt; LISTEN.md has the reading.)

- The lead voice's harmonics decay each at its own rate, faster the higher,
  as the input string's do; v4's all decayed alike. Against a real pizzicato
  double bass the Upright's long-term spectrum is within about 5 dB in every
  band up to 1 kHz.
- The block's top is the guitar's 6th partial (bass harmonic 12): about
  500 Hz for a low E, 750 Hz for an A. A bright electric bass has 20-35 dB
  more above 500 Hz than any voice here; that cannot be reached without
  more partials (cost) or letting the dry through.
- v6 against v5 on the seven GuitarSet takes (LISTEN.md, section 7 has the
  table with the extra 6- and 12-string takes): level 100 / 200 / 400 ms after
  the peak, median: v5 -1.3 / -2.7 / -4.9; v6 medium -2.9 / -5.6 / -7.7, short
  -5.6 / -8.4 / -11.9, long -1.5 / -2.5 / -4.4 (a real upright E string:
  -7 / -12 / -18; an electric bass riff -2.4 / -5 / -16). Worse than v5:
  steps (0-6 per take against 0-2), strokes with a weak bass (3 against 2 in
  the seven takes at medium, 8 at short), the accent spread of the bossa Eb
  (7.3 dB against 3.7: the shape falls on strokes of uneven spacing), and two
  notes of the ringing line pushed 0.4-1.5 dB over the "lost" threshold by the
  faster fall (3 lost at the default, as v5).
- The lead is the right note (the lowest sounding one or its octave) about
  77-94 % of the time on lines, slow chords and a bossa nova, 60 % on a
  faster bossa nova and 65 % on strumming. With one note at a time, a wrong
  lead is a wrong note.
- Guitar notes above Range have no bass at all: at the default a melody over
  G3 (196 Hz) is silent. Range 250 brings them back for 0.4 % of the DSP.
- Notes a 2nd to a 4th apart ringing together in the bottom octave are not
  separated (unchanged since v2).
