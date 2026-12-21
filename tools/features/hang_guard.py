"""Hang Guard: a full key queue no longer stops the unit until a power cycle; the event that did not fit is dropped. In every
build, no setting: it changes no sound and no screen.

Every UI event goes through the key queue's put (0x28db88fc): the key loop's tick every 10 ms, the footswitches, the knobs
and USB input; only the key task, the queue's drain, takes them out, and hands each to the UI's listeners (0x28db8830). When the
key task does not come back for 10 s (a listener waiting on a preset write while the DSP is past its time; a test build that
holds it in a sleep) the queue's 1000 events fill, and the stock put, having let the queue's lock go, stops at a bkpt
(0x28db89ac). With no debugger the HardFault handler returns to that bkpt for ever, and the unit answers nothing over USB
until a power cycle. A nop there makes the put return as it does after an event that fit (docs/research/features/hang-guard.md).

The stop is found in the image by the instructions around it, so the HX Stomp XL build gets the guard where its put is the same;
on the HX Stomp the find must be the address below."""
import re
import sys

import patch_menu as pm

XL_PORTED = True

STOP = 0x28db89ac                   # stock HX Stomp 3.80: bkpt #0 in the key queue's put, after it lets the queue's lock go
NOP = bytes.fromhex('00bf')
# ldr r0, [pc, #n] (the lock); bl (the lock's release); bkpt #0; add sp, #0x2c; pop {r4-r7, pc}
AROUND = re.compile(rb'.\x48....(\x00\xbe)\x0b\xb0\xf0\xbd', re.S)


def find(p):
    """The stop's address in this image, or None when the put's end is not the HX Stomp's."""
    _, _, slen, dst, _ = p.segs[6]
    hits = [m.start(1) for m in AROUND.finditer(p.read(dst, slen)) if m.start() % 2 == 0]
    return dst + hits[0] if len(hits) == 1 else None


def apply(p):
    stop = find(p)
    if p.layout.base == pm.STOMP_MENU.base:
        assert stop == STOP, f'hang_guard: the key queue\'s stop is not where it was: {stop}'
    elif stop is None:
        print('hang_guard: this unit\'s key queue put differs from the HX Stomp\'s; left out', file=sys.stderr)
        return
    p.expect(stop, bytes.fromhex('00be'), "the key queue's stop")
    p.put(stop, NOP, "the key queue's stop")
