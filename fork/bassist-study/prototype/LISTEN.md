# Guitar-to-bass prototype, version 6 (read first), version 5 below

v5 was heard: a considerable improvement, but in the side-by-side examples
the note rang on too long after its attack, and the bass came late. v6 works
on both. Nobody has heard v6; the numbers below are measures, not a verdict.

    python -I fetch_strum.py [dir]         # extra real strumming: 4 six-string takes, 4 twelve-string excerpts
    python -I tour6.py <dir>               # the narrated stereo file, 2 min 40 s (macOS)

What was found (measured, `local/suboct-v6/STATE.md` has the working notes):

- **Why the note rang on.** A guitar string is flatter than a plucked bass: the
  level after the peak, 100 / 200 / 400 ms, re the peak: real upright E string
  -7 / -12 / -18 dB, A string -5.5 / -8 / -14, an electric bass riff -2.4 / -5 /
  -16; the guitar itself -1.5 / -2.9 / -5.1 (chords -1.5 / -1.7 / -2.6); v5 -1.3 /
  -2.7 / -4.9. v5's plucked shape (450 ms to a floor of 0.3) was too slow, and
  on lines the Comp (4:1) undid the fall of what was left, on chords the
  Sustain hold (2.3 s, up to +13 dB) did. It is not the 30 ms ring-out of the
  note that lost the lead: 150 ms after the string stops, the bass is 17-19 dB down.
- **Why the bass was late.** The bank (a band-pass per note, 41-51 ms to half of a
  note's peak by the measure below) is nearly all of it; the band's PHASE is
  right long before its LEVEL is. v6 gives the attack the input's own fast
  level until the band has filled (BLOCK.md, section 5).
- **Does the late peak make the sustain seem longer? No, not by itself.** With
  the fast level off and every other v6 stage on, the peak is at 74 ms after the
  stroke, with it on 64 ms, and the fall levels measured from the peak do not
  change (-2.8 / -4.9 / -9.2 against -2.9 / -5.6 / -7.7). The fall itself had to
  change (shape, Comp order, hold): that is the Sustain knob.

## 7. v6: numbers, one table, same measure for v4, v5 and v6

Latency = ms from the stroke to half of the note's own peak (not the old
"against the steady level of a sine", which favours a voice that decays), median
over the strokes of each group. The 12-string excerpts have no annotation: their
strokes are the broadband onsets of the input (`strum.py`), so their latency and
fall are cruder. 12-string excerpts were chosen by a rhythm measure, not by ear;
whether each is a strum or a picked pattern is not confirmed. Fall = level 100 /
200 / 400 ms after the peak, dB, median. Steps = 10 ms frames with a step in the
voice, per take (clicks, the `clk` of the sweeps). Accent spread = standard
deviation of the strokes' levels in dB, median over the takes (max in brackets).

