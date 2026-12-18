// io_meter.asm - the I/O meters' DSP side: input and Main output sample peaks, sent to the M4 (docs/research/features/io-meters.md).

.equ PEYEN,   0x200000
.equ BDCST9,  0x400000
.equ NEXT_2AAC, 0x8ce11                 // what USB out's writer entered before (stock process code by default)
.equ NEXT_2390, 0x8da6a                 // the meter's
.equ NEXT_261A, 0x8d88a                 // the stereo bus reader's
.equ DRY_CH,  5                         // USB out's channel 5 runs only in the I/O composite, right before the Input block's meters
.equ MAIN_BUS, 2
.equ BLOCK,   16
.equ WINDOW,  64                        // blocks a window: 1024 samples, 21.3 ms
.equ TX_BASE, 0xc4cc5                   // the send buffers: DM(TX_BASE) + k * DM(TX_STRIDE), k = 0 or 1
.equ TX_STRIDE, 0xc4cc7
.equ MAGIC,   0xFACEF00D                // a send buffer's first word (the M4 sees its halfwords swapped, as GR's marker)
.equ TAG,     0x4E000000                // bit 24 clear: BCLR keeps it the tag when the count wraps

.section dm IO_DM_BASE
IO_ARM:   .space 1                      // the Input block's meters still to come
IO_IN:    .space 1                      // the window's peaks as |x| float bits
IO_OUT:   .space 1
IO_N:     .space 1                      // blocks into the window
IO_SEQ:   .word TAG                     // TAG over the window count: word 219
IO_I0:    .space 1
IO_I2:    .space 1
IO_SAVE:  .space 8

.section pm IO_PM_BASE
ENTRY_2AAC:                             // I0 the instance, DM(0, I0) its channel
    DM(IO_SAVE + 0) = MODE1;
    BIT CLR MODE1 PEYEN | BDCST9;
    NOP;
    DM(IO_SAVE + 1) = R0;
    DM(IO_SAVE + 2) = R1;
    R0 = DM(0, I0);
    R1 = DRY_CH;
    COMP(R0, R1);
    IF NE JUMP a_out;
    R0 = 2;
    DM(IO_ARM) = R0;
a_out:
    R0 = DM(IO_SAVE + 1);
    R1 = DM(IO_SAVE + 2);
    MODE1 = DM(IO_SAVE + 0);
    NOP;
    JUMP NEXT_2AAC;

ENTRY_2390:                             // I1 the meter's 16 samples
    DM(IO_SAVE + 0) = MODE1;
    BIT CLR MODE1 PEYEN | BDCST9;
    NOP;
    DM(IO_SAVE + 1) = R0;
    R0 = DM(IO_ARM);
    R0 = PASS R0;
    IF EQ JUMP m_none;
    R0 = R0 - 1;
    DM(IO_ARM) = R0;
    DM(IO_SAVE + 2) = R1;
    DM(IO_SAVE + 3) = R2;
    DM(IO_SAVE + 4) = I4;
    DM(IO_SAVE + 5) = L4;
    L4 = 0;
    I4 = I1;
    R1 = DM(IO_IN);
    LCNTR = BLOCK, DO m_peak UNTIL LCE;
      R2 = DM(I4, 1);
      R2 = BCLR R2 BY 31;
m_peak: R1 = MAX(R1, R2);
    DM(IO_IN) = R1;
    R1 = DM(IO_SAVE + 2);
    R2 = DM(IO_SAVE + 3);
    I4 = DM(IO_SAVE + 4);
    L4 = DM(IO_SAVE + 5);
m_none:
    R0 = DM(IO_SAVE + 1);
    MODE1 = DM(IO_SAVE + 0);
    NOP;
    JUMP NEXT_2390;

ENTRY_261A:                             // I0 the instance (DM(0, I0) its bus), I2 its 2 x 16 output words
    DM(IO_I0) = I0;
    DM(IO_I2) = I2;
    CALL NEXT_261A;
    DM(IO_SAVE + 0) = MODE1;
    BIT CLR MODE1 PEYEN | BDCST9;
    NOP;
    DM(IO_SAVE + 1) = R0;
    DM(IO_SAVE + 2) = R1;
    DM(IO_SAVE + 3) = R2;
    DM(IO_SAVE + 4) = I4;
    DM(IO_SAVE + 5) = L4;
    I4 = DM(IO_I0);
    R0 = DM(0, I4);
    R1 = MAIN_BUS;
    COMP(R0, R1);
    IF NE JUMP b_out;
    R0 = 0;
    DM(IO_ARM) = R0;                    // an arm no meter took must not catch a later meter
    L4 = 0;
    I4 = DM(IO_I2);
    R1 = DM(IO_OUT);
    LCNTR = 2 * BLOCK, DO b_peak UNTIL LCE;
      R2 = DM(I4, 1);
      R2 = BCLR R2 BY 31;
b_peak: R1 = MAX(R1, R2);
    DM(IO_OUT) = R1;
    R0 = DM(IO_N);
    R0 = R0 + 1;
    DM(IO_N) = R0;
    R1 = WINDOW;
    COMP(R0, R1);
    IF LT JUMP b_out;
    DM(IO_SAVE + 6) = R3;
    DM(IO_SAVE + 7) = R4;
    R0 = DM(IO_SEQ);
    R0 = R0 + 1;
    R0 = BCLR R0 BY 24;
    DM(IO_SEQ) = R0;
    R1 = DM(IO_IN);
    R2 = DM(IO_OUT);
    I4 = DM(TX_BASE);
    LCNTR = 2, DO b_frame UNTIL LCE;    // words 220..222 first, 219 last: a frame sent half written fails the M4's check
      R4 = DM(0, I4);
      R3 = MAGIC;
      COMP(R4, R3);
      IF NE JUMP b_next;                // not a frame: the pointer is not what dsp-link.md found
      DM(220, I4) = R1;
      DM(221, I4) = R2;
      R3 = R0 XOR R1;
      R3 = R3 XOR R2;
      DM(222, I4) = R3;
      DM(219, I4) = R0;
b_next:
      R4 = I4;
      R3 = DM(TX_STRIDE);
      R4 = R4 + R3;
b_frame: I4 = R4;
    R0 = 0;
    DM(IO_N) = R0;
    DM(IO_IN) = R0;
    DM(IO_OUT) = R0;
    R3 = DM(IO_SAVE + 6);
    R4 = DM(IO_SAVE + 7);
b_out:
    R0 = DM(IO_SAVE + 1);
    R1 = DM(IO_SAVE + 2);
    R2 = DM(IO_SAVE + 3);
    I4 = DM(IO_SAVE + 4);
    L4 = DM(IO_SAVE + 5);
    MODE1 = DM(IO_SAVE + 0);
    NOP;
    RTS;
