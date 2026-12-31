"""
Numbers for version 5. Run:
    python measure.py            # everything, writes METRICS.txt (about 6 min)
    python measure.py real       # only the real-guitar section
The real-guitar section needs the recordings fetched by fetch_real.py; it is
skipped with a note when they are not there.

The FFTs here are offline analysis only; the effect itself uses none.
"""

import os
import sys
import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import signals as sg          # noqa: E402
import notes as nn            # noqa: E402
import timbre as tb           # noqa: E402
import bassref as br          # noqa: E402
import real                   # noqa: E402
import suboct as so           # noqa: E402
import suboct_v1 as v1        # noqa: E402
import suboct_v2 as v2        # noqa: E402
import suboct_v3 as v3        # noqa: E402
import suboct_v4 as v4        # noqa: E402
from suboct import suboct, BARE, SOLO, FS   # noqa: E402

OUT = []
CANDIDATES = ["upright", "finger", "fretless", "thump", "pick"]
# the gate a voice must pass to be offered (see voice_gate)
GATE_ABOVE5_DB = -17.0
GATE_IMD_DB = -36.0


def p(*a):
    s = " ".join(str(v) for v in a)
    print(s, flush=True)
    OUT.append(s)


def spectrum(seg, nfft=1 << 19):
    w = np.hanning(len(seg))
    sp = np.abs(np.fft.rfft(seg * w, nfft)) ** 2
    return np.fft.rfftfreq(nfft, 1.0 / FS), sp


# ------------------------------------------------------------ the tracker --
def latency(f, full=False, **kw):
    """Sine burst with a hard onset; time from the onset until |bass| first
    reaches 10 % / 50 % of its steady peak. Mean over 8 start phases."""
    t0, n = 0.2, int(1.3 * FS)
    t = np.arange(n) / FS
    r10, r50 = [], []
    for ph in np.arange(8) * np.pi / 4:
        x = np.where(t >= t0, 0.3 * np.sin(2 * np.pi * f * (t - t0) + ph), 0.0)
        y = suboct(x, **(kw if full else {**BARE, **kw}))
        a = np.abs(y)
        steady = a[int((t0 + 0.7) * FS):int((t0 + 1.0) * FS)].max()
        i0 = int(t0 * FS)
        r10.append((np.argmax(a[i0:] >= 0.1 * steady)) / FS * 1e3)
        r50.append((np.argmax(a[i0:] >= 0.5 * steady)) / FS * 1e3)
    return np.mean(r10), np.mean(r50)


def pitch():
    rows = []
    for name, s, fr in [("E2", 0, 0), ("G2", 0, 3), ("A2", 1, 0), ("C3", 1, 3),
                        ("D3", 2, 0), ("E3", 1, 7), ("G3", 3, 0)]:
        f0, b = sg.fret(s, fr), sg.B_MAIN[s]
        x = np.concatenate([np.zeros(int(0.1 * FS)), sg.pluck(f0, 1.5, 0.6, b, seed=3)])
        y = suboct(x, **BARE)
        f, sp = spectrum(y[int(0.25 * FS):int(1.45 * FS)], 1 << 21)
        want = f0 * np.sqrt(1 + b) / 2
        m = (f > want * 0.94) & (f < want * 1.06)
        i = np.argmax(np.where(m, sp, 0))
        al, be, ga = np.log(sp[i - 1]), np.log(sp[i]), np.log(sp[i + 1])
        fpk = f[i] + 0.5 * (al - ga) / (al - 2 * be + ga) * (f[1] - f[0])
        rows.append((name, 1200 * np.log2(fpk / want)))
    return rows


def warble_of(y, notes, t_on, range_hz=250.0):
    seg = y[int((t_on + 0.4) * FS):int((t_on + 2.4) * FS)]
    f, sp = spectrum(seg)
    want = sg.all_partials(notes, fmax=3 * range_hz) / 2.0
    band = (f > 15) & (f < 1500)
    mask = np.zeros(len(f), dtype=bool)
    df = f[1] - f[0]
    for fw in want:
        mask[max(int((fw - 2.5) / df), 0):int((fw + 2.5) / df) + 1] = True
    return 10 * np.log10(sp[band & ~mask].sum() / sp[band & mask].sum())


def warble(fx):
    rows = []
    for twelve in (False, True):
        for ch in ("E", "A", "D", "G"):
            notes = sg.chord_notes(ch, 0.1)
            if twelve:
                notes = sg.twelve(notes)
            x = sg.render(notes, 2.8, ring=3.0)
            x *= 0.5 / np.max(np.abs(x))
            rows.append((("12 " if twelve else "6 ") + ch, warble_of(fx(x), notes, 0.1)))
    return rows


def level_evenness():
    rng = np.random.default_rng(1)
    fr = 75.0 * 2.0 ** (np.arange(0, 42) / 24.0)
    fr = fr[fr < 246]
    seg_n, on_n = int(0.6 * FS), int(0.45 * FS)
    x = np.zeros(seg_n * len(fr))
    t = np.arange(on_n) / FS
    for i, f in enumerate(fr):
        x[i * seg_n:i * seg_n + on_n] = 0.3 * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28))
    y = suboct(x, range_hz=250.0, **BARE)          # the sines go up to 245 Hz
    lv = [20 * np.log10(np.sqrt(np.mean(y[i * seg_n + int(0.30 * FS):i * seg_n + on_n] ** 2)) / (0.3 / np.sqrt(2)) + 1e-9)
          for i in range(len(fr))]
    return np.array(lv)


