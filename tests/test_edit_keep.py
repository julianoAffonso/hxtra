"""src/m4/edit_keep.s in unicorn: what it notes of the edit buffer's blocks before HX Edit's whole-preset write, and what it puts
into a block's record as the stock loader applies it; its hooks in a build."""
import struct

import pytest

import features
import patch_menu as pm
import setting_ids
from features import edit_keep as ek
from firmware import built, menu_entry0, reader, stock_e0

pytestmark = pytest.mark.firmware

MODS = features.load()
IDS = setting_ids.by_name()

CODE, RECORD, KIND, MODEL = 0x28e60000, 0x28600000, 0x28610000, 0x28449000
CONTEXT, BLOCK_INFO, PARAM_READ, MEMSET = (va for _, va, _, _ in ek.CALLED)     # written in the feature only
FLOAT, BOOL = 3, 1
FX_LOOP, NOISE_GATE = 141, 123


def value(kind, v):
    """A record's value: {u8 type, u32 value}."""
    return bytes([kind]) + (struct.pack('<f', v) if kind == FLOAT else struct.pack('<I', int(v)))


def values(*vs):
    return [value(BOOL if isinstance(v, bool) else FLOAT, v) for v in vs]


class Keep:
    """edit_keep.s with the block model stubbed: blocks is {position: (preset ID, the first list's values)}, or with a third
    item, the values the read gives past that list (seen on a unit: one more, on a block with a second list)."""

    def __init__(self, m4emu, blocks):
        code, self.sym = m4emu.assemble('src/m4/edit_keep.s', MODS, IDS, inc=ek.keep_inc())
        self.m = m = m4emu.M4(code, CODE)
        self.blocks = blocks
        self.read = []                  # (position, index) of each value read
        self.counts = {}                # {position: the info's count}, where it is not the list's
        m.stub(CONTEXT, lambda m: m.reg('r0', 0x1234))
        m.stub(MEMSET, lambda m: m.write(m.reg('r0'), bytes([m.reg('r1') & 0xff]) * m.reg('r2')))
        m.stub(BLOCK_INFO, self.info)
        m.stub(PARAM_READ, self.param)

    def info(self, m):
        block = self.blocks.get(m.reg('r1'))
        if block is None:
            return m.reg('r0', -1)
        m.write(m.reg('r2') + 1, struct.pack('<H', block[0]))
        m.write(m.reg('r2') + 0x1c, struct.pack('<I', self.counts.get(m.reg('r1'), len(block[1]))))    # the first list's, as a preset holds it
        m.reg('r0', 0)

    def param(self, m):
        request = m.reg('r2')
        assert m.u32(request) == 0xfffffffe and m.read(request + 8, 1) == b'\0', 'a parameter by its index, in the first list'
        assert m.stack_args(2) == [0, 0]
        block = self.blocks[m.reg('r1')]
        vals = block[1] + (block[2] if len(block) > 2 else [])
        index = m.u32(request + 4)
        self.read.append((m.reg('r1'), index))
        if index >= len(vals):
            return m.reg('r0', -3)
        m.write(m.reg('r3'), vals[index])
        m.reg('r0', 0)

    def arm(self):
        self.m.call(CODE + self.sym['ek_arm'])

    def disarm(self):
        self.m.call(CODE + self.sym['ek_disarm'])

    def apply(self, pid, first, vals, kind=6):
        """The record of a block (its values, the first `first` of them its first list) after ek_apply: (count, first, values)."""
        body = b''.join(vals)
        self.m.write(RECORD, bytes([kind]) + bytes(5) + struct.pack('<I', pid & 0xffffffff) + bytes(6)
                     + bytes([len(vals), first]) + body + b'\xee' * (0x122 - 0x12 - len(body)))
        self.m.call(CODE + self.sym['ek_apply'], MODEL, KIND, RECORD)
        raw = self.m.read(RECORD, 0x122)
        assert raw[:0x10] == bytes([kind]) + bytes(5) + struct.pack('<I', pid & 0xffffffff) + bytes(6), 'the record\'s head is kept'
        n = raw[0x10]
        assert raw[0x12 + 5 * n:] == b'\xee' * (0x122 - 0x12 - 5 * n), 'nothing past the values is written'
        return n, raw[0x11], [raw[0x12 + 5 * i: 0x17 + 5 * i] for i in range(n)]


LOOP = values(0.0, 0.0, 1.0, True, -37.0, 0.3)          # Send, Return, Mix, Gate, Thresh, Decay; Trails is its second list
GATE = values(-41.0, 0.25, 0.0, True)                   # Threshold, Decay, Level, Input SC
TRAILS = values(False)


