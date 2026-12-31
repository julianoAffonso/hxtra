// bass_block.asm - the Bassist block's kernel: guitar in, one bass voice an octave down, out. Made by tools/suboct/block/kernel.py from
// the steps of the study's follow.c; do not edit by hand.
// With the level stage (tools/suboct/block/level.py): lv_in, called by step, the shut-offs it sets and its
// 26 words of the instance.
//
// Called once per 16 samples with I0 the instance (543 words), I1 the input, I2 the output. Knobs (the generic store puts
// pid p in DM(p, I0)): DM(5) Voice 0..4, DM(6) Range, DM(7) Body, DM(8) Tone 0..10, DM(9) Level (dB), DM(10) On (the block's
// on/off). The caller saves R0-R15, I4-I7, L4-L7 and MODE1 (tools/suboct/block/pack.py).
.section dm BS_DM_BASE
BS_CON:
    .word 0x3f7c55e1, 0x3f7bcdb1, 0x3f7b293a, 0x3f7a688f, 0x3f798bc6, 0x3f7892f7, 0x3f777e3f, 0x3f764dbc
    .word 0x3f7cc0ca, 0x3f7c54a7, 0x3f7bcc2d, 0x3f7b276e, 0x3f7a667b, 0x3f798969, 0x3f789053, 0x3f777b53
    .word 0x3db6145c, 0x3de050d3, 0x3e053a0d, 0x3e1a3cba, 0x3e2f2e16, 0x3e440bc6, 0x3e58d373, 0x3e6d82c6
    .word 0x3d8c3069, 0x3db68124, 0x3de0bd60, 0x3e057030, 0x3e1a72b4, 0x3e2f63e0, 0x3e44415a, 0x3e5908cb
    .word 0x40b3297b, 0x411a4aaf, 0x414eb617, 0x417ac595, 0x41906359, 0x41a1184c, 0x41b0006a, 0x41bd756b
    .word 0x3f800000, 0x3f1f21d5, 0xbf2a9111, 0xbe9d5abc, 0x3ee83dc0, 0x3e913c2c, 0xbf7f903f, 0xbea58636
    .word 0x3f55afbd, 0x3f6bcaa7, 0x0, 0x3f48881d, 0x3f3ee689, 0xbf739c32, 0x3f64262a, 0xbf757c10
    .word 0xbd6f19ba, 0x3f7240b9, 0xbf0cf9ba, 0x3ec761d7, 0xbf1593f6, 0x3fc27026, 0x3f800000, 0x40000000
    .word 0xbf4dcea0, 0x3fdd6518, 0x3f800000, 0x40000000, 0x3d914a65, 0x3e98e756, 0xbffebbf6, 0xbfeeff20
    .word 0x0, 0x40400000, 0x40800000, 0x40dfffff, 0x40c00000, 0x40a00000, 0x40e00000, 0x41100000
    .word 0x41200000, 0x41500000, 0x0, 0x3f800000, 0x40000000, 0x3f800000, 0x3f800000, 0x40000000
    .word 0x3f800000, 0x3f800000, 0x3f800000, 0x0, 0xbfb33333, 0x3e99999a, 0xc11d1eb8, 0xc10c7ae1
    .word 0xc1c7851f, 0xc19e6666, 0xc10dc28f, 0xc121eb85, 0xc1b23d71, 0xc20228f6, 0x402ccccd, 0xc0066666
    .word 0x40a66666, 0xc1766666, 0xc00ccccd, 0xc1826666, 0xc20b999a, 0xc2173333, 0xc1b0cccd, 0xc124cccd
    .word 0x4039999a, 0x3f19999a, 0x3f666666, 0x45098000, 0x3fa8f5c3, 0x0, 0x3e4ccccd, 0x3f0ccccd
    .word 0x3f933333, 0xc00ccccd, 0x3f9d41d4, 0x40711112, 0x0, 0x40400000, 0x40a00000, 0x0
    .word 0xc0800000, 0xc0d00000, 0x3e9915b1, 0xbf1efa46, 0xbfc2b056, 0x401a3d71, 0xc0000000, 0xc0900000
    .word 0xc12851ec, 0x400147ae, 0x3f428f5c, 0xc0f33333, 0xc13428f6, 0xc16051ec, 0xc1647ae1, 0xc12d70a4
    .word 0x40000000, 0x41280000, 0x41480000, 0xc1480000, 0xc1bc0000, 0xc1000000, 0xc0fccccd, 0xc00ccccd
    .word 0xc0400000, 0xc1500000, 0x40800000, 0x3f19999a, 0x3f666666, 0x450fc000, 0x3fdc28f6, 0x0
    .word 0x3e4ccccd, 0x3f0ccccd, 0x3f933333, 0xc1700000, 0xbfb6db6d, 0x40200001, 0x0, 0x40800000
    .word 0x40c00000, 0x0, 0xc0b00000, 0xc1000000, 0xbeb45d09, 0xbd561b7e, 0xbefc0b1e, 0x3f800000
    .word 0xbf800000, 0xbfd9999a, 0xc13eb852, 0xc1b23d71, 0xc18451ec, 0xc179999a, 0xc18947ae, 0xc1adc28f
    .word 0xc1d23d71, 0xc1aeb852, 0x3f000000, 0xbfe66666, 0xc0b00000, 0x3fb33333, 0xc0e33333, 0xc1566666
    .word 0xc19c0000, 0xc1480000, 0xc1480000, 0xc1bc0000, 0x40400000, 0x3f000000, 0x3f666666, 0x44bb8000
    .word 0x3f6b8520, 0x0, 0x3dcccccd, 0x3e800000, 0x3f19999a, 0xc1200000, 0xc1555555, 0xc0b6db6d
    .word 0xc0400000, 0x0, 0x40200000, 0x40400000, 0x0, 0xc0600000, 0x40db7f3c, 0x40c0efe0
    .word 0x40ab2d50, 0x0, 0xbf800000, 0xbf666666, 0xc11051ec, 0xc166147b, 0xc1f851ec, 0xc20e6666
    .word 0xc1cee148, 0xc217ae14, 0xc210b852, 0xc2428f5c, 0x4019999a, 0xc1d00000, 0xc1e80000, 0xc1f00000
    .word 0xc12ccccd, 0xc1100000, 0xc1f00000, 0xc16ccccd, 0xc1a00000, 0xc0c00000, 0x3fc00000, 0x3ee66666
    .word 0x3f666666, 0x44a28000, 0x3fdc28f6, 0x0, 0x3e4ccccd, 0x3f0ccccd, 0x3f933333, 0xc18c0000
    .word 0xc0892492, 0x0, 0xc0400000, 0x0, 0x40200000, 0x40400000, 0x0, 0xc0600000
    .word 0x413519ad, 0x4116dc3c, 0x40fe5c4f, 0x0, 0x3f800000, 0xc0800000, 0xc0fd70a4, 0xc127ae14
    .word 0xc160a3d7, 0xc18ccccd, 0xc1b147ae, 0xc1d5c28f, 0xc1fa3d71, 0xc20f5c29, 0x0, 0xc0000000
    .word 0xc0800000, 0xc0c00000, 0xc1000000, 0xc1200000, 0xc1300000, 0xc1400000, 0xc1500000, 0xc1500000
    .word 0x3f800000, 0x3f59999a, 0x3f666666, 0x44e10000, 0x3df5c290, 0x0, 0x3f19999a, 0x40000000
    .word 0x49742400, 0x3fd55555, 0x3fb6db6e, 0x0, 0x0, 0x3f800000, 0x40000000, 0x0
    .word 0x0, 0x0, 0xc085fbcc, 0xc0c0dd14, 0xc10778c7, 0x0
BS_IN:
    .word 0xbf779c37, 0x3ffbbc37, 0x3f800000, 0x40000000, 0xbf779c37, 0x3ffbbc37, 0x3f800000, 0x40000000
    .word 0xbf31cf62, 0x3fd4bcbe, 0x3f800000, 0x40000000, 0xbf5c6e43, 0x3fe9a35c, 0x3f800000, 0x40000000
BS_POLY:
    .word 0x3ca5eb17, 0xbdc27ba7, 0x3e5aecc0, 0xbead0528, 0x3ef45b12, 0xbf389a0b, 0x3fb8aa19, 0x0
    .word 0x3aaf941f, 0x3c1e7337, 0x3d635788, 0x3e75fcc6, 0x3f317218, 0x3f800000
BS_POOL:
    .word 0x3e000000, 0x3f800000, 0x40000000, 0x179abe15, 0x5f3759df, 0x40400000, 0x3f000000, 0xc043c4ea
    .word 0x3727c5ac, 0x3b83126f, 0x437a0000, 0x3d2aaaab, 0x3e2aaaab, 0x3c088889, 0x40859a41, 0x3ee3f504
    .word 0x4209665b, 0x3d9665aa, 0x41400000, 0x3eaaaaab, 0x3e4ccccd, 0x3e124925, 0x418ae61a, 0xbf800000
    .word 0x7, 0x0, 0xc2c60000, 0x40c0a8c1, 0x3fa66666, 0x1, 0xa8, 0x8
    .word 0x3f19999a, 0x40e00000, 0x40c00000, 0x42c60000, 0x3ecccccd, 0x41200000, 0x5, 0x10
    .word 0xa0, 0x1e0, 0x3ca3d70a, 0x48, 0x41100000, 0x41000000, 0x96, 0xffffffff
    .word 0x3f, 0x1e, 0x12, 0x4, 0x18, 0x78, 0x41680000, 0x21c
    .word 0x258, 0x3a51b717, 0x3dcccccd, 0x12c, 0x294, 0x168, 0x41980000, 0x3f4ccccd
    .word 0x42, 0x384, 0x3f400000, 0x41cc0000, 0x3e8368a7, 0x5f5e100, 0x3e8f5c29, 0x3e2a152d
    .word 0x2a, 0x3ee66666, 0x44160000, 0x3daa152d, 0x41480000, 0x411fd70a, 0x40a00000, 0x3909421e
    .word 0x39500d01, 0x3ab60b61, 0x37d00d01, 0x3f3504f3, 0x399ecfde, 0x3c29d7a8, 0xbc281801, 0x3c8766e0
    .word 0x3d2728f5, 0x2bbedbb6, 0x3f75c88d, 0xbff5c88d, 0xbff59457, 0x3f6bf986, 0x3a2eb455, 0x3da3bfc1
    .word 0x3bd9ba0e, 0x3e1d33e5, 0x3b35cab6, 0x3f7fa50a, 0x3f7f25e9, 0x4e, 0x3fcccccd, 0x3c23d70a
    .word 0x9c, 0x3d, 0x6, 0x3d064869, 0x3e04c998, 0x425c0000, 0x3daaaaab, 0x3a09421e
    .word 0x3fc00000, 0x3a09f944, 0x186a0, 0x3c35096d, 0xb4, 0x3f7fd453, 0x38e90102, 0x3c29c7e6
    .word 0x3fcaddc6, 0x3b086426, 0x3e800000, 0x358637bd, 0x3f40a8c1, 0x392ec33e, 0x3d5d599b, 0x3f555555
BS_SAVE: .space 19
.section pm BS_PM_BASE
CUSTOM_AMP_ENTRY:
    DM(BS_SAVE + 1) = I1;
    DM(BS_SAVE + 2) = I2;
    DM(BS_SAVE + 3) = I3;
    DM(BS_SAVE + 4) = I8;
    DM(BS_SAVE + 5) = I9;
    DM(BS_SAVE + 6) = I10;
    DM(BS_SAVE + 7) = I11;
    DM(BS_SAVE + 8) = I12;
    DM(BS_SAVE + 9) = L1;
    DM(BS_SAVE + 10) = L2;
    DM(BS_SAVE + 11) = L3;
    DM(BS_SAVE + 12) = L8;
    DM(BS_SAVE + 13) = L9;
    DM(BS_SAVE + 14) = L10;
    DM(BS_SAVE + 15) = L11;
    DM(BS_SAVE + 16) = L12;
    DM(BS_SAVE + 17) = M4;
    DM(BS_SAVE + 18) = M12;
    BIT CLR MODE1 0xE0A000;            // no SIMD, broadcast, truncation or integer saturation
    BIT SET MODE1 0x1010000;
    NOP;
    R0 = 0;
    L1 = R0;
    L2 = R0;
    L3 = R0;
    L4 = R0;
    L5 = R0;
    L6 = R0;
    L7 = R0;
    L8 = R0;
    L9 = R0;
    L10 = R0;
    L11 = R0;
    L12 = R0;
    M4 = 1;
    M12 = 1;
    I8 = BS_POOL + 32;
    I9 = BS_POOL + 96;
    R1 = DM(11, I0);
    R1 = PASS R1;
    IF NE JUMP bs_go;                    // the first call: every word of ours to 0, then what does not start there
    I4 = I0;
    MODIFY(I4, 11);
    LCNTR = 532, DO su_z UNTIL LCE;
