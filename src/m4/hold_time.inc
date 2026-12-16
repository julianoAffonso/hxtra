@ hold_time.inc - Hold Time and the blink after a hold, shared by long_press.s and long_press_xl.s.
@ Hold Time: the key task posts a key's hold (type 5) once its counter passes 0xf423f µs (1 s); tools/features/long_press.py puts a bl to
@ lp_hold_cmp in place of that add and compare, so the footswitches' codes HOLD_FIRST_CODE.. (HOLD_CODES of them) pass at Hold Time and
@ every other key (touches, knobs, buttons) at the stock 1 s. Every footswitch hold follows it: the stock ones (TAP's tuner, the looper's
@ undo, a Command Center Prs/Hld) and HXtra's (Hold actions, Snapshot BankSel, Looper Stop>Ply), as all of them act on that event.
@ The blink: lp_blink_start(footswitch) asks the LED task (lp_blink_tick, after its 1 ms sleep) to blink that switch's ring twice, then
@ give it back its own colour and mode, unless stock code set a colour meanwhile. Only the LED task touches the ring for the blink.
@ The includer defines HOLD_FIRST_CODE, HOLD_CODES and BLINK_LEDS, and with BLINK_LEDS not 0 LED_COLOUR, LED_MODE, LED_COLOURS,
@ LED_MODES, LED_MUTEX, LED_LOCK, LED_UNLOCK, LED_SEND and CLOCK; BLINK_LEDS 0 (the HX Stomp XL, whose ring driver is not
@ ported yet) builds Hold Time alone.
.equ BLINK_PHASE_US, 120000         @ dark, lit, dark, lit: two blinks in about half a second
.equ BLINK_PHASES, 4
.equ BLINK_LIT, 0xceff6a            @ the stock white 0xceff6b one off: no stock code sets it, so a stock write in between shows
.equ BLINK_DARK, 0x000001           @ dark, and also a colour no stock code sets
.equ BL_REQ, 0                      @ blink_data: request count, bumped by lp_blink_start after BL_REQ_LED
.equ BL_REQ_LED, 1
.equ BL_SEEN, 2                     @ the request count the tick last took
.equ BL_RUNNING, 3
.equ BL_LED, 4
.equ BL_PHASE, 5                    @ 0xff before the first step
.equ BL_OWN_MODE, 6
.equ BL_START, 8                    @ µs
.equ BL_OWN_COLOUR, 12
.equ BL_LAST, 16                    @ the colour the blink set last

.thumb_func
lp_hold_cmp:                        @ for the key task's add r0,r7; cmp r0,r8 (r4 the key, r8 the stock 1 s): flags out, r1-r3, r12 kept
    add r0, r7
    push {r1}
    sub.w r1, r4, #HOLD_FIRST_CODE
    cmp r1, #HOLD_CODES
    bhs 1f
    adr.w r1, hold_us
    ldr r1, [r1]
    b 2f
1:  mov r1, r8
2:  cmp r0, r1
    pop {r1}
    bx lr

