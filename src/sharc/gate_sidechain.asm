// gate_sidechain.asm - Input Sidechain on the Noise Gate block: its gate keyed by the input, as the Input block's gate hears it (#131).
// The Noise Gate runs the gate core, primitive 0x2720, which gates the 16 samples at I1 by the key at I1 + 16 into I2.
// The core's control function takes the Noise Gate's Input Sidechain knob (tools/patch_sidechain.py's writers, pid SC_PID) into
// a table by core instance (its state: I0 here, R12's first word there) and counts the entries with the knob On in SC_ON. A
// core with the knob On gets SC_CAP as its key, if a capture came since its last block (else its own key, as stock), and asks
// for the next block's capture (SC_NEED). While SC_NEED is not 0, the Input block's jack reader, primitive 0x2a94 (only in the
// Input block, ahead of its meters), arms SC_ARM: the next two meters, primitive 0x2390, are the Input block's on L and R.
// The Input block runs twice a block, path B's (root member 0) and then path A's (26), before any block (from member 28): the
// first armed pair after the gates ran is path B's and is left alone (SC_ALT 0), the second, path A's, leaves (L + R) / 2 in
// SC_CAP, whether the Input gate runs or not. With no knob On anywhere, every core, jack reader and meter costs 3 instructions.
// Nothing is saved: the loop that runs the members keeps nothing in a data register, I4, I5 or M4 across a call, and the stock
// code of all three loads every register before it reads it (docs/research/sharc/app-graph.md, The member loop).
// tools/patch_sidechain.py places it in Block 3 (SC_DM_BASE, SC_PM_BASE), and CTRL_2720 in the stock code of an unused primitive
// (SC_CTRL_PM, tools/block3.py STOCK_PM): at most 56 instructions there.

.equ ORIG,    0x8e8f2                   // the gate core's stock process code
.equ ORIG_2A94, 0x8cdbb                 // the jack reader's
.equ ORIG_2390, 0x8da6a                 // the meter's
.equ HALF,    0x3F000000
.equ ORIG_CTRL_2720, 0x614b8b           // and its stock control function (compiled C, VISA code in DDR2)
.equ SC_PID,  100                       // Input Sidechain (0 or 1)
.equ N_INST,  16                        // cores tracked: eight stereo Noise Gates
.equ ENT,     4                         // an entry: state, Input Sidechain, last call's tick, captures seen
.equ FOUND,   2 * ENT                   // the search leaves I4 this far past the entry it found
.equ BLOCK,   16                        // samples a call
.equ NEED,    2                         // blocks the capture goes on after the last call of a core with the knob On

.section dm SC_DM_BASE
SC_ON:    .space 1                      // entries with the knob On (the control function counts them)
SC_NEED:  .space 1                      // captures still wanted: NEED after a core with the knob On ran, one less a capture
SC_ARM:   .space 1                      // the Input block's meters still to come: 2 (L), 1 (R)
SC_ALT:   .space 1                      // 0: the next armed pair of meters is path B's; 1: path A's, the one to capture
SC_TICK:  .space 1                      // calls of any core with the knob On and new ones: entries' ages
SC_SEQ:   .space 1                      // captures so far
SC_CTMP:  .space 1
SC_CAP:   .space 16
SC_TAB:   .space 64                     // N_INST entries of ENT words
SC_END:   .space 5                      // the search's sentinel entry (its knob word stays 0), and the word it reads past it

.section pm SC_PM_BASE
ENTRY_2720:
    R0 = DM(SC_ON);
    R0 = PASS R0;
    IF EQ JUMP ORIG;                    // no Noise Gate has the knob On: as stock
    R0 = I0;
    DM(SC_END) = R0;
    L4 = 0;
    I4 = SC_TAB;
    R1 = DM(I4, ENT);
s_find:
    COMP(R1, R0), R1 = DM(I4, ENT);
    IF NE JUMP s_find;
    R1 = DM(1 - FOUND, I4);
    R1 = PASS R1;
    IF EQ JUMP ORIG;                    // Input Sidechain Off, or no knob write seen (the Input block's own gate): as stock
    R1 = DM(SC_TICK);
    R1 = R1 + 1;
    DM(SC_TICK) = R1;
    DM(2 - FOUND, I4) = R1;
    R1 = NEED;
    DM(SC_NEED) = R1;                   // the next block's capture, please
    R1 = 0;
    DM(SC_ARM) = R1;                    // meters still armed for didn't run
    DM(SC_ALT) = R1;                    // the next armed pair is path B's
    R1 = DM(SC_SEQ);
    R2 = DM(3 - FOUND, I4);
    COMP(R1, R2);
    IF EQ JUMP ORIG;                    // nothing captured since its last block: its own key
    DM(3 - FOUND, I4) = R1;
    I4 = SC_CAP;
    I5 = I1;
    L5 = 0;
    MODIFY(I5, BLOCK);
    LCNTR = BLOCK, DO s_c UNTIL LCE;
      R1 = DM(I4, 1);
