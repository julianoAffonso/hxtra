"""Per real note: f0, inharmonicity, harmonics 1..10 per window, envelope, attack. -> ../notes.json"""
import os, sys, re, json, glob
import numpy as np
from scipy.io import wavfile
from concurrent.futures import ProcessPoolExecutor
R = os.path.expanduser('~/Desktop/hxtra/local/bassist-voices'); FS = 48000
WIN = [(0.01, 0.11), (0.1, 0.3), (0.4, 0.7), (0.9, 1.4)]
PC = dict(c=0, db=1, d=2, eb=3, e=4, f=5, gb=6, g=7, ab=8, a=9, bb=10, b=11)
PC.update({'c#':1,'d#':3,'f#':6,'g#':8,'a#':10})

def env(x, ms=30):
    n = int(FS * ms / 1000); c = np.cumsum(np.r_[0, x.astype(float) ** 2])
    e = (c[n:] - c[:-n]) / n; return 10 * np.log10(np.maximum(e, 1e-12))       # e[i]: from sample i on

def onsets(x):
    e = env(x, 5); top = e.max(); i = int(np.argmax(e > top - 30)); return i

def f0_of(x, pc):
    """the period among the pitches of this name, by normalised autocorrelation; the shortest that is nearly as good as the best"""
    s = x[int(.12 * FS):int(.62 * FS)].astype(float); s = s - s.mean(); n = 1 << 17
    S = np.fft.rfft(s, n); r = np.fft.irfft(np.abs(S) ** 2)
    cand = []
    for midi in range(24, 72):
        if pc is not None and midi % 12 != pc: continue
        f = 440 * 2 ** ((midi - 69) / 12); lo, hi = int(FS / (f * 1.035)), int(FS / (f / 1.035)) + 1
        if hi >= len(s) // 2: continue
        k = lo + int(np.argmax(r[lo:hi])); v = r[k] / r[0] * len(s) / (len(s) - k)
        a, b, c = r[k - 1], r[k], r[k + 1]; d = 0.5 * (a - c) / (a - 2 * b + c + 1e-20)
        cand.append((f, v, FS / (k + d), midi))
    best = max(v for _, v, _, _ in cand)
    for f, v, fm, midi in sorted(cand, key=lambda c: -c[0]):
        if v > 0.8 * best: return fm, midi

def fit(seg, f0, B, K):
    """least squares of K partials (Hann weighted) -> dB amplitude"""
    n = len(seg); t = np.arange(n) / FS; w = np.sqrt(np.hanning(n))
    k = np.arange(1, K + 1); fk = k * f0 * np.sqrt(1 + B * k * k); k_ok = fk < 0.45 * FS
    ph = 2 * np.pi * np.outer(t, fk[k_ok]); M = np.c_[np.cos(ph), np.sin(ph), np.ones(n)]
    c = np.linalg.lstsq(M * w[:, None], seg * w, rcond=None)[0]; m = k_ok.sum()
    out = np.full(K, -200.0); out[:m] = 10 * np.log10(c[:m] ** 2 + c[m:2 * m] ** 2 + 1e-20); return out

def inharm(x, f0):
    """peaks of partials 1..12 in 0.1..0.7 s -> f0, B"""
    s = x[int(.1 * FS):int(.7 * FS)]; n = 1 << 19; S = np.abs(np.fft.rfft(s * np.hanning(len(s)), n)); df = FS / n
    f = f0; B = 0.0; ks, fs_, ws = [], [], []
    for k in range(1, 13):
        e = k * f * np.sqrt(1 + B * k * k); lo, hi = int((e - 0.25 * f0) / df), int((e + 0.25 * f0) / df)
        i = lo + int(np.argmax(S[lo:hi])); a, b, c = np.log(S[i - 1:i + 2] + 1e-20); d = 0.5 * (a - c) / (a - 2 * b + c + 1e-20)
        if 20 * np.log10(S[i] / S.max()) < -50 or i in (lo, hi - 1): continue
        ks.append(k); fs_.append((i + d) * df); ws.append(S[i] ** 0.5)
        if len(ks) >= 3:
            K_ = np.array(ks); y = (np.array(fs_) / K_) ** 2; W = np.array(ws)
            p = np.polyfit(K_ ** 2, y, 1, w=W); B = float(np.clip(p[0] / p[1], 0, 2e-3)); f = float(np.sqrt(p[1]))
    return (f, B) if len(ks) >= 3 and abs(12 * np.log2(f / f0)) < 0.4 else (f0, 0.0)

