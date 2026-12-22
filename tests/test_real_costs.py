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


def test_each_cost_in_the_table_is_what_the_rule_gives():
    rows = rc.costs()
    assert len(rows) > 800 and len(rc.loads()) > 700
    assert [r for r in rows if rc.rule(*r[1:5]) != r[5]] == []


def test_the_rule():
    assert rc.rule(1000, 900, 950) == 950 and rc.rule(1000, 1100, 950) == 1100      # the heavier of two trusted measures
    assert rc.rule(1000, 197, 778) is None                # a rest measure far under the stock cost is not trusted: stock or theirs
    assert rc.rule(4000, 2000, 4100) == 4100 and rc.rule(1000, None, 990) is None and rc.rule(1000, None, 1010) == 1010
    assert rc.rule(1000, 900, 950, (980, 940)) == 980     # a cost under stock goes up to the heavier knob end
    assert rc.rule(1000, 900, 950, (1040, 940)) == 1040 and rc.rule(1000, 900, 950, (930, 940)) == 950
    assert rc.rule(1000, 1100, 1050, (1300, 1400)) == 1100        # a cost at or over stock is left alone
    assert rc.rule(1000, 900, 950, (1000, 0)) is None     # raised to exactly the stock cost: the stock cost
    assert rc.rule(1000, 900, None) == 900 and rc.rule(1000, 600, None) is None


def test_the_rest_measures_in_the_table_are_the_ones_taken():
    import csv
    mine = {int(r['preset_id']): (int(r['declared']), int(r['measured'])) for r in csv.DictReader(open(rc.LOADS, newline=''))}
    table = {pid: (stock, m) for pid, stock, m, _, _, _ in rc.costs() if m is not None}
    assert table == mine and len(mine) > 700


def test_without_the_flag_nothing_changes():
    read, on = built({})
    assert 'real_costs' not in on and read(rc.LIMIT_AT, 4) == rc.movw(0, rc.STOCK_LIMIT)
    assert table(read, stock_e0()) == table(reader(stock_e0()), stock_e0())


def test_the_dsp_meters_budget_follows():
    assert rc.BASE == rc.EMPTY + rc.SPREAD == 1900 and rc.base() == rc.BASE
    assert rc.budget() == (rc.LIMIT - rc.BASE) // 100 == 76


def test_a_features_fixed_addition_counts_when_the_build_has_it(monkeypatch):
    assert rc.FIXED == {'io_meter': 0}, 'the I/O meters with the number Off: under 0.3%, until measured on a unit'
    monkeypatch.setitem(rc.FIXED, 'io_meter', 130)
    assert rc.base(['io_meter', 'gr']) == rc.BASE + 130 and rc.base(['gr']) == rc.BASE
    assert rc.budget(['io_meter']) == (rc.LIMIT - rc.BASE - 130) // 100 == 74
    read, _ = built({rc.FLAG: '1', 'HX_IO_METER': '1'})
    assert read(rc.BASE_AT[0], 4) == rc.movw(3, rc.BASE + 130) and read(rc.BASE_AT[1], 4) == rc.addw(3, 3, rc.BASE + 130)
    read, _ = built({rc.FLAG: '1'})
    assert read(rc.BASE_AT[0], 4) == rc.movw(3, rc.BASE)


def meter_budget(env, monkeypatch):
    """DSP_BUDGET of the DSP meter's inc in the build env describes."""
    from features import dsp_meter
    got = []
    real = dsp_meter.dsp_meter_inc
    monkeypatch.setattr(dsp_meter, 'dsp_meter_inc', lambda *a, **kw: got.append(a[2]) or real(*a, **kw))
    read, _ = built({'HX_DSP_METER': '1', **env})
    return read, got[-1]


