"""Real costs: the DSP budget counts what each model takes of the DSP on a unit, not what the stock table declares. HX_REAL_COSTS
for build.py; HX Stomp only; never on the web page.

The M4 admits a block while the preset's total, a fixed part plus each block's Static Model Table cost, stays within a limit
(docs/research/m4/dsp-cost.md): stock 1500 + costs <= 9000, in hundredths of a per cent. Measured on a unit, the empty preset
takes 18 to 20% by the build and its settings (EMPTY below) and many models more or less than they declare, so a preset the stock sum admits at 90% runs anywhere from 80% to
past 100% (docs/research/features/real-costs.md). Here each measured model's cost becomes the heavier of its measures (tools/model_costs.csv,
rule(); only while its row still holds the stock
cost the measure names, so a model another step put on a stock preset ID keeps its own; the DSP steps that add to a row run
after this one, on what it leaves), the fixed part base() and the limit LIMIT.

A preset the stock sum admits may count over LIMIT here, so LIMIT holds for what the player adds and not for a preset that loads
(src/m4/real_costs.s): that one is let in up to load_limit()."""
import csv
import os
import struct

import patch_amp as pa
from features import Input

FLAG = 'HX_REAL_COSTS'
WEB = False
STOMP_ONLY = True
ORDER = 10                          # before dsp_meter, which shows the budget

# The fixed part, what a preset takes beside its blocks, in hundredths of a per cent: BASE = EMPTY + SPREAD (+ FIXED).
# To measure it again on a unit (docs/research/features/real-costs.md, "Measuring the fixed part again"): run the build, load a
# preset with no block and I/O Number on, read the load (editor command 0x36, key 2, while key 6 counts) and put it in EMPTY, or build with
# HX_REAL_EMPTY=<hundredths> to try a number without editing this file. A lower fixed part is room for blocks: 100 is 1%.
# EMPTY, on HXtra + HXpad 1.6 on an HX Stomp (2027-01-01, command 0x36, whole per cents), a preset with no block: 19 with I/O
# Number Off (I/O Meters Off or Home alike), 20 with I/O Number Live or Max 10s. It is a setting a person turns on at any time
# and the unit refuses a block only as it is added, so the heavier reading is counted. 1800 was read on a build without the I/O
# meters, which every build of this fork has (fork/run_build.py).
EMPTY = 2000                        # the empty preset's real load, the I/O meters in the build and I/O Number on
SPREAD = 100                        # how far full presets read over EMPTY + their blocks' measures (the note: 0.2 under to 1.7 over)
# What a feature adds to every preset's load, whatever its settings and blocks: feature -> hundredths. Added to EMPTY when the
# build has the feature. The I/O meters run in every block once built: with I/O Number Off they take the peaks and three cheap
# wrappers, counted under 0.3%, so 0 until measured: the empty preset's load (command 0x36) with HX_IO_METER=1 less without it
# goes here. HX_REAL_EMPTY, measured on the very build, takes the place of EMPTY and of these. EMPTY holds this fork's meters
# already: a difference measured for them comes off EMPTY as it goes here. It was not measured with and without the feature.
FIXED = {'io_meter': 0}
BASE, LIMIT = EMPTY + SPREAD, 9500  # the fixed part with no FIXED feature, and the most a preset's real load may be
EMPTY_VAR = 'HX_REAL_EMPTY'
INPUTS = (Input(EMPTY_VAR),)
EMPTY_RANGE = (1000, 3000)          # a number outside it is a slip of the hand, not a measure
STOCK_BASE, STOCK_LIMIT = 1500, 9000
LIMIT_AT = 0x28e01e88               # the limit check (DSP, total): movw r0, #9000; cmp r1, r0; 1 when at most
LIMIT_CHECK = bytes.fromhex('42f22830 8142 8cbf 0020 0120 7047')        # all of it: src/m4/real_costs.s takes its place
# The most the blocks of a preset may count while it loads. Stock lets a preset's blocks declare STOCK_LIMIT - STOCK_BASE = 7500.
# The heaviest 7500 there is, whatever the blocks' kinds, counts 18109 here: 32 models (More Blocks' 16 blocks, each with a second
# model), the DSP steps' additions and NAM A2 Lite in Xenomorph Fuzz Mono's place with them (tests/test_real_costs.py works it
# out again). So a preset any stock check let in passes, and a total over this came from no check.
LOAD_BLOCKS = 18500
MODULE = 'src/m4/real_costs.s'
LOAD_CALL, LOAD = 0x28e0251e, 0x28e0e5d0        # the load of a preset's blocks: its one call, under the block model's lock
CLEAR_CALL, CLEAR = 0x28e02310, 0x28e0b4ec      # the clear of every block, under the same lock
BASE_AT = (0x28dfa330, 0x28dfa334)  # movw r3, #1500 and addw r3, r3, #1500 in the preset total
TRUST = 0.7                         # a model measured at rest under this share of its stock cost has no trusted rest measure:
                                    # its load may follow its input (the poly pitch models, the 12 string)
LOADS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model_loads.csv')    # the rest measures, as taken
COSTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model_costs.csv')    # both measures and each model's cost


movw = pa._encode_thumb_movw        # (rd, imm16)


def addw(rd, rn, imm):
    assert imm < 0x1000
    return struct.pack('<HH', 0xf200 | (imm >> 11 & 1) << 10 | rn, (imm >> 8 & 7) << 12 | rd << 8 | imm & 0xff)


