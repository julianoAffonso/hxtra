#!/usr/bin/env python3
"""hx_editlog.py - the editor commands the host sent since the last read, from a build with HX_EDIT_LOG=1 (src/m4/edit_log.s):
each command's count (a count stops at 255) and the last 64 in order. Reading clears them. HX Edit must be closed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hx_ctl
import usb_commands

CMD = usb_commands.by_feature()['edit_log']
COUNT, RING = usb_commands.COUNT, 64        # the command numbers; src/m4/edit_log.s RING


def read(ctl):
    """({command: count}, the last commands, oldest first)."""
    r = ctl.ed.request(CMD, timeout=5)
    if not isinstance(r, (bytes, bytearray)) or len(r) != 1 + COUNT + RING:
        raise hx_ctl.HxError('edit log: no counts in the reply (a build without HX_EDIT_LOG=1?): %r' % (r,))
    nxt, counts, ring = r[0], r[1:1 + COUNT], r[1 + COUNT:]
    total = sum(counts)
    last = list(ring[nxt:] + ring[:nxt])[-min(total, RING):] if total else []
    return {c: n for c, n in enumerate(counts) if n}, last


def main():
    with hx_ctl.HxCtl(timeout=5.0) as ctl:
        counts, last = read(ctl)
    print('counts: ' + (', '.join('%#04x x%d' % kv for kv in sorted(counts.items())) or 'none'))
    print('last:   ' + ' '.join('%02x' % c for c in last))


if __name__ == '__main__':
    main()
