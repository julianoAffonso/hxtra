"""python -I fretted.py [FILE.c]   (default block/follow.c): the rule of a change of note, on synthetic guitar. Exit 1 when a rule breaks.

On the four stringed voices a new note is a fretted one: (a) it stands within 10 cents of its final pitch from its first audible cycle, (b) the old
note is damped before it (5 ms at least 11 dB under what it was just before the guitar's change), (c) it has its own attack (rises 11 dB again), (d) one change of the guitar's note
makes one change of the bass's, with no pitch between. The Moog moves under the old level and is not judged here.
(e) within a note the pitch stands still on its fret (2 cents at most), through a vibrato, a slow drift and a semitone bend of the guitar.
(f) the frets are the guitar's own: with the guitar 30 cents sharp, 35 flat or a semitone down the bass stays within 10 cents of it (from the third note).
(g) the high register: the same rules up to A 3, 220 Hz (the block reads to 235 Hz; above that it has no reading, a limit of its own).
Known limit, not counted: a semitone over a note still sounding (a hammer-on may not be followed; a ringing string beats with it).
Also printed, not judged: what a vibrato and a bend of the guitar come out as."""
import os, sys
D = os.path.dirname(os.path.abspath(__file__)); W = os.path.dirname(D); sys.path.insert(0, W)
os.environ["BASS_C"] = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else W + "/block/follow.c"
import numpy as np
import block_c as B
FS = 48000

def tone(f, env):
    """f: Hz per sample; env: amplitude per sample. Harmonics 1..6, the phase carried on."""
    ph = 2 * np.pi * np.cumsum(f) / FS
    return env * sum(np.sin(h * ph) / h ** 1.5 for h in range(1, 7))

def plucked(t, at, amp=0.2):
    s = t - at
    return np.where(s >= 0, amp * np.minimum(1, s / 0.002) * np.exp(-np.maximum(s, 0) / 1.2), 0.0)

def case(kind, a, b):
    t = np.arange(int(2.0 * FS)) / FS; hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    if kind == "legato":            # the note moves with no new pluck: a hammer-on, a little louder than what rang
        return tone(np.where(t < 1.0, hz(a), hz(b)), plucked(t, 0.3) * (1 + 0.4 * np.clip((t - 1.0) / 0.003, 0, 1)))
    if kind == "plucked":           # the first note damped by the hand, the next one plucked
        return tone(np.full(len(t), hz(a)), plucked(t, 0.3) * np.clip((0.99 - t) / 0.01, 0, 1)) + tone(np.full(len(t), hz(b)), plucked(t, 1.0))
    if kind == "into ringing":      # a new string plucked while the old one rings on, softer
        return tone(np.full(len(t), hz(a)), plucked(t, 0.3, 0.1)) + tone(np.full(len(t), hz(b)), plucked(t, 1.0, 0.25))
    if kind == "vibrato":           # +-30 cents, 5 Hz
        return tone(hz(a) * 2 ** (0.3 * np.sin(2 * np.pi * 5 * t) * (t > 0.6) / 12), plucked(t, 0.3))
    if kind == "bend":              # a to b over 0.3 s, held
        return tone(hz(a) * 2 ** ((b - a) * np.clip((t - 1.0) / 0.3, 0, 1) / 12), plucked(t, 0.3))

def run(x, voice):
    d = {}; y = B.bass(x, voice, dbg=d)
    return y, 69 + 12 * np.log2(d["f0"] / 440)          # the guitar note the bass stands on, per 8 samples

def db(z): return 20 * np.log10(np.sqrt(np.mean(z ** 2)) + 1e-9)

def judge(y, m, want):
    """the changes of note between 0.5 and 1.9 s -> the faults"""
    step = np.nonzero(np.abs(np.diff(m)) > 0.4)[0] + 1; step = step[(step > 3000) & (step < 11400)]; faults = []
    if len(step) != 1: faults.append("%d changes of pitch for one" % len(step))
    if not len(step): return faults + ["no change"]
    k = int(step[-1]); s = k * 8; after = m[k:k + 1800]; end = float(np.median(after[900:]))
    if abs(end - want) > 0.10: faults.append("ends %+.0f cents off" % (100 * (end - want)))
    if np.max(np.abs(after - end)) > 0.10: faults.append("travels %.0f cents after it is heard" % (100 * np.max(np.abs(after - end))))
    before = db(y[int(0.85 * FS):int(0.95 * FS)]); low = min(db(y[i:i + 240]) for i in range(int(0.99 * FS), s + 240, 48))
    if low > before - 11: faults.append("old note only %.0f dB down" % (before - low))
    rise = max(db(y[i:i + 240]) for i in range(s, s + 2880, 48)) - low
    if rise < 11: faults.append("new note rises only %.0f dB" % rise)
    return faults

