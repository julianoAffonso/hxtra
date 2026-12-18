"""src/m4/io_meter.s in unicorn. The frame handler takes a new window (words 219..222: tag and count, input peak, output peak,
their XOR, each with its halfwords swapped) into a ring; the LED task's 1 ms tick turns the ring into bars every 25 ms, rising at
once, falling 30 dB/s, the peak segment held 1.5 s, dark after 250 ms without a window, and asks for a repaint when what the view
showing would draw differs from what was drawn; the paints read the setting, draw the segments into the framebuffer and put back
what they covered. The tick runs on the LED task's 256 B stack, so it reads no setting and stays shallow."""
import struct

import pytest

import features
import patch_menu as pm
import setting_ids
from features import gr, io_meter as io

MODS = features.load()
IDS = setting_ids.by_name()
MODULE, FRAME = 0x28e60000, 0x28e80000
FB = 0x28d1ce98                     # framebuffer 0: 320 columns of 240 pixels, bottom-up
NODES, GRDATA = 0x28f10000, 0x28f20000
REDRAW = 0x28db8508
LIST_A, LIST_B = 0x281f35b8, 0x281f3d2c
HOME, EDIT_A, EDIT_B, OTHER = 0x2812a05c, 0x28128270, 0x281282f8, 0x28128000
OFF, V_HOME, V_EDIT, BOTH = 0, 1, 2, 3
MS, LASTREQ, SEQ, HEARD, W, R, LVL, PEAK, PEAKT, WANT, MODE, DRAWN, HELD, VIEW = (
    0, 4, 8, 12, 16, 20, 24, 32, 40, 48, 52, 56, io.HELD, 64)
STACK_TOP = 0x28f00000              # tests/m4emu.py's
# The tick's own frames at most (24 B, then meter's 12), the stock REDRAW's 40 B under it: 64 B, so the LED task's worst stays the
# stock LED send's 120 B (docs/research/features/io-meters.md, Stack)
TICK_STACK = 36
_code = {}