su_z:   DM(I4, M4) = R0;
bs_go:
    I1 = I0;
    MODIFY(I1, 64);
    I2 = I0;
    MODIFY(I2, 128);
    I3 = I0;
    MODIFY(I3, 192);
    CALL begin;
    I6 = DM(BS_SAVE + 1);               // the input's low side, sample by sample; the first of each eight goes on
    I7 = I0;
    MODIFY(I7, 236);
    R10 = I0;
    R11 = 228;
    R10 = R10 + R11;
    I10 = BS_IN;
    R11 = 4;
    LCNTR = 16, DO bs_i UNTIL LCE;
        R8 = DM(I6, M4);
        CALL cascade;
        NOP;
        NOP;
bs_i:   DM(I7, M4) = R8;
    I7 = DM(BS_SAVE + 2);
    R8 = BCLR R8 BY 31;                  // a sample that is no number, infinite or beyond all sense stays in the filters for good: silence, and
    R4 = 0x572bb009;                    // the next call starts afresh. As bits, a NaN is the largest of all
    COMP(R8, R4);
    IF LT JUMP bs_ok;
    R0 = 0;
    DM(11, I0) = R0;
    LCNTR = 16, DO bs_z UNTIL LCE;
bs_z:   DM(I7, M4) = R0;
    JUMP bs_x;
bs_ok:
    R0 = DM(236, I0);
    CALL out8;
    R0 = DM(244, I0);
    CALL out8;
bs_x:
    I1 = DM(BS_SAVE + 1);
    I2 = DM(BS_SAVE + 2);
    I3 = DM(BS_SAVE + 3);
    I8 = DM(BS_SAVE + 4);
    I9 = DM(BS_SAVE + 5);
    I10 = DM(BS_SAVE + 6);
    I11 = DM(BS_SAVE + 7);
    I12 = DM(BS_SAVE + 8);
    L1 = DM(BS_SAVE + 9);
    L2 = DM(BS_SAVE + 10);
    L3 = DM(BS_SAVE + 11);
    L8 = DM(BS_SAVE + 12);
    L9 = DM(BS_SAVE + 13);
    L10 = DM(BS_SAVE + 14);
    L11 = DM(BS_SAVE + 15);
    L12 = DM(BS_SAVE + 16);
    M4 = DM(BS_SAVE + 17);
    M12 = DM(BS_SAVE + 18);
    RTS;
out8:                                   // R0 the input at 6 kHz: a step, then its eight samples out at I7
    DM(131, I0) = R0;
    CALL step;
    R9 = DM(145, I0);
    R13 = DM(179, I0);
    DM(179, I0) = R9;
    F9 = F9 - F13, R4 = PM(-32, I8);
    F14 = F9 * F4;
    R10 = I0;
    R11 = 192;
    R10 = R10 + R11;
    I10 = I0;
    MODIFY(I10, 180);
    R11 = 3;
    LCNTR = 8, DO bs_o UNTIL LCE;
        F8 = PASS F13;
        CALL cascade;
        F13 = F13 + F14;
        NOP;
bs_o:  DM(I7, M4) = R8;
    RTS;
cascade:                                // F8 through R11 sections: state at R10, coefficients at I10
    I4 = R10;
    I5 = R10;
    R4 = I10;
    I12 = R4;
    R12 = R12 - R12, F2 = DM(I4, M4), F4 = PM(I12, M12);
    LCNTR = R11, DO bs_p UNTIL LCE;
        F12 = F2 * F4, F8 = F8 + F12, F3 = DM(I4, M4), F4 = PM(I12, M12);
        F12 = F3 * F4, F8 = F8 + F12, DM(I5, M4) = F3, F4 = PM(I12, M12);
        F8 = F8 + F12;                  // a store takes the value from before its own instruction
        F12 = F2 * F4, DM(I5, M4) = F8, F4 = PM(I12, M12);
bs_p:   F12 = F3 * F4, F8 = F8 + F12, F2 = DM(I4, M4), F4 = PM(I12, M12);
    F8 = F8 + F12;
    RTS;
level_:
// compress: arg = the follower -> res = the gain
    R6 = DM(30, I2);
    R7 = PM(-24, I8);
    F0 = MAX(F6, F7), R4 = DM(-16, I1);
    R5 = PM(-25, I8);
    CALL LOG2;
    F5 = F5 - F0;
    F0 = F4 * F5;
    CALL EXP2;
    R4 = PM(-23, I8);
    COMP(F6, F4), DM(31, I2) = R0;
    IF GE JUMP (PC, _b573);
    R4 = PM(-22, I8);
    F4 = F6 * F4;
    F5 = F0 * F4, DM(-31, I3) = R4;
    F4 = F4 * F5;
    DM(31, I2) = R4;
_b573:
    RTS;
rotate:
// a_ + i b_ = exp(i w_), a small angle
    R4 = DM(26, I2);
    F4 = F4 * F4, R7 = PM(-21, I8);
    F7 = F4 * F7, R6 = PM(-26, I8);
    F6 = F6 - F7, R8 = PM(-19, I8);
    F8 = F4 * F8, R7 = PM(-20, I8);
    F6 = F4 * F6, R5 = PM(-31, I8);
    F7 = F7 - F8, DM(16, I2) = R4;
    F6 = F5 - F6;
    F4 = F4 * F7, DM(28, I2) = R6;
    F4 = F5 - F4, R6 = DM(26, I2);
    F4 = F6 * F4;
    DM(29, I2) = R4;
    RTS;
semis:
// idx = a band -> semi_c = what it reads, semitones over 55 Hz, held between 70 and 400 Hz
    R4 = DM(-15, I3);
    R5 = I0;
    R4 = R4 + R5;
    I6 = R4;
    R1 = DM(300, I6);
    R0 = DM(308, I6);
    F0 = PASS F0, DM(16, I2) = R1;
    DM(26, I2) = R0;
    IF GT JUMP (PC, _b588);
    R4 = PM(-18, I8);
    DM(-29, I3) = R4;
    JUMP (PC, _b589);
_b588:
    R4 = PM(-17, I8);
    F4 = F1 * F4;
    COMP(F0, F4);
    IF LT JUMP (PC, _b590);
    R4 = PM(-16, I8);
    DM(-29, I3) = R4;
    JUMP (PC, _b591);
_b590:
    R4 = PM(-15, I8);
    F4 = F1 * F4;
    COMP(F0, F4);
    IF GE JUMP (PC, _b592);
    R4 = PM(-18, I8);
    DM(-29, I3) = R4;
    JUMP (PC, _b593);
_b592:
    CALL DIV;
    F4 = F0 * F0, R9 = PM(-11, I8);
    F9 = F4 * F9, R8 = PM(-12, I8);
    F8 = F8 - F9, R7 = PM(-13, I8);
    F8 = F4 * F8, DM(16, I2) = R4;
    F7 = F7 - F8, R6 = PM(-31, I8);
    F4 = F4 * F7, DM(26, I2) = R0;
    F4 = F6 - F4, R6 = PM(-10, I8);
    F4 = F0 * F4, R5 = PM(-14, I8);
    F0 = F4 * F6;
    CALL LOG2;
    F4 = F5 * F0;
    DM(-29, I3) = R4;
_b593:
_b591:
_b589:
    RTS;
louder:
// idx = a band -> nbh = the louder of its neighbours
    R4 = PM(-9, I8);
    DM(-31, I3) = R4;
    DM(-30, I3) = R4;
    R4 = DM(-15, I3);
    R4 = PASS R4;
    IF LE JUMP (PC, _b636);
    R5 = I0;
    R5 = R4 + R5;
    I6 = R5;
    R5 = DM(259, I6);
    DM(-31, I3) = R5;
_b636:
    R5 = PM(-8, I8);
    COMP(R4, R5);
    IF GE JUMP (PC, _b637);
    R5 = I0;
    R5 = R4 + R5;
    I6 = R5;
    R5 = DM(261, I6);
    DM(-30, I3) = R5;
_b637:
    R5 = R4 + 1, R6 = DM(-31, I3);
    R4 = R4 - 1, R7 = DM(-30, I3);
    COMP(F6, F7);
    IF GT R5 = PASS R4;
    DM(-14, I3) = R5;
    RTS;
choose:
// once a millisecond: which band is the note
    R4 = PM(-7, I8);
    DM(14, I2) = R4;
    R4 = PM(-6, I8);
    DM(15, I2) = R4;
    I4 = I0;
    MODIFY(I4, 284);
    I5 = 0;
    LCNTR = 8, DO _b747 UNTIL LCE;
    R4 = DM(32, I4);
    R5 = PM(-24, I8);
    F0 = F4 + F5, DM(-24, I4) = R4;
    CALL LOG2;
    R5 = PM(-5, I8);
    F5 = F0 * F5, R6 = DM(15, I2);
    DM(48, I4) = R5;
    F5 = MAX(F6, F5), R6 = I5;
    DM(15, I2) = R5;
    R5 = PM(-4, I8);
    F5 = F4 * F5, R7 = DM(16, I0);
    COMP(R6, R7), MODIFY(I5, M4);
    IF NE R5 = PASS R4;
    R4 = DM(14, I2);
    F4 = MAX(F4, F5), DM(-32, I4) = R5;
    DM(14, I2) = R4;
_b747:  MODIFY(I4, M4);
    R4 = DM(-24, I1);
    R5 = PM(-3, I8);
    COMP(R4, R5);
    IF NE JUMP (PC, _b748);
    R4 = PM(-7, I8);
    DM(-24, I1) = R4;
    DM(-21, I3) = R4;
_b749:
    R4 = DM(-21, I3);
    R5 = PM(-2, I8);
    COMP(R4, R5);
    IF GE JUMP (PC, _b750);
    R5 = DM(-21, I3);
    CALL copy8;
    R4 = PM(-1, I8);
    R4 = R5 + R4;
    DM(-21, I3) = R4;
    JUMP (PC, _b749);
_b750:
_b748:
    R4 = PM(-7, I8);
    DM(-22, I3) = R4;
    R4 = PM(0, I8);
    R5 = DM(14, I2);
    F4 = F4 * F5;
    F5 = PASS F5, DM(16, I2) = R4;
    IF LE JUMP (PC, _b752);
_b753:
    R4 = DM(-22, I3);
    R5 = PM(-8, I8);
    COMP(R4, R5);
    IF GE JUMP (PC, _b754);
    R5 = I0;
    R5 = R4 + R5, R6 = DM(16, I2);
    I6 = R5;
    R5 = DM(252, I6);
    COMP(F5, F6);
    IF GT JUMP (PC, _b754);
    R4 = R4 + 1;
    DM(-22, I3) = R4;
    JUMP (PC, _b753);
_b754:
_b752:
_b755:
    R4 = DM(-22, I3);
    R5 = PM(-8, I8);
    COMP(R4, R5);
    IF GE JUMP (PC, _b756);
    R5 = I0;
    R5 = R4 + R5;
    I6 = R5;
    R5 = DM(253, I6);
    R6 = DM(252, I6);
    COMP(F5, F6);
    IF LE JUMP (PC, _b756);
    R5 = R4 + 1;
    DM(-22, I3) = R5;
    JUMP (PC, _b755);
_b756:
    DM(-24, I3) = R4;
    DM(-15, I3) = R4;
    CALL semis;
    R4 = DM(-29, I3);
    R5 = PM(1, I8);
    F4 = F4 - F5, R5 = PM(2, I8);
    COMP(F4, F5), DM(27, I2) = R4;
    IF LE JUMP (PC, _b757);
    R4 = PM(3, I8);
    DM(14, I2) = R4;
    R4 = PM(-7, I8);
    DM(-23, I3) = R4;
    I5 = 0;
    I10 = BS_CON + 64;
    LCNTR = 8, DO _b758 UNTIL LCE;
    R4 = PM(-32, I10);
    R5 = DM(27, I2);
    F4 = F4 - F5, R5 = DM(14, I2);
    F4 = ABS F4;
    COMP(F4, F5), DM(16, I2) = R4;
    IF GE JUMP (PC, _b759);
    DM(14, I2) = R4;
    R4 = I5;
    DM(-23, I3) = R4;
_b759:
    NOP;
    MODIFY(I10, M12);
_b758:  MODIFY(I5, M4);
    R4 = DM(-23, I3);
    R5 = DM(-22, I3);
    COMP(R4, R5);
    IF GE JUMP (PC, _b760);
    DM(-15, I3) = R4;
    CALL semis;
    R4 = DM(-29, I3);
    R5 = DM(27, I2);
    F4 = F4 - F5, R5 = PM(4, I8);
    F4 = ABS F4;
    COMP(F4, F5);
    IF GE JUMP (PC, _b761);
    R4 = DM(-23, I3);
    R5 = I0;
    R6 = R4 + R5, R7 = DM(-22, I3);
    R5 = R7 + R5, I6 = R6;
    R6 = DM(332, I6);
    I6 = R5;
    R5 = DM(332, I6);
    R7 = PM(5, I8);
    F5 = F5 - F7;
    COMP(F6, F5);
    IF GT DM(-22, I3) = R4;
