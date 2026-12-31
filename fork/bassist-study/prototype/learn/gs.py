"""GuitarSet takes from one or more folders, their bass strokes, the block built from a C file, and the block-level measures.
A folder needs the mono audio (NN_..._comp_mix.wav / _solo_mix.wav from the pickup, or _mic.wav from the microphone, any sub-folder) and the
annotations (.jams beside them, or an annotation.zip in one of the folders; the zip may be named instead of a folder). Where two folders hold the
same recording the first one named wins. NN is the player. Nothing is downloaded; audio stays outside the repository."""
import os, sys, re, io, json, glob, zipfile, hashlib, subprocess, tempfile, ctypes, warnings
warnings.simplefilter("ignore")
D = os.path.dirname(os.path.abspath(__file__)); W = os.path.dirname(D); sys.path.insert(0, W)
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly, butter, sosfilt
import study_events as E, block_c as B
from real import Note
FS = 48000; BLOCK = W + "/block/"; NAME = re.compile(r"^(\d\d)_(.+)_(comp|solo)(_mix|_mic)?\.wav$")

def takes(folders, players=None, kind=None):
    """[(stem, player, kind, wav, jams source)], sorted."""
    jams, zips, wavs = {}, [], {}
    for f in folders:
        f = os.path.expanduser(f)
        if f.endswith(".zip"): zips.append(f); continue
        for p in glob.glob(f + "/**/*.jams", recursive=True): jams[os.path.basename(p)[:-5]] = p
        zips += glob.glob(f + "/**/annotation.zip", recursive=True)
        for p in glob.glob(f + "/**/*.wav", recursive=True):
            m = NAME.match(os.path.basename(p))
            if m: wavs.setdefault("%s_%s_%s" % m.group(1, 2, 3), (m.group(1), m.group(3), p))
    for z in zips:
        for n in zipfile.ZipFile(z).namelist():
            if n.endswith(".jams"): jams.setdefault(os.path.basename(n)[:-5], (z, n))
    return [(s, pl, k, w, jams[s]) for s, (pl, k, w) in sorted(wavs.items()) if s in jams and (players is None or pl in players) and (kind is None or k == kind)]

# ---- electric guitar: a DI wav and a MIDI file of the same name (as Guitar-TECHS records them, per string). Written without the set at hand: the
# file layout and the MIDI's timing (a tracker's notes come late) are to be checked against the audio before any number from it is believed.
def electric(folders, players=None, held="T3"):
    """[(stem, "T1".., "electric", wav, mid)]: every .mid with a .wav of the same stem (a leading or trailing "di"/"directinput" apart) under the folder
    of the same player ("P1".. anywhere in the path)."""
    key = lambda p: re.sub(r"(^|_)(di|directinput|midi)(?=_|$)", "", os.path.basename(p)[:-4].lower()).strip("_")
    who = lambda p: (re.findall(r"(?<![a-z0-9])[Pp]([1-9])(?![0-9])", p) or [None])[-1]
    wavs, mids = {}, []
    for f in folders:
        for p in glob.glob(os.path.expanduser(f) + "/**/*", recursive=True):
            low = p.lower()
            if low.endswith(".wav") and re.search(r"(^|[_/ ])(di|directinput)([_/ .])", low): wavs.setdefault((who(p), key(p)), p)
            elif low.endswith((".mid", ".midi")): mids.append(p)
    out = [("P%s_%s" % (who(m), key(m)), "T%s" % who(m), "electric", wavs[(who(m), key(m))], m) for m in mids if (who(m), key(m)) in wavs]
    return sorted(t for t in out if players is None or t[1] in players)

