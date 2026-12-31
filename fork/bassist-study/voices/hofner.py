"""The Hofner 500/1 calculated, since no open recording of one was found. hofner.py -> writes option A and option B tables into ../opts.json
 - excitation and pickup: sin(k pi q)/k * sin(k pi p) (string theory), averaged over frets 0..7; scale 30 in (published), neck pickup p=0.24 of the string
   from the bridge (the database says 0.19, the end of the neck 0.28), humbucker coils 18 mm apart;
 - flatwound and finger losses: a low-pass (corner, slope) measured by fitting the same formula, with its own pickup place, to Swagbass (old flatwounds, direct);
 - decay: today's fall, which already matches Swagbass's (checked: -9/-17 dB against -10/-16 at 0.55/1.15 s);
 - no harmonic above today's table (the owner refused more highs)."""
import json, re, subprocess, numpy as np, common as C, model as M
from scipy.optimize import least_squares
K = M.K
def calc(fb, p, q, corner, slope, width=0.0, scale=762.0):
    st = 2 ** (np.arange(8) / 12)[:, None]                                    # frets 0..7: the string is shorter, the hand and pickup stay
    w = width / scale
    a = np.sin(K * np.pi * q * st) / K * np.sin(K * np.pi * p * st) * np.cos(K * np.pi * w * st / 2)
    d = 10 * np.log10(np.mean(a ** 2, axis=0) + 1e-5)
    f = K * fb
    return d - 10 * slope / 6.02 * np.log10(1 + (f / corner) ** 2)
# the flatwound and finger losses from Swagbass, seen notes, 10-110 and 100-300 ms
N = [n for n in M.notes('hofner') if n['voice'] == 'hofner_swag']
def res(x, q_notes):
    p, q, lc, sl = x; out = []
    for n in q_notes:
        for w in (0, 1):
            if n['H'][w] is not None: out.append(M.resid(n['H'][w], calc(n['f0'], p, q, np.exp(lc), sl), n['f0']))
    return np.concatenate(out)
seen = [n for n in N if not n['unseen']]; un = [n for n in N if n['unseen']]
best = min((least_squares(res, [p0, q0, np.log(400), 6], args=(seen,), bounds=([0.08, 0.1, np.log(80), 0], [0.35, 0.35, np.log(3000), 18])) for p0 in (.12, .2, .28) for q0 in (.15, .25)), key=lambda s: s.cost)
p, q, lc, sl = best.x
d = lambda X: float(np.mean([np.sqrt(np.sum(res(best.x, [n]) ** 2) / 2) for n in X]))
print(f'Swagbass fit: pickup {p:.2f}, pluck {q:.2f}, corner {np.exp(lc):.0f} Hz, {sl:.1f} dB/oct; distance seen {d(seen):.1f} unseen {d(un):.1f}')
HP = dict(p=0.24, q=q, corner=float(np.exp(lc)), slope=sl, width=18.0)
S = C.NEW
old_src = subprocess.run(['git', '-C', S, 'show', 'bassist-voices-before:tools/suboct/voices.py'], capture_output=True, text=True).stdout
g = {}; exec(old_src[old_src.index('VOICE = {'):old_src.index('# a fixed tone stage')], g); O = g['VOICE']['hofner']
tilt = np.where(K >= 3, 1.44 * (K - 6) + 0.7 * O['clear'], 0.0)
def table(fb, orig):
    """the table (without tilt) that sends out calc(), capped at today's; the output filters taken off"""
    P = M.params('hofner', 5)
    heard = calc(fb, **HP); heard = heard - heard[0]
    shape = M.shape_db(P, K * fb); want = heard - (shape - shape[0])          # the block's filters are on top: keep them out of the instrument
    lim = np.array(orig, float) + tilt; lim = lim - lim[0]
    v = np.minimum(want, lim)
    return v
# the block reads the table at r = 0.24 (41 Hz) .. 0.64 (82 Hz): solve for lo and hi from the sound wanted there
v24, v64 = table(41.0, np.array(O['lo']) * 0.76 + np.array(O['hi']) * 0.24), table(82.0, np.array(O['lo']) * 0.36 + np.array(O['hi']) * 0.64)
dh = (v64 - v24) / 0.4; lo = v24 - 0.24 * dh; hi = lo + dh
lo, hi = lo - tilt + O['lo'][0], hi - tilt + O['lo'][0]
A = dict(O, lo=[round(float(x), 1) for x in lo], hi=[round(float(x), 1) for x in hi])
B = dict(O, lo=[round(float((a + b) / 2), 1) for a, b in zip(A['lo'], O['lo'])], hi=[round(float((a + b) / 2), 1) for a, b in zip(A['hi'], O['hi'])])
json.dump(dict(orig=O, A=A, B=B, fit=dict(p=p, q=q, corner=float(np.exp(lc)), slope=sl, seen=d(seen), unseen=d(un))), open(C.os.path.expanduser('~/Desktop/hxtra/local/bassist-hofner/opts.json'), 'w'))
for k, t in (('today', O), ('A', A), ('B', B)): print(k.ljust(5), 'lo', t['lo'], '\n      hi', t['hi'])