if __name__ == "__main__":
    bad = 0
    for voice in ("precision", "jazz", "hofner", "acoustic"):
        for kind in ("legato", "plucked", "into ringing"):
            for a, b in ((45, 50), (52, 47), (48, 49), (55, 53)):
                f = judge(*run(case(kind, a, b), voice), b); known = kind != "plucked" and abs(a - b) == 1; bad += bool(f) and not known
                if f and not known and (voice == "precision" or "-v" in sys.argv): print("FAIL %-9s %-12s %d -> %d: %s" % (voice, kind, a, b, "; ".join(f)))
    print("fretted rule: %d of 40 cases fail (a semitone with no damping before it is a known limit, not counted)" % bad)
    for kind, a, b in (("vibrato", 50, 50), ("bend", 50, 52), ("bend", 50, 51)):
        y, m = run(case(kind, a, b), "precision"); seg = m[int(0.7 * 6000):int(1.9 * 6000)]
        step = np.nonzero(np.abs(np.diff(seg)) > 0.4)[0]
        print("%-8s %d -> %d: bass pitch %.2f .. %.2f, %d jumps, ends %.2f, lowest level on the way %.0f dB under" % (kind, a, b, seg.min(), seg.max(), len(step), seg[-1], db(y[int(0.9 * FS):FS]) - min(db(y[i:i + 960]) for i in range(FS, int(1.7 * FS), 480))))
    high = 0
    for voice in ("precision", "jazz", "hofner", "acoustic"):
        for kind in ("legato", "plucked", "into ringing"):
            for a, b in ((55, 57), (57, 55), (52, 57), (57, 53)):
                f = judge(*run(case(kind, a, b), voice), b); high += bool(f)
                if f and (voice == "precision" or "-v" in sys.argv): print("FAIL high %-9s %-12s %d -> %d: %s" % (voice, kind, a, b, "; ".join(f)))
    print("high register: %d of 48 cases fail" % high)
    t = np.arange(int(2.0 * FS)) / FS; hz = lambda m: 440 * 2 ** ((m - 69) / 12); move = 0
    for a in (45, 52, 57):
        for name, c in (("vibrato", 30 * np.sin(2 * np.pi * 5 * t) * (t > 0.6)), ("drift", 25 * np.clip((t - 0.5) / 1.0, 0, 1)), ("semitone bend", 100 * np.clip((t - 1.0) / 0.3, 0, 1))):
            y, m = run(tone(hz(a) * 2 ** (c / 1200), plucked(t, 0.3)), "precision"); seg = m[int(0.45 * 6000):int(1.9 * 6000)]; d = np.abs(np.diff(seg)); still = d[d < 0.4].sum()
            if np.percentile(seg, 99) - np.percentile(seg, 1) > 0.02 and still > 0.02: move += 1; print("FAIL still %-14s %d: the pitch moves %.0f cents inside the note" % (name, a, 100 * (seg.max() - seg.min())))
    print("standing still: %d of 9 cases fail" % move)
    tune = 0
    for off in (30, -35, -100):
        hzd = lambda m: hz(m) * 2 ** (off / 1200); ns = (45, 50, 47, 52, 49); x = sum(tone(np.full(int(3.5 * FS), hzd(n)), np.where((np.arange(int(3.5 * FS)) >= (0.3 + 0.6 * i) * FS), plucked(np.arange(int(3.5 * FS)) / FS, 0.3 + 0.6 * i), 0) * np.clip(((0.89 + 0.6 * i) * FS - np.arange(int(3.5 * FS))) / (0.01 * FS), 0, 1)) for i, n in enumerate(ns))
        y, m = run(x, "precision")
        for i, n in enumerate(ns[2:], 2):
            got = float(np.median(m[int((0.55 + 0.6 * i) * 6000):int((0.85 + 0.6 * i) * 6000)])); e = 100 * (got - (n + off / 100))
            if abs(e) > 10: tune += 1; print("FAIL tuning guitar %+d cents, note %d: bass %+.0f cents off it" % (off, n, e))
    print("the guitar's tuning: %d of 9 notes fail" % tune)
    sys.exit(1 if bad or high or move or tune else 0)
