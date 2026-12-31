"""levelrule.py fit|judge [-DNAME=value ...] - the level stage's rule, written before it was run. block/follow.c against today's block.

Levels are dB against a take scaled to a peak of 0.25 (the unit's "0 dB" in the measurement that showed the fault). G0 is each take's own level
at which its stroke peak (below 180 Hz, what the block reads) is P0: high single notes are up to 11 dB weaker there than a strum of the same
peak. (First written with one G0 of -12 for all, the measured strum's: the targets of the other takes then lay in the block's own fade.) The
target of a step is today's block at that level down to G0, and under it today's block at G0 + BETA * (level - G0): one smooth, rising curve.

  curve    steps of 3 dB from +6 to -42, 4 s each: rising, falling, and two random orders, each from a fresh block. The output from 1.5 s into
           a step to its end (from 2.5 s in the first step) is within 3 dB of the target.
  silent   no half second anywhere is more than 6 dB under both today's block and the target.
  present  a take held 4 or 10 dB above its G0 is today's block sample for sample.
  noise    after 8 s at 0 dB (and at -30), 30 s of hum or hiss at -70, -60 or -50 dBFS come out no louder than today's + 1 dB.
           ("late" counts the same from 5 s into the noise.)
  rests    a stroke that dies away is followed by silence (under -75 dB) no later than 0.5 s after today's block at G0 falls silent.
  pump     loud and soft (0 / -24) alternating every 0.5 s: after 2 s the gain moves 3 dB at most. A take held at one level: 3 dB at most.

fit uses GuitarSet's players 00-02, judge 03-05 (CC BY 4.0, the pickup mix). Nothing here is kept: the audio stays outside git."""
import glob, multiprocessing, os, sys

import numpy as np
from scipy.io import wavfile

import gs

HERE = os.path.dirname(os.path.abspath(__file__)); BLOCK = os.path.join(HERE, '..', 'block')
FS = 48000
DATA = os.path.expanduser('~/Desktop/hxtra/local/bassist-refine/dl-guitarset-1230/pickup')
P0, STEP = 0.0145, 4.0
LEVELS = list(range(6, -43, -3))


def db(a):
    return 10 * np.log10(np.mean(np.asarray(a, float) ** 2) + 1e-20)


