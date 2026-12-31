import json, numpy as np, common as C, model as M
def params(B, v, body):
    q = B.params(v, body).astype(float); s = lambda i, n: q[i:i + 5 * n].reshape(n, 5); h = q[:-15][-50:].reshape(5, 10)
    return dict(eq=s(25, 3), out=s(40, 3), lo=h[0], dh=h[1], sn=h[2], touch=q[-15])
O, N = C.load_block(C.OLD), C.load_block(C.NEW)
import draw as D
for v in ('precision', 'jazz', 'hofner', 'acoustic'):
    P, Q = params(O, v, 5), params(N, v, 5); X = M.notes(v); un = [n for n in X if n['unseen']]
    a, b = M.distance(P, un), M.distance(Q, un)
    print(v, 'notes seen/unseen', len(X) - len(un), len(un))
    print(f'   all {a[0]:.1f} -> {b[0]:.1f}')
    for w, name in enumerate(('10-110', '100-300', '400-700', '900-1400')): print(f'   {name} ms {a[1][w]:.1f} -> {b[1][w]:.1f}')
    for r, name in ((0, 'below 62 Hz'), (1, '62-118 Hz')): print(f'   {name} {a[2][r]:.1f} -> {b[2][r]:.1f}')
    for src in M.SRC[v]:
        u = [n for n in un if n['voice'] == src]
        if len(M.SRC[v]) > 1: print(f'   {src} {M.distance(P, u)[0]:.1f} -> {M.distance(Q, u)[0]:.1f}')
    D.draw(v, P, Q, X, f'{M.R}/graphs/{v}-final')
