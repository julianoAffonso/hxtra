"""pic.py out.png a.wav b.wav ...  one column per file: 0-900 Hz spectrogram (43 ms Hann, zero-padded, 60 dB) over the waveform, RMS-matched.
Pure numpy + zlib (no plotting library). Label order = argument order."""
import sys, zlib, struct
import numpy as np
from scipy.io import wavfile
FS = 48000
def png(path, rgb):
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[i].tobytes() for i in range(h))
    def ch(t, d): c = struct.pack(">I", len(d)) + t + d; return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw, 6)) + ch(b"IEND", b""))
def fire(v):                                    # v 0..1 -> rgb (black, purple, red, yellow, white)
    stops = np.array([[0, 0, 0], [60, 0, 110], [200, 20, 60], [255, 160, 0], [255, 255, 160]], float); x = np.clip(v, 0, 1) * (len(stops) - 1)
    i = np.minimum(x.astype(int), len(stops) - 2); f = (x - i)[..., None]
    return (stops[i] * (1 - f) + stops[i + 1] * f).astype(np.uint8)
def spec(y, W=600, H=300, fmax=900.0, win=2048, nfft=8192, dr=60.0, ref=None):
    hop = max(1, (len(y) - win) // W); fr = np.arange(W) * hop
    w = np.hanning(win); kmax = int(fmax / FS * nfft)
    S = np.array([np.abs(np.fft.rfft(y[a:a + win] * w, nfft)[:kmax]) if a + win <= len(y) else np.zeros(kmax) for a in fr]).T
    return S
def column(y, ref, W=600, H=300, WH=90):
    S = spec(y, W); db = 20 * np.log10(S / ref + 1e-9); v = (db + 60) / 60
    img = fire(v[::-1])                                          # low frequencies at the bottom
    img = np.repeat(img, max(1, H // img.shape[0]), axis=0)[:H] if img.shape[0] < H else img[np.linspace(0, img.shape[0] - 1, H).astype(int)]
    wv = np.zeros((WH, W, 3), np.uint8); m = np.abs(y[:len(y) // W * W].reshape(W, -1)).max(axis=1); m = m / (np.abs(y).max() + 1e-9)
    for i, a in enumerate(m): k = int(a * WH / 2); wv[WH // 2 - k:WH // 2 + k + 1, i] = 255
    return np.vstack([img, wv])
if __name__ == "__main__":
    ys = []
    for f in sys.argv[2:]:
        y = wavfile.read(f)[1].astype(float); y = y / 32768.0 if y.dtype != float or np.abs(y).max() > 2 else y
        ys.append(y / (np.sqrt(np.mean(y ** 2)) + 1e-12))
    ref = max(np.abs(spec(y)).max() for y in ys)
    cols = [column(y, ref) for y in ys]
    png(sys.argv[1], np.hstack([np.pad(c, ((0, 0), (0, 3), (0, 0))) for c in cols]))
