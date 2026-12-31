"""old (1.4) and new kernel in v14-level's simulator, against reference.c and level.c. python -I -B proof.py same|quiet|time [seconds]"""
import sys, os, ctypes, multiprocessing, time
H = os.path.expanduser("~"); V = H + "/Desktop/hxtra-worktrees/v14-level/tools"; R = H + "/Desktop/hxtra-worktrees/bassist-refine/tools/suboct"; L = H + "/Desktop/hxtra/local"; D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, V + "/sharc"); import sasm, ssim
sys.path.insert(0, R + "/learn"); os.chdir(R); import gs, numpy as np, corners
from scipy.io import wavfile
VOICES = ("precision", "jazz", "hofner", "acoustic", "moog")
I0, BI, BO = 0xB3000, 0xB8000, 0xB8100
def asm(path): s, sym = sasm.assemble(open(path).read().replace("BS_DM_BASE", "0xC0000").replace("BS_PM_BASE", "0x8C200"), "bass.asm"); return s, sym["CUSTOM_AMP_ENTRY"]
NEW = asm(V + "/suboct/block/bass_block.asm"); OLD = asm(D + "/old.asm")
class Block:
    def __init__(self, k, voice, sim=None, I=I0, words=540):
        if sim is None: sim = ssim.Sim(); sim.load(k[0])
        self.s, self.e, self.I, self.cyc = sim, k[1], I, []
        for q in range(words): sim.wr(I + q, 0 if q < 145 else 0x7FC01234)
        sim.wr(I + 5, VOICES.index(voice)); [sim.wr(I + 6 + i, ssim.f2b(float(v))) for i, v in enumerate((10.0, 5.0, 5.0, 0.0))]; sim.wr(I + 10, 1)
    def call(self, x, on=None):
        s = self.s
        for k in range(16): s.wr(BI + k, int(x[k]))
        for r, v in ((0x10, self.I), (0x11, BI), (0x12, BO), (0x13, 0xB4000)): s.set(r, v)
        c = s.cycles; s.call(self.e, limit=100000); self.cyc.append(s.cycles - c)
        return np.array([s.rd(BO + k) for k in range(16)], np.uint32)
