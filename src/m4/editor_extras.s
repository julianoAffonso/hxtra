@ editor_extras.s - Editor extras: what a USB editor needs of an HXtra build and the stock editor service does not give
@ (tools/features/editor_extras.py, docs/research/features/editor-extras.md).
@ ee_set takes the place of editor command 0x19's second handler (set Global Setting, 0x28e1b310): a virtual setting's ID
@ (tools/setting_ids.py VIRTUAL) is stored through the engine's virt_set, after the checks a knob turn passes (an int, within the
@ setting's limits; virt_set refuses a removed choice), and answered as a stock write is. Every other ID goes to the stock
@ handler. A setting whose feature acts on a change has a line in EE_HOOKS: its function runs before and after a virtual ID's
@ store, and after a stock ID's write.
@ ee_status is one more editor command, CMD: the reply's result is the MessagePack map ee_template, with the DSP's measured load
@ and how many readings came (src/m4/dsp_meter.s load_now) and the input and Main output peaks (src/m4/io_meter.s's ring) as the build has them.
@ tools/features/editor_extras.py chains ee_register after the editor's command registration at boot. Position independent.
.syntax unified
.thumb
.include "usb.inc"                  @ CMD, REGISTER, NO_PARAMS, SEND
.include "extras.inc"               @ EE_VIRT, EE_LOAD, EE_IO and the addresses they need; ERROR_REPLY, SET_STOCK; EE_HOOKS

.equ INT, 2                         @ a setting value's type, as the stock parser 0x28de8ff4 leaves it at request + 0x14
.equ VERSION, 2                     @ of the reply: raise it when a key changes its meaning or one is added (2: key 6)
.equ REPLY, 32                      @ ee_template's bytes
.equ F_LOAD, 1                      @ the flags: a load reading came
.equ F_PEAKS, 2                     @ a window of peaks came
.equ F_SET, 4                       @ 0x19 writes virtual settings
.equ RING, IO_RING_N                @ io_meter.s's ring, its size from extras.inc: windows of {input peak, output peak}, float bits

.thumb_func
ee_register:                        @ after the editor registers its commands at boot: CMD too
    push {r4, lr}
    sub sp, #16
    adr.w r0, ee_status
    orr r0, r0, #1
    ldr r1, =NO_PARAMS
    movs r2, #0
    str r0, [sp, #4]
    str r1, [sp, #8]
    str r2, [sp, #12]
    movs r0, #CMD
    add r1, sp, #4
    ldr r3, =REGISTER
    blx r3
    add sp, #16
    pop {r4, pc}

.thumb_func
ee_status:                          @ r0 the stream, r1 the request {its bytes, their count, the parameter's offset, seq}
    push {r4-r9, lr}
    sub sp, #44                     @ +0 the sender's stack argument; +8 the reply
    mov r7, r0
    ldrh r6, [r1, #0xc]
    add r4, sp, #8
    adr.w r0, ee_template
    movs r1, #0
1:  ldrb r2, [r0, r1]
    strb r2, [r4, r1]
    adds r1, #1
    cmp r1, #REPLY
    blo 1b
    movs r5, #EE_VIRT * F_SET
.if EE_LOAD
    ldr r0, =LOAD_NOW
    ldr r1, [r0, #LOAD_READINGS]    @ the readings load_frame has taken: it stores the load, then the count
    ldr r0, [r0]                    @ the load in per cent, bit 16 set once a reading came
    lsrs r2, r0, #16
    beq 2f
    orr r5, r5, #F_LOAD
    strb r0, [r4, #7]
    mov r0, r1
    add.w r1, r4, #28
    bl put32
2:
.endif
.if EE_IO
    ldr r0, =IO_DATA
    ldr r3, [r0, #IO_W]             @ the windows the frame handler has put in the ring: it stores the entry, then the count
    cbz r3, 5f
    orr r5, r5, #F_PEAKS
    adr.w r0, ee_seen
    ldr r1, [r0]
    str r3, [r0]
    subs r1, r3, r1                 @ the windows since the last reply: all of them, or the ring's RING at most
    it eq
    moveq r1, #1                    @ none new: the last one again
    cmp r1, #RING
    it hi
    movhi r1, #RING
    subs r1, r3, r1                 @ the first one to read
    ldr r12, =IO_RING
    movs r0, #0                     @ the highest input peak, then output's: |x| float bits order as the magnitudes do
    movs r2, #0
3:  and r8, r1, #RING - 1
    add.w r8, r12, r8, lsl #3
    ldr.w r9, [r8]
    cmp r9, r0
    it hi
    movhi r0, r9
    ldr.w r9, [r8, #4]
    cmp r9, r2
    it hi
    movhi r2, r9
    adds r1, #1
    cmp r1, r3
    bne 3b
    add.w r1, r4, #10
    bl put32
    mov r0, r2
    add.w r1, r4, #16
    bl put32
    mov r0, r3
    add.w r1, r4, #22
    bl put32
5:
.endif
    strb r5, [r4, #4]
    movs r0, #REPLY
    str r0, [sp]
    mov r0, r7
    mov r1, r6
    movs r2, #0
    mov r3, r4
    ldr r12, =SEND
    blx r12
    movs r0, #0
    add sp, #44
    pop {r4-r9, pc}

put32:                              @ r0 a word, r1 where: its four bytes, the highest first, as MessagePack takes them; r2, r3 kept
    lsrs r8, r0, #24
    strb.w r8, [r1]
    lsrs r8, r0, #16
    strb.w r8, [r1, #1]
    lsrs r8, r0, #8
    strb.w r8, [r1, #2]
    strb r0, [r1, #3]
    bx lr

.if EE_VIRT
.thumb_func
ee_set:                             @ (stream, request): the request's ID (u16) at +0x10, its value {type, value} at +0x14
    ldrh r2, [r1, #0x10]
    sub.w r3, r2, #VIRT_FIRST
    cmp r3, #VIRT_LAST - VIRT_FIRST
    bls ee_virtual
    push {r0, r1, r4, lr}           @ a stock ID: the stock handler, which replies, then the setting's hook if it has one
    mov r0, r2
    bl ee_hook
    movs r4, r0
    pop {r0, r1}
    bne 1f
    pop.w {r4, lr}
    ldr r12, =SET_STOCK
    bx r12
1:  ldr r12, =SET_STOCK
    blx r12
    mov r3, r4
    mov r4, r0
    blx r3
    mov r0, r4
    pop {r4, pc}

ee_virtual:
    push {r4-r7, lr}
    sub sp, #52                     @ +0 the sender's stack argument; +8 the setting's limits, a 40-byte record
    mov r4, r0
    mov r5, r1
    mov r6, r2
    mov r0, r6
    bl ee_hook
    mov r7, r0
    ldrb r0, [r5, #0x14]
    cmp r0, #INT
    bne 7f                          @ a float, a bool, nil: not a value of a virtual setting
    mov r0, r6
    add r1, sp, #8
    ldr r12, =LIMITS                @ the engine's: -3 for an ID no setting of this build has
    blx r12
    cmp r0, #0
    blt 8f
    ldr r1, [r5, #0x18]
    ldr r0, [sp, #8 + 20]           @ min
    cmp r1, r0
    blt 7f
    ldr r0, [sp, #8 + 28]           @ max
    cmp r1, r0
    bgt 7f                          @ out of range: refused, where the engine's store would clamp it
    ldr r0, [sp, #8 + 12]           @ the value it has now, as the engine's fill gives it
    cmp r1, r0
    beq 3f                          @ the same again: no store, so the Globals file stays saved, no hook and no repaint
    cbz r7, 1f
    blx r7                          @ the feature, in step with the value before
1:  mov r0, r6
    ldr r1, [r5, #0x18]
    ldr r12, =VIRT_SET              @ 0, or -22 for a removed choice's number
    blx r12
    cmp r0, #0
    blt 8f
    cbz r7, 2f
    blx r7                          @ the feature, as after a knob turn
2:  movs r0, #1                     @ a repaint of the view showing, as the paints read the settings: lists B and A, as a
    movs r1, #1                     @ setting may show in either (Home and the Edit view's bottom half are list A's)
    ldr r12, =REDRAW
    blx r12
3:  movs r0, #1
    str r0, [sp]
    mov r0, r4
    ldrh r1, [r5, #0xc]
    movs r2, #0
    adr.w r3, ee_nil
    ldr r12, =SEND                  @ status 0 and nil, as the stock handler replies
    blx r12
    b 9f
7:  mvn r0, #21
8:  mov r2, r0
    mov r0, r4
    ldrh r1, [r5, #0xc]
    ldr r12, =ERROR_REPLY           @ (stream, seq, error), as the stock handler answers a write the setter refused
    blx r12
9:  add sp, #52
    pop {r4-r7, pc}

ee_hook:                            @ r0 an ID -> r0 its feature's function (bit 0 set), or 0; the flags as r0 leaves them
    adr.w r1, ee_hooks
1:  ldr r2, [r1], #8
    adds r3, r2, #1
    beq 2f
    cmp r2, r0
    bne 1b
    ldr r0, [r1, #-4]
    bx lr
2:  movs r0, #0
    bx lr
.endif

.ltorg
.balign 4
.if EE_IO
ee_seen:                            @ io_meter.s's window count at the last reply
    .word 0
.endif
.if EE_VIRT
ee_hooks:                           @ ID, function; -1 ends
    EE_HOOKS
    .word -1
.endif
ee_template:                        @ {0: VERSION, 1: flags, 2: the load in per cent, 3: input peak, 4: output peak, 5: windows,
    .byte 0x87, 0x00, VERSION, 0x01, 0  @ 6: load readings}
    .byte 0x02, 0xcc, 0
    .byte 0x03, 0xca, 0, 0, 0, 0
    .byte 0x04, 0xca, 0, 0, 0, 0
    .byte 0x05, 0xce, 0, 0, 0, 0
    .byte 0x06, 0xce, 0, 0, 0, 0
ee_nil:
    .byte 0xc0
.balign 4
