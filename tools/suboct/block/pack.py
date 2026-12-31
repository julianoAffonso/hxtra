"""The bass kernel packed for the boot stream, and the routine that opens it (Entry 2 has 7.8 KB left beside one NAM and the owner's extras; the kernel is 12 KB).

A bit-by-bit coder: each bit's chance is guessed from three hashed contexts (which byte of the instruction and the bits before; the byte above; the opcode), then an arithmetic coder.
The words are the ones the boot loader would write (data, then two 48-bit instructions in three words), so opening is plain 32-bit stores. Two instructions are opened at each call, about what a
call of the open kernel costs, the block silent meanwhile (about 0.4 s after the first call); a wrong sum leaves it silent for good. Everything is integer or single-precision add and multiply, so Python and the DSP agree to the bit."""
import os, sys
D = os.path.dirname(os.path.abspath(__file__)); [sys.path.insert(0, D + q) for q in ("/../..", "/../../sharc", "/..", "")]
import numpy as np, sasm
# SLOTS, the coder's table, is room in Block 3 as much as the kernel is: a smaller one packs a little worse (Entry 2 has the bytes) and leaves the words to the builds' features
ASM = D + "/bass_block.asm"                                           # kernel.build(), written by kernel.py
PLAIN = D + "/bass_plain.asm"                                         # the same without the level stage (kernel.build(stage=False))
# LR, K1 and K2 are the ones that pack this kernel smallest of some 160,000 tried, with and without the level stage: they make up for a table of 1700 words (it was 2100)
SLOTS, LR = 1700, 0.3; K1, K2 = 0x6318A84F, 0xB43B3B87; F = np.float32; M32 = 0xFFFFFFFF; TOP = (1 << 31) - 1
def image(dm):
    """the kernel assembled with its data at normal word dm -> (words, entry's 48-bit address). The code starts at an even instruction, three words to two."""
    from block3 import nw, pm_at
    text = open(ASM if os.environ.get("HX_BASSIST_LEVEL") else PLAIN).read(); size = lambda d, p: sasm.assemble(text.replace("BS_DM_BASE", hex(d)).replace("BS_PM_BASE", hex(p)), "bass.asm")
    secs, _ = size(dm, pm_at(dm + 1200)); n = sum(len(s.words) for s in secs if s.kind == "dm"); pm = pm_at(dm + n + 5)
    while nw(pm - 2) >= dm + n: pm -= 2
    secs, sym = size(dm, pm); d = [int(w) & M32 for s in secs if s.kind == "dm" for w in s.words]; c = [w for s in secs if s.kind == "pm" for w in s.words]; c += [0] * (len(c) & 1)
    raw = b"".join(w.to_bytes(6, "little") for w in c); w = d + [0] * (nw(pm) - dm - len(d)) + list(np.frombuffer(raw, "<u4").astype(int)); return [int(q) for q in w], sym["CUSTOM_AMP_ENTRY"], pm, c
