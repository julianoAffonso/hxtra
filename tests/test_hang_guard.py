"""tools/features/hang_guard.py: the key queue's put (0x28db88fc), stock and built, run in unicorn with its queue full and with
room. Stock, a full queue ends at its bkpt; built, the put returns and the event is dropped."""
import functools
import os
import struct

import pytest
import unicorn

import features
import patch_amp as pa
import patch_menu as pm
from features import hang_guard as hg
from firmware import built_e0, menu_entry0, reader, stock_e0

pytestmark = pytest.mark.firmware

PUT, PUT_END = 0x28db88fc, 0x28db8a18         # the key queue's put, with its literals
LOCK, FREE, WRITE, UNLOCK, GIVE = 0x28e249a0, 0x28db9a58, 0x28db9b20, 0x28e24a30, 0x28e24960
QUEUE_LOCK, QUEUE, WAKE = 0x281f5d10, 0x281f3db0, 0x281f5d18    # WAKE: the semaphore the key task waits on
EVENT = 0x28600000


@functools.lru_cache(maxsize=None)
def built_image():
    return built_e0({})


def put(m4emu, e0, free, keep=None):
    """The put of Entry 0 e0 over a class-3 event with free bytes in the queue -> the emulator (keep, when given), its calls
    logged."""
    m = keep or m4emu.M4(b'', PUT)
    m.load(PUT, reader(e0)(PUT, PUT_END - PUT))
    m.stub(LOCK)
    m.stub(FREE, lambda m: m.reg('r0', free))
    m.stub(WRITE, lambda m: m.reg('r0', 8))
    m.stub(UNLOCK)
    m.stub(GIVE)
    m.write(EVENT, bytes([3, 0, 0, 0, 0, 0, 0, 0]))
    m.call(PUT, EVENT)
    return m


def test_every_build_has_it():
    assert features.name(hg) in [features.name(m) for m in features.load() if getattr(m, 'FLAG', None) is None]


def test_the_built_stop_is_a_nop():
    read = reader(built_image())
    assert read(hg.STOP, 2) == hg.NOP
    assert reader(stock_e0())(hg.STOP, len(hg.STOCK)) == hg.STOCK
    stock, at = reader(stock_e0())(PUT, PUT_END - PUT), hg.STOP - PUT
    assert read(PUT, PUT_END - PUT) == stock[:at] + hg.NOP + stock[at + 2:]     # the rest of the put is stock


def test_stock_stops_at_the_bkpt_when_the_queue_is_full(m4emu):
    m = m4emu.M4(b'', PUT)
    with pytest.raises(unicorn.UcError) as e:
        m = put(m4emu, stock_e0(), free=7, keep=m)
    assert e.value.errno == unicorn.UC_ERR_EXCEPTION and m.reg('pc') == hg.STOP
    assert [c[0] for c in m.calls(UNLOCK)] == [QUEUE_LOCK]      # the lock was let go first


def test_built_drops_the_event_and_returns_when_the_queue_is_full(m4emu):
    m = put(m4emu, built_image(), free=7)
    assert m.calls(WRITE) == []
    assert [c[0] for c in m.calls(UNLOCK)] == [QUEUE_LOCK]      # the lock is let go once, as stock
    assert m.calls(GIVE) == []                                  # the key task's semaphore is not given


@pytest.mark.parametrize('e0', ['stock', 'built'])
def test_with_room_both_queue_the_event_and_give_the_semaphore(m4emu, e0):
    m = put(m4emu, stock_e0() if e0 == 'stock' else built_image(), free=8)
    assert [c[:3] for c in m.calls(WRITE)] == [(QUEUE, EVENT, 8)]
    assert [c[0] for c in m.calls(GIVE)] == [WAKE]


def test_the_xl_put_has_the_stop_too():
    path = os.environ.get('HX_STOMP_XL_HXF')
    if not path:
        pytest.skip('HX_STOMP_XL_HXF is not set')
    archive = pa.load_l6ia_from_any(path)[0]
    entries, enabled = pm.menu_entries(lambda index: pa.get_entry_swapped(archive, index), features.load(), {}, None,
                                       layout=pm.XL_MENU)
    assert 'hang_guard' in {features.name(m) for m in enabled}
    assert reader(pa.get_entry_swapped(archive, 0))(hg.XL.stop, len(hg.STOCK)) == hg.STOCK
    assert reader(entries[0])(hg.XL.stop, 2) == hg.NOP
    assert restart_vectors(pa.get_entry_swapped(archive, 0), entries[0], hg.XL.bkpt) == 1 + 6 + 27


def test_a_put_that_is_not_stock_fails_the_build():
    e0 = bytearray(stock_e0())
    at = pa._e0_vaddr_to_foff(pa._parse_e0_segments(e0), hg.STOP, 2)
    e0[at:at + 2] = hg.NOP
    with pytest.raises(SystemExit, match="the key queue's stop is not"):
        menu_entry0(bytes(e0), [hg], {})


DFU_STR = 0x1001ff00


def restart_vectors(stock, built, bkpt):
    """Checks that the built vector table points the HardFault vector and every stock bkpt vector at one restart, and leaves the
    rest stock -> how many it points there."""
    old, new = reader(stock)(hg.VECTORS, hg.VECTORS_END - hg.VECTORS), reader(built)(hg.VECTORS, hg.VECTORS_END - hg.VECTORS)
    old, new = struct.unpack(f'<{len(old) // 4}I', old), struct.unpack(f'<{len(new) // 4}I', new)
    restart = new[(hg.HARDFAULT - hg.VECTORS) // 4]
    assert restart & 1 and restart != hg.STOCK_HARDFAULT
    for va, o, n in zip(range(hg.VECTORS, hg.VECTORS_END, 4), old, new):
        assert n == (restart if va == hg.HARDFAULT or o == bkpt else o), f'{va:#x}'
    return new.count(restart)


def test_built_points_the_fault_vectors_at_the_restart():
    # HardFault; NMI, MemManage, BusFault, UsageFault, SVCall and DebugMonitor; 27 interrupts
    assert restart_vectors(stock_e0(), built_image(), hg.STOMP.bkpt) == 1 + 6 + 27


def test_the_restart_clears_the_dfu_request_and_runs_the_stock_restart(m4emu):
    e0 = built_image()
    restart = struct.unpack('<I', reader(e0)(hg.HARDFAULT, 4))[0] & ~1
    m = m4emu.M4(reader(e0)(restart, 0x40), restart)
    m.map(0x10010000, 0x10000)
    m.write(DFU_STR, b'BootIntoDfu!\0\0\0\0')
    m.stub(hg.RESTART)
    m.call(restart)
    assert m.calls(hg.RESTART) and m.read(DFU_STR, 16) == bytes(16)


def test_a_hardfault_vector_that_is_not_stock_fails_the_build():
    e0 = bytearray(stock_e0())
    at = pa._e0_vaddr_to_foff(pa._parse_e0_segments(e0), hg.HARDFAULT, 4)
    e0[at:at + 4] = struct.pack('<I', 0x10000635)
    with pytest.raises(SystemExit, match='the HardFault vector is not'):
        menu_entry0(bytes(e0), [hg], {})
