#!/usr/bin/env python3
"""patch_bass.py - the Bassist block: guitar in, one bass voice an octave down, out (TRIAL; tools/suboct/CHAIN.md).

usage: patch_bass.py <in .hxf | L6IA> <out .hxf | L6IA> [--donor stock.hxf]

Run where build.py runs tools/patch_hold_sustain.py (HX_BASS_VOICE=1). It adds the model Pitch/Synth > Mono > Bassist (Entries 0, 3, 4; preset ID 383) on the mono effect
host, with the knobs Voice, Tone, Body, Range and Level, and On, hidden, which the block's on/off drives: as Hold Sustain's, the block is of kind 24, never bypassed, and is silent
when off, so that the guitar never goes down the bass's path. Its kernel (tools/suboct/block) goes into Entry 2 packed, with the routine that opens it (pack.py), at the bottom of
Block 3's room, which the features of tools/block3.py fill from the top. It fits beside one NAM slot.
After power-up the first Bassist is silent for 0.4 s while it opens.
With HX_BASSIST_LEVEL=1 the kernel has its level stage (tools/suboct/block/level.py): soft playing comes out nearly as loud as hard. Without it the
block fades as the player plays softer.
"""
import argparse
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, 'sharc'), os.path.join(HERE, 'suboct', 'block')]

import block3
import fx_block
import kit_patch_amp as kit
import l6ia
import pack
import patch_amp as pa
import patch_comp

NAME, DISPLAY = 'HD2_PitchBassistMono', 'Bassist'
PRESET_ID = 383
# What the Bassist declares, in hundredths of a per cent. Read on HXtra + HXpad 1.6 on an HX Stomp (2027-01-01, command 0x36,
# whole per cents, I/O Number Off, a guitar take playing): a preset with no block 19.00; the Bassist, mono, in all five voices
# with Body 5 and Moog with Body 10, knobs still, 25.83 (6.8 over); Tone moving all the time while it played, 27 (8 over,
# measured on Precision). Nothing playing: 25 still, 26 with Tone moving.
DSP_COST = 800
# Without real costs the stock check has one limit, 9000, for a block added and for a preset that loads: a preset saved near it
# would open with no blocks were the Bassist counted higher. That build declares what 1.6 did.
DSP_COST_STOCK_CHECK = 690
CLONE, CATEGORY, HOST = 'L6SPB_PolyPitch', 8, 'HD2_VolPanVolMono'
INSTANCE = {'dm_words': 544, 'pm_words': 0x0d, 'sdram_words': 0}
REGISTRY = (0x611e90, 0, 0x611ef4, 0x611ddd)            # as tools/patch_hold_sustain.py's
VOICES = ('Precision', 'Jazz', 'Hofner', 'Acoustic', 'Moog')
# (slot, name, pid, type, min, max, default, meta); types: 3 float, 2 int, 1 bool
PARAMS = ((1, 'Voice', 5, 2, 0, 4, 0, [('displayType', 'list')] + [(str(i), v) for i, v in enumerate(VOICES)]),
          (2, 'Tone', 8, 3, 0.0, 10.0, 5.0, []),
          (3, 'Body', 7, 3, 0.0, 10.0, 5.0, []),
          (4, 'Range', 6, 3, 0.0, 10.0, 10.0, []),
          (5, 'Level', 9, 3, -60.0, 12.0, 0.0, [('displayType', 'db')]),
          (6, 'On', 10, 1, 0, 0, 1, [('false', 'Off'), ('true', 'On'), ('followEnable', 'true')]))
SHOWN = 5


def declared(env=os.environ):
    """The Bassist's cost in the build env describes: src/m4/real_costs.s lets a preset that loads count over the limit."""
    return DSP_COST if env.get('HX_REAL_COSTS') else DSP_COST_STOCK_CHECK


