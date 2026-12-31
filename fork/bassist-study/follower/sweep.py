import sys, itertools, multiprocessing
sys.path.insert(0, "tools"); sys.path.insert(0, "tools/suboct/block"); import block3, pack
D = "PATH_TO/port"; new = pack.ASM
F = [f for f, _ in block3.FEATURES]
def job(a):
    asm, table = a
    pack.ASM = D + "/old.asm" if asm == "1.4" else new; pack.SLOTS = table; block3.bass_size.cache_clear()
    S = {s: block3.bass_size(s) for s in (1, 0)}; ok = {}
    for s in (1, 0):
        o = set()
        for n in range(len(F) + 1):
            for c in itertools.combinations(F, n):
                for opts in ((), ("HX_LOAD_METER",)) if "HX_OVERLOAD_GUARD" in c else ((),):
                    w, b = S[s]
                    if block3.fits(s, c, opts) and w + sum(block3.cost(x, c, opts) for x in c) <= block3.words(s) and block3.entry2(s, c, opts) + b <= block3.ENTRY2_MAX: o.add((c, opts))
        ok[s] = o
    return a, S, ok
if __name__ == "__main__":
    with multiprocessing.get_context("fork").Pool(4) as p:
        R = {a: (S, ok) for a, S, ok in p.map(job, [("1.4", 2700)] + [("new", t) for t in (2300, 2250, 2200, 2150, 2100, 2000)])}
    base = R["1.4", 2700][1]
    for a, (S, ok) in R.items():
        print(a, "| NAM1 %d words %d B | NAM0 %d words %d B |" % (*S[1], *S[0]), " ".join("NAM%d: %d, lost %d gained %d;" % (s, len(ok[s]), len(base[s] - ok[s]), len(ok[s] - base[s])) for s in (1, 0)))