def dry_interaction():
    f0, b = sg.OPEN[0], sg.B_MAIN[0]
    notes = [sg.Note(0, 0.1 + 0.61 * i, f0, 0.6, b) for i in range(10)]
    x = sg.render(notes, 0.1 + 6.1 + 0.5)
    y = suboct(x, **BARE) + x
    f1 = f0 * np.sqrt(1 + b)
    out = []
    for nt in notes:
        a, e = int((nt.t + 0.1) * FS), int((nt.t + 0.5) * FS)
        w = np.hanning(e - a) * np.exp(-2j * np.pi * f1 * np.arange(e - a) / FS)
        out.append(20 * np.log10(abs(np.sum(y[a:e] * w)) / abs(np.sum(x[a:e] * w))))
    return np.array(out)


def tracker():
    d = so.describe_bank()
    p("\n=== the tracker (bare shifter: one sine per band, every band at full level) ===")
    p(f"bank: {d['bands']} bands x {d['order']} complex one-poles at fs/8 = {d['c1p_per_input_sample']:.2f} complex one-poles per input sample")
    p("centres Hz:", np.round(d["centres"], 1))
    p("latency ms (onset of a sine -> 10 % / 50 % of the steady level):")
    for f in (82.41, 110.0, 164.81, 196.0):
        l10, l50 = latency(f)
        p(f"   {f:7.2f} Hz: {l10:5.1f} / {l50:5.1f}")
    for vo in so.VOICE_LIST:
        l10, l50 = latency(82.41, full=True, voice=vo)
        p(f"   full default chain, voice {vo}, 82.41 Hz: {l10:5.1f} / {l50:5.1f}")
    p("pitch error of the bass, single plucked notes, cents: " + "  ".join(f"{n} {c:+.2f}" for n, c in pitch()))
    p("warble on held chords (energy that is not half of a played partial, dB re the energy that is); v2 Precise -> v3:")
    w2 = warble(lambda x: v2.suboct(x, tracking="precise", **v2.BARE))
    w3 = warble(lambda x: suboct(x, **BARE))
    p("   " + "   ".join(f"{a[0]} {a[1]:.0f} -> {b[1]:.0f}" for a, b in zip(w2, w3)))
    lv = level_evenness()
    p(f"level vs pitch, quarter-tone sines 75-245 Hz: min {lv.min():+.1f} dB, max {lv.max():+.1f} dB, std {lv.std():.2f} dB")
    di = dry_interaction()
    p(f"guitar + bass at equal level, the guitar's fundamental in the mix vs alone, 10 notes: spread {di.max() - di.min():.1f} dB"
      " (every band sounding, no phase lock: only of matter if the split is merged at Poly > 0)")


# ------------------------------------------------- synthetic bass lines ----
def synth_lines():
    """The bass line of the v1/v2 tours (8th notes on the E and A strings),
    bass alone. "ringing": a note on one string keeps ringing under the notes
    on the other; "damped": each note stops the one before. `lost` = notes that
    drop out by more than 9 dB or whose low band is more than 1/4 in nobody's
    pitch; `not alone` = notes where an older note's bass is louder."""
    for damped in (False, True):
        notes, total = sg.bass_line()
        if damped:
            for q in notes:
                q.sid = 0
        x = sg.render(notes, total)
        x *= 0.6 / np.max(np.abs(x))
        for tag, y in (("v1 fast (heard in tour 1)", v1.suboct(x, dry_db=None)),
                       ("v2 fast, voicing A (tour 2)", v2.suboct(x, tracking="fast", voicing="finger", dry_db=None)),
                       ("v2 fast, voicing C (tour 2)", v2.suboct(x, tracking="fast", voicing="upright", dry_db=None)),
                       ("v2 precise, voicing C", v2.suboct(x, tracking="precise", voicing="upright", dry_db=None)),
                       ("v3, default", v3.suboct(x, mix=1.0)),
                       ("v4, default", v4.suboct(x)),
                       ("v5, Poly 10 (every note)", suboct(x, poly=1.0)),
                       ("v5, default (one note)", suboct(x))):
            s = nn.summary(nn.note_table(y, notes))
            bl, bs = real.blur(y)
            p(f"   {'damped ' if damped else 'ringing'} {tag:28s} lost {s['lost']:2d}/25  not alone {s['not_alone']:2d}  worst drop-out {s['worst_dip_db']:6.1f} dB"
              f"  blur {bl:+5.1f} dB ({100 * bs:3.0f} % of frames)")


# --------------------------------------------------------------- voices ----
def _above5(y, f1, t0, a, b):
    seg = y[int((t0 + a) * FS):int((t0 + b) * FS)]
    sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 1 << 17)) ** 2
    fr = np.fft.rfftfreq(1 << 17, 1.0 / FS)
    return 10 * np.log10(sp[(fr > 5.5 * f1) & (fr < 8000)].sum() / sp[fr > 25].sum() + 1e-12)


def imd(fx):
    """Two steady sines, E2 + B2: energy that is in neither bass note's
    harmonic series, relative to the energy that is (30 Hz-3 kHz), dB."""
    t = np.arange(int(3.0 * FS)) / FS
    x = 0.2 * np.sin(2 * np.pi * 82.41 * t) + 0.2 * np.sin(2 * np.pi * 123.47 * t + 1.0)
    f, sp = spectrum(fx(x)[int(1.0 * FS):], 1 << 20)
    band = (f > 30) & (f < 3000)
    mask = np.zeros(len(f), dtype=bool)
    df = f[1] - f[0]
    for f1 in (41.205, 61.735):
        for kk in range(1, int(3000 / f1) + 1):
            i = int(round(kk * f1 / df))
            mask[max(0, i - int(1.5 / df)):i + int(1.5 / df) + 1] = True
    return 10 * np.log10(sp[band & ~mask].sum() / sp[band & mask].sum() + 1e-12)


