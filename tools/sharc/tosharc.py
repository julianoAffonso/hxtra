"""A small compiler from a restricted Python to the SHARC assembly of sasm.py, for size: values stay in registers while they are of use, stores nobody reads go away,
and an operation shares its instruction with a memory move whenever it can. tools/bassist/kernel.py writes the Bassist's kernel with it.

Kernel code uses: float and int variables (all words of the instance), constant tables, arrays indexed by a constant, the loop's k (or k + constant) or an int expression,
+ - * /, comparisons, and/or/not, x if c else y, min max abs, log2 exp2 sqrt flt, `for k in range(N)`, while, if, calls of its own subroutines (no arguments).
Pointers: I0 the instance (words 0..31), I1 I2 I3 its words 32.., 96.., 160..; I8 I9 the constants' pool; I4 = a pointer + k, I5 = k, I10 the tables + k, I6 any other index, I11 the subroutines'.
R0-R3 belong to LOG2 EXP2 SQRT DIV (argument F0, F1; result F0); everything else is the function's own."""
import ast, struct, textwrap
CC = {ast.Lt: ("LT", "GE"), ast.LtE: ("LE", "GT"), ast.Gt: ("GT", "LE"), ast.GtE: ("GE", "LT"), ast.Eq: ("EQ", "NE"), ast.NotEq: ("NE", "EQ")}
MATH = ("LOG2", "EXP2", "SQRT", "DIV"); BASES = [("I0", 0), ("I1", 64), ("I2", 128), ("I3", 192)]
bits = lambda v: struct.unpack("<I", struct.pack("<f", v))[0] if isinstance(v, float) else v & 0xFFFFFFFF
class Full(Exception): pass
class Op:
    __slots__ = "op d a t loc x".split()
    def __init__(s, op, d=None, a=(), t="", loc=None, x=None): s.op, s.d, s.a, s.t, s.loc, s.x = op, d, list(a), t, loc, x
class Pool:
    def __init__(s): s.v = []
    def at(s, b):
        if b not in s.v:
            if len(s.v) == 128: return f"{b:#x}"
            s.v.append(b)
        i = s.v.index(b); return f"PM({i - 32}, I8)" if i < 64 else f"PM({i - 96}, I9)"
