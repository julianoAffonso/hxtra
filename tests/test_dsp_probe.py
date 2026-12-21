"""The measuring build: src/sharc/dsp_probe.asm in ssim on the stock wait it calls (the audio task's busy cycles summed, the
counts written into both frames), src/m4/dsp_probe.s in unicorn (the frame's words kept and handed to the host), and
tools/hx_probe.py's sum over two reads."""
import os
import struct
from types import SimpleNamespace as N

import msgpack
import pytest

import features
import patch_amp as pa
import patch_overload as po
import setting_ids
import usb_commands
import visa_dis
from features import dsp_probe as dp
from features import usb_input as ui
from test_overload_guard import (DM_AT, EMU, F0, FRAME0, FRAME_STEP, I6, I7, IRPTEN, KEEP, M5, M6, M7, M13, M14, MODE1, PM_AT, RUN,
                                 SEM, SLEEP, STEP, Clock, entry2)
from firmware import stock

pytestmark = pytest.mark.firmware

MODS = features.load()
IDS = setting_ids.by_name()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDLE, WORD, TAG = 0xc2fd5, 240, 0x10AD0000


@pytest.fixture(scope='module')
def image():
    return visa_dis.parse_entry2(entry2(stock()))


def probe(image, last=1_850_000, blocks=41, busy=1000, frame0=F0, lengths=(10, 10), idle=61.5):
    """(sim, symbols) after dsp_probe.asm's wait called with the semaphore's count at 1, stopped where the audio task runs."""
    src = open(os.path.join(ROOT, 'src', 'sharc', 'dsp_probe.asm')).read()
    secs, syms = pa.sasm.assemble(src.replace('AY_DM_BASE', f'{DM_AT:#x}').replace('AY_PM_BASE', f'{PM_AT:#x}'), 'dsp_probe.asm')
    s = Clock(hle={RUN: lambda c: False, SLEEP: lambda c: False})
    s.load(secs)
    for lo, hi in ((0x8eaf4, 0x8eb15), (0x8eb67, 0x8eb7e), (0x8ecd0, 0x8ecd8)):
        s.load([N(kind='pm', addr=lo, words=[image.pm[a] for a in range(lo, hi)])])
    for k in KEEP:
        s.u[k] = 0x9000 + k
    s.u[M5], s.u[M6], s.u[M7], s.u[M13], s.u[M14], s.u[MODE1] = 0, 1, 0xFFFFFFFF, 0, 1, IRPTEN
    s.u[EMU] = 2_000_000
    s.wr(syms['LP_L'], last), s.wr(syms['LP_N'], blocks), s.wr(syms['LP_B'], busy)
    s.wr(SEM, 1), s.wr(SEM + 1, 1), s.wr(0xc75ef, 0xc4cf8), s.wr(0xc4cf8, 0x5a)
    s.wr(IDLE, struct.unpack('<I', struct.pack('<f', idle))[0])
    s.wr(FRAME0, frame0), s.wr(FRAME_STEP, STEP)
    for k, n in enumerate(lengths):
        s.wr(F0 + k * STEP + 1, 0x12340000 | n)
        for w in range(5):
            s.wr(F0 + k * STEP + WORD + w, 0)
    s.u[I7], s.u[I6] = 0xc8000, 0xc8010
    s.wr(0xc8010, 0xc8020)
    s.u[2] = s.u[I6]
    s.u[I6] = s.u[I7]
    s.wr(s.u[I7], s.u[2])
    s.u[I7] -= 1
    s.wr(s.u[I7], RUN - 1)
    s.u[I7] -= 1
    s.log.clear()
    s.pc = syms['AY_WAIT']
    for _ in range(3000):
        if not s.step():
            return s, syms
    raise AssertionError('the probe\'s wait did not return')


def words(s, k):
    return [s.rd(F0 + k * STEP + WORD + w) for w in range(5)]


def test_it_sums_the_busy_cycles_counts_the_block_and_runs_it(image):
    s, syms = probe(image)
    assert s.pc == RUN and (s.u[I7], s.u[I6], s.u[MODE1]) == (0xc8000, 0xc8010, IRPTEN)
    assert [k for k in KEEP if s.u[k] != 0x9000 + k] == []
    assert s.rd(syms['LP_B']) == 1000 + 2_000_000 - 1_850_000, 'from the last wait\'s end to this wait\'s start'
    assert s.rd(syms['LP_N']) == 42 and 2_000_000 < s.rd(syms['LP_L']) < 2_000_200