_b761:
_b760:
_b757:
    R5 = DM(18, I0);
    R5 = R5 + 1, R6 = DM(-22, I3);
    R7 = DM(17, I0);
    COMP(R6, R7), R4 = PM(-7, I8);
    IF NE R5 = PASS R4;
    R4 = PM(6, I8);
    COMP(R5, R4), DM(18, I0) = R5;
    DM(17, I0) = R6;
    IF GE DM(16, I0) = R6;
    R4 = DM(16, I0);
    R7 = PASS R4, R5 = DM(-24, I3);
    COMP(R6, R4), DM(19, I0) = R4;
    IF EQ R7 = PASS R5;
    R5 = DM(21, I0);
    R5 = PASS R5, DM(20, I0) = R7;
    IF LT DM(21, I0) = R4;
    R5 = DM(21, I0);
    COMP(R4, R5);
    IF EQ JUMP (PC, _b764);
    R5 = I0;
    R4 = R4 + R5;
    I6 = R4;
    R4 = DM(332, I6);
    DM(14, I2) = R4;
    R4 = DM(24, I0);
    DM(-21, I3) = R4;
    R4 = PM(7, I8);
    DM(-20, I3) = R4;
_b765:
    R4 = DM(-20, I3);
    R4 = PASS R4;
    IF LE JUMP (PC, _b766);
    R5 = DM(-21, I3);
    R6 = PM(-1, I8);
    R5 = R5 - R6;
    R5 = PASS R5, DM(-21, I3) = R5;
    IF GE JUMP (PC, _b767);
    R5 = PM(8, I8);
    DM(-21, I3) = R5;
_b767:
    R4 = R4 - 1, R6 = DM(-21, I3);
    R7 = DM(19, I0);
    R6 = R6 + R7, R7 = I0;
    R6 = R6 + R7, R5 = DM(14, I2);
    I6 = R6;
    R6 = DM(348, I6);
    F5 = MIN(F5, F6), DM(-20, I3) = R4;
    DM(14, I2) = R5;
    JUMP (PC, _b765);
_b766:
    R4 = DM(14, I0);
    R5 = PM(9, I8);
    COMP(R4, R5);
    IF LT JUMP (PC, _b769);
    R4 = DM(19, I0);
    R5 = I0;
    R4 = R4 + R5, R6 = DM(14, I2);
    I6 = R4;
    R4 = DM(332, I6);
    F4 = F4 - F6, R6 = PM(-30, I8);
    COMP(F4, F6);
    IF GT JUMP (PC, _b769);
    R6 = DM(21, I0);
    R5 = R6 + R5;
    R4 = DM(332, I6);
    I6 = R5;
    R5 = DM(332, I6);
    F4 = F4 - F5, R5 = PM(2, I8);
    COMP(F4, F5);
    IF LE JUMP (PC, _b768);
_b769:
    R4 = DM(19, I0);
    DM(21, I0) = R4;
_b768:
_b764:
    R4 = DM(21, I0);
    R6 = PASS R4, R7 = DM(19, I0);
    COMP(R4, R7), R5 = DM(20, I0);
    IF EQ R6 = PASS R5;
    DM(22, I0) = R6;
    DM(-15, I3) = R6;
    CALL louder;
    R4 = DM(-14, I3);
    R5 = DM(-26, I2);
    R6 = PM(10, I8);
    F5 = F5 - F6, DM(23, I0) = R4;
    R4 = DM(15, I2);
    F4 = MAX(F4, F5), R5 = PM(11, I8);
    DM(-26, I2) = R4;
    R4 = DM(24, I0);
    R4 = R4 - R5;
    R4 = PASS R4, DM(-21, I3) = R4;
    IF GE JUMP (PC, _b770);
    R5 = PM(-2, I8);
    R4 = R4 + R5;
    DM(-21, I3) = R4;
_b770:
    I4 = I0;
    MODIFY(I4, 364);
    I5 = 0;
    LCNTR = 8, DO _b771 UNTIL LCE;
    R5 = DM(-21, I3);
    R6 = I5;
    R5 = R5 + R6, R6 = I0;
    R5 = R5 + R6, R4 = DM(-32, I4);
    I6 = R5;
    R5 = DM(348, I6);
    F5 = F4 - F5, R6 = PM(12, I8);
    COMP(F5, F6);
    IF LE JUMP (PC, _b772);
    R5 = DM(-26, I2);
    R6 = PM(13, I8);
    F5 = F5 - F6;
    COMP(F4, F5);
    IF LE JUMP (PC, _b772);
    R4 = PM(14, I8);
    DM(-24, I4) = R4;
    JUMP (PC, _b773);
_b772:
    R4 = DM(-24, I4);
    R4 = R4 - 1, R5 = PM(15, I8);
    R4 = MAX(R4, R5);
    DM(-24, I4) = R4;
_b773:
    NOP;
    MODIFY(I4, M4);
_b771:  MODIFY(I5, M4);
    R4 = DM(26, I0);
    R4 = PASS R4;
    IF NE JUMP (PC, _b774);
    R5 = DM(24, I0);
    CALL copy8;
    R4 = PM(-1, I8);
    R4 = R5 + R4, R5 = PM(-2, I8);
    COMP(R4, R5), DM(24, I0) = R4;
    IF NE JUMP (PC, _b776);
    R4 = PM(-7, I8);
    DM(24, I0) = R4;
_b776:
_b774:
    R4 = DM(26, I0);
    R4 = R4 + 1, R5 = PM(6, I8);
    COMP(R4, R5), DM(26, I0) = R4;
    IF NE JUMP (PC, _b777);
    R4 = PM(-7, I8);
    DM(26, I0) = R4;
_b777:
    RTS;
copy8:                                  // the eight levels into the history at slot R5
    I4 = I0;
    MODIFY(I4, 364);
    I5 = 0;
    LCNTR = 8, DO cp_e UNTIL LCE;
    R6 = I5;
    R6 = R5 + R6, R7 = I0;
    R6 = R6 + R7, R4 = DM(-32, I4);
    I6 = R6;
    DM(348, I6) = R4;
    MODIFY(I4, M4);
cp_e:  MODIFY(I5, M4);
    RTS;
turn:
// the note: turn
    R4 = DM(21, I0);
    DM(-15, I3) = R4;
    CALL semis;
    R4 = DM(-29, I3);
    DM(12, I2) = R4;
    CALL louder;
    R4 = DM(-14, I3);
    DM(-15, I3) = R4;
    CALL semis;
    R7 = DM(21, I0);
    R8 = I0;
    R9 = R7 + R8, R10 = DM(24, I0);
    R7 = R7 + R10, I6 = R9;
    R7 = R7 + R8, R4 = DM(12, I2);
    R9 = DM(332, I6);
    I6 = R7;
    R5 = DM(-29, I3);
    R7 = DM(348, I6);
    F5 = F4 - F5, R6 = PM(-7, I8);
    F7 = F9 - F7, R8 = PM(-3, I8);
    F5 = ABS F5, DM(24, I2) = R7;
    R7 = DM(-25, I3);
    COMP(R7, R8), DM(8, I2) = R6;
    DM(9, I2) = R6;
    DM(10, I2) = R6;
    DM(11, I2) = R6;
    DM(25, I2) = R9;
    IF NE JUMP (PC, _b1325);
    DM(15, I0) = R6;
    DM(-30, I1) = R6;
    DM(31, I0) = R6;
    DM(-32, I1) = R6;
    DM(28, I0) = R6;
    DM(29, I0) = R6;
    DM(30, I0) = R6;
_b1325:
    R7 = DM(31, I0);
    R7 = R7 + 1, R9 = PM(-26, I8);
    COMP(F5, F9), R5 = DM(-29, I2);
    IF GE R7 = PASS R6;
    F5 = F4 - F5, R9 = DM(28, I0);
    F5 = ABS F5, DM(31, I0) = R7;
    R9 = PASS R9, DM(27, I2) = R5;
    IF NE JUMP (PC, _b1326);
    R10 = DM(30, I0);
    R10 = PASS R10;
    IF NE JUMP (PC, _b1326);
    R10 = PM(-31, I8);
    R11 = DM(15, I0);
    R12 = PM(16, I8);
    COMP(R11, R12), DM(9, I2) = R10;
    IF LT JUMP (PC, _b1327);
    R11 = DM(-32, I1);
    R11 = R11 + 1, R12 = PM(0, I8);
    COMP(F5, F12);
    IF GT R11 = PASS R6;
    R11 = PASS R11, DM(-32, I1) = R11;
    IF EQ DM(29, I0) = R8;
    R12 = PM(17, I8);
    COMP(R11, R12);
    IF GE DM(30, I0) = R8;
    R11 = DM(29, I0);
    COMP(R11, R8);
    IF EQ DM(8, I2) = R10;
_b1327:
_b1326:
    R10 = DM(-28, I1);
    R10 = PASS R10;
    IF LE JUMP (PC, _b1331);
    R11 = PM(18, I8);
    COMP(R10, R11);
    IF LE JUMP (PC, _b1332);
    R11 = PM(-31, I8);
    DM(8, I2) = R11;
_b1332:
    R10 = R10 - 1;
    R10 = PASS R10, DM(-28, I1) = R10;
    IF NE JUMP (PC, _b1333);
    R10 = DM(-28, I2);
    DM(-29, I2) = R10;
    R10 = DM(-16, I3);
    R11 = PM(19, I8);
    COMP(R10, R11);
    IF EQ JUMP (PC, _b1334);
    R10 = DM(-6, I2);
    F11 = F4 - F10;
    R11 = FIX F11;
    F11 = FLOAT R11;
    F10 = F10 + F11;
    DM(-29, I2) = R10;
_b1334:
_b1333:
    JUMP (PC, _b1335);
_b1331:
    R9 = PASS R9;
    IF NE JUMP (PC, _b1336);
    R9 = DM(15, I0);
    R10 = PM(14, I8);
    COMP(R9, R10);
    IF LT JUMP (PC, _b1339);
    R12 = PM(22, I8);
    COMP(F4, F12), R10 = PM(20, I8);
    R11 = PM(21, I8);
    IF GT R10 = PASS R11;
    COMP(R7, R10);
    IF GT JUMP (PC, _b1338);
_b1339:
    R10 = PM(23, I8);
    COMP(R9, R10);
    IF LT JUMP (PC, _b1337);
_b1338:
    DM(28, I0) = R8;
    R8 = PM(-6, I8);
    DM(-27, I2) = R8;
    R8 = PM(0, I8);
    COMP(F5, F8), DM(-30, I1) = R6;
    DM(-31, I1) = R6;
    DM(-29, I1) = R6;
    IF LT JUMP (PC, _b1340);
    R8 = PM(18, I8);
    DM(-28, I1) = R8;
    DM(-27, I1) = R8;
    R8 = DM(-16, I3);
    R9 = PM(19, I8);
    COMP(R8, R9), DM(-28, I2) = R4;
    IF EQ JUMP (PC, _b1341);
    R8 = DM(29, I0);
    R8 = PASS R8;
    IF NE JUMP (PC, _b1341);
    R8 = PM(11, I8);
    DM(-28, I1) = R8;
_b1341:
_b1340:
_b1337:
    JUMP (PC, _b1342);
_b1336:
    R8 = PM(0, I8);
    COMP(F5, F8);
    IF GE JUMP (PC, _b1343);
    R5 = DM(-16, I3);
    R8 = PM(19, I8);
    COMP(R5, R8);
    IF NE JUMP (PC, _b1344);
    R5 = DM(-31, I1);
    R8 = PM(24, I8);
    COMP(R5, R8);
    IF GE JUMP (PC, _b1345);
    R5 = DM(-29, I2);
    F8 = F4 - F5, R9 = PM(-23, I8);
    F8 = F8 * F9;
    F5 = F5 + F8;
    DM(-29, I2) = R5;
    JUMP (PC, _b1346);
_b1345:
    R7 = PASS R7;
    IF LE JUMP (PC, _b1347);
    R5 = DM(-29, I2);
    F8 = F4 - F5, R9 = PM(25, I8);
    F8 = F8 * F9;
    F5 = F5 + F8;
    DM(-29, I2) = R5;
_b1347:
_b1346:
    JUMP (PC, _b1348);
_b1344:
    R5 = DM(-31, I1);
    R8 = PM(24, I8);
    COMP(R5, R8);
    IF NE JUMP (PC, _b1349);
    R7 = PASS R7;
    IF LE JUMP (PC, _b1349);
    R5 = DM(-6, I2);
    F7 = F4 - F5;
    R8 = FIX F7, DM(16, I2) = R7;
    F8 = FLOAT R8;
    F7 = F7 - F8, R8 = PM(-26, I8);
    F7 = F7 * F8;
    F5 = F5 + F7;
    DM(-6, I2) = R5;
