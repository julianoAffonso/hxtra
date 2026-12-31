"""Does the level stage hold on to what was louder before? strum at -24 four times on a fresh block; then one at -12 and three at -24."""
import sys, os
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'comp.py')).read()
a = src.index("at, x, n = {}, [], 0"); b = src.index("def K(c, pid")
src = src[:a] + '''at, x, n = {}, [], 0
w0 = wav(D + 't2.wav'); w0 = w0 * (0.35 / abs(w0).max()); w0 = w0[:7 * FS]
for i, g in enumerate([-24]*4 + [-12] + [-24]*3 + [-18]*2 + [-30]*2):
    w = w0 * 10 ** (g / 20); at['%d: %d' % (i, g)] = (n, len(w)); x += [w]; n += len(w)
# hum and hiss with nobody playing, after everything, then a soft strum again
rng = np.random.default_rng(1); t = np.arange(10 * FS) / FS
for nm, w in (('hum -60', 10 ** (-60/20) * (np.sin(2*np.pi*60*t) + .5*np.sin(2*np.pi*120*t) + .3*np.sin(2*np.pi*180*t))), ('hiss -60', 10 ** (-60/20) * rng.standard_normal(len(t))), ('strum -24 end', w0 * 10 ** (-24/20)),
        ('strum+hum, stop', np.concatenate([w0 * 10 ** (-24/20), np.zeros(6 * FS)]) + 10 ** (-60/20) * sum(k * np.sin(2*np.pi*f*np.arange(13 * FS)/FS) for f, k in ((60, 1), (120, .5), (180, .3)))),
        ('strum+hiss, stop', np.concatenate([w0 * 10 ** (-24/20), np.zeros(6 * FS)]) + 10 ** (-60/20) * rng.standard_normal(13 * FS))):
    w = w.astype('float32'); at[nm] = (n, len(w)); x += [w]; n += len(w)
x = np.concatenate(x)
''' + src[b:]
src = src.replace("D + 'comp/'", "D + 'level4/'").replace("KINDS = [", "KINDS = [('noise-first', B(1)), ('bassist', B(1))]\n_ = [", 1)
src = src.replace('y = h.play(x)', "y = h.play(np.concatenate([x[at['hum -60'][0]:][:20 * FS], x[:7 * FS]]) if name == 'noise-first' else x)")
src = src.replace("'db': {k: round(float(h.db(y[a:a + l])), 1) for k, (a, l) in at.items()}", "'db': {k: round(float(h.db(y[a:a + l])), 1) for k, (a, l) in ({'hum': (0, 10 * FS), 'hiss': (10 * FS, 10 * FS), 'strum': (20 * FS, 7 * FS)} if name == 'noise-first' else at).items()}")
exec(compile(src, 'level2', 'exec'), {'__file__': os.path.abspath(__file__), '__name__': '__main__'})
