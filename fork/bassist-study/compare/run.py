"""The same guitar takes through the stock octave blocks, the owner's chain and Bassist, on the unit: USB 5/6 in, USB 1/2 back.
Only the edit buffer of the EMPTY slot 123; nothing is saved. `run.py check` builds everything offline."""
import os, sys, time, json, copy, subprocess
sys.path[:0] = [os.path.expanduser('~/Desktop/hxtra/local/pr418-test')]
import numpy as np, h, hx_ctl
h.SLOT = 123; HOME = 120; FS = 48000; D = os.path.dirname(os.path.abspath(__file__)) + '/'
wav = lambda p: np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'f32le', '-ac', '1', '-ar', '48000', '-'], capture_output=True, check=True).stdout, 'float32')
TAKES = [('slow-chords', 't1.wav'), ('strumming', 't2.wav'), ('bossa', 't3.wav')]
raw = open(os.path.expanduser('~/Desktop/hxtra/local/restore-all/o/presets/121.hxp'), 'rb').read()   # the owner's chain, from the backup file
def chain():
    m, sec = hx_ctl.decode_preset(raw)[:2]; b = hx_ctl.blocks(sec)
    for i in hx_ctl.PATH_A_SLOTS + hx_ctl.PATH_B_SLOTS:
        if i not in (13, 14): b[i].clear(); b[i].update({19: hx_ctl.EMPTY_TYPE, 20: None})
    b[0][20][5] = 6; b[9][20][7][4][:] = [0.5, 0.0]
    b[19][20][17][7][4][:] = [-60.0, 0.5, 0.0, 0.5, False, 0.0]        # the low side alone, in the middle
    return hx_ctl.encode_preset(m, sec)
K = lambda pid, *v: [('m', 1, pid)] + [('k', 1, i, x) for i, x in v] + [('w', .4)]
KINDS = [('0-guitar', []), ('1-simple-pitch', K(296, (0, -12), (4, 1.0))), ('2-boctaver', K(700, (0, 1.0), (1, 0.0), (2, 0.0))),
         ('3-poly-capo', K(574, (0, -12))), ('4-poly-pitch', K(573, (0, -12))), ('5-chain-poly-pitch', None),
         ('6-chain-boctaver', [('m', 14, 700), ('k', 14, 0, 1.0), ('k', 14, 1, 0.0), ('k', 14, 2, 0.0), ('w', .4)]),
         ('7-bassist-precision', K(383, (0, 0))), ('8-bassist-jazz', K(383, (0, 1)))]
if sys.argv[1:] == ['check']:
    b = hx_ctl.blocks(hx_ctl.decode_preset(chain())[1]); print([i for i, x in enumerate(b) if x[19] != hx_ctl.EMPTY_TYPE], b[19][20][17][7][4]); print([(n, round(len(wav(D + f)) / FS, 1), round(float(abs(wav(D + f)).max()), 2)) for n, f in TAKES]); sys.exit()
gap = np.zeros(FS, 'float32'); parts, at, x = [], {}, []
for n, f in TAKES:
    w = wav(D + f); w = w * (0.35 / abs(w).max()); at[n] = (sum(map(len, x)), len(w)); x += [w, gap]
x = np.concatenate(x); info = {'at': at}
try:
    for name, steps in KINDS:
        if name[0] in '56':
            with h.ctl() as c:
                h.fresh(c); c.set_preset_blob(chain(), settle=.8); h.apply(c, steps or []); rb = h.readback(c)
        else: rb = h.build(steps)
        with h.ctl() as c: dsp = c.ed.request(0x17)[83][0]
        time.sleep(1); y = h.play(x)
        if not np.any(y): raise SystemExit('only silence came back: no permission to record')
        np.save(D + name + '.npy', y.astype('float32'))
        info[name] = {'read': rb, 'dsp': dsp, 'db': {n: round(float(h.db(y[a:a + l])), 1) for n, (a, l) in at.items()}}; print(name, info[name], flush=True)
finally:
    with h.ctl() as c: c.select(HOME)
json.dump(info, open(D + 'info.json', 'w'), indent=1, default=str)
