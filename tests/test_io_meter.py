"""I/O Meters: tools/features/io_meter.py's setting, scale, colours and places, and src/sharc/io_meter.asm in ssim with stand-ins for
what it hands on to. USB out's writer with channel 5 arms the Input block's two meters, whose 16 samples each go into the input
peak; the stereo bus reader on the Main bus (2) puts its 32 output words into the output peak and counts a block; every 64 blocks
both send buffers get word 220 the input peak, 221 the output peak (|x| as float bits), 222 the three words' XOR, then 219 the tag
over a window count. tests/test_io_meter_m4.py runs the M4 side."""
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
TX_BASE, TX_STRIDE = 0xc4cc5, 0xc4cc7
BUF, STRIDE = 0x7000, 0x400         # the two send buffers: BUF and BUF + STRIDE
MAGIC = 0xFACEF00D
BUS = [0.01 * k for k in range(32)]
BUS[20] = -0.6                      # the loudest output word is a negative one
X_L = [0.5 * ((-1) ** k) * (k + 1) / 16 for k in range(16)]
X_L[3] = -0.75
X_R = [0.25 * (k % 4) for k in range(16)]
SAVED = (0, 1, 2, 3, 4, 0x10, 0x11, 0x12, 0x14)          # R0..R4, I0, I1, I2, I4


