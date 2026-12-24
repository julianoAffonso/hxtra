"""The Bassist block's numbers: the voices' harmonics, the fixed filters and the knobs' conversions, shared by kernel.py (which writes
src/sharc/bassist.asm) and by reference.c (tests/test_bassist.py). numpy only.

Voice levels: the Precision and the acoustic from measurements of an upright bass (University of Iowa pizzicato samples) and of
a P-style electric riff; the Jazz from the Precision by where the pickups sit; the Hofner and the Moog chosen by ear, with no
recording of either. No audio is kept here."""
import numpy as np

FS, FD = 48000, 6000                                    # the input's rate, and the rate of everything after the low-pass
CENTRES = np.arange(76.0, 217.0, 20.0)                  # the eight bands of the guitar's low end, Hz
LOUD = 256.0                    # +48 dBFS after the 180 Hz low-pass (reference.c's LOUD)
ORDER = ('precision', 'jazz', 'hofner', 'acoustic', 'moog')     # the Voice knob's values

# dB of harmonics 1.. for a bass note of 41 Hz (lo) and of 82 Hz (hi), a straight line between
VOICE = {
    'precision': dict(lo=[-1, 0, -8, -14, -18, -18, -20, -23, -26, -28], hi=[0, -3, -11, -18, -22, -24, -28, -32, -36, -40],
                      comp=0.6, bright=4.0, clear=2.0, touch=3.0, fill=0.9, body=1.05,
                      fall=[(0.0, 0.0), (0.15, -0.5), (0.6, 0.0)], tone=2200.0),
    'acoustic': dict(lo=[-1, 0, -11, -16, -24, -29, -34, -38], hi=[0, -6, -20, -26, -33, -39, -44, -48],
                     comp=0.45, bright=5.0, clear=2.0, touch=3.0, fill=0.9, body=1.05,
                     fall=[(0.0, 0.0), (0.1, -0.5), (0.2, -2.5), (0.6, -4.0)], tone=1300.0),
    'jazz': dict(lo=[-2, 0, -6, -9, -10, -15, -24, -28, -28, -26], hi=[0, -2, -6, -9, -21, -28, -29, -28, -36, -44],
                 comp=0.6, bright=5.0, clear=2.0, touch=4.0, fill=0.9, body=0.95,
                 fall=[(0.0, 0.0), (0.15, -0.5), (0.6, 0.0)], tone=2300.0),
    'hofner': dict(lo=[-1, 0, -9, -17, -15, -15, -20, -26, -32, -29], hi=[0, -4, -14, -16, -24, -31, -39, -38, -44, -52],
                   comp=0.5, bright=4.0, clear=2.0, touch=3.0, fill=0.9, body=1.05,
                   fall=[(0.0, 0.0), (0.1, -0.5), (0.25, -2.0), (0.6, -4.0)], tone=1500.0),
    # no string: a saw through a soft low-pass over a strong fundamental, more compression, hardly brighter at the stroke
    'moog': dict(lo=[1, -4, -5, -9, -14, -19, -25, -31, -37, -43], hi=[1, -6, -9, -15, -22, -29, -36, -43, -50, -56],
                 comp=0.85, bright=1.0, clear=2.0, touch=1.0, fill=0.9, body=0.95, fall=[(0.0, 0.0), (0.6, 1.0), (2.0, 3.0)],
                 tone=1800.0,
                 # where its Body knob goes: the filter opens, a resonance stands on the 3rd and 4th harmonic, and a second
                 # oscillator, `cents` sharp, joins from the 2nd harmonic up
                 far=dict(lo=[1, -2, 0, -1, -7, -13, -18, -23, -28, -33], hi=[1, -3, -2, -6, -14, -21, -28, -34, -40, -46],
                          tone=2400.0, two=0.45, cents=9.0))}

# The Body knob: (dB at 95 Hz, dB at 350 Hz) at 0, 5 and 10, straight lines between; LEVEL, dB, keeps the loudness even
BODY = {'precision': ((0.0, 0.0), (3.0, -4.0), (5.0, -6.5)), 'jazz': ((0.0, 0.0), (4.0, -5.5), (6.0, -8.0)),
        'hofner': ((-3.0, 3.0), (0.0, 0.0), (2.5, -3.5)), 'acoustic': ((-3.0, 3.0), (0.0, 0.0), (2.5, -3.5)),
        'moog': ((0.0, 0.0), (1.0, 0.0), (2.0, 0.0))}
LEVEL = {'precision': (1.4, 0.0, -1.1), 'jazz': (1.5, 0.0, -1.0), 'hofner': (1.4, 0.0, -1.2), 'acoustic': (1.7, 0.0, -1.3),
         'moog': (0.0, -2.0, -4.8)}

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
    p += [np.zeros(8), np.zeros(8), np.zeros(8), g.real, g.imag, po.real, po.imag, 12 * np.log2(f / 55.0),
          lo + np.where(h < 3, 0.0, 1.44 * (h - 6) + 0.7 * v['clear']), hi - lo, 0.4 * (v['bright'] + 0.7 * u),
          np.cos(DISPERSE), np.sin(DISPERSE)]
    p += [[v['touch'], v['comp'], v['fill'], v['body'] * lv, t * far['two'] if far else 0.0,
           2 ** (far['cents'] / 1200) - 1 if far else 0.0, 99.0 if region >= 10 else 12.5 + 1.3 * region], ft, fv]
    return np.concatenate([np.ravel(z) for z in p]).astype(np.float32)
