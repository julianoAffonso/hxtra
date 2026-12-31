# Why the emulated bass does not sound like a bass: findings (study round of 2026-12-23)

**Nobody has listened to anything in this document.** It was written by an agent that cannot hear. Everything below is a
measurement on audio files or a guess, and each is labelled. The audio for the owner's ears is `tour/emulador-vs-baixo.m4a`
(index in Portuguese: `tour/indice.txt`).

Resumo em português (3 linhas): o que mais deve soar errado, em ordem: (1) nas batidas de rock o bloco toca outra nota (um
baixo mais grave que o acorde) em 36 a 43 % das batidas de duas gravações; (2) o corpo da nota chega 20 a 40 ms depois do de
qualquer baixo de verdade e o começo não tem o "estalo" do dedo (acima de 700 Hz há 14 a 17 dB a menos que num baixo de dedos
ou contrabaixo); (3) a altura da nota oscila nos primeiros 100 ms mais que a do próprio violão. O resto (altura estável, graves,
acentos) está perto.

## 0. What was done, so the numbers can be judged

- **Matched pairs.** For 15 takes (7 GuitarSet test takes, 4 more GuitarSet 6-string strums, 4 excerpts of 12-string home
  recordings: 539 events) the bass part is a list of events (stroke time, note one octave down, until the next stroke).
  6-string takes: from the annotation, "the lowest note sounding at each stroke, under 200 Hz". 12-string (no annotation): the
  notes the block itself plays, so for those the pairs say nothing about whether the block is *right*, only how it sounds.
  Each part is played by (a) real single notes assembled into the line, one note at a time, the old one faded in 35 ms when
  the next starts: Iowa double bass pp/mf/ff (layer picked by the stroke's level) and FreePats Yamaha RBX electric bass, fingers
  and pick (CC0, one layer only); (b) the block v6 (`suboct.py`, defaults); (c) the guitar itself as reference.
  **The real lines are my assembly, not a performance:** damping, accents and the release of each note are what I set, so I use
  the real lines for attack, spectrum, rise and decay of notes, not for note endings.
  The real bass starts at the stroke; the block starts when it can. That is the point (the block is late), and it is also why
  the tour's real clips sound "tighter".
- Sources of the real audio (all in `data/*/SOURCES.md`, licences checked there): Iowa double bass (pp, mf, ff, E/A/D strings);
  FreePats electric bass (CC0, finger and pick); "The Light caught by the Stone" bass stem (CC BY 4.0, a played dub line, 542 notes).
- Measures are in `tools/suboct/study_lib.py`, `study_events.py`, `study_scripts/` (worktree, branch sub-octave).
  Frames of 50 ms cannot tell E1 from F1 (20 Hz resolution): I did not use spectral note matching for timing.
  Where a measure is biased, the same bias is on every signal, so only differences between signals mean anything.

## 1. Ranked differences (by how audible I expect them; the ranking is a guess, the numbers are measured)

| # | Difference | Measured | Expected audibility (guess) |
|---|---|---|---|
| 1 | **A different note on strums** | on the 4 six-string strum takes plus the rock take, the lead is the wrong note (not the lowest sounding at the stroke, not its octave) 43 % (rock_A), 23 % (rock117), 18 % (rock142), 3 % (rock90); the sticky "lower note still rings" rule is NOT the cause (see 4.2). 26 of 34 wrong notes are *below* the target, 15 of them 5-7 semitones: the block plays E1 under an A chord (the unplayed low E string in the pickup), a root the player never played | very high when it happens: a wrong note is heard at once. Only strums. Slow chords, lines, comping, bossa: 80-100 % right |
| 2 | **Late body, soft start** | time from the stroke to half of the note's own harmonics 1-4 (same band-passes for all, so biased the same): v6 **59 ms** (fast notes 54), upright 41, e-finger 27, e-pick 18, the guitar's own fundamental 11. The block is 20-40 ms behind any real bass and ~45 ms behind its source. Its envelope also has two stages (a quick rise to about -10 dB, then a swell to its peak at a median 132 ms on 150-500 ms notes; the guitar's own fundamental peaks at 210 ms on those, so most of the swell is the guitar's) | high on fast and repeated notes: a note of 120 ms has its body in the last third, and every stroke sounds behind the beat (owner's own "the bass comes late", v5) |
| 3 | **No pluck or finger attack, nothing above ~700 Hz** | 700-3000 Hz against 25-450 Hz: first 30 ms upright -34 dB, e-finger -30, e-pick -15, **v6 -48**; 100-200 ms: -46 / -34 / -18 / **-55**. In 1/3-octave bands re the 25-450 Hz energy (first 50 ms) v6 is within about 3 dB of the e-finger up to 200 Hz and has 2-6 dB MORE than it at 250-400 Hz (6-12 dB more than the upright), then 800 Hz -48 (finger -33, upright -38), 1 kHz -59 (-40/-43), 2 kHz -81 (-51/-52). A real *played* dub bass is as dark as v6: 800 Hz -53, 1 kHz -59, 2 kHz -74. So this is "dull" only against a bass with some string/finger noise; a dark bass does not have it | medium to high against a finger or pick bass, nil against a dark flatwound or dub tone. The earlier claim "20-35 dB more above 500 Hz than any voice" came from one bright pick riff: true for the pick sample here (-15), 15-17 dB for finger and upright |
| 4 | **Pitch unsettled in the first 100 ms** | rms deviation of the instantaneous pitch of the bass's 2nd harmonic from its own settled pitch: 0-50 ms **89 cents**, 50-100 ms 70, 100-200 ms 30; the guitar's own partial 44 / 25 / 23, the real notes 43 / 34 (50-100/100-200 ms; their first 50 ms are noise-dominated, not usable). Against the guitar's partial the block's pitch is 108 / 77 / 39 cents rms away. The settled pitch is right (median -5 cents, 70 % of events within 50 cents; the rest of the 261 are the wrong notes of 1 and notes the measure could not see) | low to medium: low notes take ~100 ms to be heard as a pitch anyway (survey: pitch of low tones needs several cycles; I could not read the primary paper). Cause not found: it does NOT depend on how far the note is from the nearest band centre (corr 0.04) |
| 5 | **Decay shape** | level 100-150 ms after the first 150 ms: upright -2.2 dB, e-finger -0.4, e-pick -0.4, v6 +0.1 (v6 is flat, as the electric samples are, and unlike the upright; the soft strokes of the upright fall -5.6). Per-partial decay (dB/s, partials 1-6, notes over 450 ms): upright -19 -29 -20 -16 -29 -34; e-finger -6 -6 -10 -7 -1 -5; v6 -12 -13 -12 -8 -8 -8: the real upright's upper partials die faster, v6's all fall alike, the electric samples hardly fall. The upright (the only real bass used before) is the darkest and shortest of the basses used: **the earlier tuning of "short / medium / long" against an upright may damp too much for an electric bass** (this sample set sustains for seconds) | medium; depends on which bass the owner means (question 4) |
| 6 | Steps and false triggers | 0-6 steps per take (earlier numbers, not re-measured except via the experiments: 30 steps over the 15 takes in the base run). 2 % of strokes come out more than 10 dB weaker than the take's median against the guitar's own stroke; level follows the guitar's accents (correlation 0.78 on average, v6's spread 4.5 dB) | low |

**Where it is already close (measured):** the settled pitch; the level balance 60-400 Hz against an electric finger bass (inside about 3 dB per
third octave up to 200 Hz; at 250-400 Hz v6 has 2-6 dB more than the finger bass and 6-12 dB more than the upright); notes are not
missing (2 % weak); between repeated strokes the output dips more than the guitar does (11.6 dB re the dip against the guitar's 8.7: it
does not wash repeated notes together), so the "smear" worry did not show up as a lack of damping.
**Not measurable here:** how the old note ends at a change (my measure of the old note's fall was invalid: the new note's attack
leaks into the old band, the real lines showed the same rise; discarded). v5's 30 ms release and the 17-19 dB fall 150 ms after the string stops
(LISTEN.md) stand untested by me.

### Earlier claims checked
- "Latency 40 ms to half of the note's peak": the same order, but it understates the gap: against a real bass starting at the stroke the
  body is 20-40 ms later, because the real notes' own rise is included in both. The claim "the bass came late" stands.
- "Rings too long": true against the upright (the yardstick), not against the electric samples (see 5).
- "A bright electric bass is out of reach above 500 Hz": true for the pick sample, for a finger bass it is 15 dB, for a dub bass nothing.
- "Lead right 77-94 %": consistent with 84 % here on single events, but strums are 57-65 % (rock_A, rock117).
- "Not a copy of the guitar's decays": confirmed, v6's partials fall at -8 to -13 dB/s, the guitar's measured at -1 to -13 (noisy).

## 2. How others do it (Part 2)

Verified = I (or the sub-agent, which I told to open each page) read it; "listed" = only in a search result. Latencies are my arithmetic:
one input period at 82 Hz is 12.2 ms, an output period at 41 Hz is 24.4 ms.

| Method | What it would fix here | Latency at 82 Hz in | Cost against BLOCK.md limits | Risk | Source |
|---|---|---|---|---|---|
| Frequency division, flip-flop on zero crossings (Boss OC-2, EHX Octave; software dividers) | wrong-note-at-start is replaced by a *right-pitch-from-the-first-cycle* output; keeps the input's attack and its own decay; no tracking decision | 6-12 ms (0.5-1 period) | a few instructions, one state bit | chords, buzz, and a piezo's weak fundamental give wrong crossings; envelope = the guitar's (no bass damping); thin without the filtering | https://valvewizard.co.uk/uboat.html (verified: ~1 kHz low-pass, CD4013 flip-flop, JFET switch); https://www.brainmodular.com/manuals/hh7/en/modules/audio/fx/audio-octave-divider (verified) |
| Tracked filtering / tracked sub-oscillator synth (our bank is this family) | pitch and level without crossings; what v6 does | 41-51 ms by the bank | v6: 4.3 % at the default | the 3 differences above | BLOCK.md |
| Phase vocoder / band-split shifting (Laroche & Dolson; Röbel's transient handling) | clean stable notes, transient re-initialisation | window of 3+ periods = 37+ ms plus overlap | FFTs of 2048+: far over 650 instr / 907 words | phasiness, smeared attacks at low pitch | https://patents.google.com/patent/US6549884 (verified, expired; no transient discussion); Röbel DAFx 2003 https://dafx.de/paper-archive/details/svqqbE0vLRFuz4BsmGhoDg (listed only) |
| Time-domain shifting: two crossfaded delay-line taps, PSOLA/WSOLA | keeps the real attack with no pitch decision | 12-25 ms plus the crossfade | a delay line of a few thousand words: over the 907 | -12 semitones reads at half speed: the attack and every note are 2x longer; beating at the crossfade | Faust `transpose`: https://sources.debian.org/src/faust/2.79.3%2Bds-2/libraries/misceffects.lib (verified); Bristow-Johnson AES 7947 https://aes.org/publications/elibrary-page/?id=7947 (listed, paywalled); Dattorro, Effect Design Part 2 https://ccrma.stanford.edu/~dattorro/EffectDesignPart2.pdf (binary, not read) |
| Pitch-tracked resynthesis (guitar synths, MIDI guitar) | clean voice with any attack and decay layered on | 6-11 ms claimed by Jam Origin at the buffer level; period detectors 12-24 ms | autocorrelation over 2 periods: over budget unless decimated heavily | octave and wrong-note errors at note start; piezo is the hard case | https://www.soundonsound.com/reviews/jam-origin-midi-guitar (verified); MPM thesis https://www.cs.otago.ac.nz/graphics/Geoff/tartini/papers/Philip_McLeod_PhD.pdf and YIN https://cagnazzo.wp.imt.fr/files/2013/05/2002_JASA_YIN.pdf (listed, not read) |
| Waveguide / extended Karplus-Strong with the input's attack as excitation (my idea; the source says nothing about a recorded input) | per-partial decay and damping from a loop filter: the "all partials fall alike" and "no damping" items | zero for the model, but the loop needs the pitch (the tracking latency) | a 41 Hz loop is 1170 words: over budget; a decimated loop is possible | the loop's pitch accuracy; an excitation that sounds like a pluck, not a pick | https://ccrma.stanford.edu/~jos/pasp/Extended_Karplus_Strong_Algorithm.html (verified) |
| Synthetic or sampled attack layered over a tracked body | #3, the missing pluck/finger noise | 0 added (triggered by the stroke) | a burst generator or a short table: tens of instructions | no documented source for the commercial products (SYB-5, EHX bass synth): treat as unsupported | none found (a patent on attack transient detection, US 6,091,013, is listed, not read) |
| Polyphonic octave designs (OC-3, POG, Whammy, HX Pitch Glide) and Hilbert single-sideband shifting | polyphony | unknown | unknown | no readable documentation found. The analytic-signal square root is the same operation as our halved phase | none |

Psychoacoustics, honest status: melodic pitch of a 30-800 Hz complex tone can come from unresolved harmonics (Pressnitzer, Patterson,
Krumbholz, https://www.pdn.cam.ac.uk/node/469, verified), so E1 at 41 Hz does not need a loud fundamental. The claim that removing the
fast transients costs instrument identification only ~6 % while moving the analysis window off the onset costs ~25 % (Siedenburg 2019, JASA 145,
repository page https://oops.uni-oldenburg.de/id/eprint/3951) is from a search summary: **I could not open the paper**; if true it argues
that the build-up of the partials (difference 2) matters more than the click (difference 3). That is not bass-specific.
I found no paper explaining why octavers "sound synthetic".

## 3. Experiments (Part 3), all in `suboct_exp.py` (a copy of v6 with stages OFF by default; with them off it equals v6 sample for sample)

Metrics are the same on all 15 takes (539 events): `study_exp.py`, `study_scripts/expsum.py`. "clicks" = the 10 ms frames over 1.5 kHz
that mark steps (measure.py's definition), counted without the exciter, which adds highs on purpose.

| variant | what | body rise ms (59.6 in v6) | 700-3k first 30 ms (v6 -47.7; upright -34, finger -30, pick -15) | 700-3k 100-200 ms (v6 -54.6; -46 / -34 / -18) | steps (v6 30) | weak strokes | verdict |
|---|---|---|---|---|---|---|---|
| li10 | lead's level also from the lock-in of the guitar's own first partial (already computed for the harmonic levels; 8 ms smoothing), 0 extra instructions | 54.6 | same | same | **87** | 1.3 % (1.9) | **rejected**: 5 ms earlier for 3x the steps; a cap of 6x: 53.3 ms, 116 steps; 0.7x gain: 58.0 ms, 61 steps. The level source is not what holds the body back. |
| nostick | at a chord, the lowest *fresh* note leads even when a lower old one still rings | 59.6 | same | same | 27 | 1.9 % | **rejected**: right-note share 83.8 % against 84.2 % (rock_A worse: 48 % against 57 %): the wrong notes of difference 1 are not a sticky lead. |
| ex06 | a soft waveshaper on the bass (tanh + a little square), high-passed at 700 Hz (4th order), scaled by a fast follower over a slow one plus 25 % of the level, added at 0.6, after the Tone filter and before the EQ/amp/cab | 59.6 | **-34.8** | **-38.8** | 30 | 1.9 % | closes difference 3 on the measure: first 30 ms at the upright (-34), 100-200 ms between upright and finger. **Untested by ear.** |
| ex10 | same at 1.0 | 59.6 | -31.3 (finger) | -34.7 (finger) | 30 | 1.9 % | in the range of the finger bass; louder highs than the upright. |
| li10+ex10 | both | 55.4 | -30.4 | -35.4 | 87 | | no better than ex10 alone, with the steps of li10 |

What gets worse with the exciter: **peak level at equal RMS** goes up (the tour's rock clip: v6 -8.6 dBFS, ex06 -5.4 at the same RMS; in
the other clips +0 to +0.6 dB), because the added part is largest on strokes; correlation with the guitar's strokes, spread and weak-stroke
shares are unchanged to the second decimal. It does not touch difference 1, 2 or 4.
**Estimated cost of ex06 (not built, not run on the unit):** two one-pole followers on |x| (8), |x| (1), the gain (the slow follower's reciprocal
once per decimated sample: ~3 amortised), a cubic soft clip (~6), a one-pole DC remover (3), a 4th-order high-pass (2 biquads, 16.4), the product and
the sum (7): about 45 instructions per input sample, 0.5 % at 1.0 cycle per instruction, 0.6-0.7 % at the measured 1.16-1.5; about 10 words of state and
6 of coefficients. Kernel total would go from 223 to about 270 of 650. Waveshaping a periodic bass only makes components at multiples of its
fundamental, so it stays in tune; at a note change the old and new lead overlap for 30 ms and make intermodulation for that long (unverified by ear).

Not tried (and why): a wider bank or any faster bank (earlier rounds measured lost notes); a flip-flop divider bridge for the first 40 ms (the survey's
6-12 ms latency would attack difference 2; I did not build it: it needs a pitch/lead decision that does not exist before the stroke is classified, and
chords would give crossings that are wrong in the first cycle); a waveguide (over the memory limit); a chord-root chooser for difference 1 (the biggest one:
it needs a decision on *which* of the strummed strings is the root, which my 5 rock/strum events cannot settle on their own).

## 4. Doubts and details

1. **The "real bass" side of every comparison is a sample assembly**, one layer for the electric bass, damping chosen by me. The upright pp/mf/ff layers are
   picked by stroke level. Notes above midi 39 on the electric basses are a resampled neighbour (the decay then differs).
2. The sticky-lead hypothesis was tested and rejected; the cause of the E-under-A-chord is a guess: a low E string that rings or is brushed in the pickup. I did not
   check the hexaphonic channels for it.
3. The pitch-wobble measure (inst. frequency of a ±12 % band around the 2nd harmonic) is noisy on any signal; I trust the *comparison* (v6 2-3x the guitar's partial), not the cents.
4. The 12-string events are what the block plays, so 278 of the 539 events cannot reveal a wrong note.
5. No real multitrack of a bass and a guitar playing the same fast line could be fetched without an account: ccMixter's stem zips are not offered on plain pages, the Open
   Multitrack Testbed answered with a TLS error, MedleyDB needs a form, Cambridge-MT refused automated access (403: left alone). "The Light caught by the Stone"
   (CC BY 4.0) was fetched (a slow dub bass; its guitar is a skank, not the same part), used only for the spectrum of a played bass and its fall (-2.0, -1.1, -1.5 dB per 100 ms: sustained, like the electric samples, unlike the upright).
   Fast, staccato, slide and repeated-note bass lines from a real player are therefore NOT in the data; the "fast" and "repeat" rows are the guitar's strokes with real notes put on them.
6. Tour: real clips start at the stroke, v6 40-60 ms later, by construction; levels equalised by RMS over each clip (the real bass has a different spectrum, so equal RMS is not equal loudness).
   Decoded file: 148.7 s, no sample over 0.999 (peak -1.0 dBFS), longest stretch under -60 dBFS 0.5 s (a real note ending), clip RMS equal within the group by construction.

## 5. Recommended direction

1. Treat the strum problem (1) as the biggest: choose the root of a strummed chord with a rule that does not take the lowest rising band (e.g. require the band to hold the stroke's own energy, as the 0.7 and 0.3 rules do elsewhere, and keep a candidate list across strokes). Measure on rock_A, rock117, rock142 first.
2. For the timing (2) the survey's only cheap fix is a divider-like first cycle; the bank's 41-51 ms is the problem. It needs an experiment, not a tweak of the level.
3. If the owner confirms by ear that the highs matter (question 2 and 4 of the tour): ex06 is a ~0.5 % stage; tune it per Voice (the Finger voice already has its own tilt).
4. Keep the settled pitch, the bank and the phase halving: they are the part that is already close.

## 6. Unproven / not verified

- Everything about how it SOUNDS. The ranking of audibility is a guess from the numbers.
- The exciter's sound, its cost on the unit, and its behaviour on notes that change quickly.
- That strokes of the pairs are the player's intended bass (the annotation's lowest note at a strum is not always what a bassist would play).
- The primary papers on transient and pitch perception (not opened); the Karplus-Strong idea with the input as excitation.
- Which bass the owner means (question 4).

## The owner's ear (2026-12-23, on tour/emulador-vs-baixo.m4a)
Verbatim: "o experimento de brilho saturou o som, o som esta bem distante, parece um som contido quando não satura com o experimento do brilho. Falta definição, parece uma trilha separada em uma musica pelo moises"
- The exciter (ex06) is REJECTED by ear: it saturates.
- v6 without it: distant, contained, no definition, like a stem pulled out of a mix by Moises.
- Not answered yet: which bass is meant (fingers, pick, upright), the wrong notes on strums.

---

# Round 2: the owner's verdict on the first tour, and what was tried

**Owner (translated):** the brightness experiment SATURATED the sound; without it the sound is "very distant", "contained", lacks
definition, "like a track separated from a song by Moises" (a stem-separation artefact).
**Nobody has heard anything of this round either.** The audio is `tour/emulador-vs-baixo-2.m4a` (index `tour/indice2.txt`, 87 s,
K-weighted equal loudness, decoded: no clipped sample, peak -4.1 dBFS, longest stretch under -60 dBFS 0.4 s). The old tour is kept.

## 7. Diagnosis of the sustained part (100-400 ms after the stroke, 115 events of 0.5 s or more, 11 annotated takes)

Scripts: `study_scripts/diag2.py`, `diag3.py`, `jitter.py`, `crest.py`. Real = FreePats electric finger bass assembled on the same events.

| | real e-finger | v6 | ex06 (rejected) | v6 without voice EQ/amp/cab, Upright | same, Finger voice | A | B |
|---|---|---|---|---|---|---|---|
| harmonics 1-4, dB re strongest | -2 0 -8 -16 | 0 -3 -7 -10 | same | 0 -3 -5 -6 | -6 -1 -2 -2 | -2 0 -7 -17 (DI) | same |
| harmonics 5-12 | -25 -27 -28 -32 -30 -38 -33 -37 | -18 -23 -26 -29 -32 -37 -41 -43 | -18 -23 -25 -29 -31 -34 -35 -39 | -12 -16 -18 -19 -23 -26 -30 -30 | -12 -24 -21 -16 -16 -19 -23 -31 | -22 -23 -29 -32 -38 -32 -33 -36 | ~same |
| harmonics 13-20 | -43 -45 -48 -50 -50 -56 -58 -54 | **-58 -63 -66 -68 -71 -74 -74 -77** | -41 -52 -43 -52 -46 -50 -50 -51 | -48 -53 -57 -58 -61 -65 -65 -66 | -45 -52 -52 -54 -56 -59 -61 -65 | -41 -44 -44 -41 -42 -42 -42 -44 | -40..-42 |
| harmonic-to-inharmonic ratio, dB, 100-400 / 400-800 / 800-1600 Hz | 8.8 / **28.6** / 15.3 | 6.7 / **8.8** / 8.6 | 6.7 / 9.0 / 14.5 | 7.1 / 8.9 / 9.4 | 7.5 / 10.3 / 9.7 | 7.7 / **15.2** / 16.6 | 7.7 / 5.9 / 11.0 |
| pitch jitter 5-60 Hz of the 2nd harmonic, cents rms (guitar's own partial 21.5) | 14.9 | **46.1** (no chain; the chain does not touch pitch) | | 46.1 | | 27.3 | |
| crest factor dB (equal RMS) | 10.6 | 14.5 | **18.8** | 18.0 | 17.6 | 11.6 (DI) | 13.8 (DI) |

(HNR is measured with +-2 % around each multiple of the note; the 400-800 Hz band is where v6's own harmonics 10-20 of a low note live.
The real sample's value is that of a clean, stable steady tone: a played note will not reach 28 dB, so read the gap as "far more than real", not as 20 dB.)
The 5-60 Hz *amplitude* roughness measure I tried first is invalid: the envelope of two harmonics beats at the note's own frequency (41 Hz), inside the band.

**What matches the owner's words (measured, then guessed):**
1. "Contained / distant": the stock chain after the voice, with the default Upright voice, takes 10-15 dB off 700-3000 Hz (first 30 ms: -47.7 dB re 25-450 Hz;
   bypassing voice EQ, amp and cab: -37.1 with the Upright voice, **-32.6 with the Finger voice**, a real finger bass -30, upright -34; 100-200 ms: -54.6 -> -42.7 / -38.1 against -34 / -46).
   So most of the gap I called "no attack above 700 Hz" in round 1 is the chain and the default voice, not the signal path. Fair caveat: a real bass is usually heard through an amp and cab; the
   samples here are DI, which is why the tour compares DI with DI as well. Bypassing the chain also moved body rise 59.6 -> 52.2 ms (49.2 Finger), weak strokes 1.9 % -> 1.1 / 0.7 %, correlation with the guitar's strokes 0.78 -> 0.82.
2. "Lacks definition / stem-like": (a) nothing above harmonic 12 (13-20 are 15-25 dB under a real bass; the bank's partials stop at the guitar's 6th); (b) **20 dB more energy between the harmonics than a real
   bass in 400-800 Hz** (HNR 8.8 against 28.6): the sidebands of a tracked phase, which a stem-separation artefact also is; (c) the pitch jitter at 5-60 Hz is twice the guitar's own (46 against 21 cents rms), and
   every harmonic j multiplies that jitter by j. (b) and (c) are measured; that they are what the owner hears as "Moises" is a hypothesis.
3. "Saturated": ex06's shaper is driven at a *fixed* level relative to the slow envelope (tanh(2.5 u) with u = signal / its 120 ms level), so it is a saturator by construction, at every level including the decay of the note.
   Measured: crest factor +4.3 dB (14.5 -> 18.8), and the part it added has an HNR of only 4.4 dB in 100-400 Hz (v6's own is 6.7, a real bass 8.8): distortion products inside the body band, not only new highs. Its added 800-1600 Hz part is
   harmonic (14.6 dB), so the highs were "clean" but the low band was dirtied. The coordinator's reading (a nonlinearity on a divided signal gives intermodulation, not definition) is consistent with this; I did not isolate intermodulation from plain harmonic distortion.
   **ex06 is dropped.**

## 8. Prototypes (`suboct_exp.py`, off by default, v6 untouched: with every new parameter off the output equals v6 sample for sample)

All measured on the same 15 takes / 539 events as before (`study_exp.py`; variants `A`, `A_di`, `B`, `B_di`, `v6_di`, `v6f_di`).
**A (`voice_a`)**: the lead's 20 harmonic weights come from a 4 x 20 table of the real electric bass (median over E1-C2, `study_voice.py`: levels at 0, 30, 100 and 300 ms after the stroke, interpolated in dB),
read by the time since the stroke; the phase, the lead choice and the stroke-following level are v6's; no lock-ins, no divided guitar blend. **B (`atk`)**: A plus the guitar's own 700-2500 Hz band (two biquads, linear) gated for ~22 ms after each stroke (rise 1 ms).

| | v6 | v6 no chain, Finger | A (DI) | B (DI) |
|---|---|---|---|---|
| 700-3k first 30 ms, dB (real finger -30) | -47.7 | -32.6 | -31.9 | **-26.8** |
| 700-3k 100-200 ms (real -34) | -54.6 | -38.1 | -32.9 | -30.6 |
| body rise ms (real 27, guitar 11) | 59.6 | 49.2 | 57.1 | 56.3 |
| HNR 400-800 Hz (real 28.6) | 8.8 | 10.3 | 15.2 | 5.9 |
| pitch jitter cents (guitar 21.5) | 46.1 | | 27.3 | |
| crest dB (real 10.6) | 14.5 | 17.6 | 11.6 | 13.8 |
| correlation with the guitar's strokes / weak strokes (>10 dB under) | 0.78 / 1.9 % | 0.82 / 0.7 % | **0.72 / 3.2 %** | 0.72 / 3.2 % |
| level 400 ms vs peak (v6 -5.9, finger -2.5) | -5.9 | -3.5 | -3.7 | -3.7 |

- **A:** does what it was built for on the *spectrum*: harmonics 1-12 within about 5 dB of the real bass (it is not brighter than it, unlike the no-chain v6), 13-20 present (at -41..-44 against -43..-58: a few dB too strong at the top, because
  the table's top harmonics sit on the sample's noise floor), HNR 400-800 up from 8.8 to 15.2 (still 13 dB under the real one), pitch jitter down from 46 to 27 cents, crest no worse than v6. **Failures:** the level follows the guitar's strokes
  worse (0.72 against 0.78, 3.2 % weak strokes against 1.9 %), the body is not earlier (57 ms), the note decays less (the table has no decay of its own, the Sustain shape remains). On the brightness alone it is no better than simply
  taking the chain away for the Finger voice (which costs nothing).
- **B:** brings the first 30 ms to -26.8 dB (between the finger -30 and the pick bass -15), linear, no waveshaper. It does NOT hide the late body in my measure (56 ms: the measure looks at harmonics 1-4, which the click does not carry), and its energy is
  inharmonic by nature (HNR 400-800 down to 5.9 in windows that contain later strokes of a strum). Whether it sounds like a finger noise or a click glued on top is unknown. The "onset" metric I tried (time to -20 / -10 dB of the peak) is
  invalid (the previous note's ring is already above the threshold) and is not used.
- **Not done: C** (the flip-flop divider start and the chord-root chooser). Time went to the diagnosis; the strum wrong notes of round 1 (up to 43 %) are untouched and remain the biggest known fault.

**Cost estimate (nothing built, nothing run on the unit):** A: 20 harmonics by the Chebyshev recursion at fs/8 about 100 instructions per decimated sample (12.5 per input sample), the same again for the release voice (12.5), weights interpolated once per call
(about 7.5), against what it removes: the six lock-ins and ratios (31.8), the release voice's 12 (5.8) and the second low-pass path (16.4): **net about -20 instructions per input sample (0.2 % cheaper than v6)**. Memory: +80 words of table, 20 + 20 weights, minus
the lock-ins (24) and the lead shape (12): about **+60 words** (497 -> ~560 of 907). B: two biquads (16.4) + the stroke clock and gate (~6) + the mix (2): **~25 instructions per input sample (0.27 %), ~12 words**. These ignore the amp and cab, which stay stock members.

## 9. Recommended next steps (all unproven by ear)
1. The cheapest thing first: listen to "v6 without amp and cab" and the Finger voice in the tour; if it removes "contained", the fix is to retune the voice EQ / Tone / amp / cab (stock members, no kernel cost), not to add synthesis.
2. If "stem-like" stays: the 400-800 Hz sidebands and the 46-cent jitter (HNR and jitter above) are the measured candidates; smoothing the tracked phase's fast deviations before the harmonics are built is the untested idea (A's lower jitter came
   from its steadier weights, not from a change to the phase).
3. The strum wrong notes (round 1, up to 43 %) and the late body (50-60 ms) are still the largest measured faults; neither is touched here.
4. Questions for the owner are at the end of `tour/indice2.txt`.

## 10. Not checked
- Everything about the sound. Whether A or B is closer to a bass by ear. Whether the chain's darkening is wanted (a real bass is heard through an amp and cab).
- The instruction counts above are my arithmetic, not a build; `voice_a` and `atk` run in Python, with the lock-in code still executing (its cost is not removed in the prototype, only in the estimate).
- The table comes from one electric bass (FreePats Yamaha RBX, one layer); other voices (Upright, Fretless, Thump) would need their own tables; there is none for a pick bass here (`study_voice.py pick` makes one).
- Intermodulation as opposed to harmonic distortion in ex06; the effect of the 30 ms lead hand-over on A; 12-string excerpts (their events are the block's own notes).

## The owner's ear, round 2 (2026-12-23, on tour/emulador-vs-baixo-2.m4a)
Verbatim: "acho que na linha de uma nota por vez estamos no caminho, com ataque esta parecendo um barulho agudo junto, bizarro. As notas rapidas ainda embolam"
- One note at a time: on the right path. (Not said: whether of voice A or of v6 without amp and cab; "one note at a time" may mean the long notes or the one-note-per-chord strum.)
- Voice A with attack (the pick band) is REJECTED by ear: a separate high noise.
- Fast notes still run into each other: the next thing to solve.

## 11. Round 3: fast notes (2026-12-23)
The owner's words on tour 2 (verbatim, see section above): "acho que na linha de uma nota por vez estamos no caminho, com ataque esta parecendo um barulho agudo junto, bizarro. As notas rapidas ainda embolam". Added during round 3: "falta definição quando é rápido".
Decision taken from it: B (the pick band) is dropped; everything below starts from voice A and adds nothing inharmonic. Measuring set: the 11 matched takes, 261 bass-part events; "fast" = the bass note lasts under 200 ms (47 events), "mid" 200-450 ms (82), "slow" over 450 ms (132). Scripts: `study_scripts/fastdiag.py`, `fastvar.py`, `synth_fast.py`, `synth_line.py`, `scripts/fdsum.py`, `fvsum.py`, `strokes*.py`, `sparse_count.py`. Output tables: `work/fvsum_final.txt`.

### 11.1 What the diagnosis found (the notes run into each other)
Measured on v6 and voice A (chain bypassed, finger voice) against the real finger bass on the same strokes.
1. **The old note does not stop; the gap between notes is shallow.** Deepest 5 ms frame in the second half of the spacing, relative to the note's own start (25-300 Hz): real bass -34 dB (but the assembled real notes are faded over 35 ms by construction, so this is an upper bound on what a hand can do), v6 -12.9, A -10.1 (fast notes); mid notes: real -34, v6 -16.9, A -12.7. The guitar itself falls only 1.1 dB between fast strokes (the strings keep ringing); the real bass falls 12.8 dB over the same time, v6 2.6, A 1.9. So the block follows the guitar's ringing instead of re-articulating.
2. **A synthetic two-note test (the truth is known).** Simulated guitar notes, E2 A2 G2 B2 ..., 10 in a line: when each string is stopped at the next stroke (4 ms), v6 and A play the right note 8/8 at 200, 150 and 120 ms spacing and 4/8 at 100 ms; when the strings ring on (what a guitar does), only 4/8 to 5/8 are right at 200-120 ms and 1/8 to 3/8 at 100 ms, the old note winning in 1 to 3 of the wrong ones. A 24-note line at 140-170 ms: 8/22 right for A and 7/22 for T; of the 14 wrong, 7 are the previous note, 7 are others (a neighbour or an octave). The stopped string leaves a tail of -13 dB (v6) / -11 dB (A) 80 ms after it was cut and -28 / -25 dB after 150 ms: the block's own tail is not the problem, the ringing string is. **Main cause on a fast single-note line: the guitar's own ringing of the last string against the new one (its band keeps the lead or the pitch); that is what makes it "embolar".** I could not fix that inside this round (see 11.4).
3. **Body and brightness come late, and more so in voice A than in v6.** Time for harmonics 3-12 to reach half of their own peak: fast notes real 16.6 ms, v6 18.3, A 43.5; mid real 13.7, v6 36.5, A 44.9; slow real 14.6, v6 59.9, A 53.6. For a 152 ms median fast note, A's harmonics take 29% of the note (real 11%); in a slow note 7% (real 2%). The fundamental ("body", harmonics 1-4): fast real about 17-27 ms, v6 26 ms, A 63 ms (only 16 of 47 fast notes have a measurable rise; the rest start on a still-sounding level), so in A the body is not there for 40% of a fast note. **Short notes are hit harder by the same slow rise: this is "falta definição quando é rápido".**
4. **Does A's brightness table restart at each stroke?** Yes for most: the age of the table 30 ms after the event is 38 ms in fast notes (28 in slow), and 70% of fast events have a stroke the block saw within -30/+60 ms of them (mid 88%, slow 93%). For the other 30% of fast notes the table is at a late, dark age (age over 60 ms at +30 ms in 34% of fast notes against 12-13% of the others), because the 200 ms event hold and the 90 ms again-limit swallow the stroke; the same age restart on a lead change without a stroke (`t_age`) changed nothing measurable (t50h 44.5 against 43.5 ms), so it is not the main thing. What dominates is that the table's harmonics ride on the slow level of the note, not on the stroke: they are 3 to 4 times late (item 3). Strokes seen by the block: 888 in 11 takes (274 plucks, 614 fast-rise); of these 39% match a bass-part note, and no causal feature I tried (input level, ratio to recent strokes, level of the low band, time since the last pluck) separates the matching strokes from the others (AUC 0.45-0.58).
5. **The pitch in the first 60-120 ms** is unsettled in both: 107 cents rms against the guitar's partial in fast notes (v6 and A alike), 121/146 in mid, 91/95 in slow. Same size as in round 1; not specific to fast notes.
6. **Not the cause:** the old note's release (T with a 12 ms release instead of 30: no change in any number); the note being "held" by a sticky lead (round 1); the 8 ms weight fall.

### 11.2 Prototypes (all off by default; `suboct_exp.py` still equals v6 sample for sample, and A equals A with every new parameter at its default)
- **T "tight"** = `t_rel_ms=12` (the note that lost the lead is turned down in 12 ms), `t_dip=0.9, t_dip_ms=10` (at every stroke the output is pulled 90% down for 10 ms, smoothly, 2 ms down / 4 ms up, no step), `t_age` (the table restarts on a lead change with no stroke seen), `t_kick=2.0` (harmonics 3-12 of the bass voice are 3 times stronger at the stroke, falling with 25 ms; they are the table's own harmonics, in phase with the note, nothing added). Rejected parts: `t_short` (the note falls 8.7 dB over the last spacing): it makes a long note after fast ones die (right-note share on mid notes 71% to 43% before I floored it, accent correlation 0.59, crest 14.7-16.2 dB) and is left out of T (kept as `Tsh_di` for the record). The first-cycle / flip-flop start was not tried.
- **S "sparse"** = `sparse=2.0`: a pluck under 300 ms after the last one, weaker than 2 times the strongest pluck of the last 500 ms (decaying), does not start a note and does not count as a stroke.

### 11.3 Numbers (the same measures; fast / mid / all notes)
| | fast: harm 3-12 half-rise | fast: gap | all: gap | right note, fast | crest | steps (sum) | accent corr. |
|---|---|---|---|---|---|---|---|
| real finger | 16.6 ms | -34 dB | -34 | 100% | 10.7 dB | | |
| v6 | 18.3 | -12.9 | -18.5 | 81% | 15.1 | | 0.78 (round 1) |
| A | 43.5 | -10.1 | -14.4 | 83% | 11.0 | 2020 | 0.70 |
| **T** | **22.1** | **-16.6** | **-23.2** | 83% | 12.6 | 2273 (+12%) | 0.69 |
| S | 43.5 | -10.1 | -14.3 | 83% | 11.0 | 2046 | 0.70 |
| T+S | 22.1 | -16.8 | -22.7 | 83% | 12.7 | 2297 | 0.69 |
T halves A's late harmonics on fast notes (43.5 to 22.1 ms; v6 18.3, real 16.6) and deepens the gap by 6.5 dB on fast and 8.8 dB on all notes, but it is still 18 dB short of the (assembled) real bass, and the notes' right-pitch share does not change (83% fast, 71% mid, 64% all). On mid notes T: 42.7 ms (A 44.9), gap -20.5 (A -12.7). Kick alone: 13.3 ms and gap -10.4 (more definition, no gap); dip alone: gap -18.8 and harmonics later (52.8 ms), so the two work together.
**S** skips: in the strums 0 to 13 of 21-38 plucks per take (rock_A 1, rock90 2, rock117 6, ss107 9, rock142 13); of the skipped, 22% (ss107) to 67% (rock117) were strokes with a real bass-part note (it cannot tell them apart: AUC 0.57). On single-note material the skip rate was: low_strings_E 0 of 10, low_strings_Eb 2 of 20 (0 real notes), bossa_E 4 of 32 (1 real), comp_Bb 0 of 21; on the 24-note simulated fast line 0 of 24 (the 200 ms event hold keeps the pluck detector from seeing those strokes anyway). **S changes nothing in the measures above and is not shown to help.**
**Failures:** accent correlation was not won back (0.69 against A's 0.70 and v6's 0.78); crest +1.6 dB over A; steps +12%; the pitch of fast single-note lines is not helped (8/22 and 7/22 on the simulated line; 11.1 gives the cause); no recording of a fast single-note guitar line exists in what I have: that passage is simulated notes, and its string ringing is a guess at a real string's.

### 11.4 Cost (arithmetic, not a build; per decimated step, the block runs the loop at 6 kHz)
T: gate (compare, smoothing, multiply) about 5 operations, kick (one decay state and 10 multiplies; foldable into the table to about 4) 4-12, age on lead change about 3, stroke bookkeeping about 3: **about 15-23 operations per step and 4 words** of state, on top of A's estimate (net -20 against v6). S: about 6 operations and 3 words. Both fit the limits in `BLOCK.md` (A would be about 560 of 907 data words); neither was built or run on the unit.

### 11.5 Not checked
Anything by ear (nobody has heard these: T, S and T+S exist only as numbers and in tour 3). Whether a deeper gap than -16.6 dB sounds better or like a gated bass. The ringing-string cause on a real fast guitar line: the simulated plucks have no pick transient; the real ones would make the new note stand out more. A lead-selection change that prefers the newest rising band when strokes are under 200 ms (the thing that would address the old/other note on fast lines) was not tried. Real bass with a pick, a fretless or an upright voice for T. The first-cycle start.

### 11.6 Tour 3
`tour/emulador-vs-baixo-3.m4a` (73.0 s, K-weighted -23 LUFS per passage, -21 with the guitar, peak -6.5 dBFS, no clipping, longest quiet stretch 0.5 s), `times3.txt` = `indice3.txt`. Passages: fast repeated notes (s6_rock90), a fast single-note line (simulated guitar notes), a fast rock strum (s6_rock142) and the same strum with the guitar. Sources: real bass, A, T (and S, T+S on the strum only: S equals A elsewhere, as it skipped nothing).

## 12. Round 4: the playing, not the tone (2026-12-23)
Owner on tour 3 (verbatim): "vc não ta vendo oque esta gerando, esta horrivel em notas rapidas". Then: "o timbre em si esta ficando melhor, não quer dizer que esta bom, mas a execução esta completamente equivocada". Round 3's T is rejected; its metrics (late harmonics, gap depth) said "better" and the ear said horrible, so they are not a gate any more. The gate this round is: pictures I looked at, plus note-level counts.

### 12.1 Isolation test: voice A's timbre driven by a perfect transcription
`voice4.py` plays voice A's table (20 harmonics, brightness by age) as a strictly monophonic bank: one phase-locked oscillator set, restarted at every note, 3 ms attack, body decay, the old note faded out in 8 ms ending where the new one starts. Fed with the TRUE notes and times of the real bass part: `tour/round4-perfect-rep.png` and `round4-perfect-line.png` (columns real bass / A as it was / perfect transcription + A's timbre; my own spectrogram, 0-900 Hz, 43 ms window, no plotting library). Both show one clean staircase of harmonic combs, a new attack at every stroke, nothing under the new note, like the real bass. **The timbre engine is fine; the whole problem is transcription + envelope logic.** (The old picture of A: smear, no steps, noise between harmonics.)

### 12.2 What was built (offline Python only; not a block; `transcribe.py`, `voice4.py`)
- Stroke detector (causal): positive level jumps per band (6 bands 80 Hz-5 kHz, 10.7 ms frames, 1 ms hop) against each band's own maximum of the last 40 ms, threshold 5 dB summed, 60 ms refractory (the old 200 ms hold and 90 ms re-trigger are gone). It sits about 18 ms before the annotated stroke time.
- Pitch decision per stroke, on a window of L after it (L=35 ms, starting 15 ms after the detection, so a note starts about 50 ms after the stroke), a 6-harmonic comb over 25 guitar notes E2-E4 (octave down is the bass). Rules compared: `loud` (comb of the window), `soft2` (comb of what is new: window minus the window before it, a floor of 35% of the window so a repeated note still counts), `soft2_stay` (soft2, but stay on the last note unless the best beats it by 8%), `loud_ac` (comb x autocorrelation: dropped, it did not help), `root` (lowest near-best: dropped, octave errors).
- A stroke whose note is above guitar G3 (a high-string stroke) starts nothing and the old note keeps going.
- Level of each note = the guitar's RMS over the pitch window (power 0.7).

### 12.3 Numbers (all offline, all on the same takes)
**Realism of the simulated ringing guitar.** Level of the real guitar's own fundamental 150-210 ms / 300-360 ms after a stroke against the first 60 ms (176 notes of the CC0 takes with their spacing over 340 ms): median -1.9 / -3.5 dB (quartiles -3.3..-0.9 / -6.9..-1.8). The simulated pluck: -3.3 / -6.5 dB. So the simulation rings LESS than a real guitar: it is a kind test. There is no single-note fast picked passage among the CC0 takes (the low_strings ones are slow, the others strums); only the strokes are real.
**Pitch at the true stroke times, 11 real takes (261 notes):** loud 61% (strums) / 83% (lines, comping); soft2 49% / 79%; soft2_stay 56% / 80%; loud_stay 67% / 86%. A 50 ms window instead of 35: loud 69% / 86%, soft 63% / 87%. A 25 ms window: 54% (all). Semitone neighbours are the problem: the comb scores of the true note and its two neighbours differ by 3-5% in a 35 ms window (main lobe wider than a semitone below 300 Hz).
**End to end on simulated ringing lines (3 random lines x 20 notes, strings left ringing, random amplitudes, chromatic-ish pool):**
| spacing | re-articulated (loud / soft2 / soft2_stay) | right note (loud / soft2 / soft2_stay) |
|---|---|---|
| 200 ms | 100 / 100 / 100% | 97 / 90 / 92% |
| 150 ms | 98 / 98 / 98% | 78 / 85 / 85% |
| 120 ms | 93 / 92 / 92% | 72 / 73 / 70% |
| 100 ms | 85 / 83 / 83% | 53 / 58 / 57% |
| 80 ms | 83 / 83 / 83% | 55 / 55 / 57% |
With a note starting 50 ms after the stroke (decision window 0+50): soft2 90% at 150 ms, 82% at 120, 65% at 100. **It breaks down below about 120 ms between strokes; at 100 ms and faster it is not usable** (the pitch window runs into the next stroke).
For comparison, round 3's block on the same kind of line: 7-8 of 22 notes right (36%).

### 12.4 The four gates, on the passages in the tour (rule soft2_stay, window 15+35 ms)
- (a) Strokes with a new note: repeated notes (rock90, 4.0-6.6 s) 10/11 (91%; 11/11 with the loud rule), the simulated line 17/17 (100%), the 150 ms ringing lines 98%. Strum (rock142) 5/6. **Pass on the repeated notes (91%), the line (100%); the 90% line fails below 120 ms.** Extra notes: 3 in each of the first two passages, 5 in the strum (a stroke on strings that give no bass note still starts a note: the low-band share cannot tell them apart, AUC 0.63-0.68).
- (b) Energy off the sounding note's comb (least-squares fit of the true note's 20 harmonics with slow amplitude change, notes of at least 85 ms; the share of what is left, dB, median): repeated notes real -15.6, A -9.5, new -5.0 (loud rule: -30.8); line real -17.3, A -3.5, new -28.3; strum real -18.5, A -3.1, new -2.2. **The new voice is cleaner than the real bass on the line (it is synthetic harmonics), and so is the loud-rule version of the repeated notes; on the repeated notes with soft2_stay and the strum the figure is as bad as A, because the notes it plays there are the WRONG notes (the fit uses the true note).** So (b) passes only where the pitch is right.
- (c) Right note on the ringing line at 150 ms: 85% (soft2, soft2_stay; 90% with a 50 ms window), pass. **On the real guitar's repeated-notes passage the right-note share is 36% (7 of 11 wrong, with soft2_stay; 64% with loud) and 67% in the strum: fail**; each wrong note is mostly a semitone off, a neighbouring string's note, or a chord note.
- (d) Pictures (looked at): `round4-line.png` (real / A / new): the new voice is a staircase of separate harmonic combs, no smear, steps where the real one has them; **pass**. `round4-rep.png`: separate attacks at every stroke and nothing under the new note, but the pitch changes where the real bass stays on one note and one stroke has an extra note at the start; steps pass, pitch fails. `round4-strum.png`: separate combs, 10 notes against the real 6.

### 12.5 What is not done
No block, no unit; nothing here is real-time code. Cost guess only: the pitch decision needs a spectrum of 2 windows x 35 ms at 150 comb bins (25 notes x 6 harmonics): about 500k multiply-adds per stroke, about 300 per sample while it runs at 48 kHz; at the block's 6 kHz decimated rate about 40 per sample; the oscillator bank (20 harmonics from a table, Chebyshev) is the same as A's. It does not fit BLOCK.md at full rate; it might at decimated rate, not designed. The latency of about 50 ms from stroke to note (the real bass takes about 27 ms to its body) was not judged by ear. Not tried: a pitch correction at 100 ms from a longer window (the "one early correction"), strokes with the pick transient mixed back, the 12-string takes, the chord-root rule across a strum, accents (level tracks the guitar RMS; correlation with the real bass's accents not measured this round), and anything about how it sounds.

### 12.6 Tour 4
`tour/emulador-vs-baixo-4.m4a` (36.0 s, K-weighted -23 LUFS each, peak -8.0 dBFS, no clipping, longest quiet 0.4 s), `times4.txt` = `indice4.txt`; pictures `tour/round4-*.png`. Passages: repeated notes, the simulated fast line, a rock strum; real bass, A, the new voice (soft2_stay). **Read before sending it to the owner: the line passage is the strong one; the repeated notes and the strum contain wrong notes (36% and 67% right) and extra notes.**

## 13. Round 5: bass dynamics, a better pitch decision, staged decision (2026-12-23)
Coordinator's reading of `round4-perfect-rep.png` (verbatim idea): the real bass has about equal stroke levels and a nearly flat sustain cut by the next stroke; my perfect-transcription voice had huge level swings and notes that died within a beat. **Correct: section 12.1's "the timbre engine is fine" was too strong; the performance (levels, decay, sustain) was wrong even with perfect notes.** Tour 4 is withdrawn (it failed gate (c)). No tour 5: the gate below is not passed.

### 13.1 Dynamics: measured, then matched (`study_scripts` / `work/r4/dyn_measure.py`)
| | stroke-level std | decay in sustain | attack 10-90% (40-400 Hz) |
|---|---|---|---|
| real played dub line (CC BY stem, 144 notes, 98 long enough for a slope) | 8.4 dB (10-90% range 21 dB; the onset detector adds noise) | median -13.1 dB/s (quartiles -30..-4) | 26 ms |
| FreePats finger notes (12 single notes) | | median -5.6 dB/s (quartiles -8.1..+0.2) | 18.7 ms |
| the "real bass" of tours 1-4 (assembled single mf notes, no gains) | 0.2-0.8 dB | -5.6 (the samples) | |
| the guitar's strokes | 3.2-7.2 dB | | |
| old voice 4 (perfect notes, level from the guitar) | large (the picture) | -19 dB/s (tau 0.45 s) | 3 ms |
| **new, round 5** | **0.5-1.7 dB** (rep 1.7, strum 1.3, line 0.5) | set -8 dB/s; measured on the render -15 dB/s (the guitar-mute rule and the fade-out are in that figure; not equal to the set value, not fixed) | 4 ms set (not the measured 19-26 ms: you asked for an immediately equal attack) |
The new voice: level per stroke = 25% of the guitar's deviation from its running mean of the last 8 strokes, clipped to +-3 dB; sustained until the next note starts (the old one fades in 8 ms, ending at the new start) or until the guitar's 70-450 Hz level is 30 dB under its stroke level; decay -8 dB/s. Spread is between the assembled bass (flat by construction, so it is no measure of a player) and the played dub line (8.4 dB, a dub part with deliberate dynamics); I matched neither exactly. Decay is steeper than the figure I set, and steeper than the finger samples' -5.6.

### 13.2 Pitch decision (`transcribe.py`: `pitch_pk`, `transcribe2`; scripts `r4_eval5*.py`, `r4_curve*.py`, `r4_stay.py`)
Sub-bin frequency of each spectral peak from the phase advance between two windows 4 ms apart; each candidate note scores its partials 1-8 by peak magnitude x novelty (what rose against the window before; a floor of 35% so a repeated note still counts) x a 40-cent kernel on the partial's true frequency; expected partials 1-5 that are absent cost a penalty; the lowest note within 75% of the best wins (a chord's root); `stay`: keep the last note unless the best beats it by 25%. Tuned on rock_A, s6_rock117, s6_ss107, bossa_Eb, comp_Bb, low_strings_Eb (146 notes); **held out** (never used to choose a parameter): s6_rock90, s6_rock142, bossa_E, low_strings_E, chords_E (115 notes).
- Neighbour (semitone) errors fell from 12-17 per set to 1-8: **the phase method does solve the semitone problem**. What is left is mostly chord-tone and "other" errors, i.e. the lowest note of a strum is not the strongest, or two notes sound.
- The staged decision (early at 35 ms window, one revision from an 80 ms window when its score for another note is 1.2 times that for the early note, a 20 ms log glide) on the real takes with the detected strokes: tune: early 68 right, final 77 of 96 found (80%), 15 revisions (11 fixed, 2 broke); held-out: early 51, final 66 of 99 found (67%), 28 revisions (16 fixed, 1 broke). A revision looks like a short slide (20 ms) about 95 ms after the stroke; in `round5-rep.png` it shows as a blur between 5.3 and 5.6 s.
- Errors by kind (held-out, final): chord tone 14, semitone neighbour 8, other 7, octave 4 (of 99 found). Tune: chord tone 6, other 10, octave 2, neighbour 1.
**Right note against decision delay** (delay = stroke detection + 15 ms + window; note sounds from the delay on), true stroke times, `pitch_pk`, root 0.75, stay 0:
| delay | real takes tune / held-out | simulated ringing line 200 / 150 / 120 ms |
|---|---|---|
| 30 ms | 16% / 23% | 17 / 15 / 3% |
| 50 ms | 63% / 56% (66% / 63% with stay 0.25) | 97 / 92 / 87% |
| 80 ms | 81% / 79% (84% / 78% with stay) | 100 / 100 / 100% |
| 120 ms | 84% / 78% | 100 / 100 / 100% |
So: **the simulated ringing line is solved from an 80 ms delay (92% at 50 ms); the real takes stop at about 80% (held-out 78-79%) whatever the delay beyond 80 ms.** With a 50 ms delay the real takes are at 56-66%.

### 13.3 Gate, on real passages (rule: stay 0.25, root 0.75, staged)
- Every stroke with an attack: repeated notes 11/11, simulated line 17/17, strum 5/6; over whole takes only 96/146 (tune) and 99/115 (held-out) of the bass-part strokes get a note: the stroke detector misses faint strokes. **Fail on whole takes.**
- Right note: **repeated notes (real guitar, rock90 4.0-6.6 s) 7/11 = 64%** (early 6); **simulated line 14/17 = 82%** on this one 24-note line (92% at 150 ms in the random-line test, with true stroke times); **strum (rock142) 3/6 = 50%**, with a neighbour and a chord tone among the three wrong. Whole takes: 80% / 67% of the strokes found (tune / held-out). **Fail (gate: 90% repeated notes and line, 80% strum with no neighbours).**
- Extra notes: 14 notes for 11 strokes in the repeated passage, 11 for 6 in the strum, 0 re-attacks (a stroke above G3 re-attacks the sounding note; none did here: the extra strokes were judged to be low notes).
- Level spread and decay: spread 0.5-1.7 dB (real played 8.4; the assembled 0.3); decay -15 dB/s measured (real -5.6 to -13). Not matched; see 13.1.
- Pictures I looked at: `tour/round5-line.png`, `round5-rep.png`, `round5-strum.png` (real / A / new). Line: equal levels, sustained, separate steps, like the real bass. Repeated notes: equal levels and sustain now, an extra note at the start of the cut and the revision blur; the pitch differs from the real bass's one note in places.
**What limits it:** (1) the guitar is a mono pickup of all strings: in a strum the lowest note is not the strongest and chord tones compete (chord-tone errors are the biggest class); (2) the window: a note decided at 50 ms is 56-66% on real takes, at 80 ms about 80%, and the ringing line is only fully solved at 80 ms; (3) the stroke detector misses 14-34% of the faint strokes; (4) the annotated truth (lowest note under 200 Hz) is itself a judgement for strums. **A delay of about 80 ms would pass the simulated line (92-100%) but not the real takes (about 80%); I found no delay that passes 90% on the real repeated notes.** An 80 ms delay was not judged by ear and is probably too long for playing in time.
### 13.4 Not done
Nothing in a block; no tour 5; no audio proposed to the owner this round. Not tried: a better chord-root rule (tracking the lowest string using the notes already played, or the previous chord), a per-key prior, hammer-on/pull-off strokes without a pick transient, the 12-string takes, a stroke detector tuned for faint strokes, matching the decay to -8 dB/s exactly.
