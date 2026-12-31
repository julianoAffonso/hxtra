"""count the dying highs: floor 55 dB under the strongest after 0.4 s. Judged with the old floor and the new."""
import numpy as np, multiprocessing
from concurrent.futures import ProcessPoolExecutor
import pj, model as M
exec(open('abl3.py').read().split("def job(a):")[0].split("import pj, model as M")[1])
ou = pj.unpack
def dist55(Q, N):
    pj.FL = [40, 40, 55, 55]; d = pj.distance(Q, N); pj.FL = [40] * 4; return d
def job(a):
    v, var, rd, fl = a; pj.unpack = lambda P, x, vv, t: dict(ou(P, x, vv, t), reg_dec=rd)
    N = pj.notes(v); pj.FL = [40, 40, fl, fl]; Q, x = pj.fit(v, var, .3, .8, N, reg=15.0, decmax=30.0); pj.FL = [40] * 4
    un = [n for n in N if n['unseen']]; J = pj.notes(v, pj.JUDGE[v]); d = pj.distance(Q, un); e = dist55(Q, un); b = dist55(pj.base(v), un)
    out = [f"{v:9s} {var} regdec {int(rd)} fit-floor {fl}: unseen {d['all']:.1f} (w3 {d['w3']:.1f}) judge {pj.distance(Q, J)['all']:.1f} | floor55: {e['all']:.1f} w2 {e['w2']:.1f} w3 {e['w3']:.1f} [767 {b['all']:.1f}/{b['w2']:.1f}/{b['w3']:.1f}]"]
    for lo, hi in ((40, 62), (62, 119)):
        exc = []
        for w in (1, 3):
            q = [n for n in N if lo <= n['f0'] < hi and n['H'][w] is not None]
            r = np.median([np.maximum(pj.model(Q, n, w)[3:] - pj.model(Q, n, w)[0], -55) - np.maximum(np.array(n['H'][w][3:10]) - n['H'][w][0], -55) for n in q], 0)
            exc.append(np.round(r).astype(int).tolist())
        out.append(f'    {lo}+ h4-10 ours-real 0.2s {exc[0]}  1.1s {exc[1]}')
    return '\n'.join(out)
if __name__ == '__main__':
    J = [(v, var, rd, fl) for v in ('precision', 'jazz') for var, rd, fl in (('v0', False, 55), ('v2', False, 55), ('v3', False, 55), ('v3', True, 55))]
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context('fork')) as ex:
        for r in ex.map(job, J): print(r)
