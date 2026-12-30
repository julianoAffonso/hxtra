"""The Bassist block (HX_BASSIST): its generated kernel (tools/bassist/kernel.py), the packed words and the routine that opens them
(tools/sharc/sharc_pack.py), the opened kernel in ssim against tools/bassist/reference.c, its room in Block 3 and Entry 2
(tools/block3.py) and the model tools/patch_bassist.py adds. The signals are made here: no recording is in the repository."""
import copy
import ctypes
import functools
import importlib.util
import math
import random
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import block3
import kit_patch_amp as kit
import m4cache
import patch_amp as pa
import patch_bassist as pb
import sharc_pack
import ssim
from features import bassist as feature
from features import bassist_level as level_feature
from test_block3 import build
from test_click import blob_words, check_counts, pmap
from test_gate import build_steps, ldr_blocks, stock_l6ia

ROOT = Path(__file__).resolve().parent.parent
FLAG = 'HX_BASSIST'
LEVEL = 'HX_BASSIST_LEVEL'
I0, I0B, BI, BO, ENTRY = 0xB3000, 0xB3800, 0xB8000, 0xB8100, 0xB4000
NAM_SLOTS = (1, 0)                      # the only counts the block fits beside
INSTANCE_WORDS = pb.INSTANCE['dm_words']
LEVEL_WORDS = pb.LEVEL_INSTANCE['dm_words']
RATE = 48000


