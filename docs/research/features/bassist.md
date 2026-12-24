# Bassist (`HX_BASSIST=1`, `tools/patch_bassist.py`, `src/sharc/bassist.asm`, `tools/bassist/`, `tools/sharc/tosharc.py`, `tools/sharc/sharc_pack.py`, `tools/features/bassist.py`)

A block that plays a bass an octave under the guitar: guitar in, one bass voice out, the guitar itself not passed on. HX Stomp only. Status tags as in [conventions.md](../conventions.md).

**[verified on unit, trial build]** below means a build of 2026-12-24 made from another branch, with an earlier version of the kernel (without the four fixes under [Knobs, bad samples and opening](#knobs-bad-samples-and-opening)) and the same packed format, 1 NAM slot and other DSP features, run from RAM on one HX Stomp. The build this branch makes has not run on a unit: its place in Block 3, its primitive and the features beside it differ.

## The model

- Pitch/Synth > Mono > Bassist (`HD2_PitchBassistMono`), preset ID 383, DSP cost 590, a copy of `L6SPB_PolyPitch` (block kind 24) on a mono effect host, like [Hold Sustain](hold-sustain.md). Its primitive is the next free one (`tools/fx_block.py`), taken after Hold Sustain's and before the MIDI and Phones blocks', so no build without Bassist moves [verified offline: tests].
- Knobs: Voice (list: Precision, Jazz, Hofner, Acoustic, Moog; pid 5), Tone (pid 8), Body (pid 7), Range (pid 6), all 0..10, Level (pid 9, −60..+12 dB, 0 by default). A hidden On (bool, pid 10, `followEnable`) follows the block's bypass, as Hold Sustain's Hold: the kernel keeps running while off and outputs silence [verified on unit, trial build: off is silent].
- The block starts on: it needs none of the created-off lists or snapshot hooks Hold Sustain and the Metronome use.

## The kernel

- A study in Python on recorded guitar, rewritten in C (`tools/bassist/reference.c`, sample by sample, single precision, no look-ahead), then written for the SHARC by `tools/bassist/kernel.py` through `tools/sharc/tosharc.py`. `tools/bassist/tables.py` holds the voices' numbers.
- The input is decimated to 6 kHz. A bank of bands finds the note, one decision a millisecond; the voice is up to ten harmonics of the note an octave down, their levels per voice, with the stroke's force taken from the input. The Moog is a synthesizer-like voice chosen by ear, and none of the voices is a measurement or sample of the instrument it is named for. The output is 8 samples late.
- In `ssim` the kernel against `reference.c` is under −30 dB apart on synthetic notes in the tests, and −49 to −65 dB on one take of real chords, level within 0.02 dB [verified offline]. On a unit the five voices play at the reference's level, their spectra differing from it about as much as the reference differs from itself after another history [verified on unit, trial build].
- On recorded guitar the reference plays the right note about 90% of the time and invents a note in 2-3% [verified offline: the study, recordings not in the repository]. A new note is heard about 66 ms after its stroke (median).

## Room, packing and load

- Plain, the kernel is 3,042 words of code and data and its Entry 2 blocks would not fit beside NAM A2 Lite. `tools/sharc/sharc_pack.py` packs it with a small context-mixing arithmetic coder to 1,520 words (at its 1 NAM slot place), with an opener of 212 instructions that unpacks it where it runs, two instructions a call: 1,014 calls (0.34 s) once after power-up, silent until then, each call about what a call of the playing block takes (mean 5,900 instructions, at most 6,700, in ssim). A wrong checksum leaves it silent [verified offline: ssim; the trial build's opening, four instructions a call, verified on unit].
- Room: 6,150 words of Block 3, data only as far as `tools/block3.py` sees, at the **bottom** of the room (`block3.BOTTOM`): the kernel's packed size depends on its address, so it has one place per NAM slot count, whatever else is built in. It fits beside 1 NAM slot or none. Entry 2: 7,536 bytes, 532 more with no NAM (it packs worse there) [verified offline: builds].
- Instructions a call while playing, on real takes: mean 5,561, at most 8,667 (8,689 with the knobs at their ends) of the call's 150,000 cycles [verified offline: the study]. The instance uses 517 words.
- DSP load: 18.15% on the unit's meter with an empty preset playing, 24.0% with the block, so 5.9%; two blocks 30% (the trial build's kernel, which takes some 20 instructions a call less). NAM A2 Lite alone 41.8%, Bassist into it 47.2% [verified on unit, trial build].
- With NAM in the same build and a real capture, the NAM block's output equalled the installed build's to −138 dB [verified on unit, trial build].

## Knobs, bad samples and opening

[verified offline: ssim, `tests/test_bassist.py`; none of this has run on a unit]

- **Knobs thrown while a note rings.** Tone turned down burst, up to 20 dB louder: the low-pass's gain sits before filters that remember, still full at the old gain. What they hold is now brought to the new gain. Tone and Body also go to their place at 0.2 a millisecond (50 ms from end to end), since thrown at once they clicked.
- **Changing Voice gives a dip of about 60 ms**: the new voice comes in once the old one has faded out, or it would click.
- **A bad sample** (no number, infinite, or above +48 dBFS below 180 Hz) used to stay in the filters until the preset was loaded again. That call is now silent and the next starts afresh; the bass is back in about 75 ms.
- **The opener** took four instructions a call, about twice the block's load while it ran; it now takes two.
- With every knob still, the output is bit for bit the earlier kernel's.

## A chip fact

- `DM(table, I)`, with a data address in the instruction and a bare index in the I register, loses a store and reads 0 [verified on unit]. The whole address has to be in I. `tools/sharc/ssim.py` raises on the pattern.

## Not tried

A build of this branch on a unit; a preset saved with the block off and loaded; snapshots switching it; HX Edit with such a preset, and such a preset on stock firmware; a build with no NAM slot on a unit; HX Stomp XL (not ported: `build.py` refuses it).