_b1349:
_b1348:
    R5 = DM(-31, I1);
    R5 = R5 + 1, R7 = DM(25, I2);
    DM(-31, I1) = R5;
    R5 = DM(-27, I2);
    F5 = MAX(F5, F7), DM(-30, I1) = R6;
    DM(-29, I1) = R6;
    DM(-27, I2) = R5;
    JUMP (PC, _b1350);
_b1343:
    R5 = DM(-30, I1);
    R5 = PASS R5;
    IF EQ JUMP (PC, _b1352);
    R5 = DM(-28, I2);
    F5 = F4 - F5, R7 = PM(-26, I8);
    F5 = ABS F5;
    COMP(F5, F7);
    IF LE JUMP (PC, _b1351);
_b1352:
    DM(-28, I2) = R4;
    DM(-30, I1) = R6;
_b1351:
    R8 = DM(-28, I2);
    F4 = F4 - F8, R9 = PM(26, I8);
    F4 = F4 * F9, R5 = DM(-30, I1);
    R5 = R5 + 1, R7 = DM(-29, I1);
    R7 = R7 + 1, R10 = DM(-31, I1);
    F4 = F8 + F4, R11 = PM(9, I8);
    R9 = PASS R6, R8 = PM(-3, I8);
    COMP(R10, R11), R13 = DM(-29, I2);
    IF GT R9 = PASS R8;
    F12 = FLOAT R9, R14 = PM(27, I8);
    R12 = PASS R6, DM(10, I2) = R12;
    COMP(F4, F13), DM(-30, I1) = R5;
    IF GT R12 = PASS R8;
    COMP(R5, R14), DM(-29, I1) = R7;
    DM(-28, I2) = R4;
    DM(-19, I3) = R6;
    IF LE JUMP (PC, _b1353);
    R5 = DM(21, I0);
    R14 = I0;
    R5 = R5 + R14;
    I6 = R5;
    R5 = DM(340, I6);
    R5 = PASS R5;
    IF LE JUMP (PC, _b1354);
    COMP(F4, F13);
    IF LT JUMP (PC, _b1355);
    R5 = PM(24, I8);
    COMP(R7, R5);
    IF LE JUMP (PC, _b1354);
_b1355:
    DM(-19, I3) = R8;
    JUMP (PC, _b1356);
_b1354:
    COMP(R10, R11);
    IF LT JUMP (PC, _b1358);
    R5 = PM(28, I8);
    COMP(R7, R5);
    IF GE JUMP (PC, _b1357);
_b1358:
    R5 = PM(29, I8);
    COMP(R10, R5);
    IF GE JUMP (PC, _b1359);
    DM(-19, I3) = R8;
    JUMP (PC, _b1360);
_b1359:
    COMP(R12, R8);
    IF NE JUMP (PC, _b1361);
    R5 = DM(24, I2);
    R7 = PM(-30, I8);
    COMP(F5, F7);
    IF LE JUMP (PC, _b1362);
    R7 = DM(-27, I2);
    R10 = PM(2, I8);
    F7 = F7 - F10, R5 = DM(25, I2);
    COMP(F5, F7);
    IF GT DM(-19, I3) = R8;
_b1362:
    JUMP (PC, _b1363);
_b1361:
    R9 = PASS R9;
    IF EQ JUMP (PC, _b1365);
    R5 = DM(24, I2);
    R7 = PM(-30, I8);
    COMP(F5, F7);
    IF LE JUMP (PC, _b1364);
_b1365:
    R7 = DM(-27, I2);
    R9 = PM(-14, I8);
    F7 = F7 - F9, R5 = DM(25, I2);
    COMP(F5, F7);
    IF GT DM(-19, I3) = R8;
_b1364:
_b1363:
_b1360:
_b1357:
_b1356:
    F4 = F4 - F13, R5 = DM(-19, I3);
    COMP(R5, R8), DM(27, I2) = R4;
    IF NE JUMP (PC, _b1366);
    R5 = PM(-14, I8);
    F5 = F4 - F5, R7 = PM(30, I8);
    F4 = F4 - F7;
    F5 = ABS F5;
    F4 = ABS F4;
    F4 = MIN(F5, F4), R5 = PM(31, I8);
    COMP(F4, F5);
    IF LE JUMP (PC, _b1366);
    DM(-31, I1) = R6;
    DM(-29, I1) = R6;
    R4 = PM(-6, I8);
    DM(-30, I1) = R6;
    R6 = DM(-16, I3);
    R7 = PM(19, I8);
    COMP(R6, R7), DM(-27, I2) = R4;
    R4 = PM(18, I8);
    R5 = PM(-32, I9);
    DM(-27, I1) = R4;
    IF NE R4 = PASS R5;
    DM(-28, I1) = R4;
_b1366:
_b1353:
_b1350:
_b1342:
_b1335:
    R4 = DM(-16, I3);
    R5 = PM(19, I8);
    COMP(R4, R5);
    IF EQ JUMP (PC, _b1367);
    R4 = DM(28, I0);
    R5 = PM(-3, I8);
    COMP(R4, R5);
    IF NE JUMP (PC, _b1367);
    R4 = DM(-28, I1);
    R4 = PASS R4;
    IF NE JUMP (PC, _b1367);
    R4 = DM(15, I0);
    R5 = PM(27, I8);
    COMP(R4, R5);
    IF LE JUMP (PC, _b1367);
    R5 = PM(-31, I9);
    COMP(R4, R5);
    IF GE JUMP (PC, _b1367);
    R4 = DM(31, I0);
    R5 = PM(17, I8);
    COMP(R4, R5);
    IF LE JUMP (PC, _b1367);
    R4 = DM(12, I2);
    R5 = DM(-29, I2);
    F4 = F4 - F5, R5 = PM(-30, I9);
    F4 = ABS F4;
    COMP(F4, F5);
    IF LE JUMP (PC, _b1368);
    R4 = PM(-32, I9);
    DM(-28, I1) = R4;
    R4 = PM(18, I8);
    DM(-27, I1) = R4;
_b1368:
_b1367:
    R4 = DM(12, I2);
    R5 = PM(-29, I9);
    COMP(F4, F5);
    IF LE JUMP (PC, _b1369);
    R4 = PM(-31, I8);
    DM(8, I2) = R4;
_b1369:
    R5 = DM(25, I2);
    R6 = PM(12, I8);
    R4 = DM(339, I0);
    F5 = F5 - F6;
    COMP(F4, F5);
    IF LE JUMP (PC, _b1370);
    R4 = DM(315, I0);
    F4 = PASS F4;
    IF LE JUMP (PC, _b1371);
    R5 = DM(307, I0);
    R6 = PM(-28, I9);
    F5 = F5 * F6;
    COMP(F4, F5);
    IF LE JUMP (PC, _b1371);
    R4 = PM(-31, I8);
    DM(8, I2) = R4;
_b1371:
_b1370:
    R4 = DM(-27, I1);
    R4 = PASS R4;
    IF LE JUMP (PC, _b1372);
    R4 = R4 - 1, R5 = PM(-31, I8);
    DM(11, I2) = R5;
    DM(-27, I1) = R4;
_b1372:
    R4 = DM(15, I0);
    R5 = PM(-27, I9);
    COMP(R4, R5);
    IF GE JUMP (PC, _b1373);
    R4 = R4 + 1;
    DM(15, I0) = R4;
_b1373:
    RTS;
onegain:
    R4 = DM(-15, I3);
    R5 = I0;
    R5 = R4 + R5, R8 = DM(-27, I3);
    I6 = R5;
    R7 = DM(208, I6);
    R6 = DM(198, I6);
    F7 = F7 * F8;
    F6 = F6 + F7, R7 = PM(-3, I8);
    COMP(R4, R7), DM(16, I2) = R6;
    IF LE JUMP (PC, _b1380);
    F9 = FLOAT R4, R8 = PM(-26, I9);
    F8 = F8 * F9, R7 = DM(-13, I1);
    F7 = F7 + F8, R8 = DM(17, I1);
    F7 = F7 * F8, R8 = DM(12, I1);
    F6 = F6 + F7, R7 = DM(-17, I1);
    F7 = F7 * F8, R8 = DM(-7, I2);
    F6 = F6 + F7, R7 = DM(-8, I2);
    R4 = R4 - 1;
    F7 = F7 * F8;
    F4 = FLOAT R4;
    F4 = F7 * F4;
    F4 = F6 - F4;
    DM(16, I2) = R4;
_b1380:
    R4 = DM(16, I2);
    R6 = PM(-25, I9);
    F0 = F4 * F6;
    CALL EXP2;
    I6 = R5;
    DM(218, I6) = R0;
    RTS;
knobs:
// a knob has moved (or the first call): its numbers again
    R4 = DM(12, I0);
    R5 = PM(-7, I8);
    R4 = MAX(R4, R5), R6 = PM(19, I8);
    R4 = MIN(R4, R6), DM(-21, I3) = R5;
    DM(-16, I3) = R4;
    DM(-15, I3) = R4;
_b1438:
    R4 = DM(-15, I3);
    R4 = PASS R4;
    IF LE JUMP (PC, _b1439);
    R4 = R4 - 1, R5 = DM(-21, I3);
    R6 = PM(-24, I9);
    R5 = R5 + R6, DM(-15, I3) = R4;
    DM(-21, I3) = R5;
    JUMP (PC, _b1438);
_b1439:
    R4 = PM(-7, I8);
    R5 = DM(-23, I1);
    R6 = PM(-12, I8);
    F5 = F5 * F6, DM(-19, I1) = R4;
    DM(27, I2) = R4;
    R4 = DM(-16, I3);
    R6 = PM(19, I8);
    COMP(R4, R6), DM(16, I2) = R5;
    IF NE JUMP (PC, _b1440);
    R4 = PM(-26, I8);
    F4 = F5 * F4, R5 = PM(-23, I9);
    F4 = F4 * F5, DM(27, I2) = R4;
    DM(-19, I1) = R4;
_b1440:
    I4 = I3;
    I5 = 0;
    I10 = BS_CON + 104;
    LCNTR = 10, DO _b1441 UNTIL LCE;
    R4 = DM(-21, I3);
    R5 = I5;
    R4 = R4 + R5, R6 = PM(-32, I10);
    R5 = BS_CON;
    R4 = R4 + R5, R5 = DM(27, I2);
    F6 = F5 * F6, I6 = R4;
    R4 = DM(92, I6);
    F4 = F4 + F6, R6 = PM(-22, I10);
    F5 = F5 * F6, DM(6, I4) = R4;
    R4 = DM(102, I6);
    F4 = F4 + F5, MODIFY(I10, M12);
    DM(16, I4) = R4;
    MODIFY(I4, M4);
_b1441:  MODIFY(I5, M4);
    I4 = I1;
    I5 = 0;
    LCNTR = 12, DO _b1442 UNTIL LCE;
    R4 = DM(-21, I3);
    R5 = I5;
    R5 = R4 + R5, MODIFY(I5, M4);
    R6 = BS_CON;
    R5 = R5 + R6;
    I6 = R5;
    R5 = DM(112, I6);
    DM(-17, I4) = R5;
_b1442:  MODIFY(I4, M4);
    R5 = PM(-24, I9);
    R5 = R4 + R5, R7 = PM(-22, I9);
    R6 = BS_CON;
    R5 = R5 + R6, R6 = DM(27, I2);
    F6 = F6 * F7, I6 = R5;
    R5 = DM(91, I6);
    DM(-8, I2) = R5;
    R5 = DM(-14, I1);
    F5 = F5 + F6, R6 = PM(-31, I8);
    DM(-14, I1) = R5;
    R5 = DM(16, I2);
    COMP(F5, F6);
    IF LE JUMP (PC, _b1443);
    F5 = F5 - F6;
    R4 = R4 + 1, DM(16, I2) = R5;
    DM(-21, I3) = R4;
_b1443:
    I4 = I1;
    I5 = 0;
    LCNTR = 3, DO _b1444 UNTIL LCE;
    R5 = I5;
    R6 = R5 + R5, R4 = DM(-21, I3);
    R5 = R5 + R6, MODIFY(I5, M4);
    R4 = R4 + R5;
    R5 = BS_CON;
    R4 = R4 + R5, DM(-15, I3) = R4;
    I6 = R4;
    R5 = DM(125, I6);
    R6 = DM(124, I6);
    F5 = F5 - F6, R6 = DM(16, I2);
    R4 = DM(124, I6);
    F5 = F5 * F6;
    F4 = F4 + F5;
    DM(-5, I4) = R4;
_b1444:  MODIFY(I4, M4);
    R4 = DM(-3, I1);
    R5 = PM(-25, I9);
    F0 = F4 * F5;
    CALL EXP2;
    DM(-20, I1) = R0;
