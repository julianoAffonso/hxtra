"""level.py - the Bassist's level stage (HX_BASSIST_LEVEL): soft playing comes out nearly as loud. tools/bassist/kernel.py puts it
into the kernel it generates, as src/sharc/bassist_level.asm; reference.c has the same steps in C under LEVEL, and
tests/test_bassist.py plays one against the other. Without the switch the kernel is the one without any of this.

It is hand-written SHARC, not tosharc.py's: it runs at every 6 kHz step, on words of the instance after the kernel's own."""
import re

import numpy as np

F = np.float32
NAMES = ('w20 w20p wn wsum wmin wmax nf pkr gain p1 smax prev now half c20 c100 cw sage rose isopen known flat shut sref st hum').split()


def _bits(v):
    return "0x%08x" % int(np.float32(v).view(np.uint32))


# reference.c's K() in single precision, by its milliseconds: written out, since numpy's exp of a single differs in its last bit from
# one processor to another
K = {ms: np.uint32(w).view(np.float32) for ms, w in {1: 0x3e1d33e4, 5: 0x3d064870, 80: 0x3b086400, 100: 0x3ada4600}.items()}


C = dict(inv600=F(1) / F(600), k1=K[1], k80=K[80], k5=K[5], k100=K[100], cflat=F(2.2), quiet=F(10) * F(0.0004), rise=F(1.25), nmax2=F(2) * F(0.006),
         npk=F(1.6), forget=F(2) * F(1.6), floor=F(3e-4), played=F(1.3), ncap=F(0.02), nrel=F(0.25), p0=F(0.0145), slope=F(1) - F(0.06), gmax=F(32),
         one=F(1), near=F(1.01), close=F(0.72), tiny=F(3e-5), jump=F(1.3), die=F(1) - F(0.08))
