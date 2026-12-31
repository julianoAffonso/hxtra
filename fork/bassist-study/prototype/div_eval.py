"""python -I div_eval.py <take>: ways to keep the divider of chain.py (version B, the owner's choice) on the right note."""
import os, sys, warnings
warnings.simplefilter("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.signal import butter, lfilter, sosfilt
import chain as C, study_events as E, study_lib as L
from study_pairs import load
from chain_eval import strongest
from bank_eval import bank, grid
FS, FD = C.FS, C.FD

def tilt(u, f):
    """One more pole: the lowest string gains on the others."""
    p = np.exp(-2 * np.pi * f / FD); return lfilter([1 - p], [1, -p], u)

def gated(u, hyst=0.35, frac=0.65):
    """The divider, refusing a turn that comes much sooner than the last cycles did."""
    e = C.follow(np.abs(u), 0.5, 40.0); y = np.empty_like(u); sg, armed, prev, last, T = 1.0, True, 0.0, 0, FD / 110
    for i, v in enumerate(u):
        if v < -hyst * e[i]: armed = True
        if armed and prev <= 0 < v:
            d = i - last
            if d > frac * T:
                sg, armed, last = -sg, False, i
                if d < FD / 60: T += 0.3 * (d - T)
                else: T = FD / 110
            elif d > 0.4 * T: T *= 0.93                    # a real higher note gets through after a few cycles
        y[i] = sg * v; prev = v
    return y

def lowest(u, thr=0.4, wide=True, hold_ms=15, step=20, half=7, both=False):
    """The clock comes from the lowest band that holds a real partial; the sound is the divided signal around it."""
    c, z = bank(u, grid(76, step), half, 2); a = np.abs(z); k, n = a.shape
    es = lfilter([1 - np.exp(-1 / (0.004 * FD))], [1, -np.exp(-1 / (0.004 * FD))], a, axis=1)
    top = es.max(axis=0); sel = np.empty(n, int); cur, cnt = 0, 0
    for i in range(n):
        q = int(np.argmax(es[:, i] > thr * top[i]))
        while q + 1 < k and es[q + 1, i] > es[q, i]: q += 1   # climb to the peak it belongs to
        cnt = cnt + 1 if q != cur else 0
        if cnt > hold_ms * FD / 1000: cur, cnt = q, 0
        sel[i] = cur
    w = np.zeros((k, n)); 
    for d in ((-1, 0, 1) if wide else (0,)):
        j = sel + d; m = (j >= 0) & (j < k); w[j[m], np.nonzero(m)[0]] = 1.0
    p = np.exp(-1 / (0.005 * FD)); w = lfilter([1 - p], [1, -p], w, axis=1)
    b = np.sum(w * np.real(z), axis=0)
    return (C.div(b, 0.2), b) if both else C.div(b, 0.2)

def fast(u, thr=0.7, hold=30.0, fade=12.0, jump=1.6, even=0.0):
    """The plain divider plays the attack (no filter to wait for), the guided one takes over once its bands have filled."""
    a, (b, o) = C.div(u), lowest(u, thr, both=True); r = np.abs(u); q = C.follow(r, 1.0, 25.0); sl = C.follow(q, 25.0, 60.0)
    y = np.empty_like(u); H, F = int(hold * FD / 1000), int(fade * FD / 1000); left, w, sg, sw, c = 0, 0.0, 1.0, 1.0, 0.0
    k = np.exp(-1 / (0.012 * FD)); ks = np.exp(-1 / (0.002 * FD))
    for i in range(len(u)):
        c = k * c + a[i] * b[i]                            # do the two run with the same polarity just now?
        if left < H // 2 and q[i] > jump * sl[i] and q[i] > 0.01: left = H
        if w >= 1.0 and left: sg = 1.0 if c >= 0 else -1.0    # guided side silent: turn it unheard
        w = min(1.0, w + 1 / (0.002 * FD)) if left else max(0.0, w - 1 / F)
        left = max(0, left - 1)
        # the undivided note is the second harmonic of the bass: mixed in, it gives the even ones a divider lacks, without a click
        y[i] = w * a[i] + (1 - w) * sg * b[i] + even * (w * u[i] + (1 - w) * o[i])
    return y

V = {"B now": C.div, "low .7": lambda u: lowest(u, 0.7), "fast 20": lambda u: fast(u, hold=20), "fast 30": fast, "fast 40": lambda u: fast(u, hold=40), "fast 30 j1.2": lambda u: fast(u, jump=1.2), "fast 30 j1.6": lambda u: fast(u, jump=1.6)}

def score(x, nts, y):
    part = E.part_from_annotation(nts, len(x) / FS); o = dict(n=0, right=0, foreign=0, frames=0, good=0, bad=0, rise=[], lv=[])
    for t, f, m, te in part:
        d = lambda p, g: min(abs(12 * np.log2(p / g)), abs(12 * np.log2(p / g / 2)))
        snd = lambda a: [q.f0 / 2 for q in nts if q.t - 0.02 <= a and q.end > a - 0.1]
        p = strongest(y, t + 0.05, min(te, t + 0.25))
        if p is None: continue
        o["n"] += 1; o["right"] += d(p, f) < 0.6; o["foreign"] += not any(d(p, g) < 0.6 for g in snd(t + 0.15))
        for a in np.arange(t + 0.05, min(te, t + 1.0) - 0.12, 0.06):
            p = strongest(y, a, a + 0.12); s = snd(a + 0.06)
            if p is None or not s: continue
            o["frames"] += 1; o["good"] += d(p, f) < 0.8; o["bad"] += not any(d(p, g) < 0.8 for g in s)
        r = E.half_rise(y, t, min(te, t + 0.4)); 
        if r is not None and np.isfinite(r): o["rise"].append(r)
        o["lv"].append(L.level_db(y, t + 0.03, min(te, t + 0.2)))
    return o

if __name__ == "__main__":
    x, nts = load(sys.argv[1])
    if nts:
        u = C.compress(C.crossover(x[:len(x) // 8 * 8], 120.0), 0.6)
        for tag, fn in V.items():
            o = score(x, nts, L.normalise(C.up(fn(u), 900.0), -27.0))
            print("|".join(map(str, [sys.argv[1], tag, o["n"], o["right"], o["foreign"], o["frames"], o["good"], o["bad"], round(float(np.median(o["rise"])), 1), round(float(np.std(o["lv"])), 2)])), flush=True)
