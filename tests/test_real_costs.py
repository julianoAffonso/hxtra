"""Real costs (HX_REAL_COSTS): the limit, the fixed part and the measured models' costs in a built Entry 0."""
import csv
import struct

import pytest

import patch_amp as pa
from features import real_costs as rc
from firmware import branch_target, built, built_e0, reader, stock_e0

pytestmark = pytest.mark.firmware


def table(read, e0):
    """{preset_id: cost} of the Static Model Table."""
    A = pa.e0_device(pa._parse_e0_segments(e0))
    base = struct.unpack('<I', read(A.TAB1_BASE_PTRS[0], 4))[0]
    _, count = pa._decode_thumb_movw(read(A.TAB1_CNT_INSN, 4))
    return {pid: cost for _, pid, _, cost in (struct.unpack('<IHHI', read(base + 12 * k, 12)) for k in range(count))}


def limit(read, total):
    """What the limit check of the image read reads answers for a total, before any preset loads."""
    import m4emu
    check = branch_target(rc.LIMIT_AT, read(rc.LIMIT_AT, 4))
    emu = m4emu.M4(read(check & ~3, 0x80), check & ~3)
    return emu.call(check, 0, total)


def test_the_encodings_are_the_stock_ones():
    read = reader(stock_e0())
    assert read(rc.LIMIT_AT, len(rc.LIMIT_CHECK)) == rc.LIMIT_CHECK and rc.LIMIT_CHECK[:4] == rc.movw(0, rc.STOCK_LIMIT)
    assert read(rc.BASE_AT[0], 4) == rc.movw(3, rc.STOCK_BASE) and read(rc.BASE_AT[1], 4) == rc.addw(3, 3, rc.STOCK_BASE)


def test_the_limit_the_fixed_part_and_the_measured_costs():
    stock = table(reader(stock_e0()), stock_e0())
    read, on = built({rc.FLAG: '1'})
    assert 'real_costs' in on
    assert [limit(read, total) for total in (rc.LIMIT, rc.LIMIT + 1)] == [1, 0]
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
    assert rc.rule(1000, 1100, 1050, (1030, 1140)) == 1140       # and so does one over it
    assert rc.rule(1000, 900, 950, (1000, 0)) is None     # raised to exactly the stock cost: the stock cost
    assert rc.rule(1000, 900, None) == 900 and rc.rule(1000, 600, None) is None


def test_the_rest_measures_in_the_table_are_the_ones_taken():
    mine = {int(r['preset_id']): (int(r['declared']), int(r['measured'])) for r in csv.DictReader(open(rc.LOADS, newline=''))}
    table = {pid: (stock, m) for pid, stock, m, _, _, _ in rc.costs() if m is not None}
    assert table == mine and len(mine) > 700


def test_without_the_flag_nothing_changes():
    read, on = built({})
    assert 'real_costs' not in on and read(rc.LIMIT_AT, 4) == rc.movw(0, rc.STOCK_LIMIT)
    assert table(read, stock_e0()) == table(reader(stock_e0()), stock_e0())


def test_the_dsp_meters_budget_follows():
    assert rc.BASE == rc.EMPTY + rc.SPREAD == 2100 and rc.base() == rc.BASE
    assert rc.budget() == (rc.LIMIT - rc.BASE) // 100 == 74


def test_the_fixed_part_covers_the_empty_preset_with_the_io_number_on():
    """HXtra + HXpad 1.6 on an HX Stomp, 2027-01-01, command 0x36 (whole per cents), a preset with no block: 19 with I/O Number
    Off, 20 with Live or Max 10s. A person turns it on at any time and the unit refuses a block only as it is added, so the
    fixed part counts the heavier reading, and the room for what a full preset reads over its blocks stays."""
    number_on = 2000
    assert rc.base(['io_meter']) - rc.SPREAD >= number_on


def test_a_features_fixed_addition_counts_when_the_build_has_it(monkeypatch):
    assert rc.FIXED == {'io_meter': 0}, 'the I/O meters with the number Off: under 0.3%, until measured on a unit'
    monkeypatch.setitem(rc.FIXED, 'io_meter', 130)
    assert rc.base(['io_meter', 'gr']) == rc.BASE + 130 and rc.base(['gr']) == rc.BASE
    assert rc.budget(['io_meter']) == (rc.LIMIT - rc.BASE - 130) // 100 == 72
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
    assert read(rc.BASE_AT[0], 4) == rc.movw(3, rc.BASE + 130) and shown == 72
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
    assert 'real costs: fixed part 2100, limit 9500, 732 models at their measured cost' in stdout
    want = rc.loads()
    assert 555 not in want and all(new[pid] == load for pid, (_, load) in want.items())
    rows = [(pid, cost) for pid, cost in new.items()]
    priced, left = rc.priced([(pid, stock.get(pid, cost) if pid != 555 else cost) for pid, cost in rows], {**want, 555: (1000, 197)})
    assert rows.index((555, 2275)) not in priced
    assert left == [(555, 'costs 2275, not the stock 1000 its measure of 197 was taken against')]


