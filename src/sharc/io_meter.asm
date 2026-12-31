// io_meter.asm - the I/O meters' DSP side: input and Main output sample peaks and K-weighted sums of squares (ITU-R BS.1770),
// sent to the M4 (docs/research/features/io-meters.md). tools/patch_iometer.py puts the K filter's KW_ constants in front.
// The K filter (kw, four calls a block) runs only while the M4 shows a number: the wish comes in USB Input Trim (usbInGain0_1,
// pid 1 of the app's Level gains [99] and [105]) as the code word trim + 1000 * K, K 50 Off or 51 On (src/m4/io_meter.s kw_send),
// which the Level gain 0x80's control function, wrapped here outermost, keeps in IO_WANT and does not hand on; every other
// word goes on to NEXT_CTRL_80 as it came. A filter turned on starts from a clean state.

.equ NEXT_2AAC, 0x8ce11                 // what USB out's writer entered before (stock process code by default)
.equ NEXT_2390, 0x8da6a                 // the meter's
.equ NEXT_261A, 0x8d88a                 // the stereo bus reader's
.equ NEXT_CTRL_80, 0x60f3e2             // the Level gain's control function before ours: another feature's wrapper or stock
.equ GAIN_PID, 1
.equ DRY_CH,  5                         // USB out's channel 5 runs only in the I/O composite, right before the Input block's meters
.equ MAIN_BUS, 2
.equ BLOCK,   16
.equ WINDOW,  75                        // blocks a window: 1200 samples, 25 ms, so 16 make the 400 ms of momentary loudness
.equ TX_BASE, 0xc4cc5                   // the send buffers: DM(TX_BASE) + k * DM(TX_STRIDE), k = 0 or 1
.equ TX_STRIDE, 0xc4cc7
.equ MAGIC,   0xFACEF00D                // a send buffer's first word (the M4 sees its halfwords swapped, as GR's marker)
.equ TAG,     0x4E000000                // bit 24 clear: BCLR keeps it the tag when the count wraps
.equ FIRST,   219                       // the first frame word it writes: 219..224
.equ IRPTEN,  0x1000                    // MODE1: interrupts on

.section dm IO_DM_BASE
IO_ARM:   .space 1                      // path A's Input block meters still to come: 2, 1; 0 at the Main bus (and at boot), -1 after
//                                         path B's channel 5, which runs first
IO_IN:    .space 1                      // the window's peaks as |x| float bits
IO_OUT:   .space 1
IO_N:     .space 1                      // blocks into the window
IO_SEQ:   .space 1                      // word 219 as last sent: TAG over the window count (0 at boot: the tag goes on at each send,
//                                         so the section loads as one zero fill)
IO_I2:    .space 1
IO_WANT:  .space 1                      // 1 while the M4 shows a number (CTRL_80; 0 at boot): kw runs while it is
IO_K:     .space 20                     // per channel (input L, R, output L, R): w1, w2, s1, s2, the window's sum of squares

// Each wrapper first tells whether the call is one of its own and hands every other call on at once. Nothing is saved: the loop
// that runs a graph's members (0x8cb37..0x8cb45, inside the save and restore of 0x8c6f9 and 0x8c74b) keeps nothing in a data
// register, I4, I5 or M4 across a member's call, it loads I0, I1, I2, I8 and I15 for each one, and the stock code handed on to
// loads every data register before it reads it (tests/test_wrapped_entries.py runs it from the stock file). Stock members put
// L4 and L5 back to 0, so these leave L4 at 0. The stock code runs its first, scalar instructions in the MODE1 it is called
// in, so these do too.
.section pm IO_PM_BASE
ENTRY_2AAC:                             // I0 the instance, DM(0, I0) its channel
    R0 = DM(0, I0);
    R2 = DRY_CH;
    COMP(R0, R2);
    IF NE JUMP NEXT_2AAC;
    R4 = -1;                            // path B's Input composite runs first and must not feed the meters: the first channel 5
    R5 = 2;                             // after the Main bus leaves -1, the next one 2
    R0 = DM(IO_ARM);
    R0 = PASS R0;
    IF NE R4 = PASS R5;
    DM(IO_ARM) = R4;
    JUMP NEXT_2AAC;

