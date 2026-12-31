"""python -I release.py FOLDER... [--kind comp|solo] [--train 00,01,02,03] [--choose 04] [--mode 1|2|3] [--rounds 3] [--out ../block/release.c]
Trains the "release now" score of block/release.c and writes its table. A question is right where the new reading is the lowest string of the
stroke that is sounding (from 30 ms before its annotated time, the annotation's lag); weighed by the delay it saves. It is wrong otherwise;
weighed by how long the wrong note would sound (up to 300 ms), more when the held note was the right one. Round 1: the hand rule drives the
block; later rounds: the score just learned drives it too. The threshold is chosen afterwards, at block level, with eval.py (-DTHR=...)."""
import argparse, os, re, sys, shutil, tempfile
from multiprocessing import Pool
import numpy as np
from scipy.optimize import minimize
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from gs import *
NR = 20; HID = 8; REC = 4 + NR; HIGH = 2.0

def rows(job):
    take, so, part_of, spread, twelve = job
    x, nts, part = load(take); h = sum(map(ord, take[0])) + len(take[0])
    if (h * 7919 % 100) < 100 * twelve: x = at_12(x, nts, seed=h)        # SIMULATED 12-string, a share of the takes
    if spread: x = at_level(x, part, spread=spread, seed=sum(map(ord, take[0])) + len(take[0]))
    log = np.zeros((len(x) // 48 + 8, REC), np.float32); run(so, x, log)
    r = log[: int(log[:, 0].sum())]; ms = np.arange(len(r)); X, Y, C = [], [], []
    for t, f, m, te in part:
        want = 12 * np.log2(2 * f / 55); end = max((q.end for q in nts if abs(q.t - t) < .05 and abs(q.f0 - 2 * f) < 1), default=te); stop = min(te - .03, end)
        for i in range(max(int(end * 1000), 0), min(int((te - .03) * 1000), len(r))):      # the tail: the note is over, no new stroke yet
            if r[i, 1] and not any(q.t - .03 <= i / 1000 < q.end and abs(12 * np.log2(q.f0 / 55) - r[i, 2]) < .8 for q in nts): X.append(r[i, 4:]); Y.append(False); C.append(100.0)
        a = max(int((t - .03) * 1000), 0); b = min(int(stop * 1000), len(r))
        for i in range(a, b):
            if not r[i, 1]: continue
            good = abs(r[i, 2] - want) < .8; had = abs(r[i, 3] - want) < .8
            if not good and not had and i - a < 60: cost = 10.0          # neither is right: a release only costs the second jump
            else: cost = min(b - i, 300)
            if good: cost = 100.0 if i - a < 150 else 50.0               # a late release: each ms it is put off is a ms of the wrong note
            elif had: cost *= 2
            if not good and r[i, 2] > want + .8: cost *= HIGH          # another note heard first, from above: the owner's complaint
            X.append(r[i, 4:]); Y.append(good); C.append(cost)
    if not X: return None
    X, Y, C = np.array(X, np.float32), np.array(Y, bool), np.array(C, np.float32)
    keep = Y | (np.random.default_rng(sum(map(ord, take[0]))).random(len(Y)) < part_of)      # of the many "no", a share, weighed up
    C[~Y] /= part_of
    return X[keep], Y[keep], C[keep]

def gather(pool, ts, so, part_of=1.0, spread=None, twelve=0.0):
    got = [g for g in pool.map(rows, [(t, so, part_of, spread, twelve) for t in ts], chunksize=1) if g is not None]
    return [np.concatenate([g[i] for g in got]) for i in range(3)]

def unpack(w): return w[: HID * (NR + 1)].reshape(HID, NR + 1), w[HID * (NR + 1):]
def logit(w, X):
    W_, V = unpack(w); H = np.tanh(X @ W_[:, :NR].T + W_[:, NR]); return H @ V[:HID] + V[HID], H
def loss(w, X, Y, C, l2):
    v, H = logit(w, X); W_, V = unpack(w); s = np.where(Y, 1.0, -1.0); z = s * v
    f = float(C @ np.logaddexp(0, -z)) + l2 * float(w @ w); dv = -C * s / (1 + np.exp(np.clip(z, -30, 30)))
    dH = dv[:, None] * V[:HID] * (1 - H ** 2); gW = np.c_[dH.T @ X, dH.sum(0)]; gV = np.r_[H.T @ dv, dv.sum()]
    return f, np.r_[gW.ravel(), gV] + 2 * l2 * w
def fit(data, l2=1e-4, seed=1):
    X, Y, C = data; X = X.astype(np.float64); C = C.astype(np.float64) / C.sum()
    w0 = np.random.default_rng(seed).normal(0, .2, HID * (NR + 1) + HID + 1)
    return minimize(loss, w0, args=(X, Y, C, l2), jac=True, method="L-BFGS-B", options=dict(maxiter=600)).x
def share(w, data):
    X, Y, C = data; v = logit(w, X.astype(np.float64))[0]; c = C / C.sum()
    return "cost on the wrong side %.1f %% (never releasing: %.1f, always: %.1f)" % (100 * c[(v > 0) != Y].sum(), 100 * c[Y].sum(), 100 * c[~Y].sum())

def write(out, w):
    W_, V = unpack(w); g = lambda a: ", ".join("%.6gf" % q if q else "0" for q in a)
    t = "/* table: begin (learn/release.py) */\nstatic const float RW[HID][NR + 1] = {%s};\nstatic const float RV[HID + 1] = {%s};\n/* table: end */" % (", ".join("{%s}" % g(r) for r in W_), g(V))
    s = open(out).read(); s, n = re.subn(r"/\* table: begin.*?table: end \*/", lambda _: t, s, flags=re.S); assert n == 1; open(out, "w").write(s)

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("folders", nargs="+"); a.add_argument("--kind", default="comp"); a.add_argument("--train", default="00,01,02,03"); a.add_argument("--choose", default="04")
    a.add_argument("--electric", nargs="*", default=[], help="Guitar-TECHS folders whose player T1 joins the training"); a.add_argument("--echoose", nargs="*", default=[], help="and whose player T2 joins the choosing"); a.add_argument("--flags", default="", help="switches for every build, e.g. -DLV=3"); a.add_argument("--twelve", type=float, default=0.0, help="share of the training takes turned into the SIMULATED 12-string"); a.add_argument("--levels", default="", help="LO,HI: each phrase of every take at a random gain of its own, in dB, over a fixed noise floor"); a.add_argument("--mode", type=int, default=1); a.add_argument("--rounds", type=int, default=3); a.add_argument("--out", default=BLOCK + "release.c")
    o = a.parse_args(); train_p, choose_p = o.train.split(","), o.choose.split(",")
    assert "05" not in train_p + choose_p, "player 05 is held out"
    kind = None if o.kind == "both" else o.kind; tr, ch = takes(o.folders, train_p, kind), takes(o.folders, choose_p, kind)
    tr += electric(o.electric, ["T1"]) if o.electric else []; ch += electric(o.echoose, ["T2"]) if o.echoose else []; assert tr and ch, ("no takes", len(tr), len(ch))
    part_of = min(1.0, 16.0 / len(tr))                       # about as many questions from 120 takes as from 16
    print(f"{len(tr)} takes of players {o.train}, {len(ch)} of {o.choose}; kind {o.kind}; mode {o.mode}")
    tmp = tempfile.mkdtemp() + "/release.c"; shutil.copy(o.out, tmp); data = None
    spread = tuple(float(v) for v in o.levels.split(",")) if o.levels else None
    with Pool(4) as pool:
        for r in range(o.rounds):
            so = build(tmp, ["-DREL_LOG", "-DMODE=%d" % (0 if r == 0 else o.mode)] + o.flags.split()); new = gather(pool, tr, so, part_of, spread, o.twelve)
            data = new if data is None else [np.concatenate([p, q]) for p, q in zip(data, new)]
            w = fit(data); write(tmp, w); chd = gather(pool, ch, so, spread=spread)
            print(f"round {r + 1}: {len(data[1])} questions ({100 * data[1].mean():.0f} % right to release); choose players: {share(w, chd)}")
    write(o.out, w)
