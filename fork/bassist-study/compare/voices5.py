"""The five voices of the new Bassist on the unit, same passages. USB 5/6 in, USB 1/2 back. Edit buffer of the EMPTY slot 123 only; nothing saved."""
import os, sys, time, json, subprocess
sys.path[:0] = [os.path.expanduser('~/Desktop/hxtra/local/pr418-test')]
import numpy as np, h
h.SLOT = 123; HOME = 120; FS = 48000; D = os.path.dirname(os.path.abspath(__file__)) + '/'; O = D + (os.environ.get('OUT') or 'voices5/'); os.makedirs(O, exist_ok=True)
G = os.path.expanduser('~/Desktop/hxtra/local/bassist-refine/dl-guitarset-1230/pickup/00_Rock2-142-D_solo_mix.wav')
wav = lambda p: np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'f32le', '-ac', '1', '-ar', '48000', '-'], capture_output=True, check=True).stdout, 'float32')
def cut(p, a, b, peak=.25):
    w = wav(p)[int(a * FS):int(b * FS)].copy(); n = 2400; w[:240] *= np.linspace(0, 1, 240); w[-n:] *= np.linspace(1, 0, n); return w * peak / abs(w).max()
P = [('acordes', cut(D + 't1.wav', 0, 6)), ('batida', cut(D + 't2.wav', 0, 5)), ('bossa', cut(D + 't3.wav', 0, 5)), ('notas', cut(G, 11.1, 17.3)), ('notas fracas', cut(G, 11.1, 17.3) * 10 ** (-18 / 20))]
gap = np.zeros(FS // 2, 'float32'); at, x, n = {}, [], 0
for k, w in P: at[k] = (n, len(w)); x += [w, gap]; n += len(w) + len(gap)
x = np.concatenate(x).astype('float32'); np.save(O + 'input.npy', x); info = {'at': at}
if sys.argv[1:] == ['check']: print(len(x) / FS, {k: v[1] / FS for k, v in at.items()}); raise SystemExit
try:
    for i, v in enumerate(('precision', 'jazz', 'hofner', 'acoustic', 'moog')):
        rb = h.build([('m', 1, 383), ('k', 1, 0, i), ('w', .4)])
        with h.ctl() as c: dsp = c.ed.request(0x17)[83][0]
        time.sleep(1); y = h.play(x)
        if not np.any(y): raise SystemExit('only silence came back')
        np.save(O + v + '.npy', y[:, :2].astype('float32'))
        info[v] = {'read': rb, 'dsp': dsp, 'peak': float(abs(y).max()), 'db': {k: round(float(h.db(y[a:a + l])), 1) for k, (a, l) in at.items()}}; print(v, info[v], flush=True)
finally:
    with h.ctl() as c: c.select(HOME)
json.dump(info, open(O + 'info.json', 'w'), indent=1, default=str)
