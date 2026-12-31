"""excess by register, and a fall that runs faster on higher notes (dec * fb/70)"""
import numpy as np, multiprocessing
from concurrent.futures import ProcessPoolExecutor
import pj, model as M
om = pj.model
def model(P, n, w):
    if not P.get('reg_dec'): return om(P, n, w)
    return M.model(P, n, w) + P['dec'] * pj.slowavg(*M.WIN[w], P['tau']) * min(n['f0'] / 70, 1.7)
pj.model = model
ou = pj.unpack
def job(a):
    v, var, rd, tau = a; pj.unpack = lambda P, x, vv, t: dict(ou(P, x, vv, t), reg_dec=rd)
    N = pj.notes(v); Q, x = pj.fit(v, var, .3, tau, N, reg=15.0, decmax=30.0)
    un = [n for n in N if n['unseen']]; J = pj.notes(v, pj.JUDGE[v]); d = pj.distance(Q, un); out = [f"{v:9s} {var} regdec {int(rd)} tau {tau}: unseen {d['all']:.1f} low {d['low']:.1f} high {d['high']:.1f} w1 {d['w1']:.1f} w3 {d['w3']:.1f} judge {pj.distance(Q, J)['all']:.1f}"]
    for name, B in (('767', pj.base(v)), ('new', Q)):
        for lo, hi in ((40, 62), (62, 119)):
            exc = []
            for w in (1, 3):
                q = [n for n in N if lo <= n['f0'] < hi and n['H'][w] is not None]
                e = np.median([np.maximum(model(B, n, w)[3:] - model(B, n, w)[0], -55) - np.maximum(np.array(n['H'][w][3:10]) - n['H'][w][0], -55) for n in q], 0)
                exc.append(np.round(e).astype(int).tolist())
            out.append(f'    {name} {lo}+ h4-10 ours-real 0.2s {exc[0]}  1.1s {exc[1]}')
    return '\n'.join(out)
if __name__ == '__main__':
    J = [(v, var, rd, t) for v in ('precision', 'jazz') for var, rd, t in (('v0', False, .5), ('v3', False, .5), ('v3', True, .5), ('v3', True, 1.0))]
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context('fork')) as ex:
        for r in ex.map(job, J): print(r)
