"""Overload Guard's DSP side: src/sharc/overload_guard.asm in ssim on the stock wait it calls, and tools/patch_overload.py on the stock
image; its M4 side's hooks in a build (src/m4/overload_guard.s itself: tests/test_overload_notice.py)."""
import struct
from types import SimpleNamespace as N

import pytest

import block3
import l6ia
import patch_overload as po
import sasm
import ssim
import visa_dis
from features import overload_guard as og
import patch_menu as pm
from firmware import menu_entry0, stock, stock_e0

pytestmark = pytest.mark.firmware

DM_AT, PM_AT = 0xe7000, 0xe5000
EMU, MODE1 = sasm.UREG_CODE['EMUCLK'], sasm.UREG_CODE['MODE1']
I6, I7, M5, M6, M7, M13, M14 = 0x16, 0x17, 0x25, 0x26, 0x27, 0x2d, 0x2e
IRPTEN = 0x1000
SEM, READY, WORKER_Q = 0xc5b3c, 0xc75ed, 0xc4d18
FRAME0, FRAME_STEP = 0xc4cc5, 0xc4cc7
F0, STEP = 0xc3eb6, 0x100
RX_ARG, RX_FREE, LINK = 0xc4cc9, 24, 0xc3c00
TAG = po.TAG << 16
HOLD = 2048                             # overload_guard.asm's own: the dropped blocks a hold lasts
IDLE, LWORD, LTAG, LEVERY = 0xc2fd5, 249, 0x10AD0000, 64       # HX_LOAD_METER=1: the real load for the DSP meter's total
RUN, SLEEP = 0xd0001, 0x8ebf0           # the audio task's code after its wait; the RTOS's reschedule
KEEP = (3, 5, 6, 7, 9, 10, 11, 13, 14, 15, 0x10, 0x11, 0x12, 0x13, 0x15, 0x18, 0x19)


class Clock(ssim.Sim):
    """EMUCLK one cycle an instruction; overload_guard.asm's own writes logged with MODE1 as they were."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.log, self.own = [], 0

    def step(self):
        self.own += PM_AT <= self.pc < PM_AT + 0x100
        r = super().step()
        self.u[EMU] = (self.u[EMU] + 1) & 0xFFFFFFFF
        return r

    def wr(self, a, v):
        if PM_AT <= self.pc < PM_AT + 0x100:
            self.log.append((a, v, self.u[MODE1]))
        super().wr(a, v)


def entry2(l6):
    e = l6ia.parse(l6)[2]
    return l6[e['payload_off']:e['payload_off'] + e['payload_len']]


@pytest.fixture(autouse=True)
def no_load_flags(monkeypatch):
    """Each test starts with neither load input set, whatever the shell exports; the load meter's tests set theirs."""
    for var in ('HX_LOAD_METER', 'HX_LOAD_PROBE'):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture(scope='module')
def image():
    return visa_dis.parse_entry2(entry2(stock()))


def wait(image, bucket, third=True, worker_busy=False, frame0=F0, lengths=(10, 10), free=7, most=8, link=LINK, idle=None,
         left=0, hold=0):
    """(sim, symbols) after ay_wait called with the semaphore's count at 1: stopped where the audio task runs, or sleeps.
    free: the link's free receive buffers now; most: the most the guard has seen. By default one holds a message.
    hold: the blocks of the hold left."""
    secs, syms = po.assembled(DM_AT, PM_AT)
    s = Clock(hle={RUN: lambda c: False, SLEEP: lambda c: False})
    s.load(secs)
    for lo, hi in ((0x8eaf4, 0x8eb15), (0x8eb67, 0x8eb7e), (0x8ecd0, 0x8ecd8)):
        s.load([N(kind='pm', addr=lo, words=[image.pm[a] for a in range(lo, hi)])])
    for k in KEEP:
        s.u[k] = 0x9000 + k
    s.u[M5], s.u[M6], s.u[M7], s.u[M13], s.u[M14], s.u[MODE1] = 0, 1, 0xFFFFFFFF, 0, 1, IRPTEN
    s.u[EMU] = 2_000_000
    s.wr(syms['AY_L'], 1_850_000)
    s.wr(SEM, 1), s.wr(SEM + 1, 1), s.wr(0xc75ef, 0xc4cf8), s.wr(0xc4cf8, 0x5a)
    s.wr(WORKER_Q, WORKER_Q if worker_busy else 0xc4d06)
    s.wr(READY, 0xc4cfa), s.wr(0xc4cfa, 0xc7660), s.wr(0xc7660, 0xc1002 if third else READY), s.wr(0xc1002, READY)
    s.wr(syms['AY_B'], bucket & 0xFFFFFFFF)
    s.wr(FRAME0, frame0), s.wr(FRAME_STEP, STEP)
    for k, n in enumerate(lengths):
        s.wr(F0 + k * STEP + 1, 0x12340000 | n)
        s.wr(F0 + k * STEP + po.WORD, 0)
    s.wr(RX_ARG, link), s.wr(LINK + RX_FREE, free)
    s.wr(syms['AY_M'], most)
    s.wr(syms['AY_H'], hold)
    if idle is not None:                # HX_LOAD_METER=1: the stock load word, and the blocks left until the next write
        s.wr(IDLE, struct.unpack('<I', struct.pack('<f', idle))[0]), s.wr(syms['AY_C'], left)
        for k in range(len(lengths)):
            s.wr(F0 + k * STEP + LWORD, 0)
    s.u[I7], s.u[I6] = 0xc8000, 0xc8010
    s.wr(0xc8010, 0xc8020)
    s.u[2] = s.u[I6]                    # the audio task's CJUMP: its frame and return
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
    raise AssertionError('ay_wait did not return or sleep')


