#!/usr/bin/env python3
"""patch_overload.py - Overload Guard's DSP code: past 100% load the audio task gives a block away now and then, so the tasks
under it, the link to the M4 among them, keep running (docs/research/features/overload-guard.md).

usage: patch_overload.py <in .hxf | L6IA> <out .hxf | L6IA> [--donor stock.hxf]

src/sharc/overload_guard.asm goes in Block 3 where tools/block3.py places it, and the audio task's wait (the CJUMP at VISA 0x1763a7)
calls it in place of the stock wait 0x8eaf4. Nothing else enters it, so it may run at any point among build.py's DSP steps.
"""
import argparse
import hashlib
import os
import re

import block3
import nam_multi
import patch_amp as pa
import visa_dis

SHARC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'sharc')
GUARD, PROBE = 'overload_guard.asm', 'dsp_probe.asm'
# HX_LOAD_PROBE=1: a measuring build, with dsp_probe.asm at the wait in the guard's place (no block is given away), which only
# HX_DSP_PROBE=1's M4 code reads (tools/features/dsp_probe.py)
PROBE_VAR, PROBE_M4, METER_VAR = 'HX_LOAD_PROBE', 'HX_DSP_PROBE', 'HX_LOAD_METER'
FLAG = 'HX_OVERLOAD_GUARD'
HOOK = 0x1763a8                         # the audio task's CJUMP 0x8eaf4 (DB) at VISA 0x1763a7: its target's two parcels
HOOK_STOCK = (0x0008, 0xeaf4)
# (VISA short-word address, parcels, SHA-256): the audio task's loop around its wait, hook included, in the stock file
VISA = (0x1763a4, 13, '03067fcd47feb080c36fead57526d46d7f434fb128002f32b76c156039756372')
# (PM address, instructions, SHA-256): the stock wait and its return path, which ay_wait calls and returns by
WAIT = (0x8eaf4, 33, 'e02dac0bc85d36c7979ff0e97658b5d964a4224ff70f7f52fdebe6e84d7b8a1e')
WORD, TAG = 252, 0x0F5A                 # the frame word it writes, and that word's high half (src/m4/overload_guard.s)


def load_meter(env=os.environ):
    """HX_LOAD_METER=1 in the build this step runs in: the one place this tool reads it."""
    return bool(env.get(METER_VAR))


def source(env=os.environ):
    """The DSP source this step puts at the audio task's wait in the build env describes: the guard's, or the load probe's in
    its place. A build whose two sides would not meet is refused: the probe's DSP code with no M4 code to read it (the guard
    silently gone), its M4 code with the guard's DSP code (a probe that never reads), or the probe with the load meter, whose
    lines only the guard's source has."""
    probe, m4 = bool(env.get(PROBE_VAR)), bool(env.get(PROBE_M4))
    if probe and not m4:
        raise SystemExit(f'overload guard: {PROBE_VAR}=1 puts src/sharc/{PROBE} in the overload guard\'s place, and only '
                         f'{PROBE_M4}=1 reads it: set both, or neither')
    if m4 and not probe:
        raise SystemExit(f'overload guard: {PROBE_M4}=1 reads what src/sharc/{PROBE} writes, which only {PROBE_VAR}=1 '
                         f'builds: set both, or neither')
    if probe and load_meter(env):
        raise SystemExit(f'overload guard: {METER_VAR}=1 is the guard\'s own code, which {PROBE_VAR}=1 leaves out: '
                         f'drop one')
    return PROBE if probe else GUARD


def check_build(env=os.environ):
    """For build.py, before any step: the probe's inputs need the overload guard's step, which installs the source."""
    if (env.get(PROBE_VAR) or env.get(PROBE_M4)) and not env.get(FLAG):
        raise SystemExit(f'overload guard: {PROBE_VAR}=1 and {PROBE_M4}=1 need {FLAG}=1, whose build step installs the '
                         f'DSP code')
    return source(env) if env.get(FLAG) else None