def play(k, x, voice="precision", state=False):
    b = Block(k, voice); u = np.ascontiguousarray(x, np.float32).view(np.uint32); out = []; st = []
    for i in range(len(x) // 16):
        out.append(b.call(u[16 * i:16 * i + 16]))
        if state: st.append([ssim.b2f(b.s.rd(I0 + 517 + j)) for j in (7, 10)] + [b.s.rd(I0 + 517 + 21)])
    return np.concatenate(out).view(np.float32).astype(float), np.array(b.cyc), np.array(st)
def crun(so, x, voice):
    Lb = ctypes.CDLL(so); Lb.bass_size.restype = ctypes.c_ulong; F = ctypes.POINTER(ctypes.c_float); c = lambda a: a.ctypes.data_as(F)
    n = len(x) // 8; y = np.zeros(n * 8, np.float32); d = np.zeros((n, 4), np.float32); s = ctypes.create_string_buffer(Lb.bass_size()); q = gs.B.params(voice)
    Lb.bass_init(s); Lb.bass_run(s, c(q), c(x), c(y), c(d), n); return y.astype(float), d.astype(float)      # y as the kernel puts it out: eight samples late
def signals(seconds):
    """name -> 48 kHz float32 at its own level: P3's direct input, and two of the older GuitarSet takes"""
    out = {}
    base = L + "/guitartechs-audio/P3_music/P3_music/audio/directinput"
    for f in sorted(os.listdir(base)) + [L + "/suboct-real/00_SS1-68-E_comp_mix.wav", L + "/suboct-real/01_SS3-84-Bb_comp_mix.wav"]:
        p = f if f.startswith("/") else base + "/" + f; fs, d = wavfile.read(p); x = d.astype(float) / {np.int16: 32768.0, np.int32: 2147483648.0}.get(d.dtype.type, 1.0)
        if x.ndim > 1: x = x.mean(axis=1)
        if fs != 48000: x = gs.resample_poly(x, 48000 // 300, fs // 300)
        n = int(seconds * 48000) // 48 * 48; on = int(np.argmax(np.abs(x) > 0.1 * np.abs(x).max())); a = max(0, on - 4800); out[os.path.basename(p)[:-4]] = np.ascontiguousarray(x[a:a + n], np.float32)
    return out
def rel(a, b): return 20 * np.log10(np.std(a - b) / (np.std(b) + 1e-20) + 1e-12)
def job_same(a):
    name, x, voice, so_ref, so_lv = a
    o = play(OLD, x, voice); n = play(NEW, x, voice)
    ref = crun(so_ref, x, voice)[0]; lv = crun(so_lv, x, voice)[0]
    eng = not np.array_equal(ref, lv)
    return name, voice, eng, int((o[0].astype(np.float32).view(np.uint32) != n[0].astype(np.float32).view(np.uint32)).sum()), len(o[0]), o[1].mean(), o[1].max(), n[1].mean(), n[1].max()
def job_quiet(a):
    name, x, voice, gain, so_ref, so_lv = a
    z = np.ascontiguousarray(x * 10 ** (gain / 20) + corners.noise(len(x), "hiss", -80, 1), np.float32)
    o = play(OLD, z, voice); n = play(NEW, z, voice, state=True)
    ref = crun(so_ref, z, voice)[0]; lv, d = crun(so_lv, z, voice); m = len(n[0]); d = d[1::2][: len(n[2])]
    g_err = np.abs(20 * np.log10(n[2][:, 1] / d[:, 3])); p = d[:, 2] > 0; p_err = np.abs(20 * np.log10((n[2][p, 0] + 1e-30) / d[p, 2])) if p.any() else np.zeros(1)
    return name, voice, gain, rel(o[0], ref[:m]), rel(n[0], lv[:m]), rel(o[0], lv[:m]), g_err.max(), p_err.max(), d[:, 3].max(), int(n[2][:, 2].sum()), n[1].mean(), n[1].max()
def C():
    ref = gs.build("block/reference.c"); lv = gs.build("block/level.c", ["-DLV=3", "-DDBGL"]); return ref, lv
if __name__ == "__main__":
    mode = sys.argv[1]; secs = float(sys.argv[2]); so_ref, so_lv = C(); S = signals(secs)
    if mode == "time":
        t = time.time(); r = job_same((*next(iter(S.items())), "precision", so_ref, so_lv)); print(r, "%.0f s" % (time.time() - t)); sys.exit()
    names = list(S)
    if mode == "same": jobs = [(n, S[n], VOICES[i % 5], so_ref, so_lv) for i, n in enumerate(names)] + [(n, S[n], v, so_ref, so_lv) for n in names[1:2] for v in VOICES]
    else: jobs = [(n, S[n], VOICES[(i + j) % 5], g, so_ref, so_lv) for j, g in enumerate((-12, -24, -36)) for i, n in enumerate(names[::2])] + [(names[1], S[names[1]], v, -24, so_ref, so_lv) for v in VOICES]
    with multiprocessing.get_context("fork").Pool(4) as p:
        for r in p.imap(job_same if mode == "same" else job_quiet, jobs, chunksize=1):
            if mode == "same": print("%-28s %-9s stage engaged in C: %-5s samples differing old/new %d of %d | instr/call old %.0f max %d, new %.0f max %d" % r, flush=True)
            else: print("%-28s %-9s %+d dB | kernel vs C: today %.1f dB, with stage %.1f dB; (today's kernel vs level.c %.1f) | gain off %.4f dB, stroke level %.4f dB, gain up to %.1f, shut %d | instr mean %.0f max %d" % r, flush=True)
