"""The Bassist block's kernel (tools/suboct/block), in the SHARC simulator: as Entry 2 carries it, packed, it opens to the very words and plays; a bad sample does not stay; Tone and Voice
thrown while a note rings do not burst; and bass_block.asm is what its generator writes. No firmware is needed. The long checks are beside the kernel: check.py, jump_eval.py, bad_eval.py."""
import copy
import math
import os
import struct
import sys

import pytest

np = pytest.importorskip('numpy')
BLOCK = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'suboct', 'block')
sys.path += [os.path.join(BLOCK, '..'), BLOCK]

import block3
import pack
import patch_bass
import sasm
import ssim

FLAGS = {'HX_NAM_SLOTS': '1', **{f: '1' for f in ('HX_FX_GATE', 'HX_GATE_SC', 'HX_IO_METER', 'HX_OVERLOAD_GUARD', 'HX_LOAD_METER')}}
I0, IN, OUT = 0xB3000, 0xB8000, 0xB8100
JAZZ, HOFNER = 1, 2


def knob(sim, word, value):
    sim.wr(I0 + word, value if isinstance(value, int) else ssim.f2b(value))


def fresh(sim, voice=JAZZ, tone=5.0):
    for k in range(patch_bass.INSTANCE['dm_words']):
        sim.wr(I0 + k, 0)
    for word, value in ((5, voice), (6, 10.0), (7, 5.0), (8, tone), (9, 0.0), (10, 1)):
        knob(sim, word, value)
    return sim


def call(sim, entry, x):
    for k in range(16):
        sim.wr(IN + k, x[k] if isinstance(x[k], int) else ssim.f2b(x[k]))
    for reg, value in ((0x10, I0), (0x11, IN), (0x12, OUT), (0x13, 0xB4000)):
        sim.set(reg, value)
    sim.call(entry, limit=100000)
    return [ssim.b2f(sim.rd(OUT + k)) for k in range(16)]


def note(b):
    return [0.2 * math.sin(2 * math.pi * 110 * (16 * b + k) / 48000) + 0.08 * math.sin(4 * math.pi * 110 * (16 * b + k) / 48000) for k in range(16)]


def play(sim, entry, at, n):
    return [v for b in range(at, at + n) for v in call(sim, entry, note(b))]


def peak(y):
    return max(map(abs, y))


def test_it_opens_to_the_very_words_and_plays(monkeypatch):
    for f in [k for k in os.environ if k.startswith('HX_')]:
        monkeypatch.delenv(f)
    for f, v in FLAGS.items():
        monkeypatch.setenv(f, v)
    lo, hi = patch_bass.region()
    secs, entry, facts = pack.plan(lo, hi)
    sim = fresh(ssim.Sim())
    for kind, addr, words in secs:
        getattr(sim, kind).update(zip(range(addr, addr + len(words)), words))
    keep = [r for r in range(0x14, 0x18)] + [r for r in range(0x34, 0x38)]              # I4..I7, L4..L7
    for calls in range(1, 1200):
        for r in range(16):
            sim.setR(r, 77777 * r)
        for r in keep:
            sim.set(r, r)
        assert not any(call(sim, entry, [0.5] * 16)), 'silent while it opens'
        assert [sim.R(r) for r in range(16)] == [77777 * r for r in range(16)] and [sim.get(r) for r in keep] == keep
        if sim.rd(facts['left']) in (0, 0xFFFFFFFF):
            break
    assert sim.rd(facts['left']) == 0, 'the sum comes out'
    assert calls < 1050, 'open within 0.35 s'
    assert [sim.rd(lo + k) for k in range(len(facts['words']))] == facts['words']
    # the simulator keeps 48-bit code apart from data; the chip has one memory: the opened words, two instructions in three
    for p in range(facts['kpm'], facts['kpm'] + len(facts['code']), 2):
        raw = struct.pack('<3I', *[sim.rd(block3.nw(p) + k) for k in range(3)])
        sim.pm[p], sim.pm[p + 1] = int.from_bytes(raw[:6], 'little'), int.from_bytes(raw[6:], 'little')
    assert peak(play(sim, entry, 0, 240)) > 0.05


@pytest.fixture(scope='module')
def kernel():
    text = open(os.path.join(BLOCK, 'bass_block.asm')).read().replace('BS_DM_BASE', '0xC0000').replace('BS_PM_BASE', '0x8C200')
    secs, sym = sasm.assemble(text, 'bass_block.asm')
    return secs, sym['CUSTOM_AMP_ENTRY']


@pytest.fixture(scope='module')
def ringing(kernel):
    """a note that has rung 0.12 s with Tone at 10 -> the simulator, its peak"""
    sim = ssim.Sim()
    sim.load(kernel[0])
    y = play(fresh(sim, tone=10.0), kernel[1], 0, 360)
    return sim, peak(y[-60 * 16:])


@pytest.mark.parametrize('bad', [0x7FC00000, 0xFF800000, 1e30], ids=['nan', 'minus infinity', '1e30'])
def test_a_bad_sample_is_silence_and_then_the_bass_again(kernel, ringing, bad):
    sim, x = copy.deepcopy(ringing[0]), note(360)
    x[5] = bad
    assert call(sim, kernel[1], x) == [0.0] * 16
    y = play(sim, kernel[1], 361, 260)
    assert all(map(math.isfinite, y)) and 0.5 < peak(y[-60 * 16:]) / ringing[1] < 1.5


def test_tone_thrown_down_does_not_burst(kernel, ringing):
    """thrown at once it came out up to 20 dB louder: the low-pass's gain sat before filters still full at the old one"""
    sim = copy.deepcopy(ringing[0])
    knob(sim, 8, 0.0)
    assert peak(play(sim, kernel[1], 360, 180)) < 1.1 * ringing[1]


def test_another_voice_comes_in_after_a_fade(kernel, ringing):
    sim = copy.deepcopy(ringing[0])
    knob(sim, 5, HOFNER)
    y = play(sim, kernel[1], 360, 180)
    assert peak(y) < 1.1 * ringing[1] and peak(y[-60 * 16:]) > 0.3 * ringing[1] and sim.rd(I0 + 12) == HOFNER
    step = max(abs(a - 2 * b + c) for a, b, c in zip(y, y[1:], y[2:]))
    assert step < 0.0005, 'no click (0.001 and more thrown at once)'


def test_a_build_without_the_room_says_so():
    lo, hi = block3.room(2)
    with pytest.raises(SystemExit, match='words short'):
        pack.plan(hi - 4500, hi)


def test_the_kernel_in_the_repository_is_the_generators():
    pytest.importorskip('scipy')
    generator = pytest.importorskip('kernel', reason='the generator (kernel.py and the study it reads) is not in this tree')
    assert generator.build(False) == open(os.path.join(BLOCK, 'bass_block.asm')).read()
