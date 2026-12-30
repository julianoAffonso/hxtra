#!/usr/bin/env python3
"""patch_bassist.py - the Bassist block: guitar in, one bass voice an octave down, out.

usage: patch_bassist.py <in .hxf | L6IA> <out .hxf | L6IA> [--donor stock.hxf]

Run after tools/patch_hold_sustain.py, whose primitive is fixed, and before tools/patch_midi.py, tools/patch_phones.py (they take
the free primitives after its own) and the tools that add knobs (build.py does it for HX_BASSIST=1 builds; HX Stomp only).
It adds:
  - the model Pitch/Synth > Mono > Bassist (Entries 0, 3, 4; preset ID 383): a copy of the mono effect host whose one member is
    the next free primitive (tools/fx_block.py free_prim), with the knobs Voice, Tone, Body, Range and Level (pids 5, 8, 7, 6, 9)
    and On (pid 10), hidden, which the block's on/off drives as the stock Feedbacker's Enable. Its browser item is Poly Pitch's,
    block kind 24, so turning the block off does not bypass the kernel: it goes silent instead, so that the guitar never goes
    down the bass's path (the block is meant for one side of a split);
  - the kernel src/sharc/bassist.asm (made by tools/bassist/kernel.py), in Entry 2 packed, with the routine that opens it
    (tools/sharc/sharc_pack.py), in the Block 3 room tools/block3.py gives it: ROOM words, at the bottom of which the kernel
    opens over its packed words, two instructions a call. After power-up the first Bassist is silent for 0.34 s while it opens.
With HX_BASSIST_LEVEL=1 the kernel is src/sharc/bassist_level.asm: the same with a level stage (tools/bassist/level.py), with
which soft playing comes out nearly as loud. It takes the same words of Block 3 (its coder's table is smaller: 2,250 words for
2,700) and more bytes of Entry 2, so fewer selections of DSP features fit beside it.
Entry 3's string section then goes back to its stock place, as after Hold Sustain; with HX_MIDI_BLOCK or HX_PHONES_BLOCK it stays
at the tail for their add-models to grow in place (a move home here and a copy to the tail again would pass Entry 3's partition).
"""
import argparse
import os
import struct
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
sys.path.insert(0, os.path.join(SCRIPT_DIR, 'sharc'))

import block3
import fx_block
import kit_patch_amp as kit
from features import bassist as feature
import l6ia
import patch_amp as pa
import patch_comp
import sharc_pack

FLAG = 'HX_BASSIST'
ASM = os.path.join(SCRIPT_DIR, '..', 'src', 'sharc', 'bassist.asm')
LEVEL_FLAG = 'HX_BASSIST_LEVEL'
LEVEL_ASM = os.path.join(SCRIPT_DIR, '..', 'src', 'sharc', 'bassist_level.asm')
LEVEL_TABLE = 2250                  # the coder's table with the level stage: with sharc_pack.SLOTS the two don't fit ROOM
NAME, DISPLAY = 'HD2_PitchBassistMono', 'Bassist'
PRESET_ID = feature.PRESET_ID      # 383
DSP_COST = 590                      # 5.9%: the load meter on the unit, the guitar playing, 18.15% empty and 24.0% with the block
CLONE = 'L6SPB_PolyPitch'           # Pitch/Synth > Mono, block kind 24: never bypassed, as Feedbacker and Poly Sustain
CATEGORY = 8                        # Pitch/Synth
HOST = 'HD2_VolPanVolMono'
INSTANCE = {'dm_words': 520, 'pm_words': 0x0d, 'sdram_words': 0}    # the kernel's instance is 517 words
LEVEL_INSTANCE = {**INSTANCE, 'dm_words': 544}                              # with the level stage, 543
REGISTRY = (0x611e90, 0, 0x611ef4, 0x611ddd)    # a hooked primitive's init, 0, ? and control function (the generic store:
#                                                 pid p into DM(p, I0)), as tools/patch_hold_sustain.py's
# The words of Block 3 the packed kernel takes, at the bottom of the room beside 1 NAM slot or none (sharc_pack.plan needs 6,118
# at most): the kernel as it opens (3,045), the packed words over its end, the coder's 2,700-word table and the opener.
# tests/test_bassist.py checks it. With the level stage the table is LEVEL_TABLE words.
ROOM = 6150
VOICES = ('Precision', 'Jazz', 'Hofner', 'Acoustic', 'Moog')
# (slot, name, pid, type, min, max, default, meta) by display order, On last and hidden. Types: 3 float, 2 int, 1 bool.
PARAMS = ((1, 'Voice', 5, 2, 0, len(VOICES) - 1, 0, [('displayType', 'list')] + [(str(i), v) for i, v in enumerate(VOICES)]),
          (2, 'Tone', 8, 3, 0.0, 10.0, 5.0, []),
          (3, 'Body', 7, 3, 0.0, 10.0, 5.0, []),
          (4, 'Range', 6, 3, 0.0, 10.0, 10.0, []),
          (5, 'Level', 9, 3, -60.0, 12.0, 0.0, [('displayType', 'db')]),
          (6, 'On', 10, 1, 0, 0, 1, [('false', 'Off'), ('true', 'On'), ('followEnable', 'true')]))