CODE = r"""
// The level stage (tools/bassist/level.py; reference.c under LEVEL). The block is as before down to a recent stroke peak of 0.0145; under it a gain,
// boost only, that is a smooth function of that peak (softer in is still softer out, by 0.06 dB a dB), and a shut-off under the idle noise.
// At and above it the gain is exactly 1. The recent peak: of the last three halves of 0.5 s in which something was played, and at once of a
// louder one. A struck string jumps, then dies away: what does neither for 180 ms (mains hum, or hum under a knob turned up) is shut and muted
// when brought up.
// in: DM(3, I2) the high-passed sample. out: DM(3, I2) with the gain, DM(4, I2) and F4 its size; {shut} = 1 when nothing stands above the noise
lv_in:
    R4 = DM(3, I2);
    F8 = ABS F4;                            // ar
    R4 = DM({w20}, I0);
    F4 = MAX(F4, F8);
    DM({w20}, I0) = R4;
    R5 = {inv600};
    F5 = F8 * F5;
    R4 = DM({wn}, I0);
    F4 = F4 + F5;
    DM({wn}, I0) = R4;
    R4 = DM({p1}, I0);
    R5 = {k1};
    R6 = {k80};
    COMP(F8, F4);
    IF LE F5 = PASS F6;
    F6 = F8 - F4;
    F6 = F6 * F5;
    F4 = F4 + F6;
    DM({p1}, I0) = R4;
    R5 = DM({smax}, I0);
    F5 = MAX(F5, F4);
    DM({smax}, I0) = R5;
    R4 = DM({c100}, I0);
    R4 = R4 + 1;
    DM({c100}, I0) = R4;
    R5 = 600;
    COMP(R4, R5);
    IF NE JUMP (PC, lv_20);
    R4 = 0;                                 // every 100 ms: the smallest, largest and sum of ten averages
    DM({c100}, I0) = R4;
    R4 = DM({wn}, I0);
    R5 = DM({wmin}, I0);
    R6 = DM({wmax}, I0);
    R7 = DM({wsum}, I0);
    F5 = MIN(F5, F4);
    F6 = MAX(F6, F4);
    F7 = F7 + F4;
    R9 = DM({cw}, I0);
    R9 = PASS R9;
    IF NE JUMP (PC, lv_more);
    F5 = PASS F4;                           // the first of the ten
    F6 = PASS F4;
    F7 = PASS F4;
lv_more:
    DM({wmin}, I0) = R5;
    DM({wmax}, I0) = R6;
    DM({wsum}, I0) = R7;
    R4 = 0;
    DM({wn}, I0) = R4;
    R9 = R9 + 1;
    DM({cw}, I0) = R9;
    R4 = 10;
    COMP(R9, R4);
    IF NE JUMP (PC, lv_20);
    R4 = 0;                                 // every second: is it noise (flat and quiet), and how high its peaks go
    DM({cw}, I0) = R4;
    R9 = 0;                                 // flat
    R4 = {cflat};
    R5 = DM({wmin}, I0);
    F4 = F4 * F5;
    R6 = DM({wmax}, I0);
    COMP(F6, F4);
    IF GE JUMP (PC, lv_f);
    R4 = DM({wsum}, I0);
    R5 = {quiet};
    COMP(F4, F5);
    IF GE JUMP (PC, lv_f);
    R9 = 1;
lv_f:
    R7 = DM({flat}, I0);
    R7 = R9 AND R7;                         // two flat seconds
    R4 = DM({nf}, I0);
    R5 = DM({smax}, I0);
    COMP(F5, F4);
    IF LT JUMP (PC, lv_fall);
    R7 = PASS R7;
    IF EQ JUMP (PC, lv_nf);
    R6 = {rise};
    F6 = F6 * F4;
    F6 = MIN(F5, F6);
    F4 = PASS F4;
    IF GT F5 = PASS F6;
lv_fall:
    DM({nf}, I0) = R5;
lv_nf:
    DM({flat}, I0) = R9;
    R4 = 0;
    DM({smax}, I0) = R4;
    R7 = PASS R7;
    IF EQ JUMP (PC, lv_known);
    R4 = DM({nf}, I0);
    R5 = {forget};
    F4 = F4 * F5;
    R5 = DM({pkr}, I0);
    COMP(F5, F4);
    IF GE JUMP (PC, lv_known);
    R4 = 0;                                 // the "strokes" were that noise
    DM({pkr}, I0) = R4;
    DM({prev}, I0) = R4;
    DM({now}, I0) = R4;
lv_known:
    R4 = DM({known}, I0);
    R5 = 2;
    COMP(R4, R5);
    IF GE JUMP (PC, lv_20);
    R4 = R4 + 1;
    DM({known}, I0) = R4;
lv_20:
    R4 = DM({c20}, I0);
    R4 = R4 + 1;
    DM({c20}, I0) = R4;
    R5 = 120;
    COMP(R4, R5);
    IF LT JUMP (PC, lv_gain);
    R4 = 0;                                 // every 20 ms: m, the largest of them
    DM({c20}, I0) = R4;
    R8 = DM({w20}, I0);
    DM({w20}, I0) = R4;
    R5 = DM({sref}, I0);                    // a jump over where the level has stood, or a fall under it: it moves
    R4 = {jump};
    F4 = F4 * F5;
    COMP(F8, F4);
    IF GT JUMP (PC, lv_new);
    R4 = {die};
    F4 = F4 * F5;
    COMP(F8, F4);
    IF LT JUMP (PC, lv_new);
    F5 = MAX(F5, F8);
    R4 = DM({st}, I0);
    R4 = R4 + 1;
    JUMP (PC, lv_st);
lv_new:
    F5 = PASS F8;
    R4 = 0;
lv_st:
    DM({sref}, I0) = R5;
    DM({st}, I0) = R4;
    R4 = DM({known}, I0);                   // heard: above the noise, and the noise known or far above it
    R5 = 2;
    COMP(R4, R5);
    IF EQ JUMP (PC, lv_kn);
    R5 = {nmax2};
    COMP(F8, F5);
    IF LE JUMP (PC, lv_no);
lv_kn:
    R4 = DM({nf}, I0);
    R5 = {npk};
    F4 = F4 * F5;
    COMP(F8, F4);
    IF LE JUMP (PC, lv_no);
    R5 = {floor};
    COMP(F8, F5);
    IF LE JUMP (PC, lv_no);
    R4 = DM({w20p}, I0);
    R5 = {played};
    F4 = F4 * F5;
    COMP(F8, F4);
    IF LE JUMP (PC, lv_no);
    R4 = DM({rose}, I0);
    R4 = PASS R4;
    IF NE JUMP (PC, lv_no);
    R4 = 1;                                 // something was played
    DM({rose}, I0) = R4;
    R4 = DM({pkr}, I0);                     // from nothing: believed 18 steps of 20 ms later
    R4 = PASS R4;
    IF NE JUMP (PC, lv_no);
    R4 = DM({sage}, I0);
    R5 = 7;
    COMP(R4, R5);
    IF GE JUMP (PC, lv_no);
    DM({sage}, I0) = R5;
lv_no:
    DM({w20p}, I0) = R8;
    R5 = DM({half}, I0);
    F5 = MAX(F5, F8);
    R4 = DM({st}, I0);                      // standing still: not played
    R6 = 9;
    COMP(R4, R6);
    IF LT JUMP (PC, lv_h);
    R5 = 0;
    DM({rose}, I0) = R5;
lv_h:
    DM({half}, I0) = R5;
    R4 = DM({rose}, I0);
    R6 = DM({pkr}, I0);
    R4 = PASS R4;
    IF EQ JUMP (PC, lv_r);
    R6 = PASS R6;                           // from nothing, only once the half is over
    IF EQ JUMP (PC, lv_r);
    F6 = MAX(F6, F5);
    DM({pkr}, I0) = R6;
lv_r:
    R7 = DM({sage}, I0);
    R7 = R7 + 1;
    DM({sage}, I0) = R7;
    R9 = 25;
    COMP(R7, R9);
    IF LT JUMP (PC, lv_gain);
    R4 = PASS R4;                           // a half over: kept if something was played in it
    IF EQ JUMP (PC, lv_z);
    R7 = DM({prev}, I0);                    // the largest of the last three
    R6 = DM({now}, I0);
    DM({prev}, I0) = R6;
    DM({now}, I0) = R5;
    F6 = MAX(F6, F5);
    F6 = MAX(F6, F7);
    DM({pkr}, I0) = R6;
lv_z:
    R4 = 0;
    DM({half}, I0) = R4;
    DM({rose}, I0) = R4;
    DM({sage}, I0) = R4;
lv_gain:
    R4 = DM({nf}, I0);                      // nz, F9
    R5 = {npk};
    F9 = F4 * F5;
    R5 = {ncap};
    F9 = MIN(F9, F5);
    R7 = DM({pkr}, I0);
    R8 = {one};                             // want
    F7 = PASS F7;
    IF LE JUMP (PC, lv_w);
    R5 = {nrel};
    F5 = F7 * F5;
    F9 = MIN(F9, F5);
    R5 = {p0};
    COMP(F7, F5);
    IF GE JUMP (PC, lv_w);
    F0 = PASS F5;
    F1 = PASS F7;
    CALL DIV;
    CALL LOG2;
    R5 = {slope};
    F0 = F0 * F5;
    CALL EXP2;
    R5 = {gmax};
    F8 = MIN(F0, F5);
lv_w:
    R4 = DM({gain}, I0);
    R5 = {one};
    F4 = PASS F4;
    IF EQ F4 = PASS F5;
    F6 = F8 - F4;                           // up in 100 ms, down in 5
    R7 = {k5};
    R3 = {k100};
    COMP(F8, F4);
    IF GT F7 = PASS F3;
    F6 = F6 * F7;
    F4 = F4 + F6;
    COMP(F8, F5);
    IF NE JUMP (PC, lv_g);
    R7 = {near};
    COMP(F4, F7);
    IF LT F4 = PASS F5;
lv_g:
    DM({gain}, I0) = R4;
    R6 = DM({p1}, I0);                      // open above nz, closed again below 0.72 of it
    R7 = 1;
    COMP(F6, F9);
    IF GT JUMP (PC, lv_o);
    R7 = {close};
    F7 = F7 * F9;
    R5 = DM({isopen}, I0);
    COMP(F6, F7);
    IF LE R5 = R5 - R5;
    R7 = PASS R5;
lv_o:
    DM({isopen}, I0) = R7;
    R6 = 0;                                 // shut
    R5 = {tiny};
    COMP(F9, F5);
    IF LE JUMP (PC, lv_s);
    R7 = PASS R7;
    IF NE JUMP (PC, lv_s);
    R5 = {one};
    COMP(F4, F5);
    IF LE JUMP (PC, lv_s);
    R6 = 1;
lv_s:
    DM({shut}, I0) = R6;
    R6 = DM({st}, I0);                      // standing still and brought up: shut and muted, until it moves (the gain may go back to 1 first)
    R7 = 9;
    COMP(R6, R7);
    R6 = 0;
    IF LT JUMP (PC, lv_hm);
    R5 = {one};
    COMP(F4, F5);
    IF GT JUMP (PC, lv_hy);
    R6 = DM({hum}, I0);
    JUMP (PC, lv_hm);
lv_hy:
    R6 = 1;
lv_hm:
    DM({hum}, I0) = R6;
    R5 = DM(3, I2);
    F5 = F5 * F4;
    DM(3, I2) = R5;
    F4 = ABS F5;
    DM(4, I2) = R4;
    RTS;
"""