def params():
    out = []
    for slot, name, pid, ty, mn, mx, dflt, meta in PARAMS:
        w = kit.f2u if ty == 3 else (lambda v: int(v) & 0xffffffff)
        raw = [0, 0, 0, ty, slot, w(mn), w(mx), w(dflt)]
        out.append({'slot': slot, 'pid': pid, 'name': name, 'type': ty, 'op': kit.NAM_INPUT_OP[ty], 'raw': raw,
                    'meta': [(k, 7, v) for k, v in [('displayName', name)] + meta], 'state': name + 'State', 'default_word': raw[7]})
    return out


def region():
    """[lo, hi): the words of the room below the other features' code."""
    s, on = block3.slots(), block3.on()
    lo, hi = block3.room(s)
    return lo, hi - sum(block3.cost(f, on, block3.options()) if hasattr(block3, 'options') else block3.cost(f, on) for f in on)


def kernel_ldr(prim, log=print):
    lo, hi = region()
    secs, entry, f = pack.plan(lo, hi)
    ldr = []
    for kind, addr, words in secs:
        ldr += (pa.pack_init_l48 if kind == 'pm' else pa.pack_init_l32)(addr, words)
    ldr += pa.pack_init_l32(prim[1], [prim[0], *REGISTRY, entry, 0x91, 0x0d])
    log(f"[+] Entry 2: Bassist {len(f['words'])} words packed into {f['packed']}, opener {f['opener']} instructions @ {entry:#x}, in {lo:#x}..{hi:#x}; {4 * len(ldr)} bytes")
    return ldr


def add_bass(data, log=print, home=True):
    e0, e3, e4 = (kit.get_entry_swapped(data, i) for i in (0, 3, 4))
    info = kit.parse_entry3_full(e3)
    prim, src, ps, hm = fx_block.free_prim(data), kit.find_model(info, CLONE), params(), kit.find_model(info, HOST)
    w4 = struct.unpack('<%dI' % (len(e4) // 4), e4)
    assert kit.FX_HOST_COMPOSITES[kit.entry4_blob.top_type(kit.entry4_blob.blob(w4, hm['blob_index']))] == 1
    kit.fx_source_check(e0, src, CATEGORY, 1)
    new_e4, blob, comp = kit.add_model_entry4(e4, hm['blob_index'], ps, prim[0], INSTANCE, fx=True)
    new_e3, model_id, _ = kit.add_model_entry3(e3, src, NAME, DISPLAY, blob, ps, drop_meta=kit.FX_MODEL_META_DROP)
    m = kit.parse_entry3_full(new_e3)['models'][model_id]
    assert [(p['name'], p['slot'], p['type']) for p in m['params']] == [(p['name'], p['slot'], p['type']) for p in ps]
    assert not kit.pmap_slots_without_param(new_e4, blob, m['params'])
    if home:
        new_e3, _ = patch_comp.e3_add_strings(new_e3, [], home=True)
    new_e0, pid, cost, _ = kit.add_model_entry0(e0, src['words'][2], m['words'][2], DISPLAY, preset_id=PRESET_ID, dsp_cost=declared(),
                                                n_params=len(ps), shown=SHOWN, follow_enable=True, fx=True)
    log(f"[+] {NAME} = model {model_id}, blob {blob}, composite {comp:#x}, primitive {prim[0]:#x}, preset ID {pid}, cost {cost}; Entry 3 {len(new_e3):#x} bytes")
    e = l6ia.parse(data)[2]
    e2, _ = kit.expand_sharc_blob0_buffer(data[e['payload_off']: e['payload_off'] + e['payload_len']])
    e2 = pa.inject_sharc_ldr_blocks(e2, kernel_ldr(prim, log))
    log(f"[+] Entry 2: {len(e2)} of {block3.ENTRY2_MAX} bytes so far")
    out, _, _ = l6ia.rebuild_archive(data, {0: bytes(new_e0), 2: l6ia.swap32(e2), 3: new_e3, 4: new_e4})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('input')
    ap.add_argument('output')
    ap.add_argument('--donor')
    a = ap.parse_args()
    data, is_hxf = kit.load_l6ia_from_any(a.input)
    kit.save_l6ia_to_any(add_bass(data), a.output, donor_hxf=a.input if is_hxf else a.donor)
    print(f"[+] Wrote {a.output}")


if __name__ == '__main__':
    main()