# A preset over the limit: strict for what the player adds, open for a preset that loads (src/m4/real_costs.s). The stock code
# runs here from the loader's caller down, with the stock cost lookup; only the loader itself is a stand-in, which places a list
# of blocks as the stock one does: ask whether each fits, count it, or stop at -19.

FITS, LOAD_BLOCKS, CLEAR_ALL = 0x28dfae0c, 0x28e024e0, 0x28e022d4
APPLY_CALLER = 0x28deb1d4           # the blocks section, which a stored preset and a 0x15 write both come through
TAKE, GIVE, STATE = 0x28e07844, 0x28e0785c, 0x2843ebb0
MODEL, PATH, NODES, LIST, DESCS, OK = 0x28f10000, 0x28f20000, 0x28f143fc, 0x28f30000, 0x28f31000, 0x28f32000
TOTAL = PATH + 0xa88


class Loads:
    """The image e0 with a block model, a path and the loader's stand-in."""

    def __init__(self, e0):
        import patch_menu as pm
        from test_more_blocks import Emu
        self.e, read = Emu(e0), reader(e0)
        A = pa.e0_device(pa._parse_e0_segments(e0))
        base = struct.unpack('<I', read(A.TAB1_BASE_PTRS[0], 4))[0]
        _, count = pa._decode_thumb_movw(read(A.TAB1_CNT_INSN, 4))
        rows = sorted(struct.unpack('<IHHI', read(base + 12 * k, 12)) for k in range(count))    # by name, as the search wants them
        self.e.uc.mem_write(base, b''.join(struct.pack('<IHHI', *row) for row in rows))
        self.names = {pid: (name, cost) for name, pid, _, cost in rows}
        self.fixed = pa._decode_thumb_movw(read(rc.BASE_AT[0], 4))[1]
        self.held, self.log = 0, []
        e = self.e
        for a in (MODEL, PATH, PATH + 0x1000):
            e.uc.mem_write(a, b'\0' * 0x1000)
        e.w32(NODES, PATH)
        e.w32(TOTAL, self.fixed)
        e.w8(STATE + 8, 2)
        e.stub(0x28e05d34, lambda e: e.setreg('r0', MODEL))
        e.stub(0x28e05c50, lambda e: e.setreg('r0', 1))
        e.stub(TAKE, lambda e: self.lock(1))
        e.stub(GIVE, lambda e: self.lock(-1))
        for fn in (0x28e05010, 0x28e05f08, 0x28e04fb0):
            e.stub(fn, lambda e: e.setreg('r0', 0))
        e.stub(rc.CLEAR, lambda e: (self.log.append('clear'), e.w32(TOTAL, self.fixed), e.setreg('r0', 0)))
        a = pm.Asm(rc.LOAD)
        a.h(0xb530, 0xb083)                     # push {r4, r5, lr}; sub sp, #12
        a.movw_movt(4, LIST)
        a.movw_movt(5, PATH)
        a.label('next')
        self.at = rc.LOAD + a.pos()
        a.h(0xbf00)                             # nop: the Python hook, before each block (r4 the list's place)
        a.h(0xf854, 0x3b04)                     # ldr r3, [r4], #4
        a.h(0x2b00)
        a.b16('eq', 'done')
        a.h(0x4629, 0x2200, 0xa802, 0x9000)     # mov r1, r5; movs r2, #0; add r0, sp, #8; str r0, [sp]
        a.bl(FITS)
        a.h(0xf89d, 0x0008, 0x2800)             # ldrb r0, [sp, #8]; cmp r0, #0
        a.b16('ne', 'next')
        a.h(0xf06f, 0x0012)                     # mvn r0, #18: -19, as 0x28e00108
        a.b16('b', 'out')
        a.label('done')
        a.h(0x2000)
        a.label('out')
        a.h(0xb003, 0xbd30)
        code = a.bytes()
        e.uc.mem_write(rc.LOAD, code)
        import unicorn
        e.uc.hook_add(unicorn.UC_HOOK_CODE, lambda uc, addr, size, data: self.placing(), begin=self.at, end=self.at)

    def lock(self, by):
        self.held += by
        self.log.append('take' if by > 0 else 'give')

    def placing(self):
        """Before a block is asked for: the one before it fitted, so it counts now."""
        k = (self.e.reg('r4') - LIST) // 4
        assert self.held == 1, 'the loader runs under the block model\'s lock'
        if k:
            self.e.w32(TOTAL, self.e.r32(TOTAL) + self.names[self.list[k - 1]][1])

    def desc(self, pid, k=0):
        d = DESCS + 0x40 * k
        self.e.uc.mem_write(d, struct.pack('<IIII', 1, self.names[pid][0], 0, 0))      # an effect: kind 1, the model's name
        return d

    def load(self, pids):
        """The blocks section's load of the models pids -> its result."""
        self.list = list(pids)
        self.e.w32(TOTAL, self.fixed)
        for k, pid in enumerate(self.list):
            self.e.w32(LIST + 4 * k, self.desc(pid, k))
        self.e.w32(LIST + 4 * len(self.list), 0)
        r = self.e.call(LOAD_BLOCKS, 0, 0, DESCS, 0x16a9)
        assert self.held == 0
        return r - (1 << 32) if r >> 31 else r

    @property
    def total(self):
        return self.e.r32(TOTAL)

    def fits(self, pid, old=None):
        """Whether the model fits now, on an empty cell or in place of the block of model old."""
        sp = 0x28f7f000
        self.e.w32(sp, OK)
        block = 0
        if old is not None:
            block = 0x28f33000
            self.e.w32(block + 0x44, self.names[old][1])
        assert self.e.call(FITS, 0, PATH, block, self.desc(pid, 100), sp=sp) == 0, 'the cost is found'
        return self.e.r8(OK)

    def move(self, pid):
        """A move of the block: freed, then asked for again; back in place when it fits."""
        cost = self.names[pid][1]
        self.e.w32(TOTAL, self.total - cost)
        ok = self.fits(pid)
        if ok:
            self.e.w32(TOTAL, self.total + cost)
        return ok

    def heavier(self):
        """(a model the open preset has room for by LIMIT alone, one it has none for)"""
        by = sorted(self.names, key=lambda pid: self.names[pid][1])
        return by[0], by[-1]