| | v4 | v5 | v6 medium (default) | v6 short | v6 long |
|---|---|---|---|---|---|
| latency, 7 test takes | 50 | 55 | 40 | 36 | 38 |
| latency, 4 six-string strums | 53 | 58 | 40 | 35 | 34 |
| latency, 4 twelve-string excerpts | 84 | 83 | 65 | 50 | 62 |
| single pluck 82 / 110 / 147 / 185 Hz | 47 / 39 / 48 / 66 | 58 / 48 / 102 / 48 | 47 / 47 / 48 / 40 | 47 / 40 / 39 / 38 | 47 / 48 / 48 / 48 |
| fall, 7 test takes | -2.2 / -3.8 / -6.7 | -1.3 / -2.7 / -4.9 | -2.9 / -5.6 / -7.7 | -5.6 / -8.4 / -11.9 | -1.5 / -2.5 / -4.4 |
| fall, six-string | -2.5 / -4.5 / -4.8 | -1.6 / -3.1 / -6.4 | -4.3 / -7.5 / -10.3 | -6.7 / -10.9 / -11.0 | -1.7 / -3.1 / -5.4 |
| fall, twelve-string | -4.0 / -6.5 / -2.9 | -1.8 / -3.9 / -3.8 | -6.2 / -6.2 / -4.5 | -7.7 / -8.0 / -6.9 | -2.2 / -3.1 / -1.9 |
| lost notes: ringing line / one string | 8 / 2 | 3 / 0 | 3 / 0 | 5 / 0 | 4 / 0 |
| strokes with a weak bass (7 + 4 + 4 takes) | 1 + 0 + 1 | 2 + 1 + 3 | 3 + 2 + 2 | 8 + 4 + 3 | 1 + 1 + 0 |
| steps per take, test takes (chords, rock, bossa Eb, bossa E, comp, low E, low Eb) | 0 1 0 0 0 0 0 | 1 2 0 0 0 0 1 | 3 1 2 0 1 0 1 | 3 2 3 0 2 1 3 | 1 0 0 0 0 0 0 |
| steps per take, six-string | 0 0 0 0 | 1 1 0 2 | 2 3 2 6 | 2 5 2 10 | 3 2 0 3 |
| steps per take, twelve-string | 1 0 2 0 | 0 0 1 0 | 1 4 1 3 | 2 5 1 4 | 1 1 0 0 |
| accent spread, test takes | 2.9 (3.8) | 2.3 (4.3) | 3.8 (7.3) | 4.9 (7.7) | 2.6 (4.2) |
| accent spread, six-string | 2.9 (3.2) | 2.8 (3.0) | 4.8 (5.6) | 5.7 (6.6) | 2.8 (3.2) |
| accent spread, twelve-string | 7.0 (10.3) | 6.2 (9.9) | 6.4 (8.6) | 6.8 (9.2) | 5.9 (8.3) |

Reference: the real upright's fall is -7 / -12 / -18, an electric bass -2.4 / -5 / -16:
medium is near the electric at 100 and 200 ms, short between the two; 400 ms is
still far above both because the guitar's own ringing and the Comp make it so.

What got worse than v5, with where to hear it:

- **Steps** (small discontinuities in the waveform): 0-6 per take at medium against
  0-2 in v5; most on the six-string `s6_rock142` (6) and the twelve-string
  `s12_dust` (4). It is the fast level handing over to the band's own level. The cap (4 times
  the lead band) and the 10 ms smoothing brought them down from 3-17 per take; with 3 ms
  and cap 12 the median latency would be 25 ms (15 faster) at 3-17 steps per take.
- **Accent spread** of the bossa Eb: 7.3 dB against 3.7 (v4 2.0); six-string rock
  4.8 against 2.8. The shape falls from each stroke, so strokes close together
  (the weaker ones after a strong one) sound weaker. Not caused by the cap: a
  cap of 3 gave 7.4 on the bossa Eb.
- **Lost notes on the ringing line** 3, as v5 (v4 8), but fragile: two borderline
  notes (0.97 s and 5.58 s) went from -6.9 / -7.2 dB of "bass in nobody's pitch"
  to -6.2 / -6.1 at the default, 0.1-0.2 dB under the -6 threshold that counts a
  note as lost (the hold, the 6 ms attack and the 250 ms body each add about half
  a dB, the 10 ms smoothing takes some back). Short and long give 5 and 4.
- **Weak strokes** 3 / 2 / 2 against 2 / 1 / 3 for v5; **short** has 8 / 4 / 3.
  Short's intended fall is counted as a weak bass by that measure too.
- **Latency of a plucked 110 Hz note** 47 ms against v4's 39 (and v5's 48).

- **Finger and Fretless have no plucked shape** (their floor is 1), so for them short
  and medium sound the same; only long adds the hold. Upright and Thump follow the
  three settings (checked: output finite, peak under 0.7 on a low-string take). The
  tour and the table use the Upright only.

The three settings of Sustain (the knob, 0-10): short = 0, medium = 5 (default),
long = 10, which is v5's shape and hold with the new attack.

# Guitar-to-bass prototype, version 5

Aim of this version: make it sound like a real bass. v3/v4's voice was a
fixed spectrum switched on and off, 20 dB darker than the string it came
from. v5 takes the level of each harmonic from the guitar's own partials,
plays one note at a time by default, and is judged against real bass
recordings.

