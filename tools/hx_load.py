#!/usr/bin/env python3
"""hx_load.py [SECONDS] - the DSP's measured load from a build with HX_EDITOR_EXTRAS=1, HX_DSP_METER=1, HX_LOAD_METER=1 and
HX_OVERLOAD_GUARD=1: editor command 0x36's reply (src/m4/editor_extras.s) polled ten times a second for SECONDS (default 10),
and the mean of the polls whose reading was a new one (key 6 moved;
past 100% load the reading is 100). With a preset that has no block loaded, and I/O Number on, the mean is
tools/features/real_costs.py's EMPTY: the line it prints ends with the HX_REAL_EMPTY to build with. HX Edit must be closed.
Importable: sample(ctl, seconds) -> the loads of the fresh polls, in per cent."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hx_ctl
import usb_commands

CMD = usb_commands.by_feature()['editor_extras']
LOAD, READINGS, F_LOAD = 2, 6, 1    # the reply's keys, and its flag for a load reading
EVERY = 0.1


def sample(ctl, seconds=10.0):
    """The load of each poll that found a new reading; fails on a build whose reply has no load, or one that stops sending."""
    loads, last = [], None
    for _ in range(max(2, round(seconds / EVERY))):
        r = ctl.ed.request(CMD, timeout=5)
        if not isinstance(r, dict) or READINGS not in r or not r.get(1, 0) & F_LOAD:
            raise hx_ctl.HxError('load: no load reading in the reply (HX_EDITOR_EXTRAS, HX_DSP_METER, HX_LOAD_METER and '
                                 'HX_OVERLOAD_GUARD all built?): %r' % (r,))
        if last is not None and r[READINGS] != last:
            loads.append(r[LOAD])
        last = r[READINGS]
        time.sleep(EVERY)
    if not loads:
        raise hx_ctl.HxError('load: the reading count did not move: the DSP sends no load (reset, or the link quiet)')
    return loads


def main():
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 10.0
    with hx_ctl.HxCtl(timeout=5.0) as ctl:
        loads = sample(ctl, seconds)
    mean = sum(loads) / len(loads)
    print('load %.2f%% (%d fresh readings, %d..%d)   as an empty preset: HX_REAL_EMPTY=%d' %
          (mean, len(loads), min(loads), max(loads), round(100 * mean)))


if __name__ == '__main__':
    main()
