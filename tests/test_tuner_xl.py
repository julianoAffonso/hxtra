"""XL tuner control hooks against stock firmware."""
import os
import struct

import pytest

import features
import image_store
import patch_amp as pa
import patch_menu as pm
import setting_ids
from features import label_color, splash, tuner
from firmware import branch_target, reader
from test_tuner import Page, CODE, VIEW, LETTERS, LETTER_WIDGET, SHARP, FLATS, NOTES, VIRT_SET

MODS = features.load()
IDS = setting_ids.by_name()


class XLPage(Page):
    def __init__(self, m4emu):
        code, sym = m4emu.assemble('src/m4/tuner_xl.s', MODS, IDS, VIRT_SET,
                                    inc={'tuner_label.inc': tuner.xl_label_inc(),
                                         'tuner_sharp.inc': tuner.sharp_inc(SHARP)}, layout=pm.XL_MENU)
        self.at = {k: CODE + v for k, v in sym.items()}
        self.m = m = m4emu.M4(code, CODE)
        self.settings, self.written, self.steps, self.guard = {}, [], 0, 0
        m.stub(pm.XL_MENU.get, self._get)
        m.stub(VIRT_SET, self._set)
        m.stub(tuner.XL.steps, lambda m: m.reg('r0', self.steps))
        for fn in (tuner.XL.paint, tuner.XL.show, tuner.XL.value_text, tuner.XL.position, tuner.XL.label,
                   *(fn for fn, _ in tuner.XL.knob_colours)):
            m.stub(fn)
        m.stub(tuner.XL_NOTE_READ + 4, code=struct.pack('<H', 0xbd30))
        m.stub(tuner.XL_SET_IMAGE, lambda m: m.u32(m.reg('r0'), m.reg('r1')))
        m.write(tuner.XL_FLATS, bytes(FLATS))
        m.write(LETTERS, struct.pack('<12I', *range(100, 112)))
        m.u32(tuner.XL_ACCIDENTAL, tuner.TUNER_FLAT)
        m.u32(tuner.XL_LAST_NOTE, 57)
        self.page(tuner.PAGE)

    def note(self, n):
        self.m.call(self.via(self.at['tuner_note'], 0xb530, 0x460d), LETTER_WIDGET, n, LETTERS)
        (widget, letter, *_), = self.m.calls(tuner.XL_NOTE_READ + 4)[-1:]
        assert widget == LETTER_WIDGET
        return letter - 100


def test_xl_note_names_switch_and_restore_the_flat(m4emu):
    t = XLPage(m4emu)
    assert [t.note(n) for n in range(12)] == list(range(12))
    t.settings[NOTES] = 1
    assert [t.note(n) for n in range(12)] == [0, 0, 2, 2, 4, 5, 5, 7, 7, 9, 9, 11]
    t.settings[NOTES] = 0
    assert t.note(1) == 1
    assert [args[:2] for args in t.m.calls(tuner.XL_SET_IMAGE)] == [
        (tuner.XL_ACCIDENTAL, SHARP), (tuner.XL_ACCIDENTAL, tuner.TUNER_FLAT)]


def test_xl_notes_knob_repaints_and_resets(m4emu):
    t = XLPage(m4emu)
    assert t.turn(2, 1) == 1
    assert t.settings[NOTES] == 1
    assert t.m.u32(tuner.XL_LAST_NOTE) == 0xffffffff
    t.m.u32(tuner.XL_LAST_NOTE, 57)
    assert t.press(2) == 1
    assert t.settings[NOTES] == 0
    assert t.m.u32(tuner.XL_LAST_NOTE) == 0xffffffff


def test_xl_paints_the_notes_knob(m4emu):
    t = XLPage(m4emu)
    t.m.call(t.at['tuner_paint'], VIEW)
    assert [args[:2] for args in t.m.calls(tuner.XL.show)] == [(0, 1), (1, 1), (2, 1)]
    labels = [t.m.read(args[1], 16).split(b'\0')[0] for args in t.m.calls(tuner.XL.label)]
    assert labels == [b'Activate', b'Lock', b'Notes']
    values = [t.m.read(args[1], 16).split(b'\0')[0] for args in t.m.calls(tuner.XL.value_text)]
    assert values == [b'Hold', b'Off', b'Flats']


@pytest.mark.firmware
def test_xl_tuner_hooks_and_three_settings_match_stock(monkeypatch):
    path = os.environ.get('HX_STOMP_XL_HXF')
    if not path:
        pytest.skip('HX_STOMP_XL_HXF is not set')
    archive = pa.load_l6ia_from_any(path)[0]
    load = lambda index: pa.get_entry_swapped(archive, index)
    stock = reader(load(0))
    tuner_name = struct.unpack('<I', stock(0x28e2b4d4, 4))[0]
    assert stock(tuner_name, 13) == b'gTunerViewID\0'
    assert branch_target(0x28dda198, stock(0x28dda198, 4)) == tuner.XL.request
    assert stock(tuner.XL.tap_site, 4) == pm.thumb_bw(tuner.XL.tap_site, tuner.XL.tap_core)
    assert tuner.XL_SETTINGS == tuner.SETTINGS
    assert stock(tuner.XL_NOTE_READ, 4) == tuner.NOTE_READ_STOCK
    assert branch_target(tuner.XL_NOTE_READ + 4, stock(tuner.XL_NOTE_READ + 4, 4)) == tuner.XL_SET_IMAGE
    assert stock(tuner.XL_FLATS, len(FLATS)) == bytes(FLATS)

    placed, original = {}, pm.Patch.module

    def module(self, path, inc=None):
        placed[path] = (original(self, path, inc), inc)
        return placed[path][0]

    monkeypatch.setattr(pm.Patch, 'module', module)
    entries, enabled = pm.menu_entries(load, [label_color, tuner, splash],
                                       {'HX_TUNER': '1', 'HX_LABEL_COLOR': '1'}, IDS, layout=pm.XL_MENU)
    assert tuner in enabled and label_color in enabled
    read = reader(entries[0])
    for site in (tuner.XL.tap_site, tuner.XL.turn, *tuner.XL.reset_sites, tuner.XL.paint_switch,
                 tuner.XL.next_read, tuner.XL.prev_read, tuner.XL.page_store, tuner.XL.dots_read, tuner.XL_NOTE_READ):
        assert branch_target(site, read(site, 4)) >= pm.XL_MENU.base
    assert read(tuner.XL.page_dots, 2) == bytes([tuner.PAGES, 0x20])
    m, inc = placed['src/m4/tuner_xl.s']
    assert branch_target(tuner.XL_NOTE_READ, read(tuner.XL_NOTE_READ, 4)) == m['tuner_note']
    e7, e8 = entries[7], entries[8]
    stock_count = struct.unpack_from('<I', load(7), 0x18)[0]
    sharps = [i for i in range(stock_count, struct.unpack_from('<I', e7, 0x18)[0])
              if (lambda im: (im.width, im.height, e8[im.offset:im.offset + im.length]))(image_store.image_at(e7, e8, i))
              == (10, 28, tuner.sharp_pixels())]
    assert len(sharps) == 1 and inc['tuner_sharp.inc'] == tuner.sharp_inc(sharps[0])
    assert pa._encode_thumb_movw(1, sharps[0]) in read(m.va, m.symbols['knob_get'])
    disabled, _ = pm.menu_entries(load, [label_color, tuner, splash], {}, IDS, layout=pm.XL_MENU)
    assert reader(disabled[0])(tuner.XL_NOTE_READ, 4) == tuner.NOTE_READ_STOCK
