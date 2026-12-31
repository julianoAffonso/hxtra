import json, numpy as np, common as C, loud as L, opts
from concurrent.futures import ProcessPoolExecutor
def job(t):
    lufs = C.lufs_fn(); x = C.wav(t); x = x * 0.25 / np.abs(x).max(); P = opts.block('today')
    ref = lufs(P.bass(x, 'precision'))
    return {(k, b): ref - lufs(opts.block(k).bass(x, 'hofner', body=b)) for k in 'AB' for b in (0.0, 5.0, 10.0)}
if __name__ == '__main__':
    with ProcessPoolExecutor(3) as ex: r = list(ex.map(job, L.TAKES))
    for k in 'AB':
        d = {b: float(np.mean([q[k, b] for q in r])) for b in (0.0, 5.0, 10.0)}
        opts.O_[k]['body_set'] = opts.O_[k]['body'] * 10 ** (d[5.0] / 20); opts.O_[k]['level'] = [round(d[b] - d[5.0], 2) for b in (0.0, 5.0, 10.0)]
        print(k, 'body %.3f' % opts.O_[k]['body_set'], 'LEVEL change', opts.O_[k]['level'])
    json.dump(opts.O_, open(C.os.path.expanduser('~/Desktop/hxtra/local/bassist-hofner/opts.json'), 'w'))
