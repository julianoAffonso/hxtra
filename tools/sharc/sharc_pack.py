"""sharc_pack.py - a SHARC kernel packed for the boot stream, and the routine that opens it on the DSP. Entry 2, the boot stream, has a
512 KiB partition (patch_amp.inject_sharc_ldr_blocks), and the Bassist block's kernel (src/sharc/bassist.asm) is 12 KB of it
unpacked: packed, with the opener, about 7 KB.

The coder is a bit-by-bit arithmetic coder: each bit's chance is guessed from three hashed contexts (which byte of the
instruction and the bits before; the byte above; the opcode). The words packed are the ones the boot loader would write (data,
then two 48-bit instructions in three words), so opening is plain 32-bit stores. The opener stands in front of the kernel as the
primitive's process function: each call opens two instructions, about what a call of the open kernel costs, its output silent meanwhile (about 0.4 s after the
first call),
and once all are open it hands every call to the kernel. A wrong sum of the opened words leaves it silent for good. The coder uses
only integers and single-precision add and multiply, so Python and the DSP agree to the bit.

The opener keeps its state in its own data, so it serves one kernel, and every instance of the block shares both."""
import re

import numpy as np

import sasm
import tosharc
from block3 import nw, pm_at

SLOTS, LR = 1700, 0.3                   # the coder's table (words, of Block 3: a smaller one packs a little worse) and its rate
K1, K2 = 0x6318A84F, 0xB43B3B87         # the contexts' hashes: of some 170,000 pairs tried, the one that packs the Bassist smallest
M32 = 0xFFFFFFFF
TOP = (1 << 31) - 1                     # the coder's first range
STATE = 'BU_LEFT BU_OUT BU_IN BU_RANGE BU_CODE BU_WORD BU_BITS BU_SUM'.split()      # the opener's words that change


def image(source, dm):
    """The kernel source (BS_DM_BASE and BS_PM_BASE its addresses) assembled with its data at normal word dm -> (the words it
    opens to, its entry's 48-bit address, its code's address, its instructions). The code starts at an even instruction, three
    words to two."""
    def assembled(d, p):
        return sasm.assemble(source.replace('BS_DM_BASE', hex(d)).replace('BS_PM_BASE', hex(p)), 'kernel.asm')

    secs, _ = assembled(dm, pm_at(dm + 1200))
    n = sum(len(s.words) for s in secs if s.kind == 'dm')
    pm = pm_at(dm + n + 5)
    while nw(pm - 2) >= dm + n:
        pm -= 2
    secs, sym = assembled(dm, pm)
    data = [int(w) & M32 for s in secs if s.kind == 'dm' for w in s.words]
    code = [w for s in secs if s.kind == 'pm' for w in s.words]
    code += [0] * (len(code) & 1)
    raw = b''.join(w.to_bytes(6, 'little') for w in code)
    words = data + [0] * (nw(pm) - dm - len(data)) + list(np.frombuffer(raw, '<u4'))
    return [int(w) for w in words], sym['CUSTOM_AMP_ENTRY'], pm, code