@pytest.fixture
def keep(m4emu):
    k = Keep(m4emu, {1: (FX_LOOP, LOOP), 2: (NOISE_GATE, GATE)})
    k.arm()
    return k


def test_hx_edits_fx_loop_gets_the_gates_knobs_before_its_second_list(keep):
    theirs = values(0.0, 0.0, 1.0) + values(True)       # Send, Return, Mix; Trails turned on in HX Edit
    assert keep.apply(FX_LOOP, 3, theirs) == (7, 6, LOOP + values(True))


def test_hx_edits_noise_gate_gets_input_sc(keep):
    assert keep.apply(NOISE_GATE, 3, values(-41.0, 0.25, 0.0)) == (4, 4, GATE)


def test_a_knob_changed_in_hx_edit_stays_changed(keep):
    assert keep.apply(NOISE_GATE, 3, values(-12.0, 0.25, 0.0)) == (4, 4, values(-12.0, 0.25, 0.0, True))


def test_a_record_with_every_knob_is_left_alone(keep):
    theirs = values(-6.0, 0.5, 1.0, False)
    assert keep.apply(NOISE_GATE, 4, theirs) == (4, 4, theirs)


def test_nothing_without_the_whole_preset_write(m4emu):
    k = Keep(m4emu, {1: (NOISE_GATE, GATE)})
    theirs = values(-41.0, 0.25, 0.0)
    assert k.apply(NOISE_GATE, 3, theirs) == (3, 3, theirs)
    k.arm()
    k.disarm()
    assert k.apply(NOISE_GATE, 3, theirs) == (3, 3, theirs)


def test_only_an_effects_record_of_a_model_that_was_there(keep):
    theirs = values(-41.0, 0.25, 0.0)
    assert keep.apply(NOISE_GATE, 3, theirs, kind=1) == (3, 3, theirs)
    assert keep.apply(122, 3, theirs) == (3, 3, theirs)
    assert keep.apply(-1, 3, theirs) == (3, 3, theirs)


def test_a_noted_block_serves_one_record(keep):
    assert keep.apply(NOISE_GATE, 3, values(-41.0, 0.25, 0.0))[0] == 4
    theirs = values(-41.0, 0.25, 0.0)
    assert keep.apply(NOISE_GATE, 3, theirs) == (3, 3, theirs)


def test_two_blocks_of_a_model_that_trade_places_keep_their_own(m4emu):
    first, second = values(-41.0, 0.25, 0.0, True), values(-20.0, 0.5, 0.0, False)
    k = Keep(m4emu, {1: (NOISE_GATE, first), 2: (NOISE_GATE, second)})
    k.arm()
    assert k.apply(NOISE_GATE, 3, second[:3]) == (4, 4, second)
    assert k.apply(NOISE_GATE, 3, first[:3]) == (4, 4, first)


def test_both_rows_positions_are_noted_and_an_empty_one_is_not(m4emu):
    k = Keep(m4emu, {8: (FX_LOOP, LOOP), 11: (NOISE_GATE, GATE), 18: (NOISE_GATE, values(-20.0, 0.5, 0.0, False))})
    k.arm()
    assert sorted(regs[1] for regs in k.m.calls(BLOCK_INFO)) == list(range(1, 9)) + list(range(11, 19))
    assert k.apply(FX_LOOP, 3, values(0.0, 0.0, 1.0) + TRAILS) == (7, 6, LOOP + TRAILS)
    assert k.apply(NOISE_GATE, 3, values(-20.0, 0.5, 0.0)) == (4, 4, values(-20.0, 0.5, 0.0, False))


def test_a_second_write_notes_the_blocks_again(keep):
    keep.apply(NOISE_GATE, 3, values(-41.0, 0.25, 0.0))
    keep.blocks = {5: (NOISE_GATE, values(-9.0, 0.1, 0.0, False))}
    keep.arm()
    assert keep.apply(NOISE_GATE, 3, values(-9.0, 0.1, 0.0)) == (4, 4, values(-9.0, 0.1, 0.0, False))
    theirs = values(0.0, 0.0, 1.0) + TRAILS
    assert keep.apply(FX_LOOP, 3, theirs) == (4, 3, theirs)


def test_a_record_that_would_grow_past_its_buffer_is_left_alone(m4emu):
    k = Keep(m4emu, {1: (NOISE_GATE, values(*[float(i) for i in range(24)]))})
    k.arm()
    theirs = values(*[float(i) for i in range(40)])
    assert k.apply(NOISE_GATE, 3, theirs) == (40, 3, theirs)


DELAY = values(0.375, 0.48, True, 0.28, 0.2, 0.0, 1.0, 0.272, 0.1, 3.0, 5.0, True)     # a delay's twelve; Trails is its second list
DELAY_ID = 86


