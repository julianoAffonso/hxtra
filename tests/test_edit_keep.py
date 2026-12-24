"""src/m4/edit_keep.s in unicorn: what it notes of the edit buffer's blocks before HX Edit's whole-preset write, and what it puts
into a block's record as the stock loader applies it; its hooks in a build."""
import struct

import pytest

import features
import patch_amp as pa
import patch_menu as pm
import setting_ids
from features import edit_keep as ek
from firmware import built, menu_entry0, reader, stock_e0

pytestmark = pytest.mark.firmware

MODS = features.load()
IDS = setting_ids.by_name()

CODE, IMAGE, KIND, MODEL = 0x28e60000, 0x28600000, 0x28610000, 0x28449000
CONTEXT, BLOCK_INFO, PARAM_READ, MEMSET = (va for _, va, _, _ in ek.CALLED)     # written in the feature only
FLOAT, BOOL = 3, 1
FX_LOOP, NOISE_GATE = 141, 123
ENTRY, POSITIONS = 0x122, 20            # the decoded image the blocks are applied from: a record for each grid position
ROW_A, ROW_B = range(1, 9), range(11, 19)


def value(kind, v):
    """A record's value: {u8 type, u32 value}."""
    return bytes([kind]) + (struct.pack('<f', v) if kind == FLOAT else struct.pack('<I', int(v)))


def values(*vs):
    return [value(BOOL if isinstance(v, bool) else FLOAT, v) for v in vs]


def cell(position):
    """The cell the loader names a grid position by: 0..7 row A's, 8..15 row B's."""
    return position - 1 if position < 10 else position - 3


class Keep:
    """edit_keep.s with the block model stubbed: blocks is {position: (preset ID, the first list's values)}, or with a third
    item, the values the read gives past that list when it follows a tempo pair (seen on a unit: one more)."""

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
        assert m.read(request, 0x30)[8:] == bytes(0x28), 'the request is cleared'
        zero, zero2, follow, one = m.stack_args(4)
        assert (zero, zero2, one) == (0, 0, 1)
        block = self.blocks[m.reg('r1')]
        vals = block[1] + (block[2] if len(block) > 2 and follow else [])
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

    def record(self, position):
        return IMAGE + 1 + ENTRY * position

    def image(self, records, plan=True):
        """The decoded image of a preset, {position: (preset ID, its first list's count, values)} or with a fourth item, the
        record's type; then ek_plan as the blocks section's apply is about to run."""
        self.m.write(IMAGE, b'\x5a' + b'\xee' * (ENTRY * POSITIONS))
        self.heads = {}
        for position, (pid, first, vals, *kind) in records.items():
            body = b''.join(vals)
            self.heads[position] = bytes(kind or [6]) + bytes(5) + struct.pack('<I', pid & 0xffffffff) + bytes(6)
            self.m.write(self.record(position), self.heads[position] + bytes([len(vals), first]) + body)
        if plan:
            before = self.m.read(IMAGE, 1 + ENTRY * POSITIONS)
            self.m.call(CODE + self.sym['ek_plan'], 0x1234, 0, IMAGE)
            assert self.m.read(IMAGE, 1 + ENTRY * POSITIONS) == before, 'the plan writes nothing into the image'

    def apply(self, position, kind=6, at=None):
        """The record at a grid position after ek_apply (the loader naming the cell of position at, its own unless given):
        (count, first, values)."""
        self.m.write(KIND, bytes([kind]) + b'\xee' * 3 + struct.pack('<I', cell(position if at is None else at)))
        before = self.m.read(IMAGE, 1 + ENTRY * POSITIONS)
        self.m.call(CODE + self.sym['ek_apply'], MODEL, KIND, self.record(position))
        after = self.m.read(IMAGE, 1 + ENTRY * POSITIONS)
        lo, hi = 1 + ENTRY * position, 1 + ENTRY * (position + 1)
        assert after[:lo] == before[:lo] and after[hi:] == before[hi:], 'no other record is written'
        raw = after[lo:hi]
        assert raw[:0x10] == self.heads[position], 'the record\'s head is kept'
        n = raw[0x10]
        assert raw[0x12 + 5 * n:] == b'\xee' * (ENTRY - 0x12 - 5 * n), 'nothing past the values is written'
        return n, raw[0x11], [raw[0x12 + 5 * i: 0x17 + 5 * i] for i in range(n)]

    def write(self, records, order=None):
        """A whole preset written: the plan, then each record applied (in the grid's order, or the positions of order, which
        may repeat: the last result of each)."""
        self.image(records)
        return {position: self.apply(position) for position in (order or sorted(records))}