BUILDS = {'alone': {rc.FLAG: '1'}, 'more blocks': {rc.FLAG: '1', 'HX_MORE_BLOCKS': '1'},
          'owner': {rc.FLAG: '1', 'HX_MORE_BLOCKS': '1', 'HX_EDIT_KEEP': '1', 'HX_OVERLOAD_GUARD': '1', 'HX_VOLUME_OFF': '1'}}


@pytest.fixture(scope='module', params=BUILDS, ids=str)
def image(request):
    pytest.importorskip('unicorn')
    return built_e0(BUILDS[request.param])


def over(loads):
    """Models whose stock costs a stock unit takes and whose costs here pass LIMIT: heaviest risers first, one of each."""
    stock = table(reader(stock_e0()), stock_e0())
    rise = sorted((pid for pid in stock if pid in loads.names), key=lambda pid: stock[pid] - loads.names[pid][1])
    pids, declared = [], rc.STOCK_BASE
    for pid in rise:
        if declared + stock[pid] <= rc.STOCK_LIMIT and len(pids) < 8:
            pids.append(pid)
            declared += stock[pid]
    assert declared <= rc.STOCK_LIMIT < rc.LIMIT < loads.fixed + sum(loads.names[pid][1] for pid in pids)
    return pids


def test_a_preset_stock_admits_opens_whole(image):
    loads = Loads(image)
    pids = over(loads)
    assert loads.load(pids) == 0
    assert loads.total == loads.fixed + sum(loads.names[pid][1] for pid in pids) > rc.LIMIT


def test_the_same_preset_was_refused_at_the_block_that_passed_the_limit():
    """What the limit alone did: the check with 9500 in its movw, as before."""
    e0 = bytearray(built_e0({rc.FLAG: '1'}))
    at = pa._e0_vaddr_to_foff(pa._parse_e0_segments(e0), rc.LIMIT_AT, 4)
    e0[at:at + 4] = rc.movw(0, rc.LIMIT)
    loads = Loads(e0)
    assert loads.load(over(loads)) == -19