def test_both_frames_get_the_count_the_sum_the_clock_and_the_load_word(image):
    s, syms = probe(image)
    want = [TAG | 42, 42, 151_000, s.rd(syms['LP_L']), struct.unpack('<I', struct.pack('<f', 61.5))[0]]
    assert words(s, 0) == want and words(s, 1) == want
    assert all(not m & IRPTEN for a, _, m in s.log if F0 <= a < F0 + 2 * STEP), 'written with interrupts off'


def test_a_long_payload_keeps_its_words_and_no_link_writes_nothing(image):
    s, _ = probe(image, lengths=(WORD - 1, 10))
    assert words(s, 0) == [0] * 5 and words(s, 1)[0] == TAG | 42
    s, syms = probe(image, frame0=0)
    assert s.pc == RUN and words(s, 0) == [0] * 5 and s.rd(syms['LP_N']) == 42


BOTH = {'HX_LOAD_PROBE': '1', 'HX_DSP_PROBE': '1'}


def test_the_probe_stands_in_the_guards_place_only_with_both_its_flags():
    assert po.source({}) == po.GUARD == 'overload_guard.asm' and po.source({'HX_LOAD_METER': '1'}) == po.GUARD
    assert po.source(BOTH) == po.PROBE == 'dsp_probe.asm'
    assert all(os.path.isfile(os.path.join(po.SHARC, f)) for f in (po.GUARD, po.PROBE))


@pytest.mark.parametrize('env, why', [
    ({'HX_LOAD_PROBE': '1'}, "HX_LOAD_PROBE=1 puts src/sharc/dsp_probe.asm in the overload guard's place, and only HX_DSP_PROBE=1 reads"),
    ({'HX_DSP_PROBE': '1'}, 'HX_DSP_PROBE=1 reads what src/sharc/dsp_probe.asm writes, which only HX_LOAD_PROBE=1 builds'),
    ({**BOTH, 'HX_LOAD_METER': '1'}, "HX_LOAD_METER=1 is the guard's own code, which HX_LOAD_PROBE=1 leaves out")])
def test_a_build_whose_two_sides_would_not_meet_is_refused(env, why):
    with pytest.raises(SystemExit, match=why):
        po.source(env)
    with pytest.raises(SystemExit, match=why):
        po.check_build({**env, po.FLAG: '1'})


def test_the_probes_flags_need_the_guards_step():
    with pytest.raises(SystemExit, match='need HX_OVERLOAD_GUARD=1, whose build step installs'):
        po.check_build(BOTH)
    assert po.check_build({}) is None and po.check_build({po.FLAG: '1'}) == po.GUARD
    assert po.check_build({**BOTH, po.FLAG: '1'}) == po.PROBE


@pytest.mark.parametrize('probe', [False, True])
def test_the_step_installs_and_names_the_source(monkeypatch, probe):
    import block3
    for var in ('HX_LOAD_PROBE', 'HX_DSP_PROBE', 'HX_LOAD_METER'):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv(block3.VAR, '0')
    if probe:
        monkeypatch.setenv('HX_LOAD_PROBE', '1'), monkeypatch.setenv('HX_DSP_PROBE', '1')
        monkeypatch.setattr(block3, 'size', lambda flag, *a: po.dsp_size() if flag == po.FLAG else block3.size.__wrapped__(flag, *a))
    log = []
    out = po.patch_dsp(stock(), log=log.append)
    img = visa_dis.parse_entry2(entry2(out))
    secs, syms = po.assembled(*po.dsp_place())
    assert ('LP_N' in syms) == probe and ('AY_N' in syms) != probe
    assert (img.sw[po.HOOK] << 16 | img.sw[po.HOOK + 1]) == syms['AY_WAIT']
    name = 'dsp_probe.asm' if probe else 'overload_guard.asm'
    assert log[0].startswith(f"[+] Entry 2: the audio task's wait gets src/sharc/{name}")
    assert ("the load probe, in the overload guard's place" in log[0]) == probe