LOOP = values(0.0, 0.0, 1.0, True, -37.0, 0.3)          # Send, Return, Mix, Gate, Thresh, Decay; Trails is its second list
GATE = values(-41.0, 0.25, 0.0, True)                   # Threshold, Decay, Level, Input SC
TRAILS = values(False)
HX_LOOP = values(0.0, 0.0, 1.0) + TRAILS                # as HX Edit writes them: its own knobs only
HX_GATE = values(-41.0, 0.25, 0.0)


@pytest.fixture
def keep(m4emu):
    k = Keep(m4emu, {1: (FX_LOOP, LOOP), 2: (NOISE_GATE, GATE)})
    k.arm()
    return k


def test_hx_edits_fx_loop_gets_the_gates_knobs_before_its_second_list(keep):
    theirs = values(0.0, 0.0, 1.0) + values(True)       # Send, Return, Mix; Trails turned on in HX Edit
    assert keep.write({1: (FX_LOOP, 3, theirs)}) == {1: (7, 6, LOOP + values(True))}


def test_hx_edits_noise_gate_gets_input_sc(keep):
    assert keep.write({2: (NOISE_GATE, 3, HX_GATE)}) == {2: (4, 4, GATE)}


def test_a_record_no_note_holds_is_left_alone_when_its_cells_note_serves_another(keep):
    """The note serves its own block, which is at another cell now, and the record keeps the defaults the load gives it."""
    theirs = values(-12.0, 0.25, 0.0)
    assert keep.write({2: (NOISE_GATE, 3, theirs), 3: (NOISE_GATE, 3, HX_GATE)}) == {2: (3, 3, theirs), 3: (4, 4, GATE)}


# ---- a stock knob changed in the write: the note of the same cell (the owner's choice for this build, 2026-12-23)

def test_a_stock_knob_changed_keeps_the_added_knobs_at_the_same_cell(keep):
    """An FX Loop's Mix and a Noise Gate's Threshold changed in the write: the record's stock values, the unit's added ones."""
    loop, gate = values(0.0, 0.0, 0.5), values(-12.0, 0.25, 0.0)
    assert keep.write({1: (FX_LOOP, 3, loop + TRAILS), 2: (NOISE_GATE, 3, gate)}) == {
        1: (7, 6, loop + LOOP[3:] + TRAILS), 2: (4, 4, gate + GATE[3:])}


@pytest.mark.parametrize('position', [1, 3, 12])
def test_a_note_of_the_model_at_another_cell_is_not_inherited(keep, position):
    """Another free cell, the cell of a block of another model, and the second row's cell of the same column."""
    theirs = values(-12.0, 0.25, 0.0)
    assert keep.write({position: (NOISE_GATE, 3, theirs)}) == {position: (3, 3, theirs)}


@pytest.mark.parametrize('order', [(14, 14, 3), (3, 14), (14, 3)])
def test_two_gates_on_two_rows_changed_each_keep_their_own(m4emu, order):
    upper, lower = values(-41.0, 0.25, 0.0, True), values(-41.0, 0.25, 0.0, False)
    a, b = values(-12.0, 0.25, 0.0), values(-13.0, 0.25, 0.0)
    k = Keep(m4emu, {3: (NOISE_GATE, upper), 14: (NOISE_GATE, lower)})
    k.arm()
    assert k.write({3: (NOISE_GATE, 3, a), 14: (NOISE_GATE, 3, b)}, order=order) == {
        3: (4, 4, a + upper[3:]), 14: (4, 4, b + lower[3:])}


def test_a_changed_second_rows_block_applied_at_both_cells(m4emu):
    """The loader applies a second row's record at its column's first-row cell too: it is not grown twice there and does not
    take that cell's note, which is of its model as well."""
    upper, lower = values(-41.0, 0.25, 0.0, True), values(-20.0, 0.5, 0.0, False)
    a, b = values(-12.0, 0.25, 0.0), values(-13.0, 0.25, 0.0)
    k = Keep(m4emu, {4: (NOISE_GATE, upper), 14: (NOISE_GATE, lower)})
    k.arm()
    k.image({4: (NOISE_GATE, 3, a), 14: (NOISE_GATE, 3, b)})
    assert k.apply(14, at=4) == (3, 3, b)
    assert k.apply(14) == (4, 4, b + lower[3:])
    assert k.apply(14, at=4) == (4, 4, b + lower[3:])
    assert k.apply(4) == (4, 4, a + upper[3:])