def _voice_row(tag, fx=None, model=None):
    t0 = 0.1
    cells, a5 = [], []
    for nm, s, fr in (("E1", 0, 0), ("A1", 1, 0), ("E2", 1, 7)):
        f0 = sg.fret(s, fr)
        x = np.concatenate([np.zeros(int(t0 * FS)), sg.pluck(f0, 1.5, 0.6, sg.B_MAIN[s], seed=3)])
        y = fx(x) if model is None else np.concatenate([np.zeros(int(t0 * FS)), br.note(f0 / 2, 1.5, model, 0.6)])
        he = tb.harmonics(y, f0 / 2, t0 + .03, t0 + .15, 4)
        hl = tb.harmonics(y, f0 / 2, t0 + .6, t0 + .9, 4)
        a5.append(_above5(y, f0 / 2, t0, 0.3, 0.6))
        cells.append(f"{a5[-1]:6.1f} {(hl[2] - hl[0]) - (he[2] - he[0]):+6.1f} {tb.share_above(y, 200, t0 + .03, t0 + .4):6.1f} {tb.crest_db(y, t0 + .05, t0 + .4):5.1f}")
    im = imd(fx) if model is None else None
    p(f"   {tag:26s} | " + " | ".join(cells) + " | " + (f"{im:6.1f}" if im is not None else "     -"))
    return a5, im


def voice_gate():
    """Why v2's A and B read as distortion, and the gate every voice has to
    pass. Single plucked guitar notes -> bass alone; per bass note E1 | A1 | E2:
       above5   energy above the 5th harmonic 300-600 ms after the pluck, dB re the whole
       dH3      how much the 3rd harmonic falls against the 1st from 30-150 ms to 600-900 ms
                (a string's upper partials die first: negative; a waveshaper: 0)
       >200     energy above 200 Hz, dB re the whole (what a small speaker plays)
       crest    crest factor, dB
    and IMD: two notes at once, energy in neither note's harmonic series.
    MODEL rows are the plucked-string models of bassref.py (models, not recordings).
    GATE: above5 <= %.0f dB at E1 and A1 (v2's A, called distorted, is at -15;
    its C, called acceptable, at -27 / -24), IMD <= %.0f dB, and dH3 negative
    on at least two of the three notes."""
    p("   " + " " * 26 + " |  above5    dH3   >200 crest (E1) | the same (A1)            | the same (E2)            |    IMD")
    for st in ("upright", "finger", "fretless", "thump", "pick"):
        _voice_row("MODEL " + st, model=st)
    for vo, letter in (("finger", "A"), ("pick", "B"), ("upright", "C")):
        _voice_row(f"v2 {letter} ({vo}), as heard", lambda x, vo=vo: v2.suboct(x, tracking="precise", voicing=vo, dry_db=None))
        _voice_row(f"v2 {letter}, Drive off", lambda x, vo=vo: v2.suboct(x, tracking="precise", voicing=vo, dry_db=None, preamp_on=False))
    _voice_row("v2 A, Fast (bass lines)", lambda x: v2.suboct(x, tracking="fast", voicing="finger", dry_db=None))
    verdict = {}
    for vo in CANDIDATES:
        a5, im = _voice_row(f"v5 {vo}", lambda x, vo=vo: suboct(x, voice=vo, poly=1.0, **SOLO))
        verdict[vo] = (a5[0] <= GATE_ABOVE5_DB and a5[1] <= GATE_ABOVE5_DB and im <= GATE_IMD_DB, a5, im)
    for tone in (0.0, 1.0):
        _voice_row(f"v5 upright, Tone {10 * tone:.0f}", lambda x, tone=tone: suboct(x, tone=tone, poly=1.0, **SOLO))
    _voice_row("v5 upright, Drive 3", lambda x: suboct(x, drive=0.3, poly=1.0, **SOLO))
    # In v5 the lead's harmonics take their levels from the guitar, so "above5"
    # on the synthesized guitar above mostly measures that guitar (its upper
    # partials are strong and slow). The verdict is therefore taken on REAL
    # notes: the two long E2 of the low-strings take, against v2's A and C on
    # the same notes and against the real upright's own notes.
    if os.path.exists(os.path.join(real.DIR, "00_SS1-68-E_comp_hex_cln.wav")):
        xr = real.strings("00_SS1-68-E_comp", (0, 1), 0, 18)
        spots = ((3.56, 41.15), (5.42, 41.3))
        on_real = lambda y: [_above5(y, f1, t0, 0.3, 0.6) for t0, f1 in spots]
        p(" above5 on two real E2 notes (bass note E1), dB:")
        for tag, y in (("v2 A, called distorted", v2.suboct(xr, tracking="precise", voicing="finger", dry_db=None)),
                       ("v2 C, called acceptable", v2.suboct(xr, tracking="precise", voicing="upright", dry_db=None)),
                       ("v4 upright", v4.suboct(xr))):
            a = on_real(y)
            p(f"   {tag:26s} {a[0]:6.1f} / {a[1]:6.1f}")
        if os.path.exists(os.path.join(real.BASS_DIR, "Bass.pizz.mf.sulE.E1B1.wav")):
            up = real.bass("Bass.pizz.mf.sulE.E1B1.wav")
            vals = []
            for a, b in real.note_spans(up)[:3]:
                f1 = tb.find_f0(up[int((a + 0.1) * FS):int((a + 0.6) * FS)], 38, 50)
                vals.append(_above5(up, f1, a, 0.3, 0.6))
            p(f"   {'REAL upright, E1 F1 F#1':26s} " + " / ".join(f"{v:6.1f}" for v in vals))
        for vo, (ok, a5, im) in verdict.items():
            a = on_real(suboct(xr, voice=vo))
            ok = a[0] <= GATE_ABOVE5_DB and a[1] <= GATE_ABOVE5_DB and im <= GATE_IMD_DB
            listed = vo in so.VOICE_LIST
            p(f"   {vo:9s} {'PASSES' if ok else 'FAILS '} (above5 on real notes {a[0]:.1f} / {a[1]:.1f} dB, IMD {im:.1f} dB) -> {'in the Voice list' if listed else 'left out'}"
              + ("" if ok == listed else "   <-- LIST AND GATE DISAGREE"))
    # the other suspects, on v2
    t = np.arange(int(3.0 * FS)) / FS
    p(" other suspects, v2 Precise, voicing B (the brightest):")
    p(f"   comp: IMD with Comp on {imd(lambda x: v2.suboct(x, tracking='precise', voicing='pick', dry_db=None, preamp_on=False)):.1f} dB, off "
      f"{imd(lambda x: v2.suboct(x, tracking='precise', voicing='pick', dry_db=None, preamp_on=False, comp_on=False)):.1f} dB")
    notes, total = sg.bass_line()
    for q in notes:
        q.sid = 0
    x = sg.render(notes, total)
    x *= 0.6 / np.max(np.abs(x))
    _, taps = v2.suboct(x, tracking="precise", voicing="pick", dry_db=None, return_taps=True)
    bright, envb = taps["bright"], taps["bank_env"]
    top = np.argmax(envb, axis=0)
    b = bright[top, np.arange(bright.shape[1])]
    ups = int(np.sum((b[1:] > 0.5) & (b[:-1] <= 0.5)))
    p(f"   brightness: {ups} rises for 25 notes of the damped line (more than one per note = re-triggering)")
    p("   aliasing and images of harmonics made at 6 kHz: -42 to -48 dB of the voice (v2's METRICS); v3 and v4 have no tail:")
    x = 0.3 * np.sin(2 * np.pi * 146.83 * t)
    for vo in so.VOICE_LIST:
        y = suboct(x, voice=vo, poly=1.0, comp_on=False, pluck_on=False, amp_on=False, cab_on=False, eq_on=False,
                   tone_on=False, bright_force=1.0)
        f, sp = spectrum(y[int(1.0 * FS):], 1 << 20)
        band = (f > 30) & (f < 20000)
        df = f[1] - f[0]
        mask = np.zeros(len(f), dtype=bool)
        for kk in range(1, int(20000 / 73.415) + 1):
            i = int(round(kk * 73.415 / df))
            mask[max(0, i - int(2 / df)):i + int(2 / df) + 1] = True
        p(f"      v5 {vo:9s} everything that is not a harmonic of the bass note: {10 * np.log10(sp[band & ~mask].sum() / sp[band & mask].sum() + 1e-12):6.1f} dB")
    p(" weights of harmonics 1-8 of the bass note A1 (55 Hz), sustained -> at the pluck, Tone 5:")
    for vo in CANDIDATES:
        wd, wb = so.harmonic_weights(vo, 55.0)
        p(f"   {vo:9s} " + " ".join(f"{a:4.2f}" for a in wd[:, 0]) + "  ->  " + " ".join(f"{a + b:4.2f}" for a, b in zip(wd[:, 0], wb[:, 0])))


