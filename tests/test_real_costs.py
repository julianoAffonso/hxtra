"""Real costs (HX_REAL_COSTS): the limit, the fixed part and the measured models' costs in a built Entry 0."""
import struct

import pytest

import patch_amp as pa
from features import real_costs as rc
from firmware import built, reader, stock_e0

pytestmark = pytest.mark.firmware


def table(read, e0):
    """{preset_id: cost} of the Static Model Table."""
    A = pa.e0_device(pa._parse_e0_segments(e0))
    base = struct.unpack('<I', read(A.TAB1_BASE_PTRS[0], 4))[0]
    _, count = pa._decode_thumb_movw(read(A.TAB1_CNT_INSN, 4))
    return {pid: cost for _, pid, _, cost in (struct.unpack('<IHHI', read(base + 12 * k, 12)) for k in range(count))}


def test_the_encodings_are_the_stock_ones():
    read = reader(stock_e0())
    assert read(rc.LIMIT_AT, 4) == rc.movw(0, rc.STOCK_LIMIT)
    assert read(rc.BASE_AT[0], 4) == rc.movw(3, rc.STOCK_BASE) and read(rc.BASE_AT[1], 4) == rc.addw(3, 3, rc.STOCK_BASE)


def test_the_limit_the_fixed_part_and_the_measured_costs():
    stock = table(reader(stock_e0()), stock_e0())
    read, on = built({rc.FLAG: '1'})
    assert 'real_costs' in on
    assert read(rc.LIMIT_AT, 4) == rc.movw(0, rc.LIMIT)
    assert read(rc.BASE_AT[0], 4) == rc.movw(3, rc.BASE) and read(rc.BASE_AT[1], 4) == rc.addw(3, 3, rc.BASE)
    want = rc.loads()
    new = table(read, stock_e0())
    assert len(want) > 600
    for pid, cost in stock.items():
        assert new[pid] == (want[pid][1] if pid in want else cost)
        assert pid not in want or want[pid][0] == cost            # the file's stock cost is the stock table's


def test_a_model_measured_far_under_its_cost_keeps_it():
    want, every = rc.loads(), {}
    import csv
    for r in csv.DictReader(open(rc.LOADS, newline='')):
        every[int(r['preset_id'])] = (int(r['declared']), int(r['measured']))
    left = {p: v for p, v in every.items() if p not in want}
    assert left and all(m < rc.TRUST * d for d, m in left.values())
    assert all(m >= rc.TRUST * d for d, m in want.values())


def test_without_the_flag_nothing_changes():
    read, on = built({})
    assert 'real_costs' not in on and read(rc.LIMIT_AT, 4) == rc.movw(0, rc.STOCK_LIMIT)
    assert table(read, stock_e0()) == table(reader(stock_e0()), stock_e0())


def test_the_dsp_meters_budget_follows():
    assert rc.budget() == (rc.LIMIT - rc.BASE) // 100
