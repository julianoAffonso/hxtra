@ real_costs.s - Real costs' limit check: strict for a block added or a model changed, open for a preset that loads.
@ The stock check has one limit for both, 9000 of the stock costs, so a preset stock saved always loads. Real costs counts some
@ models over what they declare: a preset stock admits may count over LIMIT, and with that limit alone its load stopped at the
@ block that passed it and the unit opened it empty (docs/research/features/real-costs.md, "A preset over the limit").
@ rc_fits, in place of the check 0x28e01e88(DSP, total) -> 1 when the total fits: while a preset's blocks load, up to LOAD_LIMIT;
@ otherwise up to LIMIT, or up to what the open preset counted when it opened, if that is more. So a change that makes such a
@ preset heavier than it opened is refused, and one that does not is let in: a move frees the block and then places it again
@ (0x28e0d5a4: 0x28e0c668, 0x28e0cc80), and a refusal between the two would lose it. An undo or a cheaper model fits the same way.
@ rc_loading, before the loader 0x28e0e5d0(model, path, image) at its one call, 0x28e0251e, in 0x28e024e0, which holds the block
@ model's lock around it. Every writer and the browser's check take that lock, so nobody else sees the load's limit.
@ rc_opened, after the loader, whatever it returned, and after the clear 0x28e0b4ec(model, path, _) at 0x28e02310, under the same
@ lock: the load is over, and the preset opened with what it counts now (a cleared one, no more than the fixed part).
@ Position independent, assembled by tools/m4asm.py.
.syntax unified
.thumb

.include "real_costs.inc"           @ LIMIT, LOAD_LIMIT, from tools/features/real_costs.py
.equ PATHS, 0x43fc                  @ the block model's pointer to its path structs
.equ PATH_SIZE, 0x6484
.equ TOTAL, 0xa88                   @ a path struct's total, counted again after each block placed or freed (0x28dfa978)

.thumb_func
rc_fits:                            @ only r0, r3 and the flags change
    adr r3, rc_state
    ldr r0, [r3]
    cbz r0, 1f
    movw r0, #LOAD_LIMIT
    b 2f
1:  ldr r3, [r3, #4]
    movw r0, #LIMIT
    cmp r3, r0
    it hi
    movhi r0, r3
2:  cmp r1, r0
    ite hi
    movhi r0, #0
    movls r0, #1
    bx lr

.thumb_func
rc_loading:
    adr r3, rc_state
    movs r2, #1
    str r2, [r3]
    bx lr

.thumb_func
rc_opened:
    movw r2, #PATHS
    ldr r0, [r0, r2]
    movw r2, #PATH_SIZE
    mla r0, r2, r1, r0
    ldr r0, [r0, #TOTAL]
    adr r3, rc_state
    movs r2, #0
    str r2, [r3]
    str r0, [r3, #4]
    bx lr

.balign 4
rc_state:
    .word 0                         @ 1 while a preset's blocks load
    .word 0                         @ what the open preset counted when it opened
