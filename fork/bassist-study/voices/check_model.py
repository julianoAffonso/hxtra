import sys, numpy as np, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) if '__file__' in dir() else '.')
import model as M, an, pj
os.environ['BASS_C'] = M.S + '/block/follow.c'
import block_c as B
for v in ('precision', 'jazz'):
    body = 0 if v == 'moog' else 5; P = M.params(v, body)
    for fb in (49.0, 82.4):
        t = np.arange(int(2 * M.FS)) / M.FS; g = 2 * fb
        x = sum(0.15 / h * np.sin(2 * np.pi * g * h * t + h) for h in range(1, 8)) * np.exp(-t / 1.5); x = np.r_[np.zeros(4800), x]
        y = B.bass(x, v, body=body)[4800:]
        for w in (1, 3):
            i, j = [int(q * M.FS) for q in M.WIN[w]]; H = an.fit(y[i:j], fb, 0, 30)[:10]
            m = pj.model(P, dict(f0=fb, strength=.5), w); e = (H - m) - np.median(H - m)
            print(v[:4], fb, w, ' '.join(f'{q:.0f}' for q in H - H.max()), '| model err', ' '.join(f'{q:.1f}' for q in e))
