# Bassist (`HX_BASSIST=1`, `tools/patch_bassist.py`, `src/sharc/bassist.asm`, `tools/bassist/`, `tools/sharc/tosharc.py`, `tools/sharc/sharc_pack.py`, `tools/features/bassist.py`)

A block that plays a bass an octave under the guitar: guitar in, one bass voice out, the guitar itself not passed on. HX Stomp only. Status tags as in [conventions.md](../conventions.md).

**[verified on unit, trial build]** below means a build of 2026-12-24 made from another branch, with the same kernel instructions (checked against this branch's `src/sharc/bassist.asm`) and the same packed format, 1 NAM slot and other DSP features, run from RAM on one HX Stomp. The build this branch makes has not run on a unit: its place in Block 3, its primitive and the features beside it differ.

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

- Plain, the kernel is 2,952 words of code and its Entry 2 blocks would not fit beside NAM A2 Lite. `tools/sharc/sharc_pack.py` packs it with a small context-mixing arithmetic coder to 1,479 words (at its 1 NAM slot place), with an opener of 214 instructions that unpacks it where it runs over the first 492 calls (0.16 s), silent until then. A wrong checksum leaves it silent [verified offline: ssim; the opening verified on unit, trial build].
- Room: 6,060 words of Block 3, data only as far as `tools/block3.py` sees, at the **bottom** of the room (`block3.BOTTOM`): the kernel's packed size depends on its address, so it has one place per NAM slot count, whatever else is built in. It fits beside 1 NAM slot or none. Entry 2: 7,384 bytes, 500 more with no NAM (it packs worse there) [verified offline: builds].
- DSP load: 18.15% on the unit's meter with an empty preset playing, 24.0% with the block, so 5.9%; two blocks 30%. NAM A2 Lite alone 41.8%, Bassist into it 47.2% [verified on unit, trial build].
- With NAM in the same build and a real capture, the NAM block's output equalled the installed build's to −138 dB [verified on unit, trial build].

## A chip fact

- `DM(table, I)`, with a data address in the instruction and a bare index in the I register, loses a store and reads 0 [verified on unit]. The whole address has to be in I. `tools/sharc/ssim.py` raises on the pattern.

## Not tried

A build of this branch on a unit; a preset saved with the block off and loaded; snapshots switching it; HX Edit with such a preset, and such a preset on stock firmware; a build with no NAM slot on a unit; HX Stomp XL (not ported: `build.py` refuses it).
