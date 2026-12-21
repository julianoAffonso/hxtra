#!/usr/bin/env python3
"""model_loads.py SWEEP.csv [SWEEP.csv ...] > tools/model_loads.csv - each model's measured load from load sweeps of a measuring
build (preset_id, name, declared, busy, empty_busy: the audio task's busy share with the one block and with none).

A model a sweep placed through a factory block with a second model (an amp with its cab, kinds 18 and 33; a dual cab, kinds 16
and 32: hx_ctl copies that block) was measured with that second model, as the unit charges both: the second's own load comes
off (a dual cab with itself: half). Needs HX_STOMP_HXF for the factory blocks."""
import csv
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import hx_ctl


def second_models():
    """{preset_id: second model} of the first factory block holding each model with a second one and none without."""
    alone, pair = set(), {}
    for bl in hx_ctl._factory_block_lists():
        for e in bl:
            b = e.get(20) if isinstance(e, dict) else None
            if isinstance(b, dict) and isinstance(b.get(24), dict):
                pid, sec = b[24].get(25), b[24].get(26, -1)
                (alone.add(pid) if sec == -1 else pair.setdefault(pid, sec))
    return {p: s for p, s in pair.items() if p not in alone}


def main():
    raw, name, declared, swapped = {}, {}, {}, set()
    for k, path in enumerate(sys.argv[1:]):
        for r in csv.DictReader(open(path, newline='')):
            if r['busy']:
                pid = int(r['preset_id'])
                raw[pid] = 1e4 * (float(r['busy']) - float(r['empty_busy']))
                name[pid], declared[pid] = r['name'], int(r['declared'])
                if r.get('kind'):
                    swapped.add(pid)            # built from the model's own knobs, or a single cab block: no second model
    pairs = {p: s for p, s in second_models().items() if p in raw and p not in swapped}
    single = {p: (v / 2 if pairs.get(p) == p else v) for p, v in raw.items() if p not in pairs or pairs[p] == p}
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['preset_id', 'name', 'declared', 'measured'])
    for pid in sorted(raw):
        if pid in single:
            v = single[pid]
        elif pairs[pid] in single:
            v = raw[pid] - single[pairs[pid]]
        else:
            continue                            # its second model was not measured alone
        out.writerow([pid, name[pid], declared[pid], max(0, math.ceil(v - 0.5))])


if __name__ == '__main__':
    main()
