import json, common as C, numpy as np
from concurrent.futures import ProcessPoolExecutor
lufs = C.lufs_fn()
TAKES = [C.os.path.expanduser(f'~/Desktop/hxtra/local/bassist-compare/t{i}.wav') for i in (1, 2, 3)] + sorted(C.glob.glob(C.os.path.expanduser('~/Desktop/hxtra/local/bassist-refine/dl-guitarset-1230/pickup/*.wav')))[5::31][:9]
def job(t):
    x = C.wav(t); x = x * 0.25 / np.abs(x).max(); out = {}
    for tag, d in (('old', C.OLD), ('new', C.NEW)):
        B = C.load_block(d)
        for v in C.V_:
            y = B.bass(x, v); out[tag + ':' + v] = (float(lufs(y)), float(np.abs(y).max() / 1.0))
    return out
if __name__ == '__main__':
    with ProcessPoolExecutor(3) as ex: r = list(ex.map(job, TAKES))
    for k in r[0]:
        d = np.array([q[k][0] for q in r]); ref = np.array([np.mean([q['old:' + v][0] for v in C.V_]) for q in r])
        print(f'{k:16s} mean {np.mean(d - ref):+.2f} dB (spread {np.min(d-ref):+.1f} {np.max(d-ref):+.1f}), peak {max(q[k][1] for q in r):.3f}')
