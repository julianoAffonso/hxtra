# How the Bassist was made

[Português](README.pt-BR.md)

The notes, measuring programs and graphs behind the **Bassist** block: guitar in, one bass note an octave down. The block itself is in [`tools/suboct/block`](../../tools/suboct/block) and [`tools/patch_bass.py`](../../tools/patch_bass.py).

| Folder | What is in it |
|---|---|
| [`SOURCES.md`](SOURCES.md) | Every recording used, with its page, authors and licence |
| [`notes/FINDINGS.md`](notes/FINDINGS.md) | Why the early versions did not sound like a bass, measured, and what was tried |
| [`prototype/`](prototype) | The block as a Python model, from the first version to the sixth, and its measures. Start with `BLOCK.md`, `CHAIN.md` and `METRICS.txt` |
| [`prototype/learn/`](prototype/learn) | The rules that choose the note, tried against GuitarSet's written notes |
| [`voices/`](voices) | How the five voices were fitted to recordings of real basses |
| [`follower/`](follower) | Fast strums, wrong notes and the delay, one cause at a time |
| [`compare/`](compare) | The comparison with the stock octave and pitch blocks, and the video |
| [`graphs/`](graphs) | Each voice beside its real bass |

## Before you use it

- **This is a workshop, not a product.** The programs are as they were used, not run again from here. `PATH_TO` marks a folder to fill in.
- **No sound is stored here**, only where to get it. The numbers come from those recordings and from one HX Stomp, not from every guitar.
- **No Line 6 firmware or code is here.** The stock blocks were measured from outside: sound in, sound out.
- The notes are from the day they were written. Where they differ from the block, the block is right.
- A voice is a table of numbers fitted to recordings. None contains a sample.
