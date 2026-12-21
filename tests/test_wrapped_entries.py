"""What a wrapper of a stock DSP primitive's process code may leave unsaved, from the stock file (src/sharc/io_meter.asm,
fx_gate.asm, gate_sidechain.asm save nothing before they know a call is theirs, and no data register at all):

- The loop that runs a graph's members, 0x8cb37..0x8cb45, keeps nothing in a data register, I4, I5 or M4 across a member's
  call: it loads I3, I15, I0, I8, I1, I2 and R0 for each member, inside one save (0x8c6f9) and restore (0x8c74b) of the
  registers its C caller wants back.
- The stock process code handed on to reads no data register, I4, I5 or M4 before it loads it, on any path: each primitive runs
  in ssim with different junk in all of them, and what it writes is the same."""
import struct

import pytest

import ssim
import visa_dis
from firmware import stock

pytestmark = pytest.mark.firmware

I0, I1, I2, I4, I5, I8, M4, B2 = 0x10, 0x11, 0x12, 0x14, 0x15, 0x18, 0x24, 0x42
FREE = tuple(range(16)) + (I4, I5, M4)                  # R0..R15, I4, I5, M4
CTX, IN, OUT, PMST = 0x6100, 0x6200, 0x6300, 0x6400     # the instance's state, its input and output buffers, its PM state
JUNK = (0, 0xFFFFFFFF, 0x3F800000, 0x80000001, 0x7FC00000, 5)


