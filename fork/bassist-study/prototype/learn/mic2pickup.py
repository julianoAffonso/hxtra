"""python -I mic2pickup.py PICKUP_FOLDER[,MORE] MIC_FOLDER OUT_FOLDER [--players 00,01,02,03,04]
GuitarSet's microphone takes made like its pickup mix: one linear filter, fitted (least squares, audio only, no annotation) on the recordings that
exist in both forms, applied to the microphone takes of the players named. The microphone hears the body's air resonance at every stroke, about
105 Hz, and the block reads it as a note; a pickup does not. OUT_FOLDER must be outside the repository."""
import argparse, glob, os, sys
from multiprocessing import Pool
import numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve, resample_poly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from gs import NAME, FS
N = 8192

def read(path):
    fs, d = wavfile.read(path); x = d.astype(np.float64) / (32768.0 if d.dtype == np.int16 else 1.0)
    if x.ndim > 1: x = x.mean(axis=1)
    return resample_poly(x, FS // 300, fs // 300) if fs != FS else x
def find(folders, suffix):
    out = {}
    for f in folders:
        for p in glob.glob(os.path.expanduser(f) + "/**/*.wav", recursive=True):
            m = NAME.match(os.path.basename(p))
            if m and m.group(4) == suffix: out.setdefault("%s_%s_%s" % m.group(1, 2, 3), p)
    return out
def spectra(a, b):
    w = np.hanning(N); C = np.zeros(N // 2 + 1, complex); A = np.zeros(N // 2 + 1)
    for i in range(0, min(len(a), len(b)) - N, N // 4):
        P = np.fft.rfft(a[i:i + N] * w); M = np.fft.rfft(b[i:i + N] * w); C += P * np.conj(M); A += np.abs(M) ** 2
    return C, A
def fit(pairs):
    C = sum(spectra(a, b)[0] for a, b in pairs); A = sum(spectra(a, b)[1] for a, b in pairs)
    return np.roll(np.fft.irfft(C / (A + 1e-3 * np.median(A))), N // 2) * np.hanning(N)      # centred: it delays N/2 samples, taken off below
def make(job):
    src, out, h = job; x = read(src); y = fftconvolve(x, h)[N // 2: N // 2 + len(x)]
    wavfile.write(out, FS, np.round(y * (0.6 * 32767 / np.abs(y).max())).astype(np.int16))

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("pickup"); a.add_argument("mic"); a.add_argument("out"); a.add_argument("--players", default="00,01,02,03,04"); o = a.parse_args()
    P = find(o.pickup.split(","), "_mix"); M = find([o.mic], "_mic"); both = sorted(set(P) & set(M)); assert both, "no recording in both forms"
    h = fit([(read(P[k]), read(M[k])) for k in both]); os.makedirs(o.out, exist_ok=True)
    jobs = [(p, os.path.join(o.out, os.path.basename(p)), h) for k, p in sorted(M.items()) if k[:2] in o.players.split(",")]
    with Pool(4) as pool: pool.map(make, jobs, chunksize=1)
    print(f"filter fitted on {len(both)} recordings; {len(jobs)} takes written")