def one(job):
    voice, path, name, strength, rr = job
    fs, x = wavfile.read(path); x = x.astype(float)
    on = onsets(x); x = x[on:]
    m = re.match(r'([a-g][b#]?)', name); pc = PC[m.group(1)] if m else None
    f, midi = f0_of(x, pc)
    f0, B = inharm(x, f)
    e = env(x); pk = e[:int(.3 * FS)].max()
    e5 = env(x, 5); att = float(np.argmax(e5 > e5[:int(.3 * FS)].max() - 1.0) / FS)
    H, lev = [], []
    for a, b in WIN:
        i, j = int(a * FS), int(b * FS)
        seg = x[i:j]
        if j > len(x): H.append(None); lev.append(None); continue
        if (b - a) < 3.5 / f0: seg = x[i:i + int(3.5 / f0 * FS)]
        l = 10 * np.log10(np.mean(seg ** 2) + 1e-20)
        H.append(fit(seg, f0, B, 30).tolist() if l > pk - 40 else None); lev.append(float(l - pk))
    step = int(.02 * FS); curve = (e[::step] - pk)[:200].tolist()
    return dict(voice=voice, path=path, strength=strength, rr=rr, f0=f0, midi=midi, B=B, attack=att, H=H, lev=lev, env=curve, peak=float(pk))

def jobs():
    J = []
    for p in sorted(glob.glob(f'{R}/wav/*/*.wav')):
        d = os.path.basename(os.path.dirname(p)); b = os.path.basename(p)[:-4]
        if d == 'growlybass': n, v, rr = b.split('_'); J.append(('jazz', p, n, dict(pp=0, p=1, f=2, ff=3)[v] / 3, rr))
        elif d == 'meatbass': n, v, rr = b.split('_'); J.append(('acoustic', p, n, (int(v[2]) - 1) / 3, rr))
        elif d == 'black-and-blue-basses': _, n, v, rr = b.split('_'); J.append(('hofner', p, n, dict(p=0, mp=1, mf=2, f=3)[v] / 3, rr))
        elif d == 'swagbass': n, v, rr = b.split('_'); J.append(('hofner_swag', p, n, dict(p=0, f=.5, fff=1)[v], rr))
        elif d == 'pbass': n = b.rsplit('-', 1)[1]; J.append(('precision', p, n, 0.66, b.split('__')[0]))
        elif d == 'freesound': J.append(('moog', p, '', 0.66, b.split('__')[0]))
    for p in sorted(glob.glob(os.path.expanduser('~/Desktop/hxtra/local/suboct-real-bass/Bass.pizz.mf.sul[EA].*.wav'))):
        J.append(('iowa', p, None, 0.66, ''))
    return J

if __name__ == '__main__':
    J = [j for j in jobs() if j[0] != 'iowa']
    # the Iowa files hold many notes: cut them where a new pluck starts
    os.makedirs(f'{R}/wav/iowa', exist_ok=True)
    for j in jobs():
        if j[0] != 'iowa': continue
        fs, x = wavfile.read(j[1]); x = x.astype(float) / (32768 if x.dtype == np.int16 else 1)
        e = env(x, 20); top = e.max(); last = -10 * FS; k = 0
        for i in range(FS // 100, len(e), FS // 100):
            if e[i] > top - 25 and e[i] - e[i - FS // 20] > 15 and i - last > FS:
                last = i; o = f'{R}/wav/iowa/{os.path.basename(j[1])[:-4]}_{k}.wav'; wavfile.write(o, FS, x[max(0, i - FS // 50):i + 4 * FS].astype(np.float32)); J.append(('acoustic_iowa', o, '', .66, str(k))); k += 1
    with ProcessPoolExecutor(4) as ex: out = list(ex.map(one, J))
    json.dump(out, open(f'{R}/notes.json', 'w'))
    for v in sorted({o['voice'] for o in out}):
        q = [o for o in out if o['voice'] == v]
        print(v, len(q), 'f0', ' '.join(f"{f:.0f}" for f in sorted({round(o['f0']) for o in q})), 'B %.1e' % np.median([o['B'] for o in q]), 'attack %.0f ms' % (1000 * np.median([o['attack'] for o in q])),
              'lev', [round(float(np.median([o['lev'][i] for o in q if o['lev'][i] is not None])), 1) for i in range(4) if any(o['lev'][i] is not None for o in q)])
