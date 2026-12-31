"""the one-word fall: exponential or a straight ramp"""
import numpy as np, multiprocessing
from concurrent.futures import ProcessPoolExecutor
import pj
def dist55(Q, N):
    pj.FL = [40, 40, 55, 55]; d = pj.distance(Q, N); pj.FL = [40] * 4; return d
def job(a):
    v, var, tau = a; N = pj.notes(v); pj.FL = [40, 40, 55, 55]; Q, x = pj.fit(v, var, .3, tau, N, reg=15.0); pj.FL = [40] * 4
    un = [n for n in N if n['unseen']]; J = pj.notes(v, pj.JUDGE[v]); d = pj.distance(Q, un); e = dist55(Q, un)
    return f"{v:9s} {var} tau {tau:5.2f}: slope {x[-1] if var=='v2' else 0:.2f} unseen {d['all']:.1f} w3 {d['w3']:.1f} judge {pj.distance(Q, J)['all']:.1f} | floor55 {e['all']:.1f} w2 {e['w2']:.1f} w3 {e['w3']:.1f} low {e['low']:.1f} high {e['high']:.1f} " + ' '.join(f'{s}={e[s]:.1f}' for s in pj.FIT[v])
if __name__ == '__main__':
    J = [(v, var, t) for v in ('precision', 'jazz') for var, t in (('v0', .8), ('v2', .5), ('v2', -.8), ('v2', -1.2), ('v2', -1.6))]
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context('fork')) as ex:
        for r in ex.map(job, J): print(r)
