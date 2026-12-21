#!/usr/bin/env python3
"""hx_probe.py [SECONDS] [COUNT] - the audio task's real load from a measuring build (HX_DSP_PROBE=1 with HX_LOAD_PROBE=1):
the share of the DSP's cycles the audio task was busy between two reads SECONDS apart (default 1), COUNT times (default 5).
Importable: load(ctl, seconds) -> (busy share, blocks a second, the stock load word)."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hx_ctl
import usb_commands

CMD = usb_commands.by_feature()['dsp_probe']
M = 1 << 32


def read(ctl):
    r = ctl.ed.request(CMD, timeout=5)
    if not isinstance(r, (list, tuple)) or len(r) != 4:
        raise hx_ctl.HxError('probe: no reading in the reply (a build without HX_DSP_PROBE=1?): %r' % (r,))
    return time.monotonic(), r


def load(ctl, seconds=1.0):
    """EMUCLK wraps every 9.5 s at 450 MHz, so seconds stays well under that."""
    t0, (n0, b0, e0, _) = read(ctl)
    time.sleep(seconds)
    t1, (n1, b1, e1, idle) = read(ctl)
    cycles, busy, blocks = (e1 - e0) % M, (b1 - b0) % M, (n1 - n0) % M
    if not cycles or not blocks:
        raise hx_ctl.HxError('probe: the count did not move (no load_probe.asm in the build?)')
    return busy / cycles, blocks / (t1 - t0), idle, cycles / blocks


def main():
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    with hx_ctl.HxCtl(timeout=5.0) as ctl:
        for _ in range(count):
            share, rate, idle, per = load(ctl, seconds)
            print('audio task busy %5.1f%%   %6.0f blocks/s   %7.0f cycles/block   load word %#010x' % (100 * share, rate, per, idle))


if __name__ == '__main__':
    main()