def f2u(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def u2f(u):
    return struct.unpack('<f', struct.pack('<I', u))[0]


def counter(addr, k, body=''):
    return f"""
.section pm {addr:#x}
    R9 = DM({HITS + k:#x});
    R9 = R9 + 1;
    DM({HITS + k:#x}) = R9;{body}
    RTS;
"""


def build():
    src = pi.dsp_asm(0xe7a00, 0xe5000, {pi.USB_OUT: NEXT_A, pi.METER: NEXT_M, pi.BUS: BUS_RD})
    fill = ''.join(f'\n    R10 = DM({OUT + 0x100 + k:#x});\n    DM({k}, I2) = R10;' for k in range(32))
    src += counter(NEXT_A, 0) + counter(NEXT_M, 1) + counter(BUS_RD, 2, fill)
    secs, syms = sasm.assemble(src, 'io_meter_test')
    s = ssim.Sim()
    s.load(secs)
    for k in range(16):
        s.wr(IN_L + k, f2u(X_L[k]))
        s.wr(IN_R + k, f2u(X_R[k]))
    set_bus(s, BUS)
    s.wr(TX_BASE, BUF)
    s.wr(TX_STRIDE, STRIDE)
    for b in (BUF, BUF + STRIDE):
        s.wr(b, MAGIC)
    return s, syms


def set_bus(s, values):
    """What the stand-in bus reader leaves at I2 on its next calls."""
    for k, v in enumerate(values):
        s.wr(OUT + 0x100 + k, f2u(v))


@pytest.fixture
def dsp():
    return build()


def call(s, syms, entry, i0=None, i1=None, i2=None):
    """One instance as the graph calls it; checks that the registers it uses come back."""
    for r, v in ((0x10, i0), (0x11, i1), (0x12, i2)):
        if v is not None:
            s.u[r] = v
    for r in SAVED:
        if r not in (0x10, 0x11, 0x12):
            s.u[r] = 0x200 + r
    kept = {r: s.u[r] for r in SAVED}
    s.call(syms[entry])
    assert {r: s.u[r] for r in SAVED} == kept, 'registers come back'


def usb_out(s, syms, ch):
    s.wr(CTX + ch, ch)
    call(s, syms, 'ENTRY_2AAC', i0=CTX + ch, i1=0x6400)


def meters(s, syms):
    call(s, syms, 'ENTRY_2390', i0=CTX + 20, i1=IN_L)
    call(s, syms, 'ENTRY_2390', i0=CTX + 21, i1=IN_R)


def bus(s, syms, idx):
    s.wr(CTX + 30 + idx, idx)
    call(s, syms, 'ENTRY_261A', i0=CTX + 30 + idx, i2=OUT)


def block(s, syms):
    """One audio block: the I/O composite's USB out with channel 5, the Input block's meters, then the Main bus."""
    usb_out(s, syms, 5)
    meters(s, syms)
    bus(s, syms, 1)
    bus(s, syms, 2)


def sent(s, at=BUF):
    return [s.rd(at + w) for w in pi.WORDS]


def window(seq, pin, pout):
    w219, w220, w221 = 0x4E000000 | seq, f2u(pin), f2u(pout)
    return [w219, w220, w221, w219 ^ w220 ^ w221]


def peak(xs):
    return max(abs(u2f(f2u(x))) for x in xs)


def test_a_window_is_sent_after_64_blocks(dsp):
    s, syms = dsp
    for _ in range(63):
        block(s, syms)
    assert sent(s) == [0] * 4 and sent(s, BUF + STRIDE) == [0] * 4, 'nothing before the window ends'
    block(s, syms)
    want = window(1, peak(X_L + X_R), 0.6)
    assert sent(s) == want and sent(s, BUF + STRIDE) == want, 'both send buffers'
    assert s.rd(BUF) == MAGIC, 'the marker stays'


def test_the_peaks_cover_the_whole_window_and_start_again(dsp):
    s, syms = dsp
    for k in range(64):
        if k == 30:
            s.wr(IN_R + 7, f2u(-0.9))
            set_bus(s, [0.0] * 31 + [0.95])
        block(s, syms)
        if k == 30:
            s.wr(IN_R + 7, f2u(X_R[7]))
            set_bus(s, BUS)
    assert sent(s) == window(1, 0.9, 0.95)
    for _ in range(64):
        block(s, syms)
    assert sent(s) == window(2, peak(X_L + X_R), 0.6), 'the next window starts from silence'


def test_only_the_armed_meters_count(dsp):
    """The meters of other blocks (any not right after channel 5) and a third meter after the two are left out."""
    s, syms = dsp
    loud = 0x6500
    for k in range(16):
        s.wr(loud + k, f2u(0.99))
    for _ in range(64):
        call(s, syms, 'ENTRY_2390', i0=CTX + 22, i1=loud)              # unarmed
        usb_out(s, syms, 4)
        call(s, syms, 'ENTRY_2390', i0=CTX + 22, i1=loud)              # another channel arms nothing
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
    for _ in range(64):
        usb_out(s, syms, 5)
        bus(s, syms, 2)
        call(s, syms, 'ENTRY_2390', i0=CTX + 22, i1=loud)
    assert sent(s)[1] == 0


def test_the_phones_bus_neither_counts_nor_ends_a_window(dsp):
    s, syms = dsp
    set_bus(s, [0.99] * 32)
    for _ in range(64):
        usb_out(s, syms, 5)
        meters(s, syms)
        bus(s, syms, 1)
    assert sent(s) == [0] * 4
    set_bus(s, BUS)
    for _ in range(64):
        bus(s, syms, 2)
    assert sent(s)[2] == f2u(0.6)


def test_a_buffer_without_the_marker_is_left_alone(dsp):
    s, syms = dsp
    s.wr(BUF + STRIDE, 0x12345678)
    for _ in range(64):
        block(s, syms)
    assert sent(s) == window(1, peak(X_L + X_R), 0.6)
    assert sent(s, BUF + STRIDE) == [0] * 4


def test_every_call_is_handed_on(dsp):
    s, syms = dsp
    for _ in range(64):
        block(s, syms)
    assert [s.rd(HITS + k) for k in range(3)] == [64, 128, 128]


def test_the_count_wraps_under_the_tag(dsp):
    s, syms = dsp
    s.wr(syms['IO_SEQ'], 0x4EFFFFFF)
    for _ in range(64):
        block(s, syms)
    assert sent(s)[0] == 0x4E000000
    for _ in range(64):
        block(s, syms)
    assert sent(s)[0] == 0x4E000001


def test_the_m4_check_holds_on_swapped_halfwords(dsp):
    """The M4 reads each word with its halfwords swapped; the XOR of the four is 0 either way."""
    s, syms = dsp
    for _ in range(64):
        block(s, syms)
    rot = [((w << 16) | (w >> 16)) & 0xffffffff for w in sent(s)]
    assert rot[0] ^ rot[1] ^ rot[2] ^ rot[3] == 0


def test_words_and_tag_agree_with_the_m4_side():
    src = open(pi.ASM).read()
    assert re.search(r'\.equ TAG,\s*0x4E000000', src) and io.TAG == pi.TAG == 0x4E
    assert pi.WORDS == range(io.WORD, io.WORD + 4)
    for w in (219, 220, 221, 222):
        assert f'DM({w}, I4)' in src


def test_frame_words_are_not_the_gr_meters():
    """GR sends words 200, 216..218 and 250..253 (docs/research/m4/dsp-link.md)."""
    assert not set(pi.WORDS) & {200, 216, 217, 218, 250, 251, 252, 253}
    dsp_link = open(os.path.join(os.path.dirname(pi.ASM), '..', '..', 'docs', 'research', 'm4', 'dsp-link.md')).read()
    assert '219' in dsp_link and 'I/O meters' in dsp_link


def test_size_and_cost():
    assert pi.dsp_size() == (15, 115)
    assert block3.cost(io.FLAG) == 3 * 58 + 3 * 5 == 189


# The setting and the M4 side's constants

def test_setting_and_its_id():
    (s,) = io.SETTINGS
    assert (s.key, s.values, s.default) == ('show', (b'Off', b'Home', b'Edit', b'Both'), 0)
    assert setting_ids.by_name()['io_meter.show'] == 0xfd
    fields = {who: (cid, bit, bits) for _, cid, bit, bits, who, _ in setting_ids.VIRTUAL}
    assert fields['io_meter.show'] == (113, 16, 2)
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


def test_the_meters_keep_clear_of_the_gr_readouts_and_each_other():
    """GR's dB readouts take x 2..41 and 280..319 (src/m4/gr.s)."""
    spans = [(x, x + 15 * io.PITCH + io.SEG_W - 1) for x in io.X]
    assert spans == [(43, 153), (166, 276)]
    assert spans[0][0] > 41 and spans[1][1] < 280 and spans[0][1] < spans[1][0]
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
    new = pi.patch_dsp(before, **quiet)
    dm, pm = pi.dsp_place()
    _, syms = sasm.assemble(pi.dsp_asm(dm, pm, {rid: rows[rid][5] for rid in rows}), 'x')
    for rid, _, _, entry in pi.WRAPS:
        assert pi.registry_row(_e2(new), rid)[1] == rows[rid][:5] + [syms[entry]] + rows[rid][6:]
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
    assert_virtual(new, io, io.SETTINGS[0])


@pytest.mark.firmware
def test_the_setting_follows_the_exp_display_in_displays():
    import patch_menu as pm
    from firmware import built
    from test_hxtra import page_table
    ids = setting_ids.by_name()
    read, on = built({'HX_TAP_COLOR': '1', 'HX_PRESET_COLOR': '1', 'HX_EXP_DISPLAY': '1', io.FLAG: '1'})
    assert 'io_meter' in on
    want = (25, ids['tap_color.color'], pm.EMPTY_SLOT, ids['preset_color.color'], ids['preset_color.this'], ids['exp_display.left'],
            ids['exp_display.right'], ids['io_meter.show'], pm.EMPTY_SLOT)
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