def test_build_py_refuses_the_m4_side_alone_before_any_step(tmp_path):
    """The whole build, as its owner runs it: HX_DSP_PROBE=1 alone stops at once, and names what is missing."""
    import subprocess
    import sys
    env = {k: v for k, v in os.environ.items() if not k.startswith('HX_') or k == 'HX_STOMP_HXF'}
    for flags, why in (({'HX_DSP_PROBE': '1'}, 'need HX_OVERLOAD_GUARD=1'),
                       ({'HX_DSP_PROBE': '1', 'HX_OVERLOAD_GUARD': '1'}, 'which only HX_LOAD_PROBE=1 builds'),
                       ({'HX_LOAD_PROBE': '1', 'HX_OVERLOAD_GUARD': '1'}, 'only HX_DSP_PROBE=1 reads it')):
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'build.py'), env['HX_STOMP_HXF'], '-o', str(tmp_path / 'o.hxf'),
                            '--work', str(tmp_path / 'work')], capture_output=True, text=True, cwd=ROOT, env={**env, **flags})
        assert r.returncode != 0 and why in r.stderr and '$ ' not in r.stdout, 'no step ran'


# The M4 side
CODE, FRAME, LINK, STREAM, REQUEST = 0x28e60000, 0x28b00000, 0x281e1030, 0x28f80000, 0x28f81000
REGISTER, _, SEND = ui.STOMP.called[:3]


def swapped(w):
    return ((w << 16) | (w >> 16)) & 0xffffffff


class Probe:
    def __init__(self, m4emu):
        code, self.sym = m4emu.assemble('src/m4/dsp_probe.s', MODS, IDS, inc={'usb.inc': ui.command_inc('dsp_probe')})
        self.m = m = m4emu.M4(code, CODE)
        self.sent = []
        m.stub(SEND, self.send)
        m.stub(REGISTER)

    def send(self, m):
        n, = m.stack_args(1)
        self.sent.append((m.reg('r1'), m.reg('r2'), m.read(m.reg('r3'), n)))
        m.reg('r0', 0)

    def frame(self, vals, tag=0x10ad, words=10, magic=0xf00dface):
        self.m.u32(FRAME, magic)
        self.m.u32(FRAME + 4, swapped(words))
        self.m.u32(FRAME + 4 * WORD, swapped((tag << 16) | (vals[0] & 0xffff)))
        for k, v in enumerate(vals):
            self.m.u32(FRAME + 4 * (WORD + 1 + k), swapped(v))
        self.m.call(CODE + self.sym['probe_frame'], LINK, FRAME)

    def read(self, seq=5):
        self.m.u32(REQUEST + 0xc, seq)
        self.m.call(CODE + self.sym['probe_cmd'], STREAM, REQUEST)
        got_seq, status, raw = self.sent.pop()
        assert (got_seq, status) == (seq, 0)
        return msgpack.unpackb(raw)


@pytest.fixture
def unit(m4emu):
    return Probe(m4emu)


def test_the_host_reads_the_last_frames_four_words(unit):
    assert unit.read() == [0, 0, 0, 0]
    unit.frame([42, 151_000, 0x89abcdef, 0x42760000])
    assert unit.read() == [42, 151_000, 0x89abcdef, 0x42760000]


@pytest.mark.parametrize('kw', [dict(tag=0x0f5a), dict(words=WORD - 1), dict(magic=0x12345678)])
def test_a_frame_without_the_probes_words_is_left(unit, kw):
    unit.frame([1, 2, 3, 4])
    unit.frame([9, 9, 9, 9], **kw)
    assert unit.read() == [1, 2, 3, 4]


def test_hx_probe_takes_the_share_between_two_reads(monkeypatch):
    import hx_probe
    reads = iter([[100, 1_000_000, 0xfffff000, 0], [3100, 201_000_000, 0x1ad26ff0, 0x42760000]])
    ctl = N(ed=N(request=lambda cmd, timeout: next(reads)))
    monkeypatch.setattr(hx_probe.time, 'sleep', lambda s: None)
    share, rate, idle, per = hx_probe.load(ctl, 1.0)
    cycles = (0x1ad26ff0 - 0xfffff000) % (1 << 32)
    assert share == 200_000_000 / cycles and per == cycles / 3000 and idle == 0x42760000


def test_its_command_is_claimed():
    assert usb_commands.by_feature()['dsp_probe'] == 0x4f
