"""The K filter's switch, M4 side (src/m4/io_meter.s kw_send and its three handlers) in unicorn: the DSP runs its K filter only
while a number shows, so the M4 sends "both settings on" inside USB Input Trim as the code word trim + 1000 * (50 + on), then
the plain trim, after each send of path A's destination and after a paint that read the settings changed. The DSP side:
tests/test_io_meter.py."""
import struct

import pytest

import patch_menu as pm
from features import dist_xover, io_meter as io
from test_io_meter_m4 import BOTH, EDIT_A, FB, IDS, IO, LIVE_N, MAX_N, MODE, MODULE, NMODE, OFF, V_EDIT, V_HOME

PARAM_FIND, PARAM_SEND = 0x28df35a0, 0x28df35e8
TRIM_NAME, TRIM_ID, TRIM_TYPE = 4209, 0x99, 1       # usbInGain0_1, USB In 1/2 Trim, a stand-in for its store's type
DATA = 0x30000000                           # a context, its app array and its parameter context
CTX, APPS, PCTX, INST, HANDLE = DATA, DATA + 0x100, DATA + 0x10000, 0x7777, 0x5150
APP_SIZE = 0x6484


class Switch(IO):
    """io_meter.s with the app's parameter calls stood in for: the sends logged as (app, type, on or None for a plain trim, trim)."""

    def __init__(self, m4emu, mode=BOTH, number=OFF):
        super().__init__(m4emu, mode, number)
        self.trim, self.has_param, self.sent = -12.5, True, []
        self.refused = set()                # which of the next sends the link does not take, counted from 0
        self.m.stub(PARAM_FIND, self.find)
        self.m.stub(PARAM_SEND, self.param)
        self.m.map(DATA, 0x20000)
        self.m.u32(CTX, APPS)
        self.m.u32(CTX + 0xc, PCTX - 4)
        for k in range(2):
            self.m.u32(APPS + APP_SIZE * k + 0xac8, INST + k)

    def get_value(self, m):
        if m.reg('r0') != TRIM_ID:
            return super().get_value(m)
        if self.trim is None:
            m.reg('r0', -1)
        else:
            m.write(m.reg('r1'), struct.pack('<If', TRIM_TYPE, self.trim))
            m.reg('r0', 0)

    def find(self, m):
        assert (m.reg('r0'), m.reg('r2')) == (PCTX, TRIM_NAME), 'USB Input Trim, usbInGain0_1'
        if self.has_param:
            m.u32(m.reg('r3'), HANDLE)
        m.reg('r0', 0 if self.has_param else -3)

    def param(self, m):
        assert (m.reg('r0'), m.reg('r2')) == (PCTX, HANDLE)
        kind, value = struct.unpack('<Bxxxf', m.read(m.reg('r3'), 8))
        k = round(value / 1000) if value > 500 else None
        self.sent.append((m.reg('r1') - INST, kind, None if k is None else k - io.KW_K, value - 1000 * (k or 0)))
        taken = 0 not in self.refused
        self.refused = {n - 1 for n in self.refused if n}
        m.reg('r0', 0 if taken else -5)

    def run(self, sym, *args):
        before = len(self.sent)
        self.m.call(MODULE + self.sym[sym], *args)
        return self.sent[before:]

    def painted(self, view=V_HOME):
        """A paint of the meters, then the handler chained after it."""
        self.paint(view)
        return self.run('io_kw_sync', FB, EDIT_A)


@pytest.fixture
def switch(m4emu):
    return Switch(m4emu)


def sends(app, on, trim=-12.5, kind=TRIM_TYPE):
    """The code word with the wish, then the plain trim."""
    return [(app, kind, on, pytest.approx(trim)), (app, kind, None, pytest.approx(trim))]


@pytest.mark.parametrize('mode, number, on', [(OFF, OFF, 0), (BOTH, OFF, 0), (OFF, LIVE_N, 0), (V_HOME, LIVE_N, 1),
                                              (V_EDIT, MAX_N, 1), (BOTH, MAX_N, 1)])
def test_path_a_at_a_rebuild_sends_the_wish_then_the_trim(m4emu, mode, number, on):
    """A number shows where the meters do: the K filter is wanted only with both settings on."""
    switch = Switch(m4emu, mode, number)
    assert switch.run('io_kw_sent', CTX, APPS, 0, 1) == sends(0, on)
    assert switch.run('io_kw_sent', CTX, APPS, 1, 0) == [], 'path B: nothing'


def test_a_routing_change_sends_it_to_the_app_it_routed(switch):
    switch.data(NMODE, LIVE_N)
    assert switch.run('io_kw_routed', CTX, 0, 1, 1) == sends(1, 1)
    assert switch.run('io_kw_routed', CTX, 1, 0, 1) == [], 'path B: nothing'