def f2u(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


@pytest.fixture(scope='module')
def image():
    import l6ia
    e = l6ia.parse(stock())[2]
    return visa_dis.parse_entry2(stock()[e['payload_off']:e['payload_off'] + e['payload_len']])


def run(image, entry, junk, state, setup=lambda s: None):
    """The stock process code at entry with the instance's state words `state` and junk in every register of FREE ->
    (the DM words it changed, the PM words it changed)."""
    s = ssim.Sim()
    s.pm.update(image.pm)
    s.dm.update(image.dm)
    for k, r in enumerate(FREE):
        s.u[r] = junk[k % len(junk)] if isinstance(junk, tuple) else junk
    for k, v in enumerate(state):
        s.dm[CTX + k] = v
    for k in range(40):
        s.dm[IN + k] = f2u(0.01 * (k - 7))
    s.u[I0], s.u[I1], s.u[I2], s.u[I8] = CTX, IN, OUT, PMST
    setup(s)
    dm0, pm0 = dict(s.dm), dict(s.pm)
    s.call(entry, limit=5000)
    return {a: v for a, v in s.dm.items() if dm0.get(a) != v}, {a: v for a, v in s.pm.items() if pm0.get(a) != v}


def same_whatever_they_hold(image, entry, state, setup=lambda s: None):
    runs = [run(image, entry, junk, state, setup) for junk in JUNK + (JUNK,)]
    assert all(r == runs[0] for r in runs)
    return runs[0]


def text(image, lo, hi):
    return [i.text + ';' for i in visa_dis.disasm_pm(image.pm, lo, hi)]


def test_the_member_loop_keeps_nothing_in_a_data_register_i4_i5_or_m4(image):
    """0x8cb37..0x8cb45: a hardware loop over the call list at I7. After each call it loads R0, I3, I15, I0 and I8 again, and I1
    and I2 in the call's delay slots."""
    assert text(image, 0x8cb37, 0x8cb46) == [
        'R1 = DM(I7,1);', 'I3 = R1;', 'B15 = DM(3,I3);', 'B0 = DM(4,I3);', 'B8 = DM(5,I3);',
        'LCNTR = R0, DO 0x8cb44 UNTIL LCE;', 'CALL (M15,I15) (DB);', 'B1 = DM(6,I3);', 'B2 = DM(7,I3);',
        'R0 = DM(I7,1);', 'I3 = R0;', 'B15 = DM(3,I3);', 'B0 = DM(4,I3);', 'B8 = DM(5,I3);', 'RTS (LR);']


def test_its_caller_saves_and_restores_around_the_whole_run(image):
    """0x8cb20: the C callee-saved registers go to the stack (0x8c6f9) before the loop and come back (0x8c74b) after it, I5, L4
    and L5 among them; R0, R1, R2, R4, R8, R12, I4 and M4 are a C function's scratch."""
    run_fn = text(image, 0x8cb20, 0x8cb37)
    assert run_fn[0] == 'CALL 0x8c6f9;' and 'CALL 0x8cb37 (DB);' in run_fn and 'CALL 0x8c74b (DB);' in run_fn
    assert run_fn.index('CALL 0x8cb37 (DB);') < run_fn.index('CALL 0x8c74b (DB);')
    saved = ' '.join(text(image, 0x8c6f9, 0x8c74b))
    for reg in ('R3', 'R5', 'R6', 'R7', 'R9', 'R10', 'R11', 'R13', 'R14', 'R15'):
        assert f'DM(I7,M7) = {reg};' in saved
    for reg in ('I5', 'L4', 'L5'):
        assert f'PM(I12,M15) = {reg};' in saved
    for reg in ('R0', 'R1', 'R2', 'R4', 'R8', 'R12', 'I4', 'M4'):
        assert f'= {reg};' not in saved.replace('DM(I7,M7) = R0;', ''), reg     # R0 only as the MR registers' way out


def test_stock_members_put_l4_and_l5_back(image):
    """A stock process code that uses I4 and I5 as rings (0x8dc54, L4 = L5 = 0x30) ends by zeroing both in its return's delay
    slots: members leave L4 and L5 at 0, and so do the wrappers."""
    body = text(image, 0x8dc54, 0x8dc7f)
    assert 'L4 = 0x30;' in body and body[-3:] == ['RTS (DB, LR);', 'L4 = L1;', 'L5 = L1;'] and body[-4] == 'L1 = 0;'


@pytest.mark.parametrize('ch', [5, 4, 0, 7, 8, 0xFFFFFFFF])
def test_usb_outs_writer_reads_no_register_it_did_not_load(image, ch):
    """0x2aac, process 0x8ce11: R5, R6, R4, R2 and R0 at 0x8ce11..0x8ce15; a channel outside 0..7 returns at 0x8ce17 or 0x8ce19."""
    def setup(s):
        s.dm[0xc5b45] = 0x7000
    wrote, _ = same_whatever_they_hold(image, 0x8ce11, [ch], setup)
    assert sorted(wrote) == ([0x7000 + ch + 8 * k for k in range(16)] if ch < 8 else [])


@pytest.mark.parametrize('period', [1000, 1])
def test_the_meter_reads_no_register_it_did_not_load(image, period):
    """0x2390, process 0x8da6a: R2 and R3 at 0x8da6b and 0x8da6c, R1 at 0x8da6e, R4 at 0x8da77 (its XOR with itself)."""
    def report(s):                      # 0x8cbb8, which it calls every `period` blocks with what it measured
        seen.append(s.u[:5])
        s.pc = s.pcstk.pop()
        return True

    def setup(s):
        s.hle[0x8cbb8] = report
    seen = []
    dm, pm = same_whatever_they_hold(image, 0x8da6a, [period], setup)
    assert (dm or pm) and (len(seen) == len(JUNK) + 1) == (period == 1) and seen[1:] == seen[:-1], 'it kept a peak; the reports agree'


@pytest.mark.parametrize('entry, count, base, bus', [(0x8d872, 0xc73d5, 0xe45ba, 4), (0x8d872, 0xc73d5, 0xe45ba, 0),
                                                     (0x8d872, 0xc73d5, 0xe45ba, 9), (0x8d88a, 0xc73d6, 0xe467a, 2),
                                                     (0x8d88a, 0xc73d6, 0xe467a, 1), (0x8d88a, 0xc73d6, 0xe467a, 9)])
def test_the_bus_readers_read_no_register_they_did_not_load(image, entry, count, base, bus):
    """0x2618 (process 0x8d872) and 0x261a (0x8d88a): R0 and R1 in their first two instructions; a bus at or past the count
    (DM 0xc73d5, 0xc73d6) returns at the fourth."""
    n = 16 if entry == 0x8d872 else 32

    def setup(s):
        s.dm[count] = 8
        s.u[B2] = OUT                   # the loop's B2 = DM(7,I3): the reader makes it a ring of its own length
        for k in range(8 * n):
            s.dm[base + k] = f2u(0.001 * (k + 1))
    wrote, _ = same_whatever_they_hold(image, entry, [bus], setup)
    if bus < 8:
        assert [wrote[OUT + k] for k in range(n)] == [f2u(0.001 * (n * bus + k + 1)) for k in range(n)], 'the bus, read out'
    else:
        assert not wrote


def test_the_gate_core_reads_no_register_it_did_not_load(image):
    """0x2720, process 0x8e8f2: M1, L1, L2, R4, R15, R14 and on; it writes all sixteen data registers and saves none."""
    def setup(s):
        s.u[0x31] = s.u[0x32] = 0       # L1, L2
    state = [f2u(0.02), f2u(0.999), 1000, 0]
    wrote, _ = same_whatever_they_hold(image, 0x8e8f2, state, setup)
    assert all(OUT + k in wrote for k in range(16))
    body = ' '.join(text(image, 0x8e8f2, 0x8e910))
    for r in range(16):
        assert any(f'{t}{r} = ' in body for t in 'RF'), f'R{r}'