hold_read:                          @ Hold Time noted for lp_hold_cmp, which runs in the key task and reads only that word
    push {r3, lr}
    movs r0, #SETTING_LONG_PRESS_HOLD_TIME
    movs r1, #SETTING_LONG_PRESS_HOLD_TIME_MAX
    movs r2, #SETTING_LONG_PRESS_HOLD_TIME_DEFAULT
    bl hxtra_setting_get
    adr.w r1, hold_times
    ldr.w r0, [r1, r0, lsl #2]
    adr.w r1, hold_us
    str r0, [r1]
    pop {r3, pc}

.if BLINK_LEDS
lp_blink_start:                     @ r0 footswitch 0.. whose hold just acted: its ring blinks, if it has one
    cmp r0, #BLINK_LEDS
    bhs 1f
    adr.w r1, blink_data
    strb r0, [r1, #BL_REQ_LED]
    dmb
    ldrb r0, [r1, #BL_REQ]
    adds r0, #1
    strb r0, [r1, #BL_REQ]
1:  bx lr

.thumb_func
lp_blink_tick:                      @ after the LED task's 1 ms sleep
    push {r4, r5, r6, lr}
    adr.w r4, blink_data
    ldrb r0, [r4, #BL_REQ]
    ldrb r1, [r4, #BL_SEEN]
    cmp r0, r1
    beq 1f
    strb r0, [r4, #BL_SEEN]
    ldrb r0, [r4, #BL_RUNNING]      @ a hold during another's blink: that ring back first
    cbz r0, 2f
    bl blink_end
2:  ldrb r0, [r4, #BL_REQ_LED]
    strb r0, [r4, #BL_LED]
    movs r0, #0xff
    strb r0, [r4, #BL_PHASE]
    ldr r3, =CLOCK
    blx r3
    str r0, [r4, #BL_START]
    movs r0, #1
    strb r0, [r4, #BL_RUNNING]
1:  ldrb r0, [r4, #BL_RUNNING]
    cbz r0, 9f
    ldr r3, =CLOCK
    blx r3
    ldr r1, [r4, #BL_START]
    subs r0, r0, r1
    ldr r1, =BLINK_PHASE_US
    udiv r5, r0, r1
    cmp r5, #BLINK_PHASES
    blo 3f
    bl blink_end
    b 9f
3:  ldrb r1, [r4, #BL_PHASE]
    cmp r5, r1
    beq 9f
    bl blink_note
    strb r5, [r4, #BL_PHASE]
    ldr r1, =BLINK_DARK
    tst r5, #1
    beq 4f
    ldr r1, =BLINK_LIT
4:  str r1, [r4, #BL_LAST]
    ldrb r0, [r4, #BL_LED]
    ldr r3, =LED_COLOUR
    blx r3
    ldrb r0, [r4, #BL_LED]
    movs r1, #1
    ldr r3, =LED_MODE
    blx r3
9:  pop {r4, r5, r6, pc}

blink_now:                          @ (r4 blink_data) -> r1 the ring's colour now (0x00BBGGRR), r2 its mode, under the driver's lock
    push {r5, r6, r7, lr}
    ldr r0, =LED_MUTEX
    ldr r3, =LED_LOCK
    blx r3
    bl blink_read
    mov r5, r1
    mov r6, r2
    ldr r0, =LED_MUTEX
    ldr r3, =LED_UNLOCK
    blx r3
    mov r1, r5
    mov r2, r6
    pop {r5, r6, r7, pc}

blink_read:                         @ (r4) -> r1 colour, r2 mode; r0, r3 used; the caller holds the lock
    ldrb r0, [r4, #BL_LED]
    ldr r2, =LED_COLOURS
    add.w r3, r0, r0, lsl #1
    add r2, r3
    ldrb r1, [r2]
    ldrb r3, [r2, #1]
    orr r1, r1, r3, lsl #8
    ldrb r3, [r2, #2]
    orr r1, r1, r3, lsl #16
    ldr r3, =LED_MODES
    ldrb r2, [r3, r0]
    bx lr

blink_note:                         @ (r4) before a step: the ring's own state noted on the first, or when stock code set it since the last
    push {r4, lr}
    bl blink_now
    ldrb r3, [r4, #BL_PHASE]
    cmp r3, #0xff
    beq 1f
    ldr r3, [r4, #BL_LAST]
    cmp r1, r3
    bne 1f
    cmp r2, #1
    beq 9f
    strb r2, [r4, #BL_OWN_MODE]     @ only the mode is stock's: the colour noted before stays the ring's own
    b 9f
1:  str r1, [r4, #BL_OWN_COLOUR]
    strb r2, [r4, #BL_OWN_MODE]
9:  pop {r4, pc}

blink_end:                          @ (r4) the ring back to its own state, unless stock code set a colour since the last step
    push {r5, r6, r7, lr}
    movs r0, #0
    strb r0, [r4, #BL_RUNNING]
    ldrb r3, [r4, #BL_PHASE]
    cmp r3, #0xff
    beq 9f
    ldr r0, =LED_MUTEX              @ the check and the colour write under one hold, as the stock setter does both
    ldr r3, =LED_LOCK
    blx r3
    movs r6, #0
    bl blink_read
    ldr r3, [r4, #BL_LAST]
    cmp r1, r3
    bne 1f
    mov r5, r2
    ldrb r0, [r4, #BL_LED]
    ldr r1, [r4, #BL_OWN_COLOUR]
    ldr r2, =LED_COLOURS
    add.w r3, r0, r0, lsl #1
    strh r1, [r2, r3]
    add r2, r3
    lsrs r3, r1, #16
    strb r3, [r2, #2]
    cmp r5, #1                      @ a mode stock code set since stands, now over the ring's own colour
    bne 1f
    movs r6, #1
    ldr r3, =LED_SEND               @ the setter's own send, which the setter only reaches holding the lock
    blx r3
1:  ldr r0, =LED_MUTEX
    ldr r3, =LED_UNLOCK
    blx r3
    cbz r6, 9f
    ldrb r0, [r4, #BL_LED]          @ after the unlock: the mode setter takes the lock itself
    ldrb r1, [r4, #BL_OWN_MODE]
    ldr r3, =LED_MODE
    blx r3
9:  pop {r5, r6, r7, pc}
.endif

.ltorg
.balign 4
hold_us:                            @ the footswitches' hold time in µs, less 1 as the stock compare takes it; stock until hold_read
    .word 999999
hold_times:                         @ Hold Time's values 0.4 s .. 1.0 s
    .word 399999, 499999, 599999, 699999, 799999, 899999, 999999
.if BLINK_LEDS
blink_data:
    .space 20
.endif
