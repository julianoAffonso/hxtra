"""The Bassist block's numbers: the voices' harmonics, the fixed filters and the knobs' conversions, shared by kernel.py (which writes
src/sharc/bassist.asm) and by reference.c (tests/test_bassist.py). numpy only.

What the voices were fitted to, one note at a time (no audio is kept here; none of the voices is a sample of anything):
- Precision: an old Fender Precision Bass, fingered and picked notes, recorded by tim.kahn, CC BY 4.0
  (https://freesound.org/people/tim.kahn/packs/2774/ and /packs/9130/). One bass, old strings.
- Jazz: Karoryfer Growlybass, CC0 (https://github.com/sfzinstruments/karoryfer.growlybass).
- Acoustic: Karoryfer Meatbass, CC0 (https://github.com/sfzinstruments/karoryfer.meatbass), and the University of Iowa Musical Instrument
  Samples double bass, free for any use (https://theremin.music.uiowa.edu/MIS.html).
- Hofner: calculated, chosen by ear, not measured on a Hofner: halfway between a calculation from the 500/1's geometry, its flatwound
  losses fitted on Karoryfer Swagbass, CC0 (https://github.com/sfzinstruments/karoryfer.swagbass), and an earlier table drawn by ear.
- Moog: a synthesizer voice chosen by ear; the far end of its Body knob was moved a little towards three Minimoog recordings by Garzul,
  CC0 (freesound.org sounds 213656, 213655, 213900).
How the block finds notes and how loud it plays were measured on GuitarSet (Xi, Bittner, Pauwels, Ye, Bello, ISMIR 2018; CC BY 4.0,
https://zenodo.org/records/3371780)."""
import numpy as np

FS, FD = 48000, 6000                                    # the input's rate, and the rate of everything after the low-pass
CENTRES = np.arange(76.0, 217.0, 20.0)                  # the eight bands of the guitar's low end, Hz
LOUD = 256.0                    # +48 dBFS after the 180 Hz low-pass (reference.c's LOUD)
ORDER = ('precision', 'jazz', 'hofner', 'acoustic', 'moog')     # the Voice knob's values

# dB of harmonics 1.. for a bass note of 41 Hz (lo) and of 82 Hz (hi), a straight line between. die: dB per harmonic above the second that the highs
# lose, along a 1.2 s ramp from the stroke. Fitted to single notes of real instruments (the module's docstring).
VOICE = {
    "precision": dict(lo=[-1.4, 0.3, -6.9, -7.3, -24.9, -21.2, -11.7, -14.4, -28.0, -39.7], hi=[1.3, -1.8, -1.7, -22.7, -27.1, -37.5, -46.6, -52.2, -50.1, -50.0],
                  comp=0.6, bright=4.00, clear=2.0, touch=2.9, fill=0.9, die=2.41, body=0.931, fall=[(0.0, 0.0), (0.2, -0.44), (0.55, -0.01), (1.15, 2.25)], tone=2200.0),
    "acoustic": dict(lo=[-1.0, -0.9, -6.1, -12.9, -31.0, -37.0, -28.7, -42.2, -41.9, -55.8], hi=[1.4, -26.9, -35.1, -42.9, -41.8, -46.0, -58.7, -57.0, -61.9, -61.8],
                  comp=0.45, bright=5.00, clear=2.0, touch=1.5, fill=0.9, body=2.961, fall=[(0.0, 0.0), (0.2, -3.5), (0.55, -5.0), (1.15, -5.0)], tone=1300.0),
    "jazz": dict(lo=[-2.0, -4.5, -7.6, 3.5, 0.8, -9.0, -14.1, -18.3, -20.0, -18.0], hi=[0.0, 6.0, 4.9, -9.0, -22.7, -17.0, -22.0, -20.5, -23.0, -31.0],
                  comp=0.6, bright=5.00, clear=2.0, touch=4.0, fill=0.9, die=1.0, body=0.994, fall=[(0.0, 0.0), (0.2, -3.0), (0.55, -3.5), (1.15, -2.0)], tone=2300.0),
    "hofner": dict(lo=[-1.0, -1.7, -9.0, -20.8, -16.5, -17.0, -20.0, -26.0, -32.0, -29.0], hi=[-0.5, -3.5, -14.5, -19.4, -23.6, -30.4, -39.5, -38.5, -44.5, -52.5],
                  comp=0.5, bright=3.0, clear=2.0, touch=3.0, fill=0.9, body=2.002, fall=[(0.0, 0.0), (0.1, -1.0), (0.25, -3.0), (0.6, -5.0)], tone=1500.0),
    # no string: a saw through a soft low-pass over a strong fundamental. Held level (more compression), hardly brighter at the stroke, so that it opens without a wah
    "moog": dict(lo=[1, -4, -5, -9, -14, -19, -25, -31, -37, -43], hi=[1, -6, -9, -15, -22, -29, -36, -43, -50, -56],
                  comp=0.85, bright=1.0, clear=2.0, touch=1.0, fill=0.9, body=0.629, fall=[(0.0, 0.0), (0.6, 1.0), (2.0, 3.0)], tone=1800.0,
                  # where its Body knob goes: the filter opens, a resonance stands on the 3rd and 4th harmonic, and a second oscillator, `cents` sharp, joins from the 2nd harmonic up
                  far=dict(lo=[1, -1, -1, -2, -8, -14, -18, -22, -27, -30], hi=[1, -2, -3, -7, -15, -22, -28, -33, -39, -43], tone=2400.0, two=0.45, cents=9.0))}