def test_an_open_preset_over_the_limit_takes_nothing_heavier_and_loses_no_block(image):
    loads = Loads(image)
    pids = over(loads)
    loads.load(pids)
    opened, (light, heavy) = loads.total, loads.heavier()
    assert not loads.fits(light), 'no block is added'
    assert loads.fits(pids[0], old=pids[0]) and loads.fits(light, old=pids[0]), 'the same model again, or a lighter one'
    assert not loads.fits(heavy, old=light), 'no heavier one'
    for pid in pids:
        assert loads.move(pid), 'a move frees the block first: refused then, it would be lost'
    assert loads.total == opened
    loads.e.w32(TOTAL, opened - loads.names[pids[0]][1])        # the block removed, then put back
    assert loads.fits(pids[0])


def test_an_ordinary_preset_keeps_the_limit(image):
    loads = Loads(image)
    light, _ = loads.heavier()
    loads.load(over(loads))
    assert loads.load([light]) == 0
    room = rc.LIMIT - loads.names[light][1]
    loads.e.w32(TOTAL, room)
    assert loads.fits(light)
    loads.e.w32(TOTAL, room + 1)
    assert not loads.fits(light), 'the preset before, over the limit, leaves nothing behind'


def test_a_load_that_fails_does_not_leave_the_check_open(image):
    """A total no stock check let in stops the load at -19, and the check is strict again; the clear after it (0x28e022d4, as
    after a 0x15 write or a stored preset that does not load) leaves the plain limit."""
    loads = Loads(image)
    light, heavy = loads.heavier()
    assert loads.load([heavy] * 16) == -19
    stopped = loads.total
    assert rc.LIMIT < stopped <= rc.load_limit(loads.fixed)
    assert not loads.fits(light)
    loads.e.call(CLEAR_ALL, 0)
    assert loads.log[-3:] == ['take', 'clear', 'give'] and loads.held == 0
    loads.e.w32(TOTAL, rc.LIMIT + 1 - loads.names[light][1])
    assert not loads.fits(light)
    assert loads.load([light]) == 0, 'a second try loads'


def test_a_load_that_does_not_start_leaves_the_check_as_it_was(image):
    loads = Loads(image)
    light, _ = loads.heavier()
    loads.load(over(loads))
    opened = loads.total
    loads.e.w8(STATE + 8, 1)                # the block model not up: 0x28e024e0 turns back before the lock
    loads.e.call(LOAD_BLOCKS, 0, 0, DESCS, 0x16a9)
    assert loads.total == opened and not loads.fits(light)


def test_every_load_comes_through_the_one_call(image):
    """The loader and its caller have one call each in the code, so no way to load a preset misses the open check."""
    calls = {rc.LOAD: [], LOAD_BLOCKS: []}
    for e0 in (stock_e0(),):
        for _, off, size, va, _ in pa._parse_e0_segments(e0):
            for at in range(off, off + size - 3, 2):
                if e0[at + 1] & 0xf8 == 0xf0 and e0[at + 3] & 0xd0 == 0xd0:
                    t = branch_target(va + at - off, e0[at:at + 4])
                    if t in calls:
                        calls[t].append(va + at - off)
    assert calls == {rc.LOAD: [rc.LOAD_CALL], LOAD_BLOCKS: [APPLY_CALLER]}


def test_the_open_limit_is_over_the_heaviest_preset_stock_can_hold():
    """LOAD_BLOCKS against the most a set of models declaring 7500 in all can cost here: any 32 (16 blocks of More Blocks with a
    second model each), kinds and slots not looked at, with every DSP step's addition and NAM on preset ID 555."""
    stock = table(reader(stock_e0()), stock_e0())
    want = rc.loads()
    names = {int(r['preset_id']): r['name'] for r in csv.DictReader(open(rc.COSTS, newline=''))}
    added = {pid: 100 if n.startswith('HD2_Dist') else 40 if 'FXLoop' in n or 'Return' in n or 'NoiseGate' in n else 0
             for pid, n in names.items()}           # at the most: Distortion Mix, the FX Loop gate's two readers, Input Sidechain
    best = {}
    for pid, declared in stock.items():
        cost = (2275 if pid == 555 else want[pid][1] if pid in want else declared) + added.get(pid, 0)
        best[declared] = max(best.get(declared, 0), cost)
    import patch_bass                           # saved by a build without real costs it declares less than it counts here
    low = patch_bass.declared({})
    best[low] = max(best.get(low, 0), patch_bass.declared({rc.FLAG: '1'}))
    room = rc.STOCK_LIMIT - rc.STOCK_BASE
    most = [0] * (room + 1)
    for _ in range(32):
        most = [max([most[w]] + [most[w - c] + cost for c, cost in best.items() if c <= w]) for w in range(room + 1)]
    assert most[room] <= rc.LOAD_BLOCKS
    assert rc.load_limit(rc.BASE) == rc.BASE + rc.LOAD_BLOCKS < 0x10000
