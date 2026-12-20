@ dsp_probe.s - a measuring build's reader of what src/sharc/load_probe.asm writes into the DSP's frames, and one more editor
@ command, CMD, that hands it to the host (tools/hx_probe.py).
@ probe_frame, before the DSP stream's receive callback (in the link task): a whole frame (the magic in word 0) whose messages
@ stop before word WORD and whose word WORD reads TAG in its high half carries four words after it: the audio task's count of
@ blocks, the cycles it was busy summed, EMUCLK at the last block, and the stock load word. They are kept as the reply's bytes.
@ probe_cmd: the reply {0x66: seq, 0x67: 0, 0x68: [count, busy, EMUCLK, load word]}, four MessagePack uint32.
@ tools/features/dsp_probe.py chains probe_register after the editor's command registration at boot. Position independent.
.syntax unified
.thumb
.include "usb.inc"                  @ CMD, REGISTER, NO_PARAMS, SEND

.equ TAG, 0x10ad                    @ word WORD's high half (load_probe.asm's TAG)
.equ MAGIC, 0xf00dface              @ word 0, 0xFACEF00D halfword-swapped
.equ WORD, 240
.equ REPLY, 21                      @ 0x94, then four of 0xce and a big-endian uint32

.thumb_func
probe_register:                     @ after the editor registers its commands at boot: CMD too
    push {r4, lr}
    sub sp, #16
    adr.w r0, probe_cmd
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
probe_cmd:                          @ r0 the stream, r1 the request {its bytes, their count, the parameter's offset, seq}
    push {r4-r6, lr}
    sub sp, #8
    movs r2, #REPLY
    str r2, [sp]
    ldrh r1, [r1, #0xc]
    movs r2, #0
    adr.w r3, pb_reply
    ldr r12, =SEND
    blx r12
    add sp, #8
    pop {r4-r6, pc}

@ probe_frame(link, frame): before the DSP stream's receive callback (0x28da6134)
.thumb_func
probe_frame:
    ldr.w r2, [r1, #4 * WORD]
    ror.w r2, r2, #16
    lsrs r3, r2, #16
    movw r12, #TAG
    cmp r3, r12
    it ne
    bxne lr
    ldr r3, [r1, #4]
    lsrs r3, r3, #16                @ word 1's low half: the messages' words, from word 2
    cmp r3, #WORD - 2
    it hi
    bxhi lr
    ldr r3, [r1]
    ldr r0, =MAGIC
    cmp r3, r0
    it ne
    bxne lr
    adr.w r0, pb_reply
    ldr.w r2, [r1, #4 * (WORD + 1)]
    ror.w r2, r2, #16
    rev r2, r2
    str.w r2, [r0, #2]
    ldr.w r2, [r1, #4 * (WORD + 2)]
    ror.w r2, r2, #16
    rev r2, r2
    str.w r2, [r0, #7]
    ldr.w r2, [r1, #4 * (WORD + 3)]
    ror.w r2, r2, #16
    rev r2, r2
    str.w r2, [r0, #12]
    ldr.w r2, [r1, #4 * (WORD + 4)]
    ror.w r2, r2, #16
    rev r2, r2
    str.w r2, [r0, #17]
    bx lr

.ltorg
.align 2
pb_reply:
    .byte 0x94
    .byte 0xce, 0, 0, 0, 0
    .byte 0xce, 0, 0, 0, 0
    .byte 0xce, 0, 0, 0, 0
    .byte 0xce, 0, 0, 0, 0
.align 2