def test_a_read_that_goes_on_past_the_first_list_is_not_noted(m4emu):
    """A unit's own preset written back whole (2026-12-22): the read gave a delay's thirteenth value, the record's twelve looked
    short, one was put in, and the loader dropped the whole preset."""
    k = Keep(m4emu, {13: (DELAY_ID, DELAY, values(False))})
    k.arm()
    assert k.read == [(13, i) for i in range(12)], 'as many reads as the info counts'
    theirs = DELAY + values(False)
    assert k.apply(DELAY_ID, 12, theirs) == (13, 12, theirs)


def test_the_added_knobs_are_kept_where_the_read_goes_on_too(m4emu):
    k = Keep(m4emu, {4: (FX_LOOP, LOOP, TRAILS), 5: (DELAY_ID, DELAY, values(False))})
    k.arm()
    assert k.apply(FX_LOOP, 3, values(0.0, 0.0, 1.0) + values(True)) == (7, 6, LOOP + values(True))
    theirs = DELAY + values(True)
    assert k.apply(DELAY_ID, 12, theirs) == (13, 12, theirs)


def test_a_read_that_fails_before_the_infos_count_ends_the_note(m4emu):
    k = Keep(m4emu, {1: (NOISE_GATE, GATE)})
    k.counts[1] = 9
    k.arm()
    assert k.read == [(1, i) for i in range(5)]
    assert k.apply(NOISE_GATE, 3, values(-41.0, 0.25, 0.0)) == (4, 4, GATE)


def test_a_first_list_longer_than_a_note_is_noted_as_far_as_the_note_goes(m4emu):
    k = Keep(m4emu, {1: (NOISE_GATE, values(*[float(i) for i in range(30)]))})
    k.arm()
    assert k.read == [(1, i) for i in range(24)]


def test_its_hooks_go_before_the_rebuild_and_the_loader(monkeypatch):
    seen, modules = {}, {}
    real_finish, real_module = pm.Patch.finish_chains, pm.Patch.module

    def finish(self):
        seen.update({site: (c[0], c[1], list(c[2]), list(c[3])) for site, c in self.chains.items()})
        return real_finish(self)

    def module(self, path, inc=None):
        modules[path] = real_module(self, path, inc)
        return modules[path]
    monkeypatch.setattr(pm.Patch, 'finish_chains', finish)
    monkeypatch.setattr(pm.Patch, 'module', module)
    menu_entry0(stock_e0(), None, {ek.FLAG: '1'})
    m = modules[ek.MODULE]
    assert seen[ek.REBUILD_CALL] == ('bl', ek.REBUILD, [m['ek_arm']], [m['ek_disarm']])
    assert seen[ek.APPLY] == ('entry', ek.APPLY_STOCK, [m['ek_apply']], [])


def test_the_called_functions_are_written_once_with_their_stock_bytes():
    """The module has no address of its own: keep.inc carries the feature's CALLED, each with bytes the build asserts."""
    import os
    import re
    src = open(os.path.join(pm.ROOT, ek.MODULE)).read()
    assert '.include "keep.inc"' in src and not re.search(r'^\.equ \w+, 0x(28|10)[0-9a-f]{6}\b', src, re.M)
    assert [n for n, _, _, _ in ek.CALLED] == ['CONTEXT', 'BLOCK_INFO', 'PARAM_READ', 'MEMSET']
    assert ek.keep_inc()['keep.inc'].splitlines()[1:] == [f'.equ {n}, {va | 1:#x}' for n, va, _, _ in ek.CALLED]
    assert all(stock for _, _, stock, _ in ek.CALLED)
    assert {n: stock.replace(' ', '') for n, _, stock, _ in ek.CALLED} == {
        'CONTEXT': '7cf074b8', 'BLOCK_INFO': 'f0b5064697b0', 'PARAM_READ': '2de9f04385b0', 'MEMSET': '5ff800f029130010'}


@pytest.mark.firmware
def test_the_stock_file_has_those_bytes_and_a_build_without_them_stops(monkeypatch):
    read = reader(stock_e0())
    for _, va, stock, _ in ek.CALLED:
        assert read(va, len(bytes.fromhex(stock))) == bytes.fromhex(stock)
    for k, (name, va, stock, what) in enumerate(ek.CALLED):
        wrong = ek.CALLED[:k] + ((name, va, 'ffff' + stock.replace(' ', '')[4:], what),) + ek.CALLED[k + 1:]
        monkeypatch.setattr(ek, 'CALLED', wrong)
        with pytest.raises(SystemExit, match='is not at its stock address'):
            built({ek.FLAG: '1'})