// two peaking filters: 95 Hz and 350 Hz (R. Bristow-Johnson)
    I4 = I2;
    I10 = BS_CON + 100;
    LCNTR = 2, DO _b1445 UNTIL LCE;
    R4 = DM(-69, I4);
    R5 = PM(-21, I9);
    F0 = F4 * F5;
    CALL EXP2;
    R4 = PASS R0, R5 = PM(-32, I10);
    R0 = PASS R5;
    R1 = PASS R4;
    CALL DIV;
    R6 = PASS R0;
    F4 = F4 * F5, R5 = PM(-31, I8);
    F1 = F6 + F5;
    R0 = PASS R5;
    CALL DIV;
    F7 = F4 + F5;
    F4 = F5 - F4;
    F7 = F0 * F7;
    F4 = F0 * F4, DM(-5, I4) = R7;
    R7 = PM(-30, I10);
    F4 = F5 - F6, DM(-1, I4) = R4;
    F7 = F0 * F7, MODIFY(I10, M12);
    F4 = F0 * F4, DM(-3, I4) = R7;
    DM(1, I4) = R4;
_b1445:  MODIFY(I4, M4);
    R6 = PM(-4, I8);
    R7 = DM(-21, I1);
    F6 = F6 * F7, R4 = PM(-20, I9);
    F4 = F4 + F6, R8 = PM(-19, I9);
    COMP(F7, F8), R6 = PM(3, I8);
    IF GE R4 = PASS R6;
    DM(-18, I1) = R4;
// the tone low-pass, second order
    R6 = DM(-22, I1);
    R7 = PM(-18, I9);
    F6 = F6 - F7, R7 = PM(-12, I8);
    F0 = F6 * F7, R4 = DM(-14, I1);
    CALL EXP2;
    F4 = F4 * F0, R6 = PM(-17, I9);
    F4 = F4 * F6, R9 = PM(-16, I9);
    F6 = F4 * F4, R8 = PM(-19, I8);
    F9 = F6 * F9, R10 = PM(-14, I9);
    F8 = F8 - F9, R7 = PM(-20, I8);
    F8 = F6 * F8, R9 = PM(-15, I9);
    F10 = F6 * F10, DM(26, I2) = R4;
    F7 = F7 - F8, R8 = PM(-21, I8);
    F9 = F9 - F10;
    F7 = F6 * F7;
    F9 = F6 * F9;
    F7 = F5 - F7;
    F8 = F8 - F9;
    F4 = F4 * F7, R7 = PM(-26, I8);
    F8 = F6 * F8, DM(29, I2) = R4;
    F8 = F7 - F8;
    F6 = F6 * F8, R8 = PM(-13, I9);
    F6 = F5 - F6;
    F4 = F4 * F8, DM(28, I2) = R6;
    F1 = F5 + F4;
    R0 = PASS R5;
    CALL DIV;
    F4 = F4 - F5, DM(-2, I3) = R5;
    F4 = F0 * F4, DM(27, I2) = R0;
    F5 = F5 - F6, DM(-4, I3) = R4;
    R4 = PM(-30, I8);
    F8 = F6 * F4, DM(-1, I3) = R4;
    F8 = F0 * F8, R4 = DM(-20, I1);
    F4 = F4 * F5, R6 = PM(-12, I9);
    F4 = F7 * F4, DM(-3, I3) = R8;
    F4 = F0 * F4;
    F4 = F4 * F6;
    F0 = F0 * F5, DM(-20, I1) = R4;
    DM(20, I2) = R0;
// its gain goes in before filters that remember: what they hold is brought to the new one, or Tone turned down bursts (not at the first call: they are empty)
    R1 = DM(516, I0);
    F1 = PASS F1, DM(16, I2) = R1;
    DM(516, I0) = R0;
    IF LE JUMP (PC, _b1446);
    CALL DIV;
    R4 = DM(-13, I3);
    F4 = F0 * F4, DM(20, I2) = R0;
    DM(-13, I3) = R4;
    I4 = I2;
    LCNTR = 6, DO _b1447 UNTIL LCE;
    R4 = DM(-21, I4);
    R5 = DM(20, I2);
    F4 = F4 * F5;
    DM(-21, I4) = R4;
_b1447:  MODIFY(I4, M4);
    I4 = I3;
    LCNTR = 4, DO _b1448 UNTIL LCE;
    R4 = DM(0, I4);
    R5 = DM(20, I2);
    F4 = F4 * F5;
    DM(0, I4) = R4;
_b1448:  MODIFY(I4, M4);
_b1446:
    RTS;
bank:
// eight bands, two complex poles each; their level and the turn from sample to sample
    I4 = I0;
    MODIFY(I4, 300);
    I10 = BS_CON + 32;
    LCNTR = 8, DO _b1484 UNTIL LCE;
    R4 = DM(-32, I4);
    R6 = PM(-32, I10);
    F10 = F4 * F6, R8 = DM(3, I2);
    R9 = PM(-11, I9);
    F9 = F8 * F9, R5 = DM(-24, I4);
    F9 = F9 + F10, R7 = PM(-16, I10);
    F10 = F5 * F7;
    F9 = F9 - F10, R10 = PM(-10, I9);
    F8 = F8 * F10, DM(28, I2) = R9;
    F4 = F4 * F7, R7 = PM(-11, I9);
    F4 = F8 + F4, DM(-32, I4) = R9;
    F5 = F5 * F6, R6 = DM(-8, I4);
    F4 = F4 + F5, R5 = DM(-16, I4);
    F8 = F9 * F7, DM(29, I2) = R4;
    F11 = F10 * F4, DM(-24, I4) = R4;
    F4 = F4 * F7, DM(16, I2) = R5;
    F7 = F9 * F10, R9 = PM(-8, I10);
    F4 = F4 - F7, R7 = PM(-24, I10);
    F8 = F8 + F11, DM(27, I2) = R9;
    F10 = F5 * F7, DM(20, I2) = R7;
    F8 = F8 + F10, DM(17, I2) = R6;
    F10 = F6 * F9;
    F9 = F5 * F9;
    F4 = F4 + F9;
    F7 = F6 * F7;
    F8 = F8 - F10;
    F4 = F4 + F7, R7 = DM(0, I4);
    F9 = F5 * F8, DM(19, I2) = R4;
    F10 = F6 * F4, DM(-8, I4) = R4;
    F9 = F9 + F10, R10 = PM(-9, I9);
    F9 = F9 - F7, DM(18, I2) = R8;
    F9 = F9 * F10, DM(-16, I4) = R8;
    F7 = F7 + F9;
    F5 = F5 * F4, DM(0, I4) = R7;
    F6 = F6 * F8, R7 = DM(8, I4);
    F5 = F5 - F6;
    F5 = F5 - F7;
    F5 = F10 * F5;
    F5 = F7 + F5;
    F5 = F8 * F8, DM(8, I4) = R5;
    F4 = F4 * F4;
    F0 = F5 + F4;
    CALL SQRT;
    F5 = F0 + F0, R4 = DM(16, I4);
    F5 = F5 - F4, R6 = PM(-8, I9);
    F5 = F5 * F6, DM(30, I2) = R0;
    F4 = F4 + F5, MODIFY(I10, M12);
    DM(16, I4) = R4;
_b1484:  MODIFY(I4, M4);
    RTS;
harm:
// ten harmonics of the phase cr + i ci; a second oscillator er + i ei beside them for the Moog, but for the first harmonic
    R5 = DM(-19, I1);
    R6 = DM(-31, I2);
    F5 = F5 * F6, R7 = DM(26, I3);
    F5 = F5 * F7, R4 = PM(-7, I8);
    F4 = F4 - F5, DM(20, I2) = R6;
    DM(17, I2) = R4;
    R4 = DM(31, I1);
    DM(28, I2) = R4;
    R4 = DM(-32, I2);
    DM(29, I2) = R4;
    R4 = DM(-30, I2);
    DM(27, I2) = R4;
    I4 = I3;
    I10 = BS_CON + 72;
    LCNTR = 10, DO _b1494 UNTIL LCE;
    R4 = PM(-32, I10);
    R5 = PM(-22, I10);
    R7 = DM(28, I2);
    F8 = F4 * F7, R9 = DM(29, I2);
    F10 = F5 * F9, R11 = DM(20, I2);
    F8 = F8 - F10, R12 = DM(27, I2);
    F4 = F4 * F11, DM(12, I2) = R4;
    F5 = F5 * F12, R10 = DM(-19, I1);
    F4 = F4 - F5, R5 = DM(26, I4);
    F4 = F10 * F4, R6 = DM(17, I2);
    F4 = F8 + F4, MODIFY(I4, M4);
    F4 = F4 * F5, MODIFY(I10, M12);
    F4 = F6 + F4, R6 = DM(-32, I2);
    F8 = F9 * F6, DM(17, I2) = R4;
    F6 = F7 * F6, R4 = DM(31, I1);
    F5 = F7 * F4;
    F4 = F9 * F4;
    F4 = F6 + F4, R6 = DM(-30, I2);
    F5 = F5 - F8, DM(29, I2) = R4;
    F7 = F12 * F6, R4 = DM(-31, I2);
    F5 = F11 * F4, DM(28, I2) = R5;
    F6 = F11 * F6;
    F4 = F12 * F4;
    F5 = F5 - F7;
    F4 = F6 + F4, DM(16, I2) = R5;
    DM(27, I2) = R4;
_b1494:  DM(20, I2) = R5;
    RTS;
step:
    R4 = DM(3, I2);
    R5 = PM(-7, I9);
    F4 = F4 * F5, R5 = PM(-6, I9);
    F5 = F4 * F5, R6 = DM(-23, I2);
    F6 = F5 + F6, R7 = PM(-5, I9);
    F4 = F4 * F7, R7 = PM(-4, I9);
    F7 = F6 * F7, DM(17, I2) = R6;
    F4 = F4 - F7, R7 = DM(-22, I2);
    F4 = F4 + F7, DM(3, I2) = R6;
    DM(-23, I2) = R4;
    R4 = PM(-3, I9);
    F4 = F6 * F4;
    F4 = F5 - F4;
    F4 = ABS F6, DM(-22, I2) = R4;
    DM(4, I2) = R4;
    CALL lv_in;
// the stroke
    R5 = DM(-2, I1);
    F6 = F4 - F5, R7 = PM(-2, I9);
    COMP(F4, F5), R8 = PM(-1, I9);
    IF GT R7 = PASS R8;
    F4 = F6 * F7;
    F4 = F5 + F4;
    DM(-2, I1) = R4;
    DM(30, I2) = R4;
    CALL level_;
    R4 = DM(3, I2);
    R5 = DM(31, I2);
    F4 = F4 * F5, R5 = DM(-1, I1);
    F4 = ABS F4, R7 = PM(0, I9);
    F6 = F4 - F5, R8 = PM(1, I9);
    R9 = PASS R7, DM(6, I2) = R4;
    COMP(F4, F5);
    IF GT R9 = PASS R8;
    F4 = F6 * F9, R8 = PM(2, I9);
    F4 = F5 + F4, R5 = DM(0, I1);
    F6 = F4 - F5, R9 = PM(27, I8);
    COMP(F4, F5), DM(-1, I1) = R4;
    IF GT R8 = PASS R7;
    F6 = F6 * F8, R7 = DM(7, I1);
    F5 = F5 + F6, R8 = PM(3, I9);
    F7 = F7 * F8, R6 = PM(-7, I8);
    DM(7, I1) = R7;
    R7 = DM(14, I0);
    COMP(R7, R9), DM(0, I1) = R5;
    DM(-25, I3) = R6;
    IF LE JUMP (PC, _b1689);
    R10 = DM(6, I1);
    R11 = PM(4, I9);
    F10 = F10 * F11;
    DM(6, I1) = R10;
_b1689:
    R10 = DM(13, I0);
    R11 = PM(5, I9);
    COMP(R10, R11);
    IF GE JUMP (PC, _b1690);
    R10 = PM(6, I9);
    F5 = F5 * F10;
    COMP(F4, F5);
    IF LE JUMP (PC, _b1690);
    R5 = PM(7, I9);
    COMP(F4, F5);
    IF LE JUMP (PC, _b1690);
    COMP(R7, R9), R4 = PM(8, I9);
    DM(13, I0) = R4;
    IF LE JUMP (PC, _b1691);
    R4 = PM(-3, I8);
    DM(-25, I3) = R4;
    R4 = PM(-31, I8);
    DM(14, I0) = R6;
    DM(7, I1) = R8;
    DM(6, I1) = R4;
_b1691:
_b1690:
    R4 = DM(13, I0);
    R4 = PASS R4;
    IF LE JUMP (PC, _b1692);
    R4 = R4 - 1;
    DM(13, I0) = R4;
_b1692:
    R4 = DM(14, I0);
    R5 = PM(-27, I9);
    COMP(R4, R5);
    IF GE JUMP (PC, _b1693);
    R4 = R4 + 1;
    DM(14, I0) = R4;