def signed(v):
    return v - ((v >> 31) << 32)


def test_runs_with_a_full_bucket(image):
    s, syms = wait(image, 1_280_000)
    assert s.pc == RUN
    assert (s.u[I7], s.u[I6], s.u[MODE1]) == (0xc8000, 0xc8010, IRPTEN)
    assert [k for k in KEEP if s.u[k] != 0x9000 + k] == []
    assert s.rd(syms['AY_N']) == 0
    assert not [a for a, _, _ in s.log if F0 <= a < F0 + 2 * STEP]


def test_drops_counts_and_tells_the_m4(image):
    s, syms = wait(image, 5)
    assert s.pc == SLEEP
    assert s.rd(syms['AY_N']) == 1
    assert s.rd(SEM) == 0
    for k in range(2):
        assert s.rd(F0 + k * STEP + po.WORD) == TAG | 1
    frames = [k for k, (a, _, _) in enumerate(s.log) if F0 <= a < F0 + 2 * STEP]
    assert len(frames) == 2 and all(not s.log[k][2] & IRPTEN for k in frames)
    again = [k for k, (a, _, _) in enumerate(s.log) if a == syms['AY_T']]
    assert len(again) == 2 and again[1] > frames[-1] and s.log[again[1]][2] & IRPTEN


def test_no_link_no_write(image):
    s, syms = wait(image, 5, frame0=0)
    assert s.pc == SLEEP
    assert s.rd(syms['AY_N']) == 1
    assert not [a for a, _, _ in s.log if a < 0x100]


def test_all_receive_buffers_free_runs_the_block_and_leaves_no_debt(image):
    s, syms = wait(image, 5, free=8)
    assert s.pc == RUN
    assert (s.u[I7], s.u[I6], s.u[MODE1]) == (0xc8000, 0xc8010, IRPTEN)
    assert [k for k in KEEP if s.u[k] != 0x9000 + k] == []
    assert (s.rd(syms['AY_N']), s.rd(syms['AY_B']), s.rd(syms['AY_M'])) == (0, 0, 8)
    assert not [a for a, _, _ in s.log if F0 <= a < F0 + 2 * STEP]


@pytest.mark.parametrize('free', [7, 1, 0])
def test_a_held_receive_buffer_drops_the_block(image, free):
    s, syms = wait(image, 5, free=free)
    assert s.pc == SLEEP
    assert (s.rd(syms['AY_N']), s.rd(syms['AY_M'])) == (1, 8)


def test_a_held_receive_buffer_starts_the_hold(image):
    assert f'.equ HOLD,       {HOLD} ' in open(po.SRC if hasattr(po, 'SRC') else 'src/sharc/overload_guard.asm').read()
    s, syms = wait(image, 5, free=7, hold=3)
    assert s.pc == SLEEP and s.rd(syms['AY_H']) == HOLD