voice_gate.__doc__ = voice_gate.__doc__ % (GATE_ABOVE5_DB, GATE_IMD_DB)


# ---------------------------------------------------------- real guitar ----
# (label, track, strings or None for the pickup mix, from, to, which note a bass would play)
REAL_TAKES = [
    ("slow chords in E", "00_SS1-68-E_comp", None, 0, 18, "lowest"),
    ("strummed rock in A", "00_Rock1-130-A_comp", None, 0, 14, "lowest"),
    ("bossa nova in Eb", "00_BN1-129-Eb_comp", None, 0, 14, "lowest"),
    ("bossa nova in E", "00_BN3-154-E_comp", None, 0, 14, "lowest"),
    ("slow comping in Bb", "01_SS3-84-Bb_comp", None, 0, 16, "lowest"),
    ("low strings alone, E", "00_SS1-68-E_comp", (0, 1), 0, 18, "lowest"),
    ("low strings alone, Eb", "00_BN1-129-Eb_comp", (0, 1), 0, 14, "latest"),
]


def real_take(tk):
    label, tr, which, t0, t1, mode = tk
    x = real.mix(tr, t0, t1) if which is None else real.strings(tr, which, t0, t1)
    return x, real.notes(tr, t0, t1, which)


def lead_score(taps, nts, mode="lowest"):
    """Share of the time the lead band holds the annotated lowest note, the
    same note an octave or a twelfth up (its 2nd/3rd partial or its octave
    string: the right note for a bass), or another note."""
    c, lead = taps["centres"], taps["lead"]
    ok = up = other = 0
    for n in range(0, len(lead), 60):
        tq = real.target(nts, n / 6000.0, mode)
        if tq is None or lead[n] < 0:
            continue
        r = c[lead[n]] / tq.f0
        if abs(c[lead[n]] - tq.f0) < 11.0:
            ok += 1
        elif abs(np.log2(r) - 1) < 0.09 or abs(np.log2(r) - np.log2(3)) < 0.09:
            up += 1
        else:
            other += 1
    tot = max(1, ok + up + other)
    return 100.0 * ok / tot, 100.0 * up / tot, 100.0 * other / tot