_b1693:
    R4 = DM(14, I0);
    R5 = PM(9, I9);
    COMP(R4, R5);
    IF NE JUMP (PC, _b1694);
    I4 = I0;
    MODIFY(I4, 332);
    LCNTR = 8, DO _b1695 UNTIL LCE;
    R4 = PM(-7, I8);
    DM(-32, I4) = R4;
    DM(-24, I4) = R4;
_b1695:  MODIFY(I4, M4);
_b1694:
    CALL bank;
    R4 = DM(25, I0);
    R4 = PASS R4;
    IF NE JUMP (PC, _b1696);
    CALL choose;
_b1696:
    R4 = DM(25, I0);
    R4 = R4 + 1, R5 = PM(10, I9);
    COMP(R4, R5), DM(25, I0) = R4;
    IF NE JUMP (PC, _b1697);
    R4 = PM(-7, I8);
    DM(25, I0) = R4;
_b1697:
// the level of the chosen band and its louder neighbour, and the input alone until they have filled
    R4 = PM(-7, I8);
    DM(18, I2) = R4;
    DM(19, I2) = R4;
    I4 = I0;
    MODIFY(I4, 316);
    I5 = 0;
    LCNTR = 8, DO _b1698 UNTIL LCE;
    R7 = I5;
    R8 = DM(22, I0);
    COMP(R7, R8), R5 = PM(-7, I8);
    R6 = PM(-31, I8);
    IF EQ R5 = PASS R6;
    R8 = DM(23, I0);
    COMP(R7, R8), R4 = DM(8, I4);
    IF EQ R5 = PASS R6;
    F5 = F5 - F4, R6 = PM(11, I9);
    F5 = F5 * F6, R6 = DM(-32, I4);
    F4 = F4 + F5, R5 = DM(18, I2);
    F6 = F4 * F6, R7 = DM(-24, I4);
    F5 = F5 + F6, DM(8, I4) = R4;
    F4 = F4 * F7, R6 = DM(19, I2);
    F4 = F6 + F4, DM(18, I2) = R5;
    DM(19, I2) = R4;
    MODIFY(I4, M4);
_b1698:  MODIFY(I5, M4);
    F5 = F5 * F5, R6 = PM(-30, I8);
    F4 = F4 * F4;
    F0 = F5 + F4;
    CALL SQRT;
    F4 = F6 * F0, R5 = DM(1, I1);
    F6 = F4 - F5, R7 = PM(-2, I9);
    COMP(F4, F5), R8 = PM(-1, I9);
    IF GT R7 = PASS R8;
    F4 = F6 * F7, DM(16, I2) = R4;
    F4 = F5 + F4;
    DM(1, I1) = R4;
    DM(30, I2) = R4;
    CALL level_;
    R4 = DM(16, I2);
    R5 = DM(31, I2);
    F4 = F4 * F5, R5 = DM(2, I1);
    R6 = DM(539, I0);
    R6 = PASS R6;
    IF NE R4 = R4 - R4;                   // nothing above the noise: shut
    R6 = DM(542, I0);
    R6 = PASS R6;
    IF NE R4 = R4 - R4;                   // nothing but what stands still: shut
    R6 = DM(6, I2);
    F7 = F6 - F5, R8 = PM(2, I9);
    COMP(F6, F5), R9 = PM(1, I9);
    IF GT R8 = PASS R9;
    F6 = F7 * F8, R7 = PM(12, I9);
    F5 = F5 + F6, R6 = DM(3, I1);
    F5 = F5 - F6, DM(2, I1) = R5;
    F5 = F5 * F7, R8 = DM(6, I1);
    F5 = F6 + F5, R6 = DM(4, I1);
    F5 = F5 - F6, DM(3, I1) = R5;
    F5 = F7 * F5, R9 = DM(-15, I1);
    F5 = F6 + F5, R6 = DM(5, I1);
    F8 = F8 - F6, DM(4, I1) = R5;
    F8 = F7 * F8;
    F6 = F6 + F8, R8 = DM(8, I1);
    F5 = F5 * F9, DM(5, I1) = R6;
    F5 = F6 * F5, R6 = PM(-7, I8);
    F5 = F5 - F4;
    F5 = MAX(F5, F6);
    F5 = F5 - F8;
    F5 = F7 * F5;
    F5 = F8 + F5;
    F4 = F4 + F5, DM(8, I1) = R5;
    DM(7, I2) = R4;
    CALL turn;
    R5 = DM(-29, I2);
    R6 = PM(14, I9);
    F0 = F5 * F6, R4 = PM(13, I9);
    CALL EXP2;
    F4 = F4 * F0, R5 = PM(15, I9);
    F4 = F4 * F5, DM(13, I2) = R4;
    DM(26, I2) = R4;
    CALL rotate;
    R4 = DM(31, I1);
    R7 = DM(-32, I2);
    CALL spin;
    DM(-32, I2) = R4;
    R4 = DM(-19, I1);
    F4 = PASS F4, DM(31, I1) = R6;
    IF LE JUMP (PC, _b1699);
    R4 = DM(13, I2);
    R5 = PM(17, I9);
    F4 = F4 * F5;
    DM(26, I2) = R4;
    CALL rotate;
    R4 = DM(-31, I2);
    R7 = DM(-30, I2);
    CALL spin;
    DM(-31, I2) = R6;
    DM(-30, I2) = R4;
_b1699:
// steady
    R4 = DM(9, I2);
    F4 = PASS F4;
    IF LE JUMP (PC, _b1700);
    R5 = PM(-7, I8);
    DM(-25, I1) = R5;
    JUMP (PC, _b1701);
_b1700:
    R5 = DM(-25, I1);
    R6 = PM(18, I9);
    COMP(R5, R6);
    IF GE JUMP (PC, _b1702);
    R5 = R5 + 1;
    DM(-25, I1) = R5;
_b1702:
_b1701:
    R7 = DM(-25, I1);
    R8 = PM(27, I8);
    COMP(R7, R8), R5 = PM(19, I9);
    R6 = PM(-1, I9);
    IF LT R5 = PASS R6;
    R9 = DM(18, I1);
    R10 = DM(7, I2);
    F10 = F10 - F9;
    F10 = F5 * F10;
    F9 = F9 + F10, R10 = DM(19, I1);
    F9 = F9 - F10, DM(18, I1) = R9;
    F5 = F5 * F9;
    F5 = F10 + F5;
    F4 = PASS F4, DM(19, I1) = R5;
    IF LE JUMP (PC, _b1703);
    R4 = DM(20, I1);
    F9 = MIN(F5, F4);
    F9 = F9 - F4;
    F9 = F6 * F9;
    F4 = F4 + F9;
    DM(20, I1) = R4;
    JUMP (PC, _b1704);
_b1703:
    R9 = DM(-26, I1);
    R9 = R9 + 1, R10 = DM(10, I2);
    F10 = PASS F10, R4 = PM(-7, I8);
    IF LE R9 = PASS R4;
    R4 = PM(20, I9);
    COMP(R9, R4), DM(-26, I1) = R9;
    IF LE JUMP (PC, _b1705);
    R4 = DM(20, I1);
    R9 = PM(21, I9);
    F4 = F4 * F9;
    F9 = MAX(F5, F4);
    F4 = MIN(F4, F9);
    DM(20, I1) = R4;
    JUMP (PC, _b1706);
_b1705:
    R4 = DM(20, I1);
    COMP(F5, F4);
    IF LE JUMP (PC, _b1707);
    F9 = F5 - F4, R12 = PM(24, I9);
    F12 = F4 * F12, R10 = PM(22, I9);
    COMP(F5, F12), R11 = PM(23, I9);
    IF GT R10 = PASS R11;
    COMP(R7, R8);
    IF LT R10 = PASS R6;
    F6 = F9 * F10;
    F4 = F4 + F6;
    DM(20, I1) = R4;
    JUMP (PC, _b1708);
_b1707:
    DM(20, I1) = R5;
_b1708:
_b1706:
_b1704:
// how hard, how long ago
    R4 = DM(9, I1);
    R5 = DM(4, I2);
    F6 = F5 - F4, R7 = PM(25, I9);
    COMP(F5, F4), R8 = PM(1, I9);
    IF GT R7 = PASS R8;
    F5 = F6 * F7, R6 = PM(20, I9);
    F4 = F4 + F5, R5 = DM(14, I0);
    COMP(R5, R6), DM(9, I1) = R4;
    IF NE JUMP (PC, _b1709);
    R6 = DM(10, I1);
    F6 = PASS F6;
    IF NE JUMP (PC, _b1710);
    DM(10, I1) = R4;
    JUMP (PC, _b1711);
_b1710:
    F8 = F4 - F6, R7 = PM(26, I9);
    F7 = F7 * F8;
    F6 = F6 + F7;
    DM(10, I1) = R6;
_b1711:
    R8 = PM(27, I9);
    F0 = F4 + F8, R6 = PM(-31, I8);
    R7 = PM(-9, I8);
    CALL LOG2;
    R4 = PASS R0, R9 = DM(10, I1);
    F0 = F8 + F9;
    CALL LOG2;
    F4 = F4 - F0, R8 = PM(28, I9);
    F4 = F4 * F8;
    F4 = MAX(F7, F4);
    F4 = MIN(F6, F4);
    DM(11, I1) = R4;
_b1709:
    R4 = DM(12, I1);
    R6 = DM(11, I1);
    F6 = F6 - F4, R7 = PM(-9, I9);
    F6 = F6 * F7;
    F4 = F4 + F6;
    F4 = FLOAT R5, DM(12, I1) = R4;
    R5 = PM(29, I9);
    F4 = F4 * F5;
    DM(16, I2) = R4;
    R4 = PM(-7, I8);
    DM(27, I2) = R4;
    I4 = I1;
    LCNTR = 3, DO _b1712 UNTIL LCE;
    R5 = DM(16, I2);
    R6 = DM(-12, I4);
    F7 = MAX(F5, F6), R8 = DM(-11, I4);
    F7 = MIN(F7, F8), R4 = DM(27, I2);
    F6 = F7 - F6, R7 = DM(-8, I4);
    F6 = F6 * F7, MODIFY(I4, M4);
    F4 = F4 + F6;
_b1712:  DM(27, I2) = R4;
    R6 = DM(13, I1);
    F4 = F4 - F6, R7 = PM(30, I9);
    F4 = F4 * F7, R9 = PM(-26, I8);
    F4 = F6 + F4, R6 = DM(14, I1);
    F4 = F4 - F6, DM(13, I1) = R4;
    F4 = F7 * F4;
    F4 = F6 + F4, R6 = DM(7, I1);
    DM(14, I1) = R4;
    R4 = DM(16, I1);
    F6 = F6 - F4;
    F6 = F7 * F6;
    F4 = F4 + F6, R6 = DM(17, I1);
    F4 = F4 - F6, DM(16, I1) = R4;
    F4 = F7 * F4;
    F4 = F6 + F4, R6 = PM(31, I9);
    F5 = F5 * F6, R6 = PM(-31, I8);
    F5 = MIN(F5, F6), DM(17, I1) = R4;
    R4 = DM(-7, I2);
    F5 = F5 - F4;
    R8 = 0x3ab5eb08;
    F5 = F5 * F8, R8 = DM(13, I2);
    F8 = F8 * F9;
    R9 = 0x42240000;
    F8 = F8 - F9;
    R9 = 0x3cc7ce0c;
    F4 = F4 + F5, R5 = PM(-7, I8);
    F8 = F8 * F9, DM(-7, I2) = R4;
    F8 = MAX(F5, F8), R4 = DM(15, I1);
    F8 = MIN(F6, F8);
    F8 = F8 - F4;
    F7 = F7 * F8, R8 = PM(4, I8);
    F4 = F4 + F7;
    F4 = F4 * F8, DM(15, I1) = R4;
    R7 = 0x3e75c28f;
    F4 = F7 + F4;
    DM(-27, I3) = R4;
// the hand
    R4 = DM(21, I1);
    R7 = DM(4, I2);
    F8 = F7 - F4, R10 = PM(1, I9);
    R9 = 0x3c61fb8c;
    COMP(F7, F4);
    IF GT R9 = PASS R10;
    F7 = F8 * F9;
    F4 = F4 + F7, R7 = PM(-24, I8);
    F0 = F4 + F7, DM(21, I1) = R4;
    CALL LOG2;
    R7 = DM(22, I1);
    R8 = 0x3bda740e;
    F7 = F7 - F8, R8 = DM(14, I0);
    R9 = 0x1770;
    R8 = MIN(R8, R9), R4 = PM(-5, I8);
    F8 = FLOAT R8, DM(22, I2) = R6;
    R9 = 0x3ada740e;
    F4 = F0 * F4;
    F8 = F8 * F9;
    F7 = MAX(F4, F7);
    F8 = F8 - F6, DM(22, I1) = R7;
    F5 = MAX(F5, F8);
    F4 = F7 - F4, R7 = PM(13, I8);
    F5 = MIN(F6, F5);
    F4 = F4 - F7;
    R7 = 0x41f00000;
    F5 = F5 * F7;
    F4 = F4 - F5;
    F4 = PASS F4;
    IF LE JUMP (PC, _b1713);
    R7 = 0xc0400000;
    R5 = 0xc2700000;
    F4 = F4 * F7;
    F4 = MAX(F5, F4), R5 = PM(-25, I9);
    F0 = F4 * F5;
    CALL EXP2;
    DM(22, I2) = R0;