@pytest.mark.parametrize('hold', [HOLD, 2, 1])
def test_the_hold_drops_blocks_after_the_messages_were_taken(image, hold):
    """All receive buffers free again, but the M4's last messages were taken fewer than HOLD dropped blocks ago: the tasks that
    do what they asked for are under the audio task too."""
    s, syms = wait(image, 5, free=8, hold=hold)
    assert s.pc == SLEEP and s.rd(F0 + po.WORD) == TAG | 1
    assert (s.rd(syms['AY_N']), s.rd(syms['AY_H'])) == (1, hold - 1)


def test_the_hold_over_runs_the_block_and_stays_over(image):
    s, syms = wait(image, 5, free=8, hold=0)
    assert s.pc == RUN and (s.rd(syms['AY_N']), s.rd(syms['AY_H']), s.rd(syms['AY_B'])) == (0, 0, 0)


def test_a_block_that_runs_on_its_bucket_leaves_the_hold(image):
    s, syms = wait(image, 1_280_000, free=8, hold=9)
    assert s.pc == RUN and s.rd(syms['AY_H']) == 9


def test_the_most_free_buffers_seen_is_learned(image):
    s, syms = wait(image, 5, free=8, most=0)                    # first look: nothing known yet, so nothing held
    assert s.pc == RUN and s.rd(syms['AY_M']) == 8
    s, syms = wait(image, 5, free=9, most=8)
    assert s.pc == RUN and s.rd(syms['AY_M']) == 9


def test_no_link_yet_drops_as_before(image):
    s, syms = wait(image, 5, free=8, link=0)
    assert s.pc == SLEEP and s.rd(syms['AY_N']) == 1
    assert not [a for a, _, _ in s.log if a < 0x100]


def test_long_payload_keeps_its_words(image):
    s, _ = wait(image, 5, lengths=(251, 250))
    assert s.rd(F0 + po.WORD) == 0
    assert s.rd(F0 + STEP + po.WORD) == TAG | 1


def test_nobody_waiting_resets_the_bucket(image):
    s, syms = wait(image, -7, third=False)
    assert s.pc == RUN
    assert signed(s.rd(syms['AY_B'])) == 160_000
    assert s.rd(syms['AY_N']) == 0


def test_worker_time_is_not_credited(image):
    s, syms = wait(image, 5, worker_busy=True)
    assert s.pc == SLEEP
    assert s.rd(syms['AY_N']) == 1


def load_words(s):
    return [s.rd(F0 + k * STEP + LWORD) for k in range(2)]


def test_load_meter_writes_the_idle_share_once_in_64_blocks(image, monkeypatch):
    monkeypatch.setenv('HX_LOAD_METER', '1')
    s, syms = wait(image, 1_280_000, idle=61.0, left=1)
    assert s.pc == RUN and load_words(s) == [LTAG | 61] * 2 and s.rd(syms['AY_C']) == LEVERY
    assert (s.u[I7], s.u[I6], s.u[MODE1]) == (0xc8000, 0xc8010, IRPTEN)
    assert [k for k in KEEP if s.u[k] != 0x9000 + k] == []
    assert all(not m & IRPTEN for a, _, m in s.log if a in (F0 + LWORD, F0 + STEP + LWORD))     # written with interrupts off
    s, syms = wait(image, 1_280_000, idle=61.0, left=5)
    assert s.pc == RUN and load_words(s) == [0, 0] and s.rd(syms['AY_C']) == 4


def test_load_meter_keeps_a_long_payloads_words_and_waits_for_the_link(image, monkeypatch):
    monkeypatch.setenv('HX_LOAD_METER', '1')
    s, _ = wait(image, 1_280_000, idle=61.0, left=1, lengths=(LWORD - 1, 10))
    assert load_words(s) == [0, LTAG | 61]
    s, _ = wait(image, 1_280_000, idle=61.0, left=1, frame0=0)
    assert s.pc == RUN and load_words(s) == [0, 0]


def test_load_meter_still_drops_blocks(image, monkeypatch):
    monkeypatch.setenv('HX_LOAD_METER', '1')
    s, syms = wait(image, -500_000, idle=3.0, left=1)
    assert s.pc == SLEEP and s.rd(syms['AY_N']) == 1 and load_words(s) == [LTAG | 3] * 2
    assert s.rd(F0 + po.WORD) == TAG | 1