def test_the_code_word_is_the_trim_plus_a_thousand_k(switch):
    switch.data(NMODE, LIVE_N)
    switch.trim = 6.0
    switch.run('io_kw_sent', CTX, APPS, 0, 1)
    assert [v + 1000 * (k + io.KW_K if k is not None else 0) for _, _, k, v in switch.sent] == [pytest.approx(51006.0), 6.0]
    assert io.KW_K == 50


def test_no_trim_stored_sends_0_db(switch):
    switch.trim = None
    assert switch.run('io_kw_sent', CTX, APPS, 0, 1) == sends(0, 0, 0.0, 0), 'type 0, as USB monitoring sends it'


def test_an_app_without_the_parameter_sends_nothing(switch):
    switch.has_param = False
    assert switch.run('io_kw_sent', CTX, APPS, 0, 1) == []


def test_a_paint_before_the_first_send_sends_nothing(switch):
    """No context yet: the boot's send of path A's destination carries the wish."""
    switch.number = LIVE_N
    assert switch.painted() == []


def test_a_paint_sends_only_a_change(switch):
    """Global Settings' way back repaints the view, and a USB editor's write asks for a repaint: the paint reads the settings,
    and the handler after it sends the wish when it is not what the DSP was last sent."""
    assert switch.run('io_kw_sent', CTX, APPS, 0, 1) == sends(0, 0)
    assert switch.painted() == [] and switch.painted(V_EDIT) == []
    switch.number = LIVE_N
    assert switch.painted() == sends(0, 1)
    assert switch.painted() == [] and switch.painted(V_EDIT) == []
    switch.number = MAX_N
    assert switch.painted() == [], 'Live to Max 10s: still wanted'
    switch.mode = OFF
    assert switch.painted() == sends(0, 0), 'the meters off: no number shows'
    switch.mode = V_EDIT
    assert switch.painted(V_EDIT) == sends(0, 1)
    switch.number = OFF
    assert switch.painted(V_EDIT) == sends(0, 0)


@pytest.mark.parametrize('refused', [{0}, {1}, {0, 1}])
def test_a_send_the_link_does_not_take_goes_again_at_the_next_paint(switch, refused):
    """The plain trim goes whatever became of the code word, and the wish counts as sent only when both were taken: until
    2026-12-24 it was noted before the sends, so a refused one left the number dark, or the filter running, until the next change."""
    switch.run('io_kw_sent', CTX, APPS, 0, 1)
    switch.number = LIVE_N
    switch.refused = set(refused)
    assert switch.painted() == sends(0, 1)
    assert switch.painted() == sends(0, 1), 'again'
    assert switch.painted() == [], 'both taken'


def test_a_rebuilt_app_whose_send_fails_does_not_pass_for_the_one_before(switch):
    switch.run('io_kw_sent', CTX, APPS, 0, 1)
    switch.has_param = False
    assert switch.run('io_kw_sent', CTX, APPS, 0, 1) == []
    switch.has_param = True
    assert switch.painted() == sends(0, 0)
    assert switch.painted() == []


def test_the_sync_keeps_the_stack_level_and_takes_any_arguments(switch):
    switch.run('io_kw_sent', CTX, APPS, 0, 1)
    sp = switch.m.reg('sp')
    switch.number = LIVE_N
    switch.painted()
    assert switch.m.reg('sp') == sp


@pytest.mark.firmware
def test_the_build_chains_the_three_handlers():
    """After the meters' own paints (their literals), after path A's send at an app's rebuild and after the route function, as
    Auto-Gain's switch (tools/features/dist_xover.py), whose addresses these are."""
    from firmware import built_e0, reader, stock_e0
    assert (io.SEND_FN, io.REBUILD_SEND_A, io.ROUTE, io.ROUTE_STOCK) == (dist_xover.SEND_FN, dist_xover.REBUILD_SEND_A,
                                                                         dist_xover.ROUTE, dist_xover.ROUTE_STOCK)
    read, stock = reader(built_e0({io.FLAG: '1'})), reader(stock_e0())
    assert stock(io.REBUILD_SEND_A, 4) == pm.bl(io.REBUILD_SEND_A, io.SEND_FN) != read(io.REBUILD_SEND_A, 4)
    assert stock(io.ROUTE, 4) == io.ROUTE_STOCK != read(io.ROUTE, 4)
    both = reader(built_e0({io.FLAG: '1', dist_xover.FLAG: '1'}))
    assert both(io.REBUILD_SEND_A, 4) != stock(io.REBUILD_SEND_A, 4), "beside Auto-Gain's handlers on the same two sites"
