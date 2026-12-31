"""python -I steady.py [-DNAME=value ...]   the level stage on soft, even playing and on hiss (block/follow.c). Exit 1 when a rule breaks.

(a) Soft strumming that goes on evenly (4 or 2 strokes a second, the stroke peak below 180 Hz of a soft player, about -48 dBFS) comes out nearly as loud as the same strumming played hard: from 4 s on no second is 6 dB under it. At ten
    places of the stage's 100 ms and 1 s windows (the unit's are where its own start put them, not where the playing starts).
(b) Hiss at -65, -62 and -60 dBFS under 6 s of that strumming: once the strumming stops, no half second from 0.5 s on is over -60 dBFS.
Synthetic guitar."""
import os, sys
import numpy as np
import gs
FS = 48000

def strum(seconds, per=0.25, peak=0.006):
    n = int(seconds * FS); t = np.arange(FS) / FS
    one = sum(sum(np.sin(2 * np.pi * h * f * t) / h ** 1.5 for h in range(1, 6)) for f in (82.4, 123.5, 164.8)) * np.exp(-t / 0.6) * np.minimum(1, t / 0.002)
    x = np.zeros(n + FS)
    for a in range(0, n, int(FS * per)): x[a:a + FS] += one
    return x[:n] * peak / np.abs(x[:n]).max()

db = lambda v: 10 * np.log10(np.mean(v ** 2) + 1e-20)

if __name__ == "__main__":
    so = gs.build(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "block", "follow.c"), sys.argv[1:])
    run = lambda x: gs.run(so, np.ascontiguousarray(x, np.float32))[0]
    bad = 0; loud = {per: np.median([db(run(strum(20, per, 0.1))[i * FS:(i + 1) * FS]) for i in range(4, 20)]) for per in (0.25, 0.5)}
    for per, ph in [(p, q) for p in (0.25, 0.5) for q in range(0, FS, FS // 5)]:
        x = strum(20, per)
        y = run(np.r_[np.zeros(ph), x])[ph:]
        s = np.array([db(y[i * FS:(i + 1) * FS]) for i in range(4, 20)]); low = int((s < loud[per] - 6).sum())
        if low: bad += 1; print("FAIL steady, every %d ms, windows at %3d ms: %d of %d seconds short, the lowest %.0f dB under loud playing" % (per * 1000, ph // 48, low, len(s), loud[per] - s.min()))
    print("even soft playing: %d of 10 cases fail" % bad); ghosts = 0
    z = np.r_[strum(6), np.zeros(6 * FS)]
    for level in (-65, -62, -60):
        for seed in range(4):
            y = run(z + 10 ** (level / 20) * np.random.default_rng(seed).standard_normal(len(z)))
            after = max(db(y[int(a * FS):int((a + 0.5) * FS)]) for a in np.arange(6.5, 11.5, 0.5))
            if after > -60: ghosts += 1; print("FAIL hiss %d, seed %d: %.0f dBFS after the stop" % (level, seed, after))
    print("after the stop, with hiss: %d of 12 cases fail" % ghosts)
    sys.exit(1 if bad or ghosts else 0)