def test_a_note_that_holds_a_records_values_goes_before_the_cells_own(m4emu):
    """The first gate's block is now at the second cell and unchanged; the record at the first cell, of other values, finds
    that cell's note given, though it comes first in the cells' order, and takes neither note."""
    one, two = values(-41.0, 0.25, 0.0, True), values(-20.0, 0.5, 0.0, True)
    theirs = values(-12.0, 0.25, 0.0)
    k = Keep(m4emu, {1: (NOISE_GATE, one), 2: (NOISE_GATE, two)})
    k.arm()
    assert k.write({1: (NOISE_GATE, 3, theirs), 2: (NOISE_GATE, 3, one[:3])}) == {1: (3, 3, theirs), 2: (4, 4, one)}


def test_a_changed_record_grows_to_its_blocks_own_count_and_no_further(m4emu):
    """The read goes on past the list and the values are changed: a whole record stays as it is, a short one gets the block's
    own count, a longer one is not touched."""
    k = Keep(m4emu, {4: (FX_LOOP, LOOP + TRAILS), 5: (DELAY_ID, DELAY + values(False)), 6: (NOISE_GATE, GATE)})
    k.counts.update({4: 6, 5: 12})
    k.arm()
    loop, delay, gate = values(0.0, 0.0, 0.5), values(0.5) + DELAY[1:] + values(True), values(-1.0, 0.5, 0.0, True, 1.0)
    assert k.write({4: (FX_LOOP, 3, loop + TRAILS), 5: (DELAY_ID, 12, delay), 6: (NOISE_GATE, 5, gate)}) == {
        4: (7, 6, loop + LOOP[3:] + TRAILS), 5: (13, 12, delay), 6: (5, 5, gate)}


def test_a_record_with_every_knob_is_left_alone(keep):
    theirs = values(-6.0, 0.5, 1.0, False)
    assert keep.write({2: (NOISE_GATE, 4, theirs)}) == {2: (4, 4, theirs)}


def test_nothing_without_the_whole_preset_write(m4emu):
    k = Keep(m4emu, {1: (NOISE_GATE, GATE)})
    assert k.write({1: (NOISE_GATE, 3, HX_GATE)}) == {1: (3, 3, HX_GATE)}, 'a load that is not the whole-preset write'
    k.arm()
    k.disarm()
    assert k.write({1: (NOISE_GATE, 3, HX_GATE)}) == {1: (3, 3, HX_GATE)}, 'after the write'
    k.arm()
    k.image({1: (NOISE_GATE, 3, HX_GATE)}, plan=False)
    assert k.apply(1) == (3, 3, HX_GATE), 'a record applied before the blocks section\'s apply gave it a note'


def test_only_an_effects_record_of_a_model_that_was_there(keep):
    assert keep.write({2: (NOISE_GATE, 3, HX_GATE, 7)}) == {2: (3, 3, HX_GATE)}, 'a record that is not an effect\'s'
    assert keep.write({2: (122, 3, HX_GATE)}) == {2: (3, 3, HX_GATE)}
    assert keep.write({2: (-1, 3, HX_GATE)}) == {2: (3, 3, HX_GATE)}
    assert keep.write({2: (NOISE_GATE | 0x10000, 3, HX_GATE)}) == {2: (3, 3, HX_GATE)}
    keep.image({2: (NOISE_GATE, 3, HX_GATE)})
    assert keep.apply(2, kind=1) == (3, 3, HX_GATE), 'a record applied to what is not an effect\'s cell'
    assert keep.apply(2) == (4, 4, GATE)


def test_a_noted_block_serves_one_record(keep):
    assert keep.write({2: (NOISE_GATE, 3, HX_GATE), 5: (NOISE_GATE, 3, HX_GATE)}) == {2: (4, 4, GATE), 5: (3, 3, HX_GATE)}


def test_two_blocks_of_a_model_that_trade_places_keep_their_own(m4emu):
    first, second = values(-41.0, 0.25, 0.0, True), values(-20.0, 0.5, 0.0, False)
    k = Keep(m4emu, {1: (NOISE_GATE, first), 2: (NOISE_GATE, second)})
    k.arm()
    assert k.write({1: (NOISE_GATE, 3, second[:3]), 2: (NOISE_GATE, 3, first[:3])}) == {1: (4, 4, second), 2: (4, 4, first)}


