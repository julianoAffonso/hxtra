"""precision-2 and jazz-2: real instrument, the version heard (767dbca5), the new one; a low line and a middle one; then a guitar take with both"""
import os, json, glob, subprocess, numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
from fractions import Fraction
import common as C
import pj
FS = 48000; lufs = C.lufs_fn(); N = pj.ALL
D = os.path.expanduser('~/Desktop/hxtra/local/bassist-refine/dl-guitarset-1230/pickup')
def fade(y, a=.004, b=.03):
    y = y.copy(); na, nb = int(a * FS), int(b * FS); y[:na] *= np.linspace(0, 1, na); y[-nb:] *= np.linspace(1, 0, nb); return y
def take(stem, t0, dur):
    g = C.wav(f'{D}/{stem}_mix.wav'); g = fade(g[int((t0 - .02) * FS): int((t0 + dur) * FS)], .005, .08); return np.r_[np.zeros(4800), g * 0.25 / np.abs(g).max()]
LOW = ('00_SS2-88-F_solo', 6.210849886621361, 4.4, [(0.0, 0.406, 49), (0.417, 0.662, 48), (1.081, 0.203, 46), (1.288, 0.267, 44), (1.786, 0.261, 46), (2.063, 0.644, 44), (2.729, 0.308, 43), (3.422, 0.604, 41), (4.027, 0.163, 41), (4.193, 0.151, 43)])
MID = ('02_SS2-88-F_solo', 15.43901315192744, 4.4, [(0.0, .255, 48), (.261, .743, 48), (.99, 1.068, 53), (2.078, 1.027, 56), (3.091, .633, 51), (3.724, .435, 53), (4.162, .2, 53)])
def shift(x, ratio):
    r = Fraction(1 / ratio).limit_denominator(400); return resample_poly(x, r.numerator, r.denominator)
def real(voice, ev, DUR):
    """the real instrument's own notes at the guitar's times, an octave down; each note the nearest sample, retuned"""
    out = np.zeros(int((DUR + .1) * FS)); used = []
    for i, (t, d, m) in enumerate(ev):
        f = 440 * 2 ** ((m - 12 - 69) / 12)
        src, st = dict(precision=('pfinger', None), jazz=('jazz', 2 / 3), hofner=('hofner', 2 / 3), acoustic=('acoustic', 2 / 3), moog=('moog', None))[voice]
        if voice == 'moog':
            p = glob.glob(C.R + '/wav/freesound/213655*.wav')[0]; f0 = 83.4; x = C.wav(p)[: int(2 * FS)]
        else:
            q = [n for n in N if n['voice'] == src and (st is None or abs(n['strength'] - st) < .05)]
            n = min(q, key=lambda n: abs(12 * np.log2(n['f0'] / f))); f0, x = n['f0'], C.wav(n['path'])
        e = np.abs(x); on = int(np.argmax(e > e.max() * 0.05)); x = x[max(0, on - 96):]
        y = shift(x, f / f0); used.append(round(12 * np.log2(f / f0), 1))
        end = ev[i + 1][0] if i + 1 < len(ev) else DUR
        y = fade(y[: int((end - t + .02) * FS)], .002, .03); a = int((t + .02) * FS); out[a:a + len(y)] += y[: len(out) - a]
    print(voice, 'retuned by semitones', used); return out
T = C.wav(os.path.expanduser('~/Desktop/hxtra/local/bassist-compare/t1.wav')); T = T * 0.25 / np.abs(T).max(); seg = slice(int(6.5 * FS), int(11.0 * FS))
O = C.load_block(os.path.expanduser('~/Desktop/hxtra/local/bassist-hofner/ref767/tools/suboct')); Nw = C.load_block(C.NEW)
for v in ('precision', 'jazz'):
    parts = []
    for name, (stem, t0, dur, ev) in (('low line', LOW), ('middle line', MID)):
        g = take(stem, t0, dur)
        parts += [(f'{name}: real instrument', real(v, ev, dur)), (f'{name}: the one you heard', O.bass(g, v)), (f'{name}: new', Nw.bass(g, v))]
    parts += [('guitar take: the one you heard', fade(O.bass(T, v)[seg], .01, .1)), ('guitar take: new', fade(Nw.bass(T, v)[seg], .01, .1))]
    ys = [y * 10 ** ((-22 - lufs(y)) / 20) for _, y in parts]; g_ = min(1.0, 0.89 / max(np.abs(y).max() for y in ys)); seq, t = [], 0.0
    for (name, _), y in zip(parts, ys):
        print(f'{t:5.1f} s  {name}'); seq += [y * g_, np.zeros(FS // 2)]; t += (len(y) + FS // 2) / FS
    z = np.concatenate(seq[:-1]); w = os.path.expanduser(f'~/Desktop/hxtra/local/bassist-hofner/{v}-2.wav'); wavfile.write(w, FS, z.astype(np.float32))
    out = os.path.expanduser(f'~/Downloads/{v}-2.m4a')
    subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-i', w, '-c:a', 'aac', '-b:a', '192k', out], check=True)
    print(v, out, f'{len(z)/FS:.1f} s, peak {np.abs(z).max():.2f}, lufs', [round(float(lufs(y * g_)), 1) for y in ys])