class Fn:
    """one function: its text -> self.lines"""
    def __init__(s, g, name, text, keep=60):
        s.g, s.name, s.keep, s.ops, s.val, s.last, s.nv, s.pend, s.live, s.k, s.i6 = g, name, keep, [], {}, {}, 0, {}, True, None, None
        [s.st(q) for q in ast.parse(textwrap.dedent(text)).body]
    # ---- front: operations on numbered values
    def emit(s, *a, **k): o = Op(*a, **k); s.ops.append(o); [s.last.__setitem__(v, len(s.ops)) for v in o.a + ([o.d] if o.d is not None else [])]; return o.d
    def nw(s): s.nv += 1; return s.nv
    def have(s, key):
        v = s.val.get(key)
        return v if v is not None and len(s.ops) - s.last[v] <= s.keep else None
    def lab(s): s.g.n += 1; return f"_b{s.g.n}"
    def const(s, v):
        b = bits(v); q = s.have(("c", b))
        if q is None: q = s.val["c", b] = s.emit("con", s.nw(), loc=b)
        return q, ("F" if isinstance(v, float) else "R"), False
    def alu(s, t, a, kind, mul=False):
        key = ("e", t, *a); q = s.have(key)
        if q is not None: return q, kind, False
        q = s.val[key] = s.emit("mul" if mul else "alu", s.nw(), a, t); return q, kind, True
    def flush(s): s.val.clear(); s.i6 = None
    def go(s, l):
        p = s.pend.get(l); s.pend[l] = dict(s.val) if p is None else {k: v for k, v in p.items() if s.val.get(k) == v}
    def put(s, l):
        p = s.pend.pop(l, None); s.i6 = None
        if p is not None: s.val = {k: v for k, v in s.val.items() if p.get(k) == v} if s.live else p
        s.live = True; s.emit("lab", t=l)
    def jmp(s, l): s.go(l); s.emit("jmp", t=l); s.live = False
    def loc(s, n):
        """-> kind, place: ('m', word), ('k', word), ('ix', array word, length), ('t', table word) with k, ('tx', table word)"""
        nm = n.id if isinstance(n, ast.Name) else n.value.id; assert nm in s.g.sym, nm; kind, sp, off, l = s.g.sym[nm]
        if isinstance(n, ast.Name): return kind, ("m", off)
        i = n.slice; i = i.value if type(i).__name__ == "Index" else i; add = 0
        if isinstance(i, ast.Constant): assert i.value < l and sp == "i"; return kind, ("m", off + i.value)
        if isinstance(i, ast.BinOp) and isinstance(i.right, ast.Constant):
            c = i.right.value * (1 if isinstance(i.op, ast.Add) else -1)
            if isinstance(i.left, ast.Name) and i.left.id == "k": return kind, ("k" if sp == "i" else "t", off + c, off, l)
            i, add = i.left, c
        if isinstance(i, ast.Name) and i.id == "k": return kind, ("k" if sp == "i" else "t", off, off, l)
        r = s.x(i)[0]
        src = "I0" if sp == "i" else s.g.tables                       # the real address in I6: a table's base left in the instruction and a bare index in I6 reads nothing on the chip (seen 2026-12-24)
        b = s.have((src,))
        if b is None: b = s.val[src,] = s.emit("ureg", s.nw(), t=src)
        r = s.alu("R{d} = R{0} + R{1}", (r, b), "R")[0]
        if s.i6 != r: s.emit("i6", a=[r]); s.i6 = r
        return kind, ("ix" if sp == "i" else "tx", off + add, off, l)
    def kill(s, p):
        lo, n = (p[1], 1) if p[0] == "m" else (p[2], p[3])
        for q in [q for q in s.val if q[0] == "m" and lo <= q[1] < lo + n or q[0] == "k" and q[2] < lo + n and lo < q[2] + q[3]]: del s.val[q]
    def x(s, n):
        """expression -> value, kind, whether nothing else holds it"""
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub) and isinstance(n.operand, ast.Constant): n = ast.Constant(-n.operand.value)
        if isinstance(n, ast.Name) and n.id in s.g.consts: n = ast.Constant(s.g.consts[n.id])
        if isinstance(n, ast.Constant): return s.const(n.value)
        if isinstance(n, ast.Name) and n.id == "k":
            v = s.have(("kx",))
            if v is None: v = s.val["kx",] = s.emit("ureg", s.nw(), t="I5"); s.k["int"] = True
            return v, "R", False
        if isinstance(n, (ast.Name, ast.Subscript)):
            t, p = s.loc(n); v = s.have(p) if p[0] in "mkt" else None
            if v is None:
                v = s.emit("ld", s.nw(), loc=p)
                if p[0] in "mkt": s.val[p] = v
            return v, t, False
        if isinstance(n, ast.UnaryOp): a, t, _ = s.x(n.operand); return s.alu(f"{t}{{d}} = -{t}{{0}}", (a,), t)
        if isinstance(n, ast.BinOp):
            if isinstance(n.op, ast.Div): return s.math("DIV", [n.left, n.right])
            o = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}[type(n.op)]
            if isinstance(n.right, ast.Constant) and n.right.value == 1 and isinstance(n.right.value, int) and o != "*": a, t, _ = s.x(n.left); return s.alu(f"R{{d}} = R{{0}} {o} 1", (a,), t)
            a, t, _ = s.x(n.left); b, u, _ = s.x(n.right); assert t == u, ast.dump(n)
            if o in "+*" and b < a: a, b = b, a
            return s.alu(f"{t}{{d}} = {t}{{0}} {o} {t}{{1}}" + (" (SSI)" if o == "*" and t == "R" else ""), (a, b), t, o == "*")
        if isinstance(n, ast.IfExp):
            b, u, f1 = s.x(n.orelse); a, t, f0 = s.x(n.body); assert t == u, ast.dump(n); one = isinstance(n.test, ast.Compare)
            swap = one and f0 and not f1
            if swap: a, b = b, a
            elif not f1: b = s.emit("copy", s.nw(), [b])
            for q in [q for q in s.val if s.val[q] == b]: del s.val[q]
            assert one or isinstance(n.test, ast.BoolOp) and isinstance(n.test.op, ast.Or)
            for c in [n.test] if one else n.test.values: s.emit("cmov", b, [a, b], s.cmp(c)[swap])
            return b, t, True
        if isinstance(n, ast.Call):
            f = n.func.id
            if f in ("max", "min"): a, t, _ = s.x(n.args[0]); b, u, _ = s.x(n.args[1]); assert t == u, ast.dump(n); return s.alu(f"{t}{{d}} = {f.upper()}({t}{{0}}, {t}{{1}})", (a, b), t)
            if f == "fix": a, t, _ = s.x(n.args[0]); return s.alu("R{d} = FIX F{0}", (a,), "R")
            if f in ("abs", "flt"): a, t, _ = s.x(n.args[0]); return s.alu({"abs": f"{t}{{d}} = ABS {t}{{0}}", "flt": "F{d} = FLOAT R{0}"}[f], (a,), "F" if f == "flt" else t)
            return s.math({"log2": "LOG2", "exp2": "EXP2", "sqrt": "SQRT"}[f], n.args)
        raise SyntaxError(ast.dump(n))
    def math(s, name, args):
        q = [s.x(a) for a in args]; assert all(t == "F" for _, t, _ in q), name
        key = ("e", name, *[a for a, _, _ in q]); v = s.have(key)
        if v is not None: return v, "F", False
        s.emit("call", s.nw(), [a for a, _, _ in q], name); v = s.val[key] = s.ops[-1].d; return v, "F", True
    def cmp(s, n):
        a, t, _ = s.x(n.left); r = n.comparators[0]; cc = CC[type(n.ops[0])]
        if isinstance(r, ast.Constant) and r.value == 0: s.emit("cmp", a=[a], t=f"{t}{{0}} = PASS {t}{{0}}"); return cc
        b, u, _ = s.x(r); assert t == u, ast.dump(n); s.emit("cmp", a=[a, b], t=f"COMP({t}{{0}}, {t}{{1}})"); return cc
    def c(s, n, yes, no):
        if isinstance(n, ast.BoolOp):
            both = isinstance(n.op, ast.And)
            if both and no: [s.c(v, None, no) for v in n.values]; return
            if not both and yes: [s.c(v, yes, None) for v in n.values]; return
            l = s.lab(); [s.c(v, None, l) if both else s.c(v, l, None) for v in n.values[:-1]]; s.c(n.values[-1], yes, no); s.put(l); return
        cc = s.cmp(n); l = yes or no; s.go(l); s.emit("br", t=l, x=cc[0] if yes else cc[1])
    def st(s, n):
        if isinstance(n, ast.Assign):
            r, t, _ = s.x(n.value)
            for q in n.targets:
                k, p = s.loc(q); assert k == t, ast.dump(q); s.kill(p); s.emit("st", a=[r], loc=p)
                if p[0] in "mk": s.val[p] = r
        elif isinstance(n, ast.If):
            l1 = s.lab(); s.c(n.test, None, l1); [s.st(q) for q in n.body]
            if n.orelse: l2 = s.lab(); s.jmp(l2); s.put(l1); [s.st(q) for q in n.orelse]; s.put(l2)
            else: s.put(l1)
        elif isinstance(n, ast.While):
            l1, l2 = s.lab(), s.lab(); s.flush(); s.emit("lab", t=l1); s.c(n.test, None, l2); [s.st(q) for q in n.body]; s.emit("jmp", t=l1); s.live = False; s.put(l2)
        elif isinstance(n, ast.For):
            assert s.k is None; s.flush(); s.k = dict(n=n.iter.args[0].value, lab=s.lab(), int=False); k = s.k; s.emit("loop", x=k); [s.st(q) for q in n.body]; s.emit("end", x=k); s.k = s.i6 = None
            s.val = {q: v for q, v in s.val.items() if q[0] in "mc" or q[0] == "i0"}
        elif isinstance(n, ast.Expr) and isinstance(n.value, ast.Call): s.flush(); s.emit("sub", t=n.value.func.id)
        elif isinstance(n, ast.Expr): s.emit("note", t=str(n.value.value))
        else: raise SyntaxError(ast.dump(n))
    # ---- middle: stores nobody reads, values nobody uses
    def words(s, p): return {p[1]} if p[0] == "m" else set(range(p[2], p[2] + p[3])) if p[0] in ("k", "ix") else set()
    def reads(s): return set().union(*[s.words(o.loc) for o in s.ops if o.op == "ld"], *[s.g.reads.get(o.t, set()) for o in s.ops if o.op == "sub"])
    def exposed(s): s.dead(set(), drop=False); return s.entry
    def dead(s, out, drop=True):
        """backwards, to a fixed point; out: the words read after the function"""
        at = {o.t: i for i, o in enumerate(s.ops) if o.op == "lab"}; L = [set() for _ in s.ops] + [set(out)]; ch = True
        while ch:
            ch = False
            for i in range(len(s.ops) - 1, -1, -1):
                o = s.ops[i]; n = L[i + 1]
                if o.op == "jmp": n = L[at[o.t]]
                elif o.op == "br": n = n | L[at[o.t]]
                elif o.op == "ld": n = n | s.words(o.loc)
                elif o.op == "sub": n = n | s.g.reads.get(o.t, set())
                elif o.op == "st" and o.loc[0] == "m": n = n - {o.loc[1]}
                elif o.op == "end": j = next(j for j, q in enumerate(s.ops) if q.op == "loop" and q.x is o.x); n = n | L[j + 1]
                if n != L[i]: L[i] = set(n); ch = True
        s.entry = L[0]
        if not drop: return
        ops = [o for i, o in enumerate(s.ops) if not (o.op == "st" and not s.words(o.loc) & L[i + 1])]
        while True:
            used = {v for o in ops for v in o.a if not (o.op == "cmov" and v == o.d)}; q = [o for o in ops if not (o.op in ("con", "ld", "alu", "mul", "ureg", "copy", "cmov") and o.d not in used)]
            if len(q) == len(ops): break
            ops = q
        s.ops = ops
    # ---- back: registers, then instructions
    def regs(s):
        S, E, hint = {}, {}, {}; hard = []
        for i, o in enumerate(s.ops):
            for v in o.a: E[v] = 2 * i
            if o.d is not None: S.setdefault(o.d, 2 * i + 1); E[o.d] = max(E.get(o.d, 0), 2 * i + 1)
            if o.op == "call": hard.append(2 * i); [hint.setdefault(v, k) for k, v in enumerate(o.a)]; hint.setdefault(o.d, 0)
            if o.op == "sub": assert not [v for v in S if S[v] < 2 * i and any(v in q.a for q in s.ops[i:])]
        for o in s.ops:
            if o.op == "copy": hint.setdefault(o.d, ("v", o.a[0]))
        R, busy = {}, {r: [] for r in range(16)}
        for v in sorted(S, key=lambda v: S[v]):
            a, b = S[v], E[v]; ok = [r for r in range(16) if all(b < p or a > q for p, q in busy[r]) and not (r < 4 and any(a < h < b for h in hard)) and not (r < 2 and any(a < h == b and hint.get(v) != r for h in hard))]
            if not ok: raise Full()
            h = hint.get(v); h = R.get(h[1]) if isinstance(h, tuple) else h; free4 = [r for r in ok if r > 3]; R[v] = h if h in ok else (free4 or ok)[0]; busy[R[v]].append((a, b))
        return R
    def where(s, p, k):
        """place -> operand, whether it can share an instruction, the pointer read"""
        g = s.g
        if p[0] == "m":
            for r, b in BASES:
                if -32 <= p[1] - b < 32: return f"DM({p[1] - b}, {r})", True, None
            return f"DM({p[1]}, I0)", False, None
        if p[0] == "k": o = p[1] - k["base"][1]; return f"DM({o}, I4)", -32 <= o < 32, "I4"
        if p[0] == "t": o = p[1] - k["tab"]; return f"PM({o}, I10)", -32 <= o < 32, "I10"
        return (f"DM({p[1]}, I6)" if p[0] == "ix" else f"DM({p[1]}, I6)"), False, "I6"
    def build(s):
        R = s.regs(); s.lines = []; seg = []; k = None; put = s.lines.append; f = lambda o: o.t.format(*[R[v] for v in o.a], d=R[o.d] if o.d is not None else "")
        def shut(tail=None): s.sched(seg, tail); seg.clear()
        for i, o in enumerate(s.ops):
            r = [R[v] for v in o.a]; d = R[o.d] if o.d is not None else None; M = lambda t, use, df, mem=None, wr=False, pair=True: seg.append(dict(s="M" if pair else "X", t=t, use=set(use), df=set(df), mem=mem, wr=wr, fl=0))
            if o.op == "con": t = s.g.pool.at(o.loc); M(f"R{d} = {t}", (), (d,), pair=t[0] == "P")
            elif o.op == "ureg": M(f"R{d} = {o.t}", (o.t,), (d,), pair=o.t[0] == "I")
            elif o.op == "i6": M(f"I6 = R{r[0]}", r, ("I6",))
            elif o.op in ("ld", "st"):
                t, pair, ptr = s.where(o.loc, k); w = s.words(o.loc); M(f"R{d} = {t}" if o.op == "ld" else f"{t} = R{r[0]}", ([ptr] if ptr else []) + r, () if d is None else (d,), w, o.op == "st", pair)
            elif o.op in ("alu", "mul"): seg.append(dict(s="C", t=f(o), use=set(r), df={d}, mem=None, wr=False, fl=1 if o.op == "alu" else 0))
            elif o.op == "copy":
                if d != r[0]: seg.append(dict(s="C", t=f"R{d} = PASS R{r[0]}", use=set(r), df={d}, mem=None, wr=False, fl=1))
            elif o.op == "cmp": seg.append(dict(s="C", t=f(o), use=set(r), df=set(), mem=None, wr=False, fl=2))
            elif o.op == "cmov": seg.append(dict(s="X", t=f"IF {o.t} R{d} = PASS R{r[0]}", use={r[0], d}, df={d}, mem=None, wr=False, fl=3))
            elif o.op == "call":
                if len(r) == 2 and r[1] == 0: assert r[0] != 1, "swap"; order = (1, 0)
                else: order = range(len(r))
                for j in order:
                    if r[j] != j: seg.append(dict(s="C", t=f"R{j} = PASS R{r[j]}", use={r[j]}, df={j}, mem=None, wr=False, fl=1))
                shut(); put(f"    CALL {o.t};")
                if d: seg.append(dict(s="C", t=f"R{d} = PASS R0", use={0}, df={d}, mem=None, wr=False, fl=1))
            elif o.op == "loop":
                shut(); k = o.x; j = next(j for j, q in enumerate(s.ops) if q.op == "end" and q.x is k); b = [q.loc for q in s.ops[i:j] if q.loc is not None and q.op != "con"]; ks = [p[1] for p in b if p[0] == "k"]; ts = [p[1] for p in b if p[0] == "t"]
                k["base"] = max(BASES + [(None, p + 32) for p in sorted(set(ks))], key=lambda q: sum(-32 <= p - q[1] < 32 for p in ks))
                if ks and k["base"][0]: put(f"    I4 = {k['base'][0]};")
                elif ks: put("    I4 = I0;"); put(f"    MODIFY(I4, {k['base'][1]});")
                if k["int"]: put("    I5 = 0;")
                if ts: k["tab"] = min(ts) + 32; put(f"    I10 = {s.g.tables} + {k['tab']};")
                k["ptr"] = (["I4"] if ks else []) + (["I10"] if ts else []) + (["I5"] if k["int"] else []); put(f"    LCNTR = {k['n']}, DO {k['lab']} UNTIL LCE;")
            elif o.op == "end":
                for p in k["ptr"]: M(f"MODIFY({p}, {'M12' if p == 'I10' else 'M4'})", (p,), (p,))
                shut(k["lab"]); k = None
            elif o.op == "lab": shut(); put(o.t + ":")
            elif o.op == "jmp": shut(); put(f"    JUMP {o.t};")
            elif o.op == "br": shut(); put(f"    IF {o.x} JUMP {o.t};")
            elif o.op == "sub": shut(); put(f"    CALL {o.t};")
            elif o.op == "note": shut(); put("// " + o.t)
        shut(); s.peep(); return s
    def sched(s, q, tail):
        """one straight run: each cycle takes the operation with the longest way to go, and beside it a move (or the reverse)"""
        n = len(q); D = [dict() for _ in q]                         # D[j][i] = cycles j starts after i at the least
        for j in range(n):
            for i in range(j):
                a, b = q[i], q[j]; l = -1
                if a["df"] & b["use"] or a["df"] & b["df"]: l = 1
                elif a["use"] & b["df"]: l = 0
                if a["mem"] and b["mem"] and (a["wr"] or b["wr"]) and a["mem"] & b["mem"]: l = max(l, 1 if a["wr"] else 0)
                if a["fl"] and b["fl"] and (a["fl"] >= 2 or b["fl"] >= 2): l = max(l, 1)
                if l >= 0: D[j][i] = l
        h = [1] * n
        for j in range(n - 1, -1, -1):
            for i, l in D[j].items(): h[i] = max(h[i], h[j] + l)
        at = {}; cyc = 0; out = []
        while len(at) < n:
            rdy = lambda extra: [j for j in range(n) if j not in at and j not in extra and all(i in at and at[i] + l <= cyc or i in extra and l == 0 for i, l in D[j].items())]
            c = sorted(rdy(()), key=lambda j: (-h[j], j)); now = []
            if c:
                now = [c[0]]
                if q[c[0]]["s"] != "X":
                    for j in sorted(rdy(now), key=lambda j: (-h[j], j)):
                        if {q[j]["s"], q[c[0]]["s"]} == {"C", "M"} and not q[j]["df"] & q[c[0]]["df"]: now.append(j); break
                now.sort(key=lambda j: q[j]["s"]); out.append(", ".join(q[j]["t"] for j in now)); [at.__setitem__(j, cyc) for j in now]
            cyc += 1
        if tail is not None:                                         # no branch, call or label's jump in a loop's last three
            while len(out) < 3 and s.lines and not s.lines[-1].strip().startswith("LCNTR"): out.insert(0, "NOP")
        s.lines += [f"    {t};" for t in out[:-1]] + ([f"{tail}:  {out[-1]};"] if tail is not None else [f"    {t};" for t in out[-1:]])
    def peep(s):
        """a jump over one or two plain instructions -> the instructions on the condition"""
        import re
        L = s.lines; inv = {a: b for p in CC.values() for a, b in (p, p[::-1])}; i = 0; cnt = lambda l: sum(l in q for q in L)
        while i < len(L):
            m = re.match(r"    IF (\w+) JUMP (_b\d+);", L[i])
            if m and i + 2 < len(L) and L[i + 2] == m.group(2) + ":" and re.search(r"[(]-?\d+, I\d+[)]|PASS|[+*-]", L[i + 1]) and "JUMP" not in L[i + 1] and "CALL" not in L[i + 1] and "IF" not in L[i + 1] and "I6" not in L[i + 1] and "MODIFY" not in L[i + 1]:
                off = re.findall(r"M\((-?\d+), I\d+\)", L[i + 1])
                if all(-32 <= int(v) < 32 for v in off): L[i] = f"    IF {inv[m.group(1)]} " + L[i + 1].strip(); del L[i + 1]
            i += 1
        for l in [q[:-1] for q in L if re.match(r"_b\d+:$", q)]:
            if sum(bool(re.search(r"\b" + l + r"\b", q)) for q in L) == 1: L.remove(l + ":")
