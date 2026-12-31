"""I/O Meters: tools/features/io_meter.py's setting, scale, colours and places, and src/sharc/io_meter.asm in ssim with stand-ins for
what it hands on to. USB out's writer with channel 5 arms the Input block's two meters, whose 16 samples each go into the input
peak; the stereo bus reader on the Main bus (2) puts its 32 output words into the output peak and counts a block. Each channel's
samples also go through the K filter (ITU-R BS.1770: a shelf, then a high-pass), whose squares add up over the window. Every 75
blocks both send buffers get word 220 the input peak, 221 the output peak (|x| as float bits), 223 output's and 224 input's sums
(L + R), 222 the five words' XOR, then 219 the tag over a window count. tests/test_io_meter_m4.py runs the M4 side."""
import math
import os
import re
import struct

import pytest

import block3
import features
import patch_iometer as pi
import sasm
import setting_ids
import ssim
from features import gr, io_meter as io

NEXT_A, NEXT_M, BUS_RD = 0x90100, 0x90200, 0x90300       # stand-ins: what 0x2aac / 0x2390 / 0x261a hand on to
HITS = 0x6f00                       # the stand-ins count their calls at HITS + 0 (0x2aac), + 1 (0x2390), + 2 (the bus reader)
CTX, IN_L, IN_R, OUT = 0x6100, 0x6200, 0x6220, 0x6300
IN_B = 0x6240                       # path B's Input block: L then R, 0.9 then -0.95, louder than path A's
TX_BASE, TX_STRIDE = 0xc4cc5, 0xc4cc7
BUF, STRIDE = 0x7000, 0x400         # the two send buffers: BUF and BUF + STRIDE
MAGIC = 0xFACEF00D
BUS = [0.01 * k for k in range(32)]
BUS[20] = -0.6                      # the loudest output word is a negative one
X_L = [0.5 * ((-1) ** k) * (k + 1) / 16 for k in range(16)]
X_L[3] = -0.75
X_R = [0.25 * (k % 4) for k in range(16)]
# What a wrapper owes (tests/test_wrapped_entries.py, on the stock code): the stock code it hands on to gets the I0, I1 and I2 the
# call came with, L4, L5 and MODE1 are left as they came, and no data register, I4 or I5 need come back: the loop that runs
# the members keeps none across a call, and the stock code loads each before it reads it. The stand-ins load the ones the stock
# code loads first, as it does.
LOADS = {'ENTRY_2AAC': (0, 2, 4, 5, 6), 'ENTRY_2390': (1, 2, 3, 4), 'ENTRY_261A': (0, 1)}
GOT = 0x6f20                        # where a stand-in notes the I0, I1 and I2 it was entered with
L4, L5 = 0x34, 0x35
WIN = 75                            # blocks a window


