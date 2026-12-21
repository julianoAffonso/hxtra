"""src/m4/editor_extras.s in unicorn. Alone, against stubs: set Global Setting's second handler stores a virtual ID through the
engine's store after a knob turn's checks and answers as the stock handler does, and hands every other ID to the stock handler;
its command's reply carries the load and the peaks the M4 holds. Then in a build with the settings engine, the DSP meter's real
load, the I/O meters, long press and Volume Off: a write of a virtual ID changes its container's field and the get editor command
0x18 calls reads it back, a removed choice and a value out of range are refused, Volume Off acts on a write as on a knob turn,
and the command returns what the build's own frame handlers took from the DSP's frames."""
import os
import re
import struct

import msgpack
import pytest

import features
import patch_amp as pa
import patch_menu as pm
import setting_ids
import usb_commands
from features import editor_extras as ee
from features import gr, io_meter, long_press, volume_off
from features import usb_input as ui
from firmware import branch_target, menu_entry0, reader, stock_e0

MODS = features.load()
IDS = setting_ids.by_name()
CODE, STREAM, REQUEST = 0x28e60000, 0x28f80000, 0x28f81000
STATE = 0x28e70000                  # stand-ins for the other modules' data: the load word, io_data, the ring
LOAD_NOW, IO_DATA, IO_RING = STATE, STATE + 0x100, STATE + 0x200
VIRT_SET, LIMITS, HOOK = 0x28f30000, 0x28f30100, 0x28f30200     # stand-ins for the engine's store and limits, a feature's hook
REGISTER, NO_PARAMS, SEND = ui.STOMP.called[:3]
ERROR_REPLY, REDRAW = ee.CALLED[1][0], gr.STOMP.redraw & ~1
INT, FLOAT, BOOL, NIL = 2, 3, 1, 0
HOOKED, HOOKED_STOCK, PLAIN = 0xf4, 0x9c, 0xd2      # a virtual ID with a hook, a stock ID with one, a virtual ID without
RECORDS = pm.VIRTUAL_ADDRESSES['RECORDS']
FLOAT_ONE = 0x3f800000


def signed(r):
    return r - (1 << 32) if r >> 31 else r


