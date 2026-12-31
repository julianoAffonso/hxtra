"""the first 30 ms, real notes against the block on guitar strokes. Per band, the level in the first 30 ms under the note's own level at 100-300 ms (dB);
rise = ms from 10 % to 70 % of the first 100 ms' envelope peak; above = energy share over 3 kHz (the block stops there)"""
import json, glob, numpy as np
from scipy.signal import butter, sosfiltfilt
import common as C, pj, model as M
FS = 48000
BANDS = [(30, 120), (120, 400), (400, 1000), (1000, 2800), (2800, 12000)]
SOS = [butter(4, b, 'band', fs=FS, output='sos') for b in BANDS]
def env(y): a = np.abs(y); k = int(.004 * FS); return np.sqrt(np.convolve(a * a, np.ones(k) / k, 'same'))
def measure(seg):
    e = env(seg[:int(.2 * FS)]); pk = e.max(); i = int(np.argmax(e > .1 * pk)); j = int(np.argmax(e > .7 * pk)); s = seg[max(0, i - int(.002 * FS)):]
    if len(s) < int(.3 * FS): return None
    ref = np.sqrt(np.mean(s[int(.1 * FS):int(.3 * FS)] ** 2)) + 1e-9
    return [20 * np.log10(np.sqrt(np.mean(sosfiltfilt(q, s[:int(.3 * FS)])[:int(.03 * FS)] ** 2)) / ref + 1e-6) for q in SOS] + [1000 * (j - i) / FS]
def show(tag, rows):
    r = np.median(np.array([q for q in rows if q is not None]), 0); print(f'{tag:28s}' + ' '.join(f'{x:6.0f}' for x in r[:5]) + f'   rise {r[5]:.0f} ms  (n {len(rows)})')
print('band Hz                      ' + ' '.join(f'{a}-{b}' for a, b in BANDS))
ALL = pj.ALL
for src in ('pfinger', 'precision', 'jazz', 'jazz2'):
    q = [n for n in ALL if n['voice'] == src and 40 <= n['f0'] <= 118]
    rows = []
    for n in q:
        x = C.wav(n['path']); e = env(x); i = int(np.argmax(e > .05 * e.max())); rows.append(measure(x[max(0, i - 480):i + FS]))
    show('real ' + src, rows)
takes = [C.wav(C.os.path.expanduser(f'~/Desktop/hxtra/local/bassist-compare/t{i}.wav')) for i in (1, 2)]
takes = [x * .25 / np.abs(x).max() for x in takes]
for v in ('precision', 'jazz'):
    B = C.load_block(C.NEW); rows = []
    for x in takes:
        d = {}; y = B.bass(x, v, dbg=d); st = np.nonzero(np.diff(d['ages']) < 0)[0] * 8; st = st[np.r_[True, np.diff(st) > int(.35 * FS)]]
        for k, a in enumerate(st):
            b = st[k + 1] if k + 1 < len(st) else len(y)
            if b - a > int(.35 * FS): rows.append(measure(y[a:a + FS]))
    show('ours ' + v, rows)
