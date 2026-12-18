@ io_meter.s - I/O Meters: the DSP's input and Main output peaks (frame words 219..222) as two 16-segment meters on Home and in Edit.
.syntax unified
.thumb
.include "io.inc"
.include "hxtra.inc"
.equ REDRAW, 0x28db8509
.equ LIST_A, 0x281f35b8
.equ LIST_B, 0x281f3d2c
.equ HOME, 0x2812a05c
.equ EDIT_A, 0x28128270             @ the Edit view's bottom half, in list A
.equ EDIT_B, 0x281282f8             @ its top half, in list B
.equ V_HOME, 1                      @ views as the setting's bits: Off 0, Home 1, Edit 2, Both 3
.equ V_EDIT, 2
.equ SEGS, 16
.equ SAVE, SEG_W * EDIT_H * 2       @ saved bytes a segment: the Edit view's are the taller
.equ MS, 0                          @ io_data: ms since boot, by the LED task's tick
.equ LASTREQ, 4                     @ MS at the last look for a repaint
.equ SEQ, 8                         @ word 219 of the last window taken
.equ HEARD, 12                      @ MS at that window
.equ W, 16                          @ windows the frame handler put in ring
.equ R, 20                          @ windows the tick took from it
.equ LVL, 24                        @ input, output: the bar in 1/256 segments
.equ PEAK, 32                       @ input, output: the held segment count
.equ PEAKT, 40                      @ input, output: MS when it was set
.equ WANT, 48                       @ input bar | hold << 8, output's << 16
.equ MODE, 52                       @ the setting, as the last paint read it
.equ DRAWN, 56                      @ what the last paint drew: WANT | bit 31, 0 for nothing
.equ VIEW, 64                       @ the view that drew it; HELD is 60