def f2u(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def rot16(u):
    return ((u << 16) | (u >> 16)) & 0xffffffff


def request(m, pid, kind, value, seq=0x1234):
    """A request as set Global Setting's first handler 0x28e17c98 leaves it: seq at +0xc, the ID at +0x10 (0x28e17d74), the
    value's {type, value} at +0x14 (its call of 0x28de8ff4 at 0x28e17d5e)."""
    m.write(REQUEST, struct.pack('<IIIHxxIBxxxI', 0, 0, 0, seq, pid, kind, value & 0xffffffff))


class Senders:
    """The editor's two replies as stubs: sent = (stream, seq, status, the result's bytes), errors = (stream, seq, error)."""

    def __init__(self, m):
        self.m, self.sent, self.errors = m, [], []
        m.stub(SEND, self.send)
        m.stub(ERROR_REPLY, self.error)

    def send(self, m):
        n, = m.stack_args(1)
        self.sent.append((m.reg('r0'), m.reg('r1'), m.reg('r2'), m.read(m.reg('r3'), n)))
        m.reg('r0', 0)

    def error(self, m):
        self.errors.append((m.reg('r0'), m.reg('r1'), signed(m.reg('r2'))))
        m.reg('r0', 0)

    def status(self, sym, seq=9):
        """The command's reply, unpacked by key name."""
        self.m.u32(REQUEST + 0xc, seq)
        assert self.m.call(sym, STREAM, REQUEST) == 0
        stream, got_seq, status, raw = self.sent.pop()
        assert (stream, got_seq, status) == (STREAM, seq, 0)
        reply = msgpack.unpackb(raw, strict_map_key=False)
        assert list(reply) == list(range(len(ee.KEYS)))
        return dict(zip(ee.KEYS, reply.values()))


class Extras(Senders):
    """The module alone: the engine, the stock handler, the repaint request and a feature's hook as stubs."""

    def __init__(self, m4emu, virt=True, load=True, io=True):
        inc = ee.extras_inc(VIRT_SET if virt else None, LIMITS, LOAD_NOW if load else None, (IO_DATA, IO_RING) if io else None,
                            ((HOOKED, HOOK), (HOOKED_STOCK, HOOK)) if virt else ())
        code, self.sym = m4emu.assemble(ee.MODULE, MODS, IDS, inc=inc)
        super().__init__(m4emu.M4(code, CODE))
        self.registered, self.max, self.limits, self.stored, self.stock = [], 6, 0, 0, 0
        self.m.stub(REGISTER, lambda m: self.registered.append((m.reg('r0'), m.u32(m.reg('r1')), m.u32(m.reg('r1') + 4),
                                                                m.u32(m.reg('r1') + 8))))
        self.m.stub(LIMITS, self.give_limits)
        self.m.stub(VIRT_SET, lambda m: m.reg('r0', self.stored))
        self.m.stub(ee.SET_THEN, lambda m: m.reg('r0', self.stock))
        self.m.stub(HOOK, lambda m: [m.reg(r, 0xdead) for r in ('r0', 'r1', 'r2', 'r3', 'r12')])
        self.m.stub(REDRAW)

    def va(self, sym):
        return CODE + self.sym[sym]

    def give_limits(self, m):
        m.write(m.reg('r1'), struct.pack('<IIBxxxIBxxxIBxxxIBxxxI', 0, m.reg('r0'), INT, 1, INT, 0, INT, self.max, INT, 0))
        m.reg('r0', self.limits)

    def set(self, pid, value, kind=INT):
        """What the handler called, in order, as names; its r0."""
        request(self.m, pid, kind, value)
        self.m.log.clear()
        r0 = self.m.call(self.va('ee_set'), STREAM, REQUEST)
        names = {LIMITS: 'limits', VIRT_SET: 'store', ee.SET_THEN: 'stock', HOOK: 'hook', REDRAW: 'redraw', SEND: 'send',
                 ERROR_REPLY: 'error'}
        return [names[at] for at, _ in self.m.log], signed(r0)

    def window(self, pin, pout):
        """One more window in the I/O meters' ring, as io_frame puts it: the entry, then the count."""
        w = self.m.u32(IO_DATA + ee.IO_W)
        self.m.write(IO_RING + 8 * (w & 7), struct.pack('<2I', f2u(pin), f2u(pout)))
        self.m.u32(IO_DATA + ee.IO_W, w + 1)


@pytest.fixture
def x(m4emu):
    return Extras(m4emu)


# the ledger and the sources it names

def test_its_command_is_one_stock_leaves_free():
    assert ee.CMD in usb_commands.FREE and ee.CMD == usb_commands.by_feature()['editor_extras']


def test_the_window_count_is_where_the_io_meters_keep_it():
    src = open(os.path.join(pm.ROOT, io_meter.MODULE)).read()
    assert re.search(rf'^\.equ W, {ee.IO_W}\b', src, re.M)


def test_the_rings_size_is_written_once():
    """io_meter.RING, which both modules take from their generated inc: neither source holds the number."""
    io_src = open(os.path.join(pm.ROOT, io_meter.MODULE)).read()
    ee_src = open(os.path.join(pm.ROOT, ee.MODULE)).read()
    assert re.search(r'^ring:.*\n\s+\.space 8 \* IO_RING_N$', io_src, re.M) and io_src.count('#IO_RING_N - 1') == 2
    assert not re.search(r'and r\d, r\d, #7\b', io_src)
    assert re.search(r'^\.equ RING, IO_RING_N\b', ee_src, re.M)
    line = f'.equ IO_RING_N, {io_meter.RING:#x}\n'
    assert line in io_meter.inc()['io.inc'] and line in ee.extras_inc()['extras.inc']


@pytest.mark.parametrize('size', [4, 16])
def test_a_ring_of_another_size_is_read_whole(m4emu, monkeypatch, size):
    """Both modules assembled for another size: io_frame fills size entries and wraps, and a late reader gets all of them."""
    monkeypatch.setattr(io_meter, 'RING', size)
    x = Extras(m4emu)
    code, sym = m4emu.assemble(io_meter.MODULE, MODS, IDS, inc=io_meter.inc())
    x.m.load(CODE + 0x10000, code)
    io_data, ring = CODE + 0x10000 + sym['io_data'], CODE + 0x10000 + sym['ring']
    assert sym['eprev'] - sym['ring'] == 8 * size
    for seq in range(1, size + 3):
        w = [io_meter.TAG << 24 | seq, f2u(seq / 100), f2u(1 - seq / 100), 0, 0, 0]
        w[3] = w[0] ^ w[1] ^ w[2]
        x.m.call(CODE + 0x10000 + sym['io_frame'], LINK, frame(x.m, dict(zip(range(io_meter.WORD, io_meter.WORD + 6), w))))
    assert x.m.u32(io_data + ee.IO_W) == size + 2
    assert struct.unpack('<2I', x.m.read(ring, 8)) == (f2u((size + 1) / 100), f2u(1 - (size + 1) / 100)), 'wrapped'
    assert x.m.read(ring + 8 * size, 8) == bytes(8), 'and no further'
    x.m.write(IO_RING, x.m.read(ring, 8 * size))        # the stand-ins the lone module reads
    x.m.u32(IO_DATA + ee.IO_W, size + 2)
    r = x.status(x.va('ee_status'))
    assert (r['input'], r['output'], r['windows']) == (pytest.approx((size + 2) / 100), pytest.approx(1 - 3 / 100), size + 2)


def test_the_reading_count_is_where_the_dsp_meter_keeps_it():
    src = open(os.path.join(pm.ROOT, ee.DSP_METER)).read()
    assert re.search(rf'^    str r3, \[r0, #{ee.LOAD_READINGS}\]', src, re.M)
    assert re.search(rf'^load_now:.*\n\s+\.word 0, 0, 0, 0\s+@ 8 readings still held back; {ee.LOAD_READINGS} the readings', src, re.M)


def test_the_reply_version_is_the_modules():
    src = open(os.path.join(pm.ROOT, ee.MODULE)).read()
    assert re.search(rf'^\.equ VERSION, {ee.VERSION}\b', src, re.M)
    for name, bit in (('F_LOAD', ee.F_LOAD), ('F_PEAKS', ee.F_PEAKS), ('F_SET', ee.F_SET)):
        assert re.search(rf'^\.equ {name}, {bit}\b', src, re.M)


# the command

def test_it_registers_its_command(x):
    x.m.call(x.va('ee_register'))
    assert x.registered == [(ee.CMD, x.va('ee_status') | 1, NO_PARAMS | 1, 0)]


def test_before_any_reading_the_reply_says_so(x):
    assert x.status(x.va('ee_status')) == {'version': ee.VERSION, 'flags': ee.F_SET, 'load': 0, 'input': 0.0, 'output': 0.0,
                                           'windows': 0, 'readings': 0}


def test_the_reply_is_32_bytes_with_fixed_types(x):
    """Keys 0..5 are version 1's, byte for byte but the map's count and the version: an app that reads them by number reads on."""
    x.m.u32(LOAD_NOW, 0x10000 | 39)
    x.m.u32(LOAD_NOW + ee.LOAD_READINGS, 0x01020304)
    x.window(0.5, 0.25)
    x.m.u32(REQUEST + 0xc, 3)
    x.m.call(x.va('ee_status'), STREAM, REQUEST)
    raw = x.sent.pop()[3]
    assert ee.VERSION == 2 and ee.KEYS[:6] == ('version', 'flags', 'load', 'input', 'output', 'windows')
    assert raw == bytes([0x87, 0, ee.VERSION, 1, 7, 2, 0xcc, 39]) + b'\x03\xca' + struct.pack('>f', 0.5) + b'\x04\xca' \
        + struct.pack('>f', 0.25) + b'\x05\xce' + struct.pack('>I', 1) + b'\x06\xce' + struct.pack('>I', 0x01020304)


@pytest.mark.parametrize('load', [0, 1, 39, 100])
def test_the_load_is_the_dsp_meters_reading(x, load):
    x.m.u32(LOAD_NOW, 0x10000 | load)
    r = x.status(x.va('ee_status'))
    assert (r['load'], r['flags'] & ee.F_LOAD) == (load, ee.F_LOAD)


@pytest.mark.parametrize('count', [1, 47, 0xffffffff])
def test_the_readings_count_tells_a_fresh_load_from_a_stale_one(x, count):
    """The load keeps its last value when the DSP stops sending (a reset, a load past 100%): the count stops with it."""
    x.m.u32(LOAD_NOW, 0x10000 | 39)
    x.m.u32(LOAD_NOW + ee.LOAD_READINGS, count)
    assert [x.status(x.va('ee_status'))['readings'] for _ in range(2)] == [count] * 2
    x.m.u32(LOAD_NOW + ee.LOAD_READINGS, count + 1)
    assert x.status(x.va('ee_status'))['readings'] == (count + 1) & 0xffffffff


def test_before_a_reading_the_count_is_zero(x):
    x.m.u32(LOAD_NOW + ee.LOAD_READINGS, 0)
    r = x.status(x.va('ee_status'))
    assert (r['readings'], r['flags'] & ee.F_LOAD) == (0, 0)


def test_the_peaks_are_the_highest_of_the_windows_since_the_last_reply(x):
    for pin, pout in ((0.1, 0.9), (0.7, 0.2), (0.3, 0.3)):
        x.window(pin, pout)
    r = x.status(x.va('ee_status'))
    assert (r['input'], r['output'], r['windows']) == (pytest.approx(0.7), pytest.approx(0.9), 3)
    assert r['flags'] & ee.F_PEAKS
    x.window(0.05, 0.02)
    r = x.status(x.va('ee_status'))
    assert (r['input'], r['output'], r['windows']) == (pytest.approx(0.05), pytest.approx(0.02), 4)


def test_with_no_new_window_the_last_one_comes_again(x):
    x.window(0.9, 0.8)
    x.window(0.2, 0.1)
    x.status(x.va('ee_status'))
    r = x.status(x.va('ee_status'))
    assert (r['input'], r['output'], r['windows']) == (pytest.approx(0.2), pytest.approx(0.1), 2)


def test_a_late_reader_gets_the_rings_eight_windows(x):
    x.window(1.0, 1.0)                      # nine windows ago: the ring holds it no more
    for k in range(8):
        x.window(0.1 + 0.01 * k, 0.5 - 0.01 * k)
    r = x.status(x.va('ee_status'))
    assert (r['input'], r['output'], r['windows']) == (pytest.approx(0.17), pytest.approx(0.5), 9)


def test_the_window_count_may_wrap(x):
    x.m.u32(IO_DATA + ee.IO_W, 0xfffffffe)
    x.m.u32(x.va('ee_seen'), 0xfffffffe)
    for peak in (0.4, 0.6, 0.5):
        x.window(peak, peak)
    r = x.status(x.va('ee_status'))
    assert (r['input'], r['windows']) == (pytest.approx(0.6), 1)


def test_a_build_without_the_meters_or_the_engine_answers_with_no_flags(m4emu):
    x = Extras(m4emu, virt=False, load=False, io=False)
    assert 'ee_set' not in x.sym
    assert x.status(x.va('ee_status')) == {'version': ee.VERSION, 'flags': 0, 'load': 0, 'input': 0.0, 'output': 0.0, 'windows': 0,
                                           'readings': 0}


def test_hx_load_means_the_fresh_readings(monkeypatch):
    """tools/hx_load.py, the host side of re-measuring real costs' fixed part: a poll counts when key 6 moved since the last."""
    import hx_ctl
    import hx_load
    from types import SimpleNamespace as N
    assert (hx_load.CMD, ee.KEYS[hx_load.LOAD], ee.KEYS[hx_load.READINGS], hx_load.F_LOAD) == (ee.CMD, 'load', 'readings', ee.F_LOAD)
    monkeypatch.setattr(hx_load.time, 'sleep', lambda s: None)
    replies = iter([{0: 2, 1: 1, 2: 18, 6: 10}, {0: 2, 1: 1, 2: 18, 6: 14}, {0: 2, 1: 1, 2: 18, 6: 14}, {0: 2, 1: 1, 2: 19, 6: 19}])
    assert hx_load.sample(N(ed=N(request=lambda cmd, timeout: next(replies))), 0.4) == [18, 19]
    stale = N(ed=N(request=lambda cmd, timeout: {0: 2, 1: 1, 2: 97, 6: 5}))
    with pytest.raises(hx_ctl.HxError, match='did not move'):
        hx_load.sample(stale, 0.3)
    for reply in ({0: 1, 1: 1, 2: 18}, {0: 2, 1: 4, 2: 0, 6: 0}, b''):     # version 1, no load meter, another build
        with pytest.raises(hx_ctl.HxError, match='no load reading'):
            hx_load.sample(N(ed=N(request=lambda cmd, timeout: reply)), 0.3)


# set Global Setting

@pytest.mark.parametrize('pid', [0, 0x16, 0x9d, 0xcb, 0x100, 0x17d])
def test_a_stock_id_is_the_stock_handlers(x, pid):
    x.stock = 0x55
    assert x.set(pid, 1) == (['stock'], 0x55)
    assert [regs[:2] for regs in x.m.calls(ee.SET_THEN)] == [(STREAM, REQUEST)]
    assert not x.sent and not x.errors


def test_a_stock_id_with_a_hook_runs_it_after_the_stock_handler(x):
    x.stock = 0x55
    assert x.set(HOOKED_STOCK, 2) == (['stock', 'hook'], 0x55)


@pytest.mark.parametrize('pid', [setting_ids.VIRTUAL_IDS.start, PLAIN, setting_ids.VIRTUAL_IDS.stop - 1])
@pytest.mark.parametrize('value', [0, 3, 6])
def test_a_virtual_id_is_stored_by_the_engine_and_answered_as_a_stock_write(x, pid, value):
    assert x.set(pid, value) == (['limits', 'store', 'redraw', 'send'], 0)
    assert [regs[:2] for regs in x.m.calls(VIRT_SET)] == [(pid, value)]
    assert [regs[:2] for regs in x.m.calls(LIMITS)][0][0] == pid
    assert [regs[:2] for regs in x.m.calls(REDRAW)] == [(1, 1)]
    assert x.sent == [(STREAM, 0x1234, 0, b'\xc0')] and not x.errors


def test_a_virtual_id_with_a_hook_runs_it_before_and_after_the_store(x):
    assert x.set(HOOKED, 2) == (['limits', 'hook', 'store', 'hook', 'redraw', 'send'], 0)
    assert [regs[:2] for regs in x.m.calls(VIRT_SET)] == [(HOOKED, 2)]


@pytest.mark.parametrize('pid', [PLAIN, HOOKED])
def test_the_value_a_setting_already_has_is_answered_and_nothing_else(x, pid):
    """give_limits says every setting holds 1: no hook, no store (the Globals file stays saved), no repaint request."""
    assert x.set(pid, 1) == (['limits', 'send'], 0)
    assert x.sent == [(STREAM, 0x1234, 0, b'\xc0')] and not x.errors


@pytest.mark.parametrize('value', [7, 0x80, 0x7fffffff, -1, -0x80000000])
def test_a_value_out_of_range_is_refused(x, value):
    assert x.set(PLAIN, value) == (['limits', 'error'], 0)
    assert x.errors == [(STREAM, 0x1234, -22)] and not x.sent


@pytest.mark.parametrize('kind, value', [(FLOAT, FLOAT_ONE), (BOOL, 1), (NIL, 0)])
def test_a_value_that_is_no_int_is_refused(x, kind, value):
    assert x.set(HOOKED, value, kind) == (['error'], 0)
    assert x.errors == [(STREAM, 0x1234, -22)]


def test_an_id_no_setting_has_gets_the_engines_error(x):
    x.limits = -3
    assert x.set(0xfe, 0) == (['limits', 'error'], 0)
    assert x.errors == [(STREAM, 0x1234, -3)]


def test_a_removed_choice_gets_the_stores_error_and_no_repaint(x):
    x.stored = -22
    assert x.set(HOOKED, 2) == (['limits', 'hook', 'store', 'error'], 0)
    assert x.errors == [(STREAM, 0x1234, -22)] and not x.sent


# in a build

USER = ('HX_OVERLOAD_GUARD', 'HX_DSP_METER', 'HX_LOAD_METER', 'HX_REAL_COSTS', 'HX_MORE_BLOCKS', 'HX_FX_GATE', 'HX_GATE_SC',
        'HX_REAL_NAMES', 'HX_LONG_PRESS', 'HX_VOLUME_OFF', 'HX_EDIT_KEEP', 'HX_IO_METER', ee.FLAG)
MUTEX_LOCK, MUTEX_UNLOCK, MEMCPY = 0x28e24c00, 0x28e24bb0, 0x28e24c78
SETTER, SETTER_CONTEXT = pm.STOMP_MENU.setter, pm.STOMP_MENU.context
IO_STORE = 0x2845e98c               # the I/O store's 0x2c-byte records from ID 0x96: type at +4, value at +8
OUT, FRAME, LINK = 0x28f83000, 0x28b00000, 0x281e1030
GET_CALL = 0x28e1c938               # in get Global Setting's second handler 0x28e1c92c: its read of the value


class Built(Senders):
    """The built Entry 0's code segment: the module, the engine, the features and the stock code they call run for real;
    the replies, the locks, the repaint request, the stock setter and the stock second handler are stubs."""

    def __init__(self, m4emu, e0, modules, chains):
        hdr, poff, slen, va, _ = pa._parse_e0_segments(e0)[6]
        super().__init__(m4emu.M4(e0[poff:poff + slen], va))
        self.read, self.modules, self.chains, self.setter = reader(e0), modules, chains, []
        m = self.m
        for fn in (MUTEX_LOCK, MUTEX_UNLOCK, REDRAW, SETTER_CONTEXT):
            m.stub(fn)
        m.stub(MEMCPY, lambda m: m.write(m.reg('r0'), m.read(m.reg('r1'), m.reg('r2'))))
        m.stub(SETTER, self.stock_set)
        m.stub(ee.SET_THEN, lambda m: m.reg('r0', 0x77))
        for cid in setting_ids.CONTAINERS:
            m.write(RECORDS + 40 * cid + 8, struct.pack('<BxxxI', FLOAT, FLOAT_ONE))    # as a unit no build wrote yet
        self.io(volume_off.REPLACES, INT, 2)                                             # the stock Volume Controls: Main+HP

    def stock_set(self, m):
        """The stock setter (context, ID, &{type, value}, source): noted, and an I/O setting stored as it stores one."""
        pid, kind, value = m.reg('r1'), m.read(m.reg('r2'), 1)[0], m.u32(m.reg('r2') + 4)
        self.setter.append((pid, kind, value, m.reg('r3')))
        self.io(pid, kind, value)
        m.reg('r0', 0)

    def io(self, pid, kind, value):
        self.m.write(IO_STORE + 0x2c * (pid - 0x96) + 4, struct.pack('<BxxxI', kind, value))

    def sym(self, path, name):
        return self.modules[path][name]

    def set(self, pid, value, kind=INT):
        request(self.m, pid, kind, value)
        self.sent.clear(), self.errors.clear(), self.setter.clear(), self.m.log.clear()
        self.m.call(self.sym(ee.MODULE, 'ee_set'), STREAM, REQUEST)
        assert len(self.sent) + len(self.errors) + len(self.m.calls(ee.SET_THEN)) == 1, 'one answer'
        return 0 if self.sent else self.errors[0][2] if self.errors else 'stock'

    def get(self, pid):
        """GET_VALUE, which editor command 0x18 answers with."""
        self.m.write(OUT, b'\xee' * 8)
        r0 = self.m.call(pm.GET_VALUE, pid, OUT)
        return signed(r0), struct.unpack('<BxxxI', self.m.read(OUT, 8))

    def field(self, pid):
        cid, bit, bits = setting_ids.packing()[pid]
        kind, word = struct.unpack('<BxxxI', self.m.read(RECORDS + 40 * cid + 8, 8))
        return kind, (word >> bit) & ((1 << bits) - 1)


@pytest.fixture(scope='module')
def user_build():
    """(Entry 0, its modules by path, its chains by site) of the build with USER's switches."""
    stock = stock_e0()
    mp = pytest.MonkeyPatch()
    seen, modules = {}, {}
    real_finish, real_module = pm.Patch.finish_chains, pm.Patch.module

    def finish(self):
        seen.update({site: (c[0], c[1], list(c[2]), list(c[3])) for site, c in self.chains.items()})
        return real_finish(self)

    def module(self, path, inc=None):
        modules[path] = real_module(self, path, inc)
        return modules[path]
    mp.setattr(pm.Patch, 'finish_chains', finish)
    mp.setattr(pm.Patch, 'module', module)
    for flag in USER:
        mp.delenv(flag, raising=False)  # the build goes by the env it is given, whatever the shell exports
    try:
        e0, on = menu_entry0(stock, None, {flag: '1' for flag in USER})
    finally:
        mp.undo()
    assert {'editor_extras', 'io_meter', 'dsp_meter', 'long_press', 'volume_off', 'more_blocks'} <= {features.name(m) for m in on}
    return e0, modules, seen


@pytest.fixture
def b(m4emu, user_build):
    return Built(m4emu, *user_build)


@pytest.mark.firmware
def test_stock_registers_set_global_setting_with_the_handlers_it_names():
    read = reader(stock_e0())
    assert read(ee.SET_STUB, len(ee.SET_STUB_STOCK)) == ee.SET_STUB_STOCK
    assert struct.unpack('<2I', read(ee.SET_THEN_LIT, 8)) == (ee.SET_THEN | 1, ee.SET_FIRST | 1)
    assert branch_target(ee.SET_STUB + 8, read(ee.SET_STUB + 8, 4)) == usb_commands.REGISTER
    at = ee.SET_THEN + 0x1e                     # the stock handler's call of the setter, which refuses a virtual ID
    assert branch_target(at, read(at, 4)) == SETTER
    assert branch_target(GET_CALL, read(GET_CALL, 4)) == pm.GET_VALUE


@pytest.mark.firmware
def test_its_hooks_are_the_second_handlers_literal_and_the_registrations(b):
    m = b.modules[ee.MODULE]
    assert struct.unpack('<I', b.read(ee.SET_THEN_LIT, 4))[0] == m['ee_set'] | 1
    assert struct.unpack('<I', b.read(ee.SET_FIRST_LIT, 4))[0] == ee.SET_FIRST | 1
    assert b.chains[ui.REGISTER_ALL_CALL] == ('bl', ui.REGISTER_ALL, [], [m['ee_register']])


@pytest.mark.firmware
def test_without_a_virtual_setting_set_global_setting_stays_stock():
    e0, on = menu_entry0(stock_e0(), None, {ee.FLAG: '1'})
    assert struct.unpack('<I', reader(e0)(ee.SET_THEN_LIT, 4))[0] == ee.SET_THEN | 1


USER_SETTINGS = [(f'long_press.{s.key}', s) for s in long_press.SETTINGS] + [
    (f'{features.name(mod)}.{s.key}', s) for mod in MODS if features.name(mod) in ('volume_off', 'more_blocks', 'dsp_meter', 'io_meter')
    for s in mod.SETTINGS]


@pytest.mark.firmware
@pytest.mark.parametrize('name, setting', USER_SETTINGS, ids=[n for n, _ in USER_SETTINGS])
def test_a_write_of_each_setting_changes_its_field_and_reads_back(b, name, setting):
    pid = IDS[name]
    assert b.get(pid) == (0, (INT, setting.default))
    now = setting.default
    for value in range(setting.max + 1):
        if value in setting.removed:
            continue
        assert b.set(pid, value) == 0, value
        assert b.sent == [(STREAM, 0x1234, 0, b'\xc0')]
        assert b.get(pid) == (0, (INT, value))
        if value != now:                                            # the value it has is not stored again
            stored = (value - setting.default) % (setting.max + 1) if setting.from_default else value
            assert b.field(pid) == (INT, stored)
        now = value
    assert b.m.read(pm.VIRTUAL_ADDRESSES['DIRTY'], 1) == b'\1'      # the stock save worker writes the Globals file


@pytest.mark.firmware
@pytest.mark.parametrize('name, setting', USER_SETTINGS, ids=[n for n, _ in USER_SETTINGS])
def test_a_write_of_the_value_a_setting_has_stores_and_repaints_nothing(b, name, setting):
    """An app writing back what it read: the container's record, the store's unsaved flag and the screen are left alone, on a
    unit no build wrote yet (the default) and after a stored value."""
    pid, dirty = IDS[name], pm.VIRTUAL_ADDRESSES['DIRTY']
    cid = setting_ids.packing()[pid][0]
    for value in (setting.default, next(v for v in range(setting.max, -1, -1) if v not in setting.removed and v != setting.default)):
        b.set(pid, value)
        b.m.write(dirty, b'\0')
        before = b.m.read(RECORDS + 40 * cid, 40)
        assert b.set(pid, value) == 0 and b.sent == [(STREAM, 0x1234, 0, b'\xc0')]
        assert b.m.read(RECORDS + 40 * cid, 40) == before and b.m.read(dirty, 1) == b'\0'
        assert not b.m.calls(REDRAW) and not b.setter and not b.m.calls(MUTEX_LOCK)


@pytest.mark.firmware
def test_a_write_keeps_the_other_fields_of_its_container(b):
    assert b.set(IDS['long_press.fs1'], 1) == 0 and b.set(IDS['long_press.hold_time'], 0) == 0
    assert b.set(IDS['long_press.fs3'], 15) == 0
    assert [b.get(IDS[f'long_press.{k}'])[1][1] for k in ('fs1', 'fs2', 'fs3', 'fs4', 'fs5', 'hold_time')] == [1, 5, 15, 7, 8, 0]


@pytest.mark.firmware
def test_a_removed_choice_and_a_value_out_of_range_are_refused(b):
    pid = IDS['long_press.fs1']
    assert long_press.HOLDS[0].removed == (9,)
    assert b.set(pid, 2) == 0
    for value in (9, 16, 255, -1):
        assert b.set(pid, value) == -22, value
        assert b.get(pid) == (0, (INT, 2)) and not b.m.calls(REDRAW)
    assert b.set(IDS['more_blocks.enabled'], 2) == -22 and b.set(IDS['long_press.hold_time'], 7) == -22
    assert b.set(pid, FLOAT_ONE, FLOAT) == -22 and b.set(pid, 1, BOOL) == -22


@pytest.mark.firmware
@pytest.mark.parametrize('pid', [0xd1, 0xcc, 0xff])
def test_a_virtual_id_this_build_has_no_setting_on_is_unknown(b, pid):
    """0xd1 is the removed DSP Display's, 0xcc the tuner's, which this build leaves out."""
    assert b.set(pid, 0) == -3
    assert b.get(pid)[0] == -3


@pytest.mark.firmware
@pytest.mark.parametrize('pid', [0x16, 0x69, 0x9d, 0xcb])
def test_a_stock_id_still_goes_the_stock_way(b, pid):
    """105 (0x69) is a container: the stock handler's setter answers it -21, as before."""
    assert b.set(pid, 1) == 'stock'
    assert b.m.calls(ee.SET_THEN)[0][:2] == (STREAM, REQUEST) and not b.setter


@pytest.mark.firmware
def test_volume_off_follows_a_write_as_it_follows_a_knob_turn(b):
    """Before any Global Settings paint (vo_seen unset), as an app finds the unit: Off sets the stock Volume Controls to Phones
    with the knob's own source and sends unity; Main+HP sets it back and sends the knob's level again."""
    pid, knob = IDS['volume_off.controls'], f2u(0.5)
    vol = b.modules[volume_off.MODULE]
    b.m.write(vol['vo_knob'], struct.pack('<IxB', knob, 1))         # the boot's send of the knob's level, as vo_level notes it
    assert b.set(pid, 2) == 0
    assert b.setter == [(0x9c, INT, 1, 1), (0x9d, FLOAT, FLOAT_ONE, 0)]
    assert b.get(pid) == (0, (INT, 2))
    assert b.set(pid, 2) == 0 and b.setter == []                    # the same value again: nothing to do
    assert b.set(pid, 1) == 0
    assert b.setter == [(0x9c, INT, 2, 1), (0x9d, FLOAT, knob, 0)]
    assert b.set(pid, 0) == 0
    assert b.setter == [(0x9c, INT, 1, 1)] and b.get(pid) == (0, (INT, 0))


@pytest.mark.firmware
def test_volume_off_follows_a_write_of_the_stock_volume_controls(b):
    """The stock handler is a stub here, so the test stores what it would: Main+HP written while Volume Off is Off ends Off."""
    pid, knob = IDS['volume_off.controls'], f2u(0.25)
    b.m.write(b.modules[volume_off.MODULE]['vo_knob'], struct.pack('<IxB', knob, 1))
    assert b.set(pid, 2) == 0
    b.io(0x9c, INT, 2)
    assert b.set(0x9c, 2) == 'stock'
    assert b.get(pid) == (0, (INT, 1)) and b.setter == [(0x9d, FLOAT, knob, 0)]


# the load's frame word, as the DSP meter's module names it
LOAD_WORD = int(re.search(r'^\.equ LOAD_WORD, (\d+)', open(os.path.join(pm.ROOT, ee.DSP_METER)).read(), re.M).group(1))


def frame(m, words):
    """A frame from the DSP, {word: value}, each word with its halfwords swapped as the M4 reads it."""
    raw = [0] * 256
    for k, w in words.items():
        raw[k] = rot16(w)
    m.write(FRAME, struct.pack('<256I', *raw))
    m.u32(FRAME, 0xf00dface)
    return FRAME


@pytest.mark.firmware
def test_the_command_returns_what_the_builds_frame_handlers_took(b):
    status = b.sym(ee.MODULE, 'ee_status')
    assert b.status(status) == {'version': ee.VERSION, 'flags': ee.F_SET, 'load': 0, 'input': 0.0, 'output': 0.0, 'windows': 0,
                                'readings': 0}
    for idle in (70, 65, 61):
        b.m.call(b.sym('src/m4/dsp_meter.s', 'load_frame'), LINK, frame(b.m, {1: 10, LOAD_WORD: 0x10ad << 16 | idle}))
    b.m.call(b.sym('src/m4/dsp_meter.s', 'load_frame'), LINK, frame(b.m, {1: 10, LOAD_WORD: 0x0bad << 16 | 5}))    # not a reading
    for seq, (pin, pout) in enumerate(((0.25, 0.5), (0.75, 0.125)), 1):
        w = [io_meter.TAG << 24 | seq, f2u(pin), f2u(pout), 0, 0, 0]
        w[3] = w[0] ^ w[1] ^ w[2] ^ w[4] ^ w[5]
        b.m.call(b.sym(io_meter.MODULE, 'io_frame'), LINK, frame(b.m, dict(zip(range(io_meter.WORD, io_meter.WORD + 6), w))))
    assert b.status(status) == {'version': ee.VERSION, 'flags': ee.F_LOAD | ee.F_PEAKS | ee.F_SET, 'load': 39, 'input': 0.75,
                                'output': 0.5, 'windows': 2, 'readings': 3}


@pytest.mark.firmware
def test_it_registers_beside_the_stock_commands(b):
    b.m.stub(REGISTER)
    b.m.call(b.sym(ee.MODULE, 'ee_register'))
    (cmd, row, _, _), = b.m.calls(REGISTER)
    assert cmd == ee.CMD and struct.unpack('<3I', b.m.read(row, 12)) == (b.sym(ee.MODULE, 'ee_status') | 1, NO_PARAMS | 1, 0)