What the block is, for the firmware and the app: **BLOCK.md**. Numbers:
METRICS.txt (`python -I measure.py`, about 10 minutes). Earlier notes are in
git history (v4 `5d198dc`, v3 `351998d`, v2 `ba79949`). Nothing here has been
auditioned by a person.

    python -I fetch_real.py <dir>          # real guitar (GuitarSet, CC BY 4.0)
    python -I fetch_real.py bass <dir>     # real bass (needs ffmpeg)
    python -I measure.py                   # writes METRICS.txt
    python -I render.py <dir>              # 60 wav files, one common gain
    python -I tour.py <dir>                # the narrated stereo file (macOS)

## 1. Real bass as the yardstick

Kept outside the repository with a `SOURCES.md`:

- **A pizzicato double bass**, single notes E1-B1 on the E and A strings:
  University of Iowa Musical Instrument Samples ("may be downloaded and used
  for any projects, without restrictions"). A microphone in an anechoic
  room: no pickup, no amplifier.
- **An electric bass riff** (P-style pickups): Wikimedia Commons, by ZngZng,
  CC BY-SA 4.0. A played riff: band energies can be read from it, decays
  per partial cannot; how it was recorded is not stated.
- Not found under a free licence: single DI notes of a fingered electric
  bass, a fretless, a muted flatwound.

## 2. The voice: the string's own envelopes

For a bass note at f/2 made from a guitar note at f, the bass's even
harmonics sit exactly where the guitar's partials are. For the lead note, a
lock-in per partial on a second decimated copy of the input (low-passed at
1.2 kHz) measures the levels of the guitar's partials 1 to 6. Bass harmonic
2k takes the level of partial k; the odd harmonics take the geometric mean
of their neighbours; the fundamental keeps the band's own envelope. The
phases still come from `cos(k phi/2)`, so it is pitch-locked and nothing of
the dry reaches the output. The Voice lays a static tilt, a pickup comb and
its EQ over that. The separate pluck and accent are gone: the attack is the
string's first partials.

### Does it now decay like a string? (METRICS.txt, "the bass as a string")

Decay of each harmonic in dB per second, a real E2 on the guitar (bass note
E1), harmonics 1 to 9:

| | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|
| guitar in (its partials 1-8) | -4 | -21 | -23 | -32 | -2 | -27 | -5 | -24 | |
| v4 upright | -3 | -5 | -5 | -2 | -4 | -2 | -5 | -12 | -10 |
| **v5 upright** | -5 | -5 | -10 | -15 | -15 | -17 | -18 | -17 | -17 |
| v5, fallback (one brightness follower) | -5 | -5 | -6 | -7 | -8 | -9 | -10 | -11 | -12 |
| v5, static table (v4's method) | -5 | -6 | -6 | -6 | -6 | -6 | -6 | -6 | |
| REAL upright, E1 | -4 | -9 | -18 | -15 | -11 | -10 | -21 | -26 | |

Upper harmonics (5-9) against lower (1-3), dB/s, two notes: v4 -2 / +2; v5
**-10 / -8**; fallback -5 / 0; static -1 / -1; the real upright -2 to -18
over six notes (median -10). **Yes: the output now shows the triangle, an
octave down.** v4 did not. The fallback is half-way and too bright.

It is not a copy of the guitar's decays: the guitar's own partials here fall
at -21 to -32 dB/s, v5's harmonics at -10 to -20. The sustain and the comp
hold the whole note up, and the 8 ms lock-in filters let neighbours in.

### Long-term band energies, dB re 20 Hz-8 kHz

| | 20-60 | 60-120 | 120-250 | 250-500 | 500-1k | 1k-2.5k |
|---|---|---|---|---|---|---|
| REAL upright, E string | -10 | -2 | -11 | -26 | -36 | -48 |
| REAL upright, A string | -8 | -4 | -8 | -30 | -44 | -49 |
| REAL electric bass riff | -17 | -3 | -10 | -11 | -10 | -12 |
| guitar in (low strings) | -28 | -4 | -3 | -14 | -20 | -34 |
| v4 upright | -8 | -2 | -10 | -25 | -41 | -63 |
| **v5 upright** | -9 | -4 | -5 | -22 | -45 | -72 |
| v5 finger | -17 | -4 | -4 | -17 | -35 | -60 |
| v5 fretless | -14 | -3 | -6 | -15 | -33 | -65 |
| v5 thump | -8 | -3 | -7 | -26 | -51 | -78 |

- The real upright is itself dark: -36 to -44 dB in 500 Hz-1 kHz. v4's
  upright was already close to it in the long-term spectrum; what it lacked
  was the movement. v5's upright is within 6 dB of the real E string up to
  500 Hz (120-250 Hz is 3-6 dB strong), 9 dB under it in 500 Hz-1 kHz, and
  25 dB under it above: part of what the first v5 had there was the steps.
- **The electric bass is out of reach above 500 Hz**: the riff has -10 dB
  there, v5 finger -35 dB. The block's top is the guitar's 6th partial (bass
  harmonic 12: 500 Hz for a low E). More would need more partials or the
  dry signal.

### Clean?

The gate of v3 (energy above the 5th harmonic after the attack, two-note
junk) is now read on REAL notes, since the levels come from the guitar:

| on two real E2 notes | above the 5th harmonic |
|---|---|
| v2 A, called distorted | -9.6 / -10.1 dB |
| v2 C, called acceptable | -18.5 / -18.3 dB |
| REAL upright (three notes) | -32 / -26 / -42 dB |
| v5 upright | -21.2 / -23.8 dB |
| v5 finger | -26.4 / -22.2 dB |
| v5 fretless | -17.2 / -18.8 dB |
| v5 thump | -24.3 / -26.5 dB |

All but the Fretless (1 dB over on one note) are under what was called
acceptable; two-note junk -39.6 to
-40.9 dB. Only the Upright has a real instrument of its kind to be compared
with; Finger, Fretless and Thump pass the gate but are not verified against
recordings.

## 3. One note at a time

Default Poly 0: only the lead sounds. It is taken at once when a band starts
to rise strongly (the lowest such band), confirmed 30 ms later, and the
previous note is released in 30 ms. Range defaults to 200 Hz (bass notes up
to G2, 9 bands).

The lead on the right note (the annotated lowest note, or its octave), real
takes:

| | slow chords E | strumming A | bossa Eb | bossa E | comping Bb | low strings E | low strings Eb |
|---|---|---|---|---|---|---|---|
| v4 | 81 % | 47 % | 91 % | 60 % | 91 % | 85 % | 85 % |
| v5, first render (`df5579b`) | 82 % | 47 % | 73 % | 57 % | 89 % | 81 % | 94 % |
| **v5** | 86 % | 65 % | 77 % | 60 % | 94 % | 86 % | 93 % |

**Strumming is better, not solved**: the root two thirds of the time. The
honest description stays "for lines and slow chords; on strumming it gives a
chord tone".

### What was wrong in the first render of v5, and the fixes

1. **Silent and late strokes.** A pick stroke splashes into the lowest bands
   for a few ms. The provisional lead ("the lowest band that rises") went
   there, to a band with no note, and could stay: the bass was missing or
   50-100 ms late. Now the provisional lead must be near the loudest band,
   the decision ignores it and weighs the lead from before the pluck, and a
   lead whose band is muted for 12 ms is given up.
2. **Steps at lead changes.** The old note's band fell back at once to the
   static voice. It now rings out for its 30 ms with the levels it had, the
   new one comes in over 5 ms, and the first ratios after a change have a
   floor.
3. **Muddled notes: the phase lock.** It kept each voice in phase with the
   dry guitar, for the mix the block had until v3. It turned voices over in
   their onset, one of them eight times in 60 ms. Without it the notes
   lost on the ringing line go from 5 to 3 and on the damped one from 1 to
   0, and the blur improves by 1 to 3 dB on both Eb takes and the comping
   and stays on the other four. It is off.
   Merging the split again does not need it on real takes (within 0.2 dB).

| real takes, v4 / first v5 / v5 | slow chords E | strumming A | bossa Eb | bossa E | comping Bb | low strings E | low strings Eb |
|---|---|---|---|---|---|---|---|
| blur, dB (lower = one clear note) | -10.2 / -14.0 / **-15.2** | -8.5 / -10.4 / **-12.9** | -12.6 / -13.5 / **-15.7** | -10.9 / -12.1 / **-13.4** | -12.1 / -13.1 / **-17.0** | -14.7 / -17.3 / **-18.3** | -16.9 / -14.8 / -16.5 |
| accent from stroke to stroke, std dB | 2.7 / 2.8 / **1.8** | 2.9 / 8.6 / 4.3 | 2.0 / 6.0 / 3.7 | 2.8 / 5.2 / 3.8 | 2.9 / 3.8 / **2.3** | 2.9 / 6.7 / **2.0** | 3.8 / 1.7 / **1.4** |
| 10 ms frames with a step in the voice | 0 / 11 / 1 | 1 / 14 / 2 | 0 / 5 / 0 | 0 / 12 / 0 | 0 / 6 / 0 | 0 / 3 / 0 | 0 / 3 / 1 |

(the player's own accent under 250 Hz varies by 2.0, 2.9, 3.4, 6.2, 2.6, 3.7
and 3.6 dB). Strokes that come out 10 dB or more too weak: 2 of 184 (v4: 1).
Synthetic line, notes lost of 25: ringing 8 / 10 / **3**, damped 2 / 3 /
**0**.

The step count is only valid for the dark voices (Upright, Thump): Finger
and Fretless have harmonics of their own up there.

The price, plainly:

- **The accent is still more uneven than v4 on fast strumming and on both
  bossa novas** (4.3 against 2.9, 3.7 against 2.0, 3.8 against 2.8 dB). On
  slow chords, comping and lines it is now more even than v4.
- **Latency of the voice is higher than v4's**, 10 % / 50 %: upright 28 / 51
  ms (v4: 21 / 32), finger 26 / 47 (20 / 28), fretless 32 / 56 (29 / 53),
  thump 21 / 31 (14 / 21). 1 to 8 ms of that came with these fixes. Shorter
  lock-ins or a faster entry did not bring it back.
- **Guitar notes over 200 Hz have no bass**: v4's Range was 250 Hz. In the
  bossa nova in Eb the notes at 209-229 Hz are missing. Range 250 costs 0.4 %
  of the DSP, puts the lead right 90 % of the time there instead of 78 %, but
  loses 6 notes of the ringing line instead of 3.

## 4. Level and cost

- At Level 0 the bass against the guitar at the input, real takes, median:
  -0.8 dB in 100 Hz-2 kHz, +3.8 dB full band, peak -1.8 dB. An input peaking
  at 0 dBFS gives -1.8 to -3.3 dBFS out, by voice.
- Cost at the default (Range 200, one note): 306 instructions per sample =
  4.3 % of the DSP at one cycle per instruction, 4.6-5.2 % with the measured
  1.16-1.5 (v4: 4.7 % at its default, 4.1 % at Range 200). The most (Range
  330, Poly on): 6.0 % (6.5-7.7 %), 769 of 907 words. An estimate: nothing of
  this has run on the unit.

## 5. Files (v5; v6's is the tour in section 7's header: `tour6.py`, 2 min 40 s, index in Portuguese beside it)

`emulador-de-baixo-v5.m4a` (stereo, 117 s), bass alone, with `times.txt`
beside it: a REAL double bass E, then ours at the same pitch (v5, then v4); a
real A and ours; then the same bars in v4 and v5 at the same RMS: low
strings, fast strumming, bossa nova (also at Range 250), slow comping; then
guitar on the left and bass on the right: chords, and a line on the low
strings. Checked on the encoded file: no clipped sample (peak -1.0 dBFS), no
silence over 0.6 s, the channels differ only in the last two takes.

`render.py`: 01-28 the seven real takes (guitar, v3, v4, v5); 30-38 the
voices; 40-44 Tone; 46-48 the static table, the fallback, Range 250; 52-59
Poly; 60, 62 Drive, amp and cab off; 70-79 synthetic.

## 6. Still open

- Strumming (section 3).
- A bright electric bass (section 2).
- The wider bank (+-13 Hz, 10 ms faster, fewer bands): 2 of 25 lost on the
  synthetic overlapping line with every note sounding, against 11, blur on
  real chords within 0.2 dB. Not adopted without his ear on v5 first; the best
  candidate against the latency.
- A real piezo signal has not been tried. A real 12-string has, in v6, only as 4 excerpts (three recordings, CC0 / public domain) from one player, home recordings, chosen by a measure and not by ear (`strum.py`).