def real_section():
    """Real steel-string acoustic guitar (GuitarSet, hexaphonic pickup; see
    fetch_real.py), bass alone. Per take:
       blur     how far the bass is from ONE clear note: energy in 60-400 Hz outside
                the best single harmonic series, dB re the energy on it, and the
                share of 0.2 s frames where that is over -6 dB (real.blur)
       off      the same against the series of the note the annotation says is the
                lowest sounding (or the latest plucked, for the last take)
       peaks    mean number of spectral peaks within 12 dB of the strongest, 30-140 Hz
       lead     v5 only: share of the time the lead is on that annotated note /
                on its octave or twelfth / on another note"""
    if not os.path.exists(os.path.join(real.DIR, REAL_TAKES[0][1] + "_mix.wav")):
        p("   (no recordings in %s: run fetch_real.py)" % real.DIR)
        return
    cfg = [("v2 Fast, A (bass lines of tour 2)", lambda x: v2.suboct(x, tracking="fast", voicing="finger", dry_db=None)),
           ("v2 Precise, A (chords of tour 2)", lambda x: v2.suboct(x, tracking="precise", voicing="finger", dry_db=None)),
           ("v2 Precise, C", lambda x: v2.suboct(x, tracking="precise", voicing="upright", dry_db=None)),
           ("v3, default", lambda x: v3.suboct(x, mix=1.0)),
           ("v4, default", lambda x: v4.suboct(x)),
           ("v5, Poly 10 (every note)", lambda x: suboct(x, poly=1.0)),
           ("v5, Poly 5", lambda x: suboct(x, poly=0.5)),
           ("v5, default (one note)", None),
           ("v5, default at Range 250", lambda x: suboct(x, range_hz=250.0))]
    for tk in REAL_TAKES:
        x, nts = real_take(tk)
        dry_mid = tb.band_db(x, 100, 2000)
        p(f" {tk[0]} ({tk[1]}, {'pickup mix' if tk[2] is None else 'strings 6 and 5 only'}, {tk[4] - tk[3]} s)")
        for tag, fx in cfg:
            extra = ""
            if fx is None:
                y, taps = suboct(x, return_taps=True, **SOLO)
                a, b, c = lead_score(taps, nts, tk[5])
                extra = f"  lead {a:3.0f} / {b:3.0f} / {c:3.0f} %"
            else:
                y = fx(x)
            bl, bs = real.blur(y)
            m, ms, _, _ = real.mud(y, nts, tk[5])
            p(f"   {tag:34s} blur {bl:+6.1f} dB ({100 * bs:3.0f} %)  off {m:+6.1f} dB  peaks {real.crowd(y):4.2f}"
              f"  level in 100 Hz-2 kHz re guitar {tb.band_db(y, 100, 2000) - dry_mid:+5.1f} dB{extra}")


def bank_choice():
    """Is another bank worth its latency? Blur on three real takes, notes lost
    on the synthetic ringing line (Poly 10, so that only the bank differs),
    latency to 50 % at 82 Hz."""
    B = lambda bpo, order, cross, mh: dict(bpo=bpo, order=order, cross=cross, min_half=0.0, max_half=mh)
    banks = [("the bank: 3rd order, +-10 Hz", None), ("narrower: 3rd order, +-7.5 Hz", B(5, 3, .8, 6.0)),
             ("steeper: 4th order, +-10 Hz", B(4, 4, .8, 8.0)), ("wider: 3rd order, +-13 Hz", B(3, 3, .8, 10.5))]
    notes, total = sg.bass_line()
    xs = sg.render(notes, total)
    xs *= 0.6 / np.max(np.abs(xs))
    have = os.path.exists(os.path.join(real.DIR, REAL_TAKES[0][1] + "_mix.wav"))
    takes = [real_take(REAL_TAKES[i])[0] for i in (0, 1, 4)] if have else []
    for tag, bk in banks:
        d = so.describe_bank(cfg=bk)
        _, l50 = latency(82.41, bank=bk)
        s = nn.summary(nn.note_table(suboct(xs, poly=1.0, bank=bk, **SOLO), notes))
        bl = [real.blur(suboct(x, bank=bk, **SOLO))[0] for x in takes]
        p(f"   {tag:32s} {d['bands']:2d} bands, {d['c1p_per_input_sample']:5.2f} c1p/sample, latency {l50:4.0f} ms, ringing line lost {s['lost']:2d}/25,"
          f" blur on real chords E / rock A / Bb: " + " / ".join(f"{b:+5.1f}" for b in bl) + " dB")


# ------------------------------------------------ attack, level, v3's mix ---
def _strokes(nts, total):
    """When the bass note is struck: onsets of the annotated notes on the
    three low strings under the Range, merged within 0.12 s."""
    out = []
    for t in sorted(q.t for q in nts if q.sid <= 2 and q.f0 < 258 and 0.1 < q.t < total - 0.4):
        if not out or t - out[-1] > 0.12:
            out.append(t)
    return out


def _onset_stats(y, ts):
    from scipy.signal import butter, sosfiltfilt
    hp = sosfiltfilt(butter(4, 1500, btype="high", fs=FS, output="sos"), y)
    acc, rise, hf = [], [], []
    for t in ts:
        a = int(t * FS)
        early, late = np.abs(y[a:a + int(.07 * FS)]), y[a + int(.09 * FS):a + int(.20 * FS)]
        if np.sqrt(np.mean(late ** 2)) < 1e-4:
            continue
        acc.append(20 * np.log10(early.max() / (np.sqrt(np.mean(late ** 2)) + 1e-9)))
        e = np.maximum.accumulate(early)
        rise.append((np.argmax(e >= 0.9 * e.max()) - np.argmax(e >= 0.1 * e.max())) / FS * 1e3)
        hf.append(10 * np.log10(np.mean(hp[a:a + int(.03 * FS)] ** 2) / (np.mean(y[a:a + int(.07 * FS)] ** 2) + 1e-12) + 1e-12))
    return np.array(acc), np.array(rise), np.array(hf)