SHOWN = 5                           # Table 2's displayParamCount: On is not shown


def word(ty, v):
    return kit.f2u(v) if ty == 3 else int(v) & 0xffffffff


def bassist_params():
    """PARAMS as the kit's add_model_entry3 and add_model_entry4 take them (kit.nam_params' form)."""
    out = []
    for slot, name, pid, ty, mn, mx, dflt, meta in PARAMS:
        raw = [0, 0, 0, ty, slot, word(ty, mn), word(ty, mx), word(ty, dflt)]
        out.append({'slot': slot, 'pid': pid, 'name': name, 'type': ty, 'op': kit.NAM_INPUT_OP[ty], 'raw': raw,
                    'meta': [(k, 7, v) for k, v in [('displayName', name)] + meta], 'state': name + 'State',
                    'default_word': raw[7]})
    return out


def with_level(env=os.environ):
    return bool(env.get(LEVEL_FLAG))


def source(level=False):
    return open(LEVEL_ASM if level else ASM).read()


def dsp_size():
    """(data words, instructions) of the room tools/block3.py gives the block: one run of ROOM words, which sharc_pack.plan
    lays out itself."""
    return ROOM, 0


def dsp_place():
    """[lo, hi): the block's words of Block 3, at the bottom of the room (tools/block3.py BOTTOM)."""
    lo, pm = block3.place(FLAG)
    return lo, block3.nw(pm)


def kernel_ldr(prim, log=print, level=False):
    """The LDR blocks of the packed kernel and its opener in dsp_place(), and of the registry record of the primitive prim, its
    process function the opener."""
    lo, hi = dsp_place()
    secs, entry, facts = sharc_pack.plan(source(level), lo, hi, LEVEL_TABLE if level else sharc_pack.SLOTS)
    ldr = []
    for kind, addr, words in secs:
        ldr += (pa.pack_init_l48 if kind == 'pm' else pa.pack_init_l32)(addr, words)
    ldr += pa.pack_init_l32(prim[1], [prim[0], *REGISTRY, entry, 0x91, 0x0d])
    log(f"[+] Entry 2: Bassist{' with the level stage' * level}, {len(facts['words'])} words packed into {facts['packed']}, opener {facts['opener']} "
        f"instructions, in {lo:#x}..{hi:#x}; {4 * len(ldr)} bytes")
    log(f"[+] Entry 2: primitive {prim[0]:#06x} @ {prim[1]:#x} -> opener {entry:#x}")
    return ldr, entry


