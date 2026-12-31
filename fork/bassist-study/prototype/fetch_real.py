"""
Fetch the real guitar recordings the prototype is measured and demonstrated
on. Nothing is stored in this repository: the audio goes to a directory you
name (git-ignored, outside the repo by default) together with SOURCES.md.

Source: GuitarSet (Q. Xi, R. Bittner, J. Pauwels, X. Ye, J. P. Bello, ISMIR
2018), https://zenodo.org/records/3371780, licence CC BY 4.0. A steel-string
acoustic guitar with a hexaphonic pickup: one signal per string
(`audio_hex-pickup_debleeded`), their mono mix (`audio_mono-pickup_mix`) and
note annotations per string (`annotation`, JAMS).

The archives are 0.7 and 3.6 GB; only the members listed in TRACKS are read,
with HTTP range requests on the zip files (plain HTTPS, the library's own
User-Agent). Run with the isolated flag, since it handles downloaded data:

    python -I fetch_real.py <directory>
"""

import io
import os
import sys
import urllib.request
import zipfile

BASE = "https://zenodo.org/api/records/3371780/files/%s/content"
ARCHIVES = {
    "mix": "audio_mono-pickup_mix.zip",
    "hex": "audio_hex-pickup_debleeded.zip",
    "jams": "annotation.zip",
}
# GuitarSet track ids: player_style-tempo-key_mode
TRACKS = [
    "00_SS1-68-E_comp",       # slow, key of E: open low strings, chords
    "00_Rock1-130-A_comp",    # strummed, key of A
    "00_BN1-129-Eb_comp",     # bossa nova: thumb bass with chords
    "01_SS3-84-Bb_comp",      # slow comping, another player
    "00_BN3-154-E_comp",      # bossa nova in E, faster
]
MEMBERS = {"mix": "%s_mix.wav", "hex": "%s_hex_cln.wav", "jams": "%s.jams"}


class RangeFile(io.RawIOBase):
    """A read-only seekable file over HTTP range requests."""

    def __init__(self, url):
        self.url = url
        self.pos = 0
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD")) as r:
            self.size = int(r.headers["Content-Length"])

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def readinto(self, buf):
        n = min(len(buf), self.size - self.pos)
        if n <= 0:
            return 0
        req = urllib.request.Request(self.url, headers={"Range": "bytes=%d-%d" % (self.pos, self.pos + n - 1)})
        with urllib.request.urlopen(req) as r:
            data = r.read()
        buf[:len(data)] = data
        self.pos += len(data)
        return len(data)


def main(out):
    os.makedirs(out, exist_ok=True)
    for kind, archive in ARCHIVES.items():
        zf = zipfile.ZipFile(io.BufferedReader(RangeFile(BASE % archive), buffer_size=1 << 20))
        names = {os.path.basename(n): n for n in zf.namelist()}
        if "list" in sys.argv:
            print(archive, len(names), "members, e.g.", sorted(names)[:3])
            for n in sorted(names):
                if "_comp" in n and kind == "mix":
                    print("  ", n)
            continue
        for tr in TRACKS:
            want = MEMBERS[kind] % tr
            dst = os.path.join(out, want)
            if os.path.exists(dst):
                continue
            data = zf.read(names[want])
            ok = data[:4] == b"RIFF" and data[8:12] == b"WAVE" if kind != "jams" else data.lstrip()[:1] == b"{"
            if not ok:
                raise SystemExit("%s is not what its name says" % want)
            with open(dst, "wb") as fh:
                fh.write(data)
            print("got", want, len(data))


# Real bass, the yardstick for the voices: python -I fetch_real.py bass <directory>
# (ffmpeg is needed to turn them into mono 48 kHz wav).
BASS = {
    # University of Iowa Musical Instrument Samples (L. Fritts): "may be downloaded
    # and used for any projects, without restrictions". Pizzicato double bass.
    "Bass.pizz.mf.sulE.E1B1.aiff": "https://theremin.music.uiowa.edu/sound%20files/MIS/Strings/doublebass/Bass.pizz.mf.sulE.E1B1.aiff",
    "Bass.pizz.mf.sulA.A1B1.aiff": "https://theremin.music.uiowa.edu/sound%20files/MIS/Strings/doublebass/Bass.pizz.mf.sulA.A1B1.aiff",
    # Wikimedia Commons, by ZngZng, CC BY-SA 4.0: an electric bass riff.
    "pbass_riff.ogg": "https://upload.wikimedia.org/wikipedia/commons/f/f8/EMG_-_Seymour_Duncan_-bass_guitar_sound_sample.ogg",
}


def fetch_bass(out):
    import subprocess
    os.makedirs(out, exist_ok=True)
    for name, url in BASS.items():
        dst = os.path.join(out, name)
        if not os.path.exists(dst):
            with urllib.request.urlopen(url) as r:
                data = r.read()
            if data[:4] not in (b"FORM", b"OggS"):
                raise SystemExit("%s is not audio" % name)
            with open(dst, "wb") as fh:
                fh.write(data)
            print("got", name, len(data))
        wav = os.path.splitext(dst)[0] + ".wav"
        if not os.path.exists(wav):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", dst, "-ac", "1", "-ar", "48000", wav], check=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["bass"]:
        fetch_bass(sys.argv[2])
    else:
        main([a for a in sys.argv[1:] if a != "list"][0])
