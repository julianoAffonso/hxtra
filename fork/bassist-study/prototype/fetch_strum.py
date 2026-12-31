"""
Fetch the extra real strumming takes (see strum.py). Nothing is stored in this repository: the audio goes to
the directory you name (default SUBOCT_STRUM or ~/Desktop/hxtra/local/suboct-real-strum). Plain HTTPS, the
library's own User-Agent, no login. Downloads are data, never run. Run with the isolated flag:

    python -I fetch_strum.py [directory]

6-string: GuitarSet (CC BY 4.0, https://zenodo.org/records/3371780), the members listed in strum.SIX, by range
requests like fetch_real.py (Zenodo sometimes answers 504: it retries).
12-string: Internet Archive items by the uploader "dan", 12-string acoustic, solo: Padayon (public domain mark),
dust and scratches and land sea and air (CC0). MP3 files, decoded with ffmpeg and cut to the excerpts of
strum.TWELVE. SOURCES.md in the directory names the licences; strum.py says what each excerpt is.
"""
import io
import os
import subprocess
import sys
import time
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fetch_real as fr   # noqa: E402
import strum              # noqa: E402

IA = {"padayon.wav": "https://archive.org/download/Padayon/padayon.mp3",
      "DustAndScratches.wav": "https://archive.org/download/DustAndScratches/DustAndScratches.mp3",
      "LandSeaAndAir.wav": "https://archive.org/download/LandSeaAndAir/LandSeaAndAir.mp3"}


def six(out):
    d = os.path.join(out, "6string")
    os.makedirs(d, exist_ok=True)
    for kind in ("jams", "mix"):
        for _ in range(5):
            try:
                zf = zipfile.ZipFile(io.BufferedReader(fr.RangeFile(fr.BASE % fr.ARCHIVES[kind]), buffer_size=1 << 20))
                names = {os.path.basename(n): n for n in zf.namelist()}
                for tr, _a, _b in strum.SIX.values():
                    w = fr.MEMBERS[kind] % tr
                    if not os.path.exists(os.path.join(d, w)):
                        with open(os.path.join(d, w), "wb") as fh:
                            fh.write(zf.read(names[w]))
                break
            except Exception as e:      # noqa: BLE001  (a gateway time-out: try again)
                print("retry", kind, e)
                time.sleep(20)


def twelve(out):
    d, cut = os.path.join(out, "wav12"), os.path.join(out, "cut12")
    os.makedirs(d, exist_ok=True)
    os.makedirs(cut, exist_ok=True)
    for wav, url in IA.items():
        dst = os.path.join(d, wav)
        if os.path.exists(dst):
            continue
        with urllib.request.urlopen(url) as r:
            data = r.read()
        mp3 = dst[:-4] + ".mp3"
        with open(mp3, "wb") as fh:
            fh.write(data)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mp3, "-ac", "1", "-ar", "48000", dst], check=True)
    for name, (wav, a, b) in strum.TWELVE.items():
        dst = os.path.join(cut, name + ".wav")
        if not os.path.exists(dst):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a), "-t", str(b - a), "-i", os.path.join(d, wav),
                            "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", dst], check=True)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else strum.R
    six(out)
    twelve(out)
