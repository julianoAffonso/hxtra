#!/usr/bin/env python3
"""patch_iometer.py - the I/O meters' DSP code: input and Main output peaks and K-weighted sums sent to the M4 (docs/research/features/io-meters.md).

usage: patch_iometer.py <in .hxf | L6IA> <out .hxf | L6IA> [--donor stock.hxf]

src/sharc/io_meter.asm goes in Block 3 where tools/block3.py places it; the process entries of 0x2aac, 0x2390 and 0x261a enter it
and it hands on to what they held (stock or another feature's wrapper), so build.py runs it after tools/patch_diblend.py. The
Level gain 0x80's control function enters its CTRL_80, outermost, which takes the K filter's switch out of USB Input Trim.
"""
import argparse
import os

import block3
import nam_multi
import patch_amp as pa
from features import io_meter as io
from patch_diblend import registry_row

ASM = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'sharc', 'io_meter.asm')
FLAG = 'HX_IO_METER'
USB_OUT, USB_OUT_PROC = 0x2aac, 0x8ce11  # USB out's writer and its stock process code
METER, METER_PROC = 0x2390, 0x8da6a     # the meter and its stock process code
BUS, BUS_PROC = 0x261a, 0x8d88a         # the stereo bus reader and its stock process code
GAIN, GAIN_CTRL = 0x80, 0x60f3e2        # the Level gain and its stock control function: the K filter's switch comes through it
WRAPS = ((USB_OUT, 'NEXT_2AAC', USB_OUT_PROC, 'ENTRY_2AAC'), (METER, 'NEXT_2390', METER_PROC, 'ENTRY_2390'),
         (BUS, 'NEXT_261A', BUS_PROC, 'ENTRY_261A'))
WORDS = range(219, 225)                 # the frame words it writes: tag and window count, peaks, check, K-weighted sums
TAG = 0x4E


def dsp_asm(dm, pm, nexts=None, next_ctrl=GAIN_CTRL):
    """io_meter.asm with its data at dm, its code at pm, each wrapper handing on to nexts[primitive] (default: stock), and
    CTRL_80 to next_ctrl."""
    src = open(ASM).read().replace('IO_DM_BASE', f'{dm:#x}').replace('IO_PM_BASE', f'{pm:#x}')
    src = ''.join(f'.equ {k}, {io.f32(v):#x}\n' for k, v in io.kw_constants().items()) + src
    for rid, name, stock, _ in WRAPS:
        line = f'.equ {name}, {stock:#x}'
        assert line in src, line
        src = src.replace(line, f'.equ {name}, {(nexts or {}).get(rid, stock):#x}')
    line = f'.equ NEXT_CTRL_80, {GAIN_CTRL:#x}'
    assert line in src, line
    return src.replace(line, f'.equ NEXT_CTRL_80, {next_ctrl:#x}')


def dsp_size():
    """(data words, instructions) of io_meter.asm."""
    secs, _ = pa.sasm.assemble(dsp_asm(nam_multi.B3, nam_multi.NW3), 'io_meter.asm')
    pm = [s for s in secs if s.kind == 'pm']
    return sum(len(s.words) for s in secs if s.kind == 'dm'), max(s.addr + len(s.words) for s in pm) - min(s.addr for s in pm)


def dsp_place():
    """(DM base, PM base) of io_meter.asm (tools/block3.py)."""
    return block3.place(FLAG)


def patch_dsp(l6ia_bytes, log=print):
    """Entry 2: the DSP code at dsp_place(), and the process entries of 0x2aac, 0x2390 and 0x261a and 0x80's control function
    entering it."""
    entries = pa.l6ia.parse(l6ia_bytes)
    e2 = l6ia_bytes[entries[2]['payload_off']: entries[2]['payload_off'] + entries[2]['payload_len']]
    rows = {rid: registry_row(e2, rid) for rid, *_ in WRAPS}
    gain_at, gain = registry_row(e2, GAIN)
    dm, pm = dsp_place()
    secs, syms = pa.sasm.assemble(dsp_asm(dm, pm, {rid: row[5] for rid, (_, row) in rows.items()}, gain[4]), 'io_meter.asm')
    ldr = []
    for sec in secs:
        ldr += (pa.pack_init_l48 if sec.kind == 'pm' else pa.pack_init_l32)(sec.addr, sec.words)
        log(f"[+] Entry 2: I/O meters {len(sec.words)} {'instructions' if sec.kind == 'pm' else 'words'} @ {sec.kind.upper()} {sec.addr:#x}")
    for rid, _, _, entry in WRAPS:
        addr, row = rows[rid]
        if row[5] == syms[entry]:
            raise SystemExit(f'{rid:#x}: entered by the I/O meters already')
        log(f"[+] Entry 2: {rid:#x} now enters {syms[entry]:#x}, which hands on to {row[5]:#x}")
        ldr += pa.pack_init_l32(addr, row[:5] + [syms[entry]] + row[6:])
    if gain[4] == syms['CTRL_80']:
        raise SystemExit("0x80's control function is the I/O meters' already")
    log(f"[+] Entry 2: 0x80's control function now {syms['CTRL_80']:#x}, which hands on to {gain[4]:#x}")
    ldr += pa.pack_init_l32(gain_at, gain[:4] + [syms['CTRL_80']] + gain[5:])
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
