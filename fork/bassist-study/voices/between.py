"""how far apart the two voices are, next to the two real basses (the fit's own distance: dB rms of harmonics 1-10, level taken out)"""
import numpy as np, common as C, pj, model as M
def med(src, lo, hi, w):
    q = [n for n in pj.ALL if n['voice'] in src and lo <= n['f0'] < hi and n['H'][w] is not None]
    return np.median([np.array(n['H'][w][:10]) - n['H'][w][0] for n in q], 0)
def d(a, b, fb):
    return float(np.sqrt(np.sum(M.resid(a, b, fb) ** 2)))
ref = open(C.NEW + '/voices.py').read()
for lo, hi, fb in ((40, 62, 49.0), (62, 119, 82.0)):
    for w, name in ((1, '100-300 ms'), (3, '900-1400 ms')):
        real = d(med(('pfinger',), lo, hi, w), med(('jazz',), lo, hi, w), fb)
        ours = []
        for tag, f in (('new', M.params), ):
            P, J = M.params('precision', 5), M.params('jazz', 5); m = lambda Q: pj.model(Q, dict(f0=fb, strength=.5), w)
            ours = d(m(P), m(J), fb)
        print(f'{lo}-{hi} Hz {name}: real P vs real J {real:.1f} dB | our P vs our J {ours:.1f} dB | real P vs real P (pick) {d(med(("pfinger",), lo, hi, w), med(("precision",), lo, hi, w), fb):.1f}')