def test_both_rows_positions_are_noted_and_an_empty_one_is_not(m4emu):
    other = values(-20.0, 0.5, 0.0, False)
    k = Keep(m4emu, {8: (FX_LOOP, LOOP), 11: (NOISE_GATE, GATE), 18: (NOISE_GATE, other)})
    k.arm()
    assert sorted(regs[1] for regs in k.m.calls(BLOCK_INFO)) == list(ROW_A) + list(ROW_B)
    assert k.write({8: (FX_LOOP, 3, HX_LOOP), 11: (NOISE_GATE, 3, other[:3]), 18: (NOISE_GATE, 3, HX_GATE), 3: (122, 3, HX_GATE)}) == {
        8: (7, 6, LOOP + TRAILS), 11: (4, 4, other), 18: (4, 4, GATE), 3: (3, 3, HX_GATE)}


def test_a_second_write_notes_the_blocks_again(keep):
    keep.write({2: (NOISE_GATE, 3, HX_GATE)})
    keep.blocks = {5: (NOISE_GATE, values(-9.0, 0.1, 0.0, False))}
    keep.arm()
    assert keep.write({5: (NOISE_GATE, 3, values(-9.0, 0.1, 0.0)), 1: (FX_LOOP, 3, HX_LOOP)}) == {
        5: (4, 4, values(-9.0, 0.1, 0.0, False)), 1: (4, 3, HX_LOOP)}


def test_blocks_planned_a_second_time_in_one_write_get_their_notes_again(m4emu):
    """A second pass over a write's blocks starts from the notes, not from what the first pass gave: the same records come out,
    also with the blocks elsewhere, where a note still marked as given left the added knobs at their defaults."""
    k = Keep(m4emu, {1: (FX_LOOP, LOOP), 2: (NOISE_GATE, GATE)})
    k.arm()
    for loop, gate in ((1, 2), (1, 2), (4, 7)):
        assert k.write({loop: (FX_LOOP, 3, HX_LOOP), gate: (NOISE_GATE, 3, HX_GATE)}) == {
            loop: (7, 6, LOOP + TRAILS), gate: (4, 4, GATE)}
    assert k.write({2: (FX_LOOP, 3, HX_LOOP)}) == {2: (7, 6, LOOP + TRAILS)}, 'and no cell keeps a note of the pass before'
    assert k.write({1: (NOISE_GATE, 3, values(1.0, 2.0, 3.0))}) == {1: (3, 3, values(1.0, 2.0, 3.0))}


def test_a_record_that_would_grow_past_its_buffer_is_left_alone(m4emu):
    k = Keep(m4emu, {1: (NOISE_GATE, values(*[float(i) for i in range(24)]))})
    k.arm()
    theirs = values(*[float(i) for i in range(40)])
    assert k.write({1: (NOISE_GATE, 3, theirs)}) == {1: (40, 3, theirs)}


# ---- the loader's order: on a unit (2026-12-22) row B's cells are applied before row A's, and a row B record twice (the
# second time at row A's cell of its column)

def test_a_cell_applied_twice_keeps_its_values_and_takes_no_other_blocks_note(m4emu):
    """A second apply of a cell finds its record as the first left it, and the cell's note is still the cell's."""
    upper, lower = values(-41.0, 0.25, 0.0, True), values(-41.0, 0.25, 0.0, False)
    k = Keep(m4emu, {3: (NOISE_GATE, upper), 14: (NOISE_GATE, lower)})
    k.arm()
    assert k.write({3: (NOISE_GATE, 3, HX_GATE), 14: (NOISE_GATE, 3, HX_GATE)}, order=(14, 14, 3)) == {14: (4, 4, lower), 3: (4, 4, upper)}


def test_a_second_rows_block_keeps_its_knobs(m4emu):
    k = Keep(m4emu, {2: (NOISE_GATE, GATE), 14: (FX_LOOP, LOOP)})
    k.arm()
    assert k.write({2: (NOISE_GATE, 3, HX_GATE), 14: (FX_LOOP, 3, HX_LOOP)}, order=(14, 14, 2)) == {14: (7, 6, LOOP + TRAILS), 2: (4, 4, GATE)}