def f2u(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def rot16(u):
    return ((u << 16) | (u >> 16)) & 0xffffffff


def bars(peak):
    """The segments a peak lights."""
    return sum(f2u(abs(peak)) >= io.threshold(d) for d in io.DB)


class IO:
    def __init__(self, m4emu, mode=BOTH):
        if 'io' not in _code:
            _code['io'] = m4emu.assemble(io.MODULE, MODS, IDS, inc=io.inc({'data': GRDATA}))
        code, self.sym = _code['io']
        self.m = m4emu.M4(code, MODULE)
        self.mode, self.seq = mode, 0
        self.m.stub(pm.STOMP_MENU.get, self.get_value)
        self.m.stub(REDRAW)
        self.data(MODE, mode)                   # as the last paint read it
        self.background = bytes((0x80 | (k * 7) & 0x7f) if k & 1 else (k * 13) & 0xff for k in range(320 * 240 * 2))
        self.m.write(FB, self.background)       # every pixel's high bit set: none is one of the meters' colours
        self.views(HOME)

    def get_value(self, m):
        assert m.reg('r0') == IDS['io_meter.show']
        m.u32(m.reg('r1') + 4, self.mode)
        m.reg('r0', 0)

    def views(self, a, b=EDIT_B):
        """List A's first active node shows view a, list B's view b; an inactive node and a node without a paint come first."""
        for k, (head, view) in enumerate(((LIST_A, a), (LIST_B, b))):
            n = NODES + 0x100 * k
            self.m.write(n, struct.pack('<6I', 0, 1, 0, 0x99, 0, n + 0x20))              # inactive
            self.m.write(n + 0x20, struct.pack('<6I', 1, 1, 0, view, 0, 0))
            self.m.u32(head, n)

    def data(self, off, value=None):
        return self.m.u32(MODULE + self.sym['io_data'] + off, value)

    def frame(self, pin, pout, seq=None, tag=io.TAG, bad=False):
        self.seq += 1
        w219 = tag << 24 | (self.seq if seq is None else seq)
        w220, w221 = f2u(abs(pin)), f2u(abs(pout))
        words = [rot16(w) for w in (w219, w220, w221, w219 ^ w220 ^ w221 ^ (1 if bad else 0))]
        self.m.write(FRAME, struct.pack('<256I', *([0] * 219 + words + [0] * 33)))
        self.m.reg('r2', 0x2222)
        self.m.reg('r3', 0x3333)
        r0 = self.m.call(MODULE + self.sym['io_frame'], 0x1111, FRAME)
        assert (r0, self.m.reg('r1'), self.m.reg('r2'), self.m.reg('r3')) == (0x1111, FRAME, 0x2222, 0x3333), 'r0..r3 for the stock'

    def tick(self):
        self.m.call(MODULE + self.sym['io_tick'])

    def tick_stack(self):
        """Bytes of stack one tick used, by the words it changed under the stack top."""
        mark = b'\xa5' * 1024
        self.m.write(STACK_TOP - 1024, mark)
        self.tick()
        used = self.m.read(STACK_TOP - 1024, 1024)
        return 1024 - next(k for k in range(0, 1024, 4) if used[k:k + 4] != mark[:4])

    def request(self):
        """Ticks up to the next look at the windows, 25 ms after the last."""
        self.data(MS, self.data(LASTREQ) + io.REQUEST_MS - 1)
        self.tick()

    def redraws(self):
        return [regs[:2] for regs in self.m.calls(REDRAW)]

    def want(self):
        w = self.data(WANT)
        return [(w >> s & 0xff, w >> s + 8 & 0xff) for s in (0, 16)]

    def paint(self, view):
        if view == V_HOME:
            self.m.call(MODULE + self.sym['io_home'], FB)
        elif view == V_EDIT:
            self.m.call(MODULE + self.sym['io_edit_top'], FB)
        else:
            self.m.call(MODULE + self.sym['io_edit_params'], FB, view)

    def px(self, x, y):
        return struct.unpack('<H', self.m.read(FB + 2 * (240 * x + y), 2))[0]

    def screen(self):
        return self.m.read(FB, 320 * 240 * 2)


def drawn(background, view, state):
    """The screen io_meter.s draws over background: state [(bar, held), (bar, held)] or None for nothing."""
    out = bytearray(background)
    if state is None:
        return bytes(out)
    row, h = io.HOME_ROWS if view == V_HOME else io.EDIT_ROWS
    for x0, (bar, held) in zip(io.X, state):
        for k in range(io.SEGMENTS):
            c = io.rgb565(io.colour(k)) if k < bar or k + 1 == held else io.rgb565(io.UNLIT)
            for x in range(x0 + io.PITCH * k, x0 + io.PITCH * k + io.SEG_W):
                for y in range(row, row + h):
                    struct.pack_into('<H', out, 2 * (240 * x + y), c)
    return bytes(out)


@pytest.fixture
def u(m4emu):
    return IO(m4emu)


# The frame handler

def test_a_new_window_goes_into_the_ring(u):
    u.frame(0.5, 0.25)
    ring = MODULE + u.sym['ring']
    assert u.data(W) == 1 and (u.m.u32(ring), u.m.u32(ring + 4)) == (f2u(0.5), f2u(0.25))
    assert u.data(SEQ) == io.TAG << 24 | 1


@pytest.mark.parametrize('kw', [dict(bad=True), dict(tag=0x6B), dict(tag=0)], ids=['xor', 'gr-tag', 'no-tag'])
def test_other_words_are_left(u, kw):
    u.frame(0.5, 0.25, **kw)
    assert u.data(W) == 0


def test_a_repeated_window_is_taken_once(u):
    u.frame(0.5, 0.25, seq=7)
    u.frame(0.5, 0.25, seq=7)
    assert u.data(W) == 1
    u.frame(0.5, 0.25, seq=8)
    assert u.data(W) == 2


def test_the_frame_notes_when_it_came(u):
    u.data(MS, 1234)
    u.frame(0.5, 0.25)
    assert u.data(HEARD) == 1234


# The tick: bars, decay, hold, the dark

def test_the_tick_looks_every_25_ms(u):
    u.frame(0.5, 0.25)
    for _ in range(io.REQUEST_MS - 1):
        u.tick()
    assert u.data(R) == 0
    u.tick()
    assert u.data(R) == 1


def test_the_tick_reads_no_setting_and_stays_shallow(u):
    u.mode = OFF
    deepest = 0
    for k in range(80):
        u.frame(1.0 if k % 8 == 0 else 0.01, 0.5)
        u.data(MS, u.data(LASTREQ) + io.REQUEST_MS - 1)
        deepest = max(deepest, u.tick_stack())
        if k % 3 == 0:
            u.data(DRAWN, 0)                    # asks for a repaint again, so the deepest branch runs
    assert u.m.calls(pm.STOMP_MENU.get) == [], 'the setting is read by the paint, on the UI task'
    assert u.data(MODE) == BOTH, 'the tick keeps what the last paint read'
    assert u.redraws(), 'the repaint branch ran'
    assert deepest <= TICK_STACK


def test_the_paint_reads_the_setting(u):
    u.mode = V_EDIT
    u.paint(V_HOME)
    assert [r[0] for r in u.m.calls(pm.STOMP_MENU.get)] == [IDS['io_meter.show']] and u.data(MODE) == V_EDIT
    assert u.screen() == u.background, 'Home is not where they show'


@pytest.mark.parametrize('pin, pout', [(10 ** (-19.5 / 20), 1.0), (0.0, 10 ** (-74 / 20)), (1e-6, 0.3)])
def test_bars_are_the_segments_the_peaks_reach(u, pin, pout):
    u.frame(pin, pout)
    u.request()
    assert u.want() == [(bars(pin), bars(pin)), (bars(pout), bars(pout))]
    assert (bars(10 ** (-19.5 / 20)), bars(1.0), bars(10 ** (-74 / 20))) == (12, 16, 1)


def test_the_loudest_window_since_the_last_look(u):
    u.frame(0.1, 0.9)
    u.frame(0.9, 0.1)
    u.frame(0.2, 0.2)
    u.request()
    assert u.want() == [(bars(0.9), bars(0.9))] * 2


def test_bars_fall_at_30_db_a_second_and_the_peak_holds(u):
    u.frame(10 ** (-19.5 / 20), 0.0)
    u.request()
    for n in range(1, 61):
        u.frame(0.0, 0.0)
        u.request()
        lvl = max(0, 12 * 256 - io.DECAY_Q8 * n)
        bar = (lvl + 255) // 256
        held = 12 if io.REQUEST_MS * n < io.HOLD_MS else bar
        assert u.want()[0] == (bar, held), n


def test_a_louder_window_lifts_the_bar_at_once(u):
    u.frame(10 ** (-40 / 20), 0.0)
    u.request()
    u.frame(10 ** (-10 / 20), 0.0)
    u.request()
    assert u.want()[0] == (bars(10 ** (-10 / 20)),) * 2


def test_no_window_for_250_ms_darkens_the_meters(u):
    u.frame(0.5, 0.5)
    u.request()
    for n in range(1, io.STALE_MS // io.REQUEST_MS - 1):      # the window came 25 ms before the first look
        u.request()
        assert u.want()[0][0] > 0, n
    u.request()
    assert u.want() == [(0, 0), (0, 0)]


# The repaint

def test_a_change_asks_for_a_repaint_and_the_paint_answers_it(u):
    u.frame(0.5, 0.5)
    u.request()
    assert u.redraws() == [(0, 1)]
    u.paint(V_HOME)
    u.frame(0.5, 0.5)
    u.request()
    assert u.redraws() == [(0, 1)], 'drawn as it is: no repaint'


def test_no_repaint_while_footswitch_view_holds(u):
    u.data(HELD, 1)
    u.frame(0.5, 0.5)
    u.request()
    assert u.redraws() == []
    u.paint(V_HOME)
    assert u.data(HELD) == 0, 'the Home paint lets go'


@pytest.mark.parametrize('mode, a, want', [(OFF, HOME, False), (V_EDIT, HOME, False), (V_HOME, HOME, True), (V_HOME, EDIT_A, False),
                                           (V_EDIT, EDIT_A, True), (BOTH, OTHER, False)])
def test_a_repaint_only_where_the_setting_shows_them(m4emu, mode, a, want):
    u = IO(m4emu, mode)
    u.views(a)
    u.frame(0.5, 0.5)
    u.request()
    assert u.redraws() == ([(0, 1)] if want else [])


def test_turning_them_off_takes_them_away_at_the_next_paint(u):
    """Only Global Settings changes the setting, and the way back to Home repaints it."""
    u.frame(0.5, 0.5)
    u.request()
    u.paint(V_HOME)
    u.mode = OFF
    u.paint(V_HOME)
    assert u.screen() == u.background
    u.frame(0.25, 0.25)
    u.request()
    assert u.redraws() == [(0, 1)], 'nothing to draw: no repaint'


# The paint

def test_home_draws_both_meters_between_the_labels_and_the_divider(u):
    u.frame(10 ** (-19.5 / 20), 1.0)
    u.request()
    u.paint(V_HOME)
    assert u.screen() == drawn(u.background, V_HOME, [(12, 12), (16, 16)])
    assert u.px(io.X[0], io.HOME_ROWS[0]) == io.rgb565(io.GREEN) and u.px(io.X[1] + 15 * io.PITCH, 111) == io.rgb565(io.RED)


def test_the_held_segment_shows_above_the_bar(u):
    u.frame(10 ** (-19.5 / 20), 0.0)
    u.request()
    for _ in range(20):
        u.frame(0.0, 0.0)
        u.request()
    bar, held = u.want()[0]
    assert held == 12 and bar < 12
    u.paint(V_HOME)
    assert u.screen() == drawn(u.background, V_HOME, [(bar, 12), (0, 0)])
    assert u.px(io.X[0] + 11 * io.PITCH, io.HOME_ROWS[0]) == io.rgb565(io.GREEN)
    assert u.px(io.X[0] + bar * io.PITCH, io.HOME_ROWS[0]) == io.rgb565(io.UNLIT)


def test_a_falling_bar_and_off_put_back_what_was_there(u):
    for peak in (1.0, 10 ** (-30 / 20)):
        u.frame(peak, peak)
        u.data(PEAK, 0)
        u.data(PEAK + 4, 0)
        u.data(LVL, 0)
        u.data(LVL + 4, 0)
        u.request()
        u.paint(V_HOME)
    assert u.screen() == drawn(u.background, V_HOME, [(10, 10), (10, 10)])
    u.mode = OFF
    u.paint(V_HOME)
    assert u.screen() == u.background


def test_what_a_stock_paint_drew_since_stays_and_is_put_back(u):
    """A pixel the stock paint drew over a segment since: an Off paint keeps it; a paint that draws the segment again saves it, so
    the next Off paint puts it back rather than the older pixel."""
    u.frame(1.0, 1.0)
    u.request()
    u.paint(V_HOME)
    x, y = io.X[0] + 2, io.HOME_ROWS[0] + 1
    at = FB + 2 * (240 * x + y)
    u.m.write(at, struct.pack('<H', 0x8421))
    u.paint(V_HOME)
    assert u.px(x, y) == io.rgb565(io.GREEN)
    u.mode = OFF
    u.paint(V_HOME)
    want = bytearray(u.background)
    want[at - FB: at - FB + 2] = struct.pack('<H', 0x8421)
    assert u.screen() == bytes(want)


def test_an_off_paint_keeps_a_stock_pixel_drawn_over_a_segment(u):
    u.frame(1.0, 1.0)
    u.request()
    u.paint(V_HOME)
    x, y = io.X[1] + 5 * io.PITCH, io.HOME_ROWS[0]
    at = FB + 2 * (240 * x + y)
    u.m.write(at, struct.pack('<H', 0x8001))
    u.mode = OFF
    u.paint(V_HOME)
    want = bytearray(u.background)
    want[at - FB: at - FB + 2] = struct.pack('<H', 0x8001)
    assert u.screen() == bytes(want)


def test_edit_draws_over_the_gr_band(u):
    u.views(EDIT_A)
    u.frame(0.5, 0.05)
    u.request()
    u.paint(V_EDIT)
    want = drawn(u.background, V_EDIT, [(bars(0.5),) * 2, (bars(0.05),) * 2])
    assert u.screen() == want
    u.paint(EDIT_A)
    assert u.screen() == want, 'the bottom half paints it again the same'


def test_edit_params_paints_only_for_the_edit_view(u):
    u.views(EDIT_A)
    u.frame(0.5, 0.5)
    u.request()
    u.paint(OTHER)
    assert u.screen() == u.background


def test_the_top_half_under_another_view_draws_nothing(u):
    u.views(OTHER)
    u.frame(0.5, 0.5)
    u.request()
    u.paint(V_EDIT)
    assert u.screen() == u.background


def test_a_change_of_view_leaves_the_old_views_pixels(u):
    """The stock paints the whole screen on a change of view: Home's meters are gone, and Edit must not put back their pixels."""
    u.frame(0.5, 0.5)
    u.request()
    u.paint(V_HOME)
    fresh = bytes(b ^ 0x01 if k & 1 == 0 else b for k, b in enumerate(u.background))
    u.m.write(FB, fresh)
    u.views(EDIT_A)
    u.paint(V_EDIT)
    assert u.screen() == drawn(fresh, V_EDIT, [(bars(0.5),) * 2] * 2)


@pytest.mark.parametrize('shown, layout, yields', [
    (1, 15 << 24, True), (1, 20 << 24, True), (1, 10 << 24, False), (1, 20 << 24 | 1 << 8, False), (0, 20 << 24, False)],
    ids=['middle-L', 'middle-XL', 'middle-M', 'top-XL', 'hidden'])
def test_home_gives_way_to_a_gr_middle_band_over_its_rows(u, shown, layout, yields):
    u.m.u32(GRDATA + gr.SHOWN, shown)
    u.m.u32(GRDATA + gr.LAYOUT, layout)
    u.frame(0.5, 0.5)
    u.request()
    u.paint(V_HOME)
    home = u.screen()
    assert home == (u.background if yields else drawn(u.background, V_HOME, [(bars(0.5),) * 2] * 2))
    u.views(EDIT_A)
    u.paint(V_EDIT)
    assert u.screen() == drawn(home, V_EDIT, [(bars(0.5),) * 2] * 2), 'the Edit view never gives way'
