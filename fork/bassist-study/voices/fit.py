"""Fit each voice's table to the real notes (seen only), judge on the unseen. -> ../fit.json"""
import sys, os, json, numpy as np
from scipy.optimize import least_squares
import model as M, voices as V
from concurrent.futures import ProcessPoolExecutor
K = M.K
import ast
H2, H3 = float(os.environ.get('H2', 3)), float(os.environ.get('H3', -4))
CAP = dict(dict(precision=9.0, jazz=9.0, hofner=9.0, acoustic=90.0), **ast.literal_eval(os.environ.get('CAP', '{}')))
REG = dict(precision=5.0, jazz=5.0, hofner=5.0, acoustic=float(os.environ.get('AREG', 8.0)))

def unpack(P, x):
    v24, v64, sn, touch = x[:10], x[10:20], np.r_[0, 0, x[20] + 0.28 * np.arange(8)], x[21]
    dh = (v64 - v24) / 0.4
    return dict(P, lo=v24 - 0.24 * dh, dh=dh, sn=sn, touch=touch)

def fit(voice, lam, N=None):
    body = 0 if voice == 'moog' else 5
    P = M.params(voice, body); P['lo'] = np.maximum(P['lo'], -70); hi = np.maximum(P['lo'] + P['dh'], -70); P['dh'] = hi - P['lo']
    N = N or M.notes(voice); seen = [n for n in N if not n.get('unseen')]
    sn0 = P['sn'][2:3]; x0 = np.r_[P['lo'] + 0.24 * P['dh'], P['lo'] + 0.64 * P['dh'], sn0, P['touch']]
    # each register, strength and source counts the same however many notes it has
    keys = [(n['voice'], n['f0'] >= 62) for n in seen]; cnt = {k: keys.count(k) for k in keys}
    mul = [np.sqrt(len(seen) / len(cnt) / cnt[k]) for k in keys]
    def res(x):
        Q = unpack(P, x); out = []
        for n, mu in zip(seen, mul):
            for w in range(4):
                if n['H'][w] is not None: out.append(mu * np.sqrt(M.WW[w]) * M.resid(n['H'][w], M.model(Q, n, w), n['f0']))
        out = np.concatenate(out) / np.sqrt(sum(M.WW) * len(seen))
        # held to today's table where the notes say little: levels, and how far the register moves them
        d = x[:20] - x0[:20]; reg = (x[10:20] - x[:10]) - (x0[10:20] - x0[:10])
        pri = np.r_[d[:10] - d[0], d[10:] - d[10]] / 20.0
        return np.r_[out, lam * pri, lam * reg / 8.0, lam * (x[20:21] - sn0) / 4.0, lam * (x[21:22] - x0[21]) / 2.0, x[0] - x0[0], x[10] - x0[10]]
    # limits, from what the owner refused: no harmonic more than 4 dB over the fundamental (a firm note); the register may move a harmonic 5 dB more or
    # less than it did (a colour that jumps at a change of note was heard as a wah); the stroke never opens more than it did (no sweep).
    # The variables are v24 and the register's move on top of today's.
    mv0 = x0[10:20] - x0[:10]
    full = lambda y: np.r_[y[:10], y[:10] + mv0 + y[10:20], y[20:]]
    y0 = np.r_[np.maximum(x0[:10], x0[0] - float(os.environ.get("START", 45 if voice == 'acoustic' else 90))), np.zeros(10), x0[20:]]
    top = np.minimum(x0[0] + 4.0, x0[0] + 4.0 - mv0)
    lb = np.r_[np.full(10, -90.0), np.full(10, -REG[voice]), 0.0, 0.5 * x0[21]]
    ub = np.r_[top - 1.0, np.full(10, 1.0), np.maximum(sn0, 0.01), max(x0[21], 0.01)]
    ub[10:20] = REG[voice]; ub[:10] = np.minimum(x0[0] + 4.0, x0[0] + 4.0 - mv0) 
    ub[4:10] = np.minimum(ub[4:10], x0[4:10] + CAP[voice]); ub[10:20][4:] = np.minimum(ub[10:20][4:], 2.0)
    hc = float(os.environ.get('HCAP', 99)); ub[6:10] = np.minimum(ub[6:10], x0[6:10] + hc) if voice in ('precision', 'jazz') else ub[6:10]
    def res2(y):
        x = full(y); over = np.maximum(x[:20] - np.r_[np.full(10, x0[0] + 4.0), np.full(10, x0[10] + 4.0)], 0)
        # a firm note, as the block sends it out (with body and tone): below 46 Hz the 3rd harmonic stays 4 dB under the fundamental, or the note reads
        # as a twelfth up; the 2nd at most 3 dB over it
        Q = unpack(P, x); firm = []
        for fb in (38.0, 41.0, 43.5, 46.0, 55.0, 65.0, 82.0, 100.0):
            L = M.model(Q, dict(f0=fb, strength=.5), 1); firm.append(max(0, L[1] - L[0] - H2))
            if fb <= 46: firm.append(max(0, L[2] - L[0] - H3))
        return np.r_[res(x), 0.3 * over, 0.4 * np.array(firm)]
    s = least_squares(res2, np.clip(y0, lb, ub), bounds=(lb, ub), loss='soft_l1', f_scale=0.3, max_nfev=int(os.environ.get("NFEV", 60)))
    xx = full(s.x); return unpack(P, xx), P, x0, xx, N

def cv(voice, lam):
    """within the seen notes: leave out every other pitch of each source in turn"""
    N = [n for n in M.notes(voice) if not n['unseen']]; score = []
    for half in (0, 1):
        q = []
        for n in N:
            p = sorted({round(12 * np.log2(m['f0'] / 27.5)) for m in N if m['voice'] == n['voice']})
            q.append(dict(n, unseen=p.index(round(12 * np.log2(n['f0'] / 27.5))) % 2 == half))
        Q = fit(voice, lam, q)[0]; score.append(M.distance(Q, [n for n in q if n['unseen']])[0])
    return float(np.mean(score))

def job(voice):
    lams = (0.2, 0.5, 1.0, 2.0)
    scores = {l: cv(voice, l) for l in lams}; lam = min(scores, key=scores.get)
    Q, P, x0, x, N = fit(voice, lam)
    un = [n for n in N if n['unseen']]; se = [n for n in N if not n['unseen']]
    return voice, dict(lam=lam, cv=scores, x0=x0.tolist(), x=x.tolist(), n=(len(se), len(un)),
                       unseen=[M.distance(P, un), M.distance(Q, un)], seen=[M.distance(P, se), M.distance(Q, se)])

if __name__ == '__main__':
    with ProcessPoolExecutor(3) as ex: out = dict(ex.map(job, ['precision', 'jazz', 'hofner', 'acoustic']))
    json.dump(out, open(M.R + '/fit.json', 'w'))
    for v, o in out.items():
        print(v, 'lam', o['lam'], 'notes', o['n'], 'seen %.1f -> %.1f' % (o['seen'][0][0], o['seen'][1][0]), 'unseen %.1f -> %.1f' % (o['unseen'][0][0], o['unseen'][1][0]))
        x, x0 = np.array(o['x']), np.array(o['x0'])
        for nm, a, b in (('v24', 0, 10), ('v64', 10, 20), ('sn3', 20, 21), ('touch', 21, 22)): print('  ', nm, 'was', np.round(x0[a:b]).astype(int).tolist(), 'now', np.round(x[a:b]).astype(int).tolist())
