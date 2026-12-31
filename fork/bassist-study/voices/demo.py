import os, json, glob, subprocess, numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
import common as C
from fractions import Fraction
FS = 48000; lufs = C.lufs_fn()
L = [('02_SS2-88-F_solo', 15.43901315192744)]
stem, t0 = L[0]; ev = [(0.0, .255, 48), (.261, .743, 48), (.99, 1.068, 53), (2.078, 1.027, 56), (3.091, .633, 51), (3.724, .435, 53), (4.162, .284, 53), (4.393, .441, 51), (4.835, .911, 56)]
DUR = 5.75
D = os.path.expanduser('~/Desktop/hxtra/local/bassist-refine/dl-guitarset-1230/pickup')
def fade(y, a=.004, b=.03):
    y = y.copy(); na, nb = int(a * FS), int(b * FS); y[:na] *= np.linspace(0, 1, na); y[-nb:] *= np.linspace(1, 0, nb); return y
g = C.wav(f'{D}/{stem}_mix.wav'); guitar = fade(g[int((t0 - .02) * FS): int((t0 + DUR) * FS)], .005, .08); guitar = np.r_[np.zeros(4800), guitar * 0.25 / np.abs(guitar).max()]
N = json.load(open(C.R + '/notes.json'))
import opts
T = C.wav(os.path.expanduser('~/Desktop/hxtra/local/bassist-compare/t1.wav')); T = T * 0.25 / np.abs(T).max(); seg = slice(int(6.5 * FS), int(12.5 * FS))
parts = []
for tag in ('today', 'A', 'B'): parts.append((f'{tag}, the line', opts.block(tag).bass(guitar, 'hofner')))
for tag in ('today', 'A', 'B'): parts.append((f'{tag}, the guitar take', fade(opts.block(tag).bass(T, 'hofner')[seg], .01, .1)))
ys = [y * 10 ** ((-22 - lufs(y)) / 20) for _, y in parts]; g_ = min(1.0, 0.89 / max(np.abs(y).max() for y in ys)); seq, t = [], 0.0
for (name, _), y in zip(parts, ys):
    print(f'{t:5.1f} s  {name}'); seq += [y * g_, np.zeros(FS // 2)]; t += (len(y) + FS // 2) / FS
z = np.concatenate(seq[:-1]); w = os.path.expanduser('~/Desktop/hxtra/local/bassist-hofner/hofner-opcoes.wav'); wavfile.write(w, FS, z.astype(np.float32))
out = os.path.expanduser('~/Downloads/hofner-opcoes.m4a')
subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-i', w, '-c:a', 'aac', '-b:a', '192k', out], check=True)
print(out, round(len(z) / FS, 1), 's', [round(float(lufs(y * g_)), 1) for y in ys])
