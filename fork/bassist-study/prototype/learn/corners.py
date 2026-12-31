"""Level candidates of block/level.c over every input level and hiss/hum level; idle noise with nobody playing; changes in mid-take.
python -I corners.py corners|idle|events [--only a,b] [--gains=..] [--six DIR ...]
The 12-string sources have no annotation: their reference is refpitch.py's, OURS, not a person's (about 90 % agreement where it keeps a stroke)."""
import os, sys, glob, pickle, argparse, multiprocessing
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); os.chdir(os.path.dirname(HERE))
from gs import takes, load, electric, build, run, strokes_of, measures, FS
from refpitch import reference
L = os.path.expanduser("~/Desktop/hxtra/local")
CANDS = {"reference": [], "const.001": ["-DLV=1", "-DTH=0.001f"], "const.0004": ["-DLV=1", "-DTH=0.0004f"], "peak": ["-DLV=2"], "auto": ["-DLV=3"],
         "knob+12": ["-DKNOB=12.0f"], "knob+24": ["-DKNOB=24.0f"], "auto+knob12": ["-DLV=3", "-DKNOB=12.0f"], "hold": ["-DHOLD=1"], "peak+hold": ["-DLV=2", "-DHOLD=1"]}
NOISES = [("hiss", -80), ("hiss", -70), ("hiss", -60), ("hiss", -50), ("hum", -70), ("hum", -60), ("hum", -50)]
GAINS = [12, 6, 0, -6, -12, -18, -24, -30, -36]

def noise(n, kind, db, seed=0):
    """RMS at db dBFS: white, or 60 Hz with its 2nd and 3rd (over -80 dBFS of white)"""
    r = np.random.default_rng(seed)
    if kind == "hiss": return r.normal(0, 10 ** (db / 20), n)
    t = np.arange(n) / FS; h = sum(a * np.sin(2 * np.pi * f * t + p) for f, a, p in ((60, 1, 0), (120, .5, 1), (180, .32, 2)))
    return h / h.std() * 10 ** (db / 20) + r.normal(0, 1e-4, n)

def mono(path, secs=None):
    fs, x = wavfile.read(path); x = x.astype(float) / (np.iinfo(x.dtype).max if x.dtype.kind == "i" else 1)
    if x.ndim > 1: x = x.mean(axis=1)
    if secs: x = x[: int(secs * fs)]
    return resample_poly(x, 160, 147) if fs == 44100 else x

class Note:
    def __init__(s, t, end, f0): s.t, s.end, s.f0 = t, end, f0

PICKUP = [L + "/guitarset-audio/pickup", L + "/suboct-real/annotation.zip"]
ELECTRIC, PLAYER = L + "/guitartechs-audio/P1_chords", "T1"