def test_a_second_rows_record_applied_at_its_columns_first_row_cell_is_left_alone(m4emu):
    """Seen on a unit: inside the apply of a second-row record the loader applies the same record at the first-row cell of its
    column (the call at 0x28e0cb66). Until 2026-12-22 that apply took the note of another block of the model, and a first-row
    block of the model of a second-row one lost its added knobs."""
    upper, lower = values(-41.0, 0.25, 0.0, True), values(-20.0, 0.5, 0.0, True)
    k = Keep(m4emu, {7: (NOISE_GATE, upper), 18: (NOISE_GATE, lower)})
    k.arm()
    k.image({7: (NOISE_GATE, 3, upper[:3]), 18: (NOISE_GATE, 3, lower[:3])})
    assert k.apply(18) == (4, 4, lower)
    assert k.apply(18, at=8) == (4, 4, lower)
    assert k.apply(7) == (4, 4, upper)


def test_a_record_with_no_note_takes_none_at_another_cell(m4emu):
    """Both rows of a column with a block of one model (More Blocks), the second row's with no note: its record applied at
    the first row's cell does not take the first row's."""
    k = Keep(m4emu, {4: (NOISE_GATE, GATE)})
    k.arm()
    k.image({4: (NOISE_GATE, 3, HX_GATE), 14: (NOISE_GATE, 3, values(-9.0, 0.25, 0.0))})
    assert k.apply(14) == (3, 3, values(-9.0, 0.25, 0.0))
    assert k.apply(14, at=4) == (3, 3, values(-9.0, 0.25, 0.0))
    assert k.apply(4) == (4, 4, GATE)


@pytest.mark.parametrize('order', [(1, 2, 13), (13, 13, 1, 2), (2, 13, 1), (13, 2, 1, 13, 2, 1)])
def test_the_order_the_cells_are_applied_in_changes_nothing(m4emu, order):
    one, two, three = values(-41.0, 0.25, 0.0, True), values(-41.0, 0.25, 0.0, False), values(-9.0, 0.25, 0.0, True)
    k = Keep(m4emu, {1: (NOISE_GATE, one), 2: (NOISE_GATE, two), 13: (NOISE_GATE, three)})
    k.arm()
    theirs = {1: (NOISE_GATE, 3, one[:3]), 2: (NOISE_GATE, 3, two[:3]), 13: (NOISE_GATE, 3, three[:3])}
    assert k.write(theirs, order=order) == {1: (4, 4, one), 2: (4, 4, two), 13: (4, 4, three)}


@pytest.mark.parametrize('changed', [False, True])
def test_sixteen_blocks_each_keep_their_own(m4emu, changed):
    """Both rows full (More Blocks takes such a write over such a preset): sixteen gates of the same stock values, every second
    with Input SC on, in the loader's order: row B's cells, each also at row A's of its column, then row A's. Unchanged, and with
    every Threshold changed in the write."""
    cells = [*ROW_A, *ROW_B]
    had = {p: values(-41.0, 0.25, 0.0, k % 2 == 0) for k, p in enumerate(cells)}
    theirs = {p: values(-1.0 - k, 0.25, 0.0) if changed else had[p][:3] for k, p in enumerate(cells)}
    k = Keep(m4emu, {p: (NOISE_GATE, v) for p, v in had.items()})
    k.arm()
    k.image({p: (NOISE_GATE, 3, v) for p, v in theirs.items()})
    got = {}
    for p in ROW_B:
        assert k.apply(p, at=p - 10) == (3, 3, theirs[p]), 'the other row\'s cell gives it nothing'
        got[p] = k.apply(p)
        assert k.apply(p, at=p - 10) == got[p]
    got.update((p, k.apply(p)) for p in ROW_A)
    assert got == {p: (4, 4, theirs[p] + had[p][3:]) for p in cells}


def test_blocks_of_a_model_with_the_same_stock_values_keep_theirs_in_their_order(m4emu):
    """Another block dragged in front of them: each is one cell further, the second now where the first was."""
    one, two = values(-41.0, 0.25, 0.0, True), values(-41.0, 0.25, 0.0, False)
    k = Keep(m4emu, {1: (NOISE_GATE, one), 2: (NOISE_GATE, two), 3: (FX_LOOP, LOOP)})
    k.arm()
    assert k.write({1: (FX_LOOP, 3, HX_LOOP), 2: (NOISE_GATE, 3, HX_GATE), 3: (NOISE_GATE, 3, HX_GATE)}, order=(3, 2, 1)) == {
        1: (7, 6, LOOP + TRAILS), 2: (4, 4, one), 3: (4, 4, two)}