def midi_notes(path):
    """[Note] from a standard MIDI file: every note of every track and channel, tempo changes followed."""
    d = open(path, "rb").read(); assert d[:4] == b"MThd"; div = int.from_bytes(d[12:14], "big"); assert not div & 0x8000, "SMPTE time"
    p = 8 + int.from_bytes(d[4:8], "big"); ev = []; tempo = []
    def var(p):
        v = 0
        while True:
            v = v * 128 + (d[p] & 127); p += 1
            if not d[p - 1] & 128: return v, p
    track = 0
    while p + 8 <= len(d):
        size = int.from_bytes(d[p + 4:p + 8], "big"); kind = d[p:p + 4]; p += 8; end = p + size; tick = 0; status = 0
        while kind == b"MTrk" and p < end:
            dt, p = var(p); tick += dt
            if d[p] & 128: status = d[p]; p += 1
            if status == 0xFF:
                t = d[p]; n, p = var(p + 1)
                if t == 0x51: tempo.append((tick, int.from_bytes(d[p:p + n], "big")))
                p += n
            elif status in (0xF0, 0xF7): n, p = var(p); p += n
            else:
                hi = status & 0xF0
                if hi in (0x80, 0x90): ev.append((tick, track, status & 15, d[p], d[p + 1] if hi == 0x90 else 0))
                p += 1 if hi in (0xC0, 0xD0) else 2
        p = end; track += kind == b"MTrk"
    tempo.sort()
    def sec(tick):
        t = at = 0.0; us = 500000
        for k, v in tempo:
            if k >= tick: break
            t += (k - at) * us / div; at, us = k, v
        return (t + (tick - at) * us / div) * 1e-6
    on, out = {}, []
    for tick, tr, ch, note, vel in sorted(ev, key=lambda e: (e[0], e[4] > 0)):
        k = (tr, ch, note)
        if k in on: out.append(Note(tr * 16 + ch, on[k], 440 * 2 ** ((note - 69) / 12), sec(tick))); del on[k]
        if vel: on[k] = sec(tick)
    return sorted(out, key=lambda q: q.t)

# ---- 12-string, SIMULATED (no open annotated recordings): to a six-string take, for every annotated note, a second string is added, plucked 2-15 ms
# later, 2-8 dB under the take's level there: an octave up on the four low strings, a unison on the two high ones, 3-10 cents off. It is a plain
# additive pluck (12 partials), not a string beside its pair in one body. The right answer stays the lowest played string's own note.
def at_12(x, nts, seed=0):
    r = np.random.default_rng(seed); y = x.astype(np.float64).copy(); on = np.array([q.t for q in nts])
    for q in nts:
        a = int(q.t * FS); got = x[a:a + 3840]
        if len(got) < 960 or q.end - q.t < .03: continue
        f = q.f0 * (2 if q.sid < 4 else 1) * 2 ** (r.choice((-1, 1)) * r.uniform(3, 10) / 1200); start = a + int(r.uniform(.002, .015) * FS)
        n = min(int((q.end - q.t) * FS) + 960, len(x) - start)
        if n < 480: continue
        t = np.arange(n) / FS; s = np.zeros(n)
        for h in range(1, 13):
            if h * f > 6000: break
            s += abs(np.sin(np.pi * h * .15)) / h ** 1.2 * np.sin(2 * np.pi * h * f * t + r.uniform(0, 6.28)) * np.exp(-t * (1 + .4 * h) / 1.5)
        s *= np.minimum(1, t / .002) * np.minimum(1, (n / FS - t) / .02)
        level = np.sqrt(np.mean(got.astype(float) ** 2) / max(1, (np.abs(on - q.t) < .04).sum()))
        y[start:start + n] += s * level / (np.sqrt(np.mean(s[:3840] ** 2)) + 1e-12) * 10 ** (r.uniform(-8, -2) / 20)
    return np.ascontiguousarray(y * (0.6 / np.abs(y).max()), np.float32)

