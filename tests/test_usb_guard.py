"""tools/features/usb_guard.py: the USB control task's look for another request and its call of the reader (Cortex-M0, SRAM
0x20000000), stock and built, run in unicorn with a request in the controller and with a notice that has none."""
import os
import struct

import pytest

pytest.importorskip('unicorn')
from unicorn import UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn import arm_const as arm

import patch_amp as pa
import patch_menu as pm
from features import usb_guard as ug

pytestmark = pytest.mark.skipif(not os.environ.get('HX_STOMP_HXF'), reason='HX_STOMP_HXF is not set')
BASE, FLAG, AGAIN, OVER = 0x20000000, 0x20006988, 0x200013dc, 0x20001416     # AGAIN: a request to answer; OVER: none


def images():
    archive = pa.load_l6ia_from_any(os.environ['HX_STOMP_HXF'])[0]
    stock = bytes(pa.get_entry_swapped(archive, 0))
    p = pm.Patch(stock, [], {})
    ug.apply(p)
    return stock, bytes(p.e0)


@pytest.fixture(scope='module')
def built():
    return images()


def m0(e0, stat, flag=1):
    segs = pa._parse_e0_segments(e0)
    u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    u.mem_map(BASE, 0x10000)
    u.mem_map(0x40006000, 0x1000)
    at = pa._e0_vaddr_to_foff(segs, BASE, 0x6000)
    u.mem_write(BASE, bytes(e0[at:at + 0x6000]))
    u.mem_write(FLAG, bytes([flag]))
    u.mem_write(ug.STAT, struct.pack('<I', stat))
    u.reg_write(arm.UC_ARM_REG_R11, FLAG)
    u.reg_write(arm.UC_ARM_REG_R0, 0x55)
    u.reg_write(arm.UC_ARM_REG_SP, BASE + 0x9000)
    return u


def goes_to(u, start, ends):
    for _ in range(40):
        if start in ends:
            return start
        u.emu_start(start | 1, 0xfffffffe, count=1)
        start = u.reg_read(arm.UC_ARM_REG_PC)
    raise AssertionError(hex(start))


@pytest.mark.parametrize('look', ug.LOOKS)
@pytest.mark.parametrize('flag, stat, again', [(0, 0, False), (0, 1, False), (1, 1, True), (1, 0, False), (1, 2, False)])
def test_a_request_counts_only_while_the_controller_holds_it(built, look, flag, stat, again):
    u = m0(built[1], stat, flag)
    assert goes_to(u, look, (AGAIN, OVER)) == (AGAIN if again else OVER)
    assert u.mem_read(FLAG, 1) == b'\0' and u.reg_read(arm.UC_ARM_REG_R0) == 0x55


def test_stock_answers_a_request_told_twice(built):
    assert goes_to(m0(built[0], 0), ug.LOOKS[0], (AGAIN, OVER)) == AGAIN
    assert goes_to(m0(built[0], 0), ug.CALL, (ug.READER, ug.DONE)) == ug.READER


@pytest.mark.parametrize('stat, to', [(1, ug.READER), (0, ug.DONE), (2, ug.DONE)])
def test_the_reader_is_called_only_for_a_request(built, stat, to):
    u = m0(built[1], stat)
    for r, v in ((arm.UC_ARM_REG_R0, 7), (arm.UC_ARM_REG_R1, 8), (arm.UC_ARM_REG_R2, 9)):
        u.reg_write(r, v)
    assert goes_to(u, ug.CALL, (ug.READER, ug.DONE)) == to
    if to == ug.READER:
        assert [u.reg_read(r) for r in (arm.UC_ARM_REG_R0, arm.UC_ARM_REG_R1, arm.UC_ARM_REG_R2)] == [7, 8, 9]
        assert u.reg_read(arm.UC_ARM_REG_LR) == ug.CALL + 4 | 1


def test_only_the_three_places_and_the_room_change(built):
    segs = pa._parse_e0_segments(built[0])
    ours = {pa._e0_vaddr_to_foff(segs, a, n) + i for a, n in ((ug.ROOM, len(ug.CODE)), *((x, 4) for x in (*ug.LOOKS, ug.CALL))) for i in range(n)}
    assert {i for i, (a, b) in enumerate(zip(*built)) if a != b} <= ours and len(built[0]) == len(built[1])
