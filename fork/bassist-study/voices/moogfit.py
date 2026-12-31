"""The Moog's far end (Body 10) moved a quarter of the way to the median of the three Garzul recordings, at most 3 dB a harmonic; Body 0, the approved sound, stays."""
import sys, os, glob, json, numpy as np
from scipy.io import wavfile
import model as M, an
def frames(tag, t0, t1, fb):
    fs, x = wavfile.read(glob.glob(f'{M.R}/wav/freesound/{tag}*.wav')[0]); x = x.astype(float); H = []
    for t in np.arange(t0, t1, 0.25):
        h = an.fit(x[int(t * fs):int((t + .25) * fs)], fb, 0, 30)[:10]; H.append(h - h.max())
    return np.median(H, axis=0)
T = [(frames('213655', .7, 2.0, 83.0), 83.0), (frames('213656', .7, 5.0, 65.6), 65.6), (frames('213900', .1, 8.0, 33.0), 33.0)]
P = M.params('moog', 0)
def ours(lo, hi, fb):
    r = 0.24 + 0.4 * np.clip((fb - 41) / 41, 0, 1); return lo + (hi - lo) * r
def far():
    import voices as V
    v = V.VOICE['moog']['far']; tilt = np.where(M.K >= 3, 1.44 * (M.K - 6) + 0.7 * V.VOICE['moog']['clear'], 0)
    return np.array(v['lo'], float), np.array(v['hi'], float), tilt
lo, hi, tilt = far()
def heard(lo, hi, fb): return ours(lo + tilt, hi + tilt, fb) + M.shape_db(P, M.K * fb)
def diffs(q, lo, hi):
    out = []
    for H, fb in q:
        o = heard(lo, hi, fb); m = M.K * fb < 2500; d = np.zeros(10); d[m] = (H - o)[m] - np.median((H - o)[m]); out.append(d)
    return np.median(out, axis=0)
move = lambda q: np.clip(0.25 * diffs(q, lo, hi), -3, 3)
def dist(t, lo_, hi_): H, fb = t; e = M.resid(H, heard(lo_, hi_, fb), fb); return float(np.sqrt(np.sum(e ** 2)))
before = [dist(t, lo, hi) for t in T]
after = []
for i, t in enumerate(T):
    d = move([q for j, q in enumerate(T) if j != i]); after.append(dist(t, lo + d, hi + d))
d = move(T)
print('leave one out, each recording:', [round(v, 1) for v in before], '->', [round(v, 1) for v in after])
print('move', np.round(d).astype(int).tolist())
new = dict(lo=np.round(lo + d - (d[0])).astype(int).tolist(), hi=np.round(hi + d - d[0]).astype(int).tolist())
print(new)
json.dump(dict(new, before=before, after=after), open(M.R + '/moog.json', 'w'))
