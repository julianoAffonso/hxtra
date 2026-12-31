import os, sys, numpy as np, common as C
sys.path.insert(0, C.NEW); sys.path.insert(0, C.NEW + '/learn')
import track as T
from click_eval import clicks, HP
from scipy.signal import sosfilt
from concurrent.futures import ProcessPoolExecutor
def job(key):
    x, nts = T.get(key); x = np.asarray(x, float)[:len(x) // 48 * 48]; out = []
    Bo, Bn = C.load_block(C.OLD), C.load_block(C.NEW)
    for v in ('precision', 'jazz', 'acoustic'):
        do, dn = {}, {}; yo = Bo.bass(x, v, dbg=do); y = Bn.bass(x, v, dbg=dn)
        for t, l in clicks(y, -50, 1500):
            if l <= -35: continue
            i = int(t * 6000); f = dn['f0']; rel = lambda z: 20 * np.log10(np.sqrt(np.mean(sosfilt(HP[1500], z)[int(t * 48000):int(t * 48000) + 48] ** 2)) / np.sqrt(np.mean(z ** 2)) + 1e-9)
            jumps = np.nonzero(np.abs(np.diff(12 * np.log2(f))) > .5)[0]; j = (i - jumps[np.argmin(np.abs(jumps - i))]) / 6 if len(jumps) else 999
            out.append(f"{v} {key} t {t:.3f} new {l:.0f} old {rel(yo):.0f} | since stroke {1000*dn['ages'][i]:.0f} ms, from jump {j:.0f} ms, f {f[i]/2:.0f} Hz, A {20*np.log10(dn['A'][i]+1e-9):.0f}")
    return out
if __name__ == '__main__':
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(job, list(T.takes())):
            for l in r: print(l)