def test_blocks_of_a_model_with_the_same_stock_values_that_trade_places_are_not_told_apart(m4emu):
    """The limit: HX Edit's two records are the same, so nothing says the blocks traded places, and the added knobs stay in
    the blocks' order."""
    one, two = values(-41.0, 0.25, 0.0, True), values(-41.0, 0.25, 0.0, False)
    k = Keep(m4emu, {1: (NOISE_GATE, one), 2: (NOISE_GATE, two)})
    k.arm()
    assert k.write({1: (NOISE_GATE, 3, HX_GATE), 2: (NOISE_GATE, 3, HX_GATE)}) == {1: (4, 4, one), 2: (4, 4, two)}


def test_a_block_whose_values_changed_takes_no_other_blocks(m4emu):
    one, two = values(-41.0, 0.25, 0.0, True), values(-20.0, 0.5, 0.0, False)
    k = Keep(m4emu, {1: (NOISE_GATE, one), 2: (NOISE_GATE, two)})
    k.arm()
    theirs = values(-1.0, 0.25, 0.0)
    assert k.write({4: (NOISE_GATE, 3, theirs), 5: (NOISE_GATE, 3, one[:3])}) == {4: (3, 3, theirs), 5: (4, 4, one)}


# ---- where a block's first list ends

DELAY = values(0.375, 0.48, True, 0.28, 0.2, 0.0, 1.0, 0.272, 0.1, 3.0, 5.0, True)     # a delay's twelve; Trails is its second list
DELAY_ID = 86


def test_the_read_is_asked_not_to_follow_a_tempo_pair_and_ends_with_the_list(m4emu):
    """A unit's own preset written back whole (2026-12-22): the read that follows a tempo pair gave a delay's thirteenth
    value, the record's twelve looked short, one was put in, and the loader dropped the whole preset."""
    k = Keep(m4emu, {13: (DELAY_ID, DELAY, values(False))})
    k.arm()
    assert k.read == [(13, i) for i in range(12)], 'as many reads as the info counts'
    theirs = DELAY + values(False)
    assert k.write({13: (DELAY_ID, 12, theirs)}) == {13: (13, 12, theirs)}


def test_a_read_that_goes_on_past_the_first_list_is_not_noted(m4emu):
    """The info's count ends the note whatever the read does."""
    k = Keep(m4emu, {13: (DELAY_ID, DELAY + values(False))})
    k.counts[13] = 12
    k.arm()
    assert k.read == [(13, i) for i in range(12)]
    theirs = DELAY + values(False)
    assert k.write({13: (DELAY_ID, 12, theirs)}) == {13: (13, 12, theirs)}


def test_the_added_knobs_are_kept_where_the_read_goes_on_too(m4emu):
    k = Keep(m4emu, {4: (FX_LOOP, LOOP + TRAILS), 5: (DELAY_ID, DELAY + values(False))})
    k.counts.update({4: 6, 5: 12})
    k.arm()
    theirs = DELAY + values(True)
    assert k.write({4: (FX_LOOP, 3, values(0.0, 0.0, 1.0) + values(True)), 5: (DELAY_ID, 12, theirs)}) == {
        4: (7, 6, LOOP + values(True)), 5: (13, 12, theirs)}


def test_a_read_that_fails_before_the_infos_count_ends_the_note(m4emu):
    k = Keep(m4emu, {1: (NOISE_GATE, GATE)})
    k.counts[1] = 9
    k.arm()
    assert k.read == [(1, i) for i in range(5)]
    assert k.write({1: (NOISE_GATE, 3, HX_GATE)}) == {1: (4, 4, GATE)}


def test_a_note_holds_the_first_list_up_to_its_cap(m4emu):
    long = values(*[float(i) for i in range(30)])
    k = Keep(m4emu, {1: (NOISE_GATE, long)})
    k.arm()
    assert k.read == [(1, i) for i in range(24)]
    assert k.write({1: (NOISE_GATE, 20, long[:20])}) == {1: (24, 24, long[:24])}


@pytest.mark.parametrize('extra, grows', [(24, True), (25, False)])
def test_a_record_grows_to_48_values_and_no_further(m4emu, extra, grows):
    note = values(*[float(i) for i in range(24)])
    k = Keep(m4emu, {1: (NOISE_GATE, note)})
    k.arm()
    second = values(*[100.0 + i for i in range(extra)])
    theirs = note[:3] + second
    assert k.write({1: (NOISE_GATE, 3, theirs)}) == {1: (48, 24, note + second) if grows else (len(theirs), 3, theirs)}


