"""Hang Guard: a full key queue no longer stops the unit until a power cycle; the event that did not fit is dropped. In every
build, no setting: it changes no sound and no screen.

Every UI event goes through the key queue's put (0x28db88fc): the key loop's tick every 10 ms, the footswitches, the knobs
and USB input; only the key task, the queue's drain, takes them out, and hands each to the UI's listeners (0x28db8830). When the
key task does not come back for 10 s (a listener waiting on a preset write while the DSP is past its time; a test build that
holds it in a sleep) the queue's 1000 events fill, and the stock put, having let the queue's lock go, stops at a bkpt
(0x28db89ac). With no debugger the HardFault handler returns to that bkpt for ever, and the unit answers nothing over USB
until a power cycle. A nop there makes the put return as it does after an event that fit (docs/research/features/hang-guard.md).

The HX Stomp XL's put is the same code at other addresses, so each unit's stop is a fixed address in its layout, and the build
fails if the stock bytes there are not the stop's.

Other stops end in the same loop: a fault, or one of the stock asserts (cpsid i; bkpt) such as the scheduler's check of a task's
stack. src/m4/hang_guard.s restarts the unit instead, as the stock restart does: the build points the HardFault vector and every
vector left on the stock bkpt; b . at it. The third fault in a row within 60 s of its boot (by the SysTick's count) stops the unit
as stock does, so a build or preset that faults at every boot does not restart it for ever (docs/research/features/hang-guard.md)."""
import struct
import types

import patch_menu as pm

XL_PORTED = True

# stop: bkpt #0 in the key queue's put (Stomp 0x28db88fc, XL 0x28dbba24). bkpt: the stock handler (bkpt #0; b .) of the vectors
# the app does not use
STOMP = types.SimpleNamespace(stop=0x28db89ac, bkpt=0x28d92641)
XL = types.SimpleNamespace(stop=0x28dbbad4, bkpt=0x28d94ded)
STOP = STOMP.stop
NOP = bytes.fromhex('00bf')
STOCK = bytes.fromhex('00be 0bb0 f0bd')            # bkpt #0; add sp, #0x2c; pop {r4-r7, pc}
MODULE = 'src/m4/hang_guard.s'
VECTORS, VECTORS_END = 0x10000008, 0x100000e4      # the RAM vector table from NMI (VTOR 0x10000000), both units
HARDFAULT, STOCK_HARDFAULT = 0x1000000c, 0x100009e5
BKPT = bytes.fromhex('00be fee7')                  # bkpt #0; b .
RESTART, STOCK_RESTART = 0x100000f0, bytes.fromhex('0948 0a49 0022 4262')     # the stock restart: ldr r0; ldr r1; movs r2, #0
SYSTICK, SYSTICK_HANDLER, CLOCK_LIT, CLOCK = 0x1000003c, 0x10000635, 0x100006b8, 0x10081008   # the handler counts at CLOCK


def layout_of(p):
    return XL if getattr(p, 'layout', pm.STOMP_MENU).base == pm.XL_MENU.base else STOMP


def apply(p):
    u = layout_of(p)
    p.expect(u.stop, STOCK, "the key queue's stop")
    p.put(u.stop, NOP, "the key queue's stop")
    p.expect(u.bkpt & ~1, BKPT, "the unused vectors' bkpt")
    p.expect(HARDFAULT, struct.pack('<I', STOCK_HARDFAULT), 'the HardFault vector')
    p.expect(RESTART, STOCK_RESTART, 'the stock restart')
    p.expect(SYSTICK, struct.pack('<I', SYSTICK_HANDLER), 'the SysTick vector')
    p.expect(CLOCK_LIT, struct.pack('<I', CLOCK), "the SysTick's count")
    restart = struct.pack('<I', p.module(MODULE)['hg_restart'] | 1)
    for va in range(VECTORS, VECTORS_END, 4):
        if va == HARDFAULT or p.u32(va) == u.bkpt:
            p.put(va, restart, 'a fault vector')