_b1713:
    R4 = DM(23, I1);
    R5 = DM(22, I2);
    F7 = F5 - F4, R9 = PM(30, I9);
    R8 = 0x3ca8e6b3;
    COMP(F5, F4);
    IF LT R8 = PASS R9;
    F5 = F7 * F8;
    F4 = F4 + F5, R5 = DM(24, I1);
    F4 = F4 - F5, DM(23, I1) = R4;
    F4 = F10 * F4;
    F4 = F5 + F4, R5 = DM(-18, I1);
    DM(24, I1) = R4;
    R4 = DM(-29, I2);
    COMP(F4, F5);
    IF GT DM(8, I2) = R6;
    R4 = DM(542, I0);
    R4 = PASS R4;
    IF NE DM(8, I2) = R6;                  // and muted
    R4 = DM(25, I1);
    R5 = DM(11, I2);
    F5 = F5 - F4;
    R7 = 0x3e4c0b7f;
    F5 = F5 * F7;
    F4 = F4 + F5, R5 = DM(26, I1);
    F4 = F4 - F5, DM(25, I1) = R4;
    F4 = F7 * F4, R7 = DM(8, I2);
    F4 = F5 + F4, R5 = DM(27, I1);
    F8 = F7 - F5, DM(26, I1) = R4;
    R9 = 0x3dd75e7c;
    F8 = F8 * F9;
    F5 = F5 + F8, R8 = DM(28, I1);
    F5 = F5 - F8, DM(27, I1) = R5;
    F5 = F9 * F5, R9 = PM(-1, I9);
    F5 = F8 + F5, R8 = DM(29, I1);
    F7 = F7 - F8, DM(28, I1) = R5;
    F7 = F7 * F9;
    F7 = F8 + F7, R8 = DM(30, I1);
    F7 = F7 - F8, DM(29, I1) = R7;
    F7 = F9 * F7;
    F7 = F8 + F7;
    R8 = 0x3f333333;
    F4 = F4 * F8, DM(30, I1) = R7;
    R8 = 0x3f733333;
    F5 = MAX(F5, F7);
    F5 = F8 * F5;
    F4 = F6 - F4;
    F5 = F6 - F5;
    F4 = F4 * F5;
    DM(23, I2) = R4;
// two of the ten gains
    R4 = DM(27, I0);
    DM(-15, I3) = R4;
    CALL onegain;
    R4 = DM(27, I0);
    R4 = R4 + 1;
    DM(-15, I3) = R4;
    CALL onegain;
    R4 = DM(27, I0);
    R5 = 0x2;
    R4 = R4 + R5;
    R5 = 0xa;
    COMP(R4, R5), DM(27, I0) = R4;
    IF NE JUMP (PC, _b1715);
    R4 = PM(-7, I8);
    DM(27, I0) = R4;
_b1715:
    CALL harm;
    R7 = DM(10, I0);
    R7 = PASS R7, R5 = PM(-7, I8);
    R6 = DM(-25, I2);
    R4 = DM(-24, I2);
    IF NE R5 = PASS R6;
    F5 = F5 - F4, R7 = PM(-9, I9);
    F6 = PASS F6, R8 = PM(11, I9);
    IF EQ R7 = PASS R8;
    F5 = F5 * F7, R6 = DM(20, I1);
    F4 = F4 + F5, R5 = DM(17, I2);
    F5 = F5 * F6, R6 = DM(24, I1);
    F5 = F5 * F6, R6 = DM(23, I2);
    F5 = F5 * F6, R6 = DM(-20, I1);
    F5 = F5 * F6, DM(-24, I2) = R4;
    F4 = F4 * F5, R5 = DM(14, I1);
    R6 = PM(-25, I9);
    F0 = F5 * F6;
    CALL EXP2;
    F4 = F4 * F0, R6 = DM(-21, I2);
    R5 = 0x3f7a6035;
    F5 = F4 * F5;
    R7 = 0xbffa6035;
    F6 = F5 + F6;
    F4 = F4 * F7;
    R7 = 0xbffa5063;
    F7 = F6 * F7;
    F4 = F4 - F7, R7 = DM(-20, I2);
    F4 = F4 + F7;
    DM(-21, I2) = R4;
    R4 = 0x3f74e00c;
    F4 = F6 * F4;
    F4 = F5 - F4, R5 = DM(-19, I2);
    DM(-20, I2) = R4;
    R4 = DM(-5, I2);
    F4 = F6 * F4;
    F4 = F4 + F5, R5 = DM(-3, I2);
    F7 = F6 - F4;
    F5 = F5 * F7, R7 = DM(-18, I2);
    F5 = F5 + F7;
    DM(-19, I2) = R5;
    R5 = DM(-1, I2);
    F5 = F6 * F5, R6 = DM(1, I2);
    F6 = F4 * F6;
    F5 = F5 - F6, R6 = DM(-17, I2);
    DM(-18, I2) = R5;
    R5 = DM(-4, I2);
    F5 = F4 * F5;
    F5 = F5 + F6, R6 = DM(-2, I2);
    F7 = F4 - F5, DM(17, I2) = R5;
    F6 = F6 * F7, R7 = DM(-16, I2);
    F6 = F6 + F7;
    DM(-17, I2) = R6;
    R6 = DM(0, I2);
    F4 = F4 * F6, R6 = DM(2, I2);
    F5 = F5 * F6;
    F4 = F4 - F5;
    DM(-16, I2) = R4;
    RTS;
spin:                                   // the oscillator (R4, R7) turned by (DM(28), DM(29)) and held at size 1: -> (R4, R6)
    R5 = DM(28, I2);
    F6 = F4 * F5, R8 = DM(29, I2);
    F5 = F5 * F7;
    F9 = F7 * F8, R7 = PM(-26, I8);
    F4 = F4 * F8;
    F6 = F6 - F9;
    F4 = F4 + F5, R5 = PM(16, I9);
    F8 = F6 * F6;
    F9 = F4 * F4;
    F8 = F8 + F9;
    F7 = F7 * F8;
    F5 = F5 - F7;
    F4 = F4 * F5;
    F6 = F6 * F5;
    RTS;
begin:
    R4 = DM(11, I0);
    R4 = PASS R4;
    IF NE JUMP (PC, _b1834);
    R4 = 0xf4240;
    DM(14, I0) = R4;
    R4 = PM(15, I8);
    DM(21, I0) = R4;
    R4 = PM(-3, I8);
    DM(-24, I1) = R4;
    DM(28, I0) = R4;
    DM(30, I0) = R4;
    R4 = 0x10000000;
    DM(-31, I1) = R4;
    R4 = 0x1770;
    DM(-25, I1) = R4;
    R4 = PM(5, I8);
    DM(-29, I2) = R4;
    DM(-28, I2) = R4;
    R4 = PM(-6, I8);
    DM(-27, I2) = R4;
    DM(-26, I2) = R4;
    DM(22, I1) = R4;
    R4 = PM(-31, I8);
    DM(23, I1) = R4;
    DM(31, I1) = R4;
    DM(-31, I2) = R4;
    R4 = DM(5, I0);
    DM(12, I0) = R4;
    R4 = DM(8, I0);
    DM(-22, I1) = R4;
    R4 = DM(7, I0);
    DM(-23, I1) = R4;
    I4 = I3;
    I10 = BS_CON + 92;
    LCNTR = 8, DO _b1835 UNTIL LCE;
    R4 = PM(-32, I10);
    DM(-12, I4) = R4;
    MODIFY(I4, M4);
_b1835:  MODIFY(I10, M12);
    R4 = DM(-22, I1);
    F4 = F4 - F4;
    F4 = PASS F4;
    IF EQ JUMP (PC, _b1836);
    R4 = PM(-18, I9);
    DM(-22, I1) = R4;
_b1836:
    R4 = DM(-23, I1);
    F4 = F4 - F4;
    F4 = PASS F4;
    IF EQ JUMP (PC, _b1837);
    R4 = PM(-18, I9);
    DM(-23, I1) = R4;
_b1837:
    R4 = DM(-22, I1);
    R5 = PM(-7, I8);
    F4 = MAX(F4, F5), R6 = PM(5, I8);
    F4 = MIN(F4, F6);
    DM(-22, I1) = R4;
    R4 = DM(-23, I1);
    F4 = MAX(F4, F5);
    F4 = MIN(F4, F6);
    DM(-23, I1) = R4;
_b1834:
// the float knobs, held to their ranges; a NaN or an infinity, which min and max would hand on, is the default
    R4 = DM(9, I0);
    F4 = F4 - F4, DM(28, I2) = R4;
    F4 = PASS F4;
    IF EQ JUMP (PC, _b1838);
    R4 = PM(-7, I8);
    DM(28, I2) = R4;
_b1838:
    R4 = DM(28, I2);
    R5 = 0xc2700000;
    F4 = MAX(F4, F5), R5 = PM(-14, I8);
    F4 = MIN(F4, F5), R5 = PM(-25, I9);
    F0 = F4 * F5;
    CALL EXP2;
    R4 = DM(8, I0);
    F4 = F4 - F4, DM(16, I2) = R4;
    F4 = PASS F4, DM(-25, I2) = R0;
    IF EQ JUMP (PC, _b1839);
    R4 = PM(-18, I9);
    DM(16, I2) = R4;
_b1839:
    R4 = DM(7, I0);
    F4 = F4 - F4, DM(17, I2) = R4;
    F4 = PASS F4;
    IF EQ JUMP (PC, _b1840);
    R4 = PM(-18, I9);
    DM(17, I2) = R4;
_b1840:
    R4 = DM(6, I0);
    F4 = F4 - F4, DM(27, I2) = R4;
    F4 = PASS F4;
    IF EQ JUMP (PC, _b1841);
    R4 = PM(5, I8);
    DM(27, I2) = R4;
_b1841:
    R4 = DM(27, I2);
    R5 = PM(-7, I8);
    F4 = MAX(F4, F5), R6 = PM(5, I8);
    F4 = MIN(F4, F6);
// Tone and Body go to where they are set at 0.2 a millisecond; another voice comes in when this one has faded out: thrown at once, all three click
    R7 = DM(16, I2);
    F7 = MAX(F7, F5), R8 = DM(-22, I1);
    R9 = 0x3d888889;
    F7 = MIN(F7, F6);
    F10 = F8 - F9;
    F7 = MAX(F7, F10);
    F10 = F8 + F9;
    F7 = MIN(F7, F10), R10 = DM(17, I2);
    F10 = MAX(F10, F5);
    F6 = MIN(F10, F6), R10 = DM(-23, I1);
    F11 = F10 - F9;
    F6 = MAX(F6, F11), R11 = DM(5, I0);
    F9 = F9 + F10;
    F6 = MIN(F6, F9), R9 = DM(12, I0);
    COMP(R9, R11);
    IF EQ JUMP (PC, _b1842);
    R12 = PM(-23, I8);
    F12 = F0 * F12, R9 = DM(-24, I2);
    COMP(F9, F12);
    IF LE JUMP (PC, _b1843);
    DM(-25, I2) = R5;
    JUMP (PC, _b1844);
_b1843:
    DM(12, I0) = R11;
    DM(11, I0) = R5;
_b1844:
_b1842:
    R5 = DM(11, I0);
    R5 = PASS R5;
    IF EQ JUMP (PC, _b1846);
    COMP(F7, F8);
    IF NE JUMP (PC, _b1846);
    COMP(F6, F10);
    IF NE JUMP (PC, _b1846);
    R5 = DM(-21, I1);
    COMP(F5, F4);
    IF EQ JUMP (PC, _b1845);
_b1846:
    R5 = PM(-3, I8);
    DM(11, I0) = R5;
    DM(-22, I1) = R7;
    DM(-23, I1) = R6;
    DM(-21, I1) = R4;
    CALL knobs;
_b1845:
    RTS;
LOG2:                                   // F0 > 0 -> its log2. These four change R0-R3 only
    R1 = LOGB F0;
    R3 = -R1;
    F0 = SCALB F0 BY R3, R2 = PM(-31, I8);
    F2 = F0 - F2;
    F3 = FLOAT R1;
    I11 = BS_POLY;
    CALL horner;
    F0 = F0 * F2;
    F0 = F0 + F3;
    RTS;