def test_a_measured_empty_preset_takes_the_place_of_the_fixed_part(monkeypatch):
    """HX_REAL_EMPTY, the empty preset's load read on a unit running the build: the fixed part is that and SPREAD, in the limit
    check's two instructions and in the DSP meter's used/N."""
    monkeypatch.setitem(rc.FIXED, 'io_meter', 130)
    read, shown = meter_budget({rc.FLAG: '1', 'HX_IO_METER': '1', rc.EMPTY_VAR: '1650'}, monkeypatch)
    assert read(rc.BASE_AT[0], 4) == rc.movw(3, 1750) and read(rc.BASE_AT[1], 4) == rc.addw(3, 3, 1750)
    assert shown == (rc.LIMIT - 1750) // 100 == 77, 'measured on the build itself: no FIXED on top'
    read, shown = meter_budget({rc.FLAG: '1', 'HX_IO_METER': '1'}, monkeypatch)
    assert read(rc.BASE_AT[0], 4) == rc.movw(3, rc.BASE + 130) and shown == 74
    assert meter_budget({}, monkeypatch)[1] == 75, 'stock'


@pytest.mark.parametrize('raw', ['18', '18.5', '999', '3001', 'x', '-1800'])
def test_a_measure_that_is_no_load_in_hundredths_stops_the_build(raw):
    with pytest.raises(SystemExit, match='HX_REAL_EMPTY is the empty preset'):
        built({rc.FLAG: '1', rc.EMPTY_VAR: raw})


def test_a_measure_goes_only_to_the_model_it_was_taken_on():
    want = {5: (1000, 800), 7: (500, 650), 9: (300, 310)}
    new, left = rc.priced([(4, 111), (5, 1000), (7, 2275), (8, 500)], want)
    assert new == {1: 800}
    assert left == [(7, 'costs 2275, not the stock 500 its measure of 650 was taken against'),
                    (9, 'is not in the Static Model Table')]


def nam_steps(tmp_path, env):
    """build.py's NAM steps on the stock file, then tools/patch_menu.py with env: (its stdout, the Static Model Table)."""
    import importlib.util
    import os
    import subprocess
    import sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    spec = importlib.util.spec_from_file_location('hxtra_build', os.path.join(root, 'build.py'))
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    src = os.environ['HX_STOMP_HXF']
    clean = {k: v for k, v in os.environ.items() if not k.startswith('HX_')}
    for k, step in enumerate(build.STEPS['HX_Stomp'][:2]):          # remove-model 555, add-fx-model on 555
        dst = str(tmp_path / f'nam_{k}.l6ia')
        r = subprocess.run([sys.executable, 'tools/patch_amp.py', step[0], src, dst, *step[1:]], cwd=root, env=clean,
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        src = dst
    out = str(tmp_path / 'menu.l6ia')
    r = subprocess.run([sys.executable, 'tools/patch_menu.py', src, out], cwd=root, env={**clean, **env}, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    e0 = pa.get_entry_swapped(pa.load_l6ia_from_any(out)[0], 0)
    return r.stdout, table(reader(e0), e0), int(build.STEPS['HX_Stomp'][1][build.STEPS['HX_Stomp'][1].index('--dsp-cost') + 1])


def test_after_the_nam_steps_nam_keeps_its_cost_and_the_log_says_so(tmp_path, monkeypatch):
    """NAM A2 Lite sits on preset ID 555, Xenomorph Fuzz Mono's, whose rest measure (1000 declared, 197) is under TRUST and so not
    applied: with it applied all the same, the row still keeps NAM's cost, since it is not the stock cost the measure names."""
    stock = table(reader(stock_e0()), stock_e0())
    stdout, new, nam_cost = nam_steps(tmp_path, {rc.FLAG: '1'})
    assert stock[555] == 1000 and new[555] == nam_cost == 2275
    assert 'real costs: fixed part 1900, limit 9500, 732 models at their measured cost' in stdout
    want = rc.loads()
    assert 555 not in want and all(new[pid] == load for pid, (_, load) in want.items())
    rows = [(pid, cost) for pid, cost in new.items()]
    priced, left = rc.priced([(pid, stock.get(pid, cost) if pid != 555 else cost) for pid, cost in rows], {**want, 555: (1000, 197)})
    assert rows.index((555, 2275)) not in priced
    assert left == [(555, 'costs 2275, not the stock 1000 its measure of 197 was taken against')]