def sources(players=("04",), count=12, electrics=8, secs=40):
    """[(set, x, notes, strokes with a known note, every stroke)], x at the level it is to be called 0 dB: GuitarSet's pickup takes at a peak of
    0.6, the electric DI and the 12-string recordings at the level they were recorded"""
    out = []; ts = [t for t in takes(PICKUP, players) if t[2] == "comp"]
    for t in ts[:: max(len(ts) // count, 1)][:count]: x, nts, part = load(t); out.append(("six", x.astype(float), nts, part, part))
    es = electric([ELECTRIC], [PLAYER]) if electrics else []
    for t in es[:: max(len(es) // max(electrics, 1), 1)][:electrics]:
        x, nts, part = load(t); own = np.abs(mono(t[3])).max(); x = x.astype(float)[: secs * FS] * own / 0.6
        part = [p for p in part if p[3] < secs]; out.append(("elec", x, nts, part, part))
    for p in sorted(glob.glob(L + "/freesound-12string/*.wav")) + sorted(glob.glob(L + "/suboct-real-strum/cut12/*.wav")):
        x = mono(p, secs); ref = reference(x)
        every = [(t, (f or 110.0) / 2, 0, te) for t, te, f, _ in ref]; kept = [(t, f / 2, 0, te) for t, te, f, _ in ref if f]                          # a take's part holds the bass's pitch
        out.append(("twelve", x, [Note(t, te, 2 * f) for t, f, _, te in kept], kept, every))
    return out

def score(so, x, nts, kept, every, ref):
    y, d = run(so, x)
    R = measures(x, nts, every, y, d, ref)
    lv = lambda t, te: np.sqrt(np.mean(y[int((t + .06) * FS):int(min(te, t + .25) * FS)] ** 2)) if min(te, t + .25) - t > .08 else None
    loud = {t: (v is None or v >= 10 ** (-50 / 20)) for t, _, _, te in every for v in [lv(t, te)]}
    rows = measures(x, nts, kept, y, d, ref)["rows"] if kept else []
    return dict(silent=R["level"]["silent"], strokes=len(R["level"]["out"]), inv=R["invented"][0], tot=R["invented"][1], right=sum(r["right"] and loud[r["t"]] for r in rows), rows=len(rows),
                out=R["level"]["out"], lat=[r["lat"] for r in rows if r["moves"] and loud[r["t"]]], lateno=R["late"][1], clicks=R["clicks"])

def job(a):
    k, name, gain, kn = a; S = DATA[k]; kind, db = NOISES[kn]
    x = np.ascontiguousarray(np.clip(S[1] * 10 ** (gain / 20) + noise(len(S[1]), kind, db, k), -1, 1), np.float32)
    return (S[0], name, gain, kind, db), score(SO[name], x, S[2], S[3], S[4], REF[k])

def idle(a):
    """nobody plays, from plug-in: the bass's level after the first 3 s"""
    name, (kind, db) = a; x = np.ascontiguousarray(noise(20 * FS, kind, db, 7), np.float32); y, d = run(SO[name], x)
    def stat(z):
        e = np.sqrt(np.mean(z[: len(z) // 480 * 480].reshape(-1, 480) ** 2, axis=1))
        return float(20 * np.log10(e.max() + 1e-9)), float((e > 1e-3).mean())
    return name, kind, db, stat(y[:3 * FS]), stat(y[3 * FS:]), int((np.abs(np.diff(12 * np.log2(d[18000:, 0] / 55))) > .55).sum())

def events():
    """one long take: hot, a weak guitar (-24 dB), hot again, the volume knob rolled to -30 and back, 8 s of nobody, then soft playing (-24)"""
    ts = [load(t) for t in [t for t in takes(PICKUP, ["04"]) if t[2] == "comp"][::5][:5]]; x = []; part = []; segs = []; at = 0.0
    for label, (z, _, p), g in zip(["hot, from plug-in", "weak -24", "hot again", "knob to -30 and back", "after 8 s of nobody, -24"], ts[:5], [0, -24, 0, None, -24]):
        if label.startswith("after"): x.append(np.zeros(8 * FS)); at += 8
        n = len(z); gain = np.full(n, 10 ** ((g or 0) / 20))
        if g is None: u = np.linspace(0, 1, n); gain = 10 ** (-30 * np.clip(1.5 - 3 * np.abs(u - .5) * 1.0, 0, 1) / 20)
        x.append(z * gain); part += [(t + at, f, m, te + at) for t, f, m, te in p]; segs.append((label, at, at + n / FS)); at += n / FS
    return np.concatenate(x), part, segs

def ev(a):
    name, kn = a; kind, db = NOISES[kn]; x, part, segs = EV
    x = np.ascontiguousarray(np.clip(x + noise(len(x), kind, db, 3), -1, 1), np.float32); y, d = run(SO[name], x); out = []
    for label, a0, a1 in segs:
        q = [(t, te) for t, _, _, te in part if a0 <= t < a1 and min(te, t + .25) - t > .08]
        s = [np.sqrt(np.mean(y[int((t + .06) * FS):int(min(te, t + .25) * FS)] ** 2)) < 10 ** (-50 / 20) for t, te in q]
        early = [v for v, (t, _) in zip(s, q) if t < a0 + 2]
        out.append((label, int(sum(s)), len(s), int(sum(early)), len(early)))
    return name, kind, db, out

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what"); ap.add_argument("--only"); ap.add_argument("--gains"); ap.add_argument("--noises")
    ap.add_argument("--players", default="04"); ap.add_argument("--count", type=int, default=12); ap.add_argument("--electrics", type=int, default=8); ap.add_argument("--out"); ap.add_argument("--flags", default=""); a = ap.parse_args()
    names = a.only.split(",") if a.only else list(CANDS)
    SO = {n: build("block/level.c", CANDS[n] + a.flags.split()) for n in names}
    gains = [int(g) for g in a.gains.split(",")] if a.gains else GAINS
    kns = [int(g) for g in a.noises.split(",")] if a.noises else range(len(NOISES))
    pool_ = lambda f, j: multiprocessing.get_context("fork").Pool(4).map(f, j, chunksize=1)
    if a.what == "idle":
        for n, kind, db, first, rest, moves in pool_(idle, [(n, NOISES[k]) for n in names for k in kns]):
            print(f"{n:12s} {kind} {db}: first 3 s peak {first[0]:6.1f} dBFS ({100 * first[1]:3.0f} % over -60) | after: peak {rest[0]:6.1f} ({100 * rest[1]:3.0f} %), note changes {moves}")
    elif a.what == "events":
        EV = events()
        for n, kind, db, out in pool_(ev, [(n, k) for n in names for k in kns]):
            print(f"{n:12s} {kind} {db}: " + " | ".join(f"{l} {s}/{t} (first 2 s {e}/{et})" for l, s, t, e, et in out))
    else:
        DATA = sources(tuple(a.players.split(",")), a.count, a.electrics); ref0 = build("block/reference.c")
        REF = [strokes_of(run(ref0, np.ascontiguousarray(np.clip(S[1] + noise(len(S[1]), "hiss", -80, k), -1, 1), np.float32))[1]) for k, S in enumerate(DATA)]
        for s in sorted({S[0] for S in DATA}):
            q = [S for S in DATA if S[0] == s]; print(f"{s}: {len(q)} takes, {sum(len(S[4]) for S in q)} strokes, {sum(len(S[3]) for S in q)} with a known note", flush=True)
        res = {}
        for key, r in pool_(job, [(k, n, g, kn) for k in range(len(DATA)) for n in names for g in gains for kn in kns]):
            t = res.setdefault(key, dict(silent=0, strokes=0, inv=0, tot=0, right=0, rows=0, lateno=0, c6=0, c15=0, out=[], lat=[]))
            for f in ("silent", "strokes", "inv", "tot", "right", "rows", "lateno"): t[f] += r[f]
            t["c6"] += r["clicks"][0]; t["c15"] += r["clicks"][1]; t["out"] += r["out"]; t["lat"] += r["lat"]
        pickle.dump(res, open(a.out, "wb"))
