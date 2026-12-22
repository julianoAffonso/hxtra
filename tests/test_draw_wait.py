"""tools/features/draw_wait.py: the HX Stomp XL screen buffer getter waits for the UI's copy into that buffer (#385). Its handler
runs in unicorn; the stock and built getters run from the XL image, with the view lock and the semaphore stubbed."""
import os
import struct

import pytest

import features
import patch_amp as pa
import patch_menu as pm
import setting_ids
from features import draw_wait as dw
from firmware import branch_target, built, reader

MODS = features.load()
IDS = setting_ids.by_name()
MOD = 0x28e60000
FRAMEBUFFER = 0x28d1f650            # the XL's first screen buffer; the next paint's is this + 0x25800 * [0x281f5244]
BUFFER_INDEX = 0x281f5244


def test_handler_takes_then_gives_the_copy_semaphore(m4emu):
    code, symbols = m4emu.assemble(dw.MODULE, MODS, IDS, inc={'draw_wait.inc': dw.draw_wait_inc(dw.XL)}, layout=pm.XL_MENU)
    machine = m4emu.M4(code, MOD)
    aligned = []
    for fn in (dw.XL.take, dw.XL.give):
        machine.stub(fn, lambda m: aligned.append(m.reg('sp') % 8 == 0))
    machine.call(MOD + symbols['draw_wait'], dw.XL.view_lock)
    assert [(fn, regs[0]) for fn, regs in machine.log] == [(dw.XL.take & ~1, dw.XL.sem), (dw.XL.give & ~1, dw.XL.sem)]
    assert aligned == [True, True]


def test_every_xl_build_has_it():
    assert getattr(dw, 'FLAG', None) is None and dw.XL_PORTED and dw.XL_ONLY and not hasattr(dw, 'SETTINGS')
    assert 'tools/features/draw_wait.py' in open(os.path.join(pm.ROOT, 'web/firmware-worker.js')).read()
    assert f'"{dw.MODULE}"' in open(os.path.join(pm.ROOT, 'web/firmware-worker.js')).read()


def xl_stock():
    path = os.environ.get('HX_STOMP_XL_HXF')
    if not path:
        pytest.skip('HX_STOMP_XL_HXF is not set')
    archive = pa.load_l6ia_from_any(path)[0]
    return lambda index: pa.get_entry_swapped(archive, index)


@pytest.mark.firmware
def test_stock_xl_copy_and_command_center_are_as_the_fix_reads_them():
    """The paint task starts its copy after each paint and its end gives the semaphore; the paint and the clear take it, the
    getter does not, and the Command Center's show draws a full-screen rectangle through the getter."""
    read = reader(xl_stock()(0))
    u32 = lambda va: struct.unpack('<I', read(va, 4))[0]
    assert branch_target(0x28dbb1cc, read(0x28dbb1cc, 4)) == 0x28da4294, "the paint task's copy start"
    assert read(0x28dbb0d8, 2) == bytes.fromhex('0148') and u32(0x28dbb0e0) == dw.XL.sem, "the copy's end gives the semaphore"
    assert branch_target(0x28dbb0da, read(0x28dbb0da, 4)) == dw.XL.give & ~1
    assert branch_target(0x28dbb14c, read(0x28dbb14c, 4)) == dw.XL.take & ~1 and u32(0x28dbb228) == dw.XL.sem, 'the paint takes it'
    assert branch_target(0x28dbb688, read(0x28dbb688, 4)) == dw.XL.take & ~1 and u32(0x28dbb6b0) == dw.XL.sem, 'the clear takes it'
    assert read(dw.XL.getter, 4) == dw.XL.getter_stock and u32(dw.XL.view_lock_literal) == dw.XL.view_lock
    assert branch_target(dw.XL.lock_call, read(dw.XL.lock_call, 4)) == dw.XL.lock
    assert branch_target(0x28dc10da, read(0x28dc10da, 4)) == dw.XL.getter, "the Command Center show's getter call"
    assert read(0x28dc1236, 6) == bytes.fromhex('4ff4a072 f023'), 'its first rectangle is 320 (0x140) by 240 (0xf0)'


def getter_calls(m4emu, e0):
    hdr, poff, slen, va, _ = pa._parse_e0_segments(e0)[6]
    machine = m4emu.M4(e0[poff:poff + slen], va)
    for fn in (dw.XL.lock, dw.XL.take, dw.XL.give):
        machine.stub(fn)
    machine.u32(BUFFER_INDEX, 1)
    assert machine.call(dw.XL.getter) == FRAMEBUFFER + 0x25800
    return [(fn, regs[0]) for fn, regs in machine.log]


@pytest.mark.firmware
def test_the_hx_stomp_build_leaves_it_out():
    assert 'draw_wait' not in built({})[1]


@pytest.mark.firmware
def test_stock_getter_draws_while_the_copy_may_run(m4emu):
    assert getter_calls(m4emu, xl_stock()(0)) == [(dw.XL.lock, dw.XL.view_lock)]


@pytest.mark.firmware
def test_built_getter_waits_for_the_copy_under_the_view_lock(m4emu):
    load = xl_stock()
    entries, enabled = pm.menu_entries(load, [dw], {}, IDS, layout=pm.XL_MENU)
    assert dw in enabled
    assert getter_calls(m4emu, entries[0]) == [
        (dw.XL.lock, dw.XL.view_lock), (dw.XL.take & ~1, dw.XL.sem), (dw.XL.give & ~1, dw.XL.sem)]