# The Body knob: (dB at 95 Hz, dB at 350 Hz) at 0, 5 and 10, straight lines between; LEVEL, dB, keeps the loudness even
BODY = {'precision': ((0.0, 0.0), (3.0, -4.0), (5.0, -6.5)), 'jazz': ((0.0, 0.0), (4.0, -5.5), (6.0, -8.0)),
        'hofner': ((-3.0, 3.0), (0.0, 0.0), (2.5, -3.5)), 'acoustic': ((-3.0, 3.0), (0.0, 0.0), (2.5, -3.5)),
        'moog': ((0.0, 0.0), (1.0, 0.0), (2.0, 0.0))}
LEVEL = {"precision": (0.92, 0.0, -0.9), "jazz": (-0.3, 0.0, -0.44), "hofner": (0.83, 0.0, -0.68), "acoustic": (1.89, 0.0, -1.48), "moog": (-0.16, -2.0, -4.44)}

# radians added to the harmonics, so that they don't all peak at once
DISPERSE = np.array([0.0, 0.9, 2.3, 4.4, 1.1, 5.0, 3.2, 1.9, 5.7, 0.4])


def butter(order, f, fs, high=False):
    """A Butterworth low-pass (or high-pass) of even order as sections [b0, b1, b2, 1, a1, a2], by the bilinear transform; the
    gain is all in the first section, and the sharpest pair of poles comes last (as scipy.signal.butter's sos)."""
    k = np.tan(np.pi * f / fs)
    sections, gain = [], 1.0
    for i in range(order // 2 - 1, -1, -1):
        d = 2 * np.sin((2 * i + 1) * np.pi / (2 * order))
        a0 = 1 + d * k + k * k
        gain *= (1.0 if high else k * k) / a0
        sections.append([1.0, -2.0 if high else 2.0, 1.0, 1.0, 2 * (k * k - 1) / a0, (1 - d * k + k * k) / a0])
    sections = np.array(sections)
    sections[0, :3] *= gain
    return sections


def biquads(sos):
    """Sections as reference.c's Q: b0, b1, b2, a1, a2."""
    return [[q[0], q[1], q[2], q[4], q[5]] for q in np.atleast_2d(sos)]


def bell(f, db, q):
    """Audio EQ Cookbook (R. Bristow-Johnson): the peaking filter as one section, at FD."""
    a = 10 ** (db / 40)
    w = 2 * np.pi * f / FD
    c, al = np.cos(w), np.sin(w) / (2 * q)
    return np.array([1 + al * a, -2 * c, 1 - al * a, 1 + al / a, -2 * c, 1 - al / a]) / (1 + al / a)


def params(voice, body=5.0, tone=5.0, region=10.0):
    """reference.c's P for the knobs: body, tone and region 0..10. region (the Range knob): the highest guitar note that gets a
    bass, 0 = the open A (110 Hz), 1.3 semitones more a step, 10 = no limit."""
    v = VOICE[voice]
    far = v.get('far')
    t = body / 10 if far else 0.0

    def mix(key):
        return (1 - t) * np.array(v[key], float) + t * np.array(far[key], float) if far else np.array(v[key], float)

    p = biquads(butter(2, 180.0, FS)) * 2 + biquads(butter(4, 1500, FS)) + biquads(butter(2, 55, FD, high=True))
    low, mid = (np.interp(body, (0.0, 5.0, 10.0), q) for q in zip(*BODY[voice]))
    lv = 10 ** (np.interp(body, (0.0, 5.0, 10.0), LEVEL[voice]) / 20)
    p += (biquads(butter(2, 30.0, FD, high=True)) + biquads(bell(95.0, low, 0.7)) + biquads(bell(350.0, mid, 0.6))
          + biquads(butter(4, 2200, FS)) + biquads(butter(2, float(mix('tone')) * 2 ** ((tone - 5) / 5), FS)))
    f = CENTRES
    po = np.array([[np.exp((2 * np.pi * 14.0 * np.exp(1j * np.pi * a) + 2j * np.pi * q) / FD) for a in (0.75, 1.25)] for q in f])
    g = 1 - po * np.exp(-2j * np.pi * f / FD)[:, None]
    lo, hi = (np.r_[mix(k), np.full(10 - len(mix(k)), -200.0)] for k in ('lo', 'hi'))
    h = np.arange(1, 11)
    u = np.maximum(0, h - 2)
    ft, fv = zip(*v['fall'])
    ft, fv = list(ft) + [1e6 + i for i in range(4 - len(ft))], list(fv) + [fv[-1]] * (4 - len(fv))
    p += [np.r_[float(voice != 'moog'), np.zeros(7)], np.zeros(8), np.zeros(8), g.real, g.imag, po.real, po.imag, 12 * np.log2(f / 55.0),     # gain[0]: a stringed voice
          lo + np.where(h < 3, 0.0, 1.44 * (h - 6) + 0.7 * v['clear']), hi - lo, 0.4 * (v['bright'] + 0.7 * u),
          np.cos(DISPERSE), np.sin(DISPERSE)]
    p += [[v['touch'], v['comp'], v['fill'], v['body'] * lv, t * far['two'] if far else 0.0,
           2 ** (far['cents'] / 1200) - 1 if far else 0.0, 99.0 if region >= 10 else 12.5 + 1.3 * region], ft, fv, [v.get('die', 0.0)]]
    return np.concatenate([np.ravel(z) for z in p]).astype(np.float32)
