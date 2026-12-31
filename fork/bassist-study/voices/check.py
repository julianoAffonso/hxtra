"""The same takes through today's tables and the new ones (block/follow.c): note path, notes read from the sound, clicks and bursts, damped strokes."""
import os, sys, types, json, numpy as np
import common as C
sys.path.insert(0, C.NEW); sys.path.insert(0, C.NEW + '/learn')
import track as T, gs
from div_eval import score
from mute_eval import damp
from click_eval import clicks
from concurrent.futures import ProcessPoolExecutor
VV = os.environ.get('VV', ' '.join(C.V_)).split()
def job(key):
    sys.path.insert(0, C.NEW)
    x, nts = T.get(key); x = np.asarray(x, float)[:len(x) // 48 * 48]; out = {}
    blocks = dict(old=C.load_block(C.OLD), new=C.load_block(C.NEW))
    for tag, B in blocks.items():
        for v in C.V_:
            if v not in VV: continue
            d = {}; y = B.bass(x, v, dbg=d); o = score(x, nts, y / np.sqrt(np.mean(y ** 2)) * 10 ** (-27 / 20))
            st = np.nonzero(np.diff(d['ages']) < 0)[0] * 8; st = st[np.r_[True, np.diff(st) > 7200]] if len(st) else st
            r = dict(n=o['n'], right=o['right'], foreign=o['foreign'], frames=o['frames'], good=o['good'], bad=o['bad'])
            for band, floor, loud in ((600, -40, -25), (1500, -50, -35)):
                c = clicks(y, floor, band); r[f'c{band}'] = len(c); r[f'b{band}'] = sum(l > loud for _, l in c)
            r['peak'] = float(np.abs(y).max()); r['path'] = [float(np.round(d['f0'], 3).sum()), float(d['gain'].sum()), float(d['ages'].sum())]
            z = damp(x, st, 25.0); yz = B.bass(z, v); e = np.array([10 * np.log10(np.mean(yz[a:a + 12000] ** 2) + 1e-9) for a in st if a + 12000 < len(yz)])
            r['mute'] = float(np.median(e[1::2]) - np.median(e[0::2])) if len(e) > 3 else None
            out[tag + ':' + v] = r
    return out, len(x) / 48000
if __name__ == '__main__':
    keys = list(T.takes())
    with ProcessPoolExecutor(3) as ex: res = list(ex.map(job, keys))
    print(len(keys), 'takes', round(sum(s for _, s in res)), 's')
    R = [r for r, _ in res]
    for v in VV:
        for tag in ('old', 'new'):
            q = [r[tag + ':' + v] for r in R]; S = lambda k: sum(a[k] for a in q)
            print(f"{v:9s} {tag}: right {100*S('right')/S('n'):.1f} % invented {100*S('foreign')/S('n'):.1f} % (frames {100*S('good')/S('frames'):.1f}/{100*S('bad')/S('frames'):.1f}) | clicks 600 {S('c600')} loud {S('b600')} | 1500 {S('c1500')} loud {S('b1500')} | damped {np.mean([a['mute'] for a in q if a['mute'] is not None]):.1f} dB | peak {max(a['peak'] for a in q):.3f}")
    print('same note path old/new:', all(np.allclose(r['old:' + v]['path'], r['new:' + v]['path']) for r in R for v in VV))
