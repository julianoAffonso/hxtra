"""Bassist alone and behind the unit's own compressors, the same takes at four levels. USB 5/6 in, USB 1/2 back.
Only the edit buffer of the EMPTY slot 123; nothing is saved."""
import os, sys, time, json, subprocess
sys.path[:0] = [os.path.expanduser('~/Desktop/hxtra/local/pr418-test')]
import numpy as np, h, hx_ctl
h.SLOT = 123; HOME = 120; FS = 48000; D = os.path.dirname(os.path.abspath(__file__)) + '/'; O = D + 'comp/'; os.makedirs(O, exist_ok=True)
wav = lambda p: np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'f32le', '-ac', '1', '-ar', '48000', '-'], capture_output=True, check=True).stdout, 'float32')
at, x, n = {}, [], 0
for g in (0, -12, -24, -36):
    for name, f, s in (('strum', 't2.wav', 7), ('chords', 't1.wav', 5)):
        w = wav(D + f); w = w * (0.35 / abs(w).max()); w = w[:s * FS] * 10 ** (g / 20); at['%s %d' % (name, g)] = (n, len(w)); x += [w, np.zeros(FS, 'float32')]; n += len(w) + FS
at['nobody plays'] = (n, 3 * FS); x += [np.zeros(3 * FS, 'float32')]; x = np.concatenate(x)
def K(c, pid, *v): return [('m', c, pid)] + [('k', c, i, y) for i, y in v] + [('w', .4)]
B = lambda c: K(c, 383, (0, 0))
DEL = lambda c: K(c, 119, (0, -60.0), (1, 5), (2, 0.001), (3, 0.2), (5, 36.0)); LA = lambda c: K(c, 120, (0, 1.0), (1, 1.0), (5, 12.0)); RED = lambda c: K(c, 121, (0, 1.0), (2, 12.0))
KINDS = [('bassist', B(1)), ('deluxe+bassist', DEL(1) + B(2)), ('la+bassist', LA(1) + B(2)), ('red+bassist', RED(1) + B(2)), ('deluxe', DEL(1)), ('la', LA(1)), ('red', RED(1))]
info = {'at': at}
try:
    for name, steps in KINDS:
        rb = h.build(steps)
        with h.ctl() as c: dsp = c.ed.request(0x17)[83][0]
        time.sleep(1); y = h.play(x)
        if not np.any(y): raise SystemExit('only silence came back')
        np.save(O + name + '.npy', y[:, :2].astype('float32')); info[name] = {'read': rb, 'dsp': dsp, 'db': {k: round(float(h.db(y[a:a + l])), 1) for k, (a, l) in at.items()}}; print(name, info[name], flush=True)
finally:
    with h.ctl() as c: c.select(HOME)
np.save(O + 'input.npy', x); json.dump(info, open(O + 'info.json', 'w'), indent=1, default=str)
