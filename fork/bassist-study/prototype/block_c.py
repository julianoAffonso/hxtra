"""The block in C (block/bass.c) behind the study's interface: bass(x, voice, pre, dbg, body, tone, region). All knob conversions are here.
python -I block_c.py: compares it with voices.py on every voice.   A path to this file can be given wherever a voices.py is asked for."""
import ctypes, os, subprocess, sys, tempfile, hashlib
D_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D_)
import numpy as np
from scipy.signal import butter
import voices as V, track as T, chain as C
from voices import VOICE, BODY, LEVEL, DISPERSE, FS, FD, smooth
SRC = os.environ.get("BASS_C", D_ + "/block/bass.c"); LIB = tempfile.gettempdir() + "/bass-" + hashlib.md5(open(SRC, "rb").read()).hexdigest()[:10] + ".so"
if not os.path.exists(LIB): subprocess.run(["clang", "-O2", "-ffp-contract=off", "-shared", "-o", LIB + f".{os.getpid()}", SRC], check=True); os.replace(LIB + f".{os.getpid()}", LIB)
lib = ctypes.CDLL(LIB); lib.bass_size.restype = lib.bass_psize.restype = ctypes.c_ulong; F = ctypes.POINTER(ctypes.c_float)
def sec(s): return [[q[0], q[1], q[2], q[4], q[5]] for q in np.atleast_2d(s)]
def bell(f, db, q):
    A = 10 ** (db / 40); w = 2 * np.pi * f / FD; c, al = np.cos(w), np.sin(w) / (2 * q); return np.array([1 + al * A, -2 * c, 1 - al * A, 1 + al / A, -2 * c, 1 - al / A]) / (1 + al / A)
def params(voice, body=5.0, tone=5.0, region=10.0):
    """body, tone, region: 0 .. 10. Region: the highest guitar note that gets a bass, 0 = the open A (110 Hz), 13 semitones more at the top, 10 = no limit (the study)."""
    v = VOICE[voice]; far = v.get("far"); t = body / 10 if far else 0.0; mix = lambda k: (1 - t) * np.array(v[k], float) + t * np.array(far[k], float) if far else np.array(v[k], float); p = []
    p += sec(butter(2, 180.0, fs=FS, output="sos")) * 2 + sec(butter(4, 1500, fs=FS, output="sos")) + sec(butter(2, 55, "high", fs=FD, output="sos"))
    low, mid = (np.interp(body, (0.0, 5.0, 10.0), q) for q in zip(*BODY[voice])); lv = 10 ** (np.interp(body, (0.0, 5.0, 10.0), LEVEL[voice]) / 20)
    p += sec(butter(2, 30.0, "high", fs=FD, output="sos")) + sec(bell(95.0, low, 0.7)) + sec(bell(350.0, mid, 0.6)) + sec(butter(4, 2200, fs=FS, output="sos")) + sec(butter(2, float(mix("tone")) * 2 ** ((tone - 5) / 5), fs=FS, output="sos"))
    f = T.CENTRES; po = np.array([[np.exp((2 * np.pi * 14.0 * np.exp(1j * np.pi * a) + 2j * np.pi * q) / FD) for a in (0.75, 1.25)] for q in f]); g = 1 - po * np.exp(-2j * np.pi * f / FD)[:, None]
    lo, hi = (np.r_[mix(k), np.full(10 - len(mix(k)), -200.0)] for k in ("lo", "hi")); h = np.arange(1, 11); u = np.maximum(0, h - 2)
    ft, fv = zip(*v["fall"]); ft, fv = list(ft) + [1e6 + i for i in range(4 - len(ft))], list(fv) + [fv[-1]] * (4 - len(fv))
    p += [np.r_[float(voice != "moog"), np.zeros(7)], np.zeros(8), np.zeros(8), g.real, g.imag, po.real, po.imag, 12 * np.log2(f / 55.0), lo + np.where(h < 3, 0.0, 1.44 * (h - 6) + 0.7 * v["clear"]), hi - lo, 0.4 * (v["bright"] + 0.7 * u), np.cos(DISPERSE), np.sin(DISPERSE)]
    p += [[v["touch"], v["comp"], v["fill"], v["body"] * lv, t * far["two"] if far else 0.0, 2 ** (far["cents"] / 1200) - 1 if far else 0.0, 99.0 if region >= 10 else 12.5 + 1.3 * region], ft, fv]
    q = np.concatenate([np.ravel(z) for z in p]).astype(np.float32)
    if q.nbytes + 4 == lib.bass_psize(): q = np.r_[q, np.float32(v.get("die", 0.0))]          # follow.c's extra word; bass.c has none
    assert q.nbytes == lib.bass_psize(), (q.nbytes, lib.bass_psize()); return q
def bass(x, voice, pre=None, dbg=None, body=5.0, tone=5.0, region=10.0, **_):
    n = len(x) // 48 * 6; x = np.ascontiguousarray(x[:n * 8], np.float32); y = np.zeros(n * 8, np.float32); d = np.zeros((n, 4), np.float32); s = ctypes.create_string_buffer(lib.bass_size()); q = params(voice, body, tone, region); c = lambda a: a.ctypes.data_as(F)
    lib.bass_init(s); lib.bass_run(s, c(q), c(x), c(y), c(d), n)
    if dbg is not None: f, a, A, g = d.T.astype(float); dbg.update(f0=f, ages=a, A=A, gain=g)
    return np.r_[y[8:], np.zeros(8)].astype(float)                 # the block is eight samples late; the study is not
if __name__ == "__main__":
    print("state", lib.bass_size() // 4, "words, coefficients", lib.bass_psize() // 4)
    for k in ("seen:chords_E", "seen:s6_rock142", "new:00_SS1-68-E_comp"):
        x = T.get(k)[0]; pre = T.pieces(x, 180.0)
        for v in VOICE:
            a, b = {}, {}; y = V.bass(x, v, pre=pre, dbg=a); z = bass(x, v, dbg=b); n = min(len(y), len(z)); same = np.abs(12 * np.log2(a["f0"][:n // 8] / b["f0"][:n // 8])) < 0.3; e = y[:n] - z[:n]
            print(k[:22].ljust(22), v.ljust(9), "same note %.1f %%" % (100 * same.mean()), "strokes", int((np.diff(a["ages"]) < 0).sum()), int((np.diff(b["ages"]) < -1e-3).sum()), "difference %.0f dB" % (20 * np.log10(e.std() / y.std())), "level %+.2f dB" % (20 * np.log10(z.std() / y.std())), "nan" if np.isnan(z).any() else "")
