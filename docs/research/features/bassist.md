# Bassist (`HX_BASSIST=1`, `tools/patch_bassist.py`, `src/sharc/bassist.asm`, `src/sharc/bassist_level.asm`, `tools/bassist/`, `tools/sharc/tosharc.py`, `tools/sharc/sharc_pack.py`, `tools/features/bassist.py`)

A block that plays a bass an octave under the guitar: guitar in, one bass voice out, the guitar itself not passed on. HX Stomp only. Status tags as in [conventions.md](../conventions.md).

**[verified on unit, trial build]** below means a build of 2026-12-24 made from another branch, with an earlier version of the kernel (without the four fixes under [Knobs, bad samples and opening](#knobs-bad-samples-and-opening)) and the same packed format, 1 NAM slot and other DSP features, run from RAM on one HX Stomp. That build's place in Block 3, its primitive and the features beside it differ from this branch's.

**[verified on unit, 2026-12-30]** means: a build of this branch with the level stage (the setup page's set with 1 NAM block, the FX Loop gate, Bassist and its level stage), run from RAM on one HX Stomp. "Before" is the kernel this branch had until then, installed on the same unit in the fork's own build, on the same passages. A build of this branch without the level stage has not run on a unit.

## The model

- Pitch/Synth > Mono > Bassist (`HD2_PitchBassistMono`), preset ID 383, DSP cost 590, a copy of `L6SPB_PolyPitch` (block kind 24) on a mono effect host, like [Hold Sustain](hold-sustain.md). Its primitive is the next free one (`tools/fx_block.py`), taken after Hold Sustain's and before the MIDI and Phones blocks', so no build without Bassist moves [verified offline: tests].
- Knobs: Voice (list: Precision, Jazz, Hofner, Acoustic, Moog; pid 5), Tone (pid 8), Body (pid 7), Range (pid 6), all 0..10, Level (pid 9, −60..+12 dB, 0 by default). A hidden On (bool, pid 10, `followEnable`) follows the block's bypass, as Hold Sustain's Hold: the kernel keeps running while off and outputs silence [verified on unit, trial build: off is silent].
- The block starts on: it needs none of the created-off lists or snapshot hooks Hold Sustain and the Metronome use.

## The kernel

- A study in Python on recorded guitar, rewritten in C (`tools/bassist/reference.c`, sample by sample, single precision, no look-ahead), then written for the SHARC by `tools/bassist/kernel.py` through `tools/sharc/tosharc.py`. `tools/bassist/tables.py` holds the voices' numbers.
- The input is decimated to 6 kHz. A bank of bands finds the note, one decision a millisecond; the voice is up to ten harmonics of the note an octave down, their levels per voice, with the stroke's force taken from the input. The output is 8 samples late.
- **The five voices** are tables fitted to single notes of real instruments and made equally loud ([sources](#what-the-voices-were-fitted-to)). None is a sample or a measurement of the instrument's circuit; the Hofner is calculated and chosen by ear, not measured on a Hofner; the Moog is a synthesizer voice chosen by ear. On the Precision and the Jazz the highs now die away as a string's do [verified offline].
- **Fretted notes** (the four stringed voices): a new note is damped first (11–12 ms) and comes on its fret, the frets set to the guitar's own tuning, where the kernel before glided there. A fret chosen while the reading still moved is corrected in the first 150 ms. The Moog moves under the old level as before. A semitone over a note still sounding still slides, and the guitar's own slides come out as separate notes [verified offline]. In one passage of single notes on a unit, the share of voiced time more than 25 cents off the nearest note went from 7.2, 7.3, 6.1, 6.6 and 7.2% before to 3.1, 2.2, 1.9, 3.0 and 5.9% (Precision, Jazz, Hofner, Acoustic, Moog; one passage, measured with our own pitch tracker) [verified on unit, 2026-12-30].
- **High notes:** above about 240 Hz on the guitar (the 3rd fret of the G string) the block is silent, where it used to hold the old note or play a wrong one. On recorded guitar the time with a wrong note there went from 55 to 37% and the silent time from 40 to 57%: an old note ringing on under a high one that no band hears is still heard [verified offline].
- In `ssim` the kernel against `reference.c` is under −30 dB apart on synthetic notes in the tests [verified offline]. A trial build of the earlier kernel played the five voices at the reference's level on a unit [verified on unit, trial build].
- On recorded guitar the earlier reference played the right note about 90% of the time and invented a note in 2–3% [verified offline: the study, recordings not in the repository]; the later changes kept the right notes. A new note is heard about 66 ms after its stroke (median).
- On recorded guitar the reference plays the right note about 90% of the time and invents a note in 2-3% [verified offline: the study, recordings not in the repository]. A new note is heard about 66 ms after its stroke (median).

## Room, packing and load

- Plain, the kernel is 3,192 words of code and data and its Entry 2 blocks would not fit beside NAM A2 Lite. `tools/sharc/sharc_pack.py` packs it with a small context-mixing arithmetic coder to 1,577 words (at its 1 NAM slot place), with an opener of 212 instructions that unpacks it where it runs, two instructions a call: 1,064 calls (0.36 s) once after power-up, silent until then. A wrong checksum leaves it silent [verified offline: ssim; an earlier trial build's opening, four instructions a call, verified on unit].
- Room: 5,751 words of Block 3, data only as far as `tools/block3.py` sees, at the **bottom** of the room (`block3.BOTTOM`): the kernel's packed size depends on its address, so it has one place per NAM slot count, whatever else is built in. It fits beside 1 NAM slot or none, unchanged. The coder's table is 1,700 words (2,100 until 2026-12-31). Its hash constants are the pair that packs this kernel smallest of some 170,000 tried, which more than pays for the smaller table: a kernel that changes much may want the search again, and packs a little larger until then. **Words free of the 5,751:** 487 without the level stage (483 with no NAM), 53 with it (48) [verified offline: `sharc_pack.plan`]. Entry 2: 7,764 bytes, 640 more with no NAM [verified offline: builds]. Beside 1 NAM slot 312 selections of DSP features fit with the block, and 208 with the level stage too (286 and 187 with the table of 2,100 words and the constants before); with no NAM 3,496 of the 4,096 (3,001 before) [verified offline: `block3.fits`].
- Instructions a call while playing: mean 5,708 and at most 8,657 of the call's 150,000 cycles, against 5,564 and 8,670 for the kernel before (+2.6% on average); with the level stage 5,901 and 8,879, against 5,758 and 8,892 [verified offline: ssim, plucked synthetic notes, the five voices]. On a unit the raw DSP reading was 2090 for all five voices in that build [verified on unit, 2026-12-30]; in the fork's own build it was the same for all five as with the kernel before. The instance uses 517 words.
- DSP load: 18.15% on the unit's meter with an empty preset playing, 24.0% with the block, so 5.9%; two blocks 30% (the trial build's kernel, which takes some 20 instructions a call less). NAM A2 Lite alone 41.8%, Bassist into it 47.2% [verified on unit, trial build].
- With NAM in the same build and a real capture, the NAM block's output equalled the installed build's to −138 dB [verified on unit, trial build].

## Knobs, bad samples and opening

[verified offline: ssim, `tests/test_bassist.py`; none of this has run on a unit]

- **Knobs thrown while a note rings.** Tone turned down burst, up to 20 dB louder: the low-pass's gain sits before filters that remember, still full at the old gain. What they hold is now brought to the new gain. Tone and Body also go to their place at 0.2 a millisecond (50 ms from end to end), since thrown at once they clicked.
- **Changing Voice gives a dip of about 60 ms**: the new voice comes in once the old one has faded out, or it would click.
- **A bad sample** (no number, infinite, or above +48 dBFS below 180 Hz) used to stay in the filters until the preset was loaded again. That call is now silent and the next starts afresh; the bass is back in about 75 ms.
- **The opener** took four instructions a call, about twice the block's load while it ran; it now takes two.
- With every knob still, the output is bit for bit the earlier kernel's.

## Soft playing: the level stage (`HX_BASSIST_LEVEL=1`, a box of its own, off unless asked for)

Without it the block fades as the player plays softer, and a soft enough one gets nothing. With it the kernel is `src/sharc/bassist_level.asm`: the same kernel with a stage in front (`tools/bassist/level.py`, hand-written SHARC; `reference.c` has it under `LEVEL`). Without the switch the kernel is the one above, unchanged.

- **What it does.** It takes the recent stroke peak (the largest of the last three halves of 0.5 s in which something was played, and at once a louder one; below 180 Hz). Under 0.0145 (−37 dBFS) it applies a gain, boost only, up to +30 dB, so that the block sees 0.06 dB for each dB under it. At and above it the gain is exactly 1, and the output is bit for bit that of the kernel without the stage.
- **Level** [verified offline: `reference.c` on a sequence of strummed guitar]: playing under about that point no longer fades with the input: in the study's forecast a strum at −24 dB comes out about 0.9 dB under one at −12 dB. On a unit, with the input 18 dB softer the output fell 4.2, 3.4, 4.9, 4.3 and 1.8 dB (Precision, Jazz, Hofner, Acoustic, Moog; runs differ by about 1 dB), against 19, 19, 22, 23 and 16 dB before [verified on unit, 2026-12-30]. In the fork's build of the same kernel a strum fed from −30 to −12 dB came out within 2.2 dB. Above the point the block fades with the input as it does without the stage, so hard playing still comes out louder than soft.
- **Settling.** A softer passage is taken up in 1.5 to 2 s; a louder one at once. The first stroke from silence is believed 0.36 s later.
- **Noise and hum.** A level that neither jumps nor falls for 180 ms is not played: it is shut and muted while the gain is above 1. What is louder than −68 dBFS on average is never learnt as noise (it was −44: a soft, even strum is flat too, and was taken for noise), and no stroke is believed under −70 dBFS. The price: hiss of −57 dBFS or more under very soft playing can bring up a note that was not played [verified offline]. A noise gate on the input block is the remedy for a very noisy input.
- **What is worse** [verified offline, recorded guitar]: hum and hiss under soft playing are brought up with it, and right after the player stops they can come through above those of the block without the stage for a few seconds.
- **Cost.** No more of Block 3: the kernel as it opens (3,627 words) and the packed words fit the same 5,751 (5,703 needed at most, 48 free). Entry 2: 580 bytes more than without it beside 1 NAM slot, 692 with no NAM. The instance uses 543 words. Opening takes 1,209 calls (0.40 s) [verified offline: ssim].
- **What fits less** [verified offline: `block3.fits`]. Beside 1 NAM slot, 208 sets of DSP features fit with the block and its stage for 312 with the block alone; with no NAM nothing is lost.
- **On a unit**, in the fork's build of the same kernel: with hum or hiss at −60 dB still coming in after the last strum, the output is fully silent in about 1 s. The level figures are above.

## Changes since the first version

1. The five voices are new tables, fitted to real instruments, and equally loud.
2. On the stringed voices a new note comes on its fret, with its own start, and no longer slides there.
3. A wrong fret read at the start of a note is corrected within 150 ms.
4. Above what the block can read (about 240 Hz on the guitar) it is silent, not wrong.
5. The level stage (still a box of its own, off unless ticked) no longer takes soft, even playing for noise.
6. The kernel is a little larger; packed better, it takes 5,751 words of Block 3 for 6,150 and 228 bytes more of Entry 2. It opens in 0.36 s (0.4 s with the level stage).

## What the voices were fitted to

No audio is in the repository, and no voice is a sample. Thanks to those who recorded these and let them be used:

| Used for | Source | Licence |
|---|---|---|
| Precision | An old Fender Precision Bass, fingered and picked notes, by **tim.kahn**: [pack 2774](https://freesound.org/people/tim.kahn/packs/2774/) and [pack 9130](https://freesound.org/people/tim.kahn/packs/9130/) | CC BY 4.0 |
| Jazz | [Karoryfer Growlybass](https://github.com/sfzinstruments/karoryfer.growlybass) | CC0 |
| Acoustic | [Karoryfer Meatbass](https://github.com/sfzinstruments/karoryfer.meatbass) | CC0 |
| Acoustic | [University of Iowa Musical Instrument Samples](https://theremin.music.uiowa.edu/MIS.html), double bass | free for any use |
| Hofner (flatwound losses only) | [Karoryfer Swagbass](https://github.com/sfzinstruments/karoryfer.swagbass). The voice is calculated, chosen by ear, not measured on a Hofner | CC0 |
| Moog (the far end of Body) | Three Minimoog recordings by **Garzul**: freesound.org sounds 213656, 213655, 213900 | CC0 |
| Finding notes and the level stage (measured on, not copied) | [GuitarSet](https://zenodo.org/records/3371780), Xi, Bittner, Pauwels, Ye and Bello, ISMIR 2018 | CC BY 4.0 |

## A chip fact

- `DM(table, I)`, with a data address in the instruction and a bare index in the I register, loses a store and reads 0 [verified on unit]. The whole address has to be in I. `tools/sharc/ssim.py` raises on the pattern.

## Not tried

A build of this branch without the level stage on a unit; a preset saved with the block off and loaded; snapshots switching it; HX Edit with such a preset, and such a preset on stock firmware; a build with no NAM slot on a unit; HX Stomp XL (not ported: `build.py` refuses it).
