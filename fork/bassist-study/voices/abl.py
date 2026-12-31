"""why the Jazz did not get nearer: relax one constraint at a time; and the floor no table of this law can go under"""
import numpy as np, multiprocessing
from concurrent.futures import ProcessPoolExecutor
import pj, model as M
def free(voice):
    """best possible: one vector per (third-octave of pitch, window), fitted on the unseen notes themselves"""
    N = [n for n in pj.notes(voice) if n['unseen']]
    base = pj.base(voice); d = [[], [], [], []]; allN = pj.notes(voice)
    for band in ((40, 62), (62, 118.5)):
        for w in range(4):
            q = [n for n in N if band[0] <= n['f0'] < band[1] and n['H'][w] is not None]
            s = [n for n in allN if not n['unseen'] and band[0] <= n['f0'] < band[1] and n['H'][w] is not None]
            if not q or not s: continue
            for src in (s, q):
                T = np.median([np.array(n['H'][w][:10]) - n['H'][w][0] for n in src], 0)
                e = [np.sqrt(np.sum(M.resid(n['H'][w], T, n['f0']) ** 2)) for n in q]
                d[w].append((src is q, band[0], np.mean(e), len(q)))
    for own in (False, True):
        for lo in (40, 62):
            v = [(M.WW[w], x[2]) for w in range(4) for x in d[w] if x[0] == own and x[1] == lo]
            print(f'  floor {voice} {"best table of the unseen notes themselves" if own else "free table per register from the seen notes"} {lo}+: {sum(a*b for a,b in v)/sum(a for a,_ in v):.1f}')
def job(a):
    name, kw = a
    N = pj.notes('jazz'); Q, x = pj.fit('jazz', 'v0', kw.pop('lam', .3), .4, N, **kw)
    return name, pj.distance(Q, [n for n in N if n['unseen']]), pj.distance(Q, [n for n in N if not n['unseen']])
if __name__ == '__main__':
    J = [('as shipped limits', {}), ('brighter allowed', dict(over767=12.0)), ('no firm-note rule', dict(H2=30, H3=30)), ('no smoothing', dict(lam=0.02)), ('nothing', dict(over767=12.0, H2=30, H3=30, lam=0.02))]
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context('fork')) as ex:
        for name, u, s in ex.map(job, J): print(f"{name:20s} unseen all {u['all']:.1f} low {u['low']:.1f} high {u['high']:.1f} | seen high {s['high']:.1f}")
    free('jazz'); free('precision')
    for v in ('jazz', 'precision'):
        N = [n for n in pj.notes(v) if n['unseen'] and n['f0'] >= 62]; P = pj.base(v)
        for w in (1, 3):
            q = [n for n in N if n['H'][w] is not None]
            R = np.median([np.array(n['H'][w][:10]) - n['H'][w][0] for n in q], 0); O = np.median([pj.model(P, n, w) - pj.model(P, n, w)[0] for n in q], 0)
            print(v, '62-118 win', w, len(q), 'real', np.round(R).astype(int).tolist(), '\n                  ours-real', np.round(O - R).astype(int).tolist())