def pack(words):
    words = list(words) + [0] * (-len(words) % 3); by_ = np.array(words, "<u4").tobytes(); T = [F(0)] * SLOTS; rng, low, nsh = TOP, 0, 0; lr, sc = F(LR), F(2 ** -12); used = []
    for g in range(0, len(by_), 6):
        up = op = 0
        for by in range(5, -1, -1):
            v = by_[g + by]; cx = [(c * K1) & M32 for c in (by, by + K2 + (up << 8), by + 2 * K2 + (op << 8))]; inb = 1
            for b in range(7, -1, -1):
                bit = v >> b & 1; ix = [(((c + inb) * K2 & M32) >> 12) * SLOTS >> 20 for c in cx]; t = [T[i] for i in ix]; x = F(F(F(t[0] + t[1]) + t[2]) * F(0.25)); x = min(max(x, F(-1)), F(1))
                p = int(F(F(F(x * F(F(2) - abs(x))) * F(2040)) + F(2048))); bound = (rng >> 12) * p; pr = F(F(p) * sc)
                if bit: rng = bound; e = F(F(1) - pr)
                else: low += bound; rng -= bound; e = F(-pr)
                e = F(e * lr)
                for i, q in zip(ix, t): T[i] = F(q + e)
                while rng < 1 << 30: rng *= 2; low *= 2; nsh += 1
                inb = inb * 2 + bit
            up = v
            if by == 5: op = v
        used.append(nsh)
    z = next(z for z in range(31, -1, -1) if ((low + (1 << z) - 1) >> z << z) < low + rng); low = (low + (1 << z) - 1) >> z << z; n = 31 + nsh; code = low >> nsh; rest = low & ((1 << nsh) - 1); n = nsh + -nsh % 32; rest <<= -nsh % 32
    out = [rest >> (n - 32 * (i + 1)) & M32 for i in range(n // 32)]
    while out and out[-1] == 0: out.pop()
    return words, code, out, used
STATE = "BU_LEFT BU_OUT BU_IN BU_RANGE BU_CODE BU_WORD BU_BITS BU_SUM".split()
def tight(text):
    """Straight runs of the text above scheduled as tosharc.py does its own: a move beside a computation. The loader's own words are read through I7."""
    import re, tosharc
    names, at = {}, 0
    for l in text.split("\n"):
        m = re.match(r"(?:(BU_\w+):)?\s*\.(word|space|float) ([^/]*)", l)
        if m:
            if m.group(1): names[m.group(1)] = at
            at += int(m.group(3)) if m.group(2) == "space" else m.group(3).count(",") + 1
    head, body = text.split("    I7 = BU_K + 32;\n"); body, tail = body.split("//back\n"); out = []; F = tosharc.Fn.__new__(tosharc.Fn); F.lines = out; seg = []
    def near(m):
        e = names[m.group(1)] + int((m.group(2) or "0").replace("+", "").strip() or 0) - 32
        return f"DM({e}, I7)" if -32 <= e < 32 else m.group(0)
    def shut(t=None): F.sched(seg, t); seg.clear()
    for l in body.split("\n"):
        l = l.split("//")[0].rstrip(); m = re.match(r"(\w+):\s*(.*)", l); lab = m.group(1) if m else None; t = (m.group(2) if m else l).strip().rstrip(";")
        ends = lab is not None and f"DO {lab} UNTIL" in body
        if lab and not ends: shut(); out.append(lab + ":")
        if not t: continue
        if t.startswith("IF"):                                       # the computation just before a condition is the one it reads
            if seg and seg[-1]["fl"] == 1: seg[-1]["fl"] = 2
        if re.search(r"JUMP|LCNTR|CALL", t): shut(); out.append(f"    {t};"); continue
        t = re.sub(r"DM\((BU_\w+)( \+ \d+)?\)", near, t); rr = lambda q: {int(z) for z in re.findall(r"\b[RF](\d+)\b", q)} | set(re.findall(r"\bI\d+\b", q)); L, _, R = t.partition(" = ")
        mem = "DM(" in t; post = set(re.findall(r"DM\((I\d), 1\)", t))
        if t == "NOP":
            if ends: shut(lab) if seg else out.append(f"{lab}:  NOP;")
            else: seg.append(dict(s="X", t=t, use=set(), df=set(), mem=None, wr=False, fl=0))
            continue
        if t.startswith("COMP"): o = dict(s="C", use=rr(t), df=set(), mem=None, wr=False, fl=2)
        elif t.startswith("IF"): o = dict(s="X", use=rr(t), df=rr(t.split(" = ")[0]), mem=None, wr=False, fl=3)
        elif mem and L.startswith("DM"): o = dict(s="M", use=rr(t), df=post, mem={1}, wr=True, fl=0)
        elif mem: o = dict(s="M", use=rr(R), df=rr(L) | post, mem={1}, wr=False, fl=0)
        elif re.fullmatch(r"[IR]\d+ = [IR]\d+", t): o = dict(s="M", use=rr(R), df=rr(L), mem=None, wr=False, fl=0)
        elif re.fullmatch(r"-?\w+( \+ \d+)?", R) and not rr(R): o = dict(s="X", use=set(), df=rr(L), mem=None, wr=False, fl=0)
        elif "LSHIFT" in t: o = dict(s="X" if "BY R" not in t else "C", use=rr(R), df=rr(L), mem=None, wr=False, fl=0)
        else: o = dict(s="C", use=rr(R), df=rr(L), mem=None, wr=False, fl=0 if "*" in t else 1)
        if mem and re.search(r"DM\(BU_", t): o["s"] = "X"
        o["t"] = t; seg.append(o)
        if ends: shut(lab)
    shut(); return head + "    I7 = BU_K + 32;\n" + "\n".join(out) + "\n" + tail
def loader(dm, pm, at, words, code, packed_at, packed, table, main):
    """The assembly: at = where the kernel opens, main = its entry."""
    span = os.environ.get("BASS_DUMP")                                # lo,hi: a build that never plays: once it has opened (or failed to), its output carries this memory, a word a call (dump.py)
    lo_, hi_ = (int(q, 0) for q in span.split(",")) if span else (0, 0)
    dump = "" if not span else f"""    IF GT JUMP bu_a;
    BIT CLR MODE1 0xE0A000;
    BIT SET MODE1 0x10000;
    NOP;
    R0 = 0;
    L4 = R0;
    L5 = R0;
    I4 = I2;
    R0 = 0x3f000000;
    DM(I4, 1) = R0;
    R0 = 0xbf000000;
    DM(I4, 1) = R0;
    R4 = DM(BU_DI);
    R5 = {lo_:#x};
    R5 = R5 + R4;
    I5 = R5;
    R5 = DM(I5, 1);
    R6 = DM(BU_SUM);
    R0 = R4 + 1;
    R1 = {hi_ - lo_};
    COMP(R0, R1);
    IF GE R0 = R0 - R0;
    DM(BU_DI) = R0;
    R2 = 0x3b000000;
    LCNTR = 4, DO bu_z1 UNTIL LCE;
        R0 = LSHIFT R4 BY -24;
        R4 = LSHIFT R4 BY 8;
        F0 = FLOAT R0;
        F0 = F0 * F2;
bu_z1:  DM(I4, 1) = R0;
    LCNTR = 4, DO bu_z2 UNTIL LCE;
        R0 = LSHIFT R5 BY -24;
        R5 = LSHIFT R5 BY 8;
        F0 = FLOAT R0;
        F0 = F0 * F2;
bu_z2:  DM(I4, 1) = R0;
    LCNTR = 4, DO bu_z3 UNTIL LCE;
        R0 = LSHIFT R6 BY -24;
        R6 = LSHIFT R6 BY 8;
        F0 = FLOAT R0;
        F0 = F0 * F2;
bu_z3:  DM(I4, 1) = R0;
    R0 = 0;
    DM(I4, 1) = R0;
    DM(I4, 1) = R0;
    JUMP bu_r;
"""
    con = "BU_K: .word " + ", ".join(hex(q) for q in (K1, K2, 1 << 30)) + "\n    .float 0.25, 1.0, 2.0, 2048.0, " + f"{2.0 ** -12:.12f}, {LR}, 2040.0\n    .word {SLOTS}, {table:#x}\n"
    init = [len(words) // 3, at, packed_at, TOP, code, 0, 0, -sum(words) & M32]; sv = [f"R{i}" for i in range(16)] + ["I4", "I5", "I6", "I7", "L4", "L5", "L6", "L7", "MODE1"]
    ctx = lambda c, i, t: f"""                R0 = R{c} + R8;
                R0 = R0 * R3 (SSI);
                R0 = LSHIFT R0 BY -12;
                R0 = R0 * R2 (SSI);
                R0 = LSHIFT R0 BY -20;
                R0 = R0 + R1;
                I{i} = R0;
                R{t} = DM(0, I{i});
"""
    return tight(f"""// Opens the bass kernel (tools/suboct/block/pack.py) and hands every call on to it once it is open.
.section dm {dm:#x}
{con}""" + "".join(f"{n}: .word {v:#x}\n" for n, v in zip(STATE, init)) + f""".section dm {dm + 12 + len(STATE):#x}
BU_SAVE: .space {len(sv)}
BU_BUF:  .space 3
BU_OP:   .space 1
BU_DI:   .space 1
.section pm {pm:#x}
CUSTOM_AMP_ENTRY:
""" + "".join(f"    DM(BU_SAVE + {i}) = {r};\n" for i, r in enumerate(sv)) + f"""    R0 = DM(BU_LEFT);
    R0 = PASS R0;
""" + (dump or f"""    IF NE JUMP bu_a;
    CALL {main:#x};
    JUMP bu_r;
""") + f"""bu_a:
    BIT CLR MODE1 0xE0A000;
    BIT SET MODE1 0x10000;
    NOP;
    R0 = 0;
    L4 = R0;
    L5 = R0;
    L6 = R0;
    L7 = R0;
    I7 = BU_K + 32;
    I4 = I2;                            // silence
    LCNTR = 16, DO bu_q UNTIL LCE;
bu_q:   DM(I4, 1) = R0;
    R0 = DM(BU_LEFT);
    R0 = PASS R0;
    IF LT JUMP bu_x;                    // a wrong sum: silent for good
    R4 = DM(BU_RANGE);
    R5 = DM(BU_CODE);
    R6 = DM(BU_WORD);
    R7 = DM(BU_BITS);
    R3 = DM(BU_K + 1);
        R0 = 0;
        DM(BU_BUF) = R0;
        DM(BU_BUF + 1) = R0;
        DM(BU_BUF + 2) = R0;
        R15 = 5;                        // the byte of the pair: 5..0, then 11..6
bu_g:   R9 = 0;                         // the byte above
        DM(BU_OP) = R9;
bu_b:   R14 = 6;                        // the byte of the instruction
        COMP(R15, R14);
        IF LT R14 = R14 - R14;
        R14 = R15 - R14;
        R0 = DM(BU_K);
        R9 = LSHIFT R9 BY 8;
        R1 = R14 + R3;                  // (R3's low bits do for a tag)
        R9 = R9 + R1;
        R9 = R9 * R0 (SSI);
        R10 = DM(BU_OP);
        R10 = LSHIFT R10 BY 8;
        R1 = R1 + R3;
        R10 = R10 + R1;
        R10 = R10 * R0 (SSI);
        R14 = R14 * R0 (SSI);
        R8 = 1;
        LCNTR = 8, DO bu_e UNTIL LCE;
                R2 = DM(BU_K + 10);
                R1 = DM(BU_K + 11);
{ctx(14, 4, 11)}{ctx(9, 5, 12)}{ctx(10, 6, 13)}                F0 = F11 + F12;
                F0 = F0 + F13;
                F1 = DM(BU_K + 3);
                F0 = F0 * F1;
                F1 = DM(BU_K + 4);
                F0 = CLIP F0 BY F1;
                F1 = ABS F0;
                F2 = DM(BU_K + 5);
                F1 = F2 - F1;
                F0 = F0 * F1;
                F1 = DM(BU_K + 9);
                F0 = F0 * F1;
                F1 = DM(BU_K + 6);
                F0 = F0 + F1;
                R1 = TRUNC F0;
                R2 = LSHIFT R4 BY -12;
                R2 = R2 * R1 (SSI);
                F0 = FLOAT R1;
                F1 = DM(BU_K + 7);
                F0 = F0 * F1;
                R8 = R8 + R8;
                COMP(R5, R2);
                IF LT JUMP bu_1;
                R5 = R5 - R2;
                R4 = R4 - R2;
                F0 = -F0;
                JUMP bu_u;
bu_1:           R4 = PASS R2;
                R8 = R8 + 1;
                F1 = DM(BU_K + 4);
                F0 = F1 - F0;
bu_u:           F1 = DM(BU_K + 8);
                F0 = F0 * F1;
                F11 = F11 + F0;
                DM(0, I4) = R11;
                F12 = F12 + F0;
                DM(0, I5) = R12;
                F13 = F13 + F0;
                DM(0, I6) = R13;
                R2 = DM(BU_K + 2);
bu_n:           COMP(R4, R2);
                IF GE JUMP bu_d;
                R4 = R4 + R4;
                R5 = R5 + R5;
                R7 = R7 - 1;
                IF GE JUMP bu_s;
                I4 = DM(BU_IN);
                R6 = DM(I4, 1);
                R0 = I4;
                DM(BU_IN) = R0;
                R7 = 31;
bu_s:           R0 = LSHIFT R6 BY -31;
                R5 = R5 + R0;
                R6 = R6 + R6;
                JUMP bu_n;
bu_d:           NOP;
                NOP;
bu_e:           NOP;
        R0 = 255;
        R9 = R8 AND R0;
        R14 = 6;
        R0 = R15 - R14;
        IF LT R0 = PASS R15;
        R1 = 5;
        COMP(R0, R1);
        IF NE JUMP bu_o;
        DM(BU_OP) = R9;
bu_o:   R1 = LSHIFT R15 BY -2;          // the byte into its word
        R2 = BU_BUF;
        R2 = R2 + R1;
        I4 = R2;
        R2 = LSHIFT R1 BY 2;
        R2 = R15 - R2;
        R2 = LSHIFT R2 BY 3;
        R2 = LSHIFT R9 BY R2;
        R1 = DM(0, I4);
        R1 = R1 OR R2;
        DM(0, I4) = R1;
        R15 = R15 - 1;
        R0 = PASS R0;
        IF NE JUMP bu_b;
        R14 = 5;
        COMP(R15, R14);
        R15 = 11;
        IF LT JUMP bu_g;                // the first instruction done (R15 was -1): the second
        I4 = DM(BU_OUT);                // three words out
        I5 = BU_BUF;
        R2 = DM(BU_SUM);
        LCNTR = 3, DO bu_w UNTIL LCE;
            R1 = DM(I5, 1);
            R2 = R2 + R1;
bu_w:       DM(I4, 1) = R1;
        DM(BU_SUM) = R2;
        R0 = I4;
        DM(BU_OUT) = R0;
        R1 = DM(BU_LEFT);
        R1 = R1 - 1;
        DM(BU_LEFT) = R1;
    R1 = PASS R1;
    IF NE JUMP bu_x;
    R2 = PASS R2;                       // all open: the sum must come to 0
    IF EQ JUMP bu_x;
    R1 = -1;
    DM(BU_LEFT) = R1;
bu_x:
    DM(BU_RANGE) = R4;
    DM(BU_CODE) = R5;
    DM(BU_WORD) = R6;
    DM(BU_BITS) = R7;
//back
bu_r:
""" + "".join(f"    {r} = DM(BU_SAVE + {i});\n" for i, r in enumerate(sv)) + """    NOP;
    RTS (LR);
""")

def plan(lo, hi):
    """Everything in the normal words [lo, hi) of Block 3 -> [(kind, address, words)], the entry the primitive gets, facts. From the bottom: the kernel as it opens, over it the packed words
    (read before they are written over), the coder's table, the loader."""
    from block3 import nw, pm_at
    words, main, kpm, code = image(lo); words, c0, packed, used = pack(words); packed = packed + [0, 0]; T = SLOTS      # it reads up to two words ahead
    size = lambda *a: sasm.assemble(loader(*a), "opener.asm")
    n = sum(len(s.words) for s in size(0xE0000, 0x8C200, lo, words, c0, 0xE1000, packed, 0xE2000, main)[0] if s.kind == "pm"); pm = pm_at(hi) - n - (n & 1); probe = size(0xE0000, 0x8C200, lo, words, c0, 0xE1000, packed, 0xE2000, main)[0]; dm = nw(pm) - (max(s.addr + len(s.words) for s in probe if s.kind == "dm") - 0xE0000); table = dm - T; at = table - len(packed)
    room = min(at + (31 + used[2 * i + 1]) // 32 - 2 - (lo + 3 * i + 3) for i in range(len(words) // 3))
    if room < 0: raise SystemExit(f"Bassist: Block 3 is {-room} words short beside this build's NAM slots and DSP features (HX_NAM_SLOTS=1 leaves the most)")
    secs, sym = size(dm, pm, lo, words, c0, at, packed, table, main); out = [(s.kind, s.addr, list(s.words)) for s in secs] + [("dm", at, packed), ("dm", table, [0] * T)]
    span = sorted((a if k == "dm" else nw(a), (a if k == "dm" else nw(a)) + (len(w) if k == "dm" else 3 * -(-len(w) // 2))) for k, a, w in out); assert all(p[1] <= q[0] for p, q in zip(span, span[1:])) and span[0][0] >= lo and span[-1][1] <= hi, span
    return out, sym["CUSTOM_AMP_ENTRY"], dict(words=words, lo=lo, kpm=kpm, code=code, main=main, spare=room, packed=len(packed), opener=n, left=sym["BU_LEFT"], used=hi - lo)
def ldr_bytes(secs): return sum(12 + (0 if not any(w) else 4 * len(w) if k == "dm" else 6 * (len(w) + (len(w) & 1))) for k, _, w in secs)
if __name__ == "__main__":
    import ssim, time
    HI = 0xE7E1E; LO = HI - int(sys.argv[1] if len(sys.argv) > 1 else 5800); t = time.time(); secs, entry, f = plan(LO, HI); print("packed", 4 * f["packed"], "bytes, opener", f["opener"], "instructions, boot stream", ldr_bytes(secs) + 40, "bytes, words", f["used"], "spare", f["spare"], "(%.0f s)" % (time.time() - t))
    sim = ssim.Sim(); [sim.__getattribute__(k).__setitem__(a + i, w) for k, a, ws in secs for i, w in enumerate(ws)]; I0 = 0xB3000; keep = [0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x1C]; n = 0; top = 0
    while sim.rd(f["left"]) and n < 3000:
        for r in range(16): sim.setR(r, r * 77777)
        for q, a in ((0x10, I0), (0x11, 0xB8000), (0x12, 0xB8100), (0x13, 0xB4000), (0x14, 5), (0x15, 6), (0x16, 7), (0x34, 9), (0x17, 8)): sim.set(q, a)
        sim.wr(0xB8105, 5); c0 = sim.cycles; sim.call(entry, limit=200000); top = max(top, sim.cycles - c0); n += 1
        assert [sim.R(r) for r in range(16)] == [r * 77777 for r in range(16)] and [sim.get(q) for q in (0x14, 0x15, 0x16, 0x34, 0x17)] == [5, 6, 7, 9, 8] and sim.rd(0xB8105) == 0 and not sim.loops
        if sim.rd(f["left"]) == 0xFFFFFFFF: break
    print("calls", n, "= %.0f ms," % (n / 3), "instructions a call at most", top, "sum", hex(sim.rd(f["left"])), "all words right:", all(sim.rd(LO + i) == w for i, w in enumerate(f["words"])))