s_c:  DM(I5, 1) = R1;
    JUMP ORIG;

ENTRY_2A94:
    R0 = DM(SC_NEED);
    R0 = PASS R0;
    IF LE JUMP ORIG_2A94;               // no gate asked for the key lately
    R0 = 2;
    DM(SC_ARM) = R0;
    JUMP ORIG_2A94;

ENTRY_2390:
    R2 = DM(SC_ARM);
    R2 = PASS R2;
    IF EQ JUMP ORIG_2390;
    R1 = R2 - 1;                        // 1 after L, 0 after R
    DM(SC_ARM) = R1;
    R3 = DM(SC_ALT);
    R3 = PASS R3;
    IF NE JUMP m_take;
    R1 = PASS R1;                       // path B's pair: path A's comes before any gate reads the capture
    IF NE JUMP ORIG_2390;
    R1 = 1;
    DM(SC_ALT) = R1;                    // after its R: the next pair is path A's
    JUMP ORIG_2390;
m_take:
    L4 = 0;
    L5 = 0;
    I4 = I1;
    I5 = SC_CAP;
    R3 = HALF;
    R1 = PASS R1;
    IF EQ JUMP m_r;
    LCNTR = BLOCK, DO m_l UNTIL LCE;    // L: half of it
      F1 = DM(I4, 1);
      F1 = F1 * F3;
m_l:  DM(I5, 1) = F1;
    JUMP ORIG_2390;
m_r:
    LCNTR = BLOCK, DO m_rl UNTIL LCE;   // R: plus half of it, and the capture is whole
      F1 = DM(I4, 1);
      F1 = F1 * F3;
      F2 = DM(0, I5);
      F1 = F1 + F2;
m_rl: DM(I5, 1) = F1;
    R1 = DM(SC_SEQ);
    R1 = R1 + 1;
    DM(SC_SEQ) = R1;
    R1 = DM(SC_NEED);
    R1 = R1 - 1;
    DM(SC_NEED) = R1;
    JUMP ORIG_2390;

.section pm SC_CTRL_PM
CTRL_2720:                              // (pid R4, the value at R8, the core's state R12): a C function
    R2 = R4;
    R1 = SC_PID;
    COMP(R2, R1);
    IF NE JUMP ORIG_CTRL_2720;
    I4 = R8;
    R1 = 1;
    R8 = DM(0, I4);
    R8 = PASS R8;
    IF NE R8 = PASS R1;
    I4 = R12;
    R0 = DM(0, I4);
    I4 = SC_TAB;
    R2 = N_INST;
sc_find:                                // counted, as the process code may move the sentinel under it
    R1 = DM(0, I4);
    COMP(R1, R0);
    IF EQ JUMP sc_set;
    MODIFY(I4, ENT);
    R2 = R2 - 1;
    IF NE JUMP sc_find;
    DM(SC_CTMP) = R0;                   // a new core: the entry idle longest
    R0 = DM(SC_TICK);
    R0 = R0 + 1;                        // a new one counts too: no two entries share a stamp
    DM(SC_TICK) = R0;
    R4 = 0;
    I4 = SC_TAB;
    R12 = I4;
    R2 = N_INST;
sc_old:
    R1 = DM(0, I4);
    R1 = PASS R1;
    IF EQ JUMP sc_new;                  // a free one
    R1 = DM(2, I4);
    R1 = R0 - R1;
    COMPU(R1, R4);
    IF LE JUMP sc_next;
    R4 = PASS R1;
    R12 = I4;
sc_next:
    MODIFY(I4, ENT);
    R2 = R2 - 1;
    IF NE JUMP sc_old;
    I4 = R12;
sc_new:
    R1 = DM(SC_CTMP);
    DM(0, I4) = R1;
    DM(2, I4) = R0;
    R1 = DM(SC_SEQ);
    DM(3, I4) = R1;
sc_set:
    R1 = DM(1, I4);                     // SC_ON: the entries with the knob On (a reused entry's old word counts out)
    DM(1, I4) = R8;
    R1 = R8 - R1;
    R2 = DM(SC_ON);
    R2 = R2 + R1;
    DM(SC_ON) = R2;
    R0 = 0;
    I12 = DM(M7, I6);
    JUMP (M14, I12) (DB);
    NOP;
    RFRAME;