@pytest.mark.firmware
def test_every_added_knob_is_last_in_its_models_first_list():
    """ek_apply adds the noted values past the record's own: HX Edit's record holds the stock list, so the knobs the FX Loop
    gate, Input SC and GR add must follow it, with nothing after them, as build.py's steps leave them."""
    import patch_click
    import patch_comp as pc
    import patch_gate as pg
    import patch_sidechain as sc
    from test_gate import QUIET, entries, stock_l6ia, ui_counts
    stock = stock_l6ia()
    added, _ = patch_click.add_click(stock, **QUIET)
    out = pc.patch_comp(sc.patch_sidechain(pg.patch_gate(added, **QUIET), **QUIET), **QUIET)
    before, after = entries(stock)[0], entries(out)[0]
    knobs = [(pg.MODELS, [k[0] for k in pg.KNOBS]), (sc.MODELS, [sc.KNOB]),
             ([m for m, _ in pc.COMP_MODELS], [k[0] for k in pc.GR_KNOBS])]
    for models, names in knobs:
        for model in models:
            old, new = pa.find_model(before, model)['params'], pa.find_model(after, model)
            n = len(old) + len(names)
            assert [(p['name'], p['slot']) for p in new['params']] == [(p['name'], p['slot']) for p in old] + \
                [(name, len(old) + 1 + k) for k, name in enumerate(names)], model
            assert ui_counts(out, new['words'][2]) == (n, n, n), model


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
    menu_entry0(stock_e0(), None, {})
    m = modules[ek.MODULE]
    kind, stock, before, after = seen[ek.REBUILD_CALL]          # shared with More snapshots, where that is built
    assert (kind, stock) == ('bl', ek.REBUILD) and m['ek_arm'] in before and m['ek_disarm'] in after
    assert seen[ek.BLOCKS_CALL] == ('bl', ek.BLOCKS, [m['ek_plan']], [])
    assert seen[ek.APPLY] == ('entry', ek.APPLY_STOCK, [m['ek_apply']], [])


@pytest.mark.parametrize('result', [0, -44])
def test_the_notes_are_taken_and_dropped_under_the_block_models_lock(result):
    """The stock 0x28df2038 of a build, run in unicorn: the lock, the notes (a look at each of the 16 cells), the rebuild, and
    the lock given back, with the rebuild's result whether it went through or not."""
    pytest.importorskip('unicorn')
    from firmware import built_e0
    from test_more_blocks import Emu
    e, log, held = Emu(built_e0({})), [], []
    e.stub(CONTEXT, lambda e: e.setreg('r0', 0x1234))
    e.stub(MEMSET, lambda e: None)
    e.stub(BLOCK_INFO, lambda e: (log.append(('look', len(held))), e.setreg('r0', -1)))
    e.stub(0x28e0eb9c, lambda e: held.append(1))
    e.stub(0x28e0eba0, lambda e: held.pop())
    e.stub(ek.REBUILD, lambda e: (log.append(('rebuild', len(held), e.reg('r0'), e.reg('r1'))), e.setreg('r0', result)))
    assert e.call(0x28df2038, 0x28f00000, 0x456) == result & 0xffffffff
    assert log == [('look', 1)] * 16 + [('rebuild', 1, 0x28f00000, 0x456)] and not held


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
        'CONTEXT': '7cf074b8', 'BLOCK_INFO': 'f0b5064697b0', 'PARAM_READ': '2de9f04786b0', 'MEMSET': '5ff800f029130010'}


@pytest.mark.firmware
def test_the_stock_file_has_those_bytes_and_a_build_without_them_stops(monkeypatch):
    read = reader(stock_e0())
    for _, va, stock, _ in ek.CALLED:
        assert read(va, len(bytes.fromhex(stock))) == bytes.fromhex(stock)
    for k, (name, va, stock, what) in enumerate(ek.CALLED):
        wrong = ek.CALLED[:k] + ((name, va, 'ffff' + stock.replace(' ', '')[4:], what),) + ek.CALLED[k + 1:]
        monkeypatch.setattr(ek, 'CALLED', wrong)
        with pytest.raises(SystemExit, match='is not at its stock address'):
            built({})