def _sub(t, old, new):
    assert t.count(old) == 1, (old, t.count(old))
    return t.replace(old, new)


def splice(t, words):
    """The generated kernel t, its instance `words` words, with the stage -> (the kernel, its instance's words)."""
    at = {n: words + i for i, n in enumerate(NAMES)}
    end = words + len(NAMES)
    assert not set(at) & set(C)
    code = re.sub(r"\{(\w+)\}", lambda m: str(at[m[1]]) if m[1] in at else _bits(C[m[1]]), CODE)
    t = _sub(t, "do not edit by hand.\n", "do not edit by hand.\n// With the level stage (tools/bassist/level.py, HX_BASSIST_LEVEL): lv_in, called by step, the shut-offs it sets and its\n// %d words of the instance.\n" % len(NAMES))
    t = _sub(t, "I0 the instance (%d words)" % words, "I0 the instance (%d words)" % end)
    t = _sub(t, "LCNTR = %d, DO su_z" % (words - 11), "LCNTR = %d, DO su_z" % (end - 11))
    t = _sub(t, "    DM(4, I2) = R4;\n// the stroke\n", "    DM(4, I2) = R4;\n    CALL lv_in;\n// the stroke\n")
    old = "    CALL level_;\n    R4 = DM(16, I2);\n    R5 = DM(31, I2);\n    F4 = F4 * F5, R5 = DM(2, I1);\n"
    t = _sub(t, old, old + "    R6 = DM(%d, I0);\n    R6 = PASS R6;\n    IF NE R4 = R4 - R4;                   // nothing above the noise: shut\n    R6 = DM(%d, I0);\n    R6 = PASS R6;\n    IF NE R4 = R4 - R4;                   // nothing but what stands still: shut\n" % (at["shut"], at["hum"]))
    # t > top: shut. The compiler names the registers as it likes: the one that holds 1.0 is read from it, and R4 is loaded anew right after
    old = re.findall(r"    COMP\(F4, F\d\);\n    IF GT DM\(8, I2\) = R[0-35-9];\n(?=    R4 = DM\()", t)
    assert len(old) == 1, old
    one = old[0].rsplit("= ", 1)[1].split(";")[0]
    t = _sub(t, old[0], old[0] + "    R4 = DM(%d, I0);\n    R4 = PASS R4;\n    IF NE DM(8, I2) = %s;                  // and muted\n" % (at["hum"], one))
    return t.rstrip("\n") + "\n" + code, end
