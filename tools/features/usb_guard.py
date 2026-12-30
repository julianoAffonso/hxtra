"""USB Guard: the unit's USB hardly ever stops any more when a control request comes while another USB event does. In every
HX Stomp build, no setting: it changes no sound and no screen.

The Cortex-M0 runs the USB device stack from SRAM at 0x20000000. Its interrupt tells the control
task of a request: the first one by an event, one that comes while the task is busy by a flag (0x20006988). It tells it for as
long as the controller's ENDPTSETUPSTAT (0x400061ac) shows the request, that is until the task reads it. So another USB event in
that time, a bulk transfer of an editor's say, tells the same request twice, as does one between the task's end and its look at
the flag. The task then answers twice and waits for the host to fetch the second answer, which it never does: no endpoint
answers any more until another control request comes (docs/research/features/usb-guard.md).

Two stubs in the room the M0's image leaves empty (0x20005b8c..0x20005fff): the two looks at the flag count it only while the
controller holds a request, and the call of the reader goes on to the task's end when it holds none.

The fault was found and first mended by einkahumor (https://github.com/wisemandenny/hxtra/issues/535); this code is our own."""
import struct
import sys

import patch_menu as pm

XL_PORTED = True                                # an XL build goes on without it: that unit's M0 image was not looked at

STAT = 0x400061ac                               # ENDPTSETUPSTAT; bit 0: a request on endpoint 0
LOOKS, LOOK = (0x200013d4, 0x2000140e), bytes.fromhex('5b46 1b78')       # mov r3, fp; ldrb r3, [r3]: the flag
CALL, READ_CALL = 0x200014d4, bytes.fromhex('01f0 68fa')                 # bl READER
READER, DONE = 0x200029a8, 0x20001404           # reads the request; the task's end, which sees to the flag
ROOM = 0x20005b90
PENDING = struct.pack('<12H', 0x4659, 0x780b,   # mov r1, fp; ldrb r3, [r1]
                      0x2200, 0x700a,           # movs r2, #0; strb r2, [r1]        taken before the look at the controller
                      0x2b00, 0xd003,           # cmp r3, #0; beq 1f
                      0x4b06, 0x681b,           # ldr r3, =STAT; ldr r3, [r3]
                      0x2201, 0x4013,           # movs r2, #1; ands r3, r2
                      0x4770, 0x46c0)           # 1: bx lr; nop                     r0, the caller's interrupt state, is kept
READ = struct.pack('<8H', 0x4b03, 0x681b,       # ldr r3, =STAT; ldr r3, [r3]
                   0x07db, 0xd001,              # lsls r3, r3, #31; beq 1f
                   0x4b02, 0x4718,              # ldr r3, =READER; bx r3
                   0x4b02, 0x4718)              # 1: ldr r3, =DONE; bx r3
CODE = PENDING + READ + struct.pack('<3I', STAT, READER | 1, DONE | 1)


def bl(at, to):
    """The M0's bl, the Thumb encoding of ARMv6-M."""
    o = to - (at + 4)
    s, i1, i2 = (o >> 24) & 1, (o >> 23) & 1, (o >> 22) & 1
    return struct.pack('<2H', 0xf000 | s << 10 | (o >> 12) & 0x3ff, 0xd000 | (i1 ^ s ^ 1) << 13 | (i2 ^ s ^ 1) << 11 | (o >> 1) & 0x7ff)


def apply(p):
    if p.layout.base != pm.STOMP_MENU.base:
        print('usb_guard: only the HX Stomp\'s USB code is known; left out', file=sys.stderr)
        return
    p.expect(ROOM, bytes(len(CODE)), "the M0 image's empty room")
    p.put(ROOM, CODE, 'the USB guard')
    for at in LOOKS:
        p.expect(at, LOOK, "the control task's look for another request")
        p.put(at, bl(at, ROOM), "the control task's look for another request")
    p.expect(CALL, READ_CALL, "the control task's reader")
    p.put(CALL, bl(CALL, ROOM + len(PENDING)), "the control task's reader")
