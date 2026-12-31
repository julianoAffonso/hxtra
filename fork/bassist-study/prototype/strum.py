"""
Extra real strumming takes for the measures and the tour (audio stays outside the repository, in
SUBOCT_STRUM, default ~/Desktop/hxtra/local/suboct-real-strum; fetch_strum.py puts it there):
  6-string steel acoustic: GuitarSet comping takes, annotated (jams)
  12-string steel acoustic: Internet Archive items (CC0 / public domain), 14 s excerpts, NOT annotated:
  the strokes are the broadband onsets of the input itself (see `strokes`)
take(name) -> (x at peak 0.6, stroke times, notes for decay.spans_of)
"""
import os, sys, numpy as np
from scipy.io import wavfile
from scipy.signal import stft, find_peaks, butter, sosfilt
import warnings; warnings.simplefilter('ignore')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import real
FS = 48000
R = os.environ.get('SUBOCT_STRUM', os.path.expanduser('~/Desktop/hxtra/local/suboct-real-strum'))
SIX = {'s6_rock117': ('00_Rock3-117-Bb_comp', 0, 14), 's6_rock90': ('02_Rock1-90-C#_comp', 0, 14),
       's6_ss107': ('00_SS2-107-Ab_comp', 0, 14), 's6_rock142': ('01_Rock2-142-D_comp', 0, 14)}
TWELVE = {'s12_padayon': ('padayon.wav', 36, 50), 's12_dust': ('DustAndScratches.wav', 300, 314),
          's12_land': ('LandSeaAndAir.wav', 40, 54), 's12_padayon2': ('padayon.wav', 246, 260)}
class N:
    def __init__(s, t): s.sid, s.t, s.f0, s.end, s.b, s.amp = 0, t, 100., t + .1, 0., 1.
def strokes(x):
    """Broadband strum onsets of the input (a rise of many bins at once), >= 0.12 s apart."""
    _, t, Z = stft(x, FS, nperseg=4096, noverlap=4096 - 480)
    fr = np.fft.rfftfreq(4096, 1 / FS); S = np.log(np.abs(Z[(fr > 80) & (fr < 4000)]) + 1e-5)
    on = (np.maximum(np.diff(S, axis=1), 0) > 0.7).mean(0)
    p, _ = find_peaks(on, height=0.15, distance=12)
    return [float(q) for q in t[1:][p] - 0.04 if 0.1 < q < len(x) / FS - 0.4]
def take(name):
    if name in SIX:
        tr, a, b = SIX[name]; od = real.DIR; real.DIR = R + '/6string'
        try: x = real.mix(tr, a, b); nts = real.notes(tr, a, b, None)
        finally: real.DIR = od
        import measure as ms
        return x, ms._strokes(nts, len(x) / FS), nts
    f, a, b = TWELVE[name]
    fs, d = wavfile.read(R + '/cut12/' + name + '.wav'); x = d.astype(float) / 32768; x = x * (0.6 / np.max(np.abs(x))); ts = strokes(x)
    return x, ts, [N(t) for t in ts]
ALL = list(SIX) + list(TWELVE)