ENTRY_2390:                             // I1 the meter's 16 samples
    R2 = DM(IO_ARM);
    R2 = PASS R2;
    IF LE JUMP NEXT_2390;               // nothing armed: path B's meters, or any other block's
    R2 = R2 - 1;                        // 1 for L, 0 for R: its state at IO_K + 5 * (1 - R2)
    DM(IO_ARM) = R2;
    L4 = 0;
    I4 = I1;
    R1 = DM(IO_IN);
    R3 = DM(I4, 1);
    LCNTR = BLOCK, DO m_peak UNTIL LCE; // two instructions a sample: the MAX loads the next one (and one word past the last)
      R3 = BCLR R3 BY 31;
m_peak: R1 = MAX(R1, R3), R3 = DM(I4, 1);
    DM(IO_IN) = R1;
    R1 = DM(IO_WANT);
    R1 = PASS R1;
    IF EQ JUMP NEXT_2390;               // no number shows: the peak alone
    I4 = I1;
    R1 = R2 + R2;
    R1 = R1 + R1;
    R1 = R1 + R2;
    R3 = IO_K + 5;
    R3 = R3 - R1;
    I5 = R3;
    CALL kw;
    JUMP NEXT_2390;

ENTRY_261A:                             // I0 the instance (DM(0, I0) its bus), I2 its 2 x 16 output words
    R0 = DM(0, I0);
    R1 = MAIN_BUS;
    COMP(R0, R1);
    IF NE JUMP NEXT_261A;               // the phones' bus
    DM(IO_I2) = I2;
    CALL NEXT_261A;
    R0 = 0;
    DM(IO_ARM) = R0;                    // an arm no meter took must not catch a later meter
    L4 = 0;
    I4 = DM(IO_I2);
    R1 = DM(IO_OUT);
    R2 = DM(I4, 1);
    LCNTR = 2 * BLOCK, DO b_peak UNTIL LCE;
      R2 = BCLR R2 BY 31;
b_peak: R1 = MAX(R1, R2), R2 = DM(I4, 1);
    DM(IO_OUT) = R1;
    R0 = DM(IO_WANT);
    R0 = PASS R0;
    IF EQ JUMP b_count;                 // no number shows: the peak alone
    I4 = DM(IO_I2);                     // L in words 0..15, R in 16..31
    I5 = IO_K + 10;
    CALL kw;
    I5 = IO_K + 15;
    CALL kw;
b_count:
    R0 = DM(IO_N);
    R0 = R0 + 1;
    DM(IO_N) = R0;
    R1 = WINDOW;
    COMP(R0, R1);
    IF LT RTS;
    F5 = DM(IO_K + 14);                 // output's sum: L + R
    F3 = DM(IO_K + 19);
    F5 = F5 + F3;
    F6 = DM(IO_K + 4);                  // input's
    F3 = DM(IO_K + 9);
    F6 = F6 + F3;
    R0 = DM(IO_SEQ);
    R0 = R0 + 1;
    R3 = TAG;
    R0 = R0 OR R3;
    R0 = BCLR R0 BY 24;
    DM(IO_SEQ) = R0;
    R1 = DM(IO_IN);
    R2 = DM(IO_OUT);
    R4 = DM(TX_BASE);
    R4 = PASS R4;
    IF EQ JUMP b_sent;                  // no link yet: address 0 is an IOP register, not a frame
    I4 = R4;
    R7 = MODE1;
    BIT CLR MODE1 IRPTEN;               // no refill between a frame's checks and its words (as overload_guard.asm's ay_frame)
    NOP;
    LCNTR = 2, DO b_frame UNTIL LCE;    // words 220..224 first, 219 last: a frame sent half written fails the M4's check
      R4 = DM(0, I4);
      R3 = MAGIC;
      COMP(R4, R3);
      IF NE JUMP b_next;                // not a frame: the pointer is not what dsp-link.md found
      R4 = DM(1, I4);                   // its payload's length (word 1's low half), from word 2
      R4 = FEXT R4 BY 0:16;
      R3 = FIRST - 2;
      COMP(R4, R3);
      IF GT JUMP b_next;                // a message reaches word FIRST: the frame keeps it, and the M4 the last window
      DM(220, I4) = R1;
      DM(221, I4) = R2;
      DM(223, I4) = R5;
      DM(224, I4) = R6;
      R3 = R0 XOR R1;
      R3 = R3 XOR R2;
      R3 = R3 XOR R5;
      R3 = R3 XOR R6;
      DM(222, I4) = R3;
      DM(219, I4) = R0;
