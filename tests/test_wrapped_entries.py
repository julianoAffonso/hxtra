"""The stock process code our DSP wrappers hand on to, run from the stock file in ssim: the data registers a wrapper uses before
it saves anything are the ones that code loads before it reads them, on every path through it, so a call that is not the
wrapper's own costs a test and a jump (src/sharc/io_meter.asm, fx_gate.asm, gate_sidechain.asm). Each primitive runs with
different junk in those registers: what it writes and every register it leaves are the same."""
import struct

import pytest

import ssim
import visa_dis
from firmware import stock

pytestmark = pytest.mark.firmware

I0, I1, I2, I8, B2 = 0x10, 0x11, 0x12, 0x18, 0x42
CTX, IN, OUT, PMST = 0x6100, 0x6200, 0x6300, 0x6400     # the instance's state, its input and output buffers, its PM state
JUNK = ((0, 0, 0, 0, 0, 0), (0xFFFFFFFF,) * 6, (5, 0x3F800000, 0x80000001, 2, 0x7FFFFFFF, 0xC0000000))


def f2u(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


@pytest.fixture(scope='module')
def image():
    import l6ia
    e = l6ia.parse(stock())[2]
    return visa_dis.parse_entry2(stock()[e['payload_off']:e['payload_off'] + e['payload_len']])


def run(image, entry, free, junk, state, setup=lambda s: None):
    """The stock process code at entry with the instance's state words `state` and the registers `free` holding junk ->
    (the DM words it changed, the PM words it changed, the data registers it left)."""
    s = ssim.Sim()
    s.pm.update(image.pm)
    s.dm.update(image.dm)
    for k in range(16):
        s.u[k] = 0x5000 + k
    for r, v in zip(free, junk):
        s.u[r] = v
    for k, v in enumerate(state):
        s.dm[CTX + k] = v
    for k in range(40):
        s.dm[IN + k] = f2u(0.01 * (k - 7))
    s.u[I0], s.u[I1], s.u[I2], s.u[I8] = CTX, IN, OUT, PMST
    setup(s)
    dm0, pm0 = dict(s.dm), dict(s.pm)
    s.call(entry, limit=5000)
    return ({a: v for a, v in s.dm.items() if dm0.get(a) != v}, {a: v for a, v in s.pm.items() if pm0.get(a) != v}, s.u[:16])


def same_whatever_they_hold(image, entry, free, state, setup=lambda s: None):
    runs = [run(image, entry, free, junk, state, setup) for junk in JUNK]
    assert runs[0] == runs[1] == runs[2]
    return runs[0]


@pytest.mark.parametrize('ch', [5, 4, 0, 7, 8, 0xFFFFFFFF])
def test_usb_outs_writer_loads_r0_r2_r4_r5_r6_first(image, ch):
    """0x2aac, process 0x8ce11: R5, R6, R4, R2 and R0 at 0x8ce11..0x8ce15; a channel outside 0..7 returns at 0x8ce17 or 0x8ce19."""
    def setup(s):
        s.dm[0xc5b45] = 0x7000
    wrote, _, _ = same_whatever_they_hold(image, 0x8ce11, (0, 2, 4, 5, 6), [ch], setup)
    assert sorted(wrote) == ([0x7000 + ch + 8 * k for k in range(16)] if ch < 8 else [])


@pytest.mark.parametrize('period', [1000, 1])
def test_the_meter_loads_r1_to_r4_first(image, period):
    """0x2390, process 0x8da6a: R2 and R3 at 0x8da6b and 0x8da6c, R1 at 0x8da6e, R4 at 0x8da77 (its XOR with itself)."""
    def report(s):                      # 0x8cbb8, which it calls every `period` blocks with what it measured
        seen.append(s.u[:5])
        s.pc = s.pcstk.pop()
        return True

    def setup(s):
        s.hle[0x8cbb8] = report
    seen = []
    dm, pm, _ = same_whatever_they_hold(image, 0x8da6a, (1, 2, 3, 4), [period], setup)
    assert (dm or pm) and (len(seen) == 3) == (period == 1) and seen[1:] == seen[:-1], 'it kept a peak; the reports agree'


@pytest.mark.parametrize('entry, count, base, bus', [(0x8d872, 0xc73d5, 0xe45ba, 4), (0x8d872, 0xc73d5, 0xe45ba, 0),
                                                     (0x8d872, 0xc73d5, 0xe45ba, 9), (0x8d88a, 0xc73d6, 0xe467a, 2),
                                                     (0x8d88a, 0xc73d6, 0xe467a, 1), (0x8d88a, 0xc73d6, 0xe467a, 9)])
def test_the_bus_readers_load_r0_and_r1_first(image, entry, count, base, bus):
    """0x2618 (process 0x8d872) and 0x261a (0x8d88a): R0 and R1 in their first two instructions; a bus at or past the count
    (DM 0xc73d5, 0xc73d6) returns at the fourth, with R0 and R1 loaded all the same."""
    n = 16 if entry == 0x8d872 else 32

    def setup(s):
        s.dm[count] = 8
        s.u[B2] = OUT                   # the graph's buffer: the reader makes it a ring of its own length
        for k in range(8 * n):
            s.dm[base + k] = f2u(0.001 * (k + 1))
    wrote, _, regs = same_whatever_they_hold(image, entry, (0, 1), [bus], setup)
    if bus < 8:
        assert [wrote[OUT + k] for k in range(n)] == [f2u(0.001 * (n * bus + k + 1)) for k in range(n)], 'the bus, read out'
    else:
        assert not wrote
    assert regs[0] == (0 if bus < 8 else bus), 'R0 as the reader leaves it: nothing the caller handed in'