def pack(words, size=SLOTS):
    """words -> (words padded to whole instructions, the coder's first code word, the packed words after it, the bits read
    by the end of each instruction). The guesses are computed in single precision step by step, as the opener computes them."""
    f = np.float32
    words = list(words) + [0] * (-len(words) % 3)
    bytes_ = np.array(words, '<u4').tobytes()
    table = [f(0)] * size
    rng, low, shifts = TOP, 0, 0
    rate, scale = f(LR), f(2 ** -12)
    used = []
    for g in range(0, len(bytes_), 6):                                  # an instruction: six bytes, the top one first
        above = opcode = 0
        for byte in range(5, -1, -1):
            v = bytes_[g + byte]
            contexts = [(c * K1) & M32 for c in (byte, byte + K2 + (above << 8), byte + 2 * K2 + (opcode << 8))]
            node = 1
            for bit_no in range(7, -1, -1):
                bit = v >> bit_no & 1
                slots = [(((c + node) * K2 & M32) >> 12) * size >> 20 for c in contexts]
                t = [table[i] for i in slots]
                x = f(f(f(t[0] + t[1]) + t[2]) * f(0.25))
                x = min(max(x, f(-1)), f(1))
                p = int(f(f(f(x * f(f(2) - abs(x))) * f(2040)) + f(2048)))     # the chance of a 1, in 4096ths
                bound = (rng >> 12) * p
                chance = f(f(p) * scale)
                if bit:
                    rng = bound
                    error = f(f(1) - chance)
                else:
                    low += bound
                    rng -= bound
                    error = f(-chance)
                error = f(error * rate)
                for i, q in zip(slots, t):
                    table[i] = f(q + error)
                while rng < 1 << 30:
                    rng *= 2
                    low *= 2
                    shifts += 1
                node = node * 2 + bit
            above = v
            if byte == 5:
                opcode = v
        used.append(shifts)
    z = next(z for z in range(31, -1, -1) if ((low + (1 << z) - 1) >> z << z) < low + rng)     # the shortest end
    low = (low + (1 << z) - 1) >> z << z
    code = low >> shifts
    rest = low & ((1 << shifts) - 1)
    n = shifts + -shifts % 32
    rest <<= -shifts % 32
    out = [rest >> (n - 32 * (i + 1)) & M32 for i in range(n // 32)]
    while out and out[-1] == 0:
        out.pop()
    return words, code, out, used


def tight(text):
    """The opener's text with its straight runs scheduled as tosharc.py schedules the kernel's: a move beside a computation. The
    opener's own words are read through I7."""
    names, at = {}, 0                                                   # its data's words by name
    for line in text.split('\n'):
        m = re.match(r'(?:(BU_\w+):)?\s*\.(word|space|float) ([^/]*)', line)
        if m:
            if m.group(1):
                names[m.group(1)] = at
            at += int(m.group(3)) if m.group(2) == 'space' else m.group(3).count(',') + 1
    head, body = text.split('    I7 = BU_K + 32;\n')
    body, tail = body.split('//back\n')
    out, seg = [], []
    sched = tosharc.Fn.__new__(tosharc.Fn)
    sched.lines = out

    def near(m):
        e = names[m.group(1)] + int((m.group(2) or '0').replace('+', '').strip() or 0) - 32
        return f'DM({e}, I7)' if -32 <= e < 32 else m.group(0)

    def shut(label=None):
        sched.sched(seg, label)
        seg.clear()

    def regs(q):
        return {int(z) for z in re.findall(r'\b[RF](\d+)\b', q)} | set(re.findall(r'\bI\d+\b', q))

    def op(kind, t, use, df, fl, mem=None, wr=False):
        return dict(s=kind, t=t, use=use, df=df, mem=mem, wr=wr, fl=fl)

    for line in body.split('\n'):
        line = line.split('//')[0].rstrip()
        m = re.match(r'(\w+):\s*(.*)', line)
        label = m.group(1) if m else None
        t = (m.group(2) if m else line).strip().rstrip(';')
        ends = label is not None and f'DO {label} UNTIL' in body           # a loop's last line
        if label and not ends:
            shut()
            out.append(label + ':')
        if not t:
            continue
        if t.startswith('IF') and seg and seg[-1]['fl'] == 1:           # the computation just before a condition is the one it reads
            seg[-1]['fl'] = 2
        if re.search(r'JUMP|LCNTR|CALL', t):
            shut()
            out.append(f'    {t};')
            continue
        t = re.sub(r'DM\((BU_\w+)( \+ \d+)?\)', near, t)
        left, _, right = t.partition(' = ')
        mem = 'DM(' in t
        post = set(re.findall(r'DM\((I\d), 1\)', t))
        if t == 'NOP':
            if not ends:
                seg.append(op('X', t, set(), set(), 0))
            elif seg:
                shut(label)
            else:
                out.append(f'{label}:  NOP;')
            continue
        if t.startswith('COMP'):
            o = op('C', t, regs(t), set(), 2)
        elif t.startswith('IF'):
            o = op('X', t, regs(t), regs(t.split(' = ')[0]), 3)
        elif mem and left.startswith('DM'):
            o = op('M', t, regs(t), post, 0, {1}, True)
        elif mem:
            o = op('M', t, regs(right), regs(left) | post, 0, {1})
        elif re.fullmatch(r'[IR]\d+ = [IR]\d+', t):
            o = op('M', t, regs(right), regs(left), 0)
        elif re.fullmatch(r'-?\w+( \+ \d+)?', right) and not regs(right):
            o = op('X', t, set(), regs(left), 0)
        elif 'LSHIFT' in t:
            o = op('X' if 'BY R' not in t else 'C', t, regs(right), regs(left), 0)
        else:
            o = op('C', t, regs(right), regs(left), 0 if '*' in t else 1)
        if mem and re.search(r'DM\(BU_', t):
            o['s'] = 'X'
        seg.append(o)
        if ends:
            shut(label)
    shut()
    return head + '    I7 = BU_K + 32;\n' + '\n'.join(out) + '\n' + tail


def opener(dm, pm, at, words, code, packed_at, packed, table, main, size=SLOTS):
    """The opener's assembly, its data at dm and its code at pm. at: where the kernel opens (words: what it opens to), from the
    packed words at packed_at after the first one, code, with the coder's table at table; main: the kernel's entry."""
    con = "BU_K: .word " + ", ".join(hex(q) for q in (K1, K2, 1 << 30)) + "\n    .float 0.25, 1.0, 2.0, 2048.0, " + f"{2.0 ** -12:.12f}, {LR}, 2040.0\n    .word {size}, {table:#x}\n"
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
    return tight(f"""// Opens the bass kernel (tools/sharc/sharc_pack.py) and hands every call on to it once it is open.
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
    IF NE JUMP bu_a;
    CALL {main:#x};
    JUMP bu_r;
bu_a:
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

def plan(source, lo, hi, size=SLOTS):
    """Everything the kernel source takes, in the normal words [lo, hi) of Block 3 -> (sections [(kind, address, words)], the
    entry the primitive gets, facts). From the bottom: the kernel as it opens, over it the packed words (read before they are
    written over), the coder's table, the opener at the top. Fails when [lo, hi) is too small."""
    words, main, code_at, code = image(source, lo)
    words, first, packed, used = pack(words, size)
    packed = packed + [0, 0]                                            # the opener reads up to two words ahead

    def assembled(*args):
        return sasm.assemble(opener(*args), 'opener.asm')

    probe = assembled(0xE0000, 0x8C200, lo, words, first, 0xE1000, packed, 0xE2000, main, size)[0]
    n = sum(len(s.words) for s in probe if s.kind == 'pm')
    pm = pm_at(hi) - n - (n & 1)
    dm = nw(pm) - (max(s.addr + len(s.words) for s in probe if s.kind == 'dm') - 0xE0000)
    table = dm - size
    at = table - len(packed)
    # the words the coder has read past what it has opened, at its worst
    spare = min(at + (31 + used[2 * i + 1]) // 32 - 2 - (lo + 3 * i + 3) for i in range(len(words) // 3))
    if spare < 0 or at < lo:
        raise SystemExit(f'sharc_pack: {hi - lo} words of Block 3 at {lo:#x} are {max(-spare, lo - at)} words short of the packed '
                         'kernel beside this build\'s NAM slots and DSP features (HX_NAM_SLOTS=1 leaves the most)')
    secs, sym = assembled(dm, pm, lo, words, first, at, packed, table, main, size)
    out = [(s.kind, s.addr, list(s.words)) for s in secs] + [('dm', at, packed), ('dm', table, [0] * size)]
    spans = sorted((a, a + len(w)) if k == 'dm' else (nw(a), nw(a) + 3 * -(-len(w) // 2)) for k, a, w in out)
    assert all(p[1] <= q[0] for p, q in zip(spans, spans[1:])) and spans[0][0] >= lo and spans[-1][1] <= hi, spans
    facts = dict(words=words, lo=lo, main=main, code_at=code_at, code=code, spare=spare, packed=len(packed), opener=n,
                 left=sym['BU_LEFT'])
    return out, sym['CUSTOM_AMP_ENTRY'], facts
