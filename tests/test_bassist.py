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


@pytest.mark.parametrize('level', (False, True), ids=['plain', 'level stage'])
def test_it_opens_to_the_very_words_and_plays(monkeypatch, level):
    for f in [k for k in os.environ if k.startswith('HX_')]:
        monkeypatch.delenv(f)
    for f, v in {**FLAGS, **({'HX_BASSIST_LEVEL': '1'} if level else {})}.items():
        monkeypatch.setenv(f, v)
    lo, hi = patch_bass.region()
    secs, entry, facts = pack.plan(lo, hi)
    sim = fresh(ssim.Sim())
    for kind, addr, words in secs:
        getattr(sim, kind).update(zip(range(addr, addr + len(words)), words))
    keep = [r for r in range(0x14, 0x18)] + [r for r in range(0x34, 0x38)]              # I4..I7, L4..L7
    for calls in range(1, 1400):
        for r in range(16):
            sim.setR(r, 77777 * r)
        for r in keep:
            sim.set(r, r)
        assert not any(call(sim, entry, [0.5] * 16)), 'silent while it opens'
        assert [sim.R(r) for r in range(16)] == [77777 * r for r in range(16)] and [sim.get(r) for r in keep] == keep
        if sim.rd(facts['left']) in (0, 0xFFFFFFFF):
            break
    assert sim.rd(facts['left']) == 0, 'the sum comes out'
    assert calls < 1300, 'open within 0.43 s'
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


# the level stage's words of the instance (bass_block.asm, lv_in): the noise it has learnt, the recent stroke peak, the gain it has on, how many
# seconds it has heard (2 and more: a soft stroke counts), and whether it holds the bass shut. The learning itself takes seconds: the tests set it
NOISE, PEAK, GAIN, KNOWN, SHUT, HUM = I0 + 523, I0 + 524, I0 + 525, I0 + 537, I0 + 539, I0 + 542


def soft(b, size):
    """the note above, its peak about `size`, fading over 0.2 s"""
    return [v * size / 0.25 * math.exp(-(16 * b + k) / 9600) for k, v in enumerate(note(b))]


def warmed(kernel, noise=0.0, stroke=0.0):
    """stroke: the recent stroke peak, as after some playing (from nothing the first stroke is believed only 0.36 s later)"""
    sim = ssim.Sim()
    sim.load(kernel[0])
    call(fresh(sim), kernel[1], [0.0] * 16)
    sim.wr(KNOWN, 2)
    sim.wr(NOISE, ssim.f2b(noise))
    sim.wr(PEAK, ssim.f2b(stroke))
    return sim


@pytest.mark.parametrize('size, low, high', [(0.25, 1.0, 1.0), (0.0015, 3.0, 32.0)], ids=['loud: left alone', 'quiet: brought up'])
def test_a_quiet_guitar_is_brought_up_and_a_loud_one_is_left_alone(kernel, size, low, high):
    sim = warmed(kernel, stroke=size)
    y = [v for b in range(375) for v in call(sim, kernel[1], soft(b, size))]
    assert low <= ssim.b2f(sim.rd(GAIN)) <= high
    assert peak(y) > 0.001, 'the bass sounds'


class Stage:
    """the level stage alone, as the kernel's step calls it: a sample at 6 kHz in, the same sample with its gain out"""

    def __init__(self):
        text = open(os.path.join(BLOCK, 'bass_block.asm')).read().replace('BS_DM_BASE', '0xC0000').replace('BS_PM_BASE', '0x8C200')
        secs, sym = sasm.assemble(text, 'bass_block.asm')
        self.sim, self.entry = ssim.Sim(), sym['LV_IN']
        self.sim.load(secs)
        for k in range(patch_bass.INSTANCE['dm_words']):
            self.sim.wr(I0 + k, 0)
        for reg, value in ((0x10, I0), (0x12, I0 + 128), (0x18, sym['BS_POOL'] + 32), (0x2C, 1), (0x24, 1)):
            self.sim.set(reg, value)
        self.n = 0

    def strokes(self, size, seconds):
        """a 100 Hz note struck every 0.25 s, its peak `size`: -> the largest sample out over the last half second, and the gain then"""
        out, steps = [], int(seconds * 6000)
        for k in range(steps):
            x = size * math.exp(-(self.n % 1500) / 600) * math.sin(2 * math.pi * 100 * self.n / 6000)
            self.sim.wr(I0 + 131, ssim.f2b(x))
            self.sim.call(self.entry, limit=5000)
            self.n += 1
            if k >= steps - 3000:
                out.append(abs(ssim.b2f(self.sim.rd(I0 + 131))))
        return max(out), ssim.b2f(self.sim.rd(GAIN))


def test_softer_in_is_softer_out_and_never_mute_in_any_order():
    stage, heard = Stage(), {}
    stage.strokes(0.05, 3.0)                            # loud first: the stage has known louder than all that follows
    for size in (0.05, 0.01, 0.0025, 0.000625):
        out, gain = stage.strokes(size, 2.5)            # judged from 2 s on: a softer passage is taken up in 1.5 to 2 s
        heard[size] = out, gain
    out = [heard[s][0] for s in (0.05, 0.01, 0.0025, 0.000625)]
    assert out == sorted(out, reverse=True) and heard[0.05][1] == 1.0
    for size, (o, gain) in heard.items():
        seen = size if size >= 0.0145 else 0.0145 * (size / 0.0145) ** 0.06
        assert abs(20 * math.log10(o / seen)) < 3.0, (size, gain)
    again, _ = stage.strokes(0.0025, 2.0)               # and upwards: the same as on the way down
    assert abs(20 * math.log10(again / heard[0.0025][0])) < 1.0


