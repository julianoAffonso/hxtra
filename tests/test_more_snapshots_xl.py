"""XL-only More Snapshots patch and assembly checks."""
import os
import struct

import pytest

import features
import image_store
import patch_amp as pa
import patch_menu as pm
import setting_ids
from features import long_press, more_snapshots as ms
from firmware import branch_target, reader

MODS = features.load()
IDS = setting_ids.by_name()


def test_xl_snapshot_bank_setting_is_not_exposed():
    assert pm.feature_settings(ms, pm.XL_MENU) == ()
    assert pm.feature_settings(ms, pm.STOMP_MENU) == ms.SETTINGS


def test_xl_snapshot_module_allocates_four_extra_records(m4emu):
    code, symbols = m4emu.assemble(ms.XL_MODULE, MODS, IDS,
                                   inc={'snapshots.inc': ms.snapshots_inc()}, layout=pm.XL_MENU)
    assert symbols['snaps_staged'] - symbols['snaps_shadow'] == 4 * ms.XL.record
    assert len(code) >= symbols['snaps_staged'] + 4 * ms.XL.record


@pytest.mark.parametrize('value', range(10))
def test_xl_cc_handler_keeps_stock_epilogue(m4emu, value):
    code, symbols = m4emu.assemble(ms.XL_MODULE, MODS, IDS,
                                   inc={'snapshots.inc': ms.snapshots_inc()}, layout=pm.XL_MENU)
    address, manager = 0x28e60000, 0x28470000
    machine = m4emu.M4(code, address)
    selected, done = [], []
    machine.stub(ms.XL.manager_get, lambda m: m.reg('r0', manager))
    machine.stub(ms.XL.select, lambda m: selected.append((m.reg('r0'), m.reg('r1'))))
    machine.stub(ms.XL.cc_done, lambda m: done.append((m.reg('r0'), m.reg('r1'))))
    machine.u8(manager + ms.XL.cur, 1)
    machine.u8(address + symbols['snaps_data'], value // 4 if value < 8 else 0)
    machine.u8(address + symbols['snaps_data'] + 1, 1)
    machine.call(address + symbols['snaps_xl_cc69'], 69, value)
    assert selected == [(manager, value % 4 if value < 8 else 2 if value == 8 else 0)]
    assert done == [(69, value)]


@pytest.mark.parametrize('value', [10, 127])
def test_xl_cc_handler_passes_other_values_to_stock(m4emu, value):
    code, symbols = m4emu.assemble(ms.XL_MODULE, MODS, IDS,
                                   inc={'snapshots.inc': ms.snapshots_inc()}, layout=pm.XL_MENU)
    address = 0x28e60000
    machine = m4emu.M4(code, address)
    calls = []
    machine.stub(ms.XL.cc_remainder, lambda m: calls.append((m.reg('r0'), m.reg('r1'))))
    machine.call(address + symbols['snaps_xl_cc69'], 69, value)
    assert calls == [(69, value)]


@pytest.mark.firmware
def test_xl_more_snapshots_registers_native_hooks_and_builds_through_gate():
    path = os.environ.get('HX_STOMP_XL_HXF')
    if not path:
        pytest.skip('HX_STOMP_XL_HXF is not set')
    archive = pa.load_l6ia_from_any(path)[0]
    load = lambda index: pa.get_entry_swapped(archive, index)
    patch = pm.Patch(load(0), MODS, IDS, load=load, layout=pm.XL_MENU)
    patch.owner = 'more_snapshots'
    ms.apply(patch)
    snapshot_action = patch.modules[ms.XL_MODULE]['snaps_xl_action']
    patch.owner = 'long_press'
    long_press.apply_xl(patch)
    long_press_module = patch.modules[long_press.XL_MODULE]
    long_press_size = patch.next() - long_press_module.va
    engine = pm.add_preset_keys(patch)
    patch.finish_chains()
    read = reader(patch.entry0())
    assert engine is not None
    assert [branch_target(site, read(site, 4)) for site, _, handler in pm.XL_MENU.preset_calls] == [
        engine[handler] for _, _, handler in pm.XL_MENU.preset_calls]
    for site, stock in ms.XL.select_sites:
        assert branch_target(site, read(site, 4)) != stock
    module = patch.modules[ms.XL_MODULE]
    assert struct.pack('<I', snapshot_action | 1) in read(long_press_module.va, long_press_size)
    assert branch_target(ms.XL.next_cur[0], read(ms.XL.next_cur[0], 4)) == module['snaps_next_cur']
    assert branch_target(ms.XL.prev_cur[0], read(ms.XL.prev_cur[0], 4)) == module['snaps_prev_cur']
    assert set(patch.output()) == {0, 7, 8}

    output, enabled = pm.menu_entries(load, MODS, {'HX_MORE_SNAPSHOTS': '1'}, IDS, layout=pm.XL_MENU)
    assert 'more_snapshots' in [features.name(feature) for feature in enabled]
    assert set(output) == {0, 7, 8}


@pytest.mark.firmware
def test_xl_play_tiles_append_four_numbered_snapshots():
    path = os.environ.get('HX_STOMP_XL_HXF')
    if not path:
        pytest.skip('HX_STOMP_XL_HXF is not set')
    archive = pa.load_l6ia_from_any(path)[0]
    entry7, entry8 = pa.get_entry_swapped(archive, 7), pa.get_entry_swapped(archive, 8)
    items, records, originals, variants = ms.xl_play_tiles(entry7, entry8)
    assert len(items) == len(records) == len(originals) == len(variants) == 24
    assert len(set(originals)) == 24
    updated7 = image_store.append_records(entry7, records)
    updated8 = image_store.append_items(entry8, items)
    for original, variant in zip(originals, variants):
        source = image_store.image_at(entry7, entry8, original)
        appended = image_store.image_at(updated7, updated8, variant)
        assert (appended.width, appended.height, appended.bpp) == (source.width, source.height, source.bpp)
        assert appended.item != source.item


@pytest.mark.parametrize('bank_b', [0, 1])
def test_xl_medium_tile_lookup_takes_the_bank_b_variant(m4emu, bank_b):
    originals, variants = tuple(range(0x110, 0x128)), tuple(range(0x240, 0x258))
    code, symbols = m4emu.assemble(ms.XL_MODULE, MODS, IDS,
                                   inc={'snapshots.inc': ms.snapshots_inc(originals, variants)}, layout=pm.XL_MENU)
    address, table = 0x28e60000, 0x28470000
    machine = m4emu.M4(code, address)
    machine.u8(address + symbols['snaps_data'], bank_b)
    machine.u32(table + 0x1006 * 4, originals[5])     # call() hands r6 = 0x1006 over as the tile index
    machine.reg('r12', 0x1c)
    machine.call(address + symbols['snaps_xl_play_lookup_medium'], 0x10, 0x11, table, 0x13)
    assert machine.reg('r1') == (variants[5] if bank_b else originals[5])
    assert [machine.reg(r) for r in ('r0', 'r2', 'r3', 'r12')] == [0x10, table, 0x13, 0x1c]


def test_xl_snapshot_reset_drops_bank_b_and_keeps_a_staged_file_bank(m4emu):
    code, symbols = m4emu.assemble(ms.XL_MODULE, MODS, IDS,
                                   inc={'snapshots.inc': ms.snapshots_inc()}, layout=pm.XL_MENU)
    address = 0x28e60000
    machine = m4emu.M4(code, address)
    data = address + symbols['snaps_data']
    machine.write(data, bytes([1, 1, 1, 0, 1, 1, 1, 0]))
    machine.call(address + symbols['snaps_reset'], 0x28470000, 1, 2, 3)
    assert machine.read(data, 8) == bytes([0, 0, 1, 0, 1, 1, 1, 0])


def xl_snapshot_patch(path):
    archive = pa.load_l6ia_from_any(path)[0]
    load = lambda index: pa.get_entry_swapped(archive, index)
    patch = pm.Patch(load(0), MODS, IDS, load=load, layout=pm.XL_MENU)
    patch.owner = 'more_snapshots'
    ms.apply(patch)
    pm.add_preset_keys(patch)
    patch.finish_chains()
    return patch, load


@pytest.mark.firmware
def test_xl_recalls_stay_stock_and_record_rebuilds_drop_bank_b():
    path = os.environ.get('HX_STOMP_XL_HXF')
    if not path:
        pytest.skip('HX_STOMP_XL_HXF is not set')
    patch, _ = xl_snapshot_patch(path)
    read = reader(patch.entry0())
    module = patch.modules[ms.XL_MODULE]
    for site, stock in ms.XL.recall_sites:
        assert branch_target(site, read(site, 4)) == stock
    for fn, _stock in ms.XL.rebuilds:
        stub = branch_target(fn, read(fn, 4))
        assert read(stub, 6) == bytes.fromhex('7fb5 9de80f00')     # the chain stub: push {r0-r6,lr}; ldm sp, {r0-r3}
        assert branch_target(stub + 6, read(stub + 6, 4)) == module['snaps_reset']
    assert branch_target(0x28dca876, read(0x28dca876, 4)) == module['snaps_xl_play_set']
    site, _ = ms.XL_PLAY_LOOKUP_MEDIUM
    assert branch_target(site, read(site, 4)) == module['snaps_xl_play_lookup_medium']


@pytest.mark.firmware
def test_xl_snapshot_blink_keeps_the_bank_b_tile_lit(m4emu):
    """Stock Snapshot mode's blink tick (Snapsht Mode 0, unused snapshots) sets the lit tile in both phases: both must be bank B's."""
    path = os.environ.get('HX_STOMP_XL_HXF')
    if not path:
        pytest.skip('HX_STOMP_XL_HXF is not set')
    patch, load = xl_snapshot_patch(path)
    e0 = patch.entry0()
    segments = [s for s in pa._parse_e0_segments(e0) if 0x28000000 <= s[3] < 0x29000000]
    machine = m4emu.M4(bytes(e0[segments[0][1]:segments[0][1] + segments[0][2]]), segments[0][3])
    for segment in segments[1:]:
        machine.load(segment[3], bytes(e0[segment[1]:segment[1] + segment[2]]))
    names = image_store.names(load(7))
    manager, widgets, ui = 0x28470000, 0x28480000, 0x28490000
    lit = names.index(b'Play_Snapshot2Sel')
    sets = []

    def snapsht_mode(m):
        m.u32(m.reg('r1'), 2)
        m.u32(m.reg('r1') + 4, 0)
    machine.stub(0x28e25c70, snapsht_mode)
    machine.stub(0x28d98cf8, lambda m: m.reg('r0', 1))
    machine.stub(0x28d98cb4, lambda m: m.reg('r0', ui))
    machine.stub(0x28d98c34, lambda m: m.reg('r0', manager))
    for fn in (0x28e2ae88, 0x28e2afc8, 0x28e2af10, 0x28dbb630, 0x28df6294, 0x28df6338):
        machine.stub(fn)
    machine.stub(0x28e2ade0, lambda m: sets.append(m.reg('r1')))
    machine.u8(ui + 0x41, 0)
    machine.u8(ui + 0x4d, 2)
    machine.u8(manager + ms.XL.cur, 1)
    machine.u8(patch.modules[ms.XL_MODULE]['snaps_data'], 1)
    shown = []
    for counter in (0x63, 0x4f):        # the tick before each phase: 0 lights every tile, 0x50 blanks all but the lit one
        sets.clear()
        machine.u8(widgets + 6, 0)
        machine.u32(widgets + 8, 1)
        machine.u32(widgets + 0xc, counter)
        machine.call(0x28dca644, 0, widgets)
        assert len(sets) == 4
        shown.append(sets[1])
    assert shown[0] == shown[1] != lit
    assert shown[0] >= len(names)
