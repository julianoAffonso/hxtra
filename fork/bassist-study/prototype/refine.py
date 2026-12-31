"""python -I refine.py [voice]: the block as it is (BASS_C: another C file), on every take with an annotation. Per annotated bass stroke (the lowest string
sounding, study_events): how late the right note is heard, whether it is right from 60 ms to the next stroke (1.5 s at most), how long a wrong one is heard, and how even the level is.
The truth is the annotation, not the block's own idea of a stroke.
"moves": the changes of note the bass was not already on at the annotated time (those it was on count 0 ms under "changed"); the exact note, no octave;
one never heard counts as the stroke's length, 300 ms at most."""
import os, sys, warnings
warnings.simplefilter("ignore"); D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import numpy as np, track as T, block_c as B, study_events as E
def rows(voice="precision", **k):
    out = []
    for key in T.takes():
        if key.startswith("seen:") and key != "seen:chords_E": continue          # the seen ones are excerpts of the new
        x, nts = T.get(key); part = [q for q in E.part_from_annotation(nts, len(x) / 48000) if q[0] >= 0]; d = {}; y = B.bass(x, voice, dbg=d, **k)
        w = 12 * np.log2(d["f0"] / 55); A = np.sqrt(np.convolve(y ** 2, np.ones(480) / 480, "same"))[::8][:len(w)]; full = np.percentile(A, 95); g = np.abs(x)
        prev = None
        for t, f, m, te in part:
            i = int(t * 6000); e = min(int(te * 6000), i + 1500); want = 12 * np.log2(2 * f / 55); new = prev is None or abs(prev - want) > .8; prev = want
            if e - i < 480 or e > len(w): continue
            z = slice(i, e); loud = A[z] > .25 * max(A[z].max(), .05 * full); d_ = np.abs(w[z] - want); right = (d_ < .8); octv = (np.abs(d_ - 12) < .8); hit = loud & (right | octv)
            body = slice(360, len(right)); ok = right[body][loud[body]].mean() if loud[body].any() else 0
            half = A[z] > .5 * A[z].max()
            exact = loud & right; moves = new and not d_[0] < .8; lat = np.argmax(exact) / 6 if exact.any() else min((e - i) / 6, 300)
            out.append(dict(take=key[4:], new=new, moves=moves, lat=lat, heard=bool(exact.any()), gap=te - t, first=np.argmax(hit) / 6 if hit.any() else np.nan, right=ok, silent=not loud[body].any(), wrong=(loud & ~right & ~octv).sum() / 6, half=np.argmax(half & right) / 6 if (half & right).any() else np.nan,
                            out=20 * np.log10(A[z].max() + 1e-6), inn=20 * np.log10(np.sqrt(np.mean(x[i * 8:i * 8 + 4800] ** 2)) + 1e-6), low=2 * f, t=t))
    return out
def tell(r, name=""):
    a = lambda k, s=None: np.array([q[k] for q in (s if s is not None else r)], float); new = [q for q in r if q["new"]]; old = [q for q in r if not q["new"]]; fast = [q for q in r if q["gap"] < .25]; slow = [q for q in r if q["gap"] >= .25]
    sp = np.median([np.std(a("out", [q for q in r if q["take"] == t]) - a("inn", [q for q in r if q["take"] == t])) for t in {q["take"] for q in r}]); so = np.median([np.std(a("out", [q for q in r if q["take"] == t])) for t in {q["take"] for q in r}])
    R = lambda s: 100 * np.mean(a("right", s) > .5); mv = [q for q in r if q["moves"]]
    moves = f" | moves {len(mv)}: ms median {np.median(a('lat', mv)):.0f}, p90 {np.percentile(a('lat', mv), 90):.0f}, never {sum(not q['heard'] for q in mv)}" if mv else ""
    print(f"{name:16s} n {len(r)} | right note {R(r):.1f} % (fast {R(fast):.1f}, slow {R(slow):.1f}, changed {R(new):.1f}) | heard after ms: changed {np.nanmedian(a('first', new)):.0f} (p90 {np.nanpercentile(a('first', new), 90):.0f}), same {np.nanmedian(a('first', old)):.0f}; to half level {np.nanmedian(a('half', new)):.0f} | wrong note ms/stroke {a('wrong').mean():.1f} | level spread {so:.1f} dB, against the guitar {sp:.1f}" + moves)
if __name__ == "__main__":
    r = rows(sys.argv[1] if len(sys.argv) > 1 else "precision"); tell(r, os.path.basename(os.environ.get("BASS_C", "bass.c")))
    for t in sorted({q["take"] for q in r}): tell([q for q in r if q["take"] == t], t[:16])
