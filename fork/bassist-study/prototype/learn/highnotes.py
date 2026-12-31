"""python -I highnotes.py [FILE.c]   (default block/follow.c): notes above what the block used to read (235 Hz on the guitar). Exit 1 when a rule breaks.

(a) A high note played alone, after silence or after a damped low note: whatever of it is heard (over -30 dB of a low note's level) is that note,
    one or two octaves down. Never another note.
(b) A low string ringing with a melody on top: the bass stays on the LOW note, never goes to the melody.
Synthetic guitar."""
import os, sys
D = os.path.dirname(os.path.abspath(__file__)); W = os.path.dirname(D); sys.path.insert(0, W)
os.environ["BASS_C"] = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else W + "/block/follow.c"
import numpy as np
import block_c as B
FS = 48000; hz = lambda m: 440 * 2 ** ((m - 69) / 12); t = np.arange(int(2.0 * FS)) / FS

def tone(m, at, amp=0.2, until=9.0):
    s = t - at; env = np.where(s >= 0, amp * np.minimum(1, s / 0.002) * np.exp(-np.maximum(s, 0) / 1.2), 0) * np.clip((until - t) / 0.01, 0, 1)
    ph = 2 * np.pi * hz(m) * t
    return env * sum(np.sin(h * ph) / h ** 1.5 for h in range(1, 7))

def run(x, voice="precision"):
    d = {}; y = B.bass(x, voice, dbg=d)
    m = 69 + 12 * np.log2(d["f0"] / 440)                                   # the guitar note the bass stands on (it sounds an octave under)
    e = np.array([np.sqrt(np.mean(y[i:i + 240] ** 2)) for i in range(0, len(y) - 240, 48)])
    return m, e

if __name__ == "__main__":
    ref = run(tone(50, 0.3))[1].max(); alone = ringing = 0; n = 0
    for high in (59, 62, 64, 67, 69, 72, 76):
        for before in (None, 45, 52):
            x = tone(high, 1.0) + (tone(before, 0.3, until=0.95) if before else 0)
            m, e = run(x); n += 1
            at = [(float(e[int(k * 1000)]), float(m[int(k * 6000)])) for k in np.arange(1.08, 1.7, 0.01)]
            wrong = [(v, p) for v, p in at if v > ref * 10 ** (-30 / 20) and min((p - high) % 12, (high - p) % 12) > 0.6]
            if wrong:
                alone += 1; print("FAIL alone   %d after %s: %d of %d moments on another note (%.1f)" % (high, before, len(wrong), len(at), wrong[0][1]))
    print("high note alone: %d of %d cases fail" % (alone, n)); n = 0
    for low in (40, 45, 50, 55):
        for high in (59, 64, 67, 71):
            for amp in (0.1, 0.2):
                m, e = run(tone(low, 0.3) + tone(high, 1.0, amp)); n += 1
                seg = m[int(1.05 * 6000):int(1.8 * 6000)]; off = np.mean(np.abs(seg - low) > 0.6)
                if off > 0.02:
                    ringing += 1; print("FAIL ringing %d under %d (x%.1f): off the low note %.0f %% of the time (%.1f)" % (low, high, amp / 0.2, 100 * off, seg[np.abs(seg - low) > 0.6][0]))
    print("melody over a ringing low string: %d of %d cases fail" % (ringing, n))
    sys.exit(1 if alone or ringing else 0)
