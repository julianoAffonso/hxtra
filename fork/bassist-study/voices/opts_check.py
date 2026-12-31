import sys, numpy as np, common as C, opts
sys.path.insert(0, C.NEW); sys.path.insert(0, C.NEW + '/learn')
import track as T
from div_eval import score
from mute_eval import damp
from click_eval import clicks
from concurrent.futures import ProcessPoolExecutor
TAGS = ('today', 'A', 'B')
def job(key):
    x, nts = T.get(key); x = np.asarray(x, float)[:len(x) // 48 * 48]; out = {}
    for tag in TAGS:
        B = opts.block(tag); d = {}; y = B.bass(x, 'hofner', dbg=d); o = score(x, nts, y / np.sqrt(np.mean(y ** 2)) * 10 ** (-27 / 20))
        st = np.nonzero(np.diff(d['ages']) < 0)[0] * 8; st = st[np.r_[True, np.diff(st) > 7200]]
        r = dict(n=o['n'], right=o['right'], foreign=o['foreign'])
        for band, floor, loud in ((600, -40, -25), (1500, -50, -35)): r[f'b{band}'] = sum(l > loud for _, l in clicks(y, floor, band))
        yz = B.bass(damp(x, st, 25.0), 'hofner'); e = np.array([10 * np.log10(np.mean(yz[a:a + 12000] ** 2) + 1e-9) for a in st if a + 12000 < len(yz)])
        r['mute'] = float(np.median(e[1::2]) - np.median(e[0::2])); r['peak'] = float(np.abs(y).max()); out[tag] = r
    return out
if __name__ == '__main__':
    with ProcessPoolExecutor(3) as ex: R = list(ex.map(job, list(T.takes())))
    for tag in TAGS:
        S = lambda k: sum(r[tag][k] for r in R)
        print(f"{tag:6s} right {100*S('right')/S('n'):.1f} invented {100*S('foreign')/S('n'):.1f} | loud bursts 600: {S('b600')} 1500: {S('b1500')} | damped {np.mean([r[tag]['mute'] for r in R]):.1f} dB | peak {max(r[tag]['peak'] for r in R):.3f}")