def take(f, seconds=STEP):
    fs, d = wavfile.read(f)
    x = d.astype(float) / {np.int16: 32768.0, np.int32: 2147483648.0}.get(d.dtype.type, 1.0)
    x = gs.resample_poly(x, 160, fs // 300) if fs != FS else x
    x = x[FS: FS + int(seconds * FS)]
    return x * 0.25 / np.abs(x).max()


def files(split):
    players = ('00', '01', '02') if split == 'fit' else ('03', '04', '05')
    pick = []
    for p in players:                                        # one strummed and one single-line excerpt of each player
        for kind in ('comp', 'solo'):
            pick.append(sorted(glob.glob(f'{DATA}/{p}_*_{kind}_mix.wav'))[int(p) * 3 + 1])
    return pick


def run(so, x):
    y, d = gs.run(so, np.ascontiguousarray(x, np.float32))
    return y, d


def own_g0(so, f):
    x = take(f)
    _, d = run(so, np.r_[x, x])
    return float(20 * np.log10(P0 / np.median(d[len(d) // 2:, 2])))


def held(args):
    """one take at one level, twice over: the second time is judged"""
    so, f, g = args
    x = take(f) * 10 ** (g / 20)
    y, d = run(so, np.r_[x, x])
    return y[len(x):], d[len(d) // 2:]


def job(a):
    kind, so, ref, f, arg = a
    out = []
    G0 = own_g0(so, f) if kind in ('curve', 'present', 'rests') else None
    if kind == 'curve':
        x = take(f); n = len(x)
        order = {'falling': LEVELS, 'rising': LEVELS[::-1]}.get(arg) or list(np.random.default_rng(int(arg[-1])).permutation(LEVELS))
        z = np.concatenate([x * 10 ** (g / 20) for g in order])
        y, _ = run(so, z); t, _ = run(ref, z)
        static = {}

        def target(g):
            e = g if g >= G0 else G0 + float(BETA) * (g - G0)
            if e not in static:
                s, _ = run(ref, np.r_[x, x] * 10 ** (e / 20))
                static[e] = s[n:]
            return static[e]
        for i, g in enumerate(order):
            skip = int((2.5 if i == 0 else 1.5) * FS)
            want = target(g); got = y[i * n: (i + 1) * n]
            out.append(('curve', abs(db(got[skip:]) - db(want[skip:]))))
            for w in range(0, n - FS // 2 + 1, FS // 2):
                lo = min(db(t[i * n + w: i * n + w + FS // 2]), db(want[w: w + FS // 2]))
                if lo > -70:
                    out.append(('silent', float(db(got[w: w + FS // 2]) < lo - 6)))
    elif kind == 'present':
        x = take(f) * 10 ** ((G0 + arg) / 20); z = np.r_[x, x]
        out.append(('present', float(not np.array_equal(run(so, z)[0], run(ref, z)[0]))))
    elif kind == 'noise':
        first, level, what = arg
        x = take(f, 8) * 10 ** (first / 20); n = 30 * FS
        if what == 'hum':
            s = np.arange(n) / FS; q = np.sin(2 * np.pi * 50 * s) + 0.5 * np.sin(2 * np.pi * 100 * s) + 0.25 * np.sin(2 * np.pi * 150 * s)
        else:
            q = np.random.default_rng(3).normal(0, 1, n)
        q = q * 10 ** (level / 20) / np.sqrt(np.mean(q ** 2))
        z = np.r_[x, q]
        y, _ = run(so, z); t, _ = run(ref, z)
        worst = max(db(y[w: w + FS]) - max(db(t[w: w + FS]), -90) for w in range(len(x) + 2 * FS, len(z) - FS, FS))
        out.append(('noise', float(worst)))
        out.append(('late', float(max(db(y[w: w + FS]) - max(db(t[w: w + FS]), -90) for w in range(len(x) + 5 * FS, len(z) - FS, FS)))))
    elif kind == 'rests':
        x = take(f, 4); tail = x[-FS:]
        fade = np.r_[x, np.resize(tail, 3 * FS) * 10 ** (-np.arange(3 * FS) / FS * 30 / 20), np.zeros(2 * FS)]

        def falls_silent(o):
            e = [db(o[w: w + FS // 10]) for w in range(0, len(o) - FS // 10, FS // 10)]
            return next((i for i in range(len(e) - 1, -1, -1) if e[i] > -75), 0) * 0.1
        t, _ = run(ref, fade * 10 ** (G0 / 20)); base = falls_silent(t)
        for g in (-9, -18, -27):
            out.append(('rests', falls_silent(run(so, fade * 10 ** ((G0 + g) / 20))[0]) - base))
    elif kind == 'pump':
        x = take(f, 8)
        if arg == 'alternate':
            half = FS // 2
            z = x * np.where((np.arange(len(x)) // half) % 2, 10 ** (-24 / 20), 1.0)
            _, d = run(so, z)
        else:
            x = x[: int(STEP * FS)]
            _, d = run(so, np.r_[x, x, x] * 10 ** (arg / 20))
        gain = 20 * np.log10(np.maximum(d[:, 3], 1e-9))[int((2 if arg == 'alternate' else 4) * 6000):]
        out.append(('pump', float(np.percentile(gain, 99) - np.percentile(gain, 1))))
    return kind, f, arg, out


if __name__ == '__main__':
    split, flags = sys.argv[1], sys.argv[2:]
    BETA = next((f.split('=')[1].rstrip('f') for f in flags if f.startswith('-DBETA=')), '0.06')
    src = next((f[4:] for f in flags if f.startswith('SRC=')), 'follow.c')    # level.c with -DLV=3 -DDBGL: the stage before this one
    so = gs.build(os.path.join(BLOCK, src), ['-DDBGG', *(f for f in flags if not f.startswith('SRC='))]); ref = gs.build(os.path.join(BLOCK, 'reference.c'))
    F = files(split)
    jobs = [('curve', so, ref, f, o) for f in F for o in ('falling', 'rising', 'random1', 'random2')]
    jobs += [('present', so, ref, f, g) for f in F for g in (4, 10)]
    jobs += [('noise', so, ref, f, (a, lv, w)) for f in F[:2] for a in (0, -30) for lv in (-70, -60, -50) for w in ('hum', 'hiss')]
    jobs += [('rests', so, ref, f, None) for f in F]
    jobs += [('pump', so, ref, f, a) for f in F for a in ('alternate', 0, -18, -30)]
    with multiprocessing.get_context('fork').Pool(4, initializer=lambda: globals().__setitem__('BETA', BETA)) as p:
        res = p.map(job, jobs, chunksize=1)
    v = {}
    for kind, f, arg, out in res:
        for k, x in out:
            v.setdefault(k, []).append((x, os.path.basename(f)[:12], arg))
    c = [x for x, *_ in v['curve']]
    print(split, ' '.join(flags), f'({len(F)} takes)')
    print(f'  curve    {sum(x <= 3 for x in c)} of {len(c)} steps within 3 dB; median {np.median(c):.2f}, 95th {np.percentile(c, 95):.2f}, worst {max(c):.1f}')
    print(f'  silent   {int(sum(x for x, *_ in v["silent"]))} of {len(v["silent"])} half seconds')
    print(f'  present  {int(sum(x for x, *_ in v["present"]))} of {len(v["present"])} takes differ from today')
    print(f'  noise    {sum(x > 1 for x, *_ in v["noise"])} of {len(v["noise"])} louder than today + 1 dB; worst +{max(x for x, *_ in v["noise"]):.1f} dB')
    print(f'  late     {sum(x > 1 for x, *_ in v["late"])} of {len(v["late"])} still louder from 5 s on; worst +{max(x for x, *_ in v["late"]):.1f} dB')
    print(f'  rests    {sum(x > 0.5 for x, *_ in v["rests"])} of {len(v["rests"])} ring on; worst +{max(x for x, *_ in v["rests"]):.1f} s')
    for a in ('alternate', 0, -18, -30):
        q = [x for x, _, arg in v['pump'] if arg == a]
        print(f'  pump {a!s:9} {sum(x > 3 for x in q)} of {len(q)} over 3 dB; worst {max(q):.1f}')
