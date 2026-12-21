#!/usr/bin/env python3
"""frame_words.py - the words of the DSP's outgoing SPI frames that HXtra's DSP code writes for its M4 code, one line per claim.

A frame is 256 words (docs/research/m4/dsp-link.md): the magic in word 0, a header in word 1 (its low half the payload's length,
from word 2), the trailer in word 255. Stock messages are short, so the DSP side of a feature writes its values into the tail
and the M4 side reads them before the stream's receive callback. A feature claims its words here; two features on one word
would each read the other's values (the load meter and the GR meter's Release coefficient both had 251), so claims() fails on
an overlap, and tests/test_frame_words.py holds every source to its line: a branch that takes a word edits this table, and two
branches taking the same word meet here.
"""

SIZE = 256
RESERVED = {0: 'the magic FACEF00D', 1: 'the header: the payload\'s length in its low half', 254: 'read by gr.asm\'s frame search',
            255: 'the trailer D00FECAF'}
NEVER = {253: 'a tag written there never reached the M4 (src/sharc/gr.asm, 2026-10)'}
FIRST = 200                         # nothing below it is claimed: stock payloads start at word 2

WORDS = (   # (first word, how many, the feature whose M4 code reads them, the DSP source that writes them, what they hold)
    (200, 1, 'gr', 'gr.asm', "the GR meter's marker 600DF00D"),
    (216, 3, 'gr', 'gr.asm', 'the window peaks before and after the compressor, and its knobs'),
    (219, 6, 'io_meter', 'io_meter.asm', 'a tag and window count, the input and Main output peaks, their XOR check, the K-weighted sums'),
    (240, 5, 'dsp_probe', 'dsp_probe.asm', "a measuring build's count, sum, clock and load word"),
    (249, 1, 'dsp_meter', 'overload_guard.asm', "the idle task's share for the DSP meter's total (HX_LOAD_METER)"),
    (250, 2, 'gr', 'gr.asm', "the GR meter's window count and Release coefficient"),
    (252, 1, 'overload_guard', 'overload_guard.asm', 'the blocks the overload guard gave away'),
)


def claims(words=WORDS):
    """{word: feature}. Fails on a word claimed twice, a reserved one, one that never reaches the M4, or one outside the tail."""
    out = {}
    for first, count, feature, _, _ in words:
        for w in range(first, first + count):
            if w in out:
                raise SystemExit(f'frame word {w} is claimed by {out[w]} and by {feature}')
            if w in RESERVED or w in NEVER:
                raise SystemExit(f'frame word {w} is not free for {feature}: {({**RESERVED, **NEVER})[w]}')
            if not FIRST <= w < SIZE:
                raise SystemExit(f'frame word {w} of {feature} is outside the tail {FIRST}..{SIZE - 1}')
            out[w] = feature
    return out


def of(feature, words=WORDS):
    """The words a feature's M4 code reads, in order."""
    return [w for first, count, name, _, _ in words if name == feature for w in range(first, first + count)]


def written_by(source, words=WORDS):
    """The words a DSP source writes, in order."""
    return [w for first, count, _, src, _ in words if src == source for w in range(first, first + count)]


def free():
    """The tail's words nobody claims."""
    taken = claims()
    return [w for w in range(FIRST, SIZE) if w not in taken and w not in RESERVED and w not in NEVER]


if __name__ == '__main__':
    for first, count, feature, source, what in WORDS:
        span = f'{first}' if count == 1 else f'{first}..{first + count - 1}'
        print(f'{span:9} {feature:15} {source:20} {what}')
    print('free:', ', '.join(map(str, free())))
