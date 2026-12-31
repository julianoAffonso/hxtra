import numpy as np, pj
for s in ('pfinger', 'precision', 'jazz'):
    q = [n for n in pj.ALL if n['voice'] == s and 40 <= n['f0'] <= 118]
    B = np.median([n['B'] for n in q if n.get('B') is not None]); print(s, 'B median %.2e -> harmonic 10 stretched %.1f cents' % (B, 600 * np.log2(1 + B * 100)))
    st = sorted({n['strength'] for n in q})
    if len(st) > 1:
        for w in (1, 3):
            a, b = [np.median([np.array(n['H'][w][:10]) - n['H'][w][0] for n in q if n['strength'] == k and n['H'][w] is not None], 0) for k in (st[0], st[-1])]
            print('   strong - soft, window', w, np.round(b - a).astype(int).tolist(), st)
