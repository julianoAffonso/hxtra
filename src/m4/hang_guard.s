@ hang_guard.s - Hang Guard's restart: the HardFault vector and the vectors the stock app leaves on a bkpt point here. A fault,
@ or a stock assert (cpsid i; bkpt, which with no debugger becomes a HardFault even with interrupts off), then restarts the unit
@ as the stock restart does, instead of leaving it stopped until a power cycle. No stack (the fault may come from one), no calls.
@ Position independent, assembled by tools/m4asm.py.
.syntax unified
.thumb

.equ DFU_STR, 0x1001ff00            @ the bootloader's "BootIntoDfu!" (16 bytes): cleared, so the restart boots the app
.equ RESTART, 0x100000f1            @ the stock restart: two pins back to stock, a wait, the reset generator's core reset

hg_restart:
    cpsid i
    ldr r0, =DFU_STR
    movs r1, #0
    str r1, [r0]
    str r1, [r0, #4]
    str r1, [r0, #8]
    str r1, [r0, #12]
    dsb
    ldr r0, =RESTART
    bx r0
.ltorg