@pytest.mark.parametrize('mains', (50, 60))
def test_hum_after_soft_playing_is_shut_until_something_is_played(mains):
    stage = Stage()
    stage.strokes(0.003, 3.0)
    assert ssim.b2f(stage.sim.rd(GAIN)) > 2 and stage.sim.rd(HUM) == 0, 'a soft player: brought up, and not taken for hum'
    held = []
    for k in range(18000):                              # the player stops and the hum stays: 1.6 times as large as their strokes
        t = stage.n / 6000
        x = 0.003 * (math.sin(2 * math.pi * mains * t) + 0.5 * math.sin(4 * math.pi * mains * t) + 0.3 * math.sin(6 * math.pi * mains * t))
        stage.sim.wr(I0 + 131, ssim.f2b(x))
        stage.sim.call(stage.entry, limit=5000)
        stage.n += 1
        held.append(stage.sim.rd(HUM))
    assert held.index(1) < 0.3 * 6000 and all(held[int(0.3 * 6000):]), 'shut within 300 ms, and stays'
    stage.strokes(0.003, 1.0)
    assert stage.sim.rd(HUM) == 0, 'played again'


def test_under_the_noise_it_shuts(kernel):
    sim = warmed(kernel, 3e-4, 0.0015)
    hum = [3e-5 * math.sin(2 * math.pi * 120 * k / 48000) for k in range(48000)]
    for b in range(375):
        call(sim, kernel[1], soft(b, 0.0015))
    for b in range(375, 1800):
        call(sim, kernel[1], [hum[(16 * b + k) % 48000] for k in range(16)])
    assert sim.rd(SHUT) == 1 and ssim.b2f(sim.rd(GAIN)) > 3, 'the gain is on and nothing stands above the noise'


def test_the_instance_holds_every_word_the_first_call_clears(kernel):
    sim = ssim.Sim()
    sim.load(kernel[0])
    fresh(sim)
    last = I0 + patch_bass.INSTANCE['dm_words']
    for k in range(last, last + 64):
        sim.wr(k, 0x7FC01234)
    play(sim, kernel[1], 0, 4)
    assert all(sim.rd(k) == 0x7FC01234 for k in range(last, last + 64))
    assert HUM < last and sim.rd(SHUT) == 0 and sim.rd(HUM) == 0


def test_a_build_without_the_room_says_so():
    lo, hi = block3.room(2)
    with pytest.raises(SystemExit, match='words short'):
        pack.plan(hi - 4500, hi)


def test_the_kernel_in_the_repository_is_the_generators():
    import kernel as generator
    assert generator.build() == open(os.path.join(BLOCK, 'bass_block.asm')).read()
    assert generator.build(stage=False) == open(os.path.join(BLOCK, 'bass_plain.asm')).read()


# the knobs that are floats: the instance's word, its default, its least and most (tools/patch_bass.py PARAMS)
KNOBS = {'Range': (6, 10.0, 0.0, 10.0), 'Body': (7, 5.0, 0.0, 10.0), 'Tone': (8, 5.0, 0.0, 10.0), 'Level': (9, 0.0, -60.0, 12.0)}
BAD_BITS = (0x7FC00000, 0xFFFFFFFF, 0x7F800000, 0xFF800000, ssim.f2b(1e30), ssim.f2b(-1e30))


@pytest.mark.parametrize('name', KNOBS)
@pytest.mark.parametrize('bits', BAD_BITS, ids=['nan', 'all ones', 'infinity', 'minus infinity', '1e30', '-1e30'])
def test_any_bits_in_a_knob_give_a_bounded_bass_and_the_knob_still_works_after(kernel, ringing, name, bits):
    word, default, _, _ = KNOBS[name]
    sim = copy.deepcopy(ringing[0])
    knob(sim, 8, 10.0)
    knob(sim, word, bits)
    y = play(sim, kernel[1], 360, 180)
    assert all(map(math.isfinite, y)) and peak(y) < 4.5 * ringing[1], '12 dB over at most'
    knob(sim, word, 10.0 if name == 'Tone' else default)      # Tone back where the note was rung
    y = play(sim, kernel[1], 540, 360)
    assert all(map(math.isfinite, y)) and 0.5 < peak(y[-60 * 16:]) / ringing[1] < 1.5


@pytest.mark.parametrize('name', KNOBS)
def test_a_knob_past_its_range_sounds_as_at_its_end(kernel, ringing, name):
    word, _, low, high = KNOBS[name]
    for past, end in ((low - 7.0, low), (high + 7.0, high)):
        got = []
        for value in (past, end):
            sim = copy.deepcopy(ringing[0])
            knob(sim, word, value)
            got.append(play(sim, kernel[1], 360, 120))
        assert got[0] == got[1], f'{name} {past} as {end}'