def _clicks(y):
    """10 ms frames with energy over 1.5 kHz above -45 dB re the whole take:
    the voice's top harmonic is under 1.5 kHz, so these are steps in it."""
    from scipy.signal import butter, sosfiltfilt
    h = sosfiltfilt(butter(4, 1500, btype="high", fs=FS, output="sos"), y)
    n = FS // 100
    e = np.sqrt(np.mean(h[:len(h) // n * n].reshape(-1, n) ** 2, axis=1))
    d = 20 * np.log10(e / (np.std(y) + 1e-12) + 1e-9)
    return int((d > -45).sum()), d.max()


def _follow(xl, y, ts):
    """Level of the bass 30-120 ms after each stroke against the guitar's own
    low end there: (spread in dB, strokes 10 dB or more under the median, strokes
    counted). Strokes where the guitar itself is 15 dB under its take are left out."""
    lv = lambda z, a, b: 20 * np.log10(np.sqrt(np.mean(z[int(a * FS):int(b * FS)] ** 2)) + 1e-6)
    ref = lv(xl, 0, len(xl) / FS) - 15
    r = np.array([lv(y, t + .03, t + .12) - lv(xl, t + .03, t + .12) for t in ts if lv(xl, t + .03, t + .12) > ref])
    return r.std(), int((r < np.median(r) - 10).sum()), len(r)


def attack_section():
    """Is the attack the same from stroke to stroke? Real takes, bass alone.
    For every stroke of the bass note (annotation: the three low strings):
       accent   peak of the first 70 ms against the RMS of 90-200 ms after the stroke, dB
       rise     time from 10 % to 90 % of that peak, ms
       pick     energy above 1.5 kHz in the first 30 ms against the first 70 ms, dB
                (the bass voice has nothing up there: this is the guitar's pick getting through)
       follow   spread of (bass level - guitar's level under 250 Hz) 30-120 ms after the
                stroke, and how many strokes come out 10 dB or more too weak
       clicks   10 ms frames with a step in the voice (see _clicks), and the worst
    and their spread over the strokes. "guitar" = the same accent on the input
    under 250 Hz: how unequal the player's own strokes are."""
    from scipy.signal import butter, sosfilt
    if not os.path.exists(os.path.join(real.DIR, REAL_TAKES[0][1] + "_mix.wav")):
        p("   (no recordings)")
        return
    for tk in REAL_TAKES:
        x, nts = real_take(tk)
        ts = _strokes(nts, tk[4] - tk[3])
        xl = sosfilt(butter(4, 250, fs=FS, output="sos"), x)
        ag, _, _ = _onset_stats(xl, ts)
        p(f" {tk[0]}: {len(ts)} strokes; guitar accent std {ag.std():.1f} dB")
        for tag, y in (("v3", v3.suboct(x, mix=1.0)), ("v4", v4.suboct(x)), ("v5", suboct(x)), ("v5, Poly 10", suboct(x, poly=1.0))):
            acc, rise, hf = _onset_stats(y, ts)
            sp, weak, ns = _follow(xl, y, ts)
            nc, worst = _clicks(y)
            p(f"   {tag:12s} accent {acc.mean():+5.1f} dB, std {acc.std():3.1f}, p10-p90 {np.percentile(acc, 90) - np.percentile(acc, 10):4.1f} dB"
              f"   rise {rise.mean():4.1f} ms, std {rise.std():4.1f}   pick: median {np.median(hf):+6.1f} dB, worst {hf.max():+6.1f} dB"
              f"   follow {sp:4.1f} dB, weak {weak}/{ns}   clicks {nc} ({worst:+.1f} dB)")


def swallowed_section():
    """v3 with the guitar inside the block (Mix 50 = both at full level): why
    the guitar's notes seemed swallowed. Bass against guitar by band, and what
    their sum does in 70-300 Hz against the sum of their powers (0 dB = they
    simply add; negative = they cancel), with the bass normal and inverted."""
    from scipy.signal import butter, sosfiltfilt
    if not os.path.exists(os.path.join(real.DIR, REAL_TAKES[0][1] + "_mix.wav")):
        p("   (no recordings)")
        return
    sos = butter(4, [70, 300], btype="band", fs=FS, output="sos")
    for tk in REAL_TAKES:
        x, _ = real_take(tk)
        b = v3.suboct(x, mix=1.0)
        xl, bl = sosfiltfilt(sos, x), sosfiltfilt(sos, b)
        inc = np.mean(xl ** 2) + np.mean(bl ** 2)
        p(f"   {tk[0]:22s} bass re guitar: full band {tb.band_db(b, 20, 20000) - tb.band_db(x, 20, 20000):+5.1f} dB, 70-300 Hz {10 * np.log10(np.mean(bl ** 2) / np.mean(xl ** 2)):+5.1f},"
          f" 300 Hz-2 kHz {tb.band_db(b, 300, 2000) - tb.band_db(x, 300, 2000):+5.1f};  sum against powers: normal {10 * np.log10(np.mean((xl + bl) ** 2) / inc):+4.1f} dB,"
          f" inverted {10 * np.log10(np.mean((xl - bl) ** 2) / inc):+4.1f} dB")


def level_section():
    """The output at Level 0 dB against the guitar at the block's input, real
    takes, default voice: loudness in 100 Hz-2 kHz, full band, and peak.
    Then the headroom: the output's peak for the input scaled to a given peak
    (worst of three takes), per voice. The block computes in floating point
    and nothing inside it clips (Drive is off); what clips is whatever comes
    after it, at 0 dBFS."""
    if not os.path.exists(os.path.join(real.DIR, REAL_TAKES[0][1] + "_mix.wav")):
        p("   (no recordings)")
        return
    rows = []
    for tk in REAL_TAKES:
        x, _ = real_take(tk)
        y = suboct(x)
        rows.append((tb.band_db(y, 100, 2000) - tb.band_db(x, 100, 2000), tb.band_db(y, 20, 20000) - tb.band_db(x, 20, 20000),
                     20 * np.log10(np.max(np.abs(y)) / np.max(np.abs(x)))))
        p(f"   {tk[0]:22s} 100 Hz-2 kHz {rows[-1][0]:+5.1f} dB   full band {rows[-1][1]:+5.1f} dB   peak {rows[-1][2]:+5.1f} dB")
    r = np.array(rows)
    p(f"   median                 100 Hz-2 kHz {np.median(r[:, 0]):+5.1f} dB   full band {np.median(r[:, 1]):+5.1f} dB   peak {np.median(r[:, 2]):+5.1f} dB (highest {r[:, 2].max():+.1f})")
    xs = [real.mix("00_SS1-68-E_comp", 0, 10, peak=1.0), real.strings("00_SS1-68-E_comp", (0, 1), 0, 10, peak=1.0),
          real.mix("00_Rock1-130-A_comp", 0, 8, peak=1.0)]
    worst = -99.0
    for vo in so.VOICE_LIST:
        out = []
        for pk in (0, -6, -12, -24):
            o = max(20 * np.log10(np.max(np.abs(suboct(x * 10 ** (pk / 20), voice=vo)))) for x in xs)
            worst = max(worst, o)
            out.append(f"input {pk:+3d} dBFS -> output {o:+5.1f} dBFS")
        p(f"   {vo:9s} " + "   ".join(out))
    p(f"   so with the input peaking at 0 dBFS the output reaches 0 dBFS at Level {-worst:+.1f} dB; Level's range is {so.LEVEL_MIN_DB:+.0f}..{so.LEVEL_MAX_DB:+.0f} dB")


def strings_section():
    """Does the bass now live like a string? In numbers, what a spectrogram shows.
    BAND ENERGIES: long-term, dB re 20 Hz-8 kHz, in 20-60 / 60-120 / 120-250 /
    250-500 / 500-1k / 1k-2.5k Hz.
    PARTIALS: for single notes, each partial's level 40-120 ms after the pluck
    (dB re the strongest) and its decay in dB per second (timbre.partial_decay).
    A string's decays grow with the partial number; a fixed spectrum switched
    on and off has one decay for all.
    REAL basses (see fetch_real.py): a pizzicato double bass (University of
    Iowa, microphone, anechoic) and an electric bass riff (Wikimedia Commons;
    band energies only: it is not single notes)."""
    fmt = lambda v: " ".join("   nan" if np.isnan(q) else f"{q:6.1f}" for q in v)
    have_b = os.path.exists(os.path.join(real.BASS_DIR, "Bass.pizz.mf.sulE.E1B1.wav"))
    have_g = os.path.exists(os.path.join(real.DIR, REAL_TAKES[0][1] + "_hex_cln.wav"))
    if not (have_b and have_g):
        p("   (recordings missing: run fetch_real.py, and fetch_real.py bass)")
        return
    p(" BAND ENERGIES                        20-60 60-120 120-250 250-500 500-1k 1k-2.5k")
    up_e, up_a, pb = real.bass("Bass.pizz.mf.sulE.E1B1.wav"), real.bass("Bass.pizz.mf.sulA.A1B1.wav"), real.bass("pbass_riff.wav")
    p("   REAL upright, pizzicato, E string ", fmt(tb.band_energies(up_e)))
    p("   REAL upright, pizzicato, A string ", fmt(tb.band_energies(up_a)))
    p("   REAL electric bass, a riff        ", fmt(tb.band_energies(pb)))
    x = real.strings("00_SS1-68-E_comp", (0, 1), 0, 18)
    outs = [("guitar in (low strings, E)", x), ("v4 upright", v4.suboct(x)), ("v5 upright", suboct(x)),
            ("v5 upright, fallback", suboct(x, borrow="follower")), ("v5 upright, static", suboct(x, borrow=False)),
            ("v5 finger", suboct(x, voice="finger")), ("v5 fretless", suboct(x, voice="fretless")), ("v5 thump", suboct(x, voice="thump"))]
    for tag, y in outs:
        p(f"   {tag:34s}", fmt(tb.band_energies(y)))
    xc = real.mix("00_SS1-68-E_comp", 0, 18)
    for tag, y in (("guitar in (chords, E)", xc), ("v4 upright", v4.suboct(xc)), ("v5 upright", suboct(xc)), ("v5 finger", suboct(xc, voice="finger"))):
        p(f"   {tag:34s}", fmt(tb.band_energies(y)))
    p(" PARTIALS: level dB re the strongest | decay dB/s, partials 1.. (8 for the guitar and the real bass, 12 for the block)")
    for nm, y, lo, hi in (("E string", up_e, 38, 50), ("A string", up_a, 52, 66)):
        for a, b in real.note_spans(y)[:3]:
            f1 = tb.find_f0(y[int((a + 0.1) * FS):int((a + 0.6) * FS)], lo, hi)
            lv, rt = tb.partial_decay(y, f1, a, min(b - a, 1.2))
            p(f"   REAL upright {nm}, {f1:5.1f} Hz        {fmt(lv)} | {fmt(rt)}")
    rows = {}
    for t0, dur, fg in ((3.56, 1.7, 82.3), (5.42, 1.5, 82.6)):
        for tag, y in outs[:5]:
            f1, kk = (fg, 8) if tag.startswith("guitar") else (fg / 2, 12)
            lv, rt = tb.partial_decay(y, f1, t0, dur, kk)
            rows[t0, tag] = rt
            p(f"   E2 at {t0:.2f} s, {tag:26s} {fmt(lv)} | {fmt(rt)}")
    p(" the same in one number: decay of the upper harmonics (mean of 5..9) minus decay of the lower (mean of 1..3), dB/s; a string: clearly negative")
    for tag in [q[0] for q in outs[1:5]]:
        d = [np.nanmean(rows[t0, tag][4:9]) - np.nanmean(rows[t0, tag][0:3]) for t0 in (3.56, 5.42)]
        p(f"   {tag:26s} {d[0]:+6.1f}  {d[1]:+6.1f}")
    for nm, y, lo, hi in (("REAL upright E string", up_e, 38, 50), ("REAL upright A string", up_a, 52, 66)):
        d = []
        for a, b in real.note_spans(y)[:3]:
            f1 = tb.find_f0(y[int((a + 0.1) * FS):int((a + 0.6) * FS)], lo, hi)
            _, rt = tb.partial_decay(y, f1, a, min(b - a, 1.2))
            d.append(np.nanmean(rt[3:8]) - np.nanmean(rt[0:3]))
        p(f"   {nm:26s} " + "  ".join(f"{q:+6.1f}" for q in d) + "   (partials 4..8 minus 1..3)")


def cost_table():
    p(" per INPUT sample: instruction estimate at 1.0 cycle per instruction; % of the unit's DSP at 1.0 and with the measured 1.16-1.5 on what is not a biquad")
    for tag, kw in (("default: Range 200 (9 bands), one note", {}), ("Poly > 0 (every band also has a voice)", dict(poly_on=True)),
                    ("Range 250 (12 bands), one note", dict(range_hz=250.0)), ("Range 250, Poly > 0", dict(range_hz=250.0, poly_on=True)),
                    ("Range 330 (17 bands), Poly > 0: the most", dict(range_hz=330.0, poly_on=True)),
                    ("default + Drive on", dict(drive_on=True)), ("default + Octave -2", dict(oct2=True)), ("default, Amp and Cab off", dict(amp_on=False, cab_on=False))):
        c = so.cost_model(**kw)
        bq = c["biquads_per_sample"] * so.CYC["bq"]
        o = c["cycles"] - bq
        p(f"   v5 {tag:42s} {c['bands']:2d} bands, {c['biquads_per_sample']:2d} biquads, ~{c['cycles']:3.0f} = {c['pct']:4.1f} %"
          f" ({so.BLOCK_OVERHEAD_PCT + (bq + 1.16 * o) / 93.75:.1f}-{so.BLOCK_OVERHEAD_PCT + (bq + 1.5 * o) / 93.75:.1f} %), about {c['state_words']} words")
    c = so.cost_model()
    lead = (c["cycles_decimated"] * 8 - c["bands"] * c["per_band_total"] - 12 - 7 - 35) / 8
    p(f"   the borrowed-envelope lead voice alone: {lead:.1f} instructions per sample at fs/8 + 2 biquads at fs ({2 * so.CYC['bq']:.1f}) = {(lead + 2 * so.CYC['bq']) / 93.75:.2f} %")
    p("   the fallback (one brightness follower): 1 biquad at fs + a follower and a division at fs/8 = about 10.5 instructions = 0.11 %,"
      " plus the 12 lead harmonics (5.8) = 0.17 %")
    c4 = v4.cost_model()
    p(f"   v4 {c4['cycles']:.0f} = {c4['pct']:.1f} % at its default (Range 250, Poly 5); at Range 200 {v4.cost_model(range_hz=200.0)['cycles']:.0f} = {v4.cost_model(range_hz=200.0)['pct']:.1f} %")
    p("   per band and decimated sample: " + ", ".join(f"{q} {v:g}" for q, v in c["per_band"].items() if v))
    p("   measured on the unit, for scale (tools/model_loads.csv, mono, %): Simple EQ 1.31, 10 Band Graphic 1.92, Deluxe Comp 1.88,"
      " Boctaver 2.72, Bass Octaver 4.47, Simple Pitch 5.13, Kinky Comp 5.64; Poly Pitch declares 40.00")
    p(" controls (name | range | default | what):")
    for row in so.CONTROLS:
        p("   " + " | ".join(row))


if __name__ == "__main__":
    t_start = time.time()
    if "strings" in sys.argv:
        p(strings_section.__doc__)
        strings_section()
        sys.exit(0)
    if "real" in sys.argv:
        p(real_section.__doc__)
        real_section()
        sys.exit(0)
    tracker()
    p("\n=== bank ===")
    p(bank_choice.__doc__)
    bank_choice()
    p("\n=== voices: why v2's A and B read as distortion, and the gate ===")
    p(voice_gate.__doc__)
    voice_gate()
    p("\n=== real guitar ===")
    p(real_section.__doc__)
    real_section()
    p("\n=== synthetic bass line ===")
    p(synth_lines.__doc__)
    synth_lines()
    p("\n=== the bass as a string: band energies and the life of each partial ===")
    p(strings_section.__doc__)
    strings_section()
    p("\n=== the attack, stroke by stroke ===")
    p(attack_section.__doc__)
    attack_section()
    p("\n=== level and headroom ===")
    p(level_section.__doc__)
    level_section()
    p("\n=== cost and controls ===")
    cost_table()
    p(f"\n(measure.py took {time.time() - t_start:.0f} s)")
    with open(os.path.join(HERE, "METRICS.txt"), "w") as fh:
        fh.write("\n".join(OUT) + "\n")