b_next:
      R4 = I4;
      R3 = DM(TX_STRIDE);
      R4 = R4 + R3;
b_frame: I4 = R4;
    MODE1 = R7;
b_sent:
    R0 = 0;
    DM(IO_N) = R0;
    DM(IO_IN) = R0;
    DM(IO_OUT) = R0;
    DM(IO_K + 4) = R0;
    DM(IO_K + 9) = R0;
    DM(IO_K + 14) = R0;
    DM(IO_K + 19) = R0;
    RTS;

kw:                                     // I4 16 samples, left past them; I5 a channel's state; uses R0..R3 and R5..R14
    R8 = KW_NA1;                        // the shelf over b0 (the M4 adds b0 squared back): w = x - a1 w1 - a2 w2, y = x + G1 w1 + G2 w2
    R9 = KW_NA2;
    R10 = KW_G1;
    R11 = KW_G2;
    R12 = KW_NC1;                       // the high-pass, transposed so its state stays near the signal's size: v = y + s1,
    R13 = KW_NC2;                       // s1 = s2 - 2 y - c1 v, s2 = y - c2 v
    F2 = DM(0, I5);
    F3 = DM(1, I5);
    F6 = DM(2, I5);
    F7 = DM(3, I5);
    F14 = DM(4, I5);
    LCNTR = BLOCK, DO k_loop UNTIL LCE;
      F0 = DM(I4, 1);
      F1 = F2 * F10;
      F5 = F0 + F1;
      F1 = F3 * F11;
      F5 = F5 + F1;
      F1 = F2 * F8;
      F0 = F0 + F1;
      F1 = F3 * F9;
      F3 = PASS F2;
      F2 = F0 + F1;
      F0 = F5 + F6;
      F1 = F0 * F12;
      F6 = F7 - F5;
      F6 = F6 - F5;
      F6 = F6 + F1;
      F1 = F0 * F13;
      F7 = F5 + F1;
      F0 = F0 * F0;
k_loop: F14 = F14 + F0;
    DM(4, I5) = F14;
    F1 = F14 - F14;                     // 0 while the sum is finite
    IF NE RTS;                          // a NaN or an infinity came: the state from before its block stays, for the next window
    DM(0, I5) = F2;
    DM(1, I5) = F3;
    DM(2, I5) = F6;
    DM(3, I5) = F7;
    RTS;

CTRL_80:                                // (pid R4, the value at R8, the gain's state R12): a C function, scratch R0-R2 R4 R8 R12 I4
    R2 = GAIN_PID;
    COMP(R4, R2);
    IF NE JUMP NEXT_CTRL_80;
    I4 = R8;
    R0 = DM(0, I4);
    R2 = KWK_LO;
    COMP(F0, F2);
    IF LT JUMP NEXT_CTRL_80;
    R2 = KWK_HI;
    COMP(F0, F2);
    IF GE JUMP NEXT_CTRL_80;            // not ours: as it came
    R1 = 0;
    R2 = KWK_ON;
    COMP(F0, F2);
    IF LT JUMP c_set;                   // Off
    R2 = DM(IO_WANT);
    R2 = PASS R2;
    IF NE JUMP c_ret;                   // On already (the M4 sends it at every preset's load): the filters carry on
    I4 = IO_K;                          // turned on: the filters start from silence, whatever a state held (a NaN stays for
    LCNTR = 20, DO c_clean UNTIL LCE;   // good). kw is not running: IO_WANT is 0, and this task does not interrupt the audio task
c_clean: DM(I4, 1) = R1;
    R1 = 1;
c_set:
    DM(IO_WANT) = R1;
c_ret:
    R0 = 0;                             // ours stops here: the M4 sends the plain trim after it
    I12 = DM(M7, I6);
    JUMP (M14, I12) (DB);
    NOP;
    RFRAME;