def asm_src(dm, pm, meter=None):
    """meter: with the load meter's lines; left out, as this step's build has it."""
    src = open(os.path.join(SHARC, source())).read()
    if not (load_meter() if meter is None else meter):  # the load meter's lines, between //{LM and //}LM, are left out
        src = re.sub(r'//\{LM\n.*?//\}LM\n', '', src, flags=re.S)
    return src.replace('AY_DM_BASE', f'{dm:#x}').replace('AY_PM_BASE', f'{pm:#x}')


def assembled(dm, pm, meter=None):
    return pa.sasm.assemble(asm_src(dm, pm, meter), source())


def dsp_size(meter=None):
    """(data words, instructions) of the source this step installs; tools/block3.py asks with meter given, so its count never follows
    the environment of whoever asks."""
    secs, _ = assembled(nam_multi.B3, nam_multi.NW3, meter)
    return tuple(sum(len(s.words) for s in secs if s.kind == k) for k in ('dm', 'pm'))


def dsp_place():
    """(DM base, PM base) of overload_guard.asm (tools/block3.py)."""
    return block3.place(FLAG)


def check(img):
    """Fails unless the audio task's wait and the code around it are the stock file's (parse_entry2's image of Entry 2)."""
    if (img.sw.get(HOOK), img.sw.get(HOOK + 1)) != HOOK_STOCK:
        raise SystemExit(f'overload guard: VISA {HOOK:#x} does not call the stock wait (patched already?)')
    at, n, sha = VISA
    if hashlib.sha256(b''.join(img.sw.get(a, 0).to_bytes(2, 'little') for a in range(at, at + n))).hexdigest() != sha:
        raise SystemExit(f'overload guard: VISA {at:#x}..{at + n:#x} is not the stock audio task')
    at, n, sha = WAIT
    if hashlib.sha256(b''.join(img.pm.get(a, 0).to_bytes(6, 'little') for a in range(at, at + n))).hexdigest() != sha:
        raise SystemExit(f'overload guard: PM {at:#x}..{at + n:#x} is not the stock wait')


def patch_dsp(l6ia_bytes, log=print):
    """Entry 2: the DSP code at dsp_place(), and the audio task's wait calling it."""
    entries = pa.l6ia.parse(l6ia_bytes)
    e2 = l6ia_bytes[entries[2]['payload_off']: entries[2]['payload_off'] + entries[2]['payload_len']]
    check(visa_dis.parse_entry2(e2))
    dm, pm = dsp_place()
    name = source()
    log(f'[+] Entry 2: the audio task\'s wait gets src/sharc/{name}'
        + (f' ({PROBE_VAR}=1: the load probe, in the overload guard\'s place; no block is given away)' if name == PROBE
           else ' with the load meter' if load_meter() else ''))
    secs, syms = assembled(dm, pm)
    ldr = []
    for sec in secs:
        ldr += (pa.pack_init_l48 if sec.kind == 'pm' else pa.pack_init_l32)(sec.addr, sec.words)
        log(f"[+] Entry 2: {name} {len(sec.words)} {'instructions' if sec.kind == 'pm' else 'words'} @ {sec.kind.upper()} {sec.addr:#x}")
    target = syms['AY_WAIT']
    assert target < 1 << 24
    ldr += [3, 2, HOOK, target]         # tag 3: the even parcel in the high half (visa_dis.parse_entry2)
    log(f'[+] Entry 2: the audio task\'s wait (VISA {HOOK - 1:#x}) calls {target:#x}')
    new, _, _ = pa.l6ia.rebuild_archive(l6ia_bytes, {2: pa.l6ia.swap32(pa.inject_sharc_ldr_blocks(e2, ldr))})
    return new


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('input', help='.hxf or L6IA')
    ap.add_argument('output')
    ap.add_argument('--donor', help='Stock .hxf of the unit, when input is a raw L6IA and output a .hxf')
    a = ap.parse_args()
    data, is_hxf = pa.load_l6ia_from_any(a.input)
    pa.save_l6ia_to_any(patch_dsp(data), a.output, donor_hxf=a.input if is_hxf else a.donor)
    print(f'[+] Wrote {a.output}')


if __name__ == '__main__':
    main()
