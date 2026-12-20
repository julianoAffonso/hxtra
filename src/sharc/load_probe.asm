// load_probe.asm - a measuring build's stand-in for overload_guard.asm at the audio task's wait (HX_LOAD_PROBE=1 with
// HX_OVERLOAD_GUARD=1; tools/patch_overload.py). It gives no block away. Each block it adds the cycles the audio task was busy
// (EMUCLK from the last wait's end to this wait's start) to a sum, counts the block, and writes the count, the sum, EMUCLK and
// the stock load word into words WORD.. of both outgoing SPI frames, for src/m4/dsp_probe.s to hand to the host.
.equ SEM,        0xc5b3c                // the audio task's semaphore
.equ WAIT,       0x8eaf4                // the stock wait
.equ WAIT_RET,   0x8eb11                // the stock wait's own return
.equ FRAME0,     0xc4cc5                // the first outgoing SPI frame, 0 until the link is set up
.equ FRAME_STEP, 0xc4cc7                // the second's distance from the first
.equ IDLE,       0xc2fd5                // the stock load word (docs/research/KIT_UNIT_MEASUREMENTS.md)
.equ WORD,       240                    // TAG | the count's low 16 bits; then the count, the sum, EMUCLK, the load word
.equ WORD1,      241
.equ WORD2,      242
.equ WORD3,      243
.equ WORD4,      244
.equ TAG,        0x10AD0000
.equ IRPTEN,     0x1000                 // MODE1: interrupts on

.section dm AY_DM_BASE
LP_L:   .space 1                        // EMUCLK when the last wait ended
LP_N:   .space 1                        // blocks
LP_B:   .space 1                        // the cycles the audio task was busy, summed (wraps)

.section pm AY_PM_BASE
ay_wait:
    R0 = EMUCLK;
    R1 = DM(LP_L);
    R0 = R0 - R1;
    R1 = DM(LP_B);
    R0 = R0 + R1;
    DM(LP_B) = R0;
    R4 = SEM;
    CJUMP WAIT (DB);
    DM(I7, M7) = R2;
    DM(I7, M7) = PC;
    R0 = EMUCLK;
    DM(LP_L) = R0;
    R1 = DM(LP_N);
    R1 = R1 + 1;
    DM(LP_N) = R1;
    R1 = DM(FRAME0);
    R1 = PASS R1;
    IF EQ JUMP WAIT_RET;                // no link yet
    R8 = MODE1;
    BIT CLR MODE1 IRPTEN;               // no refill between the length check and the writes
    NOP;
    CALL lp_frame;
    R2 = DM(FRAME_STEP);
    R1 = R1 + R2;
    CALL lp_frame;
    MODE1 = R8;
    JUMP WAIT_RET;

lp_frame:                               // the frame at R1: words WORD.., unless its payload reaches them; uses R0, R2, R4, I4
    I4 = R1;
    R2 = DM(1, I4);
    R2 = FEXT R2 BY 0:16;
    R4 = WORD - 2;
    COMP(R2, R4);
    IF GT RTS;
    R0 = DM(LP_N);
    DM(WORD1, I4) = R0;
    R0 = FEXT R0 BY 0:16;
    R2 = TAG;
    R0 = R0 OR R2;
    DM(WORD, I4) = R0;
    R0 = DM(LP_B);
    DM(WORD2, I4) = R0;
    R0 = DM(LP_L);
    DM(WORD3, I4) = R0;
    R0 = DM(IDLE);
    DM(WORD4, I4) = R0;
    RTS;
