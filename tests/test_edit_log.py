"""src/m4/edit_log.s in unicorn: the editor commands it counts at the dispatch, the reply that hands the counts over and clears
them, and tools/hx_editlog.py's reading of that reply; its hooks in a build."""
import msgpack
import pytest

import features
import hx_editlog
import patch_menu as pm
import setting_ids
import usb_commands
from features import edit_log as el
from features import usb_input as ui
from firmware import menu_entry0, stock_e0

pytestmark = pytest.mark.firmware

MODS = features.load()
IDS = setting_ids.by_name()
CODE, STREAM, BYTES, REQUEST = 0x28e60000, 0x28f80000, 0x28f82001, 0x28f81000
REGISTER, _, SEND = ui.STOMP.called[:3]
CMD = usb_commands.by_feature()['edit_log']


class Log:
    def __init__(self, m4emu):
        code, self.sym = m4emu.assemble('src/m4/edit_log.s', MODS, IDS, inc={'usb.inc': ui.command_inc('edit_log')})
        self.m = m = m4emu.M4(code, CODE)
        self.sent, self.registered = [], []
        m.stub(SEND, self.send)
        m.stub(REGISTER, lambda m: self.registered.append((m.reg('r0'), m.u32(m.reg('r1')), m.u32(m.reg('r1') + 4),
                                                           m.u32(m.reg('r1') + 8))))

    def send(self, m):
        n, = m.stack_args(1)
        self.sent.append((m.reg('r0'), m.reg('r1'), m.reg('r2'), m.read(m.reg('r3'), n)))
        m.reg('r0', 0)

    def request(self, raw):
        """The dispatch's call with a request's bytes."""
        self.m.write(BYTES, raw + b'\xff' * 8)
        self.m.call(CODE + self.sym['log_request'], STREAM, BYTES, len(raw), 0)

    def command(self, cmd, seq=7, params=None):
        self.request(msgpack.packb({0x66: seq, 0x64: cmd, 0x65: params}))

    def read(self, seq=9):
        """({command: count}, the last commands) as the host reads the reply; the module clears them."""
        self.m.u32(REQUEST + 0xc, seq)
        self.m.call(CODE + self.sym['log_cmd'], STREAM, REQUEST)
        stream, got_seq, status, raw = self.sent.pop()
        assert (stream, got_seq, status) == (STREAM, seq, 0)
        fake = type('Ctl', (), {'ed': type('Ed', (), {'request': staticmethod(lambda cmd, timeout: msgpack.unpackb(raw))})})
        return hx_editlog.read(fake)


@pytest.fixture
def log(m4emu):
    return Log(m4emu)


def test_it_counts_each_command_and_keeps_their_order(log):
    for cmd in (0x17, 0x16, 0x18, 0x18, 0x15, 0x2b):
        log.command(cmd)
    assert log.read() == ({0x15: 1, 0x16: 1, 0x17: 1, 0x18: 2, 0x2b: 1}, [0x17, 0x16, 0x18, 0x18, 0x15, 0x2b])


def test_reading_clears_and_its_own_command_is_not_counted(log):
    log.command(0x15)
    log.command(CMD)
    assert log.read() == ({0x15: 1}, [0x15])
    assert log.read() == ({}, [])


@pytest.mark.parametrize('seq', [0, 0x64, 0x6400, 0x12345])
def test_the_command_is_found_whatever_the_seq(log, seq):
    """A seq of 0x64 or 0x6400 holds the command's key as a byte."""
    log.command(0x2b, seq=seq)
    assert log.read() == ({0x2b: 1}, [0x2b])


def test_a_command_after_its_parameter_or_alone(log):
    log.request(msgpack.packb({0x64: 0x16}))
    log.request(bytes([0x82, 0x66, 0x05, 0x64, 0xcc, 0x70]))       # the command as a uint 8
    assert log.read() == ({0x16: 1, 0x70: 1}, [0x16, 0x70])


@pytest.mark.parametrize('raw', [b'', b'\x83\x66', b'\x93\x66\x01\x64\x15', b'\x83\x66\xd9\x01\x41\x64\x15',
                                 b'\x81\x64\xcc', b'\x81\x64\x7c'])
def test_a_request_it_cannot_read_is_left_out(log, raw):
    log.request(raw)
    assert log.read() == ({}, [])


def test_a_count_stops_at_255_and_the_ring_keeps_the_last_64(log):
    for k in range(300):
        log.command(0x18)
    for cmd in range(1, 21):
        log.command(cmd)
    counts, last = log.read()
    assert counts[0x18] == 255 and all(counts[c] == 1 for c in range(1, 21))
    assert last == [0x18] * 44 + list(range(1, 21))


def test_it_registers_its_command(log):
    log.m.call(CODE + log.sym['log_register'])
    assert log.registered == [(CMD, (CODE + log.sym['log_cmd']) | 1, ui.STOMP.called[1] | 1, 0)]


def test_its_hooks_go_before_the_dispatch_and_after_the_registrations(monkeypatch):
    seen, modules = {}, {}
    real_finish, real_module = pm.Patch.finish_chains, pm.Patch.module

    def finish(self):
        seen.update({site: (c[0], c[1], list(c[2]), list(c[3])) for site, c in self.chains.items()})
        return real_finish(self)

    def module(self, path, inc=None):
        modules[path] = real_module(self, path, inc)
        return modules[path]
    monkeypatch.setattr(pm.Patch, 'finish_chains', finish)
    monkeypatch.setattr(pm.Patch, 'module', module)
    menu_entry0(stock_e0(), None, {el.FLAG: '1'})
    m = modules[el.MODULE]
    assert seen[el.DISPATCH] == ('entry', el.DISPATCH_STOCK, [m['log_request']], [])
    assert seen[ui.REGISTER_ALL_CALL] == ('bl', ui.REGISTER_ALL, [], [m['log_register']])