def rule(stock, mine, theirs, ends=()):
    """A model's cost from its stock cost and its measures (None: none), in hundredths of a per cent, or None for the stock
    cost. mine: the load at rest, trusted from TRUST of the stock cost up; theirs: the heaviest second over five signals at the
    default settings (Issue 464); ends: the load with every knob at its minimum and at its maximum. A model with a trusted
    rest measure costs the heavier of the two measures, any other the heavier of its stock cost and theirs; where the knob ends
    were measured, the cost is then raised to the heavier one."""
    trusted = mine is not None and mine >= TRUST * stock
    if theirs is None:
        cost = mine if trusted else stock
    else:
        cost = max(mine, theirs) if trusted else max(stock, theirs)
    cost = max(cost, *ends) if ends else cost
    return None if cost == stock else cost


def costs():
    """tools/model_costs.csv's rows: (preset ID, stock cost, mine, theirs, knob ends, cost), a blank as None."""
    num = lambda v: int(v) if v else None
    with open(COSTS, newline='') as f:
        return [(int(r['preset_id']), int(r['declared']), num(r['mine']), num(r['theirs']),
                 tuple(int(r[k]) for k in ('knobs_min', 'knobs_max') if r[k]), num(r['cost'])) for r in csv.DictReader(f)]


def loads():
    """{preset_id: (stock cost, cost)} in hundredths of a per cent, for the models that cost other than their stock cost."""
    return {pid: (stock, cost) for pid, stock, _, _, _, cost in costs() if cost is not None}


def base(on=(), empty=None):
    """The fixed part of a build with the features on (names): EMPTY and their FIXED additions, or empty (HX_REAL_EMPTY), the
    empty preset's load measured on that build; and SPREAD."""
    if empty is None:
        empty = EMPTY + sum(n for f, n in FIXED.items() if f in on)
    return empty + SPREAD


def budget(on=(), empty=None):
    """Per cent of the DSP a preset's blocks may use, for the DSP meter's total."""
    return (LIMIT - base(on, empty)) // 100


def measured_empty(raw):
    """HX_REAL_EMPTY's value: None when unset, else the hundredths."""
    if not raw:
        return None
    if not raw.isdigit() or not EMPTY_RANGE[0] <= int(raw) <= EMPTY_RANGE[1]:
        raise SystemExit(f'real_costs: {EMPTY_VAR} is the empty preset\'s load in hundredths of a per cent, '
                         f'{EMPTY_RANGE[0]}..{EMPTY_RANGE[1]} (1800 is 18%), not {raw!r}')
    return int(raw)


def load_limit(fixed):
    """The most a preset may count as it loads, in a build with this fixed part."""
    return fixed + LOAD_BLOCKS


def of(p):
    """(the fixed part, the blocks' budget in per cent) of the build p: by its features and real costs' own input."""
    on, empty = set(p.values), measured_empty(p.values['real_costs'].get(EMPTY_VAR))
    return base(on, empty), budget(on, empty)


def priced(rows, want):
    """rows [(preset ID, cost now)] of the Static Model Table and want (loads()) -> ({row index: new cost}, [(preset ID, why)]
    of the measures left out). A measure is applied only to the model it was taken on: the row's cost must be the stock cost
    the measure names. Another model on a stock preset ID (NAM A2 Lite takes 555, Xenomorph Fuzz Mono's) keeps its own cost."""
    new, left, seen = {}, [], set()
    for k, (pid, cost) in enumerate(rows):
        if pid not in want:
            continue
        seen.add(pid)
        stock, load = want[pid]
        if cost == stock:
            new[k] = load
        else:
            left.append((pid, f'costs {cost}, not the stock {stock} its measure of {load} was taken against'))
    left += [(pid, 'is not in the Static Model Table') for pid in sorted(set(want) - seen)]
    return new, left


def apply(p):
    fixed, _ = of(p)
    p.expect(LIMIT_AT, LIMIT_CHECK, 'the DSP limit check')
    m = p.module(MODULE, inc={'real_costs.inc': '@ real_costs.inc - generated by tools/features/real_costs.py\n'
                                                f'.equ LIMIT, {LIMIT}\n.equ LOAD_LIMIT, {load_limit(fixed)}\n'})
    p.own_entry(LIMIT_AT, LIMIT_CHECK[:4], 'the DSP limit', m['rc_fits'])
    p.chain_bl(LOAD_CALL, LOAD, before=m['rc_loading'], after=m['rc_opened'])
    p.chain_bl(CLEAR_CALL, CLEAR, after=m['rc_opened'])
    p.expect(BASE_AT[0], movw(3, STOCK_BASE), "the preset total's fixed part")
    p.put(BASE_AT[0], movw(3, fixed), "the preset total's fixed part")
    p.expect(BASE_AT[1], addw(3, 3, STOCK_BASE), "the preset total's fixed part, added")
    p.put(BASE_AT[1], addw(3, 3, fixed), "the preset total's fixed part, added")
    A = pa.e0_device(p.segs)
    table = struct.unpack('<I', p.read(A.TAB1_BASE_PTRS[0], 4))[0]
    _, count = pa._decode_thumb_movw(p.read(A.TAB1_CNT_INSN, 4))
    rows = [struct.unpack('<IHHI', p.read(table + 12 * k, 12)) for k in range(count)]
    new, left = priced([(pid, cost) for _, pid, _, cost in rows], loads())
    for k, cost in new.items():
        p.put(table + 12 * k + 8, struct.pack('<I', cost), f'model {rows[k][1]}\'s DSP cost')
    print(f'[+] real costs: fixed part {fixed}, limit {LIMIT}, {len(new)} models at their measured cost; a preset may count {load_limit(fixed)} as it loads')
    for pid, why in left:
        print(f'[=] real costs: model {pid} {why}: left as it is')
