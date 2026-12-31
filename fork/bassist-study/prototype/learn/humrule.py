"""humrule.py [-DNAME=value ...] - mains hum must not play a note. Written before the change that answers it. block/follow.c against
block/reference.c (the block of hxpad-1.3 and 1.4) on the same input.

Hum: 50 or 60 Hz with half as much of the second harmonic and 0.3 of the third, the fundamental's peak -70, -60, -52 or -45 dBFS, on a floor of
-90 dBFS of noise. It comes: with a fresh block, from the first sample or after 3 s (plugged in); under playing, which then stops; after playing
and 2 s of silence, at once or raised over 0.05, 0.3, 1 or 3 s (a gate, a volume knob). Playing: the measured strum, at the unit's 0 dB and at
-24, and a single-line take at -24; or none (a fresh block).

The rule: where only hum is in the input, no 20 ms of the new output is over -60 dBFS while also over the old block's by 6 dB, except a tail of
at most 300 ms from the moment the hum is alone (from its onset, or from the player's stop). Silence is the same rule."""
import multiprocessing, os, sys

import numpy as np

import gs
import levelrule as L

HERE = os.path.dirname(os.path.abspath(__file__)); BLOCK = os.path.join(HERE, '..', 'block')
FS = 48000
STRUM = os.path.expanduser('~/Desktop/hxtra/local/bassist-compare/level2/input.npy')   # its fifth 7 s are the strum at -12 of the unit's 0
TAIL = 0.3


def strum(gain):
    x = np.load(STRUM)[1344000: 1344000 + 5 * FS].astype(float)
    return x * 10 ** ((12 + gain) / 20)


def playing(what):
    if what == 'loud':
        return strum(0)
    if what == 'soft':
        return strum(-24)
    return L.take(L.files('fit')[1], 5) * 10 ** (-24 / 20)                               # 'solo'


def hum(f, peak, n):
    t = np.arange(n) / FS
    return 10 ** (peak / 20) * (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(4 * np.pi * f * t + 0.7) + 0.3 * np.sin(6 * np.pi * f * t + 1.9))


def signal(case):
    """-> input, the sample from which only hum is in it"""
    how, what, f, peak = case
    rng = np.random.default_rng(5)
    n = 10 * FS
    if how == 'fresh':
        x, at = hum(f, peak, n), 0
    elif how == 'plugged':
        x, at = np.r_[np.zeros(3 * FS), hum(f, peak, n)], 3 * FS
    elif how == 'under':
        p = playing(what)
        x, at = np.r_[p, np.zeros(n)] + hum(f, peak, len(p) + n), len(p)
    else:                                                                                # 'ramp:SECONDS', after playing or nothing
        p = playing(what) if what != 'none' else np.zeros(3 * FS)
        at = len(p) + 2 * FS
        h = hum(f, peak, n)
        r = int(float(how[5:]) * FS)
        h[:r] *= np.arange(r) / max(r, 1)
        x = np.r_[p, np.zeros(2 * FS), h]
    return np.ascontiguousarray(x + rng.normal(0, 10 ** (-90 / 20), len(x)), np.float32), at


def job(a):
    case, so, ref = a
    x, at = signal(case)
    y, _ = gs.run(so, x); t, _ = gs.run(ref, x)
    w = FS // 50
    e = lambda o: 10 * np.log10(np.mean(o[at: at + (len(o) - at) // w * w].reshape(-1, w) ** 2, axis=1) + 1e-20)
    new, old = e(y), e(t)
    bad = np.nonzero((new > -60) & (new > old + 6))[0]
    worst = float(new[bad].max()) if len(bad) else -200.0
    return case, (bad[-1] + 1) * 0.02 if len(bad) else 0.0, worst


def cases():
    out = []
    for f in (50, 60):
        for peak in (-70, -60, -52, -45):
            out += [('fresh', 'none', f, peak), ('plugged', 'none', f, peak)]
            out += [('under', w, f, peak) for w in ('loud', 'soft', 'solo')]
            out += [(f'ramp:{r}', w, f, peak) for r in (0.0, 0.05, 0.3, 1, 3) for w in ('none', 'loud', 'soft', 'solo')]
    return out


if __name__ == '__main__':
    flags = sys.argv[1:]
    src = next((f[4:] for f in flags if f.startswith('SRC=')), 'follow.c')
    so = gs.build(os.path.join(BLOCK, src), [f for f in flags if not f.startswith('SRC=')]); ref = gs.build(os.path.join(BLOCK, 'reference.c'))
    C = cases()
    with multiprocessing.get_context('fork').Pool(4) as p:
        res = p.map(job, [(c, so, ref) for c in C], chunksize=1)
    print(src, ' '.join(flags), f'{len(res)} cases: {sum(t > TAIL for _, t, _ in res)} break the rule; with any note from hum {sum(t > 0 for _, t, _ in res)}')
    for how in ('fresh', 'plugged', 'under', 'ramp:0.0', 'ramp:0.05', 'ramp:0.3', 'ramp:1', 'ramp:3'):
        q = [(c, t, v) for c, t, v in res if c[0] == how]
        bad = [(c, t, v) for c, t, v in q if t > TAIL]
        worst = max(q, key=lambda r: r[1])
        print(f'  {how:10} {len(bad):3d} of {len(q):3d} over the tail; longest {1000 * worst[1]:5.0f} ms ({worst[0][1]}, {worst[0][2]} Hz, {worst[0][3]} dB)'
              + (f'; loudest {max(v for *_, v in q):.0f} dBFS' if any(t for _, t, _ in q) else ''))
