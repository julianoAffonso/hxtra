"""Real costs: the DSP budget counts what each model takes of the DSP on a unit, not what the stock table declares. HX_REAL_COSTS
for build.py; HX Stomp only; never on the web page.

The M4 admits a block while the preset's total, a fixed part plus each block's Static Model Table cost, stays within a limit
(docs/research/m4/dsp-cost.md): stock 1500 + costs <= 9000, in hundredths of a per cent. Measured on a unit, the empty preset
takes 18% (19% of what a full preset takes is not its blocks) and many models more or less than they declare, so a preset the stock sum admits at 90% runs anywhere from 80% to
past 100% (docs/research/features/real-costs.md). Here each measured model's cost becomes its measured load (tools/model_loads.csv,
added as the difference to its stock cost, so other features' additions to a row stay), the fixed part BASE and the limit LIMIT."""
import csv
import os
import struct

FLAG = 'HX_REAL_COSTS'
WEB = False
STOMP_ONLY = True
ORDER = 10                          # before dsp_meter, which shows the budget

BASE, LIMIT = 1900, 9500            # what a preset takes beside its blocks (see the note), and the most its real load may be
STOCK_BASE, STOCK_LIMIT = 1500, 9000
LIMIT_AT = 0x28e01e88               # movw r0, #9000 in the limit check (cmp r1, r0; 1 when at most)
BASE_AT = (0x28dfa330, 0x28dfa334)  # movw r3, #1500 and addw r3, r3, #1500 in the preset total
TRUST = 0.7                         # a model measured at rest under this share of its stock cost keeps the stock cost: its load
                                    # may follow its input (the poly pitch models, the 12 string)
LOADS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'model_loads.csv')


def movw(rd, imm):
    return struct.pack('<HH', 0xf240 | (imm >> 11 & 1) << 10 | imm >> 12, (imm >> 8 & 7) << 12 | rd << 8 | imm & 0xff)


def addw(rd, rn, imm):
    assert imm < 0x1000
    return struct.pack('<HH', 0xf200 | (imm >> 11 & 1) << 10 | rn, (imm >> 8 & 7) << 12 | rd << 8 | imm & 0xff)


def loads():
    """{preset_id: (stock cost, measured load)} in hundredths of a per cent, for the models whose measure is trusted."""
    out = {}
    with open(LOADS, newline='') as f:
        for r in csv.DictReader(f):
            stock, load = int(r['declared']), int(r['measured'])
            if load >= TRUST * stock:
                out[int(r['preset_id'])] = (stock, load)
    return out


def budget():
    """Per cent of the DSP a preset's blocks may use, for the DSP meter's total."""
    return (LIMIT - BASE) // 100


def apply(p):
    import patch_amp as pa
    p.expect(LIMIT_AT, movw(0, STOCK_LIMIT), 'the DSP limit')
    p.put(LIMIT_AT, movw(0, LIMIT), 'the DSP limit')
    p.expect(BASE_AT[0], movw(3, STOCK_BASE), "the preset total's fixed part")
    p.put(BASE_AT[0], movw(3, BASE), "the preset total's fixed part")
    p.expect(BASE_AT[1], addw(3, 3, STOCK_BASE), "the preset total's fixed part, added")
    p.put(BASE_AT[1], addw(3, 3, BASE), "the preset total's fixed part, added")
    A = pa.e0_device(p.segs)
    base = struct.unpack('<I', p.read(A.TAB1_BASE_PTRS[0], 4))[0]
    _, count = pa._decode_thumb_movw(p.read(A.TAB1_CNT_INSN, 4))
    want, done = loads(), 0
    for k in range(count):
        row = base + 12 * k
        _, pid, _, cost = struct.unpack('<IHHI', p.read(row, 12))
        if pid in want:
            stock, load = want[pid]
            p.put(row + 8, struct.pack('<I', cost + load - stock), f'model {pid}\'s DSP cost')
            done += 1
    assert done == len(want), f'real_costs: {len(want) - done} measured models are not in the Static Model Table'