def f2u(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def u2f(u):
    return struct.unpack('<f', struct.pack('<I', u))[0]


def counter(addr, k, loads, body=''):
    """A stand-in for the stock code: it counts its calls, and loads the registers the stock code loads."""
    return f"""
.section pm {addr:#x}
    R15 = DM({HITS + k:#x});
    R15 = R15 + 1;
    DM({HITS + k:#x}) = R15;
    DM({GOT:#x}) = I0;
    DM({GOT + 1:#x}) = I1;
    DM({GOT + 2:#x}) = I2;{body}""" + ''.join(f'\n    R{r} = {0x700 + r:#x};' for r in loads) + """
    RTS;
"""


class Watch(ssim.Sim):
    """Every write logged with MODE1 as it was, and every read or write under 0x100 (IOP registers)."""

    def __init__(self):
        super().__init__()
        self.log, self.low = [], []

    def rd(self, a):
        if a < 0x100:
            self.low.append(a)
        return super().rd(a)

    def wr(self, a, v):
        if a < 0x100:
            self.low.append(a)
        self.log.append((a, v, self.u[ssim.U_MODE1]))
        super().wr(a, v)


IRPTEN = 0x1000                     # MODE1: interrupts on


NEXT_CTRL = 0x90400                 # a stand-in for the Level gain's control function before ours: it notes the value it got
CTRL_GOT, CTRL_VALUE = 0x6f10, 0x5000


def build(number=False):
    """(sim, symbols). number: I/O Number as if it had been on since before the first window (the K filter runs)."""
    src = pi.dsp_asm(0xe7a00, 0xe5000, {pi.USB_OUT: NEXT_A, pi.METER: NEXT_M, pi.BUS: BUS_RD}, NEXT_CTRL)
    ret = '    I12 = DM(M7, I6);\n    JUMP (M14, I12) (DB);\n    NOP;\n    RFRAME;'
    assert src.count(ret) == 1
    src = src.replace(ret, '    RTS;')     # the C return needs the caller's frame
    src += f"""
.section pm {NEXT_CTRL:#x}
    I4 = R8;
    R0 = DM(0, I4);
    DM({CTRL_GOT:#x}) = R0;
    R0 = 0x777;
    RTS;
"""
    fill = ''.join(f'\n    R15 = DM({OUT + 0x100 + k:#x});\n    DM({k}, I2) = R15;' for k in range(32))
    src += (counter(NEXT_A, 0, LOADS['ENTRY_2AAC']) + counter(NEXT_M, 1, LOADS['ENTRY_2390'])
            + counter(BUS_RD, 2, LOADS['ENTRY_261A'], fill))
    secs, syms = sasm.assemble(src, 'io_meter_test')
    s = Watch()
    s.u[ssim.U_MODE1] = IRPTEN
    s.load(secs)
    for k in range(16):
        s.wr(IN_L + k, f2u(X_L[k]))
        s.wr(IN_R + k, f2u(X_R[k]))
        s.wr(IN_B + k, f2u(0.9))
        s.wr(IN_B + 16 + k, f2u(-0.95))
    set_bus(s, BUS)
    s.wr(TX_BASE, BUF)
    s.wr(TX_STRIDE, STRIDE)
    for b in (BUF, BUF + STRIDE):
        s.wr(b, MAGIC)
        s.wr(b + 1, 0x12340000 | 10)    # word 1: a payload of 10 words, from word 2
    if number:
        s.wr(syms['IO_WANT'], 1)
    s.log.clear()
    return s, syms


def ctrl(s, syms, value, pid=1):
    """The Level gain's control function as the framework calls it (pid R4, a pointer to the value R8) -> what it returned in
    R0, and the value the function before ours got (None: it was not called)."""
    s.wr(CTRL_VALUE, f2u(value))
    s.wr(CTRL_GOT, 0xdead)
    s.u[4], s.u[8], s.u[12], s.u[3] = pid, CTRL_VALUE, 0x6000, 0x1234
    s.call(syms['CTRL_80'])
    assert s.u[3] == 0x1234 and s.rd(CTRL_VALUE) == f2u(value)
    return s.u[0], None if s.rd(CTRL_GOT) == 0xdead else u2f(s.rd(CTRL_GOT))


def number(s, syms, on, trim=0.0):
    """I/O Number's wish as the M4 sends it: the code word, then the plain trim."""
    assert ctrl(s, syms, trim + 1000 * (io.KW_K + on)) == (0, None), 'the code word stops at ours'
    assert ctrl(s, syms, trim) == (0x777, pytest.approx(trim)), 'the trim goes on'


def set_bus(s, values):
    """What the stand-in bus reader leaves at I2 on its next calls."""
    for k, v in enumerate(values):
        s.wr(OUT + 0x100 + k, f2u(v))


@pytest.fixture
def dsp():
    return build()


@pytest.fixture
def dsp_on():
    return build(number=True)


def call(s, syms, entry, i0=None, i1=None, i2=None):
    """One instance as the graph calls it -> the instructions it took. The stock code (here its stand-in) is entered with the
    call's I0, I1 and I2; L4, L5 and MODE1 come back."""
    for r, v in ((0x10, i0), (0x11, i1), (0x12, i2)):
        if v is not None:
            s.u[r] = v
    for r in range(15):
        s.u[r] = 0x200 + r
    s.u[L4] = s.u[L5] = 0
    want = [s.u[r] for r in (0x10, 0x11, 0x12)]
    mode1 = s.u[ssim.U_MODE1]
    n = s.call(syms[entry])
    assert [s.rd(GOT + k) for k in range(3)] == want, 'the stock code gets the I0, I1 and I2 of the call'
    assert (s.u[L4], s.u[L5], s.u[ssim.U_MODE1]) == (0, 0, mode1)
    return n


def usb_out(s, syms, ch):
    s.wr(CTX + ch, ch)
    return call(s, syms, 'ENTRY_2AAC', i0=CTX + ch, i1=0x6400)


def meters(s, syms):
    call(s, syms, 'ENTRY_2390', i0=CTX + 20, i1=IN_L)
    call(s, syms, 'ENTRY_2390', i0=CTX + 21, i1=IN_R)


def bus(s, syms, idx):
    s.wr(CTX + 30 + idx, idx)
    return call(s, syms, 'ENTRY_261A', i0=CTX + 30 + idx, i2=OUT)


def path_b(s, syms):
    """Path B's Input composite, which runs before path A's: its USB out channel 5 and its meters, on a loud input of its own."""
    usb_out(s, syms, 5)
    call(s, syms, 'ENTRY_2390', i0=CTX + 23, i1=IN_B)
    call(s, syms, 'ENTRY_2390', i0=CTX + 24, i1=IN_B + 16)


def block(s, syms):
    """One audio block: path B's Input composite, path A's (USB out channel 5, its meters), then the phones' and Main buses."""
    path_b(s, syms)
    usb_out(s, syms, 5)
    meters(s, syms)
    bus(s, syms, 1)
    bus(s, syms, 2)


def sent(s, at=BUF):
    """Words 219..221: tag and count, the peaks; checks 222 is the XOR of the other five."""
    w = [s.rd(at + k) for k in pi.WORDS]
    assert w[3] == w[0] ^ w[1] ^ w[2] ^ w[4] ^ w[5]
    return w[:3]


def sums(s, at=BUF):
    """(input, output) K-weighted sums of the window sent."""
    return u2f(s.rd(at + 224)), u2f(s.rd(at + 223))


def window(seq, pin, pout):
    return [0x4E000000 | seq, f2u(pin), f2u(pout)]


def k_filter(xs, state=None):
    """BS.1770's K filter as its two biquads in double precision -> (squares' sum over b0 squared, state)."""
    b0, b1, b2, a1, a2 = io.SHELF
    c1, c2 = io.RLB
    x1, x2, y1, y2, z1, z2 = state or (0.0,) * 6
    total = 0.0
    for x in xs:
        y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        z = y - 2 * y1 + y2 - c1 * z1 - c2 * z2
        x1, x2, y1, y2, z1, z2 = x, x1, y, y1, z, z1
        total += z * z
    return total / b0 ** 2, (x1, x2, y1, y2, z1, z2)


def peak(xs):
    return max(abs(u2f(f2u(x))) for x in xs)


@pytest.mark.parametrize('bits', [0x7FC00000, 0xFFFFFFFF, 0x7F800000, 0xFF800000])
@pytest.mark.parametrize('where, at', [('input', IN_L + 7), ('input', IN_R + 15), ('output', OUT + 0x100 + 2), ('output', OUT + 0x100 + 31)])
def test_a_sample_that_is_not_finite_does_not_stay_in_the_k_filter(where, at, bits):
    """One NaN or infinity: its window's sum is lost, and the windows after it measure as if it had never come."""
    def run(bad):
        s, syms = build(number=True)
        got = []
        for w in range(4):
            for k in range(WIN):
                if bad and w == 1 and k == 30:
                    good = s.rd(at)
                    s.wr(at, bits)
                    block(s, syms)
                    s.wr(at, good)
                else:
                    block(s, syms)
            got.append(sums(s)[where == 'output'])
        return got
    clean, got = run(False), run(True)
    assert got[0] == clean[0]
    assert math.isfinite(got[2]) and got[2] == pytest.approx(clean[2], rel=0.02)
    assert got[3] == pytest.approx(clean[3], rel=0.002)


def test_a_window_is_sent_after_75_blocks(dsp):
    s, syms = dsp
    for _ in range(WIN - 1):
        block(s, syms)
    assert sent(s) == [0] * 3 and sent(s, BUF + STRIDE) == [0] * 3, 'nothing before the window ends'
    block(s, syms)
    want = window(1, peak(X_L + X_R), 0.6)
    assert sent(s) == want and sent(s, BUF + STRIDE) == want, 'both send buffers'
    assert s.rd(BUF) == MAGIC, 'the marker stays'


def test_the_peaks_cover_the_whole_window_and_start_again(dsp):
    s, syms = dsp
    for k in range(WIN):
        if k == 30:
            s.wr(IN_R + 7, f2u(-0.9))
            set_bus(s, [0.0] * 31 + [0.95])
        block(s, syms)
        if k == 30:
            s.wr(IN_R + 7, f2u(X_R[7]))
            set_bus(s, BUS)
    assert sent(s) == window(1, 0.9, 0.95)
    for _ in range(WIN):
        block(s, syms)
    assert sent(s) == window(2, peak(X_L + X_R), 0.6), 'the next window starts from silence'


def test_only_the_armed_meters_count(dsp):
    """The meters of other blocks (any not right after channel 5) and a third meter after the two are left out."""
    s, syms = dsp
    loud = 0x6500
    for k in range(16):
        s.wr(loud + k, f2u(0.99))
    for _ in range(WIN):
        call(s, syms, 'ENTRY_2390', i0=CTX + 22, i1=loud)              # unarmed
        usb_out(s, syms, 4)
        call(s, syms, 'ENTRY_2390', i0=CTX + 22, i1=loud)              # another channel arms nothing
        path_b(s, syms)                                                 # path B's Input block: left out
        usb_out(s, syms, 5)
        meters(s, syms)
        call(s, syms, 'ENTRY_2390', i0=CTX + 22, i1=loud)              # a third
        bus(s, syms, 2)
    assert sent(s)[1] == f2u(peak(X_L + X_R))


def test_an_arm_no_meter_took_ends_at_the_main_bus(dsp):
    s, syms = dsp
    loud = 0x6500
    for k in range(16):
        s.wr(loud + k, f2u(0.99))
    for _ in range(WIN):
        path_b(s, syms)
        usb_out(s, syms, 5)
        bus(s, syms, 2)
        call(s, syms, 'ENTRY_2390', i0=CTX + 22, i1=loud)
    assert sent(s)[1] == 0


def test_the_phones_bus_neither_counts_nor_ends_a_window(dsp):
    s, syms = dsp
    set_bus(s, [0.99] * 32)
    for _ in range(WIN):
        path_b(s, syms)
        usb_out(s, syms, 5)
        meters(s, syms)
        bus(s, syms, 1)
    assert sent(s) == [0] * 3
    set_bus(s, BUS)
    for _ in range(WIN):
        bus(s, syms, 2)
    assert sent(s)[2] == f2u(0.6)


def test_a_buffer_without_the_marker_is_left_alone(dsp):
    s, syms = dsp
    s.wr(BUF + STRIDE, 0x12345678)
    for _ in range(WIN):
        block(s, syms)
    assert sent(s) == window(1, peak(X_L + X_R), 0.6)
    assert sent(s, BUF + STRIDE) == [0] * 3


def test_a_frame_whose_message_reaches_the_words_keeps_it(dsp):
    """Word 1's low half is the payload's length, from word 2: one of 218 words takes word 219, one of 217 stops short."""
    s, syms = dsp
    for k in pi.WORDS:
        s.wr(BUF + k, 0x5150 + k)
    s.wr(BUF + 1, 0x12340000 | 218)
    s.wr(BUF + STRIDE + 1, 0x12340000 | 217)
    for _ in range(WIN):
        block(s, syms)
    assert [s.rd(BUF + k) for k in pi.WORDS] == [0x5150 + k for k in pi.WORDS], 'the message stays whole'
    assert sent(s, BUF + STRIDE) == window(1, peak(X_L + X_R), 0.6)
    for _ in range(WIN):
        block(s, syms)
    assert sent(s, BUF + STRIDE) == window(2, peak(X_L + X_R), 0.6), 'the window was counted and started again all the same'


def test_the_frames_are_checked_and_written_with_interrupts_off(dsp):
    """The link's interrupt refills a frame: none may land between a frame's checks and its six words. MODE1 comes back."""
    s, syms = dsp
    for _ in range(WIN):
        block(s, syms)
    frames = [(a, m) for a, _, m in s.log if BUF <= a < BUF + 2 * STRIDE]
    assert len(frames) == 12 and all(not m & IRPTEN for _, m in frames)
    assert s.u[ssim.U_MODE1] == IRPTEN
    assert all(m & IRPTEN for a, _, m in s.log if not BUF <= a < BUF + 2 * STRIDE), 'and only there'


def test_no_link_yet_nothing_is_read_or_written_at_address_0(dsp):
    """DM(TX_BASE) is 0 until the link is set up, and address 0 is an IOP register: the window ends without a send."""
    s, syms = dsp
    s.wr(TX_BASE, 0)
    for _ in range(WIN):
        block(s, syms)
    assert not s.low and sent(s) == [0] * 3
    assert s.rd(syms['IO_N']) == 0 and s.rd(syms['IO_IN']) == 0, 'the window starts again'
    s.wr(TX_BASE, BUF)
    for _ in range(WIN):
        block(s, syms)
    assert sent(s) == window(2, peak(X_L + X_R), 0.6)


def test_every_call_is_handed_on(dsp):
    s, syms = dsp
    for _ in range(WIN):
        block(s, syms)
    assert [s.rd(HITS + k) for k in range(3)] == [2 * WIN, 4 * WIN, 2 * WIN]


def test_the_count_wraps_under_the_tag(dsp):
    s, syms = dsp
    s.wr(syms['IO_SEQ'], 0x4EFFFFFF)
    for _ in range(WIN):
        block(s, syms)
    assert sent(s)[0] == 0x4E000000
    for _ in range(WIN):
        block(s, syms)
    assert sent(s)[0] == 0x4E000001


def test_the_m4_check_holds_on_swapped_halfwords(dsp):
    """The M4 reads each word with its halfwords swapped; the XOR of the six is 0 either way."""
    s, syms = dsp
    for _ in range(WIN):
        block(s, syms)
    rot = [((s.rd(BUF + w) << 16) | (s.rd(BUF + w) >> 16)) & 0xffffffff for w in pi.WORDS]
    assert rot[0] ^ rot[1] ^ rot[2] ^ rot[3] ^ rot[4] ^ rot[5] == 0


def test_words_and_tag_agree_with_the_m4_side():
    src = open(pi.ASM).read()
    assert re.search(r'\.equ TAG,\s*0x4E000000', src) and io.TAG == pi.TAG == 0x4E
    assert pi.WORDS == range(io.WORD, io.WORD + io.WORDS)
    assert re.search(r'\.equ WINDOW,\s*75\b', src) and 16 * io.WINDOW == WIN * 16 * 16
    for w in (219, 220, 221, 222, 223, 224):
        assert f'DM({w}, I4)' in src


def test_frame_words_are_not_the_gr_meters():
    """GR sends words 200, 216..218 and 250..253 (docs/research/m4/dsp-link.md)."""
    assert not set(pi.WORDS) & {200, 216, 217, 218, 250, 251, 252, 253}
    dsp_link = open(os.path.join(os.path.dirname(pi.ASM), '..', '..', 'docs', 'research', 'm4', 'dsp-link.md')).read()
    assert '219' in dsp_link and 'I/O meters' in dsp_link


def test_size_and_cost():
    assert pi.dsp_size() == (27, 188)
    assert block3.cost(io.FLAG) == 3 * 94 + 3 * 9 == 309
    assert block3.ENTRY2[io.FLAG] == 1328


def test_the_data_loads_as_one_zero_fill(dsp):
    """No word of the data section has a boot value, so Entry 2 holds a 12-byte zero fill for it and no 192-byte block of
    literals: the arm reads 0 as unarmed, and word 219's tag goes on at each send."""
    secs, _ = sasm.assemble(pi.dsp_asm(0xe7a00, 0xe5000), 'io_meter.asm')
    data = [w for sec in secs if sec.kind == 'dm' for w in sec.words]
    assert len(data) == 27 and not any(data)
    s, syms = dsp
    assert s.rd(syms['IO_SEQ']) == 0 and s.rd(syms['IO_ARM']) == 0
    for _ in range(WIN):
        block(s, syms)
    assert sent(s)[0] == 0x4E000001 and s.rd(syms['IO_SEQ']) == 0x4E000001


def test_a_call_that_is_not_its_own_costs_a_test_and_a_jump(dsp):
    """Instructions a call, less the stand-in's: USB out on another channel 4 (it runs 8 times a block beside channel 5's 2),
    a meter with nothing armed 3 (every block's meters), the phones' bus 4. Before: 14, 11 and 24."""
    s, syms = dsp
    stand_in = [s.call(a) for a in (NEXT_A, NEXT_M, BUS_RD)]
    for ch in (0, 1, 2, 3, 4, 6, 7):
        assert usb_out(s, syms, ch) - stand_in[0] == 4
    assert call(s, syms, 'ENTRY_2390', i0=CTX + 22, i1=IN_L) - stand_in[1] == 3
    assert bus(s, syms, 1) - stand_in[2] == 4
    assert usb_out(s, syms, 5) - stand_in[0] == 11 and call(s, syms, 'ENTRY_2390', i0=CTX + 23, i1=IN_B) - stand_in[1] == 3, \
        "path B's channel 5, and its meters"
    assert s.rd(syms['IO_IN']) == 0 and s.rd(syms['IO_N']) == 0


def test_the_peaks_take_two_instructions_a_sample(dsp):
    """With no number showing, the meters' own calls: each of path A's two Input meters 46 instructions over the stock meter's
    (16 samples), the Main bus 87 over the stock reader's (32 samples; the one block of 75 that ends a window takes about 80 more,
    1 a block). Each loop's last MAX loads one word past its samples, which is in no peak. Counted in ssim, not measured on a unit."""
    s, syms = dsp
    stand_in = [s.call(a) for a in (NEXT_A, NEXT_M, BUS_RD)]
    for at in (IN_L + 16, IN_R + 16, OUT + 32):
        s.wr(at, f2u(0.999))                                # the word past each buffer
    set_bus(s, BUS)
    path_b(s, syms)
    usb_out(s, syms, 5)
    assert [call(s, syms, 'ENTRY_2390', i0=CTX + 20, i1=IN_L) - stand_in[1],
            call(s, syms, 'ENTRY_2390', i0=CTX + 21, i1=IN_R) - stand_in[1]] == [46, 46]
    assert bus(s, syms, 2) - stand_in[2] == 87
    assert (s.rd(syms['IO_IN']), s.rd(syms['IO_OUT'])) == (f2u(peak(X_L + X_R)), f2u(0.6))


def test_the_arm_is_two_only_after_path_as_channel_5(dsp):
    """IO_ARM: 0 at boot and after the Main bus, -1 after the first channel 5 (path B's), 2 after the second (path A's), down by
    one a meter."""
    s, syms = dsp
    arm = lambda: s.rd(syms['IO_ARM']) - ((s.rd(syms['IO_ARM']) >> 31) << 32)
    seen = [arm()]
    for step in (lambda: usb_out(s, syms, 5), lambda: usb_out(s, syms, 5), lambda: meters(s, syms), lambda: bus(s, syms, 1),
                 lambda: usb_out(s, syms, 5), lambda: usb_out(s, syms, 5), lambda: bus(s, syms, 2)):
        step()
        seen.append(arm())
    assert seen == [0, -1, 2, 0, 0, -1, 2, 0]


# The K-weighted sums

def test_the_sums_are_the_k_filters_squares(dsp_on):
    """Each channel through BS.1770's two biquads as written (in double precision): the DSP's shelf over b0 and the order of its
    operations agree within single precision's reach; the filters carry over from one window to the next."""
    s, syms = dsp_on
    st = {}
    for w in range(2):
        for _ in range(WIN):
            block(s, syms)
        want = []
        for side, chans in (('in', (X_L, X_R)), ('out', (BUS[:16], BUS[16:]))):
            total = 0.0
            for c, xs in enumerate(chans):
                got, st[side, c] = k_filter([u2f(f2u(x)) for x in xs] * WIN, st.get((side, c)))
                total += got
            want.append(total)
        for got, ref in zip(sums(s), want):
            assert got == pytest.approx(ref, rel=2e-3), f'window {w}'


def test_a_full_scale_997_hz_sine_reads_minus_3_lufs(dsp_on):
    """BS.1770's calibration: a 0 dBFS 997 Hz sine on one channel reads -3.01 LKFS; the second window, past the filters' start."""
    s, syms = dsp_on
    set_bus(s, [0.0] * 32)
    for k in range(16):
        s.wr(IN_R + k, 0)
    n = 0
    for _ in range(2 * WIN):
        for k in range(16):
            s.wr(IN_L + k, f2u(math.sin(2 * math.pi * 997 * (n + k) / 48000)))
        n += 16
        block(s, syms)
    sin_, sout = sums(s)
    assert sout == 0
    live_in, live_out = io.loudness(16 * sin_, 16 * sout)
    assert live_in in (-30, -31) and live_out is None


def test_silence_sends_zero_sums(dsp_on):
    s, syms = dsp_on
    set_bus(s, [0.0] * 32)
    for k in range(16):
        s.wr(IN_L + k, 0)
        s.wr(IN_R + k, 0)
    for _ in range(WIN):
        block(s, syms)
    assert sums(s) == (0.0, 0.0)


def test_the_k_constants_are_bs_1770s():
    b0, b1, b2, a1, a2 = io.SHELF
    k = io.kw_constants()
    assert (k['KW_NA1'], k['KW_NA2'], k['KW_NC1'], k['KW_NC2']) == (-a1, -a2, -io.RLB[0], -io.RLB[1])
    assert k['KW_G1'] == pytest.approx(b1 / b0 - a1) and k['KW_G2'] == pytest.approx(b2 / b0 - a2)
    src = pi.dsp_asm(0xe7a00, 0xe5000)
    for name, v in k.items():
        assert f'.equ {name}, {io.f32(v):#x}' in src


def test_the_m4s_loudness_offset():
    """16 windows of 1,200 samples: the mean square over 400 ms, times b0 squared, BS.1770's -0.691 dB."""
    b0 = io.SHELF[0]
    ms = 0.5                                    # a full-scale sine's mean square on one channel
    assert io.loudness(ms * 16 * io.WINDOW / b0 ** 2, 0)[0] == round(10 * (10 * math.log10(ms) - 0.691))
    assert io.loudness(1e-12, 0) == (None, None)


# The K filter runs only while a number shows

def window_blocks(s, syms, n=WIN):
    """n blocks -> the instructions the last one took."""
    for _ in range(n):
        c = s.cycles
        block(s, syms)
    return s.cycles - c


def test_without_a_number_the_k_filter_does_not_run(dsp):
    """The default, and what the bars and a USB editor's peaks need: the peaks alone. The four kw calls and what calling them
    takes are 1,319 of a block's instructions (counted here, not measured on a unit: about 0.9% of a block's 150,000 cycles)."""
    s, syms = dsp
    off = window_blocks(s, syms, WIN - 1)
    assert window_blocks(s, syms, 1) and sent(s) == window(1, peak(X_L + X_R), 0.6) and sums(s) == (0.0, 0.0)
    assert not any(s.rd(syms['IO_K'] + k) for k in range(20)), 'no filter state moved'
    s2, syms2 = build(number=True)
    on = window_blocks(s2, syms2, WIN - 1)
    assert on - off == 1319
    assert sums(s2) == (0.0, 0.0) and window_blocks(s2, syms2, 1) and sums(s2)[0] > 0 and sums(s2)[1] > 0


def test_the_m4s_code_word_turns_the_filter_on_and_off(dsp):
    s, syms = dsp
    window_blocks(s, syms)
    assert sums(s) == (0.0, 0.0)
    number(s, syms, 1, trim=-12.5)
    assert s.rd(syms['IO_WANT']) == 1
    window_blocks(s, syms)
    ref, ref_syms = build(number=True)
    window_blocks(ref, ref_syms)
    assert sums(s) == sums(ref) and sums(s)[0] > 0, 'a whole window from a clean start, as from boot'
    number(s, syms, 0)
    assert s.rd(syms['IO_WANT']) == 0
    window_blocks(s, syms, 2 * WIN)
    assert sums(s) == (0.0, 0.0)


def test_turning_it_on_starts_the_filters_clean(dsp_on):
    """A NaN in a filter's state stays there for good (every later sum is NaN: the number shows nothing until a DSP restart):
    I/O Number off and on again clears every state."""
    s, syms = dsp_on
    window_blocks(s, syms)
    s.wr(syms['IO_K'] + 2, 0x7FC00000)                      # input L's high-pass state
    window_blocks(s, syms, 2 * WIN)
    assert math.isnan(sums(s)[0]) and not math.isnan(sums(s)[1])
    number(s, syms, 0)
    window_blocks(s, syms)
    number(s, syms, 1)
    assert not any(s.rd(syms['IO_K'] + k) for k in range(20)), 'every state and sum'
    window_blocks(s, syms)
    ref, ref_syms = build(number=True)
    window_blocks(ref, ref_syms)
    assert sums(s) == sums(ref), 'as the first filtered window after boot'


def test_the_on_word_again_leaves_a_running_filter_alone(dsp_on):
    """The M4 sends the wish after every send of path A's destination (a preset's load): the state carries on."""
    s, syms = dsp_on
    ref, ref_syms = build(number=True)
    for k in range(3):
        number(s, syms, 1)
        window_blocks(s, syms)
        window_blocks(ref, ref_syms)
        assert sums(s) == sums(ref)


@pytest.mark.parametrize('value', [0.0, -60.0, 18.0, 500.0, 1012.0, 4006.0, 24018.0, 29940.0, 30018.0, 40000.0, 41018.0, 49499.0,
                                   51500.0, 99999.5, 130000.0, 134000.5])
def test_every_other_word_goes_on_as_it_came(dsp, value):
    """A plain trim, USB monitoring's and the Phones block's K 1..30, Auto-Gain's 40 and 41, DI Blend's band."""
    s, syms = dsp
    assert ctrl(s, syms, value) == (0x777, value) and s.rd(syms['IO_WANT']) == 0


def test_other_pids_go_on(dsp):
    s, syms = dsp
    for pid in (0, 2, 3):
        assert ctrl(s, syms, 51000.0, pid) == (0x777, 51000.0) and s.rd(syms['IO_WANT']) == 0


@pytest.mark.parametrize('trim', [-60.0, 0.0, 18.0])
def test_the_word_carries_any_trim(dsp, trim):
    s, syms = dsp
    number(s, syms, 1, trim)
    assert s.rd(syms['IO_WANT']) == 1
    number(s, syms, 0, trim)
    assert s.rd(syms['IO_WANT']) == 0


def test_the_code_words_k_is_free():
    """K 50 and 51: USB monitoring and the Phones block read K 1..24 and 30, Auto-Gain 40 and 41, DI Blend 99999.5 and up."""
    import re
    src = lambda name: open(os.path.join(os.path.dirname(pi.ASM), name)).read()
    assert io.KW_K == 50
    assert re.search(r'\.equ K_OFF, 40\b', src('dist_xover.asm')) and re.search(r'\.equ T34_ZERO, 0x46EA6000', src('usb_monitor.asm'))
    assert re.search(r'\.equ BAND_LO,  0x47C34FC0', src('di_blend.asm'))
    k = io.kw_constants()
    assert (k['KWK_LO'], k['KWK_ON'], k['KWK_HI']) == (49500.0, 50500.0, 51500.0)


# The setting and the M4 side's constants

def test_settings_and_their_ids():
    show, number = io.SETTINGS
    assert (show.key, show.values, show.default) == ('show', (b'Off', b'Home', b'Edit', b'Both'), 0)
    assert (number.key, number.label, number.values, number.default) == ('number', b'Number\nI/O', (b'Off', b'Live', b'Max 10s'), 0)
    assert (setting_ids.by_name()['io_meter.show'], setting_ids.by_name()['io_meter.number']) == (0xfd, 0xfe)
    fields = {who: (cid, bit, bits) for _, cid, bit, bits, who, _ in setting_ids.VIRTUAL}
    assert (fields['io_meter.show'], fields['io_meter.number']) == ((113, 16, 2), (113, 18, 2))
    assert (fields['preset_color.this'], fields['exp_display.right']) == ((113, 4, 4), (113, 12, 4)), 'below it in container 113'


def test_a_displays_setting_of_the_hx_stomp_only():
    assert io.MENU == 'Displays' and io.STOMP_ONLY and not getattr(io, 'XL_PORTED', False)
    assert getattr(io, 'WEB', True) is True, 'in every build: no box on the page'
    order = [features.name(m) for m in features.load()]
    assert order.index('gr') < order.index('exp_display') < order.index('io_meter') < order.index('footswitch_view')


def test_the_scale():
    assert io.DB == tuple(range(-75, 1, 5)) and len(io.DB) == io.SEGMENTS == 16
    t = [io.threshold(d) for d in io.DB]
    assert t == sorted(t) and len(set(t)) == 16
    assert t[-1] == f2u(1.0), 'the top segment is 0 dBFS: a full-scale sample'
    for d, u in zip(io.DB, t):
        assert u2f(u) == pytest.approx(10 ** (d / 20), rel=1e-6)


def test_the_colours():
    assert [io.colour(k) for k in range(16)] == [io.GREEN] * 12 + [io.YELLOW] * 3 + [io.RED]
    assert [io.rgb565(c) for c in (io.GREEN, io.YELLOW, io.RED, io.UNLIT)] == [0x0680, 0x061e, 0x001f, 0x3186]
    assert 0 not in [io.rgb565(io.colour(k)) for k in range(16)] + [io.rgb565(io.UNLIT)], '0 is "not drawn"'


def test_the_meters_keep_clear_of_grs_edge_lights_and_each_other():
    """GR's Left and Right lights take at most max(gr.SIZES) px at each edge (src/m4/gr.s), so the bars stay beside them."""
    spans = [(x, x + 15 * io.PITCH + io.SEG_W - 1) for x in io.X]
    narrow = [(x, x + 15 * io.NARROW[1] + io.NARROW[0] - 1) for x in io.NARROW[2]]
    assert spans == [(43, 153), (166, 276)]
    for a, b in (spans, narrow):
        assert a[0] >= max(gr.SIZES) and b[1] < 320 - max(gr.SIZES) and a[1] < b[0]
    assert io.PITCH > io.SEG_W, 'a gap between segments'


def test_home_rows_sit_between_the_labels_and_the_divider():
    row, h = io.HOME_ROWS
    assert row > 109 and row + h - 1 < 117


def test_edit_rows_sit_over_the_gr_band_and_under_the_second_path():
    row, h = io.EDIT_ROWS
    assert row > gr.middle_rows(max(gr.SIZES))[1] and row + h - 1 < 137


def test_home_gives_way_to_gr_middle_from_mtr_size_l():
    assert io.yield_from() == 15
    row, h = io.HOME_ROWS
    assert gr.middle_rows(15)[0] <= row + h - 1 < gr.middle_rows(10)[0]


def test_decay_is_30_db_a_second():
    assert io.DECAY_Q8 / 256 * 5 * 1000 / io.REQUEST_MS == pytest.approx(30, rel=0.02)


def test_inc_names_gr_words_only_with_the_meter():
    assert '.equ GR_SHOWN, 0x0\n' in io.inc()['io.inc']
    text = io.inc({'data': 0x1000})['io.inc']
    assert f'.equ GR_SHOWN, {0x1000 + gr.SHOWN:#x}\n' in text and f'.equ GR_LAYOUT, {0x1000 + gr.LAYOUT:#x}\n' in text
    assert f'.equ IO_WORD, {4 * 219:#x}\n' in text


# The firmware

def _e2(data):
    e = pi.pa.l6ia.parse(data)[2]
    return data[e['payload_off']: e['payload_off'] + e['payload_len']]


@pytest.mark.firmware
@pytest.mark.parametrize('di', [False, True], ids=['alone', 'after-di-blend'])
def test_the_wrappers_enter_ours_and_hand_on(monkeypatch, di):
    """patch_dsp as build.py runs it, after patch_diblend when DI Blend is on: each of 0x2aac, 0x2390 and 0x261a enters ours,
    which hands on to what the row held; only Entry 2 changes; a second run is refused."""
    import firmware
    import patch_diblend
    for k in [k for k in os.environ if k.startswith('HX_') and not k.endswith('_HXF')]:
        monkeypatch.delenv(k)
    monkeypatch.setenv(pi.FLAG, '1')
    monkeypatch.setenv('HX_NAM_SLOTS', '2')
    quiet = dict(log=lambda *_: None)
    before = firmware.stock()
    if di:
        monkeypatch.setenv(patch_diblend.FLAG, '1')
        before = patch_diblend.patch_dsp(before, **quiet)
    rows = {rid: pi.registry_row(_e2(before), rid)[1] for rid, *_ in pi.WRAPS}
    assert all((rows[rid][5] != stock) == di for rid, _, stock, _ in pi.WRAPS)
    gain = pi.registry_row(_e2(before), pi.GAIN)[1]
    assert (gain[4] != pi.GAIN_CTRL) == di, "the Level gain's control function: stock, or DI Blend's wrapper"
    new = pi.patch_dsp(before, **quiet)
    dm, pm = pi.dsp_place()
    _, syms = sasm.assemble(pi.dsp_asm(dm, pm, {rid: rows[rid][5] for rid in rows}, gain[4]), 'x')
    for rid, _, _, entry in pi.WRAPS:
        assert pi.registry_row(_e2(new), rid)[1] == rows[rid][:5] + [syms[entry]] + rows[rid][6:]
    assert pi.registry_row(_e2(new), pi.GAIN)[1] == gain[:4] + [syms['CTRL_80']] + gain[5:], 'ours outermost, handing on to it'
    old, now = pi.pa.l6ia.parse(before), pi.pa.l6ia.parse(new)
    for k, (a, b) in enumerate(zip(old, now)):
        if k != 2:
            assert before[a['payload_off']: a['payload_off'] + a['payload_len']] == \
                new[b['payload_off']: b['payload_off'] + b['payload_len']], f'entry {k}'
    with pytest.raises(SystemExit, match='already'):
        pi.patch_dsp(new, **quiet)


@pytest.mark.firmware
def test_build_hooks_and_serves_the_setting():
    import patch_menu as pm
    from firmware import assert_virtual, built_e0, reader, stock_e0
    new = built_e0({io.FLAG: '1'})
    read, stock = reader(new), reader(stock_e0())
    for lit in (io.RX_CB_LIT, io.HOME_PAINT_LIT, io.EDIT_PAINT_LIT, io.VIEW_PAINT_LIT):
        assert read(lit, 4) != stock(lit, 4), hex(lit)
    assert stock(io.LED_TICK_CALL, 4) == pm.bl(io.LED_TICK_CALL, io.LED_SLEEP)
    assert read(io.LED_TICK_CALL, 4) != stock(io.LED_TICK_CALL, 4)
    for setting in io.SETTINGS:
        assert_virtual(new, io, setting)


@pytest.mark.firmware
def test_the_settings_follow_the_exp_display_in_displays():
    import patch_menu as pm
    from firmware import built
    from test_hxtra import page_table
    ids = setting_ids.by_name()
    read, on = built({'HX_TAP_COLOR': '1', 'HX_PRESET_COLOR': '1', 'HX_EXP_DISPLAY': '1', io.FLAG: '1'})
    assert 'io_meter' in on
    want = (25, ids['tap_color.color'], pm.EMPTY_SLOT, ids['preset_color.color'], ids['preset_color.this'], ids['exp_display.left'],
            ids['exp_display.right'], ids['io_meter.show'], ids['io_meter.number'])
    for site in pm.SITES:
        assert struct.unpack('<9H', read(page_table(read, 5, site), 18)) == want, site


@pytest.mark.firmware
def test_the_hx_stomp_xl_build_leaves_it_out():
    path = os.environ.get('HX_STOMP_XL_HXF')
    if not path:
        pytest.skip('HX_STOMP_XL_HXF is not set')
    import patch_amp as pa
    import patch_menu as pm
    archive = pa.load_l6ia_from_any(path)[0]
    _, enabled = pm.menu_entries(lambda n: pa.get_entry_swapped(archive, n), features.load(), {io.FLAG: '1'},
                                 setting_ids.by_name(), layout=pm.XL_MENU)
    assert 'io_meter' not in [features.name(f) for f in enabled]


def test_the_number_boxes_sit_beside_the_narrow_bars_and_over_the_divider():
    seg_w, pitch, (x_in, x_out) = io.NARROW
    (w, h), (bx_in, bx_out) = io.NUM_BOX, io.NUM_X
    assert bx_in + w <= x_in and x_out + pitch * (io.SEGMENTS - 1) + seg_w <= bx_out and bx_out + w == 320
    assert x_in + pitch * (io.SEGMENTS - 1) + seg_w <= x_out, 'the two narrow bars keep apart'
    home, edit = io.NUM_ROWS
    assert home > 118, "Home's boxes clear the divider (rows 117..118)"
    row, rh = io.EDIT_ROWS
    assert edit <= row and row + rh <= edit + h, "Edit's boxes span the bars' rows"


def test_edits_number_boxes_keep_off_the_block_title_and_the_second_path():
    """Edit's boxes sit between the selected block's icon and title (to row 114) and path B's blocks (from row 137), so a split
    preset's first and last block keep every row."""
    edit, h = io.NUM_ROWS[1], io.NUM_BOX[1]
    assert edit > io.EDIT_TITLE_TO and edit + h - 1 < io.PATH_B_FROM
    row, rh = io.EDIT_ROWS
    assert row + rh - 1 < io.PATH_B_FROM


def test_homes_number_boxes_clear_grs_middle_band_wherever_the_bars_do():
    """Below Mtr Size L the band (rows middle_rows(t)) stays under the boxes; from L the whole display gives way anyway."""
    home = io.NUM_ROWS[0]
    assert all(gr.middle_rows(t)[1] < home for t in gr.SIZES if t < io.yield_from())


def test_only_path_as_input_block_feeds_the_meters(dsp_on):
    """Path B's Input composite runs first in every block, with its own channel 5 and meters: its loud input reaches neither the
    input peak nor the K filter, whatever it is set to."""
    s, syms = dsp_on
    for _ in range(WIN):
        block(s, syms)
    assert sent(s)[1] == f2u(peak(X_L + X_R)) and sums(s)[0] > 0
    s2, syms2 = build(number=True)
    for _ in range(WIN):                    # the same blocks with path B's Input block on silence
        for k in range(32):
            s2.wr(IN_B + k, 0)
        block(s2, syms2)
    assert sums(s) == sums(s2)


def test_path_bs_meters_take_nothing_before_the_first_main_bus(dsp):
    """No reset has run yet: IO_ARM starts where the Main bus leaves it."""
    s, syms = dsp
    path_b(s, syms)
    assert s.rd(syms['IO_IN']) == 0, "path B's meters take nothing in the very first block too"