def load(take):
    """x (48 kHz, peak 0.6, a whole number of 48 samples), every annotated note, the bass strokes [(t, f1 of the bass, midi, t next)]."""
    stem, _, _, wav, src = take
    fs, d = wavfile.read(wav); x = d.astype(np.float64) / (32768.0 if d.dtype == np.int16 else 1.0)
    if x.ndim > 1: x = x.mean(axis=1)
    if fs != FS: x = resample_poly(x, FS // 300, fs // 300)
    x = np.ascontiguousarray((x * (0.6 / np.abs(x).max()))[: len(x) // 48 * 48], np.float32)
    if isinstance(src, str) and src.lower().endswith((".mid", ".midi")):
        nts = midi_notes(src)
        return x, nts, [q for q in E.part_from_annotation(nts, len(x) / FS) if q[0] >= 0]
    j = json.load(open(src)) if isinstance(src, str) else json.load(io.TextIOWrapper(zipfile.ZipFile(src[0]).open(src[1])))
    nts = sorted([Note(int(a["annotation_metadata"]["data_source"]), q["time"], 440 * 2 ** ((q["value"] - 69) / 12), q["time"] + q["duration"])
                  for a in j["annotations"] if a["namespace"] == "note_midi" for q in a["data"]], key=lambda q: q.t)
    return x, nts, [q for q in E.part_from_annotation(nts, len(x) / FS) if q[0] >= 0]

# ---- input level. The recordings' own level here is a peak of -4.4 dBFS; the gain is around that. The noise floor does not move with it.
NOISE = -80.0                        # dBFS rms, white: assumed, not measured on the unit
def at_level(x, part=(), gain=0.0, spread=None, noise=NOISE, seed=0):
    """x times `gain` dB, or with spread=(lo, hi) a gain of its own for each phrase (cut at the first stroke 4 s or more after the last cut; soft and hard
    strokes within a phrase stay as played), then the noise, then the converter's full scale."""
    g = np.full(len(x), 10 ** (gain / 20)); r = np.random.default_rng(seed)
    if spread:
        cuts = [0]
        for t, *_ in part:
            if int(t * FS) - cuts[-1] >= 4 * FS: cuts.append(int((t - .01) * FS))
        for a, b in zip(cuts, cuts[1:] + [len(x)]): g[a:b] = 10 ** (r.uniform(*spread) / 20)
        g = np.convolve(g, np.ones(240) / 240, "same")
    return np.ascontiguousarray(np.clip(x * g + r.normal(0, 10 ** (noise / 20), len(x)), -1, 1), np.float32)

def build(src, flags=()):
    """the shared library of a C file (name from its text and the switches)"""
    so = "%s/learn-%s.so" % (tempfile.gettempdir(), hashlib.md5((open(src).read() + " ".join(flags)).encode()).hexdigest()[:12])
    if not os.path.exists(so):
        subprocess.run(["clang", "-O2", "-ffp-contract=off", "-shared", *flags, "-o", so + ".%d" % os.getpid(), src], check=True); os.replace(so + ".%d" % os.getpid(), so)
    return so
_LIB = {}
def run(so, x, log=None):
    """y (the eight samples' delay taken off), dbg (f0, seconds since the stroke, level, mute) per 8 samples; log: array for the decisions"""
    if so not in _LIB: _LIB[so] = ctypes.CDLL(so); _LIB[so].bass_size.restype = ctypes.c_ulong
    L = _LIB[so]; F = ctypes.POINTER(ctypes.c_float); c = lambda a: a.ctypes.data_as(F)
    n = len(x) // 8; y = np.zeros(n * 8, np.float32); d = np.zeros((n, 4), np.float32); s = ctypes.create_string_buffer(L.bass_size()); q = B.params("precision")
    if log is not None: L.bass_log(c(log))
    L.bass_init(s); L.bass_run(s, c(q), c(x), c(y), c(d), n)
    if log is not None: L.bass_log(None)
    return np.r_[y[8:], np.zeros(8)].astype(float), d.astype(float)

# ---- measures, per take. `ref` = the reference's stroke positions, so that every version is judged on the same ones
def strokes_of(d): return np.nonzero(np.diff(d[:, 1]) < 0)[0] + 1
HP = {f: butter(6, f, "high", fs=FS, output="sos") for f in (1500, 600)}
def clicks(y, floor, band):
    r = np.sqrt(np.mean(y ** 2)) + 1e-12; h = sosfilt(HP[band], y); n = len(h) // 48; e = 20 * np.log10(np.sqrt(np.mean(h[:n * 48].reshape(n, 48) ** 2, axis=1)) / r + 1e-9); out = []
    for i in range(45, n - 45):
        if e[i] < floor or e[i] < e[i - 3:i + 4].max(): continue
        if e[i] - np.sort(np.r_[e[i - 43:i - 4], e[i + 5:i + 44]])[-3] > 6: out.append(float(e[i]))
    return out
def measures(x, nts, part, y, d, ref):
    """refine.py's per-stroke rows; start_eval's "another note first"; end_eval's late changes; final_eval's invented; click_eval."""
    w = 12 * np.log2(d[:, 0] / 55); A = np.sqrt(np.convolve(y ** 2, np.ones(480) / 480, "same"))[::8][: len(w)]; full = np.percentile(A, 95); R = {"rows": []}; prev = None
    for t, f, m, te in part:
        i = int(t * 6000); e = min(int(te * 6000), i + 1500); want = 12 * np.log2(2 * f / 55); new = prev is None or abs(prev - want) > .8; prev = want
        if e - i < 480 or e > len(w): continue
        z = slice(i, e); loud = A[z] > .25 * max(A[z].max(), .05 * full); d_ = np.abs(w[z] - want); right = d_ < .8; hit = loud & right
        ok = right[360:][loud[360:]].mean() if loud[360:].any() else 0
        R["rows"].append(dict(t=t, gap=te - t, right=bool(ok > .5), moves=bool(new and not d_[0] < .8), lat=float(np.argmax(hit) / 6 if hit.any() else min((e - i) / 6, 300)), heard=bool(hit.any()), wrong=float((loud & ~right & ~(np.abs(d_ - 12) < .8)).sum() / 6)))
    a = d[:, 2]; higher = lower = n = 0                                           # another note heard first
    for j in ref:
        e = j + 1200
        if e > len(w) or ((ref > j) & (ref < e - 200)).any(): continue
        end = np.median(w[j + 960:e]); pk = a[j:e].max()
        if pk < .05 * a.max(): continue
        loud = a[j:e] > .25 * pk; n += 1; higher += (loud & (w[j:e] > end + .8)).sum() / 6 > 15; lower += (loud & (w[j:e] < end - .8)).sum() / 6 > 15
    R["start"] = (int(n), int(higher), int(lower))
    a = d[::6, 2]; wm = w[::6]; g = d[::6, 1] * 1000; last = late = lateno = 0      # late changes of note
    for i in np.nonzero(np.abs(np.diff(wm)) > .55)[0]:
        held = i - last; last = i
        if held < 60 or g[i] < 120 or i + 6 >= len(wm) or a[i] < .03 * a.max(): continue
        q = wm[i + 3]; t = i / 1000; late += 1; lateno += not any(-.03 < t - n_.t < .2 and abs(12 * np.log2(n_.f0 / 55) - q) < .7 for n_ in nts)
    R["late"] = (int(late), int(lateno))
    fr = np.fft.rfftfreq(1 << 17, 1 / FS); mask = (fr > 60) & (fr < 230); my = (fr >= 36) & (fr <= 130); inv = tot = 0          # invented
    for t, f, _, te in part:
        seg = slice(int((t + .05) * FS), int(min(te, t + .25) * FS)); s = x[seg]; o = y[seg]
        if len(o) < 2400 or np.abs(o).max() < 1e-4: continue
        F = np.abs(np.fft.rfft(s * np.hanning(len(s)), 1 << 17))[mask]; gg = fr[mask]; k = np.nonzero((F[1:-1] > F[:-2]) & (F[1:-1] >= F[2:]) & (F[1:-1] > F.max() * 10 ** (-15 / 20)))[0] + 1
        O = np.abs(np.fft.rfft(o * np.hanning(len(o)), 1 << 17))[my]; p = fr[my][O.argmax()]; dd = lambda q: min(abs(12 * np.log2(p / q)), abs(12 * np.log2(2 * p / q)))
        tot += 1; inv += not (dd(2 * f) < .6 or dd(f) < .6 or (len(k) and min(dd(q) for q in gg[k]) < .6))
    R["invented"] = (int(inv), tot)
    loud_ = [np.sqrt(np.mean(y[int((t + .06) * FS):int(min(te, t + .25) * FS)] ** 2)) if min(te, t + .25) - t > .08 else np.nan for t, _, _, te in part]     # by input level
    on = strokes_of(d) / 6000
    R["level"] = dict(missed=int(sum(not ((on > t - .05) & (on < t + .1)).any() for t, *_ in part)), silent=int(sum(v < 10 ** (-50 / 20) for v in loud_ if v == v)), out=[float(20 * np.log10(v + 1e-9)) for v in loud_ if v == v], n=len(part))
    R["clicks"] = (sum(l > -25 for l in clicks(y, -40.0, 600)), sum(l > -35 for l in clicks(y, -50.0, 1500)))
    return R
