"""Precision and Jazz again. Sources: Precision = tim.kahn's old Fender P-Bass, fingers (main, weight 2) and pick (weight 1) - one bass; judges only: a fingered
Yamaha RBX (not known to be a P) and two notes of a Squier P. Jazz = Growlybass; judge only: cabled_mess's Squier Jazz (4 notes).
Variants of the block's law for harmonic h (dB), slow = 1 - exp(-t / tau):
  v0  lo + dh r + h>=3 (sn0 + 0.28 (h-3)) snap + touch hard                       (today's kernel)
  v1  a stroke brightness of its own per harmonic                                  (+9 words a voice)
  v2  v0 and a slow fall, one slope: -d (h-2) slow                                 (+1 word)
  v3  v0 and a slow fall per harmonic                                              (+9 words)
  v4  v1 and v3"""
import os, sys, json, numpy as np
from scipy.optimize import least_squares
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
import model as M
K = M.K; H = os.path.expanduser('~/Desktop/hxtra/local/bassist-hofner')
FIT = dict(precision=['pfinger', 'precision'], jazz=['jazz'])
WEIGHT = dict(pfinger=2.0, precision=1.0, jazz=1.0)
JUDGE = dict(precision=['yamaha', 'squierp'], jazz=['jazz2'])
ALL = json.load(open(M.R + '/notes.json')) + json.load(open(H + '/notes2.json'))
def notes(voice, srcs=None):
    N = [dict(n) for n in ALL if n['voice'] in (srcs or FIT[voice]) and 40 <= n['f0'] <= 118]
    p = sorted({round(12 * np.log2(n['f0'] / 27.5)) for n in N})
    for n in N: n['unseen'] = p.index(round(12 * np.log2(n['f0'] / 27.5))) % 3 == 1
    return N
def slowavg(a, b, tau):
    t = np.linspace(a, b, 50)
    if tau < 0: return float(np.mean(np.minimum(t / -tau, 1)))      # a straight ramp that ends at -tau s: no new curve in the DSP
    return float(np.mean(1 - np.exp(-t / tau)))
_model = M.model
def model(P, n, w):
    out = _model(P, n, w)
    if 'dec' in P: out = out + P['dec'] * slowavg(*M.WIN[w], P['tau'])
    return out
FL = [40, 40, 40, 40]      # how far under the strongest harmonic a harmonic still counts, per window
def resid(P, n, w, fl=None):
    real, ours, f0 = n['H'][w], model(P, n, w), n['f0']; d = (fl or FL)[w]
    m = K * f0 < 2500; A = 0.5 * M.aw(K * f0)[m]; a = np.array(real[:10])[m] + A; b = ours[m] + A; lo = a.max() - d
    a = np.maximum(a, lo); g = np.average(a - b, weights=np.clip((a - lo) / d, 0.02, 1))
    for _ in range(3):
        c = np.maximum(b + g, lo); W = np.clip((np.maximum(a, c) - lo) / d, 0, 1); g += np.sum(W * (a - c)) / W.sum()
    c = np.maximum(b + g, lo); W = np.clip((np.maximum(a, c) - lo) / d, 0, 1)
    out = np.zeros(10); out[m] = (a - c) * np.sqrt(W / W.sum()); return out
def distance(P, N):
    d = {}
    for n in N:
        for w in range(4):
            if n['H'][w] is not None: d.setdefault((w, int(n['f0'] >= 62), n['voice']), []).append(np.sqrt(np.sum(resid(P, n, w) ** 2)))
    def mean(sel):
        v = []; ww = 0
        for w in range(4):
            q = [x for k, l in d.items() if k[0] == w and sel(k) for x in l]
            if q: v.append(np.mean(q) * M.WW[w]); ww += M.WW[w]
        return float(sum(v) / ww) if ww else None
    r = dict(all=mean(lambda k: True), low=mean(lambda k: k[1] == 0), high=mean(lambda k: k[1] == 1))
    for w in range(4): r[f'w{w}'] = mean(lambda k, w=w: k[0] == w)
    r.update({s: mean(lambda k, s=s: k[2] == s) for s in {k[2] for k in d}}); return r
def base(voice):
    P = M.params(voice, 5); P['lo'] = np.maximum(P['lo'], -70); P['dh'] = np.maximum(P['lo'] + P['dh'], -70) - P['lo']; return P
def unpack(P, x, var, tau):
    v24, v64 = x[:10], x[10:20]; dh = (v64 - v24) / 0.4; touch = x[20]; z = x[21:]
    sn = np.r_[0, 0, z[0] + 0.28 * np.arange(8)]; dec = np.zeros(10); i = 1
    if var in ('v1', 'v4'): sn = np.r_[0, 0, z[1:9]]; i = 9
    if var == 'v2': dec = -z[i] * np.maximum(K - 2, 0)
    if var in ('v3', 'v4'): dec = np.r_[0, 0, -z[i:i + 8]]
    return dict(P, lo=v24 - 0.24 * dh, dh=dh, sn=sn, touch=touch, dec=dec, tau=tau)
