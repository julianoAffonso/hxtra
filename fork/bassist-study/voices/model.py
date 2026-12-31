"""The voice tables as levels of harmonics, the distance to a real note, and the split. The rule was written here before any fit.

RULE. Real notes with a fundamental of 40..118 Hz (what the block plays). Per note and window (10-110, 100-300, 400-700, 900-1400 ms; weights 1, 1, 1, 0.5):
levels of harmonics 1..10 under 2.5 kHz, weighted by half of the A curve (roughly loud listening), both floored 40 dB under the real note's strongest,
the overall level taken out. distance = weighted RMS of the differences in dB. Every third pitch of each source is left out of the fit and judges it.
A new table is taken only if it is nearer on the unseen notes."""
import os, sys, json, numpy as np
from scipy.signal import freqz
R = os.path.expanduser('~/Desktop/hxtra/local/bassist-voices')
S = os.environ.get('MODEL_S') or os.path.expanduser('~/Desktop/hxtra-worktrees/bassist-hofner/tools/suboct'); sys.path.insert(0, S)
if os.environ.get('MODEL_S'): os.environ['BASS_C'] = S + '/block/follow.c'
FS, FD = 48000, 6000
WIN = [(0.01, 0.11), (0.1, 0.3), (0.4, 0.7), (0.9, 1.4)]; WW = [1, 1, 1, 0.5]
SRC = dict(precision=['precision'], jazz=['jazz'], hofner=['hofner', 'hofner_swag'], acoustic=['acoustic', 'acoustic_iowa'], moog=['moog'])
K = np.arange(1, 11)

def notes(voice):
    N = [n for n in json.load(open(R + '/notes.json')) if n['voice'] in SRC[voice] and 40 <= n['f0'] <= 118]
    for src in SRC[voice]:
        p = sorted({round(12 * np.log2(n['f0'] / 27.5)) for n in N if n['voice'] == src})
        for n in N:
            if n['voice'] == src: n['unseen'] = p.index(round(12 * np.log2(n['f0'] / 27.5))) % 3 == 1
    return N

def shape_db(P, f):
    """what the fixed filters of params P do to a tone at f Hz (body, box, tone, the linear step from 6 to 48 kHz)"""
    g = 0
    for q, rate in [(s, FD) for s in P['eq']] + [(s, FS) for s in P['out']]:
        _, h = freqz(q[:3], [1, q[3], q[4]], worN=2 * np.pi * f / rate); g = g + 20 * np.log10(np.abs(h) + 1e-12)
    return g + 40 * np.log10(np.abs(np.sinc(f / FD)) + 1e-12)

def params(voice, body):
    import block_c as B, voices as V
    q = B.params(voice, body).astype(float)
    if B.SRC.endswith('follow.c') and 'd1' in open(B.SRC).read(): q = q[:-1]          # the highs' fall, the extra word
    sec = lambda i, n: q[i:i + 5 * n].reshape(n, 5)
    i = 4 * 5 + 5; eq = sec(i, 3); out = sec(i + 15, 3)
    tail = q[-(7 + 8):]                                         # touch comp fill body two detune top, ft[4], fv[4]
    h = q[:-15][-50:].reshape(5, 10)                            # lo dh sn dc ds
    die = float(V.VOICE[voice].get('die', 0.0))
    extra = dict(dec=-die * np.maximum(np.arange(1, 11) - 2, 0), tau=-1.2) if die else {}
    return dict(**extra, eq=eq, out=out, lo=h[0], dh=h[1], sn=h[2], touch=tail[0])

def snapavg(a, b):
    t = np.linspace(a, b, 50); return float(np.mean(np.exp(-np.maximum(t - 0.006, 0) / 0.12)))

def model(P, note, w):
    f = note['f0']; r = 0.24 + 0.4 * np.clip((f - 41) / 41, 0, 1); hard = 2 * note['strength'] - 1
    h3 = (K >= 3).astype(float)
    return P['lo'] + P['dh'] * r + h3 * (P['sn'] * snapavg(*WIN[w]) + P['touch'] * hard) + shape_db(P, K * f)

def aw(f):
    f2 = f * f; ra = 12194**2 * f2 * f2 / ((f2 + 20.6**2) * np.sqrt((f2 + 107.7**2) * (f2 + 737.9**2)) * (f2 + 12194**2)); return 20 * np.log10(ra) + 2.0

def resid(real, ours, f0):
    """-> weighted differences, one per harmonic; their root sum of squares is the distance"""
    m = K * f0 < 2500; A = 0.5 * aw(K * f0)[m]; a = np.array(real[:10])[m] + A; b = ours[m] + A; fl = a.max() - 40
    a = np.maximum(a, fl); g = np.average(a - b, weights=np.clip((a - fl) / 40, 0.02, 1))
    for _ in range(3):
        c = np.maximum(b + g, fl); w = np.clip((np.maximum(a, c) - fl) / 40, 0, 1); g += np.sum(w * (a - c)) / w.sum()
    c = np.maximum(b + g, fl); w = np.clip((np.maximum(a, c) - fl) / 40, 0, 1)
    out = np.zeros(10); out[m] = (a - c) * np.sqrt(w / w.sum()); return out

def distance(P, N, windows=range(4)):
    """mean distance over notes, per window and register, and per harmonic the weighted mean signed difference (real - ours)"""
    d = {}
    for n in N:
        for w in windows:
            if n['H'][w] is None: continue
            e = resid(n['H'][w], model(P, n, w), n['f0']); d.setdefault((w, int(n['f0'] >= 62)), []).append(np.sqrt(np.sum(e ** 2)))
    per_w = {w: float(np.mean(d.get((w, 0), []) + d.get((w, 1), []))) for w in windows}
    reg = {r: float(np.mean(sum((v for (w, q), v in d.items() if q == r), []))) for r in (0, 1) if any(q == r for _, q in d)}
    tot = float(sum(per_w[w] * WW[w] for w in windows) / sum(WW[w] for w in windows))
    return tot, per_w, reg
