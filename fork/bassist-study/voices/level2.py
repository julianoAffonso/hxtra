"""Equal loudness: every voice at Body 0, 5, 10 to the loudness today's Precision has at 5 (BS.1770, guitar takes): sets `body` and LEVEL in voices.py."""
import re, common as C, numpy as np, loud as L
from concurrent.futures import ProcessPoolExecutor
VV = ('precision', 'jazz')
def job(t):
    lufs = C.lufs_fn(); x = C.wav(t); x = x * 0.25 / np.abs(x).max()
    out = {'ref': lufs(C.load_block(C.OLD).bass(x, 'precision'))}
    B = C.load_block(C.NEW)
    for v in VV:
        for b in (0.0, 5.0, 10.0): out[v, b] = lufs(B.bass(x, v, body=b))
    return out
def measure():
    with ProcessPoolExecutor(3) as ex: r = list(ex.map(job, L.TAKES))
    return {k: float(np.mean([q['ref'] - q[k] for q in r])) for k in r[0] if k != 'ref'}
if __name__ == '__main__':
    d = measure(); p = C.NEW + '/voices.py'; src = open(p).read()
    import ast
    g = {}; exec(src[src.index('LEVEL = {'):].split('\n')[0], g); LEVEL = g['LEVEL']; new = dict(LEVEL)
    for v in VV:
        m = re.search(r'"%s": dict\(.*?body=([\d.]+)' % v, src, re.S); body = float(m.group(1)) * 10 ** (d[v, 5.0] / 20)
        src = src[:m.start(1)] + f'{body:.3f}' + src[m.end(1):]
        new[v] = tuple(round(float(LEVEL[v][i] + d[v, b] - d[v, 5.0]), 2) for i, b in enumerate((0.0, 5.0, 10.0)))
    src = re.sub(r'LEVEL = \{.*?\}', 'LEVEL = {' + ', '.join(f'"{v}": {new[v]}' for v in C.V_) + '}', src, count=1)
    open(p, 'w').write(src)
    d = measure(); print('left over, dB:', {f'{v} {int(b)}': round(x, 2) for (v, b), x in d.items()})
    print(new)
