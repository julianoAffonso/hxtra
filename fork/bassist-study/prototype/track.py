"""The note choice for the divider (version B): the lowest strong band of the guitar below `fc`, and how that note is then played.

  python -I track.py <set>:<take>     set = seen (the excerpts used so far) or new (the rest of the same recordings)

beta > 0 takes off what was already ringing before a stroke (so an old open string would not win). It did not help: a string
struck again rises too little, and strokes() finds fewer than half of the strokes. Off by default.
"""
import os, sys, warnings
warnings.simplefilter("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.signal import butter, lfilter, sosfilt
import chain as C, real, strum, study_lib as L
from bank_eval import bank
FS, FD, HOP = C.FS, C.FD, 6                                         # the choice is made once a millisecond
CENTRES = np.arange(76.0, 217.0, 20.0)

def strokes(x):
    """Pick attack: level above 300 Hz against its own recent past. Returns one flag per millisecond."""
    h = np.abs(sosfilt(butter(2, 300, "high", fs=FS, output="sos"), x))[: len(x) // 48 * 48].reshape(-1, 48).max(axis=1)
    f = s = 0.0; out = np.zeros(len(h), bool); wait = 0
    for i, v in enumerate(h):
        f = max(v, f * 0.93); s += (0.03 if f > s else 0.015) * (f - s); wait -= 1
        if wait <= 0 and f > 1.8 * s and f > 0.01: out[i] = True; wait = 60
    return out

def choose(a, on=None, thr=0.5, beta=0.0, tau=1500.0, keep=1.3, floor=0.15, wait=10):
    """a: band levels per millisecond (bands x time)."""
    k, n = a.shape; pre = np.zeros(k); sel = np.zeros(n, int); cur = 0; cand = 0; cnt = 0; dec = np.exp(-2 / tau)
    for i in range(n):
        if on is not None and on[i]: pre = a[:, max(0, i - 6)] ** 2
        pre = pre * dec
        e = a[:, i] ** 2; s = np.maximum(e - beta * pre, 0.0)
        s = np.sqrt(s if s.max() > floor ** 2 * e.max() else e)
        s[cur] *= keep
        q = int(np.argmax(s > thr * s.max()))
        while q + 1 < k and s[q + 1] > s[q]: q += 1
        cnt = cnt + 1 if q == cand else 0; cand = q
        if cnt >= wait: cur = q
        sel[i] = cur
    return sel

def pieces(x, fc=180.0, half=14.0, order=4):                     # 9, and 7 before, until 2026-12-24: slower to read the note
    x = x[: len(x) // 48 * 48]
    c, z = bank(C.crossover(x, fc, order), CENTRES, half, 2)
    p = np.exp(-1 / (0.004 * FD)); a = lfilter([1 - p], [1, -p], np.abs(z), axis=1)[:, ::HOP]
    return x, z, a, strokes(x)

def play(x, z, sel, comp=0.6, att_fc=120.0, hold=30.0, fade=12.0, side="both", a_ms=None, guard=False):
    """Sound: plain divider for the attack, the chosen bands after it (as div_eval.fast)."""
    n = z.shape[1]; w = np.zeros(z.shape); s = np.repeat(sel, HOP)[:n]
    t = np.arange(n)
    if side == "both":
        for d in (-1, 0, 1):
            j = s + d; m = (j >= 0) & (j < len(z)); w[j[m], t[m]] = 1.0
    else:                                                          # the band and, at most, the louder of its neighbours
        w[s, t] = 1.0
        if side == "louder":
            A = np.repeat(a_ms, HOP, axis=1)[:, :n]; g = lambda j: np.where((j >= 0) & (j < len(z)), A[np.clip(j, 0, len(z) - 1), t], -1.0)
            j = np.where(g(s - 1) > g(s + 1), s - 1, s + 1); w[j, t] = 1.0
    p = np.exp(-1 / (0.005 * FD)); w = lfilter([1 - p], [1, -p], w, axis=1)
    o = C.compress(np.sum(w * np.real(z), axis=0), comp); b = C.div(o, 0.2)
    u = C.compress(C.crossover(x, att_fc), comp); a = C.div(u)
    q = C.follow(np.abs(u), 1.0, 25.0); sl = C.follow(q, 25.0, 60.0); y = np.empty(n)
    H, F = int(hold * FD / 1000), int(fade * FD / 1000); left, v, sg, c, k = 0, 0.0, 1.0, 0.0, np.exp(-1 / (0.012 * FD))
    for i in range(n):
        c = k * c + a[i] * b[i]
        if guard and left and i % HOP == 0 and i and s[i] == s[i - 1] and H - left > 0.012 * FD and s[i] == s[max(0, i - int(0.08 * FD))]:
            left = 0                                               # the same note again: the guided side is already on it
        if left < H // 2 and q[i] > 1.6 * sl[i] and q[i] > 0.01: left = H
        if v >= 1.0 and left: sg = 1.0 if c >= 0 else -1.0
        v = min(1.0, v + 1 / (0.002 * FD)) if left else max(0.0, v - 1 / F); left = max(0, left - 1)
        y[i] = v * a[i] + (1 - v) * sg * b[i]
    return y, v * u + (1 - v) * o

def takes():
    """The recordings, split: what the study has used so far, and the rest of each."""
    from render import REAL
    t = {}
    for n, (tr, which, a, b) in REAL.items():
        if n != "A_string": t["seen:" + n] = ("seen", n)
    for n in strum.SIX: t["seen:" + n] = ("seen", n)
    for n in sorted({v[0] for v in REAL.values()}):
        b = max(v[3] for v in REAL.values() if v[0] == n); t["new:" + n] = (real.DIR, n, b)
    for tr, a, b in strum.SIX.values(): t["new:" + tr] = (strum.R + "/6string", tr, b)
    return t

def get(key):
    v = takes()[key]
    if v[0] == "seen":
        from study_pairs import load
        return load(v[1])
    od, real.DIR = real.DIR, v[0]
    try:
        x = real.mix(v[1], v[2], None); return x, real.notes(v[1], v[2], None, None)
    finally: real.DIR = od