.thumb_func
io_frame:                           @ r1 the frame, before the DSP stream's receive callback
    push {r0-r6, lr}
    ldr.w r0, [r1, #IO_WORD]
    ldr.w r2, [r1, #IO_WORD + 4]
    ldr.w r3, [r1, #IO_WORD + 8]
    ldr.w r4, [r1, #IO_WORD + 12]
    eors r4, r0
    eors r4, r2
    eors r4, r3
    bne 9f                          @ sent half written, or not the DSP's words
    ror r0, r0, #16                 @ the M4 sees each word's halfwords swapped
    lsrs r4, r0, #24
    cmp r4, #IO_TAG
    bne 9f
    adr.w r5, io_data
    ldr r4, [r5, #SEQ]
    cmp r0, r4
    beq 9f                          @ frames repeat a window's words until the next
    str r0, [r5, #SEQ]
    ldr r4, [r5, #MS]
    str r4, [r5, #HEARD]
    ldr r4, [r5, #W]
    and r6, r4, #7
    adr.w r1, ring
    add.w r1, r1, r6, lsl #3
    ror r2, r2, #16
    ror r3, r3, #16
    str r2, [r1]
    str r3, [r1, #4]
    adds r4, #1
    str r4, [r5, #W]                @ after the entry: the tick reads up to W, so nothing needs a lock
9:  pop {r0-r6, pc}

.thumb_func
io_tick:                            @ after the LED task's 1 ms sleep: its stack is 256 B, so no setting read here (MODE comes from paint)
    push {r4-r8, lr}
    adr.w r4, io_data
    ldr r0, [r4, #MS]
    adds r0, #1
    str r0, [r4, #MS]
    ldr r1, [r4, #LASTREQ]
    subs r1, r0, r1
    cmp r1, #REQUEST_MS
    blo 9f
    str r0, [r4, #LASTREQ]
    movs r5, #0                     @ the windows' peaks since the last tick: input, output
    movs r6, #0
    ldr r0, [r4, #R]
    ldr r1, [r4, #W]
    adr.w r2, ring
1:  cmp r0, r1
    beq 2f
    and r3, r0, #7
    add.w r3, r2, r3, lsl #3
    ldr r7, [r3]
    cmp r7, r5
    it hi
    movhi r5, r7                    @ |x| float bits order as the magnitudes do
    ldr r7, [r3, #4]
    cmp r7, r6
    it hi
    movhi r6, r7
    adds r0, #1
    b 1b
2:  str r0, [r4, #R]
    ldr r0, [r4, #MS]
    ldr r1, [r4, #HEARD]
    subs r7, r0, r1                 @ ms since the last window
    mov r0, r5
    movs r1, #0
    bl meter
    mov r5, r0
    mov r0, r6
    movs r1, #4
    bl meter
    orr.w r5, r5, r0, lsl #16
    str r5, [r4, #WANT]
    ldr r0, [r4, #HELD]
    cbnz r0, 9f                     @ Footswitch View's screen: a paint under it shows half drawn
    bl current
    cbz r0, 9f
    bl target
    ldr r1, [r4, #DRAWN]
    cmp r0, r1
    beq 9f
    movs r0, #0
    movs r1, #1
    ldr r3, =REDRAW
    blx r3
9:  pop {r4-r8, pc}

meter:                              @ r0 a peak, r1 0 input or 4 output, r4 io_data, r7 ms since a window -> r0 bar | hold << 8
    push {r5, r6, lr}
    add r5, r4, r1
    cmp r7, #STALE_MS
    bhs 8f
    adr.w r3, thresholds
    movs r6, #0
1:  ldr.w r2, [r3, r6, lsl #2]
    cmp r0, r2
    blo 2f
    adds r6, #1
    cmp r6, #SEGS
    bne 1b
2:  ldr r0, [r5, #LVL]              @ r6 the segments the peak reaches
    subs r0, #DECAY_Q8
    it mi
    movmi r0, #0
    lsls r2, r6, #8
    cmp r2, r0
    it hi
    movhi r0, r2                    @ the bar rises at once, falls at DECAY_Q8 a request
    str r0, [r5, #LVL]
    adds r0, #255
    lsrs r0, r0, #8
    ldr r1, [r5, #PEAK]
    ldr r2, [r4, #MS]
    cmp r6, r1
    blo 3f
    mov r1, r6
    str r2, [r5, #PEAKT]
    b 4f
3:  ldr r3, [r5, #PEAKT]
    subs r3, r2, r3
    movw r2, #HOLD_MS
    cmp r3, r2
    it hs
    movhs r1, r0                    @ held long enough: down to the bar
4:  cmp r1, r0
    it lo
    movlo r1, r0
    str r1, [r5, #PEAK]
    orr.w r0, r0, r1, lsl #8
    pop {r5, r6, pc}
8:  movs r0, #0                     @ no window lately: dark
    str r0, [r5, #LVL]
    str r0, [r5, #PEAK]
    pop {r5, r6, pc}

current:                            @ -> r0 the view showing: V_HOME, V_EDIT or 0
    push {r4, lr}
    ldr r0, =LIST_A
    bl painted
    ldr r1, =HOME
    cmp r0, r1
    beq 1f
    ldr r1, =EDIT_A
    cmp r0, r1
    bne 0f
    ldr r0, =LIST_B
    bl painted
    ldr r1, =EDIT_B
    cmp r0, r1
    bne 0f
    movs r0, #V_EDIT
    pop {r4, pc}
1:  movs r0, #V_HOME
    pop {r4, pc}
0:  movs r0, #0
    pop {r4, pc}

painted:                            @ r0 a view list's head -> r0 the view of its first active node, 0 for none or no paint
    ldr r0, [r0]
1:  cbz r0, 3f
    ldr r1, [r0]
    lsls r1, r1, #31
    bmi 2f
    ldr r0, [r0, #0x14]
    b 1b
2:  ldr r1, [r0, #4]
    cmp r1, #0
    ite ne
    ldrne r0, [r0, #0xc]
    moveq r0, #0
3:  bx lr

target:                             @ r0 a view -> r0 what a paint draws there: WANT with bit 31, or 0 for nothing
    adr.w r2, io_data
    ldr r1, [r2, #MODE]
    tst r1, r0
    beq 0f
.if GR_SHOWN
    cmp r0, #V_HOME
    bne 1f
    ldr r1, =GR_SHOWN
    ldr r1, [r1]
    cbz r1, 1f
    ldr r1, =GR_LAYOUT
    ldr r1, [r1]
    tst r1, #0xff00
    bne 1f                          @ GR away from Middle
    ubfx r1, r1, #24, #7
    cmp r1, #YIELD_FROM
    bhs 0f                          @ GR's Middle band covers Home's meter rows: the meters give way
.endif
1:  ldr r0, [r2, #WANT]
    orr r0, r0, #0x80000000
    bx lr
0:  movs r0, #0
    bx lr

.thumb_func
io_home:                            @ r0 the framebuffer, after the Home paint
    adr.w r2, io_data
    movs r1, #0
    str r1, [r2, #HELD]             @ Footswitch View sets it again after each paint under its screen
    movs r1, #V_HOME
    b paint
.thumb_func
io_edit_params:                     @ r0 the framebuffer, r1 the view, after the generic paint of list A's views
    ldr r2, =EDIT_A
    cmp r1, r2
    it ne
    bxne lr
.thumb_func
io_edit_top:                        @ r0 the framebuffer, after the Edit view top half's paint
    movs r1, #V_EDIT
paint:                              @ r0 the framebuffer, r1 the view
    push {r4-r11, lr}
    mov r11, r0
    mov r6, r1
    movs r0, #SETTING_IO_METER_SHOW     @ only Global Settings changes it, and coming back from there repaints
    movs r1, #SETTING_IO_METER_SHOW_MAX
    movs r2, #SETTING_IO_METER_SHOW_DEFAULT
    bl hxtra_setting_get
    adr.w r10, io_data
    str r0, [r10, #MODE]
    ldr r0, [r10, #VIEW]
    cmp r0, r6
    beq 1f
    str r6, [r10, #VIEW]            @ a change of view repainted the whole screen: the other view's pixels and saves are gone
    movs r0, #0
    str r0, [r10, #DRAWN]
    adr.w r1, eprev
    movs r2, #SEGS
2:  str r0, [r1], #4
    subs r2, #1
    bne 2b
1:  movs r7, #0
    cmp r6, #V_EDIT
    bne 3f
    bl current
    cmp r0, #V_EDIT
    bne 4f                          @ list B paints the Edit top half under another list A view
3:  mov r0, r6
    bl target
    mov r7, r0
4:  bl draw
    str r7, [r10, #DRAWN]
    pop {r4-r11, pc}

draw:                               @ r7 the state (0: nothing), r6 the view, r11 the framebuffer
    push {lr}
    mov r8, #HOME_ROW
    mov r9, #HOME_H
    cmp r6, #V_HOME
    beq 1f
    mov r8, #EDIT_ROW
    mov r9, #EDIT_H
1:  movs r4, #0                     @ meter * 16 + segment
seg:
    movs r3, #0
    cmp r7, #0
    beq have
    lsrs r0, r4, #4
    lsls r0, r0, #4
    lsr.w r1, r7, r0
    and r2, r1, #0x1f               @ the bar
    ubfx r1, r1, #8, #5             @ the held segment count
    and r0, r4, #15
    movw r3, #UNLIT
    cmp r0, r2
    blo lit
    adds r2, r0, #1
    cmp r2, r1
    bne have
lit:
    adr.w r3, colours
    ldrh.w r3, [r3, r0, lsl #1]
have:
    adr.w r0, eprev
    add.w r0, r0, r4, lsl #1
    ldrh r2, [r0]                   @ the colour this segment is drawn in, 0 for none
    strh r3, [r0]
    orrs.w r1, r2, r3
    beq next
    and r1, r4, #15
    movs r0, #PITCH
    muls r1, r0, r1
    cmp r4, #SEGS
    ite lo
    addlo r1, #X_IN
    addhs r1, #X_OUT
    adr.w r12, esave
    movs r0, #SAVE
    mla r12, r4, r0, r12
    movs r5, #SEG_W
col:                                @ the framebuffer is column-major and bottom-up: pixel (x, y) at fb + 2 * (240 x + y)
    movs r0, #240
    mla r0, r1, r0, r8
    add.w r0, r11, r0, lsl #1
    mov lr, r9
pix:
    ldrh r6, [r0]
    cbnz r3, put
    cmp r6, r2                      @ restore only what is still ours: a stock paint may have drawn here since
    itt eq
    ldrheq r6, [r12]
    strheq r6, [r0]
    b pnext
put:
    cbz r2, keep                    @ newly drawn: save every pixel it covers
    cmp r6, r2
    beq cover                       @ else only those a stock paint drew since
keep:
    strh r6, [r12]
cover:
    strh r3, [r0]
pnext:
    adds r0, #2
    add.w r12, r12, #2
    subs.w lr, lr, #1
    bne pix
    adds r1, #1
    subs r5, #1
    bne col
next:
    adds r4, #1
    cmp r4, #2 * SEGS
    bne seg
    pop {pc}

HXTRA_SETTING_GET

.ltorg
.balign 4
thresholds:                         @ segment k from -75 + 5 k dBFS: the float bits of its linear peak
    THRESHOLDS
colours:
    COLOURS
.balign 4
io_data:
    .space 68
ring:                               @ 8 windows: input and output peaks
    .space 64
eprev:                              @ the colour each segment is drawn in
    .space 4 * SEGS
esave:                              @ the pixels under each segment
    .space 2 * SEGS * SAVE