def add_bassist(l6ia_bytes, log=print, home=True, level=None):
    """The Bassist model and its kernel; home=False leaves Entry 3's strings and model table at the tail for the next add-model.
    level: with the level stage (None: as HX_BASSIST_LEVEL says). Returns (new l6ia bytes, info dict)."""
    level = with_level() if level is None else level
    e0, e3, e4 = (kit.get_entry_swapped(l6ia_bytes, i) for i in (0, 3, 4))
    info = kit.parse_entry3_full(e3)
    if any(m['name'] == NAME for m in info['models']):
        raise SystemExit(f'{NAME} is already in this image')
    prim = fx_block.free_prim(l6ia_bytes)
    src = kit.find_model(info, CLONE)
    params = bassist_params()

    hm = kit.find_model(info, HOST)
    w4 = struct.unpack('<%dI' % (len(e4) // 4), e4)
    width = kit.FX_HOST_COMPOSITES[kit.entry4_blob.top_type(kit.entry4_blob.blob(w4, hm['blob_index']))]
    assert width == 1
    kit.fx_source_check(e0, src, CATEGORY, width)
    new_e4, blob, comp = kit.add_model_entry4(e4, hm['blob_index'], params, prim[0], LEVEL_INSTANCE if level else INSTANCE, fx=True)
    log(f"[+] Entry 4: Bassist blob {blob} on composite {comp:#x} (primitive {prim[0]:#06x})")

    new_e3, model_id, _ = kit.add_model_entry3(e3, src, NAME, DISPLAY, blob, params, drop_meta=kit.FX_MODEL_META_DROP)
    m = kit.parse_entry3_full(new_e3)['models'][model_id]
    assert [(p['name'], p['slot'], p['type']) for p in m['params']] == [(p['name'], p['slot'], p['type']) for p in params]
    orphans = kit.pmap_slots_without_param(new_e4, blob, m['params'])
    assert not orphans, orphans
    if home:
        new_e3, _ = patch_comp.e3_add_strings(new_e3, [], home=True)
    log(f"[+] Entry 3: {NAME} ({DISPLAY}) = model {model_id}, blob {blob}; {len(new_e3):#x} bytes")

    new_e0, pid, cost, _ = kit.add_model_entry0(
        e0, src['words'][2], m['words'][2], DISPLAY, preset_id=PRESET_ID, dsp_cost=DSP_COST,
        n_params=len(params), shown=SHOWN, follow_enable=True, fx=True)
    assert pid == PRESET_ID, (pid, PRESET_ID)
    log(f"[+] Entry 0: preset_id {pid}, dsp_cost {cost}, Pitch/Synth > Mono")

    entries = l6ia.parse(l6ia_bytes)
    e2_raw = l6ia_bytes[entries[2]['payload_off']: entries[2]['payload_off'] + entries[2]['payload_len']]
    e2_raw, _ = kit.expand_sharc_blob0_buffer(e2_raw)
    ldr, entry = kernel_ldr(prim, log, level)
    e2_raw = pa.inject_sharc_ldr_blocks(e2_raw, ldr)
    out, _, _ = l6ia.rebuild_archive(l6ia_bytes, {0: bytes(new_e0), 2: l6ia.swap32(e2_raw), 3: new_e3, 4: new_e4})
    return out, {'model_id': model_id, 'blob': blob, 'composite': comp, 'preset_id': pid, 'prim': prim, 'entry': entry,
                 'place': dsp_place(), 'params': params}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('input')
    ap.add_argument('output')
    ap.add_argument('--donor', help='Stock .hxf of the unit, when input is a raw L6IA and output a .hxf')
    args = ap.parse_args()
    l6ia_bytes, is_hxf = kit.load_l6ia_from_any(args.input)
    out, _ = add_bassist(l6ia_bytes, home=not (os.environ.get('HX_MIDI_BLOCK') or os.environ.get('HX_PHONES_BLOCK')))
    kit.save_l6ia_to_any(out, args.output, donor_hxf=args.input if is_hxf else args.donor)
    print(f"[+] Wrote {args.output}")


if __name__ == '__main__':
    main()