class Gen:
    def __init__(s, tables="BS_CON"): s.sym, s.n, s.consts, s.pool, s.reads, s.tables = {}, 0, {}, Pool(), {}, tables
    def names(s, off, kind, names, sp):
        for q in names.split():
            n, _, l = q.partition(":"); l = int(l or 1); assert n not in s.sym, n; s.sym[n] = (kind, sp, off, l); off += l
        return off
    def inst(s, off, kind, names): return s.names(off, kind, names, "i")
    def table(s, off, kind, names): return s.names(off, kind, names, "t")
    def program(s, fns, temps, out):
        """{name: text} -> {name: lines}. temps: words that mean nothing from one step to the next; out: {name: words its caller reads after it, temps or not}"""
        allr = {n: Fn(s, n, t, -1).reads() for n, t in fns.items()}
        for _ in range(3):                                          # who reads what, through the calls
            for n, t in fns.items(): s.reads[n] = Fn(s, n, t, -1).exposed()
        allw = set(range(0, 907)); res = {}
        for n, t in fns.items():
            others = set().union(*[allr[m] for m in fns if m != n], set()) if n != "step" else set(); best = None; after = (allw - temps) | (out[n] if n in out else others & temps | out.get("*", set()))
            pool = list(s.pool.v)
            for keep in (8, 12, 16, 20, 25, 30, 40, 60, 100):
                try: s.pool.v = list(pool); f = Fn(s, n, t, keep); f.dead(after); f.build(); size = sum(q.count(";") for q in f.lines if not q.startswith("//")) + 0.67 * (len(s.pool.v) - len(pool))
                except (Full, AssertionError) as e:
                    if isinstance(e, AssertionError) and str(e) != "swap": raise
                    continue
                if best is None or size < best[0]: best = size, f.lines, list(s.pool.v), keep
            assert best, "no registers for " + n; res[n] = best[1]; s.pool.v = best[2]
        return res