horner:                                 // I11: seven coefficients, the highest first; F2 the argument
    R0 = PM(I11, M12);
    LCNTR = 6, DO ho_e UNTIL LCE;
        F0 = F0 * F2, R1 = PM(I11, M12);
        NOP;
ho_e:   F0 = F0 + F1;
    RTS;
EXP2:                                   // 2 ^ F0
    R3 = FIX F0;
    F2 = FLOAT R3;
    F2 = F0 - F2;
    I11 = BS_POLY + 7;
    CALL horner;
    F0 = SCALB F0 BY R3;
    RTS;
DIV:                                    // F0 / F1
    F2 = RECIPS F1;
    F0 = F0 * F2, R3 = PM(-30, I8);
    F1 = F1 * F2;
    LCNTR = 3, DO dv_e UNTIL LCE;
        F2 = F3 - F1;
        F0 = F0 * F2;
dv_e:   F1 = F1 * F2;
    RTS;
SQRT:                                   // F0 >= 0; the seed from the exponent's bits: RSQRTS has not been measured on the unit
    R1 = PM(-29, I8);
    F0 = MAX(F0, F1);
    R1 = LSHIFT R0 BY -1;
    R2 = PM(-28, I8);
    R1 = R2 - R1;
    LCNTR = 3, DO sr_e UNTIL LCE;
        F2 = F1 * F1;
        F2 = F2 * F0, R3 = PM(-27, I8);
        F2 = F3 - F2;
        F1 = F1 * F2, R3 = PM(-26, I8);
sr_e:   F1 = F1 * F3;
    F0 = F0 * F1;
    RTS;

// The level stage (tools/suboct/block/level.py; follow.c). The block is as before down to a recent stroke peak of 0.0145; under it a gain,
// boost only, that is a smooth function of that peak (softer in is still softer out, by 0.06 dB a dB), and a shut-off under the idle noise.
// At and above it the gain is exactly 1. The recent peak: of the last three halves of 0.5 s in which something was played, and at once of a
// louder one. A struck string jumps, then dies away: what does neither for 180 ms (mains hum, or hum under a knob turned up) is shut and muted
// when brought up.
// in: DM(3, I2) the high-passed sample. out: DM(3, I2) with the gain, DM(4, I2) and F4 its size; 539 = 1 when nothing stands above the noise
lv_in:
    R4 = DM(3, I2);
    F8 = ABS F4;                            // ar
    R4 = DM(517, I0);
    F4 = MAX(F4, F8);
    DM(517, I0) = R4;
    R5 = 0x3ada740e;
    F5 = F8 * F5;
    R4 = DM(519, I0);
    F4 = F4 + F5;
    DM(519, I0) = R4;
    R4 = DM(526, I0);
    R5 = 0x3e1d33e4;
    R6 = 0x3b086400;
    COMP(F8, F4);
    IF LE F5 = PASS F6;
    F6 = F8 - F4;
    F6 = F6 * F5;
    F4 = F4 + F6;
    DM(526, I0) = R4;
    R5 = DM(527, I0);
    F5 = MAX(F5, F4);
    DM(527, I0) = R5;
    R4 = DM(532, I0);
    R4 = R4 + 1;
    DM(532, I0) = R4;
    R5 = 600;
    COMP(R4, R5);
    IF NE JUMP (PC, lv_20);
    R4 = 0;                                 // every 100 ms: the smallest, largest and sum of ten averages
    DM(532, I0) = R4;
    R4 = DM(519, I0);
    R5 = DM(521, I0);
    R6 = DM(522, I0);
    R7 = DM(520, I0);
    F5 = MIN(F5, F4);
    F6 = MAX(F6, F4);
    F7 = F7 + F4;
    R9 = DM(533, I0);
    R9 = PASS R9;
    IF NE JUMP (PC, lv_more);
    F5 = PASS F4;                           // the first of the ten
    F6 = PASS F4;
    F7 = PASS F4;
lv_more:
    DM(521, I0) = R5;
    DM(522, I0) = R6;
    DM(520, I0) = R7;
    R4 = 0;
    DM(519, I0) = R4;
    R9 = R9 + 1;
    DM(533, I0) = R9;
    R4 = 10;
    COMP(R9, R4);
    IF NE JUMP (PC, lv_20);
    R4 = 0;                                 // every second: is it noise (flat and quiet), and how high its peaks go
    DM(533, I0) = R4;
    R9 = 0;                                 // flat
    R4 = 0x400ccccd;
    R5 = DM(521, I0);
    F4 = F4 * F5;
    R6 = DM(522, I0);
    COMP(F6, F4);
    IF GE JUMP (PC, lv_f);
    R4 = DM(520, I0);
    R5 = 0x3b83126e;
    COMP(F4, F5);
    IF GE JUMP (PC, lv_f);
    R9 = 1;
lv_f:
    R7 = DM(538, I0);
    R7 = R9 AND R7;                         // two flat seconds
    R4 = DM(523, I0);
    R5 = DM(527, I0);
    COMP(F5, F4);
    IF LT JUMP (PC, lv_fall);
    R7 = PASS R7;
    IF EQ JUMP (PC, lv_nf);
    R6 = 0x3fa00000;
    F6 = F6 * F4;
    F6 = MIN(F5, F6);
    F4 = PASS F4;
    IF GT F5 = PASS F6;
lv_fall:
    DM(523, I0) = R5;
lv_nf:
    DM(538, I0) = R9;
    R4 = 0;
    DM(527, I0) = R4;
    R7 = PASS R7;
    IF EQ JUMP (PC, lv_known);
    R4 = DM(523, I0);
    R5 = 0x404ccccd;
    F4 = F4 * F5;
    R5 = DM(524, I0);
    COMP(F5, F4);
    IF GE JUMP (PC, lv_known);
    R4 = 0;                                 // the "strokes" were that noise
    DM(524, I0) = R4;
    DM(528, I0) = R4;
    DM(529, I0) = R4;
lv_known:
    R4 = DM(537, I0);
    R5 = 2;
    COMP(R4, R5);
    IF GE JUMP (PC, lv_20);
    R4 = R4 + 1;
    DM(537, I0) = R4;
lv_20:
    R4 = DM(531, I0);
    R4 = R4 + 1;
    DM(531, I0) = R4;
    R5 = 120;
    COMP(R4, R5);
    IF LT JUMP (PC, lv_gain);
    R4 = 0;                                 // every 20 ms: m, the largest of them
    DM(531, I0) = R4;
    R8 = DM(517, I0);
    DM(517, I0) = R4;
    R5 = DM(540, I0);                    // a jump over where the level has stood, or a fall under it: it moves
    R4 = 0x3fa66666;
    F4 = F4 * F5;
    COMP(F8, F4);
    IF GT JUMP (PC, lv_new);
    R4 = 0x3f6b851f;
    F4 = F4 * F5;
    COMP(F8, F4);
    IF LT JUMP (PC, lv_new);
    F5 = MAX(F5, F8);
    R4 = DM(541, I0);
    R4 = R4 + 1;
    JUMP (PC, lv_st);
lv_new:
    F5 = PASS F8;
    R4 = 0;
lv_st:
    DM(540, I0) = R5;
    DM(541, I0) = R4;
    R4 = DM(537, I0);                   // heard: above the noise, and the noise known or far above it
    R5 = 2;
    COMP(R4, R5);
    IF EQ JUMP (PC, lv_kn);
    R5 = 0x3c449ba6;
    COMP(F8, F5);
    IF LE JUMP (PC, lv_no);
lv_kn:
    R4 = DM(523, I0);
    R5 = 0x3fcccccd;
    F4 = F4 * F5;
    COMP(F8, F4);
    IF LE JUMP (PC, lv_no);
    R5 = 0x399d4952;
    COMP(F8, F5);
    IF LE JUMP (PC, lv_no);
    R4 = DM(518, I0);
    R5 = 0x3fa66666;
    F4 = F4 * F5;
    COMP(F8, F4);
    IF LE JUMP (PC, lv_no);
    R4 = DM(535, I0);
    R4 = PASS R4;
    IF NE JUMP (PC, lv_no);
    R4 = 1;                                 // something was played
    DM(535, I0) = R4;
    R4 = DM(524, I0);                     // from nothing: believed 18 steps of 20 ms later
    R4 = PASS R4;
    IF NE JUMP (PC, lv_no);
    R4 = DM(534, I0);
    R5 = 7;
    COMP(R4, R5);
    IF GE JUMP (PC, lv_no);
    DM(534, I0) = R5;
lv_no:
    DM(518, I0) = R8;
    R5 = DM(530, I0);
    F5 = MAX(F5, F8);
    R4 = DM(541, I0);                      // standing still: not played
    R6 = 9;
    COMP(R4, R6);
    IF LT JUMP (PC, lv_h);
    R5 = 0;
    DM(535, I0) = R5;
lv_h:
    DM(530, I0) = R5;
    R4 = DM(535, I0);
    R6 = DM(524, I0);
    R4 = PASS R4;
    IF EQ JUMP (PC, lv_r);
    R6 = PASS R6;                           // from nothing, only once the half is over
    IF EQ JUMP (PC, lv_r);
    F6 = MAX(F6, F5);
    DM(524, I0) = R6;
lv_r:
    R7 = DM(534, I0);
    R7 = R7 + 1;
    DM(534, I0) = R7;
    R9 = 25;
    COMP(R7, R9);
    IF LT JUMP (PC, lv_gain);
    R4 = PASS R4;                           // a half over: kept if something was played in it
    IF EQ JUMP (PC, lv_z);
    R7 = DM(528, I0);                    // the largest of the last three
    R6 = DM(529, I0);
    DM(528, I0) = R6;
    DM(529, I0) = R5;
    F6 = MAX(F6, F5);
    F6 = MAX(F6, F7);
    DM(524, I0) = R6;
lv_z:
    R4 = 0;
    DM(530, I0) = R4;
    DM(535, I0) = R4;
    DM(534, I0) = R4;
lv_gain:
    R4 = DM(523, I0);                      // nz, F9
    R5 = 0x3fcccccd;
    F9 = F4 * F5;
    R5 = 0x3ca3d70a;
    F9 = MIN(F9, F5);
    R7 = DM(524, I0);
    R8 = 0x3f800000;                             // want
    F7 = PASS F7;
    IF LE JUMP (PC, lv_w);
    R5 = 0x3e800000;
    F5 = F7 * F5;
    F9 = MIN(F9, F5);
    R5 = 0x3c6d9168;
    COMP(F7, F5);
    IF GE JUMP (PC, lv_w);
    F0 = PASS F5;
    F1 = PASS F7;
    CALL DIV;
    CALL LOG2;
    R5 = 0x3f70a3d7;
    F0 = F0 * F5;
    CALL EXP2;
    R5 = 0x42000000;
    F8 = MIN(F0, F5);
lv_w:
    R4 = DM(525, I0);
    R5 = 0x3f800000;
    F4 = PASS F4;
    IF EQ F4 = PASS F5;
    F6 = F8 - F4;                           // up in 100 ms, down in 5
    R7 = 0x3d064870;
    R3 = 0x3ada4600;
    COMP(F8, F4);
    IF GT F7 = PASS F3;
    F6 = F6 * F7;
    F4 = F4 + F6;
    COMP(F8, F5);
    IF NE JUMP (PC, lv_g);
    R7 = 0x3f8147ae;
    COMP(F4, F7);
    IF LT F4 = PASS F5;
lv_g:
    DM(525, I0) = R4;
    R6 = DM(526, I0);                      // open above nz, closed again below 0.72 of it
    R7 = 1;
    COMP(F6, F9);
    IF GT JUMP (PC, lv_o);
    R7 = 0x3f3851ec;
    F7 = F7 * F9;
    R5 = DM(536, I0);
    COMP(F6, F7);
    IF LE R5 = R5 - R5;
    R7 = PASS R5;
lv_o:
    DM(536, I0) = R7;
    R6 = 0;                                 // shut
    R5 = 0x37fba882;
    COMP(F9, F5);
    IF LE JUMP (PC, lv_s);
    R7 = PASS R7;
    IF NE JUMP (PC, lv_s);
    R5 = 0x3f800000;
    COMP(F4, F5);
    IF LE JUMP (PC, lv_s);
    R6 = 1;
lv_s:
    DM(539, I0) = R6;
    R6 = DM(541, I0);                      // standing still and brought up: shut and muted, until it moves (the gain may go back to 1 first)
    R7 = 9;
    COMP(R6, R7);
    R6 = 0;
    IF LT JUMP (PC, lv_hm);
    R5 = 0x3f800000;
    COMP(F4, F5);
    IF GT JUMP (PC, lv_hy);
    R6 = DM(542, I0);
    JUMP (PC, lv_hm);
lv_hy:
    R6 = 1;
lv_hm:
    DM(542, I0) = R6;
    R5 = DM(3, I2);
    F5 = F5 * F4;
    DM(3, I2) = R5;
    F4 = ABS F5;
    DM(4, I2) = R4;
    RTS;
