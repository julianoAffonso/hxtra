#!/usr/bin/env python3
"""load_sweep.py OUT.csv TEMPLATE.json [first [count]] - each stock model's real load against its declared cost, on a measuring build
(HX_DSP_PROBE=1 with HX_LOAD_PROBE=1) running on the unit. For each model of the Static Model Table that a factory preset
holds (hx_ctl takes its kind and knob values from there): TEMPLATE (hx_ctl.py get-preset's JSON of a preset with no split,
its cells emptied here) with that one block on path A's first cell is
written to the edit buffer, read back, and the audio task's busy share is measured (tools/hx_probe.py). The empty preset is
measured again every 20 models. Nothing is saved to the unit. No signal is played: a model whose load follows its input is
measured at rest. Needs HX_STOMP_HXF."""
import csv
import json
import os
import struct
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, 'tools'), os.path.join(ROOT, 'tools', 'sharc'), os.path.join(ROOT, 'tools', 'features'),
                os.path.join(ROOT, 'tests')]
import hx_ctl
import hx_probe
import patch_amp as pa
from real_names import strings

SETTLE, SECONDS = 1.0, 1.0


def models():
    """[(preset_id, declared cost, internal name)] of the stock Static Model Table, by preset_id."""
    l6, _ = pa.load_l6ia_from_any(os.environ['HX_STOMP_HXF'])
    ents = pa.l6ia.parse(l6)
    e0 = bytearray(pa.get_entry_swapped(l6, 0)) if hasattr(pa, 'get_entry_swapped') else None
    from firmware import stock_e0
    e0 = bytearray(stock_e0())
    segs = pa._parse_e0_segments(e0)
    A = pa.e0_device(segs)

    def vread(va, n):
        fo = pa._e0_vaddr_to_foff(segs, va, n)
        return bytes(e0[fo:fo + n])
    base = struct.unpack('<I', vread(A.TAB1_BASE_PTRS[0], 4))[0]
    _, n = pa._decode_thumb_movw(vread(A.TAB1_CNT_INSN, 4))
    raw = l6[ents[3]['payload_off']:ents[3]['payload_off'] + ents[3]['payload_len']]
    names = strings(pa.l6ia.swap32(raw + b'\0' * (-len(raw) % 4)))
    rows = [struct.unpack_from('<IHHI', vread(base + 12 * i, 12)) for i in range(n)]
    return sorted((pid, cost, names[ni]) for ni, pid, _, cost in rows)


def empty(sec):
    bl = hx_ctl.blocks(sec)
    for i in hx_ctl.PATH_A_SLOTS + hx_ctl.PATH_B_SLOTS:
        bl[i] = {19: hx_ctl.EMPTY_TYPE, 20: None}


def main():
    out = sys.argv[1]
    j = json.load(open(sys.argv[2]))
    magic, template = j.get('magic', 'l6-helix\0'), hx_ctl.from_json(j['preset'])
    first = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    count = int(sys.argv[4]) if len(sys.argv) > 4 else 10 ** 6
    todo = models()[first:first + count]
    new = not os.path.exists(out)
    with hx_ctl.HxCtl(timeout=8.0) as ctl, open(out, 'a', newline='') as f:
        w = csv.writer(f)
        if new:
            w.writerow(['preset_id', 'name', 'declared', 'busy', 'load_word', 'empty_busy', 'note'])
        empty(template)
        base = None
        for k, (pid, cost, name) in enumerate(todo):
            if k % 20 == 0:
                ctl.set_preset_blob(hx_ctl.encode_preset(magic, template), settle=SETTLE)
                base = hx_probe.load(ctl, SECONDS)[0]
                print('empty preset: %.2f%%' % (100 * base), flush=True)
            sec = hx_ctl.decode_preset(hx_ctl.encode_preset(magic, template))[1]
            try:
                hx_ctl.set_model(sec, 0, 0, pid)
            except hx_ctl.HxError as e:
                w.writerow([pid, name, cost, '', '', '%.4f' % base, 'not placed: %s' % str(e)[:60]])
                continue
            try:
                ctl.set_preset_blob(hx_ctl.encode_preset(magic, sec), settle=SETTLE)
                got = [b['model_id'] for b in hx_ctl.summarize(ctl.get_preset()[1])]
                if got != [pid]:
                    w.writerow([pid, name, cost, '', '', '%.4f' % base, 'read back %s' % got])
                    print('%4d %-40s read back %s' % (pid, name, got), flush=True)
                    continue
                share, _, word, _ = hx_probe.load(ctl, SECONDS)
            except hx_ctl.HxError as e:
                w.writerow([pid, name, cost, '', '', '%.4f' % base, 'unit: %s' % str(e)[:60]])
                f.flush()
                print('%4d %-40s UNIT ERROR %s' % (pid, name, str(e)[:70]), flush=True)
                break
            w.writerow([pid, name, cost, '%.4f' % share, '%#x' % word, '%.4f' % base, ''])
            f.flush()
            print('%4d %-40s declared %5.2f%%  measured %5.2f%% over empty  (busy %.2f%%)'
                  % (pid, name, cost / 100, 100 * (share - base), 100 * share), flush=True)


if __name__ == '__main__':
    main()
