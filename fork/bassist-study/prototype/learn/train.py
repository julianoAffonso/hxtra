"""python -I train.py FOLDER... [--kind comp|solo] [--train 00,01,02,03] [--choose 04] [--flags=-DKREAD=4 ...] [--drop 7,8] [--rounds 2] [--ablate] [--out ../block/learned.c]
Trains the score of block/learned.c on every take of the train players and writes its table. The inputs come out of the C block itself.
--upto: for a block built with -DUNTIL. Round 1: the hand rule drives the block; each later round: the score just learned drives it (what it sees then is what it will see).
The penalty is chosen on the choose players. --drop: inputs held at weight 0. --ablate: take inputs away one by one and say what each was worth."""
import argparse, os, re, sys, shutil, tempfile
from multiprocessing import Pool
import numpy as np
from scipy.optimize import minimize
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from gs import *
NF = 13; NB = 8; REC = 1 + NB * NF + NB
NAMES = "level lower_neighbour upper_neighbour loudest_below rise rise_of_others reading-centre agrees_below agrees_above centre distance_to_held held_band reads_held".split()
TAUS = (5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100, 150, 250, 400, 700, 1000)

def rows(job):
    take, so, kread = job
    x, nts, part = load(take); log = np.zeros((len(x) // 48 + 8, REC), np.float32); run(so, x, log); step = log[:, 0]; k_ = int(np.nonzero(step[1:] > step[:-1])[0].max()) + 2 if len(step) > 1 else 0; log = log[:k_]
    at = np.arange(k_)                                              # one row per decision
    every = (len(x) // 8) / max(k_, 1) / 6.0                        # ms between decisions
    X, OK, WT, TAU, CH = [], [], [], [], []; prev = None
    for t, f, m, te in part:
        want = 12 * np.log2(2 * f / 55); ch = prev is None or abs(prev - want) > .8; prev = want
        end = max((q.end for q in nts if abs(q.t - t) < .05 and abs(q.f0 - 2 * f) < 1), default=te)
        dur = min(te, end) - t
        for n, tau in enumerate(TAUS):
            if tau / 1000 > dur: break
            i = int((t * 1000 + tau) / every)
            if i >= k_: break
            r = log[i]; feat = r[1:1 + NB * NF].reshape(NB, NF); rd = r[1 + NB * NF:]
            lv = feat[:, 0]; use = np.argsort(np.argsort(-lv, kind="stable")) < kread
            ok = use & (np.abs(rd - want) < .8)
            span = (TAUS[n + 1] - tau) if n + 1 < len(TAUS) else 300
            X.append(feat); OK.append(ok); WT.append(np.sqrt(span)); TAU.append(tau); CH.append(ch); 
    if not X: return None
    X = np.stack(X); USE = np.argsort(np.argsort(-X[:, :, 0], axis=1, kind="stable"), axis=1) < kread
    return X.astype(np.float32), np.stack(OK), USE, np.array(WT), np.array(TAU), np.array(CH)

def gather(pool, ts, so, kread):
    got = [g for g in pool.map(rows, [(t, so, kread) for t in ts], chunksize=1) if g is not None]
    return [np.concatenate([g[i] for g in got]) for i in range(6)]

def fit(d, l2, keep, upto=1000):
    X, OK, USE, WT = d[0], d[1], d[2], d[3]; m = OK.any(axis=1) & (d[4] <= upto); X, OK, USE, WT = X[m][:, :, keep].astype(np.float64), OK[m], USE[m], WT[m] / WT[m].sum()
    def f(w):
        s = np.where(USE, X @ w, -1e9); s -= s.max(1, keepdims=True); e = np.exp(s); P = e / e.sum(1, keepdims=True); pk = np.maximum((P * OK).sum(1), 1e-12)
        g = np.einsum("nb,nbi->i", (P - P * OK / pk[:, None]) * WT[:, None], X)
        return -(WT * np.log(pk)).sum() + l2 * w @ w, g + 2 * l2 * w
    r = minimize(f, np.zeros(len(keep)), jac=True, method="L-BFGS-B", options=dict(maxiter=300))
    w = np.zeros(NF); w[keep] = r.x; return w

def score(d, w, upto=60, changes=False):
    """share of decisions up to `upto` ms where the picked band reads the note; and per time"""
    X, OK, USE, WT, TAU, CH = d; pick = np.where(USE, X @ w, -1e9).argmax(1); hit = OK[np.arange(len(OK)), pick]
    m = (TAU <= upto) & (CH if changes else True)
    return float((hit * WT)[m].sum() / WT[m].sum()), {t: round(100 * float(hit[(TAU == t) & (CH if changes else True)].mean())) for t in TAUS if ((TAU == t) & (CH if changes else True)).any()}

def write(out, w):
    s = open(out).read()
    t = "/* table: begin (learn/train.py) */\nstatic const float LW[NF] = {%s};\n/* table: end */" % ", ".join("%.6gf" % v if v else "0" for v in w)
    s, n = re.subn(r"/\* table: begin.*?table: end \*/", lambda _: t, s, flags=re.S); assert n == 1; open(out, "w").write(s)

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("folders", nargs="+"); a.add_argument("--kind", default="comp"); a.add_argument("--train", default="00,01,02,03"); a.add_argument("--choose", default="04")
    a.add_argument("--flags", action="append", default=[]); a.add_argument("--drop", default=""); a.add_argument("--rounds", type=int, default=2); a.add_argument("--upto", type=int, default=1000, help="train and choose on decisions up to this many ms"); a.add_argument("--ablate", action="store_true"); a.add_argument("--out", default=BLOCK + "learned.c")
    o = a.parse_args(); train_p, choose_p = o.train.split(","), o.choose.split(",")
    assert "05" not in train_p + choose_p, "player 05 is held out"
    kind = None if o.kind == "both" else o.kind
    tr, ch = takes(o.folders, train_p, kind), takes(o.folders, choose_p, kind); assert tr and ch, ("no takes", len(tr), len(ch))
    kread = next((int(f.split("=")[1]) for f in o.flags if f.startswith("-DKREAD=")), 8)
    keep = [i for i in range(NF) if str(i) not in o.drop.split(",")]
    print(f"{len(tr)} takes of players {o.train}, {len(ch)} of {o.choose}; kind {o.kind}; {kread} bands read")
    tmp = tempfile.mkdtemp() + "/learned.c"; shutil.copy(o.out, tmp); data = None
    with Pool(4) as pool:
        for r in range(o.rounds):
            flags = ["-DLEARN_LOG"] + (["-DHAND"] if r == 0 else []) + o.flags; so = build(tmp, flags)
            new = gather(pool, tr, so, kread); data = new if data is None else [np.concatenate([p, q]) for p, q in zip(data, new)]
            chd = gather(pool, ch, so, kread)
            best = max(((score(chd, fit(data, l2, keep, o.upto), min(o.upto, 60))[0], l2) for l2 in (1e-5, 1e-4, 1e-3, 1e-2)))
            w = fit(data, best[1], keep, o.upto); write(tmp, w)
            print(f"round {r + 1}: {len(data[0])} decisions, penalty {best[1]:g}; choose players up to 60 ms {100 * best[0]:.1f} %, per ms {score(chd, w)[1]}")
            print(f"          changes of note only: {100 * score(chd, w, changes=True)[0]:.1f} %, per ms {score(chd, w, changes=True)[1]}")
        if o.ablate:
            left = list(keep)
            while len(left) > 2:
                trials = [(score(chd, fit(data, best[1], [j for j in left if j != i], o.upto))[0], i) for i in left]; sc, i = max(trials); left.remove(i)
                print(f"without {NAMES[i]:18s} ({i:2d}): {100 * sc:.1f} % with {len(left)} inputs")
    write(o.out, w)
    print("weights:", ", ".join(f"{n} {v:.2f}" for n, v in zip(NAMES, w) if v))
