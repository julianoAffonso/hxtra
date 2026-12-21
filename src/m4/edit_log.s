@ edit_log.s - a test build's count of the editor commands the host sends, and one more editor command, CMD, that hands the
@ counts to the host and clears them (tools/hx_editlog.py). For telling what HX Edit sends on a given action: HX Edit holds the
@ editor stream while it runs, so the counts are read once it is closed.
@ log_request, before the editor's dispatch (0x28e16354(stream, bytes, count, state)): the request is a MessagePack map whose key
@ 0x64 is the command (docs/research/m4/usb-editor.md). Each command but CMD is counted (a byte, stopping at 255) and put in a ring
@ of the last RING commands.
@ log_cmd: the reply {0x66: seq, 0x67: 0, 0x68: bin8 [the ring's next index, the 124 counts, the ring]}.
@ tools/features/edit_log.py chains log_register after the editor's command registration at boot. Position independent.
.syntax unified
.thumb
.include "usb.inc"                  @ CMD, REGISTER, NO_PARAMS, SEND

.equ COUNT, 0x7c                    @ commands 0..0x7b
.equ RING, 64
.equ REPLY, 2 + 1 + COUNT + RING

.thumb_func
log_register:                       @ after the editor registers its commands at boot: CMD too
    push {r4, lr}
    sub sp, #16
    adr.w r0, log_cmd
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
log_cmd:                            @ r0 the stream, r1 the request {its bytes, their count, the parameter's offset, seq}
    push {r4-r6, lr}
    sub sp, #8
    movs r2, #REPLY
    str r2, [sp]
    ldrh r1, [r1, #0xc]
    movs r2, #0
    adr.w r3, log_reply
    ldr r12, =SEND
    blx r12
    adr.w r3, log_reply + 2         @ sent: start again
    movs r2, #0
    movs r1, #(1 + COUNT + RING)
1:  strb r2, [r3], #1
    subs r1, #1
    bne 1b
    movs r0, #0
    add sp, #8
    pop {r4-r6, pc}

@ log_request(stream, bytes, count, state): before the editor's dispatch
.thumb_func
log_request:
    push {r4-r6, lr}
    cmp r2, #3
    blo 9f
    ldrb r3, [r1]
    and r4, r3, #0xf0
    cmp r4, #0x80                   @ a fixmap
    bne 9f
    and r3, r3, #0x0f               @ its pairs
    adds r4, r1, #1
    adds r5, r1, r2                 @ the end
2:  cbz r3, 9f
    adds r6, r4, #2
    cmp r6, r5
    bhi 9f
    ldrb r6, [r4], #1               @ a key (a positive fixint), then its value's first byte
    ldrb r12, [r4]
    cmp r6, #0x64
    beq 5f
    cmp r12, #0x80                  @ skip the value: a positive fixint, or uint 8, 16 or 32
    blo 3f
    sub r12, r12, #0xcc
    cmp r12, #2
    bhi 9f
    movs r6, #1
    lsl r6, r6, r12
    add r4, r4, r6
3:  adds r4, #1
    subs r3, #1
    b 2b
5:  cmp r12, #0xcc
    bne 6f
    adds r6, r4, #2
    cmp r6, r5
    bhi 9f
    ldrb r12, [r4, #1]
6:  cmp r12, #COUNT
    bhs 9f
    cmp r12, #CMD
    beq 9f
    adr.w r3, log_reply + 3         @ the counts
    ldrb r4, [r3, r12]
    cmp r4, #255
    itt lo
    addlo r4, #1
    strblo r4, [r3, r12]
    ldrb r4, [r3, #-1]              @ the ring's next index
    add r5, r3, #COUNT
    strb r12, [r5, r4]
    adds r4, #1
    and r4, r4, #(RING - 1)
    strb r4, [r3, #-1]
9:  pop {r4-r6, pc}

.ltorg
.align 2
log_reply:
    .byte 0xc4, 1 + COUNT + RING
    .space 1 + COUNT + RING
.align 2