def module(name):
    """tools/bassist/<name>.py, under a name of its own."""
    spec = importlib.util.spec_from_file_location(f'bassist_{name}', ROOT / 'tools' / 'bassist' / f'{name}.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


sys.path.insert(0, str(ROOT / 'tools' / 'bassist'))         # kernel.py imports tables.py
tables = module('tables')


@functools.lru_cache(maxsize=None)
def planned(slots, level=False):
    """sharc_pack.plan at the block's place beside `slots` NAM slots -> (sections, the opener's entry, facts, lo, hi)."""
    lo = block3.room(slots)[0]
    hi = block3.nw(block3.pm_at(lo + pb.ROOM))
    return (*sharc_pack.plan(pb.source(level), lo, hi, pb.LEVEL_TABLE if level else sharc_pack.SLOTS), lo, hi)


class Block:
    """The sections of a build in ssim. call() runs one 16-sample call of the process function at `entry` for the instance at
    i0 and fails if it changes a register; every address written is kept in self.written."""

    def __init__(self, sections, entry, seed=1):
        self.sim = sim = ssim.Sim()
        sim.strict_cbufen = True
        for kind, addr, words in sections:
            if kind == 'pm':
                for k, w in enumerate(words):
                    sim.pm[addr + k] = w
            else:
                for k, w in enumerate(words):
                    sim.dm[addr + k] = w
        self.entry, self.rnd, self.written = entry, random.Random(seed), set()
        write = sim.wr

        def wr(a, v):
            self.written.add(a)
            write(a, v)
        sim.wr = wr

    def instance(self, i0, voice=1, region=10.0, body=5.0, tone=5.0, level=0.0, on=1):
        """An instance as the stock makes one: its first 145 words 0, the rest stale, and the knobs' values."""
        sim = self.sim
        for k in range(INSTANCE_WORDS):
            sim.dm[i0 + k] = 0 if k < 145 else self.rnd.getrandbits(32)
        sim.dm[i0 + 5] = voice
        for k, v in enumerate((region, body, tone, level)):
            sim.dm[i0 + 6 + k] = ssim.f2b(float(v))
        sim.dm[i0 + 10] = on

    def call(self, i0, block, out=BO):
        sim, rnd = self.sim, self.rnd
        for k in range(16):
            sim.dm[BI + k] = ssim.f2b(float(block[k]))
        given = [rnd.getrandbits(32) for _ in range(16)]
        for r, v in enumerate(given):
            sim.setR(r, v)
        other = [q for q in range(0x14, 0x50) if q not in range(0x40, 0x44)]       # the other DAG registers
        for q in other:
            sim.set(q, rnd.getrandbits(8) or 1 if 0x30 <= q < 0x40 else rnd.getrandbits(32) & 0xfffff)
        for q, a in ((0x10, i0), (0x11, BI), (0x12, out), (0x13, ENTRY)):
            sim.set(q, a)
        sim.u[ssim.U_MODE1] |= 0x1000000

        def state():
            return [sim.R(r) for r in range(16)], [sim.get(q) for q in other], sim.u[ssim.U_MODE1]
        before = state()
        start = sim.cycles
        sim.call(self.entry, limit=300000)
        assert state() == before, 'a register changed'
        self.instructions = sim.cycles - start
        return np.array([ssim.b2f(sim.rd(out + k)) for k in range(16)])

    def open(self, facts, i0=I0):
        """Calls until the opener has opened the kernel; checks each call is silent. Returns the calls it took."""
        self.most_opening = 0
        for calls in range(1, 2000):
            assert not self.call(i0, np.full(16, 0.25)).any(), 'sound while opening'
            self.most_opening = max(self.most_opening, self.instructions)
            if self.sim.rd(facts['left']) == 0:
                break
        else:
            raise AssertionError('never opened')
        # the chip has one memory: the code the opener stored as words, to where ssim fetches it from
        at, code = facts['code_at'], facts['code']
        for p in range(at, at + len(code), 2):
            raw = struct.pack('<3I', *[self.sim.dm[block3.nw(p) + k] for k in range(3)])
            self.sim.pm[p], self.sim.pm[p + 1] = int.from_bytes(raw[:6], 'little'), int.from_bytes(raw[6:], 'little')
        return calls


def notes(seconds=0.4, pitches=(110.0, 146.8, 98.0)):
    """Plucked notes, one after the other: eight harmonics that die away, on silence."""
    n = int(RATE * seconds) // 48 * 48
    x = np.zeros(n)
    at = (n - 960) // len(pitches)
    for i, f in enumerate(pitches):
        t = np.arange(n - 960 - i * at) / RATE
        env = np.minimum(1.0, t / 0.002) * np.exp(-t * np.where(t < at / RATE, 4.0, 60.0))
        x[960 + i * at:] += 0.25 * env * sum(np.sin(2 * np.pi * f * h * t) / h ** 1.5 for h in range(1, 9))
    return x.astype(np.float32)


@pytest.fixture(scope='session')
def reference(tmp_path_factory):
    return compiled(tmp_path_factory)


def compiled(tmp_path_factory, *flags):
    """reference.c compiled with flags: play(x, voice, **knobs) -> its output, eight samples late as the block is."""
    cc = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
    if not cc:
        pytest.skip('no C compiler')
    lib = tmp_path_factory.mktemp('bassist') / 'reference.so'
    subprocess.run([cc, '-O2', '-ffp-contract=off', '-shared', '-fPIC', *flags, '-o', str(lib),
                    str(ROOT / 'tools' / 'bassist' / 'reference.c'), '-lm'], check=True)
    c = ctypes.CDLL(str(lib))
    c.bass_size.restype = c.bass_psize.restype = ctypes.c_ulong
    floats = ctypes.POINTER(ctypes.c_float)

    def play(x, voice, **knobs):
        n = len(x) // 48 * 6
        x = np.ascontiguousarray(x[:n * 8], np.float32)
        y = np.zeros(n * 8, np.float32)
        p = tables.params(tables.ORDER[voice], **knobs)
        assert p.nbytes == c.bass_psize()
        s = ctypes.create_string_buffer(c.bass_size())
        c.bass_init(s)
        c.bass_run(s, p.ctypes.data_as(floats), x.ctypes.data_as(floats), y.ctypes.data_as(floats), None, n)
        return y.astype(float)
    return play


def compare(y, z):
    """(how far y is from z, dB under z; y's level against z's, dB)."""
    return 20 * np.log10((y - z).std() / z.std() + 1e-12), 20 * np.log10(y.std() / z.std())


# ---- the sources

def test_the_kernel_is_what_kernel_py_writes():
    kernel = module('kernel')
    made, have = kernel.build(alone=False).splitlines(), Path(pb.ASM).read_text().splitlines()
    assert len(made) == len(have)
    for a, b in zip(made, have):
        if a.startswith('    .word') and a != b:        # the fitted polynomials' last bit differs between numpy builds
            assert np.abs(np.diff([[int(q, 16) for q in re.findall(r'0x\w+', s)] for s in (a, b)], axis=0)).max() <= 2
        else:
            assert a == b
    assert kernel.WORDS <= INSTANCE_WORDS <= kit.FX_BUDGET[1]['dm']
    with_stage, words = kernel.level.splice(Path(pb.ASM).read_text(), kernel.WORDS)
    assert Path(pb.LEVEL_ASM).read_text() == with_stage and words <= LEVEL_WORDS <= kit.FX_BUDGET[1]['dm']


# ---- the room in Block 3 and Entry 2

def test_off_unless_asked_for_and_on_the_page_as_a_dsp_box():
    assert FLAG == feature.FLAG == pb.FLAG and feature.__name__ == 'features.bassist' and not hasattr(feature, 'apply')
    assert FLAG not in m4cache.web_flags() + m4cache.web_options() and FLAG in m4cache.web_dsp()
    assert FLAG not in m4cache.web_dsp(m4cache.XL_UNIT) and pb.PRESET_ID == 383


def test_it_fits_beside_one_nam_slot_or_none():
    assert block3.BOTTOM == (FLAG,) and block3.cost(LEVEL) == 0 and block3.cost(FLAG) == pb.ROOM == 6150
    assert [block3.fits(s, [FLAG]) for s in (3, 2, 1, 0)] == [False, False, True, True]
    assert block3.slots({FLAG: '1'}) == 1
    with pytest.raises(SystemExit, match=f'{FLAG} take 6150 words of Block 3; 2 NAM slots leave 2528'):
        block3.slots({FLAG: '1', block3.VAR: '2'})
    # beside 1 slot: the two features every web page build has and, say, the FX Loop gate and Input Sidechain
    extras = [FLAG, 'HX_IO_METER', 'HX_OVERLOAD_GUARD', 'HX_FX_GATE', 'HX_GATE_SC']
    assert block3.fits(1, extras) and not block3.fits(1, [FLAG, 'HX_GR', 'HX_IO_METER', 'HX_OVERLOAD_GUARD'])


def test_the_others_stay_out_of_its_words():
    others = ['HX_IO_METER', 'HX_OVERLOAD_GUARD', 'HX_FX_GATE', 'HX_GATE_SC']
    for s in NAM_SLOTS:
        env = {f: '1' for f in [FLAG, *others]} | {block3.VAR: str(s)}
        assert block3.place(FLAG, env) == block3.place(FLAG, {block3.VAR: str(s)}) and pb.ROOM <= block3.words(s)
        _, _, _, lo, hi = planned(s)
        assert lo == block3.room(s)[0] and hi <= lo + pb.ROOM
        for f in others:
            assert block3.place(f, env)[0] >= lo + pb.ROOM
            without = {k: v for k, v in env.items() if k != FLAG}
            assert block3.place(f, env) == block3.place(f, without), 'the block moved another feature'


@pytest.mark.parametrize('slots', NAM_SLOTS)
def test_the_packed_kernel_fits_its_words_and_entry2_counts_it(slots):
    secs, entry, facts, lo, hi = planned(slots)
    assert facts['spare'] >= 0 and facts['opener'] < 300 and entry % 2 == 0
    spans = sorted((a, a + len(w)) if k == 'dm' else (block3.nw(a), block3.nw(a) + 3 * -(-len(w) // 2)) for k, a, w in secs)
    assert spans[0][0] >= lo and spans[-1][1] <= hi and all(p[1] <= q[0] for p, q in zip(spans, spans[1:]))
    ldr = sum(((pa.pack_init_l48 if k == 'pm' else pa.pack_init_l32)(a, w) for k, a, w in secs), [])
    ldr += pa.pack_init_l32(0x200058, list(range(1, 9)))        # the primitive's registry record
    assert 4 * len(ldr) == block3.entry2(slots, [FLAG]) - block3.ENTRY2_BASE[slots]


def test_with_no_nam_entry2_has_room_for_every_feature():
    # why m4cache's page may count the block's bytes beside 1 slot everywhere (tools/block3.py ENTRY2_NO_NAM)
    assert block3.entry2(0, [f for f, _ in block3.FEATURES]) <= block3.ENTRY2_MAX
    assert m4cache.box_e2(FLAG) == block3.ENTRY2[FLAG]


# ---- the opener and the opened kernel

@pytest.mark.slow
@pytest.mark.parametrize('slots', NAM_SLOTS)
def test_every_word_opens_as_packed(slots):
    secs, entry, facts, lo, hi = planned(slots)
    block = Block(secs, entry)
    block.instance(I0)
    calls = block.open(facts)
    assert block.most_opening < 7000, 'opening takes more of the DSP than the open block plays with'
    assert calls == len(facts['words']) // 3 and calls * 16 < 0.35 * RATE       # two instructions a call: 0.34 s
    assert [block.sim.dm[lo + i] for i in range(len(facts['words']))] == facts['words']
    outside = [a for a in block.written if not (lo <= a < hi or BO <= a < BO + 16)]
    assert not outside, [hex(a) for a in outside[:8]]


@pytest.mark.slow
def test_a_damaged_word_leaves_it_silent_for_good():
    secs, entry, facts, lo, hi = planned(1)
    packed = max((s for s in secs if s[0] == 'dm' and any(s[2])), key=lambda s: len(s[2]))
    words = list(packed[2])
    words[len(words) // 2] ^= 0x10
    block = Block([('dm', packed[1], words) if s is packed else s for s in secs], entry)
    block.instance(I0)
    for _ in range(len(facts['words']) // 3 + 40):
        assert not block.call(I0, np.full(16, 0.25)).any()
    assert block.sim.rd(facts['left']) == 0xffffffff


def opened(slots, **knobs):
    secs, entry, facts, lo, hi = planned(slots)
    block = Block(secs, entry)
    block.instance(I0, **knobs)
    block.open(facts)
    block.written.clear()
    return block, facts, lo, hi


def play(block, i0, x, out=BO):
    y = []
    most = 0
    for k in range(len(x) // 16):
        y.append(block.call(i0, x[16 * k:16 * k + 16], out))
        most = max(most, block.instructions)
    block.most = most
    return np.concatenate(y)


# each voice and, between them, the knobs' ends: (voice, body, tone, region)
CASES = {'precision': (10.0, 10.0, 4.0), 'jazz': (0.0, 0.0, 10.0), 'hofner': (2.5, 7.0, 10.0), 'acoustic': (10.0, 5.0, 10.0),
         'moog': (7.0, 3.0, 10.0)}


@pytest.mark.slow
@pytest.mark.parametrize('name', CASES)
def test_the_opened_kernel_plays_as_the_reference(reference, name):
    body, tone, region = CASES[name]
    voice = tables.ORDER.index(name)
    block, facts, lo, hi = opened(1, voice=voice, body=body, tone=tone, region=region)
    x = notes()
    y = play(block, I0, x)
    far, level = compare(y, reference(x, voice, body=body, tone=tone, region=region))
    print(f'{name}: {far:.1f} dB apart, level {level:+.2f} dB, {block.most} instructions at most')
    assert far < -30 and abs(level) < 0.3 and np.abs(y).max() > 0.02
    assert block.most < 0.08 * 150000
    outside = [a for a in block.written if not (lo <= a < hi or BO <= a < BO + 16 or I0 <= a < I0 + INSTANCE_WORDS)]
    assert not outside, [hex(a) for a in outside[:8]]
    assert not set(range(facts['code_at'], facts['code_at'] + len(facts['code']))) & block.written


@pytest.mark.slow
def test_two_instances_and_the_output_in_the_inputs_place(reference):
    block, _, _, _ = opened(1, voice=0)
    block.instance(I0B, voice=2)
    x = notes(0.2, (110.0,))
    a, b = [], []
    for k in range(len(x) // 16):
        a.append(block.call(I0, x[16 * k:16 * k + 16], out=BI))
        b.append(block.call(I0B, x[16 * k:16 * k + 16]))
    for voice, y in ((0, a), (2, b)):
        far, level = compare(np.concatenate(y), reference(x, voice))
        assert far < -30 and abs(level) < 0.3, (voice, far, level)


@pytest.mark.slow
def test_turned_off_it_is_silent():
    block, facts, _, _ = opened(1)
    x = notes(0.6, (110.0, 146.8))
    half = len(x) // 32 * 16
    assert np.abs(play(block, I0, x[:half])).max() > 0.02
    block.sim.dm[I0 + 10] = 0
    y = play(block, I0, x[half:])
    assert np.abs(y[int(0.15 * RATE):]).max() < 1e-4, 'the guitar or the bass comes through 0.15 s after it was turned off'


# ---- a bad sample, and knobs thrown while a note rings

JAZZ, HOFNER = 1, 2


def note(b):
    """The b-th block of a 110 Hz note with its octave, ringing for good."""
    t = (16 * b + np.arange(16)) / RATE
    return (0.2 * np.sin(2 * np.pi * 110 * t) + 0.08 * np.sin(4 * np.pi * 110 * t)).astype(np.float32)


def ring(block, at, n):
    return np.concatenate([block.call(I0, note(b)) for b in range(at, at + n)])


@pytest.fixture(scope='module')
def ringing():
    """A note that has rung 0.12 s in an opened Jazz with Tone at 10 -> (the block, its peak)."""
    block, _, _, _ = opened(1, voice=JAZZ, tone=10.0)
    y = ring(block, 0, 360)
    return block, np.abs(y[-960:]).max()


def copied(block):
    """The block as it is, to go on from: its memory, not the write log around it."""
    write = block.sim.__dict__.pop('wr')
    new = copy.deepcopy(block)
    block.sim.wr = write
    new.sim.wr = lambda a, v, w=new.sim.wr: (new.written.add(a), w(a, v))
    return new


@pytest.mark.slow
@pytest.mark.parametrize('bad', [math.nan, -math.inf, 1e30], ids=['nan', 'minus infinity', '1e30'])
def test_a_bad_sample_is_silence_and_then_the_bass_again(ringing, bad):
    block, before = copied(ringing[0]), ringing[1]
    x = note(360)
    x[5] = bad
    assert not block.call(I0, x).any()
    y = ring(block, 361, 260)
    assert np.isfinite(y).all() and 0.5 < np.abs(y[-960:]).max() / before < 1.5


@pytest.mark.slow
def test_tone_thrown_down_does_not_burst(ringing):
    # at once, it came out up to 20 dB louder: the low-pass's gain sits before filters still full at the old one
    block = copied(ringing[0])
    block.sim.dm[I0 + 8] = ssim.f2b(0.0)        # Tone
    assert np.abs(ring(block, 360, 180)).max() < 1.1 * ringing[1]


@pytest.mark.slow
def test_another_voice_comes_in_after_a_fade(ringing):
    block = copied(ringing[0])
    block.sim.dm[I0 + 5] = HOFNER
    y = ring(block, 360, 180)
    assert np.abs(y).max() < 1.1 * ringing[1] and np.abs(y[-960:]).max() > 0.3 * ringing[1]
    assert np.abs(np.diff(y, 2)).max() < 0.0005, 'a click (0.001 and more thrown at once)'


def test_a_build_without_the_room_says_so():
    lo, hi = block3.room(2)
    with pytest.raises(SystemExit, match='words short'):
        sharc_pack.plan(pb.source(), hi - 4500, hi)


# ---- the level stage (HX_BASSIST_LEVEL)

def test_the_level_stage_is_off_unless_asked_for_and_a_box_of_its_own():
    assert LEVEL == pb.LEVEL_FLAG == level_feature.FLAG and not hasattr(level_feature, 'apply')
    assert LEVEL not in m4cache.web_flags() + m4cache.web_options() and LEVEL in m4cache.web_dsp()
    assert LEVEL not in m4cache.web_dsp(m4cache.XL_UNIT) and block3.PART_OF == {LEVEL: FLAG}
    assert not pb.with_level({}) and pb.source() == Path(pb.ASM).read_text() and 'lv_in' not in pb.source()
    assert all(FLAG in c for c in m4cache.combos() if LEVEL in c) and any(LEVEL in c for c in m4cache.combos())


def test_the_level_stage_takes_entry2_and_no_more_of_block_3():
    assert [block3.fits(s, [FLAG, LEVEL]) for s in (3, 2, 1, 0)] == [False, False, True, True]
    assert block3.slots({FLAG: '1', LEVEL: '1'}) == 1
    for s in NAM_SLOTS:
        env = {FLAG: '1', LEVEL: '1', block3.VAR: str(s)}
        assert block3.place(FLAG, env) == block3.place(FLAG, {block3.VAR: str(s)})


@pytest.mark.parametrize('slots', NAM_SLOTS)
def test_with_the_stage_the_packed_kernel_fits_and_entry2_counts_it(slots):
    secs, entry, facts, lo, hi = planned(slots, True)
    assert facts['spare'] >= 0 and facts['opener'] < 300 and entry % 2 == 0
    spans = sorted((a, a + len(w)) if k == 'dm' else (block3.nw(a), block3.nw(a) + 3 * -(-len(w) // 2)) for k, a, w in secs)
    assert spans[0][0] >= lo and spans[-1][1] <= hi and all(p[1] <= q[0] for p, q in zip(spans, spans[1:]))
    ldr = sum(((pa.pack_init_l48 if k == 'pm' else pa.pack_init_l32)(a, w) for k, a, w in secs), [])
    ldr += pa.pack_init_l32(0x200058, list(range(1, 9)))
    assert 4 * len(ldr) == block3.entry2(slots, [FLAG, LEVEL]) - block3.ENTRY2_BASE[slots]


def test_the_stage_without_the_block_is_refused(tmp_path, monkeypatch):
    with pytest.raises(SystemExit, match=f'set {FLAG}=1 too'):
        build_steps(tmp_path, monkeypatch, 'HX_Stomp', {LEVEL: '1', FLAG: ''})


def opened_level(level):
    secs, entry, facts, lo, hi = planned(1, level)
    block = Block(secs, entry)
    block.instance(I0, voice=0)
    block.open(facts)
    block.written.clear()
    return block, lo, hi


def rms_db(y):
    return 20 * np.log10(np.sqrt(np.mean(np.asarray(y, float) ** 2)) + 1e-12)


@pytest.mark.slow
def test_at_the_usual_level_the_stage_changes_nothing_and_brings_a_soft_player_up():
    quiet = np.zeros(int(2.5 * RATE), np.float32)        # the stage takes a soft player for noise until it has heard the input idle
    x = np.concatenate([quiet, notes(1.2, (110.0, 146.8, 98.0, 110.0, 146.8, 98.0))])
    out = {}
    for level in (False, True):
        for gain in (1.0, 0.03, 0.008):             # as played, 30 and 42 dB softer
            block, lo, hi = opened_level(level)
            out[level, gain] = play(block, I0, (x * gain).astype(np.float32))
            outside = [a for a in block.written if not (lo <= a < hi or BO <= a < BO + 16 or I0 <= a < I0 + LEVEL_WORDS)]
            assert not outside, [hex(a) for a in outside[:8]]
            assert block.most < 0.08 * 150000
    assert np.array_equal(out[False, 1.0], out[True, 1.0])
    half = (len(quiet) + len(out[True, 1.0])) // 2  # past the 0.36 s the first stroke waits
    soft, softer, plain, plainer = (rms_db(out[k][half:]) for k in ((True, 0.03), (True, 0.008), (False, 0.03), (False, 0.008)))
    # 12 dB less in, little less out with the stage; without it the softer one fades away
    assert softer > soft - 3 and soft >= plain - 0.5 and plainer < softer - 8, (soft, softer, plain, plainer)


@pytest.mark.slow
@pytest.mark.parametrize('mains', [50.0, 60.0])
def test_with_the_stage_mains_hum_plays_no_note(mains):
    t = np.arange(int(3.0 * RATE) // 16 * 16) / RATE
    hum = 0.001 * sum(a * np.sin(2 * np.pi * mains * h * t) for h, a in ((1, 1.0), (2, 0.5), (3, 0.3)))     # -60 dBFS
    block, _, _ = opened_level(True)
    y = play(block, I0, hum.astype(np.float32))
    assert np.abs(y[int(0.5 * RATE):]).max() < 1e-3


@pytest.mark.slow
def test_the_opened_kernel_with_the_stage_plays_as_the_reference(tmp_path_factory):
    reference = compiled(tmp_path_factory, '-DLEVEL')
    block, _, _ = opened_level(True)
    x = notes(1.2, (110.0, 146.8, 98.0, 110.0, 146.8, 98.0))
    x[len(x) // 2:] *= 0.05                         # soft after loud
    y = play(block, I0, x)
    far, level = compare(y, reference(x, 0, body=5.0, tone=5.0, region=10.0))
    print(f'level: {far:.1f} dB apart, level {level:+.2f} dB')
    assert far < -30 and abs(level) < 0.3


# ---- where the build and the page run it

def test_build_runs_it_after_hold_sustain_and_before_the_other_new_blocks(tmp_path, monkeypatch):
    ran = build_steps(tmp_path, monkeypatch, 'HX_Stomp', {FLAG: '1', 'HX_HOLD_SUSTAIN': '1', 'HX_MIDI_BLOCK': '1',
                                                          'HX_PHONES_BLOCK': '1', 'HX_FX_GATE': '1', 'HX_GR': '1'})
    at = ran.index('tools/patch_bassist.py')
    assert ran.index('tools/patch_hold_sustain.py') < at < ran.index('tools/patch_midi.py') < ran.index('tools/patch_gate.py')
    assert 'tools/patch_bassist.py' not in build_steps(tmp_path, monkeypatch, 'HX_Stomp', {FLAG: ''})


def test_build_refuses_it_on_the_xl(tmp_path, monkeypatch):
    with pytest.raises(SystemExit, match=f'{FLAG} is not ported to the HX Stomp XL'):
        build_steps(tmp_path, monkeypatch, 'HX_Stomp_XL', {FLAG: '1'})


def test_web_worker_runs_it_where_build_py_does():
    js = (ROOT / 'web/firmware-worker.js').read_text()
    at = lambda s: js.index(s, js.index('step(5,'))
    assert at('"tools/patch_hold_sustain.py", "build/') < at('"tools/patch_bassist.py", "build/') \
        < at('"tools/patch_midi.py", "build/')
    for f in ('tools/patch_bassist.py', 'tools/features/bassist.py', 'tools/sharc/sharc_pack.py', 'tools/sharc/tosharc.py',
              'src/sharc/bassist.asm', 'src/sharc/bassist_level.asm', 'tools/features/bassist_level.py'):
        assert f'"{f}"' in js


# ---- the firmware it builds (from the stock file)

@pytest.fixture(scope='module')
def built():
    data = stock_l6ia()
    out, info = pb.add_bassist(data, log=lambda *a: None)
    return data, out, info


@pytest.mark.firmware
def test_the_model_and_its_knobs(built):
    _, out, info = built
    m = kit.parse_entry3_full(kit.get_entry_swapped(out, 3))['models'][info['model_id']]
    assert (m['name'], m['displayName'], m['meta']['category']) == (pb.NAME, 'Bassist', 'pitch')
    assert [(q['name'], q['slot'], q['type']) for q in m['params']] == [
        ('Voice', 1, 2), ('Tone', 2, 3), ('Body', 3, 3), ('Range', 4, 3), ('Level', 5, 3), ('On', 6, 1)]
    p = {q['name']: q for q in m['params']}
    assert [p['Voice']['meta'][str(i)] for i in range(5)] == list(pb.VOICES)
    assert p['On']['meta']['followEnable'] == 'true' and p['On']['default']        # on, when added
    b = blob_words(out, info['blob'])
    pm, nodes, edges, slots = pmap(b)
    check_counts(pm, nodes, edges)
    writer = {nodes[k][3][1]: k for k in nodes if nodes[k][0] == 1}
    assert set(writer) == {5, 6, 7, 8, 9, 10}
    src = {e[1]: e[0] for e in edges}
    assert [src[writer[p]] for p in (5, 8, 7, 6, 9, 10)] == [slots[k] for k in range(1, 7)]


@pytest.mark.firmware
def test_the_image_carries_the_packed_kernel_and_nothing_over_it(built):
    _, out, info = built
    lo, hi = info['place']
    secs, entry, facts = sharc_pack.plan(pb.source(), lo, hi)
    blocks = ldr_blocks(out)
    assert info['entry'] == entry
    record = [b for t, a, b in blocks if t == 4 and a == info['prim'][1]]
    assert record[-1][0] == info['prim'][0] and record[-1][5] == entry
    ours = blocks[-len(secs) - 1:-1]
    for (kind, addr, words), (tag, at, payload) in zip(secs, ours):
        assert at == addr and tag == (5 if kind == 'pm' else 4 if any(words) else 1)
        if tag == 4:
            assert list(payload) == list(words)
    for tag, at, payload in blocks[:-len(secs) - 1]:                    # nothing loaded before it reaches into its words
        if tag in (1, 4, 10) and 0xe0000 <= at < 0xe8000:
            n = len(payload) or 1
            assert at + n <= lo or at >= hi, (hex(at), n)


@pytest.mark.firmware
def test_beside_every_other_new_block_each_has_its_primitive_and_entry3_fits(tmp_path):
    stdout, _ = build(tmp_path, f'HX_NAM_SLOTS=0 HX_HOLD_SUSTAIN HX_MIDI_BLOCK HX_PHONES_BLOCK {FLAG}')
    assert 'ALL OK' in stdout
    prims = re.findall(r'primitive (0x\w{4}) @ 0x\w+ ->', stdout)
    assert len(prims) == len(set(prims)) >= 4, prims


@pytest.mark.firmware
def test_a_build_beside_one_nam_slot(tmp_path):
    stdout, hxf = build(tmp_path, f'HX_NAM_SLOTS=1 {FLAG}')
    assert 'NAM slots: 1' in stdout and 'ALL OK' in stdout and 'tools/patch_bassist.py' in stdout
    data = pa.load_l6ia_from_any(str(hxf))[0]
    secs, entry, facts, _, _ = planned(1)
    blocks = {a: (t, p) for t, a, p in ldr_blocks(data)}
    for kind, addr, words in secs:
        assert addr in blocks and (not any(words) or kind == 'pm' or list(blocks[addr][1]) == list(words))
    entry2 = pa.l6ia.parse(data)[2]['payload_len']
    assert entry2 == block3.entry2(1, [FLAG]) <= block3.ENTRY2_MAX


@pytest.mark.firmware
@pytest.mark.parametrize('slots', NAM_SLOTS)
def test_a_build_with_the_stage(tmp_path, slots):
    stdout, hxf = build(tmp_path, f'HX_NAM_SLOTS={slots} {FLAG} {LEVEL}')
    assert 'ALL OK' in stdout and 'with the level stage' in stdout
    data = pa.load_l6ia_from_any(str(hxf))[0]
    secs, entry, facts, _, _ = planned(slots, True)
    blocks = {a: (t, p) for t, a, p in ldr_blocks(data)}
    for kind, addr, words in secs:
        assert addr in blocks and (not any(words) or kind == 'pm' or list(blocks[addr][1]) == list(words))
    assert pa.l6ia.parse(data)[2]['payload_len'] == block3.entry2(slots, [FLAG, LEVEL]) <= block3.ENTRY2_MAX
