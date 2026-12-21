@ dsp_frame.inc - for a handler before the DSP stream's receive callback (link, frame) that reads a word HXtra's DSP code puts
@ in the DSP's frames (overload_guard.s, dsp_meter.s, dsp_probe.s): DSP_FRAME_WORD word, tag, magic returns to the caller
@ unless the frame at r1 carries it, and leaves the word in r2, its halfwords swapped back, the tag in its high half.
@ A frame carries it when its word `word` reads `tag` in its high half, its messages stop before that word (word 1's low
@ half: the messages' words, from word 2) and it is a whole frame (`magic` in word 0, the DSP's 0xFACEF00D halfword-swapped:
@ the stock callback drops a frame without it). Uses r0, r3 and r12; r1 is kept.
.macro DSP_FRAME_WORD word, tag, magic
    ldr.w r2, [r1, #4 * \word]
    ror.w r2, r2, #16
    lsrs r3, r2, #16
    movw r12, #\tag
    cmp r3, r12
    it ne
    bxne lr
    ldr r3, [r1, #4]
    lsrs r3, r3, #16                @ word 1's low half: the messages' words, from word 2
    cmp r3, #\word - 2
    it hi
    bxhi lr
    ldr r3, [r1]
    ldr r0, =\magic
    cmp r3, r0
    it ne
    bxne lr
.endm