def test_one_routine_writes_both_words(image, monkeypatch):
    """ay_put takes the word's index in M4: the count's word and the load's go through the same check and write, each frame
    on its own, with interrupts off."""
    monkeypatch.setenv('HX_LOAD_METER', '1')
    src = po.asm_src(DM_AT, PM_AT)
    assert src.count('CALL ay_put;') == 2 and 'ay_load' not in src and src.count('DM(M4, I4) = R0;') == 1
    s, _ = wait(image, -500_000, idle=3.0, left=1, lengths=(LWORD - 1, 10))
    assert load_words(s) == [0, LTAG | 3] and [s.rd(F0 + k * STEP + po.WORD) for k in range(2)] == [TAG | 1, TAG | 1]
    s, _ = wait(image, -500_000, idle=3.0, left=1, lengths=(po.WORD - 1, po.WORD - 2))
    assert load_words(s) == [0, 0] and [s.rd(F0 + k * STEP + po.WORD) for k in range(2)] == [0, TAG | 1]
    assert all(not m & IRPTEN for a, _, m in s.log if F0 <= a < F0 + 2 * STEP)


def test_a_block_that_runs_takes_few_instructions(image, monkeypatch):
    """overload_guard.asm's own instructions in a block that runs, the bucket full (counted in ssim, not measured on a unit): 35
    without the load meter, 39 with it in the 63 blocks of 64 that write nothing, 77 in the one that does."""
    monkeypatch.delenv('HX_LOAD_METER', raising=False)
    assert wait(image, 1_280_000)[0].own == 35
    monkeypatch.setenv('HX_LOAD_METER', '1')
    assert wait(image, 1_280_000, idle=61.0, left=5)[0].own == 39
    assert wait(image, 1_280_000, idle=61.0, left=1)[0].own == 77


def test_load_meter_is_left_out_without_its_flag(monkeypatch):
    monkeypatch.delenv('HX_LOAD_METER', raising=False)
    assert po.dsp_size() == (7, 83) and 'AY_C' not in po.assembled(DM_AT, PM_AT)[1]
    monkeypatch.setenv('HX_LOAD_METER', '1')
    assert po.dsp_size() == (9, 102)


def test_patch_puts_the_code_where_block3_places_it_and_calls_it(monkeypatch):
    monkeypatch.setenv(block3.VAR, '0')
    out = po.patch_dsp(stock(), log=lambda *a: None)
    img = visa_dis.parse_entry2(entry2(out))
    secs, syms = po.assembled(*po.dsp_place())
    assert (img.sw[po.HOOK] << 16 | img.sw[po.HOOK + 1]) == syms['AY_WAIT']
    for sec in secs:
        mem = img.pm if sec.kind == 'pm' else img.dm        # all-zero data loads as a zero fill, which parse_entry2 leaves out
        assert [mem.get(sec.addr + k, 0) for k in range(len(sec.words))] == list(sec.words)
    with pytest.raises(SystemExit, match='patched already'):
        po.patch_dsp(out, log=lambda *a: None)


def test_its_size_is_what_block3_counts(monkeypatch):
    assert block3.size(po.FLAG) == po.dsp_size() == (7, 83)
    with_meter = block3.size(po.FLAG, option=True)
    monkeypatch.setenv('HX_LOAD_METER', '1')            # block3's count does not follow the environment of whoever asks
    assert block3.size(po.FLAG) == (7, 83) and with_meter == po.dsp_size() == block3.size(po.FLAG, option=True)
    assert block3.options({'HX_LOAD_METER': '1'}) == ('HX_LOAD_METER',) and block3.options({}) == ()


def test_the_notice_goes_before_the_receive_callback_and_the_post(monkeypatch):
    seen, modules = {}, {}
    real_finish, real_module = pm.Patch.finish_chains, pm.Patch.module

    def finish(self):
        seen.update({site: (c[0], c[1], list(c[2]), list(c[4])) for site, c in self.chains.items()})
        return real_finish(self)

    def module(self, path, inc=None):
        modules[path] = real_module(self, path, inc)
        return modules[path]
    monkeypatch.setattr(pm.Patch, 'finish_chains', finish)
    monkeypatch.setattr(pm.Patch, 'module', module)
    menu_entry0(stock_e0(), None, {og.FLAG: '1'})
    m = modules[og.MODULE]
    assert seen[og.RX_CB_LIT] == ('ptr', og.RX_CB, [m['notice_frame']], ['overload_guard'])
    assert seen[og.POST] == ('entry', og.POST_STOCK, [m['notice_post']], ['overload_guard'])
