import numpy as np, multiprocessing
from concurrent.futures import ProcessPoolExecutor
import pj, model as M
def job(a):
    v, var, reg, dm = a; N = pj.notes(v); Q, x = pj.fit(v, var, .3, .5, N, reg=reg, decmax=dm)
    un = [n for n in N if n['unseen']]; J = pj.notes(v, pj.JUDGE[v]); d = pj.distance(Q, un)
    exc = []
    for w in (1, 3):
        q = [n for n in un if n['f0'] >= 62 and n['H'][w] is not None]
        R = np.median([np.array(n['H'][w][:10]) - n['H'][w][0] for n in q], 0); O = np.median([pj.model(Q, n, w) - pj.model(Q, n, w)[0] for n in q], 0)
        exc.append(np.round((O - R)[3:]).astype(int).tolist())
    return f"{v:9s} {var} reg {reg:4.0f}: unseen {d['all']:.1f} low {d['low']:.1f} high {d['high']:.1f} w3 {d['w3']:.1f} judge {pj.distance(Q, J)['all']:.1f} | h4-10 excess 0.2s {exc[0]} 1.1s {exc[1]}"
if __name__ == '__main__':
    J = [(v, var, reg, 30.0) for v in ('precision', 'jazz') for var in ('v0', 'v3') for reg in (5.0, 15.0, 30.0)]
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context('fork')) as ex:
        for r in ex.map(job, J): print(r)