def fit(voice, var, lam, tau, N=None, H2=3, H3=-4, over767=2.0, reg=5.0, decmax=20.0):
    P = base(voice); N = N or notes(voice); seen = [n for n in N if not n['unseen']]
    keys = [(n['voice'], n['f0'] >= 62) for n in seen]; cnt = {k: keys.count(k) for k in keys}
    mul = [np.sqrt(WEIGHT[k[0]] * len(seen) / len(cnt) / cnt[k]) for k in keys]
    s0 = float(P['sn'][2]); v24 = P['lo'] + 0.24 * P['dh']; v64 = P['lo'] + 0.64 * P['dh']; mv0 = v64 - v24
    y0 = np.r_[v24, np.zeros(10), P['touch'], s0]; lb = np.r_[np.full(10, -70.0), np.full(10, -reg), 0.5 * P['touch'], 0]
    ub = np.r_[np.minimum(v24[0] + 4, v24[0] + 4 - mv0), np.full(10, 5.0), max(P['touch'], 0.01), max(s0, .01)]
    # not brighter than what was heard: h5..h10 at most `over767` dB over the 767dbca5 tables
    ub[4:10] = np.minimum(ub[4:10], v24[4:] + over767); ub[14:20] = np.minimum(ub[14:20], 2.0)
    if var in ('v1', 'v4'): y0 = np.r_[y0, s0 + 0.28 * np.arange(8)]; lb = np.r_[lb, np.zeros(8)]; ub = np.r_[ub, s0 + 0.28 * np.arange(8) + 2]
    if var == 'v2': y0 = np.r_[y0, .5]; lb = np.r_[lb, 0]; ub = np.r_[ub, 3.0]
    if var in ('v3', 'v4'): y0 = np.r_[y0, np.full(8, 3.0)]; lb = np.r_[lb, np.zeros(8)]; ub = np.r_[ub, np.full(8, decmax)]
    full = lambda y: np.r_[y[:10], y[:10] + mv0 + y[10:20], y[20:]]
    def res(y):
        Q = unpack(P, full(y), var, tau); out = []
        for n, mu in zip(seen, mul):
            for w in range(4):
                if n['H'][w] is not None: out.append(mu * np.sqrt(M.WW[w]) * resid(Q, n, w))
        out = np.concatenate(out) / np.sqrt(sum(M.WW) * len(seen)); d = y[:10] - v24
        firm = []
        for fb in (38.0, 41.0, 43.5, 46.0, 55.0, 65.0, 82.0, 100.0):
            L = model(Q, dict(f0=fb, strength=.5), 1); firm.append(max(0, L[1] - L[0] - H2))
            if fb <= 46: firm.append(max(0, L[2] - L[0] - H3))
        x = full(y); over = np.maximum(x[:20] - np.r_[np.full(10, x[0] + 4), np.full(10, x[10] + 4)], 0)
        return np.r_[out, lam * (d - d[0]) / 20, lam * y[10:20] / max(8, reg), lam * (y[21:] - y0[21:]) / 8, lam * (y[20] - P['touch']) / 2, x[0] - v24[0], 0.4 * np.array(firm), 0.3 * over]
    lb = np.minimum(lb, ub - 1e-3)
    s = least_squares(res, np.clip(y0, lb, ub), bounds=(lb, ub), loss='soft_l1', f_scale=0.3, max_nfev=60)
    return unpack(P, full(s.x), var, tau), full(s.x)
def job(a):
    voice, var, tau = a; N = notes(voice)
    Q, x = fit(voice, var, 0.3, tau, N)
    un = [n for n in N if n['unseen']]; se = [n for n in N if not n['unseen']]; J = notes(voice, JUDGE[voice])
    return dict(voice=voice, var=var, tau=tau, x=x.tolist(), unseen=distance(Q, un), seen=distance(Q, se), judge=distance(Q, J), base=distance(base(voice), un), basej=distance(base(voice), J), n=(len(se), len(un)))
if __name__ == '__main__':
    J = [(v, var, t) for v in FIT for var in ('v0', 'v1', 'v2', 'v3', 'v4') for t in ((0.4,) if var in ('v0', 'v1') else (0.3, 0.7))]
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context('fork')) as ex: out = list(ex.map(job, J))
    json.dump(out, open(H + '/pj.json', 'w'))
    f = lambda d: ' '.join(f'{k}={d[k]:.1f}' for k in ('all', 'low', 'high', 'w0', 'w1', 'w2', 'w3') if d[k] is not None)
    for v in FIT:
        o = [r for r in out if r['voice'] == v]; print(v, 'notes', o[0]['n'], '767 unseen', f(o[0]['base']), '| judge', f"{o[0]['basej']['all']:.1f}", ' '.join(f'{s}={o[0]["base"][s]:.1f}' for s in FIT[v]))
        for r in o: print(f"  {r['var']} tau {r['tau']}: unseen {f(r['unseen'])} | judge {r['judge']['all']:.1f} | " + ' '.join(f'{s}={r["unseen"][s]:.1f}' for s in FIT[v]))
